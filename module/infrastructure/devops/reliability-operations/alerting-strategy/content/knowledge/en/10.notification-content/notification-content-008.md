# Clearly Communicating Severity Changes and Incident Resolution

Alert notifications must help recipients understand the current state of an incident and know what next step to take. When impact escalates, the on-call engineer needs clear updates on what changed and what actions are required. When an issue has been handled, the resolution notification must state the recovered scope, end time, and confirming evidence. Sending only an initial firing notification and then going silent leaves related teams unsure whether the incident worsened, was handed off, or ended.

In the `DEVOPS_ALERTING_STRATEGY` operational alerting strategy, notification content is part of the handling workflow. Notifications must carry sufficient actionable context, preserve continuity across updates, and clearly distinguish firing, severity changes, reminders, recovery, and incident closure. Content must stay consistent with SLIs, SLOs, impact scope, and service ownership.

After this lesson, you can:

- Design content for initial, severity update, reminder, and resolution notifications.
- Distinguish severity, priority, escalation, and resolved state.
- Explain how label changes can create a new alert identity.
- Design update notifications without creating noise or losing history.
- Configure grouping, repeat intervals, and appropriate resolved notifications.
- Write concise content with evidence, accountable owners, and next actions.
- Test the complete notification lifecycle from firing through resolved.

## 1. Notifications Are Part of the Incident Lifecycle

An alert typically transitions through multiple states and can generate multiple notifications. Recipients need to understand how the current notification relates to previous ones.

A typical lifecycle:

    Alert condition detected
                |
                v
        Initial notification
                |
                v
       On-call acknowledges
                |
        +-------+-------+
        |               |
        v               v
   Severity stays   Impact grows
        |               |
        |               v
        |        Update severity
        |        and expand recipients
        |               |
        +-------+-------+
                |
                v
      Mitigate and monitor
                |
                v
    Verify stable recovery
                |
                v
       Resolved notification
                |
                v
    Incident follow-up and postmortem

Notifications do not replace incident management. An alert indicates a technical or SLI condition needing attention. An incident is the coordination workflow to assess impact, assign a commander, delegate work, update status, and close out tasks. An alert can resolve while the incident remains open for monitoring or completing post-incident reviews.

Distinguish the following notification types:

- **Firing:** alert condition is confirmed and requires recipient review or action.
- **Severity change:** impact level or urgency has changed.
- **Escalation:** handling responsibility or recipient scope expanded per policy.
- **Reminder:** periodic reminder of an alert still firing per schedule or policy.
- **Resolved:** alert condition has ended according to the rule and recovery policy.
- **Incident closed:** incident response workflow is complete, including follow-up actions.

Never use one generic message for every state. Recipients need to know whether this is a new event, an update to an ongoing event, or a closing notification.

## 2. Severity, Priority, and Escalation

These three concepts are related but not synonymous:

| Concept | Meaning | Question |
|---|---|---|
| Severity | Impact or risk level of the incident | How severely are users, data, or services impacted? |
| Priority | Order of handling relative to other work | Which tasks must this be handled ahead of? |
| Escalation | Transferring or expanding handling responsibility | Who needs to be paged next and when? |

High severity usually leads to high priority, though organizations weigh multiple factors such as affected user count, business journey, duration, compliance obligations, and workaround availability.

Severity needs clear definitions and consistent usage. Example:

| Level | Impact description | Suggested notification action |
|---|---|---|
| P1 / Critical | Core service down or critical journey broadly impacted | Page primary on-call and incident commander immediately |
| P2 / High | Significant subset of users or core function degraded | Page owning team; expand recipients if unacknowledged within timeframe |
| P3 / Medium | Limited impact, workaround exists, or SLO not immediately threatened | Ticket or notify during business hours |
| P4 / Low | Diagnostic signal or risk to monitor | Dashboard, digest, or scheduled ticket |

P1–P4 names and thresholds are examples. Each organization must define severity levels based on agreed impact and response timeframes. Avoid setting severity solely on CPU percentage or an infrastructure metric without knowing service impact.

### Severity Should Reflect Impact, Not Metric Magnitude

For instance, 95% CPU on one node might be P3 if the service remains healthy with spare capacity. Conversely, a 2% error ratio on the checkout journey might be P1 if thousands of transactions fail with no workaround.

A severity change notification should state:

- Old level and new level.
- What changed in scope or impact.
- New evidence, such as user count, error rate, region, or affected journey.
- New actions required.
- Newly added teams or roles.

Do not simply change P2 to P1 without explaining why. Recipients need to understand what made the incident more urgent.

## 3. Alert Identity and Label Changes

In Prometheus, an alert instance is identified by its label set. Alertmanager uses the fingerprint of the label set to recognize alerts. If a label changes, the system may treat it as a different alert instance.

For example, the initial alert has:

    alertname="CheckoutErrorRatioHigh"
    service="checkout"
    severity="warning"
    region="ap-southeast-1"

After severity changes:

    alertname="CheckoutErrorRatioHigh"
    service="checkout"
    severity="critical"
    region="ap-southeast-1"

Because `severity` is a label, the label set changed. The new alert may appear with a different fingerprint; the old alert may end when Prometheus stops sending it. Depending on configuration and update timing, recipients might see a resolved alert and a new firing alert rather than a simple update on the same identity.

This has consequences for grouping, deduplication, silences, and notification history. If severity is part of alert identity, changing severity must be handled as an intentional state transition.

Do not change labels arbitrarily just to alter display formatting. Decide upfront:

- Which labels identify the incident target, such as alertname, service, region, or cluster?
- Is severity a routing and identity label in the current design?
- When severity changes, how does the old alert close and the new alert start?
- Does the incident management system maintain a single incident ID across updates?
- Can recipients see the relationship between the old alert and the new alert?

If a single incident needs to span severity changes, use a stable incident identifier issued by the incident management system or an appropriate correlation mechanism. Do not use a mutable severity value as the sole key to link incident history.

## 4. Minimum Content of an Actionable Notification

A good notification quickly answers: what happened, where, how severe the impact is, when it started, who is responsible, and what to do next?

Commonly useful fields:

| Field | Purpose | Example |
|---|---|---|
| Status | Distinguish firing, update, resolved | FIRING, SEVERITY UPDATED, RESOLVED |
| Alert name | Identify the triggered condition | CheckoutHighErrorRatio |
| Severity / priority | Determine urgency level | P1 / Critical |
| Service and environment | Identify system and environment | checkout / production |
| Scope | Region, route, cluster, or permitted tenant display | ap-southeast-1 |
| Summary | One sentence describing what is happening | Checkout error rate exceeds target |
| Impact | Confirmed user or business impact | 8% of transactions in region failing |
| Evidence | Value, threshold, window, and timestamp | 8% in 5 minutes; threshold 3% |
| Started at / updated at | Milestones and duration | Started 10:12 UTC |
| Owner / on-call | Accountable person or team | checkout-oncall |
| Next action | First step to execute | Open dashboard, check payment dependency |
| Runbook | Handling instructions | Runbook link |
| Dashboard / incident | Where to inspect data and history | SLI dashboard, incident ID |

Not every channel needs to display every field. A mobile push notification needs a short title and action; an incident page can hold full evidence and history. Ensure the most critical information appears right in the preview.

### Summary and Description

Summary should be short, specific, and describe the event. Avoid generic phrases like “Service alert” or “Something is wrong”.

Better:

- “Checkout error ratio exceeds 3% in ap-southeast-1”
- “Orders queue oldest message exceeds 15 minutes”
- “API p95 latency above SLO for 10 minutes”

Description provides context:

- Current value and threshold.
- Measurement window and start time.
- Affected scope.
- Conditions to verify.
- Dashboard and runbook links.

Avoid putting full logs or stack traces into notification content. Provide links to access-controlled investigation tools.

## 5. Designing Initial Notifications

Initial notifications should be short enough for the on-call engineer to understand and start acting. Example:

    [FIRING][P2] Checkout error ratio high
    Service: checkout
    Environment: production
    Region: ap-southeast-1
    Impact: 4.2% of requests returning 5xx in the last 5 minutes
    Threshold: 3%
    Started: 10:12 UTC
    Owner: checkout-oncall

    Next action:
    1. Verify error ratio and request volume on the dashboard.
    2. Check the payment dependency and latest deployment.
    3. Follow the runbook if impact persists.

    Dashboard: <dashboard-link>
    Runbook: <runbook-link>
    Incident: <incident-link>

This is an illustrative layout; links must be replaced with real internal addresses. If impact is not yet determined, clearly state “impact unverified” instead of guessing affected user counts.

Initial notifications should explicitly state the first action. Do not make the on-call engineer read a long paragraph and then figure out which dashboard to open or which team to contact.

## 6. Notifying When Severity Changes

When severity increases or decreases, notifications must clearly show the change compared to the previous state.

Example:

    [SEVERITY UPDATED][P1] Checkout incident
    Incident: INC-4821
    Previous severity: P2 / High
    Current severity: P1 / Critical

    What changed:
    Errors expanded to two regions; 18% of payment transactions
    are now failing to complete over the last 5 minutes.

    Impact:
    Payments disrupted broadly.
    Workaround: unconfirmed.

    Required action:
    Incident commander assemble checkout, database,
    and payment integration teams. On-call continues mitigation.

    Updated: 10:24 UTC
    Dashboard: <dashboard-link>
    Runbook: <runbook-link>
    Incident: <incident-link>

A good update answers four questions:

1. How does the new level differ from the old level?
2. What evidence supports the change?
3. How has impact or scope changed?
4. Who needs to do what next?

If severity decreases, still state which conditions improved and what risk remains. Do not use a severity downgrade as proof the incident is closed. For example, dropping from P1 to P2 might only mean one region recovered while other regions remain under observation.

### Avoiding Rapid Severity Oscillation

If metrics oscillate around a threshold, severity can flip back and forth repeatedly. Use hysteresis, confirmation windows, minimum impact thresholds, and clear transition rules. Every level transition needs verifiable justification.

Do not automatically escalate severity just because an alert has fired for a long time without an agreed policy. Duration can be an escalation signal, but it should be combined with lack of acknowledgment, lack of progress, or growing impact.

## 7. Escalation and Notification Reminders

Escalation is expanding or transferring handling responsibility per policy. Example:

- Primary on-call gets paged immediately.
- If unacknowledged within the timeframe, page the secondary on-call.
- If still unclaimed, notify the incident commander or operations manager.
- If impact crosses service boundaries, expand to dependent teams.

Escalations need clear triggers: unacknowledged page, no progress over a period, expanding impact scope, or a critical SLO threshold breach.

**Repeat notifications do not automatically mean escalation.** Alertmanager has `repeat_interval` to resend notifications for alerts still firing after a period. Resending does not change severity, transfer ownership, or guarantee paging someone more senior. Time-based escalation must be configured in the on-call/incident management system or automation with explicit accountability.

Example escalation table:

| Condition | Action | Recipient |
|---|---|---|
| P1 alert firing | Page immediately | Primary on-call |
| Unacknowledged after 5 minutes | Re-page and call backup | Secondary on-call |
| No incident owner after 10 minutes | Escalate coordination | Incident commander |
| Impact expands to dependent services | Broaden collaboration | Relevant service owners |
| Workaround active and SLI stably improving | Update status, downgrade per policy | Participating teams |

Timings and roles are illustrative. Align them with on-call schedules, response targets, and organizational incident procedures.

## 8. Grouping, Repeat Interval, and Updates in Alertmanager

Alertmanager can group alerts sharing group labels into one notification. Common timing parameters:

- `group_wait`: wait time before sending a group's first notification, allowing closely arriving alerts to coalesce.
- `group_interval`: wait time before sending an update notification when a group changes.
- `repeat_interval`: interval before resending a notification for a still-firing group.

Illustrative configuration example:

    route:
      receiver: platform-oncall
      group_by:
        - alertname
        - service
        - cluster
      group_wait: 30s
      group_interval: 5m
      repeat_interval: 4h

    receivers:
      - name: platform-oncall
        slack_configs:
          - channel: '#platform-oncall'
            send_resolved: true

Actual configuration depends on the receiver and Alertmanager version. `send_resolved` must be enabled on the appropriate integration if the receiver should get resolution notices. Do not assume every channel sends resolved notices identically or in the same format.

Grouping should match a scope that one person or team can handle together. For example, alerts sharing service and cluster can be grouped. If `group_by` is too broad, independent incidents mix into one notification; if too granular, on-call receives too many notifications.

When a new alert enters a group or an alert changes state, the group can emit an update notification per `group_interval`. `repeat_interval` serves as a reminder for still-firing groups, not an escalation schedule.

### Grouping Can Hide Information If Templates Are Unclear

A notification group can hold multiple alert instances. Templates must separate firing alerts from resolved alerts while listing affected scopes. Showing only `CommonLabels` while omitting the specific alert list may prevent recipients from knowing which route or region is still failing.

## 9. Resolved Notifications and Incident Closure

A resolved notification needs to answer:

- Which alert or scope ended?
- When did it end?
- Which signals returned to healthy levels?
- Over what duration was recovery confirmed?
- Is any part still under observation?
- Is the incident closed or only the alert resolved?

Example:

    [RESOLVED][P2] Checkout error ratio
    Incident: INC-4821
    Service: checkout
    Region: ap-southeast-1

    Recovery evidence:
    - Error ratio below 1% for 10 consecutive minutes.
    - p95 latency below 600 ms.
    - Request volume returned to normal baseline.
    - No abnormal 5xx spikes remaining in this region.

    Resolved at: 11:06 UTC
    Incident status: Monitoring
    Follow-up: Investigate root cause and update post-incident review.

A resolved notification should not declare the entire incident closed if only one alert instance cleared. If another region is still failing, clearly state the recovered scope alongside what remains open.

In Prometheus, an alert stops firing when the expression no longer matches and hold policies expire. Alertmanager can send resolved notifications depending on receiver settings. A resolved notice means the alert instance cleared per the rule; it does not prove all user experiences recovered. Recovery criteria must be designed specifically around SLIs and telemetry data.

### Avoiding Misleading Resolved Notifications

Never send “All systems operational” when only one metric dropped below a threshold. Never write “incident closed” if incident management is still monitoring. Never treat missing data as recovery. Without sufficient evidence, use “Monitoring” or “Recovery not yet confirmed” in the incident system instead of asserting the service is healthy.

## 10. Content Configuration Example in Prometheus

Alert rule annotations can supply summary, description, and runbook links. Example:

    groups:
      - name: checkout-alerts
        rules:
          - alert: CheckoutHighErrorRatio
            expr: |
              (
                sum by (service, region) (
                  rate(http_requests_total{
                    service="checkout",
                    code=~"5.."
                  }[5m])
                )
                /
                sum by (service, region) (
                  rate(http_requests_total{
                    service="checkout"
                  }[5m])
                )
              ) > 0.03
            for: 5m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout error ratio is above the service threshold
              description: |
                Error ratio is {{ $value | humanizePercentage }}.
                Verify request volume, affected region and dependencies.
              runbook_url: https://runbooks.example.invalid/checkout/high-error-ratio
              dashboard_url: https://monitoring.example.invalid/d/checkout-sli

`example.invalid` URLs are placeholders and must be replaced with internal links. The example expression assumes the metric and labels exist. If the denominator is 0 or series are missing, apply dedicated policies for no traffic and telemetry failure. Severity values and routing labels must follow organizational conventions.

Alertmanager templates can use fields such as `.Status`, `.CommonLabels`, `.CommonAnnotations`, `.Alerts.Firing`, and `.Alerts.Resolved` to construct content. Verify template data structures for your version and receiver. Specifically, a group notification can contain both firing and resolved alerts; do not rely solely on group status to infer each individual alert's status.

One way to organize content is:

    Title: [{{ .Status }}] {{ .CommonLabels.alertname }}

    Service: {{ .CommonLabels.service }}
    Environment: {{ .CommonLabels.environment }}

    Firing alerts:
    {{ range .Alerts.Firing }}
    - [{{ .Labels.severity }}] {{ .Labels.region }}: {{ .Annotations.summary }}
      Started: {{ .StartsAt }}
    {{ end }}

    Resolved alerts:
    {{ range .Alerts.Resolved }}
    - [{{ .Labels.severity }}] {{ .Labels.region }}: {{ .Annotations.summary }}
      Ended: {{ .EndsAt }}
    {{ end }}

This template illustrates structure; check that labels exist before accessing them and avoid assuming every alert in the group shares the same severity or region. If alerts with different severities are grouped together, the template must display severity per alert or split groups appropriately.

## 11. Safe Content Appropriate for Each Channel

Notifications typically travel via email, chat, push notification, SMS, webhook, or on-call platforms. Each channel has different constraints.

- **Push or SMS:** short title, severity, service, impact, and link to details.
- **Chat:** summary, evidence, owner, next step, and dashboard/runbook links.
- **Email:** can contain timeline progression, scope, milestones, and follow-up tasks.
- **Incident platform:** stores timeline, acknowledgment, assignment, severity changes, and recovery state.
- **Webhook:** payload with stable schema, timestamps, alert identity, and explicit status.

Never put passwords, tokens, personal data, transaction contents, or sensitive payloads into alert labels, annotations, or notifications. Links should point to authenticated, access-controlled systems. Recipients must have permissions for the corresponding dashboards and runbooks.

If a notification may be forwarded outside the organization, include only information needed by recipients. Avoid exposing customer names, email addresses, transaction IDs, or internal details unnecessary for action.

## 12. Testing the Notification Lifecycle

Testing does not just verify that the first notification fires. Test severity changes, grouping, escalation, and resolution too.

| Scenario | How to test | Expected result |
|---|---|---|
| Alert starts firing | Trigger rule in test environment | Correct receiver receives initial notice with owner and runbook |
| Multiple alerts in same group | Trigger multiple routes or instances | Notification groups exact scope and lists individual alerts |
| Severity increases | Change impact condition in test scenario | New level, reason, and next action appear |
| Severity label changes | Inspect fingerprint and old/new alert states | History continuity preserved; resolved/firing handled cleanly |
| Unacknowledged | Ignore page in test environment | Escalation occurs on schedule to the right role |
| Alert remains firing | Hold condition past `repeat_interval` | Reminder is sent per policy |
| Alert resolves | Restore SLI past confirmation window | Receiver receives resolved notice if integration enables `send_resolved` |
| Partial recovery | Recover one region, keep another failing | Only the recovered scope reports resolved |
| Group has firing and resolved | Recover one alert in a group | Template renders the two lists separately |
| Receiver failure | Simulate unresponsive webhook endpoint | Delivery error signal fires and fallback workflow activates |
| Content missing links | Omit runbook configuration in test environment | Testing catches missing context before production |
| Sensitive content | Inject fake data with sensitive fields | Payload is scrubbed before sending |

After testing, save evidence of firing, update, escalation, and resolved timestamps and recipients. Measure time from alert detection to on-call receipt, acknowledgment, and first action.

## 13. Common Mistakes

- **Sending only the initial notification.** Recipients do not know when severity rises, scope expands, or recovery happens.
- **Changing severity without explanation.** Recipients do not know what made the incident more serious.
- **Confusing repeat notifications with escalation.** Resending does not automatically transfer responsibility or raise severity.
- **Changing the severity label without considering alert identity.** Can create a new alert and resolve the old one.
- **Using generic summaries.** On-call has to open multiple systems just to understand what is happening.
- **Omitting verified impact.** Easily leads teams to under- or over-react or make ungrounded conclusions.
- **Sending resolved notices too early.** One good metric sample does not prove service stability.
- **Confusing alert resolved with incident closed.** Investigation and monitoring tasks may still remain.
- **Templates displaying only CommonLabels.** Can lose individual alert statuses and scopes in a group.
- **Overly broad grouping.** Independent incidents get mixed into a hard-to-handle notification.
- **Not enabling or testing `send_resolved`.** Recipients miss expected completion notices.
- **Putting sensitive data in notifications.** Content can be forwarded or archived across many systems.
- **Not testing receiver failures.** Alerts may fire yet never reach the responsible person.

## 14. Self-Check

1. How do severity, priority, and escalation differ?
2. Why can changing the severity label create a new alert identity?
3. What information must a severity change notification state?
4. How does `repeat_interval` differ from escalation?
5. What evidence does a resolved notification need?
6. Why does alert resolved not equal incident closed?
7. When a notification group contains both firing and resolved alerts, how should the template render them?
8. Why must `send_resolved` and receiver failures be tested?
9. What information should not appear in notifications?
10. How can incident history continuity be preserved when severity changes?

**Suggested answers:** Severity describes impact level; priority determines handling order; escalation transfers or expands responsibility. Severity is a label, so changing it can create a new fingerprint. An update needs old/new levels, evidence, impact, and action. `repeat_interval` only resends notifications for still-firing alerts; escalation requires a policy and a next recipient. Resolved needs stably healthy SLIs, fresh telemetry, and verified scope. An incident can remain open after an alert ends. Templates should list firing and resolved separately per alert. Receivers and `send_resolved` must be tested to verify the delivery path. Never send tokens, passwords, personal data, or sensitive payloads. Use a stable incident ID and incident management timeline to link transitions.

Good notifications help the on-call team understand what changed, who needs to act, and when an incident can be considered over. When severity, escalation, alert identity, grouping, resolved content, and recovery evidence are clearly designed, notifications become a reliable part of incident response rather than just a technical alert line.
