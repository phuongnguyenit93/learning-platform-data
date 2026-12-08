# Transactional Outbox, CDC, and Update Event Streams

This lesson belongs to the **Data Synchronization** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches how to use Elasticsearch for document indexing, full-text search, and data analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search. It also covers hands-on shard administration, query optimization, security, backups, and Java or Spring Data Elasticsearch integration.

When a business operation updates data in a relational database and must simultaneously update Elasticsearch, applications commonly encounter the dual-write problem: writing to the database succeeds while writing to Elasticsearch fails, or vice versa. If the two operations do not participate in a tightly managed distributed transaction, the system can drift between its authoritative data source and the search projection.

Transactional outbox combined with Change Data Capture (CDC) solves most of this problem by writing the business change and the event inside the same database transaction, then reading events from the transaction log to stream through a message broker. Consumers update Elasticsearch idempotently with ordering controls and replay capability for recovery.

## Objectives

After this lesson, you will be able to:

- Explain the dual-write problem and the role of a transactional outbox.
- Design an outbox table and a versioned, schema-aware event envelope.
- Write business data and outbox events in the same transaction.
- Distinguish polling publishers from transaction-log-based CDC.
- Configure the Debezium Outbox Event Router and Kafka topic keys.
- Build a consumer that updates Elasticsearch via the Bulk API.
- Handle duplicates, retries, out-of-order events, and version conflicts.
- Design deletes/tombstones, dead-letter queues, and replay flows.
- Monitor replication lag, Kafka lag, and projection lag.
- Rebuild indexes from snapshots combined with CDC without losing changes.
- Operate schema evolution, retention, security, and reconciliation.

## 1. The Database and Elasticsearch Synchronization Problem

### 1.1. The Database as the System of Record

In many systems, PostgreSQL or MySQL manages transactions and business constraints. Elasticsearch holds a projection optimized for searching, filtering, sorting, and aggregation.

For instance, when an order transitions to `PAID`, the system needs to:

1. Update the order status in the database.
2. Update the order projection in Elasticsearch.
3. Optionally notify billing, analytics, or notification services.

The database is typically the source of truth. Elasticsearch is a read model that can be rebuilt from authoritative data and the event stream.

### 1.2. Dual-Write Creates a Failure Gap

A simple piece of code might write to both systems:

```java
@Transactional
public void markOrderPaid(String orderId) {
    Order order = orderRepository.findById(orderId)
        .orElseThrow();

    order.markPaid();
    orderRepository.save(order);

    elasticsearchOperations.save(
        OrderDocument.from(order)
    );
}
```

The `@Transactional` annotation normally controls only the database transaction configured with that transaction manager. Elasticsearch does not automatically join the relational transaction. If the database commits while the Elasticsearch request times out, the two diverge. If Elasticsearch is written first and the database rolls back, the search projection can display a state that was never committed.

Common scenarios:

| Failure Point | Database | Elasticsearch | Consequence |
|---|---|---|---|
| DB commits, ES times out | Updated | Not updated | Search serves stale data |
| ES write succeeds, DB rolls back | Not updated | Updated | Search shows phantom state |
| App crashes between calls | Possibly committed | Unknown | Unclear which part must be retried |
| Retrying whole operation | May double-write | May double-write | Duplicate events or side effects |

A distributed transaction can coordinate multiple resources if all participate in the same protocol, yet Elasticsearch and many message brokers are not always well-suited to XA/2PC models. An outbox avoids requiring a single transaction spanning the database, broker, and search engine.

### 1.3. Overall Flow

```mermaid
flowchart LR
    A["Business service"] -->|"one DB transaction"| B[("Business tables")]
    A -->|"same DB transaction"| C[("Outbox table")]
    C -->|"WAL / binlog CDC"| D["Debezium connector"]
    D --> E["Kafka topic"]
    E --> F["Projection consumer"]
    F -->|"Bulk API"| G[("Elasticsearch index")]
    F --> H["Retry / DLQ"]
    I["Monitoring and replay"] -.-> D
    I -.-> E
    I -.-> F
```

The database commit forms the atomic boundary for both the business update and the outbox record. CDC reads the committed transaction log and forwards events to Kafka. The consumer builds the projection in Elasticsearch.

## 2. How Does Transactional Outbox Work?

### 2.1. Core Idea

Instead of writing directly to Elasticsearch inside the business transaction, the application inserts an outbox event within the same database transaction as the domain change.

If the transaction rolls back, both the business row and the outbox row roll back. If the transaction commits, both persist and CDC can read the event afterward.

An outbox does not turn the database and Elasticsearch into one atomic transaction. Instead, it creates a durable event source so the system can forward and retry until the projection is updated.

### 2.2. Outbox Events Are Business Events

Record events expressing what occurred, such as:

- `OrderPlaced`.
- `OrderPaid`.
- `OrderAddressChanged`.
- `ProductPriceChanged`.
- `CustomerDeactivated`.

Avoid emitting generic notices like `RowUpdated` if consumers must infer business meaning from table schemas.

The event contract should contain sufficient metadata for consumers to identify the entity, ordering, and payload interpretation.

A typical envelope looks like:

```json
{
  "eventId": "01936a9e-3c88-7d40-a4ef-0c8c2f01b001",
  "eventType": "OrderPaid",
  "aggregateType": "Order",
  "aggregateId": "ORD-1001",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-29T10:15:30Z",
  "schemaVersion": 1,
  "payload": {
    "orderId": "ORD-1001",
    "customerId": "CUS-88",
    "status": "PAID",
    "total": 1250000,
    "currency": "VND"
  }
}
```

Key fields:

| Field | Purpose |
|---|---|
| `eventId` | Unique ID for deduplication and tracing |
| `eventType` | Business event name |
| `aggregateType` | Type of entity emitting the event |
| `aggregateId` | Entity key, commonly used as the Kafka key |
| `aggregateVersion` | Monotonically increasing version per aggregate |
| `occurredAt` | Timestamp when the business event occurred |
| `schemaVersion` | Event contract version |
| `payload` | Data consumers need to update projections |

Do not use timestamps as versions if two events can share a timestamp or source clocks are unsynchronized. An aggregate version or sequence managed by the database/domain is better suited for ordering control.

### 2.3. Full-State Events vs. Reference Events

Two common patterns:

- **Data-carrying events:** The payload holds a snapshot of the data consumers need to build the projection. Consumers do not need to call back to the database.
- **ID-only events:** Consumers receive the ID and query the entity back from the source. This reduces message size, but consumers may read a state newer than the event being processed, defeating event ordering.

For event-driven projections, carrying sufficient payload data generally enables more independent processing and deterministic replays. However, avoid stuffing entire rows or sensitive fields into messages when consumers do not need them.

## 3. Designing the Outbox Table

### 3.1. Sample PostgreSQL Schema

Debezium's Outbox Event Router has conventions for columns like `id`, `aggregatetype`, `aggregateid`, `type`, and `payload`. You can extend the table with aggregate version, timestamp, and trace context:

```sql
CREATE TABLE outbox_event (
    id                UUID PRIMARY KEY,
    aggregatetype     VARCHAR(255) NOT NULL,
    aggregateid       VARCHAR(255) NOT NULL,
    type              VARCHAR(255) NOT NULL,
    payload           JSONB NOT NULL,
    aggregate_version BIGINT NOT NULL,
    occurred_at       TIMESTAMPTZ NOT NULL,
    schema_version    INTEGER NOT NULL DEFAULT 1,
    trace_id          VARCHAR(64)
);

CREATE INDEX outbox_event_occurred_at_idx
    ON outbox_event (occurred_at);
```

Following the conventions keeps Outbox Event Router configuration simple. Additional columns can be placed into headers or the envelope if the connector is configured accordingly.

### 3.2. Design Rules

- `id` must be unique and immutable.
- `aggregateid` must be stable; use the same ID across events for an aggregate.
- `aggregatetype` determines the topic group or routing rule.
- `type` describes the event.
- `payload` must conform to the published event schema.
- `aggregate_version` increases monotonically within the aggregate.
- Committed events must not have their contents modified.
- Outbox events should be insert-only; avoid updating rows after CDC has emitted them.
- Retention/cleanup must account for connector lag and replay needs.

Do not treat the outbox as a state table where a `published=true` column is repeatedly updated if using Debezium's Outbox Event Router. The router expects event inserts; updates can trigger warnings or invalid-operation handling. CDC already tracks the transaction log position, so marking rows as published as in traditional polling is unnecessary.

The Outbox Event Router automatically filters `DELETE` operations on the outbox table; row cleanup is not interpreted as a business delete event. If consumers need to delete a Product or Order from projections, emit an explicit business event such as `ProductDeleted` before cleaning up outbox records.

### 3.3. Partitioning and Retention

The outbox can grow quickly. Plan ahead:

- Add a time-based index if needed for cleanup or operational queries.
- Partition by month/day when event volume is high and the database supports it cleanly.
- Purge old data after the defined retention window.
- Monitor table, index, and transaction log sizes.
- Do not purge solely by row age if connectors are still lagging or historical replay is needed.

If using partitioned tables, verify database primary-key/unique-constraint rules and connector table discovery support. Do not introduce partitioning prematurely before measuring size and growth rate.

## 4. Writing Business Data and Outbox in the Same Transaction

### 4.1. Java/Spring Service Example

Suppose a service updates an order and saves an outbox entity using the same datasource and transaction manager:

```java
@Service
public class OrderApplicationService {

    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;
    private final ObjectMapper objectMapper;

    public OrderApplicationService(
        OrderRepository orderRepository,
        OutboxRepository outboxRepository,
        ObjectMapper objectMapper
    ) {
        this.orderRepository = orderRepository;
        this.outboxRepository = outboxRepository;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public void markPaid(String orderId) {
        Order order = orderRepository.findById(orderId)
            .orElseThrow();

        order.markPaid();
        order.incrementVersion();

        orderRepository.save(order);

        OrderPaidPayload payload = new OrderPaidPayload(
            order.getId(),
            order.getCustomerId(),
            order.getStatus().name(),
            order.getTotal(),
            order.getVersion()
        );

        outboxRepository.save(new OutboxEvent(
            UUID.randomUUID(),
            "Order",
            order.getId(),
            "OrderPaid",
            toJson(payload),
            order.getVersion(),
            Instant.now()
        ));
    }

    private String toJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                "Cannot serialize outbox event", e
            );
        }
    }
}
```

If serialization fails, the exception must roll back the transaction. Never catch the exception and commit the business update without writing the outbox row.

Both repositories must share the same database transaction manager. If the outbox writes to a separate datasource, atomicity between the business row and the event is no longer guaranteed.

When multiple transactions can update the same aggregate, version increments must be protected by row locks, optimistic locking, or atomic update statements. Never let two transactions both read version 6 and emit competing version 7 events. If a lost update occurs at the source, Elasticsearch external versioning cannot automatically restore the lost business ordering.

### 4.2. Same-Transaction SQL Example

The same idea can be expressed in SQL:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID',
    version = version + 1,
    updated_at = now()
WHERE id = 'ORD-1001';

INSERT INTO outbox_event (
    id,
    aggregatetype,
    aggregateid,
    type,
    payload,
    aggregate_version,
    occurred_at,
    schema_version
)
VALUES (
    '01936a9e-3c88-7d40-a4ef-0c8c2f01b001',
    'Order',
    'ORD-1001',
    'OrderPaid',
    '{"orderId":"ORD-1001","status":"PAID","total":1250000}',
    7,
    now(),
    1
);

COMMIT;
```

In production code, the payload and aggregate version should be retrieved from the update results within the same transaction. Verify the updated row count; if no order matched, do not emit `OrderPaid`.

### 4.3. Transaction Boundaries and Event Timing

Outbox rows appear in the transaction log only after the transaction commits. CDC must not emit events from rolled-back transactions.

Do not call the Kafka producer directly inside a transactional method hoping a database rollback will retract the message. Message brokers have their own transactions and do not synchronize automatically with database transactions.

## 5. Polling Publishers vs. CDC

### 5.1. Polling Outbox

A background worker periodically queries unsent rows, locks a batch, publishes to Kafka, and updates the row status.

Advantages:

- Easy to implement with common databases and brokers.
- Does not require reading the transaction log.
- Batch size and schedule are easy to control.

Disadvantages:

- Requires managing leases/locks across multiple workers.
- Polling introduces periodic queries and cycle-based latency.
- Contains a failure window between publishing and marking sent.
- Requires duplicate handling and state cleanup.

A polling publisher must still be designed for at-least-once delivery and idempotency. If a worker publishes successfully and crashes before updating the sent flag, the event will be re-published.

### 5.2. Transaction-Log-Based CDC

Change Data Capture reads changes from the database log instead of scanning tables continuously:

- PostgreSQL: logical decoding via WAL, typically using the `pgoutput` plugin.
- MySQL: binlog.
- SQL Server: transaction log / CDC mechanism.
- Oracle: redo log or corresponding CDC mechanism.

Debezium is a popular CDC platform, typically run on Kafka Connect. Connectors read transaction logs, manage offsets/LSNs, and publish change events to Kafka.

### 5.3. Why Does CDC Fit the Outbox Pattern?

CDC provides:

- Emission of events only from committed transactions.
- Elimination of polling queries against the outbox table.
- Change tracking via log positions.
- Low-latency detection of new events.
- Easy fan-out to multiple independent consumers through Kafka.

CDC still requires operating replication slots, log retention, connector offsets, and schema evolution. If a connector stops for too long, WAL/binlogs may be retained and inflate database disk usage.

### 5.4. Direct Business Table CDC vs. Outbox CDC

| Criterion | Direct Business Table CDC | Outbox CDC |
|---|---|---|
| Events | Row/column changes | Named business events |
| Coupling | Consumers depend on DB schema | Consumers depend on event contract |
| Meaning | Technical insert/update/delete | `OrderPaid`, `ProductPriceChanged` |
| Data joining | May require joining multiple tables | Payloads can include needed data |
| Schema evolution | Table changes easily impact consumers | Events can be versioned independently |
| Best suited for | Row replication or data lakes | Service integration and projection updates |

Direct CDC can work well when building data replicas or analytics pipelines aligned with source schemas. For business events, an outbox generally expresses contracts more clearly.

## 6. Debezium Outbox Event Router

### 6.1. Outbox Event Router Conventions

Debezium Outbox Event Router (SMT) reads change events from an outbox table and transforms them into structured messages.

Common conventions:

| Column | Role in Message |
|---|---|
| `id` | Event ID, commonly placed in the `id` header |
| `aggregatetype` | Used for topic routing |
| `aggregateid` | Kafka message key |
| `type` | Event type |
| `payload` | Message value or payload section of the envelope |

By default, topics are named `outbox.event.<aggregatetype>`. Using `aggregateid` as the Kafka key routes events for the same aggregate to the same partition when the default key-based partitioner is used. This helps preserve per-aggregate ordering.

### 6.2. Sample PostgreSQL Connector Configuration

Below is an illustrative configuration for Kafka Connect with the Debezium PostgreSQL Connector. Fields such as password, plugin version, publication, replication slot, and converters must be configured for the actual environment:

```json
{
  "name": "orders-outbox-connector",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "database.hostname": "postgres",
    "database.port": "5432",
    "database.user": "debezium",
    "database.password": "<INJECT_FROM_SECRET_PROVIDER>",
    "database.dbname": "orders",
    "topic.prefix": "commerce",
    "plugin.name": "pgoutput",
    "slot.name": "orders_outbox_slot",
    "publication.name": "orders_outbox_publication",
    "table.include.list": "public.outbox_event",
    "tombstones.on.delete": "false",
    "transforms": "outbox",
    "transforms.outbox.type": "io.debezium.transforms.outbox.EventRouter",
    "transforms.outbox.table.field.event.id": "id",
    "transforms.outbox.table.field.event.key": "aggregateid",
    "transforms.outbox.table.field.event.payload": "payload",
    "transforms.outbox.route.by.field": "aggregatetype"
  }
}
```

This is a sample configuration, not a complete production file. Verify property names against the deployed Debezium version, Kafka Connect converters, plugins, and secret management. Never commit real passwords into connector configs.

### 6.3. PostgreSQL Prerequisites

Running logical decoding typically requires:

- `wal_level=logical`.
- Sufficient `max_replication_slots` and `max_wal_senders`.
- A dedicated replication slot for the connector.
- A publication including the outbox table.
- A database user with schema/table read privileges and appropriate replication permissions.
- Monitoring WAL retained by the replication slot.

Replication slots allow connectors to resume from saved positions, but abandoned slots can retain WAL indefinitely. Monitor the gap between current WAL LSN and `confirmed_flush_lsn`, WAL disk usage, and connector state.

When bootstrapping a connector or changing offset/snapshot modes, clearly define how existing outbox rows should be handled. Test snapshot policies in a lab environment and ensure consumers are idempotent before letting a connector replay historical data.

### 6.4. Topic Keys and Ordering

The Outbox Event Router uses `aggregateid` as the Kafka key by default. This is an important choice:

- Events for the same aggregate usually land in the same partition.
- Kafka guarantees ordering within a single partition.
- Kafka does not guarantee global ordering across partitions.
- If the key or partition count changes, the key-to-partition mapping may shift depending on the partitioner.

If a consumer needs ordered processing for an order, all events for that order must share the same key and the consumer must not process records from the same partition concurrently in a way that breaks order.

### 6.5. Payloads and Schemas

The Outbox Event Router can emit payloads in JSON, Avro, or any format supported by converters. With `JSONB`, payloads are typically forwarded as JSON. If using Avro or a schema registry, manage schema compatibility and corresponding serializers/converters.

Include `schemaVersion` in the event envelope or use a schema registry so consumers know how to decode messages. When adding new fields, prefer backward-compatible changes: old consumers ignore unknown fields, and new consumers supply sensible defaults for absent fields.

## 7. Consumers Updating Elasticsearch

### 7.1. Projection Consumer

The consumer reads events from Kafka, validates schemas, transforms payloads into documents, and writes them to Elasticsearch. A typical consumer performs:

1. Parse the event envelope.
2. Validate `eventId`, `aggregateId`, and `aggregateVersion`.
3. Verify the `schemaVersion`/`eventType` is supported.
4. Construct the projection document.
5. Write via the Bulk API.
6. Classify per-item results.
7. Retry transient errors or route poison events to a DLQ.
8. Commit Kafka offsets only after all preceding events have been safely handled.

Consumers should decouple event-processing logic from Kafka transport so it can be unit-tested with event fixtures and replayed independently.

### 7.2. Using `aggregateId` as Elasticsearch `_id`

For a projection representing an order's current state, use `aggregateId` as `_id`:

```http
POST /_bulk?require_alias=true
{"index":{"_index":"orders-write","_id":"ORD-1001","version":7,"version_type":"external"}}
{"orderId":"ORD-1001","status":"PAID","total":1250000,"aggregateVersion":7,"updatedAt":"2026-11-29T10:15:30Z"}
```

Using the same `_id` prevents duplicate events from creating multiple documents. `require_alias=true` ensures actions target an alias, preventing producers from accidentally writing to physical indexes during rollovers or rebuilds.

If storing event history instead of current state, `_id` should be `eventId` or another unique key per event. Choose document identity according to the projection's purpose.

### 7.3. Bulk API and Per-Item Results

The Bulk API reduces round-trips and suits batch-processing consumers. However, a successful HTTP response does not mean all items succeeded. The consumer must inspect `errors` and each item's outcome.

```http
POST /_bulk?require_alias=true
{"index":{"_index":"orders-write","_id":"ORD-1001","version":7,"version_type":"external"}}
{"orderId":"ORD-1001","status":"PAID","aggregateVersion":7}
{"index":{"_index":"orders-write","_id":"ORD-1002","version":4,"version_type":"external"}}
{"orderId":"ORD-1002","status":"SHIPPED","aggregateVersion":4}
```

Error classification:

| Item Result | Handling |
|---|---|
| `2xx` created/updated | Processed |
| `409` version conflict | Likely stale event or duplicate; check version/ordering |
| `429` rejected execution | Retry with backoff and limit concurrency |
| `5xx`/transient unavailable | Bounded retries, hold offset uncommitted |
| `400` mapping/parsing | Poison event; route to DLQ and alert |
| `401/403` | Credential/privilege misconfiguration; stop or open circuit |

Never infinitely retry mapping or schema errors. A poison event must not lose data; store the full event, topic, partition, offset, key, headers, exception, and retry count in the DLQ.

## 8. Idempotency and Duplicate Delivery

### 8.1. Why Are Duplicates Normal?

A consumer may write to Elasticsearch successfully and crash before committing the Kafka offset. On restart, Kafka redelivers that event. This is normal behavior under at-least-once processing.

You cannot assume end-to-end exactly-once semantics across the database, Kafka, and Elasticsearch merely by enabling Kafka's idempotent producer or transactions. Each system has its own transaction boundary.

### 8.2. Idempotent Projections

A projection consumer should:

- Use a stable document ID.
- Write results using repeatable state-replacement semantics.
- Use `aggregateVersion` to drop older events.
- Deduplicate by `eventId` if the event triggers side effects outside Elasticsearch.
- Commit offsets only after Elasticsearch confirms writes or events are classified as valid duplicates/stale.

If the same event is processed multiple times, the final projection state must remain identical.

### 8.3. External Versioning

Elasticsearch supports external versioning on index and delete operations. With `version_type=external`, a document is written only when the incoming event version is greater than the current version. This prevents late-arriving old events from overwriting newer data.

```http
PUT /orders-v1/_doc/ORD-1001?version=7&version_type=external
{
  "orderId": "ORD-1001",
  "status": "PAID",
  "aggregateVersion": 7
}
```

When event version 6 arrives after version 7, Elasticsearch returns a version conflict instead of overwriting the newer projection.

`external_gte` accepts versions greater than or equal to the current version. This mode should only be used when the same version always represents an identical immutable payload; if two different payloads share a version, the later write will overwrite the earlier data.

External versioning is meaningful only when versions are generated and incremented at the authoritative source, not via independent consumer-side counters.

### 8.4. Distinguishing Stale Events from Real Conflicts

Do not blindly treat every 409 as success. Inspect the current version or compare `aggregateVersion` in the document:

- Destination version is greater than event version: stale event, can be marked stale/duplicate.
- Destination version equals event version and `eventId`/payload match: duplicate.
- Equal versions with differing payloads: contract or source version-generation bug.
- Destination version is lower yet still conflicts: inspect the request and concurrency controls.

Emit metrics for stale events and unexpected conflicts to catch producers generating invalid versions.

## 9. Event Ordering and Out-of-Order Updates

### 9.1. Kafka Ordering Is Per-Partition Only

Kafka preserves record order within a single partition. If the same `aggregateId` is always used as the key, events for that aggregate land in the same partition.

Even so, ordering can still be affected by:

- Multiple producers emitting events concurrently.
- Consumers processing records within the same partition concurrently.
- Retrying one event while subsequent events continue executing.
- Rebalances and replays.
- Changing topic partition counts.

Therefore, Kafka keys provide one layer of ordering support, while `aggregateVersion` serves as the ordering fence at the projection layer.

### 9.2. Versions Must Be Assigned at the Source

Within the same transaction that updates the aggregate, increment the version and record that same version in the outbox. For example, order version 7 emits `OrderPaid`, and version 8 emits `OrderShipped`.

Never generate versions in the consumer by incrementing by one on each received event. Duplicates or replays will skew versions and prevent comparison against source order.

### 9.3. Full-State Events vs. Delta Events

- **Full-state events:** Contain a snapshot of projection state after the change. If a newer event arrives before an older one, external versioning drops the older event.
- **Delta events:** Contain only incremental changes such as adding 1 to quantity or adding an amount. Processing out of order or duplicating them produces incorrect results.

For Elasticsearch search projections, full-state events are typically simpler and easier to make idempotent. Delta events require sequence numbers, durable deduplication, and exact event application logic.

## 10. Delete Events and Tombstones

### 10.1. Entity Deletion at the Source

When an order or product is deleted, emit a meaningful event like `ProductDeleted`. The consumer must delete or mark the target document.

If an event is emitted after deleting a row without `aggregateId`/`version` in its payload, consumers may not know which document to delete. Delete events must therefore preserve the aggregate's key and version.

### 10.2. Soft-Delete / Tombstone Documents

A safe projection pattern is writing a tombstone document:

```http
PUT /products-write/_doc/PRD-1001?version=12&version_type=external
{
  "productId": "PRD-1001",
  "aggregateVersion": 12,
  "deleted": true,
  "deletedAt": "2026-11-29T11:00:00Z"
}
```

Application search queries exclude documents with `deleted=true`. Using `must_not` with a `term` query on `deleted: true` still keeps older documents lacking the `deleted` field; if filtering with `term` on `deleted: false`, ensure all existing documents have been backfilled with `false`. Tombstones retain the version so late-arriving older events cannot recreate deleted documents.

Tombstones can be cleaned up after a sufficiently long period, taking into account the replay window, Kafka retention, and snapshots/rebuilds. Deleting tombstones too early allows old events to recreate documents.

### 10.3. Physical Deletes

The Bulk API supports delete actions with `version`/`version_type`. However, Elasticsearch keeps internal delete-version tombstones only for a configurable interval. Once deletion metadata expires, an older event can recreate the document if replay consumers no longer know the deletion version.

For systems with multi-day replay capabilities, soft-delete tombstones or a durable deletion ledger are usually easier to control than bare physical deletes.

## 11. Retries, DLQ, and Replay

### 11.1. Retrying by Error Category

Retry with backoff for transient errors such as 429, 502, 503, or network timeouts. Use exponential backoff, jitter, and a retry cap.

Do not keep retrying:

- Mapping exceptions caused by wrong field types.
- Unsupported event schemas.
- Oversized or malformed documents.
- Authorization failures.
- Version conflicts already identified as stale.

### 11.2. Dead-Letter Queue

When an event cannot be processed within the retry policy, persist it to a DLQ. A DLQ record should contain:

- Original event envelope.
- Topic, partition, offset, and Kafka key.
- Event ID and aggregate ID/version.
- Error details and necessary stack/context.
- Failure timestamp and retry count.
- Consumer version and schema version.

The DLQ needs access controls, retention, and a fix/replay workflow. Payloads may contain sensitive data, so encrypt and restrict read permissions.

### 11.3. Controlled Replay

Before replaying:

1. Verify the root error has been fixed.
2. Determine whether the event is stale.
3. Preserve the original `eventId`, `aggregateId`, and `aggregateVersion`.
4. Never replay with a newly fabricated version.
5. Replay in aggregate-key order if ordering matters.
6. Monitor version conflicts and projection lag.
7. Mark DLQ records processed only after verifying outcomes.

Never blast an entire DLQ back into production simultaneously without estimating Elasticsearch load and impact on live consumers.

## 12. Committing Kafka Offsets at the Right Time

### 12.1. Write to ES First, Commit Offset Afterward

For manual consumers, the basic sequence is:

```text
poll Kafka records
validate and transform event
write event to Elasticsearch
wait for per-item bulk results
commit offset only after safe completion
```

If offsets are committed before Elasticsearch confirms writes, a consumer crash can permanently skip events. If ES writes complete before committing, events may be redelivered; idempotency and external versioning handle that safely.

### 12.2. Handling Batches and Per-Partition Offsets

A single poll can return records from multiple partitions. Only commit offsets contiguously completed in order within each partition.

If record offset 12 fails while offset 13 succeeds, do not commit 14 if doing so would skip offset 12 on restart. Pause the partition, retry/DLQ the failed record, and then resume committing contiguous completed offsets.

If processing concurrently, track completion state per partition so later records are never committed ahead of incomplete earlier records.

### 12.3. Consumer Rebalances

When a partition is revoked and assigned to another consumer:

- Stop accepting new work from the revoked partition.
- Wait for or cancel in-flight work per policy.
- Commit the last safely completed offset.
- Never commit records belonging to unconfirmed Bulk requests.
- Ensure the new worker can reprocess uncommitted events.

Using cooperative rebalancing or appropriate settings reduces disruption, but does not replace idempotent processing.

## 13. Rebuilding Elasticsearch Indexes from Snapshots and CDC

### 13.1. Why Rebuild?

A projection may require rebuilding when:

- Incompatible mapping changes occur.
- Event transformation logic changes.
- An index is corrupted or data is accidentally deleted.
- Changing to a new shard layout.
- Backfilling fields or recomputing derived data.

Do not rely on replaying Kafka indefinitely. Kafka retention is bounded, and topics may no longer contain all required history.

### 13.2. Creating a New Index Version

Create a new index with verified mappings, settings, and lifecycle policies:

```http
PUT /orders-v2
{
  "settings": {
    "number_of_shards": 3,
    "number_of_replicas": 1
  },
  "mappings": {
    "properties": {
      "orderId": { "type": "keyword" },
      "status": { "type": "keyword" },
      "aggregateVersion": { "type": "long" },
      "updatedAt": { "type": "date" },
      "deleted": { "type": "boolean" }
    }
  }
}
```

Consumers should support destination aliases or configurable target indexes so data can be loaded into the new index without modifying business services.

### 13.3. Synchronizing Snapshots with CDC

A rebuild process must establish a consistent boundary between the snapshot and the event stream. Exporting the database first and then starting CDC loses changes occurring in between. Replaying CDC and then letting an old snapshot overwrite the newer projection regresses versions.

One approach:

1. Create the new destination index.
2. Start or establish the CDC stream at a recoverable LSN/offset.
3. Capture a consistent snapshot of source data using the strategy supported by the database/CDC connector.
4. Load the snapshot into the new index with source `aggregateVersion`.
5. Replay CDC events occurring after the snapshot boundary into the same index.
6. Use external versioning so higher-version events beat older snapshot rows.
7. Wait for consumer lag to drop to an acceptable threshold.
8. Reconcile counts and sample records.
9. Atomically swap the read alias to the new index.
10. Retain the old index during the rollback window.

Debezium manages snapshots and offsets specifically per connector. When using snapshot modes, understand which tables the connector snapshots, where streaming resumes, and how restarts behave. Never assume an ordinary SQL export aligns automatically with an LSN.

### 13.4. Alias Cutover

Use a single Update Aliases request to switch the read alias:

```http
POST /_aliases
{
  "actions": [
    {
      "remove": {
        "index": "orders-v1",
        "alias": "orders-read"
      }
    },
    {
      "add": {
        "index": "orders-v2",
        "alias": "orders-read"
      }
    }
  ]
}
```

Alias updates apply atomically in cluster metadata. Before cutover, verify the new index holds complete data and consumers continue writing to the proper destination after the swap.

## 14. Event Schema Evolution

### 14.1. Versioning Events

Event schemas evolve over time. Clearly define:

- Event type.
- Schema version.
- Required/optional fields.
- Default values.
- Semantic meaning of each field.
- Compatibility policy.

For instance, adding a `paymentMethod` field can be backward-compatible if older consumers ignore unknown fields. Changing `total` from VND to cents without changing the name or version can cause consumers to misinterpret values.

### 14.2. Consumer Upcasting

Consumers can translate older event schemas to the current internal model via upcasters:

- Version 1 lacks `currency`: assign a defined default.
- Version 2 includes `currency`: read directly.
- Version 3 restructures `address`: convert into the canonical address model.

Do not rely on ad-hoc guesswork to transform old data. Upcasting rules must be deterministic and covered by test fixtures for every version.

### 14.3. Topics and Schema Registries

With multiple producers/consumers, a schema registry helps enforce compatibility. Decide on a compatibility mode suited to producer and consumer deployment order.

Do not alter the event schema merely because Elasticsearch mappings changed. Event contracts reflect business domain events; projection mappings are purely a consumer concern.

## 15. Monitoring and Measuring Projection Lag

### 15.1. Layers to Observe

| Component | Metrics |
|---|---|
| Database | Transaction rate, outbox insert rate, WAL/binlog growth |
| Replication slot | Retained WAL, confirmed flush LSN, slot lag |
| Debezium | Connector/task state, source lag, snapshot progress, errors |
| Kafka | Topic throughput, partition distribution, consumer lag |
| Consumer | Records processed, retries, DLQ, rebalances, processing latency |
| Elasticsearch | Bulk latency, item failures, 429s, indexing pressure, cluster health |
| Projection | Event age, source vs. destination version, missing aggregates |

### 15.2. Defining Projection Lag

A simple measurement:

```text
projection_lag =
    elasticsearch_applied_at - event_occurred_at
```

Also measure time from database commit to Kafka publish and from Kafka publish to Elasticsearch apply. `occurredAt` may reflect business event time rather than commit time; use CDC source timestamps or commit timestamps when decomposing per-stage lag accurately.

Track p50/p95/p99 percentiles rather than averages alone. Specific aggregates may stall long behind due to poison events or hot partitions even while average lag looks low.

### 15.3. Alerting

Configure alerts for:

- Connector task `FAILED` or LSN not advancing.
- Replication slot retaining WAL past threshold.
- Kafka consumer lag continuously rising.
- DLQ rate greater than 0 or spiking sharply.
- Elasticsearch bulk 429/5xx increases.
- Projection lag exceeding SLA.
- Event version gaps or abnormal conflicts.
- Destination index becoming read-only or cluster going red.

## 16. Security and Data Permissions

- Use separate database roles for applications and Debezium.
- Grant least-privilege replication and table-read permissions.
- Encrypt connections for databases, Kafka, and Elasticsearch.
- Manage credentials via a secret manager.
- Never include passwords in committed connector configs.
- Strip or tokenize unnecessary PII in event payloads.
- Restrict consumer write permissions to only the target Elasticsearch alias/index.
- Use `require_alias=true` on bulk writes to prevent writing to physical indexes by mistake.
- Protect the DLQ since it stores raw payloads and errors.
- Audit replay, rebuild, and alias-switch operations.

The outbox can contain sensitive data copied from the domain. Define retention, encryption at rest, access controls, and deletion workflows per data policy.

## 17. Architectural Options

| Architecture | Pros | Limitations |
|---|---|---|
| App dual-write DB + ES | Easy to start | Non-atomic, prone to data drift |
| Transactional outbox + polling | No CDC connector needed | Polling overhead, locking, publish/mark race |
| Transactional outbox + Debezium + Kafka | Durable stream, fan-out, replay, CDC offsets | More operational components |
| Direct business table CDC | Good for row replication/data lakes | Coupled to DB schema, lacks domain intent |
| DB transaction + after-commit callback | Simple for auxiliary tasks | Crash after commit loses callbacks without a durable queue |

No single choice fits every system. For business domains requiring reliable sync and multiple consumers, outbox + CDC is often worth considering. For smaller applications with simpler requirements, polling an outbox can suffice.

## 18. Troubleshooting

| Symptom | Possible Cause | Remediation |
|---|---|---|
| Business row exists but no event | Outbox outside transaction or code path skipped insert | Inspect transaction manager and all business branches |
| Duplicate events appear | Consumer crashed before offset commit or connector replayed | Use `eventId`, stable document ID, and versioning |
| Events arrive out of order | Unstable key, multiple partitions, or concurrent processing | Key by `aggregateId` and enforce `aggregateVersion` |
| Connector LSN stops advancing | Replication slot, permission, or task error | Inspect connector logs, slot, and PostgreSQL |
| WAL grows continuously | Slot holding logs while connector stopped/lagging | Restore connector or handle slot per runbook |
| Kafka lag grows | Slow consumer, hot partition, or ES overload | Scale consumers, tune batches, apply backpressure |
| Bulk returns HTTP 200 yet data missing | Individual bulk items failed | Inspect per-item results and retry/DLQ |
| 409 version conflicts spike | Old events, duplicates, or faulty version source | Compare `aggregateVersion` and `eventId` |
| Deleted document resurrects | Tombstone removed too early or non-versioned delete | Use soft-delete tombstones and replay policies |
| Rebuild misses recent changes | Snapshot and CDC lacked a consistent boundary | Align snapshot/LSN with replay |
| Consumer loops on poison event | Mapping or schema incompatibility | Route to DLQ, fix contract/mapper, then replay |
| Alias cutover disrupts writes | Consumer writes physical index or alias lacks write index | Target stable alias and smoke test before cutover |

## 19. End-to-End Lab Exercise

Build an order synchronization pipeline from PostgreSQL to Elasticsearch.

### 19.1. Prepare the Database

Create `orders` and `outbox_event` tables. The outbox includes `eventId`, `aggregateType`, `aggregateId`, `type`, `payload`, `aggregateVersion`, and `occurredAt`.

### 19.2. Create the Business Transaction

Implement a `markPaid` service:

1. Load the order.
2. Transition status to `PAID`.
3. Increment aggregate version.
4. Save the order.
5. Build the `OrderPaid` payload.
6. Insert the outbox event.
7. Commit in a single transaction.

Test throwing an exception after inserting the outbox row but before committing, and verify that both changes roll back.

### 19.3. Configure Debezium

1. Enable logical replication on the lab PostgreSQL instance.
2. Create a replication role, publication, and slot.
3. Register the PostgreSQL connector.
4. Configure `table.include.list` for the outbox.
5. Enable the Outbox Event Router.
6. Verify the `outbox.event.Order` topic.
7. Check that the message key is `aggregateId` and headers carry the event ID.

### 19.4. Build the Consumer

1. Consume `OrderPaid` events.
2. Validate the event schema.
3. Map the payload to `OrderDocument`.
4. Index through the `orders-write` alias.
5. Apply `aggregateVersion` with external versioning.
6. Commit offsets after all bulk items are handled.
7. Simulate duplicates and confirm documents are not duplicated.
8. Emit event version 8 before version 7 and confirm version 7 does not overwrite.
9. Trigger a mapping failure to test the DLQ.

### 19.5. Rebuild and Cutover

1. Create `orders-v2`.
2. Load a snapshot with source `aggregateVersion`.
3. Replay CDC after the snapshot boundary.
4. Wait for consumer lag to reach an acceptable threshold.
5. Compare counts and sample documents.
6. Swap `orders-read` to `orders-v2`.
7. Verify application queries.
8. Keep `orders-v1` for the rollback window.

### 19.6. Failure Scenarios to Test

- Kill the application right after database commit.
- Restart the Debezium connector.
- Stop the Kafka consumer before committing offsets.
- Force Elasticsearch to return 429.
- Send duplicate events.
- Send out-of-order events.
- Send an event with an unsupported `schemaVersion`.
- Replay the DLQ after fixing the error.
- Create a tombstone and replay an older event.
- Rebuild the index while new transactions continue arriving at the source.

## 20. Production Checklist

- [ ] Database is the source of truth and the Elasticsearch projection is rebuildable.
- [ ] Business update and outbox insert share the same DB transaction.
- [ ] Events include a unique `eventId`, `aggregateId`, and `aggregateVersion`.
- [ ] Event payloads carry `schemaVersion` and an explicit contract.
- [ ] Outbox rows are immutable and insert-only per router conventions.
- [ ] Polling vs. CDC is selected based on load and operational requirements.
- [ ] Debezium connector has appropriate replication slot/publication/permissions.
- [ ] Outbox Event Router uses `aggregateId` as the Kafka key.
- [ ] Consumers are idempotent and handle duplicates.
- [ ] Source versions protect projections from stale events.
- [ ] Bulk item errors are handled individually, not just via HTTP status.
- [ ] Kafka offsets commit only after records are safely handled.
- [ ] Retries use backoff; poison events have a DLQ and replay runbook.
- [ ] Delete events use a versioning/tombstone strategy.
- [ ] Snapshot rebuilds align with a CDC boundary/LSN.
- [ ] Destinations are validated prior to alias cutover.
- [ ] Reconciliation exists between source and projection.
- [ ] Monitoring covers WAL, connector lag, Kafka lag, DLQ, and projection lag.
- [ ] Event payloads and DLQs are secured as business data.
- [ ] Runbooks exist for connector restarts, replays, rebuilds, and rollbacks.

## 21. Review Questions

1. Why doesn't writing to the database and then writing to Elasticsearch in the same method form an atomic transaction?
2. What does a transactional outbox guarantee when a business transaction commits or rolls back?
3. Why should events describe business actions instead of merely emitting row updates?
4. How does transaction-log-based CDC (WAL/binlog) differ from polling a table?
5. Why does Debezium Outbox Event Router use `aggregateid` as the Kafka key?
6. Within what scope does Kafka guarantee ordering?
7. Why must consumers tolerate duplicate deliveries?
8. How does `aggregateVersion` protect projections?
9. What is the difference between `external` and `external_gte` versioning?
10. Why are soft-delete tombstones helpful when replaying old events?
11. Why is an HTTP 200 from the Bulk API insufficient to commit offsets?
12. Why must offsets be committed only after Elasticsearch acknowledges writes?
13. How should offsets be handled when one record in a batch fails?
14. Why do snapshots and CDC require a consistent boundary?
15. Which metrics should be monitored to detect projection lag?
16. When should a DLQ be used and what are the prerequisites for replaying events?

## 22. References

- [Debezium Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
- [Debezium PostgreSQL Connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)
- [Debezium Architecture](https://debezium.io/documentation/reference/stable/architecture.html)
- [Elasticsearch Bulk API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-bulk)
- [Elasticsearch Index API and versioning](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-index)
- [Elasticsearch Delete API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-delete)
- [Kafka Consumer configuration](https://kafka.apache.org/documentation/#consumerconfigs)
- [Kafka design and delivery semantics](https://kafka.apache.org/documentation/#design)

Transactional outbox paired with CDC establishes a durable path from business transactions to search projections. The database commits only once for both business state and the outbox event; the connector forwards committed events to Kafka; the consumer updates Elasticsearch using stable document IDs and source versions. Combined with idempotency, ordering, DLQs, replays, snapshot/CDC boundaries, and reconciliation, the system withstands retries, restarts, and rebuilds while keeping data drift under control.
