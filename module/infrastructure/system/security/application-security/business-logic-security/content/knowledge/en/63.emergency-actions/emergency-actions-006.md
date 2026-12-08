# Emergency action notification

## 1. Emergency notification is part of business controls

A system allows on-call staff to freeze an account undergoing takeover, halt bulk refunds, or temporarily disable payouts to limit damage. The ability to act quickly is necessary, yet it also creates a path that an authorized person could abuse: citing an emergency to bypass approval, changing object states, and hiding the action from oversight.

**Emergency action notification** is the mechanism for notifying and tracking accountability during or after an emergency action. This mechanism must ensure valid actions are durably recorded, routed to the right accountable people, and escalated to the next level if unacknowledged.

In business logic security, the goal does not stop at “sending an email”. The goal is to protect the linkage between:

- Who was permitted to perform which action on which object.
- Which state transition the action actually performed and when.
- Who must know, who must acknowledge, and who is permitted to approve or conclude post-execution review.
- What happens when notification channels fail or recipients do not respond.

In this lesson, “notification” means notifying about an application emergency action. Sending a preliminary alert before the action succeeds can be useful, but must be clearly distinguished from notifications confirming an action has taken effect.

### End-to-end scenario

A payment platform has the `FREEZE_PAYOUTS` action, temporarily freezing payouts of a merchant when account takeover is suspected.

Example rules:

1. On-call staff may operate only on merchants within their assigned scope.
2. Freezing requires an incident ID and reason; the server determines emergency permissions.
3. Once the freeze state commits, a durable notification event must exist.
4. The response team and independent supervisor must receive details per policy.
5. If no appropriately authorized person confirms receipt within the prescribed deadline, the system must escalate.
6. Confirming receipt of a notification does not mean approving the action, lifting the freeze, or completing post-execution review.

Durations and roles here are design examples. Each organization must choose them according to potential loss, on-call capacity, and actual incident response workflows.

## 2. Separate action permission, acknowledgement permission, and approval permission

A common logic flaw is treating every operation labeled “emergency” as the same permission. In reality, the following permissions serve distinct purposes:

| Permission | Example | What it does NOT imply |
| --- | --- | --- |
| Execute emergency action | Freeze payouts for an assigned merchant | Does not grant permission to change who supervises |
| View incident details | View data within assigned tenant and scope | Does not grant permission to alter merchant state |
| Confirm receipt (acknowledge) | Take responsibility for handling the notification | Does not automatically approve the executor's decision |
| Approve or post-execution review | Evaluate validity of emergency permission usage | Does not automatically grant permission to lift the freeze |
| Restore operations | Lift freeze when conditions are met | Cannot use having sent a notification as a substitute condition |
| Modify notification routing | Configure on-call teams, fallback channels | Must not erase tracking obligations of actions that already occurred |

If an action strictly requires two approvers before execution, notifying the second person afterward cannot replace the approval step. If policy permits a **break-glass** mechanism—using emergency permissions to act first and review later—that exception must be defined separately with scope and evidence; notification is one part of that exception.

Similarly, an employee receiving an email does not prove they read, accepted, or agreed with it. The system must maintain separate data for each business meaning.

## 3. Business invariants to protect

A business invariant is a condition that must always hold even if a user tampers with requests, calls APIs directly, retries requests, or intentionally triggers failures at exact moments.

### 3.1. Committed actions must have a durable notification obligation

For every successful emergency state transition, the system must have a durably stored action record and corresponding event.

~~~text
EmergencyActionCommitted(actionId, version)
    => ActionRecordExists(actionId, version)
       AND NotificationObligationExists(actionId, version)
~~~

This condition does not mean an email or message arrived instantaneously at commit time. It means the notification obligation cannot be lost simply because the application process crashes after updating the database.

The converse must also be clear: a notification stating “payouts have been frozen” may be generated only from evidence of a committed state transition. If the operation failed, the notification must state it was a failed attempt, never describing it as a completed action.

### 3.2. Clients must not choose supervisors themselves

Clients may submit a reason, incident ID, or suggest additional recipients per policy. Clients must not override mandatory recipients, downgrade severity, disable escalation, or self-assign `ACKNOWLEDGED` status.

Fields such as `notify=false`, `recipientOverride`, `skipSupervisor`, or `severity=LOW` must never become shortcuts merely by appearing in a request. The server must accept only allowlisted fields and compute control decisions itself.

### 3.3. Every read and acknowledgement must match object scope

Having a `notificationId` does not mean having permission to view or acknowledge that notification. Every request must check tenant, business object, on-call group, and current role.

~~~text
canAcknowledge(user, notification)
    = authenticated(user)
      AND sameTenantOrAuthorizedCentralRole(user, notification)
      AND assignedToResponseScope(user, notification)
      AND hasRequiredAcknowledgementRole(user)
      AND meetsIndependenceRule(user, notification.actionActor)
~~~

The final independence rule depends on policy. If policy requires the acknowledger to differ from the executor, the acting account cannot self-acknowledge to silence escalation. If self-acknowledgement is permitted under constrained staffing, the system must still preserve a separate independent post-execution review obligation.

### 3.4. Retries must not create extra actions or alter meaning

The same idempotency key and same business content must return the same action. Reusing a key with different content must be rejected. Key scope must be defined—for example by tenant, requester, and operation type—rather than treating a client-sent key as a globally trusted identifier.

Notification retries must preserve the original event identifier. A redelivered message must not become a new freeze action, a new extension, or a new acknowledgement.

### 3.5. Trails cannot be erased by editing notification routing

Changing on-call schedules or communication channels must not make existing notification obligations disappear. Records must retain the routing policy version, required roles, recipient resolution outcomes, and routing change history.

At delivery time, recipient permissions must still be re-checked. Do not keep sending sensitive data to someone whose permissions were revoked merely because they were once on the rotation. The system must locate a valid substitute or route to a fallback supervisory path.

### 3.6. Confirming receipt must not erase post-execution review obligations

Someone clicking “acknowledged” updates only the acknowledgement state under their authority. It must never automatically:

- Delete the event from the audit log.
- Mark the action as valid.
- Restore the target object's state.
- Cancel all mandatory notifications to remaining roles.
- Close the incident case when post-execution review conditions remain unmet.

## 4. Clear state design

Separate at least three state axes. Merging everything into a single `status` column makes an event like “email sent successfully” accidentally close the entire case.

### 4.1. Business action state

Example of a local action within one database:

~~~text
REQUESTED → AUTHORIZED → APPLIED
                     ↘ REJECTED / FAILED
~~~

`AUTHORIZED` is recorded only after permission and precondition checks. `APPLIED` is recorded only when the corresponding business change has committed.

If an action must call an external system, add states like `PENDING_EXTERNAL` and `CONFIRMED`, with reconciliation. Do not call a request just dispatched to an external system “in effect”. Notification timing must reflect the exact phase: whether the request is pending execution or the outcome is confirmed.

### 4.2. Notification delivery state

This state is usually tracked per delivery attempt or per mandatory route:

~~~mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CLAIMED: Worker holds lease
    CLAIMED --> PROVIDER_ACCEPTED: Provider accepted
    CLAIMED --> RETRY_WAIT: Transient error
    CLAIMED --> UNKNOWN: Outcome unknown after timeout
    CLAIMED --> PENDING: Lease expired
    RETRY_WAIT --> PENDING: Retry time reached
    UNKNOWN --> PENDING: Retry permitted by policy
    UNKNOWN --> PROVIDER_ACCEPTED: Outcome reconciled
    RETRY_WAIT --> NEEDS_INTERVENTION: Retry budget exhausted
    UNKNOWN --> NEEDS_INTERVENTION: Unable to reconcile
    PROVIDER_ACCEPTED --> DELIVERY_CONFIRMED: Delivery proof available
    PROVIDER_ACCEPTED --> NEEDS_INTERVENTION: Delayed delivery failure received
~~~

Not every channel provides `DELIVERY_CONFIRMED` proof. When only an API success response from the provider exists, use the meaning `PROVIDER_ACCEPTED`; do not infer “the on-call person received it”. Leases require expiration and reclamation so a dead worker does not hold records forever.

`NEEDS_INTERVENTION` is a condition requiring handling, not a way to drop delivery responsibility. An aggregator worker can still try a fallback channel or create a manual intervention task.

### 4.3. Accountability handling state

~~~text
UNACKNOWLEDGED → ACKNOWLEDGED → REVIEW_PENDING → REVIEW_COMPLETED
~~~

This is a simple workflow example. If multiple roles must acknowledge, store state per obligation; one acknowledgement from the response team does not replace an independent supervisor.

Escalation may occur multiple times while valid acknowledgement is missing, so store escalations as events with level, timestamp, and recipients. Do not force it into a single state that precludes sending via another route.

An action can simultaneously be `APPLIED`, one channel `RETRY_WAIT`, and the acknowledgement obligation `UNACKNOWLEDGED`. This combination must be visible so operators see that the action took effect while notification delivery is having issues.

## 5. Connecting transactions to notifications with a transactional outbox

### 5.1. The dangerous gap of direct sending

Both implementations below are flawed:

~~~text
Approach A: Update merchant → commit → send notification
                                        ↑ process can crash before this step

Approach B: Send notification → update merchant → commit
                                                  ↑ transaction may roll back
~~~

Approach A can lose notifications. Approach B can send a message asserting something that never happened. Calling an email API inside a database transaction also does not make the external API roll back with the database, while holding locks too long.

When the action and data live in the same database, a **transactional outbox** closes the recording gap: state changes, audit record, notification obligation, and outbox event are written in the same transaction. A separate worker reads committed events to send notifications.

~~~mermaid
sequenceDiagram
    actor Operator as On-call Staff
    participant API as Emergency API
    participant DB as Database
    participant Worker as Notification worker
    participant Channel as Notification channel
    actor Responder as Recipient

    Operator->>API: Freeze request + idempotency key
    API->>DB: Begin transaction, check and lock required data
    API->>DB: Write state, action record, obligation, outbox
    DB-->>API: Commit succeeded
    API-->>Operator: actionId + APPLIED state
    Worker->>DB: Claim committed event via lease
    Worker->>Channel: Send notification with stable eventId
    Channel-->>Worker: Accept or return error
    Worker->>DB: Save delivery attempt result
    Responder->>API: Acknowledge via authenticated session
    API->>DB: Check permission and record acknowledgement
~~~

The outbox prevents losing obligations on commit. It does not guarantee an email is delivered exactly once, does not replace authorization checks, and does not by itself resolve action failures on external systems.

### 5.2. Pseudocode for transaction boundaries

The snippet below is Java-style pseudocode showing control ordering. Repository, lock, and transaction functions must be implemented for the real DBMS.

~~~java
ActionResult freezePayouts(Actor actor, FreezeCommand command) {
    return transaction.execute(() -> {
        TenantId tenantId = authorization.resolveTenant(actor);
        authorization.requireEmergencyScope(actor, tenantId);
        validation.requireIncidentAndReason(command);

        // Key is bound to tenant, actor, and operation type.
        // Database must have a unique constraint to handle concurrent requests.
        IdempotencySlot slot = idempotency.claimOrLoad(
            tenantId, actor.id(), "FREEZE_PAYOUTS",
            command.idempotencyKey(), command.semanticFingerprint()
        );
        if (slot.isCompleted()) {
            authorization.requireCanViewAction(actor, slot.actionId());
            return slot.previousResult();
        }

        Merchant merchant = merchants.lockByTenantAndId(
            tenantId, command.merchantId()
        );
        authorization.requireCanFreeze(actor, merchant);
        policy.requireAllowedTransition(merchant, command);

        // Apply rule preventing recreating the same transition
        // with another key; do not create a new action when merchant is already frozen.
        merchant.freezePayouts();
        ActionRecord action = actions.recordApplied(
            actor, merchant, command.incidentId(), command.reason()
        );
        audit.recordEmergencyAction(action);

        // Snapshot routing policy and obligations; resolving on-call responders
        // and final permission checks occur at notification delivery time.
        NotificationObligation obligation = obligations.create(
            action, routingPolicy.snapshotFor(action)
        );
        outbox.append(EmergencyActionApplied.from(action, obligation));

        ActionResult result = ActionResult.applied(action.id());
        idempotency.complete(slot, action.id(), result);
        return result;
    });
}
~~~

`claimOrLoad` must compare fingerprints, handle concurrency conflicts, and return a completed result only when the transaction containing the action has committed. Never rely solely on an in-memory cache for idempotency protection. If the same key has a different payload, return a conflict error per API contract without executing the second payload.

The transaction ensures the action does not commit if recording the obligation and outbox fails. When the database itself has an outage, the system needs a predefined alternative emergency procedure—such as acting on an independent control plane with its own incident record. Do not silently skip recording to continue through this API.

Conversely, when the database committed but the notification provider is failing, do not automatically roll back the freeze to “match” delivery status. The system keeps the protective measure, retries, and switches channels per policy. These two failure scenarios have different business meanings.

### 5.3. Useful data constraints

The keys below illustrate semantics to protect, not a universal schema for all systems:

| Unique constraint | Meaning |
| --- | --- |
| `(tenant_id, actor_id, operation, idempotency_key)` | Prevent a business request from re-executing within the same scope |
| `(tenant_id, action_id, action_version, event_type)` | Prevent creating multiple root events for the same state transition |
| `(event_id, obligation_id, recipient_id, channel, generation)` | Distinguish one logical delivery from retries and new escalation generations |
| `(obligation_id, acknowledgement_role, responder_id)` | Prevent duplicate acknowledgement records caused by retries |
| `(obligation_id, escalation_level)` | Prevent multiple schedulers from creating the same escalation level |

If only one person is permitted to take responsibility in a role, add a conditional update or corresponding constraint on the responsibility slot. Keying acknowledgement solely by the acknowledger does not stop two people from claiming the same slot.

Idempotency key retention must last long enough for the retry window. Once keys expire, state machines and business constraints must still prevent recreating an invalid transition.

## 6. Notification content and safe routing

### 6.1. Content sufficient to act without exposing excess data

An internal event may contain the following fields:

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt_7bc12",
  "eventType": "EmergencyActionApplied",
  "actionId": "act_92d31",
  "actionVersion": 1,
  "tenantId": "tenant_42",
  "actionType": "FREEZE_PAYOUTS",
  "targetType": "MERCHANT",
  "targetId": "merchant_314",
  "actorId": "operator_18",
  "occurredAt": "2026-11-22T02:15:00Z",
  "incidentId": "incident_781",
  "reasonCode": "SUSPECTED_ACCOUNT_TAKEOVER",
  "beforeState": "PAYOUTS_ENABLED",
  "afterState": "PAYOUTS_FROZEN",
  "severity": "HIGH",
  "routingPolicyVersion": "emergency-routing-v4",
  "obligationId": "obl_51a0"
}
~~~

This is an internal envelope. When sending to email, chat, or external systems, construct content matching the channel's and recipient's permissions. Never forward the entire event to every channel.

A concise notification may contain:

~~~text
[EMERGENCY] Payouts have been frozen

Action: act_92d31
Target: merchant_314, per permitted visibility scope
Effective at: 2026-11-22 09:15, UTC+07:00
Incident ID: incident_781
Acknowledgement status: Unacknowledged
Acknowledgement deadline: 2026-11-22 09:20, UTC+07:00

Open the case on the response portal to view details and confirm receipt.
~~~

Never include passwords, tokens, cookies, full customer profiles, or sensitive payment data in messages. Free-text reasons may contain sensitive data or injection characters; enforce length limits, escape for the target format, and prevent content from triggering mass mentions, spoofing action buttons, or injecting email headers.

Timestamps should be stored using unified server-recorded instants; UIs display an explicit timezone. Never take deadlines from the browser's clock or client-declared timestamps.

### 6.2. Server-side policy routing

Routing inputs typically include action type, tenant, object scope, server-computed severity, and on-call schedule. The server creates obligations for required roles and resolves current on-call individuals.

Example:

| Obligation type | Primary recipient | If unresolvable |
| --- | --- | --- |
| Response acknowledgement | On-call team assigned to tenant | Authorized central on-call team |
| Independent oversight | Risk manager or post-execution reviewer | Fallback oversight route |
| Operational tracking | Operations center with appropriate permissions | Routing incident queue |

Having no valid on-call responder is a configuration or operational error that must remain visible. Never mark “sent” by sending to the acting operator or an unmonitored default mailbox.

Editing routing policies requires separate authorization, history retention, and proportionate independent controls. If an executor can switch the supervisor to themselves and then act, the independence rule is defeated at configuration time.

### 6.3. Links in notifications must lead to authorization checks

Links should point to the response portal on a trusted configured origin. Upon opening, the system authenticates and checks object-level authorization server-side.

Do not construct URLs from `Host` headers or arbitrary URLs sent by requests. Never use `GET` link opens to perform acknowledgement; email scanners and browsers may prefetch URLs before the user clicks. Acknowledgement requires a state-changing request with CSRF protection when using session cookies, plus current permission and state checks.

If using tokenized links for a specific flow, limit token purpose, lifetime, and scope, and avoid exposing them in logs or unintended forwards. For accountable acknowledgement actions, identity of the acting person is still required; possessing a link alone is not sufficient authority.

### 6.4. Internal notifications and customer notifications are separate obligations

Internal notifications to the response team should not be conflated with emails sent to account owners. When a customer account may have suffered takeover, sending investigation details to an address controlled by the attacker can expose response measures.

Policy must separately define content, timing, and verification channels for customers. Delaying external customer communication per response protocol must never become a reason to turn off internal notifications or erase trails.

## 7. Retries, deduplication, and unknown outcomes

### 7.1. Expect duplicate delivery

Suppose a worker delivers successfully to the provider and crashes before writing the result to the database. After the lease expires, another worker sends again.

This is a gap that a `sent=true` flag cannot solve. Practical designs allow redelivery while controlling duplicate side effects:

1. Keep `eventId` stable across retries.
2. Give each call its own `attemptId` for investigation and latency tracking.
3. Use the provider's idempotency key if supported with matching semantics.
4. Use stable logical delivery keys to avoid spawning multiple jobs with the same meaning.
5. Display consistent `actionId` so recipients recognize messages referring to the same action.
6. Make acknowledgement endpoints idempotent under accountability rules.

Never promise “exactly once” across all email, webhooks, and human interactions if the infrastructure lacks that guarantee.

### 7.2. Bounded retries with an escape hatch

Transient errors can be retried with exponential backoff and jitter to prevent thundering herds. Configuration or invalid-recipient errors should route to config repair or fallback channels rather than retrying the same broken address forever.

When retry budget is exhausted, the record must appear in an intervention queue with an owner and replay capability. Replays preserve the original event and record who requested the replay; never rewrite the action timestamp to make latency look shorter.

Provider timeouts yield unknown outcomes. Reconcile via provider identifiers or resend under a duplicate-tolerant policy. Never assume definite failure, and never blindly mark delivered.

### 7.3. Callbacks are also an attack surface

A provider callback reporting “delivered” updates only delivery status. It must never acknowledge on behalf of a human, approve an action, or close an incident.

The system must verify callback origin using the provider's mechanism, check integrity and freshness, and prevent replay by event identifier. Correlate callbacks to known dispatches in the exact tenant and handle duplicate or out-of-order callbacks via conditional state transitions.

Never accept an arbitrary `actionId` from a callback to directly update business records. If the provider supports configurable webhook URLs, only authorized administrators may edit targets; never let users pass arbitrary URLs in emergency requests causing the server to exfiltrate data.

## 8. Acknowledgement and escalation

### 8.1. Deadlines start from the business event

For notifications about an effective action, deadlines should be measured from the commit or effective confirmation timestamp recorded by the system, per policy. Do not restart the clock whenever a worker retries or switches channels.

Internal policy example:

| Milestone from action effective time | Condition and handling |
| --- | --- |
| As soon as event is ready | Send response and oversight obligations via permitted channels |
| After 2 minutes | If no delivery proof per channel criteria, try fallback route |
| After 5 minutes | If no authorized acknowledgement, escalate to shift lead |
| After 15 minutes | If still unacknowledged, open operational intervention task and page per on-call procedure |
| After acknowledgement | Track handling and post-execution review under separate deadlines |

These are illustrative milestones. They are not universal standards for all systems. Channels lacking delivery proof remain subject to acknowledgement deadlines; never wait indefinitely in “provider accepted”.

### 8.2. Acknowledgement must re-check permission at execution time

Illustrative endpoint:

~~~http
POST /emergency-actions/act_92d31/acknowledgements
Content-Type: application/json

{
  "obligationId": "obl_51a0",
  "expectedVersion": 3
}
~~~

Acknowledger identity, role, tenant, and timestamp come from the authenticated session and server data. Never let the client send `responderId`, `acknowledgedAt`, or `approved=true` to write straight into the record.

The server must check:

- Action and obligation exist, link validly to each other, and fall within the caller's scope.
- Caller meets role and independence rules at the current time.
- Obligation still allows claiming responsibility; if another person already claimed it, apply clear handoff rules.
- Version still matches or request is a valid retry eligible to return the prior result.
- Acknowledgement outcome and audit record are persisted consistently.

If an employee's permissions were revoked after receiving the notification, the old link must not let them acknowledge afterward. Retrying after successful acknowledgement must also check permissions before returning potentially sensitive details.

### 8.3. Race between acknowledgement and escalation

A scheduler might read “unacknowledged” right as the on-call person acknowledges. Contention can be reduced via version-conditioned updates, locking the obligation slot, and unique constraints per escalation level.

Even so, an escalation message dispatched right before acknowledgement committed may still arrive late. Content should direct recipients to check current status on the response portal and never treat stale messages as the final source of truth.

Schedulers must distinguish obligations. One person accepting response responsibility may stop escalation for that slot, but must not cancel notifications or deadlines for independent post-execution review.

## 9. Preventing notifications from masking abuse or causing denial of service

### 9.1. Preventing notification storms

A valid account holder might flood requests to desensitize the on-call team to alerts. Controls belong at the right layers:

- Prevent duplicate actions via idempotency and state machines.
- Rate-limit invalid requests per caller and appropriate scope.
- Deduplicate or group identical alerts using stable keys while preserving counts and timestamps.
- Isolate capacity per tenant, prioritizing by server-computed severity.
- Reserve capacity for critical actions and fallback response channels.

Never merely slap a rate limit on the worker and silently drop valid events over threshold. When aggregating multiple events into one notification, each action must still link to the summary notification and keep its corresponding tracking obligation.

Client-declared severity must never solely dictate queue priority; otherwise, an attacker can promote all requests to critical.

### 9.2. Do not let mutes or maintenance windows delete obligations

Muting a chat channel must not mean foregoing oversight of emergency actions. Maintenance windows need configured alternate routes, expiration timestamps, and change history.

Notification suppression flags must have narrow scope, explicit expiration, and cannot be arbitrarily toggled by the same operator inside an action request. Events must still be durably recorded even while one channel is temporarily offline.

### 9.3. Monitor the notification system from an independent path

If the “notification worker is dead” alert travels only through that same worker, outages can go unseen. Monitor outbox lag, heartbeats, intervention queues, and overdue obligations externally from the sending process.

Every path need not use completely separate infrastructure, yet the design must identify common failure points and an intervention method when the primary path goes down.

## 10. Audit, metrics, and reconciliation

### 10.1. Evidence to retain

Records should link from the action to every delivery attempt and acknowledgement:

~~~text
actionId
  ├── Authorization decision + reason + incident ID + before/after state
  ├── eventId + commit timestamp + schema version
  ├── obligationId + mandatory roles + policy version
  │     ├── deliveryId + recipient + channel + attemptId + outcome
  │     ├── escalationLevel + timestamp + additional route
  │     └── acknowledgement + acknowledger + timestamp + version
  └── Post-execution review outcome or separately controlled recovery action
~~~

Audit records must be protected against editing or deletion by someone holding only emergency execution permissions. Append-only storage and tamper-detection mechanisms can be used per system needs. Never claim a table named `audit_log` is inherently tamper-proof.

Read authorization, retention limits, and personal data inside audit logs also need policy. Never log confirmation tokens or secrets merely for troubleshooting convenience.

### 10.2. Metrics reflecting business outcomes

Useful metrics include:

- Count of `APPLIED` actions missing a corresponding obligation or event; expected value is zero.
- Age of oldest unprocessed outbox event and latency split by tenant and severity.
- Time from effective timestamp to provider acceptance, delivery proof if available, and valid acknowledgement.
- Overdue unacknowledged obligations, split by role and on-call route.
- Count of records needing intervention, unverified callbacks, and routing errors.
- Redelivery rate, manual replays, and alert aggregation ratio.

“API send returned 99% success” does not prove the on-call team saw and handled the incident. Monitor the entire accountability chain post-send.

### 10.3. Reconciliation to detect omissions

A reconciliation job can compare emergency state transitions against action records, outbox entries, and obligations. This helps catch direct admin interventions, migration errors, or logic bugs that bypassed application constraints.

If an action lacks an event, create a traceable recovery event referencing the original evidence and keeping discovery timestamp separate from action timestamp. Never fabricate timestamps as if the notification had always existed.

Reconciliation is an added detective layer; it does not replace transactions and data constraints on the primary path.

## 11. Logic attack test scenarios

Tests must verify invariants and persisted data evidence, not just HTTP 2xx status codes.

| Scenario | Trigger | Result to prove |
| --- | --- | --- |
| Disable notifications via request | Send `notify=false`, self-chosen recipient, or low severity | Server rejects or ignores disallowed fields; mandatory obligation still exists |
| Cross-tenant access | Swap `merchantId`, `actionId`, or `obligationId` to another tenant | Cannot read, acknowledge, or mutate unauthorized data |
| Bypass approval | Call emergency API directly when policy disallows exception | Not executed; sending notification cannot substitute for approval |
| Transaction rollback | Inject error after changing state but before commit | No new state or applied confirmation event is committed |
| Crash after commit | Stop process before worker sends | Obligation and outbox remain intact; another worker picks up processing |
| Crash after send | Provider accepts before worker saves outcome | May redeliver; creates no new action or root obligation |
| Concurrent requests | Send same key and same payload across multiple connections | Only one transition; requests receive result or conflict per contract |
| Misuse key across payloads | Send same key with different merchant or content | New payload rejected; never returns mismatched result as valid |
| New key to repeat action | Send multiple keys for an already-frozen merchant | State machine blocks duplicate transition per policy |
| Self-acknowledge to silence oversight | Executor acknowledges slot requiring independence | Rejected; oversight obligation remains active |
| Recently revoked permission | Receive alert, lose permission, then open ack link | Current permission checked; unauthorized acknowledgement blocked |
| Link scanner prefetch | Hit URL in email with `GET` | Does not mutate acknowledgement state |
| Spoofed or replayed callback | Send unauthenticated callback or replay old callback | Does not fake delivery state or acknowledge on behalf of human |
| Empty on-call schedule | No valid recipient resolved | Routes to fallback or creates intervention; never marks falsely complete |
| Primary channel timeout or failure | Simulate unknown outcome or prolonged failure | Retries, reconciliation, and fallback preserve original deadline |
| Race to claim responsibility | Two people acknowledge same slot simultaneously | Enforces single- or multi-owner rule; no lost audit |
| Escalation race | Scheduler runs simultaneously with acknowledgement | Does not duplicate same level; never regresses acknowledged state |
| Notification storm | Flood valid and invalid requests across multiple tenants | Preserves valid event trails and priority capacity; no single tenant starves pipeline |
| Intentional route tampering | Change supervisor, mute channel, then execute action | Config controls and history detect behavior; obligations do not vanish |

For transactions, idempotency, and leases, integration tests on a real database carry higher value than mocking repositories. For delivery failures, control exact worker crash points, timeouts, and delayed callbacks to observe duplicate-prone gaps accurately.

A practical criterion: after each scenario, data must answer which action took effect, which obligations remain open, who took accountability, and why the system allowed that transition.

## 12. Runbook when notification channels fail

When queue backlog grows or obligations go overdue, operators need a clear procedure:

1. Determine impact scope via outbox age, tenant, action type, and unacknowledged obligations.
2. Check which actions already took effect; never ask users to repeat an action solely to trigger another notification.
3. Switch to permitted fallback routes or contact on-call staff manually per procedure, supplying only minimum data.
4. Record who contacted, timestamp, verified recipient, and action reference; distinguish manual contact logs from in-app acknowledgements.
5. Restore workers and replay original events, keeping identifiers and delivery history for deduplication.
6. Reconcile mandatory obligations, continue escalating unmet obligations, and complete post-execution review under separate authority.

Never bulk-edit records to `DELIVERED` or `ACKNOWLEDGED` just to turn dashboards green. If manual acknowledgement entry is allowed, require separate permission and evidence of identity, timestamp, and verification method.

A design meets its goal when emergency actions can execute under proper authority and state, while being unable to silently escape oversight due to process crashes, client request tampering, redelivered messages, or someone trying to acknowledge on behalf of an independent role. Notification fulfills its control role only when bound to verifiable obligations, identities, and handling workflows.
