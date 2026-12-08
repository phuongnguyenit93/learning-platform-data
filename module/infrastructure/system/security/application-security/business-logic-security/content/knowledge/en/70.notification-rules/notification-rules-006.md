# Notification delivery failure — Handling notification delivery failures without breaking business logic

## 1. Notification delivery failure does not equal transaction failure

A refund has been confirmed as successful, but the result notification email times out. If the application handles this by issuing the refund again to "re-run the whole flow", the customer could receive the money twice. If the system reverts the refund to failed, internal data no longer reflects the external effect that already occurred.

Conversely, failing to send an approval-request email does not mean the request was approved. You cannot skip the decision step merely because the authorized person did not receive the notification.

In the Notification Rules chapter of the business-logic security module, **notification delivery failure** is the management of state, retries, and recovery when email, SMS, push, or integrated notification channels fail to deliver content to the confirmation level required by policy. Handling must preserve business invariants, object-level authorization, and the boundary between business transactions and notification delivery.

After this lesson, learners will be able to:

- Distinguish definite failures, transient interruptions, and unknown delivery outcomes.
- Design delivery states that do not corrupt refund, approval, or verification states.
- Combine transactions, outbox, idempotency, and bounded retries.
- Handle callbacks, channel failover, and dead-letter queues under current permissions.
- Test outcome-loss points and race conditions beyond mocking a send function that returns an error.

## 2. First know what role the notification plays

Not every notification has the same relationship to business logic.

| Role | Example | When delivery fails |
|---|---|---|
| Report an already-occurred outcome | Refund-succeeded email | Keep the refund result; re-handle notification delivery |
| Invite the next step | Notice that a request is awaiting approval | Request remains pending; remind or reassign per policy |
| Carry verification data | Time-limited verification code or link | No verification proof yet; do not auto-activate the account |
| Security alert | Contact-information change notice | Track alert obligation and escalate; do not skip other security checks |
| Explicitly defined delivery condition | Workflow requires provider acceptance or user confirmation | Hold waiting state at the required evidence level |

If a business step depends on a notification, define the exact condition: send intent recorded, provider accepted, channel reported delivered, or user confirmed via an authoritative flow. Those levels are not equivalent.

Do not use a generic `notificationSuccess` flag to decide all subsequent steps. In this lesson's refund example, the outcome notification is not a precondition for the refund to take effect; whereas approval remains a separate mandatory decision before the action requiring approval.

## 3. Invariants when delivery fails

1. Notification failures do not re-execute completed business effects.
2. Delivery receipts, email opens, or link clicks do not themselves become approval decisions or identity verification.
3. Send content only to recipients, tenants, and channels currently eligible under applicable policy.
4. One business event does not spawn infinite notification intents from retries or replays.
5. Retrying the same send operation must preserve identity and content consistent with provider guarantees.
6. Unknown outcomes are never converted into "definitely not sent" merely because deadlines or leases expired.
7. Expired, revoked, or obsolete notifications must not be resent unconditionally from failure queues.
8. Retries, channel failovers, and manual operations are all subject to quotas and auditing.
9. Infrastructure failures must not bypass approval steps, object-level permissions, or state conditions.

These invariants must be enforced in domain services, event ingestion, and dispatch points. Putting them in operational docs while skipping them in workers still leaves abuse paths open.

## 4. Classifying failures by what is known

### 4.1. Basic decision table

| Situation | Certainty level | Appropriate behavior |
|---|---|---|
| Template missing required variable | No valid content to send yet | Stop preparation; fix data or template per permissions |
| Recipient address no longer eligible | Must not send to current destination | Block or re-resolve recipient per policy |
| Provider confirms non-acceptance due to transient error | Evidence that this operation was not received | Schedule bounded retry |
| Provider issues final rejection | Cannot send via this operation/destination | Terminate branch, evaluate channel switch or alternate handling |
| Request sent but response lost | May already have been accepted | Record unknown, look up or retry under idempotency protocol |
| Provider returns accepted | Only known to have accepted processing responsibility per contract | Wait for receipt if policy requires higher delivery assurance |
| Provider reports valid hard bounce | Destination/operation undeliverable per channel evidence | Update outcome and scoped suppression appropriately |
| Worker crashes after provider accepts | Internal system may not know outcome yet | Recover the same operation; do not create a new send |

Do not classify solely by HTTP status code. A 5xx can occur after the provider already received the content; a 2xx may only mean accepted. For 429 or other transient errors, treat them as definitely unaccepted only if the provider contract genuinely guarantees that.

### 4.2. Timeouts and connection drops do not recall sent messages

```text
Worker sends request
    → provider receives and queues email
    → response lost
    → worker times out
    → email may still reach recipient
```

Closing a socket, hitting a deadline, or the user leaving a page does not stop provider processing. Therefore, an unknown-outcome state and sufficient identifiers for reconciliation are required.

## 5. Separate three layers of identity and state

### 5.1. Notification intent

Notification intent answers: what does the system need to notify, to which subject, and for which event?

A key can be:

```text
(tenantId, businessEventId, recipientSubjectId, notificationPurpose)
```

If policy permits actively sending across multiple channels, corresponding deliveries are managed beneath this intent. If choosing one channel with failover, the intent stores the selection plan and failover conditions.

A durable unique constraint prevents two consumers from creating two identical intents. If a source can emit the same business transition with different event IDs, a transition identifier or corresponding invariant is needed; deduplicating solely by event ID string will not recognize them as the same fact.

### 5.2. Dispatch operation to the provider

A **dispatch operation** binds to a provider, provider account, channel, recipient reference, content revision, and idempotency key. Attributes affecting the external effect must remain immutable within the same operation.

If content or recipient changes, do not reuse the same key in ways violating the provider contract. Decide whether a new operation may be created after checking old state and duplicate-prevention policy.

### 5.3. Network attempts

One dispatch may have multiple **network attempts**. Each call gets its own identifier for observability, without creating a new idempotency key merely for retrying.

```text
Notification intent N-91
    └── Dispatch D-17: email via provider P, content H
            ├── Attempt A-1: timeout
            └── Attempt A-2: same key and content, per permitted protocol
```

Separating these layers distinguishes "new notification" from "retrying the same send operation". It also prevents audits from mistaking three HTTP requests for three independent notification obligations.

## 6. State machine of a dispatch

```mermaid
stateDiagram-v2
    [*] --> PREPARED: Content and destination eligible
    PREPARED --> DISPATCHING: Durable send command recorded
    PREPARED --> SUPPRESSED: No longer permitted to send
    PREPARED --> EXPIRED: No longer valuable to send
    DISPATCHING --> ACCEPTED: Provider confirmed acceptance
    DISPATCHING --> RETRY_WAIT: Confirmed unaccepted and retryable
    DISPATCHING --> DELIVERY_UNKNOWN: Possibly accepted but outcome lost
    DISPATCHING --> FAILED_FINAL: Final rejection
    RETRY_WAIT --> PREPARED: Due and still eligible
    RETRY_WAIT --> EXPIRED: Business deadline expired
    DELIVERY_UNKNOWN --> ACCEPTED: Lookup confirms acceptance
    DELIVERY_UNKNOWN --> DELIVERED: Receipt confirms delivery level
    DELIVERY_UNKNOWN --> RETRY_WAIT: Evidence of non-acceptance and retryable
    DELIVERY_UNKNOWN --> FAILED_FINAL: Final failure outcome received
    ACCEPTED --> DELIVERED: Valid receipt per channel contract
    ACCEPTED --> FAILED_FINAL: Valid bounce or final failure
```

`ACCEPTED` does not mean the recipient read it. `DELIVERED` also means only what the channel's evidence guarantees, not that the user agreed with or understood the content.

`DISPATCHING` must be durably persisted before the network call. After a crash, this state may mean either not sent yet or sent without saving the outcome. Recovery must handle that uncertainty rather than resetting to `PREPARED` and resending under a new key.

A dead-letter queue moves work out of automated flows for review; it is neither proof of delivery nor business failure. An outcome-unknown dispatch remains unknown even while sitting in a failure queue.

## 7. Transactions and outbox keep notification intents durable

### 7.1. Persist business outcomes and events consistently

When sharing the same database:

```text
Domain transaction:
  verify refund result
  update refund state
  write corresponding event/outbox
  commit

Notification worker:
  read committed event
  create or find notification intent by unique key
  prepare content and dispatch
  call provider outside transaction
```

If the outbox write fails and the transaction has not committed, the system may have to reject or roll back acceptance under the chosen consistency design. However, once the business outcome has committed, provider failures must not be used to arbitrarily reverse that outcome.

Never send a success email before the domain transaction commits. If the domain later rolls back, an email that already left the system cannot be rolled back alongside the database.

### 7.2. Outbox does not guarantee receiving only one message

An outbox prevents dropping notification intents after commit. Workers and brokers can redeliver tasks. You need unique constraints on intents, dispatch management, and corresponding provider deduplication.

If a provider lacks idempotency or strong lookup, you cannot claim a guarantee that the recipient receives strictly one email via a local database lock alone. Make a controlled trade-off between duplicate risk, deferral, or manual handling for unknown cases.

Conversely, even if an email duplicates due to protocol limits, the refund must still be recorded only once per the financial domain's own invariants.

## 8. Illustrative Java flow: classifying outcomes after sending

This is Java-style pseudocode. Claims, repositories, and transactions are conceptual interfaces; synchronization with real databases and providers must be implemented explicitly.

```java
void processDelivery(DeliveryWork work) {
    DispatchClaim claim = transaction.required(() -> {
        NotificationIntent intent = intents.lock(work.intentId());
        if (!intent.hasDispatchDue()) {
            return DispatchClaim.noWork();
        }

        // Do not start a new operation while a prior operation's outcome is unresolved.
        dispatches.requireNoUnresolvedOperation(intent);

        EligibleRecipient recipient = recipients.requireEligibleNow(intent);
        ApprovedContent content = contentPolicy.prepareOrValidate(intent);
        deliveryBudget.reserveOrReuse(intent, recipient, content);

        Dispatch operation = dispatches.prepareOrReuseImmutable(
                intent, recipient, content);
        return operation.markDispatchingAndClaim(workerIdentity());
    });

    if (!claim.hasWork()) {
        return;
    }

    // Do not hold database locks during network calls.
    SendOutcome outcome = sendWithClassifiedOutcome(claim);

    transaction.required(() -> {
        Dispatch operation = dispatches.lock(claim.operationId());
        outcomes.requireBoundToOperation(outcome, operation);

        switch (outcome.kind()) {
            case ACCEPTED -> operation.recordProviderAcceptance(outcome);
            case DEFINITELY_NOT_ACCEPTED_RETRYABLE ->
                    retries.scheduleBoundedOrEscalate(operation, outcome);
            case PERMANENT_FAILURE ->
                    operation.recordFinalFailure(outcome.safeReasonCode());
            case UNKNOWN ->
                    operation.requireReconciliation(outcome.safeReasonCode());
        }

        // Update only delivery and schedule; never re-run the refund.
        intents.refreshProgress(operation.intentId());
    });
}
```

Key conditions:

- `prepareOrReuseImmutable` keeps content, destination, and key stable within one operation; never generate a new key per call.
- `sendWithClassifiedOutcome` relies on protocol guarantees. An unreadable response after transmission can be `UNKNOWN`, not automatically a definite failure.
- Claims, writing `DISPATCHING`, and delivery budgets must be durable. Pre-commit errors must not leave a network side effect escaping the transaction.
- Asynchronous callbacks and synchronous responses update via the same state rules; late arrivals must not regress a finalized outcome.
- Updating retry/claim schedules must verify ownership or appropriate fencing tokens. Provider evidence may be accepted for an operation even if a worker lost coordination authority, without letting stale workers overwrite newer schedules arbitrarily.
- Programming bugs or invalid data must route to explicit error handling, never converted into `ACCEPTED` to clear backlogs.

Lease expiration resolves only internal coordination authority. It does not guarantee the old worker stopped its network call. If another worker replays while the old worker is still running, rely on the same identity and provider guarantees or go through reconciliation; database fencing alone does not block an already-outbound request.

## 9. Retries bounded by time and business semantics

### 9.1. Backoff does not replace failure classification

Auto-retry only when business conditions and protocol permit. Exponential backoff with jitter may be used, for example:

```text
delay = random(0, min(maxDelay, baseDelay × 2^retryIndex))
```

Prevent numeric overflow when computing delays, cap retry counts, and enforce final deadlines. If the provider supplies a retry-after interval, honor it only within trusted bounds and the defined retry budget.

Never retry indefinitely on invalid credentials, broken templates, or recipients who lost permissions. Those require fixing config, data, or policy decisions, not waiting a few more seconds.

### 9.2. Business deadlines matter more than "retries remaining"

- Expired verification codes must not be resent merely because retry budget remains.
- Revoked approval links must not be sent from stale cached payloads.
- Obsolete intake notices can be dropped per policy rather than arriving after outcome notices.
- Unsent critical alerts must escalate on time rather than sitting endlessly behind low-priority notices.

Provider idempotency-key retention is also a boundary. If the key's protection window expired while the old operation's outcome remains unknown, do not resend assuming the same key string still deduplicates. Reconcile or handle under controlled procedures.

### 9.3. Do not create a new challenge on each delivery retry

For OTPs or verification links, separate challenge creation from challenge delivery. Retrying the same notification must never silently extend, rotate, or reinstate a consumed code.

If a user explicitly requests a resend, define policy for valid active challenges, current code generation, rate limits, and invalidating old codes. Workers must check that the challenge is still valid before dispatching; never send a prior-generation code after a newer one superseded it.

Provider delivery of an OTP does not prove the user controls the account. Only a verification flow matching the challenge, purpose, expiration, and state establishes verification.

## 10. Callbacks and receipts need authority, not just status

A `delivered` or `bounce` callback can halt retries, trigger channel failover, or mark contact info unusable. Thus, callbacks are inputs with business impact.

Verify:

- Callback source and authentication mechanism per provider protocol.
- Whether provider account, channel, and message ID belong to this dispatch.
- Dispatch links to the right intent and tenant from internal data.
- Whether callback events are duplicated or out of order.
- Whether the new state is a valid transition from the current state.
- Whether evidence suffices to finalize, retry, or suppress per policy.

Never rely solely on callback-declared `tenantId` or `recipientId` to look up and update resources. Never let an unverified bounce disable all of a user's contact info across every tenant and channel.

Suppression must be scoped: an address, a channel, a contact relationship, or another designed scope. Transient provider errors do not themselves prove a user's address is invalid.

If synchronous send responses and receipts conflict, preserve evidence and resolve per channel contract. Do not apply a blanket "last-arriving response always wins" rule.

## 11. Channel failover must not widen permissions or leak data

When email fails, switching to SMS can improve reachability but also changes where and who can read the data. Never automatically copy an entire full email into SMS or push.

Before failover, check:

1. Is the notification purpose permitted to use the fallback channel?
2. Are the subject and contact info for that channel eligible?
3. Which fields must be shortened or masked?
4. Do quotas, frequency caps, and priority still allow it?
5. Has the prior operation definitely failed or could it still deliver late?
6. Does policy accept both channels arriving if the prior outcome is unknown?

If the prior operation is still unknown, failover can deliver two notices for the same event. That must be an intentional trade-off, especially for urgent alerts, rather than claiming strictly-once delivery.

Provider A's idempotency key does not protect sends via provider B. Switching providers or channels requires an explicitly coordinated operation under the same intent, with guards against unbounded fan-out.

Fallback addresses must not come from an arbitrary field in a resend request. Changing contact information is a separately authorized flow, not a delivery workaround that skips verification.

## 12. Dead-letter queues and controlled redrive

Dead-letter queues hold work that cannot continue automatically per policy. They must not be treated as bins to periodically "replay all" without checking current state.

A redrive should:

1. Identify the intent, dispatch, and original error; never re-run the source business command.
2. Check whether the external operation is still unknown or already concluded.
3. Verify recipient, permissions, channel, and deadline are still valid.
4. Check whether templates, content, and links/challenges remain usable.
5. Choose whether to retry the same operation or create a new one per policy; keep audit links.
6. Bound volume and rate of redrive; monitor outcomes before scaling up.

For example, resending a failed refund email must never re-invoke `refund()` to regenerate the email. An approval-invite email with an expired link must never be resent verbatim from the stale payload.

Operators need permissions scoped by tenant, purpose, and sensitivity. Permission to view failure queues does not imply permission to edit destinations, view OTPs, or send to arbitrary addresses. Manual resends require reason, operator identity, and corresponding limits.

DLQs should not store full sensitive information merely for debugging convenience. Store references to reconstruct content within authorized scopes; if rendered payloads are stored, protect and expire them like the source data.

## 13. Preventing delivery-failure abuse and retry-cost attacks

Delivery failures can be exploited to cause spam, burn SMS budgets, or flood alert queues.

| Abuse vector | Exploitable condition | Required control |
|---|---|---|
| Repeated resend requests | Each request spawns unlimited new intents | Quotas by subject, tenant, object, and purpose |
| Rotating keys each send | Deduplicating solely via client key cache | Invariants by event/challenge and business budget |
| Deliberately using invalid targets | Unclassified, unbounded retries | Error classification, scoped suppression, and limits |
| Slowing provider to trigger failover | Every timeout sends across all channels | Coordinated failover and cap on total dispatches |
| Spoofing success callbacks | Trusting `status` field alone | Source verification, binding checks, and state transitions |
| Spoofing bounces to block alerts | Callbacks can disable arbitrary contacts | Authoritative receipts and scoped suppression |
| Replaying another tenant's DLQ | Operational tools skip object checks | Authorization by tenant, intent, and destination |
| Resending used codes/links | Workers check only delivery non-success | Check challenge state and action validity |

Cost limits are not just HTTP request counts. Govern intents, dispatches, network attempts, recipients, and potential incurred cost. One batch request can send thousands of SMS messages.

If a provider times out after potentially accepting, cost may already have been incurred. Do not release the entire budget assuming nothing was sent merely because the app saw no response.

Isolate queues and processing resources by priority. Never let marketing notices or user-triggered resends starve critical alerts; at the same time, never let priority lanes bypass recipient and content policies.

## 14. Testing fault points and durable side effects

### 14.1. Scenario matrix

| Scenario | Result to prove |
|---|---|
| Refund-succeeded email fails | Refund remains successful; no new refund command executed |
| Approval-request email fails to send | Request does not auto-transition to approved |
| Domain transaction rolls back | No notification emitted asserting uncommitted outcome |
| Domain and outbox commit then worker crashes | Intent recovers; event is not lost |
| Two consumers process the same event | One intent per business identifier |
| Provider confirms non-acceptance via transient error | Retries per schedule and bounds; no new intent spawned |
| Provider accepts but response is lost | Keeps unknown outcome; looks up or retries same identity per protocol |
| Lease expires while old worker still calls network | Lease expiry not treated as proof of non-send; key not arbitrarily rotated |
| Receipt arrives before synchronous response | Same dispatch updated consistently; state never regresses |
| Forged callback or wrong provider account | Does not stop retries or alter suppression illegitimately |
| Valid hard bounce | Scoped suppression on destination/channel; does not disable all contacts |
| OTP expired or already used before redrive | Does not resend misleading code or reinstate validity |
| Recipient loses permission while waiting | Blocked or adjusted per policy at send time |
| Failover while old email outcome is unknown | Obeys duplicate policy and quotas; no uncontrolled fan-out |
| Provider key protection window expires | Does not blindly resend unknown operation assuming deduplication |
| Manual resend to another tenant | Rejected with appropriate audit |
| Full queue or broken template | Does not trigger policy bypass or mark send successful |
| Replay DLQ after template fix | Does not re-run domain transaction; preserves revision and operation links |

### 14.2. What to inspect after tests

Verify domain state, intent counts, dispatches, network attempts, outbox, provider keys, and retry schedules. For OTPs or action links, also inspect active challenges, expirations, consumed states, and resource permissions.

A mock returning an error before calling the provider does not prove recovery after provider acceptance and response loss. Use fault injection or integration simulation at the exact effect boundary, alongside real concurrency tests.

Do not check only "logged an error" or "moved to DLQ". Prove that no unintended refund, approval, verification, or data disclosure occurred.

## 15. Observability, auditing, and incident closure

Monitor:

- Pending intents and age of oldest pending intent by purpose/tenant.
- Dispatches in unknown outcome, accepted, and awaiting receipt.
- Transient failure, final failure, bounce, and suppression rates.
- Average calls, retry volume, failovers, and potential cost incurred.
- Outbox, retry queue, DLQ backlogs, and reconciliation progress.
- Challenges expiring before their notification was dispatched.
- Manual redrives and recipient/channel changes.

Audits must link domain events, intents, dispatches, provider message IDs, safe idempotency keys, content revisions, and policy decisions. Avoid logging OTPs, action tokens, sensitive bodies, or full addresses in general logs when unnecessary.

When providers recover, drain backlogs at bounded rates and appropriate priorities. Reconcile unknown-outcome operations before launching potentially duplicate dispatches. Re-verify permissions, deadlines, and content usefulness before sending stale work.

A green health check does not prove all prior notifications were delivered. Incident closure requires counts of unresolved intents, catch-up cases, and remaining limits. If some outcomes remain indeterminable, record that explicitly and route them to follow-up procedures rather than bulk-marking them successful to clean up dashboards.

## 16. Implementation checklist

- [ ] Distinguished outcome notifications, action invitations, verification data, and explicit delivery conditions.
- [ ] Domain never re-runs or reverses outcomes solely because delivery failed.
- [ ] Send state includes an unknown-outcome branch, not just success/failure.
- [ ] Intents, dispatches, and network attempts have distinct identities and responsibilities.
- [ ] Transactions/outbox persist intents durably before calling providers.
- [ ] Retries use the right key and content within the provider's actual guarantee window.
- [ ] Leases and fencing are not mistaken for guarantees blocking duplicate network side effects.
- [ ] Callbacks are verified and correlated to the right dispatch, tenant, and state transitions.
- [ ] Recipients, content, and challenge validity are checked before dispatch.
- [ ] Failover has clear permissions, disclosure limits, caps, and late-delivery handling.
- [ ] DLQ/redrive never re-invokes source business logic or revives expired codes/links.
- [ ] Cost/capacity limits, auditing, and post-effect response-loss tests are in place.

Safe notification failure handling preserves two independent truths: how far the business workflow actually progressed, and how far channel delivery was actually proven. State machines, transactions, idempotency, and object-level authorization allow systems to continue notifying or reconciling without turning retries into new transactions or turning infrastructure failures into workflow bypasses.
