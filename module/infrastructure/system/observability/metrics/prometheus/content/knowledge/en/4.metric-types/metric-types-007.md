# Distinguishing Counter/Gauge Semantics from Data Types in PromQL

## 1. Why Must We Distinguish Three Conceptual Layers?

A common mistake when learning Prometheus is assuming that **Counter** and **Gauge** are two PromQL data types, like integers and strings in a programming language. In reality, Counter/Gauge primarily describe **the meaning and variation rule of a metric**. PromQL has its own type system to represent **expression results**; in addition, samples can carry **float values or native histogram values**. These three layers are related, yet do not replace one another.

This lesson belongs to the **Metric Types** chapter of module `OBSERVABILITY_METRICS_PROMETHEUS`. Understanding the three layers helps operate a time-series metrics pipeline: accurate instrumentation/exporters, proper scraping and service discovery, label design with controllable cardinality, correct PromQL, meaningful recording/alerting rules, and Grafana dashboards that do not lead to wrong conclusions. Understanding data types also helps diagnose slow queries, empty results, and differences between classic and native histograms in TSDB.

After this lesson, you will be able to:

- Point out that **Counter/Gauge are metric semantics**, whereas **instant vector/range vector/scalar/string** are PromQL expression types.
- Distinguish PromQL expression types from **sample value types: float or native histogram**.
- Explain why `rate(gauge[5m])` is often *syntactically valid yet semantically wrong*.
- Detect expression type errors, vector matching errors, and function usage incompatible with metric semantics.
- Choose the right PromQL functions for Counters, Gauges, and histograms; organize queries into dashboards, recording rules, and alerting rules.

## 2. Map of the Three Type and Semantic Layers

| Layer | Question Answered | Typical Possibilities | What Determines It? |
| --- | --- | --- | --- |
| **Metric semantics** | What does the value represent and how does it change? | Counter, Gauge; Histogram/Summary are metric families for distributions | How it is **instrumented** in the app/exporter and the nature of the quantity |
| **Sample value type** | What kind of data does one observation at a point in time hold? | Float sample; native histogram sample | Data ingested/stored/queried in Prometheus |
| **PromQL expression type** | What structure does an expression return? | Instant vector, range vector, scalar, string | PromQL selector syntax, functions, and operators |

Example using the same Counter:

~~~text
Metric name: http_requests_total
Labels:      {service="checkout", instance="api-1:8080"}
Semantic:    counter (cumulative requests)
Samples:     (t1, 120.0), (t2, 135.0), (t3, 151.0)  [float samples]

PromQL expression                          Expression type
----------------------------------------------------------------
http_requests_total                        instant vector
http_requests_total[5m]                    range vector
rate(http_requests_total[5m])              instant vector
sum(rate(http_requests_total[5m]))         instant vector
scalar(sum(rate(http_requests_total[5m]))) scalar (if there is only one float element)
~~~

**Core point:** applying `rate()` does not "convert the metric type in application memory from Counter to Gauge"; it **produces a query result** representing a rate (a quantity that can go up/down), while the source metric remains a Counter. The result of `rate(...)` on a float Counter is an **instant vector containing float samples**, not a PromQL type named `gauge`.

~~~mermaid
flowchart TD
    A["Application / exporter: Counter, Gauge, Histogram, Summary"] --> B["/metrics and TYPE metadata"]
    B --> C["Prometheus scrape and TSDB: series + samples"]
    C --> D{"Sample value format"}
    D --> E["Float sample"]
    D --> F["Native histogram sample"]
    E --> G["PromQL: instant vector / range vector / scalar"]
    F --> G
    G --> H["Recording rules / Grafana / alerting rules"]
    H --> I["Prometheus sends alerts to Alertmanager"]
~~~

## 3. Counter and Gauge: Semantics, Not Expression Types

### 3.1. Counter: Cumulative Increase, Can Reset

A Counter usually starts at 0 and increases with events or non-negative amounts. It can reset when the process restarts or when the data source is reinitialized:

~~~text
# HELP http_requests_total Total HTTP requests.
# TYPE http_requests_total counter
http_requests_total{service="checkout",result="success"} 150
http_requests_total{service="checkout",result="error"} 7
~~~

A Counter series can be scraped into samples:

| Timestamp | Value | Interpretation |
| --- | ---: | --- |
| 00:00:00 | 100 | Cumulative total since the last initialization |
| 00:00:15 | 110 | 10 more events |
| 00:00:30 | 123 | 13 more events |
| 00:00:45 | 4 | Sign of reset |
| 00:01:00 | 10 | 6 more events after reset |

Do not take `10 - 100` to calculate event count or rate across a reset. The functions `rate()`, `increase()`, `irate()`, and `resets()` handle observed drops. However, if a Counter resets and climbs past its previous value between two scrapes, the system may fail to detect the reset. Therefore `increase()` is an **estimate from observed data**, not an exact ledger.

### 3.2. Gauge: Can Rise or Fall Naturally

A Gauge measures **current state** or a quantity varying in both directions: open connections, memory usage, temperature, queue depth:

~~~text
# HELP queue_depth Number of jobs currently waiting.
# TYPE queue_depth gauge
queue_depth{service="checkout"} 18
~~~

Samples `18 → 12 → 21 → 5` are completely normal for a Gauge; dropping from `21` to `5` is **not a Counter reset**. You can query the current level, min/max/average over a window, or change and trend.

### 3.3. Why Are Name and TYPE Not Enough for "Type Checking"?

Exposition format can include `# TYPE ... counter` or `# TYPE ... gauge` lines to describe a metric. Client libraries also enforce proper update operations, and Counter names usually end with `_total`. However, for **ordinary float time series**, PromQL largely **does not strictly enforce Counter/Gauge semantics when executing expressions**. It sees float samples and the syntactic shape of arguments.

Consequently:

- `rate(queue_depth[5m])` can be accepted by the parser/type checker because `queue_depth[5m]` is a **range vector**; yet treating drops as Counter resets distorts the result. Do not use `rate()` on a float Gauge to infer rate of change.
- `avg_over_time(http_requests_total[5m])` is usually type-valid and returns a result, but "average cumulative total since process startup" rarely answers an operational question about traffic.
- `delta(http_requests_total[5m])` can also run, yet does not accurately compute the increase when a Counter resets.
- `rate(http_requests_total)` is an **expression type error**: the function requires a range vector, while a selector without `[5m]` is an instant vector.

A TYPE metadata field helps query authors and tooling understand intent; that a PromQL query "executes successfully" **does not prove** the query is semantically valid.

## 4. PromQL Expression Data Types

PromQL has **four expression types**:

| Type | Content | Example Expression | What Is It Used For? |
| --- | --- | --- | --- |
| **Instant vector** | Set of series, one sample per series at evaluation time | `up`; `rate(http_requests_total[5m])` | Displaying state/rate at a point in time, input to many operators and alerting |
| **Range vector** | Set of series, multiple samples per series over a window | `http_requests_total[5m]`; `queue_depth[10m]` | Input to time-window functions like `rate()`, `max_over_time()` |
| **Scalar** | Single float value, no labels | `42`; `1 + 2`; `scalar(vector(7))` | Thresholds, multipliers, a special single aggregate value |
| **String** | String value, rarely/not used in normal PromQL | String literals in supported contexts | Not a text metric type for dashboards |

### 4.1. Instant Vector and Range Vector

Example of a target scraped by Prometheus:

~~~promql
# Instant vector: selects the sample near evaluation time for each series
up{job="prometheus"}

# Range vector: all matching samples within a 5-minute window for each series
up{job="prometheus"}[5m]
~~~

The type is determined by **selector syntax** (`[...]` produces a range vector) and applied functions, not whether the source metric is a Counter or Gauge:

~~~promql
# Both are instant vectors, though source semantics differ
http_requests_total
queue_depth

# Both are range vectors, whether the source is Counter or Gauge
http_requests_total[5m]
queue_depth[5m]
~~~

A range vector is merely **a structure holding sample history**; by itself it is not a "Counter." A `rate(...)` expression takes a range vector and returns an **instant vector**, and `avg_over_time(...)` also takes a range vector and returns an instant vector.

### 4.2. Scalar Does Not Equal Gauge

~~~promql
# Scalar: a number with no labels
0.05

# Instant vector: a synthetic series with no labels
vector(0.05)

# Instant vector: total system-wide traffic at evaluation time
sum(rate(http_requests_total[5m]))
~~~

A common misconception is thinking `sum(...)` returns a scalar; it **still returns an instant vector** even when the result has only one series. The `scalar(v)` function only converts an instant vector with **exactly one float element** to a scalar; otherwise it returns `NaN`. Counter/Gauge does not dictate this distinction.

### 4.3. PromQL Functions Enforce Structural Type Constraints

Examples:

~~~promql
# Valid argument type: rate needs a range vector
rate(http_requests_total[5m])

# Valid argument type: sum takes an instant vector
sum(rate(http_requests_total[5m]))

# Valid types: comparing an instant vector with a scalar
queue_depth > 50

# Valid types: using max_over_time with a Gauge range vector
max_over_time(queue_depth[10m])
~~~

Expressions with type errors:

~~~text
rate(http_requests_total)
  -> TYPE ERROR: rate() expects a range vector, got an instant vector.

sum(http_requests_total[5m])
  -> TYPE ERROR: sum() expects an instant vector, got a range vector.

rate(5)
  -> TYPE ERROR: rate() expects a range vector, got a scalar.
~~~

Query validation involves **two sequential questions**: (1) Does the input structure match the type expected by the function? (2) Does the represented quantity match the math/semantics of the function? Answering the first is not enough to guarantee the second.

### 4.4. Instant Query, Range Query, and Range Vector Are Distinct Concepts

An **instant query** evaluates an expression at **a single point in time**. A **range query** evaluates the same expression repeatedly across multiple timestamps (`step` intervals), typically returning data for time-series graphs. Meanwhile, a **range vector** is an **intermediate expression type** retrieving samples over a window during *a single evaluation*.

For example, a `/api/v1/query_range` request running:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

At **each step**, `rate(...)` returns an instant vector; the HTTP API arranges results over time into **matrix** data (`resultType: "matrix"`). That **does not turn** the expression `sum(rate(...))` into a range vector type in the PromQL language.

## 5. Sample Value Types: Float and Native Histogram

A time series consists of a metric name, labels, and samples over time. In modern Prometheus, a sample can hold:

- **Float sample:** a floating-point numeric value; a float Counter and a float Gauge **share the same float storage representation**.
- **Native histogram sample:** holds a statistical distribution in one sample: bucket populations, count, sum, and schema/layout info. This is **not** a single float number.

Thus, **instant vector/range vector expression types** can hold float samples or histogram samples; in some scenarios, a vector or series can involve both kinds. Whether an operation works depends on **both the structural type and the sample value type**.

### 5.1. Classic Histograms Still Use Float Series

Example classic histogram for HTTP latency:

~~~text
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{le="0.1",service="checkout"} 200
http_request_duration_seconds_bucket{le="0.5",service="checkout"} 480
http_request_duration_seconds_bucket{le="+Inf",service="checkout"} 500
http_request_duration_seconds_sum{service="checkout"} 83.7
http_request_duration_seconds_count{service="checkout"} 500
~~~

Each `_bucket` and `_count` series consists of **float samples** with Counter semantics. `_sum` also rises if all observations are non-negative (like latency); for observations that can be negative, `_sum` does not necessarily increase monotonically. `le` buckets are cumulative thresholds, so do not sum buckets as disjoint intervals.

Querying p95 by bucket boundaries:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

The **final result** is an instant vector containing **float samples** (estimated p95 duration in seconds). The source metric has TYPE histogram, yet there is no separate "histogram expression type" among the four PromQL types.

### 5.2. Native Histogram: Samples Can Have a "Counter/Gauge Flavor"

Native histograms are a distinct sample format. Unlike float samples, a histogram sample can carry a **counter histogram** or **gauge histogram** semantic flag. A counter histogram describes a cumulative distribution; a gauge histogram can describe a point-in-time distribution or the result of an operation.

For example, `rate()` on a **counter histogram** produces a **gauge histogram** representing the rate of change of distribution components, while the expression's type remains an **instant vector**:

~~~promql
# Only use if this metric actually emits native histograms
rate(http_request_duration_seconds[5m])

# Convert to a scalar-like float value per series: mean duration
histogram_avg(rate(http_request_duration_seconds[5m]))

# p95 via native histogram, aggregatable by service
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

**Note:** the call `rate(http_request_duration_seconds[5m])` above uses a **native histogram**, whereas classic histograms need `_bucket` and the `le` label. Do not apply one syntax to both formats without checking the actual metric.

Functions and operators do not support arbitrary float–histogram mixing. For instance, `histogram_avg()` reads native histogram samples and ignores float samples. Some mismatched operations drop elements from the result accompanied by `info`/`warn` annotations. A window containing **mixed float and native histogram samples** can cause functions like `rate()` to drop that series and warn. Missing series in results due to type incompatibility does not mean the system stopped emitting metrics.

When working with histograms, consider **both dimensions**:

1. **Structural type:** does the function expect an instant vector or a range vector?
2. **Sample format and flavor:** float or histogram; Counter or Gauge within the histogram?

### 5.3. The HTTP API Reflects the Sample Format

For an instant vector holding a **float sample**, the JSON API typically returns:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {"__name__": "up", "job": "prometheus"},
        "value": [1700000000, "1"]
      }
    ]
  }
}
~~~

`value` is a `[Unix timestamp in seconds, float value as string]` array. A native histogram sample can instead be represented via a `histogram` field holding the distribution object in place of `value`. An **HTTP range query** uses `values` or `histograms` respectively; do not assume every returned item has a `value` field or can be parsed as a float. Consult the HTTP API and native histogram documentation for the Prometheus version you operate.

## 6. Choosing PromQL Based on Metric Semantics

| Need | Source Metric | Recommended Function or Expression | What to Avoid |
| --- | --- | --- | --- |
| Requests/second | Counter `http_requests_total` | `rate(http_requests_total[5m])` | `rate()` without `[5m]`; `delta()` across resets |
| Estimated total requests in 10m | Counter | `increase(http_requests_total[10m])` | Treating `increase()` as an exact audit count |
| Detect Counter resets | Counter | `resets(http_requests_total[1h])` | Treating observed resets as exact restart count |
| Pending tasks | Gauge `queue_depth` | `queue_depth` | `rate(queue_depth[5m])` |
| Peak queue depth in 10m | Gauge | `max_over_time(queue_depth[10m])` | `increase(queue_depth[10m])` |
| Average Gauge value | Gauge | `avg_over_time(queue_depth[10m])` | `avg_over_time()` of a Counter to infer req/s |
| Temperature change | Gauge `temperature_celsius` | `delta(temperature_celsius[10m])` | Assuming temperature drops are resets |
| Linear trend of a Gauge | Float Gauge | `deriv(temperature_celsius[10m])` | Using `deriv()` on a Counter with resets |
| Classic histogram p95 | Counter `_bucket` series | `histogram_quantile(0.95, sum by (le, ...)(rate(..._bucket[5m])))` | Dropping the `le` label |
| Native histogram p95 | Counter histogram samples | `histogram_quantile(0.95, sum by (...)(rate(metric[5m])))` | Assuming the metric is float classic buckets |

### 6.1. Two Valid Queries Where Only One Answers the Question

**Goal:** How many requests/second on average did the checkout API process over 5 minutes?

~~~promql
# CORRECT: converts Counter to rate
sum by (service) (
  rate(http_requests_total{service="checkout"}[5m])
)

# SEMANTICALLY WRONG for that goal, though syntactically valid:
sum by (service) (
  avg_over_time(http_requests_total{service="checkout"}[5m])
)
~~~

The second query returns the average of **cumulative totals** in the window, influenced by process start time, instance count, and resets. It does not have units of requests/second.

**Another goal:** How many tasks on average were waiting in the queue over 10 minutes?

~~~promql
# CORRECT: averages the Gauge over the window
avg_over_time(queue_depth{service="checkout"}[10m])

# SEMANTICALLY WRONG: Gauge drops are not Counter resets
rate(queue_depth{service="checkout"}[10m])
~~~

With float samples, PromQL can evaluate `rate()` on a Gauge **without a type-check error**, yet the result can become artificially positive due to how drops are treated. With **gauge histogram samples**, using `rate()` can trigger a warning due to incompatible flavor. Semantic error detection therefore differs between floats and native histograms.

### 6.2. Thresholds and Filters Still Require Understanding Vector Matching

~~~promql
# Comparing each Gauge series against a scalar
queue_depth{service="checkout"} > 100

# Total requests/second by service
sum by (service) (rate(http_requests_total[5m]))
~~~

Comparing an instant vector with a scalar works regardless of whether the metric is a Counter or Gauge. When combining **two vectors**, however, PromQL matches elements by labels; no matching pairs can yield an empty result. When using `on(...)` or `ignoring(...)`, select labels consistently. An empty result from unmatched labels **is not the same** as "the quantity equals 0."

Example error ratio by service from two Counter groups:

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

This divides an **instant vector by an instant vector** already grouped consistently by `service`; the result is a float instant vector reflecting the error ratio. If the denominator is 0 or a series is missing, define clearly how dashboards/alerts handle `NaN`/missing data.

## 7. From Source Metrics to Recording and Alerting Rules

### 7.1. Recording Rules Create New Metrics with Different Meanings

A source Counter can feed a recording rule storing **requests/second**:

~~~yaml
groups:
  - name: checkout-traffic
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

The metric `service:http_requests:rate5m` holds **float samples representing a rate**, which can rise or fall. It is **no longer a cumulative Counter** just because it was derived from a Counter, nor is it a new PromQL expression type. Running `rate(service:http_requests:rate5m[5m])` again to find "requests/second" computes the rate of change of a rate; that does not answer the original requests/second question.

Remember: **the expression type of `sum(rate(...))` is instant vector**, satisfying a recording rule's output requirement. Its resulting unit is requests/second, which must be clear in dashboards and recording rule naming.

### 7.2. Alerting Rules Use an Instant Vector Expression

Suppose we want to alert when there are **more than 20 error requests/second** sustained for 10 minutes:

~~~yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutHighErrorTraffic
        expr: |
          sum by (service) (
            rate(http_requests_total{service="checkout",code=~"5.."}[5m])
          ) > 20
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Checkout has high HTTP 5xx error traffic"
          description: "Check application errors, dependencies, and request rate."
~~~

Prometheus evaluates the expression at rule evaluation intervals and tracks the condition duration via `for`; the alert query result is an instant vector. Alertmanager then handles routing/grouping/notifications. Labels on the alert result should be chosen so they do not spawn unintended extra alerts.

**Distinguish two layers:** `for: 10m` in an alerting rule requires the condition to remain true long enough; `[5m]` in `rate()` is the lookback window to estimate the rate at *each evaluation*. These two durations serve different roles.

### 7.3. Grafana Dashboards Need to Know Output Units

| Panel | Query | Recommended Unit |
| --- | --- | --- |
| Requests/s | `sum(rate(http_requests_total[5m]))` | req/s |
| Queued items | `sum(queue_depth)` | items |
| Peak queue by instance | `max_over_time(queue_depth[10m])` | items |
| Error ratio | `sum(rate(http_requests_total{code=~"5.."}[5m])) / sum(rate(http_requests_total[5m]))` | fraction (0–1) or ×100 to display % |
| p95 request latency | `histogram_quantile(...)` query for classic/native source as appropriate | seconds or milliseconds after unit conversion |

Grafana does not turn a metric into a Counter or Gauge. A panel receives PromQL results and displays values over time with configured units; choosing the wrong query can still produce a pretty chart with the wrong meaning.

## 8. Hands-On Practice with Prometheus

### 8.1. Lab Data Source Setup

You need an accessible Prometheus instance already scraping itself (`up` metric), plus an application or exporter exposing Counter `http_requests_total` and Gauge `queue_depth`. If you do not have one yet, build a simulated app with Python `prometheus_client`:

~~~bash
python -m pip install prometheus-client
~~~

Create `metric_semantics_demo.py` in your lab directory:

~~~python
import time
from prometheus_client import Counter, Gauge, start_http_server

REQUESTS = Counter(
    "demo_http_requests",
    "Number of completed demo requests.",
    ["code"],
)
QUEUE = Gauge(
    "demo_queue_depth",
    "Current items waiting to be processed.",
)

REQUESTS.labels(code="200")
REQUESTS.labels(code="500")

start_http_server(8000)
cycle = 0

while True:
    cycle += 1
    REQUESTS.labels(code="500" if cycle % 10 == 0 else "200").inc()
    QUEUE.set(cycle % 13)  # Value can rise or fall.
    time.sleep(1)
~~~

Run:

~~~bash
python metric_semantics_demo.py
~~~

Check `http://localhost:8000/metrics`. The Counter is named `demo_http_requests_total` because the Python client library appends the `_total` suffix, while the Gauge keeps the name `demo_queue_depth`. These are **metric names**, not PromQL data types.

If Prometheus runs **on the same host**, add this job to your existing `scrape_configs` list:

~~~yaml
scrape_configs:
  - job_name: demo-metric-semantics
    scrape_interval: 5s
    static_configs:
      - targets: ["localhost:8000"]
        labels:
          service: demo
~~~

This example illustrates **one configuration entry**; keep other jobs when merging into a real configuration. When Prometheus runs **in a container**, `localhost` refers to that container; replace the target with a host address or service on the same network reachable from the container. Reload the configuration and inspect `/targets` to confirm the job is `UP`.

### 8.2. Test Expressions and Predict Result Types

| Experiment | Query | Expression Type | What Is Observed |
| --- | --- | --- | --- |
| 1 | `demo_http_requests_total` | Instant vector | Cumulative Counter value per `code` |
| 2 | `demo_queue_depth` | Instant vector | Gauge value, rising or falling |
| 3 | `demo_http_requests_total[1m]` | Range vector | Multiple float samples per series in the last minute |
| 4 | `rate(demo_http_requests_total[1m])` | Instant vector | Rate of increase per `code` |
| 5 | `avg_over_time(demo_queue_depth[1m])` | Instant vector | Average queue value across samples |
| 6 | `rate(demo_queue_depth[1m])` | Instant vector | **Runs without error, yet lacks Counter semantics** |
| 7 | `rate(demo_http_requests_total)` | Invalid | Type error: function requires a range vector |
| 8 | `sum(rate(demo_http_requests_total[1m]))` | Instant vector | Total request rate |
| 9 | `3.14` | Scalar | Single number, not a time series |
| 10 | `vector(3.14)` | Instant vector | One float series with no labels |

These experiments separate **PromQL structural issues** from **statistical interpretation issues**. In dashboards, do not try to fix a semantically wrong query by changing display units.

### 8.3. Observing Counter Resets vs. Gauge Drops

1. Record `demo_http_requests_total` and `demo_queue_depth` while the program runs; wait for enough samples.
2. Watch Gauge `demo_queue_depth` transition `12 → 0` cyclically. This is **not a Counter reset**.
3. Run `resets(demo_http_requests_total[10m])`; stop and restart the Python script to reinitialize the Counter; observe after several scrapes.
4. Compare `rate(demo_http_requests_total[1m])` with `rate(demo_queue_depth[1m])`. Both can return float instant vectors, yet only the first matches the metric's nature.
5. Try `delta(demo_queue_depth[1m])` and `max_over_time(demo_queue_depth[1m])` to observe operations meant for Gauges.

**Expected:** raw Counters can drop after restart; Counter functions handle reset markers in observed samples. Gauge drops carry no reset meaning. If a Counter restarts between two scrapes and already climbs above its prior mark, the reset can be missed. Never equate `resets()` with the exact restart count.

## 9. Common Implementation Errors and Symptoms

| Symptom | Layer to Inspect | Remediation Hint |
| --- | --- | --- |
| `rate(metric)` reports argument error | **Expression type** | Change to `rate(metric[5m])` if metric has Counter semantics |
| Query runs yet traffic/sec makes no sense | **Metric semantics** | Check whether metric is Counter/Gauge, apply `rate()` to the right one |
| `sum(metric[5m])` reports type error | **Expression type** | Use a `*_over_time()` function to turn the range vector into an instant vector first |
| Some series disappear after a histogram operation | **Sample format** | Check float/histogram mixing, function support, and `warn/info` annotations |
| `resets()` stays flat despite app restarts | **Series/scrape behavior** | Check changing instance labels, resets between scrapes, scrape errors |
| Dashboard shows one point while API has many samples | **Instant query vs range query** | Check `query`/`query_range`, step, and display range |
| Error ratio shows unexpected numbers | **Unit/semantics** | Use two Counter rates and proper fraction/% formatting |
| Expression returns an empty vector | **Labels/vector matching** | Check labels, selectors, `on/ignoring`, and series status |
| Query is slow or uses high RAM | **Cardinality/TSDB** | Trim dynamic labels, check series count and samples/query |

### 9.1. Label Design and Cardinality Do Not Depend on PromQL "Type"

Every `metric name + labels` combination is one series; series count grows with label value combinations. For example, 30 instances × 40 routes × 5 status codes creates up to **6,000 series** for a single metric name if all combinations exist. Scraping every 15 seconds can generate up to 24,000 float samples/minute for that series set when all emit continuously, excluding other metrics or overhead.

Whether a metric is a Counter or Gauge **does not reduce** series spawned by dynamic labels like `request_id`, `user_id`, `session_id`, or paths with IDs. Pick labels with bounded value sets; normalize routes in instrumentation, use service discovery/relabeling to attach helpful infrastructure labels, and avoid generating useless series. Recording rules also create additional series; control the labels of aggregated outputs.

## 10. Self-Check Questions

1. `http_requests_total` is instrumented as a Counter. What is the type of `http_requests_total` in PromQL? After `rate(http_requests_total[5m])`, does the expression type change?
2. Why can `rate(queue_depth[5m])` be accepted by PromQL on a float Gauge even though the result is semantically wrong?
3. Does `sum(rate(http_requests_total[5m]))` return a scalar or an instant vector? If a true scalar is needed in a single-element case, which function converts it?
4. What is the difference between a **range vector** and an **HTTP range query**? Why can `/api/v1/query_range` return `resultType: "matrix"` when the inner expression is an instant vector?
5. Classic histograms use `*_bucket` and `le`; how are native histogram samples different? Why must the same `histogram_quantile()` formula be written differently?
6. Does `rate(counter_histogram[5m])` have Counter or Gauge histogram properties? Which PromQL expression type is it?
7. When `rate(http_requests_total[5m])` returns roughly 2, what is the unit? Should you run `rate()` again on a recording rule holding that result 2 to get "requests/s"?
8. A query has no syntax error yet Grafana displays `No data`. Besides a nonexistent metric, which factors regarding labels, vector matching, and sample flavor should you check?

**Answer key:** (1) Both are instant vectors; the source metric has Counter semantics. (2) The function receives the expected range vector yet by default treats decreases as Counter resets. (3) Instant vector; `scalar()` can convert a vector with exactly one float sample. (4) Range vector is a type inside an expression; a range query evaluates repeatedly by step. (5) Classic uses multiple float series; native uses structured histogram samples. (6) Gauge histogram inside an instant vector. (7) Requests/second; the result is already a rate. (8) Scrape/staleness, label sets, vector matching, float/histogram mixing, annotations, and query window.

## 11. Official References

- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter, Gauge, and Histogram semantics.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): four PromQL expression types; float/native histogram samples; instant/range selectors.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): input contracts, outputs, and warnings of `rate()`, `delta()`, `deriv()`, `histogram_avg()`.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): scalar/vector and histogram operations, vector matching, and dropped-element rules.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): format and handling of histogram samples.

**Learning takeaway:** Counter/Gauge expresses **measurement semantics**; float/native histogram expresses **sample value format**; instant vector/range vector/scalar/string expresses **PromQL expression structure**. To build a reliable Prometheus setup, verify all three layers before choosing functions, aggregating data, setting dashboard units, or firing alerts.
