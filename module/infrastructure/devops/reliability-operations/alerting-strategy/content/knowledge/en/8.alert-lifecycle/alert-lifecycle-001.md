# Normal, Pending, Firing, and Resolved States

An alert does not have just two states, "error" and "no error." Throughout its lifecycle, a condition may not be violated yet, may have just been violated and need confirmation, may have met the criteria to alert, or may have recovered. After that, the notification system may still be waiting to group, have already sent, be silenced, or be re-sending periodically. Without distinguishing these steps, operations teams easily mistake a `pending` alert for a notified incident, or mistake a `resolved` state for confirmation that the user-facing incident has been completely handled.

In `DEVOPS_ALERTING_STRATEGY`, understanding the alert lifecycle properly helps set reasonable wait times, reduce flapping notifications, route to the right on-call team, and test the entire delivery pipeline. This lesson focuses on the four states operators commonly encounter: **normal**, **pending**, **firing**, and **resolved**; and explains the relationship between rule state, alert instance state, and notification state.

## Learning Outcomes

After this lesson, you can:

- Describe the meaning of and transition conditions between Normal/Inactive, Pending, Firing, and Resolved.
- Distinguish rule evaluation state from whether Alertmanager or the notification system has sent a notification.
- Explain the effects of `for`, `keep_firing_for`, evaluation interval, and notification grouping intervals.
- Identify flapping alerts, stale data, no-data, label changes, and multiple alert instances.
- Design alert content and routing so on-call responders understand what state an alert is in and what action is needed.
- Test state transitions, firing/resolved notifications, and recovery scenarios.

## 1. The Lifecycle of an Alert

### Four Core States

In a common rule model like Prometheus, an alert instance is evaluated through the following states:

| State | Meaning | Typical Condition |
|---|---|---|
| Normal (Normal/Inactive) | The alert expression currently does not return the corresponding alert instance | The violation condition is not true yet or is no longer true |
| Pending | The condition has become true but has not lasted for the required duration | The expression returns a result and the `for` timer has not completed |
| Firing | The condition has been confirmed and the alert needs to be handled per policy | The condition remains true after the wait duration; or is already firing and within the hold duration if configured |
| Resolved | The alert instance has stopped firing because the condition is no longer true or the hold duration has expired | The system evaluates the recovery state and sends a resolved event if the notification integration supports it |

State names may differ across platforms. Prometheus represents alert rule state as `inactive`, `pending`, or `firing`; `resolved` is usually the end state of an alert sent to Alertmanager or a notification system. Other platforms may display Normal, OK, Closed, or Completed. Check how the tool you are using defines each state.

### State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Pending: Alert condition becomes true
    Pending --> Normal: Condition becomes false before `for` duration
    Pending --> Firing: Condition stays continuously true for `for` duration
    Firing --> Resolved: Condition recovers and hold duration expires
    Resolved --> Normal: Next evaluation cycle has no violation
    Resolved --> Pending: Condition violates again
```

The diagram shows a high-level view. In Prometheus, when the expression no longer returns an alert instance, that instance is considered inactive; Alertmanager can receive a resolved update if it previously received firing and sending resolved notifications is enabled. Not every tool keeps `Resolved` as a persistent state in the UI.

## 2. Normal: The Condition Is Being Met

### Meaning

The Normal or Inactive state indicates that the rule did not detect a violation condition at the current evaluation. For example, the checkout error ratio is below the threshold, latency remains within the SLO, or the queue has not exceeded its limit.

Normal is not absolute proof that the service is healthy. It only means the rule did not return an alert instance. The result can be misleading if:

- The metric is not being collected or the target has disappeared.
- The expression has a zero denominator or has no data.
- The metric does not represent the user journey that needs protection.
- Labels or filters accidentally exclude a group of requests.
- The rule has not been deployed or is not being evaluated.

Therefore, you need signals monitoring the observability system itself, such as scrape failures, missing series, evaluation errors, and ingest delay. Do not treat "no alerts" as "no incident" without verifying that data is still being collected and rules are still running.

### When Does an Alert Return to Normal?

When the expression no longer satisfies the condition, an alert that has never fired can return to inactive. An alert that has fired can transition to resolved after the condition recovers and any state-hold interval has ended. If the tool supports `keep_firing_for`, the alert can remain firing for a period after the expression becomes false to avoid premature recovery from a single good sample.

When viewing dashboards, distinguish the time the condition recovers from the time the alert state actually ends. These two timestamps can differ due to evaluation interval, `keep_firing_for`, data latency, or notification processing.

## 3. Pending: The Condition Just Violated

### Why Is Pending Needed?

A metric can exceed a threshold briefly due to a traffic burst, a retry, a corrupted sample, or normal fluctuation. If a page is sent on the very first occurrence, on-call responders may receive many transient alerts. Pending allows the system to wait and see whether the condition persists.

For example, a rule alerts when the 5xx error ratio exceeds 5% and has `for: 3m`. When the expression begins returning an alert instance, the state transitions from inactive to pending. If the condition becomes false before three minutes elapse, the alert returns to inactive without sending a firing notification. If the condition stays true for the full duration, the alert transitions to firing.

### The `for` Duration and Evaluation Cadence

In Prometheus, `for` is the duration the expression must continuously return an alert instance before the state transitions from pending to firing. Checks only happen at evaluation runs, so the actual transition time may be slightly later than the exact `for` duration.

Example:

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 3m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Checkout error ratio exceeded 5%"
          description: "Check error ratio by operation and traces of dependencies."
```

With an evaluation interval of 30 seconds and `for: 3m`, the rule must observe the condition true across evaluations for about three minutes. The firing time can be delayed by nearly one additional evaluation interval depending on when the condition started relative to the evaluation schedule. The range window `[5m]` in the expression is the data window for calculating the rate; it is not the Pending duration. `for` and the range window solve two different problems.

### Choosing `for` Based on Impact

There is no single `for` value suitable for every rule. Consider:

- How soon can the incident cause significant consequences?
- Is a short spike something that needs action?
- Does the SLI have enough samples and stability?
- What are the evaluation interval and ingest delay?
- How much error budget can be consumed before on-call needs to be notified?

For widespread login failures, the wait time can be short. For slowly growing disk usage or batch latency, a longer confirmation duration can be used. If a single event has severe consequences, such as confirmed data loss detection, do not add a long `for` just to reduce noise.

## 4. Firing: Needs Handling Per Policy

### Meaning

Firing means the alert condition has been confirmed according to the rule. This is when the alert needs to be routed to the responsible party based on severity and routing policy. Firing does not necessarily mean an on-call responder has received or read the notification. The alert might be waiting for Alertmanager grouping, silenced, inhibited, or hitting a delivery channel failure.

Therefore, separate two questions:

1. **Rule state:** is the condition currently firing?
2. **Notification state:** has the notification been sent, delayed, silenced, inhibited, or failed?

Rule dashboards and notification history need to be cross-checked when investigating an "alert fired but nobody received it" incident.

### Alert Content Must Have Enough Context

A firing alert should provide:

- The affected service name and user journey.
- The violated symptom or SLI, current value, and threshold/target.
- Impact level, region, operation, or user cohort if data is available.
- Severity and owning team.
- Links to dashboards, logs, traces, and runbooks.
- The first action the on-call responder should take.

Avoid generic annotations like "CPU high" or "service down" if there is no information to determine impact and investigation steps. If the alert is only an early internal warning, state clearly whether it is a risk to monitor or requires immediate intervention.

### Alert Instance Identity and Labels

An alert instance is usually identified by its label set. Labels such as `service`, `environment`, `region`, `operation`, and `severity` help distinguish instances that need separate routing. If a label changes over time or has overly granular values, the system may treat it as a new alert instance.

For example, putting `request_id` or a timestamp into a label means each request can create a different alert instance, increasing alert volume and making grouping difficult. Request identifiers belong in logs or traces. Keep alert labels stable, operationally meaningful, and bounded in cardinality.

## 5. Resolved: The Condition Has Recovered

### What Does Resolved Mean?

Resolved indicates that the alert instance has stopped meeting the firing condition according to the system's logic and hold duration. For example, the checkout error ratio has dropped below the threshold, the queue has returned within limits, or probes confirm the endpoint is working again.

Resolved does not necessarily prove that all business impact has been remediated. The endpoint may be responding again while backlogged transactions remain unprocessed, data has not been reconciled, or users still need support. Distinguish signal recovery from completing incident remediation.

### Resolved Notifications

A resolved notification lets recipients know the alert has recovered and no longer requires ongoing action for that condition. A useful resolved notification should include:

- The alert name and identifying labels matching the firing notification.
- The start time and recovery time.
- The duration the alert spent in the firing state.
- The value or condition showing the signal has returned to normal.
- Notes if post-recovery checks, backlog clearing, or business verification remain.

Some systems may be configured not to send resolved notifications for certain routes. If this notification is disabled, there must be another way for on-call responders to know the alert has ended, such as a dashboard, incident timeline, or ticket update. Do not leave recipients thinking an alert is still active when the system has already resolved it.

### `keep_firing_for` and Stable Recovery

In Prometheus, `keep_firing_for` can keep an alert in the firing state for an additional period after the expression no longer returns an alert instance. This mechanism reduces resolved-then-refiring loops when a signal oscillates around a threshold.

Example:

```yaml
groups:
  - name: api-alerts
    rules:
      - alert: ApiLatencyHigh
        expr: histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{service="catalog"}[5m]))) > 0.8
        for: 2m
        keep_firing_for: 5m
        labels:
          severity: ticket
          service: catalog
        annotations:
          summary: "Catalog p95 latency exceeded 800 ms"
          description: "Inspect traces and dependency latency."
```

In this example, the condition must be true for two minutes before firing. Once the expression becomes false, the alert keeps firing for up to five minutes before resolving, provided the condition does not reappear. `keep_firing_for` is not a wait time before firing; it is a state-hold interval after the condition has become false. Check whether your running Prometheus version supports this field.

Do not use an excessively long hold time to mask an unstable rule. If the signal keeps oscillating, review the SLI, query window, threshold, missing data, and telemetry quality.

## 6. Distinguishing Alert Lifecycle from Notification Lifecycle

### Alertmanager Has Its Own Timers

After a rule fires, the alert may be sent to Alertmanager or another alert management system. In Alertmanager, common timers include:

| Parameter | Role | Impact |
|---|---|---|
| `group_wait` | Wait before sending the first notification for a new group | Allows other related alerts to arrive and be grouped together; can delay the first notification |
| `group_interval` | Wait duration before sending an update for an already-notified group | Batches new changes into the next notification |
| `repeat_interval` | Interval before re-notifying for a group that is still firing | Reminds recipients about an ongoing incident |

These timers do not replace `for`. `for` belongs to rule evaluation; Alertmanager timers control when notifications are sent after the alert has already been sent to Alertmanager.

Illustrative configuration example:

```yaml
route:
  receiver: default-team
  group_by: ["alertname", "service", "severity"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
  - name: default-team
    # Declare the actual integration here.
```

This is a simplified structure to explain timers; the receiver must be configured with a real integration. Actual delivery timing may also be affected by network latency, retries, and rate limits of the receiving notification system.

### Grouping, Inhibition, and Silencing Affect Notifications

- **Grouping:** combines related alert instances into a single notification to reduce duplicate messages.
- **Inhibition:** suppresses notifications for a secondary alert when a higher-level alert is firing and label conditions match.
- **Silence:** temporarily blocks notifications matching label filters for a specified time range.
- **Deduplication:** avoids re-sending the same notification when the alert group's state has not changed in a way that warrants notifying.

These mechanisms generally affect notification delivery; they do not make the underlying rule condition disappear. An alert can still be firing while its notifications are silenced or inhibited. Operators need to check state history and suppression status before concluding an alert has resolved.

## 7. State Transition Scenarios to Understand

| Scenario | Observable Progression | How to Handle |
|---|---|---|
| Short spike | Normal → Pending → Normal | Do not page if wait duration is properly designed; verify the spike is truly harmless |
| Sustained incident | Normal → Pending → Firing | Receive notification, confirm impact, and follow the runbook |
| Stable recovery | Firing → Resolved → Normal/Inactive | Verify both the signal and business outcome have recovered |
| Oscillating around threshold | Firing ↔ Resolved or repeated Pending/Firing | Review window, hysteresis, `for`, and `keep_firing_for` |
| Missing metrics | Alert may disappear or expression returns no-data | Create separate alerts for scrape failures, missing series, and telemetry pipeline |
| Label change | Old alert ends, new alert instance appears | Standardize stable labels and avoid high-cardinality labels |
| Silenced | Rule still firing but notifications are suppressed by silence | Check creator, matchers, reason, and silence expiration |
| Inhibited | Secondary alert firing but notification blocked by primary alert | Inspect the primary alert and ensure inhibition does not hide an independent incident |
| Notification delivery failure | Rule firing but receiver did not receive it | Check Alertmanager, integration, retries, and delivery status |

An alert state may not appear in dashboards if the series becomes stale or the rule has no data. Never treat an alert disappearing as proof of recovery without checking why the series disappeared.

## 8. Lifecycle Example for the Checkout Service

Suppose a rule monitors the checkout 5xx error ratio over a five-minute window, with a 5% threshold and `for: 3m`.

1. **Normal:** the error ratio is 0.5%; there is no alert instance.
2. **Pending:** the error ratio rises to 8%; the expression is true but has not lasted three minutes.
3. **Return to Normal:** after one minute, the error ratio drops to 2%; the condition becomes false before firing. No page is sent.
4. **Pending again:** a new wave of errors pushes the ratio to 12%; the `for` timer starts for the current alert instance.
5. **Firing:** the condition holds for three minutes; the alert is sent to Alertmanager and routed to Commerce On-call.
6. **Notification:** Alertmanager may wait `group_wait`, group related alerts, and send one notification. If a matching silence is active, the notification may be blocked for the duration of the silence.
7. **Signal recovery:** the error ratio drops below the threshold. Without `keep_firing_for`, the rule may stop firing at the next evaluation; if a hold duration is configured, the alert stays firing during that window.
8. **Resolved:** the alert is marked ended and the system may send a resolved notification. The on-call team still needs to verify that transaction backlogs, order states, and payment reconciliation are stable.

This example shows that when a rule transitions to firing, when a notification is sent, and when an incident is confirmed resolved are three distinct milestones.

## 9. Designing Content and Handling Procedures by State

An alert should help recipients understand the current state and the next step. A content template can be used:

| State | Information That Should Be Displayed |
|---|---|
| Normal | The signal is currently within bounds; when the data was last updated |
| Pending | Violated condition, elapsed wait time, remaining `for` duration, or expected evaluation time |
| Firing | Symptom, impact, severity, owner, dashboard, runbook, and first action |
| Resolved | Recovery timestamp, firing duration, recovery condition, and remaining post-recovery checks |

Not every platform sends notifications when transitioning to Pending or Normal. Typically only Firing and Resolved are sent to on-call teams to avoid notification overload. However, Pending and Normal states should still be visible on dashboards or rule evaluation pages to support investigation.

The runbook should include dedicated steps for:

- Verifying whether the alert reflects real user impact or just a telemetry issue.
- Scoping impact by region, operation, version, and dependency.
- Executing safe mitigation actions.
- Monitoring the SLI until recovery is stable.
- Confirming that queued work or data needing reconciliation has completed.
- Recording firing, resolved, and incident closure timestamps.

## 10. Testing the Alert Lifecycle

Before promoting a rule to production, test both state transitions and the notification path:

1. **Normal condition:** confirm the rule is inactive when data is within bounds.
2. **Brief violation:** create a spike shorter than `for`; confirm the alert goes pending and returns to inactive without paging.
3. **Sustained violation:** hold the condition longer than `for`; confirm the alert transitions to firing at the expected time.
4. **Recovery:** bring the metric back to normal; confirm the alert resolves per configured logic.
5. **State hold:** if `keep_firing_for` is used, confirm the alert does not resolve before the hold duration expires.
6. **Notification:** confirm routing, grouping, `group_wait`, `group_interval`, and repeat behavior work as expected.
7. **Resolved notification:** confirm recipients know the alert ended or have an alternate channel to view status.
8. **Silence and inhibition:** create controlled test cases; confirm suppression has the right scope and expires on time.
9. **Missing data:** stop an exporter or remove a target from service discovery; confirm the system fires a separate telemetry alert.
10. **Flapping:** oscillate around the threshold; measure firing/resolved counts and adjust windows or hysteresis.
11. **Receiver failure:** simulate an unavailable delivery channel; confirm retries, error logs, and alerts for the notification pipeline.

Record at least: when the condition started, when it went pending, firing, when the notification was delivered successfully, when the condition recovered, and when it resolved. Compare actual timings against agreed detection and response targets.

## 11. Rule Review Checklist

- [ ] The expression reflects an operationally meaningful symptom or risk.
- [ ] Normal state cannot be confused with no-data or scrape failure.
- [ ] `for` is chosen based on impact speed and evaluation interval.
- [ ] The range window is clearly distinguished from the Pending duration.
- [ ] A stable recovery policy is in place; `keep_firing_for` is only used when justified.
- [ ] Labels are stable and do not contain high-cardinality IDs.
- [ ] Firing alerts are routed to the right team with dashboards/runbooks.
- [ ] Grouping, inhibition, and silences do not hide independent alerts.
- [ ] Resolved notifications are sent or there is an alternate way for on-call to know the state ended.
- [ ] Missing data, flapping, receiver failures, and the full lifecycle have been tested.

## 12. Hands-On Exercise

Choose an alert rule for an API, queue, or user journey. Complete these steps:

1. Describe the condition that moves the rule from Normal to Pending.
2. Choose `for` and explain why that duration fits the impact level.
3. State the condition for transitioning to Firing and the team receiving the notification.
4. Describe the recovery condition, whether `keep_firing_for` is needed, and why.
5. Identify the information required in firing and resolved notifications.
6. Simulate a short spike, a sustained incident, a telemetry outage, and a receiver delivery failure.
7. Record the actual timeline of states and compare it against detection targets.

Self-assess with these questions: can on-call responders tell whether an alert is pending or firing? Can they distinguish a resolved rule from a delivered notification? Do they know when data is insufficient to draw a conclusion? Can they verify the service has recovered rather than merely seeing a metric dip temporarily?

## Reference Rule and Lifecycle Example

The YAML snippet below illustrates an alert rule and how to provide context for on-call responders. This is a reference example, not a complete configuration for every version or platform.

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: |
          sum(rate(http_requests_total{service="checkout", code=~"5.."}[5m]))
          /
          sum(rate(http_requests_total{service="checkout"}[5m])) > 0.05
        for: 3m
        keep_firing_for: 2m
        labels:
          severity: page
          service: checkout
          team: commerce
        annotations:
          summary: "Checkout error ratio exceeded 5%"
          description: "Verify transaction impact, payment status, and backlog."
          dashboard: "dashboard-checkout-slo"
          runbook: "runbook-checkout"
```

With this rule, the condition must stay true continuously for `for` before firing. Once the expression stops evaluating true, the alert stays firing for `keep_firing_for` if it does not re-violate, and only then resolves. The notification system can send firing/resolved notifications according to its own configuration. In production, handle zero denominators, missing metrics, disappeared targets, and verify that your Prometheus version supports `keep_firing_for`.

An alert lifecycle is well designed when states accurately reflect conditions, notifications reach the right people at the right time, and resolved states are treated only as recovery signals that still require verification. When on-call responders clearly understand Normal, Pending, Firing, and Resolved, they can tell apart transient warnings, active incidents, observability system failures, and genuine recovery.
