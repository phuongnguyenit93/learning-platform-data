# Setting Up Escalation Chains When Unacknowledged

A page alert is only valuable when someone takes responsibility for handling it. A notification delivered to a phone or app does not prove the on-call engineer saw it and accepted ownership. If the primary is asleep, disconnected, unexpectedly on leave, or unresponsive, the incident can continue impacting users while the alert stays firing. Therefore, an on-call system needs an **escalation chain** with clear time limits and predefined next recipients.

In **DEVOPS_ALERTING_STRATEGY**, escalation connects alert routing with on-call schedules, notification channels, acknowledgement, and incident response procedures. The goal is to ensure high-urgency alerts are confirmed by a responsible person within a defined window; if unacknowledged, the system forwards to the next person or role. This chain requires an owner, backup schedules, stop conditions, receiver failure handling, and periodic testing.

## Learning Objectives

After this lesson, you can:

1. Distinguish notification delivery, acknowledgement, ownership, and resolution.
2. Design primary, secondary, and escalation target chains when unacknowledged.
3. Choose notification channels based on severity, urgency, and responder reachability.
4. Set acknowledgement and escalation timeouts based on user impact and response targets.
5. Differentiate Alertmanager's responsibilities from those of the on-call/incident management platform.
6. Handle on-call schedules, shift swaps, leave, receiver failures, repeated alerts, and incident handovers.
7. Test end-to-end from alert firing to acknowledgement or successful escalation.

## 1. Distinguish Notification Delivery, Acknowledgement, and Resolution

Three states are often confused but carry different meanings:

| Concept | Meaning | What It Does Not Prove |
|---|---|---|
| **Delivery** | The notification system sent or the provider accepted the message | That the responder read, understood, or took ownership |
| **Acknowledgement (ack)** | An on-call responder explicitly confirms they take responsibility | That the incident is fixed or the alert has resolved |
| **Resolution** | The alert condition cleared or the incident closed per procedure | That a responder acked earlier, unless recorded separately |

For example, a webhook returning HTTP 200 only means the endpoint received the request. A push notification marked delivered does not guarantee the engineer opened the app. A page is only considered acknowledged when the on-call platform records an ack action by an authorized user or role.

Ack typically halts automatic escalation for that incident, but it does not clear the alert or fix the service. The person who acked must still investigate, update the incident, and monitor until handover or completion. When metrics return to normal, Prometheus/Alertmanager may send a resolved status; that is a distinct event from ack.

## 2. How Does an Escalation Chain Work?

A basic chain might consist of:

1. **Primary on-call:** The primary responder who receives the first page and has a deadline to confirm.
2. **Secondary/backup on-call:** Receives the page if primary does not ack before the deadline.
3. **Team lead or service owner:** Escalated to if neither primary nor backup claims ownership, or if the incident requires higher authority.
4. **Incident commander / central on-call:** Coordinates when impact is widespread, ownership is unclear, or multi-team coordination is needed.

Illustrative timeline for a critical production page:

| Milestone | Action | Recipient |
|---|---|---|
| T+0 | Create incident and send first page | Primary on-call |
| T+5 min | If unacked, send next page | Secondary on-call |
| T+10 min | If still unacked, escalate | Team lead or service owner |
| T+15 min | If still unclaimed, notify central on-call/incident commander | Coordinating role |

These milestones are not universal standards. Choose timings based on impact severity, error budget burn rate, tolerable user impact duration, and response commitments. A widespread payment outage may demand shorter timeouts than minor degradation in a low-priority feature.

An escalation chain must specify who receives each step, which channel is used, from which event the timer starts, and what happens if the next recipient also fails to respond. A static list of individuals not tied to an active on-call schedule quickly becomes outdated.

## 3. Alertmanager and On-Call Platforms Have Different Responsibilities

Alertmanager handles labels, routing, grouping, inhibition, silences, and notification timing. Parameters such as `group_wait`, `group_interval`, and `repeat_interval` control when notifications are grouped, updated, and repeated.

Alertmanager does not natively manage shift-based on-call schedules or full acknowledgement-aware escalation via `repeat_interval` alone. Logic like "if primary has not acked after 5 minutes, page secondary" belongs in an on-call or incident management platform. That platform manages responders, shift schedules, acks, escalation policies, incident state, and handovers.

A typical flow:

~~~mermaid
flowchart TD
    A[Prometheus evaluates alert rule] --> B[Alertmanager receives alert]
    B --> C[Route by service and severity]
    C --> D[Pager / on-call integration]
    D --> E[Create incident and page primary]
    E --> F{Acknowledged?}
    F -- Yes --> G[Primary takes ownership]
    F -- No --> H[Ack timeout expires]
    H --> I[Page secondary]
    I --> J{Acknowledged?}
    J -- Yes --> K[Secondary takes ownership]
    J -- No --> L[Escalate to team lead / incident commander]
    G --> M[Investigate, update, and mitigate]
    K --> M
    L --> M
    M --> N[Alert resolved / incident closed per policy]
~~~

Alertmanager sends events to the on-call platform; the on-call platform orchestrates acknowledgement and escalation. Check your organization's specific integration to see how firing, resolved, dedup keys, and callbacks map.

## 4. Choosing Notification Channels by Urgency

No single channel fits every alert type. Select channels based on response requirements and the probability the responder receives the message.

| Channel | Appropriate When | Limitations to Account For |
|---|---|---|
| **On-call app / push** | Primary page to active responder, with in-app ack | Depends on device, data connectivity, notification permissions, and app config |
| **Voice call** | Attention needed when push is unacked or incident is severe | Can be blocked, sent to voicemail, or disruptive if severity is misconfigured |
| **SMS** | Fallback when app or mobile data is unavailable | Can be delayed, length-limited, and hard to convey rich context |
| **Chat channel** | Team coordination, timeline sharing, and incident updates | Messages scroll away; not valid proof of ack without confirmation integration |
| **Email** | Tickets, reports, and alerts not needing immediate response | Unsuitable as sole paging channel |
| **Ticket / work queue** | Tracked work with an owner and SLA | Does not replace paging when immediate response is needed |

For `page`, on-call apps or voice calls with acknowledgement are typically used; SMS may supplement per policy. For `ticket` or `warning`, ticket/email/chat may fit better. Do not blast every alert across every channel simultaneously without reason: uncontrolled fan-out causes responder fatigue and confusion over where to confirm.

## 5. Designing Policy by Severity

Severity should reflect user impact and required response time, not whether the on-call engineer happens to be free.

| Severity | Impact Example | Suggested Channel and Response |
|---|---|---|
| `page` / critical | Rapid SLO consumption, critical transactions failing broadly | Page primary immediately; short ack timeout; escalate to secondary and incident commander |
| `ticket` / high | Degradation needing prompt action without waking responders | Create ticket with owner and SLA; notify team during business hours |
| `warning` | Risk trend or capacity approaching threshold | Dashboard, chat, or ticket on review schedule |
| `info` | Operational event requiring no response | Logging or dashboard |

For example, a page when checkout error ratio crosses the fast-burn threshold needs immediate responder action. A disk capacity warning forecasting exhaustion in two weeks can generate a ticket. Do not attach multi-step escalation chains to `info`; that dilutes emergency channels.

## 6. Defining Acknowledgement Timeouts

Ack timeouts must be measured from a verifiable milestone—typically when the on-call platform creates the incident or sends the page under the integration contract. Define clearly whether the timer starts at incident creation, first send attempt, or provider request acceptance.

When choosing timeouts, consider:

- **User impact:** Are errors blocking users from completing journeys or just an early signal?
- **Degradation rate:** Will the error budget exhaust in minutes or hours?
- **Urgency:** Does the page need an owner within minutes or can it wait for business hours?
- **Reachability:** Does the responder have enough time to open the alert, review context, and confirm?
- **Channel reliability:** Push, voice, and SMS have different delivery latencies.
- **Coordination capacity:** If primary is unavailable, is the secondary actually ready to pick up?

Do not set timeouts so short that the system pages multiple people before primary has a chance to respond. Nor set them so long that severe incidents go unnoticed. Measure actual acknowledgement times and review against incident data.

A policy should specify:

- Ack timeout per severity.
- Retry count or wait time before switching channels.
- When to escalate to secondary.
- When to escalate to manager or incident commander.
- Behavior when a recipient taps "decline" or reassigns.
- Behavior when the incident resolves before timeout expires.

## 7. On-Call Schedules and Recipient Availability

Escalation only works if the system picks the right person at the right time. Schedules must cover time zones, weekends, holidays, and shift swaps.

A solid on-call schedule needs:

- **Clear primary and secondary:** Every shift has a primary and backup responder.
- **Handover:** Incoming shift knows open incidents, firing alerts, and pending actions.
- **Time-bounded overrides:** Leave or shift swaps have explicit start/end times and confirmed replacements.
- **Off-hours fallback:** Someone receives alerts if the primary schedule has a gap or no eligible responder.
- **Access permissions:** Responders can open dashboards, runbooks, logs, and coordination tools.
- **Contact verification:** Phone numbers, push tokens, and accounts are verified periodically.

Never hard-code individual names into Alertmanager routes. Routes should target a service/team or integration key; the on-call platform resolves the active responder from the schedule. That allows schedule updates without editing and reloading routing config on every swap.

## 8. Example Route from Alertmanager to an On-Call Platform

The following example illustrates a route sending pages for the checkout service to an on-call platform receiver. Escalation schedules and acknowledgement timers are configured inside the on-call platform according to team policy.

~~~yaml
route:
  receiver: central-triage
  group_by: ["alertname", "service", "environment"]
  group_wait: 30s
  group_interval: 5m
  repeat_interval: 4h
  routes:
    - matchers:
        - service="checkout"
        - severity="page"
      receiver: checkout-oncall

receivers:
  - name: central-triage
    # Configure ticket/chat receiver per your actual environment.

  - name: checkout-oncall
    pagerduty_configs:
      - routing_key: "<ONCALL_INTEGRATION_ROUTING_KEY>"
        severity: critical
        description: "{{ .CommonAnnotations.summary }}"
        details:
          service: "{{ .CommonLabels.service }}"
          environment: "{{ .CommonLabels.environment }}"
          alert_group: "{{ .GroupKey }}"
          runbook: "{{ .CommonAnnotations.runbook_url }}"
        send_resolved: true
~~~

This is an illustrative integration example. Receiver names, routing keys, and templates must be replaced with production config; never commit real secrets to rule files or code repositories. Escalation policies like "5 minutes primary, next 5 minutes secondary" are not created by this YAML snippet; they must be configured in the on-call platform, which holds schedules and acknowledgement state.

Verify your Alertmanager version and receiver integration to confirm the exact config schema. Some platforms use event orchestration or custom webhooks; in those cases keep the same principle: send alerts with a stable dedup key to the system managing ack and escalation.

## 9. States and Actions in the Escalation Lifecycle

An incident may pass through the following states:

| State | Meaning | Action |
|---|---|---|
| `triggered` | Alert qualifies to create an incident | Create incident and page primary |
| `notified` | Provider sent or accepted notification | Monitor ack timer |
| `acknowledged` | Someone took ownership | Stop escalation per policy; continue handling |
| `declined` / `reassigned` | Recipient cannot handle or transferred to someone else | Page next person and log reason |
| `escalated` | Ack timeout expired or escalation trigger met | Notify secondary/manager/incident commander |
| `resolved` | Alert condition cleared or incident closed per policy | Send resolved update and end relevant timers |

Exact state names depend on the platform. What matters is defining the corresponding behavior and events. If primary acks and later hands over to secondary, the system must record the new owner and ensure accountability is not dropped.

Do not automatically treat alert resolution as proof the incident is fully handled if procedure requires post-incident follow-up. Conversely, when an alert resolves before anyone acks, the platform needs a policy to cancel pending pages/escalations so responders are not woken up for an ended incident.

## 10. When Does Escalation Stop and When Does It Continue?

A policy should define clear stop conditions:

- **Valid acknowledgement:** Stop automatic escalation; keep the incident open until resolved or handed over.
- **Alert resolved before ack:** Cancel pending page steps per policy; log the resolved event.
- **Recipient declines:** Immediately route to the next responder instead of waiting out the timeout, if policy allows.
- **Incident reassigned:** Update owner and handover history; confirm the new owner receives it.
- **Incident commander takes over:** Stop individual escalation if the coordinating role assumed ownership, while keeping the service owner informed as needed.
- **Notification delivery failure:** Try fallback channel or receiver; never mark acknowledged merely because retries ran.

Ack is not a "close alert" button. The responder must continue updating status, mitigation actions, and clear handovers. If nobody acked and the alert self-resolved, log the duration and check whether a postmortem or follow-up is warranted.

## 11. Escalation When a Channel or Receiver Fails

A chain relying solely on push notifications can fail if a device loses network or app permissions are revoked. A chain relying solely on email cannot meet paging response times. Design fallbacks for both recipients and channels:

1. Send push to primary.
2. If unacked, call voice or send SMS per policy.
3. After timeout, page secondary via a verified on-call channel.
4. If the provider fails to deliver the notification, try a backup integration/endpoint and report the delivery failure via an independent channel.
5. If neither primary nor secondary responds, escalate to central on-call/incident commander.

Distinguish "unacknowledged" from "failed to deliver." The first is a human response issue; the second is a channel or integration failure. Both must be detected, but their fixes differ.

Do not use a failing channel as its own error-reporting path. For instance, if a chat webhook is broken, delivery failure alerts must not be sent solely to that same webhook.

## 12. Grouping, Deduplication, and Escalation Working Together

One incident can emit multiple alert instances—such as error rate, latency, and dependency timeouts firing together. Grouping and deduplication prevent spawning multiple incidents for the same issue, while escalation ensures the created incident gets an owner.

Principles:

- Use stable labels so the same alert retains a stable dedup identity.
- Group related alerts by service, environment, or cluster when handled by the same team.
- Keep alerts separate when they have different owners or actions.
- Use a stable dedup key in integrations to update the existing incident instead of opening a new incident on every resend.
- Ensure notification updates do not accidentally reset the ack timer.
- When a new alert increases severity or scope, the policy must define whether to re-page or escalate.

Not every repeated notification is a new page. A reminder, a new alert instance, and an update to an existing incident mean different things. Templates and integrations must preserve enough event type detail for the on-call platform to tell them apart.

## 13. Example Escalation Chain for Production Checkout

Suppose checkout SLO is fast-burning and the alert has severity `page`.

**Illustrative Policy:**

| Step | Person/Role | Channel | Condition |
|---|---|---|---|
| 1 | Primary Commerce On-call | Push, then voice if unacked | Immediately upon incident creation |
| 2 | Secondary Commerce On-call | Push + voice | Primary unacked after 5 minutes |
| 3 | Commerce Service Owner | Voice + incident update | Secondary unacked after next 5 minutes |
| 4 | Central Incident Commander | Page via central schedule | Unclaimed or widespread impact |

When primary acks, the platform stops steps 2–4 per policy and records primary as incident owner. If primary cannot handle it, they can reassign or summon secondary; the transfer requires confirmation by the new owner.

If the alert resolves before step 2 starts, pending pages are cancelled. If the alert remains firing after primary acks, do not keep paging secondary solely because the alert expression is still true; instead use reminders or severity/state-based escalation. This avoids confusing "no owner yet" with "owned and still mitigating."

## 14. Monitoring Escalation Effectiveness

To verify the escalation chain works, track these metrics:

- **Time to acknowledge (TTA):** Elapsed time from page/incident creation to valid acknowledgement.
- **Time to first human response:** Time until the first meaningful action, if recorded by the platform.
- **Escalation rate:** Percentage of incidents escalating to secondary or higher.
- **Unacknowledged rate:** Percentage of pages without ack within policy limits.
- **Delivery failure rate:** Percentage of push/voice/SMS/webhooks failing delivery.
- **False escalation rate:** Escalations triggered even though primary actually received it, due to ack errors or delayed recording.
- **Handover failure:** Incidents losing an owner or left unclaimed during shift changes.

Break metrics down by severity, service, time window, and channel. If many pages escalate during a particular time window, schedule coverage may be insufficient or push reliability poor. If primary often acks without taking action, review ack definitions, workload, and runbook quality.

Do not optimize TTA by encouraging responders to ack immediately without reading the alert. Ack must signify genuine acceptance of ownership. Response quality should be evaluated alongside mitigation time, impact, and handover quality.

## 15. Escalation Testing Scenarios

Test in a staging environment or test schedule with pre-informed participants:

1. **Primary acks on time:** Only primary gets paged; escalation stops.
2. **Primary does not ack:** Secondary receives page after exact timeout.
3. **Primary declines:** System escalates immediately per policy.
4. **Primary disconnected:** Verify fallback channels and secondary.
5. **Secondary also does not ack:** Team lead or central on-call receives page.
6. **Alert resolves before timeout:** Pending escalation steps are cancelled.
7. **Alert resolves after ack:** Incident updates to resolved per policy.
8. **Receiver returns error:** Delivery failure is logged and backup channel attempted.
9. **Repeated alert sends:** Same dedup key updates existing incident without unwanted duplicates.
10. **Shift change during open incident:** Incoming responder is notified and current owner remains clear.
11. **Multiple alerts in one incident:** Grouping/dedup does not trigger multiple independent escalation chains.
12. **Severity increases:** Policy handles re-paging or escalation without losing ack history.

Record timestamps for every event: alert firing, incident created, notification sent, delivery result, ack, escalation, reassignment, and resolved. Compare against defined targets. Checking policy syntax without testing live channels misses broken push tokens, phone numbers, permissions, and receiver errors.

## 16. Production Readiness Checklist for Escalation

- [ ] Every severity has a clear channel policy and response timeout.
- [ ] Primary and secondary come from active on-call schedules, never hard-coded individuals in routes.
- [ ] A final escalation role exists when earlier tiers fail to ack.
- [ ] Ack confirms ownership, distinct from delivery or resolution.
- [ ] Ack timeouts start from a well-defined event milestone.
- [ ] Decline, reassignment, resolution, and delivery failures each have explicit behavior.
- [ ] Push/voice/SMS/chat/email match the urgency tier.
- [ ] Alertmanager routes to the right integration; the on-call platform manages schedules and escalation.
- [ ] Dedup keys are stable and grouping avoids duplicate incidents.
- [ ] Schedules cover time zones, holidays, shift swaps, and backups.
- [ ] Runbooks exist for primary, secondary, and incident commander.
- [ ] Scenarios for no-ack, receiver failure, alert resolved, and handover have been tested.
- [ ] TTA, escalation rate, delivery failure, and unacknowledged rate are monitored.

## Conclusion

An escalation chain ensures unacknowledged pages continue moving toward someone able to take ownership. Distinguish delivery, acknowledgement, and resolution; define primary, secondary, and coordinating roles; choose channels and timeouts based on severity and user impact. Alertmanager handles routing and notification timing, while the on-call/incident management platform typically manages schedules, acknowledgement, and escalation. When policies have clear stop conditions, handle channel failures, preserve handovers, and are tested end-to-end, alerts will not stall on an unresponsive recipient.
