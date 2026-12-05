# Designing Manual ACK Around Business Transaction Completion

> **Chapter:** Hands-On Practice. In the **SPRING_AMQP** module, we use `RabbitTemplate` to publish messages through exchanges, queues, and bindings, and `@RabbitListener` to process them asynchronously. This lab combines **manual acknowledgement**, **Spring `@Transactional`**, **idempotent inbox deduplication**, **retry/DLX/DLQ**, **Testcontainers**, and broker observability. The goal is to prove ACK is sent **only after the business transaction commits**, while keeping the system correct if the consumer crashes between DB commit and ACK.

## 1. Learning Outcomes

After this lab, learners can:

1. Distinguish **consumer ACK** from **publisher confirm**, and explain why ACKing before DB commit is wrong.
2. Configure `SimpleRabbitListenerContainerFactory` with `AcknowledgeMode.MANUAL`, bounded `prefetch`, and a `@RabbitListener` accepting `Channel`.
3. Call `basicAck(tag, false)` exactly once on the **channel that received the delivery**, after a `@Transactional` service returns normally.
4. Classify failed messages: invalid payloads, transient database failures, and ACK failures caused by channel/connection drops.
5. Use an **inbox unique key** and DB transaction to prevent deducting inventory twice on broker redelivery or duplicate producer publishes.
6. Route unprocessable messages to a DLQ in a controlled way without creating an infinite `basicNack(..., requeue=true)` loop.
7. Test **"DB commit succeeded yet ACK did not reach the broker"**, proving redelivery produces no duplicate side effects.
8. Use RabbitMQ Management/Prometheus and business metrics to inspect ready, unacked, ACK, DLQ, and duplicate counts.

**Lesson Scope:** examples use RabbitMQ **AMQP 0-9-1** and Spring AMQP `spring-rabbit`, not native AMQP 1.0 or the RabbitMQ Stream protocol. The lesson targets **Spring Boot 3.x** for illustrative dependencies/properties; when migrating to Boot 4.x, verify the new starter/namespace names rather than copying old names blindly.

## 2. Scenario: Receiving `OrderPlaced` and Reserving Inventory

The order service publishes `OrderPlaced` to direct exchange `shop.events` with routing key `order.placed`. Queue `inventory.order-placed.q` delivers to the Inventory Service. The listener will:

- Parse and validate the payload.
- Invoke a service executing **one PostgreSQL transaction**: insert the inbox marker `(consumer_name,event_id)` and reserve inventory for `orderId`/`sku`.
- Only after the transaction **commits successfully**, send `basicAck` to RabbitMQ.
- On invalid payloads or business conflicts, **reject without requeue** to dead-letter.
- On transient DB errors, **nack without requeue to DLQ/quarantine** in the lab to avoid a hot loop; production can add delayed retry queues with bounded attempts.

```mermaid
flowchart LR
    P["Order Service<br/>RabbitTemplate"] --> E["shop.events<br/>direct"]
    E -->|"order.placed"| Q[("inventory.order-placed.q")]
    Q --> C["@RabbitListener<br/>MANUAL ACK"]
    C --> S["@Transactional<br/>InventoryService"]
    S --> I[("consumer_inbox<br/>unique eventId")]
    S --> DB[("inventory_stock<br/>inventory_reservations")]
    C -->|"basicAck after commit"| Q
    C -->|"basicReject / basicNack requeue=false"| X["shop.dlx"]
    X --> F[("inventory.order-placed.dlq")]
```

### 2.1. Example Event Payload

```json
{
  "eventId": "9d70f98b-8b45-4bdd-8eaa-32f746c4fc65",
  "orderId": "ORD-2026-0042",
  "sku": "SKU-RED-XL",
  "quantity": 2
}
```

`eventId` is generated once by the **producer** per business event and kept unchanged across publish retries. `orderId` identifies the order; combining `(order_id,sku)` provides an extra business guard if a producer accidentally mints a **different event ID** for the same operation. Never use `deliveryTag`, `consumerTag`, or the `redelivered` flag as a business idempotency key.

### 2.2. What Does an ACK Guarantee Here?

**Consumer `basicAck`** tells the broker that the delivery on this channel was handled by the consumer and may be removed from the queue. ACK is **not** a PostgreSQL commit command.

**Publisher confirm** means RabbitMQ accepted responsibility for a publish per queue type/configuration. A producer receiving a publisher confirm **does not** mean the Inventory Service updated stock.

**DB commit** confirms the transaction completed in PostgreSQL, yet it **does not automatically ACK** the message in RabbitMQ.

```mermaid
sequenceDiagram
    participant P as Order Service
    participant B as RabbitMQ
    participant L as @RabbitListener MANUAL
    participant S as InventoryService @Transactional
    participant DB as PostgreSQL
    P->>B: Publish OrderPlaced E42
    B-->>P: Publisher confirm ACK
    B->>L: basic.deliver E42 (tag=7)
    L->>S: reserve(event E42)
    S->>DB: BEGIN; inbox INSERT; reserve stock
    DB-->>S: COMMIT
    S-->>L: APPLIED / DUPLICATE
    L-->>B: basic.ack(7, multiple=false)
```

**Correct ACK placement:** after the transactional service call **has returned**, with **no uncommitted outer DB transaction** wrapping the listener. Section 5 explains why.

## 3. Two Timelines: ACK Before vs. ACK After Commit

### 3.1. Anti-Pattern: ACKing Before DB Mutation

```java
// WRONG: if the JVM crashes after ACK, the message may be lost from the queue.
@RabbitListener(
    queues = "inventory.order-placed.q",
    containerFactory = "manualAckListenerFactory")
public void unsafe(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    channel.basicAck(tag, false);  // Too early!
    inventoryService.reserve(parse(message));
}
```

If the broker receives the ACK and then the JDBC transaction rolls back, the queue no longer has the message to retry. That creates an **at-most-once processing attempt** in that failure window, risking lost business work.

### 3.2. ACKing After Commit Prevents Loss but Allows Duplicates

```text
T0  RabbitMQ delivers event E42, keeping it unacked.
T1  InventoryService starts the DB transaction.
T2  Inserts inbox + updates stock.
T3  PostgreSQL COMMIT succeeds.
T4  Listener sends basicAck(tag,false).
T5  Broker receives ACK and removes delivery from queue.
```

If the consumer crashes **before T3**, the DB rolls back, the broker requeues, and the next attempt executes normally. If it crashes **after T3 but before T5**, the DB **already committed** and the broker may still requeue: on redelivery, **the inbox detects a duplicate**, skips the mutation, and sends ACK.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant A as Consumer A
    participant DB as PostgreSQL
    participant C as Consumer B
    B->>A: Deliver E42
    A->>DB: Inbox insert + stock update, COMMIT
    DB-->>A: Commit OK
    Note over A,B: A crashes before basicAck or ACK is lost
    B->>B: Channel close → requeue E42
    B->>C: Redeliver E42
    C->>DB: Insert inbox E42 → conflict
    DB-->>C: Already processed
    C-->>B: basicAck
```

**Conclusion:** manual ACK + DB transaction **does not yield exactly-once delivery**. We design for **at-least-once delivery + idempotent side effects**. That is a realistic, verifiable guarantee.

## 4. Setting Up the Project and Lab Environment

A sample Maven/Spring Boot 3.x project layout:

```text
inventory-service/
├── pom.xml
└── src/
    ├── main/
    │   ├── java/com/example/inventory/
    │   │   ├── InventoryApplication.java
    │   │   ├── MessagingTopology.java
    │   │   ├── ManualAckConfiguration.java
    │   │   ├── OrderPlacedEvent.java
    │   │   ├── OrderPlacedListener.java
    │   │   ├── InventoryService.java
    │   │   └── InventoryExceptions.java
    │   └── resources/
    │       ├── application.yml
    │       └── schema.sql
    └── test/java/com/example/inventory/
        └── InventoryManualAckIT.java
```

These paths are a **reference structure for learners to create**, not files pre-created in this workspace. Non-public helper classes may share one lab file, though real projects should separate them by responsibility.

### 4.1. Maven Dependencies

Assuming `pom.xml` uses the **Spring Boot 3.x parent/BOM** and Java 17+:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.springframework.amqp</groupId>
        <artifactId>spring-rabbit-test</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>junit-jupiter</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>rabbitmq</artifactId>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.testcontainers</groupId>
        <artifactId>postgresql</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Spring AMQP/Testcontainers/Jackson versions must remain compatible under the BOM; this example does **not** illustrate mixing `spring-rabbit` 3.x modules with Spring Boot 4.x. `spring-boot-starter-amqp` in Boot 3.x targets RabbitMQ AMQP 0-9-1; Boot 4.x changed starter names, so check the docs for your exact version.

### 4.2. Lab `application.yml` Configuration

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    publisher-confirm-type: correlated
    publisher-returns: true
    listener:
      simple:
        acknowledge-mode: manual
  datasource:
    url: jdbc:postgresql://localhost:5432/inventory_lab
    username: inventory
    password: ${DB_PASSWORD:change-me-in-lab}
  sql:
    init:
      mode: always

management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

`guest/guest` fits **localhost/lab only** under RabbitMQ's default login restrictions. Production requires dedicated users/vhosts, least-privilege permissions, TLS, and a secret manager. `/actuator/prometheus` requires a Micrometer Prometheus registry when scraped; the lab logic does not depend on that endpoint.

When using Testcontainers, `application.yml` host/port/DB settings are **overridden via `@DynamicPropertySource`** in tests (Section 14). Learners do not need to hardcode random container ports.

### 4.3. Starting a Manual Test Environment

Learners can start lab RabbitMQ and PostgreSQL via Docker, or let Testcontainers manage containers during integration tests. If running manually, create database `inventory_lab` with table-creation permissions and enable RabbitMQ Management to inspect delivery states:

```bash
# Lab machine with Docker only; never run on production.
docker run -d --name rabbit-manual-ack \
  -p 5672:5672 -p 15672:15672 \
  rabbitmq:4.1-management

docker run -d --name postgres-manual-ack \
  -e POSTGRES_DB=inventory_lab \
  -e POSTGRES_USER=inventory \
  -e POSTGRES_PASSWORD=change-me-in-lab \
  -p 5432:5432 postgres:16
```

These two containers store non-persistent test data that disappears when removed. Never expose these ports to the Internet. Use `http://localhost:15672` locally to inspect queues/consumers/ACKs, but **never use Management UI "Get messages" to pull messages in production** as it can mutate queue state.

## 5. Designing the Transaction/ACK Boundary Before Writing Code

This is the trickiest requirement in the lab. Spring `@Transactional` can sit on a service, listener, repository, or outer advice; if you misunderstand **when the transaction actually commits**, you can call ACK before commit while believing your code is safe.

### 5.1. Chosen Pattern: Separate Transactional Service Bean

```text
@RabbitListener  (NO outer @Transactional wrapper)
  |
  |-- parse/validate envelope
  |
  |-- InventoryService.reserve(event)     <-- Spring proxy opens DB transaction
       |-- BEGIN
       |-- INSERT consumer_inbox
       |-- UPDATE inventory_stock
       |-- INSERT inventory_reservations
       |-- COMMIT
       '-- return APPLIED/DUPLICATE
  |
  '-- channel.basicAck(tag, false)         <-- AFTER service method returns
```

When a public `@Transactional` method on `InventoryService` is called through its **Spring proxy** from a different listener bean, the transaction interceptor commits **before returning to the caller**. Thus `basicAck` placed after `inventoryService.reserve(...)` respects the commit-before-ACK order.

This ordering **breaks silently** if:

- The listener itself has `@Transactional` wrapping the whole method so the transaction commits only **after the listener returns**.
- You configure a transaction advice/`transactionManager` on the listener container wrapping the callback.
- You call `this.reserve(...)` within the same bean, bypassing the Spring proxy.
- You invoke an `@Async` task and ACK before its future completes.
- The service opens another transaction, registers an async `TransactionSynchronization`, or performs side effects outside the DB.

In all those cases, you must redesign the boundary rather than simply moving `basicAck` to the bottom of the method.

### 5.2. Commit Boundary Table

| ACK Placement | DB State When ACK Is Called | Assessment |
| --- | --- | --- |
| Start of listener | Business logic has not started | **Wrong**, loses messages on crash |
| Mid-DB transaction | DB not yet committed; may roll back | **Wrong**, broker can delete before rollback |
| End of listener method **with outer `@Transactional`** | Transaction interceptor may not have committed yet | **Wrong unless commit ordering is guaranteed** |
| After calling `@Transactional` service **through proxy and returning** | Transaction committed or threw exception | **Correct for DB-only transactions like this lab** |
| Inside `afterCommit()` callback | DB just committed | Can work, but requires avoiding double ACK and managing thread/channel & callback errors |
| After an arbitrary `future.isDone()` | Future may have failed exceptionally; DB uncommitted | **Insufficient**; must verify successful completion and transaction boundary |

**"DB commit → ACK" is a deliberate trade-off:** duplicates can happen after a crash, yet messages are never lost before DB work finishes. Hence **inbox idempotency is mandatory**, not optional.

### 5.3. Why Not Rely on Two-Phase Commit?

RabbitMQ AMQP 0-9-1 transactions and PostgreSQL local transactions **do not form an atomic XA transaction together**. Spring transaction synchronization can coordinate steps, yet cannot eliminate every failure window across two resources. This lesson picks **local DB transaction + manual ACK + duplicate suppression**, which is straightforward to verify and operate. If you need to publish another event after DB commit, use a **transactional outbox** rather than publishing mid-transaction.

## 6. PostgreSQL Schema: Idempotency and Business Updates in One Transaction

Create `src/main/resources/schema.sql`:

```sql
CREATE TABLE IF NOT EXISTS inventory_stock (
    sku       VARCHAR(80) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE IF NOT EXISTS inventory_reservations (
    order_id    VARCHAR(120) NOT NULL,
    sku         VARCHAR(80) NOT NULL,
    quantity    INTEGER NOT NULL CHECK (quantity > 0),
    reserved_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (order_id, sku)
);

CREATE TABLE IF NOT EXISTS consumer_inbox (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      VARCHAR(120) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

-- Lab seed; ON CONFLICT allows test contexts to reinitialize safely.
INSERT INTO inventory_stock (sku, available)
VALUES ('SKU-RED-XL', 100)
ON CONFLICT (sku) DO NOTHING;
```

**Two layers of deduplication:**

| Guard | Key | Which Duplicate Does It Block? |
| --- | --- | --- |
| `consumer_inbox` | `(consumer_name,event_id)` | **Same event** redelivered by RabbitMQ or re-sent by the producer with the same ID |
| `inventory_reservations` | `(order_id,sku)` | Same **reservation command** re-emitted with a **different `eventId`** |

The inbox must use a **stable logical consumer name** such as `inventory-reservation-v1`, never a pod name or `consumerTag` that changes across restarts. If multiple distinct business consumers process the same event, `consumer_name` in the key lets each process independently.

In production, inbox retention must exceed every possible redelivery, replay, and outbox retry window. Pruning inbox rows too early lets old events replay as new. For critical data, keep audit records or business unique keys to catch duplicates past the retention horizon.

## 7. AMQP 0-9-1 Topology: Request Queue and DLQ

```java
package com.example.inventory;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MessagingTopology {
    static final String EVENTS_EXCHANGE = "shop.events";
    static final String EVENTS_ROUTING_KEY = "order.placed";
    static final String MAIN_QUEUE = "inventory.order-placed.q";
    static final String DLX = "shop.dlx";
    static final String DLQ = "inventory.order-placed.dlq";
    static final String DEAD_ROUTING_KEY = "inventory.order-placed.failed";

    @Bean
    DirectExchange shopEventsExchange() {
        return new DirectExchange(EVENTS_EXCHANGE);
    }

    @Bean
    DirectExchange shopDeadLetterExchange() {
        return new DirectExchange(DLX);
    }

    @Bean
    Queue inventoryOrdersQueue() {
        return QueueBuilder.durable(MAIN_QUEUE)
            .deadLetterExchange(DLX)
            .deadLetterRoutingKey(DEAD_ROUTING_KEY)
            .build();
    }

    @Bean
    Queue inventoryDeadLetterQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding inventoryOrdersBinding(
            Queue inventoryOrdersQueue,
            DirectExchange shopEventsExchange) {
        return BindingBuilder.bind(inventoryOrdersQueue)
            .to(shopEventsExchange).with(EVENTS_ROUTING_KEY);
    }

    @Bean
    Binding inventoryDeadLetterBinding(
            Queue inventoryDeadLetterQueue,
            DirectExchange shopDeadLetterExchange) {
        return BindingBuilder.bind(inventoryDeadLetterQueue)
            .to(shopDeadLetterExchange).with(DEAD_ROUTING_KEY);
    }
}
```

In the lab, Spring Boot auto-configures `RabbitAdmin` to declare `Queue`/`Exchange`/`Binding` beans on connect. If a queue with the same name already exists with different `x-dead-letter-exchange`/arguments, RabbitMQ rejects redeclaration with `PRECONDITION_FAILED inequivalent arg`; use a clean vhost or lab broker.

**Production:** consider managing DLX rules via RabbitMQ **policies** instead of hardcoded queue arguments so operators can update rules without deleting/recreating queues. Every DLQ needs an owner, retention policy, alerts, and a replay runbook. With classic queues and default dead-lettering, the dead-letter path is not atomic/durable across all failures; strict reliability requirements should evaluate quorum-queue at-least-once dead-lettering or a durable quarantine/outbox.

## 8. Container Factory: Enabling Manual Acknowledgement

```java
package com.example.inventory;

import org.springframework.amqp.core.AcknowledgeMode;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ManualAckConfiguration {
    @Bean("manualAckListenerFactory")
    SimpleRabbitListenerContainerFactory manualAckListenerFactory(
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
            new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAcknowledgeMode(AcknowledgeMode.MANUAL);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

**Why fix concurrency at 2 and prefetch at 10 in the lab?** To make up to roughly **20 unacked deliveries** across two active consumers easy to observe. Across multiple replicas, total prefetch budget is approximately `replicas × consumersPerReplica × prefetch`. These numbers are for lab practice, not universal production defaults.

**`setDefaultRequeueRejected(false)` does not replace manual settlement.** In `MANUAL` mode, the listener must still **settle every delivery** via `basicAck/basicNack/basicReject` along controlled paths. Returning without settling leaves the delivery unacked; when the channel closes, the broker may requeue it. Never rely solely on `defaultRequeueRejected` to handle every exception in a manual listener.

### 8.1. Why `AUTO` or `NONE` Does Not Fit This Lab's Requirements

| Mode | When the Broker Receives ACK | Use in This Lab? |
| --- | --- | --- |
| `MANUAL` | Application explicitly calls `basicAck` after DB commit | **Yes** |
| `AUTO` | Container ACKs when listener returns normally | Can work if transaction commits before return, but this lab wants **explicit control** |
| `NONE` | RabbitMQ auto-acks on delivery without waiting for business work | **No**, risks losing messages on errors/crashes |

Specifically, Spring's `AcknowledgeMode.AUTO` is **not** protocol `autoAck=true`. Never switch from `MANUAL` to `NONE` just to reduce redeliveries: you lose message recovery when consumers crash.

### 8.2. `Channel` and Delivery Tags Are Channel-Scoped

An AMQP `deliveryTag` is valid only on **the channel that delivered the message**. Never ACK a tag from one channel on another channel, never persist tags across restarts, and never send two settlements for the same delivery. `basicAck(tag, false)` sets `multiple=false` to ACK **one delivery** only; `true` ACKs all unacked tags ≤ `tag` on that channel, which is dangerous with concurrent or out-of-order processing.

In synchronous listeners like this lab, `Channel` is used on the delivery thread. **Never pass `Channel` to arbitrary executors** because channel operations are not designed for unsynchronized multi-thread sharing; for async listeners, use the async return/ack APIs supported by your Spring AMQP version.

## 9. Defining the Event and Classifying Exceptions

```java
package com.example.inventory;

public record OrderPlacedEvent(
    String eventId,
    String orderId,
    String sku,
    int quantity) {
}
```

Business exception types making settlement decisions explicit:

```java
package com.example.inventory;

class InvalidOrderEventException extends RuntimeException {
    InvalidOrderEventException(String message) {
        super(message);
    }
}

class StockUnavailableException extends RuntimeException {
    StockUnavailableException(String message) {
        super(message);
    }
}

class ReservationConflictException extends RuntimeException {
    ReservationConflictException(String message) {
        super(message);
    }
}
```

In this lab, these three exceptions are **non-retryable for the current payload**: missing `eventId`, insufficient stock, or an existing reservation for the same order/sku. They route to the DLQ for investigation (assuming broker DLQ routing succeeds).

`DataAccessResourceFailureException`, pool timeouts, network glitches, or DB deadlocks can be **transient**. The demo routes them to DLQ/quarantine to prevent a hot requeue loop; production should add delayed retry queues/workers, bounded attempt counts, and replay after DB recovery.

**Never assume every `RuntimeException` is transient.** `NullPointerException`, contract violations, or programmer bugs repeat endlessly. Operations must classify root causes before retrying.

## 10. Business Service: Transactional Inbox + Reservation

This is the **correctness core** of the lab. Three DB operations must commit or roll back atomically:

1. Insert inbox `(consumer_name,event_id)` under its unique key.
2. Decrement available product stock without going negative.
3. Insert reservation `(order_id,sku)` to block duplicate orders with a changed `eventId`.

```java
package com.example.inventory;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {
    private static final String CONSUMER = "inventory-reservation-v1";

    public enum ApplyResult {
        APPLIED,
        DUPLICATE_EVENT
    }

    private final JdbcTemplate jdbc;

    public InventoryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ApplyResult reserve(OrderPlacedEvent event) {
        validate(event);

        int inboxInserted = jdbc.update(
            "INSERT INTO consumer_inbox (consumer_name, event_id) " +
            "VALUES (?, ?) ON CONFLICT DO NOTHING",
            CONSUMER, event.eventId());

        if (inboxInserted == 0) {
            // Same eventId already committed previously:
            // ACK duplicate delivery, DO NOT deduct stock again.
            return ApplyResult.DUPLICATE_EVENT;
        }

        int stockUpdated = jdbc.update(
            "UPDATE inventory_stock SET available = available - ? " +
            "WHERE sku = ? AND available >= ?",
            event.quantity(), event.sku(), event.quantity());

        if (stockUpdated != 1) {
            // @Transactional rolls back the inbox insert above.
            throw new StockUnavailableException(
                "Insufficient stock or unknown sku: " + event.sku());
        }

        int reservationInserted = jdbc.update(
            "INSERT INTO inventory_reservations " +
            "(order_id, sku, quantity) VALUES (?, ?, ?) " +
            "ON CONFLICT DO NOTHING",
            event.orderId(), event.sku(), event.quantity());

        if (reservationInserted != 1) {
            // Same order/sku but possibly a different eventId:
            // rolls back both inbox insert and stock update.
            throw new ReservationConflictException(
                "Reservation already exists for order/sku");
        }

        return ApplyResult.APPLIED;
    }

    private void validate(OrderPlacedEvent event) {
        if (event == null
                || event.eventId() == null || event.eventId().isBlank()
                || event.orderId() == null || event.orderId().isBlank()
                || event.sku() == null || event.sku().isBlank()
                || event.quantity() <= 0) {
            throw new InvalidOrderEventException(
                "Invalid OrderPlaced event envelope");
        }
    }
}
```

### 10.1. Why `ON CONFLICT DO NOTHING` Beats "SELECT Then INSERT"

Two replicas can receive two copies of the same `eventId` nearly simultaneously:

```text
Replica A: SELECT inbox E42 -> absent
Replica B: SELECT inbox E42 -> absent
Replica A: apply stock -2
Replica B: apply stock -2
```

If code simply SELECTs and decides, both see the row as absent. **The unique constraint is the atomic arbiter inside the database**; one transaction wins while the other waits or hits the conflict and skips the side effect. In PostgreSQL, `INSERT ... ON CONFLICT DO NOTHING` returns `1` for a new row and `0` if already present; the transaction proceeds only when the insert succeeds.

**Never split the inbox insert from the stock update into two separate transactions.** If you commit `processed` first and the stock update fails later, redeliveries assume the event was processed and ACK erroneously. This lab guarantees **same DataSource, same transaction**.

### 10.2. Query Ordering Is Part of the Lab

Updating stock before inserting the reservation is safe inside **one transaction** here: if the reservation insert conflicts, the unchecked exception rolls back both stock decrement and inbox insert. Multi-SKU orders should update rows in a consistent sorted order to minimize deadlocks and wrap the whole batch in one transaction.

Real business processes must also consider a duplicate `eventId` whose payload was altered. Here `DUPLICATE_EVENT` checks only the inbox key; if someone sends a different payload under the same ID, it is ignored. When auditing or tamper detection is needed, store a **payload hash, event type, and schema version** in the inbox and alert if the same ID arrives with a different hash.

### 10.3. Exact COMMIT Point via Spring AOP

`reserve(...)` must be invoked from **another bean**, such as `OrderPlacedListener`. With transaction proxying:

```text
OrderPlacedListener
  └── inventoryService proxy.reserve(event)
         ├── BEGIN database transaction
         ├── execute actual InventoryService.reserve
         ├── COMMIT (if no error)
         └── return ApplyResult.APPLIED / DUPLICATE_EVENT
      <-- proxy method has returned
  └── channel.basicAck(tag,false)
```

If commit fails (e.g., DB connection drops during `COMMIT`), the transaction interceptor throws or leaves an indeterminate error; the listener **must not ACK as if succeeded**. If `COMMIT` actually succeeded while the caller lost the response, the next redelivery remains safe thanks to the inbox.

### 10.4. When One Transaction Is Not Enough

If you must emit `InventoryReserved` after deducting stock, **do not call `RabbitTemplate.convertAndSend(...)` inside the same DB transaction assuming both are atomic**. If the publish succeeds and the DB rolls back, downstream sees a phantom event; if the DB commits and the publish fails, downstream misses it.

Use a **transactional outbox** instead: insert `InventoryReserved` into an outbox table **in the same transaction** as stock/inbox, then let a separate relay publish with confirms and retries using a stable ID. That differs from ACKing the inbound message, yet pairs naturally in reliable systems.

## 11. Manual ACK Listener: Code by Failure Path

The sample below intentionally puts **no `@Transactional` on the listener method**. The DB service runs synchronously and returns after commit. We also **never place `basicAck` inside `finally`**, nor catch an ACK error and attempt to NACK a potentially settled delivery.

```java
package com.example.inventory;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.rabbitmq.client.Channel;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.io.IOException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPlacedListener {
    private static final Logger log =
        LoggerFactory.getLogger(OrderPlacedListener.class);

    private final ObjectMapper mapper;
    private final InventoryService inventoryService;
    private final Counter duplicateHandledCounter;

    public OrderPlacedListener(
            ObjectMapper mapper,
            InventoryService inventoryService,
            MeterRegistry meterRegistry) {
        this.mapper = mapper;
        this.inventoryService = inventoryService;
        this.duplicateHandledCounter =
            Counter.builder("inventory.order.duplicate.handled")
                .description("Duplicate deliveries handled without side effects")
                .register(meterRegistry);
    }

    @RabbitListener(
        id = "inventoryOrderPlacedConsumer",
        queues = MessagingTopology.MAIN_QUEUE,
        containerFactory = "manualAckListenerFactory")
    public void onMessage(Message message, Channel channel)
            throws IOException {
        long tag = message.getMessageProperties().getDeliveryTag();
        OrderPlacedEvent event;

        try {
            event = mapper.readValue(
                message.getBody(), OrderPlacedEvent.class);
        } catch (JsonProcessingException malformedJson) {
            log.warn("Reject malformed JSON deliveryTag={}", tag);
            channel.basicReject(tag, false);
            return;
        }

        InventoryService.ApplyResult result;
        try {
            // reserve() returns AFTER DB COMMIT on success.
            result = inventoryService.reserve(event);
        } catch (InvalidOrderEventException
                 | StockUnavailableException
                 | ReservationConflictException permanent) {
            log.warn(
                "Reject invalid business eventId={} reason={}",
                event.eventId(), permanent.getClass().getSimpleName());
            channel.basicReject(tag, false);
            return;
        } catch (RuntimeException unexpectedFailure) {
            log.error(
                "Quarantine failed eventId={} without hot requeue",
                event.eventId(), unexpectedFailure);
            // LAB: send to DLQ for triage/replay, DO NOT requeue immediately.
            channel.basicNack(tag, false, false);
            return;
        }

        // Keep ACK outside the business try/catch above.
        // If ACK fails due to channel/connection close after commit:
        // broker can redeliver, and inbox prevents duplicate deduction.
        channel.basicAck(tag, false);

        if (result == InventoryService.ApplyResult.DUPLICATE_EVENT) {
            // Increment only after client-side basicAck call succeeded.
            duplicateHandledCounter.increment();
        }

        log.info(
            "ACK eventId={} result={} redelivered={}",
            event.eventId(), result,
            message.getMessageProperties().isRedelivered());
    }
}
```

### 11.1. Key Checkpoints in the Code

| Line | Effect | Why It Matters |
| --- | --- | --- |
| `getDeliveryTag()` | Reads the current delivery's tag | Tag is scoped to **this channel**, not `eventId` |
| `readValue(...)` | Parses JSON before transaction | Invalid payloads are classified cleanly |
| `inventoryService.reserve(event)` | Opens transaction, commits/rolls back | Separates business transaction from RabbitMQ ACK |
| `basicReject(tag,false)` | Reject without requeue | Poison/invalid data can move to DLX/DLQ |
| `basicNack(tag,false,false)` | Nack without requeue | Quarantines unexpected failures; avoids hot loops |
| `basicAck(tag,false)` | ACKs **after service returns normally** | DB committed or event was already deduplicated |
| `log.info(...)` after ACK | Logs local ACK call | **Does not** prove broker received ACK if connection drops right after |

**Catching all `RuntimeException`s is a lab simplification for retry policy.** In production, sending every transient DB error straight to a DLQ floods the DLQ during DB outages; use bounded delayed retries, circuit breakers/admission control, and dead-letter only after exhausting the retry budget. For zero-loss requirements, also evaluate the durability of the **DLX path**.

The `inventory.order.duplicate.handled` counter uses application-chosen default labels (no `eventId` attached) and increments **after `basicAck` returns without throwing**. It lets tests verify the second delivery took the duplicate branch; it is **not proof the broker persisted the ACK**, because consumer ACKs have no separate publisher-confirm-style response.

### 11.2. Why Not Use `basicNack(tag,false,true)` Here?

`requeue=true` can redeliver **immediately** to the same or another consumer. If the DB is down for 30 minutes, thousands of events spin endlessly, burning CPU and hammering RabbitMQ/DB.

```java
// Not recommended unbounded when DB is failing:
channel.basicNack(tag, false, true);
// Without a retry budget/delay, this becomes a hot loop.
```

In the lab we pass `false` to dead-letter/quarantine. Production can use TTL/DLX retry queues, confirm-tracked republishes with an attempt counter, or scheduled retry workflows; **attempt counts and delays must be bounded**.

### 11.3. Why Must ACK Failures Be Handled Differently from Business Exceptions?

If you write:

```java
try {
    inventoryService.reserve(event);
    channel.basicAck(tag, false);
} catch (Exception ex) {
    channel.basicNack(tag, false, true); // DANGEROUS!
}
```

then when `basicAck` throws because the channel closed or its delivery is uncertain, the catch block sends a NACK for the same delivery. That risks **double settlement and `unknown delivery tag`**, causing RabbitMQ to close the channel. The right design **separates business error catching from the ACK call** and lets channel errors propagate to container recovery.

### 11.4. What If `basicReject` Itself Fails?

That is also a settlement error: the method throws `IOException` and the channel/connection may already be closed. **Do not** send another ACK or NACK for that tag. If the broker never received the settlement, it requeues when it detects the closed channel/connection; if it did receive it, the message was already rejected. Subscribers must still remain idempotent even on error branches.

### 11.5. When Can a Duplicate Event Be ACKed?

`inventoryService.reserve(event)` returns `DUPLICATE_EVENT` when the inbox already contains a row from a **previously committed transaction**. Thus the listener can safely ACK the duplicate delivery without redoing the business mutation. If an inbox conflict arises from an **in-flight concurrent transaction**, the database resolves the unique-key/isolation contention before returning; never use an in-JVM `HashSet` cache as the source of truth.

## 12. Three Situations Never to Fix by Changing the ACK Mode

### 12.1. Consumer Commits DB Then Crashes Before ACK

The proper behavior is broker **redelivery**. The safeguard is the transactional inbox. Never switch to `AcknowledgeMode.NONE` to "stop duplicates": crashing **before DB commit** would lose messages permanently.

### 12.2. Consumer Runs Slowly with High Unacked Counts

`prefetch=100` with concurrency 8 can hold ~800 unacked deliveries on a single replica. Restarting that replica causes a massive redelivery wave. Lower `prefetch` and tune `shutdownTimeout`/graceful drain, but **never ACK before completion** just to make unacked metrics look clean.

### 12.3. Listener Attempting Truly Asynchronous Processing

```java
// ANTI-PATTERN: dispatching to an executor and ACKing before work finishes.
@RabbitListener(queues = "inventory.order-placed.q")
public void unsafeAsync(Message msg, Channel channel) throws IOException {
    executor.execute(() -> process(msg));
    channel.basicAck(msg.getMessageProperties().getDeliveryTag(), false);
}
```

If the application crashes while `process(msg)` is still running, the broker already accepted the ACK; no redelivery occurs. Where Spring AMQP supports `CompletableFuture`/`Mono` return types, tie settlement to **async completion** per your version's docs; never pass `Channel` casually across threads.

## 13. Failure Matrix: When to ACK, NACK, or Reject?

When reviewing code before running, evaluate **database state** before choosing a settlement call. Exactly **one** terminal RabbitMQ action must execute intentionally for the current delivery tag.

| Situation | Did DB Commit? | RabbitMQ Call in Lab | Meaning |
| --- | --- | --- | --- |
| Valid event, first time | **Yes** | `basicAck(tag,false)` | Remove delivery from queue |
| Duplicate event, inbox row already exists | **Yes from prior run**; no mutation now | `basicAck(tag,false)` | Skip duplicate side effect |
| Malformed JSON | No | `basicReject(tag,false)` | Dead-letter if DLX configured |
| Invalid `eventId` / quantity | Rolled back or untouched | `basicReject(tag,false)` | Avoid infinite requeues |
| Insufficient stock | Both inbox + stock rolled back | `basicReject(tag,false)` | Business conflict → DLQ/triage per contract |
| Order/sku already reserved under another event ID | Current transaction rolled back | `basicReject(tag,false)` | Duplicate business command detected with different event ID |
| JDBC connection fails before/during commit | **Unknown or rolled back** | `basicNack(tag,false,false)` in lab | Quarantine; replay after inspecting DB |
| DB committed, `basicAck` throws `IOException` | **Yes** | **Do not** call NACK afterward | Let channel/connection recover; redelivery deduplicates |
| JVM killed after DB commit before ACK | **Yes** | No settlement sent | Broker requeues on connection close |
| JVM killed before DB commit | Rolled back or uncommitted | No settlement sent | Broker requeues; processed fresh next time |
| Consumer only submits async task and ACKs | Uncertain | **Must not ACK early** | Wait for completion or redesign architecture |

### 13.1. How Do `basicReject` and `basicNack` Differ?

`basicReject(tag, requeue)` settles a single delivery. `basicNack(tag, multiple, requeue)` supports `multiple=true` to affect **multiple delivery tags** on the channel.

In this lab, both `basicReject(tag,false)` and `basicNack(tag,false,false)` dead-letter the message when a DLX is configured. Using them on separate branches clarifies **permanent vs. unexpected failures** in code, though the broker **does not automatically treat them as two separate error queues**. If two distinct error queues are required, design separate retry/quarantine topologies or safely republish.

**Never set `multiple=true` reflexively.** In concurrent/out-of-order consumers, ACKing multiple tags can drop uncommitted deliveries; NACKing multiple tags can trigger a redelivery storm. This lesson always passes `false`.

### 13.2. The Hardest Case: DB Throws During COMMIT

Suppose PostgreSQL committed, yet the TCP connection to the app broke before the driver received confirmation. `@Transactional` can throw an exception even though the changes persisted. The lab listener sends the message to DLQ/quarantine. On replay, the unique inbox key guards the side effect: if the DB really committed, it is handled as a duplicate; if not, it applies normally.

**Never treat every `DataAccessException` as "guaranteed rolled back".** Some failures leave the client unsure of transaction outcome. Idempotency lets you recover afterward without guessing commit state.

If business rules require **zero message loss even if dead-letter publishing fails**, evaluate RabbitMQ quorum queue **at-least-once dead-lettering**, or use a durable quarantine store with bounded admission rates. Standard classic queues with DLX do not provide an atomic cross-system transaction.

### 13.3. A Code-Level ACK Success Is Not "Broker Confirmed"

An AMQP consumer ACK is a one-way frame (`basic.ack`). `channel.basicAck(...)` returning normally proves the client wrote the command per API, without a publisher-confirm-style future proving the broker stored it. If the connection drops right at that moment, the message can still redeliver.

Therefore, never write `ACK_CONFIRMED_BY_BROKER` to a DB just because `basicAck` returned. Rely on idempotency and broker queue monitoring rather than assuming ACKs can never be lost.

## 14. Integration Testing with Testcontainers: Real DB + Real RabbitMQ

Pure unit tests can verify `channel.basicAck` ran **after** a mocked `inventoryService.reserve`, yet **cannot verify the DB transaction actually committed**. A complete lab needs integration tests with real PostgreSQL and RabbitMQ to prove the end-to-end flow.

### 14.1. Application Bootstrap

```java
package com.example.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}
```

### 14.2. Testcontainers Integration Test

The example below assumes Spring Boot **3.x** and BOM-managed Testcontainers versions with Docker running. `RabbitMQContainer` runs a real AMQP broker; `PostgreSQLContainer` runs real transactions.

```java
package com.example.inventory;

import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Testcontainers
@SpringBootTest(classes = InventoryApplication.class)
class InventoryManualAckIT {
    @Container
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"));

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>(
            DockerImageName.parse("postgres:16"));

    @DynamicPropertySource
    static void configureInfrastructure(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", rabbit::getHost);
        registry.add("spring.rabbitmq.port", rabbit::getAmqpPort);
        registry.add("spring.rabbitmq.username", () -> "guest");
        registry.add("spring.rabbitmq.password", () -> "guest");

        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
            "spring.datasource.username", postgres::getUsername);
        registry.add(
            "spring.datasource.password", postgres::getPassword);
        registry.add("spring.sql.init.mode", () -> "always");
    }

    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired JdbcTemplate jdbc;
    @Autowired MeterRegistry meters;

    @Test
    void commitsOnceEvenWhenSameEventIsPublishedTwice() {
        String eventId = UUID.randomUUID().toString();
        String orderId = "IT-" + UUID.randomUUID();
        String body = """
            {"eventId":"%s","orderId":"%s",
             "sku":"SKU-RED-XL","quantity":2}
            """.formatted(eventId, orderId);

        Integer stockBefore = stock();
        send(body);

        await().atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> {
                assertThat(inboxCount(eventId)).isEqualTo(1);
                assertThat(reservationCount(orderId)).isEqualTo(1);
                assertThat(stock()).isEqualTo(stockBefore - 2);
            });

        // Counter confirms the listener took the duplicate branch
        // after the second publish, rather than only reading DB right away.
        Counter duplicateCounter = meters.find(
            "inventory.order.duplicate.handled").counter();
        assertThat(duplicateCounter).isNotNull();
        double beforeDuplicate = duplicateCounter.count();

        send(body); // Same eventId; must not deduct stock again.

        await().atMost(Duration.ofSeconds(15))
            .untilAsserted(() ->
                assertThat(duplicateCounter.count())
                    .isGreaterThanOrEqualTo(beforeDuplicate + 1));

        assertThat(inboxCount(eventId)).isEqualTo(1);
        assertThat(reservationCount(orderId)).isEqualTo(1);
        assertThat(stock()).isEqualTo(stockBefore - 2);
    }

    @Test
    void rejectsMalformedJsonToDeadLetterQueue() {
        String malformed = "{invalid-json:";
        send(malformed);

        Message dlqMessage = rabbitTemplate.receive(
            MessagingTopology.DLQ, 10_000);

        assertThat(dlqMessage).isNotNull();
        assertThat(new String(
            dlqMessage.getBody(), StandardCharsets.UTF_8))
            .isEqualTo(malformed);
    }

    private void send(String json) {
        rabbitTemplate.convertAndSend(
            MessagingTopology.EVENTS_EXCHANGE,
            MessagingTopology.EVENTS_ROUTING_KEY,
            json);
    }

    private Integer stock() {
        return jdbc.queryForObject(
            "SELECT available FROM inventory_stock " +
            "WHERE sku='SKU-RED-XL'",
            Integer.class);
    }

    private Integer inboxCount(String eventId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM consumer_inbox " +
            "WHERE consumer_name=? AND event_id=?",
            Integer.class, "inventory-reservation-v1", eventId);
    }

    private Integer reservationCount(String orderId) {
        return jdbc.queryForObject(
            "SELECT COUNT(*) FROM inventory_reservations WHERE order_id=?",
            Integer.class, orderId);
    }
}
```

**Important notes before running:**

- `schema.sql` from Section 6 must be on the classpath; `spring.sql.init.mode=always` creates the tables in the test PostgreSQL instance.
- The test uses dedicated DB and RabbitMQ containers, yet if multiple test methods run in parallel sharing one DLQ, a method polling the DLQ could grab another test's message. For parallel CI runs, use separate queues/vhosts per suite or disable parallel execution on this lab class.
- `Counter` exists because Actuator/Micrometer are on the classpath. It increments after the listener calls `basicAck` for the duplicate delivery; it is not a publisher-confirm receiver.
- This test avoids calling `RabbitTemplate.receive` on the main queue, which would **compete with the listener**. Asserted signals are DB state and the duplicate counter.
- `@SpringBootTest` still relies on Spring Boot's auto-configured `RabbitAdmin` declaring the topology unless pre-provisioned manually. If the producer publishes before the queue exists, routing fails; check initial startup and queue declaration.
- `@Testcontainers` requires compatible library versions and a running Docker runtime. This is a **reference guide example**, not compiled or executed in this documentation workspace.

### 14.3. Why Service Unit Tests Alone Are Not Enough

```java
// Service unit test is valuable yet does not test the broker:
InventoryService.ApplyResult first = service.reserve(event);
InventoryService.ApplyResult second = service.reserve(event);
assertThat(first).isEqualTo(APPLIED);
assertThat(second).isEqualTo(DUPLICATE_EVENT);
```

This proves idempotency logic **when the DB transaction runs**, yet does not prove the listener ACKs on the right channel or RabbitMQ redelivers on connection loss. You need **at least one real-broker integration test** for manual ACK/DLQ, plus fault-injection tests covering the commit-before-ACK window.

### 14.4. Distinguishing Evidence Across Test Types

| Test Type | What It Proves | What It Leaves Unproven |
| --- | --- | --- |
| Mockito listener test | `basicAck` called after mocked service returns; `basicReject` on exceptions | Real DB commits, network/broker semantics |
| PostgreSQL transaction test | Inbox + business mutation commit/roll back atomically | RabbitMQ ACK/NACK and redelivery |
| RabbitMQ + PostgreSQL integration test | Publisher → queue → listener → DB → settle, DLQ, and duplicates | Rare failures like TCP drop right at commit/ACK |
| Commit-before-ACK fault injection | Consumer crash after DB commit still avoids double side effects | All possible network partition/OS/kernel failures |

A strong test suite combines these layers instead of calling Mockito `verify(channel).basicAck(...)` and claiming the whole system has exactly-once processing.

## 15. Core Test: COMMIT Succeeds Yet ACK Never Reaches the Broker

This experiment separates a system that "works only on the happy path" from one that **safely handles at-least-once delivery**. The goal is to force **redelivery after DB commit** and verify the business mutation happened only once.

### 15.1. Approach A — Forcing One Requeue (Easy to Automate)

First, simulate the **broker state to handle** without killing processes. In a **dedicated test listener on a dedicated queue**, right after `inventoryService.reserve(event)` commits:

```java
// TEST-ONLY PSEUDOCODE, not a production listener.
private final AtomicBoolean requeueOnce = new AtomicBoolean(true);

@RabbitListener(
    queues = "inventory.commit-before-ack.lab.q",
    ackMode = "MANUAL")
public void handleLab(Message message, Channel channel) throws IOException {
    long tag = message.getMessageProperties().getDeliveryTag();
    OrderPlacedEvent event = mapper.readValue(
        message.getBody(), OrderPlacedEvent.class);

    // DB commits before message handling continues.
    InventoryService.ApplyResult result = inventoryService.reserve(event);

    if (requeueOnce.compareAndSet(true, false)) {
        // Intentionally request broker redelivery AFTER DB commit.
        channel.basicNack(tag, false, true);
        return;
    }
    // Second attempt: inbox returns DUPLICATE_EVENT, no second deduction.
    channel.basicAck(tag, false);
}
```

**Test scope:** this snippet requires the same Spring AMQP/RabbitMQ Java Client/JDK imports as Section 11's listener and a declared `inventory.commit-before-ack.lab.q` queue with a **single listener**. Never put this annotation on `inventory.order-placed.q` alongside the production listener.

Wait via Awaitility or a `CountDownLatch` in the test until **two invocations** finish, then assert:

```text
Event E900 was delivered by the broker at least 2 times.
Inbox key (inventory-reservation-v1, E900) has exactly 1 row.
Inventory_stock decremented by quantity exactly 1 time.
Inventory_reservations has exactly 1 row for orderId + sku.
Second call to InventoryService returned DUPLICATE_EVENT.
No poison messages landed in the DLQ.
```

This test **does not simulate a real crash/network drop**; it explicitly uses `basicNack(requeue=true)` to force redelivery. Still, it proves **business logic tolerates redelivery after commit**, a prerequisite before testing real consumer restarts.

### 15.2. Approach B — Killing the Consumer Right Before ACK

To prove the real-world failure, run **two consumer processes (or a primary and a replacement)**, a test RabbitMQ broker, and a test PostgreSQL DB:

```mermaid
sequenceDiagram
    participant T as Test controller
    participant R as RabbitMQ
    participant A as Consumer process A
    participant DB as PostgreSQL
    participant B as Consumer process B
    T->>A: Arm failpoint after DB commit
    T->>R: Publish event E900
    R->>A: Deliver E900
    A->>DB: Commit inbox + reservation
    A-->>T: afterCommitLatch.countDown()
    Note over A: Block before basicAck
    T--xA: Kill consumer A process
    Note over R: Connection closed → unacked requeue
    R->>B: Redeliver E900
    B->>DB: Inbox already contains E900
    DB-->>B: DUPLICATE_EVENT
    B-->>R: basicAck
    T->>DB: Assert one business commit
```

**Controlling the failpoint:**

1. Use a **test-only listener variant** with a gate/latch placed **after the `@Transactional` service returns** and **before `channel.basicAck`**.
2. The test controller holds `afterCommitLatch` and `allowAckLatch`, pausing the listener until the controller allows it to proceed.
3. Publish event E900; once `afterCommitLatch` hits 0, query PostgreSQL to verify **the transaction committed**.
4. **Kill only consumer A's process/container**, keeping RabbitMQ and PostgreSQL alive; never release `allowAckLatch`.
5. Consumer B is already running or starts after A dies; the broker detects connection closure and requeues E900.
6. Wait for consumer B to process E900; verify the unique inbox row and that inventory changed only once.

A test-only callback showing the pause point:

```java
// Pseudocode inside lab-only listener, after service reserve() returns:
InventoryService.ApplyResult result = service.reserve(event);
afterCommitLatch.countDown();

// Test controller kills the process during this pause.
if (!allowAckLatch.await(30, TimeUnit.SECONDS)) {
    throw new IllegalStateException("Test timeout waiting to ACK");
}
channel.basicAck(tag, false);
```

This snippet **must** handle `InterruptedException` in its signature or catch block and use test-provided `CountDownLatch`/`TimeUnit` fixtures. Never embed such a failpoint in a production listener or toggle it via unauthenticated HTTP requests; it could hang consumers and trigger real ACK timeouts.

**What to observe in RabbitMQ:** before the kill, E900 sits in `messages_unacknowledged`; once the channel drops, RabbitMQ returns E900 to the queue (perhaps briefly in `messages_ready` before B pulls it); B normally receives it with `redelivered=true`. Do not assert a fixed delivery tag because the new delivery uses a different channel.

### 15.3. Approach C — Killing Before DB Commit

Place the failpoint **inside the transaction before `COMMIT`** and kill the process:

- PostgreSQL connection/transaction ends uncommitted → DB changes roll back.
- RabbitMQ connection closes with the delivery unacked → message is requeued.
- Consumer B receives it and runs a fresh transaction: inbox insert succeeds, stock/reservation commits, then ACK runs.

**Total side effects still equal one**, though differently from Approach B: in B, the first transaction committed; in C, the **second** transaction commits.

### 15.4. What If the ACK Reached the Broker Before the Kill?

In real crash tests, never leave "kill faster than ACK" to chance. Once the broker receives the ACK, the message will not redeliver and the test fails to exercise the target window. **Placing a latch before ACK** reproduces the window deterministically; the controller must assert post-commit DB state before killing.

## 16. Extending the Lab: Commit Failure, Bad Data, and Downstream Outage

### 16.1. Fault Injection Inside the DB Transaction

Insufficient stock example:

```json
{
  "eventId": "E-NO-STOCK-001",
  "orderId": "ORD-NO-STOCK-001",
  "sku": "SKU-RED-XL",
  "quantity": 1000000
}
```

Expected:

1. `UPDATE inventory_stock ... available >= ?` updates zero rows.
2. Service throws `StockUnavailableException`; Spring rolls back the inbox insert too.
3. Listener calls `basicReject(tag,false)`.
4. If DLX is active, the message moves to `inventory.order-placed.dlq`.
5. `inventory_stock` stays unchanged; no reservation or inbox row exists for `E-NO-STOCK-001`.

**Important:** in this example, insufficient stock is a **permanent error under the current contract**. If business rules allow "wait for restock and retry", it is no longer permanent; design a backorder state or delayed retry with a deadline, **not** hot requeues every few milliseconds.

### 16.2. Transient DB Failure

In a lab test, pause the PostgreSQL container **while keeping RabbitMQ running**, then publish an event. The service throws `DataAccessException` or similar; Section 11's listener catches `RuntimeException` and NACKs without requeue, so the message routes to the DLQ if broker forwarding succeeds.

Restart PostgreSQL and perform a **controlled replay**:

1. Verify no inbox row or stock reservation exists for the event.
2. Republish the event with the **same `eventId`** (and `messageId` if required by producer contract).
3. Check publisher confirms/returns on the replay before removing the DLQ copy.
4. Verify DB commit + ACK and that stock changed only once.

**Never rely on "NACK succeeded" as proof of durable DLQ storage across all failures**; for strict recovery guarantees, choose safe dead-letter mechanisms per queue type and confirm destination delivery.

### 16.3. Redelivery from Duplicate Producer Publishes

Even when **consumer ACKs work perfectly**, a producer can republish after losing a publisher confirm:

```text
Outbox relay publishes E42 -> broker accepts -> confirm lost
Relay retries E42 with same eventId -> broker receives 2nd copy
Both physical messages can have redelivered=false
Consumer receives both -> unique inbox ensures mutation commits once
```

Therefore, **never use `MessageProperties.isRedelivered()` to decide whether to deduplicate**. That flag only describes broker delivery of one physical message; business identity must live in the event contract.

### 16.4. Multiple Manual Settlements Are a Protocol Error

A frequent coding bug:

```java
// WRONG: calling NACK in another catch/finally after a successful ACK.
channel.basicAck(tag, false);
channel.basicNack(tag, false, true);
```

RabbitMQ raises `PRECONDITION_FAILED - unknown delivery tag` and closes the channel. When the channel closes, **all other unacked deliveries on that same channel** are requeued as well—causing a duplicate burst far wider than the single failing message.

**Prevention:** route every delivery through **one terminal settlement path**, never re-ACK/NACK once settled, never put ACK inside `finally`, and keep `multiple=false` unless you manage all tag ordering explicitly.

## 17. Broker and Application Observability: Measuring Exact ACK Timing

A thorough manual ACK lab must show **broker message states** shifting in lockstep with DB transaction commits. Reading `"ACK eventId=..."` in client logs is not enough because client logs do not prove the broker received the ACK.

### 17.1. Management UI During Lab Execution

Open `http://localhost:15672` (in a lab setup) and inspect `inventory.order-placed.q`:

| Metric | Before Listener Receives | During DB Processing | After ACK | On Crash Before ACK |
| --- | ---: | ---: | ---: | ---: |
| `messages_ready` | May be >0 | May drop | May be 0 | May spike briefly on requeue |
| `messages_unacknowledged` | 0 or per traffic | **Rises** for delivered message | Drops when broker processes ACK | Drops on connection close as message requeues |
| `consumers` | Registered consumer count | Unchanged | Unchanged | Drops when consumer dies, rises on recovery |
| Deliver rate | Delivery occurs | Not necessarily rising | Not necessarily rising | Rises on redelivery |
| ACK rate | None yet | **Not yet** ACKed while processing | Rises when broker receives ACK | Rises when consumer B ACKs redelivery |
| Redelivery rate | Not necessarily present | Not necessarily present | Not necessarily present | **May rise** after requeue |

**With a large prefetch**, `unacked` includes messages buffered in the client before business methods run. Use `prefetch=1` in the lab when observing **a single message** awaiting commit; then raise it to 10/50 to measure restart burst impact.

### 17.2. Querying JSON via the HTTP API

```bash
# Default vhost "/" must be URL-encoded as "%2F".
# Read-only with an authorized account; never manually get/ack messages.
curl -fsS -u monitoring-user \
  'http://localhost:15672/api/queues/%2F/inventory.order-placed.q' \
  | jq '{name, messages_ready, messages_unacknowledged,
          messages, consumers, message_stats}'

curl -fsS -u monitoring-user \
  'http://localhost:15672/api/queues/%2F/inventory.order-placed.dlq' \
  | jq '{name, messages_ready, messages_unacknowledged,
          consumers}'
```

Some `message_stats` or `*.rate` fields may be omitted when idle; never treat missing fields as proof that "0 messages were ACKed". On high-traffic queues, avoid polling the HTTP API hundreds of times per second; use the Prometheus plugin instead.

### 17.3. Prometheus: Ready, Unacked, ACK, Redelivery, DLQ

With `rabbitmq_prometheus` enabled, `/metrics` on port **15692** exposes aggregated metrics; for per-queue metrics, scrape **`/metrics/detailed`** with families like `queue_coarse_metrics`, `queue_consumer_count`, and `queue_delivery_metrics`.

```bash
curl -fsS \
  'http://localhost:15692/metrics/detailed?family=queue_coarse_metrics&family=queue_consumer_count&family=queue_delivery_metrics'
```

Example PromQL queries once scraping is configured:

```promql
# How many messages are delivered yet unacked on the main queue?
rabbitmq_detailed_queue_messages_unacked{
  vhost="/", queue="inventory.order-placed.q"
}
```

```promql
# ACK/s on the main queue.
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_acked_total{
    vhost="/", queue="inventory.order-placed.q"
  }[5m])
)
```

```promql
# Redelivery/s after consumer restarts.
sum by (vhost, queue) (
  rate(rabbitmq_detailed_queue_messages_redelivered_total{
    vhost="/", queue="inventory.order-placed.q"
  }[5m])
)
```

```promql
# DLQ depth showing quarantined failed messages.
rabbitmq_detailed_queue_messages_ready{
  vhost="/", queue="inventory.order-placed.dlq"
}
```

Apply `rate(...)` only to `*_total` counters; `messages_ready` and `messages_unacked` are **gauges**. In multi-node clusters, check `instance`/`node` labels so queue values are not double-counted.

### 17.4. Measuring Transaction Completion and Duplicate Skips in the App

Beyond `inventory.order.duplicate.handled`, consider adding:

| Proposed App Metric | Type | Definition |
| --- | --- | --- |
| `inventory_event_received_total` | Counter | Every delivery received by the listener, including redeliveries |
| `inventory_event_applied_total` | Counter | First-time DB transactions committed |
| `inventory_event_duplicate_total` | Counter | Inbox hits where business mutation was skipped |
| `inventory_event_rejected_total{reason}` | Counter | Permanent invalid payloads, stock unavailable, reservation conflict |
| `inventory_event_quarantined_total{reason}` | Counter | NACK without requeue for transient/unknown failures |
| `inventory_business_transaction_seconds` | Timer/Histogram | From service call start until proxy method returns/commits |
| `inventory_ack_send_errors_total` | Counter | Errors thrown by `basicAck` |
| `inventory_redelivered_total` | Counter | Deliveries arriving with broker `redelivered` flag |

These names are **application-defined suggestions**, not built-in Spring AMQP metrics. Never use `eventId`, `orderId`, `messageId`, or raw payloads as Prometheus labels due to high cardinality; keep them in controlled structured logs/traces.

**Where to measure latency?** Wrapping a Timer **inside** the `@Transactional` method body misses the actual commit time performed by the transaction interceptor after the body finishes. To measure **transaction completion as seen by the listener**, wrap the Timer around the `inventoryService.reserve(...)` call inside the listener and record once it returns (or throws). Also monitor JDBC pool usage, DB locks, and commit latency to pinpoint bottlenecks.

## 18. Troubleshooting Runbook for Lab and Production

| Symptom | Likely Cause | Evidence | Remediation |
| --- | --- | --- | --- |
| Messages stuck in `unacked` | Missing `basicAck`, blocked listener, slow transaction | Queue unacked, thread dump, DB locks | Find stuck task; never manually ACK uncommitted messages |
| Broker `PRECONDITION_FAILED - unknown delivery tag` | Double ACK, wrong channel ACK, wrong `multiple=true` | RabbitMQ channel logs | Fix settlement path; never reuse delivery tags |
| Event processed twice after restart | DB committed before ACK, connection dropped | `eventId` in DB, redelivery logs | Inbox unique key + ACK duplicate |
| Stock deducted twice for same `eventId` | Inbox not in same transaction or missing unique constraint | DB audit, concurrent traces | Enforce shared DB transaction and unique key |
| Invalid JSON requeues endlessly | Handler throws and policy sets `requeue=true` | Redelivery rate, listener errors | Reject without requeue + DLQ with replay runbook |
| DB disconnect floods DLQ | Lab NACKs every unexpected error with `requeue=false` | DLQ depth, DB connection errors | Fix DB; production uses bounded delayed retry / circuit breaker |
| Nothing arrives in DLQ | Wrong DLX/binding, undeclared queue, dead-letter publish error | Management bindings, broker logs | Fix topology; verify durability guarantees per queue type |
| `ready=0` yet business work unfinished | Prefetch holds deliveries in `unacked` | Queue unacked, handler duration | Never ACK early; tune prefetch/concurrency |
| Consumer restarts repeatedly | OOM, shutdown timeout, heartbeat, channel error | Pod logs, broker connection logs | Fix root cause before scaling replicas |
| ACK runs before commit despite being at end of listener | Outer transaction wraps listener | Proxy transaction logs, AOP, container config | Separate service transaction; ACK after proxy method returns |
| `@Transactional` does not run | Self-invocation, non-proxied bean, wrong transaction manager | DB rollback test, Spring logs | Split beans / fix proxy and transaction manager wiring |
| Producer sends duplicate with `redelivered=false` | Outbox retry after lost publisher confirm | Matching `eventId`, publisher attempt logs | Deduplicate by business `eventId`, not `redelivered` flag |
| Inbox row exists yet stock did not decrement | Inbox and stock update not atomic, or manual commit mismatch | Transaction logs, DB rows | Share one DB transaction; roll back everything on failure |
| DLQ replay keeps failing | Business validation unfixed, expired event, schema mismatch | `x-death`, reason, parser logs | Fix root cause then replay with rate limit and same `eventId` |

### 18.1. Investigation Order During Mass Redelivery

1. **Capture state**: main queue ready/unacked/consumers, DLQ depth, DB audit, and recent deploy timestamps.
2. **Identify duplicate source**: broker redelivery from channel closures vs. producer republishing the same `eventId`.
3. **Locate failure boundary**: did DB commit succeed before broker ACK, or did transactions roll back?
4. **Verify inbox**: unique constraint, shared DataSource/transaction, retention window, and stable `eventId`.
5. **Inspect ACK logic**: right channel/tag, no double settlement, no accidental `multiple=true`, container genuinely `MANUAL`.
6. **Resolve underlying fault**: pod crash, DB outage, network partition, ACK timeout, or retry storm.
7. **Controlled recovery**: scale consumers to capacity, replay DLQ with quotas, and reconcile unique business state.

If double stock/balance updates are detected, prioritize **halting unsafe mutations and reconciling** rather than purging queues to clear dashboards.

### 18.2. Anti-Pattern: "ACKing in `finally` Is Safe"

```java
// WRONG: still ACKs even when the transaction rolls back.
try {
    inventoryService.reserve(event);
} finally {
    channel.basicAck(tag, false);
}
```

On a DB error, `finally` still ACKs. The broker drops the message while business changes never committed, causing **business data loss**. Correct approach: ACK **only after** the service returns normally (including previously committed duplicates); on failures, take the reject/nack/quarantine branch.

### 18.3. Anti-Pattern: "Always Returning `requeue=true` on DB Errors"

```java
// NO RETRY BUDGET: can hot-loop thousands of times.
channel.basicNack(tag, false, true);
```

When the DB is down, messages bounce back to the consumer immediately, spiking CPU, connection churn, log volume, and load on the recovering DB. Production pipelines need **bounded retry with backoff**, error classification, and dead-letter/quarantine. Even with RabbitMQ **4.3+** quorum queues, do not assume `delivery-limit` catches every `basic.nack(requeue=true)` path automatically.

### 18.4. Anti-Pattern: "Returning from the Method Body Means the Transaction Committed"

In Spring AOP, transactions typically commit **when the proxy invocation completes**, not when a `return` statement inside the `@Transactional` body executes. If another AOP wrapper encloses the listener, an ACK can fire before an outer transaction commits. **Verify proxy boundaries and test real rollbacks/commits** rather than judging from source line order alone.

## 19. Extension Practice: Publisher Confirms, Retries, and Replay

Manual ACK only protects **consumer → broker** after delivery. If a producer publishes `OrderPlaced` and hits a network reset or loses the publisher confirm, it may republish the same logical event. Hence the lab becomes more realistic when the producer also uses an **immutable `eventId`** and observes publish outcomes.

### 19.1. Publisher Using Correlated Confirms

```java
package com.example.inventory;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.concurrent.CompletableFuture;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacedPublisher {
    private final RabbitTemplate rabbitTemplate;
    private final ObjectMapper mapper;

    public OrderPlacedPublisher(
            RabbitTemplate rabbitTemplate, ObjectMapper mapper) {
        this.rabbitTemplate = rabbitTemplate;
        this.mapper = mapper;
    }

    public CompletableFuture<CorrelationData.Confirm> publish(
            OrderPlacedEvent event) throws JsonProcessingException {
        String payload = mapper.writeValueAsString(event);
        CorrelationData correlation =
            new CorrelationData(event.eventId());

        rabbitTemplate.convertAndSend(
            MessagingTopology.EVENTS_EXCHANGE,
            MessagingTopology.EVENTS_ROUTING_KEY,
            payload,
            message -> {
                MessageProperties p = message.getMessageProperties();
                p.setMessageId(event.eventId());
                p.setContentType(MessageProperties.CONTENT_TYPE_JSON);
                p.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            },
            correlation);

        return correlation.getFuture();
    }
}
```

**Distinguish two results:**

1. `confirm.isAck()` shows RabbitMQ confirmed the publish per broker/queue-type semantics.
2. `correlation.getReturned()` shows the message was **unroutable** when `mandatory=true` and publisher returns are enabled.

If confirm ACKs yet the message receives `basic.return`, **never report that the Inventory Service will receive the event**. Likewise, a publish ACK never proves the consumer ACKed after DB commit.

On timeout or missing confirm, the publish result is **UNCERTAIN**, not guaranteed failed. Production should store `OrderPlaced` in an outbox, retry with the same `eventId`, and deduplicate in the consumer inbox. In the lab, you can call `publish(event)` twice with the same object to test the inbox guard.

### 19.2. Replaying from DLQ: Avoiding Message Loss

A safe replay workflow should:

1. Read dead-letter reasons from `x-death` to determine whether it was invalid JSON, a stock conflict, or a transient infrastructure failure.
2. Replay only after the root cause is fixed or business resolution is approved.
3. **Preserve the old `eventId`**, optionally adding separate audit attempt/replay timestamps without altering the business ID.
4. Republish to the main exchange/routing key using publisher confirms and mandatory returns.
5. **Only after confirming publish success/routing**, remove the source DLQ message via a recoverable process.
6. If the tool/process crashes between republishing and deleting the DLQ item, a **duplicate** may exist; the inbox must tolerate that.

Never build a "bulk DLQ replay" running at full speed right as a database recovers: it can trigger a retry storm. Enforce quotas, tenant fairness, and backoff while watching `outbox_oldest_age`, DLQ depth, and business failures.

## 20. Lab Acceptance Criteria

A lab passes when the learner collects **actual evidence**, not just `"ACK"` log lines.

| ID | Condition | How to Verify | Expected Result |
| --- | --- | --- | --- |
| AC-01 | Listener genuinely runs `MANUAL` | Inspect factory bean and RabbitMQ consumer | No auto-ACK upon delivery |
| AC-02 | New valid event | PostgreSQL rows + stock before/after | 1 inbox row, 1 reservation row, stock decremented accurately |
| AC-03 | ACK after commit | Log/probe placed after proxy service method returns | No ACK before DB commit |
| AC-04 | Duplicate event with same ID | Second publish + duplicate counter | No second stock deduction; duplicate delivery ACKed |
| AC-05 | Malformed JSON | Publish raw invalid JSON, read DLQ | DB unchanged, message rejected |
| AC-06 | Insufficient stock | Publish quantity exceeding available stock | Complete DB rollback, event enters DLQ |
| AC-07 | Crash before DB commit | Kill consumer at pre-commit failpoint | DB rolls back, broker requeues, another consumer commits once |
| AC-08 | Crash after DB commit before ACK | Kill consumer right at boundary | Broker requeues, inbox skips, stock still decremented once |
| AC-09 | ACK protocol failure | Observe channel close or test double throwing `IOException` | Never sends a second NACK/ACK on the old tag |
| AC-10 | DB downtime | Stop lab DB while RabbitMQ stays up | Never ACKs erroneously; event quarantined per lab policy |
| AC-11 | Publisher retry | Publish same business `eventId` twice | Inbox deduplicates, no double business mutation |
| AC-12 | Controlled DLQ replay | Use resolved test failure message | Replayed under rate limit and confirm verified |
| AC-13 | Complete metrics | Management/Prometheus/Micrometer | Shows ready, unacked, redeliveries, duplicates, and DLQ |
| AC-14 | Isolation | Dedicated Docker/Testcontainers/vhost/test queue | Zero impact on production data |

**Evaluation warning:** `basicAck` is one-way; verify AC-03 via **code order + transaction tests + fault injection**, rather than treating a local log line as a broker ACK confirmation.

### 20.1. Learner Measurement Table

| Run | Deliveries Received | Unique Inbox | Reservation Rows | Stock Change | ACK/NACK | DLQ | Notes |
| --- | ---: | ---: | ---: | ---: | --- | ---: | --- |
| Success | Measure | Measure | Measure | Measure | Measure | Measure | Normal path |
| Duplicate | Measure | Measure | Measure | Measure | Measure | Measure | Idempotency |
| Malformed JSON | Measure | Measure | Measure | Measure | Measure | Measure | Permanent reject |
| Insufficient stock | Measure | Measure | Measure | Measure | Measure | Measure | DB rollback |
| Requeue after commit | Measure | Measure | Measure | Measure | Measure | Measure | DB commit-before-ACK |
| Kill before commit | Measure | Measure | Measure | Measure | Measure | Measure | Transaction recovery |
| DB down | Measure | Measure | Measure | Measure | Measure | Measure | Quarantine & replay |

`deliveries` counts **listener invocations**, which can exceed unique `eventId`s. Under redeliveries or producer duplicates, that is expected. The goal is not forcing `deliveries == unique events`, but ensuring **valid side effects commit exactly once**.

## 21. Production Readiness Checklist

| Item | Question to Answer |
| --- | --- |
| Message identity | Is `eventId` immutable across publish retries/replays and validated by the consumer? |
| Business identity | Is there an additional unique key on order/sku/operation if `eventId` changes unexpectedly? |
| Inbox | Unique constraint in DB, shared transaction with business mutation, long enough retention? |
| Spring AOP | Is the service invoked via its bean proxy with no self-invocation or outer transaction wrapping ACK? |
| Commit timing | Has the DB method committed before `basicAck` on every code path? |
| Ack mode | Is the listener factory genuinely `MANUAL` without mixing `AUTO`/`NONE`? |
| Settlement | One terminal ACK/NACK/reject per delivery, matching channel/tag, `multiple=false`? |
| Error classes | Are invalid payloads, business conflicts, and retryable DB errors separated? |
| Retry | Are max attempts, exponential backoff/jitter, delayed retries, or quarantine configured? |
| DLQ | Do error queue/exchange have proper bindings, ownership, retention, alerts, and replay runbook? |
| DLX reliability | Have at-most-once vs. at-least-once dead-letter guarantees been evaluated per queue type? |
| Shutdown | Are `prefetch`, `shutdownTimeout`, `forceStop`, and pod termination grace periods aligned? |
| Concurrency | Does `total consumers × prefetch` fit DB pool/CPU and restart unacked bursts? |
| Async | No early ACK before futures or DB side effects complete? |
| Producer | Are publisher confirms/returns, outbox, and stable retry IDs in place? |
| Monitoring | Ready/unacked/ACK/reject/redelivery, duplicate skips, transaction latency, and DLQ age tracked? |
| Testing | RabbitMQ+DB integration tests, DB rollback, commit-before-ACK crash, duplicates, and DLQ covered? |
| Security | TLS/permissions, secret manager, no sensitive payloads logged, lab isolated from production? |

## 22. Self-Check Questions

1. Why must `channel.basicAck(tag,false)` be placed **after** `inventoryService.reserve(...)` returns rather than immediately after `jdbc.update(...)`?
2. How does Spring `AcknowledgeMode.MANUAL` differ from `AUTO` and `NONE` in settlement timing?
3. Why can `@Transactional` on the listener itself cause an ACK at the end of the method to run **before** DB commit?
4. If DB `COMMIT` succeeds yet the TCP connection to RabbitMQ drops before ACK, what can the broker do?
5. If the broker redelivers E42 when `(inventory-reservation-v1,E42)` is already in the inbox, what should the service return and what should the listener do?
6. Why is deduplicating solely on the `redelivered` flag or `deliveryTag` insufficient?
7. In PostgreSQL, why are `INSERT ... ON CONFLICT DO NOTHING` and a unique constraint better than `SELECT` then `INSERT` across two concurrent consumers?
8. If the inbox insert commits separately before a business update rolls back, what goes wrong on redelivery?
9. Why include a business key `(order_id,sku)` in addition to `eventId`?
10. Does `basicNack(tag,false,false)` trigger a delayed retry? If not, where does the message go in the lab topology?
11. When `basicAck` throws `IOException`, why should you not follow up with `basicNack` on the same tag?
12. What does `basicAck(tag,true)` mean and why is it dangerous when deliveries finish out of order?
13. A listener calls `executor.submit(...)` and returns. When is it safe to ACK without losing work?
14. What did the Section 14 integration test prove? Why is a commit-before-ACK failpoint test still needed?
15. When a DB outage fills the DLQ, why shouldn't you bulk-replay at full speed immediately?
16. Once a producer receives a publisher confirm ACK, what is still not guaranteed on the consumer side?
17. A producer republishes an event with the same `eventId` and `redelivered=false`. Does the idempotency guard still work?
18. If an order already has a reservation yet arrives with a new `eventId`, what does the example transaction roll back?
19. What is an **effectively-once business side effect** within a single DB transaction, and how does it differ from RabbitMQ exactly-once delivery?
20. Describe the test that kills a consumer **after commit yet before ACK** and list the four most important assertions.

## 23. Official References

- [Spring AMQP — AcknowledgeMode Javadoc](https://docs.spring.io/spring-amqp/api/org/springframework/amqp/core/AcknowledgeMode.html): `NONE`, `MANUAL`, `AUTO`, and differences from protocol auto-ack.
- [Spring AMQP — Message Listener Container Attributes](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `acknowledgeMode`, `prefetchCount`, `concurrency`, `shutdownTimeout`, `forceCloseChannel`, and related properties.
- [Spring AMQP — Receiving Messages via @RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html): listener methods accepting `Message`/`Channel` and container factories.
- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): local transactions, channel transactions, DB transaction synchronization, and guarantee boundaries.
- [Spring AMQP — Handling Exceptions](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): `defaultRequeueRejected`, reject/requeue, retry/recoverers, and DLQs.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms.html): `CorrelationData`, mandatory returns, and indeterminate publish outcomes.
- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional`, proxy boundaries, rollback semantics, and propagation.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): `basic.ack`, `basic.nack`, `basic.reject`, requeue/redelivery, and consumer ACK vs. publisher confirm.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): delivery tags, channel-scoped acknowledgements, and `PRECONDITION_FAILED`.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): reject without requeue, dead-letter routing, and durability limitations.
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues): `delivery-limit`, at-least-once dead-lettering, and version-specific semantics.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): queue metrics, `/metrics/detailed`, ACK/redelivery, and node-local scraping.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): managing test brokers/databases and dynamic connection settings.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): `RabbitMQContainer` and integration test setup.
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): `PostgreSQLContainer` for JDBC transaction tests.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): atomic conflict handling with unique constraints.

**Core Takeaway:** to design **manual ACK around business transaction completion**, invoke a **`@Transactional` service through its Spring proxy**, wait for it to **commit and return normally**, and only then call `channel.basicAck(tag,false)`. On business errors, **roll back** and reject/NACK per your DLQ policy; when the channel/connection drops after commit, RabbitMQ may **redeliver**, so an **idempotent inbox + business unique constraint inside the same DB transaction** prevents duplicate side effects. A correct system does not eliminate every duplicate delivery; it guarantees **each business event produces its valid outcome exactly once**, even across crashes and retries.
