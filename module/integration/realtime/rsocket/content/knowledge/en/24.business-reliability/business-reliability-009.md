# Choosing Retries by Error Type and Avoiding Duplicate Side Effects

In an RSocket system, a request can fail due to a dropped connection, server overload, invalid data, or business rules rejecting the operation. Not every error should be retried. In particular, when a client times out or loses its connection after sending a write command, the server may have completed the side effect even though the reply never reached the client. Retrying the command naively can create two orders, two charges, or two notifications.

Safe retry design must answer two questions before resending:

1. **Is this error likely transient and recoverable?**
2. **If the previous attempt was already processed, will resending create additional side effects?**

Therefore, retries must be driven by error classification, deadlines, and a retry budget. For operations with side effects, a stable idempotency key and result persistence mechanism are required so duplicate sends return the same business outcome.

## 1. Why Can Retries Cause Business Errors?

Suppose a client sends a request to create payment `PAY-9001`:

1. Client sends the request to the server.
2. Server calls the payment gateway and the transaction is approved.
3. Server saves the result to the database.
4. The RSocket connection drops before the response reaches the client.
5. The client sees only a timeout and assumes the operation failed.
6. The client resends the request; the server creates another transaction.

From the client's perspective, the first attempt produced no response. From the server's perspective, the side effect may already be complete. This is an **ambiguous outcome**, unlike a case where the server rejected the request before processing.

Retries only resolve communication or transient failures. They do not guarantee a business operation executes once. To prevent duplicates, the server must recognize submissions belonging to the same logical operation and return the recorded result.

## 2. Classifying Errors Before Retrying

Group errors into three main categories:

| Error category | Examples | Appropriate action |
|---|---|---|
| Transient, recoverable | Dependency temporarily down, controlled overload, connection error before request was sent | Can retry with limits and backoff if the operation is safe to repeat |
| Permanent or request-caused | Validation, wrong route, bad schema, missing permissions, invalid token, business rule rejection | Do not auto-retry; return error so caller fixes data or permissions |
| Ambiguous outcome | Timeout after sending, disconnect while running, response lost after commit | Look up status by operation/idempotency key; resend only with duplicate protection |

Some errors such as HTTP 503 from a dependency or `REJECTED` from server overload may be transient, yet reason codes must be inspected. `APPLICATION_ERROR` does not by itself indicate retryability; it is merely an application-layer error signal. Never write a policy like "retry on any exception".

## 3. Understanding RSocket Error Codes Correctly

RSocket provides protocol error codes that help the requester distinguish several key cases:

| RSocket code | Meaning | Retry decision |
|---|---|---|
| `REJECTED` | Responder rejected a valid request and guarantees it was not processed | Can retry if rejection reason is transient; use backoff and limits |
| `APPLICATION_ERROR` | Application logic emitted an error (`onError`) | Must classify application error code; never retry by default |
| `INVALID` | Request is invalid | Do not retry before fixing the request |
| `CANCELED` (error code) | Responder canceled the request, possibly after starting processing | Outcome may be unknown; requires idempotency or status lookup |
| `CONNECTION_ERROR` | Connection is terminating | In-flight requests have unknown progress; do not blindly retry writes |
| `REJECTED_SETUP` / `INVALID_SETUP` | Server rejected session setup | Check config, auth, and compatibility; retry only if cause can change |

Key point: per the RSocket specification, `REJECTED` guarantees the responder has not processed the request. That is stronger information than a plain timeout. Even so, `REJECTED` can stem from a permanent policy such as lacking permission for a route; retry only when the rejection reason is transient.

The `CANCELED` code inside an `ERROR` frame is not the same as the requester proactively sending a `CANCEL` frame. Both terminate the stream, yet neither implies side effects were rolled back. Canceling a client subscription is not a distributed transaction and does not undo work the server already performed.

## 4. Retry Decision Table by Scenario

| Scenario | Should retry? | Condition |
|---|---|---|
| DNS resolution fails or socket cannot open before sending request | Possibly | Error is transient, endpoint/config is valid, and retries are bounded |
| Server rejects due to overload using `REJECTED` | Possibly | Reason code indicates temporary overload; wait with backoff before retrying |
| Validation or `INVALID` | No | Client must fix data |
| Unauthorized/forbidden | No | Re-authenticate or grant proper permissions |
| Domain conflict, e.g., order already canceled | Usually no | Retry only after business state changes and a new decision is made |
| Timeout after sending write command | Cannot conclude yet | Query by idempotency key or resend with protected key |
| Disconnect after server commit before response | Do not retry blindly | Fetch stored result or resend with same idempotency key |
| Stream emits some items then errors | Do not blindly restart from scratch | Resume from cursor/checkpoint and skip processed items |
| Fire-and-forget | Cannot confirm via response | If confirmation needed, switch contract to request-response/ack or durable broker |

## 5. Backoff, Jitter, and Retry Limits

If many clients retry immediately after experiencing an outage together, they can overload the server further. Use exponential backoff to lengthen wait times gradually:

\[
delay_n = \min(maxDelay, baseDelay \times 2^n)
\]

Where `baseDelay` is the initial wait time, `n` is the retry attempt, and `maxDelay` is the upper bound. Add **jitter** to spread retry timing across clients.

Illustrative configuration:

| Retry attempt | Backoff before jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 onward | Capped at 3 seconds |

A policy should include:

- Maximum retry count.
- Minimum and maximum backoff.
- Jitter.
- Filter permitting only transient errors.
- Overall deadline for the entire operation, not just per-attempt timeout.
- Retry budget capping total retry volume for a client or service.

Never retry infinitely. When the budget is exhausted, return the error to the caller or route the operation into an appropriate reconciliation workflow.

## 6. Selective Retry Example with Reactor

Project Reactor provides `Retry.backoff(...)` with max attempts, exponential backoff, jitter, and exception filtering. Applications should map protocol and dependency errors into stable internal error types before applying policies.

Example defining two application-classified transient errors:

```java
public final class TemporaryDependencyException extends RuntimeException {
    public TemporaryDependencyException(String message, Throwable cause) {
        super(message, cause);
    }
}

public final class TemporaryOverloadException extends RuntimeException {
    public TemporaryOverloadException(String message) {
        super(message);
    }
}
```

Retry policy:

```java
import java.util.concurrent.TimeoutException;

Retry retryPolicy() {
    return Retry.backoff(3, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(3))
        .jitter(0.5)
        .filter(error ->
            error instanceof TemporaryDependencyException
                || error instanceof TemporaryOverloadException
                || error instanceof TimeoutException
        )
        .onRetryExhaustedThrow((spec, signal) -> signal.failure());
}
```

`Retry.backoff(3, ...)` permits up to three retries beyond the initial attempt. `jitter(0.5)` adds randomness to backoff. `filter(...)` ensures validation, authorization, and business errors outside those transient types are not retried.

Applying to a safely repeatable read request:

```java
Mono<OrderView> findOrder(String orderId) {
    return Mono.defer(() -> requester
            .route("orders.find")
            .data(new FindOrderRequest(orderId))
            .retrieveMono(OrderView.class)
            .timeout(Duration.ofSeconds(2)))
        .retryWhen(retryPolicy())
        .timeout(Duration.ofSeconds(8));
}
```

A two-second timeout applies per attempt; an outer eight-second timeout caps the entire chain. `Mono.defer` constructs the request publisher on each subscription/retry. This example allows retrying timeouts because it is an idempotent read. For write commands, a post-send timeout remains an ambiguous outcome and may be resent only with an idempotency key or status lookup mechanism. In real applications, the classifier must intentionally map RSocket/transport and dependency errors into transient types; never wrap every exception in `TemporaryDependencyException`.

## 7. Retries Do Not Replace Idempotency

An operation is idempotent when executing it multiple times with the same intent and input creates no extra side effects compared to executing it once. For instance, setting order status to `SHIPPED` can be idempotent if the server simply sets the status to that value. A command to "add 100,000 VND to balance" is not idempotent if every call adds again.

For write operations such as creating orders, charging, refunding, reserving, or issuing control commands, use an **idempotency key**:

1. Client generates one unique key per logical operation.
2. Client preserves that key across all retry attempts for that operation.
3. Server persists the key alongside caller identity, operation type, request hash, and outcome.
4. Upon receiving the same key and same request again, the server returns the stored result without running the side effect again.
5. If the same key arrives with different request content, the server rejects because the key is being used for a different intent.

The key must be created once per logical operation, never generated fresh per retry. If each attempt uses a different key, the server cannot tell they belong to the same operation.

## 8. Designing the Idempotency Table and Unique Constraint

An idempotency table can contain:

| Field | Role |
|---|---|
| `principal_id` | Authenticated caller; used to scope the key |
| `operation` | Logical operation/route name, e.g., `payments.create` |
| `idempotency_key` | Key created by client and kept across retries |
| `request_hash` | Hash of the canonicalized request |
| `state` | `PROCESSING`, `COMPLETED`, or defined error state |
| `response_payload` | Stored result to return to duplicate requests |
| `created_at`, `completed_at` | Creation and completion timestamps |

Place a unique constraint on the triple `(principal_id, operation, idempotency_key)`. Scoping by principal prevents two callers from accidentally colliding on keys. `principal_id` must come from the authenticated identity, not from a client-supplied `userId` field.

Processing rules:

- Key absent: claim key and execute the operation.
- Key `COMPLETED`, matching hash: return the stored response.
- Key `PROCESSING`: wait within bounds for completion or return an in-progress status so the client can check later; do not execute the side effect in parallel again.
- Key exists with different hash: return a conflict error.

Retain keys longer than the system's permitted retry/replay window. Purging keys too early can cause an old resent request to execute the side effect a second time.

## 9. Writing Idempotency Record and Business Change in One Transaction

If the side effect lives in the same database, claiming the key, updating business state, and saving the response should commit in a single transaction. When the transaction rolls back, neither the business change nor the idempotency outcome is considered complete.

A service can express the contract as:

```java
@MessageMapping("payments.create")
public Mono<PaymentResult> create(
        @Payload CreatePaymentRequest request,
        Principal principal) {
    return paymentService.createOnce(principal.getName(), request);
}
```

DTO carrying a stable key:

```java
public record CreatePaymentRequest(
    String idempotencyKey,
    String orderId,
    BigDecimal amount,
    String currency
) {}
```

`createOnce(...)` is a business abstraction responsible for:

```java
Mono<PaymentResult> createOnce(
        String principalId,
        CreatePaymentRequest request) {

    String requestHash = requestHasher.sha256Canonical(request);

    return idempotencyExecutor.executeAtomically(
        principalId,
        "payments.create",
        request.idempotencyKey(),
        requestHash,
        () -> paymentRepository.create(request)
            .flatMap(payment -> paymentRepository.toResult(payment))
    );
}
```

`executeAtomically(...)` is an illustrative abstraction, not a built-in Spring class. Its contract must ensure claiming the key, running the payment-creation supplier, and persisting the response complete within one reactive transaction. To achieve that, the implementation can coordinate `TransactionalOperator` internally and write `COMPLETED` before committing; the supplier in the example contains only the business change and result generation.

When two requests race to claim a key, the unique constraint allows only one to win. The losing request must read the outcome in a new transaction if its claim transaction became rollback-only, or wait within bounds for the record to transition to `COMPLETED`. Never catch a duplicate-key error and continue using a broken transaction. If using another abstraction, preserve this atomic requirement: a completed key must always match a committed business change, and a business change must never commit without persisting the idempotency outcome.

Request hashes must be computed over a canonical representation, excluding fields that vary per attempt such as transport timestamps or trace IDs. Never use a hash as a replacement for an idempotency key; the hash only confirms that the same key carries the same business content.

## 10. External Side Effects and Transactional Outbox

A database transaction cannot automatically roll back funds already captured by a payment gateway, an email already sent, or a command already delivered to a device. Never hold a database transaction open while awaiting an external system expecting both systems to commit or roll back together.

For cross-service side effects, use **Transactional Outbox**:

1. In one database transaction, save the business change and an outbox record with a unique event ID.
2. Commit the transaction.
3. A relay reads the outbox and delivers the event to a broker or target service.
4. The relay marks it sent after receiving confirmation per contract.
5. The consumer uses the event ID/idempotency key to handle duplicates safely.

Outbox prevents losing events between data commit and notification emission, though relays can resend if interrupted after the receiver processed but before the relay recorded the acknowledgement. Consumers still need dedup/idempotency.

When calling a payment gateway, use a provider-supported idempotency key and pass the exact same key on every retry. If the provider lacks idempotency support, design a stateful workflow, transaction reconciliation, and manual handling/compensation for ambiguous outcomes. End-to-end exactly-once across multiple systems cannot be achieved with `retryWhen` alone.

## 11. Retries by RSocket Interaction Model

Interaction models provide different levels of confirmation:

| Type | Characteristics | Retry rules |
|---|---|---|
| Request-response | One request, at most one response | Retry on transient errors when idempotent or responder sent `REJECTED` before processing |
| Fire-and-forget | No business response | Uncertain whether responder processed; use event ID/dedup or switch to ack if confirmation needed |
| Request-stream | One request, multiple response payloads | On error after some items, resume strictly from cursor/checkpoint; never replay whole stream blindly |
| Request-channel | Both directions may emit multiple payloads | Use sequence/event IDs, per-item or batch ACKs, and checkpoints; never retry whole channel if inputs have side effects |

### Request-response

This is the easiest model to retry because each interaction has a single outcome. Even so, a post-send timeout creates an ambiguous outcome. For write commands, keep the idempotency key unchanged and let the server return the stored result.

### Fire-and-forget

Fire-and-forget is best-effort. Send completion on the requester is not a business acknowledgement that the responder saved or processed the event. For important events, use request-response to receive `ACCEPTED`/`PERSISTED`, or write to a durable broker. If FNF is still used, attach an event ID and design consumer deduplication.

### Request-stream

A stream may have emitted and the client processed many elements before a terminal error occurs. Retrying from the start will resend old elements. Use cursors, sequence numbers, or offsets; checkpoint only after elements are durably processed. New requests resume from the confirmed cursor.

### Request-channel

A channel has concurrent input and output streams. Some incoming commands may already be processed even if the client missed acknowledgements. Attach an event ID to each command and return individual acknowledgements. On recovery, resend only uncompleted commands using the exact same event IDs.

Never automatically resubscribe a non-replayable input publisher, such as a hot source or a publisher reading from a single-use source. Persist commands to durable storage, checkpoint by sequence/event ID, and construct a fresh publisher from unacknowledged items when recovering.

## 12. Do Not Confuse RSocket Resumption with Business Idempotency

RSocket Resumption can continue a session after a transport interruption by restoring session state and exchanging needed frames per protocol. It reduces the need to recreate sessions, yet does not replace business transactions, idempotency keys, or reconciliation.

For example, the server may have called an external payment system before the transport broke. Resuming the session does not roll back the payment or ensure the external system ran only once. Side-effect protection must reside at the business layer and target systems.

## 13. Handling Ambiguous Outcomes with Status Lookup

For high-value operations such as payments, reservations, or control commands, expose a status lookup route by operation ID/idempotency key:

```java
@MessageMapping("payments.status")
public Mono<PaymentStatus> status(@Payload PaymentStatusRequest request,
                                 Principal principal) {
    return paymentService.findStatus(
        principal.getName(),
        request.idempotencyKey()
    );
}
```

When the client times out:

1. Preserve the idempotency key.
2. Call the status route to check `PROCESSING`, `COMPLETED`, `FAILED`, or `UNKNOWN`.
3. If `COMPLETED`, use the stored result.
4. If `PROCESSING`, wait within bounds and query again.
5. If `UNKNOWN`, you can resend with the same key if the server guarantees idempotency.
6. If the state remains unclear, escalate to reconciliation rather than generating a new key.

Do not return `FAILED` simply because the client missed the response. The `UNKNOWN` state carries distinct meaning and prevents creating a new operation when the prior attempt may have succeeded.

## 14. Retry Budgets, Circuit Breakers, and Preventing Retry Storms

Even retries with backoff can amplify load when every request retries together. Combine:

- **Retry budget**: cap retries as a share of total requests or per principal/route over a window.
- **Circuit breaker**: temporarily stop calling a dependency when error rates breach a threshold, then probe carefully in half-open state.
- **Concurrency limit**: bound operations running concurrently.
- **Jitter**: spread retry timestamps.
- **Deadline**: abort the entire operation once caller-allowed time expires.
- **Load shedding**: server rejects early instead of accepting work it cannot process.

If the server returns `REJECTED` due to overload, the client should wait with backoff. If the system provides explicit retry-after hints in payload/metadata, the client can combine them with jitter. Never infer retry timing from `APPLICATION_ERROR` or `CONNECTION_ERROR` without a defined contract.

## 15. Safe Retry Decision Flowchart

```mermaid
flowchart TD
    A[Request fails or times out] --> B{Can error be classified?}
    B -->|Validation/auth/domain permanent| C[Do not retry; return error to caller]
    B -->|Transient| D{Responder REJECTED before processing?}
    B -->|Timeout/disconnect/ambiguous outcome| E{Has idempotency key or status lookup?}
    D -->|Yes, transient reason| F[Backoff + jitter + retry budget]
    D -->|No| E
    E -->|Yes| G[Look up or resend same key]
    E -->|No| H[Do not replay write; reconcile]
    F --> I[Bounded retry]
    G --> J{Already completed?}
    J -->|Yes| K[Return stored result]
    J -->|In progress| L[Wait within bounds then query again]
    J -->|No record yet| M[Execute with same idempotency key]
```

## 16. Testing Retries and Duplicate Side Effects

Tests that merely verify the client "eventually received a response" are insufficient. Verify how many times the side effect actually executed:

1. Send a read request and fail the dependency transiently twice; verify exact retry count and backoff.
2. Send a validation/authorization failure; verify zero retries.
3. Return `REJECTED` for overload; verify the client waits and retries within budget.
4. Sever the connection before the server receives the request; verify safe retry.
5. Sever the connection after server commit but before response; resend same key and verify only one business record exists.
6. Send two concurrent requests with the same principal, operation, and key; verify only one side effect executes.
7. Reuse the same key with a different payload hash; verify server returns conflict.
8. Simulate a payment gateway timeout after approving a transaction; verify the same provider idempotency key returns the same transaction.
9. Have a stream emit some events and error; verify cursor resume does not reprocess checkpointed events.
10. Cancel a request-channel after several commands; verify commands are deduplicated when resent.
11. Test key expiration past the retention window and reconciliation policy for late arrivals.

Track retry counts, retry reasons, idempotency hits, key conflicts, requests in `PROCESSING`, `UNKNOWN` outcomes, dropped duplicate events, and actual side effects. Never log tokens or sensitive payment details.

## 17. Production Retry Design Checklist

- [ ] Every error is classified as transient, permanent, or ambiguous outcome.
- [ ] Only allowlisted errors are retried; never retry all exceptions.
- [ ] Maximum attempts, exponential backoff, jitter, and overall deadline are configured.
- [ ] Retry budget and concurrency limits exist to prevent retry storms.
- [ ] `REJECTED`, `APPLICATION_ERROR`, `CANCELED`, and `INVALID` are interpreted per protocol and application codes.
- [ ] Write operations carry a stable idempotency key across all attempts.
- [ ] Keys are scoped by authenticated principal and operation.
- [ ] Request hashes detect reusing the same key for different content.
- [ ] Unique constraints and transactions guard idempotency records alongside business updates.
- [ ] External side effects use provider idempotency or outbox/reconciliation workflows.
- [ ] Fire-and-forget is never treated as a business acknowledgement.
- [ ] Streams/channels carry event IDs, cursors, sequences, and checkpoints.
- [ ] Post-send timeouts/disconnects are treated as potentially ambiguous outcomes.
- [ ] Tests cover post-commit failures, concurrent retries, and duplicate requests.
- [ ] Metrics track retries, idempotency hits, duplicates, and unknown states.

Safe retrying combines error classification with the ability to repeat operations without multiplying side effects. Backoff and jitter let systems recover from transient errors; idempotency keys, transactions, outbox, and status lookups protect business state when responses are lost or the client does not know if the prior attempt succeeded. For streams and channels, cursors and event IDs enable resuming from confirmed positions instead of replaying everything.

## References

- [RSocket Protocol — Error Codes and Interaction Models](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Project Reactor — RetryBackoffSpec API](https://projectreactor.io/docs/core/release/api/reactor/util/retry/RetryBackoffSpec.html)
- [Project Reactor — Retry API](https://projectreactor.io/docs/core/release/api/reactor/util/retry/Retry.html)
