# Building Docker Compose for Prometheus, an Application, and an Exporter

## 1. Lab Objectives and Architecture

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, a practical monitoring platform connects **metric sources**, a **collector**, a **time-series store**, and a **query layer**. This lesson builds a learning environment with Docker Compose containing three main services:

1. **`app`**: a Python/Flask API on port 8000, self-instrumented with Counter and Histogram metrics, exposing metrics on `/metrics` and a health endpoint `/health`.
2. **`blackbox`**: Prometheus Blackbox Exporter on internal port 9115, checking the app's HTTP `/health` endpoint from outside the application process.
3. **`prometheus`**: server scraping metrics from itself, the application, and Blackbox Exporter; storing TSDB in a Docker named volume; serving the PromQL UI on port 9090.

The two approaches to monitoring the application complement each other: **white-box** collects metrics actively exposed by the application (request count, latency), while **black-box** checks an HTTP endpoint from the perspective of a client inside the Compose network. Blackbox Exporter here is a specialized prober measuring reachability and does not replace application instrumentation.

```mermaid
flowchart LR
    U["User / test client"] -->|HTTP :8000| A["app<br/>Flask :8000"]
    A -->|/metrics| P["prometheus<br/>:9090"]
    P -->|scrape /metrics| A
    P -->|scrape /metrics| B["blackbox<br/>:9115"]
    P -->|scrape /probe?target=...| B
    B -->|HTTP GET /health| A
    P --> T[("TSDB<br/>named volume")]
    P --> Q["PromQL UI / HTTP API"]
    Q --> G["Grafana<br/>(optional integration)"]
```

The `app → prometheus` arrow in the diagram denotes the **metric source → storage** relationship, not the application pushing samples into Prometheus. In actual execution, **Prometheus actively makes HTTP GET `/metrics` requests** on a schedule (the *pull* model). Likewise, Prometheus calls `/probe` on the exporter, and the exporter issues the HTTP request to the application.

### Expected Outcomes

- Access the application at `http://localhost:8000/` and Prometheus at `http://localhost:9090/` on the host running Docker.
- Prometheus **Status → Targets** displays jobs `prometheus`, `demo-app`, `blackbox-exporter`, and `app-http-probe`.
- Querying `up{job="demo-app"}` returns `1` when Prometheus successfully scrapes the app's metrics endpoint.
- Querying `probe_success{job="app-http-probe"}` returns `1` when the exporter succeeds in calling `/health`.
- After exercising business endpoints, `demo_http_requests_total` and `demo_http_request_duration_seconds_bucket` contain queryable samples.

## 2. Prerequisites and Sample Versions

Requires Docker Engine or Docker Desktop running **Linux containers**, along with the **Docker Compose V2** plugin (`docker compose`, with a space). The machine needs sufficient resources for three containers and host ports 8000 and 9090 free.

| Component | Example Used in Lesson | Notes |
|---|---|---|
| Prometheus | `prom/prometheus:v3.5.5` | Example version pin in the 3.5 LTS branch; select a tested tag in real environments |
| Blackbox Exporter | `prom/blackbox-exporter:v0.29.1` | Pin tag for controlled configuration changes |
| Python | `python:3.13-slim` | App image built locally from Dockerfile |
| Flask | `3.1.1` | Framework for demo API |
| prometheus-client | `0.22.1` | Python client library exposing Prometheus-formatted metrics |

These tags are **reference versions**, not an implication that they remain the latest forever. In production systems, check compatibility, apply security patches, and consider pinning **image digests** for strict reproducibility. This lesson uses only standard features: static targets, exporter HTTP probes, and local TSDB.

Check Docker before starting:

```powershell
docker version
docker compose version
```

If commands fail, inspect Docker Desktop/daemon or Docker permissions before creating the stack. On Windows PowerShell, when making HTTP calls in later steps, use `curl.exe` to avoid PowerShell 5.1's `curl` alias.

## 3. Project Structure

Create a dedicated working directory, e.g., `prometheus-compose-lab`, with these files:

```text
prometheus-compose-lab/
├── compose.yaml
├── prometheus/
│   └── prometheus.yml
├── blackbox/
│   └── blackbox.yml
└── app/
    ├── Dockerfile
    ├── requirements.txt
    └── app.py
```

Note: the configuration blocks below represent the **contents of the sample files inside the lab directory**. They must be placed at the exact relative paths shown in the tree above. `compose.yaml` alone cannot replace `prometheus.yml` or `app.py`: each serves a distinct role.

## 4. `compose.yaml`: Launching the Three Services

Create `compose.yaml` in the root directory:

```yaml
services:
  app:
    build:
      context: ./app
    ports:
      - "127.0.0.1:8000:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 6
      start_period: 5s
    restart: unless-stopped

  blackbox:
    image: prom/blackbox-exporter:v0.29.1
    command:
      - "--config.file=/etc/blackbox_exporter/blackbox.yml"
    volumes:
      - ./blackbox/blackbox.yml:/etc/blackbox_exporter/blackbox.yml:ro
    expose:
      - "9115"
    restart: unless-stopped

  prometheus:
    image: prom/prometheus:v3.5.5
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
      - "--storage.tsdb.retention.time=7d"
    depends_on:
      app:
        condition: service_healthy
      blackbox:
        condition: service_started
    restart: unless-stopped

volumes:
  prometheus-data:
```

### Why Is Each Part Needed?

| Setting | Effect |
|---|---|
| `build.context: ./app` | Builds the application from the Dockerfile in `app/` |
| `127.0.0.1:8000:8000` and `127.0.0.1:9090:9090` | Publishes app and Prometheus ports only to **host loopback**, suitable for local labs |
| `expose: "9115"` | Documents the exporter port for containers on the same network; **does not publish** port 9115 to the host |
| `:ro` bind mounts | Lets Prometheus and exporter read host configurations without modifying files |
| `prometheus-data:/prometheus` | Stores TSDB on a named volume so data persists across container recreation |
| `--storage.tsdb.retention.time=7d` | Retains local data up to the configured time limit, alongside any other limits |
| `depends_on + service_healthy` | Waits for the app to pass its healthcheck before starting Prometheus |
| `restart: unless-stopped` | Instructs Docker to restart the container on process error or daemon restart, unless explicitly stopped |

You do not need to declare `networks` for the three services to communicate: Docker Compose creates a default **internal network** and provides DNS resolution by **service name**. From the Prometheus container, the app's address is `http://app:8000`, **not `http://localhost:8000`** (because `localhost` inside a container refers to that container itself).

`depends_on` only coordinates **startup order** and can wait for a declared healthcheck; it does not replace availability monitoring or app self-healing if another container dies mid-run. Prometheus still reports target down when scraping fails.

## 5. `prometheus/prometheus.yml`: Scraping and Relabeling

Create `prometheus/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  # Prometheus self-monitoring.
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  # White-box: app exposes /metrics itself.
  - job_name: demo-app
    metrics_path: /metrics
    static_configs:
      - targets: ["app:8000"]
        labels:
          environment: lab

  # Exporter also exposes /metrics for exporter process health.
  - job_name: blackbox-exporter
    static_configs:
      - targets: ["blackbox:9115"]

  # Black-box: Prometheus asks exporter to probe the app endpoint.
  - job_name: app-http-probe
    metrics_path: /probe
    params:
      module: ["http_2xx"]
    static_configs:
      - targets:
          - "http://app:8000/health"
    relabel_configs:
      # Original target address becomes the ?target=... query parameter.
      - source_labels: [__address__]
        target_label: __param_target
      # Preserve real URL as the readable instance label.
      - source_labels: [__param_target]
        target_label: instance
      # Actual scrape request must go to the exporter.
      - target_label: __address__
        replacement: "blackbox:9115"
```

**Four jobs corresponding to four observation sources**:

1. `prometheus`: server self-metrics, e.g., `prometheus_tsdb_head_series`.
2. `demo-app`: business and runtime metrics from `app:8000/metrics`.
3. `blackbox-exporter`: operational metrics of the exporter at `blackbox:9115/metrics`.
4. `app-http-probe`: metrics of HTTP `/health` **probes** via `blackbox:9115/probe`.

### What Happens During Probe Job Relabeling?

Suppose the original target is `http://app:8000/health`. Before relabeling, Prometheus has `__address__=http://app:8000/health`. The three steps execute in order:

```text
Initial target:
  __address__    = http://app:8000/health

After rule 1:
  __param_target = http://app:8000/health

After rule 2:
  instance       = http://app:8000/health

After rule 3:
  __address__    = blackbox:9115

Actual scrape request:
  GET http://blackbox:9115/probe?module=http_2xx&target=http%3A%2F%2Fapp%3A8000%2Fhealth
```

Prometheus **scrapes the exporter**, the exporter **probes the application**, and the outcome is emitted as `probe_*` metrics. If you forget the final rule rewriting `__address__`, Prometheus sends requests to the wrong destination; if you forget `__param_target`, the exporter does not know which endpoint to probe.

**Distinguishing `up` from `probe_success`:** `up{job="app-http-probe"}=1` only proves **Prometheus successfully scraped the `/probe` endpoint**. `probe_success=0` can still happen when the exporter runs normally yet `/health` returns an error or is unreachable. To alert on whether the app is actually serving, inspect both signals.

## 6. `blackbox/blackbox.yml`: HTTP Probing

Create `blackbox/blackbox.yml`:

```yaml
modules:
  http_2xx:
    prober: http
    timeout: 5s
    http:
      method: GET
      valid_status_codes: [200]
      preferred_ip_protocol: ip4
```

The `http_2xx` module sends an HTTP GET to the URL passed in `target` and considers HTTP 200 successful. Setting `valid_status_codes: [200]` here is a strict choice for `/health`; this can be adjusted for other endpoints with different semantics. `preferred_ip_protocol: ip4` helps the demo prefer IPv4 inside Docker networks.

Blackbox Exporter also supports other probe types such as HTTPS, DNS, TCP, or ICMP. With ICMP, container privileges and networking are more complex; this lesson uses HTTP only to keep the stack simple and portable on Docker Desktop.

## 7. Self-Instrumented Python Application

### `app/requirements.txt`

```text
Flask==3.1.1
prometheus-client==0.22.1
```

### `app/Dockerfile`

```dockerfile
FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
EXPOSE 8000

CMD ["python", "app.py"]
```

The Dockerfile uses a Python base image, installs dependencies in the image, and runs the API on port 8000. `EXPOSE` only documents the container port; host access is governed by `ports` in Compose.

### `app/app.py`

```python
import time

from flask import Flask, Response, g, jsonify, request
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)

app = Flask(__name__)

REQUESTS = Counter(
    "demo_http_requests_total",
    "Completed business HTTP requests",
    ["method", "route", "status"],
)

LATENCY = Histogram(
    "demo_http_request_duration_seconds",
    "Time spent handling business HTTP requests",
    ["route"],
    buckets=(0.01, 0.05, 0.1, 0.3, 1.0, 5.0),
)

# Pre-initialize finite combinations so Counters start at 0 before the first request.
for route, status in [
    ("/", "200"),
    ("/orders", "200"),
    ("/fail", "503"),
]:
    REQUESTS.labels(method="GET", route=route, status=status)
    LATENCY.labels(route=route)


@app.before_request
def start_timer():
    g.started_at = time.perf_counter()


@app.after_request
def observe_request(response):
    # Exclude scrape/probe traffic from business request metrics.
    if request.path in ("/metrics", "/health"):
        return response

    # Use route template rather than dynamic URLs containing IDs or query strings.
    route = request.url_rule.rule if request.url_rule else "unmatched"
    REQUESTS.labels(
        method=request.method,
        route=route,
        status=str(response.status_code),
    ).inc()
    LATENCY.labels(route=route).observe(
        max(time.perf_counter() - g.started_at, 0.0)
    )
    return response


@app.get("/")
def index():
    return jsonify(service="orders-api", message="hello")


@app.get("/orders")
def orders():
    return jsonify(orders=[{"id": 1}, {"id": 2}])


@app.get("/fail")
def fail():
    return jsonify(error="simulated failure"), 503


@app.get("/health")
def health():
    return "ok", 200


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)


if __name__ == "__main__":
    # Suitable for lab only; production requires an appropriate WSGI server.
    app.run(host="0.0.0.0", port=8000)
```

Every completed business request increments Counter `demo_http_requests_total` and records a latency observation in Histogram. Using `request.url_rule.rule` keeps the `route` label stable, reducing the risk of creating a new series per dynamic URL. `/fail` returns HTTP 503 to test error queries; this is an **intentional simulated failure**, not a broken container.

The application **excludes `/metrics` and `/health` requests** from business metrics. Counting them would cause periodic scrapes/probes to create artificial traffic on dashboards. In production, clearly decide which endpoints fall under SLI/SLO scope.

## 8. Starting Up, Validating Config, and Generating Traffic

Run the following commands **inside `prometheus-compose-lab`**, where `compose.yaml` resides. HTTP examples below use `curl.exe` on Windows PowerShell; on macOS/Linux replace with `curl`.

### Step 1 — Validate Compose Configuration

```powershell
docker compose config -q
```

This checks Compose structure and merges configs; it does **not** prove `prometheus.yml` or `blackbox.yml` are completely valid. Fix any YAML errors before starting.

### Step 2 — Validate Prometheus Config with `promtool`

```powershell
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
```

This spins up a short-lived container from the Prometheus image, reusing the `prometheus` service's bind mounts to check the file with `promtool`. This validates Prometheus configuration syntax/semantics; verifying **target reachability** still requires running the stack.

### Step 3 — Build and Run All Three Services

```powershell
docker compose up -d --build
docker compose ps
```

Compose builds `app` and starts the services. Because Prometheus depends on `app` being healthy, Prometheus starts once the healthcheck passes. Once running, Prometheus scrapes according to `scrape_interval: 15s`. Check logs:

```powershell
docker compose logs --tail=50 prometheus
docker compose logs --tail=50 blackbox
docker compose logs --tail=50 app
```

### Step 4 — Check HTTP and Metrics

```powershell
curl.exe -fsS http://127.0.0.1:8000/health
curl.exe -fsS http://127.0.0.1:8000/metrics
curl.exe -fsS http://127.0.0.1:9090/-/ready
```

Expected outcomes: `/health` returns `ok`, `/metrics` contains `demo_http_requests_total`, `demo_http_request_duration_seconds_bucket`, and runtime metrics, while `/-/ready` returns HTTP 200 when Prometheus is ready to serve queries.

Next, call endpoints to generate business observations:

```powershell
curl.exe -fsS http://127.0.0.1:8000/
curl.exe -fsS http://127.0.0.1:8000/orders
curl.exe -s http://127.0.0.1:8000/fail
```

The last command is expected to return **HTTP 503**, so the example omits `-f` on `/fail`. This tests the `status="503"` label. Repeat the success/error calls for a few minutes if you want to observe rates via `rate(...[5m])`.

### Step 5 — Access UI and API

Open the interfaces:

- `http://127.0.0.1:9090/`: run PromQL expressions, view graphs.
- `http://127.0.0.1:9090/targets`: check scrape status of all four jobs (depending on UI version, located under **Status → Targets**).

Or use the HTTP API for quick queries:

```powershell
curl.exe -G -s --data-urlencode "query=up" http://127.0.0.1:9090/api/v1/query
curl.exe -G -s --data-urlencode "query=probe_success" http://127.0.0.1:9090/api/v1/query
```

The API returns JSON with `status` and `data.result`; multiple results may appear across jobs/instances. These are instant queries, so successful scrapes must have completed before data appears.

## 9. Practicing Three Signal Layers in PromQL

### A. Is Prometheus Collecting Metrics?

```promql
up{job="demo-app"}
up{job="prometheus"}
up{job="blackbox-exporter"}
up{job="app-http-probe"}
```

`up=1` means the last scrape of **that target** succeeded; `up=0` means scraping failed. `up` itself does not tell you whether the API is handling business logic correctly.

### B. Is the HTTP Endpoint Returning the Expected Result?

```promql
probe_success{job="app-http-probe"}
probe_http_status_code{job="app-http-probe"}
probe_duration_seconds{job="app-http-probe"}
```

`probe_success=1` means the probe passed according to the module; `probe_http_status_code` shows the observed HTTP code if the probe reached HTTP; `probe_duration_seconds` shows probe duration. **An API whose `/health` returns 200 can still return 503 on `/fail`**: a probe checks only the configured URL, not every business path.

### C. How Many Requests and What Latency Does the API Have?

```promql
# Cumulative total (per route, status, instance combination)
demo_http_requests_total{job="demo-app"}

# Requests/sec across all business requests
sum(rate(demo_http_requests_total{job="demo-app"}[5m]))

# Requests/sec by HTTP status code
sum by (status) (
  rate(demo_http_requests_total{job="demo-app"}[5m])
)

# 5xx ratio (meaningful only when traffic exists)
sum(rate(demo_http_requests_total{job="demo-app",status=~"5.."}[5m]))
/
sum(rate(demo_http_requests_total{job="demo-app"}[5m]))

# P95 latency per route from classic histogram
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(demo_http_request_duration_seconds_bucket{job="demo-app"}[5m])
  )
)
```

Histograms produce `_bucket`, `_sum`, and `_count` series. To compute p95 from a classic histogram, you must preserve the `le` label during aggregation; the result is a **bucket-based estimate**, not an exact percentile. Before sufficient requests or at least two samples exist in the `5m` window, expressions may return no meaningful result.

### D. Separating Failure Types

| Observation | Likely Cause | What to Check |
|---|---|---|
| `up{job="demo-app"}=0` | Prometheus cannot scrape app `/metrics` | Endpoint, DNS, network, timeout, parser error |
| `up{job="app-http-probe"}=1` yet `probe_success=0` | Exporter returns metrics fine, **HTTP probe failed** | `/health`, DNS from exporter, HTTP status |
| `up{job="demo-app"}=1` yet `demo_http_requests_total` absent | App scraped but expected metric missing | Instrumentation, metric name, relabeling |
| `up=1`, `probe_success=1`, and `status="503"` rises | Metrics/probe work yet another endpoint has business errors | Counter by `status`, logs, traces |
| `rate()` query empty after startup | Insufficient samples in window or filter mismatch | Instant selector, labels, scrape timing |

**Never conflate `up`, `probe_success`, and business metrics.** Each signal measures a different segment along the path from data source to Prometheus.

## 10. Investigating Compose Configuration and Internal Networking

### Common Error: Using `localhost` in `prometheus.yml`

If you configure:

```yaml
static_configs:
  - targets: ["localhost:8000"]
```

then Prometheus looks for port 8000 **inside the Prometheus container itself**, not the app container. Change the target to `app:8000`. Apply the same rule for the exporter: use `blackbox:9115`, not `localhost:9115` inside Prometheus configuration.

### Error: Blackbox Job Shows UP Yet Probe Failed

These are two separate layers. Inspect `probe_success`, `probe_http_status_code`, and exporter logs. If `up{job="app-http-probe"}=1` yet `probe_success=0`, Prometheus read the exporter's metric response, while the exporter failed probe conditions. Verify the `http_2xx` module matches config, `target` URL, hostname, path, and returned status.

### Error: `prometheus` Fails to Start Due to YAML

```powershell
docker compose logs prometheus
docker compose config -q
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
```

Read log errors to identify the config file, field name, or bind-mount read permissions. **Prometheus 3.x requires an appropriate HTTP `Content-Type`** from scraped endpoints; in the Python example, the client library's `CONTENT_TYPE_LATEST` is used to return the proper exposition format.

### Error: Edited `prometheus.yml` Yet Targets Haven't Updated

Editing a bind-mounted host file **does not automatically trigger Prometheus to reload**. The simple lab approach is:

```powershell
docker compose run --rm --no-deps --entrypoint /bin/promtool prometheus check config /etc/prometheus/prometheus.yml
docker compose restart prometheus
```

Restarting loads the new configuration and reuses the TSDB named volume. `POST /-/reload` works only when the server enables `--web.enable-lifecycle`; this lesson leaves that feature off. To support zero-restart reloads in real environments, configure a controlled reload mechanism.

### Error: Edited `app.py` Yet Behavior Unchanged

The application is **COPIED into the image at build time**, not bind-mounted as source code. After modifying code, rebuild:

```powershell
docker compose up -d --build app
```

Prometheus resumes scraping the target once the app recovers. If a Counter resets after restart, `rate()` is designed to handle resets; never subtract two counter values manually.

## 11. TSDB Data, Container Lifecycles, and Security

To stop the stack while keeping the named volume:

```powershell
docker compose down
```

This removes Compose containers and networks while **preserving the `prometheus-data` named volume**, unless explicitly removed separately. When running `docker compose up -d` again, Prometheus reads the existing TSDB data from the volume.

**Delete test data** only when certain history is no longer needed:

```powershell
docker compose down --volumes
```

Passing `--volumes` deletes named volumes created by the stack along with their contents; **do not use in environments with data you need to keep**. A 7-day retention setting does not replace backups or long-term storage design.

### Security and Scalability

- Examples publish ports 8000/9090 only on host `127.0.0.1`. For remote access, design appropriate bind addresses, firewalls, TLS, and authentication; **never expose Prometheus UI publicly on the Internet**.
- Do not mount `/var/run/docker.sock` or enable `privileged` for this lab: none of the three services require those privileges.
- `restart: unless-stopped` restarts crashed containers, but is not HA. Production requires container monitoring, CPU/RAM/disk monitoring, and backup/recovery procedures.
- Local TSDB sits in a **named volume**. With multi-replica Prometheus, never mount the same TSDB directory for concurrent writes; each Prometheus needs separate storage and an appropriate HA/remote storage strategy.
- As series grow, track `prometheus_tsdb_head_series`, `scrape_samples_scraped`, and scrape duration. Never put `user_id`/`request_id`/dynamic URLs in labels, as they cause high cardinality.
- If adding Grafana to the **same Compose network**, the Prometheus data source URL is `http://prometheus:9090`; if Grafana runs directly on the host, use `http://127.0.0.1:9090`. Access paths must be determined from **where Grafana runs**.

## 12. Extension Exercises

### Exercise A — Business Endpoint Fails While Probe Succeeds

Call `/fail` multiple times while Blackbox Exporter continues probing `/health`.

**Question:** Which series change and why?

**Hint:** Counter `demo_http_requests_total{status="503"}` increases; `probe_success` for `/health` can stay at 1. This shows a simple healthcheck does not cover all business failures. You can add probes or SLI metrics for critical flows, but define the monitoring goal clearly.

### Exercise B — Add a Black-Box Endpoint

To also probe `http://app:8000/orders`, add the URL to `static_configs.targets` of job `app-http-probe` in `prometheus.yml`, validate with `promtool`, and restart Prometheus.

**Outcome:** Job `app-http-probe` gains a second target with `instance` set to the `/orders` URL; `probe_success` is tracked per URL. Note that probing an endpoint sends requests to the app, so if business requests are metered, those probes may appear in the app's Counter.

### Exercise C — Application Disconnection

Stop just the app:

```powershell
docker compose stop app
```

**Prediction:** After a few scrape intervals, `up{job="demo-app"}` drops to 0; `probe_success` of `app-http-probe` drops to 0 if the exporter stays up; `up{job="blackbox-exporter"}` can remain 1.

Restore:

```powershell
docker compose start app
docker compose ps
```

### Exercise D — Changing Labels and Checking Cardinality

Add a `method` label to the Histogram or add another valid route template. Rebuild the app, query `count(demo_http_request_duration_seconds_bucket)`, and compare against the previous series count.

**Explanation:** With classic histograms, each additional label combination creates **one series per bucket plus `_sum`/`_count` series**. A per-request-ID label creates massive series counts and is unsuitable for metrics.

## 13. Lab Completion Checklist

1. Docker Compose runs cleanly; `docker compose config -q` reports no errors.
2. Prometheus configuration passes `promtool check config`.
3. Service `app` returns 200 on `/health` and exposes Counter/Histogram on `/metrics`.
4. Blackbox Exporter loads module `http_2xx` and probes internal URL `http://app:8000/health`.
5. Prometheus has all four jobs and scrapes all required targets.
6. `up{job="demo-app"}` and `probe_success{job="app-http-probe"}` emit accurate signals.
7. Calling `/orders` and `/fail` updates business series; `rate()` works once enough samples accumulate.
8. `prometheus-data` retains data across container restarts/recreation within retention limits.
9. You can diagnose **scrape failures**, **probe failures**, **503 API responses**, and **missing metrics** using distinct queries.
10. Exporters are not exposed to the Internet, high-cardinality labels are avoided, and differences between demo and production deployments are clear.

### Official References

- [Prometheus – Installation using Docker](https://prometheus.io/docs/prometheus/latest/installation/)
- [Prometheus – Configuration and scrape jobs](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Management API: health, ready, and reload](https://prometheus.io/docs/prometheus/latest/management_api/)
- [Prometheus – promtool check config](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Blackbox Exporter – README and relabeling](https://github.com/prometheus/blackbox_exporter)
- [Docker Compose – Startup order and healthcheck](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Compose – Service specification](https://docs.docker.com/reference/compose-file/services/)
