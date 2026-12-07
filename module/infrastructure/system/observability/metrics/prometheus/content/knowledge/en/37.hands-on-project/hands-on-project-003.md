# Generating Load to Measure Traffic, Error Rate, and Latency Distribution

## Objectives and Deliverables

An HTTP service may return **200 OK** during normal operation, return **503** when a downstream dependency fails, and return **200 slowly** when resources are under contention. Under increasing load, looking only at CPU or raw request counts is not enough. Operators need to answer simultaneously: how many requests per second the service is handling (**traffic**), how many requests are failing (**errors**), and how response times are distributed (**latency distribution**). These three signals must be measured from **data with proper labels, units, and time windows**, not based on a single average number.

This is a comprehensive hands-on project in the **OBSERVABILITY_METRICS_PROMETHEUS** module: connecting time-series metric collection, scrape/config, label design, PromQL, recording/alerting rules, Grafana, TSDB, capacity, and performance. The exercise uses **Prometheus server mode**, an **instrumented sample Python HTTP application**, and **Grafana k6** for controlled load generation. The techniques transfer to Go/Java/Node.js and other orchestrators, while the sample files are structured so learners can reproduce the lab independently.

After completing this project, learners will be able to:

1. Design a request counter with stable labels and measure **RPS** using `rate`.
2. Measure the **5xx error rate** (errors/s) and **error ratio** (errors ÷ total) over the same job/route/time window.
3. Distinguish between **HTTP errors**, **network/timeout errors**, **expected k6 failures**, and **business failures**.
4. Instrument a classic histogram with appropriate seconds buckets, and compute `p50/p95/p99`, average latency, bucket fractions, and latency SLOs.
5. Explain why percentiles are **bucket-based estimates** and why p95 values must not be summed or averaged across instances.
6. Use k6 `constant-arrival-rate` to generate three phases **baseline → degraded → recovery** at a fixed arrival rate, controlling VUs and `dropped_iterations`.
7. Cross-check client-side k6 metrics against server-side Prometheus metrics, explaining discrepancies caused by time windows, scraping, connection errors, dropped iterations, and measuring latency at different points.
8. Write recording rules and alerting rules with minimum traffic guards, verify `for`/pending/firing states, and avoid false positives when no data is present.
9. Build a traffic/errors/duration histogram dashboard with proper labels, units, legends, and annotations.
10. Perform rough calculations of TSDB series cardinality/scrape samples and identify unbounded labels such as `request_id` or raw URLs.
11. Perform baseline measurements, controlled fault injection, recovery verification, and write an expected/actual report.
12. Complete quantitative exercises and explain cases involving missing data, missed load targets, sampling, and shifting latency distributions.

**Deliverables:** application/Prometheus/k6 configuration files following the templates, a three-phase results table, reproducible PromQL expressions, dashboard screenshots or panel JSON, at least two tested alerting rules, a discrepancy triage runbook, and an evidence-based conclusion report.

> **Safety and integrity:** Run only on **localhost, lab containers, or an authorized staging environment**. Do not direct k6 load at public domains, production services, third-party services, or accounts containing real data. The 503 and latency endpoints in this exercise are **intentional behaviors of the lab application**, not vulnerabilities to exploit. Do not generate load beyond your machine's capacity, do not attempt to fill PVCs/TSDB, and do not send test alerts into production paging systems. Configuration snippets/commands here are **instructional templates**, not yet executed on the learner's system; runtime results must be verified when running the lab.

## 1. Problem Statement, Hypotheses, and Acceptance Criteria

### 1.1. Scenario

The `demo-api` service serves the `GET /work` endpoint. Learners want to measure:

- **Baseline phase:** target request rate around **10 requests/s**, HTTP 200, short latency.
- **Degraded phase:** request rate around **20 requests/s**; intentionally causing roughly **15%** of requests to return 503 and **20%** of requests to respond slower than baseline.
- **Recovery phase:** returning to around **10 requests/s**, with no errors or slow requests intentionally triggered by k6.

These percentages are **probability distributions** in the k6 script. Observed ratios in any short window may differ from 15%/20%; exact matches are not expected.

### 1.2. Quantities to Distinguish

| Quantity | Symbol | Unit | Primary Measurement Source |
|---|---|---|---|
| Request throughput | `R` | requests/s | `rate(demo_http_requests_total[5m])` |
| Server 5xx throughput | `E` | errors/s | `rate(...{status=~"5.."}[5m])` |
| Server error ratio | `E/R` | 0–1 or % | Counters over the same window |
| Success fraction | `1-E/R` | 0–1 or % | Once success is defined |
| Average server latency | `Σduration / count` | seconds/request | Histogram `_sum` / `_count` |
| Latency p95 | `Q(0.95)` | seconds | `histogram_quantile` on histogram buckets |
| Fraction ≤ 300 ms | `F(0.3)` | 0–1 or % | Bucket `le="0.3"` / count |
| Target arrival rate | `λ` | iterations/s | k6 `rate` in executor |
| Achieved load | `A` | actual requests/s | k6 HTTP requests and server Counter |
| Dropped iterations | `D` | iterations | k6 `dropped_iterations` |

**Important:** one k6 iteration in this scenario sends **exactly one HTTP request**. If you modify the script to send multiple HTTP requests per iteration, `iterations/s` is no longer equivalent to `requests/s`.

### 1.3. Testable Scientific Hypotheses

**H1 — Traffic:** when k6 increases the arrival rate from 10 → 20 iterations/s without dropping iterations, Prometheus server-side RPS increases accordingly once the window stabilizes.

**H2 — Errors:** during the degraded phase, the 503 Counter increases; the 5xx error ratio rises from near 0% to near 15%, subject to probabilistic/sampling variation.

**H3 — Latency:** histogram p95 increases because roughly 20% of requests are intentionally slow; the mean also increases, though it does not represent the tail well.

**H4 — Recovery:** after injection stops, error rate and p95 **do not immediately return to baseline in a `rate[5m]` query** because the window still contains samples from the degraded phase; once the window washes out, metrics converge back toward baseline if the service recovers and full data is collected.

**H5 — Measurement integrity:** if `dropped_iterations` increases or target scrapes fail, you must not conclude that the target actually received the configured k6 load.

### 1.4. Recommended Acceptance Thresholds for the Lab

| Check | Passing Level in Lab | Explanation |
|---|---|---|
| Target availability | `up{job="demo-api"}=1` during normal measurement | Proves scraping succeeds |
| Metric names | Counter and classic histogram have `_bucket/_sum/_count` | Instrumentation is correct |
| Baseline traffic | Near 10 RPS after warm-up | Need not equal 10 every second |
| Degraded traffic | Near 20 RPS if no dropped iterations | Under load, k6 might miss target |
| Baseline 5xx | Near 0% | Count `/work` only |
| Degraded 5xx | Around 15% (allowing statistical variance) | Do not force exact equality |
| Degraded p95 | Significantly higher than baseline | Histogram is an **estimate** |
| Recovery | 5xx → near 0%, p95 drops after the rate window | Not instantaneous |
| k6 health | `dropped_iterations` equals 0 or is clearly explained | Do not hide under-delivery of load |
| Security | Ports bound to localhost only and load target within lab | No out-of-scope traffic |

If a condition is not satisfied, record **NOT_MET**; do not alter expected values after inspecting the charts to make the run look successful.

### 1.5. Prerequisites

Learners should be familiar with Counter/Gauge/Histogram, `rate`/`sum by`, `histogram_quantile`, `scrape_interval`, labels, Docker Compose, and using the Prometheus expression browser. Grafana is not required upfront: every essential indicator can be measured via the Prometheus UI/HTTP API.

### 1.6. Why Is This a Project Rather Than a Simple Benchmark Script?

A typical benchmark reports a single line such as “RPS=500, p95=100ms”. This project requires proving the entire path:

```text
Load generator ──HTTP──▶ Application
                            │ Counter + Histogram observations
                            ▼
                         /metrics
                            │ scrape
                            ▼
                         Prometheus
                            │ PromQL, rules
                            ▼
                   Dashboard / Alerting
                            │
                            ▼
                 Triage & evidence report
```

Each layer can diverge: k6 scheduling 20/s does not guarantee the application receives 20/s; a Counter incrementing does not guarantee Prometheus scraped every sample; a firing rule does not guarantee Alertmanager sent a notification.

## 2. Measurement Design Before Writing Code

### 2.1. Defining a Request

In this lab, a **request** is one completed execution of the `GET /work` handler, regardless of whether it returns HTTP 200 or 503. `/metrics` and `/healthz` are **not** counted in the application request counter so scraping/polling does not distort user traffic.

### 2.2. Defining an HTTP Error

A **server error** is a status code in `5xx`, specifically 503 in this lab. In real systems, 4xx codes may be client errors, business validations, or a type of failure under an SLO; **do not automatically lump every non-2xx into “system errors”** without defining policy first.

### 2.3. Defining Latency

The application measures duration from handler entry for `/work` until the response body is written (using a monotonic clock). k6 measures HTTP duration from the client perspective, including network/proxy/queuing and other overhead. The two numbers **do not have to be equal**.

### 2.4. Distribution Across the Three Request Groups

| Scenario | Status | Intentional Delay | Role |
|---|---:|---:|---|
| `ok` | 200 | ~25 ms | Baseline/healthy traffic |
| `slow` | 200 | ~400 ms | Produces tail latency |
| `error` | 503 | ~60 ms | Produces server-side 5xx |

The intentional delay is only the fixed part; actual duration will be slightly higher due to thread scheduling/serialization/networking. Do not interpret `p95=400ms` as an exact consequence of `sleep(0.4)`.

### 2.5. Keeping Labels Bounded

| Metric | Labels | Expected Cardinality |
|---|---|---|
| `demo_http_requests_total` | `route,method,status` | 1 route × 1 method × 4 initialized statuses |
| `demo_http_request_duration_seconds_bucket` | `route,method,le` | 1 route × 1 method × number of bucket bounds + `+Inf` |
| `demo_http_request_duration_seconds_sum` | `route,method` | 1 |
| `demo_http_request_duration_seconds_count` | `route,method` | 1 |

Do not use `request_id`, timestamps, raw `?scenario=...`, user IDs, full paths containing UUIDs, or client IPs as metric labels. `scenario` is a **lab control input**, not a label in backend metrics.

### 2.6. Choosing Buckets Aligned with the SLO

The classic histogram uses boundaries in seconds:

```text
0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1, 2, +Inf
```

Bucket `le="0.3"` lets us directly measure the fraction of requests with server latency ≤300ms. `0.5` captures the 400ms slow requests. Choosing domain-appropriate boundaries matters more than adding hundreds of buckets just to make charts look smooth.

### 2.7. Cumulative Buckets

In a classic histogram, `bucket{le="0.3"}` holds the count of observations **≤0.3s**, and `bucket{le="0.5"}` also includes all observations ≤0.3s. They are **not** disjoint ranges that can be added directly.

### 2.8. Illustrative SLOs

Assume the project targets:

- **Availability/error:** 5xx ratio under 1% given sufficient traffic.
- **Latency:** at least 95% of requests served within **≤300ms**.

These are **hypothetical lab targets** used to test alerts and dashboards, not universal SLOs for all services.

## 3. Architecture and Connectivity Diagram

### 3.1. Components

```mermaid
flowchart LR
  K["Grafana k6<br/>3 phases, arrival-rate"] -->|GET /work| A["demo-api<br/>Python HTTP"]
  A -->|/metrics| P["Prometheus<br/>5s scrape"]
  P --> R["Recording + Alerting Rules"]
  P --> Q["Expression Browser / HTTP API"]
  P --> G["Grafana (optional)"]
  R --> G
  K --> L["k6 summary + logs"]
  Q --> B["Results table and report"]
  L --> B
  G --> B
```

The diagram shows the logical flow: Prometheus **actively scrapes** `/metrics` from demo-api; the application does not push Counters/Histograms to Prometheus in this exercise. k6 calls `/work` independently of Prometheus.

### 3.2. Networking

- Inside Docker Compose, hostname `demo-api:8000` is used **between containers** on the project's default network.
- On the learner's host, `http://127.0.0.1:8000` is the demo endpoint when Docker ports bind to loopback.
- Prometheus UI is at `http://127.0.0.1:9090`.
- `/metrics` must not be exposed to the public internet. If Grafana is also enabled, allow access only from the lab network.
- k6 must call **`demo-api:8000` from inside its container**, not `localhost:8000`, because localhost inside the k6 container refers to the k6 container itself.

### 3.3. Where to Store Result Records

Keep separate logs for each run, including:

```text
start UTC / end UTC
git revision of the lab example
Prometheus image tag / k6 image tag / Python version
scrape interval / rule evaluation interval
k6 target arrival rates and scenario probabilities
actual k6 dropped_iterations, http_reqs, http_req_failed
PromQL query strings and query timestamps
expected vs actual table
limitations / anomalies / rollback
```

### 3.4. Alertmanager Is Not Needed to Observe the Three Signals

Measuring RPS, errors, and latency distribution can be done completely in the **Prometheus expression browser**. Alertmanager is only needed if you want to verify notification routing; use a **lab** Alertmanager with a test sink, never connected to production.

## 4. Reproducible Lab Directory Structure

For example, create **a dedicated learner lab directory**:

```text
prometheus-load-lab/
├── compose.yaml
├── app/
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── prometheus/
│   ├── prometheus.yml
│   └── rules.yml
└── k6/
    └── load.js
```

Each file is provided in full in the following sections. In the authoring workflow of this lesson, these snippets are **Markdown templates**, not lab files already created or executed inside the module repository.

### 4.1. Recommended Environment

| Component | Requirement | Notes |
|---|---|---|
| Docker Engine + Compose v2 | Able to run Linux containers | Docker Desktop works |
| Python | 3.12 inside container | No host Python needed when using Compose |
| `prometheus-client` | Pinned version in requirements | Classic Histogram |
| Prometheus | Server mode, pinned image tag | Avoid `latest` for reproducibility |
| Grafana k6 | Pinned container image | Arrival-rate executors |
| RAM/disk | Headroom for a few containers and lab volume | Monitor actual resource limits |
| Network | No internet needed once images are pulled/built | Do not send traffic outside the lab |

Image tags in the examples are **illustrative existing releases**, not guarantees of being latest/security-patched. In enterprise environments, pin image digests through an internal registry and follow vulnerability policies.

### 4.2. Permissions and Stop Conditions

Learners must have permission to run containers and must operate only in their own lab directory/Compose project. Stop the lab if host CPU/RAM saturates, k6 drops iterations continuously, Prometheus reports `up=0`, host disk/PVC nears capacity, or unexpected outbound network traffic occurs.

### 4.3. Before Coding: Defining the Output Contract

The application exposes:

```text
GET /healthz
  → HTTP 200, JSON {"status":"ok"}

GET /metrics
  → Prometheus text exposition, HTTP 200

GET /work?scenario=ok
  → HTTP 200, ~25ms latency

GET /work?scenario=slow
  → HTTP 200, ~400ms latency

GET /work?scenario=error
  → HTTP 503, ~60ms latency
```

The application does not randomize statuses itself; **k6 decides** the probability of each scenario. This lets you compare the load generator's input probabilities against the observed 5xx counts.

### 4.4. Preserving the Metric Contract

Metric names are a contract:

```text
demo_http_requests_total{route="/work",method="GET",status="200|503|400|500"}
demo_http_request_duration_seconds_bucket{route="/work",method="GET",le="..."}
demo_http_request_duration_seconds_sum{route="/work",method="GET"}
demo_http_request_duration_seconds_count{route="/work",method="GET"}
```

The `job="demo-api"` label is attached by Prometheus at scrape time; it is **not** a label the Python client needs to hardcode. k6 `phase`/`scenario` tags can appear in the k6 summary, but are omitted from server metrics to avoid unnecessary cardinality.

## 5. Writing the HTTP Application Instrumented with Counter + Histogram

### 5.1. File `app/requirements.txt`

```text
prometheus-client==0.21.1
```

Pinned for lab reproducibility; if using a newer version per policy, check the `Counter`/`Histogram`/`generate_latest` APIs and record the version.

### 5.2. File `app/app.py`

```python
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from prometheus_client import (
    CONTENT_TYPE_LATEST,
    Counter,
    Histogram,
    generate_latest,
)


# Counter automatically exports a metric named demo_http_requests_total.
# The status label is an HTTP status code with a finite set of values in this lab.
REQUESTS = Counter(
    "demo_http_requests",
    "Completed HTTP /work requests by route, method and status",
    ["route", "method", "status"],
)

# One observation = processing time of a single GET /work call.
# Bucket units are always seconds.
DURATION = Histogram(
    "demo_http_request_duration_seconds",
    "Server-side time spent serving HTTP /work requests",
    ["route", "method"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0, 2.0),
)

# Pre-initialize bounded series so 0 is present instead of absent before the first error.
for code in ("200", "400", "500", "503"):
    REQUESTS.labels(route="/work", method="GET", status=code).inc(0)
DURATION.labels(route="/work", method="GET")


class Handler(BaseHTTPRequestHandler):
    # Suppress per-request console logging during load tests to avoid console I/O noise.
    def log_message(self, format, *args):
        pass

    def send_bytes(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == "/metrics":
            payload = generate_latest()
            self.send_bytes(200, payload, CONTENT_TYPE_LATEST)
            return

        if parsed.path == "/healthz":
            self.send_bytes(
                200,
                b'{"status":"ok"}',
                "application/json",
            )
            return

        if parsed.path != "/work":
            self.send_bytes(
                404, b'{"error":"not found"}', "application/json"
            )
            return

        start = time.perf_counter()
        status = 500
        try:
            params = parse_qs(parsed.query)
            scenario = params.get("scenario", ["ok"])[0]

            if scenario == "ok":
                time.sleep(0.025)
                status = 200
            elif scenario == "slow":
                time.sleep(0.400)
                status = 200
            elif scenario == "error":
                time.sleep(0.060)
                status = 503
            else:
                status = 400

            body = json.dumps(
                {"scenario": scenario, "status": status}
            ).encode("utf-8")
            self.send_bytes(status, body, "application/json")
        finally:
            elapsed = time.perf_counter() - start
            REQUESTS.labels(
                route="/work", method="GET", status=str(status)
            ).inc()
            DURATION.labels(
                route="/work", method="GET"
            ).observe(elapsed)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("demo-api listening on :8000", flush=True)
    server.serve_forever()
```

### 5.3. Key Instrumentation Details

1. `Counter("demo_http_requests",...)` exposes `demo_http_requests_total` (the Python client manages the `_total` suffix).
2. `DURATION.observe(elapsed)` records **one observation** for every `/work` request processed, including 200, 400, 503, and unexpected handler errors.
3. `time.perf_counter()` is a monotonic clock suitable for measuring duration; do not use `datetime.now()` for elapsed time.
4. `/metrics` and `/healthz` do not increment the request Counter because they are handled before `/work`.
5. `scenario` is not used as a label; learners cannot identify which k6 phase caused which error from series labels alone — they must align by timeline or separate sources if a real workload requires it.
6. `ThreadingHTTPServer` is a simple HTTP server for lab use, **not** a production deployment stack or framework benchmark. Results are solely for learning measurement.
7. `finally` still updates metrics if an exception occurs while writing the response; the Counter measures handler attempts/completions inside the process, not a guarantee that the client received the payload.
8. In-process metrics reset when the container/app restarts; Prometheus `rate` on Counters handles resets, though restarts should still be recorded in your results table.

### 5.4. Recognizing Limitations of the Sample Code

The code has no request queue instrumentation, request IDs, distributed tracing, TLS termination, load balancing, client retries, or background jobs. The Histogram measures **server-side handler time**, excluding queuing before the handler is invoked. If “user-perceived latency” is needed, use k6/real-user monitoring separately.

If `self.wfile.write` fails, metrics still update via `finally`; this can produce a network failure where the HTTP status observed by the client differs from the status the handler attempted to send. This is an important source of discrepancy between **client-side failures** and **server-side 5xx**.

### 5.5. File `app/Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/app.py

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

All dependencies are strictly for lab use; in environments requiring supply-chain controls, pin image digests, use an internal registry, run as non-root user, scan images, and generate an SBOM.

### 5.6. Checking Expected `/metrics` Output

After sending one `/work?scenario=ok` request, a shortened exposition looks like:

```text
# HELP demo_http_requests_total Completed HTTP /work requests...
# TYPE demo_http_requests_total counter
demo_http_requests_total{route="/work",method="GET",status="200"} 1
demo_http_requests_total{route="/work",method="GET",status="503"} 0

# HELP demo_http_request_duration_seconds Server-side time...
# TYPE demo_http_request_duration_seconds histogram
demo_http_request_duration_seconds_bucket{route="/work",method="GET",le="0.05"} 1
demo_http_request_duration_seconds_bucket{route="/work",method="GET",le="0.3"} 1
demo_http_request_duration_seconds_bucket{route="/work",method="GET",le="+Inf"} 1
demo_http_request_duration_seconds_count{route="/work",method="GET"} 1
demo_http_request_duration_seconds_sum{route="/work",method="GET"} 0.0257
```

`0.0257` is an **illustrative value**, not a real run measurement. Intermediate buckets between `0.05` and `+Inf` are also exposed but omitted in this snippet. `200=1` assumes this is the only request so far and the app has not restarted.

### 5.7. Do Not Confuse Seconds with Milliseconds

The histogram base name ends in `_seconds`, so buckets such as `0.3` represent **0.3 seconds = 300ms**. When building a Grafana panel, set the unit to `seconds (s)`, or multiply p95 by 1000 and set the unit to milliseconds — **never** multiply by 1000 while keeping the display unit in seconds.

## 6. Standing Up the Environment with Docker Compose

### 6.1. File `compose.yaml`

```yaml
services:
  demo-api:
    build:
      context: ./app
    ports:
      - "127.0.0.1:8000:8000"
    mem_limit: 512m
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5

  prometheus:
    image: prom/prometheus:v3.5.0
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./prometheus/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - ./prometheus/rules.yml:/etc/prometheus/rules.yml:ro
      - prometheus_data:/prometheus
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
      - "--storage.tsdb.retention.time=1d"
    depends_on:
      demo-api:
        condition: service_healthy

  k6:
    image: ghcr.io/grafana/k6:0.54.0
    profiles:
      - load
    volumes:
      - ./k6/load.js:/scripts/load.js:ro
    environment:
      BASE_URL: http://demo-api:8000
    command:
      - run
      - /scripts/load.js
    depends_on:
      demo-api:
        condition: service_healthy

volumes:
  prometheus_data:
```

### 6.2. Why Bind to Localhost?

`127.0.0.1:8000:8000` and `127.0.0.1:9090:9090` publish host ports only on the Docker host's IPv4 loopback address. Containers can still communicate over the Compose network by service name. **Do not arbitrarily change to `0.0.0.0` or drop the prefix** if your environment forbids external hosts from reaching the lab.

On Docker Desktop or certain remote Docker engine setups, host IP publishing behavior may differ; verify port reachability against your host's tooling and network policy.

### 6.3. Why k6 Uses `profiles`

`k6` is placed under the `load` profile so regular `docker compose up -d` does not generate load automatically. It only runs when the learner explicitly invokes `docker compose run --rm k6`, preventing accidental load blasts on stack startup.

### 6.4. Persistent Prometheus Storage in the Lab

`prometheus_data` is a **named volume** persisting TSDB data across stack restarts; a subsequent demo run can still see earlier data within the 1-day retention window. Therefore, record the test start UTC timestamp or use a separate Compose project per lab to avoid mixing runs. Never blindly run `down -v` in production; deleting volumes is a data-loss operation.

### 6.5. Pinning Versions

Tags `prom/prometheus:v3.5.0` and `ghcr.io/grafana/k6:0.54.0` serve as specific versioned examples, **not operational recommendations for the latest release**. When implementing in practice, verify image availability, security policies/patches, and CLI compatibility, and pin digests for your environment. Never use `latest` in reproducible benchmark exercises.

### 6.6. Container Resource Ceilings Are Not Total Host Caps

`mem_limit: 512m` limits only the demo-api service. k6 and Prometheus still consume host resources. If your lab machine is small or under resource pressure, reduce `rate`/`preAllocatedVUs` rather than raising limits until OOM occurs. Never run load tests alongside production workloads on the same host.

### 6.7. Startup Order

From the `prometheus-load-lab/` directory containing `compose.yaml` and the sample files:

```bash
docker compose config
docker compose up -d --build demo-api prometheus
docker compose ps
```

`docker compose config` validates the Compose schema, **not Prometheus rules or the Python app**; validate those separately with `promtool` and health checks.

### 6.8. Inspecting Logs Selectively

```bash
docker compose logs --tail=80 demo-api
docker compose logs --tail=80 prometheus
```

Do not dump full logs during long load runs if logs contain sensitive data or console I/O could degrade performance.

### 6.9. Stopping the Stack Within Scope

```bash
docker compose stop
docker compose down
```

`down` preserves named volumes by default. Do not run `docker system prune --volumes` or `docker compose down -v` without confirming which lab data is safe to remove.

## 7. Configuring Prometheus Scrape and Rule Files

### 7.1. File `prometheus/prometheus.yml`

```yaml
global:
  scrape_interval: 5s
  scrape_timeout: 4s
  evaluation_interval: 15s

rule_files:
  - /etc/prometheus/rules.yml

scrape_configs:
  - job_name: demo-api
    metrics_path: /metrics
    static_configs:
      - targets:
          - demo-api:8000
        labels:
          service: demo-api
          environment: lab

  - job_name: prometheus-self
    static_configs:
      - targets:
          - localhost:9090
```

`scrape_interval: 5s` is chosen **strictly for a short lab** to provide dense samples for charts; production typically balances 15s/30s/60s or organizational standards. `scrape_timeout` must be smaller than the interval. `evaluation_interval: 15s` evaluates recording/alerting rules regularly without needing evaluation on every request.

### 7.2. Target Name Inside the Docker Network

The Prometheus container scrapes `demo-api:8000/metrics`. Prometheus's `localhost:9090` targets the **Prometheus container itself** for self-scraping. Using `localhost:8000` inside the Prometheus container would fail because `demo-api` runs in a separate container.

### 7.3. Labels Added at Scrape Time

Python instruments `route`, `method`, and `status`; Prometheus adds `job="demo-api"`, `instance="demo-api:8000"`, `service="demo-api"`, and `environment="lab"`. In queries, aggregate by `job,route` or appropriate labels; do not rely on a `phase` label — Python does not emit it.

### 7.4. Can the Rule File Start Empty?

Compose mounts `/etc/prometheus/rules.yml` from the host; the file must **exist** before starting the container. To test scraping before writing rules, you can initialize it with:

```yaml
groups: []
```

Then add rule definitions in Section 16 and reload/restart Prometheus **in the lab**. With the current config lacking the lifecycle endpoint, the simplest way after editing the rule file is `docker compose restart prometheus`; administrators controlling the process can also send SIGHUP. Enabling `--web.enable-lifecycle` publicly is not recommended.

### 7.5. Why Self-Scrape?

Learners should also monitor the health of the measurement tool itself:

```promql
up{job="prometheus-self"}

rate(prometheus_tsdb_head_samples_appended_total[5m])

rate(prometheus_rule_evaluation_failures_total[5m])
```

An empty traffic dashboard might be caused by Prometheus/TSDB/rule-engine issues rather than the service truly having no traffic.

### 7.6. Verifying the Scrape Target

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
```

Look for job `demo-api`, `health="up"`, `lastScrape`, and `lastError`. In the expression browser:

```promql
up{job="demo-api"}
```

Expected: **one series with value 1**. If `up=0`, the target was discovered but scraping failed. If **no `up` series exists**, check config/target discovery/job labels before drawing conclusions.

### 7.7. API Query and Timestamps

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="demo-api"}'
```

The HTTP API returns `resultType="vector"` along with metric labels and values at the evaluation timestamp. To compare the three phases later, use `query_range` with explicit UTC `start`/`end` timestamps; do not compare two different “now” instants and call the difference a measurement discrepancy.

### 7.8. Verifying Metric Names

```promql
demo_http_requests_total{job="demo-api"}

demo_http_request_duration_seconds_bucket{job="demo-api"}

demo_http_request_duration_seconds_count{job="demo-api"}
```

Once the container is up, Counters for 200/400/500/503 are initialized at 0 and the histogram child series are initialized, so you can see series even before generating load. If any are missing, inspect `/metrics` directly and check scrape targets/metric relabeling before changing PromQL.

### 7.9. Checking Sample Type

The `_bucket/_sum/_count` series of a **classic histogram** are **float Counters**. Compute quantiles with `sum by (le) (rate(_bucket[5m]))`; do not use the native histogram query `histogram_quantile(0.95, rate(demo_http_request_duration_seconds[5m]))` if the client does not expose native histogram samples.

### 7.10. Do Not Mix Metrics from Two Labs with the Same Name

If two Compose projects or HA replicas are scraped together under `job="demo-api"`, aggregating `sum by(job)` merges multiple services. For isolated projects, use `environment`/`instance` labels and full target selectors. Across multiple replicas of the same service, throughput can be summed, while histogram quantiles must aggregate buckets properly.

## 8. Smoke Testing Before Generating Load

### 8.1. Calling Health Check

```bash
curl -i 'http://127.0.0.1:8000/healthz'
```

Expected: HTTP 200 JSON `{"status":"ok"}`. This is a standalone health handler and does not yet prove all metrics are being scraped by Prometheus.

### 8.2. Calling the Three Scenarios Manually

```bash
curl -i 'http://127.0.0.1:8000/work?scenario=ok'
curl -i 'http://127.0.0.1:8000/work?scenario=slow'
curl -i 'http://127.0.0.1:8000/work?scenario=error'
```

Expected HTTP codes are **200 / 200 / 503** respectively, with visibly longer latency on `slow`. Send only a few requests to localhost — no load generator yet.

### 8.3. Checking Counter Increments

```bash
curl -fsS 'http://127.0.0.1:8000/metrics'
```

Locate:

```text
demo_http_requests_total{route="/work",method="GET",status="200"}
demo_http_requests_total{route="/work",method="GET",status="503"}
demo_http_request_duration_seconds_count{route="/work",method="GET"}
```

If you sent two HTTP 200 requests and one HTTP 503 request (with no prior requests), the Counter sum should increase by 3; histogram `count` also increases by 3. If numbers mismatch, check for other requests, mid-test restarts, or which process instance you hit.

### 8.4. An HTTP 503 Is Intentional in Smoke Testing

`curl -f` exits nonzero on HTTP 503, so during intentional error smoke checks use `curl -i` or `curl -s -o ... -w '%{http_code}'` to inspect status rather than treating a nonzero exit as an infrastructure failure when 503 is intended.

### 8.5. Checking Prometheus After Two Scrapes

```promql
up{job="demo-api"}

demo_http_requests_total{job="demo-api",status="503"}

demo_http_request_duration_seconds_bucket{job="demo-api",le="0.5"}
```

After at least two scrapes, `rate` works over a sufficiently long range; right after startup, `rate(...[5m])` may be empty or unstable due to sparse samples. Do not replace an empty instant vector with 0 before Prometheus has enough data.

### 8.6. Inspecting Labels

Compare raw `/metrics` against the `demo_http_requests_total` query output:

- Python side: `route`/`method`/`status`.
- Prometheus side: adds `job`/`instance`/`service`/`environment`.
- k6 side: `phase`/`scenario` can appear in k6 summaries, but are **not** automatically exported into Prometheus application metrics.

This teaches **identifying label provenance** before building dashboards.

## 9. Generating Three-Phase Load with k6 `constant-arrival-rate`

### 9.1. Why Choose Arrival Rate Instead of Only Increasing Virtual Users?

In a **closed model**, fixing the number of VUs ties request rate to request completion time. When a service slows down, each VU waits for a response before iterating again, so RPS drops even when real user demand has not decreased.

`constant-arrival-rate` is an **open model**: k6 attempts to start a configured number of iterations per unit time **independently of latency**, provided free VUs are available. This fits testing how a service behaves under a target arrival rate.

**Mandatory limitation to measure:** if VUs are insufficient or the load generator bottlenecks, k6 records `dropped_iterations` and actually **fails to achieve** the target arrival rate.

### 9.2. Probability Distribution Strategy

Degraded phase:

```text
Random draw u uniform [0,1)
if u < 0.15         → scenario=error → HTTP 503
else if u < 0.35    → scenario=slow  → HTTP 200, ~400ms
else                → scenario=ok    → HTTP 200, ~25ms

P(error)=0.15
P(slow)=0.20
P(ok)=0.65
```

`error` and `slow` are **mutually exclusive** in this example. Thus, the slow proportion is ~20% of **total** requests, not 20% of remaining successful requests.

### 9.3. File `k6/load.js`

```javascript
import http from "k6/http";
import { check } from "k6";

const BASE = __ENV.BASE_URL || "http://demo-api:8000";

export const options = {
  discardResponseBodies: true,
  summaryTrendStats: ["avg", "p(50)", "p(95)", "p(99)", "max"],
  thresholds: {
    // If the load generator misses its send schedule, treat it as a measurement
    // issue to investigate rather than ignoring it.
    dropped_iterations: ["count==0"],
  },
  scenarios: {
    baseline: {
      executor: "constant-arrival-rate",
      exec: "baseline",
      startTime: "0s",
      rate: 10,
      timeUnit: "1s",
      duration: "3m",
      preAllocatedVUs: 20,
      gracefulStop: "0s",
    },
    degraded: {
      executor: "constant-arrival-rate",
      exec: "degraded",
      startTime: "3m",
      rate: 20,
      timeUnit: "1s",
      duration: "7m",
      preAllocatedVUs: 40,
      gracefulStop: "0s",
    },
    recovery: {
      executor: "constant-arrival-rate",
      exec: "recovery",
      startTime: "10m",
      rate: 10,
      timeUnit: "1s",
      duration: "6m",
      preAllocatedVUs: 20,
      gracefulStop: "0s",
    },
  },
};

function oneRequest(kind, phase) {
  const expectedStatus = kind === "error" ? 503 : 200;
  const response = http.get(
    BASE + "/work?scenario=" + kind,
    {
      timeout: "3s",
      tags: { phase: phase, requested_kind: kind },
    }
  );

  // Passing the check means status MATCHES THE SCENARIO,
  // not that every request returned HTTP 2xx.
  check(response, {
    "response status matches intentional scenario": (r) =>
      r.status === expectedStatus,
  });
}

export function baseline() {
  oneRequest("ok", "baseline");
}

export function degraded() {
  const u = Math.random();
  const kind = u < 0.15 ? "error" : u < 0.35 ? "slow" : "ok";
  oneRequest(kind, "degraded");
}

export function recovery() {
  oneRequest("ok", "recovery");
}
```

### 9.4. Why Omit `sleep()` at the End of an Iteration?

The arrival-rate executor already paces iterations using `rate`/`timeUnit`. Adding `sleep(1)` at the end of the function keeps VUs occupied longer, potentially causing `dropped_iterations` with no modeling benefit. This follows official k6 guidance for arrival-rate executors.

### 9.5. Why Not Set `http_req_failed: ["rate<0.01"]`?

During the degraded phase, **503 is intentional**; k6's built-in `http_req_failed` treats 503 as a failed response under default expected-response rules. A whole-test threshold below 1% would **FAIL as designed**, not indicate an unintended error.

Instead we use:

- `check(response.status === expectedStatus)` to verify the service returned the **requested status**.
- `http_req_failed` to measure HTTP/network failure rate per k6 semantics.
- `dropped_iterations` to know when the generator failed to start enough iterations.
- **Prometheus 5xx Counter** to measure errors observed from the server side.

When extending tests for CI, set phase-specific thresholds or custom metrics distinguishing **intentional errors** from unexpected transport/app failures; do not disable failure checks altogether.

### 9.6. `preAllocatedVUs` Is Load Generator Capacity

For example, at degraded rate 20/s, slow requests take ~0.4s and others are faster. Required VUs correlate with **arrival rate × iteration duration** (Little's Law approximates steady state), plus jitter buffer. `preAllocatedVUs: 40` provides **ample headroom for the lab**; it does not imply the service must support 40 concurrent users or needs 40 CPU cores.

If k6 reports increasing `dropped_iterations`, investigate CPU/network latency, VU allocation, and target saturation. **Never** lower the target rate from 20 to 10 and still claim the test “achieved 20”.

### 9.7. Why Not Set `maxVUs`?

Per k6 docs, dynamically allocating VUs up to `maxVUs` incurs overhead that can destabilize measurements. In this lab we pre-allocate sufficient VUs and keep the ceiling fixed. If you want to test `maxVUs` to discover needed capacity, treat that as a **separate experiment**, documenting the config and comparing `dropped_iterations`.

### 9.8. `gracefulStop: "0s"` Affects Phase Boundaries

Because k6 scenarios start sequentially at 3m and 10m, setting `gracefulStop: "0s"` prevents a scenario from running past its scheduled end time. A few **in-flight** requests right at the boundary may be canceled; therefore, counts and error ratios at boundary seconds will not match theoretical values exactly. For steady-state readings, analyze the **plateau inside each phase**, not the exact boundary seconds.

### 9.9. Load Schedule

| Elapsed from Test Start | Scenario | Target | Expected HTTP Behavior |
|---|---|---:|---|
| 0–3 minutes | baseline | 10 req/s | ~100% 200, fast |
| 3–10 minutes | degraded | 20 req/s | ~15% 503, ~20% slow 200 |
| 10–16 minutes | recovery | 10 req/s | ~100% 200, fast |

### 9.10. Warning About Client Timeouts

`timeout: "3s"` caps each k6 request. If the server saturates and a request exceeds this limit, the client reports a timeout, while the Python handler may finish later and record metrics anyway. That is a **network/timeout failure** distinct from intentional 503s and must be cross-checked across k6 and Prometheus. If many timeouts occur in a small lab, stop or reduce load per safety rules.

### 9.11. Probabilities Do Not Guarantee Exact Counts

At degraded target 20/s × 7m = **8,400 planned iterations**. Expected intentional errors ≈ `8,400 × 0.15 = 1,260`, slow requests ≈ `8,400 × 0.20 = 1,680`, while actual counts fluctuate due to random draws and iterations not started/completed. Missing 20 intentional errors is not a bug when within expected confidence intervals.

### 9.12. One k6 Iteration Equals One Request

This is a critical contract for reconciling `k6 iterations` with HTTP request counts. If you later add a token/auth call before `/work`, `iterations/s` remains 20 while `http_reqs/s` becomes 40. Document requests per iteration in your report.

## 10. Running the Lab and Recording Timestamps

### 10.1. Starting the Controlled Test

Once `demo-api` and Prometheus are healthy, from the Compose lab directory:

```bash
docker compose run --rm k6
```

This command runs for **16 minutes** under the lab configuration; do not run it without confirming the **localhost lab** target, host resources, and authorization to generate load.

### 10.2. Confirming the Target URL

In Compose, `BASE_URL=http://demo-api:8000`. Never set `BASE_URL` to a production URL or arbitrary public domain. If running k6 directly on the host, the equivalent address is `http://127.0.0.1:8000`, which does not work inside the k6 container.

### 10.3. Capturing UTC Start Time

```bash
date -u
```

On Windows PowerShell, use `Get-Date -AsUTC` if supported, or `(Get-Date).ToUniversalTime()`. UTC timestamps align the k6 phase timeline with Prometheus TSDB `query_range`.

### 10.4. Calculating the Three Phase Transitions

Assume the test begins at **10:00:00 UTC**:

```text
10:00:00 → baseline start
10:03:00 → degraded start
10:10:00 → recovery start
10:16:00 → test ends
```

These are **illustrative timestamps**, not an actual run log. During an experiment, record the real k6 timestamps, which may shift slightly due to container startup/scheduling and `gracefulStop`.

### 10.5. Avoid Manual Out-of-Band Requests During Measurement

Extra `curl /work` calls during the run increment Counters and Histograms, skewing 503 ratios and p95 away from k6 expectations. During the main measurement run, query only Prometheus endpoints, `/metrics`, or health endpoints; do not call `/work` manually. `/metrics` and `/healthz` are not counted in the application Counter per the sample code.

### 10.6. Passive Observation

In another terminal/browser:

```promql
up{job="demo-api"}

sum by (job, route) (
  rate(demo_http_requests_total{job="demo-api"}[1m])
)
```

`[1m]` reveals phase changes faster, though with more noise than `[5m]`. Main SLO reporting should use `[5m]`/recorded series with the query window explicitly documented.

### 10.7. Using a Sufficiently Long Prometheus Graph Window

Select a time range of at least **20 minutes** to view the entire 16-minute run plus warm-up, suitable for 5s scraping. Grafana dashboards can use `$__rate_interval`, whereas fixing `[5m]` when comparing the three phases prevents Grafana from changing the rate window as you zoom.

### 10.8. Reading the k6 Summary

Key metrics:

```text
iterations
http_reqs
http_req_duration (avg,p50,p95,p99,max)
http_req_failed
checks
dropped_iterations
vus / vus_max
```

Do not compare whole-16-minute k6 p95 directly against a 5-minute Prometheus p95 at a single instant; those two quantities span **different populations/time windows**.

### 10.9. Confirming the Load Generator Kept Up

If `dropped_iterations > 0`:

1. Did load actually reach the target rate?
2. Were VUs insufficient or did the server respond too slowly?
3. Did the k6 host/container have enough CPU/RAM?
4. Were there network/DNS/timeout errors?

Only after resolving the cause can you draw conclusions about application capacity. `dropped_iterations` counts iterations **never started**, not HTTP 503s from the server.

### 10.10. Warm-Up and Scrape Windows

In the first few minutes, `rate(...[5m])` can be unstable due to cold start and few samples. When degraded begins, `rate[5m]` blends baseline and degraded for up to ~5 minutes; similarly, when recovery begins, it blends degraded and recovery. Therefore:

**Never declare an incident “produced no errors” just because the first 30 seconds of degraded on `[5m]` has not reached 15%.**

### 10.11. Taking Unaltered Snapshots

Near these offsets:

```text
baseline late         ≈ t+02:30
degraded early        ≈ t+04:00
degraded plateau      ≈ t+08:30
recovery early        ≈ t+11:00
recovery settled      ≈ t+15:30
```

Save query UTC timestamps, labels, and values. Do not copy “expected ~15%” into the actual column without real PromQL values.

### 10.12. Ending the Measurement

After k6 finishes:

```bash
docker compose ps
docker compose logs --tail=80 demo-api
docker compose logs --tail=80 prometheus
```

Verify the application stayed healthy, had no restarts/OOMs, and the target remained `up=1`. If the process restarted mid-run, rely on `rate` for Counter reset handling and document the incident in your report.

## 11. Measuring Traffic with Counters and `rate`

### 11.1. A Raw Counter Is Not RPS

```promql
demo_http_requests_total{job="demo-api"}
```

This metric is the cumulative request count **since process startup** per label set and resets on restart. A value of 10,000 does not tell you whether the service is handling 10 or 100 requests/s.

### 11.2. Total Requests/s

```promql
sum by (job, route) (
  rate(
    demo_http_requests_total{
      job="demo-api",
      route="/work"
    }[5m]
  )
)
```

**Meaning:** total rate of Counter increase across all statuses and instances by job/route over the last 5 minutes. Unit: **requests/s**. In this single-target lab, expected plateaus are near 10/s in baseline and near 20/s in degraded.

### 11.3. Order Matters: `rate` Before `sum`

**Use:**

```promql
sum by (job, route) (
  rate(demo_http_requests_total{job="demo-api"}[5m])
)
```

**Avoid:**

```promql
rate(
  (sum by(job,route)(demo_http_requests_total))[5m:]
)
```

The second expression runs a subquery over summed Counters; a reset on one instance can be masked by another instance's Counter growing, producing wrong results and higher query cost. Per Prometheus best practices, **compute `rate` on each Counter before aggregation**.

### 11.4. RPS by HTTP Status

```promql
sum by (job, route, status) (
  rate(demo_http_requests_total{job="demo-api"}[5m])
)
```

During degraded, expect one HTTP 200 line near **17 requests/s** and HTTP 503 near **3 requests/s**, assuming 20/s is achieved with ~15% errors. Observed values depend on random draws, scrape/rate windows, and request cancellations.

### 11.5. RPS by Instance

```promql
sum by (job, instance) (
  rate(demo_http_requests_total{job="demo-api"}[5m])
)
```

With one replica in this lab, there is a single line. If `demo-api` is scaled across multiple instances and Prometheus scrapes each one, this query reveals load imbalance. Never use `sum without(instance)` and assume traffic is evenly balanced.

### 11.6. Comparing `rate[1m]` vs `rate[5m]`

```promql
sum(rate(demo_http_requests_total{job="demo-api"}[1m]))

sum(rate(demo_http_requests_total{job="demo-api"}[5m]))
```

- `[1m]` reacts faster to phase shifts but is noisier.
- `[5m]` smooths noise over 5 minutes.
- `[30m]` is unsuitable for evaluating individual phases of a 16-minute test because it blends all phases together.

**Never** compare two panels using different windows and claim the higher line proves “Prometheus is broken”.

### 11.7. Why Not Use `increase` as RPS?

```promql
sum(
  increase(demo_http_requests_total{job="demo-api"}[5m])
)
```

Its unit is **approximate request count over 5 minutes**, not requests/s. For RPS, use `rate`; to estimate total requests in a 5-minute window, `increase` is appropriate. `increase` performs extrapolation and can return fractional numbers even though the underlying Counter tracks integers.

### 11.8. How a Raw Counter Reset Does Not Break `rate`

Consider a single series:

```text
time:     10:00   10:01  10:02   10:03
counter:   2000    2600     100     700
                           restart
```

`rate` detects Counter resets and compensates according to PromQL rules. However, if the process lost metrics completely or its label set changed, unmeasured requests cannot be “recovered”. Record restart timestamps in your report.

### 11.9. Why `count(demo_http_requests_total)` Is Not Traffic

```promql
count(demo_http_requests_total{job="demo-api"})
```

returns **the number of selected time series** — e.g., 4 status labels (200/400/500/503) — not the request count. This is a common mistake confusing **series cardinality** with **event counts**.

### 11.10. Do Not Equate RPS with Server CPU

Doubling RPS does not guarantee CPU doubles: in our simulation, most delay is `time.sleep`, increasing concurrency/latency without proportional CPU growth. In real services, I/O wait, caching, retries, queuing, and background jobs make the relationship nonlinear.

### 11.11. Generated Traffic ≠ Accepted Traffic

k6 may show:

```text
target arrival rate = 20 iterations/s
dropped_iterations = 0
client http_reqs/s  ≈ 20
Prometheus /work RPS ≈ 19.5–20.5
```

Small differences can come from window boundaries/extrapolation. If the client reports 20 req/s while the server reports 15 req/s persistently, check network timeouts/retries, other HTTP endpoints, proxy drops/503s before the handler, and metric instrumentation — do not assume the server received all 20.

### 11.12. `query_range` for Capturing History

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=sum by(job,route)(rate(demo_http_requests_total{job="demo-api"}[5m]))' \
  --data-urlencode 'start=2026-12-01T10:00:00Z' \
  --data-urlencode 'end=2026-12-01T10:16:00Z' \
  --data-urlencode 'step=15s'
```

The UTC values are **illustrative**; substitute timestamps from your actual run. `step=15s` sets the query evaluation step resolution, not the scrape interval configured in Prometheus.

### 11.13. Cases Where `rate` Can Be Empty

- Fewer than **two samples** in the range.
- Label selectors do not match (wrong `job`/`route`).
- Series is stale or target scrape failed.
- Process just started and labels changed.
- Recording/query evaluated before the series first appeared.

Do not apply `or vector(0)` blindly to mask all no-data cases and report “traffic=0, system healthy”.

### 11.14. Theoretical Request Count Table

| Phase | Duration | Target RPS | Expected Requests if Load Met |
|---|---:|---:|---:|
| Baseline | 180s | 10/s | 1,800 |
| Degraded | 420s | 20/s | 8,400 |
| Recovery | 360s | 10/s | 3,600 |
| **Total** | **960s** | Varies | **13,800** |

These are **expected attempts** derived from the schedule and one request/iteration, not verified k6/Prometheus counts. Phase boundaries, canceled requests, dropped iterations, or downtime alter actual totals.

## 12. Measuring Errors: 5xx Rate, Error Ratio, Success Rate, and Missing Samples

### 12.1. Distinguishing Numerator and Denominator

Definitions:

```text
Numerator E = HTTP 5xx responses for /work
Denominator R = all HTTP responses for /work
Error ratio   = E / R
Error percent = 100 * E / R
```

Server metric `demo_http_requests_total` counts handler requests by status. The k6 client may experience transport failures that never generate a server 5xx status — those are **excluded from the server 5xx numerator**.

### 12.2. 5xx Requests/s

```promql
sum by (job, route) (
  rate(
    demo_http_requests_total{
      job="demo-api",
      route="/work",
      status=~"5.."
    }[5m]
  )
)
```

Expected during degraded plateau: near **3 5xx/s** when RPS is 20/s and error share is 15%.

### 12.3. Error Ratio

```promql
(
  sum by (job, route) (
    rate(
      demo_http_requests_total{
        job="demo-api",route="/work",status=~"5.."
      }[5m]
    )
  )
)
/
(
  sum by (job, route) (
    rate(
      demo_http_requests_total{
        job="demo-api",route="/work"
      }[5m]
    )
  )
)
```

Result is a **ratio**, e.g., 0.15; Grafana can format `Percent (0–1)` to show 15%. If multiplying by 100 first, use unit `Percent (0–100)`.

### 12.4. Error Percentage

```promql
100 *
sum by (job, route) (
  rate(demo_http_requests_total{job="demo-api",status=~"5.."}[5m])
)
/
sum by (job, route) (
  rate(demo_http_requests_total{job="demo-api"}[5m])
)
```

Unit **%**, expected near 15% at degraded plateau; near 0% during baseline and settled recovery.

### 12.5. Does the 503 Sample Exist Before Any Error Occurs?

In the code, `REQUESTS.labels(...status="503").inc(0)` pre-initializes the 503 Counter series at 0. This is a **very important** detail: without pre-initialization, a service that has never returned 503 may have **no 503 time series**, making the numerator sum an empty vector and causing the ratio division to return empty instead of 0.

In production systems, you can:

- Pre-initialize **bounded** label combinations with 0 where feasible.
- Or use explicit matching/fallbacks that preserve labels and the denominator.
- Never apply a bare global `or vector(0)` that strips `job`/`route` labels.

### 12.6. Zero Traffic

Even with initialized series, if total RPS = 0:

```text
error rate   = 0
request rate = 0
ratio = 0/0 → NaN (or empty depending on query semantics)
```

You cannot interpret “0% errors” as passing quality when **zero requests arrived**. Use a **minimum traffic guard** alongside separate no-traffic observability.

### 12.7. Guarding Error Alerts

```promql
(
  sum by (job, route) (
    rate(demo_http_requests_total{job="demo-api",status=~"5.."}[5m])
  )
  /
  sum by (job, route) (
    rate(demo_http_requests_total{job="demo-api"}[5m])
  )
  > 0.10
)
and on (job, route)
(
  sum by (job, route) (
    rate(demo_http_requests_total{job="demo-api"}[5m])
  ) > 5
)
```

This fires only **if error ratio >10% AND RPS >5** (lab thresholds). `and on(job,route)` preserves alert label identity without mixing jobs.

### 12.8. Are HTTP 4xx Errors Counted as Errors?

The lab does not intentionally generate many 4xx responses, though an invalid `scenario` returns HTTP 400. If a real app treats 4xx from user input as expected client behavior, report it separately. If 429 comes from server rate limiting or 408 from gateway timeout, policy may classify it as an availability failure.

**Define the SLI first**, then choose `status=~"5.."` or another formula — never assume “non-200 = server error” by default.

### 12.9. Business Errors Returning HTTP 200

An API can return HTTP 200 JSON `{"success":false}`. An HTTP 5xx Counter **will not detect such business errors**. In real products, add a bounded Counter like `business_operations_total{result="ok|rejected|failed"}` with clear semantics; never parse request payloads or PII into labels.

### 12.10. Expected Error Count in Degraded

`8,400 × 0.15 = 1,260` intentional errors is the **expected mean**. In an independent random test of 8,400 requests, the standard error of the proportion is approximately:

\[
\sqrt{\frac{p(1-p)}{n}}
= \sqrt{\frac{0.15\times0.85}{8400}}
\approx 0.0039
\]

which is about **0.39 percentage points**; an approximate 95% normal interval is ±0.76 percentage points. This reflects **random sampling variation only**, excluding systematic bias from dropped iterations, connection failures, time windows, and instrumentation gaps.

### 12.11. Comparing Error Ratio Across Two Windows

```promql
100 * sum(rate(demo_http_requests_total{status=~"5.."}[1m]))
    / sum(rate(demo_http_requests_total[1m]))

100 * sum(rate(demo_http_requests_total{status=~"5.."}[5m]))
    / sum(rate(demo_http_requests_total[5m]))
```

In the first minute of degraded, `[1m]` climbs quickly toward ~15%, while `[5m]` rises gradually because baseline remains in the window. After recovery starts, the reverse occurs: `[1m]` drops near 0 sooner than `[5m]`.

### 12.12. Why Full-Run Error Ratio Differs from Degraded Error Ratio

Total expected is 13,800 requests with 1,260 expected intentional 503s, so the **full-run error fraction** is:

\[
\frac{1260}{13800} \approx 0.0913 = 9.13\%
\]

k6 `http_req_failed` across all 16 minutes will be near 9.1% (assuming no transport failures), whereas Prometheus `[5m]` **at the end of degraded** is near 15%. These two numbers **do not contradict each other** because they cover different time populations.

### 12.13. Some 503 Requests Can Still Be Fast

In the lab app, 503 takes ~60ms while slow 200 takes ~400ms. Thus, a phase with a **high error rate** does not necessarily have **high p95 latency caused by failing requests**; elevated p95 here comes mainly from slow 200s. Do not infer causal links between errors and latency when the code generates two independent groups.

### 12.14. Semantically Accurate Success Ratio

If success is defined as **non-5xx** at the handler:

```promql
1 -
(
  sum by (job, route) (
    rate(demo_http_requests_total{job="demo-api",status=~"5.."}[5m])
  )
  /
  sum by (job, route) (
    rate(demo_http_requests_total{job="demo-api"}[5m])
  )
)
```

Unit: ratio. However, an **85% success fraction** does not mean 85% of requests were both successful **and** under 300ms; those are **two separate conditions**, requiring a joint event metric if the SLO demands both.

## 13. Latency Distribution: Reading a Classic Histogram Correctly

### 13.1. A Histogram Is Not a Single Numeric Series

With `Histogram("demo_http_request_duration_seconds",...)`, the Python Prometheus client exposes:

```text
demo_http_request_duration_seconds_bucket{...,le="0.01"}
demo_http_request_duration_seconds_bucket{...,le="0.025"}
demo_http_request_duration_seconds_bucket{...,le="0.05"}
demo_http_request_duration_seconds_bucket{...,le="0.1"}
demo_http_request_duration_seconds_bucket{...,le="0.2"}
demo_http_request_duration_seconds_bucket{...,le="0.3"}
demo_http_request_duration_seconds_bucket{...,le="0.5"}
demo_http_request_duration_seconds_bucket{...,le="1.0"}
demo_http_request_duration_seconds_bucket{...,le="2.0"}
demo_http_request_duration_seconds_bucket{...,le="+Inf"}
demo_http_request_duration_seconds_sum{...}
demo_http_request_duration_seconds_count{...}
```

Each `_bucket` is a **cumulative Counter of observations with duration ≤ le**. `_count` counts total observations, and `_sum` sums durations (in seconds). They increase over time and reset when the process restarts.

### 13.2. Cumulative Buckets Must Not Be Added Together

Suppose after part of a test there are 100 observations:

```text
le=0.05:   65
le=0.10:   80
le=0.30:   80
le=0.50:  100
le=+Inf:  100
```

Requests ≤0.5s total **100**, not `65 + 80 + 80 + 100 = 325`. Summing cumulative buckets **counts each request multiple times**.

### 13.3. From Cumulative Buckets to Disjoint Intervals

In the 100-observation example:

| Duration Band | Calculation | Observations |
|---|---:|---:|
| ≤0.05s | `bucket{le="0.05"}` | 65 |
| (0.05,0.1]s | `bucket{le="0.1"}-bucket{le="0.05"}` | 15 |
| (0.1,0.3]s | `bucket{le="0.3"}-bucket{le="0.1"}` | 0 |
| (0.3,0.5]s | `bucket{le="0.5"}-bucket{le="0.3"}` | 20 |
| >0.5s | `bucket{le="+Inf"}-bucket{le="0.5"}` | 0 |

This is the **theoretical distribution matching k6 probabilities**; in practice, jitter/runtime scheduling can push some observations into adjacent buckets.

### 13.4. Why Use `rate(_bucket[5m])`?

Raw buckets are cumulative Counters since startup. To inspect the **distribution of requests occurring over the past 5 minutes**, compute per-bucket rates:

```promql
sum by (job, route, le) (
  rate(
    demo_http_request_duration_seconds_bucket{
      job="demo-api",
      route="/work"
    }[5m]
  )
)
```

Result unit is observations/s for each upper bound `le`. Bucket rates remain **cumulative across `le`**, not disjoint bands.

### 13.5. Total Observations/s

```promql
sum by (job, route) (
  rate(
    demo_http_request_duration_seconds_count{
      job="demo-api"
    }[5m]
  )
)
```

In the sample code, this closely matches total request RPS because every `/work` call updates `REQUESTS` and `DURATION` once. Differences can come from scrape timing, process failures, instrumentation changes, or mismatched labels.

### 13.6. Rate in the ≤50ms Band

```promql
sum by (job, route) (
  rate(
    demo_http_request_duration_seconds_bucket{
      job="demo-api",le="0.05"
    }[5m]
  )
)
```

Unit: observations/s. Dividing this by the `_count` rate yields the **fraction of requests ≤50ms**.

### 13.7. The (50ms,100ms] Band

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.1"
  }[5m])
)
-
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.05"
  }[5m])
)
```

This gives **observations/s in (0.05,0.1]**, not a percentage. Divide further by the `_count` rate for the fraction.

### 13.8. The >300ms Band

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_count{
    job="demo-api"
  }[5m])
)
-
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.3"
  }[5m])
)
```

Unit: **slow observations/s**, expected near `0.20 × 20 = 4 slow requests/s` during degraded plateau. Fast **503 requests** are not included in >300ms.

### 13.9. Fraction of Requests ≤300ms

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.3"
  }[5m])
)
/
sum by (job, route) (
  rate(demo_http_request_duration_seconds_count{
    job="demo-api"
  }[5m])
)
```

Expected degraded plateau near **80%** — combining 65% fast 200s and 15% error 503s (fast at ~60ms), while excluding 20% slow 200s. This is a **latency-only fraction**, not a “successful and fast” SLO.

### 13.10. Slow Fraction

```promql
1 -
(
  sum by (job, route) (
    rate(demo_http_request_duration_seconds_bucket{
      job="demo-api",le="0.3"
    }[5m])
  )
  /
  sum by (job, route) (
    rate(demo_http_request_duration_seconds_count{
      job="demo-api"
    }[5m])
  )
)
```

Expected degraded plateau near **20%**; settled baseline/recovery near 0%. Do not confuse this with the ~15% 5xx error rate.

### 13.11. Average Server Latency from `_sum`/`_count`

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_sum{
    job="demo-api"
  }[5m])
)
/
sum by (job, route) (
  rate(demo_http_request_duration_seconds_count{
    job="demo-api"
  }[5m])
)
```

Unit: **seconds/request**. Note that `_sum` for a non-negative duration histogram is a Counter suitable for `rate`. In histograms recording potentially negative observations, `_sum` is not always monotonic; that case does not apply to latency ≥0.

### 13.12. How the Tail Affects the Mean

From the model:

```text
65% × 0.025s  = 0.01625s
20% × 0.400s  = 0.08000s
15% × 0.060s  = 0.00900s
--------------------------------
Expected mean ≈ 0.10525s ≈ 105ms
```

From ~25ms at baseline, degraded mean jumps to ~105ms even though **65% of requests are still fast (~25ms)**. Averages hide tail behavior; p95/p99 and bucket distributions are required.

### 13.13. Tradeoffs of Using One Histogram Across All Statuses

The app uses histogram labels `route,method` **without `status`**. Thus, you cannot accurately query “p95 of HTTP 503 alone” from this histogram. If status-class latency is truly required:

- You can add **`status_class="2xx|4xx|5xx"`** as a histogram label (3× cardinality), if within budget.
- Or instrument a separate Counter for “successful and fast”.
- Never join bucket rates with a status Counter and treat the result as a **joint distribution**.

### 13.14. Histogram Sum/Count ≠ Raw Requests Counter When Scopes Differ

`demo_http_requests_total` has a `status` label; the histogram does not. To compare them, apply `sum by(job,route)` across status labels on the request Counter. Comparing unaggregated `requests_total{status="200"}` against histogram `_count` and claiming requests are missing is wrong, because the histogram includes 503s as well.

### 13.15. Why Query `le="0.3"` Instead of `le="0.35"`?

A classic histogram stores **only** the instrumented bucket boundaries. Querying:

```promql
demo_http_request_duration_seconds_bucket{le="0.35"}
```

returns empty if no `0.35` bucket exists; it does not interpolate between `0.3` and `0.5` like `histogram_quantile` does. To measure an exact 350ms SLO fraction, add a 0.35 bucket during instrumentation (accepting the series cost), or use native histograms with suitable resolution where supported.

### 13.16. Classic vs Native Histograms

A classic histogram is represented by **multiple float series** (`_bucket/_sum/_count`). A native histogram uses **one composite sample** containing internal buckets/sum/count; PromQL queries it via `histogram_count`/`histogram_sum`/`histogram_fraction`/`histogram_quantile` differently from classic histograms.

This exercise uses classic histograms to inspect cumulative buckets directly; do not apply native histogram queries to classic metrics solely because their names look similar.

## 14. Computing p50, p95, and p99 Correctly from a Histogram

### 14.1. Standard Formula for Classic Histograms

```promql
histogram_quantile(
  0.95,
  sum by (job, route, le) (
    rate(
      demo_http_request_duration_seconds_bucket{
        job="demo-api"
      }[5m]
    )
  )
)
```

This yields the **estimated p95 server-side latency** by job/route over 5 minutes, in seconds. `le` **must** be preserved in the aggregation for classic buckets so `histogram_quantile` knows the boundaries.

### 14.2. p50

```promql
histogram_quantile(
  0.50,
  sum by (job, route, le) (
    rate(demo_http_request_duration_seconds_bucket{
      job="demo-api"
    }[5m])
  )
)
```

p50 is the median. Since 65% of degraded requests are fast (~25ms), **p50 can remain low** even while 20% slow requests push p95 up. Dashboards showing only p50 miss tail latency problems.

### 14.3. p99

```promql
histogram_quantile(
  0.99,
  sum by (job, route, le) (
    rate(demo_http_request_duration_seconds_bucket{
      job="demo-api"
    }[5m])
  )
)
```

p99 examines a deeper tail than p95, yet is **not automatically more accurate**; if buckets are coarse or observations are sparse, p99 fluctuates and interpolates poorly. Do not claim microsecond precision from a histogram with only a 0.3–0.5s bucket gap.

### 14.4. Qualitative Predictions Across the Three Phases

| Steady Phase | p50 | p95 | p99 |
|---|---|---|---|
| Baseline | Low, near 25ms | In the 25–50ms bucket (with jitter) | Also low |
| Degraded | Still usually low | High, usually in the 300–500ms bucket | High, usually in the 300–500ms bucket |
| Recovery settled | Returns low | Gradually drops as old window slides out | Drops similarly |

These are **expected qualitative patterns**, not actual measurements. Client-side k6 p95 may differ because it includes networking, connections, and different scheduling.

### 14.5. Why Can the Histogram Show p95 ~450ms When Slow Sleep Is 400ms?

During degraded, 80% of observations are ≤300ms and 20% lie in (300ms,500ms]. `histogram_quantile(0.95,...)` linearly interpolates **within the 300–500ms bucket**, 75% of the way into that tail bucket:

```text
(0.95 - 0.80) / (1.00 - 0.80) = 0.75
Estimated p95 ≈ 0.3 + 0.75 × (0.5 - 0.3)
              ≈ 0.45 seconds
```

In the underlying data, most slow requests may cluster around 400ms. The gap is **bucket interpolation error**, not proof that the service actually took 450ms.

### 14.6. Do Not Average Per-Instance p95 Values

**Wrong for cluster-wide p95:**

```promql
avg(
  histogram_quantile(
    0.95,
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Because percentiles are **nonlinear** statistics, an unweighted or weighted average of per-instance p95 values does not equal the global p95.

**Correct for compatible classic histograms:**

```promql
histogram_quantile(
  0.95,
  sum by (job, route, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Compute `rate` first, aggregate **buckets sharing identical boundaries**, then calculate the quantile.

### 14.7. Do Not Drop `le` in `sum`

**Wrong:**

```promql
histogram_quantile(
  0.95,
  sum by (job, route) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Dropping the `le` label strips bucket boundaries from the classic histogram; quantile calculation breaks or returns empty. This is a very common PromQL error.

### 14.8. Windows and Quantiles

```promql
histogram_quantile(0.95,
  sum by (le) (rate(demo_http_request_duration_seconds_bucket[1m])))

histogram_quantile(0.95,
  sum by (le) (rate(demo_http_request_duration_seconds_bucket[5m])))
```

A 1m window responds faster but has higher variance under low traffic. A 5m window is smoother, with slower washout after recovery. Do not compare quantiles across different windows and claim calculation errors.

### 14.9. Bucket Boundaries and Precision

p95 accuracy depends on bucket density near the target percentile:

- With only `0.1,1.0,+Inf`, an actual p95 of 0.4s is interpolated very coarsely.
- With `0.3,0.35,0.4,0.45,0.5`, tail estimation near a 0.4s SLO improves, at the cost of higher series cardinality.
- If latencies routinely exceed 2s while the highest finite bucket is 2s, a quantile falling into `+Inf` may be capped at the highest finite bucket depending on the algorithm; never conclude true p99 equals 2s in that case.

Design buckets around SLOs and expected latency ranges rather than multiplying buckets needlessly.

### 14.10. Histograms with Few Requests

If only 2 requests arrive in 5 minutes, p99 can still be computed, yet it is **unstable and hard to interpret**. Display traffic volume alongside latency and enforce a minimum-traffic guard so viewers do not treat a tiny sample's p99 as overall service quality.

### 14.11. Reading Warnings/Infos When Histogram Data Is Abnormal

Prometheus APIs may return warnings/infos when histogram buckets are non-monotonic, missing, or mix sample types. When a quantile query returns `NaN`/empty, inspect `_bucket`, `le="+Inf"`, and API warnings before assuming the service was so fast that p95 equaled 0.

### 14.12. Histograms Differ from Summary Quantiles

Client-side Summaries compute quantiles locally over the instrumentation library's internal window/algorithm; you **cannot aggregate** Summary quantiles across replicas with `sum by(le)` because they lack cumulative buckets. Classic histograms are chosen here because we need route/service aggregation and direct bucket fraction queries.

### 14.13. Extending to Native Histograms

When a metric source switches to native histograms:

```promql
histogram_quantile(
  0.95,
  sum by(job,route) (
    rate(demo_http_request_duration_seconds[5m])
  )
)
```

Use this only if that **series actually contains native histogram samples** with compatible server/client versions. The Python app in this lab does not expose native histograms, so this is an **extension example**, not expected to run directly on the current lab.

## 15. Latency SLOs: Percentage Meeting Threshold vs Error SLOs

### 15.1. Do Not Rely Only on p95 to Measure SLO Compliance

An SLO of “95% of requests ≤300ms” can be measured directly from the bucket whose upper bound is **exactly 0.3s**, which avoids quantile interpolation error:

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.3"
  }[5m])
)
/
sum by (job, route) (
  rate(demo_http_request_duration_seconds_count{
    job="demo-api"
  }[5m])
)
```

In degraded, the latency-only good fraction is around **80%**. The latency-bad fraction is ≈20%, breaching the 95% target.

### 15.2. Measuring Latency-Bad Requests/s

```promql
sum by (job, route) (
  rate(demo_http_request_duration_seconds_count{
    job="demo-api"
  }[5m])
)
-
sum by (job, route) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",le="0.3"
  }[5m])
)
```

This measures observations/s **greater than 300ms**. At degraded ~20 req/s with 20% slow, expect ~4 slow req/s, excluding fast 503s.

### 15.3. Marginal Fractions Do Not Determine the Joint Fraction

During degraded:

```text
P(HTTP success)       ≈ 0.85
P(latency ≤300ms)     ≈ 0.80
```

You cannot conclude automatically:

```text
P(HTTP success AND latency≤300ms) = 0.85×0.80 = 0.68
```

Multiplying to get 0.68 assumes **statistical independence**, which is not guaranteed in real systems. Nor can you take `min(0.85,0.80)=0.80` as the exact joint fraction.

### 15.4. Actual Joint Fraction in This Model

Because the script creates three **mutually exclusive** groups:

```text
ok:    65% → HTTP 200, fast 25ms
slow:  20% → HTTP 200, slow 400ms
error: 15% → HTTP 503, fast 60ms
```

Theoretical **P(success AND latency≤300ms)** = **65%**, not 68%, 80%, or 85%. Although we know this from the generator script, **a separate 5xx Counter and a status-less Histogram are insufficient to deduce 65% from production metrics alone**.

### 15.5. Instrumenting a Joint Good-Event Counter When Needed

In an extended version (not in the base sample app), you could add:

```python
GOOD = Counter(
    "demo_http_good_requests",
    "Successful /work requests completed in <=300ms",
    ["route", "method"],
)
GOOD.labels(route="/work", method="GET").inc(0)

# Once status and elapsed are known for the request, if BOTH pass:
if 200 <= status < 400 and elapsed <= 0.3:
    GOOD.labels(route="/work", method="GET").inc()
```

Place this `if` block on the **same request-completion path** right after determining status and elapsed time, ensuring retries never increment `GOOD` twice. Then the true “successful + fast” SLI is:

```promql
sum by (job, route) (
  rate(demo_http_good_requests_total[5m])
)
/
sum by (job, route) (
  rate(demo_http_requests_total[5m])
)
```

Ensure `GOOD` shares the exact same scope as the total request Counter. If 499/502 errors occur at an external reverse proxy before reaching the app, application instrumentation misses them, so end-to-end SLIs should be measured at ingress/client.

### 15.6. A Latency-Only Apdex Proxy

With satisfied ≤100ms and tolerated ≤500ms, a latency-only Apdex proxy is:

```promql
(
  sum by(job,route) (
    rate(demo_http_request_duration_seconds_bucket{
      job="demo-api",le="0.1"
    }[5m])
  )
  +
  sum by(job,route) (
    rate(demo_http_request_duration_seconds_bucket{
      job="demo-api",le="0.5"
    }[5m])
  )
)
/
(
  2 *
  sum by(job,route) (
    rate(demo_http_request_duration_seconds_count{
      job="demo-api"
    }[5m])
  )
)
```

This is an **Apdex-like latency score**; fast 503s still count as satisfied if the histogram lacks status labels. Do not call it a true user Apdex/SLO if policy treats 5xx errors as frustrated requests.

### 15.7. Traffic Guard for Latency SLO Alerts

An alert on latency >300ms breach rate:

```promql
(
  1 -
  (
    sum by(job,route) (
      rate(demo_http_request_duration_seconds_bucket{
        job="demo-api",le="0.3"
      }[5m])
    )
    /
    sum by(job,route) (
      rate(demo_http_request_duration_seconds_count{
        job="demo-api"
      }[5m])
    )
  )
) > 0.05
and on(job,route)
(
  sum by(job,route) (
    rate(demo_http_request_duration_seconds_count{
      job="demo-api"
    }[5m])
  ) > 5
)
```

Alerts only when >5% of requests are slow **and** volume >5 req/s. Thresholds are illustrative; real designs should consider SLO windows/error budgets rather than relying on a single 5m window as long-term policy.

### 15.8. Window Washout Time

When recovery starts at t=10m, a `rate[5m]` query at t=11m still includes ~4m of degraded samples; only around t≈15m does the last 5 minutes belong mostly to recovery. Thus, **do not expect a 5m-window alert to resolve immediately at t=10m**.

### 15.9. Histogram Buckets and Cardinality Budget

If a histogram has 9 finite bounds + `+Inf`, plus `_sum` and `_count`, series per **label combination** total roughly:

```text
10 _bucket series + 1 _sum + 1 _count = 12
```

Client libraries may also expose `_created` or process metrics; do not treat 12 as the grand total of all app metrics. Adding a 3-value `status_class` roughly triples histogram series, increasing scrape and TSDB costs.

### 15.10. Writing an Accurate SLO Statement

Do not write “p95 slowed to 450ms so 20% of requests failed”.

Write instead: “During the degraded phase, the server-side histogram indicates roughly **20% of requests took >300ms** and the error Counter indicates roughly **15% returned 5xx**; the overlap between these two sets cannot be determined from current marginal metrics alone. Bucket-interpolated p95 was approximately 450ms.”

## 16. Recording Rules and Alerting Rules for the Lab

### 16.1. Why Use Recording Rules?

Panels repeatedly query the same `sum(rate(...[5m]))` and `histogram_quantile` expressions. Recording rules precompute these series on a cadence for reuse by Grafana and alerts, reducing repeated scans of raw buckets — while adding new TSDB series and dependency on rule evaluation.

### 16.2. Complete `prometheus/rules.yml`

```yaml
groups:
  - name: demo-request-observability
    interval: 15s
    rules:
      - record: demo:request_rate5m:rps
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{
              job="demo-api",route="/work"
            }[5m])
          )

      - record: demo:server_error_rate5m:rps
        expr: |
          sum by (job, route) (
            rate(demo_http_requests_total{
              job="demo-api",route="/work",status=~"5.."
            }[5m])
          )

      - record: demo:error_ratio5m:ratio
        expr: |
          demo:server_error_rate5m:rps
          /
          demo:request_rate5m:rps

      - record: demo:duration_p95_5m:seconds
        expr: |
          histogram_quantile(
            0.95,
            sum by (job, route, le) (
              rate(demo_http_request_duration_seconds_bucket{
                job="demo-api",route="/work"
              }[5m])
            )
          )

      - record: demo:latency_within_300ms5m:ratio
        expr: |
          sum by (job, route) (
            rate(demo_http_request_duration_seconds_bucket{
              job="demo-api",route="/work",le="0.3"
            }[5m])
          )
          /
          sum by (job, route) (
            rate(demo_http_request_duration_seconds_count{
              job="demo-api",route="/work"
            }[5m])
          )

      - alert: DemoHighServerErrorRatio
        expr: |
          (demo:error_ratio5m:ratio > 0.10)
          and on (job, route)
          (demo:request_rate5m:rps > 5)
        for: 2m
        labels:
          severity: warning
          team: lab
        annotations:
          summary: 'High HTTP 5xx ratio on {{ $labels.route }}'
          description: '5m error ratio={{ $value }} (0-1)'

      - alert: DemoHighP95Latency
        expr: |
          (demo:duration_p95_5m:seconds > 0.30)
          and on (job, route)
          (demo:request_rate5m:rps > 5)
        for: 2m
        labels:
          severity: warning
          team: lab
        annotations:
          summary: 'High P95 latency on {{ $labels.route }}'
          description: 'Server-side p95={{ $value }} seconds'

      - alert: DemoScrapeTargetDown
        expr: up{job="demo-api"} == 0
        for: 1m
        labels:
          severity: critical
          team: lab
        annotations:
          summary: 'Prometheus cannot scrape demo-api'
```

### 16.3. Validating Syntax Before Loading

```bash
# The rule file in the lab directory can be validated directly on the host:
promtool check rules prometheus/rules.yml

# Config uses an absolute rule_files path INSIDE the container.
# Check the config against the filesystem Prometheus actually sees:
docker compose exec prometheus \
  promtool check config /etc/prometheus/prometheus.yml
```

Or run a compatible binary inside an **authorized** Prometheus container using the mounted paths. Passing `promtool check rules` verifies parsing and syntactic validity only — it does not prove an alert fired or Alertmanager delivered notifications.

### 16.4. Chained Recording Rules in the Same Group

`demo:error_ratio5m:ratio` references two recording rules defined earlier in the **same group**. Prometheus evaluates rules within a group sequentially at the same evaluation timestamp, making this dependency valid. Across separate groups, do not assume fixed evaluation ordering; design offsets/cadences carefully or query raw counters directly.

### 16.5. Why Record the Ratio Before Alerting?

Standardizing metric names ensures:

- Dashboards use a concise query: `demo:error_ratio5m:ratio`.
- Alert thresholds evaluate the exact same ratio and window.
- Learners can easily compare raw expressions against recorded results.

However, recording rules can fail or turn stale; always monitor rule health and `lastEvaluation` instead of assuming recorded metrics are always fresh.

### 16.6. What Does `for: 2m` Mean in This Experiment?

If the error ratio first exceeds 10% at evaluation t=5m and stays above continuously:

```text
t=5m    → pending
t=5m15s → pending
t=5m30s → pending
...
t=7m    → firing if continuously matching for a full 2 minutes
```

**Do not count from k6 degraded start at t=3m.** Initially `[5m]` still mixes in baseline, so the alert enters pending only once the ratio actually crosses the threshold at evaluation time.

### 16.7. Lab Thresholds Are Not Production Thresholds

`0.10` and `0.30` are illustrative thresholds chosen so the degraded phase can trigger alerts, not real product SLOs. In practice, calibrate thresholds based on SLIs/SLOs, traffic volume, severity, and route ownership.

### 16.8. Minimum Traffic Guards Prevent Meaningless Alerts

At near-zero traffic, `p95` is noisy and 5xx ratios suffer from tiny sample sizes. `demo:request_rate5m:rps > 5` suppresses those false alarms in the lab. However, if a service **is supposed to receive traffic**, you still need a separate no-traffic/availability alert rather than treating “guard suppressed the alert” as proof of health.

### 16.9. Why Keep `$value` Out of `severity` or `labels`?

Alert labels must remain stable. Never embed current p95 or error ratio values into `labels`, because changing values every tick creates new alert identities and resets the `for` pending timer; put dynamic values in `annotations`.

### 16.10. Alert Firing in Prometheus ≠ Notification Sent

Without Alertmanager configured, Prometheus still creates `ALERTS{alertstate="pending"}`/`firing` and exposes `/api/v1/alerts`. Notification delivery can only be evaluated once Alertmanager and a test receiver are integrated.

### 16.11. Reloading Rules in the Lab

In the Section 6 Compose setup, the lifecycle endpoint is disabled. After editing `prometheus/rules.yml`:

```bash
docker compose restart prometheus
```

Use this only in the lab; restarts can affect in-memory/pending alert state depending on flags/version, so deploy rules **before starting k6** rather than mid-incident unless specifically testing reload behavior. Production should use approved reload/SIGHUP/change procedures.

### 16.12. Verifying Rules Loaded

```bash
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=alert'
curl -fsS 'http://127.0.0.1:9090/api/v1/rules?type=record'
```

Verify exact names, healthy status, advancing `lastEvaluation`, and empty `lastError`. A valid rule file with a mismatched `rule_files` mount/path will not appear.

### 16.13. Observing Pending/Firing Alerts

```promql
ALERTS{alertname="DemoHighServerErrorRatio",alertstate="pending"}

ALERTS{alertname="DemoHighServerErrorRatio",alertstate="firing"}

ALERTS{alertname="DemoHighP95Latency",alertstate="firing"}
```

When active, the synthetic `ALERTS` series holds value 1 in its current state and turns stale once inactive. Do not expect its sample value to transition to 0 on resolution.

### 16.14. Recovery and `[5m]` + `for`

Once k6 switches to recovery, `[5m]` error ratio and p95 decline gradually. The alert resolves at the **first evaluation that stops matching** (with no extra hold unless `keep_firing_for` is configured). Resolution time will not align precisely with t=10m; confirm via `/api/v1/alerts` and queried metrics.

## 17. Designing a Grafana Dashboard from the Three Golden Signals

### 17.1. Grafana Is the UI; PromQL Is the Source of Truth

RPS, error ratio, and p95 can all be measured directly in the Prometheus expression browser without Grafana. Grafana helps place lines on a unified timeline, overlay load phase annotations, organize panels, and share dashboards.

### 17.2. Optional: Adding Grafana to Compose

Add this fragment under `services:` in `compose.yaml` in your lab folder:

```yaml
  grafana:
    image: grafana/grafana:11.6.0
    ports:
      - "127.0.0.1:3000:3000"
    depends_on:
      - prometheus
```

Start the lab service:

```bash
docker compose up -d grafana
```

Access the UI at `http://127.0.0.1:3000`. Use lab credentials and change default passwords if prompted; **never expose port 3000 publicly**, and never enter production credentials in a lab. When configuring the Prometheus data source from inside the **Grafana container**, use URL `http://prometheus:9090`, not `127.0.0.1:9090` (because localhost inside Grafana points to the Grafana container itself).

### 17.3. Dashboard Variables

For a single-instance lab, include at minimum:

```text
$job          = demo-api
$route        = /work
$instance     = demo-api:8000 (if needed)
```

In multi-instance production, populate variables from labels and apply bounded matchers like `job="$job"` and `route="$route"`. Avoid template variables that pull unbounded raw URL paths or user IDs.

### 17.4. Minimum Panel Table

| Panel | Query | Unit | Visualization |
|---|---|---|---|
| 1. Request RPS | `demo:request_rate5m:rps` | requests/s | Time series |
| 2. HTTP 5xx RPS | `demo:server_error_rate5m:rps` | errors/s | Time series |
| 3. Error ratio | `demo:error_ratio5m:ratio` | percent (0–1) | Time series |
| 4. p50 latency | `histogram_quantile(0.50, sum by(job,route,le)(rate(..._bucket[5m])))` | seconds | Time series |
| 5. p95 latency | `demo:duration_p95_5m:seconds` | seconds | Time series |
| 6. p99 latency | `histogram_quantile(0.99, sum by(job,route,le)(rate(..._bucket[5m])))` | seconds | Time series |
| 7. ≤300ms fraction | `demo:latency_within_300ms5m:ratio` | percent (0–1) | Time series |
| 8. Buckets | `sum by(job,route,le)(rate(..._bucket[5m]))` | observations/s | Heatmap/histogram-aware |
| 9. Demo target up | `up{job="demo-api"}` | 0/1 | State timeline |
| 10. Alert states | `ALERTS{alertname=~"Demo.*"}` | 0/1 presence | State timeline |

Replace `...` in the table with the **full metric name** from Sections 13–14; do not paste `..._bucket` literally into Prometheus as an identifier.

### 17.5. Direct Raw-Counter RPS Query

```promql
sum by(job,route) (
  rate(demo_http_requests_total{job="demo-api"}[5m])
)
```

Use this to verify `demo:request_rate5m:rps`. If the recorded series is missing while the raw expression returns data, check rule loading and evaluation health first.

### 17.6. Error Percentage Panel

```promql
100 * demo:error_ratio5m:ratio
```

If using Grafana unit **Percent (0–100)**, value 15 renders as 15%. If using **Percent (0.0–1.0)**, keep the bare ratio `0.15`. Never multiply by 100 twice.

### 17.7. P95 in Milliseconds

```promql
1000 * demo:duration_p95_5m:seconds
```

Set display unit to **milliseconds (ms)**. If plotting the raw recorded `0.45`, keep unit as seconds. You can overlay p50/p95/p99 together as long as legends distinguish each quantile clearly.

### 17.8. Configuring the Histogram Heatmap

For a classic histogram, query:

```promql
sum by (le) (
  rate(demo_http_request_duration_seconds_bucket{
    job="demo-api",route="/work"
  }[5m])
)
```

This returns bucket rates that are **cumulative** over `le`. In Grafana Heatmap, enable Prometheus classic-histogram bucket calculation/transformations to convert cumulative series into disjoint bands; never plot cumulative values as if each `le` represented requests **only inside that band**.

If your Grafana version lacks the matching bucket transformation, use PromQL **bucket subtraction** from Section 13 to create independent band series.

### 17.9. Load Phase Annotations

Add annotations/markers:

```text
T0       baseline starts
T0+3m    degraded starts (15% 503, 20% slow)
T0+10m   recovery starts
T0+16m   load ends
```

Annotations mark **changes in test input**, not instants when RPS/error ratio immediately reach steady state (PromQL `[5m]` smooths transitions).

### 17.10. Threshold Highlighting Without Hiding Traffic

Coloring thresholds at 10% errors and 300ms p95 aids visual triage. Still, because ratios and p95 become noisy at low RPS, place the RPS panel directly beside error and latency panels. A green indicator caused by missing data is never a passing result.

### 17.11. What Should Legends Include?

```text
{{job}} / {{route}}
{{instance}} (when displaying per instance)
{{status}} (for status breakdowns)
{{le}} (for bucket debugging)
```

Do not include `instance` in legends when `instance` was aggregated away; legends must reflect the dimensions preserved by the query.

### 17.12. Dashboard Refresh Rate

With 5s Prometheus scraping and 15s rule evaluation, a 5–15s Grafana refresh interval is ample; refreshing every 100ms is unnecessary. Heavy queries refreshing too fast compete for CPU with the app and Prometheus, distorting benchmarks.

### 17.13. Heatmaps and Time Series Answer Different Questions

A heatmap answers “how is observation density spread across latency bands over time?”. A p95 time series answers “what is the estimated 95th percentile at each step?”. A p95 spike alone does not reveal which request subpopulations shifted, whereas a heatmap exposes bimodal distributions.

### 17.14. Verifying Data Source and Time Range

If a Grafana panel disagrees with the Prometheus expression browser, check data source URL, time range, step/min interval, query window, variables, and data freshness. Never tweak PromQL just to force charts to match before confirming both UIs query **the same Prometheus instance over the same time range**.

### 17.15. Minimum Visual/Data Evidence Package

Learners should submit:

- Full three-phase dashboard screenshot with phase annotations.
- Screenshot or query output of histogram buckets/heatmap during the degraded plateau.
- Screenshot/table of pending/firing alerts (if rules ran).
- k6 summary and `dropped_iterations`.
- Table of raw PromQL values with UTC evaluation timestamps.

Screenshots lacking timestamps, legends, or query strings must include accompanying JSON/PromQL tables so they do not become ambiguous evidence.

## 18. Cross-Checking k6 and Prometheus Data Sources

### 18.1. Two Perspectives Measuring at Different Points

```mermaid
sequenceDiagram
  participant K as k6 client
  participant A as demo-api
  participant P as Prometheus
  K->>A: GET /work
  Note over K: http_req_duration starts/ends at client
  Note over A: Handler perf_counter start
  A-->>K: HTTP 200 or 503
  Note over A: Counter + Histogram updated
  P->>A: GET /metrics (every 5s)
  A-->>P: Cumulative counters + buckets
  Note over P: rate/quantiles over 5m window
```

k6 captures network/proxy/connection cost and timeouts; Prometheus app metrics capture handler execution duration for handlers that actually ran.

### 18.2. Mapping Table

| k6 Perspective | Prometheus Perspective | When Can They Differ? |
|---|---|---|
| `iterations` | `increase(requests_total)` | Multiple requests/iteration, dropped/canceled iterations, unreachable handler |
| `http_reqs` | `/work` Counter | k6 includes health/auth calls, network rejects before handler |
| `http_req_failed` | 5xx error ratio | Client timeout/transport failures vs intentional 503 |
| `http_req_duration avg` | `rate(_sum)/rate(_count)` | Client vs server latency measured at different points |
| `http_req_duration p95` | `histogram_quantile(0.95,rate(_bucket))` | Raw latency vs bucket interpolation and differing windows |
| `dropped_iterations` | No equivalent HTTP metric | Iteration never started |
| k6 scenario tags | Prometheus `job/route/status` labels | k6 phase tags do not become server labels automatically |

### 18.3. Expected Differences in Mean Latency

Even when the handler mostly calls `time.sleep(0.025)`, client HTTP latency can be slightly higher due to TCP handshake, DNS, scheduling, or host networking. Over Docker bridge loopback on one host, the delta is usually small, yet **0ms overhead is never guaranteed**.

### 18.4. Percentile Differences from Histogram Resolution

k6 stores raw trend timing samples, whereas classic histograms store only bucket counts. True p95 may sit near 400ms while Prometheus interpolates ~450ms. Do not force both tools to match to the millisecond.

### 18.5. Differences Due to Time Windows

`k6 summary` reports **whole-run aggregates** unless filtered by submetrics/scenario tags. PromQL `rate[5m]` is a **rolling window**. Always compare per-phase/time-aligned k6 data against the same Prometheus window — never whole-run k6 p95 against a single point of Prometheus `rate[5m]` p95.

### 18.6. Differences from `rate` Extrapolation

Prometheus `rate` calculates slope/extrapolates across samples in the range and adjusts for Counter resets. Seeing 19.97 RPS instead of 20.00 is normal, as is `increase` returning fractional counts. Evaluate small gaps in light of scrape alignment and windows rather than rounding alone.

### 18.7. Differences When Target Load Is Missed

If k6 targets 20/s but `dropped_iterations` rises, Prometheus only sees traffic from **iterations actually started**. Never use the theoretical 8,400 figure as the denominator for “observed server error ratio”. Use measured Counter totals over the same scope.

### 18.8. Differences on k6 Timeout

k6 can time out before the handler finishes. Python may still send 200/503 later and increment its Counters, while k6 logs a network failure. That is not necessarily a metrics bug — it reflects **different observation points and completion definitions**.

### 18.9. Differences If HTTP Retries Are Enabled

The sample k6 script sends one GET per iteration without application-level retries. If replaced with a retrying client, one business operation can generate multiple HTTP attempts, inflating HTTP Counters above user operation counts. Separate `operations_total` vs `http_requests_total` when needed and document retry semantics.

### 18.10. Differences from Clock and Tick Alignment

Even with host and containers synchronized to UTC, k6 scheduling, Prometheus scrape ticks, and rule evaluation timestamps are not lockstepped. Use annotations and wide enough plateaus to compare trends rather than enforcing second-by-second alignment.

### 18.11. Cross-Checking Using Request Totals

Without restarts or scrape gaps, total server Counter growth between `t_start` and `t_end` should closely track handler-accepted requests:

```promql
sum(
  increase(demo_http_requests_total{
    job="demo-api",route="/work"
  }[16m])
)
```

For a 16-minute comparison, evaluate at `t_end` without stray requests before/after the run. Because `increase` extrapolates, a few requests of difference is normal.

### 18.12. Expected / Actual Template Table

| Metric | Baseline | Degraded | Recovery Settled |
|---|---:|---:|---:|
| k6 target requests/s | 10 | 20 | 10 |
| k6 achieved requests/s | (Measure) | (Measure) | (Measure) |
| Server RPS `[5m]` | (Measure) | (Measure) | (Measure) |
| Server 5xx/s | (Measure) | (Measure) | (Measure) |
| Error ratio | ≈0% expected | ≈15% expected | ≈0% expected |
| Server p50 | (Measure) | (Measure) | (Measure) |
| Server p95 | (Measure) | (Measure) | (Measure) |
| Server p99 | (Measure) | (Measure) | (Measure) |
| Fraction ≤300ms | ≈100% | ≈80% | ≈100% |
| k6 dropped iterations | (Measure) | (Measure) | (Measure) |
| Prometheus `up` | 1 | 1 | 1 |

Expected placeholders are not actual results. If no runtime environment is available, clearly mark the table `SIMULATED` and do not mark measurements as verified.

### 18.13. Confidence vs Correctness

Seeing ~15% errors does not prove instrumentation is sound if:

- Request volume is tiny or many series failed to scrape.
- The Counter only captures k6-triggered 503s while load-balancer errors are missed.
- An app restart mid-phase left source series stale.
- Queries drop status/instance labels incorrectly.

Verifying the full pipeline end-to-end is required before trusting any metric, not just seeing an expected headline number.

### 18.14. Choosing the Authoritative Evidence Source by Question

- **Did users experience timeouts?** Prioritize client/ingress/k6/RUM metrics.
- **How many requests did the handler process?** Prioritize the server Counter.
- **Did Prometheus scrape reliably?** Prioritize `up`, scrape samples, and logs.
- **Did the SLO alert fire?** Prioritize Prometheus rules API/`ALERTS` and exact expressions.
- **Did on-call get paged?** Check Alertmanager and receiver logs separately.

## 19. Cardinality, Resource Usage, and Measurement System Capacity

### 19.1. Separating Three Kinds of Load

```text
Application load
  = incoming requests/s × CPU/IO/heap work per request

Prometheus ingestion load
  = scraped series count × scrape frequency

PromQL/query load
  = samples/series scanned × query frequency/concurrency
```

These three are related yet **distinct**. A Counter climbing rapidly under high RPS remains **one series** (when labels stay fixed). Adding `request_id` creates a new series per request, posing an entirely different risk.

### 19.2. Why Increasing RPS Does Not Increase Series Cardinality

When load grows 10/s → 20/s while `route="/work"`, `method="GET"`, and `status="200|503"` stay fixed, **the series set stays constant**. Only Counter and bucket values climb faster. TSDB writes one sample per series per scrape, not 20 TSDB samples/s per Counter just because 20 requests/s arrived.

### 19.3. Estimating Classic Histogram Series Count

In the code:

```text
Finite buckets = 9
+Inf bucket    = 1
_sum           = 1
_count         = 1
-----------------
Total core histogram series per route+method = 12
```

Pre-initialized Counter statuses `200,400,500,503` add **4 core Counter series**. Total core demo metrics ≈ **16 time series/instance**. Auxiliary `_created` series from the Python client and process/Python runtime metrics are **excluded** from the 16 count; check actual `/metrics` inventory for full totals.

### 19.4. Series Cost When Expanding Labels

Suppose a real service has:

```text
routes             = 500 distinct normalized routes
methods            = 2
status codes       = 5
histogram time series per route-method = 12
```

Rough estimate:

```text
Counter series     ≈ 500 × 2 × 5   =  5,000
Histogram series   ≈ 500 × 2 × 12  = 12,000
Total core         ≈ 17,000 series / instance
```

This is an **upper bound assuming every combination occurs**; Python client libraries create label combinations lazily, so real counts may be lower. Across 10 replicas, core series could approach ~170,000 if all combinations are emitted. Do not quote 17,000 for this single-route lab.

### 19.5. Risk from Raw URLs

Using `route="/user/12345"`, `route="/user/12346"`, ... instead of `route="/user/{id}"` grows series linearly with requests. The 12-series-per-route-method histogram multiplies that explosion by 12. Normalize routes before instrumentation and never include raw paths or query strings in labels.

### 19.6. How Scrape Frequency Affects Ingestion

With **16 core series** scraped every 5s:

```text
16 / 5 ≈ 3.2 core samples/s (request Counter + histogram only)
```

Scraped every 30s:

```text
16 / 30 ≈ 0.53 core samples/s
```

That is a **6× difference** in sample ingestion rate for the same series count. Longer scrape intervals reduce temporal resolution and slow alerting/rate windows; balance visibility against ingestion cost.

### 19.7. Do Not Confuse Request Rate with Prometheus Sample Rate

At 20 requests/s from k6, the in-app Counter increments 20 times per second, while Prometheus **scrapes its value** once every 5s — about 0.2 TSDB samples/s **for that series**. `rate` reconstructs the 20 req/s slope from those scraped points.

### 19.8. Estimating the Sample Component of Disk Usage

Suppose 16 series × 5s scrape × 1 day:

```text
16 × (86400 / 5) = 276,480 float samples/day
```

Assuming ~1.5 bytes per compressed sample:

```text
276,480 × 1.5 ≈ 414,720 bytes ≈ 405 KiB
```

**This is not total TSDB disk usage.** Index/label metadata, WAL, checkpoints, Head chunks, compaction peaks, Python/runtime/self metrics, filesystem overhead, and other jobs also consume space. Size volumes using `prometheus_tsdb_storage_blocks_bytes`, `chunks_head`, available disk/PVC metrics, and observed growth.

### 19.9. Target `scrape_samples_scraped`

```promql
scrape_samples_scraped{job="demo-api"}

scrape_samples_post_metric_relabeling{job="demo-api"}
```

These are **per-scrape Gauges** recording sample counts, **not cumulative Counters**. Never apply `rate(scrape_samples_scraped[5m])` to measure RPS or sample append rate.

### 19.10. TSDB Append Throughput

```promql
sum without (type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

This self-monitoring metric tracks samples/s appended to the Prometheus Head (a `type` label may exist depending on version) across all targets and recording rules. It does **not** equal application requests/s or `demo_http_requests_total`.

### 19.11. Controlling Query Cost

This query:

```promql
histogram_quantile(
  0.95,
  sum by (job, route, le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

can scan many series as routes and instances grow. Recording rules reduce repeated dashboard scan cost at the price of extra series and rule evaluations. Monitor `prometheus_rule_group_last_duration_seconds`/`interval_seconds`, evaluation failures, and missed iterations as scale grows.

### 19.12. Preventing the Load Generator from Becoming the Bottleneck

k6 also needs CPU, RAM, networking, and VUs. When co-located on the same host as demo-api and Prometheus, resource contention can degrade latency **because of the generator itself**, not application code. For real production benchmarks, isolate the load generator on separate hardware and monitor both sides; in a single-host lab, note co-location as a limitation.

### 19.13. VUs Are Not Fixed Concurrent Requests

In an arrival-rate executor, VUs are simply workers scheduled to start iterations. Actual concurrency depends on request duration and slow fraction, following Little's Law `L ≈ λW` in steady state, though queuing and phase transitions shift the approximation.

### 19.14. Backpressure and Queuing

If the server cannot sustain 20/s, requests queue up, increasing p95, client timeouts, or dropped iterations. The sample `ThreadingHTTPServer` + `sleep` app does not fully simulate production framework queues or connection pools. This does not invalidate metric lessons, but **limits conclusions about real server capacity**.

### 19.15. Short Load Tests Do Not Prove Production Endurance

A single 16-minute synthetic run cannot prove:

- 24/7 sustained stability.
- Real downstream database/cache failure behavior.
- Proper autoscaling under real load.
- Production p99 matching the lab distribution.
- 30-day SLO compliance.

Production readiness requires realistic workload modeling, soak tests, representative datasets, quotas, and proper security/change approval.

## 20. Diagnostic Runbook for Unexpected Results

### 20.1. Always Verify Measurement Integrity First

```mermaid
flowchart TD
  A["RPS/errors/p95 not as expected"] --> B{"k6 dropped_iterations?"}
  B -->|Yes| C["VU/CPU/network/target saturation"]
  B -->|No| D{"Prometheus up=1?"}
  D -->|No| E["Scrape/target/network/exporter"]
  D -->|Yes| F{"Counters rising and labels right?"}
  F -->|No| G["App instrumentation/label/target mismatch"]
  F -->|Yes| H{"Same time window and metric semantics?"}
  H -->|No| I["5m mixing / units / status / histogram buckets"]
  H -->|Yes| J["Analyze service behavior and bottlenecks"]
```

### 20.2. Symptom A — k6 Shows 20 req/s but Prometheus Shows ~10 req/s

Steps:

1. Check `dropped_iterations`, actual `http_reqs`, and degraded scenario tags.
2. Confirm `BASE_URL` points to the lab container service, not another host.
3. Inspect k6 network errors/timeouts and average/p95 duration.
4. Check Prometheus `up`, `scrape_samples_scraped`, and Counter labels.
5. Check whether requests miss `/work`, retry, or fail at a proxy before the handler.
6. Compare `rate[1m]`/`rate[5m]` and evaluate inside the degraded plateau rather than right at a boundary.

Never double chart values or shrink the denominator just to “make it match k6”.

### 20.3. Symptom B — 503s Appear During Baseline

Check:

- Did `/work?scenario=error` smoke tests run right before the test?
- Does `rate[5m]` still include smoke errors during early baseline?
- Is an old k6 container or duplicate Compose project still running?
- Did source status labels fluctuate?
- Are real 503s happening due to server exceptions or proxies?

Keep smoke tests well separated from measurement runs; never delete TSDB/WAL just to hide baseline errors.

### 20.4. Symptom C — Error Ratio Is Empty Instead of 0%

In another implementation, the `status=503` numerator might never have been initialized, the denominator may be absent, or label matchers may disagree. In our sample code, `503` is pre-initialized via `inc(0)` so a 0 series exists once traffic runs. Verify raw Counters and total rate before adding fallbacks; under zero traffic, `0/0` is not “0% errors”.

### 20.5. Symptom D — Error Ratio Exceeds 100%

Since 5xx requests are a subset of total requests from the same source and window, the ratio should be ≤1 (ignoring minor query/TSDB jitter). If significantly >1:

- Do numerator and denominator have mismatched labels/instances?
- Did the denominator filter `status="200"` instead of all statuses?
- Are duplicate scrape targets or broken joins present?
- Do recording rules evaluate on different windows or offset cadences?

Never mask broken data with `clamp_max(ratio,1)` without finding the root cause.

### 20.6. Symptom E — p95 Does Not Rise Despite Slow Requests

1. Is `observe` called for the `slow` path?
2. Does `_bucket{le="0.5"}` rise during degraded?
3. Did aggregation preserve `le` and filter the right `job/route`?
4. Do bucket boundaries actually distinguish ≤300ms from 400ms?
5. Is the query time range still sitting in baseline or recovery?
6. Did k6 actually generate the slow probability and receive slow responses?
7. Are you plotting p50 by mistake or confusing ms vs seconds?

### 20.7. Symptom F — p95 Is ~450ms When Slow Code Sleeps 400ms

This can be normal **bucket interpolation**: 20% of observations land in (300,500]ms, placing p95 75% into that bucket at ~450ms. Compare against client-side k6 p95 and bucket counts; add tighter bounds around 0.4s if higher precision is needed, weighing series cost.

### 20.8. Symptom G — Grafana Heatmap Counts Exceed Total RPS

Classic buckets are **cumulative**. If a panel sums across `le` labels as disjoint bands, each request is counted multiple times. Enable histogram-aware heatmap transformation or subtract adjacent bucket rates; never sum cumulative bucket counters raw.

### 20.9. Symptom H — p95 Remains High After Recovery Begins

Check in order:

- `rate[5m]` still holds degraded samples for ~5 minutes after recovery starts.
- Did k6 have slow requests still in flight across the boundary?
- Is the app genuinely receiving `scenario=ok`, with no leftover load?
- Is CPU/memory/queuing saturated?
- Does a recording rule add evaluation lag?

Do not reset Prometheus or the app just to turn charts “green” immediately after recovery.

### 20.10. Symptom I — k6 Checks PASS While `http_req_failed` Is ~9%

This can match the scenario **by design**: checks expect 503 during intentional error draws, while `http_req_failed` classifies 503 as a failed HTTP status. Across 16 minutes, expected intentional 503 share is ~9.13%. Inspect k6 phase tags and server 5xx Counters rather than deleting checks.

### 20.11. Symptom J — Counter Increments While Histogram `_count` Stays Flat

In the sample code, both update inside `finally`. If they diverge over the same scope and window:

- Does a code path increment the Counter without calling `observe`?
- Is a request counted twice?
- Does the histogram query drop route/method labels?
- Did a process restart or client registry mismatch occur?
- Are two exporters/versions running simultaneously?

Fix instrumentation before interpreting percentiles.

### 20.12. Symptom K — Prometheus Target Shows `up=0`

Check container health, logs, reachability of `demo-api:8000` from Prometheus's network, port binding, `/metrics` output, and scrape timeout. An app handler might still serve users even when `/metrics` is slow or unreachable; `up=0` indicates a scrape failure, not necessarily user-endpoint downtime.

### 20.13. Symptom L — Prometheus `rate` Query Returns Empty

Possibly only one sample exists so far, metric names/labels are wrong, the target went stale, or the query time falls outside retention. Check raw Counters, `up`, and `/api/v1/targets`; use a window spanning at least two scrapes. Never replace empty with 0 when detecting telemetry loss is required.

### 20.14. Symptom M — Alert Never Fires

Verify:

1. The rule appears in `/api/v1/rules?type=alert`.
2. Rule health is ok and `lastEvaluation` advances.
3. `demo:error_ratio5m:ratio` or p95 **actually exceeds threshold**.
4. Minimum RPS >5 holds.
5. `activeAt` plus `for: 2m` has elapsed continuously.
6. Source labels remain stable across evaluations.
7. The degraded phase lasted long enough to sustain the breach past `[5m]` blending.

Not firing can be **expected behavior** when `[5m]` still blends baseline and keeps the ratio under 10%.

### 20.15. Symptom N — Alert Firing in Prometheus but No Slack/Email Received

Local Prometheus in the sample Compose stack **has no Alertmanager by default**. Notifications require deploying a lab Alertmanager with a test sink, routing, silences, inhibition, and `group_wait`. Never relax `for` or thresholds to compensate for an unconfigured delivery pipeline.

### 20.16. Symptom O — Grafana Uses the Wrong Prometheus URL

Inside the Grafana container, `http://127.0.0.1:9090` resolves to Grafana itself, not Prometheus. Use `http://prometheus:9090` over the Compose network. Use `http://127.0.0.1:9090` only when Grafana runs **directly on the host**.

### 20.17. Symptom P — Host CPU Spikes Cause Erratic Results

Co-locating k6, demo-api, Prometheus, and Grafana on one host creates CPU/disk/network contention. Stop unnecessary workloads in your **isolated lab**, reduce load if unsafe, or move the load generator off-host. Document host contention as a methodological limitation.

### 20.18. Brief Investigation Template

```text
SYMPTOM: error ratio empty at 10:05 UTC
PROMETHEUS_INSTANCE: demo-lab Prometheus
K6_PHASE: degraded, target 20/s
K6_DROPPED_ITERATIONS: ...
SCRAPE_UP: ...
RAW_503_COUNTER_PRESENT: ...
RAW_TOTAL_COUNTER_PRESENT: ...
RATE_NUMERATOR: ...
RATE_DENOMINATOR: ...
WINDOW: [5m], evaluation time: ...
ROOT_CAUSE: ...
FIX & RETEST: ...
```

Never accept “Prometheus had a bug” as a root cause without isolating ingestion, querying, semantics, metadata, or the load generator.

## 21. Extended Experiments: Controlled Load Variations

### 21.1. Why Vary One Independent Variable at a Time?

The base scenario changes **arrival rate, error probability, and slow probability simultaneously** during degraded. While great for reading all three signals together, it cannot isolate single causal claims such as “higher RPS increased p95”. To isolate effects:

- Hold two variables constant.
- Vary **one** variable.
- Run long enough for windows to stabilize.
- Repeat if confidence bounds are needed.

### 21.2. Experiment E1 — Traffic Increase Only

```text
Baseline: rate=10/s, P(error)=0%, P(slow)=0%
Variant:  rate=20/s, P(error)=0%, P(slow)=0%
```

RPS should double while error ratio and p95 stay near baseline unless the server saturates. If p95 climbs sharply even when all requests use `scenario=ok`, suspect contention, queuing, or generator bottlenecking. This is a cleaner test for studying capacity.

### 21.3. Experiment E2 — Error Probability Increase Only

```text
Both phases: 20 req/s, 0% slow
Before: 0% errors
After:  15% errors
```

Expected 5xx/s rises to ~3; p95 shifts **disproportionately little** because the 60ms error path differs only mildly from the 25ms ok path. Never assume errors are always slow.

### 21.4. Experiment E3 — Slow Probability Increase Only

```text
Both phases: 20 req/s, 0% errors
Before: 0% slow
After:  20% slow
```

Expected p95 and >300ms fraction increase while 5xx stays ~0%. This isolates **latency degradation without HTTP errors**.

### 21.5. Experiment E4 — Longer Slow Requests

Keeping 20% slow, change `sleep(0.4)` to `sleep(0.8)` **only in a lab app variant**. With histogram bounds `0.5` and `1.0`, p95 should shift into (0.5,1.0]s. Watch k6 `dropped_iterations` closely because slower requests hold VUs longer.

### 21.6. Experiment E5 — Bucket Resolution

Compare two histogram versions:

```text
Version A bucket bounds: 0.1, 0.3, 0.5, 1, +Inf
Version B bucket bounds: 0.1, 0.3, 0.35, 0.4, 0.45, 0.5, 1, +Inf
```

Hold the workload constant. Version B estimates p95 closer to raw k6 latency around 400ms, at the cost of extra `_bucket` series. **Never** change histogram bucket schemas mid-run and merge both schemas as if uniform; isolate versions and record schema metadata.

### 21.7. Experiment E6 — Changing Scrape Interval

Compare 5s vs 30s scraping while keeping workload and metrics fixed:

- Long-run 5m RPS should stay close.
- Short-term charts have different temporal resolution.
- TSDB samples/s differ by ~6× for the same series.
- `rate[30s]` under 30s scraping suffers from sparse samples/jitter.

Never conclude “fewer samples means fewer requests arrived”.

### 21.8. Experiment E7 — Changing PromQL Range Window

On the same raw data, plot `rate[1m]`, `rate[5m]`, and `rate[10m]`. At phase transitions, 1m reacts rapidly while 10m lags and blends phases. Analyze the tradeoff between **noise** and **time-to-detect**.

### 21.9. Experiment E8 — Closed vs Open Load Models

Compare `constant-vus` (10 VUs) vs `constant-arrival-rate` (20/s) as latency increases. Closed-model RPS drops when responses slow down because each VU waits before looping; open-model maintains starts/s as long as VUs remain available. Do not call two runs with different effective throughput “the same load”.

### 21.10. Experiment E9 — Short Client Timeout

In the lab, lower client timeout from 3s to 100ms while the slow path sleeps 400ms. k6 logs widespread client timeouts, while the server still finishes requests and records HTTP 200 with ~400ms latency. This demonstrates **observation-point divergence** and requires stop conditions to prevent overload.

### 21.11. Experiment E10 — Recording Rule vs Raw Query

Compare `demo:duration_p95_5m:seconds` (evaluated every 15s) against raw `histogram_quantile(...[5m])` at nearby timestamps. Small offsets come from evaluation timing/freshness; larger discrepancies call for checking labels, sources, and rule health.

### 21.12. Experiment E11 — Per-Instance Histograms

With two `demo-api` instances in staging:

```promql
histogram_quantile(
  0.95,
  sum by(instance,le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

versus aggregate p95:

```promql
histogram_quantile(
  0.95,
  sum by(le) (
    rate(demo_http_request_duration_seconds_bucket[5m])
  )
)
```

Never average per-instance p95 to obtain global p95. Ensure both instances share identical bucket layouts and avoid duplicate scrapes that double-count traffic.

### 21.13. Experiment E12 — Bounded Label Cardinality

In a lab exporter, add `region="a|b|c"` **with exactly 3 values** and split traffic across regions; measure series counts before and after. Do not inject raw request IDs or session IDs to demonstrate explosions live — use math on paper to prove the risk without stressing TSDB.

### 21.14. Experiment E13 — Zero Traffic

Stop k6 while keeping the app and Prometheus healthy:

```promql
up{job="demo-api"}                        # remains 1
sum(rate(demo_http_requests_total[5m]))   # decays to 0
```

Error ratio becomes NaN when denominator = 0. **Never** display 0% errors as a healthy pass if the service is expected to receive traffic.

### 21.15. Experiment E14 — Unscrapable Service

In the lab only, make the `demo-api` container unreachable while still configured in Prometheus target discovery; `up=0`, server Counters freeze and turn stale. Any k6 requests now fail with network errors rather than intentional 503s. Verify `DemoScrapeTargetDown` fires, then **restore the lab promptly** after collecting evidence.

### 21.16. Experiment E15 — Native Histograms

If using an SDK/backend supporting native histograms, run the same workload and compare:

- Classic bucket series count vs native histogram sample count.
- Sample-type-specific `histogram_quantile` syntax.
- `histogram_count`, `histogram_sum`, and `histogram_fraction`.
- Cardinality, TSDB storage, and Prometheus version constraints.

**Do not expect** the Section 5 Python app to become native simply by altering PromQL; that requires an extended instrumentation setup.

### 21.17. Experiment E16 — OpenTelemetry Pipeline

In real architectures, instrumentation may push OTel metrics through a Collector exported to Prometheus. When extending to this pattern, reconcile temporality, histogram bucket translation, resource-attribute-to-label mapping, scrape metadata, and cardinality. Test **exactly one ingest pipeline** at a time to avoid double-counting from scraping both `/metrics` and the Collector.

### 21.18. Experiment E17 — Short Tail-Latency Spike

Inject 30s of 80% slow requests then return to 0% while keeping rate fixed. Compare p95 on `[1m]` vs `[5m]`; the longer window keeps the spike visible longer on charts. Recognize that **the window is part of the SLI definition**, not just a display parameter.

### 21.19. Experiment E18 — Checking Counter vs Histogram Count Consistency

```promql
sum(rate(demo_http_requests_total[5m]))
-
sum(rate(demo_http_request_duration_seconds_count[5m]))
```

In the sample code, expect near 0 (within minor precision/jitter). Large divergence warrants checking matching scopes and one-observation-per-request logic. Do not apply this subtraction if the Counter includes routes excluded from the histogram.

### 21.20. Principles for Interpreting Every Variant

For each new experiment, record:

```text
Independent variable changed:
Variables held constant:
Expected change in RPS:
Expected change in 5xx:
Expected change in latency distribution:
Expected change in resource usage:
Observed values / uncertainties:
Alternative explanations:
```

Never claim “higher RPS caused higher 5xx” if you also raised `scenario=error` probability in the same run.

## 22. Project Report and Acceptance Criteria

### 22.1. Report Structure

A verifiable report should include:

1. **Goals/SLOs:** RPS, 5xx ratio, p95, ≤300ms fraction.
2. **Environment:** images/versions, host resources, networking, Prometheus scrape/eval intervals.
3. **Workload:** k6 scenarios/phases, target arrival rates, VUs, error/slow probabilities.
4. **Input integrity:** `up`, exporter metrics, k6 `dropped_iterations`, process restarts.
5. **Data:** exact PromQL queries + UTC timestamps + chart panels.
6. **Results:** expected vs actual per phase, with units.
7. **Analysis:** histogram interpolation, window smoothing, error-vs-latency overlap limitations.
8. **Alerts:** pending/firing/resolved timeline, `for` behavior, notification test scope.
9. **Cost/Sustainability:** cardinality, TSDB samples, host saturation, route label policy.
10. **Limitations/Next steps:** client vs server gaps, lack of production workload mix, planned improvements.

### 22.2. Run Metadata Template

```text
RUN_ID: demo-load-001
RUN_START_UTC: 2026-12-01T10:00:00Z
RUN_END_UTC: 2026-12-01T10:16:00Z
SUT: demo-api container, Python 3.12
METRICS_LIBRARY: prometheus-client 0.21.1
PROMETHEUS_IMAGE: prom/prometheus:v3.5.0
K6_IMAGE: ghcr.io/grafana/k6:0.54.0
SCRAPE_INTERVAL: 5s
EVALUATION_INTERVAL: 15s
PHASES: baseline 3m/10rps; degraded 7m/20rps; recovery 6m/10rps
K6_DROPPED_ITERATIONS: <actual>
APP_RESTARTS: <actual>
PROMETHEUS_UP: <actual>
NOTES: Synthetic lab only
```

Timestamps and versions above are templates only; replace with real run values and never copy `2026-12-01...` verbatim as executed data.

### 22.3. Three-Phase Metrics Table Template

| Field | Baseline late | Degraded plateau | Recovery settled |
|---|---:|---:|---:|
| Evaluation timestamp UTC | | | |
| Target rate (iterations/s) | 10 | 20 | 10 |
| Actual k6 http_reqs/s | | | |
| Prometheus RPS | | | |
| Prometheus 5xx/s | | | |
| Prometheus 5xx ratio % | | | |
| Server mean latency ms | | | |
| Server p50 ms | | | |
| Server p95 ms | | | |
| Server p99 ms | | | |
| Fraction ≤300ms % | | | |
| k6 client p95 ms | | | |
| k6 dropped iterations | | | |
| `up` / query warnings | | | |
| Alert state | | | |

### 22.4. Investigation Summary Template

```text
KPI-1 TRAFFIC
Expected: baseline 10rps, degraded 20rps, recovery 10rps
Observed: ...
Reason of deviations: ...

KPI-2 ERRORS
Expected: 0% / ~15% / 0%
Observed: ...
5xx definition + total denominator: ...

KPI-3 LATENCY
Expected: p95 grows, <=300ms fraction ~100/80/100%
Observed: ...
Histogram bucket interpolation caveat: ...

INTEGRITY
k6 dropped iterations: ...
Prometheus scrape and process resets: ...
Time alignment / PromQL window: ...

DECISION
What do measurements support?
What remains unproven?
What would be changed in production instrumentation?
```

### 22.5. Quantitative Data Criteria

**PASS** if:

- Target `up=1` during measurement phases (except dedicated negative tests).
- Counters/histograms expose expected labels and increment with `/work` requests.
- PromQL RPS, 5xx ratio, p95, and bucket fraction include full query strings and time scopes.
- Error/slow patterns align qualitatively with input probabilities.
- k6 `dropped_iterations` is measured and disclosed openly.
- Recovery trends are explained via rate windows.

RPS and p95 need not match theoretical numbers to two decimal places.

### 22.6. Conceptual Correctness Criteria

**Conceptual FAIL** if the report:

- Sums cumulative buckets to compute total requests.
- Takes `avg(p95_per_instance)` as global p95.
- Uses `count(request_counter)` as total requests.
- Calls raw Counter values or `increase[5m]` “requests/s”.
- Treats fast 503 responses as successful requests.
- Claims 20 k6 iterations/s means Prometheus writes 20 TSDB samples/s per Counter.
- Treats null/missing error ratio as 0% errors and healthy service.
- Claims p95=450ms proves every slow request took 450ms.
- Claims runtime tests PASSED when only expected numbers on paper exist.

### 22.7. Project Grading Rubric (100 Points)

| Category | Max Points | Requirements |
|---|---:|---|
| Instrumentation and label design | 20 | Counter/Histogram with proper units, bounded labels, no double counting |
| Prometheus scrape/config | 10 | `up`, raw metric availability, correct targets/timing |
| k6 test design | 15 | Three phases, right arrival model, VUs, dropped iterations |
| PromQL traffic/errors | 15 | `rate`, aggregation order, denominator, no-data guard |
| Histogram/p95/SLO | 20 | Cumulative buckets, p50/p95/p99, boundary fractions, interpretation |
| Dashboard + recording/alerts | 10 | Labels, units, `for`, loaded rules, evidence |
| Report and triage | 10 | Actual vs expected, limitations, source-of-truth |
| **Total** | **100** | |

### 22.8. Score Tiers

- **90–100:** Complete evidence across generator, application, Prometheus, and alerts, with accurate explanations of discrepancies.
- **75–89:** All three signals measured with a runbook and dashboard, missing a few integrity checks.
- **60–74:** Basic measurements work, yet fails to verify target load or histogram semantics properly.
- **Below 60:** Pipeline not reproducible or core formulas misused.

This is a learning rubric, not a production SLA.

### 22.9. If the Lab Cannot Be Executed

Learners may submit a **SIMULATED** design and theoretical calculation presenting:

- Load factors and theoretical counts.
- Syntactically and semantically valid PromQL expressions.
- Predicted distributions and error ratios.
- Verification steps to execute once a runtime environment is available.

However, never mark `promtool check config`/`docker compose up`/Grafana runtime checks as PASS without executing them.

### 22.10. When Should You Repeat a Test?

Re-run when:

- Significant `dropped_iterations` or host saturation occurred.
- Unexpected non-intentional failures were large.
- Prometheus scraping failed or restarted mid-phase.
- Recording rules were deployed after k6 had already started.
- Initial charts used wrong windows or label matchers.
- Random variance was excessive relative to sample size.

Keep conditions consistent and report all run IDs rather than cherry-picking only the cleanest run.

## 23. Twenty Exercises with Solutions

**Convention:** Exercises use the lab workload parameters: baseline 3m at 10 req/s, degraded 7m at 20 req/s with P(error)=15% and P(slow)=20%, recovery 6m at 10 req/s. Assume zero dropped iterations, one request per iteration, all requests reaching the handler, and no restarts or scrape gaps unless stated otherwise. Theoretical figures are **expected** values, not runtime measurements.

### 23.1. Exercise 1 — Total Planned Requests

Calculate expected requests for each phase and the entire 16-minute test.

**Solution:**

```text
Baseline:  3 × 60 × 10 = 1,800 requests
Degraded:  7 × 60 × 20 = 8,400 requests
Recovery:  6 × 60 × 10 = 3,600 requests
Total:                  13,800 requests
```

The 13,800 total is theoretical; if `dropped_iterations` or failed network requests occur, do not assume it as actual count.

### 23.2. Exercise 2 — Expected 503 Requests in Degraded

Degraded plans 8,400 requests with 15% intentional error probability. Calculate expected HTTP 503s.

**Solution:** `8,400 × 0.15 = 1,260` expected HTTP 503s on average. Due to RNG variance, actual counts fluctuate and need not equal 1,260 exactly.

### 23.3. Exercise 3 — Whole-Run vs Degraded Error Ratio

Only degraded produces 503s; baseline and recovery produce 0. Compute the whole-run 5xx ratio and explain why it does not equal 15%.

**Solution:** `1,260 / 13,800 ≈ 0.0913 = 9.13%`. Healthy baseline and recovery requests dilute the global ratio. A Prometheus `rate[5m]` query inside the degraded plateau still reads near 15% because it evaluates a narrower window.

### 23.4. Exercise 4 — 5xx Throughput

During the degraded plateau, achieved RPS=20/s and 15% return 503. Calculate 5xx/s and 2xx/s.

**Solution:** `20 × 0.15 = 3` errors/s and `20 × 0.85 = 17` HTTP 200/s, assuming no extra 400/500 errors and full load delivery.

### 23.5. Exercise 5 — Meaning of `count`

The app initializes four status labels on the Counter. The expression:

```promql
count(demo_http_requests_total{job="demo-api"})
```

returns 4. Does that mean the app served 4 requests?

**Solution:** **No.** `count` counts **selected time series**; each status label produces one series (200,400,500,503). Use `sum(rate(...[5m]))` for requests/s or `sum(increase(...[5m]))` for approximate request counts in the window.

### 23.6. Exercise 6 — 5m Rate at a Boundary

Degraded starts at 10:03 with 20/s and 15% errors; baseline prior had zero 503s. At 10:04, must the `rate[5m]` ratio equal 15%?

**Solution:** **No.** Window 09:59–10:04 contains mostly healthy baseline samples plus a slice of degraded, lowering the ratio below plateau. Because traffic rates differ across phases, the ratio does not scale strictly by elapsed time alone; compute numerator and denominator from actual Counter slopes.

### 23.7. Exercise 7 — Simulating a Full Steady Window

Over 5 minutes of steady degraded traffic:

```text
Total requests = 6,000
HTTP 503       =   900
Slow HTTP 200  = 1,200
Fast HTTP 200  = 3,900
```

Calculate RPS, 5xx/s, error ratio, and fast+success fraction.

**Solution:**

```text
RPS           = 6,000 / 300 = 20/s
Errors/s      =   900 / 300 = 3/s
Error ratio   =   900 / 6,000 = 15%
Fast+success  = 3,900 / 6,000 = 65%
```

Note that fast+success differs from both 85% HTTP success and 80% latency ≤300ms.

### 23.8. Exercise 8 — Cumulative Bucket Counts

Given 100 duration observations:

```text
le=0.05 → 65
le=0.10 → 80
le=0.30 → 80
le=0.50 → 100
le=+Inf → 100
```

Compute counts for bands (0.05,0.10] and (0.30,0.50].

**Solution:** `80 - 65 = 15` in (0.05,0.10], and `100 - 80 = 20` in (0.30,0.50]. **Never** add cumulative counts together into 425 requests.

### 23.9. Exercise 9 — Calculating Latency ≤300ms Fraction

In a 5m window, `bucket{le="0.3"}` increases by 4,800 observations while `_count` increases by 6,000. Compute the fraction.

**Solution:** `4,800 / 6,000 = 0.80 = 80%`. Under an SLO requiring ≥95% ≤300ms, this window **breaches the latency-only SLO**.

### 23.10. Exercise 10 — Median Does Not Reveal the Tail

Given 65% fast ~25ms, 15% 503 ~60ms, and 20% slow ~400ms, must p50 exceed 300ms because p95 exceeds 300ms?

**Solution:** **No.** At least 65% of observations remain under 50ms, placing p50 in the fast group while p95 sits in the slow tail. A low median does not rule out severe tail latency.

### 23.11. Exercise 11 — Bucket-Interpolated p95

Histogram rates on the degraded plateau yield cumulative fractions:

```text
P(duration ≤0.3s)=0.80
P(duration ≤0.5s)=1.00
```

Estimate p95 via linear interpolation inside classic bucket (0.3,0.5].

**Solution:**

\[
0.3+\frac{0.95-0.80}{1.00-0.80}(0.5-0.3)
=0.3+0.75\times0.2=0.45\text{ s}
\]

The **450ms** result is a bucket estimate, not proof that true raw p95 was exactly 450ms; slow requests may cluster near 400ms.

### 23.12. Exercise 12 — Mean Latency

Assume exact durations: 65% at 25ms, 20% at 400ms, 15% at 60ms. Compute the mean.

**Solution:** `0.65 × 25 + 0.20 × 400 + 0.15 × 60 = 105.25ms`. Baseline mean is ~25ms, rising sharply in degraded due to the 20% tail. Mean does not replace p95/p99.

### 23.13. Exercise 13 — Joint Fraction ≠ Product of Marginal Fractions

From degraded: 85% success, 80% latency≤300ms. Someone multiplies `0.85 × 0.80 = 68%` and calls it the “good SLI”. Correct?

**Solution:** No. Multiplying assumes unproven **independence**. Under our known script, theoretical fast+success is **65%**. To measure joint success+latency from real metrics, instrument a joint Counter or status-class-labeled histogram.

### 23.14. Exercise 14 — Histogram Series Cost

A classic histogram has 9 finite buckets, one `+Inf` bucket, one `_sum`, and one `_count` on one label set. How many core series is that?

**Solution:** `9 + 1 + 1 + 1 = 12`. Combined with 4 Counter status series, the two metric families create **16 core series** per route/method in the lab, excluding `_created`, process metrics, or multiple target instances.

### 23.15. Exercise 15 — Multi-Route Cardinality

Assume 500 normalized routes, 2 methods, 5 statuses, and a 12-series/route-method histogram. Calculate Counter and Histogram core series per instance.

**Solution:**

```text
Counter:   500×2×5  =  5,000
Histogram: 500×2×12 = 12,000
Total core           = 17,000
```

This upper estimate assumes every label combination appears. Adding raw user/request IDs drives unbounded explosion that cannot be fixed merely by lowering scrape frequency.

### 23.16. Exercise 16 — Scrape Interval and TSDB Samples

With 16 core series and 5s scraping, calculate core Prometheus samples/s. Compare against 30s scraping.

**Solution:** 5s → `16 / 5 = 3.2 samples/s`; 30s → `16 / 30 ≈ 0.533 samples/s`. A ~6× ratio. These **are not** application RPS (which may be 10–20 requests/s).

### 23.17. Exercise 17 — Why `sum(rate())` Beats `rate(sum())`

Two instances expose a Counter, and one restarts mid-window. What can go wrong with `rate(sum(counter)[5m:])`?

**Solution:** One instance's reset can be hidden by the other instance's Counter continuing to climb, violating the monotonic counter reset assumption on the summed series. Always compute `sum(rate(counter[5m]))` so PromQL handles resets **per series before aggregation**.

### 23.18. Exercise 18 — Zero-Traffic Behavior

With app and Prometheus healthy, k6 stops and all request Counters stay flat. What is the error ratio `0/0` in that window?

**Solution:** No meaningful observed error rate exists. In PromQL, `0/0` yields `NaN` (or empty if series are absent). Never report 0% errors as evidence of a healthy service. Use a minimum-traffic guard plus a separate expected-traffic alert when baseline traffic is expected.

### 23.19. Exercise 19 — Alert Timing

Rule group evaluates every 15s. Error ratio first crosses the threshold at 10:06:15 and stays high; `for: 2m`. Earliest firing timestamp?

**Solution:** **10:08:15**, assuming continuous matching evaluations without errors, restarts, or alert label changes. Do not start the `for` clock at 10:03 when k6 began degraded if the threshold was only crossed at 10:06:15.

### 23.20. Exercise 20 — Did k6 Meet Target Load?

k6 was configured for 20 iterations/s over 7m; summary shows `dropped_iterations=900`. The service recorded 7,500 `/work` requests in degraded with near-zero transport errors. Can you report “we sent all 8,400 requests, the server only handled 7,500, so 900 failed”?

**Solution:** **No.** `dropped_iterations` counts **iterations k6 never started** (due to missing available VUs or missed pacing), not 900 HTTP requests that reached and failed on the server. At 1 request/iteration, 8,400 planned − 900 dropped ≈ 7,500 started requests makes sense. Verify via k6 actual `http_reqs`, generator saturation, and server Counters — never label 900 dropped iterations as 503s.

### 23.21. Capstone Scenario — Apparent Measurement Contradictions

A lab run reports:

```text
Scrape interval: 5s
Prometheus rules: evaluate every 15s
Load: baseline 3m / degraded 7m / recovery 6m

During late degraded:
k6 target rate                    20 iterations/s
k6 achieved HTTP requests/s       19.8/s
k6 dropped iterations             35 (whole test)
Prometheus /work requests/s       19.6/s
Prometheus HTTP 5xx/s              2.9/s
Prometheus error ratio            14.8%
Prometheus p50 server              35ms
Prometheus p95 server             448ms
Prometheus latency <=300ms        81%
k6 HTTP p95 client               411ms

At recovery start:
Prometheus error ratio [5m]       12.2%
Prometheus p95 [5m]              442ms

At recovery settled (+5.5m):
Prometheus error ratio [5m]        0.1%
Prometheus p95 [5m]               48ms
Prometheus up{job="demo-api"}      1
```

**Questions:**

1. Did load hit an exact 20 req/s? Why or why not?
2. Does `dropped_iterations=35` mean the app returned 35 HTTP 503s?
3. Are HTTP 5xx/s ≈ 2.9 and RPS ≈ 19.6 consistent with 14.8%?
4. Why might Prometheus p95 (448ms) exceed k6 p95 (411ms)?
5. Why did error ratio and p95 not drop immediately when recovery began?
6. Can you state that 81% ≤300ms implies 81% successful+fast?
7. Do `up=1` and p95 recovery prove production SLA readiness?
8. To evaluate whether the system sustains 20 req/s with **zero intentionally injected errors**, how should the experiment change?

**Sample Answers:**

1. **Not strictly exact**; achieved 19.8/s is close to target, with 35 dropped iterations. Evaluate against load tolerance and variance rather than rounding to “20.0/s sustained every second”.
2. **No**; dropped iterations are **iterations the load generator never initiated**, not app HTTP 503s. Check `http_req_failed` and server status Counters separately.
3. `2.9 / 19.6 ≈ 0.148 = 14.8%`, consistent with an intentional 15% error probability plus sampling variance.
4. Prometheus classic histograms **interpolate within buckets**, while k6 measures raw client-side timings; they also sample at different points and windows. 448ms vs 411ms is not a contradiction.
5. `rate[5m]` still carries degraded samples right after switching to recovery; values wash out gradually, and recording/alert rules add evaluation cadence lag.
6. **No.** The histogram lacks a status label, so fast 503s count inside ≤300ms. Measuring successful+fast requires a joint Counter or appropriate SLI instrumentation.
7. **No.** A 16-minute synthetic lab does not represent production seasonality, real dependencies, autoscaling, or a 30-day SLO.
8. Run **Experiment E1 (traffic increase only)**: increase 10 → 20 req/s while keeping `P(error)=0` and `P(slow)=0` (holding other baseline workload factors fixed); track RPS/latency/errors and resource saturation; repeat with a control while holding the k6 VU budget steady.

**Passing criteria:** clearly distinguishing target vs achieved load, errors vs dropped iterations, histogram quantile estimation, rolling-window smoothing, and limits of causal attribution.

## 24. Acceptance Checklists and Official References

### 24.1. Safety and Environment Checklist

- [ ] Authorized to run load tests in **lab/staging**, not targeting production or public third-party URLs.
- [ ] Target `BASE_URL` visually verified with correct DNS/network mapping.
- [ ] Host-published ports for demo-api/Prometheus/Grafana bind to localhost.
- [ ] No lifecycle/admin APIs exposed on public networks.
- [ ] Load generator, Prometheus, and demo-api contain no real user credentials or sensitive data.
- [ ] Stop conditions defined for CPU, RAM, disk, `dropped_iterations`, and `up`.
- [ ] k6 can be stopped independently without losing Prometheus TSDB data needed for analysis.
- [ ] Compose directory/project clearly isolated; no out-of-scope volumes deleted.
- [ ] Image tags/digests and host specs recorded for reproducibility.
- [ ] Instructional template commands distinguished from commands **actually executed**.

### 24.2. Instrumentation Checklist

- [ ] `/healthz` returns HTTP 200 when the app is healthy.
- [ ] `/metrics` outputs valid Prometheus text exposition.
- [ ] `/work?scenario=ok` returns 200, `slow` returns 200, `error` returns 503.
- [ ] Counter exposes `_total` with bounded `route,method,status` labels.
- [ ] No `request_id`, raw URL path, `user_id`, or timestamp labels.
- [ ] Histogram base name ends with `_seconds` and buckets are in seconds.
- [ ] Histogram includes bounds around 300ms and expected slow durations.
- [ ] `_bucket{le="+Inf"}`, `_sum`, and `_count` are present.
- [ ] Every `/work` call increments the Counter once and observes duration once.
- [ ] `/metrics` and `/healthz` do not increment the application request Counter.
- [ ] Fast HTTP 503s still record both 5xx count and latency observation.
- [ ] No status-specific latency claims made from a status-less histogram.
- [ ] Metric contract/label migration plan documented before moving to native histograms or OpenTelemetry.

### 24.3. Prometheus Checklist

- [ ] `promtool check config` executed against the **exact config/filesystem** used by the server.
- [ ] `promtool check rules` PASSED on `prometheus/rules.yml`.
- [ ] `rule_files` mounts/paths match and rules appear in `/api/v1/rules`.
- [ ] `up{job="demo-api"}=1` before and during normal measurement.
- [ ] `scrape_samples_scraped` is populated and target `lastError` is empty.
- [ ] 5s scrape and 15s evaluation intervals documented rather than assumed universal.
- [ ] Counters and histograms have enough samples for `rate[5m]`.
- [ ] Jobs, routes, and instances in raw metrics/PromQL match source targets.
- [ ] No accidental mixing of multiple Compose projects or duplicate scrape targets when summing traffic.
- [ ] On process restart, timestamps logged and `rate` used to handle Counter resets.
- [ ] API warnings/infos checked if quantiles are empty or unexpected.
- [ ] Recording rule health and `lastEvaluation` verified after deployment.
- [ ] TSDB/head/volume metrics monitored if scaling the lab to heavier load.

### 24.4. k6 and Workload Quality Checklist

- [ ] `constant-arrival-rate` deliberately chosen over `constant-vus`.
- [ ] One iteration sends exactly one `GET /work` in the measured scenario.
- [ ] Three phases (3m baseline, 7m degraded, 6m recovery) recorded with real UTC timestamps.
- [ ] Target rates 10/20/10 req/s documented alongside actual `http_reqs`.
- [ ] P(error)=15%, P(slow)=20%, P(ok)=65% applied only during degraded.
- [ ] Intentional HTTP 503s checked against expected status 503, not labeled “Unexpected error”.
- [ ] `http_req_failed` interpreted per client HTTP/network semantics.
- [ ] No global `<1%` error threshold set that treats intentional 503s as a regression.
- [ ] `dropped_iterations` inspected and explained before claiming target load was reached.
- [ ] Sufficient VUs allocated to sustain schedule without overloading the host.
- [ ] No pointless `sleep()` added inside arrival-rate iterations.
- [ ] `gracefulStop` and boundary in-flight requests documented as limitations.
- [ ] At least one degraded **plateau** snapshot captured, not only phase start.

### 24.5. PromQL Traffic / Errors Checklist

- [ ] Raw Counter values never referred to as requests/s.
- [ ] RPS uses `sum(rate(counter[5m]))`, not `count(counter)`.
- [ ] `rate` applied **before aggregation** to handle resets properly.
- [ ] Queries filter `job="demo-api"` and appropriate route labels.
- [ ] Per-status RPS uses `sum by(status)` when needed.
- [ ] 5xx numerator selects `status=~"5.."` per definition.
- [ ] Error denominator is **total requests in the same scope/window**, not HTTP 200 only.
- [ ] Error ratio units displayed consistently (0–1 vs 0–100).
- [ ] Zero-traffic `denominator=0` never interpreted as “0% healthy errors”.
- [ ] Minimum traffic guard included in ratio/p95 lab alerts.
- [ ] 4xx and business errors classified separately if required by SLI.
- [ ] Raw Counter/status totals reconciled with k6 actual request counts.
- [ ] `rate[1m]` and `rate[5m]` not treated as measurements from the same window.

### 24.6. Histogram / Latency Checklist

- [ ] Classic histogram `_bucket` understood to be **cumulative**.
- [ ] Bucket values/rates never summed to compute total requests.
- [ ] Disjoint bands computed via **subtraction of adjacent cumulative buckets**.
- [ ] Bucket `le="0.3"` genuinely exists to measure the ≤300ms SLO.
- [ ] Histogram `_count` rate matches application RPS for the same scope.
- [ ] Mean latency computed via `rate(_sum)/rate(_count)`.
- [ ] p50/p95/p99 computed via `histogram_quantile` over `sum by(...,le)(rate(_bucket))`.
- [ ] `le` preserved when aggregating classic buckets.
- [ ] Per-instance p95 never averaged to report global p95.
- [ ] Classic histogram p95 never treated as an exact raw percentile.
- [ ] Explained why interpolation can yield p95 ≈ 450ms when slow requests take ~400ms.
- [ ] Seconds and milliseconds applied consistently across queries and units.
- [ ] Low-sample p95 values always interpreted alongside request volume.
- [ ] Latency ≤300ms not confused with fast **and** HTTP success.
- [ ] Joint SLI uses a dedicated Counter or instrumentation capturing status and latency together.
- [ ] Grafana heatmap configured properly for cumulative buckets / band conversions.

### 24.7. Rules / Alerts / Dashboard Checklist

- [ ] Recorded series `demo:request_rate5m:rps`, `demo:error_ratio5m:ratio`, and `demo:duration_p95_5m:seconds` contain data.
- [ ] Recording groups evaluate cleanly with expected labels.
- [ ] Ratio >10% and p95 >300ms alerts enforce minimum RPS >5/s guard.
- [ ] `for: 2m` measured from **first matching evaluation**, not k6 phase start.
- [ ] Pending/firing alert states verified via `/api/v1/alerts` or `ALERTS` when run live.
- [ ] Recovery explained via `[5m]` window washout and rule evaluation cadence.
- [ ] Never claim notifications were delivered when Alertmanager is absent from the sample Compose setup.
- [ ] Dashboard includes RPS, 5xx ratio, p50/p95/p99, bucket fraction, and target health.
- [ ] Dashboard includes phase annotations in UTC.
- [ ] Legends reflect exact query labels (job/route/status/instance).
- [ ] Containerized Grafana data source points to `http://prometheus:9090`.
- [ ] Dashboard refresh interval avoids competing with the load test.

### 24.8. Reporting and Academic Acceptance Checklist

- [ ] Full sample files/code and environment versions included.
- [ ] Three-phase expected/actual table completed with UTC timestamps.
- [ ] `k6 dropped_iterations` and target health recorded.
- [ ] Real runtime measurements present, or explicitly labeled `SIMULATED/NOT_RUN`.
- [ ] Theoretical 13,800 request count never presented as measured if not run.
- [ ] Expected ~1,260 degraded 503s and ~9.13% whole-run ratio explained by phase durations.
- [ ] Explained why degraded 15% error ratio differs from whole-test 9.13%.
- [ ] Analyzed bucket interpolation and latency-only vs joint-success SLOs.
- [ ] At least one anomaly/limitation categorized via the runbook.
- [ ] Data-backed conclusions avoiding claims of production capacity from a 16-minute synthetic test.
- [ ] Proposed a **single-variable** follow-up experiment to isolate causality.
- [ ] No logs/secrets/PII published and no lab ports opened to the internet.

### 24.9. Quick PromQL Summary Used in the Lab

| Goal | Shortened PromQL | Unit |
|---|---|---|
| Traffic | `sum(rate(demo_http_requests_total[5m]))` | requests/s |
| 5xx/s | `sum(rate(demo_http_requests_total{status=~"5.."}[5m]))` | errors/s |
| Error fraction | `sum(rate(5xx_counter[5m]))/sum(rate(total_counter[5m]))` | 0–1 |
| Mean latency | `sum(rate(_sum[5m]))/sum(rate(_count[5m]))` | seconds |
| p95 | `histogram_quantile(0.95,sum by(le)(rate(_bucket[5m])))` | seconds |
| ≤300ms fraction | `sum(rate(_bucket{le="0.3"}[5m]))/sum(rate(_count[5m]))` | 0–1 |
| >300ms/s | `sum(rate(_count[5m]))-sum(rate(_bucket{le="0.3"}[5m]))` | requests/s |
| Scrape health | `up{job="demo-api"}` | 0/1 |
| Alert state | `ALERTS{alertstate="firing"}` | presence |

In this table, `5xx_counter`, `total_counter`, `_bucket`/`_sum`/`_count` are **shorthand placeholders**, not real metric names. Use the complete expressions from Sections 11–16 when querying Prometheus.

### 24.10. Seven Key Principles to Remember

**1. RPS is the rate of Counter growth, not series count.** Only `rate(demo_http_requests_total[5m])` measures requests/s.

**2. 5xx ratios require matching scope and denominator.** Report 503/total only with compatible metrics and server-error definitions; never treat empty/NaN as healthy.

**3. Classic histogram buckets are cumulative.** Subtract adjacent buckets for bands and preserve `le` for p95; never sum all buckets or average per-replica p95s.

**4. Latency SLOs and error SLOs are separate marginal metrics.** Measuring successful+fast requires instrumenting a joint event rather than multiplying marginals without proof of independence.

**5. A k6 schedule does not guarantee the service received that load.** Inspect `dropped_iterations`, actual HTTP requests, client timeouts, and server Counters.

**6. Time windows shape what the metric means.** `rate[5m]` makes transitions appear gradually on charts rather than Prometheus universally taking 5 minutes to notice outages.

**7. No runtime data means no runtime PASS.** The lesson provides reproducible code, config, and expected baselines; real quality conclusions require actual measurements, versions, timestamps, and documented limitations.

### 24.11. Official Prometheus Documentation

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): cumulative buckets, quantiles, histogram aggregation, averages, and bucket-based SLOs; verify classic/native semantics across versions.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, Summary, and classic vs native Histograms.
- [Prometheus — Naming metrics and labels](https://prometheus.io/docs/practices/naming/): units, metric labels, high-cardinality pitfalls, and naming conventions.
- [Prometheus — PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `histogram_quantile`, `histogram_count`, `histogram_sum`, `histogram_fraction`.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): arithmetic, comparison, set operators, label/vector matching, and `and on`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): selectors, instant/range vectors, lookback, and staleness.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global.scrape_interval`, `scrape_configs`, `rule_files`, labels, and evaluation interval.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): group evaluation, output semantics, and rule dependencies.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, labels, annotations, and `ALERTS` pending/firing.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, `targets`, `rules`, and `alerts`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check config`, `check rules`, and `test rules`.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB blocks, WAL, Head/chunks, scrape samples, and capacity planning.
- [Prometheus Python client](https://github.com/prometheus/client_python): `Counter`, `Histogram`, `generate_latest`, exposition format, and client versions.

### 24.12. Official Grafana k6 Documentation

- [Grafana k6 — Constant arrival rate](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/): open-model executor, `rate`/`timeUnit`, `preAllocatedVUs`, and avoiding unnecessary sleeps.
- [Grafana k6 — Arrival-rate VU allocation](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/arrival-rate-vu-allocation/): sizing VUs, dynamic VUs, and bottlenecks.
- [Grafana k6 — Dropped iterations](https://grafana.com/docs/k6/latest/using-k6/scenarios/concepts/dropped-iterations/): distinguishing target vs achieved load.
- [Grafana k6 — Scenarios](https://grafana.com/docs/k6/latest/using-k6/scenarios/): multi-phase workloads, executors, `startTime`, and scenario options.
- [Grafana k6 — HTTP metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/): `http_reqs`, `http_req_failed`, `http_req_duration`, and tags.
- [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/): test failure criteria and custom metric thresholds.
- [Grafana — Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/): data source URL, query editor, and dashboard panels.
- [Docker Compose — How-to](https://docs.docker.com/compose/): services, networking, named volumes, profiles, commands, and port publishing.

### 24.13. Limitations and Next Steps

This exercise uses **classic histograms** and a Python HTTP server for educational clarity. Results do not replace load testing a production service with databases, queues, TLS, caching, autoscaling, and real traffic mixes. When deploying across Kubernetes, OpenTelemetry, or remote storage, verify telemetry end-to-end along with labels, windows, and query semantics on the actual backend. This content is STEP 4 material; runtime testing, expert content review, and curriculum integration are separate phases.

**Conclusion:** A meaningful load test goes beyond “send 20 requests/s” or “what is p95?”. It must prove **how many requests actually reached the service, how many failed per definition, how the latency distribution shifted, and whether metrics were scraped and aggregated accurately**, while explaining the effects of histogram buckets, PromQL windows, generator drops, and cardinality. Only then do the three signals — **traffic, errors, and latency** — become trustworthy evidence for dashboards, alerting, and operational planning.
