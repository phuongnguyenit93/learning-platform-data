# Testing Rules with Sample Time-Series Data Using `promtool`

An alert rule can look reasonable when reading its PromQL yet still fire at the wrong time, fail to fire when data is missing, or stay pending longer than expected. Running `promtool check rules` alone only verifies syntax and partial rule validity; it does not prove that the alert condition behaves properly over time. To test behavior, you must supply metric sample sequences over time, let the Prometheus rule engine evaluate them, and compare the resulting alerts or PromQL outputs against expected results.

`promtool test rules` supports writing repeatable time-based scenarios for alerting rules and recording rules. You can test a target going down, how long `for` keeps an alert pending before firing, how the alert resolves when metrics recover, how labels/annotations render, and whether expressions handle edge cases properly. These tests catch bugs before rules are loaded into production.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish rule syntax validation from time-series behavioral testing.
- Organize rule files and test fixtures for `promtool test rules`.
- Describe sample series using `input_series`, `interval`, and `values`.
- Verify alert firing, pending, resolution, labels, and annotations.
- Test PromQL expressions using `promql_expr_test`.
- Design tests for thresholds, `for`, missing data, multiple instances, and counter resets.
- Run tests locally and integrate them into CI with the matching Prometheus version.
- Understand `promtool`'s limits and supplement it with routing/delivery testing at the Alertmanager layer.

## 1. How Do `promtool check rules` and `promtool test rules` Differ?

The two commands answer two different questions:

| Command | Purpose | What it catches | What it cannot prove |
|---|---|---|---|
| `promtool check rules` | Validate rule files | Invalid YAML/PromQL syntax, certain structural and expression errors | Whether alerts fire at the right time on real data |
| `promtool test rules` | Evaluate rules over sample series | Firing/resolved logic, `for`, labels, annotations, expression values at specific timestamps | Alertmanager routes, inhibition, receiver APIs, or notification delivery to responders |

A syntactically valid rule can still be logically flawed. For instance, `error_ratio > 0.05` might fire when only one request out of two fails; or an `up == 0` rule might fail to detect a vanished target because its series disappears. Time-series tests turn those expectations into repeatable scenarios.

## 2. Test File Structure

A test file typically declares the rule files to load, evaluation interval, and test list:

```yaml
rule_files:
  - alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series: []
    alert_rule_test: []
    promql_expr_test: []
```

Meaning of each section:

- `rule_files`: list of files containing alerting/recording rules to test.
- `evaluation_interval`: rule evaluation cadence during the test.
- `tests`: independent test scenarios.
- `interval`: spacing between samples in that scenario; if omitted, the test uses the default for your `promtool` version.
- `input_series`: sample metric series and labels over time.
- `alert_rule_test`: verifies which alerts exist at a given `eval_time`, along with expected labels/annotations.
- `promql_expr_test`: verifies the value of a PromQL expression at a given point in time.

Place test files in a test directory in the repository and reference rule files using relative paths matching the working directory when running the command. In CI, fix the working directory so tests do not pass locally yet fail in the pipeline.

## 3. Creating a Sample Rule to Test

Suppose we want to alert when an API target fails scrapes continuously for 5 minutes. Rule file `alerts.yml`:

```yaml
groups:
  - name: api-availability
    rules:
      - alert: ApiTargetDown
        expr: up{job="api"} == 0
        for: 5m
        labels:
          severity: page
          team: platform
        annotations:
          summary: "API target is down"
          description: "Target {{ $labels.instance }} is unavailable."
```

This rule creates an alert for each `up` series in job `api` whose value equals `0`. State starts as `pending`; if the condition remains true for 5 full minutes, the alert transitions to `firing`. If the condition clears before 5 minutes elapse, the alert does not fire.

To write strong tests, first state expectations explicitly:

- When `up=1`, no alert exists.
- When `up=0` initially, the alert is `pending`.
- If `up=0` continuously for 5 minutes, the alert fires.
- If `up` returns to `1` before 5 minutes elapse, the alert does not fire.
- Once firing, if `up` returns to `1`, the alert resolves on the next evaluation.
- Labels and annotations match what routing and responders need.

## 4. Understanding Sample Series in `input_series`

`input_series` declares a time series with a metric name, labels, and values per `interval`:

```yaml
input_series:
  - series: 'up{job="api", instance="api-1"}'
    values: '1 0 0 0 0 0 0'
```

With `interval: 1m`, values land at `0m`, `1m`, `2m`, and every minute thereafter. In this example, the target starts `up`, then drops to `0` and stays there.

Common value notations:

| Notation | Meaning |
|---|---|
| `1 1 0 0 0` | Explicit sample per interval |
| `0+1x5` | Starts at 0, increments by 1 per sample, repeated 5 times using `promtool` shorthand |
| `_` | No sample at that position |
| `stale` | Marks sample as stale per Prometheus test syntax |

Shorthand keeps long series compact, though when testing time-sensitive logic, listing values explicitly is often easier to read. Verify `values` syntax against the `promtool` version pinned in your project.

Each series must include enough labels to simulate the dimensions used by the rule. If an expression groups by `service` and `region`, the test must supply both labels; otherwise, the test may miss join or aggregation bugs.

## 5. Testing That an Alert Fires Only After `for`

Create test file `alerts_test.yml`:

```yaml
rule_files:
  - alerts.yml

evaluation_interval: 1m

tests:
  - interval: 1m
    input_series:
      - series: 'up{job="api", instance="api-1"}'
        values: '1 0 0 0 0 0 0'

    alert_rule_test:
      - eval_time: 5m
        alertname: ApiTargetDown
        exp_alerts: []

      - eval_time: 6m
        alertname: ApiTargetDown
        exp_alerts:
          - exp_labels:
              instance: api-1
              job: api
              severity: page
              team: platform
            exp_annotations:
              summary: "API target is down"
              description: "Target api-1 is unavailable."
```

Because the first sample at `0m` has `up=1`, the condition first becomes true at `1m`. At `5m`, the condition has only persisted for 4 minutes, short of `for: 5m`. At `6m`, the condition has persisted for 5 full minutes, so the alert is expected to fire.

`exp_labels` includes labels from the input series plus labels declared in the rule. `alertname` is specified separately in the `alertname` field and does not need to be repeated in `exp_labels`. `exp_annotations` checks rendered template output. If an annotation includes dynamic values, provide deterministic labels/samples so output is predictable.

## 6. Testing Resolution When Metrics Recover

Tests must confirm alerts do not stay firing after the condition clears. For the rule above, the sample series can return `up` to `1` after firing:

```yaml
tests:
  - interval: 1m
    input_series:
      - series: 'up{job="api", instance="api-1"}'
        values: '1 0 0 0 0 0 0 1'

    alert_rule_test:
      - eval_time: 6m
        alertname: ApiTargetDown
        exp_alerts:
          - exp_labels:
              instance: api-1
              job: api
              severity: page
              team: platform
            exp_annotations:
              summary: "API target is down"
              description: "Target api-1 is unavailable."

      - eval_time: 7m
        alertname: ApiTargetDown
        exp_alerts: []
```

At `6m`, the alert is firing. At `7m`, `up=1`, so the expression no longer returns an alert instance and the test expects an empty list. This checks rule state after recovery. Whether Alertmanager dispatches a resolved notification to a receiver still requires separate testing at the Alertmanager layer.

If a rule uses `keep_firing_for`, add tests covering the duration it remains firing after the expression stops evaluating to true. Syntax and behavior depend on the Prometheus version; CI should run the same version as production.

## 7. Testing Multiple Instances and Labels

Alerts are typically created per label set. Testing multiple targets catches aggregations that accidentally merge or drop an instance:

```yaml
tests:
  - interval: 1m
    input_series:
      - series: 'up{job="api", instance="api-1", region="ap-southeast-1"}'
        values: '1 0 0 0 0 0 0'
      - series: 'up{job="api", instance="api-2", region="ap-southeast-2"}'
        values: '1 1 1 1 1 1 1'

    alert_rule_test:
      - eval_time: 6m
        alertname: ApiTargetDown
        exp_alerts:
          - exp_labels:
              instance: api-1
              job: api
              region: ap-southeast-1
              severity: page
              team: platform
            exp_annotations:
              summary: "API target is down"
              description: "Target api-1 is unavailable."
```

Only `api-1` is down; `api-2` stays healthy and must not appear in the results. This test is critical when rules use labels to route by `region` or `service`. If a rule change introduces an aggregation that drops `region`, verify whether that was intentional or breaks alert routing.

## 8. Testing PromQL Expressions with `promql_expr_test`

`promql_expr_test` checks the output of an expression at `eval_time`. Example calculating error ratio by service from two counters:

```yaml
tests:
  - interval: 1m
    input_series:
      - series: 'http_requests_total{service="checkout", code="500"}'
        values: '0 10 20 30 40 50'
      - series: 'http_requests_total{service="checkout", code="200"}'
        values: '0 90 180 270 360 450'

    promql_expr_test:
      - expr: |
          sum by (service) (
            rate(http_requests_total{code="500"}[5m])
          )
          /
          sum by (service) (
            rate(http_requests_total[5m])
          )
        eval_time: 5m
        exp_samples:
          - labels: '{service="checkout"}'
            value: 0.1
```

Over the 5-minute window, the `500` counter increases by 50 and total requests increase by 500, so the expected ratio is `0.1` (10%). This test verifies both math and output labels. Add tests with multiple services/regions to ensure `sum by` preserves required routing dimensions.

For expressions that can return an empty vector, test both data-present and data-absent cases. An empty vector is not `0`; alerts may stay silent when series disappear. If missing series must be detected, test `absent()` or comparisons against expected inventory separately.

## 9. Testing Missing Data and Disappearing Series

A common mistake is writing an alert that checks only `metric == 0`, when an unscrapeable metric vanishes entirely. For example, `up == 0` catches targets that can be queried/attempted but fail scraping; it does not necessarily catch targets removed from service discovery.

Cases that deserve dedicated tests:

- Series exists with value `0`.
- Series exists with normal values.
- Series is missing samples at one or more timestamps.
- Series is marked `stale`.
- Entire metric selector returns no series.
- Only one instance/partition disappears while others remain present.

With `absent(up{job="api"})`, tests should verify whether any series still matches the selector. To detect a specific missing target from an expected list, compare against expected target inventory; job-wide `absent()` only fires when zero series match the selector.

Do not automatically turn missing data into zero. `or vector(0)` can help in certain calculations, but can hide scrape outages if no separate telemetry alert exists.

## 10. Testing Thresholds and Compound Conditions

For rules with multiple conditions, test every branch:

- Metric just below threshold.
- Metric equal to threshold when using `>` vs. `>=`.
- Metric above threshold while traffic is below minimum.
- Metric above threshold and traffic is sufficient.
- One label dimension matches while another does not.
- One condition holds while the paired condition is false.

Example rule:

```yaml
- alert: CheckoutErrorRatioHigh
  expr: |
    (
      sum by (service, region) (
        rate(http_requests_total{code=~"5.."}[5m])
      )
      /
      sum by (service, region) (
        rate(http_requests_total[5m])
      )
    ) > 0.05
    and on (service, region)
    sum by (service, region) (
      rate(http_requests_total[5m])
    ) > 1
  for: 5m
  labels:
    severity: page
```

Tests must prove that high error ratio with low traffic does not page, whereas high ratio with sufficient traffic goes pending and fires after 5 minutes. Add a separate test with another `service`/`region` to ensure `and on (service, region)` never mismatches series.

## 11. Testing Counter Resets, Histograms, and Time Windows

PromQL functions like `rate()` and `increase()` need testing with representative series:

- Steadily increasing counters.
- Counter resets back to `0` after restarts.
- Insufficient samples in the range vector.
- Gaps or `stale` samples.
- Increasing histogram buckets maintaining valid cumulative bucket relationships.
- Evaluation windows with sparse samples or low traffic.

`rate()` is built to handle counter resets, yet tests should verify your actual expression does not break due to label changes, scrape gaps, or wrong aggregation order. For histograms, validate bucket metric names, `le` labels, and aggregation prior to `histogram_quantile()`.

Do not test only a single convenient timestamp. An expression can look fine at `5m` and fail when a counter resets or a new series appears at `6m`.

## 12. Verifying Alert Labels and Annotations

Alert labels drive grouping, routing, and inhibition. Annotations surface information for responders. Tests should assert:

- `severity`, `team`, `service`, `environment`, and `region` hold expected values.
- Routing labels are not accidentally stripped during aggregation.
- Templates such as `{{ $labels.instance }}` render properly.
- Annotations include required `summary`, `description`, and runbook links.
- High-cardinality values are not placed in labels solely for display; use annotations for dynamic details.

For instance, an alert with valid labels whose annotation omits the instance may still route properly, yet leave the responder struggling to spot which target failed. Check both parts so alerts are both routable and actionable.

## 13. Organizing Tests by Behavioral Matrix

A test suite should focus on behavior and boundary conditions rather than a single "happy path" test.

| Test category | Input data | Expectation |
|---|---|---|
| Normal | Metrics within healthy range | Not firing |
| Brief breach | Metric breaches then recovers before `for` | Not firing |
| Sustained breach | Metric breaches continuously for `for` | Fires at expected timestamp |
| Recovery | Metric returns to normal | Resolves per rule semantics |
| Multiple instances | One target unhealthy, another healthy | Only unhealthy target fires |
| Low traffic | High ratio with tiny denominator | Does not page if minimum traffic is required |
| Missing data | Empty/stale/disappeared series | No-data behavior explicitly verified |
| Counter reset | Counter drops back to `0` | `rate`/`increase` produces valid rate |
| Label mismatch | Missing or differing `service`/`region` | No misrouting or improper aggregation |
| Template | Sample labels and annotations provided | Content renders properly |

Document the operational rationale for each test. For example, "does not fire when breaching for under 5 minutes" matters to prevent paging on brief spikes; "fires after 5 minutes" ensures `for` does not delay alerts excessively.

## 14. Running `promtool` Locally

After creating rule and test files, run syntax checks first, then unit tests:

```bash
promtool check rules rules/alerts.yml
promtool test rules rules/alerts_test.yml
```

If a test file references multiple rule files, check every path in `rule_files`. Run commands from the repository's designated working directory or use matching relative paths. When running multiple test files, pass the file list according to the syntax supported by your `promtool` version.

When a command fails:

1. Read the failing test name, `alertname`, and `eval_time`.
2. Compare `exp_alerts` with actual labels/annotations.
3. Inspect samples immediately before and after the failing timestamp.
4. Check `for`, `evaluation_interval`, test `interval`, and PromQL windows.
5. Check labels after aggregation and `on`/`ignoring` joins.
6. Fix the test fixture or rule to match intended semantics; never alter expected outputs merely to make tests green without verifying logic.

An `exp_alerts` mismatch may point to a buggy rule, or to a test assuming the wrong timestamp or missing a label. Inspect both sides.

## 15. Integrating Rule Testing into CI

CI should run at minimum:

```bash
promtool --version
promtool check rules rules/*.yml
promtool test rules tests/*.yml
```

Globbing and shell path expansion depend on the CI environment; on PowerShell or Windows runners, pass file lists in a way the runner supports. Pin the Prometheus/`promtool` version or container image to match production so parser differences and feature mismatches do not slip in.

A practical pipeline:

1. Lint/format YAML and verify file structure.
2. Run `promtool check rules` on all rule files.
3. Run `promtool test rules` on all test fixtures.
4. Save test output as artifacts on failure.
5. Block merges if tests fail or test fixtures are not updated alongside rules.
6. After deploy, verify Prometheus loads the rules cleanly and check live alert states.

Do not run CI tests with a newer `promtool` version than production without an upgrade plan. A rule could validate under a newer `promtool` yet fail on the version running in production.

## 16. Limits of `promtool` and Next Testing Layers

`promtool test rules` tests Prometheus rule evaluation over sample data. It does not test:

- Alertmanager route trees and `continue`.
- Live grouping, `group_wait`, `group_interval`, and `repeat_interval`.
- Inhibition, silences, and receiver integrations.
- Webhook/API authentication, rate limits, retries, or delivery.
- Notifications reaching the right on-call channel, ticket queue, or incident system.
- Dashboards, runbook links, or responder permissions.

Therefore, divide testing into layers:

| Layer | How to test |
|---|---|
| Prometheus rules | `promtool check rules`, `promtool test rules` |
| Alertmanager config | `amtool check-config` |
| Route matching | `amtool config routes test` with representative label sets |
| Notification integration | Staging receiver/mock webhook and delivery tests |
| On-call workflow | End-to-end drills from firing, acknowledge, resolved to incident updates |

A passing rule test suite is a necessary prerequisite, not proof that the entire alerting path works.

## 17. Common Mistakes

- **Running only `check rules`:** syntax passes while firing timing is wrong. Add time-series tests.
- **Not testing `for`:** alerts may fire too early or too late. Test right before and right after the threshold duration.
- **Testing only one series:** misses label/aggregation bugs across multiple instances. Supply multiple label sets.
- **Confusing missing series with zero:** alerts fail to detect vanished targets. Test `absent()` and inventory checks.
- **Not testing recovery:** alerts may fail to resolve as expected. Include recovery samples.
- **Missing or extra expected labels:** tests fail or miss lost routing labels. Check labels post-expression and post-rule.
- **Test fixture `interval` misaligned with `evaluation_interval`:** leads to wrong conclusions on `for` and range vectors. Align sample timestamps and evaluation cadence explicitly.
- **Testing only the happy path:** misses low traffic, counter resets, stale data, or flapping. Use a scenario matrix.
- **Running a different `promtool` version than production:** causes syntax/feature discrepancies. Pin versions in CI.
- **Assuming `promtool` tests Alertmanager:** misses broken routes and receivers. Add tests per layer.

## 18. Checklist Before Merging an Alert Rule

- [ ] Rule file passes `promtool check rules`.
- [ ] Normal-state and firing-condition tests exist.
- [ ] Boundary tests immediately before/after `for` exist.
- [ ] Recovery/resolution tests exist.
- [ ] Multi-instance and routing-label tests exist.
- [ ] Threshold boundary and low-traffic tests exist if the rule uses ratios.
- [ ] Missing/stale series tests exist if metrics can disappear.
- [ ] Counter reset/range-vector tests exist if using `rate` or `increase`.
- [ ] Labels and annotations are verified after template rendering.
- [ ] Tests use the right evaluation interval and a `promtool` version compatible with production.
- [ ] CI runs both check and test, saving output on failure.
- [ ] Routes, inhibition, receivers, and notifications are tested in separate layers.

### Applied Exercise

An `ApiTargetDown` rule uses `up{job="api"} == 0` with `for: 5m`. An engineer writes a test with `interval: 1m`, input series `1 0 0 0 0 0 0`, and expects the alert to fire at `eval_time: 5m`. The test fails because no alert is firing. Upon inspection, the target first goes down at the `1m` sample.

Answer the following:

1. Why is expecting the alert to fire at `5m` incorrect?
2. How should states at `5m` and `6m` be asserted?
3. What test addition confirms the alert resolves after `up` returns to `1`?
4. Why does this test not prove a resolved notification reached the right receiver?

**Suggested answers:** The condition first becomes true at `1m`, so by `5m` it has only persisted for 4 minutes; `for: 5m` completes at `6m`. Expect `exp_alerts: []` at `5m`, and expect the alert with matching labels/annotations at `6m`. Append a sample where `up` returns to `1` after firing and assert `exp_alerts: []` on the next evaluation. `promtool` only tests rule evaluation; test Alertmanager routes and receivers separately to verify resolved delivery.

## Conclusion

Testing rules with sample time-series data turns operational expectations into repeatable scenarios. Use `input_series` to simulate metrics, `alert_rule_test` to check firing/resolved states and labels/annotations, and `promql_expr_test` to verify calculations. Cover `for`, threshold boundaries, missing data, multiple instances, counter resets, and recovery. Run both `promtool check rules` and `promtool test rules` in CI with a production-compatible version, then test Alertmanager and receivers in their own layers to validate the entire alerting path.
