# Transactional Outbox for Synchronizing Data Changes and Send Intent

In applications integrating RabbitMQ with **Spring AMQP**, a single business operation often needs to do two things: **write changes to a database** and **send a message notifying others of that change** via `RabbitTemplate`. For example, when creating an order, a service saves the order to PostgreSQL and publishes an `OrderPlaced` event to a RabbitMQ exchange for the billing or invoicing service to process.

These two operations use **two independent resources**: the database and RabbitMQ. If you merely place them side by side in a Java method, a failure between the two steps can leave data and messages out of sync. **Transactional outbox** solves this by persisting both the **business data** and the **event send intent** inside **the same database transaction**. A separate process, called a **message relay**, reads committed intents and publishes them to the broker.

This lesson belongs to the **End-to-End Reliability** chapter of the **SPRING_AMQP** module. We combine `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms/returns, ACK/NACK, retries, dead-lettering, and system observability to build an asynchronous processing pipeline that recovers from failures.

## 1. The Dual-Write Problem: Why Writing to DB Then Sending to RabbitMQ Is Not Enough

Suppose creating an order consists of two statements:

```java
orderRepository.save(order);                    // Write to database
rabbitTemplate.convertAndSend(
        "orders.events", "orders.placed", event); // Send to RabbitMQ
```

When the system runs normally, both succeed. Yet a reliable application must handle the following cases:

| Order | Failure | Consequence |
|---|---|---|
| Write DB then send to broker | DB commits, app crashes before publish | Order exists, but no event was ever emitted |
| Send to broker then write DB | Broker accepts message, DB rolls back | Consumer receives an order that was never committed |
| Send to broker inside DB `@Transactional` | Broker receives message, then DB transaction rolls back | Broker does not automatically cancel the accepted message |
| DB commits then publish via `AFTER_COMMIT` callback | Process crashes during callback or RabbitMQ temporarily disconnects | Callback may never send the message |
| Publish succeeds before confirm arrives | Connection drops before confirm reaches application | Application does not know whether the broker received it |

Putting `@Transactional` on a service **does not automatically create an atomic transaction across JDBC and RabbitMQ**. Even with `channelTransacted=true` and Spring's AMQP–DB transaction synchronization, there is still a gap where one resource commits while the other fails; it is not a distributed XA/2PC guarantee.

Nor should you rely solely on `@TransactionalEventListener(phase = AFTER_COMMIT)` to guarantee delivery: the callback may run after commit, yet the event was never recorded in durable storage for another process to pick up if the process stops.

**Practical requirement:** if the order-creation transaction **committed**, the system must retain the intent to emit the event so it can be sent later, even if RabbitMQ or the application temporarily fails. If the transaction **rolled back**, the corresponding send intent must also roll back.

## 2. How the Transactional Outbox Works

### 2.1. Two phases with one atomic boundary

```text
               REQUEST: place order
                        |
                        v
                OrderService.place(...)
                        |
               BEGIN DB TRANSACTION
                        |
              +---------+-----------+
              |                     |
              v                     v
       INSERT/UPDATE orders    INSERT outbox_events
              |                     |
              +----------+----------+
                         |
                    COMMIT DB
                         |
         +---------------+------------------+
         |                                  |
         v                                  v
   Order is saved                  Send intent is durably saved
                                            |
                              [message relay / polling / CDC]
                                            |
                                   RabbitTemplate.publish
                                            |
                                     RabbitMQ exchange
                                            |
                                         binding
                                            |
                                       target queue
                                            |
                                     @RabbitListener
```

**Phase A — business transaction:** one transaction on **the same database** writes the business mutation and one or more outbox rows. When the transaction commits, both appear together. When it rolls back, neither appears.

**Phase B — message relay:** the relay only reads committed outbox rows, publishes via `RabbitTemplate`, and uses publisher confirms/returns to evaluate each send. If delivery is uncertain, the relay keeps/retries **the same event ID**.

What distinguishes this from a "shared DB + RabbitMQ transaction" is that **there is no need to commit two resources simultaneously**. The sole atomic boundary is the database transaction, while publishing operates with **at-least-once** semantics when the relay, broker, and consumer are properly configured.

### 2.2. Outbox stores send intent, not "fully processed" status

An outbox row describes **what happened in the domain** and **where to publish it**, for example:

```json
{
  "eventId": "edcc4b0f-6c43-4301-9357-6b795751ea29",
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "aggregateId": "4831a64d-74b8-4eeb-b7c1-11f883535fcf",
  "aggregateVersion": 1,
  "occurredAt": "2026-01-12T08:30:00Z",
  "data": {
    "orderId": "4831a64d-74b8-4eeb-b7c1-11f883535fcf",
    "amountCents": 250000
  }
}
```

Each field plays a distinct role:

- `eventId`: **immutable** identifier of the event, used for consumer deduplication and correlation with publisher confirms.
- `aggregateId` and `aggregateVersion`: identifier and version of the domain data, supporting ordering checks when multiple events belong to one aggregate.
- `eventType` and `schemaVersion`: contract for recipients; needs versioning as payloads evolve.
- `exchangeName` and `routingKey` (in the outbox row): determines the RabbitMQ exchange/routing key used when the relay publishes.
- `status`, `attempts`, `availableAt`: operational state of the **relay**, not the downstream processing status of `@RabbitListener`.

**Do not change the event ID on each retry.** Generating a new event ID after an uncertain publish prevents the receiving side from recognizing two messages as the same event.

### 2.3. Guarantees and limitations

| Property | What outbox provides | Conditions / limitations |
|---|---|---|
| Atomicity between DB change and send intent | **Yes** | Both written in **the same local DB transaction** |
| Can resume publishing after process crash | **Possible** | Outbox row persists, relay restarts, and alerts exist for stalls |
| Broker receives only one copy | **No** | Failure between publish and marking `SENT` can create duplicates |
| Consumer processes business logic exactly once | **Not automatically** | Consumer must implement idempotency/deduplication |
| System-wide strict ordering | **Not automatically** | Parallel polling, retries, and multiple consumers can reorder |
| Publish success means consumer processed it | **No** | Publisher confirm only reflects broker acceptance |
| Never lose events permanently | **Only when properly operated** | Requires retries, durability, observability, alerts, and permanent-failure handling |

This is an **eventual consistency** architecture: source data commits immediately, while downstream systems may observe the event later. The business contract must accept this latency.

## 3. Database Design: Domain Table and Outbox Table

This example uses **PostgreSQL**; the SQL statements below rely on PostgreSQL features (`jsonb`, `timestamptz`, `FOR UPDATE SKIP LOCKED`, `RETURNING`). For MySQL or other databases, translate syntax and check locking semantics.

### 3.1. Illustrative DDL

```sql
CREATE TABLE orders (
    id           uuid PRIMARY KEY,
    amount_cents bigint NOT NULL CHECK (amount_cents > 0),
    state        varchar(30) NOT NULL,
    version      bigint NOT NULL DEFAULT 1,
    created_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    id                uuid PRIMARY KEY,
    aggregate_type    varchar(100) NOT NULL,
    aggregate_id      uuid NOT NULL,
    aggregate_version bigint NOT NULL,
    event_type        varchar(150) NOT NULL,
    schema_version    integer NOT NULL,
    exchange_name     varchar(255) NOT NULL,
    routing_key       varchar(255) NOT NULL,
    payload           jsonb NOT NULL,

    status            varchar(20) NOT NULL DEFAULT 'NEW',
    attempts          integer NOT NULL DEFAULT 0,
    available_at      timestamptz NOT NULL DEFAULT now(),
    locked_by         varchar(120),
    leased_until      timestamptz,
    published_at      timestamptz,
    last_error        text,
    created_at        timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT outbox_status_check CHECK (
      status IN ('NEW', 'IN_FLIGHT', 'RETRY', 'SENT', 'FAILED')
    )
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (available_at, created_at, id)
    WHERE status IN ('NEW', 'RETRY');

CREATE INDEX idx_outbox_expired_lease
    ON outbox_events (leased_until, id)
    WHERE status = 'IN_FLIGHT';
```

**Why use a durable outbox table?** After DB commit, an abrupt application shutdown cannot erase the send intent. Another relay can resume from this table. Conversely, an event held only in an in-memory queue or `@Async` task risks being lost when the process crashes.

**Why store the payload at transaction time?** The event describes state associated with the committed transaction. If the relay only stores an order ID and re-reads the database minutes later, the order data may have already changed; the emitted payload would no longer represent the original event. At minimum, store a version and a consistent snapshot reconstruction mechanism.

### 3.2. Outbox row lifecycle

```text
                   created in DB transaction
                              |
                              v
                            NEW
                              |
                relay claims + acquires lease
                              |
                              v
                          IN_FLIGHT
                         /         \
            confirm + routing OK   error/timeout/uncertain
                    |                     |
                    v                     v
                   SENT                 RETRY
                                          |
                              backoff/availableAt elapsed
                                          |
                                          +--> IN_FLIGHT
                                          |
                                 retry threshold exceeded
                                          v
                                        FAILED
```

- `NEW`: domain data and send intent committed.
- `IN_FLIGHT`: one relay instance holds a **bounded lease** to publish.
- `SENT`: broker confirmed and no returned message occurred under the routing-check policy; **does not** mean the consumer finished processing.
- `RETRY`: needs to be retried after backoff.
- `FAILED`: threshold exceeded / awaiting intervention; retain record and alert, never silently delete.

If the relay dies while `IN_FLIGHT`, another instance must be able to **reclaim expired leases**. Leases only limit concurrent workers from publishing the same row under normal conditions; they cannot completely eliminate duplicates during long pauses or disconnects.

## 4. Writing Domain Changes and Outbox in the Same Spring Transaction

### 4.1. Service code using a PostgreSQL transaction

The example below uses `JdbcTemplate` for both `orders` and `outbox_events`, sharing the same `DataSource` and transaction manager. Java 17+ enables `record` and text blocks. The payload uses JSON to avoid Java serialization coupling at the consumer.

```java
public record OrderPlaced(
        UUID eventId,
        String eventType,
        int schemaVersion,
        UUID orderId,
        long amountCents,
        Instant occurredAt) {
}
```

```java
@Service
public class OrderService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderService(JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional(transactionManager = "transactionManager")
    public UUID placeOrder(long amountCents) {
        if (amountCents <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }

        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();
        OrderPlaced event = new OrderPlaced(
                eventId,
                "OrderPlaced",
                1,
                orderId,
                amountCents,
                Instant.now());

        String json = serialize(event);

        jdbc.update(
                "INSERT INTO orders (id, amount_cents, state) "
                        + "VALUES (?, ?, 'PLACED')",
                orderId,
                amountCents);

        jdbc.update("""
                INSERT INTO outbox_events (
                    id, aggregate_type, aggregate_id,
                    aggregate_version, event_type, schema_version,
                    exchange_name, routing_key, payload
                )
                VALUES (?, 'Order', ?, 1, 'OrderPlaced', 1,
                        'orders.events', 'orders.placed',
                        CAST(? AS jsonb))
                """,
                eventId,
                orderId,
                json);

        return orderId;
    }

    private String serialize(Object value) {
        try {
            return mapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Failed to serialize payload", ex);
        }
    }
}
```

Key imports: `java.util.UUID`, `java.time.Instant`, `com.fasterxml.jackson.databind.ObjectMapper`, `com.fasterxml.jackson.core.JsonProcessingException`, `org.springframework.jdbc.core.JdbcTemplate`, `org.springframework.stereotype.Service`, `org.springframework.transaction.annotation.Transactional`.

**Non-negotiable requirement:** `INSERT orders` and `INSERT outbox_events` must use **the same `DataSource` and same DB transaction**. If the outbox repository uses a different datasource/transaction, or executes on a new thread via `@Async`, you break the pattern's atomicity condition.

`@Transactional` works via Spring proxy: invoke `placeOrder` from another Spring bean, not via `this.placeOrder()` inside the same class when expecting transaction advice. In Spring Boot apps with multiple transaction managers, explicitly specify the manager controlling the source DB.

### 4.2. Outcomes on success and failure

| Stop point | `orders` table | `outbox_events` table | Broker |
|---|---|---|---|
| Code throws exception before commit | Rolled back | Rolled back | Not published |
| DB commit succeeds | Has order | Has `NEW` | May not have message yet |
| DB commits, RabbitMQ temporarily down | Has order | `NEW`/`RETRY` retained | Not received yet; relay retries |
| Broker receives, relay dies before `SENT` | Has order | May remain `IN_FLIGHT` | Has message; next attempt may resend |
| Send finishes, row marked `SENT` | Has order | `SENT` | Broker confirmed publish/routing per policy |

The send step **is not inside `placeOrder`**. This keeps database transactions short and removes the direct dependency of order writes on broker availability at commit time. However, the business must define SLAs for dispatch latency and procedures for outbox backlogs.

## 5. RabbitMQ Routing for Outbox Events

The relay sends to the `orders.events` exchange with routing key `orders.placed`. The receiving service defines the `billing.order-placed` queue and its binding:

```java
@Configuration
public class OrderEventTopology {

    @Bean
    Declarables orderEventsDeclarables() {
        DirectExchange orders =
                new DirectExchange("orders.events", true, false);
        Queue billing = QueueBuilder
                .durable("billing.order-placed")
                .build();

        return new Declarables(
                orders,
                billing,
                BindingBuilder.bind(billing)
                        .to(orders)
                        .with("orders.placed"));
    }
}
```

Classes belong to `org.springframework.amqp.core` and `org.springframework.context.annotation`. In real systems, topology can be managed via RabbitMQ policies, IaC, or queue-owning services; align declaration permissions, exchange names, exchange types, and bindings.

**Three layers to distinguish:**

1. **Exchange exists**: publishing to a nonexistent exchange can cause the broker to close the channel.
2. **Binding to an appropriate queue exists**: an exchange can accept a message with no target queue bound to it.
3. **Durable queue/message**: durable queues and persistent messages are critical to reduce loss across broker restarts; also depends on queue type and cluster settings.

Never treat a normal return from `convertAndSend` as proof that the message entered the target queue.

## 6. Message Relay: Claim, Publish, Confirm, and Complete

Two relay styles are common:

- **Polling publisher:** a service periodically queries the outbox table, claims new rows, and publishes to RabbitMQ. Easy to build with Spring `@Scheduled`, though contention and query load must be controlled.
- **Transaction-log tailing / CDC:** tools like Debezium read DB change logs and emit events to an intermediary. Well-suited for large-scale systems, though connectors, offsets, and downstream pipelines require operations. CDC can still emit duplicates on restart.

The remainder demonstrates a **polling publisher** because it is direct and built straight onto Spring AMQP.

### 6.1. Claiming multiple rows without holding a DB transaction while waiting on the broker

With two relay instances, they must not read all `NEW` rows and publish them simultaneously. PostgreSQL supports `FOR UPDATE SKIP LOCKED` to **claim in batches** in one short statement:

```sql
WITH candidates AS (
    SELECT id
    FROM outbox_events
    WHERE
        (status IN ('NEW', 'RETRY') AND available_at <= now())
        OR (status = 'IN_FLIGHT' AND leased_until < now())
    ORDER BY created_at, id
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events o
SET status = 'IN_FLIGHT',
    locked_by = :worker_id,
    leased_until = now() + interval '60 seconds',
    attempts = o.attempts + 1
FROM candidates c
WHERE o.id = c.id
RETURNING o.*;
```

This is **PostgreSQL SQL with named parameters** (for instance via `NamedParameterJdbcTemplate`), not runnable directly until `:batch_size` and `:worker_id` are bound. The statement commits **before publishing to RabbitMQ**. The relay retains the returned rows along with the new `attempts`, `locked_by`, and lease expiration.

Why not open a DB transaction, lock rows, and keep the transaction open until publisher confirms arrive? Because a RabbitMQ outage can prolong wait times, forcing the DB to hold connections and row locks and impacting business transactions. The lease mechanism separates DB claiming from slow network I/O.

**Expired leases** enable row recovery when a worker loses connectivity. The lease duration should exceed the time needed to process one batch under the worker's strategy, or else use lease renewal. If a worker runs slower than the lease, two workers may publish the same event; duplicates must still be handled at the consumer.

### 6.2. Configuring publisher confirms and returns in Spring Boot

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

- **Publisher confirm:** the broker sends ACK/NACK for the publish; use `CorrelationData` to correlate with the outbox event ID.
- **Publisher return with `mandatory=true`:** the broker returns messages **that cannot be routed to any queue**. Publisher ACK can still happen for an unroutable message, because confirm ACK does not imply routing succeeded.
- If the exchange does not exist, the broker can close the channel; handle this error and alert on topology issues instead of retrying aggressively without limit.
- `publisher-confirm-type: correlated` and `publisher-returns: true` must be configured on the connection factory actually used by `RabbitTemplate`. Do not mix AMQP transactions and confirm mode on the same channel.

For appropriate message durability, publish persistent messages to durable queues (and configure the right queue type). Publisher confirms do not replace durability policies and do not report whether a consumer finished business processing.

### 6.3. Publisher reusing the same eventId on every attempt

The following example uses **Spring AMQP 3.x/4.x** with `CorrelationData.getFuture()` and `getReturn()`. The outbox payload is the JSON string persisted in the DB:

```java
public record OutboxEvent(
        UUID id,
        String eventType,
        int schemaVersion,
        String exchangeName,
        String routingKey,
        String payloadJson,
        int attempts) {
}
```

```java
@Service
public class OutboxRabbitPublisher {

    private final RabbitTemplate rabbitTemplate;

    public OutboxRabbitPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public void publishAndAwait(OutboxEvent event) throws Exception {
        String eventId = event.id().toString();
        CorrelationData correlation = new CorrelationData(eventId);

        rabbitTemplate.convertAndSend(
                event.exchangeName(),
                event.routingKey(),
                event.payloadJson(),
                message -> {
                    MessageProperties p = message.getMessageProperties();
                    p.setMessageId(eventId);
                    p.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                    p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                    p.setHeader("eventType", event.eventType());
                    p.setHeader("schemaVersion", event.schemaVersion());
                    return message;
                },
                correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Broker NACK: " + confirm.getReason());
        }

        if (correlation.getReturn() != null) {
            throw new IllegalStateException(
                    "Unroutable: " + correlation.getReturn().getReplyText());
        }
    }
}
```

Key imports: `java.util.UUID`, `java.util.concurrent.TimeUnit`, `org.springframework.amqp.core.MessageProperties`, `org.springframework.amqp.core.MessageDeliveryMode`, `org.springframework.amqp.rabbit.connection.CorrelationData`, `org.springframework.amqp.rabbit.core.RabbitTemplate`, `org.springframework.stereotype.Service`.

When publisher confirms + returns work properly, Spring AMQP attaches the returned message to `CorrelationData` **before** the confirm future completes with ACK. In some older API versions, the accessor name for the returned message differs; verify against your application's version before copying. Keep return callbacks short and non-blocking since return/confirm ordering is time-bounded in Spring AMQP.

`publishAndAwait` only finishes successfully when **confirm ACK is received and there is no return**. It does not imply the consumer processed successfully. On timeout, NACK, exception, or unroutable result, **do not mark `SENT`**.

**A timeout does not prove the broker never received the message.** Retries must reuse the same `eventId`. This intentionally accepts duplicate publishes to avoid losing send intent.

### 6.4. Marking SENT or RETRY with lease ownership condition

After receiving the confirm, the relay updates state in **another short DB transaction**:

```sql
UPDATE outbox_events
SET status = 'SENT',
    published_at = now(),
    locked_by = NULL,
    leased_until = NULL,
    last_error = NULL
WHERE id = :event_id
  AND status = 'IN_FLIGHT'
  AND locked_by = :worker_id
  AND attempts = :attempt;
```

If the update affects **0 rows**, the worker lost ownership or the row was reclaimed; it must not overwrite the new worker's state. `attempts` acts as a fencing version token for the claim.

On publish failure, instead of deleting the row, the relay transitions it to `RETRY`:

```sql
UPDATE outbox_events
SET status = 'RETRY',
    available_at = :next_attempt_at,
    locked_by = NULL,
    leased_until = NULL,
    last_error = :sanitized_error
WHERE id = :event_id
  AND status = 'IN_FLIGHT'
  AND locked_by = :worker_id
  AND attempts = :attempt;
```

`next_attempt_at` is computed using bounded exponential backoff with jitter, e.g., 1s, 2s, 4s up to 5 minutes; cap the retry count and alert `FAILED` if errors persist. Never write sensitive payloads or full stack traces into `last_error`.

### 6.5. Relay skeleton for Spring Scheduling

```java
@Component
public class OutboxRelay {

    private final OutboxClaimRepository claims;
    private final OutboxStateRepository states;
    private final OutboxRabbitPublisher publisher;
    private final String workerId = UUID.randomUUID().toString();

    public OutboxRelay(
            OutboxClaimRepository claims,
            OutboxStateRepository states,
            OutboxRabbitPublisher publisher) {
        this.claims = claims;
        this.states = states;
        this.publisher = publisher;
    }

    @Scheduled(fixedDelay = 1000)
    public void publishPending() {
        // claimBatch executes the SQL in section 6.1 with a short commit.
        for (OutboxEvent event : claims.claimBatch(workerId, 20)) {
            try {
                publisher.publishAndAwait(event);
                states.markSent(
                        event.id(), workerId, event.attempts());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                states.scheduleRetry(
                        event.id(), workerId, event.attempts(), ex);
                return;
            } catch (Exception ex) {
                states.scheduleRetry(
                        event.id(), workerId, event.attempts(), ex);
            }
        }
    }
}
```

This is a **coordination skeleton**: `OutboxClaimRepository` and `OutboxStateRepository` are application classes to implement with `NamedParameterJdbcTemplate`, using the SQL in sections 6.1 and 6.4 along with your chosen backoff/`FAILED` policy. Enable `@EnableScheduling` in your Spring configuration. For full production readiness, add handling when **DB state updates fail**, check affected row counts, and alert when the relay fails to process batches.

**Implementation rule:** never hold a DB transaction across `publishAndAwait`. `claimBatch` commits before publishing; `markSent`/`scheduleRetry` run separate DB updates. When scheduling concurrently, cap concurrency, handle expired leases, and prevent unbounded backlogs.

## 7. Why Does the Outbox Still Produce Duplicates?

Trace one relay sending `E-101`:

```text
Relay                         RabbitMQ                      PostgreSQL
  |                              |                              |
  | --- publish E-101 ---------> |                              |
  | <--- publisher ACK --------- |                              |
  |                              |                              |
  X  process crash               |                              |
                                 |                outbox E-101 still IN_FLIGHT
                                 |                              |
                   ... lease expires ...                        |
  |                              |                              |
  | --- publish E-101 ---------> |  <--- relay retries -------- |
  | <--- publisher ACK --------- |                              |
  |                              |                              |
  | ---------------------------- mark SENT -------------------> |
```

The broker received **the same event twice**. There is no way to combine a local DB transaction + publisher confirm to make "broker received" and "DB wrote `SENT`" into one atomic step.

Therefore, the standard model accepts:

- **At-least-once publication/delivery:** retry uncertain publishes, allowing duplicates.
- **Stable event ID:** the same event always carries the same ID across all publish attempts.
- **Idempotent consumer:** receiving duplicate events never triggers the business side effect a second time.
- **Ordering contract:** when strict ordering is required, handle it explicitly; an outbox alone does not guarantee it.

Calling transactional outbox **exactly-once messaging** without explicitly stating its boundaries is misleading. You can achieve **once-only side effects in a single database** via consumer unique constraints and transactions, yet you cannot automatically guarantee every external operation (email, HTTP, payment) runs only once.

## 8. Idempotent Consumer with @RabbitListener

Example: the `billing.order-placed` consumer must create a billing/invoice record from `OrderPlaced`. When the broker redelivers or the relay republishes, the consumer must apply the DB side effect only once per `eventId`.

### 8.1. Processed events tracking table

```sql
CREATE TABLE processed_events (
    consumer_name varchar(100) NOT NULL,
    event_id      uuid NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_records (
    order_id      uuid PRIMARY KEY,
    amount_cents  bigint NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now()
);
```

The `processed_events` table must reside in **the same database transaction** as the consumer's `billing_records` mutation. If you only write to a cache or record the processed marker after the business transaction commits, the consumer still has a gap and can apply the side effect twice.

### 8.2. Consumer and transactional service code

```java
@Component
public class BillingListener {

    private final ObjectMapper mapper;
    private final BillingService billing;

    public BillingListener(ObjectMapper mapper, BillingService billing) {
        this.mapper = mapper;
        this.billing = billing;
    }

    @RabbitListener(queues = "billing.order-placed")
    public void onMessage(Message message) throws JsonProcessingException {
        OrderPlaced event = mapper.readValue(
                message.getBody(), OrderPlaced.class);
        billing.applyOnce(event);
    }
}

@Service
public class BillingService {

    private final JdbcTemplate jdbc;

    public BillingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(OrderPlaced event) {
        int inserted = jdbc.update("""
            INSERT INTO processed_events (consumer_name, event_id)
            VALUES ('billing', ?)
            ON CONFLICT DO NOTHING
            """, event.eventId());

        if (inserted == 0) {
            return; // Duplicate: already applied previously.
        }

        jdbc.update("""
            INSERT INTO billing_records (order_id, amount_cents)
            VALUES (?, ?)
            """, event.orderId(), event.amountCents());
    }
}
```

Key imports: `org.springframework.amqp.core.Message`, `org.springframework.amqp.rabbit.annotation.RabbitListener`, `com.fasterxml.jackson.databind.ObjectMapper`, `com.fasterxml.jackson.core.JsonProcessingException`, `org.springframework.jdbc.core.JdbcTemplate`, `org.springframework.transaction.annotation.Transactional`, `org.springframework.stereotype.Component`, `org.springframework.stereotype.Service`.

With `AcknowledgeMode.AUTO`, the listener only returns normally **after** the Spring-proxied call to `BillingService.applyOnce` has committed the DB transaction. On DB write failure, the exception propagates to the listener/container to apply appropriate requeue/retry/DLQ handling.

If the DB commits and the consumer ACK is lost, the broker can redeliver the same message. The unique key `(consumer_name, event_id)` ensures the retry does not create another `billing_records` row. If the DB transaction rolls back, both `processed_events` and `billing_records` roll back, allowing retries to process it.

This handles duplicates for **side effects within the same DB**. For payment API calls, sending emails, or writing to another system, add downstream idempotency keys, a consumer-side outbox, or a dedicated workflow. Furthermore, if two different event types share the same order ID, the consumer must key on `eventType`/version rather than `orderId` alone.

### 8.3. Consumer retries and dead-lettering

Payload conversion errors, unfixable business errors, and transient database errors must be handled differently:

| Error | Suggested handling |
|---|---|
| Database temporarily disconnected | Retry with backoff/cap; if needed, delay queue or DLQ |
| Incompatible payload schema | Reject without requeue, route to DLQ and alert; fix serializer/schema |
| Event ID already processed | Return normally, ACK message; skip side effect |
| Event arrives with out-of-order version | Track version, defer/buffer or handle via state machine |
| Consumer crashes after DB commit but before ACK | Allow redelivery; unique event ID skips re-execution |

In RabbitMQ, the DLX must be configured on the source queue with an appropriate binding; simply NACKing with `requeue=false` on a queue without a DLX does not guarantee the message lands in a DLQ.

**Outbox `SENT` only means the publish was confirmed by the broker.** If the receiving listener fails and the message lands in a DLQ, the end-to-end business process is still incomplete. You must monitor both the outbox and consumer/DLQ.

## 9. Ordering, Scaling, CDC, and Architectural Decisions

### 9.1. Outbox does not automatically preserve strict ordering

This sequence can occur:

1. Order `O-9` emits `OrderPlaced` version 1 and `OrderPaid` version 2.
2. Relay A claims version 1, times out, and schedules retry.
3. Relay B claims version 2 and publishes it immediately.
4. The consumer sees version 2 **before** version 1.

Even `ORDER BY created_at` in a polling query cannot guarantee strict ordering when multiple relays, multiple channels, broker routing/redeliveries, or multiple consumers run concurrently.

If business rules require per-aggregate ordering, you need at least:

- Assign a monotonically increasing `aggregateVersion` inside the same transaction that updates the aggregate.
- Enforce **not publishing a newer version past an unfinished older version** for the same aggregate (e.g., locking/partitioning per aggregate), or buffer/reject out-of-order versions at the consumer.
- Control ordering across multiple queues, consumers, prefetch/concurrency, and retries; messages going through a DLQ and replayed later can arrive out of order.
- Scope the contract: "per aggregate" is usually far more practical than "globally across all system events."

If strict global ordering is unnecessary, favor idempotency and event versions to avoid needless complexity.

### 9.2. Choosing polling vs. CDC

| Criterion | Polling publisher | CDC / transaction log tailing |
|---|---|---|
| Data source | Queries `outbox_events` table | Reads DB commit log/binlog |
| Initial implementation | Simple with Spring `@Scheduled` | Requires connectors, pipeline, and offset management |
| Latency | Depends on poll interval and batch size | Can be lower when pipeline runs smoothly |
| DB load | Repeated queries and claim locks can consume resources | Mostly log-reading/CDC and pipeline overhead |
| Scaling multiple relays | Requires leases/`SKIP LOCKED` | Requires partition/offset and relay management |
| Duplicates | Still occur | Still occur, especially on restart/replay |
| When to choose | Small/medium apps needing simple control | High-throughput systems with mature CDC operations |

CDC does not eliminate the need to insert the outbox row **in the same transaction** as the domain change. It only changes how committed send intents are read and forwarded after commit.

### 9.3. Choosing payload and schema

Two common message styles:

- **Event notification:** sends only `eventId`, `aggregateId`, and version; consumers query details elsewhere. Simple, but creates external network/DB state dependencies.
- **Event-carried state:** includes a snapshot of fields the consumer needs at the moment of change. Reduces back-queries, though requires schema versioning and sensitive-data governance.

With Spring AMQP, JSON with an explicit `schemaVersion`, event ID in payload, and AMQP `messageId` header is common. Avoid relying on Java serialization across independently deployed services.

**Never store secrets, card data, tokens, or redundant personal data in the outbox.** Outbox rows outlive requests and may be copied across observability/backup systems. Define retention and deletion policies per business and compliance needs.

## 10. Observability and Operating a Reliable Outbox

### 10.1. Minimum metrics

| Metric | Meaning / alert |
|---|---|
| `outbox_pending_count` | Count of unsent `NEW`/`RETRY` rows; sustained growth indicates slow relay or broker failure |
| `outbox_oldest_pending_age_seconds` | Lag from DB commit to publish; reflects event dispatch SLA |
| `outbox_in_flight_expired` | Count of expired leases; spikes point to crashed workers or overly short timeouts |
| `outbox_publish_attempts` | Attempt counts; spikes indicate connection, confirm, or routing failures |
| `outbox_confirm_nack_total` and `outbox_return_total` | Broker confirm rejections and unroutable messages |
| `outbox_failed_count` | Rows requiring manual intervention; always alert if non-zero on critical flows |
| `consumer_duplicate_total` | Duplicate events; investigate if spiking abnormally |
| `rabbitmq_queue_ready`, `rabbitmq_unacked`, `dlq_depth` | Queued, unacked, and dead-lettered messages |
| `event_end_to_end_latency` | From `occurredAt` to consumer side-effect commit |

Include `eventId`, `aggregateId`, and trace IDs in structured logs and appropriate metrics, avoiding high-cardinality labels like event ID on metrics. Logging `eventId` lets you trace an event across **domain commit → outbox row → publish attempt → broker confirm → consumer → DB commit**.

### 10.2. Incident recovery procedures

- **RabbitMQ goes down:** the DB keeps accepting business transactions unless overloaded; `NEW`/`RETRY` outbox rows accumulate. Bound backlogs and resume retries with backoff once the broker recovers.
- **Relay restarts:** reclaim `IN_FLIGHT` rows whose leases expired; keep the original event ID for deduplication.
- **Wrong routing key or missing binding:** publisher returns report `NO_ROUTE` (with `mandatory`); fix topology before reprocessing.
- **Consumer keeps failing:** monitor DLQ and fix root cause. DLQ replays must preserve IDs and verify business effects before resending.
- **Outbox grows too fast:** review worker count, batch size, DB speed, RabbitMQ, prefetch, and consumer throughput. Prune `SENT` rows per retention policy; never delete `NEW`/`RETRY`/`FAILED` rows just to "free disk."
- **Reprocessing failed rows:** use an audited operational tool to move `FAILED` back to `RETRY`, keeping the original event ID and avoiding re-running events already cancelled at the business level.

For stable relay operation, design **backpressure**: when the broker slows down, do not allow unbounded outstanding publishes or hold thousands of DB connections. Batch publishes and handle confirms asynchronously when higher throughput is needed; per-event `getFuture().get` here was chosen to keep semantics easy to inspect.

## 11. End-to-End Hands-On Lab

Use PostgreSQL, RabbitMQ, and two Spring Boot services (Order and Billing) or one demo app with separate schemas/DBs per bounded context. Producer and consumer domain DBs can differ; **each service must guarantee its own local transaction**.

### Step 1 — Successful creation

Invoke `OrderService.placeOrder(250000)`. Verify:

1. `orders` contains the order in state `PLACED`.
2. `outbox_events` contains a `NEW` row with `eventId`, `aggregateId`, and JSON payload.
3. The relay claims, publishes, receives ACK with no return, and transitions the row to `SENT`.
4. Queue `billing.order-placed` receives the event; `@RabbitListener` invokes `BillingService.applyOnce`; `billing_records` contains exactly one record for the order.

### Step 2 — Test DB transaction rollback

Inside `placeOrder`, deliberately throw `IllegalStateException` **after inserting the outbox row but before the method returns**. Neither `orders` nor `outbox_events` should contain a record from this attempt, leaving nothing for the relay to publish.

### Step 3 — Broker disconnects

Stop RabbitMQ after the DB commits successfully, before the relay publishes. Observe the `NEW` or `RETRY` row remaining in place. Restart the broker and verify the relay publishes automatically after backoff. Measure event latency and attempt counts.

### Step 4 — Publisher ACK before updating SENT

Inject a failure in `markSent` or stop the relay right after receiving the confirm. Let the lease expire and run the relay again. RabbitMQ may receive two copies with the same `eventId`; the consumer inserts `processed_events` only once and does not create two `billing_records`.

### Step 5 — Unroutable message

In the test environment, use a routing key with no binding. With `mandatory=true` and publisher returns enabled, the relay must detect the returned message and keep the row for retry/investigation; **do not** mark `SENT` solely because of publisher confirm ACK.

### Step 6 — Consumer failure

Have `BillingService.applyOnce` throw an exception before DB commit. Verify `processed_events` also rolls back and the message retries per configuration. After fixing the error, reprocessing the same `eventId` succeeds. With bounded retries configured, verify the message moves to the DLQ after attempts are exhausted.

### Step 7 — Ordering check

Create two events with the same `aggregateId` having `aggregateVersion` 1 and 2. Deliberately delay sending version 1. Observe how your current application handles out-of-order arrival and decide whether to block version 2 or use buffering/reconciliation at the consumer.

**Passing criteria:** when the DB rolls back, no event is committed; when the DB commits while the broker is down, the send intent survives for retry; when publishes duplicate, consumer DB effects do not duplicate; when routing or consumer fails, the system surfaces the cause and provides a recovery path.

## 12. Misconceptions to Avoid

| Misconception | Accurate understanding |
|---|---|
| "Having `@Transactional` means DB and RabbitMQ commit together." | `@Transactional` only manages resources of the selected transaction manager; outbox achieves atomicity using **one DB transaction**. |
| "Publishing in `AFTER_COMMIT` guarantees no lost events." | Callbacks can still fail to run on process crash; a durable outbox row is the source for retries. |
| "`RabbitTemplate.convertAndSend` not throwing means it entered the queue." | Publisher confirms and checks for returns/mandatory are needed when routing must be verified. |
| "Confirm ACK means the consumer processed it." | Confirm reflects the broker; consumer processing is a separate stage with its own ACK/NACK. |
| "Outbox guarantees end-to-end exactly-once." | The relay can publish duplicates; consumers require idempotency. |
| "Once outbox is `SENT`, it can be deleted immediately." | Keep retention/audit policies and remember downstream may not have finished processing yet. |
| "`SKIP LOCKED` guarantees events stay in order." | It prevents row contention; it does not preserve ordering across multiple workers and retries. |
| "Retries must generate a new event ID." | You must **keep the same event ID** so consumers detect duplicates. |
| "A durable queue alone is enough." | You also need persistent messages, confirms, routing, consumer ACKs, DLQs, and broker recovery planning. |

## 13. Self-Check Questions

1. Why can calling `save(order)` and then `convertAndSend(event)` in one method lose events even when annotated with `@Transactional`?
2. **Which operations** does transactional outbox place into the same database transaction?
3. If the DB commits successfully while the broker is down for an hour, what state must the outbox row stay in and what should the relay do?
4. When the broker sends a publisher ACK and the relay crashes before marking `SENT`, can the event be resent? How do you prevent duplicate business effects?
5. Why must you still check publisher returns even with publisher confirm ACK and `mandatory=true`?
6. Why must the unique key in `processed_events` commit in the same transaction as mutations to `billing_records`?
7. Do two relays using `FOR UPDATE SKIP LOCKED` guarantee the consumer always sees version 1 before version 2?
8. When an outbox row is `SENT` but the consumer sent the message to a DLQ, can the overall business workflow be considered complete?

**Short answers:** (1) Broker is not part of the DB transaction; (2) domain changes and outbox row insertion; (3) remain `NEW`/`RETRY` for retry; (4) yes, preserve event ID and use an idempotent consumer; (5) confirm does not prove routing occurred; (6) avoids recording processed without committing business work or vice versa; (7) no; (8) no.

## 14. Summary

**Transactional outbox synchronizes data changes with send intent** by writing both **in the same DB transaction**, then offloading RabbitMQ publishing to a retrying relay. When the DB commits, the event intent persists durably; when the DB rolls back, the intent vanishes too. With `RabbitTemplate`, publisher confirms and mandatory returns tell the relay when it is safe to mark the outbox `SENT`; broker receipt does not mean the consumer has finished processing.

**End-to-end** reliability also requires an idempotent `@RabbitListener`, intentional ACK/NACK handling, retries/DLQ, ordering conventions, backlog bounds, and latency monitoring. This architecture embraces **at-least-once** delivery and aims for **once-only business effects within controlled transaction boundaries**, rather than promising global exactly-once delivery.

### References

- [Microservices.io — Transactional Outbox Pattern](https://microservices.io/patterns/data/transactional-outbox): dual writes, outbox and message relay, duplicates/idempotent consumers.
- [Spring AMQP — RabbitTemplate Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, `getFuture()`, `getReturn()`, mandatory, and returns.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher/consumer confirmation boundaries, unroutable messages, and confirm ACK.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publish retries, data safety, and idempotency under network failures.
- [AWS Prescriptive Guidance — Transactional Outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html): applying outbox and considerations for duplicates and ordering.
