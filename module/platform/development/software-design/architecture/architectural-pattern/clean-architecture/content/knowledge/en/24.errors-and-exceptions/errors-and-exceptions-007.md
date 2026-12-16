# Classifying Retryable Failures and Handling Partial Business-Flow Failures

## 1. A Business Flow Can Fail After Side Effects Have Occurred

Suppose a learner enrolls in a paid course. The flow consists of:

1. Reserving a seat in the class.
2. Asking the payment gateway to capture payment.
3. Confirming the `Enrollment`.
4. Sending a confirmation email.

If the payment gateway times out, was the card charged? If `Enrollment` is confirmed but the email service is down, should the enrollment be canceled? If the request is resent, how do you avoid charging twice?

Two problems must be solved:

- **Retryable failure:** an error likely to resolve itself if the operation is reattempted after a delay.
- **Partial failure:** some steps succeeded while a later step failed; the system must resume, compensate, or move to an actionable state.

This lesson belongs to the **Errors and Exceptions** chapter of the Clean Architecture module. The goal is to classify failures by meaning and recoverability, place retries at the right boundary, and design workflows that recover safely after partial commits.

After this lesson, learners will be able to distinguish business rejections, permanent failures, transient failures, and unknown outcomes; select operations safe to retry; design bounded retries; handle partial failures with durable workflows, idempotency, outboxes, and compensations; and test timeouts, duplicate deliveries, and mid-flow crashes.

## 2. Classify Errors by Meaning, Not by Exception Class Alone

A framework/vendor exception name is not enough to decide whether to retry. Adapters must convert technical errors into an **error taxonomy** that the application understands.

| Category | Example | Typical Appropriate Handling |
| --- | --- | --- |
| Business rejection | Class full, learner already enrolled, payment declined | Return business result; do not retry automatically |
| Permanent technical failure | Invalid credentials, invalid request/schema, missing config | Report error; fix data/configuration first |
| Transient failure | Connection reset, rate limit, temporary service unavailability, deadlock | Retryable if the operation is safe and budget remains |
| Outcome unknown | Timeout after sending command; unknown whether provider committed | Query via operation/idempotency key before resending |
| Internal defect | Null bug, violated invariant, broken mapping | Do not retry; fix code and raise alerts |

Examples:
- `PAYMENT_DECLINED` is a business outcome, not a transient failure.
- HTTP 429 can usually be retried according to `Retry-After`, while still respecting overall deadlines.
- HTTP 500 is not retryable by default; the provider might return 500 after applying a side effect.
- SQL deadlocks/serialization failures can usually retry **the entire transaction** with a fresh transaction.
- A unique constraint from a business duplicate is a known conflict, not an error to retry continuously.

**Classify by root cause and side-effect state.** Never catch every exception and retry.

## 3. Distinguishing Business Outcomes from Technical Failures

A use case can return results for situations anticipated in the business contract:

~~~java
public sealed interface EnrollmentResult {
    record Confirmed(UUID enrollmentId) implements EnrollmentResult {}
    record CourseFull() implements EnrollmentResult {}
    record AlreadyEnrolled(UUID enrollmentId) implements EnrollmentResult {}
    record PaymentDeclined(String reasonCode) implements EnrollmentResult {}
}
~~~

These outcomes do not need exceptions to control normal flow. A full course is a business decision that can be shown to the learner.

Conversely, an unreachable database or provider timeout is a technical error. The application can receive a vendor-independent error type:

~~~java
public enum FailureKind {
    TRANSIENT,
    PERMANENT,
    OUTCOME_UNKNOWN
}

public final class DependencyFailure extends RuntimeException {
    private final FailureKind kind;
    private final String dependency;
    private final Duration retryAfter;

    public DependencyFailure(
        FailureKind kind,
        String dependency,
        Duration retryAfter,
        Throwable cause
    ) {
        super("Dependency operation failed: " + dependency, cause);
        this.kind = kind;
        this.dependency = dependency;
        this.retryAfter = retryAfter;
    }

    public FailureKind kind() { return kind; }
    public String dependency() { return dependency; }
    public Duration retryAfter() { return retryAfter; }
}
~~~

This is an illustrative internal contract; sealed error/result types may be used instead of exceptions depending on convention. Do not pass `SocketTimeoutException`, `PSQLException`, or vendor SDK responses into the domain. The adapter classifies them based on the dependency's documentation and semantics.

## 4. A Timeout Does Not Mean the Operation Failed

Suppose the application sends a capture-payment request:

~~~text
Client -> Payment provider: capture payment-123
Provider: capture succeeded
Provider -> Client: response lost
Client: timeout
~~~

The client cannot conclude the payment was not captured. This is an **unknown outcome**. Sending a new capture command with a different key risks charging twice.

How to handle it:

1. Generate a stable operation/idempotency key for that logical capture attempt.
2. Resend with the same key if the provider guarantees idempotency, or query the operation status by key/reference.
3. While status remains unknown, keep the workflow in `PAYMENT_OUTCOME_UNKNOWN`.
4. Advance only when a confirmed outcome arrives or reconciliation decides.

Never map a timeout directly to `PAYMENT_FAILED`. Likewise, never hold a database transaction open while waiting on an HTTP provider; that prolongs locks and exhausts the connection pool.

## 5. When Is a Retry Safe?

An operation is safe to retry when repeating it causes no unintended extra effects, or the system has a mechanism to recognize the same logical execution.

| Operation | Retry? | Conditions |
| --- | --- | --- |
| Read data | Usually yes | With timeout/budget; reads may observe newer snapshots |
| Write with idempotency key | Possibly | Key and payload semantics guaranteed by provider |
| `INSERT` with business unique key | Possibly after checking state | Handle duplicate as already-existing outcome |
| Capture/charge payment | Only with strict controls | Same key and provider supports idempotency/lookup |
| Send email | Possibly | Accept at-least-once delivery or deduplicate |
| Create `Enrollment` without deduplication | Not automatically | Risks creating duplicate records/side effects |
| Send command with unknown outcome | Do not send a new blind command | Query operation first or retry with the same key |

**Idempotent** means executing the same logical request multiple times produces an effect equivalent to executing it once. It does not mean the response payload must be identical at every point in time.

An idempotency key needs to:
- Be generated once per logical operation and stored durably.
- Have a clear scope (merchant/account/operation).
- Be bound to a payload fingerprint; reusing a key with a different payload must be rejected.
- Have a retention window longer than the retry/recovery window.
- Be processed atomically with the operation result.

Generating a new random UUID on every retry does not prevent duplicates; the exact same key must be reused across every attempt of the same operation.

## 6. Bounded Retries: Backoff, Jitter, and Deadlines

Unbounded retries add load precisely when a dependency is overloaded. A sound policy typically includes:

- **Attempt limit:** caps the number of tries.
- **Overall deadline:** does not exceed the time budget allowed by the caller/workflow.
- **Exponential backoff:** increases wait time between attempts.
- **Jitter:** adds randomness so multiple clients do not retry in lockstep.
- **Retry-After:** honors the delay requested by the provider if still within the deadline.
- **Retry budget:** caps the proportion of load generated by retries.

Full-jitter example:

\[
delay_n = random(0,\ \min(cap,\ base \times 2^n))
\]

With `base = 200 ms` and `cap = 5 s`, each attempt picks a random delay between `0` and that attempt's ceiling.

Pseudocode:

~~~java
for (int attempt = 0; attempt < maxAttempts; attempt++) {
    try {
        return operation.execute();
    } catch (DependencyFailure failure) {
        if (failure.kind() != FailureKind.TRANSIENT) throw failure;
        if (attempt == maxAttempts - 1) throw failure;

        Duration delay = fullJitter(attempt, baseDelay, maxDelay);
        if (deadline.wouldExpireBefore(delay)) throw failure;
        sleeper.sleep(delay);
    }
}
~~~

This pseudocode is valid only if `operation.execute()` is safe to retry. For transactions failing due to deadlocks, start a fresh transaction on each attempt; never reuse a rolled-back or aborted connection/transaction.

Do not retry `PERMANENT` or `OUTCOME_UNKNOWN` under the same policy. Unknown outcomes require reconciliation/idempotency; permanent failures require fixing the root cause.

## 7. Avoid Stacked Retries and Budget Timeouts Properly

Suppose the HTTP client retries 3 times, the repository retries 3 times, and the use case retries 3 times. A single request can generate up to 3 × 3 × 3 = 27 dependency calls.

Practical rules:

- Choose **a single layer to own retries for a given dependency operation**.
- Lower layers may retry very specific protocol errors if guaranteed idempotent; upper layers manage deadlines and workflows.
- Do not retry an entire workflow when earlier steps already committed, unless every step is idempotent and the workflow state permits it.
- Each attempt's timeout must be smaller than the remaining overall deadline.
- A circuit breaker stops calling a failing dependency; it **does not replace a retry policy**.
- Bulkheads limit concurrency so one failing dependency cannot exhaust resources across the whole application.

An 8-second deadline cannot allocate 5 seconds per attempt and retry multiple times. You must budget total time across attempts, backoff, and remaining processing.

## 8. Partial Failure: Local Transactions Do Not Span Multiple Systems

A PostgreSQL transaction can atomically write both an `Enrollment` and an outbox row in the same database. It cannot automatically roll back funds already captured at a payment provider or unsend a dispatched email.

Example paid-enrollment flow:

~~~mermaid
flowchart TD
    START["Start registration"] --> RESERVE["Reserve seat + persist workflow"]
    RESERVE --> PAY["Authorize payment"]
    PAY --> CONFIRM["Confirm Enrollment + outbox"]
    CONFIRM --> NOTIFY["Send confirmation"]
    NOTIFY --> DONE["Completed"]
    PAY -->|declined| RELEASE["Release reservation"]
    CONFIRM -->|permanent failure| COMP["Void authorization / compensate"]
    NOTIFY -->|temporary failure| RETRY["Retry notification from outbox"]
    RETRY --> NOTIFY
    RELEASE --> FAILED["Rejected / failed"]
    COMP --> FAILED
~~~

Distinguish clearly:
- **Local ACID transaction:** protects multiple changes within the same resource manager/database.
- **Saga/workflow:** coordinates local transactions and external actions across multiple steps.
- **Compensation:** a counteracting business action, such as voiding an authorization or issuing a refund. It is not a physical rollback of an action that already happened.

If sending the email fails after `Enrollment` committed, you normally do not cancel the `Enrollment`; the outbox worker keeps trying to send. If payment authorization succeeded but confirming `Enrollment` permanently failed, you must void the authorization or transition the workflow to a state requiring manual review.

## 9. Persisting Workflow State to Resume After Crashes

Never hold saga state only in local variables or memory. A process can crash after any step.

Minimal workflow record:

~~~sql
CREATE TABLE enrollment_workflows (
    workflow_id UUID PRIMARY KEY,
    student_id UUID NOT NULL,
    offering_id UUID NOT NULL,
    status TEXT NOT NULL,
    payment_operation_key TEXT NOT NULL UNIQUE,
    enrollment_id UUID,
    last_error_code TEXT,
    updated_at TIMESTAMPTZ NOT NULL
);
~~~

Example states:

~~~text
STARTED
  -> SEAT_RESERVED
  -> PAYMENT_AUTHORIZED
  -> ENROLLMENT_CONFIRMED
  -> COMPLETED

PAYMENT_DECLINED
  -> RESERVATION_RELEASED
  -> REJECTED

PAYMENT_OUTCOME_UNKNOWN
  -> RECONCILING
  -> PAYMENT_AUTHORIZED | PAYMENT_DECLINED

CONFIRMATION_FAILED
  -> COMPENSATION_PENDING
  -> COMPENSATED | MANUAL_REVIEW
~~~

Every state transition must check valid preconditions and be persisted. Workers scan for workflows in retry/reconcile states to resume them. Workflows stuck for too long need alerts and a manual review process; never leave them silently stranded.

## 10. Idempotency, Outbox, and Inbox

**Outbox:** when an `Enrollment` is confirmed, the same database transaction writes:
1. The confirmed `Enrollment` state.
2. An `EnrollmentConfirmed` outbox event.

A worker reads the outbox and sends the event/email. If the worker sends successfully yet crashes before marking the event delivered, it may resend on the next run. Consumers therefore need deduplication via event ID/inbox records or downstream idempotency keys.

~~~mermaid
flowchart LR
    UC["Confirm Enrollment"] --> TX["One DB transaction"]
    TX --> E[("Enrollment row")]
    TX --> O[("Outbox row")]
    O --> W["Outbox worker"]
    W --> S["Email / message provider"]
    S --> D["Mark delivered"]
~~~

Outboxes typically provide **at-least-once delivery**, not end-to-end exactly-once guarantees. Deduplication and idempotency achieve the business effect of once-only execution within the designed scope.

An inbox table can store `consumer_name + event_id` with a unique key. The consumer inserts the inbox record and updates local state in the same transaction; duplicate events do not reapply local side effects.

Never write to the outbox after commit as a separate command: the process can crash between committing the `Enrollment` and inserting the event, losing the notification.

## 11. Compensation Must Reflect Business Semantics, Not Fake Rollback

Payment examples:
- If the card was only **authorized**, compensation may be voiding the authorization.
- If funds were already **captured**, compensation is usually a refund, which takes time and can itself fail.
- If an email was already sent, it cannot be unsent; a correction notice may be sent instead.
- If course access was granted, compensation may revoke access, while considering whether the learner already consumed the content.

Compensations need their own idempotent, retryable operation keys; must record outcomes and timestamps; support `COMPENSATION_PENDING` or `MANUAL_REVIEW` states; preserve step history; and define a policy when compensation itself fails.

**Sagas do not provide system-wide atomic rollback.** They bring the system to an acceptable business state through counteracting actions and eventual consistency.

## 12. Error Contracts Across Clean Architecture Boundaries

The application should understand meaningful outcomes, not vendor exceptions:

~~~java
public sealed interface PaymentOutcome {
    record Authorized(String authorizationId) implements PaymentOutcome {}
    record Declined(String reasonCode) implements PaymentOutcome {}
}

public interface PaymentGateway {
    PaymentOutcome authorize(
        UUID workflowId,
        Money amount,
        String idempotencyKey
    );
}
~~~

The adapter implementing `PaymentGateway`:
- Translates timeouts/connection resets to `TRANSIENT` if the request is known to have caused no side effect or the provider supports retrying with the same key.
- Translates decline responses to `PaymentOutcome.Declined`.
- Translates timeouts with unknown state to `OUTCOME_UNKNOWN`.
- Never leaks SDK exceptions or response classes into application/domain layers.

Technical failures may use exceptions; business outcomes are usually clearer with result types. Choose a consistent convention with needed error codes/metadata while excluding secrets and PII.

## 13. Testing Retries and Partial Failures

### Unit Test: Retry Only Transient Failures

Use a fake sleeper and random generator for deterministic tests; never use `Thread.sleep` in unit tests.

~~~java
@Test
void retriesTransientFailureThenSucceeds() {
    AtomicInteger calls = new AtomicInteger();

    String result = retryPolicy.execute(() -> {
        if (calls.incrementAndGet() < 3) {
            throw transientFailure();
        }
        return "ok";
    });

    assertEquals("ok", result);
    assertEquals(3, calls.get());
}

@Test
void doesNotRetryPermanentFailure() {
    AtomicInteger calls = new AtomicInteger();

    assertThrows(PermanentFailure.class, () ->
        retryPolicy.execute(() -> {
            calls.incrementAndGet();
            throw permanentFailure();
        })
    );

    assertEquals(1, calls.get());
}
~~~

Also test: max attempts, expired deadlines, `Retry-After`, jitter within bounds, and never retrying `OUTCOME_UNKNOWN` blindly.

### Workflow Test: Crash After Payment Authorization

Set up a fake provider with an idempotency store:

1. Seat reservation succeeds.
2. Payment authorization succeeds.
3. Simulate a process crash before confirming `Enrollment`.
4. Recreate the worker from persisted workflow state.
5. Worker looks up the payment operation key and confirms the authorization already exists.
6. Confirm `Enrollment` exactly once.

Assertions:
- Payment provider has only one logical authorization.
- Only one `Enrollment` exists.
- Seat reservation is not duplicated.
- Workflow ends in `COMPLETED`.

### Outbox Test: Sent Successfully, Crashed Before Marking Delivered

1. Worker sends event to fake provider.
2. Fake succeeds, then simulate a crash before updating the outbox row.
3. Worker restarts and picks up the same event ID.
4. Consumer/inbox deduplicates; local side effects apply only once.

### Compensation Test

Payment was authorized, but `Enrollment` is permanently rejected:
- Workflow transitions to `COMPENSATION_PENDING`.
- Void authorization uses the same compensation key on retries.
- Once void is confirmed, workflow transitions to `COMPENSATED`.
- If void exhausts its retry budget, workflow transitions to `MANUAL_REVIEW` and fires an alert.

## 14. Anti-Patterns and Checklist

| Anti-pattern | Risk | Fix |
| --- | --- | --- |
| Retrying every exception | Loops permanent errors, increases load | Classify by error taxonomy |
| Retrying POST with a new key every time | Creates duplicate side effects | Keep a stable idempotency key |
| Treating timeout as definite failure | Double charges / duplicate writes | Unknown outcome + reconciliation |
| Unbounded retries | Queues/load grow without limit | Attempts, deadline, budget |
| Retrying at every layer | Amplifies call counts | Single layer owns retries |
| Holding DB transaction open during provider call | Long locks, connection exhaustion | Short local transactions + saga |
| Sending email before commit | Email falsely reports success | Outbox in the same transaction |
| Committing state then inserting outbox separately | Lost events on crash | State + outbox in one transaction |
| Calling compensation a rollback | Masks eventual failures | Persist compensation state and results |
| Storing saga state only in memory | Cannot resume after crash | Persist workflow checkpoints |
| Ignoring compensation failures | Unreconciled funds/seats | Retries, alerts, manual review |

Before deploying, confirm:
- Is the failure a business rejection, permanent, transient, or outcome unknown?
- Could side effects have happened before a timeout?
- Is the operation idempotent or backed by a stable key?
- What are the retry owner, attempt limit, deadline, and jitter?
- Are retries multiplying across HTTP client, repository, and use case?
- Which steps belong to the same local transaction?
- Is workflow state/checkpoint persisted?
- Do outbox/inbox patterns protect against duplicate delivery?
- Is compensation semantically meaningful and prepared for its own failure?
- Are alerts and manual recovery defined for stuck workflows?
- Do tests simulate crashes, timeouts, duplicate deliveries, and compensation failures?

## 15. Summary

**Retries solve transient errors; workflow recovery solves partially completed business flows.** Retries alone cannot fix every partial failure.

In Clean Architecture:
- Domain/application distinguish business outcomes from meaningful technical failures.
- Outbound adapters translate vendor/driver exceptions into stable error contracts.
- Retries apply only to transient failures, within deadlines, on safe operations.
- Idempotency protects side effects on redelivery; unknown outcomes require lookup/reconciliation.
- Sagas persist checkpoints and use compensation for separately committed steps.
- Outbox/inbox protects delivery when databases and message providers do not share a transaction.
- Unit, workflow, integration, and fault-injection tests prove resilience.

A resilient system does not assume every step always succeeds. It **knows how far it got, what can be retried, what must be compensated, and when human intervention is required**.
