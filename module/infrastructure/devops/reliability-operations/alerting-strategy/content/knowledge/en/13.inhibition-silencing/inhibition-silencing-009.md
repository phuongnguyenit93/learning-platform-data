# Verifying Alerts Reopen After Silence Expiration

Silences allow operations teams to temporarily pause notifications during an intentional window—such as maintenance, deployments, or handling an already acknowledged incident. However, silence expiration does not mean the service has recovered. If the alert condition remains true, the alert can stay in the `firing` state and become eligible to notify again.

In `DEVOPS_ALERTING_STRATEGY`, this lifecycle must be tested to avoid two pitfalls: alerts remaining muted after the team assumes the pause has ended, or responders assuming silence expiry triggers an immediate page when delivery still depends on group schedules and prior notification history. This lesson explains alert states upon silence expiration, how notifications reopen, interactions with inhibition and repeat timing, and a safe testing workflow.

## 1. Silences Pause Notifications, Not Alert Rules

A silence is a temporary rule in Alertmanager that prevents notifications from being sent for alerts matching declared matchers. While a silence is active:

- Prometheus continues evaluating alert rules on its normal schedule.
- Alerts can still transition from `pending` to `firing` or from `firing` to `resolved`.
- Alertmanager continues receiving and displaying alert states.
- Notifications matching the silence are blocked while the silence remains effective.
- Silences do not fix metrics, alter thresholds, or resolve the underlying incident cause.

For example, a `HighErrorRate` alert keeps firing while the team maintains a gateway. Creating a 30-minute silence only blocks notifications to receivers during that window. If the error rate remains high after 30 minutes end, the alert is still firing and may notify again per notification schedules.

Key point to remember: **silence expiration does not transition an alert from `resolved` to `firing`; the alert may have been firing continuously throughout the silence.** What reopens is notification eligibility.

## 2. Timeline Fields of a Silence

A silence typically contains:

- **Matchers:** Conditions identifying which alerts have notifications paused.
- **Starts at:** Timestamp when the silence takes effect.
- **Ends at:** Timestamp when the silence expires.
- **Created by:** Person or system creating the silence.
- **Comment:** Rationale and context for pausing notifications.
- **Silence ID:** Identifier for looking up, updating, or expiring the silence.

For example, the on-call team creates a silence for `checkout` in `production` in the region under maintenance:

```text
Matchers:
  service = "checkout"
  environment = "production"
  region = "ap-southeast-1"

Starts at: 2026-12-01 10:00 ICT
Ends at:   2026-12-01 10:30 ICT
Created by: payments-oncall
Comment: Payment gateway maintenance per change CHG-2048
```

Timestamps must specify explicit timezones. If maintenance schedules are written in UTC while responders read local time, store and display offsets explicitly to avoid ending a silence earlier or later than intended.

## 3. What Happens When a Silence Expires?

Once `Ends at` passes, the silence no longer matches as an active silence. Alertmanager can treat the corresponding alerts as eligible for notification again, provided they remain firing and are not blocked by another silence or inhibition rule.

Example timeline:

| Time | Alert state | Silence state | Notification behavior |
|---|---|---|---|
| 10:00 | `HighErrorRate` firing | Silence starts | Notification blocked |
| 10:15 | Alert still firing | Silence active | Notification remains blocked |
| 10:25 | Alert resolved | Silence active | No new page; alert recovered |
| 10:30 | Alert resolved | Silence expired | No firing alert left to re-notify |

In this case, silence expiration does not generate a firing notification because the alert resolved beforehand. The receiver might not have received a `resolved` notification either if that notification was also silenced during the active window; inspect status in Alertmanager or the incident system.

Alternate scenario:

| Time | Alert state | Silence state | Notification behavior |
|---|---|---|---|
| 10:00 | `HighErrorRate` firing | Silence starts | Notification blocked |
| 10:15 | Alert still firing | Silence active | No notification sent |
| 10:30 | Alert still firing | Silence expired | Alert becomes eligible for notification again |
| After 10:30 | Alert continues firing | No active silence | Notifications may be sent per group/repeat schedule and notification log |

Do not promise that a page will fire at the exact second the silence expires. Actual delivery time also depends on whether the group was previously notified, `group_interval`, `repeat_interval`, the notification log, routes, and receivers. If operations require an immediate page whenever a maintenance window closes with an alert still firing, test the behavior of your deployed version and config, then design a dedicated verification check or procedure.

## 4. Silence Expiration Is Not Alert Resolution

These states must be clearly distinguished:

| State | Meaning | Action required |
|---|---|---|
| Silence expired | Temporary notification-pause rule reached its end time | Check whether alerts remain firing and whether notifications resume |
| Alert resolved | Alert condition is no longer true or alert ended per received data | Confirm SLIs stabilized and handle remaining follow-up work |
| Incident closed | Incident process closed by an accountable owner | Confirm no required actions or open tickets remain |

Silence expiration does not automatically resolve alerts. Alert resolution does not automatically close incidents or tickets. Systems must keep these three lifecycles distinct so nobody assumes an incident is over merely because notifications were paused or metric conditions returned to normal.

## 5. Inspect Still-Firing Alerts Before Silence Expiration

Do not wait until after a silence expires to begin investigating. Before the maintenance window closes, the silence creator or service owner should inspect:

1. Which alerts currently match the silence and the live state of each alert.
2. Whether SLIs/SLOs, error rates, latency, and traffic have returned to normal levels.
3. Whether the expected cause was resolved—e.g., dependency recovered or rollout completed.
4. Whether any new alerts appeared in the same `service`/`region` outside the maintenance plan.
5. Whether the silence had overly broad matchers that paused independent alerts.
6. Whether another silence or inhibition rule is still blocking notifications.
7. Whether the accountable owner has confirmed maintenance completion.

If alerts have resolved, verify data and resolved notifications per policy. If alerts remain firing, decide whether to continue investigating, extend the silence with justification, or allow notifications to resume. Never extend solely to avoid getting paged when nobody is accountable for watching.

## 6. Extending or Ending Silences Under Control

A silence may be extended when maintenance genuinely requires more time, but extensions require rationale, an owner, and a new end time. Before extending:

- Confirm which alerts remain firing and why.
- Determine whether an out-of-scope user impact is being masked.
- Check SLOs and error budgets during the silence window.
- Add an updated comment describing remaining work and the accountable owner.
- Set the shortest realistic new `Ends at` based on actual plans.
- Schedule a re-check before the new expiration.

If work finishes early, expire the silence before `Ends at` so notifications can resume. If a silence has already expired, do not create a new silence just to "reopen" alerts; inspect alert states and the notification pipeline instead.

Never create open-ended or comment-free silences. A silence lacking an owner and review checkpoint turns into an operational blind spot.

## 7. Distinguishing Silences from Inhibition

Both silences and inhibition can suppress notifications, but their conditions and lifecycles differ:

| Mechanism | When are notifications blocked? | When is suppression lifted? |
|---|---|---|
| Silence | When an alert matches matchers and the silence window is active | When it expires or is manually expired/edited |
| Inhibition | When a source alert is active and related labels match rule conditions | When the source no longer meets inhibition conditions or label relationships no longer match |

Example: a `RegionDown` alert may inhibit `ServiceUnhealthy` alerts in the same region. Once `RegionDown` resolves, service-level alerts still firing become eligible to notify again. That depends on source resolution rather than silence expiry, unless those alerts also match an active silence.

An alert can be silenced and inhibited simultaneously. When the silence expires while inhibition remains active, notifications stay blocked. Therefore, checking "silence expired" alone is not enough to conclude notifications will be sent; inspect matchers, inhibition sources, and alert state together.

## 8. Impact of Group Timing and Notification Logs

Alertmanager groups alerts by route and `group_by`. Key timing parameters include:

- `group_wait`: Wait time before the first notification for a new group.
- `group_interval`: Throttling interval for update notifications on an already-notified group.
- `repeat_interval`: Reminder interval when a group still contains firing alerts.

Silence expiry removes only one notification-blocking condition. It does not reset all group timers or erase notification delivery logs. If a group already sent a page before the silence was created, the next notification may depend on the repeat schedule and notification log state. If the group never sent a notification because alerts were silenced from the start, the first delivery after silence expiry may follow the group and route processing cycle.

Therefore, test on your exact deployed Alertmanager version and receivers. Do not infer page timing solely from `Ends at` or `repeat_interval` in isolation.

## 9. Checking Silences via UI and API

In the Alertmanager UI, open the Silences view and check:

- Whether the silence is `active`, `pending`, or `expired`.
- Exact matchers and the number of currently matched alerts.
- Creator, comment, and expiration timestamp.
- Whether the silence was superseded or extended by another silence.

When using the API or admin tools, query by Silence ID or specific matchers. Never rely on a generic silence list without confirming whether target alerts actually match. A silence may remain active yet stop matching new alerts after label changes; conversely, broad matchers may catch more alerts than intended.

When running multiple Alertmanager replicas, check silence state across the cluster and synchronization health between replicas per your HA setup. Notifications can be duplicated or inconsistently blocked if cluster membership or gossip is unstable.

## 10. Designing Narrowly Scoped Matchers

Silences should target the exact scope of work. Example matchers:

```text
alertname = "CheckoutHighErrorRate"
service = "checkout"
environment = "production"
region = "ap-southeast-1"
```

Avoid using only `service="checkout"` when a silence applies only to one region or one specific alert. Overly broad matchers can block independent alerts, such as database errors or security alerts for the same service.

If using regex, verify the actual set of values the regex will match. Matchers may support exact, regex, and match-empty semantics depending on syntax and version; verify against Alertmanager documentation for your deployed version. Do not use matchers capable of matching absent labels when targeting a specific value.

## 11. Example Time-Bounded Maintenance Workflow

Suppose the Payments team maintains a gateway dependency from 10:00 to 10:30 ICT. Before creating the silence:

1. Create a change record and assign an accountable owner.
2. Identify the exact alerts expected to be affected.
3. Verify other SLIs that must continue to be monitored during maintenance.
4. Create the silence with specific matchers, a comment containing the change ID, and an end time.
5. Watch dashboards throughout maintenance; silences do not replace monitoring.
6. Before 10:30, verify the gateway is healthy and run synthetic transaction tests.
7. If alerts resolved, check recovery notifications and SLIs.
8. If alerts remain firing, do not extend by default; assess impact and decide whether to let notifications resume or request an approved extension.
9. After the silence expires, verify remaining firing alerts are delivered to the right receiver.
10. Record outcomes in the change/incident record.

Inform the on-call team of the silence expiration time and who is accountable for verification. For critical pages, include a pre-expiry reminder to prevent monitoring gaps caused by assuming silences handle alert states automatically.

## 12. Example Test for Re-Notifying Alerts

A test can use a dedicated synthetic alert `SilenceExpiryTest` with isolated labels so production alerting is untouched:

```yaml
groups:
  - name: silence-lifecycle-test
    rules:
      - alert: SilenceExpiryTest
        expr: vector(1)
        labels:
          service: alerting-test
          environment: staging
          severity: warning
          team: observability
        annotations:
          summary: "Test notification after silence expiry"
          runbook: "/runbooks/observability/silence-expiry-test"
```

In staging:

1. Load the rule and confirm the alert transitions to `firing`.
2. Create a short silence—such as one or two minutes—matching `alertname`, `service`, and `environment` exactly.
3. Confirm notifications are blocked while the silence is active.
4. Keep `vector(1)` true so the alert remains firing.
5. Wait for the silence to expire and observe alert state, notification logs, receiver output, and actual notification timestamps.
6. Confirm notifications resume according to the running configuration's group/repeat behavior.
7. Change the expression so the alert resolves and verify resolved notifications if the receiver has `send_resolved` enabled.
8. Remove the test rule after completion and confirm no test alert remains.

Never run this test in production using broad matchers or real paging receivers. Use staging receivers, isolated labels, and pre-notified recipients.

## 13. Testing Inhibition Lift

Testing silence expiry alone does not cover inhibition cases. Create two test alerts:

- `TestParentDown` representing the source alert.
- `TestChildDegraded` representing the alert inhibited while `TestParentDown` is firing and `service`/`region` labels match.

Procedure:

1. Fire the child first and confirm child notifications are delivered when no parent exists.
2. Fire the parent and confirm the child is inhibited per the rule.
3. Keep the child firing, then resolve the parent.
4. Observe whether the child returns to notification-eligible status.
5. Inspect group timing and notification logs to determine actual delivery time.
6. Confirm independent alerts in another region are not inadvertently inhibited.

Secondary alerts remain active while inhibited. Once the source alert ends, the child can notify again if still firing and not blocked by a silence or other rule.

## 14. Common Mistakes

- **Assuming silence expiry resolves alerts:** Silences only pause notifications; alert rules keep running.
- **Assuming pages fire at the exact `Ends at` second:** Actual delivery depends on group timing, notification logs, routes, and receivers.
- **Ignoring inhibition:** The silence expired, yet the alert remains inhibited by another source alert.
- **Extending silences without verifying impact:** Can mask an ongoing incident.
- **Overly broad matchers:** Independent alerts in the same service or region get paused unintentionally.
- **Missing owner/comment:** Nobody knows why the silence exists or who must verify upon expiration.
- **Confusing resolved alerts with closed incidents:** Metrics recovered, yet follow-up actions may remain open.
- **Not enabling or testing resolved notifications:** Recipients never see recovery confirmation via receivers.
- **Testing silences without testing inhibition:** Both mechanisms have different release conditions.
- **Not checking HA:** Silence state or notifications may diverge across replicas during cluster issues.

## 15. Pre- and Post-Expiration Checklist

Before creating or extending:

- Do matchers constrain scope to the exact alert, `service`, `environment`, and `region`?
- Are rationale, owner, change/incident ID, and `Ends at` explicit?
- Which SLIs/SLOs and independent alerts must remain monitored?
- Is there a reminder schedule and accountable person to check before expiration?

Near or after expiration:

- Has the silence expired or is it still active via extension?
- Is the target alert still firing, resolved, or missing data?
- Is another silence or inhibition rule still blocking notifications?
- Was the group previously notified; how do `group_interval` and `repeat_interval` affect timing?
- Did notifications reach the right receiver and on-call responder?
- Was the incident/ticket updated with accurate status?
- Do matchers, durations, or pre-expiration reminders need adjustment?

Verifying that alerts reopen after expiration ensures temporary notification pauses have a clear endpoint. When alert state, silence state, inhibition, and notification timing are verified individually, operations teams can wrap up maintenance without leaving critical alerts hidden or falsely assuming silence expiration means the service has recovered.
