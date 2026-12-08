# Notification timing

## 1. Delivery timing is a business security rule

A notification can disclose data, prompt a user to act, or create the impression that a transaction has completed. Therefore, sending the right content to the right person is not enough: the system must also send it at a time when that content is permitted to be disclosed and still meaningful.

**Notification timing** is the set of rules that determines when a notification intent may be created, when a send permit may be issued, and when it must be deferred, cancelled, or marked expired. In business-logic security, these rules prevent:

- Announcing success when a transaction has not committed or lacks sufficient approval.
- Sending reminders after a task has been completed, cancelled, or reassigned.
- Delaying alerts by repeatedly editing schedules, changing time zones, or triggering debounces.
- Sending floods when requests repeat, workers retry, or the system restarts after an outage.
- Sending expired action links or sending to someone whose permissions were revoked.
- Disclosing account existence through response-time differences.

This lesson focuses on invariants, state machines, object-level authorization, transactions, and idempotency. Schedulers and message brokers assist with execution, but they do not independently decide when a notification is valid.

### Running scenario

A payout platform serves multiple businesses; each business is a tenant. Payout request "pay-81" of tenant "t-acme" requires approval from two authorized individuals.

When the request is validly created, the system expects to:

1. Send an "approval pending" notification to the responsible parties.
2. Remind after 10 minutes if the request is still awaiting approval and the recipient still has authority.
3. Cancel reminders once the request is approved, rejected, or withdrawn.
4. Notify "paid out" only after the system confirms the corresponding payout state, not immediately when the last approver clicks approve.

If the request is approved at 10:07, the reminder job due at 10:10 must be re-evaluated. A worker that only knows "the scheduled time has arrived" could send an inaccurate notice along with financial details to someone who has already been replaced.

The states, intervals, and schemas in this lesson are illustrative design examples, not mandatory parameters for every product.

## 2. Distinguishing timestamps and guarantee levels

| Timestamp | Meaning | Notes |
| --- | --- | --- |
| occurred_at | When the business event was recorded as occurring | Do not implicitly trust client timestamps |
| recorded_at | When the server wrote the event to storage | May occur before commit |
| not_before | Earliest time a send permit may be issued | Early queue wakeups must not bypass this |
| send_by | Latest time to issue a send permit under local contract | For example, exclusive upper bound: now < send_by |
| next_attempt_at | Next scheduled processing retry | Must not extend send_by |
| action_expires_at | Expiration of the related action or token | Must be enforced by the execution API |
| permitted_at | When the system issued a permit for an attempt | Does not prove the provider received it |
| provider_accepted_at | When the provider confirmed acceptance | Does not prove the recipient read it |
| delivery_reported_at | Callback reporting delivery status | Must be authenticated and interpreted per channel semantics |

Do not treat recorded_at as an exact commit timestamp if the database does not provide that guarantee. With an outbox, what matters is that the relay only sees committed records, not naming a column "committed_at".

The following three promises are distinct:

- "Do not issue a send permit before 10:00."
- "Submit the request to the provider before 10:02."
- "The user receives or reads it before 10:03."

An application checking only its local clock cannot guarantee all three. Network latency, provider queues, and recipient devices lie outside a local transaction. The product contract must specify which boundary is controlled; if provider-side retention limits are needed, use corresponding channel capabilities and verify that contract.

A notification enqueued on time but processed late can still expire. A late "delivered" callback also does not retroactively change when the business decision was recorded.

## 3. Invariants to enforce

### 3.1. Notify only accepted facts

~~~text
Notification "X completed"
  => state sufficient to assert X was durably persisted

Notification "X awaiting approval"
  => a valid request requiring approval exists
  AND waiting condition still holds at send-permit time

Transaction creating/modifying X rolls back
  => no corresponding notification intent is published externally
~~~

Not every notification must wait for the entire workflow to finish. A request-received confirmation email can be sent after intake commits. Payout-outcome notifications must rely on confirmed payout state. The triggering event and wording must align.

A security alert about a suspicious attempt can rely on a blocked-attempt event without requiring a successful transaction. However, that event must also be source-authenticated and persisted via workflow, not self-declared by a client saying "send high-priority alert".

### 3.2. Right object, right permission, right time

For notification n, business object a, and recipient r:

~~~text
eligible(n, a, r, now)
  = valid same tenant
  AND valid triggering event/condition
  AND notification generation has not been superseded
  AND recipient/channel satisfies current policy
  AND data scope is permitted for disclosure
  AND not_before <= now < send_by
  AND no equivalent send effect was previously accepted
~~~

Authority at scheduling time is not sufficient at send time. During a ten-minute wait, an approver may be removed from a group or store scopes may change. Re-evaluate permissions on the exact payout request, not merely whether the recipient is still an active user.

It is not necessary to cancel every notification whenever any field changes. You can use notification_epoch or generation to advance generations on semantically significant changes: completion, revocation, recipient change, or disclosure-permission change. This prevents a display-label edit from suppressing necessary alerts.

### 3.3. Actions inside notifications still require independent checks

An email is not the source of truth for approval or payment. When a user opens a link, the API must verify current permissions, state, version, and expiration. A late-arriving message must not resurrect revoked authority.

Reading a message, receiving a callback, or clicking a tracking link does not implicitly mean approval. If there is a single-use token action, it requires authentication, binding, and atomic consumption appropriate to that action.

## 4. Timing policy must belong to the server

Do not let callers arbitrarily set priority=CRITICAL, bypass_quiet_hours=true, send_by, or alert categories via requests. Permission to edit display schedules does not equal permission to defer security alerts or send success notices before approval.

| Notification type | Trigger milestone | Typical timing rules |
| --- | --- | --- |
| Transaction outcome | Confirmed outcome state | Post-commit, wording matching state |
| Approval reminder | Valid request still pending | Has not_before, send_by, and cancellation conditions |
| Security alert | System-accepted security event | Short max latency, dedicated priority rules |
| Invite or verification | Valid invite/challenge | Do not send expired links or to wrong recipient |
| Recurring digest | Closed data period | Based on timezone, occurrence, and aggregation policy |
| Optional content | Valid purpose and user opt-in | Based on preferences and content-type quotas |

This is an illustrative product classification. Conditions for applying preferences, emergency exceptions, and data policies must be explicitly defined; do not assume every notification labeled "security" is exempt from all controls.

### Constructing the send window

~~~text
not_before = max(
  server-accepted event time + policy delay,
  embargo time if any,
  permitted time after quiet hours if required by policy
)

send_by = min(
  origin time + maximum deferral,
  business deadline - required lead time,
  expiration of related content/action,
  other policy-applied bounds
)

A valid window exists only when not_before < send_by.
~~~

If quiet hours push the schedule past send_by, do not automatically extend the deadline. Policy may skip that reminder, choose another permitted channel, or create a separate escalation. Never let a scheduler ignore quiet hours simply because a job became overdue.

For example, origin time is 10:00, earliest reminder is 10:10, and send_by is 10:12. A worker running at 10:11 can evaluate send eligibility. At 10:12, the window is closed under this lesson's rule. If the request was already approved at 10:07, neither case remains eligible for a reminder.

### Debounce must not become an infinite deferral tool

If every profile edit schedules "5 minutes after the last edit", an abuser can edit continuously so an alert never fires. Retain the start time of the change burst and cap total deferral:

~~~text
candidate_at = min(
  last_relevant_change_at + debounce_window,
  first_pending_at + max_deferral
)
~~~

Then apply the send window and priority policy. Do not reset first_pending_at merely on retries or further edits within the same burst. Once the window expires, produce a defined EXPIRED outcome or escalation rather than silently establishing a new origin timestamp.

Cooldown (anti-flooding) and debounce (coalescing changes) serve different purposes. Cooldown must not silently drop critical alerts without a trace; define clear aggregation, catch-up, or channel-routing policies.

## 5. Atomic persistence of business state and notification intent

A common bug:

~~~text
send email "request approved"
then UPDATE payout_request
then transaction rolls back
~~~

The user has already received an assertion that is no longer true. Reordering to commit first and then call email also leaves a gap: the process can crash after commit but before sending.

Transactional outbox handles writing domain data and event-emission intent in the same transaction; consumers must still handle duplicate delivery. [AWS Prescriptive Guidance: Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

An illustrative local flow:

~~~text
BEGIN
  check authorization on payout request
  check expected revision and approval step
  update business state
  increment notification_epoch when invalidating prior schedules
  write domain event with event_id and aggregate_version
  write notification intent or outbox to create intent
  write command audit record
COMMIT

Relay/consumer:
  process only committed events
  idempotently create intent if absent
  scheduler wakes per schedule
  worker re-evaluates conditions before issuing send permit
~~~

In-memory after-commit callbacks do not provide durability if the process crashes. Use an outbox or a mechanism with explicitly designed equivalent guarantees.

If events arrive from external services, create outcome notifications only after the system verifies and applies the valid event. Do not accept a client payload "paid=true" and directly send a success notification.

### Choosing snapshot vs. current-state semantics

For historical receipts, content can accurately describe the event that occurred at a specific revision. For reminders saying "still needs your approval", current conditions must be verified.

Therefore, there is no universal rule that every notification's revision must equal the entire current record. Distinguish:

- Historical events still permitted to notify, with clear timing and wording.
- Current-state assertions that require re-verification.
- Invitations to act that require both current conditions and active validity.

If "request cancelled" arrives ahead of a "request awaiting approval" job, use state/epoch to discard the stale job. Do not rely on client timestamps or assume queues preserve global system ordering.

## 6. Intent model and delivery lifecycle

A notification intent should carry enough data so jobs do not infer identity and schedules from arbitrary payload fields:

| Field | Purpose |
| --- | --- |
| notification_id, logical_key | Identity of the notification occurrence to execute |
| tenant_id, aggregate_id, event_id | Binding to tenant, object, and event |
| notification_type, policy_version | Purpose and timing rules |
| notification_epoch | Generation that invalidates prior intents |
| recipient_binding_id, binding_version | Bound recipient and channel |
| occurrence_id | Identity of one scheduled reminder occurrence |
| not_before, send_by, next_attempt_at | Window and retry schedule |
| state, attempt_count | Processing progress |
| lease_token, lease_until | Worker's temporary job lock |
| provider_operation_id | Link to the provider-side operation |

Do not use an email address or phone number from a job payload as the final source of truth. Store controlled recipient references and channel-change policies.

An illustrative state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PLANNED
    PLANNED --> LEASED: Worker holds due job
    LEASED --> PLANNED: Timing conditions not met, try later
    LEASED --> CANCELLED: Condition or recipient no longer valid
    LEASED --> EXPIRED: Send window closed
    LEASED --> SEND_PERMITTED: Final check and permit issued
    SEND_PERMITTED --> PROVIDER_ACCEPTED: Provider confirmed receipt
    SEND_PERMITTED --> UNKNOWN: Timeout or lost result
    UNKNOWN --> RECONCILING: Query by operation ID
    RECONCILING --> PROVIDER_ACCEPTED: Confirmed accepted
    RECONCILING --> PLANNED: Confirmed not sent and window open
    RECONCILING --> EXPIRED: Confirmed not sent and expired
~~~

This diagram focuses on submitting the send request. Delivery tracking after PROVIDER_ACCEPTED can be modeled separately; do not equate acceptance with the recipient having read it.

LEASED only means a worker holds the job, not that data disclosure is permitted. Lease expiration can allow another worker to take over, but requires fencing tokens and conditional updates so an old worker cannot overwrite newer state. Database tokens do not stop an already-initiated network call; external sending requires its own protocol.

## 7. Final check before issuing a send permit

A scheduler should only pick intents likely to be due. The decision to send must occur within a step controlling state, permissions, timing, and concurrency.

The Java snippet below is application-layer pseudocode; classes and repositories express contracts to implement, not a complete compilable program:

~~~java
PrepareResult prepareSubmission(NotificationId id, LeaseToken leaseToken) {
    return unitOfWork.inTransaction(() -> {
        NotificationIntent intent = notifications.lockById(id);

        if (intent.isFinalForSubmission()) {
            return PrepareResult.noop(intent.state());
        }
        if (intent.hasUnresolvedProviderOperation()) {
            return PrepareResult.reconcile(intent.providerOperationId());
        }

        BusinessObject subject = subjects.lockByTenantAndId(
            intent.tenantId(), intent.aggregateId());
        RecipientBinding recipient = recipients.lockBinding(
            intent.recipientBindingId());

        NotificationPolicy policy = policies.forType(intent.type());
        // State/permission mutation paths use the same locking/version protocol.
        Eligibility eligibility = policy.evaluateCurrent(
            intent, subject, recipient);

        // Read time after steps that may wait on locks.
        Instant now = trustedClock.instant();
        intent.requireActiveLease(leaseToken, now);

        if (!eligibility.allowed()) {
            intent.cancel(eligibility.reasonCode());
            auditRepository.insertCancelled(intent, now);
            return PrepareResult.cancelled();
        }

        SendWindow window = policy.currentWindow(intent, recipient);
        if (!window.notBefore().isBefore(window.sendBy())
                || !now.isBefore(window.sendBy())) {
            intent.expire("WINDOW_CLOSED");
            auditRepository.insertExpired(intent, now);
            return PrepareResult.expired();
        }

        if (now.isBefore(window.notBefore())) {
            intent.deferUntil(window.notBefore());
            return PrepareResult.deferred(window.notBefore());
        }

        BudgetDecision budget = quotas.reserveOnce(
            intent.logicalKey(), intent.tenantId(), recipient, policy, now);
        if (!budget.allowed()) {
            return rescheduleOrExpire(intent, budget.nextEligibleAt(), window);
        }

        SubmissionPacket packet = templates.renderSafePacket(
            intent, subject, recipient, policy);
        SendPermit permit = permits.createOnce(
            intent, packet.fingerprint(), window.sendBy(), now);

        intent.markSendPermitted(permit.operationId());
        submissionPackets.saveProtected(permit.operationId(), packet);
        auditRepository.insertPermitted(intent, permit, now);
        return PrepareResult.permitted(permit.operationId());
    });
}
~~~

In this example, entities are tracked and persisted by the unit of work. Updates to intent, quota, permit, and audit must commit together. If the ORM does not manage dirty tracking automatically, invoke explicit save calls; do not treat pseudocode as complete implementation detail.

Eligibility checks tenant, trigger conditions, notification epoch, and recipient policy. currentWindow must not extend the original maximum deferral limit merely because preferences just changed. If permissions or policies live in an external service, a remote read does not create atomicity; explicit versions, leases, or revocation protocols are required.

SubmissionPacket is the content and destination bound to the permit, stored securely. Do not let a worker hold an operation ID while freely swapping body, recipient, or template before calling the provider. However, a prepared packet also does not grant indefinite permission to send.

The sender reads the packet after commit, applies the permit protocol, and calls the provider outside the transaction. Do not hold business data locks across email/SMS/push network calls.

### Cancellation and send-permit issuance need a serialization point

If a worker reads "awaiting approval", then the request is approved, and then the worker sends, a naive check still races.

The design can serialize cancellation commands and permit issuance on the same object via locks or a coordinator. When business completion occurs before permit issuance, prior intents are cancelled or fail epoch checks. When a permit was already issued earlier, that attempt may already be in flight.

Thus, the local guarantee of this example is:

~~~text
No new send permit is issued after cancellation takes effect.
Attempts that already obtained a prior permit are recorded and handled per policy.
~~~

You cannot recall transmitted bytes or guarantee deletion of a provider-accepted message via database updates alone. If the product promises "once the cancel API returns, no attempt is still sending", a coordinated drain or sending gateway and stalled-worker handling are required. Provider-side cancellation capabilities must also be verified, not assumed.

Similarly, checking send_by at permit issuance only guarantees the issuance point. If requests must not initiate network calls after send_by, the sending gateway must check at execution time and reject expired permits. Processes can pause between steps; state the actual guarantee instead of claiming a single `if` statement controls end-to-end delivery timing.

### Leases and fencing have limits

Lease expiration does not mean an external call has not run. A new worker must not create a new operation merely because it sees no local success status. Fencing tokens protect local database updates; external deduplication requires idempotency or provider reconciliation.

If the deadline passes while the outcome remains unknown, preserve the UNKNOWN/RECONCILING trace. You may close further retry eligibility, but never conclude "not sent" without evidence.

## 8. Recipients and content can change while waiting

An address valid at intent creation may no longer be appropriate at send time: the approver left the organization, a phone number changed, or object ownership transferred.

For approval reminders, policy may require the recipient to still have view and approval rights on that exact request. Do not send bank account lists or amounts to someone just stripped of permissions merely because an old job already held the data.

Do not automatically redirect all pending intents to the newest email. An abuser could change the address to divert previously generated sensitive notifications. Changing channels may require verification, incrementing the binding version, cancelling old intents, and creating new intents via authorization-checked commands.

An intentional exception is security alerts about security-info changes sent over a previously verified channel. In that case, policy must pin the pre-change channel, bound timing and content; do not use an "always send to current channel" rule that routes the alert to a channel an attacker just added.

### Render early or render late?

| Rendering strategy | Advantages | Risks to control |
| --- | --- | --- |
| Snapshot content at intent creation | Keeps historical content consistent | Sensitive data sits longer in queues; reminders can become stale |
| Render close to send time | Uses current data and permissions | Can turn an old event into a false assertion about the present |
| Hybrid | Store IDs/minimal snapshot, render by type | Requires clear contracts for historical vs. current fields |

For receipts, preserve facts of the transaction that occurred without replacing amounts with current record values. For reminders, verify the task still exists and still needs action. In both cases, disclose only fields the recipient is allowed to know under the applicable policy.

Minimal content with a link to an authenticated page usually reduces impact if a message arrives late. The landing page still checks permissions and state; never allow subjects or push previews to exceed policy merely because the body is better protected.

## 9. Time zones, quiet hours, and recurring schedules

"After 24 hours" and "9:00 AM tomorrow in the recipient's time zone" are two different rules. One is duration-based; the other is local-calendar-based.

Store execution times as Instant/UTC while retaining ZoneId and schedule intent when needed. Storing only a fixed offset like +07:00 cannot express recurring schedules where daylight-saving rules apply.

Java ZonedDateTime distinguishes normal local times, gaps with no valid offset, and overlaps with two valid offsets. Conversions have default behaviors; products must explicitly select policies rather than accidentally relying on library defaults. [Java SE 21: ZonedDateTime](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZonedDateTime.html).

For a "02:30 local" schedule, answer:

- If that day has no 02:30, skip the occurrence or shift to which valid time?
- If 02:30 occurs twice, which offset is chosen and how many occurrences are created?
- If the user changes time zone, are already-created schedules recalculated?
- If time-zone data updates, which future schedules are recomputed?
- Does shifting the time exceed send_by or the business deadline?

An occurrence_id must represent a scheduled business occurrence, not the minute a worker happened to run. When recalculating schedules, preserve or transition occurrence generations cleanly so both old and new versions are not sent.

### Do not let preferences become alert-delaying authority

Users may choose hours for optional content, but must not implicitly push security alerts past maximum latency. Repeatedly changing time zones must not reset the event origin or first_pending_at.

Quiet hours should be evaluated against preference and policy versions. If schedule edits are allowed, the command must verify expected revisions and audit changes. Do not accept an invalid time-zone string and fall back silently to the server's default time zone.

Bypassing quiet hours for critical alerts must be classified by server policy with dedicated configuration permissions. Do not let optional content self-label as high priority to bypass quotas.

Monitor clock skew between workers and trusted time sources. Use monotonic clocks to measure in-process timeouts, but do not persist monotonic values as shared schedules across machines or restarts. Backward clock jumps must not silently reopen expired windows.

## 10. Retries, idempotency, and outage recovery

An illustrative logical key:

~~~text
tenant_id
+ aggregate_id
+ notification_type
+ event_id or occurrence_id
+ recipient_binding_id
+ channel
+ notification_generation
~~~

The exact key depends on message type, but must stably describe "one intended send". Do not include attempt_count or current worker time in the key so every retry becomes a new notification.

Consumers create intents via unique constraints on the logical key or equivalent mechanisms. Receiving the same event twice must resolve to one intent, not create two emails. Intentional resends are separate commands with authorization, quotas, and reasons; never disguise them as infrastructure retries.

### Do not extend the window via retries

~~~text
next_attempt_at = now + backoff

If next_attempt_at >= send_by:
  do not schedule a new attempt in the closed window
  record result or escalate per policy
~~~

Retries still check business conditions, recipient permissions, and epoch. There must be no "retry only calls provider" path that skips final checks.

When the provider supports idempotency, keep the operation key stable for the same submission operation and corresponding payload fingerprint. Understand the provider's key retention window and result semantics. Do not rotate keys on timeout if the prior operation might have been accepted.

Without strong idempotency or lookup, an outbox and a `sent` column alone cannot guarantee exactly-once delivery across two systems. Define a policy for UNKNOWN: reconcile, manual review, or accept bounded duplicate risk depending on message criticality.

Intent records and deduplication markers must be retained at least for the system's replay horizon. Purging markers and then replaying old events can resend notifications. Retaining dedup metadata need not mean retaining sensitive payloads for the same duration.

### After a multi-hour scheduler outage

Do not fire all missed reminders as a notification storm. Depending on content type, drop expired occurrences, coalesce into an authorized summary, or schedule only the next still-useful occurrence.

Missed critical alerts need explicit outcomes and escalation, not silent drops. "Just happened" wording must reflect the actual time if sent late, avoiding misleading users into thinking an event just occurred.

Replaying dead-letter queues is also an execution path requiring authorization and audit. It must preserve original deadlines and generations rather than using `now` as a fresh origin to make stale jobs valid again.

Quotas should account for tenant, object, recipient, and channel. IP-only cooldowns neither stop one account from abusing notifications across many addresses nor avoid falsely blocking users sharing a network.

## 11. Action links and response-timing side channels

### Being valid at send time is not enough for links

An invitation or verification link may be valid when enqueued but expire before sending. Policy should enforce a minimum remaining useful lifetime; if insufficient, cancel or issue a new invite through an authorized workflow rather than mutating the old token's expiry.

New tokens should also not be generated endlessly on every retry. If re-issuance is needed, bind it to a new request generation, invalidate prior tokens where appropriate, and audit it. Queues must protect secrets; avoid putting tokens into logs, metric labels, or provider error messages.

When the token is redeemed, the server checks expiry against trusted time, subject/object/action bindings, and consumes it once atomically with the business effect. Never trust click timestamps sent by the browser.

An approval-reminder email arriving after the order is completed must open the current status page. It must not re-invoke the approval command merely because the template contains an old URL.

### API response timing can leak information

In account recovery flows, calling the messaging service before responding when an account exists while returning immediately when it does not can create an account-enumeration oracle.

OWASP recommends consistent content and timing responses for recovery requests, along with time-limited single-use tokens. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Decouple work asynchronously and avoid observable early-exit branches, and test timing distributions. Adding arbitrary jitter does not fundamentally fix a large, repeatable timing difference. Never add long sleeps per request to mask differences and create a resource-exhaustion vulnerability.

Job-status or notification-lookup APIs also must not disclose "this address has an account" to unauthorized callers. Moving work to a queue while letting a polling endpoint return two distinct states still preserves the leak.

Apply context-appropriate rate limits to prevent spam and notification bombing. Permission to request recovery does not equate to permission to read full phone numbers, emails, or internal job contents.

## 12. Timing audit and operational observability

Audits should explain why a message was sent, deferred, cancelled, or expired—not merely log `sent=true`.

| Group | Useful data |
| --- | --- |
| Business source | Tenant, object ID, event ID, version/epoch |
| Purpose | Notification type, logical key, occurrence ID |
| Recipient | Binding ID/version and evaluated permission scope |
| Timing | not_before, send_by, next_attempt_at, permitted_at |
| Policy | Policy version, timezone/preference version, exception reason |
| Execution | Lease/attempt ID, provider operation ID, confirmation status |
| Decision | DEFERRED, CANCELLED, EXPIRED, PERMITTED, UNKNOWN and reason code |
| Correlation | Request ID, command ID, audit ID, trace ID |

Do not log tokens, full financial contents, or full contact addresses in every record. Separate audit metadata from packets holding sensitive content, and enforce tenant- and role-based access controls on viewing/exporting.

Metrics worth tracking:

- Latency from persisted event to permit issuance.
- Rate of processing before not_before or after send_by by notification type.
- Jobs cancelled due to business completion, permission change, or recipient change.
- Counts of retries, duplicates, UNKNOWN outcomes, and time spent in RECONCILING.
- Distinct latencies for outbox, scheduler, provider, and callbacks.
- Alerts exceeding max latency or deferred by preferences.
- Notification creation rates and quota-hit events.

Do not conflate provider-accepted with delivered or read on dashboards. A system with high acceptance rates can still send too late, out of context, or leave critical alerts sitting in queues.

Changes to timing policies are also controlled business changes: who changed them, which message types are affected, effective time, and whether pending schedules are recomputed. Never edit schedules directly via SQL leaving audit trails showing only the sending worker.

## 13. Logic attack test matrix

Use controllable clocks, fake providers, and barriers/latches to order concurrent execution. Do not just insert sleeps and hope races occur. Each case must check data, intents, audits, and provider call counts.

| Scenario | Test setup | Result to assert |
| --- | --- | --- |
| Send before commit | Hold request-creation transaction uncommitted, run relay | No external notification |
| Rollback | Fail after creating intent inside transaction | State and intent both roll back |
| Confusing approval with payout | Complete approval step without confirming payment | No "paid out" notification |
| Too early | Wake worker just before not_before | No permit issued, schedule not shortened |
| Deadline boundary | Test just before, at, and after send_by | Exact exclusive boundary as documented |
| Task already completed | Approve before reminder time, then run old job | Intent cancelled, provider not called |
| Approve-vs-send race | Use barriers around permit issuance and approve command | Behavior matches serialization point; audit clearly records already-issued attempt |
| Permission lost after scheduling | Remove approver from object scope | No data sent to user who lost permission |
| Wrong tenant | Tamper job ID or recipient binding to another tenant | Cannot read/modify/send that tenant's data |
| Destination address changed | Change contact after intent created | Sensitive data not silently redirected against policy |
| Debounce deferral abuse | Edit continuously before each debounce deadline | Never exceeds max_deferral untracked |
| Time-zone change deferral | Change preferences repeatedly | Origin time and max deadline are never reset |
| Local schedule gap/overlap | Use zone and DST transition dates in test dataset | One occurrence per policy, no unintended duplicates |
| Two workers | Concurrently claim or send same logical notification | One local effect; provider handled via idempotency |
| Stale worker after lease expiry | New worker takes over, old worker resumes | Fencing blocks stale updates; no reckless new operation |
| Provider accepts then times out | Fake provider accepts message then drops response | UNKNOWN/reconcile, operation key not rotated |
| Retry past deadline | Backoff exceeds send_by | Window not extended |
| Scheduler recovery | Accumulate multiple overdue occurrences then restart | No reminder storm; skip/coalesce/escalate outcome is clear |
| Dead-letter replay | Replay job belonging to cancelled epoch | Does not resurrect notification |
| Token expires in queue | Let link expire before sending | Link not sent as if still usable |
| Old link after completion | Open reminder email after order is processed | API does not re-execute action |
| Priority spoofing | Client sends bypass_quiet_hours or CRITICAL flag | Does not bypass server policy |
| Timing enumeration | Measure many requests for existing/non-existing accounts | No reliable measurable difference allowing enumeration |
| Clock rollback | Move clock backward beyond trusted bounds | Does not silently reopen closed windows |

For duplicate-request tests, inspect unique logical keys, permit counts, reserved quotas, and provider operation counts. Two successful HTTP responses can be valid if referencing one effect; what must be prevented is unintended extra sends.

For provider-timeout tests, do not judge solely from local record counts. The fake provider must maintain an operation ledger to prove the system may have sent even if the outcome-recording transaction never ran.

Email/SMS/push tests should use team-controlled recipients and test infrastructure rather than sending real data to third parties to verify invariants.

## 14. Root-cause analysis: "approval reminder after already approved"

The initial design wrote a job containing payout ID, email, and send_at. The worker merely waited until that time and sent it. When the user approved the request, the application updated the status without invalidating the job.

The problem is not just a missing delete-job statement:

1. The job may already be leased by a worker or have left the scheduler.
2. The email in the payload may no longer be a permitted channel.
3. Approval and sending can run concurrently.
4. Retries or dead-letter replays can bring a deleted job back.
5. The provider may already have accepted the message even if the app hasn't recorded it.

The fix requires combining notification epoch, recipient policy, send windows, concurrency-controlled permit issuance, and idempotency. The approval command increments the epoch or cancels related intents inside the transaction. The worker re-checks right before permit issuance. Stale returning jobs will not pass the current state/epoch check.

If a permit was already issued before approval, audits must reflect that attempt, provider acceptance time, and channel cancellation limits. Content and action APIs must still remain safe when the message arrives late. Do not rewrite history to present every old message as guaranteed recalled.

## 15. Design completion criteria

- Every notification type has defined trigger events, send windows, cancellation conditions, and missed-schedule behavior.
- Notifications never assert beyond durably accepted and persisted business state.
- Workers re-check tenant, conditions, recipient, epoch, and time—not solely the schedule.
- Cancellation and permit issuance have a clear serialization point; already-dispatched external attempts are handled realistically.
- Retries, resends, replays, and scheduler recovery preserve logical identity, deadlines, and quotas.
- Preferences, quiet hours, debounce, and time zones cannot create infinite deferral or priority bypasses.
- Tokens and actions inside messages are always server-checked at redemption time.
- Provider accepted, delivered, and read are distinguished in data and reporting.
- Audits suffice to explain timing decisions without creating another secret-leak source.
- Tests cover rollback, concurrency, expiration, permission changes, notification bombing, and response-timing leaks.
