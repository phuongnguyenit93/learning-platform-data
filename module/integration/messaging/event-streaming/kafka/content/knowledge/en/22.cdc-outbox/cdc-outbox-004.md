# Mapping Insert, Update, Delete, and Tombstone Operations

CDC (Change Data Capture) reads changes that have occurred in a database and transforms them into records for downstream systems to process. When a row is INSERTed, UPDATEd, or DELETEd, the CDC connector must accurately represent the operation, record key, and before/after states. If mapped incorrectly, consumers may create duplicate data, retain deleted records, or delete the wrong data.

With Debezium, a change event typically has an envelope consisting of `before`, `after`, `source`, `op`, and timestamp fields. A DELETE operation may also emit a **tombstone record** with the same key and a `null` value. Tombstones have special meaning for topics using log compaction; they differ from delete events that carry full change information.

This article uses Debezium as a concrete example for CRUD mapping, while also explaining snapshots, primary keys, event ordering, SMT unwrapping, and how to distinguish business events in an Outbox from administrative operations on outbox rows.

## 1. From Database Changes to CDC Records

Suppose the `orders` table has the following columns:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(30) NOT NULL,
    total_amount DECIMAL(18, 2) NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
~~~

A database transaction can generate these changes:

- INSERT: adds a new order.
- UPDATE: changes the status or details of an order.
- DELETE: deletes an order.

The CDC connector reads the database transaction log, such as PostgreSQL WAL or MySQL binlog, and converts changes into Kafka records. Capturing from the transaction log lets the connector observe committed changes without requiring the application to send an extra message for every SQL statement.

~~~mermaid
flowchart LR
    APP["Application"] --> DB["Database transaction"]
    DB --> LOG["WAL / Binlog"]
    LOG --> CDC["CDC connector"]
    CDC --> TOPIC["Kafka topic"]
    TOPIC --> CONSUMER["Downstream consumer"]
~~~

In this model, a Kafka record represents a database change. A single CDC record does not necessarily correspond verbatim to a SQL statement: the connector can normalize data, add metadata, or group/split changes depending on transactions and configuration.

## 2. Debezium Change Event Envelope

With the default envelope format, a Debezium change event typically contains these fields:

| Field | Meaning |
|---|---|
| before | Snapshot of data before the change; may be null depending on the operation |
| after | Snapshot of data after the change; may be null depending on the operation |
| source | Source metadata: connector, database, schema/table, log position, and snapshot/transaction details depending on connector |
| op | Operation code: c, u, d, or r in common CRUD/snapshot events |
| ts_ms | Time the connector processed/recorded the event per the connector's clock |

How complete `before` is depends on the database and capture configuration. For example, in PostgreSQL, the default `REPLICA IDENTITY` typically only provides the old key for certain changes; if you need the full before-image on UPDATE/DELETE, you may have to configure `REPLICA IDENTITY FULL` on the table and evaluate the WAL cost. Do not assume `before` always contains every column.

The example below is an illustrative payload omitting several database- and version-dependent `source` fields:

~~~json
{
  "before": null,
  "after": {
    "id": 501,
    "customer_id": 72,
    "status": "NEW",
    "total_amount": 1250000.00
  },
  "source": {
    "connector": "postgresql",
    "db": "commerce",
    "schema": "public",
    "table": "orders",
    "snapshot": "false"
  },
  "op": "c",
  "ts_ms": 1732000000000
}
~~~

Not every CDC connector uses the same envelope or `op` codes as Debezium. If using a different connector, read the event schema and plugin documentation rather than inferring `op` from field names by default.

## 3. Mapping INSERT

When the database inserts a new row, Debezium emits a change event with:

- `op = c` (create).
- `before = null` because the row had no prior state.
- `after` containing all column values after the INSERT.
- Kafka record key typically derived from the row's primary key.

SQL example:

~~~sql
INSERT INTO orders (
    id, customer_id, status, total_amount, updated_at
)
VALUES (
    501, 72, 'NEW', 1250000.00, CURRENT_TIMESTAMP
);
~~~

Key/value example:

~~~text
Kafka key:
{"id": 501}

Kafka value:
{
  "before": null,
  "after": {
    "id": 501,
    "customer_id": 72,
    "status": "NEW",
    "total_amount": 1250000.00
  },
  "op": "c"
}
~~~

A consumer building a projection can use `after` to create a new record in the read model. If it receives the same event again due to replay, the consumer still needs idempotency or an upsert by a stable key.

INSERT does not produce a tombstone. A tombstone is not a general marker for every new record; it is primarily used to represent key deletion in log-compacted topics.

## 4. Mapping UPDATE

When the database updates a row, Debezium emits an event with:

- `op = u` (update).
- `before` containing the pre-change image if provided by the connector/database.
- `after` containing the post-change image.
- Key typically remains the same if the primary key did not change.

SQL example:

~~~sql
UPDATE orders
SET status = 'PAID',
    updated_at = CURRENT_TIMESTAMP
WHERE id = 501;
~~~

Event example:

~~~json
{
  "before": {
    "id": 501,
    "customer_id": 72,
    "status": "NEW",
    "total_amount": 1250000.00
  },
  "after": {
    "id": 501,
    "customer_id": 72,
    "status": "PAID",
    "total_amount": 1250000.00
  },
  "op": "u"
}
~~~

Consumers can choose one of two approaches:

- State projection: use `after` to overwrite the current state of order 501.
- Audit/history: store `before`, `after`, and metadata to trace changes.

If only the latest state is needed, upserting by primary key is usually appropriate. If history is needed, store each event by identifier/offset or transaction metadata rather than overwriting the old row.

A normal UPDATE does not produce a tombstone. When a field becomes null, that is a null field value inside `after`, not a Kafka tombstone. A tombstone is a record whose entire value is null.

## 5. Mapping DELETE

When the database deletes a row, Debezium typically emits a delete event:

- `op = d` (delete).
- `before` containing the old fields provided by the database/connector; may not include all columns.
- `after = null` because the row has no post-operation state.
- Key preserves the primary key of the deleted row.

SQL example:

~~~sql
DELETE FROM orders
WHERE id = 501;
~~~

Delete event example:

The payload below assumes the database provides a complete before-image:

~~~json
{
  "before": {
    "id": 501,
    "customer_id": 72,
    "status": "PAID",
    "total_amount": 1250000.00
  },
  "after": null,
  "op": "d"
}
~~~

The delete event still has a value consisting of an envelope containing `before`, `after`, `source`, and `op`. A consumer reading this event can perform business actions such as deleting the order from a projection or recording an audit entry.

After the delete event, Debezium typically emits an additional tombstone record for the same key if tombstone emission is enabled. These two records serve different roles:

1. Delete event: notifies of a DELETE operation and carries metadata/pre-deletion data.
2. Tombstone: a record with the same key but `value = null`, signaling to log compaction that this key has been deleted from current state.

Debezium has a `tombstones.on.delete` configuration to control emitting tombstones after delete events. Verify the effective value and behavior for the connector/version in use; if tombstones are disabled, consumers still receive the delete envelope, but log compaction receives no null marker to purge the old key.

## 6. What Is a Tombstone?

In Kafka, a tombstone is a record with a key and a `null` value:

~~~text
key   = {"id": 501}
value = null
~~~

A tombstone has no `before`/`after`/`op` envelope. It is not a JSON object with a field named `value` set to null; the entire Kafka record value must be null.

For topics with log compaction enabled, Kafka retains the latest value per key. A tombstone marks that the key is no longer part of current state. When the log cleaner processes segments, older values for that key can be removed; the tombstone itself is retained for a delete retention period and can then be removed as well.

Minimum topic configuration to enable compaction:

~~~properties
cleanup.policy=compact
delete.retention.ms=86400000
~~~

The `delete.retention.ms` value above is just an example of one day, not a universal recommendation. Choose the tombstone retention window based on how quickly consumers need to recover, maximum outage duration, and state synchronization requirements. Topics can use `cleanup.policy=compact,delete` when both compaction and time/size retention limits are needed.

~~~mermaid
sequenceDiagram
    participant DB as Database
    participant C as CDC Connector
    participant K as Compacted Topic
    participant R as Read Model
    DB->>C: DELETE orders id=501
    C->>K: Key 501, value = delete envelope
    K->>R: Delete event (op=d)
    C->>K: Key 501, value = null
    K->>R: Tombstone
    Note over K: Log compaction uses tombstone<br/>to remove old values for the key
~~~

Tombstones are useful when a topic represents a changelog or current state by key, such as compacted topics used to restore caches, tables, or state stores. They allow log compaction to discard old values for deleted keys.

### Delete Events and Tombstones Do Not Replace Each Other

| Characteristic | Delete event | Tombstone |
|---|---|---|
| Key | Primary key of deleted row | Same key as delete event |
| Value | CDC envelope, `after = null`, `op = d` | Completely null |
| Carries before data | Possibly | No |
| Carries source/op metadata | Yes | No |
| Purpose | Notifies applications of data change | Marks key deleted for log compaction/state |
| Suitable for auditing | Yes | Lacks sufficient info for audit |

If a consumer expects only events with JSON values, handle null-value records explicitly to avoid deserialization errors or `NullPointerException`.

## 7. Why Are Tombstones Important for Log Compaction?

Suppose a compacted topic has records for key 501:

~~~text
offset 10: key=501, value={status: "NEW"}
offset 18: key=501, value={status: "PAID"}
offset 25: key=501, value=null
~~~

Before compaction runs, a consumer reading from the start of the log may see all three records. Once the log cleaner runs, older values for key 501 can be removed; the tombstone is kept for the delete retention window so consumers have time to observe the deletion. After that period, the tombstone itself can also be removed from the log.

Therefore:

- Do not assume tombstones are stored forever.
- Consumers must catch up on the log within the appropriate retention window if they need to observe deletes.
- A compacted topic is not a full database backup or an immutable audit log.
- If a full history of all operations is required, use a topic/event store with appropriate retention instead of relying solely on compaction.

Compaction is an asynchronous background process. Immediately after a producer writes a tombstone, older records are not guaranteed to be immediately removed from physical segments.

## 8. Primary Keys Determine Kafka Record Keys

Keys matter because Kafka only guarantees ordering within a partition. When changes for the same entity share the same key, they are typically routed to the same partition by the partitioner, allowing consumers to receive them in that partition's order.

Example:

~~~text
key={"id":501}, value=INSERT event
key={"id":501}, value=UPDATE event
key={"id":501}, value=DELETE event
key={"id":501}, value=null
~~~

If keys are unstable or omitted, changes for the same order can land in different partitions. Consumers then cannot rely on partition ordering to reconstruct entity state.

For tables without a primary key, the connector may require configuring an alternate key or deriving a key from unique columns. Ensure the key is stable and unique over the entity's lifecycle. Do not use a mutable field like `status` as the key.

In particular, Kafka log compaction requires non-null keys. If CDC records lack stable keys, tombstones cannot accurately identify which old values to remove. For tables without primary keys, choose a unique surrogate key and configure the connector to emit proper record keys before using the topic as a compacted changelog.

### When the Primary Key Changes

Changing a primary key is not simply updating a value under the same key. With Debezium, depending on the connector/database, a key change is typically represented as deleting the old key (delete event and possibly a tombstone) and creating the new key. Downstream must handle both sides so it neither retains the old record nor misses the new one.

Do not assume every connector represents primary-key updates identically. Inspect actual events from the database and connector in use.

### When a Full Before-Image Is Needed

If downstream needs to compare full before/after values, verify the database's capability to log old rows into the transaction log:

- PostgreSQL: check the table's `REPLICA IDENTITY`; `FULL` records a fuller image at the cost of increased WAL volume.

~~~sql
ALTER TABLE orders REPLICA IDENTITY FULL;
~~~

- MySQL: check binlog format and row image; `FULL` row image usually provides more columns than `MINIMAL`.

~~~ini
binlog_format=ROW
binlog_row_image=FULL
~~~

- Other databases: check supplemental logging modes or corresponding log capture settings.

If the connector only receives the primary key in `before`, it cannot infer the old values of remaining columns without querying the source additionally. An extra query may return the post-change current state rather than the before-image at event time.

## 9. Snapshots and Operation Code `r`

When a connector starts capturing, the database may already hold many rows before CDC was enabled. The connector needs a snapshot to bring the initial current state into Kafka, then continues reading the transaction log.

With Debezium, snapshot records typically have:

- `op = r` (read).
- `before = null`.
- `after` containing the current row data read from the snapshot.
- `source` metadata marking the event as part of a snapshot in a connector/version-dependent way.

Example:

~~~json
{
  "before": null,
  "after": {
    "id": 501,
    "customer_id": 72,
    "status": "PAID",
    "total_amount": 1250000.00
  },
  "op": "r"
}
~~~

`op = r` does not mean the database just INSERTed that row. It is a record read during a snapshot to initialize downstream state. Consumers building read models typically handle snapshot events similarly to upserts, while still being able to distinguish them from new changes originating from the transaction log.

Snapshot and streaming phases must coordinate so changes occurring during the snapshot are neither missed nor duplicated incorrectly. Debezium manages this boundary per each connector's snapshot and offset mechanism; do not manually stitch an arbitrary database query snapshot with CDC turned on afterward without a synchronization point.

## 10. Mapping CRUD into a Read Model

A consumer maintaining an `orders_current` table can map operations as follows:

| CDC operation | before | after | Read model action |
|---|---|---|---|
| `c` (create) | null | New row | INSERT or UPSERT by key |
| `u` (update) | Old row | New row | UPSERT new state |
| `d` (delete) | Pre-delete row | null | DELETE by key |
| `r` (snapshot read) | null | Current row | INSERT or UPSERT to initialize state |
| Tombstone | No envelope | Null value | Remove key from state if consumer uses compacted changelog semantics |

Processing logic example:

~~~java
switch (event.op()) {
    case "c", "u", "r" -> repository.upsert(event.after());
    case "d" -> repository.deleteById(event.before().id());
    default -> throw new IllegalArgumentException(
        "Unsupported CDC operation: " + event.op()
    );
}
~~~

This snippet assumes the envelope has already been deserialized and the value is not a tombstone. Real consumers must check for a `null` record value before accessing `event.op()`; tombstones have no `op` field.

Example checking for tombstones before deserializing the envelope:

~~~java
public void handle(ConsumerRecord<OrderKey, byte[]> record) {
    if (record.value() == null) {
        if (record.key() != null) {
            repository.deleteById(record.key().id());
        }
        return;
    }

    DebeziumOrderEvent event = deserialize(record.value());
    switch (event.op()) {
        case "c", "u", "r" -> repository.upsert(event.after());
        case "d" -> repository.deleteById(record.key().id());
        default -> throw new IllegalArgumentException(
            "Unsupported CDC operation: " + event.op()
        );
    }
}
~~~

This pattern assumes the topic only contains Debezium CDC records keyed by `OrderKey` and the consumer wants to maintain current state. If the application requires auditing, do not skip the delete envelope just because a tombstone follows; process the envelope first to record `before` data and metadata, then process the tombstone per state/compaction needs.

If using `ExtractNewRecordState` to unwrap the envelope, the consumer may receive row state directly rather than full `before`/`after`/`op`. In that case, explicitly configure how metadata is preserved and how deletes/tombstones are handled; if the transform drops delete markers, downstream may not know which rows to delete.

## 11. Unwrapping the Envelope with Debezium SMT

Some sink connectors expect direct row data rather than a Debezium envelope. Debezium provides the `ExtractNewRecordState` transform to extract `after` and flatten the record.

Class name:

~~~properties
transforms=unwrap
transforms.unwrap.type=io.debezium.transforms.ExtractNewRecordState
~~~

When using unwrap:

- INSERT and UPDATE typically become records containing the post-change row.
- Snapshot reads also typically become row state.
- DELETE and tombstones must be handled according to the delete-handling mode of the Debezium version in use.
- Metadata such as `op`, source table, or transaction ID may need to be added to the record/headers before the envelope is stripped.

Debezium versions offer different delete-handling configuration options. Modes may drop tombstones, rewrite deletes into records with a marker, or preserve tombstones. Check the exact version documentation and test both delete envelopes and tombstones before deploying the transform to production.

If downstream needs auditing, `before`/`after`, or distinguishing `c`/`u`/`d`/`r`, keeping the envelope is usually better. If downstream only needs the latest row state, unwrapping can simplify integration while requiring delete semantics to be preserved.

## 12. Mapping Outbox Events Differs from Standard CDC CRUD

The Transactional Outbox uses a dedicated table to store business events within the same database transaction as primary data changes.

Example:

~~~sql
CREATE TABLE outbox_event (
    id UUID PRIMARY KEY,
    aggregatetype VARCHAR(100) NOT NULL,
    aggregateid VARCHAR(100) NOT NULL,
    type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

A business transaction can update the order and insert an event into the outbox together:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PAID',
    updated_at = CURRENT_TIMESTAMP
WHERE id = 501;

INSERT INTO outbox_event (
    id, aggregatetype, aggregateid, type, payload
)
VALUES (
    '2f5d8a20-9b77-4c0a-ae31-0d67f2f0a501',
    'Order',
    '501',
    'OrderPaid',
    '{"orderId":501,"status":"PAID"}'
);

COMMIT;
~~~

If the transaction commits, both the `orders` change and the outbox event exist. If it rolls back, both roll back. The CDC connector reads the transaction log and delivers the new outbox record to Kafka; the application avoids dual-writing the database and Kafka in two separate operations.

With Debezium Outbox Event Router, configuration typically maps:

| Outbox column | Typical role |
|---|---|
| id | Unique identifier of the event |
| aggregatetype | Aggregate type and basis for topic routing |
| aggregateid | Aggregate key, usually used as Kafka key |
| type | Business event type |
| payload | Emitted event content |

Exact column names and routing rules can be customized in Outbox Event Router. Verify the actual SMT configuration and outbox schema.

### Insert, Update, and Delete on the Outbox Table

In common outbox designs, INSERTing an outbox row represents a new business event. For example, inserting `OrderPaid` emits the `OrderPaid` event.

UPDATE or DELETE on outbox rows are usually administrative/retention operations, such as marking processed or purging old records. They are not implicitly new business events and should not be mapped to `OrderUpdated` or `OrderDeleted` unless the domain explicitly defines them that way.

If an `OrderCancelled` event needs to be emitted, the application should INSERT a new outbox row with type `OrderCancelled` in the same transaction as the order status update. Do not use DELETE on an old outbox row to represent order cancellation.

When cleaning up the outbox, ensure the connector has captured the necessary INSERTs and offsets are safely persisted before deleting source rows. Filter/routing configs must exclude housekeeping operations from the domain event stream if downstream should not receive them.

If the connector starts with an initial snapshot on a populated outbox table, clarify whether existing rows should be re-emitted as events. Snapshot and Outbox Event Router behavior depends on configuration/version; use stable event IDs to deduplicate and choose an appropriate snapshot policy to avoid unintended business replays.

## 13. Ordering and Transaction Metadata

Kafka guarantees ordering within each partition, not globally across all partitions. To preserve the order of changes for an entity:

- Use the primary key or aggregate ID as the Kafka key.
- Ensure all events for the same entity go to the same topic/partition.
- Do not arbitrarily change keys between updates.
- Avoid increasing partition counts or changing partitioners without evaluating key-to-partition impact.

For example, order 501 has the sequence:

~~~text
OrderCreated -> OrderPaid -> OrderShipped -> OrderDelivered
~~~

If all events use key `501`, they are routed to the same partition under a standard partitioner and maintain append order within the partition. Events for order `502` can live in another partition and be processed in parallel.

CDC connectors can attach transaction metadata or source log positions to help establish ordering/transaction boundaries. Field names and precision depend on the connector/database. If preserving relationships across multiple rows modified in one database transaction is required, enable and use transaction metadata per connector documentation; relying solely on `ts_ms` may be insufficient because timestamps can collide and are not unique commit orders.

## 14. Testing Insert, Update, Delete, and Tombstone Mapping

Before integrating sinks or read models, build a reproducible test suite:

1. INSERT a row and verify `op=c`, key, and `after`.
2. UPDATE several columns and verify `op=u`, `before`/`after`.
3. UPDATE a column to null and verify it is a null field inside `after`, not a tombstone.
4. DELETE the row and verify `op=d`, `before`, `after=null`.
5. Verify a tombstone with the same key and `value=null` if the connector is configured to emit tombstones.
6. Enable log compaction on a test topic and observe behavior after the cleaner runs.
7. Run an initial snapshot and verify `op=r` events are not mistaken for new INSERTs.
8. Test updating a primary key if the schema allows it and observe the connector's event sequence.
9. Test the unwrap SMT with both delete envelopes and tombstones.
10. With an outbox, insert a business event and then purge old records; verify cleanup does not emit spurious domain events.

Do not inspect only JSON values. Check Kafka key, partition, offset, headers, timestamp, and null values as well. A tombstone can be overlooked if your inspection tool only prints values or handles null deserialization improperly.

## 15. Common Errors

| Symptom | Possible cause | What to check |
|---|---|---|
| Consumer misses deleted records | Only processing `after` and ignoring `op=d` | Handle delete envelopes or configure unwrap to preserve delete markers |
| Deserialization error on delete | Consumer assumes every value is JSON | Check for `null` value before parsing |
| Old records remain in compacted topic | Tombstone not yet processed by log cleaner or delete retention not elapsed | Check cleanup policy, cleaner, and delete retention |
| Read model keeps deleted data | Sink ignores tombstones or delete events | Check sink semantics and key mapping |
| Events for same entity arrive out of order | Unstable key or events spread across partitions | Use primary key/aggregate ID as Kafka key |
| Snapshot treated as new insert | Consumer does not distinguish `op=r` from `op=c` | Process snapshots as upserts/initial state |
| Outbox cleanup treated as domain delete | Routing all CDC operations on outbox table | Emit only designed business events, typically INSERTs; filter housekeeping ops |
| Primary-key update leaves stale row | Consumer only processes the new key | Check sequence of old-key delete/tombstone and new-key create |

## 16. Self-Check Exercises

1. Which `op` codes does Debezium use for create, update, delete, and snapshot read?
2. For DELETE, why does `before` contain data while `after` is null?
3. How does a tombstone differ from a delete envelope in key, value, and purpose?
4. Why does a tombstone need the same key as the deleted record?
5. How does log compaction use tombstones and why do they not persist forever?
6. Why is updating a field to null not equivalent to a tombstone?
7. Why should the primary key be used as the Kafka key for CDC events?
8. How should `op=r` snapshot events be applied to a read model?
9. What information can `ExtractNewRecordState` drop if delete handling is configured improperly?
10. Why should deleting an outbox row for cleanup not automatically become a domain event?

## Conclusion

CDC mapping must preserve the semantics of database operations and entity keys. With Debezium, INSERT typically has `op=c`, `before=null`, and `after` as the new row; UPDATE has `op=u` with `before`/`after`; DELETE has `op=d`, `before` as the old row, and `after=null`; snapshot reads have `op=r` to initialize state.

After a delete event, a tombstone may be emitted with the same key and `value=null`. Delete envelopes notify applications of changes; tombstones mark keys as deleted so log compaction can remove older values. When using unwrap SMTs or Outbox Event Router, preserve delete semantics and separate business events INSERTed into the outbox from UPDATE/DELETE operations used for administration and cleanup. Test keys, null values, partitions, offsets, and event ordering before promoting a CDC pipeline to production.
