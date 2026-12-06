# Transactional Outbox and Database Atomicity

## Lesson Objectives

A service often needs to update business data in a database and simultaneously emit an event to Kafka. If the service writes to the database first and then sends to Kafka, the process can crash between the two operations and lose the event. If it sends to Kafka first and the database rolls back, consumers may receive an event describing a change that was never committed. This is the dual-write problem.

The Transactional Outbox solves this problem by writing the business change and an outbox record within the same database transaction. A separate relay reads the outbox and publishes events to Kafka. When using CDC, Debezium reads the database transaction log to turn outbox changes into Kafka records.

This lesson covers atomicity at the database boundary, the two relay approaches (polling and CDC), outbox table structure, Spring/JPA integration, Debezium Outbox Event Router, delivery semantics, idempotency, ordering, cleanup, recovery, and failure testing.

After this lesson, learners will be able to:

- Explain the dual-write problem between databases and Kafka.
- Describe why business rows and outbox rows must reside in the same DB transaction.
- Design an outbox table with event ID, aggregate key, event type, payload, and sequence.
- Compare polling publishers with CDC relays.
- Integrate transactional outbox in Spring Boot/JPA.
- Configure Debezium Outbox Event Router at a foundational level.
- Understand at-least-once delivery and handle duplicates in consumers.
- Design per-aggregate ordering and verify event sequences.
- Manage retries, poison events, outbox retention, and connector recovery.
- Test crash scenarios at each commit boundary.

## 1. The Dual-Write Problem

Suppose an order creation API needs to:

1. Persist the order to the database.
2. Emit an `OrderCreated` event to Kafka for inventory, billing, and notification processing.

The two systems have independent transactions: the database transaction and the Kafka produce operation. Without a coordination solution, there is no atomic transaction spanning both systems.

### 1.1. Database First, Kafka Second

~~~mermaid
sequenceDiagram
    participant S as Order service
    participant DB as Database
    participant K as Kafka
    S->>DB: INSERT order
    DB-->>S: COMMIT succeeded
    Note over S: Process crash
    S-xK: OrderCreated not published
~~~

The database contains the order, yet Kafka lacks the event. Downstream services remain unaware the new order was created. Without reconciliation, state across systems diverges.

### 1.2. Kafka First, Database Second

~~~mermaid
sequenceDiagram
    participant S as Order service
    participant K as Kafka
    participant DB as Database
    S->>K: Publish OrderCreated
    K-->>S: ACK
    S->>DB: INSERT order
    DB--xS: Rollback / error
~~~

Kafka contains the event, yet the database lacks the corresponding order. Consumers may execute business actions based on an uncommitted change.

### 1.3. Why Not Just Use `@Transactional`?

Spring's `@Transactional` typically controls the transaction of one specific transaction manager, such as the database transaction manager. Calling `KafkaTemplate.send()` inside that method does not automatically make Kafka and the database a distributed atomic transaction.

Kafka transactions can atomically commit Kafka records and consumer offsets within Kafka. They do not automatically encompass PostgreSQL, MySQL, or other database transactions.

Transactional Outbox does not attempt to build a distributed transaction between the database and Kafka. It places the intent to emit an event inside the same database transaction as the business change, then relays the event after the transaction commits.

## 2. Principles of Transactional Outbox

Within a single DB transaction, the service performs two operations:

- Write or update business data.
- Write a row describing the event to emit into the outbox table.

If the transaction commits, both rows exist. If the transaction rolls back, neither row exists. The relay only reads committed outbox rows and publishes them to Kafka.

~~~mermaid
flowchart TB
    A[Application command] --> B[Begin DB transaction]
    B --> C[Update business tables]
    B --> D[Insert outbox event]
    C --> E{DB commit?}
    D --> E
    E -->|Rollback| F[Neither business change nor outbox event exists]
    E -->|Commit| G[Business data and outbox event coexist]
    G --> H[Outbox relay]
    H --> I[Kafka topic]
    I --> J[Consumers]
~~~

Atomicity is guaranteed inside the database: business data and event intent commit or roll back together. Sending to Kafka is an asynchronous step afterward; therefore the relay needs retries and consumers must handle duplicates.

### 2.1. Sample Outbox Table

A general outbox table may look like:

~~~sql
CREATE TABLE outbox_event (
    id              UUID PRIMARY KEY,
    aggregatetype   VARCHAR(255) NOT NULL,
    aggregateid     VARCHAR(255) NOT NULL,
    type            VARCHAR(255) NOT NULL,
    payload         JSONB NOT NULL,
    occurred_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    sequence_no     BIGINT,
    published_at    TIMESTAMPTZ,
    claimed_by      VARCHAR(255),
    claim_token     UUID,
    lease_until     TIMESTAMPTZ,
    attempts        INTEGER NOT NULL DEFAULT 0,
    last_error      TEXT
);

CREATE INDEX idx_outbox_pending
    ON outbox_event (occurred_at, id)
    WHERE published_at IS NULL;

CREATE INDEX idx_outbox_aggregate_sequence
    ON outbox_event (aggregateid, sequence_no);
~~~

Meaning of each field:

| Field | Role |
|---|---|
| `id` | Unique event ID, stable across retries |
| `aggregatetype` | Aggregate type, e.g., `Order` or `Payment` |
| `aggregateid` | Aggregate ID, used as Kafka key |
| `type` | Event type, e.g., `OrderCreated` |
| `payload` | Event content per data contract |
| `occurred_at` | Business occurrence timestamp |
| `sequence_no` | Event order within an aggregate if strict ordering control is needed |
| `published_at` | Time the relay confirmed Kafka publish succeeded |
| `claimed_by` / `claim_token` | Worker and token holding the lease when using a polling relay |
| `lease_until` | Claim expiration so another worker can take over |
| `attempts` / `last_error` | Tracks relay retries and errors |

This is an illustrative schema for a polling relay. When using Debezium CDC, `published_at`, `claimed_by`, and lease columns are not strictly necessary; the outbox table usually keeps the event fields required by Event Router. Avoid adding polling operational columns to a CDC table if the connector does not need them, as every update could also generate a CDC event.

### 2.2. Event Payload and Metadata

The payload should be an event defined by a data contract, not necessarily an entire database row. The event should carry the data consumers need to react to the business change.

Example:

~~~json
{
  "eventId": "8a8f2b48-49ab-4ed6-9c64-4e0c8a3b5f21",
  "eventType": "OrderCreated",
  "orderId": "order-42",
  "sequence": 1,
  "occurredAt": "2026-11-20T10:15:30Z",
  "customerId": "customer-7",
  "total": {
    "amount": "125000.00",
    "currency": "VND"
  }
}
~~~

The event ID must remain unchanged when the relay retries. The aggregate ID works well as the Kafka key if per-aggregate ordering is required. Timestamps aid observability, though they should not serve as the sole sequence because clocks can skew and multiple events can share a timestamp.

## 3. Writing Business Data and Outbox Row in the Same Transaction

The critical requirement is that both operations participate in the same database transaction and the same transaction manager. If the business row writes to database A while the outbox row writes to database B, this pattern no longer guarantees atomicity.

### 3.1. Spring Boot and JPA Example

Minimal outbox entity:

~~~java
import java.time.Instant;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

@Entity
@Table(name = "outbox_event")
public class OutboxEvent {

    @Id
    private UUID id;

    @Column(nullable = false)
    private String aggregatetype;

    @Column(nullable = false)
    private String aggregateid;

    @Column(nullable = false)
    private String type;

    @Column(nullable = false, columnDefinition = "jsonb")
    @JdbcTypeCode(SqlTypes.JSON)
    private JsonNode payload;

    @Column(nullable = false)
    private Instant occurredAt;

    protected OutboxEvent() {
    }

    public OutboxEvent(
            UUID id,
            String aggregatetype,
            String aggregateid,
            String type,
            JsonNode payload,
            Instant occurredAt) {
        this.id = id;
        this.aggregatetype = aggregatetype;
        this.aggregateid = aggregateid;
        this.type = type;
        this.payload = payload;
        this.occurredAt = occurredAt;
    }
}
~~~

Business service:

~~~java
import java.time.Instant;
import java.util.UUID;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final OrderRepository orderRepository;
    private final OutboxEventRepository outboxRepository;
    private final ObjectMapper objectMapper;

    public OrderApplicationService(
            OrderRepository orderRepository,
            OutboxEventRepository outboxRepository,
            ObjectMapper objectMapper) {
        this.orderRepository = orderRepository;
        this.outboxRepository = outboxRepository;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public Order createOrder(CreateOrderCommand command) {
        Order order = Order.create(command);
        orderRepository.save(order);

        UUID eventId = UUID.randomUUID();
        OrderCreated event = OrderCreated.from(order, eventId);

        JsonNode payload = objectMapper.valueToTree(event);
        outboxRepository.save(new OutboxEvent(
            eventId,
            "Order",
            order.getId().toString(),
            "OrderCreated",
            payload,
            Instant.now()
        ));

        return order;
    }
}
~~~

`OrderRepository`, `OutboxEventRepository`, `Order`, `CreateOrderCommand`, and `OrderCreated` are illustrative application types. The key point is that both repositories share the same `DataSource` and transaction manager. If event serialization fails, the exception must roll back the transaction so the business row is not committed without an outbox event.

With Hibernate 6 and PostgreSQL `JSONB`, the example uses `JsonNode` with `JdbcTypeCode(SqlTypes.JSON)` to store a JSON object rather than a JSON string encoded inside another JSON string. Exact mapping depends on Hibernate version and database dialect; use the corresponding converter or JSON type mapping if your project uses a different version.

### 3.2. Things to Check with `@Transactional`

- The method must execute through the Spring transaction proxy; self-invocation can bypass the proxy.
- Both repositories must join the same transaction manager.
- Do not call `KafkaTemplate` to publish directly as a mandatory step of the database transaction.
- Exceptions failing serialization or outbox insertion must trigger rollback per rollback rules.
- If using multiple databases, clearly define transaction boundaries and adopt an appropriate alternative solution.
- Do not return a success response before the database transaction commits.

If a client may retry an order creation command after an HTTP timeout, an idempotency key is required at the command/API boundary. The event ID generated during each execution is only stable for relay retries of that single execution; it does not prevent two identical commands from creating two orders and two outbox events.

Spring rolls back on `RuntimeException` and `Error` by default; checked exceptions require configuring `rollbackFor` to trigger rollback. In the example, `ObjectMapper.valueToTree` converts mapping errors into a runtime exception; if using APIs throwing checked exceptions, declare rollback rules explicitly.

### 3.3. Transaction Boundaries in the Service

A single transaction must encompass both business updates and outbox inserts. Avoid calling a separate service that commits the outbox before the business update commits, or using `REQUIRES_NEW` for the outbox when atomicity between the two operations is required.

If business logic writes across multiple tables, write all changes and corresponding events in the same transaction. One command may produce multiple outbox events, but all must commit or roll back together with the business change.

## 4. Two Ways to Relay the Outbox

Committed outbox rows must be transformed into Kafka records. Two common implementation approaches:

| Relay approach | How it works | Best suited for |
|---|---|---|
| Polling publisher | A service periodically queries the outbox table and publishes events | Simpler systems wanting direct control over retries/leases |
| CDC relay | A connector reads the database transaction log and emits change events to Kafka | Decoupling the relay from the application and leveraging log-based CDC |

Do not run both a polling publisher and Debezium publishing the same outbox table into the same stream unintentionally, as consumers will receive duplicate events.

## 5. Polling Publisher

A polling publisher periodically fetches unpublished rows, sends them to Kafka, and marks them published after receiving broker acknowledgement.

~~~mermaid
sequenceDiagram
    participant R as Outbox relay
    participant DB as Database
    participant K as Kafka
    R->>DB: Claim batch pending rows
    DB-->>R: Rows + claim token
    loop Each event
        R->>K: Send record (key=aggregateid)
        K-->>R: Produce ACK
        R->>DB: Mark published_at
        DB-->>R: Update committed
    end
~~~

### 5.1. Claiming Rows Safely with Multiple Workers

When multiple relay workers query pending rows concurrently, they must not publish the same row uncontrollably. PostgreSQL supports `FOR UPDATE SKIP LOCKED` so workers claim distinct rows in short transactions.

One implementation uses leases:

~~~sql
WITH picked AS (
    SELECT id
    FROM outbox_event
    WHERE published_at IS NULL
      AND (lease_until IS NULL OR lease_until < now())
    ORDER BY occurred_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_event AS e
SET claimed_by = :worker_id,
    claim_token = :claim_token,
    lease_until = now() + interval '30 seconds',
    attempts = attempts + 1
FROM picked
WHERE e.id = picked.id
RETURNING e.*;
~~~

The claim transaction finishes quickly, releasing row locks. The worker sends events to Kafka outside the claim transaction. After receiving the produce ACK, the worker updates `published_at` provided `claim_token` still matches:

~~~sql
UPDATE outbox_event
SET published_at = now(),
    claimed_by = NULL,
    claim_token = NULL,
    lease_until = NULL,
    last_error = NULL
WHERE id = :event_id
  AND claim_token = :claim_token
  AND published_at IS NULL;
~~~

The claim token prevents an older worker from updating status after its lease expired and another worker claimed the row. It does not prevent Kafka from receiving duplicates if the old worker published before losing its lease; consumers still require idempotency.

### 5.2. Why Not Mark Published Before Sending?

If `published_at` is updated before sending to Kafka, the process can crash after the DB commit but before Kafka receives the record. The outbox row is already treated as done and the event is lost.

The safer order is:

1. Claim row.
2. Send to Kafka.
3. Wait for broker ACK.
4. Mark published.

This order can produce duplicates if the process crashes after step 3 and before step 4. That is a deliberate trade-off prioritizing zero lost events.

The relay producer should configure appropriate durability, typically `acks=all` and `enable.idempotence=true` along with retries/timeouts suited to the Kafka client version. Idempotence handles protocol-level retry duplicates within a producer session; it does not eliminate duplicates caused by relay restarts after Kafka ACKed before the database recorded `published_at`.

### 5.3. At-Least-Once Delivery

Polling relays typically provide at-least-once delivery:

- If sending fails before the broker receives the record, the worker retries.
- If the broker received the record but the ACK was lost, the worker may resend.
- If ACK was received yet the DB was not marked published, another worker may resend after lease timeout.

Hence, an event can appear multiple times in Kafka. A stable event ID acts as the idempotency key for consumers to detect duplicates.

### 5.4. Retries and Poison Events

When Kafka is unavailable, the relay must retry with backoff and jitter. When a payload is malformed or topic/ACL config is wrong, infinite retries can cause one row to block others.

Persist:

- `attempts`.
- Truncated `last_error` stripped of secrets.
- Next retry timestamp.
- Claim/lease state.
- Status indicating manual intervention needed if thresholds are exceeded.

Never delete an event simply because retries exceeded a limit. Move it to a `quarantine`/`failed` state with auditing and alerts; skip only with business approval and a data recovery path.

### 5.5. Polling Does Not Guarantee Full Per-Aggregate Ordering

`ORDER BY occurred_at` is not enough to guarantee database commit order. Multiple workers using `SKIP LOCKED` may claim a later event for the same aggregate before an earlier one. Network latency and retries can also reorder publishes.

If ordering matters:

- Assign monotonically increasing `sequence_no` in the same aggregate transaction.
- Claim/serialize publishing per aggregate or assign one worker per shard.
- Prevent sequence N+1 from overtaking N until N publishes successfully.
- Use `aggregateid` as the Kafka key so events for the same aggregate land in the same partition.
- Consumers verify sequences and detect gaps/duplicates.

Timestamps serve observability, while `sequence_no` expresses business order clearly.

## 6. CDC Relay with Debezium

CDC (Change Data Capture) reads committed changes from the database transaction log instead of continuously querying the outbox table. A Debezium connector tails logs such as PostgreSQL WAL or MySQL binlog and emits change events to Kafka.

With Transactional Outbox, Debezium's Outbox Event Router SMT transforms changed outbox rows into Kafka records with configured keys, topics, headers, and payloads.

~~~mermaid
flowchart LR
    A[Spring service] --> B[DB transaction]
    B --> C[Business tables]
    B --> D[Outbox table]
    D --> E[DB transaction log<br/>WAL / binlog]
    E --> F[Debezium connector]
    F --> G[Outbox Event Router SMT]
    G --> H[Kafka topic]
    H --> I[Consumers]
~~~

CDC does not require the application to mark `published_at` per row as polling does. The connector manages its log-reading position using offsets and the database replication slot/binlog position.

### 6.1. Debezium PostgreSQL Configuration Example

Illustrative configuration for the Kafka Connect REST API and Debezium PostgreSQL connector:

~~~json
{
  "name": "orders-outbox-connector",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "tasks.max": "1",
    "database.hostname": "postgres",
    "database.port": "5432",
    "database.user": "debezium",
    "database.password": "<externalized-secret>",
    "database.dbname": "orders",
    "topic.prefix": "orders-db",
    "plugin.name": "pgoutput",
    "slot.name": "orders_outbox_slot",
    "publication.name": "orders_outbox_publication",
    "table.include.list": "public.outbox_event",
    "tombstones.on.delete": "false",
    "transforms": "outbox",
    "transforms.outbox.type": "io.debezium.transforms.outbox.EventRouter",
    "transforms.outbox.table.field.event.id": "id",
    "transforms.outbox.table.field.event.key": "aggregateid",
    "transforms.outbox.table.field.event.type": "type",
    "transforms.outbox.table.field.event.payload": "payload",
    "transforms.outbox.route.by.field": "aggregatetype"
  }
}
~~~

Configuration names and properties may vary by Debezium version. Production configs also require database/schema/table permissions, publication, replication slot, plugin, Kafka Connect converters, and Schema Registry if using schema-aware payloads.

The example contains no real secrets. Kafka Connect configs can reference credentials in a config store or externalized secrets; never commit passwords to source control.

### 6.2. Outbox Event Router Mapping

For a table with fields `id`, `aggregatetype`, `aggregateid`, `type`, and `payload`:

| Outbox field | Role in event |
|---|---|
| `id` | Event ID |
| `aggregatetype` | Value used to route the topic |
| `aggregateid` | Kafka record key |
| `type` | Event type, typically placed in header |
| `payload` | Kafka record value |

In the illustrative config, topics are routed by `aggregatetype` and the key is `aggregateid`. If different routing rules are needed, configure `route.by.field` and `route.topic.replacement` per the documentation of your Debezium version.

### 6.3. JSON Payloads

Outbox Event Router processes payloads according to the converter and connector configuration. With PostgreSQL `JSONB`, verify the converter outputs the Kafka value in the exact JSON format expected. Some configurations require enabling the SMT's JSON payload expansion option; do not assume the JDBC/JSONB converter always produces the byte payload the application expects.

Verify with integration tests against the exact versions of Debezium and Kafka Connect rather than relying solely on sample configs.

## 7. Polling Publisher vs. CDC: Which to Choose?

| Criterion | Polling publisher | CDC with Debezium |
|---|---|---|
| Operational components | Relay service managed by application team | Kafka Connect and Debezium connector |
| Data reading | Queries outbox table | Reads WAL/binlog |
| Latency | Depends on polling interval and batch | Near real-time following transaction log |
| Marking published | Usually has status/lease in DB | Relies on connector offsets; no row update needed to mark |
| Retries | Application logic | Connector retries/recovery per connector |
| Ordering | Needs worker/aggregate coordination | Follows log/partition order and routing; still needs key/sequence |
| Cleanup | Delete published rows after retention | Can clean up per own policy after CDC reads; care needed with snapshots/recovery |
| Complexity | Easy to start, needs solid claim/retry code | Requires managing Connect, connectors, slots/binlogs, and schemas |

Polling fits smaller systems, teams wanting full logic control in application code, or environments without a CDC platform. Debezium fits organizations already operating Kafka Connect that want low-latency log-based event capture.

Neither option creates end-to-end exactly-once semantics between the database and Kafka on its own. Both require handling duplicates and consumer idempotency.

## 8. Ordering and Partition Keys

Kafka guarantees record order only within a single partition. With an outbox, choose the aggregate ID as the key so events for the same aggregate land in the same partition.

Example:

~~~text
key=order-42, OrderCreated, sequence=1
key=order-42, OrderPaid, sequence=2
key=order-42, OrderShipped, sequence=3
~~~

If all three records share a partition and the relay sends them in sequence order, consumers can observe this exact order.

### 8.1. Why Are Timestamps Insufficient?

Two events can share the same timestamp, or timestamps from multiple application nodes can experience clock skew. An event created earlier is not guaranteed to have a smaller timestamp. Use `sequence_no` updated within the aggregate transaction to express business order.

### 8.2. CDC Ordering

Debezium reads the transaction log in the commit order provided by the database within the connector/partition scope. However, when routing multiple aggregates across multiple Kafka topics/partitions, consumers only have ordering within each partition. If consumers need per-aggregate order, use stable aggregate keys and sequences to verify.

### 8.3. Polling Ordering

Multiple concurrent polling workers can send a later event for an aggregate before an earlier one. You can:

- Serialize claims per aggregate.
- Partition/shard workers by hashing the aggregate ID.
- Only claim events whose sequence matches the next expected sequence.
- Use locks or advisory locks per aggregate when claiming.
- Split queues by shard so an aggregate always goes through the same relay worker.

Avoid a single global lock under high throughput; per-aggregate or per-shard locking balances ordering and concurrency.

## 9. Consumer Idempotency and the Inbox Pattern

Because relays can publish duplicates, consumers must process events idempotently. A common approach is persisting processed event IDs in the same database transaction as the business side effect.

Inbox table:

~~~sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(255) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer processing:

1. Start DB transaction.
2. Attempt to insert event ID into `processed_event`.
3. On unique conflict, the event was already processed; skip side effect.
4. If insert succeeds, apply business update.
5. Commit transaction.
6. Listener only acknowledges/commits offset after the DB transaction succeeds per container configuration.

With Spring, an easily controlled pattern is having the listener call a service method proxied by the database transaction manager; the service commits the DB transaction before returning, after which the listener finishes and the container commits the offset per `AckMode`. Verify actual transaction/acknowledgment settings so Kafka offsets are never committed before the DB commits.

Logic example:

~~~java
@Transactional
public void handle(OrderCreated event) {
    boolean firstDelivery =
        inboxRepository.insertIfAbsent("billing", event.eventId());

    if (!firstDelivery) {
        return;
    }

    billingService.createInvoice(event);
}
~~~

`insertIfAbsent` must be implemented using `INSERT ... ON CONFLICT DO NOTHING` or an equivalent atomic check. Never do a `SELECT` followed by an `INSERT`, as two concurrent consumers can both pass the `SELECT` step.

The inbox row and business update must share the same database transaction. If the side effect is an HTTP call to another system, the inbox alone does not make that HTTP call atomic; you need a subsequent outbox, idempotency key, or saga.

## 10. Exactly-Once and Guarantee Boundaries

Concepts to distinguish:

| Mechanism | Guarantee |
|---|---|
| DB transaction + outbox insert | Business change and event intent commit/roll back together in database |
| Polling/CDC relay | Forwards committed events to Kafka; typically at-least-once with possible duplicates |
| Kafka idempotent producer | Prevents duplicates from producer protocol retries within a producer session/identity |
| Kafka transaction | Atomically commits Kafka records and offsets within Kafka |
| Consumer inbox/idempotency | Prevents business side effects from applying twice for the same event ID in a DB transaction |

Do not call the entire pipeline exactly-once without defining clear boundaries. The practical goal is usually zero lost event intent, accepting transport-level duplicates and ensuring consumer side effects are idempotent.

## 11. Outbox Cleanup and Retention

The outbox table grows continuously unless old rows are purged. However, deleting too early can forfeit auditability, replayability, or recovery.

### 11.1. Polling Relay Cleanup

Published rows can be deleted after a retention window:

~~~sql
DELETE FROM outbox_event
WHERE published_at < now() - interval '7 days';
~~~

Run cleanup in batches to avoid huge transactions and long locks. Delete only rows confirmed published that have passed the retention window needed for investigation/replay. Keep failed/quarantined rows until an operational decision is made.

### 11.2. CDC Cleanup

With Debezium, deleting outbox rows also generates change events in the transaction log. Outbox Event Router is usually configured to process insert events; check delete/tombstone behavior for your version and SMT config.

Do not delete outbox rows based solely on elapsed time since insert if the connector could lag or need to snapshot/recover. Ensure the connector has advanced past the log position containing the insert and committed the corresponding offset.

### 11.3. Partitioning the Outbox Table

At high volumes, you can partition the outbox table by time or another strategy for faster cleanup. Check database unique/primary key constraints when using partitioned tables and verify how the connector captures partitions. Do not adopt partitioning before measuring volume and understanding its CDC impact.

## 12. Recovery and Failure Scenarios

| Crash point | Possible state | Recovery approach |
|---|---|---|
| Before DB commit | Business and outbox roll back together | Client can retry command using business idempotency |
| After DB commit, before relay reads | Outbox row remains pending | Relay reads it upon recovery |
| Polling: after claim, before Kafka send | Lease active or expired | Another worker claims once lease expires |
| Polling: Kafka ACK then crash before `published_at` | Event in Kafka, DB still pending | Relay resends; consumer deduplicates by event ID |
| CDC: connector stops after reading log before saving offset | Changes may re-emit on restart | Connector resumes from committed offset; consumer is idempotent |
| Consumer DB commits then crashes before offset commit | Kafka redelivers event | Inbox unique key prevents duplicate side effects |
| Consumer offset commits before DB commit | Side effect can be lost | Configure acknowledgment/transaction boundary so DB commits before offset |
| Database connection lost | Cannot run business/outbox transaction | Return error and retry command per policy |
| Kafka connection lost | Outbox preserves event intent | Relay/connector retries once Kafka recovers |

### 12.1. PostgreSQL Replication Slot and WAL Retention

Debezium PostgreSQL typically uses a logical replication slot to read WAL. If the connector stays down for long periods, the slot can retain unconsumed WAL and cause disk usage to spike.

Monitor:

- Connector/task state.
- Replication slot active state.
- `restart_lsn` and `confirmed_flush_lsn`.
- Retained WAL bytes.
- Database disk free space.
- CDC lag and Kafka Connect offset progress.

Never drop a replication slot casually to free disk space. Dropping the slot can remove the connector's resume point and force recreating the slot/snapshot, risking replays or missing WAL that was already recycled.

### 12.2. Snapshots and Bootstrapping

When a connector is newly created or needs recovery, Debezium may execute a snapshot per connector configuration. For an outbox table, a snapshot can treat existing rows as snapshot data depending on the connector, SMT, version, and configuration. This can replay old events.

Bootstrap design must decide:

- Should existing outbox rows be re-emitted during a snapshot?
- Should the outbox table be cleaned up prior to a snapshot?
- Do consumers enforce idempotency by event ID?
- How are connector offsets and replication slots managed?
- Is an appropriate snapshot mode or signaling mechanism needed for the database/version?

Test snapshot/restart flows in staging with representative data before production use. Never assume a connector restart always resumes at one exact record without replaying.

## 13. Monitoring and Operations

### 13.1. Polling Relay Metrics

Monitor:

- Number of pending outbox rows.
- Age of the oldest pending row.
- Publish rate and publish latency.
- Retry count and failure rate.
- Number of claimed rows and expired leases.
- Number of quarantined/failed rows.
- DB query latency and lock contention.

A useful alert is the oldest pending event age exceeding SLA, rather than tracking pending counts alone.

### 13.2. Debezium / Kafka Connect Metrics

Monitor:

- Connector and task state.
- Source record poll/write rate.
- Source record lag and queue capacity.
- Connector offset commit progress.
- Replication slot lag / WAL retained size.
- Kafka producer errors and retries.
- SMT transformation errors.

Metric names depend on Kafka Connect/Debezium versions and the metrics reporter. Inspect actual JMX/Prometheus exporters before building dashboards.

### 13.3. Consumer Metrics

Monitor consumer lag, processing latency, duplicate event rate, inbox conflict count, sequence gaps, and DLT rates. If duplicates spike, investigate relay restarts, timeouts, connector offset recovery, or lease expirations.

## 14. Testing Transactional Outbox

Do not merely check that `repository.save()` was called. Test real transactions and failure windows.

### 14.1. Testing Database Atomicity

Test two cases:

- Order creation succeeds: order row and outbox row both exist.
- Outbox serialization/insert fails: transaction rolls back and the order row does not exist.

You can use Testcontainers PostgreSQL to test against the same database engine as production. H2 can behave differently from PostgreSQL regarding `JSONB`, locking, `SKIP LOCKED`, and transaction behavior.

### 14.2. Testing the Polling Relay

1. Create a pending outbox row.
2. Run the relay and verify Kafka receives the event.
3. Verify `published_at` updates after ACK.
4. Simulate a send failure and verify the row stays pending.
5. Simulate a crash after Kafka ACK before DB update.
6. Re-run the relay and verify duplicates carry the same event ID.
7. Verify the consumer inbox applies the side effect only once.

### 14.3. Testing the CDC Relay

1. Start PostgreSQL, Kafka, and Kafka Connect/Debezium in a test environment.
2. Register the connector and outbox SMT.
3. Commit a business row alongside an outbox row.
4. Verify the record appears on the right topic, with the right key and payload.
5. Restart the connector while new events arrive.
6. Verify resume/snapshot behavior and consumer deduplication.
7. Verify connector errors when schemas or publications are invalid.

CDC integration tests should pin PostgreSQL, Debezium, Kafka Connect, and Kafka versions so results are reproducible.

## 15. Design and Implementation Checklist

- Business update and outbox insert share the same DB transaction.
- Event ID is stable, unique, and unchanged across retries.
- Event payload adheres to a versioned data contract.
- Aggregate ID is used as the Kafka key when ordering is required.
- Sequence numbers are generated inside the transaction if strict ordering is needed.
- Only one relay strategy actively publishes from the same outbox table.
- Polling relay claims rows safely across multiple workers.
- Publish ACK happens before marking published.
- Duplicates are tolerated in transport and consumers implement idempotency.
- Inbox insert and business side effects share the same DB transaction.
- Retries include backoff, jitter, alerts, and a quarantine policy.
- Outbox cleanup does not run before events are safe to delete.
- Debezium connector includes monitoring for slot/WAL lag and snapshots.
- Secrets are kept out of source control.
- Tests cover crash windows, duplicates, ordering, and recovery.

## 16. Practice Exercises

### Exercise 1: Build a Transactional Outbox

1. Create `orders` and `outbox_event` tables in PostgreSQL.
2. Write `OrderApplicationService` with `@Transactional`.
3. Write an order row and an `OrderCreated` outbox row.
4. Intentionally throw an exception after inserting into the outbox.
5. Verify both operations roll back.

### Exercise 2: Polling Relay with Leases

1. Write a batch claim query using `FOR UPDATE SKIP LOCKED`.
2. Generate a claim token and lease timeout.
3. Publish records keyed by `aggregateid`.
4. Await Kafka ACK before updating `published_at`.
5. Simulate a crash after ACK and observe duplicates.

### Exercise 3: Debezium Outbox Event Router

1. Start PostgreSQL and Kafka Connect.
2. Create an appropriate logical replication publication/slot.
3. Configure the PostgreSQL connector and `EventRouter` SMT.
4. Insert an outbox event within a transaction.
5. Verify topic, key, type header, and payload.
6. Restart the connector and observe offset recovery.

### Exercise 4: Consumer Inbox

1. Create a `processed_event` table with unique key `consumer_name`/`event_id`.
2. Write a consumer handling `OrderCreated`.
3. Send the same event ID twice.
4. Verify the business side effect applies only once.
5. Simulate DB commit followed by consumer crash before offset commit.

### Exercise 5: Per-Aggregate Ordering

1. Create three events for the same order with sequences 1, 2, 3.
2. Publish using aggregate ID as the Kafka key.
3. Run multiple relay workers.
4. Simulate retrying event sequence 1.
5. Verify event 2 does not overtake event 1 if the system requires strict ordering.

## 17. Self-Check Questions

1. When does the dual-write problem occur?
2. Why does database `@Transactional` not commit Kafka atomically?
3. What does Transactional Outbox guarantee within a DB transaction?
4. Why do relays usually provide at-least-once delivery?
5. Why must published status be marked after receiving Kafka ACK?
6. What problem do claim tokens and leases solve in a polling relay?
7. How does Debezium read changes from WAL/binlog?
8. How does Outbox Event Router use aggregate type, aggregate ID, event type, and payload?
9. Why should the aggregate ID be the Kafka key when ordering is required?
10. Why are timestamps insufficient to represent business order?
11. How does the Inbox pattern prevent duplicate side effects?
12. Do Kafka transactions turn a database and Kafka into a single distributed transaction?
13. Why can a PostgreSQL replication slot cause WAL growth when a connector stops?
14. Under what scenarios can Debezium snapshots/restarts replay older events?
15. When should you choose a polling relay versus CDC?

Transactional Outbox ensures business changes and the intent to emit events coexist inside a database transaction. The relay transfers events to Kafka with retry capability; consumer idempotency and sequence validation complete resilience against duplicates, crashes, and reordering across the entire event pipeline.
