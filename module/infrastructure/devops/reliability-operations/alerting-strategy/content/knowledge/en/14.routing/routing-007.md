# Designing Escalation Paths When the Receiving Team Is Inactive

An alert is only valuable when it reaches someone accountable and that person can begin acting. In practice, the owning team may have no one on call, the primary responder may fail to acknowledge, the on-call schedule may be misconfigured, or the notification delivery system may break. If the routing path has only a single destination, an alert can stall in an unmonitored chat room while an incident continues impacting users.

For `DEVOPS_ALERTING_STRATEGY`, the fallback/escalation path must clearly specify who receives alerts when the primary team is inactive, what conditions trigger escalation, how long to wait, and how to confirm the notification reached someone who can act. You must distinguish selecting a receiver, acknowledging a page, and remediating an incident; each step has its own mechanism and evidence.

## 1. Distinguish Routing, Delivery, Acknowledgement, and Escalation

An alerting flow typically spans multiple stages:

| Stage | Question | Typically responsible component |
| --- | --- | --- |
| Routing | Which service/team/environment does the alert belong to, and which receiver should it go to? | Prometheus labels and Alertmanager route tree |
| Delivery | Did the receiver or paging platform receive the event? | Alertmanager integration, webhook, email/chat/pager provider |
| Acknowledgement | Did an on-call responder confirm they are taking the incident? | Paging or incident-management platform |
| Escalation | If nobody confirms on time, who should be called next? | Escalation policy and on-call schedule |
| Response | Has the recipient started investigating or mitigating? | Owning team, incident commander, and runbook |

Alertmanager mainly selects receivers, groups alerts, and sends notifications. A static route does not know whether a team's on-call engineer is online, nor does it natively know whether a person has acknowledged a page. Checking schedules, running acknowledgement timers, and advancing to the next responder usually belong to a paging/incident platform or a stateful coordination service.

This is a key design point: routing to `payments-oncall` does not mean Alertmanager automatically fails over to `central-ops` if nobody answers. To get acknowledgement-driven escalation, the receiver must connect to a system with on-call schedules and escalation policies, or a separate tested coordination mechanism.

## 2. Identify Scenarios Where the Primary Team Is Inactive

Not every case of non-response is the same. Classify the situation before picking a fallback:

| Scenario | Signal | Appropriate action |
| --- | --- | --- |
| No responder assigned | Paging platform reports no active on-call in current schedule | Route immediately to backup team or central operations; do not wait for ack timeout |
| Responder exists but fails to acknowledge | Page delivered, yet unacknowledged within deadline | Escalate to secondary on-call, then to coordination team |
| Responder acknowledged but no progress | Incident claimed, yet no action or update within agreed window | Track a progress timer; engage incident commander or service owner as needed |
| Receiver failed to deliver notification | Webhook timeout, auth error, provider rejection, or unreachable endpoint | Retry per delivery policy and trigger an independent backup channel |
| Non-existent team/route or invalid label | Alert missing `team`, team code has no route, or receiver undeclared | Use default route to central operations and emit a config alert |
| Receiving channel works but is unmonitored | Message lands in chat/email where no one has an obligation to respond | Never treat delivery as acknowledgement; page via a confirmable channel |

A message successfully posted to Slack or email does not prove anyone accepted responsibility. Likewise, acknowledgement only proves someone accepted intake; it does not mean the service has recovered.

## 3. Build an Ordered Responder Chain and Escalation Conditions

Every critical service should have an ordered responder chain with a final accountable owner. Example for a production page:

| Order | Recipient / team | Condition | Illustrative target |
| --- | --- | --- | --- |
| 1 | Service primary on-call | Valid active schedule | Send immediately; wait up to 5 minutes for ack |
| 2 | Service secondary on-call | Primary does not ack or no active responder | Page and wait up to 5 minutes |
| 3 | Central operations / incident commander | Secondary does not ack or incident exceeds service scope | Page and begin coordination |
| 4 | Service owner or engineering manager | No response at earlier tiers or resource/risk decisions needed | Escalate per major incident policy |

The 5-minute marks are examples only. Set timeouts based on severity, SLOs, impact, and organizational response capacity. A widespread transaction outage may need shorter cycles; warning alerts should not use the same paging chain as critical alerts.

The chain needs a clear stopping condition. Once someone acknowledges, the system stops escalating because an owner has taken responsibility. If the incident still shows no progress, use a separate escalation criterion based on time or status updates. Do not keep paging every downstream tier merely because the service is not yet resolved if an incident commander is already coordinating and executing mitigation.

If the paging platform detects an empty on-call schedule, it can skip straight to the fallback instead of waiting 5 minutes. If a page cannot be delivered due to provider failure, you need a delivery backup path separate from routing logic.

## 4. Design an Alertmanager Route Tree with a Default Path

The route tree needs a continuously monitored default receiver to handle alerts with missing labels, invalid team codes, or no specific route branch. Condensed example:

```yaml
route:
  receiver: central-ops-fallback
  group_by: [alertname, service, environment, region]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - team="payments"
        - environment="production"
        - severity="critical"
      receiver: payments-oncall-integration

    - matchers:
        - team="identity"
        - environment="production"
        - severity="critical"
      receiver: identity-oncall-integration

    - matchers:
        - severity=~"warning|info"
      receiver: service-ticket
```

In this example, `central-ops-fallback` is the root route's receiver and catches alerts matching no child route. Service routes send pages to the integration corresponding to the paging system; that integration must apply the team's on-call schedule and escalation policy. Warning/info routes go to tickets or an appropriate tracking channel.

The default receiver handles cases where routes do not match. It does not automatically receive an alert that matched `payments-oncall-integration` but went unacknowledged. Escalation due to non-acknowledgement must be configured in the paging platform or coordination service. Do not use `continue: true` to simulate escalation: that property sends the alert to multiple matching routes immediately at the start, creating fan-out and duplicate pages rather than waiting for an unresponsive tier.

Define a stable directory of team codes and check that the `team` label is present on alerts requiring routing. For invalid teams or missing owners, the default route must generate an actionable signal; never let alerts land in an unmonitored receiver.

## 5. Connect Routes to On-Call Schedules and Escalation Policies

Receivers for pages should send events to a system capable of:

- Looking up who is currently on call by team and timestamp.
- Accounting for timezones, holidays, override schedules, and shift handoffs.
- Sending pages via multiple appropriate channels and recording delivery status.
- Receiving acknowledgements from the responder.
- Escalating sequentially on timeout or empty schedule.
- Attaching a consistent incident/event key so repeated sends do not spawn multiple independent incidents.
- Logging delivery, acknowledgement, escalation, and resolution history for review.

Conceptual escalation policy example:

```yaml
team: payments
severity: critical
escalation:
  - target: primary_on_call
    wait_for_ack: 5m
  - target: secondary_on_call
    wait_for_ack: 5m
  - target: central_operations
    wait_for_ack: 5m
  - target: incident_commander
    action: declare_or_coordinate_incident
no_active_on_call:
  target: central_operations
  action: immediate_fallback
```

This YAML illustrates policy concepts for discussion; it is not native Alertmanager syntax or the schema of a specific paging provider. When implementing, translate these steps into your platform's escalation policies and explicitly test the empty-schedule case.

Do not hard-code individual names or phone numbers in Prometheus rules. Schedules must live in the on-call system so shift swaps, PTO, and overrides can be updated without editing alert rules.

## 6. Use Labels to Route to the Right Person and Keep Fallbacks Safe

Labels typically needed for routing:

| Label | Used to | Example |
| --- | --- | --- |
| `team` | Select owning team | `payments`, `identity` |
| `service` | Identify service and form appropriate incident/dedup keys | `checkout` |
| `environment` | Separate production from staging/dev | `production` |
| `severity` | Choose response level and paging policy | `critical`, `warning` |
| `region` | Identify blast radius and regional on-call if any | `ap-southeast-1` |

Labels must have standardized, stable, validated values. For example, `team="payment"` must not silently drop out of a route meant for `team="payments"`. A default route can catch that alert, but it should visibly flag the invalid label and generate schema-fix work.

Fallbacks must not become a permanent dumping ground for every alert. Central operations must be able to coordinate, look up service owners, and hand incidents back to the right team. Rising fallback volume is a signal that routing quality is degrading.

## 7. Distinguish No-Ack Fallbacks from Delivery-Failure Fallbacks

The two cases require different mechanisms:

**No acknowledgement:** the alert was accepted by the paging platform and a page was sent to the responder, but no confirmation arrived. The escalation system uses a timer to call the next tier. Track the page-sent timestamp, recipient, and acknowledgement timestamp.

**Delivery failure:** Alertmanager fails to reach the receiver, the webhook returns an error, DNS/network cannot reach the endpoint, or the provider rejects the request. There is no proof a page ever reached the responder, so you should not wait on an ack timeout as if someone were called. Retry according to integration policy and trigger an independent backup channel.

Some paging systems return HTTP success upon ingesting an event even before delivering the page to a responder's device. That only proves the integration endpoint received the event; inspect delivery status inside the paging platform to verify actual paging.

To improve delivery-failure detection:

- Monitor Alertmanager notification failure metrics and processing latency.
- Monitor webhook endpoints, queues, and provider rate limits.
- Run periodic synthetic alerts through a production-like path targeting a test receiver.
- Configure an independent alert when Alertmanager, integrations, or providers become unavailable.
- Consider a backup channel independent of the same DNS, credentials, or network path if criticality warrants it.

Do not assume configuring two receivers in a single notification automatically provides confirmed failover. Parallel delivery can create duplicate pages; delivery retries also do not prove a human received the message. Your design must explicitly state which component handles retries, deduplication, and escalation.

## 8. Preserve Deduplication During Escalation

An alert can be re-sent due to retries, repeat intervals, route changes, or escalation. If each send creates a new incident, responders and fallback teams receive multiple records for the same issue.

Use a stable event/incident key based on incident-identifying dimensions, such as:

```text
alertname + service + environment + region
```

The actual key must fit how the service distinguishes incidents. Do not include `pod`, timestamps, or fluctuating metric values if the goal is one service-level incident. Conversely, if two regions can fail independently and require separate handling, keep `region` in the key.

When escalating to secondary or central operations, update the assignee on the same incident rather than opening a new incident if the paging platform supports it. Notifications across tiers should carry the same incident ID, status, and dashboard/runbook links so teams collaborate on a single source of truth.

When an incident resolves, sync the resolved state back to the paging platform and Alertmanager per integration behavior. Never let a fallback keep paging responders after an outage ends simply because the resolved state was not propagated to the escalation engine.

## 9. Set Timeouts by Severity and Service Objectives

Timeouts must be short enough to protect SLOs while still practical for responders to receive and acknowledge. Illustrative example:

| Level | Initial channel | Illustrative ack target | If unacknowledged |
| --- | --- | ---: | --- |
| `critical` | Primary on-call pager | 5 minutes | Secondary, then central operations/incident commander |
| `high` | Pager or direct in-shift notification | 15 minutes | Secondary or service owner per policy |
| `warning` | Team ticket/chat | Per business-hours handling SLA | Remind ticket or escalate owner; do not auto-page without impact |
| `info` | Event/dashboard | No ack required | Store for reference |

These values are examples only. Calculate backwards from committed detection and response times, delivery latency, impact severity, and responder availability. If an SLO can breach in 8 minutes, a 10-minute ack timeout for critical alerts is too long.

Do not apply the same timeout to every service. A live transaction service and an overnight reporting batch job can have very different schedules, deadlines, and impact profiles.

## 10. When the Recipient Acknowledges Without Making Progress

Acknowledgement prevents "nobody answered" escalation, but it does not guarantee the outage is being mitigated. For critical incidents, enforce separate progress rules:

- The person who acknowledges must become incident owner or explicitly designate who is coordinating.
- The incident needs a status, severity, blast radius, and next action.
- If no update or action occurs within a set window, the system can notify the incident commander or service owner.
- If the incident exceeds their authority or domain expertise, the recipient must hand off responsibility cleanly.

Do not infinitely re-page the same person merely because the alert is still firing. Separate acknowledgement time, mitigation-start time, and recovery time. Each target has its own accountable role and escalation criteria.

## 11. Test the Entire Escalation Path

Testing routing alone only confirms which route an alert matches. To prove the fallback works, test delivery, acknowledgement, and escalation end to end:

1. **Primary on call:** a critical alert routes to the right team and primary receives the page.
2. **Primary acknowledges on time:** escalation stops, the incident keeps the same ID, and the recipient is logged.
3. **Primary fails to acknowledge:** secondary receives the page right after the timeout.
4. **No active responder:** the system detects an empty schedule and routes immediately to central operations.
5. **Secondary fails to acknowledge:** central operations or incident commander is paged in order.
6. **Wrong team label:** alert goes to default receiver and is flagged as a routing error.
7. **Webhook/provider failure:** delivery retries or backup channel activates; delivery errors are not confused with no-ack.
8. **Repeated alerts:** repeat sends deduplicate into the same incident.
9. **Alert resolves mid-escalation:** escalation stops or incident updates to resolved per policy.
10. **Acknowledged with no progress:** progress escalation notifies the right role without spawning duplicate incidents.
11. **After-hours and holidays:** override schedules and timezones apply accurately.
12. **Fallback unavailable:** an independent alert or secondary coordination path prevents lost pages.

Tests must use test receivers and test contact targets. Do not send test pages to responders' production devices without an agreed window and recipient.

## 12. Measure the Health of Routing and Escalation

A routing system must monitor itself. Track at minimum:

- Percentage of alerts routed to the right receiver.
- Number of alerts entering the default/fallback route and root causes.
- Count of empty on-call schedules by team and timestamp.
- Percentage of pages acknowledged within target.
- Time from delivery to acknowledgement and from acknowledgement to first action.
- Escalation counts to secondary, central operations, and incident commander.
- Webhook/provider delivery failure rates, retries, and notification delays.
- Number of duplicate incidents caused by wrong event keys or deduplication.
- Number of critical alerts failing to reach an actionable responder.

Review these metrics by team and service. If a team frequently misses acknowledgements, examine their on-call schedule, page volume, payload quality, or device reachability. If fallbacks constantly receive unowned alerts, fix the service catalog/labels/routes instead of treating central operations as the permanent handler for every incident.

## 13. Combined Example: Checkout Has No Active Primary Responder

Suppose `CheckoutHighErrorRate` fires in production with `team=payments` and `severity=critical`. Alertmanager routes it to `payments-oncall-integration`. The paging platform checks the schedule and finds a primary responder assigned.

1. The platform pages primary and records delivery status.
2. If primary acknowledges within 5 minutes, escalation stops; the incident is assigned to primary with dashboard, query, and runbook links.
3. If unacknowledged, the platform pages secondary while preserving the same incident ID.
4. If secondary also fails to acknowledge, central operations is paged to coordinate; an incident commander may be appointed.
5. If there was no active on-call from the start, the platform routes straight to central operations instead of waiting for a timeout.
6. If the webhook to the paging platform fails, Alertmanager/integration retries per policy and the backup delivery path raises an independent failure signal. Do not assume primary was paged.
7. Once someone claims responsibility, they confirm scope, follow the runbook, and update the incident. If there is no progress within a separate deadline, the incident commander is notified.
8. Once SLIs recover and the alert resolves, state syncs to stop repeats and escalations.

This design has three layers of protection: team-accurate routing, schedule- and acknowledgement-based escalation, and independent monitoring for the delivery path. No single layer replaces the other two.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Single team receiver only | Alerts stall in an unstaffed group | Add escalation policies and central fallback |
| Assuming Alertmanager detects no-ack | Nobody else gets called when primary is silent | Use a paging/incident platform with ack timers |
| Using default route as no-ack escalation | Alerts matching a child route never return to root receiver | Configure escalation inside the paging system |
| Using `continue: true` to fake fallback | Same alert hits multiple receivers in parallel, creating duplicate pages | Use stateful sequential escalation |
| Treating webhook HTTP success as human receipt | Integration ingested event, yet no one acknowledged | Track delivery and acknowledgement separately |
| No monitored default receiver | Alerts missing labels or for new routes get dropped | Route root to central operations and alert on route misses |
| Fallback uses the same failing channel | A notification outage breaks both primary and backup | Choose an independent backup channel when needed |
| Spawning a new incident on each escalation | Multiple groups work the same outage in separate tickets | Keep incident/event key stable and update assignee |
| Treating ack as resolved | Outage makes no progress while escalation stops forever | Add progress timers and dedicated coordination roles |

## 15. Principles to Remember

- Distinguish route selection, delivery, acknowledgement, escalation, and response.
- Alertmanager routes to receivers; on-call schedules and no-ack escalation require a paging/incident platform or stateful coordinator.
- Maintain a monitored default receiver to handle alerts with missing labels or no matching route.
- When no active on-call exists, go straight to fallback; when someone is assigned but does not acknowledge, escalate by timeout.
- Separate delivery errors from no-ack; webhook HTTP success does not prove an engineer received the page.
- Use sequential escalation, stable incident IDs, and deduplication to prevent duplicate pages/tickets.
- Acknowledgement only confirms intake; track progress and time-to-mitigation separately.
- Set timeouts according to severity, SLOs, and remaining intervention time.
- Test empty schedules, no-ack, delivery failures, route misses, after-hours, resolved states, and fallback failures.
- Measure the health of routing and escalation itself to catch alerts failing to reach someone who can act.
