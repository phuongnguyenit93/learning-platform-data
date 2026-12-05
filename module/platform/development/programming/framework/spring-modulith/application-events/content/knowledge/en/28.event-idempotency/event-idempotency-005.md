# Safe upserts

In an application-event processing system, the same event can be redelivered when a listener times out, a process restarts, or a consumer has not yet committed its offset. Therefore, projections and read models must tolerate an event being processed multiple times. An **upsert** creates or updates a record by a given key, yet an upsert statement by itself does not guarantee idempotency. To make it safe, you must combine unique keys, event identity, transactions, and version rules that match the semantics of the data.

This article focuses on using upserts to update projections from events without creating duplicate rows, double-counting accumulations, or letting older events overwrite newer state.

## 1. Upserts and idempotency

An upsert is an operation combining insert and update: if a record for the key does not exist, insert it; if it already exists, update it according to specified rules.

An operation is idempotent when executing it once or multiple times with the same input produces the same observable result. For example, setting an order's status to `PAID` is a state assignment; running it again still yields `PAID`. Conversely, incrementing units sold by 1 is a cumulative addition; running it again adds 1 more.

| Operation | Re-running the same event | Naturally idempotent? |
|---|---|---|
| Set status to PAID | Status remains PAID | Usually yes, if newer state is not overwritten |
| Write shipping address from event value | Same address is written | Usually yes |
| Increment counter by 1 | Counter increments again | No |
| Add amount to total revenue | Total increases repeatedly | No |
| Append a new history row | Creates an extra row | No, unless keyed uniquely by event |

Therefore, define the semantics of the projection before choosing an upsert statement. For current-state data, an upsert keyed by aggregate key and guarded by version is usually appropriate. For cumulative updates, events must be deduplicated before applying the effect.

## 2. Choosing the right unique key

The unique key determines which entity a projection row represents. For example, an order status table typically has one row per order ID:

~~~sql
CREATE TABLE order_projection (
    order_id UUID PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    total_amount DECIMAL(19, 4) NOT NULL,
    version BIGINT NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
~~~

In this example, the order ID is the business key of the read model. If the projection is tenant-scoped, the key can be the pair of tenant ID and order ID:

~~~sql
CREATE TABLE tenant_order_projection (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    status VARCHAR(30) NOT NULL,
    version BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);
~~~

Choose keys based on business identity rather than mutable attributes such as name, email, or status. If the same order ID can exist across multiple tenants, keying solely by order ID will cause cross-tenant collisions.

Distinguish two kinds of keys:

- **Aggregate/business key** identifies which projection row to create or update, such as order ID.
- **Event identity** identifies a single business state change, such as event ID. This key determines whether the same event has already been processed.

Do not substitute one key type for the other. An order has many different events throughout its lifecycle; hence order ID cannot be used to deduplicate all events for that order.

## 3. State upserts with a version guard

Suppose each event carries a monotonically increasing aggregate version. The projection stores the latest applied version. When an event arrives, update only if the event's version is greater than the currently stored version.

PostgreSQL example:

~~~sql
INSERT INTO order_projection (
    order_id,
    status,
    total_amount,
    version,
    updated_at
)
VALUES (
    :order_id,
    :status,
    :total_amount,
    :event_version,
    :occurred_at
)
ON CONFLICT (order_id) DO UPDATE
SET
    status = EXCLUDED.status,
    total_amount = EXCLUDED.total_amount,
    version = EXCLUDED.version,
    updated_at = EXCLUDED.updated_at
WHERE order_projection.version < EXCLUDED.version;
~~~

This statement has the following properties:

- If no projection exists for the order yet, it inserts a row with the event's version.
- If a projection already exists and the event is newer, it updates the state.
- If the event has an equal or lower version, it does not overwrite current data.
- The `PRIMARY KEY` constraint ensures competing inserts on the same order ID are resolved by the database via unique conflict handling.

The version guard condition prevents late-arriving older events from overwriting newer state. This condition is critical when listeners run asynchronously, multiple instances process concurrently, or messages are replayed.

The statement above uses PostgreSQL syntax. Other databases have different upsert syntax and locking semantics; use the corresponding syntax and verify concurrent behavior on your actual database. Do not assume a single SQL statement is portable across all database engines.

If events lack a reliable aggregate version or sequence, do not fabricate a version from timestamps and treat it as a strict total order. Clocks across instances can drift and multiple events can share the same timestamp. Add an authoritative sequence from the source or define a different handling rule.

## 4. Handling identical versions with different payloads

A version guard typically skips events whose version equals the current version. However, if the same aggregate version arrives with a different payload, that may indicate a contract bug or an emission bug. Silently ignoring it can hide data anomalies.

You can store a hash of the projection content or event to detect this case:

~~~sql
ALTER TABLE order_projection
ADD COLUMN source_event_id UUID,
ADD COLUMN payload_hash VARCHAR(64);
~~~

When an event arrives:

1. If the event version is lower than the current version, ignore it as a stale event per policy.
2. If the version is higher, apply the update and store the event ID/hash.
3. If the version is equal and the event ID/hash matches, treat it as a redelivery of the same change.
4. If the version is equal yet the payload hash differs, record a conflict and route for investigation.

The hash must be computed from an agreed canonical representation. If JSON field order, timestamp formatting, or decimal formatting changes, raw byte hashes can differ even when the data means the same thing. Hash canonicalized business fields rather than arbitrary JSON.

## 5. Deduplicate events before applying effects

Upserting by order ID protects projection row counts, yet does not prevent cumulative additions from executing twice. To handle repeated events, create an inbox table with a unique key over consumer and event ID:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

When handling an event, attempt to insert the event ID first. If the insert succeeds, this consumer has not processed the event yet; proceed to update the projection. If the insert hits a conflict, the event has already been recorded and the redelivery can be skipped.

With PostgreSQL, you can use:

~~~sql
INSERT INTO processed_events (
    consumer_name,
    event_id,
    processed_at
)
VALUES (
    :consumer_name,
    :event_id,
    :processed_at
)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
~~~

The application inspects the affected row count. If it is 1, the new insert succeeded and processing can proceed. If it is 0, the key already exists and the event is a duplicate for that consumer.

Do not use a check-first-then-insert pattern like this:

~~~java
if (!repository.existsByEventId(event.eventId())) {
    repository.save(new ProcessedEvent(event.eventId()));
    projection.apply(event);
}
~~~

Two instances can both check and see that the event does not exist yet before either inserts. This is a check-then-act race condition. The database unique constraint is the final arbiter; the insert operation must be atomic and code must handle the duplicate result.

## 6. Putting inbox and projection updates in the same transaction

To avoid partial state, recording the event ID in the inbox and updating the projection should belong to the same database transaction when they share a database.

Processing flow:

~~~text
Begin database transaction
          |
          v
Insert (consumer, eventId) into inbox
          |
          +---- duplicate ----> no-op / commit
          |
          v
Apply projection upsert
          |
          v
Commit transaction
~~~

If the projection update fails, the transaction must roll back the inbox insert as well. When the event is redelivered, the consumer can retry from the start. If the transaction commits, both the inbox and projection are persisted; the next redelivery encounters the existing key and does not reapply the effect.

Spring service example:

~~~java
@Service
class OrderProjectionUpdater {

    private final JdbcTemplate jdbc;

    OrderProjectionUpdater(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderPaid event) {
        int inserted = jdbc.update("""
            INSERT INTO processed_events (
                consumer_name, event_id, processed_at
            )
            VALUES (?, ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            "order-summary",
            event.eventId(),
            Timestamp.from(Instant.now())
        );

        if (inserted == 0) {
            return;
        }

        jdbc.update("""
            INSERT INTO order_projection (
                order_id, status, total_amount, version, updated_at
            )
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT (order_id) DO UPDATE
            SET status = EXCLUDED.status,
                total_amount = EXCLUDED.total_amount,
                version = EXCLUDED.version,
                updated_at = EXCLUDED.updated_at
            WHERE order_projection.version < EXCLUDED.version
            """,
            event.orderId(),
            "PAID",
            event.totalAmount(),
            event.aggregateVersion(),
            Timestamp.from(event.occurredAt())
        );
    }
}
~~~

This example uses PostgreSQL and `JdbcTemplate`; event names, schemas, and repositories are illustrative. A listener can invoke this service:

~~~java
@Component
class OrderPaidListener {

    private final OrderProjectionUpdater updater;

    OrderPaidListener(OrderProjectionUpdater updater) {
        this.updater = updater;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        updater.apply(event);
    }
}
~~~

The transaction manager must manage the same `DataSource` used by `JdbcTemplate`. If the inbox and projection reside in two different databases, a single local transaction cannot guarantee atomicity across both; a different design such as an outbox, compensating workflow, or appropriate transaction coordination mechanism is needed.

## 7. Cumulative upserts require deduplication

An aggregate projection may track order counts or total revenue. An accumulation statement:

~~~sql
INSERT INTO daily_sales (
    sales_day,
    currency_code,
    total_amount
)
VALUES (
    :sales_day,
    :currency_code,
    :amount
)
ON CONFLICT (sales_day, currency_code) DO UPDATE
SET total_amount =
    daily_sales.total_amount + EXCLUDED.total_amount;
~~~

This statement handles concurrent updates to a single row better than an application-side read-modify-write pattern, yet it is not idempotent. If the same event is redelivered, `amount` will still be added again.

To make it safe, place the accumulation after the inbox deduplication step within the same transaction. The inbox unique key prevents that event ID from taking effect a second time. Alternatively, design a ledger table with `event_id` as a unique key and compute totals from the ledger; this improves auditability while requiring consideration of storage and query costs.

Do not confuse upsert atomicity with idempotency. An atomic update prevents lost updates when two transactions write concurrently, whereas deduplication prevents the same event from producing repeated effects. These are two distinct requirements.

## 8. Partial updates and avoiding null overwrites

Some events carry only changed fields, such as an event that updates only the shipping address. If an upsert overwrites every column from the payload, fields omitted from the event may be overwritten with `null` and cause data loss.

You can choose one of these approaches:

- Events carry a full state snapshot and version; the upsert replaces the entire projection from the snapshot.
- Events carry deltas; the statement updates only fields present in the event.
- Use dedicated DTOs that explicitly distinguish provided fields from intentionally cleared fields.
- Use patch semantics with a convention distinguishing "field omitted" from "explicitly sent `null` to clear."

Example of an intentional single-field update:

~~~sql
UPDATE customer_projection
SET delivery_address = :delivery_address,
    version = :event_version
WHERE customer_id = :customer_id
  AND version < :event_version;
~~~

If an event must both create and update, an upsert can be used, provided snapshot versus delta fields are clearly defined. Do not apply `COALESCE` mechanically if `null` is a valid value meant to clear a field.

## 9. Concurrency and isolation

When multiple events for the same aggregate are processed concurrently, several hazards can arise:

- Two transactions concurrently insert a row that does not yet exist.
- Two events with different versions update the same row concurrently.
- One transaction reads an old version and overwrites another transaction's result.
- Inbox inserts and projection updates contend on the same keys.

Unique constraints and atomic upserts let the database arbitrate insert contention. Version guards prevent older events from overwriting newer ones. For more complex logic, optimistic locking, row-level locks, or an appropriate isolation level may be necessary.

Do not keep a database transaction open while making HTTP calls or waiting on an external service. Long transactions increase lock hold times and can cause bottlenecks. If an external side effect is required, record the intent in an outbox within the same transaction and let a separate worker dispatch it; downstream services should support idempotency keys.

Also define behavior when versions jump ahead. If the projection is at version 5 and receives version 7, applying snapshot version 7 directly can be valid if the event carries complete state. If events are deltas that must be applied sequentially, version 6 is missing and the handler must wait, retry, or reread the source. Do not apply a single policy uniformly to both snapshot events and delta events.

## 10. Retaining inbox and deduplication data for an appropriate window

An inbox table can grow continuously. Retention policies must match the maximum duration over which events can be replayed or redelivered.

If event IDs are deleted too early, an old replay may be treated as a new event and produce duplicate business effects. If retained forever, tables grow and indexes consume storage.

Management strategies include:

- Retain inbox records longer than the event source's retention and replay window.
- Partition tables by time if the database supports it and data volume is large.
- Store per-consumer checkpoints or watermarks when you can prove older events will never be replayed.
- Maintain a long-term business ledger with unique event IDs if financial auditing is required.
- Delete deduplication records only after clear recovery policies and replay verification are in place.

Do not decide deletion solely by timestamp if the source can emit old events unexpectedly. Coordinate retention across Kafka, event stores, backups, and operational procedures.

## 11. Testing safe upserts

Tests must verify data outcomes after repeated deliveries and under concurrent contention:

1. The first event creates the projection if no row exists yet.
2. Resending the same event creates no new rows and repeats no side effects.
3. A newer-version event updates the projection.
4. An older-version event arriving later does not overwrite a newer projection.
5. Same version and same event ID is treated as a redelivery.
6. Same version with a different payload is detected as a conflict.
7. Two distinct events for the same aggregate update according to ordering or version policy.
8. Two instances concurrently processing the same event produce only one business effect.
9. A failed projection update rolls back the inbox insert in the same transaction.
10. A delta event missing a prior version is handled according to the gap policy rather than silently skipped.
11. Events with `null` or patch fields are handled with the right semantics.
12. Replays within the inbox retention window do not produce duplicate side effects.

Use database integration tests against the actual database engine deployed in production to verify upsert syntax, unique constraints, locks, and isolation. Mocking repositories cannot prove database concurrency behavior. For cumulative operations, assert that the sum after multiple deliveries of the same event equals the sum after a single delivery.

## 12. Observability and operations

Track the following:

| Metric | Meaning |
|---|---|
| Duplicate event count | Number of times already-processed events were redelivered |
| Upsert insert/update/no-op count | Ratio of new inserts, updates, and version-skipped no-ops |
| Version conflict count | Number of events with identical version yet mismatching content |
| Out-of-order/gap count | Events arriving out of order or missing versions |
| Inbox table size | Growth rate of deduplication data |
| Transaction rollback count | Failures while applying projections |
| Projection lag | Latency from event to read-model state |
| Repair/replay count | Number of data recoveries or replays |

Logs should include consumer name, event ID, aggregate ID, aggregate version, action (insert/update/no-op), transaction outcome, and correlation ID. Do not log sensitive payloads or credentials. When encountering a duplicate, debug-level logging or incrementing a metric is usually sufficient; avoid logging errors for normal, valid redeliveries.

When version conflicts or gaps spike abnormally, alerts should prompt inspection of partition keys, producer ordering, consumer concurrency, and event contracts. If upsert no-ops surge when no replay is expected from the event source, listeners may be receiving stale events or stuck in a retry loop.

## 13. Design checklist

Before implementing projection upserts, confirm:

- The business key uniquely identifies each projection row.
- Event IDs remain stable across retries, redeliveries, and replays.
- The inbox has a unique constraint on consumer and event ID.
- Inbox inserts and projection updates run in the same transaction when sharing a database.
- Snapshot and delta events have clear update semantics.
- Aggregate versions or sequences come from a trustworthy source.
- Upserts include conditions so older events cannot overwrite newer state.
- Cumulative operations are protected by deduplication or a ledger.
- Nulls, patch fields, rounding, and decimals are explicitly defined.
- Inbox retention exceeds the supported replay window.
- Real database tests cover concurrency and rollbacks.
- Metrics, logs, and conflict-handling procedures are defined.

Safe upserts are more than picking an insert-or-update syntax. They combine aggregate identity, event identity, unique constraints, version guards, and transactions. When these pieces are designed together, projections in a Spring Modulith application can tolerate redeliveries and retries without creating duplicate rows, double-counting effects, or regressing state to older versions.
