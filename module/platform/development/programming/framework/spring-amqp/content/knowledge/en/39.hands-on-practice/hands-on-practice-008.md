# Synchronizing Database and RabbitMQ with a Transactional Outbox

In an ordering system using **Spring AMQP**, a common requirement appears like this:

> When an order is created successfully in PostgreSQL, the system must emit an `OrderCreated` event via RabbitMQ so the Billing service creates an invoice. If the database or RabbitMQ fails, **the intent to send the event must never be forgotten**; if the broker or consumer redelivers, **no duplicate invoice may be created**.

A naive implementation calling `orderRepository.save(...)` followed by `rabbitTemplate.convertAndSend(...)` in the same method—even annotated with `@Transactional`—still commits two systems **independently**. The database commit can succeed while publishing fails; publishing can succeed yet the confirm gets lost, causing retries and duplicates. A **transactional outbox** closes the first gap by writing the business mutation **and the event-intent record into the same DB transaction**; an independent relay publishes outbox records to RabbitMQ. Downstream consumers must be **idempotent**, because the overall pipeline is **at-least-once**, not exactly-once.

This lesson belongs to the **Hands-On Practice** chapter of the **SPRING_AMQP** module. We will build a complete flow using **PostgreSQL + Spring Boot + Spring JDBC + Spring AMQP + RabbitMQ**, combining exchanges, queues, bindings, `RabbitTemplate`, correlated publisher confirms, mandatory returns, `@RabbitListener`, ACK/retry/DLQ, and metrics. It includes full SQL schemas, core Java classes, step-by-step execution, a fault-injection matrix, and an operational checklist.

**Illustrative Environment:** Java 17+, Spring Boot 3.x, Spring AMQP 3.x, PostgreSQL 15+, and RabbitMQ running AMQP 0-9-1. The snippets demonstrate a practical **sequential polling outbox** lab to make correctness easy to prove. When scaling to production, carefully size relay workers, lease durations, throughput, security, migrations, and business rules. **Do not treat these snippets as already built/tested in this workspace.**

## 1. The Dual-Write Problem: Why `@Transactional` Alone Is Not Enough

### 1.1. The Easy-to-Get-Wrong Approach

```java
@Service
public class UnsafeOrderService {

    private final JdbcTemplate jdbc;
    private final RabbitTemplate rabbit;

    public UnsafeOrderService(
            JdbcTemplate jdbc, RabbitTemplate rabbit) {
        this.jdbc = jdbc;
        this.rabbit = rabbit;
    }

    @Transactional
    public void create(UUID orderId) {
        jdbc.update(
                "INSERT INTO orders(id, state) VALUES (?, 'CREATED')",
                orderId);

        rabbit.convertAndSend(
                "orders.events", "orders.created",
                orderId.toString());
    }
}
```

`@Transactional` here typically binds to PostgreSQL's **`DataSourceTransactionManager`/`JdbcTransactionManager`**. It **does not automatically join** the database transaction with the RabbitMQ publish into a distributed transaction.

There are two common orderings, and both have gaps:

| Order | Crash Point | Consequence |
|---|---|---|
| Commit DB → publish RabbitMQ | Crash **after DB commit, before publish** | Order exists in DB without an event |
| Publish RabbitMQ → commit DB | Crash **after publish, before DB commit** | Consumer receives an event for a non-existent or rolled-back order |
| Publish and wait for confirm inside DB transaction | Broker confirms ACK yet DB commit later fails | Event is already on the broker while DB state never committed |
| DB commit then publish with publisher confirms | Broker fails after DB commit | No atomic self-healing recovery if send intent was not persisted |
| Broker accepts publish yet confirm is lost | Producer retries | May send **two copies** of the same event |

Publisher confirms are essential, yet they **confirm the broker**, not an atomic commit with PostgreSQL. Spring Rabbit's `channelTransacted` performs no magic across both resources either; AMQP transactions and database transactions remain separate boundaries without a true distributed coordinator.

### 1.2. How Does a Transactional Outbox Change the Order?

```text
                  Orders API / OrderService
                              |
                              v
                     PostgreSQL transaction
                   +-------------------------+
                   | INSERT orders           |
                   | INSERT outbox_events    |
                   | COMMIT or ROLLBACK      |
                   +-------------------------+
                              |
                              v
                   Outbox relay / poller
                              |
                     claim row with lease
                              |
                              v
                   RabbitTemplate.publish
                              |
                  confirms + mandatory returns
                              |
             +----------------+---------------+
             |                                |
       ACK + no return                 UNKNOWN/NACK/return
             |                                |
        outbox SENT                       retry/block
             |
             v
       RabbitMQ exchange
             |
             v
       queue + @RabbitListener
             |
             v
    Inbox/dedup + business DB transaction
             |
             v
       Consumer ACK
```

**The new atomic unit is the source database transaction:**

\[
\text{Commit}(\text{Order},\ \text{OutboxEvent})
\]

If the transaction commits, **both the order and the outbox record** exist. If it rolls back, **neither is persisted**. The relay can resume after a process crash because the publish intent was persisted durably.

**The non-atomic boundary:** marking the outbox `SENT` and the broker receiving the message **do not share a transaction**. Therefore a publish can succeed and the relay can crash before `SENT`; a retry then produces a duplicate. The realistic contract must be **at-least-once delivery + idempotent consumer**, not "exactly-once RabbitMQ".

## 2. Lab Contract

### 2.1. Business Flow

The Orders API receives an order creation request and persists:

- `orders`: order record with `order_id`, integer amount, currency, state, and version.
- `outbox_events`: `OrderCreated` event with a **stable `eventId`**, schema version, JSON payload, and delivery state.

A relay process in Orders periodically polls unsent events and publishes them to exchange `orders.events` with routing key `orders.created`.

Billing subscribes to queue `billing.orders.created` using `@RabbitListener`. Upon receiving `OrderCreated`, Billing inserts an invoice and a `processed_events` marker **inside the same Billing database transaction**. If the message is redelivered, the marker blocks a second invoice.

In the lab, **Orders and Billing tables may live on the same PostgreSQL instance** to simplify setup. **Production microservices should maintain independent data ownership**: Orders never updates Billing tables directly, Billing never reads Orders' internal transactions, and each service owns its own schema/database and credentials.

### 2.2. Stable JSON Event

```json
{
  "eventId": "e83c339f-b7b6-49a7-b1db-2f74974ab29a",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "b0375d03-09cb-43f3-9933-1ef27e06c0cc",
  "aggregateVersion": 1,
  "occurredAt": "2026-11-26T03:00:00Z",
  "amountMinor": 125000,
  "currency": "VND"
}
```

**ID Contracts:**

| Identifier | Scope | Changes Across Retries? |
|---|---|---|
| `orderId` | Aggregate / order | **No** |
| `eventId` | **One business event** | **No**; used for consumer deduplication |
| `aggregateVersion` | Change sequence of an order | Unchanged for the same event; increments on new events |
| `attemptId` / `CorrelationData.id` | **One publish attempt** to RabbitMQ | **May change** per retry |
| `claimToken` | One relay claim of an outbox row | **Changes** when lease/worker changes |
| Consumer delivery tag | One delivery on an AMQP channel | Never use as a business ID |

Never generate a new `eventId` on retry; doing so breaks deduplication. Never use delivery tags as business keys, because they are channel-scoped and change on redelivery.

### 2.3. Invariants to Prove

1. **No committed order without an outbox intent.**
2. **No committed outbox intent for a rolled-back order.**
3. **Never mark an outbox row `SENT` just because `RabbitTemplate.send` returned**; require a valid broker confirm with no mandatory return.
4. **Timeout/connection loss = `UNKNOWN` outcome**, never assuming "the broker definitely did not receive it".
5. **Stable `eventId`**, even when publish attempt or claim tokens change.
6. **Consumers may receive ≥1 times**, yet **business effects commit once per `eventId`**.
7. **An old worker must never overwrite a newer claim's result** after a lease expires.
8. Unprocessable messages must have a **DLQ/quarantine and investigation/replay workflow**, never an unbounded requeue loop.

## 3. Project Setup and RabbitMQ Topology

### 3.1. Dependency Groups

An illustrative Spring Boot application needs:

| Dependency | Purpose |
|---|---|
| `spring-boot-starter-amqp` | `RabbitTemplate`, `@RabbitListener`, connection factory, admin |
| `spring-boot-starter-jdbc` | `JdbcTemplate` and DB transactions |
| `spring-boot-starter-web` | REST endpoint to create orders if needed |
| `spring-boot-starter-validation` | Input validation |
| `org.postgresql:postgresql` | JDBC driver |
| `spring-boot-starter-actuator` | Health/metrics |
| Flyway/Liquibase, or managed SQL migrations | Versioned table creation |
| `spring-boot-starter-test` | JUnit, AssertJ, Spring Boot Test |
| `org.testcontainers:postgresql` and `org.testcontainers:rabbitmq` | Integration tests with real DB and broker |
| `org.testcontainers:junit-jupiter` + Awaitility | Container lifecycle and async assertions |

With Spring Boot 4 or Testcontainers 2, artifacts/packages/Java baselines may differ. Use a **consistent supported BOM**; never mix incompatible Spring Rabbit and Spring Framework major versions.

### 3.2. Spring Boot Configuration

```yaml
spring:
  datasource:
    url: "jdbc:postgresql://localhost:5432/orders_lab"
    username: "orders_app"
    password: "REPLACE_FROM_SECRET_MANAGER"
  rabbitmq:
    host: localhost
    port: 5672
    username: "orders_app"
    password: "REPLACE_FROM_SECRET_MANAGER"
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        prefetch: 10
        concurrency: 2
        default-requeue-rejected: false
```

Password values are placeholders; inject secrets via your deployment environment. `default-requeue-rejected=false` in the lab requires a provisioned DLX/DLQ; otherwise processing failures may cause the broker to discard messages.

- `publisher-confirm-type: correlated` gives each publish attempt a `CorrelationData.getFuture()`.
- `publisher-returns: true` enables receiving unroutable message returns.
- `template.mandatory: true` tells the broker to send `basic.return` when the exchange exists yet no queue matches.
- `AcknowledgeMode.AUTO` tells the container to ACK when the listener finishes normally; it is **not** broker auto-ack.

`spring.datasource` is the lab app's source database. In an independent Billing deployment, Billing must own its **separate datasource** holding `processed_events` and `billing_invoices`; the single config above does not imply two microservices share a cross-DB transaction.

### 3.3. Exchange, Queue, Binding, and Dead-Lettering

```java
@Configuration
@EnableRabbit
@EnableScheduling
public class MessagingConfig {

    @Bean
    Declarables ordersTopology() {
        DirectExchange events =
                new DirectExchange("orders.events", true, false);
        DirectExchange dlx =
                new DirectExchange("orders.dlx", true, false);

        Queue billing = QueueBuilder.durable("billing.orders.created")
                .deadLetterExchange("orders.dlx")
                .deadLetterRoutingKey("billing.invalid")
                .build();

        Queue invalid = QueueBuilder.durable("billing.orders.invalid")
                .build();

        Binding normalBinding = BindingBuilder.bind(billing)
                .to(events).with("orders.created");
        Binding deadBinding = BindingBuilder.bind(invalid)
                .to(dlx).with("billing.invalid");

        return new Declarables(
                events, dlx, billing, invalid,
                normalBinding, deadBinding);
    }
}
```

Typical imports: `org.springframework.amqp.core.*`, `org.springframework.amqp.rabbit.annotation.EnableRabbit`, `org.springframework.scheduling.annotation.EnableScheduling`, and `org.springframework.context.annotation.*`.

`RabbitAdmin` declares topology beans automatically in Spring Boot; production can also provision via Terraform/Kubernetes/CLI. **Never auto-redeclare an existing queue with different types/arguments**: RabbitMQ closes the channel with `PRECONDITION_FAILED`; plan a migration instead.

Diagram:

```text
RabbitTemplate
   |
   | exchange=orders.events, routingKey=orders.created
   v
[direct exchange orders.events]
   | binding("orders.created")
   v
[queue billing.orders.created] ---- @RabbitListener ---> Billing DB
   |
   | NACK/REJECT requeue=false
   v
[dead-letter exchange orders.dlx]
   | binding("billing.invalid")
   v
[queue billing.orders.invalid] ---- operator inspection/replay
```

**Note:** these are classic durable queues for the lab. If production uses quorum queues, choose queue types, replication, delivery limits, dead-letter strategies, and sizing accordingly. Also test dead-letter routing end-to-end; **a default DLX does not guarantee at-least-once transfer to the DLQ**.

## 4. Designing PostgreSQL Tables for Atomic Transactions

The SQL below can go into a managed migration (e.g., `V1__orders_outbox.sql`). No physical migration files need to be created here; these serve as lesson examples.

### 4.1. `orders` and `outbox_events` Tables

```sql
CREATE TABLE orders (
    id             uuid PRIMARY KEY,
    state          varchar(32) NOT NULL,
    amount_minor   bigint NOT NULL CHECK (amount_minor > 0),
    currency       varchar(3) NOT NULL,
    version        bigint NOT NULL CHECK (version > 0),
    created_at     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    id                 uuid PRIMARY KEY,
    aggregate_id       uuid NOT NULL REFERENCES orders(id),
    aggregate_version  bigint NOT NULL,
    event_type         varchar(80) NOT NULL,
    schema_version     integer NOT NULL,
    payload            jsonb NOT NULL,

    state              varchar(16) NOT NULL DEFAULT 'PENDING'
                       CHECK (state IN
                              ('PENDING', 'IN_FLIGHT', 'RETRY',
                               'SENT', 'BLOCKED')),
    attempts           integer NOT NULL DEFAULT 0,
    next_attempt_at    timestamptz NOT NULL DEFAULT now(),

    claim_token        uuid,
    lease_until        timestamptz,
    created_at         timestamptz NOT NULL DEFAULT now(),
    published_at       timestamptz,
    last_error         text,

    UNIQUE (aggregate_id, aggregate_version, event_type)
);

CREATE INDEX outbox_due_idx
    ON outbox_events (next_attempt_at, created_at, id)
    WHERE state IN ('PENDING', 'RETRY');

CREATE INDEX outbox_expired_lease_idx
    ON outbox_events (lease_until, id)
    WHERE state = 'IN_FLIGHT';
```

**Column meanings:**

- `id` is the **`eventId`**; kept unchanged across relay retries.
- `payload` is JSON frozen at the time of the business transaction so the relay never queries mutable order state and emits altered event content on retry.
- `state=PENDING`: committed alongside the order, not yet claimed by a relay.
- `state=IN_FLIGHT`: claimed by a relay with a `claim_token` and `lease_until`.
- `state=RETRY`: previous attempt failed classification as a confirmed publish; waiting for `next_attempt_at`.
- `state=SENT`: broker ACKed with no mandatory return per current publish policy.
- `state=BLOCKED`: retry budget exhausted or error requiring human intervention; **never** auto-deleted.
- `attempts` counts **relay claim/publish attempts**, distinct from consumer processing attempts.
- `claim_token` is a UUID fencing token stopping an older worker from updating a row reclaimed by a newer worker.

**Never use `state=SENT` as proof the recipient finished creating the invoice.** To know Billing processed it, use a business-level completion event/ack, query a projection, or run an independent tracking workflow.

### 4.2. Billing's Inbox/Dedup Tables

```sql
CREATE TABLE processed_events (
    consumer_name   varchar(80) NOT NULL,
    event_id        uuid NOT NULL,
    processed_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE billing_invoices (
    order_id       uuid PRIMARY KEY,
    amount_minor   bigint NOT NULL,
    currency       varchar(3) NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now()
);
```

In the lab, both tables can live on the same PostgreSQL instance for simplicity. In production, place them inside Billing's own database. The composite key `(consumer_name,event_id)` lets different consumer types process the same event without blocking each other.

An event ID delivered 3 times to the same consumer must produce **one business effect**. During operator replay, the marker skips already-processed events; if you intentionally want to **rebuild a brand-new projection**, use a new consumer name/namespace or a planned reset rather than arbitrarily deleting production markers.

## 5. Writing Order and Outbox in the SAME Transaction

### 5.1. Event DTO

```java
public record OrderCreatedEvent(
        UUID eventId,
        String eventType,
        int schemaVersion,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt,
        long amountMinor,
        String currency) {
}
```

Imports: `java.util.UUID` and `java.time.Instant`. In a Spring Boot app with a compatible Jackson Java Time module, the auto-configured `ObjectMapper` serializes/deserializes `Instant`. In minimal setups lacking that module, configure Jackson accordingly and test JSON round-trips.

**Why does the event include `aggregateVersion`?** Deduplication by `eventId` stops repeats of the same event, yet does not catch **two distinct events arriving out of order**. Consumers building stateful projections should check aggregate versions/sequences whenever ordering matters.

### 5.2. `OrderCommandService`

```java
@Service
public class OrderCommandService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderCommandService(
            JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public OrderCreatedEvent createOrder(
            UUID orderId, long amountMinor, String currency) {

        if (orderId == null || amountMinor <= 0
                || currency == null || currency.length() != 3) {
            throw new IllegalArgumentException("Invalid order input");
        }

        OrderCreatedEvent event = new OrderCreatedEvent(
                UUID.randomUUID(),
                "OrderCreated",
                1,
                orderId,
                1,
                Instant.now(),
                amountMinor,
                currency);

        // Serialize before INSERT so no checked exception
        // escapes the transaction after mutating data.
        final String payload;
        try {
            payload = mapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize event", ex);
        }

        jdbc.update("""
            INSERT INTO orders (
                id, state, amount_minor, currency, version
            ) VALUES (?, 'CREATED', ?, ?, 1)
            """, orderId, amountMinor, currency);

        jdbc.update("""
            INSERT INTO outbox_events (
                id, aggregate_id, aggregate_version,
                event_type, schema_version, payload
            ) VALUES (?, ?, ?, ?, ?, ?::jsonb)
            """,
            event.eventId(),
            event.orderId(),
            event.aggregateVersion(),
            event.eventType(),
            event.schemaVersion(),
            payload);

        return event;
    }
}
```

Key imports: `org.springframework.stereotype.Service`, `org.springframework.transaction.annotation.Transactional`, `org.springframework.jdbc.core.JdbcTemplate`, `com.fasterxml.jackson.databind.ObjectMapper`, `com.fasterxml.jackson.core.JsonProcessingException`, and standard Java types.

**Crucial point:** `createOrder` is a **public method on a Spring-managed bean** invoked through its Spring proxy with a transaction manager bound to that `DataSource`. Both `jdbc.update(...)` calls must share the **same transaction-enrolled `DataSource`**. If the two statements run on separate uncoordinated connections or via self-invocation bypassing the Spring proxy, atomicity is lost.

If `INSERT outbox_events` fails, the JDBC runtime exception rolls back the entire DB transaction, including `INSERT orders`. If `INSERT orders` fails, no outbox row is written either. That is the essence of a transactional outbox.

### 5.3. Illustrative API

```java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderCommandService commands;

    public OrderController(OrderCommandService commands) {
        this.commands = commands;
    }

    @PostMapping
    public ResponseEntity<Map<String, Object>> create(
            @RequestBody CreateOrderRequest request) {

        OrderCreatedEvent event = commands.createOrder(
                request.orderId(),
                request.amountMinor(),
                request.currency());

        return ResponseEntity.status(HttpStatus.CREATED).body(
                Map.of(
                    "orderId", event.orderId(),
                    "eventId", event.eventId(),
                    "eventDelivery", "PENDING_ASYNC"));
    }
}

public record CreateOrderRequest(
        UUID orderId, long amountMinor, String currency) {
}
```

Relevant imports from `org.springframework.web.bind.annotation.*`, `org.springframework.http.*`, `java.util.Map`, and `java.util.UUID`.

The `201 CREATED` response only states that **the order was written to the source DB** and the outbox entry was created transactionally. It does **not** promise Billing already created the invoice when the HTTP response returns. API contracts should state the asynchronous status and where clients can query progress.

If a client retries the same `orderId` after an HTTP timeout, the unique key on `orders.id` blocks creating two orders, though this sample throws a duplicate error. Production should add an API idempotency key: return the original result for identical retries, or conflict if the payload differs under the same key. **API idempotency** is separate from yet complementary to **message idempotency**.

### 5.4. Proving Atomicity

To verify the transaction properly:

1. Force the outbox insert to throw a controlled error after the orders insert.
2. Call `createOrder` through the real Spring bean.
3. Verify the transaction rolled back: **neither the `orders` row nor the `outbox_events` row exists**.
4. Retry normally; verify **exactly one order and one outbox row** exist for the event.
5. RabbitMQ does not need to be running for order/outbox creation to succeed; broker availability affects the **relay**, not DB atomicity.
6. If the database is down, order creation fails entirely; an outbox **does not replace** DB availability.

## 6. Designing a Lease-Based Relay: Why Not Just `SELECT PENDING`?

### 6.1. Risk of Multiple Relays Sending the Same Row

If three application replicas concurrently execute:

```sql
SELECT *
FROM outbox_events
WHERE state = 'PENDING'
LIMIT 100;
```

and all three publish, the same event gets sent **three times** even with zero failures. At-least-once consumers tolerate duplicates, yet unnecessary duplicate publishes waste resources and strain downstream services.

A relay must **claim rows atomically**:

- `SELECT ... FOR UPDATE SKIP LOCKED` lets multiple workers pick distinct rows.
- Transition state to `IN_FLIGHT` with a `claim_token` and `lease_until` **before publishing**.
- Commit the claim transaction early; **never hold DB row locks while waiting on broker confirms**.
- When ACK/return/NACK arrives, update the row only if `claim_token` still matches.
- After a worker crash, let the lease expire so another worker can reclaim it.

### 6.2. Claim SQL Using PostgreSQL `SKIP LOCKED`

```sql
WITH picked AS (
    SELECT id
    FROM outbox_events
    WHERE (
            state IN ('PENDING', 'RETRY')
            AND next_attempt_at <= now()
          )
       OR (
            state = 'IN_FLIGHT'
            AND lease_until < now()
          )
    ORDER BY created_at, id
    LIMIT 1
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events AS o
SET state = 'IN_FLIGHT',
    claim_token = :new_claim_token,
    lease_until = now() + interval '60 seconds',
    attempts = o.attempts + 1
FROM picked
WHERE o.id = picked.id
RETURNING o.id,
          o.payload::text AS payload,
          o.attempts,
          o.claim_token;
```

`:new_claim_token` is an illustrative SQL placeholder rather than plain `JdbcTemplate` syntax; the Java code below uses `?`. When multiple relay transactions run concurrently, a worker hitting a row locked by another worker **skips** it instead of blocking. `SKIP LOCKED` is a **job-queue** tool, not a consistent snapshot mechanism for analytics.

**A lease is not a transaction spanning RabbitMQ.** A stalled worker may wake up after its lease expired and a new worker reclaimed the row. Thus `claim_token` acts as a **fencing token** so stale results cannot overwrite the newer worker's state. However, it **does not prevent duplicate publishes to RabbitMQ** when both attempts actually sent—consumer deduplication remains mandatory.

### 6.3. Repository Code: Claim One Event per Tick

```java
public record ClaimedOutbox(
        UUID eventId,
        String payload,
        int attempts,
        UUID claimToken) {
}

@Repository
public class OutboxRepository {

    private final JdbcTemplate jdbc;

    public OutboxRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public List<ClaimedOutbox> claimOne(UUID token) {
        return jdbc.query("""
            WITH picked AS (
                SELECT id
                FROM outbox_events
                WHERE (
                    state IN ('PENDING', 'RETRY')
                    AND next_attempt_at <= now()
                ) OR (
                    state = 'IN_FLIGHT'
                    AND lease_until < now()
                )
                ORDER BY created_at, id
                LIMIT 1
                FOR UPDATE SKIP LOCKED
            )
            UPDATE outbox_events AS o
            SET state = 'IN_FLIGHT',
                claim_token = ?,
                lease_until = now() + interval '60 seconds',
                attempts = o.attempts + 1
            FROM picked
            WHERE o.id = picked.id
            RETURNING
                o.id,
                o.payload::text AS payload,
                o.attempts,
                o.claim_token
            """,
            (rs, rowNum) -> new ClaimedOutbox(
                    rs.getObject("id", UUID.class),
                    rs.getString("payload"),
                    rs.getInt("attempts"),
                    rs.getObject("claim_token", UUID.class)),
            token);
    }

    @Transactional
    public boolean markSent(ClaimedOutbox event) {
        int count = jdbc.update("""
            UPDATE outbox_events
            SET state = 'SENT',
                published_at = now(),
                claim_token = NULL,
                lease_until = NULL,
                last_error = NULL
            WHERE id = ? AND claim_token = ?
                  AND state = 'IN_FLIGHT'
            """, event.eventId(), event.claimToken());
        return count == 1;
    }

    @Transactional
    public boolean markBlocked(
            ClaimedOutbox event, String reason) {
        int count = jdbc.update("""
            UPDATE outbox_events
            SET state = 'BLOCKED',
                claim_token = NULL,
                lease_until = NULL,
                last_error = ?
            WHERE id = ? AND claim_token = ?
                  AND state = 'IN_FLIGHT'
            """, reason, event.eventId(), event.claimToken());
        return count == 1;
    }

    @Transactional
    public boolean scheduleRetry(
            ClaimedOutbox event, String reason) {

        boolean exhausted = event.attempts() >= 8;
        int seconds = Math.min(
                300, 1 << Math.min(event.attempts(), 8));

        int count = jdbc.update("""
            UPDATE outbox_events
            SET state = ?,
                next_attempt_at = now() +
                    (? * interval '1 second'),
                claim_token = NULL,
                lease_until = NULL,
                last_error = ?
            WHERE id = ? AND claim_token = ?
                  AND state = 'IN_FLIGHT'
            """,
            exhausted ? "BLOCKED" : "RETRY",
            seconds,
            reason,
            event.eventId(),
            event.claimToken());

        return count == 1;
    }
}
```

Key imports: `java.util.List`, `java.util.UUID`, `org.springframework.jdbc.core.JdbcTemplate`, `org.springframework.stereotype.Repository`, and `org.springframework.transaction.annotation.Transactional`.

Updates filter on `WHERE id=? AND claim_token=? AND state='IN_FLIGHT'`. If count = 0, the publish result came from an attempt that lost ownership or whose row already transitioned; the relay must **log/warn for reconciliation** rather than unconditionally updating by `eventId`.

**Lab limitations:**

- Each tick claims **one row** sequentially so confirm wait times normally stay well under the 60-second lease. Production can claim batches and send asynchronously, keeping **in-flight counts bounded** and sizing lease durations accordingly.
- `lease_until` uses the **DB clock** (`now()`), avoiding clock skew across replicas.
- Max 8 retries is an **illustrative** policy. Afterward the row enters `BLOCKED` and stays for investigation rather than being deleted.
- `scheduleRetry` applies binary exponential backoff capped at 300 seconds; production should add jitter, transient/permanent error classification, and rate limits.
- For strict per-aggregate ordering, claiming "any ready row" is **not enough**: a version 2 event can overtake a retrying version 1 event; enforce next-version claim predicates or consumer version checks.
- For `@Transactional` to run, the repository must be a Spring bean invoked from **another bean**, never via self-invocation.

## 7. Publisher Confirms: Mark `SENT` Only After Broker Acceptance

### 7.1. `RabbitTemplate` and `CorrelationData`

The relay publishes to `orders.events` with routing key `orders.created` via `RabbitTemplate.send`, UTF-8 JSON message, `messageId=eventId`, and `CorrelationData.id=attemptId`.

```java
public enum PublishOutcome {
    CONFIRMED,
    UNROUTABLE,
    NACK
}

public record PublishResult(
        PublishOutcome outcome,
        String reason) {
}

@Component
public class OutboxRabbitPublisher {

    private final RabbitTemplate rabbit;

    public OutboxRabbitPublisher(RabbitTemplate rabbit) {
        this.rabbit = rabbit;
    }

    public PublishResult sendAndConfirm(ClaimedOutbox event)
            throws Exception {

        CorrelationData correlation = new CorrelationData(
                UUID.randomUUID().toString()); // New attempt ID.

        MessageProperties properties = new MessageProperties();
        properties.setMessageId(event.eventId().toString());
        properties.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        properties.setHeader(
                "eventId", event.eventId().toString());

        Message message = new Message(
                event.payload().getBytes(StandardCharsets.UTF_8),
                properties);

        rabbit.send(
                "orders.events",
                "orders.created",
                message,
                correlation);

        // Wait for broker confirm (not consumer ACK).
        CorrelationData.Confirm confirm =
                correlation.getFuture().get(8, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            return new PublishResult(
                    PublishOutcome.NACK, confirm.getReason());
        }

        var returned = correlation.getReturn();
        if (returned != null) {
            return new PublishResult(
                    PublishOutcome.UNROUTABLE,
                    returned.getReplyCode() + ": " +
                    returned.getReplyText());
        }

        return new PublishResult(
                PublishOutcome.CONFIRMED, null);
    }
}
```

Imports include `org.springframework.amqp.rabbit.core.RabbitTemplate`, `org.springframework.amqp.rabbit.connection.CorrelationData`, `org.springframework.amqp.core.Message`/`MessageProperties`/`MessageDeliveryMode`, `java.util.UUID`, `java.nio.charset.StandardCharsets`, and `java.util.concurrent.TimeUnit`.

**Three conditions for correctness:**

1. `publisher-confirm-type=correlated` is enabled on the connection factory used by `RabbitTemplate`.
2. `publisher-returns=true` and `mandatory=true` are both active to detect unroutable messages.
3. `correlation.getReturn()` (or `getReturned()` depending on API accessor) is read only after the confirm future completes; with correlated confirms + returns properly configured, Spring Rabbit ensures the return is attached before confirm completion.

**ACK does not guarantee consumer processing.** When an exchange exists yet lacks a binding, the broker can send `312 NO_ROUTE` **followed by ACK**. Checking `confirm.isAck()` without checking returns would falsely mark an unrouted event as `SENT`.

If the exchange does not exist, the broker typically closes the channel with `404 NOT_FOUND`; that is **not** a mandatory return. The Spring client may throw an exception or complete a negative confirm; retain the event intent and classify the cause.

### 7.2. Publish Attempt Outcomes

| Observed Outcome | Outbox Action | Reason |
|---|---|---|
| Confirm ACK, `getReturn() == null` | `SENT` | Accepted by broker under lab routing policy |
| Confirm ACK, `getReturn() != null` | `BLOCKED`/quarantine for topology error | Broker processed publish yet **found no route** |
| Confirm NACK | `RETRY` with backoff or `BLOCKED` per cause | Broker/client reported negative confirm |
| `TimeoutException` awaiting confirm | `RETRY`, outcome **`UNKNOWN`** | Broker may have received it yet confirm never arrived |
| Connection/channel failure | `RETRY` or `BLOCKED` by error type | May or may not have published |
| DB error updating `SENT` | Row remains unconfirmed `SENT` | Broker may already hold it; retry duplicates, consumer must be idempotent |

**Note on alternate exchanges:** ACK + no-return proves the broker did not return the message as unroutable **per exchange config**; it does not prove it entered the expected queue if the exchange delegates to an alternate exchange. This lab uses an explicit direct exchange and binding with no alternate exchange; production must test real topologies.

## 8. Relay Service: Poll, Publish, Update State

### 8.1. Easy-to-Verify Sequential Implementation

```java
@Component
public class OutboxRelay {

    private static final Logger log =
            LoggerFactory.getLogger(OutboxRelay.class);

    private final OutboxRepository repository;
    private final OutboxRabbitPublisher publisher;

    public OutboxRelay(
            OutboxRepository repository,
            OutboxRabbitPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Scheduled(fixedDelay = 500)
    public void dispatchOne() {
        UUID token = UUID.randomUUID();

        // Claim transaction already COMMITTED when method returns.
        List<ClaimedOutbox> batch = repository.claimOne(token);

        for (ClaimedOutbox event : batch) {
            try {
                PublishResult result = publisher.sendAndConfirm(event);

                boolean updated = switch (result.outcome()) {
                    case CONFIRMED -> repository.markSent(event);
                    case UNROUTABLE -> repository.markBlocked(
                            event, "UNROUTABLE: " + result.reason());
                    case NACK -> repository.scheduleRetry(
                            event, "NACK: " + result.reason());
                };

                if (!updated) {
                    log.warn(
                            "Stale claim result ignored, eventId={} token={}",
                            event.eventId(), event.claimToken());
                }
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                repository.scheduleRetry(
                        event, "Interrupted while waiting for confirm");
                return;
            } catch (Exception failure) {
                // May be timeout, network/channel failure, or DB error
                // updating SENT. Never assume broker missed it.
                boolean updated = repository.scheduleRetry(
                        event,
                        "UNKNOWN: " + failure.getClass().getSimpleName());
                if (!updated) {
                    log.warn(
                            "Cannot reschedule stale/changed eventId={}",
                            event.eventId());
                }
            }
        }
    }
}
```

Key imports: `java.util.List`/`UUID`, `org.springframework.stereotype.Component`, `org.springframework.scheduling.annotation.Scheduled`, and `org.slf4j.Logger`/`LoggerFactory`.

**Why publish outside the claim DB transaction?** Holding row locks for an 8-second confirm wait delays other DB transactions, increases deadlocks and connection-pool pressure, and crushes throughput. The claim commits before publishing; afterward a fresh transaction records the outcome gated by the token.

**Sample trade-offs:**

- This is **sequential polling**, at most one event per tick. It optimizes clarity, **not** peak throughput.
- `UNROUTABLE` transitions to `BLOCKED` so operators fix topology instead of retrying a broken routing key infinitely.
- `NACK`/`UNKNOWN` retries with backoff until budget exhaustion moves the row to `BLOCKED`; every attempt preserves **`eventId`**.
- `InterruptedException` restores the interrupt flag. Production must coordinate graceful shutdown with repository updates on interrupted threads.
- If `sendAndConfirm` stalls past the 60-second lease (e.g., blocked socket), another worker can reclaim and send a duplicate. **Leases do not prevent duplicate publishes by themselves**; use timeouts/watchdogs/circuit breakers plus fencing tokens to block stale DB updates.
- With multiple relay replicas, claim locks and tokens scale safely, yet **each replica must bound its in-flight count**; never claim thousands of rows and let confirm waits expire leases.
- Failed `repository.markSent` calls after publishing must be monitored: the broker accepted the message yet the row is not `SENT`, causing an intentional retry duplicate under at-least-once semantics.

### 8.2. State Machine Flow

```text
INSERT inside DB transaction
        |
        v
     PENDING
        |
        | claimOne()
        v
    IN_FLIGHT --[ACK + no return]----------------> SENT
        |
        +---------[NACK/UNKNOWN]----------------> RETRY
        |                                            |
        |                        next_attempt_at due |
        |                                            v
        +<------------- claimOne() <------------------+
        |
        +---------[NO_ROUTE/max attempts]-----------> BLOCKED
        |
        +---------[worker crash]----> lease expired -> reclaim
```

**Never equate `IN_FLIGHT` with "the message is in the RabbitMQ queue".** It only means a worker holds a claim to attempt sending. `send` may not have executed yet, bytes may be in flight on the socket, the broker may hold it, or the confirm may have been lost.

## 9. Idempotent Consumer: The Other Half of Reliability

### 9.1. Why Can Each Event Arrive Multiple Times?

With an outbox source:

```text
Relay                            RabbitMQ              Billing
  |                                 |                     |
  |--- event E -------------------->|                     |
  |<-- broker confirm ACK ----------|                     |
  X CRASH before mark SENT          |                     |
                                    |--- deliver E ------>|
                                    |                     | DB commit
                                    |<----- consumer ACK --|
  |                                 |                     |
  | recovery, E still not SENT      |                     |
  |--- retry event E -------------->|                     |
  |<-- broker confirm ACK ----------|                     |
                                    |--- deliver E ------>|
                                                          |
                                                  dedup marker E
                                                  skip side effect
```

A successful publish followed by a relay crash before updating the outbox causes a retry of the same event. Consumers can also see redeliveries when **DB commit succeeded yet the consumer ACK was lost**. Both are **normal occurrences under at-least-once delivery**.

### 9.2. Billing Service with Unique Event Marker

```java
@Service
public class BillingService {

    private final JdbcTemplate jdbc;

    public BillingService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(OrderCreatedEvent event) {
        int first = jdbc.update("""
            INSERT INTO processed_events (consumer_name, event_id)
            VALUES ('billing-invoice', ?)
            ON CONFLICT DO NOTHING
            """, event.eventId());

        if (first == 0) {
            return; // Already processed this event in a prior transaction.
        }

        jdbc.update("""
            INSERT INTO billing_invoices (
                order_id, amount_minor, currency
            ) VALUES (?, ?, ?)
            """,
            event.orderId(),
            event.amountMinor(),
            event.currency());
    }
}
```

**Critical conditions:**

- `processed_events` and `billing_invoices` must belong to the **same Billing DB transaction**.
- If inserting the marker succeeds yet inserting the invoice fails, **both must roll back** so the message can safely retry.
- If the marker already exists, return normally so the container ACKs the duplicate without repeating the side effect.
- If **two distinct events** target the same order while business rules allow only one invoice, the unique key on `billing_invoices.order_id` guards a different invariant than `eventId` dedup. Decide explicitly whether newer events update or reject.
- For external HTTP API calls outside the DB, a DB marker **does not guarantee** external exactly-once effects. Pass an idempotency key derived from `eventId` downstream, or use another outbox/workflow for that call.

### 9.3. `@RabbitListener` and Failure Policy

```java
@Component
public class BillingOrderListener {

    private final BillingService billing;
    private final ObjectMapper mapper;

    public BillingOrderListener(
            BillingService billing, ObjectMapper mapper) {
        this.billing = billing;
        this.mapper = mapper;
    }

    @RabbitListener(queues = "billing.orders.created")
    public void onOrder(Message message) throws Exception {

        final OrderCreatedEvent event;
        try {
            event = mapper.readValue(
                    message.getBody(), OrderCreatedEvent.class);
        } catch (JsonProcessingException invalidJson) {
            throw new AmqpRejectAndDontRequeueException(
                    "Malformed OrderCreated JSON", invalidJson);
        }

        if (event.eventId() == null
                || event.orderId() == null
                || !"OrderCreated".equals(event.eventType())
                || event.schemaVersion() != 1
                || event.amountMinor() <= 0) {
            throw new AmqpRejectAndDontRequeueException(
                    "Unsupported or invalid event contract");
        }

        // Proxy transaction commits before listener returns.
        billing.applyOnce(event);
    }
}
```

Imports: `org.springframework.amqp.core.Message`, `org.springframework.amqp.rabbit.annotation.RabbitListener`, `org.springframework.amqp.AmqpRejectAndDontRequeueException`, `com.fasterxml.jackson.databind.ObjectMapper`, `com.fasterxml.jackson.core.JsonProcessingException`, and `org.springframework.stereotype.Component`.

With `AcknowledgeMode.AUTO`, the Spring listener container ACKs the delivery after the method returns normally; exceptions follow the error policy. `AmqpRejectAndDontRequeueException` requests reject without requeue, so the broker dead-letters per queue config. **Without a working DLX, messages may be dropped.**

Transient database failures should retry with **bounds and backoff**; the lab's `default-requeue-rejected=false` rejects even DB errors without requeue unless a matching retry advice/recoverer is configured. Production must **classify transient vs. permanent errors**—using bounded in-listener retry with backoff followed by DLQ for replay, or TTL/DLX retry queues. Never create an unbounded `nack(requeue=true)` hot loop.

### 9.4. Never Tie RabbitMQ ACK Inside the Database Transaction

```text
Billing DB transaction        RabbitMQ consumer delivery
        |                                |
  insert marker + invoice                |
        |                                |
     COMMIT OK                           |
        |                                |
        +------ listener return -------> |
                                         |
                                    broker basic.ack
```

If the connection drops between `COMMIT OK` and `basic.ack`, the broker redelivers. The dedup marker keeps the business effect single-shot. This is a **more accurate model** than claiming "putting `@Transactional` on the listener guarantees no duplicates".

### 9.5. Schema Evolution and Ordering

- Include `schemaVersion` so consumers know the payload version; plan migrations or dual-reading for breaking changes.
- Keep `eventId` stable across retries.
- `aggregateVersion` increments for each new event on an order. If a consumer handles version 3 before version 2, ID dedup **cannot detect** the missing version 2; enforce version checkpoints or optimistic concurrency when ordering matters.
- RabbitMQ queues with multiple consumers, prefetch, requeues, and concurrency **do not automatically guarantee strict end-to-end ordering**.
- When an unrecognized schema arrives, route to DLQ/quarantine safely instead of silently ignoring and ACKing.

## 10. Running the Lab Step-by-Step with Docker Compose

### 10.1. PostgreSQL and RabbitMQ

In an isolated learning environment, you can use this Compose config (saved as `compose.yaml` in your **own practice project**):

```yaml
services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: orders_lab
      POSTGRES_USER: orders_app
      POSTGRES_PASSWORD: lab-only-password
    ports:
      - "127.0.0.1:5432:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U orders_app -d orders_lab"]
      interval: 5s
      timeout: 3s
      retries: 20
    volumes:
      - postgres_data:/var/lib/postgresql/data

  rabbitmq:
    image: rabbitmq:4.1-management
    environment:
      RABBITMQ_DEFAULT_USER: orders_app
      RABBITMQ_DEFAULT_PASS: lab-only-password
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 20
    volumes:
      - rabbitmq_data:/var/lib/rabbitmq

volumes:
  postgres_data:
  rabbitmq_data:
```

**Use readable passwords in the lab only.** Production needs secrets, TLS, network policies, persistent-volume backups, and pinned versions. Binding `127.0.0.1` avoids exposing services beyond your local machine. Under WSL, remote Docker, or CI, host mappings and ports may vary.

In lab `application.yml`, use the Compose credentials or inject via environment variables:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders_lab
    username: orders_app
    password: lab-only-password
  rabbitmq:
    host: localhost
    port: 5672
    username: orders_app
    password: lab-only-password
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        default-requeue-rejected: false
        prefetch: 10
```

Run sequence:

```bash
docker compose up -d
docker compose ps

# Apply Section 4's SQL migration via your migration tool
# or psql against the lab DB before starting the app.

# Start the Spring Boot app from your configured practice project.
./mvnw spring-boot:run
```

For Gradle, use the equivalent run task. This document **does not** execute these commands; learners run them inside their prepared lab project.

### 10.2. Creating an Order

Send request:

```bash
curl -i -X POST http://localhost:8080/orders \
  -H "Content-Type: application/json" \
  -d '{
    "orderId": "b0375d03-09cb-43f3-9933-1ef27e06c0cc",
    "amountMinor": 125000,
    "currency": "VND"
  }'
```

Illustrative response:

```json
{
  "orderId": "b0375d03-09cb-43f3-9933-1ef27e06c0cc",
  "eventId": "e83c339f-b7b6-49a7-b1db-2f74974ab29a",
  "eventDelivery": "PENDING_ASYNC"
}
```

`eventId` is a generated UUID at runtime, **not necessarily matching** the sample JSON. Immediately after the API responds, the outbox row may be `PENDING`, `IN_FLIGHT`, or already `SENT` depending on relay timing. Never assert a transient state while the scheduler is running.

### 10.3. Inspecting the Tables

```sql
SELECT id, state, amount_minor, currency, version
FROM orders
ORDER BY created_at DESC
LIMIT 10;

SELECT id, aggregate_id, event_type, state,
       attempts, next_attempt_at, lease_until,
       published_at, last_error
FROM outbox_events
ORDER BY created_at DESC
LIMIT 10;

SELECT consumer_name, event_id, processed_at
FROM processed_events
ORDER BY processed_at DESC
LIMIT 10;

SELECT order_id, amount_minor, currency
FROM billing_invoices
ORDER BY created_at DESC
LIMIT 10;
```

Expected when broker, exchange, binding, and consumer are healthy:

1. `orders` holds one order.
2. `outbox_events` holds one event ID that reaches `SENT`.
3. Billing consumes the message and writes one marker in `processed_events`.
4. `billing_invoices` holds one matching invoice.
5. The RabbitMQ work queue drains without sustained backlog; the DLQ stays empty.

**Observed timing may differ:** the outbox can reach `SENT` before Billing creates the invoice because publisher confirms occur before consumer DB commits. That is not a race bug; it is the **asynchronous contract**.

### 10.4. Inspecting RabbitMQ Management

In the lab's RabbitMQ Management UI at localhost port 15672, verify:

- Exchange `orders.events` and binding key `orders.created`.
- Queue `billing.orders.created`: ready, unacked, consumer count.
- Dead-letter exchange `orders.dlx` and queue `billing.orders.invalid`.
- Deliver/ACK rates when sending bursts of orders.
- Connection/channel states when stopping/restarting the application.

**Never treat zero queue depth as sufficient proof**: a queue may be empty because consumers ACKed, or because messages were purged, expired, rejected, or misrouted. Cross-check against the **Billing database**.

## 11. Fault Injection: Proving Failure Windows Beyond the Happy Path

A transactional outbox succeeds only if it **stays correct under faults**, not merely when servers and networks are healthy.

### 11.1. Failure Timeline Matrix

| Fault Point | Source DB State | Message in RabbitMQ | Expected Recovery |
|---|---|---|---|
| Before DB transaction commits | Both order and outbox roll back | Not published since relay reads committed rows only | API fails, no ghost event |
| After DB commit, before relay claim | Order + outbox `PENDING` | Not published yet | Relay restarts and resumes |
| After claim commit, before publish | Outbox `IN_FLIGHT` with lease | Not published yet | Lease expires, another worker reclaims |
| After broker stores message, before confirm arrives | Outbox still `IN_FLIGHT`/`RETRY` | Message may already exist | Retry with same event ID; possible duplicate |
| After confirm ACK, before `markSent` DB commit | Outbox not yet `SENT` | Broker already accepted message | Retry may resend; Billing deduplicates |
| After `SENT`, before consumer delivery | Outbox `SENT` | Message ready/awaiting delivery | Consumer recovers and processes |
| After consumer DB commit, before consumer ACK | Billing already has invoice + marker | Broker may not have received ACK | Redelivery is deduplicated |
| Payload fails schema | Outbox may be `SENT` | Consumer rejects/DLQ | Investigate, fix schema, and replay safely |
| Extended broker outage | Outbox `PENDING`/`RETRY`/`IN_FLIGHT`/`BLOCKED` | Publishing stalled | Backoff, capacity limits, alerts, zero lost intent |
| DLQ / unroutable | Outbox may be `BLOCKED` or event in DLQ | Depends on fault point | Fix topology/consumer, audit, and replay |

**Core guarantees:** the outbox solves "committed business state yet forgot the event" via DB atomicity; deduplication solves "same event arrived multiple times". **No single operation** guarantees both across two independent systems.

### 11.2. Experiment A — Broker Down Before Order Creation

1. Stop RabbitMQ **in the lab**, keeping PostgreSQL up.
2. Call the order creation API.
3. Verify `orders` and `outbox_events` committed (the API succeeds per source contract).
4. The relay cannot obtain a healthy publisher confirm; the record stays `PENDING`/`RETRY`/`IN_FLIGHT` and gets reclaimed per lease/backoff.
5. Restart RabbitMQ and verify the outbox eventually marks `SENT` and Billing creates the invoice.
6. Reconcile `eventId` in the source DB against the marker in Billing.

If the order API fails whenever RabbitMQ is down because code requires a broker connection before writing to the DB, the architecture **has not decoupled the source transaction from the relay** properly.

### 11.3. Experiment B — Outbox Insert Fails, Order Rolls Back

1. In an isolated test DB, inject a controlled fault making the outbox insert fail right after the orders insert.
2. Call `createOrder` via the `@Transactional` bean.
3. Verify **no order exists** and **no outbox event exists** for that request.
4. No `OrderCreated` message appears because the relay polls only committed rows.
5. Remove the fault, retry, and verify a normal transaction succeeds.

For example, a test-only PostgreSQL trigger can throw on outbox insert, though **never** deploy fault triggers into production schemas. The goal is proving **both INSERTs share the exact same transaction manager**.

### 11.4. Experiment C — Relay Crashes After Claim

1. Start with a `PENDING` outbox row.
2. Let the relay `claimOne` into `IN_FLIGHT`.
3. Stop the relay before `sendAndConfirm`.
4. Wait for the lease to expire against the DB test clock.
5. Restart the relay; it reclaims with a **new `claim_token`**.
6. The message publishes after recovery with **the same event ID**.

**Never rely on in-memory Spring Retry state as the record of publish intent:** a process crash wipes all in-memory state. The outbox row is the durable state across restarts.

### 11.5. Experiment D — Broker Accepts Event, Relay Crashes Before `SENT`

1. Publish an event and wait for broker confirm (or inject a fault right after confirm).
2. Kill the relay **before calling `markSent`**.
3. The outbox row stays `IN_FLIGHT` until its lease expires.
4. Another relay reclaims and publishes the same payload/event ID again.
5. Billing may receive **two deliveries**, yet `billing_invoices` contains **one invoice** thanks to `processed_events`.

If the test only checks `invoice count = 1` without proving two deliveries occurred, add an **application dedup counter** or listener invocation count to distinguish "no duplicate arrived" from "duplicate was properly blocked".

### 11.6. Experiment E — Lost Consumer ACK After DB Commit

1. Let Billing commit the marker and invoice.
2. Drop the consumer's connection/channel before the broker receives ACK in a controlled fault test.
3. RabbitMQ redelivers the message.
4. Billing sees the existing marker, skips the business effect, and returns normally.
5. The broker receives ACK on the redelivery; no second invoice is created.

Never place Billing's DB commit **after** consumer ACK. ACKing early before a DB rollback lets the broker drop the message so the invoice is never created.

### 11.7. Experiment F — Missing Exchange or Wrong Routing

To test mandatory returns, keep `orders.events` present and publish with an **unbound routing key** in a **test publisher/config**. With `mandatory=true`:

- The broker sends `312 NO_ROUTE` followed by confirm ACK.
- The relay classifies `UNROUTABLE` and marks the row `BLOCKED`, never `SENT`.
- Once the binding/config is fixed, an operator authorizes controlled retry/replay.
- Verify Billing receives the event with the same event ID.

When publishing to a **non-existent exchange**, RabbitMQ typically closes the channel with `404 NOT_FOUND`; that is **not** a `NO_ROUTE` return. Never lump both topology errors under "RabbitMQ is down".

### 11.8. Experiment G — Multiple Relay Replicas

1. Run two relay processes connected to the **same source PostgreSQL**.
2. Seed 50 `PENDING` outbox rows.
3. Log `claim_token`/workerId on every attempt in test logs.
4. Verify `FOR UPDATE SKIP LOCKED` prevents **two transactions from claiming the same row concurrently**.
5. Intentionally let a lease expire while the older worker stalls.
6. A newer worker reclaims; the older worker receives a late confirm and calls `markSent` with its old token.
7. Verify the older worker's update affects **0 rows**, leaving the newer attempt's state intact.
8. Even with fencing active, **duplicate publishes can still happen**; Billing deduplication is the final guard.

### 11.9. Experiment H — Poison Payload

1. In the lab, insert/emit an event payload with an invalid schema version or unparseable JSON.
2. The relay can still publish and receive broker confirm; the outbox may reach `SENT`.
3. The listener classifies a permanent failure and rejects without requeue.
4. The message enters `billing.orders.invalid` when DLX/binding are configured.
5. Inspect DLQ depth, reason/`x-death`, and the original event.
6. Fix data/schema via an **approved replay workflow**, never swallowing the error and ACKing.

**Never delete events from the DLQ immediately upon failure.** The DLQ holds forensic evidence of unprocessed events and needs retention and access controls.

## 12. Testcontainers and Integration Testing

Mocking `RabbitTemplate` unit-tests logic like "if confirm ACK, mark `SENT`", yet **cannot prove** real PostgreSQL rollbacks, broker mandatory returns, or consumer ACK/redelivery. Use **real PostgreSQL + RabbitMQ** in Testcontainers for critical invariants.

### 12.1. Integration Test Skeleton

Example using Testcontainers **1.x**, Spring Boot Test, and JUnit Jupiter:

```java
@Testcontainers
@SpringBootTest
class OutboxEndToEndIT {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
            new PostgreSQLContainer<>(
                    DockerImageName.parse("postgres:16-alpine"));

    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer(
                    DockerImageName.parse("rabbitmq:4.1-management"));

    @DynamicPropertySource
    static void containers(DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add(
                "spring.datasource.username", POSTGRES::getUsername);
        registry.add(
                "spring.datasource.password", POSTGRES::getPassword);

        registry.add(
                "spring.rabbitmq.host", RABBIT::getHost);
        registry.add(
                "spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add(
                "spring.rabbitmq.username", RABBIT::getAdminUsername);
        registry.add(
                "spring.rabbitmq.password", RABBIT::getAdminPassword);
    }

    @Autowired OrderCommandService orders;
    @Autowired JdbcTemplate jdbc;

    @Test
    void orderAndEventEventuallyCreateOneInvoice() {
        UUID orderId = UUID.randomUUID();
        OrderCreatedEvent event =
                orders.createOrder(orderId, 125000, "VND");

        await().atMost(Duration.ofSeconds(20))
                .untilAsserted(() -> {
                    String state = jdbc.queryForObject("""
                        SELECT state
                        FROM outbox_events
                        WHERE id = ?
                        """, String.class, event.eventId());

                    Integer count = jdbc.queryForObject("""
                        SELECT count(*)
                        FROM billing_invoices
                        WHERE order_id = ?
                        """, Integer.class, orderId);

                    assertThat(state).isEqualTo("SENT");
                    assertThat(count).isEqualTo(1);
                });
    }
}
```

Additional imports needed: `org.junit.jupiter.api.Test`, `org.springframework.boot.test.context.SpringBootTest`, `org.springframework.beans.factory.annotation.Autowired`, `org.springframework.test.context.DynamicPropertySource`/`DynamicPropertyRegistry`, `org.testcontainers.containers.PostgreSQLContainer`/`RabbitMQContainer`, `org.testcontainers.junit.jupiter.Container`/`Testcontainers`, `org.testcontainers.utility.DockerImageName`, `org.springframework.jdbc.core.JdbcTemplate`, `java.time.Duration`, `java.util.UUID`, Awaitility `await`, and AssertJ `assertThat`.

**Requirements for running in a real project:**

- The Spring test context must include the Orders, Outbox relay, Billing, and `MessagingConfig` beans defined in this lesson.
- SQL migrations from Section 4 must run automatically (Flyway/Liquibase) **before tests execute**.
- The broker must declare exchanges–bindings–queues at app startup.
- `@EnableScheduling` must be active for end-to-end tests; isolated repository tests can use a separate profile so the relay does not steal rows.
- Testcontainers 2.x changes module/package names; pick versions matching your BOM.
- For parallel test runs, use **isolated DB/schemas and queue namespaces** so tests do not wipe each other's tables/queues.
- `RabbitMQContainer` and `PostgreSQLContainer` require an active container runtime in CI.

**Never replace `Awaitility` with `Thread.sleep(5000)`.** Broker/relay/consumer execution is asynchronous; wait on real conditions with a bounded timeout. Pair `count=1` with actual redelivery tests to prove idempotency under failures.

### 12.2. Unit Tests for State Transitions

Alongside integration tests, isolate the publisher/transport layer or use controlled mocks to cover this table:

| Simulated Input | Expected Outbox State |
|---|---|
| Confirm ACK, no returned message | `SENT` |
| Confirm ACK, with `NO_ROUTE` | `BLOCKED` |
| Negative confirm | `RETRY`, increments attempts; `BLOCKED` after budget |
| Confirm timeout | `RETRY` with reason `UNKNOWN`; `eventId` unchanged |
| DB `markSent` error | Row not yet `SENT`; reconciled/retried |
| Old worker uses expired claim token | 0 rows updated; never overwrites newer token |
| Claimed worker crashes | Lease expires, job reclaimed |
| Consumer handles same `eventId` twice | One invoice, one marker |
| Malformed JSON payload | Listener error/DLQ, no invoice written |
| Broker down during source commit | Order + outbox still commit |

For retry/lease logic, use a **test clock / DB time** or short test leases instead of making every test sleep 60 seconds.

### 12.3. Testing the Source Transaction Manager

Unit tests with a mocked `JdbcTemplate` cannot prove two SQL statements roll back together. Real-DB tests must intentionally fail the outbox insert after the orders insert and verify:

```sql
SELECT count(*)
FROM orders
WHERE id = 'b0375d03-09cb-43f3-9933-1ef27e06c0cc';

SELECT count(*)
FROM outbox_events
WHERE aggregate_id = 'b0375d03-09cb-43f3-9933-1ef27e06c0cc';
```

Both counts must equal 0 after rollback. Note that annotating the test method itself with `@Transactional` so the test framework rolls back afterward can **mask a missing transaction boundary in the service**; control test transactions explicitly and query from an independent transaction/connection after calling the service.

## 13. Performance: Scaling the Relay Without Breaking Invariants

Polling one row every 500 ms makes the lab clear, yet **does not scale to thousands of messages per second**. When scaling:

1. Claim bounded batches sized to **available worker slots**.
2. Send multiple attempts using `CorrelationData.getFuture().whenComplete(...)` instead of blocking per confirm.
3. Cap in-flight publishes with a `Semaphore` or bounded executor; never accumulate unbounded futures and payloads in RAM.
4. Keep confirm/return callbacks fast, offloading DB updates to a bounded worker pool if callback threads are latency-sensitive.
5. Set lease duration longer than expected publish/confirm/DB-update time, paired with a watchdog/circuit breaker for stuck attempts.
6. Never claim 1,000 rows and hold them `IN_FLIGHT` when the publisher only has 20 slots.
7. When the broker stops confirming, slow/pause claiming so the pending outbox creates **visible backpressure** instead of crashing the JVM.
8. Add appropriate indexes, retention/archiving, and pagination as the outbox grows.

### 13.1. In-Flight Window and Confirm Latency

In a reasonably steady-state system:

\[
L \approx \lambda \times W
\]

At a target throughput of `1,000 publishes/sec` and mean confirm RTT of `0.1 seconds`, average in-flight count is ~`100`. To absorb bursts, try windows of 128/256 and benchmark—**there is no single default suitable for every cluster/queue type**.

**Model limits:** the formula uses the **mean**, not p95, to estimate average \(L\). Confirm timeouts or network outages violate steady-state assumptions; never compensate by opening an unbounded window. Quorum queues, replication, disk fsyncs, and network hops all affect confirm RTT.

### 13.2. One Publish Attempt Always Has Two IDs

```text
Business eventId = E-501  (stays constant)

Attempt 1:
  CorrelationData.id = A-1
  broker ACKs yet relay crashes

Attempt 2:
  CorrelationData.id = A-2
  broker ACKs and outbox marks SENT

Billing sees eventId E-501 twice -> applies business effect once
```

**Never use `CorrelationData` attempt ID as a deduplication key**: it changes on every retry. Conversely, never reuse one `CorrelationData` instance across multiple in-flight publishes; you will lose per-attempt confirm correlation.

### 13.3. Outbox Polling with Per-Aggregate Ordering

`FOR UPDATE SKIP LOCKED` favors concurrency/throughput; it **does not guarantee version-ordered publishing** if one event retries while a later event is ready. When business rules need ordering:

- Claim only the next pending version per `aggregate_id`.
- Or partition work by aggregate hash so each order goes through one sequential lane.
- Or let the consumer track `aggregateVersion` / checkpoints and reject or defer out-of-order events.
- Never rely solely on RabbitMQ FIFO across multiple consumers, retries, DLQs, or redeliveries.

**Never lock the entire outbox table** for ordering at high throughput. Choose the narrowest ordering boundary needed: **queue-wide**, **per-order**, or **state transitions per aggregate**.

### 13.4. Polling Outbox vs. CDC

| Relay Approach | Pros | Trade-Offs |
|---|---|---|
| **SQL Polling + `SKIP LOCKED`** | Straightforward with Spring JDBC, explicit retry control, easy lab/debugging | Adds DB query load, needs leases/backoff/cleanup, latency tied to poll interval |
| **CDC from WAL (e.g., Debezium outbox pattern)** | Cuts polling, captures committed changes from DB log | Must operate CDC connectors, outbox event routers, offset recovery, delivery semantics, replication permissions |
| **Direct publish inside DB transaction** | Short code | **Not atomic between DB and RabbitMQ**; cannot replace transactional outbox |
| **AMQP transactions/confirms alone** | Reveals broker outcome | Does not close the source-DB dual-write gap |

CDC **does not create end-to-end exactly-once semantics** or remove consumer idempotency. Depending on pipeline recovery and offset commits, duplicates still happen. For this lab, simple polling makes every step explicit.

## 14. Retries, Dead-Lettering, and Lifecycle of Failed Events

### 14.1. Two Distinct Retry Loops Not to Mix

**Publisher relay retry** runs **before a healthy publish confirmation**:

```text
PENDING -> IN_FLIGHT -> RETRY -> IN_FLIGHT -> SENT
                             \
                              -> BLOCKED
```

**Consumer retry** runs after the message **is already in RabbitMQ** and Billing fails:

```text
RabbitMQ work queue -> Billing listener -> transient failure
                         |
                         +-- bounded retry/backoff
                         |
                         +-- exhausted -> DLQ
```

The two retry loops have **different identities and metrics**. An event can be `SENT` in the outbox while sitting in Billing's DLQ. Never revert an outbox row back to `RETRY` just because Billing failed downstream: handle downstream recovery separately to avoid pointless duplicate publishes.

### 14.2. Error Classification

| Failure | Typical Handling | What to Avoid |
|---|---|---|
| Brief RabbitMQ disconnect | Relay backoff/`UNKNOWN` retry preserving event ID | Hot retries, deleting outbox rows |
| Broker confirm timeout | `UNKNOWN`; wait for recovery and retry idempotently | Assuming the broker never received it |
| Non-existent exchange | Fix topology; `BLOCKED` or bounded retry post-fix | Infinite retries on 404 |
| Exchange exists yet wrong route | Mandatory return, `BLOCKED`/quarantine | Marking `SENT` solely from ACK |
| Malformed JSON at consumer | Permanent failure, reject without requeue to DLQ | Infinite requeue loop |
| Transient Billing DB failure | Bounded retry with backoff | Early ACK losing the event |
| Data violates business rules | Reject/quarantine and audit | Swallowing exceptions and ACKing unprocessed work |
| Duplicate `eventId` | No-op, ACK delivery | Creating a duplicate invoice |
| DLQ target unavailable | Per broker policy; alert and remediate | Assuming dead-lettering is always lossless |

### 14.3. Responsible Replay

After fixing a consumer schema or bug, DLQ replay should:

1. Verify the root cause is resolved.
2. Select an **inventory of approved event IDs** instead of blindly replaying the entire production DLQ.
3. **Preserve original `eventId` and business facts**; alter payloads only via versioned, audited migrations.
4. Republish via valid routing with mandatory returns/confirms and track outcomes.
5. Let the consumer deduplicate, or use a new consumer namespace when rebuilding projections.
6. Monitor processed counts, duplicate skips, fresh DLQ items, and data discrepancies.
7. Delete/archive DLQ items only after confirming business completion and retention compliance.

**Never delete production `processed_events` markers** just to force reprocessing while the prior side effect remains—that can create a second invoice or re-invoke an external provider.

### 14.4. Recovering `BLOCKED` Outbox Rows

`BLOCKED` signals a publish intent awaiting investigation, not a discarded event. Once an operator fixes exchanges/bindings or credentials:

```sql
-- Run ONLY for the specific event ID inspected after fixing root cause.
UPDATE outbox_events
SET state = 'RETRY',
    next_attempt_at = now(),
    claim_token = NULL,
    lease_until = NULL,
    last_error = NULL
WHERE id = 'e83c339f-b7b6-49a7-b1db-2f74974ab29a'
  AND state = 'BLOCKED';
```

In production, require authorization, audit logs, change tickets, and `eventId` tracking. Never force `SENT` or active `IN_FLIGHT` rows back to `RETRY` blindly via SQL because another worker may be processing them.

## 15. Observability: Seeing Both "DB Committed" and "Broker Received"

### 15.1. Recommended Metrics

| Metric | Operational Meaning |
|---|---|
| `app.outbox.pending.count` | `PENDING`/`RETRY` records waiting to publish |
| `app.outbox.inflight.count` | Records currently claimed by relays and unfinished |
| `app.outbox.expired_lease.count` | `IN_FLIGHT` rows past lease; signals relay crash/stall |
| `app.outbox.blocked.count` | Events requiring operator intervention |
| `app.outbox.oldest_pending.age` | Age of oldest unpublished intent, measured **from DB `created_at`** |
| `app.outbox.publish.confirm.duration` | Duration from publish attempt to confirm |
| `app.outbox.publish.outcome.total` | Distinct counts of `ACK`/`NACK`/`UNROUTABLE`/`UNKNOWN` |
| `app.outbox.publish.retry.total` | Retry attempt counts and reasons |
| `app.billing.event.duplicates.total` | Deliveries skipped by consumer because `eventId` was already processed |
| `app.billing.business.commits.total` | Successful business invoice commits |
| RabbitMQ ready/unacked, consumer count, ACK rate | Whether broker and listeners are making progress |
| `billing.orders.invalid` depth | Poison/permanent errors needing investigation |
| End-to-end age | From Order DB commit/`occurredAt` to Billing DB commit |

**Never attach `eventId`, `orderId`, `attemptId`, or payloads to metric labels**: cardinality explodes. Put IDs in logs/traces with PII controls and trace sampling.

### 15.2. SQL Queries for Outbox Backlog Alerts

```sql
SELECT state, count(*) AS events
FROM outbox_events
GROUP BY state
ORDER BY state;

SELECT extract(epoch FROM (now() - min(created_at)))
       AS oldest_unsent_age_seconds
FROM outbox_events
WHERE state IN ('PENDING', 'RETRY', 'IN_FLIGHT', 'BLOCKED');

SELECT count(*) AS expired_leases
FROM outbox_events
WHERE state = 'IN_FLIGHT'
  AND lease_until < now();

SELECT id, attempts, last_error, created_at
FROM outbox_events
WHERE state = 'BLOCKED'
ORDER BY created_at
LIMIT 50;
```

Good alerts state business impact:

- **Critical:** oldest unsent event breaches SLO even when RabbitMQ queue depth is 0 (bottleneck upstream of broker).
- **Warning:** NACK/confirm timeouts/`UNKNOWN` outcomes spike alongside outbox retries.
- **Critical:** `BLOCKED` outbox rows exist for critical unprocessed business events.
- **Warning:** `expired_leases` rising, indicating relay crashes, short leases, or stuck DB transactions.
- **Critical:** Billing consumer ACK rate drops to 0 while queue ready grows or business age breaches SLO.
- **Warning:** unusual spike in DLQ depth or duplicate skips after a network outage or rolling deploy.

### 15.3. Defining Latency Correctly

```text
Orders transaction COMMIT
     |
     +------ outbox waiting / polling lag -------+
                                                 |
                                           publish attempt
                                                 |
     +------ RabbitMQ confirm latency -----------+
                                                 |
                                           broker ready/consumer
                                                 |
     +------ listener + Billing DB commit -------+
                                                 |
                                           business complete
```

**Publisher confirm latency** does not equal **queue waiting time** or **end-to-end business latency**. If the outbox relay goes down, RabbitMQ shows zero backlog while orders still wait for invoices. Always monitor **outbox pending age** alongside RabbitMQ ready/unacked and Billing commit latency.

### 15.4. Structured Logging and Tracing

Target log fields:

```text
service=orders-relay
eventId=e83c339f-b7b6-49a7-b1db-2f74974ab29a
attemptId=ffa1056e-c9e2-4b9c-ae98-6771f11f61f7
claimToken=521ce635-f5a5-4d12-924d-83491d1f0a41
exchange=orders.events
routingKey=orders.created
outcome=UNKNOWN
reason=PUBLISH_CONFIRM_TIMEOUT
retryAfterSeconds=32
```

This is an **application-defined log format**, not a default Spring Rabbit log line. Never log full payloads or PII. Distributed tracing over AMQP headers can link Orders API → relay → Billing, provided trace context is persisted across minutes in the outbox and parent/linked spans follow your tracing conventions.

## 16. Data, Permissions, and Retention

A transactional outbox ensures publish intents aren't forgotten, yet the outbox itself is a **data store** requiring governance.

### 16.1. Least Privilege

- Orders needs SQL privileges only on `orders` and `outbox_events` in its own DB.
- Billing needs privileges only on `processed_events` and `billing_invoices` in Billing's DB.
- Orders' RabbitMQ publisher needs **write permission on the target exchange**; Billing needs **read permission on its queue**; topology `configure` permissions can belong to IaC/admin roles.
- DLQ replay, editing `BLOCKED` rows, and changing routes require dedicated operator permissions, auditing, and approval.
- Enforce TLS, secret managers, and credential rotation for both PostgreSQL and RabbitMQ; never commit real credentials to Git.

### 16.2. Avoid Retaining Sensitive Payloads Indefinitely

Outbox `payload` often contains business data. For payment details, PII, or sensitive content:

- Minimize payloads to what consumers need, preferring IDs/references and approved fields.
- Encrypt at rest and restrict read access per organizational policy.
- Define separate retention rules for `SENT`, `BLOCKED`, DLQ, and `processed_events`.
- Never delete `PENDING`/`RETRY` records just because they look "old"; they represent unfinished intents.
- Archive/purge `SENT` rows in small audited batches; keep deduplication markers long enough to cover replays and late duplicates.
- Monitor table bloat and index health at scale: autovacuum, disk space, and backups.

### 16.3. Limits of `eventId` Dedup Retention

If consumers purge `processed_events` too early and later replay the same `eventId` from an archive/DLQ, it can re-apply. Therefore **marker retention must cover the entire window in which an event can reappear**, or the business effect itself must enforce a permanent unique/idempotency constraint.

Invoicing or charging workflows with external side effects require an idempotency key at the **external payment provider** as well, not solely a local DB marker.

## 17. Production Deployment Checklist

- [ ] Every order mutation and outbox event writes inside the **same database transaction**, sharing one `DataSource` and transaction manager.
- [ ] Every event carries an immutable `eventId`, `schemaVersion`, `aggregateVersion`, and valid payload.
- [ ] Source API enforces idempotency when HTTP clients retry.
- [ ] Outbox claims are atomic using `FOR UPDATE SKIP LOCKED` or equivalent multi-worker coordination.
- [ ] Workers use `claim_token`, leases, and **fenced updates** so stale attempts never overwrite newer state.
- [ ] Claim transactions **commit before publishing**, never holding row locks while waiting on the broker.
- [ ] Relays never claim more rows than their bounded publish slots can safely handle.
- [ ] `RabbitTemplate` enables correlated confirms, mandatory returns, durable topology, and persistent messages per policy.
- [ ] Only `ACK + no return` marks `SENT` under the tested routing contract.
- [ ] `NO_ROUTE`, NACK, channel errors, and timeouts are classified distinctly; `UNKNOWN` is never treated as guaranteed unsent.
- [ ] Retries use backoff, jitter/caps, and `BLOCKED` rows are monitored.
- [ ] Broker reconnects, circuit breakers, lease watchdogs, and crash recovery are tested.
- [ ] `@RabbitListener` consumers write DB idempotency markers **in the same transaction** as business updates.
- [ ] Consumer ACKs happen after business commit; no early ACK, no false assumption of exactly-once delivery.
- [ ] Transient/permanent errors are separated with bounded retries and a valid DLQ/quarantine.
- [ ] `processed_events` retention covers the full replay/duplicate horizon.
- [ ] Per-aggregate ordering guards exist if required by the domain.
- [ ] Integration tests verify rollback, crash before/after publish, lost confirms, redeliveries, and concurrent claims.
- [ ] Dashboards track oldest outbox age, blocked count, confirm latency/outcomes, queue ready/unacked, Billing commits, and DLQ depth.
- [ ] Runbooks exist for safe replay, fixing `BLOCKED` rows, backups, and incident auditing.

## 18. Misconceptions to Avoid

| Misconception | Reality |
|---|---|
| "`@Transactional` around `save` + `convertAndSend` makes DB and RabbitMQ atomic." | A DB transaction does not cover the broker. |
| "Publisher confirm proves Billing created the invoice." | It is only a broker signal to the publisher. |
| "Outbox guarantees each event is published exactly once." | Relays can retry across an ACK/DB-update crash gap, creating duplicates. |
| "Mint a new event ID on retry to avoid duplicate-request errors." | Prevents consumers from deduplicating the same business event. |
| "Mark `SENT` whenever `RabbitTemplate.send` throws no exception." | `send` can return before confirm; inspect confirms and returns. |
| "Confirm timeout proves the broker never got it." | It is `UNKNOWN`; the broker may already have persisted it. |
| "Claiming a row and holding the DB transaction during broker wait is safest." | Holds locks too long, hurting contention and risking pool exhaustion. |
| "`SKIP LOCKED` guarantees events never send twice." | Only prevents concurrent claiming; lease expiry/crashes still allow duplicates. |
| "Lease expiry proves the old worker stopped." | Workers can stall and resume later; use fencing tokens. |
| "Outbox `SENT` means the workflow finished." | The consumer may not have processed it yet or sent it to the DLQ. |
| "Billing's unique `eventId` automatically makes external APIs idempotent." | External side effects require their own idempotency. |
| "Adding infinite retries resolves all errors." | Permanent poison/schema/config errors cause retry storms. |
| "Every message reaches the right queue whenever publisher ACK arrives." | Account for mandatory returns and alternate exchanges. |
| "Queue ready = 0 proves all invoices committed." | Messages may have been delivered, DLQ'd, expired, or dropped. |
| "CDC automatically gives end-to-end exactly-once." | Connector recovery/offsets can still emit duplicates; consumers must stay idempotent. |
| "Once a bug is fixed, just delete `processed_events` and replay." | Can trigger duplicate side effects on already-committed data. |

## 19. Self-Check Questions

1. Why does standard `@Transactional` fail to make order insert and RabbitMQ publish atomic?
2. Which two records must commit in the same DB transaction for a transactional outbox?
3. How do `eventId`, `CorrelationData.id`, and `claimToken` differ?
4. If the broker accepted an event yet the relay crashed before marking `SENT`, what can happen on recovery?
5. What problem does `FOR UPDATE SKIP LOCKED` solve across multiple relay replicas?
6. Why shouldn't the claim transaction stay open while waiting for broker confirms?
7. Why are leases needed, and where can a lease not replace idempotency?
8. When an older worker tries to update a row already reclaimed by a newer worker, which SQL predicate stops the overwrite?
9. Should an ACK accompanied by a mandatory return be marked `SENT`?
10. Should a broker confirm timeout be classified as `NACK`, `SUCCESS`, or `UNKNOWN`?
11. Why must the business `eventId` stay constant across all retries?
12. When Billing committed the invoice yet lost the consumer ACK, what should it do on redelivery?
13. Which two statements must share a transaction in Billing so the marker never blocks unfinished business work?
14. Must `orders` and `processed_events` share the same database in microservices?
15. An event with `aggregateVersion` 3 arrives before version 2: can `eventId` deduplication catch the gap?
16. At which layer of the workflow do `BLOCKED` and DLQ differ?
17. How do outbox polling and CDC differ operationally and in delivery guarantees?
18. Which metrics reveal bottlenecks upstream of the broker even when RabbitMQ queue depth is zero?
19. Why does `processed_events` retention affect replays months later?
20. Which minimum fault-injection scenarios must be tested to prove an outbox works under failures?

**Suggested Answers:** (1) DB and broker commit independently. (2) Order state and outbox intent. (3) Business event, attempt correlation, and claim ownership. (4) Retry and duplicate publish. (5) Non-blocking distributed claiming. (6) Avoid holding DB locks across slow network I/O. (7) Recovers rows after crashes yet cannot stop duplicate publishes. (8) `WHERE id=? AND claim_token=? AND state='IN_FLIGHT'`. (9) No; unroutable message. (10) `UNKNOWN`. (11) So consumers can deduplicate. (12) Skip effect, return normally to ACK. (13) Marker insert and invoice insert. (14) No; each service owns its own DB, shared only in the lab. (15) No; requires version checkpoints/ordering policies. (16) `BLOCKED` sits on the producer relay; DLQ sits on the consumer/broker side. (17) Poll queries/leases vs. WAL connectors/offsets. (18) Oldest outbox pending age, blocked count, retries, confirm timeouts. (19) Purging markers too early lets replays re-apply old events. (20) DB rollback, broker down, crash after confirm, lost confirms, consumer ACK loss, concurrent reclaim.

## 20. Summary

A **transactional outbox** is a reliable way to keep **event publishing intents** synchronized with PostgreSQL data mutations without assuming RabbitMQ can commit atomically with the database. The business service writes `orders` and `outbox_events` **in the same transaction**; a relay claims committed rows, publishes via `RabbitTemplate`, awaits correlated confirms and mandatory returns, and only then marks `SENT`. Indeterminate outcomes are retried safely with **the `eventId` preserved**.

Downstream, `@RabbitListener` must never treat publisher ACK as proof of business completion. Billing writes its `processed_events` marker and business update inside **one DB transaction**, ensuring multiple deliveries still create at most one invoice. Leases, `SKIP LOCKED`, and claim tokens coordinate multiple relays without eliminating all duplicates; **consumer idempotency remains mandatory**.

A lab is complete not when only the happy path works, but when failure windows are proven: **DB rollback, broker outage, crash before/after publish, confirm timeout, consumer ACK loss, DLQ, and concurrent reclaim**. Observability must span outbox pending age, RabbitMQ ready/unacked, and downstream business commits so bottlenecks are diagnosed at the exact layer where they occur.

### References

- [Spring AMQP — RabbitTemplate and Publisher Confirms/Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData`, publish ACK/NACK, returned messages, and send APIs.
- [Spring AMQP — Annotation-driven Rabbit Listener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): `@RabbitListener`, conversion, ACKs, and listener containers.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): DB transaction boundaries and proxy-based `@Transactional`.
- [PostgreSQL — SELECT Locking Clause](https://www.postgresql.org/docs/current/sql-select.html): `FOR UPDATE SKIP LOCKED` and lock behavior.
- [PostgreSQL — UPDATE / RETURNING](https://www.postgresql.org/docs/current/sql-update.html): atomic claims and fenced state updates.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): distinguishing the two ACKs and indeterminate outcomes.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject/requeue, dead-letter routing, and policies.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): confirms, retransmissions, durability, and failure handling.
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): integration testing with real databases.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): integration testing with real RabbitMQ.
- [Debezium — Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html): CDC alternative to polling relays, event routing, and duplicates.
