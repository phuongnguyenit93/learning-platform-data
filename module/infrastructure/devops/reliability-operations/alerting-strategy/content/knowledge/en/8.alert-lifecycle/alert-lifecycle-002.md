# Distinguishing Condition State from Notification Delivery State

An alert's trigger condition may have already cleared while its notification is still open in the on-call system; conversely, the condition may be firing while the on-call responder has not received any notification yet. These two belong to different lifecycles. Condition state tells you what state the service's measurement is in. Notification delivery state tells you how the alerting system has processed, routed, and delivered that information to the receiver. Merging them into a single state makes it hard for operations teams to tell whether an incident is over, a notification was delayed, a delivery channel failed, or an on-call responder has not acknowledged yet.

In DEVOPS_ALERTING_STRATEGY, alerts must be actionable based on service health, SLOs, and user impact. Therefore, you should design separately for the alert rule state, the notification processing state in Alertmanager or an equivalent system, and the incident intake/handling state in the on-call platform. Each layer has its own responsibilities and transition conditions.

## 1. Three Lifecycles to Distinguish

An alerting flow typically has three layers:

| Layer | Question Answered | Example States or Events |
|---|---|---|
| Alert condition (alert rule) | Is the measured condition currently true? | Inactive, Pending, Firing; then back to inactive/resolved |
| Notification processing (notification pipeline) | Is the alert eligible to send, grouped, and delivered to the receiver? | Received, grouped, silenced/inhibited, delivery attempted, delivered, or delivery failed |
| Incident/on-call | Has someone taken ownership and started handling it? | Created, assigned, acknowledged, escalated, resolved/closed |

State names in the second and third layers depend on the integrated products. There is no universal state set that applies to every platform. What matters is a clear contract between layers: which layer emits events, which layer holds state, who confirms ownership, and what conditions close an incident.

```mermaid
flowchart TD
    A[Metrics and alert rule condition] --> B{Is expression true?}
    B -- No --> C[Inactive]
    B -- Yes --> D[Pending if `for` duration remains]
    D -->|Duration elapsed| E[Firing]
    C -->|Condition becomes true again| D
    E --> F[Alertmanager receives firing alert]
    F --> G{Silenced or inhibited?}
    G -- Yes --> H[Do not send notification now]
    G -- No --> I[Grouping and routing]
    I --> J[Notification attempt]
    J --> K{Receiver accepted?}
    K -- Yes --> L[Provider/on-call ingests]
    K -- No --> M[Delivery error, retry, or handle per integration]
    L --> N[On-call responder acknowledges and handles]
    E -->|Expression becomes false| O[Resolved alert]
    O --> P[Alertmanager processes update/resolved notification]
    P --> Q[Incident/provider updates per integration]
```

The diagram shows the general steps. Some systems send through multiple intermediate layers or lack granular delivery states. Silencing/inhibition suppresses notifications within rule scope; it does not make the measured condition normal.

## 2. Alert Rule State

In Prometheus, an alert rule typically has three main states:

- **Inactive:** the expression does not return any time series meeting the alert condition. No alert instance is active.
- **Pending:** the expression is true, but the duration specified in `for` has not elapsed yet. The system is waiting to confirm a sustained condition.
- **Firing:** the expression remains true and has satisfied the `for` duration; the alert is sent to Alertmanager or configured outputs.

If `for` is omitted, an alert can transition from inactive to firing as soon as the expression evaluates true. `for` is not a notification delivery delay; it is the requirement that the expression stay true before the alert transitions to firing.

Example rule:

```yaml
groups:
  - name: checkout-alerts
    interval: 30s
    rules:
      - alert: CheckoutHighErrorRatio
        expr: checkout:error_ratio:rate5m > 0.05
        for: 2m
        keep_firing_for: 1m
        labels:
          severity: page
          service: checkout
        annotations:
          summary: "Checkout error ratio exceeded threshold"
```

In this example, the rule is evaluated every 30 seconds. When the error ratio exceeds 5%, the alert moves to pending. If the condition remains true for 2 minutes, the alert moves to firing. `keep_firing_for: 1m` keeps the alert firing for up to one minute after the expression becomes false, helping prevent brief oscillations from repeatedly closing and reopening the alert. This feature should be verified against your actual Prometheus version and configuration.

### State Transitions and Start Time

The time an alert starts firing is not necessarily the time users first began experiencing impact. If an expression uses a 5-minute window, scrapes every 30 seconds, and has `for: 2m`, detection can lag behind the first error. Sending through Alertmanager and the on-call provider adds further latency.

When the condition returns to normal, Prometheus can transition the alert back to inactive after evaluating `keep_firing_for` if configured. Some rules may lose data or have no time series; this must be distinguished from a measured value of 0. Never assume "no alert instance" means the service is healthy if the telemetry pipeline could be dropping data.

## 3. Notification State Is Not Condition State

When a firing alert is sent to Alertmanager, Alertmanager processes it according to policies such as grouping, routing, silencing, and inhibition. It decides which notifications to send to which receivers and when. This can delay or suppress a notification without changing the firing state of the alert rule.

Examples:

- An alert rule is firing but is silenced during a maintenance window. The condition is still true; notifications are blocked by the silence.
- A child alert is inhibited because a higher-level alert is active. The child alert can still be firing; its notification is suppressed within the inhibition scope.
- Multiple firing alerts are grouped into a single notification. The number of active alert instances can be greater than the number of notifications sent.
- Alertmanager sends a notification to a webhook and receives an HTTP success response. That proves the receiver accepted the request, not that the on-call responder has read or acknowledged the incident.
- The receiver fails or times out. The alert rule remains firing even though the notification was not delivered successfully.

Therefore, operations dashboards should display firing alert counts, succeeded/failed notification counts, silenced/inhibited alert counts, and unacknowledged incident counts separately. A single "active alerts" number is insufficient to determine end-to-end status.

## 4. Grouping, Deduplication, and Delivery Timing

Alertmanager typically combines alerts sharing a label set into a notification group. The `group_by` configuration determines which labels are used for grouping. Grouping allows multiple alerts from the same incident to be presented in one notification instead of sending one message per instance.

Important timing settings:

| Configuration | Role | Impact on Notification Lifecycle |
|---|---|---|
| `group_wait` | Wait for a duration after a new group appears before sending the first notification | Gives related alerts from the same incident time to join the group |
| `group_interval` | Wait duration before sending the next update for an already-notified group | Limits the frequency of sending new changes to the group |
| `repeat_interval` | Duration before repeating a notification if the group is still firing | Periodically reminds responders of an unresolved alert |

Configuration example:

```yaml
route:
  receiver: default
  group_by: [alertname, service, environment]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - severity="page"
      receiver: oncall-pager
    - matchers:
        - severity="ticket"
      receiver: operations-ticket
```

These values are illustrative. `group_wait` can delay the first page; choose it short enough not to slow response to severe incidents. `group_interval` and `repeat_interval` should match how the provider handles updates and repeats. `repeat_interval` should be configured as a reasonable multiple of `group_interval`; Alertmanager may align repeat timing to group cycles.

Deduplication prevents re-sending the same notification when the group state has not changed. It relies on fingerprints and the group's sent state, so changing an alert's identifying labels can generate a new fingerprint and trigger another notification. Avoid putting volatile labels like request ID or pod UID into alert identity unless genuinely needed.

Grouping and deduplication only control notifications. They do not merge alert rules into a single measurement condition and do not reduce the actual number of errors.

## 5. Where Do Silencing and Inhibition Take Effect?

A **silence** is a rule that temporarily blocks notifications based on label matchers, usually with a start time, end time, and creator. Silences are useful during scheduled maintenance or when the on-call team already has a plan for a known situation. They do not change the alert rule expression and do not confirm the incident has recovered.

**Inhibition** is a rule that blocks notifications for a target alert when a source alert satisfies its condition and `equal` labels match. For example, per-instance disconnect alerts can be inhibited when a region-wide disconnect alert is firing. The target alert still exists; only its notification is suppressed within the rule's scope.

| Scenario | Alert Rule State | Notification State |
|---|---|---|
| Normal firing alert | Firing | Grouped and sent per route |
| Firing alert under silence | Firing | Silenced, not sent while matching |
| Child alert firing when source inhibits | Firing | Inhibited within matching label scope |
| Firing alert with webhook error | Firing | Notification attempt failed; retried per integration |
| Resolved alert | No longer firing | Alertmanager processes update/resolved notification per receiver config |

Silences should have a reason, owner, expiration time, and narrow scope. Do not use long-lived silences to hide a chronically noisy alert; fix the threshold or alert logic instead. Inhibition needs testing so it does not suppress an independent incident just because it shares a few common labels.

## 6. Successful Delivery Does Not Mean On-Call Acknowledged

When Alertmanager calls a webhook, email, chat, or on-call integration, a success response usually only indicates that the endpoint received the request. It does not prove the notification reached a device, was displayed, was read, or that someone took ownership.

Distinguish the following milestones:

1. **Notification created:** the system decides a notification needs to be sent for the group.
2. **Delivery attempt:** the system calls the receiver or provider.
3. **Receiver accepted:** the endpoint returns a response indicating it accepted the request under the integration protocol.
4. **Provider delivered:** the provider confirms the notification reached its destination according to their observability capabilities, if supported.
5. **Acknowledged:** an on-call responder confirms they have taken responsibility for handling the incident.
6. **Resolved/closed:** the incident condition has recovered and the incident is closed per process.

Not every channel provides all six milestones. A custom webhook might only record HTTP 2xx; email typically provides no proof the recipient read it; an on-call platform may have separate delivered, acknowledged, and escalated states. Document the level of proof each integration provides.

### Acknowledgment Does Not Make the Alert Go Away

When an on-call responder clicks acknowledge, they confirm they have taken ownership or are actively working on it. This action usually stops or alters reminder escalations per on-call policy, but it does not change metrics and does not cause Prometheus to mark the alert inactive. If the condition remains true, the alert stays firing and may continue re-notifying per configuration.

Conversely, an alert rule transitioning to resolved does not guarantee the incident was acknowledged by on-call or that post-incident verification is complete. One integration might auto-close an incident upon receiving a resolved event; another keeps the incident open until a handler manually closes it. Configure and test this behavior rather than assuming all systems synchronize identically.

## 7. Resolved Notifications and Closing Incidents

When the expression stops being true, Prometheus sends a resolved alert update on its alert send cycle. Alertmanager receives this update and processes the notification group. A receiver can be configured to send resolved notifications—for example, in webhook or integration configs that have a `send_resolved` option.

If resolved notifications are disabled, recipients may only see the initial firing notification without receiving notice that the condition recovered. In that case, dashboards or the on-call system still need a data source to determine the alert has ended. If resolved notifications are enabled, verify that the provider updates the existing incident rather than creating a new one.

Closing an incident should consider multiple conditions:

- The SLI/SLO condition has returned to acceptable levels for the defined recovery window.
- Telemetry data continues to be collected; missing data is not mistaken for healthy.
- Mitigation actions are complete and remaining impact has been checked.
- Affected transactions, queues, or data have been processed if needed.
- The owner confirms the incident can be closed according to organizational process.

A resolved alert only confirms the rule's condition has cleared under its current logic. It does not by itself prove the root cause was eliminated, data was repaired, or all users have recovered.

## 8. Tracking and Diagnosing Issues in the Notification Pipeline

To pinpoint bottlenecks, record timestamps and identifiers end-to-end:

| Milestone | Data to Record |
|---|---|
| Condition first becomes true | Start time, rule, labels, SLI value, and evaluation window |
| Alert transitions to firing | Firing time, `for` duration, fingerprint, and rule state |
| Alertmanager receives alert | Receipt time, receiver/route, group key, and firing/resolved status |
| Notification scheduled | Group, reason for `group_wait` or `group_interval` delay, silence/inhibition if any |
| Delivery attempt | Attempt time, receiver, HTTP status, or integration error |
| Provider accepted | Incident ID or message ID if returned |
| Acknowledgment | Responder, timestamp, escalation state |
| Resolved/closed | Condition end time, resolved notification, and incident closure time |

Useful operational metrics include firing alerts by service/severity, notification attempts, delivery failures, latency from firing to attempt, latency to receiver, unacknowledged incidents, and escalation counts. Metric names depend on the product; avoid turning fingerprints or personal identifiers with high cardinality into unbounded labels.

Troubleshooting approaches:

- **Alert firing but no notification:** inspect routes, matchers, group wait, silences, inhibition, and Alertmanager status.
- **Notification attempts failing:** inspect DNS, TLS, authentication, rate limits, timeouts, and receiver responses.
- **Receiver returns success but no incident:** inspect payload mapping, integration permissions, incident creation rules, and provider logs.
- **Incident created but unacknowledged:** inspect on-call schedules, assignments, push channels, escalation policies, and backup responders.
- **Alert resolved but incident still open:** inspect `send_resolved`, update webhooks, fingerprint/incident ID mapping, and incident closure policies.
- **Incident closed while alert still firing:** check whether someone closed it manually before the condition cleared, or if the provider closes incidents without feeding back to the alerting system.

## 9. End-to-End Example: Checkout Error Ratio Alert

Suppose Prometheus monitors the checkout error ratio over a 5-minute window. The rule requires the error ratio to stay above 5% continuously for 2 minutes before firing.

**Step 1 — Condition moves to pending.** At 10:00, the error ratio exceeds 5%. The alert rule transitions from inactive to pending. No firing alert is sent to Alertmanager yet.

**Step 2 — Condition moves to firing.** By 10:02, the expression has remained above threshold for the full `for` duration. The alert transitions to firing and is sent to Alertmanager.

**Step 3 — Notification processing.** Alertmanager receives the alert, routes it by `severity=page`, groups by `service` and `environment`, and waits for the 30-second `group_wait`. If not silenced or inhibited, the notification is sent to the on-call receiver.

**Step 4 — Provider and on-call responder.** The webhook returns HTTP 2xx at 10:02:35, indicating the endpoint received the request. The on-call platform creates an incident and pages the on-call responder. The responder acknowledges at 10:03. The alert rule remains firing because the error ratio has not recovered.

**Step 5 — Mitigation and resolved.** The on-call team rolls back the faulty release. By 10:08, the expression is no longer true; after accounting for `keep_firing_for` if configured, the alert becomes resolved. Alertmanager receives the update and sends a resolved notification if the receiver enables `send_resolved`.

**Step 6 — Closing the incident.** The provider updates the incident per integration rules. The responder verifies the SLI has recovered, confirms no transactions remain backlogged, and closes the incident at 10:10. The alert resolved time and incident closed time are stored separately to calculate recovery times accurately.

If the webhook fails at step 4, the alert rule remains firing. The notification pipeline needs retries, delivery error metrics, and fallback channels per policy. If the responder acknowledges while the error ratio is still high, the system must not automatically treat the alert as resolved.

## 10. Designing Notification Content for Each State

A firing notification needs to provide information to begin action:

- Alert name, service, environment, severity, and affected scope.
- Current SLI value, threshold, window, and start time.
- Burn rate or error budget consumed if alerting on SLOs.
- Dashboards, logs/traces queries, and runbook links.
- Owning team and first action.

Update notifications should state what changed, such as additional affected instances or regions. Resolved notifications need to include when the condition cleared, the latest SLI value, and data health status. Do not send a resolved message if the condition cleared solely because telemetry went missing without verifying service health.

Acknowledgment details belong in the on-call system: you need to know who took ownership, when they accepted, and whether escalation has stopped. Incident closure records should store the confirmer, timestamp, root cause, and remediation actions for postmortem review.

## 11. Testing Each Lifecycle Independently

Do not test only the PromQL expression. Test from the moment the condition becomes true through incident handling:

1. **Inactive → Pending:** generate data just above the threshold; verify the alert does not fire before `for` elapses.
2. **Pending → Inactive:** clear the condition before `for` completes; verify the alert emits no firing notification.
3. **Pending → Firing:** hold the condition true for the full duration; verify the alert is sent to Alertmanager.
4. **Firing and grouping:** trigger multiple alerts for the same service; verify grouping, `group_wait`, and `group_interval` match configuration.
5. **Silence:** create a silence with matchers and duration; verify the alert keeps firing while matching notifications are blocked.
6. **Inhibition:** trigger source and target alerts; verify the target alert still exists while its notification is inhibited for matching labels.
7. **Delivery failure:** make the receiver return errors or time out in a test environment; verify delivery error metrics/logs and retry or fallback behavior.
8. **Provider accepted but unacknowledged:** verify request receipt is not mislabeled as on-call ownership; escalation must continue working.
9. **Acknowledgment:** acknowledge the incident; verify policy escalation stops or changes state while the alert rule remains firing if the condition is still true.
10. **Resolved notification:** clear the condition; verify the resolved alert is sent and the provider updates the right incident if `send_resolved` is enabled.
11. **Missing telemetry:** stop scraping or the exporter; verify missing-data status does not auto-close an incident as a genuine recovery.
12. **Incident close:** verify closing an incident records the closer, timestamp, and alert link; a new alert with the same fingerprint can create a new incident per policy.

After testing, measure detection time, time from firing to notification attempt, time to receiver acceptance, time to acknowledge, and resolved/closed times separately. These intervals pinpoint whether delays come from measurement, Alertmanager, the provider, or on-call response.

## 12. Alert Lifecycle Specification Template

Use the following template when designing a new alert or integrating a receiver:

```text
Alert name and service:
SLI/SLO and condition expression:
Threshold, window, and `for` duration:
`keep_firing_for` (if used):
Inactive / pending / firing / resolved transition conditions:
Identifying labels and fingerprint:
Grouping keys and `group_wait`:
`group_interval` and `repeat_interval`:
Route and receiver:
Silence rules and owner:
Inhibition rules and `equal` labels:
Does receiver send resolved notifications:
How delivery success/failure is observed:
Provider incident ID and acknowledgment status:
Escalation policy when unacknowledged:
Incident closure criteria:
Metrics/logs monitoring the notification pipeline:
Dashboards, runbooks, and fallback channels:
End-to-end test scenarios:
Owner and review date:
```

Before promoting an alert to production, confirm every state has a clear meaning and owner: the alert rule decides whether the condition is true; the notification pipeline decides how notifications are grouped, filtered, routed, and sent; the on-call system tracks intake, acknowledgment, escalation, and incident closure. When all three lifecycles are observed separately and linked by shared identifiers and timestamps, operations teams can pinpoint exactly where an incident stands and who owns the next action.
