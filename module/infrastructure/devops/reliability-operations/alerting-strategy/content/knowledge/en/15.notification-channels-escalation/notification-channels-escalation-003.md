# Distinguishing Sent, Delivered, and Acknowledged/Engaged

An alerting system can report "sent successfully" while the on-call engineer has never seen the notification. A webhook might return HTTP 200 after merely writing the request to a queue; an email relay might accept a message before it lands in an inbox; a chat platform might post a message nobody reads; a paging service might create an incident that nobody has acknowledged. Treating all of those outcomes as "received and being handled" misleads an organization about the reliability of its alerting pipeline.

In DEVOPS_ALERTING_STRATEGY, you must clearly separate each milestone from when an alert fires to when a human begins acting. Each channel provides different confirmation guarantees, so the notification pipeline must record explicit evidence, enforce timeouts on critical steps, escalate when no one takes ownership, and test the entire journey. An alert fulfills its operational goal only when it reaches the right destination, someone accepts responsibility, and mitigation work begins.

## 1. Four Concepts That Must Not Be Equated

In operations, four phrases are commonly encountered:

- **Sent:** The sending system performed the dispatch operation and received a protocol-level success response. That response usually confirms only that an intermediary accepted the request.
- **Delivered/received:** The notification reached the destination defined in the channel contract—for instance, a message appeared in a workspace, a push reached a device, or an incident was created in the on-call platform. The confirmed destination must be stated explicitly.
- **Seen/read:** The recipient opened or viewed the notification, if the platform provides that signal. Not every channel offers reliable read evidence.
- **Acknowledged/engaged:** An on-call responder confirms ownership, and there may be an additional event proving they started taking action.

These states represent distinct milestones. Not all integrations expose every milestone; when evidence is missing, record the state as unknown rather than promoting it to success.

| Milestone | Typical Evidence | What Cannot Be Concluded Yet |
|---|---|---|
| Notification created | Alert/event converted into a notification | No proof of dispatch to a channel |
| Send attempt succeeded | API returned success or client library threw no error | Not certain the provider delivered to the final destination |
| Receiver/provider accepted | HTTP 2xx, message ID, or provider response | Not certain a human saw it or someone is handling it |
| Delivered to destination | Delivery receipt or status from target platform | Not certain the responder read it or claimed ownership |
| Seen/read | Read receipt or notification-open event, if supported | Not certain the reader is handling the incident |
| Acknowledged | Incident/on-call platform records actor and ack timestamp | Not certain technical action began or impact decreased |
| Engaged/action started | Responder logs action or timeline shows handling started | Not certain the service has recovered |
| Resolved/closed | Alert condition cleared and/or incident closed per procedure | These two states do not necessarily happen simultaneously |

## 2. Track the Pipeline Hop by Hop

A notification can traverse multiple systems before reaching the on-call responder:

```mermaid
flowchart LR
    A[Alert firing] --> B[Notification created]
    B --> C[Sender sends request]
    C --> D[Gateway/Provider accepts]
    D --> E[Target destination: mailbox, chat, device, or incident]
    E --> F[Responder sees it]
    F --> G[Acknowledge]
    G --> H[Action started]
    H --> I[Mitigation and recovery]
```

At each hop, the system must know who is responsible, what response counts as success, and what the maximum timeout is. For example, the sender may be responsible until the provider accepts the request; the provider is responsible for delivery to mailbox or device; the on-call platform is responsible for creating the incident, assigning, and tracking acks; the responder is responsible for starting action.

Do not lump every error into `notification_failed`. Identify the failing hop: failed to create notification, unable to reach provider, provider rejected, missing delivery receipt, incident not created, unacknowledged, or acknowledged with no action started.

## 3. What Does HTTP 2xx Actually Confirm?

For webhooks, HTTP 2xx usually indicates the endpoint received and processed the request at the protocol level. Its exact meaning depends on the receiver's API contract:

- If the receiver returns 200 after writing the message to a queue, that confirms the request entered the queue.
- If the receiver returns 202 Accepted, that typically signals async acceptance; processing has not necessarily finished.
- If the receiver returns 201 Created with an incident ID, you can conclude the incident was created per the endpoint contract; it still does not prove the responder was notified.
- If the receiver returns 204, the request was processed per endpoint convention with no response body; rely on the API contract to interpret the outcome.

HTTP status codes alone are insufficient. Record a meaningful response body or identifier, request ID, response time, and downstream processing status if the provider exposes a status API. An endpoint can return 200 and fail downstream; if you only log the HTTP code, that failure stays hidden.

### Asynchronous Webhook Example

```text
10:00:00.000 Alertmanager sends POST /alerts
10:00:00.040 Notification gateway returns 202 Accepted
10:00:00.050 Gateway writes message to queue
10:00:02.000 Worker calls on-call API
10:00:02.300 On-call API creates incident INC-8421
10:00:03.000 Provider begins sending push
10:00:20.000 Device receives push receipt (if available)
10:02:00.000 Responder acknowledges INC-8421
10:02:30.000 Responder begins rollback
```

At 10:00:00.040, you can only state that the gateway accepted the request. You cannot report "the responder received the alert" or "the incident is being handled." Evidence for those claims only arrives at later milestones.

## 4. Every Channel Has Different Confirmation Guarantees

| Channel | Send Response Typically Proves | Possible Delivery/Read Evidence | Limitations to Understand |
|---|---|---|---|
| Email | SMTP relay or email API accepted message | Delivery/bounce events; read/open tracking if enabled | SMTP 250 does not prove inbox placement or reading; open tracking can misfire due to image proxies |
| SMS | SMS gateway accepted send request | Carrier/provider delivery receipt if supported | Gateway accepted does not mean the phone received it; receipts may be delayed or absent |
| Push notification | Push provider accepted payload | Platform-dependent provider/device delivery status | Provider accepted often means queued; offline devices, expired tokens, or OS restrictions can drop it |
| Chat/workspace | API accepted message creation and may return message ID | Message ID, channel state, or read receipt if supported | Message existing in a channel does not prove the responder saw it |
| Webhook | Endpoint returned response per contract | Callback/status API or downstream events | 2xx may just mean queued; receiver may fail after responding |
| On-call platform | API accepted or created incident | Incident ID, assigned user, delivered, acknowledged, escalated | Creating an incident does not prove a page reached a device or someone started working |
| Automated voice call | Voice provider accepted call | Answered, keypad confirmation, or provider call status | An answered call could be voicemail or an uninvolved person |

When choosing a paging channel, evaluate what evidence it offers, delivery latency, retry capability, acknowledgement support, escalation support, and fallback options. A channel with a high send success rate but no proof of responder ownership may not suit being the sole paging channel.

## 5. Define an Acknowledgement Contract for Each Receiver

Each receiver needs an explicit contract:

1. **Request accepted:** What condition lets the sender consider the request received? For example, HTTP 202 with a valid request ID.
2. **Message/incident created:** Does the provider return the created object's ID? Can it be queried by that ID?
3. **Delivery status:** Does the provider emit callbacks or offer a status API? What do `delivered`, `failed`, and `unknown` mean precisely?
4. **Acknowledgment:** Who is authorized to acknowledge, in which system does the action occur, and what event is emitted?
5. **Action started:** Does the organization require tracking a separate engagement milestone, such as `investigating`, `mitigating`, or timeline updates?
6. **Timeouts and retries:** How long to wait before timing out a step; which error types trigger retries; what are retry limits and intervals?
7. **Escalation:** When unacknowledged, who does it escalate to and after how long?
8. **Resolution:** Which state closes the notification, which closes the incident, and who confirms?

Do not let each integration define `success` or `delivered` differently. Map them to a standard internal model while retaining raw provider statuses for dispute investigation.

## 6. Notification and Incident State Model

A straightforward model tracks delivery state separately from handling state:

| Group | Suggested State | Meaning |
|---|---|---|
| Notification | `created` | Notification generated from alert/event |
| Notification | `queued` | Placed into send queue |
| Notification | `send_attempted` | Sender called receiver/provider |
| Notification | `provider_accepted` | Provider accepted request per contract |
| Notification | `delivered` | Evidence of delivery to defined destination |
| Notification | `delivery_failed` | Provider confirmed inability to deliver or attempt failed |
| Notification | `delivery_unknown` | Insufficient evidence to conclude, e.g. timeout after send |
| Incident | `created` / `assigned` | Incident created and assigned to owning person/team |
| Incident | `acknowledged` | Responder accepted ownership |
| Incident | `investigating` / `mitigating` | Investigation or mitigation has begun |
| Incident | `resolved` / `closed` | Incident marked recovered/closed per procedure |

This is a reference internal model; not every provider exposes all states. Never force a provider to emit an unverified state. If no delivery receipt exists, keep `delivery_status=unknown` or `provider_accepted` rather than setting `delivered`.

One incident may be spawned from multiple notifications. One notification may have multiple delivery attempts across channels. Therefore, store `notification_id`, `attempt_id`, `provider_message_id`, and `incident_id` separately. Do not overload a single status field to represent both dispatch state and human handling state.

## 7. Retries, Timeouts, and Unknown States

Retries must be carefully designed because a timeout does not prove the request went unprocessed. Suppose the sender posts, the receiver creates an incident, and the response drops on the network. The sender times out and retries; if the receiver is not idempotent, the system can create two incidents and two pages.

Key principles:

- Use a stable `notification_id` and `idempotency_key` across all retry attempts for the same notification.
- Use a distinct `attempt_id` per attempt to analyze delivery.
- Receivers must be idempotent: the same idempotency key creates or updates only one logical object.
- Distinguish retryable errors (timeouts, transient network errors, certain 5xx codes, or rate limits per contract) from non-retryable errors (malformed payload, permission denied, unsupported schema).
- Use exponential backoff with jitter and an attempt cap; avoid synchronized retry storms against an impaired provider.
- Route messages exceeding max attempts to a dead-letter queue or manual-handling state; alert on the dispatch pipeline itself.
- When a timeout leaves the outcome unknown, query the provider by idempotency key or request ID before creating a new object.

Never treat exhausting retries as delivery success. The outcome must be `delivery_failed` or `delivery_unknown` along with the reason and next action.

### Example Retry Logic

```text
notification_id = notif-8421
idempotency_key = alert-group-checkout-prod-20261201

Attempt 1: timeout after sending request
  -> query provider by idempotency_key
  -> if incident already exists: attach provider_message_id/incident_id
  -> if not found and error is retryable: schedule attempt 2

Attempt 2: provider returns 429
  -> honor Retry-After if present
  -> back off and retry within policy limits

Final attempt: still failing
  -> record delivery_failed
  -> switch to fallback channel and alert on notification pipeline
```

Specific error codes and policies depend on the provider. Never retry infinitely and never ignore destination rate limits.

## 8. Acknowledge Is a Commitment to Own, Not Recovery

Acknowledgment (ACK) is the event where the on-call engineer confirms responsibility for an incident or page. ACK typically stops escalation or reminders to others per policy. It does NOT mean:

- The service is error-free.
- Users are no longer impacted.
- The responder has found the root cause.
- Mitigation work is complete.
- The alert rule transitioned from firing to resolved.

To know someone actually began working, you can also track states like `investigating`, `mitigating`, `rollback_started`, or timeline action events. Not every organization needs a multi-state workflow; at minimum, separate ACK from resolved.

Example timeline:

```text
10:00:00 Alert firing
10:00:02 Provider accepted page
10:00:05 Incident INC-8421 created
10:00:18 Push delivered to device
10:01:10 On-call engineer acknowledged
10:02:00 Engineer started investigation
10:07:00 Rollback started
10:14:00 SLI recovered
10:18:00 Incident closed
```

Here, send, delivery, ACK, action started, and recovery times are all distinct. If dashboards show only `sent_at` and `resolved_at`, operations will miss whether responder pickup time is a bottleneck.

## 9. Escalation When Unacknowledged

A page needs an acknowledgement deadline and an escalation path. For example:

1. Page primary on-call.
2. If unacked after target window, page secondary on-call.
3. If still unacked, notify team lead or incident commander.
4. If the paging provider fails, switch to fallback channel and alert the notification platform owning team.

Specific timeouts must align with the organization's approved on-call policy. Do not base escalation solely on HTTP responses: a provider accepting a request does not mean primary on-call ACKed. Escalation conditions should rely on incident state or ACK events from the on-call platform.

### Escalation vs. Repeat Notification

Repeat notifications resend the same message periodically. Escalation changes the recipient or accountability tier when unacked. Both can coexist, but avoid repeatedly nagging primary while failing to call secondary. Once ACKed, escalation normally stops per policy; if the alert remains firing, the incident stays open and the handler remains responsible until recovery.

## 10. Fallback Channels and Handling Failures by Severity

Not every alert needs multiple channels. For critical pages, define primary and fallback channels based on confirmation capabilities:

| Primary Channel | Failure Scenario | Suggested Fallback |
|---|---|---|
| On-call app push | Provider rejects, invalid token, or ACK deadline missed | SMS/voice or route to secondary on-call |
| SMS | Gateway error or delivery receipt failure | Voice call, push, or secondary provider |
| Email | Bounce, relay error, or unresponded within required time | Chat/push for alerts needing fast response |
| Chat channel | API error or message unconfirmed | Paging integration or ticket/on-call platform |
| Webhook to on-call platform | Timeout, 5xx, or incident not found after deadline | Idempotent retry, backup provider, and pipeline alert |

Fallback channels must be independent enough not to fail from the same root cause. For example, SMS and voice sharing one telecom carrier can still go down together. Fallback channels also require clear recipients, schedules, access permissions, and testing procedures.

Do not send every alert simultaneously across every channel. That causes page fatigue and duplicate incidents. Trigger fallback on delivery failure or missing ACK, governed by severity/urgency and policy.

## 11. Payload Design and End-to-End Identifiers

To correlate milestones, the notification payload should carry stable identifiers:

```json
{
  "notification_id": "notif-8421",
  "alert_fingerprint": "checkout-prod-error-ratio",
  "group_key": "checkout|production|page",
  "incident_id": null,
  "idempotency_key": "checkout-prod-20261201-100000",
  "attempt_id": "attempt-1",
  "service": "checkout",
  "severity": "high",
  "urgency": "immediate",
  "created_at": "2026-12-01T10:00:00Z",
  "summary": "Checkout failure rate exceeded threshold",
  "owner_team": "checkout-oncall",
  "runbook_url": "https://runbooks.example/checkout"
}
```

Example delivery event:

```json
{
  "event_id": "evt-delivery-001",
  "notification_id": "notif-8421",
  "attempt_id": "attempt-1",
  "event_type": "notification.provider_accepted",
  "provider": "oncall-provider",
  "provider_message_id": "msg-9918",
  "occurred_at": "2026-12-01T10:00:02Z",
  "recorded_at": "2026-12-01T10:00:02.080Z",
  "raw_status": "accepted",
  "normalized_status": "provider_accepted"
}
```

When an incident is created, also record `incident_id` and event `incident.created`; when the responder ACKs, record actor, timestamp, and event `incident.acknowledged`. Keep the provider's raw status alongside normalized status so mapping or API changes can be investigated later.

Never include tokens, personal data, or sensitive payloads in notifications merely to aid correlation. IDs must be secret-free and comply with organizational data policies.

## 12. Measuring End-to-End Pipeline Quality

Do not measure only successful send requests. Track latency and success rate at each hop:

| Metric | General Measurement | Question |
|---|---|---|
| Notification creation latency | `notification_created_at - alert_fired_at` | Are alerts converted to notifications promptly? |
| Provider acceptance latency | `provider_accepted_at - send_attempt_at` | Is the provider responding fast? |
| Delivery latency | `delivered_at - provider_accepted_at` or from send attempt per definition | How long to reach the destination? |
| Acknowledgment latency (MTTA) | `acknowledged_at - page_created_at` or standardized milestone | How fast does someone claim ownership? |
| Engagement latency | `action_started_at - acknowledged_at` or from page time per definition | After ACK, how long before action starts? |
| Escalation rate | Escalated pages / total pages in scope | Are pages frequently missing on-time ACK? |
| Delivery failure rate | Failed notification deliveries / total attempts | Is the channel reliable? |
| Unknown delivery rate | Attempts without final outcome / total attempts | How often can we not tell where a notification landed? |

Measure p50, p90, and p95 rather than just averages; long tails can delay critical pages severely. Segment by urgency, channel, provider, region, shift, and service. When computing rates, define denominators clearly: notifications, attempts, incidents, and recipients are different units.

A pipeline with 99.99% HTTP request success can still perform poorly if 10% of pages go unacknowledged within the target window. Conversely, lack of delivery receipts on a channel does not automatically mean the channel failed; evaluate it against that channel's evidence contract.

## 13. Handling Unknown States and Missing Data

There are cases where you cannot know for sure whether a notification arrived:

- Sender dispatches request and times out before receiving a response.
- Provider accepts request but delivery callback is lost.
- Device displays notification without returning a receipt.
- Chat API posts message but read-event webhooks are unconfigured.
- On-call platform creates incident but ACK sync is delayed.

In these scenarios, the accurate state is `unknown` or "unconfirmed," neither `failed` nor `delivered`. Procedures should query status from the provider, perform idempotent retries when appropriate, or escalate if unconfirmed within the target window.

Do not interpret provider silence as failure if the channel does not support receipts. Use alternative signals like incident ID, ACK events, or periodic checks. If the entire status-observation path breaks, emit an alert on the notification pipeline itself via an independent channel.

## 14. Security and Privacy in Delivery Tracking

Delivery receipts and ACK events may contain phone numbers, email addresses, user IDs, devices, or on-call schedules. Store only data needed for operations and auditing:

- Restrict who can view actor, recipient, and delivery details.
- Do not write push tokens, credentials, secrets, or unnecessary personal data into logs.
- Use internal IDs to correlate events; resolve to recipient contact info only in authorized systems.
- Secure webhooks with authentication, TLS, signature verification if supported by provider, and replay protection.
- Set retention policies on delivery events and audit trails per organizational policy.
- Log changes to receivers, schedules, and escalation config to explain why a notification routed to a given recipient.

## 15. End-to-End Notification Journey Testing

Testing must verify every milestone and how the system behaves when any milestone fails to occur:

1. **Request accepted:** Send a test notification; confirm sender logs exact response code, request ID, and provider message ID.
2. **Async provider processing:** Simulate HTTP 202; confirm system does not display delivered upon acceptance alone.
3. **Delivery receipt:** Send delivered/failed callbacks from test environment; confirm accurate mapping to notification and attempt.
4. **Missing receipt:** Leave provider accepted with no receipt; confirm state transitions to unknown after timeout and gets queried/reconciled.
5. **Webhook timeout after incident creation:** Drop the response; confirm retry creates no duplicate incident thanks to idempotency.
6. **Provider rejection:** Test auth errors, invalid payloads, rate limits, and 5xx; confirm errors classify and retry per policy.
7. **Unacknowledged by responder:** Confirm escalation to secondary or incident commander on schedule.
8. **ACKed without action:** Acknowledge incident without logging action started; confirm dashboards do not equate ACK with active mitigation if tracking that milestone.
9. **Action started:** Log investigating/mitigating event; confirm timeline and engagement latency update.
10. **Resolved:** Alert condition recovers; confirm incident updates per integration without auto-closing if follow-up work remains.
11. **Fallback channel:** Fail primary channel; confirm independent fallback works without spawning duplicate pages.
12. **Multiple recipients:** Confirm one person's ACK stops escalation per policy while preserving history of notified recipients.
13. **Delivery storm:** Simulate alert bursts; confirm rate limits, grouping, and queues do not drop critical pages.
14. **Audit and correlation:** Trace from alert fingerprint through notification, attempt, provider message, incident, ACK, and action event.

After testing, measure accepted rate, delivered rate (where receipts exist), on-time ACK rate, on-time action-started rate, duplicate incident count, unknown state count, and fallback time. Fold urgency-tiered thresholds into the notification pipeline's internal SLOs.

## 16. Channel Acknowledgement Contract Template

The template below helps integration owners and on-call teams align on the exact meaning of every response:

```text
Channel / provider name:
Notification type: page / ticket / chat / email / SMS / push
Receiver endpoint and owner:
Notification identifier and idempotency key:
Condition for request considered accepted:
HTTP/provider statuses considered successful:
Response IDs to store:
Does provider offer delivery receipts:
Exact meaning of delivered/failed/unknown:
Are read receipts available and their limitations:
Which system creates the incident:
Condition for incident considered acknowledged:
Who is authorized to acknowledge:
Is action started tracked:
Timeout per hop:
Retry policy and non-retryable errors:
Dead-letter/reconciliation procedure:
Escalation when unacknowledged:
Fallback channel:
Resolved/close behavior:
Metrics, dashboards, and audit events:
End-to-end test scenarios:
Owner and review date:
```

Before bringing a channel into production paging, confirm everyone shares the same definition of "success": the sender knows the request was accepted, the provider proves destination delivery to a known degree, the on-call platform records genuine ACKs, and the organization knows when the responder actually starts handling. When milestones are separated, unknown states are handled explicitly, and escalation relies on real ACKs, operations knows where alerts stall and can fix the exact bottleneck.
