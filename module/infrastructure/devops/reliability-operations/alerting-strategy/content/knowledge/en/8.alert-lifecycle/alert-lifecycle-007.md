# Setting Timing for Sending Resolved Notifications

In **DEVOPS_ALERTING_STRATEGY**, a resolved notification informs on-call responders that a previously firing alert has cleared its trigger condition under monitoring rules. Sending it too early can convince recipients the service is stable when errors only dipped briefly; sending it too late or not at all leaves responders investigating an alert that already recovered. Therefore, design two decisions separately: **when an alert is considered resolved** and **when the system sends the resolved notification**.

The right timing depends on signal quality, required stabilization duration, user impact severity, grouping configuration, and delivery channel latency. For paging alerts, end notifications are usually very helpful because they close the feedback loop for whoever was woken up. For informational or ticket alerts, status updates on dashboards or work-tracking systems may suffice instead of sending another separate message.

## 1. Distinguishing Alert Resolved from Resolved Notification

These two events are related but do not happen at the exact same moment:

- **Alert resolved:** the alert rule expression stops evaluating true, or the alerting engine ends the firing state per configured lifecycle logic.
- **Resolved notification:** Alertmanager or the notification platform sends an update to the receiver stating that the alert has ended.

An alert may already be resolved without producing a resolved notification if the receiver disabled end notifications, the notification group is governed by another policy, or the receiving channel does not support that notification type. Conversely, once an alert resolves, the notification can still be delayed by `group_interval`, queues, retries, or provider latency.

A resolved notification is also not proof that all incident work is done. It only confirms the alert's status given current signals and logic. If backlogs remain, transactions need reconciliation, or users are still impacted, the incident can stay in monitoring after the alert resolves.

## 2. Deciding When a Condition Is Considered Recovered

Before configuring delivery timing, define recovery criteria. Never rely on a single metric sample dipping below threshold.

Recovery criteria may include:

1. **Signal back in normal range:** error rate, latency, or burn rate drops below the recovery threshold.
2. **Sustained stability:** good condition holds for a duration to prevent rapid firing/resolved cycling.
3. **Valid data present:** metrics are still collected, denominators are large enough, and queries are error-free.
4. **User impact ended:** key business flows work again; verifiable via live requests, synthetic checks, or business signals.
5. **No remaining emergency mitigation tasks:** if the alert only measures technical symptoms, check backlogs or queued work before announcing full incident closure.

For example, a checkout error alert fires when 5xx exceeds 5%. If the ratio drops to 4.9% for one scrape and rises back up, that is not reliable recovery. Use query windows, `keep_firing_for`, or separate recovery thresholds to avoid resolving prematurely.

## 3. Using `keep_firing_for` to Delay Resolved State

In Prometheus, `keep_firing_for` holds an alert in the firing state for an extra duration after the expression becomes false. It prevents alerts from closing when metrics only briefly return to normal.

Example:

```yaml
groups:
- name: checkout-alerts
  rules:
  - alert: CheckoutHighErrorRate
    expr: |
      sum(rate(http_requests_total{
        service="checkout", environment="production", status=~"5.."
      }[5m]))
      /
      sum(rate(http_requests_total{
        service="checkout", environment="production"
      }[5m])) > 0.05
    for: 3m
    keep_firing_for: 2m
    labels:
      severity: page
      service: checkout
    annotations:
      summary: "Checkout error ratio exceeded 5%"
```

In this example, `for: 3m` requires errors to persist for three minutes before firing. Once the expression becomes false, `keep_firing_for: 2m` keeps the alert firing for two more minutes. If errors reappear within that hold window, the alert does not start a new resolved-then-firing cycle.

Choose `keep_firing_for` based on recovery characteristics:

- Use a short interval when metrics are stable and on-call needs prompt recovery confirmation.
- Use a longer interval when signals often oscillate or data has significant latency.
- Do not use an overly long hold time to hide noisy metrics; fix queries, thresholds, or instrumentation when possible.
- Do not delay resolved notifications for incidents where on-call needs immediate notice that the condition changed to move to the next response step.

`keep_firing_for` affects when the alert ends, not the notification timer. Once the alert actually resolves, Alertmanager still applies grouping and receiver policies.

## 4. Enabling Resolved Notifications on Receivers

In Prometheus Alertmanager, sending resolved notifications is configured per receiver integration. Webhook example:

```yaml
route:
  receiver: default-receiver
  group_by: [alertname, service, severity]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h

receivers:
- name: default-receiver
  webhook_configs:
  - url: "https://notify.example.invalid/alerts"
    send_resolved: true
```

`send_resolved: true` instructs the integration to send a notification when alerts resolve. If set to `false` or disabled by default for an integration, recipients may only receive the initial page and repeats without receiving an end notice. Configure explicitly and verify each receiver type, as capabilities and defaults differ across webhooks, email, Slack, or other integrations.

Not every notification needs resolved messages. You might enable them for on-call pages while disabling them for log channels or high-volume feeds. Agree on a per-receiver policy to avoid sending low-value end notifications.

## 5. Understanding `group_wait`, `group_interval`, and `repeat_interval`

These parameters control when Alertmanager sends notifications for an alert group. They do not replace `for` or `keep_firing_for`.

| Parameter | Role | Impact on End Notifications |
|---|---|---|
| `group_wait` | Wait to batch new alerts before the group's first notification | If an alert resolves before initial wait expires, the group might send no notification at all; never rely on resolved messages to make up for an unsent page |
| `group_interval` | Wait duration before sending updates for an existing group | When an alert's state changes in the group, resolved updates may wait until the next group cycle |
| `repeat_interval` | Interval between repeat notifications while an alert stays active | Controls firing repeats; not a delay timer for resolved alerts |
| `send_resolved` | Enables an integration to send resolved status | Determines whether the receiver gets resolved updates |

For example, a page was sent at 10:00. The alert resolved at 10:02. If the notification group updates only every `group_interval: 5m`, the resolved notification may be sent at the next group update depending on group state and Alertmanager scheduling. Designers should test actual timing rather than assuming resolved messages go out the instant a metric recovers.

`repeat_interval` primarily dictates when to remind on a still-firing alert. Do not shorten repeat interval just to speed up resolved notifications; that increases notification volume during active incidents without solving resolved update latency.

## 6. Designing Policy by Alert Severity

Not every alert needs the same resolved-notification behavior. Policies can be structured as follows:

| Alert Tier | Suggested Resolved Policy | Rationale |
|---|---|---|
| P1 – Off-hours page | Enable resolved notifications to paged responders and incident channel | On-call needs to know when an emergency condition ends |
| P2 – High-priority alert | Send resolved to owning team; optionally update ticket/incident | Helps team recognize actionable condition cleared |
| P3 – Business-hours alert | Status update on ticket or dashboard may suffice | Avoids separate notifications for every minor change |
| P4 – Informational or routine telemetry | Usually omit dedicated resolved notifications | Message volume may exceed informational value |

For P1s, send end notifications to the exact group that received the page, including recovery time, firing duration, and dashboard/runbook links. If an incident is open, update it with alert status while keeping resolve/close authority within the incident process.

## 7. Grouping and Multiple Alerts Resolving Together

Alertmanager sends notifications by group. One group can hold multiple alerts for the same service or incident. Thus, a resolved notification might show one alert cleared while others in the group stay firing, or report the whole group resolved when none remain active.

When picking `group_by`, balance noise reduction with specificity:

- Group by `alertname`, `service`, `cluster`, or incident label to combine alerts from the same outage.
- Avoid grouping too broadly where a resolved message obscures which component recovered.
- Avoid grouping too narrowly by instance or pod if on-call only needs a service-level update.
- Keep identifying labels stable so firing and resolved alerts land in the same group.

For example, if three replicas fire `HighErrorRate` for checkout, on-call may want one consolidated page and one consolidated resolved notification. If one replica becomes healthy while two still fail, the notification must show the group still has firing alerts; never interpret it as full checkout recovery.

## 8. Handling Silences, Inhibition, and Resolved Notifications

Silences and inhibition affect notification delivery without necessarily changing alert state:

- **Silence:** suppresses notifications for matching alerts over a time range. Alerts can still fire or resolve at the evaluation layer.
- **Inhibition:** suppresses secondary alerts while a higher-severity primary alert is active and matching conditions hold.
- **Resolved notification:** end-state update delivered via receiver if policy allows.

If an alert resolves while silenced or inhibited, on-call responders may not receive the expected end notification depending on notification rules and group state. Never assume a resolved message bypasses silences or inhibition. For P1 pages, define who tracks active silences, silence expirations, and how expiry is communicated.

Set clear reasons, creators, and expiration times for silences. Avoid long-term silences to suppress noise without accountability. When creating a maintenance silence, decide whether a separate end-of-maintenance message or incident update is needed afterward.

## 9. Distinguishing Genuine Recovery from No-Data

A common mistake is treating missing metrics as proof an alert recovered. A query can return an empty vector because traffic stopped, targets were removed, scrapes failed, or exporters crashed. The alert can then become resolved even though service health is unverified.

Before sending end notifications for critical pages, verify:

- Denominators still have data and sufficient volume to calculate ratios.
- Targets/exporters continue scraping cleanly.
- No query or datasource errors occurred.
- Synthetic checks or independent probes confirm the service can serve users.
- Business signals like successful transactions, backlogs, or queue ages returned to normal if affected by the incident.

Create separate alerts for missing telemetry and route them to the observability platform team. If missing data prevents verifying recovery, report status as "insufficient data" or "verifying"—never send a message claiming the service is healthy.

## 10. Required Content in a Resolved Notification

A good resolved notification helps recipients understand which alert ended, when it ended, and whether follow-up is needed. Include:

- Alert name, service, environment, and severity.
- Firing start time and resolved time.
- Total duration in firing state.
- Recovery value/signal or verification window, if available.
- Known impact scope and dashboard link.
- Related incident, runbook, and follow-up monitoring status.

Example webhook or message payload:

```text
RESOLVED: CheckoutHighErrorRate
Service: checkout
Environment: production
Severity: page
Started: 10:00 UTC
Resolved: 10:08 UTC
Duration: 8 minutes
Recovery evidence: 5xx ratio stayed below 1% for the verification window
Incident: INC-2048 (Monitoring)
Dashboard: https://monitoring.example.invalid/checkout
Next step: Verify payment backlog before closing the incident
```

Never include sensitive info or user data in notifications. Links should point to dashboards/runbooks with proper access controls.

## 11. Timeline Example for Resolved Notification Timing

Suppose alert `CheckoutHighErrorRate` has `for: 3m`, `keep_firing_for: 2m`, Alertmanager `group_wait: 30s`, `group_interval: 5m`, and receiver enables `send_resolved: true`:

| Timestamp | Progression | Meaning |
|---|---|---|
| 10:00 | Error condition starts crossing threshold | Alert enters pending |
| 10:03 | Condition holds for full `for` | Alert enters firing |
| 10:03:30 | `group_wait` elapses, first page sent | On-call receives alert |
| 10:05 | Metric drops below threshold | Not resolved yet; `keep_firing_for` starts |
| 10:07 | Condition remains healthy through hold duration | Alert becomes resolved |
| Later | Alertmanager processes group update per `group_interval` and receiver | Resolved notification sent per actual processing schedule |

These timestamps are illustrative; exact send times also depend on when Alertmanager receives alerts, states of other alerts in the group, group evaluation cycles, retries, and receiver latency. Measure end-to-end in staging to determine actual latency.

## 12. Testing Resolved Notifications

Test both state transition conditions and when notifications reach recipients:

| Scenario | Expected Outcome |
|---|---|
| Alert never fired because condition cleared before `for` | No unnecessary page or resolved notification sent |
| Alert fired then recovered stably | Resolved notification sent if receiver enables `send_resolved` |
| Metric recovered only briefly | `keep_firing_for` or recovery logic keeps alert firing; no premature resolved sent |
| Alert resolved while receiver disables `send_resolved` | Alert state ends, no resolved notification sent to that receiver |
| Multiple alerts in one group, one resolves | Notification accurately reflects still-firing and resolved alerts per group config |
| All alerts in group resolve | Group end notification sent if receiver policy allows |
| Alert resolves during silence | Verify actual behavior; do not assume resolved message always goes out |
| Query returns empty or scrape fails | No-data/telemetry-missing detected; does not claim service recovered |
| Receiver or webhook fails | Retried/fallback and delivery failure recorded per platform capability |
| Alert recurs right after resolve | Re-creates firing notification per fingerprint/grouping without losing incident history |

Checklist before enabling:

- [ ] Clear recovery criteria with verifiable data.
- [ ] `keep_firing_for` matches signal volatility and notification goals.
- [ ] Receiver enables/disables `send_resolved` strictly per policy.
- [ ] `group_wait`, `group_interval`, and `repeat_interval` are understood and tested.
- [ ] Grouping preserves enough detail to tell which alert resolved.
- [ ] Silences/inhibition do not drop critical end notifications without an alternate process.
- [ ] No-data and telemetry failures are separated from genuine recovery.
- [ ] Resolved messages include timestamps, duration, evidence, and helpful links.
- [ ] Notification path tested from alert rule to receiving device/channel.
- [ ] Delayed, failed, or duplicate notifications are monitored.

## 13. Measuring Resolved Notification Timing Quality

Track these metrics to tune the lifecycle:

- **Resolve detection delay:** time from when the actual signal meets recovery criteria to when the alert transitions to resolved.
- **Resolved notification delay:** time from alert resolved to when the receiver sends and recipients receive the notification.
- **Premature resolve rate:** percentage of alerts that resolve and re-fire within a short window.
- **Missing resolved rate:** percentage of ended page alerts where recipients received no end notification per policy.
- **Notification delivery failure:** count of resolved notifications that failed to send or hit prolonged retries.
- **Noise ratio:** count of end notifications that added no value or confused recipients.

If resolved notifications arrive too late, inspect `group_interval`, queues, retries, and receiver latency. If they arrive too early and alerts recur, review recovery criteria, `keep_firing_for`, and metric stability. If on-call misses end notifications, check `send_resolved`, silences/inhibition, and integration delivery status.

End notifications should go out only once an alert has solid evidence to become resolved and aligned with the system's notification schedule. By separating recovery timing from send timing and testing both, on-call teams know when the alert condition ended without confusing that with full incident closure.
