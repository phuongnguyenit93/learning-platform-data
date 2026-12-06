# Observing Rule Health, Evaluation Errors, and Delivery Failures

An alerting system can stay silent even during a live service outage. The root cause is not always the alert condition itself: rules may fail to load, evaluations may error out, groups may fall behind schedule, Prometheus may fail to send alerts to Alertmanager, or Alertmanager may fail to deliver notifications to receivers. Monitoring firing alert counts alone leaves responders blind to failures inside the alerting pipeline itself.

To trust alerts, you must observe the entire lifecycle from rule evaluation through human acknowledgement. Every stage exposes its own states, metrics, and logs. A rule with zero firing alerts may indicate a healthy service, an expression returning an empty vector, or vanished input data. Similarly, a notification processed by Alertmanager does not prove the provider delivered it to a device, let alone that an on-call engineer read and acknowledged it.

After this lesson, you will be able to:

- Monitor rule groups, alert states, and evaluation errors in Prometheus.
- Detect slow rule evaluations, missed iterations, or persistent failures.
- Distinguish expression errors, missing data, unloaded rules, and non-firing alerts.
- Monitor Prometheus alert dispatch to Alertmanager instances.
- Detect notification failures, latency, and queue backlogs in Alertmanager.
- Distinguish provider acceptance, device delivery, and human acknowledgement.
- Build dashboards, alerts for the alerting system itself, and end-to-end investigation runbooks.
- Test the pipeline using synthetic alerts and test receivers.

## 1. Observing the Full Alerting Lifecycle

An alert travels through multiple components from Prometheus to an on-call responder:

~~~mermaid
flowchart TD
    A["Scrape metrics"] --> B["Prometheus rule files loaded"]
    B --> C["Rule group evaluation"]
    C --> D["Alert state: inactive / pending / firing"]
    D --> E["Prometheus notifier queue"]
    E --> F["Alertmanager API"]
    F --> G["Route, group, inhibit, silence"]
    G --> H["Notification queue and receiver"]
    H --> I["Email / chat / pager / webhook"]
    I --> J["Provider delivery"]
    J --> K["Human acknowledgement"]
~~~

Each stage can fail independently:

1. **Scrape:** target down, exporter error, or metrics not collected.
2. **Rule loading:** invalid file syntax, unloaded rule group, or failed reload.
3. **Evaluation:** PromQL error, query exceeds limits, or group misses its interval.
4. **Alert state:** expression returns no series, labels shift, or `for` duration has not elapsed.
5. **Notifier:** Prometheus cannot reach Alertmanager or the outbound queue fills up.
6. **Alertmanager processing:** alert misses intended routes, hits a silence or inhibition, or receiver config is invalid.
7. **Notification:** receiver timeout, provider rejection, exhausted quota, or network outage.
8. **Delivery and acknowledgement:** provider accepts the request, yet the device or responder never receives or acknowledges it.

Never use a single "alert count" metric to represent pipeline health. Monitor each stage and maintain independent signals for the observability of the monitoring stack itself.

## 2. Distinguishing Rule Health from Alert State

Prometheus tracks two separate concepts:

- **Rule:** configuration loaded and evaluated on a rule group's schedule.
- **Alert instance:** output of an alerting rule for a specific label set, holding state `inactive`, `pending`, or `firing`.

A rule can be healthy and evaluating cleanly while producing zero alerts because conditions are normal. Conversely, an alert instance may still be firing from a prior cycle while the most recent evaluation errored. Check rule health, last evaluation, and alert state together.

### Common states

| State | Meaning | What to inspect |
|---|---|---|
| Rule loaded / healthy | Rule is loaded and latest evaluation reported no error. | Evaluation duration, sample count, and expression output. |
| Rule evaluation error | Prometheus failed to evaluate the rule on its latest run. | `lastError`, logs, PromQL, query timeout, and resource limits. |
| Rule group delayed | Evaluation duration approaches or exceeds interval, or group misses iterations. | Rule count, heavy queries, concurrency, and Prometheus load. |
| Alert inactive | Alert condition is false or expression returns no series. | Input metrics, labels, and selectors. |
| Alert pending | Condition is true, but `for` duration has not elapsed. | Pending duration and evaluation cadence. |
| Alert firing | Condition persisted long enough per configuration. | Labels, annotations, route, and send status. |
| Alert absent | No alert instance exists in current evaluation output. | Distinguish healthy no-incident state from missing data or unloaded rules. |

### Pending and firing are not errors

Consider a rule with `for: 5m`. Once the expression holds, the alert enters `pending`. Only after persisting through the required duration does it transition to `firing`. If the underlying metric vanishes, series may disappear from results and the alert may transition per Prometheus semantics. Never assume evaluation failed simply because an alert has not fired yet.

Equally, zero firing alerts never prove a rule is working properly. Inspect `lastEvaluation`, health, and input metrics.

## 3. Inspecting Rule Status in Prometheus

Prometheus provides a Rules web UI page and HTTP APIs to inspect rule groups.

Key items to check:

- Rule file and group containing the rule.
- Whether the rule is loaded.
- Rule `health` and `lastError`.
- Last evaluation timestamp and evaluation duration.
- Alert instances generated by the rule.
- Pending/firing states and final labels.
- Whether recording rules are emitting new series.

Common APIs:

~~~text
GET /api/v1/rules
GET /api/v1/alerts
~~~

The `/api/v1/rules` endpoint returns rule groups with details like `health`, `lastError`, `lastEvaluation`, and `evaluationTime` depending on rule type and version. `/api/v1/alerts` shows active alert instances. Consult documentation for your exact Prometheus version because response fields can vary.

### Distinguishing rule load errors from evaluation errors

**Load errors** occur when Prometheus cannot parse or load a rule file. Rules may be absent from the active list altogether. Check logs during reloads and reload status.

**Evaluation errors** occur when a loaded rule cannot execute its expression during an evaluation cycle. Causes include:

- Malformed PromQL or syntactically invalid metric references.
- Query exceeding timeout or sample limits.
- Invalid vector matching operations.
- Insufficient query engine resources.
- Rules relying on data or series assumptions that fail at runtime.

Missing metrics typically cause expressions to return an empty vector rather than an evaluation error. That is why you must monitor both expression output and rule health.

## 4. Monitoring Rule Evaluation Metrics

Prometheus exposes internal metrics covering rule evaluations and rule groups. Metric names can vary by version; verify on your running instance's `/metrics` endpoint.

Commonly useful metrics:

| Metric | Meaning | What it detects |
|---|---|---|
| `prometheus_rule_evaluations_total` | Total rule evaluations executed. | Whether rules are actually running over time. |
| `prometheus_rule_evaluation_failures_total` | Number of failed evaluations. | PromQL errors, query timeouts, or execution limits. |
| `prometheus_rule_group_last_duration_seconds` | Duration of the group's latest evaluation. | Groups running slow or nearing their interval. |
| `prometheus_rule_group_interval_seconds` | Configured group evaluation interval. | Comparing execution time against expected cadence. |
| `prometheus_rule_group_iterations_missed_total` | Number of missed evaluation iterations. | Groups failing to keep up with schedule. |
| `prometheus_rule_group_last_evaluation_timestamp_seconds` | Timestamp of latest group evaluation. | Detecting groups that stopped evaluating recently. |
| `prometheus_rule_group_last_evaluation_samples` | Samples processed in latest evaluation. | Catching sudden query scale spikes. |

Rule group metrics typically carry labels identifying the file or group. Inspect live labels before writing dashboards and alerts; do not assume identical label schemas across versions.

### Monitoring evaluation failures

Example query to catch new evaluation failures:

~~~promql
sum by (instance) (
  rate(prometheus_rule_evaluation_failures_total[5m])
) > 0
~~~

This identifies which instance is recording evaluation failures. Adjust aggregation labels if your environment uses different labels.

Never inspect raw counter totals alone. Use `rate` or `increase` over a window to see whether failures are ongoing rather than historical.

### Monitoring duration relative to interval

Example:

~~~promql
prometheus_rule_group_last_duration_seconds
/
prometheus_rule_group_interval_seconds
> 0.8
~~~

A ratio near `1` shows a group consuming nearly its entire budget between evaluations. `0.8` is an illustrative early-warning threshold; tune it to load, stability, and freshness needs.

If evaluation duration exceeds the interval, the group can miss iterations or build backlog. Groups are not always fully isolated; resource contention or concurrency limits can affect neighboring groups too.

### Detecting stale rule group evaluations

Compare current time to the latest evaluation timestamp:

~~~promql
time() - prometheus_rule_group_last_evaluation_timestamp_seconds > 2 * prometheus_rule_group_interval_seconds
~~~

This illustrative query spots groups whose last evaluation is older than two intervals. Check labels, group intervals, and behavior on Prometheus startup or idle groups. Intentionally paused or inactive groups should be excluded per explicit policy.

## 5. Investigating Evaluation Errors

When a rule group reports `health="err"` or failure counters climb, inspect in order:

1. Identify the affected rule file, group, and alerting/recording rule.
2. Check `lastError` and Prometheus logs at the failure timestamp.
3. Run the expression standalone in the expression browser at the same timestamp and label scope.
4. Verify input metrics exist and are freshly scraped.
5. Check query timeouts, sample limits, and execution caps.
6. Inspect vector matching, cardinality, and joins.
7. Compare evaluation duration and sample counts before and after recent edits.
8. Check whether the group contains too many rules or heavy concurrent queries.
9. Run `promtool check rules` and `promtool test rules` to verify syntax and sample behavior.
10. After fixing, verify the rule loads cleanly, reports `health="ok"`, and completes its next evaluation.

### Common symptoms and causes

| Symptom | Possible cause | How to check |
|---|---|---|
| Rule missing from Rules page | File not loaded, bad path, or failed reload. | Startup/reload logs, flags, and reload status. |
| Health `err` with `lastError` | Broken expression or execution failure. | `lastError`, PromQL, and logs. |
| Rising evaluation duration | High cardinality, long ranges, heavy joins, or subqueries. | Sample counts, query stats, and selectors. |
| Rising missed iterations | Slow groups or overloaded Prometheus. | Duration/interval ratio, CPU, memory, and concurrency. |
| Rule healthy yet alerts vanish | Expression returns empty vector, labels shifted, or inputs stale. | Query results, scrape health, and labels. |
| Recording rule emits no series | Rule stalled, empty expression, or changed output labels. | Rule status and input metrics. |

### Using `promtool`

Validate rule syntax:

~~~bash
promtool check rules /etc/prometheus/rules/*.yml
~~~

Unit test alerting/recording rules against sample data:

~~~bash
promtool test rules /etc/prometheus/tests/rules_test.yml
~~~

Paths depend on your deployment layout. Run a `promtool` version matching production Prometheus. Syntax checks never prove queries perform well against live production cardinality; keep watching evaluation duration and failure rates post-deploy.

## 6. Tracking Alerts from Prometheus to Alertmanager

Once an alert fires, Prometheus must dispatch it to configured and discovered Alertmanagers. Delivery can fail even when rule evaluation is completely healthy.

Commonly used Prometheus notifier metrics:

| Metric | Meaning |
|---|---|
| `prometheus_notifications_alertmanagers_discovered` | Alertmanager endpoints found via service discovery. |
| `prometheus_notifications_alertmanagers` | Alertmanager endpoints currently active/usable per notifier state. |
| `prometheus_notifications_sent_total` | Notification requests sent. |
| `prometheus_notifications_errors_total` | Errors encountered sending notifications. |
| `prometheus_notifications_dropped_total` | Notifications dropped. |
| `prometheus_notifications_queue_length` | Length of outbound notification queue. |

Exact metric names and semantics vary across versions or notifier configurations. Inspect `/metrics` and version docs before adding them to dashboards.

### Signs of Prometheus-to-Alertmanager failures

- Discovered Alertmanager count drops to `0` or dips unexpectedly.
- Notification errors increase continuously.
- Queue length grows without corresponding send rate.
- Logs show connection refused, timeouts, TLS errors, DNS failures, or unexpected HTTP statuses.
- Prometheus reaches some Alertmanagers but fails on other endpoints.
- Alerts appear firing in Prometheus yet remain absent in Alertmanager.

Example dispatch error query:

~~~promql
sum by (instance) (
  rate(prometheus_notifications_errors_total[5m])
) > 0
~~~

Monitoring queue depth:

~~~promql
prometheus_notifications_queue_length > 0
~~~

Sustained elevated queue depth matters far more than a brief spike. Inspect queue capacity, send rate, error rate, and Alertmanager health together.

### Verifying alerts arrived at Alertmanager

Check step by step:

1. Alert instance is firing in Prometheus.
2. Prometheus shows discovered Alertmanager endpoints and zero notifier errors.
3. `sent` counter rises or logs confirm successful dispatch.
4. Alert appears on Alertmanager's Alerts page or API.
5. Received labels match Prometheus's final outgoing labels.

Common Alertmanager APIs:

~~~text
GET /api/v2/alerts
GET /api/v2/status
~~~

Check version documentation and any authentication/proxy layers. An alert may arrive at Alertmanager yet be muted at notification time by a silence or inhibition; it will still appear in the alert list.

## 7. Tracking Notification Failures in Alertmanager

Alertmanager receives alerts, applies routing, grouping, inhibition, and silences, then dispatches notifications via receivers. An alert may fail to produce a notification because:

- It failed to match the intended route or landed on the default receiver.
- An active silence matched it.
- A qualifying source alert inhibited it.
- It merged into a previously notified group awaiting the next update or reminder tick.
- The receiver is misconfigured or the integration is invalid.
- The provider or network rejected the request.

Commonly useful Alertmanager metrics:

| Metric | Meaning |
|---|---|
| `alertmanager_notifications_total` | Notifications processed/sent per version semantics. |
| `alertmanager_notifications_failed_total` | Failed notification attempts. |
| `alertmanager_notification_latency_seconds` | Processing/sending latency for notifications. |
| `alertmanager_notifications_queue_length` | Notification queue length if exposed by your version. |
| `alertmanager_dispatcher_aggregation_groups` | Number of active aggregation groups managed. |
| `alertmanager_alerts_received_total` | Alerts received, if exposed in your version. |

Verify exact metric names and `integration`/`receiver` labels on your live Alertmanager `/metrics` endpoint, as names and labels differ across versions.

### Monitoring notification failures

Example:

~~~promql
sum by (integration) (
  rate(alertmanager_notifications_failed_total[5m])
) > 0
~~~

If your version lacks the `integration` label, substitute available labels or omit grouping. Never compute a failure ratio by dividing `failed` by `notifications_total` without verifying whether the denominator counts total attempts or only successes. Track `failed` and `total` counters separately, then derive ratios matching your version's exact semantics.

### Monitoring delivery latency

Histogram latency can be queried by quantile when exposed as buckets:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, integration) (
    rate(alertmanager_notification_latency_seconds_bucket[5m])
  )
)
~~~

If your version exposes latency as a summary or another metric type, this query will not apply. Inspect live series before using `histogram_quantile`.

## 8. Distinguishing Routing, Suppression, and Delivery Failures

An alert producing no notification does not automatically mean receiver delivery failed. Pinpoint the exact stage where it stopped.

| Observation | Likely cause | Next check |
|---|---|---|
| Alert missing in Prometheus | Rule not firing, missing input, or rule error. | Rule health, expression, and scrapes. |
| Alert firing in Prometheus, missing in Alertmanager | Prometheus notifier failure, wrong endpoint, or network/TLS issue. | Prometheus notifier metrics/logs and Alertmanager endpoint. |
| Alert present in Alertmanager, no notification | Silence, inhibition, grouping/dedup, or unexpected route. | Alert labels, route tree, active silences, and inhibitions. |
| Notification failure counter rising | Receiver/provider rejecting or timing out. | Alertmanager logs, receiver config, provider status, and credentials. |
| Provider accepts request, responder receives nothing | Delivery, device, network, or contact directory issue. | Delivery receipts, device settings, and on-call contacts. |
| Responder receives notice, fails to acknowledge | Message clarity, escalation, or human process gap. | Paging policy, roster, timeouts, and acknowledgement workflow. |

### Auditing routes and receivers

Verify:

- Alert labels match the route's matchers.
- Whether the route sets `continue` or stops after matching.
- Which receiver was actually selected.
- Whether the group key merged the alert into another notification group.
- Whether any silence or inhibition applies.
- Whether templates fail to render or miss fields.
- Whether the receiver URL, token, and integration settings are valid.

Never expose receiver secrets in dashboards or debug logs. When suspecting invalid credentials, inspect secret references and auth status through approved channels.

## 9. Provider Accepted, Delivered, and Acknowledged

These represent three distinct milestones:

| State | Meaning | Source of truth |
|---|---|---|
| Accepted | Provider received the request and queued/accepted processing. | HTTP or API response from the provider. |
| Delivered | Notification reached the target device or mailbox, where provider reporting supports it. | Delivery receipt or provider event. |
| Acknowledged | On-call responder explicitly claimed responsibility. | Paging/on-call platform or incident tool. |

Alertmanager typically knows only whether a receiver HTTP/API call succeeded or failed. It cannot verify that someone read an email, saw a push alert, or answered a call. For urgent pages, integrate a paging service supporting acknowledgements and escalations.

Webhooks can also succeed at the receiver while the HTTP response drops on the network. Alertmanager retries can therefore deliver duplicate payloads for the same event. Receivers should be idempotent, keyed on page/group identity or event ID to prevent duplicate side effects.

## 10. Building Dashboards for Alerting System Health

An operational dashboard should organize rows along the pipeline rather than merely counting firing alerts.

### Row 1: Rule loading and evaluation

- Loaded rule group count.
- Rule groups with `health="err"`.
- Evaluation failure rate.
- Evaluation duration vs. interval.
- Missed iterations.
- Last evaluation age.
- Samples processed per group.

### Row 2: Alert state and notifier

- Alert instances by `inactive`/`pending`/`firing`.
- Firing alerts by service/severity.
- Discovered Alertmanager endpoints.
- Notification send errors.
- Notifier queue length.
- Alerts firing in Prometheus but absent in Alertmanager.

### Row 3: Alertmanager and receivers

- Notification totals and failures by integration.
- Notification latency p50/p95 where supported.
- Queue length.
- Aggregation groups.
- Receiver errors by provider.
- Retries or timeouts in logs.

### Row 4: Delivery and human response

- Provider accepted/delivered counts.
- Delivery latency.
- Page acknowledgement latency.
- Escalation count.
- Unreachable on-call rate.
- Synthetic notification test success.

The delivery and human-response row generally requires data from your paging provider or incident platform rather than Prometheus/Alertmanager alone.

## 11. Alerting on the Alerting System Itself

The monitoring stack must monitor itself, while avoiding circular dependencies where monitoring alerts depend exclusively on the broken component.

Illustrative rules:

~~~yaml
groups:
  - name: prometheus-rule-health
    rules:
      - alert: PrometheusRuleEvaluationFailures
        expr: |
          sum by (instance) (
            rate(prometheus_rule_evaluation_failures_total[5m])
          ) > 0
        for: 5m
        labels:
          severity: page
          team: observability
        annotations:
          summary: "Prometheus rule evaluation is failing"
          description: "Instance {{ $labels.instance }} is recording evaluation failures."

      - alert: PrometheusRuleGroupsRunningSlow
        expr: |
          prometheus_rule_group_last_duration_seconds
          /
          prometheus_rule_group_interval_seconds
          > 0.8
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Rule group nearing evaluation interval"
          description: "Check heavy queries, sample counts, and Prometheus load."
~~~

Verify metric labels and names against your running version. You may need to filter specific groups or exclude out-of-scope rule groups.

Example monitoring Prometheus dispatch errors:

~~~yaml
groups:
  - name: prometheus-notifier-health
    rules:
      - alert: PrometheusAlertmanagerSendErrors
        expr: |
          sum by (instance) (
            rate(prometheus_notifications_errors_total[5m])
          ) > 0
        for: 5m
        labels:
          severity: page
          team: observability
        annotations:
          summary: "Prometheus cannot reliably send alerts"
          description: "Check Alertmanager discovery, network, TLS, and notifier queue."
~~~

Alertmanager must also be monitored from an independent system or an out-of-band check. If every alert about Alertmanager routes only through the broken Alertmanager itself, responders will never hear about the outage. Use external synthetic checks, provider status monitoring, or an independent emergency channel commensurate with risk.

## 12. End-to-End Testing with Synthetic Alerts

A synthetic alert verifies the path from Prometheus through receivers and optionally to acknowledgement. Design it so it is never mistaken for a live production incident.

Recommended procedure:

1. Create a test rule carrying clear labels like `alert_type=synthetic` and `severity=info`.
2. Route it to a test receiver—never into production paging without explicit approval.
3. Verify the rule loads and evaluates cleanly.
4. Verify the alert transitions to `firing`.
5. Verify Prometheus delivers the alert to Alertmanager.
6. Verify Alertmanager selects the intended receiver and generates a notification.
7. Verify provider acceptance and delivery receipts where available.
8. Acknowledge on the test paging endpoint or via a designated tester.
9. Resolve the alert and verify the resolved update flows through.
10. Record timestamps at every stage and raise a separate failure if any step stalls.

Run synthetic tests on a schedule and after changes to rules, routes, receivers, credentials, or providers. Add an independent watchdog to detect when the synthetic test itself stops running; otherwise, "zero errors" may just mean the test vanished.

### Controlled failure-mode testing

In staging or against test receivers, simulate:

- Unreachable Alertmanager endpoint.
- Receiver returning HTTP 5xx or timing out.
- Expired provider credentials.
- Growing notification queue.
- Unmatched route.
- Accidental silence or inhibition match.
- Template missing an expected annotation.
- Provider accepted with no delivery receipt.
- Duplicate webhook deliveries at the receiver.

Verify each scenario generates the expected metrics, logs, or states. Never break production routes or providers just to test.

## 13. Runbook When Alerts Never Arrive

1. **Confirm the incident:** did the service actually degrade, and should the alert condition have matched?
2. **Check scraping:** are input metrics fresh and are series present?
3. **Check rule loading:** does the rule appear in `/api/v1/rules` with zero load errors?
4. **Check evaluation:** inspect `health`, `lastError`, `lastEvaluation`, duration, and missed iterations.
5. **Check alert state:** is the instance `inactive`, `pending`, or `firing`, and what are its final labels?
6. **Check Prometheus notifier:** inspect discovered Alertmanagers, send errors, queue depth, and logs.
7. **Check Alertmanager:** did the alert arrive, and which route/receiver matched?
8. **Check suppression:** did a silence or inhibition apply, or did grouping/dedup delay sending?
9. **Check receiver:** did the integration hit auth failures, timeouts, quotas, or template errors?
10. **Check provider:** was the request accepted, delivered, or rejected?
11. **Check recipient:** inspect devices, connectivity, on-call schedule, and acknowledgement state.
12. **Recover and verify:** send a synthetic alert over the same path and log per-stage timestamps.

### Incident note template

~~~text
Alert:
- Alertname:
- Service / environment:
- First firing time:
- Prometheus instance:

Rule:
- Rule file / group:
- Health / lastError:
- Last evaluation:
- Evaluation duration:

Prometheus -> Alertmanager:
- Discovered endpoints:
- Send errors:
- Queue length:
- Alert visible in Alertmanager:

Alertmanager -> Receiver:
- Matched route / receiver:
- Silence or inhibition:
- Notification failed:
- Provider accepted / delivered:

Human response:
- On-call recipient:
- Acknowledged at:
- Escalation:

Conclusion:
- Failed stage:
- Evidence:
- Recovery action:
~~~

Capturing metrics and timestamps per stage avoids guesswork based on a single isolated log line.

## 14. Common Mistakes

- Monitoring only firing alerts without monitoring rule health.
- Treating a rule generating zero alerts as an evaluation failure.
- Confusing an empty vector caused by missing metrics with an expression error.
- Ignoring `lastEvaluation` timestamps and missed iterations.
- Missing rule group evaluation durations creeping near the interval.
- Assuming a successful Prometheus send means a human received the notice.
- Failing to separate Prometheus-to-Alertmanager errors from Alertmanager-to-receiver errors.
- Blaming receiver failures when alerts were actually silenced or inhibited.
- Calculating failure ratios using denominators with mismatched semantics.
- Running histogram queries on metrics exposed as summaries or gauges.
- Neglecting outbound queues and retries.
- Relying solely on Alertmanager to alert when Alertmanager itself is down.
- Skipping tests for provider delivery and human acknowledgement.
- Non-idempotent receiver webhooks creating duplicate tickets or incidents on retries.

## 15. Checklist Before Promoting the Monitoring Pipeline to Production

- [ ] Rule files pass `promtool` checks before reloading.
- [ ] Rule groups are monitored for `health`, `lastEvaluation`, and `lastError`.
- [ ] Alerts exist for evaluation failures and missed iterations.
- [ ] Evaluation duration is tracked relative to group interval.
- [ ] Scrape health and missing series are monitored.
- [ ] Pending and firing alert states are tracked distinctly.
- [ ] Prometheus Alertmanager discovery and notifier errors are monitored.
- [ ] Notification queues have thresholds and owners.
- [ ] Alertmanager routes, receivers, silences, and inhibitions are inspectable.
- [ ] Notification failures and latencies are tracked per integration where metrics support it.
- [ ] Metric names and labels are verified on the running version.
- [ ] Provider accepted, delivered, and acknowledged states are distinguished.
- [ ] Periodic synthetic alerts exercise a test path.
- [ ] An independent watchdog or out-of-band channel detects monitoring stack outages.
- [ ] Receivers handle retries idempotently.
- [ ] Runbooks document checkpoints for every stage.
- [ ] Tested rule, notifier, Alertmanager, and provider failure modes in a test environment.

## Conclusion

Alert reliability depends on the entire pipeline—from scraping and rule loading to evaluation, notifier dispatch, Alertmanager processing, receivers, provider delivery, and human acknowledgement. Monitor rule health, `lastError`, evaluation duration, missed iterations, notifier queues, send errors, and notification failures separately. When an alert goes missing, find the last successful stage and inspect the step immediately after it. Periodic synthetic notifications paired with independent out-of-band monitoring ensure you catch failures early whenever the alerting system loses the ability to report its own outages.
