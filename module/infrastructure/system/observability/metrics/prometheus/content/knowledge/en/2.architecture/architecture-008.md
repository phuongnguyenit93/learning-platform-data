# Tracing a Measurement from Emission to Chart Display

## 1. Where Does a Measurement Travel?

Suppose the **checkout** service just completed an HTTP request. An operator wants to understand why, a few seconds later, the requests/second graph in Grafana changes. Answering that requires tracing the entire data pipeline: business event → instrumentation → metrics endpoint → service discovery → scrape → TSDB → PromQL query → Grafana panel.

In the standard Prometheus architecture, an application **does not send each individual request to Grafana**. The application updates a counter or collector. Prometheus actively **scrapes** the collector's state periodically and writes time-series samples into its TSDB. Grafana asks Prometheus to compute and return the data series used to render the chart.

This lesson belongs to the **Architecture** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. Its goal is to trace a measurement from emission to display while connecting each stage with label design, discovery/relabeling, PromQL, recording/alerting rules, TSDB storage, cardinality, and performance troubleshooting.

After this lesson, you will be able to:

- Accurately trace the path of an event from application to chart.
- Distinguish an **event**, a **metric value**, a **scraped sample**, and a **graph query evaluation point**.
- Identify where Prometheus attaches labels and timestamps, and how target relabeling differs from metric relabeling.
- Explain how TSDB, PromQL, the HTTP API, and Grafana participate in the journey.
- Set up a lab and verify each stage from the `/metrics` endpoint to the panel.
- Pinpoint where a fault occurred when a dashboard is blank, returns wrong values, or queries slowly.

## 2. Overall Architecture Diagram

~~~mermaid
flowchart LR
    E["Event: checkout completes"] --> I["Instrumentation: increment Counter / record Histogram"]
    I --> X["Application /metrics"]
    SD["Service discovery"] --> TR["Target relabeling"]
    TR --> T["Scrape targets list"]
    T --> P["Prometheus scraper"]
    P -->|"HTTP GET /metrics"| X
    X -->|"Exposition response"| P
    P --> MR["Attach target labels, metric relabeling"]
    MR --> TS[("TSDB: head + WAL + blocks")]
    TS --> Q["PromQL engine / HTTP API"]
    G["Grafana panel"] -->|"Query / query_range"| Q
    Q -->|"Time-series query results"| G
    TS --> R["Recording and alerting rules"]
    R -->|"Recording samples"| TS
    R -->|"Alerts"| AM["Alertmanager"]
    AM --> N["Email / chat / on-call"]
~~~

**Read the directions accurately:** Prometheus initiates connections to `/metrics`, and the application responds with metrics. Grafana initiates queries to Prometheus and receives computed results. Alertmanager **does not sit on the direct path to charts**; it receives alerts when Prometheus alerting rules meet their conditions.

| Stage | Component | Responsibility |
| --- | --- | --- |
| 1 | Application / client library | Turns events into updates to Counters, Gauges, Histograms... |
| 2 | Endpoint or exporter | Exposes metrics in Prometheus format to be scraped |
| 3 | Discovery and target relabeling | Resolves exact targets, addresses, and labels before scraping |
| 4 | Prometheus scraper | Fetches metrics snapshot, attaches timestamp and labels |
| 5 | Metric relabeling and TSDB | Filters/edits samples and stores time-series history |
| 6 | PromQL and HTTP API | Reads historical data, calculates rates/quantiles/aggregations |
| 7 | Grafana | Queries and renders results as a time-axis chart |

**One request ≠ one Prometheus sample.** If a metric is a total requests Counter, each request only increments the Counter inside the application. A single scrape retrieves the **current cumulative value**, which may already reflect hundreds of requests since the previous scrape.

## 3. Stage 1 — From Business Event to Instrumentation

### 3.1. Representing Traffic and Latency with Metrics

To measure a checkout API, the application can expose:

- Counter `checkout_requests_total`: number of completed requests, classified by `code`.
- Histogram `checkout_duration_seconds`: distribution of request processing duration, in seconds.
- Gauge `checkout_requests_in_flight` if tracking currently active requests (unlike a Counter).

Python instrumentation example:

~~~python
from prometheus_client import Counter, Histogram

REQUESTS = Counter(
    "checkout_requests",
    "Total completed checkout requests.",
    ["route", "code"],
)

DURATION = Histogram(
    "checkout_duration_seconds",
    "Duration of completed checkout requests in seconds.",
    ["route"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, float("inf")),
)

def record_checkout(status_code: int, seconds: float) -> None:
    REQUESTS.labels(route="/checkout", code=str(status_code)).inc()
    DURATION.labels(route="/checkout").observe(seconds)
~~~

When creating `Counter("checkout_requests", ...)`, the Python client library exposes `checkout_requests_total`. A classic Histogram emits multiple `_bucket`, `_sum`, and `_count` series.

**Update timing matters:** if business logic intends to count **completed** requests, increment the Counter only after a final outcome is known. Counting at request start can be valid, but means requests **started**. Never reuse the same metric name for two different semantics.

### 3.2. One Event Does Not Necessarily Have Its Own Metric Timestamp

Suppose prior to a new request, Counter `checkout_requests_total{route="/checkout",code="200"}` equals 101. When the request succeeds at 10:00:07 UTC, the counter increments to 102. Prometheus only scrapes at 10:00:00 and 10:00:15.

~~~text
UTC:
10:00:00          10:00:07                    10:00:15
    |                 |                           |
 Prometheus       Request 200                 Prometheus
 scrape           Counter: 101 → 102          scrape
 value=101                                    value=106
    |                                             |
    +--- other requests happen between marks -----+
~~~

Prometheus sees **101 and 106**, not necessarily a sample of 102 at 10:00:07. When a panel renders `rate(checkout_requests_total[5m])`, each plotted point estimates a rate over multiple samples. If you need to trace one individual request, use logs/traces with a correlation ID; do not make `request_id` a Prometheus label, as it creates far too many series.

## 4. Stage 2 — The `/metrics` Endpoint Exposes a State Snapshot

Instrumented applications serve metrics directly via an HTTP endpoint. When a source lacks a Prometheus endpoint (such as an OS, database, or network device), an **exporter** reads the underlying source and exposes scrapeable data.

The text exposition response can look like:

~~~text
# HELP checkout_requests_total Total completed checkout requests.
# TYPE checkout_requests_total counter
checkout_requests_total{route="/checkout",code="200"} 106.0
checkout_requests_total{route="/checkout",code="500"} 3.0

# HELP checkout_duration_seconds Checkout request duration in seconds.
# TYPE checkout_duration_seconds histogram
checkout_duration_seconds_bucket{route="/checkout",le="0.05"} 42
checkout_duration_seconds_bucket{route="/checkout",le="0.1"} 79
checkout_duration_seconds_bucket{route="/checkout",le="0.25"} 105
checkout_duration_seconds_bucket{route="/checkout",le="0.5"} 108
checkout_duration_seconds_bucket{route="/checkout",le="1.0"} 109
checkout_duration_seconds_bucket{route="/checkout",le="+Inf"} 109
checkout_duration_seconds_sum{route="/checkout"} 12.9
checkout_duration_seconds_count{route="/checkout"} 109
~~~

Numbers are illustrative; 106 HTTP 200 requests and 3 HTTP 500 requests yield 109 latency observations total. In a classic histogram, buckets **accumulate across thresholds** `le`; never sum buckets together to count total requests.

`HELP` and `TYPE` lines carry metadata; the data itself is **metric name + labels + value**. Standard endpoints **do not emit explicit timestamps**: Prometheus attaches the scrape timestamp. Some sources emit explicit timestamps, requiring inspection of format and settings like `honor_timestamps`.

The `/metrics` endpoint is not a 24-hour history: it typically displays the **current** values of collectors. To inspect last week's values, query data stored in Prometheus.

## 5. Stage 3 — Service Discovery and Relabeling Pick Where to Scrape

Prometheus needs endpoint addresses. In static setups, `static_configs` works. In dynamic setups, Kubernetes/cloud/file-based discovery lets Prometheus keep pace as targets are added or removed.

Example `prometheus.yml` for a lab:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "checkout"
    metrics_path: /metrics
    scrape_timeout: 10s
    static_configs:
      - targets: ["sample-app:8000"]
        labels:
          service: "checkout"
          environment: "lab"
~~~

Prometheus periodically sends HTTP GET requests to `http://sample-app:8000/metrics`. The target hostname must resolve **from the environment running Prometheus**. In Docker Compose, service hostnames resolve over the internal network.

### 5.1. Target Relabeling vs. Metric Relabeling

**Target relabeling** runs **before the HTTP scrape**. It can keep/drop targets, rewrite addresses, or assign labels from discovery metadata. Temporary labels such as `__address__` or `__meta_kubernetes_*` commonly appear here when using Kubernetes service discovery.

**Metric relabeling** runs **after data is downloaded/parsed, before storage**. It drops unnecessary samples or normalizes labels, yet **does not save HTTP scrape cost** because the endpoint was already fetched.

Example dropping a metric family in a job (standalone config snippet; merge into the relevant job when applying):

~~~yaml
scrape_configs:
  - job_name: checkout
    static_configs:
      - targets: ["sample-app:8000"]
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: "demo_debug_.*"
        action: drop
~~~

| Characteristic | Target Relabeling | Metric Relabeling |
| --- | --- | --- |
| When does it run? | Before scraping | After scraping, before writing to TSDB |
| What does it decide? | Address, labels, keep/drop target | Metric labels, keep/drop sample |
| How does it reduce load? | Can skip scraping dropped targets | Reduces stored series, though endpoint is still fetched |
| Example | Scrape only Pods with matching annotation | Drop `demo_debug_*` metrics |

### 5.2. Series Labels Come from Two Sources

The application exposes:

~~~text
checkout_requests_total{route="/checkout",code="200"} 106
~~~

When storing, Prometheus can attach target labels:

~~~text
checkout_requests_total{
  route="/checkout",
  code="200",
  job="checkout",
  instance="sample-app:8000",
  service="checkout",
  environment="lab"
}
~~~

`route` and `code` are set by the application; `job` and `instance` are created by scrape config; `service` and `environment` in the example come from `static_configs`. **Metric name + full label set** identifies a time series. If a new Pod gets a different `instance` label, data appears as a **new series**. When an application label collides with a target label, inspect policies such as `honor_labels`.

## 6. Stage 4 — Scrape, Timestamp, Sample, and Staleness

Each cycle, the scraper sends an HTTP request, receives exposition text, validates data, attaches labels and timestamp, and sends valid samples into TSDB. A typical float sample can be described as:

~~~text
Series: checkout_requests_total{job="checkout",instance="sample-app:8000",
                                service="checkout",route="/checkout",code="200"}
Sample: (2026-12-06T10:00:15Z, 106.0)
~~~

**The sample timestamp** is typically the scrape time when the exporter supplies no timestamp; that is **not necessarily the exact instant the business request happened**. Internally TSDB uses Unix milliseconds, whereas the Prometheus HTTP query API expresses Unix timestamps in seconds. Never confuse the two units.

### 6.1. What Does `up` Answer?

Prometheus generates `up{job="checkout",instance="sample-app:8000"}`:

- `up = 1`: the target scrape succeeded.
- `up = 0`: the monitored target scrape failed due to timeout, network, DNS, auth, TLS, HTTP error...

`up = 1` **does not guarantee** the application has zero business errors (HTTP 500s can still happen). Nor does `up = 0` cause Prometheus to synthesize `0` samples for every application Counter.

If a target **disappears from service discovery**, its `up` series can stop appearing instead of staying at 0. To detect "a service has zero targets left", you must know expected target presence and can use presence checks such as `absent()`, `absent_over_time()` paired with appropriate discovery info.

### 6.2. Spacing Between Samples Is Not Always Equal to Interval

`scrape_interval: 15s` is the desired scrape cadence; jitter, scrape errors, latency, or timeouts still occur. Prometheus uses **staleness** and a configurable **default lookback of roughly 5 minutes** for instant-vector selectors so stale values are not carried forward indefinitely. Staleness markers can cause a series to disappear from instant queries even while historical samples stay in TSDB.

| Situation | Interpretation |
| --- | --- |
| Counter `106 → 106` between scrapes | New samples arrived, value did not increase |
| No new Counter sample | Scraper failed, metric vanished, or sample was dropped; **do not** infer value = 0 |
| `up = 0` | Scrape failed; inspect target |
| Target removed by discovery | Series can become stale and disappear from instant queries |
| Grafana `No data` | Check data source, query, time range, and data origin |

Do not blindly backfill every gap with `0`, as that can make collection failures look like zero traffic.

## 7. Stage 5 — TSDB Stores Samples as Time Series

A time series consists of one metric name and a fixed label set, accompanied by samples over time:

| UTC | Value of `checkout_requests_total{...code="200"}` |
| --- | ---: |
| 10:00:00 | 101 |
| 10:00:15 | 106 |
| 10:00:30 | 111 |
| 10:00:45 | 118 |

Prometheus local TSDB holds active writes in the **head**, uses a **WAL** (write-ahead log) for crash recovery, and manages on-disk **data blocks** via compaction and retention. This layout serves queries across both recent and retained historical data.

~~~mermaid
flowchart LR
    A["Valid samples"] --> H["Head / in-memory series"]
    A --> W["WAL for recovery"]
    H --> B["TSDB blocks"]
    B --> C["Compaction / retention"]
    H --> Q["PromQL reads recent data"]
    B --> Q
~~~

This diagram simplifies internal storage mechanics. **Grafana does not determine metric retention**. If local Prometheus retains data only for a fixed period, dashboards cannot query data already pruned by retention. For longer retention or cross-cluster visibility, add remote write/long-term storage; that is an optional extension, not required for a single Prometheus instance.

### 7.1. Cardinality Drives Cost Beyond the Application

Suppose a Counter carries labels:

- 20 `instance` values.
- 50 normalized `route` values.
- 5 `code` groups.

Maximum combinations equal **20 × 50 × 5 = 5,000 series** for one metric name if all combinations occur. Scraping every 15 seconds equals roughly **20,000 samples/minute** for that series set if continuously exposed, excluding other metrics, metadata, churn, and overhead.

Adding `user_id`, `request_id`, or paths with dynamic IDs into labels can spike series counts dramatically. Per-request identities belong in logs/traces; Prometheus fits aggregating across controlled, bounded labels like `service`, `environment`, normalized `route`, and `code`.

## 8. Stage 6 — PromQL Computes Rates from Samples

A requests/second panel requires a rate derived from a Counter rather than raw cumulative totals:

~~~promql
sum by (service) (
  rate(checkout_requests_total{route="/checkout"}[5m])
)
~~~

Layer-by-layer breakdown:

1. Selector `checkout_requests_total{route="/checkout"}[5m]` reads float samples inside the **5-minute window** for each matching series.
2. `rate(...[5m])` handles detected Counter resets, computes average per-second growth, and extrapolates at window boundaries.
3. `sum by (service)(...)` sums rates per service across instances and status codes.
4. The output is an **instant vector** of float values in `requests/second`.

**Always apply `rate()` per series before `sum()`:** instances can restart at different times; summing raw Counters first destroys per-series reset handling.

A chart point might display **1.4 req/s**, even though the application never directly emitted `1.4` on `/metrics`. That number is **computed** from multiple Counter samples. `rate()` can return no result when fewer than two samples exist inside the window, so pick a range suited to `scrape_interval`.

### 8.1. When the Measurement Is a Histogram

A classic histogram exposes Counter series `_bucket{le="..."}`, `_count`, and `_sum`. For p95 request latency:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(checkout_duration_seconds_bucket[5m])
  )
)
~~~

`rate()` computes growth per bucket; `sum by (le, service)` aggregates across instances while preserving bucket bounds; `histogram_quantile()` estimates the 95th percentile. The output is a duration, typically in **seconds**. Never sum buckets without grouping by `le` because buckets are cumulative up to their threshold.

If the application actually emits **native histograms**, sample values are histogram structures rather than float bucket series. When supported, the query takes the form `histogram_quantile(0.95, sum by (service)(rate(checkout_duration_seconds[5m])))`. Always match the formula to the ingested metric type.

### 8.2. Instant Queries, Range Queries, and Chart Points

Calling the local Prometheus instant query API:

~~~bash
curl --get 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=sum by (service) (rate(checkout_requests_total[5m]))'
~~~

Illustrative response:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"service": "checkout"},
        "value": [1700000000, "1.4"]
      }
    ]
  }
}
~~~

For float samples, `value` holds `[Unix timestamp in seconds, numeric value as string]`. This timestamp and value are **illustrative only**, not live measurements.

For graphs, Grafana typically sends a **range query** to `/api/v1/query_range`. Prometheus evaluates the same PromQL expression across multiple `step` timestamps and returns a `matrix`. Returned points **do not coincide one-to-one with raw scrape samples**, especially when queries use `rate()` or `histogram_quantile()`.

| Evaluation Time | PromQL Expression | Simulated Value |
| --- | --- | ---: |
| 10:05:00 | `sum(rate(checkout_requests_total[5m]))` | 1.2 req/s |
| 10:05:30 | Same expression at next step | 1.4 req/s |
| 10:06:00 | Same expression at next step | 1.1 req/s |

### 8.3. Recording and Alerting Rules Are Data Consumer Branches

A recording rule can precompute the rate:

~~~yaml
groups:
  - name: checkout-metrics
    interval: 30s
    rules:
      - record: "service:checkout_requests:rate5m"
        expr: |
          sum by (service) (
            rate(checkout_requests_total[5m])
          )
~~~

Prometheus stores the rule result as a **new series**. Grafana can query `service:checkout_requests:rate5m` directly when multiple panels share the same computation. Recording rules add evaluation and storage overhead, so reserve them for reusable expensive queries.

Alerting rules also use PromQL, firing alerts when conditions stay true long enough. Prometheus sends alerts to **Alertmanager**, which groups, routes, silences, and delivers notifications. Alertmanager **does not access raw samples to evaluate PromQL** and does not participate directly in rendering charts.

## 9. Stage 7 — Grafana Plots Lines from PromQL Results

When a user opens a dashboard, Grafana queries the Prometheus data source:

1. User selects a **time range**, e.g., "Last 1 hour", and refresh cadence.
2. The panel defines `sum by (service)(rate(checkout_requests_total[5m]))`.
3. Grafana sends an HTTP API query with appropriate `start`, `end`, and `step` for the chart.
4. Prometheus reads TSDB and evaluates PromQL at each step.
5. Grafana receives timestamps + values, plots the time-series line, applies unit `req/s`, and formats legends by `service`.

~~~mermaid
sequenceDiagram
    participant G as Grafana
    participant P as Prometheus HTTP API
    participant T as TSDB
    G->>P: query_range(PromQL, start, end, step)
    loop Each evaluation step
      P->>T: Fetch samples inside PromQL window
      T-->>P: Matching samples
      Note over P: Compute rate and sum
    end
    P-->>G: Matrix: timestamps and values
    Note over G: Render chart with unit req/s
~~~

If Grafana runs **inside a Docker Compose container on the same network** as Prometheus, the data source URL is typically `http://prometheus:9090`. Using `http://localhost:9090` **inside the Grafana container** points to **the Grafana container itself**, even though that URL works in your host browser.

### 9.1. What Shapes the Plotted Line?

| Factor | Why Does It Matter? |
| --- | --- |
| `scrape_interval` | Governs input sampling cadence, though exact uniform spacing is not guaranteed |
| PromQL `[5m]` | Sets historical window evaluated for each output value |
| `step` / panel resolution | Sets timestamps of returned computed points |
| Grouping labels | `sum by (service)` produces lines per service rather than per instance/code |
| Refresh | Controls when Grafana fetches updated results |
| Retention | Determines whether older data still exists to query |

Elapsed time from a real event to seeing an updated chart line depends on scraping, query execution, step, and refresh; **there is no single fixed latency** across all architectures.

## 10. End-to-End Lab: Python → Prometheus → Grafana

This lab uses Docker Compose to reproduce the whole pipeline. You need Docker, Docker Compose, and network access to pull images/dependencies. Create **three files only in a dedicated lab folder** as shown below; do not create other files inside the learning module.

### 10.1. File `app.py`

~~~python
import random
import time
from prometheus_client import Counter, Histogram, start_http_server

REQUESTS = Counter(
    "checkout_requests",
    "Completed checkout requests.",
    ["route", "code"],
)
DURATION = Histogram(
    "checkout_duration_seconds",
    "Checkout request processing duration in seconds.",
    ["route"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1.0, float("inf")),
)

REQUESTS.labels(route="/checkout", code="200")
REQUESTS.labels(route="/checkout", code="500")
DURATION.labels(route="/checkout")

start_http_server(8000, addr="0.0.0.0")

while True:
    start = time.monotonic()
    time.sleep(random.uniform(0.02, 0.3))
    seconds = time.monotonic() - start
    code = "500" if random.random() < 0.08 else "200"
    DURATION.labels(route="/checkout").observe(seconds)
    REQUESTS.labels(route="/checkout", code=code).inc()
    time.sleep(0.4)
~~~

The app simulates requests with an 8% chance of generating status 500. These numbers are strictly for the lab, not production SLIs.

### 10.2. File `prometheus.yml`

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 30s

scrape_configs:
  - job_name: "prometheus"
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: "checkout"
    static_configs:
      - targets: ["sample-app:8000"]
        labels:
          service: "checkout"
          environment: "lab"
~~~

### 10.3. File `compose.yaml`

~~~yaml
services:
  sample-app:
    image: python:3.12-slim
    working_dir: /app
    command:
      - sh
      - -c
      - pip install --no-cache-dir prometheus-client && python app.py
    volumes:
      - ./app.py:/app/app.py:ro
    ports:
      - "127.0.0.1:8000:8000"

  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    ports:
      - "127.0.0.1:9090:9090"

  grafana:
    image: grafana/grafana:latest
    environment:
      GF_SECURITY_ADMIN_PASSWORD: "change-this-local-lab-password"
    volumes:
      - grafana-data:/var/lib/grafana
    ports:
      - "127.0.0.1:3000:3000"

volumes:
  prometheus-data:
  grafana-data:
~~~

Ports bind to `127.0.0.1` for a local workstation lab. **Change the password immediately** if adapting this setup; never ship example passwords to production. In real deployments, pin tested image/dependency versions, manage secrets, protect endpoints, and configure resource limits. Running `pip install` on container startup is only to simplify the lab; production should build images with pinned dependencies.

Start from the directory containing the three files:

~~~bash
docker compose up -d
docker compose ps
~~~

### 10.4. Verifying Stage by Stage

| Checkpoint | Action | Expected Result |
| --- | --- | --- |
| App instrumentation | Open `http://localhost:8000/metrics` | Shows `checkout_requests_total` and `checkout_duration_seconds_bucket` series |
| Scrape targets | Open `http://localhost:9090/targets` | Jobs `prometheus` and `checkout` turn `UP` once services are ready |
| Attached labels | Query `checkout_requests_total` | Displays `job`, `instance`, `service`, `environment`, `route`, `code` |
| Timestamp | Query `timestamp(checkout_requests_total)` | Unix timestamp of the selected sample, in seconds |
| Counter | Query `checkout_requests_total` | Values climb with simulated traffic |
| Rate | Query `sum by (service)(rate(checkout_requests_total[5m]))` | Requests/second once enough samples exist |
| Histogram | Query `histogram_quantile(0.95, sum by (le,service)(rate(checkout_duration_seconds_bucket[5m])))` | p95 latency value in seconds |
| Grafana data source | Open `http://localhost:3000`; log in as admin and add Prometheus URL `http://prometheus:9090` | Connection test succeeds |
| Grafana panel | Create a Time series panel using the rate query | Displays a req/s line by service, updating on refresh |

If `rate()` initially returns no data right after startup, wait until at least two samples exist in the window, verify `/targets`, metric/label names, and dashboard time range. Check the raw Counter first to distinguish scrape failure from calculation issues.

Tear down the lab:

~~~bash
docker compose down
~~~

The command above preserves named volumes by default, keeping TSDB and Grafana data available if you practice again.

## 11. When a Chart Is Blank or Wrong: Trace Backwards Along the Pipeline

Investigate layer by layer, from **display** back to **origin**, until finding the first broken stage:

| Symptom | Where to Check First | Root Cause to Look For |
| --- | --- | --- |
| Grafana cannot connect to Prometheus | Grafana data source URL, DNS, and container network | Wrong `localhost`, port, auth, or service not running |
| Data source connects yet panel shows `No data` | Run the exact PromQL in Prometheus UI | Wrong metric name/labels, time range, step, missing samples |
| Prometheus does not see metric | `/targets`, then check `/metrics` directly | Job has no target, wrong endpoint, metric not instrumented |
| `up = 0` | Target details page, network, timeout, TLS, auth | Endpoint unreachable or returning errors |
| `up = 1` yet one metric vanishes | Exposition at `/metrics`, metric relabeling | Labelset not emitted yet, exporter not emitting, sample dropped |
| Rate is spiky or empty | Raw Counter, `scrape_interval`, `rate()` range | Too few samples, flaky scrapes, Counter reset |
| Counter drops suddenly | Restarts, raw series per instance | Use `rate()`/`resets()`, check if labels changed |
| Line count explodes | Labels and `group by` | Dynamic labels like request ID, unnormalized routes |
| High Prometheus CPU/RAM | Series count, ingest rate, expensive queries | Inspect `prometheus_tsdb_head_series`, cardinality, rules |
| Historical data missing | Retention, disk, volume/backend | Data pruned by retention or volume replaced |

**Three distinct fault categories:**

1. **Not emitted:** instrumentation/exporter never generated the metric.
2. **Not collected/stored:** discovery, relabeling, scrape, or TSDB issue.
3. **Not queried/rendered properly:** PromQL, labels, API, Grafana, time range, or step issue.

Never replace all `No data` with 0, as that masks monitoring failures. Never add `request_id` as a label to locate "that exact request"; use logging/tracing for per-request investigation.

## 12. Self-Check Questions

1. A checkout request completes at 10:00:07, while Prometheus scrapes at 10:00:00 and 10:00:15. Why isn't there necessarily a sample at 10:00:07?
2. Distinguish the value `106` in `/metrics` from `1.4 req/s` returned by `rate()`. Do they share the same source, and how do their units differ?
3. Where can the `job`, `instance`, and `service` labels be attached to a metric? When a new Pod gets a different `instance`, what happens to the series?
4. How do target relabeling and metric relabeling run relative to the HTTP scrape? Which one can prevent scraping a dropped target?
5. Does `up=1` guarantee checkout is not returning HTTP 500s? Explain.
6. Why must `rate()` run on each Counter series before `sum()`, especially across restarts?
7. An HTTP range query can return a matrix even though `sum(rate(...))` is an instant vector expression. Why?
8. Grafana at `http://localhost:3000` loads fine, yet configuring data source `http://localhost:9090` inside the container fails. Identify the cause.
9. Why must a classic histogram p95 query preserve the `le` label inside `sum`?
10. If you add a `request_id` label, how do cardinality and TSDB cost change?
11. Last week's metrics are no longer visible; which component governs retention?
12. If Prometheus holds valid metrics yet Grafana shows `No data`, name at least three possible causes in PromQL or Grafana.

**Key takeaway:** a business event updates a collector in the application; Prometheus scrapes snapshots into timestamped/labeled samples written to TSDB; PromQL turns multiple samples into statistical values; Grafana queries the HTTP API and plots the results. Understanding each stage and its limits is the foundation for operating Prometheus, designing alerts, and troubleshooting with evidence.
