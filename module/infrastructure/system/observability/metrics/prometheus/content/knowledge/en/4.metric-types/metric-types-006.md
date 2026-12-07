# Choosing a Metric Type Based on the Question to Answer

## 1. Start from the Question, Not the Metric Name

In an **OBSERVABILITY_METRICS_PROMETHEUS** system, applications and exporters publish measurements for Prometheus to scrape, store as time series in TSDB, and query with PromQL. Choosing the metric type during instrumentation determines which questions can be answered accurately later, how labels and recording/alerting rules are designed, how Grafana renders panels, and how much resource is consumed as series counts grow.

A single number alone does not tell you which type to use. For example, "100 requests" could be:

- **Total requests processed since the process started** → **Counter**.
- **Requests currently being processed right now** → **Gauge**.
- **Number of requests taking at most 100 ms** in a cumulative set of observations → **Histogram bucket**.
- **A response-time quantile** already computed in the application → possibly a **Summary**.

Prometheus has four foundational metric types in instrumentation library APIs: **Counter, Gauge, Histogram, Summary**. Histograms further include **classic histograms** and **native histograms**. On the TSDB side, most data ultimately becomes floating-point sample series; native histograms are the case with structured histogram sample data. Therefore, choose based on **exact semantics**, not on how the displayed number looks. See [Metric types](https://prometheus.io/docs/concepts/metric_types/).

### Lesson Objectives

Learners can ask and answer: "Do I need to count a cumulative process, observe current state, or measure a distribution of many observations?"; then select the appropriate metric type, labels, update strategy, and PromQL. Learners also recognize cases requiring p95/p99 quantiles, multi-replica aggregation, SLO compliance, alerting, and cardinality control.

## 2. Quick Decision Table by Operational Question

| Question to Answer | Type to Choose | Metric Example | PromQL or How to Read |
| --- | --- | --- | --- |
| How many HTTP requests have been served? | **Counter** | `api_http_requests_total` | `increase(...[5m])` to estimate requests in 5 minutes |
| How many requests per second does the API receive? | **Counter** | `api_http_requests_total` | `sum(rate(...[5m]))` |
| What is the ratio of requests returning 5xx? | **Counter** for total and errors | `api_http_requests_total{code="500"}` | 5xx rate divided by total request rate |
| How many tasks are currently running? | **Gauge** | `worker_jobs_in_progress` | Current value or `max_over_time` |
| How many messages are currently in the queue? | **Gauge** | `queue_messages_ready` | Current value or `avg_over_time` |
| When was the last successful run? | **Gauge** holding Unix timestamp | `pipeline_last_success_timestamp_seconds` | `time() - ...` for seconds since last success |
| How fast are 95% of requests processed? | **Histogram**, prefer native if the entire stack supports it | `api_request_duration_seconds` | `histogram_quantile(0.95, ...)` |
| What percentage of requests complete under 300 ms? | **Histogram** with matching bucket boundary | `api_request_duration_seconds_bucket{le="0.3"}` | Bucket rate divided by count rate |
| How are response sizes distributed? | **Histogram** | `api_response_size_bytes` | Buckets, mean, quantiles |
| Only need local p95 of one instance with a fixed window? | **Summary**, if clearly justified | `api_request_duration_seconds{quantile="0.95"}` | Read client-side quantile directly |
| Total bytes transmitted since startup? | **Counter** | `network_transmitted_bytes_total` | `rate()` for bytes/second |
| Current RAM usage? | **Gauge** | `process_resident_memory_bytes` | Instant value |

**Note:** "How many in 5 minutes" usually leads to **Counter + `increase()`**, whereas "how many right now" leads to **Gauge**. Both quantities may be non-negative integers yet differ completely in how they update and are queried.

```mermaid
flowchart TD
    A["What question needs answering?"] --> B{"Counting events<br/>or cumulative volume?"}
    B -->|Yes| C["Counter<br/>rate / increase"]
    B -->|No| D{"Inspecting state<br/>at a point in time?"}
    D -->|Yes| E["Gauge<br/>current value / over_time"]
    D -->|No| F{"Need distribution, p95/p99,<br/>or ratio meeting a threshold?"}
    F -->|Yes| G{"Need multi-instance merge<br/>or changing thresholds later?"}
    G -->|Yes| H["Histogram<br/>prefer native if supported"]
    G -->|No| I["Histogram usually still fits;<br/>Summary only for fixed<br/>client-side quantiles"]
    F -->|No| J["Redefine measurement unit,<br/>update trigger, and question"]
```

## 3. Counter: "How Many Events or Cumulative Units Have Occurred?"

A **Counter** represents a cumulative quantity: it increases when a new event or unit of volume arrives, and can **reset** when the process restarts. Within a process lifecycle, a counter **must not decrease**. Use it when needing event counts, total bytes sent, retry counts, error counts, or completed jobs.

Example application output:

```text
# TYPE api_http_requests_total counter
api_http_requests_total{method="GET",route="/orders/:id",code="200"} 1120
api_http_requests_total{method="GET",route="/orders/:id",code="500"} 30
```

Each line is **one series** distinguished by its label set. The values 1120 and 30 are **totals since the last reset**, not requests/second or requests in one minute.

### Proper Queries with Counters

```promql
# Average requests/second over 5 minutes, across all instances
sum(rate(api_http_requests_total{job="api"}[5m]))

# Estimated requests processed in 5 minutes
sum(increase(api_http_requests_total{job="api"}[5m]))

# Requests/second by route and method
sum by (route, method) (
  rate(api_http_requests_total{job="api"}[5m])
)

# HTTP 5xx error ratio
sum(rate(api_http_requests_total{job="api",code=~"5.."}[5m]))
/
sum(rate(api_http_requests_total{job="api"}[5m]))
```

`rate()` computes the per-second average rate, accounting for resets and extrapolating across the observation window. `increase()` estimates the increase over the window and also handles resets; because of extrapolation, it can return **non-integer values** even when the counter only increments by 1. Ensure enough samples exist in the interval; a 5-minute window usually fits 15–30s scrapes, though it must match your actual configuration.

**Important: compute `rate()` before `sum()`.** If you sum counters across replicas before taking the rate, one replica restarting can be masked by other replicas increasing, breaking reset detection:

```promql
# Correct: handle resets per series first, then aggregate
sum by (job) (rate(api_http_requests_total[5m]))

# Avoid: summing cumulative counters before handling resets
rate((sum by (job) (api_http_requests_total))[5m:])
```

The second expression illustrates using a subquery to take the rate of a cumulative sum, which is **not the right strategy** for multi-instance counters. Do not use `delta()` to calculate counter increases; `delta()` is for gauges. When needing very instantaneous fluctuations, `irate()` uses the last two samples but fluctuates easily; prefer `rate()` for alerts and trends.

### When Not to Use a Counter

Do not use a Counter for requests **in progress**, active pod counts, queue length, or RAM usage: these values naturally decrease. Also do not use a Counter for "highest temperature seen," "latency of the latest request," or current CPU percentage; they are not monotonic cumulative quantities.

## 4. Gauge: "What Is the Current Value?"

A **Gauge** is an instantaneous measurement that can **increase, decrease, or stay constant**. Use it for running tasks, queue depth, memory usage, open connections, free disk space, online workers, temperature, and similar states.

Examples:

```text
# TYPE worker_jobs_in_progress gauge
worker_jobs_in_progress{queue="payments"} 6

# TYPE queue_messages_ready gauge
queue_messages_ready{queue="payments"} 183

# TYPE process_resident_memory_bytes gauge
process_resident_memory_bytes 287014912
```

These values can decrease when tasks finish, messages are consumed, or memory is freed. For directly measured values, update via `set`; for in-progress tasks, typically increment at start and decrement **even if the handler errors**, such as inside a `finally` block.

```promql
# How many messages are currently in the queue?
queue_messages_ready{queue="payments"}

# Highest queue seen over 30 minutes
max_over_time(queue_messages_ready{queue="payments"}[30m])

# Average in-progress tasks over 10 minutes
avg_over_time(worker_jobs_in_progress[10m])

# How much did the Gauge change across a 15-minute window?
delta(queue_messages_ready[15m])
```

**Gauges do not use Counter-style `rate()` when intending reset detection**. If you need the rate of change of a gauge, `deriv()` gives linear trend, while `delta()` gives the difference between window endpoints (with extrapolation); interpret results according to the quantity's semantics. Do not assume every gauge suits these functions.

### Timestamps Can Also Be Gauges

An application records the Unix timestamp (in seconds) of the most recent successful run:

```text
pipeline_last_success_timestamp_seconds{pipeline="invoice-import"} 1765000000
```

To see how long ago the last success occurred:

```promql
time() - pipeline_last_success_timestamp_seconds{pipeline="invoice-import"}
```

The latest timestamp is stored as a **Gauge** rather than a Counter: the value can be reset, adjusted, or replaced by a new state. If the metric disappears because the target stops being scraped, the query has no new samples and should not default the elapsed time to 0. Combine with `up` and absence checks if this is a critical alert indicator.

## 5. Histogram: "How Are Observations Distributed?"

When the question involves **latency, size, duration, processing time, or distribution**, think of Histogram. Examples include p95 request latency, ratio of requests completing within 300 ms, mean processing time, or ratio of responses larger than 1 MiB.

A histogram records **many observations**. Rather than keeping only "duration of the last request," it stores an observation distribution along with sum and count so it can be analyzed over time windows and aggregated across instances.

### Classic Histogram: `_bucket`, `_sum`, `_count` Series

A classic histogram splits one measurement into multiple floating-point series. With base name `api_request_duration_seconds`:

```text
# TYPE api_request_duration_seconds histogram
api_request_duration_seconds_bucket{route="/pay",le="0.1"} 20
api_request_duration_seconds_bucket{route="/pay",le="0.3"} 75
api_request_duration_seconds_bucket{route="/pay",le="0.5"} 90
api_request_duration_seconds_bucket{route="/pay",le="1"} 98
api_request_duration_seconds_bucket{route="/pay",le="+Inf"} 100
api_request_duration_seconds_sum{route="/pay"} 25.5
api_request_duration_seconds_count{route="/pay"} 100
```

How to read it:

- `le` is the **inclusive upper bound** of the bucket. `le="0.3"` equal to 75 means **75 out of 100 requests** had latency at or below 0.3 seconds since the most recent reset.
- Buckets are **cumulative**: `le="0.5"` includes observations already counted in `le="0.3"`. Do not sum all buckets to find total requests.
- `le="+Inf"` covers every observation; its value must be consistent with `_count`.
- `_sum` is the sum of durations, in seconds. `_count` is the observation count. You can divide 25.5/100 for the **cumulative mean** of 0.255 seconds, but to compute the mean over **the last 5 minutes**, take the rate of change of sum/count.

### Measuring SLO Compliance Ratio

Suppose the SLO is: **at least 95% of requests succeed in performance within 300 ms**. If the histogram has a `le="0.3"` bucket, query the ratio of requests meeting the threshold at the job level:

```promql
sum(rate(api_request_duration_seconds_bucket{job="api",le="0.3"}[5m]))
/
sum(rate(api_request_duration_seconds_count{job="api"}[5m]))
```

This ratio measures **the fraction of requests with latency not exceeding the threshold**; it does not automatically exclude HTTP 5xx requests unless the instrumented metric has a label and the query filters 5xx. If the SLO applies only to 2xx/3xx requests, design and filter the status label accordingly.

Without a bucket at exactly `0.3`, you cannot accurately derive requests under 300 ms from the 0.1 and 0.5 buckets. Pick bucket boundaries matching **critical SLO thresholds** when designing classic histograms.

### Computing p95 Latency from a Classic Histogram

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(api_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

`histogram_quantile()` estimates the value below which roughly 95% of observations fall. With classic histograms, you must **preserve `le`** when summing buckets; the result is an estimate based on bucket boundaries and interpolation assumptions, not an exact number. Buckets that are too sparse make p95 inaccurate, while buckets that are too dense increase series count and scrape/TSDB resource usage.

### 5-Minute Mean Duration

```promql
sum(rate(api_request_duration_seconds_sum{job="api"}[5m]))
/
sum(rate(api_request_duration_seconds_count{job="api"}[5m]))
```

For request processing durations (always non-negative), total duration and observation count increase like counters, so this query works well. If observations can be **negative**, `_sum` of a classic histogram/summary can decrease because of negative values and trick `rate()` into assuming a reset; reconsider instrumentation in that case.

## 6. Native Histogram: Preferred Option When Infrastructure Supports It

**Native histograms** record count, sum, and bucket structure inside a **special histogram sample**, instead of creating a separate series per bucket like classic histograms. They support high bucket resolution, are often more storage/query efficient for distribution problems, and can aggregate histograms across instances in PromQL. Some native histograms are also converted from classic histograms with custom boundaries, commonly called **NHCB**.

Current Prometheus documentation recommends: **prefer native histograms** if the client library, scrape protocol, server, and query backend all fully support them. This does not mean they are enabled automatically in every version: native histograms are stable since **Prometheus 3.8**, yet scraping native histograms still requires explicit `scrape_native_histograms` configuration in the relevant 3.x releases; version 3.9 no longer uses the legacy feature flag to enable them. Check your deployed version before changing instrumentation. [Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/).

With **actual native histograms in TSDB**, querying p95 across instances:

```promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(api_request_duration_seconds{job="api"}[5m])
  )
)
```

Unlike classic histograms, **no `le` label is needed** in the `by` clause because buckets live inside native histogram samples. Mean can be computed as:

```promql
histogram_avg(
  sum by (route) (rate(api_request_duration_seconds{job="api"}[5m]))
)

# Semantically equivalent:
histogram_sum(sum by (route) (rate(api_request_duration_seconds{job="api"}[5m])))
/
histogram_count(sum by (route) (rate(api_request_duration_seconds{job="api"}[5m])))
```

Avoid running native histogram expressions on metrics that **only emit classic bucket series**. Inspect actual data first, as sharing the same base name does not guarantee native samples.

**Trade-offs:** higher native histogram resolution still costs storage and CPU; support across libraries/collectors/backends can vary. Classic histograms fit better when the stack does not yet support native, when exact fixed SLO buckets are required, or when compatibility with existing tools is needed.

## 7. Summary: "Application Precomputes Quantiles for a Fixed Scope"

**Summary** also receives multiple observations and always exposes `_sum` and `_count` series. Depending on the library, it can also precompute **quantiles** (such as median, p95, p99) client-side over a **preconfigured time window**:

```text
# TYPE api_request_duration_seconds summary
api_request_duration_seconds{instance="api-1:8080",quantile="0.5"} 0.12
api_request_duration_seconds{instance="api-1:8080",quantile="0.95"} 0.42
api_request_duration_seconds{instance="api-1:8080",quantile="0.99"} 0.78
api_request_duration_seconds_sum{instance="api-1:8080"} 311.5
api_request_duration_seconds_count{instance="api-1:8080"} 1800
```

The `quantile="0.95"` value is p95 already calculated by **one instance** using the client's window and algorithm. Do not use `rate()` on quantile series; values can move up or down depending on recent distributions. The `_sum` and `_count` series are cumulative quantities that can compute **mean** or **throughput** similarly to classic histograms (for non-negative observations).

**Biggest limitation:** quantiles computed per instance **cannot be summed, averaged, or have a p95 taken of p95s** to obtain a service-wide p95.

Example:

```promql
# Semantically wrong: averaging replica p95s is not system-wide p95
avg(api_request_duration_seconds{quantile="0.95",job="api"})

# Valid: compute job-wide mean from summary sum/count
sum(rate(api_request_duration_seconds_sum{job="api"}[5m]))
/
sum(rate(api_request_duration_seconds_count{job="api"}[5m]))
```

A Summary can make sense when you **only care about local quantiles of a single process**, accept preconfigured windows and quantiles, and client quantile computation cost is acceptable. However, if you want to change windows in PromQL, compute job/cluster-wide p95, or analyze threshold SLOs, **Histograms are usually better suited**.

Some libraries (for instance, common versions of the Python client) export **Summaries without `quantile` series**, providing only `_sum` and `_count`. Do not assume declaring a Summary lets PromQL read p95: inspect the actual exposition.

## 8. Comparing Histogram and Summary When Needing p95 or SLOs

| Criterion | Native Histogram | Classic Histogram | Summary with Quantiles |
| --- | --- | --- | --- |
| Where are quantiles computed? | PromQL from histogram samples | PromQL from bucket series | Precomputed by client |
| Properly merge source data across instances? | Can merge histograms then **estimate quantiles** | Can merge buckets then **estimate quantiles** | Cannot merge precomputed quantiles |
| Switch p90 to p99 in PromQL | Yes | Yes | No, unless client already configured p99 |
| Switch 5m window to 30m | Yes | Yes | Not for quantiles computed on fixed client windows |
| Ratio ≤ SLO threshold | Can estimate from distribution | Exact per cumulative bucket if threshold matches | Cannot derive from a few quantiles |
| Multi-bucket series cost | Usually cheaper than classic | Scales with buckets × label combinations | Several series for quantiles + sum/count |
| Support constraints | Must verify entire stack | Broad support | Quantile computation depends on library |

A note on the word **"exact"**: merging histograms across instances is a meaningful sum of **observation counts/distributions**, yet `histogram_quantile()` may still need to **interpolate**, making p95 an estimate. With classic histograms, the ratio ≤ an exact bucket boundary can be computed directly from bucket counters; this is why buckets are chosen around SLOs.

## 9. Example Instrumentation of an API

Suppose an orders API needs to answer three questions simultaneously: "What is the request rate?", "How many requests are currently running?", and "What is the p95 latency per route?". This calls for **three complementary metric types**:

```python
import time
from prometheus_client import Counter, Gauge, Histogram, start_http_server

REQUESTS = Counter(
    "api_http_requests_total",
    "Total completed API requests",
    ["method", "route", "code"],
)

IN_FLIGHT = Gauge(
    "api_http_requests_in_flight",
    "HTTP requests currently in progress",
    ["route"],
)

LATENCY = Histogram(
    "api_request_duration_seconds",
    "Request processing duration in seconds",
    ["method", "route"],
    buckets=(0.1, 0.3, 0.5, 1.0, 2.5),
)

def handle_request(method, route_template, handler):
    # route_template, e.g. "/orders/:id", never real URL "/orders/1234".
    begin = time.perf_counter()
    IN_FLIGHT.labels(route=route_template).inc()
    code = "500"

    try:
        response = handler()
        code = str(response.status_code)
        return response
    finally:
        LATENCY.labels(method=method, route=route_template).observe(
            time.perf_counter() - begin
        )
        REQUESTS.labels(method=method, route=route_template, code=code).inc()
        IN_FLIGHT.labels(route=route_template).dec()

# Call once at startup to expose /metrics on port 8000.
start_http_server(8000)
```

This code illustrates instrumentation for a single Python process. In a real application, call `handle_request` from your middleware/router, pass a stable `route_template`, and handle request status properly including errors raised by the handler. The library's endpoint on port 8000 is where Prometheus scrapes; configure targets and networking appropriately for your deployment environment.

- Each completed request → increment **Counter** once.
- While executing the handler → **Gauge** increments on entry, decrements in `finally`.
- Each completed request → call `observe(seconds)` on **Histogram** to update the distribution.
- The `code` label is placed only on Counter for error analysis; if separate latency for 5xx is needed, a status label can be added to Histogram after evaluating cardinality impact.

Minimal scrape configuration example:

```yaml
scrape_configs:
  - job_name: orders-api
    scrape_interval: 15s
    static_configs:
      - targets: ["orders-api:8000"]
```

Note for APIs with multiple processes/workers: exporting metrics from multiple processes requires multiprocess support or an exporter architecture matching your client library; do not blindly run the same `start_http_server()` on one port across all workers.

## 10. Connecting Metric Selection to PromQL, Recording, and Alerting Rules

### Grafana Dashboard for an API Service

| Panel / Objective | Metric and Query |
| --- | --- |
| Requests/second | `sum(rate(api_http_requests_total{job="orders-api"}[5m]))` |
| 5xx error ratio | `sum(rate(api_http_requests_total{code=~"5.."}[5m])) / sum(rate(api_http_requests_total[5m]))` |
| In-flight requests | `sum(api_http_requests_in_flight{job="orders-api"})` |
| p95 latency by route | `histogram_quantile(0.95, sum by (le, route) (rate(api_request_duration_seconds_bucket{job="orders-api"}[5m])))` |
| Ratio meeting ≤ 300 ms | `sum(rate(api_request_duration_seconds_bucket{le="0.3",job="orders-api"}[5m])) / sum(rate(api_request_duration_seconds_count{job="orders-api"}[5m]))` |

Ratio divisions must watch for **zero denominators or missing samples**; depending on the query, results may be non-finite or absent. Dashboards should not display "0% errors" when there is **actually no traffic**. Low-request systems need longer windows or minimum traffic thresholds on alerts.

### Recording Rules to Reuse Results

```yaml
groups:
  - name: orders-api-derived
    interval: 30s
    rules:
      - record: job:api_http_requests:rate5m
        expr: sum by (job) (rate(api_http_requests_total[5m]))

      - record: job_route:api_latency_seconds:p95_5m
        expr: |
          histogram_quantile(
            0.95,
            sum by (job, route, le) (
              rate(api_request_duration_seconds_bucket[5m])
            )
          )
```

A recording rule writes **new result series** from PromQL and can reduce dashboard query cost when the same expression is evaluated often. However, it **does not reduce the number of original series** scraped/stored; to lower TSDB load, design labels and histogram buckets cleanly at the source.

### Alerting Rules Matching Measurement Semantics

```yaml
groups:
  - name: orders-api-alerts
    rules:
      - alert: OrdersApiHighErrorRatio
        expr: |
          (
            sum by (job) (rate(api_http_requests_total{code=~"5.."}[5m]))
            /
            sum by (job) (rate(api_http_requests_total[5m]))
          ) > 0.05
          and on (job)
          sum by (job) (rate(api_http_requests_total[5m])) > 1
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High 5xx error ratio for job {{ $labels.job }}"

      - alert: OrdersApiQueueBacklog
        expr: queue_messages_ready{job="orders-api"} > 500
        for: 15m
        labels:
          severity: warning
```

Here the error alert uses **Counter rate** with a minimum traffic requirement, while the backlog alert uses a **Gauge value** sustained across `for`. These rules are learning examples; tune thresholds to real SLOs and load, load the file via `rule_files`, and configure Alertmanager if notifications are needed.

## 11. Labels, Cardinality, and the Cost of Each Choice

Every metric type uses **metric name + label set** as series identity. Every new value of `route`, `method`, `code`, or `instance` can create an additional series. Classic histograms also multiply series across buckets.

Example API with 20 templated routes, 3 methods, 5 HTTP status classes, and 8 instances:

```text
Counter with all 4 dimensions:
20 routes × 3 methods × 5 status codes × 8 instances = 2,400 max series

Classic Histogram with route, method, instance (without code),
5 finite buckets + +Inf bucket + _sum + _count = 8 series per combination:
20 routes × 3 methods × 8 instances × 8 = 3,840 max series
```

This is an **estimate based on the product of possible values**, not a guaranteed measurement of a real system. If the histogram also adds `code`, theoretical series could grow 5x. With native histograms, buckets do not need separate series per `le`, though per-sample cost depends on bucket count and resolution.

**Safe label design:** use `route="/orders/:id"` instead of `route="/orders/1387284"`; use `code`/error classes and `method` only when actually queried; avoid `request_id`, `user_id`, `session_id`, `trace_id`, full URLs with query strings, or raw error message text as label values. Put granular request details in **logs/traces**, leaving metrics for aggregate analysis.

```promql
# Monitor series count currently in Prometheus TSDB head
prometheus_tsdb_head_series

# Samples scraped from each target
scrape_samples_scraped

# Samples after metric relabeling
scrape_samples_post_metric_relabeling
```

Dropping metrics via `metric_relabel_configs` reduces stored series, yet **does not reduce the volume generated by the exporter and received by Prometheus over HTTP during that scrape**. Do not rely on metric relabeling as the default fix for excessive cardinality; fixing instrumentation at the source is far more effective.

## 12. Mistakes That Produce Wrong Results Even When PromQL Succeeds

| Mistake | Why It Is Wrong | Proper Approach |
| --- | --- | --- |
| Using Counter for in-flight requests | Value must drop when requests finish | Gauge with balanced `inc/dec` |
| Using Gauge for cumulative requests then running `rate()` | Lacks clear counter/reset semantics | Counter, then `rate()`/`increase()` |
| Using Histogram for waiting jobs | Need current state, not observation distribution | Gauge for queue depth |
| Putting `request_id` in labels | Every request spawns new series | Remove dynamic IDs; use logs/traces |
| Computing cluster p95 via `avg(summary{quantile="0.95"})` | Quantiles of groups cannot be summed/averaged | Histogram, merge buckets/distribution then compute quantile |
| Using `avg(latency)` to read p95 | Mean is not the 95th percentile | `histogram_quantile()` |
| Using `sum(counter)` as requests/second | Counter is cumulative total since reset | `sum(rate(counter[5m]))` |
| Using `rate(sum(counter))` | Can lose per-instance reset information | `sum(rate(counter[5m]))` |
| Using `le="0.5"` bucket to report SLO ≤ 300 ms | 0.5 s threshold does not represent 0.3 s | Create `le="0.3"` bucket during instrumentation |
| Using `rate()` on Summary quantiles | Quantiles are pre-estimated values, not counters | Read directly or switch to Histogram |
| Treating empty query results as 0 | Series may not exist yet or be stale | Check `up`, `absent()`, window, labels |
| Running native histogram queries on classic histograms | Data formats differ | Use `_bucket` + `le` for classic; base name for native |

### Distinguishing "No Requests," "Missing Metric," and "Scrape Error"

`api_http_requests_total{code="500"}` may **not appear yet** if there have been no error requests, depending on library/label pre-initialization. In that case, queries may return **no series** instead of 0. Conversely, `up=0` indicates Prometheus failed to scrape the target; it does not mean the application's request count is 0.

To build reliable dashboards and alerts, proactively initialize bounded label combinations to 0 when sensible, monitor `up`, and apply `absent()`/`absent_over_time()` for missing-metric scenarios. Never blindly apply a command to "replace every null with 0."

## 13. Practice Self-Check

**Scenario A – Queue System**

Requirement: track completed jobs per minute, pending jobs, and p99 job execution duration. Choose the metrics.

**Suggested answer:** `jobs_completed_total` using Counter and querying `increase(jobs_completed_total[1m])` or `rate(...[5m]) * 60`; `queue_jobs_ready` using Gauge; `job_duration_seconds` using Histogram with wide enough coverage to estimate p99. If needing p99 across multiple workers, choose Histogram rather than a Summary with local quantiles.

**Scenario B – Payment API SLO**

Requirement: at least 99% of requests finish within 250 ms, evaluated over 30 minutes. What decision is required before instrumentation?

**Suggested answer:** if using a classic Histogram, choose boundary `le="0.25"` (in seconds). Then use `sum(rate(duration_bucket{le="0.25"}[30m])) / sum(rate(duration_count[30m]))` with exact metric name and label filters. With a native histogram, estimate the ratio from the distribution; accuracy depends on resolution. You cannot reliably derive the ratio ≤ 250 ms from a Summary's precomputed p99 alone.

**Scenario C – Multiple Replicas**

Requirement: each replica has an error counter, and replica A just restarted. Which query measures total errors/second more accurately?

```promql
# Option 1
sum(rate(api_errors_total[5m]))

# Option 2
rate((sum(api_errors_total))[5m:])
```

**Answer:** Option 1. `rate()` handles resets per series before aggregation; Option 2 can distort the rate because summing counters hides resets.

**Scenario D – Metric Present Yet Data Is Stale**

Requirement: queue Gauge still reads 200, yet the target has not been scraped for 10 minutes. Can we conclude the queue is still at 200?

**Answer:** No. Old samples may no longer even appear in instant queries due to staleness/lookback. To know system status, check `up`, `scrape_duration_seconds`, metric presence, and related business metrics; old numbers do not prove current state.

## 14. Final Checklist Before Promoting Metrics to Production

1. **What quantity is it?** Cumulative, current state, or a distribution of observations?
2. **How does it rise/fall?** Counters must have cumulative increase and reset semantics; Gauges can decrease.
3. **What will PromQL ask?** Rate, increase, mean, p95, ratio below threshold, or current value?
4. **Need multi-instance aggregation?** If cluster-wide quantiles are needed, prefer Histograms; do not merge Summary quantiles.
5. **Which SLO thresholds matter?** Classic Histograms must have buckets at measured thresholds; Native Histograms need suitable resolution.
6. **Are labels stable?** Estimate label combinations and histogram series; avoid dynamic IDs.
7. **Does infrastructure support the chosen type?** Check Prometheus version, client library, exporter/collector, remote storage, and Grafana, especially for native histograms.
8. **Distinguished missing data from 0?** Dashboards and alerts must account for scrape errors, missing samples, and low sample counts.
9. **Verified with real data?** Read `/metrics`, check `up`, run PromQL, review recording/alerting rules, and observe cardinality in TSDB.

If two different monitoring questions require two different semantics, **use multiple complementary metrics**. For an API, Counter for throughput/error rate, Gauge for in-flight requests, and Histogram for latency is a common, well-justified combination.

### Official References

- [Prometheus – Metric types](https://prometheus.io/docs/concepts/metric_types/)
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus – PromQL functions](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Metric and label naming](https://prometheus.io/docs/practices/naming/)
- [Prometheus – Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
