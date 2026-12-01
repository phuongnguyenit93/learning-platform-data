# Limitations of Exactly-Once Processing Claims Across External Systems

A queue system can deliver the same message multiple times. A consumer may finish processing yet lose connectivity before sending ACK; unaware of the outcome, the broker redelivers. Conversely, a consumer may send ACK before committing data and crash mid-flight, leaving the message acknowledged while the business change was never saved.

When only a single database is involved, transactions and unique constraints can guarantee a business effect is recorded only once. However, when a workflow also calls a payment gateway, sends an email, publishes to another broker, or writes to an external system, the database transaction cannot automatically roll back side effects that already occurred elsewhere.

Therefore, distinguish three things: how many times a message is delivered, how many times processing logic runs, and how many times the business effect appears. An architecture can deliver messages at least once while still producing a business effect exactly once within a scope protected by idempotency. That scope always has boundaries and must be designed explicitly.

## 1. "Exactly Once" Can Refer to Different Things

The following terms describe distinct guarantees:

| Delivery / Processing Mode | Meaning | Primary Risk |
|---|---|---|
| At-most-once | Message is delivered or processed at most once; messages may be lost | Early ACK or completion marking drops work |
| At-least-once | Message is redelivered until acknowledged under broker policy; duplicates possible | Consumer must tolerate repeated processing |
| Exactly-once delivery | Message appears strictly once on the receiving side | Difficult to guarantee across network failures, crashes, and independent system boundaries |
| Exactly-once processing | Processing logic executes strictly once | Crashes can re-trigger logic even if a previous attempt produced partial effects |
| Exactly-once effect | Observable business outcome appears only once | Requires atomic coordination or idempotency/deduplication where the effect is applied |

In practice, brokers typically provide at-least-once delivery or certain internal exactly-once mechanisms scoped within the broker itself. Applications typically achieve a single business effect by making repeated executions safe.

For example, a consumer receives `ChargeOrder(orderId=42)`. The broker may deliver this message twice. If the first attempt created a 100,000 VND charge at the payment provider and the consumer crashed before ACK, the message is delivered a second time. If the consumer calls the payment API again without an idempotency key, the customer can be charged twice.

## 2. Why Can You Not Rely Solely on ACK?

ACK confirms to the broker that the consumer received or handled a message under the protocol. ACK does not automatically prove every external system completed its effect.

Suppose a consumer updates a database and then ACKs:

```text
Consumer receives message
        |
        v
UPDATE database
        |
        v
COMMIT succeeds
        |
        v
Send ACK to broker
```

If the consumer crashes after `COMMIT` but before ACK, the broker can redeliver the message. If the consumer did not record that the message was already processed, it will update or execute the business logic again.

Reversing the order is also dangerous:

```text
Consumer receives message
        |
        v
Send ACK to broker
        |
        v
Crash before COMMIT
```

The broker marks the message complete and does not redeliver, while the database holds no change. Work can be lost.

With an independent database and broker, no simple ACK/COMMIT ordering eliminates both failure windows. You need an additional protocol such as inbox, outbox, idempotency, or distributed transactions if every participant supports them.

## 3. The Dual-Write Problem: Writing to a Database and Sending to an External System

A dual-write occurs when an application must apply two changes across two independent systems, such as:

- Updating an order in the database.
- Publishing `OrderConfirmed` to a message broker.

The two operations do not share a single local transaction. There are two common orderings, and each has a failure window.

### Write Database First, Publish Second

```text
COMMIT order.status = CONFIRMED
        |
        v
Application crashes
        |
        v
OrderConfirmed is never published
```

The database shows the order confirmed, yet other consumers never receive the event. Business state and messages diverge.

### Publish First, Write Database Second

```text
Publish OrderConfirmed succeeds
        |
        v
Application crashes
        |
        v
order.status = CONFIRMED never committed
```

Other consumers already received the event while the source database has not confirmed the order. If the application retries, the event may be published again.

This is a cross-system consistency problem. Using `try/catch`, retries, or ACKs alone does not create atomicity across two systems.

## 4. How Transactional Outbox Solves Dual-Write

Transactional outbox writes the business change and the event to emit inside the same database transaction. A relay process reads the outbox table and publishes events to the broker.

Example schema:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL
);

CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSON NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at TIMESTAMP NULL
);
```

The application writes both in one transaction:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED'
WHERE id = 42;

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload
)
VALUES (
    'evt-order-42-confirmed-v1',
    42,
    'OrderConfirmed',
    '{"orderId":42}'
);

COMMIT;
```

If the transaction rolls back, neither the order update nor the outbox event exists. If it commits, the event is durably saved alongside the business state. The relay can publish after restarting, so events are never lost merely because the application crashed between database commit and publish.

### The Outbox Relay Can Still Publish Duplicates

Suppose the relay executes:

1. Read unpublished events.
2. Publish event to broker.
3. Mark `published_at` in the database.

If the broker accepted the event yet the relay crashes before step 3, the next run republishes that event. Thus, transactional outbox guarantees events are saved atomically with business changes and supports at-least-once delivery; it does not by itself guarantee the broker receives only one copy.

Marking published before sending is also unsafe: the relay can crash after marking but before the broker receives the event, losing the event. The publish-then-mark ordering deliberately accepts duplicates to prevent event loss. Consumers must be idempotent.

### Multiple Relays and Event Ordering

If multiple workers read the outbox concurrently, use a safe claim mechanism such as short transactions with `FOR UPDATE SKIP LOCKED` on supported databases. Never hold a database transaction open while waiting on slow broker acknowledgments.

If event ordering per aggregate matters, persist sequence/version numbers and ensure relays or consumers enforce required ordering. `ORDER BY created_at` alone is insufficient when multiple workers publish concurrently or timestamps collide. Use per-aggregate partition keys, sequence numbers, and out-of-order detection.

## 5. Consumer Inbox and Deduplication

An outbox keeps producers from losing events, yet consumers can still receive the same event multiple times. The Inbox pattern persists a processed-message marker in the same transaction as the consumer's business mutation.

Example:

```sql
CREATE TABLE inbox_messages (
    consumer_name VARCHAR(100) NOT NULL,
    message_id VARCHAR(100) NOT NULL,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, message_id)
);
```

The consumer processes the message in one transaction:

```sql
BEGIN;

INSERT INTO inbox_messages (consumer_name, message_id)
VALUES ('billing-projection', 'evt-order-42-confirmed-v1');

-- If INSERT succeeds, apply business mutation.
UPDATE billing_projection
SET order_confirmed = TRUE
WHERE order_id = 42;

COMMIT;
```

If the message was already processed, the inbox primary key conflicts. The consumer detects the duplicate and skips the corresponding business effect.

The decisive requirement is that the inbox insert and business data update must share one database transaction. Committing the inbox marker separately first risks crashing after marking but before updating business data; redeliveries get skipped even though the effect never ran. Updating business data first and writing the inbox separately risks duplicating effects on a crash in between.

### Order of ACK and COMMIT

With the Inbox pattern, the standard sequence is:

```text
Receive message
     |
     v
BEGIN database transaction
     |
     v
INSERT inbox key (deduplicate)
     |
     v
Apply business changes if key is new
     |
     v
COMMIT
     |
     v
ACK broker
```

If a crash occurs after commit but before ACK, the broker redelivers the message. Because the inbox key already exists, the consumer avoids repeating the effect and then ACKs the redelivery. If a crash occurs before commit, both the inbox key and business changes roll back; the message is redelivered and processed from scratch.

This achieves a single business effect inside the consumer database while delivery remains at-least-once.

## 6. Inbox Does Not Automatically Protect External Side Effects

Suppose a consumer must:

1. Insert into `inbox_messages` in the database.
2. Send an email via an external email service.
3. Commit the database.

You cannot place an HTTP email request inside a standard ACID database transaction. If the email sends successfully and the database then rolls back, a redelivered message can send the email a second time. If the database commits the inbox first and crashes before sending the email, redelivery is skipped and the email is never sent.

Similarly, if a consumer calls a payment API and then records the inbox entry, crashing after the payment succeeds can cause redelivery to charge again. Recording the inbox first and calling payment afterward risks crashing after committing the inbox, dropping the payment entirely.

An Inbox only protects effects committed inside the same database transaction. For external systems, you need target-API idempotency, a chained outbox, or reconciliation/compensation workflows.

## 7. Idempotency Keys on External APIs

An idempotent API allows a client to resend the same request with the same key. The server recognizes it as the same operation and returns the recorded outcome instead of executing the side effect again.

Example:

```http
POST /payments
Idempotency-Key: order-42-charge-v1
Content-Type: application/json

{
  "orderId": 42,
  "amount": 100000,
  "currency": "VND"
}
```

If the client misses the response due to a timeout, it resends the exact same request with key `order-42-charge-v1`. If the provider already processed the first call, it can return the prior outcome instead of creating a new charge.

### Keys Must Stay Stable Across All Retries

An idempotency key must represent a single business intent, such as "first charge for order 42." Never generate a fresh key on each retry. If each retry uses a new key, the provider treats it as a new request and can execute multiple charges.

Never reuse a key for two different payloads. Many APIs reject keys reused with differing payloads or return the original request's outcome. Applications should store keys alongside operation type, business target, payload hash, and processing status to detect misuse.

### Key Scope and Retention Window

Idempotency behavior depends on the provider's contract:

- Is the key scoped by account, endpoint, or operation type?
- How long does the provider retain keys?
- How are requests with the same key but different payloads handled?
- What do concurrent in-flight requests with the same key return?
- Is there a lookup API by key or payment reference?
- Does the provider replay the original response or return current live resource state?

If a provider retains keys for only 24 hours, retrying with the same key on day 3 may no longer deduplicate. Systems must know this window and run status lookup/reconciliation before resending past-expiry requests.

## 8. Failure Windows When Calling External APIs

A consumer calling a payment API can encounter these cases:

| When Crash/Error Happens | Possible State | Handling |
|---|---|---|
| Before sending request | Provider has not received request | Safe to send using the same idempotency key |
| Request sent, delivery to provider uncertain | Outcome unknown | Retry with same key if provider guarantees idempotency |
| Provider succeeded, response lost | Effect occurred, client unaware | Look up by key/reference or retry with same key per provider contract |
| Success response received, crash before local DB write | Provider executed, local DB stale | Retry with same key or reconcile to sync state |
| Local state marked complete before calling provider, then crash | Local shows complete, provider never ran | Never mark complete before outcome is known; use pending state and outbox |

You cannot infer "provider did not execute" from a client-side timeout alone. A timeout only tells the client no response arrived in time. The request may have executed, still be running, or never have reached the provider.

For payments, persist intermediate states such as `PENDING`, `SUCCEEDED`, `FAILED`, or `UNKNOWN`. The `UNKNOWN` state signals that lookup/reconciliation is required before attempting any new action.

## 9. Payment Processing Pattern with Outbox and Idempotency

A workflow can be designed as follows:

1. API receives a payment request with a stable request key.
2. A database transaction records a payment intent in `PENDING` state and an outbox event `ChargeRequested`.
3. Relay publishes the event to the broker; duplicates are possible if it crashes in the publish/mark window.
4. Consumer receives the event and uses an inbox to deduplicate within the consumer database.
5. Consumer calls the payment provider using a stable idempotency key bound to the payment intent.
6. Consumer saves the provider outcome and writes a `ChargeSucceeded` or `ChargeFailed` outbox event in a local transaction.
7. Outcome event is published; the order service updates order status via an analogous inbox/dedup pattern.
8. A reconciliation job queries payments stuck in `PENDING` or `UNKNOWN` too long via the provider's lookup API.

```text
Order API
   |
   v
DB transaction: PaymentIntent(PENDING) + Outbox(ChargeRequested)
   |
   v
Outbox relay ----publish----> Broker
                                |
                                v
                         Payment consumer
                                |
                         Inbox dedup (DB)
                                |
                                v
                  Payment API + idempotency key
                                |
                                v
                     Provider result / lookup
                                |
                                v
                  DB state + result outbox event
                                |
                                v
                         Broker / Order service
```

Each system boundary uses its own safeguard: outbox for DB-to-broker dual-writes; inbox for duplicate consumer deliveries; idempotency keys for payment APIs; reconciliation for unknown outcomes or prolonged failures.

## 10. Broker Exactly-Once Has Scope Boundaries

Some brokers offer transactions or exactly-once semantics. They can coordinate consuming messages, producing output messages, and advancing offsets/positions within the broker's own boundaries.

For example, in Kafka, transactional producers can write output records and commit consumer offsets inside a single Kafka transaction. Consumers configured with `isolation.level=read_committed` see only records from committed transactions. This supports exactly-once processing for consume-transform-produce pipelines staying within properly configured Kafka boundaries.

However, if a handler also writes to an independent database or calls an HTTP payment API, the Kafka transaction does not automatically commit or roll back those external systems. If the consumer writes to the database and the Kafka transaction aborts, the message may be re-read and the database write repeated. If Kafka commits first and the database write fails, output may already be published even though the database never changed.

Extending atomicity across multiple resource managers requires a coordination protocol supported by every participant, such as distributed transactions/XA with two-phase commit. HTTP APIs, email providers, and most SaaS services do not participate in XA; 2PC also carries operational overhead, blocking risks, and coordinator dependencies. Never claim end-to-end exactly-once simply because a broker supports exactly-once internally.

## 11. Deduplication Fails If Markers Are Retained Too Briefly

Inbox or idempotency tables must retain markers long enough to cover the full window in which messages may be redelivered or replayed.

If a consumer purges inbox rows after 7 days while the broker allows replaying messages from 30 days ago, old events can be reprocessed once their deduplication markers disappear. Likewise, if a provider expires idempotency keys after one day, retrying the same key on day three may no longer be protected.

Retention periods must account for:

- Broker retention and replay/backfill capabilities.
- Maximum retry spans across producers, relays, and consumers.
- Recovery windows after outages or disaster recovery.
- External provider retention policies.
- Audit requirements and business reconciliation deadlines.

For financial workflows, payment references and transaction histories often must outlive API idempotency key windows. Once keys expire, query transaction status by reference before issuing a new command.

## 12. Idempotency Does Not Solve All Ordering and Business Problems

Idempotency protects against executing the same intent repeatedly. It does not automatically resolve two distinct events arriving out of order.

Example:

```text
OrderUpdated(version=5, status=PAID)
OrderUpdated(version=4, status=PENDING)
```

Because the two events carry different message IDs, inbox deduplication will not filter out version 4. If the older event arrives later, the consumer can overwrite the newer state. Add a sequence/version guard:

```sql
UPDATE order_projection
SET status = :status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version < :incoming_version;
```

Consumers must also define how to handle missing versions, out-of-order events, and unapplicable events. Options include buffering, retrying, re-reading source state, or flagging gaps for reconciliation.

Additionally, a message can represent an irreversible business operation. Idempotency keys must bind to the exact business intent; two valid payments for two separate purchases must carry two distinct keys even for the same order or customer.

## 13. Sagas and Compensation Without Distributed Transactions

When a workflow spans multiple services, each service typically commits its local transaction and emits an event for the next step. If a downstream step fails, the system may execute compensating actions to bring the business state back to an acceptable state.

Hotel booking example:

1. Reserve room.
2. Charge payment.
3. Confirm booking.

If charging fails after reserving the room, the system cancels the reservation. If charging succeeds yet booking confirmation fails, it refunds the payment and releases the room.

Compensation is not a physical rollback of committed transactions. It is a new forward business operation that can itself fail, need retries, and must also be idempotent. For instance, refunding twice is another bug that must be prevented using a dedicated idempotency key for the refund operation.

Sagas typically provide eventual consistency and workflow-level recovery. Temporarily, services may observe intermediate states such as `RESERVING`, `PAYMENT_PENDING`, or `COMPENSATING`. UIs and APIs should represent those states accurately rather than prematurely reporting final success.

## 14. Designing Idempotency Keys and Processing States

An internal request-tracking table can store:

```sql
CREATE TABLE idempotency_records (
    operation_key VARCHAR(150) PRIMARY KEY,
    request_hash VARCHAR(128) NOT NULL,
    status VARCHAR(20) NOT NULL,
    response_json JSON NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Basic workflow:

1. Client sends a stable key for the business intent.
2. Server creates a record with unique key and request hash.
3. If the key already exists with the same payload, return the stored result or in-progress status.
4. If the key exists with a different payload, reject to prevent key misuse.
5. Apply business mutations and store the result in the same transaction if effects live in the database.
6. For external effects, use an outbox and provider idempotency keys; store provider references and status.
7. If status is unknown, query/reconcile before issuing a new command.

When multiple requests with the same key arrive concurrently, the unique constraint is the final arbiter. The application must handle duplicate-key/concurrent-insert outcomes and re-read the existing record. A `PROCESSING` state needs a lease/timeout or recovery mechanism if a worker dies mid-flight; never leave processing records stuck forever.

## 15. Claims to Avoid

| Overbroad Claim | More Accurate Phrasing |
|---|---|
| "The broker guarantees messages are processed strictly once." | "The broker provides semantics within its supported scope; consumers may still receive redeliveries or need deduplication depending on configuration and failure windows." |
| "We use Kafka exactly-once, so payments cannot duplicate." | "Kafka transactions protect the Kafka pipeline; payment APIs still need idempotency keys and reconciliation." |
| "Outbox guarantees publishing strictly once." | "Outbox ensures events are saved atomically with DB changes and relays publish at-least-once; consumers need deduplication." |
| "Inbox makes the whole workflow exactly-once." | "Inbox protects effects inside the consumer's DB transaction; external APIs need their own idempotency mechanisms." |
| "HTTP timeout means the provider did not process it." | "A timeout leaves the outcome unknown; reuse the same idempotency key or query transaction status." |
| "Retries are safe because the request is identical." | "Retries are safe when the same intent uses a stable key, payload matching is enforced, and the target system enforces idempotency per contract." |
| "Compensation rolls everything back." | "Compensation is a new business operation that can fail and needs its own idempotency and retries." |

## 16. Verifying End-to-End Guarantees

When designing a workflow spanning multiple systems, map every write boundary and identify failure windows:

1. List databases, brokers, API providers, email services, and all other participants.
2. For each step, determine which operations commit atomically together.
3. Document where message IDs, idempotency keys, aggregate IDs, and sequences/versions are generated.
4. Trace crashes at every point: before send, after send, before ACK, after ACK, before commit, and after commit before response receipt.
5. Ensure outbox events are never lost when database commits succeed.
6. Ensure consumer inbox/dedup and business updates share the same transaction.
7. Ensure external APIs receive stable keys across all retries and verify key retention windows.
8. Design `PENDING`/`UNKNOWN` states and reconciliation for ambiguous outcomes.
9. Set dedup marker retention long enough to cover retries and replays.
10. Test duplicates, reordering, timeouts, crashes, and outage recovery.
11. Define compensation and manual operational procedures for steps that cannot auto-recover.
12. State guarantees accurately per boundary; never label an entire workflow exactly-once unless proven across every participant.

## 17. Self-Check

**A consumer commits to the database and crashes before ACKing. What might the broker do?**

The broker may redeliver the message because it never received an ACK. The inbox record committed alongside the business update lets the consumer recognize the message was already processed and skip repeating the effect.

**Does transactional outbox guarantee the broker receives only one copy of an event?**

No. The relay can publish successfully and crash before marking the outbox row sent. The next run republishes it. Outbox solves atomic DB-and-event persistence; consumers still need deduplication.

**Does an inbox prevent sending duplicate emails?**

Not if the email provider is an external system outside the inbox transaction. You need provider-side idempotency, a separate outbox, and/or appropriate reconciliation.

**Does a payment API timeout mean the payment failed?**

No. The provider may have charged the card while the response was lost. Retry with the same idempotency key per provider contract or query by payment reference before creating a new operation.

**Does Kafka exactly-once automatically protect an independent database write?**

Not automatically. Kafka transactions protect operations inside Kafka's transactional scope; independent databases need outbox/inbox, idempotency, or a supported distributed transaction mechanism.

**Why retain inbox records longer than typical retry durations?**

Messages can be replayed after outages or from broker retention. If deduplication markers were purged, old events can re-apply side effects.

**Is saga compensation the same as a database rollback?**

No. Compensation is a new business action offsetting a previously committed step. It can fail and needs its own retries and idempotency.

An exactly-once processing claim is meaningful only when stating **once at which boundary, for which effect, for how long deduplication markers are retained, and how recovery works when external systems fail to respond**. For multi-system workflows, the practical approach combines at-least-once delivery, local transactions, outbox/inbox, idempotency keys, and reconciliation. These mechanisms do not make networks fault-free; they give every failure window an observable, verifiable recovery path.
