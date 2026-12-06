# Handling No-Data and Evaluation Error States

An alert that is not firing does not mean the service is healthy. The system might genuinely have no errors, or targets might no longer be scraped, metrics might have vanished, the pipeline might be delayed, or the query might fail to run. Treating every empty result as normal can blind operations teams right when visibility matters most. Treating every no-data gap as a service outage floods on-call responders with false alerts during low-traffic hours or when a component naturally produces no events.

In the alert lifecycle, distinguish at least three situations:

- **Condition not satisfied:** the query ran successfully and shows the alert condition is currently false.
- **No Data:** the evaluation engine did not receive the time series or samples needed to determine the condition.
- **Evaluation Error:** the query or evaluation failed to complete validly—for example, syntax error, timeout, datasource access error, or execution failure.

These three situations require different handling. An unsatisfied condition is usually normal. No Data is an uncertain state that must be interpreted per metric. Evaluation Error indicates the evaluation mechanism itself has an issue and must be monitored independently.

## Learning Objectives

After this lesson, learners can:

- Distinguish a value of zero, an empty vector, stale data, scrape failures, and query errors.
- Explain why a non-firing alert does not prove a service is healthy.
- Design queries that detect missing metrics or targets without alerting during valid zero-traffic periods.
- Monitor data freshness and rule evaluation errors.
- Choose No Data and Error handling appropriate for an SLI's criticality.
- Test Normal, Pending, Firing, No Data, Error, and recovery states.

## 1. Three Possible Outcomes of an Evaluation

An alert rule usually executes a query periodically. The query can return one or more time series, an empty set, or an error. Before deciding on an action, identify which case occurred.

| Outcome | Meaning | Example | Initial Handling |
|---|---|---|---|
| Data present, condition false | Query succeeded; values are within allowed bounds | Error ratio = 0.2%, alert threshold is 2% | Keep normal state |
| Data present, condition true | Query succeeded; at least one series satisfies the condition | Queue depth = 900, threshold is 500 | Move to Pending/Firing per config |
| No data | Valid query but returned no required series or samples | Service metric vanished, no series for route | Verify telemetry, traffic, and query scope |
| Evaluation error | Query or engine could not evaluate | Query timeout, datasource unavailable, invalid expression | Monitor alerting system and resolve evaluation error |

A common point of confusion is that **a value of 0 is not the same as an empty result set**. If a metric exists with value `0`, the query can conclude the error count is 0. If no series exists, the query lacks sufficient information to conclude errors are 0. On some dashboards, both may display as blanks or 0 depending on configuration, so always inspect raw data and query semantics.

## 2. State Lifecycle and the Meaning of No Data/Error

In Prometheus, an alert instance is created when the expression returns a series satisfying the condition. Depending on the rule, it may sit in pending for `for` before transitioning to firing. When the series stops appearing or the condition is no longer true, the alert can return to inactive after applying relevant hold mechanisms.

Some alerting platforms add **No Data** and **Error** states at the rule or query level:

- **Normal/OK:** evaluation succeeded and no alert condition is true.
- **Pending:** condition is true but has not met the hold duration.
- **Firing/Alerting:** condition is true and has met the hold duration.
- **No Data:** query ran but returned no data required by the rule to evaluate.
- **Error:** query or evaluation failed.

State names and transitions depend on the product. Prometheus alerting rules do not have No Data/Error rule states identical to every alerting UI; some platforms such as Grafana Unified Alerting provide separate No Data and Error handling. When configuring, check the documentation and version of the system you use.

Do not fold No Data and Error into Normal. If the system cannot evaluate, operators need to know that conclusions about service health are currently unreliable. Nor should every No Data automatically become a high-priority page: a query on order count may legitimately be empty during hours without transactions, whereas an empty critical pipeline heartbeat query is an actionable warning sign.

## 3. Why Can Data Disappear?

No Data has many causes. Identify the source before deciding whether to alert.

### 3.1. No Valid Events or Traffic

A service might receive no requests during a window. For example, an internal reporting API is only called during business hours. With no requests, a counter does not increment; a metric partitioned by route label may have no series for a route never called since the process started.

This can be normal if the system does not guarantee continuous traffic. Do not page solely for zero requests unless there is a traffic commitment or synthetic probe. If abnormally low traffic is an important business signal, compare against time-of-day/day-of-week baselines and define a dedicated traffic alert.

### 3.2. Target Not Scraped

Prometheus provides the `up` metric for configured scrape targets:

- `up = 1`: the most recent scrape succeeded.
- `up = 0`: the target exists in configuration, but the most recent scrape failed.
- No `up` series: the target may have disappeared from service discovery or scrape configuration, or monitoring data itself is no longer being collected.

Thus, `up == 0` only detects targets still known to discovery whose scrape failed. It does not catch every case where a target vanishes completely. For critical targets, also check expected target counts or an independent inventory/service-discovery check.

### 3.3. Exporter or Instrumentation Stopped Emitting Metrics

An application may still be running while instrumentation was removed, renamed, relabeled, or not initialized until the first event. When a metric name or label changes, old queries can return empty vectors even though the exporter still scrapes successfully.

For example, `payment_failures_total` might only be created on the first failure. Before the first failure, the series might not exist. If an alert uses `payment_failures_total == 0`, the expression may return nothing rather than 0. For counters that need initial values, the application should initialize metrics for valid label sets or queries must use controlled default-value handling.

### 3.4. Pipeline or Datasource Delayed/Broken

Metrics can be delayed by collectors, remote write, message queues, batch processing, storage, or datasources. Stale data still appears on dashboards while no longer reflecting current status. A query may return stale samples within its lookback window and then disappear once samples age past lookback.

For business metrics from asynchronous pipelines, track a watermark or timestamp of the most recent successful run. Seeing a time series alone does not prove data is fresh.

### 3.5. Query or Evaluation Failure

A query can fail due to invalid syntax, wrong metric names, incompatible types, excessive cardinality, timeouts, resource limits, or unreachable datasources. This is an Evaluation Error. The system must record the error and provide a signal so operators know which rules cannot be evaluated.

## 4. Distinguishing Zero, Empty Vector, and Stale Data in PromQL

In PromQL, comparison expressions typically return series matching the condition. If no series matches, the result can be an empty vector. Example:

```promql
payment_failures_total == 0
```

If the metric exists with value 0, the series is returned. If the metric does not exist yet, the query can return an empty vector. No result does not equal zero.

### 4.1. Using `absent()` to Detect Missing Metrics

`absent()` returns a series if the input expression has no series:

```promql
absent(up{job="checkout-api"})
```

This query detects when no `up` series matches the job. It is useful when the entire target group disappears. However, if a job has multiple targets and only one disappears while others remain, `absent()` will not detect the single missing target.

For application metrics, you can check for the absence of a metric:

```promql
absent(checkout_requests_total{service="checkout"})
```

Use this only when the metric is expected to always exist. If the metric only appears after the first event or the service can legitimately scale to zero, use an independent inventory or heartbeat source to establish expectation.

### 4.2. Using `absent_over_time()` to Check a Time Window

`absent_over_time()` returns a series if a range vector contains no samples across the entire window:

```promql
absent_over_time(checkout_heartbeat_timestamp_seconds[10m])
```

This expression detects when a heartbeat fails to appear for 10 minutes. The window must exceed the normal update period plus pipeline latency and tolerance. If a heartbeat emits every minute, a 10-minute window can serve as a starting example; calibrate against your SLO and actual behavior.

### 4.3. Detecting Scrape Failures

```promql
up{job="checkout-api"} == 0
```

This condition detects targets still in the scrape list whose latest scrape failed. To require a sustained failure, use `for` in the alert rule. Have a separate alert for when all `up` series disappear or target count falls below expected.

### 4.4. Monitoring Data Freshness

With a timestamp metric emitted by an application or pipeline, compare current time against the last successful timestamp:

```promql
time() - payment_pipeline_last_success_timestamp_seconds > 600
```

This example detects when the pipeline has recorded no successful run for more than 10 minutes. The timestamp metric must represent Unix time in seconds and update upon successful processing. If this metric itself disappears, add a separate alert to detect the absence of the heartbeat.

Do not rely solely on scrape timestamps to represent business data freshness. An exporter can be scraped regularly while the internal data it exposes is stale. Measure when the business event or batch was actually processed successfully.

## 5. Distinguishing No Traffic from Missing Telemetry

Both situations can produce an empty result on a request-rate query, yet they require different actions.

| Signal | Valid Zero Traffic | Missing Telemetry |
|---|---|---|
| Target `up` | Usually still 1 | May be 0 or missing |
| Exporter heartbeat | Still updating | May stop updating |
| Request counter | Not increasing; series may be absent | May fail to scrape or series disappears |
| Application logs | No new requests | Logs may exist but fail to reach monitoring |
| Action | Compare with schedule and baseline; do not page if valid | Investigate scrape, exporter, collector, pipeline, and datasource |

A safe design separates three signals:

1. **Telemetry health:** are targets scraping cleanly and heartbeats fresh?
2. **Business traffic:** are requests or events arriving as expected?
3. **Service quality:** are error rates, latency, or failed jobs exceeding thresholds?

By separating them, on-call responders can tell whether the system has no traffic, lost observability, or users are hitting errors.

## 6. Handling No Data by Criticality

No single No Data policy fits every alert. Decide based on the SLI's meaning and whether normal status can be determined.

### 6.1. When No Data Can Be Normal

Example: a failed-orders metric has no series during hours with no orders. If the service still scrapes cleanly, heartbeats are fresh, and zero traffic matches schedule, this can be treated as a zero-event period. Do not page.

You can display No Data on dashboards or track observation status, but do not replace it with 0 if doing so distorts the metric's meaning. If a series must always exist, initialize the metric to 0 in instrumentation or combine it with known inventory.

### 6.2. When No Data Is an Alert for Mandatory Telemetry

Example: a payment processor must update its heartbeat every minute. If no heartbeat arrives in 10 minutes, the monitoring pipeline may have stopped or data is no longer updating. This should route to the team owning the pipeline or observability.

### 6.3. When No Data Breaks SLO Evaluation

If an SLI has no data while the service is receiving traffic, you cannot conclude the SLO is met. Alert on SLI data quality and mark measurement status as unreliable. If an independent measurement source exists, such as synthetic probes or transaction logs, use it to check user impact while restoring the pipeline.

### 6.4. Configuring No Data/Error in Alerting Platforms

For platforms supporting No Data and Error policies, choose behavior deliberately:

- Transition to a dedicated No Data state so teams recognize missing measurement.
- Convert No Data into an alert only for rules where data must always be present.
- Retain the previous state briefly when known data lag exists, with a strict bound.
- Convert Error into a dedicated actionable state and monitor evaluation errors system-wide.
- Never automatically treat No Data or Error as OK for critical SLIs.

Option names, No Data/Error behavior, and resolution behavior vary across platforms. Check the configuration of your product and test before deploying.

## 7. Detecting Rule Evaluation Errors

A rule can fail to evaluate due to query timeouts, datasource failures, syntax errors, or engine overload. If you only monitor business alerts, the alerting system itself can stop working unnoticed.

Monitor at least:

- Rule evaluation failure count.
- Evaluation duration and how often evaluations exceed their interval.
- Most recent successful evaluation time per rule group or datasource.
- Status of Prometheus/Grafana, datasources, and the notification pipeline.
- Pending/firing alert counts and notification delivery failures.

In Prometheus, you can track self-monitoring metrics such as:

```promql
increase(prometheus_rule_evaluation_failures_total[5m]) > 0
```

Metric names and labels can vary by version or configuration. Verify actual metrics on your Prometheus endpoint before using them. Ensure this monitoring rule is evaluated by an independent monitoring path or has a backup alert; if the same engine and datasource fail, a self-monitoring alert may fail to send as well.

With Grafana or other rule engines, monitor evaluation error states, query timeouts, datasource health, and per-rule evaluation history. Never treat an evaluation error as proof that a business condition is true; it only indicates a conclusion cannot be reached.

## 8. Telemetry Alert Configuration Examples

### 8.1. Continuous Target Scrape Failure

```yaml
groups:
  - name: telemetry-health
    rules:
      - alert: CheckoutTargetScrapeFailed
        expr: up{job="checkout-api"} == 0
        for: 5m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Checkout target scrape is failing"
          description: "Prometheus cannot scrape {{ $labels.instance }} for 5 minutes."
```

This rule detects targets known to scrape discovery whose scrapes fail continuously. If a target disappears from discovery, `up` also disappears and this rule does not fire. A separate rule checking inventory or expected target count is needed.

### 8.2. Stale Pipeline Heartbeat

```yaml
groups:
  - name: pipeline-health
    rules:
      - alert: PaymentPipelineHeartbeatStale
        expr: time() - payment_pipeline_last_success_timestamp_seconds > 600
        for: 2m
        labels:
          severity: page
          team: payments-platform
        annotations:
          summary: "Payment pipeline heartbeat is stale"
          description: "No successful pipeline update has been recorded for more than 10 minutes."
```

This rule assumes the timestamp metric exists and updates after each successful pipeline run. If the metric disappears completely, the expression may return no series; add an `absent()` rule or independent heartbeat to catch that case.

### 8.3. Mandatory Metric Missing

```yaml
groups:
  - name: application-metrics
    rules:
      - alert: CheckoutRequestMetricMissing
        expr: absent_over_time(checkout_requests_total{service="checkout"}[10m])
        for: 2m
        labels:
          severity: warning
          team: checkout
        annotations:
          summary: "Checkout request metric is missing"
          description: "No checkout request metric sample has been observed for 10 minutes."
```

Use this rule only if the metric is expected to appear in every 10-minute window. If the service can scale to zero or legitimately has scheduled zero-traffic windows, check a heartbeat or inventory instead of assuming request metrics always exist.

URLs, teams, and thresholds in these examples must be replaced with your organization's actual conventions. Validate syntax with a rule checking tool, verify real metrics and labels exist, and test behavior when metrics have values, equal 0, vanish, and return.

## 9. Investigation Runbook When an Alert Enters No Data or Error

When an important rule enters No Data or Error, on-call responders can follow this sequence:

1. **Determine scope:** is it a single rule, a datasource, a service, or the entire alerting system?
2. **Check the latest evaluation:** did the query succeed, how long did evaluation take, and were there timeouts or syntax errors?
3. **Check targets and scrapes:** is `up` 0, 1, or missing? Does service discovery still list expected targets?
4. **Check freshness:** are heartbeats, batch timestamps, or watermarks within allowed limits?
5. **Check instrumentation:** was the metric renamed, relabeled, uninitialized, or dropped by relabeling?
6. **Separate traffic from telemetry:** are real requests arriving? Do logs or independent measurements confirm activity?
7. **Restore and verify:** fix the scrape, exporter, pipeline, datasource, or query; verify fresh data resumes and the alert returns to its expected state.
8. **Record impact:** identify the window where the SLI was unmeasurable, which alternate source was used, and whether SLO reporting must mark missing data.

Do not backfill 0s into missing-data gaps just to make charts look continuous. If you cannot prove the service had zero errors during that window, record it as an unmeasured interval and handle it per agreed SLO policy.

## 10. Testing States and Delivery Paths

A test suite should prove each state behaves correctly:

| Scenario | Expected Outcome | What to Verify |
|---|---|---|
| Metric exists, value below threshold | Normal | Query runs cleanly and produces no alert |
| Metric exists, value equals 0 | Normal if 0 is valid | Value 0 is not confused with No Data |
| Metric vanishes when mandatory | No Data or missing-metric alert per policy | Missing series is detected and routed properly |
| Target scrape fails | Scrape failure alert | `up == 0` is detected after hold duration |
| Target vanishes from discovery | Inventory/target missing alert | Does not depend solely on `up == 0` |
| Stale heartbeat while metric still scrapes | Stale data alert | Business freshness measured independently of scrape health |
| Query timeout or datasource failure | Error/evaluation failure | Error is recorded, not treated as Normal |
| Data returns | Resolved or Normal per policy | Old alert clears and data freshness recovers |

Test both Pending and Firing states, `for` duration, scrape delay, lookback windows, and resolution intervals. If the platform supports dedicated No Data/Error states, test state transition policies, notifications, grouping, and escalation as well.

Use staging, synthetic data, or test datasources to induce missing series and query errors. Do not break production exporters, datasources, or pipelines just to test without an approved exercise plan.

## 11. Common Mistakes

- **Treating an empty vector as 0:** missing metrics return no series, yet dashboards may render gaps as 0. Verify PromQL results and raw data.
- **Using only `up == 0`:** the rule misses targets that dropped out of discovery. Add inventory or expected target-count checks.
- **Treating no traffic as missing telemetry:** low-traffic services can legitimately have zero requests. Cross-check heartbeats, operating schedules, and baselines.
- **Treating successful scrapes as fresh business data:** an exporter may be up while internal pipelines are stuck. Monitor business timestamps or watermarks.
- **Using `absent()` for event-driven metrics:** metrics that have never fired may have no series even when healthy. Initialize metrics or use an independent heartbeat.
- **Merging No Data/Error into Normal:** the system cannot evaluate, yet dashboards stay green. Keep uncertainty visible.
- **Paging on every No Data:** legitimate zero-event periods generate noise. Define data expectations per metric.
- **Not monitoring the evaluation engine:** queries can time out or datasources fail while business alerts stay silent. Create independent monitoring for evaluation and notification pipelines.
- **Filling missing data with 0:** SLO reports become skewed and mask unmeasured periods. Preserve missing-data semantics and apply missing-data policy.

## 12. Pre-Production Rule Checklist

- [ ] Documented whether the metric must appear continuously.
- [ ] Value 0, empty vector, stale data, and evaluation errors are distinguished.
- [ ] Identified whether No Data can stem from low traffic, missing target, broken exporter, or delayed pipeline.
- [ ] Appropriate checks for `up`, target inventory, or heartbeats are in place.
- [ ] Metric or watermark measures business data freshness where needed.
- [ ] Separate No Data and Error policies reflect SLI criticality.
- [ ] Rule evaluation errors, datasources, and notification pipeline are monitored.
- [ ] Telemetry alerts have owner, severity, dashboard, runbook, and first action.
- [ ] Tested missing series, scrape failure, target disappearance, query error, and recovery.
- [ ] SLO reporting does not automatically treat missing-data intervals as error-free.

### Practice Exercise

A payment service shows three signals at the same time:

- `up{job="payment-api"}` equals 1.
- `payment_requests_total` has not appeared in query results for 10 minutes.
- `payment_pipeline_last_success_timestamp_seconds` is older than 15 minutes.

Answer the following:

1. Can you conclude the payment API is down?
2. Why does `up = 1` not prove business data is fresh?
3. Which components should be checked and what alerts should be created?
4. If the system has no scheduled transactions during this window, what extra evidence is needed before treating No Data as normal?

**Suggested answer:** You cannot conclude the API is down because `up = 1` shows the scrape endpoint succeeded. However, the missing request metric and stale pipeline timestamp show business data is not updating. Inspect instrumentation, whether the counter is initialized, the pipeline, watermarks, traffic schedules, and independent log/trace sources. You can fire a stale-pipeline alert to the data-owning team; if the request metric is mandatory, fire a missing-metric alert. If there are legitimately no scheduled transactions, confirm operating schedule, exporter heartbeats, and healthy pipeline status to separate a valid quiet window from missing telemetry.

## Conclusion

An unsatisfied condition, No Data, and Evaluation Error are three distinct outcomes. A value of 0 is valid data; an empty vector means no matching series; stale data means measurements may no longer reflect the present; evaluation errors mean the system could not run the query. Define data expectations per metric, track targets and heartbeats, measure business freshness, monitor the evaluation engine, and thoroughly test recovery paths. That way, missing-data states become meaningful operational signals instead of blind spots mistaken for a healthy service.
