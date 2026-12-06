# Monitoring Query Errors, Evaluation Duration, and Missed Rules

An alert rule protects a service only when the system can read data, run queries, evaluate conditions on schedule, and propagate state to the notification pipeline. If queries fail, evaluations exceed their interval, rule groups are skipped, or input data stops updating, alerts may arrive late or never appear. Service dashboards may still look normal even when the alert evaluation pipeline itself is broken.

In DEVOPS_ALERTING_STRATEGY, alerting reliability must be monitored like a production service. Teams must distinguish query errors from missing data, measure evaluation duration and schedule lag, detect un-evaluated rule groups, track evaluator configuration and resources, and monitor the notification delivery path independently. This lesson explains how to define signals, interpret metrics, investigate root causes, and run tests to verify whether alert rules actually run on time.

## 1. Viewing the Full Alert Evaluation Chain

A rule does not execute in isolation. It depends on multiple components:

```mermaid
flowchart LR
    A[Application / exporter] --> B[Scrape or ingest]
    B --> C[TSDB / log store / data source]
    C --> D[Query engine]
    D --> E[Rule scheduler / evaluator]
    E --> F[Rule state: normal, pending, firing, error/no data]
    F --> G[Alertmanager / Grafana notification policy]
    G --> H[Contact point / receiver]
    H --> I[On-call responder or target system]
```

Each stage can fail differently:

| Stage | Common Failures | Signals to Track |
|---|---|---|
| Scrape/ingest | Target down, remote write lag, log pipeline drops | Scrape health, ingest lag, target count, sample freshness |
| Data source | Store unavailable, timeout, permission denied | Query errors, datasource health, request latency |
| Query engine | Expensive query, timeout, memory pressure | Query duration, timeout/error count, concurrency, queue |
| Scheduler/evaluator | Group not executed, slow or missed evaluation | Last evaluation time, duration, missed iterations, scheduler lag |
| Rule state | Misinterpreted No Data/Error, stale state retained | Rule state, evaluation result, state transition timestamp |
| Notification pipeline | Alert not dispatched, receiver error, or misrouted | Notification attempts, delivery failures, queue/retries |

To isolate problems accurately, you must know which step stopped. A successful query does not prove a notification was sent; successful notification delivery does not prove rules evaluated on schedule in every cycle.

## 2. Distinguishing Evaluation States

The following states are not synonymous:

- **Evaluation success:** the evaluator ran the query and processed results per rule without execution errors.
- **Evaluation error:** the query or evaluation failed—for example, timeout, syntax error, datasource error, or resource limit exceeded.
- **No Data:** the query executed yet returned no matching series/rows or found no data in the evaluation range.
- **Stale data:** data exists, yet timestamps/samples are no longer fresh relative to current time.
- **Missed evaluation:** a scheduled evaluation did not occur or did not finish on schedule per scheduler semantics.
- **Slow evaluation:** evaluation ran, yet took too long compared to the interval or latency budget.
- **Notification failure:** the alert was generated/updated yet failed to reach the receiver per delivery contract.

An empty query result can be legitimate—for example, zero error requests in the window. However, if mandatory metrics vanish because an exporter is down, an empty result must not be interpreted as a healthy service. Distinguish intentional no-data from lost telemetry.

## 3. Evaluation Duration and Key Milestones to Measure

For a rule group with evaluation interval \(I\), the system is expected to run evaluations on that cadence. Observe these milestones separately:

| Milestone | Meaning |
|---|---|
| `scheduled_at` | Time the scheduler intended to run the evaluation |
| `evaluation_started_at` | Time the evaluator actually began execution |
| `evaluation_finished_at` | Time evaluation completed or errored |
| `evaluation_duration` | Elapsed time from start to finish |
| `last_success_at` | Most recent time the query/rule evaluated successfully |
| `last_attempt_at` | Most recent time the evaluator attempted execution, including failures |
| `notification_sent_at` | Time notification was created/sent after state change |

Two measurements are especially critical:

\[
\text{Evaluation duration} = \text{finished\_at} - \text{started\_at}
\]

\[
\text{Evaluation age} = \text{now} - \text{last evaluation timestamp}
\]

Duration shows how long a single run took; age shows how long it has been since the evaluator last ran. Low duration on the latest run does not prove the scheduler is still ticking. Conversely, a 40-second evaluation may still finish inside a 1-minute interval while leaving almost no headroom.

## 4. Missed Evaluations vs. Slow Evaluations

A slow evaluation still completes. A missed evaluation may fail to start or miss its scheduled slot altogether. Depending on the engine and version, when a prior run has not finished, the scheduler may skip the slot, queue, run sequentially, or record a missed iteration.

Example rule group running every 60 seconds:

```text
10:00:00  Evaluation starts
10:00:48  Evaluation finishes
10:01:00  Next slot due
10:01:50  Next evaluation finishes
```

In this example, evaluation duration approaches the interval and can delay state changes/notifications. If the scheduler cannot start the 10:02:00 slot due to backlog or worker starvation, the engine may count it as a missed iteration.

Never infer a missed evaluation solely from the absence of notifications. The rule may have evaluated successfully to normal; the alert may still be pending; or notifications may have been grouped, inhibited, silenced, or routed to another contact point. Inspect evaluation timestamps and rule state before concluding.

## 5. Common Causes of Query Evaluation Errors

| Cause Category | Examples | Evidence to Check |
|---|---|---|
| Query syntax/semantics | Metric renamed, label removed, invalid PromQL/LogQL | Error messages, query inspector, rule definition |
| Data source | Endpoint unreachable, TLS/auth error, rate limit | Datasource health, HTTP status, provider logs |
| Heavy query | Long range, high cardinality, complex joins/subqueries | Duration, samples scanned, memory/CPU, query log |
| Resource exhaustion | Evaluator low on CPU/RAM, GC pauses, OOM/restarts | Container metrics, restart reasons, scheduler backlog |
| Concurrency | Too many rules evaluating at once, high concurrent queries | Active evaluations, queues, duration per group |
| Storage/remote read | TSDB compaction, slow remote store, timeouts | Storage latency, remote read errors, ingestion lag |
| Rule configuration | Invalid rule group, unloaded file, disabled group | Reload results, config validation, rule inventory |
| Permission/tenant | Expired datasource credentials, wrong tenant scope | Auth errors, permission audits, tenant mapping |

Repeated query errors often generate heavy log volume without automatically firing a service-level alert. Maintain independent alerts for evaluation failures and query pipeline health so on-call teams know when critical rules may be blind.

## 6. Monitoring Prometheus Internal Metrics

Prometheus provides useful internal metrics for rule evaluation. Metric names, labels, and availability vary by version or distribution; verify the `/metrics` endpoint of the exact running instance before deploying rules to production.

Common metrics include:

| Metric | Usage |
|---|---|
| `prometheus_rule_evaluation_failures_total` | Counts errors during rule evaluation |
| `prometheus_rule_evaluations_total` | Counts rule evaluations |
| `prometheus_rule_evaluation_duration_seconds` | Distribution of rule evaluation duration |
| `prometheus_rule_group_iterations_missed_total` | Counts missed rule group iterations (if exposed by version) |
| `prometheus_rule_group_last_evaluation_timestamp_seconds` | Timestamp of the group's latest evaluation (if available) |
| `prometheus_rule_group_last_duration_seconds` | Duration of the group's latest evaluation (if available) |

Some metrics may not exist in older versions, have different names/labels, or appear only when corresponding subsystems are enabled. Never copy queries verbatim from external documentation without verifying live series.

### Counting Evaluation Failures Over 5 Minutes

```promql
sum(increase(prometheus_rule_evaluation_failures_total[5m]))
```

If the metric carries `rule_group` or `rule` labels, segment by them:

```promql
sum by (rule_group) (
  increase(prometheus_rule_evaluation_failures_total[5m])
)
```

### Evaluation Failure Ratio

```promql
sum(rate(prometheus_rule_evaluation_failures_total[5m]))
/
clamp_min(
  sum(rate(prometheus_rule_evaluations_total[5m])),
  1e-9
)
```

A ratio helps distinguish a one-off glitch from chronic failures. However, a critical rule might evaluate only once every few minutes; a Prometheus-wide ratio could hide failures in that group. Monitor both overall totals and critical groups individually.

## 7. Measuring Evaluation Duration and Headroom

With a 1-minute evaluation interval, a rule group taking 55 seconds per run is fragile even while still completing. Any run exceeding the interval can cause the scheduler to skip slots or build backlog depending on implementation.

Using the duration histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(prometheus_rule_evaluation_duration_seconds_bucket[5m])
  )
)
```

Segment by group if the metric exposes the label:

```promql
histogram_quantile(
  0.95,
  sum by (rule_group, le) (
    rate(prometheus_rule_evaluation_duration_seconds_bucket[5m])
  )
)
```

Compare duration against each group's interval, not just a single global threshold. You can set a warning when p95 exceeds 50–70% of the interval and a page/urgent ticket when duration regularly hits or exceeds the interval for high-criticality rules. These ratios are starting baselines requiring tuning.

Headroom is the remaining time to finish evaluation before the next slot. If duration climbs steadily, queries may still succeed while detection latency degrades, especially when multiple groups fire simultaneously.

## 8. Detecting Un-Evaluated Rule Groups

When the last evaluation timestamp metric is available, measure the age of the most recent evaluation:

```promql
time() - prometheus_rule_group_last_evaluation_timestamp_seconds
```

Example alert for a group un-evaluated for more than 2 minutes:

```promql
time() - prometheus_rule_group_last_evaluation_timestamp_seconds > 120
```

Thresholds must reflect the group's actual interval. For a group running every 5 minutes, a 120-second threshold will fire nonstop even when healthy. For a 30-second group, waiting 10 minutes before alerting may be too late.

`prometheus_rule_group_iterations_missed_total` (if present) reports skipped slots:

```promql
sum by (rule_group) (
  increase(prometheus_rule_group_iterations_missed_total[10m])
) > 0
```

When per-group metrics are unavailable, rely on aggregate health metrics, evaluator logs, or platform rule status APIs. Pair with `absent()` or a rule group inventory check to detect groups that disappeared entirely; queries filtering solely on existing metrics cannot spot vanished series.

## 9. Distinguishing No-Data, Stale Data, and Query Errors

These three cases require distinct behaviors:

| Case | Did Query Run? | Result | Recommended Response |
|---|---|---|---|
| Valid No Data | Yes | No series/rows in window | May stay normal or transition to no-data per rule semantics |
| Stale data | Possibly | Series exists, yet samples are old/unupdated | Alert on freshness/ingestion; do not treat as healthy |
| Query error | Did not complete cleanly | Timeout, parse, auth, or datasource error | Record evaluation error, investigate query/datasource, and alert pipeline |

For example, `up == 0` detects scrape failures while the series still exists. If a target drops out of service discovery, the `up` series can vanish; use expected-target inventory alerts or `absent()` appropriately. For log queries, zero logs in a window may be normal or indicate a dead shipper; maintain dedicated pipeline health metrics.

In Grafana Alerting, No Data and Error states can be configured to keep prior state, emit dedicated alerts, or follow version-specific policies. Verify actual rule group behavior and No Data/Error configuration; do not assume every Grafana instance uses identical defaults.

## 10. Grafana Alerting: Tracking Rule and Evaluator State

Grafana Unified Alerting may evaluate rules via its internal scheduler or data-source-managed rules depending on rule type and configuration. During an investigation, identify which type a rule is because evaluation location and internal metrics differ.

Check:

- Rule state: Normal, Pending, Alerting/Firing, No Data, or Error depending on version/UI.
- Evaluation group/interval and timestamp of the latest evaluation.
- Query inspector output and datasource errors.
- Evaluation duration and scheduler wait time if metrics expose it.
- Datasource UID, health, credentials, and timeouts.
- Rule provisioning/reload errors, folder/namespace, and access permissions.
- Grafana server logs and alerting subsystem metrics.

Grafana exposes internal metrics for alerting/evaluation, though names and labels vary by version. Check Grafana's `/metrics` endpoint and version-specific docs before building dashboards. Never use notification delivery metrics to conclude evaluation succeeded; they represent different stages.

## 11. Slow Queries: Optimizing Data and Rule Structure

Slow queries are a primary driver of rising evaluation duration. Common issues include:

- Overly long range selectors or subqueries with excessively fine resolution.
- High cardinality from dynamic labels like request ID, user ID, or raw URLs.
- Unnecessary vector joins or joins across many labels.
- Broad regexes forcing scans across huge numbers of series/log streams.
- Computing quantiles on improperly aggregated data or scanning oversized histograms.
- Many rules repeating the exact same expensive calculation.
- Queries hitting high-latency remote stores/remote reads.
- Single rule groups holding too many rules aligned on identical schedules.

Ways to improve:

1. Use recording rules for expensive, reused aggregations.
2. Reduce label cardinality at instrumentation and ingestion pipelines.
3. Bound time ranges, resolution, and scope by service/environment.
4. Filter exact labels before applying regexes or complex transformations.
5. Split rule groups by criticality and appropriate evaluation intervals.
6. Eliminate hundreds of near-identical queries; standardize shared expressions.
7. Measure samples scanned, query duration, and memory before and after changes.
8. Assess detection-latency impact before lengthening evaluation intervals.

Do not lengthen intervals simply to mask slow queries if doing so delays SLO alerts past acceptable bounds. Account for alert criticality, detection objectives, and service latency budgets.

## 12. Rule Group Scheduling and Evaluator Load

Rule groups batch rules evaluated on the same schedule or context. Too many rules in one group, heavy queries, or aligned schedules can trigger load bursts.

Inspect:

- Rule count per group and total group count.
- Evaluation interval, offsets, or schedule staggering if supported by the platform.
- p50/p95/max duration per group.
- Missed iterations and queue/backlog if exposed.
- Evaluator CPU, memory, GC, goroutines/threads, and restarts.
- Concurrency limits, query timeouts, and datasource rate limits.
- Which groups contain the highest-criticality SLO/paging rules.

Do not pack all critical rules into one giant group just to run them together. One slow query can stall the entire group depending on engine semantics. Conversely, splitting into too many tiny groups at very short intervals raises scheduler overhead. Design groups around dependencies, criticality, and query profiles.

## 13. Missed Rules Due to Configuration or Deployment

Not every skipped rule stems from query engine overload. Rules may fail to load or cease to exist:

- Rule file has invalid YAML, invalid PromQL, or fails validation.
- Reload failed while deployment proceeded anyway.
- Rule group was disabled, folder/namespace changed, or datasource UID became invalid.
- Stale ConfigMap/secret mount; rule file not synced to instances.
- Sharding/tenant assignment routed rules to a different evaluator than the one being observed.
- Label selectors or discovery stopped selecting the rule files.
- A provisioning change deleted or overwrote rules.

Track expected vs. loaded rule/group counts, config reload status, rule inventory, and provisioning state. Validate rules in CI before deployment and verify post-deploy that rules appear on the expected evaluator/tenant.

For Prometheus, check rule files via `promtool check rules` in CI or before rollout. Ensure `promtool` syntax and version match production Prometheus. Successful file validation does not prove queries execute cleanly against live data; run runtime verification after deploy.

## 14. Separating Evaluation Errors from Notification Errors

An alert may evaluate and transition to firing yet fail to send notifications. Conversely, the evaluator may fail so alerts are never generated. Both classes need independent dashboards and alerts.

| Evidence | Likely Cause | Investigation Path |
|---|---|---|
| Evaluation succeeds, rule firing, no notification | Route, group wait, inhibition, silence, or contact point | Check notification policies, Alertmanager state, silences, and receivers |
| Evaluation error, no state update | Query/datasource/evaluator | Check query errors, scheduler, and rule group |
| Rule normal, no notification | Potentially legitimate result | Check query result and threshold; do not assume delivery failure |
| Notification attempt failed | Receiver/provider/network/credentials | Check retries, response codes, delivery state, and fallback |
| Rule missing from inventory | Config/provisioning/sharding | Check deployments, reloads, tenant, and rule ownership |

Measure pipeline SLIs separately: evaluation success ratio, evaluation age, evaluation duration, missed iterations, alert state propagation latency, notification success, and end-to-end delivery/ACK. A pipeline is only reliable when every critical stage meets its objective.

## 15. Setting SLOs for Rule Evaluation

An internal evaluator SLO might include:

| SLI | Example Definition | Reference Objective |
|---|---|---|
| Evaluation success ratio | Successful evaluations / scheduled or attempted evaluations per definition | 99.9% over 30 days |
| Evaluation freshness | Ratio of critical groups evaluated within interval + grace | 99.9% |
| Evaluation duration | p95 duration relative to group interval | p95 under 50% of interval |
| Missed iterations | Missed iteration count for critical groups | Zero sustained or repeated misses |
| Rule availability | Ratio of expected rules loaded and enabled | 100% of critical rules |
| State propagation latency | Evaluation result to visible state | Per detection objective |

These figures are examples. Define denominators carefully: a failed evaluation may still count as an attempt, whereas a skipped slot may never appear in evaluation counters. Combine missed iterations with last-evaluation freshness so you do not measure only runs that actually started.

Do not allow an aggregate SLO to hide a failing critical rule. Maintain dedicated targets for SLO, security, and paging groups because an outage in a critical rule carries far greater impact than many informational rules combined.

## 16. Alerting on the Evaluator Pipeline Itself

Alerts should cover multiple failure modes:

1. Sustained rise in evaluation failures.
2. Evaluation duration approaching or exceeding interval.
3. Rule group last-evaluation age exceeding limit.
4. Rising missed-iteration counters.
5. Loaded rules/groups dropping below expected inventory.
6. Rising datasource query errors/timeouts.
7. Abnormal evaluator CPU/memory/GC/restarts.
8. Scrape/ingestion lag making input data stale.
9. Notification pipeline errors despite successful rule evaluations.

Example evaluation-failure alert:

```yaml
groups:
  - name: alert-evaluator-health
    rules:
      - alert: PrometheusRuleEvaluationFailures
        expr: increase(prometheus_rule_evaluation_failures_total[5m]) > 0
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Prometheus rule evaluations are failing"
          description: "Check queries, datasources, and evaluator logs; some rules may fail to update state."
          runbook_url: "https://runbooks.example/rule-evaluation"
```

Example group freshness alert:

```yaml
      - alert: PrometheusRuleGroupEvaluationStale
        expr: time() - prometheus_rule_group_last_evaluation_timestamp_seconds > 120
        for: 1m
        labels:
          severity: critical
          team: observability
        annotations:
          summary: "Rule group is not evaluating on schedule"
          description: "Verify evaluation interval, scheduler, query duration, and group inventory."
          runbook_url: "https://runbooks.example/rule-evaluation"
```

A 120-second threshold only fits groups whose interval is considerably shorter. In production, segment by interval/criticality or define a recording rule normalizing `evaluation_age / group_interval`. Verify metrics and labels exist in your deployed version before enabling rules; if metrics vanish, add `absent()` or inventory alerts.

## 17. Runbook for Investigating Query Evaluation Errors

When paged for evaluation errors:

1. Identify evaluator/tenant, rule name, rule group, and error timestamp.
2. Inspect error messages, query inspector, or evaluator logs; distinguish parse errors, timeouts, auth issues, and unavailable datasources.
3. Re-run the query against the same datasource, tenant, and time window near the failure.
4. Check query duration, series/samples scanned, cardinality, and memory consumption.
5. Check datasource health, credentials, TLS, rate limits, and networking.
6. Determine whether the failure affects one rule, one group, one datasource, or the entire evaluator.
7. If a query change deployed recently, compare before/after versions; roll back per change process on confirmed regressions.
8. Inspect rule state to see which alerts may be stale or un-updated.
9. Verify the notification pipeline separately to confirm whether firing alerts were sent.
10. After fixing, confirm multiple consecutive evaluation cycles succeed and freshness returns to normal.

Do not simply clear the alert after a single manual query succeeds. Confirm errors do not recur, the group retains headroom, and critical rules are not skipped across subsequent intervals.

## 18. Runbook for Investigating Missed or Delayed Rule Evaluations

1. Read the group's evaluation interval and latest execution timestamp.
2. Compare p50/p95/max duration against the interval; inspect missed iteration counters.
3. Check expected vs. loaded/enabled rule and group counts.
4. Check CPU, memory, GC, restarts, concurrency, and scheduler backlog.
5. Identify whether the group contains slow queries or bursts colliding with other groups.
6. Inspect datasource/remote-store latency and ingestion freshness.
7. Review recent deployments, config reloads, sharding changes, or tenant reassignments.
8. Restore SLO/security/paging rules first; optimize or temporarily shed informational rule load via change management.
9. Split groups, tune queries, or adjust intervals only after evaluating detection objectives.
10. Observe several consecutive cycles to confirm missed iterations stop rising and last-evaluation age stays within bounds.

If you do not know which critical rules are currently down, restoring inventory/expected rule visibility is step one. Never delete or disable rules solely to lighten scheduler load without assessing coverage impact.

## 19. Testing Evaluation Pipeline Reliability

Tests must prove both normal execution and failure detection:

1. **Query syntax error:** deploy a broken query in a test environment; verify evaluation failure is logged and routed to the observability owner.
2. **Datasource timeout:** simulate timeout/permission failure; verify error classification rather than treating as normal No Data.
3. **Valid No Data:** use a query intentionally returning empty; verify state handling matches policy.
4. **Stale series:** stop an exporter while keeping the target or inject a scrape gap; verify freshness alerts spot stale data.
5. **Missing target/series:** drop a target from discovery; verify `absent()`/inventory checks detect missing series.
6. **Slow query:** run a bounded expensive query in staging; verify duration warnings trigger before missed evaluations occur.
7. **Evaluation overload:** raise rule count or concurrency in a test setup; verify scheduler lag/missed iterations are observed.
8. **Rule group unloaded:** deploy an invalid file or alter selectors; verify config validation/reload and inventory checks catch missing rules.
9. **Evaluator restart:** restart the evaluator; verify restart, recovery, and freshness tracking.
10. **Isolated notification failure:** force a rule to fire while the receiver fails; verify evaluation SLIs remain green while notification SLIs fail.
11. **Recording rule dependency:** starve an upstream recording rule; verify downstream alerts are not mistaken for healthy.
12. **Recovery:** fix the query/datasource; verify multiple consecutive evaluations succeed and state updates properly.

After exercises, record evaluation success ratio, p95 duration, freshness, missed iterations, rule coverage, query timeouts, notification failures, and time from evaluator fault to responder awareness. Test both high- and low-criticality rules so pipeline health alerts do not protect only themselves while missing real coverage gaps.

## 20. Monitoring Specification Template for a Rule Group

```text
Evaluator / tenant / cluster:
Rule group and rule criticality:
Owner team:
Data source and dependencies:
Evaluation interval:
Expected rule count / loaded rule count:
Last evaluation timestamp:
Last successful evaluation timestamp:
Evaluation duration p50/p95/max:
Evaluation failures and error types:
Missed iteration count:
Query timeout / samples / cardinality:
Datasource latency / availability:
Input data freshness / scrape lag:
No Data / Error state policy:
Alert state propagation objective:
Notification receiver and delivery SLI:
Runbook / dashboard / query inspector:
Most recent change/release:
Safe load-shedding actions:
Recovery verification criteria:
Test scenarios and review date:
```

Before considering an alert pipeline reliable, verify that expected rules are loaded; queries execute within time budget; evaluators complete on schedule; no-data, stale data, and errors are distinguished; missed evaluations are detected independently; and notification delivery is monitored as a separate layer. When both outcomes and execution schedules are observed, operations teams know whether silence means a healthy service or a blind alerting system.
