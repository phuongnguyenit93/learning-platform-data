# Retry Storms, Retry Bounds, and Idempotency

When a service depends on a database, message broker, or remote API, transient errors can arise from timeouts, dropped connections, rate limits, or a restarting node. Retrying gives an operation a chance to succeed once a brief glitch passes. However, if many clients retry immediately at the same time, load on the struggling service increases further. That phenomenon can escalate into a **retry storm**, turning a minor hiccup into a widespread outage.

A safe retry policy must answer four questions: which errors can be retried, how many times at most, how long to wait between attempts, and how to ensure repeated execution does not create duplicate side effects. In Reactor, `retryWhen` paired with `Retry` expresses retry policies directly inside a `Mono` or `Flux` pipeline. Business- and storage-level idempotency protects the system when the outcome of a prior call is indeterminate.

This lesson belongs to the **Reactive Systems** chapter of the `REACTIVE_PROGRAMMING` module, focusing on asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; it also uses `Mono`, `Flux`, operators, schedulers, error handling, and pipeline testing in the Java ecosystem.

## 1. What Does Retry Actually Do?

In Reactor, retry does not resume from the exact point of failure. Upon receiving `onError`, the retry operator resubscribes to the upstream Publisher. With a cold Publisher created per subscription, the source operation generally executes again from the beginning.

```java
Mono<Profile> profile = profileClient.findById(profileId)
    .retry(2);
```

If the first call fails, `retry(2)` allows up to two resubscriptions. Total executions can be three: one initial attempt and two retries. If the source completes normally, retry does nothing. If the source errors after emitting some elements, a new subscription may restart the stream and re-emit those earlier elements.

This has an important consequence for `Flux`: downstream may have already received partial data before the error occurred. When retry resubscribes to the source, those elements can appear again. Therefore, retrying a stream does not mean resuming cleanly from the failing element. To resume from a checkpoint, the application must persist the processed position and construct a new source starting after that checkpoint.

### Distinguishing Attempt Count from Retry Count

| Configuration | Max Retries | Max Total Attempts |
|---|---:|---:|
| No retry | 0 | 1 |
| `retry(1)` | 1 | 2 |
| `retry(2)` | 2 | 3 |
| `retry(3)` | 3 | 4 |

When naming configurations or metrics, distinguish `attempt` (one execution) from `retry` (one resubscription). Ambiguous naming easily causes actual limits to be miscalculated.

## 2. Not Every Error Should Be Retried

Retries are helpful only when the next execution is likely to succeed and repeated execution is safe. A validation error or malformed payload will not vanish after 200 milliseconds. Retrying those errors only adds load and delays feedback to the caller.

Errors can be classified as follows:

| Error Category | Example | Typical Appropriate Policy |
|---|---|---|
| Transient connection-level | Connection reset, transient DNS failure, restarting node. | Bounded retry with backoff. |
| Overload or rate limiting | HTTP 429, certain 503 responses. | Honor `Retry-After` if present, reduce concurrency, and retry with bounds. |
| Timeout with indeterminate outcome | Client timed out, yet server may have executed the operation. | Retry only if the operation is idempotent or carries an idempotency key. |
| Auth/permission failure | HTTP 401 or 403, invalid token. | Refresh credentials per policy; do not retry blindly. |
| Data/business failure | Validation failure, invalid state transition. | Return error or handle according to business rules. |
| Constraint violation | Unique constraint, foreign key, invalid data. | Typically do not retry the same payload; fix data or handle conflict. |

Classification must be based on exception type, response code, and operation context. Do not retry every `RuntimeException` or every `WebClientResponseException` with a blanket predicate.

### Retry Only Errors Classified as Transient

```java
boolean isTransient(Throwable error) {
    return error instanceof IOException
        || error instanceof TimeoutException
        || error instanceof ServiceUnavailableException;
}

Mono<Inventory> loadInventory(String sku) {
    return inventoryClient.fetch(sku)
        .retryWhen(Retry.max(2).filter(this::isTransient));
}
```

This example merely illustrates filtering by error type. In a real application, inspect the specific exceptions thrown by your HTTP client, database driver, or broker. An `IOException` may represent a transient fault, or it may indicate an unrecoverable condition. The predicate should reflect the dependency's contract.

## 3. Bounding Retries to Avoid Infinite Loops

Unbounded retries keep requests alive too long, tie up resources, and keep hammering a failing dependency. For interactive requests, set a maximum retry count and an overall operation deadline.

`Retry.max(n)` bounds retries after the initial execution:

```java
Mono<Quote> quote = quoteClient.fetch(symbol)
    .retryWhen(Retry.max(2));
```

`Retry.fixedDelay(n, delay)` waits a fixed interval between retries:

```java
Mono<Quote> quote = quoteClient.fetch(symbol)
    .retryWhen(Retry.fixedDelay(
        3,
        Duration.ofMillis(250)
    ));
```

Fixed delay is simple, but many clients may retry at the exact same instant. When thousands of requests fail together, retries create synchronized load spikes. For distributed systems, exponential backoff combined with jitter is usually more appropriate.

### Total Wait Time Must Also Be Bounded

Suppose each call has a 1-second timeout and policy allows three retries. Execution wait time alone can reach roughly four seconds, excluding backoff, scheduling, and other processing. If the caller only allows the request to live for two seconds, that policy is misaligned.

You can set a per-attempt timeout and an overall timeout across the entire retry chain:

```java
Mono<Quote> quote = Mono.defer(() ->
        quoteClient.fetch(symbol)
            .timeout(Duration.ofSeconds(1))
    )
    .retryWhen(Retry.backoff(2, Duration.ofMillis(100))
        .maxBackoff(Duration.ofMillis(500))
        .filter(this::isTransient))
    .timeout(Duration.ofSeconds(2));
```

The timeout inside `defer` applies to each source invocation. The outer timeout bounds total time the caller waits for the retry chain. When the overall timeout expires, downstream receives an error and cancels the upstream subscription. A blocking client that does not support cancellation may still keep running on a background thread; configure timeouts directly on the HTTP client or driver whenever possible.

## 4. Exponential Backoff and Jitter

Exponential backoff increases the wait interval after each failure. A simple form is:

\[
d_n = \min(d_{max}, d_0 \times 2^n)
\]

Where:

- `d0` is the initial wait interval.
- `n` is the retry index.
- `dmax` is the maximum wait interval cap.

For example, with `d0 = 100 ms` and `dmax = 2 s`, the base wait sequence is 100 ms, 200 ms, 400 ms, 800 ms, 1,600 ms, and then capped at 2 seconds.

Jitter adds randomness to the wait interval so clients do not retry simultaneously. If all clients fail at the same moment and each waits exactly 400 ms, they will generate a synchronized burst of new requests together. Jitter spreads those moments across a wider window.

Reactor supports exponential backoff via `Retry.backoff`:

```java
Retry retryPolicy = Retry.backoff(
        4,
        Duration.ofMillis(100)
    )
    .maxBackoff(Duration.ofSeconds(3))
    .jitter(0.5)
    .filter(this::isTransient)
    .doBeforeRetry(signal -> log.warn(
        "Retry attempt {}, cause: {}",
        signal.totalRetries() + 1,
        signal.failure().toString()
    ));

Mono<Inventory> inventory = inventoryClient.fetch(sku)
    .retryWhen(retryPolicy);
```

`Retry.backoff(4, ...)` allows at most four retries after the initial attempt. `maxBackoff` caps the base delay, `jitter` adds randomized variance, and `filter` permits retries only for classified errors. The `doBeforeRetry` callback is suitable for recording metrics or concise logging; avoid blocking I/O or business side effects inside this callback.

Jitter does not replace retry bounds. A policy with jitter but infinite retries can still produce sustained load. Combine maximum attempts, deadlines, concurrency limits, and circuit breakers where appropriate.

## 5. How Retry Storms Form

A retry storm typically begins when a dependency slows down or errors. Clients hit timeouts and retry immediately, driving request volume up. The already overloaded dependency must process additional repeated requests, driving latency and error rates even higher. More clients time out and retry, creating an amplifying feedback loop.

```text
Dependency begins slowing down
          |
          v
Requests time out across many clients
          |
          v
Clients retry nearly simultaneously
          |
          v
Request volume to dependency increases
          |
          v
Dependency becomes more overloaded, latency rises
          |
          +-----------> timeouts and retries keep increasing
```

Factors that worsen retry storms:

- Retrying immediately or using identical fixed delays across all clients.
- Unbounded retries or excessively high retry counts.
- Every service tier retrying independently without sharing a deadline.
- No limit on active in-flight requests.
- Retrying validation, authentication, or unrecoverable errors.
- Clients retrying write operations without idempotency.
- Ignoring `Retry-After` or overload signals from dependencies.
- Increasing retry counts to mask persistent latency or capacity issues.

### Multi-Tier Retries Can Multiply Call Counts

Suppose the gateway allows up to three retries and a downstream service also allows up to three retries. Each tier can make four attempts including the initial call. In the worst case, a single initial request can generate up to 16 calls at the deeper tier. Across three tiers with the same policy, the theoretical maximum rises to 64 calls.

| Tiers with Retries | Total Attempts per Tier | Max Calls at Final Dependency |
|---:|---:|---:|
| 1 | 4 | 4 |
| 2 | 4 | 16 |
| 3 | 4 | 64 |

This multiplication occurs when each upper-tier attempt triggers the full retry policy of the lower tier. In practice, timeouts, errors, and branching may alter the exact count. Even so, the example shows how independent retries across tiers amplify load very quickly.

Decide which tier owns retries for a dependency. If multiple tiers must retry, share deadlines, bound total attempts, and avoid accidentally multiplying policies.

## 6. Idempotency: The Condition for Safe Write Retries

An operation is idempotent if executing it once or multiple times with the same input yields the same observable result.

\[
f(f(x)) = f(x)
\]

For instance, setting an order status to `SHIPPED` can be idempotent if the operation merely writes the target state without generating new side effects each time. Conversely, "add 100 points" is not idempotent: calling it twice adds 200 points.

| Operation | Can Be Idempotent? | Condition |
|---|---|---|
| Read data by ID | Usually yes. | Same read conditions and data snapshot yield the same result at a point in time. |
| Set status to `CANCELLED` | Potentially. | Target-state command produces no repeated side effects. |
| Create a new order | Not by default. | Requires an idempotency key or unique command ID. |
| Decrement inventory by 1 unit | Not by default. | Must record processed command/event in the same transaction. |
| Send email or notification | Not by default. | Requires a deduplication key at the sender or a stateful outbox. |
| Charge credit card | Not by default. | Use a provider-supported idempotency key and store the corresponding result. |

Retrying a write operation after a timeout is especially risky because the client does not know whether the server executed it. The server may have committed to the database while the response was lost on the network. If the next retry creates a new transaction, it duplicates the side effect.

## 7. Idempotency Keys for Requests with Side Effects

An idempotency key is a stable identifier for a single business intent. The client generates the key once for the command, then resends the exact same key across all retries. The server stores the key along with the processing result and returns the previous result if the same command arrives again.

Example client sending a payment command:

```java
record PaymentCommand(
    String orderId,
    BigDecimal amount,
    String idempotencyKey
) {}

Mono<PaymentResult> charge(PaymentCommand command) {
    return Mono.defer(() -> paymentClient.charge(
            command.orderId(),
            command.amount(),
            command.idempotencyKey()
        ))
        .retryWhen(Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(1))
            .jitter(0.5)
            .filter(this::isTransient));
}
```

`idempotencyKey` lives inside the command and is reused across all subscriptions. Do not generate a new key inside `Mono.defer`, because every retry re-invokes the supplier; if the key is generated there, every attempt becomes a new command and deduplication ceases to work.

For HTTP APIs, the key is typically sent in a header such as `Idempotency-Key`. The server must specify key retention duration, uniqueness scope, how to handle the same key with a different payload, and what to return while the initial request is still in progress.

### The Server Must Store Key and Result Atomically

An idempotency table can store:

```sql
CREATE TABLE idempotency_record (
    idempotency_key VARCHAR(120) PRIMARY KEY,
    request_hash VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    response_payload TEXT,
    created_at TIMESTAMP NOT NULL
);
```

General processing flow:

1. Receive key and compute hash from normalized payload.
2. Insert key record in a transaction with a unique constraint.
3. If key already exists and hash matches, return the stored result or an in-progress status.
4. If key already exists with a different hash, reject because the same key is being reused for a different command.
5. Execute the business side effect.
6. Persist the result and mark the command complete within the appropriate transaction.

A unique constraint prevents two concurrent requests using the same key from executing the side effect simultaneously. Checking the key and recording the result must be protected by a transaction or equivalent synchronization. Performing a `SELECT` check followed by an operation outside a transaction leaves a race condition: both requests can observe the key as absent.

If the side effect resides in a system outside the database, a local transaction alone cannot guarantee atomicity across both systems. In that case, you need provider-level idempotency keys, outbox/inbox, a saga, or an appropriate coordination protocol.

## 8. Deduplication for Event Consumers

Message brokers commonly provide at-least-once delivery: a message can be redelivered if a consumer finishes processing yet crashes before committing the offset/ack. Consumers must be idempotent so repeated events do not apply state changes twice.

An inbox pattern stores processed `eventId` values in the same transaction as projection updates:

```text
BEGIN TRANSACTION
    INSERT event_id INTO processed_event
        (unique constraint on event_id)

    IF insert succeeds:
        apply event to projection
    ELSE:
        event was already processed; skip projection update
COMMIT

ACK message only after transaction commits
```

Illustrative Java example:

```java
Mono<Void> handle(OrderEvent event) {
    return transactionalOperator.transactional(
        inboxRepository.insertIfAbsent(event.eventId())
            .flatMap(inserted -> {
                if (!inserted) {
                    return Mono.empty();
                }

                return orderProjection.apply(event);
            })
    );
}
```

The snippet assumes `insertIfAbsent` performs a unique-constrained insert returning `true` when a new row is created and `false` when the event already exists. In real systems, unique conflict handling and `insertIfAbsent` implementation depend on the database. Acknowledge the message only after the transactional publisher completes successfully.

If the consumer crashes after transaction commit but before acknowledgement, the broker can redeliver the event. On the second attempt, the inbox detects that `eventId` already exists and skips the duplicate side effect, allowing the consumer to acknowledge. This combines at-least-once delivery with idempotent processing for reliable business outcomes.

## 9. Retries and Idempotency in Reactor

A retry pipeline must wrap the exact portion of work eligible for re-execution. Avoid placing a broad retry around a chain containing multiple unrelated side effects.

Example retrying only the read call:

```java
Mono<Customer> customer = customerClient.findById(customerId)
    .retryWhen(Retry.backoff(3, Duration.ofMillis(100))
        .maxBackoff(Duration.ofSeconds(2))
        .jitter(0.5)
        .filter(this::isTransient));

Mono<OrderResult> result = customer
    .flatMap(value -> orderService.createFor(value));
```

Here, failures in `createFor` are not retried by the policy placed on the `customer` publisher. This prevents an order-write failure from unnecessarily re-executing the customer read call.

If retry is placed at the end:

```java
Mono<OrderResult> risky = customerClient.findById(customerId)
    .flatMap(orderService::createFor)
    .retryWhen(retryPolicy);
```

then both the customer read and `createFor` can re-run. If `createFor` is not idempotent, orders may be created multiple times. Keep retry scope as narrow as possible around the protected operation.

### `defer` to Construct a Fresh Attempt at the Right Time

`Mono.defer` invokes the supplier on every subscription. This is useful when each attempt needs to construct a new request or read fresh state:

```java
Mono<Response> callRemote(Command command) {
    return Mono.defer(() -> remoteClient.execute(command))
        .retryWhen(retryPolicy);
}
```

However, command-identifying data must remain stable across attempts. Generate the idempotency key before building the Publisher and keep it constant inside `Command`; `defer` should only recreate the request attempt, not create a new business intent.

## 10. Retries Can Repeat Side Effects That Preceded an Error

A Publisher can execute a side effect and fail afterward. For example, the server writes data successfully but the connection drops before the response returns. From the client's perspective, the call failed; from the server's perspective, the side effect completed.

```text
Client                    Server
  |                          |
  |------ POST command ----->|
  |                          | commit database
  |<----- response ----------X  connection lost
  |
  | timeout/error
  |
  |------ retry POST ------->|
  |                          | side effect may repeat
```

This is why you cannot infer "the server did nothing" simply because the client received a timeout. Retries must be guarded by an idempotency key, a unique command ID, or an inherently idempotent operation.

Do not use `doOnSuccess` to record a critical side effect and wrap it in a retry without deduplication. If the callback executes before a downstream error triggers subscription retry, the callback can run multiple times. Place side effects inside an idempotent operation or persist processing state atomically.

## 11. Coordinating Retries with Circuit Breakers, Bulkheads, and Rate Limits

Retry is one component of resilience, not the sole mechanism. Related patterns solve complementary problems:

| Pattern | Role | When Useful |
|---|---|---|
| Retry | Retries likely transient errors. | Brief glitches where the next attempt has a high chance of succeeding. |
| Circuit breaker | Pauses calls to a dependency when failure rate exceeds threshold. | Dependency is experiencing prolonged failures or overload. |
| Bulkhead | Caps resources/concurrency dedicated to a dependency. | Prevents one dependency from exhausting all workers or connections. |
| Rate limiter | Caps request rate. | Protects target service quotas or capacity. |
| Timeout/deadline | Caps waiting time. | Prevents holding requests and resources too long. |
| Fallback | Returns an alternative result when a dependency is unavailable. | Business allows stale data, caches, or degraded results. |

A circuit breaker prevents retries from continuously hammering a failing dependency. A bulkhead bounds concurrent calls. A rate limiter protects quotas. These patterns must work together so retries do not exceed deadlines or capacity.

When using a resilience library like Resilience4j with Reactor, define decorator ordering deliberately. Retries outside a circuit breaker can send multiple calls through the breaker; a circuit breaker outside retries treats the whole retry chain as one logical call. Pick the ordering matching your desired metrics and policy, and test behavior when the breaker opens.

## 12. Honoring `Retry-After` and Overload Signals

Some services return HTTP 429 or 503 along with a `Retry-After` header. The header may specify wait seconds or an HTTP-date timestamp. When a dependency provides an explicit wait interval, the client should honor it within its own deadline and retry policy limits.

Do not retry immediately upon receiving 429. Doing so causes the client to keep exceeding quotas. Instead:

- Read and parse `Retry-After` in the format sent by the server.
- Cap wait duration against the request deadline.
- Add jitter if multiple clients may receive the same retry timestamp.
- Reduce concurrency or sending rate if quotas continue to be exceeded.
- Record metrics for rate-limit hits and applied wait durations.

If the header requests waiting longer than the request deadline, it is usually better to return an error to the caller or switch to background processing rather than keeping the request open indefinitely.

## 13. Observing Retries Without Creating Extra Load

Retries must be measured. If only the final failure is logged, operations teams may miss that a dependency is failing repeatedly before requests succeed.

Useful metrics:

- Attempt counts and retry counts by dependency, operation, and error type.
- Rate of first-attempt success vs. success after retry.
- Retry exhaustion rate (all attempts consumed).
- Backoff wait durations and total latency including retries.
- Waiting request counts, concurrency, and queue sizes.
- HTTP 429/503 counts and `Retry-After` distribution.
- Duplicate rate detected by idempotency/inbox.
- Circuit breaker open counts and time spent in open/half-open states.

Example recording before each retry:

```java
Retry policy = Retry.backoff(3, Duration.ofMillis(100))
    .maxBackoff(Duration.ofSeconds(2))
    .jitter(0.5)
    .filter(this::isTransient)
    .doBeforeRetry(signal -> retryCounter.increment(
        Tags.of(
            "dependency", "inventory",
            "exception", signal.failure().getClass().getSimpleName()
        )
    ));
```

Metrics should use bounded-cardinality labels. Never use request IDs, user IDs, or idempotency keys as metric tags because distinct values can grow unboundedly. Detailed identifiers belong in controlled logs or traces.

Retry logs should include dependency, operation, retry attempt number, error type, and wait duration. Avoid logging sensitive payloads or tokens. Avoid logging full stack traces on every retry if that creates extra I/O pressure during an incident; log full details on the final failure and use metrics for earlier attempts.

## 14. Testing Retries and Backoff with Virtual Time

Do not use `Thread.sleep` to test backoff. Reactor Test provides `StepVerifier.withVirtualTime` to advance time without real waiting. Publishers must be created inside the `withVirtualTime` supplier so the virtual scheduler is installed before pipeline initialization.

Example testing two failures followed by success:

```java
AtomicInteger attempts = new AtomicInteger();

Mono<String> source = Mono.defer(() -> {
    int attempt = attempts.incrementAndGet();
    if (attempt < 3) {
        return Mono.error(new IOException("temporary"));
    }
    return Mono.just("ok");
});

StepVerifier.withVirtualTime(() ->
        source.retryWhen(Retry.backoff(
            2,
            Duration.ofSeconds(1)
        ).jitter(0))
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectNext("ok")
    .verifyComplete();

assertEquals(3, attempts.get());
```

With `jitter(0)`, wait intervals in tests can be controlled deterministically. In production, jitter should be enabled to spread retries. Virtual time does not control custom schedulers or real clients running outside replaced schedulers; inject schedulers or separate adapters for isolated testing.

### Testing Non-Retryable Errors

```java
AtomicInteger attempts = new AtomicInteger();

Mono<String> invalidRequest = Mono.defer(() -> {
    attempts.incrementAndGet();
    return Mono.error(new IllegalArgumentException("invalid input"));
}).retryWhen(Retry.backoff(3, Duration.ofMillis(100))
    .filter(this::isTransient));

StepVerifier.create(invalidRequest)
    .expectError(IllegalArgumentException.class)
    .verify();

assertEquals(1, attempts.get());
```

The test verifies that a non-transient error results in only a single attempt. In real tests, share the predicate with production code so you do not test a different policy than what is deployed.

### Testing Retry Exhaustion

Verify the final error after exhausting all retries, the exception type received by the caller, and updates to the retry exhaustion metric. Do not merely verify that the Publisher emits an error; verify that the attempt count matches the configured limit.

## 15. Real-World Scenario: Updating Inventory via Remote API

An order service needs to reserve inventory via an inventory API. The API can temporarily return 503 or time out. The reservation command has side effects, so each order requires a stable idempotency key.

```java
record ReserveInventoryCommand(
    String orderId,
    String sku,
    int quantity,
    String idempotencyKey
) {}

Mono<Reservation> reserve(ReserveInventoryCommand command) {
    Retry retryPolicy = Retry.backoff(
            3,
            Duration.ofMillis(150)
        )
        .maxBackoff(Duration.ofSeconds(2))
        .jitter(0.5)
        .filter(error -> error instanceof IOException
            || error instanceof TimeoutException
            || error instanceof InventoryUnavailableException);

    return Mono.defer(() -> inventoryClient.reserve(
            command.sku(),
            command.quantity(),
            command.idempotencyKey()
        ))
        .timeout(Duration.ofSeconds(1))
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(5));
}
```

Design characteristics:

1. The command carries a stable key created at the calling layer, rather than generating a new key per attempt.
2. `Mono.defer` constructs a fresh request on each retry subscription.
3. The inner timeout caps each individual attempt; the outer timeout caps total wait time.
4. Only selected connection, timeout, and service-unavailable errors are retried.
5. Exponential backoff and jitter spread retry timing.
6. The inventory API must persist the idempotency key and result so repeated requests do not reserve stock twice.

If the API returns an "insufficient stock" error, that is a business outcome and should not be retried. If the API returns 429, add `Retry-After` handling and quota limits. If a timeout occurs after inventory has reserved stock yet the response was lost, the next attempt with the same key must return the previously created reservation.

## 16. Safe Retry Design Checklist

- Identify exactly which Publisher may re-run; wrap retry around the smallest necessary scope.
- Classify transient and permanent errors with an explicit predicate.
- Bound retry counts and compute total attempts including the initial call.
- Use exponential backoff, max backoff, and jitter to prevent synchronized retries.
- Set per-attempt timeouts and an overall deadline for the entire chain.
- Honor `Retry-After` and rate-limit signals within deadline bounds.
- Cap concurrency, queues, and active in-flight requests.
- Avoid stacked retries across tiers without a shared retry budget.
- Ensure write operations are idempotent or carry a stable idempotency key.
- Persist idempotency keys and outcomes atomically; reject same key with mismatched payload.
- Use inbox/deduplication for at-least-once consumers and acknowledge after durable persistence.
- Never assume a timeout means the server did not execute side effects.
- Monitor attempts, retry exhaustion, latency, duplicates, and circuit breaker state.
- Test call counts, non-retryable errors, retry exhaustion, and backoff using virtual time.

Retries help systems weather transient failures when bounded and placed properly. Backoff with jitter lowers the risk of clients hammering dependencies simultaneously; deadlines, concurrency caps, and circuit breakers protect resources during prolonged incidents. Idempotency and idempotency keys resolve indeterminate prior-call outcomes, allowing requests or messages to be retried without duplicating business side effects.
