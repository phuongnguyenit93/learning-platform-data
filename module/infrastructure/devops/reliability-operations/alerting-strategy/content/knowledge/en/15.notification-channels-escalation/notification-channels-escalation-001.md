# Choosing Voice Calls, On-Call Apps, Chat, or Email

An alert is only useful when it reaches the person responsible at the time they need to act. The same message can be sent via a phone call, an on-call app push notification, a chat channel, or email, yet each channel differs in urgency, reliability, and confirmation capability. Choosing the wrong channel can leave a severe incident buried in an inbox, or wake the on-call engineer repeatedly for issues that only need attention during business hours.

In `DEVOPS_ALERTING_STRATEGY`, channel selection must start from user impact, required response time, and expected action. This lesson compares four common channels—voice calls, on-call apps, chat, and email—and combines them into a testable routing and escalation policy. The goal is to deliver notifications to the right person, verify that the recipient has accepted ownership, and provide a fallback when the primary channel fails.

## Expected Outcomes

After this lesson, you can:

- Choose notification channels based on urgency, response time, and confirmation capability.
- Distinguish between successful send, device delivery, responder visibility, and responder acknowledgement.
- Use voice calls, on-call apps, chat, and email for their intended purposes.
- Design escalation chains with time limits, backup recipients, and stop conditions.
- Combine multiple channels without generating duplicate notifications or alert fatigue.
- Handle missing acknowledgements, inaccurate on-call schedules, offline devices, and channel provider outages.
- Test the entire path from alert rule to on-call responder and verify escalation behavior.

## 1. Start from the Response Requirement

### Channels Are Part of the Response Policy

Before choosing a tool, determine what the alert requires the recipient to do and within what timeframe. A fast-burn SLO alert may require immediate acknowledgement by the on-call responder; a capacity alert trending upward over several days may only need a ticket; a service quality summary may be sent via scheduled email.

For each alert type, define:

- **Impact:** Which user journey is degraded, and how many users or transactions are affected?
- **Urgency:** If nobody acts within 5, 15, or 60 minutes, how will the consequences change?
- **Required action:** Investigate, mitigate, approve, monitor, or read for information?
- **Responsible party:** Primary on-call team, dependent team, incident commander, or service owner?
- **Receipt evidence:** Do you need to know the notification was sent, seen, or acknowledged?
- **Fallback:** If the primary channel is down or nobody responds, who does it escalate to and through which channel?

The notification channel does not define the severity of an incident on its own. A `page` alert typically requires synchronous response and confirmation; a `ticket` alert can go through an issue-tracking system; an `info` notification can be aggregated in chat or email. Specific conventions must remain consistent with the organization's incident policy.

### Distinguish Four Milestones in Notification Delivery

1. **Sent:** The system sends the request to the provider or integration.
2. **Delivered:** The provider confirms delivery to the device or target destination within its capabilities.
3. **Seen:** The recipient actually views the content.
4. **Acknowledged:** The on-call responder confirms ownership or begins handling according to procedure.

These milestones are not equivalent. An email server accepting a message does not mean the on-call engineer has read it; a push notification sent to a phone does not prove the responder saw it; a chat bot posting successfully does not mean someone picked up the work. For alerts requiring immediate response, the policy must include explicit acknowledgement and escalation when there is no response.

## 2. Comparing the Four Channels

| Channel | Strengths | Common Limitations | Best Suited For |
|---|---|---|---|
| Voice call | High interruption, captures attention; supports voice prompts and confirmation input | May fail to connect, recipient may miss the call, wrong phone number, blocked calls, or off-hours disruption | Critical pages, unacknowledged alerts from a prior channel, escalation to backup on-call |
| On-call app / push | Includes on-call schedules, assignment, acknowledgement, escalation, and on-call status in one system | Depends on device, notification permissions, network, battery, account, and push services | Pages for the on-call team, receipt confirmation, schedule-based escalation, and incident tracking |
| Chat | Easy context sharing, multi-team coordination, discussion, and progress updates | Messages easily scroll out of sight, channel overload, mentions do not guarantee action, DND and changing membership | Warning alerts, incident coordination, status updates, and group announcements |
| Email | Suitable for long-form content, reports, ticket summaries, and archiving; easy to send to distribution lists | Unpredictable reading latency, inbox overload, spam filters, or mailbox rules | Tickets, reports, summaries, and notifications not requiring immediate response |

No channel is 100% reliable. For critical alerts, design multiple layers: a primary channel to capture attention, an acknowledgement mechanism to confirm ownership, and a fallback channel to escalate when there is no response.

## 3. When Should You Use Voice Calls?

### Use Voice Calls for Situations Requiring Immediate Attention

Voice calls are appropriate when waiting can rapidly worsen consequences, for example:

- Checkout or login journeys experience widespread outage.
- The SLO burn rate is very high and the incident is still ongoing.
- There is a risk of data loss, data corruption, or security impact requiring emergency response.
- An alert was sent via the on-call app but was not acknowledged within the deadline.
- The primary on-call responder does not respond and policy requires calling the backup.

Voice calls should contain concise information: incident or alert name, service, symptom, severity, timestamp, and how to acknowledge. Do not read a long log snippet over the phone. The recipient needs a link or incident ID to open full details.

### Confirmation via Voice Call

If the system supports IVR or keypad confirmation, distinguish between "heard" and "accepted ownership." An option such as "press 1 to acknowledge" should only count as acknowledgement if the procedure and recipient clearly understand the accompanying responsibility. If the recipient cannot handle it, there must be an option to transfer to someone else or report unavailability.

Do not treat voicemail or a connected call status as acknowledgement. Without explicit confirmation, continue escalation on schedule.

### Avoid Overusing Voice Calls

Voice calls carry a high interruption cost. If every warning triggers a phone call, on-call engineers will struggle to distinguish true emergencies and may lose trust in the system. Reserve voice calls for clearly defined response tiers with explicit thresholds and stop conditions. Group alerts belonging to the same incident into a single call or single page whenever possible.

## 4. When Should You Use On-Call Apps and Push Notifications?

### Use the On-Call App as the Entry Point for Pages

An on-call app typically integrates schedules, team routing, acknowledgement, escalation policies, and incident history. It is well suited as the primary channel for pages once the organization has configured schedules and verified app reliability.

A good page should:

- Tie to the current on-call schedule and the right owning team.
- Display severity, service, symptom, and impact level.
- Include links to dashboards, runbooks, and the incident channel.
- Allow acknowledging, reassigning, or escalating per policy.
- Record timestamps for send, delivery, acknowledgement, and escalation steps.

### Push Notifications Do Not Guarantee the Responder Received the Alert

Push notifications depend on the phone or device, notification permissions, battery-saver mode, network connectivity, app state, and platform push services. An engineer might mute notifications, switch devices, or log out. Therefore, verify devices and fallback channels during onboarding and periodically thereafter.

Never treat an HTTP success from a push API as proof that the on-call engineer saw the alert. Use in-app acknowledgement or an equivalent confirmation signal to decide whether escalation is needed.

### Manage On-Call Schedules and Handovers

The on-call app only routes accurately if the schedule is accurate. You need to:

- Define primary, secondary, and escalation contacts.
- Configure time zones, holidays, rotation schedules, and handover times.
- Arrange coverage when the primary is on leave or unavailable.
- Verify new on-call engineers have installed the app, signed in, and enabled required permissions.
- Run controlled test pages at shift start or on a verification schedule.
- Update schedules immediately when staffing or leave changes.

A stale schedule can route pages to someone who is no longer responsible. Monitor schedule data freshness or require owners to confirm the schedule before each rotation.

## 5. When Should You Use Chat?

### Chat Supports Coordination and Context Sharing

Chat channels are useful when multiple people need shared visibility into an incident. They can contain:

- Alert summary and severity.
- Links to dashboards, traces, runbooks, and incident records.
- Who is coordinating and which teams are involved.
- Updates on impact, hypotheses, mitigations, and outcomes.
- Notices when incident severity or status changes.

Chat is particularly suited for warnings to track during business hours, or as a parallel coordination channel alongside pages. When a page is triggered, the system can automatically create an incident channel or post details to an existing one.

### Chat Is Not a Default Acknowledgement Mechanism

Mentioning `@team` or posting in a channel does not guarantee a specific person takes responsibility. Messages can be buried under other chatter, and users may mute notifications or not be in the channel. If an alert requires a response within a deadline, use an on-call application or an explicit acknowledgement mechanism; chat provides context and coordination.

If chat is used as the primary channel for a specific alert class, there must be a way to measure acknowledgement, a designated recipient, a response SLA, and a fallback when the channel or bot is unavailable.

### Keep Chat Content Structured

An alert message in chat should put key information at the top:

```text
[PAGE] Checkout availability SLO fast burn
Impact: valid checkout transactions are failing in production
Current: 14.4x burn rate (1h and 5m windows)
Owner: Commerce On-call
Action: acknowledge in on-call app, then inspect the SLO dashboard
Runbook: <runbook-link>
Incident: <incident-link>
```

Never post tokens, credentials, personal data, or sensitive content in broad channels. If details are needed, link to an access-controlled system.

## 6. When Should You Use Email?

### Email for Content Not Requiring Immediate Response

Email is suited for:

- Daily or weekly reports on SLOs and error budgets.
- Tickets or investigation requests with clear deadlines that do not warrant paging.
- Incident summaries after mitigation.
- Notices of schedule changes, maintenance, or policy updates.
- Aggregated warning lists for service owners.

Email allows longer content than chat and is easy to archive, but when the recipient will read it is unpredictable. Do not use email as the sole channel for severe incidents requiring action within minutes.

### Make Email Actionable

The subject should include severity, service, and symptom, for example:

```text
[ACTION REQUIRED][P2] catalog — p95 latency above 800 ms
```

The top of the email should clearly state the reason for sending, owner, deadline, ticket link, and required action. If it is only a report, clearly mark it "for information" so recipients do not confuse it with a page.

Recipient lists must be managed by current role or group. Avoid sending to legacy aliases or broad lists with no owner. Handle bounces, mailbox quotas, spam filtering, and address changes.

## 7. Channel Selection Matrix by Response Level

The following table is a design suggestion; calibrate it to your severity policy, on-call schedules, and tooling capabilities.

| Notification Type | Primary Channel | Supplementary Channel | Acknowledgement | Expected Response |
|---|---|---|---|---|
| Critical / SEV1 page | On-call app push, then voice call if unacknowledged | Incident chat for coordination | Mandatory, short deadline | Responder acknowledges immediately and activates incident response |
| High / SEV2 page | On-call app push | Voice call on timeout; chat updates | Mandatory per response target | Owning team begins urgent investigation |
| Warning / SEV3 | Chat or ticket | Email digest | Ticket tracking or confirmation during business hours | Owner handles within assigned deadline |
| Informational / SEV4 | Email or chat digest | Dashboard | No immediate acknowledgement required | Read during review cycle |
| Slow SLO burn | Priority ticket or chat with owner | Email summary | Ticket acknowledgement per internal SLA | Investigate before budget is overly consumed |
| Incident update | Incident chat / on-call app | Email to relevant stakeholders | Coordinator confirms update | Update plan and coordinate |

Severity should not be the only criterion. Consider the remaining time before consequences escalate, workaround availability, and required action type. A data alert carrying irreversible loss risk may require an immediate page even if the failing request count is low.

## 8. Designing the Escalation Chain

### Escalation Requires Time Limits and Stop Conditions

An escalation policy defines who receives the alert first, how long to wait, and who receives it next if unacknowledged. Illustrative example:

1. Send page to primary on-call via the on-call app.
2. If unacknowledged after 5 minutes, re-notify and place a voice call to primary.
3. If still unacknowledged after the next 5 minutes, page secondary on-call and post in the owning team's chat.
4. If the next deadline passes or the incident meets critical criteria, call the engineering manager or incident commander per policy.
5. Once a responsible responder acknowledges, stop automatic escalation per configuration; ongoing incident updates continue to participants.

The timings in the example must be tuned to your response target. SEV1 incidents may require faster escalation; warnings may not need off-hours escalation at all.

### Distinguish Acknowledgement from Resolution

Acknowledgement only confirms someone has taken ownership. It does not prove the service has recovered. Once someone acknowledges, the system may stop calling backup responders, but the alert must continue to be tracked until resolved or the incident is closed per procedure.

If a responder acknowledges but takes no action or provides no updates, the procedure may require further escalation to the incident commander or manager. A single click of the acknowledge button must not silence visibility into an ongoing incident.

### Handling Responder Unavailability

The policy must specify:

- Who receives the alert if no primary is scheduled?
- What happens if the primary is on leave or has no active device?
- Who does it route to if the recipient marks "unable to handle"?
- What fallback is used if the app or voice provider has an outage?
- If two people acknowledge simultaneously, who is the incident lead?
- How is ownership handed over if a shift change occurs while an incident is still open?

Never route solely to a single individual without a secondary or backup group. For critical systems, maintain a fallback receiver independent of the primary channel provider.

## 9. Reference Routing and Escalation Flow

```mermaid
flowchart TD
    A[Alert firing] --> B{Severity / response target?}
    B -->|Critical or High| C[On-call app push]
    C --> D{Acknowledged in time?}
    D -->|Yes| E[Stop auto-escalation; continue incident updates]
    D -->|No| F[Voice call to primary]
    F --> G{Acknowledged?}
    G -->|Yes| E
    G -->|No| H[Page secondary / escalation contact]
    H --> I[Notify incident chat]
    B -->|Warning| J[Team chat or ticket]
    B -->|Informational| K[Email or digest]
    E --> L[Track mitigation and resolution]
    I --> L
    J --> M[Owner handles within agreed window]
    K --> N[Review in scheduled cycle]
```

The diagram shows general logic only. Production configurations must define response targets, provider failure fallbacks, and escalation stop conditions per severity.

## 10. Avoiding Duplicates and Alert Fatigue

### Grouping Before Sending Multiple Notifications

One incident can produce dozens of alert instances from the same service. Grouping by `service`, `alertname`, `environment`, or `incident_id` can reduce notification count. Choose group keys so alerts in the same group share an owning team and required action. If grouping is too broad, a critical page can be buried among unrelated alerts.

### Deduplication and Repeats

Deduplication prevents sending the same notification repeatedly when state has not changed. Repeat notifications need a reasonable interval and can include progress updates or remind owners who have not acknowledged. Do not re-send every few tens of seconds just because there is no response yet; that adds noise without guaranteeing faster handling.

### Inhibition and Silence

Inhibition can suppress secondary notifications while a root-cause alert is firing, whereas silences suppress notifications by matcher and time window. Both must be designed so they never hide independent critical alerts. When a service-unavailable page is active, inhibiting some latency warnings for the same service may make sense; data-loss or security alerts should not be suppressed if they require a separate response.

### Page Only When Immediate Human Action Is Needed

Before choosing voice or push, ask: if nobody does anything for 15 minutes, will impact grow significantly? If the answer is no, use a ticket, chat, or email. If the answer is yes, paging and acknowledgement may be appropriate.

## 11. Resilience of the Notification Pipeline

### Monitor Every Hop

The delivery path may consist of alert rules, Alertmanager, integrations, providers, devices, and recipients. Observability is required at every hop:

- Is the rule firing accurately?
- Is Alertmanager receiving and routing alerts?
- Is the notification integration sending successfully?
- Is the provider confirming delivery or reporting errors?
- Is the on-call app recording acknowledgements?
- If there is no acknowledgement, is escalation triggering?

Monitoring only "HTTP 200" from a webhook verifies just one step in the pipeline. Check the receiver-side outcome and acknowledgement status.

### Fallback When the Primary Channel Fails

For example, if the on-call app fails to respond due to a provider or network outage, fall back to voice calls. If the voice provider also fails, the fallback can be an independent provider or a predefined emergency procedure. Do not share the same underlying infrastructure dependency between primary and fallback channels if an outage there would knock out both simultaneously.

For chat and email, monitor webhook failures, rate limits, authentication expiry, bounces, and queue backlogs. Non-paging secondary channels can be retried or logged as tickets, but notifications should never be silently dropped.

### Prevent Escalation Loops

When paging across multiple channels, maintain a shared acknowledgement state. If the on-call engineer acknowledges in the app, the system must not continue placing voice calls on an unsynchronized branch. Similarly, if an incident is closed, notification repeats and escalations must stop accordingly.

Verify idempotency, correlation IDs, and incident state across integrations. Otherwise, one alert could spawn multiple incidents or parallel call chains.

## 12. Notification Content by Channel

Do not send the exact same long payload across all channels. Keep the same identifier and core information, then tailor the length.

| Component | Voice Call | Push / On-Call App | Chat | Email |
|---|---|---|---|---|
| Alert / incident ID | Short, easy-to-recognize spoken ID | Prominently displayed | With link | In subject and link |
| Severity | Clearly spoken level | Badge or clear field | At top of message | In subject |
| Service / symptom | One short sentence | Summary | Summary and details | Summary and context |
| Current value / threshold | Most critical metric only | Value and threshold | May include table | May include table/chart |
| Acknowledge action | Keypad input or procedure confirmation | Acknowledge button | Link to incident/on-call app | Ticket link if needed |
| Runbook | Do not read long URLs | Deep link | Link | Link and instructions |
| Logs / traces | No | Access-controlled link | Link | Link |

Voice messages should be brief and repeat the alert ID if needed. Push notifications need a summary readable on a lock screen without exposing secrets. Chat and email can carry more context, yet should still place the primary action near the top.

## 13. Example Routing and Escalation Configuration

The YAML example below illustrates logical policy, not a universal schema for all on-call products. Adapt it to the tool you deploy.

```yaml
notification_policy:
  service: checkout
  owner_team: commerce

  channels:
    critical:
      primary: on_call_app
      fallback: voice_call
      collaboration: incident_chat
      acknowledgement_required: true
    high:
      primary: on_call_app
      fallback: voice_call
      collaboration: team_chat
      acknowledgement_required: true
    warning:
      primary: team_chat
      secondary: ticket
      acknowledgement_required: ticket_owner
    informational:
      primary: email_digest
      acknowledgement_required: false

  escalation:
    critical:
      - after: 0m
        target: primary_oncall
        channel: on_call_app
      - after: 3m
        target: primary_oncall
        channel: voice_call
      - after: 6m
        target: secondary_oncall
        channel: on_call_app_and_voice
      - after: 10m
        target: incident_commander
        channel: voice_call
    high:
      - after: 0m
        target: primary_oncall
        channel: on_call_app
      - after: 5m
        target: secondary_oncall
        channel: on_call_app

  stop_escalation_when:
    - acknowledged_by_responsible_responder
    - incident_cancelled_or_resolved

  fallback_on_provider_failure:
    on_call_app: voice_provider
    voice_provider: independent_emergency_contact
```

In this example, `after` represents elapsed time since the previous step or since alert start depending on platform semantics; verify before deployment. Clearly define the timer start point, retry handling, and stop conditions. Voice fallback must be independent enough not to fail alongside the primary channel.

## 14. Testing Channels and Escalation

Testing does not stop at verifying a notification appears in chat. Verify the entire delivery path and recipient response.

| Scenario | How to Test | Expected Result |
|---|---|---|
| Normal push | Trigger a test page to primary | Device receives notification and responder can acknowledge |
| No acknowledgement | Let page exceed response target | System escalates to voice or secondary on schedule |
| Primary unavailable | Mark unavailable in test mode | Secondary receives page; no alerts lost |
| Voice fails to connect | Use an unanswered test number | Escalation continues to backup contact |
| Chat webhook failure | Force a controlled integration test failure | Logged/retried with proper fallback; primary page does not depend on chat |
| Email bounce | Use a non-accepting test mailbox | Bounce is recorded; ticket/report is not marked read |
| Incorrect schedule | Check shift handovers and time zones | Alert reaches the right primary/secondary at that time |
| Acknowledge on one channel | Acknowledge in app after voice is scheduled | Remaining escalation steps stop per policy |
| Alert resolved | Resolve alert during active escalation | Repeats and escalation stop; final state recorded |
| Provider outage | Simulate provider or endpoint failure | Independent fallback channel activates |
| Multiple alerts for one incident | Generate multiple related alert instances | Grouping/dedup yields clear notification, no duplicate incidents |

Tests must use approved test receivers, phone numbers, and channels. Never trigger test pages against production schedules outside an agreed drill window.

## 15. Channel Quality Metrics

To know whether your policy works, track:

- Notification send success rate per channel.
- Time from alert firing to delivery.
- Time from delivery to acknowledgement.
- Rate of pages unacknowledged within the response target.
- Escalation count to secondary or incident commander.
- False page rate and notifications per incident.
- Provider, webhook, push, voice, and email bounce error rates.
- Rate of incidents with accurate owners and valid schedules.
- Alerts sent to responders who left the schedule or wrong groups.

Break metrics down by severity and service. A channel with high delivery rate but low acknowledgement may deliver messages while having poorly tailored content, inaccurate schedules, or misconfigured devices. A chat channel with many emoji reactions does not prove someone accepted ownership.

## 16. Practice Exercise

Pick three alert types in one service: a critical page, a warning handled during the day, and an informational notice.

1. Define impact, response time, and expected action for each alert.
2. Select primary and fallback channels; explain why each fits.
3. Define the evidence required to consider the notification received.
4. Design escalation if primary does not acknowledge; specify timings, recipients, and stop conditions.
5. Draft concise content for voice/push and full content for chat/email.
6. Simulate primary provider failure, inaccurate schedule, and unresponsive recipient.
7. Measure delivery time, acknowledgement time, and escalation count; adjust policy if targets are missed.

Ask a teammate to act as the on-call engineer receiving the page. Can they understand the symptom, severity, service, first action, and how to acknowledge solely from the received message? If not, revise the payload and runbook before deploying.

## Production Readiness Checklist for Channels

- [ ] Every severity has a primary channel, response target, and owner.
- [ ] Pages have explicit acknowledgement; delivery is not treated as acknowledgement.
- [ ] Primary, secondary, and fallback contacts are defined.
- [ ] On-call schedules, time zones, holidays, and handovers are verified.
- [ ] Push, voice, chat, and email have integration health monitoring.
- [ ] Fallback channels do not share a complete dependency on the primary channel's provider.
- [ ] Acknowledging on one channel syncs across other channels to stop duplicate escalation.
- [ ] Grouping, deduplication, and inhibition are tested.
- [ ] Payloads contain no secrets or unauthorized sensitive data.
- [ ] Test receivers and periodic drills are in place.
- [ ] Dashboards track delivery, acknowledgement, escalation, and provider failures.

Choosing the right channel is a decision about response time and accountability, not just where to send a message. Voice calls and on-call apps fit alerts requiring immediate human action; chat supports coordination; email suits information that can be handled asynchronously. When every channel has a clear purpose, owner, acknowledgement, and fallback, alerting delivers incidents to the right people without overloading the on-call team.
