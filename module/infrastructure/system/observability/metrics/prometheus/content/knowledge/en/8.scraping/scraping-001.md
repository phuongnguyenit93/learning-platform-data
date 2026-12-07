# Lifecycle of a Scrape from HTTP Request to Sample Ingestion

## 1. The Big Picture

In the **OBSERVABILITY_METRICS_PROMETHEUS** system, Prometheus collects time-series metrics (*time series*) from applications and exporters, uses labels for analysis, and provides PromQL, recording/alerting rules, data for Grafana, and TSDB operational capabilities. The starting point for those capabilities is usually a very brief operation: **a scrape**.

A *scrape* is when Prometheus fetches metric data from **a target** on a schedule, usually over HTTP. A target is an endpoint that exposes metrics; a job is a group of targets sharing the same scrape configuration. The scrape schedule repeats periodically for each target, and multiple targets are scraped in parallel. The result of a scrape is not a log file or a trace: it is a set of metric samples, where each sample belongs to a series identified by **metric name + label set**.

This lesson belongs to the **Scraping** chapter and focuses on the question: *From the moment Prometheus prepares to send an HTTP request until a sample is present in the TSDB, what steps does the data go through and where can it fail?*

After this lesson, you will be able to:

- Describe the order **discovery → target relabeling → scheduling → HTTP GET → parsing → adding labels → metric relabeling → sample validation/ingestion**.
- Distinguish an HTTP `200 OK` response from a scrape being considered successful by Prometheus.
- Read `up`, `scrape_duration_seconds`, `scrape_samples_scraped`, and related metrics to troubleshoot errors.
- Explain the difference between a series being scraped, a dropped series, a stale series, and a sample stored in the TSDB.
- Perform an initial assessment of how scrape interval, timeout, and cardinality affect resources.

## 2. Path of a Single Scrape

```mermaid
sequenceDiagram
    autonumber
    participant SD as Discovery / configuration
    participant S as Prometheus scraper
    participant E as Target / exporter
    participant T as Local TSDB
    participant Q as PromQL / rules / Grafana

    SD->>S: Target list, job, labels after target relabeling
    Note over S: Schedule according to scrape_interval
    S->>E: HTTP GET /metrics (Accept, timeout, authentication if any)
    E-->>S: HTTP response + metric exposition
    Note over S: Validate response, parse, normalize labels
    Note over S: Metric relabeling, limits, sample validation
    S->>T: Append samples and scrape status metrics
    Note over T: Head/WAL; background block creation and retention cleanup
    T-->>Q: Data queryable by time and labels
```

The diagram shows a **successful** scrape. Failure branches can occur during HTTP, format decoding, limit checks, or data ingestion. Prometheus records the scrape status and, when appropriate, handles *staleness* for old series.

Let us separate three layers to avoid confusion:

1. **Before the scrape:** select the right targets and construct parameters for them.
2. **During the scrape:** send the request, read the body, convert each metric into valid samples, and apply filtering rules.
3. **After the scrape:** store the data in the TSDB, serve queries, and evaluate rules; tasks such as block creation, retention, and remote write operate under their own mechanisms.

## 3. Step 0 — How Does Prometheus Know Who to Scrape?

Prometheus starts from `scrape_configs` in its configuration. The target list can come from `static_configs` or a service discovery mechanism, such as Kubernetes, file SD, or a service registry. Discovery can continuously update the list; Prometheus does not need a restart just because a target appears or disappears through a configured discovery mechanism.

Example of a minimal configuration:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s
  evaluation_interval: 30s

scrape_configs:
  - job_name: checkout-api
    metrics_path: /metrics
    scheme: http
    static_configs:
      - targets:
          - checkout-1:8080
          - checkout-2:8080
        labels:
          environment: staging
```

In this example, there is **one job** and **two targets**, each having an endpoint such as `http://checkout-1:8080/metrics`. If the job does not override them, it uses `global.scrape_interval: 15s` and `global.scrape_timeout: 5s`. `evaluation_interval: 30s` controls rule evaluation, **not** when a scrape occurs.

### 3.1. Target Relabeling Happens Before HTTP

`relabel_configs` operates on **target labels and metadata** before scraping. It can keep/drop targets, select addresses, change the metric path, or assign labels to identify workloads. Some common internal labels:

| Internal label | Meaning during target construction |
| --- | --- |
| `__address__` | `host:port` address to scrape |
| `__scheme__` | `http` or `https` |
| `__metrics_path__` | Metric endpoint path |
| `__param_<name>` | URL query parameter value when scrape parameters are configured |
| `__meta_*` | Metadata provided by service discovery, usable as a source for relabeling |

Internal labels are used during the target construction phase, and most **do not become metric labels stored in the TSDB**. A target can be `drop`ped before any request is sent. For retained targets, Prometheus creates common identifying labels such as `job` and `instance` (by default, `instance` is typically the target address if not explicitly set).

Example of keeping only targets whose metadata maps to the label `environment=staging`:

```yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ['checkout-1:8080', 'checkout-2:8080']
        labels:
          environment: staging
    relabel_configs:
      - source_labels: [environment]
        regex: staging
        action: keep
```

This is an example of keeping targets by a statically attached label. With Kubernetes discovery, source labels typically come from `__meta_kubernetes_*` and need to be transformed according to practical needs. `relabel_configs` differs from `metric_relabel_configs`: the two mechanisms take effect at **two different times**.

## 4. Step 1 — Scheduling, Opening a Connection, and Sending HTTP GET

At the scheduled time, the scraper sends an HTTP request to the URL built from the scheme, address, path, and parameters. For the example above:

```http
GET /metrics HTTP/1.1
Host: checkout-1:8080
Accept: application/openmetrics-text; version=1.0.0; ..., text/plain; version=0.0.4; ...
```

The `Accept` header here is **abbreviated for illustration**. Prometheus can negotiate multiple exposition formats and sends preferences depending on its version, enabled features, and `scrape_protocols` configuration. You should not hardcode that list based solely on the example. For secured targets, the request can also be configured with TLS, bearer token, basic auth, or corresponding HTTP client mechanisms.

Important request factors:

- **`scrape_interval`:** periodic interval between Prometheus scrape attempts for a target, e.g., `15s`.
- **`scrape_timeout`:** maximum time to wait for a scrape to complete, e.g., `5s`; the effective timeout must not be greater than the effective interval.
- **`metrics_path`:** defaults to `/metrics`, though some frameworks use another endpoint, such as `/actuator/prometheus` when enabled and configured appropriately.
- **`scheme`:** defaults to `http`; change to `https` if the target serves HTTPS with valid TLS configuration.

Prometheus **actively pulls** metrics from exporters. The target does not need to know how often Prometheus will query it—only to return the proper format at the configured endpoint. This is the primary pull model; some special cases involve components such as Pushgateway, which still do not change the scrape flow from Prometheus to the endpoint it collects from.

### 4.1. HTTP `200 OK` Is Only One Condition

An HTTP response with a success status code whose body is corrupted, does not match the negotiated format, or exceeds collection limits can still cause Prometheus to mark the scrape as failed. Conversely, an endpoint returning `404`, `500`, connection refused, DNS errors, TLS errors, or timeouts will not provide a valid scrape.

Therefore, checking with `curl` only confirms part of the picture: that the URL is reachable and returns content at the time of testing. Concluding that Prometheus actually ingested the data successfully requires checking the outcome **from the Prometheus side**.

## 5. Step 2 — Exporter Exposes Metric Data

The `/metrics` endpoint is not an arbitrary JSON API. It exposes metrics in an exposition format supported by Prometheus, such as Prometheus text format or OpenMetrics. An illustrative Prometheus text response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; version=0.0.4; charset=utf-8
```

```text
# HELP http_requests_total Total HTTP requests processed.
# TYPE http_requests_total counter
http_requests_total{method="GET",route="/orders",code="200"} 4821
http_requests_total{method="POST",route="/orders",code="500"} 12

# HELP app_inflight_requests Number of requests in progress.
# TYPE app_inflight_requests gauge
app_inflight_requests 7

# HELP http_request_duration_seconds Duration of HTTP requests.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/orders",le="0.1"} 730
http_request_duration_seconds_bucket{route="/orders",le="0.5"} 940
http_request_duration_seconds_bucket{route="/orders",le="+Inf"} 1000
http_request_duration_seconds_sum{route="/orders"} 182.6
http_request_duration_seconds_count{route="/orders"} 1000
```

`# HELP` describes the metric, `# TYPE` declares the metric type in text exposition, and the remaining lines are numeric samples. In the example:

- `http_requests_total` is a **counter**: a cumulative value that normally only increases, though it can reset when the process restarts.
- `app_inflight_requests` is a **gauge**: an instantaneous value that can go up or down.
- `http_request_duration_seconds` is a **classic histogram**: cumulative buckets, with `_sum` and `_count` representing total duration and observation count. The `le="+Inf"` bucket contains all observations.

The exporter must ensure consistent formatting and metric semantics. Prometheus does not automatically know whether `/orders` is a business endpoint or whether `http_requests_total` has the right meaning; it relies on the data instrumented by the application. With OpenMetrics or native histograms, encoding details and sample types may differ from the text exposition above, but the general principle remains reading samples and turning them into time series.

### 5.1. Value, Labels, and Timestamp

A series is identified by a metric name and a label set. For example:

```text
http_requests_total{job="checkout-api",instance="checkout-1:8080",method="GET",route="/orders",code="200"}
```

The scrape time (or a valid timestamp provided by the exporter when configuration allows) produces a `(timestamp, value)` sample for that series. **Do not confuse labels with timestamps:** two scrapes with the same label set produce two samples on the same series, whereas changing `instance` or `code` creates a different series.

By default, Prometheus attaches the collection timestamp if the endpoint does not provide an explicit timestamp. `honor_timestamps` controls whether to use timestamps from the exporter; timestamps that are too old, in the future, or duplicate/out-of-order can cause ingestion issues depending on context. For normal instrumentation, letting Prometheus manage the scrape timestamp is the easiest approach to operate.

## 6. Step 3 — Parsing, Attaching Labels, and Normalizing Samples

After reading the response, Prometheus checks the declared format and parses metric names, labels, values, timestamps, and related metadata. It must determine which series each sample belongs to and combine the labels returned by the exporter with the target labels determined earlier.

Suppose the exporter returns:

```text
http_requests_total{method="GET",route="/orders",code="200"} 4821
```

For target `checkout-1:8080` in job `checkout-api`, the combined labels are typically:

```text
http_requests_total{job="checkout-api",instance="checkout-1:8080",environment="staging",method="GET",route="/orders",code="200"} 4821
```

Note that the resulting labels also depend on relabeling configuration and the actual labels emitted by the exporter. Not every metric has `route`, `method`, or `code` labels.

### 6.1. What If the Exporter Uses the Same Label Name as the Target?

By default, `honor_labels: false` gives precedence to target labels when label names collide with exporter labels. Conflicting labels returned by the exporter are typically renamed to `exported_<label>`. For example, if the exporter emits `job="legacy"` while the scrape job is `checkout-api`, Prometheus keeps `job="checkout-api"` and can move the exporter's value to `exported_job="legacy"`.

If `honor_labels: true` is enabled, Prometheus gives precedence to exporter labels on collision and handles conflicting target labels accordingly. This option is usually considered for federation or when collecting from sources that already have a well-defined label system. Do not enable it merely to hide a label design flaw.

### 6.2. Distinguishing Metric Labels from `external_labels`

`global.external_labels` adds labels when Prometheus communicates with external systems, such as Alertmanager, federation, or remote storage depending on context. They do not automatically appear as labels on all series in local PromQL queries. Therefore, do not use `external_labels` as a substitute for `static_configs.labels` or `relabel_configs` when you want to group targets in local queries.

## 7. Step 4 — Metric Relabeling and Limit Checks

`metric_relabel_configs` runs **after Prometheus reads/parses samples from the target and before ingestion**. It can rename labels, remove labels, or drop series that do not need to be stored. For example:

```yaml
scrape_configs:
  - job_name: checkout-api
    static_configs:
      - targets: ['checkout-1:8080']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
```

The rule above excludes metrics starting with `debug_` from ingestion. The target is still scraped and the exporter still has to generate and return the body containing those metrics: **metric relabeling reduces the number of stored series/samples, but does not eliminate all cost on the exporter side and response transfer**.

Comparison of the three filtering layers:

| Layer | Timing | Can it prevent an HTTP scrape? | Main effect |
| --- | --- | --- | --- |
| `relabel_configs` | Before scrape, on target labels | **Yes**, if target is `drop`ped | Select targets, modify target address and target labels |
| `metric_relabel_configs` | After parsing samples, before ingestion | **No** | Filter/modify series to store |
| `write_relabel_configs` of `remote_write` | Before sending data to remote storage | **No** | Filter/modify samples in the remote write stream; does not alter locally ingested samples |

In particular, scrape status metrics generated by the scraper itself such as `up` are created within Prometheus's scrape pipeline and **are not subject to `metric_relabel_configs` in the same way as samples fetched from the exporter**.

### 7.1. Limits and Validity Checks Can Cause Scrapes to Fail

A job can configure limits such as `sample_limit`, `label_limit`, `label_name_length_limit`, `label_value_length_limit`, `body_size_limit`, or target-related limits depending on the version. These limits protect the system against exporters returning oversized payloads, abnormal labels, or sudden cardinality spikes.

Example:

```yaml
scrape_configs:
  - job_name: checkout-api
    sample_limit: 10000
    static_configs:
      - targets: ['checkout-1:8080']
```

`sample_limit` limits the number of samples **after metric relabeling** for a single scrape. If a scrape exceeds the limit, Prometheus may treat that scrape as failed. In real environments, check the version and error message to see which exact limit was violated.

Samples can also be rejected when labels or metric names are invalid according to format rules, or when timestamps do not satisfy TSDB ingestion rules. An HTTP `200` response does not guarantee that every sample is accepted and stored; ingestion performs many checks after HTTP.

## 8. Step 5 — Appending to the TSDB: From Samples to Queryable Data

Once a sample qualifies for ingestion, Prometheus passes it to the **local TSDB**. For a standard float metric, you can picture the record to be stored as:

```text
series = {__name__="http_requests_total",job="checkout-api",instance="checkout-1:8080",method="GET",route="/orders",code="200"}
sample = (timestamp_milliseconds, 4821)
```

The metric name and label set identify the series; the timestamp and value form a data point on that series. The TSDB maps the series to an internal ID, indexes labels for querying, and stores data in efficient chunks. For native histograms, a sample has a histogram structure rather than just a single float value; Prometheus processes it according to the corresponding data type.

### 8.1. Head, WAL, and Blocks

To understand the write flow without tying it to a single implementation version, remember three components:

1. **Head block:** the active ingestion region holding recent samples and in-memory/disk-backed index structures depending on the operational state.
2. **Write-ahead log (WAL):** a log that enables recovery of recent changes after a crash or restart before data becomes long-term storage blocks. WAL does not mean every configuration guarantees zero data loss if an entire disk fails; durability still depends on the storage system.
3. **TSDB blocks and compaction:** Prometheus periodically creates blocks from head data, compacts/merges blocks, and deletes old data according to configured retention. Compaction is **not an operation that must complete for each HTTP scrape request**.

```mermaid
flowchart LR
    S[Valid samples after parsing and filtering] --> A[TSDB append]
    A --> H[Head: recent data]
    A --> W[WAL: recovery support]
    H -.->|periodically| B[TSDB blocks on disk]
    B -.-> C[Compaction / retention]
    H --> Q[PromQL]
    B --> Q
    W -.->|read for forwarding| R[Remote write queue]
    R --> X[Remote storage system]
```

Query components can generally read data from both the head and blocks, so newly ingested samples are queryable without waiting for compaction. **Remote write** is an asynchronous forwarding pipeline when configured; a successful scrape does not mean the data has already been received and acknowledged by the remote system.

### 8.2. What Happens After Samples Are Written?

- **PromQL:** expressions like `rate(http_requests_total[5m])` use multiple data points to compute counter rate, automatically handling observed counter resets.
- **Recording rules:** create new series from expression results evaluated on the rule schedule; this is derived data generated *after* the scrape stage.
- **Alerting rules:** evaluate conditions over recent data and can send alert states to Alertmanager.
- **Grafana:** queries Prometheus to render dashboards; Grafana does not directly drive target scrape schedules through a normal panel.

These steps **are not part of the HTTP processing path of a single scrape**. They read and utilize data provided by multiple scrapes.

## 9. Success, Failure, and Stale Data

Prometheus automatically generates scrape status metrics to observe the collection process itself. These series typically carry target labels such as `job` and `instance`.

| Metric | Interpretation | Usage |
| --- | --- | --- |
| `up` | `1` if the last scrape succeeded, `0` if it failed | Determine whether a target is being scraped successfully |
| `scrape_duration_seconds` | Duration of the scrape | Compare against timeout and spot slow exporters |
| `scrape_samples_scraped` | Number of samples the scraper read from the target | Check metric response size |
| `scrape_samples_post_metric_relabeling` | Number of samples remaining after metric relabeling | Assess filtering volume before ingestion |
| `scrape_series_added` | Number of new series observed by the scraper in a scrape | Track potential rapid series/cardinality growth, depending on version |

### 9.1. Why Can `up=0` Happen Even When `curl` Shows HTTP 200?

Several causes are possible:

- The operator ran `curl` against a different address than Prometheus's post-relabeling target address; DNS, host, path, or network environment may differ.
- The exporter occasionally responds slower than `scrape_timeout`, whereas the manual `curl` did not set a timeout like Prometheus does.
- The scraper's authentication, TLS, or proxy configuration differs from the manual test command.
- The endpoint returned HTTP 200, but `Content-Type`, body, or samples were invalid; or the response violated a scrape limit.
- The scrape occurred while the exporter was disrupted, whereas `curl` was run after the exporter recovered.

Investigation should cross-check the target details, scrape time, and error message in **Status → Targets**, rather than guessing the cause from `up` alone.

### 9.2. `up=0` Is Different from Missing `up` Series

When a target remains in the scrape list but collection fails, Prometheus normally stores `up{...}=0`. When a target is removed by discovery or dropped by target relabeling, it may **no longer appear under those labels** in current `up` queries.

For previous metric series from the exporter, Prometheus uses a **staleness marker** mechanism to indicate that a series no longer has new data after a failed scrape or when a target disappears (sometimes writing markers when a target disappears has a delay). In that state, normal instant queries do not treat the old value as the currently active latest value. If a marker is not written due to a crash or restart, the query *lookback delta* also limits how long an old sample is still considered current (commonly around 5 minutes by default). This **does not immediately delete old samples from the TSDB**; historical data remains stored until retention expires.

Thus, there are three distinct questions:

| Question | What to check |
| --- | --- |
| Is the target still registered to be scraped? | Targets list / service discovery |
| Did the most recent scrape succeed? | `up` and scrape error information |
| Does the series have fresh samples, and are old samples still queryable over a time range? | Instant/range queries and staleness behavior |

### 9.3. Do Not Confuse Scrape Failures with Application Errors

If an API returns many HTTP 500 errors to users while `/metrics` stays healthy, `up=1`. Conversely, if the API continues serving business traffic while `/metrics` times out, `up=0`. `up` reflects the **health of the scrape process**, not the entire user experience. To know about business errors, instrument a counter such as `http_requests_total{code="500"}` and query the error rate.

## 10. Hands-On: Following a Complete Scrape Cycle

Suppose you have an application exposing `/metrics` at `http://localhost:8080/metrics` and a Prometheus instance running locally. The commands below are examples; adjust addresses or paths depending on your infrastructure.

### Step 1 — Check the Endpoint Directly

```bash
curl -i http://localhost:8080/metrics
```

Observe the HTTP status, `Content-Type`, a few `# HELP` and `# TYPE` lines, and metric samples. Do not look only at the status; verify that the content is in a valid exposition format. Endpoints often have many metrics, so in real environments inspect only the relevant sections.

### Step 2 — Configure a Small Job

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 5s

scrape_configs:
  - job_name: demo-app
    static_configs:
      - targets: ['localhost:8080']
        labels:
          environment: lab
```

If Prometheus runs **inside a container**, `localhost:8080` inside the container refers to **the container itself**, not necessarily the host running the exporter. Use a hostname/address reachable from the Prometheus process, such as the service name on the same Docker network.

Before applying, validate the configuration:

```bash
promtool check config prometheus.yml
```

Reload according to your deployment mechanism (`SIGHUP`, process manager, or `/-/reload` when `--web.enable-lifecycle` is enabled). Check **Status → Configuration** to ensure Prometheus is using the expected configuration version, and **Status → Targets** to inspect the URL, scrape state, duration, and most recent error.

### Step 3 — Query from Prometheus

```promql
up{job="demo-app"}
```

Expect `1` if the target scrapes successfully. The following expressions help inspect sample counts and duration:

```promql
scrape_duration_seconds{job="demo-app"}
```

```promql
scrape_samples_scraped{job="demo-app"}
```

```promql
scrape_samples_post_metric_relabeling{job="demo-app"}
```

If the exporter exposes `http_requests_total`:

```promql
sum by (code) (rate(http_requests_total{job="demo-app"}[5m]))
```

The final expression calculates the counter increase rate grouped by the `code` label over a 5-minute window. If the exporter uses different labels or has no samples yet, adjust the query; not every `/metrics` endpoint exposes this metric.

### Step 4 — Create a Controlled Failure

In a lab environment, you can temporarily stop the exporter or point the job to an unopened port. After a few scrape intervals:

- Check **Status → Targets** to observe the connection error or timeout.
- `up{job="demo-app"}` usually transitions to `0` while the target remains registered and scrapes fail.
- Metrics emitted by the exporter may disappear from instant queries due to staleness, while historical data remains visible in range queries.
- Restore the exporter and confirm `up=1` and that new samples resume being collected.

Do not stop a real production exporter to simulate failures. Use a test instance to avoid impacting user-facing systems.

## 11. Performance: Why Can the Scrape Step Itself Become a Bottleneck?

### 11.1. Scrape Frequency Affects Sample Ingestion Rate

As a simple estimate, if there are `N` targets, each target has roughly `S` valid samples after filtering, and the scrape interval is `T` seconds:

```text
samples_per_second ≈ N × S / T
```

For example, with 80 targets and an average of 2,500 samples written per target per scrape:

- `30s` scrape: roughly `80 × 2500 / 30 ≈ 6,667` samples/second.
- `10s` scrape: roughly `80 × 2500 / 10 = 20,000` samples/second.

Reducing the interval to one-third can triple the sample write rate if sample count and target count remain constant. The formula excludes HTTP scraping, parsing, indexing, WAL, histogram/native histogram, exemplar, or remote write costs, yet it is useful for seeing the scale of impact.

### 11.2. Cardinality and Dynamic Labels

A metric `http_requests_total` has labels `route`, `method`, `code`, and `instance`. With 30 routes, 4 methods, 6 status codes, and 80 instances, the theoretical combinations can reach `30 × 4 × 6 × 80 = 57,600` series for **a single metric family**, if all those combinations occur. Histograms multiply series counts further due to multiple buckets.

Do not put `request_id`, `trace_id`, user IDs, or raw URLs containing individual IDs (`/orders/12345`) into regular metric labels. Use route templates such as `/orders/{id}`. Per-request data belongs in logs/traces; metrics are for quantitative aggregation. `metric_relabel_configs` can reduce stored volume, but a sustainable solution usually starts with instrumentation and label design in the exporter.

### 11.3. Why Is a Very Short Interval Not Always Better?

- The exporter may consume significant CPU/IO generating metrics, especially if each scrape queries a database or external system.
- It increases HTTP requests, samples, WAL writes, TSDB size, and remote write traffic.
- If the timeout is close to the interval, any slow scrape can make collection less stable.
- Higher-resolution data still does not turn metrics into per-request logs or traces.

Choosing an interval should align with SLO requirements, incident detection time, and resource limits. For counters, use a `rate()` window with enough samples; a common rule of thumb is a window at least roughly four times the interval, then tuned according to metric volatility.

## 12. Troubleshooting Lookup Table by Stage

| Stage | Symptom | Where to check | Remediation direction |
| --- | --- | --- | --- |
| Discovery / target relabel | Target missing from list | Service discovery, Targets, `relabel_configs` | Check labels, `keep/drop` rules, generated address |
| Scheduling and config | Scrape cadence differs from expected | `global`, `scrape_configs`, reloaded config | Check per-job overrides, effective interval and timeout |
| HTTP | `up=0`, connect/TLS/401/404/timeout errors | Targets page and Prometheus logs | Check DNS, network, auth, path, scheme, and response time |
| Exposition / parse | HTTP 200 but scrape error | `/metrics` body, Content-Type, error message | Fix formatting, duplicate/invalid labels, metadata, or invalid samples |
| Metric relabeling | `up=1`, expected metric disappears | `metric_relabel_configs`, pre/post-filter sample counts | Fix drop/relabel rules, check source metrics |
| Limits / ingest | Incomplete data or scrape fails as series grow | `sample_limit`, label limits, TSDB errors | Reduce cardinality, optimize exporter, handle abnormal samples |
| TSDB / resources | Growing WAL/disk, slow queries | Prometheus internal metrics, head series, host resources | Adjust retention, labels, scrape cadence, disk capacity |
| Remote write | Local queries have data but remote system lacks it | Remote write/queue metrics, connectivity, and logs | Check retries, queue, endpoint, and remote write configuration |

Quick decision flowchart:

```mermaid
flowchart TD
    A[Expected metric not visible] --> B{Is target in Targets list?}
    B -->|No| C[Check discovery and target relabeling]
    B -->|Yes| D{Is up equal to 1?}
    D -->|No| E[Check HTTP, timeout, parsing, limits]
    D -->|Yes| F{Is metric on /metrics endpoint?}
    F -->|No| G[Check instrumentation / exporter]
    F -->|Yes| H[Check metric relabeling, labels, timestamp, and ingest]
```

## 13. Applied Exercise

### Scenario

A Prometheus instance has the following configuration:

```yaml
global:
  scrape_interval: 30s
  scrape_timeout: 10s

scrape_configs:
  - job_name: payments
    scrape_interval: 15s
    scrape_timeout: 6s
    static_configs:
      - targets: ['payments:8080']
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
```

The exporter `/metrics` returns HTTP 200 with 1,000 samples; 200 of them are named `debug_*`. Afterwards, you observe `up{job="payments"}=1`, `scrape_samples_scraped{job="payments"}` around 1,000, and `scrape_samples_post_metric_relabeling{job="payments"}` around 800 (assuming no other generated or dropped samples affect the counts).

Answer the following:

1. At what interval will the target be scraped? What is the effective timeout?
2. Why is `up=1` while `debug_*` cannot be queried from the TSDB?
3. Does the HTTP response actually become smaller thanks to `metric_relabel_configs`?
4. If the target disappears from service discovery, is no longer seeing `up` equivalent to `up=0`?
5. If Grafana sees data in local Prometheus but the remote storage system does not, which stage should be checked?

### Suggested Answers

1. Job `payments` **overrides** the defaults: interval `15s`, timeout `6s`.
2. `metric_relabel_configs` drops `debug_*` metrics **after parsing, before ingestion**. The scrape still succeeds and scraper status metrics such as `up` are still generated.
3. **No.** The exporter still generates and returns 1,000 samples; only about 800 samples are kept for writing to the local TSDB under the assumption.
4. **No.** A target removed from discovery may no longer have a current `up` series. `up=0` typically indicates the target is still in the list but the scrape failed.
5. Check the **remote write queue, endpoint, `write_relabel_configs` configuration, retries, and connectivity**. Local queries having data only shows that local ingestion is working.

## 14. Key Takeaways

A scrape begins **before HTTP** with target selection and scheduling, continues through HTTP, exposition parsing, label merging, metric relabeling, and sample validation, and ends at the TSDB ingestion path. `up` reflects scrape status; business metrics reflect application state; these two are not identical. New samples can be queried from head data without waiting for compaction, and remote write is an independent forwarding path. Understanding each stage helps pinpoint errors accurately and design reliable labels, scrape intervals, recording/alerting rules, and Grafana dashboards.

### Official References

- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_configs`, target/metric relabeling, interval, timeout, and limits.
- [Prometheus — Exposition formats](https://prometheus.io/docs/instrumenting/exposition_formats/): metric exposition formats on endpoints.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB, WAL, blocks, retention, and remote write.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range queries, timestamps, and lookback.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): validating configuration before loading.
