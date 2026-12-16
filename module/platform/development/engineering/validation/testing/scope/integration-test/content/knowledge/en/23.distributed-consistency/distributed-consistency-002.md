# Where Database Transactions Combined with Message Sending Can Fail

> **Chapter:** Distributed Consistency  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learning to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. This lesson uses JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to test failure windows between database commits and message publishing.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **a PostgreSQL transaction and a Kafka publish** do not automatically form an atomic transaction.
2. List the failure windows when writing DB before sending a message, sending a message before writing DB, waiting for acknowledgments, updating outbox status, and committing consumer offsets.
3. Distinguish **lost messages**, **duplicate messages**, **indeterminate outcomes from timeouts**, **duplicate consumer processing**, and **out-of-order events**.
4. Design a **transactional outbox** to record business state and event-publishing intent within the same DB transaction.
5. Design a relay with retries, leases/claims, acknowledgments, observability, and stable event IDs; understand why an outbox usually provides **at-least-once** delivery.
6. Use **inbox/processed-events** and idempotent consumers to protect business effects when Kafka redelivers messages.
7. Distinguish Kafka transactions/exactly-once within Kafka's scope from atomicity spanning PostgreSQL, HTTP providers, and other systems.
8. Write JUnit/Spring Boot integration tests using PostgreSQL and Kafka Testcontainers, inject controlled faults at critical boundaries, and verify post-commit outcomes.
9. Handle external non-DB side effects using idempotency keys, sagas, compensation, and reconciliation when an executed external service cannot be rolled back.
10. Set clear deadlines, fixtures, namespaces, and cleanup so tests run reliably in CI.

## 1. Scenario: Creating an Order and Emitting `OrderCreated`

An API receives an order creation request. The application must save the order in PostgreSQL and emit `OrderCreated` so the Invoice Service and Reporting Service can proceed:

```text
POST /orders
    -> OrderController
    -> OrderService
         -> PostgreSQL: INSERT orders
         -> Kafka: publish OrderCreated
    -> HTTP 201 Created

Kafka:
    -> InvoiceConsumer
    -> ReportingConsumer
```

Suppose the order carries `orderId`, `requestId`, `eventId`, and `correlationId`. The engineering team wants to guarantee:

- Once an order commits, the event must eventually be emitted.
- If the order rolls back, consumers must never observe an “order created” event.
- If the relay or consumer retries, no duplicate invoice/report/business effect is created.
- Every hop can be correlated via event ID and correlation ID.
- When Kafka or PostgreSQL experiences transient failures, the system can recover without pretending an operation succeeded.

This is the **dual-write** problem: a single business operation must write to two independent systems. PostgreSQL manages database transactions; Kafka manages broker records and transactions. Calling two Java APIs sequentially does not automatically cause both resources to commit or roll back together.

## 2. Why Two Writes Are Not Atomic

### 2.1. Write DB First, Then Publish to Kafka

Naive code often looks like this:

```java
@Transactional
public Order create(CreateOrderCommand command) {
    Order order = orderRepository.save(toOrder(command));

    kafkaTemplate.send(
        "orders.events",
        order.getId().toString(),
        toOrderCreated(order)
    );

    return order;
}
```

At a glance it looks reasonable: the method is annotated `@Transactional`, so an author might assume both the database and Kafka roll back together on failure. However, this annotation **does not automatically open a distributed transaction** spanning Kafka.

Possible outcomes:

1. PostgreSQL INSERT succeeds inside an uncommitted transaction.
2. Kafka receives the event and a consumer reads it.
3. Subsequently the DB commit fails or the transaction rolls back.
4. The consumer already observed `OrderCreated` while the order does not exist.

This is a **phantom event**: a message announcing an event that the database never ultimately confirmed.

Another variant: the DB commit succeeds, and the process crashes right before calling `kafkaTemplate.send`. The order exists, yet the event is never emitted. That is a **lost event**.

### 2.2. Publish to Kafka First, Then Commit DB

```java
public Order create(CreateOrderCommand command) {
    Order order = toOrder(command);
    kafkaTemplate.send("orders.events", order.getId().toString(),
            toOrderCreated(order));

    return orderRepository.save(order);
}
```

If Kafka publishing succeeds while the DB insert/commit fails, consumers still receive the event. Swapping the order of operations merely moves the failure window; it does not solve dual-write.

### 2.3. Waiting on the Future Acknowledgment Still Does Not Create Atomicity

`KafkaTemplate.send(...)` typically returns a future. Calling `get(timeout)` tells the producer the publish outcome per acknowledgment/configuration, yet a gap remains:

```text
Kafka broker received and acknowledged the record
             |
             v
Application receives acknowledgment
             |
             X  process crash / DB rollback / network response lost
             |
             v
PostgreSQL commits or local state falls out of sync
```

Kafka's acknowledgment only says something about the **record on the broker** per producer and replication settings; it is not a PostgreSQL commit. Likewise, a PostgreSQL commit does not prove Kafka received the record.

### 2.4. Basic Failure Windows Table

| Sequence | Failure point | Possible outcome | Consequence |
| --- | --- | --- | --- |
| DB write → Kafka send | DB rolls back after Kafka received | Event exists, order does not | Consumer processes orphan data |
| DB commit → process crash before send | No publish attempt | Order exists, event lost | Downstream never updated |
| Kafka send → DB commit | DB commit fails | Event exists, order does not | Phantom event |
| Kafka send async → method returns | Future fails later | API returned success yet event never arrives | Silent event loss |
| Kafka broker ack → response timeout | Client does not know if broker wrote | Retry may send duplicate | Duplicate record |
| Kafka ack → process crash before marking published | Outbox stays pending | Relay resends | At-least-once duplicate |
| Mark published → send Kafka | Process crashes between steps | No record yet outbox is marked done | Lost event |
| Consumer DB commit → offset not committed | Consumer crashes | Kafka redelivers | Duplicate processing |
| Commit offset → consumer DB commit | DB rollback/crash | Kafka does not redeliver record | Lost business effect |
| Newer event arrives before older event | Relay/consumer concurrency | State overwritten backward | Broken business ordering |

**Key takeaway:** A timeout does not mean the operation failed. When a request or ack is lost, the outcome can be **unknown**: the system cannot be certain whether the other side committed.

## 3. What Scope Does a Spring Transaction Manage?

### 3.1. `@Transactional` Protects the Applied Transaction Manager

In a typical Spring JDBC/JPA application:

```text
@Transactional
    -> PlatformTransactionManager (e.g., JpaTransactionManager)
    -> PostgreSQL transaction
        BEGIN
        INSERT / UPDATE / DELETE
        COMMIT or ROLLBACK
```

`@Transactional` does not automatically turn a `KafkaTemplate.send` into a SQL statement inside the PostgreSQL transaction. The Kafka producer has its own transaction mechanism and a separate `KafkaTransactionManager`.

If an application has multiple transaction managers, you must know which bean is selected, which manager the annotation targets, and how transaction propagation actually behaves. Never infer from an annotation on a method that all side effects inside it roll back together.

### 3.2. `@TransactionalEventListener(AFTER_COMMIT)` Helps but Is Not Durable

One improvement is publishing only after the DB commits:

```java
@Transactional
public Order create(CreateOrderCommand command) {
    Order order = orderRepository.save(toOrder(command));
    applicationEventPublisher.publishEvent(
            new OrderCreatedLocalEvent(order.getId()));
    return order;
}

@TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
public void onOrderCreated(OrderCreatedLocalEvent event) {
    kafkaTemplate.send("orders.events",
            event.orderId().toString(),
            loadEvent(event.orderId()));
}
```

This avoids emitting events before commit during normal transaction execution. However, a gap remains:

1. PostgreSQL commit succeeds.
2. Process dies before the callback runs or before it completes publishing.
3. The DB has the order, yet there is no durable record indicating the event still needs to be emitted.

If the listener runs asynchronously, errors can occur after the HTTP response. If Kafka publishing times out, the callback also cannot roll back the already-committed DB transaction.

`AFTER_COMMIT` is useful for certain best-effort side effects or reconstructible tasks, but **does not replace an outbox** when emitting the event is a durable obligation of the business transaction.

### 3.3. `REQUIRES_NEW` Does Not Solve Dual-Write Either

Moving log/event writing into an independent DB transaction can let that transaction commit even if the business transaction rolls back. That fits certain audits of **failed attempts**, yet if the event claims a business state committed, it creates corrupt data.

Do not add `REQUIRES_NEW` just to “make sure the event isn't lost.” It opens a separate database transaction; it does not make Kafka and the business transaction atomic.

## 4. Resolution Strategies and Their Limits

| Strategy | Main guarantee | Limitations |
| --- | --- | --- |
| Direct dual-write | Simple code, fewer components | Windows for lost/duplicate/phantom events |
| Publish after commit | Avoids emitting before DB commit | Process crash after commit still loses event |
| Transactional outbox | DB state and event-publish intent commit together | Relay can send duplicates; consumer must be idempotent |
| CDC from outbox | Reads committed changes from DB log | Requires connector/schema/offset/retention/ops |
| Kafka transaction | Atomic operations inside a Kafka transaction | Does not commit PostgreSQL and HTTP providers |
| XA/distributed transaction | Can coordinate certain XA resources | High operational, lock, availability, and compatibility costs |
| Saga | Manages multiple local transactions and compensation | Not an instant rollback; requires state machine/reconciliation |

### 4.1. When Should You Use an Outbox?

An outbox fits when:

- A DB change must reliably produce an event.
- The DB and broker do not share an atomic transaction manager.
- Events may be emitted with an acceptable eventual consistency delay.
- The system can retry both the relay and consumers.
- The team can operate outbox cleanup/retention, lag monitoring, retries, and alerts.

### 4.2. When Is CDC Helpful?

CDC (Change Data Capture) can tail the PostgreSQL/MySQL WAL/binlog and forward committed outbox rows to Kafka. It avoids writing a polling relay, yet still requires:

- Writing the outbox row in the same DB transaction as the business state.
- The connector tracking offsets and recovering across restarts.
- Managing schema/event contracts.
- Safe handling of duplicates/replays by consumers.
- Retention and cleanup policies that do not delete rows before the connector reads them.
- Monitoring connector lag, snapshots, replication slots/binlog, and serialization errors.

CDC changes how the outbox is **transported**; it does not turn consumer effects into exactly-once across databases.

### 4.3. When Is a Saga Needed?

When a business workflow invokes multiple services with independent side effects (reserve inventory, authorize payment, create shipment), a single PostgreSQL transaction cannot roll back those external systems. A Saga persists workflow state and uses **compensating actions** such as releasing a reservation or voiding an authorization when a later step fails.

Compensation is a new business operation that can itself fail or require retries; it does not erase history like a DB rollback. It requires idempotency, timeouts, a state machine, and reconciliation.

## 5. Transactional Outbox: Writing Event Intent Alongside Business State

### 5.1. Basic Flow

```mermaid
flowchart LR
    C["HTTP command"] --> S["OrderService"]
    S --> TX["Single PostgreSQL transaction"]
    TX --> O[("orders")]
    TX --> B[("outbox_events")]
    B --> R["Outbox relay / CDC"]
    R --> K["Kafka broker"]
    K --> I["Idempotent consumer"]
    I --> P[("Projection / downstream DB")]
```

Inside **a single PostgreSQL transaction**:

1. Create or update the order.
2. Generate a unique event ID.
3. Serialize the payload per the defined schema.
4. Insert the outbox row including event type, aggregate ID/version, correlation metadata, and payload.
5. Commit both.

If the transaction rolls back, both the order and the outbox row roll back together. If the commit succeeds, the outbox row remains as durable proof that the event must be emitted, even if the process crashes before the relay runs.

### 5.2. Illustrative PostgreSQL Schema

```sql
CREATE TABLE orders (
    id               UUID PRIMARY KEY,
    request_id       UUID NOT NULL UNIQUE,
    sku              VARCHAR(100) NOT NULL,
    quantity         INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor >= 0),
    amount_minor     BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency         CHAR(3) NOT NULL,
    status           VARCHAR(30) NOT NULL,
    version          BIGINT NOT NULL DEFAULT 1,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE outbox_events (
    event_id          UUID PRIMARY KEY,
    aggregate_type    VARCHAR(80) NOT NULL,
    aggregate_id      UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type        VARCHAR(120) NOT NULL,
    schema_version    INTEGER NOT NULL,
    correlation_id    VARCHAR(160) NOT NULL,
    causation_id      UUID,
    content_type      VARCHAR(100) NOT NULL,
    payload           JSONB NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    attempts          INTEGER NOT NULL DEFAULT 0,
    locked_by         VARCHAR(120),
    locked_until      TIMESTAMPTZ,
    published_at      TIMESTAMPTZ,
    last_error_code   VARCHAR(80)
);

CREATE INDEX ix_outbox_pending
    ON outbox_events(created_at, event_id)
    WHERE published_at IS NULL;
```

The `locked_by`/`locked_until` columns are suggestions for multi-worker polling relays. With CDC, claim/publish state may differ or these columns may not be needed. Do not delete outbox rows immediately after sending if retention/replay/audit policies require keeping them.

### 5.3. Payload Should Be a Snapshot of the Event

An outbox row can store a snapshot:

```json
{
  "eventId": "9d41b5c4-04bd-4d2e-a84c-8b0d8d9b7b8c",
  "orderId": "6f0f79c5-38d6-41d5-bc93-0d7c985c3b3e",
  "requestId": "a3c2c2c9-96d0-40df-ae6f-4c2ad1ac9a7c",
  "sku": "BOOK-1",
  "quantity": 2,
  "unitPriceMinor": 1500,
  "amountMinor": 3000,
  "currency": "USD",
  "schemaVersion": 1
}
```

If the relay only stores `orderId` and later queries the current order to build the event, the data may already have changed. For example, an order created at version 1 has its quantity updated at version 2 before the relay runs; a relay constructing `OrderCreated` from version 2 state emits falsified history.

The outbox payload should describe **the exact event that occurred at transaction commit**, or carry enough aggregate version/snapshot data to reconstruct it accurately. If an event is designed as a “order changed” notification where consumers must read current state, publish those semantics explicitly.

### 5.4. Service Writing Order and Outbox in One Transaction

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    OrderCommandService(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional(rollbackFor = JsonProcessingException.class)
    public OrderCreatedEvent create(
            CreateOrderCommand command,
            String correlationId) throws JsonProcessingException {

        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        long unitPriceMinor = 1500L; // Fixture/catalog price for illustration.
        long amountMinor =
                Math.multiplyExact(unitPriceMinor, command.quantity());

        jdbc.update("""
            INSERT INTO orders(
                id, request_id, sku, quantity,
                unit_price_minor, amount_minor, currency,
                status, version)
            VALUES (?, ?, ?, ?, ?, ?, 'USD', 'CREATED', 1)
            """,
            orderId, command.requestId(), command.sku(),
            command.quantity(), unitPriceMinor, amountMinor);

        OrderCreatedEvent event = new OrderCreatedEvent(
                eventId, orderId, command.requestId(),
                command.sku(), command.quantity(),
                unitPriceMinor, amountMinor, "USD",
                1, correlationId);

        String payload = mapper.writeValueAsString(event);

        jdbc.update("""
            INSERT INTO outbox_events(
                event_id, aggregate_type, aggregate_id,
                aggregate_version, event_type, schema_version,
                correlation_id, content_type, payload)
            VALUES (?, 'Order', ?, 1, 'OrderCreated',
                    1, ?, 'application/json', ?::jsonb)
            """,
            eventId, orderId, correlationId, payload);

        return event;
    }
}
```

This is illustrative code; real DTOs/commands/imports, schema migrations, and application validation are required. The core point is **never calling Kafka inside this transaction**. If JSON serialization fails before commit, the exception rolls back the DB transaction; once the payload is written successfully, order and outbox commit together.

Another note: `unitPriceMinor` in the example is an illustrative fixture. Production must look up authoritative pricing per business rules and preserve catalog/price snapshot consistency rather than hardcoding prices in the service.

## 6. Outbox Relay: Sending, Acknowledging, and Marking Published

### 6.1. Why Send/Mark Ordering Matters

Two broken approaches:

```text
A. UPDATE outbox SET published_at = now()
   and then Kafka send
   -> crash before send => event is lost.

B. Kafka send
   and then UPDATE outbox SET published_at = now()
   -> crash after broker ack, before UPDATE => event may be resent.
```

Approach B is chosen in standard outboxes because **duplicates can be handled via idempotency**, whereas an event lost after being marked published is far harder to recover. This leads to **at-least-once** delivery: one logical event can appear multiple times.

### 6.2. Minimal Relay for a Single Worker

```java
@Component
class OutboxRelay {

    private final OutboxRepository outbox;
    private final EventPublisher publisher;

    OutboxRelay(
            OutboxRepository outbox,
            EventPublisher publisher) {
        this.outbox = outbox;
        this.publisher = publisher;
    }

    public void publishPending() {
        for (OutboxMessage message : outbox.findPendingBatch(100)) {
            try {
                publisher.publish(message); // Wait for broker ack.
                outbox.markPublished(message.eventId());
            } catch (Exception failure) {
                outbox.recordAttemptFailure(
                        message.eventId(), classify(failure));
                // Keep pending for retry with backoff.
            }
        }
    }
}
```

This is a **skeleton**, not a complete concurrent implementation. `findPendingBatch` and `markPublished` must use suitable transactions/repositories; backoff, alerts, locks/leases, and batch limits are required. A single worker can process sequentially; multiple relay instances need row claiming so they do not process the same batch simultaneously.

Never swallow errors and report the entire relay pass succeeded. The system needs metrics/logs for pending count, oldest pending age, attempt count, and last error category.

### 6.3. Publishing Must Observe Acknowledgments

```java
@Component
class KafkaEventPublisher implements EventPublisher {

    private final KafkaTemplate<String, OrderCreatedEvent> kafka;

    KafkaEventPublisher(
            KafkaTemplate<String, OrderCreatedEvent> kafka) {
        this.kafka = kafka;
    }

    @Override
    public void publish(OutboxMessage message) throws Exception {
        ProducerRecord<String, OrderCreatedEvent> record =
                new ProducerRecord<>(
                        "orders.events",
                        message.aggregateId().toString(),
                        message.toEvent());

        record.headers().add(
                "event-id", utf8(message.eventId().toString()));
        record.headers().add(
                "event-type", utf8(message.eventType()));
        record.headers().add(
                "schema-version",
                utf8(Integer.toString(message.schemaVersion())));
        record.headers().add(
                "X-Correlation-Id", utf8(message.correlationId()));

        kafka.send(record).get(10, TimeUnit.SECONDS);
    }
}
```

The illustrative code uses `KafkaTemplate` synchronously awaiting the future so the relay marks published only after receiving an ack. Production needs proper producer `acks`, retries, idempotence, timeouts, serializers, TLS/SASL, and exception classification. `get(10, SECONDS)` is an example deadline, not a universal value for all environments.

Even when the future succeeds, the relay can still crash before the DB updates `published_at`. The message will then be resent once lease/pending logic permits. **Never regenerate `eventId` or mint a new event on retry.**

### 6.4. Claiming Batches with Multiple Relay Workers

A production relay should prevent two workers from publishing the same row under normal conditions. PostgreSQL can use `FOR UPDATE SKIP LOCKED` in a short transaction to claim rows:

```sql
WITH candidates AS (
    SELECT event_id
    FROM outbox_events
    WHERE published_at IS NULL
      AND (locked_until IS NULL OR locked_until < now())
    ORDER BY created_at, event_id
    FOR UPDATE SKIP LOCKED
    LIMIT 100
)
UPDATE outbox_events AS o
SET locked_by = :worker_id,
    locked_until = now() + interval '30 seconds',
    attempts = attempts + 1
FROM candidates AS c
WHERE o.event_id = c.event_id
RETURNING o.*;
```

Workflow:

1. Transaction claims a batch and commits **quickly**.
2. Relay publishes records to Kafka **outside the DB transaction**.
3. Upon broker ack, update `published_at` and clear the lease conditioned on `locked_by=:worker_id`.
4. If publish fails or the process dies, the lease expires; another worker can reclaim the row.
5. If the broker already received the record but the worker failed to mark published in time, the row is reclaimed and may be emitted again.

Do not hold row locks/database transactions open while waiting on slow Kafka network calls: doing so increases lock duration, connection consumption, and risk to business transactions.

The lease must exceed expected processing time or support heartbeat/renewal. If a lease expires while the first worker is still publishing, both workers can send to the broker. Therefore **leases reduce contention**; they do not replace consumer idempotency.

### 6.5. Do Not Rely on `created_at` Order as an Absolute Ordering Guarantee

Multiple relay workers claiming batches can publish events of the same aggregate out of order. If the domain requires ordering:

- Store `aggregate_version`/sequence.
- Claim the next event only once the prior version is published, or use dedicated per-aggregate lanes/partitions.
- Keep the Kafka key equal to `aggregateId` so events for the same aggregate route to the same partition per the partitioner.
- Have consumers check versions, discard/wait on stale or out-of-order events, or quarantine them per policy.

Kafka preserves order within a partition by offset; it cannot fix events appended out of order by relays.

## 7. Consumer: DB Commit and Kafka Offset Are Also Two Separate Boundaries

### 7.1. Message Redelivery Scenario

Consumer receives an event and writes a projection:

```text
Kafka poll record E
    -> validate/deserialize
    -> BEGIN PostgreSQL transaction
       INSERT processed_events(E)
       UPDATE order_projection
    -> COMMIT PostgreSQL
    -> commit Kafka offset
```

If the process dies after PostgreSQL commits but before the Kafka offset commits, Kafka can redeliver event E. This is normal under at-least-once processing.

If the consumer does not deduplicate, redelivery can:

- Double-increment invoice counts.
- Write duplicate ledger entries.
- Send duplicate emails or webhooks.
- Increment counters or emit duplicate downstream events.

### 7.2. Inbox / Processed-Events

```sql
CREATE TABLE processed_events (
    event_id       UUID NOT NULL,
    consumer_name  VARCHAR(120) NOT NULL,
    processed_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    correlation_id VARCHAR(160) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE invoice_projection (
    order_id        UUID PRIMARY KEY,
    amount_minor    BIGINT NOT NULL,
    currency        CHAR(3) NOT NULL,
    source_event_id UUID NOT NULL
);
```

When multiple independent consumers share one inbox table, uniqueness on `(consumer_name, event_id)` lets each consumer maintain its own side effect independently.

### 7.3. Insert Inbox and Business Effect in the Same Transaction

```java
@Service
class InvoiceConsumerService {

    private final JdbcTemplate jdbc;

    InvoiceConsumerService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreatedEvent event) {
        int inserted = jdbc.update("""
            INSERT INTO processed_events(
                event_id, consumer_name, correlation_id)
            VALUES (?, 'invoice-projection', ?)
            ON CONFLICT DO NOTHING
            """,
            event.eventId(), event.correlationId());

        if (inserted == 0) {
            return; // This event already created its business effect.
        }

        if (event.amountMinor() < 0
                || event.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid OrderCreated event");
        }

        jdbc.update("""
            INSERT INTO invoice_projection(
                order_id, amount_minor, currency, source_event_id)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (order_id) DO UPDATE SET
                amount_minor = EXCLUDED.amount_minor,
                currency = EXCLUDED.currency,
                source_event_id = EXCLUDED.source_event_id
            """,
            event.orderId(), event.amountMinor(),
            event.currency(), event.eventId());
    }
}
```

If validation or projection update fails, the transaction rolls back both the `processed_events` row and the projection. When the message is redelivered, the consumer can retry. If the inbox insert had committed in a separate transaction before the business effect, a subsequent failure would cause retries to be falsely deduplicated and **lose the business effect**.

**Note:** The example uses `ON CONFLICT DO NOTHING` and uniqueness per consumer/event. Real schemas need proper constraints. When handling multiple events for the same aggregate, the upsert must check aggregate version so an older event cannot overwrite newer state.

### 7.4. Commit Offsets After the Business Transaction

For Kafka listeners, design ack/offset handling so the consumer acknowledges a record only after business processing succeeds per policy. In a synchronous listener configuration, the handler returns after the service transaction completes; only then can the container commit/ack the offset per ack mode.

If the listener dispatches work to an executor and returns immediately, the container may commit the offset before DB work completes. That is a dangerous bug: crashing midway prevents redelivery even though the effect never committed.

Explicitly verify:

- Does the listener process synchronously or asynchronously?
- Where is the DB transaction opened and committed?
- Which Kafka container ack mode/transaction manager is active?
- Do retries actually redeliver the record on failure?
- Are exceptions caught and swallowed anywhere?
- Does the DLT/recovery handler mark the offset complete per policy?

**Do not infer** offset semantics from `@KafkaListener` alone; they depend on container configuration, transaction managers, and error handlers.

## 8. Kafka Transactions and Exactly-Once Limits

### 8.1. Kafka Transactions Can Protect Kafka → Kafka Pipelines

Kafka producer transactions can combine consumed offsets and produced records inside a single Kafka transaction, such as in Kafka Streams or Kafka-native read-process-write flows. This ensures related Kafka records commit/abort together according to broker semantics.

### 8.2. They Do Not Automatically Cover PostgreSQL

The flow:

```text
Consume Kafka event
    -> UPDATE PostgreSQL
    -> Kafka transaction commit output + offset
```

still has a window between the DB commit and the Kafka transaction commit:

- DB commits first, Kafka transaction aborts → event is redelivered, requiring DB idempotency.
- Kafka offset commits before DB commit (if misordered) → DB effect can be lost.
- A distributed transaction/XA coordinator can coordinate supported resources, but it does not appear automatically simply by combining Spring Kafka + `@Transactional`.

With PostgreSQL and Kafka, **outbox + inbox/idempotency** is usually the more practical and resilient approach for many systems.

### 8.3. “Exactly Once” Must State the Exact Boundary

| Statement | What it can mean | What must not be inferred |
| --- | --- | --- |
| Kafka producer idempotence | Reduces duplicates from retries within a producer session/protocol | No duplicates across all relay restarts/replays |
| Kafka transaction | Atomic commit/abort of a set of Kafka records/offsets | PostgreSQL/HTTP side effects are also atomic |
| Consumer idempotency | One event ID creates at most one business effect in a protected DB transaction | Non-DB email/providers are automatically exactly-once |
| Outbox + retry | Event is eventually emitted if DB/relay/broker recover and retries continue | Duplicates never happen |
| Saga | Workflow advances to a final state or compensates per policy | Instant rollback of all history |

A sound claim must state **event delivery, business effect, database boundary, consumer group, and failure conditions**.

## 9. External Side Effects: Payments, Emails, and Third-Party Services

Outbox solves DB → broker, not automatically DB → HTTP provider:

```text
Order transaction commit
    -> outbox PaymentRequested
    -> Payment worker calls provider
    -> provider may authorize/charge
    -> worker records result
```

If the provider already charged yet the response timed out, the worker does not know for sure whether the charge succeeded. Resending with a new idempotency key can double-charge.

### 9.1. Use the Provider's Idempotency Key

- One payment intent gets one stable `paymentAttemptId`/idempotency key.
- Retries for the same intent keep the same key and compatible payload.
- The provider must contractually store and deduplicate keys.
- If the provider offers no idempotency, query/reconcile before retrying unsafe side effects.
- Persist the provider reference and `UNKNOWN`/`PENDING` state whenever the outcome is unconfirmed.

### 9.2. Sagas and Compensation

An illustrative saga:

```mermaid
stateDiagram-v2
    [*] --> OrderCreated
    OrderCreated --> InventoryReserved: reserve inventory
    InventoryReserved --> PaymentAuthorized: authorize payment
    PaymentAuthorized --> OrderConfirmed: confirm order
    PaymentAuthorized --> Compensation: shipment step fails
    InventoryReserved --> Compensation: payment fails
    Compensation --> InventoryReleased: release reservation
    InventoryReleased --> OrderFailed
    OrderConfirmed --> [*]
    OrderFailed --> [*]
```

Each step needs:

- Durable state transitions.
- Idempotency keys on commands/events.
- Timeouts and retry budgets.
- Retryable compensation with its own tracked state.
- Reconciliation when provider responses are ambiguous.
- Correlation ID/saga ID/causation ID for tracing.

Compensation does not always undo an action completely: a sent email cannot be “recalled”; a payment refund is a new transaction; shipped goods require a return process.

## 10. What Must Integration Tests Prove?

### 10.1. Critical Boundaries

| Test | Environment | Evidence | Limitations |
| --- | --- | --- | --- |
| DB transaction + outbox | PostgreSQL Testcontainers | Order and outbox commit/roll back together | Does not prove the broker |
| Relay → Kafka | PostgreSQL + Kafka Testcontainers | Outbox row serialized/published; key/headers right | Does not prove consumer effect |
| Broker ack lost | Real Kafka + deterministic failpoint | Retry can create duplicates with same event ID | Does not simulate all physical network faults |
| Consumer inbox | Kafka + PostgreSQL | Duplicate events produce a single DB effect | Does not protect non-DB providers |
| Consumer offset failure | Kafka + DB + failpoint | Replay after DB commit does not duplicate | Must verify real ack config |
| Schema evolution | V1/V2 fixtures + real serializer | Consumer reads historical data | Does not prove semantics without an oracle |
| Saga/provider | Provider stub/sandbox + DB | Retries, idempotency, compensation | Stubs do not prove production provider behavior |
| End-to-end | HTTP + DB + Kafka + consumer | Workflow and final state converge | More expensive; pick critical paths |

### 10.2. Test Matrix by Failure Window

| ID | Fault injection point | Controlled action | Expectation |
| --- | --- | --- | --- |
| D01 | Before DB commit | Throw exception after inserting order/outbox | Both rows roll back, no event |
| D02 | After DB commit, before relay | Stop relay/process in test | Order + outbox remain durable |
| D03 | Kafka broker unavailable | Publisher fails before ack | Outbox remains pending, retries after recovery |
| D04 | Broker acks, relay sees timeout | Failpoint after delegate publish | Retry may duplicate record while eventId stays unchanged |
| D05 | After publish ack, before mark published | Crash/failpoint at relay boundary | Outbox retries; consumer creates no duplicate effect |
| D06 | Consumer before DB commit | Throw inside transaction handler | Inbox/projection roll back, offset unconfirmed per policy |
| D07 | After DB commit, before offset ack | Failpoint before ack | Redelivery, inbox prevents duplicate |
| D08 | Consumer receives duplicate | Send same eventId twice | Single business effect |
| D09 | Malformed schema event | Send malformed raw bytes | DB unchanged; retry/DLT per policy |
| D10 | Wrong aggregate version event | Send older version after newer version | Does not roll projection back to stale state |
| D11 | Provider response timeout | Provider stub may have processed request | UNKNOWN/reconcile or retry with same idempotency key |
| D12 | Two relays claiming together | Run concurrent workers | No lease contention corruption; duplicates handled safely |
| D13 | Lost correlation metadata | Strip header in relay/test adapter | Test detects broken workflow trace |
| D14 | Kafka publish succeeds, DB mark fails | PostgreSQL failure after ack | Retry with same eventId |
| D15 | Saga compensation fails | Provider compensation returns error | State stays pending/retry, alert/reconcile |

## 11. JUnit + PostgreSQL and Kafka Testcontainers

### 11.1. Illustrative Dependencies

With Spring Boot 3.x, Java 17+, and Gradle Kotlin DSL:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.kafka:spring-kafka")
    implementation("org.springframework.boot:spring-boot-starter-json")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.springframework.kafka:spring-kafka-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.testcontainers:kafka")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Kafka Testcontainers package names/APIs change across major versions. The example below uses `org.testcontainers.containers.KafkaContainer` with a compatible Confluent Kafka image supported by that Testcontainers release. For newer Testcontainers releases with a dedicated Kafka package, adjust dependencies/imports consistently; never mix APIs across major versions.

### 11.2. Starting Both Real Dependencies

```java
@Testcontainers
@SpringBootTest
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
class OrderOutboxIntegrationIT {

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka =
            new KafkaContainer(
                DockerImageName.parse("confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }

    @Autowired OrderCommandService orderService;
    @Autowired OutboxRelay relay;
    @Autowired JdbcTemplate jdbc;

    // Test methods below use the real service/relay.
}
```

This is an illustrative skeleton. `@ServiceConnection` supports PostgreSQL in compatible Spring Boot versions; Kafka bootstrap servers are wired via `@DynamicPropertySource`. The application requires real migrations creating orders/outbox tables, topics, and producer/relay beans configured from these properties.

If the project's Spring Boot/Testcontainers version does not support `@ServiceConnection` for PostgreSQL, use `@DynamicPropertySource` for the JDBC URL, username, and password. Never hardcode `localhost:5432` or `localhost:9092` in CI.

### 11.3. Verifying DB and Outbox Commit Together

```java
@Test
void orderAndOutboxCommitTogether() {
    UUID requestId = UUID.randomUUID();
    String correlationId = "it-" + UUID.randomUUID();

    OrderCreatedEvent event = orderService.create(
            new CreateOrderCommand(
                    requestId, "BOOK-1", 2),
            correlationId);

    Integer orders = jdbc.queryForObject("""
        SELECT COUNT(*) FROM orders
        WHERE id = ? AND request_id = ?
        """, Integer.class, event.orderId(), requestId);

    Integer outbox = jdbc.queryForObject("""
        SELECT COUNT(*) FROM outbox_events
        WHERE event_id = ? AND aggregate_id = ?
          AND correlation_id = ?
        """, Integer.class,
        event.eventId(), event.orderId(), correlationId);

    assertThat(orders).isEqualTo(1);
    assertThat(outbox).isEqualTo(1);
}
```

The method body assumes `OrderCommandService` executes a transaction and returns after the proxy commits successfully. Because the test calls the Spring-managed bean outside a transaction, subsequent JDBC queries observe committed state.

### 11.4. Verifying Rollback Leaves Neither Order Nor Outbox

You can add a test-only failpoint **after both INSERTs have run but before the method finishes**:

```java
@Test
void failureBeforeCommitRollsBackOrderAndOutbox() {
    UUID requestId = UUID.randomUUID();
    String correlationId = "it-" + UUID.randomUUID();

    assertThatThrownBy(() ->
            failingOrderService.createThenFail(
                    new CreateOrderCommand(
                            requestId, "BOOK-1", 2),
                    correlationId))
        .isInstanceOf(InjectedFailure.class);

    Integer orders = jdbc.queryForObject("""
        SELECT COUNT(*) FROM orders WHERE request_id = ?
        """, Integer.class, requestId);

    Integer outbox = jdbc.queryForObject("""
        SELECT COUNT(*) FROM outbox_events
        WHERE correlation_id = ?
        """, Integer.class, correlationId);

    assertThat(orders).isZero();
    assertThat(outbox).isZero();
}
```

`failingOrderService` must be a Spring bean with a real `@Transactional` boundary; the failpoint throws a runtime exception inside that same transaction. If the exception is thrown only after the transaction has already committed, this rollback assertion will no longer hold.

### 11.5. Verifying the Relay Emits a Kafka Record from the Outbox

A subsequent test uses an independent consumer reading raw bytes or DTOs:

1. Create an order via the service.
2. Verify the outbox row committed.
3. Invoke the relay once.
4. Read the record from Kafka Testcontainers using a fresh consumer group.
5. Assert key = `aggregate_id`, eventId/correlation/schema headers, and payload matching the outbox snapshot.
6. Query `published_at` to verify the relay marks it only after acknowledgment per implementation.

Do not use the Java event object from the same method as the sole expected value; expectations must come from independent fixtures/database business rules to catch serializer or payload errors.

### 11.6. Verifying Duplicates After an Ambiguous Acknowledgment

To reproduce this difficult window, use a **test-only** publisher decorator:

```java
@TestConfiguration
static class AckLossTestConfiguration {

    @Bean
    @Primary
    EventPublisher failOnceAfterBrokerAck(
            KafkaEventPublisher realPublisher) {
        AtomicBoolean first = new AtomicBoolean(true);

        return message -> {
            realPublisher.publish(message); // Already awaited Kafka ack.
            if (first.compareAndSet(true, false)) {
                throw new TimeoutException(
                    "Injected: acknowledgement lost after broker accepted");
            }
        };
    }
}
```

This is a **deterministic failpoint**, not a physical network partition simulation: the broker received the record, yet the relay receives an error as if the ack never arrived. The next relay run publishes the same outbox event again while the row remains pending.

The test should prove:

- Kafka can contain two records with the **same eventId** during the failure window.
- Both records preserve the exact `aggregateId`, request ID, and correlation ID.
- The consumer inbox records one logical event and produces only one business effect.
- The relay eventually marks the outbox published once a retry receives an ack.

In real tests, the decorator must wire into the exact `EventPublisher` injected by the relay without creating uncontrolled duplicate beans. To simulate real broker/network faults, use Toxiproxy/separate fault injection; the test decorator above is valuable because it reproduces the exact “broker accepted, caller doesn't know” window.

### 11.7. Verifying Consumer DB Commit Followed by Redelivery

Scenario:

1. Kafka delivers event E.
2. Consumer writes `processed_events` + projection inside one PostgreSQL transaction.
3. Test injects a failure **after the DB commit but before the offset is acknowledged**.
4. Broker redelivers E.
5. Consumer runs again, hits the inbox insert conflict, and skips the business effect.
6. The final projection/invoice reflects only one effect.

This is the most important test for at-least-once. You must test real container ack/offset policies; calling `InvoiceConsumerService.apply(event)` directly twice only tests service idempotency and does not prove Kafka redelivery and offset behavior.

### 11.8. Real HTTP Requests and Transaction Tests

When the flow starts from HTTP:

- Use `@SpringBootTest(webEnvironment=RANDOM_PORT)` and `TestRestTemplate`/an HTTP client.
- Send requests with distinct `requestId` and `X-Correlation-Id`.
- After HTTP 201, query PostgreSQL to confirm order + outbox committed.
- Wait for the Kafka record/consumer projection using Awaitility with a deadline.
- Do not put `@Transactional` on the test method expecting it to roll back server transactions running on another thread.
- Clean up order/outbox/projection rows by request/event ID respecting FK relationships.

## 12. Injecting Controlled Faults Instead of Relying on Random Timing

### 12.1. Boundary-Specific Failure Injection

A trustworthy test controls **the exact failure point**:

| Point to verify | Reproducible fault injection | What to observe |
| --- | --- | --- |
| Before DB commit | Test-only exception hook inside transactional service | Order + outbox roll back together |
| After DB commit, before relay | Do not run relay or pause scheduler | Outbox stays pending |
| Before Kafka broker ack | Publisher decorator throws before delegate/ack | Outbox stays unpublished, retries later |
| After broker ack, before mark | Delegate publish succeeds then decorator throws timeout | Retry may send duplicate with same eventId |
| Consumer before DB commit | Throw inside transactional handler | Inbox + projection roll back |
| Consumer after DB commit, before offset | Controlled listener/container failpoint | Redelivery and deduplication |
| DB temporarily unavailable | Fault proxy / isolated DB container stop in dedicated test | Retry/alert, never mark success |
| Kafka temporarily unavailable | Broker fault/stop/Toxiproxy | Outbox remains pending and recovers |
| External provider response lost | Stub records request then times out response | UNKNOWN/reconcile/idempotency |

Do not throw an exception just anywhere and claim you tested all failure windows. The fault location determines which resources have committed.

### 12.2. Do Not Use `Thread.sleep` to Create Races

Wrong:

```java
Thread.sleep(3000);
assertThat(outboxRepository.countPending()).isEqualTo(0);
```

Elapsed time does not prove the relay ran or the consumer processed. Use Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        assertThat(outboxRepository.findByEventId(eventId)
                .orElseThrow().publishedAt())
            .isNotNull();
    });
```

Poll conditions must be **targeted**. If a test wants to prove “no event was sent,” polling and seeing nothing once is not proof; you must control the relay/consumer and inspect the corresponding durable state.

### 12.3. Clocks, Leases, and Retry Backoff

- If the relay has `next_attempt_at`/leases, inject a `Clock` into business scheduling logic to test retries deterministically.
- PostgreSQL `now()` uses the DB server's clock; a fake Java `Clock` does not alter DB server time.
- Lease-expiry tests can set `locked_until` into the past in fixtures or use a controlled DB clock rather than sleeping 30 seconds.
- Backoff tests verify attempt counts and next retry windows without waiting through minutes of production delays.
- Test broker readiness separately from business retries so startup latency is not mistaken for an outbox failure.

## 13. Sagas, Compensation, and Reconciliation

### 13.1. Local Transactions Cannot Undo Providers

Example order workflow:

1. DB commits order.
2. Inventory service reserves stock.
3. Payment provider authorizes.
4. Shipment provider creates shipment.
5. Shipment provider times out, though it may have created the shipment.

No `@Transactional` on `OrderService` can roll back side effects already committed in Inventory/Payment/Shipment.

### 13.2. Saga State Machine

```mermaid
stateDiagram-v2
    [*] --> OrderCreated
    OrderCreated --> InventoryReserved: reserve inventory
    InventoryReserved --> PaymentAuthorized: authorize payment
    PaymentAuthorized --> OrderConfirmed: confirm order
    PaymentAuthorized --> Compensation: shipment step fails
    InventoryReserved --> Compensation: payment fails
    Compensation --> InventoryReleased: release reservation
    InventoryReleased --> OrderFailed
    OrderConfirmed --> [*]
    OrderFailed --> [*]
```

Each step requires:

- Durable state transitions.
- Idempotency keys on commands/events.
- Timeouts and retry budgets.
- Retryable compensation with tracked state.
- Reconciliation when provider responses are ambiguous.
- Correlation ID/saga ID/causation ID for tracing.

Compensation does not always completely reverse an action: a sent email cannot be “recalled”; a payment refund is a new transaction; shipped items require a returns workflow.

### 13.3. Reconciliation Is Part of the Design

When the outcome is unknown:

- Query the provider by provider reference or idempotency key.
- Compare provider state with local workflow state.
- Transition to confirmed/failed/compensation pending according to the result.
- Emit audit events and alert when SLAs are breached.
- Never issue a new command with a new idempotency key merely because the prior request timed out.

Integration tests can use WireMock/a provider sandbox to simulate “provider received request, response lost,” then verify reconciliation retrieves the existing state rather than creating a second side effect.

## 14. Common Bugs and How to Spot Them

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Order exists but event does not | Crash after DB commit before publish | Query outbox/pending lag |
| Consumer receives event but order does not exist | Published before DB commit or wrong transaction boundary | Compare event/order IDs and commit evidence |
| Event appears twice | Ack timeout or crash before mark published | Same eventId across records |
| Consumer creates two invoices | No inbox/dedup or inbox in separate transaction | Query `processed_events` + invoice rows |
| Outbox pending keeps growing | Kafka unavailable, serializer error, dead relay/stuck lease | Attempts, oldest age, last error |
| One event emitted continuously | Unbounded retries, poison event, broken ack/config | DLT, retry budget, error category |
| Consumer state regresses version | Out-of-order events or upsert missing version guard | Aggregate sequence and partition/order |
| DB transaction rolled back yet event exists | Direct publish before commit | Failpoint test inside DB transaction |
| `@Transactional` did not roll back | Self-invocation, wrong transaction manager, exception policy | Proxy boundary, manager, rollback rules |
| API returns 201 yet outbox is empty | Transaction annotation bypassed or written outside tx | Query after response, transaction integration test |
| Outbox marked published yet Kafka has no record | Marked before ack or swallowed exception | Audit sequence, relay code |
| Consumer offset committed yet DB has no effect | Ack before commit or unfinished async work | Listener transaction/ack ordering |
| DLT contains secrets | Error handler serialized sensitive headers/payload | DLT fixture/log redaction |
| Random CI failures | Shared IDs/topics, timing, container lifecycle | UUID fixtures, deadlines, namespaces |

## 15. Hands-On Exercise: Enrollment and `EnrollmentCreated`

**Context:** `Enrollment API` creates a course enrollment in PostgreSQL. After commit, `EnrollmentCreated` is emitted to Kafka for Billing and Learning Progress updates.

### 15.1. Business Contract

- `POST /enrollments` accepts `requestId`, `learnerId`, `courseId`.
- One `requestId` creates at most one enrollment per the idempotency policy.
- Enrollment and outbox row must commit/roll back together.
- Event carries a stable `eventId`, `enrollmentId`, `requestId`, schema version, and correlation ID.
- Kafka key is `enrollmentId`.
- The Billing consumer records the processed event and billing projection in a single DB transaction.
- Redelivering the same `eventId` must not create duplicate charges/invoices.
- If the payment provider times out, the workflow enters `UNKNOWN`/`PENDING` and reconciles using the provider idempotency key.

### 15.2. Failure Matrix

| Case | Fault injected | Expectation |
| --- | --- | --- |
| E01 | Validation fails before transaction | No enrollment/outbox |
| E02 | Throw after both INSERTs before commit | Both roll back |
| E03 | DB commit completes, relay has not run | Outbox stays pending |
| E04 | Kafka unavailable | Outbox not marked published |
| E05 | Broker receives record, relay hits simulated timeout | Retry keeps same eventId/correlation |
| E06 | Relay crashes before marking published | Event may repeat, consumer is idempotent |
| E07 | Consumer fails before DB commit | Inbox/projection roll back |
| E08 | Consumer DB commit finishes, offset ack fails | Redelivery, single business effect |
| E09 | Same eventId with different payload | Conflict detected; not silently accepted |
| E10 | Schema V1 event replayed by V2 consumer | Reader/defaults follow contract |
| E11 | Older version arrives after newer version | Projection does not regress |
| E12 | Payment provider authorized, response timed out | Reconcile using the same idempotency key |
| E13 | Compensation inventory release times out | Saga keeps compensation pending and retries |
| E14 | Two relay workers run concurrently | Claims/leases and idempotency protect correctness |
| E15 | Correlation ID lost across outbox | Test detects metadata mismatch |

### 15.3. Practice Steps

1. Write PostgreSQL migrations for `enrollments`, `outbox_events`, `processed_events`, and projection.
2. Implement `EnrollmentCommandService` with `@Transactional`; write enrollment and outbox in the same transaction.
3. Use PostgreSQL Testcontainers to prove atomic commit/rollback at the DB level.
4. Implement the relay using a publisher abstraction; wait for broker ack before marking published.
5. Use Kafka Testcontainers to verify key, payload bytes, `eventId`, and correlation headers.
6. Inject a failure after broker ack but before marking published; verify duplicates with the same `eventId` can happen.
7. Implement an idempotent consumer using a unique processed event ID in a shared transaction with the projection.
8. Inject a failure after DB commit but before offset ack; verify Kafka redelivery does not duplicate effects.
9. Send malformed schema/metadata events; verify retry/DLT/quarantine per policy.
10. Test out-of-order events using aggregate versions.
11. Simulate a payment provider timeout after accepting a request; verify reconciliation.
12. Document the guarantee proven at each boundary and what remains untested.

### 15.4. Self-Check Questions

1. **Why can committing DB then publishing to Kafka still lose events?** The process can die between the two operations; without an outbox there is no durable intent.
2. **Why can publishing to Kafka then committing DB create phantom events?** The DB can roll back after the broker already accepted the record.
3. **Does `@Transactional` automatically span `KafkaTemplate`?** No; transaction managers and resources are separate.
4. **Is an `AFTER_COMMIT` listener durable?** No; the process can die after commit before the callback/publish finishes.
5. **What does an outbox guarantee?** Business state and event-publish intent commit together in one DB transaction.
6. **Why can an outbox emit duplicates?** The broker ack can arrive before the relay dies prior to marking the row published.
7. **Why not mark published before sending?** A crash between marking and sending loses the event.
8. **Why must the inbox insert be in the same transaction as the business effect?** If the inbox commits first and the effect fails, retries are falsely deduplicated and the effect is lost.
9. **What happens if the consumer DB commits before the offset commits?** Kafka can redeliver; inbox/idempotency prevents duplicate effects.
10. **Does Kafka exactly-once cover PostgreSQL?** No; Kafka transactions alone do not create a distributed transaction.
11. **How does `eventId` differ from a Kafka offset?** `eventId` identifies a logical business event; an offset locates a record within a partition.
12. **Do leases guarantee zero duplicates?** No; an older worker can still publish after its lease expires.
13. **Why do events need aggregate versions?** To detect and handle out-of-order updates.
14. **Does a payment provider timeout mean no charge happened?** No; the outcome may be unknown, requiring idempotency/reconciliation.
15. **Is compensation a rollback?** No; it is a new business action offsetting an already-executed side effect.

## 16. Checklist Before Promoting Distributed-Consistency Integration Tests to CI

- [ ] I have explicitly identified the DB transaction manager, Kafka producer transaction manager, and consumer ack/offset policy.
- [ ] I do not assume `@Transactional` spans PostgreSQL and Kafka merely because both are in one Java method.
- [ ] I test DB write → publish and publish → DB commit failure windows if direct dual-write still exists anywhere.
- [ ] For mandatory events, order/business state and outbox row are written in **the same PostgreSQL transaction**.
- [ ] Rollback tests prove neither the business row nor the outbox row exists.
- [ ] Outbox payloads capture the accurate snapshot/contract at commit time, or notification semantics are explicitly documented.
- [ ] `eventId`, aggregate ID/version, `requestId`, and `correlationId` have distinct semantics and remain stable across retries.
- [ ] The relay marks published only after broker acknowledgment per policy.
- [ ] Relay retries never mint a new `eventId` for the same logical event.
- [ ] Multi-worker relays use proper claims/leases/locking and never hold DB transactions open during network waits.
- [ ] I accept duplicate deliveries can occur and have consumer idempotency in place.
- [ ] Inbox/processed-event markers and business effects execute inside the same DB transaction.
- [ ] Consumer offsets/acks are confirmed only after successful business processing per configuration.
- [ ] Tests cover DB commit succeeding while offset ack fails, verifying redelivery.
- [ ] Events for the same aggregate have a key/partition/sequence policy; consumers handle out-of-order explicitly.
- [ ] V1/V2 schemas, malformed payloads, poison messages, retry budgets, and DLT are tested.
- [ ] Kafka transactions are not advertised as end-to-end exactly-once across PostgreSQL/providers.
- [ ] External HTTP side effects have idempotency keys and `UNKNOWN`/reconciliation states.
- [ ] Saga compensation has persisted state, retries, and compensation-failure tests.
- [ ] Testcontainers use real PostgreSQL/Kafka, dynamic ports, and readiness checks; brokers are not mocked when verifying wire behavior.
- [ ] Fault injection hits exact boundaries: before commit, after commit, before ack, after ack, before offset.
- [ ] Polling uses deadlines/correlations/eventIds rather than fixed `Thread.sleep`.
- [ ] Test fixtures use dedicated UUIDs/`requestId`/`eventId`/topics/groups; cleanup deletes only test-owned data.
- [ ] Spring TestContext caching and container lifecycles never leave beans pointing at stopped containers.
- [ ] For `RANDOM_PORT` HTTP tests, I do not expect `@Transactional` on JUnit to roll back server transactions.
- [ ] CI records oldest outbox age, attempts, safe event IDs, and failure categories without logging secrets/PII.
- [ ] Test conclusions state the exact proven boundary: DB atomicity, broker publish, consumer effect, or saga/provider.
- [ ] The phrase “exactly once” is never used without specifying scope and conditions.

## Takeaways

A DB transaction and a message send are **two operations on two separate resources**, so failure windows always exist without coordination. Sending before commit risks phantom events; committing before publishing risks lost events; ambiguous timeouts/acks lead to duplicates; committing consumer DB before committing offsets leads to redelivery. **Transactional outbox** records business state and event intent in one transaction; relays typically accept at-least-once delivery and keep event IDs stable. **Inbox/idempotent consumers** turn duplicate deliveries into a single business effect; sagas, idempotency keys, and reconciliation handle non-DB side effects that cannot be rolled back. Use **JUnit, Spring TestContext, and PostgreSQL and Kafka Testcontainers** with controlled failpoints, bounded polling, and isolated fixtures to verify every failure window before trusting distributed workflows in CI.
