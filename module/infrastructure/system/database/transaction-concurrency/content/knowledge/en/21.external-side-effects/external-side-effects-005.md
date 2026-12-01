# Inbox and Identifying Processed Events on the Consumer Side

In an event-driven system, a message can be delivered multiple times. A broker may redeliver a message when a consumer loses its connection before acknowledging, a consumer may crash after committing to the database but before acking, or a producer may resend the same event after a timeout. Therefore, a consumer must never assume each message arrives strictly once.

The **inbox pattern** is how a consumer records received events and coordinates that receipt marker with business changes inside the same database transaction. A unique key on the event identifier detects duplicate messages. If the event was already processed, the consumer skips applying the business changes again; if not, the consumer records the event, executes the changes, and commits everything together.

This pattern is commonly used to build an *idempotent consumer* (a consumer that can receive the same message again without repeating business effects). It fits *at-least-once* messaging systems, where redelivery is normal behavior.

Core principle:

> Recording the processed event and modifying business data must reside in the same transaction. Only ack the message after that transaction commits successfully.

If a consumer marks a message as processed before the business changes finish, an intermediate failure can cause the message to be skipped permanently. If a consumer modifies data first and records receipt in a separate transaction, redelivery can apply the business effect a second time.

## 1. Why Must Consumers Tolerate Duplicate Messages?

Many message brokers prioritize at-least-once delivery rather than guaranteeing each message is delivered strictly once under all circumstances. When a broker does not receive an acknowledgment, it cannot always tell whether the consumer finished processing, so it may redeliver.

A common sequence:

```text
1. Broker delivers event E to consumer.
2. Consumer updates database and COMMITs.
3. Consumer crashes before sending ACK.
4. Broker sees no ACK and redelivers event E.
5. Consumer runs the business logic again.
```

At step 4, the database has already persisted the effect of event E. If the consumer does not recognize already-processed events, it may deduct inventory a second time, create an extra ledger entry, or issue another payment request.

Another scenario is equally dangerous:

```text
1. Consumer marks E as processed.
2. Consumer crashes before updating the order.
3. Broker redelivers E.
4. Consumer sees the processed marker and skips it.
```

This time the business effect was never committed, yet the message is skipped. Hence, the receipt marker and business changes need the same transaction boundary.

### Duplicate Delivery Is Not Necessarily a Broker Bug

Redelivery can happen after timeouts, rebalances, connection drops, consumer restarts, or transient processing errors. Consumers should treat duplicate messages as normal cases to handle. Trying to configure a broker to "never deliver duplicates" does not replace consumer-side idempotency.

## 2. How Does the Inbox Pattern Work?

An inbox is a table in the consumer's database storing events the consumer has processed. A simple schema:

```sql
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    event_type VARCHAR(160) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    payload_hash VARCHAR(128),
    PRIMARY KEY (consumer_name, event_id)
);
```

The composite primary key `(consumer_name, event_id)` allows each consumer to record an event at most once. A single event can be processed by multiple independent consumers; for example, both `billing-projection` and `shipping-service` may need to receive the same `OrderPaid` event.

Processing flow:

```text
Broker delivers event E
       |
       v
BEGIN database transaction
       |
       v
Attempt INSERT (consumer_name, event_id) into inbox
       |
       +---- Already exists -------------------+
       |                                       |
       |                                       v
       |                               Do not reapply
       |                                       |
       +---- Insert succeeds                   |
                    |                          |
                    v                          |
          Apply business changes               |
                    |                          |
                    v                          |
                  COMMIT <---------------------+
                    |
                    v
               ACK message
```

If the transaction fails before commit, both the new inbox row and the business changes roll back. The broker receives no ACK and can redeliver. If the transaction committed but the ACK was lost, the next redelivery hits the unique key in the inbox and is identified as a duplicate.

## 3. Event Identifiers Must Be Stable

An inbox works only when the consumer can tell whether two deliveries are the same event. The producer should generate a stable `event_id` and keep that exact ID across all resends of the same event.

Example event envelope:

```json
{
  "eventId": "evt-01J8Q4M6W3X7",
  "eventType": "OrderPaid",
  "eventVersion": 1,
  "occurredAt": "2026-11-14T09:30:00Z",
  "aggregateType": "Order",
  "aggregateId": "order-5001",
  "aggregateVersion": 12,
  "correlationId": "req-8d42",
  "payload": {
    "orderId": "order-5001",
    "paymentId": "pay-720",
    "amount": "1250000",
    "currency": "VND"
  }
}
```

Each field plays a different role:

- `eventId`: unique identifier of a specific event, used for deduplication.
- `eventType`: event type name, used to select a handler.
- `eventVersion`: schema version of the envelope/payload.
- `aggregateId`: identifier of the business entity the event concerns.
- `aggregateVersion`: version sequence of aggregate changes if supplied by the producer.
- `correlationId` or trace ID: supports tracing a workflow across multiple services.
- `occurredAt`: business occurrence timestamp; this timestamp alone should not be used as the deduplication key.

Do not arbitrarily use payload contents as an event ID. Two valid events can have identical payloads yet represent two distinct actions. Conversely, the same event re-sent might be serialized with a different JSON property order while still being the same event. Identifiers should be generated by the producer and stored durably with the event.

### Uniqueness Scope of Event IDs

If the producer guarantees globally unique event IDs, `event_id` can serve in the primary key directly. If IDs are only unique within a producer, tenant, or event source, include that scope in the key:

```sql
PRIMARY KEY (consumer_name, event_source, tenant_id, event_id)
```

It is crucial that two distinct events never accidentally share the same dedup key. Using an overly narrow scope can cause a consumer to drop a valid event just because another event happened to share the same ID in a different namespace.

## 4. Writing the Inbox and Business Changes in the Same Transaction

Suppose a consumer receives `OrderPaid` and needs to mark the order as paid while recording a ledger entry.

A conceptual implementation:

```sql
BEGIN;

-- Try marking the event. Proceed only if event_id is new to this consumer.
INSERT INTO consumer_inbox (
    consumer_name, event_id, event_type,
    received_at, processed_at, payload_hash
)
VALUES (
    'billing-consumer', :eventId, 'OrderPaid',
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, :payloadHash
);

-- Apply business side effects inside the same transaction.
UPDATE orders
SET payment_status = 'PAID',
    paid_at = :occurredAt
WHERE id = :orderId
  AND payment_status = 'PENDING';

INSERT INTO payment_ledger (
    payment_id, order_id, amount, currency
)
VALUES (
    :paymentId, :orderId, :amount, :currency
);

COMMIT;
```

This SQL is an illustrative skeleton; the application must check conditions and affected row counts, handle invalid state cases, and enforce ledger constraints. If any required step fails, roll back the entire transaction.

The key point is not whether the table is named `consumer_inbox`, but the atomic relationship:

```text
Inbox record committed  <=>  Business effect committed
```

If the event was already processed, redelivery does not create a ledger entry or modify the order again.

### Handling Duplicate Inserts

A unique constraint or primary key must arbitrate two deliveries of the same event, even when they arrive concurrently. Do not rely solely on a pre-check `SELECT`:

```sql
SELECT 1
FROM consumer_inbox
WHERE consumer_name = :consumer
  AND event_id = :eventId;
```

Two transactions can both observe no existing row and proceed. The database unique key is the deciding mechanism under contention.

A PostgreSQL implementation:

```sql
INSERT INTO consumer_inbox (
    consumer_name, event_id, event_type,
    received_at, processed_at, payload_hash
)
VALUES (
    :consumer, :eventId, :eventType,
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, :payloadHash
)
ON CONFLICT (consumer_name, event_id) DO NOTHING
RETURNING event_id;
```

- One row returned: the transaction claimed a new event and may apply business effects.
- Zero rows returned: the event already has an inbox record; this is a duplicate for this consumer and business effects must not be applied again.

This uses PostgreSQL syntax. MySQL, SQL Server, Oracle, and other DBMSs have different syntax or duplicate-handling behavior. In PostgreSQL, if you run a plain `INSERT` and let a unique violation raise an error, the transaction enters an aborted state until rolled back or rolled back to a savepoint; you cannot simply catch the exception and continue using the transaction normally. Use appropriate conflict-handling syntax or separate transaction handling.

## 5. Why Must ACK Happen After COMMIT?

A consumer usually spans two independent systems: the broker and the application database. Without a fully supported distributed transaction, you cannot commit both systems as a single atomic operation.

The standard safe order is:

```text
1. Receive message.
2. BEGIN database transaction.
3. Write inbox record if event has not been processed.
4. Execute business changes.
5. COMMIT database transaction.
6. ACK message to broker.
```

Two critical failure windows:

| When failure occurs | Consequence | How does the inbox handle it? |
|---|---|---|
| Before database commit | Transaction rolls back or is incomplete; broker not ACKed. | Message is redelivered; next attempt can process from scratch. |
| After commit, before ACK | Business effect and inbox are committed; broker may redeliver. | Duplicate is detected, business effect skipped, then ACKed. |
| After ACK | Broker considers message received; database committed earlier. | No further processing needed. |

If you ACK before commit, the consumer can crash after ACK but before commit. The broker will not redeliver, while the database has no business effect: the message is lost from the application's perspective.

If you commit before ACK, redelivery is possible, yet the inbox handles it. This is the preferred choice because duplicates can be detected, whereas losing a message before saving business effects is usually much harder to recover from.

### ACKing a Duplicate Message

If the inbox indicates the event was already processed and the current transaction needs no business changes, the consumer must still ACK the current delivery. Without an ACK, the broker may keep redelivering the same message and the consumer will wastefully repeat deduplication.

If a duplicate message has a payload different from the stored payload for the same event ID, do not automatically ACK it as a normal duplicate without inspection. This could indicate producer ID reuse or a data integrity issue. Log, alert, and apply an appropriate quarantine/dead-letter policy.

## 6. Handling Concurrent Deliveries of the Same Event

Two consumer instances may receive the same event concurrently due to redelivery, rebalance, or broker configuration. Both may start transactions almost simultaneously.

```text
Consumer A: BEGIN
Consumer A: INSERT inbox (consumer-X, event-99) -> succeeds

Consumer B: BEGIN
Consumer B: INSERT inbox (consumer-X, event-99) -> waits on unique key

Consumer A: updates business data
Consumer A: COMMIT

Consumer B: resumes, conflict/DO NOTHING -> duplicate
Consumer B: skips business effect
Consumer B: finishes transaction and ACKs
```

If A rolls back instead of committing, A's inbox insert also rolls back. B can then succeed in inserting and become the consumer that processes the event. The unique constraint coordinates concurrent transactions so only one transaction claims the event at a time.

You do not need to lock the entire inbox table. The unique key on the event's scope serves as the coordination point. However, check transaction timeouts and handle deadlocks/lock timeouts if writing the inbox alongside business tables introduces complex lock ordering.

### Avoid Unnecessarily Splitting Claim and Processing into Two Transactions

If transaction A inserts a `RECEIVED` record and commits, and then transaction B or another worker updates business data later, the system needs an inbox state machine, leases, timeouts, and recovery. That is a long-running job design different from the short-transaction pattern above. Unless long-running work is needed, keeping the inbox insert and business update in the same transaction is simpler and avoids getting stuck in a "received but unprocessed" state.

## 7. Inbox and Idempotency Do Not Mean End-to-End Exactly-Once

An inbox typically produces **effectively-once** business outcomes within the scope of one database and one consumer identity: the same event ID changes transaction-coordinated data only once.

That does not mean the message is delivered by the broker only once. A message may be delivered multiple times; the consumer simply guarantees redeliveries do not repeat protected database effects.

An inbox also does not automatically protect side effects in external systems. For example:

```text
BEGIN database transaction
  insert inbox record
  update order status
  call payment provider
COMMIT
```

If the payment provider already captured funds and then the database transaction rolls back, the inbox record rolls back too. When the message is redelivered, the consumer may call the payment provider again. A database cannot roll back a successful HTTP call.

For external side effects, you need one of the appropriate approaches:

- Send a stable idempotency key to the external API if supported.
- Write a command to an outbox in the same transaction as the inbox and business update; a worker makes the external call after commit.
- Use sagas and compensating actions when workflows span multiple systems.
- Persist step-by-step state to recover when outcomes from external systems are undetermined.

Do not claim exactly-once merely because an inbox table exists. Describe the scope accurately: message delivery may repeat, database effects are deduplicated by event ID, and external side effects require dedicated idempotency or coordination mechanisms.

## 8. Combining Inbox with Transactional Outbox

The inbox handles consumer input; the outbox helps a service emit outbound events durably. A consumer may receive an event, update its database, and emit a new event. In that case, both can be used together:

```text
Source broker
    |
    v
Consumer
    |
    v
BEGIN database transaction
  INSERT inbox record
  UPDATE business tables
  INSERT new outbox event
COMMIT
    |
    v
ACK source message
    |
    v
Outbox publisher sends new event to target broker
```

Example consumer receiving `OrderPaid`, updating an order projection, and creating `InvoiceRequested`:

```sql
BEGIN;

-- Claim source event by consumer identity.
INSERT INTO consumer_inbox (
    consumer_name, event_id, event_type,
    received_at, processed_at
)
VALUES (
    'invoice-trigger', :sourceEventId, 'OrderPaid',
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
);

-- Business effect in consumer's database.
UPDATE orders
SET payment_status = 'PAID'
WHERE id = :orderId
  AND payment_status = 'PENDING';

-- Persist outbound event in the same transaction.
INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
    :newEventId, :orderId, 'InvoiceRequested', :payload,
    CURRENT_TIMESTAMP
);

COMMIT;
```

In practice, check row counts and handle cases where state already changed per business rules. The SQL above only illustrates transactional coordination. The outbox publisher may send `InvoiceRequested` multiple times if it crashes after sending and before marking sent; the downstream consumer also needs a corresponding inbox or idempotency.

Inbox and outbox solve two different directions:

| Pattern | Goal | Where is it recorded? |
|---|---|---|
| Inbox | Identify inbound events already processed | Consumer's database |
| Outbox | Ensure outbound event emission intent is saved with business changes | Producer's database |

## 9. Event Ordering and Late-Arriving Events

Deduplication only answers "has this event ID already been processed?". It does not guarantee events arrive in order.

For example, an order has two events:

```text
OrderPaid       aggregateVersion = 12
OrderCancelled  aggregateVersion = 13
```

If the broker or multiple partitions cause the consumer to receive `OrderCancelled` first and `OrderPaid` later, the inbox will treat both as new events because their IDs differ. The consumer might accidentally apply the late `OrderPaid` and revert the order status back to `PAID`.

Ways to handle this:

- Partition messages by `aggregateId` to preserve order within an aggregate if the broker supports it.
- Carry `aggregateVersion` or a sequence number in the event and check ordering on the consumer.
- Use conditional updates to accept only newer versions or valid state transitions.
- Park late/early events in a waiting/reconciliation queue if waiting on prior events is needed.
- Design handlers so certain events can apply independently or commute if business rules allow.

Example projection with a `last_event_version` column:

```sql
UPDATE order_projection
SET status = :newStatus,
    last_event_version = :eventVersion
WHERE order_id = :orderId
  AND last_event_version = :eventVersion - 1;
```

If the update matches `0` rows, the event may have arrived too early, too late, as a version duplicate, or before the aggregate existed. The application must classify and handle each case rather than treating all of them as duplicates.

Not all event sources provide contiguous versions. If only timestamps are available, do not rely on timestamps as absolute ordering when multiple producers exist or clocks can skew. You need a source-issued sequence or explicit ordering rules.

## 10. Same Event ID, Different Payload

An event ID is expected to be an immutable identifier. If a consumer stored `event_id = E1` with payload hash `H1`, and later receives `E1` again with payload hash `H2`, there are two possibilities:

- The producer reused an event ID for different content.
- An intermediary layer or serialization pipeline altered the payload outside the contract.

This is not a normal duplicate. If the consumer merely checks the key and skips, data corruption may be hidden.

You can store `payload_hash`, `event_type`, `event_source`, and schema version in the inbox. When the event ID already exists:

1. Compare the hash and metadata against the stored record.
2. If they match, treat as a normal duplicate.
3. If they differ, emit alert metrics/logs and route the event to investigation or a dead-letter workflow.
4. Do not apply the new payload under the same event ID.

The hash must be computed from a canonical form or byte representation agreed upon by producer and consumer. Hashing raw JSON can differ merely due to key ordering or whitespace even when payload meaning is unchanged. If you only need to detect ID reuse, canonical serialization or a producer-supplied checksum may be more appropriate.

## 11. Inbox States for Long-Running Processing

The short-transaction pattern typically only needs an inbox row inserted and committed alongside business effects. However, some consumers must perform long-running work, such as downloading large files, calling external services, or running multi-minute pipelines. You should not hold a database transaction open throughout that time.

When long-running processing is needed, the inbox can have its own state machine:

```text
RECEIVED -> PROCESSING -> PROCESSED
                 |
                 +----> RETRY_WAIT
                 |
                 +----> FAILED / DEAD_LETTER
```

Illustrative schema:

```sql
CREATE TABLE consumer_inbox_jobs (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(160) NOT NULL,
    status VARCHAR(20) NOT NULL,
    received_at TIMESTAMP NOT NULL,
    lease_owner VARCHAR(120),
    lease_until TIMESTAMP,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    processed_at TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

A worker claims a job via a conditional update or locking read, sets `lease_owner` and `lease_until`, and commits the `PROCESSING` state. Long-running work happens outside the transaction. Upon completion, the worker opens a new transaction to save results and transition to `PROCESSED`.

This design also needs to handle:

- Worker dies while `PROCESSING`: the lease expires so another worker can reclaim it.
- Two workers claim simultaneously: state/lease conditions and unique keys must prevent duplicate claims.
- Stale worker resumes after lease expiration: fencing tokens or versions are needed to stop the stale worker from overwriting the newer worker's result.
- External side effects executed before worker crash: idempotency keys are required on the receiving system.
- Too many retries: attempt limits, backoff, deadlines, and a dead-letter policy are required.

A leased inbox is a durable job queue on the consumer side; it is more complex than a dedup record in a short transaction. Only introduce `PROCESSING` when you genuinely need multi-transaction execution or long-running work.

## 12. Poison Messages and Dead-Letter Queues

A message may fail every time due to a malformed schema, missing required data, unrecoverable rule violations, or handler bugs. If the consumer rolls back and asks the broker to redeliver infinitely, the same message can consume resources and block progress for other messages.

That is a **poison message**. A handling policy typically includes:

1. Classifying transient errors versus non-retryable errors.
2. Limiting attempts or redelivery counts.
3. Backing off between attempts for transient errors.
4. After the threshold, moving the message to a dead-letter queue (DLQ) or quarantine state.
5. Recording the reason, exception, event ID, schema version, and correlation ID for investigation.
6. Allowing data/handler fixes followed by controlled replay.

An inbox does not mean every message must be marked processed. If a payload is invalid and no business effect occurred, you can record a separate error state or let the broker/DLQ manage it. Deciding whether to ack, nack, reject, or route to DLQ depends on the broker and operational policy.

When replaying a message from a DLQ, keep the same event ID if it is the same event. If the inbox already marked the event `PROCESSED`, replaying with the same ID will be skipped. If intentional reprocessing is required, you must have an explicitly designed replay procedure: e.g., clearing/re-marking the record under strict control, using a new consumer namespace to rebuild a projection, or emitting a new corrective event. Never arbitrarily change the event ID just to bypass deduplication, as doing so can unintentionally duplicate effects.

## 13. Inbox Record Retention and Replay

Inbox records are anti-duplication data. Deleting them too soon can allow an old message to be replayed and reapply business effects.

Retention duration should be based on:

- How long the broker can redeliver messages.
- How long messages are retained in a DLQ.
- Operational replay or backfill windows.
- Whether producers might resend old events.
- Impact if an old event is reapplied.
- Table size and partitioning/archiving strategy.

If messages can be replayed after six months while the inbox retains only thirty days, deduplication no longer protects after day thirty. For financial or non-repeatable effects, retain idempotency records longer or enforce a durable business key in domain/ledger tables.

You can partition the inbox by time and archive old records, provided deduplication queries still check the full window of events that might return. If records are moved to an archive that the processing path does not consult, protection is no longer complete.

### Replaying Projections vs. Replaying Side Effects

A consumer building a read model can be rebuilt from an event log using a new consumer identity or a new projection generation. However, a consumer that disburses money, sends emails, or creates shipments must not replay its entire history as if every event were new.

Separate consumer identities by purpose and generation. If you need to rebuild a projection, create a new namespace/generation and write only to the new projection. If you need to re-run side effects, use compensating business workflows or dedicated commands with idempotency—do not arbitrarily delete inbox markers.

## 14. Inbox and Consumer Identity

The dedup key usually needs to include consumer identity because each consumer has distinct business responsibilities. For example:

```text
consumer = billing-projection, event = evt-100 -> processed
consumer = shipping-service, event = evt-100 -> not yet processed
```

Two consumers must not share a single receipt marker if both need to apply their own effects. Conversely, if a service runs multiple instances sharing one subscription/consumer group, they should share the same `consumer_name` so the database deduplicates across instances.

If you change consumer logic and want intentional replay, decide whether to keep the same identity or bump the generation. For example, `billing-projection-v2` can build a new projection, but if a consumer triggers external side effects, a new generation could re-run old side effects. Identity should reflect the boundary of business effects, not merely a class name or pod name.

## 15. Inbox in Java and Spring

A common organization is having the service handle the database transaction while the listener ACKs only after the service finishes the transaction.

Conceptual example:

```java
@Service
public class OrderPaidHandler {
    private final InboxRepository inbox;
    private final OrderRepository orders;
    private final LedgerRepository ledger;

    @Transactional
    public HandleResult handle(OrderPaid event) {
        boolean claimed = inbox.insertIfAbsent(
            "billing-consumer",
            event.eventId(),
            event.eventType(),
            event.payloadHash()
        );

        if (!claimed) {
            return HandleResult.duplicate();
        }

        int changed = orders.markPaidIfPending(
            event.orderId(), event.occurredAt()
        );

        if (changed != 1) {
            throw new InvalidOrderTransitionException(event.orderId());
        }

        ledger.recordPayment(event);
        return HandleResult.processed();
    }
}
```

Listener ACKs after the service call returns:

```java
public void onMessage(Message message, Acknowledgment ack) {
    OrderPaid event = decoder.decode(message);

    handler.handle(event); // Proxy commits transaction before returning.

    ack.acknowledge();
}
```

This illustrates ordering, not a complete broker configuration. Ensure the `handler.handle` call passes through the Spring transaction proxy; with self-invocation or misconfigured transactions, the commit may not happen at the expected boundary. If the listener container manages acknowledgments or transactions itself, configure it not to ACK before the database transaction completes.

### Duplicates Are Not Processing Errors

`HandleResult.duplicate()` is a normal outcome. The listener still ACKs the current message after confirming an inbox record was committed from a previous processing run. Do not throw an exception solely for a duplicate, or the broker may keep redelivering a message that was already completed.

### Ensure `insertIfAbsent` Is Atomic

`inbox.insertIfAbsent` must rely on a unique constraint and an atomic conflict-handling statement. Do not implement it as `SELECT` followed by `INSERT` without a constraint. If a duplicate insert raises an exception, handle the transaction according to your database's semantics; for instance, PostgreSQL requires `ON CONFLICT DO NOTHING` or rolling back the transaction/savepoint before continuing.

## 16. Common Design Mistakes

- **ACK before commit:** a consumer crash can stop the broker from redelivering even though the business effect was never saved.
- **Writing inbox and business data in two transactions:** can leave a processed marker without an effect, or an effect without a dedup marker.
- **Checking the inbox with a plain SELECT:** two concurrent consumers can both observe the event missing. Use a unique constraint and atomic insert-if-absent.
- **Using timestamps or payloads as event IDs:** can accidentally merge two distinct events or fail to recognize the same event under different serialization.
- **Sharing one inbox identity across independent consumers:** the second consumer may be skipped even though it has not applied its own effect.
- **Not checking payloads when event IDs match:** producer ID reuse can be masked.
- **Assuming the inbox protects external HTTP calls:** a database transaction cannot roll back effects in another service. Use idempotency keys, outbox, or sagas.
- **Confusing deduplication with ordering:** newer events can arrive before older ones; aggregate versions or ordering mechanisms are needed.
- **Deleting inbox records too early:** older replays can reapply business effects.
- **Replaying by changing the event ID:** can turn the same intent into a brand-new event and repeat side effects.
- **Marking `PROCESSED` before finishing long-running work:** a crash can lose work. For long-running work, use a state machine, leases, and fencing tokens.
- **Retrying poison messages indefinitely:** a permanently failing message can occupy the consumer. Use retry limits and DLQs.

## 17. How to Design an Idempotent Consumer

When building a new consumer, determine:

1. Who generates the event ID, and is it stable across all redeliveries?
2. Within what scope is the event ID unique: system-wide, per producer, per tenant, or per aggregate?
3. Which consumer identity represents the business effect to deduplicate?
4. Which inbox record and database changes must commit together?
5. Which unique constraint backs the insert-if-absent statement?
6. When does the consumer ACK relative to commit?
7. If commit succeeds but ACK fails, how is redelivery handled?
8. If the event ID matches but the payload differs, how does the system alert and quarantine?
9. Which aggregate version or sequence detects out-of-order events?
10. Which idempotency key, outbox, or saga protects out-of-database side effects?
11. How long are inbox records retained relative to redelivery and replay windows?
12. What workflow handles retrying, dead-lettering, and replaying poison messages?
13. For long-running work, how are leases, timeouts, fencing tokens, and recovery managed?
14. Which metrics track duplicate rate, processing failures, redeliveries, and DLQ?

A reliable consumer must be able to receive the same event again without duplicating already committed business effects, while never marking completion when effects have not been persisted. The inbox, unique constraints, transaction boundaries, and ACK ordering work together to achieve that goal.

## 18. Conclusion

The inbox pattern enables consumers to identify already processed events using a durable record, typically uniquely keyed by consumer identity and event ID. When receiving a new event, the consumer writes the inbox record, applies business changes, and commits in the same transaction. Only after commit does it ACK the broker. If the ACK is lost, the event may be redelivered, yet the unique constraint identifies the duplicate and prevents repeating database effects.

An inbox does not turn a broker into an end-to-end exactly-once delivery system. It provides safe idempotent processing within the scope of data protected by the same transaction. External side effects require separate idempotency or outbox/saga coordination; event ordering requires sequences/versions; failing messages require bounded retries and DLQs; and inbox records must be retained long enough to cover replay windows. Designing these boundaries properly helps consumers withstand redeliveries, crashes, and concurrent processing while keeping business state consistent.
