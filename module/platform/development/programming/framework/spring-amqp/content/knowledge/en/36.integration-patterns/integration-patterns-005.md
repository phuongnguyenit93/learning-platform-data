# Outbox/Inbox in Distributed Transaction Architecture

> **Chapter:** Integration Patterns  
> **Module:** SPRING_AMQP — integrating RabbitMQ with Spring AMQP via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; leveraging delivery acknowledgements, retries, dead-lettering, transactions, and system observability to build reliable asynchronous processing.
>
> **Focus:** Transactional **outbox** on the event-producing side and transactional **inbox** on the consuming side; coordinating JDBC transactions, publisher confirms/returns, idempotent consumers, polling relays or CDC to handle network failures, retries, crashes, and multi-replica deployments. Examples use **Spring Boot 3.x, Spring AMQP 3.x, Java 21, PostgreSQL, and RabbitMQ AMQP 0-9-1**.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why combining a database `COMMIT` with a direct RabbitMQ publish creates the **dual-write problem**.
2. Design **outbox** and **inbox** schemas, defining event envelopes, `eventId`, `aggregateId`, schema versions, and processing states.
3. Persist business state and outbox rows **in the same local database transaction**, avoiding emitting events before transaction commit.
4. Build a multi-replica safe polling relay using `FOR UPDATE SKIP LOCKED`, leases/tokens, bounded retries, and publisher confirm **ACK + no return**.
5. Build a `@RabbitListener` using inbox uniqueness + DB transactions to deduplicate before letting the container ACK.
6. Analyze failure windows: producer crash, relay crash after confirm, confirm timeout, publisher return, and consumer crash after DB commit but before ACK.
7. Compare polling relays with CDC/Debezium; recognize when to add sagas, downstream outboxes, and idempotency for non-DB external APIs.
8. Design retries, parking/quarantine, DLQs, metrics/audits, retention, fault-injection tests, and operational runbooks.

## 2. The Problem: The DB and Broker Do Not Share One Transaction

An order service performs:

1. Writes `orders.status = 'CREATED'` to PostgreSQL.
2. Sends `OrderCreated` to RabbitMQ exchange `orders.events.x`.

If written like this:

```java
// ANTI-PATTERN: no atomicity between database and RabbitMQ.
@Transactional
public void createOrder(CreateOrder command) {
    orderRepository.save(new Order(command.orderId(), "CREATED"));
    rabbitTemplate.convertAndSend(
        "orders.events.x", "order.created", command
    );
}
```

then `@Transactional` only governs the **local DB transaction** when using a database transaction manager. Calling `RabbitTemplate.convertAndSend()` does not automatically join an atomic transaction with PostgreSQL.

### 2.1. What Can Go Wrong

| Operation order | Failure window | Possible outcome |
|---|---|---|
| **DB commit then publish** | App crashes after DB commit, before publish | Order created but **no event emitted** |
| DB commit then publish | Broker unavailable; retries skipped | Order created, downstream unaware |
| **Publish then DB commit** | DB rolls back after broker received event | Consumer processes **an event for a non-existent order** |
| Publish then DB commit | Publisher confirm timeout | Unknown if broker received it; resending may duplicate |
| Spring transaction synchronization / best-efforts one-phase commit | One resource commits, the other fails | No atomic commit across both systems |
| Consumer updates DB then ACKs | Consumer crashes after DB commit before ACK | Broker redelivers; side effects may repeat |

**Not solved completely by `@Transactional`, `channelTransacted=true`, or publisher confirms alone.** Publisher confirms verify the broker accepted the publish; they neither turn it into a PostgreSQL commit nor confirm downstream consumer completion.

### 2.2. The True Goal of the Pattern

The goals are:

- **Never lose event-publishing intent** once the business transaction commits.
- **Safely retry publishing** if the broker is unavailable or outcomes are uncertain.
- **Tolerate events being published/delivered multiple times**, while protecting side effects via inbox/idempotency.
- Maintain durable state for **reconciliation, alerting, and replay** when incidents occur.

This design targets **at-least-once publication/delivery + effectively-once business effects within a controlled boundary**, not exactly-once delivery from RabbitMQ to every system.

## 3. Overall Architecture

```mermaid
flowchart LR
    API["Order API"]
    DBT["Transaction: INSERT orders + INSERT outbox"]
    DB[("Order DB")]
    O[("Outbox table")]
    RELAY["Outbox relay (poller / CDC)"]
    RT["RabbitTemplate + publisher confirms / returns"]
    X["orders.events.x"]
    Q["orders.created.q"]
    L["@RabbitListener"]
    IN[("Inbox + Projection DB transaction")]
    DLQ["DLQ / quarantine"]
    API --> DBT
    DBT --> DB
    DBT --> O
    O --> RELAY --> RT --> X --> Q --> L --> IN
    L -->|exhausted retry / reject| DLQ
```

**Outbox:** The application writes an event record alongside business state **in one local database transaction**. An independent relay publishes committed records to RabbitMQ, tracks outcomes, and updates statuses.

**Inbox:** The consumer receives the message and, within **one target-database transaction**, records `(consumerName, eventId)` alongside side effects. If the event arrives a second time, the unique constraint prevents repeating the effect.

**The two databases can be completely separate.** The outbox transaction covers only the producer's DB; the inbox transaction covers only the consumer's DB. No single transaction spans RabbitMQ, the producer DB, and the consumer DB.

### 3.1. Who Holds What Evidence?

| Component | Durable evidence | Cannot guarantee alone |
|---|---|---|
| Producer DB | Order committed, outbox row exists | Broker received the message |
| Relay/outbox state | Attempts, confirms, returns, next retry time | Consumer completed business work |
| RabbitMQ | Exchange route/queue accepted publish; confirms and deliveries | Consumer DB transaction committed |
| Consumer DB/inbox | `eventId` committed with corresponding side effect | Producer will never republish |
| Observability/audit | Cross-layer timeline, retries, and lag | Atomicity or idempotency if code is buggy |

## 4. Event Contract: Identity, Version, and Route

Example `OrderCreated`:

```json
{
  "eventId": "93ccde89-b24d-42b8-83ea-dd3647bd1ba0",
  "eventType": "OrderCreated",
  "eventVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "b573b015-cd2f-4bac-877c-e368f784e945",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-26T03:00:00Z",
  "payload": {
    "orderId": "b573b015-cd2f-4bac-877c-e368f784e945",
    "amount": "219.50",
    "currency": "USD"
  }
}
```

| Field | Role | Rule |
|---|---|---|
| `eventId` | **Idempotency key** for a single logical event | Generated **once** in the source transaction, unchanged on republish |
| `eventType`/`eventVersion` | Schema classification and decoding | Governed by contracts, compatibility policy, and bumps on breaking changes |
| `aggregateId` | Business entity ID | Used for ordering/correlation analysis; **never** replaces `eventId` |
| `aggregateVersion` | Aggregate sequence/version number | Useful for handling out-of-order delivery and preventing stale overwrites |
| `occurredAt` | Event creation timestamp | Not identical to broker delivery time or consumer processing time |
| `payload` | Data consumers are authorized to use | Do not expose unnecessary secrets/PII |
| `correlationId`/`traceparent` | Connects request flows and traces | Distinct from `eventId` and publisher confirm IDs |

**Re-emitted events keep the same `eventId`.** Each relay send should create a new `publishAttemptId` to track its own publisher confirm, while `eventId` stays immutable so consumers detect duplicates. If business logic intentionally emits a new event (a new `OrderChanged`), it must get a new `eventId`, even though `aggregateId` stays the same.

### 4.1. Putting Identity in Both Body and Message Properties

In RabbitMQ AMQP 0-9-1, you can set:

- `MessageProperties.messageId = eventId`.
- Headers `event-id`, `event-type`, `event-version`, `aggregate-id`.
- Content type `application/json`, delivery mode `PERSISTENT`.
- Controlled exchange/routing key configuration (e.g., `orders.events.x` + `order.created.v1`), never taken arbitrarily from external requests.

Consumers should verify `event-id` in headers/properties matches the body. **Never trust unauthenticated external headers** to grant tenant privileges or choose which tenant's DB to mutate.

## 5. PostgreSQL Schema: Outbox, Inbox, and Business Tables

This schema illustrates **two logical databases**. In microservices, `orders` + `outbox_events` live in Order Service's DB; `consumer_inbox` + `order_projection` live in Projection Service's DB. For learning on a single PostgreSQL instance, place them in separate schemas and configure corresponding datasources.

```sql
-- Order Service database
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    status VARCHAR(32) NOT NULL,
    total_amount NUMERIC(19, 2) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_events (
    id UUID PRIMARY KEY,                        -- eventId
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    event_version INTEGER NOT NULL,
    exchange_name VARCHAR(120) NOT NULL,
    routing_key VARCHAR(120) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    claim_token UUID,
    lease_until TIMESTAMPTZ,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    last_error VARCHAR(500),
    CONSTRAINT outbox_status_check CHECK (
        status IN ('PENDING', 'IN_FLIGHT', 'PUBLISHED', 'PARKED')
    )
);

CREATE INDEX outbox_pending_idx
    ON outbox_events(next_attempt_at, created_at, id)
    WHERE status = 'PENDING';

CREATE INDEX outbox_lease_idx
    ON outbox_events(lease_until)
    WHERE status = 'IN_FLIGHT';

-- Projection Service database (does not share a transaction with Order DB)
CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE order_projection (
    order_id UUID PRIMARY KEY,
    applied_events BIGINT NOT NULL DEFAULT 0,
    last_event_id UUID NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

### 5.1. What Do Outbox States Mean?

| Status | Meaning | Updated by? |
|---|---|---|
| `PENDING` | Event committed to DB, eligible for relay claim once `next_attempt_at` arrives | Producer transaction or relay retry |
| `IN_FLIGHT` | A relay claimed processing rights under a **time-bounded lease** | Relay claim transaction |
| `PUBLISHED` | Relay observed broker confirm ACK **and no mandatory return** | Relay after valid publish outcome |
| `PARKED` | Retry budget exhausted or config error requiring intervention | Relay/error policy or operator |

`PUBLISHED` **does not mean consumers committed their DBs**. If you need to track consumer fulfillment, observe inbox/business metrics or a separate business acknowledgment event.

An `IN_FLIGHT` row whose lease expired **can** be reclaimed by another relay; thus even safe claiming does not eliminate duplicate publishes. DB timestamps use `TIMESTAMPTZ`/`now()` to avoid pod clock skew, though broker/DB clocks and timezones still require management.

### 5.2. Durability and Data Retention

- Store payloads as `JSONB` when querying/debugging is useful; choose `TEXT`/`BYTEA` or a payload pointer for large payloads. Do not stuff unnecessary sensitive data into the outbox.
- Retain `PUBLISHED` rows long enough for auditing/reconciliation, then archive/delete per policy; never purge `PENDING`/`IN_FLIGHT`/`PARKED` rows merely because a few days passed.
- Inbox markers must live **at least as long as the realistic duplicate/replay window**. Purging markers too early and replaying old events can re-execute side effects.
- Schema, field-name, or routing changes require migration and backward compatibility; never reuse an `eventId` across two distinct business events.

## 6. Producer: Writing Business Changes and Outbox in One DB Transaction

In Spring Boot 3.x, use Order Service's JDBC transaction manager. This class is invoked via a Spring proxy from an HTTP controller or use case.

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Map;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCommandService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper objectMapper;

    public OrderCommandService(
        JdbcTemplate jdbc,
        ObjectMapper objectMapper
    ) {
        this.jdbc = jdbc;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public UUID createOrder(UUID orderId, BigDecimal amount) {
        UUID eventId = UUID.randomUUID();
        jdbc.update(
            "INSERT INTO orders(id, status, total_amount) VALUES (?, ?, ?)",
            orderId, "CREATED", amount
        );

        String body;
        try {
            body = objectMapper.writeValueAsString(Map.of(
                "eventId", eventId.toString(),
                "eventType", "OrderCreated",
                "eventVersion", 1,
                "aggregateId", orderId.toString(),
                "aggregateVersion", 1,
                "occurredAt", Instant.now().toString(),
                "payload", Map.of(
                    "orderId", orderId.toString(),
                    "amount", amount.toPlainString()
                )
            ));
        } catch (Exception serializationError) {
            // Runtime exception => rolls back the entire DB transaction.
            throw new IllegalStateException(
                "Cannot serialize OrderCreated", serializationError
            );
        }

        jdbc.update(
            """
            INSERT INTO outbox_events (
                id, aggregate_type, aggregate_id, aggregate_version,
                event_type, event_version, exchange_name, routing_key, payload
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?::jsonb)
            """,
            eventId, "Order", orderId, 1L,
            "OrderCreated", 1, "orders.events.x",
            "order.created.v1", body
        );
        return eventId;
    }
}
```

Within **the same local transaction**, if either the `orders` insert or the `outbox_events` insert fails, **both roll back**. Once committed, even if the JVM dies before talking to RabbitMQ, the outbox row remains ready for the relay.

**Intentionally absent from this method:** any call to `rabbitTemplate.send()`. Publishing happens after commit when the relay reads the DB row. Never use `TransactionSynchronization.afterCommit()` as your **sole guarantee**: if the process crashes right after DB commit but before the callback runs, the event can still be lost permanently without a durable outbox row.

### 6.1. HTTP/API Command Idempotency Also Needs Protection

If an HTTP client retries `createOrder` after a timeout, the app may attempt to create a second order/event. `orders.id` as a primary key blocks duplicate rows for the same `orderId`, though returning the original response cleanly may require a dedicated `clientRequestId`/idempotency key.

Distinguish:

1. **Command idempotency:** the same order creation request never creates two orders.
2. **Outbox event identity:** a committed business event retains one `eventId` across publish attempts.
3. **Consumer inbox identity:** the same `eventId` never applies the same side effect twice for a given logical consumer.

Never regenerate `eventId` inside the relay; if the relay mints a fresh UUID on each send, the inbox **cannot** block replays.

## 7. Polling Relay: Safe Claiming Across Multiple Replicas

The polling relay reads committed outbox rows and publishes them to RabbitMQ. This practical example uses **PostgreSQL `FOR UPDATE SKIP LOCKED`** so multiple replicas work concurrently without claiming the same row at the same moment, paired with leases and fencing tokens to stop stalled workers from overwriting newer worker state.

### 7.1. Why Are Claims and Leases Required?

Do not do this:

```text
SELECT * FROM outbox_events WHERE status = 'PENDING';
// Both pod A and B read row E1, both publish E1.
// Then both run UPDATE status = 'PUBLISHED'.
```

Instead:

- Lock and select a row inside a **short transaction**.
- Transition `PENDING → IN_FLIGHT`, recording a `claim_token` and `lease_until`.
- **Commit the claim transaction before calling RabbitMQ**. Never hold a database row lock while waiting for publisher confirms.
- Publish with the **unchanged `eventId`**; await confirm/return.
- Update to `PUBLISHED` only if the row still holds **the current worker's exact `claim_token`**.
- If a worker dies, lease expiration lets another worker reclaim the row.

### 7.2. Claiming a Row with a SQL Transaction

```java
import java.util.List;
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

record ClaimedOutbox(
    UUID eventId,
    UUID claimToken,
    String exchange,
    String routingKey,
    String eventType,
    String payloadJson,
    int attempts
) {}

@Repository
public class OutboxStore {
    private final JdbcTemplate jdbc;

    public OutboxStore(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public Optional<ClaimedOutbox> claimOne() {
        UUID claimToken = UUID.randomUUID();
        List<ClaimedOutbox> rows = jdbc.query(
            """
            WITH chosen AS (
                SELECT id FROM outbox_events
                WHERE
                    (status = 'PENDING' AND next_attempt_at <= now())
                    OR
                    (status = 'IN_FLIGHT' AND lease_until < now())
                ORDER BY created_at, id
                FOR UPDATE SKIP LOCKED
                LIMIT 1
            )
            UPDATE outbox_events AS o
               SET status = 'IN_FLIGHT',
                   claim_token = ?::uuid,
                   lease_until = now() + INTERVAL '60 seconds',
                   attempts = attempts + 1,
                   updated_at = now()
              FROM chosen
             WHERE o.id = chosen.id
            RETURNING o.id, o.claim_token, o.exchange_name,
                      o.routing_key, o.event_type,
                      o.payload::text AS body, o.attempts
            """,
            (rs, rowNum) -> new ClaimedOutbox(
                rs.getObject("id", UUID.class),
                rs.getObject("claim_token", UUID.class),
                rs.getString("exchange_name"),
                rs.getString("routing_key"),
                rs.getString("event_type"),
                rs.getString("body"),
                rs.getInt("attempts")
            ),
            claimToken
        );
        return rows.stream().findFirst();
    }

    public int markPublished(ClaimedOutbox row) {
        return jdbc.update(
            """
            UPDATE outbox_events
               SET status = 'PUBLISHED',
                   published_at = now(),
                   lease_until = NULL,
                   claim_token = NULL,
                   last_error = NULL,
                   updated_at = now()
             WHERE id = ? AND claim_token = ?
               AND status = 'IN_FLIGHT'
            """,
            row.eventId(), row.claimToken()
        );
    }

    public int retryOrPark(
        ClaimedOutbox row, int nextDelaySeconds, String reason
    ) {
        return jdbc.update(
            """
            UPDATE outbox_events
               SET status = CASE WHEN attempts >= 12
                                 THEN 'PARKED' ELSE 'PENDING' END,
                   next_attempt_at = now()
                       + (CAST(? AS INTEGER) * INTERVAL '1 second'),
                   lease_until = NULL,
                   claim_token = NULL,
                   last_error = LEFT(?, 500),
                   updated_at = now()
             WHERE id = ? AND claim_token = ?
               AND status = 'IN_FLIGHT'
            """,
            nextDelaySeconds, reason, row.eventId(), row.claimToken()
        );
    }
}
```

**Keep the scope in mind:** A relay can own multiple events sequentially, and `claimOne` avoids holding too many leases before publishing. In production, consider batch claiming, async confirms, bounded in-flight tracking, and lease renewal. With a 60-second lease and a 10-second confirm timeout below, a hung broker/network or process pause can still outlast the lease; that **tolerates duplicate publishes** and relies on inbox idempotency.

**Fencing token:** If worker A claims a row and stalls, the lease expires, and worker B claims the same row with a new token. When A wakes up, A's `markPublished`/`retryOrPark` updates **0 rows** thanks to `WHERE claim_token = ?`; A cannot overwrite state now owned by B. Still, A **may already have published** earlier. Fencing protects **database state**, not exactly-once RabbitMQ publishing.

### 7.3. Configuring Publisher Confirms and Mandatory Returns

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: order_service
    password: "${RABBITMQ_PASSWORD}"
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        prefetch: 10
        default-requeue-rejected: false
```

To verify a publish was **accepted by the broker and routed**, check **both**:

1. `CorrelationData.getFuture()` completes with confirm **ACK**.
2. `CorrelationData.getReturned() == null` when `mandatory=true` and returns are enabled.

**Very important:** The broker can send `basic.return(NO_ROUTE)` **before** the publisher confirm ACK for an unroutable message. Checking only `confirm.isAck()` and marking `PUBLISHED` will **silently lose events downstream**.

A publisher confirm is not a consumer ACK, nor does it provide a shared transaction between PostgreSQL and RabbitMQ.

### 7.4. Relay Publishes the Message and Updates Status

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class OutboxRelay {
    private static final Logger log =
        LoggerFactory.getLogger(OutboxRelay.class);
    private final OutboxStore store;
    private final RabbitTemplate rabbit;

    public OutboxRelay(OutboxStore store, RabbitTemplate rabbit) {
        this.store = store;
        this.rabbit = rabbit;
    }

    @Scheduled(fixedDelayString = "${outbox.relay.delay-ms:1000}")
    public void runOnce() {
        store.claimOne().ifPresent(this::publishClaimed);
    }

    private void publishClaimed(ClaimedOutbox row) {
        MessageProperties props = new MessageProperties();
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
        props.setMessageId(row.eventId().toString());
        props.setHeader("event-id", row.eventId().toString());
        props.setHeader("event-type", row.eventType());

        Message message = new Message(
            row.payloadJson().getBytes(StandardCharsets.UTF_8),
            props
        );
        // Each attempt uses a distinct correlation ID; eventId stays unchanged.
        CorrelationData correlation =
            new CorrelationData(UUID.randomUUID().toString());

        try {
            rabbit.send(
                row.exchange(), row.routingKey(), message, correlation
            );
            CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);

            if (!confirm.isAck()) {
                fail(row, "publisher-nack");
            } else if (correlation.getReturned() != null) {
                fail(row, "unroutable-" +
                    correlation.getReturned().getReplyCode());
            } else {
                int changed = store.markPublished(row);
                if (changed != 1) {
                    // Lease/token no longer valid; another worker reclaimed it.
                    log.warn("stale outbox claim eventId={}", row.eventId());
                }
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            fail(row, "relay-interrupted");
        } catch (Exception uncertain) {
            // Includes timeout/connection loss: broker MAY have received it.
            fail(row, "publish-outcome-unknown");
            log.warn(
                "Outbox publish outcome unknown eventId={}",
                row.eventId(), uncertain
            );
        }
    }

    private void fail(ClaimedOutbox row, String reason) {
        int seconds = Math.min(300, 1 << Math.min(row.attempts(), 8));
        store.retryOrPark(row, seconds, reason);
    }
}
```

In the Spring Boot application, enable scheduling:

```java
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class OrderServiceApplication {
}
```

**This is a teaching relay**, intentionally processing **one row per scheduled tick**, not tuned for throughput. Production implementations use bounded batches, async confirms, thread pools, pending count/age metrics, and alerts on `PARKED` rows. Status updates can also hit DB errors; when that happens, the lease expires and the message may be resent—the inbox must tolerate it.

**Never block long inside a DB transaction:** `claimOne()` finishes its transaction before `rabbit.send()`. Do not wrap `publishClaimed` with a datasource `@Transactional`; holding row locks across network waits destroys throughput, increases lock contention, and still gives no atomic commit between DB and broker.

### 7.5. Why `PUBLISHED` Does Not Guarantee Zero Duplicates

```mermaid
sequenceDiagram
    participant DB as Order DB / outbox
    participant R as Outbox Relay
    participant MQ as RabbitMQ
    DB-->>R: Claim E100 (IN_FLIGHT)
    R->>MQ: Publish E100
    MQ-->>R: Publisher confirm ACK
    Note over R,DB: Relay crashes before UPDATE PUBLISHED
    R--xDB: Status not updated
    DB-->>R: Lease expires; new relay claims E100
    R->>MQ: Publish E100 again, same eventId
    MQ-->>R: Publisher confirm ACK
    R->>DB: UPDATE PUBLISHED
    Note over MQ: Two physical messages for E100 may exist
```

**This is not a bug unique to polling:** Any design lacking an atomic transaction spanning broker and DB must handle ambiguous confirm/commit boundaries. Outbox prioritizes **never dropping committed events**, while allowing duplicates and requiring an inbox.

### 7.6. When Should You PARK Instead of Retrying Forever?

Classify failures:

- **Transient:** timeouts/network resets, broker temporarily unavailable, resource alarms — retry with exponential backoff + jitter and a total retry budget.
- **Configuration/permanent:** missing exchange, `NO_ROUTE` from missing binding, `ACCESS_REFUSED` permissions, unsupported schema — alert and **PARK / route to config remediation**, rather than retrying every second.
- **Ambiguous outcome:** timeout before confirm — mark `UNKNOWN`; retrying may create duplicates, so keep `eventId` and audit attempts.

In the example, `fail` parks after 12 attempts regardless of error type; production code should classify exceptions to park permanent errors early, preserving root causes/return codes and providing a controlled redrive mechanism once fixed.

## 8. Inbox: Preventing Duplicate Processing Inside the Consumer's Transaction

When RabbitMQ delivers an event to `@RabbitListener`:

1. Deserialize and validate the event envelope.
2. Inside **one DB transaction**, insert the inbox marker keyed by `(consumer_name, event_id)`.
3. If the marker already exists: **do not run side effects again**; return normally so the duplicate is ACKed.
4. If the marker is new: update the read model/business state and commit.
5. After the transaction commits and the method returns, the listener container (in `AcknowledgeMode.AUTO`) ACKs the delivery.

```mermaid
sequenceDiagram
    participant Q as RabbitMQ
    participant C as @RabbitListener
    participant DB as Consumer DB
    Q->>C: Deliver E100
    C->>DB: BEGIN
    C->>DB: INSERT inbox(consumerName, E100)
    alt Marker does not exist yet
        C->>DB: Update read model
        C->>DB: COMMIT
    else Marker already exists
        C->>DB: Skip repeating business update
        C->>DB: COMMIT
    end
    C->>Q: Container AUTO ACK
```

### 8.1. Consumers Must Use the Right Idempotency Key

`PRIMARY KEY (consumer_name, event_id)` matters because:

- One event may need processing **once per logical consumer** (e.g., independent `inventory-projection` and `audit-projection`).
- Each consumer tracks its own inbox marker, while no consumer reprocesses its own events.
- When multiple replicas of the same logical consumer share a work queue, the shared DB unique constraint prevents races across replicas.

**Never use `deliveryTag` as an idempotency key:** tags are scoped to the current channel and change on reconnects/redeliveries. `MessageProperties.messageId` is trustworthy only when producers enforce a contract preserving a stable `eventId`.

### 8.2. Inbox and Side-Effect Service in One Transaction

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(UUID eventId, UUID orderId) {
        int inserted = jdbc.update(
            """
            INSERT INTO consumer_inbox(consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT DO NOTHING
            """,
            "order-projection-v1", eventId
        );
        if (inserted == 0) {
            return; // duplicate already committed earlier
        }

        jdbc.update(
            """
            INSERT INTO order_projection (
                order_id, applied_events, last_event_id
            ) VALUES (?, 1, ?)
            ON CONFLICT (order_id) DO UPDATE
               SET applied_events =
                   order_projection.applied_events + 1,
                   last_event_id = EXCLUDED.last_event_id,
                   updated_at = now()
            """,
            orderId, eventId
        );
    }
}
```

**Core principle:** The inbox marker and `order_projection` update must live in **the same local transaction of the same database**. If the projection update throws, the inbox insert **rolls back too**, allowing broker redelivery to retry; never leave a committed marker when the business effect was lost.

The snippet above illustrates **one `eventId` applying one increment**. Real domains also check `aggregateVersion` and business invariants—for instance, preventing a late `OrderCreated(version=7)` from overwriting `OrderPaid(version=9)`. The inbox **prevents duplicates**, not **out-of-order** arrivals or cross-event consistency.

### 8.3. Listener Decodes and Calls the Transactional Service

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.util.UUID;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.amqp.rabbit.support.AmqpRejectAndDontRequeueException;
import org.springframework.stereotype.Component;

@Component
public class OrderCreatedListener {
    private final ObjectMapper mapper;
    private final OrderProjectionService projection;

    public OrderCreatedListener(
        ObjectMapper mapper,
        OrderProjectionService projection
    ) {
        this.mapper = mapper;
        this.projection = projection;
    }

    @RabbitListener(
        id = "order-projection-v1",
        queues = "orders.created.q",
        containerFactory = "orderListenerFactory"
    )
    public void onMessage(Message raw) {
        try {
            JsonNode event = mapper.readTree(raw.getBody());
            UUID eventId = UUID.fromString(
                event.path("eventId").asText()
            );
            UUID orderId = UUID.fromString(
                event.path("aggregateId").asText()
            );
            if (!eventId.toString().equals(
                raw.getMessageProperties().getMessageId()
            )) {
                throw new IllegalArgumentException("eventId mismatch");
            }
            if (!"OrderCreated".equals(
                event.path("eventType").asText()
            )) {
                throw new IllegalArgumentException("Unexpected eventType");
            }
            if (event.path("eventVersion").asInt(-1) != 1) {
                throw new IllegalArgumentException("Unsupported schema");
            }

            // Local DB transaction commits before the method returns.
            projection.applyOnce(eventId, orderId);
        } catch (IllegalArgumentException | IOException bad) {
            throw new AmqpRejectAndDontRequeueException(
                "Invalid OrderCreated event", bad
            );
        }
    }
}
```

With `AcknowledgeMode.AUTO`, the listener container ACKs when the method returns normally; if `applyOnce` hits a DB failure, the exception propagates to retry/error handling to decide requeue/reject. This pattern intentionally **avoids** calling `Channel.basicAck()` manually, preventing ACKs before DB commit or double ACKs.

**Check transaction boundaries:** `OrderProjectionService` is a separate `@Transactional` bean so the Spring proxy starts the transaction. Placing `@Transactional` on a method called via `this` inside the same bean (`self-invocation`) bypasses the proxy. For async workloads (`CompletableFuture`/Kotlin suspend), ack lifecycles follow separate rules; never apply synchronous patterns without testing.

### 8.4. Consumer Retry/DLX/DLQ

Example factory handling transient errors for **up to three callback attempts** before rejecting without requeuing so the broker can dead-letter:

```java
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.support.AmqpRejectAndDontRequeueException;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderListenerConfig {
    @Bean("orderListenerFactory")
    SimpleRabbitListenerContainerFactory orderListenerFactory(
        ConnectionFactory connectionFactory
    ) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setConcurrentConsumers(2);
        factory.setPrefetchCount(10);
        factory.setDefaultRequeueRejected(false);
        factory.setAdviceChain(
            RetryInterceptorBuilder.stateless()
                .maxRetries(2)
                .backOffOptions(200, 2.0, 2_000)
                .recoverer((message, cause) -> {
                    throw new AmqpRejectAndDontRequeueException(
                        "Listener retry exhausted", cause
                    );
                })
                .build()
        );
        return factory;
    }
}
```

`maxRetries(2)` specifies two retries after the initial attempt. In production, **classify errors explicitly**: invalid schemas can reject/quarantine immediately, whereas DB timeouts can retry. Without a configured DLX/binding, reject-without-requeue does not magically create a storage place for failed messages. Provision and test topology per vhost and queue type.

Do not equate `x-death.count` in a DLQ with total Spring Retry invocations: a retry interceptor can run multiple times **within a single broker delivery**. Nor does `defaultRequeueRejected=false` stop RabbitMQ from redelivering **unacked** messages when a connection drops abruptly.

## 9. Failure Matrix: Windows You Must Test

| Failure point | What remains in Outbox/Inbox? | Risk of duplicate publish/delivery | Recovery mechanism |
|---|---|---|---|
| Source DB transaction rolls back | No new order or outbox row | No committed event to send | Caller retries command with idempotency key |
| Source commits, producer crashes before relay | Outbox `PENDING` exists | Not yet sent; relay sends later | Polling/CDC reads committed row |
| Relay claims row, crashes before publish | `IN_FLIGHT` with lease | May not be sent; retried after lease | Lease expiry + reclaim |
| Relay publishes, **confirm ACK**, crashes before `markPublished` | Outbox not yet `PUBLISHED` | **Yes:** next relay may republish | Same `eventId` + consumer inbox |
| Mandatory publish gets `basic.return` | Event never routed to expected queue | Retry after fixing route | Never mark `PUBLISHED` on ACK alone |
| Publish confirm timeout / connection lost | Outcome **UNKNOWN** | **Yes:** broker may have stored it | Retry/reconcile, inbox deduplicates |
| Marked `PUBLISHED`, consumer hasn't processed | Outbox `PUBLISHED`; inbox empty | Consumer may not have received yet | Durable queue + consumer/lag monitoring |
| Consumer DB rolls back | Inbox marker also rolls back | Broker can redeliver | Bounded retry, DLQ if needed |
| Consumer DB commits, crashes **before ACK** | Inbox + business effect committed | **Yes:** broker redelivers | Duplicate hits inbox marker, safely ACKs |
| Consumer ACKs, producer republishes same event | Inbox marker exists | **Yes:** two physical messages | Inbox blocks duplicate side effects |
| Inbox marker purged too early, old event replayed | Evidence gone | Side effects **may repeat** | Proper retention, business uniqueness |
| Broken DLX/binding or DLQ unavailable | Failed message may not reach DLQ | Depends on queue/broker settings | End-to-end DLX tests, alerts |

### 9.1. Why Is an Outbox Alone Not Enough?

An outbox ensures committed events **are not forgotten when the broker is temporarily unavailable**. Yet the relay cannot atomically commit "broker accepted publish" and "mark outbox done." A failure between those two steps produces duplicates. Without an inbox (or equivalent downstream idempotency), a duplicate `OrderCreated` can increment a projection by 2, allocate stock twice, or charge twice.

### 9.2. Why Is an Inbox Alone Not Enough?

An inbox blocks duplicate processing **once an event arrives**. If a producer commits its DB and crashes before publishing with **no outbox**, consumers never see the event; an inbox cannot detect or recover an event that never reached the broker.

### 9.3. Do Not Conflate "Completion Points"

`Outbox PUBLISHED` only marks **broker accepted** under confirm/routing rules. `Inbox processed` only marks **target DB committed**. If a business workflow needs to report "order fully paid," use a **business state machine/saga** and reply events (`PaymentSucceeded`/`PaymentFailed`)—never treat outbox `PUBLISHED` as the business answer.

## 10. Polling Relay or CDC (Change Data Capture)?

| Criterion | Polling relay | CDC from transaction log |
|---|---|---|
| Source | Queries outbox table by status/time | Database change stream / WAL / binlog |
| Initial complexity | Simpler; can live inside the Spring app | Requires connectors, offsets/checkpoints, schemas, extra infra |
| Latency | Depends on polling interval, batching, and DB load | Usually near real-time, bounded by log/connector/transport |
| DB load | Repeated SELECT/UPDATE, indexes, row locks | Log/WAL reader and connector load; still needs DB monitoring |
| Scaling | `SKIP LOCKED`/leases and bounded pools | Scale connectors within DB/source/destination limits |
| Failure points | Crash between confirm and `markPublished` | Crash/replay between reading log and publishing; still duplicates |
| Operations | `PENDING`/`PARKED`, app-managed retry budgets | Connector health, log retention, offsets, connector DLQ policies |
| RabbitMQ integration | Direct relay via `RabbitTemplate` | **Requires proper CDC → RabbitMQ integration**; Debezium outbox SMT does not natively publish to RabbitMQ |

### 10.1. What Is the Debezium Outbox Event Router?

Debezium offers an **Outbox Event Router SMT** to convert outbox table changes into events for a destination system, typically on a **Kafka Connect → Kafka topic** pipeline. Debezium's default example schema has `id`, `aggregatetype`, `aggregateid`, `type`, and `payload`. `id` can map to a header and `aggregateid` serves as the Kafka partition key for ordering.

**Important for SPRING_AMQP:** Kafka connectors + outbox SMT **do not push directly into RabbitMQ by default**. If the target broker is RabbitMQ, you must select a supported connector/bridge or write your own `RabbitTemplate` relay with confirms/returns; a `PostgreSQL → Debezium → Kafka → RabbitMQ bridge` pipeline adds an extra hop and extra failure modes. Never advertise it as a built-in feature of `spring-rabbit`.

### 10.2. CDC Does Not Eliminate the Inbox

Even though CDC reads database logs instead of polling, connectors can replay events on restarts or offset rewinds. Consumers must still rely on `eventId` and uniqueness. **Outbox/CDC does not automatically create exactly-once business effects in PostgreSQL, HTTP, email, payments, or other target systems.**

### 10.3. Ordering Requires Separate Design

An outbox row with an earlier `created_at` does not mean its transaction committed first, and a multi-worker poller using `SKIP LOCKED` does not guarantee events for the same aggregate publish or confirm in order. RabbitMQ queues can also reorder deliveries via consumer concurrency, retries/requeues, priorities, and multiple publishers.

If `OrderCreated(version=1)` must be processed before `OrderPaid(version=2)`, consider:

- Serializing processing per `aggregateId`, or using appropriate partitioning/ordering lanes.
- Assigning a monotonically increasing `aggregateVersion` in the source DB transaction and checking expected version at the consumer.
- When a higher version arrives early, **do not commit the inbox "done" marker** before preconditions are met; implement clear retry/quarantine/gap handling.
- Benchmarking throughput and latency; never claim global ordering across all events when using multiple partitions/queues.

## 11. How Outbox/Inbox Differs from BE1PC, XA/2PC, and Sagas

| Approach | What it solves | Costs and limitations |
|---|---|---|
| **DB transaction + direct `RabbitTemplate`** | Easy to write | Dual-write window, unrecoverable lost events |
| **Spring transaction synchronization / BE1PC** | Best-effort coordination between DB and RabbitMQ transactions | Not atomic XA; one resource can commit while the other fails |
| **XA / two-phase commit** | Aims for atomic commits across XA-capable resources | Complex, hurts availability/performance; RabbitMQ AMQP 0-9-1 does not become an XA resource just via `channelTransacted` |
| **Transactional outbox** | Atomic business mutation + event intent **within one DB** | Relay can duplicate; needs monitoring/cleanup |
| **Transactional inbox** | Atomic dedupe marker + business effect **within target DB** | Only protects side effects inside that transaction or backed by idempotency |
| **Saga / workflow state machine** | Coordinates multiple local transactions and compensations | Must model business states, timeouts, and failure recovery; usually **paired with** outbox/inbox |

**Solve the problem at the right layer:** Outbox/inbox are **reliability patterns**, not distributed transaction atomicity across all services. In an order → payment → inventory workflow, each service commits a local transaction + outbox, uses an inbox for incoming events, and a saga tracks state and runs compensations when a step fails.

### 11.1. A Saga Scenario Using Outbox/Inbox

```mermaid
flowchart LR
    O["Order DB: Created + outbox(OrderCreated)"]
    M["RabbitMQ"]
    P["Payment Inbox + Payment DB"]
    POUT["Payment outbox(PaymentSucceeded/Failed)"]
    OC["Order Inbox + saga state"]
    I["Inventory Inbox + Inventory DB"]
    IOUT["Inventory outbox(Reserved/Rejected)"]
    O --> M --> P --> POUT --> M
    M --> OC
    M --> I --> IOUT --> M
    M --> OC
```

This flow can be choreography or orchestration per system design. When payment fails, Order Service transitions the order to `CANCELLED` and emits `OrderCancelled` via its outbox. Once a step commits, compensation/idempotency is required; rolling back a transaction in service A **cannot roll back** an already committed transaction in service B.

## 12. Side Effects Outside the DB and Inbox Limits

Consider this handler:

```java
// ANTI-PATTERN:
@Transactional
public void handle(EmailRequested event) {
    insertInbox(event.id());
    emailClient.send(event.recipient(), event.content()); // External API
}
```

The problem: the email provider may send the email, yet the DB transaction rolls back or the process crashes. When RabbitMQ redelivers, the inbox marker wasn't committed, so the email may be sent again. Conversely, committing the marker first and swallowing an email API failure drops the email forever.

**Common solution:**

1. Inside **the same DB transaction**, record the inbox marker + business state + an **outgoing outbox row** for the external side effect.
2. A dedicated worker calls the email/HTTP API using an **idempotency key supported by the target system**, updating status upon receiving a valid outcome.
3. If the target lacks idempotency support, design reconciliation, duplicate-tolerant workflows, or compensation; never promise exactly-once.
4. For payments, never generate a new random `eventId` per retry as the payment provider's idempotency key.

### 12.1. Guarantee Scope Matrix

| Effect | Is unique inbox + same DB transaction enough? |
|---|---|
| Writing a projection row in the same PostgreSQL DB | **Yes**, if update/marker share one transaction with proper uniqueness |
| Publishing a follow-up event to RabbitMQ from a listener | **No**; needs a new outbox or equivalent guarantee |
| Sending email via an external API | **No**; needs an outbox + idempotent downstream/reconciliation |
| Calling REST on another service | **No**; depends on that service's idempotency and transactions |
| Updating a separate database | **No**; a local transaction does not span another database |
| Routing failed messages to a DLQ | Not automatic; requires listener error policies and valid broker DLX routes |

## 13. Retries, Backoff, DLQs, and Replay: Keep Both Directions Separate

**Producer/relay** and **consumer** have two distinct failure pipelines.

### 13.1. Relay Retries Are Not Consumer Retries

| Pipeline | Failure signals | Where evidence lives | Handling |
|---|---|---|---|
| Outbox relay | Publish NACK, mandatory return, confirm timeout, broker unavailable | `outbox_events` `PENDING`/`PARKED`, `attempts`, `last_error` | Backoff + retry/fix route + alert |
| Consumer listener | Deserialization error, DB unavailable, invariant violation | Delivery/queue, retry/DLQ/quarantine/inbox | Bounded retry, reject/DLX, or wait for fix |
| DLQ replay | Quarantined poison event | DLQ, audit record, `x-death` | Fix root cause, rate-limited republish + immutable `eventId` |

**Never mark `PUBLISHED` just because `rabbit.send()` returned normally** if confirmed delivery is required. **Never mark an inbox "processed" just because a listener received a message**—commit the business effect together with the marker.

### 13.2. Dead-Lettering Is Not Absolute

RabbitMQ DLX cannot deliver a message if the target exchange/binding is missing or the destination queue is unavailable. Certain quorum queue setups support at-least-once dead-lettering when properly configured; not every queue/cluster provides that guarantee.

**Bottom line:** Bounded retries prevent hot requeues; DLQs isolate failures; outbox `PARKED` preserves unpublishable events; **runbooks** require a human/process to fix routes/schemas/permissions and replay safely. Never blindly run "replay all" while downstream is still broken.

### 13.3. Redrive with Original IDs and Rate Control

- Preserve the original `eventId` and event schema version.
- Record `replayBatchId`/operator/ticket in separate audit metadata; never mint a new business `eventId` just to bypass deduplication.
- Use publisher confirms and mandatory returns during replay.
- Throttle replay speed against queue backlog, consumer latency, and DB pools.
- If an event is already in the inbox, replay should ACK **without reapplying side effects**.
- If you **intentionally need to re-run** an already committed business effect, model it as a **versioned reprocessing command/migration** with explicit rules—never abuse "delete inbox markers and replay" in production.

## 14. System Observability and Metrics to Alert On

### 14.1. Relay Metrics

| Signal | Meaning | Suggested action |
|---|---|---|
| `outbox.pending.count` | Rows waiting to publish | Alert if backlog grows continuously |
| `outbox.oldest_pending.age` | Age of the oldest unpublished row | More critical than count at low traffic |
| `outbox.in_flight.leases_expired` | Relay died/stalled, lease reclaimed | Investigate consumer/publisher/network/DB pauses |
| `outbox.claim.latency` | DB claim transaction duration | Check query/index/lock contention |
| `outbox.publish.confirm.ack/nack` | Broker confirm results | Distinguish broker acceptance from errors |
| `outbox.publish.return` | Unroutable mandatory publishes | Check exchanges/bindings/routing |
| `outbox.publish.unknown` | Confirm timeouts/network drops | Duplicates possible; keep `eventId` to reconcile |
| `outbox.parked.count` | Events needing operator intervention | Never let `PARKED` sit silently |
| `outbox.attempts.distribution` | Churn / retry storms | Tune backoff, fix underlying cause |

### 14.2. Consumer Metrics

- Listener deliveries and `redelivered` flags; separate handler attempts from broker deliveries.
- Inbox duplicate suppression rate and business commit latency.
- DB transaction rollbacks, abnormal unique constraint conflicts, lock contention.
- Exhausted retries, DLQ ingress/ready/unacked/oldest age, `x-death.reason`.
- Projection version gaps/out-of-order events, event schema validation failures.
- End-to-end lag: `event.occurredAt → outbox PUBLISHED → inbox processedAt`; distinguish clock skew from missing audit timestamps.

**Bound metric labels:** Never put `eventId`, `aggregateId`, customer ID, or trace ID into Prometheus labels. Record them in structured logs/traces with proper access controls; keep metric labels low-cardinality (`service`, `event_type`, `outcome`, `queue`).

### 14.3. Example Lifecycle Audit Trail

```text
eventId=E100  order DB transaction committed
eventId=E100  outbox PENDING
eventId=E100  relay attemptId=A1 IN_FLIGHT
eventId=E100  publisher confirm UNKNOWN (connection lost)
eventId=E100  relay attemptId=A2 IN_FLIGHT
eventId=E100  publisher confirm ACK, no return
eventId=E100  outbox PUBLISHED
eventId=E100  inbox order-projection-v1 COMMITTED
eventId=E100  later duplicate delivery => inbox conflict => ACK/no effect
```

Audits must not infer that A1 definitely failed. `UNKNOWN` means RabbitMQ **may** have received the message on A1, and A2 may be a physical duplicate. Business outcomes stay protected by the inbox.

## 15. Integration Testing and Fault Injection

Use **JUnit 5 + Spring Boot Test + PostgreSQL/RabbitMQ Testcontainers + Awaitility** for real verification; never mock `RabbitTemplate` alone and claim delivery guarantees are tested.

### 15.1. Critical Assertions

| Test | How to test | Passes when |
|---|---|---|
| **T1 — DB rollback** | Force business insert failure inside `@Transactional` | No order committed and **no outbox row** |
| **T2 — DB commit, broker down** | Commit order/outbox while RabbitMQ is unavailable | Outbox stays `PENDING`/`PARKED`; zero events lost |
| **T3 — Broker recovers** | Let relay resume once broker is ready | Confirm ACK/no return, outbox `PUBLISHED`, consumer processes |
| **T4 — Confirm ACK + return** | Mandatory publish with unbound routing key | Relay **does not** mark `PUBLISHED` despite confirm ACK |
| **T5 — Confirm UNKNOWN** | Drop connection after publish before confirm | Retry keeps `eventId`; zero duplicate business effects |
| **T6 — Relay crash after ACK** | Simulate broker ACK then kill relay before `markPublished` | Lease expires, event resends; inbox blocks duplicate effect |
| **T7 — Two relay replicas** | Concurrent workers using `SKIP LOCKED` | One worker claims each row at a time; no cross-token updates |
| **T8 — Lease expiry** | Worker A exceeds lease, B reclaims | A's stale update touches 0 rows; duplicate publish still tolerated |
| **T9 — Duplicate physical publish** | Send same `eventId` twice | Listener may run >= 2 times; DB effect happens **once** |
| **T10 — Consumer DB rollback** | Throw after inbox insert, before business commit | Inbox insert rolls back; event can reprocess |
| **T11 — DB commit, ACK lost** | Drop channel/connection after DB commit, before container ACK | Broker redelivers, inbox skips duplicate, effect once |
| **T12 — Poison event** | Malformed schema / unsupported version body | Classified retry, rejected/DLQed per policy; no hot loop |
| **T13 — DLQ replay** | Republish same `eventId` from DLQ | No repeated side effect if inbox already committed |
| **T14 — Consumer concurrency** | Two replicas receive the same `eventId` | DB unique constraint blocks race |
| **T15 — Outbox cleanup** | Archive/delete eligible rows per policy | `PENDING`/`PARKED` untouched; audit stays reconcilable |
| **T16 — Ordering gap** | Deliver event version 2 before version 1 | Consumer avoids corrupt state or premature inbox "done" commit |

### 15.2. Testing Inbox Deduplication with Real Data

The JUnit snippet below is a **test-method fragment** inside a `@SpringBootTest` class wired with RabbitMQ/DB Testcontainers, declared queues/exchanges, and listeners, using injected `await`/`JdbcTemplate`/`RabbitTemplate` helpers:

```java
@Test
void sameEventIdTwiceHasOneBusinessEffect() {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();
    String body = orderCreatedJson(eventId, orderId);

    rabbitTemplate.convertAndSend(
        "orders.events.x", "order.created.v1", body,
        message -> {
            message.getMessageProperties()
                .setMessageId(eventId.toString());
            return message;
        }
    );
    rabbitTemplate.convertAndSend(
        "orders.events.x", "order.created.v1", body,
        message -> {
            message.getMessageProperties()
                .setMessageId(eventId.toString());
            return message;
        }
    );

    await().atMost(Duration.ofSeconds(20)).untilAsserted(() -> {
        Integer effects = jdbc.queryForObject(
            "SELECT applied_events FROM order_projection WHERE order_id=?",
            Integer.class, orderId
        );
        assertThat(effects).isEqualTo(1);
    });
}
```

**Add one more assertion to avoid false-positive passes:** The test must prove **both deliveries were processed/ACKed by the consumer** (via a listener test spy/`DeliveryRecorder` or broker counters) **before** concluding the DB still has only one effect. Asserting `effects==1` immediately after publishing can succeed falsely before the second message even arrives. Use `Awaitility` to wait for `completedAttempts(eventId) >= 2` before asserting DB counts.

### 15.3. Testing Outbox Claim/Lease

In a test DB, run two concurrent transactions/workers:

1. Insert `outbox_events(E500)` as `PENDING`.
2. Worker A calls `claimOne()`, gets `claimToken=A`, and commits.
3. Worker B immediately calls `claimOne()`: must not receive **the same E500** while A's lease is active.
4. Expire E500's lease using a clock/test fixture (no need to sleep 60 seconds).
5. Worker B claims E500, getting token B != A.
6. Assert `markPublished(E500, token=A)` returns **0**; `markPublished(E500, token=B)` returns **1**.

When writing multi-replica integration tests, never assume `SKIP LOCKED` holds a "permanent row lock" after commit. The lease is **persistent state** replacing long-held locks.

### 15.4. Testing Outages and ACK Windows

For consumers:

- In a test profile, inject a fault hook **after the transactional inbox service returns normally, before the listener container AUTO-ACKs**.
- Close the delivery's AMQP channel/connection and let the listener recover.
- Assert `redelivered` may be true, `eventId` arrives again, only one inbox marker exists, and the business effect occurred once.

For relays:

- Mock/fault-inject **right after receiving publisher ACK and before updating `PUBLISHED`**, rather than simply throwing before `send()`.
- Once the lease expires, a new relay republishes the same `eventId`.
- Assert the inbox blocks duplicate side effects.

**Do not confuse these:** calling `listener.stop()/start()` while messages are ready only tests lifecycle, not necessarily redelivery; `CachingConnectionFactory.resetConnection()` simulates a client-side connection drop, not a broker crash or sustained network partition.

## 16. Operations: Capacity, Security, and Lifecycle

### 16.1. Sizing the Outbox Relay

If producers generate 1,000 events/sec on average while a relay handles 1 row/sec due to tick scheduling and synchronous confirm waits, the backlog explodes immediately. To scale:

- Claim bounded batches; publish in parallel with **bounded in-flight confirms**.
- Tune lease/renewal durations against realistic wait times, balancing batch sizes and worst-case latency.
- Index `(status, next_attempt_at)` and `lease_until`; avoid full table scans.
- Apply rate limiting when the broker raises memory/disk alarms or downstream consumers overload.
- Monitor oldest pending age and the rate of rows hitting `PARKED`.
- Partition by aggregate or use dedicated lanes if ordering is needed, accounting for recovery and poison events.

### 16.2. Data Security and Secrets Management

- Outbox payloads often hold business data; apply least privilege, encryption at rest where required, auditing, and retention.
- Never log raw payloads containing PII, payment cards, access tokens, passwords, or sensitive data.
- Connect to RabbitMQ over TLS with CA/hostname verification; grant each service least-privilege user/vhost permissions.
- Consumers validate schemas and tenant identities from controlled security contexts/contracts, never trusting an unauthenticated `tenantId` header.
- Only authorized operators/automation may redrive `PARKED` rows or DLQ messages; audit who, when, and why.
- In multi-tenant systems, avoid keying the inbox solely on `eventId` if distinct producers might collide on IDs; include namespace/producer identity per contract.

### 16.3. Outbox and Inbox Cleanup Policies

Example cleanup job:

```sql
-- Example only; verify retention SLAs and legal holds first.
DELETE FROM outbox_events
 WHERE status = 'PUBLISHED'
   AND published_at < now() - INTERVAL '30 days';

-- NEVER purge inbox rows while old events can still replay within the business window.
-- When needed, partition/archive by date, consumerName, or event family.
```

If DLQs allow 90-day replays while the inbox only retains 7 days, a 30-day-old event can be **reprocessed twice**. Align retention with the replay horizon, business effect semantics, and backup-restore procedures. If the inbox grows unbounded, partition or archive without weakening idempotency safety.

## 17. Incident Runbook

| Symptom | Investigate | Action and proof of success |
|---|---|---|
| Outbox pending age rises | Is relay running? DB claim locks? Broker connection? | Fix root cause; backlog shrinks and publishes ACK with no return |
| Many `PARKED` rows with `NO_ROUTE` | Exchange, binding, routing key, vhost | Fix topology, batch-redrive, verify consumer audit |
| Confirm timeouts spike | Broker resource alarms, network, channel churn | Never assume lost; keep `eventId`, retry/reconcile |
| Frequent lease reclaims | Relay crashes, pod rollouts, slow confirms, short leases | Adjust concurrency/leases, verify inbox deduplication |
| Inbox duplicates spike after deploy | Producer retries, relay crashes, or lost consumer ACKs | Prove business effects did not double; inspect traces |
| Inbox marker exists but business state missing | Marker and side effect not in one transaction, or other write bug | Reconcile DB, fix transaction boundary, add tests |
| DLQ backlog grows | Poison schemas, DB outage, version mismatch | Classify, fix code/schema, rate-limited replay |
| Consumer out-of-order | Multiple publishers/consumers, requeues, version gaps | Guard `aggregateVersion`, partition/serialize processing |
| Works in staging, fails in production | Differing configs/permissions/queue arguments/secrets/TLS | Compare effective configs and topology source of truth |

**Never close an incident solely because outbox `PENDING=0`.** Measure consumer inbox completions, business effects, DLQ backlogs, and `UNKNOWN` events still awaiting reconciliation.

## 18. Design Exercises

### Scenario A — OrderCreated Published Twice

The producer committed `orders + outbox(E100)`. The relay received publisher confirm ACK but crashed before updating `PUBLISHED`. Another relay reclaimed the row and published E100 again.

Answer:

1. How many **physical RabbitMQ messages** may exist?
2. Should `CorrelationData.id` on the second publish match or differ from the first? What about `eventId`?
3. Which key does the inbox use to guarantee the projection updates only once?
4. If the side effect is an external email/REST call outside the DB, is the inbox transaction alone enough?
5. Why does adding `synchronized` to the relay fail across multiple pods or crashes?

### Scenario B — Target DB Commits, ACK Is Lost

Projection receives E200, writes the inbox marker, and updates a balance in one transaction. Once the DB commits, the consumer connection drops before the AMQP ACK. RabbitMQ redelivers E200.

Task: draw the timeline, pinpoint the at-least-once boundary, and write a test proving `consumer_inbox(E200)` has only one row, the balance changes once, and the consumer continues processing E201 after recovery.

### Scenario C — Event Versions Arrive Out of Order

`OrderCreated(v1)` arrives late, while `OrderPaid(v2)` reaches the consumer first. Using only an `eventId` inbox and applying everything blindly to the projection can corrupt state.

Propose an `aggregateVersion`/expected-version check, gap-handling strategy, and retry/quarantine policy. Distinguish "duplicate event" from "valid event arriving out of order."

### Scenario D — Outbox with CDC

A team switches from polling to Debezium. List what **must stay unchanged**: transactional DB outbox writes, `eventId`, consumer inbox, idempotency, retries/DLQs, monitoring, and outage tests. Also assess the extra infrastructure/bridge needed if downstream consumers still use RabbitMQ via Spring AMQP.

### Self-Check Questions

1. Which failure window does an outbox eliminate so event-publishing intent isn't lost?
2. Why doesn't `@Transactional` around DB + `RabbitTemplate` create an atomic distributed transaction?
3. When is a relay allowed to mark a row `PUBLISHED`?
4. Is it possible to receive both a publisher ACK and a `basic.return`?
5. Why must `eventId` stay constant while `publishAttemptId` changes on republish?
6. How do `FOR UPDATE SKIP LOCKED` and `lease_until` serve different purposes?
7. What does a fencing token prevent, and what can it not prevent?
8. What breaks if the inbox marker insert commits before the side effect executes?
9. How does a duplicate publish differ from a consumer redelivery?
10. Why doesn't `x-death.count` count every Spring Retry attempt?
11. Why doesn't CDC automatically solve exactly-once processing?
12. How should inbox retention relate to the replay window from outbox/DLQs?
13. Why aren't outbox/inbox enough to guarantee sending an email exactly once?
14. When do you need a saga rather than outbox + inbox alone?

## 19. Summary and References

In distributed transaction architectures using Spring AMQP, an **outbox** turns "need to emit an event" into a **durable change inside the same transaction as business state**. Relays can retry when RabbitMQ errors and update status based on **publisher confirms + mandatory returns**, yet may still emit duplicates on crashes/timeouts at the broker/DB boundary. An **inbox** places a unique marker and side effects inside **the same transaction in the consumer DB**, ensuring duplicate deliveries or republishes with the same `eventId` never repeat business effects.

A resilient design combines **stable `eventId`s, leases/claim tokens, bounded retries, DLQs/quarantine, aggregate ordering policies, replay-horizon cleanup, and end-to-end observability**. Outbox/inbox **are not** XA/2PC and do not eliminate the need for sagas or idempotency on non-DB external systems. Explicitly test the crash windows **after confirm before `markPublished`** and **after DB commit before consumer ACK**—those exact two windows show why both patterns belong together.

**Official sources for version-specific lookup and verification:**

- Spring AMQP — RabbitTemplate, Correlated Publisher Confirms and Returns: https://docs.spring.io/spring-amqp/reference/amqp/template.html
- Spring AMQP — Transaction Management and Best Efforts One Phase Commit: https://docs.spring.io/spring-amqp/reference/amqp/transactions.html
- Spring AMQP — Error Handling and Retry: https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html
- Spring AMQP — Listener Container Configuration: https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html
- Spring Boot 3.5 — RabbitMQ Application Properties: https://docs.spring.io/spring-boot/3.5/appendix/application-properties/
- RabbitMQ — Consumer Acknowledgements and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- RabbitMQ — Publishers, Mandatory Returns, Routing Failures: https://www.rabbitmq.com/docs/publishers
- RabbitMQ — Dead Letter Exchanges and Safety: https://www.rabbitmq.com/docs/dlx
- Debezium — Outbox Event Router (primarily Kafka Connect, not a native RabbitMQ relay): https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html
- PostgreSQL — `SELECT` and `FOR UPDATE SKIP LOCKED`: https://www.postgresql.org/docs/current/sql-select.html
- PostgreSQL — Transaction Isolation: https://www.postgresql.org/docs/current/transaction-iso.html
- Testcontainers — RabbitMQ Module: https://java.testcontainers.org/modules/rabbitmq/
