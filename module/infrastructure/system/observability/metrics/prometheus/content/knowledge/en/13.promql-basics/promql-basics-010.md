# Distinguishing Empty Vectors, Zero Values, and `NaN` Results

## 1. Why Do Three Similar-Looking Results Have Completely Different Meanings?

A Grafana dashboard shows **No data** on an HTTP error-ratio panel. One operator concludes "no errors, so it's 0". Another sees `NaN` in a stat cell and assumes Prometheus stopped scraping. Both conclusions can be wrong.

In PromQL, you must distinguish:

1. **Empty vector:** at query time, zero time-series elements satisfy the expression—denoted conceptually as `{}` meaning *empty result set*; do not confuse this with an empty label set `{}` on a single populated element.
2. **Zero value (`0`):** a time-series element exists with labels and a timestamp, and **its sample value genuinely equals 0**.
3. **`NaN` (Not a Number):** a special floating-point result that cannot be represented as a finite number, typically from undefined arithmetic, `NaN` input data, or function edge cases.

This distinction determines how you read `up`, Counters/Gauges, HTTP error rates, latency histograms, Grafana panels, and **recording/alerting rules**. It also shapes metric design, discovery/relabeling troubleshooting, TSDB inspection, and root-cause analysis for missing data.

This lesson belongs to the **PromQL Basics** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module: operating Prometheus from scraping, discovery, relabeling, and label design to PromQL, TSDB, Grafana, rules, and performance/cardinality tuning. Its goal is recognizing that **whether an element is present** and **what numeric value it carries** are two separate questions.

After this lesson, you will be able to:

- Read instant vector/range query results and distinguish empty, `0`, `NaN`, and `+Inf`.
- Diagnose `No data` across source metrics, scrapes, staleness, labels, or vector matching.
- Identify legitimate zeros from Gauges or `rate()` without fabricating series when data is missing.
- Use `absent()`, `absent_over_time()`, `present_over_time()`, `count_over_time()`, and `bool` properly.
- Write queries and recording/alerting rules that avoid hiding lost monitoring or triggering false alarms.
- Verify behavior via the Prometheus UI and HTTP API without generating production test data.

## 2. First: Understanding the Shape of an Instant Vector

PromQL has `scalar`, `string`, `instant vector`, and `range vector` types. In this lesson, examples primarily use **instant vectors containing float samples**. Each element of an instant vector carries a **label set** and a **sample value** at the evaluation timestamp.

Suppose two targets exist:

~~~text
up{job="api",instance="api-a:8000"} 1
up{job="api",instance="api-b:8000"} 0
~~~

This is a two-element instant vector. `1` and `0` are **values**, not labels; `job` and `instance` are labels distinguishing the two series.

### 2.1. Core Comparison Table

| State | Instant Query Table View | Element Present? | Numeric Value? | Operational Meaning |
| --- | --- | --- | --- | --- |
| **Empty vector** | No rows in result table | **No** | No sample to read | No series yet, filtered out, stale, unmatched, or insufficient samples |
| **Zero sample** | `metric{job="api"} 0` | **Yes** | Yes, equals `0` | Measurement/expression genuinely evaluated to 0 at this timestamp |
| **`NaN` sample** | `metric{job="api"} NaN` | **Yes** | Special float value `NaN` | Undefined calculation or source emitted `NaN` |
| **`+Inf` sample** | `metric{job="api"} +Inf` | **Yes** | Positive infinity | Often division of a positive number by 0 |

**Notation note:** `{}` sometimes denotes an **empty label set** on a single element—for example `vector(0)` has labels `{}` and sample `0`. That is **not an empty vector**. An empty vector means **zero elements**; in the HTTP API, an instant query returns `result: []`.

### 2.2. Examples You Can Run Directly in Prometheus

~~~promql
# Exactly one unlabeled element with value 0.
vector(0)

# Exactly one unlabeled element with value 1.
vector(1)

# One element with value NaN from 0 divided by 0.
vector(0 / 0)

# One element with value +Inf.
vector(1 / 0)

# Usually empty if no such job is configured.
up{job="job-khong-duoc-cau-hinh"}
~~~

In the final example, the job name is a dummy label for testing an unmatched selector; if a target happened to use that name, the result would not be empty. In the two division expressions, PromQL applies IEEE 754 floating-point semantics: `0 / 0 = NaN` and `1 / 0 = +Inf`; it never coerces them to 0.

## 3. An Empty Vector Means "No Elements", Not "One Element Equal to 0"

An instant-vector selector may return zero elements for many reasons:

- Metric name does not exist or is not instrumented.
- Label filters do not match, e.g., wrong `job` or `environment`.
- Target was never configured/discovered, or was dropped by target relabeling.
- Target vanished, series was marked stale, or latest sample fell outside lookback.
- Metric is only created on first occurrence of an event, e.g., a 5xx Counter has not initialized `status="500"`.
- Filtering comparison eliminated all elements.
- Two vectors in an arithmetic operation share no matching label sets.
- Window functions like `rate()` lack enough valid samples in the range.

**Never guess the cause from an empty result alone.** An absent series can be normal instrumentation behavior or a sign that your monitoring pipeline broke.

### 3.1. Empty Queries at the Selector Layer

~~~promql
http_requests_total{job="api",environment="staging"}
~~~

If zero elements return, test in order:

~~~promql
http_requests_total

http_requests_total{job="api"}

up{job="api"}
~~~

If raw metrics exist yet filtering by `environment` returns empty, inspect target labels in `static_configs`, service discovery, or `relabel_configs`. If `up` is also empty, the job/target may not exist or was dropped by relabeling. If `up = 1` yet the raw metric is missing, check `/metrics`, metric names, label creation timing, and `metric_relabel_configs`.

### 3.2. Aggregating an Empty Set

~~~promql
sum(http_requests_total{job="job-khong-duoc-cau-hinh"})

count(http_requests_total{job="job-khong-duoc-cau-hinh"})
~~~

In normal instant queries, **`sum()` and `count()` over an empty input vector also return an empty vector**, rather than creating a `0` element. This differs from `SUM` intuition in some other data tools.

Conversely:

~~~promql
count(vector(0))

sum(vector(0))
~~~

`count(vector(0))` returns `1` because **one** element exists even though its value is 0. `sum(vector(0))` returns `0` because that element's value is 0.

### 3.3. Vector Matching Can Drop Results

Suppose:

~~~text
requests{service="checkout",status="200"} 100
requests{service="checkout",status="500"}   5
~~~

The division below can yield an empty vector:

~~~promql
requests{status="500"} / requests{status="200"}
~~~

Why: binary arithmetic between instant vectors evaluates only pairs **matching under vector-matching rules**. These two series differ on `status`, so no match occurs even though both numerator and denominator hold elements.

To compute a service-level ratio, remove `status` with compatible aggregation:

~~~promql
sum by (service) (requests{status="500"})
/
sum by (service) (requests{status="200"})
~~~

This snippet illustrates matching only; a **proper error ratio** normally divides errors by **total requests**, not just 200 requests. Moreover, for Counters, apply `rate()`/`increase()` before `sum()`. Key point: **no match → no elements**, not `NaN` from numeric division.

## 4. A Value of 0 Is a Valid Measurement

If an exporter exposes:

~~~text
queue_messages_ready{queue="payments"} 0
hikaricp_connections_pending{pool="checkout"} 0
up{job="api",instance="api-a:8000"} 0
~~~

all three are **present series holding a 0 sample**. Yet their operational meanings differ sharply:

| Metric | Meaning of `0` |
| --- | --- |
| `queue_messages_ready` | Zero messages ready in that queue at measurement time |
| `hikaricp_connections_pending` | Zero threads waiting to borrow a DB connection at measurement time |
| `up` | **Scrape failed**, not a "healthy" state |
| `rate(http_requests_total[5m])` | Counter growth rate estimated as 0/s over the window |
| `increase(errors_total[5m])` | Zero Counter increase recorded in the window, given enough samples and existing series |

**Zero does not automatically mean success.** Read it according to metric semantics. `up=0` indicates scrape failure; queue depth 0 could mean healthy emptiness or a dead producer.

### 4.1. Counters and Periods Without Events

Suppose a Counter exists and is scraped regularly:

~~~text
12:00:00 requests_total=100
12:00:15 requests_total=100
12:00:30 requests_total=100
12:00:45 requests_total=100
~~~

When the window has enough samples, `rate(requests_total[1m])` can equal `0` because the Counter did not increment. **If the series was never created** because labels initialize only on the first request, `rate(...)` returns empty, not 0.

Therefore, for labels with **bounded, pre-known value sets**, apps may pre-initialize certain Counter label combinations to 0 to distinguish "zero events so far". Never pre-create huge combinations or dynamic user/request labels just to avoid No data: it explodes cardinality and can leak sensitive info.

### 4.2. Sparse Gauge Sampling Can Miss Spikes

A queue can spike to 100 and drain back to 0 **between two scrapes**. If both scrapes observe 0, Prometheus reports 0 even though a spike occurred. This is a **sampling limitation**, not an empty vector or `NaN`.

To observe brief bursts, add event Counters, latency Histograms, or authorized traces/logs. Only shorten `scrape_interval` after weighing collection, TSDB, and exporter overhead.

## 5. `NaN` Is Neither 0 Nor "No Data"

`NaN` is a **special floating-point value** that typically surfaces when an operation has no well-defined numeric result. Common causes:

- Numerator and denominator are both 0: `0 / 0`.
- Mathematical transformation has no valid real-number output.
- Functions returning `NaN` on invalid/insufficient inputs.
- Exporter/instrumentation explicitly emits `NaN` instead of a regular sample.
- `scalar()` receives a vector without exactly one float element.

~~~promql
vector(0 / 0)

vector(1 / 0)

scalar(up{job="job-khong-duoc-cau-hinh"})
~~~

In the third expression, `scalar()` returns `NaN` when the input instant vector **does not have exactly one float element**. Thus, forcing an empty vector to a scalar produces `NaN`. If `up{job="api"}` has two targets, `scalar(up{job="api"})` also returns `NaN` even though both series are present.

**Never use `NaN` from `scalar()` as proof that a database or target died.** First check how many elements the input vector held and why you converted types.

### 5.1. Dividing by 0 Differs from Dividing by an Absent Vector

| Numerator | Denominator | PromQL Arithmetic on Label-Matched Elements |
| ---: | ---: | --- |
| 0 | 10 | `0` |
| 5 | 10 | `0.5` |
| 5 | 0 | `+Inf` |
| -5 | 0 | `-Inf` |
| 0 | 0 | `NaN` |
| Element present | **No matching denominator element** | **No result element**, not `NaN` |
| **No numerator element** | Element present | **No result element** |

Direct examples:

~~~promql
vector(0) / vector(0)

vector(5) / vector(0)

vector(0) / vector(10)
~~~

Both `vector(...)` sides have one element with empty label sets, so they match. Results are `NaN`, `+Inf`, and `0` respectively. Replacing either side with a **truly empty vector** leaves vector–vector arithmetic with zero pairs to evaluate, yielding an empty result.

### 5.2. `NaN` When Computing Histogram Percentiles

Classic histograms expose `_bucket{le="..."}`, `_sum`, and `_count` series. A typical p95 query is:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
~~~

Outcomes:

- **No matching bucket series:** query returns empty.
- **Bucket series exist yet zero observations fell into buckets in the window:** `histogram_quantile()` can return `NaN`.
- **Insufficient buckets or classic histogram missing `+Inf` bucket:** function can return `NaN` for invalid groups.
- **Valid bucket counts with observations:** function returns an estimated quantile—not exact per-request measurement.

Thus, `NaN` on a p95 panel does not automatically mean the exporter is DOWN. Inspect **raw bucket metrics**, sample counts, `le` labels, `rate()`, and request traffic. Never replace `NaN` with 0 seconds: 0 seconds implies *zero latency*, whereas `NaN` means *no valid quantile to report*.

### 5.3. Source-Emitted `NaN` vs. Internal Staleness Markers

Prometheus uses a **special stale `NaN` value** internally in storage to mark a series no longer active; it acts as a staleness instruction and is **not returned as an ordinary `NaN` sample via PromQL**.

A `NaN` can **appear in PromQL results** when arithmetic yields `NaN` or an app explicitly emits `NaN`; that **differs** from Prometheus marking a series stale. Never explain every `NaN` seen in Grafana as "the target just vanished".

## 6. Staleness, Lookback, and Why Series Disappear

Prometheus evaluates instant vectors at a specific timestamp, while scrapes occur at varying timestamps. To select a value, the engine normally picks the latest sample within the **lookback window** (typically ~5 minutes by default in standard configs), unless blocked by a staleness marker.

~~~mermaid
flowchart TD
    Q["Instant query at timestamp T"] --> S{"Series match selector?"}
    S -->|No| E["Empty vector"]
    S -->|Yes| L{"Valid sample in lookback and not stale?"}
    L -->|No| E
    L -->|Yes| V["Return element with sample value"]
    V --> Z{"What is the value?"}
    Z -->|"0"| ZERO["Valid zero"]
    Z -->|"NaN"| NAN["Normal measurement/math NaN"]
    Z -->|"Other number"| NUM["Other value"]
~~~

If a target is removed from service discovery or an exporter stops exposing a series, Prometheus applies staleness; after the staleness timestamp, **instant queries no longer return that element**. This is **not** the same as retaining an old sample with value 0.

### 6.1. Target Scrape Failure vs. Target Disappearance

Suppose job `api` has two targets:

~~~text
T0: up{instance="api-a:8000"}=1, up{instance="api-b:8000"}=1
T1: api-b scrape fails → up{instance="api-b:8000"}=0
T2: api-b removed from discovery/config, after staleness takes effect
    → up{instance="api-b:8000"} no longer appears in instant queries
~~~

**`up=0`** means "Prometheus still tracks the target and the latest scrape failed". **Missing `up`** can mean "target is untracked/has no recent series". This difference is crucial for alerting: `up == 0` does not detect targets that **vanished completely**.

### 6.2. Historical Queries Can Still See Old Samples

An instant query at present may not return a stale series, yet querying with `offset` or picking an earlier timestamp can read data still within retention:

~~~promql
# Value roughly 10 minutes ago, if a sample existed then.
up{job="api"} offset 10m

# How many samples existed in the last 10 minutes?
count_over_time(up{job="api"}[10m])
~~~

`count_over_time` counts samples inside the window per series. Even when no current sample exists, if the window still overlaps older data, it returns a positive count. Thus **range queries and instant queries answer different temporal questions**.

### 6.3. Stale Does Not Mean Deleted from TSDB

Old samples remain in TSDB/WAL/blocks until retention expires. Staleness affects **current sample selection**, without erasing history. Grafana may draw a gap once a series stops, though rendering also depends on panel type, query range, step, and null-connecting options.

## 7. Comparisons: Filtering, `bool`, and Serious Alerting Traps

PromQL does not use comparisons as general true/false functions over all elements. For instant vectors, comparison defaults to **filtering**.

Suppose:

~~~text
up{job="api",instance="api-a:8000"} 1
up{job="api",instance="api-b:8000"} 0
~~~

### 7.1. Without `bool`: Keeps Elements Satisfying the Condition

~~~promql
up{job="api"} == 0
~~~

Result holds only `api-b` with **value 0**:

~~~text
up{job="api",instance="api-b:8000"} 0
~~~

Even though the sample value is 0, **the element is present**. For alerting rules, this element suffices to create an alert instance (subject to `for`). The 0 here is `up`'s original value, **not a "false" evaluation of the alert expression**.

### 7.2. With `bool`: Converts Comparison Outcomes on Present Elements to 0/1

~~~promql
up{job="api"} == bool 0
~~~

Result:

~~~text
{job="api",instance="api-a:8000"} 0
{job="api",instance="api-b:8000"} 1
~~~

`bool` returns 0 for false and 1 for true **across present input elements**. If a target has no `up` series, `bool` **does not synthesize 0 or 1** for it.

**Critical trap:** never write an alert directly as below if you only want to alert when targets are DOWN:

~~~yaml
# DO NOT use for this alert:
expr: up{job="api"} == bool 0
~~~

Because alerting rules fire on **vector element presence**, this will alert even for healthy `up=1` targets (since `bool` still emits an element with value 0). Correct configuration for DOWN targets:

~~~yaml
expr: up{job="api"} == 0
~~~

For dashboard counts of **failing targets**, `bool` is helpful:

~~~promql
sum by (job) (up{job="api"} == bool 0)
~~~

Yet when a job has **zero targets**, aggregation can still return empty instead of 0. Always distinguish "no targets" from "targets present with 0 failures".

## 8. Detecting Missing Data with `absent` and `absent_over_time`

### 8.1. `absent()`

~~~promql
absent(up{job="job-khong-duoc-cau-hinh"})
~~~

`absent(v instant-vector)` works as follows:

- If `v` has **zero elements**, it returns **one element with value 1**.
- If `v` has **at least one element**, even with value 0 or `NaN`, it returns an **empty vector**.

In other words, `absent()` asks **"does any element exist?"**, not **"is the value equal to 0?"**.

~~~promql
absent(vector(0))          # Empty: vector(0) has one element.
absent(vector(0 / 0))      # Empty: NaN is still an element.
absent(up{job="api"})      # Returns element 1 if no up series exists for job api.
~~~

When the input selector contains exact equality matchers like `job="api"`, `absent()` infers those labels onto the returned element. On complex aggregated inputs, do not assume source labels are preserved.

### 8.2. `absent_over_time()`

~~~promql
absent_over_time(up{job="api"}[10m])
~~~

This function asks: **"Were there any samples in the 10-minute window for that selector?"**

- If at least one series has samples in the interval, returns empty.
- If **zero samples** exist across the interval, returns one element with value 1.

It suits detecting **prolonged data loss**, yet does not replace expected-target monitoring. If a job has 10 instances and 1 remains scraped, `absent_over_time(up{job="api"}[10m])` stays empty. Compare active target counts against expected counts or external inventory/discovery when monitoring replica completeness.

### 8.3. `present_over_time` and `count_over_time`

~~~promql
# One element with value 1 for each series having samples in the window.
present_over_time(up{job="api"}[5m])

# Sample count per series over 5 minutes.
count_over_time(up{job="api"}[5m])
~~~

`present_over_time()` does not tell whether samples were 1 or 0; it confirms only that samples existed in the span. `count_over_time()` measures sample completeness over time—e.g., a 15-second scraper having very few samples over the last 5 minutes.

Counting samples does not directly separate **successful scrapes** from **failed scrapes**, because `up` still records 0 samples when scrapes fail. To measure scrape success ratio when series are present:

~~~promql
avg_over_time(up{job="api"}[5m])
~~~

This computes the mean of present 0/1 `up` samples in the window. If all samples are absent, the result is also absent; do not automatically call it 0% success.

## 9. Conditional Zero Filling: When to Use `or vector(0)`

A common request is: an "HTTP error count" panel should show **0** when there are no errors. However, replacing missing data with 0 can **mask lost monitoring**.

### 9.1. Why Can `or vector(0)` Mislead?

~~~promql
http_errors_total{job="api"} or vector(0)
~~~

`or` is a **label-matching set union between instant vectors**, not a generic "if empty then substitute right-hand value for every labelset" operator. `vector(0)` has an **empty label set**; left-hand series typically carry `job`/`instance`. Because label sets differ, the output can contain **both the original series and an extra unlabeled 0 element**.

Consequence: Grafana may plot an extra "unnamed" 0 line or aggregate wrongly when you meant to fill zero per service. Never use `or vector(0)` as a blanket patch for labeled queries.

### 9.2. When It Can Work for a Global Aggregate

~~~promql
sum(rate(http_errors_total{job="api"}[5m]))
or vector(0)
~~~

For queries returning at most **one unlabeled element** on the left, this supplies 0 when the input has no series. Even then, **verify the meaning**: "no error counter because zero errors happened" differs from "all exporters died".

Pair this panel with `up` or an independent health/presence indicator. Without monitoring coverage, displaying 0 errors can be **operationally false**.

### 9.3. Filling Zero by Label Using a Known Baseline

Suppose you want request rate per job while Prometheus manages the job. When the app has not exposed Counters for certain statuses yet, derive a baseline from `up`:

~~~promql
sum by (job) (
  rate(http_requests_total{job="api"}[5m])
)
or on (job)
(
  0 * sum by (job) (up{job="api"})
)
~~~

Meaning:

- If the left side has data, keep real traffic results.
- When no matching Counter exists yet **`up` series exist for the job**, the right side emits `0` labeled with `job`.
- If **the whole job leaves discovery**, the right side is also empty; no fake job is fabricated.

**Warning:** the right side still emits 0 even when `up=0` (target managed, scrape failing). It baselines **target existence**, not system health. Keep a separate `up` panel, and do not write alerts equating "Counter missing because scrape failed" with "0 requests".

### 9.4. When You Should Never Substitute Zero

- p95 latency returns `NaN` due to zero requests; replacing with 0 seconds falsely reports "instant latency".
- `up` is absent because a target was removed from service discovery; filling 0 loses inventory visibility.
- Error-ratio denominator is absent due to missing traffic metrics; 0% errors may simply be missing data.
- Database/exporter connectivity failed, yet dashboards report 0 SQL errors, 0 CPU, or 0 queue depth.

Use zero fallbacks only when **metric semantics and source conditions guarantee** "no series" equals "no events", backed by independent presence checks.

## 10. Error-Ratio Division: Four Scenarios to Keep Separate

Suppose:

~~~promql
# 5xx error RPS.
sum by (service) (
  rate(http_requests_total{status=~"5.."}[5m])
)

# Total RPS.
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Cases:

| Error RPS | Total RPS | Direct Division Result | Interpretation |
| --- | --- | --- | --- |
| 5 | 100 | `0.05` | 5% error requests |
| 0 | 100 | `0` | Measurements exist, zero errors in window |
| No 5xx series | 100 | **Empty vector** for that service | 5xx counter uninitialized; may fill 0 conditioned on present total |
| 0 | 0 | `NaN` | No positive denominator; error percentage undefined |
| 5 | 0 | `+Inf` | Inconsistent data or division by 0; investigate |
| 5 | No denominator series | **Empty vector** | Missing input; do not guess ratio |

### 10.1. A Ratio Query with Controlled Fallback

~~~promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on (service)
  (
    0 * sum by (service) (
      rate(http_requests_total[5m])
    )
  )
)
/
clamp_min(
  sum by (service) (
    rate(http_requests_total[5m])
  ),
  1e-9
)
~~~

The `or` clause supplies `0` for the numerator only when **total RPS series exist for that service**. `clamp_min` avoids dividing by exact 0 when inputs are present. Even so:

- **If total RPS = 0**, the expression yields `0` as a display convention, **not a statistically meaningful error rate with zero requests**.
- **If total RPS does not exist**, the denominator remains absent and the output stays empty.
- In production, add a **minimum traffic threshold** for alerts or render an explicit "insufficient traffic" state.

Example high-error alert with sufficient traffic:

~~~promql
(
  (
    sum by (service) (
      rate(http_requests_total{status=~"5.."}[5m])
    )
    /
    sum by (service) (
      rate(http_requests_total[5m])
    )
  ) > 0.05
)
and on (service)
(
  sum by (service) (rate(http_requests_total[5m])) > 1
)
~~~

In some systems, 5xx errors have never occurred so the numerator is absent; the query produces no alert (normally right when there are zero errors), **provided you maintain separate alerts for `up` and missing metrics**. When aggregating, use normalized labels like `service` rather than high-cardinality dynamic labels.

## 11. Impact on Recording and Alerting Rules

### 11.1. Presence Alerts vs. Value Alerts

~~~yaml
groups:
  - name: api-observability
    rules:
      - alert: ApiTargetScrapeFailed
        expr: up{job="api"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Failed to scrape target {{ $labels.instance }}"

      - alert: ApiJobMissing
        expr: absent(up{job="api"})
        for: 5m
        labels:
          severity: critical
        annotations:
          summary: "No up series remaining for job api"

      - alert: ApiMetricsAbsentForTenMinutes
        expr: absent_over_time(http_requests_total{job="api"}[10m])
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "No request counter samples for job api in 10 minutes"
~~~

These three alerts check three distinct failures:

- Target is **managed** yet scrape failed.
- Zero `up` series exist for the job (assuming the job is expected to exist).
- Zero **samples of a specific metric** over 10 minutes (e.g., instrumentation change or data drop).

**Caution:** if target count drops from 5 to 4, `absent(up{job="api"})` does not fire because 4 series remain. Detecting lost replicas requires expected-replica baselines, inventory, or independent discovery checks. If Prometheus itself stops, it cannot evaluate these rules; use external monitoring/HA.

### 11.2. Never Write Alerts Directly with `bool`

~~~yaml
# WRONG alert logic: still returns 0 elements for healthy targets.
expr: up{job="api"} == bool 0

# RIGHT: returns only targets that are actually DOWN.
expr: up{job="api"} == 0
~~~

A PromQL expression emitting elements with **value 0 or `NaN`** still forms a non-empty alert vector. The alerting engine evaluates **element presence**, not treating 0 as boolean false.

### 11.3. Recording Rules Should Not Mask Missing Data

~~~yaml
groups:
  - name: api-rates
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
~~~

If input has no series, the rule does not fabricate a 0 series. This is usually the **right** behavior because it preserves the distinction between "no data" and "no requests".

If using a zero fallback for a specific display requirement, store it in a recording rule with an **explicit name and semantic description**, while separating "sample present" or "scrape healthy" indicators to avoid hiding ingestion outages.

## 12. Grafana and HTTP API: Separating Data from Display

### 12.1. What Does the Prometheus API Return?

The Prometheus HTTP API `/api/v1/query` returns JSON. Example empty instant vector:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": []
  }
}
~~~

The HTTP request **succeeded**, yet produced zero result elements. Do not interpret API `status="success"` as a metric equal to 0.

An instant vector with a zero-valued element:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {},
        "value": [1700000000, "0"]
      }
    ]
  }
}
~~~

With `NaN`, the API can return:

~~~json
{
  "status": "success",
  "data": {
    "resultType": "vector",
    "result": [
      {
        "metric": {},
        "value": [1700000000, "NaN"]
      }
    ]
  }
}
~~~

Here `value[0]` is a Unix timestamp in seconds and `value[1]` is a string representing the float value; timestamps are **illustrative**. In Prometheus JSON, special values like `"NaN"` and `"+Inf"` are strings rather than JSON numeric literals.

### 12.2. Grafana "No Data", `null`, and Zero Are Not Equivalent

In Grafana:

- **No data** normally means the query yielded no series/points matching the time range and processing steps.
- **Gap/null** appears when a series drops samples across part of the time span.
- **Zero line** means the panel received 0 points or transformed/filled nulls to 0.
- **`NaN`** can render differently depending on visualization and transforms; never diagnose solely from colors/legends.

Grafana options like **Connect null values**, **No value**, transformations, or expressions alter **how data is displayed**, not raw samples in Prometheus TSDB. A screenshot of a zero-filled dashboard does not prove the raw source had no gaps.

**Proper workflow:** run the raw expression in Prometheus Table (instant), inspect time range in Graph/`query_range`, review API results and labels, and only then adjust panel visualization.

### 12.3. Confusing Time Range and Step

A range query acts like multiple instant queries evaluated at timestamps spaced by `step`. Thus the same expression may return an element at 12:00, nothing at 12:05, and return again at 12:10. Distinguish:

- **Scrape interval:** time between Prometheus scrapes.
- **Evaluation timestamp:** timestamp at which PromQL evaluates values.
- **Range selector `[5m]`:** historical window consumed by functions like `rate()`.
- **Graph step / panel resolution:** spacing of graph evaluation points.
- **Lookback:** window used by instant selectors to pick the latest sample, subject to staleness.

A blank panel caused by too short a range or fewer than two samples for `rate()` does not prove the raw Counter equals 0.

## 13. Hands-On Lab Without Creating New Metrics

This lab runs on any active Prometheus instance. Without another environment, use the Prometheus deployed in the Installation chapter with its self-scrape job. No module files outside assigned Markdown/YAML need editing.

### 13.1. Query Set A: Immediate Comparison Using `vector()`

Enter each line in the Prometheus UI:

~~~promql
# A1: One element equal to 0.
vector(0)

# A2: One element equal to NaN.
vector(0 / 0)

# A3: One element equal to +Inf.
vector(1 / 0)

# A4: Empty vector from non-matching selector.
up{job="job-khong-duoc-cau-hinh"}
~~~

Record **row count**, labels, and value. If that synthetic job happens to exist, choose another selector guaranteed not to match in your lab.

### 13.2. Query Set B: `absent` and `bool`

~~~promql
# B1: One unlabeled element with value 0.
vector(0)

# B2: Not absent because vector(0) still has an element.
absent(vector(0))

# B3: absent also treats NaN as a present element.
absent(vector(0 / 0))

# B4: Job missing, absent returns one element with value 1.
absent(up{job="job-khong-duoc-cau-hinh"})

# B5: bool false still creates an element with value 0.
vector(1) == bool 0

# B6: Filter false returns empty vector.
vector(1) == 0
~~~

Compare B5 and B6: both ask "does 1 equal 0?", yet **`bool` emits an element with value 0**, whereas standard filtering **drops the element**. This is what causes misfires when `== bool` is used directly in alerts.

### 13.3. Query Set C: Separating Divide-by-Zero from No Match

~~~promql
# C1: Two unlabeled elements, 0/0 returns NaN.
vector(0) / vector(0)

# C2: Positive divided by 0 returns +Inf.
vector(5) / vector(0)

# C3: One side has no elements, result is empty.
vector(5) / up{job="job-khong-duoc-cau-hinh"}

# C4: scalar() of an empty vector returns NaN.
scalar(up{job="job-khong-duoc-cau-hinh"})
~~~

C3 is empty **not** because the denominator is 0; there are **no matching pairs** to divide. C4 returns `NaN` because `scalar()` returns `NaN` whenever input element count is not exactly 1.

### 13.4. Query Set D: Checking Self-Scrape

If job `prometheus` exists:

~~~promql
up{job="prometheus"}

up{job="prometheus"} == 0

up{job="prometheus"} == bool 0

count(up{job="prometheus"})

sum(up{job="prometheus"})

timestamp(up{job="prometheus"})

count_over_time(up{job="prometheus"}[5m])

absent_over_time(up{job="prometheus"}[10m])
~~~

Observe:

1. If self-scrape succeeds, `up=1`.
2. `up == 0` is empty, while `up == bool 0` returns a 0 element.
3. `count(up)` is the **number of selected series**, not the number of UP targets.
4. `sum(up)` sums the 0/1 values of present targets.
5. `absent_over_time` is empty whenever samples exist in 10 minutes, **even `up=0` samples**.

### 13.5. Using the HTTP API

From a host able to reach lab Prometheus on port 9090:

~~~bash
curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(0)'

curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=vector(0 / 0)'

curl --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="job-khong-duoc-cau-hinh"}'
~~~

Compare `data.result`: one element with `"0"`; one element with `"NaN"`; and array `[]`. Never post API credentials or raw payloads with sensitive labels into public chats/logs.

## 14. Troubleshooting Across the Three States

| Symptom | Check First | Correct Interpretation |
| --- | --- | --- |
| `up{job="api"}` empty | `/targets`, job name, service discovery, relabeling, config reload | No `up` series yet; do not assume 0 |
| `up{job="api"} = 0` | `/targets`, `lastError`, DNS, TLS/auth, timeout, endpoint | Target is managed yet scrape failed |
| `up{job="api"} = 1` yet app metric empty | `/metrics` exposition, metric naming, metric relabeling, labels | Successful scrape does not guarantee every metric exists |
| `rate(counter[5m])` empty | Are there ≥2 samples in window; does counter exist? | Insufficient data for rate; do not default to 0/s |
| `rate(counter[5m]) = 0` | Does counter have enough samples and stay flat? | Rate estimated as 0 |
| `histogram_quantile` `NaN` | Do buckets exist including `+Inf`, is observation count positive? | No valid quantile at that timestamp |
| Error ratio returns `NaN` | Are numerator and denominator both 0? | 0/0 is undefined, not 0% |
| Error ratio returns `+Inf` | Is denominator 0, are labels/units consistent? | Not a Prometheus API bug; division by zero |
| Two-vector division is empty | Do labels match, do inputs have elements? | No matched pairs to evaluate, not division by zero |
| `sum(metric)` empty | Does input have series? | `sum` never synthesizes zero from an empty set |
| `up == bool 0` still lists UP targets | Review `bool` semantics | UP targets emit 0 elements; never use directly as alert |
| Grafana No data while Prometheus Table has series | Time range, step, datasource, transforms, labels | Visualization/range query config differs from source |
| Data vanishes after rollout | Changed labels, stale series, retention | New series has new identity; history does not merge |
| Panel always shows 0 after fallback | `or vector(0)` query, baseline/health, and source data | May be masking monitoring loss |

### 14.1. 8-Step Troubleshooting Runbook

1. **Identify result shape:** empty instant vector, `0` sample, `NaN`, or `Inf`?
2. **Test raw selector:** does the metric exist, do `job`/`instance`/`service` labels match?
3. **Check targets:** `/targets`, `up`, `lastError`, and discovery/relabeling.
4. **Check time:** timestamp, lookback, range selector, sample count, and staleness.
5. **Check operations:** zero denominator or vector-matching failure; empty input to aggregator?
6. **Check metric type:** does Counter have enough samples for `rate()`; does histogram have valid buckets?
7. **Check fallbacks:** are `or`, `bool`, or `clamp_min` masking missing data?
8. **Lastly check Grafana/rules:** data source, time range, step, transforms, alerting semantics.

**Principle:** never insert 0s to "clean up a dashboard" before knowing why data is absent. A fake 0 is often more dangerous than an honest No data panel.

## 15. Performance, Cardinality, and Security When Handling Missing Data

A query scanning millions of series before running `sum()` still loads Prometheus even when outputting one element. When debugging empty vectors, never strip all label matchers and query across every job/instance unboundedly.

Avoid harmful "missing-data fixes":

- Creating a Counter series for **every request ID, session, email, or user** just to prevent empty results. Those labels explode cardinality and risk leaking PII.
- Exposing `/metrics` and the Prometheus API publicly with all labels for debugging. Enforce access control, redaction, and TLS/auth appropriately.
- Enabling massive histogram bucket counts and ultra-short scrape intervals everywhere to fill gaps. Weigh TSDB, query, and network cost.
- Using `or vector(0)` recording rules for every service without baselines or exporter health checks.
- Shrinking or inflating `query.lookback-delta` just to keep graphs "filled"; this alters freshness/staleness behavior and hides real scrape issues.

For bounded-cardinality metrics like `http_requests_total{status_class="5xx"}`, pre-initializing valid labels can be useful. For unbounded combinations, never pre-initialize just to display zeros.

## 16. Self-Check Questions

1. Is `vector(0)` an empty vector or a single-element vector? What does `count(vector(0))` return?
2. Why does `sum(http_requests_total{job="khong-co"})` not automatically return 0?
3. Distinguish three states: `up=0`, missing `up` series, and `up=1`.
4. Why does `up == 0` return an element with value 0 yet still trigger an alerting rule?
5. What happens if `up == bool 0` is used directly in an alert? Why is that a serious bug?
6. When two vectors both have data yet their labels fail to match in division, is the result empty, `NaN`, or `+Inf`?
7. State the difference between `0 / 0`, `5 / 0`, and division with an empty denominator.
8. What does `scalar()` return when the input vector has 0 or 2 elements? What does that prove and **not** prove?
9. A Counter increases steadily then goes flat; when can `rate()` equal 0? When does `rate()` return empty?
10. Why can Histogram p95 return `NaN` even when `up=1`?
11. What does `absent(vector(0))` return? What does `absent(vector(0/0))` return? Explain.
12. `absent_over_time(up{job="api"}[10m])` does not fire even though one of five replicas vanished. Why?
13. How do `present_over_time(up[5m])` and `avg_over_time(up[5m])` answer different questions?
14. Why is `sum(rate(errors_total[5m])) or vector(0)` sometimes acceptable on a global total panel, whereas `errors_total or vector(0)` is dangerous across labeled series?
15. A Grafana panel shows a 0 line while the raw Prometheus metric is empty. List query/fallback/transform causes.
16. Why is a `request_id` label a bad way to "ensure data always exists"?
17. What signals distinguish arithmetic `NaN` from a stale series?
18. Design three alerts: target DOWN, entire job missing, and metric having no samples for 10 minutes. State each alert's limitation.

**Suggested answers:**

- (1) Single-element vector, `count=1`. (2) Aggregating an empty vector remains empty. (3) Scrape failed / no series / scrape succeeded. (4) Filtering retains elements with original value 0; alerting evaluates element presence. (5) `bool` emits 0 elements for UP targets too, causing false alerts.
- (6) Empty due to mismatch. (7) `NaN` / `+Inf` / empty. (8) `NaN` when not exactly one float; does not prove target health. (9) At least two samples with no increase; missing samples give empty.
- (10) Insufficient observations or valid buckets. (11) Both empty because the input vectors still contain elements. (12) `absent_over_time` on a job checks **all** samples in range, without counting replicas.
- (13) `present` checks sample existence; `avg` averages present 0/1 values. (14) Unlabeled RHS fits unlabeled aggregations only; multi-series labeled queries gain an extra stray zero line.
- (15) `or` baseline, null-fill transform, different query range, wrong labels/selector. (16) High cardinality and PII exposure. (17) Check for numeric `NaN` sample/operation vs. empty result from staleness, inspect target/timestamps. (18) `up == 0`, `absent(up{job="..."})`, `absent_over_time(metric{job="..."}[10m])`, paired with expected targets/external monitoring.

## 17. Summary and Official Documentation

In PromQL, remember three independent questions:

1. **Are there time-series elements to evaluate?** If not, the result is an **empty vector**, not automatically 0.
2. **If elements exist, what are their sample values?** Values may be **0**, another finite number, or **`NaN`/`Inf`**.
3. **How did the expression alter the element set?** Selectors, filters, `bool`, vector matching, `sum`, `absent`, `or`, and timing/staleness can all change results.

This separation prevents "0 errors" dashboards when metrics are lost, false alerts from `== bool 0`, `NaN` ratios during zero traffic, and mistaking `NaN` for a staleness marker. Trace the pipeline **source instrumentation → scrape/discovery/relabeling → TSDB → raw PromQL → functions/operators → Grafana/rules** before introducing fallbacks.

Verify behavior and syntax against your deployed Prometheus version:

- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, lookback, and staleness.
- [Prometheus: Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/) — vector matching, `bool` comparisons, `or`, and arithmetic operators.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — `absent`, `absent_over_time`, `scalar`, `present_over_time`, and `histogram_quantile`.
- [Prometheus: Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — alert expression semantics and `for` duration.
- [Prometheus: Native histograms](https://prometheus.io/docs/specs/native_histograms/) — staleness markers and special `NaN` values at the storage layer.

**Lesson takeaway:** **"No series" differs from "series equal to 0", and both differ from "series equal to `NaN`".** When handling missing data, prioritize preserving operational meaning and detecting lost visibility rather than forcing every chart into a reassuring yet unreliable flat zero line.
