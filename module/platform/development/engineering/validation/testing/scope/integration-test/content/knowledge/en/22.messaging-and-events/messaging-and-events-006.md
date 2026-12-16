# Duplicate Messages, Redelivery, and Idempotent Processing

A consumer may successfully process an `OrderPlaced` event, commit a record to PostgreSQL, and then lose its connection **before the broker records the acknowledgment/offset**. When the consumer restarts, that exact message is redelivered. If the handler deducts inventory or sends an email on every receipt, a single order can be processed twice even though the broker is operating strictly according to its configured delivery semantics.

**Duplicate messages, redelivery, and idempotent processing** mean designing so that re-receiving the same logical event or repeating a business request does not produce side effects violating the contract. What matters is not forbidding the broker from delivering duplicates, but **defining trust boundaries**, **recording processing state durably**, **placing side effects inside the right transaction**, and **testing against real brokers and databases** to prove correctness across retries, crashes, and concurrency.

This lesson belongs to the **Messaging and Events** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module targets designing integration tests across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to run reliably in CI. Examples use Java, Spring Boot, PostgreSQL, and Kafka; RabbitMQ is compared at the corresponding boundaries. Topic names, schemas, annotations, and dependencies are illustrative and must be adapted to your real system version.

**Learning outcomes:** After this lesson, learners can:

- Explain why `at-least-once` leads to redelivery and why seeing a message twice is not necessarily a broker bug.
- Distinguish `eventId`, `correlationId`, `idempotencyKey`, and business keys.
- Design an idempotent consumer using an **inbox/processed-message ledger**, PostgreSQL unique constraints, and transactions.
- Distinguish technical deduplication from idempotency at the business-effect level.
- Explain the limits of Kafka idempotent producers, Kafka transactions, consumer offsets, and RabbitMQ acknowledgments.
- Test failure branches before commit, after commit but before ack, retries, DLQ, replays, and concurrency.
- Use Kafka/PostgreSQL Testcontainers, JUnit, and Spring TestContext to test duplicate delivery and committed side effects.
- Organize fixtures and ownership-based cleanup so multiple CI workers do not interfere with one another.

## 1. Classic Failure Model: Committed While Broker Does Not Know

Suppose Checkout emits `OrderPlaced` for Inventory to reserve stock:

```mermaid
sequenceDiagram
    participant B as Message broker
    participant C as Inventory consumer
    participant DB as PostgreSQL
    B->>C: Deliver OrderPlaced(event-42)
    C->>DB: BEGIN; reserve stock; mark processed
    DB-->>C: COMMIT succeeded
    Note over C,B: Process killed before ACK/offset commit
    B->>C: Redeliver event-42 after restart/rebalance
    C->>DB: Check event-42 already processed
    DB-->>C: Already processed; do not deduct stock again
    C-->>B: ACK / complete to commit offset
```

A test suite that merely "sends one event and sees one reservation" only checks the happy path. Reliable tests must also send the same event again or simulate the corresponding failure window and verify **the business effect count remains one**.

### 1.1. Distinguishing Four Types of Repetition

| Phenomenon | Example | How to Handle |
|---|---|---|
| **Broker redelivery** | Same Kafka record consumed again after uncommitted offset | Record processed event; commit effect before ack |
| **Producer duplicate** | Producer retry or outbox relay emits two records with the same event ID | Consumer deduplicates by stable event ID |
| **Logical duplicate request** | Two HTTP requests with the same `Idempotency-Key` creating an order | Unique business request key, return the same result |
| **Two events with different IDs but same intent** | `event-1` and `event-2` both say "reserve order-123" | Unique constraint on `orderId` / business invariant |

Guarding solely against the **same event ID** does not protect when a producer emits two distinct event IDs for the same logical command. Conversely, merging all events sharing a `correlationId` would drop valid consecutive events within a trace.

### 1.2. Idempotency Does Not Mean "Everything Executes Only Once"

The desired property is often expressed as:

\[
f(f(s,e),e)=f(s,e)
\]

For state \(s\), event \(e\), and effect \(f\), applying the same logical event a second time leaves the business outcome unchanged after the first application. In real systems, side effects span databases, caches, brokers, emails, and payment providers; idempotency must be evaluated **at each boundary**, not merely by how many times a Java method is invoked.

Some actions are inherently idempotent, such as setting `status = 'PAID'` under valid preconditions; however, incrementing `paid_count = paid_count + 1`, deducting `stock_available = stock_available - qty`, or sending notifications is not automatically idempotent.

## 2. Delivery Semantics: At-Most-Once, At-Least-Once, and Exactly-Once

| Semantics | Expected Property | Trade-offs / Limits |
|---|---|---|
| **At-most-once** | No normal redelivery once the message is considered handled | May lose messages if ACK/offset arrives before side effects and the process crashes |
| **At-least-once** | Broker/client may redeliver until confirmed | Duplicates occur; handlers must be idempotent |
| **Exactly-once** within a defined domain | Certain Kafka stream/read-process-write operations have atomic/transactional guarantees | Does not cover PostgreSQL, emails, REST calls, or payments by default |

The label "exactly once" only holds within the **scope actually managed by that protocol/transaction**. Kafka transactions can coordinate records/offsets inside Kafka when properly designed. They **do not automatically merge** a PostgreSQL commit and a Kafka offset commit into a single distributed transaction. Hence, a Kafka → PostgreSQL application still normally requires an idempotent consumer.

### 2.1. Failure Windows That Create Duplicates or Lost Messages

```text
Receive message
    |
    v
Validate / write database
    |
    v
Commit database
    |
    v
ACK / commit consumer offset
```

- If ACK/offset is confirmed **before** DB commit and the process dies: risk of **lost business effect**.
- If DB commits **before** ACK and the process dies: risk of **redelivery**, requiring idempotency.
- If broker transactions and DB transactions are independent: there is no automatic atomicity between them.
- On response/ack timeout, the caller sometimes **does not know** whether the operation committed; it must reconcile state instead of assuming rollback.

Common practice prefers controlled redelivery paired with idempotent side effects rather than risking lost messages.

## 3. Where Can Redelivery Come From?

Specific mechanisms vary by broker and consumer library, yet common duplicate sources include:

1. Publisher sends successfully without receiving confirmation, so it resends.
2. Transactional outbox relay publishes and then dies before marking the outbox record published.
3. Kafka consumer processes the record and commits PostgreSQL without committing the offset.
4. Consumer group rebalance causes uncommitted-offset records to be reread.
5. RabbitMQ consumer disconnects or calls `nack(requeue=true)`, returning the message to the queue.
6. Handler throws an exception and the listener container/error handler retries.
7. Operator replays a range of Kafka offsets or redrives from the DLQ.
8. Network partition/timeout leaves the client uncertain whether the broker received the publish.
9. Two logical events created from the same request due to API retries lacking idempotency.
10. Two listeners/subscriptions observing the event when topic/queue/group topology is designed for broadcast.

**Key distinction:** intentional broadcast to *two different consumer services* is not duplication within a single consumer. If Billing and Inventory both need `OrderPlaced`, each side must have its own processing namespace; never share a single system-wide dedupe key where Inventory accidentally blocks Billing.

## 4. Kafka and RabbitMQ: Acknowledgments Are Not Alike

Kafka and RabbitMQ use different coordination models; tests must match the broker actually used.

| Topic | Kafka Consumer Group | RabbitMQ Consumer |
|---|---|---|
| Progress identifier | Offset per topic-partition and consumer group | Delivery/ack per channel/queue |
| Receiving a message again | Uncommitted offset, seek/rebalance/restart | Unacked delivery requeued/disconnected/nacked |
| Confirmation | Offset commit managed by client/container | `basicAck` or ack mode/container policy |
| Retries | Error handler, seek/retry topics, offset strategy | Requeue, dead-letter exchange, delayed retry topology |
| Ordering | Record order within each partition | Queue order may be affected by retries, concurrency, priority |
| "Read" vs "processed" | Polling a record does not mean DB commit | Delivery does not mean consumer ack |
| Reading history again | Offset replay/retention | Depends on queue/DLQ/topology, unlike a Kafka log |
| Deduplication key should use | Stable event/business identity | Stable event/business identity |

### 4.1. Kafka Offset Commit Is Consumer Group Progress

A Kafka offset marks the next position to read on a partition. If a consumer commits the offset after DB writes yet crashes before the offset commit, the record can still be redelivered. If you switch `group.id` in a test to "reread all events", you may be creating an **independent consumer** rather than reproducing a live group's retry; state your goal explicitly.

**Do not use offsets as business idempotency keys:** an offset identifies a record in a specific topic-partition and can change when an event is republished/replayed to another topic; multiple broker records can share the same `eventId` at different offsets.

### 4.2. RabbitMQ Delivery Tags Only Have Meaning Within a Channel

With manual ack, `deliveryTag` confirms a delivery on one specific channel; it is not a durable identity of the logical event. A redelivered message may receive a different delivery tag. Never store delivery tags in an inbox as dedupe keys.

When a listener receives an event and commits to the DB, ack should occur per policy **after** the DB transaction succeeds. If the listener throws and the container chooses nack/requeue, redelivery must be safe. When using DLX/DLQ, verify the real topology and dead-letter conditions; never assume every error automatically routes to the DLQ.

## 5. Event Envelopes Must Carry Durable Identity

Illustrative event contract:

```json
{
  "eventId": "ce9e2745-d11b-46a6-8ba5-99bce7a4093e",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "4d2df24e-1f71-4b1c-b07d-d7f361eaa02c",
  "aggregateVersion": 3,
  "tenantId": "6a944ef6-e383-48b0-9bb1-e8fa7f6052f8",
  "correlationId": "27e3988b-c34d-4a09-b6a8-11caf9e93fde",
  "causationId": "e14ca670-2a56-43ef-b4ac-273722cc52c6",
  "occurredAt": "2026-12-12T03:00:00Z",
  "payload": {
    "orderId": "4d2df24e-1f71-4b1c-b07d-d7f361eaa02c",
    "sku": "book-001",
    "quantity": 2
  }
}
```

Fields serve distinct roles:

| Field | Role | Used for Deduplication? |
|---|---|---|
| `eventId` | Identifies one **logical event** | Yes, within the appropriate consumer namespace |
| `aggregateId` | Resource owning state | May participate in business uniqueness |
| `aggregateVersion` | Order/version of aggregate state | Used to check order, stale/out-of-order arrivals |
| `correlationId` | Links multiple operations in a flow | **Never** use alone for deduplication |
| `causationId` | Preceding event/command that caused this event | Does not replace `eventId` |
| `tenantId` | Multi-tenant boundary | May form part of a composite ownership key |
| `schemaVersion` | Payload format version | Not a message identity |
| `idempotencyKey` | Identity of the request/command producing side effects | Needed when preventing logical duplicate requests |

### 5.1. Producers Must Preserve `eventId` on Retry

If an outbox relay resends the **exact same event**, it must keep the stored `eventId`. Never generate a new UUID on every `KafkaTemplate.send(...)` retry, or the consumer will mistake it for a new logical event.

A new request can yield a different `eventId`; when the same business command is retried at the API, **request idempotency** on the producer/order service prevents generating multiple events for the same intent.

### 5.2. Same `eventId` with Different Payload: An Anomaly to Detect

If two records carry the same `eventId` yet different `quantity`, that indicates a producer bug, data corruption, or contract violation. If the consumer merely says "already saw that ID so skip", it can hide a serious bug. Store an additional `payload_hash` or schema/version and check mismatches per policy:

- **Same event ID + same canonical payload:** valid duplicate; do not repeat side effects.
- **Same event ID + conflicting payload:** emit a metric/security diagnostic and handle as a data integrity violation; never silently overwrite old state with the new payload.
- **Same order ID + different event ID:** check whether the business operation should execute twice or only once; do not apply one blanket rule across all event types.

If using hashes, define canonical serialization so two equivalent JSON representations do not produce different hashes. Never use an arbitrary weak hash to decide whether critical events match.

## 6. Three Layers of Idempotency to Design Separately

**Layer 1 — Transport redelivery:** the same record or event ID arrives multiple times. Guarded by an inbox ledger, event ID, and transactions.

**Layer 2 — Business intent:** two events may have different event IDs yet the same logical command (e.g., reserving the same order). Guarded by unique business keys, state-machine preconditions, idempotency keys, and domain rules.

**Layer 3 — External side effects:** emails, payment providers, webhooks, or broker publishes. A PostgreSQL unique constraint does not prevent double-charging if each retry invokes a payment API. Requires provider-side idempotency keys, outboxes, sagas/reconciliation, or equivalent policies.

```mermaid
flowchart TD
    E["OrderPlaced event"] --> D{"Inbox already received eventId?"}
    D -- "Yes" --> ACK["Do not repeat DB effect; ACK"]
    D -- "No" --> T["PostgreSQL transaction"]
    T --> B{"Order already reserved?"}
    B -- "Yes" --> M["Record event consumed; do not deduct stock again"]
    B -- "No" --> U["Reserve / update stock with constraints"]
    U --> O["Insert outbox event to publish"]
    M --> C["Commit inbox in same transaction"]
    O --> C
    C --> ACK
```

Inside one consumer service, a handler may need both **inbox uniqueness** and **business uniqueness**. A unique event ID protects against redelivery; unique `reservation.order_id` protects against two differently ID'd messages both trying to create one reservation.

## 7. PostgreSQL Inbox / Processed-Message Ledger

A common design stores successfully processed events per consumer name:

```sql
CREATE TABLE processed_messages (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    payload_hash TEXT,
    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX idx_processed_messages_time
    ON processed_messages (processed_at);
```

`consumer_name` identifies the consumer's role, such as `inventory-reservation-v1`. Two different services can process the same `eventId` without blocking one another. If event IDs are only unique **within a tenant**, the composite primary key must include `tenant_id`; however, if `eventId` is contractually guaranteed globally unique, verify the tenant in the ledger and treat an `eventId` reused across tenants as a contract violation.

### 7.1. Inventory Reservation with a Unique Business Key

```sql
CREATE TABLE inventory_stock (
    sku TEXT PRIMARY KEY,
    available BIGINT NOT NULL,
    CONSTRAINT ck_stock_nonnegative CHECK (available >= 0)
);

CREATE TABLE inventory_reservations (
    reservation_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE,
    sku TEXT NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

The constraints serve different purposes:

- `processed_messages(consumer_name,event_id)` prevents reprocessing the **same event**.
- `inventory_reservations.order_id UNIQUE` prevents creating two reservations for the same order if a producer accidentally emits two events with different IDs.
- `inventory_stock.available >= 0` enforces the stock invariant directly in the database.
- `quantity > 0` validates input before deducting stock.
- `inventory_stock.sku PK` identifies the contended row.

If business rules allow multiple reservations per order (for example per line item), replace the unique key with `(order_id, line_id)` or the corresponding natural key. Never copy constraints without checking the domain contract.

## 8. Inbox Processing and Business Logic Must Share One Transaction

Wrong approach:

```text
INSERT processed_messages  -- transaction A commits
UPDATE inventory_stock     -- transaction B fails / rolls back
=> Next retry sees event already processed, skips, reservation is lost.
```

Right approach for side effects **within a single PostgreSQL database**:

```text
BEGIN
  INSERT processed_messages (dedupe gate)
  UPDATE inventory_stock (conditional)
  INSERT inventory_reservations
  INSERT outbox_events (if forwarding downstream)
COMMIT
Only afterward ACK/offset commit per broker/container policy.
```

If any DB step fails before commit, the inbox marker rolls back too, allowing retries to re-execute. If the DB commits while ack fails, redelivery sees the inbox marker and skips repeating the side effect.

### 8.1. SQL Event Claim via `ON CONFLICT DO NOTHING`

```sql
INSERT INTO processed_messages
    (consumer_name, event_id, tenant_id, payload_hash)
VALUES
    ('inventory-reservation-v1', :event_id, :tenant_id, :payload_hash)
ON CONFLICT (consumer_name, event_id)
DO NOTHING
RETURNING event_id;
```

If no row returns, `eventId` already exists in the ledger. Even so, the handler should verify payload/tenant per policy in case event IDs can be misused. `ON CONFLICT DO NOTHING` does not turn other data bugs into valid duplicates.

PostgreSQL unique indexes serialize races between two transactions inserting the same `(consumer_name, event_id)`: one transaction waits for the other to commit/roll back before the conflict outcome is known. Doing `SELECT exists` followed by `INSERT` is a **check-then-act race**, insufficient for concurrent consumers.

## 9. Example Idempotent Service with Spring Transactions and JDBC

Below is an illustrative skeleton for a listener receiving parsed/validated `OrderPlaced`. Using the PostgreSQL schema in section 7, the service can use `JdbcTemplate`:

```java
@Service
public class ReserveInventoryHandler {

    private static final String CONSUMER =
        "inventory-reservation-v1";

    private final JdbcTemplate jdbc;
    private final OutboxRepository outbox;

    public ReserveInventoryHandler(
            JdbcTemplate jdbc,
            OutboxRepository outbox) {
        this.jdbc = jdbc;
        this.outbox = outbox;
    }

    @Transactional
    public void handle(OrderPlaced event) {
        int claimed = jdbc.update(
            """
            INSERT INTO processed_messages
                (consumer_name, event_id, tenant_id)
            VALUES (?, ?, ?)
            ON CONFLICT (consumer_name, event_id)
            DO NOTHING
            """,
            CONSUMER,
            event.eventId(),
            event.tenantId()
        );

        if (claimed == 0) {
            return; // Redelivery: already committed previously.
        }

        int updated = jdbc.update(
            """
            UPDATE inventory_stock
               SET available = available - ?
             WHERE sku = ?
               AND available >= ?
            """,
            event.quantity(),
            event.sku(),
            event.quantity()
        );

        if (updated != 1) {
            throw new InsufficientStockException(event.sku());
        }

        jdbc.update(
            """
            INSERT INTO inventory_reservations
                (reservation_id, order_id, sku, quantity)
            VALUES (?, ?, ?, ?)
            """,
            UUID.randomUUID(),
            event.orderId(),
            event.sku(),
            event.quantity()
        );

        outbox.insertInventoryReserved(event);
    }
}
```

`OrderPlaced`, `OutboxRepository`, and `InsufficientStockException` are assumed domain types that must be defined; the snippet uses Java text blocks and a compatible Spring Framework version. `OutboxRepository` must share the **same transaction/datasource** if outbox commits must be atomic with stock/reservation/inbox. With real data, validate `quantity > 0`, `tenantId`, `eventId`, input schema, and out-of-stock policies before processing.

### 9.1. Why Does the Duplicate Branch Not Deduct Stock?

On the first run, the marker is inserted (affected rows = 1), and business mutations run in the same transaction. On the second run, `ON CONFLICT DO NOTHING` returns affected rows = 0, and the handler exits without deducting stock again. That is idempotency for the **same `eventId`**.

### 9.2. Why Does the Marker Not Hide Business Failures?

If `UPDATE inventory_stock` updates zero rows and the handler throws an unchecked exception, Spring transactions normally roll back the entire transaction, including the newly inserted marker. Redelivery can retry. However, distinguish two conditions: **permanent out-of-stock** may be a business failure that should not retry endlessly; classify poison/permanent failures and record explicit business outcomes (e.g., a rejection event) or DLQ/reconciliation per contract.

### 9.3. Business Duplicates with Different `eventId`s

Two events with different IDs yet the same `orderId` can both enter the handler and each pass its own inbox claim. The unique constraint on `inventory_reservations.order_id` fails one transaction, **and if it fails after deducting stock**, the transaction must roll back so no extra stock is lost. That event must not retry infinitely just because business state already succeeded via another event; decide "already reserved" durably and record events/metrics per domain policy.

Do not merely catch a unique violation and return inside an already-errored PostgreSQL transaction: the transaction may be marked aborted/rollback-only. Better is designing an explicit **business idempotent operation**, checking existing reservations against the exact order payload, inserting atomically, and handling conflicts properly.

## 10. Two Simultaneous Layers of Protection: Event Identity and Business Key

`eventId` answers "have we processed this exact event yet?". `orderId` or `reservationKey` answers "has this business intent already produced its result?". When upstream can emit logical duplicate events with different IDs, the consumer needs both.

### 10.1. Business Reservation as a State Machine

Consider a single order:

```text
NOT_RESERVED
    |
    +-- Reserve(orderId, sku, qty) --> RESERVED
    |
RESERVED
    +-- Duplicate same payload --> RESERVED (no-op)
    +-- Duplicate different payload --> CONFLICT / INVESTIGATE
    +-- Cancel with distinct eventId --> RELEASED
    |
RELEASED
    +-- Repeated cancel --> RELEASED (no-op)
```

Use PostgreSQL `UNIQUE (order_id, line_id)` and business keys, while comparing existing reservation `sku`/`quantity` values. If encountering the same order/line with a different payload, **never silently treat it as a successful duplicate**.

### 10.2. "Read Then Write" Is Not Enough for Concurrency

Anti-pattern:

```java
if (!reservationRepository.existsByOrderId(orderId)) {
    stockRepository.decrease(sku, quantity);
    reservationRepository.save(
        new Reservation(orderId, sku, quantity)
    );
}
```

Two transactions can both read `exists=false` and both deduct stock. Even if a unique constraint blocks the second final insert, if the stock update committed in a separate transaction or error handling fails to roll back properly, side effects corrupt.

**Solution:** rely on unique constraints/atomic upserts, transactions, and conditional domain state transitions. Within one shared database, apply write operations atomically and inspect outcomes; across multiple databases/services, use sagas/outboxes/idempotency at each boundary.

### 10.3. One Way to Structure Business Idempotency

1. Start the handler's transaction.
2. Claim the event ID in the inbox.
3. Check or create the business operation by natural unique key atomically.
4. If the operation already exists, compare payload/semantics and determine no-op vs conflict.
5. Deduct stock only when confirmed this is the first reservation creation.
6. Write the outbox result in the same DB transaction.
7. Commit.
8. Only then allow the broker to record processing progress.

Never treat "returned HTTP 200 or listener did not throw" as sufficient; verify committed data, quantities, and downstream effects.

## 11. Ordering: Duplicates and Out-of-Order Arrivals Are Different Bugs

With Kafka, record order is guaranteed **within a single partition** under producer/broker conditions, not across the entire topic across partitions. To keep events for the same order in a stable sequence, publishers usually use `orderId` as the partition key. Even so, retries, DLQ/replays, external producers, or multiple topics can still produce out-of-order observations.

Example:

```text
OrderPlaced(order-1, aggregateVersion=1)
OrderPaid(order-1, aggregateVersion=2)
OrderCancelled(order-1, aggregateVersion=3)
```

If the consumer already updated state to version 3 and receives version 2 via replay, it must not revert the order back to `PAID`.

### 11.1. Storing the Last Applied Version

```sql
CREATE TABLE order_projection (
    order_id UUID PRIMARY KEY,
    state VARCHAR(32) NOT NULL,
    last_version BIGINT NOT NULL CHECK (last_version >= 0)
);
```

A conditional update:

```sql
UPDATE order_projection
SET state = :new_state,
    last_version = :incoming_version
WHERE order_id = :order_id
  AND last_version = :incoming_version - 1;
```

Getting affected rows = 0 can mean a **duplicate/stale event**, a **gap event**, an **uncreated order**, or a concurrency conflict. Never lump them all together as "already handled":

- Incoming version equals last applied: verify event/payload identity; likely duplicate.
- Incoming version less than last applied: stale event; apply ignore/recheck policy.
- Incoming version greater than last applied + 1: gap; may need to wait/retry or fetch a snapshot.
- Incoming version = last applied + 1: apply if the transition is valid.
- Resource does not exist yet: handle create event or bootstrap per contract.

Deduplicating `eventId` and checking aggregate version solve **two different problems**.

### 11.2. Do Not Rely on Timestamps to Fix Ordering

`occurredAt` written by producers suffers from clock skew, differs across services, and provides no reliable total order. For strict state machines, use versions/sequences issued by the aggregate source of truth or a designed ordering mechanism. Tests should cover stale, gap, duplicate, and concurrent events.

## 12. Spring Kafka Listener: Where Is the Transaction, Where Is the Ack?

With Spring for Apache Kafka, the `@KafkaListener` method is invoked by the container when a record arrives. The container/error handler determines retries, seeks, delivery attempts, and offset commits per configuration. A clean structure:

```java
@Component
public class OrderPlacedListener {

    private final ObjectMapper mapper;
    private final ReserveInventoryHandler handler;

    public OrderPlacedListener(
            ObjectMapper mapper,
            ReserveInventoryHandler handler) {
        this.mapper = mapper;
        this.handler = handler;
    }

    @KafkaListener(
        topics = "orders.placed.v1",
        groupId = "inventory-reservation-v1"
    )
    public void receive(String json) throws Exception {
        OrderPlaced event =
            mapper.readValue(json, OrderPlaced.class);

        handler.handle(event);
        // handler.handle() returns after the Spring DB transaction
        // completes, when invoked through a Spring-managed proxy.
        // Listener returns normally -> container ACKs/commits offset
        // per configured AckMode and error handler.
    }
}
```

Here, `handler` is a Spring bean with a public `@Transactional` method. Creating the handler with `new` or using self-invocation bypasses the transaction proxy and breaks the expected transaction boundary.

**Must be configured explicitly:**

- Consumer `enable.auto.commit=false` when using container-managed offsets per project policy.
- Listener `AckMode.RECORD`, `BATCH`, `MANUAL`, or `MANUAL_IMMEDIATE` depending on desired semantics.
- Error handler retry/backoff/DLT for recoverable exceptions.
- Concurrency and partition assignment; do not assume multiple threads process one partition concurrently.
- Serialization/deserialization failures, as errors can happen **before** invoking the listener.
- If using Kafka transactions, distinguish Kafka transactions from PostgreSQL transactions.

### 12.1. Why Do We Usually Not Commit Offsets Before Business Commits?

If a listener signals success before the DB transaction commits, the container can record progress while side effects are not yet durable; if the process crashes, the operation is lost. Designing a synchronous handler whose DB transaction commits before the listener returns enables safe redelivery.

Still write fault-injection tests at the boundary **after DB commit, before consumer progress commit**, because that window generates duplicates even when the code works properly.

### 12.2. Manual Ack Is Not Magic

Example when manual acknowledgment is required:

```java
@KafkaListener(
    topics = "orders.placed.v1",
    groupId = "inventory-reservation-v1"
)
public void onMessage(
        ConsumerRecord<String, String> record,
        Acknowledgment acknowledgment) throws Exception {

    OrderPlaced event =
        mapper.readValue(record.value(), OrderPlaced.class);

    handler.handle(event);  // DB commits first.
    acknowledgment.acknowledge();
}
```

Only call `acknowledgment.acknowledge()` when the listener container uses a matching manual `AckMode`. Ack in Spring Kafka marks progress/commits per container semantics; it is not identical to a broker confirming a durable side effect in another system. If an exception is thrown before ack, redelivery/retry is governed by the error handler.

### 12.3. RabbitMQ Listeners

With Spring AMQP `@RabbitListener`, you can use container automatic acknowledgment on success/exception or manual `basicAck`/`basicNack` with the channel delivery tag. The business rule remains **DB transaction commits before ACK**; a RabbitMQ delivery tag is not a dedupe key. Reject/requeue/DLQ behavior depends on policy and topology—there is no simplistic 1-to-1 mapping from Kafka offsets to RabbitMQ delivery tags.

## 13. Producer-Side Transactional Outbox

An idempotent consumer is only half the system. If `OrderService` must both commit an order in PostgreSQL and emit `OrderPlaced` to Kafka, lacking an outbox risks dual-write failures:

```text
DB transaction COMMITS order successfully
Kafka publish fails
=> Order exists, yet no event was emitted.
```

Or the reverse:

```text
Kafka publish succeeds
DB transaction rolls back
=> Consumer receives an event for a nonexistent order.
```

A **transactional outbox** writes the order and event row in the same DB transaction; an independent relay reads the outbox and publishes.

```mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant REL as Outbox relay
    participant MQ as Kafka
    participant CON as Inventory consumer
    API->>DB: BEGIN; INSERT order; INSERT outbox
    DB-->>API: COMMIT
    REL->>DB: Fetch unpublished outbox
    REL->>MQ: Publish OrderPlaced(event-42)
    MQ-->>REL: Broker confirmation
    Note over REL: Relay crashes before marking sent
    REL->>MQ: Republish OrderPlaced(event-42)
    MQ->>CON: Deliver both records
    CON->>DB: Inbox + business idempotency
```

### 13.1. Stable Event ID Must Be Stored in the Outbox

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (created_at)
    WHERE published_at IS NULL;
```

An outbox relay can publish the same event multiple times due to crashes/network timeouts. `event_id` must stay unchanged across retries without altering the payload. Setting `published_at` after broker confirmation reduces lost events, yet **does not completely eliminate duplicates** due to the crash window.

### 13.2. Relay Concurrency and `SKIP LOCKED`

When multiple relay workers scan the outbox concurrently, row-locking/claim mechanisms like `FOR UPDATE SKIP LOCKED` in an appropriate transaction avoid publishing the same record concurrently in normal passes. However:

- Do not hold PostgreSQL row locks open across slow network publishes.
- If a claim/lease expires or a worker dies, the record must remain retryable.
- A relay can publish successfully and crash before updating the DB; **the consumer must still be idempotent**.
- Monitor lag and publisher DLQ/retries rather than deleting outbox rows the moment publishing starts.

## 14. External Side Effects Outside the DB Transaction

Suppose a consumer receives `PaymentRequested` and calls a payment provider. If the provider charges successfully yet the response times out, retrying the same message can charge again.

**You cannot simply write:**

```text
BEGIN PostgreSQL
  INSERT processed_messages
  HTTP POST /payments/charge
COMMIT PostgreSQL
```

PostgreSQL rollback does not undo an HTTP charge already executed. Writing the inbox row in the same transaction does not make an external HTTP call atomic.

### 14.1. Safer Design

1. Build a stable provider-side idempotency key per business operation (`paymentId`, `orderId` + operation type).
2. Send the **same** key on every retry of that operation, per provider support.
3. Persist operation intent and status durably.
4. When a request times out with an unknown outcome, query/reconcile with the provider before retrying per contract.
5. Never hold a PostgreSQL transaction open indefinitely while waiting on a remote provider.
6. Implement compensation/sagas for actions that cannot be rolled back.
7. Test against HTTP provider stubs at the contract layer and, where permitted, dedicated provider sandboxes.

### 14.2. "Recorded in Inbox" Does Not Always Mean "External Effect Completed"

If a handler records a processed marker and enqueues the provider call after DB commit, the marker only proves **message receipt was accepted for further processing**, not that the provider finished. Maintain a separate state machine for downstream jobs, retry policies, and idempotency keys. Do not name a marker "processed" ambiguously; separate `inbox_received`, `operation_state`, and `outbox_dispatched`.

## 15. Retries: Classifying Transient, Permanent, and Unknown Outcomes

A good retry policy depends on the **likelihood that retrying changes the outcome**, not merely exception class names.

| Group | Example | Typical Handling |
|---|---|---|
| Transient infrastructure | DB connection timeout, broker briefly unavailable | Bounded retry/backoff per policy |
| Transient concurrency | Lock timeout, serialization failure | Bounded transaction retry with jitter |
| Permanent malformed event | Schema-invalid JSON, missing mandatory fields | DLT/DLQ/quarantine and alert |
| Permanent business rejection | Insufficient stock, invalid order state | Domain rejection/result event or DLQ per contract |
| Unknown outcome | Commit/HTTP response timeout after external effect | Reconcile/idempotency; never blind-retry |
| Code bug | `NullPointerException`/invalid mapping | Stop retry storm; DLQ/alert after budget |
| Prolonged dependency outage | IdP/payment/broker down for minutes | Circuit breaker/backoff; keep event safe |

Never use `catch (Exception ignored)` and return success so the container commits the offset: broken messages can vanish without a failure record. Equally, never retry a malformed payload endlessly, as that creates a poison loop blocking the partition/queue.

### 15.1. Backoff + Jitter + Retry Budget

Example exponential backoff:

\[
d_n = \min(d_{\max}, d_0 \cdot 2^n)
\]

Jitter prevents consumers from retrying in lockstep when a dependency recovers. Beyond delay, enforce **limits on attempts, total duration, or message age**; when budgets expire, move to terminal failure/DLQ with correlation ID and evidence. Never inflate retry counts just to make flaky tests pass; determine root cause and latency budgets.

### 15.2. Multi-Layer Retries Multiply

Producer retries, broker redeliveries, listener error handlers, service-level `@Retryable`, and HTTP-client retries can nest. For example, 3 retries at each layer can produce far more downstream calls than intended.

For non-idempotent side effects, nested retries are a serious hazard. Assign **one retry-owning layer** per dependency; tests should count attempts at the exact boundary, not only outer method invocations.

## 16. Dead-Letter Queue/Topic: Terminal State or Forgotten Graveyard?

A DLQ or Kafka dead-letter topic (DLT) holds messages **that could not be processed under current retry policies**. It is not an automatic "exactly once" solution and must never be treated as a completed business operation.

A DLT record should retain permitted context:

- Original `eventId`/payload or durable pointer to the payload.
- Topic/partition/offset or queue/routing context.
- Consumer name, attempt count, error category/reason.
- Correlation ID and safely scoped tenant context.
- Schema version and failure timestamp.
- Redrive/replay history and resolution status.

Never push unnecessary credentials/PII into DLQs or logs; apply matching access controls, retention, and deletion policies to DLQs.

### 16.1. Replaying from a DLQ Must Preserve Event Identity

An operator fixes the root cause and redrives the event. If the event keeps the same `eventId`:

- If the prior DB transaction rolled back cleanly: inbox has no marker; redrive processes it cleanly for the first time.
- If the DB committed and ack/DLT failed: inbox already holds the marker; redrive is a no-op for business effects.
- If partial external effects occurred: reconcile at the business-operation level, not via inbox alone.
- If the payload is manually "edited": decide versioning/new event ID and audit trail explicitly; never silently alter the meaning of an existing `eventId`.

### 16.2. DLQs Still Require Alerts

A partition/queue can keep flowing while thousands of messages silently drain into a DLQ. If dashboards only check whether the consumer is alive, teams miss lost business functionality. Monitor DLT depth, age, reason distribution, redrive counts, and reconciliation lag.

## 17. Inbox Retention: How Long Do Dedupe Markers Live?

A seven-day TTL on `processed_messages` may suffice when broker retention is two days and policy forbids historical replays. However, if operators can redrive archived events after six months, expired markers allow duplicates to re-execute.

| Data | Retention Policies to Consider |
|---|---|
| Kafka topic | Retention time/size, compacted topic semantics |
| RabbitMQ DLQ | TTL/queue policy and manual requeue |
| Outbox | Relay retry window, audit, archival |
| Inbox | Maximum window over which an `eventId` can reappear |
| Business uniqueness rows | Order/payment/reservation lifecycle |
| External provider idempotency | Provider-supported key retention |
| Archived replay | Backfills or manual reprocessing months/years later |

**No single TTL is safe for every system.** If keeping finite ledgers, maintain stronger business invariants (unique order/payment IDs) or design replay-safe procedures. Before purging old inbox rows, evaluate retention, legal/audit needs, row counts, and index/storage costs.

### 17.1. Inbox Cleanup Is Not "Wipe Everything for Clean Tests"

In isolated tests, tearing down the PostgreSQL container afterward or deleting rows by owned event IDs is sensible. In real environments, purging ledgers compromises duplicate protection for older events. Never run `TRUNCATE processed_messages` on a shared DB to reset tests when other workers or protected data exist.

## 18. Layered Testing: Do Not Turn Every Case into an End-to-End Test

Not every idempotency test needs Kafka, PostgreSQL, and a payment sandbox running together. Choose the layer by risk boundary.

| Layer | Test Harness | Evidence Obtained | Limitations |
|---|---|---|---|
| Unit domain handler | JUnit + fake repository | Business state transitions and duplicate policy | Does not test DB unique constraints/transactions |
| Repository integration | PostgreSQL Testcontainers + `JdbcTemplate`/JPA | Unique constraints, rollback, concurrency | Does not test broker redelivery |
| Listener contract | Kafka/Rabbit test broker + fake handler | Serialization, topic/queue, ack/retry wiring | Does not test DB commits |
| Consumer integration | Broker + PostgreSQL Testcontainers | Event → listener → DB/inbox/outbox | Does not prove external payments |
| Outbox integration | PostgreSQL + broker | Relay retries and stable event ID | Does not prove downstream consumer |
| Provider side-effect contract | HTTP stub + operation ledger | Stable idempotency key, unknown outcomes | Does not replace production payments |
| Deployment smoke | Real broker/schema/config in provisioned env | ACLs, TLS, endpoints, network, topic topology | Does not need every edge case |

**A test covering just two layers can still be highly valuable.** What matters is that test names and reports never equate "invoked the handler twice" with "tested Kafka redelivery after a crash".

### 18.1. Priority Test Cases

1. Same `eventId` processed twice → only one reservation, one outbox effect.
2. New `eventId` with existing `orderId` and identical payload → does not deduct stock again.
3. New `eventId` with existing business key and differing payload → conflict detected.
4. DB rollback while creating reservation → inbox marker rolls back too.
5. DB commits and listener throws before ack → event retries while side effect stays one.
6. Two threads/processes handle the same event concurrently → unique constraint blocks double apply.
7. Malformed payload → classified permanent and routed to DLT/DLQ.
8. Redrive from DLT → preserves event ID and avoids redoing committed effects.
9. Outbox relay emits the same event twice → consumer remains right.
10. Event arrives out of aggregate version order → state does not regress.

## 19. Setting Up Spring Kafka, JUnit, and PostgreSQL Testcontainers

Gradle Kotlin DSL example for a compatible Spring Boot/Spring Kafka/Testcontainers Java stack:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.kafka:spring-kafka")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.kafka:spring-kafka-test")

    // Example coordinates for Testcontainers Java 1.x.
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.testcontainers:kafka")

    testImplementation("org.awaitility:awaitility")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Testcontainers Kafka coordinates, `KafkaContainer` classes, Docker images, and Spring Kafka APIs can change across major versions. The examples below follow common **Testcontainers Java 1.x** conventions; do not mix with Testcontainers 2.x without checking dependency BOMs and package names. For RabbitMQ, use the Testcontainers RabbitMQ module and Spring AMQP—never use `KafkaContainer` to mock RabbitMQ acknowledgments.

### 19.1. Listener Configuration Without Ambiguous Auto-Commit

Test configuration matching a synchronous listener committing offsets only upon success:

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
      auto-offset-reset: earliest
      group-id: inventory-reservation-v1
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
    listener:
      ack-mode: record
```

This example uses string JSON payloads; projects may use Avro/Protobuf/JSON deserializers and an error-handling deserializer. `auto-offset-reset=earliest` **only applies when the group has no valid offset**; it does not automatically ensure every test rereads old records. On a shared broker, enforce group/topic ownership; on a dedicated disposable container, a fixed group may be acceptable for **one isolated integration suite**.

### 19.2. Who Owns the Topic and Consumer Group?

For a Kafka container dedicated to a single test class, declare the topic:

```java
@TestConfiguration(proxyBeanMethods = false)
class KafkaItTopics {
    @Bean
    NewTopic orderPlacedTopic() {
        return TopicBuilder
            .name("orders.placed.v1")
            .partitions(1)
            .replicas(1)
            .build();
    }
}
```

This configuration requires matching versions of Spring Kafka admin/producer/consumer beans. A single-partition topic suffices for many duplicate cases, though not for testing multi-partition distribution/concurrency scaling. On shared Kafka brokers, never share fixed topic/group names across multiple workers unless you **intend** them to share.

## 20. Testcontainers: Using Real Broker and Real DB

JUnit/Spring integration test skeleton:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.KafkaContainer;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(classes = CheckoutApplication.class)
class KafkaDuplicatePostgresIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("inventory_it");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse(
                "confluentinc/cp-kafka:7.6.1"
            )
        );

    @DynamicPropertySource
    static void connections(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }

    @Autowired
    KafkaTemplate<String, String> publisher;

    @Autowired
    JdbcTemplate jdbc;

    @Autowired
    ObjectMapper json;

    @Autowired
    ListenerAttemptProbe probe;

    // Specific test methods in the following sections.
}
```

**Mandatory assumptions:** `CheckoutApplication` provides the listener, handler, migrations, `KafkaAdmin`/topic, and required beans; `ListenerAttemptProbe` is a test-only diagnostic hook designed in the next section. Do not copy this snippet as a standalone file expecting domain classes/fixtures to materialize automatically.

If Kafka/Testcontainers images are unavailable or CI lacks a container runtime, tests must clearly report an infrastructure problem; never swap `KafkaContainer` for a mock and still label the results broker integration.

### 20.1. Readiness Is a Condition, Not a Sleep

A "running" broker container does not mean the consumer has been assigned partitions. Tests emitting records before the consumer is ready may still work with `earliest`, yet timing and group state can make failures hard to diagnose. When exact coordination is needed, wait for consumer assignment/actuator/test listener hooks or matching Spring Kafka test utilities with a finite deadline.

Never use `Thread.sleep(1000)` hoping the consumer joined the group. Tests must distinguish "event not yet received" from "received and failed to process".

### 20.2. Spring TestContext Cache and Container Lifecycle

JUnit `static @Container` fields typically live for the test class scope; Spring may cache `ApplicationContext` across classes. A cached `DataSource` or Kafka client still pointing to a stopped container's mapped ports will break subsequent tests in the suite.

Choose one strategy intentionally:

- Containers live long enough for every context using them.
- Contexts close/are not reused after containers stop.
- Classes with differing dynamic connections use separate contexts.
- Destructive/fault-injection tests use test-owned containers rather than resetting shared brokers.

`@DirtiesContext` only affects context lifecycle; it does not delete messages published to a shared broker or rows committed in PostgreSQL.

## 21. Integration Testing Duplicate Publishing: Waiting for Both Deliveries

An easily false-green test:

```java
publisher.send(topic, key, eventJson);
publisher.send(topic, key, eventJson);

await().untilAsserted(() ->
    assertThat(reservationCount(orderId)).isEqualTo(1L)
);
```

If the consumer has only processed the first record when the assertion runs, count is 1 even though the second record has not been read yet. The test passes without checking deduplication.

You need an **observable completion marker** for both deliveries before asserting business state.

### 21.1. Test-Only Probe Inside the Listener

Illustrative helper:

```java
final class ListenerAttemptProbe {

    private final ConcurrentMap<UUID, AtomicInteger> completed =
        new ConcurrentHashMap<>();

    void afterSuccessfulHandle(UUID eventId) {
        completed.computeIfAbsent(
            eventId, id -> new AtomicInteger()
        ).incrementAndGet();
    }

    int completedCount(UUID eventId) {
        AtomicInteger count = completed.get(eventId);
        return count == null ? 0 : count.get();
    }

    void clear(UUID eventId) {
        completed.remove(eventId);
    }
}
```

Requires imports `UUID`, `ConcurrentHashMap`, `ConcurrentMap`, `AtomicInteger`. In test configuration, supply this probe to the **exact listener under test**, e.g., via a `ListenerProgressHook` interface with a no-op production implementation. Never attach a second `@KafkaListener` in the same group just to count messages: that extra listener can **steal records** from the primary listener and alter test behavior.

The listener invokes `probe.afterSuccessfulHandle(event.eventId())` **after** `handler.handle(event)` returns and the handler transaction commits; keep the probe lightweight and non-failing. The probe counts **deliveries that completed the handler**, without asserting the Kafka consumer offset was committed by the broker.

### 21.2. Sending the Same Event Twice and Asserting Side Effects

Example placed inside the class from section 20:

```java
@Test
void duplicateEventOnlyReservesStockOnce()
        throws Exception {

    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    UUID tenantId = UUID.randomUUID();
    String sku = "it-" + UUID.randomUUID();

    jdbc.update(
        "INSERT INTO inventory_stock(sku, available) "
            + "VALUES (?, ?)",
        sku, 10L
    );

    OrderPlaced event = new OrderPlaced(
        eventId, orderId, tenantId, sku, 2L
    );

    String payload = json.writeValueAsString(event);

    // Both broker records carry the exact same logical eventId.
    publisher.send(
        "orders.placed.v1",
        orderId.toString(),
        payload
    ).get(10, TimeUnit.SECONDS);

    publisher.send(
        "orders.placed.v1",
        orderId.toString(),
        payload
    ).get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(20))
        .untilAsserted(() ->
            assertThat(probe.completedCount(eventId))
                .isGreaterThanOrEqualTo(2)
        );

    Long stock = jdbc.queryForObject(
        "SELECT available FROM inventory_stock "
            + "WHERE sku = ?",
        Long.class,
        sku
    );

    Long reservations = jdbc.queryForObject(
        "SELECT COUNT(*) FROM inventory_reservations "
            + "WHERE order_id = ?",
        Long.class,
        orderId
    );

    Long processed = jdbc.queryForObject(
        "SELECT COUNT(*) FROM processed_messages "
            + "WHERE consumer_name = ? AND event_id = ?",
        Long.class,
        "inventory-reservation-v1",
        eventId
    );

    assertThat(stock).isEqualTo(8L);
    assertThat(reservations).isEqualTo(1L);
    assertThat(processed).isEqualTo(1L);
}
```

This is a **skeleton requiring real fixtures/beans**. `OrderPlaced` must match the listener's Java record/class and JSON deserializer; the topic must exist before publishing; and `ListenerAttemptProbe` must be injected into the listener and managed across the test lifecycle. With `ReserveInventoryHandler` from section 9, one event succeeds in creating the reservation and deducting stock, while the second returns immediately on inbox conflict.

**This test checks two publishes with the same `eventId`** and verifies the listener processed both; it **does not yet fully reproduce** broker redelivery of the *exact same Kafka record due to an uncommitted offset*. A dedicated fault-injection test is needed for that boundary.

### 21.3. Post-Test Cleanup Without Breaking Other Workers

When using **per-class dedicated** Kafka/PostgreSQL containers, tearing down containers after the class suffices. When sharing a database, clean up only rows matching test-owned `orderId`, `eventId`, `sku`, and tenant IDs in proper FK order. Never run `TRUNCATE inventory_stock`, `DELETE FROM processed_messages` across the whole table, or alter shared consumer group offsets.

## 22. Fault Injection: Committed Successfully, Yet Listener Fails Before Ack

To test the exact failure window causing redelivery, place a **test-only hook** inside the listener right after the business transaction completes, before the listener returns normally.

```java
@KafkaListener(
    topics = "orders.placed.v1",
    groupId = "inventory-reservation-v1"
)
public void onOrderPlaced(String json) throws Exception {
    OrderPlaced event =
        mapper.readValue(json, OrderPlaced.class);

    handler.handle(event); // DB transaction already completed.

    faultHook.maybeFailOnceAfterCommit(event.eventId());

    probe.afterSuccessfulHandle(event.eventId());
}
```

In production, `faultHook` is a no-op; in tests, it throws an exception **once for a targeted `eventId`**. The Spring Kafka listener error handler configured with matching retry/seek redelivers the record and runs `handler.handle` again. On the second run, the inbox marker blocks repeated DB changes; the listener completes and offsets advance.

### 22.1. Deterministic Scenario

1. Seed stock fixture = 10, event E quantity = 2.
2. Configure fault hook for event E: fail once **after handler commit**.
3. Publish E once to Kafka.
4. Wait with a timeout for the hook to record 2 listener attempts and at least 1 final success.
5. Assert stock = 8, reservation count = 1, inbox count = 1.
6. Assert outbox `InventoryReserved` count = 1 if the handler emits events.
7. Verify the listener is not stuck/retrying infinitely and Kafka offset advanced per policy.
8. Clean up test hooks/counters by `eventId` so other tests are unaffected.

**Never perform fault injection by shutting down a CI-wide shared Kafka/DB.** When real process crashes/rebalances must be tested, use test-owned containers/processes and verify state after restart. This hook tests the listener retry path right at the boundary, while real process crashes require heavier infrastructure.

### 22.2. Testing the Error Handler Itself

In Spring Kafka, a `DefaultErrorHandler` can be configured with backoff and a dead-letter recoverer, though APIs and semantics vary by version. Test explicitly:

- How many attempts occur before the recoverer/DLT handles it.
- How offsets/records behave if recoverer publishing fails.
- Whether transient exceptions are retried.
- Whether permanent/deserialization failures route properly to the DLT.
- Whether non-retryable exceptions are declared properly.
- Whether the listener thread blocks too long or stalls other records.

Never observe only "the test stopped failing" and assume DLT policy is right; read the DLT via an independent consumer or error-handler diagnostic hook, verifying original `eventId`/error headers and attempt count.

## 23. Concurrency Test: Two Handlers Processing the Same Event

A broker group normally assigns a Kafka partition to one consumer in the group at a time, yet crashes/rebalances/retries and different delivery paths still require testing concurrent processing. Test **application service + PostgreSQL** directly to exercise unique constraints across two concurrent transactions.

Test skeleton:

```java
@Test
void concurrentInvocationsHaveOneDatabaseEffect()
        throws Exception {

    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    String sku = "it-" + UUID.randomUUID();

    seedCommittedStock(sku, 10L);

    OrderPlaced event = new OrderPlaced(
        eventId,
        orderId,
        UUID.randomUUID(),
        sku,
        2L
    );

    ExecutorService executor =
        Executors.newFixedThreadPool(2);

    CountDownLatch start = new CountDownLatch(1);

    try {
        Future<?> first = executor.submit(() -> {
            start.await();
            handler.handle(event);
            return null;
        });

        Future<?> second = executor.submit(() -> {
            start.await();
            handler.handle(event);
            return null;
        });

        start.countDown();

        first.get(10, TimeUnit.SECONDS);
        second.get(10, TimeUnit.SECONDS);

        assertCommittedStock(sku, 8L);
        assertReservationCount(orderId, 1L);
        assertInboxCount(eventId, 1L);
    } finally {
        executor.shutdownNow();
    }
}
```

Assumes seed/assert helpers and `handler` is a **Spring-managed bean proxied with `@Transactional`**; the test method itself does not wrap an uncommitted transaction. Each thread acquires its own transaction/connection from the pool, the database has sufficient connections, and `start.await()` inside `Callable` allows checked exceptions to propagate. Never instantiate `new ReserveInventoryHandler(...)` and expect transaction annotations to work.

Key point: PostgreSQL unique constraints block two inserts of the same inbox key and business effect within the same transaction. If one invocation waits on a lock past timeout, the test should fail and examine retry policy rather than fixing with arbitrary sleeps.

### 23.1. Testing Two Different Event IDs with the Same Business Intent

Create E1 and E2 with the same `orderId` and `sku`/`quantity` but different `eventId`s. Business expectation may be one reservation, stock deducted once, and both events recorded per policy.

**With the minimal handler in section 9, this test catches a bug**: the second event passes the inbox claim and fails trying to insert a duplicate reservation unique key after already updating stock, rolling back the transaction and potentially triggering unnecessary retries. Improve the handler around the business key rather than merely loosening retries.

One design approach:

```sql
INSERT INTO inventory_reservations
    (reservation_id, order_id, sku, quantity)
VALUES
    (:reservation_id, :order_id, :sku, :quantity)
ON CONFLICT (order_id) DO NOTHING;
```

In the same transaction, if affected rows = 1, deduct stock conditionally and write outbox; if affected rows = 0, read the existing reservation and **compare payloads**. Matching payload → no-op, commit inbox marker; conflicting payload → log integrity incident/route to DLT per policy rather than silently treating it as success. If stock update fails after insert, roll back both the new reservation and the inbox row. Exact details depend on tenant scope, line items, and data model; the domain state machine is the authority.

### 23.2. Do Not Use Time-Based Assertions to Simulate Races

Two calls can execute sequentially and still test sequential duplicates; to force contention at a precise point, use barriers/test hooks before insert or DB advisory locks/test synchronization **inside a dedicated database container**, with a finite timeout. Never try to induce a race with `Thread.sleep(20)` and treat a green result as concurrency proof.

## 24. A Complete Failure Matrix for Consumers

Testing duplicates solely by invoking the handler twice misses real retry paths. Model at least these failure points:

| Failure Point | Possible Database State | Broker Progress | Key Verification |
|---|---|---|---|
| Before parse/deserialization | Unchanged | Record may retry/DLT | Permanent parse error per policy |
| After parse, before inbox insert | Unchanged | Unacked | Retry processes for the first time |
| After inbox insert, before business update | Uncommitted | Unacked | Inbox rolls back if handler errors |
| After stock update, before reservation insert | Uncommitted if same TX | Unacked | Stock rolls back with transaction |
| After reservation insert, before outbox insert | Uncommitted | Unacked | Reservation rolls back |
| After DB commit, before listener returns | Both inbox/effect committed | Unacked | Redelivery is a no-op |
| After listener returns, before durable offset | Committed | Durable progress unclear | Redelivery remains safe |
| Producer publishes and loses ack | Broker may have stored | Publisher retries | Stable `eventId` + consumer dedup |
| Outbox relay publishes and crashes | Event already on broker | Outbox not marked published | Relay resends with same `eventId` |
| Replay days later | Inbox may have expired retention | New/old record offset | Business uniqueness/retention policy |
| External provider timeout | Side effect may have occurred | Listener may retry | Provider idempotency + reconciliation |
| DLQ publish fails | Main message not safely recovered | Depends on handler | Do not commit/ack before durable terminal state |

### 24.1. Intentionally Testing Marker Rollback

Create `OrderPlaced` with `quantity` exceeding available stock so `handler.handle` throws inside the transaction:

1. Seed stock = 1, event quantity = 2.
2. Call handler/service via Spring proxy.
3. Assert the right domain exception.
4. Query `processed_messages` after rollback: **0 rows** for that event.
5. Query stock: still 1.
6. Query reservations/outbox: no effects violating the contract.
7. If "out of stock" is a permanent business rule, verify the listener routes rejection/DLT/result per policy rather than retrying forever.

This tests DB atomicity; it does not require Kafka unless testing broker error handling.

### 24.2. Testing Malformed Messages at the Right Layer

If Kafka's `value-deserializer` throws before the listener method is called, a `try/catch` inside `@KafkaListener` cannot catch it. Configure an error-handling deserializer, recoverer, or producer/DLT policy compatible with your Spring Kafka version.

When intentionally sending schema-invalid bytes:

- Assert the business listener method **did not** write a reservation.
- Assert broker retry/DLT behavior per configuration.
- Assert original record/correlation context is preserved when routed to DLT.
- Ensure poison records do not stall the entire partition indefinitely.
- Never treat an exception at consumer startup as a message failure without evidence.

### 24.3. Out-of-Order Tests

Emit `OrderPaid(v3)`, `OrderPlaced(v1)`, or replay `OrderCancelled(v4)` in explicit sequences. Assert the projection never regresses in version and gap-detection/retry policies behave explicitly. When testing Kafka order-specific guarantees, send records with the same partition key on a topic with appropriate partition configuration; never infer cross-partition ordering.

## 25. Observing Idempotency Instead of Only Counting Exceptions

A consumer can treat duplicates as **normal operational paths** under at-least-once delivery, rather than severe errors every time. However, a sudden spike in duplicate rate can signal publisher crash/retry storms or broken offset commits.

### 25.1. Useful Metrics

| Metric | Meaning | Grouping Suggestion |
|---|---|---|
| `messages_received_total` | Records/deliveries entering consumer | By topic/consumer group |
| `messages_processed_total` | Newly committed business effects | By event type/outcome |
| `messages_duplicate_total` | Inbox conflict + matching payload | By consumer, event type |
| `messages_conflict_total` | Same ID/key with conflicting payload | Data integrity alerts |
| `handler_retries_total` | Retry attempts | By exception category |
| `messages_dead_lettered_total` | Records sent to DLT/DLQ | By reason |
| `consumer_lag` | Records awaiting processing | By group/partition |
| `outbox_oldest_pending_age` | Oldest unpublished event | By publisher |
| `inbox_marker_insert_latency` | Latency writing dedupe marker | By database |
| `process_to_ack_latency` | Window from commit to ack/progress | By listener/broker |
| `reconciliation_pending_total` | External unknown outcomes | By provider/operation |

Never attach raw `eventId`, `orderId`, or user IDs to **metric labels** due to unbounded cardinality; put correlation IDs in structured logs/traces with proper retention and redaction.

### 25.2. Logging a Processing Pass

A log line should include `eventId`/hash, `consumerName`, event type/`schemaVersion`, correlation ID, processing outcome (`NEW`, `DUPLICATE`, `CONFLICT`, `RETRY`, `DLT`), attempt number, transaction outcome, and error category. Never dump raw access tokens, payment credentials, or full payloads containing PII to logs.

In CI, log topic/partition/offset and consumer group to investigate redelivery. However, offset is **not** a global event identity; never use it to filter duplicates from outbox republishes.

## 26. Fixtures and Data Isolation for Parallel CI

Broker + DB integration tests touch state longer-lived than a single method:

- Kafka topics, group offsets, retained records.
- PostgreSQL stock, reservation, inbox, and outbox rows.
- Background listeners/publishers/retry tasks.
- Test probe counters and fault-injection flags.
- External HTTP stub/email/payment requests.
- Spring context caches and container connection endpoints.

One strongly isolated setup gives **each test class/suite its own PostgreSQL/Kafka containers**, with unique `eventId`, `orderId`, `tenantId`, and `sku` per test invocation. When multiple tests intentionally share containers, use dedicated topics/groups or correlation filtering so they do not consume another scenario's messages.

### 26.1. Distinguishing Topic/Group vs Business Fixtures

| Resource | Ownership to Define | Cleanup |
|---|---|---|
| Event ID | Per logical event; kept identical across retries | Ledger/outbox by event ID |
| Business order ID | Per test scenario; preserved across duplicate attempts | Reservation/order rows |
| SKU fixture | Dedicated if test mutates stock | Stock row + reservations |
| Kafka topic | Per test class/run on shared brokers | Conditional topic delete or container teardown |
| Kafka consumer group | Per service/test scope; never changed between retries | Group offsets per topology |
| PostgreSQL database | Test class/run/container | Destroy DB/container or delete owned rows |
| Fault hook/probe | Per `eventId`/test invocation | Reset marker after terminal outcome |
| DLT events | By correlation/event ID | Ownership-aware DLT retention/cleanup |
| Outbox relay | Test-owned process/consumer | Stop before teardown |
| Spring context | Tied to live container connections | Close per lifecycle |

### 26.2. Do Not Use Fixed Kafka Topic Names on Shared Brokers

If four CI workers share one Kafka broker with topic `orders.placed.v1` and group `inventory-reservation-v1`, they can split partitions and process another worker's records. No test can guarantee it receives the record it just published. Choose:

- Dedicated test-owned brokers/containers.
- Test-owned topics and groups; application wiring must bind those exact properties.
- Or a suite specifically testing **multiple consumers in one group splitting partitions** with clear fixture ownership/rebalance handling.

Prefixing event IDs alone without separating shared consumer groups/topics may help DB filtering, yet listeners will still read foreign events and create non-test side effects; design safe routing/filtering rather than treating UUIDs as a silver bullet.

### 26.3. Cleanup Must Happen After Listeners/Relays Stop

A test can run `DELETE FROM inventory_reservations` before the Kafka listener finishes; milliseconds later, the listener writes the row back. Proper order:

1. Await the terminal/offset state or test hook required by the contract.
2. Stop/disable test-owned listeners, relays, and background jobs.
3. Clean up PostgreSQL rows by owned IDs, respecting FKs/transactions.
4. Clean up topics/groups or destroy test-owned brokers/containers.
5. Reset metrics/probes/fault flags per invocation.
6. Verify no other worker's data was deleted.

`@Transactional` on a JUnit test method does not roll back independent transactions committed by listeners on another thread; `@DirtiesContext` does not erase Kafka records or committed PostgreSQL rows.

### 26.4. No Test Order Dependencies

No test should require "create topic test" to run before "process event test", unless deliberately constructing a stateful suite managed as one scenario. Instead of relying on `@TestMethodOrder` to hide dependencies, use deterministic setup, test-owned resources, and safe cleanup even when assertions fail.

## 27. Anti-Patterns That Cause False Greens or Production Bugs

| Anti-Pattern | Risk | Replace With |
|---|---|---|
| Send message once and assert `count=1` | Never tests duplicates | Send/deliver twice, verify completion |
| Assert DB `count=1` immediately after second publish | Second record may not be processed yet | Probe/terminal progress + bounded wait |
| Dedupe by offset/`deliveryTag` | Scoped only to transport/channel/group | Stable event ID + consumer scope |
| Dedupe by correlation ID | One trace spans many events | Event ID for inbox; separate business keys |
| Generate new `eventId` on outbox retry | Consumer fails to recognize duplicate | Keep ID from outbox row |
| `SELECT exists` then `INSERT` | Race between two consumers | DB unique constraint + atomic write |
| Commit inbox marker before business update | Business failure loses message | Inbox + effect in same transaction |
| Ack before DB commit | Crash can lose effects | DB commit before ack |
| Save inbox marker, call payment, assume atomic | External call outside DB TX | Provider idempotency/reconciliation |
| Guard only `eventId` | Two event IDs for same logical order deduct stock twice | Unique business key + state machine |
| Ignore duplicate with differing payload | Hides data corruption | Hash/semantic comparison, conflict alerts |
| Assume Kafka EOS covers PostgreSQL | No default DB+Kafka atomic transaction | Inbox/outbox/DB constraints |
| Retry every exception infinitely | Poison loop, lag | Error classification, budgets, DLT |
| Swallow exceptions and return success | Broker marks processed despite DB failure | Throw/recover safely |
| DLT publish fails yet offset commits | Can lose records | Test durable handoff/recoverer failures |
| Replay events with arbitrary new IDs | Creates new side effects | Preserve identity or versioned correction events |
| Inbox TTL shorter than replay window | Old events treated as "new" | Retention/business uniqueness plan |
| Use `Thread.sleep` to wait for consumer | Flaky under scheduling differences | Bounded Awaitility/assignment/probes |
| Shared topic/group without ownership | CI workers compete for partitions/records | Test-owned brokers/topics/groups |
| `TRUNCATE` all fixture tables | Wipes other workers' data | Cleanup by test-owned IDs |
| Use mock Kafka to claim broker ack works | Misses offsets/rebalances/transport | Kafka Testcontainers |
| Use H2 to test PostgreSQL unique/locking | Different engine semantics | PostgreSQL Testcontainers |
| Only assert listener returns without throwing | Does not prove committed effects | Independent DB/inbox/outbox queries |
| Send different event IDs in "same-event redelivery" test | Tests a different case | Separate same-ID vs same-business-intent tests |
| Untested out-of-order events | Projection can regress state | Aggregate version/state checks |
| Skip stopping consumer/relay before cleanup | Writer recreates data after cleanup | Lifecycle coordination |

## 28. Hands-On Exercise: Checkout Emits `OrderPlaced` Twice

**Scenario:** Order API writes `purchase_orders` and `outbox_events` in PostgreSQL. Outbox relay sends `OrderPlaced` to Kafka. Inventory consumer deducts `inventory_stock.available`, inserts `inventory_reservations`, and writes `InventoryReserved` to a new outbox. CI runs two Kafka/PostgreSQL test groups in parallel.

### 28.1. Data Objectives

```text
Given:
  Order O, tenant T, SKU S created specifically for this test.
  Inventory stock(S) = 10.
  Event E = OrderPlaced(eventId=E, orderId=O, sku=S, qty=2).
  Inbox has no entry for (inventory-reservation-v1, E).

When:
  Publish E twice through Kafka or induce redelivery
  after DB commit before offset progress.

Then:
  stock(S) = 8 (not 6).
  Only one inventory_reservation for O.
  Only one inbox marker for (consumer, E).
  Only one matching downstream business outbox event.
  Listener completes both duplicate paths and broker advances safely.
  No state from any other scenario is modified.
```

### 28.2. Progressive Exercises

**Task 1 — `eventId` duplicate:** send E with identical ID/payload twice; verify probe sees 2 and committed side effects equal 1.

**Task 2 — Logical duplicate:** create E2 with a new `eventId` yet the same `orderId`/`sku`/`quantity`; implement business-level duplicate no-op and verify stock does not drop further.

**Task 3 — Conflicting duplicate:** create E3 with the same `orderId` yet a different quantity; ensure the reservation is not overwritten, stock is not deducted, and conflict diagnostics/DLT fire per policy.

**Task 4 — DB rollback:** block stock update via insufficient stock or constraint error; verify inbox marker, reservation, and outbox all roll back.

**Task 5 — Crash window:** insert a test hook throwing once after handler DB commit; configure listener retries; verify final outcome still has only one effect.

**Task 6 — Race:** have two independent transactions/threads invoke the handler with the same E, synchronize start via barrier, and verify unique constraints handle it properly.

**Task 7 — Outbox relay:** simulate relay publishing E and failing before marking sent; republish E and verify the consumer remains idempotent.

**Task 8 — Poison event:** send schema-invalid JSON or negative quantity; verify retry budget, DLT headers, and absence of reservations.

**Task 9 — Aged replay:** resend E after a simulated retention window; analyze whether business uniqueness still protects if inbox cleanup deleted old markers.

**Task 10 — Event ordering:** send order events v1, v3, then v2; verify the projection does not apply v2 after v3 unless permitted by policy.

### 28.3. Acceptance Matrix

| ID | Input | Expected DB Effect | Expected Listener/Broker Behavior |
|---|---|---|---|
| M01 | E once | One reservation | Success/ack |
| M02 | Same ID E twice | One reservation | Two safe deliveries |
| M03 | Same ID E, different payload | Rejects contract-violating mutation | Conflict/DLT/alert |
| M04 | Different ID E2, same business key | Does not deduct stock twice | No-op or business conflict per policy |
| M05 | SQL failure before commit | No marker/effect | Retry or permanent handling |
| M06 | Failure after DB commit, before ack | One marker/effect | Redelivery no-op |
| M07 | Two consumers process E concurrently | One marker/effect | One winner, one no-op |
| M08 | Outbox duplicate publish | One downstream effect | Stable `eventId` |
| M09 | Malformed JSON | No reservation | Appropriate DLT |
| M10 | DLT publish failure | Does not silently drop record | Proper recoverer/offset policy |
| M11 | Uncertain Redis/payment external call | No double-charge | Reconciliation/provider key |
| M12 | Out-of-order aggregate events | No wrong state/version | Gap/stale policy |
| M13 | Parallel CI groups | Each scenario touches only its own data | Zero cross-worker collisions |

## 29. Self-Assessment Questions

1. Why can a successful DB commit with an uncommitted Kafka offset cause an event to be redelivered?
2. Is "at-least-once" a broker design flaw? Why or why not?
3. Does Kafka exactly-once semantics automatically protect PostgreSQL side effects?
4. Are RabbitMQ delivery tags and Kafka offsets suitable as business dedup keys?
5. Why does `correlationId` not replace `eventId`?
6. What protection beyond the inbox do two events with different IDs yet the same `orderId` require?
7. Why must the processed marker be in the **same DB transaction** as the business effect?
8. In PostgreSQL, can `SELECT exists` followed by `INSERT` protect against two concurrent handlers?
9. When `ON CONFLICT DO NOTHING` returns 0, is it guaranteed the payload is valid and identical to the first one?
10. Why shouldn't `quantity <= 0` be retried infinitely?
11. If a payment API times out after charging, what must be checked before retrying?
12. Why can a relay send the same outbox event twice even after awaiting Kafka broker confirmation?
13. How does the Kafka partition key affect ordering of events for the same order?
14. If `aggregateVersion=2` arrives after state version 3, what should the handler do?
15. Why can a test that publishes twice and only waits for row count = 1 pass falsely?
16. Which boundary does a listener fault hook after DB commit help test?
17. Why doesn't test-level `@Transactional` clean up transactions committed on the Kafka listener thread?
18. When should you use a test-owned Kafka container instead of a shared topic/group?
19. If inbox markers are kept only 7 days while manual replays can happen after 90 days, what is the risk?
20. How do you distinguish a normal duplicate event from a duplicate with a conflicting payload?
21. Why does DLT not mean the business operation finished?
22. Which operational failure might a sudden spike in `duplicate_total` indicate?
23. How must deserialization errors occurring before the listener be tested?
24. Can an email/payment action outside PostgreSQL be protected solely by a single inbox transaction?
25. Why must cleanup wait for consumers/relays to stop before deleting fixtures?

## 30. Checklist Before Running Stably in CI

- [ ] Defined a stable `eventId` preserved by producers across retries/outbox republishes.
- [ ] Distinguished message redelivery, producer duplicates, and logical duplicate commands.
- [ ] Consumer inbox key includes the right consumer namespace; does not block other consumers.
- [ ] Business unique keys/constraints exist when multiple event IDs can represent the same operation.
- [ ] Same `eventId` with differing payloads is detected rather than silently ignored.
- [ ] Inbox claim and side effects share the **same database transaction** when targeting the same DB.
- [ ] Transaction failures roll back both the marker and business changes.
- [ ] ACK/consumer offset progression happens only after committing side effects per policy.
- [ ] Spring listener transaction proxies, ack modes, and error handlers are configured explicitly.
- [ ] Kafka/RabbitMQ semantics are not conflated; offsets/delivery tags are never used as event IDs.
- [ ] Retry policies classify transient/permanent errors with backoff/jitter/budgets.
- [ ] Poison events and deserialization failures have tested DLT/DLQ/alert paths.
- [ ] DLT recoverer failures do not silently lose records.
- [ ] Replays/redrives keep original event IDs or emit audited correction events.
- [ ] Inbox retention matches broker/outbox/manual replay windows.
- [ ] Kafka EOS is never misconstrued as atomic with PostgreSQL/external providers.
- [ ] Outbox relays keep stable `eventId` and have retry/publish-confirmation handling.
- [ ] External payments/emails/webhooks use matching provider idempotency/reconciliation.
- [ ] Event ordering/aggregate versions are defined when projections depend on order.
- [ ] Duplicate tests await **both deliveries completing** before asserting.
- [ ] Fault injection exists after DB commit before broker progress, not merely sending two records.
- [ ] Concurrency tests exercise real PostgreSQL unique constraints/transactions.
- [ ] Negative tests verify committed DB state, inbox/outbox, and stock remain accurate.
- [ ] Brokers, DBs, topics, groups, IDs, and fault hooks have clear ownership/lifecycles.
- [ ] No shared test data or full-table `TRUNCATE` across concurrent workers.
- [ ] No reliance on `Thread.sleep`; every async await uses a finite timeout.
- [ ] Spring TestContext cache never points to stopped containers.
- [ ] Metrics separate NEW/DUPLICATE/CONFLICT/RETRY/DLT without high-cardinality labels.
- [ ] No secrets/PII written to event logs/DLTs lacking retention policies.
- [ ] Suites run standalone, together, repeatedly, and in parallel without order dependencies.
- [ ] Reports state accurately whether tests covered handlers, DB, broker ack/offset, outbox, or external providers.

## Conclusion

**Redelivered messages are something to design for, not an anomaly occurring only when brokers break.** When producers time out, outbox relays restart, Kafka consumers rebalance, or RabbitMQ messages requeue, the same logical event can pass through a handler multiple times. "Exactly once" inside one broker domain does not automatically protect databases, payments, or external side effects.

The core of an idempotent consumer is **stable event identity + unique constraints + inbox markers sharing a transaction with business effects + business-key protection + ACKs at the right boundary**. Paired with a transactional outbox, bounded retries, DLT/reconciliation, aggregate ordering, and post-commit observability, these mechanisms turn duplicates into predictable outcomes.

In integration tests, use **JUnit, Spring TestContext, Kafka/RabbitMQ, and PostgreSQL Testcontainers** to emit the same event repeatedly, inject faults right in the window between commit and ack, test concurrent processing, and read back committed database state. When fixtures, consumer groups, topics, and containers have dedicated ownership per scenario/CI worker, your suite catches real double-effect bugs without introducing random cross-test flakiness.
