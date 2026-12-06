# Reading the Outbox via Polling or CDC

The transactional outbox solves a common bug when an application both updates a database and emits a Kafka event: the database commit succeeds while sending to Kafka fails, or Kafka receives the event while the database rolls back. Instead of writing to the database and sending to Kafka as two independent operations, the application persists the business change and an outbox record within the same database transaction. A relay process reads the outbox and forwards events to Kafka.

Two common relay implementations exist: a **polling publisher** periodically queries unsent rows, while **CDC (Change Data Capture)** reads the database's committed change log such as PostgreSQL WAL or MySQL binlog. Both use the outbox as a durable boundary between business transactions and event emission, yet they differ in latency, database load, checkpointing mechanisms, and operations.

## 1. What Does the Outbox Guarantee?

Suppose a request to confirm an order needs to update the `orders` table and emit `OrderConfirmed` to Kafka. If code performs two separate operations:

```text
UPDATE orders ...;       -- database commit
KafkaTemplate.send(...); -- send to Kafka
```

there is a failure window between the two systems. The database may commit while the application crashes before sending to Kafka. Conversely, if sending to Kafka first and the database rolls back, consumers receive an event for a change that never existed.

The outbox collapses the two database writes into one transaction:

```mermaid
sequenceDiagram
    participant A as Application
    participant DB as Database
    participant R as Relay (polling/CDC)
    participant K as Kafka
    A->>DB: BEGIN
    A->>DB: UPDATE orders
    A->>DB: INSERT outbox_event
    A->>DB: COMMIT
    Note over DB: Business change and outbox commit together
    R->>DB: Read committed outbox
    DB-->>R: Event + metadata
    R->>K: Publish event
    K-->>R: Broker acknowledge
```

If the database transaction rolls back, neither the business change nor the outbox record appears. If it commits, the outbox record persists durably so the relay can deliver it later, even after the application finishes the request. The outbox does not create a distributed transaction across the database and Kafka; it persists event emission intent inside the business transaction and forwards it with retries.

## 2. Outbox Table Design

An outbox table typically has the following columns:

| Column | Role |
|---|---|
| `id` | Unique event ID, used for tracing and deduplication |
| `aggregatetype` | Aggregate type, e.g., `Order` |
| `aggregateid` | Aggregate ID, e.g., `order-42`; commonly used as the Kafka key |
| `type` | Event type, e.g., `OrderConfirmed` |
| `payload` | Event body, usually JSON or schema-compliant data |
| `created_at` | Creation timestamp of the outbox record |
| `published_at` | Time the polling relay confirmed publish, if using polling |
| `attempts` | Number of relay send attempts, if managing retries in the table |

PostgreSQL example:

```sql
CREATE TABLE outbox_event (
    id            UUID PRIMARY KEY,
    aggregatetype  VARCHAR(100) NOT NULL,
    aggregateid    VARCHAR(200) NOT NULL,
    type           VARCHAR(200) NOT NULL,
    payload        JSONB NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at   TIMESTAMPTZ,
    attempts       INTEGER NOT NULL DEFAULT 0,
    locked_by      VARCHAR(200),
    locked_until   TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_event (created_at, id)
    WHERE published_at IS NULL;
```

This is an illustrative schema for polling. When using CDC, `published_at` is optional because the connector tracks its position in the transaction log; marking each row as sent is usually not part of the CDC path. You may still need a creation timestamp column and a separate retention/cleanup mechanism.

Choose the `payload` type and schema according to your system's data contract. Events should carry enough data for consumers to understand the event without querying back current state if business rules require immutable events. Avoid storing passwords, tokens, or unnecessary personal data in the outbox since this content gets copied to Kafka and downstream systems.

## 3. Writing Business Changes and Outbox in the Same Transaction

The core requirement is that updating the aggregate and inserting into the outbox must share the same database transaction, the same transaction manager, and the same database resource.

Spring example:

```java
@Service
public class OrderApplicationService {
    private final OrderRepository orderRepository;
    private final OutboxRepository outboxRepository;
    private final ObjectMapper objectMapper;

    @Transactional
    public void confirmOrder(String orderId) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        order.confirm();
        orderRepository.save(order);

        OrderConfirmed event = new OrderConfirmed(
                order.getId(), order.getVersion(), order.getConfirmedAt());

        outboxRepository.save(new OutboxEvent(
                UUID.randomUUID(),
                "Order",
                order.getId(),
                "OrderConfirmed",
                toJson(event)
        ));
    }

    private String toJson(Object event) {
        try {
            return objectMapper.writeValueAsString(event);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException("Cannot serialize outbox event", e);
        }
    }
}
```

The example assumes all repositories participate in a single Spring-managed transaction. If the outbox resides in a different database, or part of the operation uses a different transaction manager, atomicity is no longer guaranteed. `KafkaTemplate.send()` should not be treated as a substitute for inserting into the outbox inside this transaction.

If serializing the event fails before commit, the transaction should roll back so no business change commits without an outbox entry. An alternative is storing structured payloads in the database and serializing in the relay, which requires managing schema/versioning and serialization errors on the relay path.

## 4. Approach 1: Polling Publisher

A polling publisher is a process or scheduled job that periodically queries the outbox for unpublished rows. It claims a batch, sends events to Kafka, waits for broker acknowledgement, and then marks the corresponding rows as published.

Processing flow:

1. Poller queries rows with `published_at IS NULL` in the required order.
2. Claims rows so multiple pollers do not process the same batch concurrently.
3. Publishes each event to Kafka, using `aggregateid` as the key when per-aggregate ordering is needed.
4. Awaits successful delivery results per producer policy.
5. Only after broker acknowledgement, updates `published_at`.
6. If sending fails, keeps the row retryable and applies backoff.

### Safely Claiming Rows Across Multiple Instances

When multiple pollers run concurrently, a common PostgreSQL pattern is `FOR UPDATE SKIP LOCKED`. Each transaction claims a set of rows not locked by another poller:

```sql
BEGIN;

WITH picked AS (
    SELECT id
    FROM outbox_event
    WHERE published_at IS NULL
      AND (locked_until IS NULL OR locked_until < now())
    ORDER BY created_at, id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_event AS e
SET attempts = e.attempts + 1,
    locked_by = :worker_id,
    locked_until = now() + interval '60 seconds'
FROM picked
WHERE e.id = picked.id
RETURNING e.*;

COMMIT;
```

The SQL above claims a batch via a lease and commits the transaction before sending to Kafka. A poller may only process rows bearing its own `locked_by`; if processing exceeds the lease, it must extend `locked_until`. When a worker dies, the lease expires so another worker can reclaim the rows. Choose a lease longer than typical batch processing time and emit metrics/alerts for expired leases. Holding row locks throughout Kafka network calls creates long database transactions that hold locks while waiting on the network; this usually increases contention and should not be used with unbounded send times.

Example status update after a successful publish:

```sql
UPDATE outbox_event
SET published_at = now(), locked_by = NULL, locked_until = NULL
WHERE id = :event_id
  AND locked_by = :worker_id
  AND published_at IS NULL;
```

The claim condition prevents an older worker from updating the state of a lease already taken over by another worker. When a worker fails, the lease expires so the event can be reclaimed. In production code, check the updated row count; if it is `0`, the lease was revoked or the event was handled by another process.

### Polling's Duplicate Window

Suppose Kafka receives the event and returns an acknowledgement, yet the poller crashes before updating `published_at`. The next poll sees the row is still unpublished and re-sends the event. This is a normal duplicate window in an at-least-once polling model.

You cannot close this window by marking `published_at` before sending: if the poller crashes after marking but before Kafka receives the event, the event is lost from the retry flow. Therefore, the safe order is publish first, mark afterward, and design consumers to be idempotent on `id`.

### Ordering and Polling

`ORDER BY created_at, id` only determines batch selection order; it is not enough to guarantee Kafka emission order when there are multiple pollers, multiple batches, or retries. For example, version 2 of an order's event could be sent before version 1 if two pollers run in parallel and one send is delayed.

If per-aggregate ordering is needed:

- Use `aggregateid` as the Kafka record key so the same aggregate lands in the same partition.
- Do not let two pollers concurrently emit events for the same aggregate when ordering is mandatory.
- Claim by aggregate, partition the work, or allow only one publisher to process each key group sequentially.
- Include `aggregate_version`/sequence in events so consumers can detect missing or out-of-order events.

Kafka only guarantees order within a partition in the order records were appended to that partition. Kafka cannot fix order scrambled by the relay prior to publishing.

## 5. Approach 2: Reading the Outbox via CDC

A CDC relay reads committed changes from the database transaction log rather than repeatedly querying the outbox table. For PostgreSQL, the log source is typically WAL via logical decoding; for MySQL, it is the binlog. Debezium is a popular choice for reading CDC and emitting records to Kafka.

CDC flow:

1. Application commits business changes and outbox inserts in the same transaction.
2. Database writes the transaction to a durable log.
3. Debezium connector reads the log and picks up committed changes.
4. Outbox Event Router SMT transforms outbox rows into Kafka events with appropriate topic, key, payload, and metadata.
5. Kafka Connect saves the connector's source offset to resume reading after restarts.

```mermaid
flowchart LR
    APP[Spring application] --> TX[Database transaction]
    TX --> ORD[(orders table)]
    TX --> OUT[(outbox_event table)]
    ORD --> WAL[(WAL / binlog)]
    OUT --> WAL
    WAL --> D[Debezium source connector]
    D --> SMT[Outbox Event Router]
    SMT --> K[(Kafka event topics)]
    K --> C[Consumers]
```

CDC observes committed changes in the log, eliminating continuous `WHERE published_at IS NULL` queries. It also avoids updating every outbox row as published; the checkpoint is the source offset in Kafka Connect. However, database log retention, replication slots/binlog positions, and connector health become critical components of data durability.

## 6. Outbox Event Router with Debezium

Debezium provides the Outbox Event Router SMT to convert change events from the outbox table into business messages. A common convention uses these columns:

| Column | Meaning in default Outbox Event Router |
|---|---|
| `id` | Event ID, typically placed into headers for tracing |
| `aggregatetype` | Aggregate type, typically used for topic routing |
| `aggregateid` | Aggregate key, typically becomes the Kafka message key |
| `type` | Event type, e.g., `OrderConfirmed` |
| `payload` | Event body |

Simplified connector worker config example for PostgreSQL:

```json
{
  "name": "orders-outbox-cdc",
  "config": {
    "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
    "database.hostname": "postgres",
    "database.port": "5432",
    "database.user": "debezium",
    "database.password": "${file:/opt/connect/secrets.properties:db.password}",
    "database.dbname": "orders",
    "topic.prefix": "orders-db",
    "plugin.name": "pgoutput",
    "table.include.list": "public.outbox_event",
    "transforms": "outbox",
    "transforms.outbox.type": "io.debezium.transforms.outbox.EventRouter"
  }
}
```

This is an illustrative configuration based on Outbox Event Router's default conventions. Verify property names, database privileges, publication/replication slot settings, and the exact Debezium version deployed. Never send plaintext passwords in REST requests or store them in Git; use a `ConfigProvider`/secret store and proper access controls.

Under default conventions, Event Router typically routes by `aggregatetype` and uses `aggregateid` as the key. Column names, topic routing, headers, and JSON payload expansion can be customized via SMT properties. If the actual table uses different column names, configure the mappings to match the table schema. Never rename columns in the database assuming the SMT will detect them automatically.

JSON payloads should retain their intended structure. If the database returns the payload as a JSON string, configure the SMT/Converter to ensure consumers receive a JSON object or bytes matching the contract; avoid accidentally serializing JSON as a string wrapped in outer quotes. Verify actual records from the topic with a consumer and inspect key, headers, topic, and schema.

## 7. How Do Polling and CDC Differ?

| Criterion | Polling publisher | CDC with Debezium |
|---|---|---|
| Read mechanism | Periodically queries unpublished rows | Reads the database transaction log |
| Latency | Depends on polling interval, batching, and query load | Typically near real-time after transaction commit and log read |
| Database load | Queries/indexes, locks, or leases on the outbox table | Reads WAL/binlog; requires maintaining logs and replication slots |
| Checkpoint state | Publish/claim status in the outbox table | Source offset in Kafka Connect |
| Duplicates | Can occur after Kafka ack before marking published | Can occur when records are emitted before source offset commit/flush, depending on semantics and config |
| Ordering | Requires designing claims and publisher concurrency | Follows log/partition order emitted by connector; global ordering across Kafka partitions is still not automatic |
| Cleanup | Can delete/partition published data per retention | Needs outbox cleanup and independent WAL/binlog retention management |
| Operations | Simpler if application already has a scheduler and Kafka producer | Requires Connect cluster, Debezium plugin, replication slots, and CDC permissions |
| Best fit | Moderate traffic, wanting fewer components and query control | Low latency, high throughput, or decoupling relay from application |

There is no single best choice for every case. Polling is typically easier to implement and understand, but queries/claims can burden the database at high throughput. CDC reduces polling queries and leverages transaction logs, yet adds Connect infrastructure and requires operating log retention/replication slots.

## 8. When to Choose Polling?

Polling fits when:

- Event volume is moderate and the polling interval satisfies SLAs.
- You want to use the existing database without deploying Kafka Connect/Debezium yet.
- The outbox table can be well indexed by status and creation time.
- The team wants direct control over batch sizes, retries, leases, and emission logic.
- Poll-cycle latency is acceptable and idempotency is designed for duplicates.

Design considerations:

- Appropriate indexes for filter predicates, such as a partial index on `published_at IS NULL`.
- Moderate batch sizes so too many row locks or leases are not held at once.
- Lease timeouts longer than expected batch processing time, with renewal if needed.
- Retries with backoff, limits, and alerts for long-failing events.
- Cleanup per retention after publishing and required recovery windows.
- Metrics for pending row count, oldest event age, publish duration, and retry count.

If the poller runs inside the same Spring application, `@Scheduled` can trigger the job. Avoid a single instance running overlapping jobs with itself and ensure safe claiming across multiple replicas. `@Scheduled` does not automatically provide a distributed lock.

## 9. When to Choose CDC?

CDC fits when:

- Low latency and high event throughput are needed.
- The database supports stable transaction log/CDC mechanisms.
- The organization already operates Kafka Connect or is ready to run a worker cluster.
- You want to decouple reading the outbox from the business application lifecycle.
- You can manage replication slots, WAL/binlog retention, connector offsets, and plugin versions.

With PostgreSQL, configure logical replication and CDC user permissions, choose an output plugin like `pgoutput`, and monitor the replication slot. If the connector stops reading for too long, the slot can retain WAL and cause disk usage to grow. Set alerts for retained WAL, slot lag, and connector status.

With MySQL, enable binlog in the format and row image required by the connector, grant appropriate replication privileges, and ensure binlog retention is long enough for the connector to recover after outages. If needed binlogs are purged before the connector resumes, you may need a snapshot/backfill.

CDC does not remove the need to manage the outbox table. Outbox rows still grow over time without retention/cleanup. Cleanup must be designed so data is not lost before the connector has read the corresponding log entries, and you must test how the connector handles delete/tombstone events on the outbox table.

## 10. Ordering and Multiple Events for the Same Aggregate

If an order produces `OrderCreated`, `OrderPaid`, and `OrderShipped`, consumers usually need them in order. Using `aggregateid` as the Kafka key routes events for the same order to the same partition. However, the key only ensures they share a partition; the relay must still emit them in creation order.

With polling, multiple workers can claim events for the same aggregate and send them out of order unless work is locked or partitioned. You can:

- Use a single sequential poller when throughput is low and ordering is simple.
- Partition aggregates into fixed lanes so each lane processes sequentially.
- Claim by aggregate and allow at most one in-flight event per aggregate.
- Add `aggregate_version` so consumers verify the next sequence.

With CDC, commit order in the database log is read by Debezium per the transaction log, yet records can spread across multiple Kafka partitions if topics/keys are misconfigured. Use the aggregate ID as the key and verify the actual partitioner/converter. Do not assume a consumer reading multiple partitions receives global order.

## 11. Duplicates and Consumer Idempotency

Both polling and CDC can re-emit events in certain failure windows. Consumers should treat event delivery as at-least-once unless a specific end-to-end exactly-once guarantee has been proven across the entire path.

A database deduplication pattern:

```sql
CREATE TABLE processed_event (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

Consumer processes within the same database transaction:

1. Insert `event_id` into `processed_event`.
2. If a unique key violation occurs, the event was already processed; do not apply the side effect again.
3. If the insert succeeds, apply business updates.
4. Commit both the deduplication marker and business changes together.

If applying side effects in an external system, a unique table in the consumer's database does not make that external side effect atomic. You need an idempotency key on the target API, a downstream outbox, or an appropriate compensation process.

## 12. Outbox Cleanup and Retention

The outbox is an append-heavy growing table. Without cleanup, indexes and database storage grow, slowing both business transactions and the relay.

With polling:

- Clean up only events confirmed published that have passed the retention window for investigation/replay.
- Consider partitioning the table by time and dropping old partitions if retention policy permits.
- Never delete a row solely because a Kafka request was sent; confirm the broker acknowledged it and published state was persisted.

With CDC:

- Verify the connector has read past transactions containing the outbox events before deleting rows.
- Clean up by time/partition after a safe retention margin.
- Test delete/tombstone generation when deleting rows and configure SMTs so business events are not emitted by mistake.
- Manage WAL/binlog retention separately; cleaning up the outbox table does not replace monitoring replication slots.

Do not manually delete Connect offsets or Kafka internal topics to reclaim space. Use database, Kafka, and connector retention mechanisms as intended.

## 13. Observability and Troubleshooting

| Metric / condition | Polling | CDC |
|---|---|---|
| Backlog | Count of unpublished rows | Connector lag behind transaction log and output topic rate |
| Oldest event age | `now() - min(created_at)` for unpublished rows | Compare commit/source timestamp with current time if available |
| Send errors | Kafka producer errors, attempts, expired leases | Connector/task `FAILED`, producer/transaction errors in worker logs |
| Checkpoint progress | `published_at` and claim states | Source/connector offsets and replication position |
| Source resources | Query latency, lock waits, index/table growth | Retained WAL/binlog, replication slot lag, disk usage |
| Duplicates | Kafka ack before marking published | Replay after restart or uncommitted source offset |

When an event does not appear in Kafka:

1. Confirm the business transaction committed and the outbox row exists.
2. For polling, check query predicates, claim/lease state, producer errors, and `published_at` updates.
3. For CDC, check connector status, task logs, table include list, replication slot/binlog, source offsets, and SMT routing.
4. Check topic, key, converter, and schema; the event may have routed to another topic due to routing rules.
5. After fixing the root cause, identify which events need replay and verify consumer idempotency before re-running.

If an event was emitted in duplicate, locate the event ID in the outbox and Kafka, and compare broker acknowledgement timing against when the poller marked published or when the source offset committed. Never delete duplicate events directly from a topic to hide the issue; handle duplicates in consumers or via controlled data remediation.

## 14. Relay Selection and Implementation Checklist

- Persist business changes and outbox rows within the same database transaction.
- Include stable event ID, aggregate ID, event type, and payload conforming to the data contract.
- Choose polling for simplicity when throughput/SLAs allow; choose CDC for log-based capture when ready to operate Connect.
- For polling, claim batches safely across instances, use leases, retry/backoff, and mark published only after Kafka acknowledgement.
- For CDC, configure Debezium properly for database logs, table filters, source offsets, SMTs, and secret providers.
- Use aggregate ID as the Kafka key when per-aggregate ordering is needed; verify relay emission order.
- Design idempotent consumers since duplicates can still happen.
- Monitor backlog, event age, task status, source offsets, producer errors, and database log retention.
- Maintain outbox retention/cleanup, deleting only after recovery and investigation windows have elapsed.
- Test crash scenarios at every boundary: before publish, after broker ack, before checkpoint/marking published, and during cleanup.

Polling reads unpublished outbox rows via queries and claim states; CDC reads committed changes from WAL/binlog and converts them into Kafka events. Both leverage database transactions so the link between business changes and event intent is never lost. The choice depends on latency, database load, CDC operational readiness, and ordering requirements; in either case, treat duplicates, idempotency, and retention as core parts of the design.
