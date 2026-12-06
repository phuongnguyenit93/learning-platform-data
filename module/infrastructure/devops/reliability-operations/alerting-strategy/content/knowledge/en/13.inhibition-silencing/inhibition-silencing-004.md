# Silencing Alerts for Approved Maintenance

During scheduled maintenance, operations teams may deliberately restart nodes, upgrade databases, shift traffic, or make network changes. These actions can cause certain expected alerts to appear briefly. If every alert pages as though it were an unplanned incident, on-call responders are disrupted by approved work. However, if alerts are muted too broadly or forgotten when it is time to re-enable them, a real incident may be hidden.

A silence is a mechanism that temporarily prevents notifications from being sent for alerts matching a specified set of conditions during a given time window. It is well suited for controlling notifications during an approved maintenance window. A silence does not stop metric collection, rule evaluation, or changes in alert state; it only affects notification delivery in the alerting system.

In **DEVOPS_ALERTING_STRATEGY**, silences must be designed with narrow scope, clear duration, an accountable owner, and an approval trail. This lesson guides you through planning, creating, verifying, and ending silences safely.

## 1. What Are Silences Used For?

Silences are appropriate when a team knows in advance that an activity may generate alerts and has approved the timing, scope, and accountable owner. Examples:

- Upgrading a database, causing brief connection interruptions during a maintenance window.
- Restarting a group of nodes, causing pod instance alerts to change state.
- Shifting traffic between two regions, causing some health checks to fail temporarily.
- Network or load balancer changes causing short connectivity drops within a defined scope.
- Planned recovery testing or failover drills.

A silence is not a way to deal with an annoying alert or hide an uninvestigated incident. Before creating a silence, you must know which activity will take place, which alerts may fire, which components are affected, and which conditions indicate the work has gone beyond plan.

### Silences Do Not Make a Service Healthy

When a silence matches a firing alert:

- The alert continues to be evaluated by its rule.
- Metrics, logs, and alert states continue to be collected and updated.
- Notifications matching the silence are suppressed during the active window.
- Dashboards can still display firing alerts.
- Once the silence expires or is deleted, any alert still firing may notify according to the system's delivery policy.

Therefore, a silence does not replace monitoring during maintenance. The team must still watch dashboards, logs, test results, and abort criteria.

## 2. Distinguishing Silences, Inhibition, and Disabling Rules

These three mechanisms have different effects:

| Mechanism | Trigger condition | Primary effect | Use case |
|---|---|---|---|
| Silence | A set of matchers created for a specific time window | Temporarily blocks notifications for matching alerts | Scheduled maintenance, drills, or approved changes |
| Inhibition | A source alert is firing and designated labels match target alerts | Suppresses secondary notifications while a root-cause alert is active | Database outage causing multiple services in the same region to report timeouts |
| Disabling rules / stopping evaluation | Rule is disabled or no longer evaluated | Can eliminate both detection capability and new alert states | Use only during controlled configuration changes after full risk assessment |

Silences are temporary and tied to specific matchers. Inhibition reacts dynamically to relationships between active alerts. Disabling a rule alters detection capability, carrying higher risk, and should not replace a silence during a routine maintenance window.

## 3. Define Scope Before Creating a Silence

A safe silence must answer:

1. **Which maintenance?** What is the change ID or approval ticket?
2. **Which components?** Which `service`, `environment`, `region`, `cluster`, or `instance` is affected?
3. **Which alerts are expected?** Is there a specific list of `alertname` values or alert types?
4. **When does it start and end?** Have times been converted to a unified timezone?
5. **Who is accountable?** Who creates the silence, monitors the maintenance, and confirms completion?
6. **What must not be silenced?** Are there safety, data, security, or user-impact alerts that must continue paging?

The silence scope should be the smallest needed to block expected notifications. If maintenance affects only one production cluster, do not silence the entire service across all regions and environments. If only a specific group of alerts is expected, do not use a broad matcher covering all alerts for a team.

### Scope Example

Suppose the platform team upgrades nodes in cluster `prod-a` in region `ap-southeast-1`. Expected alerts relate to nodes and pods in that cluster. An appropriate silence should restrict labels such as:

- `environment = production`
- `cluster = prod-a`
- `region = ap-southeast-1`
- `alertname` within the list of alerts expected for the change

Do not silence `team=platform` or `severity=page` wholesale, because those labels can match unrelated alerts—including real incidents arising during the same window.

## 4. Matchers Determine Which Alerts Are Silenced

In Alertmanager, a silence consists of one or more matchers. All matchers in a silence must match an alert's labels for the silence to apply. A matcher typically specifies:

- Label name, such as `service` or `region`.
- Value to match.
- Exact match or regular expression mode.
- Whether missing labels are permitted, depending on matcher type and version.

Example exact matchers:

~~~text
environment = production
service = checkout
region = ap-southeast-1
alertname = CheckoutNodeRestart
~~~

These conditions combine with AND logic. An alert must satisfy every condition to be silenced.

### Exact Matchers vs. Regex Matchers

Exact matchers fit when a single value is known. Regex matchers are useful when maintenance affects a set of instances following a stable naming convention. However, an overly broad regex can match unintended alerts.

Regex example:

~~~text
instance =~ "checkout-worker-[0-3]"
~~~

Test regexes against real alert labels before saving. Pay special attention to special characters, match boundaries, and missing labels. Avoid regexes like `.*` for `service`, `environment`, or `alertname` without a clear justification.

### Do Not Use Volatile Labels for Silence Scope

Avoid creating matchers on `request_id`, `trace_id`, timestamps, or metric values. These labels change continuously and cause silences either to miss matches or match too narrowly. Use `service`, `component`, `cluster`, `region`, and `alertname` with clear semantics.

## 5. Effective Time Windows and Timezones

A silence must have an explicit start time and end time. The end time must align with the maintenance plan, allowing a reasonable buffer without extending indefinitely.

Guidelines:

- Use timestamps with explicit timezone offsets, preferring UTC/RFC3339 when required by the API.
- Verify start and end times against the official maintenance schedule.
- Set a duration sufficient for the work and post-change verification.
- If maintenance runs over, extend deliberately after re-evaluating.
- Never create open-ended silences or leave completed silences active.

For example, suppose a maintenance window is announced from 01:00 to 02:00 Vietnam time (ICT). When creating the silence via API, convert the times accurately to UTC and double-check before submitting. Never enter local time into a UTC timestamp field without converting.

### `group_wait` Is Not Silence Duration

Alertmanager parameters like `group_wait`, `group_interval`, and `repeat_interval` govern how group notifications are sent. They do not replace a silence's `startsAt` and `endsAt`. A silence defines the window during which notifications are suppressed; group parameters control the timing and cadence of unsilenced notifications.

## 6. Metadata and Approval Trail

A silence must contain information explaining why it exists and who is accountable. Common fields in Alertmanager include:

- `createdBy`: The person or system creating the silence.
- `comment`: Reason, change ID, scope, and contact.
- `startsAt`: Start timestamp.
- `endsAt`: End timestamp.
- `matchers`: Conditions identifying silenced alerts.

The comment should be clear enough for an on-call engineer to understand the activity and locate the approval record. Example:

~~~text
CHG-2026-1842 | Upgrade nodes in cluster prod-a
Owner: Platform On-call
Scope: production / ap-southeast-1 / prod-a
Window: 01:00-02:00 ICT
Expected alerts: CheckoutNodeRestart, NodeNotReady
~~~

This content is illustrative. Use real change IDs and reachable owning groups in your organization's systems. Never put passwords, tokens, customer data, or sensitive information in comments.

## 7. Example: Creating a Silence via the Alertmanager API

The silence creation API typically accepts a payload with matchers, start/end timestamps, creator, and comment. Illustrative example:

~~~json
{
  "matchers": [
    {
      "name": "environment",
      "value": "production",
      "isRegex": false,
      "isEqual": true
    },
    {
      "name": "cluster",
      "value": "prod-a",
      "isRegex": false,
      "isEqual": true
    },
    {
      "name": "region",
      "value": "ap-southeast-1",
      "isRegex": false,
      "isEqual": true
    },
    {
      "name": "alertname",
      "value": "CheckoutNodeRestart|NodeNotReady",
      "isRegex": true,
      "isEqual": true
    }
  ],
  "startsAt": "2026-12-02T18:00:00Z",
  "endsAt": "2026-12-02T19:15:00Z",
  "createdBy": "platform-oncall",
  "comment": "CHG-2026-1842: planned node maintenance in prod-a"
}
~~~

The timestamps in this example illustrate UTC representation. Before sending, verify the date, timezone, and matchers against real labels. Payload syntax may vary by Alertmanager version; check documentation for your deployed version.

For the `alertname` regex, the matcher above matches only if the alert name is one of the values matching the expression. Check regex and anchoring semantics for your version. The safest practice is to test matchers against sample alerts before creating the silence.

After creation, save the silence ID for lookup, extension, or early expiration. Check the API response and inspect the silence in the UI to verify its matchers, timestamps, and live status.

## 8. Maintenance Workflow with Silences

A practical workflow can follow these steps:

1. **Create the change:** Document objective, scope, schedule, risks, and rollback plan.
2. **List expected alerts:** Base this on the components and operations planned, not guesses by generic team name.
3. **Obtain approval:** Confirm accountable owner, observer, and permitted window.
4. **Verify matchers:** Use actual alert labels to confirm only expected alerts match.
5. **Create the silence on time:** Do not create it prematurely if unnecessary, and do not exceed the approved window.
6. **Verify the silence is active:** Check silence ID, state, matchers, `startsAt`, and `endsAt`.
7. **Execute maintenance:** Monitor dashboards, logs, synthetic checks, and SLO indicators throughout.
8. **Conclude the change:** Confirm components are stable, services operate normally, and post-maintenance checks pass.
9. **Expire the silence early if appropriate:** If work finishes ahead of schedule and suppression is no longer needed, expire or remove the silence per procedure.
10. **Review:** Inspect which alerts were silenced, note any unexpected alerts, and record outcomes in the change ticket.

Silences should be created close to the start of maintenance. Creating them too early increases the time alerts are masked before work begins. If you must create one ahead of time for coordination, set `startsAt` accurately and verify before the change window opens.

## 9. What Must Still Be Monitored During the Maintenance Window?

Not every alert should be silenced just because part of a system is under maintenance. Keep independent signals capable of detecting unplanned impact:

- SLIs/SLOs for user journeys outside the scope of the change.
- Data loss, data corruption, or safety/security violation alerts.
- Alerts in regions, clusters, or tenants outside the change.
- Alerts for unrelated dependencies.
- Synthetic checks along user paths must remain active.
- Alerts indicating maintenance overrun or rollback failure.

If maintenance is expected to disrupt a feature, you still need a way to measure the actual impact. Use dedicated dashboards, maintenance status notices, or direct observation workflows in place of paging for the approved alerts. Never abandon monitoring altogether simply because some notifications are silenced.

### Separating Expected Alerts from Anomalies

For example, restarting nodes may trigger `NodeNotReady` for a few minutes. A silence can cover that cluster and `alertname`. However, if checkout failure rates surge in another region during the same window, that alert must still be sent. Silencing by `team=platform` or `severity=page` could mask that unrelated payment failure.

## 10. Extending, Ending Early, and Handling Expired Silences

Silences require a managed lifecycle:

- **Extension:** Only when an approved change runs long and the scope remains valid. Record the reason, approver, and new end time.
- **Early expiration:** When maintenance completes and the service is verified healthy. Ending a silence does not mean firing alerts automatically resolve.
- **Natural expiration:** When `endsAt` arrives, the silence ceases to apply. Any alert still firing may notify according to grouping and repeat policies.
- **Change cancellation:** If maintenance is postponed or canceled, do not leave a silence active for a window that is no longer occurring.

Never extend a silence solely because an alert is still firing. First determine whether the alert is still an expected effect of maintenance or indicates a real issue. If work exceeds scope or time, pause and re-evaluate the change per procedure.

## 11. Risks of Overly Broad or Overly Long Silences

| Mistake | Consequence | Prevention |
|---|---|---|
| Matcher by `team` only | Masks all team alerts, including unrelated faults | Add required `service`, `region`, `cluster`, and `alertname` |
| Matcher by `severity=page` | Masks every page in the matching environment | Never use `severity` as the sole scope |
| Overly broad regex | Catches unplanned alerts | Test regex against sample alert lists |
| Unreasonable `endsAt` | Alerts remain masked longer than the change | Require bounded durations and review active silences |
| Creating silence too far ahead | Loses alerts before maintenance even starts | Align `startsAt` with the change window |
| Comment missing change ID or owner | Unclear who approved it and whom to contact | Require explanatory metadata and owner |
| No post-maintenance verification | Alerts stay firing with nobody notified | Verify alerts, SLIs, and silence state |
| Habitual extensions | Prolongs monitoring blind spots | Re-assess scope and evidence before every extension |

## 12. Checking Silences Before, During, and After Maintenance

### Before Maintenance

- [ ] Change is approved and has an accountable owner.
- [ ] `service`, `environment`, `region`, and `cluster` scope is confirmed.
- [ ] Expected alert list is justified.
- [ ] Matchers have been tested against real labels.
- [ ] `startsAt` and `endsAt` are in the correct timezone.
- [ ] Comment includes change ID, owner, and reason.
- [ ] List of alerts that must not be silenced is defined.
- [ ] Dashboards and an observer are assigned for the window.

### During Maintenance

- [ ] Silence ID and active status are confirmed.
- [ ] No out-of-scope alerts are suppressed.
- [ ] SLIs/SLOs and synthetic checks remain monitored.
- [ ] Progress and remaining window time are tracked.
- [ ] Ready to roll back or abort if safety conditions fail.

### After Maintenance

- [ ] Features and components are stable.
- [ ] Post-change verification checks pass.
- [ ] Silence is expired early or expires on schedule.
- [ ] Remaining firing alerts are investigated and re-notified.
- [ ] Change ticket records results and any anomalies.

## 13. Self-Check Exercise

The platform team is approved to upgrade cluster `prod-a` in region `ap-southeast-1` from 01:00 to 02:00 ICT. Some `NodeNotReady` and `PodRestarting` alerts are expected. `checkout` in region `ap-southeast-2` is outside the maintenance scope.

**Question 1:** Should a silence be created with `team=platform` and `severity=page`?

**Answer:** No. Those two matchers are too broad and can mask unrelated alerts. Scope by `environment`, `cluster`, `region`, and the expected `alertname` list.

**Question 2:** Should all `checkout` alerts across every region be silenced?

**Answer:** No. `checkout` in `ap-southeast-2` is not part of the change and must continue sending alerts normally.

**Question 3:** If maintenance completes at 01:35 and all checks pass, what should be done with the silence?

**Answer:** Expire the silence early per procedure and verify alert and service status. There is no need to leave the silence active until 02:00 once it is no longer needed.

**Question 4:** What if an out-of-scope data error is detected at 01:20?

**Answer:** Data alerts should not be silenced by node-restart matchers. Trigger the investigation or incident workflow according to impact level, and evaluate whether to pause or roll back maintenance.

## Key Takeaways

Silences temporarily block notifications for alerts matching specific matchers during a time window; they do not stop rules, metrics, or alert states. Use silences for approved maintenance with narrow scope, clear time bounds, an accountable owner, and a change ID. Test matchers against real labels, keep independent out-of-scope alerts active, monitor SLIs/SLOs throughout the window, and verify recovery before ending. Never extend a silence just because an alert is still firing; determine the cause and re-assess risk first.
