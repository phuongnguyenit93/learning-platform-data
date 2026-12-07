# Writing Rule Tests with Deterministic Input Series and Evaluation Times

An operations team updates the **ExporterDown** alert to reduce noise. The YAML syntax is valid, Prometheus reloads successfully, and dashboards still show data—yet when the exporter actually goes down, the alert fails to transition to **firing** at the expected time. On another team, a recording rule using **rate** has its labels changed, causing a dependent alert to no longer find the series. None of these bugs can be caught by syntax validation alone.

The preventive measure is to test the **exact same rule logic** against **user-defined input sample series** and verify **outputs at specific evaluation timestamps**. Prometheus provides **promtool test rules** to do this without needing a running Prometheus server or inducing real incidents on live systems.

This lesson belongs to the **Testing** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module. The module covers Prometheus operations from the time-series model, scraping, discovery, relabeling, PromQL, and recording/alerting rules to TSDB, Grafana, cardinality, and performance. This lesson focuses on **testing rule behavior using deterministic test data and a simulated clock**.

**Learning Outcomes**

1. Distinguish **syntax checking**, **PromQL/rule unit testing**, **scrape integration testing**, and **live alert-channel testing**.
2. Correctly structure **rule_files**, **evaluation_interval**, **tests**, **input_series**, **values**, **alert_rule_test**, and **promql_expr_test**.
3. Read series notations **a+bxN**, **axN**, **_**, **_xN**, **stale** and map them to sample timestamps.
4. Choose **eval_time** values to test alerts before the **for** duration, when firing begins, and upon recovery.
5. Verify recording rules by **both values and labels**, rather than merely checking whether the PromQL expression parses.
6. Master **start_timestamp**, time-related functions, **external_labels**, **external_url**, and **group_eval_order**.
7. Cover counter resets, rate windows, missing samples, staleness, multiple replicas, labels, and empty results.
8. Integrate unit tests into CI with a pinned `promtool` version, verify regressions, and recognize the limits of unit tests.

## 1. Mindset for Rule Testing Based on Data and Time

### 1.1. Three Distinct Testing Layers

| Testing layer | Example | Can answer | Cannot answer |
|---|---|---|---|
| **Syntax/config validation** | `promtool check rules` | Are YAML, PromQL, and rule schemas valid? | Does the rule fire at the exact minute with the right labels? |
| **Deterministic unit test** | `promtool test rules` | Given hypothetical input at T, what do expressions/alerts return? | Do real scrape networking, TLS, SD, and Alertmanager work? |
| **Integration/end-to-end** | Dedicated exporter/Prometheus/Alertmanager tests | Do ingest, rule eval, and alert delivery work? | Does not replace fast, cheap unit tests for edge-case logic |

A solid test of **for: 3m** can feed an **up** input transitioning from 1 to 0 at minute 1 and assert results at minutes 3, 4, and 6. There is no need to shut down a production exporter to confirm.

### 1.2. Rules Tested as a Function of Time

~~~text
Rule files:
  alert: CheckoutTargetDown
  expr: up{job="checkout"} == 0
  for: 3m

Test group:
  interval: 1m
  input:
    t=0m  up=1
    t=1m  up=0
    t=2m  up=0
    t=3m  up=0
    t=4m  up=0
    t=5m  up=0
    t=6m  up=1

Expected firing alerts:
  t=1m  []
  t=3m  []
  t=4m  [checkout-a]
  t=6m  []
~~~

This is the **model**: pending begins when the expression becomes true and the rule is first evaluated at **1m**. With a 1m evaluation interval and `for=3m`, firing transitions at **4m**, provided the rule remains true there.

### 1.3. Prometheus Does Not Evaluate Continuously

~~~mermaid
flowchart LR
  Samples["Synthetic input series"] --> Engine["PromQL evaluator"]
  Clock["Evaluation clock"] --> Engine
  Rule["Rule files + for + labels"] --> Engine
  Engine --> Expected["Samples / firing alerts"]
  Expected --> Compare["Promtool assertions: PASS / FAIL"]
~~~

An alert with `for` does not measure **wall-clock time on the test runner's machine**. It measures condition continuity across a **simulated evaluation timeline**, so testing several minutes takes virtually no time.

### 1.4. Determinism Is a Contract

Given identical test data, rule files, Prometheus version, evaluation times, and options, results must be reproducible. To avoid brittle tests:

- Explicitly declare `evaluation_interval` and series `interval`.
- Use minimal input values that still fully express the case.
- Assert at **boundary timestamps** before and after `for`, and at recovery.
- Check exact **labels, annotations, values, and empty result sets**.
- Pin the `promtool` version in CI, documenting feature flags/PromQL extensions.
- Never depend on production Prometheus, current wall-clock time, or random data.

### 1.5. What Unit Tests Do Not Simulate

**input_series** is injected straight into the evaluation environment by the test author; it does not stand up Kubernetes service discovery, perform HTTP scrapes, run target/metric relabeling, or test `remote_write`. If a label **job="checkout"** disappears in the live pipeline, the unit test may still PASS because the test injected that label directly.

To protect the entire system, pair unit tests with integration tests for discovery, scraping, ingestion, and Alertmanager. Never treat a passing rule-test file as proof that real-world alerts are reaching the on-call engineer.

## 2. The `promtool` Tool: Syntax Checking vs Behavior Testing

### 2.1. Two Commands with Distinct Purposes

~~~bash
# Check syntax / structure of rule files
promtool check rules alerts.yml

# Run unit tests described in the test file
promtool test rules rules_test.yml
~~~

**check rules** only knows whether rule expressions/configs are valid. **test rules** uses data series and assertions to verify outputs.

### 2.2. Test Files Reference Rule Files

A typical team repository layout:

~~~text
monitoring/
  rules/
    alerts.yml
    recording.yml
  tests/
    checkout_test.yml
~~~

In **checkout_test.yml**:

~~~yaml
rule_files:
  - ../rules/alerts.yml
  - ../rules/recording.yml

evaluation_interval: 1m

tests:
  - name: checkout-smoke
    interval: 1m
    input_series: []
    alert_rule_test: []
    promql_expr_test: []
~~~

This is a **structural skeleton**, not yet a valuable test suite: it has no inputs or assertions. Relative paths in **rule_files** must be verified from the exact `promtool`/working-directory context in CI; never assume an arbitrary working directory.

### 2.3. Test Structure Per Official Documentation

~~~yaml
rule_files:
  - alerts.yml
  - recording.yml

evaluation_interval: 1m
fuzzy_compare: false

group_eval_order:
  - base-recordings
  - dependent-alerts

tests:
  - name: baseline
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="api-a:9100"}'
        values: '1x5'
    external_labels:
      cluster: staging
    external_url: "https://prometheus.example.test"
    alert_rule_test: []
    promql_expr_test: []
~~~

**Each field has a distinct role**; some fields here illustrate placement rather than being required in every test. Do not use assumed domains such as production endpoints.

### 2.4. Meaning of Top-Level File Fields

| Field | Purpose |
|---|---|
| **rule_files** | Actual rule files loaded for evaluation; supports globs per docs |
| **evaluation_interval** | Simulated rule evaluation cadence, default 1m |
| **fuzzy_compare** | Slightly looser float comparison at the last mantissa bits, default false |
| **group_eval_order** | Evaluation order for listed rule groups at the same timestamp |
| **tests** | Scenario groups, each containing data and assertions |

If group order dependencies are not needed, do not add `group_eval_order` just to look thorough. If a recording rule feeds an alert rule, the order must be specified or designed so it does not rely on accidental ordering.

### 2.5. Meaning of Test Group Fields

| Field | Purpose |
|---|---|
| **name** | Scenario name; can be used to filter via `--run` |
| **start_timestamp** | Time 0 anchor of the test group, default Unix epoch |
| **interval** | Spacing between `input_series` samples, default `evaluation_interval` |
| **input_series** | Synthetic data series by metric name and labels |
| **alert_rule_test** | Asserts **firing alerts** for `alertname` at `eval_time` |
| **promql_expr_test** | Asserts vector samples of a PromQL expression at `eval_time` |
| **external_labels** | Labels external to rules, used in alert templates |
| **external_url** | External URL supplied to alert templates |

### 2.6. Syntax Check Does Not Run Test Data

A rule:

~~~yaml
- alert: TargetDown
  expr: up == 0
  for: 3m
~~~

can be completely valid under **check rules**, yet provides **zero assertions** about how long a target must stay down before firing. Therefore a CI pipeline with only **promtool check rules** is insufficient.

### 2.7. One Test File Can Verify Multiple Rule Files

~~~bash
promtool test rules test-alerts.yml test-recording.yml test-edge-cases.yml
~~~

Authors can split files by rule type, scenario category, or criticality. Each test group should be self-contained with a behavior-describing name; vague names like "test1" do not help when CI reports FAIL.

## 3. Input Series: `input_series` and `values`

### 3.1. Defining a Time Series

~~~yaml
input_series:
  - series: 'up{job="checkout",instance="api-a:9100"}'
    values: '1 1 0 0 0 1'
~~~

With **interval: 1m**, these are six samples at t=0,1,2,3,4,5 minutes:

| t | value |
|---|---:|
| 0m | 1 |
| 1m | 1 |
| 2m | 0 |
| 3m | 0 |
| 4m | 0 |
| 5m | 1 |

Name/labels use **PromQL series notation**: metric name followed by labels. Do not place timestamps directly inside sample values; timestamps are derived from `interval` and `start_timestamp`.

### 3.2. `a+bxN` — Expands to N+1 Samples

~~~yaml
values: '10+5x4'
~~~

expands to:

~~~text
10 15 20 25 30
~~~

Here **N=4 is the number of increment steps after the initial sample**, totaling **5 samples**, not 4. This is a common off-by-one mistake when placing `eval_time` at the end of a series.

### 3.3. `a-bxN` — Decreasing Sequence

~~~yaml
values: '10-2x4'
~~~

equals:

~~~text
10 8 6 4 2
~~~

This notation works for a decreasing gauge or a Counter reset expressed explicitly via concatenated segments; it carries no built-in "counter reset" semantics in the parser. Resets are handled by PromQL `rate`/`increase` on the Counter series.

### 3.4. `axN` — Repeating a Value N+1 Times

~~~yaml
values: '0x5'
~~~

equals six zeros:

~~~text
0 0 0 0 0 0
~~~

For example, **up** continuously down with **for: 5m**; verify the exact minute the condition first starts matching.

### 3.5. Concatenating Segments

~~~yaml
values: '1x2 0x3 1x2'
~~~

expands to:

~~~text
1 1 1 0 0 0 0 1 1 1
~~~

At a 1m interval: three `up=1` samples at 0m..2m; four `up=0` samples at 3m..6m; three `up=1` samples at 7m..9m. Do not forget the **initial sample** of each expanded segment.

### 3.6. `_` Represents a Missing Sample

~~~yaml
values: '1 _ 1'
~~~

In the test data, there is a **gap with no sample at the middle slot**. That does not necessarily mean a PromQL instant selector at that middle timestamp returns **empty**: PromQL may pick the previous sample within the **lookback window** if no stale marker was written.

Do not equate **one missed scrape** with a staleness marker.

### 3.7. `_xN` Repeats Missing Samples

~~~yaml
values: '1 _x3 stale'
~~~

expands to:

~~~text
1 _ _ _ stale
~~~

This is a compact way to express a gap followed by the series going stale. **_x3** denotes three missing samples, not three 0 values, and does not reset a Counter by itself.

### 3.8. `stale` — Marker Terminating a Series

~~~yaml
values: '1 1 stale _ 0'
~~~

**stale** represents a sample marking the time series as no longer present. Instant queries after `stale` generally stop seeing the old sample as current; when sample 0 arrives later, the series can reappear.

With **_**, no marker is present so the previous sample can remain visible during lookback; the distinction is critical when testing **absent()** or **up==0** alerts.

### 3.9. Do Not Confuse Synthetic Input with What the Scraper Did

`promtool` rule tests do not send `GET /metrics`. If simulating:

~~~yaml
series: 'up{job="checkout",instance="api-a:9100"}'
values: '1 0 0'
~~~

you are **injecting the `up` time series directly** as input, rather than causing an HTTP 500 for Prometheus to generate `up=0`. Rules see the exact samples you supply.

### 3.10. Quick Notation Conversion Table

| values | Expansion | Timestamps count |
|---|---|---:|
| 5 | 5 | 1 |
| 5x3 | 5 5 5 5 | 4 |
| 1+2x3 | 1 3 5 7 | 4 |
| 9-3x2 | 9 6 3 | 3 |
| 1 _ 2 | 1 (missing) 2 | 3 |
| 1 _x2 stale | 1 (missing) (missing) stale | 4 |
| 1x2 0x2 | 1 1 1 0 0 0 | 6 |

Negative values, decimals, Inf/NaN, or native histograms require version-compatible syntax; avoid complex literals until needed.

### 3.11. Native Histogram Test Data Is an Advanced Case

Prometheus documentation includes notation like:

~~~yaml
input_series:
  - series: 'request_duration_seconds{job="checkout"}'
    values: '{{schema:1 sum:3 count:4 buckets:[1 3] offset:0}}'
~~~

The block inside **{{ ... }}** describes a native histogram sample; fields such as schema, sum, count, zero bucket, positive/negative buckets, offset, and reset hint must be understood properly. Native histogram input is not a classic float bucket series with an `le` label.

Do not copy arbitrary histogram examples into production tests without verifying Prometheus/`promtool` versions and sample types. Beginners should start with float series to master `eval_time`/`for`.

## 4. Time Axes: `interval`, `evaluation_interval`, `eval_time`

### 4.1. Two Separate Clocks

- **tests[].interval:** spacing between expanded samples in `input_series`.
- **evaluation_interval:** rule evaluation cadence in the test environment; defaults to **1m** if omitted.

Example:

~~~yaml
evaluation_interval: 1m
tests:
  - name: sampling-every-30-seconds
    interval: 30s
    input_series:
      - series: 'up{job="checkout"}'
        values: '1 0 0 0 0'
~~~

Samples sit at 0s, 30s, 60s, 90s, 120s. Rule groups evaluate at 0s, 60s, 120s per **evaluation_interval**; samples at 30s and 90s still affect PromQL range/instant selection.

**Do not confuse** `evaluation_interval` with `scrape_interval` in `prometheus.yml`. Tests only have simulated input sample intervals, not a live scrape scheduler.

### 4.2. `eval_time` Is an Offset Within the Test Group

~~~yaml
promql_expr_test:
  - expr: 'up{job="checkout"}'
    eval_time: 2m
    exp_samples:
      - labels: 'up{job="checkout"}'
        value: 0
~~~

**eval_time: 2m** inspects the expression at the second minute relative to `start_timestamp`; it does not mean the test runs for 2 real minutes.

### 4.3. Default Anchor Is Unix Epoch 0

When **start_timestamp** is omitted, time 0 is **1970-01-01T00:00:00Z**. PromQL **time()** at `eval_time=5m` returns **300** (Unix seconds) unless another `start_timestamp` is set.

Do not write a rule with `time()` and expect today's date from the developer's laptop. That is precisely the advantage of deterministic testing.

### 4.4. `start_timestamp` Makes Simulated Timelines Realistic

~~~yaml
tests:
  - name: business-hours
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'up{job="checkout"}'
        values: '1x5'
    promql_expr_test:
      - expr: 'vector(time() - 1767225600)'
        eval_time: 5m
        exp_samples:
          - labels: '{}'
            value: 300
~~~

The Unix timestamp of **2026-01-01T00:00:00Z** is **1767225600**; `eval_time=5m` corresponds to 00:05:00Z. This lets you test rules using `time`/`day-of-week`/business-hour semantics without depending on today's clock.

### 4.5. Table of Two Time Axes

Suppose `start_timestamp=2026-01-01T00:00:00Z`, `interval=30s`, and `evaluation_interval=1m`:

| Sample index | Offset | UTC |
|---|---|---|
| 0 | 0s | 00:00:00 |
| 1 | 30s | 00:00:30 |
| 2 | 60s | 00:01:00 |
| 3 | 90s | 00:01:30 |
| 4 | 120s | 00:02:00 |

Rules evaluate at 00:00, 00:01, 00:02 on the 1m schedule. At 00:01, a range selector sees samples up to 00:01 within its window; it cannot see the future sample at 00:01:30.

### 4.6. Range Selector Left Boundary and Required Sample Count

PromQL range selectors use a window where **the left boundary is excluded and the right boundary is included**. For example, at t=5m:

~~~promql
rate(http_requests_total[5m])
~~~

inspects **(0m, 5m]**. A sample at exactly 0m is outside the window; `rate` requires **at least two samples** inside the window. Writing fixtures with only two samples at t=0m and t=5m is a trap: at t=5m, the range may contain only the 5m sample, causing `rate` to return empty.

### 4.7. The `rate` Function Extrapolates

Even when a Counter increases linearly, `rate` over a range can **extrapolate toward window boundaries** and adjust for detected resets. Therefore, to assert an exact value:

1. Pick an interval with sufficient samples.
2. Specify `eval_time`/range explicitly.
3. Calculate or verify PromQL extrapolation for the test version.
4. Avoid assuming `expected rate = difference of two samples / range length` if samples do not span the window properly.
5. Use **fuzzy_compare** only for tiny floating-point precision differences, never to mask wrong windows.

### 4.8. Using `eval_time` to Test Before/At/After

A rule change with **for: 3m** should have at least:

~~~text
1m: condition true, alert not firing yet
3m: condition true, alert still not firing
4m: condition true, alert firing
6m: condition false, alert no longer firing
~~~

Asserting only at 10m allows a test to PASS even if firing logic triggers too early or too late by minutes. Testing at the boundaries catches timing regressions.

## 5. Complete Alert Rule Testing: From Pending to Firing

### 5.1. File 1 — `rules.yml`

The following example is a standalone rule file with two groups: alerting rule and recording rule. In a lab, place it beside `test.yml` or adjust `rule_files` paths accordingly.

~~~yaml
groups:
  - name: checkout-alerts
    interval: 1m
    rules:
      - alert: CheckoutTargetDown
        expr: up{job="checkout"} == 0
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: 'Exporter {{ $labels.instance }} cannot be scraped'

  - name: checkout-recordings
    interval: 1m
    rules:
      - record: job:http_requests_total:sum
        expr: sum by (job) (http_requests_total{job="checkout"})
~~~

For the alert above, **job** and **instance** are preserved from the input `up` series, **severity** is added by the rule, and **summary** is an annotation template. `promtool` checks expected labels and annotations, not just the alert name.

### 5.2. File 2 — `test.yml`

~~~yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: checkout-down-after-three-minutes
    interval: 1m

    input_series:
      - series: 'up{job="checkout",instance="checkout-a:9100"}'
        values: '1 0x4 1x4'
      - series: 'http_requests_total{job="checkout",instance="api-a"}'
        values: '0+120x10'
      - series: 'http_requests_total{job="checkout",instance="api-b"}'
        values: '0+60x10'

    alert_rule_test:
      - eval_time: 1m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts: []

      - eval_time: 4m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: checkout-a:9100
              severity: warning
            exp_annotations:
              summary: "Exporter checkout-a:9100 cannot be scraped"

      - eval_time: 6m
        alertname: CheckoutTargetDown
        exp_alerts: []

    promql_expr_test:
      - expr: 'sum by (job) (up{job="checkout"})'
        eval_time: 4m
        exp_samples:
          - labels: '{job="checkout"}'
            value: 0

      - expr: 'job:http_requests_total:sum'
        eval_time: 3m
        exp_samples:
          - labels: 'job:http_requests_total:sum{job="checkout"}'
            value: 540

      - expr: 'job:http_requests_total:sum'
        eval_time: 6m
        exp_samples:
          - labels: 'job:http_requests_total:sum{job="checkout"}'
            value: 1080
~~~

**Testing note:** this snippet is authored against official reference syntax; run it with your project's exact `promtool` version. These example files were **not automatically created on disk** during Markdown authoring.

### 5.3. Decoding Input Series

The `up` sequence **1 0x4 1x4** expands to:

| eval_time | up | Condition state |
|---|---:|---|
| 0m | 1 | False |
| 1m | 0 | True, pending starts |
| 2m | 0 | True, pending |
| 3m | 0 | True, pending |
| 4m | 0 | True, 3 minutes reached → firing |
| 5m | 0 | True, firing |
| 6m | 1 | False, resolves |
| 7–10m | 1 | False |

**0x4** produces five 0 samples, spanning 1m through 5m. Be careful not to misread it as four samples, which would place recovery at t5.

### 5.4. Decoding Recording Rule Input

Two series:

~~~text
api-a: 0 120 240 360 480 600 720 ...
api-b: 0  60 120 180 240 300 360 ...
~~~

At **t3m**: 360+180=**540**. At **t6m**: 720+360=**1080**. Summing by **job** drops the `instance` label, so expected output has only **job="checkout"** and the recording metric name.

If someone accidentally changes the rule to **sum by(job,instance)**, the unit test at t3m will FAIL because it returns two series with `instance` labels, even if the job sum across them still totals 540.

### 5.5. `alert_rule_test` Only Checks Firing Alerts

~~~yaml
- eval_time: 3m
  alertname: CheckoutTargetDown
  exp_alerts: []
~~~

This asserts **no firing alert** exists at 3m. It **does not prove there is no pending alert**: in the example, the condition has been true since 1m and the alert is pending.

To inspect state transitions at another layer, check Prometheus rule state/`ALERTS` time series per version, or run integration tests. In basic unit tests, what matters is asserting **no premature firing**, **firing once `for` completes**, and **no firing after recovery**.

### 5.6. At t4m, Match Full Labels and Annotations

~~~yaml
exp_alerts:
  - exp_labels:
      job: checkout
      instance: checkout-a:9100
      severity: warning
    exp_annotations:
      summary: "Exporter checkout-a:9100 cannot be scraped"
~~~

**exp_labels** includes labels from the input sample and rule labels, but **does not add `alertname`** as an `exp_label`. The alert name is selected separately via **alertname: CheckoutTargetDown**.

If the rule adds **cluster: prod**, the current test FAILS (and assertions must be updated if intentional). That is a benefit: the test catches changes to alert identity/label contracts.

### 5.7. At t6m, Recovery Must Be Verified

If you only assert firing at t4m, a broken rule like **expr: up{job="checkout"} >= 0** could keep the alert firing even after the exporter recovers. The assertion **exp_alerts: [] at t6m** guards the resolution condition.

If the rule uses **keep_firing_for**, adjust the expected timeline: the alert can intentionally stay firing after the condition turns false. Do not assume recovery at t6m always resolves immediately for every config.

### 5.8. Smaller Test Files Are Easier to Explain

A test group can hold multiple assertions, yet you should not mix 40 unrelated services and logic together. Split by behavior: outage with `for`, missing target, threshold recovery, recorded rate, label formatting, edge cases. Isolation keeps one failure from being obscured by unrelated scenarios.

### 5.9. Running in the Lab

~~~bash
promtool check rules rules.yml
promtool test rules test.yml
~~~

Run inside the directory containing both files, and `promtool` processes them by the example filenames. Never claim **actual PASS** without running the commands against real files and a specific tool version.

## 6. Testing Recording Rules: Values, Labels, and Rate Windows

### 6.1. Why Do Recording Rules Need Dedicated Tests?

A recording rule can **parse cleanly** yet compute wrong numbers due to:

- Summing before `rate`, masking Counter resets across replicas.
- Missing/keeping wrong labels in **sum by**.
- Selectors omitting environment or tenant.
- Range windows too short, leaving only one sample.
- Query returning an **empty vector** without triggering a parser error.
- Post-conversion values in seconds instead of milliseconds.
- Rule A consuming Rule B's output without B evaluating first.

Unit tests must protect both **mathematical meaning** and the output label contract.

### 6.2. A Recording Rule Aggregating a Counter

~~~yaml
groups:
  - name: checkout-recordings
    interval: 1m
    rules:
      - record: job:http_requests_total:sum
        expr: |
          sum by (job) (
            http_requests_total{job="checkout"}
          )
~~~

With two series at 3m equal to 360 and 180, expected recording output is:

~~~text
job:http_requests_total:sum{job="checkout"} 540
~~~

Do not assert only 540; **labels** are part of the output contract. If the rule unexpectedly outputs two per-instance series, a dashboard total might still sum to 540 while downstream alert selectors break.

### 6.3. PromQL Test Against a Recording Metric

~~~yaml
promql_expr_test:
  - expr: 'job:http_requests_total:sum'
    eval_time: 3m
    exp_samples:
      - labels: 'job:http_requests_total:sum{job="checkout"}'
        value: 540
~~~

This tests the **product of the recording rule**, not merely re-evaluating the source expression. If the rule is renamed, dropped from `rule_files`, or loses/changes labels, the test FAILS.

### 6.4. Steady Counters at 120 Requests/Min and 60 Requests/Min

Fixture:

~~~yaml
input_series:
  - series: 'http_requests_total{job="checkout",instance="a"}'
    values: '0+120x8'
  - series: 'http_requests_total{job="checkout",instance="b"}'
    values: '0+60x8'
~~~

Each minute:

- A increases 120/minute = 2 requests/s.
- B increases 60/minute = 1 request/s.
- Steady total = 3 requests/s.

Rule:

~~~yaml
- record: job:http_requests:rate5m
  expr: |
    sum by (job) (
      rate(http_requests_total{job="checkout"}[5m])
    )
~~~

### 6.5. Choosing `eval_time` Carefully When Testing Rate

With `interval=1m` and `t=5m`, range **(0m,5m]** contains samples t1m..t5m; sufficient to extrapolate cleanly to the full window when Counters grow steadily as shown. Expected result:

~~~yaml
promql_expr_test:
  - expr: 'job:http_requests:rate5m'
    eval_time: 5m
    exp_samples:
      - labels: 'job:http_requests:rate5m{job="checkout"}'
        value: 3
~~~

If only t0 and t5 samples existed, `rate` at t5 could return empty because the left boundary 0m is excluded. Do not "fix" expected to 0 when the raw query is empty.

### 6.6. Why `rate` Before `sum`?

Suppose replica A resets its Counter from 1000 down to 30 while replica B increases 500→550. Summing Counters before `rate` can cause the sum to drop, producing a false population reset or masking individual replica resets. Applying **rate per series before sum** lets PromQL adjust resets per series accurately.

~~~promql
sum by (job) (
  rate(http_requests_total[5m])
)
~~~

differs semantically from:

~~~promql
rate(
  job:http_requests_total:sum[5m]
)
~~~

The second form fails when replicas in the group reset independently. Unit tests should include **one non-resetting case** and **one single-replica reset case** to validate the recording rule design.

### 6.7. Counter Reset in Test Input

~~~yaml
input_series:
  - series: 'http_requests_total{instance="a"}'
    values: '100 110 120 5 15 25'
~~~

This is a Counter reset at the fourth sample (120→5). With a range covering enough samples, **rate** detects the drop and compensates for the reset. Still, the exact return value depends on **window and extrapolation**; do not blindly compute raw `25−100` divided by time.

If asserting an exact rate, compute per the algorithm or run `promtool` with fixed windows/timestamps; an inaccurate hand-guess can trick learners into fixing a correct rule to match a wrong expectation.

### 6.8. Series with Insufficient Samples

~~~yaml
input_series:
  - series: 'requests_total{job="new"}'
    values: '_ _ 10 _ _'
~~~

Within the window there is only one real Counter sample, so **rate(requests_total[2m])** may emit no series. A recording rule returning empty output does not mean the Counter increased by 0. Distinguish **no rate data** from **0 req/s** so dashboards/alerts do not misinterpret it.

### 6.9. Testing Metric Units

A duration metric may be in seconds, yet relabeled as milliseconds on a dashboard. If a rule writes:

~~~promql
1000 * rate(http_request_duration_seconds_sum[5m])
~~~

the result is milliseconds per second, not average latency. For mean duration, divide sum rate by count rate. Unit tests can check both formula and unit using easy-to-calculate inputs and an explicitly explained assertion.

### 6.10. Regression Test for Label Changes

Changing a rule from:

~~~promql
sum by (job) (http_requests_total)
~~~

to:

~~~promql
sum by (job, instance) (http_requests_total)
~~~

alters the output from one per-job series to multiple per-instance series. Downstream queries/alerts relying on the old contract may stop receiving expected data. Keep **expected labels** in tests so reviews have an objective basis rather than only checking numbers.

## 7. Dependencies Between Rule Groups and `group_eval_order`

### 7.1. An Alert Reading a Recording Rule Output

~~~mermaid
flowchart LR
  Input["http_requests_total per replica"] --> Rec["base-rate group<br>job:http_requests:rate5m"]
  Rec --> Alert["high-traffic group<br>CheckoutHighTraffic"]
  Alert --> Firing["Firing alert"]
~~~

An alerting rule can read a recording metric generated **at the same evaluation timestamp**. If rule groups run in an unguaranteed order, one group may see stale output or missing output on the initial evaluation.

### 7.2. `rules.yml` with Two Dependent Groups

~~~yaml
groups:
  - name: base-rate
    interval: 1m
    rules:
      - record: job:http_requests:rate5m
        expr: |
          sum by (job) (
            rate(http_requests_total{job="checkout"}[5m])
          )

  - name: high-traffic
    interval: 1m
    rules:
      - alert: CheckoutHighTraffic
        expr: job:http_requests:rate5m{job="checkout"} > 2.9
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Checkout request rate above threshold"
~~~

To keep the model simple, Counter series grow steadily at 120/min and 60/min. Steady-state recording rate is around 3/s; condition `>2.9` holds once enough window samples exist.

### 7.3. `test.yml` Specifying Evaluation Order

~~~yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

group_eval_order:
  - base-rate
  - high-traffic

tests:
  - name: recording-fed-alert
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="checkout",instance="a"}'
        values: '0+120x8'
      - series: 'http_requests_total{job="checkout",instance="b"}'
        values: '0+60x8'

    promql_expr_test:
      - expr: 'job:http_requests:rate5m{job="checkout"}'
        eval_time: 5m
        exp_samples:
          - labels: 'job:http_requests:rate5m{job="checkout"}'
            value: 3

    alert_rule_test:
      - eval_time: 5m
        alertname: CheckoutHighTraffic
        exp_alerts:
          - exp_labels:
              job: checkout
              severity: warning
            exp_annotations:
              summary: "Checkout request rate above threshold"
~~~

In a streamlined test, learners should also add an assertion at **t4m** (before firing). Inputs from steady counters ramp via extrapolation; verify the exact minute the condition crosses the threshold when picking `for`/threshold. The example above checks a steady point already firing after the threshold has been true long enough.

### 7.4. `group_eval_order` Only Guarantees Listed Groups

Per Prometheus documentation, evaluation order is **only guaranteed for group names listed in `group_eval_order`** at the same evaluation time. Do not write a test that passes accidentally based on YAML file position for unlisted groups and treat that as a contract.

### 7.5. Internal Order and Interval Skew

Even with explicit `group_eval_order`, a group with interval 1m and a dependent group with interval 5m can read stale recording values at certain ticks. Define **evaluation_interval**, **group interval**, and downstream freshness SLAs; tests should span multiple `eval_time` values across interval boundaries rather than one snapshot where data happened to be ready.

### 7.6. Circular Dependencies Are a Design Smell

~~~text
Group A recording expr reads metric from B
Group B recording expr reads metric from A
~~~

This is no longer a clear directed dependency; results can depend on the previous evaluation or group scheduling. Better to separate **raw metrics → base recording → derived recording → alerts** and avoid cycles across rules.

### 7.7. Same Alert Name Across Multiple Rules

Prometheus allows multiple rules to share an `alertname`. In **alert_rule_test**, a test case for an `alertname` must list the **union of all firing alerts** with that name, not just the output of one rule the author had in mind. If a test FAILS due to an extra alert from a second rule, that signals either an unintended naming collision or incomplete expectations.

## 8. Labels, Annotations, and Templates in Alert Assertions

### 8.1. Labels Are Part of Behavior

An alert is not merely a boolean expression. It carries labels inherited from input time series, labels added by the rule, and annotations expanded via templates. These govern Alertmanager routing, deduplication, and responder messages.

~~~yaml
- alert: ExporterDown
  expr: up{job="checkout"} == 0
  for: 3m
  labels:
    severity: critical
    owner: platform
  annotations:
    summary: "Exporter {{ $labels.instance }} is down"
~~~

If a team changes `severity=critical` to `warning`, tests should actively flag that routing policy change.

### 8.2. Assert Exact Labels Without Forgetting Input Labels

~~~yaml
- eval_time: 4m
  alertname: ExporterDown
  exp_alerts:
    - exp_labels:
        job: checkout
        instance: checkout-a:9100
        severity: critical
        owner: platform
      exp_annotations:
        summary: "Exporter checkout-a:9100 is down"
~~~

Do not write only `severity` expecting the test to ignore `job/instance`; a unit test assertion on a firing alert checks the **exact expected labels/annotations**, not a substring search.

### 8.3. `external_labels` and `external_url` Serve Templates

~~~yaml
tests:
  - name: label-context
    interval: 1m
    external_labels:
      cluster: staging
    external_url: "https://prometheus.example.test"
    input_series:
      - series: 'up{job="checkout",instance="checkout-a:9100"}'
        values: '0x6'
~~~

If the rule annotation says:

~~~yaml
annotations:
  summary: 'Exporter {{ $labels.instance }} in {{ $externalLabels.cluster }} down'
  link: '{{ $externalURL }}/graph'
~~~

then the test must assert **staging** and the corresponding URL. **external_labels** are not automatically added as labels onto input metrics in every expression; here they supply context for **alert templates**.

### 8.4. Example Asserting Expanded Templates

~~~yaml
alert_rule_test:
  - eval_time: 4m
    alertname: ExporterDown
    exp_alerts:
      - exp_labels:
          job: checkout
          instance: checkout-a:9100
          severity: critical
          owner: platform
        exp_annotations:
          summary: "Exporter checkout-a:9100 in staging down"
          link: "https://prometheus.example.test/graph"
~~~

This example assumes `for:3m`, input `up=0` from t0m, and the alert firing by t4m. If the rule runs with a different `external_url`, the test intentionally FAILS, useful when template link contracts must remain stable.

### 8.5. Avoid Confusing External Labels with Routing Labels

Prometheus configured with `external_labels` may attach them when communicating externally with Alertmanager/remote write, yet **unit test `exp_labels`** reflects alert rule output under test semantics, not the final label set after all Alertmanager relabel/routing steps. Do not add `cluster` to `exp_labels` merely because `external_labels` is set, unless the rule itself attaches `cluster` to the firing alert's labels.

### 8.6. Template Changes Without Expression Changes Still Need Tests

~~~text
Before summary: Exporter checkout-a:9100 is down
After summary:  Checkout checkout-a:9100 unavailable
~~~

If content affects operations (e.g., runbook URL, cluster name, owner), unit tests should catch changes. Checking only `expr` results misses bugs that leave on-call responders with missing info or the wrong cluster.

### 8.7. Multiple Targets Firing Simultaneously

If input includes two `up==0` series for instances A and B, one alert rule can produce **two alert instances**. **exp_alerts** must list both, each with its own `exp_labels` and `exp_annotations`. A test asserting only A and omitting B no longer matches the expected output.

### 8.8. Do Not Test Alertmanager Routing with `promtool` Rule Tests

Alert rule unit tests prove the **alert object** is constructed properly; they do not connect to Alertmanager or check receiver matching, grouping, inhibition, silences, or delivery to Slack/email/on-call. Those layers require separate authorized tests and must never be marked PASS solely from `alert_rule_test`.

## 9. Missing Samples, Staleness, Absence, and Empty Results

### 9.1. Four Distinct States

| Input or result | Meaning | Rule impact |
|---|---|---|
| Value **0** | A sample with number 0 exists | `up==0` is true; `rate` can use it in Counters |
| Symbol **_** | No sample inserted at that timestamp | Instant selector may still see old sample within lookback |
| Symbol **stale** | Series marked no longer present | Instant selector after marker generally stops seeing old sample |
| **Empty vector** | PromQL returns zero elements | Not the same as a vector containing sample value 0 |

Missing samples do not automatically turn an alert expression into 0. A rule **up == 0** is true only for an **`up` sample with value 0**, whereas **absent(up)** can be true when no series exists.

### 9.2. Test Distinguishing Missing from Stale

~~~yaml
rule_files:
  - rules.yml

evaluation_interval: 1m

tests:
  - name: missing-does-not-equal-stale
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="a"}'
        values: '1 _x2 stale _x3'

    promql_expr_test:
      - expr: 'up{job="checkout",instance="a"}'
        eval_time: 2m
        exp_samples:
          - labels: 'up{job="checkout",instance="a"}'
            value: 1

      - expr: 'absent(up{job="checkout",instance="a"})'
        eval_time: 3m
        exp_samples:
          - labels: '{job="checkout",instance="a"}'
            value: 1
~~~

At **t2m**, the latest sample from 0m is still within default lookback when no stale marker is present, so the instant selector returns 1. At **t3m**, the stale marker is present; `absent()` returns 1 for the labelset formed by the equality matchers.

**Note:** this illustrates default PromQL lookback used by the unit-test engine. If lookback version/flags differ, verify actual behavior and update the test.

### 9.3. Alerting on Absent Targets Requires Its Own Expression

~~~yaml
- alert: CheckoutNoTargets
  expr: absent(up{job="checkout"})
  for: 2m
  labels:
    severity: critical
  annotations:
    summary: "No checkout up series found"
~~~

Create input:

~~~yaml
input_series:
  - series: 'up{job="checkout",instance="a"}'
    values: '1 1 stale _x5'
~~~

If no other `up` series exists in the job, **absent** first becomes true at t2m; with 1m evaluations, the alert fires at **t4m**. If `stale` were replaced with a single missing sample and the prior sample remained within lookback, the expression might not match yet.

### 9.4. Job-Wide Absence Differs from Single-Target Absence

~~~promql
absent(up{job="checkout"})
~~~

returns a result when **all** `up` series for checkout are absent. If instance B stays alive, losing instance A will **not** trigger the job-wide alert.

For dynamic targets in Kubernetes, expected inventory must come from Deployment/StatefulSet/ServiceMonitor/target allocation or a stable management source; unit tests directly on `up` cannot verify that source unless you supply synthetic inventory series.

### 9.5. Testing Expected Target Count

A simple rule using a static expected target count:

~~~yaml
- alert: CheckoutTargetCountLow
  expr: (count(up{job="checkout"}) or vector(0)) < 2
  for: 2m
~~~

Input two series, then one goes stale:

~~~yaml
input_series:
  - series: 'up{job="checkout",instance="a"}'
    values: '1x7'
  - series: 'up{job="checkout",instance="b"}'
    values: '1 1 stale _x5'
~~~

From t2m onward only A remains, `count=1 < 2`; the alert fires at t4m. This pattern suits **lab/static inventory**; do not hardcode `expected=2` for an autoscaling workload.

### 9.6. `exp_samples: []` Is a Real Assertion

~~~yaml
promql_expr_test:
  - expr: 'http_requests_total{job="unknown"}'
    eval_time: 3m
    exp_samples: []
~~~

This checks that the query returns **zero samples**. It differs from:

~~~yaml
promql_expr_test:
  - expr: 'vector(0)'
    eval_time: 3m
    exp_samples:
      - labels: '{}'
        value: 0
~~~

In alerting, an **empty vector** means no active alert instances, whereas `vector(0)` can trigger comparisons under various operators/`bool` modifiers. Never replace empty with zero when reading results.

### 9.7. When a Test PASSes Yet the Business Metric Is Missing

A unit test with:

~~~yaml
input_series:
  - series: 'http_requests_total{job="checkout"}'
    values: '0+10x5'
~~~

only proves the rule handles that metric **if the metric is provided**. It does not prove the real exporter emits the metric, target relabeling preserves the `job` label, or the remote backend receives data. Write integration tests for required metric presence and scrape metrics when contracts matter.

### 9.8. Stale Marker Differs from Counter Reset

~~~yaml
values: '100 200 stale _ 5 15'
~~~

This is a series marked stale and then reappearing, unlike a Counter dropping 200→5 in a continuous stream. PromQL `rate/resets` and alerting behavior can differ significantly. Maintain separate tests for **reset on the same series** and **series disappearing/reappearing**.

### 9.9. Testing When a Metric Label Is Renamed

If input has **job="checkout-v2"** while the rule still filters **job="checkout"**, PromQL returns empty. Unit tests should simulate intentional renames to confirm the rule needs updating; conversely, never edit expected outputs just to make everything PASS without reviewing dashboard/alert impacts.

## 10. Negative Tests and Key Scenario Matrix

### 10.1. Happy Path Is Not Enough

If an alert is only tested when the expression stays steadily true for a long time, these bugs slip through:

- Firing **earlier than `for`**.
- Failing to resolve after recovery.
- Firing on **NaN/missing/stale** data when it should not fire.
- Duplicates when two rules share an `alertname`.
- Wrong `service/namespace/instance` labels.
- Alert missed when a recording rule lags by one evaluation tick.
- `rate` masking a Counter reset when summing across replicas.
- Alertmanager routing impact from changing the `severity` label.

Each failure mode needs a minimal fixture with explicit expectations.

### 10.2. Test Matrix for an `up==0` Alert

| Case | Input `up` | Checkpoints to test | Expected |
|---|---|---|---|
| Healthy | Continuous 1 | After several minutes | Not firing |
| First fail | 1→0 | At first 0 tick | Not firing if `for>0` |
| Before boundary | Continuous 1→0 | Just before `for` completes | Not firing |
| At boundary | Continuous 0 | Full `for` elapsed at evaluation | Firing |
| Recovered | 0→1 | Tick rule sees 1 | Stops firing, unless `keep_firing_for` |
| Flapping | 0→1→0 | After returning to 0 | Pending duration resets |
| Missing sample | 1→_→1 | Across gap | Not automatically treated as 0 |
| Stale | 1→stale | After stale | `up==0` does not fire |
| No series | No `up` data | Any time | `up==0` empty; `absent` can be true |
| Multiple instances | A=0, B=1 | Full `for` for A | Alert only for A |
| Label rename | `job` changes | Old filter evaluated | Empty; review contract |

### 10.3. Testing Two Instances in Different States

~~~yaml
tests:
  - name: only-one-instance-fails
    interval: 1m
    input_series:
      - series: 'up{job="checkout",instance="a"}'
        values: '0x6'
      - series: 'up{job="checkout",instance="b"}'
        values: '1x6'
    alert_rule_test:
      - eval_time: 3m
        alertname: CheckoutTargetDown
        exp_alerts:
          - exp_labels:
              job: checkout
              instance: a
              severity: warning
            exp_annotations:
              summary: "Exporter a cannot be scraped"
~~~

Assuming **rules.yml** from Section 5 with `for=3m` and group interval 1m: at t3m, A has 3 full minutes true since t0m while B does not fire. When B also goes down, `exp_alerts` must add alert B; do not blindly assert only an alert count of 1.

### 10.4. Testing Flapping and `for` Reset

~~~yaml
input_series:
  - series: 'up{job="checkout",instance="a"}'
    values: '1 0 0 1 0 0 0 0 1'
~~~

With `for=3m` and 1m evaluation:

- t1m first down → pending.
- t3m `up=1` → first outage was **shorter than `for`**, pending resets.
- t4m down again → new pending starts.
- t7m still down → reaches 3m, fires.
- t8m `up=1` → resolves (if no `keep_firing_for`).

If a test skips t3m, a bug failing to reset pending on recovery could go unnoticed.

### 10.5. Testing `>` vs `>=` at the Boundary

~~~promql
error_ratio > 0.05
~~~

differs from:

~~~promql
error_ratio >= 0.05
~~~

With fixture `error_ratio=0.05` exact, **>** is false while **>=** is true. Assert **below**, **at**, and **above** threshold for critical alerts. This is an easy regression when editing expressions during review.

### 10.6. Empty Vectors Must Have Dedicated Tests

Rule:

~~~promql
sum(rate(http_requests_total{job="checkout"}[5m])) > 100
~~~

with no Counter samples can return an **empty result**, distinct from a Counter with request rate 0. If you want a "no traffic" alert, decide whether a service with zero traffic and a healthy exporter counts as zero or requires dedicated metric-presence alerting.

### 10.7. Do Not Unintentionally Test with Unrealistic Data

For instance, a classic Histogram with `_bucket{le="0.5"}=50` and `_bucket{le="+Inf"}=20` is an inconsistent dataset; `histogram_quantile` may fix monotonicity or emit warnings, making the test hard to interpret. If testing malformed input, label it a **negative test** and state the expected error/behavior rather than using it as a happy path.

### 10.8. Labels Affect Vector Matching

Two series:

~~~text
request_errors_total{job="checkout",namespace="prod"}
request_total{job="checkout"}
~~~

do not match automatically in standard PromQL division. When testing an error-rate alert, ensure **both numerator and denominator labels/samples** are compatible or specify vector matching with **on(...)**/**ignoring(...)**. Never craft inputs with mismatched labels and quietly change expected to empty without explanation.

### 10.9. Testing Recording Rules Under HA Duplicates

If two Prometheus replicas scrape the same exporter yet a remote query backend does not deduplicate, aggregated request rates can be double-counted. Rule unit tests can simulate two series with distinct `replica` labels to inspect aggregation; however, unit tests do not replace backend HA dedup verification or `remote_write` integration tests.

### 10.10. Fuzzy Compare Is Not an Arbitrary Tolerance Threshold

~~~yaml
fuzzy_compare: true
~~~

Prometheus docs state it ignores tiny differences in the **last mantissa bits**. It **never** excuses a 1% error, wrong labels, missing series, wrong alert state, or clear PromQL extrapolation mistakes. Keep it `false` by default and enable only with a proven floating-point reason.

## 11. CI/CD for Unit Testing Rule Files

### 11.1. Running Locally in Order

In a checkout repo containing real rules and tests:

~~~bash
promtool --version
promtool check rules rules/alerts.yml rules/recording.yml
promtool test rules tests/checkout_test.yml
~~~

The first prints the version; the second checks syntax; the third runs assertions. **Do not** reverse the order or report unit test PASS based only on lint passing.

### 11.2. Executing in CI Shell

A CI job with an approved Prometheus/`promtool` version installed can run:

~~~bash
set -euo pipefail

promtool --version
promtool check rules ./rules/alerts.yml ./rules/recording.yml
promtool test rules ./tests/checkout_test.yml
promtool test rules ./tests/recording_test.yml
~~~

This is an example shell script, not creating extra files in this lesson. For Windows runners or other shells, adjust shell syntax accordingly. CI must fail whenever `promtool` exits non-zero and block rule deployment.

### 11.3. Exporting JUnit XML

`promtool` currently provides the **--junit** flag on the parent `test` command to save results as JUnit XML:

~~~bash
promtool test --junit=promtool-results.xml rules tests/checkout_test.yml
~~~

The XML file is a **CI run artifact** produced when actually executed, not created merely because an example appears in docs. Flag placement can vary by version; always check **promtool test --help** on the pinned binary.

### 11.4. Running a Subset of Test Groups

~~~bash
promtool test rules --run='checkout-.*' tests/checkout_test.yml
~~~

Per current `promtool` docs, **--run** filters test groups whose **name** matches the regex. Use this when debugging locally; main CI must run the **entire** test suite so no regressions are missed.

### 11.5. Debug and Diff Modes

~~~bash
promtool test rules --debug tests/checkout_test.yml
~~~

~~~bash
promtool test rules --diff tests/checkout_test.yml
~~~

**--diff** is noted as **experimental** in Prometheus docs and subject to change. These flags help explain expected vs actual; they do not fix test data automatically.

### 11.6. Do Not Abuse `--ignore-unknown-fields`

~~~bash
promtool test rules --ignore-unknown-fields tests/checkout_test.yml
~~~

This flag allows ignoring unknown YAML fields, typically for out-of-schema metadata. In production CI, it can mask **typos** in fixture keys or auto-generated configs. Use it only when an extension contract is explicitly documented alongside strict schema validation.

### 11.7. Pinning the Prometheus/`promtool` Version

- Use a version-pinned binary or container image referenced by traceable tag/digest.
- Never rely solely on **latest** in CI.
- Run tests with the version matching your Prometheus deployment when rules use native histograms, subqueries, or experimental functions.
- Log **promtool --version** in CI logs.
- When upgrading Prometheus, run the test suite on **both old and new versions** if your organization needs compatibility verification prior to rollout.

A PASS on Version A does not unconditionally guarantee Version B if parser/function/feature-gate semantics change.

### 11.8. Test Results Gate Reload/Deploy

~~~mermaid
flowchart TD
  PR["Pull request modifying rules"] --> Syntax["promtool check rules"]
  Syntax -->|PASS| Unit["promtool test rules"]
  Unit -->|PASS| Review["Review labels/alert policy"]
  Review -->|Approved| Deploy["Stage/deploy + reload"]
  Deploy --> Integrate["Scrape/Alerts/API end-to-end checks"]
  Syntax -->|FAIL| Stop["Block merge"]
  Unit -->|FAIL| Stop
~~~

Never deploy solely because YAML parses: unit tests catch semantic bugs; staging/integration tests catch discovery/ingestion/routing errors invisible to unit tests.

### 11.9. Maintaining Fixtures Alongside Rule Semantics

When a production rule legitimately changes thresholds/labels:

1. Document the change requirement and impact on on-call policy.
2. Add/update tests demonstrating the new behavior.
3. Verify why the old expectation FAILS.
4. Only update expected values after reviewers understand the new behavior.
5. Never delete an entire test group just to make a PR green.
6. Run full CI and stage verification.

A test suite has no value if it is continually edited to match current output without an independent expectation standard.

### 11.10. Combining Rule Tests and End-to-End Tests

| Checkpoint | Tool | Prevents |
|---|---|---|
| YAML syntax / PromQL parse | `promtool check rules` | Rules failing to load |
| Recording output | `promtool test rules` | Wrong values/labels |
| Alert `for`/labels/annotations | `promtool test rules` | Wrong firing timing / routing metadata |
| Scrape/relabel metrics | Prometheus stage + Targets API | Missing real inputs |
| Rule evaluation metrics | Prometheus self-metrics | Evaluation failures / slow rules |
| Alertmanager routing | Staging canary/integration | Wrong receiver/inhibition/silence |
| Notification delivery | Authorized end-to-end alert test | Dropped notifications despite firing rules |

A reliable testing program covers all layers, without running unapproved canary tests that page on-call responders outside scheduled windows.

## 12. Lab: Designing Test Cases and Checking Against a Timeline

### 12.1. Lab Conditions

All data in this section **is simulated**. You can work through calculations by hand without running software. If an authorized learning environment is available, learners create their own **rules.yml** and **test.yml** following Section 5, then run a version-pinned `promtool`. In authoring this lesson, **no lab files were created or tests executed on any live repository**.

### 12.2. Hypothetical Inventory

~~~text
Rule group: checkout-alerts
Evaluation interval: 1m
Alert: CheckoutTargetDown
Expr: up{job="checkout"} == 0
for: 3m
severity: warning

Expected target identity:
  job=checkout
  instance=checkout-a:9100

Timeline:
  at 0m: up=1
  at 1m: up=0
  at 2m: up=0
  at 3m: up=0
  at 4m: up=0
  at 5m: up=0
  at 6m: up=1
~~~

Reminder: **alert_rule_test only asserts the firing set**, not pending states directly.

### 12.3. Exercise 1 — N+1 Expansion Values

**Prompt:** What is `values='5+3x4'`?

**Answer:** **5 8 11 14 17** (five samples). `x4` means four increment steps after the initial sample, not four samples total.

### 12.4. Exercise 2 — Constant Sequence

**Prompt:** How many zero samples does `values='0x4'` expand to?

**Answer:** Five samples **0 0 0 0 0**. At a 1m interval starting at t0, they sit at t0..t4.

### 12.5. Exercise 3 — Decoding an Outage Sequence

**Prompt:** What `up` values does `values='1 0x4 1x4'` generate?

**Answer:** One 1 sample at t0; five 0 samples at t1..t5; five 1 samples at t6..t10.

### 12.6. Exercise 4 — When Does Pending Start?

**Prompt:** Rule `up==0`, `for=3m`, evaluated every 1m; `up` first becomes 0 at t1m. When does pending start?

**Answer:** At **t1m**, the first evaluation where the rule sees the expression true. At t1m it is not firing yet.

### 12.7. Exercise 5 — Before the Boundary

**Prompt:** At `eval_time=3m`, does the rule fire on Exercise 4's data?

**Answer:** **No**; it has only been continuously true for two minutes since t1m. The test needs:

~~~yaml
- eval_time: 3m
  alertname: CheckoutTargetDown
  exp_alerts: []
~~~

### 12.8. Exercise 6 — Exact Boundary

**Prompt:** Does it fire at `eval_time=4m`?

**Answer:** **Yes**, because the condition stayed continuously true from t1m to t4m, completing three minutes across evaluation ticks.

~~~yaml
- eval_time: 4m
  alertname: CheckoutTargetDown
  exp_alerts:
    - exp_labels:
        job: checkout
        instance: checkout-a:9100
        severity: warning
      exp_annotations:
        summary: "Exporter checkout-a:9100 cannot be scraped"
~~~

This output assumes the rule annotation matches Section 5.

### 12.9. Exercise 7 — Recovery

**Prompt:** When `up=1` at t6m, what does the alert test expect if there is no `keep_firing_for`?

**Answer:** **exp_alerts: []**. An alert whose expression is no longer true does not remain firing in default unit tests.

### 12.10. Exercise 8 — Flapping

**Prompt:** `values='1 0 0 1 0 0 0 0 1'`, `for=3m`; at which minute does it fire?

**Answer:** The first outage at t1m is cut off by `up=1` at t3m, so it never fires. The second outage starts at t4m; by **t7m** three minutes have elapsed and it fires. At t8m it becomes healthy again and resolves.

### 12.11. Exercise 9 — Missing Sample Is Not Down

**Prompt:** With `values='1 _ 1'` and rule `up==0`, does an alert fire just because of `_`?

**Answer:** No. `_` does not insert a 0 sample. An instant query may still pick the preceding 1 sample via lookback, depending on the window.

### 12.12. Exercise 10 — The `stale` Marker

**Prompt:** With `values='1 1 stale _ _'`, how do `up==0` and `absent(up)` differ at t3m?

**Answer:** `up==0` may be empty because the series is stale; `absent(up)` may return an element 1. Never write a down alert relying solely on `up==0` and assume it catches every missing target.

### 12.13. Exercise 11 — Empty vs Zero

**Prompt:** For a query matching no series, should `exp_samples` list a sample with `value=0` or `[]`?

**Answer:** **[]** when expecting an **empty vector**. Only write `value=0` when the expression actually returns a sample whose value is 0.

### 12.14. Exercise 12 — Recording Value at t3m

**Prompt:** Two Counters have instant totals at t3m of 360 and 180; what does rule `sum by(job)` output?

**Answer:** **540**, output label **job="checkout"**, no `instance`. Check `exp_samples` in full.

### 12.15. Exercise 13 — Recording Value at t6m

**Prompt:** One Counter increases 120/min and another increases 60/min, both starting at 0 at t0. What is the Counter sum at t6m?

**Answer:** 720+360=**1080**. If the recording expression turns into `sum by(job,instance)`, expectations must FAIL because output labels changed.

### 12.16. Exercise 14 — Rate per Second

**Prompt:** From the two Counters in Exercise 13, what are the steady-state rates?

**Answer:** A=2/s, B=1/s, total=**3/s** when window/boundaries have enough samples. Watch out for window **(0m,5m]** at `eval_time=5m`; samples t1..t5 are needed.

### 12.17. Exercise 15 — Counter Reset

**Prompt:** In `values='100 150 200 10 40 70'`, where does the Counter reset?

**Answer:** Drops 200→10 between the third and fourth samples. `rate/increase` adjust for resets; do not take `70−100` divided by time. Include a `rate`-before-`sum` test so resets across replicas are not mixed.

### 12.18. Exercise 16 — Range Vector Left Boundary

**Prompt:** With samples only at t0 and t5, does `rate(metric[5m])` at `eval_time=5m` have two samples?

**Answer:** Not reliably; range `(0m,5m]` excludes t0 leaving only t5, so `rate` may return empty. Add intermediate samples or choose explicit window/`eval_time`.

### 12.19. Exercise 17 — `group_eval_order`

**Prompt:** An alert in group `high-traffic` reads a recording metric from group `base-rate` at the same T. What order should be set?

**Answer:**

~~~yaml
group_eval_order:
  - base-rate
  - high-traffic
~~~

If the producer group is not evaluated first, the alert can see stale output or missing data on the first tick.

### 12.20. Exercise 18 — External Labels in Templates

**Prompt:** Test group sets `external_labels.cluster=staging`, and the annotation templates `cluster`. What should the expected annotation be?

**Answer:** The string expanded with **staging**. If the rule also interpolates instance and URL, `exp_annotations` must contain the exact rendered string. Do not add `cluster` to `exp_labels` unless the rule attaches it to alert labels.

### 12.21. Exercise 19 — Multiple Alerts Sharing a Name

**Prompt:** Two different rules share `alertname: ExporterDown` and both fire at T. Can a test case list just one alert?

**Answer:** No. **exp_alerts** for that `alertname` must contain the **complete union of firing alerts** with that name at time T.

### 12.22. Exercise 20 — Threshold Boundary Comparison

**Prompt:** Rule `error_ratio>0.05` at T with input `error_ratio=0.05`. Does it start firing/matching?

**Answer:** No; **>** is strictly greater, excluding equality. With **>=** it matches and becomes pending/firing depending on `for`.

### 12.23. Exercise 21 — Default `time()`

**Prompt:** Without `start_timestamp`, what does `time()` return at `eval_time=5m`?

**Answer:** **300** seconds since Unix epoch, not current wall-clock time. Use RFC3339 `start_timestamp` to test calendar semantics.

### 12.24. Exercise 22 — Absolute Time

**Prompt:** `start_timestamp=2026-01-01T00:00:00Z`, `eval_time=5m` corresponds to what timestamp?

**Answer:** `2026-01-01T00:05:00Z`, Unix seconds **1767225900**.

### 12.25. Exercise 23 — Input Interval Differing from Evaluation Interval

**Prompt:** Input `interval=30s`, rule `evaluation_interval=1m`. Does a sample at t90s affect evaluation at t60s?

**Answer:** No, that is a future sample. The sample at t90s can affect the next evaluation at t120s.

### 12.26. Exercise 24 — `fuzzy_compare`

**Prompt:** Expected 100 yet actual 99; should you enable `fuzzy_compare` to PASS?

**Answer:** No. That option only ignores tiny float differences in the last bits of the mantissa; an off-by-1 discrepancy is a logic/data bug that needs fixing.

### 12.27. Exercise 25 — Syntax-Pass vs Behavior-Pass

**Prompt:** `promtool check rules` exits 0; does that mean the alert will fire after exactly 3 minutes?

**Answer:** No. You must run **promtool test rules** with `input_series`/`alert_rule_test` or an integration test.

### 12.28. Exercise 26 — Negative Test in CI

**Prompt:** After editing a rule, a test checking `severity` FAILS. Should you delete `exp_labels.severity` to make the build green?

**Answer:** Not automatically. Confirm whether the new severity is approved under on-call policy; only then update assertions accordingly.

### 12.29. Exercise 27 — Unit Test Limitations

**Prompt:** `promtool test rules` PASSes; does that prove Kubernetes SD is attaching the right target labels in Prometheus?

**Answer:** No. Unit tests inject synthetic series directly; discovery/scrape/relabel belong to separate integration tests.

### 12.30. Exercise 28 — Alert Delivery

**Prompt:** Alert rule unit tests fire as expected. Have we proven Alertmanager sends notifications successfully?

**Answer:** Not yet. Routing/inhibition/silences/notification delivery must be verified end-to-end in an authorized, safe environment.

### 12.31. Exercise 29 — Native Histogram Fixture

**Prompt:** Can an input sample like **{{schema:... buckets:[...]}}** be handled identically to a classic `_bucket{le=...}` float series?

**Answer:** No. That is native histogram notation; query functions/aggregation differ, and version compatibility must be checked.

### 12.32. Exercise 30 — Testing Conclusion

**Prompt:** What proves a rule test actually protects production?

**Answer:** Controlled inputs, clear `eval_time`, verified expected labels/values/annotations/empty behavior, PASS verified on the real `promtool` version, coverage of key edge cases, and automated execution prior to deployment.

### 12.33. Lab Report Template

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
LESSON: Writing Rule Tests with Deterministic Input Series and Evaluation Times

Promtool version:
Rule file name / group:
Test file name / test group:
Evaluation interval:
Input series interval:
start_timestamp:
Expanded sample timeline:
Alert / recording expression:
for / keep_firing_for:
Assertions before/at/after threshold:
Expected labels and annotations:
Expected PromQL output:
Observed promtool result (if run):
Missing/stale/reset cases:
Any difference and diagnosis:
PASS / FAIL / NOT RUN:
Owner, review and follow-up:
~~~

If there is no environment to run actual tests, mark **NOT RUN**—never fabricate exit 0 or claim `promtool` ran. Hand calculations help design fixtures; technical PASS must be verified by the test runner.

## 13. Runbook: Why Does `promtool test rules` FAIL?

### 13.1. Classify the Failure Before Editing Expected Values

| Symptom | Likely cause | Check |
|---|---|---|
| Error reading test file | Wrong YAML indentation/field names/path | Schema and `rule_files` |
| Error opening `rules.yml` | Wrong relative path/working directory | Run from the designated test directory |
| PromQL parse error | Unsupported function, bad brackets, or wrong matcher | `promtool check rules`, version |
| Unknown field | Typo in key name; test schema differs by version | Do not rush to enable `ignore-unknown-fields` |
| Expected 1 firing, actual 0 | Not enough `for` time, wrong `eval_time`, or expr false | Timeline and rule evaluation ticks |
| Expected 0, actual 1 | Rule fires too early, threshold changed, pending started early | Input data + `for` |
| Expected value differs from actual | Wrong sample expansion, range window, extrapolation | Expand `a+bxN` into a time table |
| Expected labels differ from actual | `sum by`, extra templates/labels, recording metric name | Full labelset |
| Wrong alert summary | `$labels/$externalLabels/external_url` template | `exp_annotations` |
| `rate` empty despite Counter data | Fewer than two samples in range, stale, left boundary | `eval_time`, range selector |
| Query exists yet test expected empty | Lookback picked old sample past `_` | Use `stale` marker to end series |
| Results differ by version | Native histograms, PromQL feature flags, defaults | Pin `promtool`/server version |
| Flaky test order | Dependent groups missing `group_eval_order` | Declare explicit order |
| CI PASSes yet production fails | Test doesn't cover discovery/scrape/Alertmanager | Integration/end-to-end tests |

### 13.2. Step 1 — Record Version and Verify File Pair

~~~bash
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

Read **error output** by category: syntax, test YAML, rule expression, expected-vs-actual. Never edit expected before understanding why actual differs.

### 13.3. Step 2 — Inspect the Error in Its Specific Test Group

A file with multiple tests needs clear names:

~~~yaml
tests:
  - name: checkout-for-boundary
  - name: checkout-recovery
  - name: checkout-missing-samples
~~~

When debugging locally:

~~~bash
promtool test rules --run='checkout-for-boundary' --debug test.yml
~~~

**--run** filters by name/regex; once fixed, always re-run the **entire test suite**, not just the subset.

### 13.4. Step 3 — Expand `values` by Hand

When an alert expected to fire at 3m does not fire, draw a table:

~~~text
values: '1 0x4 1x4'
index:   0 1 2 3 4 5 6 7 8 9 10
value:   1 0 0 0 0 0 1 1 1 1  1
~~~

If condition turns true at **t1m** with `for=3m`, firing occurs at t4m, not t3m. This resolves a classic off-by-one bug.

### 13.5. Step 4 — Check Whether `eval_time` Exceeds Input

If a test only generates samples up to t5m while an assertion queries t20m, PromQL may return empty due to staleness/lookback unless a rule records another series. Provide enough input timeline or adjust `eval_time` intentionally; never assume the last sample lives forever.

### 13.6. Step 5 — Check Range Selector Timing

~~~promql
rate(http_requests_total[5m])
~~~

At `eval_time=5m`, the selector covers `(0m,5m]`. If samples only exist at t0 and t5, t0 is excluded from the range. If expected is 2/s and actual is empty, add samples inside the range rather than rewriting valid PromQL into an expression returning a fake number.

### 13.7. Step 6 — Distinguish Missing from Stale

If a test uses **_** to simulate a completely vanished target, instant queries may still see the previous sample. To simulate staleness, place **stale** at the right slot; to simulate a missed scrape while the series remains alive, use **_**. Both scenarios need separate tests.

### 13.8. Step 7 — Inspect Exact Labels

PromQL:

~~~promql
sum by (job) (http_requests_total)
~~~

typically outputs a vector with label **job**, dropping `instance` and the original metric name. A recording rule sets a **new metric name** and can attach other labels. In **promql_expr_test**, expected labels must match the evaluated expression's output, not the raw input's labels.

### 13.9. Step 8 — Check Annotation Templates

If expected `summary` still holds the placeholder string instead of the expanded value, the test fails. When the rule has:

~~~yaml
summary: 'Exporter {{ $labels.instance }} down'
~~~

then `exp_annotations.summary` must be e.g. **Exporter checkout-a:9100 down**. If the template references external labels, the test group must declare `external_labels`.

### 13.10. Step 9 — Watch Out for Repeated Alertnames

If multiple rules in `rule_files` share the name **ExporterDown**, a test case on that `alertname` receives the union of firing alerts. An "extra" actual alert may come from a second rule rather than the primary rule firing twice. Audit names/labels and refactor duplicate alert naming when unjustified.

### 13.11. Step 10 — Review Float Precision

If actual is `0.30000000000000004` and expected is `0.3`, that is a tiny floating-point precision difference. **fuzzy_compare:true** can be appropriate if only the last mantissa bits differ, yet never use it to excuse `actual=0.27` or missing series.

Before enabling `fuzzy_compare`, confirm all labels and series counts are exact; document the reason in the test review.

### 13.12. Step 11 — When Upgrading Prometheus/`promtool`

- Record before/after version pairs.
- Run the full suite on the new binary in CI/staging.
- Review changes in native histogram schemas, PromQL feature gates, and label-name handling.
- Check test schema options and CLI flags.
- If semantics changed, update expectations with justification and review.
- Avoid blindly copying new outputs into expected just to make the build green.

### 13.13. Step 12 — Reproducible Issue Report

~~~text
ISSUE:
  Promtool version:
  Rule file(s):
  Test file and group:
  Failure class: syntax / timing / labels / float / input / version
  Input_series expansion:
  evaluation_interval / interval / start_timestamp:
  eval_time:
  Expected labels/value/alerts:
  Actual labels/value/alerts:
  Root cause:
  Rule fix or test-data fix:
  Regression case added:
  Full suite status (PASS/FAIL/NOT RUN):
~~~

If `promtool` has not actually been run on the fixture, do not write **PASS**; for a Markdown lesson containing examples, the proper wording is **illustrative fixture constructed, test runner not executed**.

## 14. Systematizing: From One Rule to a Reliable Test Suite

### 14.1. Grouping Tests by Behavior

| Category | Minimal data | Assertions to include |
|---|---|---|
| Alert threshold | Below/at/above threshold | Proper non-firing/firing |
| `for` duration | Continuous False→True | Before/at boundary |
| Recovery | True→False | Firing resolves or `keep_firing_for` |
| Flapping | True→False→True | Pending duration resets |
| Missing vs stale | `_` and `stale` | Empty vs old value vs absent |
| Recording sum | 2 replicas | Exact value + labels |
| Recording rate | Steadily increasing Counter | Rate over window with enough samples |
| Counter reset | One replica drops | `rate`-before-`sum` semantics |
| Vector matching | Differing labels | Expected matches/drops |
| Alert templates | instance, cluster, URL | Full `exp_annotations` |
| Multiple alerts | A down, B healthy; then both | Exact `exp_alerts` set |
| Group dependency | Base record→derived alert | Proper `group_eval_order` |
| Time/calendar | RFC3339 `start_timestamp` | Accurate `time`/day-of-week |
| Histogram | Classic/native sample data | Right functions/labels/sample types |
| Label collision | Two series colliding post-aggregation | Test distinguishing outputs |
| CI/version | Same fixture on pinned binary | Reproducible PASS |

### 14.2. Naming Tests Meaningfully

Instead of:

~~~yaml
tests:
  - name: test1
~~~

choose:

~~~yaml
tests:
  - name: checkout-target-down-fires-at-4m
  - name: checkout-target-down-recovers-at-6m
  - name: checkout-missing-sample-is-not-zero
  - name: checkout-rate-recording-keeps-job-only
~~~

Clear names speed up CI triage when hundreds of tests run together.

### 14.3. Keep Test Oracles Independent of the Tested Expression

Never derive expected outputs by querying the rule itself and copying the result without independent verification. With simple numbers, work out the timeline by hand first, then let `promtool` verify.

### 14.4. Regressions Protecting the Alert Routing Contract

An alert output differing in **severity/team/owner/cluster** can cause Alertmanager to page the wrong team even when expression math is right. Treat alert labels/annotations as an API contract of the on-call pipeline.

### 14.5. Regressions Protecting Recording Metric Contracts

Renaming a recording rule, changing aggregation labels, or migrating from classic to native histograms affects dashboards and downstream rules. Unit tests must assert **metric name/labels/sample type**; migrations must test both representations and the cutover point.

### 14.6. Test Suite Cost and Stability

- Use shorthand expansions instead of hand-typing thousands of numbers.
- Keep each test group focused on one primary behavior.
- Test meaningful edge cases rather than pointless permutations.
- Avoid external data/networks to stay deterministic.
- Minimize large fixtures using minimal series.
- Never hardcode uncertain floating-point outputs as rigid expectations without understanding extrapolation.
- Run fast unit tests and slower integration checks at appropriate CI stages.

### 14.7. Security When Creating Test Data

Never copy secret labels/tokens, real user data, sensitive hostnames, or production notification URLs into public test fixtures. Use **synthetic labels**, test domains, and dummy values. If capturing payloads from staging, scrub identifiers/PII per policy before committing to a repo.

### 14.8. Acceptance Goes Beyond Exit Code 0

A quality test suite guarantees:

1. **Rule files are actually referenced** by tests.
2. Fixtures reflect **instrumentation contracts**, not made-up labels.
3. Assertions cover **boundary timestamps** and recovery states.
4. Both **alert_rule_test** and **promql_expr_test** exist when rules rely on recording metrics.
5. Runs in CI on pinned versions and fails on real regressions.
6. Integration checks cover scraping, rule evaluation, and Alertmanager routing outside unit tests.
7. Expected changes are reviewed under product/on-call policy.

Never fix failing builds by disabling a test when it catches a real business mismatch.

## 15. Acceptance Checklist and References

### 15.1. Checklist Before Writing a Fixture

- [ ] Identified whether the rule is **recording** or **alerting**?
- [ ] Documented rule name, group name, expression, `for`/`keep_firing_for`, and labels/annotations?
- [ ] Real **rule_files** available for the test runner to load?
- [ ] **Representative inputs** included, not just a single happy path?
- [ ] Metrics/labels in `input_series` reflect the instrumentation contract?
- [ ] Verified duration units, Counters, and expected aggregation dimensions?
- [ ] If using `rate`/`increase`/`resets`, are there enough samples in the range?
- [ ] Determined stable labels, external labels, and impact on Alertmanager routing?

### 15.2. Unit Test Configuration Checklist

- [ ] Test file follows valid **rule_files, evaluation_interval, tests** schema?
- [ ] Each test group has a name describing behavior?
- [ ] **interval** and **evaluation_interval** set intentionally?
- [ ] If using calendar/`time()` functions, **start_timestamp** declared explicitly?
- [ ] Expanded `a+bxN` and `axN` into a table to avoid N+1 off-by-one bugs?
- [ ] Distinguished **_** from **stale**, and from sample value 0?
- [ ] Understood `eval_time` as an offset from `start_timestamp`?
- [ ] If multiple rule groups have dependencies, does `group_eval_order` list all required group names?
- [ ] For native histograms or experimental PromQL, pinned tool version/features?
- [ ] `fuzzy_compare` enabled only for verified tiny floating-point precision differences?

### 15.3. `alert_rule_test` Checklist

- [ ] Case where **condition is false** does not fire?
- [ ] Case at **first true tick** does not fire prematurely when `for>0`?
- [ ] Case **just before boundary** still does not fire?
- [ ] Case **after `for`** fires accurately?
- [ ] Cases for **recovery** or **keep_firing_for** if used?
- [ ] Case for **flapping** verifying pending timer reset?
- [ ] `exp_alerts` lists **all firing alerts** for the same `alertname`?
- [ ] `exp_labels` includes input labels and rule-added labels without adding `alertname`?
- [ ] `exp_annotations` contains **expanded template strings**, not raw placeholders?
- [ ] Simulated multiple instances, one healthy and one down?
- [ ] Verified `severity`/`team`/`owner` because they drive routing?
- [ ] Not confusing `exp_alerts: []` with "alert is not pending" or "target is healthy"?

### 15.4. `promql_expr_test` and Recording Rules Checklist

- [ ] Queries **recorded output metric**, not just the raw input expression?
- [ ] Asserts concrete expected **values and labelsets**?
- [ ] Tests the difference between an empty vector and sample value 0?
- [ ] When using `sum by`/`without`, expected labels reflect remaining dimensions?
- [ ] When testing `rate`/Counter resets, tested a reset on one replica?
- [ ] Verified **`rate` before `sum`** with multiple instances?
- [ ] Tested exact threshold `>` vs `>=` and unmet conditions?
- [ ] Not assuming metric names persist after every aggregation/function?
- [ ] Tested group dependency when Rule B consumes Rule A's output?
- [ ] Tested missing data and staleness/re-appearance if rules rely on presence?
- [ ] Compared behavior before/after classic/native histogram migrations when needed?

### 15.5. CI and Operations Checklist

- [ ] CI logs record **promtool --version**?
- [ ] Rule syntax checked before behavioral testing?
- [ ] All test files/groups run on merge/deploy, not just a `--run` subset?
- [ ] Any failed assertion fails CI and blocks deployment?
- [ ] JUnit/debug output aids triage without leaking secrets?
- [ ] Not using `ignore-unknown-fields` to hide YAML typos?
- [ ] Binary version matches production Prometheus?
- [ ] Tests run against the new version prior to upgrading Prometheus?
- [ ] Integration tests cover discovery/scraping/Alertmanager beyond unit tests?
- [ ] Review policy exists for changing alert severity/threshold/labels?
- [ ] Never editing expected values just to pass builds without explaining the change?

### 15.6. Test Format Cheat Sheet

| Test field | Form | Remember |
|---|---|---|
| `rule_files` | List of filenames/globs | Real rule files loaded by runner |
| `evaluation_interval` | Duration | Default 1m |
| `fuzzy_compare` | Boolean | Default false |
| `group_eval_order` | List of group names | Only guarantees order of listed groups |
| `tests[].name` | String | Use meaningful names |
| `tests[].start_timestamp` | Unix seconds/RFC3339 | Default Unix epoch 0 |
| `tests[].interval` | Duration | Spacing between samples in `values` |
| `tests[].input_series` | List of series + values | Synthetic data, no scraping |
| `values` | `1+2x3`, `0x4`, `_`, `stale` | Watch out for N+1 |
| `tests[].external_labels` | Map | Context for alert templates |
| `tests[].external_url` | URL | Context for alert templates |
| `alert_rule_test[].eval_time` | Duration | Offset from `start_timestamp` |
| `alert_rule_test[].alertname` | String | Alert name to assert |
| `alert_rule_test[].exp_alerts` | List or `[]` | **Firing alerts only** |
| `exp_labels`/`exp_annotations` | Map | Full expected output |
| `promql_expr_test[].expr` | PromQL | Expression to query |
| `promql_expr_test[].exp_samples` | List of labels+value or `[]` | Distinguish empty from 0 |

### 15.7. Final Decision Matrix

| Goal | Method | Cannot replace |
|---|---|---|
| Catch YAML errors | `promtool check rules` | Behavior at time T |
| Alert fires cleanly after `for` | `alert_rule_test` at multiple `eval_time`s | Alertmanager delivery |
| Test recording output | `promql_expr_test` with expected labels/values | Network scraping |
| Confirm target vanished | `stale`/`absent` fixture | Real target discovery |
| Test Counter reset | Decreasing Counter input + rate assertion | Production TSDB anomalies |
| Test time boundaries | Explicit `interval`, `eval_time` | Wall-clock integration |
| Test external templates | `external_labels`/`external_url` and `exp_annotations` | Alertmanager routing |
| Test rule group dependencies | `group_eval_order` | Production scheduling lag |
| Test native histogram rules | Histogram notation + compatible `promtool` | Backend export protocols |
| Block regressions pre-deploy | CI running full test suite | Staging integration |

### 15.8. Acceptance Template

~~~text
MODULE: OBSERVABILITY_METRICS_PROMETHEUS
TOPIC: Writing Rule Tests with Deterministic Input Series and Evaluation Times

RULE:
  Rule file(s):
  Group name / interval:
  Rule name and expression:
  Alert for / keep_firing_for:
  Recording name / expected labels:

TEST:
  Test file / test group:
  Promtool version:
  Start timestamp:
  Input series interval:
  Evaluation interval:
  Expanded values timeline:
  Expected firing at boundary times:
  Expected recording values/labels:
  Negative tests: missing/stale/reset/recovery:
  External labels/templates:
  Group_eval_order:
  Floating point comparison policy:

VALIDATION:
  promtool check rules result:
  promtool test rules result:
  CI job/commit:
  Version parity with server:
  Limitations not covered by unit test:
  Integration follow-up:
  PASS / FAIL / NOT RUN:
~~~

Do not mark **PASS** merely from reading the lesson or calculating fixtures by hand; technical PASS must come from an **actual run** using the matching `promtool` version on real test/rule files.

### 15.9. Official Prometheus References

1. [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): schema, examples, `a+bxN`, missing/stale, native histograms, `start_timestamp`, `alert_rule_test`, and `promql_expr_test`.
2. [Prometheus — promtool command-line](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `test rules`, `--run`, `--debug`, `--diff`, JUnit, and debugging utilities.
3. [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): `record`/`expr`/`labels`, group intervals, and `rule_files`.
4. [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `alert`/`expr`/`for`/`keep_firing_for`/labels/annotations.
5. [Prometheus — PromQL basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range selectors, staleness, instant/range samples, and evaluation time.
6. [Prometheus — Querying functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `resets`, `absent`, `time`, and histogram functions.
7. [Prometheus — Querying operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): comparison semantics, vector matching, `sum by`/`without`, and label behavior.
8. [Prometheus — Query examples](https://prometheus.io/docs/prometheus/latest/querying/examples/): PromQL patterns for designing tests.
9. [Prometheus — Alerting best practices](https://prometheus.io/docs/practices/alerting/): choosing thresholds, severity, and separating alert failures from service issues.
10. [Prometheus — Metric naming](https://prometheus.io/docs/practices/naming/): recording metric names and label dimensions.
11. [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic/native histograms and query semantics.
12. [Prometheus — Native histogram specification](https://prometheus.io/docs/specs/native_histograms/): schemas, Counter behavior, and compatibility.
13. [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): experimental PromQL features.
14. [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `global`/`rule_files`/`evaluation_interval`.
15. [Prometheus — Rule unit testing source](https://github.com/prometheus/prometheus/blob/main/docs/configuration/unit_testing_rules.md): unit-test format and sample strings.
16. [Prometheus — Alertmanager overview](https://prometheus.io/docs/alerting/latest/overview/): routing, dedup, silences; outside the scope of `promtool` rule unit tests.

### 15.10. When to Move to Integration Testing?

After unit tests, in an authorized staging environment, verify:

1. Prometheus loads the right **rule_files**.
2. Service discovery/relabeling attaches the right labels to targets.
3. Exporters emit metric names/units/labels matching fixture assumptions.
4. Recording-rule outputs have the right values and cadence.
5. Alerts transition pending/firing/resolved under controlled data.
6. Alertmanager routing/inhibition/silences do not drop needed notifications.
7. Grafana queries the right datasource and on-call receives canary alerts under approved procedures.

Never perform these checks by shutting down exporters or causing outages in production without proper authorization and safeguards.

**Version Note:** Examples are authored against **current Prometheus documentation**. Certain fields/PromQL features—especially native histograms, experimental functions, CLI flags, and alert state—can vary across versions. When implementing, verify **promtool --version**, Prometheus server version, and version-matched docs; only declare tests PASS after running the actual tool.

**Conclusion:** Deterministic rule testing must make explicit **input_series → timestamps → eval_time → PromQL/recording/alert evaluation → expected labels, values, annotations, or empty sets**. Bugs like alerts firing too early, Counter resets aggregated incorrectly, queries missing samples, or stale targets will not be caught by a YAML syntax checker alone. With **promtool test rules**, these cases become a fast, reproducible suite executed before every rule update. Unit tests guard logic; integration tests and independent monitoring remain necessary to prove scraping, ingestion, and alert delivery work in live operations.
