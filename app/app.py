import os
import socket
import time
from flask import Flask, Response, jsonify, request
import psutil
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Gauge, Histogram, generate_latest

app = Flask(__name__)
START_TIME = time.time()
psutil.cpu_percent(interval=None)

REQUEST_COUNT = Counter(
    "serverprobe_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)
REQUEST_LATENCY = Histogram(
    "serverprobe_request_duration_seconds",
    "HTTP request latency in seconds",
    ["endpoint"],
)
CPU_USAGE = Gauge("serverprobe_cpu_percent", "CPU utilization percent")
MEMORY_USAGE = Gauge("serverprobe_memory_percent", "Memory utilization percent")
DISK_USAGE = Gauge("serverprobe_disk_percent", "Root disk utilization percent")


def collect_system_metrics():
    cpu = psutil.cpu_percent(interval=None)
    mem = psutil.virtual_memory().percent
    disk = psutil.disk_usage("/").percent

    CPU_USAGE.set(cpu)
    MEMORY_USAGE.set(mem)
    DISK_USAGE.set(disk)

    return {
        "cpu_percent": cpu,
        "memory_percent": mem,
        "disk_percent": disk,
    }


@app.before_request
def start_timer():
    request._start_time = time.time()


@app.after_request
def record_metrics(response):
    if request.path != "/metrics":
        elapsed = time.time() - getattr(request, "_start_time", time.time())
        REQUEST_LATENCY.labels(endpoint=request.path).observe(elapsed)
        REQUEST_COUNT.labels(
            method=request.method,
            endpoint=request.path,
            status=response.status_code,
        ).inc()
    return response


@app.route("/")
def index():
    return jsonify(
        service="serverprobe",
        host=socket.gethostname(),
        version=os.getenv("APP_VERSION", "1.0.0"),
        uptime_seconds=round(time.time() - START_TIME, 2),
    )


@app.route("/health")
def health():
    return jsonify(status="ok"), 200


@app.route("/status")
def status():
    metrics = collect_system_metrics()
    return jsonify(
        host=socket.gethostname(),
        uptime_seconds=round(time.time() - START_TIME, 2),
        **metrics,
    )


@app.route("/metrics")
def metrics():
    collect_system_metrics()
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", "5000")))
