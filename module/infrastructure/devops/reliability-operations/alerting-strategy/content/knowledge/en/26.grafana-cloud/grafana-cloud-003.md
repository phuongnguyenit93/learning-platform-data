# Designing Behavior for No Data or Query Failures

In **Grafana Cloud**, an alert rule may fail to receive data because the metric truly did not appear, because there was no traffic, or because the query could not run. These three scenarios have different operational meanings. If every empty result is treated as a value of 0, the system can report healthy while telemetry is actually lost. If every absence of data is treated as a critical incident, on-call responders will receive unnecessary pages during low-traffic hours or when a valid series has not yet been created.

This lesson guides you through designing alert rule behavior when queries return empty results, data is missing, or the data source reports an error. You will distinguish zero, No Data, and Error; choose appropriate states; detect lost telemetry; handle multi-dimensional alerts; route data-pipeline alerts; and test end-to-end from query to notification.

## 1. Distinguishing Input Scenarios

Before selecting a configuration, determine which scenario the query is encountering:

| Scenario | What Is Observed | Operational Meaning |
|---|---|---|
| Valid zero | Query returns a numeric value equal to 0 | Data exists and the actual result is 0 |
| No Data | Query succeeds but returns no matching series/points | No result to evaluate; may be normal or telemetry loss |
| Null or missing values | Frame/series exists but value fields lack valid samples | Missing samples, undefined math, or insufficient data |
| Query Error | Datasource returns an error, timeout, permission error, or execution failure | Cannot evaluate the condition because the query failed |
| Partial data | Some series return results while other expected series disappear | Overall query still has data, so part of the scope may be blind |
| Stale data | Old samples exist without new updates | Dashboards may appear populated while the source stopped updating |

For example, `sum(rate(http_requests_total[5m]))` can return 0 when series exist and the rate is 0; it can also return no series at all if the selector matches no data. These are not the same state. A query failure caused by an expired token or datasource timeout is yet another situation: Grafana cannot determine a result.

Do not use "No Data" loosely for every zero-traffic period. Explicitly document expected data conditions, update frequency, and allowed sample-loss windows before deciding whether an alert is needed.

## 2. Distinguishing Panel State from Alert Rule State

Dashboard panels and alert rules have separate behaviors. A panel may show "No data" or "Error" while an alert rule has a different state-handling configuration. An empty panel does not automatically prove an alert fired; conversely, a panel showing historical lines does not prove the alert query is currently running.

In Grafana-managed alerting, common alert instance/rule states include:

- **Normal:** condition is not violated and query returns valid results.
- **Pending:** alert condition is true but has not lasted for the `for` duration.
- **Alerting:** condition has persisted long enough per policy.
- **Recovering:** transitional state when configured to keep firing before resolving.
- **No Data:** evaluation has no usable data to reach a conclusion.
- **Error:** evaluation did not complete due to a query or datasource failure.

Display names and state transitions can vary slightly by version and rule type. When operating Grafana Cloud, inspect state in the alert rule view, evaluation history, and notification logs of that specific stack.

## 3. Configuring Behavior When There Is No Data

In the alert rule configuration, Grafana provides options for the state when a query returns no data. Typical display options include:

| Option | Behavior | When to Consider |
|---|---|---|
| No Data | Sets state to No Data | Safe default when no conclusion can be drawn from data |
| Alerting | Treats missing data as an alert | When data must always exist and missing data is an actionable incident |
| Normal | Treats No Data as normal | Only when empty is a defined valid outcome |
| Keep Last State | Preserves the state prior to the current evaluation | When avoiding state churn during very brief interruptions, paired with independent monitoring |

There is no single right choice for every rule. Choose based on metric semantics:

- **Heartbeats, scrape health, ingestion pipelines:** missing data usually signals failure; No Data must be detected and routed.
- **Event counts that can be 0:** No Data may be valid if the source only emits series when events occur; verify instrumentation and operating schedule.
- **Time-of-day traffic:** zero requests off-peak may be normal; use schedules or synthetic checks to verify service availability.
- **Mandatory metrics:** consider Alerting on No Data, or create a separate presence-check rule.

### Trade-offs of Each Option

Choosing **Alerting** ensures lost telemetry is not ignored, but it can page when a service has no traffic or a series has not initialized yet. Choosing **Normal** can mask a dead data source. Choosing **Keep Last State** prevents flapping during brief blips, but stale state will no longer reflect current health if the outage drags on. Therefore, Keep Last State should only be used alongside an independent alert monitoring query/datasource health and freshness.

In Grafana, No Data handling can generate a special alert instance—often identified by a name like `DatasourceNoData`—instead of only altering the original instance. Inspect the actual labels and payload in your running version to configure routing accurately.

## 4. Configuring Behavior When Queries Error

Query Error means Grafana could not execute the evaluation. Common causes:

- Datasource or Grafana Cloud service is temporarily unreachable.
- Tokens, credentials, or query permissions expired/changed.
- Query timed out, overloaded the backend, or exceeded query limits.
- Syntax error, incompatible expression, or plugin bug.
- Network, DNS, TLS, or connectivity interruption between Grafana and the datasource.
- Backend returned rate-limit errors or internal server errors.

Typical options for execution error/timeout state:

| Option | Behavior | Risk to Understand |
|---|---|---|
| Error | Sets state to Error | Must have a route and process for handling Error state |
| Alerting | Treats query failure as an alert | May page on brief datasource blips; requires severity classification |
| Normal | Treats execution error as normal | Can hide loss of observability |
| Keep Last State | Keeps previous state | Can preserve an outdated state that is no longer true |

For critical alerts protecting SLOs, it is generally best to keep Error observable and create a dedicated alert path for datasource/evaluation failures. Avoid setting Error to Normal just to reduce notifications. If the query cannot run, there is no basis to conclude the service is healthy.

Grafana may emit a special alert instance for datasource errors, commonly named `DatasourceError`. Inspect labels such as rule name, datasource UID, and error details in the alert payload; do not assume all versions use the exact same label set.

## 5. Decision Design by Signal Type

A decision matrix helps avoid arbitrary configurations:

| Query Type | On No Data | On Query Error |
|---|---|---|
| Service heartbeat | Alert or No Data routed to operations team | Error/dedicated datasource alert |
| Request rate | Evaluate against traffic schedule; do not assume failure by default | Track Error separately |
| Error ratio | Analyze No Data alongside volume and telemetry health | Do not treat as a 0% error rate |
| Queue oldest age | If the queue must exist, check metric presence | Track query error independently |
| Business event count | Zero may be valid; distinguish zero from absent series | Track Error separately |
| Synthetic journey | Missing probe indicates continuous-check failure | Datasource/probe error must be detected |
| Cloud usage/cost | May lag by ingest interval; set a freshness window | Check API errors and permissions |

Document the policy per rule or rule group. An ad-hoc exploratory dashboard query can tolerate No Data; a mandatory heartbeat alert should never silently treat No Data as Normal.

## 6. Protecting Against Empty Data in PromQL

PromQL distinguishes a series with value 0 from an empty vector. Useful functions include:

- `absent(metric_selector)`: returns a vector if the selector matches no series at evaluation time.
- `absent_over_time(metric[5m])`: detects zero matching samples across the entire 5-minute window.
- `count_over_time(metric[5m])`: counts samples within the window.
- `present_over_time(metric[5m])`: returns a value when at least one sample exists in the window.
- `up == 0`: detects targets that were scraped but failed.

Example detecting that the checkout exporter has no samples for 5 minutes:

~~~promql
absent_over_time(
  up{job="checkout-api", environment="prod"}[5m]
)
~~~

Example detecting targets consistently failing scrapes in the window:

~~~promql
max_over_time(
  up{job="checkout-api", environment="prod"}[5m]
) == 0
~~~

The second query detects when the `up` series still exists and every sample in the window equals 0. If the `up` series vanishes completely, the expression may return nothing; you need another rule using `absent_over_time` or checking against an expected target inventory.

### Caution with `or vector(0)`

Sometimes `or vector(0)` is used to convert an empty vector into 0. Only do this when an absent metric genuinely means a count of zero and telemetry loss is monitored separately. Applied to heartbeats, queue lag, or SLO metrics, it can turn missing-data failures into healthy-looking numbers.

Example not to use mechanically:

~~~promql
sum(rate(http_requests_total{service="checkout-api"}[5m])) or vector(0)
~~~

This expression may be useful for an event summary table where missing series means zero events. However, it does not prove the exporter, scrape, or ingestion is still working. Also, `vector(0)` does not carry the same labels as the missing series; when joining or grouping by labels, verify the output.

## 7. Detecting Partial Series Loss

For multi-dimensional alerts, some series may disappear while others remain. In that case, the overall query still returns data and the rule may not enter No Data.

For example: checkout runs in two regions. `ap-southeast-1` still has metrics, while `ap-southeast-2` disappears completely. A service-wide `sum(rate(...))` query still returns a value, so Grafana will not necessarily report No Data.

Approaches to handle this:

1. Preserve the `region` label in queries and alerts to observe each region individually.
2. Maintain an inventory or expected metric listing regions/targets that must exist.
3. Create dedicated rules checking the absence of each required group.
4. Run external synthetic probes from each region.
5. Track current series count against expected count.

For example, if an independently exported inventory metric `expected_checkout_region` exists:

~~~promql
expected_checkout_region
unless on (region)
count by (region) (
  up{job="checkout-api", environment="prod"}
)
~~~

This expression returns regions that are expected but lack a corresponding `up` series. The inventory metric must be independent of the checked target; if it fails along with the source, the comparison loses detection capability.

Do not create high-cardinality labels to track individual users or transactions. Segment only along bounded operational dimensions such as `service`, `environment`, `region`, `cluster`, or `component`.

## 8. Handling Stale Data and Freshness

Data may still exist yet be too old. A range query can continue reading older samples within the lookback window; dashboards keep showing a line even though no new points arrive.

Define a freshness SLI for each source:

- Expected update interval of the metric or heartbeat.
- Normal ingest latency.
- Allowance for scrape retries or batch delays.
- Maximum age before data is considered stale.
- Action when breached and the owner receiving the alert.

For example, a heartbeat is expected every minute. You can alert when no samples arrive in 5 minutes:

~~~promql
absent_over_time(
  checkout_heartbeat_timestamp_seconds{environment="prod"}[5m]
)
~~~

If a metric is a Unix timestamp updated periodically, you can measure sample age:

~~~promql
time() - checkout_last_success_timestamp_seconds
~~~

Thresholds must account for how the metric is updated and clock synchronization. For timestamp metrics that are not refreshed when no events occur, large age may be valid behavior; an independent heartbeat is usually better for proving the exporter is alive.

## 9. Configuring in Grafana Cloud Alerting

In the Grafana Cloud UI, open Alerting, select the alert rule to configure, and locate the section for handling No data and Error/timeout. Menu labels may change across UI versions, so confirm the following fields:

1. **No data state:** select No Data, Alerting, Normal, or Keep Last State according to query semantics.
2. **Execution error/timeout state:** select Error, Alerting, Normal, or Keep Last State.
3. **Pending period (`for`):** how long the condition must hold before firing; do not use it to mask prolonged query errors.
4. **Keep firing for:** if used, how long to keep the alert firing after the condition stops being true; this is anti-flapping, not No Data handling.
5. **Evaluation group/interval:** evaluation frequency; must align with scrape and freshness windows.
6. **Labels and annotations:** `service`, `environment`, `team`, `severity`, `summary`, dashboard, and runbook.
7. **Notification policy:** route the primary alert, No Data, and Error to the right owners.

Do not configure state behavior and skip notification policies. No Data or Error states are only useful when the responsible party sees them and knows what to check next.

### Sample Policy Selections

| Rule | No Data | Error | Reason |
|---|---|---|---|
| Checkout SLO burn rate | No Data | Error | Cannot determine SLO status if SLI is missing or query fails |
| Exporter heartbeat | Alerting or No Data routed as an alert | Error | Heartbeat must continuously update |
| Optional business event count | Normal after confirming absent equals zero | Error | Zero events can be valid |
| Synthetic checkout | Alerting/No Data | Error | Losing probes also means losing journey verification |
| Exploratory dashboard | No Data | Display Error | Primarily for human viewing; not a paging rule |

This is a sample policy, not a mandatory configuration. Each rule needs owner confirmation of semantics, especially when queries only have data during certain hours or in certain regions.

## 10. Routing No Data and Error

No Data/Error alerts may need a different receiver than service alerts:

- **Service owner:** handles cases where queries show service or dependency degradation.
- **Observability/platform team:** handles datasource, query engine, credentials, scraping, ingestion, or rule evaluation.
- **Data pipeline owner:** handles delayed metrics, dropped samples, remote write, or stream ingestion.

Example labels should help distinguish the failure type:

~~~yaml
labels:
  service: checkout-api
  environment: prod
  team: payments-platform
  severity: warning
  alert_kind: telemetry
annotations:
  summary: "Checkout SLI query returned no data"
  description: >-
    The alert query completed without a usable series.
    Check scrape health, metric presence, labels and ingestion delay.
  runbook_url: "https://runbooks.example.invalid/checkout/no-data"
~~~

This is an annotation/label example for an organization-defined alert. If Grafana generates special `DatasourceNoData` or `DatasourceError` alert instances, verify the actual labels on those instances before writing matchers. Do not assume system-generated alerts automatically inherit every label from the original rule.

Group alerts by `service`, `datasource`, `rule`, and `region` when failures should be investigated together. Avoid lumping all datasource errors into one incident if they impact different teams. Do not use inhibition to suppress service alerts simply because a datasource is erroring; both issues may require two owners to coordinate.

## 11. Testing No Data and Error Behavior

Test in a staging folder or stack using test datasources and test contact points. Do not intentionally break production datasources or delete production metrics to verify behavior.

| Scenario | How to Simulate Test Data | Result to Confirm |
|---|---|---|
| Value equals 0 | Query returns series with value 0 | Rule evaluates numeric value per condition |
| Complete No Data | Valid query whose selector matches no series | Rule enters configured state; notification routes properly |
| Null/missing samples | Query returns frame without valid points | Clear behavior, not misread as zero |
| One region loses series | Keep region A, drop region B series | Rule detects partial absence via inventory |
| Scrape failure | Target exists, `up=0` | Target-down alert fires |
| Series disappears | Even `up` series is gone | Absent/heartbeat alert detects it |
| Query timeout | Use a test datasource with controlled timeout | Error state and datasource alert path work |
| Credential failure | Revoke permissions on test datasource | Error is classified and routed correctly |
| Datasource recovery | Restore connection and data | Evaluation resumes, state resolves per policy |
| Keep Last State | Create brief then prolonged outage | State holds as expected and independent monitor flags prolonged failure |

### End-to-End Verification

1. Record the initial state of the rule, datasource, and contact point.
2. Run the query directly in Explore to see if it returns zero, empty result, or error.
3. Open alert rule preview/evaluation to inspect data frames and state.
4. Trigger the test scenario in staging.
5. Verify the alert instance, labels, annotations, and No Data/Error state.
6. Confirm the notification policy selects the right contact point.
7. Verify provider acceptance, test device receipt, and on-call acknowledgment.
8. Restore the datasource/series; confirm the rule re-evaluates and resolves notifications properly.
9. Save timestamps, query results, rule state history, and notification delivery evidence.

## 12. Runbook When Data Is Missing or Queries Fail

The runbook should start by classifying the outcome:

1. **Test the query directly:** did the query succeed? Is the result zero, empty, null, or error?
2. **Check selector scope:** are `service`, `environment`, `region`, labels, and time range right?
3. **Check freshness:** when did the latest sample arrive? Does it exceed the expected scrape/ingest cycle?
4. **Check target health:** are `up`, service discovery, and exporter status healthy?
5. **Check datasource:** permissions, tokens, query timeout, rate limits, network, DNS, and backend health.
6. **Check partial series:** is one region, cluster, or partition missing while others still have data?
7. **Cross-check synthetic/business signals:** can users actually complete the journey?
8. **Recover and verify:** re-run the query, confirm new samples, check alert state and resolved notifications.
9. **Record root cause:** distinguish service failure, instrumentation, scraping, ingestion, datasource, and rule configuration issues.

Never flip No Data to Normal just to close an incident. Before changing policy, prove that having no data is valid and that independent telemetry-loss monitoring is in place.

## 13. Monitoring Query and Alert Quality

Include these indicators on observability dashboards:

- Number of alert rules in No Data and Error by datasource/team.
- Age of the newest sample for critical metrics/heartbeats.
- Evaluation success rate and evaluation duration.
- Query timeouts, rate limits, and authentication errors.
- Expected vs. active series count by region/cluster.
- Time from datasource recovery until alerts return to normal.
- Number of notifications triggered by No Data/Error and false-positive rate.

Datasource monitoring must have an independent observation path. If both dashboards and alerts monitoring datasource A depend on datasource A, an outage of A can blind the detection signal itself. Use out-of-band heartbeats, platform health checks, or another datasource to monitor.

## 14. Common Configuration Mistakes

- **Treating No Data as zero:** hides dead exporters or stopped scrapes.
- **Treating all No Data as critical:** pages during low traffic or when optional metrics are uninitialized.
- **Setting Error to Normal:** hides unevaluable queries.
- **Using Keep Last State indefinitely:** preserves stale status with no independent telemetry alert.
- **Monitoring only service-wide totals:** misses a region or partition losing series.
- **Adding `or vector(0)` to every query:** erases the distinction between valid zero and lost telemetry.
- **Ignoring freshness:** dashboards show historical lines while no new samples arrive.
- **Only testing queries in Explore:** fails to verify alert state, routing, and notifications.
- **Routing system alerts to the wrong owner:** datasource errors go to the service team when only the platform team can fix them.
- **Using `for` to mask query errors:** delays detection without fixing the underlying failure.

## 15. Pre-Deployment Checklist

- [ ] Determined whether the query returns zero, empty, null, partial data, or execution error.
- [ ] Defined whether the series must exist and its expected update cadence.
- [ ] Selected No Data state according to each rule's semantics.
- [ ] Selected Error/timeout state and assigned an owner.
- [ ] Avoided using Normal to hide telemetry or datasource errors.
- [ ] Keep Last State has independent monitoring and clear operational bounds.
- [ ] Dedicated alerts exist for missing/stale telemetry and datasource health.
- [ ] Partial series presence is checked across regions/clusters/partitions.
- [ ] Every `or vector(0)` has a business justification and missing-data monitor.
- [ ] No Data/Error alerts are routed to the right team.
- [ ] Runbook separates service, query, datasource, and ingestion failures.
- [ ] Tested zero, No Data, Error, partial absence, recovery, and notifications in staging.

## Conclusion

Designing behavior for no data or query failures begins with distinguishing valid zeros, No Data, stale/partial data, and Query Errors. Choose states based on signal semantics, build independent monitors for telemetry and datasources, route errors to the right owners, and test the entire notification lifecycle. Missing data does not mean a service is healthy; a failing query is not proof a service is broken either. You need the right signals to tell them apart and act accurately.
