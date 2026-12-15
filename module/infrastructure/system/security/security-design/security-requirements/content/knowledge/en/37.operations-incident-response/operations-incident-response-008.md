# Notification requirement

## 1. Notification requirements in security operations

**Notification requirement** specifies when the system must notify, whom to notify, via which channel, within what duration, with what content, and what evidence is required to confirm outcomes.

In security operations and incident response, an alert creates value only when information reaches the right role and work is accepted. An accurate detection rule that sends to the wrong person, sends late, or goes untracked still leaves a handling gap.

Notification requirements also appear in other security flows:

- Notifying that passwords, authentication factors, or contact details changed.
- Notifying of a sensitive operation or permission revocation decision.
- Notifying that the monitoring pipeline is degrading.
- Updating incident status for accountable parties.
- External notifications per confirmed applicable obligations.

These cases have different purposes, recipients, and conditions. A single message template or a single SLA should not be applied across all of them.

This lesson uses a high-severity security alert notification flow as an end-to-end example. All codes, deadlines, retry schedules, and roles in the example are **illustrative assumptions for learning**, not default policies or mandatory notification deadlines of any real document.

### Do not use one word "sent" for multiple outcomes

| Milestone or outcome | What can be concluded |
| --- | --- |
| Source event stored | A business or security condition exists needing handling |
| Notification created | System created a send job |
| Send request accepted | Component or provider accepted the request |
| Notification at destination | Meets the channel's delivery definition |
| Notification opened or viewed | View signal exists per channel measurement capability |
| On-call responder acknowledged | An authorized principal accepted responsibility per process |
| Incident handled | Handling outcome exists per incident process |

Each conclusion needs its own evidence source. A provider returning success does not by itself prove the recipient read it or began handling it.

## 2. Defining purpose, recipients, and authoritative sources

Before selecting email, messaging, or internal inboxes, determine which decision the notification serves.

| Notification type | Destinations typically needing consideration | What must be clarified |
| --- | --- | --- |
| Alert needing on-call handling | Security or operations on-call role | Who accepts responsibility, when to escalate |
| Account security change | Principal or verified contact channel | Which event triggers it, is there a path to check unusual activity |
| Permission or data access change | Resource owner or management role | Data scope and who is informed |
| Incident update | Response team and defined stakeholders | Certainty level, update cadence, and content approver |
| External notification | Recipients per applicable commitments or obligations | Source, scope, clock start, authority, and delivery evidence |

Do not infer recipients from an arbitrary address in a request. A trusted contact directory or recipient resolution mechanism is required.

For external notifications, accountable roles must confirm which obligations apply and which content may be released. Internal on-call SLAs do not automatically become customer or external authority notification deadlines.

Similarly, waiting to approve an external message must not automatically block internal alerts from following confirmed procedures.

### Who owns which part?

Clearly separate:

- Requirement owner confirms objectives and scope.
- Source flow owner confirms events and states.
- Notification platform team handles delivery and channel status.
- On-call schedule owner maintains roles, contacts, and escalation.
- Assigned role approves or reviews sensitive content.
- Testing and operations teams collect appropriate evidence.

Do not let "configuring recipients" become a shared responsibility owned by nobody.

## 3. Structure of a verifiable notification requirement

A usable sentence template:

> When **defined event or state** occurs, the system must create **notification type** for **recipients resolved per rules**, via **permitted channel**, reaching **delivery milestone** within **time limit**; if unmet or unacknowledged, execute **retry, channel failover, or escalation** per stated conditions.

A requirement record needs:

| Component | Content |
| --- | --- |
| ID and version | Requirement identifier and policy version |
| Source | Risk, business event, commitment, or applicable decision |
| Trigger | Activation condition and start milestone |
| Severity and type | Routing, priority, and content management |
| Recipients | Role, scope, contact source, and handling when unstaffed |
| Channels | Primary, secondary, measurability, and dependencies |
| Content | Permitted fields, versioned templates, and detail view path |
| Deadlines | Creation, delivery, acknowledgment, and escalation milestones |
| Retries | Retry conditions, limits, timeouts, and overall deadline |
| Deduplication | Logical identifier and update policy |
| Acknowledgment | Who may acknowledge, which action, and accountability scope |
| Evidence | States, timestamps, failure reasons, and audit trails |
| Exceptions | Authority, scope, expiration, and expiration detection |

The phrase "send immediately to the responsible person" lacks at least start milestone, recipient, channel, evidence, and failure behavior.

## 4. Hypothetical requirement set for high-severity alerts

Suppose the system already has a high-severity security alert record. Notification needs to help the on-call role accept and verify; content must not claim data was exfiltrated if no conclusion exists yet.

| Code | Hypothetical content |
| --- | --- |
| NOTIF-TRIGGER-01@1 | When a high-severity alert is durably stored, create a notification job consistent with the source record; call source storage time t0 |
| NOTIF-ROUTE-02@1 | Resolve recipients from managed on-call schedules and contact directory; recipients must have permission to know about alerts in that scope |
| NOTIF-DELIVERY-03@1 | Under normal conditions, notification must be available in the target role's controlled operational inbox within at most 120 seconds from t0 |
| NOTIF-ACK-04@1 | If no valid acknowledgment exists by t0 plus 300 seconds, create an escalation job; start the escalation send attempt within at most the next 30 seconds |
| NOTIF-RETRY-05@1 | Resends keep the same logical notification ID; each attempt has a separate ID; apply agreed schedule and limits |
| NOTIF-DATA-06@1 | Send only minimal data per channel profile; do not put passwords, session tokens, secret keys, or record contents into alert notifications |
| NOTIF-AUDIT-07@1 | Trace creation, routing, send attempts, channel outcomes, acknowledgment, and escalation; protect logs and do not log secrets |

Additional assumptions:

- The example's primary channel is an operational inbox where availability time of the notification is verifiable, rather than measuring only provider request acceptance.
- Separate secondary channel and escalation role are configured.
- When the primary channel is confirmed failing, the secondary channel attempt must begin within at most 30 seconds from the determined failure milestone.
- When all channels are unavailable, the system keeps failed or unknown state and triggers monitoring per the failure model; never report delivered.
- Primary channel has at most 3 attempts in the example cycle. First attempt starts within at most 10 seconds from t0; the next two are scheduled at seconds 15 and 45 from the start of the first attempt, if still needed.
- Each call has a 5-second timeout and obeys the end-to-end deadline constraint.
- Intake acknowledgment is an intentional action by an authenticated and sufficiently authorized principal.
- Channels, inboxes, and recipients in tests are fixtures, not real operational addresses.

These values serve illustration. A different channel with different delivery capabilities requires corresponding requirements and oracles.

## 5. Triggers must bind to accurate source state

Notifications can go wrong right at trigger time.

Examples:

| Insufficiently precise trigger | Trigger needing clarification |
| --- | --- |
| When user clicks change password | When the password-change transaction is confirmed successful |
| When a data export request arrives | When request is received, or when output completes, depending on notification purpose |
| When suspicious activity is detected | When rule or authorized party creates an alert record per confirmed conditions |
| When deploying recovery | When a defined recovery milestone is met or missed |
| When changing contact info | When change is verified and committed per process, with separate recipient policy |

A rolled-back transaction must not emit a notification claiming the change completed.

Conversely, if source state committed yet the process stops before creating the send job, the system can lose notifications. A suitable durable mechanism is needed to preserve the link between source and notification job, such as an outbox record within the same transaction or an equivalent verified mechanism.

```mermaid
flowchart TD
    A[Source condition confirmed] --> B[Persist source and notification job consistently]
    B --> C[Resolve recipients and policy]
    C --> D[Check permissions, templates, and data]
    D --> E[Send via primary channel]
    E --> F[Record outcomes and timestamps]
    F --> G{Valid acknowledgment exists?}
    G -->|Yes| H[Record handling responsibility]
    G -->|No, deadline reached| I[Escalate per policy]
    E --> J{Channel failed?}
    J -->|Yes| K[Secondary channel and failure monitoring]
```

The diagram does not mandate every system use the same technology. The requirement is not losing the link and not generating false conclusions under the confirmed failure model.

### Logical notification identifier

Distinguish:

- Source event or record.
- Logical notification for a recipient group and purpose.
- Send attempt via a channel.
- Channel receipt or callback.
- Human responsibility acknowledgment.

Resending does not create a new source event. One source event can create multiple notifications for different audiences if policy permits.

Logical identifiers should be constructed by unambiguous rules considering source, target audience, purpose, and relevant update version. Do not just concatenate arbitrary strings and assume collisions are impossible.

## 6. Routing to the right person and right scope

### Recipient sources must be managed

On-call schedules, contact groups, or directories must have owners and change history. Handle:

- Shift changes while notification is pending.
- Recipient disabled or removed from role.
- Address unverified or no longer active.
- Empty recipient group.
- Unconfigured escalation role.
- Contact channel changed or failing.

Per the example, recipients must be checked at resolution time and prior to appropriate send attempts to avoid using stale contacts outside policy.

Send records need to store the versioned routing decision. Do not store only a group name so later schedule edits keep investigators from knowing who was selected.

### Content authorization and detail viewing paths

Someone permitted to know an alert exists may not be permitted to read every record or tenant inside the alert.

Sending only ID, severity, and instructions to enter the system to view details per permissions may suffice. Links must not become a data access mechanism merely because someone possesses the URL.

When someone belongs to multiple groups or tenants, check content and permissions per scope rather than assuming an internal notification may carry all information.

### Distinguishing requester from recipient

In account recovery flows, the destination address must come from verified channels per policy. Do not take an arbitrary recipient parameter in the request to decide where recovery tokens go.

For contact-info changes, decide separately whether to notify the old channel, new channel, or both, at which stage, and after which verification step. Do not blindly apply on-call alert routing to this flow.

## 7. Delivery states and evidence

States should describe what is known without making outcomes stronger than the evidence.

| State or observation | How to interpret |
| --- | --- |
| CREATED | Logical notification and linked source exist |
| QUEUED | Durable send job exists per design |
| ATTEMPTING | A send attempt is underway |
| PROVIDER_ACCEPTED | Provider accepted request, insufficient to prove arrival at recipient |
| AVAILABLE_AT_DESTINATION | Evidence exists meeting destination availability definition |
| FAILED | Failure outcome exists per contract |
| UNKNOWN | Insufficient evidence to know final outcome |
| EXPIRED | Expired per policy, do not keep acting as if notification is fresh |

Responsibility acknowledgment status must be tracked separately, such as unacknowledged or acknowledged. Incident closed is also a distinct state.

Someone may acknowledge from the UI after learning about the alert via another channel while primary channel callbacks are lost. Valid acknowledgment does not fabricate evidence that the primary channel delivered on time.

### Callbacks also need verification

Provider outcomes must be verified per the integration contract:

- Origin and integrity.
- Exact correlation to notification, attempt, and recipient.
- Outcome type and timestamp.
- Handling duplicates or out-of-order arrivals.
- Anti-replay or anti-spoofing conditions per spec.

Delivery callbacks must not be treated as responder acknowledgment actions. An email open signal or link preview also does not replace accepting responsibility.

If a callback arrives late, the system should not regress from "available at destination" back to "pending" merely because receipt order differed from actual order. Update rules must be defined and tested.

## 8. Responsibility acknowledgment and escalation

### Acknowledgment requires clear principal and intent

A valid acknowledgment must bind to:

- Exact alert or work scope.
- Authenticated identity.
- Authority to accept responsibility in the relevant scope.
- Durably stored timestamp and state.
- Concurrency rules when multiple responders acknowledge together.

Someone guessing an alertId must not be able to acknowledge on behalf of the on-call role. Opening a detail link should also not automatically accept responsibility.

Automated link previews or content prefetches by email security tools must not make the system record a human acknowledgment. State-changing actions must be designed and protected with appropriate authentication, authorization, and request integrity mechanisms.

### Deadlines must not drift per send attempt

Under NOTIF-ACK-04, the escalation milestone is t0 plus 300 seconds. Retries, provider switches, or delivery delays do not restart the clock.

If the acknowledgment timer starts only after the provider reports delivery without a total bound, a stuck notification could never escalate.

At the deadline, the coordinator must evaluate valid acknowledgments against the authoritative state source. Do not let an arrived delivery callback substitute for that condition.

### Concurrency and late acknowledgments

If acknowledgment and escalation tasks race, clear ordering or consistency rules are needed. Looking at two identical timestamps alone may not reveal which operation committed first.

For the example:

- Valid acknowledgment committed before the deadline decision executes prevents creating a missing-acknowledgment escalation.
- Once escalation is validly established, a late acknowledgment does not erase the overdue record.
- Initial escalation still executes per requirement; content reflects latest state so it does not falsely state nobody accepted.
- Subsequent reminders, if any, must follow confirmed stop or update policies.
- Resending the same acknowledgment does not create multiple accountable owners outside policy.

Decision order and rationale must be recorded. Never cancel a pending task to make missed-deadline evidence vanish.

### Escalate to whom?

The escalation role must have a configuration and accountable people, such as the incident coordination lead in the example. Do not merely resend to the same unstaffed group and call it escalated.

Check empty escalation groups, bad contacts, shift changes, and alert view permissions. If unresolvable, preserve error state and trigger the appropriate monitoring path.

## 9. Retries, deduplication, and secondary channels

### Retries for delivery failure differ from reminders for missing acknowledgment

Two scenarios have different causes:

| Scenario | Handling to specify |
| --- | --- |
| Channel call errors or times out | Retry delivery per schedule and overall deadline |
| Provider accepted yet no final result | Monitor status, handle unknown, and reconcile per contract |
| Notification available yet unacknowledged | Remind or escalate per accountability policy |
| Material content update occurs | Create update version and re-acknowledgment rules if any |

Do not resend every few seconds solely because on-call has not clicked acknowledge. Nor stop tracking merely because the provider accepted the request.

### Timeout does not mean no side effect

A send attempt may have been processed by the destination while the response was lost. Retrying with a new logical notification can create duplicate copies.

Per example requirements:

- Preserve notificationId across resends for the same purpose.
- Each attempt has a distinct attemptId.
- States and evidence link back to the same logical notification.
- Channels or destinations supporting deduplication must use that exact contract.
- For the example's internal inbox, retries do not create duplicate logical items.

Do not assume exact-once email or SMS can be guaranteed across every provider merely by assigning an ID in the app. Define guarantee boundaries and destination capabilities.

### Retry schedules must have an overall bound

The example's 3-attempt schedule applies only while delivery is still needed and within policy. Each attempt needs timeout, continue/stop reason, and evidence.

Do not let infinite retries starve queues or push back escalation deadlines. Other policy versions may use backoff and jitter, yet time and load bounds must be verifiable.

### Where must secondary channels be independent?

Two differently named channels can still share the same provider, contact directory, or infrastructure zone. Analyze which failures the secondary channel actually mitigates.

When all paths fail, accurate outcomes are undelivered, failed, or unknown per evidence, paired with monitoring actions. Never flip to success merely because retry limits completed.

When both primary and secondary channels run, reports must keep per-channel status and logical notification status. A secondary channel succeeding does not make the earlier primary channel delivery meet SLA.

## 10. Content, security, and actions from notifications

### Send sufficient information for the purpose

For an unverified high-severity alert, content may include:

- Alert ID and severity.
- "Verification needed" status.
- Relevant timestamp and scope recipients are permitted to know.
- Instructions to inspect details in-system.
- Intake action and attention deadline.
- Relevant support or escalation role.

Do not use a template claiming "compromised" when the source shows only a detection threshold crossed.

Data must be controlled across subjects, previews, push notifications, bodies, and attachments. Redacting part of the detail page does not fix a subject line leaking info.

### Content profiles by channel and recipient

Channels may display on lock screens or be forwarded. Confirm which fields may appear there instead of defaulting to sending all internal info.

Event data must pass through controlled templates. User-supplied content must not inject extra recipients, headers, active markup, or links to attacker-chosen destinations.

Base link URLs and navigation rules must come from trusted configurations. Upon entering the system, the server must still authenticate and authorize; notification links do not replace access permissions.

### Distinguishing informational notifications from verification messages

NOTIF-DATA-06 forbids secrets in the example's alert notifications. That does not mean a properly designed verification flow may never send OTPs or recovery tokens.

Verification messages need dedicated profiles with confirmed purpose, recipient, channel, lifetime, and usage method. Single-action tokens must be strictly scoped to their purpose and excluded from accompanying logs or incident notifications.

Do not put session tokens or passwords into content to "help recipients act quickly." Action links also need appropriate usage rules, expiration, and protection, not merely unpredictability.

### Do not send wrong messages on account changes

When changing passwords, MFA factors, or contacts, verify notifications reflect only committed transactions. For channels currently being changed, dedicated verification and notification policies are needed.

Notifications can help users detect unwanted activity, yet do not replace authentication, approval, or permission revocation in the change flow.

## 11. Anti-abuse and preventing recipient overload

Notifications can become noise or an abuse tool if others can trigger excessive send jobs.

Consider:

- Repeated recovery requests.
- Duplicate events or incidents spawning many identical alerts.
- One tenant starving send resources of other tenants.
- Requests deliberately targeting out-of-scope recipients.
- Source data crafting misleading or authoritative-looking content.
- Provider errors causing retry storms.

Controls may include quotas, grouping, source rate limits, and prioritization. However, every measure must keep clear which requirements remain guaranteed.

For example, do not silently drop high-severity alerts when a shared quota hits while reporting all notifications handled. Explicit states, priority policies, counts of held/dropped items, and operational actions are required.

Grouping updates reduces noise, yet must not hide severity changes, new tenants, or unacknowledged jobs.

Notifications throttled for anti-abuse must also be distinguished from delivery failures. Both causes have different owners and handling.

## 12. Test cases for notification requirements

### 12.1. Normal flow

**ID:** TC-NOTIF-NORMAL-001.  
**Requirements:** NOTIF-TRIGGER-01@1 through NOTIF-AUDIT-07@1 as applicable.

**Preconditions:**

- Valid on-call role and test inbox exist.
- Recipient is permitted to know about the alert.
- Pipeline, on-call schedule, and time source operate.
- No stale jobs with the same identifier pollute results.

**Steps:**

1. Create and durably store a high-severity alert.
2. Capture t0, alertId, and policy version.
3. Observe notification job and routing decision.
4. Track send attempt and outcome.
5. Verify notification availability in destination inbox.
6. Log in as valid on-call responder and acknowledge before deadline.
7. Observe past escalation deadline.
8. Reconcile logs, content, and logical notification count.

**Expected results:**

- Notification ties to exact source and routes within scope.
- Meets availability milestone within at most 120 seconds.
- Content reflects accurate status and contains no forbidden data.
- Acknowledgment stored with accurate principal and timestamp.
- No missing-acknowledgment escalation occurs when acknowledged on time.
- Resends or duplicate callbacks create no extra logical notifications or fake ownership.

An illustrative timeline: t0 at second 0, send starts at second 8, provider accepts at second 10, notification available at second 50, and responder acknowledges at second 180. Each milestone needs separate evidence; they are not one single timestamp.

### 12.2. Primary channel failure and no acknowledgment

**ID:** TC-NOTIF-ESCALATE-002.

1. Create alert and record t0.
2. Cause primary channel to return errors defined in test contract.
3. Record failure milestone and observe secondary channel attempt.
4. Do not create responder acknowledgment.
5. Let system pass t0 plus 300 seconds.
6. Observe escalation decision and send attempt.
7. Afterward create late acknowledgment and inspect history.

**Expected results:**

- Secondary channel starts within 30-second limit from determined failure milestone.
- No fake acknowledgment arises from provider responses.
- Escalation job created when conditions met.
- Escalation send attempt starts no later than t0 plus 330 seconds.
- Late acknowledgment does not erase overdue evidence.
- Escalation content reflects updated state.

Deliberately withholding acknowledgment in tests exercises the escalation branch. Technical branch correctness must be separated from human on-time intake metrics.

### 12.3. Scenarios to include additionally

| Scenario | Oracle to verify |
| --- | --- |
| Source transaction rolls back | No notification confirming transaction completion sent |
| Crash after source commit | Notification job not lost per failure model |
| Timeout yet destination received | Retry preserves ID, creates no duplicate logical item at supporting destination |
| Spoofed callback or wrong attemptId | Does not change state like valid outcomes |
| Valid callback duplicated or out of order | Creates no fake outcomes or state regression |
| Successful delivery callback | Does not auto-acknowledge responsibility |
| Unauthorized person knows alertId | Cannot read content or acknowledge outside permissions |
| Automated link preview | Generates no intentional acknowledgment |
| Recipient changes shift or is disabled | Routes per versioned schedule and current rules |
| Empty on-call group | Does not report delivered; error handling and appropriate escalation occur |
| Source data tries overwriting recipient | Does not send outside permitted directory |
| Simultaneous acknowledgment and escalation | Outcome follows commit rules, trail preserved |
| All channels unavailable | Retains accurate state, deadlines, and monitoring |
| New content or template | No data leaks, no out-of-policy change in acknowledgment meaning |

Tests must use fixtures and test destinations. A script sending a request to a provider does not prove recipient workflows, permissions, and acknowledgments are fully verified.

## 13. Measuring time, quality, and evidence

### Keeping milestones separate

| Milestone | Meaning |
| --- | --- |
| t0 | Source durably stored per trigger |
| tq | Send job ready |
| ts | A send attempt starts |
| tp | Provider accepts request |
| td | Notification available at destination per channel definition |
| tack | Valid acknowledgment stored |
| te | Escalation decision established |

In the example:

- Normal delivery SLA measures td − t0.
- Escalation deadline for missing acknowledgment still counts from t0.
- Provider call duration does not substitute for delivery latency.
- Each attempt has its own ts; do not use the last attempt to hide prior wait time.

State clearly which channel or logical notification is being measured. Do not mix secondary channel successes into primary channel success rates.

### Measurability and limitations

Some channels provide only acceptance or contract-defined delivery status without proof the recipient read it. Requirements must match verification capability or add another intake mechanism.

If callbacks never arrive, state may be unknown rather than definitely failed. When reliable observation shows the notification missed its destination deadline, record the corresponding violation.

Multi-system timing needs clock skew control and clear timestamp semantics. Do not treat times self-declared by unverified payloads as sole proof.

### Useful metrics

Track within clear scope and definitions:

- Delivery deadline compliance rate.
- Source-to-destination latency.
- Unknown or failure rates per channel.
- Attempts per logical notification.
- On-time acknowledgment rate.
- Escalation job counts and reasons.
- Incidence of empty on-call groups, bad contacts, or stale config sources.
- Display duplication rates and grouped or throttled notification counts.

Do not report only average durations; inspect deadline breaches and affected recipient groups.

### Evidence packages

Each verification result should bind to requirements, source versions, routing policies, templates, channel configs, test recipients, and builds.

Retain correlation IDs and required states; avoid storing action tokens, full addresses, or sensitive content unnecessarily. Evidence of acknowledgment must contain identity and authority, not merely a boolean flag.

## 14. Maintaining requirements across the development lifecycle

Notifications are easily disrupted by seemingly minor changes:

- Changing trigger events or commit timing.
- Changing providers and callback interpretation.
- Changing templates, languages, or previews.
- Changing directories, on-call schedules, display timezones, or escalation roles.
- Changing detail-view access permissions.
- Changing quotas, timeouts, retries, or grouping policies.
- Restoring from backups with old configs and recipient lists.

These changes need impact analysis and test updates. Even rewording a template can turn a message from "verification needed" into an unsubstantiated definitive claim.

On-call schedules need clear effective timestamps. Interval-based limits must calculate consistently; changing time display settings must not restart escalation clocks.

If quiet hours or maintenance modes exist, define which notification types apply and who approves. Do not let a convenience setting accidentally silence critical security alerts out of policy.

Post-recovery, verify old notifications are not re-sent en masse as fresh events, undelivered jobs are not lost, and removed contacts are not reused.

Historical records must preserve the policy version applied at decision time. Do not evaluate an old send using current configurations alone.

## 15. Common specification errors

| Error | Consequence | Improvement |
| --- | --- | --- |
| "Send immediately to owner" | No oracle | Fix trigger, role, channel, milestone, and failure behavior |
| Provider acceptance treated as delivered | Conclusion exceeds evidence | Define delivery levels per channel |
| Viewed treated as accepted responsibility | Creates fake acknowledgments | Require authenticated and authorized acknowledgment action |
| Resetting deadline after each retry | May never escalate | Keep total bound from fixed source milestone |
| Changing ID on every resend | Creates duplicate logical notifications | Separate notificationId and attemptId |
| Infinite retries | Increases load, cost, and noise | Bounds, deadlines, failure states, and monitoring |
| Primary and secondary share underlying failure | Fallback ineffective | Analyze dependencies per failure model |
| Taking recipients from request | May send wrongly or leak data | Resolve from trusted contact sources |
| Treating link as proof of permission | Outsiders can read or acknowledge | Check permissions server-side |
| Sending full records for responder convenience | Spreads sensitive data | Use minimal content and permissioned references |
| Waiting to approve external notice blocks internal flows | Unintended intake delays | Separate purposes, authorities, and deadlines |
| Deleting history after late acknowledgment | Hides intake gaps | Keep overdue timestamps and decisions |

## 16. Completion criteria for notification requirement specification

A notification requirement set is ready to implement and verify when:

- Triggers tie to semantically accurate source events or states.
- Recipients, permission scope, and contact sources are defined.
- Each channel has suitable delivery definitions and evidence.
- Deadlines have clear start milestones, end milestones, and measurement conditions.
- Retries, timeouts, deduplication, secondary channels, and escalation are specified.
- Responsibility acknowledgment is separated from delivery and incident status.
- Content is constrained by notification type, channel, and permissions.
- Handling exists for empty groups, all-channel failures, and unknown outcomes.
- Tests cover valid, failure, concurrency, permission, and recovery flows.
- Policies, templates, routing, and decisions are version-traceable.
- Reported outcomes do not exceed observation capability.

Good notification requirements connect a security signal to the right person and concrete accountability. Their value lies in proving how far information traveled, how long it took, who accepted the work, and what the system does when that chain is incomplete.
