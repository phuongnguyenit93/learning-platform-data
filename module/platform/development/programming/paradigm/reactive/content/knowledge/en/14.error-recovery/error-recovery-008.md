# Retrying Operations with Side Effects and the Idempotency Requirement

In the `REACTIVE_PROGRAMMING` module, we build asynchronous pipelines under the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, schedulers, error handling, and testing in the Java ecosystem. A pipeline may need to retry when a request hits a transient network error, an overloaded service, or a dropped database connection. However, retrying an operation with side effects can cause the action to execute multiple times.

For example, a client sends a debit request. The server debits successfully, yet the response is lost. The client times out and resends the request. If the server executes the command again, the account may be debited twice. To retry safely, the system must recognize that resends belong to the same logical business operation and ensure that operation causes no unintended additional side effects. The required property is **idempotency**.

## 1. What Does Retry Actually Do?

In Reactor, `retry` and `retryWhen` react to error signals by resubscribing to the upstream Publisher. They do not resume at the exact line that failed, nor do they automatically restore external system state.

```java
Mono<String> response = remoteClient.fetch()
    .retry(2);
```

`retry(2)` allows up to two resubscriptions after the initial attempt. If all three attempts fail, the final error is propagated downstream. Every resubscription re-runs the upstream portion of the pipeline. If that portion writes data, sends notifications, or calls a side-effecting API, those operations may execute again.

```mermaid
flowchart TD
    A[Subscriber subscribes] --> B[Execute operation]
    B --> C{Result?}
    C -->|Success| D[Emit onNext / onComplete]
    C -->|Error| E{Retries remaining?}
    E -->|Yes| F[Resubscribe upstream]
    F --> B
    E -->|No| G[Emit final onError]
```

Keep in mind that a retry is a fresh execution of the resubscribed source segment. If a source was eagerly constructed and holds an already-running Future, resubscribing may simply observe that same Future result. To issue a fresh request on each attempt, typically wrap the Publisher-creating call inside `Mono.defer`.

## 2. Distinguishing Safe, Idempotent, and Non-Idempotent Operations

A **safe** operation does not alter business state on the server, such as reading information. An **idempotent** operation can be executed multiple times with the same input while leaving the final state equivalent to executing it once. A **non-idempotent** operation can produce additional side effects with each execution.

| Operation | Typical Characteristic | Risk When Retrying |
|---|---|---|
| Reading account details | Usually safe | May add load or read data at a different point in time |
| Setting order status to `CANCELLED` | Can be idempotent if updating to target state | Check accompanying side effects like refunds or emails |
| Incrementing balance by 100 | Non-idempotent | May add 100 on every attempt |
| Creating a new order | Usually non-idempotent if each run generates a new ID | Can create multiple orders |
| Sending confirmation email | Usually non-idempotent | Recipient may receive duplicate emails |
| Inserting a record with a fixed unique key | Can be idempotent | Handle conflicts and differing write payloads |

HTTP methods are also only semantic hints, not substitutes for an API contract. `PUT` is typically designed to be idempotent because it sets a resource to a defined state; `POST` typically creates a resource or triggers an action and is not inherently idempotent. A `POST` API can still support safe retries if it enforces an explicit idempotency key contract.

## 3. Why Timeouts Create Ambiguous Outcomes

When a client receives a timeout, it only knows no response arrived within the deadline. It cannot tell for sure whether the server already executed the operation.

There are at least three possibilities:

1. The request never reached the server, so no side effects occurred.
2. The server received the request but failed before committing side effects.
3. The server committed the side effects, yet the response was lost or arrived too late.

The third case creates an **ambiguous outcome**. Blindly retrying can repeat an already-succeeded action. Therefore, never assume a timeout means the operation did not happen.

```mermaid
sequenceDiagram
    participant C as Reactive Client
    participant S as Service
    C->>S: POST /payments
    S->>S: Record payment
    S--xC: Response lost
    C->>C: Timeout expires
    C->>S: Retry request
    Note over S: Without idempotency key: may record payment again
```

A proper retry policy must handle both failures before execution and failures occurring after execution completed when the response failed to reach the client.

## 4. Using a Stable Idempotency Key per Business Operation

An **idempotency key** is a unique identifier for a single logical operation. The client sends the same key on every retry of that operation. The server uses the key to detect duplicate requests and return the stored outcome instead of executing side effects again.

For example, a payment command might contain:

```java
record PaymentCommand(
    UUID idempotencyKey,
    String accountId,
    BigDecimal amount,
    String currency
) {}
```

The key must be generated once for the logical operation and kept constant across retries:

```java
PaymentCommand command = new PaymentCommand(
    UUID.randomUUID(),
    accountId,
    amount,
    "VND"
);

Mono<PaymentReceipt> payment = paymentService.execute(command);
```

Do not generate a new key inside `defer` or inside the retried function. If each attempt carries a different key, the server treats them as new operations and deduplication breaks down.

The server should store the key alongside a **request fingerprint**. When receiving the same key again:

- If the payload matches and the operation already completed, return the stored result.
- If the key is currently in progress, apply a wait policy, return an in-progress status, or let the client poll status.
- If the key is reused with a different payload, reject the request because one key must never represent two distinct business operations.

The key retention period must exceed the window during which clients, gateways, or message brokers may resend requests. Expiring keys too early allows stale retries to execute again.

## 5. Storing Idempotency Records with Side Effects in One Transaction

For side effects inside the same database, you can store the idempotency record, update business data, and save the result within a single transaction. A unique constraint on the key prevents two concurrent requests from claiming execution of the same operation.

Illustrative data structure:

```sql
CREATE TABLE idempotency_record (
    idempotency_key UUID PRIMARY KEY,
    request_hash VARCHAR(128) NOT NULL,
    status VARCHAR(20) NOT NULL,
    response_json TEXT,
    created_at TIMESTAMP NOT NULL
);
```

Processing flow inside the transaction:

1. Attempt to insert a record with `idempotency_key` and `request_hash`.
2. If the key already exists, compare the hash. If the hash differs, return a conflict error. If completed, return the saved result.
3. If the new request claimed the key, perform the business updates.
4. Save the response result and mark the record `COMPLETED`.
5. Commit the transaction so both the idempotency record and business changes take effect together.

If the transaction rolls back, both the business changes and the new claim record roll back. If two requests with the same key arrive concurrently, the unique constraint or locking mechanism must let one winner proceed. The losing request should re-read status after the winner's transaction finishes; it must never perform the side effect a second time.

This is a conceptual model. When implementing with R2DBC or Spring reactive transactions, all operations in the transaction must participate in the same reactive transaction context. Do not insert a blocking call or an independent JDBC transaction mid-chain assuming it will roll back with the reactive transaction.

## 6. Placing Retry at the Right Boundary in Reactor

In reactive APIs, wrap the Publisher-creating call inside `Mono.defer` so each resubscription creates a fresh attempt. At the same time, pass the same idempotency key on every try:

```java
Mono<PaymentReceipt> execute(PaymentCommand command) {
    return Mono.defer(() ->
            paymentGateway.charge(
                command.accountId(),
                command.amount(),
                command.currency(),
                command.idempotencyKey().toString()
            )
        )
        .retryWhen(Retry.backoff(3, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(3))
            .jitter(0.5)
            .filter(this::isTransientFailure)
            .onRetryExhaustedThrow((spec, signal) -> signal.failure())
        );
}
```

In this example:

- `Mono.defer` invokes `paymentGateway.charge` upon subscription and re-invokes it on each retry.
- `command.idempotencyKey()` stays unchanged across attempts.
- `Retry.backoff(3, ...)` permits up to three retries after the initial try, with growing wait intervals.
- `jitter(0.5)` adds randomness to wait times so clients do not retry simultaneously.
- `filter` allows retries only for failures classified as transient.
- Once retries are exhausted, the final error is propagated downstream.

This code is only safe for side effects if the payment API genuinely enforces the idempotency key contract and retains results long enough. Sending an `Idempotency-Key` header or parameter that the server ignores does not create idempotency.

### Classifying Errors Before Retrying

Not every error resolves itself on retry. A retry policy should distinguish:

| Error Type | Examples | Typical Appropriate Action |
|---|---|---|
| Transient | Timeout, connection reset, HTTP 503 | Bounded retry if operation is safe or has an idempotency key |
| Temporary overload | HTTP 429, rate limiting | Respect `Retry-After` if present; backoff and rate-limit |
| Invalid data | HTTP 400, validation errors | Do not retry with the same payload |
| Unauthorized | HTTP 401/403 | Refresh credentials or return error; avoid blind retries |
| Business conflict | Insufficient balance, invalid state | Do not retry while business state is unchanged |
| Programming bug | Unexpected null, invariant violation | Fix code; retrying usually repeats the failure |

`isTransientFailure` must reflect the client and service contract. Do not use overly broad filters like "retry every `RuntimeException`".

## 7. Side Effects Before and After the Retry Operator

Operator placement dictates which segment re-executes. `retryWhen` resubscribes to its upstream Publisher. Thus, side-effecting steps placed upstream can run on every attempt.

```java
Mono<Result> result = Mono.defer(this::performOperation)
    .doOnNext(this::recordUpstreamResult)
    .flatMap(value -> followUpService.confirm(value).thenReturn(value))
    .doOnError(this::recordAttemptFailure)
    .retryWhen(retryPolicy);
```

In this example, if `followUpService.confirm` fails, `retryWhen` resubscribes to everything upstream of it. `performOperation` and `recordUpstreamResult` may therefore run again, even though the first step already emitted a value. `recordAttemptFailure` observes each attempt's failure because it sits before `retryWhen`. Moving `doOnError` after `retryWhen` observes only the final error after the retry policy finishes rather than intermediate errors.

Never place non-idempotent business side effects in an upstream `doOnNext` assuming it runs only once. For example, sending an email in `doOnNext` before `retryWhen` can resend emails if a downstream step fails and triggers a retry. Use `doOn...` primarily for observation such as logs or metrics; for business side effects, design a step with an explicit idempotency contract.

## 8. Side Effects in Services Outside the Database

A database transaction cannot automatically roll back an HTTP request already executed by another service. For example, an application saves an order to the database and then calls an email service. If the email was sent before the connection dropped ahead of the response, the database transaction cannot unsend the email.

For distributed side effects, you can use a **Transactional Outbox**:

1. Within a database transaction, persist the business state change and an outbox event with a stable ID.
2. A publisher reads unsent events and delivers them to the target system.
3. The publisher can resend the event if delivery confirmation is missing.
4. The consumer records processed event IDs via a unique constraint or inbox table to deduplicate.
5. If the target system supports idempotency keys, pass the event ID as the operation key.

```mermaid
flowchart LR
    A[Command] --> B[Database transaction]
    B --> C[Business state]
    B --> D[Outbox event with stable ID]
    D --> E[Publisher with retry]
    E --> F[Consumer / External service]
    F --> G[Inbox or idempotency record]
    G --> H[Execute side effect at most once per key]
```

An outbox typically provides **at-least-once delivery**. Consumers still require idempotency or deduplication because the same event can be delivered multiple times. If the target service neither supports idempotency keys nor provides state query/reconciliation, you cannot claim retries achieve exactly-once effects across all network failure scenarios.

## 9. Testing Retries and Idempotency

Tests should verify both attempt counts and that retries reuse the same key. Example using Mockito:

```java
UUID key = UUID.randomUUID();
PaymentCommand command = new PaymentCommand(
    key, "account-42", new BigDecimal("100.00"), "VND"
);

when(paymentGateway.charge(anyString(), any(), anyString(), eq(key.toString())))
    .thenReturn(Mono.error(new IOException("connection reset")))
    .thenReturn(Mono.error(new IOException("temporary timeout")))
    .thenReturn(Mono.just(new PaymentReceipt("payment-9001")));

StepVerifier.withVirtualTime(() -> execute(command))
    .thenAwait(Duration.ofSeconds(2))
    .expectNextMatches(receipt -> receipt.id().equals("payment-9001"))
    .verifyComplete();

verify(paymentGateway, times(3)).charge(
    anyString(), any(), anyString(), eq(key.toString())
);
```

This example assumes `execute` uses `Retry.backoff` as earlier and the gateway returns the same result when receiving an already-processed key. In real tests, use `verify` to assert the same key was passed three times and that the request payload did not change. When using virtual time, construct the pipeline inside the `withVirtualTime` supplier so the virtual scheduler is installed before the retry policy schedules backoff.

Repository or integration tests should send the same command twice and verify:

- Only one business state change is recorded.
- Both calls receive the same saved business result.
- Reusing the key with a different payload is rejected.
- Two concurrent requests with the same key do not produce two side effects.
- If the response is lost after commit, the retry returns the stored result instead of re-executing.

Tests checking only mock invocation counts do not prove server-side idempotency. Run integration tests covering unique constraints, transactions, and duplicate-request handling.

## 10. Bounding Retries and Protecting the System

Even when an operation is idempotent, unbounded retries can overload the system. When a service degrades, many clients retrying rapidly can trigger a retry storm and worsen the outage.

A practical policy typically needs:

- Maximum retry attempts.
- Exponential backoff to lengthen wait intervals.
- Jitter to spread retry timing across clients.
- Per-request timeout and an overall operation deadline.
- A transient-error filter avoiding retries on business or configuration errors.
- A circuit breaker or rate limit when a service fails continuously.
- Metrics for retry counts, error types, wait durations, and retry success rates.

Avoid stacking multiple retry layers without calculating total attempts. If the client retries three times and the gateway retries three times per request, the target service may receive up to nine calls. Define clearly which layer owns retries and bound the total operation deadline.

## 11. Checklist Before Retrying an Operation with Side Effects

Before enabling retries, answer these questions:

1. **Can the operation execute multiple times safely?** If not, add an idempotency key or deduplication before retrying.
2. **Is the key stable across all attempts?** Generate the key once per logical operation, never inside the resubscribed source.
3. **Does the server persist results by key?** Check payload fingerprinting, unique constraints, concurrent request handling, and key retention duration.
4. **Can timeouts happen after side effects complete?** Design duplicate requests to return the previous outcome.
5. **Which errors are genuinely transient?** Retry only recoverable errors and honor the service's contract.
6. **Where do side effects sit in the pipeline?** Remember that everything upstream of `retryWhen` re-executes.
7. **Are there distributed operations?** Use outbox/inbox or receiver-side idempotency; never rely on database rollback to undo HTTP calls.
8. **Are retries bounded and observable?** Configure backoff, jitter, timeouts, attempt caps, and metrics.

Retry helps recover from transient failures, yet does not magically make a side-effecting operation safe to repeat. Idempotency must be designed into the business contract and state persistence. Only when every attempt carries the same operation identifier, the server recognizes duplicates, and returns the recorded outcome can a reactive pipeline retry without creating unintended extra side effects.
