# Recording Events Alongside Business Data with Transactional Outbox

A service often needs to update a database and notify another system at the same time. For example, when confirming an order, an application updates `orders.status` to `CONFIRMED` and publishes an `OrderConfirmed` event to a message broker so inventory, billing, or notification services can continue processing.

These two operations usually involve two independent resources: a database and a broker. A database's ACID transaction does not automatically cover the publish call. If the application commits the database first and then crashes before publishing, the data has changed while the event is lost. If it publishes first and the database rolls back, consumers may receive an event describing a change that was never committed.

**Transactional outbox** closes this gap by writing both the business data and an event record in the same database transaction. A separate relay reads the outbox after commit and delivers the event to the broker. If the transaction rolls back, neither the business change nor the event exists; if the transaction commits, the event is durably persisted so the relay can send it afterward.

An outbox typically provides at-least-once event delivery. The relay can publish successfully and then crash before marking the record as sent, so duplicates can still occur. Consumers need idempotency or an inbox to protect business effects. The outbox solves atomicity between database writes and persisting publish intent; it does not create a distributed transaction spanning every system.

## 1. The Dual-Write Problem

Suppose an order confirmation API needs to perform:

1. Update the order status in the database.
2. Publish `OrderConfirmed` to the broker.

If the two operations are not part of a single distributed transaction, the application must pick an order. Both orderings have a failure window.

### Database Commit First, Publish After

```text
BEGIN
  UPDATE orders SET status = 'CONFIRMED'
COMMIT
        |
        v
Application crashes before publishing
        |
        v
Database is CONFIRMED, but there is no event
```

The source system considers the order confirmed, while dependent services receive no notification. Without a recovery mechanism, state across services diverges permanently.

### Publish First, Database Commit After

```text
Publish OrderConfirmed succeeds
        |
        v
Application crashes or database rolls back
        |
        v
Consumer receives event, yet order is not CONFIRMED
```

Consumers might send notifications, reserve stock, or issue invoices based on an event that does not correspond to committed state. If the application retries, the event could also be sent multiple times.

### Why `try/catch` Does Not Solve It

`try/catch` only handles errors where the process remains alive and aware. It cannot run compensation when a machine shuts down abruptly, loses power, gets killed, or drops a connection after the target system has already received the data. Retries also do not eliminate the time gap between the two operations.

To ensure the business change and the intent to emit an event coexist or vanish together, both must be written in a single transaction managed by the same database. That is the role of the outbox.

## 2. Transactional Outbox Structure

The outbox is a table located in the same database as the business data. Each outbox row represents an event that the service must emit after the transaction commits.

Example schema in MySQL-like syntax:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE outbox_events (
    event_id CHAR(36) NOT NULL,
    aggregate_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    aggregate_version BIGINT NULL,
    event_type VARCHAR(150) NOT NULL,
    schema_version INT NOT NULL,
    payload JSON NOT NULL,
    occurred_at TIMESTAMP(6) NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    published_at TIMESTAMP(6) NULL,
    attempts INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMP(6) NULL,
    last_error TEXT NULL,
    PRIMARY KEY (event_id),
    KEY ix_outbox_pending (published_at, next_attempt_at, created_at)
) ENGINE = InnoDB;
```

Field meanings:

| Field | Purpose |
|---|---|
| `event_id` | Unique, stable identifier of the event; used by consumers for deduplication. |
| `aggregate_type`, `aggregate_id` | Identifies the business entity emitting the event, e.g., `Order` and `42`. |
| `aggregate_version` | Version or sequence of the aggregate, useful for detecting out-of-order events. |
| `event_type` | Event type name, e.g., `OrderConfirmed`. |
| `schema_version` | Payload structure version so consumers know how to decode it. |
| `payload` | Event body containing enough information for consumers to process or reference needed data. |
| `occurred_at` | Business timestamp when the event occurred according to the producer. |
| `published_at` | Timestamp when the relay recorded a successful publish per application protocol. |
| `attempts`, `next_attempt_at`, `last_error` | Supports retries and observing publish errors. |

Production schemas may include `status`, `lease_until`, `locked_by`, `partition_key`, or a separate table for relay state. Choose a structure matching the database, throughput, claiming mechanism, and operational requirements. Indexes must support querying unsent events; avoid letting the relay scan the entire table every cycle.

In PostgreSQL, the JSON type is typically `JSONB`, timestamps may use `TIMESTAMPTZ`, and index/claim syntax differs slightly. Do not copy a MySQL schema verbatim into PostgreSQL without adapting data types and defaults appropriately.

## 3. Writing Business Data and Events in the Same Transaction

The application performs the business change, then inserts the event into the outbox before committing:

```sql
BEGIN;

UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE id = 42
  AND status = 'PENDING';

INSERT INTO outbox_events (
    event_id,
    aggregate_type,
    aggregate_id,
    aggregate_version,
    event_type,
    schema_version,
    payload,
    occurred_at
)
VALUES (
    'a8c6e4b4-4b12-4f8a-8c17-7c8b2d90e042',
    'Order',
    '42',
    3,
    'OrderConfirmed',
    1,
    '{"orderId":42,"status":"CONFIRMED"}',
    CURRENT_TIMESTAMP(6)
);

COMMIT;
```

The example above illustrates the structure. In actual code, only insert into the outbox if the `UPDATE` affected the expected number of rows. If the order is no longer in `PENDING` state, the application must not emit `OrderConfirmed` as though the confirmation occurred.

If any operation inside the transaction fails, the transaction rolls back and neither change is committed. If the commit succeeds, the outbox record persists durably alongside the order state. The relay can stop and restart and still find the event to dispatch.

The crucial point is **never publish directly to the broker inside the database transaction and treat publishing as part of the commit**. A publish call does not automatically roll back when the database rolls back, and a database commit cannot confirm the broker received the message. The transaction only writes the outbox row; the relay handles external communication after commit.

## 4. Generating Events Accurate to the Committed Change

An outbox event must describe a change that was actually accepted. The application must determine:

- Did the update statement affect the expected row(s)?
- Did a genuine state change occur, or did the request merely repeat an existing state?
- Should the event reflect data before or after the change?
- Is the event a business event (`OrderConfirmed`) or merely a technical notification (`OrderRowUpdated`)?
- Should the payload contain a required snapshot or only an ID for the consumer to read back the data?

### Events Driven by Business Outcome

If the `UPDATE` returns 0 rows, do not insert a success event. The application must determine whether the order does not exist, was already confirmed, or is no longer in a valid state.

```java
int updated = updateOrderStatus(connection, orderId);

if (updated != 1) {
    throw new OrderStateConflictException(orderId);
}

insertOutboxEvent(connection, event);
connection.commit();
```

Both methods must use the same connection and the same transaction. If `insertOutboxEvent` fails, the order change must also roll back.

### Snapshot Payload or ID Reference?

There are two common approaches:

| Approach | Pros | Drawbacks |
|---|---|---|
| Event contains required data snapshot | Consumers process data as of event emission time; fewer callbacks to producer | Larger payload; requires schema versioning and sensitive data management |
| Event contains only aggregate ID | Small payload; consumer can fetch current state | Consumer may observe state newer than the event; data may have been deleted or modified |

If consumers need the exact state at the time of `OrderConfirmed`, a snapshot is usually clearer. If the event is merely a signal saying "the order changed, re-sync," an ID may fit. Do not emit an ID-only event and assume consumers will read the exact historical state of the event.

## 5. Event Relay: Delivering the Outbox to the Broker

A relay is a background process that reads unpublished events, sends them to the broker, and updates their status. There are two main implementation approaches:

1. **Polling publisher:** periodically queries the outbox table and publishes pending rows.
2. **Transaction-log tailing / CDC:** reads committed changes from the transaction log such as MySQL binlog or PostgreSQL WAL and forwards outbox records to the broker.

Both approaches rely on the principle that an event is only considered valid after the database transaction commits.

### Polling Publisher

Polling is easy to implement and does not require reading transaction logs. The relay can run a query to find unsent events, claim a batch, and publish them. Avoid letting multiple relays claim the same row or holding database locks while waiting on the broker.

A claim-with-lease model:

1. Open a short transaction.
2. Select a batch of unsent events not claimed by another worker, using `FOR UPDATE SKIP LOCKED` if the database supports it.
3. Mark those rows as `IN_PROGRESS`, setting `locked_by` and `lease_until`.
4. Commit the claim transaction.
5. Publish each event outside the database transaction.
6. When the broker confirms the publish, open another short transaction and mark the event `PUBLISHED`/`published_at`.
7. If publishing fails, increment attempts and set `next_attempt_at` with backoff; if the lease expires, another worker can reclaim it.

Pseudocode:

```text
repeat:
    BEGIN
      rows = SELECT pending outbox rows
             FOR UPDATE SKIP LOCKED
             LIMIT batch_size
      UPDATE rows SET status='IN_PROGRESS', lease_until=...
    COMMIT

    for row in rows:
        try:
            broker.publish(row.event_id, row.payload)
            wait for broker confirmation
            BEGIN
              UPDATE outbox SET status='PUBLISHED', published_at=now()
              WHERE event_id=row.event_id
            COMMIT
        catch transient_error:
            schedule retry with backoff
```

`SKIP LOCKED` lets multiple workers grab distinct batches without waiting on each other over the same rows. It does not guarantee global ordering on its own; multiple workers may publish a later event before an earlier one.

### Why Is a Lease Needed?

If a relay marks a row `IN_PROGRESS` and then the process is killed, that row can stay stuck forever without a lease. `lease_until` allows the system to reclaim expired claims. A worker must update status with a condition verifying it still holds the lease to prevent a stale worker from overwriting a newer worker's state.

Example:

```sql
UPDATE outbox_events
SET status = 'PUBLISHED',
    published_at = CURRENT_TIMESTAMP(6)
WHERE event_id = :event_id
  AND status = 'IN_PROGRESS'
  AND locked_by = :worker_id;
```

If the lease expired and the event was claimed by another worker, the stale worker's update matches no rows. Even so, the stale worker may have already published the event earlier; consumers still need to deduplicate.

### CDC / Transaction-Log Tailing

With CDC, a connector reads the transaction log to detect committed outbox rows and turns them into messages. This reduces continuous polling queries and can preserve ordering along the log/partition as supported by the tool.

CDC has its own operational requirements:

- The connector must track the offset/position of the binlog or WAL.
- Transaction logs must be retained long enough for the connector to recover after downtime.
- Schema changes to the outbox table and payload must remain compatible with the connector.
- The connector can replay records after a restart if the offset was not committed; consumers should still be idempotent.
- You must monitor lag, slot/offset, log disk usage, and connector health.

CDC does not turn the database and broker into a single atomic transaction. A connector can replay records if it crashes between publishing and saving its offset. Always check the exact semantics of your specific connector before claiming exactly-once delivery guarantees.

## 6. Why Can an Outbox Still Send Duplicates?

Suppose a relay uses polling and executes:

```text
1. Read event E from outbox
2. Publish E to broker
3. Broker acknowledges receipt of E
4. Relay crashes before marking E as PUBLISHED
```

When the relay restarts, `E` still has an unpublished status. The relay sends `E` again. The broker may hold two message copies with the same `event_id`.

```text
Database                    Relay                       Broker
--------                    -----                       ------
Outbox E pending
                            read E
                            publish E ---------------> E received
                            <------------------------- ACK
                            CRASH before marking

Outbox E still pending
                            read E again
                            publish E ---------------> second copy of E
```

This is an intentional trade-off. If the relay marked `PUBLISHED` before sending, crashing between marking and publishing would lose the event. Publishing first and then marking accepts the possibility of duplicates to prevent losing events in that window.

Consequently, an outbox usually produces **at-least-once publication** as the relay retries until confirmed successful. Consumers must handle receiving the same event ID multiple times while applying the business effect only once within the consumer database.

## 7. Idempotent Consumers and the Inbox Pattern

A consumer should store processed `event_id` values in the same transaction as its data changes:

```sql
CREATE TABLE inbox_messages (
    consumer_name VARCHAR(100) NOT NULL,
    event_id CHAR(36) NOT NULL,
    processed_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
    PRIMARY KEY (consumer_name, event_id)
);
```

Processing flow:

```text
Receive event E
    |
    v
BEGIN consumer database transaction
    |
    v
INSERT inbox(consumer, event_id)
    |
    +-- duplicate key --> skip already processed effect
    |
    +-- insert succeeds --> apply business changes
                               |
                               v
                             COMMIT
                               |
                               v
                             ACK broker
```

If the consumer crashes after commit but before ACK, the broker redelivers the event. Since the inbox row already exists, the consumer skips the duplicate effect and ACKs. If it crashes before commit, both the inbox row and business changes roll back; the event is redelivered and processed cleanly from scratch.

An inbox only protects changes inside that same consumer database transaction. If the consumer also calls an email or payment API, it needs an idempotency key in the external system or a new outbox to forward the side effect.

## 8. Event Ordering and Multiple Relays

An outbox ensures events are saved in transaction order, but publication order can differ from commit order if relays run concurrently, claim batches, or retry older events.

Example for the same aggregate `Order 42`:

```text
Order version 4: OrderConfirmed
Order version 5: OrderShipped
```

If event version 5 is published before version 4, a consumer might receive the shipped state before the confirmed state. How to handle this depends on the event type and business contract.

Common measures:

- Store a monotonically increasing `aggregate_version` or sequence within the same transaction as the business change.
- Use a broker partition key based on `aggregate_id` so events for the same aggregate land in the same partition.
- Publish the next event for an aggregate only after the previous one is confirmed, if strict ordering is required.
- Have consumers check versions and detect stale events, duplicates, or sequence gaps.
- If events are state snapshots, consumers can apply only versions greater than the current version; if events are deltas, gaps must be handled before proceeding.

`created_at` is insufficient to guarantee order. Multiple events can share identical timestamps, application clocks can skew, and multiple workers can publish concurrently. A per-aggregate sequence assigned inside the transaction is usually a much clearer marker.

## 9. Event Schemas and Compatibility

An event is a contract between producer and consumer. When payloads evolve, older consumers may still be running or the broker may retain messages for a long time before processing.

You should store:

- A stable `event_type`, independent of internal Java class names.
- A `schema_version` or schema identifier.
- A unique `event_id`.
- `aggregate_id` and sequence/version when ordering is needed.
- Business timestamp and relevant correlation/causation metadata.
- A well-typed payload without unnecessary sensitive data.

Prefer backward-compatible changes such as adding optional fields with defaults. When removing or changing the meaning of fields, plan a versioning strategy and deploy consumers/producers in the proper order. Do not blindly serialize an arbitrary Java object and treat its class layout as a permanent contract.

## 10. Java/Spring: Writing to the Outbox in a Business Transaction

A Spring service can persist an entity and an outbox event in the same transaction:

```java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final OutboxRepository outbox;
    private final EventSerializer serializer;

    @Transactional
    public void confirm(long orderId) {
        Order order = orders.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();

        OutboxEvent event = new OutboxEvent(
            UUID.randomUUID(),
            "Order",
            Long.toString(order.getId()),
            order.getVersion() + 1,
            "OrderConfirmed",
            1,
            serializer.serialize(new OrderConfirmed(order.getId()))
        );

        outbox.save(event);
    }
}
```

The example assumes `order.confirm()` mutates the entity and the repositories share the same transaction manager/database. Determine when JPA increments `@Version` (typically at flush) before assigning `aggregate_version`; you can use a dedicated business sequence or an explicit flush to obtain the accurate version. Do not rely on a stale version value in the persistence context.

Do not call `broker.send()` as an operation treated as atomic with the `@Transactional` database work. Sending to the broker belongs to the relay running after commit.

### Polling Relay in Java

A relay can be structured as:

```java
public void publishBatch() {
    List<OutboxEvent> claimed = claimService.claimBatch(100);

    for (OutboxEvent event : claimed) {
        try {
            broker.publish(event.eventId(), event.payload());
            broker.awaitConfirmation(event.eventId());
            claimService.markPublished(event.eventId());
        } catch (TransientPublishException ex) {
            claimService.scheduleRetry(event.eventId(), ex);
        }
    }
}
```

`claimBatch`, `markPublished`, and `scheduleRetry` execute in separate short database transactions. `broker.publish` and awaiting confirmation occur outside the claim transaction. If the relay crashes after confirmation but before `markPublished`, the event may be re-sent; `eventId` must remain unchanged so consumers can deduplicate.

In Spring, you can separate the claim/mark methods into dedicated transactional beans so proxies manage transaction boundaries cleanly. Do not wrap the entire publish loop in a single `@Transactional` if the broker may be slow or lose connectivity.

## 11. Safely Claiming Events Across Multiple Workers

If multiple relay instances run concurrently, they must partition events without processing the same row at the same time. One approach is `FOR UPDATE SKIP LOCKED` combined with a lease. Conceptual example with MySQL 8.0:

```sql
START TRANSACTION;

SELECT event_id
FROM outbox_events
WHERE status = 'PENDING'
  AND (next_attempt_at IS NULL OR next_attempt_at <= NOW(6))
ORDER BY created_at, event_id
LIMIT 100
FOR UPDATE SKIP LOCKED;

UPDATE outbox_events
SET status = 'IN_PROGRESS',
    locked_by = 'relay-3',
    lease_until = NOW(6) + INTERVAL 30 SECOND,
    attempts = attempts + 1
WHERE event_id IN (...);

COMMIT;
```

This example requires adding `status`, `locked_by`, and `lease_until` columns to the schema. In real code, the ID list must be safely parameter-bound; never concatenate SQL strings from external data.

After committing the claim, the relay publishes. On success, it marks `PUBLISHED` conditioned on `locked_by` still matching the current worker. On failure, it resets to `PENDING`, updates `next_attempt_at` and `last_error`, or transitions to an attention-required state after exceeding limits.

The lease must be longer than the expected processing time or renewed as needed. If the lease is too short, a second worker can claim the event while the first worker is still publishing. If the lease is too long, an event stays stuck for a long time after a worker dies. Regardless of lease duration, duplicates can still occur in the window where the broker received the message before the database was marked.

PostgreSQL also supports `FOR UPDATE SKIP LOCKED`, though timestamp types, interval syntax, `UPDATE ... RETURNING`, and claim structuring may differ. Implement according to your specific database.

## 12. Retrying Publishes and Handling Poison Events

Not every publish error is transient. Broker disconnections or timeouts can recover; invalid payloads or unsupported schemas may fail repeatedly.

A typical retry strategy includes:

1. Increment `attempts`.
2. Store a concise error code/message in `last_error`, avoiding sensitive data.
3. Set `next_attempt_at` using exponential backoff with jitter.
4. After a configured threshold, transition the event to `FAILED`/dead-letter state and alert operations.
5. Allow operators to fix the root cause and replay the event using the same `event_id`, or emit a new event under a controlled policy.

Do not delete an event simply because it has been retried many times. A failing event may represent a committed business change; dropping it leaves dependent services permanently uninformed. You need explicit states, alerting, and a recovery procedure.

If the broker confirms a publish but the response is lost, the relay does not know whether the broker received it. The safe approach is to retry with the same `event_id`, accept potential duplicates, and let consumers deduplicate. Never generate a new event ID when retrying publication of the same outbox row.

## 13. Cleaning Up the Outbox and Retaining History

An outbox grows continuously without a retention policy. However, deleting events too early can destroy auditability, replay capability, or debugging evidence.

Options include:

- Retain published events for a fixed period, then delete in batches.
- Move older events to an archive table or object storage.
- Use time-based partitioning to manage large data lifecycles.
- Keep failed or unpublished events until resolved, excluding them from routine cleanup.

Cleanup must filter strictly for published events past retention. Delete in small batches to avoid large transactions, long locks, and I/O spikes. If historical replay is required, retain payloads and schemas long enough or keep a reliable source for regenerating events.

Outbox retention, broker retention, and consumer inbox retention are interconnected. If a consumer can replay 30-day-old messages while the inbox only keeps 7 days, an old event can reapply its effect after the dedup record was purged. Retention policies must be designed end-to-end across the workflow.

## 14. Observing and Operating the Outbox

Useful metrics:

- Count of events pending publication.
- Age of the oldest pending event (`now - created_at`).
- Count of `IN_PROGRESS` events and expired leases.
- Publish throughput, success rate, and retry rate.
- Count of events in failed/dead-letter state.
- Latency from `occurred_at`/`created_at` to `published_at`.
- CDC lag or binlog/WAL position lag if using CDC.
- Count of duplicate events detected by consumers.

Queue length alone is insufficient to judge health. An outbox with 10 events where the oldest has waited 2 hours can be far more severe than 10,000 events created in the last few seconds while the relay is draining normally.

Logs should include `event_id`, `aggregate_id`, `event_type`, worker/relay ID, attempt number, broker destination, and correlation ID. Avoid logging sensitive payloads or tokens.

Alerts should align with business SLAs—for instance, `OrderConfirmed` must reach the inventory service within 1 minute. Choose thresholds based on real requirements rather than arbitrary row counts.

## 15. Outbox Alone Does Not Solve Ordering or End-to-End Consistency

An outbox records events in transaction commit order, yet multiple relays or broker partitions can cause events to arrive out of order. If a consumer only needs the latest state, it can apply higher-version events and ignore older ones. If events are deltas, such as `InventoryDecreasedBy(3)`, skipping or reordering can corrupt results.

Consumers must understand the event type:

- **State snapshot:** contains enough state or version to apply the latest state; can use `incoming_version > current_version`.
- **Delta/event fact:** describes an event that must be applied in strict order; requires sequence numbers, partition keys, or gap detection.

An outbox also does not guarantee consumer processing succeeds. It only guarantees the producer persisted the publish intent in the same transaction. Consumers can still fail and still need retries, an inbox, dead-letter handling, and reconciliation.

## 16. When to Consider CDC, Broker Transactions, or Distributed Transactions?

| Approach | Suitable when | Limitations to understand |
|---|---|---|
| Polling outbox | Want simple implementation controlled with tables and SQL | Creates polling load; needs claim/lease and cleanup |
| CDC from binlog/WAL | High throughput, want near-real-time detection of committed rows | Requires operating connectors, offsets, log retention, and schema evolution |
| Broker transactions | Need atomicity across consume/produce/offset within broker scope | Does not cover independent databases or HTTP APIs |
| XA/two-phase commit | All participants support the same protocol and cross-system atomicity is truly required | Coordinator, blocking, operational complexity, and uneven support |
| Saga | Multi-service workflows with local transactions and compensating actions | Eventual consistency; compensation can fail and requires idempotency |

There is no single right choice for every system. Outbox is a popular choice when the database is the source of truth and events must be emitted reliably after commit.

## 17. Testing Failure Windows

An outbox implementation should be tested by simulating crashes at different points:

1. Crash before the producer transaction commits: no business change and no outbox row.
2. Outbox insert fails: the business transaction rolls back.
3. Crash after commit but before the relay reads: the event remains in the outbox and will be relayed later.
4. Relay claims an event and crashes before publishing: the lease expires and the event is reclaimed.
5. Broker receives the event, but the relay crashes before marking published: the event may be republished; the consumer deduplicates.
6. Consumer commits the database and crashes before ACK: the broker redelivers; the inbox prevents duplicate effects in the consumer database.
7. Consumer crashes before commit: both inbox and business changes roll back; the message is reprocessed.
8. Broker or consumer experiences prolonged downtime: outbox backlog grows, and alerts and recovery must work.
9. Malformed schema or poison message: the event is not silently deleted and follows a defined handling workflow.
10. Two events for the same aggregate arrive out of order: the consumer detects version/gap and applies the right policy.

Tests must verify the final state of the source database, broker, consumer database, and external systems. Merely seeing a "publish success" log does not prove the entire workflow completed.

## 18. Transactional Outbox Implementation Checklist

1. Identify which business changes must emit events and which consumers depend on them.
2. Design event ID, aggregate ID, sequence/version, type, and schema version.
3. Create the outbox table along with indexes supporting pending queries.
4. In the business service, update domain data and insert the outbox row using the same connection/transaction.
5. Emit events only when the business change succeeds and meets preconditions.
6. Choose a polling relay or CDC based on throughput, latency, and operational capability.
7. For polling, implement safe claiming, leases, publish confirmation, and retry state.
8. Keep the event ID stable across every republish attempt.
9. Implement inbox/idempotency on consumers; commit dedup markers alongside business changes.
10. Define event ordering and how consumers handle duplicates, reordering, or gaps.
11. Configure retry/backoff, dead-letter handling, retention, and cleanup.
12. Monitor backlog, pending event age, publish latency, retries, and CDC lag.
13. Test crashes at every failure window before production deployment.

## 19. Self-Check

**Why can writing to the database and then publishing directly lose events?**

The application can crash after the database commits but before the broker receives the event. The database has no durable record indicating it needs to be republished.

**What does a transactional outbox write in the same transaction?**

It writes the business data changes and the event record to be emitted. Both commit or roll back together in the database.

**Does an outbox guarantee the relay will never publish duplicates?**

No. The relay can publish successfully and then crash before marking the event as sent. When it resumes, it publishes the same event ID again. Consumers must deduplicate.

**Why not mark the event as published before sending to the broker?**

If the relay crashes after marking it but before the broker receives it, the event is lost and the outbox will no longer pick it up. Publishing first and marking afterward accepts duplicates to avoid losing events.

**Why must the outbox row and order update use the same transaction?**

If separated into different transactions, you could end up with a changed order without an event, or an event existing while the business change rolled back. Using the same transaction ensures both states remain consistent in the source database.

**What should a consumer do when receiving the same event ID again?**

Use an inbox/unique constraint or idempotency mechanism to detect the event was already processed. The dedup marker and consumer business changes must be committed in the same transaction.

**How do a polling relay and CDC differ?**

Polling periodically queries the outbox table and claims rows; CDC reads committed transaction logs such as binlog/WAL. Both require managing offsets/leases, duplicates, lag, and recovery.

A transactional outbox establishes a clear boundary: **business changes and publish intent are committed together in the database; the relay delivers events after commit; consumers guard against duplicate effects via idempotency**. This enables the system to recover from crashes without assuming the database and broker share a single transaction. When implementing it, also design event ordering, retries, retention, deduplication, and backlog observability to keep the workflow reliable.
