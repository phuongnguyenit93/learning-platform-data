# The Dual-Write Problem Between Databases and Kafka

## Objectives

A business service often must update a database and emit an event to Kafka in the same operation. For example, when creating an order, the service both persists the order in the database and emits an `OrderCreated` event so inventory, payment, or notification services can react.

If these two operations are not part of a single atomic transaction, the system can end up with the database updated while Kafka has no event, or Kafka having an event while the database rolled back. This is the dual-write problem.

This lesson explains the failure windows of dual-write, limitations of ordinary transactions, how the transactional outbox solves consistency between the database and the event stream, as well as requirements for CDC, idempotency, ordering, and operations.

After this lesson, you will be able to:

- Identify inconsistent states when writing to a database and Kafka separately.
- Explain why a database transaction does not automatically span Kafka.
- Design a transactional outbox to persist business changes and events in the same DB transaction.
- Distinguish a CDC-based outbox publisher from a polling publisher.
- Handle duplicates, ordering, retries, and replays on the consumer side.
- Monitor outbox backlog, CDC lag, and WAL/binlog retention risks.
- Build verification and recovery workflows when a component fails.

## 1. What Is Dual Write?

Dual write occurs when a business operation must write to two independent systems. The common case is:

1. Writing business data to a database.
2. Sending an event describing that change to Kafka.

Order creation service example:

```java
public Order createOrder(CreateOrderCommand command) {
    Order order = orderRepository.save(
            new Order(command.customerId(), command.amount()));

    kafkaTemplate.send(
            "commerce.orders.events.v1",
            order.getId().toString(),
            new OrderCreated(order.getId(), order.getAmount()));

    return order;
}
```

The code looks straightforward, yet the database and Kafka have two independent commit mechanisms. `@Transactional` on a method only manages the transaction of the configured transaction manager; it does not automatically turn a database transaction and a Kafka produce operation into a single atomic distributed transaction.

If the database commit succeeds but the process terminates before Kafka receives the event, the order exists while downstream services remain unaware it was created. If Kafka receives the event first and the database rolls back, consumers may act on a non-existent order.

This is not a Kafka-specific bug. Any synchronous write across two independent systems can hit a similar failure window.

## 2. Two Failure Windows of Dual Write

### 2.1. Write to Database First, Then Publish to Kafka

Sequence:

```mermaid
sequenceDiagram
    participant S as Order Service
    participant DB as Database
    participant K as Kafka
    S->>DB: INSERT order
    DB-->>S: COMMIT OK
    Note over S: Process crash or network failure
    S-xK: Publish OrderCreated
```

Result:

- The database has the order.
- Kafka lacks the event.
- Consumers never receive the trigger to execute subsequent steps.

If the service retries the entire request, it may create a duplicate order unless an idempotency key is enforced. If it does not retry, the event is permanently lost unless there is reconciliation or replay.

### 2.2. Publish to Kafka First, Then Write to Database

Sequence:

```mermaid
sequenceDiagram
    participant S as Order Service
    participant K as Kafka
    participant DB as Database
    S->>K: Publish OrderCreated
    K-->>S: ACK
    S->>DB: INSERT order
    DB--xS: ROLLBACK / connection failure
```

Result:

- Kafka has the event.
- The database has no committed order.
- Consumers may send emails, reserve stock, or create work for a non-existent order.

Some systems attempt compensation via an `OrderCancelled` or `OrderCreationFailed` event. That is business-level compensation, not an atomic rollback of the Kafka record. Consumers may already have observed the first event before compensation arrives.

### 2.3. Failure Matrix

| Operation order | Failure | Possible resulting state | Consequence |
|---|---|---|---|
| DB then Kafka | DB commits, process crashes before publish | DB has row, Kafka lacks event | Lost event |
| DB then Kafka | Kafka times out after broker may have appended | DB has row, publish outcome unknown | Retrying can create duplicates |
| Kafka then DB | Kafka ACK, DB rolls back | Kafka has event, DB lacks row | Orphan/phantom event |
| Kafka then DB | Kafka times out, DB has not run | Kafka outcome unknown | Retrying can duplicate |
| Both in one method | Process dies between the two commits | One system commits, the other does not | No shared atomicity |
| Both succeed | Client loses response and retries request | Business action may execute twice | Duplicate if lacking idempotency |

### 2.4. Timeout Does Not Mean Failure

If a producer sends a record and times out before receiving an acknowledgement, the application cannot always tell whether the broker appended the record. Likewise, a database connection may drop after the server committed but before the client received the result.

Therefore, retrying an operation with an uncertain outcome must be designed to be idempotent. Never assume a timeout means zero side effects.

## 3. Why Do Ordinary Transactions Not Solve This?

A database transaction protects changes within that same database transaction. For example:

```sql
BEGIN;

INSERT INTO orders(id, customer_id, amount, status)
VALUES ('ord-1001', 'cus-2001', 125000, 'CREATED');

UPDATE customer_summary
SET order_count = order_count + 1
WHERE customer_id = 'cus-2001';

COMMIT;
```

Both changes on the same database commit or roll back together. A Kafka produce does not automatically participate in that transaction.

### 3.1. `@Transactional` Does Not Automatically Create a Distributed Transaction

Example:

```java
@Transactional
public void createOrder(CreateOrderCommand command) {
    Order order = orderRepository.save(Order.from(command));
    kafkaTemplate.send("commerce.orders.events.v1",
            order.getId().toString(),
            toEvent(order));
}
```

`@Transactional` usually opens a transaction with the database transaction manager. `KafkaTemplate.send()` is an asynchronous operation to Kafka. Without awaiting the send result, the method can commit the database while the send is still failing. Even when awaiting the future, a gap still exists between the two systems' commits.

Spring can coordinate commit ordering between a database transaction manager and a Kafka transaction manager via transaction synchronization in certain configurations. That mechanism is not equivalent to a distributed XA transaction with atomic commit across both resources; crashes during the commit sequence can still leave divergent state.

A common variant uses `@TransactionalEventListener(phase = AFTER_COMMIT)` to publish only after the DB transaction commits. This avoids emitting events on DB rollback, yet still leaves a failure window: the process can die after DB commit and before the listener finishes publishing. If the listener runs asynchronously, publish errors also need dedicated retries and durable storage. After-commit callbacks are useful for non-critical side effects or when reconciliation exists; they do not replace an outbox when events must be emitted durably.

### 3.2. Kafka Transactions Protect Kafka Scope

Kafka transactions can atomically combine writing multiple Kafka records and committing consumer offsets within a Kafka transaction. They are useful for consume-transform-produce pipelines inside Kafka.

A Kafka transaction does not automatically include PostgreSQL, MySQL, or any external database transaction. If a service updates the DB and then sends to Kafka, the Kafka transaction cannot roll back a committed DB change. If it updates the DB after a Kafka commit, the database can still fail independently.

### 3.3. Two-Phase Commit / XA

In theory, a distributed transaction coordinator using XA/2PC can coordinate multiple resource managers. In event streaming architectures, this often increases coupling, lock hold times, operational complexity, and driver/resource compatibility demands. Nor is a Kafka producer transaction a general-purpose XA resource manager capable of joining any database transaction.

Therefore, many systems adopt the transactional outbox: persist business data and the intent to emit an event in the same database transaction, then hand off forwarding to Kafka via a separate process.

## 4. Transactional Outbox Pattern

The outbox is a table in the same database as the business data. Within one DB transaction, the service:

1. Writes or updates the business row.
2. Writes an outbox row describing the event to emit.
3. Commits both changes together.

A separate publisher reads the outbox and sends events to Kafka. The publisher can use CDC to read the transaction log or polling to query the table.

```mermaid
flowchart TD
    A[API request] --> B[Order Service]
    B --> C[DB transaction]
    C --> D[Update orders table]
    C --> E[Insert outbox_event row]
    D --> F[Same DB commit]
    E --> F
    F --> G[CDC / Outbox Publisher]
    G --> H[Kafka topic]
    H --> I[Downstream consumers]
```

Key point: the business change and the outbox event intent are committed in the same database transaction. If the transaction rolls back, neither the order row nor the outbox row exists. If it commits, both exist so the publisher can forward the event afterward.

The outbox does not turn the database and Kafka into one unified transaction. It transforms the problem from "two independent writes inside a request" into "one durable DB commit, followed by retryable event forwarding." This is the foundation for eventual consistency, typically with at-least-once semantics.

## 5. Designing the Outbox Table

A general PostgreSQL schema:

```sql
CREATE TABLE outbox_event (
    id                UUID PRIMARY KEY,
    aggregatetype     VARCHAR(100) NOT NULL,
    aggregateid       VARCHAR(200) NOT NULL,
    type              VARCHAR(200) NOT NULL,
    payload           JSONB NOT NULL,
    occurred_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    aggregate_version BIGINT,
    headers           JSONB
);

CREATE INDEX idx_outbox_aggregate
    ON outbox_event (aggregatetype, aggregateid, aggregate_version);

CREATE INDEX idx_outbox_occurred_at
    ON outbox_event (occurred_at);
```

Column roles:

| Column | Role |
|---|---|
| `id` | Unique event ID, used for deduplication and tracing |
| `aggregatetype` | Aggregate/domain entity type, e.g., `Order` |
| `aggregateid` | Entity ID, typically used as the Kafka key |
| `type` | Event type, e.g., `OrderCreated` or `OrderCancelled` |
| `payload` | Serialized or JSON event content |
| `occurred_at` | Timestamp when the event was created in the transaction |
| `aggregate_version` | Entity version/sequence to check ordering |
| `headers` | Additional metadata such as correlation ID, trace context, or schema version |

The column names in the example follow the common convention of Debezium's Outbox Event Router, though actual schemas can be customized via connector configuration. Verify SMT settings against your exact Debezium version.

### 5.1. Event ID Must Be Stable

Generate the event ID once when creating the outbox row and preserve that same ID across all publish/retry attempts. Never generate a new UUID each time the publisher re-reads the row; doing so prevents consumers from recognizing two publishes as the same event.

The event ID can be a UUID or another unique identifier. It does not replace the aggregate ID:

- Event ID identifies one event occurrence.
- Aggregate ID identifies the entity described by the event.
- Aggregate version defines event order for the entity if the domain requires it.

### 5.2. Should Payload Be a Snapshot or Reference?

The outbox can store:

- An immutable event payload containing the data consumers need.
- A minimal set of fields plus a reference for consumers to look up more details.

Snapshot events avoid having consumers query back to the source database and preserve data as of when the event was created. References shrink payloads, but consumers may read newer state that no longer matches the snapshot at event creation time.

Do not mechanically dump entire database entities. Include only fields belonging to the public contract that consumers need and are authorized to receive. Avoid passwords, tokens, unnecessary personal data, or internal fields.

## 6. Writing Business Data and Outbox in the Same Transaction

Java service example using Spring and JPA:

```java
@Service
public class OrderApplicationService {

    private final OrderRepository orderRepository;
    private final OutboxEventRepository outboxRepository;
    private final ObjectMapper objectMapper;

    @Transactional
    public Order createOrder(CreateOrderCommand command) {
        Order order = orderRepository.save(
                Order.create(command.customerId(), command.amount()));

        OrderCreated payload = new OrderCreated(
                order.getId(),
                order.getCustomerId(),
                order.getAmount(),
                Instant.now());

        OutboxEvent event = OutboxEvent.create(
                UUID.randomUUID(),
                "Order",
                order.getId().toString(),
                "OrderCreated",
                toJson(payload));

        outboxRepository.save(event);
        return order;
    }

    private String toJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize outbox event", ex);
        }
    }
}
```

In this example, `OrderRepository` and `OutboxEventRepository` must participate in the same transaction manager and the same database transaction. If either insert fails, the transaction rolls back both. Do not call Kafka inside this method; an independent publisher reads the outbox after commit.

If the order ID is generated by the database upon insert, JPA may need to flush to retrieve the ID before building the outbox event. This remains within the same transaction; flushing does not commit.

Never catch an outbox write exception and proceed to commit the business row. If writing the outbox fails, the business transaction must roll back to prevent an inconsistent state of "DB updated without event intent."

### 6.1. SQL Transaction Example

```sql
BEGIN;

INSERT INTO orders (
    id, customer_id, amount, status, version
)
VALUES (
    'ord-1001', 'cus-2001', 125000, 'CREATED', 1
);

INSERT INTO outbox_event (
    id, aggregatetype, aggregateid, type,
    payload, occurred_at, aggregate_version
)
VALUES (
    'f2c6f4e0-4d5b-4e15-9b31-2c4a0b1c7e10',
    'Order',
    'ord-1001',
    'OrderCreated',
    '{"orderId":"ord-1001","customerId":"cus-2001","amount":125000}',
    now(),
    1
);

COMMIT;
```

If inserting into the outbox fails, rolling back the transaction discards the order insert too. If the commit succeeds, CDC/publishers can observe the outbox row.

## 7. Publishing the Outbox via CDC

Change Data Capture (CDC) reads committed changes from the database transaction log, such as PostgreSQL WAL or MySQL binlog. The CDC connector turns change records into Kafka records. For outbox, Debezium is commonly paired with the Outbox Event Router SMT to transform outbox rows into domain events.

```mermaid
flowchart LR
    A[Order Service] -->|DB transaction| B[(Orders DB)]
    B --> C[WAL / binlog]
    C --> D[Debezium source connector]
    D --> E[Outbox Event Router SMT]
    E --> F[Kafka domain topic]
    F --> G[Consumer groups]
```

Workflow:

1. Service commits both the business row and the outbox row.
2. Database writes the transaction to WAL/binlog.
3. Debezium reads the transaction log and detects committed changes.
4. Outbox Event Router extracts event ID, aggregate key, event type, and payload from the outbox row.
5. Connector emits the event to the target Kafka topic.
6. Connector persists source offsets so it can resume after restarts.

CDC avoids continuously polling the table. It leverages the database log and can preserve change order along the transaction log stream. However, the CDC connector still requires monitoring, storage for source offsets, and transaction log retention policies.

### 7.1. Outbox Event Router Configuration Example

The SMT section in a Debezium connector configuration can look like:

```properties
transforms=outbox
transforms.outbox.type=io.debezium.transforms.outbox.EventRouter

transforms.outbox.table.field.event.id=id
transforms.outbox.table.field.event.key=aggregateid
transforms.outbox.table.field.event.type=type
transforms.outbox.table.field.event.payload=payload
transforms.outbox.table.field.event.timestamp=occurred_at

transforms.outbox.route.by.field=aggregatetype
```

This example illustrates key field mappings. Property names, default topic replacements, header placement, and payload handling vary by Debezium version. Cross-check your table schema and Outbox Event Router documentation for your deployed version before applying.

The source connector still requires database-specific settings such as hostname, database name, replication slot/publication or binlog, table include list, topic prefix, credentials, and offset storage. Do not copy a PostgreSQL configuration to MySQL or vice versa.

### 7.2. PostgreSQL and WAL

With PostgreSQL, Debezium typically reads a logical replication stream from WAL via a logical replication slot and appropriate output plugin. Ensure:

- Logical replication parameters are enabled per Debezium requirements.
- A replication user is created with required privileges.
- Publication and table include list are configured.
- A stable replication slot name is chosen.
- Retained WAL bytes and replication slot lag are monitored.

If the connector stops reading for a long time, the replication slot can retain WAL and cause disk usage to grow. Set retention/monitoring and slot-handling procedures per database guidance; do not drop an active connector's slot just to reclaim disk without assessing the consequences.

### 7.3. MySQL and Binlog

With MySQL, Debezium reads the binary log. Ensure:

- Binary logging is enabled with row-based logging configured as required by the connector.
- A unique server ID is configured for the connector.
- Necessary replication and metadata read privileges are granted.
- Binlogs are retained long enough for the connector to recover after downtime.
- Binlog expiration and connector lag are monitored.

If binlogs are deleted before the connector catches up, the connector may be unable to resume from its old offset and require a snapshot/resnapshot or recovery procedure per the database/connector version.

### 7.4. Snapshots and Replay

When a connector initializes for the first time, Debezium may snapshot data per configuration. For an outbox table, a snapshot can read existing rows and emit them as initial records depending on snapshot mode and connector behavior.

If older outbox rows still exist when a snapshot runs, consumers may receive previously emitted events again. Therefore:

- Use stable event IDs.
- Design consumers to be idempotent.
- Verify snapshot mode and offset state before restarting connectors.
- Do not arbitrarily truncate the outbox table while the connector is snapshotting or reading logs.
- Keep retention/cleanup policies aligned with connector lag and replay needs.

## 8. Publishing the Outbox via a Polling Publisher

Not every system deploys CDC. A worker can periodically query the outbox table, publish unprocessed records, and update their status.

Polling schemas can add:

```sql
ALTER TABLE outbox_event
    ADD COLUMN published_at TIMESTAMPTZ,
    ADD COLUMN attempts INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN last_error TEXT;

CREATE INDEX idx_outbox_pending
    ON outbox_event (occurred_at)
    WHERE published_at IS NULL;
```

A poller can pick a batch using row locking:

```sql
BEGIN;

SELECT id, aggregatetype, aggregateid, type, payload
FROM outbox_event
WHERE published_at IS NULL
ORDER BY occurred_at, id
LIMIT 100
FOR UPDATE SKIP LOCKED;

-- Publisher sends selected rows to Kafka.
-- After receiving acknowledgement, update published_at.

COMMIT;
```

This is an illustrative skeleton, not a complete production transaction implementation. Avoid holding database row locks across long network publishes under heavy load; design lease/claim states, batch sizes, lock timeouts, and retries appropriately to avoid table locking and throughput drops.

### 8.1. Publish Then Mark

Sequence:

1. Read/claim pending rows.
2. Publish to Kafka and await acknowledgement.
3. Mark rows with `published_at`.

If Kafka publish succeeds yet the process crashes before updating `published_at`, the next poll will resend the row. The result is a duplicate.

### 8.2. Mark Then Publish

If `published_at` is marked before sending to Kafka:

1. DB marks the row as published.
2. Process crashes before Kafka receives the record.
3. Subsequent polls skip the row.

The result is a lost event. Hence, polling publishers typically publish first and mark afterward, accepting duplicates and relying on consumer idempotency.

### 8.3. Claims and Leases

With multiple pollers, a claim mechanism is needed so two workers do not process the same batch concurrently. You can use `FOR UPDATE SKIP LOCKED`, a `PROCESSING` status with `locked_until`, or a timed lease. If a worker dies, the lease expires so another worker can take over.

Claims do not eliminate duplicates at the boundary between Kafka ACK and DB marking. They only prevent multiple workers from actively picking up the same row simultaneously. Event IDs still must be stable for consumer deduplication.

## 9. CDC or Polling?

| Criterion | CDC (e.g., Debezium) | Polling publisher |
|---|---|---|
| Read mechanism | Reads WAL/binlog transaction log | Periodically queries outbox table |
| Latency | Usually low, near real-time | Depends on poll interval and batch |
| Database load | Sequential log reads; requires managing replication slots/binlogs | Queries/indexes/row locks place load on table |
| Operations | Requires Connect, plugins, DB log retention, and slot/binlog monitoring | Requires workers, claim/lease, retries, and cleanup |
| Ordering | Can preserve log/partition order per connector and key | Must explicitly sort and serialize per aggregate |
| Duplicates | Can re-emit after restarts or offset uncertainty | Can duplicate between Kafka ACK and DB mark |
| Cleanup | Must coordinate retention with CDC progress/snapshots | Can delete/archive after marking and replay window |
| Best fit | Systems with a CDC platform needing high throughput/low latency | Small/medium workloads wanting fewer components or unable to use CDC |

No single choice fits every system. Choose based on operational capability, outbox load, latency targets, database engine, and CDC support.

## 10. Consumer Idempotency

Outbox guarantees business changes and event intent are persisted atomically in the database. It does not guarantee events are published strictly once. CDC or polling publishers can re-emit after restarts, timeouts, or uncertain offset commits.

Consumers must be able to receive the same event multiple times without producing duplicate side effects.

### 10.1. Inbox / Deduplication Table

A consumer can store processed event IDs in the same transaction as its business update:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(150) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Pseudo flow:

```java
@Transactional
public void handle(OrderCreated event) {
    boolean firstDelivery = processedEventRepository.insertIfAbsent(
            "inventory-service", event.eventId());

    if (!firstDelivery) {
        return;
    }

    inventoryService.reserve(event.orderId());
}
```

`insertIfAbsent` must be implemented using a unique constraint/upsert or database-level duplicate-key handling. Inserting the inbox row and executing the business side effect must share the same transaction. If the side effect rolls back, the inbox insert rolls back too so redelivery can retry.

If the consumer calls an external API that cannot join the database transaction, pass the event ID/idempotency key to the target API or use a downstream outbox/inbox. Merely saving the event ID and then calling an external API can still leave the inbox and API out of sync.

### 10.2. Idempotency Does Not Ignore All Duplicates

Deduplicating by event ID eliminates redeliveries of the same event. It does not resolve two distinct events carrying identical business requests, such as two duplicate payment commands with different event IDs. The domain still needs business keys, unique constraints, and proper validation.

## 11. Per-Aggregate Ordering

Kafka only guarantees ordering within a single partition. To preserve event order for a single aggregate:

- Use `aggregateid` as the Kafka key.
- Route all events for the same aggregate to the same topic/partition.
- Do not change key strategies across versions without a migration plan.
- Optionally include `aggregate_version`/sequence in payloads.
- Consumers verify monotonically increasing versions and detect gaps or out-of-order arrivals.

Example:

```json
{
  "eventId": "f2c6f4e0-4d5b-4e15-9b31-2c4a0b1c7e10",
  "aggregateType": "Order",
  "aggregateId": "ord-1001",
  "aggregateVersion": 3,
  "eventType": "OrderConfirmed",
  "occurredAt": "2026-11-20T10:15:00Z",
  "schemaVersion": 1,
  "payload": {
    "orderId": "ord-1001",
    "status": "CONFIRMED"
  }
}
```

If version 4 arrives before version 3 due to multiple publishers or retries, consumers can detect the gap and defer/buffer rather than applying changes out of order. Handling depends on the domain: some systems only need latest state, while others must process every transition.

Changing a topic's partition count can cause keys to hash to different partitions; older and newer events for the same aggregate may split across two partitions during transition. When strict ordering is mandatory, plan partition expansions and consumer migrations carefully.

## 12. Transactional Outbox Does Not Automatically Create End-to-End Exactly-Once

Outbox solves atomicity between business state and event intent within one database. Subsequent hops can still retry:

1. DB commits business row + outbox row.
2. CDC/poller publishes event to Kafka.
3. Consumer receives event.
4. Consumer writes to its database or calls another service.

A crash at any boundary can cause redelivery. Thus, the practical model is at-least-once + idempotent processing.

Kafka transactions can help producers write multiple topics and commit consumer offsets atomically within Kafka. They do not bring external database side effects into the same transaction without a compatible distributed transaction coordinator.

Never advertise "exactly-once" just because an outbox is used. Clearly describe guarantees at each boundary:

| Boundary | Guarantee to design for |
|---|---|
| Business DB → outbox row | Atomic within the same DB transaction |
| Outbox/CDC → Kafka | Effectively at-least-once; stable event ID |
| Kafka → consumer | Consumer group may redeliver after crashes/rebalances |
| Consumer → DB | Inbox/dedup and business update in same transaction |
| Consumer → external API | Idempotency key or dedup mechanism on target system |

## 13. Outbox Retention, Cleanup, and Data Protection

The outbox table grows continuously without cleanup. Establish policies:

- Define how long published records are kept for replay/auditing.
- Archive or partition the table under high volume.
- Do not delete pending records simply because they are old; alert/quarantine and investigate.
- Coordinate cleanup with CDC snapshots and transaction log progress.
- Retain event IDs/source metadata long enough to investigate duplicates.
- Redact or avoid storing unnecessary secrets/PII in payloads.

With CDC, do not rely on a `published_at` table column if the publisher never updates it. CDC reads the database log and tracks its own offsets; deleting rows is a retention decision, not proof that consumers received events. Understand connector snapshot/offset and database log semantics before purging data.

With polling, only clean up rows after confirmed marking, once the required replay window has elapsed, and with archival/backup if auditing requires it. Never delete rows while a publisher might still be processing them or before leases expire.

## 14. Monitoring and Troubleshooting

Monitor the database, publisher/CDC, Kafka, and consumers:

| Area | Metrics to watch | Meaning |
|---|---|---|
| Outbox table | Pending row count, oldest pending age, table size | Backlog depth and table growth rate |
| Polling publisher | Poll duration, batch size, publish success/failure, retry count | Publisher health |
| CDC connector | Connector/task status, source lag, offset commits, restart count | Ability to read the transaction log |
| Database log | PostgreSQL retained WAL/slot lag or MySQL binlog availability | Disk exhaustion or missing-log risk |
| Kafka | Produce errors, topic availability, ISR, broker latency | Event ingestion health |
| Consumer | Consumer lag, processing errors, duplicate count, inbox conflicts | Event consumption health |
| Business reconciliation | DB entities vs. event counts/consumer state | Detecting business discrepancies |

Alerts should have SLO-based thresholds:

- Age of oldest pending outbox event exceeds allowable delay.
- Pending row count grows steadily rather than draining.
- CDC connector/task is `FAILED` or source lag climbs rapidly.
- WAL retained bytes/replication slot lag or binlog approaches retention limits.
- Kafka produce errors or internal/target topic unavailability.
- Consumer lag or DLT rates spike.
- Duplicate/inbox conflict rate exceeds baseline.

Do not use event IDs, customer IDs, or exception messages as unbounded-cardinality metric labels. Use controlled dimensions like connector, topic, event type, and environment.

### 14.1. DB Has Outbox Row, but Kafka Has No Event

Check:

1. Did the outbox row commit, or is it still in an uncommitted transaction?
2. Is the CDC connector/poller `RUNNING`?
3. Does the connector include the right schema/table?
4. Are source offsets advancing?
5. Does database WAL/binlog still hold the log segment the connector needs?
6. Does the connector have permission, serialization, SMT, or topic authorization errors?
7. Does the Kafka target topic exist with sufficient partitions/ISR?

### 14.2. Kafka Has Duplicate Events

Check:

- Did connector restarts or offset commits trigger replays?
- Did a snapshot re-read older outbox rows?
- Did the poller publish successfully but crash before marking the row?
- Did producer retries occur with uncertain ACK outcomes?
- Is the event ID stable across all publish attempts?
- Does the consumer have a proper inbox/unique constraint?

### 14.3. Outbox Backlog Is Growing

- Check whether DB transactions inserting outbox rows surged abnormally.
- Check publisher/connector throughput and source lag.
- Check Kafka throttling, broker availability, and authorization.
- Check payload sizes, serialization errors, and poison records.
- Increase tasks/parallelism only if the connector and source database support it; avoid overloading the DB.
- If WAL/binlog is filling up, follow the database runbook for connector recovery and storage capacity.

## 15. Practice Labs and Self-Check

### Lab A — Reproduce Dual Write

1. Write a service that creates an order and publishes to Kafka directly.
2. Commit the DB and intentionally kill the process before publishing.
3. Verify the order exists while the topic has no event.
4. Reverse the order: publish to Kafka first, then intentionally roll back the DB.
5. Verify consumers can receive an event for a non-existent order.
6. Document both failure windows and explain why retrying the request can create duplicates.

### Lab B — Implement Transactional Outbox

1. Create `orders` and `outbox_event` in the same database.
2. Write a `@Transactional` service inserting both the order and outbox row.
3. Intentionally fail the outbox insert; verify the order rolls back too.
4. Commit successfully; verify both rows exist.
5. Use a CDC connector or polling publisher to forward the outbox event to Kafka.
6. Verify the Kafka key is the aggregate ID and payload contains a stable event ID.

### Lab C — Test Duplicates and Idempotency

1. Have the publisher send an event successfully, then stop before committing offset/marking published.
2. Restart the publisher and observe the event may appear a second time.
3. Create a consumer inbox table with unique key `(consumer_name, event_id)`.
4. Send the same event twice and verify the business side effect executes only once.
5. Try two different event IDs for the same business command to identify necessary domain constraints.

### Self-Check Questions

1. What is dual write, and why can writing to the DB then publishing to Kafka lose events?
2. Why can publishing to Kafka before writing to the DB create phantom events?
3. Does `@Transactional` on a database automatically manage Kafka produces in the same transaction?
4. Which operations do Kafka transactions protect?
5. Which data does transactional outbox write inside the same DB transaction?
6. Why can an outbox still emit duplicates?
7. How does CDC reading from WAL/binlog differ from a polling publisher?
8. Why must the event ID stay stable across retries?
9. Why must the consumer inbox commit in the same transaction as business side effects?
10. Why is the aggregate ID commonly used as the Kafka key?
11. What risks does WAL/binlog retention pose when a CDC connector stops for a long time?
12. Why does using an outbox not equal end-to-end exactly-once?

## Conclusion

Direct dual writes between a database and Kafka create failure windows because the two systems commit independently. The transactional outbox resolves the most critical atomicity step by persisting business state and event intent in the same database transaction, then using CDC or a polling publisher to forward events to Kafka. Publishers can still re-emit, so event IDs must remain stable and consumers need idempotency/inboxes. Production designs must also manage per-aggregate ordering, WAL/binlog retention, outbox cleanup, connector lag, and reconciliation workflows.

## References

- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
- [Debezium — PostgreSQL connector](https://debezium.io/documentation/reference/stable/connectors/postgresql.html)
- [Debezium — MySQL connector](https://debezium.io/documentation/reference/stable/connectors/mysql.html)
- [Apache Kafka 4.1 — Design: Message delivery semantics and transactions](https://kafka.apache.org/41/design/design/)
- [Spring Framework — Declarative transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Microservices.io — Transactional Outbox pattern](https://microservices.io/patterns/data/transactional-outbox.html)
