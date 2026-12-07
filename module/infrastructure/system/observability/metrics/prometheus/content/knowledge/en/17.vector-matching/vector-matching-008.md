# Unmatched Series, Zero Denominators, and Missing Results

A Grafana dashboard might show **HTTP 5xx ratio = 4%** for service `checkout` yet display nothing for `catalog`, even though `catalog` handles hundreds of requests per second. Or an error-ratio table shows `NaN` and `+Inf` values while no “service lost data” alert fires at all. A very common root cause is confusing three distinct PromQL situations: **one side lacks a time series to match**, **both sides have series yet the denominator equals 0**, and **labels on the two sides are incompatible so no pair is found**.

Within the **Vector Matching** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, this lesson explains how Prometheus matches elements of **instant vectors**, why results vanish, when to use `on`/`ignoring`/`group_left`, and when a 0 value can be synthesized **conditionally** without masking a scrape/discovery outage. These principles directly apply to PromQL, histograms, recording/alerting rules, remote storage, and Grafana dashboards in real operations.

**Core thesis:** **no series** is not a **series with value 0**; **0/0** is not **missing match partner**; and **`bool` does not turn absent data into 0**. Identify the exact case before “fixing” the query.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish an **empty vector**, float `0`, `NaN`, `+Inf`, and `-Inf` in PromQL outputs.
2. Explain why arithmetic/comparison between instant vectors keeps only elements with **valid matching pairs** by default.
3. Use `on(...)` and `ignoring(...)` to specify matching keys, and know when `group_left` or `group_right` is required.
4. Understand that `group_left` enables many-to-one matching but **does not synthesize missing series**.
5. Know that `bool` emits 0/1 for **matched pairs** only, not 0 for completely absent sides.
6. Use set operators `or`, `and`, `unless`, `absent()`, `absent_over_time()`, and properly labeled zero generation **in the right context**.
7. Write HTTP 5xx ratios that distinguish **zero errors**, **zero requests**, and **no data**; build alerts that avoid false green states.
8. Diagnose missing data caused by label mismatches, scrape/staleness issues, insufficient samples for `rate()`, and float/native histogram type limits.

## 2. Mental Model: A Series Is a Label Set and Sample at a Timestamp

Consider two metrics already normalized to five-minute rates. At a single evaluation timestamp, they have these elements:

```text
# E: HTTP 5xx rate, in requests/s
api_http_errors_per_second{job="checkout",environment="production"} 4
api_http_errors_per_second{job="idle",environment="production"} 0
api_http_errors_per_second{job="orphan",environment="production"} 3

# R: total HTTP request rate, in requests/s
api_http_requests_per_second{job="checkout",environment="production"} 100
api_http_requests_per_second{job="catalog",environment="production"} 40
api_http_requests_per_second{job="idle",environment="production"} 0
```

These are **simulated instant-vector data**, not metrics guaranteed to exist in your system. In real deployments, such series may be produced by recording rules from `rate(http_requests_total[5m])`. Assume groups have only `job` and `environment` as distinguishing labels.

The expression:

```promql
api_http_errors_per_second
/
api_http_requests_per_second
```

means **match each series by labels**, then divide the **paired two float samples**. It does **not** sum all errors divided by the sum of all requests, nor does it join two vectors like a SQL table.

| `job` | Has E? | Has R? | E/R | Result |
|---|---:|---:|---:|---|
| checkout | 4 | 100 | 0.04 | **Series present**, value 0.04 |
| catalog | *Absent* | 40 | Cannot compute | **No result series** |
| idle | 0 | 0 | 0/0 | **Series present**, value `NaN` |
| orphan | 3 | *Absent* | Cannot compute | **No result series** |

When interpreting the dashboard, **`catalog` being absent does not mean `catalog` has 0% errors**; perhaps no errors ever occurred so the Counter series has not appeared yet, or perhaps E-side metrics were filtered out. **`idle` has no traffic**, so `0/0` has no meaningful ratio. **`orphan`** has errors without a denominator; inspect instrumentation/coverage instead of assuming 100%.

## 3. Distinguishing Five Common Result States

| State | Example | Operational meaning |
|---|---|---|
| **Absent element** (*absent series*) | Result vector has no `job="catalog"` | No matching/selected series at this timestamp; caused by an absent side or mismatched labels |
| **Sample with value 0** | `{job="catalog"} 0` | Explicit element present with exact value 0 |
| **`NaN`** | `0/0` | Two floats matched, yet operation is indeterminate |
| **`+Inf`** | `4/0` | Positive numerator, 0 denominator, positive infinity float result |
| **`-Inf`** | `-4/0` | Negative numerator, 0 denominator, negative infinity float result |

**Observation:** `NaN`/`Inf` results are **samples with non-finite values**, distinct from **no sample**. Prometheus uses IEEE 754 floating-point math for float operations. UI tools may hide or specially render these values; check Table view/API output before concluding a line “disappeared.”

### 3.1. Experiment in PromQL Without an Exporter

```promql
# Produces one element with value +Inf.
vector(4) / vector(0)
```

```promql
# Produces one element with value NaN.
vector(0) / vector(0)
```

```promql
# Produces no element: right side filtered out because 0 is not > 0.
vector(4) / (vector(0) > 0)
```

In the third expression, **you cannot say division by 0 happened**: the right-hand comparison returns an empty vector, so no division between samples occurs. That is a completely different cause of a “vanishing line” than `4/0`.

## 4. Default Vector–Vector Operations Are Conditional Matching

When writing:

```promql
A / B
```

Prometheus conceptually executes:

1. Evaluate `A` and `B` at the **same evaluation timestamp** into two instant vectors.
2. Determine each element's **matching key**; by default using relevant labels per one-to-one rules.
3. Look up a matching element on the opposite side with the same key.
4. Perform `/` and emit an output element **only for valid matched pairs**.
5. For elements **without a match**, emit no output under default behavior.

```mermaid
flowchart TB
    A["Instant vector A"] --> M{"Label key has match<br/>in instant vector B?"}
    B["Instant vector B"] --> M
    M -->|"No"| D["No result element"]
    M -->|"Yes"| V{"Check value and<br/>sample type"}
    V -->|"Float: non-zero denominator"| OK["Compute A/B"]
    V -->|"Float: denominator = 0"| NF["NaN / +Inf / -Inf"]
    V -->|"Invalid sample type"| INV["Drop element + annotation"]
```

**Notable detail:** metric names are handled separately from normal labels; in vector–vector arithmetic, the result metric name is normally stripped. Do not infer remaining labels from A/B's metric names; inspect the actual output. Examples below use `sum by(...)` so both sides share the exact labels needed to match.

### 4.1. One Side Vanishing Differs from Division by 0

If `A` has `{job="api"} 10` and `B` lacks `job="api"`:

```text
A {job="api"} = 10
B {job="api"} = <absent>
---------------------------
A / B             <absent>
```

If `B` has value **0**:

```text
A {job="api"} = 10
B {job="api"} = 0
---------------------------
A / B             +Inf
```

There is no basis to treat these two outcomes interchangeably. One is a **coverage/missing-data bug to investigate**, while the other is a **non-finite division** that may stem from genuinely zero traffic.

## 5. When Both Sides Have Differing Labels: `on` and `ignoring`

A frequent failure mode is **both sides having data**, yet lacking **compatible matching label sets**.

Suppose:

```text
left_metric{job="api",instance="a",method="GET"} 3
right_metric{job="api",instance="a"} 20
```

Writing only:

```promql
left_metric / right_metric
```

produces no default one-to-one result because the left has `method` while the right does not. To match on `job` and `instance`:

```promql
left_metric / on (job, instance) right_metric
```

**Valid only when at most one element per side exists for each `(job,instance)` key at a timestamp.** If the left side has both `method="GET"` and `method="POST"` on the same instance, you hit a **many-to-one** case that must be handled as in Section 6.

Depending on label sets, you can use:

```promql
left_metric / ignoring (method) right_metric
```

`ignoring(method)` excludes `method` from the matching key; all other labels (`cluster`, `region`, `namespace`) **still participate**. `on(job,instance)` uses only those two labels, risking accidental cross-environment/cluster joins if `job` and `instance` are not globally unique.

| Modifier | Matching key | Risk |
|---|---|---|
| Undeclared | Labels required by default matching | Easily misses pairs when labels differ across sides |
| `on(job,instance)` | Only `job` and `instance` | Can mix across clusters/envs if key is insufficient |
| `on(job,instance,cluster)` | Three specified labels | Safer when `cluster` is part of identity |
| `ignoring(method)` | All labels except `method` | Still mismatches if any other label differs |

**Do not blindly add `on(job)` to every division** to “save” an empty query. With multiple instances per job, non-unique matching errors out or skews semantics if aggregated carelessly. Inspect label sets on both sides and define the **unit of observation to compare**.

## 6. `group_left` and `group_right` Resolve Cardinality, Not Missing Series

Suppose the left side has multiple series by `method` for one `job,instance`, while the right side has **one total request rate** per instance:

```text
L:
  {job="api",instance="a",method="GET"}  60
  {job="api",instance="a",method="POST"} 40

R:
  {job="api",instance="a"} 100
```

To compute **each method's traffic share of the instance's total requests**:

```promql
sum by (job, instance, method) (
  rate(http_requests_total{job="api"}[5m])
)
/
on (job, instance) group_left
sum by (job, instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

When per-method rates are 60 and 40, the two outputs are:

```text
{job="api",instance="a",method="GET"}   0.60
{job="api",instance="a",method="POST"}  0.40
```

`group_left` lets **multiple left-hand series** match **one right-hand series** sharing the key. If an instance lacks a denominator, **all method series for that instance still remain unmatched** and emit no output. `group_left` **cannot synthesize a denominator of 0, 1, or any default**.

`group_right` is the symmetric case when the right side has multiple series per key. Neither modifier applies to set operators `and`/`or`/`unless`; those have their own set semantics.

### 6.1. Many-to-Many Errors Differ from Missing Series

If multiple elements exist on both sides for the same `job,instance`, PromQL errors with `many-to-many matching not allowed` or `multiple matches ... grouping labels must ensure unique matches`.

This is a **non-unique matching error**, distinct from a valid query returning an empty vector. The fix is not adding `group_left` blindly: ensure the **one side is genuinely unique** via proper aggregation and verify key labels.

Example checking series count per key:

```promql
count by (job, instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

If the value exceeds 1, that can be totally normal when `method`/`status` labels exist; decide which dimensions to aggregate to form a meaningful denominator for division.

## 7. Zero Denominators and IEEE 754: `NaN`, `Inf` Are Not Empty

For two **successfully matched** float samples, division follows floating-point semantics:

| Numerator | Denominator | Float result | Meaning |
|---:|---:|---|---|
| 4 | 100 | `0.04` | 4% ratio |
| 0 | 100 | `0` | 0% ratio with positive denominator |
| 4 | 0 | `+Inf` | No finite ratio |
| -4 | 0 | `-Inf` | No finite ratio |
| 0 | 0 | `NaN` | Indeterminate |
| 4 | *absent series* | *No result* | No pair to divide |

For error ratios, numerators are normally non-negative, though negative floats can arise from subtractions or other metrics. Seeing `Inf`/`NaN` does not mean Prometheus failed to parse or “lost data on its own.”

**Unsafe workaround:**

```promql
# Easily hides zero traffic and distorts low-traffic ratios.
errors_per_second / clamp_min(requests_per_second, 1)
```

At 0.2 req/s, the denominator gets bumped to 1 and the ratio is artificially deflated; at 0/0, the output becomes 0%, making dashboards look “healthy” when **zero requests arrived**. Use `clamp` only when the **mathematical objective itself** calls for a denominator floor, and document it explicitly as an intentional normalization rather than the raw ratio.

### 7.1. Filtering for Positive Denominators Instead of Altering Denominators

Suppose both sides are aggregated to **one series per `job`**:

```promql
(
  errors_per_second / requests_per_second
)
and on (job)
(
  requests_per_second > 0
)
```

`requests_per_second > 0` **filters** out 0-valued elements by default; `and on(job)` keeps the ratio only when that job's denominator is positive. For `job="idle"` with 0/0, the `NaN` element is dropped from the final output. **This does not create ratios for jobs with missing denominators** — those require separate coverage alerts.

When computing ratios across multiple dimensions, preserve the exact label set:

```promql
(
  errors_per_second / on (job, environment) requests_per_second
)
and on (job, environment)
(
  requests_per_second > 0
)
```

Do not mistakenly use `on(job)` if production and staging share job names; define a sufficiently discriminating key from the start.

## 8. `bool` Does Not Turn Missing Match Partners into 0

PromQL comparison operators act as **filters** by default:

```promql
# Returns only series actually having value > 0.
requests_per_second > 0
```

With `bool`, **validly evaluated** elements receive 1 if true and 0 if false:

```promql
# For each existing series: 1 if request rate > 0, 0 if = 0.
requests_per_second > bool 0
```

However, `bool` **does not synthesize a series for a non-existent job**. The difference is even sharper when comparing **two vectors**:

```promql
errors_per_second > bool on (job) requests_per_second
```

Prometheus compares only **matched pairs**. For a job with an error series but no request series (or vice versa), that element **still does not appear in output**, even with `bool`.

| Case | Default `A > B` | `A > bool B` |
|---|---|---|
| Matched pair, comparison true | Keeps left element with original value | Keeps element, value `1` |
| Matched pair, comparison false | Drops element | Keeps element, value `0` |
| **No pair** | **Drops element** | **Still drops element** |

**Never use `bool` as a “coalesce” or missing-data handler.** It only changes how results are represented for **comparisons that actually executed**.

## 9. `or`, `and`, `unless`: Set Operations on Series Presence

The three set operators `or`, `and`, and `unless` operate on **instant vectors** and care about **whether a matching element exists**, never adding/subtracting/dividing sample values.

| Operator | On matching key | Result |
|---|---|---|
| `A or B` | Both A and B exist | Keeps A's element; does not add B's number |
| `A or B` | A absent, B exists | Takes B's element |
| `A and B` | Both A and B exist | Keeps A's element |
| `A and B` | Only one side exists | Keeps nothing |
| `A unless B` | A exists, B absent | Keeps A's element |
| `A unless B` | Both A and B exist | Drops A |

You can attach `on(job,environment)` to set operators to test presence by a key even when the two sides have differing extra labels. However, `or` is **not division**: it does not know “errors” should be divided by “requests” or that “no errors = 0.”

## 10. When Can You Synthesize 0 for a Missing Numerator?

An error Counter may **only be registered when the first error occurs**. Here, a service has traffic yet `errors_total` has never existed: numerator rate is **absent**, denominator rate is **present**. Once you verify that **absent errors strictly means 0 errors under the instrumentation contract**, you can synthesize a **zero carrying the denominator's label set**.

### 10.1. General Formula Preferring Matching Label Sets

Assume:

```text
E = errors_per_second{job,environment}
R = requests_per_second{job,environment}
```

Create a fallback numerator:

```promql
errors_per_second
or on (job, environment)
(
  0 * requests_per_second
)
```

On the sample data:

| Job | Original E | R | Result of `E or on(job,environment) (0*R)` |
|---|---|---|---|
| checkout | 4 | 100 | **4**, prefers real E |
| catalog | *Absent* | 40 | **0**, zero derived from R |
| idle | 0 | 0 | **0**, existing E |
| orphan | 3 | *Absent* | **3**, keeps E even with absent R |

**Critical limitation:** the fallback creates zeros **only for keys present in R**. If R is also absent, there is no job list to mint new labels. `or` here **does not solve missing denominators** and does not detect targets that stopped being scraped.

### 10.2. Ratio with Fallback and Positive Denominator Guard

```promql
(
  (
    errors_per_second
    or on (job, environment)
    (0 * requests_per_second)
  )
  /
  on (job, environment)
  requests_per_second
)
and on (job, environment)
(
  requests_per_second > 0
)
```

On the sample data:

- `checkout`: 4/100 = **0.04**.
- `catalog`: 0/40 = **0** (*only when business guarantees zero errors occurred and the Counter wasn't registered*).
- `idle`: 0/0 = `NaN` before `and`, then **dropped from ratio** because R is not positive.
- `orphan`: **no ratio** because R is absent; investigate coverage.

This is **not a pattern to apply unconditionally to every metric**. If errors are uninstrumented, dropped by relabeling, or recorded under another metric name, forcing missing numerators to 0 hides outages. Always also inspect `up`, target inventory, metric definitions, and error instrumentation completeness.

### 10.3. Why Is `or vector(0)` Usually Wrong Across Multiple Jobs?

```promql
# NOT how to create a separate zero for each missing job.
errors_per_second or vector(0)
```

`vector(0)` creates **one element with no `job`/`environment` labels**. When the errors vector spans multiple jobs, it does not replicate zeros into `{job="catalog"}`, `{job="idle"}`, etc. Instead it appends an unlabeled element, creating a “nameless” series on dashboards.

`0 * requests_per_second` differs because it **preserves each request-rate element's label set** (barring metric-name rules), generating zeros accurately against the **denominator's inventory**. Still confirm the denominator has complete series and reliably identifies jobs before applying it.

## 11. HTTP 5xx Ratio Formula with Real Metrics

Suppose an application exports `http_requests_total{job,environment,instance,status,method,...}`. To compute the production **HTTP 5xx ratio** by `job` and `environment`:

### 11.1. Build the Denominator First

```promql
sum by (job, environment) (
  rate(
    http_requests_total{environment="production"}[5m]
  )
)
```

This is **total requests/s per job/environment**, summing across all statuses, methods, and instances (matching your instrumentation model). If the same request is recorded multiple times by multiple instrumentation points, it can double-count: verify data quality.

### 11.2. Build the 5xx Numerator

```promql
sum by (job, environment) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5[0-9]{2}"
    }[5m]
  )
)
```

If a job has never had a 5xx status series, the numerator may **lack an element for that job**; it will not automatically emit a 0 sample. If a 5xx series already exists yet did not increment during the window, `rate()` normally yields **0**, not missing data. Distinguish the two cases.

### 11.3. Build the Ratio with Denominator-Keyed Zero Fallback

```promql
(
  (
    sum by (job, environment) (
      rate(
        http_requests_total{
          environment="production",
          status=~"5[0-9]{2}"
        }[5m]
      )
    )
    or on (job, environment)
    (
      0 *
      sum by (job, environment) (
        rate(
          http_requests_total{environment="production"}[5m]
        )
      )
    )
  )
  /
  on (job, environment)
  sum by (job, environment) (
    rate(
      http_requests_total{environment="production"}[5m]
    )
  )
)
and on (job, environment)
(
  sum by (job, environment) (
    rate(
      http_requests_total{environment="production"}[5m]
    )
  ) > 0
)
```

This expression:

1. Computes a 5xx rate numerator by `job`/`environment`.
2. Adds **zero for jobs having a denominator yet no numerator**.
3. Divides by total request rate **on the exact same matching key**.
4. **Retains only ratios with total request rate > 0**, avoiding reporting 0% for 0/0.

It is long and repeats the denominator multiple times; for frequently used dashboards/alerts, consider recording rules (Section 15). **Do not** mistakenly add `on(instance)` here because both sides already ran `sum by(job,environment)` and no longer have `instance`.

## 12. Do Not Fabricate “0% Errors” When Data Is Missing

An operational status view must distinguish clearly:

| Observation | Proper explanation | Suggested display |
|---|---|---|
| Requests/s > 0, errors/s = 0 with sample | Traffic present, measured **0 errors** in window | 0% |
| Requests/s > 0, errors/s absent yet metric guaranteed **emitted only after first error** | Absent error series implies 0 errors per contract | **Conditional** 0%, with coverage checks |
| Requests/s = 0 and errors/s = 0 | Zero traffic in window, ratio undefined | **N/A — no traffic** |
| Requests/s completely absent | Cannot measure denominator | **No data / Unknown** |
| Errors/s > 0 yet requests/s absent | Missing or inconsistent data | **Unknown — investigate** |
| `up=0` | Prometheus still tracks target yet scrape failed | **Scrape failed** |
| No `up` for expected target | Target dropped from discovery/relabeled or lacks live samples | **Target missing / Unknown** |

**Zero traffic** and **zero traffic observations** are two different states. If an SLO applies only when traffic exists, show `N/A` outside those periods; if availability must be tracked continuously over time, add synthetic probes, expected inventory, and a dedicated metric instead of overloading HTTP 5xx ratios.

### 12.1. Why an Error-Ratio Alert Alone Is Insufficient

```promql
job:http_5xx:ratio5m > 0.05
```

will not evaluate groups **lacking a ratio series**. If scraping fails or the denominator vanishes, the alert **fails to fire**, and previously firing alerts resolve to inactive when the vector becomes empty. Maintain separate alerts for:

- Scrape errors on active targets: `up == 0`.
- Entire job disappearance: `absent(up{job="api"})` where appropriate.
- Missing individual target/replica: expected inventory **compared against** live targets.
- Unexpected zero traffic: based on baseline/system expectations (not every service requires continuous traffic).

## 13. `absent()` and `absent_over_time()`: Detecting Missing Series

`absent(v)` detects when **an entire instant-vector expression has zero elements**:

```promql
absent(up{job="checkout"})
```

It returns **a single element with value 1** if input is empty; if **any series** matches input, it returns an empty vector. Prometheus attempts to infer some output labels from the selector, though it cannot invent missing instance details when the input filters only on `job`.

`absent_over_time` asks whether a **time window** had zero samples altogether:

```promql
absent_over_time(up{job="checkout"}[10m])
```

This emits a signal only when **no sample at all** exists for the selector across the full ten-minute window; it will not catch one missing replica while sibling replicas remain active.

### 13.1. Wrong Way to Detect Individual Missing Replicas

```promql
# Only answers whether job checkout still has at least one up series.
absent(up{job="checkout"})
```

If four replicas are expected and three remain, `absent(up{job="checkout"})` stays empty; there is no “partial job absent.” To detect individual missing targets, you need a **source of truth for expected targets**.

Suppose `expected_target_info` is an **inventory Gauge** emitting one value-1 series per `job,instance` required to exist:

```text
expected_target_info{job="checkout",instance="checkout-1"} 1
expected_target_info{job="checkout",instance="checkout-2"} 1
expected_target_info{job="checkout",instance="checkout-3"} 1
```

To find targets **completely missing from `up`**:

```promql
expected_target_info{job="checkout"}
unless on (job, instance)
up{job="checkout"}
```

To find targets **not currently UP**, covering both `up=0` and vanished series:

```promql
expected_target_info{job="checkout"}
unless on (job, instance)
(
  up{job="checkout"} == 1
)
```

`unless` is **presence-based set difference**, not a direct comparison of inventory Gauge values against `up`. In the second expression, `up == 1` **filters** for successfully scraped targets first; expected targets absent from that success set are retained. Remember `expected_target_info` must be maintained **independently and reliably**; if the inventory itself disappears during a Prometheus failure, the alert goes empty too.

## 14. Staleness, Lookback, Rate Windows, and Source Data Loss

A division output can disappear **even when the query text never changed**:

1. Target removed from service discovery or dropped by `relabel_configs`: target is no longer scraped.
2. Target exists yet scrape fails: `up` can be 0 while application metrics receive no new samples.
3. Prometheus marks a series **stale** once it stops being scraped; instant selectors after the staleness marker no longer return it.
4. For timestamped ingestion or certain cases lacking stale markers, instant selectors look back up to the **lookback delta** (typically 5m default), creating a gap between “scrape failed” and “series vanished.”
5. `rate(counter[5m])` needs sufficient Counter samples inside the window; freshly started targets or long scrape gaps can leave the rate vector **empty**, not rate 0.
6. Metric relabeling or app label renames can leave numerator/denominator **without a shared matching key**.

```mermaid
flowchart LR
    SD["Service discovery"] --> S["Scrape"]
    S --> REL["Metric relabeling"]
    REL --> TSDB["TSDB samples"]
    TSDB --> L["Left vector"]
    TSDB --> R["Right vector"]
    L --> M{"Same label key +<br/>same eval timestamp?"}
    R --> M
    M -->|No| DROP["Absent result"]
    M -->|Yes| OP["Compute value"]
```

Do not “patch” empty results at the PromQL layer before inspecting **source metrics**. If one side is dropped by target relabeling or an exporter renames labels, an `or` zero fallback turns data loss into normal-looking metrics.

### 14.1. Layer-by-Layer Verification Queries

```promql
# Are active targets scraping successfully?
up{job="api"}
```

```promql
# Which series and labels exist on the raw Counter?
http_requests_total{job="api"}
```

```promql
# Do enough series remain after rate()?
rate(http_requests_total{job="api"}[5m])
```

```promql
# Grouped denominator.
sum by (job, environment) (
  rate(http_requests_total{job="api"}[5m])
)
```

```promql
# 5xx numerator with the exact same grouping.
sum by (job, environment) (
  rate(http_requests_total{job="api",status=~"5[0-9]{2}"}[5m])
)
```

Compare labels **on both post-aggregation vectors** before writing `/`. If one side is empty, determine **why** rather than reflexively adding `group_left` or `vector(0)`.

## 15. Recording Rules Separating Measurements, Ratios, and Availability

A production design can separate three layers: **request rate**, **error rate with cautious fallback**, and **ratio only when denominator > 0**. Illustrative example:

```yaml
groups:
  - name: checkout-rates
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job, environment) (
            rate(
              http_requests_total{environment="production"}[5m]
            )
          )

      - record: job:http_errors:rate5m
        expr: |
          sum by (job, environment) (
            rate(
              http_requests_total{
                environment="production",
                status=~"5[0-9]{2}"
              }[5m]
            )
          )
          or on (job, environment)
          (
            0 * job:http_requests:rate5m
          )

      - record: job:http_5xx:ratio5m
        expr: |
          (
            job:http_errors:rate5m
            / on (job, environment)
            job:http_requests:rate5m
          )
          and on (job, environment)
          (
            job:http_requests:rate5m > 0
          )

  - name: checkout-alerts
    interval: 1m
    rules:
      - alert: CheckoutHttpErrorRatioHigh
        expr: |
          (
            job:http_5xx:ratio5m{
              job="checkout",
              environment="production"
            } > 0.05
          )
          and on (job, environment)
          (
            job:http_requests:rate5m{
              job="checkout",
              environment="production"
            } > 1
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "High HTTP 5xx ratio on {{ $labels.job }}"
          description: "5xx ratio exceeded 5% with load > 1 req/s for 10 minutes."
```

**Explanation:**

- The request-rate rule keeps one series per `job,environment` with data.
- The error-rate rule fills zero only when the numerator is absent **while the denominator has a series**. Valid only if missing numerator genuinely means “no errors yet” per metric contract.
- The ratio rule uses `and` to **avoid recording ratios during no-traffic**; this is deliberate rather than assuming 0% errors.
- The high-ratio alert includes a minimum throughput threshold to prevent noisy alerts on tiny traffic. Thresholds of 5%, 1 req/s, and 10m are **examples**; tune them to real SLOs and traffic profiles.
- Rule groups follow evaluation order; after creation or reload, recording rules take a few evaluation cycles to populate. Verify with `promtool check rules` and inspect rule status after reload.

### 15.1. Maintain Independent Alerts for Missing Data

```yaml
groups:
  - name: checkout-observability
    interval: 1m
    rules:
      - alert: CheckoutTargetScrapeDown
        expr: up{job="checkout"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Scrape failed at {{ $labels.instance }}"

      - alert: CheckoutJobSeriesMissing
        expr: absent(up{job="checkout"})
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "No up series remaining for job checkout"
```

The first alert catches targets **still active yet failing scrapes**. The second catches **loss of all `up` series** for the job. Neither automatically catches **one missing replica** if other replicas remain; use an expected inventory source and `unless` as in Section 13.

**Do not create a “missing ratio” alert using only `absent(job:http_5xx:ratio5m)` without accounting for traffic and inventory**: the ratio is deliberately omitted when traffic=0, so its absence is not automatically an outage.

## 16. Native Histograms and Invalid Sample Types

The examples above assume **both numerator and denominator are float rates**. Modern PromQL also supports **native histogram samples**, and operators do not support every float/histogram combination the way standard float math works.

Example:

```promql
# Native histogram count converted to a float rate suitable for ratios.
histogram_count(
  rate(http_request_duration_seconds{job="checkout"}[5m])
)
```

Dividing a float by a native histogram denominator, or dividing two histograms, can be an **invalid operation** for the sample types, causing elements to be **dropped with an info-level annotation**. That is another reason a query loses series **even when label sets match**. When querying native histograms, check API warnings/infos and actual sample types rather than labels alone.

In standard ratios from classic Counters:

```promql
rate(http_requests_total[5m])
```

outputs are float samples, so standard `0/0`, `4/0`, and matching rules apply. **Never assume** migrating classic → native histograms preserves identical metric names, sample types, and queries.

### 16.1. `fill` Modifiers Vary by Version

Some newer Prometheus versions offer **experimental** `fill(...)`, `fill_left(...)`, and `fill_right(...)` modifiers for vector arithmetic under `--enable-feature=promql-binop-fill-modifiers`. They replace default **no-match** behavior by inserting a default float sample on the chosen side.

**Do not use experimental syntax as a default in production recording rules** without verifying version, feature flag, and business semantics. Regardless, filling a `0` denominator yields `+Inf`; nor can `fill` create series when **both sides are absent**. The `or on(...) (0 * denominator)` technique above uses standard PromQL operators, while still requiring missing-data safeguards.

## 17. Grafana: Distinguishing No Data, 0, and NaN

Grafana may render gaps for missing samples or `NaN`/`Inf`, or transform nulls per panel settings. **Never infer backwards from a blank gap on a graph that “the service had 0% errors.”**

When a ratio panel has gaps:

1. Open **Query Inspector** to see the exact PromQL after variable interpolation and which datasource is queried.
2. Run an **instant query** at the problematic timestamp in the Prometheus Expression Browser in Table view.
3. Inspect **numerator** and **denominator** separately at the same timestamp and labels.
4. Check the keys used in `on(...)`/`ignoring(...)`; confirm unique cardinality and sample types.
5. If the denominator is 0, panels should show **N/A / no traffic**, not silently appear “healthy.”
6. If targets are missing, check `up`, Service Discovery, Targets, scrape errors, and expected inventory.
7. Enable **Connect null values** or `No value` overrides only after understanding data semantics; those are display options, **not fixes to PromQL meaning**.

When dashboards show SLOs, split out three panels or fields: **error ratio during active traffic**, **actual request volume**, and **collection/coverage health**. That way a pretty ratio never hides a service that stopped receiving traffic or became invisible to Prometheus.

## 18. Troubleshooting Matrix and Workflow

| Symptom | Common cause | What to do |
|---|---|---|
| Numerator exists, denominator exists, ratio empty | Labels mismatch; wrong `on/ignoring` | Inspect post-`sum by` label sets; pick discriminating key |
| Numerator exists, denominator empty | Total requests not scraped, exporter bug, relabeling | Inspect raw metrics, `up`, Targets; never set denominator to 0 |
| Denominator exists, numerator empty | Error Counter never initialized or instrumentation missing | Verify metric contract; add zero-fallback only when justified |
| Both sides empty | Job lost targets, too few `rate` samples, bad selector | Check `up`, scrape history, inventory, and query timestamp |
| Ratio `NaN` | Matched floats have 0/0 or upstream `NaN` | Check sample values; filter denominator > 0 if business requires |
| Ratio `+Inf` | Numerator > 0, denominator = 0 | Investigate inconsistent metric sources; do not hide with `clamp` |
| Ratio `0` | Both sides matched, numerator 0, positive denominator | Valid 0% error rate if metrics have full coverage |
| `group_left` still returns empty | One side still absent or key mismatch | Group modifiers do not perform outer joins |
| `many-to-many matching not allowed` | Matching key non-unique on both sides | Aggregate to build a true one side or revise key |
| `bool` still drops series | No matching partner element | `bool` only transforms values of paired comparisons |
| `or vector(0)` creates unlabeled group | `vector(0)` lacks `job`/`environment` | Use a reliable label-set source to generate per-group zeros |
| Ratio disappears after deploy | Labels changed, metric renamed, fresh Counter, stale samples | Compare instrumentation, metric relabeling, and 5m rate windows |
| Query has sample-type annotation | Unsupported float/histogram operation | Read annotations and apply proper conversion |
| Error ratio shows 0% during scrape outage | Overbroad fallback or frontend null-to-zero fill | Separate coverage alerts and remove “all nulls = 0” settings |

### Six-Step Debugging Process

1. **Verify timestamp:** run an instant query at the exact Grafana timestamp; check panel step and lookback/staleness.
2. **Verify sources:** inspect individual Counters, `rate()`, and `up` to see which side is absent vs. actually 0.
3. **Verify keys:** run `count by(job,environment)` and compare post-aggregation labels of both vectors.
4. **Verify operation:** test `A / on(job,environment) B` raw without fallbacks; distinguish `NaN`/`Inf`/empty.
5. **Add conditional fallback:** only if the contract confirms absent error series means zero errors; key zeros from denominator rather than an unlabeled global zero.
6. **Check coverage:** track missing targets, scrape failures, 0 traffic, and missing traffic samples separately; update dashboards/alerts to prevent false greens.

## 19. Practice Exercises: Predict, Reproduce, and Fix Vanishing Results

### Part A — Reasoning Across Four Jobs

Revisit the simulated dataset table in Section 2. Predict:

| Job | E | R | `E/R` | `(E or on(job,environment) 0*R)/R` | Keeping only R > 0 |
|---|---:|---:|---|---|---|
| checkout | 4 | 100 | 0.04 | 0.04 | 0.04 |
| catalog | absent | 40 | absent | 0 | 0 |
| idle | 0 | 0 | NaN | NaN | absent |
| orphan | 3 | absent | absent | absent | absent |

Do not treat `catalog=0` as definitively accurate in business terms without verifying why the error metric is absent.

### Part B — Build Labeled Vectors Directly in PromQL

In the Prometheus Expression Browser, test **without an exporter** using `vector()` and `label_replace()`. Each `vector(n)` produces one float element, to which we attach a `job` label to construct a multi-job vector:

```promql
# E: checkout=4, idle=0, orphan=3.
label_replace(vector(4), "job", "checkout", "__name__", ".*")
or
label_replace(vector(0), "job", "idle", "__name__", ".*")
or
label_replace(vector(3), "job", "orphan", "__name__", ".*")
```

```promql
# R: checkout=100, catalog=40, idle=0.
label_replace(vector(100), "job", "checkout", "__name__", ".*")
or
label_replace(vector(40), "job", "catalog", "__name__", ".*")
or
label_replace(vector(0), "job", "idle", "__name__", ".*")
```

Note `vector(n)` has no `__name__`, regex `".*"` still matches the empty source string, and `label_replace()` sets `job` to the fixed replacement string. Under `or`, the four `job` values stay distinct by label set.

**Practice:** Copy both full expressions as `E` and `R` to compute `E/R`; compare against table 19A. Because E and R are expressions, wrap each in parentheses on either side of `/`. Simple isolated example:

```promql
label_replace(vector(4), "job", "checkout", "__name__", ".*")
/
label_replace(vector(100), "job", "checkout", "__name__", ".*")
```

yields 0.04. Change the denominator to `vector(0)` to observe `+Inf`, then change the numerator to `vector(0)` to observe `NaN`. Empty one side completely with `vector(0) > 0` to observe an **empty vector**.

### Part C — Testing `bool` and Missing Pairs

```promql
# Element exists, comparison false => returns 0 due to bool.
vector(0) > bool 0
```

```promql
# Right side has no element => bool does not create 0.
vector(4) > bool (vector(0) > 0)
```

Compare against `vector(0) > 0` (empty) and `vector(0) > bool 0` (element with value 0). Write a one-sentence explanation for each case.

### Part D — Testing on a Real HTTP Counter

1. Choose a real request Counter metric, e.g., `http_requests_total` or your app/Spring Boot variant.
2. Verify `job`, `environment`, `status`, and `instance` labels on `/actuator/prometheus` or the exporter endpoint.
3. Run numerator and denominator from Section 11 separately using `rate()` and `sum by(job,environment)`.
4. Confirm each job actually pairs up and whether denominators are positive or 0.
5. Test raw ratio; then add conditional zero-fallback and `and` on denominator > 0.
6. Compare dashboard/PromQL outputs before and after; note **which jobs were added from the denominator** and which were dropped for zero traffic.
7. If a job vanishes completely, check `absent(up{job="..."})` and expected inventory before approving value-filling.

### Part E — Testing Missing Targets

In a lab, use a controllable existing target:

1. Confirm `up=1` when scrapes succeed.
2. Cause a controlled exporter failure (never touching production): observe `up=0` while `rate(metric[5m])` gradually loses samples.
3. When the target is removed from discovery, contrast **UP/DOWN target** with **target absent from `up`**.
4. Confirm the SLO ratio stops having data and scrape/inventory alerts surface the outage.
5. Restore the target and verify `rate()` needs at least a few Counter samples to resume and stabilize.

### Self-Check Questions

1. **What does `4/0` return for two matched float samples?** `+Inf`, not an empty vector.
2. **What does `0/0` return?** `NaN`.
3. **What happens with an existing numerator and absent denominator series?** Default matching emits no result element.
4. **Does `bool` produce 0 for a missing match partner?** No.
5. **Does `group_left` act as an outer join and fabricate denominators?** No.
6. **Does `or vector(0)` create one zero per job?** No, because `vector(0)` lacks per-job labels.
7. **What structure builds a per-job zero fallback?** `E or on(job) (0*R)` when R has series and absent E is confirmed 0 per contract.
8. **If denominator rate is 0 and error rate is 0, is the error ratio 0%?** No; `0/0` is indeterminate.
9. **Does `absent(up{job="api"})` catch losing one out of five replicas?** No, as long as any series for that job remains.
10. **Can `unless on(job,instance)` help find targets missing series?** Yes, when the left side is a reliable, independent inventory.

## 20. Checklist Before Deploying Ratios/Joins to Production

| Item | Passing criteria |
|---|---|
| Calculation goal | Distinguished ratio, throughput, comparison, and membership |
| Units | Numerator/denominator share compatible units and rate windows |
| Matching key | `on`/`ignoring` uses uniquely identifying labels without crossing clusters/envs |
| Cardinality | `group_left`/`group_right` used strictly for many-to-one with unique one side |
| Missing numerator | Clear instrumentation contract verified before synthesizing 0 |
| Missing denominator | Never force denominators to 0 or 1 to make ratios look clean |
| Zero denominator | N/A / no-traffic policy defined, guarded with `R > 0` if needed |
| NaN/Inf | Handled and investigated; not confused with empty vectors |
| bool | Understood to transform only matched comparison outcomes |
| No data | Scrape/missing-target alerts deployed independently from ratios |
| Rate | Counters wrapped in `rate` per series before `sum` |
| Grouping | Numerator and denominator share identical `by(...)` before division |
| Sample type | Checked float vs. native histogram and API warnings |
| Grafana | Nulls not blindly filled with zero; Query Inspector checked |
| Recording rules | Names, label sets, cadence, and testing workflow defined |
| Performance | Selectors properly scoped; aggregation bounds cardinality |
| Change control | Compared pre/post-deploy outputs and verified scrape-gap behavior |

## 21. Official Documentation

- [Prometheus — Operators: Vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching): one-to-one, `on`, `ignoring`, `group_left`/`group_right`, unmatched behavior.
- [Prometheus — Operators: Arithmetic and comparison](https://prometheus.io/docs/prometheus/latest/querying/operators/#arithmetic-binary-operators): division, zero denominators, `bool`, sample types, metric names.
- [Prometheus — Operators: Logical/set](https://prometheus.io/docs/prometheus/latest/querying/operators/#logical-set-binary-operators): `and`, `or`, `unless` on vector element presence.
- [Prometheus — Operators: Experimental fill modifiers](https://prometheus.io/docs/prometheus/latest/querying/operators/#filling-in-missing-matches): experimental `fill`/`fill_left`/`fill_right` behavior, feature flag, and limits.
- [Prometheus — Query functions: absent](https://prometheus.io/docs/prometheus/latest/querying/functions/#absent): detecting when a selector returns zero elements.
- [Prometheus — Query functions: absent_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/#absent_over_time): data absence over a time range.
- [Prometheus — Querying basics: Staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness): lookback, stale markers, and series disappearance.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precomputing rate/ratio expressions.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, and handling alert states.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): inspecting vector results, warnings/infos, and execution errors.

**Remember:** In vector–vector operations, Prometheus defaults to keeping **only elements with valid matching keys**. When one side is absent, **results vanish**; when two floats match with a `0` denominator, results are **`NaN` or `±Inf`**. `on`/`ignoring` fixes the **matching key**, `group_left` handles **cardinality**, and `bool` changes **matched comparison output values** — none of these treat missing data as zero. Synthesize zeros only when data semantics allow it, and always monitor **no traffic, scrape failures, and missing targets** separately from error ratios.
