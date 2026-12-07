# Scalar, String, Instant Vector, and Range Vector Types

## 1. Why Understand Data Types Before Writing PromQL?

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus scrapes metrics from applications, exporters, and operating systems, stores time series in TSDB, and allows querying via **PromQL (Prometheus Query Language)**. Whether your goal is viewing requests/second in Grafana, creating a recording rule for p95 latency, or alerting when a host runs out of RAM, the first step is always determining **which data type each PromQL expression returns**.

PromQL distinguishes **four expression result types**:

| Type | Content | Example | Typically Used For |
| --- | --- | --- | --- |
| **Scalar** | A single floating-point numeric value, without labels | `5`, `1 / 2`, `time()` | Constants, thresholds, arithmetic, and function arguments |
| **String** | A character string | `"error"`, `"api.*"` | Text arguments in certain functions; rarely used as standalone result |
| **Instant vector** | A set of series; each series has **one sample selected at the evaluation timestamp** | `up{job="api"}` | Current values, aggregations, label operations, `rate()` results |
| **Range vector** | A set of series; each series holds **multiple samples over a time window** | `http_requests_total[5m]` | Input to `rate()`, `increase()`, `avg_over_time()`, `changes()` |

**Do not confuse the four PromQL expression types with the four instrumentation metric types**: Counter, Gauge, Histogram, and Summary. For example, a **Counter** can be selected as an instant vector via `http_requests_total` or as a range vector via `http_requests_total[5m]`. **`rate()` takes a range vector and returns an instant vector**, not a Counter, and not a scalar just because it produces one number.

In addition, samples inside a vector can be **float samples** or **native histogram samples**. This is a classification of **sample type inside a vector**, not a fifth expression type. Classic histograms are typically represented by float series with `_bucket`, `_sum`, and `_count` suffixes.

### Learning Outcomes

After this lesson, learners can read any expression, identify the type of each part, pick appropriate functions, explain the difference between table/graph results, handle non-existent series, and avoid errors from mixing instant vectors with range vectors or confusing a plain number with a single-element vector.

## 2. From TSDB Data to Query Data Types

Suppose Prometheus scrapes two API replicas every 30 seconds. For `http_requests_total`, TSDB holds these illustrative samples:

| Timestamp | `instance="api-1"` | `instance="api-2"` |
| --- | ---: | ---: |
| 10:00:00 | 100 | 200 |
| 10:00:30 | 106 | 212 |
| 10:01:00 | 114 | 226 |
| 10:01:30 | 125 | 239 |
| 10:02:00 | 137 | 253 |

These are two **series** because they share the metric name but have different `instance` labels. On the same data, at evaluation timestamp `10:02:00`:

- `http_requests_total` → **instant vector** containing the latest value for each of the two instances: `137` and `253`.
- `http_requests_total[2m]` → **range vector** containing the sequence of samples over the **two-minute window**, not just the final value.
- `sum(http_requests_total)` → **single-element instant vector** carrying `390` (137 + 253), with grouping labels removed per the aggregation.
- `2` → **scalar** with value `2`, containing neither metric name nor labels.
- `"api-1"` → **string literal** with content `api-1`.

```mermaid
flowchart TD
    T["TSDB: series and samples over time"] --> I["Selector at a single timestamp<br/>http_requests_total"]
    T --> R["Selector with a window<br/>http_requests_total[2m]"]
    I --> V["Instant vector<br/>1 sample per series"]
    R --> RV["Range vector<br/>multiple samples per series"]
    RV --> F["rate / increase / avg_over_time"]
    F --> V
    V --> A["sum by / arithmetic / comparison"]
    A --> OUT["Resulting instant vector"]
    S["Scalar: 2"] --> A
    ST["String: &quot;api.*&quot;"] --> L["Function parameter needing string"]
    V --> L
```

Note that the numbers above are **instructional assumptions**, not a snapshot from a live Prometheus instance. Window boundary sample selection and stale sample handling are explained later.

## 3. Scalar: A Numeric Value Without Labels

A **scalar** is a floating-point value, which can be an integer, decimal, arithmetic result, or special value such as `NaN` and `+Inf` in appropriate computation cases.

```promql
5
0.5
10 / 4
2 * (3 + 4)
time()
pi()
```

Explanation:

- `5` is a scalar, not a series named `5`.
- `10 / 4` is the scalar `2.5`.
- `time()` returns the **expression evaluation timestamp**, in Unix **seconds**; in historical queries it is **not necessarily the current wall-clock time of the machine**.
- `pi()` returns the mathematical constant π.

When writing:

```promql
100 * (1 - 0.25)
```

all operands and the result are scalars.

### Converting a Scalar into a Vector

`vector(s)` takes a scalar and produces a **single-element instant vector with no labels**:

```promql
vector(0)
vector(42)
vector(time())
```

For example, `vector(0)` returns one conceptual element `{} => 0`. It **does not automatically generate a series for each `job`, `instance`, or `route`** in TSDB. The `or vector(0)` technique only adds an unlabeled element if the preceding side has no matching result; using it unconditionally can mask scrape failures or missing instrumentation.

### Converting an Instant Vector into a Scalar

`scalar(v)` extracts the **float** value of an instant vector if that vector has **exactly one float element**:

```promql
scalar(vector(42))                  # => scalar 42
scalar(sum(up{job="api"}))          # => scalar if sum yields exactly 1 float element
```

If the input does not have **exactly one float element**, `scalar()` returns `NaN`. For example, `scalar(up{job="api"})` is unsuitable when the job has multiple targets. Histogram samples are not treated as floats for conversion by this function.

**Important:** even when `sum(up{job="api"})` yields a single number, **its type is still instant vector**; it does not automatically become a scalar. `scalar(...)` performs the explicit conversion.

## 4. String: Character Strings Used in Syntax and Function Parameters

PromQL has a **string** type. However, per current Prometheus documentation, **strings as standalone query results are rarely used**; strings are most practical as arguments to label- or string-manipulation functions.

```promql
"production"
'GET'
"api-[0-9]+"
```

These are **string literals**. PromQL supports double quotes, single quotes, and raw strings using backticks. For strings used in regexes, pay attention to PromQL and RE2 escaping rules.

### Example of Strings Used in a Function

`label_replace()` takes an instant vector and four string arguments:

```promql
label_replace(
  up{job="api"},
  "short_instance",
  "$1",
  "instance",
  "([^:]+):.*"
)
```

If `instance="api-1:9090"`, the function can create label `short_instance="api-1"` for that series. The arguments `"short_instance"`, `"$1"`, `"instance"`, and the regex are **strings**, while `up{job="api"}` is an **instant vector**. The result of `label_replace()` remains an **instant vector**, not a string.

**Do not confuse:** `job="api"` inside a selector is a label-matching condition; the value `"api"` is text, but **the whole selector expression** `up{job="api"}` returns an **instant vector**. Similarly, `"status"` in a label-manipulation function is a string argument, not a text-valued metric.

### Strings Cannot Substitute for Numeric Series

The following expressions are not type-valid computations in PromQL:

```text
"5" + 2             # string is not a numeric scalar
rate("requests")     # rate does not accept a metric name as a string
sum("up")            # sum does not accept a string
```

To compute request counts, use a metric selector such as `http_requests_total`; to use the number 5, use literal `5`, not string `"5"`.

## 5. Instant Vector: One Sample per Time Series at Each Evaluation Timestamp

An **instant vector selector** picks a set of series by metric name and label set, then fetches one sample appropriate for the **evaluation timestamp** for each series.

```promql
up
up{job="api"}
http_requests_total{job="api",method="GET"}
node_memory_MemAvailable_bytes{job="node"}
{__name__=~"http_.*",job="api"}
```

Meaning:

- `up` fetches all currently selected series with metric name `up`.
- `up{job="api"}` selects only targets belonging to job `api`.
- Multiple label matchers intersect conditions.
- Matcher `=~` uses RE2 regex; `!=` and `!~` provide negated matching. Regex label matchers are **anchored across the entire value**.
- Label-only selectors like `{job="api"}` are allowed, provided the expression does not violate PromQL's empty-matcher rule.

### Shape of Instant Vector Data

```text
up{job="api",instance="api-1:9090"} => 1
up{job="api",instance="api-2:9090"} => 0
up{job="api",instance="api-3:9090"} => 1
```

This is a **three-element vector**, not a list of three timestamps for the same series. It represents three **series identities** at the same evaluation timestamp.

There is no requirement that an instant vector have multiple elements: it can contain **0, 1, or many series**. An empty instant vector **is not equal to scalar 0**.

### Lookback: Evaluation Timestamp Does Not Need to Match Sample Timestamp

Suppose a query evaluates at `10:02:05` while the latest scrape occurred at `10:02:00`. The instant selector can pick the `10:02:00` sample if it is still within the **lookback window** and has not been marked stale.

In common Prometheus setups, the default lookback is around **5 minutes**, though it can be changed. Therefore:

- An instant query does not require a sample at the exact millisecond of the query timestamp.
- The selected value can be the latest sample **before or at the evaluation timestamp**.
- A series may disappear when the last sample is too old or stale.
- `up=0` indicates that scraping a **tracked** target failed; an empty selector is a different state.

**Example:** when a target is removed from service discovery, `up{instance="api-2:9090"}` may return no elements. Do not infer from an empty vector that `up=0` or that requests/second is 0.

## 6. Range Vector: Multiple Samples per Series over an Interval

Append a time duration selector `[5m]` to a vector selector to retrieve samples over a window:

```promql
http_requests_total{job="api"}[5m]
node_cpu_seconds_total{job="node",mode="idle"}[10m]
process_resident_memory_bytes[1h]
```

`5m` is a **five-minute** interval counting backward from the evaluation timestamp. A selector like `metric[5m]` is a **range vector**, not "a metric averaged over 5 minutes".

### How Range Vectors Hold Data

Using the sample dataset from Section 2, at evaluation timestamp `10:02:00`, the expression `http_requests_total[2m]` selects samples in **`(10:00:00, 10:02:00]`**: left endpoint *exclusive*, right endpoint *inclusive*.

```text
http_requests_total{instance="api-1"}:
  10:00:30 -> 106
  10:01:00 -> 114
  10:01:30 -> 125
  10:02:00 -> 137

http_requests_total{instance="api-2"}:
  10:00:30 -> 212
  10:01:00 -> 226
  10:01:30 -> 239
  10:02:00 -> 253
```

In total this is **two vector elements**, each containing **four samples**—not eight instant-vector elements. When you need per-series rates or averages over the interval, range-vector functions process those sample sequences.

### The Window Does Not Guarantee an Exact Sample Count

A 5-minute window **does not always contain exactly 20 samples** even if `scrape_interval` is 15 seconds. Actual sample counts depend on start/end alignment, missed scrapes, schedule shifts, staleness, and retention. Counter `rate()` normally needs **at least two valid samples** in the window to estimate a rate.

### Which Expressions Can a Range Selector Follow?

A **range selector** `[5m]` attaches directly to a **vector selector**, for example:

```promql
http_requests_total{job="api"}[5m]
```

Do not attach it directly to the result of an arbitrary calculation:

```text
(sum by (job) (http_requests_total))[5m]  # not a valid range selector
```

If you need to evaluate an **instant-vector expression multiple times over time** to produce a range vector, use a **subquery**, introduced next.

## 7. Subquery: Building a Range Vector from Repeated Instant Vector Evaluations

Subqueries have the general syntax:

```text
<instant-vector-expression>[<range>:<resolution>]
```

Example:

```promql
# Compute rate at timestamps 1 minute apart
# over 30 minutes, then take the max per series.
max_over_time(
  rate(http_requests_total{job="api"}[5m])[30m:1m]
)
```

Analyzing inside-out:

1. `http_requests_total{job="api"}[5m]` is a **range vector** containing Counter samples.
2. `rate(...)` at each timestamp is an **instant vector** of per-second rates.
3. `rate(...)[30m:1m]` is a **subquery**, creating a **range vector** of rates evaluated every 1 minute over 30 minutes.
4. `max_over_time(...)` returns an **instant vector** with the maximum rate for each series.

Subqueries are useful but can **consume CPU / read many samples**. Do not default to a subquery when a simple `rate(...[5m])` suffices.

### When to Use `[5m:]`?

The resolution in a subquery can be left empty, e.g., `(some_instant_expr)[5m:]`; Prometheus then uses the default resolution from the configured **evaluation interval**. To understand and control step counts during lessons, write `[30m:1m]` explicitly.

## 8. Functions Taking a Range Vector and Returning an Instant Vector

This is one of the most important type relationships in PromQL.

| Function | Primary Input Type | Output Type | Used With |
| --- | --- | --- | --- |
| `rate(v)` | Range vector | Instant vector | Counter; rate/second, handles resets |
| `increase(v)` | Range vector | Instant vector | Counter; estimated increase in window |
| `irate(v)` | Range vector | Instant vector | Counter; rate from last two samples, spiky |
| `delta(v)` | Range vector | Instant vector | Gauge; change from start to end with extrapolation |
| `avg_over_time(v)` | Range vector | Instant vector | Mean of samples in window |
| `max_over_time(v)` | Range vector | Instant vector | Maximum value in window, primarily float |
| `min_over_time(v)` | Range vector | Instant vector | Minimum value in window, primarily float |
| `count_over_time(v)` | Range vector | Instant vector | Number of samples present per series |
| `last_over_time(v)` | Range vector | Instant vector | Most recent sample in range |
| `changes(v)` | Range vector | Instant vector | Number of times value changed |
| `absent_over_time(v)` | Range vector | Instant vector | Detects selector with zero samples across the window |

Some of the functions above behave differently with **native histogram samples**: not all handle histograms the same as floats. Check PromQL warnings/annotations and function docs for your running version.

### Counter: Requests/Second

```promql
rate(http_requests_total{job="api"}[5m])
```

`http_requests_total[5m]` is a range vector. `rate(...)` is an **instant vector** containing one per-second rate value **per series**—not a single scalar for the whole service.

### Gauge: Current RAM vs. Average RAM

```promql
# Instant vector: RAM at evaluation timestamp
process_resident_memory_bytes{job="api"}

# Range vector: RAM samples over 30 minutes
process_resident_memory_bytes{job="api"}[30m]

# Instant vector: average of RAM samples over 30 minutes
avg_over_time(process_resident_memory_bytes{job="api"}[30m])
```

Do not run `rate(process_resident_memory_bytes[5m])` and call the result current RAM usage: this is a Gauge, and `rate()` is meant for Counters. To inspect Gauge change trends, consider `delta()` or `deriv()` according to the quantity's semantics.

## 9. Aggregation: `sum`, `avg`, `count` Take Instant Vectors

Aggregation operators such as `sum`, `avg`, `min`, `max`, `count`, `topk` operate on elements of an **instant vector** at the same timestamp, according to grouping labels.

```promql
# One element per target if the selector has data
up{job="api"}

# Total UP targets; result is still an instant vector
sum(up{job="api"})

# Total targets having metric up at query time
count(up{job="api"})

# Total requests/second by job, handling each Counter's resets first
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

Distinguish the two aggregation directions:

- `sum by (job) (...)` **keeps label `job`**, collapsing all other dimensions.
- `sum without (instance) (...)` **drops label `instance` from grouping**, generally keeping other labels.

Example:

```promql
sum by (job, method) (
  rate(http_requests_total[5m])
)
```

Returns an **instant vector** with one element for each `(job,method)` pair appearing in the source data, not a table of all possible combinations.

### Why Is `sum(metric[5m])` a Type Error?

```text
sum(http_requests_total[5m])       # WRONG: sum aggregation requires instant vector
sum(rate(http_requests_total[5m])) # RIGHT: rate returns instant vector
```

To **sum samples over time** per series, there is `sum_over_time(...)` which accepts a range vector, but for a **Counter** summing raw cumulative values generally **does not represent requests in the interval**. For Counter increase use `increase()`; for requests/second use `rate()`.

## 10. Arithmetic and Comparison Operators Do Not Turn Every Vector into a Scalar

### Vector Multiplied by Scalar

```promql
# Convert bytes to MiB per instance
process_resident_memory_bytes{job="api"} / 1024 / 1024

# Convert Counter rate to requests/minute per series
60 * rate(http_requests_total{job="api"}[5m])
```

In each case, one side is a scalar and the other is an instant vector; **the result remains an instant vector** and normally retains the corresponding labels for that arithmetic operation.

### Vector Compared with Scalar

```promql
up{job="api"} == 0
```

Without `bool`, this comparison **filters** the instant vector: returning series currently having `up` equal to 0, keeping their sample values. It does not generate elements for targets removed from discovery.

```promql
up{job="api"} == bool 0
```

With `bool`, each **present** element becomes 1 if the condition is true or 0 if false (per output labels). This is still an **instant vector**, not a scalar. `bool` does not create missing targets/series.

### Operations Between Two Instant Vectors

```promql
# Available RAM ratio per instance (assuming compatible labels on both metrics)
node_memory_MemAvailable_bytes{job="node"}
/
node_memory_MemTotal_bytes{job="node"}
```

PromQL requires **vector matching** to pair corresponding elements by label set. Two metrics with equal series counts but mismatched labels still yield an empty vector. You can use `on(instance)` or `ignoring(...)` once you know the matching keys, while controlling uniqueness: disallowed many-to-one or many-to-many matches raise errors.

### Empty Vector Is Not 0

```promql
up{job="job-khong-ton-tai"}
```

A selector can return an **empty instant vector**. Do not conclude "the job has 0 UP targets" and miss the fact that **the job is not discovered**. When writing availability alerts, combine `up == 0` with **expected target count** or `absent(...)`, depending on your operational contract.

## 11. Vector Type vs. Sample Kind: Classic and Native Histograms

In Prometheus versions supporting native histograms, an instant vector element can contain:

- **Float sample**: a floating-point number, such as `up=1` or a Counter value.
- **Native histogram sample**: a structure containing count, sum, buckets, and related metadata.

Similarly, a range vector can hold float samples, histogram samples, or sometimes a **mix** across the queried span. Thus, you cannot say "instant vectors only hold floats" or "histogram is a fifth expression type".

### Classic Histogram: Each Bucket Is a Float Series

```promql
# Range vector of bucket Counters
http_request_duration_seconds_bucket{job="api"}[5m]

# Instant vector of bucket rates
rate(http_request_duration_seconds_bucket{job="api"}[5m])

# Instant vector of p95 (estimated from buckets)
histogram_quantile(
  0.95,
  sum by (le, job) (
    rate(http_request_duration_seconds_bucket{job="api"}[5m])
  )
)
```

For **classic histograms**, keep label `le` in the aggregation so `histogram_quantile()` knows the bucket boundaries. Argument `0.95` is a **scalar**, and the second argument is an **instant vector** from `rate()` and `sum()`. `histogram_quantile()` outputs an instant vector containing estimated p95 values.

### Native Histogram: One Series Holds Histogram Samples

```promql
# Applies only when the underlying metric actually contains native histogram samples
rate(http_request_duration_seconds{job="api"}[5m])

# p95 from histograms aggregated by job
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)

# Mean duration, returning a float instant vector
histogram_avg(
  sum by (job) (
    rate(http_request_duration_seconds{job="api"}[5m])
  )
)
```

Here `rate(...)` on a native histogram returns an **instant vector with histogram samples**; `histogram_avg(...)` converts them to float averages, still within an instant vector. With native histograms, **there is no separate `le` label per bucket as in classic histograms**.

**Caution:** not all operators/functions support native histograms equally. When a range contains mixed float and histogram samples, or histograms have incompatible bucket layouts, Prometheus may drop elements and return warning/info annotations. Always read API/Prometheus UI annotations when queries behave unexpectedly, especially after a classic → native migration.

## 12. HTTP API Instant Query and Range Query Are Not the Four PromQL Types

A very common misconception is "calling `/api/v1/query_range` makes PromQL return/take a range vector". **Incorrect.**

**Instant query** and **range query** are **expression evaluation modes**, distinct from the four **expression value types**:

| Aspect | Instant Query | Range Query |
| --- | --- | --- |
| API | `/api/v1/query` | `/api/v1/query_range` |
| Evaluation timestamp(s) | A single timestamp, typically now | Timestamps spaced by `step` within `[start,end]` |
| Root expression type | Can be scalar, string, instant vector, or range vector | Typically must be scalar or instant vector; **do not use range vector/string as root result** |
| Result of an instant-vector expression | One set of samples at one timestamp | A sequence of results from evaluating the same expression **multiple times** |
| Use case | Tables, ad-hoc queries, rule evaluation | Graphs, time-series dashboards |

A range query works much like running **many instant queries** at different timestamps and combining them into time-series data for plotting. Therefore, when evaluating `rate(http_requests_total[5m])` via `query_range`, inside **each evaluation**:

```text
http_requests_total[5m] -> range vector
rate(...)               -> instant vector
```

yet the HTTP API can return multiple timestamp/value pairs for the same series to draw a chart. The JSON `resultType: "matrix"` in the API is **a format for presenting multiple results over time steps**, not a sign that the **PromQL root expression** turned into a range vector.

### API Examples

```bash
# Single timestamp: "what is up right now?"
curl -G -s \
  --data-urlencode 'query=up{job="api"}' \
  http://127.0.0.1:9090/api/v1/query

# Multiple timestamps: same question over one hour, one point per minute.
curl -G -s \
  --data-urlencode 'query=up{job="api"}' \
  --data-urlencode 'start=2026-12-06T00:00:00Z' \
  --data-urlencode 'end=2026-12-06T01:00:00Z' \
  --data-urlencode 'step=60s' \
  http://127.0.0.1:9090/api/v1/query_range
```

The timestamps are illustrative only; on a Prometheus server with no data in that window, the result can be empty. If you query `http_requests_total[5m]` as the root expression, use an **instant query** to inspect matrix/range samples; to plot increases/rates, use `rate(http_requests_total[5m])` in a range query.

## 13. Do Timestamps, Lookback, `offset`, and `@` Change Data Types?

These mechanisms **change how samples are selected over time**, but they do not turn an instant selector into a range vector unless a range selector or subquery is used.

### `offset`: Shifting Data Selection Backward in Time

```promql
# Instant vector of data from 1 hour before evaluation timestamp
up{job="api"} offset 1h

# 5-minute range vector shifted back 1 hour
http_requests_total{job="api"}[5m] offset 1h
```

`offset` can compare present vs. past, provided you verify the series still exists, labels did not change on rollout, and retention still holds enough samples.

### `@`: Pinning the Selection Timestamp

```promql
# Instant vector at the given Unix timestamp (seconds).
up{job="api"} @ 1765000000

# Range vector ending at that timestamp
http_requests_total{job="api"}[5m] @ 1765000000
```

`@` pins the timestamp to reproduce historical results. `time()` returns the **overall expression evaluation timestamp**, not necessarily the timestamp used by a selector carrying `@`.

### Lookback and Staleness

An instant vector selector grabs the latest sample within lookback (if eligible). A range vector selector reads samples present **within the window**. When a source stops exposing a metric or a target is removed, staleness markers and lookback can stop an instant query from returning the series even while TSDB retains older samples for historical queries.

**Do not use an empty instant selector result to infer that old samples were deleted from TSDB**, nor use old samples in a range vector to prove a target is currently active.

## 14. `absent` Functions Show the Difference Between the Two Vector Types

`absent()` and `absent_over_time()` both detect **missing data**, yet require different input types:

```promql
# absent takes an instant vector
absent(up{job="critical-api"})

# absent_over_time takes a range vector
absent_over_time(up{job="critical-api"}[10m])
```

`absent(...)` returns one element with value `1` if the input has **zero elements at the evaluation timestamp**. `absent_over_time(...)` returns one element with value `1` if there are zero samples across the entire window. When data exists, the corresponding function returns an empty vector.

**Note:** this checks the entire selector, not each individual replica. For example, if a job has three targets and two vanish while one keeps reporting `up`, `absent(up{job="critical-api"})` will not detect the two missing targets. To verify expected replicas, compare `count(up{job="..."})` against inventory/orchestrator state or use properly keyed matching.

```promql
# Target still in discovery but scrape failed
up{job="critical-api"} == 0

# No up series exist at all for the job
absent(up{job="critical-api"})
```

These are two distinct signals, and both are needed in reliable alert designs.

## 15. Type Mismatch: Common Beginner Mistakes in PromQL

| Expression | Problem | Correct Fix for Goal |
| --- | --- | --- |
| `rate(http_requests_total)` | `rate` needs range vector, got instant vector | `rate(http_requests_total[5m])` |
| `sum(http_requests_total[5m])` | `sum` aggregation needs instant vector | `sum(rate(http_requests_total[5m]))` for req/s |
| `avg_over_time(node_load1)` | `avg_over_time` needs range vector | `avg_over_time(node_load1[30m])` |
| `delta(up)` | `delta` needs range vector, and `up` is not a trend Gauge suited for this | `changes(up[30m])` to count state changes |
| `"up"` | String literal, not a metric selector | `up` |
| `scalar(up{job="api"})` when 3 targets exist | `scalar()` cannot collapse multiple values to one number | `scalar(sum(up{job="api"}))` if a scalar sum is needed |
| `vector(up{job="api"})` | `vector()` requires scalar, not instant vector | Use `up{job="api"}` directly |
| `sum("requests")` | `sum` does not accept string | `sum(rate(http_requests_total[5m]))` |
| `http_requests_total[5m] + 2` | Range vector is not a valid operand for ordinary arithmetic | `rate(http_requests_total[5m]) + 2` if semantically valid |
| `up == bool 0` to detect missing targets | `bool` only transforms comparison results on **existing series** | Combine with `absent` or target count monitoring |
| `sum(rate(counter[5m]))` assumed to be scalar | Aggregation returns instant vector even with one element | `scalar(sum(rate(counter[5m])))` when scalar is truly needed |
| `histogram_quantile(0.95, metric[5m])` | Function expects instant vector of buckets/histograms, not raw range vector | `histogram_quantile(0.95, sum by (le)(rate(metric_bucket[5m])))` for classic |

**Do not equate type errors with "No data":** a type mismatch is rejected by the parser/type checker with a query error. Conversely, a **type-valid** expression with no samples, non-matching labels, or too short a window returns an **empty result** or `NaN`.

## 16. Query Performance: Data Types Determine How Many Samples Are Read

Understanding types also helps estimate Prometheus load:

- Instant selectors normally pick **one sample/series** per evaluation timestamp (respecting lookback), though they still look up label-matching series.
- Range selectors can scan **many samples/series**, with cost growing with series count, window length, and sample density.
- Subqueries evaluate an expression repeatedly, which can substantially increase work compared to a single `rate()`.
- Grafana range queries repeat an expression across many `step` points; a `[5m]` window may be read/processed repeatedly across graph timestamps.

Rough estimate: 1,000 series sampled every 15 seconds over 1 hour contain roughly:

```text
1,000 × (3,600 / 15) ≈ 240,000 samples
```

This number only illustrates data volume, not the exact samples Prometheus must scan for every query. Memory, index, cache, chunk compression, vectorized execution, and query limits all affect real cost.

### Operational Tips

1. Filter properly on `job`, `instance`, `route`, or sensible labels instead of unnecessarily querying the entire fleet.
2. Avoid high-cardinality labels like `user_id`, `request_id`, or URLs with dynamic IDs.
3. Choose windows with enough samples for `rate()` without extending indefinitely.
4. Use recording rules for computations repeated across many Grafana panels/alerting rules; weigh recording-rule cardinality.
5. When observing the same expression over time, use `query_range` with an appropriate `step`; do not use a subquery merely to plot a graph when the root expression is already an instant vector.
6. With native histograms, verify aggregation compatibility with histogram samples and inspect warning/info annotations.

## 17. Step-by-Step Practice with the Prometheus UI

Assume Prometheus scrapes an `api` app exposing Counter `http_requests_total` and Node Exporter exposing some `node_*` gauges. If your environment uses different metric names, substitute accordingly; do not fabricate dummy Counters just to run queries.

### Step 1 — Observe a Scalar

In the Prometheus UI, run:

```promql
10 / 4
```

**Question:** Does the result have `job` or `instance` labels? **Answer:** No; this is scalar 2.5.

### Step 2 — Observe an Instant Vector

```promql
up
```

**Question:** What does each row in Table view represent? **Answer:** One `up` series identified by its label set, such as `job/instance`, with one sample chosen at query time. Even if only one row appears, the type is still instant vector.

### Step 3 — Observe a Range Vector

```promql
up{job="api"}[5m]
```

**Question:** How many samples are there per series? **Answer:** Depends on the scrape schedule and actual samples inside the window; not fixed. This is a range vector.

### Step 4 — Convert a Range Vector to an Instant Vector

```promql
count_over_time(up{job="api"}[5m])
```

**Question:** Does the function count targets? **Answer:** No. It returns the **number of samples in 5 minutes for each series**, so the result keeps each series' labels. To count present targets, use `count(up{job="api"})`.

### Step 5 — Choose the Right Function for a Counter

```promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
```

**Answer:** `http_requests_total[5m]` is a range vector; `rate` returns an instant vector of per-second rates per series; `sum by(job)` returns an instant vector of summed rates per job.

### Step 6 — Compare Filter vs. `bool`

```promql
up{job="api"} == 0

up{job="api"} == bool 0
```

**Question:** Why do the results differ? **Answer:** the first expression filters down to targets currently having `up=0`; the second returns `1` where true and `0` where false across present targets. Neither expression detects a target that is completely absent from discovery.

### Step 7 — Try a Subquery

```promql
max_over_time(
  rate(http_requests_total{job="api"}[5m])[30m:1m]
)
```

**Answer:** the subquery generates a sequence of rate values at 1-minute marks across 30 minutes, and `max_over_time` takes the maximum per series. Observe execution time as series count grows.

### Step 8 — Instant vs. Range API

With the same expression `sum(rate(http_requests_total[5m]))`, run it once in Table view, then in Graph view or via `query_range`. **Answer:** the **root PromQL** type remains instant vector; the time-series graph is constructed by evaluating it at multiple steps.

## 18. Comprehensive Exercises and Solutions

### Exercise A — Identify Each Expression's Type

| Expression | Answer |
| --- | --- |
| `42` | Scalar |
| `"orders"` | String |
| `up{job="orders"}` | Instant vector |
| `up{job="orders"}[10m]` | Range vector |
| `rate(requests_total[5m])` | Instant vector |
| `sum(rate(requests_total[5m]))` | Instant vector, possibly single-element |
| `scalar(vector(42))` | Scalar |
| `vector(42)` | Single-element unlabeled instant vector |
| `avg_over_time(node_load1[1h])` | Instant vector |
| `rate(requests_total[5m])[1h:5m]` | Range vector from subquery |

### Exercise B — Why Doesn't `rate` Accept a Counter Instant Selector?

**Prompt:** A student writes `rate(http_requests_total)` and gets a type mismatch error.

**Answer:** `rate()` must read **multiple samples across an interval** to estimate growth rate and handle resets. Fix it to `rate(http_requests_total[5m])`.

### Exercise C — Is a Single Number Always a Scalar?

**Prompt:** `sum(up{job="orders"})` returns 3. Is this a scalar?

**Answer:** No. Aggregation returns an **instant vector** carrying the sum value. If you need a scalar, use `scalar(sum(up{job="orders"}))` and note it returns `NaN` whenever the input does not have exactly one float element.

### Exercise D — Old Data Exists, Current Query Is Empty

**Prompt:** Over the last 2 hours `http_requests_total` had samples, yet `http_requests_total{instance="old-pod"}` at present returns nothing.

**Answer:** The series may be stale, changed labels, or lies outside lookback. Historical range queries can still read old samples. Do not treat an empty vector as 0 requests; check `up`, discovery, deploy timing, and data in appropriate windows.

### Exercise E — Why Doesn't `count_over_time(up[1h])` Count Pods?

**Answer:** It counts **samples per series** within 1 hour. To count targets currently having an `up` series, use `count(up{job="..."})`; for UP targets, use `sum(up{job="..."})` or `count(up{job="..."} == 1)`, assuming valid samples and labels.

### Exercise F — Range Query vs. Range Vector

**Prompt:** Grafana plots `rate(requests_total[5m])` over 24 hours via `query_range`. What is the root expression type?

**Answer:** **Instant vector**. `query_range` evaluates the expression at multiple timestamps and returns data to plot many points. The range vector is only the input to `rate()` within **each** evaluation.

### Exercise G — How Do Native Histograms Affect Expression Types?

**Answer:** They do not introduce a new expression type. `metric_native[5m]` is still a **range vector**, capable of holding **histogram samples**. `rate(metric_native[5m])` still returns an **instant vector**, carrying histogram samples. `histogram_avg(...)` over valid histograms returns an instant vector with float values.

### Exercise H — Which Expression Uses Strings?

**Prompt:** Choose between `sum("http_requests_total")` and `label_replace(up, "service", "api", "job", ".*")`.

**Answer:** The first expression has a type error because `sum` requires an instant vector. The second uses valid **string arguments** and returns a label-transformed **instant vector**. Since modifying labels can affect series grouping, avoid arbitrary use that obscures source identity.

## 19. Pre-Flight Checklist Before Writing PromQL

1. Does the expression return **scalar, string, instant vector, or range vector**?
2. Did you distinguish **expression type** from **Counter/Gauge/Histogram/Summary metric type**?
3. For a selector, is it **one sample/series** or **multiple samples/series in a window**?
4. What types do the functions require? `rate`/`avg_over_time` need a range vector; `sum` needs an instant vector.
5. Is a single-value result a **single-element instant vector** rather than a scalar?
6. Did you verify the `[5m]` window meaning and sufficient samples for `rate()`?
7. Are you using `rate` properly on Counters and `avg_over_time`/`delta` meaningfully on Gauges?
8. Did you confuse HTTP API's `query_range` with a **PromQL range vector**?
9. When using `offset`/`@`, have you determined which timestamp is evaluated and selected?
10. An empty vector means **no data**, not 0 by default; did you check scrape/discovery/staleness?
11. When combining two instant vectors, are labels compatible for **vector matching**?
12. With histograms, did you distinguish classic float bucket series from native histogram samples?
13. If a query is slow, have you estimated series count, range length, query steps, and subquery cost?
14. For recording/alerting rules and Grafana, did you verify the root expression type and correct value interpretation?

**Summary:** PromQL is a strongly typed data query language. A **Scalar** is a number, a **string** is a text value, an **instant vector** is a set of per-series values at a timestamp, and a **range vector** is a set of sample sequences over a time window. Mastering the common pipeline **range selector → `rate()` → instant vector → `sum()`** lets you write most throughput, error-rate, and recording/alerting rule queries accurately while reducing mistakes with staleness, histograms, cardinality, and Grafana visualization.

### Official References

- [Prometheus – Querying basics: expression types and selectors](https://prometheus.io/docs/prometheus/latest/querying/basics/)
- [Prometheus – Query functions: rate, scalar, vector, over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus – Operators and vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/)
- [Prometheus – HTTP API: instant query and range query](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus – Native Histograms specification](https://prometheus.io/docs/specs/native_histograms/)
- [Prometheus – Data model and labels](https://prometheus.io/docs/concepts/data_model/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
