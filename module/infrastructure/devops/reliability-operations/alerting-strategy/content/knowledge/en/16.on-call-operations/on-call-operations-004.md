# Defining Acknowledgment Targets and Escalation Timers

A page only helps if someone takes ownership early enough to limit impact. If notifications are sent yet nobody acknowledges them, an incident can keep degrading the system while monitoring logs report "delivery succeeded." On-call procedures must therefore define acknowledgment targets, when the clock starts, who is paged at each tier, escalation conditions, and what happens when delivery fails.

In DEVOPS_ALERTING_STRATEGY, acknowledgment and escalation timers must align with user impact, urgency, SLOs, and the on-call team's operational capacity. A sound policy distinguishes taking ownership from starting investigation and recovery; defines explicit targets by tier; automatically escalates to backup responders upon timeout; and records event history to evaluate the reliability of the entire alerting pipeline.

## 1. Distinguishing Incident Response Timestamps

Do not use a single clock to describe the entire response lifecycle. Each timestamp measures something distinct:

| Timestamp | Meaning | Used to Measure |
|---|---|---|
| `alert_fired_at` | Alert rule transitioned to firing | When the system detected the alert condition |
| `page_created_at` | On-call platform created a page/incident requiring human attention | Start point of the acknowledgment policy in the on-call system |
| `send_attempt_at` | Sender began dispatching a notification over a channel | Processing latency in the notification pipeline |
| `provider_accepted_at` | Provider accepted the request per API contract | Receiver/provider response latency |
| `delivered_at` | Evidence that notification reached the target endpoint | Delivery latency if the channel supports receipts |
| `acknowledged_at` | An on-call responder confirmed ownership | Acknowledgment latency (MTTA under the chosen definition) |
| `action_started_at` | Responder began investigating or mitigating | Time from page/ACK to first action |
| `mitigated_at` | Impact reduced or workaround applied | Mitigation time |
| `resolved_at` | Alert condition or impact verified recovered | Recovery time per policy definition |

Acknowledgment time should be measured from a stable point in the on-call system—typically page/incident creation or initial dispatch under an agreed contract. Never use `provider_accepted_at` as the moment a responder accepted responsibility. If you only run Alertmanager without an on-call platform, define a proxy baseline explicitly and document its measurement limits.

These timestamps separate distinct failure modes: slow alert firing, slow notification dispatch, provider acceptance without device delivery, late responder acknowledgment, or acknowledged pages where work has not started. Record them separately in the incident timeline.

## 2. What Is Acknowledgment and When Is It Valid?

Acknowledgment (ACK) is the action by which an on-call responder confirms ownership of a page or incident. An ACK signals that someone has claimed the work and instructs the system to stop or adjust escalation per policy.

A valid ACK should record:

- An authenticated individual actor, not a shared account.
- The specific incident or page ID being acknowledged.
- A UTC timestamp of the action.
- The resulting state, such as `acknowledged` or `assigned_to_responder`.
- The next responsible person or team, plus a brief note if needed.
- Queryable event history rather than merely overwriting a single current-status field.

ACK does not mean the service has recovered, the root cause is known, or mitigation is complete. A responder may acknowledge to signal "I have this" and begin investigating immediately afterward. If your organization measures the gap between claiming and acting, record `action_started_at` or an `investigating` state separately.

An automated bot or webhook action counts as an ACK only if policy permits it and the bot genuinely assumes remediation ownership under a defined workflow. An HTTP 200 response from a provider, ticket creation, or a message-delivered receipt is not a human responder ACK.

## 3. Defining the Acknowledgment Clock

Policy must state clearly when the clock starts, stops, and under what conditions it pauses or does not reset:

**Starts:** when the on-call platform creates the page or dispatches the first notification to the active schedule. If a page is created but fails to send due to a provider error, the ACK clock keeps running; delivery failures must trigger an independent fallback path.

**Stops:** when an authorized responder acknowledges the specific incident and the system logs both actor and timestamp. On duplicate ACKs, only the first valid transition stops the clock; duplicate events can still be logged for audit.

**Does NOT stop on:** provider acceptance, email relay acceptance, chat message creation, device push delivery without ACK, a user reading the message, or the alert condition resolving on its own. None of these prove a responder took accountability.

**Does NOT reset on:** notification retries, sending to a secondary channel, or a new alert instance grouping into the same incident. Repeated notifications must not reset the timer indefinitely and stall escalation.

If a page closes because the alert resolved before anyone acknowledged, log it as `resolved_without_ack` or equivalent. Never count that as a successful ACK; reporting must distinguish self-recovering events from responder-claimed incidents.

## 4. Setting Acknowledgment Targets by Urgency and Impact

No single timeout fits every service. Derive urgency from blast radius, error budget burn rate, likelihood of spread, time remaining before business deadlines, and workaround availability.

The table below provides a starting example for a 24/7 rotation; service owners and on-call leads must approve targets before adoption:

| Response Tier | Typical Scenario | Example ACK Target | Post-ACK Action |
|---|---|---|---|
| P1 / Immediate | Core user journey down broadly, data-loss risk, or very high burn rate | 5 minutes | Start investigation/mitigation immediately; pull in incident commander as needed |
| P2 / High | Major region or cohort severely degraded, risking near-term SLO breach | 10 minutes | Verify scope, apply workaround, or escalate to dependent team |
| P3 / Normal | Limited impact, workaround exists, short delay tolerable | 30 minutes on shift or business hours | Claim ticket, schedule investigation |
| P4 / Low | Early warning or future risk without current user impact | No page; ticket with SLA | Monitor trend and handle in backlog |

Thresholds like 5/10/30 minutes are examples, not universal standards. If customer SLAs demand faster response, service policy must match those commitments. If a team cannot realistically meet a target, fix staffing, routing, or paging criteria—do not publish an aspirational SLA the team cannot sustain.

## 5. Separating ACK Time from Action-Start Time

Teams can learn to click ACK quickly without actually starting work for many minutes. Conversely, an engineer may jump straight into debugging in the incident channel and forget to click ACK. Track both milestones to see the real picture.

Example policy:

- P1: ACK within 5 minutes; transition to `investigating` or log first action within the next 5 minutes.
- P2: ACK within 10 minutes; confirm scope and initial investigation step within the next 15 minutes.
- P3: ACK within 30 business minutes; claim ticket and post plan/ETA per team workflow.

Post-ACK targets are separate operational goals. Do not automatically escalate to management solely because `action_started_at` is missing if the responder already noted they are awaiting a dependency or coordinating. Define intermediate states like `investigating`, `waiting_for_dependency`, and `mitigating`, and require a reason and ETA when blocked.

## 6. Designing Escalation Tiers

Escalation transfers notifications or accountability to another person or team when an ACK is missed or when the incident exceeds the current tier's scope. A typical escalation chain has these tiers:

1. **Primary on-call:** the service's primary responder receiving the initial page.
2. **Secondary on-call:** backup responder paged if primary misses ACK or cannot handle the issue.
3. **Service owner / technical lead:** engaged for architectural decisions, rollbacks, config changes, or cross-team dependency coordination.
4. **Incident commander / operations lead:** coordinates broad outages, assigns roles, and drives cross-team communication.
5. **Management / business escalation:** engaged only when impact, compliance obligations, or business decisions demand it—not as a routine step for every page.

Every tier must have named recipients, contact channels, schedules, trigger conditions, and expected actions. "Escalate to team" without a concrete schedule or endpoint is not a testable escalation path.

### Escalation Due to Missed ACK

When a page is created and nobody claims it within the target window:

- P1: page primary; if unacknowledged after 5 minutes, page secondary and notify the incident commander per policy.
- P2: page primary; if unacknowledged after 10 minutes, page secondary or service lead.
- P3: if unclaimed within business-hour targets, route to a backup queue/owner and notify team lead.

Timers and targets must align with schedules. If the primary is marked unavailable or the schedule has a gap, skip straight to the secondary instead of waiting out the primary's full timeout.

### Escalation Due to Rising Severity

Do not wait for an ACK timer to expire if impact escalates abruptly. For example, an initial P2 alert may become P1 if multiple regions lose payment capability or error budget burn spikes past critical thresholds. When severity/urgency increases, page required roles immediately and log the reason for upgrading. Escalation timers for the new tier must be clearly defined so an earlier P2 ACK does not suppress P1 escalation when scope changes materially.

## 7. Escalation Timing and Action Matrix

Reference matrix:

| Tier | Initial Dispatch | If Unacknowledged | If Still Unacknowledged | If Acknowledged with No Progress |
|---|---|---|---|---|
| P1 | Primary on-call immediately | After 5 min: secondary + incident commander | After next 5 min: operations lead/manager per policy | After action-start target: request status update and dependency help |
| P2 | Primary on-call immediately | After 10 min: secondary or service lead | After next 10 min: incident commander if scope grows | Review workaround, ETA, and SLO breach risk |
| P3 | Owner ticket/queue | After 30 business min unclaimed: backup queue | Overdue: team lead | Upgrade to incident/page if impact or urgency rises |
| P4 | Backlog or periodic report | Per backlog SLA | Overdue: review priority | Upgrade when new evidence shows user impact |

These timings are illustrative. Avoid escalating through too many tiers within a few minutes if recipients cannot physically react faster. Each escalation step must add capability, authority, or coordination capacity; merely blasting the same page to more people is fan-out, not useful escalation.

## 8. Configuring Escalation in an On-Call Platform

Prometheus and Alertmanager detect, group, route, and send notifications. They do not natively provide full human acknowledgment state machines and ACK-driven escalation. ACK targets, rosters, escalations, and incident states belong in an on-call platform or integrated workflow engine.

Conceptual policy representation (not vendor-specific syntax):

```yaml
policy_name: checkout-production
timezone: UTC
levels:
  - urgency: immediate
    acknowledge_within: 5m
    targets:
      - primary_on_call
    on_timeout:
      - notify: secondary_on_call
      - notify: incident_commander
    action_start_target: 5m

  - urgency: high
    acknowledge_within: 10m
    targets:
      - primary_on_call
    on_timeout:
      - notify: secondary_on_call
      - notify: service_owner
    action_start_target: 15m

  - urgency: normal
    acknowledge_within: 30m
    targets:
      - service_queue
    on_timeout:
      - notify: team_lead
    business_hours_only: true
```

This configuration illustrates policy structure; exact field names, duration formats, and time zone handling depend on your on-call platform. Translate it into your tool's native format and verify with test incidents before enabling in production.

Alertmanager routes can classify receivers by severity or urgency:

```yaml
route:
  receiver: operations-ticket
  group_by: [alertname, service, environment, urgency]
  routes:
    - matchers:
        - urgency="immediate"
      receiver: oncall-primary
    - matchers:
        - urgency="high"
      receiver: oncall-primary
    - matchers:
        - urgency="normal"
      receiver: operations-ticket
```

These receivers should point to integrations that create tracked pages/incidents and return stable identifiers. Moving from primary to secondary is driven by ACK state inside the on-call platform; never simulate escalation simply by firing the same webhook at multiple people without ownership tracking.

## 9. On-Call Schedules, Time Zones, and Holidays

Acknowledgment targets only work if the system knows who is on duty when the page is created. Rosters require primary, secondary, shift start/end times, time zones, service scope, and overrides for leave or swaps.

Rules to establish:

- Store timestamps in a standard time zone, typically UTC; render in the schedule's or recipient's local time zone.
- Handle daylight saving time properly for DST-observing regions so transitions never create coverage gaps or duplicate primaries.
- Define shift handoff times and ownership rules for open incidents.
- Maintain shift-swap approval workflows; keep contact numbers and fallback channels current.
- Define backup recipients when both primary and secondary are on leave, offline, or unable to acknowledge.
- Never apply "business hours" delays to P1 pages requiring 24/7 response; P3/P4 tickets may follow business hours.

If a schedule returns no active responder, treat it as a routing/coverage error and fall back to a designated catch-all path immediately. Never leave a page sitting unrouted in a queue indefinitely.

## 10. Handling Delivery Failures Separately from No-ACK

These are two distinct failure modes:

**Delivery failure:** the sender cannot transmit or the provider rejects the request. Do not wait for the ACK timeout before acting. Retry per policy, enforce idempotency, switch to a backup channel, and alert the notification platform owners.

**No-ACK:** the notification was sent or accepted by the provider per contract, yet no responder acknowledged within the target window. Escalate along the roster/on-call policy.

If delivery status is `unknown` due to a timeout, query the provider with the request ID or idempotency key before retrying so duplicate pages/incidents are avoided. However, status polling must not unduly delay P1 fallback channels.

Never treat HTTP 2xx or a message ID as an ACK. Never treat a delivery receipt as proof a responder claimed ownership. Track delivery latency and acknowledgment latency separately.

## 11. Handoffs When Shifts Change

An acknowledged page must never revert to unowned when a shift ends. The outgoing responder must explicitly hand off accountability to the incoming responder:

- Which incidents remain open and their current urgency.
- Current owner, secondary, and incident commander.
- SLI/SLO status, impact scope, and latest trajectory.
- Actions taken, results, and active hypotheses.
- Next steps, deadlines, escalation conditions, and pending dependencies.
- Active silences, maintenance windows, or routing overrides.

The incoming responder must confirm acceptance. Log `handoff_at`, `from_actor`, `to_actor`, and `accepted_at`. If nobody accepts the handoff, policy escalation must route to the secondary or team lead. Never close an incident simply because the responder's shift ended.

## 12. Example P1 Timeline and Timing Calculations

Suppose production `checkout` experiences a P1 outage with a 5-minute ACK target:

```text
10:00:00  Alert transitions to firing
10:00:02  On-call platform creates page INC-8421
10:00:03  Notification dispatched to primary
10:00:05  Provider accepts request
10:01:00  Device delivery receipt recorded
10:05:02  5-minute ACK target expires (measured from page_created_at)
10:05:03  Platform pages secondary and incident commander
10:06:10  Secondary acknowledges incident
10:06:40  Secondary begins investigation
10:09:00  Primary confirms inability to respond and hands over
10:18:00  Rollback completes; SLI begins recovering
10:23:00  Alert resolves
```

From this timeline:

- Provider acceptance latency = 3 seconds from send attempt (10:00:03 -> 10:00:05).
- Delivery latency = 56 seconds from provider acceptance if the receipt accurately reflects device delivery.
- ACK latency = 6 minutes 8 seconds from page creation to secondary's ACK (10:00:02 -> 10:06:10).
- The 5-minute ACK target was missed because the primary did not ACK before 10:05:02; escalation fired on schedule.
- Action-start latency from page creation to first action = 6 minutes 38 seconds.

Do not measure ACK latency from `alert_fired_at` if policy defines the target starting at `page_created_at`. You may report `detection-to-ACK` separately to measure end-to-end delay, provided it has a distinct metric name and consistent definition.

## 13. Edge Cases to Define in Advance

### Responder Acknowledges Then Goes Offline

If a responder ACKs and then becomes unable to continue, they must reassign the incident to the secondary or backup and record why. If presence checks detect the owner is offline, policy may trigger reassignment automatically. Never treat an old ACK as proof an incident still has an active owner.

### Concurrent Acknowledgments

When multiple responders ACK almost simultaneously, the system must designate one primary owner and record the others as participants. Never let a second ACK overwrite ownership silently without audit history. Team-wide ACKs are acceptable only if a follow-up step assigns a single accountable owner.

### Multi-Alert Grouped Incidents

One incident may contain multiple alert instances. Acknowledging the incident can pause escalation for the group when all alerts stem from the same issue and the owner covers all of them. If a newly grouped alert belongs to a different scope or team, split the incident or escalate separately; never let an earlier ACK mask an independent outage.

### Alert Resolves Before ACK

Log `resolved_without_ack`, preserve the timeline, and distinguish it from handled pages. If impact was significant or transactions remain backlogged, require human verification and follow-up even after metrics recover.

### Severity Increases After ACK

Send an immediate update to the current owner and page additional required roles. An earlier ACK does not exempt an incident from escalating when impact intensifies. Record the upgrade reason, timestamp, and decision-maker.

## 14. Common Design Mistakes in ACK and Escalation Timers

- **Undefined clock start:** teams measure ACK inconsistently from alert firing, provider acceptance, or incident creation, making metrics incomparable.
- **Equating delivery with ACK:** provider returns 2xx while nobody takes ownership; escalation stops prematurely.
- **Unrealistic targets:** setting a 2-minute ACK target without matching roster coverage or fast delivery channels.
- **Identical timeouts for all urgencies:** slowing down P1 pages or creating needless stress on P3 tickets.
- **Retries resetting the ACK timer:** repeated notifications defer escalation indefinitely.
- **No secondary responder:** when primary is unreachable, the incident is dropped.
- **Escalation re-paging the same person:** adds noise without adding capability.
- **Failing to separate no-ACK from delivery failure:** waiting out an ACK timeout when the notification never reached the provider.
- **Not tracking action-start:** fast ACKs look healthy on paper even when investigation stalls.
- **Automated bot ACKs with no owner:** bots or integrations stop escalation while nobody is accountable.
- **Shift end dropping ownership:** open incidents lose owners at shift change.
- **Closing incidents on alert resolve:** remaining backlog and residual impact get ignored.

## 15. Testing ACK and Escalation Policies

Test end-to-end from alert rule to human recipient and verify actual timestamps:

1. **On-time ACK:** page primary and acknowledge before target; confirm escalation stops and actor/timestamp are logged.
2. **Missed ACK:** leave primary unacknowledged; confirm secondary is paged on time and repeat notifications do not reset the clock.
3. **Missing primary in roster:** confirm fallback activates or a coverage error fires immediately without waiting out an empty timeout.
4. **Delivery failure:** simulate provider rejection or timeout; confirm retry/fallback triggers independently of the no-ACK timer.
5. **Provider accepted without ACK:** confirm the platform never treats `accepted` as `acknowledged`.
6. **ACK without action:** confirm action-start targets are tracked and status-update/escalation prompts work.
7. **Severity upgrade:** elevate P2 to P1; confirm required roles are paged immediately and history logs the change.
8. **Resolved before ACK:** confirm `resolved_without_ack` state and verify reports do not misclassify it as on-time ACK.
9. **Concurrent ACKs:** confirm single primary owner, participant recording, and intact audit logs.
10. **Shift change:** hand off an open incident; confirm incoming responder accepts and ownership never lapses.
11. **Time zones / DST:** test schedules across midnight, time zone boundaries, and DST transitions if applicable.
12. **Grouped incident:** ACK a multi-alert incident; confirm independent alerts are not hidden.
13. **Escalation storm:** fire multiple pages simultaneously; verify grouping, rate limiting, and P1 prioritization still hold.
14. **Backup channel:** break primary channel; verify fallback reaches the right responder without creating duplicate incidents.

After drills, measure on-time ACK rate by urgency, p50/p90/p95 acknowledgment latency, action-start latency, escalation rate, delivery failure rate, unowned pages, and incidents resolved without ACK. Break metrics down by service, shift, region, and channel to locate bottlenecks. Do not optimize ACK time alone; verify escalations actually connect incidents to responders capable of acting.

## 16. Acknowledgment and Escalation Policy Template

Use this template for service owners, SREs, and on-call leads to align before configuring tools:

```text
Service / user journey:
SLI/SLO and severity/urgency classification criteria:
P1/P2/P3/P4 levels and trigger conditions:
ACK clock start point:
ACK clock stop point:
ACK target per tier:
Post-ACK action-start target:
Primary on-call and schedule:
Secondary on-call and schedule:
Service owner / technical lead:
Incident commander / operations escalation:
Wait duration per tier:
Conditions for severity upgrade and immediate escalation:
Delivery failure handling and backup channels:
Retry, idempotency, and non-reset ACK timer rules:
Handling resolved_without_ack:
Shift handoff workflow:
Time zones, business hours, and holidays:
Dashboards, audit events, and tracked metrics:
Runbooks and initial actions:
Test scenarios, approver, and review date:
```

Before promoting a policy to production, confirm clock start/stop points are consistently defined; ACK targets match urgency and roster capacity; delivery failures have an independent fallback path; missed ACKs escalate to someone capable of acting; ACK is never confused with recovery; and open incidents retain clear ownership across escalations, shift changes, and severity changes. When every milestone is recorded and tested, operations teams know whether pages are claimed on time, who is accountable, and when to bring in the next tier of support.
