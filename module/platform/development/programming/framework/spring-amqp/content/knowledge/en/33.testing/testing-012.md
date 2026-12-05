# Testing Transactions, Outbox, and Idempotent Business Effects

## 1. Goal of End-to-End Reliability Testing

In the **Testing** chapter of the **SPRING_AMQP** module, applications use `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings for asynchronous work. When a business flow also involves databases, external APIs, retries, and dead-lettering, the critical question is not just *"did the message reach the consumer?"*—it is:

> **If any component fails at any point in time, can business work be lost, applied twice, or falsely reported complete?**

For example: the Payment Service receives a payment result, writes a `payment_receipts` row in PostgreSQL, and publishes a `PaymentPaid` event. The Loyalty Service consumes the event and credits points. The system must uphold three properties:

1. **Producer database atomicity:** the payment row and the **outbox** row must commit or roll back together; never record a payment without the intent to emit its event.
2. **Controlled at-least-once publishing:** when RabbitMQ fails or a publisher confirm is lost, the outbox retains the publish intent; the relay can resend the same event, even if the broker already received it earlier.
3. **Idempotent business effects:** whether the consumer receives the same message twice or two messages with different `eventId`s for the same payment operation, loyalty points are credited **only once per business key**.

These properties must be **verified via data state** and fault injection, not merely `verify(listener).handle(...)` or counting publish calls.

### What Not to Promise

RabbitMQ and PostgreSQL do not normally participate in a **single atomic transaction**. Spring AMQP supports `channelTransacted` and synchronization with external transactions under the *Best Efforts 1 Phase Commit* pattern, yet a failure window remains where one side commits and the other fails. `RabbitTransactionManager` does not provide XA transactions shared with JDBC.

Therefore, the **transactional outbox + idempotent consumer** pattern is the practical foundation for testing disconnections, replays, lost confirms, and mid-step crashes. It does not produce "exactly-once delivery" on the wire; it achieves **one valid business effect**.

## 2. Sample Architecture and Failure Points

```mermaid
sequenceDiagram
    participant API as Payment API
    participant PG1 as Producer PostgreSQL
    participant R as Outbox Relay
    participant MQ as RabbitMQ
    participant C as Loyalty Consumer
    participant PG2 as Consumer PostgreSQL
    API->>PG1: BEGIN; INSERT payment_receipts + outbox_event
    PG1-->>API: COMMIT
    R->>PG1: Claim outbox event
    PG1-->>R: Payload + stable eventId
    R->>MQ: Publish PaymentPaid
    MQ-->>R: Confirm/return
    R->>PG1: Mark SENT once confirm ACKed and routed
    MQ->>C: Deliver (unacked)
    C->>PG2: BEGIN; INSERT inbox + loyalty_ledger
    PG2-->>C: COMMIT
    C->>MQ: Consumer ACK
    Note over R,MQ: Confirm lost → relay may republish
    Note over C,MQ: ACK lost → broker may redeliver
```

The diagram shows two logical databases; in tests you can use **the same PostgreSQL container with separate schemas or tables**. Never confuse that with sharing one transaction across the message broker.

### 2.1. State Matrix to Verify

| Failure Point | Expected State | Invariant to Assert |
| --- | --- | --- |
| After inserting payment, **before** inserting outbox | Roll back both rows | No half-written payment or missing outbox |
| After inserting outbox, **before** DB commit | Roll back both | No phantom event created |
| After DB commit, **before** publish | Outbox remains `NEW`/`IN_FLIGHT` | Relay can resume when RabbitMQ recovers |
| Broker accepts publish, **confirm lost** | Relay cannot safely mark `SENT` | May republish, keeping the exact same `eventId` |
| Publisher confirm ACK yet wrong routing | Broker may return message | Never mark `SENT` if mandatory return occurred |
| After publish confirm, **before** marking `SENT` | Outbox still eligible for retry | Republish does not credit points twice |
| Consumer inserts inbox, **before** inserting ledger | Roll back inbox and ledger | No false "already done" marker |
| Consumer commits ledger, **before** ACK | Broker may redeliver | Ledger still has exactly one credit |
| Two consumers process same business key concurrently | Unique constraint arbitrates | Only one transaction applies |
| External API applied effect yet client timed out | Outcome indeterminate | Requires idempotency key on **target API** or reconciliation |

The key to testing is asserting **durable state** at every row: DB rows, publisher confirms/returns, deliveries/redeliveries, DLQs, and final business outcomes.

## 3. Choosing the Right Testing Levels

Do not try to verify everything with one giant end-to-end test. Use a balanced "testing pyramid":

| Layer | Scope | Tools | Verifies | Cannot Verify |
| --- | --- | --- | --- | --- |
| Unit | Key selection rules, retry policies, error classification | JUnit 5, Mockito | Pure logic and branches | Real commits, unique constraints, real acks |
| Repository/DB integration | Transactions, unique keys, locks, `ON CONFLICT` | PostgreSQL Testcontainers | Rollback/commit, DB contention | RabbitMQ delivery, confirms/returns |
| Messaging integration | Exchange/queue/binding, conversion, listeners, ack, retries | RabbitMQ Testcontainers + Spring Boot | AMQP flows and broker faults | Atomicity with DB unless wired to a real DB |
| End-to-end | Producer DB → outbox relay → RabbitMQ → consumer DB | PostgreSQL + RabbitMQ Testcontainers | End-to-end business invariants | Does not exercise every crash if only happy path runs |
| Fault/chaos | Process kills, connection drops, lost confirms, timeouts | Fault hooks, network proxies, container restarts | Recovery inside failure windows | Does not eliminate every production failure probability |

Spring AMQP includes `spring-rabbit-test` with `@RabbitListenerTest`, `RabbitListenerTestHarness`, and `TestRabbitTemplate`. They are helpful for observing listener calls or testing logic **without a broker**, yet `TestRabbitTemplate` invokes listeners directly on the test thread and simulates neither queue durability, broker ACKs/confirms, network partitions, nor post-disconnect redelivery. The invariants in section 2 require tests against **real RabbitMQ and PostgreSQL**.

## 4. Business Contract: Identifiers and Sample Data

Assume each **payment transaction** must credit loyalty points once, even if the producer publishes multiple times or the consumer runs multiple replicas.

```java
import java.util.UUID;

public record PaymentPaidEvent(
        UUID eventId,
        String paymentId,
        String orderId,
        String customerId,
        int points
) {}
```

Distinctions:

- `eventId`: logical event ID; must **stay identical** across all outbox relay retries.
- `paymentId`: business key in this example—one successful payment earns points once.
- `orderId`: order ID for traceability; **do not** use as the unique key if an order can legitimately have multiple payments.
- `consumerName`: isolation scope, e.g. `loyalty-credit`; other services can still process the same event independently.

A producer might mint a new event ID due to an application bug while still referring to **the same payment**. Thus, tests must cover both **duplicate `eventId`** and **different `eventId`, same `paymentId`**.

## 5. PostgreSQL Schema for Testing Transactions, Outbox, and Inbox

Use PostgreSQL because tests must verify **`ON CONFLICT DO NOTHING`, `UNIQUE`, real transactions, and `FOR UPDATE SKIP LOCKED`**. H2 may not faithfully reproduce semantics under concurrent contention.

```sql
CREATE TABLE payment_receipts (
    payment_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox_event (
    event_id UUID PRIMARY KEY,
    payment_id TEXT NOT NULL REFERENCES payment_receipts(payment_id),
    payload JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'NEW'
        CHECK (status IN ('NEW', 'IN_FLIGHT', 'SENT')),
    attempts INT NOT NULL DEFAULT 0,
    claim_token UUID,
    lease_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX ix_outbox_pending
    ON outbox_event (status, lease_until, created_at);

CREATE TABLE consumer_inbox (
    consumer_name TEXT NOT NULL,
    dedupe_key TEXT NOT NULL,
    first_event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, dedupe_key)
);

CREATE TABLE loyalty_ledger (
    id BIGSERIAL PRIMARY KEY,
    payment_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    points INT NOT NULL CHECK (points > 0),
    operation TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_loyalty_payment_operation
        UNIQUE (payment_id, operation)
);
```

**Two layers of defense** in the consumer:

1. `consumer_inbox`: records that the business key was applied by consumer `loyalty-credit`.
2. `loyalty_ledger`: unique constraint directly on the **business data table**, still preventing duplicates if another code path accidentally bypasses the inbox.

Both tables must be written inside the **same PostgreSQL transaction**; writing the marker to one DB and crediting points in another DB with `@Transactional` alone is **not atomic**.

For exercises, load this DDL in a migration/schema fixture at test startup. Never delete rows belonging to other tests, and never run `DROP TABLE` against a shared database.

## 6. Producer: Writing Payment and Outbox in One Transaction

Below is an illustrative service using Spring JDBC. `JdbcTemplate` and `ObjectMapper` are injected by Spring Boot. The event ID is generated **once for the new outbox row**; relay retries read that same row rather than minting a new UUID.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PaymentCommandService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper json;

    PaymentCommandService(JdbcTemplate jdbc, ObjectMapper json) {
        this.jdbc = jdbc;
        this.json = json;
    }

    @Transactional
    public void recordPaid(String paymentId, String orderId,
                           String customerId, long amountCents,
                           int points) {
        // Idempotency for the producer's own HTTP/API command.
        int inserted = jdbc.update("""
                INSERT INTO payment_receipts
                  (payment_id, order_id, customer_id, amount_cents)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (payment_id) DO NOTHING
                """, paymentId, orderId, customerId, amountCents);

        if (inserted == 0) {
            return; // Same payment already recorded; do not create a new outbox event.
        }

        var event = new PaymentPaidEvent(
                UUID.randomUUID(), paymentId, orderId, customerId, points);

        final String payload;
        try {
            payload = json.writeValueAsString(event);
        }
        catch (JsonProcessingException ex) {
            // Runtime exception → @Transactional rolls back the receipt too.
            throw new IllegalStateException("Cannot serialize event", ex);
        }

        jdbc.update("""
                INSERT INTO outbox_event
                  (event_id, payment_id, payload, status)
                VALUES (?, ?, CAST(? AS jsonb), 'NEW')
                """, event.eventId(), paymentId, payload);
    }
}
```

**What to test:** if inserting into the outbox throws an exception, the payment row must roll back too. If the same `paymentId` is called twice sequentially or concurrently, only one transaction creates the receipt and outbox row. `INSERT ... ON CONFLICT DO NOTHING` relies on the DB primary key to avoid races, rather than a `SELECT` before write.

**Example limitation:** if a second request uses the same `paymentId` with a different amount/customer, this example simply returns as a duplicate. Production must compare or store a request fingerprint to distinguish a **valid retry** from a **data conflict**, returning an error/audit on mismatch.

## 7. Outbox Relay: Claim, Publish Confirm, Then Mark SENT

The relay runs in **two separate transaction steps**:

1. **Claim one outbox row** in a short DB transaction, commit the claim, and release the connection.
2. **Publish outside the DB transaction**, await confirmation; only when the broker confirms success **and did not return it as unroutable**, update status to `SENT`.

Never hold a DB transaction or row lock open for seconds while waiting on network/broker I/O. With multiple relay instances, use leases and claim tokens to handle dead or slow workers.

### 7.1. Safe Batch Claim SQL with Locking

A PostgreSQL atomic claim:

```sql
WITH candidate AS (
    SELECT event_id
    FROM outbox_event
    WHERE status = 'NEW'
       OR (status = 'IN_FLIGHT' AND lease_until < now())
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE outbox_event AS o
SET status = 'IN_FLIGHT',
    claim_token = :token,
    lease_until = now() + INTERVAL '45 seconds',
    attempts = attempts + 1
FROM candidate
WHERE o.event_id = candidate.event_id
RETURNING o.event_id, o.payload::text, o.claim_token;
```

**Purpose of `SKIP LOCKED`:** two relays scanning pending rows do not block each other or claim the same row simultaneously. Once the claim transaction commits, the row lock releases while `status/lease_until/claim_token` stay durably persisted.

Boundaries to understand:

- `lease_until` does not guarantee at-most-once publishing: a worker stalled over 45 seconds can have its row reclaimed and republished by another worker. **Duplicate publishes must be tolerated**.
- When marking `SENT`, enforce `WHERE event_id=:id AND claim_token=:token` so a stale worker never overwrites a newer claim.
- Lease duration, confirm timeouts, retry backoff, and clocks must align; use database time when evaluating leases.
- If publishing fails, **never delete the row**. It becomes reclaimable once the lease expires or per a retry schedule.

### 7.2. Repository for Claim and Mark SENT

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

record ClaimedOutbox(UUID eventId, String payload, UUID claimToken) {}

@Repository
class OutboxRepository {
    private final JdbcTemplate jdbc;

    OutboxRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ClaimedOutbox claimOne() {
        UUID token = UUID.randomUUID();

        return jdbc.query("""
                WITH candidate AS (
                    SELECT event_id FROM outbox_event
                    WHERE status = 'NEW'
                       OR (status = 'IN_FLIGHT'
                           AND lease_until < now())
                    ORDER BY created_at
                    FOR UPDATE SKIP LOCKED
                    LIMIT 1
                )
                UPDATE outbox_event AS o
                SET status = 'IN_FLIGHT',
                    claim_token = ?,
                    lease_until = now() + INTERVAL '45 seconds',
                    attempts = attempts + 1
                FROM candidate
                WHERE o.event_id = candidate.event_id
                RETURNING o.event_id, o.payload::text, o.claim_token
                """,
                rs -> rs.next()
                    ? new ClaimedOutbox(
                            rs.getObject("event_id", UUID.class),
                            rs.getString("payload"),
                            rs.getObject("claim_token", UUID.class))
                    : null,
                token);
    }

    @Transactional
    public boolean markSent(UUID eventId, UUID token) {
        return jdbc.update("""
                UPDATE outbox_event
                SET status = 'SENT',
                    published_at = now(),
                    lease_until = NULL,
                    claim_token = NULL
                WHERE event_id = ?
                  AND claim_token = ?
                  AND status = 'IN_FLIGHT'
                """, eventId, token) == 1;
    }
}
```

Because `claimOne()` and `markSent()` sit on a **Spring bean separate from the relay**, the `@Transactional` proxy guarantees the claim commits **before** the relay publishes. Calling a `@Transactional` method via `this.claimOne()` inside the same class can bypass the default Spring proxy.

### 7.3. Spring AMQP Topology and Publisher Confirms

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PaymentMessagingTopology {
    @Bean
    DirectExchange paymentEventsExchange() {
        return new DirectExchange("payments.events.x", true, false);
    }

    @Bean
    DirectExchange paymentDlx() {
        return new DirectExchange("payments.dlx", true, false);
    }

    @Bean
    Queue loyaltyPaymentQueue() {
        return QueueBuilder.durable("loyalty.payment.q")
                .deadLetterExchange("payments.dlx")
                .deadLetterRoutingKey("payment.invalid")
                .build();
    }

    @Bean
    Queue loyaltyPaymentDlq() {
        return QueueBuilder.durable("loyalty.payment.dlq").build();
    }

    @Bean
    Binding paymentRoute(Queue loyaltyPaymentQueue,
                         DirectExchange paymentEventsExchange) {
        return BindingBuilder.bind(loyaltyPaymentQueue)
                .to(paymentEventsExchange)
                .with("payment.paid");
    }

    @Bean
    Binding paymentDlqRoute(Queue loyaltyPaymentDlq,
                            DirectExchange paymentDlx) {
        return BindingBuilder.bind(loyaltyPaymentDlq)
                .to(paymentDlx)
                .with("payment.invalid");
    }
}
```

For Spring Boot using the RabbitMQ AMQP 0.9.1 stack:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        max-concurrency: 2
        prefetch: 10
```

**Distinguish confirm from return:** the broker can confirm ACK because it accepted the message into the exchange, yet if the routing key matches no queue and `mandatory=true`, the message is **returned**. Before the outbox considers the message routed to the intended queue, it must check **both ACK and zero returns**. Queue/route names and topology health still require testing.

### 7.4. Relay Using RabbitTemplate with CorrelationData

```java
import java.nio.charset.StandardCharsets;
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
class PaymentOutboxRelay {
    private static final Logger log =
            LoggerFactory.getLogger(PaymentOutboxRelay.class);

    private final OutboxRepository outbox;
    private final RabbitTemplate template;

    PaymentOutboxRelay(OutboxRepository outbox, RabbitTemplate template) {
        this.outbox = outbox;
        this.template = template;
    }

    // Requires @EnableScheduling in @Configuration or Spring Boot setup.
    @Scheduled(fixedDelayString = "${app.outbox.poll-ms:1000}")
    public void publishOne() {
        ClaimedOutbox row = outbox.claimOne();
        if (row == null) {
            return;
        }

        var props = new MessageProperties();
        props.setMessageId(row.eventId().toString()); // Stable across retry.
        props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
        props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);

        var message = new Message(
                row.payload().getBytes(StandardCharsets.UTF_8), props);

        // Correlation ID unique per publish attempt; messageId remains stable.
        var correlation = new CorrelationData(
                row.eventId() + ":" + row.claimToken());

        try {
            template.send("payments.events.x", "payment.paid",
                    message, correlation);

            var result = correlation.getFuture().get(10, TimeUnit.SECONDS);

            if (result.isAck() && correlation.getReturned() == null) {
                boolean changed =
                        outbox.markSent(row.eventId(), row.claimToken());
                if (!changed) {
                    log.warn("Stale outbox claim: {}", row.eventId());
                }
            }
            else {
                // Do not mark SENT; retry once lease expires.
                log.warn("Outbox not confirmed/routed: {}", row.eventId());
            }
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            log.warn("Relay interrupted: {}", row.eventId());
        }
        catch (Exception ex) {
            // Connection failed or confirm timed out: outcome is ambiguous.
            log.warn("Outbox publish pending retry: {}", row.eventId(), ex);
        }
    }
}
```

This is a **minimal relay for learning and testing**, not a full production scheduler. Production requires attempt caps, backoff, batching, poison-row handling, health checks, and outbox age alerting. If a row fails repeatedly, transition it to an intervention state rather than **deleting the publish intent**.

Behaviors to test individually:

- When `result.isAck() == false`, never mark `SENT`.
- When `result.isAck() == true` yet `correlation.getReturned() != null`, never mark `SENT`.
- When the future times out or connection drops, keep the row retryable.
- When `markSent` fails **after** confirm ACK, the next claim republishes with the exact same `messageId`.
- When two relays race for one row, the claim token blocks the stale worker from marking it; duplicate publishes can still happen if the lease expires before the slow relay finishes.

**Publisher confirms only confirm broker acceptance per RabbitMQ settings**, not "the consumer applied loyalty points".

## 8. Consumer: Inbox + Ledger in One Transaction

### 8.1. Writing the Business Effect Exactly Once

```java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class LoyaltyCreditService {
    private final JdbcTemplate jdbc;

    LoyaltyCreditService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public boolean creditOnce(PaymentPaidEvent event) {
        String key = "payment-paid:" + event.paymentId();

        int first = jdbc.update("""
                INSERT INTO consumer_inbox
                  (consumer_name, dedupe_key, first_event_id)
                VALUES ('loyalty-credit', ?, ?)
                ON CONFLICT (consumer_name, dedupe_key) DO NOTHING
                """, key, event.eventId());

        if (first == 0) {
            return false; // Duplicate: no business effect.
        }

        jdbc.update("""
                INSERT INTO loyalty_ledger
                  (payment_id, customer_id, points, operation)
                VALUES (?, ?, ?, 'PAYMENT_PAID')
                """, event.paymentId(), event.customerId(), event.points());

        return true;
    }
}
```

**Why is this resilient to failures?**

- If inserting into the ledger fails, `@Transactional` rolls back both the inbox marker and the ledger.
- If the commit succeeds yet the consumer ACK is lost, redelivery hits the inbox unique key and skips crediting points a second time.
- If two messages arrive with **different event IDs yet the same payment ID**, business key `payment-paid:{paymentId}` still prevents duplicate credits.
- If two consumers run concurrently, the `consumer_inbox` primary key and ledger unique constraint arbitrate in the database. A `SELECT` then `INSERT` without a unique constraint is insufficient.

If two messages share the same business key yet carry different `points` or `customerId` values, production should log a **conflicting duplicate** or verify a payload fingerprint. Never silently ignore conflicting data as valid. Tests should cover that case too.

### 8.2. Listener ACKs Only After the Service Commits

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyPaymentListener {
    private final ObjectMapper json;
    private final LoyaltyCreditService loyalty;

    LoyaltyPaymentListener(ObjectMapper json, LoyaltyCreditService loyalty) {
        this.json = json;
        this.loyalty = loyalty;
    }

    @RabbitListener(id = "loyaltyPayments", queues = "loyalty.payment.q")
    public void handle(Message message) {
        String messageId = message.getMessageProperties().getMessageId();
        final PaymentPaidEvent event;

        try {
            event = json.readValue(message.getBody(), PaymentPaidEvent.class);
        }
        catch (JsonProcessingException ex) {
            throw new AmqpRejectAndDontRequeueException("Invalid JSON", ex);
        }

        if (event == null || event.eventId() == null
                || messageId == null
                || !messageId.equals(event.eventId().toString())
                || event.paymentId() == null || event.paymentId().isBlank()
                || event.customerId() == null || event.customerId().isBlank()
                || event.points() <= 0) {
            throw new AmqpRejectAndDontRequeueException(
                    "Invalid PaymentPaid event");
        }

        loyalty.creditOnce(event);
        // @Transactional service has committed before this method returns.
        // Spring AUTO mode will acknowledge successful delivery.
    }
}
```

**Never call `Channel.basicAck()` manually** in the listener above if the container runs in `AcknowledgeMode.AUTO`. On transient DB errors, exceptions must propagate so the container applies retries/nacks; on unfixable payloads, throw `AmqpRejectAndDontRequeueException` to route to the DLQ.

With normal synchronous listeners, placing `@Transactional` on a **separate service bean** ensures the Spring transaction proxy commits before `@RabbitListener` returns. Never place `@Transactional` on the entire test method and assume it accurately simulates consumers running on separate threads.

## 9. Setting Up Integration Tests with RabbitMQ and PostgreSQL

### 9.1. Dependencies and Versions

Typical components:

- Spring Boot starters for AMQP 0.9.1, JDBC, and PostgreSQL driver.
- `spring-boot-starter-test` and `spring-rabbit-test`.
- JUnit 5, Awaitility (awaiting async conditions), and Testcontainers RabbitMQ + PostgreSQL.

**Version-sensitive:** Testcontainers **2.x** changed artifact names compared to 1.x. For 2.0.5, the official Testcontainers module coordinates are:

```groovy
dependencies {
    testImplementation "org.springframework.boot:spring-boot-starter-test"
    testImplementation "org.springframework.amqp:spring-rabbit-test"

    testImplementation platform("org.testcontainers:testcontainers-bom:2.0.5")
    testImplementation "org.testcontainers:testcontainers-junit-jupiter"
    testImplementation "org.testcontainers:testcontainers-rabbitmq"
    testImplementation "org.testcontainers:testcontainers-postgresql"

    testImplementation "org.awaitility:awaitility"
    runtimeOnly "org.postgresql:postgresql"
}
```

With Testcontainers **1.x**, use `org.testcontainers:junit-jupiter`, `org.testcontainers:rabbitmq`, `org.testcontainers:postgresql`, and container packages under `org.testcontainers.containers`. Never mix half 1.x APIs with half 2.x dependencies. If the Spring Boot BOM manages Testcontainers, pick BOM-compatible versions or override **all** modules consistently together.

### 9.2. JUnit 5 Testcontainers and DynamicPropertySource

The skeleton below targets **Testcontainers 2.x** and Spring Boot 3.x / Spring AMQP 3.x, Java 17+.

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.rabbitmq.RabbitMQContainer;
import org.testcontainers.postgresql.PostgreSQLContainer;

@Testcontainers
@SpringBootTest(properties = "spring.sql.init.mode=always")
class PaymentReliabilityIT {

    @Container
    static final RabbitMQContainer RABBIT =
            new RabbitMQContainer("rabbitmq:4.1-management");

    @Container
    static final PostgreSQLContainer POSTGRES =
            new PostgreSQLContainer("postgres:16-alpine");

    @DynamicPropertySource
    static void connections(DynamicPropertyRegistry registry) {
        registry.add("spring.rabbitmq.host", RABBIT::getHost);
        registry.add("spring.rabbitmq.port", RABBIT::getAmqpPort);
        registry.add("spring.rabbitmq.username", () -> "guest");
        registry.add("spring.rabbitmq.password", () -> "guest");

        registry.add("spring.datasource.url", POSTGRES::getJdbcUrl);
        registry.add("spring.datasource.username", POSTGRES::getUsername);
        registry.add("spring.datasource.password", POSTGRES::getPassword);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired PaymentCommandService paymentCommand;

    @Test
    void applicationContextStarts() {
        // Starts both backing service connections in an isolated environment.
        // Tests below add assertions on actual state.
    }
}
```

For the skeleton to boot properly, the test class needs the **application configuration holding the beans from sections 6–8**, declared topology, and PostgreSQL schema initialization (e.g., via test migrations or `src/test/resources/schema.sql`). Note that Spring Boot can start the scheduled outbox relay immediately upon context readiness; to **test claim/publish deterministically**, gate relay scheduling behind a test property and invoke `publishOne()` manually.

Example way to disable scheduling in tests:

```text
Production:  @ConditionalOnProperty(name="app.outbox.auto", havingValue="true")
             applied to the scheduling adapter; default true by design.
Tests:       app.outbox.auto=false
             invoke relay.publishOne() step by step around fault injection.
```

That is a **design suggestion**, not a built-in Spring AMQP property. The `PaymentOutboxRelay` snippet in section 7 does not include that conditional annotation yet; add the condition and test fixture if adopting this setup.

### 9.3. Never Put `@Transactional` on End-to-End Test Methods

A test method annotated with `@Transactional` is normally **rolled back at the end of the test** by Spring Test. That causes tests to pass falsely: the producer inserts the outbox row inside an uncommitted test transaction while the relay on another thread/transaction cannot even see the row.

**Rules:**

- For asynchronous end-to-end tests, **do not** annotate the test method with `@Transactional` when testing real commits.
- Use a unique `paymentId`/`eventId` per test, or clean up rows only after cleanly stopping listeners/relays.
- When inspecting intermediate state between steps, use `TransactionTemplate` or service methods with explicit transaction boundaries.
- Never assert only returned objects; query PostgreSQL in a fresh transaction to verify durable state.

### 9.4. Awaitility Instead of `Thread.sleep`

Message processing and scheduling do not finish the instant a publish call returns. Never use `Thread.sleep(2000)` as proof; it will flake under slow CI.

```java
import java.time.Duration;
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.assertEquals;

void awaitOneLoyaltyEntry(JdbcTemplate jdbc, String paymentId) {
    await().atMost(Duration.ofSeconds(15))
            .pollInterval(Duration.ofMillis(100))
            .untilAsserted(() -> {
                Long count = jdbc.queryForObject("""
                        SELECT count(*) FROM loyalty_ledger
                        WHERE payment_id = ?
                        """, Long.class, paymentId);
                assertEquals(1L, count);
            });
}
```

Awaitility waits until **a condition becomes true**, yet "exactly one" tests must wait long enough or assert **after actively draining all pending deliveries/retries**. The moment the count becomes 1 does not prove the second duplicate won't arrive next. It is better to send two duplicates, wait until both attempts are recorded or the queue drains, and then assert the ledger count remains one.

## 10. Core Transactional Tests

### 10.1. Writing Payment and Outbox Is One Atomic Unit

Happy-path test:

```java
@Test
void recordsPaymentAndOutboxTogether() {
    String paymentId = "PAY-" + java.util.UUID.randomUUID();

    paymentCommand.recordPaid(paymentId, "ORD-7", "CUS-9", 100_000, 10);

    Long payments = jdbc.queryForObject("""
            SELECT count(*) FROM payment_receipts WHERE payment_id = ?
            """, Long.class, paymentId);
    Long outbox = jdbc.queryForObject("""
            SELECT count(*) FROM outbox_event WHERE payment_id = ?
            """, Long.class, paymentId);

    org.junit.jupiter.api.Assertions.assertEquals(1L, payments);
    org.junit.jupiter.api.Assertions.assertEquals(1L, outbox);
}
```

Testing rollback requires **deliberately failing the outbox insert after the payment row was inserted**. Place a test-only hook at the boundary between the two writes:

```java
// In PaymentCommandService under test:
jdbc.update("INSERT INTO payment_receipts ...", ...);
faultHook.afterReceiptInserted(paymentId); // Test-only hook; production no-op
jdbc.update("INSERT INTO outbox_event ...", ...);
```

Configure the hook to throw a `RuntimeException` once, invoke the service, and assert **both tables contain zero rows for that payment**. If the service catches the exception and returns normally, the test must fail because a receipt exists without an outbox entry.

### 10.2. Consumer Rolls Back Both Marker and Business Effect

Because `loyalty_ledger.points` has `CHECK(points > 0)`, we can deliberately pass an invalid value **directly to the transactional service** to verify rollback. This is a DB-layer test and **does not** go through the listener (real listeners validate `points` upfront).

```java
import java.util.UUID;
import org.springframework.dao.DataIntegrityViolationException;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rollsBackInboxWhenLedgerInsertFails() {
    String paymentId = "PAY-" + UUID.randomUUID();
    var invalid = new PaymentPaidEvent(
            UUID.randomUUID(), paymentId, "ORD-7", "CUS-9", -5);

    assertThrows(DataIntegrityViolationException.class,
            () -> loyaltyCreditService.creditOnce(invalid));

    Long inboxRows = jdbc.queryForObject("""
            SELECT count(*) FROM consumer_inbox
            WHERE consumer_name = 'loyalty-credit'
              AND dedupe_key = ?
            """, Long.class, "payment-paid:" + paymentId);

    Long ledgerRows = jdbc.queryForObject("""
            SELECT count(*) FROM loyalty_ledger WHERE payment_id = ?
            """, Long.class, paymentId);

    assertEquals(0L, inboxRows);
    assertEquals(0L, ledgerRows);
}
```

This test proves the invariant only when `LoyaltyCreditService.creditOnce` is actually invoked through its Spring proxy, both tables share the **same datasource/transaction manager**, and the exception triggers transaction rollback.

### 10.3. Producer Retry with Same `paymentId` Creates No Extra Event

```java
@Test
void duplicatePaymentCommandCreatesOneOutboxEvent() {
    String paymentId = "PAY-" + java.util.UUID.randomUUID();

    paymentCommand.recordPaid(paymentId, "ORD-7", "CUS-9", 100_000, 10);
    paymentCommand.recordPaid(paymentId, "ORD-7", "CUS-9", 100_000, 10);

    Long rows = jdbc.queryForObject("""
            SELECT count(*) FROM outbox_event WHERE payment_id = ?
            """, Long.class, paymentId);
    org.junit.jupiter.api.Assertions.assertEquals(1L, rows);
}
```

Also test **two concurrent HTTP/API commands** with the same payment ID: the database primary key must guarantee only one receipt/outbox commits. Never test concurrency races solely with two sequential calls.

## 11. Testing the Outbox Relay: Success, Lost Confirm, Unroutable, and Claim Races

### 11.1. Testing Publisher Confirms + Returns

Per Spring AMQP, `CorrelationData` holds both the confirm future and `getReturned()`; the returned message (if any) is populated before the future completes. With `mandatory=true`, a routing key reaching no queue can receive **publisher ACK alongside a return**.

Distinguish clearly:

| Confirm | Returned | Mark Outbox `SENT`? | Reason |
| --- | --- | --- | --- |
| ACK | `null` | **Yes** | Broker confirmed publish and reported no unroutable return |
| ACK | non-`null` | **No** | Message reached no target queue |
| NACK | any | **No** | Publish was not confirmed successful |
| Timeout/exception | unknown | **No** | Unknown whether broker accepted; leave for retry |
| ACK yet DB `markSent` fails | not `SENT` | **Must not delete row** | Will republish; consumer deduplicates |

**Never mock `RabbitTemplate` and claim you tested broker routing.** Unit tests for relay logic can mock the outcomes above, while integration tests must use real exchanges/queues/bindings to verify `mandatory` and `returns` actually fire.

### 11.2. Simulating a Crash After Confirm, Before Mark `SENT`

Fault hook placement:

```text
RabbitMQ accepts publish and sends ACK
        |
        v
CorrelationData.getFuture() completes
        |
        +--> [TEST INJECTION: throw exception / kill relay]
        |
        v
outbox.markSent(eventId, claimToken)
```

Expected post-failure behavior: row remains `IN_FLIGHT`; once the lease expires, another relay or subsequent poll reclaims it and republishes **the same `eventId`**. The downstream consumer still holds only one ledger row.

For fast, deterministic tests, allow configuring a short **lease duration in the test profile** or adjust it via a transactional test repository helper rather than waiting 45 real seconds. Never mutate `created_at`/`published_at` on production data.

### 11.3. Testing Contention Between Two Relays

Launch two threads calling `claimOne()` simultaneously (via barrier/latch). Given **one pending outbox row** with an active lease:

- One thread receives the `ClaimedOutbox`.
- The other thread receives `null` (or a different row, if any exist).
- After commit, querying the DB shows `attempts=1` and a stable claim token.
- When forcing the lease to expire and reclaiming, the new token must differ from the old token. The stale worker calling `markSent` with the old token must return **false**.

Run this test against **real PostgreSQL**—never a mocked repository or H2—when verifying `SKIP LOCKED`.

### 11.4. Testing Broker Unavailability

Never stop a shared static `@Testcontainers` container arbitrarily inside one test method: subsequent methods will break. Dedicate a **separate chaos test class/fixture** managing container lifecycles and Spring context.

Scenario:

1. Ensure the producer writes the receipt and outbox row successfully.
2. Stop RabbitMQ **after DB commit** and before relay publish, or place Toxiproxy to sever TCP between relay and broker.
3. Run the relay and assert `SENT` count **does not increase**; the row remains retryable after lease/backoff.
4. Restore RabbitMQ, let the relay republish, and wait for `SENT`.
5. Wait for consumer processing and assert exactly one ledger row.

If the broker disconnects **after receiving the message yet before sending confirm**, it is impossible to know whether the broker persisted it. Tests must tolerate **duplicate delivery** while forbidding **duplicate business effects**.

## 12. Testing Consumer Idempotency: Duplicate IDs, Duplicate Business Keys, Crashes, and Concurrency

### 12.1. Helper Sending Raw Messages with a Stable `messageId`

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

void sendPaymentPaid(RabbitTemplate template,
                     ObjectMapper mapper,
                     PaymentPaidEvent event) throws Exception {
    var props = new MessageProperties();
    props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
    props.setMessageId(event.eventId().toString());

    template.send("payments.events.x", "payment.paid",
            new Message(mapper.writeValueAsBytes(event), props));
}
```

A direct publish helper lets you test **the consumer in isolation** without depending on the outbox relay; test the relay in section 11, then write a few end-to-end tests integrating both sides.

### 12.2. Sending the Same Event Twice

```java
import java.util.UUID;

@Test
void sameEventTwiceCreditsOnlyOnce() throws Exception {
    String paymentId = "PAY-" + UUID.randomUUID();
    var event = new PaymentPaidEvent(
            UUID.randomUUID(), paymentId, "ORD-7", "CUS-9", 10);

    sendPaymentPaid(rabbitTemplate, objectMapper, event);
    sendPaymentPaid(rabbitTemplate, objectMapper, event);

    await().atMost(java.time.Duration.ofSeconds(15))
            .untilAsserted(() -> {
                Long count = jdbc.queryForObject("""
                        SELECT count(*) FROM loyalty_ledger
                        WHERE payment_id = ?
                        """, Long.class, paymentId);
                org.junit.jupiter.api.Assertions.assertEquals(1L, count);
            });

    // After confirming both deliveries were processed or the queue drained,
    // re-assert ledger is unchanged; checking count=1 too early is insufficient.
}
```

### 12.3. Different Event IDs Yet Same Business Effect

```java
@Test
void differentEventIdsSamePaymentStillCreditOnce() throws Exception {
    String paymentId = "PAY-" + UUID.randomUUID();
    var first = new PaymentPaidEvent(
            UUID.randomUUID(), paymentId, "ORD-7", "CUS-9", 10);
    var retryWithNewId = new PaymentPaidEvent(
            UUID.randomUUID(), paymentId, "ORD-7", "CUS-9", 10);

    sendPaymentPaid(rabbitTemplate, objectMapper, first);
    sendPaymentPaid(rabbitTemplate, objectMapper, retryWithNewId);

    awaitOneLoyaltyEntry(jdbc, paymentId);
    // Wait for both attempts to finish, then assert ledger and inbox == 1.
}
```

This tests **business-key deduplication**, which is stronger than deduplicating by `eventId` alone. Also include a case with **two distinct `paymentId`s for the same `customerId`** producing **two** ledger rows—avoiding overly broad keys that drop legitimate operations.

### 12.4. Simulating a Crash **After DB Commit, Before Consumer ACK**

This is the single most critical scenario to prove an idempotent consumer:

```text
RabbitMQ delivers event
    |
    v
@RabbitListener -> LoyaltyCreditService.creditOnce(event)
    |
    v
DB transaction COMMITs
    |
    +-- TEST INJECTION: throw RuntimeException once
    |
    v
Listener has not returned cleanly → container does not ACK, message redelivers
    |
    v
Consumer next attempt: inbox conflict → skips second ledger write → ACK
```

You can insert a **test-only one-shot failure hook** in the listener *after* the transactional service call:

```java
loyalty.creditOnce(event);      // already committed when method returns
testFaultHook.failAfterCommitOnce(event.eventId()); // test-only, throws once
// Listener returns -> AUTO ACK
```

Test setup:

- Arm the hook for one `eventId`, and track an `attempts` counter.
- Send the event and wait for `attempts >= 2` (first fails, next redelivers).
- Assert `loyalty_ledger` contains exactly **one** row for the payment and `consumer_inbox` contains one marker.
- Assert the error does not route the message to the DLQ if test policy allows requeueing transient errors.
- Avoid a hook that throws forever: that triggers infinite requeues and flaky tests.

**Distinction:** throwing an exception from the listener after commit **simulates an unacked condition**; it is not identical to killing the process or severing TCP. Pair it with a dedicated chaos test using broker/client connections if you need to test RabbitMQ's exact redelivery behavior on connection close.

### 12.5. Two Consumers Running Concurrently

Enable `concurrency=2` or launch two replicas; send two copies (same or different event IDs) sharing the same business key, using a latch/barrier right before the inbox insert to maximize race probability.

Expectations:

- Only one transaction inserts successfully into the inbox.
- The competing transaction is rejected by the unique constraint (or waits on the first transaction's commit).
- Only one ledger row commits.
- Zero infinite deadlocks, constraint errors are not swallowed into false ACKs, and messages do not stay stuck unacked.

**Do not prove concurrency with a sequential send loop:** two deliveries might simply be processed sequentially by the same consumer. To prove real contention, use a barrier/fault hook or sufficient concurrent load, and check logs/metrics confirming execution overlap.

## 13. Testing Business Effects Outside PostgreSQL

Suppose the consumer calls a partner API instead of crediting points in the same DB:

```text
Consumer receives PaymentPaid
  -> HTTP POST /rewards/credit
  -> Partner API credits points successfully
  -> Consumer times out before receiving response
  -> RabbitMQ redelivery
  -> HTTP POST /rewards/credit again
```

`@Transactional` on the consumer **does not** span an external HTTP API. An inbox in the consumer's DB does not make the external API call and marker write atomic together either.

### 13.1. Using an Idempotency Key at the Target Service

If the API supports idempotency, send the header:

```http
POST /rewards/credit HTTP/1.1
Idempotency-Key: loyalty-credit:PAY-123
Content-Type: application/json

{"paymentId":"PAY-123","customerId":"CUS-9","points":10}
```

Test using a mock HTTP server or API sandbox:

1. Receive the first call with key `loyalty-credit:PAY-123`; the mock API simulates committing one credit.
2. Deliberately **withhold the response** or reset the connection.
3. The consumer retries with the exact same **idempotency key**; the API returns the previously stored outcome.
4. Assert the **provider-side ledger** shows **one effect**, even though HTTP attempts totaled two.
5. Send the same key with a different payload; assert the API rejects or reports a conflict per contract.

**Never assert "`HTTP requests == 1`" as the invariant** when networks can time out after commit. Request count can exceed 1; **business effect count** must equal 1.

### 13.2. When the Target Service Does Not Support Idempotency

If the API has no idempotency key, blind retries can duplicate side effects. Another strategy is needed: querying transaction status from the target, reconciling by external transaction ID, sagas/compensation, or reconciliation jobs. Test **indeterminate** outcome cases; never claim exactly-once.

### 13.3. Outbox for Emitting the Next Step

If a consumer both writes a ledger row and needs to publish `LoyaltyCredited`, insert a **new outbox row inside the same transaction as the inbox + ledger**; a second relay publishes it to RabbitMQ. Test:

- DB rollback → neither ledger row nor downstream outbox row exists.
- DB commit → both ledger row and downstream outbox row exist.
- Relay republish → downstream consumer remains idempotent per event/business key.

This architecture is composable: each service guarantees its **internal** transaction atomicity while embracing at-least-once messaging between services.

## 14. Testing Retries and Dead-Lettering Without Corrupting Business State

A pipeline achieving "one loyalty credit" that still requeues errors infinitely can overload the system. Reliability tests should cover:

| Case | Expected Behavior | Assertion |
| --- | --- | --- |
| Invalid JSON | Reject without requeue | Zero inbox/ledger rows; DLQ holds message if configured |
| Missing `eventId`/business key | Reject or quarantine | Zero side effects; logs emit standardized error code |
| Transient DB disconnect | Retry with backoff/cap | Never falsely ACK; applies once after recovery |
| Valid unique duplicate | Return cleanly, ACK | No repeated error; ledger stays at one |
| Same key, different payload | Conflict alert/audit per policy | Never silently overwrites data |
| Retries exhausted | Move to DLQ or intervention state | Message never vanishes silently |
| Replay message from DLQ | Deduplication still holds | Ledger does not increment if already processed |

Container `defaultRequeueRejected` and `ConditionalRejectingErrorHandler` control whether errors requeue or reject; exact behavior depends on exceptions, retry interceptors, and broker DLX setup. **Never assume simply naming a queue `.dlq` sends failed messages there automatically.** Declare dead-letter exchanges/routes and test against a real broker.

## 15. Observing Test Outcomes: Measure "Effects", Not Just "Deliveries"

### 15.1. Metrics and Signals to Collect

| Metric | Meaning |
| --- | --- |
| `payment_receipts` count | How many times producer commands committed |
| `outbox_event` count / status / attempts | Pending publish intents, confirmed rows, retry counts |
| Publisher confirms ACK/NACK | Broker accepted or rejected publishes |
| Publisher returned messages | Published to exchange yet unroutable to any queue |
| `consumer_inbox` unique keys | How many distinct business effects were accepted |
| `loyalty_ledger` count and total points | Final business outcome |
| Consumer delivery/redelivery attempts | Whether repeated deliveries actually occurred |
| RabbitMQ ready/unacked, DLQ depth | Queued, unacknowledged, or failed messages |
| Outbox age (oldest unsent) | Recovery lag and relay health |
| End-to-end completion p95/p99 | SLA from payment commit to effect commit |

A complete "at-least-once" test proves **at least one delivery produces the outcome** under normal conditions, and **redeliveries never multiply effects** under failure conditions. Counting `@RabbitListener` invocations alone is insufficient: the listener might run twice while the DB unique key prevented duplicates, or run once and roll back.

### 15.2. SQL Invariant Checks

```sql
-- Only one receipt per payment:
SELECT payment_id, count(*) AS n
FROM payment_receipts
GROUP BY payment_id HAVING count(*) > 1;

-- No duplicate markers per consumer/business key:
SELECT consumer_name, dedupe_key, count(*) AS n
FROM consumer_inbox
GROUP BY consumer_name, dedupe_key HAVING count(*) > 1;

-- No duplicate credits for the same payment/operation:
SELECT payment_id, operation, count(*) AS n
FROM loyalty_ledger
GROUP BY payment_id, operation HAVING count(*) > 1;

-- Receipts missing an outbox event:
SELECT p.payment_id
FROM payment_receipts p
LEFT JOIN outbox_event o ON o.payment_id = p.payment_id
WHERE o.event_id IS NULL;
```

The first three queries must return **0 rows** due to primary/unique constraints; the final query verifies the producer invariant, noting that some business domains may save receipts **without requiring an event**. Under this lesson's schema, every receipt must have an outbox event.

**Never conclude correctness solely because duplicate count == 0**: if the system dropped **every** message, the ledger would have zero duplicates too. Tests must simultaneously verify expected effect counts, point totals, valid payloads, and SLA latency.

## 16. Fault-Injection Matrix to Run in CI

```mermaid
flowchart TD
    A["Create payment command"] --> B["DB receipt + outbox"]
    B --> C{"Inject failure?"}
    C -->|Before commit| R["Rollback → 0 receipts / 0 outbox"]
    C -->|After commit| D["Outbox stays NEW"]
    D --> E["Relay publish"]
    E --> F{"Publish outcome"}
    F -->|NACK / return / timeout| G["Keep retryable, not SENT"]
    F -->|ACK + routed| H["Mark SENT"]
    G --> E
    H --> I["Consumer: inbox + ledger"]
    I --> J{"Inject after DB commit?"}
    J -->|Yes| K["No ACK / redelivery"]
    K --> I
    J -->|No| L["ACK"]
    L --> M["Verify: exactly 1 business effect"]
```

| Test ID | Fault Point | Mandatory Assertion |
| --- | --- | --- |
| TX-01 | After receipt insert, before outbox insert | Both receipt and outbox roll back |
| TX-02 | After outbox insert, before commit | Both roll back |
| TX-03 | Two producer commands with same `paymentId` | One receipt and one outbox row |
| PUB-01 | Broker down before publish | Outbox stays retryable; zero lost events |
| PUB-02 | Confirm ACK, yet routing returns message | Never mark `SENT` |
| PUB-03 | Confirm arrived, `markSent` fails | Republishes same `eventId`; consumer applies once |
| PUB-04 | Two relays claim concurrently | No double claim while lease active |
| PUB-05 | Stale relay marks with old claim token | Updates 0 rows; does not overwrite newer claim |
| CON-01 | Ledger insert fails after inbox insert | Both inbox and ledger roll back |
| CON-02 | Two deliveries with same `eventId` | One ledger row |
| CON-03 | Two different `eventId`s, same `paymentId` | One ledger row |
| CON-04 | Consumer DB commits, listener fails before ACK | Redelivery; ledger never doubles |
| CON-05 | Two concurrent consumers, same `paymentId` | Unique constraint enforces atomic effect |
| CON-06 | Two distinct `paymentId`s for same customer | Two valid effects; no over-deduplication |
| EXT-01 | External API commits then times out | Retry with same idempotency key; one provider effect |
| ERR-01 | Invalid payload | Reject/DLQ; zero side effects |
| REC-01 | Broker restarts mid-pipeline | After recovery, accurate outcome and zero lost events |

Partition these tests into a fast suite (DB + messaging integration) and a slower chaos suite (restarts/connection drops). For faults requiring nanosecond-exact timing, **hooks placed right at boundaries** verify decision logic deterministically; chaos tests add confidence in network/connection recovery.

## 17. Avoiding Flaky Tests and "False Greens"

**Using `Thread.sleep` to conclude no duplicate occurred.** Waiting 1 second and seeing one row does not prove a retry didn't happen at second 2. Await delivery attempts, queue drain, or explicit latches/test hooks.

**Putting `@Transactional` on end-to-end tests.** Test rollback leaves the outbox uncommitted; the relay thread never sees the row, making the test diverge from production.

**Mocking only `RabbitTemplate` in publisher confirm tests.** Mocks cannot verify broker ACKs, mandatory returns, or routing. Use a real broker in at least one integration test.

**Substituting H2 for PostgreSQL in `SKIP LOCKED` and unique-race tests.** DB semantics differ; use PostgreSQL Testcontainers for transaction/concurrency tests.

**Purging queues while listeners are still consuming.** Causes erratic failures and cross-test leaks. Use unique `eventId`/`paymentId` values, isolate tests, or stop listeners before purging.

**Letting the scheduler run automatically during fault-injection tests.** The relay may claim the row before the test arms its hook. Use manual polling in deterministic suites and a separate suite for real auto-scheduling.

**Sharing the same database/schema across parallel tests.** Two tests can delete or claim each other's outbox rows; isolate schemas or disable conflicting parallelism. JUnit/Testcontainers extensions do not automatically fit every parallel lifecycle.

**Ignoring publisher returns.** Confirm ACK on an unroutable message produces a false green if you only check `isAck()`.

**Counting HTTP attempts instead of business effects.** On post-commit timeouts, HTTP calls repeat; the goal is one provider-side effect via an idempotency key.

**Assuming DB–RabbitMQ atomicity from `channelTransacted=true`.** Spring AMQP transaction synchronization is best-effort; tests must still cover the split-failure window and durable outbox.

**Generating a new `eventId` on each relay retry.** Consumer `eventId` deduplication breaks. Tests must assert a constant outbox `eventId`, even as per-attempt correlation IDs change.

**Catching exceptions and returning normally in listeners.** An `AUTO` container can ACK even if the DB didn't commit; tests must inject errors to verify exceptions aren't swallowed.

## 18. Pre-Acceptance System Checklist

1. Are **business invariants** defined via row counts, point/money totals, and unique keys?
2. Do `payment_receipts` and `outbox_event` commit/roll back in the **same DB transaction**?
3. Does repeating a command with the same `paymentId` avoid extra events? Are conflicting payloads with the same key caught?
4. Does the outbox relay use **atomic claims, leases, and claim tokens** to run safely across multiple instances?
5. On publisher **timeout or lost confirm**, does the row remain retryable with its `eventId` unchanged?
6. When the broker ACKs yet the message is **unroutable**, does the relay refuse to mark `SENT`?
7. Does the consumer enforce an appropriate **business key** and database unique constraint?
8. Do the inbox marker and side effect commit/roll back together? Is failure after inserting the marker tested?
9. Are both **DB committed before ACK** and **two concurrent consumers** tested?
10. Do external non-DB effects use target idempotency keys or reconciliation?
11. Are retries/DLQ, poison messages, and broker recovery tested without causing requeue storms?
12. Do end-to-end tests run against a **real broker + real database**, with isolated data and no `@Transactional` test rollback masking bugs?
13. Are **completion, duplicates, outbox age, confirms/returns, redeliveries, and DLQs** all observed?
14. Is the suite re-run under parallel load and simulated broker outages in CI/pre-production?

**Conclusion:** With Spring AMQP, reliable testing does not stop at verifying `RabbitTemplate` sent and `@RabbitListener` ran. **Prove atomic DB transactions per service, durable outbox intent, proper broker confirm/return handling, and idempotent consumers preserving a single business effect across all redeliveries and retries.** Combining unit tests, PostgreSQL/RabbitMQ Testcontainers, fault injection, Awaitility, and invariant checks uncovers bugs that surface only during the worst moments in asynchronous systems.

## References

- [Spring AMQP — Transactions](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): `channelTransacted`, `RabbitTransactionManager`, best-effort one-phase commit, and XA limits.
- [Spring AMQP — Testing Support](https://docs.spring.io/spring-amqp/reference/testing.html): `spring-rabbit-test`, `@RabbitListenerTest`, `RabbitListenerTestHarness`, `TestRabbitTemplate`, and broker testing.
- [Spring AMQP — Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): `CorrelationData.getFuture()`, `getReturned()`, `mandatory`, and return-before-confirm ordering.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AcknowledgeMode.AUTO`, requeue/retry, and container behavior.
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html): fatal errors, reject without requeue, and DLQ coordination.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection` and `@DynamicPropertySource`.
- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): RabbitMQ module dependency and test containers.
- [Testcontainers for Java — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): real PostgreSQL for SQL/transaction tests.
- [Testcontainers for Java — JUnit 5 Integration](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`, `@Container`, and lifecycle.
- [RabbitMQ — Publisher Confirms](https://www.rabbitmq.com/docs/confirms): publisher ACK/NACK, consumer acknowledgements, disconnects, and redelivery.
