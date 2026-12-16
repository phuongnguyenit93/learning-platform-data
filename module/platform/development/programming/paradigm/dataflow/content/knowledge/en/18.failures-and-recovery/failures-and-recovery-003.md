# Retries and Conditions for Safe Idempotent Execution

## 1. Why can retries corrupt data?

In **DATAFLOW_PROGRAMMING**, a task may call a database, process payments, send notifications, or write results to an external system. When a task encounters a timeout or connection drop, it often cannot tell whether the previous request succeeded. Resending the request can cause the target system to apply the same effect a second time.

For example, a service receives a payment request for 500,000 VND. It calls the payment gateway, which deducts the funds successfully, but the response is lost on the network. The client hits a timeout and retries. If the second call creates a brand-new transaction, the customer is charged twice even though the client believed it was merely retrying an unconfirmed request.

This is the **ambiguous outcome** problem: a timeout only proves the caller did not receive a timely response; it does not prove the server-side operation failed.

To retry safely, distinguish:

- **Retry:** resending an operation after an error or missing response.
- **Idempotent operation:** executing once or multiple times with the same identity and input yields the same effective state as executing once.
- **Deduplication:** detecting and skipping a request or event that has already been processed.
- **Idempotency key:** a stable key allowing the system to recognize retries belonging to the same logical operation.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: Create payment, key K
    A->>D: Record payment + result
    D-->>A: Commit success
    Note over A,C: Response lost on the network
    C->>A: Retry with same key K
    A->>D: Lookup key K
    D-->>A: Return stored result
    A-->>C: Same payment result
```

This lesson belongs to the **Failures and Recovery** chapter of the **DATAFLOW_PROGRAMMING** module. The module covers modeling dependencies as graphs, orchestrating pipelines, and handling asynchronous/distributed execution. This lesson focuses on the conditions under which a task, message consumer, or sink can be re-executed without duplicating business side effects.

After this lesson, you will be able to:

- Explain why timeouts and retries can create duplicate side effects.
- Distinguish idempotency, deduplication, and exactly-once.
- Design idempotency keys, request fingerprints, and result storage.
- Classify retryable vs. non-retryable failures.
- Apply exponential backoff, jitter, deadlines, and retry budgets.
- Combine idempotency with transactions, outbox/inbox, and optimistic concurrency.
- Handle replays from checkpoints and message brokers safely.
- Implement a simple idempotent API in Java 17.

## 2. A retry does not mean the operation failed

A request crosses multiple steps: client sends, network transmits, server receives, server executes side effects, server persists results, and response returns. Failure can strike at any step.

| Failure timing | Possible server state | How the caller should interpret it |
|---|---|---|
| Before request reaches server | Not executed | Safe to resend if request is valid |
| Server received, not yet processed | No side effect yet | Safe to resend per protocol |
| Mid-processing | Possibly partially executed | Outcome unknown; query status or retry with idempotency |
| After commit, before response | Side effect completed | Retrying can duplicate effect unless deduplicated |
| After response reached caller | Caller already has outcome | Normally no retry needed |

A client-side timeout cannot reliably distinguish between two cases: the server never received the request vs. the server committed and lost the response. Therefore, retrying a side-effecting operation must carry the same identity so the server can return the original result.

### 2.1. At-most-once, at-least-once, and effectively-once

- **At-most-once delivery:** a message is delivered no more than once, but may be lost if failures occur.
- **At-least-once delivery:** a message is redelivered until acknowledged; consumers may receive duplicates.
- **Effectively-once effect:** a message may be delivered multiple times, yet the business side effect is applied only once thanks to idempotency/deduplication and proper storage boundaries.

At-least-once is commonly chosen to avoid losing messages. In return, consumers must tolerate duplicates. Never claim exactly-once merely because a broker has transactions or a producer enables a flag; the guarantee must cover source, state, and sink together.

## 3. What is idempotency?

An operation `f` is idempotent if applying the same request repeatedly leaves the effective state unchanged after the first execution:

\[
f(f(S,r),r)=f(S,r)
\]

Where `S` is the initial state and `r` is the same logical request.

Examples:

- Setting an order's status to `SHIPPED` against a specific version can be idempotent.
- Deleting a resource by ID can be idempotent if deleting an already-absent resource returns an appropriate outcome.
- Creating a new payment is usually not idempotent if every call generates a distinct payment ID.
- Adding 100 to a balance is not idempotent; sending the command twice increases the balance by 200.

Idempotency refers to **final effective state**, not necessarily byte-for-byte identical responses. APIs should specify that retrying with the same key returns the original business outcome, even if the underlying resource state has evolved further afterward.

### 3.1. State idempotency vs. request idempotency

`PUT /users/42` setting a user's name to `An` may be state-idempotent: calling it repeatedly leaves the name `An`. However, if each `PUT` also sends a notification email or appends a new audit event, the overall request impact is not idempotent.

Inspect every side effect in a handler: database writes, message publishes, emails, payments, webhooks, and business metrics. An idempotent database assignment does not automatically make external side effects idempotent.

## 4. Idempotency key

An **idempotency key** is an identifier generated by the caller or created once by the system for a single logical operation. Every retry of that operation must reuse the same key.

Example:

```http
POST /payments
Idempotency-Key: pay-checkout-8f31...

{
  "orderId": "O-1042",
  "amount": 500000,
  "currency": "VND"
}
```

If the client times out, it resends the identical request with the same `Idempotency-Key`. The server looks up the stored key:

- If the key does not exist yet, execute the operation and persist the result.
- If the key is completed with the same request content, return the stored result.
- If the key was used with different content, reject because the caller is misusing the key.
- If the operation is still in progress, wait, return an in-progress status, or ask the caller to retry later per contract.

### 4.1. Key scope

Keys require a clear scope, typically combining tenant/account, operation type, and client-supplied key. Using a short global key risks accidental collisions across customers. A logical identity pattern:

```text
tenantId + operationType + idempotencyKey
```

Never reuse one key across different user operations. Never generate a fresh UUID on each retry, as that prevents the server from recognizing retries of the same operation.

### 4.2. Request fingerprint

Servers should store a fingerprint of the payload or significant business fields. When the same key arrives again:

- Matching fingerprint: valid retry candidate;
- Different fingerprint: reject because one key is representing two distinct requests.

Compute the fingerprint from a canonicalized representation. Avoid hashing raw JSON bytes arbitrarily if field order, numeric/string formatting, or default values can vary across equivalent business requests. Canonicalize the payload or store normalized fields directly.

### 4.3. Key retention duration

Deleting an idempotency record too early allows late retries or message replays to trigger a new side effect. Retention must exceed maximum retry duration, broker replay windows, checkpoint recovery horizons, and contractual client retry periods.

For financial or long-lived operations, retain identities longer or enforce unique business keys in domain tables. Never pick a TTL solely to shrink table size while ignoring the replay horizon.

## 5. Deduplication must be atomic with side effects

A common design bug:

1. Check that the key does not exist.
2. Execute the side effect.
3. Record the key as processed.

Two concurrent requests can both pass step 1 before either writes step 3, causing both to execute the side effect. That is a race condition.

Another bug is executing the side effect first and writing the dedup record second. If the server crashes between the two steps, retries miss the record and repeat the side effect.

When both the side effect and idempotency record live in the same database, update them inside the **same transaction**. A transaction can:

1. Insert the idempotency key under a unique constraint.
2. If the key already exists, read the stored fingerprint and result.
3. If it is a new request, apply the business change.
4. Store the response/result and mark completed.
5. Commit both the business change and the idempotency record together.

### 5.1. Schema and transaction example

An idempotency result table might look like:

| Column | Purpose |
|---|---|
| `scope` | Tenant and operation type |
| `idempotency_key` | Caller-supplied key |
| `request_hash` | Canonicalized payload fingerprint |
| `status` | `IN_PROGRESS` or `COMPLETED` |
| `response_code` | Stored response status code |
| `response_body` | Stored business outcome |
| `created_at, expires_at` | Retention management |

Place a unique constraint on `(scope, idempotency_key)`. Conceptual transaction flow:

```sql
BEGIN;

INSERT INTO idempotency_record
    (scope, idempotency_key, request_hash, status)
VALUES
    (:scope, :key, :request_hash, 'IN_PROGRESS')
ON CONFLICT (scope, idempotency_key) DO NOTHING;

SELECT request_hash, status, response_code, response_body
FROM idempotency_record
WHERE scope = :scope AND idempotency_key = :key
FOR UPDATE;

-- If hash differs: return conflict.
-- If COMPLETED: return stored response.
-- If new request: update business row, store response and mark COMPLETED.

COMMIT;
```

This is a conceptual sketch; exact syntax and locking behavior depend on the database. Keeping a transaction open across the full operation can force concurrent same-key requests to wait on unique conflicts or row locks. Set lock timeouts and define responses when the first request is still running.

Avoid committing a standalone `IN_PROGRESS` row and executing the side effect in a separate transaction without a lease/recovery protocol. If the process dies, the row can stay stuck forever. Durable processing states require owner IDs, lease expiry, fencing tokens, and recovery handling.

### 5.2. What if the side effect is outside the database?

A SQL transaction cannot automatically make a database write and an external payment/email/broker call atomic. If the database commits while the external call fails—or the external call succeeds while the database rolls back—the two systems diverge.

Options:

- Use an idempotency key supported by the external provider;
- Use a transactional outbox to emit commands after the business transaction commits;
- Use an inbox/dedup table on the consumer to apply messages once by event ID;
- Use a saga/compensation flow when multi-service workflows cannot share one transaction;
- Reconcile state with the provider when request outcomes are unknown.

## 6. Transactional outbox and inbox

**Transactional outbox** bridges the gap between database updates and event publishing. Within one transaction, the application updates business data and inserts an outbox row. A dispatcher reads the outbox and publishes the message. If publishing retries, the message may be sent multiple times; consumers must be idempotent.

**Inbox** stores message IDs already processed by a consumer. The consumer commits the dedup record and business change inside one transaction, ensuring redelivered messages do not reapply side effects.

```mermaid
flowchart LR
    A["API command"] --> T["Database transaction"]
    T --> B["Business state"]
    T --> O["Outbox row"]
    O --> P["Publisher / dispatcher"]
    P --> Q["Message broker"]
    Q --> C["Consumer"]
    C --> I["Inbox dedup + business update"]
    I --> R["Consumer state"]
```

### 6.1. Outbox does not guarantee single broker delivery

A dispatcher may publish successfully and crash before marking the outbox row sent. On restart, it republishes. That is intentional at-least-once behavior. Consumers must deduplicate using a stable `eventId`.

### 6.2. Inbox must commit with the business update

If a consumer writes the inbox row first and crashes before updating business state, redeliveries get skipped and the side effect is lost. If it updates business state first and crashes before writing the inbox row, redeliveries apply duplicates. Both operations must share one transaction when in the same database.

If the final side effect is an external API call, an inbox alone cannot enforce atomicity; the consumer must pass an idempotency key to that API or enqueue a command into a downstream outbox.

## 7. Classify failures before retrying

Not every failure is transient. Retrying a permanent error only wastes load and delays responses.

| Error category | Examples | Typical policy |
|---|---|---|
| Network transient | Connection reset, temporary DNS error | Bounded retry if operation is safe |
| Timeout | Response not received in time | Outcome may be unknown; retry with same key or query status |
| Rate limit | HTTP 429 | Honor `Retry-After`, throttle rate |
| Service unavailable | HTTP 503 or brief dependency error | Retry with backoff if contract allows |
| Validation | Malformed payload, missing required field | Do not retry unchanged request |
| Authentication/authorization | Expired token, missing permission | Refresh credentials or fix permissions; do not loop forever |
| Business rejection | Insufficient balance, cancelled order | Do not auto-retry unless business conditions change |
| Version conflict | Optimistic lock conflict | Re-read state, recompute command, then retry safely |
| Programming error | Null bug, invariant violation | Do not retry like network error; alert and fix code |

HTTP status codes are only signals. For example, HTTP 409 can be a version conflict solvable by read-modify-retry, or a 409 from reusing an idempotency key with a different payload that must fail back to the caller. Decide using specific error codes and API semantics.

### 7.1. Conditional retry

Before retrying, verify:

1. Is the error likely to self-heal?
2. Could the operation already have produced a side effect?
3. Is the request idempotent or backed by an idempotency key?
4. Does enough deadline remain for another attempt?
5. Did the target return `Retry-After` or throttling guidance?
6. Has another layer already retried this failure?

If side effects cannot be verified and repeating is unsafe, query by business key/request ID or hand off to reconciliation instead of resending blindly.

## 8. Exponential backoff and jitter

Retrying immediately after an error can overload an already struggling service. **Exponential backoff** increases the wait interval after each failure:

\[
d_n=min(d_{max},d_0\times2^n)
\]

Where `d0` is initial delay, `dmax` is the ceiling, and `n` is the number of retries already attempted.

If thousands of clients fail together, pure backoff can still make them retry in synchronized waves. **Jitter** adds randomness to spread calls out:

\[
sleep_n\sim Uniform(0,d_n)
\]

This is full jitter. Other policies use equal jitter or decorrelated jitter; pick a consistent strategy and observe real load.

### 8.1. Retry schedule example

With an initial delay of 200 ms and a 5-second cap:

| Retry # | Max delay before jitter |
|---:|---:|
| 1 | 200 ms |
| 2 | 400 ms |
| 3 | 800 ms |
| 4 | 1,600 ms |
| 5 | 3,200 ms |
| 6+ | 5,000 ms |

Under full jitter, actual sleep duration is sampled randomly between 0 and that attempt's max delay. If the server returns `Retry-After`, honor that guidance while still respecting client deadlines and load policies.

### 8.2. Do not retry past the deadline

If the caller only has 300 ms left before its deadline while the planned retry delay is 2 seconds, retrying is pointless. Stop and return an appropriate error. Retries must stay within the request's overall deadline rather than spawning an unbounded chain of timeouts.

## 9. Retry budget, deadline, and attempt limits

A retry policy should bound:

- Maximum retry attempts;
- Total retry elapsed time;
- Original request deadline;
- Concurrent retry requests;
- Retry ratio relative to fresh requests;
- Retries per dependency or tenant.

A **retry budget** caps the extra load generated by retries. For instance, if a service permits retries up to 10% of new requests in a window, once the budget is exhausted the system fails fast or routes messages to a controlled retry queue.

### 9.1. Retry amplification

If an API gateway, service, and database client each allow 3 total attempts, a single request can trigger up to 27 calls at the deepest layer in the worst case. This is retry amplification.

Assign a single retry owner per failure type, propagate deadlines downward, and avoid stacked retries. Lower layers may perform very narrow internal retries, provided total attempts stay within one shared budget.

### 9.2. Circuit breaker

When a dependency fails persistently, a circuit breaker pauses requests, transitions to open state, and probes again after a cooldown. Circuit breakers shed load off broken dependencies; they do not replace idempotency. When the circuit closes again, resumed requests still need safe retry policies.

## 10. Retries in dataflow and message processing

Inside a dataflow graph, retries happen at multiple levels:

- Sources re-reading messages when consumers have not committed offsets;
- Operators re-running tasks after worker failures;
- Async I/O operators resending requests to external services;
- Sinks rewriting batches after incomplete checkpoints;
- Runtimes restoring checkpoints and replaying post-snapshot inputs.

A single event can pass through an operator multiple times even if the source emitted it once. Side effects therefore need stable identities, typically derived from event ID, source partition + offset, or business command ID.

### 10.1. Retry a single message or the whole batch?

If one record out of a 1,000-record batch fails, retrying the whole batch can duplicate side effects for the 999 succeeded records. Options:

- Make sinks idempotent per record;
- Write batches transactionally when supported by the sink;
- Split failed records to a retry topic or dead-letter queue;
- Track outcomes by record ID so only incomplete items retry.

### 10.2. Checkpoints and external side effects

Checkpoints restore state and offsets per runtime semantics. If an operator sends an email before the checkpoint commits, replay can send the email a second time. Protect external effects with an outbox, provider idempotency key, or a transactional sink coordinated with checkpoints.

Never infer that a task running "once" means its side effects occurred once. Tasks can re-execute after crashes; what matters is whether external effects are guarded.

## 11. Optimistic concurrency and retrying after conflicts

An idempotency key prevents the same logical operation from applying twice. It does not automatically resolve two distinct operations updating the same record concurrently.

For instance, two clients both read account balance at version 7. Client A updates to version 8; Client B submits a change based on version 7. If Client B overwrites without checking version, Client A's update is lost.

With optimistic concurrency, writes carry the expected version:

```sql
UPDATE account
SET balance = :new_balance,
    version = version + 1
WHERE account_id = :id
  AND version = :expected_version;
```

If zero rows are updated, state has changed. The client must re-read, verify invariants, and recompute the operation against the fresh state. Never blindly resubmit the stale new value with the bumped version, or you risk overwriting valid updates.

### 11.1. Idempotency keys and versions solve different problems

| Mechanism | Question answered |
|---|---|
| Idempotency key | Is this the exact same operation being resent? |
| Version/sequence | Is this operation still based on the current state version? |
| Transaction | Are related mutations committed atomically together? |
| Deduplication | Has this event/request already been applied? |

Systems routinely combine multiple mechanisms rather than relying on just one.

## 12. Java 17: idempotent order creation API

The following example simulates an in-process order creation API. Clients sending the same idempotency key and identical request receive the same response without creating extra orders. Reusing the key with a different request is rejected.

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

public class IdempotentOrderService {
    record CreateOrderRequest(String customerId, long amountCents) {}
    record CreateOrderResponse(String orderId, String status) {}
    record StoredResult(
            CreateOrderRequest request,
            CreateOrderResponse response) {}

    private final Map<String, StoredResult> idempotency = new HashMap<>();
    private final Map<String, CreateOrderRequest> orders = new HashMap<>();
    private long nextOrderNumber;

    public synchronized CreateOrderResponse create(
            String idempotencyKey,
            CreateOrderRequest request) {
        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException("idempotency key is required");
        }
        Objects.requireNonNull(request, "request");
        if (request.customerId() == null || request.customerId().isBlank()
                || request.amountCents() <= 0) {
            throw new IllegalArgumentException("invalid order request");
        }

        StoredResult previous = idempotency.get(idempotencyKey);
        if (previous != null) {
            if (!previous.request().equals(request)) {
                throw new IllegalArgumentException(
                        "idempotency key reused with a different request");
            }
            return previous.response();
        }

        String orderId = "O-" + (++nextOrderNumber);
        CreateOrderResponse response =
                new CreateOrderResponse(orderId, "CREATED");

        // Both maps are updated inside the same critical section in this example.
        orders.put(orderId, request);
        idempotency.put(idempotencyKey, new StoredResult(request, response));
        return response;
    }

    public synchronized int orderCount() {
        return orders.size();
    }

    public static void main(String[] args) {
        var service = new IdempotentOrderService();
        var request = new CreateOrderRequest("customer-7", 50_000);

        var first = service.create("checkout-abc", request);
        var retry = service.create("checkout-abc", request);

        System.out.println(first); // O-1, CREATED
        System.out.println(retry); // Same O-1, CREATED
        System.out.println(service.orderCount()); // 1

        try {
            service.create("checkout-abc",
                    new CreateOrderRequest("customer-7", 70_000));
        } catch (IllegalArgumentException conflict) {
            System.out.println(conflict.getMessage());
        }
    }
}
```

Save as `IdempotentOrderService.java`, compile, and run with JDK 17:

```bash
javac IdempotentOrderService.java
java IdempotentOrderService
```

The example demonstrates three properties: same key/same request returns the stored response; same key/different request is rejected; order count increments only once. `synchronized` makes the operation atomic within a single JVM instance. This is not production-ready: in-memory maps lose data on restart, are not shared across replicas, and cannot commit atomically with external databases. Production needs unique constraints, durable transactions, and proper retention.

## 13. Retries with CompletableFuture

`CompletableFuture` represents an asynchronous result, though it does not provide a complete retry policy out of the box. You can chain a new stage per attempt, use a scheduler to delay the next try, and pass the same idempotency key to the dependency.

Full-jitter delay calculation example:

```java
import java.util.concurrent.ThreadLocalRandom;

public final class RetryDelay {
    public static long fullJitterMillis(
            int retryNumber,
            long initialDelayMillis,
            long maxDelayMillis) {
        if (retryNumber < 0 || initialDelayMillis <= 0
                || maxDelayMillis <= 0) {
            throw new IllegalArgumentException("invalid retry configuration");
        }

        long cap = Math.min(initialDelayMillis, maxDelayMillis);
        for (int i = 0; i < retryNumber && cap < maxDelayMillis; i++) {
            cap = cap > maxDelayMillis / 2
                    ? maxDelayMillis
                    : Math.min(maxDelayMillis, cap * 2);
        }
        return ThreadLocalRandom.current().nextLong(cap);
    }
}
```

The function takes `retryNumber=0` for the first retry and returns a random delay from 0 up to less than `cap`. In real API callers, invoke this only when the error is classified as retryable and within remaining deadline and retry budget. Never call `Thread.sleep()` on an event loop or Reactive Streams worker thread; use an async scheduler/timer.

A retry stage must preserve:

- The logical operation's idempotency key;
- The canonicalized request body;
- The original deadline;
- Attempt count and retry budget;
- Correlation/trace IDs to observe the entire retry chain.

Never generate a new key inside a retry callback. Generating a new key turns each attempt into a distinct business operation.

## 14. Dead-letter queues and reconciliation

When retry budgets run out or errors are permanent, messages can move to a **dead-letter queue (DLQ)** or manual handling queue. DLQs must preserve payloads, event IDs, attempt counts, last errors, timestamps, and source metadata for investigation.

A DLQ is not a place to sweep failures out of sight. You need:

- Alerts on message count and oldest message age;
- Controlled data-repair and replay workflows;
- Preserved event IDs or mappings to operation identities;
- Guarantees that replays reuse the exact same idempotency key;
- Auditing of who/what replayed and the outcome.

For operations with unknown outcomes, **reconciliation** can be safer than immediate retry. For example, query a payment by merchant reference or idempotency key to check whether it succeeded. Create a new transaction only after verifying the prior one does not exist or definitively failed per provider contract.

## 15. Common design pitfalls

| Pitfall | Consequence | Prevention |
|---|---|---|
| Generating a fresh idempotency key per retry | Every call becomes a new operation | Generate key once and preserve across retries |
| Writing dedup after side effect | Crash between steps causes duplicate effect | Shared transaction or outbox/inbox |
| Checking key before insert without unique constraint | Concurrent requests slip through together | Enforce unique constraint and handle conflicts |
| Reusing key with different payload | Wrongly returns cached response for different request | Store fingerprint and reject mismatches |
| TTL too short | Late replay re-triggers side effects | Match retention to retry/replay horizon |
| Retrying validation errors | Wastes load on unfixable errors | Classify permanent vs. transient |
| Retrying without backoff | Retry storms overload dependencies | Exponential backoff and jitter |
| Retrying at every layer | Call volume multiplies exponentially | Single retry owner and shared deadline |
| Not storing old results | Retries yield different results or duplicate resources | Persist response/result by key |
| Using idempotency instead of optimistic locking | Lost updates from distinct concurrent commands | Combine versions/conditional writes |
| Trusting checkpoints to prevent external duplicates | Emails/payments may repeat on replay | Idempotent sinks, outboxes, or provider keys |
| Retrying whole batches blindly | Previously succeeded items re-execute | Per-record idempotency or transactions |

## 16. Testing retry safety

A thorough test suite should cover:

1. Send a request the first time and verify the side effect runs exactly once.
2. Resend the same key/payload and verify the stored response returns.
3. Send the same key with a different payload and verify rejection.
4. Send two concurrent requests with the same key and verify only one side effect occurs.
5. Simulate server commit success with lost response; verify retry returns the old result.
6. Simulate crash before commit; verify retry executes the operation.
7. Simulate crash after commit before client receives the response.
8. Verify dedup records and business state commit or roll back atomically.
9. Redeliver the same message via broker multiple times and verify the consumer applies it once.
10. Verify stale events are rejected by version checks.
11. Verify backoff, jitter, deadlines, and retry budgets.
12. Verify permanent errors are not retried.
13. Verify `Retry-After` and rate-limit handling.
14. Verify DLQ, replay, and reconciliation flows.
15. Verify retention behavior when replaying near expiration boundaries.

A critical test is the **crash window**: inject a simulated crash right after the side effect and before recording deduplication, then restart. If the system executes the side effect a second time, the transaction boundary is unsafe.

### 16.1. Metrics to monitor

| Metric | Meaning |
|---|---|
| `retry_attempts_total` | Total retry attempts |
| `retry_success_total` | Requests succeeding after retry |
| `retry_exhausted_total` | Requests exhausting retry budget |
| `idempotency_replay_total` | Cached responses returned on replay |
| `idempotency_conflict_total` | Same key reused with different payload |
| `duplicate_message_total` | Messages detected as duplicates |
| `retry_delay_seconds` | Distribution of retry wait times |
| `dependency_error_rate` | Dependency failure rate |
| `dlq_depth` / `dlq_oldest_age` | Size and age of DLQ messages |
| `reconciliation_pending` | Operations with unknown outcomes awaiting reconciliation |

Monitor retry rate alongside request rate. If request rate holds steady while retry rate climbs sharply, a dependency may be degrading and retries are amplifying load.

## 17. Self-practice exercises

**Exercise 1 — Timeout after commit.** A payment creation API committed successfully, but the response was lost. The client retries. Why does a timeout not prove the payment wasn't created? Design a way for the client to receive the existing result.

**Exercise 2 — Idempotency key.** A client generates a new key per attempt. What happens when the server completes the first attempt but loses the response? Fix the key-generation rule.

**Exercise 3 — Atomicity.** A server transfers funds first and records the idempotency entry afterward. If it crashes between the two steps, what can a retry cause? Give a solution when both changes live in the same database.

**Exercise 4 — External side effects.** An app updates an order in the database, then publishes an event to a broker. If the database commits while publishing fails, how do you guarantee the event eventually goes out? If publishing succeeds but the dispatcher crashes before marking it sent, what must the consumer do?

**Exercise 5 — Error classification.** Among HTTP 400 validation, 429 rate limit, 503 service unavailable, and 409 version conflict, which can be retried? State conditions and actions.

**Exercise 6 — Backoff.** Initial delay is 100 ms, cap is 2,000 ms. Compute pre-jitter caps for the first five retries. Why add jitter?

**Exercise 7 — Retry amplification.** Gateway, service, and database client each allow 3 total attempts. How many database attempts can one request trigger if layers retry nestedly? Explain how to curb amplification.

**Exercise 8 — Idempotency and versions.** Two distinct clients update an account from version 7. Why won't idempotency keys prevent a lost update? What extra mechanism is needed?

**Exercise 9 — Checkpoint replay.** A consumer sends an email, then the worker dies before checkpointing. On restore, the event replays. How do you avoid sending a duplicate email?

### Solution hints

- **Exercise 1:** The server may have committed before the response vanished. The client resends the same idempotency key; the server looks up the record and returns the cached response.
- **Exercise 2:** New keys make every attempt look like a separate operation, risking multiple payments. Generate the key once per logical operation, persist it client-side, and reuse it across all retries.
- **Exercise 3:** The retry could transfer funds a second time. When both the business update and idempotency record share a database, execute them in a single transaction with a unique key constraint.
- **Exercise 4:** Write the business update and outbox row in the same transaction; the dispatcher retries publishing. Because publishing may duplicate, consumers use stable event IDs and inbox deduplication inside their business transaction.
- **Exercise 5:** 400 validation is typically permanent; 429 can retry after `Retry-After`; 503 can retry with backoff if the operation is safe; 409 requires re-reading state to recompute the command unless it indicates an idempotency key conflict.
- **Exercise 6:** Caps are 100, 200, 400, 800, and 1,600 ms respectively. Jitter desynchronizes clients so they do not surge together after an outage.
- **Exercise 7:** Up to 27 database attempts across three nested 3-attempt layers. Assign one retry owner, pass deadlines/budgets, and bound total attempts.
- **Exercise 8:** Different keys represent separate operations, so both could write over stale version 7. Use optimistic concurrency with conditional version updates; the losing client must re-read and recompute.
- **Exercise 9:** Pass a provider idempotency key derived from the event ID, or use a transactional outbox and consumer inbox; if the provider lacks support, track send state and reconcile while acknowledging external atomicity limits.

## 18. Summary

Retries recover from transient failures, yet they never prove the prior attempt left no side effect. Under ambiguous outcomes, callers must reuse the same idempotency key while servers detect duplicates, verify request fingerprints, and return stored outcomes. Deduplication records must commit atomically with business updates; when side effects cross database boundaries, use provider idempotency, transactional outboxes/inboxes, sagas, or reconciliation.

In **DATAFLOW_PROGRAMMING**, tasks re-execute after timeouts, broker redeliveries, or checkpoint restores. Operation identities must stay stable across every attempt and replay. Retry only transient errors, apply exponential backoff with jitter, enforce deadlines and retry budgets, avoid nested retries, and route persistent failures to DLQs or reconciliation. Idempotency, version checks, and transactions solve distinct problems; combining them properly lets pipelines recover without multiplying business side effects.
