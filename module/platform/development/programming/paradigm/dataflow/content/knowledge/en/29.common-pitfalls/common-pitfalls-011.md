# Retrying Side Effects Without Controlling Duplicate Writes

In dataflow, a record can be processed multiple times even when the producer sent it only once. A consumer may finish updating a database yet lose connectivity before committing its offset; an HTTP service may have created an order while the response timed out; a worker may write successfully and then crash before checkpointing. When the runtime retries, the same task can execute the side effect again.

The problem does not lie in retrying itself. Retrying is essential for recovering from transient failures. Risk arises when the system does not know whether the previous attempt already executed the side effect and has no way to identify the same business operation. Results can include double charges, duplicate invoices, repeated notifications, repeatedly incremented balances, or duplicate rows.

This lesson belongs to the **Common Pitfalls** chapter of the DATAFLOW_PROGRAMMING module. Its goal is to understand failure windows that produce ambiguous outcomes, distinguish delivery semantics from effect semantics, and design idempotency, inbox/outbox patterns, retry policies, and replay procedures so operations apply safely when messages are redelivered.

## 1. Retries Can Repeat Side Effects

Consider a consumer receiving `OrderPaid` and calling a service to create an invoice. A simple flow looks like:

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant C as Consumer
    participant I as Invoice service
    B->>C: OrderPaid(event-42)
    C->>I: Create invoice
    I-->>C: Invoice created
    Note over C: Worker crashes before offset/checkpoint commit
    B->>C: Redeliver event-42
    C->>I: Create invoice again
    I-->>C: Second invoice created
~~~

On the first attempt, the invoice service created the invoice yet the consumer failed to persist its processing progress. The broker cannot tell whether the external side effect finished; it only knows the offset was not acknowledged. When the message is redelivered, the consumer repeats the call.

This is common in distributed systems: an operation's effect and the acknowledgment of that result sit across different boundaries. Without a shared transaction, one side can succeed while the other fails.

## 2. The Ambiguous Outcome Window

A side-effect call typically involves several steps:
1. Consumer sends the request.
2. Server receives and processes the request.
3. Server durably commits changes.
4. Server sends the response.
5. Consumer receives the response and updates its checkpoint/offset.

Network failures or process crashes can happen between any two steps. In particular, a client-side timeout does not prove the server failed to execute the operation. The server may have committed at step 3 while the response was lost at step 4.

Therefore, after a timeout, the consumer usually knows only that **no response was received**, not that **the operation did not happen**. This is an ambiguous outcome. Resending the request with a stable operation identity lets the server recognize it as a subsequent attempt of the same operation.

## 3. Distinguishing Delivery Semantics and Side-Effect Semantics

| Concept | Question | Example |
|---|---|---|
| At-most-once delivery | Can messages be lost without redelivery? | Commit offset before processing |
| At-least-once delivery | Can messages be redelivered until acknowledged? | Process first, then commit offset |
| Exactly-once processing within runtime scope | Are state/outputs committed consistently under which transaction/checkpoint? | Runtime-supported transactional sink |
| Idempotent side effect | Does applying the same operation multiple times create extra effects? | Upsert by business key or API with idempotency key |

At-least-once delivery accepts duplicates to reduce message loss risk. Yet it does not by itself guarantee side effects happen once. Exactly-once inside an engine also does not extend automatically to HTTP services, email providers, or other databases unless those systems participate in the same transaction/protocol.

Always state the scope of a guarantee: source offsets, operator state, sink transactions, database mutations, or external APIs. The phrase exactly-once is imprecise without stating scope and failure model.

## 4. Which Side Effects Easily Repeat?

A side effect is an operation that mutates external state or produces an externally observable action.

| Side effect | When retried without control |
|---|---|
| INSERT a new row | Creates duplicate rows |
| UPDATE balance via addition/subtraction | Adds/subtracts multiple times |
| Charge/payment API | Can create duplicate transactions |
| Sending email/SMS/push | Recipients receive duplicate notifications |
| Creating orders, invoices, shipments | Creates duplicate resources |
| Publishing downstream events | Downstream consumers receive duplicates |
| Calling webhooks | Partners process the same notification multiple times |
| Provisioning resources/cloud jobs | Creates duplicate resources and charges |

Not every repeated write causes a bug. Overwriting the same value with PUT can be idempotent if semantics are designed that way. Fresh INSERTs, incrementing counters, or sending emails are typically not idempotent without extra mechanisms.

## 5. What Is Idempotency?

An operation is idempotent if applying it once or multiple times with the same identity and logical input yields the same final state as applying it once.

Examples:
- `SET status = 'PAID'` can be idempotent if it sets state to a fixed value.
- `balance = balance - 100` is not idempotent because every rerun subtracts another 100.
- `INSERT invoice` is not idempotent if each run generates a new ID.
- `PUT /profiles/123` with the same representation can be idempotent per API semantics.
- `POST /payments` is safe only when the API supports operation identity/idempotency keys or an equivalent mechanism.

Idempotency does not mean the handler runs only once. The handler may run multiple times; what must be guaranteed is that the same logical operation takes business effect once, or repeated attempts return the same stored result.

## 6. Operation Identity and Idempotency Keys

To recognize retries, each business operation needs a key stable across all attempts. Keys are usually derived from an event ID or business operation ID combined with the operation's scope.

Example:

~~~text
idempotency_key = tenant_id + operation_type + event_id

tenant-7:create-invoice:event-42
tenant-7:reserve-stock:event-42
~~~

Never generate a new UUID on every retry. If the key changes per attempt, the server treats each attempt as a brand-new operation and idempotency fails.

A key should be:
- Stable across retries, redeliveries, restarts, and replays.
- Scoped clearly by tenant, operation type, and resource.
- Derived from a business-unique ID.
- Free of secrets or sensitive personal data.
- Bounded in length and character set.
- Propagated across stages to wherever the side effect executes.

Never use the current timestamp or a consumer-generated per-attempt random value as operation identity. If producers omit stable event IDs, assign durable IDs at first command/event ingestion.

## 7. Same Key with Different Payloads

An idempotency key represents one specific operation. If the same key arrives with a different payload, the system must detect a conflict instead of silently returning the old result.

For example, `event-42` first requests charging 100,000 VND, while a later retry carries 150,000 VND. This is not an identical retry; it may be a producer bug, key reuse, or mutated data.

The standard solution stores a payload hash/canonical request hash alongside the key:
- Same key, same hash: return the stored result without re-applying the side effect.
- Same key, different hash: return conflict and raise an alert.
- Key absent: execute as a new operation.

Canonicalization must be deterministic. If JSON field order changes without logical content changing, raw byte hashes can differ; hash a canonical representation or the defined business fields.

## 8. Persisting Idempotency State Durably

In-memory deduplication is insufficient across worker restarts or replays hours later. Processed state must live in durable storage with uniqueness constraints so concurrent workers cannot apply the same operation simultaneously.

An idempotency table may store:
- Scope/tenant and operation type.
- Idempotency key.
- Payload hash.
- Processing status.
- Created result/resource ID.
- Start and completion timestamps.
- Error category and attempt metadata if needed.

States typically include `IN_PROGRESS`, `SUCCEEDED`, and sometimes `FAILED_FINAL`. Never mark `SUCCEEDED` before the side effect commits. Storing idempotency state separately from the side effect in two distinct transactions opens a new failure window.

## 9. Inbox Pattern: Deduplicate and Update Business Data in One Transaction

When side effects live in the same database, the safe approach records the processed message and updates business tables within a single transaction. A unique constraint on the operation key also guards against two workers processing the same message concurrently.

Example PostgreSQL schema:

~~~sql
CREATE TABLE processed_operation (
    consumer_name  text        NOT NULL,
    operation_key text        NOT NULL,
    payload_hash  text        NOT NULL,
    result_id     text,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, operation_key)
);

CREATE TABLE invoice (
    invoice_id text PRIMARY KEY,
    order_id   text NOT NULL UNIQUE,
    amount     numeric(14, 2) NOT NULL,
    currency   text NOT NULL
);
~~~

Conceptual transaction flow:

~~~text
BEGIN
  attempt to insert (consumer_name, operation_key, payload_hash)
  if key already exists:
      read stored payload_hash and result_id
      if hash differs: return IDEMPOTENCY_CONFLICT
      otherwise: return previously stored result
  else:
      apply domain mutation
      store result_id on processed_operation
COMMIT
~~~

Inserting the key and applying the domain mutation must commit or roll back together. If the worker crashes before commit, both roll back and retries can reprocess. If commit succeeds yet the response is lost, retries hit the unique key and return the stored result.

Never implement this as `SELECT key` followed by `INSERT` if absent without a unique constraint. Two workers can both see the key absent and both execute the side effect. Database constraints/transactions provide the race-condition guard.

## 10. SQL Example for an Inbox Transaction

The following PostgreSQL pseudocode illustrates the principle. Applications must check inserted/returned row counts and handle conflicts within the transaction:

~~~sql
BEGIN;

INSERT INTO processed_operation
    (consumer_name, operation_key, payload_hash)
VALUES
    ('invoice-consumer', :operation_key, :payload_hash)
ON CONFLICT DO NOTHING
RETURNING operation_key;

-- If INSERT returns one row:
INSERT INTO invoice (invoice_id, order_id, amount, currency)
VALUES (:invoice_id, :order_id, :amount, :currency);

UPDATE processed_operation
SET result_id = :invoice_id
WHERE consumer_name = 'invoice-consumer'
  AND operation_key = :operation_key;

COMMIT;
~~~

If `INSERT` returns zero rows, read the existing record in a new transaction or per isolation policy, compare payload hashes, and return the stored result ID. If hashes differ, roll back and report conflict. Do not run `INSERT invoice` again.

In real code, handle the conflict branch explicitly; the SQL above illustrates the new-key path. Under `READ COMMITTED`, the unique constraint coordinates competing inserts; applications must still handle deadlocks/serialization failures with safe transaction retries.

## 11. Transactional Outbox When Publishing Events

Another common mistake is updating a database and publishing a message in two separate operations:

~~~text
UPDATE orders SET status = 'PAID'
PUBLISH OrderPaid
~~~

If the database commits yet broker publishing fails, the system has `PAID` state without an event. If publishing succeeds yet the database rolls back, consumers receive an event for a change that never existed.

Transactional outbox closes the dual-write gap by writing domain state and an outbox row in the same transaction:

~~~mermaid
flowchart TD
    C["Command handler"] --> T["Database transaction"]
    T --> D["Update domain state"]
    T --> O["Insert outbox event"]
    D --> X["Commit together"]
    O --> X
    X --> R["Outbox relay"]
    R --> B["Message broker"]
    B --> K["Consumer inbox / idempotency"]
~~~

A relay reads unpublished outbox rows, sends messages, and marks them sent. If the relay publishes successfully yet crashes before marking sent, it may publish again. Thus outbox prevents losing events in the dual-write gap, while relays still usually operate at-least-once; consumers need idempotency/inboxes.

Outbox rows should carry a stable event ID, aggregate ID, event type, schema version, payload, and `created_at`. Relays need batching, lock/claim strategies, retry/backoff, retention, and metrics for oldest unpublished event.

## 12. External APIs and Idempotency Keys

When side effects live in external HTTP services, the consumer's database transaction cannot roll back remote operations. Check whether the API supports idempotency keys or client-supplied request IDs.

Example request:

~~~http
POST /v1/invoices
Idempotency-Key: tenant-7:create-invoice:event-42
Content-Type: application/json

{
  "orderId": "order-42",
  "amount": "150000.00",
  "currency": "VND"
}
~~~

The consumer must send the same key and request semantics on every attempt. The API provider must store the key, payload hash, and result, and ensure concurrent requests with the same key do not create two resources.

Read the provider contract carefully:
- Is the key scoped by account, endpoint, or tenant?
- How long is the key retained?
- What error is returned for same key with different body?
- Do in-flight requests return an in-progress status?
- Can past results be queried by key?
- Are there key length limits or rate limits?

If the provider retains idempotency keys for only 24 hours, replaying after 7 days can create a new side effect. Client retention and replay policies must align with the provider's actual retention.

## 13. When External APIs Do Not Support Idempotency

If a remote API lacks idempotency keys, you cannot conjure exactly-once simply by setting a local flag before or after the HTTP call. Both orders leave a failure window:

| Order | Failure window |
|---|---|
| Write local `sent=true` then call API | Crash after local write before call: side effect is missed |
| Call API then write local `sent=true` | API succeeds yet crash before local write: retry can repeat side effect |

Practical options:
- Use remote natural idempotency, such as `PUT` to a client-determined resource ID.
- Create resources with unique business references where the provider enforces uniqueness.
- Query/reconcile remote state before deciding to retry after an ambiguous outcome.
- Use a workflow with an `UNKNOWN` state requiring reconciliation when outcome cannot be determined.
- Design compensation/sagas if business rules allow undoing an executed side effect.
- Accept at-least-once and handle duplicates on the receiving side if possible.

Never automatically resend a non-idempotent command just because the client timed out. If outcome cannot be determined, route the operation to a reconciliation queue and look it up by business reference.

## 14. Deduplication Retention Must Cover the Replay Horizon

Idempotency records cannot be deleted too early. Retention must exceed the longest window in which a message can be redelivered, retried, or replayed.

Consider:
- Broker retention and how long a consumer may stay offline.
- Retry schedules and how long circuit breakers stay open.
- Checkpoint restores or disaster recovery.
- Manual replays/backfills from archives.
- How long providers retain idempotency keys.
- Audit and business rules regarding duplicates.

If dedup state expires after 7 days while archives allow 30-day replays, old events can recreate side effects on day 20. You may need to retain tombstones longer than full payloads, or rely on long-lived unique business constraints.

Never purge idempotency records by a blanket TTL if different operations have different replay horizons. Size retention per operation type and replay policy.

## 15. Race Conditions When Multiple Workers Retry the Same Key

Idempotency keys work only if the side-effect owner handles concurrency properly. Two workers can receive the same message due to rebalances, visibility timeouts, or parallel retries. If both read "unprocessed" and call the API simultaneously, the side effect can still execute twice.

Common protective layers:
- Unique constraints on consumer and `operation_key` in the database.
- Atomic insert-if-absent or compare-and-set.
- Timed row locks/leases when serializing long operations.
- Provider-side idempotency keys with atomic handling.
- Fencing tokens/versions so stale workers cannot overwrite a new worker's results.

Avoid holding database transactions open across long network calls whenever possible. Instead, claim the operation with a lease/claim token, make the remote call with an idempotency key, and then persist the outcome; lease expiry and worker takeovers must reuse the same operation identity. Without remote idempotency, post-timeout takeovers must reconcile before resending.

## 16. Which Errors Should Be Retried?

Not all errors should be retried. Classify by root cause and likelihood of success on retry:

| Error | Typical handling |
|---|---|
| Network timeout/reset | Retryable, though outcome may be ambiguous; use idempotency key or reconcile |
| HTTP 429 | Honor `Retry-After`, slow down, and bounded retry |
| HTTP 5xx | Potentially transient; retry with backoff and budget |
| HTTP 400 validation | Permanent failure; fix data or quarantine |
| HTTP 401/403 | Check credentials/permissions; avoid tight retry loops |
| Unique conflict | Read existing operation and verify matching payload |
| Deadlock/serialization failure | Safe to retry entire transaction if it produces no external side effects |
| Business rejection | Do not retry unless business conditions changed |
| Unknown schema/version | Route per compatibility policy; do not retry forever |

Retries are safe only when the operation is repeatable or the system knows for certain the prior attempt did not execute. For ambiguous outcomes, treat them as a distinct state rather than assuming every timeout is a definite failure.

## 17. Exponential Backoff, Jitter, and Retry Budgets

Immediate continuous retries can overload an already struggling system. Exponential backoff widens wait times across attempts; jitter spreads retries out so thousands of workers do not retry in lockstep.

~~~text
delay = random(0, min(maxDelay, baseDelay * 2^attempt))
~~~

Specify explicitly:
- Maximum attempts.
- Maximum elapsed retry time.
- Maximum delay.
- Jitter strategy.
- Retry budget per service or tenant.
- Remaining operation deadline.
- Stopping condition and destination after budget exhaustion.

Never retry past a command's deadline. When an operation expires, mark timeout/unknown per policy and move to reconciliation or a DLQ. Retry budgets keep a single failing message from consuming unbounded workers, connections, and queue capacity.

## 18. Cancellation and Timeouts Do Not Equal Rollback

Cancelling a `Future`, cancelling a subscription, or timing out on the client does not undo side effects already committed by the server. Cancellation can only stop unstarted work or ask downstream to abort if the API supports cancellation.

Example: a consumer sends a POST to create a shipment; after 2 seconds the client times out and cancels the future. The server may still finish creating the shipment at second 3. If the consumer immediately retries with a new key, two shipments exist.

On timeout:
1. Keep the same idempotency key.
2. Query operation status if supported by the API.
3. If remote reports completed, save the result and proceed.
4. If remote confirms not received/not executed, retry safely.
5. If outcome remains unknown, hold `UNKNOWN` state and reconcile rather than creating a new operation.

## 19. Ordering and Per-Key Side Effects

Deduplication alone does not guarantee ordering. Two distinct events for the same order can be processed concurrently or retried out of order.

Example:
- `OrderCreated(version=1)` creates the order.
- `OrderCancelled(version=2)` cancels the order.

If version 2 applies before version 1, a retry of event 1 could accidentally revert to an older state. Use sequence/version checks, partitioning by business key, or conditional state transitions.

Conditional update example:

~~~sql
UPDATE orders
SET status = :new_status, version = :incoming_version
WHERE order_id = :order_id
  AND version = :incoming_version - 1;
~~~

If the update affects zero rows, inspect whether the event was already applied, arrived out of order, or has a missing intermediate version. Never blindly retry an invalid transition forever.

## 20. Multi-Step Side Effects: Sagas and Compensation

A workflow may span side effects across multiple systems: reserving inventory, charging payment, creating a shipment, and sending notifications. There is no single ACID transaction across all services.

A saga splits the workflow into stateful steps paired with compensating actions:

~~~mermaid
flowchart TD
    A["Reserve inventory"] --> B["Charge payment"]
    B --> C["Create shipment"]
    C --> D["Complete order"]
    B -->|failure| X["Release inventory"]
    C -->|failure| Y["Refund or manual review"]
~~~

Compensation is not a physical rollback. A refund is a brand-new side effect; it also needs its own idempotency key and retry policy. Each saga step should have a stable operation ID, durable state, and matching compensation where business rules permit.

Do not assume every side effect can be compensated. Sent emails cannot be unsent; webhooks processed by partners cannot be deleted from their systems. For those steps, design notifications safe to resend or accept at-least-once with receiver-side duplicate handling.

## 21. Exactly-Once Must State Explicit Boundaries

Never claim an entire pipeline is exactly-once solely because a broker has transactions or an engine has checkpoints. Verify guarantees at each boundary:

| Boundary | Mechanism that can provide guarantees |
|---|---|
| Source offset + operator state | Runtime-supported checkpoints/transactions |
| Database mutation | Database transaction + inbox/unique key |
| Database state + event publish intent | Transactional outbox |
| Broker publish | Broker transactions/idempotent producer per broker contract |
| External HTTP side effect | Provider-side idempotency key or natural unique operation |
| Email/webhook | Provider/receiver deduplication or accepting duplicates |

Checkpoints can restore operator state and source positions consistently within the runtime's scope. However, if an operator calls an HTTP API before a checkpoint completes, restoration can call that API again. To keep external side effects safe, carry operation identity across that boundary.

End-to-end guarantees emerge from every component working together. One non-idempotent link can produce workflow duplicates even when other stages maintain exactly-once state.

## 22. End-to-End Scenario: Processing OrderPaid

Suppose a system receives `OrderPaid` and must update the order, create an invoice, and then emit `InvoiceCreated`.

~~~mermaid
flowchart LR
    B["Broker: OrderPaid"] --> C["Consumer"]
    C --> I["Inbox + DB transaction"]
    I --> D["Update order / create invoice"]
    I --> O["Insert outbox event"]
    O --> R["Outbox relay"]
    R --> E["InvoiceCreated topic"]
    E --> K["Downstream inbox"]
~~~

Design:
1. Producer generates a stable `eventId` when emitting `OrderPaid`.
2. Consumer derives an operation key from tenant, operation type, and `eventId`.
3. Inside one database transaction, consumer inserts the inbox key with payload hash.
4. If the key is new, update the order and create the invoice using a unique order reference.
5. Insert `InvoiceCreated` into the outbox in the same transaction.
6. Commit the transaction, then acknowledge the source offset per consumer semantics.
7. Outbox relay publishes the event with a stable `eventId`.
8. Downstream consumers use their own inboxes to deduplicate `InvoiceCreated`.

Failure windows:

| Crash point | Outcome and retry behavior |
|---|---|
| Before transaction | No changes; reprocess from scratch |
| Inside transaction before commit | DB rolls back; reprocess from scratch |
| After commit before offset ack | Broker redelivers; inbox returns stored result without recreating invoice |
| After outbox publish before relay marks sent | Possible duplicate publish; downstream inbox deduplicates |
| After downstream commit before ack | Redelivery; downstream inbox prevents duplicate side effects |

This design requires no distributed transaction spanning broker and database. Each boundary uses a suitable durable mechanism and consumers safely absorb duplicates.

## 23. Java 17 Example: Preserving Idempotency Keys Across HTTP Retries

The following example uses Java `HttpClient` to send a request with a key derived from event identity. If the client times out and retries, construct a new request while keeping the same key and logical body.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class InvoiceClient {
    private final HttpClient client = HttpClient.newHttpClient();
    private final URI endpoint = URI.create("https://billing.example.test/v1/invoices");

    public CompletableFuture<HttpResponse<String>> createInvoice(
            String tenantId, String eventId, String jsonBody) {
        String key = tenantId + ":create-invoice:" + eventId;

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(3))
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", key)
                .POST(HttpRequest.BodyPublishers.ofString(jsonBody))
                .build();

        return client.sendAsync(request, HttpResponse.BodyHandlers.ofString());
    }
}
~~~

This snippet illustrates keeping the key stable. It does not implement retry loops, result persistence, or reconciliation. Retry safety relies on the billing provider actually supporting this header, persisting keys durably, handling concurrent requests atomically, and returning the same result for repeated requests.

Never generate a fresh random UUID inside `createInvoice` per call. Here, the key is derived from `tenantId` and `eventId` so the same event yields the same operation key across restarts.

## 24. Testing Failure Windows and Duplicates

Unit tests calling a handler twice in a row miss much of the risk. Simulate crashes and timeouts around commit points:

1. Send the same event twice sequentially; verify only one domain mutation occurs.
2. Send the same event concurrently from two workers; verify unique constraints let only one succeed.
3. Crash before database commit; verify retries still execute the side effect.
4. Crash right after commit before offset ack; verify retries return the stored result.
5. Simulate remote API commit with lost response; retrying the same key must return the same resource ID.
6. Send the same key with a different payload hash; verify conflict detection and no second payload applied.
7. Crash the outbox relay after publish before marking sent; downstream must deduplicate.
8. Replay an event long afterward; verify dedup retention still covers it.
9. Make the DLQ or reconciliation store unavailable; verify source does not ack in a way that loses operations.
10. Send out-of-order event versions; verify conditional updates never overwrite newer state.

Fault injection hooks can sit after each critical boundary: before request, after server commit, before client ack, before checkpoint, and after outbox publish. Tests should assert actual side-effect counts, not just handler invocation counts.

## 25. Observing Retries and Idempotency in Production

Metrics should distinguish healthy retries from duplicates or retry storms:
- Message delivery count and handler attempt count.
- Idempotency hit/miss/conflict counts.
- Duplicate event rate per consumer and operation type.
- Side-effect success/failure/unknown counts.
- Retry counts by error category.
- Retry delays and elapsed retry times.
- Age of in-progress operations.
- Outbox oldest unpublished age and backlog count.
- DLQ/reconciliation backlog.
- Provider timeouts, 429s, 5xx, and idempotency response rates.

Structured logs should record run ID, consumer, operation type, masked event ID or correlation ID, idempotency key hash, attempt, error category, and operation state. Never log tokens, credentials, or sensitive payloads.

Avoid raw event IDs or idempotency keys as metric labels when cardinality is high. Use consumer, operation type, provider, and result category; detailed keys belong in controlled logs/traces.

Alert on anomalous duplicate spikes, idempotency conflicts, long-lived `UNKNOWN` operations, growing outbox backlogs, or rapid retry-budget consumption. These signals often point to producer bugs, provider contract changes, or unhealthy dependencies.

## 26. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Generating a new idempotency key per attempt | Server treats retries as new operations | Use stable event/business operation IDs |
| Deduplicating only in memory | Restarts wipe history | Persist durably with unique constraints |
| Non-atomic check-then-insert | Two workers both execute side effect | Atomic insert/CAS or transaction |
| Saving processed flag separate from domain mutation | Crashes leave inconsistent state | Commit inbox and mutation in one transaction |
| Publishing event after DB commit with two separate calls | Lost events or phantom events | Transactional outbox |
| Assuming outbox relay cannot duplicate | Downstream consumers re-apply effects | Consumer inbox/idempotency |
| Retrying every timeout with a new key | Duplicates side effects after ambiguous outcome | Keep key, query/reconcile status |
| Expiring dedup keys before replay horizon | Old replays trigger new side effects | Align retention with operation/replay policy |
| Retrying poison/permanent failures endlessly | Stalls partitions and raises load | Error classification, retry budgets, and DLQs |
| Ignoring payload mismatches on same key | Returns stale result for a different command | Store hashes and report conflicts |
| Treating cancel as rollback | Remote operations can still commit | `UNKNOWN` state and reconciliation |
| Testing only by calling handler twice | Misses crash/concurrency windows | Fault injection around commit/ack/publish |

## 27. Safe Retry Design Checklist

- What side effects are created and which system owns each?
- Is operation identity stable across retries, restarts, and replays?
- Is the key scoped by tenant, resource, and operation type?
- Are same-key different-payload conflicts detected?
- Is dedup state durable and guarded by unique constraints?
- Are inbox and domain mutations inside the same transaction?
- Do database updates and event publishing use an outbox?
- Do downstream consumers deduplicate messages from outbox relays?
- Do external providers support idempotency keys, and for how long?
- Do timeouts/ambiguous outcomes transition to queries or reconciliation?
- Do retries enforce error classification, max attempts, backoff, jitter, and deadlines?
- Does dedup retention cover broker retention and manual replay horizons?
- Do ordering/version checks protect state transitions?
- Do metrics/logs surface duplicates, conflicts, unknowns, and retry storms?
- Are crashes tested before/after commit, publish, and ack?

## 28. Applied Exercise

A consumer reads `PaymentRequested` from a broker. It runs fraud checks, updates order status in PostgreSQL, and calls a payment provider via HTTP POST. If a response arrives within 2 seconds, the consumer writes `payment_status = SUCCEEDED` and commits the offset. On timeout, the framework automatically retries the handler with a fresh request. Currently each request generates a new UUID and the provider receives no idempotency key.

**Questions:**

1. Why doesn't a timeout prove the payment was not created?
2. Why doesn't a fresh UUID per attempt prevent duplicates?
3. Which identity field does the event need to form a stable operation key?
4. If the provider supports idempotency keys, what must the consumer send across all attempts?
5. If the provider lacks idempotency support, how should ambiguous outcomes be handled?
6. Why does writing `payment_status` after the HTTP call still leave a failure window?
7. What do inbox/outbox contribute to this workflow and where are their limits?
8. How long must dedup state be retained?
9. Which errors should be retried and which should be quarantined?
10. Which crash points must be tested to prove side effects do not duplicate?

**Suggested Answers:**

1. The provider may have committed the payment while the response was lost en route to the consumer.
2. Each UUID looks like a new operation; the provider cannot tell the requests share one payment intent.
3. Use a stable `paymentRequestId`/`eventId`, combined with tenant and operation type.
4. Send the same key and the same request payload; the provider must persist keys/results atomically for sufficient retention.
5. Query by business reference, transition the operation to `UNKNOWN`/reconciliation, and retry only when known safe.
6. The consumer can crash after provider commit yet before database update/offset commit; the broker redelivers and the HTTP call repeats.
7. Inbox deduplicates messages and makes DB updates atomic; outbox emits events reliably after DB commit. Neither brings the payment provider into the transaction; the provider still needs idempotency or reconciliation.
8. At least covering retry duration, broker retention, disaster recovery, and replay horizons; align with provider key retention.
9. Timeouts/429/5xx may be transient yet require keys/reconciliation and budgets; validation/business rejections are usually permanent and should be quarantined or terminally failed.
10. Test crashes before the call, after provider commit before response, after response before DB commit, after DB commit before offset ack, and replays after retention.

### Key Takeaways

**Retries improve resilience yet can repeat side effects whenever prior outcomes are ambiguous.** Use stable operation identities, idempotency keys, unique constraints, inbox/outbox, and transactions at the right boundaries. Classify errors, bound retries, keep dedup state long enough, and reconcile unknown outcomes. The goal is letting handlers re-run without causing unintended business effects.
