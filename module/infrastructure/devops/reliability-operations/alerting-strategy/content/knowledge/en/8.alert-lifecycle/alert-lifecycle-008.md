# Handling Alerts Recurring After a Brief Recovery

An alert can transition to resolved and then fire again just minutes later. This commonly happens when metrics oscillate near a threshold, a service recovers temporarily, a dependency flaps, or observability data arrives unevenly. If every trigger creates a new notification, on-call responders receive bursts of near-identical alerts and struggle to recognize an ongoing incident.

In `DEVOPS_ALERTING_STRATEGY`, distinguish **a repeated notification for one alert instance**, **an alert that resolved and re-triggered**, and **multiple alert instances reflecting the same incident**. Each case needs a different solution. This lesson focuses on recognizing alerts recurring after brief recovery, stabilizing recovery conditions, keeping alert identities consistent, grouping notifications, and testing to cut noise without hiding real incidents.

## Learning Outcomes

After this lesson, you can:

- Distinguish repeated notifications, re-triggered alerts, and multiple alerts sharing a root cause.
- Identify causes of recurring alerts such as oscillating thresholds, missing data, incomplete recovery, or flapping dependencies.
- Choose `for`, `keep_firing_for`, recovery windows, and hysteresis suited to the signal.
- Keep labels stable so the system recognizes the same alert instance across evaluations.
- Use grouping, deduplication, and inhibition to reduce duplicate notifications while keeping needed context.
- Build handling workflows and test scenarios where alerts resolve and re-fire within short windows.

## 1. Distinguishing Three Types of "Repeating Alerts"

Not all similar-looking notifications are the same event. Before modifying rules or lengthening timers, identify exactly what is repeating.

| Phenomenon | What Happens? | Signs to Recognize | Primary Fix |
|---|---|---|---|
| Notification repeated | Same alert stays firing; system re-sends periodically | Alert instance never resolved; new send time matches `repeat_interval` or repeat policy | Tune repeat policy, progress updates, and escalation workflow |
| Alert resolves then re-triggers | Condition cleared, alert ended, then violated again | Resolved event followed by new firing; may share fingerprint if labels match | Investigate unstable recovery, threshold oscillation, `for`, `keep_firing_for`, and hysteresis |
| Multiple alerts reflect one incident | Multiple rules or instances fire from one cause | Multiple fingerprints, same service/dependency/time window, or same incident | Grouping, correlation, inhibition, and identifying root alert |

All three can occur together. For instance, a flapping issue makes an alert resolve and fire repeatedly; each firing also emits notifications; meanwhile instances across multiple regions report errors. Inspect the state timeline and notification history before changing configurations.

## 2. Why Do Alerts Recur After a Brief Recovery?

### Metrics Oscillating Around a Single Threshold

Suppose a rule triggers when CPU exceeds 85%. CPU rises to 87%, alert fires; then drops to 83%, alert resolves; minutes later rises to 86%, alert fires again. If a metric naturally hovers around 85%, the system repeatedly loops firing/resolved with no meaningful change in user impact.

Similar behavior happens with:

- Error ratios fluctuating during low traffic.
- p95 latency hovering near a threshold.
- Queue depth rising and falling in consumer processing batches.
- Capacity or connection counts varying near limits.
- Health checks failing on one probe while succeeding on another.

### Signal Recovery Before Service Recovery

A metric may return to normal while incident aftereffects persist. For example, an API responds quickly again while queues stay backlogged; error ratios drop while timed-out transactions remain unreconciled; a database recovers while replication lag remains high. If a rule tracks only a short-term symptom, it may resolve too early.

Distinguish:

- **Signal recovery:** the metric used in the rule returns to normal range.
- **Capacity recovery:** the service can handle normal load again and dependencies are stable.
- **User-outcome recovery:** affected transactions, data, or jobs have been processed or have a clear remediation plan.

An alert may resolve when its technical condition clears, but incidents should close only after protected outcomes are verified.

### Missing or Unevenly Arriving Data

Scrape failures, vanished targets, stale metrics, or delayed ingest pipelines can cause an alert expression to stop returning series. An alert disappearing from the UI in this case does not mean the service recovered. Once data resumes, the rule can fire a new alert instance.

Common causes:

- Exporters or collectors restarting.
- Service discovery adding/removing targets and altering label sets.
- Event-only metrics absent during zero-traffic gaps.
- Clock skew or late-arriving samples shifting query windows.
- Joins or label filters dropping series on certain evaluations.

Create dedicated rules tracking telemetry quality. Never treat "no data" as proof of recovery.

### Flapping Dependencies or Serving Capacity

A dependency can recover briefly and fail again. For example, a database connection pool hits its limit, some retried requests succeed, and errors return as load rises. Here, recurring alerts signal an unresolved root cause. Increasing wait timers reduces notifications but does not replace finding the cause.

## 3. Investigating Before Modifying Rules

When noticing recurring alerts, gather evidence in order:

1. **Timeline:** timestamps of Pending, Firing, Resolved, and sent notifications for each occurrence.
2. **Fingerprint and labels:** do occurrences share `alertname`, `service`, `environment`, `region`, `operation`, and fingerprint?
3. **Raw metrics:** did values oscillate near the threshold or were there data gaps?
4. **User data:** did SLIs or live transactions recover alongside the metric?
5. **Dependencies:** did databases, caches, brokers, gateways, or external providers fluctuate?
6. **Deployment history:** did rollouts, config changes, autoscaling, or scheduled jobs coincide?
7. **Notification pipeline:** is the message a repeat of an active firing alert, or a new notification after a resolve?

A simple timeline table helps distinguish them:

| Timestamp | Rule State | Metric / SLI | Notification | Interpretation |
|---|---|---|---|---|
| 10:00 | Pending | Error ratio exceeds threshold | Not sent | Condition just started |
| 10:03 | Firing | Still above threshold | Firing notification | Incident confirmed |
| 10:05 | Resolved | Metric drops below threshold | Resolved notification | Signal recovered |
| 10:08 | Pending | Error ratio exceeds again | Not sent | Possible recurrence |
| 10:11 | Firing | Still above threshold | New firing notification | Determine same incident or new outage |

If the alert stayed firing continuously from 10:03 to 10:11 and a notification arrived at 10:08, that may just be a repeat notification. Inspect rule state and fingerprints rather than relying on notification titles.

## 4. Using Hysteresis to Prevent Toggling Around One Threshold

### Separate Trigger and Recovery Thresholds

Hysteresis uses two thresholds: a trigger threshold and a recovery threshold. When the signal crosses the upper threshold, the alert triggers. Afterward, it only recovers when the signal falls below the lower threshold.

Example:

- Trigger when queue age exceeds 10 minutes.
- Recover only when queue age drops below 5 minutes.

The band between 5 and 10 minutes is a state-holding zone. As queue age drops from 12 to 8 minutes, the alert keeps firing; only once it drops under 5 minutes is recovery confirmed.

Hysteresis is especially helpful for noisy metrics or signals hovering around a boundary. Both thresholds must have operational meaning; never pick an arbitrary gap. If the recovery threshold is too low, alerts linger long after risk fades. If too close to the trigger threshold, flapping persists.

### Prometheus Implementation Example

Prometheus alert rules typically evaluate stateless expressions. To implement hysteresis, you can represent state via metrics or recording rules, or use an external state controller. The simple example below uses two rules to represent two thresholds; in practice, maintain state and combine them using a mechanism supported by your platform.

```yaml
groups:
  - name: queue-alerts
    rules:
      - alert: QueueAgeHigh
        expr: queue_oldest_message_age_seconds{queue="orders"} > 600
        for: 3m
        labels:
          severity: page
          service: order-processing
        annotations:
          summary: "Oldest message age in orders queue exceeded 10 minutes"

      - alert: QueueAgeRecovered
        expr: queue_oldest_message_age_seconds{queue="orders"} < 300
        for: 5m
        labels:
          severity: info
          service: order-processing
        annotations:
          summary: "Orders queue stayed under 5 minutes for 5 minutes"
```

These two rules only illustrate thresholds and confirmation conditions. The second rule does not automatically cancel the first, because each rule has its own lifecycle. For a single alert with true hysteresis, use a stateful expression, explicitly managed stateful recording rules, or your platform's native hysteresis feature. Never assume two independent alerts automatically form a state machine.

## 5. Using `for` and `keep_firing_for` for Their Intended Roles

### `for`: Confirming a Condition Lasts Long Enough Before Firing

`for` requires the alert expression to stay true over a window before transitioning from Pending to Firing. It filters short spikes that need no action.

For example, the error ratio must exceed 5% continuously for three minutes to page. If it spikes for 30 seconds and recovers, the alert returns to inactive without emitting a firing notification.

Do not set a long `for` solely to cut notification counts. For high-impact outages, excessive delays can wake on-call after substantial error budget is already burned. Factor scrape interval, evaluation interval, range windows, and routing delay into detection time.

### `keep_firing_for`: Holding Firing State After Condition Clears

`keep_firing_for` holds an alert firing for an extra duration after the expression stops returning an alert instance. This avoids brief dips causing immediate resolution followed by re-firing when signals fluctuate.

```yaml
groups:
  - name: checkout-alerts
    rules:
      - alert: CheckoutErrorRatioHigh
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 2m
        keep_firing_for: 5m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Checkout error ratio exceeded 5%"
          description: "Verify transaction SLIs, backlog, and dependency health."
```

In this example, the condition must hold for two minutes before firing. Once cleared, the alert keeps firing for up to five minutes; if errors return within that window, it stays in the same firing cycle. Only if the condition stays normal past the hold period does the alert resolve.

`keep_firing_for` does not prove the service is still failing during the hold window. It is a state and notification stabilization policy. On-call responders must check live metrics and annotations to tell when an alert is being held post-recovery. Verify that your running Prometheus version supports this field.

### Choosing Hold Duration Based on Recovery Cadence

Hold duration should exceed common brief false recoveries while staying shorter than the point where keeping an alert firing causes confusion or delays incident closure. Use historical data and game days to determine:

- Typical duration of false recoveries.
- Time needed for backlogs, replication lag, or queued transactions to truly clear.
- Severity and desired response time.
- How on-call responders can tell the condition cleared while the alert is held.

If the service must remain continuously below a recovery threshold for a duration, measure that condition directly. Do not just hold firing long if responders need to know precisely when quality stabilized.

## 6. Keeping Alert Identity Stable

### Fingerprints Depend on Labels

Alert management systems usually identify an alert instance by its label set. When labels remain stable across evaluations, the system treats it as the same instance. If a label changes, the old alert can resolve and a new alert appear.

Example of stable labels:

```yaml
labels:
  service: checkout
  environment: production
  region: ap-southeast-1
  operation: place-order
  severity: page
```

Avoid putting values that vary per request or timestamp into labels:

- `request_id`
- `trace_id`
- timestamps or current metric values
- full URLs with changing query strings
- free-form error messages or exception text

Put those in logs, traces, or annotations where appropriate. Rapidly changing labels inflate alert instance counts, break deduplication, and mimic recurring alerts.

### Separating Identity from Descriptive Information

Labels should hold stable attributes required for routing, grouping, and correlation. Annotations should hold descriptive content that can change, such as current values, summaries, runbooks, and dashboards. If metric values are placed in labels, every value change can create a new fingerprint.

When investigating recurring alerts, compare fingerprints and label sets across firing cycles. Identical titles do not prove identical alert instances; different titles do not prove independent incidents.

## 7. Reducing Duplicate Notifications with Grouping, Deduplication, and Inhibition

### Grouping: Consolidating Related Instances

Grouping combines multiple alert instances sharing a label set into one notification. For example, checkout errors across many pods can group by `alertname`, `service`, and `severity` so on-call gets one consolidated message.

```yaml
route:
  receiver: commerce-oncall
  group_by: ["alertname", "service", "severity"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
```

Grouping cuts notification counts without reducing alert instances or changing rule state. Pick group labels so alerts in a group share one owning team and one actionable meaning. Grouping too broadly risks burying critical alerts inside messages packed with unrelated symptoms.

### Deduplication and Repeat Notifications

Alertmanager typically deduplicates notifications based on alert state and group. While the same alert keeps firing, `repeat_interval` controls reminder frequency per configuration. This is a notification repeat for an active alert, unlike an alert resolving and re-firing.

During prolonged outages, repeat notifications should remind recipients the alert remains unhandled. Add incident progress or escalation. Do not shrink `repeat_interval` too tightly "to make sure someone sees it"; that causes notification fatigue. Use your on-call platform's escalation and acknowledgment policies to guarantee responder pickup.

### Inhibition: Suppressing Secondary Alerts When a Root Alert Fires

Inhibition blocks notifications for a secondary alert when another alert is firing and label conditions match. For example, if `ServiceUnavailable` fires for checkout, latency or instance-level error alerts for the same service can be inhibited to prevent multiple notifications from one root cause.

```yaml
inhibit_rules:
  - source_matchers:
      - alertname = "CheckoutServiceUnavailable"
    target_matchers:
      - service = "checkout"
      - severity = "warning"
    equal: ["service", "environment"]
```

This is a structural example; verify matcher syntax against your Alertmanager version. Inhibition neither deletes secondary alerts nor resolves them. Once the root alert stops firing, secondary notifications will send if still active.

Do not broadly inhibit every alert for a service. Independent issues like data corruption or data-loss risk may still require paging even while a service is unavailable. Only suppress secondary alerts that genuinely add little value once the root cause is already paged.

## 8. Correlation: Determining Whether Multiple Firings Belong to One Incident

An alert recurring after a few minutes may belong to the same incident if the root cause was not fixed. However, systems should not blindly merge every recurrence within an arbitrary time window. Check:

- Do they share the same service, operation, region, and dependency?
- Do they share the same trace pattern or error code?
- Are they tied to the same rollout or configuration change?
- Did the SLI genuinely recover, or did the alerting metric just dip briefly?
- Was the incident already closed, recovery confirmed by on-call, and backlog cleared?

A correlation policy might define a short linking window—for example, an alert with the same fingerprint re-triggering within 10 minutes attaches to an open incident if cause and scope match. Beyond that window or if scope shifts substantially, a new incident can be opened. Windows and matching rules must align with your organization's incident process.

Correlation belongs in incident management or orchestration workflows. Avoid stuffing all incident logic into Prometheus labels, as extra labels alter fingerprints and spike cardinality.

## 9. Example: Checkout Recovers Briefly Then Fails Again

Suppose checkout 5xx error ratio jumps to 9%, drops to 3% for two minutes, and spikes back to 8% as the database connection pool exhausts again.

**With only a single threshold and no hold duration:**

1. Error ratio crosses 5%: Pending, then Firing after `for`.
2. Error ratio drops under 5%: alert Resolves on the next evaluation.
3. Database pool exhausts again: alert goes Pending then Firing again.
4. On-call gets two firing notifications and one resolved notification even though it is one unresolved incident.

**With appropriate `keep_firing_for`:**

1. Alert moves to Firing once violation is confirmed.
2. Error ratio dips for two minutes, shorter than the hold time; alert remains Firing.
3. Errors spike back during hold window; alert continues in the same firing cycle, avoiding resolve/fire churn.
4. Only once the signal stays stable past the hold time does the alert Resolve.

**If metrics recover while queued transactions remain unprocessed:**

- Maintain a separate SLI for transaction age or backlog.
- Close the incident only once backlogged transactions clear or have an explicit handling plan.
- Never rely on a single error-ratio alert to declare the whole service recovered.

Hold configurations must match operational goals. If the outage recurs because the database pool was not resized or a connection leak remains unfixed, on-call still has to resolve that root cause.

## 10. Workflow When an Alert Recurs

When receiving an alert that reappeared shortly after recovery, on-call responders can follow these steps:

1. Open the notification and inspect alert fingerprint, labels, and recent firing/resolved timestamps.
2. Determine whether it is a repeat notification, a re-triggered instance, or a different alert from the same cause.
3. Cross-check metrics/SLIs against user data and check for no-data, scrape failures, or stale series.
4. Check dashboards by service, region, operation, and dependency; inspect traces/logs for that timeframe.
5. Review open incidents, recent changes, rollouts, and prior mitigations.
6. If part of the same incident, update the existing incident and continue fixing the root cause; if new, open an incident per policy.
7. After recovery, confirm SLIs stabilize, backlogs drain, and the alert stays clear across the agreed observation window.
8. Record why the alert recurred and decide whether thresholds, hysteresis, `for`, `keep_firing_for`, or telemetry need tuning.

Never create long silences to handle recurring alerts before understanding the cause. Silences only block notifications for the matched duration and matchers; rules can keep firing. If using a silence during maintenance, document creator, reason, scope, and expiration.

## 11. Testing Recurring Alerts

Before shipping changes to production, simulate these cases:

| Scenario | How to Simulate | Expected Outcome |
|---|---|---|
| Short spike | Cross threshold shorter than `for` | Pending then Normal, no page |
| Sustained violation | Hold condition longer than `for` | One alert moves to Firing and routes properly |
| Brief recovery | Clear violation shorter than `keep_firing_for` | Alert stays Firing, no new resolve/fire cycle |
| Sustained recovery | Normal condition longer than hold time | Alert Resolves and notifies per policy |
| Re-violation after resolve | Error returns after alert ended | Alert fires again; correlation picks existing or new incident |
| Label change | Change region/version or dynamic label | Confirm new alert instance creation is intentional |
| Missing data | Stop exporter or remove target | Dedicated telemetry alert; no-data not treated as recovery |
| Multiple instances, one cause | Trigger errors across multiple pods/regions | Grouping builds readable notification without hiding key regions |
| Root and secondary alerts | Trigger service unavailable plus latency warning | Inhibition suppresses only scoped secondary alerts |
| Repeat notification | Hold alert firing longer than `repeat_interval` | Reminders fire on schedule without unwanted duplicate incidents |

Record state transition counts, notification counts, time from violation to firing, hold time post-recovery, and created incident counts. A good change cuts redundant notifications while still catching every actionable outage.

## 12. Anti-Flapping and Recurrence Design Checklist

- [ ] Clearly distinguished whether repeated messages are repeats, re-triggers, or multiple alert instances.
- [ ] Alert expression uses appropriate SLIs/metrics and handles missing data.
- [ ] `for` chosen based on impact speed, not just page-count reduction.
- [ ] Hysteresis or recovery band present if metrics oscillate around thresholds.
- [ ] `keep_firing_for` used only when state stabilization after brief recovery is needed.
- [ ] Labels are stable and exclude request IDs, timestamps, or dynamic metric values.
- [ ] Grouping reflects shared owning team and shared action.
- [ ] Inhibition uses specific matchers and does not mask critical independent alerts.
- [ ] Repeat notifications are distinguished from re-triggered alerts.
- [ ] Incident correlation has clear criteria and linking windows.
- [ ] Tested spikes, brief recoveries, re-violations, no-data, and the notification pipeline.
- [ ] Runbook requires verifying SLIs, backlogs, and user outcomes before closing incidents.

## 13. Hands-On Exercise

Pick an alert that has fired multiple times within a short window. If real data is unavailable, use the checkout >5% error ratio example.

1. Sketch a timeline with at least three Pending, Firing, or Resolved events and note metric values at each point.
2. Determine whether each notification was a repeat of the same alert or a resolve-then-re-fire cycle.
3. Inspect fingerprints and labels; find which changing label caused a new alert instance.
4. Propose `for`, hysteresis, or `keep_firing_for`; justify durations based on false-recovery length and user impact.
5. Design grouping/inhibition to consolidate same-cause alerts while preserving critical independent alerts.
6. Write correlation rules deciding when to reuse an open incident versus open a new one.
7. Build a test matrix covering short spikes, brief recoveries, sustained recoveries, re-violations, and missing telemetry.

Ask a teammate to read the timeline and configuration. Can they tell which alert needs action, which is just a reminder notification, and which condition confirms genuine recovery? If not, add state, fingerprint, SLI, and action details to your dashboard or runbook.

## Reference Recurring-Alert Handling Policy Template

The YAML below is a reference template for teams to align on handling rules. It is not a mandatory configuration schema for any specific product.

```yaml
alert_policy:
  name: checkout-error-ratio
  service: checkout
  owner_team: commerce-oncall

  trigger:
    condition: error_ratio > 0.05
    for: 2m

  recovery:
    condition: error_ratio < 0.03
    stable_for: 5m
    keep_firing_for: 5m

  identity:
    labels:
      - service
      - environment
      - region
      - operation
      - severity
    exclude_dynamic_labels:
      - request_id
      - trace_id
      - timestamp

  notification:
    group_by:
      - alertname
      - service
      - severity
    repeat_interval: 4h

  recurrence:
    correlate_with_open_incident: true
    correlation_window: 10m
    require_matching:
      - service
      - environment
      - operation
    create_new_incident_if_scope_changes: true

  validation:
    scenarios:
      - short_spike
      - brief_recovery
      - sustained_recovery
      - retrigger_after_resolved
      - missing_telemetry
```

In this example, `recovery.condition` and `stable_for` describe the desired recovery policy; they must be implemented using expressions or state management appropriate for your actual tooling. Prometheus `keep_firing_for` does not automatically create a lower recovery threshold. Check the semantics of every field before translating this template into configuration.

When alerts recur after brief recoveries, the goal is to preserve signal continuity for an ongoing outage while giving on-call clear state and actions. Tuning confirmation timers, recovery criteria, identity, and grouping with real evidence cuts noise without losing meaningful alerts.
