# Using Recording Rules for Controlled Calculation Reuse

A monitoring system often needs the same calculation in multiple places: dashboards showing request rates, alerts based on error ratios, SLO reporting, and trend analysis. If each place writes a slightly different query, teams can receive inconsistent results, waste query resources, and struggle to maintain definitions when metrics change. Prometheus recording rules solve this by evaluating a PromQL expression on a schedule and storing the result as a new time series for reuse.

In the DEVOPS_ALERTING_STRATEGY operational alerting strategy, recording rules help standardize calculations for service health, SLIs, SLOs, and user impact. However, pre-recording does not automatically make a query more accurate. A flawed rule propagates errors to every dashboard and alert that consumes it. You must clearly design semantics, labels, units, time windows, dependency ordering, and testing before broad adoption.

After this lesson, you will be able to:

- Explain how recording rules differ from alerting rules.
- Write rule groups to precompute counter rates, error ratios, and aggregations.
- Name recorded metrics consistently by aggregation level and transformations.
- Design output labels so downstream queries match series properly.
- Order dependent rules and select appropriate evaluation intervals.
- Identify risks around cardinality, missing data, semantic changes, and storage costs.
- Validate rules with `promtool` and compare results against the original queries before switching dashboards or alerts to recorded metrics.

## 1. What problem do recording rules solve?

A PromQL expression may perform multiple steps: selecting time series, calculating counter rates, grouping by service, dividing error ratios, and applying conditions. If multiple dashboards and alerts run that complex expression concurrently, Prometheus must repeat the computation for each query.

Recording rules evaluate an expression at a configured interval and save the result under a new metric name. Dashboards and alerts can query the precomputed metric instead of repeating the full calculation.

For example, multiple consumers need the request rate by service:

    sum by (service) (
      rate(http_requests_total{job="checkout"}[5m])
    )

You can record the result with a rule:

    groups:
      - name: checkout-recording
        interval: 30s
        rules:
          - record: service:http_requests:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total{job="checkout"}[5m])
              )

Once the rule is evaluated, Prometheus stores new samples under `service:http_requests:rate5m`. Dashboards can use a short query:

    service:http_requests:rate5m

Alerts can also use the same metric to compare against a minimum traffic threshold or combine it with an error ratio.

Recording rules offer three primary benefits:

- **Reusability:** a single definition is shared across multiple dashboards, alerts, and reports.
- **Performance:** expensive calculations are precomputed periodically rather than repeated every time a user opens a dashboard or an alert evaluates.
- **Consistency:** consumers share the exact same definition, window, and aggregation method.

These benefits are realized only when rules are designed and managed like a data contract. Metric names, labels, units, and semantics must be clear enough for downstream consumers to understand what they are reading.

## 2. Recording rules vs. alerting rules

Both live in rule files and are organized into groups, but they serve different purposes:

| Property | Recording rule | Alerting rule |
|---|---|---|
| Primary fields | `record` and `expr` | `alert` and `expr` |
| Output | A new stored time series | An alert state when the expression matches |
| Purpose | Precompute and reuse data | Detect actionable conditions |
| Persistence / duration | Evaluated at the group's interval | Can use `for` to wait for a sustained condition |
| Additional metadata | Output series labels | Alert labels and annotations |
| Consumers | Dashboards, alerts, reports, other queries | Alertmanager or routing systems |

Example recording rule:

    - record: service:http_requests:rate5m
      expr: |
        sum by (service) (
          rate(http_requests_total[5m])
        )

Example alerting rule:

    - alert: CheckoutHighRequestErrorRatio
      expr: service:http_error_ratio:rate5m > 0.03
      for: 5m
      labels:
        severity: page
      annotations:
        summary: Checkout error ratio is high

A recording rule stores a measurement. An alerting rule evaluates that measurement to decide when notification is required. Do not give recording rules names that look like alert names, and do not treat a recording rule as if it already performs routing or notification.

## 3. Rule group structure

A rule file contains one or more `groups`. Each group has a name, may specify its own evaluation `interval`, and contains a list of recording or alerting rules.

Basic structure:

    groups:
      - name: example-recording
        interval: 30s
        rules:
          - record: service:requests:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total[5m])
              )

Components:

- **name:** group name, which should reflect its scope or purpose, such as `checkout-recording` or `api-slo-recording`.
- **interval:** how often rules in the group are evaluated. If omitted, Prometheus uses the global evaluation interval.
- **record:** the new metric name storing the result.
- **expr:** the PromQL expression evaluated on each run.
- **labels:** extra or overridden labels on the output series if needed; use carefully so original label semantics are not altered.

A group can contain multiple rules. Rules within the same group are evaluated sequentially in declaration order at the same evaluation timestamp. Therefore, a later recording rule can use the result of an earlier rule in the same group. Across different groups, do not rely on cross-group evaluation ordering for synchronous dependencies; separate groups can be evaluated independently.

If rule B depends on rule A within the same evaluation cycle, the controllable approach is to place them in the same group with A declared before B. If split across groups, accept and test for the update lag between runs, or design rules so they do not depend on unguaranteed ordering.

## 4. Naming conventions for recorded metrics

A recorded metric name should convey the aggregation level, base metric, and transformations. A common convention is:

    level:metric:operations

Examples:

- `service:http_requests:rate5m`
- `service:http_request_errors:rate5m`
- `service:http_error_ratio:rate5m`
- `instance:cpu_usage:ratio5m`
- `cluster:memory_working_set_bytes:sum`

Where:

- **level:** aggregation tier or scope such as `instance`, `service`, `cluster`, `region`.
- **metric:** the quantity being measured, keeping enough of the original name to be recognizable.
- **operations:** transformations such as `rate5m`, `sum`, `ratio`, or `quantile`.

The name should let readers understand what data the metric represents without immediately opening the rule file. When a time window is part of the meaning, include it in the name, such as `rate5m` or `rate1h`. If the calculation is a ratio, name it to reflect `ratio` rather than using a `rate` suffix that misleads readers into thinking it is a per-second rate.

Units must remain consistent. A metric ending in `_bytes` should represent bytes; a metric ending in `_seconds` should represent seconds. A byte-per-second rate should be named clearly as `bytes_per_second` or follow an agreed internal metric convention. Never change units while keeping the old name, as consumers will misinterpret it.

Do not reuse one recorded metric name for two expressions with different meanings. If the definition changes substantially—for example, from request rate at the gateway to completed requests at the application—consider creating a new name. Historical series under the old name remain; writing data with different semantics under the same name causes dashboards to stitch together incompatible periods.

## 5. Complete example: standardizing request rate and error ratio

Suppose the `checkout` application exposes the counter `http_requests_total` with `service`, `job`, `instance`, and `code` labels. Operations needs three shared calculations:

1. Total request rate by service.
2. Total 5xx response rate by service.
3. 5xx error ratio over total requests.

You can define:

    groups:
      - name: checkout-service-metrics
        interval: 30s
        rules:
          - record: service:http_requests:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total{job="checkout"}[5m])
              )

          - record: service:http_request_errors:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total{
                  job="checkout",
                  code=~"5.."
                }[5m])
              )

          - record: service:http_error_ratio:rate5m
            expr: |
              service:http_request_errors:rate5m
              /
              service:http_requests:rate5m

All three rules reside in the same group. The two rate rules are declared first; the ratio rule follows and consumes their results. Output series are all aggregated by `service`, so division matches on the `service` label properly.

Dashboards can use `service:http_requests:rate5m` for RPS and `service:http_error_ratio:rate5m` for the error ratio. Alerts can use the exact same recorded metrics:

    groups:
      - name: checkout-service-alerts
        rules:
          - alert: CheckoutHighErrorRatio
            expr: |
              service:http_error_ratio:rate5m > 0.03
              and on (service)
              service:http_requests:rate5m > 5
            for: 5m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout error ratio is high
              description: Verify request volume, affected routes and dependencies.

In this example, the alert fires only when the error ratio exceeds 3% and the request rate is greater than 5 requests per second. These values are illustrative; tune them according to actual SLOs, traffic, and impact.

Understand that division may yield no series if the denominator does not exist. If the denominator equals 0, the result can be `NaN` or unsuitable for alerting. Do not automatically convert this case to 0% errors, as that equates having no requests with every request succeeding. Maintain separate policies for no traffic, low traffic, and telemetry failures.

## 6. Controlled output label design

Labels define a time series' identity. Recording rules can aggregate, retain, or add labels. This is a critical part of the data contract.

Example:

    sum by (service, region) (
      rate(http_requests_total[5m])
    )

The output retains `service` and `region`. If dashboards need a service-wide view across all regions, create another recording rule aggregating only by `service`. Do not keep overly granular labels in one metric and force every consumer to re-aggregate when standardization belongs in the recording layer.

Key principles:

- Keep labels required for operational questions: `service`, `region`, `environment`, or `instance` depending on the aggregation level.
- Drop unnecessary labels during aggregation to reduce cardinality.
- Never put `request_id`, `user_id`, `session_id`, `trace_id`, or dynamic URLs into recorded series.
- Use identical label sets on numerator and denominator before dividing ratios.
- Avoid adding static labels that collide with existing label names unless explicitly intended.
- Do not mix `production` and `staging` environments in the same series if dashboards or alerts need them separated.
- Keep `instance` only when instance-level investigation or routing is needed; if the goal is a service-wide SLO, aggregate at the `service` level.

If a recording rule adds extra `labels`, note that they are applied to the result and can overwrite existing labels of the same name. For example, adding `team=checkout-oncall` can help routing, whereas adding a `service` label that conflicts with the `service` produced by the expression compromises accuracy. Never use rule `labels` to patch logic flaws in the aggregation.

### Cardinality and storage costs

Recording rules write new samples on every evaluation interval. If an expression returns tens of thousands of series, the rate of newly written samples per minute scales accordingly. A rule can speed up dashboard queries while increasing TSDB storage and ingestion overhead.

Before recording, ask:

- How many series will the output produce?
- Are all input labels truly needed?
- Can we aggregate at `service`, `region`, or `cluster` rather than `instance`/`endpoint`/`user`?
- Is the rule used by enough consumers frequently enough to justify storage costs?
- Does a similar rule already exist in the system?

Recording rules do not reduce cardinality automatically. Only proper aggregation expressions and label selection reduce output series counts.

## 7. Dependency ordering and evaluation intervals

When multiple recording rules depend on each other, design a clear order.

For example:

- Rule A computes request rate.
- Rule B computes error rate.
- Rule C divides B by A to produce error ratio.
- Rule D uses error ratio and request rate to compute an SLO condition.

When dependent rules are placed in the same group, declare A and B before C, and C before D. Rules within a group run sequentially at the same evaluation timestamp.

Do not split A, B, and C across separate groups and assume they all finish together. Each group has its own schedule and evaluation loop. If one group is delayed or fails, consumers may read staler samples than expected.

The evaluation interval must also match the range window. For example, a `rate5m` recorded every 30 seconds writes one point every 30 seconds, while each point still reflects the average over the trailing 5 minutes. A 5-minute window does not mean the rule runs only once every 5 minutes.

Factors to consider:

- **Scrape interval:** how often source data is collected.
- **Rule evaluation interval:** how often the recording rule is evaluated.
- **Range window:** the span of input data used by `rate` or aggregation functions.
- **Query freshness:** are the latest recorded samples fresh enough for alerts and dashboards?
- **Rule evaluation duration:** does the group finish before the next interval starts?

If rule evaluation duration routinely exceeds the interval, evaluation lag occurs. Inspect Prometheus logs and self-monitoring metrics to identify expensive groups. Increasing the interval reduces load, but also makes recorded samples update more slowly.

## 8. Choosing the right expression for each metric type

Recording rules do not alter the semantics of source metrics. Choose functions matching the data type:

- Total request counters: use `rate()` for rates or `increase()` for total growth in a window.
- Total error counters: compute `rate` per time series before `sum`.
- Queue depth gauges: use current value, `avg_over_time()`, `max_over_time()`, or `deriv()` depending on the question.
- Latency histograms: aggregate buckets with `le` preserved before calling `histogram_quantile()`.
- Ratios: compute numerator and denominator with identical label scope, window, and units.

Example recording p95 latency:

    - record: service:http_request_duration_seconds:p95
      expr: |
        histogram_quantile(
          0.95,
          sum by (le, service) (
            rate(http_request_duration_seconds_bucket[5m])
          )
        )

Preserving the `le` label in the aggregation is mandatory so `histogram_quantile()` has buckets. If `le` is dropped, the query loses the bucket distribution needed to estimate the quantile.

Example recording maximum queue depth over 5 minutes:

    - record: service:queue_depth:max5m
      expr: |
        max by (service) (
          max_over_time(queue_depth[5m])
        )

This is the highest queue depth observed in the 5-minute window, not the rate at which the queue is growing. The metric name should clearly reflect the operation so consumers do not misinterpret it.

## 9. Using recording rules in alerts and dashboards

Recording rules should act as a standardized data layer. Dashboards and alerts should share the same recorded metrics whenever they require the same definition.

Dashboard examples:

- RPS panel uses `service:http_requests:rate5m`.
- Error ratio panel uses `service:http_error_ratio:rate5m`.
- p95 panel uses `service:http_request_duration_seconds:p95`.

Alert example:

    - alert: CheckoutHighErrorRatio
      expr: |
        service:http_error_ratio:rate5m > 0.03
        and on (service)
        service:http_requests:rate5m > 5
      for: 5m
      labels:
        severity: page
        team: checkout-oncall
      annotations:
        summary: Checkout error ratio is high
        description: Check the checkout SLI and affected dependencies.

This prevents dashboards and alerts from redefining formulas in conflicting ways. If a window or error definition changes, you can update the recording rule and verify shared consumers.

However, do not create recording rules for every trivial expression. A lightweight, single-use query that is easy to understand can live directly in a dashboard or alert. Prioritize recording complex calculations, frequently reused expressions, or semantics that must stay uniform across many consumers.

## 10. Managing semantic changes and compatibility

A recorded metric is a data interface for dashboards, alerts, and reports. When modifying an expression, assess the impact on all consumers.

Changes that can remain compatible:

- Optimizing PromQL while preserving definition, units, and labels.
- Adjusting expression syntax while producing identical semantic output.
- Fixing syntax issues without changing intended meaning.

Changes that break compatibility:

- Switching from requests received at the gateway to requests completed in the application.
- Changing the window from `rate5m` to `rate1h` while keeping the same metric name.
- Changing 4xx/5xx error classification.
- Changing aggregation level from `service` to `region` or `instance`.
- Changing units from milliseconds to seconds.
- Removing or adding labels that alter series matching.

When semantics change, create a new recorded metric whose name reflects the new definition. Run both in parallel during verification, migrate dashboards and alerts, and retire the old metric through a controlled change process. Never write two different semantics under the same name just to avoid updating consumers.

Rule documentation should list owner, source metrics, definition, units, output labels, window, and key consumers. If a rule supports an SLO, link it to the SLI/SLO definition it implements.

## 11. Handling no data and rule failures

A recording rule may produce no samples in an evaluation cycle if its expression returns no series. Causes include:

- Targets are not being scraped.
- Series disappeared due to label or service discovery changes.
- The denominator has no data.
- The range vector lacks enough samples for `rate()`.
- Source metrics were renamed or exporters stopped emitting them.
- The expression errored or the group did not complete.

Do not automatically replace every empty result with 0. Zero is a measured value; no data is the absence of evidence. The two states have different meanings.

Monitor:

- Target health via `up`.
- Presence of critical source metrics.
- Freshness of recorded samples.
- Rule group evaluation errors and durations.
- Output series count compared to expectations.
- Zero denominators and low-traffic conditions.

If a recording rule stops updating, dashboards may display stale data as if it were current if viewers do not check timestamps. Design dashboards and alerts to surface stale data.

## 12. Testing and rolling out recording rules

Before broad adoption, verify syntax, numeric outputs, and behavior under anomalous data.

### Syntax verification

Use `promtool` matching or compatible with your running Prometheus version:

    promtool check rules checkout-rules.yml

This command validates rule file structure and syntax. It does not prove semantic correctness or that input data exists.

### Testing with sample series

Use `promtool test rules` to verify expressions and alerts against simulated data series:

    promtool test rules checkout-rules_test.yml

The test suite should cover:

| Scenario | Test data | Expected result |
|---|---|---|
| Normally increasing counter | Steady increasing samples | Accurate `rate` and `increase` units |
| Counter reset | One series drops mid-window | Non-negative rate with reset handled |
| Multiple instances | One instance resets, others keep increasing | Per-series rate computed prior to aggregation |
| Error ratio | Successful and 5xx requests | Ratio matches independent calculation |
| Zero denominator | No requests in the window | Does not assume 0% errors |
| Missing series | Target or label disappears | No data is properly surfaced |
| Histogram | Multiple buckets and instances | p95 aggregated by `le` and `service` |
| Label mismatch | Numerator and denominator have mismatched labels | Division does not produce wrong values or unexpected drops |
| Rule dependency | Downstream rule uses upstream rule | Ordering and evaluation timestamp produce expected results |

### Comparing before migrating consumers

A safe rollout sequence:

1. Create the recording rule and validate syntax.
2. Run the original query and the recorded metric in parallel over the same time span.
3. Compare values, labels, units, freshness, and series counts.
4. Check reset, low-traffic, and no-data cases.
5. Migrate a pilot dashboard or alert to the recorded metric.
6. Monitor query performance, rule evaluation duration, and new series storage.
7. Migrate remaining consumers once results stabilize.
8. Remove legacy expressions once no consumers remain and a rollback plan exists.

Do not check only a single point in time. Compare across normal load, peak load, restarts, and deployments to catch differences that appear only under specific conditions.

## 13. Common mistakes

- **Pre-recording a flawed expression.** Errors get reused more widely and become harder to spot without consumer testing.
- **Metric names that obscure semantics.** Consumers confuse rate, ratio, sum, or units.
- **Aggregating before handling counter resets.** Growth in other series can mask a reset.
- **Mismatched output labels.** Downstream division or joins drop series or mis-match objects.
- **Dependencies across multiple groups.** There is no guarantee of synchronous evaluation order across independent groups.
- **Excessive cardinality.** Recording rules create many extra series and inflate storage costs.
- **Reusing the same name for a new definition.** Historical and current data carry incompatible meanings.
- **Setting the evaluation interval too short.** Rule groups consume excessive resources and fail to finish on schedule.
- **Setting the interval too long.** Dashboards and alerts read precomputed data more slowly than operations requires.
- **Turning no data into zero.** Masks telemetry failures or missing targets.
- **Not checking for stale recorded samples.** Consumers may act on outdated data.
- **Creating rules for every query.** Increases complexity and storage without clear reuse value.

## 14. Self-check

1. How do recording rules differ from alerting rules in purpose and output?
2. Why must you compute `rate` per counter series before summing by service?
3. What information does the name `service:http_requests:rate5m` convey?
4. Why should synchronously dependent rules be placed in the same group in proper order?
5. What can happen if numerator and denominator labels do not match?
6. Why do recording rules not automatically reduce cardinality?
7. When should you create a new recorded metric name instead of editing the expression under the old name?
8. What scenarios should be covered in `promtool test rules`?
9. Why should you not replace no data with 0?
10. What factors should be compared before migrating dashboards and alerts to recorded metrics?

**Suggested answers:** Recording rules store PromQL results as new time series; alerting rules produce alert states when conditions match. Computing rate per series handles resets independently before aggregation. The metric name indicates service level, request metric, and a rate calculation over a 5-minute window. Rules in the same group run sequentially in declaration order; synchronous ordering across groups should not be assumed. Label mismatches can cause division to drop series or pair incorrectly. Cardinality drops only when expressions aggregate and strip appropriate labels. When changing semantics, units, window, or aggregation tier, use a new name. Tests should cover counter resets, multiple instances, zero denominators, missing series, histograms, and dependencies. No data does not prove a value of 0. Before migrating consumers, compare values, labels, units, freshness, series counts, and behavior across varying load conditions.

Recording rules serve as a shared data layer between telemetry, dashboards, and alerting. When semantics are clearly defined, names and labels are controlled, dependencies are ordered, costs are tracked, and consumers are migrated after testing, operations teams can reuse calculations consistently while keeping alert signals reliable.
