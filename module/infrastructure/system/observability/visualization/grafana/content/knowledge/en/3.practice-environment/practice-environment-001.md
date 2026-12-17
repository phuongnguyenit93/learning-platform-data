# Preparing Grafana with Reproducible Sample Data

## 1. Objectives and Lab Scope

In the **Practice Environment** chapter of the **OBSERVABILITY_VISUALIZATION_GRAFANA** module, the goal is to stand up a Grafana environment that can be run from scratch to learn how to query and visualize **metrics, logs, and traces**. A dashboard is only meaningful when learners know where the data comes from, can regenerate the data using known actions, and can verify the path of each signal.

This guide builds a local lab using **Grafana**, **Prometheus**, **Loki**, **Tempo**, and a small Python application named **checkout-demo**. The application serves HTTP requests, counts requests as Prometheus metrics, pushes log lines to Loki, and sends a corresponding trace/span to Tempo. All signals share the same service name, and logs/traces share the same **trace ID**, providing a foundation to practice Explore, panels, variables, transformations, signal correlation, permissions, and provisioning in subsequent lessons.

After completing this lab, learners can:

1. Stand up and tear down a Grafana stack using Docker Compose with pinned image versions.
2. Generate sample data with a deterministic pattern, distinguishing synthetic data from production data.
3. Verify metrics in Prometheus, logs in Loki, and traces in Tempo via both HTTP endpoints and Grafana Explore.
4. Initialize three data sources via provisioning and verify linking from a log line to a trace.
5. Collect evidence, diagnose common failures, and recreate the lab in a clean state.

**Safety scope:** this lab is intended for a **personal machine or trusted VM**, with published ports bound exclusively to `127.0.0.1`. Do not expose demo configurations, sample passwords, unauthenticated endpoints, or telemetry ingestion ports to the Internet. Do not use this as a production configuration.

## 2. Architecture and Verification Points

~~~mermaid
flowchart LR
    Browser[Browser / Learner] -->|localhost:3000| G[Grafana]
    Browser -->|localhost:8000/work| D[checkout-demo]
    P[Prometheus] -->|scrape demo:8000/metrics| D
    D -->|HTTP push:3100| L[Loki]
    D -->|OTLP HTTP:4318| T[Tempo]
    G -->|PromQL| P
    G -->|LogQL| L
    G -->|TraceQL / trace ID| T
~~~

| Component | Illustrative Image Version | Compose Network Address | Host Port on Learner Machine | Role |
| --- | --- | --- | --- | --- |
| Grafana | `grafana/grafana:11.4.0` | `grafana:3000` | `127.0.0.1:3000` | Explore UI, dashboards, data source management |
| Prometheus | `prom/prometheus:v2.54.1` | `prometheus:9090` | `127.0.0.1:9090` | Scrapes application and Prometheus self-metrics |
| Loki | `grafana/loki:3.3.2` | `loki:3100` | `127.0.0.1:3100` | Receives and queries logs |
| Tempo | `grafana/tempo:2.6.1` | `tempo:3200` and `tempo:4318` | `127.0.0.1:3200`, `127.0.0.1:4318` | Receives OTLP HTTP traces and serves queries |
| checkout-demo | `python:3.12.8-slim` | `demo:8000` | `127.0.0.1:8000` | Emits metrics, logs, and traces from the same request |

The tags above are **pinned to illustrate a referenceable lab version**, without claiming they are the latest releases or suitable for production. Before long-term use, check image availability, compatibility requirements, and security patches at deployment time. To guarantee **byte-for-byte image reproducibility**, a strict system should also pin the `sha256:...` image digest after verification; tags can be updated by publishers.

### What Data Is Generated and Reproducible?

Each call to `GET /work?result=ok` makes the application:

- Increment the counter `demo_requests_total{result="ok"}` by one.
- Push an `info`-level log to Loki with the label `service_name="checkout-demo"`.
- Send an OTLP trace containing one server span to Tempo.
- Return the **trace_id** in hexadecimal format along with the HTTP response codes from both telemetry destinations.

When calling `GET /work?result=error`, the same steps occur except it increments the `result="error"` counter, emits an `error`-level log, marks the span as an error, and returns an **intentional HTTP 500**. This is a simulated error for practicing investigation, not a Grafana failure.

Request counts and labels are reproducible under the same scenario. **Trace IDs, span IDs, and timestamps will differ on each run** because they are newly generated; this reflects real system behavior and does not break the reproducibility of the exercise.

## 3. Machine Preparation and Directory Structure

### 3.1. Prerequisites

- A running Docker Engine/Docker Desktop supporting **Docker Compose V2** (`docker compose`).
- Permission to run containers and pull images from registries; allocate roughly **4 GB RAM or more for the lab** if the machine allows, plus free disk space for pulling images.
- A web browser; `curl` or `curl.exe` for making HTTP calls. Ports **3000, 8000, 9090, 3100, 3200, and 4318** must not be occupied by other applications.
- Use a trusted network; do not enable port forwarding of lab ports to public networks.

Pre-flight check:

~~~bash
docker version
docker compose version
~~~

If Docker Desktop on Windows uses the Linux containers backend, keep that mode enabled when running the Linux images in this guide.

### 3.2. Create the Lab Directory

Place the lab in a dedicated directory named **grafana-observability-lab**. Create each file below using a UTF-8 editor with the exact filename and extension. No additional configuration of the learning platform repository is required.

~~~text
grafana-observability-lab/
├── compose.yaml
├── prometheus.yml
├── loki.yml
├── tempo.yml
├── demo.py
└── provisioning/
    └── datasources/
        └── datasources.yml
~~~

These six configuration/source files are the **versioned inputs of the lab**. Do not create extra files to store tokens or private data. In real projects, configuration files should be version-controlled with Git, while secrets are supplied through a secret management mechanism.

## 4. Docker Compose for the Full Stack

Create **compose.yaml** with the following content:

~~~yaml
name: grafana-observability-lab

services:
  grafana:
    image: grafana/grafana:11.4.0
    ports:
      - "127.0.0.1:3000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: grafana-lab-change-me
      GF_USERS_ALLOW_SIGN_UP: "false"
    volumes:
      - grafana-data:/var/lib/grafana
      - ./provisioning/datasources/datasources.yml:/etc/grafana/provisioning/datasources/datasources.yml:ro
    depends_on:
      - prometheus
      - loki
      - tempo
    restart: unless-stopped

  prometheus:
    image: prom/prometheus:v2.54.1
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/tmp/prometheus
      - --storage.tsdb.retention.time=1d
    restart: unless-stopped

  loki:
    image: grafana/loki:3.3.2
    ports:
      - "127.0.0.1:3100:3100"
    volumes:
      - ./loki.yml:/etc/loki/loki.yml:ro
    command:
      - -config.file=/etc/loki/loki.yml
    restart: unless-stopped

  tempo:
    image: grafana/tempo:2.6.1
    ports:
      - "127.0.0.1:3200:3200"
      - "127.0.0.1:4318:4318"
    volumes:
      - ./tempo.yml:/etc/tempo/tempo.yml:ro
    command:
      - -config.file=/etc/tempo/tempo.yml
    restart: unless-stopped

  demo:
    image: python:3.12.8-slim
    ports:
      - "127.0.0.1:8000:8000"
    volumes:
      - ./demo.py:/app/demo.py:ro
    environment:
      LOKI_PUSH_URL: http://loki:3100/loki/api/v1/push
      TEMPO_OTLP_URL: http://tempo:4318/v1/traces
    command: ["python", "-u", "/app/demo.py"]
    depends_on:
      - loki
      - tempo
    restart: unless-stopped

volumes:
  grafana-data:
~~~

The hostnames `prometheus`, `loki`, `tempo`, and `demo` are resolved **only between containers on the Compose network**. A browser on the learner's host accesses services via `localhost`; inside Grafana data sources, you must use `http://prometheus:9090`, **not** `http://localhost:9090`, because queries are executed from Grafana Server inside the container.

`depends_on` controls startup order; it **does not guarantee that target services are ready to handle requests**. We will verify health/readiness in a later section before generating traffic.

## 5. Configuring the Three Observability Backends

### 5.1. Prometheus: Collecting Metrics

Create **prometheus.yml**:

~~~yaml
global:
  scrape_interval: 5s
  evaluation_interval: 5s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: checkout-demo
    metrics_path: /metrics
    static_configs:
      - targets: ["demo:8000"]
~~~

Prometheus samples `/metrics` every 5 seconds. Therefore, after sending requests, wait at least one scrape interval to observe changes; to compute `rate()` or `increase()` reliably, you need **multiple samples over time**, not just a single sample.

A fresh environment will expose the series `up{job="prometheus"}` and `up{job="checkout-demo"}` if both targets respond to scraping. `up = 1` means **the scrape succeeded**, which does not prove that logs or traces were exported successfully.

### 5.2. Loki: Storing Logs in the Lab

Create **loki.yml**:

~~~yaml
auth_enabled: false

server:
  http_listen_port: 3100

common:
  path_prefix: /tmp/loki
  replication_factor: 1
  ring:
    kvstore:
      store: inmemory
  storage:
    filesystem:
      chunks_directory: /tmp/loki/chunks
      rules_directory: /tmp/loki/rules

schema_config:
  configs:
    - from: 2024-01-01
      store: tsdb
      object_store: filesystem
      schema: v13
      index:
        prefix: index_
        period: 24h

limits_config:
  allow_structured_metadata: true

analytics:
  reporting_enabled: false
~~~

This is a **single-process, single-replica Loki instance with temporary local storage**, suitable for hands-on practice. Because `auth_enabled: false`, do not deploy this configuration on untrusted networks. Loki accepts JSON via `/loki/api/v1/push`, where **stream labels** reside in the `stream` field and each log line with its timestamp resides in `values`. The demo application sends this exact payload structure.

### 5.3. Tempo: Receiving Traces over OTLP HTTP

Create **tempo.yml**:

~~~yaml
server:
  http_listen_port: 3200

distributor:
  receivers:
    otlp:
      protocols:
        http:
          endpoint: 0.0.0.0:4318

storage:
  trace:
    backend: local
    local:
      path: /tmp/tempo/blocks
    wal:
      path: /tmp/tempo/wal

compactor:
  compaction:
    block_retention: 24h
~~~

Tempo receives trace data at `http://tempo:4318/v1/traces`. Port `3200` serves Tempo's query/health API; port `4318` receives OTLP HTTP. Do not confuse the two ports.

OTLP JSON note: `traceId` and `spanId` in the payload are encoded as **Base64 of bytes**, whereas trace IDs displayed in logs and the Grafana UI are **hex** strings. The application converts formats properly when sending; passing a raw hex string into an OTLP bytes field can cause parse errors or invalid traces.

## 6. Auto-Configuring the Three Data Sources in Grafana

Create **provisioning/datasources/datasources.yml**:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus
    uid: prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: true

  - name: Loki
    uid: loki
    type: loki
    access: proxy
    url: http://loki:3100
    editable: true
    jsonData:
      derivedFields:
        - name: TraceID
          matcherRegex: '"trace_id":"([0-9a-f]{32})"'
          datasourceUid: tempo
          url: '$${__value.raw}'

  - name: Tempo
    uid: tempo
    type: tempo
    access: proxy
    url: http://tempo:3200
    editable: true
    jsonData:
      tracesToLogsV2:
        datasourceUid: loki
        filterByTraceID: false
        filterBySpanID: false
        spanStartTimeShift: "-1m"
        spanEndTimeShift: "1m"
        tags:
          - key: service.name
            value: service_name
~~~

Key configuration details:

- **Stable UIDs** (`prometheus`, `loki`, `tempo`) ensure dashboards and links reference the same data sources after recreating the environment.
- **access: proxy** makes Grafana Server query data sources over the Compose network.
- **derivedFields** extracts the 32-character hex `trace_id` string from JSON logs and opens the trace with that ID in Tempo.
- **tracesToLogsV2** links queries from Tempo to Loki by service label, with a time window expanded before/after the span. You must still **verify** this interaction on the running version.

For the derived field's `url`, the double `$` prefix (`$${__value.raw}`) is intentional: during provisioning, Grafana performs environment variable interpolation; the extra `$` escapes the character so the Grafana link expression stays intact. If you configure this via the UI instead of YAML, the displayed syntax in the link field may differ; verify the configuration format against the version you are using.

**Provisioning does not guarantee a data source works.** After startup, you must still verify that the data sources appear with the expected UIDs and can execute queries.

## 7. The checkout-demo Application: Emitting Three Correlated Signals

Create **demo.py**. The code uses only the Python standard library and requires no extra packages. One request generates a shared trace ID for both the log and the span; metric counters are updated even if log/trace export fails. This allows learners to distinguish **whether the application is running** from **whether the observability pipeline is working**.

~~~python
import base64
import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

SERVICE_NAME = "checkout-demo"
LOKI_PUSH_URL = os.environ.get(
    "LOKI_PUSH_URL", "http://loki:3100/loki/api/v1/push"
)
TEMPO_OTLP_URL = os.environ.get(
    "TEMPO_OTLP_URL", "http://tempo:4318/v1/traces"
)
COUNTERS = {"ok": 0, "error": 0}
COUNTER_LOCK = threading.Lock()


def post_json(url, payload):
    data = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=4) as response:
            return response.status
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
        return "export_failed: " + str(exc)


def as_base64_id(hex_id):
    # OTLP/JSON uses Base64 for protobuf bytes (traceId, spanId).
    return base64.b64encode(bytes.fromhex(hex_id)).decode("ascii")


def emit_log(trace_id, result, end_ns, duration_ms):
    line = {
        "service": SERVICE_NAME,
        "level": "error" if result == "error" else "info",
        "message": (
            "simulated checkout failure"
            if result == "error"
            else "checkout completed"
        ),
        "result": result,
        "duration_ms": duration_ms,
        "trace_id": trace_id,
    }
    payload = {
        "streams": [
            {
                "stream": {
                    "service_name": SERVICE_NAME,
                    "environment": "lab",
                },
                "values": [
                    [str(end_ns), json.dumps(line, separators=(",", ":"))]
                ],
            }
        ]
    }
    return post_json(LOKI_PUSH_URL, payload)


def emit_trace(trace_id, span_id, result, start_ns, end_ns):
    status_code = 2 if result == "error" else 1
    response_code = "500" if result == "error" else "200"
    payload = {
        "resourceSpans": [
            {
                "resource": {
                    "attributes": [
                        {
                            "key": "service.name",
                            "value": {"stringValue": SERVICE_NAME},
                        }
                    ]
                },
                "scopeSpans": [
                    {
                        "scope": {"name": "checkout-demo-lab"},
                        "spans": [
                            {
                                "traceId": as_base64_id(trace_id),
                                "spanId": as_base64_id(span_id),
                                "name": "GET /work",
                                "kind": 2,
                                "startTimeUnixNano": str(start_ns),
                                "endTimeUnixNano": str(end_ns),
                                "attributes": [
                                    {
                                        "key": "http.request.method",
                                        "value": {"stringValue": "GET"},
                                    },
                                    {
                                        "key": "http.route",
                                        "value": {"stringValue": "/work"},
                                    },
                                    {
                                        "key": "http.response.status_code",
                                        "value": {"intValue": response_code},
                                    },
                                    {
                                        "key": "demo.result",
                                        "value": {"stringValue": result},
                                    },
                                ],
                                "status": {"code": status_code},
                            }
                        ],
                    }
                ],
            }
        ]
    }
    return post_json(TEMPO_OTLP_URL, payload)


class Handler(BaseHTTPRequestHandler):
    def send_body(self, status, body, content_type="application/json"):
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        request = urlparse(self.path)

        if request.path == "/healthz":
            return self.send_body(200, '{"status":"ok"}')

        if request.path == "/metrics":
            with COUNTER_LOCK:
                counts = COUNTERS.copy()
            lines = [
                "# HELP demo_requests_total Completed synthetic HTTP requests",
                "# TYPE demo_requests_total counter",
            ]
            for result in ("ok", "error"):
                lines.append(
                    'demo_requests_total{service="checkout-demo",'
                    'result="' + result + '"} ' + str(counts[result])
                )
            return self.send_body(
                200,
                "\n".join(lines) + "\n",
                "text/plain; version=0.0.4; charset=utf-8",
            )

        if request.path != "/work":
            return self.send_body(404, '{"error":"path not found"}')

        result = parse_qs(request.query).get("result", ["ok"])[0]
        if result not in ("ok", "error"):
            return self.send_body(
                400, '{"error":"result must be ok or error"}'
            )

        start_ns = time.time_ns()
        time.sleep(0.08 if result == "error" else 0.03)
        end_ns = time.time_ns()
        duration_ms = round((end_ns - start_ns) / 1_000_000, 2)
        trace_id = secrets.token_hex(16)
        span_id = secrets.token_hex(8)

        with COUNTER_LOCK:
            COUNTERS[result] += 1

        loki_status = emit_log(trace_id, result, end_ns, duration_ms)
        tempo_status = emit_trace(
            trace_id, span_id, result, start_ns, end_ns
        )

        response = {
            "result": result,
            "service": SERVICE_NAME,
            "trace_id": trace_id,
            "duration_ms": duration_ms,
            "exports": {"loki": loki_status, "tempo": tempo_status},
        }
        return self.send_body(
            500 if result == "error" else 200,
            json.dumps(response, separators=(",", ":")),
        )


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("checkout-demo listening on 0.0.0.0:8000", flush=True)
    server.serve_forever()
~~~

**Design rationale:** data is pushed directly via the Loki Push API and OTLP HTTP to Tempo to minimize dependencies for this introductory lab. In real environments, applications typically use an OpenTelemetry SDK/Collector or agent configured with batching, retries, authentication, and resource management. This sample application **has no retries**; only generate verification traffic after the backends are ready.

The `post_json` function returns the HTTP status code from the endpoint. Loki typically returns **204** for a valid push, and Tempo OTLP HTTP typically returns **2xx** when accepting a request. If the `exports` field contains `export_failed`, investigate that before searching for traces/logs in Grafana. An `HTTP 500` status on a `result=error` request is expected; the `exports` fields should still succeed.

## 8. Startup, Readiness Checks, and Baseline Data

### 8.1. Validate the Compose Configuration

Open a terminal in **grafana-observability-lab**:

~~~bash
docker compose config
docker compose up -d
docker compose ps
~~~

`docker compose config` must parse the YAML and output a valid configuration. `docker compose ps` shows running containers and published ports. If any container exits, inspect the logs of that specific service:

~~~bash
docker compose logs --tail=80 grafana
docker compose logs --tail=80 prometheus
docker compose logs --tail=80 loki
docker compose logs --tail=80 tempo
docker compose logs --tail=80 demo
~~~

Containers in the `Up` state only indicate they have **started**, not that ingestion or querying succeeds.

### 8.2. Check Readiness and Access

On Linux/macOS/Git Bash:

~~~bash
curl -sS http://localhost:3000/api/health
curl -sS http://localhost:9090/-/ready
curl -sS http://localhost:3100/ready
curl -sS http://localhost:3200/ready
curl -sS http://localhost:8000/healthz
~~~

On Windows PowerShell, use **curl.exe** to avoid the `curl` alias in some PowerShell versions:

~~~powershell
curl.exe -sS http://localhost:3000/api/health
curl.exe -sS http://localhost:9090/-/ready
curl.exe -sS http://localhost:3100/ready
curl.exe -sS http://localhost:3200/ready
curl.exe -sS http://localhost:8000/healthz
~~~

Expected results are **2xx** HTTP codes with appropriate health/ready responses. If Tempo or Loki is not ready yet, check logs, resolve errors, and re-run the check. Do not send traffic as soon as the container appears.

Open `http://localhost:3000` and log in using the lab credentials:

| Field | Value |
| --- | --- |
| Username | `admin` |
| Password | `grafana-lab-change-me` |

Navigate to **Connections / Data sources** (menu names may vary across versions). Confirm that **Prometheus**, **Loki**, and **Tempo** appear and have UIDs matching the YAML. For each data source, test the connection/`Save & test` if the UI version provides this action.

### 8.3. Verify Prometheus Scrapes the Application

Visit `http://localhost:9090/targets` to see the **checkout-demo** target in the **UP** state. In Grafana, open **Explore → Prometheus** and run:

~~~promql
up{job="checkout-demo"}
~~~

Expected result: value **1**. You can also run:

~~~promql
demo_requests_total{service="checkout-demo"}
~~~

Before calling `/work`, both `result="ok"` and `result="error"` series have value **0**. This serves as the baseline for checking requests generated next.

## 9. Generating a Repeatable Sample Dataset

### 9.1. Send One Test Request to Verify Correlation

In the terminal:

~~~bash
curl -sS "http://localhost:8000/work?result=ok"
curl -sS "http://localhost:8000/work?result=error"
~~~

Both responses follow a structure similar to this (IDs, duration, and export codes are **illustrative examples**, not fixed outputs):

~~~json
{
  "result": "error",
  "service": "checkout-demo",
  "trace_id": "e9c1bb125bf645a38d2b96f1c9408e22",
  "duration_ms": 80.13,
  "exports": {
    "loki": 204,
    "tempo": 200
  }
}
~~~

The second request returns **HTTP 500 by design**; do not automatically assume this is a pipeline failure. Verify both fields inside `exports` have **2xx** codes. Use `curl.exe` in PowerShell to inspect similar output.

If both destinations succeeded, note down the **trace_id** from the error response to look up that exact trace in the following steps.

### 9.2. Generate Patterned Traffic

After verifying readiness and confirming a single request succeeds, generate **30 successful requests and 6 error requests**.

On Linux/macOS/Git Bash:

~~~bash
for i in $(seq 1 30); do
  curl -sS "http://localhost:8000/work?result=ok" >/dev/null
  if [ $((i % 5)) -eq 0 ]; then
    curl -sS "http://localhost:8000/work?result=error" >/dev/null
  fi
  sleep 1
done
~~~

On Windows PowerShell:

~~~powershell
1..30 | ForEach-Object {
  curl.exe -sS "http://localhost:8000/work?result=ok" | Out-Null
  if ($_ % 5 -eq 0) {
    curl.exe -sS "http://localhost:8000/work?result=error" | Out-Null
  }
  Start-Sleep -Seconds 1
}
~~~

In a **freshly reset lab with no prior test requests**, this script yields **ok = 30** and **error = 6**. If you ran Step 9.1 beforehand, the final counters will be **ok = 31** and **error = 7**. Do not treat 30/6 as a fixed expectation when prior traffic exists.

After the script finishes, inspect:

~~~bash
curl -sS http://localhost:8000/metrics
~~~

Illustrative output if the two requests from Step 9.1 were also sent:

~~~text
# HELP demo_requests_total Completed synthetic HTTP requests
# TYPE demo_requests_total counter
demo_requests_total{service="checkout-demo",result="ok"} 31
demo_requests_total{service="checkout-demo",result="error"} 7
~~~

Prometheus may not reflect the final increment immediately because **scrape_interval = 5s**. Wait one or two scrape intervals, then refresh Explore.

### 9.3. Inspect Metrics in Grafana Explore

Select **Prometheus** in Explore with time range **Last 15 minutes** and run:

~~~promql
sum by (result) (
  demo_requests_total{service="checkout-demo"}
)
~~~

You will see two series representing cumulative request counts. To view the number of requests increased within a time window, try:

~~~promql
sum by (result) (
  increase(demo_requests_total{service="checkout-demo"}[5m])
)
~~~

The `increase` function estimates growth from Prometheus samples and may return **non-integer values** due to interpolation/extrapolation; do not compare it with exact equality against the number of requests sent. For rate calculations, you can use `rate(...[1m])` once enough scrape points exist.

### 9.4. Inspect Logs with LogQL

Select **Loki** in Explore with time range **Last 15 minutes** and run:

~~~logql
{service_name="checkout-demo"}
~~~

Expect JSON lines containing `result`, `level`, `message`, and `trace_id`. To filter errors:

~~~logql
{service_name="checkout-demo"} | json | level="error"
~~~

Because the app puts `level` inside the **JSON body of the log line**, the `| json` parser extracts this field before filtering. Do not confuse `level` inside the log payload with a **stream label**; the stream labels here are `service_name` and `environment`.

Example error log line:

~~~json
{
  "service": "checkout-demo",
  "level": "error",
  "message": "simulated checkout failure",
  "result": "error",
  "duration_ms": 80.13,
  "trace_id": "e9c1bb125bf645a38d2b96f1c9408e22"
}
~~~

### 9.5. Inspect Traces in Tempo

Select **Tempo** in Explore. If the editor is in TraceQL mode, try querying:

~~~traceql
{ resource.service.name = "checkout-demo" }
~~~

Or use the **trace ID** query mode in the Tempo UI to open the ID captured in Step 9.1. For a valid trace, learners will see the **GET /work** span, the **checkout-demo** service, processing duration, `demo.result`, and span status.

A newly sent trace not appearing immediately in search results may be due to ingestion/search latency, the time range, or storage settings. Before concluding Tempo is broken, check the export codes returned by the app, Tempo health and logs, and then query directly by the known trace ID.

### 9.6. Verify Logs → Traces Linking

In Loki results, expand a log line containing `trace_id`, locate the **TraceID** derived field or the link action pointing to Tempo (display position depends on Grafana version), and click the link.

Success criteria:

1. The JSON log contains an exact 32-character hex trace ID string.
2. The derived field extracts the exact same ID.
3. The link opens the **Tempo** data source with the matching UID.
4. Tempo displays the trace containing the **GET /work** span with corresponding attributes.

You can also try navigating from Tempo to logs if `tracesToLogsV2` works in your lab version, checking the corresponding service label and time range. If the link appears but the target page is empty, inspect the **time range, trace ID, `service.name` → `service_name` mapping, data source UID, and ingested data**. Do not mark the test complete just because the link button is visible.

## 10. Minimal Dashboard Exercise

The goal of this section is to confirm the data is clean enough to practice module features, not to design a production dashboard.

1. Create a dashboard named **Checkout Demo / Signals** and a **Requests by result** panel using Prometheus.
2. Set the query to `sum by (result) (increase(demo_requests_total{service="checkout-demo"}[5m]))`. For a time series panel, switch to an appropriate time-based query and refresh while generating additional traffic.
3. Add an **Errors observed** panel from Loki using `{service_name="checkout-demo"} | json | level="error"` and choose an appropriate logs visualization.
4. Create a static variable named **result** with values **ok,error** or a suitable Prometheus query variable, and apply it in a metric filter if you want to practice variables.
5. Try a meaningful transformation for the panel's data shape—such as **Organize fields** on a table—and note that transformations operate on returned query results without altering data stored in Prometheus/Loki.
6. Save the dashboard; leave and reopen it to verify permissions and that Grafana persisted the configuration properly.

If you want to practice permissions, create a dedicated **Viewer** test account for the lab and verify it can view the dashboard without edit permissions unless explicitly granted. Avoid assuming UI layouts and permissions behave identically across Grafana editions.

## 11. Evidence-Based Troubleshooting

| Symptom | First Check | Expected Remediation |
| --- | --- | --- |
| `localhost:3000` fails to open | `docker compose ps` and `docker compose logs grafana` | Check port 3000, provisioning file mount, volume permissions, and startup errors. |
| Grafana shows data source but `Save & test` fails | Hostname, URL from **inside the Grafana container**, backend status | Use service hostnames `prometheus`/`loki`/`tempo`; do not use `localhost` as an internal URL. |
| `up{job="checkout-demo"} = 0` | Target at `/targets`, `/healthz`, `/metrics`, and demo logs | Verify the app is running, target `demo:8000` is reachable, and the metrics path is correct. |
| Counters remain 0 even with Grafana open | Was `/work` actually called? | Grafana does not generate traffic for the app; send requests per the scenario. |
| Metrics present but no logs visible | `exports.loki` field, Loki `/ready`, query, and time range | If push failed, fix Loki or connectivity, then issue a new request. |
| Logs present but no traces visible | `exports.tempo` field, trace ID, Tempo `/ready` | Query the ID from the response; check OTLP receiver, ingestion, and time range. |
| Log → trace link does not appear | Derived field configuration and JSON log | Verify the regex pattern, `trace_id` field name, and `tempo` UID. |
| Link appears but opens wrong/empty trace | Extracted ID, URL template, time range | Compare the ID in the log with the returned ID and the record in Tempo. |
| `docker compose up` reports port conflict | Port occupied on host | Stop the conflicting app or change **only the host-side port**, updating guide URLs accordingly. |
| Old data disappears after reset | Temporary `/tmp` storage config, Grafana volume | This is intentional in the lab; regenerate traffic and observe data again. |

When investigating, layer your checks in order: **container → readiness → app request → export HTTP status → backend query → Grafana data source → Explore/panel → correlation links**. For example, if Loki returns `500` or the app logs `export_failed`, fix the ingestion layer before tweaking LogQL queries.

## 12. Lab Reproduction, Cleanup, and Evidence Collection

### 12.1. Re-running in a Clean Environment

To **stop** the lab while preserving Grafana volume data:

~~~bash
docker compose stop
~~~

To restart stopped containers:

~~~bash
docker compose start
~~~

To remove all containers and **Compose-managed volumes** to start completely fresh:

~~~bash
docker compose down --volumes
docker compose up -d
~~~

**Operational warning:** `docker compose down --volumes` deletes data inside the lab's Grafana volume, including dashboards, users, and local changes. Run it only when you genuinely want to reset. In this configuration, Prometheus, Loki, and Tempo write data to ephemeral paths inside their containers; their data is also lost when containers are removed/recreated. The `compose.yaml`, `*.yml`, and `demo.py` files on the learner's machine are not deleted by this command.

Because the app generates random IDs and real-time timestamps, do not compare telemetry payloads **byte for byte**. Instead, verify invariants:

- An **ok** request increments `demo_requests_total{result="ok"}` by 1.
- An **error** request increments `demo_requests_total{result="error"}` by 1, returns HTTP 500, and emits an error log.
- A single request returns **one trace ID** logged in Loki and queryable as a matching trace in Tempo.
- Grafana provisions the same three data source UIDs; queries and links continue working after resetting and generating fresh traffic.

### 12.2. What Should a Reproduction Record Capture?

~~~text
Lab name: grafana-observability-lab
Run timestamp: [ISO timestamp]
Docker Engine / Docker Compose: [...]
OS / Container runtime environment: [...]
Image tags used: [...]
Image digests if strict reproduction is required: [...]
docker compose config result: PASS/FAIL
Service status: grafana / prometheus / loki / tempo / demo
Readiness Grafana / Prometheus / Loki / Tempo / demo: [...]
Data source UIDs: prometheus / loki / tempo
Traffic scenario: 30 ok + 6 error (+ check requests, if any)
App counters after traffic: [...]
Sample PromQL / LogQL / TraceQL and query time range: [...]
One trace ID verified in both logs and traces: [...]
Logs → traces link result: PASS/FAIL
Observed errors/limitations: [...]
~~~

**Do not store** private passwords, tokens, session cookies, or production data in the record. Lab-generated IDs may be included as evidence, but avoid reusing real IDs from external systems.

### 12.3. Completion Criteria

| Criterion | Expected Outcome |
| --- | --- |
| `docker compose config` valid and five containers running | PASS |
| Grafana accessible via `localhost:3000`, three data sources present | PASS |
| Prometheus scrapes `checkout-demo` target with `up = 1` | PASS |
| After traffic generation, metrics increment per scenario | PASS |
| Loki finds **checkout-demo** logs containing `trace_id` | PASS |
| Tempo opens trace by the ID returned by the app | PASS |
| Link from a log line opens the matching trace in Tempo | PASS |
| Stop and recreate the lab from the saved configuration files | PASS |

The lab is complete when you have **evidence across all three signal paths** and can repeat the workflow using the same configuration files. From there, learners have a solid baseline to practice Grafana dashboards, Explore, panels, variables, transformations, metrics/logs/traces correlation, permissions, and provisioning in a controlled environment.

## 13. Official Documentation References

Use the following pages to check configuration details and differences when upgrading versions:

- Grafana Docker and provisioning: https://grafana.com/docs/grafana/latest/setup-grafana/installation/docker/
- Grafana data source provisioning: https://grafana.com/docs/grafana/latest/administration/provisioning/
- Prometheus configuration: https://prometheus.io/docs/prometheus/latest/configuration/configuration/
- Loki configuration: https://grafana.com/docs/loki/latest/configure/
- Tempo configuration: https://grafana.com/docs/tempo/latest/configuration/
- OpenTelemetry OTLP/HTTP: https://opentelemetry.io/docs/specs/otlp/

Links pointing to the **latest** branch may describe syntax or features newer than the pinned images in this guide. When changing images, review release notes and compatibility requirements before applying them to the lab.
