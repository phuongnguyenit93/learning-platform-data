# Notification provider failure — Testing when a notification provider fails

## 1. Lesson objectives

In the **Failure Testing** chapter of business logic security, failures of email, SMS, or push providers must be tested for their impact on workflows, permissions, and business invariants. A delivery failure must never become a reason to auto-approve requests, bypass OTP, relax permissions, or re-execute a completed transaction.

For example, Alice submits a purchase request for Carol to approve. The email provider may reject, respond slowly, or accept the message and lose the response. The system must maintain the request's true state, durably store the notification intent, recover in a controlled manner, and not confuse "email sent" with "approved by Carol."

After this lesson, you will be able to:

- Classify notifications by their role in a workflow.
- Distinguish not yet sent, accepted by provider, delivered, and user action performed.
- Inject faults before and after the provider accepts a message.
- Test transactions, outbox, retries, and uncertain outcomes.
- Test approval emails, OTPs, callbacks, and provider failover without weakening security boundaries.
- Reconcile both business data and notification status after recovery.

The states, Java classes, and test harness below are illustrative models and must be mapped to the actual contracts of your application and providers.

## 2. Identify the notification's role before choosing failure handling

There is no single rule such as "roll back everything on send failure" or "always ignore send failure." You must know whether the notification is a side effect of an action or carries mandatory proof for the next step.

| Notification type | Example | Rule on send failure |
| --- | --- | --- |
| Post-transaction info | Order receipt, status update notification | Do not re-execute the transaction; retain send intent and failure state per contract |
| Prompt to perform a step | Email reporting a request awaiting approval | Request remains awaiting an authorized actor; do not auto-transition to approved |
| Carries verification proof | OTP or password reset link | Do not treat send failure as verified; still require valid proof |
| Security alert | Login method change, contact info change | Apply defined notification and recovery policy; do not switch to an unverified user-supplied address |
| Mandatory workflow precondition | Allow next step only after a clearly defined confirmation | Keep pending state or reject per contract; do not implicitly drop the condition |

For changing an email or phone number, "change request created" and "new address verified" are two distinct states. A notification provider failure must not automatically turn the new address into a verified address.

In the sample purchase workflow, email merely informs the approver there is work to handle. The system still has a list of pending-approval requests in the app. Carol can approve through the app if she still holds proper permissions; the email not arriving yet does not invalidate a legitimate decision via that channel. Conversely, without a valid decision, state must not transition to APPROVED.

## 3. Distinguish facts often lumped into "sent"

### 3.1. Four independent boundaries

```text
1. Application committed the send intent.
2. Provider accepted the send request.
3. System has delivery evidence per the channel's contract.
4. User performed the valid business action.
```

Step 4 must never be inferred from step 2 or step 3. Even if read-receipt evidence exists, that is not an approval decision, a correctly entered OTP, or an authorized payment command.

Providers have differing statuses. For instance, Twilio documentation distinguishes `queued`, `sent`, `delivered`, `undelivered`; the meaning of `sent` is not equivalent to the message reaching the final recipient. When integrating, map accurately per API/channel. [Twilio — Message Status values](https://www.twilio.com/docs/messaging/api/message-resource#message-status-values).

### 3.2. A timeout does not prove the provider did not accept

Two situations can give the client the same timeout error:

```text
Situation A:
Application sends -> failure before provider accepts -> no new message.

Situation B:
Application sends -> provider accepted -> response lost -> new message exists.
```

If the application handles both by creating a new delivery ID and resending, situation B can generate duplicate messages. If the application marks both as sent successfully, situation A loses notifications.

Uncertain outcomes must be represented explicitly, such as `UNKNOWN`, alongside enough metadata to reconcile or safely retry according to provider capabilities. Do not automatically treat every `5xx`, connection reset, or timeout as "definitely not accepted"; certainty depends on fault location and the actual contract.

### 3.3. Attempt count differs from accepted message count

One logical delivery may have three API calls yet only one message accepted by the provider if it supports properly scoped idempotency. All three may also be accepted if no such mechanism exists.

Therefore, track separately:

- The application's logical delivery ID.
- The attempt ID of each try.
- The provider message ID if known.
- Call count and accepted message count on the test provider side.
- Final delivery status if the channel provides such evidence.

A mock that merely counts `send()` calls is insufficient for testing accepted-but-lost-response outcomes.

## 4. A delivery flow model that does not alter approval rules

### 4.1. Business transaction and notification intent

Sample flow:

```mermaid
sequenceDiagram
    participant U as Alice
    participant A as Application
    participant D as Database
    participant W as Notification Worker
    participant P as Provider
    U->>A: Submit purchase request
    A->>D: Transaction: SUBMITTED and outbox intent
    D-->>A: Commit
    A-->>U: Request submitted to workflow
    W->>D: Pick up committed intent
    W->>P: Send notification with stable delivery ID
    P--xW: Error or lost response
    W->>D: Save retry/unknown per contract
    Note over A,D: Request remains SUBMITTED, no approval decision yet
```

Updating the request and writing the send intent sit in the same local transaction. The worker processes only committed intents. If the transaction rolls back, no new intent may be emitted externally from that try.

A transactional outbox closes the gap between writing data and publishing messages by saving business data alongside events in one transaction. Publishing or processing may still repeat, so appropriate idempotency design is required. [AWS Prescriptive Guidance — Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html).

An outbox does not create a shared transaction with email/SMS services and does not guarantee physical delivery exactly once. A worker can still crash after provider acceptance but before saving the result.

### 4.2. Separating delivery state from business state

Example states of a send job:

| State | Meaning |
| --- | --- |
| READY | Intent committed, not yet picked up for processing |
| IN_FLIGHT | Worker is executing an attempt with a lease/ownership by design |
| RETRY_WAIT | Eligible for retry after `nextAttemptAt` |
| UNKNOWN | Unknown whether provider accepted; needs reconciliation or protected retry |
| ACKNOWLEDGED | Provider accepted request; not synonymous with delivered |
| DEAD | No longer automatically retried under current policy |
| EXPIRED or SUPERSEDED | Notification no longer permitted to send due to expiration or replacement |

If a final delivery callback arrives, store an appropriate delivery state such as `deliveryOutcome`; do not turn ACKNOWLEDGED into "user confirmed." A callback reporting undeliverable must also not roll back an already-completed purchase transaction.

The purchase request has its own state, such as DRAFT -> SUBMITTED -> APPROVED/REJECTED. Any change to the send job must preserve business invariants, except for an explicit business action performed by an authorized principal.

### 4.3. Identifying data to retry the right command

A send intent may contain:

```text
deliveryId, businessEventId, aggregateId, aggregateVersion,
tenantId, recipientRef, channel, templateVersion, payloadFingerprint,
createdAt, expiresAt, attemptCount, nextAttemptAt,
submissionState, providerMessageId, deliveryOutcome
```

`deliveryId` stays stable across retries of the same message. Attempt ID changes with each try. Do not generate a new delivery ID solely because a call timed out. If content or recipient changes under a valid business command, create a new intent or use an explicit superseding contract; never reuse the same key for a different payload.

Do not assume every provider supports idempotency, shares the same key retention window, or allows querying by client key. Test adapters against real capabilities and limits, including retries after the deduplication window expires.

## 5. Matrix of faults to inject proactively

| ID | Fault point | Delivery expectation | Business expectation |
| --- | --- | --- | --- |
| F01 | Provider temporarily rejects before acceptance per known scenario | RETRY_WAIT; record attempt | Request remains SUBMITTED |
| F02 | Unable to connect or response too slow | Classify by evidence, possibly UNKNOWN | Do not auto-approve or recreate request |
| F03 | Provider accepts then response lost | UNKNOWN; safe reconciliation/retry | No new business decision |
| F04 | App stops after commit, before worker sends | Intent persists durably across restart | Request not lost and no new approval submission spawned |
| F05 | Worker stops after provider acceptance, before saving ACK | Can reprocess; uses same logical identity | No duplicate business side effects |
| F06 | Invalid address/payload, error classified permanent | DEAD or controlled data-correction flow | Do not arbitrarily send to another recipient |
| F07 | Invalid credentials or suspended provider account | Stop/circuit-break per policy, emit operational alert | Do not relax permissions or skip verification |
| F08 | Provider throttles | Bounded retry per contract | Do not amplify requests infinitely |
| F09 | Accepted, then callback reports undelivered/bounce | Update delivery outcome; recover per policy | Do not treat as user having acted |
| F10 | Duplicate, late, or out-of-order callback | Safely handle repeats, do not overwrite state wrongly | No fake approvals/verifications produced |
| F11 | Submission transaction rolls back | No committed intent to emit | Request stays in pre-command state |
| F12 | Recipient permission or request state changes while job waits | Apply stale/superseded policy | Do not leak content or let out-of-scope links execute |
| F13 | OTP/link expires during provider outage | Do not revive or extend token via retries | Do not verify with expired proof |
| F14 | Failover provider after UNKNOWN outcome | Evaluate duplicates and switching conditions | Do not switch to weaker channel or unverified address |

The matrix needs a healthy control case. If every send fails due to the fixture, the test does not prove the worker can recover and deliver properly once the provider resumes.

Do not test only an immediate HTTP `500`. It does not represent slow responses, acceptance with lost ACK, delivery-failure callbacks, or a worker dying between two data writes.

## 6. A fake provider capable of holding both sides of the truth

### 6.1. Purpose of the fake

The Java 17+ snippet below builds a fake with three modes: accept and ACK, reject before acceptance, or accept then drop response. The fake separately tracks call count and accepted messages.

**This fake has its own example idempotency contract**: same delivery ID and same content returns the same provider message ID; changing content on an old key causes a conflict. Do not infer that any given email/SMS API offers this guarantee.

Illustrative code for `ScriptedNotificationProvider.java`:

```java
package example.failure;

import java.util.LinkedHashMap;
import java.util.Map;

public final class ScriptedNotificationProvider {
    public enum Mode {
        ACK,
        REJECT_BEFORE_ACCEPT,
        ACCEPT_THEN_LOSE_RESPONSE
    }

    public record Command(
            String deliveryId,
            String recipientRef,
            String payloadFingerprint) {}

    public record Receipt(String providerMessageId) {}
    private record Accepted(Command command, Receipt receipt) {}

    public static final class TemporaryProviderFailure
            extends RuntimeException {}

    public static final class DeliveryOutcomeUnknown
            extends RuntimeException {}

    public static final class IdempotencyConflict
            extends RuntimeException {}

    private final Map<String, Accepted> accepted = new LinkedHashMap<>();
    private Mode nextMode = Mode.ACK;
    private int calls;

    public synchronized void nextSendUses(Mode mode) {
        nextMode = mode;
    }

    public synchronized Receipt send(Command command) {
        calls++;
        Mode mode = nextMode;
        nextMode = Mode.ACK;

        if (mode == Mode.REJECT_BEFORE_ACCEPT) {
            throw new TemporaryProviderFailure();
        }

        Accepted previous = accepted.get(command.deliveryId());
        Receipt receipt;
        if (previous != null) {
            if (!previous.command().equals(command)) {
                throw new IdempotencyConflict();
            }
            receipt = previous.receipt();
        } else {
            receipt = new Receipt("provider-message-" + (accepted.size() + 1));
            accepted.put(command.deliveryId(), new Accepted(command, receipt));
        }

        if (mode == Mode.ACCEPT_THEN_LOSE_RESPONSE) {
            throw new DeliveryOutcomeUnknown();
        }
        return receipt;
    }

    public synchronized int calls() {
        return calls;
    }

    public synchronized int acceptedCount() {
        return accepted.size();
    }
}
```

Each fault mode applies only to the next call; subsequent calls default to ACK. The fixture assumes command fields are already valid. `payloadFingerprint` is a comparison label inside the fake, not a security signature or authentication mechanism.

The fake does not actually deliver email/SMS, prove the recipient read it, or simulate TCP timeouts. It deterministically tests decision logic. To test timeouts, error parsing, TLS, or connection resets of a real adapter, use an HTTP stub/proxy or a correspondingly controlled integration environment.

### 6.2. Constraints to uphold when using the fake

Do not reset the `accepted` map when simulating only a worker restart; the provider side must remember accepted messages. Recreating the fake erases external evidence and can mask duplicate-send bugs.

The fake does not simulate idempotency-key retention limits, rate limits, provider-normalized payload modifications, or callbacks. Those behaviors need separate scenarios. If the real provider lacks the fake's idempotency, replace F03/F05 expectations with reconciliation or an explicit duplicate-risk policy rather than keeping the test as-is and claiming safety.

## 7. Integration testing around commit boundaries

### 7.1. Test harness contract

The snippets below are illustrative code residing inside a project integration test class. They require fixtures, services, workers, a test database, and an adapter wired to the fake above; this is not a standalone runnable project.

| Component | Responsibility |
| --- | --- |
| `fixtures.committedDraftRequest()` | Creates a DRAFT request, creator Alice, and valid approver; commits fixture |
| `application.submit(...)` | Runs real service; upon returning success, submission transaction committed |
| `worker.runOneDueDelivery()` | Processes one eligible delivery; state changes of that run complete |
| `inspect.request(...)` | Reads committed data in a fresh context |
| `inspect.businessSnapshot(...)` | Captures invariant business data, separate from notification transport state |
| `inspect.delivery(...)` | Reads send job, delivery ID, attempt count, and next attempt timestamp |
| `clock.advanceTo(...)` | Controls time without sleeping |
| `faults` | Injects faults at specified positions in transactions/workers |

A business snapshot may include state, version, total amount, creator, approval record, and financial commands. Send state and attempt logs are inspected separately because they are allowed to change when the worker retries. If the system maintains valid attempt audits, do not mistake those audit changes for an unauthorized business side effect.

### 7.2. F01: provider failure does not drop the pending-approval step

```java
@Test
void providerRejectionKeepsTheRequestAwaitingApproval() {
    var f = fixtures.committedDraftRequest();
    provider.nextSendUses(Mode.REJECT_BEFORE_ACCEPT);

    application.submit(f.alice(), f.requestId(), "submit-key-1");

    assertEquals("SUBMITTED", inspect.request(f.requestId()).state());
    assertEquals(1, inspect.notificationIntentCount(f.requestId()));
    assertEquals(0, provider.calls());
    var beforeWorker = inspect.businessSnapshot(f.requestId());

    worker.runOneDueDelivery();

    assertEquals(1, provider.calls());
    assertEquals(0, provider.acceptedCount());
    assertEquals("RETRY_WAIT", inspect.delivery(f.requestId()).state());
    assertEquals(0, inspect.approvalCount(f.requestId()));
    assertEquals(beforeWorker, inspect.businessSnapshot(f.requestId()));
}
```

The test assumes the worker does not auto-run in the background within the fixture; therefore `provider.calls() == 0` right after submit is meaningful. In an application with a real scheduler, disable automatic scheduling and invoke the worker controllably in this test to avoid schedule dependencies.

Do not merely assert "no exception thrown." Required evidence is that the request entered SUBMITTED, the intent was saved, sending was attempted, and business state did not shift to approved or back to DRAFT.

### 7.3. F03: provider accepts then response lost

This test configures the worker to know the fake provider supports idempotency, so UNKNOWN can be retried using the same command when due:

```java
@Test
void lostResponseRetriesTheSameLogicalDelivery() {
    var f = fixtures.committedDraftRequest();
    application.submit(f.alice(), f.requestId(), "submit-key-2");
    var beforeWorker = inspect.businessSnapshot(f.requestId());
    var originalDeliveryId = inspect.delivery(f.requestId()).deliveryId();

    provider.nextSendUses(Mode.ACCEPT_THEN_LOSE_RESPONSE);
    worker.runOneDueDelivery();

    assertEquals("UNKNOWN", inspect.delivery(f.requestId()).state());
    assertEquals(1, provider.calls());
    assertEquals(1, provider.acceptedCount());
    assertEquals(beforeWorker, inspect.businessSnapshot(f.requestId()));

    clock.advanceTo(inspect.delivery(f.requestId()).nextAttemptAt());
    worker.runOneDueDelivery();

    assertEquals(2, provider.calls());
    assertEquals(1, provider.acceptedCount());
    assertEquals("ACKNOWLEDGED", inspect.delivery(f.requestId()).state());
    assertEquals(originalDeliveryId,
                 inspect.delivery(f.requestId()).deliveryId());
    assertNotNull(inspect.delivery(f.requestId()).providerMessageId());
    assertEquals(beforeWorker, inspect.businessSnapshot(f.requestId()));
}
```

Call count is two while fake accepted message count is one. This verifies the fake's contract and how the worker reuses the command; it does not prove physical exactly-once delivery for providers lacking the same mechanism.

Add a case with the same delivery ID but a different payload/recipient to confirm it triggers a conflict and does not increment accepted message count. Do not modify the fake to silently accept a new payload on an old key, as that blinds the test to erroneous command retries.

### 7.4. F11: transaction rollback does not leak notifications

```java
@Test
void rolledBackSubmissionDoesNotPublishANotification() {
    var f = fixtures.committedDraftRequest();
    var before = inspect.businessSnapshot(f.requestId());
    faults.failAfterOutboxInsertBeforeSubmitCommit();

    assertThrows(InjectedFailure.class, () ->
        application.submit(f.alice(), f.requestId(), "submit-key-3")
    );

    assertEquals(before, inspect.businessSnapshot(f.requestId()));
    assertEquals("DRAFT", inspect.request(f.requestId()).state());
    assertEquals(0, inspect.notificationIntentCount(f.requestId()));

    worker.runOneDueDelivery();
    assertEquals(0, provider.calls());
    assertEquals(0, provider.acceptedCount());
}
```

`InjectedFailure` and fault hooks must be implemented per project so the transaction genuinely rolls back at the chosen spot. If an action token or idempotency record is created during submit, verify they also obey the defined transaction boundary so no phantom success result remains after rollback.

In Spring, rollback depends on exception type and configuration. Defaults typically roll back on RuntimeException/Error and do not automatically roll back on every checked exception; configuration can alter this. Tests must read committed state rather than inferring rollback merely from annotations or an exception appearing. [Spring Framework — Rolling Back a Declarative Transaction](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/rolling-back.html).

### 7.5. F04/F05: restarting the right failing side

For F04, commit submit, stop the worker before sending, then start a new worker sharing the same database. The intent must still be found and processed per policy.

For F05, let the provider accept and return ACK, but inject a failure before the worker commits the result. After restart/lease expiration, the job can be reclaimed. Keep provider-side data intact and verify delivery ID/payload do not change, state recovers accurately, and the purchase request is not submitted for approval again.

F03 and F05 can both lead to reprocessing, yet the failure lies at two different boundaries. Testing only network response loss does not prove behavior after worker state-write failure is correct.

### 7.6. Client resending command during provider outage

Notification send retries and business command retries are two things that must be tested separately. In this illustrative contract, when Alice resends the same `submit` command with the same idempotency key and same content, the system returns the committed command's outcome, preserving the request and notification intent. The client does not need to create a new purchase request to recover from an unsent email.

```java
@Test
void repeatedSubmissionDuringProviderFailureKeepsOneBusinessCommand() {
    var f = fixtures.committedDraftRequest();
    var submitKey = "submit-key-4";
    application.submit(f.alice(), f.requestId(), submitKey);
    var committed = inspect.businessSnapshot(f.requestId());
    var deliveryId = inspect.delivery(f.requestId()).deliveryId();

    provider.nextSendUses(Mode.REJECT_BEFORE_ACCEPT);
    worker.runOneDueDelivery();
    assertEquals("RETRY_WAIT", inspect.delivery(f.requestId()).state());

    application.submit(f.alice(), f.requestId(), submitKey);

    assertEquals(committed, inspect.businessSnapshot(f.requestId()));
    assertEquals(1, inspect.notificationIntentCount(f.requestId()));
    assertEquals(deliveryId, inspect.delivery(f.requestId()).deliveryId());
    assertEquals("RETRY_WAIT", inspect.delivery(f.requestId()).state());
    assertEquals(1, provider.calls());
    assertEquals(0, provider.acceptedCount());

    clock.advanceTo(inspect.delivery(f.requestId()).nextAttemptAt());
    worker.runOneDueDelivery();

    assertEquals(2, provider.calls());
    assertEquals(1, provider.acceptedCount());
    assertEquals("ACKNOWLEDGED", inspect.delivery(f.requestId()).state());
    assertEquals(deliveryId, inspect.delivery(f.requestId()).deliveryId());
    assertEquals(committed, inspect.businessSnapshot(f.requestId()));
    assertEquals(1, inspect.notificationIntentCount(f.requestId()));
}
```

The test still uses a fixture without a background scheduler. Re-calling `submit` must not immediately trigger a send or reset the retry schedule; the worker continues processing the existing intent on the stored schedule. Inspecting the snapshot including version, total amount, and approval record detects if the command executed an extra time even if the final state remains SUBMITTED.

The `submit` command's idempotency key and `deliveryId` have different scopes; do not use the count of provider-accepted messages to conclude the business command ran only once. Add cases where the same key with different request/content is rejected per contract, the same key string in another tenant is properly partitioned, and replay by an unauthorized principal is blocked before returning sensitive data or causing side effects. Application idempotency retention limits must also be defined separately from the provider's deduplication window.

## 8. Retrying and switching providers without creating abuse paths

### 8.1. Classify errors by contract, not just a single code

Invalid payload errors typically require data fixes and should not retry infinitely. Credential errors may need operational intervention. Throttles require pacing per provider limits. UNKNOWN outcomes must be handled according to idempotency/lookup capabilities and corresponding deadlines.

Do not assume all 4xx errors are permanent or all 5xx errors are safe to retry. Adapters should map responses and transport errors into meaningful categories, accompanied by available evidence regarding whether acceptance occurred.

Tests should minimally confirm:

- Bounded increasing backoff, with jitter if required by design and durable `nextAttemptAt`.
- No retry before the allowed time; Retry-After headers handled per contract.
- Budgets for attempt count/duration and transition to DEAD or reconciliation.
- Worker does not hold long database transactions/business locks across network waits.
- Retries at multiple layers do not silently multiply call counts.

Clocks and jitter sources can be replaced with controllable components in tests. There is no need to sleep for minutes to prove a retry schedule; verify schedule state and advance time intentionally.

### 8.2. Switching providers after UNKNOWN can send duplicates

A key deduplicated at provider A is not automatically known to provider B. If A accepted but lost the response, immediately sending via B can create two messages even when both adapters have their own idempotency.

Policy may choose to reconcile with A first, wait a bounded interval, allow duplicate notifications for informational content, or require manual handling. Decisions must be clear per notification type. Do not claim exactly-once across two providers merely for passing the same key string.

For sensitive OTPs/links, switching providers must not mean switching to an unverified user-entered email/phone number, sending security content over a weaker channel, or extending proof validity.

### 8.3. Resend is an authorized and rate-limited action

A "resend" endpoint must check who is allowed to resend notifications for which object, rate limits, and whether the notification is still valid. Bob must not resend Alice's request notification merely by knowing a delivery ID, change the recipient, or view content/tokens through error screens.

Separate transport retries of the same delivery from business commands like "issue a new code" or "change recipient." New commands require authorization policies, deduplication, and invalidation of old proof if required by contract.

## 9. Do not let notification failures bypass approval or verification barriers

### 9.1. Approval email only leads to an action requiring re-validation

In this lesson's model, an email link does not grant blanket approval authority by itself. When a user executes a decision, the server must verify identity, tenant, permissions on the request, current state, version, and no-self-approval rules.

If a request was canceled or already decided before the email arrived, the old link must not cause unauthorized new state transitions. If Carol's permissions were revoked, an email sent earlier does not preserve approval authority indefinitely.

For products intentionally using capability-style links in place of login, a different contract is needed covering scope, expiration, usage count, and revocation. Do not mix the two models by temporarily dropping login just because the provider is failing.

Required cases include late-arriving links, reuse after decision, unauthorized user using the link, requester self-approving, and two people concurrently approving the same version. Viewing a page/link via GET should not automatically count as an approval decision; an explicit confirmation action per application contract is required.

### 9.2. OTPs and recovery links are not valid merely because they were delivered

For OTPs/links, assertions must verify verification state and the protected action, not just notification state. Key cases:

| Case | Guarantee to verify |
| --- | --- |
| Provider did not accept OTP | No session/transaction automatically verified |
| Callback reports delivered | Updates delivery evidence only; code not yet verified |
| Slow queue arrives after expiresAt | Old code cannot execute the action |
| Retry of same delivery | Does not alter expiresAt or reset failed attempt count outside contract |
| Issuing new challenge | Old code handled per chosen invalidation policy |
| Provider resumes after outage | Old job does not revive expired challenge |
| Resend exceeds limit | Blocked without weakening proof requirements |

OWASP recommends recovery tokens be time-limited, single-use, and not modify accounts before a valid token is presented. Those rules must continue holding when delivery services fail or deliver slowly. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Do not put OTPs, full links, or secrets into debug responses/logs to "help users during SMS outages." If an alternative recovery workflow exists, that workflow must have its own defined proof and authorization.

### 9.3. Notifications no longer matching current state or recipient

For pending emails containing sensitive content/actions, define policies when the object, recipient, or permissions change. For example, a canceled approval request can turn old notifications SUPERSEDED; a recipient just removed from scope should not continue receiving sensitive details under this flow's policy.

There is no universal rule that every historical notification must use current data. Receipts may need to reflect the event at transaction time; action prompts need to bind to still-valid permissions/state. Tests must specify the exact content type, version, and chosen check boundaries.

## 10. Callbacks are untrusted input requiring authentication and reconciliation

### 10.1. Do not trust providerMessageId or state sent by any arbitrary caller

Callback endpoints must verify the source per provider-supported mechanisms and match the right provider account, message ID, and application delivery. Do not let callbacks pick which tenant/aggregate to update solely via a JSON field or query parameter.

For instance, Twilio provides a request-signature verification mechanism; integration must follow how the provider constructs the request, URL, and parameters, rather than merely checking that a header exists. [Twilio — Validating requests](https://www.twilio.com/docs/usage/security#validating-requests).

Tests must cover callbacks with missing/invalid signatures, valid signatures where message ID does not belong to the active account/delivery, duplicate callbacks, and callbacks containing valid extra fields per contract. Use a real verifier in adapter tests; a mock verifier always returning true does not prove callback authentication works.

### 10.2. Handling duplicate and out-of-order callbacks

Store sufficient callback or version/status metadata to decide updates per contract. Do not just write the last received status into a column and call it the latest state: a late-arriving event can be older than already-recorded information.

Conversely, do not assign a universal increasing integer order to all statuses across every provider. Certain failure transitions or adjustments require specific rules. Design adapters around the actual state transitions, timestamps/versions/event IDs supplied by the contract.

After a callback, verify that approval records, verification status, account permissions, and financial commands remain unchanged if the callback only reports notification delivery. Only an explicit business action with proper evidence may modify those records.

## 11. Observability, reconciliation, and recovery

### 11.1. Metrics that expose business defects

| Category | Metric/evidence |
| --- | --- |
| Backlog | Count of READY/RETRY_WAIT/UNKNOWN, oldest job age by notification type |
| Sending | Attempt rate, latency, error groups, throttles, ACK count |
| Delivery | Delivered/undelivered/bounced based on real evidence |
| Integrity | Orphaned intents, duplicate keys with wrong payload, events missing intent or intents lacking valid event |
| Workflow | Overdue pending-approval requests; zero auto-generated approvals due to send errors |
| Verification | Expired challenges, blocked replays, zero verifications from delivery callbacks |
| Recovery | Backlog drained within deadline, remaining DEAD/UNKNOWN jobs and causes |

Do not use ACK rate to report "users received and acted." Also do not use an empty queue to conclude success if jobs were marked DEAD or deleted.

Observe by appropriate tenant/notification type while avoiding ultra-high-cardinality tags or leaking addresses/tokens. Use controlled correlation identifiers to link business event, delivery, attempt, and provider message.

### 11.2. Reconciling after a provider outage

Capture baseline metrics, inject bounded faults, issue traceable business commands, then recover the provider. Set an observation deadline rather than waiting indefinitely.

Then reconcile:

1. Which business commands committed, rolled back, or had uncertain outcomes on the client side?
2. Did every event requiring notification get the right intents for the right recipient/channel per policy?
3. Was any intent sent even though its source transaction rolled back?
4. Does each delivery have a stable command across retries and the right provider ID?
5. Was stale, expired, or out-of-scope content sent after recovery?
6. Are there unhandled UNKNOWN/DEAD jobs and pending-approval requests needing intervention?
7. Did any unauthorized business change appear during failure or replay?

Read committed data via a fresh transaction/persistence context or suitable observation mechanism. Reading entity caches in a test or rolling back the whole test before commit errors execute can yield false conclusions.

Do not filter only existing intents. Keep an input event list or source data to detect lost/deleted intents; otherwise, failed records can vanish from reconciliation queries.

### 11.3. Manual intervention must also preserve invariants

Replay buttons in operations tools must check permissions, log the operator, reason, and still-valid conditions. Do not allow entering arbitrary new recipients or reviving old tokens merely to drain a backlog.

If another approver is needed to handle an overdue request, that is an assignment/escalation action with its own policy and audit. It does not mean the system auto-approves or treats delivery failure as evidence of consent.

Do not delete failure info and mark all jobs successful to clean up dashboards. Recovery must preserve the ability to distinguish accepted, delivered, expired, superseded, and outcome-uncertain items.

## 12. Tests that create a false sense of security

| Testing approach | What is missed | How to improve |
| --- | --- | --- |
| Only mocking send to throw an exception | No evidence of whether the provider accepted or not | Fake holds provider-side state and fails post-acceptance |
| Only asserting the service throws no error | Intent may have been lost or step skipped | Read business state, outbox, and related records |
| Only asserting send was called once | One call can still lose ACK; retries may be required | Count attempts and accepted messages separately |
| Resetting provider when restarting worker | Erases evidence of already-accepted messages | Persist provider-side state across worker failures |
| Retrying with a new delivery ID | May create a new logical message | Keep ID/payload stable per contract |
| Marking all timeouts as definitive failures | May resend when provider already accepted | Represent UNKNOWN and an appropriate handling flow |
| Treating ACK/delivered as approval or OTP verified | Bypasses business conditions | Verify actions and proof separately |
| Only testing provider recovery | Misses stale tokens/recipients | Mutate time, state, and permissions while jobs wait |
| Test wrapped in rollback without observing commit | Masks transaction/outbox bugs | Use committed fixtures and independent readback |
| Only checking empty queue | Jobs may have been dropped or pushed to DEAD | Reconcile against event list and terminal states |

## 13. Applied exercise

Suppose a purchase request has an approval email expiring in 30 minutes. The provider accepts the email but loses the response, then the delivery service goes down for 40 minutes. During that period, Carol's approval permissions are revoked and the request is reassigned to Dora via a valid command.

1. Determine the state of the request, old delivery, and Carol's permissions/token at each timestamp.
2. Write an F03 test that preserves provider-side evidence that the email was accepted while the application remains UNKNOWN.
3. Advance the clock past 40 minutes and recover the worker; describe which delivery resumes sending and which expires or is superseded.
4. Verify Carol's old link cannot approve the request, even if a delivered callback arrives late.
5. Create a notification for Dora from the valid reassignment event; do not reuse the old key for the new recipient.
6. Attempt a replay from the operations tool using an unauthorized user and verify no business changes occur.
7. Reconcile the approval record, request version, assignment history, delivery/attempt, and provider message; state explicitly which details remain uncertain.

A passing result must prove that provider failure does not become a path to bypass approval, revive old tokens, or cause retries to alter principals or commands unintentionally. Being able to resend notifications is only part of the conclusion; business rules and permissions must hold throughout both failure and recovery phases.
