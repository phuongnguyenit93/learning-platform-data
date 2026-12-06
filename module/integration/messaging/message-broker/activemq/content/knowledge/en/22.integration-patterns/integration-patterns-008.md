# Outbox, Inbox, and Step-by-Step Processing in Business Workflows

> **Chapter:** Integration Patterns  
> **Focus:** Combining **transactional outbox**, **transactional inbox**, and a **Saga/state machine** to orchestrate an Order → Inventory → Payment workflow over **Apache ActiveMQ Artemis** and Java/Spring Boot. Emphasizes transaction boundaries, preventing message loss and handling duplicates, idempotency, step ordering, recovery, and compensation. Differences to watch when using **ActiveMQ Classic** are called out explicitly rather than assuming both brokers share identical configuration.

## 1. A workflow has three kinds of state and three failure points

A user places order `O-1001`. Order Service saves the order in its own database; Inventory Service reserves stock; Payment Service confirms payment; Order Service then transitions the order to `CONFIRMED`. No service may open a database transaction against another service's database. A message broker transmits commands/events asynchronously.

If Order code does this:

```java
// Anti-pattern: two resources not sharing a single transaction.
orderRepository.save(order);                  // DB may commit.
jmsTemplate.convertAndSend("orders.events", event); // Broker may fail.
```

then there is a **dual-write gap** between the two operations. For example, the DB commits yet the JVM dies before send: the Order exists, yet Inventory never learns about it. Sending JMS before DB commit risks the event arriving ahead of data or the DB rolling back. Meanwhile, if a consumer receives the event, updates its database, and dies before ACK: the broker redelivers, risking double inventory deduction.

We need three separate mechanisms, **not a single "exactly-once" setting**:

| Mechanism | Where does it live? | Problem it solves | What it does not solve by itself |
|---|---|---|---|
| **Transactional outbox** | Event producer, same DB as business state change | Writes business change and **intent to publish** atomically | Publisher may duplicate on lost response; broker must still be durable |
| **Transactional inbox** | Event consumer, same DB as side effect | Prevents re-running DB side effects when the same event redelivers | Does not stop duplicate external HTTP/email calls or semantically identical events with different IDs |
| **Saga / state machine** | Tracks multi-step progress across one or more services | Valid state transitions, timeouts, compensation, and workflow recovery | Does not turn cross-service steps into a single global ACID transaction |

```mermaid
flowchart LR
    U["POST /orders"] --> ODB["Order DB<br/>orders + outbox"]
    ODB --> OP["Outbox relay"]
    OP --> B["Artemis orders.events<br/>ANYCAST queue"]
    B --> IC["Inventory consumer"]
    IC --> IDB["Inventory DB<br/>inbox + reservation + outbox"]
    IDB --> IP["Inventory outbox relay"]
    IP --> BI["Artemis inventory.events"]
    BI --> OS["Order Saga handler<br/>inbox + state transition"]
    OS --> ODB
```

This model is **at-least-once event publication/delivery combined with idempotent processing**, never marketed as end-to-end exactly-once. An event may appear multiple times on the broker, yet the same `eventId` must never cause repeated business effects in the target consumer's database.

## 2. Identifiers: three IDs that must stay separate

| Field | Example | Created by | Used for what? |
|---|---|---|---|
| `orderId` / aggregate ID | `O-1001` | Order Service | Identifies business entity; unique constraint |
| `eventId` | UUID `f2c3...` | Emitting service, created **once before writing outbox** | Inbox deduplication key, retry and replay reconciliation |
| `sagaId` / correlation ID | `S-1001` | Workflow initiator | Links messages belonging to the same workflow |
| `stepId` or `commandId` | `S-1001:reserve-inventory` | Saga/orchestrator | Prevents the same step/command from causing repeated side effects |
| `JMSMessageID` | `ID:...` | JMS provider on send | Diagnoses a single physical send; **unstable across relay retries** |
| `causationId` | Event ID triggering current step | Service emitting next message | Traces which event triggered this command/event |

An **event ID must never be regenerated on publisher retry**. For instance, the publisher sends `E-101`, the broker accepts it, and the network drops before the response returns; the outbox row remains unconfirmed. Next time, the publisher must send the **same `E-101`**. `JMSMessageID` may differ, so consumers deduplicate by `eventId` or an explicit business key.

### 2.1. Separating a physical message from a logical event

```text
Outbox row: eventId=E-101
    |-- publish attempt 1 -> JMSMessageID=ID-A -> broker accepts
    |      (publisher dies before updating outbox)
    |
    |-- publish attempt 2 -> JMSMessageID=ID-B -> broker accepts again
                                  |
                         Inbox sees same E-101
                         -> processes business logic only once
```

**Define success per layer:** outbox `SENT` means the publisher received send completion per provider semantics; inbox `processed` means the consumer's transaction committed; Saga `CONFIRMED` means business state reached after required conditions. Never treat one milestone as a substitute for the other two.

## 3. PostgreSQL schema: each service owns its own database

To keep verification clear, use **two independent databases** in the lab: `order_db` and `inventory_db`. Both may have a table named `outbox_events` because they live in **different databases**. Never span one JDBC transaction across two databases to "simulate" atomicity between services.

### 3.1. Order Service database

```sql
-- Run only on order_db.
CREATE TABLE orders (
    order_id        VARCHAR(64) PRIMARY KEY,
    amount_minor    BIGINT NOT NULL CHECK (amount_minor >= 0),
    status          VARCHAR(32) NOT NULL,
    version         BIGINT NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    event_id         UUID PRIMARY KEY,
    aggregate_id     VARCHAR(64) NOT NULL,
    event_type       VARCHAR(80) NOT NULL,
    destination      VARCHAR(120) NOT NULL,
    payload          TEXT NOT NULL,
    status           VARCHAR(16) NOT NULL DEFAULT 'NEW'
                     CHECK (status IN ('NEW', 'IN_FLIGHT', 'SENT')),
    occurred_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    next_attempt_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    claimed_by       VARCHAR(120),
    claimed_until    TIMESTAMPTZ,
    attempts         INTEGER NOT NULL DEFAULT 0,
    published_at     TIMESTAMPTZ
);

CREATE INDEX ix_outbox_claim
    ON outbox_events (status, next_attempt_at, occurred_at);

CREATE TABLE inbox_events (
    consumer_name VARCHAR(96) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE saga_steps (
    saga_id     VARCHAR(64) NOT NULL,
    step_key    VARCHAR(96) NOT NULL,
    status      VARCHAR(20) NOT NULL,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (saga_id, step_key)
);
```

`orders.status` transitions through application-defined states, e.g., `INVENTORY_PENDING` → `PAYMENT_PENDING` → `CONFIRMED` or `COMPENSATING` → `CANCELLED`. `version` supports optimistic concurrency/conditional updates, while the unique key on `saga_steps` stops the same step from being recorded twice as a new step.

### 3.2. Inventory Service database

```sql
-- Run only on inventory_db.
CREATE TABLE inbox_events (
    consumer_name VARCHAR(96) NOT NULL,
    event_id      UUID NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE inventory_reservations (
    order_id    VARCHAR(64) PRIMARY KEY,
    status      VARCHAR(24) NOT NULL
                CHECK (status IN ('RESERVED', 'RELEASED')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Same outbox_events DDL as Order Service, but inside inventory_db.
CREATE TABLE outbox_events (
    event_id         UUID PRIMARY KEY,
    aggregate_id     VARCHAR(64) NOT NULL,
    event_type       VARCHAR(80) NOT NULL,
    destination      VARCHAR(120) NOT NULL,
    payload          TEXT NOT NULL,
    status           VARCHAR(16) NOT NULL DEFAULT 'NEW'
                     CHECK (status IN ('NEW', 'IN_FLIGHT', 'SENT')),
    occurred_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    next_attempt_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    claimed_by       VARCHAR(120),
    claimed_until    TIMESTAMPTZ,
    attempts         INTEGER NOT NULL DEFAULT 0,
    published_at     TIMESTAMPTZ
);

CREATE INDEX ix_inventory_outbox_claim
    ON outbox_events (status, next_attempt_at, occurred_at);
```

**Note on the example:** the reservation table here simulates a reservation that **always succeeds** for a previously unseen order ID; it does not check actual SKU quantities. With real stock, lock stock rows or run `UPDATE ... WHERE available >= requested` inside the **same transaction** as inbox/outbox, then emit `InventoryReserved` or `InventoryRejected` accordingly.

### 3.3. Why use multiple constraints instead of Java code alone?

- `outbox_events.event_id` keeps one logical event from being duplicated in the publisher DB.
- `inbox_events(consumer_name,event_id)` stops the same consumer from reprocessing a committed event, even when two instances receive it nearly simultaneously.
- `inventory_reservations.order_id` blocks creating two reservations for the same order; event ID dedup **does not replace** business unique constraints if a producer mistakenly emits two different event IDs for one order.
- `orders.version`/conditional status updates prevent concurrent Saga steps from overwriting one another into invalid transitions.

These constraints must reside in the **service's database transaction**, not an in-memory `HashSet` cache; an in-memory cache vanishes on restart and does not synchronize across replicas.

## 4. Transactional outbox: business change and publish intent commit together

A valid order-creation command needs **one** local DB transaction:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order Service
    participant DB as Order DB
    participant R as Outbox Relay
    participant MQ as Artemis
    C->>O: CreateOrder(O-1001)
    O->>DB: BEGIN
    O->>DB: INSERT orders (INVENTORY_PENDING)
    O->>DB: INSERT outbox (E-101, OrderCreated)
    O->>DB: COMMIT (atomically in one DB)
    O-->>C: Accepted / pending
    Note over R,MQ: Relay publishes event outside order-creation TX
    R->>DB: Claim outbox NEW
    R->>MQ: JMS send (eventId E-101)
    MQ-->>R: Completion per JMS provider
    R->>DB: Mark outbox SENT
```

If the DB rolls back, neither the `orders` row nor the `outbox_events` row commits. If the DB commits, there is always **an outbox record** for workers to publish once the broker recovers. **This is the core guarantee**, not whether a direct JMS send succeeded during the HTTP request.

### 4.1. Spring Boot 3 / Jakarta Messaging: sample configuration

Each service uses **a separate database** and **a separate Spring Boot process**. Example Maven dependencies for a service running the code in this lesson:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-jdbc</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-artemis</artifactId>
    </dependency>
    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>
</dependencies>
```

These are **dependency entries** to place into a `pom.xml` with a Spring Boot 3.x parent/BOM and Java 17, not a complete POM. `spring-boot-starter-artemis` provides the `jakarta.jms` client; do not use the old Classic `javax.jms` client in the same example. Example environment configuration for **Order Service**:

```yaml
spring:
  datasource:
    url: ${ORDER_JDBC_URL}
    username: ${ORDER_DB_USER}
    password: ${ORDER_DB_PASSWORD}
  artemis:
    mode: native
    broker-url: ${ARTEMIS_URL:tcp://127.0.0.1:61616}
    user: ${ARTEMIS_USER}
    password: ${ARTEMIS_PASSWORD}
app:
  outbox:
    poll-delay-ms: 1000
```

Inventory Service uses its own `INVENTORY_JDBC_URL`/credentials. `outbox_events.destination` stores the queue name **per event**: `OrderCreated` → `orders.events`, `InventoryReserved` → `inventory.events`, `PaymentRequested` → `payments.commands`. This prevents consumers belonging to different business capabilities from **competing for messages on the same ANYCAST queue**. The destination list must be restricted by a code/config allowlist; never take queue names directly from user requests. **Never** point a single Spring `DataSource` at both Order DB and Inventory DB and call that microservices; ownership and transaction boundaries must remain separate.

### 4.2. Writing the order and outbox in the same JDBC transaction

```java
package lab.orders;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public class OrderCommandService {
    private final JdbcTemplate jdbc;

    public OrderCommandService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public UUID createOrder(String orderId, long amountMinor) {
        if (orderId == null || orderId.isBlank() || amountMinor < 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        UUID eventId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO orders(order_id, amount_minor, status) " +
            "VALUES (?, ?, 'INVENTORY_PENDING')",
            orderId, amountMinor);
        jdbc.update(
            "INSERT INTO outbox_events " +
            "(event_id, aggregate_id, event_type, destination, payload) " +
            "VALUES (?, ?, 'OrderCreated', 'orders.events', ?)",
            eventId, orderId, "OrderCreated:" + orderId);
        return eventId;
    }
}
```

`@Transactional` uses Order DB's **local JDBC transaction**; it does not touch JMS. When either `INSERT` fails, the whole transaction rolls back. `eventId` is generated once and stored in the outbox. The HTTP layer should return status `INVENTORY_PENDING` (or `202 Accepted` per API contract) instead of claiming the entire workflow is complete.

**Beware of order-creation retries:** if an HTTP client times out and retries `createOrder`, it could generate **two event IDs** for the same logical intent. The `orders.order_id` key blocks the duplicate row, yet the API must handle the request's idempotency key and return the prior outcome rather than treating every unique-key violation as a reason to emit a new event.

## 5. Outbox relay: safe claiming, JMS send, then state confirmation

Publishers must not simply select all `NEW` rows and send them across multiple replicas. If two instances read the same row, they will send duplicates constantly. With PostgreSQL, a practical pattern is **batch claiming in a short DB transaction** using `FOR UPDATE SKIP LOCKED` and a **lease**. Once the claim commits, send via JMS outside the DB transaction; finally mark the row `SENT`.

### 5.1. SQL claiming rows concurrently across multiple workers

```sql
WITH picked AS (
    SELECT event_id
    FROM outbox_events
    WHERE next_attempt_at <= now()
      AND (
          status = 'NEW'
          OR (status = 'IN_FLIGHT' AND claimed_until < now())
      )
    ORDER BY occurred_at, event_id
    LIMIT 20
    FOR UPDATE SKIP LOCKED
)
UPDATE outbox_events AS o
SET status = 'IN_FLIGHT',
    claimed_by = 'publisher-instance-7',
    claimed_until = now() + INTERVAL '60 seconds',
    attempts = o.attempts + 1
FROM picked AS p
WHERE o.event_id = p.event_id
RETURNING o.event_id, o.aggregate_id, o.event_type,
          o.destination, o.payload, o.attempts;
```

This `UPDATE ... RETURNING` is **one atomic statement on PostgreSQL**. `SKIP LOCKED` lets relay instances pick distinct rows without blocking each other on the same lock set; if a relay dies, `claimed_until` expires and another instance can reclaim the row. In production code, `claimed_by` must be a unique instance/run ID, not a hardcoded string.

**Never hold row locks while sending to JMS.** Wrapping both `SELECT FOR UPDATE` and a remote broker call in one DB transaction holds locks and connections whenever the broker slows down or disconnects. Claim + lease keeps DB transactions short in exchange for allowing **duplicate publishes** if a lease expires or a relay dies at an inconvenient moment.

### 5.2. Java configuration for persistent sends and JMS-transacted listeners

Create `MessagingConfig.java` in each service. With Spring Boot 3.x:

```java
package lab.messaging;

import jakarta.jms.ConnectionFactory;
import jakarta.jms.DeliveryMode;
import org.springframework.boot.autoconfigure.jms.DefaultJmsListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jms.config.DefaultJmsListenerContainerFactory;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.jms.annotation.EnableJms;

@Configuration
@EnableJms
@EnableScheduling
public class MessagingConfig {

    @Bean
    public JmsTemplate jmsTemplate(ConnectionFactory cf) {
        JmsTemplate template = new JmsTemplate(cf);
        template.setExplicitQosEnabled(true);
        template.setDeliveryMode(DeliveryMode.PERSISTENT);
        return template;
    }

    @Bean(name = "jmsListenerContainerFactory")
    public DefaultJmsListenerContainerFactory jmsListenerContainerFactory(
            ConnectionFactory cf,
            DefaultJmsListenerContainerFactoryConfigurer configurer) {
        DefaultJmsListenerContainerFactory factory =
                new DefaultJmsListenerContainerFactory();
        configurer.configure(factory, cf);
        factory.setSessionTransacted(true);
        factory.setConcurrency("1-4");
        return factory;
    }
}
```

`setSessionTransacted(true)` on the listener creates a **local JMS transaction** for receive/ACK. It does not mean Spring coordinates **XA/JTA 2PC** with JDBC. In the outbox/inbox design below, the JDBC transaction **commits before** the listener returns and the container commits JMS, so crashes in between can trigger redelivery, handled by the inbox.

### 5.3. Java outbox relay with lease and backoff

Create `OutboxRelay.java` in **each service** (same logic, with DB and destinations determined by service config):

```java
package lab.messaging;

import jakarta.jms.TextMessage;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jms.core.JmsTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.UUID;

record OutboxRow(UUID eventId, String aggregateId,
                 String eventType, String destination,
                 String payload, int attempts) {}

@Component
public class OutboxRelay {
    private static final Logger log =
            LoggerFactory.getLogger(OutboxRelay.class);

    private final JdbcTemplate jdbc;
    private final JmsTemplate jms;
    private final String workerId = UUID.randomUUID().toString();

    public OutboxRelay(JdbcTemplate jdbc, JmsTemplate jms) {
        this.jdbc = jdbc;
        this.jms = jms;
    }

    @Scheduled(fixedDelayString = "${app.outbox.poll-delay-ms:1000}")
    public void publishBatch() {
        List<OutboxRow> rows = jdbc.query("""
            WITH picked AS (
                SELECT event_id FROM outbox_events
                WHERE next_attempt_at <= now()
                  AND (status = 'NEW'
                       OR (status = 'IN_FLIGHT'
                           AND claimed_until < now()))
                ORDER BY occurred_at, event_id
                LIMIT 20
                FOR UPDATE SKIP LOCKED
            )
            UPDATE outbox_events o
            SET status = 'IN_FLIGHT',
                claimed_by = ?,
                claimed_until = now() + INTERVAL '60 seconds',
                attempts = o.attempts + 1
            FROM picked p
            WHERE o.event_id = p.event_id
            RETURNING o.event_id, o.aggregate_id,
                      o.event_type, o.destination, o.payload, o.attempts
            """,
            (rs, rowNum) -> new OutboxRow(
                    rs.getObject("event_id", UUID.class),
                    rs.getString("aggregate_id"),
                    rs.getString("event_type"),
                    rs.getString("destination"),
                    rs.getString("payload"),
                    rs.getInt("attempts")),
            workerId);

        for (OutboxRow row : rows) {
            try {
                jms.send(row.destination(), session -> {
                    TextMessage message =
                            session.createTextMessage(row.payload());
                    message.setStringProperty(
                            "eventId", row.eventId().toString());
                    message.setStringProperty(
                            "aggregateId", row.aggregateId());
                    message.setStringProperty(
                            "eventType", row.eventType());
                    return message;
                });

                int changed = jdbc.update("""
                    UPDATE outbox_events
                    SET status = 'SENT', published_at = now(),
                        claimed_by = NULL, claimed_until = NULL
                    WHERE event_id = ?
                      AND status = 'IN_FLIGHT' AND claimed_by = ?
                    """, row.eventId(), workerId);

                if (changed != 1) {
                    log.warn("Outbox lease changed after send eventId={}",
                             row.eventId());
                }
            } catch (RuntimeException failure) {
                // Bounded exponential retry, in seconds: 5, 10, 20, ...
                long delay = Math.min(300L,
                        5L * (1L << Math.min(6, row.attempts() - 1)));
                jdbc.update("""
                    UPDATE outbox_events
                    SET status = 'NEW', next_attempt_at = now() +
                        (? * INTERVAL '1 second'),
                        claimed_by = NULL, claimed_until = NULL
                    WHERE event_id = ?
                      AND status = 'IN_FLIGHT' AND claimed_by = ?
                    """, delay, row.eventId(), workerId);
                log.warn("Outbox publish pending eventId={} attempt={}",
                         row.eventId(), row.attempts(), failure);
            }
        }
    }
}
```

**Exact scope of the example:** the relay marks `SENT` **only after** `JmsTemplate.send` returns. With properly configured client/broker, this signals provider send completion, **not** consumer processing. To avoid marking success when a broker **DROPs** messages, configure Artemis to store or explicitly reject (`PAGE`, `BLOCK`, or `FAIL` per SLA), use **PERSISTENT** delivery, broker persistence, and proper confirmations; never equate `SENT` with end-to-end completion.

**A 60-second lease is a lab parameter, not a universal constant.** If a send blocks longer than 60 seconds, another worker can reclaim and duplicate-publish. Production must bound transport/operation timeouts, renew leases or size them appropriately, monitor overdue `IN_FLIGHT` rows, and keep publishers idempotent. A DB error on the `SENT` update after broker receipt causes the row to be re-sent; **that is an expected duplicate**, not a reason to skip the inbox.

### 5.4. Three failure windows of the outbox relay

| Crash point | Outbox DB | Broker | Recovery consequence |
|---|---|---|---|
| After order commit, before relay claim | `NEW` | Event not yet published | Relay sends for the first time on recovery |
| After claim, before broker receipt | `IN_FLIGHT` | May lack message | Lease expires, then relay re-sends |
| Broker received, before `SENT` commits | `IN_FLIGHT` | May **already have event** | Relay re-sends same `eventId`; inbox blocks duplicates |
| After `SENT` | `SENT` | Event reported sent by provider | Consumer may still not have processed it or it entered DLQ |

`SKIP LOCKED` + lease coordinates **concurrent publishers**, yet does not guarantee exactly-once publication. Do not delete `SENT` rows immediately when messages leave queues; retain per audit/reconciliation windows alongside inbox and Saga.

## 6. Transactional inbox: DB side effects and dedup record must commit together

Inventory Service receives `OrderCreated(E-101, O-1001)`. With a JMS transacted listener, if the handler throws an exception, the JMS session rolls back and the broker redelivers per policy; if the handler returns normally, the container commits the JMS session. Yet **if the DB committed and the JVM died before JMS ACK/commit**, the message can return.

Transactional inbox closes this exact window by inserting the `inbox_events` row and applying business mutations inside **one DB transaction**:

```mermaid
sequenceDiagram
    participant MQ as Artemis
    participant L as Inventory JMS Listener
    participant DB as Inventory DB
    MQ->>L: OrderCreated(E-101)
    L->>DB: BEGIN
    L->>DB: INSERT inbox(E-101) ON CONFLICT DO NOTHING
    alt New event
        L->>DB: INSERT reservation(O-1001)
        L->>DB: INSERT outbox(InventoryReserved)
    else Event already present
        Note over L,DB: Do not execute side effects again
    end
    L->>DB: COMMIT
    L-->>MQ: Return normally; JMS local commit / ACK
    Note over MQ,L: If ACK is lost, broker may redeliver E-101
```

**Ordering is critical:** DB commit **before** JMS ACK gives **at-least-once + inbox deduplication** without XA. If you ACK before DB commit, a crash can lose work because the broker will not redeliver while the database never saved the effects.

### 6.1. Listener and service code cleanly separating two transactions

Listener in Inventory Service:

```java
package lab.inventory;

import jakarta.jms.JMSException;
import jakarta.jms.TextMessage;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;
import java.util.UUID;

@Component
public class OrderCreatedListener {
    private final ReservationService service;

    public OrderCreatedListener(ReservationService service) {
        this.service = service;
    }

    @JmsListener(destination = "orders.events",
                 containerFactory = "jmsListenerContainerFactory")
    public void handle(TextMessage message) throws JMSException {
        String type = message.getStringProperty("eventType");
        if (!"OrderCreated".equals(type)) {
            throw new IllegalArgumentException("Unexpected eventType: " + type);
        }
        UUID eventId = UUID.fromString(
                message.getStringProperty("eventId"));
        String orderId = message.getStringProperty("aggregateId");
        service.reserve(eventId, orderId);
    }
}
```

The DB service is a **separate bean** so calls pass through the Spring proxy and actually activate `@Transactional`:

```java
package lab.inventory;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public class ReservationService {
    private static final String CONSUMER = "inventory-order-created";
    private final JdbcTemplate jdbc;

    public ReservationService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void reserve(UUID eventId, String orderId) {
        int accepted = jdbc.update("""
            INSERT INTO inbox_events (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """, CONSUMER, eventId);

        if (accepted == 0) {
            return; // Duplicate: side effect already committed previously.
        }

        // Lab: reservation defaults to succeeding for a new order.
        int reserved = jdbc.update("""
            INSERT INTO inventory_reservations (order_id, status)
            VALUES (?, 'RESERVED')
            ON CONFLICT (order_id) DO NOTHING
            """, orderId);
        if (reserved == 0) {
            return; // Business key already exists; do not emit another result.
        }

        UUID responseEventId = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO outbox_events
                (event_id, aggregate_id, event_type, destination, payload)
            VALUES (?, ?, 'InventoryReserved', 'inventory.events', ?)
            """, responseEventId, orderId,
                "InventoryReserved:" + orderId);
    }
}
```

**Failure window analysis:**

1. Error at `INSERT inbox`/`INSERT reservation`/`INSERT outbox`: DB transaction rolls back **all three**, listener throws, JMS session rolls back; next attempt can reprocess.
2. DB commits, listener returns normally, yet **JMS commit/ACK loses response**: broker redelivers, `INSERT inbox ... ON CONFLICT DO NOTHING` returns 0, service skips creating a second reservation/outbox, listener exits normally and ACKs JMS.
3. Two replicas receive two physical copies with the same `eventId`: the DB unique constraint for `consumer_name` ensures only one transaction writes side effects (the other waits/inserts zero per commit result).
4. Two **different `eventId`s** for the same `orderId`: inbox does not catch differing event keys; the `inventory_reservations.order_id` unique constraint blocks reserving twice by business key.

**Important limitation:** if a reservation already exists in `RELEASED` state, the lab's `ON CONFLICT DO NOTHING` will not automatically re-reserve; real domains need valid state transitions and explicit command IDs without reusing stale commands. To deduct real stock, subtract stock via an atomic conditional update inside the same transaction and emit `InventoryRejected` when insufficient.

### 6.2. Never mark the inbox in one transaction and run business logic in another

Common mistake:

```text
Transaction A: INSERT inbox(eventId) -> COMMIT
Application crash
Transaction B: update reservation -> never ran
Message redelivery -> inbox already exists -> skipped
```

Result: **the event is marked processed while side effects never occurred**. To prevent this, the inbox row and internal side effects **must share one DB transaction**. Likewise, if the consumer emits a downstream event, write the response outbox **in the same transaction** so no reservation succeeds without emitting `InventoryReserved`.

### 6.3. Inbox does not mean "delete every duplicate globally"

The inbox is an idempotent processing log for a single consumer. One event can be processed independently by **multiple subscribers/services**; hence the key is `(consumer_name, event_id)`, not system-wide `event_id` alone. `consumer_name` must be a stable logical handler name, not varying per pod or deploy.

If inbox rows are purged before an event can be redelivered/replayed, old duplicates can re-trigger side effects. Retention must exceed broker retry/DLQ replay/audit windows, or business unique constraints must continue guarding. Never treat inbox tables as disposable temporary caches.

## 7. Saga: processing business workflows **step by step**, not via long-lived transactions

An Order–Inventory–Payment workflow often spans seconds or minutes. You cannot hold a JDBC transaction open while waiting for Inventory and Payment to reply; that holds DB locks, connections, and tightly couples services. Instead, each step is **a short local transaction** that persists current state and an outbox command/event, then waits for the next step's message.

### 7.1. Choreography vs. orchestration

| Approach | Who decides the next step? | Pros | Risks / when unsuitable |
|---|---|---|---|
| **Choreography** | Each service reacts to events it cares about | Simple for short workflows, no coordinator needed | Flow logic is scattered; hard to track timeouts/compensation as steps grow |
| **Orchestration** | A Saga orchestrator manages state, sends commands, waits for result events | Full state machine, timeouts, compensation, and auditing are visible in one place | Orchestrator needs persistence, HA, and duplicate/late event handling |

In the example, **Order Service** holds the Saga state machine and decides steps; **Inventory** and **Payment** are participants. Do not share one queue across all participants. Example event/command destinations:

| Artemis destination | Message type | Who consumes? |
|---|---|---|
| `orders.events` | `OrderCreated` | Inventory Service starts reservation (simple choreography for the first step) |
| `inventory.events` | `InventoryReserved`, `InventoryRejected`, `InventoryReleased` | Order Saga handler |
| `payments.commands` | `AuthorizePayment` | Payment Service |
| `payments.events` | `PaymentAuthorized`, `PaymentDeclined` | Order Saga handler |
| `inventory.commands` | `ReleaseInventory` | Inventory Service |

For **pure orchestration**, Order Service could publish `ReserveInventory` to `inventory.commands` right after order creation instead of letting Inventory react to `OrderCreated`. Both variants are valid; when implementing, **choose one clear workflow**—never emit both `OrderCreated` and `ReserveInventory` and cause Inventory to reserve twice. The end-to-end code below uses `OrderCreated` to initiate reservation, then Order Saga orchestrates Payment/compensation.

### 7.2. State machine and failure branches

```mermaid
stateDiagram-v2
    [*] --> INVENTORY_PENDING
    INVENTORY_PENDING --> PAYMENT_PENDING: InventoryReserved
    INVENTORY_PENDING --> CANCELLED: InventoryRejected
    INVENTORY_PENDING --> COMPENSATING: Reserve timeout / outcome uncertain
    PAYMENT_PENDING --> CONFIRMED: PaymentAuthorized
    PAYMENT_PENDING --> COMPENSATING: PaymentDeclined / timeout
    COMPENSATING --> CANCELLED: InventoryReleased and required compensations confirmed
    CONFIRMED --> [*]
    CANCELLED --> [*]
```

**Timeout note:** if Inventory is slow, timeout expiration does not prove reservation failed. An `InventoryReserved` event can arrive **after** Order begins canceling. The Saga must take explicit action (e.g., send `ReleaseInventory` if stock was reserved) rather than silently ignoring the late event and leaving an orphaned reservation forever.

**Payment note:** a payment request timeout is also an **unknown outcome**. Never call `RefundPayment` solely on timeout without knowing whether the charge occurred; query by payment idempotency key, wait for the provider result, or run reconciliation before compensating.

### 7.3. Conditional state transition table

| Current state | Event / timeout | New state | Outbox message in **same local DB transaction** |
|---|---|---|---|
| `INVENTORY_PENDING` | `InventoryReserved` | `PAYMENT_PENDING` | `AuthorizePayment` to `payments.commands` |
| `INVENTORY_PENDING` | `InventoryRejected` | `CANCELLED` | `OrderCancelled` if notification needed |
| `PAYMENT_PENDING` | `PaymentAuthorized` | `CONFIRMED` | `OrderConfirmed` if notification needed |
| `PAYMENT_PENDING` | `PaymentDeclined` | `COMPENSATING` | `ReleaseInventory` to `inventory.commands` |
| `COMPENSATING` | `InventoryReleased` | `CANCELLED` | `OrderCancelled` |
| `CANCELLED`/`COMPENSATING` | Late `InventoryReserved` | Keep state / reconcile per business rules | Emit `ReleaseInventory` **only once for that step** |
| `CONFIRMED` | Invalid duplicate/late event | Do not transition arbitrarily | Record, check for duplicate, alert if anomalous |

A `Saga` is not an in-memory chain of `if/else` statements. After each event, durably persist **state**, transition reason, processed events, and the next command so another instance can resume after a crash.

### 7.4. Java: transitioning state and emitting Payment command **atomically**

Example Order Saga handler receiving `InventoryReserved`. The listener uses the same JMS local-transaction `@JmsListener` pattern as Inventory, invoking a **separate service bean** with `@Transactional` to commit the DB before JMS ACK.

```java
package lab.orders;

import jakarta.jms.JMSException;
import jakarta.jms.TextMessage;
import org.springframework.jms.annotation.JmsListener;
import org.springframework.stereotype.Component;
import java.util.UUID;

@Component
public class InventoryResultListener {
    private final OrderSagaService saga;

    public InventoryResultListener(OrderSagaService saga) {
        this.saga = saga;
    }

    @JmsListener(destination = "inventory.events",
                 containerFactory = "jmsListenerContainerFactory")
    public void handle(TextMessage message) throws JMSException {
        UUID eventId = UUID.fromString(
                message.getStringProperty("eventId"));
        String orderId = message.getStringProperty("aggregateId");
        String eventType = message.getStringProperty("eventType");

        if ("InventoryReserved".equals(eventType)) {
            saga.onInventoryReserved(eventId, orderId);
        } else {
            throw new IllegalArgumentException(
                "Unhandled inventory eventType: " + eventType);
        }
    }
}
```

The handler below implements the **happy path** and rejects invalid state transitions via rollback. `InventoryRejected` and late-event branches need separate handlers per Table 7.3 (do not assume this class alone is a complete production Saga):

```java
package lab.orders;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.UUID;

@Service
public class OrderSagaService {
    private static final String CONSUMER = "order-inventory-results";
    private final JdbcTemplate jdbc;

    public OrderSagaService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void onInventoryReserved(UUID eventId, String orderId) {
        int first = jdbc.update("""
            INSERT INTO inbox_events(consumer_name, event_id)
            VALUES (?, ?) ON CONFLICT DO NOTHING
            """, CONSUMER, eventId);
        if (first == 0) {
            return; // Duplicate delivery of same event.
        }

        int changed = jdbc.update("""
            UPDATE orders
            SET status = 'PAYMENT_PENDING', version = version + 1
            WHERE order_id = ? AND status = 'INVENTORY_PENDING'
            """, orderId);
        if (changed != 1) {
            // Production: handle late result or unexpected state
            // according to the Saga transition table.
            throw new IllegalStateException(
                    "Invalid InventoryReserved transition: " + orderId);
        }

        int stepInserted = jdbc.update("""
            INSERT INTO saga_steps(saga_id, step_key, status)
            VALUES (?, 'authorize-payment', 'REQUESTED')
            ON CONFLICT DO NOTHING
            """, orderId);
        if (stepInserted != 1) {
            throw new IllegalStateException(
                    "Payment step already requested: " + orderId);
        }

        UUID commandEventId = UUID.randomUUID();
        jdbc.update("""
            INSERT INTO outbox_events
              (event_id, aggregate_id, event_type, destination, payload)
            VALUES (?, ?, 'AuthorizePayment',
                    'payments.commands', ?)
            """, commandEventId, orderId,
                "AuthorizePayment:" + orderId);
    }
}
```

**Guarantees:** updating `orders`, inserting `inbox_events`, inserting `saga_steps`, and inserting `outbox_events` all happen in **one Order DB transaction**. If any fails, all roll back and the broker can redeliver `InventoryReserved`. If the DB commits and JMS ACK fails, the inbox stops emitting a second Payment command for the **same event ID**.

**Concurrent/late events issue:** if two messages with different event IDs both report `InventoryReserved` for one order, `status='INVENTORY_PENDING'` ensures only one transaction transitions state; the other must be classified as a duplicate business outcome or late event. Never simply throw exceptions forever on every late result, because that causes hot redeliveries/DLQs and skips compensation. In production, use a tested transition table with version/locking and explicit late-event policies.

### 7.5. Compensation is a **new business action**, not an ACID rollback

Payment Service returns `PaymentDeclined` after Inventory reserved stock. Order Saga cannot roll back the `inventory_reservations` transaction already committed in another database. It must:

1. In an **Order DB transaction**, transition `PAYMENT_PENDING → COMPENSATING` and write an outbox `ReleaseInventory` with a stable `commandId`/`stepId`.
2. Relay sends `ReleaseInventory` to `inventory.commands`. Retries may deliver the physical command multiple times.
3. Inventory Service uses **inbox dedup** by event/command ID and a **business guard** on the order reservation, updating `RESERVED → RELEASED` in its own transaction and writing outbox `InventoryReleased`.
4. Order Saga receives `InventoryReleased`, transitions `COMPENSATING → CANCELLED`, and records completion.

A compensating action must be **idempotent**: receiving `ReleaseInventory` twice must not add stock back twice. Example statement in Inventory DB:

```sql
UPDATE inventory_reservations
SET status = 'RELEASED'
WHERE order_id = 'O-1001' AND status = 'RESERVED';
```

With real stock, the state update and stock restoration must sit in the **same DB transaction**, and stock may only be incremented if the status update modified 1 row. `UPDATE status` alone does not restore stock; the minimal schema in section 3 does not model a stock table yet.

**Compensation can also fail.** If Inventory Service is offline, remain in `COMPENSATING` with the outbox command retrying; raise an alert/assign an owner when SLA is breached. Never mark `CANCELLED` before receiving the required compensation confirmations per business contract.

### 7.6. Timeouts, delayed events, and avoiding hot loops

At `INVENTORY_PENDING`, the Saga persists a business deadline (production should include a `step_deadline_at` column or a timeouts table). A scheduler picks overdue steps using locking/leases, and **within the same transaction**:

```sql
-- Illustrates transition for one order already selected/locked by scheduler.
UPDATE orders
SET status = 'COMPENSATING', version = version + 1
WHERE order_id = 'O-1001'
  AND status = 'INVENTORY_PENDING';
```

Only when 1 row is updated should you write the corresponding investigation/cancel/compensation outbox command; if status already changed, do not emit duplicate timeout events. For an Inventory timeout where reservation status is unknown, `ReleaseInventory` should handle "not reserved / already released" safely, and the system must still accept a late `InventoryReserved` and handle it per the transition table.

**Never rely on JMS TTL as the Saga's sole clock.** Expiring messages or routing to an expiry address does not replace a business state machine with auditing, timeouts, and compensation.

## 8. Artemis broker: separate queues, persistence, redelivery, and DLQ

**Outbox/inbox does not replace reliable broker configuration.** If the relay marks `SENT` while the broker is configured to `DROP` messages when an address is full, the outbox has no way to know the event was discarded. Therefore, pair storage and feedback policies matching your business contract.

Example using **Artemis ANYCAST queues** (each message goes to a designated business queue). Insert these elements into the **existing `<addresses>` block** of `broker.xml`; do not treat this as a full broker file:

```xml
<address name="orders.events">
    <anycast><queue name="orders.events"/></anycast>
</address>
<address name="inventory.events">
    <anycast><queue name="inventory.events"/></anycast>
</address>
<address name="inventory.commands">
    <anycast><queue name="inventory.commands"/></anycast>
</address>
<address name="payments.commands">
    <anycast><queue name="payments.commands"/></anycast>
</address>
<address name="payments.events">
    <anycast><queue name="payments.events"/></anycast>
</address>
<address name="DLQ">
    <anycast><queue name="DLQ"/></anycast>
</address>
```

Example policy to insert into existing `<address-settings>` (`orders.#`, `inventory.#`, `payments.#` are Artemis wildcards; verify syntax/wildcard delimiters for your broker/version):

```xml
<address-setting match="orders.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>8</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>60000</max-redelivery-delay>
    <address-full-policy>PAGE</address-full-policy>
</address-setting>
<address-setting match="inventory.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>8</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>60000</max-redelivery-delay>
    <address-full-policy>PAGE</address-full-policy>
</address-setting>
<address-setting match="payments.#">
    <dead-letter-address>DLQ</dead-letter-address>
    <max-delivery-attempts>8</max-delivery-attempts>
    <redelivery-delay>2000</redelivery-delay>
    <redelivery-delay-multiplier>2.0</redelivery-delay-multiplier>
    <max-redelivery-delay>60000</max-redelivery-delay>
    <address-full-policy>PAGE</address-full-policy>
</address-setting>
```

In production, also configure `max-size-bytes`/paging capacity, disk reserves, broker persistence/journal, and per-service permissions. `PAGE` absorbs backlog on disk yet **is not infinite capacity**; verify policies per address and alert on paging/storage. Where losing events is unacceptable, **never use `DROP`** on business addresses. `BLOCK`/`FAIL` can be used if publishers have timeouts, backoff, and safe outbox retries.

### 8.1. Keep queue mapping clear when fan-out is needed

In the example, `orders.events` is a **queue** consumed by Inventory for `OrderCreated`. If an event must be consumed independently by multiple services (Inventory, Analytics, Fraud), **one ANYCAST queue does not give each service a copy**: consumers compete for messages. When fan-out is needed, consider:

- An Artemis `MULTICAST` address with separate **subscription queues** or durable subscriptions as offline requirements dictate.
- Or publishing distinct events/commands to dedicated ANYCAST queues via routing/outbox design.

Do not confuse `outbox` with broadcast: outbox only guarantees the publish intent is saved in the DB; broker topology determines how many consumers receive each copy.

### 8.2. Provider-dependent details

Events sent via Java `JmsTemplate` are marked `PERSISTENT` in the example, yet crash recovery still depends on broker persistence, journal sync, transport confirmations, and transaction mode. With the **Artemis Core JMS client**, waiting for durable send confirmation such as `blockOnDurableSend` is provider-specific; losing a connection mid-send can still yield an **unknown outcome**. Outbox retries with the same event ID plus inbox dedup handle this case.

Artemis also supports duplicate detection via dedicated property `_AMQ_DUPL_ID`. It can be used alongside `eventId` after verifying cache/retention/persistence limits, **never** replacing the inbox with a broker cache; caches are bounded and do not guard consumer database side effects.

## 9. Ordering and concurrency

A common mistake after deploying multi-replica outboxes is assuming `ORDER BY occurred_at` in `SELECT ... SKIP LOCKED` guarantees events **are consumed in order**. It only orders **claim candidates**; worker A can send version 2 slower than worker B sends version 3, or version 2 can land in the DLQ while version 3 is processed.

### 9.1. Adding an aggregate version

When an aggregate emits a sequence of interdependent events, add:

```sql
-- Example schema change in order_db; requires controlled migration.
ALTER TABLE outbox_events
ADD COLUMN aggregate_version BIGINT;

CREATE INDEX ix_outbox_aggregate_version
ON outbox_events(aggregate_id, aggregate_version);
```

The application assigns `aggregate_version` from the order's version **in the same transaction updating order/outbox**. Consumers store/check the last applied version; **older** events are skipped idempotently, while **future** events are buffered or retried with bounds and missing-predecessor alerts. Exact mechanics depend on which events can run concurrently and which require strict sequencing.

If strict per-aggregate ordering is needed, also choose:

1. Relay withholds later-version events until prior versions resolve, or partitions by aggregate ID.
2. Queue/consumer concurrency is designed so two steps for the same order cannot execute concurrently illegally.
3. Conditional updates/optimistic locking and a state machine handle duplicates, late arrivals, and out-of-order events in the DB.

**Global ordering across multiple services cannot be achieved with timestamps alone.** Host clocks skew, commit order differs from event creation order, and queues have independent lifecycles.

### 9.2. Two levels of idempotency

| Level | Key | Prevents what bug? |
|---|---|---|
| Message/event delivery | `(consumer_name,eventId)` | Retrying/replaying the same physical event or two broker copies of the same logical event |
| Business command/effect | `orderId`, `stepId`, `paymentIdempotencyKey` | Two distinct events attempting to reserve stock or charge once more |

For example, Payment Service calling a payment gateway must pass an **idempotency key stable per Saga and operation** (such as `S-1001:authorize-payment`) and persist payment state locally; duplicate `AuthorizePayment` requests—even with **different `eventId`s**—must return **the same result** without creating a second charge. If the gateway times out yet the charge may have succeeded, query status by key before retrying or compensating.

## 10. Failure matrix: do not hide uncertainty windows

| Where failure happens | Observable DB/broker state | Proper recovery |
|---|---|---|
| Order DB rolls back on order creation | No new `orders` or `outbox` row | Return error / let client retry with idempotency key |
| Order DB commits, broker is down | `orders` + outbox `NEW`/`IN_FLIGHT`; broker lacks event | Relay retries when broker recovers; publish intent is never lost |
| Relay sends successfully, dies before updating `SENT` | Broker has event; DB still `IN_FLIGHT` | Lease expires → re-sends same `eventId`; inbox blocks duplicates |
| Two relays claim concurrently | `SKIP LOCKED` normally partitions unlocked rows | Lease expiry/send race can still duplicate; consumer is idempotent |
| Inventory DB fails before commit | Inbox, reservation, response outbox all roll back | JMS local rollback → broker redelivers |
| Inventory DB commits, JMS ACK does not commit | Reservation + inbox + response outbox exist | Redelivery → inbox conflict → ACK again, no second reservation |
| Two business events share `orderId` | Inbox sees two different `eventId`s | Business unique key / step ID blocks duplicate effect |
| Payment result arrives after Order canceled | Order state already changed | Transition table/compensation handles late event; never ignore silently |
| Compensation command sent twice | Inventory receives multiple `ReleaseInventory` copies | Inbox + conditional transition `RESERVED → RELEASED`; never restore stock twice |
| Poison message due to bad schema | Repeated JMS rollbacks, then moves to DLQ after budget | Quarantine/investigate/fix handler; owner-controlled replay, no auto-loop |
| Inbox retention purged too early | Old event replayed with no dedup row left | Size retention to replay window and long-lived business keys |
| Outbox relay hangs when broker is full | `IN_FLIGHT` lease may expire | Bound send timeout, handle backpressure, renew leases; monitor |

**Two particularly dangerous "unknown outcomes":** producer does not know if the broker accepted the message, and Saga does not know if an external system executed the side effect. Both require **idempotency keys, durable logs, and reconciliation procedures**, not merely immediate `catch -> retry`.

## 11. Operations and end-to-end pipeline observability

Never monitor queue depth alone and conclude the system is healthy. An order can be stuck in `PAYMENT_PENDING` because the outbox has not sent yet, because the payment worker sits in the DLQ, or because the reply event arrived yet the Order inbox errored.

| Metric / state | Source | Operational meaning |
|---|---|---|
| `outbox_pending_count` by `NEW/IN_FLIGHT` | Order/Inventory/Payment DB | Events waiting to publish; grows during broker outage or weak relays |
| `oldest_outbox_age_seconds` | DB outbox | Age of oldest unpublished record; SLA breach indicator |
| `outbox_publish_failures` and `attempts` | Relay | Broker errors, throughput, retry storms, or stale leases |
| `inbox_duplicates_total` | Consumer DB/service | Redelivery rate and dedup effectiveness |
| Queue ready/delivering/scheduled count | Artemis management | Backlog, in-flight, waiting for retry |
| DLQ count/oldest age | Broker | Poison messages needing owner/triage and controlled replay |
| Saga count/age by status | Order DB | `INVENTORY_PENDING`, `PAYMENT_PENDING`, `COMPENSATING` exceeding SLA |
| Payment reconciliation pending | Payment DB/gateway | Unknown external outcomes or awaiting final settlement |
| Consumer processing latency and error rate | Service metrics/traces | Bottlenecks and downstream health |
| Broker paging, disk, memory | Artemis | Capacity ensuring publishers/consumers keep operating |

### 11.1. Alert on *age* and state, not raw count alone

A system with 20,000 queued messages, steady consumers, and low message age may be healthy for a batch workload; conversely, just 20 messages with `oldest_outbox_age=4 hours` can indicate a stuck publisher. Alerts should combine **throughput, age, retry rate, DLQ, and Saga deadlines** against business thresholds.

Example runbook when `Order O-1001` is stuck in `PAYMENT_PENDING`:

1. Inspect `orders.status/version` and `saga_steps` by `orderId`/`sagaId`.
2. Check the `AuthorizePayment` outbox row by aggregate ID and event ID: `NEW`, `IN_FLIGHT`, or `SENT`?
3. If `SENT`, inspect Artemis `payments.commands` and DLQ by message property `eventId`.
4. Check Payment inbox by event ID, payment business key/idempotency key, and gateway outcome.
5. Check `PaymentAuthorized/Declined` outbox in Payment DB and that event on `payments.events`.
6. Check Order inbox for the Payment result; verify state transitions, timeouts, or late results.
7. Replay **only one logical event/command** after knowing side-effect state; preserve `eventId/stepId` and audit logs without charging twice.

### 11.2. Retention and cleanup

- **Outbox `SENT`:** retain long enough for audit/reconciliation; batch-delete with explicit retention and conditions. Never delete `NEW/IN_FLIGHT` outbox rows to free DB space.
- **Inbox:** retain at least across the redelivery window, DLQ replay window, and audit requirements; keep business keys longer if permanent side-effect dedup is required.
- **Saga state/steps:** retain terminal states long enough to handle late events and post-audits. A `CANCELLED` state may still need to compensate a late reservation.
- **DLQ:** assign owners, retention, replay rate limits, and a "fix root cause before replay" rule.

### 11.3. Security and sensitive data

Never put payment card details, tokens, passwords, or arbitrary full objects containing PII into outbox payloads. Design minimal, versioned event schemas and restrict DB/broker access; encrypt/retain per policy. JMS message properties `eventId`/`sagaId` suffice for tracing, while sensitive data should be referenced by ID and fetched with authorization when needed.

## 12. ActiveMQ Classic: what stays the same, what must be verified

**Outbox/inbox/Saga are architectural patterns**, not locked to Artemis. PostgreSQL transactions, unique constraints, relay leases, idempotency, and Saga state machines still work when switching brokers. Broker-dependent parts must be re-verified:

| Aspect | Artemis | Classic |
|---|---|---|
| Java client on Spring Boot 3 | `spring-boot-starter-artemis`, `jakarta.jms` | Choose `spring-boot-starter-activemq` and a **Jakarta-compatible** client |
| Queues/routing | Address + ANYCAST queue, MULTICAST subscriptions | Destinations/queues/topics and Classic policies |
| Persistence | Artemis journal/paging/HA | KahaDB/JDBC persistence adapter and policies |
| Redelivery/DLQ | `address-settings`, `max-delivery-attempts`, `dead-letter-address` | Classic `RedeliveryPolicy`/dead-letter strategy per version |
| Duplicate-detection vendor property | Artemis `_AMQ_DUPL_ID` (bounded cache) | Do not copy vendor properties without verification |
| End-to-end idempotency | Inbox/unique business key | **Still requires inbox/unique business key** |

Do not mix Classic's legacy `javax.jms` client with Spring Boot 3's `jakarta.jms` without an explicit bridge. Sharing port `61616` does not prove protocol compatibility. When switching brokers, never "optimize" by setting `DROP` on business addresses just because outbox marks sent; outbox cannot see the broker discarding messages.

## 13. Hands-on lab: proving every failure window without losing data

### 13.1. Scope and setup

Use **three separate service processes** (Order, Inventory, simulated Payment) against separate databases/schemas, plus a lab Artemis broker with queues provisioned per section 8. If Payment Service is not built yet, you can still run the full **Order → outbox → broker → Inventory inbox/reservation/outbox → inventory.events → Order Saga** path; from `PAYMENT_PENDING`, inject a test `PaymentAuthorized` or `PaymentDeclined` event via an **authorized lab publisher**. Never send synthetic events to production.

The DDL and Java snippets above are **integration samples by class/bean** to assemble into Spring Boot 3 projects with per-service `DataSource` configs, an HTTP/API layer calling `OrderCommandService`, a dedicated Payment Service, and schema migrations. Do not treat partial `pom.xml`/`application.yml` excerpts as a turnkey repository. For verification, record at minimum:

```text
orderId:
sagaId / stepId:
eventId (immutable across relay retries):
JMSMessageID for each physical send:
Order DB row + version:
Order outbox status / attempts:
Inventory inbox eventId:
Inventory reservation status:
Inventory outbox status:
Artemis destination, ready/delivering/DLQ count:
End-state and compensation audit:
```

### 13.2. Scenario A — Order DB commits while broker is offline

1. On the **lab** broker, disconnect Artemis before the relay publishes (stop the relay or pause the listener/scheduler in the lab). Do not wipe DB data.
2. Create `O-1001`, then query Order DB:

   ```sql
   SELECT order_id, status, version
   FROM orders WHERE order_id = 'O-1001';

   SELECT event_id, event_type, destination, status, attempts
   FROM outbox_events WHERE aggregate_id = 'O-1001';
   ```

3. Expect order and outbox committed, outbox `NEW` or `IN_FLIGHT`/retrying rather than **lost**. Relay logs send failures and updates `next_attempt_at`.
4. Restart Artemis; relay sends the same `eventId`, outbox transitions to `SENT`; Inventory inbox and reservation are created, and Inventory outbox emits the reply event.

**Pass:** broker outage does not lose **committed event publish intent** in the DB. Once the broker returns, the pipeline recovers without calling the order-creation API a second time.

### 13.3. Scenario B — Broker received, relay has not marked SENT yet

In a test environment with fault injection, stop the publisher **after** `jms.send` returns and **before** `UPDATE ... SET status='SENT'`. Never do this on brokers/DBs with production data.

1. Verify the queue contains a message with `eventId=E-101`.
2. Wait for the lease to expire or let the runner recover per design.
3. The relay can re-send the **same event ID**. The broker may record two different `JMSMessageID`s.
4. The consumer processes the event once in the database: `inbox_events` has exactly one `(inventory-order-created,E-101)` key and `inventory_reservations` has only one row for `O-1001`.

**Pass:** there may be **two physical messages**, yet **one business side effect**.

### 13.4. Scenario C — Consumer DB commits, JMS ACK interrupted

On the lab consumer, inject a crash/fault after `ReservationService.reserve(...)` commits and before the JMS container commits the session. After restart, the broker can redeliver the event.

Query Inventory DB:

```sql
SELECT * FROM inbox_events
WHERE consumer_name = 'inventory-order-created'
  AND event_id = '00000000-0000-0000-0000-000000000101';

SELECT * FROM inventory_reservations
WHERE order_id = 'O-1001';

SELECT event_id, event_type, destination
FROM outbox_events
WHERE aggregate_id = 'O-1001';
```

The UUID in the query above **is only a lab placeholder**; replace it with the real event ID rather than assuming `E-101` is a valid UUID. Compare row counts **before and after redelivery**.

**Pass:** reservation and response outbox are not duplicated. If the DB statement failed to commit before the crash, inbox, reservation, and outbox must all have rolled back so the next redelivery processes cleanly from scratch.

### 13.5. Scenario D — Payment declines, compensation runs

1. Order `O-1001` is in `PAYMENT_PENDING`, and Inventory reservation is `RESERVED`.
2. Payment emits `PaymentDeclined` with its own `eventId` and matching `sagaId`.
3. Order Saga transitions to `COMPENSATING` and records **one** `ReleaseInventory` command.
4. Relay sends the command; Inventory updates `RESERVED → RELEASED` inside its inbox/outbox transaction.
5. Inventory sends `InventoryReleased`; Order Saga transitions to `CANCELLED`.
6. Replay `PaymentDeclined` and `ReleaseInventory` with the same logical IDs: state must not revert, and stock must not be added twice.

**Pass:** the state machine reaches a valid terminal state and compensation is idempotent. If Payment actually charged despite a callback timeout, reconcile the gateway **before deciding** whether to refund or release stock.

### 13.6. Scenario E — Late event arriving after timeout

1. Force Order Saga's reservation deadline to expire while Inventory has not answered.
2. Order marks the step overdue and records a valid check/cancel step.
3. Send a late `InventoryReserved` from Inventory.
4. Order Saga sees current state is no longer `INVENTORY_PENDING`, emits `ReleaseInventory` if not yet emitted, and logs an audit entry for the late event.
5. Replay the late event again: inbox/step keys must not create a second compensation.

**Pass:** no "orphaned" reservation remains because the Saga ignored a late reply. Do not throw infinite exceptions for a late event that has a deterministic business handler.

## 14. Anti-patterns that cause hard-to-recover data bugs

| Anti-pattern | Why it is wrong | Replacement |
|---|---|---|
| DB commit then immediate `JmsTemplate.send` inside request | Dual-write gap; broker downtime loses events | Local DB transaction writes outbox first; separate relay |
| Relay deletes outbox before broker confirmation | Crash loses events permanently | Claim/lease, send, then mark `SENT` |
| Marking `SENT` before `send` | DB claims published yet broker never received | Update `SENT` after send completion |
| Treating `SENT` as business completion | Consumer has not committed or went to DLQ | Track inbox, Saga state, and business outcome separately |
| Inbox insert and business update in two DB transactions | Crash in between yields false-positive processed | One local transaction covering inbox + side effects + response outbox |
| Using `JMSMessageID` to dedup across relay retries | Each send can generate a new message ID | Stable `eventId`, plus business keys where needed |
| Using an in-memory JVM `HashSet` instead of a unique constraint | Not durable across restarts, unsafe across replicas | DB PK/unique constraints |
| Sharing one ANYCAST queue across independent services | Competing consumers cause other services to miss events | Dedicated destinations or separate MULTICAST subscriptions |
| `SKIP LOCKED` and assuming strict ordering | Concurrent publishers/consumers still execute out of order | Per-aggregate version, sequencing, state guards |
| Holding Saga state only in memory | Crash loses pending steps/compensation | Persist state and command/event outbox |
| Retrying charge/refund immediately on timeout | Outcome may already have succeeded, duplicating payments | Idempotency keys, state query, reconciliation |
| Treating compensation as SQL rollback of old transaction | Other service's transaction already committed | New idempotent compensating command with audit |
| Auto-replaying the whole DLQ continuously | Poison messages and hot loops multiply side effects | Triage root cause, select batches, throttled replay |
| Purging inbox too early | Old events redeliver as brand-new events | Retain per replay window and business uniqueness |

## 15. Advanced exercises and self-check questions

**Exercise 1 — Two transaction boundaries.** Draw the timeline when Order DB commits while the broker is down, and when Inventory DB commits while the JMS ACK is lost. Explain why local transactions plus outbox/inbox handle both without opening a multi-resource XA transaction.

**Exercise 2 — Competing publishers.** Run two `OutboxRelay` replicas against 100 outbox rows. Capture `claim` results and `IN_FLIGHT` row counts by `claimed_by`. Intentionally stop one relay after `jms.send`; observe lease expiry and explain why duplicates still occur despite `SKIP LOCKED`.

**Exercise 3 — Concurrent dedup.** Send two physical messages with the same `eventId` and run two Inventory consumers concurrently. Verify `inbox_events` has one row, reservation has one row, and response outbox has one row. Analyze how unique-key checks behave when two DB transactions race.

**Exercise 4 — Duplicate with different event ID.** A producer emits two `OrderCreated` messages with two different UUIDs for the same `orderId`. The inbox may treat them as two new events; what mechanism ensures only one reservation? Should `InventoryReserved` be emitted again if the reservation already exists?

**Exercise 5 — Event ordering.** One order has version 2 and 3 events in the outbox. Two relays and two consumers run in parallel; simulate version 3 arriving before version 2. Propose how the consumer persists last-applied-version, handles gaps, and distinguishes old replays from early arrivals.

**Exercise 6 — Compensation.** Design the `ReleaseInventory` step after `PaymentDeclined`, including `stepId`, unique keys, outbox command, inbox receiver, `RESERVED/RELEASED` state, and `InventoryReleased` reply. Prove that duplicate commands never restore stock twice.

**Exercise 7 — Late payment.** The Saga moved to `COMPENSATING` on timeout and then receives a late `PaymentAuthorized`. Explain why it cannot assume "canceled successfully"; what must be queried and which idempotency key decides whether to continue or refund?

**Exercise 8 — Eventual consistency and SLA.** Outbox backlog grows for 15 minutes during an Artemis outage. Design alerts by oldest age, retry backoff, user-facing status display, and rate-limited recovery when the broker returns.

**Exercise 9 — DLQ replay.** An `OrderCreated` event landed in the DLQ due to a consumer schema bug. After fixing the code, an operator replays the same event ID. If the inbox already has a row because a DB side effect actually succeeded earlier, what should the app do? What if no row exists?

### Acceptance checklist

- [ ] A business command creates **business row + outbox row** inside the same local DB transaction.
- [ ] Relay claims via lock/lease without holding DB transactions during JMS sends; uses bounded retries and immutable `eventId`.
- [ ] Artemis broker has valid queues/routing, persistent sends, retry/DLQ, and capacity policies that do not silently DROP business events.
- [ ] Consumer puts **inbox PK + side effects + response outbox** inside one DB transaction before JMS ACK/commit.
- [ ] Idempotency keys exist at **both the event level and business-operation level**.
- [ ] Saga has durable state machine, conditional transitions, deadlines, late-event handlers, and idempotent compensation.
- [ ] Message topology is right: do not confuse competing ANYCAST with fan-out; apply per-aggregate ordering strategies if business rules require.
- [ ] Outbox age, inbox duplicates, queues/DLQs, Saga status, and payment reconciliation are monitored.
- [ ] Crashes between commit points were tested, proving **no lost publish intent and no duplicated side effects**.

**Conclusion:** transactional outbox preserves *publish intent* alongside business mutations, transactional inbox prevents *re-applying side effects* when the broker redelivers messages, and a Saga coordinates *state and compensation* across independent local transactions. Combining **stable event IDs, unique constraints, publisher retries, JMS transactions, state machines, and observability** lets workflows recover from failures without assuming the broker, HTTP, and database share a single global transaction.
