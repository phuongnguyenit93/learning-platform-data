# A Time Series Is Identified by Metric Name and Label Set

## 1. Why Does Time Series Identity Matter?

Prometheus collects monitoring data as **time series**: multiple measurements of **the same quantity in the same context** at different points in time. The core principle of the Prometheus data model is:

> **A time series is uniquely identified by its metric name and its complete set of labels.** The sample value and sampling timestamp do not participate in identifying the series.

This rule governs how Prometheus stores data in TSDB, how PromQL filters and aggregates metrics, and the RAM/disk cost in production. It also explains why a label containing `user_id` or `request_id` can cause the system's series count to grow rapidly.

In the Prometheus operations module, learners apply this identification rule across every stage: application instrumentation, scraping and service discovery, relabeling, metric design, PromQL querying, recording/alerting rules, TSDB storage, and Grafana dashboards.

## 2. Anatomy of a Series: Metric Name + Labels + Samples

Consider a sample collected from an API:

```text
http_requests_total{job="api",instance="api-1:8080",method="GET",route="/orders/:id",code="200"} 125
```

It consists of:

| Component | Value in Example | Meaning |
| --- | --- | --- |
| **Metric name** | `http_requests_total` | Number of HTTP requests processed; the `_total` suffix is conventionally used for counters |
| **Labels** | `job="api"`, `instance="api-1:8080"`, `method="GET"`, `route="/orders/:id"`, `code="200"` | Dimensional attributes that pinpoint the exact series |
| **Sample value** | `125` | Counter value at the time of sampling |
| **Timestamp** | Assigned by Prometheus upon scrape, if the source does not provide a timestamp | Point in time of the sample on the timeline |

Conceptual notation:

```text
Series ID = (metric_name, {label_name_1=label_value_1, ..., label_name_n=label_value_n})
Sample    = (timestamp, value)

Time series = Series ID + samples over time
```

**A label set is a set of key/value pairs; the order in which labels are written does not create a new identity.** The two series below are **one** series because the metric name and all labels are identical:

```promql
http_requests_total{instance="api-1:8080",job="api",method="GET"}
http_requests_total{method="GET",job="api",instance="api-1:8080"}
```

Conversely, merely **changing one label's value**, **adding a label**, **removing a label**, or **renaming the metric** results in a different series:

```text
# Series A
http_requests_total{job="api",instance="api-1:8080",method="GET"} 125

# Series B: different instance
http_requests_total{job="api",instance="api-2:8080",method="GET"} 87

# Series C: different method
http_requests_total{job="api",instance="api-1:8080",method="POST"} 14

# Series D: added environment label, also a different series from A
http_requests_total{job="api",instance="api-1:8080",method="GET",environment="production"} 125
```

The fact that A and D share the same value `125` does **not** make them the same series. Label keys and label values determine identity, whereas numeric values are only measurements.

### Two Timestamps Do Not Create Two Series

Suppose Prometheus scrapes instance 1 every 15 seconds:

| Timestamp | Metric + labels | Value |
| --- | --- | ---: |
| 10:00:00 | `http_requests_total{job="api",instance="api-1:8080",method="GET"}` | 125 |
| 10:00:15 | *Same name and label set* | 131 |
| 10:00:30 | *Same name and label set* | 140 |
| 10:00:45 | *Same name and label set* | 145 |

This is **one series with four samples**, not four series. Adding a second instance with `instance="api-2:8080"` creates a **second series**, even if it is also sampled at the four timestamps above.

```mermaid
flowchart TB
    A["Metric name<br/>http_requests_total"] --> C["Series A<br/>instance=api-1"]
    B["Context labels<br/>job, instance, method…"] --> C
    A --> D["Series B<br/>instance=api-2"]
    B --> D
    C --> E["10:00 → 125<br/>10:00:15 → 131<br/>10:00:30 → 140"]
    D --> F["10:00 → 87<br/>10:00:15 → 90<br/>10:00:30 → 98"]
```

In the diagram, each series box has a **fixed identity** and multiple data points. A series' lifecycle can span many scrapes until the data source or label set changes, disappears, or the data is deleted according to retention policy.

## 3. Metric Names Describe What Is Measured; Labels Describe Context

A metric name should express **what is being measured and in what unit**; labels express **where it is being measured, for which request type, or which group it belongs to**. For example:

| Metric | Example Labels | Question Answered |
| --- | --- | --- |
| `http_requests_total` | `method`, `route`, `code` | How many HTTP requests have occurred by method, route, and response code? |
| `http_request_duration_seconds` | `method`, `route` | How is HTTP request processing duration in seconds distributed? |
| `process_resident_memory_bytes` | `job`, `instance` | How much resident memory is the process using? |
| `queue_messages_ready` | `queue`, `environment` | How many messages are currently waiting in each queue? |

Labels have a name and a value, such as `route="/orders/:id"`. Naming conventions use lowercase and underscores; standard label names usually follow `[a-zA-Z_][a-zA-Z0-9_]*`, and label values are strings. Names starting with `__` are reserved by Prometheus for internal purposes, such as metadata for service discovery; do not use them as regular business labels.

### `__name__` Is the Special Representation of the Metric Name

In PromQL, a metric name can be referenced as a special label named `__name__`:

```promql
http_requests_total{job="api"}

# Equivalent selector
{__name__="http_requests_total",job="api"}
```

This is a way of querying by metric name; it does **not** mean an application should expose a business label named `__name__`. The metric name remains a distinct identifying component conceptually. Thanks to `__name__`, PromQL can also match multiple metric names via regex when truly needed:

```promql
{__name__=~"http_requests_total|http_request_duration_seconds_count",job="api"}
```

However, operational queries should normally specify concrete metrics for readability and to avoid scanning too many series.

### Where Do `job` and `instance` Come From?

An application typically exposes:

```text
http_requests_total{method="GET",route="/orders/:id",code="200"} 125
```

After scraping, Prometheus typically appends target labels, for example:

```text
http_requests_total{job="api",instance="api-1:8080",method="GET",route="/orders/:id",code="200"} 125
```

`job` usually represents the target group configured by `job_name`; `instance` usually represents the scrape address of a target, unless relabeling sets a different value. They become **part of the series identity**, even though they do not necessarily appear in the initial `/metrics` payload. Other labels such as `cluster`, `namespace`, and `environment` can also be added via discovery and relabeling.

This is especially important when the same metric is scraped from multiple replicas: without distinguishing labels, data from different sources can collide in the storage/query system.

## 4. Samples and Metric Types Differ from Series Identity

Series **identity** and **value semantics** are two separate concerns. Counters, gauges, and histograms have different interpretations, yet they all use the metric name and label set to identify each series.

| Metric Type | Value Property | Typical Analysis |
| --- | --- | --- |
| **Counter** | Cumulative increase; may reset when the process restarts | `rate()`, `increase()` |
| **Gauge** | Can increase or decrease depending on state | Direct reading, `avg_over_time()`, `max_over_time()` |
| **Classic histogram** | Exposes `_bucket`, `_sum`, `_count` series; `le` defines bucket upper bound | `histogram_quantile()` over bucket rates |
| **Native histogram** | Can store a histogram distribution within a single native histogram sample of a series | Histogram-aware PromQL functions such as `histogram_quantile()`, `histogram_sum()` |
| **Summary** | Exposes `_sum`, `_count` and optionally quantiles labeled with `quantile` | Track cumulative count/sum, read client-computed quantiles; do not sum quantiles directly across instances |

### Classic Histogram Example

Suppose an endpoint exposes processing duration across buckets:

```text
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/orders",le="0.1"} 120
http_request_duration_seconds_bucket{route="/orders",le="0.5"} 195
http_request_duration_seconds_bucket{route="/orders",le="1"} 198
http_request_duration_seconds_bucket{route="/orders",le="+Inf"} 200
http_request_duration_seconds_sum{route="/orders"} 34.6
http_request_duration_seconds_count{route="/orders"} 200
```

With a **classic histogram**, each `le` value is **a separate series** of the `http_request_duration_seconds_bucket` metric. The `_sum` and `_count` series have **different metric names**, so they are also separate series. Bucket values are **cumulative** observation counts not exceeding the `le` threshold, so the `+Inf` bucket matches the total observation count in `_count`. Choosing too many buckets increases the number of stored series.

Key distinction: a native histogram represents the distribution in a specialized sample type of a single series, whereas a classic histogram represents buckets across multiple float series. Both still follow the metric name + label set identification rule.

### Note on Counter Resets

If `http_requests_total{instance="api-1:8080"}` rises from 500 to 530 and then drops to 10 after a process restart, that **is still the same series identity**, provided the name and labels remain unchanged. A counter reset does not create a new identity. Use `rate()` over a time window with enough samples so Prometheus handles resets; do not compute rate by simply subtracting the first value from the last value.

## 5. Changing Labels Creates New Series and Impacts TSDB

Every new label combination creates a new series. Example of a poor design:

```text
http_requests_total{route="/orders/10001",method="GET"} 1
http_requests_total{route="/orders/10002",method="GET"} 1
http_requests_total{route="/orders/10003",method="GET"} 1
```

Three different URLs create three series, even though they all hit the same HTTP route. As order count grows, the `route` label will keep spawning new series. A better approach:

```text
http_requests_total{route="/orders/:id",method="GET"} 3
```

This is just **one** series for requests sharing the same route and method; in the example, the counter increased three times. To measure per-order activity, use logs, traces, or a business data store rather than attaching order IDs as Prometheus labels.

### Cardinality: Number of Distinct Series

Suppose a metric has the following labels:

| Label | Expected Value Count |
| --- | ---: |
| `method` | 4 |
| `route` | 15 |
| `code` | 5 |
| `instance` | 20 |

In the case where **every combination can occur**, the maximum total series for **this single metric** is:

```text
4 methods × 15 routes × 5 codes × 20 instances = 6,000 series
```

The number above is a **Cartesian-product upper bound**; in practice, only combinations that actually occur and get exported create series. Adding a `user_id` label with 100,000 possible values makes the theoretical explosion huge. Increasing series count increases RAM for head data, index size, WAL writes, TSDB disk usage, remote write traffic, and PromQL execution time.

It is not the **number of label keys** itself that is the main problem: the real danger is the **number of distinct value combinations** and the rate at which new series appear (*churn*). Even if active series count is moderate, continuously creating and retiring series still generates significant load.

**Labels to prefer:** `method`, stable `route` templates, `code` groups or HTTP status codes, `environment`, `region`, `service`; only include them when needed for filtering and aggregation.

**Labels usually to avoid:** `request_id`, `trace_id`, `user_id`, `session_id`, full URLs with dynamic parameters, timestamps, or raw error messages. These values can grow with every request.

A useful design rule: before adding a label, ask **“Do we need to group, filter, or alert on this dimension?”** and **“How many new values can appear in a single day?”**. If a value is nearly unique per event, that label is generally unsuitable for metrics.

## 6. Series Identity Flows Through Instrumentation, Scraping, and Relabeling

The final identity seen by TSDB may differ from the raw output emitted by the application. Basic flow:

```mermaid
flowchart LR
    A["Application / Exporter<br/>Metric name + app labels"] --> B["/metrics"]
    C["Service discovery<br/>Targets + metadata"] --> D["Target relabeling"]
    D --> E["Scrape and attach target labels"]
    B --> E
    E --> F["Metric relabeling"]
    F --> G["TSDB<br/>Series ID + samples"]
    G --> H["PromQL / Rules / Grafana"]
```

Configuration example:

```yaml
scrape_configs:
  - job_name: api
    scrape_interval: 15s
    static_configs:
      - targets: ["api-1:8080", "api-2:8080"]
        labels:
          environment: production
    metric_relabel_configs:
      - source_labels: [__name__]
        regex: 'debug_.*'
        action: drop
```

With two instances, a metric `http_requests_total{route="/orders/:id"}` from each endpoint becomes two distinct series due to the `instance` label. The `environment` label is also part of the final identity. The `debug_.*` group is dropped **after scraping**, so no corresponding series are created in TSDB; however, Prometheus still has to fetch and parse that data from the endpoint.

Distinguish the stages that affect identity:

1. **Instrumentation:** the application names the metric, chooses business labels, and updates sample values.
2. **Service discovery + `relabel_configs`:** determines which targets are scraped and which target labels are kept/modified. Dropping a target here prevents scraping that target.
3. **Scrape + label attachment:** Prometheus attaches target-identifying labels (typically `job` and `instance`), distinguishing data across sources.
4. **`metric_relabel_configs`:** filters or modifies labels/series **after scraping, before TSDB ingestion**. Dropping a label that causes multiple original series to share the same metric name and remaining label set can cause sample collisions and ingestion errors; choose an appropriate filtering/label design strategy.
5. **TSDB:** stores samples for each series identity; PromQL uses metric names and label matchers to look them up.

**Note:** relabeling does not perform **aggregation** across series. Removing a distinguishing label between two samples does not sum their values. To aggregate, use PromQL `sum by (...)` or perform semantically valid aggregation at the source.

## 7. PromQL Queries Based on Identity and Labels

PromQL selects series using metric names and **label matchers**, then optionally transforms or aggregates the series set. Examples:

```promql
# Select all series with this metric name
http_requests_total

# Only series for job api, method GET
http_requests_total{job="api",method="GET"}

# Filter multiple error codes with a regular expression
http_requests_total{job="api",code=~"5.."}

# Exclude a specific method
http_requests_total{job="api",method!="OPTIONS"}
```

Common matchers are `=`, `!=`, `=~`, and `!~`. Matchers select **series**, not individual request records. Prometheus only knows metric values aggregated at sampling times.

### Keep or Drop Labels When Aggregating?

```promql
# Per-series rate (preserves series labels)
rate(http_requests_total{job="api"}[5m])

# Total requests/second across the entire API (drops breakdown dimensions)
sum(rate(http_requests_total{job="api"}[5m]))

# Requests/second by route and method, aggregating across instances and codes
sum by (route, method) (
  rate(http_requests_total{job="api"}[5m])
)

# Keep remaining labels, drop the instance dimension
sum without (instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

`sum by (route, method)` produces results with labels `route` and `method`, since those are the dimensions to keep. `sum without (instance)` only removes `instance` from grouping, keeping other labels; therefore labels like `code`, `job`, and `environment` may remain. The two expressions do not necessarily yield the same result series structure.

For example, if two instances have average GET request rates in the window of 0.2 and 0.3 requests/second, `sum by (method)(rate(...[5m]))` will return roughly **0.5 requests/second** for `method="GET"` when the label filters and data match. **Query-time aggregation does not remove original series from TSDB**; storage costs still apply to all scraped series.

### Histograms and the `le` Label

To compute p95 from a **classic histogram** across multiple instances, you must preserve the `le` bucket label when summing rates:

```promql
histogram_quantile(
  0.95,
  sum by (le, route) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

If `le` is dropped before calling `histogram_quantile()`, the required bucket structure is lost. With a **native histogram**, `histogram_quantile()` can accept native histogram samples after `rate()` and aggregate without needing an `le` label:

```promql
histogram_quantile(
  0.95,
  sum by (route) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

The native histogram expression only applies when the source actually emits and Prometheus stores a **native histogram** for that metric; the two examples are not mechanically interchangeable.

## 8. Missing Series, Zero Values, and Stale Series

In monitoring, these three states are **not equivalent**:

- **Series exists with value 0:** an observed sample exists and its value is 0.
- **Series does not exist:** the application has not created a metric with that label combination, or the query finds no matching series.
- **Series stopped receiving new samples:** the target is no longer scraped or labels changed; Prometheus uses staleness to avoid treating old data as active.

For instance, an application might only initialize `http_requests_total{code="500"}` upon the first error. Before any error occurs, a query looking for `code="500"` may return **no series**, rather than 0. For counters with finite label sets, you can proactively initialize needed combinations to 0 for clearer dashboards/alerts; do not initialize millions of high-cardinality combinations.

To check collection health, query:

```promql
# One scrape-status series per target
up{job="api"}

# Which targets failed to scrape
up{job="api"} == 0

# Check whether any series exists for this job
absent(up{job="api"})
```

`up=0` indicates the target is present but scraping failed; `absent(up{job="api"})` can detect when **no matching `up` series exists**. In alerting rules, consider duration via `for` and scenarios where targets are removed from service discovery. A business metric series without new samples does not automatically turn into 0.

## 9. Practice: Label Design and Cardinality Control

Suppose a team wants to monitor a sales API by method, route, HTTP status code, instance, and environment. Recommended design:

```text
http_requests_total{
  method="POST",
  route="/orders",
  code="201",
  job="orders-api",
  instance="orders-1:8080",
  environment="production"
}
```

The block above shows **a series' label structure** for readability; when exposed via an actual exposition endpoint, a complete sample needs a value at the end of the line, for example:

```text
http_requests_total{method="POST",route="/orders",code="201"} 932
```

Labels `job`, `instance`, and `environment` can be added by Prometheus via target configuration.

A practical design workflow:

1. **Choose the quantity and unit:** use `http_requests_total` for request count, `http_request_duration_seconds` for duration.
2. **Choose genuinely needed query dimensions:** templated `route`, `method`, and `code` if you want error and throughput breakdowns by group.
3. **Estimate label combinations:** multiply the maximum possible values across dimensions, including replica/instance count and classic histogram buckets.
4. **Control variable values:** do not put object IDs, traces, or full URLs into labels; use logs/traces to look up individual requests.
5. **Use PromQL to aggregate:** e.g., `sum by (route) (rate(http_requests_total[5m]))`, turning it into a recording rule if dashboards query it repeatedly.
6. **Measure after rollout:** compare series count, scraped sample count, and series creation rate to spot deviations from the design.

Several useful Prometheus self-monitoring queries:

```promql
# Number of active series managed in the TSDB head
prometheus_tsdb_head_series

# Rate of new series created over time
rate(prometheus_tsdb_head_series_created_total[5m])

# Number of samples read from each target before metric relabeling
scrape_samples_scraped

# Number of samples remaining after metric relabeling
scrape_samples_post_metric_relabeling

# Targets creating many new series in a scrape
scrape_series_added
```

These internal observability metrics help isolate **which target**, **which job**, or **which time** caused load increases. `prometheus_tsdb_*` metrics are only present when the Prometheus server's own metrics are being scraped; `scrape_*` metrics relate to scraped targets. Metric details may vary between versions, so cross-check against your actual system data.

### Common Pitfall When Modifying Labels

Suppose an exporter returns two series:

```text
queue_jobs_total{queue="payments",worker="a"} 10
queue_jobs_total{queue="payments",worker="b"} 20
```

If metric relabeling **drops the `worker` label**, both become:

```text
queue_jobs_total{queue="payments"} ...
```

The result can cause **two samples with identical identity at the same timestamp** and write errors, rather than the desired value `30`. The right solution is to keep the `worker` label at ingestion and aggregate using:

```promql
sum by (queue) (queue_jobs_total{queue="payments"})
```

If you truly need to reduce cardinality before ingestion, change the metric generated at the application/exporter or redesign how data is grouped; do not rely on dropping distinguishing labels to automatically sum values.

## 10. Quick Check Exercise

Consider the following samples, assuming all are stored by Prometheus at the same timestamp with no other hidden labels:

```text
A: http_requests_total{job="api",instance="a",method="GET"} 100
B: http_requests_total{method="GET",instance="a",job="api"} 100
C: http_requests_total{job="api",instance="b",method="GET"} 80
D: http_requests_total{job="api",instance="a",method="POST"} 20
```

**Question 1:** How many distinct series identities are there?

**Answer:** Three. A and B share the same metric name and label set, only differing in label order. If both A and B were actually ingested as **two samples at the same timestamp** for the same series, that would be duplicate data to handle, not two independent series. C and D differ in `instance` and `method`, respectively.

**Question 2:** If 15 seconds later, A has value 110 while its name and labels stay the same, does the total number of series increase?

**Answer:** No. The new value is simply the next sample of the same series A.

**Question 3:** To get the GET request rate across both instances and remove the `instance` dimension from the result, which expression should be used?

```promql
sum by (job, method) (
  rate(http_requests_total{job="api",method="GET"}[5m])
)
```

This expression computes `rate()` per counter series before summing, handling counter resets at the instance level. Enough samples must exist within the 5-minute window to compute a rate; the single values in the prompt alone are not enough to compute a numerical result.

## 11. Operational Takeaways

- **Series identity = metric name + complete label set**; timestamps and values only form samples of that series.
- `job`, `instance`, and labels from relabeling are also part of the final identity in TSDB.
- **Adding/changing labels creates new series**; high-cardinality labels and series churn make Prometheus resource-intensive.
- **A counter reset does not change the series** if name and labels stay unchanged. Avoid summing raw counter values across multiple instances to derive requests/sec; apply `rate()` before `sum()`.
- **PromQL aggregates series in query results**, rather than merging the underlying stored series. Metric relabeling can filter samples but does not replace aggregation.
- **Absence of a series differs from a value of 0**; when designing dashboards, recording rules, and alerting rules, distinguish scrape failures, missing data, and zero measurements.
