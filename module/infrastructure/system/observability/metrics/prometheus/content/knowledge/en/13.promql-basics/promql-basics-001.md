# PromQL Expression Structure and Subexpression Evaluation

## Lesson Objectives

PromQL (Prometheus Query Language) is Prometheus's time-series query language. An expression can start with a metric name, filter by labels, select a time window, convert a counter into a rate, group series, and compare the result against a threshold. To read a long expression accurately, you must understand **the result type and evaluation behavior of each subexpression**.

Example:

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
)
/
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

The expression above looks like dividing two sums, but the final result depends on a chain of steps: whether the selector matches real metrics; whether the `[5m]` window has enough samples; whether `rate()` handles counter resets properly; which labels `sum by (job)` keeps; and whether the two vectors in the division match each other.

This lesson belongs to the **PromQL Basics** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module. The content connects to scraping, labels, recording/alerting rules, TSDB, and Grafana, but the main focus is **how to reason about and inspect each part of a PromQL expression**.

After this lesson, you will be able to:

1. Identify the four PromQL data types: scalar, instant vector, range vector, and string.
2. Break an expression down into selectors, functions, operators, aggregations, and modifiers.
3. Predict intermediate results by **evaluation timestamp T** and label set.
4. Explain the difference between an instant query, a range query, and a range vector inside PromQL.
5. Understand when an operation between vectors returns no result because labels do not match, or because a sample type is unsupported.
6. Trace each branch of an expression to diagnose empty queries, division by zero, counter resets, missing series, and cardinality issues.

## 1. Mental Model: PromQL Is a Typed Expression Tree

PromQL is an expression language. A query can be understood as a **syntax tree**: leaf nodes select data or provide constants; parent nodes receive results from child nodes and produce new results.

Example:

~~~promql
sum by (job) (rate(http_requests_total{job="api"}[5m])) > 10
~~~

This can be visualized as a diagram:

~~~mermaid
flowchart BT
    A["http_requests_total{job='api'}"] --> B["[5m]: range vector"]
    B --> C["rate(...): instant vector"]
    C --> D["sum by(job): instant vector"]
    E["10: scalar"] --> F["> 10: filters instant vector"]
    D --> F
~~~

Step-by-step interpretation:

1. **Selector** finds `http_requests_total` series where `job="api"`.
2. **Range selector** `[5m]` fetches samples within the 5 minutes preceding the evaluation timestamp.
3. **`rate()`** turns each 5-minute counter sequence into a per-second rate value, returning an instant vector.
4. **`sum by (job)`** aggregates instances/statuses into one element per `job`.
5. **`> 10`** by default **filters out** elements whose values do not exceed 10; it does not convert them to 0/1 unless `bool` is used.

Prometheus's actual execution engine may optimize, evaluate in chunks, and leverage the storage engine; the diagram above is a **semantic reasoning model** and does not claim the engine always executes node by node in physical order like a simple loop.

### 1.1. Two Questions Every Node Must Answer

For every subexpression, ask:

- **What is the result type?** Scalar, instant vector, range vector, or string?
- **How did the labels and values change?** How many series remain, did the value change units, and which label set is kept or dropped?

These two questions matter more than memorizing the syntax of individual functions in isolation.

## 2. Four Data Types in PromQL

| Type | Concept | Example Expression | Used For |
|---|---|---|---|
| **Scalar** | A floating-point number | `5`, `0.95`, `time()` | Constants, thresholds, function arguments |
| **Instant vector** | A set of series; semantically each series contributes one sample at the evaluation timestamp | `up`, `rate(http_requests_total[5m])` | Filtering, comparison, aggregation, and graphs |
| **Range vector** | A set of series, each containing a sequence of samples over a time window | `http_requests_total[5m]` | Input to `rate()`, `increase()`, `avg_over_time()`... |
| **String** | A string value | `"payment-api"` | Language type; rarely used as a standard query result |

Modern PromQL can hold both **float samples** and **native histogram samples** inside vectors. The **instant vector** type does not mean every element is a float number; a native histogram instant vector has structured samples. Functions/operators may support only certain sample types and drop/skip incompatible elements with a warning/info annotation.

### 2.1. A Scalar Differs from a Single-Element Instant Vector

~~~promql
5
~~~

This is a **scalar**. Meanwhile:

~~~promql
vector(5)
~~~

Is a **single-element instant vector** with value 5 and no labels.

This distinction matters because many operators/functions accept an instant vector rather than a scalar, or vice versa. For example:

~~~promql
up > 0
~~~

Compares the instant vector `up` with the scalar `0`, yielding a filtered instant vector.

~~~promql
5 > bool 3
~~~

This is a scalar-to-scalar comparison with `bool`, returning the scalar `1`. For **comparing two scalars**, PromQL requires `bool`.

~~~promql
scalar(vector(5))
~~~

Returns the scalar `5` because the input vector has exactly one float element. However, `scalar(up)` usually returns `NaN` when `up` has multiple targets, because `scalar()` requires a single suitable element.

### 2.2. An Instant Vector Is a Labeled Set, Not a Single Number

For example, at timestamp T:

~~~text
up{job="api",instance="a:9090"} 1
up{job="api",instance="b:9090"} 0
up{job="database",instance="db:9187"} 1
~~~

Query:

~~~promql
up{job="api"}
~~~

Returns **two elements**, each with its own label set and value.

Query:

~~~promql
sum by (job) (up{job="api"})
~~~

Returns **one element** carrying label `job="api"` and value `1 + 0 = 1`. This is still an **instant vector**; it does not automatically become a scalar just because only one element remains.

### 2.3. A Range Vector Is a Set of Data Windows

Suppose:

~~~text
http_requests_total{instance="a"}:
T-4m = 100
T-3m = 130
T-2m = 160
T-1m = 190
T    = 220
~~~

Selector:

~~~promql
http_requests_total[5m]
~~~

At T, returns a **range vector** containing multiple samples for each series in the window. The function:

~~~promql
rate(http_requests_total[5m])
~~~

Takes a range vector and returns an **instant vector** with the average per-second increase rate for each series. In ideal data like the example, the rate is approximately `0.5 request/s`, though Prometheus's calculation also accounts for extrapolation to window boundaries and counter resets.

**Note:** `http_requests_total[5m]` is a range selector because it attaches directly to a metric selector. It differs from `(sum by (job) (up))[5m:]`, which is a **subquery**, covered later.

## 3. Structure of a Selector

### 3.1. Metric Name and Label Matchers

~~~promql
http_requests_total{job="payment-api",method="POST",code=~"5.."}
~~~

Four label-matching operators:

| Syntax | Meaning | Example |
|---|---|---|
| `=` | Label value equals string | `job="payment-api"` |
| `!=` | Label value does not equal string | `environment!="dev"` |
| `=~` | Matches RE2 regex | `code=~"5.."` |
| `!~` | Does not match RE2 regex | `method!~"GET|HEAD"` |

Multiple matchers inside the same `{...}` combine with **AND** logic. Regex label matching is full-string anchored by default. Therefore `code=~"5.."` can match three-character codes such as `500`, `502`; it is not an arbitrary substring search.

Note: a matcher can match an **empty label value**, including series that lack that label. For instance, `job!="payment-api"` can select series that do not carry `job`, depending on the remaining conditions. Use precise selectors when building sensitive dashboards or alerts.

### 3.2. Selecting Metrics via __name__

A metric name is handled by Prometheus as a special label `__name__`. The two expressions below are equivalent in terms of metric name selection in many cases:

~~~promql
http_requests_total{job="payment-api"}
~~~

~~~promql
{__name__="http_requests_total",job="payment-api"}
~~~

Regex can be used on `__name__`:

~~~promql
{__name__=~"http_requests_.*",job="payment-api"}
~~~

However, broad regex selectors can open thousands of series; narrow the scope or use a specific metric name whenever possible.

PromQL does not accept a vector selector that **only contains matchers capable of matching the empty string** without another constraining factor. For example, `{job=~".*"}` is not a valid selector to match all series; at least one matcher that does not match an empty value (or a concrete metric name) is required.

### 3.3. Path from Selector to Data

~~~mermaid
flowchart LR
    S["Selector metric + labels"] --> IDX["TSDB index: find matching series"]
    IDX --> T["Select samples for timestamp T or window"]
    T --> R["Instant vector / range vector"]
    R --> F["Functions, aggregation, operators"]
~~~

A selector does not directly "sum all values" or "fetch 5 minutes of history" without the corresponding syntax. Having a metric name only specifies the condition to **find series**, while `[5m]` and operators/functions determine how the data is processed.

## 4. Evaluation Timestamp T: Foundation of Every Subexpression

### 4.1. Instant Query

With the API:

~~~text
GET /api/v1/query?query=up&time=...
~~~

Prometheus evaluates the expression at **a single timestamp T**. If `time` is not provided, the server defaults to the time when the query is received (effectively "now").

At timestamp T, an **instant vector selector** typically picks the latest valid sample **not after T**, within the **lookback delta**. Prometheus's default lookback is **5 minutes**, though it can be configured differently. This explains why a query at T does not necessarily pick a sample collected at the exact timestamp T.

For example, if scrapes occur at 12:00:00, 12:00:15, 12:00:30, a query at 12:00:37 typically receives the 12:00:30 sample if the series is still valid and within lookback. **The returned value is not interpolated between two samples** by default.

### 4.2. A Range Query Is Multiple Instant Queries

API:

~~~text
GET /api/v1/query_range?query=up&start=...&end=...&step=...
~~~

Evaluates **the same expression** at multiple timestamps T₀, T₁, T₂... spaced by `step`. Example:

~~~text
start = 12:00
end   = 12:05
step  = 1m

T₀=12:00, T₁=12:01, T₂=12:02, T₃=12:03, T₄=12:04, T₅=12:05
~~~

Each step has its own sample selection, `[5m]` window, and calculation. Data is **fetched near each step's T**, rather than Prometheus computing one number at query time and repeating it across every point on the graph.

An easily confused point:

- **Range vector in PromQL** is an internal data type produced by a `metric[5m]` selector or a subquery.
- **Range query in the HTTP API/Grafana** is a way of evaluating an expression at **multiple timestamps**, typically returning **matrix** data in the API response.
- A range query does **not** mean the root expression must be a range vector. In fact, the root of `query_range` must be a **scalar or instant vector**; to plot `rate(metric[5m])`, `[5m]` is only the input to `rate()` at each point.

### 4.3. Lookback and Staleness

Suppose a target previously exposed `queue_depth{queue="payments"}=5` and was then removed from discovery or the metric stopped being exposed. When Prometheus marks the series **stale**, an instant query after the staleness timestamp does **not** keep returning the last value as a fresh sample.

Distinction table:

| State | Observable Result | Meaning |
|---|---|---|
| Sample equal to `0` | Element present, value is 0 | Measured data exists and equals 0 |
| No matching sample | Vector has no elements | Missing or selector does not match |
| Stale marker | Series excluded from instant query after stale point | Series disappeared as tracked by Prometheus |
| Sample `NaN` | Sample exists, value is undefined | Not synonymous with missing/stale |
| `up=0` | Scrape health series has value 0 | Scrape target was discovered but failed |

For exporters that set explicit timestamps, staleness rules have exceptions and depend on `track_timestamps_staleness`. Do not treat the 5-minute lookback window as a guarantee that "the last value stays forever" in every situation.

### 4.4. A Range Selector Picks a Time Interval, Not a Fixed Sample Count

~~~promql
http_requests_total[5m]
~~~

Selects samples in the interval **(T−5m, T]**. With regular 15-second scrapes, there may be around 20 samples in 5 minutes; however, missed scrapes, timestamps, staleness, downsampling, or scrape interval changes can make the actual count differ from expectations.

Sample count in the window:

~~~promql
count_over_time(up{job="payment-api"}[5m])
~~~

This is the **number of samples of the series in the window**, not the number of HTTP requests. The same `[5m]` across different series may contain different numbers of points.

## 5. From Selection to Functions: Input and Output Types

In PromQL, functions have contracts on **argument types** and **result types**. Read them as a pipeline.

| Subexpression | Input Type | Output Type | Interpretation |
|---|---|---|---|
| `up{job="api"}` | Selector at T | Instant vector | One scrape/target status |
| `up{job="api"}[5m]` | Series in window | Range vector | Sequence of scrape/target statuses |
| `avg_over_time(up[5m])` | Range vector | Instant vector | Observed ratio of successful scrapes |
| `http_requests_total[5m]` | Series in window | Range vector | Sequence of counter values |
| `rate(http_requests_total[5m])` | Range vector | Instant vector | Counter rate/second |
| `sum by(job)(rate(...))` | Instant vector | Instant vector | Aggregated by job |
| `histogram_count(rate(native_histogram[5m]))` | Histogram instant vector | Float instant vector | Observation rate/second |
| `time()` | No series input | Scalar | Unix time of evaluation timestamp T |
| `vector(time())` | Scalar | Instant vector | Single sample with value T |

### 5.1. `rate()` Must Receive a Counter Range Vector

~~~promql
rate(http_requests_total{job="api"}[5m])
~~~

Data flow:

~~~text
metric selector → 5m range vector → rate() → instant vector in request/s
~~~

`rate()` handles counter resets and may extrapolate to window boundaries. Therefore, you cannot always take "(last value − first value)/300" when scrapes do not align with boundaries or when a counter resets.

Do not use `rate()` on a gauge like `node_memory_MemAvailable_bytes` just to get "average memory". For gauges, for example:

~~~promql
avg_over_time(node_memory_MemAvailable_bytes[5m])
~~~

Is the average of samples collected over 5 minutes. The output unit remains **bytes**, not bytes/s.

### 5.2. Functions/Histograms Must Match Sample Types

A native histogram can be stored as a single structured sample; a classic histogram is exposed as float series `_bucket`, `_sum`, `_count`.

Example with **native histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (job) (
    rate(http_request_duration_seconds[5m])
  )
)
~~~

With **classic histogram**:

~~~promql
histogram_quantile(
  0.95,
  sum by (job, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

In a classic histogram, `le` must be preserved in the bucket aggregation step. In a native histogram, buckets reside inside the structured sample so grouping by `le` is unnecessary. Some operators/functions only support float samples; when encountering histogram samples they may drop elements or return warning/info annotations. Read query warnings when newly migrated data gets dropped.

## 6. Operators and Precedence: Parentheses Determine the Result

A PromQL expression consists of arithmetic, comparison, and set operators. Without parentheses, PromQL applies **operator precedence**.

| Precedence (high → low) | Operators | Purpose |
|---|---|---|
| 1 | `^` | Exponentiation |
| 2 | `*`, `/`, `%`, `atan2` | Multiplication, division, modulo, trigonometry |
| 3 | `+`, `-` | Addition, subtraction |
| 4 | `==`, `!=`, `<`, `<=`, `>`, `>=` | Comparison |
| 5 | `and`, `unless` | Set intersection and difference |
| 6 | `or` | Set union |

Operators of equal precedence are normally **left-associative**, except `^` which is **right-associative**:

~~~promql
2 + 3 * 4
# 14, because multiplication runs before addition.
~~~

~~~promql
(2 + 3) * 4
# 20.
~~~

~~~promql
2 ^ 3 ^ 2
# 512, equivalent to 2 ^ (3 ^ 2).
~~~

In production queries, use **parentheses** around distinct blocks (numerator, denominator, traffic condition, mask condition) even when you know the precedence rules. Parentheses save reviewers from guessing subexpression boundaries.

### 6.1. Vector-with-Scalar Arithmetic

Given:

~~~text
cpu_usage_ratio{instance="a"} 0.65
cpu_usage_ratio{instance="b"} 0.80
~~~

Query:

~~~promql
cpu_usage_ratio * 100
~~~

Returns an instant vector with values 65 and 80, still per series; the unit is now **percent** if the input metric is a 0–1 ratio. Prometheus does not automatically update HELP/unit metadata in dashboards just because you multiplied by 100; the panel author must set the appropriate unit.

### 6.2. Comparison Is a Filter by Default, Not a Boolean Number Generator

~~~promql
up{job="api"} == 1
~~~

By default, keeps only `up` series with value 1. Targets with `up=0` **disappear from the result** rather than being shown with 0 as a metric value.

~~~promql
up{job="api"} == bool 1
~~~

With `bool`, `up` series that have valid samples are returned with **value 1 if the condition is true and 0 if false**. If no `up` series exists, no corresponding result element is produced; `bool` does not synthesize elements for targets removed from discovery.

Thus, the alert rule:

~~~promql
up{job="api"} == 0
~~~

Is valid for selecting failed-scrape targets. But directly using:

~~~promql
up{job="api"} == bool 0
~~~

as an alert expression keeps healthy targets with value 0, and Alertmanager can still treat those as alert instances **because the element exists in the vector**, not because the value is non-zero. To use `bool` as a condition, you must filter the result afterward.

### 6.3. Set Operators Rely on Element Presence

Three operators:

- `and`: keeps an element from the left vector if a **label-matching** element is found on the right.
- `or`: keeps left elements and adds right elements that have no matching pair.
- `unless`: keeps left elements that find **no** matching pair on the right.

Example keeping only error ratios for high-traffic jobs:

~~~promql
(
  sum by (job) (rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum by (job) (rate(http_requests_total[5m]))
)
and on (job)
(
  sum by (job) (rate(http_requests_total[5m])) > 10
)
~~~

On the right-hand side, `> 10` is a filter; `and` retains the error ratio for matching jobs. **The left-hand value is preserved unchanged**, not multiplied by a Boolean.

Avoid thinking of `and` as a traditional scalar logical operator. PromQL's `and/or/unless` operate on **sets of vector elements by labels**, not simply on non-zero numeric values.

## 7. Vector Matching: Why Can a Valid Division Return Empty?

Operations between **two instant vectors** require a rule to **pair elements by label set**. By default, Prometheus looks for pairs whose corresponding labels/values match under matching rules. If no matching element is found on the right-hand side, the left-hand element generally does not remain in the result of an arithmetic/comparison operation.

### 7.1. Example: One Vector Has an Extra `code` Label

Suppose two subexpressions return:

~~~text
# Side A: HTTP 5xx rate by method and code.
{method="GET",code="500"} 2
{method="POST",code="503"} 1

# Side B: total request rate by method.
{method="GET"} 100
{method="POST"} 50
~~~

If you write:

~~~promql
A / B
~~~

meaning substituting A/B with the real expressions, the elements do not match when the left side has label `code` and the right side does not. The result may be an **empty vector**; PromQL does not automatically infer "join by method".

A one-to-one solution if each `method` has at most one element on side A is:

~~~promql
A / ignoring(code) B
~~~

Side A with `method="GET"` pairs with side B GET, and likewise for POST. Note that `A` and `B` here are **conceptual names for intermediate results used for explanation**, not PromQL variable names you can use directly in a query.

### 7.2. `on` and `ignoring`

Two common modifiers:

| Modifier | Meaning | When to Use |
|---|---|---|
| `on(job, instance)` | Consider only the listed labels when matching | Two vectors have different extra labels but share target identity |
| `ignoring(code)` | Ignore label `code` when matching | One side has an extra status-code label |
| No modifier | Match on default label set | Both vectors already share the same label set after aggregation |

Practical example:

~~~promql
http_requests_total{code="500"}
/
ignoring(code)
http_requests_total{code="200"}
~~~

This is not a proper error-ratio formula: even though it matches, it divides two **cumulative counters** for two statuses rather than error rate over all traffic. Compute `rate()` and aggregate with proper semantics first.

### 7.3. Cardinality in Vector Matching

Default one-to-one matching requires a unique matching pair for arithmetic/comparison operators. When multiple series on one side correspond to one series on the other side, PromQL provides `group_left` and `group_right` modifiers.

Example of two subexpressions:

~~~text
# Left side: errors by service + code
{service="checkout",code="500"} 5
{service="checkout",code="503"} 2

# Right side: total requests by service
{service="checkout"} 100
~~~

To divide each error code by the service total:

~~~promql
A / on(service) group_left B
~~~

`group_left` allows **multiple left-hand elements** to match **one right-hand element** on `service`. The results are 5% for 500 and 2% for 503. Again, A/B are used as **conceptual variables**, not PromQL variable syntax.

A working query, assuming `http_requests_total` has labels `service` and `code`:

~~~promql
sum by (service, code) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
on (service) group_left
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Keep in mind:

- `group_left`: the left side has more series for the same matching key.
- `group_right`: the right side has more series.
- `group_left(label_from_one_side)` can copy additional labels from the **one** side to the result; avoid collisions.
- Many-to-many matching is invalid for operations requiring unique result pairs; the operator will raise a many-to-many matching error.
- Set operators `and/or/unless` use set matching semantics and do **not** use group modifiers.

**Prefer simplification:** many queries do not need `group_left` if you can **aggregate both sides to the same label set** before dividing. Learning to track subexpression labels avoids many matching errors.

### 7.4. Mismatch Differs from Division by Zero

Two symptoms that look similar on a dashboard have different causes:

| Symptom | What Happened? | How to Check |
|---|---|---|
| Two vectors do not match labels | No result element created for unmatched pairs | Run each side independently, compare label sets |
| Denominator is `0` with matching elements | Float division follows IEEE 754; `0/0` gives `NaN`, positive/0 gives `+Inf` | Inspect denominator, check `>0` |
| Denominator has no series | Usually yields no result elements | Use `absent()` and check selector/discovery |
| One side was filtered out | Elements were dropped before reaching division | Temporarily remove comparison/filter to inspect raw vector |

## 8. Aggregation: Turning Many Series into Fewer Series

PromQL supports aggregations such as `sum`, `avg`, `min`, `max`, `count`, `topk`, and others. The output label set depends on `by` or `without`.

Example input:

~~~text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
up{job="db",instance="c"} 1
~~~

| Expression | Result and Type |
|---|---|
| `sum(up)` | **Single-element unlabeled** instant vector, value 2 |
| `sum by(job)(up)` | Instant vector: `{job="api"}=1` and `{job="db"}=1` |
| `count by(job)(up)` | Instant vector: `{job="api"}=2` and `{job="db"}=1` |
| `avg by(job)(up)` | Instant vector: `{job="api"}=0.5`, `{job="db"}=1` |
| `sum without(instance)(up)` | For the illustrative input, yields groups by `job` like `sum by(job)` |

`sum by(job)` keeps only label `job` in the result (where applicable). `sum without(instance)` keeps **all labels other than `instance`**, so it is not always equivalent to `sum by(job)` if the input also carries labels such as `cluster` or `environment`.

### 8.1. `rate` First, `sum` Second

For counters:

~~~promql
sum by (job) (
  rate(http_requests_total[5m])
)
~~~

Is the standard pattern: `rate()` computes per-series rates and can detect counter resets before aggregating.

**Do not** aggregate cumulative counters first and then compute rate as an automatic substitute:

~~~promql
# Not a safe equivalent design.
rate(
  (sum by (job) (http_requests_total))[5m:1m]
)
~~~

The second expression uses a subquery to build a sequence of summed counters per job and then takes `rate()`. If one instance resets while another increases, the post-aggregation sum can mask the reset or create artificial spikes. Additionally, subqueries carry their own execution cost. For counters, **rate before aggregation** is an essential operational principle.

### 8.2. `count` Is Series Count, Not Total Events

~~~promql
count(http_requests_total{job="api"})
~~~

Returns the number of **instant vector elements** matching the selector, not the number of requests.

~~~promql
sum(increase(http_requests_total{job="api"}[5m]))
~~~

Estimates the increase in requests over 5 minutes after handling individual counter resets, assuming the metric contract actually counts requests.

These are two completely different quantities. Confusing `count(metric)` with `sum(metric)` or `increase(metric[...])` can produce wrong business metrics.

## 9. Bottom-Up Walkthrough: Full Analysis of an Error-Rate Expression

This is the capstone example of the lesson. Suppose the metric contract defines:

- `http_requests_total` is a **counter** incremented on every processed HTTP request.
- Label `job` is the application group to aggregate by.
- Label `instance` distinguishes replicas.
- Label `code` is a three-character HTTP status string.
- Series exist and have enough samples in 5 minutes.

We need the **5-minute HTTP 5xx error ratio** by job, for dashboards/alerts.

### 9.1. Target Expression

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
)
/
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

### 9.2. Expression Tree

~~~mermaid
flowchart BT
    A["http_requests_total with code=~'5..'"] --> B["[5m]"]
    B --> C["rate(...) of errors"]
    C --> D["sum by(job): numerator"]
    E["http_requests_total of payment-api"] --> F["[5m]"]
    F --> G["rate(...) of all requests"]
    G --> H["sum by(job): denominator"]
    D --> I["/ : match vectors and divide"]
    H --> I
    I --> J["Error ratio: instant vector"]
~~~

### 9.3. Hypothetical Intermediate Data

Suppose at T, `rate(http_requests_total[5m])` returns the following four series. These are **illustrative intermediate figures** for learning how values combine, not measurements from a real endpoint:

| `job` | `instance` | `code` | Request rate, req/s |
|---|---|---|---:|
| payment-api | a | 200 | 1.0 |
| payment-api | a | 500 | 0.1 |
| payment-api | b | 200 | 0.6 |
| payment-api | b | 503 | 0.1 |

**Step 1 — Select errors:** Selector `code=~"5.."` keeps only the two error series 500 and 503. After `rate()`, the values are `0.1` and `0.1` respectively.

**Step 2 — Total errors by job:**

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
)
~~~

Result:

~~~text
{job="payment-api"} 0.2
~~~

Type: **instant vector**. Unit: **error requests/second**. Labels `instance` and `code` are dropped after aggregation.

**Step 3 — Total requests by job:**

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

Result:

~~~text
{job="payment-api"} 1.8
~~~

Type: **instant vector**. Unit: **requests/second**. The number 1.8 is the sum 1.0 + 0.1 + 0.6 + 0.1.

**Step 4 — Divide the two vectors:** Both have the same label set `{job="payment-api"}`, so they match by default:

\[
\mathrm{error\_ratio}=\frac{0.2}{1.8}\approx0.1111=11.11\%.
\]

Output is a single-element **instant vector**, not a scalar:

~~~text
{job="payment-api"} 0.111111...
~~~

**Step 5 — Apply alert condition:** To detect an error ratio >5%:

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
  )
  /
  sum by (job) (
    rate(http_requests_total{job="payment-api"}[5m])
  )
) > 0.05
~~~

Because 11.11% >5%, the element is **kept with its original ratio value** ≈0.1111. If the condition is not met, the result vector has no element for that job.

### 9.4. Reading Units After Each Step

| Subexpression | Unit | Type |
|---|---|---|
| `http_requests_total` | Cumulative requests | Instant vector |
| `http_requests_total[5m]` | Counter value sequence | Range vector |
| `rate(http_requests_total[5m])` | Requests/second | Instant vector |
| `sum by(job)(rate(...))` | Requests/second per job | Instant vector |
| `error_rate / total_rate` | Dimensionless ratio, 0–1 on valid data | Instant vector |
| `ratio * 100` | Percentage | Instant vector |
| `ratio > 0.05` | Filtered jobs exceeding 5% | Instant vector |

Always note **units** when reviewing a query. Dividing cumulative totals does not equal dividing rates over a window; many chart bugs begin by forgetting to track units.

### 9.5. Adding a Minimum Traffic Condition

If a service has almost no requests, `rate()` can be tiny, or numerator and denominator can both be 0. When denominator =0, the ratio can yield `NaN` if both have 0-valued elements. The solution is to **display or alert only when traffic is sufficient**.

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
  )
  /
  sum by (job) (
    rate(http_requests_total{job="payment-api"}[5m])
  )
)
and on (job)
(
  sum by (job) (
    rate(http_requests_total{job="payment-api"}[5m])
  ) > 0.5
)
~~~

Subexpression reasoning:

1. The left side computes the ratio by job.
2. The right side selects jobs with traffic **above 0.5 requests/second**.
3. `and on(job)` retains the ratio for matching jobs; it does not multiply or alter the ratio value.
4. Without sufficient traffic, the output has no element rather than assuming an error rate of 0.

The 0.5 req/s threshold is only an **example**. In production, choose it based on traffic volume and SLO statistical confidence. You can also require a minimum request count over 10 minutes using `increase()` when semantically appropriate.

### 9.6. When the Numerator Has No Series While the Denominator Does

Suppose instrumentation **only creates the `code="500"` counter after the first error**. If a service has never encountered an error and has not exposed an error series, selector `{code=~"5.."}` may return an **empty vector**. Then:

- The numerator has no element.
- The denominator still has an element.
- Vector division may return no element for the job even when business logic wants to see a 0% error rate.

Do not solve this by blindly "adding `or vector(0)`", because the unlabeled element produced by `vector(0)` may not match `{job="payment-api"}` as intended and risks hiding scrape failures.

A durable solution is to **instrument required dimensions from the start**, or build a fallback conditioned on presence/traffic matching the label set. For example, to treat **no errors** as 0 while still requiring total requests to be present:

~~~promql
(
  sum by (job) (
    rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
  )
  or on (job)
  (
    0 * sum by (job) (
      rate(http_requests_total{job="payment-api"}[5m])
    )
  )
)
/
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

`0 * total_rate` creates a **0 element with the `job` label** when total rate has series. `or on(job)` supplies 0 only if the error side has no corresponding element. If **total requests are also absent**, the fallback generates nothing, preserving the distinction from no data.

**Limitation:** The query can still produce `NaN` when `total_rate=0`. Add a denominator >0 or minimum traffic check as shown earlier. Do not treat this fallback as a comprehensive SLO solution if samples are missing due to scrape or relabeling errors.

## 10. `offset`, `@`, and Subqueries: Shifting Time in One Branch

### 10.1. `offset`: Shifting a Selector Back in Time

~~~promql
rate(http_requests_total{job="payment-api"}[5m] offset 1w)
~~~

At each evaluation timestamp T, the range selector fetches a 5-minute window **at timestamp T−1 week**. This compares current rate with the same period last week.

Comparison:

~~~promql
sum by (job) (rate(http_requests_total{job="payment-api"}[5m]))
-
sum by (job) (rate(http_requests_total{job="payment-api"}[5m] offset 1w))
~~~

Each side is an **instant vector** at query timestamp T, but the second branch reads data **shifted back 1 week**.

`offset` must be placed **immediately after the selector** (or range selector), not arbitrarily attached after `sum(...)`:

~~~promql
# Correct:
sum(http_requests_total{job="payment-api"} offset 5m)

# Syntax error:
sum(http_requests_total{job="payment-api"}) offset 5m
~~~

### 10.2. `@`: Choosing a Fixed Timestamp

~~~promql
http_requests_total{job="payment-api"} @ 1609746000
~~~

`@ 1609746000` pins the evaluation time using a Unix timestamp. With a range selector:

~~~promql
rate(http_requests_total{job="payment-api"}[5m] @ 1609746000)
~~~

The selector is evaluated at the fixed timestamp rather than T varying with the query. `@` and `offset` can be combined; offset is computed relative to the `@` timestamp. This is useful when one branch needs a **reference baseline point** in a query, though read carefully when plotting a range query because the fixed branch may emit the same reference value across many steps.

### 10.3. Subquery: Turning an Instant-Vector Expression into a Range Vector

Normally `[5m]` attaches to a selector. To run **an already-computed instant-vector expression** at multiple timestamps inside PromQL itself, use a **subquery**:

~~~promql
(
  sum by (job) (
    rate(http_requests_total[5m])
  )
)[1h:1m]
~~~

General syntax:

~~~text
<instant-vector-expression>[<range>:<resolution>]
~~~

The subexpression `sum by(job)(rate(...))` normally returns an **instant vector**. The `[1h:1m]` modifier evaluates that expression at 1-minute steps over 1 hour, producing a **range vector** of computed values.

You can then take the maximum over the hour:

~~~promql
max_over_time(
  (
    sum by (job) (
      rate(http_requests_total[5m])
    )
  )[1h:1m]
)
~~~

Layer-by-layer reasoning:

1. `http_requests_total[5m]` → 5-minute range vector at **each inner step**.
2. `rate(...)` → rate instant vector at each inner step.
3. `sum by(job)(...)` → rate instant vector by job at each inner step.
4. `[1h:1m]` → range vector collecting 60 minutes of results at 1-minute resolution.
5. `max_over_time(...)` → instant vector representing the highest observed rate across the 1-hour inner steps.

If `:resolution` is omitted, Prometheus uses the **global evaluation interval** for the subquery according to documentation. Choosing too small a resolution can increase evaluation count and TSDB/CPU load.

### 10.4. Subquery Differs from Grafana's `query_range`

| Concept | Meaning | Result in PromQL |
|---|---|---|
| `metric[5m]` | Range selector on a metric | Range vector |
| `(sum(rate(...)))[1h:1m]` | Subquery evaluating subexpression multiple times | Range vector |
| HTTP `/api/v1/query_range` | Evaluates **root expression** at multiple timestamps | A sequence of instant-vector/scalar results via API; does not turn root into a range vector |
| Grafana step/Min interval | Controls graph/API evaluation points, depending on panel and config | Not the `[5m]` inside `rate()` |

An expression can contain a **range selector inside a subquery** and also execute inside an **outer range query**. There is no contradiction: each layer serves a distinct time role. However, cost can grow rapidly when nesting multiple layers.

## 11. Practicing Subexpression Inspection in Prometheus

A long query should not be debugged as a single monolith. Run **the smallest meaningful expressions** sequentially, inspect type/labels/value, and then compose them.

### 11.1. Six-Step Workflow

For the 5xx error ratio expression in Section 9:

**Step A — Verify source data exists:**

~~~promql
http_requests_total{job="payment-api"}
~~~

Inspect metric name, `job`, `instance`, `code` labels, series count, and scrape status. If there are no series, check `up`, relabeling, metric name, and discovery before editing the formula.

**Step B — Verify range vector has enough samples:**

~~~promql
count_over_time(
  http_requests_total{job="payment-api"}[5m]
)
~~~

This is the **sample count per series** in 5 minutes. `rate()` needs enough points to estimate a rate; a series with only one sample may not produce a rate.

**Step C — Check per-series rate:**

~~~promql
rate(http_requests_total{job="payment-api"}[5m])
~~~

Check for unexpected negative anomalies, missing series, resets, or wrong labels. `rate()` should only be used with counters (including appropriate histogram counters).

**Step D — Inspect numerator and denominator separately:**

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api",code=~"5.."}[5m])
)
~~~

~~~promql
sum by (job) (
  rate(http_requests_total{job="payment-api"}[5m])
)
~~~

Record both results as a **label set → value** table. If the numerator is empty, verify whether any error series exist yet. If the denominator is empty, do not jump to concluding the service has no traffic.

**Step E — Check division and matching:** Compare output labels on both sides. Since both use `sum by(job)`, they match by `job` when sharing the same job. If one side still has `instance`, redesign the aggregation or matching intentionally.

**Step F — Apply filter/alert conditions:** Only after the ratio looks sensible should you add `>0.05`, `and on(job)`, and traffic thresholds. Also test no-data, 0/0, and counter reset cases.

### 11.2. Testing via the HTTP API

Example instant query from a host able to reach Prometheus at `127.0.0.1:9090`:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=up{job="payment-api"}' \
  http://127.0.0.1:9090/api/v1/query
~~~

Example range query:

~~~bash
curl -G -fsS \
  --data-urlencode 'query=sum by (job) (rate(http_requests_total[5m]))' \
  --data-urlencode 'start=2026-12-06T02:00:00Z' \
  --data-urlencode 'end=2026-12-06T02:30:00Z' \
  --data-urlencode 'step=60s' \
  http://127.0.0.1:9090/api/v1/query_range
~~~

These are **illustrative query commands** and do not claim your local host actually runs Prometheus or has data in that time window. Adjust the URL and time range as needed.

In the JSON response, inspect:

- `status`: whether the query succeeded or failed at the API level.
- `data.resultType`: `vector`, `matrix`, `scalar`, or `string` per response format.
- `data.result`: label sets, timestamps, and values.
- `warnings`/`infos` if present: hints that results were dropped/modified due to sample types or other behaviors.

**Common pitfall:** `data.resultType="matrix"` in `query_range` is the **API response format for multiple timestamps**, not a statement that the root PromQL expression is a **range vector**.

### 11.3. Prometheus Expression Browser and Grafana

- Run each subexpression in **Table** view of the Prometheus expression browser to see current labels/values.
- Use **Graph** after narrowing down series count; overly broad queries can be heavy and noisy.
- In Grafana Explore, check data source, time range, step, dashboard variables, and query inspector.
- If an expression works in Prometheus but the panel is blank, check how the panel handles null/NaN/Inf and filters/transformations.
- Do not replace no-data with 0 to hide an absent query branch.

## 12. Common Mistakes When Evaluating Subexpressions

| Symptom | Mistake or Misconception | How to Check/Fix |
|---|---|---|
| `rate(metric)` raises type error | `rate()` requires a range vector | Use `rate(metric[5m])` with a counter |
| `sum(metric[5m])` raises type error | `sum` aggregates an instant vector, not a range vector directly | Use `sum(rate(metric[5m]))` or a suitable `*_over_time` function |
| Subexpressions have data, but division returns empty | Two vectors fail label matching or were filtered out | Run each side, compare label sets; aggregate or use `on/ignoring` |
| `up > 0` hides DOWN targets | Comparison filters out non-matching elements by default | Use `up` to see both states, or `up > bool 0` for 0/1 |
| Alert query with `bool` alerts on healthy targets | Alerting triggers on **element presence**, not non-zero value | Use filter `up==0` or filter the bool result further |
| Error ratio returns `NaN` | Division `0/0` occurred | Compute only when denominator is positive; do not silently turn into 0 |
| Error ratio is absent | Numerator lacks series or denominator missing | Check metric contract, presence, and conditional fallback |
| Request count equals series count | Using `count(metric)` instead of `increase()` | Re-check quantity, unit, and window |
| `rate()` spikes when one instance restarts | Aggregating raw counters before computing rate, or metric identity changed | `rate()` per series first, then `sum()` |
| Graph has gaps while target was previously UP | Stale series, lookback, time range, query filters | Check `up`, `absent`, timestamps, target discovery |
| Range query differs from instant query | Different evaluation timestamps, step, or time range | Run instant query at the exact T of the graph point |
| Subquery is very slow | Small resolution, large range, many series, heavy nested functions | Narrow selector/range, widen resolution reasonably, consider recording rules |
| `histogram_quantile` returns `NaN` or drops series | Histogram has no observations, missing bucket/`le`, or incompatible sample type | Check `_bucket` or native histogram count, warnings, and sample types |
| Comparison result does not look like "True/False" | `>` is a vector filter | Use `bool` when 0/1 is needed, but keep alert logic presence-based |
| `absent(metric)` returns empty | At least one matching series still exists | Tighten selector or use inventory/expected targets checks |

### 12.1. No Data, Zero, and `NaN` Are Not Interchangeable

Suppose `queue_depth{queue="payment"}` disappears from TSDB:

~~~promql
queue_depth{queue="payment"} == 0
~~~

Does not report queue equals 0 because **there is no element to compare**.

~~~promql
absent(queue_depth{queue="payment"})
~~~

Can return one element with value 1 when no series match. This is an **existence check**, not the actual queue value.

A `NaN` sample value, if ingested or produced by an expression, still differs from an absent series. Meanwhile, a stale marker is an internal marker indicating the series is no longer present, not a normal `NaN` sample for arithmetic.

### 12.2. A Minute of Missing Data Differs from a Minute of Value 0

When `query_range` evaluates each T, a step may find no sample within lookback; that step is not automatically filled with a 0 sample. This is why dashboard "fill missing with zero" must be used intentionally according to business semantics.

For example, with traffic:

- **Actually 0 requests in the window:** the counter is still exposed with a constant value and `rate()` can be 0.
- **Counter not yet created:** the selector may be absent, `rate()` has no elements.
- **Scrape failure:** data may become sparse or stale, affecting the rate window.
- **Target no longer exists:** series gone, not request rate = 0.

Each case requires different alerting and interpretation.

## 13. Performance: Every Subexpression Has a Cost

PromQL not only answers "is it right?", it also consumes TSDB CPU, RAM, and IO. Complexity typically depends on:

- **Number of input series** matching the selector.
- **Number of samples in range vectors** and window length.
- **Number of evaluation steps** in HTTP `query_range`.
- **Nested evaluation count** in subqueries.
- **Grouping and vector matching** generating many combinations.
- Sample type: histograms may require bucket processing and reconciling bucket layouts.
- Retention, remote read/backend, and query concurrency.

Simple estimate of evaluation count for a `query_range`:

\[
N_{\mathrm{steps}}\approx
\left\lfloor\frac{\mathrm{end}-\mathrm{start}}{\mathrm{step}}\right\rfloor+1.
\]

For example, a 24-hour query with `step=15s` has roughly **5,761 evaluation steps**. If each point scans many series over `[5m]`, the cost is nontrivial. Adding a `[1h:15s]` subquery causes many inner calculations per outer evaluation step.

### 13.1. Basic Optimization Strategies

1. **Narrow selectors with stable labels:** `{job="payment-api",environment="prod"}` instead of scanning every job unnecessarily.
2. **Choose appropriate windows:** `[5m]`/`[10m]` need enough samples and fit detection latency; too short risks missing data, too long smooths out incidents.
3. **Aggregate appropriately early:** after computing rate per counter, aggregate with `sum by(...)` to reduce elements before expensive matching/functions.
4. **Avoid unnecessary many-to-many and joins:** normalize labels, use `by/on/ignoring` properly.
5. **Avoid excessive resolution in `query_range`:** `step` should match lookback window and screen resolution.
6. **Use recording rules for frequently repeated computations:** when multiple dashboards/alerts recompute the same heavy aggregation.
7. **Monitor warnings and query duration:** these can signal incompatible sample types or overload.

### 13.2. Recording Rules as Named Subexpressions

PromQL lacks local variables like `let numerator = ...` in ordinary syntax, but you can use a **recording rule** to materialize a reused expression's result:

~~~yaml
groups:
  - name: payment-traffic
    interval: 30s
    rules:
      - record: job:http_requests:rate5m
        expr: sum by (job) (rate(http_requests_total[5m]))

      - record: job:http_errors:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{code=~"5.."}[5m])
          )
~~~

Once rules are loaded and have data, dashboards can query:

~~~promql
job:http_errors:rate5m
/
job:http_requests:rate5m
~~~

You still need to handle missing error series and zero denominators just like the original query. Recording rules reduce complex query-time computation, but they **create additional series in TSDB** and have their own evaluation interval; do not use them to hide semantic bugs.

## 14. Self-Check Exercises with Solutions

### Exercise A — Identify Types

Determine the output type of each expression:

~~~promql
42
vector(42)
up{job="api"}
up{job="api"}[5m]
avg_over_time(up{job="api"}[5m])
sum by (job) (rate(http_requests_total[5m]))
~~~

**Answer:** Respectively: scalar; instant vector; instant vector; range vector; instant vector; instant vector.

### Exercise B — Compute Aggregation

Given:

~~~text
up{job="api",instance="a"} 1
up{job="api",instance="b"} 0
up{job="db",instance="c"} 1
~~~

Compute:

~~~promql
sum by (job) (up)
~~~

**Answer:** `{job="api"} 1` and `{job="db"} 1`. `sum` drops `instance` because `by(job)` was specified.

### Exercise C — Operator Precedence

Compare the two expressions:

~~~promql
2 + 3 * 4
(2 + 3) * 4
~~~

**Answer:** 14 and 20. Multiplication has higher precedence than addition.

### Exercise D — Why Does Division Return Empty?

The left side has labels `{job="api",instance="a",code="500"}`; the right side has `{job="api",instance="a"}`. What happens when dividing the two vectors without a modifier?

**Answer:** No match because label sets differ; elements are dropped. You can aggregate both sides to the same label set or use `ignoring(code)` if left-side cardinality permits. Do not add `group_left` without verifying many-to-one cardinality and uniqueness.

### Exercise E — Difference Between Range Query and Range Vector

Run HTTP `query_range` with:

~~~promql
rate(http_requests_total[5m])
~~~

What is the type of `http_requests_total[5m]`, what is the output type of `rate(...)`, and why does the API return multiple points?

**Answer:** Range vector; instant vector; the API evaluates the expression at multiple timestamps spaced by `step` and returns a series of results across those timestamps. An API `matrix` does not mean the root is a range vector.

### Exercise F — Counter Reset

Two instances of a service have increasing counters, and one restarts within 5 minutes. Should you write:

~~~promql
sum by (service) (rate(requests_total[5m]))
~~~

or compute `rate()` after aggregating counters?

**Answer:** **`rate()` first, `sum()` second** to detect resets per series. Aggregating raw counters first can mask resets.

### Exercise G — Absent Numerator

For 5 minutes there are no HTTP 5xx responses and the exporter does not create `code=5xx` series until the first error. Why can `error_rate / total_rate` return no data even though total requests are positive?

**Answer:** The numerator is absent so vector division has no matching pairs. You can pre-initialize zero series at the source or use a fallback based on `total_rate`'s label set together with a positive denominator check. Do not blindly replace all missing data with 0.

### Exercise H — Reading a Subquery

~~~promql
max_over_time(
  (
    sum by (job) (rate(http_requests_total[5m]))
  )[1h:1m]
)
~~~

**Answer:** At each 1-minute step within 1 hour, compute the 5-minute rate for each counter, sum by job, and then take the maximum rate computed across the hour. The root returns an instant vector.

## 15. PromQL Query Review Checklist

- [ ] Clearly identified the operational question and **output unit** (req/s, bytes, seconds, ratio, or series count).
- [ ] Identified whether the metric is a counter, gauge, classic histogram, or native histogram.
- [ ] Selectors match real metrics/labels; do not assume unexposed labels have value 0.
- [ ] Know the evaluation timestamp T, lookback, range window, and API/Grafana `step`.
- [ ] Checked types of **all subexpressions** before combining functions/operators.
- [ ] Used `rate()/increase()` on counters, not gauges unless there is a specific reason.
- [ ] Applied `rate()` **before** `sum()` to handle per-counter resets.
- [ ] Both vectors in binary operations have matching labels; `on/ignoring/group_left/right` are used intentionally.
- [ ] Aware that comparisons `>` **filter** series by default; `bool` returns 0/1 for present elements.
- [ ] Handled zero denominators and absent numerator/denominator without masking scrape failures.
- [ ] Distinguished range selector, subquery, and HTTP `query_range`.
- [ ] Verified `offset`/`@` apply to the intended selector/comparison timestamp.
- [ ] Investigated computation and sample types if encountering `NaN`, `+Inf`, `-Inf`, or histogram warnings.
- [ ] Tested subexpressions in **Table** view before graphing; read API warnings/infos if present.
- [ ] Alert queries include proper traffic/presence checks and are tested against missing data.
- [ ] Broad/many-step/subquery queries have been evaluated for TSDB cost; considered recording rules.

**Key takeaway:** To understand a long PromQL expression, treat it as a **tree of typed transformations**, evaluate **each branch at timestamp T**, and track **type → label set → value → unit** after each step. This approach helps distinguish syntax errors, type mismatches, vector matching issues, absent data, staleness, counter resets, and semantic mistakes before results reach Grafana or alerting rules.

## References

1. [Prometheus — Querying basics: expression types, selectors, offset, @, subqueries, staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
2. [Prometheus — Querying operators: arithmetic, comparison, vector matching and precedence](https://prometheus.io/docs/prometheus/latest/querying/operators/)
3. [Prometheus — Query functions: rate, increase, over_time, histogram and time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
4. [Prometheus — HTTP API: instant query, range query and response types](https://prometheus.io/docs/prometheus/latest/querying/api/)
5. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
6. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
7. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
8. [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/)
