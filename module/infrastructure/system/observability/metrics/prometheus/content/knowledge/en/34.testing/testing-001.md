# Building Small Input Data with Hand-Calculable Query Results

## 1. Why Should a PromQL Test Start with a Few Easy-to-Estimate Numbers?

In a Prometheus observability system, a PromQL expression can run very fast and return a graph that looks plausible, yet **still be semantically wrong**. For example, to calculate the HTTP error ratio of the `checkout` service, you write:

```promql
sum(rate(http_requests_total{code=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
```

In a real environment with hundreds of Pods, thousands of time series, and multiple counter resets, it is very hard to spot an error if the expression accidentally sums an extra duplicate source, drops a label, or uses the wrong denominator. A highly explainable verification approach is to **create a synthetic dataset small enough to calculate step by step by hand**, then use `promtool test rules` to compare the engine's output against the expected answer.

For example, if we intentionally design:

- Instance `a`: 1 request/s, of which 0.25 request/s is an error.
- Instance `b`: 2 requests/s, of which 0.5 request/s is an error.
- Both remain steady over several minutes, with no counter resets.

Then, without needing Prometheus, we can calculate:

\[
R_{\text{all}}=1+2=3\ \text{requests/s},\qquad
R_{\text{5xx}}=0.25+0.5=0.75\ \text{requests/s}.
\]

The error ratio is:

\[
\frac{R_{\text{5xx}}}{R_{\text{all}}}=\frac{0.75}{3}=0.25=25\%.
\]

If PromQL returns 50%, there is an issue with the expression or the input labels. If the test returns the exact 25%, we only have evidence **for that specific case**; we cannot yet claim that every production case is correct.

This lesson belongs to the **Testing** chapter, titled **"Building Small Input Data with Hand-Calculable Query Results"** of the `OBSERVABILITY_METRICS_PROMETHEUS` module. The module scope covers the metrics/time-series model, scraping, service discovery/relabeling, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality. This topic bridges PromQL knowledge with repeatable testing methodology. There are no additional requirements in `SPECIAL_NOTE`.

### Learning Objectives

After this lesson, learners can:

1. Choose a dataset with only **one or two instances, a few labels, and 5–7 timestamps**.
2. Distinguish between `Gauge`, `Counter`, and classic histogram bucket inputs.
3. Hand-calculate `sum`, `avg`, `count`, `max`, comparison filters, `bool`, `rate`, `increase`, error ratio, and `histogram_quantile` in a simple case.
4. Understand the `__name__` label, `service/instance/code` labels, vector matching, and evaluation timing.
5. Represent samples using the `a+bxN` shorthand syntax of `promtool test rules`.
6. Create a pair of **rules YAML** and **unit test YAML** files with hand-calculable expected values.
7. Test both recording rules and alerts with `for`, including non-firing and firing cases.
8. Design negative cases: missing sample, stale marker, counter reset, extra labels, and division by a zero denominator.
9. Distinguish errors in input data, expressions, expected output, and config/runtime.
10. Understand what unit tests do **not** verify yet: real scraping, service discovery, networking, TSDB I/O, Grafana, and Alertmanager delivery.
11. Build a testing ladder from unit tests to staging integration and production canary.

## 2. Mental Model: Small Input → Hand Calculation → PromQL Result

```mermaid
flowchart LR
    CASE["Testable hypothesis<br/>e.g. checkout error ratio 25%"]
    DATA["Small sample table<br/>7 timestamps, 2 instances"]
    CALC["Hand-calculate rates,<br/>labels, and results"]
    TEST["promtool test rules<br/>expected labels + values"]
    DIFF["Compare actual vs expected"]
    FIX["Fix input / expression<br/>or business rule"]

    CASE --> DATA --> CALC --> TEST --> DIFF
    DIFF -->|"Wrong"| FIX --> DATA
    DIFF -->|"Right"| DONE["Save test to CI"]
```

Principles:

- **One hypothesis per test**: "Total checkout RPS is 3" is easier to verify than "the dashboard looks reasonable."
- **Pick deliberate numbers**: 15, 30, 45, or 60 increments/minute makes converting to requests/s straightforward.
- **Keep the number of labels small**: two instances, two HTTP codes, and one service are enough to practice aggregation.
- **Time must be explicitly specified**: a `rate[2m]` at `t=4m` requires samples belonging to the right window.
- **Expected output must be calculated beforehand**: do not copy Prometheus output into `exp_samples` and call it the ground-truth answer.
- **Create adversarial cases**: after the happy path, introduce missing samples, stale markers, counter resets, and differing labels to uncover false assumptions.
- **Verify labels as well**: two equal sample values with the wrong labels are still a wrong result for a rule/dashboard.

### 2.1. Unit Tests Do Not Run a Real Exporter

`promtool test rules` reads a rule file and a test data file; it builds a synthetic set of time series and evaluates PromQL/rules at the specified points. It does not need to start a Prometheus HTTP server, call the Kubernetes API, or scrape a real application.

Therefore, when the lesson gives the command:

```bash
promtool test rules checkout.test.yml
```

that is an **instruction for learners to run in their own lab**, not confirmation that the worker executed the command. The YAML files shown here are code blocks in the lesson, not newly created files in the repository.

## 3. Standard Dataset Table: Seven Minutes, Two Instances, Two HTTP Codes

Conventions:

- Generate one sample per minute, at `t=0m,1m,\ldots,6m`.
- `service="checkout"` for all HTTP counters.
- `instance="a"` or `instance="b"`.
- `code="200"` is a successful request; `code="500"` is an error.
- Counters increase steadily; there are **no** restarts/resets in the standard test.
- Add a Gauge `queue_depth` and two `up` series to practice other operations.

### 3.1. Counter Values Over Time

| Minute `t` | a — 200 | a — 500 | b — 200 | b — 500 | Total HTTP |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0m | 0 | 0 | 0 | 0 | 0 |
| 1m | 45 | 15 | 90 | 30 | 180 |
| 2m | 90 | 30 | 180 | 60 | 360 |
| 3m | 135 | 45 | 270 | 90 | 540 |
| 4m | 180 | 60 | 360 | 120 | 720 |
| 5m | 225 | 75 | 450 | 150 | 900 |
| 6m | 270 | 90 | 540 | 180 | 1,080 |

**The four counters are cumulative**, not per-minute request counts. At minute 4, the raw counter total is 720 since the start; *requests/s* must be derived from the rate of change, not by dividing `720/4` and calling it RPS without considering units/time.

Each minute:

- Instance a adds `45+15=60` requests → `60/60=1` request/s.
- Instance b adds `90+30=120` requests → `120/60=2` requests/s.
- Entire service adds `180` requests → `180/60=3` requests/s.
- HTTP 500 adds `15+30=45` requests → `45/60=0.75` request/s.

### 3.2. Gauge and Health

| Minute `t` | `queue_depth{instance="a"}` | `queue_depth{instance="b"}` | `up(a)` | `up(b)` |
| ---: | ---: | ---: | ---: | ---: |
| 0m | 2 | 1 | 1 | 1 |
| 1m | 4 | 1 | 1 | 1 |
| 2m | 6 | 2 | 1 | 1 |
| 3m | 8 | 2 | 1 | 1 |
| 4m | 10 | 3 | 1 | 1 |
| 5m | 12 | 3 | 1 | 1 |
| 6m | 14 | 4 | 1 | 1 |

Gauge `queue_depth` is an instantaneous value, not a counter. Do not run `rate(queue_depth[2m])` and call it "requests/s": queue depth fluctuations can rise or fall due to backlog, dequeues, and arrival rates, rather than reflecting a monotonic event counter.

### 3.3. Full Metric Address

Example of a series:

```text
http_requests_total{
  service="checkout",
  instance="a",
  code="500"
}
```

This is **one** time series with samples `0,15,30,45,...`. Important labels for the calculation:

- `service`: groups the two instances into a service-wide result.
- `instance`: distinguishes a and b.
- `code`: selects the errors numerator and all-requests denominator.
- `__name__`: `http_requests_total`, selects the right counter family.

**Do not add `path` or `pod_uid` labels** before needed; extra labels make hand calculations harder without helping explain the core operation.

## 4. Technique for Writing Compact Data with promtool Syntax

Prometheus supports describing synthetic samples as follows:

```yaml
input_series:
  - series: 'http_requests_total{service="checkout",instance="a",code="200"}'
    values: '0+45x6'
```

With `interval: 1m` and default start time 0, the string `0+45x6` has **seven** samples:

```text
t=0m  : 0
t=1m  : 45
t=2m  : 90
t=3m  : 135
t=4m  : 180
t=5m  : 225
t=6m  : 270
```

### 4.1. Shorthand Notation

| `values` | Generated data | Meaning |
| --- | --- | --- |
| `0+45x6` | 0, 45, 90, 135, 180, 225, 270 | 1 initial value + 6 steps |
| `2+2x6` | 2, 4, 6, 8, 10, 12, 14 | Gauge a in this lesson |
| `1x6` | 1,1,1,1,1,1,1 | 7 constant samples of 1 |
| `7` | 7 | Only 1 sample |
| `5 6 7` | 5,6,7 | 3 explicit samples |
| `10-3x2` | 10,7,4 | 1 initial value + 2 decreasing steps |
| `1 _x2 4` | 1,missing,missing,4 | No samples at 2 slots |
| `1 stale 2` | 1, stale marker, 2 | Series marked stale at the second slot |

**Important trap:** `1x6` is **7** samples, not 6. `a+bxN` generates one initial sample plus `N` additional samples.

### 4.2. Missing and Stale Are Not Synonymous

- `_`: no sample at that slot.
- `stale`: explicit stale marker, indicating that the series is no longer present from that timestamp onward for instant selectors until a new sample arrives.

If only a single slot is missing, an instant query may still use the previous sample via lookback. If there is a stale marker, an instant query at or past the stale timestamp will not simply fall back to the old sample in the same way. We will test this separately in later sections.

### 4.3. Why Not Use Real Data Copied from Production?

You can use a real trace to build a regression case, but a production series with 10,000 samples and 20 labels is not a good hand-calculation exercise. First create a **minimal and correct** sample to prove semantics; then add regression cases extracted from minimized/anonymized real bugs.

## 5. Evaluation Time and Range Vector Windows

An expression:

```promql
rate(http_requests_total[2m])
```

at timestamp `t=4m` inspects samples in the interval `(2m,4m]` — **left-open, right-closed**. When taking exact slots t=0..6m with a 1m interval, this range contains the samples at `3m` and `4m`; it **does not include the sample at exactly t=2m**.

Therefore, if counter a/code=200 has:

- `t=3m`: 135.
- `t=4m`: 180.
- Difference: 45 requests in 60 seconds between the two samples.

Prometheus `rate` **extrapolates** the average rate per second based on the present samples and the range duration. With uniform samples and a linear scenario like this lesson, the result is `45/60=0.75` request/s. Do not mistakenly assume a `2m` range must include the exact t=2m sample: the left-open boundary excludes it from the vector.

### 5.1. Easier to Verify with a 3-Minute Window

At t=4m, `rate(http_requests_total[3m])` inspects `(1m,4m]`, which includes t=2m,3m,4m. For a/code=200, the difference from 90 to 180 over 120 seconds → `0.75/s`, and Prometheus extrapolates toward the range boundaries.

Hand-calculation exercises will primarily use **steadily increasing** series, because then `rate` returns the exact slope regardless of whether a 2m or 3m window has fewer samples, provided there are ≥2 samples and no complex resets/missing samples.

### 5.2. Do Not Blindly Divide Last-Minus-First by Window Length

At `t=4m`, there are two samples in `(2m,4m]` spaced 60s apart, not 120s. If you calculate `(180-135)/120=0.375` just because you see `[2m]`, the result will be wrong.

Prometheus `rate` relies on the distance between samples and its extrapolation mechanism, **not** a mechanical subtraction divided by the range length.

### 5.3. `eval_time` in promtool

In the test file:

```yaml
evaluation_interval: 1m
tests:
  - interval: 1m
    input_series:
      - series: 'demo_counter_total'
        values: '0+60x6'
    promql_expr_test:
      - expr: 'rate(demo_counter_total[2m])'
        eval_time: 4m
        exp_samples:
          - labels: '{}'
            value: 1
```

This is an **example about timing**; to test a recording rule, the corresponding rule files still require `rule_files` and a valid rule definition at the top level of the test file. In this example, the value 1 is computed from a counter increasing by 60/min.

**Note:** In a `promql_expr_test` for an expression returning a result without a metric name/labels after `rate`, `labels: '{}'` represents an empty vector sample labelset. If you test `rate(demo_counter_total[2m])` directly, PromQL preserves **series labels** except for the metric name; here the metric has no labels, so the result is `{}`.

## 6. Hand-Calculating Gauge Aggregation at t=4m

For `queue_depth`, at t=4m:

```text
instance=a : 10
instance=b : 3
```

### 6.1. Service Gauge Sum

```promql
sum by(service) (queue_depth{service="checkout"})
```

Result:

```text
{service="checkout"} 13
```

The metric name is typically dropped by aggregation operators. In `promtool` expectations, check the output label `{service="checkout"}`, and do **not** assume `queue_depth` is kept by default.

### 6.2. Gauge Average

```promql
avg by(service) (queue_depth{service="checkout"})
```

Result:

\[
(10+3)/2=6.5
\]

`avg` is the average across the **number of present series**, not by request count or Pods in inventory. If instance b disappears, the average becomes 10 rather than 6.5.

### 6.3. Min/Max

```promql
max by(service) (queue_depth{service="checkout"})
```

Result `10`.

```promql
min by(service) (queue_depth{service="checkout"})
```

Result `3`.

### 6.4. Counting Series

```promql
count by(service) (queue_depth{service="checkout"})
```

Result `2` — there are two **series**, which does not mean there are two items in the queue.

### 6.5. Oracle Table

| Expression | Answer at t=4m | Does output have a metric name? |
| --- | ---: | --- |
| `sum by(service)(queue_depth)` | 13 | No |
| `avg by(service)(queue_depth)` | 6.5 | No |
| `max by(service)(queue_depth)` | 10 | No |
| `min by(service)(queue_depth)` | 3 | No |
| `count by(service)(queue_depth)` | 2 | No |

## 7. Comparison Filters and the bool Operator

This pair of operations is easily misunderstood in dashboards/alerts.

### 7.1. Default Comparison Filters the Vector, Not Returning 0/1 for Every Series

```promql
queue_depth{service="checkout"} > 5
```

At t=4m:

```text
queue_depth{service="checkout",instance="a"} 10
```

Instance b has value 3, which fails the condition → it is **dropped from the vector**, not turned into value 0. Instance a's result remains 10, not 1.

### 7.2. Comparison with bool Returns 0/1

```promql
queue_depth{service="checkout"} > bool 5
```

At t=4m:

```text
{service="checkout",instance="a"} 1
{service="checkout",instance="b"} 0
```

With `bool`, the values are 1/0 for the compared samples; the metric name may be dropped. A series that **does not exist at all** is still not turned into a `0` sample simply because `bool` is used.

### 7.3. Counting Instances Exceeding a Threshold

```promql
sum by(service) (
  queue_depth{service="checkout"} > bool 5
)
```

At t=4m: `1+0=1` instance exceeds the threshold.

Be careful with:

```promql
count(
  queue_depth{service="checkout"} > bool 5
)
```

The result will count **both present series**, including value 0 → `2`, not the number of overloaded instances. To count series meeting the condition, use `count(queue_depth > 5)` (though if no series matches, the result may be empty) or `sum(queue_depth > bool 5)`.

## 8. Hand-Calculating Per-Series Counter Rates

At t=4m:

| Series | t=3m | t=4m | Diff/minute | Rate |
| --- | ---: | ---: | ---: | ---: |
| `a,code=200` | 135 | 180 | 45 | 0.75/s |
| `a,code=500` | 45 | 60 | 15 | 0.25/s |
| `b,code=200` | 270 | 360 | 90 | 1.5/s |
| `b,code=500` | 90 | 120 | 30 | 0.5/s |

### 8.1. Rate per Series

```promql
rate(http_requests_total{service="checkout"}[2m])
```

The result has four series (in the standard dataset) with values `0.75`; `0.25`; `1.5`; `0.5`.

### 8.2. Total RPS Across the Service

```promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[2m])
)
```

Hand calculation:

\[
0.75 + 0.25 + 1.5 + 0.5 = 3\ \text{requests/s}.
\]

### 8.3. Grouping by Instance

```promql
sum by(service, instance) (
  rate(http_requests_total{service="checkout"}[2m])
)
```

Result:

```text
{service="checkout",instance="a"} 1
{service="checkout",instance="b"} 2
```

### 8.4. Rate First, Sum After

`rate` needs to see counter resets of **each individual time series**. Therefore, write:

```promql
sum by(service) (rate(http_requests_total[2m]))
```

Do not replace it with a "sum counter first then rate" form without proving its semantics are valid, because a reset on one instance can be masked by another instance continuing to increase.

### 8.5. Units

`http_requests_total` counts requests. `rate(...[2m])` returns requests/second, **not requests/minute**. To express requests/min, you can multiply by `60` after computing the rate.

## 9. Hand-Calculating Error Ratio — Target 25%

### 9.1. Numerator

```promql
sum by(service) (
  rate(http_requests_total{service="checkout",code=~"5.."}[2m])
)
```

Selects only the two code=500 series:

\[
R_{5xx}=0.25+0.5=0.75\ \text{requests/s}.
\]

### 9.2. Denominator

```promql
sum by(service) (
  rate(http_requests_total{service="checkout"}[2m])
)
```

Sum of both 200 and 500:

\[
R_{\mathrm{all}}=0.75+0.25+1.5+0.5=3.
\]

### 9.3. Ratio

```promql
sum by(service) (
  rate(http_requests_total{service="checkout",code=~"5.."}[2m])
)
/
sum by(service) (
  rate(http_requests_total{service="checkout"}[2m])
)
```

Result:

```text
{service="checkout"} 0.25
```

When displaying a percentage, multiply by `100` to show `25%`; **alert threshold `> 0.2` means greater than 20%**, not 0.2%.

### 9.4. Why Does Label Matching Work in Division?

Both numerator and denominator are aggregated with `sum by(service)`, leaving each side with exactly the `service="checkout"` label, so division with **one-to-one matching** can execute.

If the numerator uses `sum by(service,instance)` while the denominator uses only `sum by(service)`, the two vectors have mismatched label sets; the expression may return **empty** or require `on(...) group_left/right` depending on the cardinality relationship. Do not treat empty as a 0 ratio.

### 9.5. Do Not Average Instance Ratios Without Weighting

Instance a: error ratio `0.25/1=25%`.

Instance b: error ratio `0.5/2=25%`.

In the standard example, both ratios are equal so `avg` is also 25%. However, if workloads differ and ratios differ, `avg(error_ratio_per_instance)` can differ drastically from `sum(error rate)/sum(total rate)`. Create a negative test in the extended section so you do not learn a false rule from the happy path.

## 10. Defining a Complete Oracle, Including Labels

A good expected result must answer all of the following simultaneously:

1. **At what time?** `eval_time: 4m`.
2. **Which expression?** E.g., `sum by(service)(rate(...[2m]))`.
3. **How many vector samples?** One for the checkout service.
4. **Result labels?** `{service="checkout"}`.
5. **Value?** `3`.
6. **Unit?** requests/s.
7. **Why?** Sum of the rates of the four counter series.

Example oracle record:

| Field | Value |
| --- | --- |
| Input | Four counters t=0..6m, interval=1m |
| Query | `sum by(service)(rate(http_requests_total[2m]))` |
| Time | 4m |
| Result labelset | `{service="checkout"}` |
| Result value | 3 |
| Verification | a: 1/s, b: 2/s → 3/s |

If a test only asserts value `3` while leaving incorrect labels, a recording rule may emit the metric with different labels, causing Grafana/alerts not to find it. Therefore **expected labels are part of the answer**.

## 11. Designing the Test Contract Before Writing YAML

Create two files **on the learner's practice machine**:

```text
promql-handcheck/
├── checkout.rules.yml
└── checkout.test.yml
```

These are example lab files; the worker does **not** create them in the repository. The goal is to test both **PromQL expressions** and **recording/alerting rules** using data with an independent oracle.

| Target | Time | Expected |
| --- | --- | --- |
| `sum by(service)(queue_depth)` | 4m | 13 |
| `avg by(service)(queue_depth)` | 4m | 6.5 |
| `sum by(service)(queue_depth > bool 5)` | 4m | 1 |
| HTTP RPS instance a, b | 4m | 1/s, 2/s |
| Service-wide HTTP RPS | 4m | 3/s |
| HTTP 500 RPS | 4m | 0.75/s |
| HTTP error ratio | 4m | 0.25 |
| Alert `for: 2m` | 2m | Not firing yet |
| Alert `for: 2m` | 3m | One firing alert |

### 11.1. Why Do Recording Rules Come Before the Alert?

Recording rules produce metrics `service:http_requests:rate2m` and `service:http_errors:ratio2m`, and the alert reads the ratio metric. Within the **same group**, rules are evaluated in listed order, ensuring the producer has a result before the consumer during that evaluation cycle.

### 11.2. Why Must Unit Tests Assert Labels?

An expression with the right value `3` that produces `{service="checkout",instance="a"}` instead of `{service="checkout"}` is still wrong for a service-wide aggregation goal. Expected labels and metric names carry just as much value as the expected number.

## 12. Complete checkout.rules.yml File

Create `checkout.rules.yml`:

```yaml
groups:
  - name: checkout.rules
    interval: 1m
    rules:
      - record: service:http_requests:rate2m
        expr: |
          sum by(service) (
            rate(http_requests_total[2m])
          )

      - record: service:http_errors:ratio2m
        expr: |
          sum by(service) (
            rate(http_requests_total{code="500"}[2m])
          )
          /
          sum by(service) (
            rate(http_requests_total[2m])
          )

      - alert: CheckoutErrorRatioTooHigh
        expr: service:http_errors:ratio2m > 0.20
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "High 5xx ratio for {{ $labels.service }}"
```

Explanation:

- Group `checkout.rules` runs every `1m`.
- At `t=4m`, the rate recording has value `3/s`.
- The ratio recording has value `0.25` (25%).
- Alert threshold `0.20` means **20%**, not 0.2%.
- The alert must stay true for `2m` before firing.
- The annotation uses Go template `{{ $labels.service }}`, so the expected summary is `High 5xx ratio for checkout`.

Do not place the alert in an independent group and assume it will always evaluate after another recording rules group. If multiple groups are needed, dependencies and group ordering testing must be explicitly controlled.

## 13. Complete checkout.test.yml File

Create `checkout.test.yml` in the same directory:

```yaml
rule_files:
  - checkout.rules.yml

evaluation_interval: 1m
fuzzy_compare: true

tests:
  - name: checkout-small-dataset
    interval: 1m

    input_series:
      - series: 'http_requests_total{service="checkout",instance="a",code="200"}'
        values: '0+45x6'
      - series: 'http_requests_total{service="checkout",instance="a",code="500"}'
        values: '0+15x6'
      - series: 'http_requests_total{service="checkout",instance="b",code="200"}'
        values: '0+90x6'
      - series: 'http_requests_total{service="checkout",instance="b",code="500"}'
        values: '0+30x6'

      - series: 'queue_depth{service="checkout",instance="a"}'
        values: '2+2x6'
      - series: 'queue_depth{service="checkout",instance="b"}'
        values: '1 1 2 2 3 3 4'

      - series: 'up{job="checkout",instance="a"}'
        values: '1x6'
      - series: 'up{job="checkout",instance="b"}'
        values: '1x6'

    promql_expr_test:
      - expr: 'sum by(service) (queue_depth)'
        eval_time: 4m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 13

      - expr: 'avg by(service) (queue_depth)'
        eval_time: 4m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 6.5

      - expr: 'sum by(service) (queue_depth > bool 5)'
        eval_time: 4m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 1

      - expr: 'sum by(service,instance) (rate(http_requests_total[2m]))'
        eval_time: 4m
        exp_samples:
          - labels: '{instance="a",service="checkout"}'
            value: 1
          - labels: '{instance="b",service="checkout"}'
            value: 2

      - expr: 'sum by(service) (rate(http_requests_total{code="500"}[2m]))'
        eval_time: 4m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 0.75

      - expr: 'service:http_requests:rate2m'
        eval_time: 4m
        exp_samples:
          - labels: 'service:http_requests:rate2m{service="checkout"}'
            value: 3

      - expr: 'service:http_errors:ratio2m'
        eval_time: 4m
        exp_samples:
          - labels: 'service:http_errors:ratio2m{service="checkout"}'
            value: 0.25

    alert_rule_test:
      - eval_time: 2m
        alertname: CheckoutErrorRatioTooHigh
        exp_alerts: []

      - eval_time: 3m
        alertname: CheckoutErrorRatioTooHigh
        exp_alerts:
          - exp_labels:
              service: checkout
              severity: warning
            exp_annotations:
              summary: "High 5xx ratio for checkout"
```

### 13.1. Important Syntax

- `rule_files` at the **top level** of the test file points to rules YAML.
- `evaluation_interval` at the top level controls rule evaluation cadence, while `tests[].interval` controls the spacing of input samples.
- `promql_expr_test` has `expr`, `eval_time`, and `exp_samples` containing both `labels` and `value`.
- `alert_rule_test` has `alertname`, `eval_time`, `exp_alerts`, and expected labels/annotations.
- `exp_alerts: []` means **no firing alerts are expected** at that timestamp.
- `fuzzy_compare: true` only allows **very small** floating-point rounding tolerances; it does not ignore a difference between 3 and 4.

### 13.2. Why Is `up` Included in the Data?

The two `up` series help add health/absent tests in the extension section. They do not change the RPS calculations because the expressions only select `http_requests_total` or `queue_depth`.

### 13.3. How to Run

From the directory containing both files:

```bash
promtool check rules checkout.rules.yml
promtool test rules checkout.test.yml
```

These are **instructions for learners**, not a lab already executed by the worker. If using an older binary that does not support a newer test field, check the version/docs of that specific `promtool`.

## 14. Hand-Calculating Each Expected Value for Verification

At `t=4m`:

| Item | Hand calculation | Expected |
| --- | --- | ---: |
| Queue sum | `10+3` | 13 |
| Queue avg | `(10+3)/2` | 6.5 |
| Queues exceeding 5 | `1+0` | 1 |
| A HTTP rate | `45/60+15/60` | 1/s |
| B HTTP rate | `90/60+30/60` | 2/s |
| All HTTP | `1+2` | 3/s |
| HTTP 500 | `15/60+30/60` | 0.75/s |
| Error ratio | `0.75/3` | 0.25 |

To reduce the risk of **two errors canceling each other out**, assert **per-instance rates**, **HTTP 500 rate**, **total HTTP**, and **ratio**, not just the ratio result. A duplicate scrape that doubles both numerator and denominator can make a 25% ratio still look reasonable even though the counts are both wrong.

### 14.1. Metric Name of Aggregation vs Recording Rule

Direct expression:

```promql
sum by(service) (rate(http_requests_total[2m]))
```

returns `{service="checkout"} 3` (no metric name). When stored by a recording rule:

```text
service:http_requests:rate2m{service="checkout"} 3
```

it must include the recording rule's metric name. If expected labels are written incorrectly, promtool may report a mismatch even when the numeric value is right.

### 14.2. Units

`rate(http_requests_total[2m])` returns requests/s; value `3` corresponds to 180 requests/minute. `service:http_errors:ratio2m` returns a unitless ratio; `0.25` equals 25%.

## 15. Hand-Calculating the `for: 2m` Timeline

Because the test has `interval:1m` and the rule group has `interval:1m`:

| Eval time | Samples for rate | Error ratio | Alert |
| --- | --- | ---: | --- |
| 0m | Each series only has one sample | No ratio yet | Inactive |
| 1m | Has t0, t1 | 0.25 | Pending starts |
| 2m | Has enough samples | 0.25 | Pending |
| 3m | Has enough samples | 0.25 | Firing |
| 4m | Has enough samples | 0.25 | Firing |
| 5m | Has enough samples | 0.25 | Firing |

**At t=1m, counters starting from 0 can cause absolute `rate` values to be extrapolated differently toward the window boundary than at t=4m**. However, all four counters start at 0 with the same cadence, so the numerator-to-denominator ratio remains 0.25. Do not assume `rate` at t=1m is already steady-state 3/s; use t=4m to verify absolute rates.

### 15.1. Why Is It Not Firing at t=2m?

The condition first becomes true at t=1m. By t=2m only one minute has elapsed, which has not reached `for: 2m`.

### 15.2. Why Is It Firing at t=3m?

The condition remains continuously true from t=1m to t=3m, fulfilling two minutes. The expected alert has:

```yaml
exp_labels:
  service: checkout
  severity: warning
exp_annotations:
  summary: "High 5xx ratio for checkout"
```

### 15.3. `alert_rule_test` Does Not Directly Assert Pending

`exp_alerts: []` checks that **firing alerts** are absent at that timestamp. It does not negate an internal Pending state in the rule engine. To verify state transition timing, assert both a non-firing timestamp and a firing timestamp.

## 16. Creating an Intentional Failing Test

On a **copy of the lab file**, change one expected value:

```yaml
- expr: 'service:http_requests:rate2m'
  eval_time: 4m
  exp_samples:
    - labels: 'service:http_requests:rate2m{service="checkout"}'
      value: 4  # INTENTIONALLY WRONG, correct answer is 3
```

Run:

```bash
promtool test rules checkout.test.yml
```

Expected 4 differs from actual 3 → **the test must report failure**. Revert to `3` and rerun. This negative check verifies that the assertion is actually executed rather than skipped due to a typo in a key or test expression.

### 16.1. Three Types of Failures

1. **Schema/parse:** YAML indentation, duration syntax, misplaced field, test file/rules file not found.
2. **Expression evaluation:** invalid PromQL, vector matching cardinality error, missing scalar/vector sample.
3. **Assertion mismatch:** actual labels/value/alerts differ from expected.

Distinguish the error type before fixing. Do not change the expected answer to match actual without understanding why.

## 17. Mistakes That Make Tests "Green" but Semantically Wrong

### 17.1. Copying Actual into Expected

If the oracle is taken from the very query under suspicion, the test has no independent verification. Write down the hand calculation and sample table **before** running.

### 17.2. Asserting Only One Aggregate Value

Two errors in the numerator and denominator can cancel out. Add assertions at the series level, intermediate rate, and aggregate level.

### 17.3. Ignoring Labels

Value 3 with `service="checkout",instance="a"` is not equivalent to value 3 with `service="checkout"`. Unit tests must check exact vector sample labelsets.

### 17.4. Failing to Separate Input Interval from Evaluation Interval

Data every 1m while rules evaluate every 30s can produce a different alert timeline. Explicitly write `interval` of `input_series`, group interval, and `eval_time`.

### 17.5. Miscounting Samples in `a+bxN`

`0+45x6` has seven samples, reaching t=6m. If you only create `0+45x2` and test at t=6m, it is no longer a steady-state input by that time.

### 17.6. Confusing Metric Names After `sum`

Aggregation drops the metric name. A recording rule assigns a new metric name. Expected labels must reflect **the exact expression being tested**.

### 17.7. Ignoring Counter Resets and Extrapolation

Dividing `last-first` directly by `range length` can fail due to boundaries, resets, and missing samples. Create separate cases to see the difference rather than accidentally picking a happy path that hides bugs.

### 17.8. Enabling `fuzzy_compare` and Ignoring Large Discrepancies

`fuzzy_compare` only handles tiny floating-point precision differences, not wrong business logic. If expected is 0.25 and actual is 0.5, the error cannot be "bypassed with fuzzy."

## 18. Adversarial Case: Per-Instance Average Error Ratio Can Be Wrong

In the standard dataset, both a and b have a 25% error ratio; the average of the two ratios is still 25%. This easily misleads learners into deriving the **false** rule that you can always use `avg(error_ratio_per_instance)` to compute a service-wide error ratio.

Create **another test case**, without modifying the happy-path input:

- Instance a handles 1 request/s, 50% errors.
- Instance b handles 9 requests/s, 0% errors.

### 18.1. Minimal Data

```yaml
input_series:
  - series: 'http_requests_total{service="checkout",instance="a",code="200"}'
    values: '0+30x6'
  - series: 'http_requests_total{service="checkout",instance="a",code="500"}'
    values: '0+30x6'
  - series: 'http_requests_total{service="checkout",instance="b",code="200"}'
    values: '0+540x6'
  - series: 'http_requests_total{service="checkout",instance="b",code="500"}'
    values: '0x6'
```

### 18.2. Correct Total Ratio

Error rate: `30/60=0.5/s` (a), `0/s` (b).

Total rate: `1+9=10/s`.

\[
\mathrm{ErrorRatio}_{\text{service}}=\frac{0.5+0}{1+9}=0.05=5\%.
\]

Correct expression:

```promql
sum by(service) (
  rate(http_requests_total{code="500"}[2m])
)
/
sum by(service) (
  rate(http_requests_total[2m])
)
```

### 18.3. Averaging Per-Instance Ratios Is Wrong

A has 50% errors, B has 0%. If you calculate:

\[
(50\%+0\%)/2=25\%
\]

it overstates the true `5%` total ratio by 5x.

An expression that does the same thing:

```promql
avg by(service) (
  sum by(service,instance) (
    rate(http_requests_total{code="500"}[2m])
  )
  /
  sum by(service,instance) (
    rate(http_requests_total[2m])
  )
)
```

At t=4m it will return `0.25`, **not 0.05**.

### 18.4. Lesson Learned

**A service-level ratio must divide total numerator by total denominator**, not take an unweighted average of per-instance ratios when traffic differs. This is one of the most important regression tests for SLIs/error budgets.

## 19. Adversarial Case: Missing Sample Differs from Stale Marker

In real data, a scrape may be skipped, a target may disappear completely, or a series may receive a stale marker. We use two `up` series to illustrate:

```yaml
# This is an ADDITIONAL tests[] item in the promtool test YAML file.
- name: missing-versus-stale
  interval: 1m
  input_series:
    - series: 'up{job="lab",instance="skip"}'
      values: '1 1 _ _ 1'
    - series: 'up{job="lab",instance="stale"}'
      values: '1 1 stale _ 1'

  promql_expr_test:
    - expr: 'up{job="lab",instance="skip"}'
      eval_time: 2m
      exp_samples:
        - labels: 'up{instance="skip",job="lab"}'
          value: 1

    - expr: 'absent(up{job="lab",instance="stale"})'
      eval_time: 2m
      exp_samples:
        - labels: '{instance="stale",job="lab"}'
          value: 1
```

**Note:** This snippet is added as a **second element of `tests:`** in a valid test file, not a top-level test file starting with `-`. Do not create a real test file with duplicate `tests` keys.

### 19.1. Hand Calculation for `_`

`instance="skip"`:

| Time | Input data | Instant query at t=2m |
| --- | --- | --- |
| 0m | 1 | Present |
| 1m | 1 | Present |
| 2m | `_` (no new sample) | Can use t=1m sample within lookback |
| 3m | `_` | May also still see old sample |
| 4m | 1 | New sample present |

A Prometheus instant selector can pick the latest sample **within the lookback window** (typically 5 minutes by default) if there is no stale marker. Thus `_` does **not** automatically turn the series into 0 or immediately delete it.

### 19.2. Hand Calculation for `stale`

`instance="stale"`:

- t=0m: 1.
- t=1m: 1.
- t=2m: explicit stale marker.
- t=3m: no sample.
- t=4m: new sample 1.

At t=2m, the instant selector does not see an active series; `absent(...)` evaluates to 1. When the t=4m sample arrives, the series can reappear.

### 19.3. Range Selectors and Stale

Range vector functions generally ignore stale markers as data points, though sample range and interpolation still determine the result. A `rate` needs ≥2 valid float samples; stale must never be silently replaced with 0.

### 19.4. Why Does This Test Matter for Alerting?

An expression `up == 0` reflects a failed scrape that recorded sample 0. A target removed from discovery can cause `up` to vanish entirely. `absent`/inventory checks are useful when a target is known to be expected, though an `absent`-based alert **also depends on the rule evaluator still running**.

## 20. Adversarial Case: Counter Reset and Extrapolation

Pick a small counter with one reset:

| Minute | 0m | 1m | 2m | 3m | 4m | 5m | 6m |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lab_reset_total` | 0 | 60 | 120 | 0 | 60 | 120 | 180 |

Write the input:

```yaml
- series: 'lab_reset_total{instance="a"}'
  values: '0 60 120 0 60 120 180'
```

### 20.1. Why Not Simply Subtract First from Last?

At t=4m, `lab_reset_total[3m]` selects samples in `(1m,4m]`, namely:

```text
t=2m: 120
t=3m:   0   <-- reset
t=4m:  60
```

Taking `60-120=-60` and concluding a negative counter rate is wrong. Prometheus detects a decrease and adjusts for the reset.

### 20.2. The resets Function

```promql
resets(lab_reset_total[3m])
```

At t=4m, **expected = 1** because there is one decrease `120 → 0` among the selected samples.

### 20.3. Increase Can Extrapolate, Not Necessarily an Observed Integer

With the data above:

1. Difference from first sample 120 to last sample 60 is `-60`.
2. Compensate for one counter reset using the pre-reset value 120 → corrected delta `60` over a sampled span of `2m`.
3. The left boundary of range `(1m,4m]` is **1 minute** away from the first sample t2m, within the normal extrapolation threshold.
4. Prometheus estimates the increase over the full 3-minute window: `60 × (3/2)=90`.

```promql
increase(lab_reset_total[3m])
```

At t=4m, with standard extrapolation and uniformly generated data, expected is `90`. It is **not** simply the 60 observed between t2 and t4; increase is extrapolated across the full range.

### 20.4. Rate and irate Produce Different Results

```promql
rate(lab_reset_total[3m])
```

At t=4m:

\[
90 / 180 = 0.5\ \text{per second}.
\]

```promql
irate(lab_reset_total[3m])
```

`irate` only uses the **last two samples** (t3=0, t4=60), so:

\[
60/60=1\ \text{per second}.
\]

These are two operations with different semantics, not one of them "calculating wrong." For alerts and recording rules concerned with longer-term trends, `rate` is usually more appropriate than `irate`.

### 20.5. Do Not Define Expectations from Raw Counter Last-Minus-First

A test containing only non-resetting counters can still pass even if a rule aggregates before taking rate. Add a reset case to ensure the query is `sum(rate(...))`, not `rate(sum(...))` over multi-instance data.

### 20.6. Interpretation Limits

After a counter reset, events occurring before the reset but after the last scrape may go unobserved. `rate` adjusts for resets based on samples; it cannot magically reconstruct events that were never exposed.

## 21. Classic Histogram Case: Hand-Calculating Quantile with Three Buckets

A classic histogram for request duration has **cumulative buckets**:

```text
http_request_duration_seconds_bucket{service="checkout",le="0.1"}
http_request_duration_seconds_bucket{service="checkout",le="0.5"}
http_request_duration_seconds_bucket{service="checkout",le="+Inf"}
```

Generate data every 1 minute:

```yaml
input_series:
  - series: 'http_request_duration_seconds_bucket{service="checkout",le="0.1"}'
    values: '0+12x6'
  - series: 'http_request_duration_seconds_bucket{service="checkout",le="0.5"}'
    values: '0+24x6'
  - series: 'http_request_duration_seconds_bucket{service="checkout",le="+Inf"}'
    values: '0+30x6'
```

### 21.1. Meaning of Cumulative Buckets

Each minute:

- `12` requests have duration ≤0.1s.
- `24` requests have duration ≤0.5s **including the 12 requests under 0.1s**.
- Total requests is `30` via the `+Inf` bucket.

The number of requests in `(0.1,0.5]` is `24-12=12`, not 24 plus 12.

### 21.2. Calculating Rate at t=4m

```promql
sum by(service,le) (
  rate(http_request_duration_seconds_bucket[2m])
)
```

With steadily increasing samples:

| le | Increase per minute | Rate |
| --- | ---: | ---: |
| 0.1 | 12 | 0.2/s |
| 0.5 | 24 | 0.4/s |
| +Inf | 30 | 0.5/s |

### 21.3. Hand-Calculating p50

Total distribution = `0.5/s`.

The 50th percentile corresponds to cumulative count:

\[
0.5 \times 0.5=0.25\ \text{requests/s}.
\]

The first bucket `le=0.1` has 0.2/s, below 0.25/s. The second bucket `le=0.5` has 0.4/s, so the percentile lies in `(0.1,0.5]`.

Linear interpolation:

\[
0.1+\frac{0.25-0.2}{0.4-0.2}\times(0.5-0.1)
=0.1+0.25\times0.4
=0.2\ \text{seconds}.
\]

### 21.4. The histogram_quantile Query

```promql
histogram_quantile(
  0.5,
  sum by(service,le) (
    rate(http_request_duration_seconds_bucket[2m])
  )
)
```

Expected at t=4m:

```text
{service="checkout"} 0.2
```

This is a **quantile estimate from buckets**, not proof that the true median of raw request durations equals 0.2s. Histogram quantile interpolates under bucket assumptions; it does not inspect raw observations.

### 21.5. Two Common Mistakes When Hand-Crafting Histogram Inputs

1. Bucket counts **must be cumulatively non-decreasing with `le`** (at the same timestamp/labels). E.g., 0.1=20, 0.5=10 is invalid histogram semantics.
2. `le="+Inf"` must be present to define total observations in a classic histogram. If missing, the query can return NaN/warnings or meaningless results.

### 21.6. Do Not Lose the `le` Label During Aggregation

```promql
sum by(service) (
  rate(http_request_duration_seconds_bucket[2m])
)
```

drops `le` before `histogram_quantile`, breaking classic histogram semantics. You need `sum by(service,le)` to retain each bucket's upper bound.

### 21.7. Native Histograms Are a Different Test Case

Native histogram samples have their own structure, not a set of classic `_bucket{le=...}` series. `promtool` has native histogram notation, but it should not be mixed into the basic three-bucket case when the goal is hand-calculating p50. Master the classic case first before expanding.

## 22. Vector Matching: Same Values but Different Labelsets Can Yield an Empty Vector

We have:

```text
http_requests_total{service="checkout",instance="a",code="200"}
http_requests_total{service="checkout",instance="a",code="500"}
http_requests_total{service="checkout",instance="b",code="200"}
http_requests_total{service="checkout",instance="b",code="500"}
```

and:

```text
up{job="checkout",instance="a"} 1
up{job="checkout",instance="b"} 1
```

### 22.1. Mistake of Assuming All Labels Match Automatically

```promql
rate(http_requests_total[2m]) * up{job="checkout"}
```

The two sides have different labels: the left has `service,instance,code`, while the right has `job,instance`. Default vector-vector arithmetic matches on the entire label set excluding the metric name, so there are no matching pairs and it can return an empty vector.

### 22.2. Choosing the Right Key and Cardinality

There is one `up` series per instance, but **two HTTP code series** per instance. This is many-to-one matching:

```promql
rate(http_requests_total[2m])
* on(instance) group_left(job)
  up{job="checkout"}
```

- `on(instance)`: matches by the instance label.
- `group_left(job)`: allows multiple left-hand series to match one right-hand series, copying the `job` label from the right-hand side.
- `up` has value 1 for a/b so it does not alter the rates.
- If b has `up=0`, b's rate is multiplied to 0 **but history is not erased**. This is a formula-correct operation, not necessarily a good SLI design (a down target can still have old samples).

### 22.3. Hand Calculation After Join

```promql
sum by(service) (
  rate(http_requests_total[2m])
  * on(instance) group_left(job)
    up{job="checkout"}
)
```

At t=4m:

\[
(0.75+0.25)\times1 + (1.5+0.5)\times1 = 3.
\]

Result `{service="checkout"} 3`.

### 22.4. Many-to-Many Risk

If the right-hand side has two `up` series with the same `instance` but different jobs, `on(instance)` can make the RHS non-unique; `group_left` will hit duplicate matching / ambiguous cardinality. When crafting test data, **intentionally create a duplicate RHS instance** to catch the error instead of silently dropping a series.

### 22.5. Do Not Use group_left Just to "Make the Query Run"

You must identify the logical relationship: multiple status-code series of one instance match exactly one target-health series. If the join key is `instance` while two clusters share the same hostname, add `cluster`/namespace so you do not join across them by mistake.

## 23. Offset Windows, at, and start_timestamp

### 23.1. Fetching the Gauge from One Minute Ago

At t=4m:

```promql
sum by(service) (
  queue_depth{service="checkout"} offset 1m
)
```

Reads the values at t=3m:

- A = 8.
- B = 2.
- Sum = 10.

**Do not** use the values at t=4m (13) when the expression has `offset 1m`. This test clearly catches a "forgot offset" bug because expected 10 differs from current 13.

### 23.2. Timestamp of time() in promtool

By default, if a test does not set `start_timestamp`, the base time is Unix epoch 0. At `eval_time: 4m`:

```promql
time()
```

the value is `240` (seconds since epoch), not the number 4.

### 23.3. Optional start_timestamp

Recent Prometheus versions support:

```yaml
tests:
  - name: custom-start-time
    start_timestamp: "2026-01-01T00:00:00Z"
    interval: 1m
    input_series:
      - series: 'queue_depth{instance="a"}'
        values: '2 4 6'
    promql_expr_test:
      - expr: 'queue_depth{instance="a"}'
        eval_time: 2m
        exp_samples:
          - labels: 'queue_depth{instance="a"}'
            value: 6
```

`eval_time` is still a **relative offset** from `start_timestamp`, not an absolute timestamp. Functions like `time()`/day-of-week can depend on the base time; if testing that kind of logic, specify the start explicitly.

## 24. Zero Denominator: Missing Data Does Not Necessarily Equal 0%

An important question: If a service has no requests at all, what is the error ratio?

### 24.1. Counter Rates Are Both 0

Suppose:

```yaml
input_series:
  - series: 'http_requests_total{service="checkout",code="200"}'
    values: '0x6'
  - series: 'http_requests_total{service="checkout",code="500"}'
    values: '0x6'
```

At t=4m: numerator = 0, denominator = 0.

In mathematics and IEEE floating-point, `0/0` is **NaN**, not 0%. PromQL uses floating-point semantics, so never write expected 0 for an undefined ratio.

### 24.2. Entire Metric Family Missing

If no series match, `sum by(service)` can produce no output vector; division can return an **empty vector** instead of a NaN sample. These are two distinct cases:

- Numerator/denominator samples exist, but denominator = 0.
- No samples/series exist to produce a numerator or denominator.

### 24.3. Do Not Use clamp_min to Mask Every Case

```promql
sum(rate(http_requests_total{code="500"}[2m]))
/
clamp_min(sum(rate(http_requests_total[2m])), 0.001)
```

This can yield a numeric value when the denominator is near 0, but that is a **business decision**; it does not turn undefined into a real ratio. For SLIs, you may need separate policies for "no traffic," missing instrumentation, and low-traffic error budgets.

### 24.4. Unit Tests Need an "Undefined" Case

If a production query should display `No Data` or skip low-traffic windows, write a dedicated test for those exact semantics. Do not mechanically default to 0/100%.

## 25. Adding a Second Service to Catch Grouping Errors

The standard dataset only has `service="checkout"`. A query that forgets `by(service)` can still return value 3, leaving the mistake hidden.

Add two series for `service="inventory"`:

```yaml
input_series:
  - series: 'http_requests_total{service="inventory",instance="c",code="200"}'
    values: '0+60x6'
  - series: 'http_requests_total{service="inventory",instance="c",code="500"}'
    values: '0x6'
```

At t=4m:

- Checkout: `3/s`.
- Inventory: `1/s`.
- System total: `4/s`.

### 25.1. Query with Grouping

```promql
sum by(service) (
  rate(http_requests_total[2m])
)
```

Expect **two samples**:

```text
{service="checkout"} 3
{service="inventory"} 1
```

### 25.2. Query Dropping Grouping

```promql
sum(rate(http_requests_total[2m]))
```

Result `{} 4`. If the goal is a per-service recording metric, this result has **wrong labels and wrong intent**, even though total system RPS=4 might be useful elsewhere.

### 25.3. Scope of Unit-Test Cases

So as not to break the expected `3` from the first exercise, add Inventory in an **independent test group** or update the expected value of that group accordingly. Each `tests[]` item in promtool is a separate scenario; do not mix scenario data and forget to update the oracle.

## 26. Testing Empty Vectors and Nonexistent Labels

### 26.1. Unmatched Filter

```promql
queue_depth{service="billing"}
```

The standard dataset has no billing service, so the expected result is an **empty vector**, not a sample with value 0.

In `promql_expr_test`:

```yaml
- expr: 'queue_depth{service="billing"}'
  eval_time: 4m
  exp_samples: []
```

### 26.2. absent Creates a Vector of 1 When a Series Is Missing

```promql
absent(queue_depth{service="billing"})
```

With an equality label matcher, it can return one sample carrying `{service="billing"}` and value 1.

Unit test:

```yaml
- expr: 'absent(queue_depth{service="billing"})'
  eval_time: 4m
  exp_samples:
    - labels: '{service="billing"}'
      value: 1
```

### 26.3. Boolean Expressions Do Not Fabricate Missing Series

```promql
queue_depth{service="billing"} > bool 5
```

Because there is no input vector, the output remains **empty**, without generating `{service="billing"} 0`.

### 26.4. Check Both Sides

If a dashboard needs to distinguish "no data" from "value below threshold," unit tests for `empty` and `bool=0` will catch the difference.

## 27. A Separate Test Group for Classic Histograms

Add the following item to `tests:` in the lab file to test quantiles independently:

```yaml
- name: classic-histogram-p50
  interval: 1m
  input_series:
    - series: 'http_request_duration_seconds_bucket{service="checkout",le="0.1"}'
      values: '0+12x6'
    - series: 'http_request_duration_seconds_bucket{service="checkout",le="0.5"}'
      values: '0+24x6'
    - series: 'http_request_duration_seconds_bucket{service="checkout",le="+Inf"}'
      values: '0+30x6'

  promql_expr_test:
    - expr: |
        histogram_quantile(
          0.5,
          sum by(service,le) (
            rate(http_request_duration_seconds_bucket[2m])
          )
        )
      eval_time: 4m
      exp_samples:
        - labels: '{service="checkout"}'
          value: 0.2
```

Interpolation was calculated as `0.2s` in Section 21. The test name `classic-histogram-p50` clarifies that this **computes a quantile from a classic histogram bucket family**, not using the native histogram format.

For floating point, `fuzzy_compare: true` at the top level of the test file helps with minor bit-level differences. If actual is far from 0.2, first check the cumulative bucket input, `le` grouping, and expression rather than increasing tolerance unboundedly.

## 28. Testing Rule Group Order Without Confusing It with Production Scheduling

In `checkout.rules.yml`, the two recording rules and the alert are in the **same group**, so rule ordering is clear. Now suppose the team splits them into two groups:

```yaml
groups:
  - name: checkout-producer
    interval: 1m
    rules:
      - record: service:http_requests:rate2m
        expr: |
          sum by(service) (
            rate(http_requests_total[2m])
          )
      - record: service:http_errors:ratio2m
        expr: |
          sum by(service) (
            rate(http_requests_total{code="500"}[2m])
          )
          /
          sum by(service) (
            rate(http_requests_total[2m])
          )

  - name: checkout-consumer
    interval: 1m
    rules:
      - alert: CheckoutErrorRatioTooHigh
        expr: service:http_errors:ratio2m > 0.20
        for: 2m
        labels:
          severity: warning
```

Here there is a dependency where **the consumer needs the producer to have already written a sample**. In unit tests, Prometheus supports:

```yaml
rule_files:
  - checkout.rules.yml

evaluation_interval: 1m

group_eval_order:
  - checkout-producer
  - checkout-consumer

tests:
  - name: ordered-groups
    interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout",code="200"}'
        values: '0+45x6'
      - series: 'http_requests_total{service="checkout",code="500"}'
        values: '0+15x6'
    promql_expr_test:
      - expr: 'service:http_errors:ratio2m'
        eval_time: 4m
        exp_samples:
          - labels: 'service:http_errors:ratio2m{service="checkout"}'
            value: 0.25
```

**Important warning:** `group_eval_order` only fixes the group order **in unit tests** for the listed groups; it is **not** an option guaranteeing that the production Prometheus scheduler will execute the corresponding groups in that order.

### 28.1. Designing to Avoid Cross-Group Races

- If producer and consumer are tightly coupled, consider keeping them in the **same group** with the producer listed first.
- If splitting groups is necessary, design appropriate latency/evaluation/offsets or clear API boundaries rather than relying on implicit order.
- A passing unit test with `group_eval_order` proves **the logic when upstream data is available**; it does not prove production is free of scheduling races.
- If groups run on **different Prometheus replicas**, there is additional remote write/query/federation delay.

### 28.2. Test Results Always Depend on Assumptions

When using `group_eval_order`, explicitly state "producer ran before consumer at the same evaluation time." If production configuration differs, that is an **assumption requiring integration testing** or an architecture change.

## 29. Strategy for Adding Tests Layer by Layer Instead of Large Data Upfront

### 29.1. Layer 1 — Minimal Arithmetic

One Gauge metric, two series, and one timestamp:

```text
queue_depth{instance="a",service="checkout"} 10
queue_depth{instance="b",service="checkout"} 3
```

Assert `sum=13`, `avg=6.5`, `max=10`.

### 29.2. Layer 2 — Steady Counter Over Time

One Counter increasing by 60/min over seven minutes; assert `rate[2m]=1/s` at t=4m. This is the first step for learning duration/range/extrapolation.

### 29.3. Layer 3 — Labels and Aggregation

Two instances × two HTTP codes; assert group-by service and ratio. The dataset can include a second service to catch grouping mistakes.

### 29.4. Layer 4 — Alert State

Add `for`, test two pending/firing timestamps, then test one minute where the condition is false to reset the Pending state.

### 29.5. Layer 5 — Edge Cases

Missing, stale, reset, label collision, no traffic, zero denominator, histogram buckets, and native histogram compatibility.

### 29.6. Layer 6 — Integration

Use real Prometheus/Collector/exporter instances in staging to test scraping, endpoints, access, relabeling, remote storage, and delivery. Do not treat `promtool test rules` PASS as proof that the entire production pipeline is correct.

## 30. Exercise: Alert Condition Interrupted Mid-for Period

Suppose the rule is:

```yaml
- alert: QueueTooDeep
  expr: queue_depth{service="checkout"} > 5
  for: 2m
```

Use a Gauge series with values:

```yaml
- series: 'queue_depth{service="checkout",instance="a"}'
  values: '0 6 6 2 6 6 6 6'
```

Evaluation interval 1m. Timeline:

| Time | Gauge | Condition >5 | Alert |
| --- | ---: | --- | --- |
| 0m | 0 | false | Inactive |
| 1m | 6 | true | Pending |
| 2m | 6 | true | Pending |
| 3m | 2 | false | Pending reset / Inactive |
| 4m | 6 | true | New Pending |
| 5m | 6 | true | Pending |
| 6m | 6 | true | Firing |
| 7m | 6 | true | Firing |

### 30.1. Why Is This Test Valuable?

If you only create data where the condition stays true from t=1m onward, a faulty alert implementation could accidentally fire at t=3m. Adding a false condition at t=3m forces the test to catch `for` logic that fails to enforce continuity.

### 30.2. What Must Be Asserted

- No firing alert at t=2m.
- No firing alert at t=3m (after the condition becomes false).
- No firing alert at t=5m.
- A firing alert at t=6m.

To verify with `promtool`, add the rule to an appropriate rules file and create a separate test group with the input series above; do not mix it with the happy-path queue series that has two instances.

### 30.3. `for` Differs from `keep_firing_for`

`for` requires the condition to remain true before firing. `keep_firing_for` (when configured on a supported Prometheus version) keeps a firing alert active for an additional duration after the condition becomes false to reduce flapping. That is a **different semantic**, requires its own unit test, and is not present in this `QueueTooDeep` sample rule.

## 31. Runbook When promtool test rules Reports FAIL

### Step 1 — Identify the Error Class Correctly

| Error type | What to check first | What to avoid |
| --- | --- | --- |
| Test/rule file not found | Working directory, `rule_files` path | Creating duplicate rules in another folder |
| YAML parser error | Indentation, quotes, `tests`/`input_series` nesting | Bypassing with loose YAML |
| PromQL parse error | Function names, vector matching, duration syntax | Replacing with a constant query to PASS |
| "Expected samples ... got ..." | Labels + value + eval_time | Changing oracle to match actual without checking |
| Alert fires at wrong time | `for`, input slots, evaluation interval | Arbitrarily tweaking `for` |
| Empty result instead of 0 | Missing/stale, selector/labels | Using `or vector(0)` to hide errors |
| Multiple series instead of one | Missing `by(service)`, extra label | Dropping identity labels before understanding |
| Slightly off float | Extrapolation, reset, finite precision | Loosening tolerance excessively |
| Error on only one promtool version | Metric names, feature flag, test schema | Concluding the production engine is broken |

### Step 2 — Check Each Sample's Timestamp

Draw a table:

```text
interval=1m
input: 0+45x6
t=0 0
t=1 45
t=2 90
t=3 135
t=4 180
t=5 225
t=6 270
```

Then determine which timestamps the range selector includes at `eval_time`; remember left-open/right-closed.

### Step 3 — Recompute Intermediate Expressions

If a ratio is wrong, split:

```promql
sum by(service)(rate(http_requests_total[2m]))
```

and:

```promql
sum by(service)(rate(http_requests_total{code="500"}[2m]))
```

Check each instance/counter before division. Avoid debugging a long expression with joins, histograms, alerts, and offsets all at once.

### Step 4 — Inspect Raw Labels

`count by(service,instance,code)` shows how many series exist per group. If metric names/labels differ, inspect the recording rule and `by/without/on/group_left`.

### Step 5 — Verify Metric Type

- Counter → `rate/increase/resets`.
- Gauge → `sum/avg/min/max`, `avg_over_time`, `delta` as needed.
- Classic histogram → `_bucket{le=...}`, preserve `le` when aggregating.
- Native histogram → separate data type; do not blindly use classic bucket tests as an oracle.

### Step 6 — Check Alert Timing

Map Inactive → Pending → Firing across each evaluation. A non-firing Pending test case is valid when `for` has not elapsed. Try one false condition tick to verify reset.

### Step 7 — Fix and Rerun

```bash
promtool check rules checkout.rules.yml
promtool test rules checkout.test.yml
```

Document the root cause, the test case, and the corresponding hand calculation. If you fix an expression, do not discard an old test just because it now fails; define the new semantics intentionally.

## 32. What to Test Before Putting Rules into CI?

### 32.1. Distinguishing Three Commands/Check Types

| Check | What does it do? | What does it not do? |
| --- | --- | --- |
| `promtool check rules` | Parses/validates rule structure | Does not prove expressions return the right data |
| `promtool test rules` | Evaluates rules/PromQL on synthetic input, checks expected | Does not scrape real Kubernetes/HTTP exporters |
| Staging/integration | Runs real target discovery/scrape/rules/Alertmanager | Does not prove every production failure has been simulated |

### 32.2. Suggested CI Pipeline

In CI, use a **managed promtool version** consistent with the target Prometheus version. Example shell script:

```bash
set -eu

promtool --version
promtool check rules checkout.rules.yml
promtool test rules checkout.test.yml
```

CI must fail if a command returns non-zero; never add `|| true` allowing failing tests to be merged.

### 32.3. Why Pin Versions?

PromQL features, experimental functions, native histogram notation, and test schemas can change across Prometheus versions. A test passing on a newer promtool does not prove the rule parses/evaluates identically in an older running Prometheus binary.

### 32.4. Only Change Tests Alongside Rules Under Review

When modifying a recording rule expression, review:

- Expected values and hand calculations.
- Expected metric labels/name.
- Dependent alert thresholds.
- Other Grafana panels/recording rules consuming the output metric.
- Migration data and `evaluation_interval`.

If expected outputs change, state the business reason rather than simply writing "updated snapshots."

### 32.5. Smaller Tests Are More Useful When Failures Occur

A test group with 8 input series, 7 timestamps, and 7 assertions is far easier to debug than one with 1,000 time series and hundreds of labels. When a case must be complex, isolate clear invariants and keep an oracle table in comments.

## 33. Error Triage Checklist When a Query Returns the Wrong Number

1. **Is the input the right metric family?** `http_requests_total` or `http_requests_created`, histogram `_count`?
2. **Is the metric type right?** Counter or Gauge?
3. **Is the label set right?** Are `service,instance,code` missing or dropped?
4. **Is more than one source describing the same workload?** Duplicate scrape/HA/external copy?
5. **Does the time series have a sample at `eval_time`?** Range/lookback/stale?
6. **Which samples does the range selector pick?** Was the left-open boundary considered?
7. **Did a Counter reset?** Is `rate` applied before `sum`?
8. **Does the expression expect a scalar, instant vector, or range vector?**
9. **Does `sum by/without` preserve the right grouping labels?**
10. **Is binary vector matching one-to-one or many-to-one?** Are `on/ignoring/group_left/right` correct?
11. **Are samples absent or 0?** They are two different things.
12. **Should the ratio be a weighted total or an average of ratios?**
13. **Are histogram buckets cumulative with `le=+Inf` present?**
14. **Was the expected value hand-calculated, not copied from actual?**
15. **Does the unit test verify both values and labels?**
16. **Does the alert `for` cover enough evaluation steps, including a false reset?**
17. **Does the promtool version match runtime Prometheus?**
18. **Does integration testing after unit tests verify scraping, rules, and the notification path?**

## 34. Comprehension Exercises — With Answers and Calculations

The questions below use the **standard dataset in Section 3**, unless different input is specified. The goal is for learners to write down their own answers before viewing the solutions.

### Exercise 1 — Decoding Expanding Notation

How many samples do `values: '0+45x6'` and `interval: 1m` generate?

*Answer:* 7 samples at minutes 0–6: 0, 45, 90, 135, 180, 225, 270. `x6` indicates 6 steps after the initial value.

### Exercise 2 — Raw Counter Value

At t=4m, what is the sum of the four HTTP counters?

*Answer:* `180+60+360+120=720` cumulative requests since start. Do not confuse 720 with requests/s.

### Exercise 3 — Total HTTP Rate of a

At t=4m, what is the HTTP rate of instance a?

*Answer:* `(45+15)/60=1` request/s.

### Exercise 4 — Total HTTP Rate of b

At t=4m, what is the HTTP rate of instance b?

*Answer:* `(90+30)/60=2` requests/s.

### Exercise 5 — Total Checkout Rate

`sum by(service)(rate(http_requests_total[2m]))` at t=4m?

*Answer:* `1+2=3` requests/s, output labelset `{service="checkout"}`.

### Exercise 6 — Error Rate

`sum by(service)(rate(http_requests_total{code="500"}[2m]))` at t=4m?

*Answer:* `15/60+30/60=0.75` requests/s.

### Exercise 7 — Error Ratio

What is the 5xx rate divided by the all-requests rate?

*Answer:* `0.75/3=0.25=25%`.

### Exercise 8 — Gauge Sum

`sum by(service)(queue_depth)` at t=4m?

*Answer:* A=10, B=3 → `13`.

### Exercise 9 — Gauge Avg

`avg by(service)(queue_depth)` at t=4m?

*Answer:* `(10+3)/2=6.5`.

### Exercise 10 — Gauge Max/Min

`max` and `min` by service at t=4m?

*Answer:* Max `10`, min `3`.

### Exercise 11 — Count by Service

`count by(service)(queue_depth)` at t=4m?

*Answer:* `2` present series, not queue length 13.

### Exercise 12 — Comparison Without bool

How many samples does `queue_depth > 5` return at t=4m?

*Answer:* Only instance a, value `10`. Instance b is filtered out; there is no 0 sample for b.

### Exercise 13 — Comparison with bool

`queue_depth > bool 5` at t=4m?

*Answer:* Two samples with values `1` for a, `0` for b.

### Exercise 14 — Why Is count(bool) Not the Threshold-Exceeding Count?

What is `count(queue_depth > bool 5)` at t=4m?

*Answer:* `2` because `count` counts both present samples. For the count exceeding the threshold, use `sum(queue_depth > bool 5)` → 1.

### Exercise 15 — Labels After sum

Does `sum by(service)(queue_depth)` keep the metric name `queue_depth`?

*Answer:* No. The output sample is `{service="checkout"}` with value 13.

### Exercise 16 — Labels After a Recording Rule

What metric name does recording `service:http_requests:rate2m` return?

*Answer:* `service:http_requests:rate2m{service="checkout"}`, value 3 at t=4m. A recording rule assigns a new metric name.

### Exercise 17 — Range Vector at t=4m

Which minutes' samples does `http_requests_total[2m]` include if interval is 1m?

*Answer:* t=3m and t=4m; t=2m lies on the left-open boundary and is excluded.

### Exercise 18 — Unit Conversion

If `rate` is 3 requests/s, how many requests occur in one minute at a constant rate?

*Answer:* `3×60=180` requests/min. That is derived from the rate, not a raw counter value.

### Exercise 19 — Alert Pending/Firing

An alert with `for: 2m` starts matching at t=1m, evaluated every minute, uninterrupted. When does it fire?

*Answer:* At t=3m. At t=2m only 1 minute has elapsed.

### Exercise 20 — Interrupted Condition

If the condition is true at t1,t2, false at t3, true at t4,t5,t6, when does `for:2m` fire?

*Answer:* t=6m. Being false at t3 resets the initial Pending state.

### Exercise 21 — Missing Sample

A series has `1 1 _ _ 1`; is an instant query at t=2m necessarily empty?

*Answer:* No. It can use the t=1m sample within lookback when there is no stale marker.

### Exercise 22 — Stale Marker

A series has `1 1 stale _ 1`; what happens on an instant query at t=2m?

*Answer:* The series is no longer considered active at the stale marker; `absent` with corresponding equality matchers can return 1.

### Exercise 23 — Counter Reset

`lab_reset_total` is 0,60,120,0,60,120,180. What is `resets(lab_reset_total[3m])` at t=4m?

*Answer:* `1`, because the window contains t2=120, t3=0, t4=60 and one decrease.

### Exercise 24 — Increase with Extrapolation

For the reset dataset in Exercise 23, why can `increase(lab_reset_total[3m])` at t4m be 90 instead of 60?

*Answer:* The corrected delta over the 2m sampled span is 60; Prometheus extrapolates 1m at the left edge of the 3m window → `60×1.5=90` under the standard rate/increase algorithm.

### Exercise 25 — irate Differs from rate

At t4m of the reset dataset, `irate` uses the last two samples t3=0, t4=60 → how much?

*Answer:* `60/60=1/s`. `rate[3m]` adjusts for reset and extrapolates across the whole range, giving `90/180=0.5/s`.

### Exercise 26 — Weighted Error Ratio

A has 1 RPS / 50% errors; B has 9 RPS / 0% errors. Service-wide ratio?

*Answer:* `0.5/10=5%`. Averaging ratios to 25% is not traffic-weighted.

### Exercise 27 — Classic Histogram

Bucket rates `le=0.1:0.2/s`, `le=0.5:0.4/s`, `le=+Inf:0.5/s`. Interpolated p50?

*Answer:* 0.25/s falls in bucket `(0.1,0.5]`; `0.1 + ((0.25−0.2)/(0.4−0.2))×0.4 = 0.2s`.

### Exercise 28 — Missing le

If you run `sum by(service)(rate(metric_bucket[2m]))` before `histogram_quantile`, which label is missing?

*Answer:* `le`; `sum by(service,le)` is required for classic buckets.

### Exercise 29 — Offset

`sum by(service)(queue_depth offset 1m)` at t4m?

*Answer:* Reads t3m: a=8, b=2 → total `10`.

### Exercise 30 — start_timestamp/time

Without specifying `start_timestamp`, `eval_time: 4m`, what does `time()` return?

*Answer:* `240` Unix seconds (default base 0), not 4.

### Exercise 31 — Empty Vector

`queue_depth{service="billing"}` when input only has checkout?

*Answer:* Empty vector, not a sample with value 0.

### Exercise 32 — absent

What can `absent(queue_depth{service="billing"})` return?

*Answer:* Sample value 1 with label `service="billing"` inferred from the equality matcher, when no input series match.

### Exercise 33 — Zero Denominator

Both success rate and error rate are 0; what is the ratio expression `0/0`?

*Answer:* NaN, not automatically 0%. If no series exist, output can be an empty vector; distinguish the two.

### Exercise 34 — Adding Another Service

Checkout 3 RPS and inventory 1 RPS. System-wide `sum(rate(...))`?

*Answer:* 4 RPS without the `service` label. `sum by(service)` must return two samples: checkout 3, inventory 1.

### Exercise 35 — Cross-Group Evaluation

Does `group_eval_order` in a test file guarantee production Prometheus always evaluates producer before consumer across two groups?

*Answer:* No. It sets the order during unit tests; production scheduling requires a different design or keeping them in the same group to maintain explicit dependency order.

### Exercise 36 — Unit Test Limitations

Does `promtool test rules` PASS prove a Kubernetes ServiceMonitor is successfully scraping the application?

*Answer:* No. Unit tests run on synthetic data; integration testing is needed for API discovery, relabeling, networking, and exporters.

## 35. Interview Questions and Answer Guidelines

**1. Why build a 2 instances × 2 statuses dataset instead of using production series?**

*Hint:* Expected values can be hand-calculated; makes it easy to isolate label, grouping, and counter semantics bugs.

**2. Explain `a+bxN` and why `1x6` has seven samples.**

*Hint:* One initial point plus N increments.

**3. Distinguish `promtool check rules` and `promtool test rules`.**

*Hint:* Syntax/schema vs PromQL evaluation on synthetic input.

**4. Why assert labels when testing a recording rule?**

*Hint:* Metric name and grouping keys determine downstream dashboards/alerts.

**5. Why is `rate(counter[2m])` not simply last-minus-first divided by 120s?**

*Hint:* Left-open range boundary, varying sample counts; rate extrapolates and handles resets.

**6. Why is `sum(rate(counter))` safer than `rate(sum(counter))`?**

*Hint:* Resets must be detected per series before aggregation.

**7. When does `avg(error_ratio_per_instance)` give the wrong result?**

*Hint:* When instances have different request volumes; weighted aggregation must sum rates first then divide.

**8. Distinguish `_` and `stale` in promtool input.**

*Hint:* A missing slot can still use instant lookback; a stale marker ends series availability.

**9. Why does `up > bool 0` having sample 0 differ from a completely missing `up` series?**

*Hint:* `bool` does not fabricate series for an empty vector.

**10. How do you hand-calculate p50 of a classic histogram with three cumulative buckets?**

*Hint:* Target quantile on the `+Inf` total, identify the bucket, linearly interpolate; preserve `le`.

**11. If an alert with `for: 2m` is not firing at t2m, could it already be Pending?**

*Hint:* Yes; `alert_rule_test` only checks firing alerts at eval_time.

**12. Why does a passing test not guarantee the production metrics pipeline is correct?**

*Hint:* Does not test scraping/discovery/TLS/TSDB I/O/Alertmanager delivery; test pyramid.

## 36. Small-Dataset Acceptance Checklist

### 36.1. Input

- [ ] Each metric family has a clear name and type (Counter/Gauge/classic histogram).
- [ ] Uses only enough instances, labels, and timestamps for one hypothesis.
- [ ] Sample table explicitly states `interval` and start time.
- [ ] Sample count in `a+bxN` has been counted accurately.
- [ ] Counter values increase steadily in the happy path, with a separate reset case.
- [ ] Missing `_` and `stale` are tested separately, not blindly replaced with 0.
- [ ] Gauge/histogram bucket semantics are preserved correctly.
- [ ] Labels `service,instance,code,le` are chosen deliberately.

### 36.2. Oracle

- [ ] Hand calculations exist for every expected value.
- [ ] `rate` explicitly specifies units and sample window.
- [ ] `increase` accounts for extrapolation/counter resets.
- [ ] Ratio divides total numerator by total denominator within the same service scope.
- [ ] Zero denominator/absent are distinguished from value 0.
- [ ] Histogram quantile states bucket boundaries and interpolation.
- [ ] Expected samples have the exact metric name/labelset/cardinality.
- [ ] Expected alerts include Pending/Firing timeline and template annotations.

### 36.3. Tooling

- [ ] Rules file checked with `promtool check rules`.
- [ ] Test file checked with `promtool test rules`.
- [ ] `rule_files` paths are accurate and free of duplicate YAML keys.
- [ ] `evaluation_interval`, group interval, and `tests[].interval` match assumptions.
- [ ] Relative `start_timestamp`/`eval_time` are understood properly.
- [ ] `fuzzy_compare` is not used to ignore business logic errors.
- [ ] At least one intentional failure test confirms assertions actually run.
- [ ] Promtool binary version matches the target Prometheus runtime version.

### 36.4. CI and Deployment

- [ ] Every bug is reduced to a small test case with a clear expected outcome.
- [ ] Independent cases have descriptive `tests[].name` titles.
- [ ] Expected values are never edited just to make the pipeline green.
- [ ] Negative cases cover missing/stale/reset/labels/zero traffic.
- [ ] When modifying rules, dashboard/alert dependencies are reviewed.
- [ ] CI fails when check/test returns a nonzero exit code.
- [ ] Staging verifies real targets/scrapes/ingestion/notifications.
- [ ] Unit test results are not used as the sole evidence for production SLOs.

## 37. Summary and References

### 37.1. Key Takeaways

1. **Pick easy numbers first**: one or two instances, a few labels, and increments/minute divisible by 60.
2. **Separate oracle from engine**: number tables and hand calculations are the source of expectations; promtool verifies whether the engine/rules match.
3. **Remember `a+bxN` creates N+1 samples** and `eval_time` is an evaluation point on a synthetic timeline.
4. **Rate is not simply difference divided by window length**: range boundaries, extrapolation, and resets must be considered.
5. **Counters need `rate` before `sum`**, whereas Gauges can be aggregated directly with `sum/avg/max/count`.
6. **Comparisons without bool filter the vector**, while `bool` produces 0/1 for present samples without creating missing series.
7. **Service-wide ratio** divides total error rate by total request rate, never averaging instance ratios when traffic varies.
8. **Expected labels matter as much as expected values**, especially after `sum by` and recording rules.
9. **Classic histograms** have cumulative buckets and must retain `le` during aggregation; p50/p95 are interpolated estimates.
10. **Empty, missing, stale, NaN, and value 0 are distinct states**; unit tests should have separate cases for them.
11. **Alerts with `for`** need a timeline covering enough evaluation steps, asserting non-firing and firing points plus a false condition tick to verify Pending reset.
12. **`group_eval_order` is a unit-test directive**, not a production scheduling guarantee.
13. **Test incrementally** from arithmetic → rates → ratios → labels → alerts → edge cases → integration.
14. **`promtool test rules` does not replace end-to-end tests** for scraping, discovery, relabeling, storage, Grafana, and notification delivery.
15. **STEP 4 NEW only confirms the article was written and read back**, not STEP 6 technical QA or live lab execution results.

### 37.2. Official References

- [Prometheus — Unit testing for rules](https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/): syntax for `rule_files`, `evaluation_interval`, `tests`, `input_series`, `promql_expr_test`, `alert_rule_test`, `group_eval_order`, `fuzzy_compare`, and `start_timestamp`.
- [Prometheus — promtool CLI](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `check rules`, `test rules`, debugging flags.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): recording/alerting groups and evaluation behavior.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `for`, `keep_firing_for`, labels/annotations.
- [Prometheus — Query basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range selectors, offsets, timestamps, staleness, and lookback.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `rate`, `increase`, `irate`, `resets`, `absent`, `absent_over_time`, `histogram_quantile`.
- [Prometheus — Operators](https://prometheus.io/docs/prometheus/latest/querying/operators/): aggregation, comparisons, `bool`, and vector matching.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time-series identity and labels.
- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic histogram cumulative bucket semantics, quantiles.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): how native histogram representation differs from classic `le` buckets.
- [PromLabs — How Exactly Does PromQL Calculate Rates?](https://promlabs.com/blog/2021/01/29/how-exactly-does-promql-calculate-rates/): illustrates extrapolation and reset logic.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): evaluation interval, scrape config, recording/alerting behavior.
- [Prometheus — Best practices for recording rules](https://prometheus.io/docs/practices/rules/): naming and aggregating rule outputs.
- [Prometheus — Feature flags](https://prometheus.io/docs/prometheus/latest/feature_flags/): version/experimental PromQL features.
