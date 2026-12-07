# Linking Exemplars to Traces When the Toolchain Supports It

## Lesson Objectives

In the **Distribution Queries** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, operators want not only to know "what is p95/p99 latency?" but also to **jump from a representative event on a metrics chart to its corresponding trace** to inspect spans, database query times, inter-service HTTP calls, and why a request was slow.

An **exemplar** is metadata attached to a specific metric observation/value, typically holding `trace_id` and sometimes `span_id`. When both the metrics pipeline and the tracing pipeline support it, Grafana can render exemplars as markers on graphs and open traces in Tempo, Jaeger, or a compatible backend. Still, simply running Prometheus and Grafana **does not automatically mean** exemplars exist or traces are clickable.

By the end of this lesson, you will be able to:

1. Distinguish **metric samples**, **time series labels**, **exemplar labels**, **trace ID**, **span ID**, **span**, and **trace**.
2. Explain the relationship between a histogram distribution/quantile and an exemplar as a single observation, never confusing an exemplar with a percentile.
3. Verify support requirements across instrumentation, OpenMetrics exposition, scraping, exemplar storage, trace export, backend, and Grafana.
4. Read an exposition line containing an exemplar, configure Prometheus scraping/storage, and query `/api/v1/query_exemplars`.
5. Configure exemplar links in the Grafana Prometheus data source pointing to Tempo/Jaeger using the **exact label name holding the trace ID**.
6. Complete a self-contained lab exposing exemplars over OpenMetrics, knowing clearly why **opening the trace cannot succeed yet** without a backend holding that same trace ID.
7. Troubleshoot "metrics exist yet exemplars do not," "exemplars exist yet no stars appear," "clicking trace link yields not found," and discrepancies across supported vs. unsupported stacks.
8. Apply safe practices for sampling, labels/cardinality, trace security, and operational limits.

**Scope:** This lesson focuses on **metrics → traces linking via exemplars** when supported by the toolchain. Capabilities like trace-derived metrics, trace → logs, service graphs, and full distributed tracing are mentioned only where distinctions matter; they do not replace exemplars.

## 1. What Is an Exemplar?

Consider an HTTP request duration histogram updated by an application:

```text
http_request_duration_seconds_bucket{route="/checkout",le="0.5"} 1492
http_request_duration_seconds_bucket{route="/checkout",le="1.0"} 1531
http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 1540
http_request_duration_seconds_sum{route="/checkout"} 350.8
http_request_duration_seconds_count{route="/checkout"} 1540
```

`*_bucket`, `*_sum`, and `*_count` are aggregated metrics. Looking at a p99 chart, we see a latency spike, yet **do not know which specific request** caused it.

An exemplar attaches a **reference to a selected event** alongside an observation, for example:

```text
http_request_duration_seconds_bucket{route="/checkout",le="1.0"} 1531 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 0.812 1796551200.125
```

This line is an **OpenMetrics exposition example**, not something every client library emits by default. The part after `#` is the exemplar:

- `trace_id`: lookup key for the trace in the tracing backend.
- `span_id`: specific span reference if emitted by tooling.
- `0.812`: the **exemplar observation value** (e.g., 0.812-second request duration), not the bucket counter value 1531.
- `1796551200.125`: example exemplar timestamp in Unix seconds.
- Ordinary series labels (like `route`, `le`, `job`, `instance`) still identify the time series; they **do not turn `trace_id` into a time series label**.

### 1.1. Metrics Are Statistics; Traces Tell the Story of One Request

| Component | Question it answers | Example data |
| --- | --- | --- |
| Counter | Cumulative events counted so far? | `http_requests_total=5000` |
| Histogram | What is the latency distribution across buckets? | `_bucket{le="0.5"}=4200` |
| PromQL `histogram_quantile` | What is the **estimated** p95/p99 from the distribution? | p99 ≈ 0.82 s |
| Exemplar | What was one representative observation at a specific instant? | duration 0.812 s; trace_id=... |
| Trace | Which services/spans did a specific request traverse? | Gateway → checkout → payment → database |
| Span | When did one operation in the trace run, and for how long? | `db.query` = 680 ms |

**Exemplars are not all requests in a bucket.** An exemplar is a **selected representative sample**, not complete statistics capable of reconstructing the distribution. Thousands of requests may hit the same bucket while only a handful retain exemplars.

### 1.2. The Crucial Distinction: Exemplar Labels Are Not Metric Labels

A standard series:

```text
http_request_duration_seconds_bucket{
  service="checkout",
  route="/checkout",
  le="1.0",
  instance="app-a:8081"
}
```

may be updated by thousands of requests while remaining **a single time series** with fixed labels.

When sampling a request carrying a trace ID, the library attaches `trace_id` to **observation exemplar metadata** instead of adding `trace_id` to ordinary metric labels. Thus exemplars **do not multiply time series cardinality by trace count**; instead, exemplars have separate serialization/collection/storage overhead and bounded buffer capacity.

**Never** place `trace_id`, `span_id`, `request_id`, or `user_id` into `commonTags`/metric labels to "DIY" linking. Per-request IDs explode series counts, slowing down or overloading TSDB, PromQL, alerting, and Grafana.

### 1.3. Diagram: Two Pipelines Meeting at the Trace ID

```mermaid
flowchart TD
  A["Instrumented application<br/>Counter/Histogram + trace context"] --> B["OpenMetrics endpoint<br/>exemplar with trace_id/span_id"]
  A --> C["Trace exporter<br/>OTLP / Jaeger / Zipkin"]
  B --> D["Prometheus scrape<br/>exemplar storage enabled"]
  C --> E["Tracing backend<br/>Tempo / Jaeger"]
  D --> F["Grafana Prometheus data source<br/>metrics + exemplars"]
  F --> G["Click exemplar trace_id"]
  G --> H["Grafana tracing data source"]
  H --> E
```

Both data paths must **align on the trace ID**:

- Metrics flow **application → OpenMetrics endpoint → Prometheus → Grafana**.
- Traces flow **application → tracing exporter/collector → backend → Grafana**.

**Prometheus does not forward application traces to Tempo merely because exemplars exist.** Exemplars hold references; traces must be exported and stored independently by the tracing pipeline.

## 2. When Do Exemplars Add Value in Distribution Queries?

A request duration histogram may show p99 jumping from 300 ms to 1.2 s over several minutes:

```promql
histogram_quantile(
  0.99,
  sum by (le, service, route) (
    rate(
      http_request_duration_seconds_bucket{
        service="checkout"
      }[5m]
    )
  )
)
```

For **classic histograms**, `rate` computes each bucket's growth rate, `sum by(le,service,route)` merges instances while preserving `le`, and `histogram_quantile(0.99, ...)` estimates p99 from buckets.

Exemplars let operators open **a sampled trace** near the latency spike to investigate root causes.

### 2.1. An Exemplar Does Not Have to Equal p99

Suppose p99 is estimated at 1.2 s while an exemplar shows duration 0.81 s. That is **not contradictory**:

- p99 is an estimated statistic across a **distribution** over a window and label group.
- An exemplar is **one observation** that may sit in another bucket or timestamp.
- Enabling exemplars does not guarantee tooling picks a request sitting right on p99.
- Histogram quantiles carry bucketing error, especially classic histograms with sparse buckets.

Therefore, an exemplar is a **starting point for investigation**, not sole proof of a percentile, bug, or root cause.

### 2.2. Typical Use Cases

| Dashboard scenario | How exemplars help | What else to check |
| --- | --- | --- |
| Sudden p95/p99 latency spike | Open a trace near the peak to inspect slow spans | Trace sampling, number of observations captured |
| HTTP 5xx rate surge | Open an error trace if metric/instrumentation attaches exemplars | Error status inside trace, exact metric filters |
| Histogram bucket near SLO threshold grows | Inspect one concrete request with corresponding duration | Never assume the exemplar represents every violating request |
| Database dependency slowdown | Inspect `db.query` spans and downstream calls in the trace | Confirm traces were exported and sampling is adequate |
| Divergence across deployment versions | Click exemplars on filtered route/version series | Confirm trace matches the expected version and timestamp |
| High memory Gauge | Usually not a typical exemplar target | Exemplar support varies across metric types and libraries |

**Not all metric types support exemplars equally.** In common client libraries and OpenMetrics workflows, exemplars normally attach to Counters and Histograms. Do not assume every JVM or process Gauge has clickable exemplars.

## 3. Conditions That Must All Hold Simultaneously

To navigate from a metric data point to a trace, verify **the entire chain**, not just one plugin.

| Layer | Minimum requirement | How to verify |
| --- | --- | --- |
| Instrumentation | Counter/Histogram actually attaches exemplars; trace context active | Inspect meter recording logic and active span context |
| Trace export | Trace **was sampled and exported** to backend | Look up that trace ID in Tempo/Jaeger |
| Exposition | App emits OpenMetrics with `# {trace_id=...}` | `curl` with `Accept: application/openmetrics-text` |
| Scrape | Prometheus scrapes the right endpoint in an exemplar-capable format | Target UP, correct scrape URL, target payload |
| Exemplar storage | Prometheus supports and enables exemplar storage | Startup flags/config, exemplar API query |
| Exemplar API | `/api/v1/query_exemplars` returns exemplars for metric/time range | Inspect `data[].exemplars[].labels` |
| Grafana metrics | Prometheus data source connected, exemplars configured | Explore Time series with Exemplars toggle enabled |
| Grafana traces | Tempo/Jaeger data source connected to right backend | Direct trace ID lookup succeeds |
| Correlation | Label name and ID format match | `trace_id` vs. `traceID` vs. `traceId`, real IDs |
| Authorization/retention | User has permission to read traces; trace within TTL | Trace lookup avoids 403/404 policy failures |

If any single link breaks, **metrics can still look normal** while trace navigation fails. The qualifier "when the toolchain supports it" matters: support in one component does not mean the **full pipeline** is configured.

### 3.1. Four Distinct Levels of Success

1. **Metric data exists:** PromQL returns series, target `up=1`.
2. **OpenMetrics emits exemplars:** scraped body contains `# {trace_id=...}` annotations.
3. **Prometheus stores and serves exemplars:** `query_exemplars` returns results for the metric and time range.
4. **Grafana opens the trace:** Grafana links to the trace backend, looks up the ID, and displays an existing trace under valid permissions.

Never mark "metrics-to-traces complete" after verifying only Level 1 or Level 2.

## 4. OpenMetrics Exposition Format and Exemplar Syntax

### 4.1. Illustrative Classic Histogram Format

An OpenMetrics response body might contain (abbreviated example):

```text
# HELP http_request_duration_seconds Duration of HTTP requests in seconds.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/checkout",le="0.1"} 180
http_request_duration_seconds_bucket{route="/checkout",le="0.5"} 430
http_request_duration_seconds_bucket{route="/checkout",le="1.0"} 455 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 0.812 1796551200.125
http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 460
http_request_duration_seconds_sum{route="/checkout"} 97.4
http_request_duration_seconds_count{route="/checkout"} 460
# EOF
```

This is an **illustrative format example**. Full OpenMetrics specifies formal rules for content, unit/metadata suffixes, naming, escaping, EOF, and ordering/types; never treat an abbreviated snippet as a production parser test suite.

Notice:

- Bucket value `455` is the **cumulative Counter up to `le=1.0`**, not a 455-second duration.
- Exemplar value `0.812` is the **observed duration of the exemplar event**.
- `trace_id` and `span_id` sit inside the exemplar section after `#`, outside the `{route,le}` series labels on the left.
- Exemplar timestamps can differ from Prometheus's scrape sample timestamp; the two serve different purposes.
- `# EOF` terminates OpenMetrics text exposition 1.0, rather than being a metric sample.

### 4.2. OpenMetrics vs. Legacy Prometheus Text Exposition

An endpoint may serve multiple media types via **HTTP content negotiation**. To view exemplars, request OpenMetrics:

```bash
curl -i \
  -H 'Accept: application/openmetrics-text; version=1.0.0' \
  http://127.0.0.1:8002/metrics
```

Verify:

- HTTP status **200**.
- Response `Content-Type` header is OpenMetrics-compatible.
- Body includes `# {trace_id="..."}` after a supported metric sample.
- Body conforms to OpenMetrics formatting rather than merely printing "trace_id" in logs.

By contrast, requesting the legacy text format:

```bash
curl -i \
  -H 'Accept: text/plain; version=0.0.4' \
  http://127.0.0.1:8002/metrics
```

may omit exemplars even when Counters and Histograms report numbers. **Never conclude an app lacks exemplar support from a single `curl` without the proper `Accept` header.**

### 4.3. Having `trace_id` Anywhere in the Body Is Not Enough

Wrong approach:

```text
http_request_duration_seconds_bucket{route="/checkout",trace_id="4bf92f3577b34da6a3ce929d0e0e4736",le="1"} 455
```

This turns trace IDs into **ordinary metric labels**, creating high cardinality without making Grafana treat it as an exemplar.

Right approach: the client library/serializer outputs the trace ID from the active span context into the **OpenMetrics exemplar field**. Never create per-trace-ID time series.

### 4.4. Trace ID Is Not Span ID

One distributed trace typically spans multiple operations:

```mermaid
flowchart LR
  T["Trace ID<br/>4bf92f...e4736"] --> S1["Span: HTTP inbound"]
  T --> S2["Span: payment RPC"]
  T --> S3["Span: database query"]
  S1 --> S2
  S2 --> S3
```

- **Trace ID** identifies the entire distributed request flow.
- **Span ID** identifies a single operation within that trace.
- IDs in exemplars must match the representation and propagation expected by the tracing backend.

Most backends accept standard hexadecimal trace IDs (e.g., 32 hex chars for 128-bit IDs). Length and formatting can vary across tracers, backends, or legacy systems; never alter casing, padding, or format without checking your system contract.

## 5. Collecting and Storing Exemplars in Prometheus

Once the app exposes OpenMetrics exemplars, Prometheus must **scrape the endpoint properly** and **enable exemplar storage**. Normal metric ingestion alone does not guarantee exemplars are stored.

### 5.1. Scraping Each Instance

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s

scrape_configs:
  - job_name: checkout-app
    metrics_path: /actuator/prometheus
    static_configs:
      - targets:
          - "checkout-a.internal:8081"
          - "checkout-b.internal:8081"
        labels:
          service: checkout
          env: staging
```

This is an **illustrative configuration**. `/actuator/prometheus` must actually be exposed by Spring Boot. Hostnames represent two instances and must be reachable from Prometheus itself, not only from a developer workstation. Never scrape through a shared load balancer when per-JVM metrics are needed.

Prometheus uses HTTP content negotiation to request supported formats. If a proxy forces legacy `text/plain` or the exporter omits exemplars, enabling storage still produces zero exemplars.

### 5.2. Enabling Exemplar Storage

Current Prometheus documentation describes exemplar storage as requiring a **feature flag** in corresponding versions:

```bash
prometheus \
  --config.file=prometheus.yml \
  --storage.tsdb.path=./data \
  --enable-feature=exemplar-storage
```

This is a **Unix shell example command**. Adjust paths, write permissions, and existing flags. Under Docker Compose, add the flag to `command`; under Prometheus Operator, configure via the appropriate CRD/version mechanism instead of editing Pod args manually where the Operator reconciles them away.

Never assume every Prometheus-compatible backend—such as Grafana Mimir, Thanos, or managed offerings—uses identical exemplar flags or storage behavior. Verify support against the **actual backend Grafana queries**.

### 5.3. Circular Buffer and Storage Limits

Prometheus provides this configuration block:

```yaml
storage:
  exemplars:
    max_exemplars: 100000
```

This fragment sits at the **root level** of `prometheus.yml`. Per current Prometheus documentation, exemplars use an **in-memory circular buffer** capped at a maximum number of entries, defaulting to 100,000. Once full, new exemplars evict older ones.

Distinguish three retention lifecycles:

- Metric time series: Prometheus TSDB retention.
- Exemplars: separate circular buffer / entry limit.
- Traces: Tempo/Jaeger backend with independent retention and sampling.

**A trace may already have expired in Tempo while its exemplar remains visible, or an exemplar may be evicted while the trace still exists.** Raising `max_exemplars` expands the exemplar buffer only, not trace retention. Watch RAM consumption before raising it.

### 5.4. Verifying Prometheus Scrapes

```bash
promtool check config prometheus.yml
```

After starting or reloading Prometheus, check Targets and:

```promql
up{job="checkout-app"}
scrape_samples_scraped{job="checkout-app"}
```

`up=1` confirms scrape success; `scrape_samples_scraped` counts metric samples in the scrape, **not exemplar counts**. To check exemplars, query the dedicated API below.

## 6. Querying the Exemplar API vs. PromQL

Prometheus exposes a dedicated endpoint:

```text
GET /api/v1/query_exemplars
POST /api/v1/query_exemplars
```

It accepts `query` (metric selector/PromQL), `start`, and `end` (Unix seconds or RFC3339). Unlike `/api/v1/query` and `/api/v1/query_range` which return series samples, this endpoint returns **stored exemplars within the time interval**.

### 6.1. Illustrative API Request

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_exemplars' \
  --data-urlencode 'query=demo_exemplar_request_duration_seconds_bucket{job="exemplar-lab"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T00:30:00Z'
```

**Replace both UTC timestamps** with the real window containing generated exemplars. Example response:

```json
{
  "status": "success",
  "data": [
    {
      "seriesLabels": {
        "__name__": "demo_exemplar_request_duration_seconds_bucket",
        "job": "exemplar-lab",
        "instance": "127.0.0.1:8002",
        "route": "/checkout",
        "le": "1.0"
      },
      "exemplars": [
        {
          "labels": {
            "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
            "span_id": "00f067aa0ba902b7"
          },
          "value": "0.812",
          "timestamp": 1796551200.125
        }
      ]
    }
  ]
}
```

This is an **illustrative response**, not live command output. `seriesLabels` identifies the time series. `exemplars[].labels` holds exemplar-specific metadata. `value` is the selected observation value and `timestamp` is the exemplar timestamp.

### 6.2. An Empty Response Is Not Necessarily an Error

`{"status":"success","data":[]}` can occur when no exemplars fell in the range, the selector missed, format negotiation failed, storage wasn't enabled, the circular buffer evicted old entries, or an intermediate proxy/backend does not support the API.

Distinguish this from HTTP 400/422 (bad parameters or query), HTTP 401/403 (auth), 404 (unsupported route/backend), and 5xx (server errors). Never touch instrumentation if the real issue is Grafana pointing at the wrong Prometheus endpoint.

### 6.3. Exemplar Labels Are Not PromQL Series Labels

The query below will not find exemplars by trace ID when `trace_id` lives only in exemplar metadata:

```promql
http_request_duration_seconds_bucket{
  trace_id="4bf92f3577b34da6a3ce929d0e0e4736"
}
```

PromQL selectors match **time series labels only**, never `exemplars[].labels`.

Three distinct query mechanisms:

```text
PromQL metric selector         → time series samples
Prometheus query_exemplars API → exemplar metadata by metric/time
Tempo/Jaeger Trace ID query    → trace and spans
```

### 6.4. `histogram_quantile` and Recording Rules May Drop Exemplars

Example classic histogram p99:

```promql
histogram_quantile(
  0.99,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Do not assume every backend or aggregate p99 expression preserves exemplars like the underlying metric. When testing the API, query the **raw bucket metric selector** carrying exemplars:

```promql
http_request_duration_seconds_bucket{route="/checkout"}
```

to separate "exemplars were not ingested" from "the panel's aggregate expression cannot attach exemplars."

A recording rule producing a new p99 series **does not automatically copy** source bucket exemplars onto the recorded output. Metric samples and exemplar metadata follow separate paths.

## 7. Configuring Grafana to Open Traces from Exemplars

Grafana requires a **Prometheus data source** pointing where exemplars live and a **tracing data source** (Tempo/Jaeger) pointing where **those same trace IDs** live.

Example inside a shared Docker Compose network:

```text
Prometheus data source URL: http://prometheus:9090
Tempo data source URL:      http://tempo:3200
```

These addresses are examples only. When Grafana runs inside a container, `localhost` refers to the Grafana container's own loopback, not the host, Tempo, or Prometheus.

### 7.1. Configuring the Link in Grafana

In Grafana versions supporting exemplars, open **Connections → Data sources → Prometheus → Exemplars**:

1. Add an **exemplar link**.
2. Enable **Internal link**.
3. Select the target Tempo or Jaeger **Data source**.
4. In **Label name**, enter the exact label emitted in the exemplar, e.g., `trace_id`.
5. **URL label** is an optional display label; it does not alter the underlying data label name.
6. Save, test connection, and return to Explore.

If the exporter emits `traceID` or `traceId`, **Label name** must match that exact casing; do not confuse a friendly display title like "Trace" with the metadata key.

When using an **External link**, Grafana supports URL templates with the `$\{__value.raw\}` macro to interpolate the ID. Ensure the URL template fits the backend and access controls are intact; Internal links are usually cleaner when Tempo/Jaeger data sources are already configured.

### 7.2. Finding Markers and Opening Traces

1. Open **Explore** with the Prometheus data source.
2. Run a relevant metric/histogram query and select a time range containing exemplars.
3. Toggle **Exemplars** on if the panel/query editor requires enabling it.
4. On the Time series graph, spot exemplar markers (typically stars or highlighted dots).
5. Hover to inspect labels, observation value, and trace ID.
6. Click the trace link to jump into Tempo/Jaeger.
7. Confirm the opened trace displays expected spans, service names, and timestamps.

**Seeing a marker is not enough:** only when the tracing backend returns the matching trace and the user is authorized to view it is metrics → traces linking truly complete.

### 7.3. Backend/Version Differences to Check

| Component | What to confirm |
| --- | --- |
| Grafana OSS/Enterprise/Cloud | Version supports exemplar markers and target panel type |
| Prometheus data source | Has Exemplars section with link configured using exact label name |
| Prometheus-compatible backend | Supports ingest/store/query exemplar API, not just metrics API |
| Tempo/Jaeger | Can look up traces by that exact ID format |
| Datasource provisioning | Exemplar link keys match plugin schema; UI may be read-only |
| Permissions | Datasource, tenant, and trace-query permissions match |
| Time range | Exemplar and trace both fall within retention and search window |

Never copy datasource provisioning YAML across Grafana versions without verifying exact field names. Current UI docs specify **Label name** for reading the ID from exemplar labels.

## 8. Trace Context in Spring Boot/Micrometer and Sampling

Enabling the Prometheus registry/Actuator is not enough: the app needs active **trace context** when recording Counters/Histograms, and the client library must support attaching exemplars.

### 8.1. Sampled Traces and Shared Trace IDs

One HTTP request can generate multiple spans sharing a trace ID:

```mermaid
flowchart TD
  T["Shared Trace ID"] --> H["HTTP inbound span"]
  H --> P["Payment RPC span"]
  H --> DB["Database span"]
```

Exemplars usually include `trace_id` and optionally `span_id`. Grafana uses trace ID to open the trace; span ID helps pinpoint the exact span if supported by backend and UI.

Many integrations attach exemplars only for **sampled traces**, because pointing to an unsampled, unstored trace helps no one. 10% sampling does not guarantee every request gets an exemplar. If an OpenTelemetry Collector tail-sampler drops a trace after the app generated an exemplar, the marker can still appear while clicking yields "trace not found."

**Never crank sampling to 100% in production just to get denser markers.** In a low-load lab, you can raise sampling temporarily with clear bounds, then restore production levels.

### 8.2. Spring Boot and Micrometer Tracing

With Spring Boot Actuator:

- Requires compatible Actuator and Prometheus meter registry dependencies.
- Requires Micrometer Tracing (or matching tracing integration) creating/exporting trace context.
- Spring Boot/Micrometer wires `SpanContext` or `SpanContextSupplier` for Prometheus exemplars when tracing is active.
- Newer vs. legacy Prometheus clients differ in APIs; never copy legacy `simpleclient` constructors onto modern Prometheus client libraries.
- `management.tracing.exemplars.include` governs exemplar inclusion for sampled traces in supported Boot versions; current Spring Boot docs note that `all` is unsupported with Prometheus.

Illustrative endpoints/sampling config:

```yaml
spring:
  application:
    name: checkout

management:
  server:
    port: 8081
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  tracing:
    sampling:
      probability: 0.1
```

**This is not a complete tracing config**: you still need the tracer bridge, exporter, and OTLP/Zipkin/Tempo destination matching your Spring Boot version. Spring Boot 3.x and 4.x differ in starter names and properties, so consult documentation for your exact running version.

### 8.3. Verifying Both Streams from the Application

1. Send a request carrying trace context to the running application.
2. Confirm the app creates spans and the tracing backend receives the trace.
3. Fetch OpenMetrics from `/actuator/prometheus` with the proper `Accept` header.
4. Look for `# {trace_id=...}` on a supported metric.
5. Verify that trace ID matches the trace stored in Tempo/Jaeger.
6. Query the Prometheus exemplar API.
7. Test the Grafana exemplar link.

If **traces exist yet metrics lack exemplars**: inspect instrumentation, sampled span context, registry setup, and OpenMetrics negotiation. If **exemplars exist yet traces are not found**: inspect exporter/collector, sampling/retention, and backend permissions.

## 9. Step-by-Step Lab: Generating Exemplars via the Python Client Library

This lab **proves exemplars can be created, exported over OpenMetrics, and stored/queried by Prometheus**. Opening a real trace is a **conditional step**, because the script generates synthetic trace IDs **without exporting distributed traces**.

**Prerequisites:** Python 3, `prometheus-client` with exemplar support, Prometheus supporting exemplar storage, free port 8002, and permission to update your lab Prometheus config. Never run this in production to avoid security or load impacts.

### 9.1. Installing the Python Client in a Test Environment

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install prometheus-client
```

This activation syntax is for POSIX shells. On Windows PowerShell, virtual environment activation differs; use your existing project Python environment rather than copying verbatim.

### 9.2. Creating a Counter/Histogram with Exemplars

Create `exemplar_lab.py` in your separate lab folder (this file is a **learner-created practice artifact**, not a file modified in the repository):

```python
import secrets
import time

from prometheus_client import Counter, Histogram, start_http_server

REQUESTS = Counter(
    "demo_exemplar_requests_total",
    "Synthetic checkout requests.",
    ["route"],
)

DURATION = Histogram(
    "demo_exemplar_request_duration_seconds",
    "Synthetic checkout duration, in seconds.",
    ["route"],
    buckets=(0.1, 0.25, 0.5, 1.0, 2.5, float("inf")),
)

def fake_request():
    # These IDs illustrate exemplars; they are NOT real traces
    # exported to Tempo/Jaeger.
    trace_id = secrets.token_hex(16)  # 128 bit, 32 hex chars
    span_id = secrets.token_hex(8)    # 64 bit, 16 hex chars

    labels = {
        "trace_id": trace_id,
        "span_id": span_id,
    }

    elapsed_seconds = 0.812

    REQUESTS.labels("/checkout").inc(exemplar=labels)
    DURATION.labels("/checkout").observe(
        elapsed_seconds,
        exemplar=labels,
    )

    print(f"event duration={elapsed_seconds}s trace_id={trace_id}")

def main():
    start_http_server(8002, addr="127.0.0.1")
    print("Metrics: http://127.0.0.1:8002/metrics")

    while True:
        fake_request()
        time.sleep(3)

if __name__ == "__main__":
    main()
```

**Code walkthrough:**

- `Counter` increments per event; `Histogram` records duration.
- `exemplar=labels` attaches IDs to `inc`/`observe` calls per the Python client's exemplar API.
- `secrets.token_hex` generates valid-format synthetic IDs to **test serialization and ingestion**. These are **not** trace IDs of exported spans.
- Time series labels remain stable: only `route="/checkout"`. Rotating IDs stay in **exemplar metadata**, never polluting `route` or `trace_id` metric labels.
- The endpoint binds loopback only. Prometheus in the **same host/network namespace** can scrape it; Prometheus in Docker or another VM requires appropriate network addressing.
- The loop emits one observation every 3 seconds. Exemplars update on events and typically retain only the latest exemplar held by the library at scrape time.

Run:

```bash
python exemplar_lab.py
```

### 9.3. Inspecting OpenMetrics via `curl`

In another terminal:

```bash
curl -i \
  -H 'Accept: application/openmetrics-text; version=1.0.0' \
  http://127.0.0.1:8002/metrics
```

Look for:

- `Content-Type` indicating OpenMetrics.
- `demo_exemplar_requests_total` and `demo_exemplar_request_duration_seconds_bucket`.
- `# {trace_id="...",span_id="..."}` trailing a Counter or matching bucket sample.
- `# EOF` terminating the OpenMetrics 1.0 payload.

Illustrative line:

```text
demo_exemplar_request_duration_seconds_bucket{route="/checkout",le="1.0"} 10.0 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736",span_id="00f067aa0ba902b7"} 0.812
```

Exact IDs, counts, and bucket positions in your live output will differ. The client may also include timestamps or metadata lines. Never treat minor formatting differences as bugs.

Test the legacy Prometheus text format too:

```bash
curl -i \
  -H 'Accept: text/plain; version=0.0.4' \
  http://127.0.0.1:8002/metrics
```

You should see metric samples without exemplars, because the Python client emits exemplars only under OpenMetrics. This **verifies content negotiation**, not a bug.

### 9.4. Configuring Prometheus Scraping and Storage

In your **lab `prometheus.yml`**, add the scrape job:

```yaml
scrape_configs:
  - job_name: exemplar-lab
    scrape_interval: 5s
    metrics_path: /metrics
    static_configs:
      - targets: ["127.0.0.1:8002"]
        labels:
          env: lab
          service: checkout-demo
```

**This is a scrape-config fragment.** If `prometheus.yml` already defines `scrape_configs`, append this job to the existing list rather than adding a second root key.

For Prometheus versions requiring the exemplar feature flag, pass:

```text
--enable-feature=exemplar-storage
```

and ensure `storage.exemplars.max_exemplars` is not set to 0 if you want exemplars retained.

Validate config when `promtool` is available:

```bash
promtool check config prometheus.yml
```

Start/reload Prometheus per lab procedures, check Targets, and run:

```promql
up{job="exemplar-lab"}

demo_exemplar_requests_total{job="exemplar-lab"}

rate(demo_exemplar_requests_total{job="exemplar-lab"}[1m])
```

As long as the endpoint responds, these metrics render normally. Still, you **have not yet proven** exemplars were stored.

### 9.5. Querying the Exemplar API Over the Right Time Range

After several scrapes, call:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_exemplars' \
  --data-urlencode 'query=demo_exemplar_request_duration_seconds_bucket{job="exemplar-lab"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z'
```

Adjust `start`/`end` to the actual UTC/RFC3339 or Unix-seconds window when you ran the lab. Once the API returns `data` containing `exemplars[]` with `trace_id`, the **exporter → scrape → storage → query** segment is verified.

**Do not claim end-to-end tracing succeeded here.** IDs generated by `secrets.token_hex` do not correspond to exported traces, so clicking in Grafana leads to "trace not found." That is **expected** in this baseline lab.

### 9.6. Expected Verification Outcomes

| Check | PASS result | Where to look on FAIL |
| --- | --- | --- |
| HTTP exporter | `200` on `/metrics` | Process, bind address, port, network |
| Accept OpenMetrics | Contains `# {trace_id=...}` | Client version, exemplar API, content negotiation |
| Prometheus Targets | `up{job="exemplar-lab"}=1` | Port reachability from Prometheus network, firewall |
| Prometheus query | Counter/Histogram samples exist | Metric name, scraper |
| Query exemplars | `exemplars[]` populated in range | Flag/storage, buffer, format, time range |
| Grafana marker | Exemplar dots on supported panel | Datasource config, panel query/time |
| Open trace | **Not applicable for synthetic ID** | Requires backend storing real traces with matching ID |

### 9.7. Lab Cleanup

When done, stop the Python process, remove the test job from `prometheus.yml` if unneeded, and reload. Old series and exemplars persist briefly per staleness/retention/buffer lifecycles rather than vanishing immediately upon stopping the script.

Never expose lab exporter ports or Grafana/Prometheus APIs to the Internet. Never paste real trace IDs into public docs or shared tickets if those IDs grant access to sensitive trace payloads.

## 10. Real End-to-End: Using Exported Span Context

To **jump from a chart to a real trace**, replace the lab's synthetic `trace_id` with the request's **active trace context** and ensure traces actually ship to the backend.

### 10.1. Correlated Request Processing Flow

```mermaid
sequenceDiagram
  participant U as Client
  participant A as Spring Boot app
  participant T as Tracer/Collector
  participant P as Prometheus
  participant G as Grafana
  participant B as Tempo/Jaeger
  U->>A: HTTP /checkout
  A->>A: Create/propagate trace context
  A->>A: Record duration histogram + exemplar trace_id
  A->>T: Export sampled spans
  T->>B: Store trace
  P->>A: GET /actuator/prometheus (OpenMetrics)
  A-->>P: Samples + exemplars
  G->>P: Query metrics and exemplars
  P-->>G: Time series + exemplar ID
  U->>G: Click exemplar
  G->>B: Look up trace by ID
  B-->>G: Trace + spans
```

Here `trace_id` in the exemplar must be the **exact real trace ID** stored by the backend. If the app samples a trace yet a Collector tail-sampler drops it later, clicking still returns "trace not found."

### 10.2. Configuring Spring Boot by Version Without Mixing Starters

A Spring Boot app using Micrometer Tracing automatically feeds span context to the Prometheus registry when compatible dependencies are wired. However, major releases differ significantly:

| Component | What to check |
| --- | --- |
| Spring Boot 3.x | Micrometer Tracing bridge and OTLP exporter dependencies per 3.x docs |
| Spring Boot 4.x | Tracing starters/auto-configuration and properties per 4.x docs |
| Modern Micrometer Prometheus client | `SpanContext` supporting exemplars |
| Legacy Prometheus `simpleclient` | Different `SpanContextSupplier` API |
| Sampling | `management.tracing.sampling.probability` or active backend sampler |
| Trace exporter | OTLP endpoint/protocol, TLS/auth, collector, tenant |
| Metrics endpoint | OpenMetrics exposition and `/actuator/prometheus` exposed |
| Correlation | Exemplar trace ID matches trace backend lookup format |

**Never copy dependencies or properties from one Boot version onto another** without verifying. Having `micrometer-registry-prometheus` without a tracer bridge/exporter **does not create** openable traces.

### 10.3. Minimum Verification Steps

1. Send a test request whose trace can be looked up by trace ID in Tempo/Jaeger.
2. Confirm the app records latency/Counter metrics attaching exemplars from **that exact trace context**.
3. Locate that `trace_id` in the OpenMetrics response.
4. Locate that **exact ID** in Prometheus `query_exemplars`.
5. Click the marker in Grafana; verify the opened trace shows the right service, route, and timestamp.
6. Test an unsampled request and observe actual instrumentation behavior (normally no exemplar points to it).

Once all six steps succeed, **metrics-to-traces linking works** in that environment. If Step 4 passes yet Step 5 fails, look at Grafana datasource/link settings, tracing backend, permissions, or retention—not Prometheus scraping.

## 11. Using Exemplars with Distributions/Percentiles in Grafana

### 11.1. Classic Histogram Latency

Suppose an app exports `http_server_requests_seconds_bucket` (exact names vary by Micrometer/Boot config):

```promql
histogram_quantile(
  0.95,
  sum by (le, service, uri) (
    rate(
      http_server_requests_seconds_bucket{
        service="checkout",
        uri="/checkout"
      }[5m]
    )
  )
)
```

Preserve `le` in `sum by` for classic histograms. The p95 curve is a **statistical estimate from bucket rates**, while an exemplar is **one observation** attached by instrumentation—not guaranteed to be the request sitting at p95.

Query to inspect raw buckets:

```promql
http_server_requests_seconds_bucket{
  service="checkout",
  uri="/checkout"
}
```

When testing the exemplar API, try this raw bucket selector if the p95 panel displays no markers. Not every Grafana backend attaches exemplars to arbitrary aggregate expressions or recording rules.

### 11.2. Native Histograms

If the app exports a **native histogram**, p95 looks like:

```promql
histogram_quantile(
  0.95,
  sum by (service, uri) (
    rate(
      http_server_requests_seconds{
        service="checkout",
        uri="/checkout"
      }[5m]
    )
  )
)
```

Here no `le` label is needed because native histograms embed buckets inside the sample. This requires backend, client library, and Prometheus support for native histograms; if the source emits classic buckets only, this query returns nothing.

Certain native histogram + exemplar combinations carry version- and exporter-specific limits. Always verify **exemplar API results and Grafana markers** on your live backend rather than assuming them from the metric name or a working native p95 query.

### 11.3. Comparing Quantiles, Exemplars, and Traces

| Observation | Meaning | Conclusion NOT to draw |
| --- | --- | --- |
| p95 = 800 ms | Estimated 95th percentile over window | "Every exemplar is 800 ms" |
| Exemplar value = 1.3 s | One sampled request/observation took 1.3 s | "All requests took 1.3 s" |
| Trace shows 900 ms DB span | One request suffered heavily from a DB span | "DB caused the entire p95 spike" |
| No exemplar at spike | No exemplar metadata stored/shown in that span | "No real slow requests happened" |
| Several sampled traces are slow | Strong lead requiring deeper investigation | "Proves fleet-wide slow request percentage" |

**A trace is qualitative evidence for one request**, whereas histograms and error-rate metrics quantify frequency and magnitude system-wide. Combine both instead of generalizing one trace to every request.

## 12. What If One Link in the Toolchain Lacks Exemplar Support?

The lesson title carries an important condition: **"When the Toolchain Supports It."** In legacy environments or mixed metrics/tracing stacks, exemplars may not make it all the way to Grafana.

### 12.1. Workaround Matrix by Bottleneck

| Missing capability | Consequence | Appropriate option |
| --- | --- | --- |
| App/client emits no exemplars | Metrics exist yet OpenMetrics lacks `trace_id` | Upgrade instrumentation/client or add meter-level exemplar support |
| App emits exemplars yet exports no traces | Trace ID exists yet backend holds no trace | Integrate tracer/collector, or note lab proves exemplar path only |
| Exporter serves text 0.0.4 only | Scrapes contain no exemplars | Enable OpenMetrics exposition and compatible content negotiation |
| Prometheus does not store exemplars | API returns empty despite target body having them | Check version, feature flags, storage config; upgrade if policy allows |
| Gateway/remote storage drops exemplars | Source Prometheus has them; Grafana backend lacks them | Check each hop, query backend directly, verify relay support |
| Grafana datasource lacks support | No markers or links | Upgrade/use supported plugin/backend or search traces manually |
| Trace backend missing data | Clicking link returns "not found" | Check sampling, exporter, collector, retention, auth |
| Trace ID format mismatches backend | Link opens wrong trace or not found | Align ID format, label name, tenant, propagation |
| Data policies forbid correlation | Access restricted | Implement RBAC, masking, logging, or authorized investigation workflows |

**Never choose "add `trace_id` as a metric label"** to work around missing exemplar support. It explodes cardinality and creates security exposure.

### 12.2. Investigating Without Exemplars

Even when exemplars are unsupported, you can still:

1. Use PromQL metrics to narrow down **service, route, HTTP status, and incident timestamp**.
2. Open Tempo/Jaeger Explore and search traces by **service, time range, and attributes** if supported.
3. Use trace IDs logged safely in application logs under proper access controls.
4. Correlate with Loki/ELK logs when trace IDs are structured consistently.

This fallback **is not exemplar linking** and is slower and less exact. Document limitations in runbooks rather than claiming "one-click metrics-to-traces."

### 12.3. Do Not Confuse Different Correlation Features

| Feature | Direction | Needs exemplars? |
| --- | --- | --- |
| Exemplar link | **Metrics → trace** from an observation/trace ID attached to a metric | **Yes** |
| Trace to metrics | **Trace/span → metrics query** by service/attributes | Not necessarily |
| Trace to logs | **Trace/span → logs** by ID/labels | Not necessarily |
| Logs to trace | **Log → trace** from trace ID field in logs | Not necessarily |
| Service graph | Service dependency map derived from traces/metrics | Not necessarily |
| Trace-derived metrics | Generate time series from spans | Does not automatically attach exemplars to original app metrics |

Simply having "Tempo integration" does not mean Exemplar support is configured. Each correlation flow has distinct configuration, permissions, and costs.

## 13. Security, Sampling, and Cardinality Impact

### 13.1. Exemplars Do Not Multiply Metric Cardinality, Yet Are Not Free

Metric labels changing per request ID explode series counts. Exemplar labels live as **metadata beside samples**, avoiding creating new time series per ID—a key design goal.

However:

- Exemplar serialization and scraping add overhead.
- Prometheus stores exemplars in a bounded buffer consuming RAM.
- Tracing backends store spans with much higher ingest/storage/query cost if sampling runs too high.
- Clicking a trace ID can expose sensitive request payloads or metadata.
- Higher traffic does not store infinite exemplars; clients, samplers, and ring buffers retain only a subset.

Tune sampling and retention to traffic rates, troubleshooting needs, and budgets. Avoid setting 100% sampling on hot paths just because markers look sparse on a chart.

### 13.2. Never Put Sensitive Data Into Exemplar Labels

Never attach these fields to exemplar metadata unless explicitly approved by security policy:

- `Authorization` headers, session tokens, API keys, or access tokens.
- Emails, usernames, phone numbers, payment details, or PII.
- Raw URLs containing personal IDs or query strings carrying secrets.
- SQL statements with sensitive parameters.
- Stack traces or raw request bodies containing private data.

Exemplars normally need only **`trace_id`** and optionally **`span_id`**. Detailed attributes belong inside tracing backends protected by RBAC, retention limits, masking, and logging governance.

**A trace ID is not a secret password itself**, yet looking up traces by ID can reveal sensitive request metadata. Protect metrics/exemplar APIs and tracing backends with least-privilege access rather than leaving query APIs wide open.

### 13.3. Controlling Trace Correlation Across Tenants

In multi-team/multi-tenant platforms:

- One Prometheus may serve multiple clusters or namespaces.
- Tempo/Jaeger may isolate traces by tenant or organization.
- Grafana needs the right tenant data source and authorized user permissions.
- A valid trace ID queried against the wrong tenant returns "not found."

Never use a trace ID as a pretext to bypass access controls. When links fail, fix datasource tenant mappings and RBAC rather than disabling auth/TLS.

### 13.4. Measuring the Impact of Sampling Adjustments

Two dimensions matter:

- **Application/head sampling:** decides which spans to record/export when a request starts.
- **Collector/tail sampling:** keeps or drops traces based on duration, errors, or attributes after completion.

An exemplar emitted from request context **before** a collector tail-sampler drops the trace will point to an ID missing from the backend. Tune policies so critical exemplars have a high probability of pointing to stored traces, or document that not every marker resolves to a retained trace.

When lowering sampling, fewer resolvable exemplars are expected; **do not** report the exporter as broken if underlying metrics remain healthy.

## 14. Runbook: From "Missing Stars" to "Opening the Error Trace"

### 14.1. Layer-by-Layer Troubleshooting

| Symptom | Suspected layer | First action |
| --- | --- | --- |
| Histogram/Counter missing | Instrumentation/scrape | Check meter registry, Actuator exposure, and `up` |
| Metric exists yet `curl` OpenMetrics lacks `# {...}` | App client/tracing | Check library exemplar API and sampled span context |
| `curl` returns legacy text despite `Accept` | Exposition/proxy | Inspect `Content-Type`, client support, reverse proxy |
| Target UP, OpenMetrics has exemplars yet API empty | Storage/ingest | Check feature flag, `max_exemplars`, selector/time range |
| Exemplar API returns 401/403 | Security | Inspect datasource/API auth and RBAC |
| API returns 404 on another backend | Compatibility | Does backend support `query_exemplars`? Is Grafana pointing right? |
| API returns exemplars yet Grafana hides markers | Grafana query/panel | Check datasource Exemplars, time range, and toggle visibility |
| Marker renders yet has no link | Grafana mapping | `Label name` must match actual `trace_id`/`traceID` |
| Link opens Tempo yet trace not found | Trace pipeline | Was trace ID exported, sampled, stored, and still within retention? |
| Only some exemplars open traces | Sampling/retention/tenant | Check retained-trace ratio and collector tail sampling |
| Exemplars vanish after Boot/Micrometer upgrade | Instrumentation compatibility | Check modern vs. legacy `SpanContext` and OpenMetrics |
| Exemplars vanish after enabling remote write | Transport/backend | Query source Prometheus directly and compare target backend |
| Trace ID opens unexpected trace | Correlation ID/tenant | Verify matching ID, timestamp/tenant, and ID formatter |
| Grafana Time series has gaps | Query step/staleness | Check metrics/time range; never treat gaps as zero |
| p99 spikes with no exemplar at peak | Exemplar sampling skips some observations | Search traces by time/route and widen investigation resolution |

### 14.2. Efficient Check Order

**Step 1 — Metrics:** run:

```promql
up{job="checkout-app"}

http_request_duration_seconds_count{service="checkout"}
```

Both metric and label names are illustrative; substitute your exporter's real names. If metrics are absent, fix instrumentation/scraping first.

**Step 2 — OpenMetrics payload:** run `curl -i` with `Accept` and look for `Content-Type` plus `# {trace_id=...}`. If absent, do not touch Grafana yet.

**Step 3 — Prometheus exemplar API:** query the raw bucket selector across a range covering the event. When exemplars return, copy **one trace ID** to test the backend. Never filter ordinary PromQL selectors by `trace_id`.

**Step 4 — Trace backend:** search Tempo/Jaeger for that trace ID; if missing, check exporter, collector, sampling, tenant, and retention.

**Step 5 — Grafana:** once the API holds exemplars and the backend holds traces, configure Internal link + exact Label name and enable display. This cleanly isolates UI issues from ingestion or tracing bugs.

### 14.3. Incident Handoff Status Checklist

Record these operational facts (without pasting secrets or full trace payloads into tickets):

- Environment, service, metric name, route, and UTC timestamp.
- Prometheus target, `up` state, and exemplar storage feature status.
- HTTP response content type (OpenMetrics vs. legacy text).
- `query_exemplars` HTTP status and whether exemplars returned for the range.
- Grafana datasource version/ID and exemplar label-name mapping.
- Trace backend checked, trace lookup response, and permissions.
- Suspected sampling, retention, or tenant issues.
- Conclusion: broken metrics, exemplar export, storage, Grafana link, or trace backend.

## 15. Case-Study Exercises with Answers

### Exercise 1 — Distinguishing Labels

An exporter emits:

```text
http_request_duration_seconds_bucket{route="/pay",le="1.0"} 90 # {trace_id="4bf92f3577b34da6a3ce929d0e0e4736"} 0.7
```

**Question:** Does `trace_id` increase time series cardinality per request?

**Answer:** In valid exemplar syntax, no. It sits after `#` as **exemplar metadata**, outside the series label set before the sample. Exemplars have separate storage overhead.

### Exercise 2 — Metrics Exist Without Exemplars

`up=1`, `histogram_quantile` renders p99, yet `query_exemplars` returns empty.

**Answer:** Inspect target OpenMetrics exposition first, then storage flag, raw selector, time range, buffer, and the backend Grafana points to. Never blame the trace backend before confirming exemplars were ingested.

### Exercise 3 — Exemplar Exists Yet Link Says Trace Not Found

The API returns exemplars with `trace_id`, yet Tempo reports "trace not found."

**Answer:** Check the trace exporter, collector tail sampling, endpoint/tenant, ID formatting, timestamp, and retention. The synthetic lab generates fake IDs without exporting traces, so "not found" is expected there.

### Exercise 4 — p99 and Exemplar Do Not Match

`/checkout` p99 is 1.2 s while an exemplar value is only 0.8 s.

**Answer:** An exemplar is one selected observation, not an exact percentile. A histogram quantile is a distribution estimate. Having two different values is normal.

### Exercise 5 — `trace_id` Renamed to `traceID`

The exporter switches to exemplar label `traceID`, while Grafana stays configured with `Label name=trace_id`.

**Answer:** Grafana cannot extract the ID from metadata to build links. Update the mapping to the real label name or standardize instrumentation; do not alter metric time series labels.

### Exercise 6 — 10% Sampling

Ten requests completed, yet zero exemplars appeared across several scrapes. Is that a bug?

**Answer:** Not necessarily. Normally only sampled traces receive exemplars; libraries may retain only one exemplar per scrape interval, and buffers are bounded. Test with a verified sampled request and compare metrics vs. trace pipelines.

### Exercise 7 — Grafana Has Both Prometheus and Tempo Yet Shows No Markers

**Answer:** Verify the app creates exemplars, exports them via OpenMetrics, Prometheus stores/serves them via API, Grafana datasource Exemplars are configured, and the panel/time range enables display. Having both datasources configured alone does not generate markers.

### Exercise 8 — Putting IDs Into the `uri` Metric Label for Convenience

**Answer:** Do not do this. Unique IDs per request cause severe cardinality explosion. Put IDs in **exemplar metadata** when supported, keeping `uri` as a normalized route template.

### Exercise 9 — Traces Exist Yet OpenMetrics Lacks `# {...}`

**Answer:** The tracing pipeline works, yet metrics-to-exemplar integration is inactive. Check span context at observation time, client/registry support, sampling, and format negotiation.

### Exercise 10 — 24-Hour Traces, 1-Hour Exemplars

A user opens yesterday's metric graph and sees no exemplar markers.

**Answer:** Exemplar storage uses a separate buffer/retention and may drop old entries even while metrics and traces remain available. Never assume metric retention equals exemplar retention.

### Exercise 11 — Data Sent Through a Remote-Write Proxy

Source Prometheus has `query_exemplars` results, yet Grafana querying the downstream backend sees metrics only.

**Answer:** Verify exemplar forwarding, storage, and query support at every hop and backend, plus Grafana's target datasource. Never assume metric remote write automatically preserves exemplars.

### Exercise 12 — Exemplar Has Both `trace_id` and `span_id`

Which field should the Grafana link use for trace lookup?

**Answer:** Normally **`trace_id`** to open the full trace. Span ID identifies a specific span within the trace and can enable deeper span navigation if the tracing datasource and UI support it.

## 16. Acceptance Checklist for Metrics → Exemplar → Trace

- [ ] Appropriate metric (Counter/Histogram) carries meaningful data and sufficient observations.
- [ ] `trace_id`, `span_id`, and `request_id` are never added to metric time series labels.
- [ ] Tracing is instrumented with active sampled span context.
- [ ] Trace exporter/collector delivers real trace IDs into the backend.
- [ ] Exemplar metadata attaches that exact trace ID when the app records observations.
- [ ] Endpoint serves OpenMetrics on matching `Accept`, not forced to legacy text by proxies.
- [ ] Response body shows `# {trace_id=...}` on appropriate samples.
- [ ] Prometheus scrapes each instance properly; target `up=1`.
- [ ] Exemplar storage enabled per version with adequate buffer sizing.
- [ ] `/api/v1/query_exemplars` returns exemplars for valid selectors and time ranges.
- [ ] Exemplar IDs resolve to real traces in Tempo/Jaeger.
- [ ] Grafana Prometheus data source has Exemplars configured with the proper link.
- [ ] `Label name` matches the exact ID label key emitted by the exporter.
- [ ] Grafana panel/Explore enables exemplar display in the right time window.
- [ ] Clicking markers opens real traces with matching services, spans, and timestamps.
- [ ] Exemplar observations are never mistaken for p95/p99 or complete statistical proxies.
- [ ] When exemplars are unavailable, metrics/alerts still function and manual trace search paths exist.
- [ ] Sampling, quotas, and buffers are controlled; never force 100% tracing just for denser markers.
- [ ] RBAC, TLS, tenants, and retention are enforced; trace APIs are never exposed publicly.
- [ ] Runbooks and owners exist across exporter → Prometheus → Grafana → tracing backend.
- [ ] Systems lacking exemplar support are documented clearly so one-click linking is never overpromised.

## 17. Official References

- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): exemplar storage and feature flag.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `storage.exemplars.max_exemplars` and scrape configuration.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): OpenMetrics and exemplar representation.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query_exemplars`, parameters, and response format.
- [Prometheus Python client — Exemplars](https://prometheus.github.io/client_python/instrumenting/exemplars/): `Counter.inc(exemplar=...)`, `Histogram.observe(...,exemplar=...)`, and OpenMetrics.
- [Micrometer — Prometheus implementation](https://docs.micrometer.io/micrometer/reference/implementations/prometheus): `SpanContext`, exemplar metadata, and registry.
- [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Actuator, Prometheus endpoint, and Micrometer exemplar support.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing integration, sampling, and export.
- [Grafana — Introduction to exemplars](https://grafana.com/docs/grafana/latest/fundamentals/exemplars/): exemplar markers and metric-to-trace drill-down.
- [Grafana — Configure Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/configure/): Exemplars Internal link, Label name, and tracing data source.
- [Grafana — Configure Tempo data source](https://grafana.com/docs/grafana/latest/datasources/tempo/configure-tempo-data-source/): tracing backend connection and queries.
- [Grafana Tempo](https://grafana.com/docs/tempo/latest/): traces, spans, and metrics-to-traces integrations.
- [Grafana — Troubleshoot Prometheus data source](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/): diagnosing missing exemplar markers.
