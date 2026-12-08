# Safe Retries and Controlling Side Effects

In real-world systems, a request can fail because a network connection drops, a server is overloaded, or a database connection times out. Retries often help a system recover from transient failures, yet retrying itself can cause severe bugs: double-charging money, reserving inventory twice, sending duplicate confirmation emails, or creating two orders from a single user intent.

In the **Reliability** chapter of **CODE_QUALITY_FUNDAMENTALS**, safe retries and side-effect control answer the question: **When the same request executes multiple times, does the system still preserve the right business outcome and a consistent state?** This is one aspect of the module's goal: understanding the properties that make source code reliable, understandable, and easy to change.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **retry**, **idempotency**, and **side effects**.
2. Explain why a timeout does not tell you for sure whether the prior request executed.
3. Identify operations safe to repeat, operations needing idempotency keys, and errors that should never be automatically retried.
4. Design side-effect control points using transactions, unique constraints, *transactional outbox*, and duplicate-event handling.
5. Write a bounded retry strategy with *backoff*, *jitter*, and tests focused on business outcomes.

## 1. The Core Problem: One Intent, Multiple Executions

Suppose a user clicks **Place Order** once. The client sends the request to the service, the service commits the order successfully, and the response is lost on the network:

```text
Client                     Order Service                 Database
  | POST place order            |                             |
  |---------------------------->|                             |
  |                             | INSERT order                |
  |                             |---------------------------->|
  |                             |<----------------------------|
  |                             | COMMIT succeeded            |
  |        X response lost      |                             |
  |                             |                             |
  | POST place order again      |                             |
  |---------------------------->|    Create another order?    |
```

To the client, a timeout only says that **no answer arrived within the allowed time**. It **does not prove** the server-side operation failed. If the client generates a fresh request for each retry, one intent can create multiple orders.

Three outcomes could have occurred before the client timed out:

| Actual situation | What the client sees | Risk on retry |
| --- | --- | --- |
| Request never reached the server. | Timeout. | Needs resend to complete. |
| Server received request, but transaction did not commit or rolled back. | Timeout. | Resending is usually needed; state is unclear from client side. |
| Server committed, yet response was lost. | Timeout. | Unsafe resend can create extra side effects. |

A reliable strategy must handle all three cases **under the same contract**.

## 2. Distinguishing Idempotency and Side Effects

### 2.1. What is a side effect?

A function has a **side effect** when its execution modifies observable state outside its return value, for example:

- Writing to a database, changing a balance or stock count.
- Sending an email, notification, message, or request to an external service.
- Writing files, publishing events, submitting payment commands.
- Mutating shared memory state or a counter.

A *pure function* only computes a value from its inputs, producing no observable side effects:

```java
static long remainingStock(long available, long quantity) {
    if (available < 0 || quantity <= 0 || quantity > available) {
        throw new IllegalArgumentException("Invalid stock reservation");
    }
    return available - quantity;
}
```

Calling `remainingStock(10, 2)` repeatedly always returns `8`, because the function does not mutate inventory itself. Conversely, if each call to `reserveStock("SKU-42", 2)` persists a deduction of 2 units, calling it twice deducts 4 units total.

Note: **a pure function is not automatically idempotent in the mathematical sense**. For example, `f(x) = x - 2` is pure, yet `f(f(10)) = 6` differs from `f(10) = 8`. The two concepts answer different questions: *does the function have side effects?* versus *does applying the operation repeatedly preserve the same contract outcome/state?*

### 2.2. What is idempotency?

An operation is **idempotent** when repeating it with the same request semantics causes no additional change to **the business outcome/state covered by the contract**, compared to executing it once.

From a mathematical view of state transformation `f`, the condition is:

```text
f(f(state)) = f(state)
```

Examples:

| Operation | Idempotent under stated semantics? | Reason |
| --- | --- | --- |
| Set order status to `CANCELLED`. | Potentially yes. | Setting the same target state again causes no further state change if companion side effects are controlled. |
| Set stock to an explicit value `setStock(8)`. | Potentially yes. | Repeatedly setting the same value makes no further stock change, assuming no interleaved updates and overwrites are permitted. |
| Decrement stock via `decreaseStock(2)`. | No. | Each execution subtracts another 2. |
| Send confirmation email. | Not by default. | Retrying can send a second email. |
| Create a new order. | Not by default. | Each call can create another order. |
| Create order with an **idempotency key** and deduplication. | Can achieve safe repeatability. | Requests sharing key and payload resolve to a single business result. |

**Idempotency does not mean every detail is identical across calls.** HTTP codes, response times, or technical logs may differ. What must be guaranteed is that **the business side effects specified in the contract** occur only according to the defined semantics. If the contract requires returning the exact original response, the server must store or reconstruct it consistently.

### 2.3. HTTP methods do not replace business design

By HTTP semantics, methods like `GET`, `PUT`, and `DELETE` are defined as idempotent with respect to their **intended effect on the resource**; `POST` carries no such guarantee. However:

- `GET` should be safe for business state; using `GET` to debit money violates semantics.
- `PUT /profiles/123` sets a resource to a desired representation and can be safely repeated, yet concurrent requests may still need `ETag` and `If-Match` to avoid overwriting newer updates.
- Repeated `DELETE` calls can return different status codes (e.g., first succeeds, second returns not found); that does not negate the idempotency of its intended effect.
- `POST /orders` can **be designed for safe replay** using an idempotency key, even though `POST` itself does not imply idempotency.

Method names, HTTP library retries, or disabled UI buttons **do not replace** server-side safeguards for side effects.

## 3. Idempotency Keys: Identifying One Business Intent

An **idempotency key** is a stable identifier sent by the client for a single **business intent** across all retry attempts. Example:

```http
POST /stock-reservations HTTP/1.1
Content-Type: application/json
Idempotency-Key: 5d6a6308-0f3a-45cf-a605-c87093065234

{"sku":"SKU-42","quantity":2}
```

If no response arrives, the client resends **the exact same key** with **the same payload**. When the user intentionally starts a new reservation request, the client must generate a new key.

The server contract can specify:

1. **Key does not exist:** validate input, execute the request, and store the outcome bound to the key.
2. **Key exists, payload matches, completed:** return the recorded business outcome without repeating side effects.
3. **Key exists, payload differs:** reject, e.g., `409 Conflict`, to prevent reusing one identifier for two different intents.
4. **Key is currently in progress:** wait within a reasonable bound or report in-progress (e.g., `202 Accepted` with a status endpoint), per the API contract.
5. **Prior request rolled back completely:** allow a retry attempt according to the error and key-state contract.

States, HTTP codes, and key retention lifetimes are **API design decisions**; no single default fits every business flow.

### Key scope and lifecycle

Keys must be evaluated within the proper **ownership scope**, such as `(tenantId, idempotencyKey)`, so two independent customers can use the same key string without colliding. Normalize or compute a *fingerprint* over fields that define operation semantics, e.g., `sku` and `quantity`. Hashing raw JSON with differing key orders can cause false mismatches; define canonical representation before hashing.

A key is not authentication proof and does not replace authorization. Key retention duration must also **exceed the possible retry window**, including delayed retries from queues or offline clients. Expiring keys too soon lets late arrivals be treated as brand-new requests, causing duplicate side effects.

## 4. Controlling Side Effects at the Database Boundary

Consider a request to **reserve 2 units of SKU-42**. Illustrative contract:

- `quantity > 0`; product must exist with sufficient stock.
- One reservation intent, identified by `tenantId + idempotencyKey`, creates **at most one reservation**.
- Stock remains non-negative after every committed transaction.
- Same key with a different SKU or quantity must be rejected.
- Upon successful reservation, the system records **one identified business event** for downstream processing; event transport may redeliver.

### 4.1. Atomic transactions and unique constraints

A relational design might use:

```sql
-- Syntax shown is illustrative for PostgreSQL.
CREATE TABLE reservation_requests (
    tenant_id BIGINT NOT NULL,
    idempotency_key VARCHAR(120) NOT NULL,
    payload_hash CHAR(64) NOT NULL,
    response_body JSONB,
    PRIMARY KEY (tenant_id, idempotency_key)
);

CREATE TABLE inventory (
    sku VARCHAR(100) PRIMARY KEY,
    available BIGINT NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(100) NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0)
);

CREATE TABLE outbox (
    event_id UUID PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    published_at TIMESTAMPTZ
);
```

Within **a single transaction**, the service executes:

1. Attempt to insert `(tenant_id, idempotency_key, payload_hash)`. The `PRIMARY KEY` constraint arbitrates who claims the key; on conflict, read the existing row, verify `payload_hash`, and handle as a duplicate request.
2. If the new key is claimed, execute a **conditional stock update** and check affected row count:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
```

3. If exactly one row updated, insert into `reservations`, insert the `StockReserved` event into `outbox`, and save `response_body` containing the reservation ID.
4. `COMMIT` all changes. If an error occurs before commit, roll back the key row, inventory deduction, reservation, and outbox row together.

In PostgreSQL, a common way to claim the key is:

```sql
INSERT INTO reservation_requests
    (tenant_id, idempotency_key, payload_hash)
VALUES (:tenant_id, :key, :hash)
ON CONFLICT (tenant_id, idempotency_key) DO NOTHING;
```

The application must check **the inserted row count**. When zero rows are inserted, do not reserve stock again; instead query the existing row and compare payloads. Under concurrent requests with the same key, the database unique constraint arbitrates—not an application-side `SELECT` check beforehand. Choose appropriate isolation levels, lock error handling, and transaction retries for your DBMS.

If stock is insufficient or the SKU is missing, clearly decide **whether to persist the rejection result**. Storing a business failure lets repeated calls with the same key consistently receive the same error. Conversely, rolling back allows retrying after restocking, forming a different contract. Either can be valid, as long as it matches requirements and is tested.

### 4.2. Why not call external services freely inside a transaction?

Suppose a service calls an email API **before commit**. The email succeeds, yet the final database write fails and rolls back. When the request retries, the email may be sent again even though the prior record never existed.

The reverse is also risky: the database commits, then the process crashes **before** publishing the event. Business state changed, yet downstream systems never learn about it.

An ordinary SQL transaction **cannot automatically roll back sent emails, HTTP requests, or emitted events**. These external effects require dedicated mechanisms to reconcile success, failure, and retries.

## 5. Transactional Outbox and Event Consumers

A **transactional outbox** stores pending events in the same database and the same transaction as the business update. A separate process reads outbox rows and publishes messages to the broker.

```mermaid
flowchart LR
    A[API receives request] --> B[DB transaction]
    B --> C[Update inventory]
    B --> D[Record idempotency request]
    B --> E[Write outbox]
    E --> F[Outbox publisher]
    F --> G[Message broker]
    G --> H[Consumer]
    H --> I[Deduplicate and update]
```

If the transaction rolls back, the outbox row does not exist either. Once committed, the publisher can read and send the event later, even if the API process crashed right after commit.

**Outbox alone does not guarantee exactly-once delivery.** The publisher can publish an event and crash before updating `published_at`. On restart, it sends the same event again. Therefore:

- Every event needs a stable `event_id`.
- Consumers must deduplicate using `event_id` or an appropriate business key.
- Consumer internal side effects and marking `event_id` processed should commit **in the same transaction** when sharing one database.
- If a consumer calls external services, use idempotency or coordination/reconciliation with that service; recording `event_id` in a local DB cannot make an external call atomic.

### Inbox deduplication example

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

Upon receiving `StockReserved`, the consumer executes within a transaction:

1. Attempt to insert `(consumer_name, event_id)` into `processed_events`.
2. If the row already exists, skip the duplicate event's **business effect** and acknowledge the message per broker protocol.
3. If the insert succeeds, apply business updates and commit **together with the event-tracking row**.
4. Acknowledge the message only after the transaction completes, per broker/consumer policy.

If the transaction rolls back, the processed marker rolls back too, so redelivery can reprocess it. If commit succeeds yet acknowledgement is lost, the broker may redeliver, and the consumer recognizes the old `event_id`.

This approach aims for **effectively-once business effects**, while message transport remains *at-least-once*. Avoid claiming "end-to-end exactly once" without concrete guarantees across every boundary, especially when external systems are involved.

## 6. Retry Policy: When, How Many Times, and With What Delay?

Retries must start with error classification. Not every error is transient:

| Scenario | Typical handling | Reason |
| --- | --- | --- |
| Connection drop, timeout, transient network error. | Can retry **if the operation is safe to repeat**. | Previous processing outcome may be unknown. |
| HTTP `429` or `503`. | Consider bounded retries and honor `Retry-After` when present. | System is rate-limiting or temporarily lacking capacity. |
| HTTP `400` due to invalid data. | Do not retry the same payload. | Resending still violates requirements. |
| HTTP `401` / `403`. | Fix credentials or permissions first. | Retrying does not resolve the cause. |
| HTTP `409` due to same key, different payload. | Fix key usage; do not automatically retry conflicting payload. | This is an intent conflict, not a network error. |
| Deadlock / transaction aborted due to contention. | Can retry the **entire transaction** within limits. | Result is uncommitted, though semantics and safety still apply. |
| Operation committed, response lost. | Resend with same idempotency key or query status. | Goal is retrieving the outcome, not creating a new effect. |

HTTP codes are general guidelines; exact rules depend on the **called API's contract**. In particular, do not treat every `5xx` error as proof that "nothing happened."

### Backoff, jitter, attempt limits, and deadlines

If thousands of clients retry immediately, they can worsen load on an already strained service. A common policy uses **exponential backoff** and **jitter**:

```text
attempt 1: send request
attempt 2: wait a random duration in [0, 200 ms]
attempt 3: wait a random duration in [0, 400 ms]
attempt 4: wait a random duration in [0, 800 ms]
...
```

These numbers are illustrative; real values should match network latency, system load, `Retry-After` guidance, latency budgets, and total attempt caps. Distinguish **per-attempt timeout** from **overall deadline**; long per-attempt timeouts combined with many retries allow an expired request to keep generating load.

### Java example: bounded retries

This simple utility illustrates a *retry policy*; it does not itself make the called operation idempotent:

```java
import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.Callable;
import java.util.concurrent.ThreadLocalRandom;
import java.util.function.Predicate;

public final class RetryPolicy {
    private RetryPolicy() {}

    public static <T> T execute(
            Callable<T> operation,
            Predicate<Exception> retryable,
            int maxAttempts,
            Duration initialBackoff) throws Exception {

        if (operation == null || retryable == null || initialBackoff == null) {
            throw new IllegalArgumentException("Arguments must not be null");
        }
        long baseMillis = initialBackoff.toMillis();
        if (maxAttempts < 1 || baseMillis < 1 || baseMillis > 2_000) {
            throw new IllegalArgumentException("Invalid retry settings");
        }

        for (int attempt = 1; ; attempt++) {
            try {
                return operation.call();
            } catch (Exception error) {
                if (attempt >= maxAttempts || !retryable.test(error)) {
                    throw error;
                }
                long boundMillis = Math.min(
                        2_000L,
                        baseMillis * (1L << Math.min(attempt - 1, 10)));
                long delayMillis = ThreadLocalRandom.current()
                        .nextLong(boundMillis + 1);
                Thread.sleep(delayMillis);
            }
        }
    }
}
```

This utility tries up to `maxAttempts`, retries only when the error predicate permits, and caps each backoff delay. It **lacks an overall deadline** and does not configure timeouts for `operation`; production applications must enforce those in the calling service layer. If the thread is interrupted during `Thread.sleep`, the exception propagates to the caller instead of continuing retries.

In the call snippet below, `stockApi` represents a client with a `reserve(request)` method, and the server must enforce the idempotency contract described earlier:

```java
// Generate the key once for a single reservation intent.
String key = java.util.UUID.randomUUID().toString();
ReserveRequest request = new ReserveRequest(key, "SKU-42", 2);

// Every attempt uses the same request and same key.
ReserveResult result = RetryPolicy.execute(
        () -> stockApi.reserve(request),
        error -> error instanceof IOException,
        4,
        Duration.ofMillis(200));
```

`ReserveRequest`, `ReserveResult`, and `stockApi` are illustrative API types; the snippet shows how to apply the policy, not a complete program. When HTTP errors map to custom exceptions, classify status codes and API rules accurately; retrying only `IOException` is a simplified learning choice.

The crucial point is that **the key and payload are created before the retry loop**. Calling `UUID.randomUUID()` on every attempt makes the server see distinct intents.

## 7. Clearly Separating Computation from Side Effects

One way to keep code understandable and testable is separating:

1. **Validation and calculation:** which inputs are valid, quantity to reserve, desired state transition.
2. **Business decision:** whether the operation is permitted under current state.
3. **Atomic state write:** applying changes via transactions or appropriate synchronization.
4. **Recording intended side effects:** outbox, job, or identified command records.
5. **Executing external side effects:** handling retries, deduplication, and reconciliation separately.

For example, a quantity-check helper:

```java
static long stockAfterReservation(long available, long requested) {
    if (available < 0 || requested <= 0 || requested > available) {
        throw new IllegalArgumentException("Invalid stock");
    }
    return available - requested;
}
```

This function makes domain rules easy to unit test, yet **is not enough** to keep stock non-negative when two requests run concurrently. Two threads can both read `available = 3`, both compute `3 - 2 = 1`, and both approve. The `UPDATE ... WHERE available >= :quantity` condition inside a transaction protects the invariant where true state changes occur.

Operation naming also helps surface side effects: `calculateTotal()` should focus on computation; `chargePayment()`, `publishEvent()`, or `reserveStock()` signals state mutation. If a seemingly read-only function silently sends emails or deducts points, callers can easily retry it unsafely.

## 8. Testing: Proving One Intent Is Never Applied Twice

Do not test only return values: verify **the actual count of recorded business side effects**. For stock reservation, key cases include:

| Scenario | Expectation |
| --- | --- |
| New key, sufficient stock. | Record one reservation, deduct stock once, record one outbox event. |
| Resend same key and payload after commit. | Return previous result; no further stock deduction, no new reservation/event. |
| Resend same key with different quantity. | Return conflict error; record no new side effects. |
| Two concurrent requests with the same key. | Unique constraint arbitrates; business outcome applied once. |
| Failure right before commit. | Transaction rolls back fully; retry can re-execute per contract. |
| Response lost right after commit. | Retry retrieves committed result; no second record created. |
| Publisher sends event then crashes before marking sent. | Event may redeliver; consumer does not reapply business updates. |
| Two different keys competing for last units of stock. | Never oversells stock thanks to conditional updates and transactions. |
| Late message arrives after key retention expires. | Key retention/reconciliation policy covers the committed retry window. |

### Unit testing the retry policy

JUnit 5 can verify attempt counts and error classification without real network calls:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class RetryPolicyTest {

    @Test
    void retriesTransientFailureWithinLimit() throws Exception {
        AtomicInteger attempts = new AtomicInteger();

        String result = RetryPolicy.execute(
                () -> {
                    if (attempts.incrementAndGet() < 3) {
                        throw new IOException("Temporary connection failure");
                    }
                    return "OK";
                },
                e -> e instanceof IOException,
                3,
                Duration.ofMillis(1));

        assertEquals("OK", result);
        assertEquals(3, attempts.get());
    }

    @Test
    void doesNotRetryPermanentFailure() {
        AtomicInteger attempts = new AtomicInteger();

        assertThrows(IllegalArgumentException.class,
                () -> RetryPolicy.execute(
                        () -> {
                            attempts.incrementAndGet();
                            throw new IllegalArgumentException("Bad input");
                        },
                        e -> e instanceof IOException,
                        4,
                        Duration.ofMillis(1)));

        assertEquals(1, attempts.get());
    }
}
```

These two tests only prove the **retry utility** honors attempt limits and the error predicate; they **do not prove** the reservation service is idempotent. To verify side-effect idempotency, run integration tests against a real database or realistic environment, including **failures between commit and response**, **concurrent access**, and **duplicate event delivery**.

### Operational observability

Useful signals include retry rate by error type, duplicate-key request count, payload conflict count, processing latency, outbox backlog, event redelivery count, and discrepancies found during business state reconciliation.

Never use log counts or HTTP attempt counts as a proxy for "how many operations happened": retries intentionally generate multiple attempts. Primary counts must track **business identifiers** and committed state. Logs should include `requestId`, `idempotencyKey`, or `eventId` at appropriate levels while avoiding sensitive data.

## 9. Common Mistakes

**"Timeout means the server didn't process it."** Timeout only means the client did not receive a result on time; the server may have committed. Query status or retry with the same identifier and deduplication.

**"Retrying three times improves success rate without risk."** For incrementing counters, payments, or sending messages, retrying without idempotency can triple side effects.

**"Just check key existence with SELECT before INSERT."** Two parallel requests can both observe no key and both proceed. Unique constraints and atomic operations are required.

**"Writing to the outbox means the broker delivers exactly once."** Publishers can resend after losing acknowledgements; consumers must handle duplicates and downstream side effects.

**"Saving eventId alone stops duplicates."** If `processed_events` commits separately, a crash in between can leave the marker saved without the business effect, or vice versa. Changes in the same database must commit in one transaction.

**"Every 5xx should be retried immediately."** Some errors persist, and others completed the business work yet failed on response. Classify errors, bound retries, use backoff, and ensure safe replay.

**"Reusing the same key with a new payload is fine."** One key represents one intent; changing quantity or recipient under the same key must be caught to avoid returning mismatched results.

**"Keeping keys forever or deleting immediately are both fine."** Retaining keys has storage and privacy costs; deleting too soon risks re-executing side effects. Pick retention based on business contracts, retry windows, and storage policies.

## 10. Design Process for a Retryable Operation

1. **Identify the business intent.** What identifies one button click, one order placement, or one event processing step?
2. **List all side effects.** What changes in the database, external systems, email, broker, and files? What could happen multiple times?
3. **Clarify the repeat contract.** What should resending the same intent return? How long do keys live? How are mismatched payloads with the same key handled?
4. **Place safeguards at the state write boundary.** Use unique constraints, transactions, conditional updates, versioning, or proper locks; never rely solely on frontend checks.
5. **Decouple external side effects from local transactions.** Consider outbox/inbox, provider idempotency, or reconciliation when a single transaction cannot cover everything.
6. **Define a bounded retry policy.** Retry only eligible errors; apply backoff, jitter, attempt limits, per-call timeouts, and overall deadlines.
7. **Test exact failure points.** Before commit, after commit with lost response, concurrent requests, duplicate events, and late retries.
8. **Monitor and reconcile in operations.** Track retries, duplicates, dead letters, stuck transactions, and business effects; resolve uncertain states.

## 11. Self-Check Questions

**Question 1.** An API deducts 100,000 VND from a balance, commits, and the response times out. The client resends the raw POST without an idempotency key. What bug can occur?

*Hint:* It can deduct money a second time. Timeout does not show whether the first attempt committed. You need an identifier for the transfer intent, server-side idempotency, and status lookup/reconciliation.

**Question 2.** Why can a function `return amount * 2` be pure yet not mathematically idempotent?

*Hint:* The function has no side effects, yet `f(f(3)) = 12` differs from `f(3) = 6`. Purity and idempotency are distinct properties.

**Question 3.** Two requests with the same idempotency key run concurrently. Why is a `SELECT` check before writing insufficient?

*Hint:* Both may read that no key exists yet. Unique constraints and transactions arbitrate single-execution ownership on shared state.

**Question 4.** The publisher sent a message to the broker, then crashed before marking the outbox row sent. On restart, how should the system handle this?

*Hint:* Accept potential duplicate delivery with the same `eventId`; consumers must deduplicate effects using stable identifiers and appropriate transactions.

**Question 5.** A price-lookup operation silently sends a marketing email during execution. Should it be retried like a harmless read?

*Hint:* Not by default. Even though the return value is a price, sending email is a side effect; isolate or control that behavior before designing retries.

## Key Takeaways

- **Retry** is the act of calling again; **idempotency** guarantees equivalent repeated calls produce no extra business effects beyond the contract; **side effects** are observable changes outside the return value.
- After a timeout, server state may be **unexecuted, rolled back, or committed**. A retried request must carry a stable identifier and be handled safely across all three cases.
- Protect database side effects with **unique constraints, transactions, and atomic updates**; protect event emission with **outbox**, and protect consumers with **deduplication**.
- Retries need **error classification, backoff, jitter, attempt caps, and deadlines**. No generic retry helper automatically makes a non-idempotent business operation safe.
- Testing and monitoring must prove **one business intent yields only the valid number of side effects**, even under network drops, response delays, concurrency, or duplicate message delivery.

**Question to ask before adding a retry:** "If the previous call already succeeded yet I never received the response, what will the next call do?" That answer determines whether the system is truly reliable when failures happen.
