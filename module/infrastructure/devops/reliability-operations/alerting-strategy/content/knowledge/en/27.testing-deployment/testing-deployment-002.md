# Testing Time Intervals, Boundary Thresholds, and Missing Data Series

In the **DEVOPS_ALERTING_STRATEGY** module, an alert rule is only reliable when it responds accurately to timing, thresholds, and input data conditions. A rule might look right on a dashboard yet miss a brief breach, trigger falsely at a boundary threshold, or silently stop evaluating when a metric disappears. This lesson guides testing of three common failure-prone scenarios: evaluation and hold intervals, boundary threshold values, and missing or intermittent data series.

The objective is to prove that alerts transition properly through pending/firing/resolved states, detect lost telemetry, distinguish zero traffic from missing data, and yield repeatable results prior to deployment.

## 1. Identifying Clocks in the Alerting Pipeline

Before writing tests, distinguish the different time intervals. They operate at different layers and are not interchangeable:

| Interval | Component | Meaning |
|---|---|---|
| `scrape_interval` | Prometheus scrape config | Frequency of sampling from targets/exporters |
| `evaluation_interval` | Prometheus rule group | Frequency of evaluating recording rules and alerting rules |
| Range window such as `[5m]` | PromQL | Data window used for computation at each evaluation |
| `for` | Alerting rule | Duration the condition must remain true before the alert transitions from pending to firing |
| `keep_firing_for` | Alerting rule | Duration to keep the alert firing after the expression stops returning an alert instance |
| `group_wait` | Alertmanager | Wait duration before the first notification of an alert group |
| `group_interval` | Alertmanager | Interval for sending updates to a group that has already been notified |
| `repeat_interval` | Alertmanager | Repeat interval while a group still has firing alerts |

`scrape_interval` determines how frequently data becomes available; `evaluation_interval` determines when rules observe that data; the range window determines how much history is used; `for` filters brief conditions; Alertmanager controls notification delivery after an alert is created. When measuring detection latency, you must account for scrape, ingestion, evaluation, and `for`.

## 2. Designing Evaluation Timing and `for` Conditions

Suppose a rule is evaluated every 30 seconds and has `for: 2m`. When the expression first evaluates to true at an evaluation step, the alert enters the pending state. If the expression remains true across evaluations until two minutes have elapsed, the alert transitions to firing. The actual transition timestamp is quantized to `evaluation_interval`; it does not necessarily occur at the exact millisecond of the `for` mark.

Illustrative example:

```text
Evaluation interval: 30s
for: 2m

12:00:00  Expression first becomes true -> pending
12:00:30  Condition still true -> pending
12:01:00  Condition still true -> pending
12:01:30  Condition still true -> pending
12:02:00  Hold duration met -> firing
```

In tests, check both the evaluation step immediately before and at the step meeting `for`. If `for` is not a multiple of the evaluation interval, only the first evaluation after the duration has elapsed can transition to firing. Total detection time also depends on scraping and when data is ingested.

`for` helps prevent pages caused by short spikes, but it can delay alerts for severe incidents. Choose it based on how fast user impact develops and how quickly on-call needs to respond. Do not use a single `for` value across all signals.

### `keep_firing_for` and Flapping Data

`keep_firing_for` keeps an alert in the firing state for a duration after the expression stops returning the alert instance. It is useful when a signal may fluctuate briefly or a condition has just recovered but requires stability confirmation. It is not a missing-data detection mechanism and does not replace alerts for lost telemetry.

If data disappears, the expression may stop returning series, causing the alert instance to drop from the expression result. `keep_firing_for` can temporarily hold firing for an already-firing alert, but a separate rule is needed to alert on missing data. Test pending-then-missing-data, firing-then-missing-data, and firing-then-recovery cases to confirm the state matches your objective.

## 3. Boundary Threshold Testing

Every threshold needs a clearly defined operator and unit. `> 0.05` means it only triggers when the value is strictly greater than 5%; `>= 0.05` includes exactly 5%. This difference can cause an alert to trigger one evaluation earlier or later.

For each rule, build at least three test cases:

- **Below threshold:** value meaningfully lower than the threshold.
- **Exact threshold:** value equal to the threshold according to the metric's and calculation's precision.
- **Above threshold:** value meaningfully higher than the threshold.

For example, if an error ratio threshold is 5%, tests must verify that 4.9%, 5.0%, and 5.1% produce outcomes matching the chosen operator. Do not test only a very high value like 50%; such a test will not catch `>`/`>=` bugs or rounding issues.

### Points to Check Around Thresholds

- **Units:** 0.05 and 5 have different meanings depending on whether the metric represents a fraction or a percentage.
- **Rounding:** dashboards may display 5.0% while the raw value is 4.96% or 5.04%. Alerts should compute on raw values; display formatting is only for readability.
- **Denominator:** an error ratio of 1/1 equals 100% but may not have enough samples to page. Combine with a minimum traffic condition or absolute error count.
- **Zero denominator:** having no requests does not mean the error rate is zero. Division may return no series or produce unhelpful values depending on the expression.
- **Floating-point precision:** floating-point arithmetic and test data generation can cause values theoretically equal to a threshold to diverge slightly. Use deterministic data and inspect the actual computed values.
- **Time window:** a short spike may be smoothed out over a range window; changing the window alters both the result and trigger timing.

## 4. Understanding Range Window Semantics

In PromQL, a range selector such as `[5m]` selects samples in a left-open, right-closed interval: `(t-5m, t]`, where `t` is the evaluation timestamp. A sample located exactly at `t-5m` does not belong to that window. This is an important detail when testing time boundaries.

For example, at evaluation time 12:05:00 with `[5m]`, a sample at exactly 12:00:00 lies on the left boundary and is excluded; samples after 12:00:00 up to 12:05:00 are included. Create tests with samples just before, right at, and just after the boundary to avoid misunderstandings caused by dashboards displaying minute buckets.

Functions like `rate()` and `increase()` need enough samples to compute. If a range window contains only one sample, the expression may return no result. Therefore, the range window must be long enough relative to the scrape interval and actual data; a rule using `[1m]` when scraping every 2 minutes will frequently lack samples.

Do not confuse sample timestamps with evaluation time. Prometheus evaluates the expression at the current evaluation timestamp, while range vectors use samples whose timestamps fall within the past window. When data arrives late or scrapes are interrupted, computed values may reflect an uneven set of samples.

## 5. Distinguishing Zero, No Traffic, and Missing Data

This is one of the most common alerting pitfalls. Three situations have distinct meanings:

| Situation | Observed Data | Meaning |
|---|---|---|
| Valid zero | Series exists and value is 0 | No events recorded within the measurement scope |
| No traffic | Counter does not increase or request rate is 0 | May be normal, or may be an incident if the service is expected to receive traffic |
| Missing data | No matching series/samples or scrapes are not updating | Cannot conclude the signal is zero; telemetry may be lost |

Do not mechanically replace missing data with zero. `or vector(0)` can be useful when an absent metric truly means a count of zero, but it can hide exporter or scrape failures. Use it only when metric semantics and label scope are explicitly defined.

For instance, `sum(rate(http_requests_total[5m]))` may return nothing if no matching series exist. That differs from a present series with a rate of 0. If you want to detect no traffic on a service expected to have traffic, create a separate alert for that condition and specify its operating schedule.

## 6. Detecting Missing or Stale Data Series

Prometheus can mark a series stale when a target disappears or stops exporting samples. Instant vector selectors only return series still valid under staleness and lookback rules; range selectors may still use older samples remaining within their window. Consequently, an expression computing `rate()` may continue returning results for a period after the last scrape, then disappear once older samples fall outside the range window.

Test the following cases:

- Target still exists but scraping fails (`up == 0`).
- Target or series disappears completely, leaving no `up` metric either.
- Exporter scrapes successfully, yet a specific metric is no longer emitted.
- A label changes, causing the old series to vanish and a new series to appear.
- Scraping is interrupted for one or several cycles and then resumes.
- Only one instance or partition lacks data while other instances still report samples.

### Useful Functions

- `absent(metric_selector)` returns a vector when the selector matches no series at evaluation time.
- `absent_over_time(metric_selector[5m])` detects the absence of matching samples across the entire 5-minute window.
- `up == 0` detects a configured target whose scrape failed.
- `count_over_time(metric[5m])` helps inspect the number of samples in the window.
- `present_over_time(metric[5m])` indicates at least one sample exists in the window, useful for checking presence.

Example alert for a target missing `up` samples for 5 minutes:

```promql
absent_over_time(up{job="checkout-api", environment="prod"}[5m])
```

Example detecting a target with continuous scrape failures:

```promql
max_over_time(up{job="checkout-api", environment="prod"}[5m]) == 0
```

Example checking a business metric with no samples for 10 minutes:

```promql
absent_over_time(checkout_requests_total{environment="prod"}[10m])
```

These queries must be adjusted to actual labels and operating schedules. `absent_over_time` may not automatically produce labels like `service`, `team`, or `region` if they cannot be inferred from the selector; add static labels in the alert rule and inspect the final output.

## 7. Avoiding False Alerts When a Service Has No Traffic

Having no new requests can be normal at night, during holidays, or on a low-usage API. To distinguish a healthy quiet pipeline from dead telemetry, use a heartbeat or synthetic check.

A good heartbeat should be updated periodically by a component independent of business metrics and traverse the observability path being verified. Checking only `up == 1` tells you Prometheus scraped the exporter; it does not prove business metrics are being generated properly.

Before setting a no-traffic alert, determine:

- Is the service expected to receive traffic all day or only during specific schedules?
- What is the normal minimum traffic level by hour/day?
- Can safe synthetic requests be used to test critical journeys?
- Does the heartbeat metric share the same instrumentation path as business metrics or have independent failure modes?
- When there is no traffic, is an immediate page required or should it alert only if the heartbeat is also missing?

For scheduled systems, include the schedule in the evaluation condition or use a schedule-run state metric. Do not page on a job simply because its metric has not appeared before the job's expected start time.

## 8. Example Alert Rule and Denominator Check

The following example alerts on a 5xx ratio of 5% or higher when there are at least 100 requests in 5 minutes. Metric names and labels must match actual instrumentation:

```yaml
groups:
  - name: checkout-api.rules
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service, environment) (
              increase(http_requests_total{
                service="checkout-api",
                environment="prod",
                status=~"5.."
              }[5m])
            )
            /
            sum by (service, environment) (
              increase(http_requests_total{
                service="checkout-api",
                environment="prod"
              }[5m])
            )
          ) >= 0.05
          and on (service, environment)
          sum by (service, environment) (
            increase(http_requests_total{
              service="checkout-api",
              environment="prod"
            }[5m])
          ) >= 100
        for: 2m
        labels:
          service: checkout-api
          environment: prod
          severity: warning
          team: payments-platform
        annotations:
          summary: "Checkout API error ratio reached the threshold"
          description: "5xx ratio is {{ $value | humanizePercentage }} over the last 5 minutes."
          runbook_url: "https://runbooks.example.invalid/checkout/error-ratio"
```

The `and on (service, environment)` clause retains the ratio only when the denominator is large enough within the same service and environment. If the denominator is 0 or no series exist, the ratio alert does not conclude health; use a separate alert for no-traffic or missing telemetry when appropriate. The `.invalid` URL is only an illustrative placeholder and must be replaced with a real runbook before deployment.

## 9. Testing Alert Rules with `promtool`

`promtool test rules` lets you construct synthetic sample series, set evaluation intervals, and assert that alerts appear at expected timestamps. It is a regression testing approach for `for`, thresholds, labels, and annotations.

Example rule file `alerts.yml`:

```yaml
groups:
  - name: checkout-api.rules
    interval: 1m
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          (
            sum by (service, environment) (
              rate(http_requests_total{status=~"5.."}[5m])
            )
            /
            sum by (service, environment) (
              rate(http_requests_total[5m])
            )
          ) >= 0.05
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Checkout error ratio is high"
```

Example test file `alerts_test.yml`:

```yaml
rule_files:
  - alerts.yml
evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout-api",environment="prod",status="200"}'
        values: '0+9x10'
      - series: 'http_requests_total{service="checkout-api",environment="prod",status="500"}'
        values: '0+1x10'
    alert_rule_test:
      - eval_time: 6m
        alertname: CheckoutHighErrorRatio
        exp_alerts: []
      - eval_time: 7m
        alertname: CheckoutHighErrorRatio
        exp_alerts:
          - exp_labels:
              service: checkout-api
              environment: prod
              severity: warning
            exp_annotations:
              summary: "Checkout error ratio is high"
```

In this example, the two counter series increase by 9 and 1 unit per minute respectively, producing a 5xx ratio of around 10% once enough samples exist in the window. With a 1-minute evaluation interval and `for: 2m`, the test checks timestamps before and after the condition has persisted long enough. When applying this to a repository, verify sample series syntax and evaluation timing with the `promtool` version in use; adjust `eval_time` if the rule group has an offset or a different evaluation schedule.

### Required Test Cases

- Values below, at, and above the threshold.
- Condition true for shorter than `for`, true for the full `for`, and clearing right before the firing mark.
- Data missing for one scrape cycle, multiple scrape cycles, and disappearing completely.
- One series becoming stale while other series continue reporting data.
- Range windows containing exactly one sample, two samples, and a sample on the exact left boundary.
- Counter resets inside the window and late-arriving data.
- Zero denominator, denominator below minimum threshold, and no series.
- Alert firing then losing data, with and without `keep_firing_for`.

## 10. Designing a Threshold and Timing Test Matrix

A small but deliberate matrix helps catch most boundary bugs:

| Test Dimension | Test Value | Result to Verify |
|---|---|---|
| Threshold | `threshold - epsilon` | Does not fire if using `>` or `>=` appropriately |
| Threshold | Exact `threshold` | Result matches chosen operator |
| Threshold | `threshold + epsilon` | Threshold breach is recognized |
| `for` | Condition true shorter than `for` | Does not transition to firing |
| `for` | Condition true for full duration | Transitions to firing on first valid evaluation |
| `for` | Condition interrupted then reappears | Pending timer behaves according to rule semantics |
| Range window | Sample on exact left boundary | Excluded from range selector |
| Missing data | No series in window | Missing-data alert triggers as designed |
| Scrape failure | Continuous `up == 0` | Target down alert works |
| No traffic | Counter flat but series present | Not mistaken for missing series |
| Recovery | Data returns | Pending/firing/resolved and `keep_firing_for` match expectations |

For `epsilon`, pick a small step that can be represented cleanly in test data. Do not use numbers so tiny that floating-point precision makes results hard to reproduce.

## 11. Investigating Missing Data Across Layers

When an alert fails to fire, investigate layer by layer to avoid fixing the wrong layer:

1. **Target discovery:** is the target still present in service discovery?
2. **Scrape:** does `up` exist and equal 1? Are scrape errors or timeouts recorded?
3. **Exporter:** is the required metric still exported with the expected name/labels?
4. **Ingestion:** is Prometheus ingesting samples, and are timestamps valid and not too old?
5. **Query:** does the selector match actual labels? Does the range window have enough samples? Is division by zero or a vector join dropping series?
6. **Rule evaluation:** is the rule group being evaluated, and are evaluations erroring or delayed?
7. **Alert state:** is the alert inactive, pending, firing, or held firing?
8. **Notification:** did Alertmanager receive the alert, did a route match, and did the receiver deliver it?

Dashboards may still render old samples or continuous lines even after a series stops receiving new data. Check the latest sample timestamp and scrape status rather than looking only at chart lines.

## 12. Controlled Rollout of Changes

Before rolling out a new rule or threshold to production:

- Run `promtool check rules` to validate rule files.
- Run `promtool test rules` with timing, boundary, and missing-data test cases.
- Verify recording rules and metric dependencies are scraped frequently enough for the range window.
- Deploy to staging or canary first; compare firing alerts against real data and incidents.
- Monitor pending duration, firing frequency, no-data alerts, and false positives post-deploy.
- Change one parameter at a time when investigating unexpected behavior to isolate the cause.
- Prepare a rollback and retain the previous rule version.

Do not increase `for` merely to reduce noise if the root cause is missing data; likewise, do not replace missing series with zero to make alerts disappear. Every change must preserve the ability to distinguish a healthy service, a service with no traffic, and a monitoring system with no data.

## 13. Acceptance Checklist

- [ ] `scrape_interval`, `evaluation_interval`, range window, and `for` are explicitly documented.
- [ ] Expected detection latency accounts for scrape, ingestion, and evaluation.
- [ ] Operator `>` or `>=` matches threshold requirements.
- [ ] Tests exist for below, at, and above threshold.
- [ ] Tests exist immediately before, at, and after the `for` mark.
- [ ] Tests exist for samples on the exact range selector boundary.
- [ ] Tests exist for scrape failure, stale series, missing metric, and no traffic.
- [ ] Telemetry loss detection is independent of business metrics.
- [ ] Zero denominators and low traffic are handled intentionally.
- [ ] `keep_firing_for` is tested separately and does not replace missing-data alerts.
- [ ] Both `promtool check rules` and `promtool test rules` pass.
- [ ] Post-deployment dashboards monitor sample age, rule evaluation, and alert state.

## Conclusion

Timing and data testing must cover both true conditions and cases without sufficient data to evaluate. Distinguish scrape, evaluation, range window, `for`, and notification delivery time; test values below, at, and above thresholds; simulate boundary samples, stale series, and disappearing metrics. When missing data is detected separately and pending/firing/resolved states are tested with deterministic data, alerts become much more reliable in real environments.
