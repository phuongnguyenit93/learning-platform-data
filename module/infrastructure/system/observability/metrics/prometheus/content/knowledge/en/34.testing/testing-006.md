# Testing Counter Resets, Missing Samples, and Stale Series

A payment processing service reports about 10 requests/second. After a Pod restarts, the dashboard displays an unexplainable request rate spike. A moment later, the exporter hits network errors during two scrapes; an alert disappears even though the application has not recovered. When the Pod is removed from Kubernetes discovery, the query keeps returning old data for a while and then suddenly has no series left. If you only test PromQL on steadily increasing data with targets always present, these bugs easily slip past review.

**Counter reset**, **missing sample**, and **stale series** are three distinct situations:

- **Reset:** a Counter starts again from a small value when a process restarts or a metric is recreated; PromQL needs to calculate the rate of increase across the reset properly.
- **Missing sample:** one or a few scrapes fail to provide an observation, due to timeout, exporter failure, network interruption, or a source that only sends in batches.
- **Stale series:** the source stops exposing the series or the target disappears; Prometheus can record a **stale** marker so instant queries stop using the old value, instead of waiting for it to expire naturally via lookback.

This is a lesson in the **Testing** chapter of `OBSERVABILITY_METRICS_PROMETHEUS`, a module covering the time-series data model, scraping, discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality. The direct focus is **testing these three phenomena** with `promtool test rules`, PromQL, and verification checks on a live Prometheus instance; not merely explaining how to create a Counter.

**Principle:** **0 is not missing; missing is not necessarily stale; stale does not prove a target is down; a Counter reset does not mean negative traffic.** Proper testing must state clearly the **inputs**, **timestamps**, **expression**, **expected result**, and **boundaries of what that test does not prove**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the lifecycle of a **Counter**, **sample**, and **series** in Prometheus TSDB.
2. Distinguish a real Counter reset, a Counter decrease caused by faulty instrumentation, and an unobservable Counter reset due to a gap of missing samples.
3. Use `rate`, `increase`, and `resets` in the right order before aggregating across multiple series.
4. Distinguish a failed scrape, an isolated missing sample, a target disappearing from discovery, and a stale marker.
5. Explain **instant selector lookback**, range selectors, left-open/right-closed intervals, and staleness.
6. Use `promtool test rules` fixture syntax: `a+bxn`, `_`, `_xN`, and `stale`.
7. Write unit tests for **recording rules** and **alerting rules** at timestamps before/after reset/missing/stale events.
8. Test alert `for` and `keep_firing_for` when data becomes empty, without confusing `ALERTS` with notification delivery.
9. Design a No Data policy based on expected target inventory, avoiding turning missing into 0 by default.
10. Distinguish pure PromQL unit tests from scrape/TSDB/remote storage integration tests and verify via the Prometheus HTTP API.
11. Build CI checklists, canary checks, rollbacks, and runbooks when dashboards or alerts produce wrong results.

## 2. Mental Model: Metric Name, Labelset, Timestamp, Value

```text
http_requests_total{job="checkout", instance="pod-a", code="200"}
  (t=00s, v=100)
  (t=15s, v=130)
  (t=30s, v=155)
  (t=45s, v=6)    ← process restart, Counter reset
  (t=60s, v=20)
```

A time series is identified by its **metric name and full set of labels**. Each sample has a **timestamp** and a **value** (float or native histogram). For a float Counter, the value is expected to be **non-decreasing** within a single process incarnation, except on reset. The series labelset can still remain identical across a restart.

### 2.1. Relationship Between a Sample and a Scrape

A single successful scrape can receive hundreds or millions of metric samples. A failed scrape usually causes Prometheus to record `up=0` for a target still in the scrape pool, while **there are no valid new observations for application metrics**; old series may be marked stale according to ingestion semantics.

**Do not infer backward** from “a sample is absent at t=30s” that “there was exactly one failed HTTP scrape.” OTLP/remote-write sources can produce irregular data even without scraping; a series can also disappear because instrumentation stopped exposing the metric while the endpoint still returns HTTP 200.

### 2.2. Four Testing Levels

| Level | What Is Tested | Tools | What It Does Not Prove |
|---|---|---|---|
| Instrumentation | Counter increments, reset lifecycle, labels | Application unit tests, exporter tests | Prometheus ingests correctly |
| PromQL/rules | Functions handling reset/missing/stale | `promtool test rules` | Scrape network/TSDB works |
| Integration | Exporter→scrape→TSDB/query | Lab Prometheus, `/api/v1/query` | HA/remote backend durability |
| End-to-end | Grafana/alerts, remote data, failover | Dashboards, Rule API, Alertmanager logs | Does not self-prove correctness on HTTP 200 alone |

## 3. Distinguishing Six Data Situations

| Situation | New Numeric Sample? | Indicator | Meaning |
|---|---|---|---|
| Counter stays at 100→100 | Yes | Repeated sample value | **0 new events** or unchanged measurement |
| Counter resets 100→5 | Yes | Value decreases | Reset occurred or instrumentation bug |
| Missing sample between two data points | None at that slot | `_` in promtool fixture | Gap, not necessarily stale right away |
| Stale marker after series | Not a new numeric sample | `stale` in fixture | Instant selector will not pick old value after marker |
| Series has never appeared | No | `absent(...)` may emit 1 | No series matches the selector |
| Labels changed (new Pod/instance) | Yes, but a **new series** | Old series disappears, new labelset appears | Churn; not automatically a reset of the same series |

**This table does not replace dedicated checks for scrape cadence and target discovery.** In practice, missing samples and stale markers are **different events/observations** even though the UI may display both as a gap.

## 4. Counter Resets and a Hand-Calculated Example

A Counter:

```text
Time:    00s   15s   30s   45s   60s
Value:   100   130   155     6    20
Delta:     -   +30   +25 reset   +14
```

Because the Counter drops 155→6, PromQL treats this as **one reset**. The total observable increase between points is:

```text
100→130: 30
130→155: 25
reset→6:  6   (assuming restart from 0)
6→20:    14
Total:   75 observable/estimated events across the reset
```

Computing `20-100=-80` is wrong for a Counter. However, **75 is not proof of the exact true event count**: after the 155 sample prior to restart, more events may have occurred before the process died; after restart, events may have occurred before the sample of 6. Unscraped portions may go unobserved.

### 4.1. Core Functions

```promql
rate(http_requests_total{job="checkout"}[5m])
```

```promql
increase(http_requests_total{job="checkout"}[5m])
```

```promql
resets(http_requests_total{job="checkout"}[1h])
```

| Function | Unit / Output | Use Case |
|---|---|---|
| `rate` | Average increase **per second**, float | Traffic, error ratio, alerting |
| `increase` | Estimated increase within the **window**, float | Counting increases over a window |
| `resets` | Number of Counter decreases detected | Detecting restarts / instrumentation problems |
| `irate` | Rate from the last two samples | Volatile traffic graphs, less suitable for stable alerts |

`rate`/`increase` perform **extrapolation toward window boundaries**. Consequently, `increase(...)` results can be fractional numbers rather than matching manual delta addition when samples do not align closely with both window ends. Exact numeric tests require fixed input timestamps and evaluation time.

## 5. Why `rate` Must Come Before `sum`

Two processes under the same job:

```text
Time       A Counter       B Counter       Sum(A+B)
t0             100             800             900
t1             130             850             980
t2               2             910             912   ← A reset
t3              30             950             980
```

Correct:

```promql
sum by (job) (
  rate(http_requests_total[5m])
)
```

**Wrong under Counter reset semantics**:

```promql
# Example illustrating an anti-pattern: summing the Counter before calculating rate.
rate((sum by (job)(http_requests_total))[5m:])
```

After adding A+B, the total may decrease or continue increasing depending on how much B grows; reset detection can no longer identify A individually. In particular, if A resets 1000→0 while B grows >1000, **the sum never decreases**, completely hiding A's reset.

**Review rule:** apply `rate`, `increase`, or `resets` **per Counter series** before aggregating by service or cluster. For reset diagnostics, retain `instance`/`pod` so you know which source reset instead of stripping labels too early.

## 6. A Reset Is Not Necessarily a Restart

A Counter can decrease because:

1. The process actually restarted.
2. A collector/exporter reinitialized the Counter within the same process.
3. The application manually reset a Counter (invalid design for a Prometheus Counter).
4. Metrics were written by two different sources with the **same labelset** (faulty HA/ingest dedup).
5. Instrumentation converted temporality incorrectly from delta to cumulative.
6. A metric that is actually a Gauge was named `*_total` and queried with `rate`.

Therefore, `resets(...) > 0` only proves **PromQL saw a decrease matching reset semantics between samples**, not by itself that the cause was a process restart. Cross-check with `process_start_time_seconds`, container restart counts, deploy events, and logs.

### 6.1. Unobservable Reset Due to Missing Samples

```text
t0 Counter = 100
t1 Counter = _       (not scraped)
t2 process resets and reaches Counter = 130
```

Observed values are 100→130, **no decrease**. `resets` can return 0 even though the process restarted. Similarly, `rate` can **misestimate** total events if multiple counter interruptions occur between two samples. Tests must acknowledge **the information limits of samples**, rather than expecting PromQL to infer lost events out of thin air.

### 6.2. Counter Resets and the `instance` Label

In Kubernetes, an old Pod named `checkout-abc` replaced by `checkout-def` can create a **new series labelset**. `resets` on each individual series can be 0 because the new series has no samples prior to the reset. Querying only `sum without(instance)(...)` can hide lifecycle events. When you want to detect restarts, observe pod/container lifecycle and `process_start_time_seconds` together.

## 7. Missing Sample: No Numeric Point at a Specific Timestamp

```text
scrape_interval = 15s

Time:      00   15   30   45   60   75
Counter:  100  115    _  145  160  175
Target:     ✓    ✓    ?    ✓    ✓    ✓
```

Here `_` means **no sample appeared** in the test data. It is **not** 0, not `NaN`, and **does not automatically insert a stale marker**. In a real system, a failed scrape can result in `up=0` and application series being marked stale; whereas a single metric ceasing to appear also has its own lifecycle.

### 7.1. Instant Queries Can Still See the Old Point

When a point is missing **without a stale marker yet**, an instant selector can pick the **most recent sample before the query timestamp** if it falls within the lookback delta (default usually 5 minutes). Thus:

```promql
http_requests_total{job="checkout"}
```

can return `115` at t=30s (if the latest sample was at t=15s), even though there was no new sample at t=30s. The query result timestamp can be the **evaluation timestamp** and should not be mistaken for the original sample timestamp to claim the exporter just emitted data.

### 7.2. Missing Does Not Automatically Make `rate` Equal 0

`rate(http_requests_total[5m])` uses actual samples **within the range**. As long as at least two samples remain, it can estimate a positive rate based on observed timestamps and extrapolation. When only one sample or no matching samples remain, the expression may **return empty** rather than 0.

### 7.3. Metric for Checking Sample Coverage

```promql
count_over_time(http_requests_total{job="checkout"}[5m])
```

This is the **sample count within the 5-minute window** per series, not the request count. With a 15s scrape interval and stable data, a 5-minute range typically contains roughly 20 samples, depending on boundaries, jitter, staleness, and the system. Do not hardcode an exact 20 across every window alignment.

### 7.4. Counting Samples Differs from Measuring Freshness

```promql
time() - timestamp(http_requests_total{job="checkout"})
```

In an instant selector, `timestamp` returns **the timestamp of the selected sample**, letting you inspect data age. Once a series becomes stale or exceeds lookback, there is **no result** for the age to keep increasing indefinitely. Therefore, absent checks / expected inventory are also needed.

## 8. Staleness: Series No Longer Current

Prometheus uses **stale markers** to indicate that a time series is no longer exposed/collected under its lifecycle. When querying **after a stale marker**, an instant selector will not continue picking an older numeric sample from before the marker, even if that older sample is still within the lookback delta.

```text
Sample stream:
t=00s    100
t=15s    115
t=30s    stale  ← marker, not a Counter value
t=45s    _      ← no numeric sample
t=60s    4      ← if a new source returns with that labelset

Instant query:
t=20s  → may see 115
t=35s  → empty (stale marker occurred)
t=65s  → may see 4
```

**Note:** a stale marker is not a Counter reset with a normal NaN value; it is a **special NaN marker carrying staleness semantics**. You must not turn that marker into `0` and then run `rate`.

### 8.1. Range Selectors Usually Ignore Stale Markers

```promql
count_over_time(http_requests_total[5m])
```

```promql
last_over_time(http_requests_total[5m])
```

These functions read **actual numeric samples in the range**; stale markers are ignored. Thus, **after a stale marker**, an instant selector can return empty, while `last_over_time(metric[5m])` can still return **the most recent numeric value before the stale marker** if it remains within the range.

This is crucial to test: **a range query returning data does not mean “the series is currently alive.”** `last_over_time` is useful in many use cases, but should not be used as a health heartbeat without a separate freshness condition.

### 8.2. When an Exporter Stops Exposing One Metric

The exporter still returns HTTP 200, `up=1`, yet `cache_evictions_total` no longer appears. Prometheus can mark that series stale while other metrics from the target continue updating. Causes may include code changes, conditional instrumentation, metric label lifecycle, or bugs.

**Do not report “target down” based on a single missing series** when `up=1` and many other metrics are healthy. Distinguish a **missing metric** from a **missing target** and a **missing application heartbeat**.

### 8.3. Target Disappearing from Service Discovery

When a Pod/target is removed from discovery, Prometheus stops scraping it. The target's series are marked stale by the target removal workflow, which may have slight delay; **do not assume there is always an immediate `up=0`**. If Prometheus itself restarts before writing deferred markers, queries may have to rely on the **lookback timeout** to expire old values.

A complete monitoring system must compare **expected target inventory** against actual discovered targets; looking only at `up==0` can miss targets being dropped from the list.

## 9. Lookback Delta and the Scope of an Instant Selector

A Prometheus instant vector selector searches for the nearest sample at or before the evaluation time, typically within the **default 5-minute lookback delta** (configurable via the corresponding query flag/config).

```promql
http_requests_total{job="checkout"}
```

If the latest sample is at t=0 and there is no stale marker, a query at t=1m **can still see** that sample; a query at t=6m can return empty because it exceeds lookback. If a stale marker appears at t=30s, a query at t=1m typically **returns empty immediately**, regardless of the t=0 sample still being within 5m.

### 9.1. Seeing Old Data Does Not Mean Scraping Is Still Running

A line chart of `http_requests_total` can display a “flat” line because instant queries repeatedly pick the old sample inside lookback. Check:

```promql
up{job="checkout"}
```

```promql
time() - timestamp(http_requests_total{job="checkout"})
```

```promql
count_over_time(http_requests_total{job="checkout"}[5m])
```

These expressions answer **three distinct questions**: did the target scrape succeed, how old is the last sample, and how many actual samples exist in the range.

### 9.2. Range Selectors Differ from Instant Lookback

```promql
http_requests_total[5m]
```

A range selector uses an explicit time window with **left-open, right-closed** boundaries: at evaluation timestamp T, it selects samples in **(T−5m, T]**. It does not use instant lookback to pull in an older sample outside the window. In tests, a sample strictly at T−5m is **excluded** from the range, while a sample at T is **included**.

### 9.3. `query_range` Does Not Generate New Samples

When calling:

```text
GET /api/v1/query_range?query=...&start=...&end=...&step=15s
```

Prometheus executes the instant query repeatedly at evaluation timestamps spaced 15s apart. `step=15s` **does not require** the exporter to be scraped every 15s and **does not interpolate unobserved counter events**. If underlying samples are sparse or stale, the graph reflects the interaction between query step, lookback, and marker semantics.

## 10. `_` and `stale` Notation in `promtool test rules`

Prometheus `promtool` supports fixture notation:

| `values` String | Meaning |
|---|---|
| `'1 2 3 4'` | Four numeric samples across four slots |
| `'0+5x3'` | `0,5,10,15` (one initial value + three increments) |
| `'100 120 _ 150'` | Third slot **has no sample** |
| `'1 _x3 stale'` | `1,_,_,_,stale` |
| `'7 8 stale _ 2'` | Series goes stale at slot 3, new numeric sample at slot 5 |
| `'10x4'` | Five samples all equal to 10 |
| `'50 0+10x2'` | `50,0,10,20`; contains an observable reset |

**Each slot is spaced by `tests[].interval`**. `_` is never automatically evaluated as zero or stale; `stale` is a distinct marker. When testing a Counter reset, place the decreasing sample **within the same `series`**; when testing label churn, use **two `input_series` entries with different labelsets**.

### 10.1. Effect of `evaluation_interval` and `tests[].interval`

```yaml
rule_files:
  - /lab/rules.yml

evaluation_interval: 1m

tests:
  - interval: 30s
    input_series:
      - series: 'demo_counter_total{job="demo"}'
        values: '0 5 10 15 20'
```

`evaluation_interval` sets the default schedule for the rules under test; `tests[].interval` is the spacing between **input samples**. They can differ. When a group defines its own `interval`, the group overrides the global interval. Never write a test assuming t=3m corresponds to the third slot when `tests[].interval=30s`.

### 10.2. `eval_time` Is Test Time, Not System Wall-Clock Date

```yaml
promql_expr_test:
  - expr: 'time()'
    eval_time: 2m
    exp_samples:
      - labels: '{}'
        value: 120
```

With the default test `start_timestamp=0`, `time()` at 2m is 120 seconds. Current documentation also supports `start_timestamp` to set a Unix/RFC3339 base time, and `eval_time` is interpreted relative to that origin. **Do not rely on the CI runner's local clock** when specifying expected values.

### 10.3. Floats and Histograms

`promtool` allows testing native histogram inputs with special notation, but this lesson focuses first on **float Counter samples** to isolate reset/missing/stale semantics. For native histograms, resets can also happen when bucket populations/schemas change, not just when a single float drops; those limits are noted later.

## 11. TDD Scenario: Write Assertions First, Then Implement the Rule

**Input**

```text
Series job=checkout:
  t0=100 t1=130 t2=155 t3=5 t4=25

Requirements:
  A. Detect exactly one Counter reset in the window.
  B. Rate must not become negative due to the reset.
  C. A missing slot must not be interpreted as 0.
  D. After a stale marker, instant queries must return empty.
  E. Alerts must stop firing if the condition no longer returns any series.
```

**Test each behavior separately**

1. Use an exact `resets()` assertion, since the reset count **needs no extrapolation** unlike `increase()`.
2. Use `rate() >= 0` and verify units to ensure resets do not yield negative values.
3. Use `count_over_time` to check actual sample counts rather than event counts.
4. Use `absent`, instant selectors, and `last_over_time` to highlight the two different semantics under staleness.
5. Use `alert_rule_test` with `exp_alerts: []` to verify the alert stops firing at the right time.

**Do not bundle five behaviors into one large assertion** where a failure makes root-cause identification hard. Name tests by behavior and document the rationale for every expected result.

## 12. Reset Unit Test Scenario: A Clear Counter Drop

Two illustrative files **in the same hypothetical lab directory**; this lesson does not create these files in your workspace. Rule file:

```yaml
# /lab/reset.rules.yml
groups:
  - name: reset-contract
    interval: 1m
    rules:
      - record: job:demo_ops:resets5m
        expr: |
          sum by (job) (
            resets(demo_ops_total[5m])
          )
```

Test file:

```yaml
# /lab/reset.test.yml
rule_files:
  - /lab/reset.rules.yml

evaluation_interval: 1m

tests:
  - name: one-visible-reset
    interval: 1m
    input_series:
      - series: 'demo_ops_total{job="api",instance="a"}'
        values: '100 120 5 15 25 35'

    promql_expr_test:
      - expr: 'sum(resets(demo_ops_total[6m]))'
        eval_time: 5m
        exp_samples:
          - labels: '{}'
            value: 1

      - expr: 'sum(count_over_time(demo_ops_total[6m]))'
        eval_time: 5m
        exp_samples:
          - labels: '{}'
            value: 6
```

In the 6m window ending at 5m, all six samples at t=0,1,2,3,4,5 minutes belong to the range (−1m, 5m]; the sole decrease is 120→5, so `resets` equals 1 and `count_over_time` equals 6.

### 12.1. Tests Should Not Compute `increase` by Subtracting First from Last

`increase(demo_ops_total[6m])` applies reset handling and **extrapolation**; do not assert `35−100=-65` or `35−100+120=55` without considering window boundaries and time coverage. `resets` and `count_over_time` are good choices for demonstrating behaviors with exact integer expectations.

### 12.2. When a Counter Drops Multiple Times

```text
100 → 10 → 30 → 2 → 15
```

There are **two** downward transitions (100→10 and 30→2); `resets` over a range covering those samples must count 2. If the `instance` label changes between the two drops, those may be **two different series**, and you should not force reset counting across distinct series by aggregating first.

### 12.3. Verifying with Promtool

```bash
promtool check rules /lab/reset.rules.yml
promtool test rules /lab/reset.test.yml
```

These are commands **learners run in a lab environment** that has the files in place, not a claim that this document executed them. Use the same `promtool` version as the target Prometheus when verifying version-sensitive semantics.

## 13. Testing a Missing Slot While the Counter Still Increases

```yaml
# /lab/missing.test.yml (assuming a valid rule file exists at /lab/reset.rules.yml).
rule_files:
  - /lab/reset.rules.yml
evaluation_interval: 1m

tests:
  - name: one-missing-observation
    interval: 1m
    input_series:
      - series: 'demo_ops_total{job="api",instance="a"}'
        values: '0 60 _ 180 240 300'

    promql_expr_test:
      - expr: 'sum(count_over_time(demo_ops_total[6m]))'
        eval_time: 5m
        exp_samples:
          - labels: '{}'
            value: 5

      - expr: 'sum(resets(demo_ops_total[6m]))'
        eval_time: 5m
        exp_samples:
          - labels: '{}'
            value: 0
```

When `tests[].interval=1m`, the six slots from t=0 to t=5m contain only **five real samples**, because t=2m is `_`. The Counter does not decrease between observed samples, so `resets=0`. The result cannot say whether the exporter emitted any value at t=2m.

### 13.1. One Missing Sample Does Not Mean `rate=0`

```promql
rate(demo_ops_total[5m])
```

When samples remain on both sides of a gap, Prometheus can estimate a positive rate from the observed slope and extrapolation. **Do not hardcode an exact `rate=1` expectation** without computing the exact window coverage and version-specific extrapolation algorithm. A `rate > 0` test can fit the contract “missing samples do not force traffic to zero.”

### 13.2. Window Containing Only One Sample

```yaml
# Samples missing across nearly the whole range:
input_series:
  - series: 'demo_ops_total{job="api",instance="b"}'
    values: '10 _ _ _ _'
```

If queried at 4m with `rate(demo_ops_total[2m])` specifically for `instance="b"`, the window (2m,4m] does not contain two samples, so `rate` **returns no valid rate**; the result is an empty vector for that series, **not 0**. Add a No Data test instead of only testing Counter resets.

## 14. Testing Stale Markers vs. Missing Samples

```yaml
# /lab/stale.test.yml
rule_files:
  - /lab/reset.rules.yml
evaluation_interval: 1m

tests:
  - name: stale-disables-instant-selector
    interval: 1m
    input_series:
      - series: 'demo_ops_total{job="api",instance="a"}'
        values: '10 20 stale _ _'

    promql_expr_test:
      - expr: 'sum(demo_ops_total{job="api"})'
        eval_time: 1m
        exp_samples:
          - labels: '{}'
            value: 20

      - expr: 'demo_ops_total{job="api"}'
        eval_time: 3m
        exp_samples: []

      - expr: 'sum(count_over_time(demo_ops_total{job="api"}[5m]))'
        eval_time: 3m
        exp_samples:
          - labels: '{}'
            value: 2

      - expr: 'sum(last_over_time(demo_ops_total{job="api"}[5m]))'
        eval_time: 3m
        exp_samples:
          - labels: '{}'
            value: 20
```

Explanation:

- t=0m has 10, t=1m has 20, t=2m is `stale`, and t=3m and t=4m have no numeric sample.
- At t=1m, the instant selector chooses 20.
- At t=3m, the instant selector **does not select** 20 because of the stale marker.
- In the range (−2m,3m], the two numeric samples 10 and 20 **still exist**, so `count_over_time=2` and `last_over_time=20`.

**This is a critical distinction to remember when testing staleness:** a range function seeing historical samples is not proof that the series is still current at query time.

## 15. Testing `absent` Before and After a Stale Marker

With input:

```text
t=0m   10
t=1m   20
t=2m   stale
t=3m   _
t=4m   _
```

The difference between:

```promql
absent(demo_ops_total{job="api",instance="a"})
```

and:

```promql
absent_over_time(demo_ops_total{job="api",instance="a"}[5m])
```

At t=3m, `absent(...)` returns a series with value 1 because the instant selector no longer has a current sample. **However**, `absent_over_time(...[5m])` typically **returns empty** at t=3m, because the range (−2m,3m] still contains two numeric samples at t=0 and 1m. Only at a later timestamp, once the 5m window holds no numeric samples at all, can `absent_over_time` return 1.

### 15.1. Two Different Detection Approaches

| Expression | Question Being Asked |
|---|---|
| `absent(metric{...})` | Does the instant selector currently select any series? |
| `absent_over_time(metric{...}[5m])` | Were there **no** numeric samples at all in the last 5m? |
| `count_over_time(metric{...}[5m])` | How many samples are in the window? |
| `present_over_time(metric{...}[5m])` | Is there at least one sample in the 5m window? |
| `time()-timestamp(metric{...})` | How old is the currently selected sample? |

### 15.2. Testing a Series Absent from the Beginning

If a metric has **never appeared**, both `absent` and `absent_over_time` can emit 1 for their respective fixed selectors. That is not necessarily an outage: the service might not be expected to emit the metric in that state. **Expected inventory** is needed to distinguish legitimate No Data from lost monitoring.

## 16. No Data Is Not Zero

Consider three services:

```text
Service A: Counter samples 10,10,10   → rate = 0 (no increase)
Service B: Counter samples 10,_,_      → old sample/gap/stale depending on ingestion
Service C: Series never existed       → instant selector returns empty
```

Querying:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
```

can yield 0 when a Counter exists steadily, which is **not equivalent** to empty when no series exist. Use:

```promql
sum(rate(http_requests_total{service="checkout"}[5m]))
  or vector(0)
```

only when the business logic has **proven a missing numerator truly means 0 events** and the data sources/targets are healthy. Otherwise, the fallback masks exporter/collector failures and makes error ratios or SLOs look artificially healthy.

### 16.1. Math of Zero vs. Absent

| Situation | Query Returns | Consequence |
|---|---|---|
| `rate` with enough samples, Counter flat | 0 | Measured 0 events/s |
| `rate` with only one sample | Empty | Insufficient observations for slope |
| Metric stale at time T | Empty for instant selector | No current valid value |
| `sum(empty)` | Empty under PromQL vector semantics | Does not turn into 0 automatically |
| `or vector(0)` after empty | Synthetic zero | Can erase the distinction between No Data and zero |

### 16.2. Error Ratio When the Denominator Is Empty

```promql
sum(rate(http_requests_total{code=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

If the denominator is empty or 0, do not interpret the ratio as 0%. Division may yield empty, NaN, or +Inf depending on vector matching and values. **Test cases must cover**: healthy target with zero HTTP traffic; all metrics missing; only 5xx missing; one Pod restart; enough data on one Pod while another Pod is stale.

### 16.3. Distinguishing Expected Services from Present Metrics

An expression:

```promql
up{job="checkout"} == 0
```

only covers **targets Prometheus currently knows about and scrapes**. If a target disappears from service discovery, it may not produce `up=0`. To alert on an expected fleet, you need a separate inventory source (such as `kube_pod_info` or deployment desired/current replica metrics by environment), combined with intentional vector matching. Do not build your inventory by counting the very series that might vanish and then call coverage 100%.

## 17. Alert `for` When Values Become Stale

`for` requires the condition to **keep returning matching result vector elements** across evaluations for a configured duration. If the expression stops returning series, the alert instance can leave pending/firing state according to rule semantics and `keep_firing_for`.

Example:

```yaml
groups:
  - name: lab-target-alerts
    interval: 1m
    rules:
      - alert: LabTargetDown
        expr: up{job="demo",instance="a"} == 0
        for: 2m
        labels:
          severity: warning
```

### 17.1. Unit Test for Positive Firing and Resolution

```yaml
# /lab/target-down.test.yml
rule_files:
  - /lab/target-down.rules.yml
evaluation_interval: 1m
tests:
  - name: down-then-recovers
    interval: 1m
    input_series:
      - series: 'up{job="demo",instance="a"}'
        values: '1 0 0 0 1'

    alert_rule_test:
      - eval_time: 2m
        alertname: LabTargetDown
        exp_alerts: []

      - eval_time: 3m
        alertname: LabTargetDown
        exp_alerts:
          - exp_labels:
              job: demo
              instance: a
              severity: warning

      - eval_time: 4m
        alertname: LabTargetDown
        exp_alerts: []
```

**Rationale:** t=1m first detects down → pending; t=2m is only 1m elapsed → not firing yet; t=3m reaches 2m → firing; t=4m `up=1` → `up==0` returns no series → inactive if `keep_firing_for` is absent.

### 17.2. When `up` Goes Stale Instead of Returning to 1

Replace the sequence with:

```text
values: '1 0 0 stale _'
```

At t=3m, because the stale marker occurs, `up==0` has no elements left. A previously pending alert **does not automatically become firing** just because the target still “seems inactive.” A separate `absent(up{...})` condition can detect series loss against inventory.

**Important:** in real scraping systems, a scrape failure while a target remains discovered usually writes `up=0`; a `stale` marker in fixtures simulates **the series vanishing from results**, not how Prometheus always represents a failed scrape.

## 18. Alert `keep_firing_for` on Sudden No Data

`keep_firing_for` keeps an already firing alert active for an extra period after the condition stops holding, avoiding false alert resolution from brief data loss. Example:

```yaml
groups:
  - name: lab-firing-hold
    interval: 1m
    rules:
      - alert: LabTargetDownWithHold
        expr: up{job="demo",instance="a"} == 0
        for: 1m
        keep_firing_for: 2m
        labels:
          severity: warning
```

### 18.1. Illustrative Timeline

```text
t0: up=0 → pending
t1: up=0 → firing (for=1m)
t2: up=1 → condition false, alert may remain firing due to hold
t3: up=1 → may still be within hold window depending on evaluation boundary
t4: up=1 → hold exceeded, alert stops firing
```

**Test exact `t3`/`t4` boundaries with `promtool` on the running version** rather than hardcoding boundary assumptions without testing. What is guaranteed: `keep_firing_for` **never fabricates data**, nor does it promote a pending alert to firing if it has never cleared `for`.

### 18.2. Risk of Setting Hold Too Long

If the metrics pipeline truly dies, `keep_firing_for:30m` can keep a “HighErrorRate” alert firing with no fresh evidence, preventing on-call responders from distinguishing current data from a held state. Pair it with a **No Data alert**, and choose a hold duration aligned with your SLA rather than turning telemetry loss into a misleading green/red signal.

## 19. Testing “Metric Missing” Alerts Without Replacing “Target Down”

A rule checking data inventory separately:

```yaml
groups:
  - name: lab-data-integrity
    interval: 1m
    rules:
      - alert: LabExpectedMetricMissing
        expr: absent(demo_ops_total{job="api",instance="a"})
        for: 1m
        labels:
          severity: warning
```

If metric input is:

```text
t0: 10
t1: 20
t2: stale
t3: _
t4: _
```

then `absent` begins producing output once the instant selector has no current data; the alert only fires after that state holds for `for`. However, **you cannot conclude from this alone that the target died**: job labels might have changed, the app might have stopped emitting the metric, or relabeling might have dropped it.

### 19.1. One Absent Series Does Not Represent Full Service Inventory

`absent(demo_ops_total{job="api",instance="a"})` checks **one fixed identity**. If a workload autoscales and Pod A is replaced cleanly by Pod B, this alert can false-positive. In Kubernetes, use expected Deployment/Service identities per system policy or separate Pod-lifecycle tests rather than pinning Pod names permanently.

### 19.2. Tests Should Not Depend on Arbitrary Label Ordering

`promtool` compares label sets semantically rather than by string ordering, but when declaring an alert's `exp_labels`, include the **exact effective labels** (from the expression, rule labels, and annotations if defined). Do not invent an `instance` label when `absent(metric{job=~"..."})` cannot infer one.

## 20. Reading Fixtures as an Actual Timeline

```yaml
tests:
  - name: example
    interval: 30s
    input_series:
      - series: 'demo_total{instance="a"}'
        values: '0 10 _ 12 stale 1 4'
```

Seven slots correspond to:

| Slot | Timestamp from Start | Value | Meaning |
|---:|---:|---|---|
| 0 | 0s | 0 | Numeric sample 0 present |
| 1 | 30s | 10 | Increases by 10 |
| 2 | 60s | `_` | No sample |
| 3 | 90s | 12 | Numeric sample 12 present |
| 4 | 120s | `stale` | Expiration marker |
| 5 | 150s | 1 | Same labelset returns with sample 1 |
| 6 | 180s | 4 | Increases by 3 |

**Do not treat “1 after stale” as automatically being a detected Counter reset**: `resets` over a range containing 12 before stale and 1 after stale can detect a numeric decrease, though in reality it may be a new process whose series lifecycle was interrupted. When evaluating business counts, inspect source metadata and lifetimes rather than relying solely on decrease detection.

### 20.1. Verifying Time Units

If `tests[].interval=30s`, then 4 slots = 2 minutes, not 4 minutes. `eval_time:2m` lands on slot 4, which is `stale`; `eval_time:2m30s` lands on slot 5. Staleness/`for` tests frequently fail because of miscalculated timestamps.

## 21. Left-Open / Right-Closed Windows Differ at Boundaries

```text
input interval = 1m
values at times:
  t=0m:   10
  t=1m:   20
  t=2m:   30
  t=3m:   40
  t=4m:   50
  t=5m:   60
```

At `eval_time=5m`:

- `demo_total[5m]` selects **t=1m through t=5m**; t=0m sits on the **left-open** boundary and is excluded.
- `demo_total[6m]` selects **t=0m through t=5m** (all six).
- `count_over_time(demo_total[5m])` = 5.
- `count_over_time(demo_total[6m])` = 6.

### 21.1. Separate Boundary Tests to Avoid Wrong Assertions

```yaml
promql_expr_test:
  - expr: 'sum(count_over_time(demo_total[5m]))'
    eval_time: 5m
    exp_samples:
      - labels: '{}'
        value: 5

  - expr: 'sum(count_over_time(demo_total[6m]))'
    eval_time: 5m
    exp_samples:
      - labels: '{}'
        value: 6
```

**Input data** must be declared in the same test group; these assertions are not standalone YAML files. That is why **fixtures and expected values** must be documented together in the same test rather than posting a PromQL snippet in isolation.

## 22. Counter Test Matrix: Six Required Behaviors

| Case | Samples | Expected `resets` | Behavior Checked |
|---|---|---:|---|
| Normal increase | `10 20 30 40` | 0 | Positive rate |
| Unchanged Counter | `10 10 10 10` | 0 | Zero rate when enough samples exist |
| One clear reset | `10 20 2 7` | 1 | Does not produce negative rate |
| Two clear resets | `10 1 9 0 4` | 2 | Counts two downward transitions |
| One missing slot | `10 _ 20 30` | 0 | Sample count drops, rate can stay positive |
| Masked restart | `10 _ 25 35` | 0 possible | Do not claim restart detection without a visible decrease |

**Test rule:** `resets` counts observable decreases within **one Counter series**; it does not check process lifecycle directly. For `rate`/`increase`, pay attention to actual elapsed time, reset adjustment, and extrapolation.

### 22.1. Testing Process Restarts Outside Prometheus

In an integration lab, a source exposing `process_start_time_seconds` can use:

```promql
changes(process_start_time_seconds{job="checkout"}[30m])
```

This observes **changes in process start time** if the exporter keeps emitting the metric with the same labelset. When Pod labelsets change or sources go missing, `changes` does not count “restarts” across old and new series. Do not treat it as a replacement for logs or Kubernetes restart counts.

### 22.2. Resets and Incorrectly Typed Counters

If an exporter emits `queue_length_total` whose value can decrease as items are processed, that metric is a **Gauge of queue depth**, not a Counter. `rate(queue_length_total[5m])` will interpret every queue decrease as a reset, creating phantom traffic. Testing should include **semantic review**: Counters grow monotonically over a lifecycle; Gauges go up and down.

## 23. Missing Samples Test Matrix

| Case | `values` at 1m Interval | `count_over_time(...[5m])` at t=4m | Meaning |
|---|---|---:|---|
| Complete data | `1 2 3 4 5` | 5 | Five numeric samples |
| One missing | `1 2 _ 4 5` | 4 | One gap |
| Two consecutive missing | `1 _ _ 4 5` | 3 | Two gaps |
| Only one | `1 _ _ _ _` | 1 | Insufficient for `rate` |
| No numbers at all | `_ _ _ _ _` | No range series | Not a default Count=0 |
| Stale in middle | `1 2 stale _ _` | 2 | Stale marker is not a numeric sample |

**Condition:** the 5m window at t=4m is (−1m,4m], which includes t=0m; `count_over_time` counts numeric samples only. For a range with zero samples, the result can be **empty** rather than value 0.

### 23.1. Missing Samples from Scrape Timeouts Do Not Necessarily Keep a Series Alive

In test fixtures, `_` merely omits a sample at that slot without generating a stale marker. In real scraping, however, when a scrape fails, Prometheus can write `up=0` and leave metric series un-updated/stale according to ingestion flow. To simulate a **full scrape failure**, test both `up` and stale lifecycle rather than only adding `_` to a Counter test.

### 23.2. Choosing Windows Based on Real Cadence

If export/scrape occurs every 60s, `rate(metric[30s])` routinely lacks two samples. At a 15s scrape interval, `rate(metric[5m])` usually has plenty of samples and is less noisy on a single failed scrape. **Longer windows** are smoother but **react slower**, especially during sudden traffic shifts.

### 23.3. Do Not Confuse `count_over_time` with Counter Value

`count_over_time(http_requests_total[5m])=20` means there were roughly 20 **Counter observations**, not 20 HTTP requests. To estimate request events in a range, use `increase` (noting extrapolation/reset caveats), not sample count.

## 24. Staleness and Lookback Test Matrix

Suppose the last numeric sample is at t=1m, and afterward:

| Case | t=2m | Instant Query at t=3m | Range Query `[5m]` at t=3m |
|---|---|---|---|
| Missing sample only, no stale marker | `_` | Can pick t=1m sample | Still has historical samples |
| Explicit stale marker | `stale` | Empty | Still has historical samples |
| Target removed, marker not written yet | No new sample | Can pick t=1m sample up to lookback limit | Still has historical samples |
| New sample returns at t=3m | Numeric value | Picks new sample | Includes old/new samples within window |
| No sample ever existed | `_` | Empty | Empty |

### 24.1. Why Test Both “Marker Present” and “Marker Absent”?

Prometheus has a lifecycle that writes stale markers when targets/series stop appearing, yet in some process restarts or remote-ingestion scenarios, markers may not be written or may not reach the backend. In those cases, results depend on lookback rather than staleness markers. Unit tests do not need to know where the input came from: just simulate **both input forms** to guarantee the desired rule behavior in each case.

### 24.2. Are Stale Markers Preserved in Remote Queries?

Do not assume every backend/remote-write path preserves identical stale semantics across all versions/protocols. Some systems perform separate dedup or gap handling, causing timestamp/marker differences. For acceptance testing, query **the same timestamp** on local Prometheus and the global/remote datasource, comparing:

```promql
demo_ops_total{job="api"}
```

```promql
last_over_time(demo_ops_total{job="api"}[5m])
```

If differences appear, inspect receiver/storage/query-layer semantics rather than immediately changing PromQL.

## 25. Counter Resets in Native Histograms

A Prometheus native histogram is **a structured sample with multiple buckets/count/sum**, unlike classic histograms exposed as separate `_bucket` Counters. A Counter reset for a native histogram can be detected when:

- Bucket populations decrease.
- Count decreases.
- Certain schema/zero-bucket changes match reset semantics.
- Counter reset hints signal a reset per the format.

Therefore:

```promql
resets(http_request_duration_seconds[1h])
```

can operate on **native histogram series** under supporting PromQL versions, not relying solely on a scalar float dropping. Mixing native histogram and float samples within the same range can also produce warnings or omitted elements in relevant functions.

### 25.1. Classic Histograms Must Check Bucket Consistency

```promql
rate(http_request_duration_seconds_bucket[5m])
```

Each `_bucket{le=...}` is a Counter series; if a Pod restarts, all buckets can reset, **though not necessarily observed cleanly on the exact same sample timestamp**. When computing p95:

```promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

`rate` must come before `sum`, keeping `le`. If one bucket is stale while others remain present, histogram aggregation can become incomplete or non-monotonic, causing query warnings or unreliable results. Unit tests should verify **complete bucket sets, consistent labels, co-occurring resets, and presence of the `+Inf` bucket**.

### 25.2. Exponential Histograms and Temporality

OTel `Sum/Histogram` can emit **delta** instead of cumulative temporality. If a converter writes delta values into Prometheus Counter series as raw cumulative values, `resets` and `rate` become meaningless. Never use a “Counter drops → resets=1” test to prove an OTLP source is configured correctly; verify **monotonicity, cumulative temporality, start timestamps, and converter state**.

### 25.3. No Need for Native Histogram Fixtures If `promtool` Does Not Support Them

Current `promtool` supports native histogram notation in `input_series.values`, though older binaries may lack it. When using it, pin the version and write focused tests for schema/buckets/hints. Avoid copying huge histogram payloads into every float Counter test when the goal is simply numeric reset detection.

## 26. Counter Does Not Decrease, Yet Rate Is Still Wrong

Observing zero resets does not guarantee the count is accurate. Example:

```text
t0 Counter = 100
t1 (missing)
t2 Counter = 120
```

Between t0 and t2, the application could have:

1. Actually processed 20 more events without restarting.
2. Processed 500 events, restarted, and had the new Counter reach 120.
3. Had an exporter cache lag behind and later emit 120.
4. Sent data from two sources with the same labelset, leaving the backend with out-of-order samples.

**PromQL cannot deduce which case happened from only samples 100 and 120.** A good unit test checks behavior on available observations, while integration tests verify **causal evidence** from process lifecycle, synthetic input traffic, and logs.

### 26.1. Synthetic Traffic to Verify Ingestion

In a lab:

```text
Generate 100 requests known to be processed by the service.
Read Counter before and after successful scrapes.
Without a restart, expected delta ≈ 100.
If a restart happens mid-test, raw Counter may decrease.
If scraping is sparse, wait at least a few intervals for samples.
```

**Do not assert `increase(...[1m]) == 100` strictly** if the query window is misaligned: `increase` extrapolates. For stricter lab verification, inspect raw counter observations at two data-aligned timestamps while confirming no resets occurred; in production, allow tolerance and timestamp alignment.

## 27. Two Easily Confused Loss Types: Lost Scrape vs. Lost Series

Suppose the `checkout` exporter exposes `http_requests_total` and `process_resident_memory_bytes`. Three scenarios:

| Scenario | `up` | HTTP Counter | Process Gauge |
|---|---|---|---|
| Scrape fails while target stays discovered | `0` | No new sample / stale | No new sample / stale |
| Scrape succeeds while Counter stops being exposed | `1` | Stale/absent | Continues updating |
| Target removed from discovery | May disappear | May go stale | May go stale |

So when a Counter goes missing, inspect `up` and other metrics from the **same target** before concluding the exporter died. On an OTLP push path, `up` does not exist per SDK sender, requiring heartbeats/inventory and receiver metrics.

### 27.1. Rules Checking a Fixed Target

```promql
up{job="checkout",instance="checkout-1:8080"} == 0
```

and:

```promql
absent(up{job="checkout",instance="checkout-1:8080"})
```

are **two independent conditions**: the first means the target exists and its scrape failed; the second means no `up` metric matches that identity. `absent` output yields labels inferred from exact matchers; do not assume every selector reconstructs full target inventory labels.

### 27.2. Label Changes Create a New Series

If target `instance=checkout-1:8080` changes to `instance=checkout-2:8080`, a query pinning instance 1 goes absent even though the service is healthy. In the lab, test **stable service identity** separately from **ephemeral pod instance identities**. Do not alert in production with `absent` pinned to an old Pod name when autoscaling is normal.

## 28. Recording Rules Can Stop Emitting Valid Samples Without Erroring

A recording rule:

```yaml
groups:
  - name: checkout-requests
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total[5m])
          )
```

If insufficient raw samples remain to compute `rate`, the expression can return an **empty vector**. Evaluation can **execute successfully** while writing no new recording output; previously recorded output series can be marked stale under recording rule lifecycles.

### 28.1. Testing Recorded Output Disappearing on No Data

In `promtool`, use `promql_expr_test` to assert directly:

```yaml
promql_expr_test:
  - expr: 'service:http_requests:rate5m{service="checkout"}'
    eval_time: 10m
    exp_samples: []
```

This assertion is valid only if **input fixtures genuinely produce no output** at t=10m under the loaded rules and evaluation schedule. Do not put it in a test file that still has source samples at t=9m–10m and declare “expected empty”; verify the `[5m]` window and staleness behavior properly.

### 28.2. Depending on a Recorded Metric

If an alert is:

```promql
service:http_requests:rate5m{service="checkout"} < 1
```

and the recording output disappears, `< 1` **returns empty** rather than firing “TrafficTooLow.” To alert on lost telemetry, add a dedicated alert for **expected service metric absence/freshness**. Likewise, a blank dashboard graph does not prove service traffic is zero.

### 28.3. Missed Rule Group Iteration vs. Stale Input

A recording rule can fail to append a sample at an expected slot because **rule group evaluation was skipped**, even when raw data is healthy. Check:

```promql
increase(prometheus_rule_group_iterations_missed_total[10m])
```

and:

```promql
increase(prometheus_rule_evaluation_failures_total[10m])
```

to separate scheduling/performance issues from missing data; `promtool test rules` **does not simulate CPU overload or missed runtime iterations**.

## 29. Dashboards and Alerts Can Differ Across Gaps

A Grafana time-series panel may connect points across a gap or display nulls depending on panel settings. Meanwhile, an alert evaluator running PromQL on a schedule may encounter:

- An instant vector picking an old sample still inside lookback.
- A stale marker making the instant vector empty immediately.
- A `rate` lacking enough samples and returning empty.
- A rolling window still retaining history and computing a rate.

**Never treat a continuous-looking graph line as proof that no samples were lost.** Check instant API queries, range queries, actual sample counts, timestamps, and alert state at the same evaluation time.

### 29.1. A Display Option Does Not Alter Semantics

Grafana provides options like connect null values, null as zero, or panel display thresholds. This is the **presentation layer**; choosing “connect” does not prevent raw Prometheus data from missing samples or going stale. Document clearly in dashboard legends and SLO queries that missing data must not automatically be treated as zero.

### 29.2. Units Prevent Misinterpretation

```promql
increase(http_requests_total[5m])
```

estimates **events/5m**, whereas:

```promql
rate(http_requests_total[5m])
```

is **events/second**. When testing expected thresholds, do not reuse the same number 100 across both expressions without converting units. For a flat Counter, rate 0 is valid when samples are present; for a missing series, empty requires a separate alert.

## 30. Error Ratio Testing Rules When the Numerator Is Missing

Suppose each request has a `status` label and a recording rule:

```yaml
groups:
  - name: api-slo
    interval: 1m
    rules:
      - record: service:http_5xx:ratio5m
        expr: |
          sum by (service) (
            rate(http_requests_total{status=~"5.."}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total[5m])
          )
```

Test cases:

| Case | Total Counter | 5xx Counter | Expectation |
|---|---|---|---|
| Enough samples, 5xx present | Increasing | Increasing | Reasonable positive ratio |
| Enough samples, no 5xx series | Increasing | Empty | Ratio can be empty, not auto-zeroed |
| Enough samples, 5xx Counter flat | Increasing | Samples present, flat | Numerator rate 0 → ratio 0 |
| All Counters missing | Empty | Empty | No data to evaluate SLO |
| Total Counter present, rate=0 | Flat | Flat/empty | Denominator 0 → no meaningful finite ratio |
| One Pod resets | Series reset individually | Series reset individually | `rate` before `sum` preserves semantics |

### 30.1. Conditional Zero-Fill Only Makes Sense When Qualified

If it is **confirmed** that every request increments the total Counter and 5xx series only appear after the first error, you may choose a 0 numerator fallback **scoped to services with request data**. Avoid an unconditional global `or vector(0)` because it strips service labels and hides missing data.

An intentional label-preserving pattern (illustrative only):

```promql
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
sum by (service) (
  rate(http_requests_total[5m])
)
```

**Limitation:** this pattern only builds a denominator when total Counter observations are sufficient; if total is absent, it does not synthesize fake zero service series. It still requires checking `denominator > 0`, expected inventory, exporter semantics, and Prometheus version. Do not treat returning ratio 0 when requests are absent as a universally valid SLO conclusion.

### 30.2. Avoiding Division by Zero

One filtering approach:

```promql
(
  sum by (service) (
    rate(http_requests_total{status=~"5.."}[5m])
  )
  or on (service)
  (0 * sum by (service) (rate(http_requests_total[5m])))
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
and on (service)
sum by (service) (
  rate(http_requests_total[5m])
) > 0
```

Under standard operator precedence, the combined expression should be reviewed as a whole, and unit tests must cover **a service with 0 requests, an absent service, and an absent 5xx Counter**. Never use `NaN == 0` or Grafana display overrides to “fix” a zero denominator.

## 31. Full Test: Missing Samples vs. Stale Marker in Alert Firing

Rule file for the test:

```yaml
# /lab/absence.rules.yml
groups:
  - name: data-integrity
    interval: 1m
    rules:
      - alert: LabTargetSeriesMissing
        expr: absent(up{job="api",instance="a"})
        for: 1m
        labels:
          severity: warning
```

Test case A with an explicit stale marker:

```yaml
# /lab/absence.test.yml
rule_files:
  - /lab/absence.rules.yml

evaluation_interval: 1m

tests:
  - name: explicitly-stale
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="a"}'
        values: '1 1 stale _ _'

    alert_rule_test:
      - eval_time: 2m
        alertname: LabTargetSeriesMissing
        exp_alerts: []

      - eval_time: 3m
        alertname: LabTargetSeriesMissing
        exp_alerts:
          - exp_labels:
              job: api
              instance: a
              severity: warning
```

Explanation: at t=2m, the stale marker makes `absent(up{...})` true, but only **pending**. By t=3m, the condition has held for 1m so it is **firing**.

### 31.1. Test Case B with Missing Samples Only, No Stale Marker

```yaml
tests:
  - name: missing-but-no-stale-marker
    interval: 1m
    input_series:
      - series: 'up{job="api",instance="a"}'
        values: '1 1 _ _ _ _ _ _'

    alert_rule_test:
      - eval_time: 3m
        alertname: LabTargetSeriesMissing
        exp_alerts: []

      - eval_time: 5m
        alertname: LabTargetSeriesMissing
        exp_alerts: []
```

This is a **second test group** appended to the same test file (not creating a separate rule file). At t=5m, the t=1m sample is only 4 minutes old, inside the default 5-minute lookback; the instant selector can still select `up=1` so `absent` has not fired yet.

**Do not place assertions right on the exact 5m lookback boundary** without checking the implementation and evaluation timestamps. To prove the alert becomes pending once lookback expires, extend clearly further out—for instance extending the sequence to t=8m and asserting subsequent timestamps.

### 31.2. Do Not Rely Uncritically on Default Lookback in Live Environments

If Prometheus runs with `--query.lookback-delta` other than 5 minutes, or a backend query engine enforces its own lookback policy, expected results differ. Record the **lookback configuration and binary version** in the test report. When markers are present, staleness follows marker semantics rather than waiting for timeout.

### 31.3. Do Not Use `absent` Alone to Conclude a Source Died

`absent(up{job="api",instance="a"})` can be true because the target left discovery or relabeling changed `job`/`instance`, not necessarily because the process crashed. Production practice needs expected identities from inventory and external monitoring to determine root cause.

## 32. Using `group_eval_order` When Rules Depend on Each Other

Two recording rule groups can evaluate at the same timestamp, and behavior should not depend on arbitrary execution order. Promtool test files support `group_eval_order` to fix the order of **listed groups** at the same evaluation time.

```yaml
# Example test file for dependent rule groups.
rule_files:
  - /lab/aggregations.rules.yml

evaluation_interval: 1m

group_eval_order:
  - raw-to-service
  - service-to-slo

tests:
  - name: ordered-dependent-recordings
    interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout"}'
        values: '0+60x6'

    promql_expr_test:
      - expr: 'service:http_requests:rate5m{service="checkout"}'
        eval_time: 6m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 1
```

This example shows **one expression assertion** and requires a `/lab/aggregations.rules.yml` file defining those groups and recording metric. With a steady +60/min Counter, expected rate ≈ 1 event/s under regular cadence/windowing. If different `promtool` versions produce minor rounding differences, consider `fuzzy_compare: true` or tool-supported tolerance strategies; **never widen tolerance to hide logic bugs**.

### 32.1. Group Order in Unit Tests vs. Production Scheduling

`group_eval_order` enforces deterministic order **during unit tests**; it does not guarantee production runs groups in the same order or synchronized every time. If two recording rules have a tight same-timestamp dependency, place them in the **same group** in order; if split across groups, account for possible lag/staleness.

## 33. Testing `rate` with Only One Remaining Sample

`rate` needs at least two valid float samples in the window to estimate a slope. Test case:

```yaml
rule_files:
  - /lab/reset.rules.yml

evaluation_interval: 1m
tests:
  - name: insufficient-samples
    interval: 1m
    input_series:
      - series: 'demo_ops_total{job="api",instance="single"}'
        values: '100 _ _ _ _ _'

    promql_expr_test:
      - expr: 'rate(demo_ops_total{instance="single"}[3m])'
        eval_time: 2m
        exp_samples: []

      - expr: 'rate(demo_ops_total{instance="single"}[3m])'
        eval_time: 5m
        exp_samples: []
```

At t=2m, the range (−1m,2m] holds **one** sample at t=0; at t=5m, the range (2m,5m] holds **zero** samples. Neither case returns a valid float rate.

### 33.1. Comparing Single-Sample Case Against a Flat Counter

Control case:

```yaml
input_series:
  - series: 'demo_ops_total{job="api",instance="steady"}'
    values: '100 100 100 100 100 100'
```

With multiple samples and a non-increasing Counter, `rate` legitimately equals 0. **Empty and 0 are two different expected outputs**, so both tests are needed. If the business treats “0 traffic” as an outage, the alert must verify that sufficient data samples exist; otherwise, lost telemetry can look indistinguishable from zero traffic or vice versa.

## 34. Combined Scenario: Counter Reset + Stale + Recovery

```text
T=0m    100
T=1m    120
T=2m    3       ← observed reset
T=3m    _       ← missing sample
T=4m    stale   ← series expires
T=5m    _       ← no sample
T=6m    10      ← same labelset emits samples again
T=7m    25
```

### 34.1. Questions to Include in the Test Suite

| Time | Expression | What to Verify |
|---|---|---|
| t=2m | `resets(counter[3m])` | One decrease 120→3 present |
| t=3m | `count_over_time(counter[4m])` | Missing t=3m is not counted as 4 samples |
| t=5m | `counter` | Empty due to t=4m stale marker |
| t=5m | `last_over_time(counter[5m])` | Can still pick numeric sample from before stale |
| t=6m | `counter` | Current sample present again |
| t=7m | `resets(counter[8m])` | Seeing 3→10 across stale **creates no new numeric reset**; earlier reset remains visible if still in range |

**Advanced exercise:** if the stream resumes with value 2 at t=6m instead of 10, `resets` can detect an additional downward step relative to the pre-stale sample 3 depending on range coverage, yet that alone does not prove it was a second process restart. Reset/lifecycle testing should incorporate Pod/process metadata.

### 34.2. Distinguishing Stale from Reset When a Source Returns

A stale marker does not reset a Counter back to 0. It simply indicates **the series ceased to be current** at a point in time. Once a source emits samples again with the same labelset, range functions see numeric samples on both sides of the stale marker; reset detection operates on observed samples and hints.

### 34.3. Do Not Expect Prometheus to Backfill Unscraped Slots

Once an exporter or Prometheus recovers, standard Prometheus does not invent samples that were never collected at t=3m or t=5m. Backends with ingestion replay or remote queues can flush **previously buffered samples**, not unmeasured data.

## 35. Practicing Prometheus HTTP API Queries at Fixed Timestamps

`promtool test rules` is a deterministic unit test; when verifying a **running Prometheus server**, query a fixed evaluation timestamp:

```bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=resets(http_requests_total{job="checkout"}[30m])' \
  --data-urlencode 'time=1765000000'
```

The value `1765000000` is an example timestamp and **does not represent the current time**; choose a timestamp containing data in your lab TSDB. Compare against:

```bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=count_over_time(http_requests_total{job="checkout"}[30m])' \
  --data-urlencode 'time=1765000000'
```

### 35.1. `status=success` Does Not Guarantee Data Exists

The Prometheus HTTP API can return JSON `status:"success"` with `data.result:[]`. This only means **the query executed without error** and matched no series at that evaluation time. To diagnose, check metric names/labels, query timestamp, retention, target discovery, staleness, missing samples, and HTTP response warnings/infos (if any).

### 35.2. Using `query_range` to Inspect a Timeline

```bash
curl --fail --silent --show-error --get \
  'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=http_requests_total{job="checkout"}' \
  --data-urlencode 'start=1764999100' \
  --data-urlencode 'end=1765000000' \
  --data-urlencode 'step=15s'
```

**Caution:** range queries return instant vector evaluation steps, **not raw scrape timestamps**. When distinguishing a fresh sample from an older lookback-selected sample, also query `timestamp(metric)` or appropriate range/sample functions; do not count points in `query_range` as actual scrape counts.

### 35.3. HTTP APIs Have Auth and Timeouts

`/api/v1/query` and `query_range` endpoints may sit behind a reverse proxy/TLS/auth; never place tokens in query strings or curl history. `promtool` unit tests need no access to production Prometheus. When inspecting production, use narrow time ranges, bounded series scope, and read-only credentials; avoid triggering expensive queries.

## 36. Building a CI Test Suite for PromQL Changes

A solid test suite separates **logic checks** from connectivity or deployment checks. A CI pipeline assumes rules and test files are reviewed alongside code:

```text
Git change
   ↓
Lint YAML/config
   ↓
promtool check rules
   ↓
promtool test rules (reset/missing/stale/for)
   ↓
Review metric naming/labels/cardinality
   ↓
Canary test Prometheus
   ↓
Deploy to production with rollback
```

Example shell commands executed **on a lab/project repository containing real files**:

```bash
promtool --version
promtool check rules ./rules/*.yml
promtool test rules ./tests/*.test.yml
```

**Note:** wildcard syntax `./tests/*.test.yml` is expanded by shells that support it, and the `promtool` binary also has its own globbing rules; in Windows PowerShell, paths and wildcards may behave differently than in Bash. Never report “PASS” in verification results when the commands have not actually been run.

### 36.1. What Must Be Tested for Each Metric Change?

| Change | Required Tests |
|---|---|
| Rename Counter | New metric name/labels + no-data on old selector |
| Change route labels | Label cardinality, uniqueness, absence of old labels |
| Change scrape interval | Range windows with enough samples, alert `for`, rate stability |
| Add retries / remote write | Gaps, out-of-order, dedup, staleness |
| Change recording expression | Reset/missing/stale + expected outputs |
| Change alert expression | Pending/firing, missing data, `keep_firing_for` |
| Enable native histograms | Mixed sample types, reset/schema changes |
| Change SD / relabeling | `up` targets and expected inventory/absence |

### 36.2. Pin Prometheus and Promtool Versions

Keeping `promtool` on the same release family as production Prometheus keeps unit tests aligned with runtime semantics. Do not use tests run on a much older binary to prove newer features like native histograms or current PromQL functions work. During upgrades, inspect warnings/annotations and rule-unit-test semantic changes.

### 36.3. Do Not Test Syntax Alone

```bash
promtool check rules ./rules/checkout.yml
```

proves structure and expressions are syntactically accepted; it **does not** verify Counter reset or No Data behavior. `promtool test rules` requires `promql_expr_test` and `alert_rule_test` entries with proper fixtures.

## 37. Separating Unit Tests from Integration Tests

| What Must Be Proven | Promtool Unit Test | Live Lab Prometheus Needed |
|---|---|---|
| `resets` counts a numeric drop | Yes | Not required |
| `_` is not counted as a sample | Yes | Not required |
| `stale` makes instant queries empty | Yes | Not required |
| Alert `for` transitions pending→firing | Yes | Not required |
| Scrape timeout produces `up=0` | Simulated via fixtures only | Yes, to test HTTP scraper |
| K8s target removed from discovery | Simulated output only | Yes, with real discovery |
| Exporter restarts and resets Counter | Simulated decreasing input only | Yes, to verify instrumentation lifecycle |
| Remote receiver preserves stale markers | Not tested end-to-end | Yes, local/remote query comparison |
| Grafana panel connects nulls | No | Yes, Grafana display test |
| Alertmanager sends notifications | No | Yes, integration/e2e test |

**Principle:** unit tests validate **logic against simulated data**; integration tests validate **real components emit the expected data types and route properly**; end-to-end tests validate downstream consumers behave correctly. Never call unit tests load or failover tests.

### 37.1. Environment Isolation for Integration Labs

- Isolate namespaces/VMs/container networks from production.
- Use synthetic exporters/counters; do not shut down critical targets.
- When testing scrape failures, manipulate only lab targets and keep a recovery path ready.
- Never use production Alertmanager to test intentional no-data alerts.
- Never change global `--query.lookback-delta` in production just to make a test pass easily.
- Record timestamps, labels, exporter version, scrape/evaluation intervals, and rule test results.

## 38. Lab A — Intentionally Resetting a Synthetic Counter

**Objective:** prove PromQL recognizes resets and rate queries stay non-negative.

Assume a lab application exposes `lab_events_total`, incrementing on synthetic traffic.

### 38.1. Scenario

1. Start the lab exporter and let Prometheus scrape every 15s.
2. Send enough requests to drive Counter from 0 to ≥100.
3. Record Counter value, `process_start_time_seconds`, and timestamps.
4. Restart **only the lab exporter**, never production Prometheus.
5. Generate additional requests so the new Counter reaches ≥10.
6. Query:

```promql
resets(lab_events_total{job="lab-exporter"}[15m])
```

```promql
rate(lab_events_total{job="lab-exporter"}[5m])
```

```promql
count_over_time(lab_events_total{job="lab-exporter"}[5m])
```

### 38.2. Acceptance Criteria

- At least **two numeric samples** exist on each side of the reset with an observable decrease.
- `resets` increments by the exact observed decreases within the window, without misattributing a new Pod label lifecycle.
- `rate` produces no negative rate from the reset.
- If samples are missing, `rate` may return empty or differ from exact expected traffic; do not force a “pass” by enlarging lookback.

### 38.3. When No Reset Is Observed

Check whether restarting changed `instance`/`pod` labelsets, and whether the new Counter exceeded the old value **before the next scrape**. Seeing zero `resets` is not necessarily a Prometheus failure; sample evidence may simply be absent.

## 39. Lab B — Inducing One or More Missing Samples on a Lab Target

**Objective:** observe sample interruption and differences between `count_over_time`, `up`, and Counter values.

1. Establish a 10-minute baseline scraping the lab target every 15s.
2. Block **only the lab exporter** for an authorized period, or simulate an error on the lab HTTP endpoint.
3. Read `up{job="lab-exporter"}` and HTTP scrape logs; verify whether the target remains in discovery.
4. Restore the lab endpoint.
5. Compare sample counts and timestamps:

```promql
count_over_time(lab_events_total{job="lab-exporter"}[5m])
```

```promql
time() - timestamp(lab_events_total{job="lab-exporter"})
```

```promql
count_over_time(up{job="lab-exporter"}[5m])
```

### 39.1. Check That Exposes the Difference

While the target stays in the scrape pool and scrapes fail, Prometheus can keep recording `up=0` because it is a **self-generated scrape metric**. Meanwhile, the exporter Counter gets no new samples and may become stale. Hence `count_over_time(up[5m])` can still have more samples than `count_over_time(lab_events_total[5m])` — this is valid behavior.

### 39.2. Do Not Assume All Metrics Go Missing Simultaneously

An exporter can return HTTP 200 yet omit a single metric family due to instrumentation. Then `up=1` holds, `count_over_time(lab_events_total[5m])` drops, while other metrics continue collecting data. Test both failure modes: **scrape failure** and **metric family absence**.

### 39.3. Post-Test

After recovery, verify new data lands in TSDB and test alerts resolve per policy. Document whether the real gap held missing samples or stale markers, rather than treating continuous lines in Grafana as proof nothing was lost.

## 40. Lab C — Target Disappearing from Discovery

**Objective:** verify how `up=0` differs from `up` absent when a target leaves discovery.

Safe staging scenario:

1. Create a lab Pod matched by Prometheus Kubernetes SD.
2. Confirm the target appears in `/targets` with `up=1`.
3. Remove or change the label selector **only on the lab Pod** so it no longer matches discovery.
4. Confirm the target leaves the target list after SD refresh.
5. Run instant queries on `up` at later timestamps to inspect staleness/absence behavior.
6. Verify `up==0` vs. `absent(up{...})` alerts on the **fixed lab identity**.
7. Restore Pod/labels and confirm current metrics resume.

### 40.1. Key Acceptance Criteria

- `up==0` must not be treated as guaranteed detection for every target removal.
- Critical services need a dedicated expected inventory/check.
- If markers are delayed or lost across a Prometheus restart, lookback can retain old samples temporarily.
- Queries against **local Prometheus vs. a global query layer** can exhibit different staleness/dedup paths; verify on the right datasource.

### 40.2. Never Test in Production Without a Change Window

Never delete Pods or modify selectors of critical applications just to prove `absent`. Use a lab resource with clear ownership/rollback and full change audit.

## 41. Runbook A — Counter Rate Spikes or Drops Negative After Deploy

**Symptom:** Dashboard shows 100× request rate, anomalous negative values, or spikes right after a Pod restart.

### 41.1. Verify Inputs

1. Query raw `http_requests_total` by `instance, pod, job, code` before aggregating.
2. Check whether labels changed between old/new Pods or two replicas wrote the same labelset.
3. Inspect `resets(Counter[30m])` per series.
4. Inspect `count_over_time` and real sample counts; a long gap can mask a restart.
5. Check `process_start_time_seconds`, container restarts, and deployments.
6. Inspect Counter instrumentation: is a Gauge misnamed `*_total`, or was OTLP Delta converted improperly?

### 41.2. Inspect the Expression

```promql
sum by (service) (
  rate(http_requests_total[5m])
)
```

Compare against the broken query:

```promql
rate(
  (sum by(service)(http_requests_total))[5m:]
)
```

If a broken query aggregates before reset handling, fix the rule/query before raising limits. For `increase` charts, verify units: total events/window vs. events/s.

### 41.3. When a Reset Happened Yet `resets=0`

Possible reasons:

- The reset was masked by missing samples or rapid growth of the new Counter.
- The Pod received a new labelset, forming a separate series.
- The query window failed to cover both comparison samples.
- Counter metrics were dropped or relabeled before TSDB ingestion.

**Never claim “Prometheus lost reset detection” without checking all four possibilities.**

### 41.4. Incident Closure Criteria

Post-reset traffic estimates match request logs or load tests; no double ingestion or label collision remains; alerts/recording rules are updated alongside regression unit tests.

## 42. Runbook B — Missing Samples While Target Remains Present

**Symptom:** charts show gaps, `count_over_time(Counter[5m])` drops, yet the target has not disappeared completely from `/targets`.

### 42.1. Rapid Triage Tree

```text
Is target still discovered?
  ├── No → Runbook C (SD/target removal)
  └── Yes
       ├── up=0? → Scrape failure: timeout/network/auth/exporter
       └── up=1?
            ├── Only metric family X missing? → instrumentation/relabeling/conditional metric
            ├── All metrics missing? → inspect scraper timestamps, TSDB ingest
            └── Some samples delayed? → scrape duration/timeout/queue
```

### 42.2. Narrowing-Down Queries

```promql
up{job="checkout"}
```

```promql
count_over_time(http_requests_total{job="checkout"}[5m])
```

```promql
time() - timestamp(http_requests_total{job="checkout"})
```

```promql
scrape_duration_seconds{job="checkout"}
```

```promql
scrape_timeout_seconds{job="checkout"}
```

`scrape_duration_seconds` and `scrape_timeout_seconds` report target scrape duration and timeout budget across many Prometheus versions; verify actual `HELP/TYPE` metadata. Duration close to timeout increases scrape failure risk. If `up=1` yet one metric vanishes, inspect `metric_relabel_configs`, size/body limits, exporter output, and recent instrumentation releases.

### 42.3. When Only One Scrape Was Missed

With a 15s interval, a single missing slot amid steady growth before and after allows `rate[5m]` to approximate baseline traffic via extrapolation. Do not close the issue as “no impact” solely because SLO ratios look fine: missing samples still indicate degraded data coverage and warrant monitoring thresholds.

### 42.4. Incident Closure Criteria

Source metrics emit completely again, sample count/freshness recover, `up` stabilizes, scrape errors cease, and downstream alerts are not masked by missing→zero fallbacks.

## 43. Runbook C — Series Stale, Vanishing from Queries, or Changing Identity

**Symptom:** raw series disappears from instant selectors while historical range queries still show old samples.

1. Check if metric selector/name/labels changed from a code release, relabeling, or metric rename.
2. Check if the target remains in discovery and check `up`.
3. If the exporter is up, check whether `GET /metrics` on that exact target still exposes the metric family.
4. Query one instant timestamp before staleness and one after, using the `time` parameter where needed.
5. Compare `metric` against `last_over_time(metric[5m])` to surface historical samples.
6. Check whether local TSDB and remote/global query layers differ in staleness semantics or lag.
7. Inspect `query.lookback-delta` and potential delayed/dropped markers across restarts.
8. Record expected inventory (deployment/instance/service) and determine whether the source is down, the metric was removed, or it was a healthy replacement.

### 43.1. Do Not “Recover Data” with Zero-Fill

If a metric is absent because the exporter stopped emitting it, `or vector(0)` only injects a synthetic zero in the query; it **does not fix scraping, TSDB, or source instrumentation**. Doing so can turn an alarming “No Data” incident into fake normalcy.

### 43.2. When Targets Replace Automatically

If an old instance goes stale and a new one comes up healthy, that can be normal Pod replacement. Aggregate across live instances for service-level traffic; use pod lifecycle inventory and metadata when tracking restarts/drops. Do not treat the disappearance of one ephemeral Pod name as full-service downtime.

## 44. Runbook D — Alert Fails to Fire or Auto-Resolves on No Data

**Symptom:** an alert like `LowTraffic` or `HighErrorRate` does not fire even though operators observe an incident.

1. Check the Rules API `/api/v1/rules` to confirm the rule group is loaded and `health` is OK.
2. Check `/api/v1/alerts` to distinguish `inactive`/`pending`/`firing`.
3. Query the exact expression at the alert evaluation timestamps.
4. Inspect input Counter sample counts, resets, staleness, and denominators.
5. Check `for`: if series become empty for one cycle, pending state can clear/reset under rule semantics.
6. Check `keep_firing_for` if a firing alert is held across a short outage.
7. Check `prometheus_rule_group_iterations_missed_total` in case the scheduler skipped cycles.
8. If Prometheus shows the alert firing without notifications, investigate Alertmanager/downstream separately.
9. Add `stale`/`_`/zero regression tests.

### 44.1. False Resolution Case

```text
T0 high error ratio → alert pending
T1 still high → alert pending
T2 metric stale → expression empty
T3 metric returns high → alert restarts pending from zero
```

When `for` is long, a brief data gap can delay firing or falsely resolve state. Consider `keep_firing_for` **for already-firing alerts** plus a dedicated No Data alert, rather than assuming keep-firing preserves pending state indefinitely.

### 44.2. False Negative Due to Missing Numerator

If error Counter series appear only when errors occur, having no error series does not automatically imply service health: confirm the total Counter still has samples and instrumentation is not dropping metrics. Apply numerator zero-fill **strictly across groups with valid denominators**, alongside a missing-data alert.

## 45. Misconceptions and Testing Anti-Patterns

| Misconception | Why It Is Wrong |
|---|---|
| “A decreasing Counter means negative traffic.” | It can be a reset; `rate` must adjust for resets |
| “`resets=0` proves the process never restarted.” | Resets can be hidden by gaps or new labelsets |
| “`increase` always equals an integer event count.” | Extrapolation produces fractional values |
| “`rate=0` means the metric is missing.” | A Counter with enough samples can legitimately stay flat |
| “Missing sample `_` equals zero.” | `_` means no sample, not 0 |
| “Missing sample `_` always becomes stale.” | The `stale` marker is a separate signal |
| “A stale marker is an ordinary NaN Counter value.” | It is a special marker governing staleness |
| “After stale, `last_over_time` must be empty.” | Range functions can see historical samples before stale |
| “If the API returns HTTP 200, the query has series.” | `data.result` can be empty |
| “`query_range step=15s` means 15s scraping.” | Query resolution differs from scrape interval |
| “`count_over_time=20` means 20 requests.” | It means 20 samples, not events |
| “`rate(sum(Counter))` matches `sum(rate(Counter))`.” | Individual series resets can be masked when summed first |
| “`resets` counts all restarts.” | It counts observable decreases within a single series |
| “A stale marker deletes historical samples.” | Historical ranges still contain old samples within the window |
| “Instant lookback is permanently 5m everywhere.” | Defaults can vary by configuration or version |
| “Targets dropped from discovery always have `up=0`.” | `up` can go stale or absent |
| “`up=1` guarantees all metric families are exposed.” | An HTTP 200 exporter can omit a metric |
| “Alert `up==0` catches every disappearing service.” | Expected target inventory/absence checks are needed |
| “`absent` on an old Pod name proves service outage.” | Pod names change during normal rollouts |
| “Adding `or vector(0)` always fixes No Data.” | It can mask telemetry loss |
| “`promtool check rules` tests runtime staleness.” | It only checks rule syntax |
| “`promtool test rules` tests scrape network failover.” | It only simulates input data and rules |
| “Passing with a monotonic Counter covers all edge cases.” | You need resets, gaps, stale, churn, and zero tests |
| “Alert `for` stays pending when the expression returns empty.” | Condition must remain matched per rule semantics |
| “`keep_firing_for` fires pending alerts when source dies.” | It only holds already-firing alerts after conditions clear |
| “Remote storage always shares local staleness.” | Backend/query-layer semantics must be verified |
| “Native histogram resets only happen when sum drops.” | Buckets/count/schema/hints also carry reset semantics |
| “A query failed because its result is empty.” | Empty can be a valid, successful execution |
| “Grafana connecting nulls proves sufficient samples.” | That is purely a presentation option |
| “A test file PASS means production alert delivery passes.” | Alertmanager/delivery needs integration testing |

## 46. Self-Check Questions

1. **May a Counter decrease during normal operation?** Not under Counter semantics, aside from resets or instrumentation bugs.
2. **Is `last-first` safe across resets?** No.
3. **Which function returns rate per second?** `rate`.
4. **Which function estimates increase over a window?** `increase`.
5. **Which function counts observable Counter decreases?** `resets`.
6. **Why must `rate` run before `sum`?** To handle resets on each individual Counter series.
7. **Can `increase` return fractional numbers?** Yes, due to extrapolation.
8. **Does `resets=0` guarantee no restart occurred?** No.
9. **When a Pod changes its `instance` label, is it still the same series?** No, it is a new labelset.
10. **Does `process_start_time_seconds` help provide restart evidence?** Yes, if samples and matching identity exist.
11. **What does `_` mean in promtool?** A missing slot with no sample.
12. **What does `stale` mean in promtool?** A marker indicating the series is no longer current.
13. **Is `_` automatically equivalent to a stale marker?** No.
14. **Can a failed scrape still record an `up` sample?** Yes, `up=0` for a discovered target.
15. **Does a target removed from discovery always emit `up=0`?** No.
16. **When does an instant selector pick an older sample?** When it is still within lookback and not blocked by a stale marker.
17. **What is the typical default lookback?** 5 minutes, configurable.
18. **Does a range selector include samples exactly on the left boundary?** No, it is left-open.
19. **Does a range selector include samples on the right boundary?** Yes, it is right-closed.
20. **Can `last_over_time` see a sample before a stale marker?** Yes, if it falls within the window.
21. **What does `count_over_time` count?** Samples in the range, not Counter events.
22. **With only one sample in the window, does `rate` return zero?** No, insufficient data to calculate rate.
23. **With enough samples and a flat Counter, what is `rate`?** Zero.
24. **What does `absent(metric)` ask?** Whether any matching instant vector element exists at evaluation time.
25. **What does `absent_over_time(metric[5m])` ask?** Whether any sample exists anywhere in the 5m range.
26. **After a stale marker, can `absent` and `absent_over_time` differ?** Yes.
27. **Is `query_range step` the same as scrape cadence?** No.
28. **What does `promtool test rules` use `_x3` for?** Three consecutive missing slots.
29. **How many samples does `'0+5x3'` generate?** Four.
30. **What is `tests[].interval`?** The time spacing between input samples.
31. **What is `evaluation_interval`?** The rule evaluation schedule in tests when not overridden by a group.
32. **Where is `eval_time` measured from?** The test group's `start_timestamp` (default 0).
33. **Does `promtool check rules` prove reset semantics are correct?** No.
34. **Does `promtool test rules` simulate real scrape timeouts?** No, it only simulates inputs.
35. **Can alert `for` reset pending state when the expression returns empty?** Yes.
36. **Does `keep_firing_for` apply to already-firing alerts?** Yes.
37. **Does `keep_firing_for` generate missing samples?** No.
38. **Should No Data always be forced to zero with `or vector(0)`?** No, not without proven semantics.
39. **Does `up=1` guarantee a given app metric exists?** No.
40. **If the 5xx Counter is absent, is the error ratio zero by default?** No; policy and denominator checks are needed.
41. **Are native histogram Counter resets based only on count?** No; buckets, schema, and reset hints also matter.
42. **Will Prometheus automatically backfill unscraped gaps after a restart?** Not by default.
43. **Are `sum(rate(...))` and `rate(sum(...))` identical?** Not across independent resets.
44. **Is an HTTP API success response with `result:[]` a query error?** No.
45. **Does Grafana “connect null values” alter TSDB data?** No.
46. **Does a firing alert in Prometheus prove a notification was sent?** No.
47. **What must the best unit tests specify?** Fixtures, eval time, expression, and expected labels/values.
48. **Besides a steadily rising Counter, what should SLO tests cover?** Resets, missing samples, staleness, zeros, label churn, and zero denominators.
49. **Why is an external monitor needed?** A dead self-monitoring process cannot alert on itself.
50. **What does full test acceptance require?** Passing unit tests plus verified integration readback and proper alert/datasource behavior.

## 47. Acceptance Checklist for Counter, Missing, and Staleness Tests

| Item | Acceptance Criterion |
|---|---|
| Scope | Test suite covers Counter reset, missing, and stale goals individually |
| Metric semantics | Correct Counter/Gauge/Histogram type, units, labelset identity |
| Test data timeline | Every sample has an unambiguous timestamp slot |
| Basic Counter | Test exists for a steadily increasing Counter |
| Steady Counter | Test exists for multiple flat samples → rate 0 |
| Observed reset | Test exists for Counter decrease in one series → `resets=1` |
| Multiple resets | Test covers at least two decreases in the same range |
| Masked reset | Test covers missing samples hiding a reset and documents detection limits |
| Aggregate order | `rate`/`increase` precedes `sum`, preserving per-series Counter resets |
| Single missing sample | `_` is not counted as a sample or zero |
| Multiple missing | Test covers two or more consecutive missing slots |
| Insufficient rate | One/zero samples in window tested → empty |
| Stale marker | Test confirms `stale` prevents instant vectors from selecting old values |
| No stale marker | Test confirms missing without marker retains old sample within lookback |
| Range functions | Verifies historical samples can still appear after stale |
| Lookback boundary | Documents default/flags and out-of-window cases |
| Range boundary | Left-open / right-closed asserted at exact eval times |
| Absent | `absent` and `absent_over_time` tested distinctly |
| Expected inventory | Cross-checks expected service/target identities from a trusted source |
| `up` semantics | Scrape failure vs. target removal tested separately |
| Alert `for` | Pending→firing transitions across consecutive evaluations |
| Alert No Data | Empty vectors do not automatically become 0 |
| `keep_firing_for` | Verified to hold firing across gaps without holding pending erroneously |
| Recording rules | Missing inputs making outputs empty/stale are evaluated |
| Label churn | New Pod/instance does not get mistaken for a single-series reset |
| Histograms | Classic bucket/naming and native histogram resets tested if applicable |
| OTLP / Remote write | Temporality, out-of-order, and stale propagation checked if used |
| CI version | `promtool` pinned to match server version |
| Syntax | `promtool check rules` passes on actual files |
| Logic | `promtool test rules` passes on real fixtures |
| Evidence | Records test name, eval_time, expected values, and secret-free logs |
| Integration | Exporter scrape/readback passes, not unit tests alone |
| Data coverage | `count_over_time` and sample freshness measured against cadence |
| Remote backend | Compares local/global query semantics and receiver lag if applicable |
| Alert delivery | Alertmanager configuration and end-to-end notifications tested if in scope |
| Dashboard | Does not bridge gaps or zero-fill in a way that masks No Data |
| Performance | Tests do not run overly heavy PromQL against production |
| Recovery | Lab cleanup and target/config rollback clearly documented |
| Owner | Responsible test owner and residual risk conclusions recorded |
| Post-change | Canary executed and data/rules checked over sufficient intervals |

### 47.1. Sample Test Report Template

```text
TEST ID: prometheus-counter-missing-stale
OWNER: Observability Team
PROMETHEUS VERSION: <match live environment>
PROMTOOL VERSION: <match live environment>
SCRAPE INTERVAL: 15s
EVALUATION INTERVAL: 1m
LOOKBACK DELTA: <configured value or verified default>

UNIT TEST
  Monotonic Counter:          PASS / FAIL / NOT_RUN
  Visible Counter reset:      PASS / FAIL / NOT_RUN
  Hidden reset due to gap:    PASS / FAIL / NOT_RUN
  Single missing sample:      PASS / FAIL / NOT_RUN
  Insufficient samples:       PASS / FAIL / NOT_RUN
  Explicit stale marker:      PASS / FAIL / NOT_RUN
  Instant/range divergence:   PASS / FAIL / NOT_RUN
  Alert for/hold behavior:    PASS / FAIL / NOT_RUN

INTEGRATION
  Exporter restart:           PASS / FAIL / NOT_RUN
  Scrape failure:             PASS / FAIL / NOT_RUN
  Target removal:             PASS / FAIL / NOT_RUN
  Local TSDB readback:        PASS / FAIL / NOT_RUN
  Remote query parity:        PASS / FAIL / NOT_APPLICABLE
  Alertmanager delivery:      PASS / FAIL / NOT_APPLICABLE

RESULT
  Overall: PASS / FAIL / INCOMPLETE
  Evidence: <query timestamps, redacted logs, and artifacts>
  Known limitations: <stale markers, delta, label churn, sampling gaps>
  Blockers: <list or NONE>
```

**Never record PASS for cases that were not executed.** This Markdown guide provides **test designs and examples**, and does not itself run `promtool` or perform fault injection against live systems.

## 48. Official References

- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): `promtool test rules`, expanding notation `a+bxn`, `_`, `stale`, `promql_expr_test`, `alert_rule_test`, `group_eval_order`.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant selectors, left-open/right-closed range selectors, lookback, staleness, query steps, and subqueries.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `resets`, `irate`, `count_over_time`, `last_over_time`, `absent`, `absent_over_time`, `present_over_time`.
- [Prometheus — PromQL operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation/vector matching, `or`, `and`, arithmetic, and vector filtering.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, pending/firing alerts, and synthetic `ALERTS` series.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): rule groups, recording outputs, `promtool check rules`, and evaluation intervals.
- [Prometheus — Metric types](https://prometheus.io/docs/concepts/metric_types/): Counter/Gauge/Histogram/Summary semantics.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): metric name, labels, series identity, sample value/timestamp.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `query_range`, status/response warnings, query time.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `scrape_interval`, `scrape_timeout`, service discovery, relabeling, and rule evaluation.
- [Prometheus — Configuration unit testing rules (3.7)](https://prometheus.io/docs/prometheus/3.7/configuration/unit_testing_rules/): reference documentation version when testing older branches.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histogram Counter buckets, `rate` on `_sum`/`_count`, quantile aggregation.
- [Prometheus — Remote write](https://prometheus.io/docs/practices/remote_write/): WAL queue, receiver downtime, and boundaries between collected vs. uncollected data.
- [Prometheus — Promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): checking rules/config, running rule tests, and tool behavior.
- [Prometheus — Staleness and lookback (Querying basics)](https://prometheus.io/docs/prometheus/latest/querying/basics/#staleness): stale series, instant vector lookback, target removal.

**Remember:** in Prometheus, a **Counter reset** is an observable decrease **between samples of the same series**; a **missing sample `_`** is a slot without an observation; and **`stale`** is a marker ending a series' currency. `rate`/`increase` adjust for resets and extrapolate, yet cannot reconstruct unmeasured events; `count_over_time` counts samples rather than requests; and `absent`/`absent_over_time` vs. `last_over_time` answer different questions about current vs. historical data. Verify cases with **`promtool test rules` using concrete timestamps, labels, and expected values**, then validate the live pipeline via `up`, target discovery, sample timestamps, rule state, and backend queries. Never coerce missing into zero by default, never mistake Grafana gap-bridging for lossless collection, and never treat a single passing unit test as proof that end-to-end scraping and alerting are healthy.
