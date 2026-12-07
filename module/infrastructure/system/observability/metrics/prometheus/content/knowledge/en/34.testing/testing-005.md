# Testing PromQL Expressions Along with Expected Output Labels and Values

An operations team edits a PromQL query to tighten dashboard latency. The chart still displays **0.375 seconds** as before, yet the `service="checkout"` label vanishes. The recording rule continues emitting valid samples; however, alert routing based on `service` stops matching and Alertmanager routes alerts to the wrong team. Another team discovers their error-ratio query displays `25%` in a fixture yet double-counts in production because two scrape jobs collect the same series. Both stories point to the same truth: **checking a single number is not enough to test PromQL**.

In the **Testing** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, we build an automated test suite for PromQL expressions. What gets verified is the **entire output contract**: right vector type, value, labels, series count, metric name, evaluation timestamp, and whether series **must appear or must be absent**. Examples connect to real Prometheus operations: scraping and label design, Counter resets, rates, recording/alerting rules, aggregations, histograms, Grafana, and cardinality control.

> **Boundary:** this lesson uses illustrative YAML fixtures for `promtool test rules`; all paths, service names, and values are simulated. Field names and features can vary by Prometheus release; run `promtool` from **the same release as the Prometheus serving production**, never assuming all versions support identical test features. No access to or modification of production TSDB is required to practice.

## 1. Learning Objectives

After this lesson, learners can:

1. State why a PromQL result comprises **value + labelset + timestamp + sample type**, not just a number.
2. Distinguish instant vectors, range vectors, scalars, and outputs of instant/range queries.
3. Translate business requirements into **expected samples**, **expected labels**, and **expected empty results**.
4. Craft synthetic data using `input_series`, `interval` spacing, and `a+bxn` notation.
5. Use `promql_expr_test` inside `promtool test rules` to test pure PromQL expressions.
6. Use `rule_files` and `alert_rule_test` to verify recording rules, `for`, alert labels, and annotations.
7. Measure `rate()`, `increase()`, `sum by()`, `sum without()`, and weighted-total ratios accurately.
8. Write expected results for vector comparisons, `bool`, `on()`, `ignoring()`, and `group_left()`.
9. Catch one-to-many / many-to-many errors, duplicate scrapes, and missing partitioning labels.
10. Distinguish `No data`, value `0`, missing samples, stale markers, and uncollected metrics.
11. Verify label preservation across cAdvisor/KSM joins, histogram buckets, and recording rules.
12. Integrate unit tests into CI, handle diffs/float tolerances, and maintain fixtures across Prometheus upgrades.

## 2. Testing PromQL Has More Than One Layer

~~~mermaid
flowchart TD
  REQ["Business requirement / SLI / SLO"] --> SPEC["Output contract\nUnits + labels + series count + window"]
  SPEC --> UNIT["PromQL unit tests\nfixtures + expected samples"]
  UNIT --> RULES["Recording/alerting rules\nfor, group labels, annotations"]
  RULES --> INTEG["Integration testing\nreal scrape paths + runtime labels"]
  INTEG --> OBS["Canary dashboard/alert\ncoverage + No data + dedup"]
  OBS --> PROD["Production rollout + monitoring"]
~~~

| Layer | What can it verify? | What can it not verify? |
|---|---|---|
| `promtool test rules` | PromQL semantics on fixtures, labels, and values, rule evaluation | TLS, real relabeling, what labels the real exporter emits |
| `promtool check rules` | Rule file structure, parsing, and some validity checks | Whether rules return accurate values on real data |
| Prometheus HTTP API | Query output at a timestamp from a running TSDB | Whether results stay valid if labels/scrapes change later |
| Canary scrape/dashboard | Runtime selectors and metadata, duplicate jobs, permissions, rule loading | Every corner case that has not happened yet |
| Alertmanager integration | Routing, silences, inhibition, notification formatting | PromQL math of the rule without unit tests |

Minimum practice requires both **unit tests** and a **runtime label inventory**: a static test does not know that an exporter renamed `status` to `code` or that a job scraped an endpoint twice.

## 3. Output Contract of a PromQL Expression

Suppose:

~~~promql
sum by (service, method) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

The expected contract can be written as:

~~~text
Input: Counter http_requests_total{job,instance,service,method,code}
Evaluation time: 10m from fixture start
Output unit: requests/second
Type: instant vector, float samples
PRESERVED labels: service, method
DROPPED labels: job, instance, code
Metric name: no __name__ after aggregation
Expected output:
  {service="checkout",method="GET"} => 4.0
Series count: exactly 1
~~~

**All three variants can be dangerous:**

- `4.0` missing `service`: right number, broken routing.
- `4.0` keeping `instance`: per-pod series instead of service-level aggregate.
- `{service="checkout",method="GET"}` with value `8.0`: possible double scrape or duplicate HA replicas.

Writing an oracle table before authoring the query helps evaluate changes without "the chart looks reasonable" bias.

## 4. Mastering Instant Vectors, Range Vectors, and `query_range`

| Expression / API | Type | Interpretation |
|---|---|---|
| `http_requests_total` | Instant vector | Latest Counter value near evaluation time |
| `http_requests_total[5m]` | Range vector | Samples of each series in a 5-minute window |
| `rate(http_requests_total[5m])` | Instant vector | Average per-second rate over the window |
| `sum(rate(...[5m]))` | Instant vector | Sum of rates across matching series |
| `/api/v1/query` | Instant query endpoint | Evaluates expression at **one** timestamp |
| `/api/v1/query_range` | Range query endpoint | Evaluates **repeatedly** from start..end by step |

`query_range` does not mean the PromQL inside must return a **range vector**. For example, `rate(metric[5m])` is evaluated at 61 steps with `step=1m`, forming a time-series matrix. In `promql_expr_test`, `eval_time: 10m` checks **one** evaluation point, not the whole 10 minutes.

## 5. Three Groups of Properties That Must Be Asserted

| Property | Good test | Bugs that commonly slip past |
|---|---|---|
| **Value** | `4`, `0.25`, `0.375`, right units | Average of ratios, forgetting `rate` |
| **Labelset** | `{service="checkout",method="GET"}` | Leftover `instance`, missing `service`, extra `replica` |
| **Cardinality/absence** | Exactly 1 series or zero series | Duplicate KSM, missing match, `No data` coerced to 0 |

Additionally, track `eval_time`, float vs native histogram data types, and `__name__` after operations. In current PromQL, arithmetic binary operators and aggregations generally drop the metric name; recording rules **assign a new name** to the recorded series.

## 6. Creating Hand-Calculable Fixtures

Suppose service `checkout`, method `GET`, two instances `a` and `b`, per minute:

| Instance | HTTP 200/min | HTTP 500/min | All requests/min | Error rate/s |
|---|---:|---:|---:|---:|
| a | 60 | 30 | 90 | 0.5 |
| b | 120 | 30 | 150 | 0.5 |
| **Total** | **180** | **60** | **240** | **1.0** |

Expected:

~~~text
success requests/s = 180 / 60 = 3
error requests/s   =  60 / 60 = 1
all requests/s     = 240 / 60 = 4
error ratio        = 1 / 4 = 0.25 = 25%

instance a requests/s = 90 / 60  = 1.5
instance b requests/s = 150 / 60 = 2.5
~~~

Choose linearly increasing Counters and `interval: 1m` so `rate(...[5m])` produces **exact 1, 2, 0.5...** once the window has enough samples; avoid random traffic when testing foundational operations.

## 7. Synthetic Data for Latency and Weighted Mean

Two properly instrumented metric families:

~~~text
http_request_duration_seconds_count: Counter of observation counts
http_request_duration_seconds_sum:   Counter of total duration (in seconds)
~~~

| Instance | Count/min | Duration sum per minute | Per-instance mean |
|---|---:|---:|---:|
| a | 90 | 18 s | 18/90 = 0.2 s |
| b | 150 | 72 s | 72/150 = 0.48 s |
| **Total** | **240** | **90 s** | **90/240 = 0.375 s** |

Wrong:

~~~promql
# INCORRECT for global weighted mean when traffic differs:
avg(
  rate(http_request_duration_seconds_sum[5m])
  /
  rate(http_request_duration_seconds_count[5m])
)
~~~

Wrong computed result = `(0.2 + 0.48) / 2 = 0.34s`. Correct:

~~~promql
sum by (service) (
  rate(http_request_duration_seconds_sum[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count[5m])
)
~~~

Expected `{service="checkout"} => 0.375`. The test must assert the **exact `service` label**, not just scalar 0.375.

## 8. Official Syntax of `promtool test rules`

Per Prometheus "Unit testing for rules" docs, test YAML supports:

~~~yaml
rule_files:
  - rules.yml
evaluation_interval: 1m
fuzzy_compare: true
group_eval_order:
  - checkout-slis
tests:
  - name: checkout-happy-path
    interval: 1m
    input_series: []
    promql_expr_test: []
    alert_rule_test: []
~~~

Field meanings:

- `rule_files`: rule files loaded for the test; supports globs depending on version.
- `evaluation_interval`: rule evaluation cadence; not the production scrape interval.
- `interval`: time spacing between samples in `input_series`.
- `group_eval_order`: evaluation order for dependent rule groups; avoids relying on implicit ordering.
- `fuzzy_compare`: slightly relaxes float equality (ignoring last-bit mantissa differences), **never** turning large errors into passes.
- `promql_expr_test`: expression, `eval_time`, and `exp_samples` list.
- `alert_rule_test`: verifies **firing** alerts, full labels, and annotations.

Run:

~~~bash
# Once both files exist from the example and a matching promtool release is present.
promtool check rules rules.yml
promtool test rules test.yml
~~~

The YAML snippets shown in this lesson are **code samples**, not automatically written to the workspace. To run the lab, copy them into **your own isolated sandbox directory**, never editing rule files loaded by production Prometheus.

## 9. Sample Notation `a+bxn` in `input_series`

Examples from official syntax:

~~~yaml
input_series:
  - series: 'demo_counter_total{service="checkout"}'
    values: '0+60x10'
  - series: 'demo_gauge{service="checkout"}'
    values: '5x10'
  - series: 'demo_with_gap{service="checkout"}'
    values: '1 2 _ 4 stale 6'
~~~

With `interval: 1m`:

| Notation | Sample timestamps/values |
|---|---|
| `0+60x3` | 0, 60, 120, 180 (4 samples at minutes 0–3) |
| `5x3` | 5, 5, 5, 5 |
| `10-2x2` | 10, 8, 6 |
| `_` | No sample at that slot |
| `stale` | Inserts a stale marker per Prometheus semantics |

**`x10` means 10 steps after the initial value**, giving **11 samples**. This is a common trap leaving a test window one sample short or extra. `_` and `stale` differ: a plain gap can still pull an old sample via lookback, whereas a stale marker marks the series as terminated at that point.

## 10. `eval_time`, `interval`, and `start_timestamp`

By default, tests start at Unix epoch `0` (1970-01-01 00:00:00 UTC) per current docs. With:

~~~yaml
evaluation_interval: 1m
tests:
  - interval: 1m
    input_series:
      - series: 'up{job="api",instance="a"}'
        values: '1x10'
    promql_expr_test:
      - expr: 'up{job="api",instance="a"}'
        eval_time: 5m
        exp_samples:
          - labels: 'up{job="api",instance="a"}'
            value: 1
~~~

Testing at `5m` reads simulated data up to minute 5. If an expression calls `time()`, it returns seconds at evaluation time, e.g., `300` at minute 5 of the default Unix epoch.

Recent releases support `start_timestamp: "2025-01-01T00:00:00Z"` in a test group; `eval_time` remains **relative to `start_timestamp`**, not an absolute timestamp. Be sure to check this when testing `day_of_week()`, `hour()`, `time()`, or Alertmanager template timestamps.

## 11. Consistent `input_series` Set Used Throughout This Lesson

We create a dataset small enough to test traffic, error ratio, mean latency, availability, and joins:

~~~yaml
# Element belonging to tests[0], NOT a complete standalone YAML file.
interval: 1m
input_series:
  # HTTP request Counters: success + failure, a and b.
  - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="a",code="200"}'
    values: '0+60x10'
  - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="a",code="500"}'
    values: '0+30x10'
  - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="b",code="200"}'
    values: '0+120x10'
  - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="b",code="500"}'
    values: '0+30x10'

  # Cumulative observed duration (seconds) and completed count.
  - series: 'http_request_duration_seconds_sum{service="checkout",instance="a"}'
    values: '0+18x10'
  - series: 'http_request_duration_seconds_count{service="checkout",instance="a"}'
    values: '0+90x10'
  - series: 'http_request_duration_seconds_sum{service="checkout",instance="b"}'
    values: '0+72x10'
  - series: 'http_request_duration_seconds_count{service="checkout",instance="b"}'
    values: '0+150x10'

  # Scrape health, distinct from the request Counters above.
  - series: 'up{job="scrape",instance="a"}'
    values: '1x10'
  - series: 'up{job="scrape",instance="b"}'
    values: '0x10'

  # Kubernetes one-hot object state, illustrating 0 and 1 values.
  - series: 'kube_pod_status_phase{namespace="prod",pod="worker-a",phase="Running"}'
    values: '1x10'
  - series: 'kube_pod_status_phase{namespace="prod",pod="worker-b",phase="Running"}'
    values: '0x10'
  - series: 'kube_pod_status_phase{namespace="prod",pod="worker-b",phase="Pending"}'
    values: '1x10'

  # Usage Gauge and KSM Pod-label Gauge to test many-to-one join.
  - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-a",container="api",instance="node-a"}'
    values: '0.5x10'
  - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-a",container="sidecar",instance="node-a"}'
    values: '0.1x10'
  - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-b",container="api",instance="node-b"}'
    values: '0.25x10'
  - series: 'kube_pod_labels{namespace="prod",pod="checkout-a",label_team="payments"}'
    values: '1x10'
  - series: 'kube_pod_labels{namespace="prod",pod="checkout-b",label_team="payments"}'
    values: '1x10'
~~~

**Naming `container_cpu_usage_cores` is a deliberate synthetic Gauge:** it is not a standard kubelet/cAdvisor metric name. With the real container CPU Counter `container_cpu_usage_seconds_total`, you must apply `rate()` per series before computing cores; here a synthetic Gauge of 0.5/0.1/0.25 cores focuses squarely on **vector matching and labels**.

## 12. Oracle Table from Fixtures at `eval_time: 10m`

Counters grow steadily every minute from 0 to 10. When querying `rate(...[5m])` at minute 10, expected values:

| Input series | Expected `rate([5m])` | Type |
|---|---:|---|
| HTTP 200, instance a | 1.0 req/s | Counter |
| HTTP 500, instance a | 0.5 req/s | Counter |
| HTTP 200, instance b | 2.0 req/s | Counter |
| HTTP 500, instance b | 0.5 req/s | Counter |
| Duration sum, instance a | 0.3 s-duration/s | Counter |
| Duration count, instance a | 1.5 observations/s | Counter |
| Duration sum, instance b | 1.2 s-duration/s | Counter |
| Duration count, instance b | 2.5 observations/s | Counter |

Oracle roots:

~~~text
Total request rate: 1 + 0.5 + 2 + 0.5 = 4 requests/s
5xx request rate:   0.5 + 0.5         = 1 request/s
Error ratio:        1 / 4             = 0.25
Mean latency:       (0.3+1.2)/(1.5+2.5) = 0.375 seconds
~~~

If expected values do not match this table, first inspect **entered data**, `interval` step, and `eval_time`, rather than tweaking PromQL to fit the output.

## 13. Testing `rate` Before `sum` for Multi-Instance Counters

~~~promql
sum by (service, method) (
  rate(http_requests_total{job="api"}[5m])
)
~~~

At `10m`:

~~~text
{service="checkout",method="GET"} 4
~~~

Full assertion example:

~~~yaml
promql_expr_test:
  - expr: 'sum by (service, method) (rate(http_requests_total{job="api"}[5m]))'
    eval_time: 10m
    exp_samples:
      - labels: '{service="checkout",method="GET"}'
        value: 4
~~~

**Do not expect** `instance`, `job`, `code`, or `http_requests_total` in output labels. Aggregation `by(service,method)` retains exactly those two labels (plus any engine-specific exceptions if applicable).

Anti-pattern:

~~~promql
# Error-prone around counter resets because raw Counters are summed before rate:
rate(sum by (service) (http_requests_total)[5m])
~~~

That expression also hits a **PromQL grammar** issue: `[5m]` is a range selector applied directly to a vector selector, not arbitrarily onto an aggregation expression; a subquery `[5m:]` would be needed if truly intended, yet the **business order remains wrong** when individual series reset. Always apply `rate` directly to per-instance Counters before aggregation.

## 14. Testing `by` vs `without`: Same Number Does Not Guarantee Same Labels

Given input labels `job,instance,service,method,code`, these two expressions produce identical output:

~~~promql
sum by (service, method) (
  rate(http_requests_total[5m])
)
~~~

~~~promql
sum without (job, instance, code) (
  rate(http_requests_total[5m])
)
~~~

When data **adds a `region` label**, the first expression still preserves only `service,method` whereas the second **also preserves `region`**, because `without` only drops listed labels.

| Input adds new label | `by(service,method)` | `without(job,instance,code)` |
|---|---|---|
| No `region` yet | 1 series: 4 | 1 series: 4 |
| Has region=`vn` and `sg` | Still 1 series: 4 | 2 series by `region`, each partial traffic |

To keep a stable output contract for a **global SLI**, prefer `by` listing only the labels you explicitly intend to retain. If regional reporting is needed, add `region` to `by` and assert both regions; never rely accidentally on `without` as a shortcut.

## 15. Testing Error Ratio: Sum of Numerators Divided by Sum of Denominators

~~~promql
sum by (service) (
  rate(http_requests_total{code=~"5.."}[5m])
)
/
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Expected:

~~~yaml
- expr: |
    sum by (service) (
      rate(http_requests_total{code=~"5.."}[5m])
    )
    /
    sum by (service) (
      rate(http_requests_total[5m])
    )
  eval_time: 10m
  exp_samples:
    - labels: '{service="checkout"}'
      value: 0.25
~~~

**This is a `promql_expr_test` item** and must sit under the `promql_expr_test:` key in a complete file. There are two independent expectations: `value=0.25` and output **carrying label `service="checkout"`**.

### Why Not Average Per-Pod Error Ratios?

~~~text
instance a: errors=0.5 / total=1.5 ≈ 33.33%
instance b: errors=0.5 / total=2.5 = 20.00%
avg of two ratios                  ≈ 26.67% (WRONG)
global total: errors=1 / total=4   = 25.00% (RIGHT)
~~~

A test with **two equal-load instances** fails to catch the avg-of-ratios bug. The 1.5 and 2.5 req/s dataset is intentionally skewed to expose this mistake.

## 16. Testing Weighted Mean Latency and Result Labels

~~~yaml
- expr: |
    sum by (service) (
      rate(http_request_duration_seconds_sum[5m])
    )
    /
    sum by (service) (
      rate(http_request_duration_seconds_count[5m])
    )
  eval_time: 10m
  exp_samples:
    - labels: '{service="checkout"}'
      value: 0.375
~~~

Regression tests to add:

- **Change `sum by(service)` to `sum by(instance)`**: expected `service` label vanishes → FAIL.
- **Use `avg(rate(sum)/rate(count))`**: expected 0.375 yet gets 0.34 → FAIL.
- **Take traffic from instance a only**: expected 0.375 yet gets 0.2 → FAIL.
- **Two jobs scraping the same raw series**: mean remains unchanged if both numerator/denominator double, yet **request counts and totals are wrong**; test counters/sources individually, not just averages.

Remember units: duration `_sum` is in **seconds**, `_count` is observation count; the ratio of rates is **seconds per observation**, not seconds/second.

## 17. Comparisons Without `bool` Filter Series

Given two series:

~~~text
up{job="scrape",instance="a"} 1
up{job="scrape",instance="b"} 0
~~~

Expression:

~~~promql
up{job="scrape"} == 1
~~~

Expected:

~~~yaml
- expr: 'up{job="scrape"} == 1'
  eval_time: 10m
  exp_samples:
    - labels: 'up{job="scrape",instance="a"}'
      value: 1
~~~

Instance b **does not appear**, because value 0 fails the condition. Comparisons against a scalar without `bool` generally preserve the metric name and original sample value of retained series; do not expect `value: 0` for b.

## 18. With `bool`: Outputs 0/1 Without Turning Missing into Zero

~~~promql
up{job="scrape"} == bool 1
~~~

Expected:

~~~yaml
- expr: 'up{job="scrape"} == bool 1'
  eval_time: 10m
  exp_samples:
    - labels: '{job="scrape",instance="a"}'
      value: 1
    - labels: '{job="scrape",instance="b"}'
      value: 0
~~~

`bool` comparisons yield 0/1 for **series present on the left-hand side**; the metric name is normally dropped. A selector matching nothing:

~~~promql
up{job="nonexistent"} == bool 1
~~~

still yields an **empty vector**, not `{job="nonexistent"} 0`. This is a vital test case because dashboards/alerts must never confuse **No data** with **Data equal to 0**.

## 19. KSM One-Hot State: `count` Is Easily Misused

Fixtures:

~~~text
kube_pod_status_phase{pod="worker-a",phase="Running"} 1
kube_pod_status_phase{pod="worker-b",phase="Running"} 0
kube_pod_status_phase{pod="worker-b",phase="Pending"} 1
~~~

Wrong:

~~~promql
count by (namespace) (
  kube_pod_status_phase{phase="Running"}
)
~~~

Output = **2 existing series**, not 2 Running Pods. Correct:

~~~promql
sum by (namespace) (
  kube_pod_status_phase{phase="Running"} == 1
)
~~~

Expected:

~~~yaml
- expr: 'sum by (namespace) (kube_pod_status_phase{phase="Running"} == 1)'
  eval_time: 10m
  exp_samples:
    - labels: '{namespace="prod"}'
      value: 1
~~~

Here both the `namespace` label and value `1` are asserted; if a developer replaces `sum by(namespace)` with `sum`, the number stays 1 while losing `namespace`, so the test FAILS.

## 20. Vector Matching: Match on Meaningful Shared Keys, Not `instance`

KSM Pod labels:

~~~text
kube_pod_labels{namespace="prod",pod="checkout-a",label_team="payments"} 1
kube_pod_labels{namespace="prod",pod="checkout-b",label_team="payments"} 1
~~~

The synthetic container CPU Gauge has labels `namespace,pod,container,instance`. To enrich each container with `label_team`:

~~~promql
container_cpu_usage_cores
  * on (namespace, pod) group_left(label_team)
kube_pod_labels
~~~

Expected output:

~~~text
{namespace="prod",pod="checkout-a",container="api",instance="node-a",label_team="payments"}     0.5
{namespace="prod",pod="checkout-a",container="sidecar",instance="node-a",label_team="payments"} 0.1
{namespace="prod",pod="checkout-b",container="api",instance="node-b",label_team="payments"}     0.25
~~~

Reason for `group_left(label_team)`: there can be **multiple containers on the left** for **one Pod on the right**. `on(namespace,pod)` is the join key, and `label_team` is copied from RHS. `instance` in cAdvisor and KSM usually refers to different scrape endpoints; do not join on it.

## 21. Asserting Complete Labelsets After `group_left`

From the Section 11 fixtures, expected test case:

~~~yaml
- expr: |
    container_cpu_usage_cores
      * on (namespace, pod) group_left(label_team)
    kube_pod_labels
  eval_time: 10m
  exp_samples:
    - labels: '{namespace="prod",pod="checkout-a",container="api",instance="node-a",label_team="payments"}'
      value: 0.5
    - labels: '{namespace="prod",pod="checkout-a",container="sidecar",instance="node-a",label_team="payments"}'
      value: 0.1
    - labels: '{namespace="prod",pod="checkout-b",container="api",instance="node-b",label_team="payments"}'
      value: 0.25
~~~

These are **three distinct outputs**, not a single `sum=0.85`. Consequently, the test catches these regressions:

- Missing `label_team`: ownership/routing dashboards break.
- Mixing KSM `instance` into container instance.
- Dropping `container="sidecar"` during the join.
- Accidentally running `sum by(namespace,pod)` pre-join, losing the `container` label.
- Adding another RHS without uniqueness causing a matching error.

If only total CPU per Pod is needed, write a **separate expression with a different output contract**, rather than loosening expected samples to accept arbitrary labels.

## 22. Checking RHS Duplicates: `group_left` Cannot Cure Many-to-Many

A common failure: two KSM replicas both emit:

~~~text
kube_pod_labels{namespace="prod",pod="checkout-a",label_team="payments",instance="ksm-a"} 1
kube_pod_labels{namespace="prod",pod="checkout-a",label_team="payments",instance="ksm-b"} 1
~~~

With join key `on(namespace,pod)`, both RHS series share the **same key identity**, so:

~~~promql
container_cpu_usage_cores
  * on(namespace,pod) group_left(label_team)
kube_pod_labels
~~~

fails with **many-to-many matching not allowed** or "multiple matches for labels" rather than silently duplicating. **Adding `group_left` does not allow multiple RHS matches for one join key**. Normalization must select one logical KSM series per Pod:

~~~promql
container_cpu_usage_cores
  * on(namespace,pod) group_left(label_team)
max by (namespace, pod, label_team) (
  kube_pod_labels
)
~~~

**Caveat:** `max` can collapse identical duplicates yet can also **mask conflicts** if two sources supply different `label_team` values—leaving two RHS entries for one Pod. Audit upstream duplicate scraping/HA topology and enforce uniqueness with a dedicated assertion:

~~~promql
# Pods with more than one RHS series prior to dedup.
count by (namespace, pod) (kube_pod_labels) > 1
~~~

An important test expects the **query to error** when RHS is non-unique; standard `promql_expr_test` checks expected samples, not a dedicated query-error testing framework. For failure cases requiring an engine error, use an integration test / Prometheus query API or a runner that explicitly asserts errors.

## 23. Testing `cluster`, `region`, `replica` Labels for Global SLIs

In a sharded/HA setup:

~~~text
region=vn, replica=a: 100 req/s
region=vn, replica=b: 100 req/s  (HA copy of the same data)
region=sg, replica=a:  40 req/s
region=sg, replica=b:  40 req/s  (HA copy)
~~~

Without dedup, `sum` returns 280 instead of 140 requests/s. Running `sum without(replica)` on **raw rate series** does not deduplicate; it still adds both copies. A unit fixture loaded **post-HA dedup** verifies the global aggregation formula; a separate integration test verifies the query layer deduplicates `replica` without collapsing distinct `region`s.

Contract documentation should state:

~~~text
Expected global total after HA dedup: 140 req/s
Expected labels: {service="checkout"} (if global per service)
Expected region table:
  {service="checkout",region="vn"} => 100 req/s
  {service="checkout",region="sg"} => 40 req/s
~~~

**Never use `max` across all shards to fix double counting:** it also drops valid shards. Separate **shard** and **replica** axes in test design.

## 24. `No data` Is Not Equal to a Series with Value `0`

Compare two cases:

~~~promql
up{job="scrape",instance="b"}
# Result: 1 series, value = 0.

up{job="nonexistent"}
# Result: empty instant vector.
~~~

In `promql_expr_test`:

~~~yaml
# Has one sample with value 0.
- expr: 'up{job="scrape",instance="b"}'
  eval_time: 10m
  exp_samples:
    - labels: 'up{job="scrape",instance="b"}'
      value: 0

# Has zero samples.
- expr: 'up{job="nonexistent"}'
  eval_time: 10m
  exp_samples: []
~~~

When testing "no output," **set `exp_samples: []`** instead of inventing a `value=0` sample. For alert `up == 0`, a target **present and DOWN** matches; a target removed from service discovery completely may require `absent()`/target inventory checks.

## 25. `absent()`, `absent_over_time()`, and the Meaning of Missing

~~~promql
absent(up{job="nonexistent"})
~~~

With a fixture lacking this series, output can be inferred from exact matchers:

~~~yaml
- expr: 'absent(up{job="nonexistent"})'
  eval_time: 10m
  exp_samples:
    - labels: '{job="nonexistent"}'
      value: 1
~~~

`absent()` outputs when **there are zero samples in the input instant vector**. `absent_over_time(metric[5m])` only asserts no samples exist within a window; it cannot tell that **one specific replica** vanished if another replica still matches the selector.

A metric scraped with `value=0` will **not** trigger `absent` because the series is present. Never slap `or vector(0)` onto every dashboard to "hide No data": it can turn missing telemetry into 0 traffic or 100% success.

## 26. Missing Sample `_` and Stale Marker Differ

Separate fixture:

~~~yaml
input_series:
  - series: 'gauge_demo{instance="a"}'
    values: '5 5 _ _ 5 5'
  - series: 'gauge_demo{instance="b"}'
    values: '5 5 stale _ _ _'
~~~

At `interval: 1m`:

- `_` means no sample was written at that slot, yet an instant query **may** still see the most recent sample within the lookback window (commonly 5m by default).
- `stale` marks the series terminated; instant selectors after a stale marker generally **do not** reuse the prior point.
- `metric[5m]` and range functions must be checked on your running version, because staleness/range window details depend on engine behavior.
- `max_over_time(gauge_demo[5m])` can still use old samples even when an instant query at the same timestamp returns empty; this distinction must be tested when authoring dashboards/alerts.

**Avoid a single expected value across all versions/lookback flags** when tests sit right on time boundaries. Define `eval_time` and fixtures clearly, and record the lookback policy.

## 27. Left-Open / Right-Closed Range Selectors (Prometheus v3)

Prometheus v3 standardized range selection/lookback semantics to **left-open, right-closed**. That means at `eval_time: 5m`:

~~~text
metric[5m]  →  selects samples with timestamp > 0m and <= 5m
~~~

If fixtures emit one sample per minute, the exact left boundary at 0m is excluded. On older releases, boundary behavior could differ; **never write unit tests that implicitly depend** on whether the sample at the very start of the window is included.

To test `rate` and `increase`:

- Use fixtures with plenty of samples over a sufficiently long window.
- Compute Counter reset/extrapolation under PromQL semantics rather than mechanically doing raw last-minus-first.
- Pin the Prometheus/`promtool` release in CI.
- Maintain regression tests when upgrading Prometheus v2 → v3 for expressions sitting near timestamp boundaries.

## 28. Counter Resets and What to Expect from `rate()` / `increase()`

Per-minute example:

~~~text
Counter samples:
t=0m: 0
t=1m: 60
t=2m: 120
t=3m: 180
t=4m: 10      (process restart, Counter reset)
t=5m: 70
~~~

Dividing `(70 - 0) / 300` gives **0.233/s**, which is wrong because the Counter reset at minute 4. Prometheus adjusts for Counter resets inside `rate()`/`increase()` and extrapolates toward window boundaries; do not hardcode expected `rate=0.2333` from raw last-minus-first.

Fixture:

~~~yaml
input_series:
  - series: 'demo_requests_total{instance="resetting"}'
    values: '0 60 120 180 10 70 130 190'
~~~

Write tests at multiple `eval_time`s:

~~~text
2m: before reset
4m: right after reset
5m: spans before and after reset
7m: clean window after reset
~~~

Use `promtool` from your exact release to establish numeric extrapolation oracles; this lesson avoids claiming an exact numeric rate without running the engine. What matters is that **tests verify reset detection**, never turning a reset into a negative rate or "negative traffic."

## 29. `increase()` Can Return Non-Integer Values

~~~promql
increase(http_requests_total[5m])
~~~

Even though HTTP request Counters are integers, `increase` is `rate * window` with extrapolation and **can return a decimal**. Never write a unit test asserting `value: 300` solely because raw data increased by 300 between two points; if boundary samples do not span the window, PromQL can extrapolate to a different number.

With uniform linear data from Section 11, `rate` stays stable; if testing `increase` expecting 300, specify exact `interval`, `eval_time`, range-selector semantics, and sample counts inside the window, then verify against the target engine release. `fuzzy_compare` can handle last-bit float rounding, **never** replacing proper understanding of extrapolation.

## 30. Recording Rules Both Create a New Metric and Fix Labels

Example `rules.yml`:

~~~yaml
groups:
  - name: checkout-slis
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_errors:ratio5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )
~~~

Expected:

~~~text
service:http_requests:rate5m{service="checkout"} 4
service:http_errors:ratio5m{service="checkout"} 0.25
~~~

Unlike a raw `sum by(service)(rate(...))` query (which usually **has no metric name**), a recording rule produces series with **metric name equal to `record:`**. Tests must check both `__name__` and labelset. Changing the rule to `sum without(instance)` lets a new exporter label leak into the recorded metric and alter cardinality.

## 31. Alert Expressions Must Test Both Thresholds and Labels

Extending the same `checkout-slis` group in `rules.yml`:

~~~yaml
# This rule is placed AFTER the two recording rules in group checkout-slis.
- alert: CheckoutErrorRatioHigh
  expr: |
    (
      service:http_errors:ratio5m > 0.20
    )
    and on(service)
    (
      service:http_requests:rate5m > 1
    )
  for: 2m
  labels:
    severity: warning
    team: checkout
  annotations:
    summary: 'High 5xx ratio for {{ $labels.service }}'
~~~

What must be verified:

- `service="checkout"` is preserved so Alertmanager routes properly.
- `severity="warning"` and `team="checkout"` are attached by the alert rule.
- `summary` template renders from `$labels.service`.
- `for: 2m` maintains the condition for the required duration; **pending** differs from **firing**.
- The `and on(service)` branch avoids firing when a high ratio comes from tiny traffic; `> 1` here is requests/s, not 1 request in 5 minutes.

`promql_expr_test` tests the condition expression and labels; `alert_rule_test` tests the **firing state** along with expanded labels/annotations. Both are required when a rule computes values and routes alerts.

## 32. Complete Example: `rules.yml`

So the following steps can run in a **sandbox**, the complete `rules.yml` is shown below. **Do not append this snippet to production rule files**; place it beside `test.yml` in an isolated experiment folder:

~~~yaml
groups:
  - name: checkout-slis
    interval: 1m
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - record: service:http_errors:ratio5m
        expr: |
          sum by (service) (
            rate(http_requests_total{job="api",code=~"5.."}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total{job="api"}[5m])
          )

      - alert: CheckoutErrorRatioHigh
        expr: |
          (
            service:http_errors:ratio5m > 0.20
          )
          and on(service)
          (
            service:http_requests:rate5m > 1
          )
        for: 2m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: 'High 5xx ratio for {{ $labels.service }}'
~~~

**Group identifier** `checkout-slis` is referenced in `group_eval_order` when multiple dependent groups exist. Within one group, recording rules evaluate in declaration order so the final alert can read the two preceding recorded series; avoid creating cycles or relying on implicit cross-group ordering.

## 33. Complete Example: `test.yml` with Full `exp_samples`

The content below can be placed in `test.yml` alongside `rules.yml` from Section 32. It combines multiple assertion types in **one test group**, using 10 minutes of simulated data and 1-minute evaluations.

~~~yaml
rule_files:
  - rules.yml
evaluation_interval: 1m
fuzzy_compare: true
group_eval_order:
  - checkout-slis

tests:
  - name: checkout-promql-labels-values-and-alert
    interval: 1m
    input_series:
      - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="a",code="200"}'
        values: '0+60x10'
      - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="a",code="500"}'
        values: '0+30x10'
      - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="b",code="200"}'
        values: '0+120x10'
      - series: 'http_requests_total{job="api",service="checkout",method="GET",instance="b",code="500"}'
        values: '0+30x10'

      - series: 'http_request_duration_seconds_sum{service="checkout",instance="a"}'
        values: '0+18x10'
      - series: 'http_request_duration_seconds_count{service="checkout",instance="a"}'
        values: '0+90x10'
      - series: 'http_request_duration_seconds_sum{service="checkout",instance="b"}'
        values: '0+72x10'
      - series: 'http_request_duration_seconds_count{service="checkout",instance="b"}'
        values: '0+150x10'

      - series: 'up{job="scrape",instance="a"}'
        values: '1x10'
      - series: 'up{job="scrape",instance="b"}'
        values: '0x10'

      - series: 'kube_pod_status_phase{namespace="prod",pod="worker-a",phase="Running"}'
        values: '1x10'
      - series: 'kube_pod_status_phase{namespace="prod",pod="worker-b",phase="Running"}'
        values: '0x10'

      - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-a",container="api",instance="node-a"}'
        values: '0.5x10'
      - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-a",container="sidecar",instance="node-a"}'
        values: '0.1x10'
      - series: 'container_cpu_usage_cores{namespace="prod",pod="checkout-b",container="api",instance="node-b"}'
        values: '0.25x10'
      - series: 'kube_pod_labels{namespace="prod",pod="checkout-a",label_team="payments"}'
        values: '1x10'
      - series: 'kube_pod_labels{namespace="prod",pod="checkout-b",label_team="payments"}'
        values: '1x10'

    promql_expr_test:
      - expr: 'sum by (service, method) (rate(http_requests_total{job="api"}[5m]))'
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout",method="GET"}'
            value: 4

      - expr: 'service:http_requests:rate5m'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_requests:rate5m{service="checkout"}'
            value: 4

      - expr: 'service:http_errors:ratio5m'
        eval_time: 10m
        exp_samples:
          - labels: 'service:http_errors:ratio5m{service="checkout"}'
            value: 0.25

      - expr: |
          sum by (service) (
            rate(http_request_duration_seconds_sum[5m])
          )
          /
          sum by (service) (
            rate(http_request_duration_seconds_count[5m])
          )
        eval_time: 10m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 0.375

      - expr: 'up{job="scrape"} == bool 1'
        eval_time: 10m
        exp_samples:
          - labels: '{job="scrape",instance="a"}'
            value: 1
          - labels: '{job="scrape",instance="b"}'
            value: 0

      - expr: 'sum by(namespace)(kube_pod_status_phase{phase="Running"} == 1)'
        eval_time: 10m
        exp_samples:
          - labels: '{namespace="prod"}'
            value: 1

      - expr: |
          container_cpu_usage_cores
            * on(namespace,pod) group_left(label_team)
          kube_pod_labels
        eval_time: 10m
        exp_samples:
          - labels: '{namespace="prod",pod="checkout-a",container="api",instance="node-a",label_team="payments"}'
            value: 0.5
          - labels: '{namespace="prod",pod="checkout-a",container="sidecar",instance="node-a",label_team="payments"}'
            value: 0.1
          - labels: '{namespace="prod",pod="checkout-b",container="api",instance="node-b",label_team="payments"}'
            value: 0.25

      - expr: 'up{job="nonexistent"}'
        eval_time: 10m
        exp_samples: []

    alert_rule_test:
      # Alert ratio is high yet has not reached 2m for firing.
      - eval_time: 2m
        alertname: CheckoutErrorRatioHigh
        exp_alerts: []

      # After several evaluation intervals, for: 2m is satisfied.
      - eval_time: 10m
        alertname: CheckoutErrorRatioHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
              team: checkout
            exp_annotations:
              summary: "High 5xx ratio for checkout"
~~~

**Design expectation:** `promtool test rules test.yml` PASSes on versions supporting this schema, provided both YAML files are copied verbatim without adding extra tests/rules. This is **an example for learners to run**, not a claim of execution against the user's Prometheus. If the engine reports discrepancies due to version, inspect the diff and check release semantics rather than editing expectations to "green" without understanding why.

## 34. Running the Example and Reading Output

~~~bash
# Inside the SANDBOX DIRECTORY containing rules.yml and test.yml:
promtool --version
promtool check rules rules.yml
promtool test rules test.yml

# Flags below exist in newer releases; check --help first:
promtool test rules --help
promtool test rules --debug test.yml
~~~

Expected sample output:

~~~text
Unit Testing:  test.yml
  SUCCESS
~~~

On failure, read the full diff:

~~~text
exp: expected samples / alerts (labels + values)
got: actual samples / alerts
~~~

**Do not look only for numeric mismatches.** If `got` is missing `service` or adds `instance`, that is a regression even when `value` matches. With `--diff` (experimental in some releases), focus on labelset, series count, and timestamp changes; archive artifacts in CI.

## 35. Why Does an Alert Test Need Both a Pending Point and a Firing Point?

`CheckoutErrorRatioHigh` has:

~~~yaml
expr: '(service:http_errors:ratio5m > 0.20) and on(service) (service:http_requests:rate5m > 1)'
for: 2m
~~~

In the fixtures, ratio is `0.25` and traffic is `4 req/s`, so the condition is true once `rate[5m]` has enough samples. Yet **Prometheus does not fire immediately**: it stays pending for `for: 2m`.

| Eval time | Meaning | What `alert_rule_test` should expect |
|---|---|---|
| `0m` | Counter has only one sample; `rate` produces no valid result yet | Not firing |
| `2m` | Condition is true yet pending duration not yet elapsed | `exp_alerts: []` |
| `5m` | Exceeded `for` across evaluation intervals | Firing |
| `10m` | Condition remains true and alert continues firing | Exact expanded labels/annotations |

In `alert_rule_test`, `exp_alerts` describes **firing alerts**, not pending ones; a pending alert will not appear in the expected list. Include at least one test when the condition is **false**, one pending test, and one firing test to verify temporal semantics.

## 36. Using `external_labels` and `external_url` in Alert Template Tests

Some templates reference Prometheus variables:

~~~text
{{ $labels.service }}
{{ $externalLabels.cluster }}
{{ $externalURL }}
~~~

Per unit testing docs, a test group can declare:

~~~yaml
tests:
  - name: alert-template-environment
    interval: 1m
    external_labels:
      cluster: staging
    external_url: "https://prometheus.example.internal"
    input_series:
      - series: 'up{job="api",instance="a"}'
        values: '0x10'
    alert_rule_test: []
~~~

If alert annotations use these fields, `exp_annotations` must match the **exact rendered string**. Avoid treating `externalLabels` as if they are automatically attached to raw local TSDB series; external labels belong to the outbound/alert-templating context. `external_labels` in a test group mainly simulates template context, while PromQL labelsets must be asserted independently.

## 37. Testing Zero Traffic and Empty Denominators

An error-ratio SLI:

~~~promql
sum by(service) (rate(http_requests_total{code=~"5.."}[5m]))
/
sum by(service) (rate(http_requests_total[5m]))
~~~

At zero traffic, several things can happen:

- **No series** exist at all (no exporter/object yet, no data).
- Counter series exist yet **do not increment**; denominator = 0, producing `0/0` as `NaN`, not a 0% ratio.
- Historical samples exist, yet now stale/missing.
- Denominator exists from one job while numerator is absent; division vector matching returns empty.

An SLO design should include a **volume gate** and independent availability checks, e.g.:

~~~promql
(
  sum by(service) (rate(http_requests_total{code=~"5.."}[5m]))
  /
  sum by(service) (rate(http_requests_total[5m]))
)
and on(service)
(
  sum by(service) (rate(http_requests_total[5m])) > 1
)
~~~

**Never default `No data` or `NaN` to 0% errors**, because a downed service serving zero requests would look completely healthy on dashboards. Add fixtures with zero traffic and expectations aligned with your system's **business policy**.

## 38. Float Tolerance: `fuzzy_compare` Does Not Mean "Skip Checking Values"

`value: 0.375` has an exact binary representation; other ratios like `1/3` do not. `fuzzy_compare: true` is documented to ignore tiny differences in the last bits of the mantissa.

It must **not** accept errors like:

~~~text
Expected 0.25 ; Got 0.2666667   → Business FAILURE
Expected 4.00 ; Got 8.00        → Duplicate FAILURE
Expected labels service ; Got instance → Label contract FAILURE
~~~

If expected numbers diverge significantly due to `rate()` extrapolation or histogram interpolation, fix the fixture/formula to match the real engine rather than loosening tolerances to hide logic bugs.

## 39. Testing `histogram_quantile` with Cumulative Buckets

Isolate a **standalone** histogram fixture from the earlier duration sum/count fixture. Two instances `a` and `b` share identical classic histogram bucket boundaries `0.1`, `0.5`, `1`, and `+Inf`:

~~~yaml
input_series:
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="a",le="0.1"}'
    values: '0x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="a",le="0.5"}'
    values: '0+90x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="a",le="1"}'
    values: '0+90x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="a",le="+Inf"}'
    values: '0+90x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="b",le="0.1"}'
    values: '0x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="b",le="0.5"}'
    values: '0x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="b",le="1"}'
    values: '0+150x10'
  - series: 'rpc_latency_seconds_bucket{service="checkout",instance="b",le="+Inf"}'
    values: '0+150x10'
~~~

Results of `rate(...[5m])` at `10m`:

| `le` | a buckets/s (cumulative) | b buckets/s (cumulative) | Global buckets/s |
|---|---:|---:|---:|
| 0.1 | 0 | 0 | 0 |
| 0.5 | 1.5 | 0 | 1.5 |
| 1 | 1.5 | 2.5 | 4 |
| +Inf | 1.5 | 2.5 | 4 |

Global p95:

~~~text
quantile rank = 0.95 × 4 = 3.8 observations/s
previous cumulative bucket (le=0.5) = 1.5
current cumulative bucket  (le=1.0) = 4.0

p95 ≈ 0.5 + ((3.8 - 1.5) / (4.0 - 1.5)) × (1.0 - 0.5)
    = 0.5 + (2.3/2.5) × 0.5
    = 0.96 seconds
~~~

PromQL:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(rpc_latency_seconds_bucket[5m])
  )
)
~~~

Expected:

~~~yaml
- expr: |
    histogram_quantile(
      0.95,
      sum by (service, le) (
        rate(rpc_latency_seconds_bucket[5m])
      )
    )
  eval_time: 10m
  exp_samples:
    - labels: '{service="checkout"}'
      value: 0.96
~~~

Crucial point: **`le` must exist in classic histogram quantile input and be preserved in `sum by(service,le)`**, yet it will **not appear in the output** of `histogram_quantile`.

## 40. Why Must You Not Average Per-Instance p95s?

Using the same histogram dataset from Section 39:

~~~text
Instance a p95 ≈ 0.48 s
Instance b p95 ≈ 0.975 s
Avg(per-instance p95) ≈ 0.7275 s   (WRONG for global p95)

Global p95 from summed cumulative buckets = 0.96 s
~~~

The two calculations diverge sharply without **any syntax bug**. If a test only has one instance, `avg(p95)` and global p95 coincide and hide the mistake. Always include at least **two distinct distributions with different request frequencies**.

Wrong:

~~~promql
avg by(service) (
  histogram_quantile(
    0.95,
    sum by(service,instance,le)(rate(rpc_latency_seconds_bucket[5m]))
  )
)
~~~

Correct:

~~~promql
histogram_quantile(
  0.95,
  sum by(service,le) (
    rate(rpc_latency_seconds_bucket[5m])
  )
)
~~~

**Caveat:** histogram bucket data estimates quantiles from cumulative distributions, not exact raw observation p95. Fixtures must have monotonically non-decreasing cumulative bucket counts and `+Inf`. When series from exporters have **differing bucket boundaries**, standardize histogram config before expecting global aggregation to reflect a consistent distribution.

## 41. Native Histogram Tests: Floats and Histograms Are Not Interchangeable

Modern Prometheus versions support **native histogram samples**. In current unit-test format, a native histogram can be described using dedicated notation (schema, count, sum, zero bucket, buckets). This syntax is **version-dependent** and should be checked against the native histogram section of unit-testing docs.

With a native histogram, the expression can be:

~~~promql
histogram_quantile(
  0.95,
  sum by(service) (
    rate(rpc_latency_seconds[5m])
  )
)
~~~

Unlike classic histograms:

- `le` is not needed in `by` for native histograms, because buckets are encoded inside the histogram sample.
- `sum` must handle histogram schema compatibility; mixing floats/native histograms can emit annotations or drop unexpected results.
- A test asserting `value: 0.96` on a classic histogram **does not** mean a native histogram produces the exact same p95; differences in interpolation/schema/bucket layout are normal.
- To verify native histogram output directly, consult `exp_histograms` and native sample syntax in your running `promtool` version rather than forcing a histogram into a plain float.

Regression design: one test checking observation counts via `histogram_count(rate(...))`, one checking mean via `histogram_avg(rate(...))`, one checking quantile, and one testing mixed float/native histogram segments. Never turn on experimental features in production solely to test a lesson.

## 42. Testing Labels When Recording Rules Are Modified

Given the original recording rule:

~~~yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (service) (
      rate(http_requests_total[5m])
    )
~~~

Someone edits it to:

~~~yaml
- record: service:http_requests:rate5m
  expr: |
    sum by (instance) (
      rate(http_requests_total[5m])
    )
~~~

Numeric values still appear, yet the `service` label vanishes. The old oracle:

~~~yaml
- expr: 'service:http_requests:rate5m'
  eval_time: 10m
  exp_samples:
    - labels: 'service:http_requests:rate5m{service="checkout"}'
      value: 4
~~~

will **FAIL** because the new query outputs per-`instance` series such as 1.5 and 2.5. That is the intended behavior of the test: catching a contract change that the PromQL parser cannot catch.

Naming a rule with `:rate5m` is an organizational convention, not an automated guarantee from Prometheus. When consuming a recorded `rate5m`, **do not apply `rate(...[5m])` again** because it is already a Gauge rate, no longer a raw Counter.

## 43. Matrix Testing Across Labels and Cases Instead of Only Happy Paths

| Case group | Input variation | What must be asserted |
|---|---|---|
| Happy path | One service, two instances, both 200/500 | Global rate 4, error ratio 0.25, mean 0.375 |
| Multi-service | Checkout + search | **Two** output series, services not merged |
| Multi-region | Checkout VN + SG | Regional/global labels match contract |
| Multi-container | One Pod with api and sidecar | `group_left` returns both containers |
| KSM duplicate | Two KSM copies for same Pod | Catch RHS duplicate or verified normalization |
| Missing numerator | No 5xx Counter | Empty/0 per policy, never assumed |
| Zero denominator | Counter stays flat | Check NaN/No data and volume gate |
| Counter reset | Series resets mid-window | `rate` reset-aware, non-negative |
| Scrape gap | `_` between samples | Accurate window and extrapolation |
| Stale metric | `stale` after a point | Instant query stops returning invalid sample |
| Partial HA | One replica lost | Dedup/coverage remains accurate, independent replica alert |
| Metric type | Native histogram or float | Query handles sample type properly |
| Label churn | Added `region`, `revision`, `uid` | Aggregation does not leak dynamic labels |
| Time boundary | Eval right at range start/end | Pin PromQL version semantics |
| Alert `for` | Condition true yet duration incomplete | Pending not treated as firing |
| Alert template | Service name/cluster labels | Exact expanded labels/annotations |

A strong suite needs an **intentionally failing test** before fixing regressions; if all tests stay green when `service` is swapped for `instance`, the suite is checking the wrong thing.

## 44. CI: Running Lint, PromQL Tests, and Protecting Contracts Before Merge

Example CI job running on a sandbox/build agent with `promtool`:

~~~bash
# No production connection; only reads checked-out files in CI.
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

Pipeline logic:

~~~mermaid
flowchart LR
  PR["PR changing rules / PromQL"] --> LINT["promtool check rules"]
  LINT --> TEST["promtool test rules"]
  TEST --> CONTRACT["Review exp_samples: labels + values + absence"]
  CONTRACT --> CANARY["Staging canary: runtime labels/targets"]
  CANARY --> APPROVE["Review & merge"]
~~~

**Recommended mandatory rules:**

1. Pin the `promtool` version matching production, and archive the version in CI artifacts.
2. Whenever rule files change, the unit test suite for related rules must run.
3. Never allow modifying `exp_samples` merely to match new outputs if the **output contract was not approved by the SLO owner**.
4. When changing `rate` windows, traffic gates, alert `for`, or annotations, update tests for all relevant timestamps.
5. Test output should include diffs and JUnit artifacts when supported by the runner, without leaking secret tokens/sensitive labels into CI logs.
6. Run separate staging/canary checks to catch real job/instance/cluster labels, double scrapes, and rule loading, since fixtures cannot verify runtime sources.

`promtool test rules` runs against an **in-memory fixture TSDB inside the test process**; it does not replace load testing Prometheus under millions of series, query latency, TSDB storage pressure, or HA dedup integration.

## 45. Intentional Failing Tests: Verifying the Suite Catches Bugs

In a **sandbox copy** of `rules.yml`, try one of these mutations:

~~~text
A. Change by(service) to by(instance)
B. Change code=~"5.." to code="200"
C. Change error threshold 0.20 to 0.30
D. Change alert for: 2m to for: 0m
E. Remove group_left(label_team) or change the join key
F. Use avg(rate(_sum)/rate(_count)) instead of weighted mean
~~~

Expected regression behavior:

- A → recorded labels/value test FAILS.
- B → expected ratio 0.25 becomes 0.75 (success/total) → FAILS.
- C → alert expected to fire stops firing → FAILS.
- D → test at pending tick `2m` may flip to firing → FAILS.
- E → join loses labels or hits matching error in the relevant test → FAILS.
- F → weighted mean 0.375 becomes 0.34 → FAILS.

If the suite fails to catch a mutation, add **fixtures and expected assertions** rather than adding more happy-path queries whose values coincide by chance.

## 46. Case Study A — Right Number Yet `team` Label Vanished

A recording rule:

~~~promql
sum without(instance, pod) (rate(http_requests_total[5m]))
~~~

previously kept `team` because instrumentation emitted it. After a refactor, a relabeling layer stripped `team` at scrape time, while the rule still returned the right total traffic. Alertmanager routes by `team`, so every alert fell into the default receiver.

**What tests must catch:** expected labels containing `team="payments"` when required by contract. If `team` is a business label pulled from KSM metadata, build a proper join/recording pipeline and test mapping uniqueness.

**Blind spot:** a unit test whose input still includes `team` will not notice that production relabeling stripped it. Combine **integration tests checking raw labels** with unit tests for end-to-end protection.

## 47. Case Study B — Duplicate Scrape Job Doubles 5xx Totals

A team adds scrape job `api-v2` alongside `api-v1`, scraping the same endpoint exposing `http_requests_total`. Dashboard:

~~~promql
sum(rate(http_requests_total[5m]))
~~~

suddenly jumps from 4 to 8 req/s with no application traffic change. Error ratio `sum(errors)/sum(all)` stays 25%, so a test **checking only the ratio** still PASSes.

### Verification Plan

1. Assert both total request rate and error rate, not just the ratio.
2. At runtime, inspect `count by(job)` and target URLs/metrics paths.
3. Define a single authoritative source selector or resolve duplicate scraping in config.
4. Include `job` and `replica` labels in tests to distinguish two sources; never run `sum without(job)` to hide the symptom since `sum` still adds both.

**Lesson:** a plausible ratio does not guarantee the numerator and denominator components are accurate.

## 48. Case Study C — `bool` Causes Dashboard to Count Unready Pods as Healthy

A query:

~~~promql
count by(namespace) (kube_pod_status_ready{condition="true"} == bool 1)
~~~

when the gauge has both 0 and 1, `== bool 1` **retains both series** with values 1 and 0 respectively. `count` then counts all **present series**, not just samples equal to 1, over-reporting Ready Pods.

Correct for Ready count:

~~~promql
sum by(namespace) (
  kube_pod_status_ready{condition="true"} == 1
)
~~~

Tests must include at least one `Ready=0` Pod, then assert the output. A test where all Pods are Ready cannot catch this bug.

## 49. Case Study D — Stale Series Disguised as Zero Traffic

A dashboard uses `sum(rate(http_requests_total[5m])) or vector(0)` to always display a number. When Prometheus loses connectivity to the exporter, the Counter vanishes and the panel keeps drawing `0` — operations assumes zero customers are calling the service.

**Tests need two separate cases**:

1. Exporter UP, Counter series present, actual rate is 0.
2. Exporter lost, metric absent/stale, expected **No data or an independent error signal**.

Never share one `value: 0` oracle for both. You can create `up == 0` and `absent_over_time` alerts per expected targets, rather than turning missing-monitoring handling into a naive `or vector(0)`.

## 50. Lab A — Create Two Files and Run a Test Suite in Sandbox

**Objective:** test PromQL expressions without running a Prometheus Server or reading production TSDB. Requires a learning environment with `promtool` and permission for **the learner's own files**.

1. Create a separate sandbox directory, e.g., `promql-tests/`. Never copy secrets or production TSDB.
2. Copy the complete `rules.yml` block from Section 32 into `rules.yml`.
3. Copy the complete `test.yml` block from Section 33 into `test.yml`.
4. Run in sequence:

~~~bash
promtool --version
promtool check rules rules.yml
promtool test rules test.yml
~~~

5. Confirm `promtool` prints SUCCESS; if FAILED, classify YAML/schema, expression parser, expected labels, or expected values errors.
6. Compare the oracle tables in Sections 6–7 against run results.

**Deliverable output:**

~~~text
promtool version: ...
check rules: PASS/FAIL
test rules: PASS/FAIL
Matched expected samples:
  service:http_requests:rate5m{service="checkout"} = 4
  service:http_errors:ratio5m{service="checkout"} = 0.25
  weighted mean{service="checkout"} = 0.375
Alert:
  at 2m = not firing
  at 10m = firing with service=checkout, severity=warning, team=checkout
~~~

**Lab A PASS:** explain each expected sample **by formula and labels**, not merely screenshotting terminal "SUCCESS."

## 51. Lab B — Testing `group_left` and Duplicate KSM

### Part 1 — One RHS per Pod

Use the fixture with 3 container CPU series + 2 `kube_pod_labels` series from Section 11. Run expression:

~~~promql
container_cpu_usage_cores
  * on(namespace,pod) group_left(label_team)
kube_pod_labels
~~~

Expected exact three outputs:

~~~text
checkout-a/api:     0.5 core, label_team="payments"
checkout-a/sidecar: 0.1 core, label_team="payments"
checkout-b/api:     0.25 core, label_team="payments"
~~~

### Part 2 — Creating Duplicate KSM Data in Sandbox

Add an input series with the **same namespace/pod** yet differing `instance="ksm-b"`, and add `instance="ksm-a"` to the existing RHS. The query will error on duplicate matching keys.

Do not abuse `group_left` to mask it; check:

~~~promql
count by(namespace,pod) (kube_pod_labels) > 1
~~~

Then define a policy picking one authoritative source or deduplicating logical KSM per Pod, and verify post-join labels remain unchanged. For cases expecting a query error, run an integration assertion against the query API or an error-asserting runner; never put `exp_samples: []` to pretend an errored query is a valid empty vector.

**Lab B PASS:** distinguish multiple containers on the left from multiple KSM copies on the right, and explain `group_left`'s uniqueness requirement.

## 52. Lab C — Designing a Classic Histogram p95 Test

In a **separate** test group with `interval: 1m`, use the eight `rpc_latency_seconds_bucket` series from Section 39. Add:

~~~yaml
promql_expr_test:
  - expr: |
      histogram_quantile(
        0.95,
        sum by(service,le)(rate(rpc_latency_seconds_bucket[5m]))
      )
    eval_time: 10m
    exp_samples:
      - labels: '{service="checkout"}'
        value: 0.96
~~~

**Hand-explanation requirements:**

1. Why are classic histogram buckets **cumulative**?
2. Why must `sum by(service,le)` retain `le`?
3. Why does the quantile output have no `le` label?
4. Why is global p95 around 0.96 s while the average of individual p95s is only 0.7275 s?
5. If instance b uses different buckets from a, what must be checked prior to aggregation?
6. If a duplicate HA series exists, how can p95/counts be affected?

**Lab C PASS:** compute bucket aggregation accurately, recognize quantile interpolation as an estimate, and avoid mixing histograms with scalar averages.

## 53. Lab D — Mutation Testing Recording/Alerting Rules

In a sandbox copy of both files from Sections 32–33:

1. Run the unmodified suite for a baseline.
2. **In sandbox only**, change `sum by(service)` of `service:http_requests:rate5m` to `sum by(instance)`.
3. Re-run `promtool test rules test.yml`.
4. Record the expected/actual diff in **labels** and values.
5. Restore the rule and confirm PASS.
6. Change alert threshold `0.20` to `0.30` and run the test. Now the fixture's 0.25 error ratio no longer exceeds the threshold, so `alert_rule_test` at 10m must FAIL expecting firing.
7. Restore the rule once more.

### Report

| Mutation | What did the test catch? |
|---|---|
| `by(service)` → `by(instance)` | Lost `service` label, wrong cardinality/value |
| Alert `>0.20` → `>0.30` | Missing expected firing alert |
| Add duplicate scrape to fixture | Total request rate no longer 4 |

**Lab D PASS:** prove tests catch at least one label change and one alert behavior change, without adjusting the oracle to stay green.

## 54. Lab E — Regression Test When Adding the `region` Label

Create another test group where two sources have:

~~~yaml
input_series:
  - series: 'http_requests_total{service="checkout",method="GET",region="vn",instance="a"}'
    values: '0+60x10'
  - series: 'http_requests_total{service="checkout",method="GET",region="sg",instance="b"}'
    values: '0+120x10'
~~~

Two different contracts:

**Global per service:**

~~~promql
sum by(service,method) (rate(http_requests_total[5m]))
~~~

Expected:

~~~text
{service="checkout",method="GET"} = 3 req/s
~~~

**Regional per service:**

~~~promql
sum by(service,method,region) (rate(http_requests_total[5m]))
~~~

Expected:

~~~text
{service="checkout",method="GET",region="vn"} = 1 req/s
{service="checkout",method="GET",region="sg"} = 2 req/s
~~~

If using `sum without(instance)`, `region` is retained and the **global contract FAILS**. If a regional contract is desired, `region` must be intentionally documented in names/metadata/consumer expectations rather than appearing unexpectedly.

**Lab E PASS:** tests confirm exact series counts, labels, and values for both global and regional aggregations.

## 55. Self-Assessment Questions with Answers

**1. Why is checking only the value of a PromQL query insufficient?**

**Answer:** output also carries **labels, series count, metric name, timestamp, and sample type**. A right value missing `service` can break alert routing.

**2. Which official tool tests PromQL with fixture samples and expected outputs?**

**Answer:** `promtool test rules test.yml`, using `promql_expr_test` and `exp_samples`.

**3. Is `promtool check rules` equivalent to `promtool test rules`?**

**Answer:** no. `check rules` validates structural/parser correctness, whereas `test rules` executes against fixtures and checks expected outputs.

**4. How many samples does `0+60x10` produce?**

**Answer:** **11**: 0,60,120,...,600. `x10` adds ten steps **after the initial sample**.

**5. With `interval: 1m`, what is the approximate `rate` of a Counter increasing by 60 per minute?**

**Answer:** **1/second** once the window has enough samples, no resets, and matching time semantics.

**6. What is the total traffic in the two-instance fixture in Section 11?**

**Answer:** **4 requests/s** = 1 + 0.5 + 2 + 0.5.

**7. What is the 5xx rate in the same fixture?**

**Answer:** **1 request/s** = 0.5 + 0.5.

**8. What is the fixture's global 5xx ratio?**

**Answer:** **0.25 (25%)** because 1 error/s divided by 4 requests/s.

**9. Does the simple average of the two per-instance error ratios equal the global ratio?**

**Answer:** no; in the fixture that yields roughly **26.67%**, while the true value is **25%** because it must be traffic-weighted.

**10. What is the global mean latency of the duration sum/count fixture?**

**Answer:** **0.375 seconds** = (18+72)/(90+150) = 90/240.

**11. Why is `avg(0.2,0.48)=0.34` not the service-wide mean latency?**

**Answer:** the two instances have different **90 and 150 observations/min**; you must divide total duration sum by total count.

**12. Which labels does `sum by(service,method)` retain?**

**Answer:** retains `service` and `method`, dropping other labels from the aggregated output.

**13. Is `sum without(instance,job,code)` always equivalent to `sum by(service,method)`?**

**Answer:** no. When input gains a new label such as `region`, `without` **keeps `region`**, changing the output contract.

**14. Does `up == 1` return series with `value=0`?**

**Answer:** no; it is a filter without `bool`, so value-0 series are dropped.

**15. What does `up == bool 1` return for a present series with `value=0`?**

**Answer:** an output sample with **value=0**, preserving labels (the metric name is dropped per `bool` semantics).

**16. Does `up{job="missing"} == bool 1` fabricate 0?**

**Answer:** no. Empty input → **empty vector** output, emitting no value-0 sample.

**17. In test YAML, how do you assert an empty expected output?**

**Answer:** use `exp_samples: []`.

**18. What output can `absent(up{job="missing"})` produce?**

**Answer:** one sample with value 1 and labels inferred from equality matchers, such as `{job="missing"}`.

**19. How do `_` and `stale` differ in `input_series`?**

**Answer:** `_` is a missing sample at one slot; `stale` is a staleness marker, stopping instant selectors after that point from reusing the old sample as usual.

**20. Why pin the PromQL version when testing near window boundaries?**

**Answer:** Prometheus v3 uses **left-open, right-closed** range/lookback selection, affecting samples right at the boundary compared to older versions.

**21. Why apply `rate` to Counters before `sum`?**

**Answer:** Counter resets occur per series; summing raw Counters first can corrupt totals when one instance resets.

**22. Is `increase` on an integer Counter always an integer?**

**Answer:** no. Extrapolation in `increase` can produce decimals.

**23. What is `group_left(label_team)` doing in the join example?**

**Answer:** allows multiple left-hand container series to match one right-hand Pod series while copying `label_team` from RHS.

**24. Can the default `instance` label join KSM with container metrics?**

**Answer:** no. `instance` is typically a distinct scrape endpoint, not a shared Pod identity.

**25. What happens if two KSM replicas share the same `namespace/pod` key on RHS?**

**Answer:** triggers a **many-to-many/multiple matches error**. Ensure RHS uniqueness on the join key rather than trying to use `group_left` as a workaround.

**26. Is `max by(namespace,pod,label_team)` always an accurate KSM dedup?**

**Answer:** no; it can mask duplicates or leave multiple RHS entries if `label_team` conflicts. Verify the source and logical uniqueness.

**27. After `sum by(service)`, is the metric name still `http_requests_total`?**

**Answer:** no. Aggregate outputs normally drop `__name__`.

**28. How does recording rule `record: service:http_requests:rate5m` differ from a raw aggregation expression?**

**Answer:** it assigns a **new metric name** `service:http_requests:rate5m` to the stored series, alongside the expression's labels.

**29. Should you apply `rate()` again on a recorded `:rate5m` metric?**

**Answer:** no, because the recorded rate is already a rate/gauge, no longer a raw Counter.

**30. Does `alert_rule_test` use `exp_alerts` to check pending or firing?**

**Answer:** **firing**. Pending alerts do not appear in the expected list.

**31. With `for: 2m`, why might a test at `2m` expect `exp_alerts: []`?**

**Answer:** the condition only started matching once the Counter had enough samples, so it has not been pending for two full minutes yet; testing at `10m` asserts firing.

**32. What must be asserted in alert tests besides `alertname`?**

**Answer:** full `exp_labels` such as `service,severity,team` and `exp_annotations` after template expansion.

**33. What does `group_eval_order` help with?**

**Answer:** defines evaluation order for dependent groups in tests; avoid relying on implicit scheduling across multiple groups.

**34. What must be aggregated first for a service-wide classic histogram p95?**

**Answer:** `sum by(service,le)(rate(metric_bucket[W]))`, followed by `histogram_quantile`, retaining `le` during bucket aggregation.

**35. Roughly what is the global p95 in this lesson's histogram fixture?**

**Answer:** **0.96 seconds**, interpolated from global cumulative buckets; not the average of per-instance p95s.

**36. Do native histograms always carry an `le` label like classic histograms?**

**Answer:** no. Native histograms store distribution inside the sample; PromQL aggregation/quantiles have their own semantics and feature support.

**37. Should `fuzzy_compare: true` accept ratio 0.2667 instead of 0.25?**

**Answer:** no; it only relaxes tiny float differences at the last bits, not logic bugs.

**38. Why can a ratio test PASS even when all request counts are doubled?**

**Answer:** if both numerator and denominator double due to duplicate scraping, the ratio remains unchanged; assert counts and data sources as well.

**39. What is the goal of mutation testing?**

**Answer:** intentionally altering a rule in a sandbox to prove the suite **actually catches regressions** in labels, values, or alert behavior.

**40. What makes a PromQL test suite ready to merge?**

**Answer:** diverse fixtures, explicit expected labelsets/values/empty results, both pending/firing alert tests, pinned `promtool` version, passing CI, and canary verification of runtime labels/duplicate sources/No data.

## 56. Diagnostic Runbook When `promtool test rules` FAILS

### Step 1 — Separate Parser/Schema Errors from Assertion Failures

| Message | Root-cause group | Action |
|---|---|---|
| YAML unmarshal / field not found | Broken test schema or old `promtool` release | Check indentation/fields/version docs |
| Parse error in expr | Bad PromQL syntax | Check parentheses, range selectors, `bool`/`on`/`group_left` |
| Duplicate series input | Two input series share metric + labelset in same fixture | Check labels and fixture definitions |
| Expected 1 sample, got 0 | No data, selector/matching/time window | Check label matchers, `eval_time`, staleness |
| Expected 1, got 2 samples | Aggregation retained extra label / duplicate | Check `by/without`, `job/replica/source` |
| Values differ | Formula/unit/reset/extrapolation | Recalculate Counter growth, rate, sum/count |
| Labels differ | Label contract changed | Compare metric name, group labels, `on/ignoring` |
| Many-to-many matching error | Non-unique RHS or join key | Check `count by(join keys)`, source duplication |
| Alert not firing | Expression false or `for` not yet elapsed | Check rule eval timeline, traffic gate |
| Alert labels/annotations wrong | Rule labels/templates differ from expected | Check expanded templates and external labels |
| CI PASSes yet production differs | Real data/labels differ from fixture | Canary Targets API, endpoint metrics, HA dedup |

### Step 2 — Print the Oracle Before Editing the Expression

~~~text
Business question:
Expected metric name:
Expected labelset (exact keys/values):
Expected value and unit:
Expected series count:
Expected empty / zero behavior:
Expected evaluation time & window:
Engine/promtool version:
~~~

If output legitimately changed due to a new requirement, update the **business contract first**, then update fixtures/expected outputs after review. Never change expected from `0.25` to `0.2667` just because a test turned red and skip fixing a weighted-ratio bug.

### Step 3 — Check Each Sub-Expression Separately

For error ratio, check each piece:

~~~promql
sum by(service)(rate(http_requests_total{code=~"5.."}[5m]))
sum by(service)(rate(http_requests_total[5m]))
~~~

For latency, check `_sum` and `_count` separately; for histograms check buckets by `le`; for joins check `count by(namespace,pod)` on RHS. Only once sub-expressions match should you verify final operator labels and logic.

### Step 4 — Audit Timestamps and Staleness

Verify `input_series.values` has enough samples, `interval` matches assumptions, `eval_time` does not exceed the fixture, and whether your Prometheus version has differing range-boundary semantics. For alerts with `for`, draw a per-tick evaluation timeline to pinpoint when pending starts.

### Step 5 — Confirm via Canary, Never Query Production to Patch Your Oracle

If unit tests PASS while production dashboards look wrong, check the **source of truth**: exporter labels, jobs, duplicate scrapes, KSM/cluster identities, metric relabeling, recording rule load order, and remote query dedup. Never copy production credentials or TSDBs into unit test logs. If real data analysis is mandatory, use a controlled/redacted dataset under security policy.

## 57. Acceptance Checklist Before Merging PromQL or Rules

| Group | Condition to prove |
|---|---|
| **Business** | Does the expression answer a clear question: error ratio, latency, availability, capacity...? |
| Business | Is the output unit documented: requests/s, seconds, cores, bytes, or ratio? |
| Business | Is there an explicit policy for zero traffic and No data, not silently coercing to healthy 0? |
| **Test input** | Do fixtures include multiple instances with **unequal** traffic? |
| Test input | Do Counters have long enough samples and matching `interval`/`eval_time`? |
| Test input | Are Counter resets, scrape gaps, stale, and missing sources covered when relevant? |
| Test input | Are high/low traffic, false-positive, and boundary conditions included? |
| Test input | Are multiple values/status buckets and 0/1 Pod states covered when relevant? |
| Test input | Are multi-service/region/shard/replica cases included for global SLIs? |
| **Values** | Tested `rate` before `sum`, never aggregating raw Counters before reset handling? |
| Values | Error ratio divides total numerator by total denominator, never averaging per-instance ratios? |
| Values | Mean latency divides sum by count, never averaging per-instance means? |
| Values | Histogram p95 computed from summed cumulative buckets keeping `le`? |
| Values | Numeric assertions stay within justified tolerances without arbitrary loosening? |
| **Labels** | Expected `__name__` specified for recorded metrics or confirmed dropped? |
| Labels | `by` and `without` chosen intentionally without leaking newly added labels? |
| Labels | Expected labelset specifies `service,method,region,namespace,pod,...`? |
| Labels | Vector matching uses right `on/ignoring` keys and `group_left/right` cardinality? |
| Labels | Not joining on `instance` when two sources define `instance` per endpoint? |
| Labels | KSM, HA replicas, and scrape jobs cause no logical duplicates? |
| **Absence** | Tested `exp_samples: []` when query should be empty? |
| Absence | Tested value `0` **distinct** from empty vector? |
| Absence | `bool`, `and`, `or`, `absent` semantics applied accurately? |
| **Alert** | Rule `for` has expected pending and firing times? |
| Alert | Expected `exp_labels`/`exp_annotations` complete and match routing? |
| Alert | Volume gate does not drop valid services or mask No data? |
| **Engine** | `promtool` version pinned and compatible with target Prometheus release? |
| Engine | Regression tests cover v2/v3 range boundaries and native histograms on upgrades? |
| Engine | `group_eval_order`/evaluation intervals explicit if rules depend on one another? |
| **CI** | `promtool check rules` and `promtool test rules` PASS in sandbox? |
| CI | Mutation test catches at least one label bug and one math/alert bug? |
| CI | Reviewers never alter expected values solely to pass tests? |
| **Runtime** | Canary verifies real labels from Targets API/exporters/recording rules? |
| Runtime | Verified no duplicate scrapes, proper HA dedup, missing targets, and permissions? |
| Runtime | Rollback plan and post-rollout monitoring for query latency/cardinality in place? |

**Acceptance is not just `SUCCESS` in a test file.** A suite must protect output meaning, and canaries must verify fixture assumptions align with live labels and metrics.

## 58. Official References and Version Notes

Consult documentation matching the **exact Prometheus/`promtool` version** running in your stack:

- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): schema for `rule_files`, `evaluation_interval`, `fuzzy_compare`, `group_eval_order`, `input_series`, `promql_expr_test`, `exp_samples`, `alert_rule_test`, `exp_labels`, `exp_annotations`, `a+bxn` notation, missing/stale, time controls, and native histograms.
- [Prometheus — Promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool check rules`, `promtool test rules`, flags `--run`, `--debug`, `--diff`, and JUnit output by release.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): data types, instant/range vectors, time selection, lookback, labels, sample types, query semantics.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregations `by/without`, comparison `bool`, vector matching `on/ignoring/group_left/group_right`, set operators, and metric name behavior.
- [Prometheus — Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `absent`, `absent_over_time`, histogram functions, Counter resets, and extrapolation.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recording metric names, group intervals, deployment conventions, and evaluation ordering.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert state, `for`, `keep_firing_for`, labels/annotations, templates, and firing semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant `/api/v1/query`, range `/api/v1/query_range`, warnings, series, and labels.
- [Prometheus — v3 Migration Guide](https://prometheus.io/docs/prometheus/latest/migration/): left-open range selectors/lookback, regex changes from v2, and boundary test impacts.
- [Prometheus — Histograms and Summaries](https://prometheus.io/docs/practices/histograms/): cumulative buckets, quantile aggregation, and Summary differences.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): native histogram data model, schemas, interpolation, mixed float/histogram caveats.
- [Prometheus — Testing alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): alert test fixtures, expanded labels/annotations, expected firing vs non-firing.

**Exact Scope Limits:** the sample `rules.yml` and `test.yml` were authored against the official documentation schema, whereas executing `promtool` on a specific Prometheus build is a **hands-on step for learners in a sandbox**. While authoring this lesson, no test files were created outside the two assigned files, no production Prometheus was run, no live rules were changed, and no STEP 6 technical Content QA pass was performed.

## 59. Conclusion

A valid PromQL expression does more than return the right number. It must preserve the **exact labelset, metric name, series count, unit, sample type, and missing-data semantics**. `promtool test rules` lets you feed synthetic input series into the engine and declare oracles via `promql_expr_test` / `exp_samples`, or verify firing states along with labels/annotations via `alert_rule_test`.

Mathematical rules must be encoded as regression tests: **`rate` Counters before `sum`**, global error ratio via **sum of error rates divided by sum of request rates**, mean latency from **sum of durations divided by sum of counts**, and classic histogram p95 from **summed bucket rates retaining `le`**. Operators `by/without`, `bool`, `on/ignoring`, and `group_left` must be checked for both labels and cardinality: losing `service`, leaking `region`, or duplicating KSM can corrupt SLOs or alert routing even while dashboards show plausible numbers.

Finally, **zero is not No data**, pending is not firing, and passing a fixture test does not guarantee production labels stay static. Keep fixtures diverse (traffic skew, resets, stale markers, duplicates, regions, Pod states), test across multiple `eval_time` values, pin engine versions, run lint/tests in CI, perform intentional mutations, and run canaries checking real scrapes and labels before rollout. A reliable PromQL test suite acts as an **executable contract** linking SLI designers, Prometheus operators, and on-call responders.
