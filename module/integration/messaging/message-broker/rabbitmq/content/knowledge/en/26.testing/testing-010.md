# Testing Deduplication with Inbox, Outbox, and Real Databases

In a RabbitMQ system, a message can reach a consumer **more than once** even if the producer intended to send it only once. For example, `billing-service` recorded a payment in PostgreSQL, yet the connection dropped before RabbitMQ received `basic.ack`. The broker can redeliver the same message; if the consumer simply runs `UPDATE balance = balance + amount`, the account is credited twice.

One solution is a **transactional inbox**: persist the processed `eventId` inside the **exact same database transaction** as the business update. If the business operation also needs to emit a new event, add a **transactional outbox**: persist the outbound event in that same transaction, and have a relay send it to RabbitMQ. However, an outbox **does not completely eliminate duplicates**: the relay can publish successfully yet die before marking the row as published.

This lesson belongs to the **Testing** chapter of the RabbitMQ module. The goal is not merely to learn both patterns, but to **prove via tests on real PostgreSQL and real RabbitMQ** that duplicates, concurrency, rollbacks, and crash windows are handled properly. Examples use Java 17+, Spring JDBC/`TransactionTemplate`, JUnit 5, Testcontainers, and RabbitMQ Java Client AMQP 0-9-1. Other Spring Boot versions may differ in imports, but transaction boundaries and delivery acknowledgement principles remain unchanged.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish `messageId`/`eventId`, broker redelivery, and a business operation requiring idempotency.
- Design an **inbox** table with a unique constraint on `consumer_name` and `event_id`.
- Place **marking processed + business mutation + creating outbox event** inside **one PostgreSQL transaction**.
- Explain why database commit and RabbitMQ ACK are **not an automatic distributed transaction**.
- Write tests for sequential duplicates, concurrent duplicates, rollbacks, and consumer crashes between commit and ACK.
- Prove outbox relay **at-least-once** behavior, including crashes after publish but before updating `published_at`.
- Write integration tests with `PostgreSQLContainer`, `RabbitMQContainer`, manual ACKs, and assertions on real data.
- Select safe metrics, health checks, and inbox/outbox retention/cleanup strategies.

## 2. Three Duplicate Sources to Simulate

```mermaid
flowchart LR
    P["Producer"] -->|"publish eventId=E1"| MQ[("RabbitMQ queue")]
    MQ -->|"delivery #1"| C["Consumer"]
    C -->|"DB transaction COMMIT"| DB[("PostgreSQL")]
    C -. "connection lost before ACK" .-> MQ
    MQ -->|"redelivery #2<br/>same eventId=E1"| C
    DB --> IN["Inbox unique key<br/>consumer_name + E1"]
    IN -->|"already processed"| NO["Do not re-apply<br/>business side effect"]
```

| Duplicate source | Real-world scenario | What tests must catch |
| --- | --- | --- |
| **Broker redelivery** | Consumer commits DB then loses network before ACK; or consumer crashes with unacked delivery | Two handler invocations with the same `eventId` produce only one business update |
| **Producer retry** | Publisher misses confirm even though broker persisted the message and resends the same event | Two physical messages sharing a logical ID do not cause two effects |
| **Outbox relay retry** | Relay publishes then crashes before updating `published_at` | Downstream consumer remains idempotent when receiving two copies with the same outbox event ID |

**At-least-once** is the standard delivery guarantee when combining message persistence, publisher confirms, and consumer acknowledgements: connection loss can lead to resends. Even if a producer never retries, consumers can still observe duplicates via redelivery.

**The idempotency key must stay stable** when resending the same event. Never generate a new UUID on each retry. Typically an `eventId` lives in the body and is copied into `MessageProperties.messageId` for traceability. RabbitMQ's `redelivered` flag is insufficient to catch every duplicate, because **two independent publishes** need not carry the redelivery flag.

## 3. What Problems Do Inbox and Outbox Solve?

### 3.1. Transactional Inbox: Preventing Duplicate Business Effects

Consumer receives message `E1`, starts a PostgreSQL transaction, and attempts to insert into `processed_messages`. If the insert succeeds, the consumer executes the business update. If the unique key already exists, it knows this logical event was already processed and **does not re-execute** the operation.

```mermaid
flowchart TD
    R["RabbitMQ delivery<br/>eventId=E1"] --> T["BEGIN DB transaction"]
    T --> I{"INSERT inbox<br/>ON CONFLICT DO NOTHING"}
    I -->|"Already exists"| DUP["Verify fingerprint<br/>do not credit again"]
    I -->|"Inserted"| UP["UPDATE merchant_totals"]
    UP --> O["INSERT outbox_events"]
    O --> COMMIT["COMMIT DB"]
    DUP --> COMMIT
    COMMIT --> ACK["ACK RabbitMQ after commit"]
    UP -. "error" .-> RB["ROLLBACK all"]
    O -. "error" .-> RB
    RB --> NA["NACK/retry per policy"]
```

Never split this into two transactions like `INSERT inbox; COMMIT` followed by `UPDATE balance`: if the process dies between the two steps, the inbox row says "processed" while funds were never credited. Both the **deduplication key and the business mutation** must commit or roll back **together**.

### 3.2. Transactional Outbox: Avoiding Dual-Write Between DB and Broker

A consumer may need to record business state and emit `billing.credited`. The naive approach is:

```text
UPDATE merchant_totals  -> COMMIT DB  -> publish RabbitMQ
```

If it crashes after commit but before publish, business state changed while the event was never sent. If it publishes before DB commit, the broker can receive an event even if the DB transaction rolls back. The **outbox** saves publish intent into PostgreSQL in the same transaction as the business update:

```text
BEGIN
  INSERT inbox
  UPDATE merchant_totals
  INSERT outbox_events
COMMIT

Later: relay reads outbox -> publishes -> receives publisher confirm -> marks sent
```

Thus **the business update and outbox event are atomic within one database**. However, **publishing to RabbitMQ and updating `published_at`** still span two independent resources: if the relay dies after confirm yet before marking sent, it will send again; this is behavior to test, not a bug eliminated simply by adding an outbox.

| Guarantee | Inbox | Outbox |
| --- | --- | --- |
| Prevents duplicate business updates for one event ID | **Yes**, with unique constraint + transaction | No, by itself does not stop another consumer from double-processing |
| Never drops event-emit intent on business commit | No, without an outbox record | **Yes**, when inserted in the same DB transaction |
| Broker never delivers duplicate messages | No | **No** |
| Handles rollbacks safely | Yes, when inbox and business share a transaction | Yes, when outbox and business share a transaction |
| Exactly-once end-to-end across services | **Not guaranteed alone** | **Not guaranteed alone** |

## 4. Designing a PostgreSQL Schema with Real Constraints

Let us use sample tables for recording received amounts. `merchant_totals` stores integer amounts in minor currency units; `processed_messages` records processed markers; `outbox_events` stores pending outbound events.

```sql
CREATE TABLE merchant_totals (
    merchant_id      text PRIMARY KEY,
    received_minor   bigint NOT NULL DEFAULT 0,
    CONSTRAINT received_nonnegative CHECK (received_minor >= 0)
);

CREATE TABLE processed_messages (
    consumer_name  text NOT NULL,
    event_id       uuid NOT NULL,
    payload_sha256 text NOT NULL,
    processed_at   timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE TABLE outbox_events (
    event_id       uuid PRIMARY KEY,
    aggregate_id   text NOT NULL,
    event_type     text NOT NULL,
    payload        jsonb NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    published_at   timestamptz NULL
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (created_at, event_id)
    WHERE published_at IS NULL;
```

**Why is the inbox key `(consumer_name, event_id)`?** The same event may need processing by multiple independent services/handlers. `billing` and `fraud-detector` can each process the event once per their own responsibility. If a system has only one handler, a single `event_id` key can suffice; including the consumer name makes deduplication scope explicit.

**Why store `payload_sha256`?** If a producer accidentally reuses the same `eventId` for **different content**, relying only on the unique constraint would silently skip a genuinely new business operation. Compute a fingerprint over a **stable/canonical** representation of the logical event and compare against the stored fingerprint. Do not hash raw JSON with differing whitespace/key order if the contract treats JSON as semantically equivalent.

For financial flows, besides the inbox key, include a business unique constraint like `UNIQUE (payment_id)` if the domain requires it. The inbox blocks reprocessing *the same message ID*; the business key prevents two different event IDs from recording *the same payment*.

### Using `ON CONFLICT DO NOTHING` Properly

```sql
INSERT INTO processed_messages (consumer_name, event_id, payload_sha256)
VALUES ('billing', :event_id, :payload_sha256)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

- If affected rows = **1**: this is the first processing attempt for that key (within this transaction).
- If affected rows = **0**: that event ID was already claimed/processed; check the stored fingerprint and skip.
- If the first transaction **rolls back**: the inbox row also rolls back; a subsequent attempt is allowed to process again.
- Two concurrent transactions inserting the same key are serialized consistently by PostgreSQL's unique index; one waits for the other and only one wins the right to commit that key.

Never implement deduplication as a separate `SELECT EXISTS` followed by `INSERT` without a unique index: two threads can both read "not present" and both execute business updates.

## 5. Java Implementation: One Transaction for Inbox, Business, and Outbox

The example uses Spring JDBC `JdbcTemplate`, `TransactionTemplate`, and PostgreSQL to highlight transaction boundaries. In Spring Boot you have `spring-boot-starter-jdbc`, a `DataSource`, and a configured `PlatformTransactionManager`; the JUnit Testcontainers suite below constructs these directly.

**`IdempotentBillingService.java`**

```java
package example.billing;

import java.util.Objects;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

public final class IdempotentBillingService {
    private final JdbcTemplate db;
    private final TransactionTemplate tx;

    public IdempotentBillingService(JdbcTemplate db, TransactionTemplate tx) {
        this.db = db;
        this.tx = tx;
    }

    public static final class EventIdCollisionException
            extends RuntimeException {
        public EventIdCollisionException() {
            super("eventId reused with different payload");
        }
    }

    // payloadHash is the SHA-256 of the event canonicalized by the caller.
    // Called with already-validated data.
    public boolean process(
            UUID eventId, String payloadHash, long amountMinor) {

        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(payloadHash, "payloadHash");
        if (amountMinor <= 0) {
            throw new IllegalArgumentException("amountMinor must be > 0");
        }

        return Boolean.TRUE.equals(tx.execute(status -> {
            int claimed = db.update(
                """
                INSERT INTO processed_messages
                    (consumer_name, event_id, payload_sha256)
                VALUES ('billing', ?, ?)
                ON CONFLICT (consumer_name, event_id) DO NOTHING
                """, eventId, payloadHash);

            if (claimed == 0) {
                String savedHash = db.queryForObject(
                    """
                    SELECT payload_sha256 FROM processed_messages
                    WHERE consumer_name='billing' AND event_id=?
                    """,
                    String.class, eventId);

                if (!payloadHash.equals(savedHash)) {
                    throw new EventIdCollisionException();
                }
                return false; // Legitimate duplicate: DO NOT credit again.
            }

            int changed = db.update(
                """
                UPDATE merchant_totals
                   SET received_minor = received_minor + ?
                 WHERE merchant_id = 'merchant-1'
                """, amountMinor);
            if (changed != 1) {
                throw new IllegalStateException("Merchant not found");
            }

            UUID outgoingEventId = UUID.randomUUID();
            String payload = String.format(
                "{\"eventId\":\"%s\",\"amountMinor\":%d}",
                outgoingEventId, amountMinor);

            db.update(
                """
                INSERT INTO outbox_events
                    (event_id, aggregate_id, event_type, payload)
                VALUES (?, 'merchant-1', 'billing.credited.v1', ?::jsonb)
                """, outgoingEventId, payload);
            return true;
        }));
    }
}
```

The method returns `true` when applying business logic the first time, and `false` when the same `eventId`/fingerprint already exists. If updating the balance or inserting the outbox fails, `TransactionTemplate` rolls back **the inbox insert as well**; subsequent messages can still retry. If two copies arrive concurrently with the same ID, the unique constraint ensures only one transaction executes the update.

The example hardcodes `merchant-1` to focus on deduplication semantics; in a real service, merchant ID, amount, and event type come from **validated and properly authenticated payloads**. Never take `amountMinor` directly from an untrusted message and credit funds; validate contracts, signatures/authorization, business invariants, and currency before writing. If supporting multiple currencies, define currency and scale explicitly.

In the example, `outgoingEventId` is generated **only when the inbox claim succeeds** and within the transaction. If the handler receives the same old message again, no extra outbox event is created. If the transaction rolls back, the generated ID was never committed to the DB; the next processing attempt may generate a different ID, which is fine because no outbox row was persisted previously.

## 6. Why Use Real PostgreSQL Instead of Mock Repositories?

Mocking `JdbcTemplate` or using an in-memory `Set<UUID>` can prove code called a dedupe method, yet cannot prove:

- Does the PostgreSQL unique index actually block two transactions from inserting the same key?
- Does a transaction rollback remove both the inbox record and the business update?
- Does `ON CONFLICT DO NOTHING` return the affected-row count assumed by the application?
- How do two concurrent connections to the same database handle simultaneous duplicates?
- Do JSONB, `uuid`, `timestamptz`, and Spring transaction/JDBC driver interactions work properly?

**Testcontainers** launches a real PostgreSQL instance inside a container for JUnit tests. This is a database-level integration test, not a substitute for RabbitMQ tests; both kinds of tests are required.

### 6.1. Test Components

With Spring Boot 3.x/JUnit 5 you can use:

- `spring-jdbc` and `spring-tx` (usually pulled via `spring-boot-starter-jdbc`).
- PostgreSQL JDBC driver `org.postgresql:postgresql`.
- JUnit Jupiter with `org.testcontainers:junit-jupiter`.
- Testcontainers' PostgreSQL module. In Testcontainers 1.x, the common artifact is `org.testcontainers:postgresql`; in 2.x it may be `org.testcontainers:testcontainers-postgresql`. Use the BOM and API matching your running version without mixing versions.
- A Docker/Podman container runtime ready on CI machines.

In this guide, SQL statements run **against real PostgreSQL**, not H2. H2 can differ from PostgreSQL in `ON CONFLICT`, JSONB, isolation/locking, and transaction error handling.

## 7. JUnit 5 + `PostgreSQLContainer`: Testing Deduplication and Rollback

To keep the example self-contained, the test below creates the schema from section 4 in `@BeforeEach` and truncates tables before each test. In real projects, use Flyway/Liquibase to run **real production migrations** against the container so test-only SQL schemas do not drift from production.

**`InboxOutboxPostgresIT.java`**

```java
package example.billing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class InboxOutboxPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:17-alpine")
                    .withDatabaseName("billing_it");

    private JdbcTemplate jdbc;
    private IdempotentBillingService service;

    @BeforeEach
    void setup() {
        DriverManagerDataSource ds = new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());
        ds.setDriverClassName("org.postgresql.Driver");

        jdbc = new JdbcTemplate(ds);
        TransactionTemplate tx = new TransactionTemplate(
                new DataSourceTransactionManager(ds));
        service = new IdempotentBillingService(jdbc, tx);

        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS merchant_totals (
                merchant_id text PRIMARY KEY,
                received_minor bigint NOT NULL DEFAULT 0
                    CHECK (received_minor >= 0)
            )
            """);
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS processed_messages (
                consumer_name text NOT NULL,
                event_id uuid NOT NULL,
                payload_sha256 text NOT NULL,
                processed_at timestamptz NOT NULL DEFAULT now(),
                PRIMARY KEY (consumer_name, event_id)
            )
            """);
        jdbc.execute("""
            CREATE TABLE IF NOT EXISTS outbox_events (
                event_id uuid PRIMARY KEY,
                aggregate_id text NOT NULL,
                event_type text NOT NULL,
                payload jsonb NOT NULL,
                created_at timestamptz NOT NULL DEFAULT now(),
                published_at timestamptz
            )
            """);

        jdbc.execute("""
            TRUNCATE TABLE processed_messages,
                           outbox_events, merchant_totals
            """);
        jdbc.update("""
            INSERT INTO merchant_totals (merchant_id, received_minor)
            VALUES ('merchant-1', 0)
            """);
    }

    private long count(String table) {
        // Called only with fixed table names in test, never external input.
        return jdbc.queryForObject(
                "SELECT count(*) FROM " + table, Long.class);
    }

    private long received() {
        return jdbc.queryForObject(
                "SELECT received_minor FROM merchant_totals " +
                "WHERE merchant_id='merchant-1'", Long.class);
    }

    @Test
    void duplicateDeliveryUpdatesBusinessOnce() {
        UUID id = UUID.randomUUID();
        assertTrue(service.process(id, "sha256-A", 1_250));
        assertFalse(service.process(id, "sha256-A", 1_250));

        assertEquals(1_250L, received());
        assertEquals(1, count("processed_messages"));
        assertEquals(1, count("outbox_events"));
    }

    @Test
    void sameEventIdWithDifferentPayloadIsNotSilentlyIgnored() {
        UUID id = UUID.randomUUID();
        assertTrue(service.process(id, "sha256-A", 500));

        assertThrows(
                IdempotentBillingService.EventIdCollisionException.class,
                () -> service.process(id, "sha256-B", 700));

        assertEquals(500L, received());
        assertEquals(1, count("processed_messages"));
        assertEquals(1, count("outbox_events"));
    }

    @Test
    void rollbackRemovesInboxClaimAndOutbox() {
        UUID id = UUID.randomUUID();
        jdbc.update("DELETE FROM merchant_totals " +
                    "WHERE merchant_id='merchant-1'");

        assertThrows(IllegalStateException.class,
                () -> service.process(id, "sha256-A", 700));

        assertEquals(0, count("processed_messages"));
        assertEquals(0, count("outbox_events"));

        jdbc.update("""
            INSERT INTO merchant_totals (merchant_id, received_minor)
            VALUES ('merchant-1', 0)
            """);
        assertTrue(service.process(id, "sha256-A", 700));
        assertEquals(700L, received());
        assertEquals(1, count("processed_messages"));
        assertEquals(1, count("outbox_events"));
    }

    @Test
    void concurrentDuplicatesStillUpdateOnce() throws Exception {
        UUID id = UUID.randomUUID();
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> a = pool.submit(() -> {
                start.await();
                return service.process(id, "sha256-A", 900);
            });
            Future<Boolean> b = pool.submit(() -> {
                start.await();
                return service.process(id, "sha256-A", 900);
            });
            start.countDown();

            boolean first = a.get(15, TimeUnit.SECONDS);
            boolean second = b.get(15, TimeUnit.SECONDS);
            assertTrue(first ^ second, "Exactly one claim must win");
        } finally {
            start.countDown();
            pool.shutdownNow();
        }

        assertEquals(900L, received());
        assertEquals(1, count("processed_messages"));
        assertEquals(1, count("outbox_events"));
    }
}
```

**Mandatory interpretation of results:**

| Test | What is proved | Suspect if failing |
| --- | --- | --- |
| `duplicateDeliveryUpdatesBusinessOnce` | Calling the same logical message twice creates **one** update and **one** outbox row | Missing unique key, update outside transaction |
| `sameEventIdWithDifferentPayload...` | Reused ID with different data must be caught | Not verifying canonical fingerprint |
| `rollbackRemovesInboxClaimAndOutbox` | DB error rolls back both inbox/outbox; valid retry works | Committed too early, split transactions |
| `concurrentDuplicatesStillUpdateOnce` | Two racing transactions still execute only once | Using `SELECT` before `INSERT` without unique constraint |

Initializing `DataSource` and running a container like this is strictly for tests. In production, use a connection pool (such as HikariCP) and a transaction manager configured by Spring Boot. Concurrency tests using a driver creating individual connections remain useful because they execute on real PostgreSQL rather than mock data.

Strings `sha256-A` and `sha256-B` in the test are **simulated fingerprint values** to exercise branches. In real applications, compute SHA-256 from the canonicalized event per the contract and check consistency across `eventId`, payload, and business keys.

### 7.1. Do Not Wrap Rollback Tests in a Shared JUnit Transaction

If a test framework wraps **the entire test** in a transaction and rolls it back at the end (such as putting `@Transactional` on the test method), you can accidentally mask the service's actual commit boundaries. Let `IdempotentBillingService`'s transaction commit independently, and query persisted data from another connection. For the test above, do **not** place `@Transactional` on test methods.

### 7.2. Good Assertions Go Beyond Counting Inbox Rows

Tests must also verify:

- The total monetary/business amount was actually recorded **once**.
- The inbox count is **one** per consumer+event key.
- The corresponding outbox row count is **one**.
- Rollback cases leave no **phantom inbox markers**.
- Reused event IDs with differing payloads are caught.
- Concurrency cases do **not** depend on thread execution order to pass.

If you assert only `inbox count = 1`, a bug could still credit money twice outside the transaction. If you assert only the balance, a bug could still create two outbox events causing downstream duplicates.

## 8. How Does RabbitMQ ACK Come **After Commit**?

In a Java Client consumer, you can use `autoAck=false`. The handler calls `basicAck` **only after the PostgreSQL processing method returns normally** (including previously recorded duplicates).

```java
// channel receives deliveries from RabbitMQ; handler runs on the same flow
// and service.process(...) commits DB before returning.
channel.basicConsume("billing.inbox", false, (consumerTag, delivery) -> {
    long tag = delivery.getEnvelope().getDeliveryTag();
    try {
        // Production example: parse/validate JSON, canonical hash, and ID.
        UUID eventId = parseAndValidateEventId(
                delivery.getProperties().getMessageId());
        String payloadHash = canonicalSha256(delivery.getBody());
        long amountMinor = parseAndValidateAmount(delivery.getBody());

        // Full DB transaction; true = first processing,
        // false = duplicate with same ID/payload already completed.
        service.process(eventId, payloadHash, amountMinor);
    } catch (MalformedContractException |
             IdempotentBillingService.EventIdCollisionException permanent) {
        // Permanent error: do not requeue infinitely.
        channel.basicReject(tag, false); // DLX if queue is configured.
        return;
    } catch (Exception transientFailure) {
        // Illustrative: need retry limits, backoff/DLQ.
        channel.basicNack(tag, false, true);
        return;
    }
    // Place ack OUTSIDE catch: ack failure due to channel/network does
    // not mean DB failed; do not attempt nack on the same tag after ack error.
    channel.basicAck(tag, false);
}, consumerTag -> { });
```

`canonicalSha256`, `parseAndValidateEventId`, `parseAndValidateAmount`, and `MalformedContractException` are **application-defined functions/types**, not built-in RabbitMQ Java Client APIs. The example highlights commit/ack ordering; to run, add a JSON codec, canonical hashing, source authentication, and a retry policy. An `EventIdCollisionException` must trigger alerts/quarantine to investigate duplicate IDs carrying differing payloads.

**Thread-safety note:** An AMQP `Channel` should not be used concurrently by arbitrary publisher/consumer threads. This illustration stays on the delivery channel; callbacks should avoid long blocking under load and bound `basicQos`. In Spring AMQP, you can use `@RabbitListener` with `AcknowledgeMode.AUTO`: the container ACKs after the handler method succeeds, which **differs** from raw Java Client `autoAck=true`.

The `basicNack(tag, false, true)` branch only illustrates transient failures: production must bound attempt counts, apply backoff, or use retry queues/DLQs; otherwise a permanent database error could requeue endlessly. If **`basicAck` itself** fails because the channel/network closed, do not follow up with `basicNack` on the same delivery tag; let connection-loss detection/redelivery and the inbox handle it.

### Four Critical Consumer Failure Windows

| When failure occurs | PostgreSQL state | RabbitMQ state | Required outcome |
| --- | --- | --- | --- |
| Before `BEGIN` | Unchanged | Delivery unacked | May redeliver and process for the first time |
| After inbox insert, **before commit** | Transaction rolls back on connection loss | Unacked | Redelivered, allowed to claim |
| **After DB commit, before broker ACK** | Inbox, business, outbox all durable | May redeliver | Dedupe prevents duplicate updates/outbox rows |
| After broker receives ACK | DB committed | Broker considers delivery handled | No redelivery needed; if producer sends another copy, still deduped |

**There is no shared atomic transaction** between PostgreSQL `COMMIT` and RabbitMQ `basicAck` in this design. That is not a flaw when designed for safe redelivery. Never call `basicAck` **before committing**, because a subsequent DB rollback after ACK means the broker deleted the message and work can be lost.

## 9. Outbox Relay: Publish First, Then Mark Sent

The relay reads `outbox_events` with `published_at IS NULL`, publishes to RabbitMQ, checks publisher confirm/routing, and only then updates `published_at`.

```mermaid
sequenceDiagram
    participant DB as PostgreSQL outbox
    participant Relay as Outbox relay
    participant MQ as RabbitMQ
    participant Down as Downstream consumer
    Relay->>DB: SELECT rows WHERE published_at IS NULL
    DB-->>Relay: eventId=O1
    Relay->>MQ: Publish O1, persistent
    MQ-->>Relay: Publisher confirm
    MQ->>Down: Delivery O1
    Note over Relay: Crash before UPDATE published_at
    Relay->>DB: Restart and re-read O1
    DB-->>Relay: O1 still pending
    Relay->>MQ: Publish O1 again
    MQ->>Down: Delivery O1 again
    Note over Down: Inbox keyed by O1 blocks duplicate effect
    Relay->>DB: UPDATE published_at for O1
```

**Non-negotiable insight:** `published_at IS NOT NULL` only means the relay **recorded** one successful publish. When confirm arrives yet the DB update fails, the exact same outbox event ID can reach the target queue **twice**. The outbox producer must preserve the same `eventId` across every publish attempt of an outbox row; downstream services must also maintain their own inbox/idempotency.

### 9.1. Minimal Relay Code for Experiments

To inject controlled failures cleanly, abstract publishing behind a `ConfirmedPublisher` interface. Contract of the interface: **return normally only if the publish is confirmed per application requirements** (publisher confirm, and handling unroutable cases when routing is mandatory).

**`OutboxRelay.java`**

```java
package example.billing;

import java.util.List;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;

public final class OutboxRelay {

    public record OutboxRow(
            UUID eventId, String eventType, String payloadJson) {}

    @FunctionalInterface
    public interface ConfirmedPublisher {
        void publish(OutboxRow event) throws Exception;
    }

    private final JdbcTemplate db;
    private final ConfirmedPublisher publisher;

    public OutboxRelay(JdbcTemplate db, ConfirmedPublisher publisher) {
        this.db = db;
        this.publisher = publisher;
    }

    // Lab version: run only ONE relay instance at a time.
    public void drainOnce() throws Exception {
        List<OutboxRow> pending = db.query(
            """
            SELECT event_id, event_type, payload::text AS payload_json
              FROM outbox_events
             WHERE published_at IS NULL
             ORDER BY created_at, event_id
             LIMIT 20
            """,
            (rs, rowNum) -> new OutboxRow(
                rs.getObject("event_id", UUID.class),
                rs.getString("event_type"),
                rs.getString("payload_json")));

        for (OutboxRow event : pending) {
            // May fail or yield uncertain result on network failure.
            // If unsure whether published, DO NOT mark sent.
            publisher.publish(event);

            // If killed before or during UPDATE, next relay pass resends.
            db.update(
                """
                UPDATE outbox_events
                   SET published_at = now()
                 WHERE event_id = ? AND published_at IS NULL
                """, event.eventId());
        }
    }
}
```

**Intentional limitation:** The relay code above is suitable only for **a single test worker**, lacking claims/leases and unsafe if multiple relay instances select the same pending rows concurrently. In production, use **lease/owner claiming**, or `SELECT ... FOR UPDATE SKIP LOCKED` inside a carefully designed transaction, or CDC (change data capture). Holding a row lock across a slow network call can increase contention and hurt throughput; **even with DB locks, publisher confirm and DB update do not become one atomic transaction**.

If ordering matters, `ORDER BY created_at` also **does not guarantee** commit order across transactions or across aggregates with multiple relay workers. Design per-aggregate sequences, partitioning rules, and dedicated concurrency tests.

### 9.2. Testing the Crash Window After Broker Acceptance

The experiment below uses **real PostgreSQL** from `InboxOutboxPostgresIT` in section 7, mocking only the publish path to inject an error at **the exact moment**. The goal is to prove the database leaves the event pending when an error occurs before `UPDATE published_at`.

Add this method and matching imports to the test class:

```java
@Test
void crashAfterBrokerAcceptsBeforeMarkSentMustAllowReplay()
        throws Exception {
    UUID requestId = UUID.randomUUID();
    service.process(requestId, "sha256-request", 100);
    assertEquals(1, count("outbox_events"));

    java.util.List<UUID> observed = new java.util.ArrayList<>();
    java.util.concurrent.atomic.AtomicBoolean failOnce =
            new java.util.concurrent.atomic.AtomicBoolean(true);

    OutboxRelay relay = new OutboxRelay(jdbc, event -> {
        observed.add(event.eventId());
        if (failOnce.getAndSet(false)) {
            // Simulate broker accepted message but relay died/missed
            // confirm before it could UPDATE published_at.
            throw new java.io.IOException("simulated crash after accept");
        }
    });

    assertThrows(java.io.IOException.class, relay::drainOnce);

    Long pendingAfterCrash = jdbc.queryForObject(
            "SELECT count(*) FROM outbox_events " +
            "WHERE published_at IS NULL", Long.class);
    assertEquals(1L, pendingAfterCrash);

    relay.drainOnce();
    assertEquals(2, observed.size());
    assertEquals(observed.get(0), observed.get(1),
            "Replay must preserve the same outbox event ID");

    Long pendingAfterReplay = jdbc.queryForObject(
            "SELECT count(*) FROM outbox_events " +
            "WHERE published_at IS NULL", Long.class);
    assertEquals(0L, pendingAfterReplay);

    assertEquals(100L, received());
    assertEquals(1, count("processed_messages"));
    assertEquals(1, count("outbox_events"));
}
```

This test **does not prove real RabbitMQ received two copies**: `observed` represents two publish attempts by the relay; we intentionally simulated the first attempt being accepted before returning an error. To verify physical deliveries and downstream deduplication, a real RabbitMQ test is needed as in the next section.

### 9.3. Testing When Publisher Fails Before Reaching Broker

Add a case where `ConfirmedPublisher.publish` throws **before the broker receives the message**. Then:

1. Business state committed and the outbox event exists.
2. `published_at` remains `NULL`.
3. The next relay cycle retries and marks sent upon success.
4. Never treat `basicPublish()` returning as sufficient proof of broker persistence; require publisher confirms and routing checks where needed.

A RabbitMQ Java Client publisher can enable `channel.confirmSelect()` and wait for `waitForConfirmsOrDie(...)`; if publishing with `mandatory=true`, also handle `basic.return`, because unroutable messages can still receive publisher confirms. Never mark outbox `published_at` based solely on confirm when the contract requires the message to reach a specific queue.

## 10. Integration Test with `RabbitMQContainer` and `PostgreSQLContainer`

So far, PostgreSQL tests proved database constraints. Now we must prove **two independent physical messages actually traverse RabbitMQ** and the consumer still writes business state once.

The example below extends `InboxOutboxPostgresIT` from section 7. With **Testcontainers 1.x**, import `org.testcontainers.containers.RabbitMQContainer` and `DockerImageName`, and add a RabbitMQ container:

```java
@Container
static final org.testcontainers.containers.RabbitMQContainer rabbit =
        new org.testcontainers.containers.RabbitMQContainer(
            org.testcontainers.utility.DockerImageName.parse(
                "rabbitmq:4-management"));
```

Then add this method to the same class (reusing the PostgreSQL setup from section 7):

```java
@Test
void twoRealRabbitMessagesWithSameIdHaveOneDbEffect()
        throws Exception {
    String queue = "it.billing." + UUID.randomUUID();
    UUID eventId = UUID.randomUUID();
    byte[] body = "{\"amountMinor\":800}".getBytes(
            java.nio.charset.StandardCharsets.UTF_8);

    com.rabbitmq.client.ConnectionFactory cf =
            new com.rabbitmq.client.ConnectionFactory();
    cf.setHost(rabbit.getHost());
    cf.setPort(rabbit.getAmqpPort());
    cf.setUsername(rabbit.getAdminUsername());
    cf.setPassword(rabbit.getAdminPassword());

    try (com.rabbitmq.client.Connection connection = cf.newConnection();
         com.rabbitmq.client.Channel channel = connection.createChannel()) {

        // Ephemeral queue used strictly in this test.
        channel.queueDeclare(queue, false, false, true, null);
        channel.confirmSelect();

        var props = new com.rabbitmq.client.AMQP.BasicProperties.Builder()
                .messageId(eventId.toString())
                .contentType("application/json")
                .build();

        // Two physical messages, same logical eventId.
        channel.basicPublish("", queue, props, body);
        channel.basicPublish("", queue, props, body);
        channel.waitForConfirmsOrDie(5_000);

        for (int i = 0; i < 2; i++) {
            com.rabbitmq.client.GetResponse delivery =
                    channel.basicGet(queue, false);
            assertNotNull(delivery, "Expected physical RabbitMQ delivery");

            UUID id = UUID.fromString(
                    delivery.getProps().getMessageId());
            service.process(id, "sha256-canonical-event", 800);
            channel.basicAck(
                    delivery.getEnvelope().getDeliveryTag(), false);
        }
    }

    assertEquals(800L, received());
    assertEquals(1, count("processed_messages"));
    assertEquals(1, count("outbox_events"));
}
```

**Test limitation:** `basicGet(...)` fetches messages from the queue and ACKs manually; it does not run a Spring `@RabbitListener`. Complete Spring Boot verification still needs a real listener container, `MessageConverter`, validation, retry, and DLX/DLQ on bad messages.

The example uses an ephemeral queue for test isolation. To test **durability, broker restarts, publisher confirms, and quorum queues**, create durable/quorum queues, publish persistent messages, and run dedicated broker-restart tests. Never treat results on a non-durable queue as proof messages survive a broker restart.

### 10.1. Testing Real Redelivery: Commit Then Close Channel Before ACK

The two physical messages above are producer duplicates. Another experiment tests **broker redelivery**:

1. Publish **one** message with `eventId=E1` to a test queue with manual acknowledgement.
2. `basicGet(queue, false)` to receive the delivery; call `service.process(E1, ...)` and verify PostgreSQL committed.
3. **Close the channel/connection without sending `basicAck`** to simulate crashing in the **DB committed, broker unacked** window.
4. Open a new connection/channel, poll the queue with a bounded wait; the message may be redelivered (typically with `envelope.isRedeliver()=true`).
5. Call `service.process(E1, ...)` again; verify it returns `false`, funds are credited only once, and only one outbox row exists. Finally ACK the new delivery **on the new channel**.

Never reuse a delivery tag from an old channel. RabbitMQ numbers delivery tags **per channel**; ACKing on another channel can raise `PRECONDITION_FAILED`. When testing asynchronously, wait with a timeout rather than fixed `Thread.sleep`.

### 10.2. Testcontainers 1.x and 2.x Do Not Share Import Paths

Java examples in sections 7 and 10 intentionally use **Testcontainers 1.x** imports:

```text
org.testcontainers.containers.PostgreSQLContainer
org.testcontainers.containers.RabbitMQContainer
```

In **Testcontainers 2.x**, modules moved to artifacts like `testcontainers-postgresql` and `testcontainers-rabbitmq`, with corresponding recommended API packages:

```text
org.testcontainers.postgresql.PostgreSQLContainer
org.testcontainers.rabbitmq.RabbitMQContainer
```

Do not mix 2.x module dependencies with old API imports just because the IDE offers deprecated shims. Use the Testcontainers BOM matching your Spring Boot version and update code to match the chosen version. In CI, pin specific image tags/digests instead of relying indefinitely on moving tags like `postgres:17-alpine` or `rabbitmq:4-management` shown in illustrations.

## 11. Mandatory Failure Matrix: Crash in the **Exact Right Spot**

Merely calling a handler twice sequentially is not enough to prove deduplication under all conditions. **Failure injection** is needed at boundaries where two systems do not commit atomically.

| Scenario | Failure injection point | Required database state | Required message state |
| --- | --- | --- | --- |
| Consumer fails before transaction | Before `INSERT inbox` | No business/inbox/outbox changes | Broker may redeliver |
| Consumer rolls back inside transaction | After inbox insert, before commit | **0** new inbox/outbox rows, no balance update | Subsequent retry can succeed |
| Consumer commits yet hasn't ACKed | Right after commit, before `basicAck` | **1** update, **1** inbox, **1** outbox | Redelivery; second processing is a business no-op |
| Consumer handles concurrent duplicates | Two workers with same event ID | Only one claim wins, one update | Both deliveries can eventually be ACKed |
| Producer retries after lost confirm | Broker may have kept first copy | Consumer applies effect once for same ID | Two physical messages may exist |
| Relay dies before broker receives publish | After reading outbox, before publish | Outbox stays pending | Next pass must send |
| Relay dies after broker accepts, before marking | After confirm, before `published_at` | Outbox stays pending | Next pass resends **same outbox event ID** |
| Relay marks sent successfully | After confirmed publish + DB update | `published_at IS NOT NULL` | No need to resend barring other faults |
| DLQ replays old message | After fixing root cause, replay from DLQ | Processed if unclaimed; no-op if already processed | Audit trail and bounded replay count |
| Same event ID with different payload | New input carrying same ID | **Must not** credit or silently ignore | Report contract/idempotency-key collision |

### Installing Testable Failure Hooks

Instead of `Thread.sleep(...)` trying to induce races, place a seam in code:

```java
@FunctionalInterface
interface AfterCommitBeforeAckHook {
    void run();
}

// In tests, the hook intentionally throws or closes the Rabbit channel
// after service.process(...) has committed.
// Production uses a no-op hook or keeps this seam out of production code.
```

For the outbox relay, the `ConfirmedPublisher` interface in section 9 is already a seam: tests can deterministically simulate **accept then lose confirm** or **immediate publish failure**. If running separate Java processes, you can kill a worker after an explicit latch/sync point and restart it; that is stronger crash-recovery testing, though it requires CI support for process control.

**Never rely solely on random failures for assertions.** Waiting 100 ms and killing a process sometimes hits before commit and sometimes after commit; tests pass/fail erratically without proving the exact window. In integration tests, prefer hooks/latches and assert real state at every checkpoint.

## 12. Distinguishing Database, Broker, and End-to-End Tests

To prevent a false sense of security, clarify what each test level proves:

| Test level | Real / simulated | Proves | Does not prove |
| --- | --- | --- | --- |
| Unit handler | Mock DB, mock broker | Service call logic, duplicate branch | Real unique index/transactions/locking |
| PostgreSQL Testcontainers | **Real PostgreSQL**, fake broker | Inbox constraint, rollback, concurrent claims, outbox atomicity | RabbitMQ routing, ACK, redelivery |
| Relay failure injection | Real DB, fake publisher | Pending outbox/mark-after-publish, same ID across replay | How many physical copies broker actually received |
| RabbitMQ + PostgreSQL containers | **Both real systems** | Two physical deliveries, ACK, DB idempotency | If using only `basicGet`, does not prove `@RabbitListener` |
| Spring Boot full-context test | Real listener container and DB/broker | Converters, listeners, transactions, ACK, retry, DLX | Exact boundary crash without hooks |
| Fault injection/process restart | Broker, DB, app, and restarts | Behavior across process crashes, dropped connections, replays | Does not guarantee every production fault path |

For end-to-end Spring Boot testing, add a real `@RabbitListener` with `AcknowledgeMode.AUTO` calling `IdempotentBillingService`, and use `CountDownLatch`/Awaitility to wait for two deliveries. Assert the database has one business update and one outbox record, rather than just counting listener invocations.

**Never wrap the test method in `@Transactional`** and rely on end-of-test rollback to infer that listener commits occurred. Tests must observe **committed** data from a separate connection, because broker ACKs depend on processing actually completing.

## 13. Mistakes That Make Tests Green While Production Breaks

### 13.1. Using Only In-Memory Caches for Deduplication

`ConcurrentHashMap.newKeySet()` or a Redis cache with TTL reduces duplicates temporarily, yet if the JVM restarts, cache entries expire, or multiple replicas keep separate state, the same event can be reprocessed. For critical business mutations, a database unique constraint **inside the same transaction as the side effect** usually offers clearer guarantees.

If using Redis for locking/dedup, you must still analyze failures between Redis writes and database commits; two systems do not become atomic merely because operations are fast.

### 13.2. `SELECT` Then `UPDATE` Without a Unique Constraint

`SELECT processed_messages WHERE event_id=...` followed by a business update is a check-then-act pattern. Two consumers can both see the event as unprocessed. Use a **unique index with transactional insert** or equivalent concurrency control; multi-threaded tests will prove the design.

### 13.3. Writing to the Inbox After Committing Business State

If you update balances and commit, then insert into the inbox afterward, crashing between those two steps creates a duplicate hole. The right design is an **atomic transaction containing both**, not merely reordering SQL statements across separate commits.

### 13.4. ACKing Too Early

If the broker receives ACK before PostgreSQL commits, a subsequent DB rollback means the broker deleted an unprocessed message. With raw RabbitMQ Java Client `autoAck=true`, the broker treats the message as handled upon delivery; hence the examples use `autoAck=false` and ACK after commit.

Spring AMQP `AcknowledgeMode.AUTO` **differs** from raw client `autoAck=true`: the container ACKs after the listener succeeds, per container configuration. For failures involving configured transactions, verify specific rollback/error-handler behavior.

### 13.5. Confusing `eventId` and `paymentId`

Two events with different IDs can represent the same payment due to a producer bug or a user clicking pay twice. An inbox protects only **one logical event ID**. Financial workflows also need unique constraints/idempotency keys per **business operation** and payment-state checks; one event ID alone is not enough for every case.

### 13.6. Looking Only at Publisher Confirms Without Checking Routing

RabbitMQ can confirm a publish that routed to no queue. For critical events, use `mandatory=true` and a return callback, or an appropriate alternate exchange; the relay marks sent only when the publish is **accepted by the broker and routed per contract**. If confirm is lost, keep the outbox pending and accept potential republishing.

### 13.7. Pruning the Inbox Too Early

If `processed_messages` is purged after 24 hours while a DLQ holds a month-old message, replaying the old message can apply business effects a second time. Inbox retention policies must account for:

- Maximum time a message can remain/retry in queues and DLQs.
- Support window for replays, incident recovery, and reconciliation.
- Durable business keys/unique constraints strong enough to block reprocessing beyond the retention window.

Do not prune the inbox on a short schedule just to save space without verifying these constraints.

### 13.8. Ignoring Outbox Ordering Under Parallel Relays

With multiple outbox relays and `SKIP LOCKED`, events for the same aggregate may publish **out of desired order**. If business rules require event v2 after v1, use per-aggregate sequence numbers, partitioning/serialization mechanisms, and concurrency tests. A row creation timestamp alone does not guarantee commit order or end-to-end delivery order.

## 14. System Observability and CI Testing

A healthy inbox/outbox system observes **both safely handled duplicates and stuck events**.

| Signal | Source | Meaning |
| --- | --- | --- |
| `inbox_duplicate_total` | Consumer app metric | Rate of duplicate deliveries |
| `inbox_collision_total` | Consumer | Event ID reused with different payload |
| `outbox_pending_count` | PostgreSQL query | Events waiting to publish |
| `outbox_oldest_pending_age_seconds` | PostgreSQL query | Relay/outbox lag |
| `outbox_publish_retry_total` | Relay | Publish retry count |
| `rabbitmq_messages_unacked` | RabbitMQ | Deliveries in flight, awaiting ACK |
| `rabbitmq_queue_messages_ready` | RabbitMQ | Backlog waiting for consumers |
| `dlq_messages_ready` | RabbitMQ | Failed messages needing inspection/replay |
| `consumer_business_applied_total` | Consumer/DB audit | Number of side effects actually committed |

Names ending in `_total` or `_seconds` are **suggested custom metric names** unless exported identically by a specific monitoring adapter; do not assume every name is a built-in RabbitMQ or Spring metric.

### Outbox Diagnostic SQL

```sql
-- Records waiting to be published:
SELECT count(*) AS pending_outbox
FROM outbox_events
WHERE published_at IS NULL;

-- Age of oldest unpublished record:
SELECT now() - min(created_at) AS oldest_pending_age
FROM outbox_events
WHERE published_at IS NULL;

-- Inbox statistics per consumer:
SELECT consumer_name, count(*) AS total_processed
FROM processed_messages
GROUP BY consumer_name;
```

These queries support monitoring. Inbox `count(*)` **does not show duplicate counts** since each ID has one row; add a metric in the `claimed == 0` branch to count duplicate deliveries.

### CI Strategy

1. Run fast unit tests for validation, fingerprinting, and event ID mapping on every pull request.
2. Run PostgreSQL Testcontainers with production migrations, testing sequential duplicates, concurrent duplicates, rollbacks, and outbox row atomicity.
3. Run RabbitMQ + PostgreSQL Testcontainers, testing two physical messages, manual acknowledgements, redelivery via closed channels, and publisher confirms.
4. Run fault injection around DB commit, ACK, publish confirm, and `published_at` using bounded latches/hooks.
5. Re-run cases across **multiple consumer/relay instances** if production scales out.
6. Verify DLQ replay/retention and schema compatibility before deploying new versions.

**Reproducibility:** use isolated test queues/vhosts, unique IDs per test, clean PostgreSQL schemas, pinned image versions, bounded timeouts instead of fixed sleeps, and zero reliance on local developer brokers/DBs. Never include production passwords in logs/test fixtures.

## 15. Guided Hands-On Exercises

### A. Prove the Transactional Inbox

1. Start `PostgreSQLContainer` and create the three tables with PKs and constraints as in section 4.
2. Run `duplicateDeliveryUpdatesBusinessOnce`; assert balance increases once and both inbox/outbox have one row.
3. Drop the unique constraint **in a separate test schema** and re-run concurrency; observe the risk of two transactions both winning.
4. Restore the constraint and run `concurrentDuplicatesStillUpdateOnce` repeatedly with distinct event IDs to measure stability.
5. Run `rollbackRemovesInboxClaimAndOutbox`, then fix DB data and reprocess the same event ID to prove rollbacks do not permanently lock out messages.

### B. Prove Failures at the DB Commit → Broker ACK Boundary

1. Publish a message to test RabbitMQ with manual acknowledgement.
2. Process and commit PostgreSQL; do not ACK yet.
3. Close the channel/connection, open a new connection, and wait for redelivery with a deadline.
4. Invoke the same service with the old event ID; confirm it reports duplicate/business no-op; ACK on the new channel.
5. Verify balance, inbox, and outbox still contain only one entry. Repeat across multiple workers to verify order independence.

### C. Prove Outbox Does Not Guarantee Publish-Once

1. Create an outbox row by calling `service.process(...)`.
2. Run `OutboxRelay` with a fake publisher; on the first call, record the event ID and throw an error **after simulating broker acceptance**.
3. Verify `published_at IS NULL`. Re-run the relay and confirm the exact same event ID is republished.
4. Use real RabbitMQ to deliver both copies to a downstream test queue.
5. Give the downstream service its own inbox and verify one side effect despite receiving two deliveries.

### D. Distinguish Permanent and Transient Failures

1. Send a message with the same `eventId` yet a different payload/fingerprint: verify it is not silently ignored.
2. Send malformed JSON: converter/validation must reject or DLQ per policy without infinite retries.
3. Simulate temporary database unavailability: transaction rolls back, RabbitMQ is not ACKed early, and processing succeeds after recovery.
4. Simulate an unroutable outbox event: the relay must not mark sent merely because a publisher confirm arrived.
5. Replay an event from the DLQ **after an inbox row already exists**: remains a no-op; verify appropriate retention.

**Pass criteria:** You have evidence from real PostgreSQL that **business updates, inbox, and outbox are atomic**, evidence from RabbitMQ that duplicates/redeliveries really happen, and tests covering the **outbox published yet not marked sent** window.

## 16. Self-Check Questions

1. Why isn't `delivery.getEnvelope().isRedeliver()` sufficient to detect all duplicates?
2. If the same `eventId` arrives twice, why can't you rely solely on an in-memory `HashSet`?
3. Why must the inbox insert and balance update sit inside the same transaction?
4. If PostgreSQL rolls back after inserting into the inbox, what must the next redelivery do?
5. How does PostgreSQL's unique index protect two concurrent consumers?
6. Why is `SELECT EXISTS` followed by `UPDATE` unsafe with multiple consumers?
7. Why must the outbox insert share the transaction with the business update?
8. What happens if the relay publishes successfully yet dies before `UPDATE published_at`?
9. Why must the relay preserve the **same outbox event ID** across retries?
10. Does a publisher confirm guarantee the message reached the right business queue?
11. Why don't DB commit and broker ACK automatically form an atomic transaction?
12. After DB commit and before ACK, how will a duplicate be handled?
13. Can a test using only fake repositories verify PostgreSQL transaction isolation/locking?
14. Does a `basicGet` test on `RabbitMQContainer` prove `@RabbitListener` works?
15. Why must the inbox key include `consumer_name` rather than only `eventId`?
16. If the same payment has two different event IDs, is the inbox enough to prevent double-charging?
17. When is it safe to purge `processed_messages`?
18. If a relay uses `SKIP LOCKED` with multiple workers, what ordering issue still needs checking?

## References

- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): manual ACKs, redelivery after channel/connection loss, publisher confirms, and independence of both mechanisms.
- [RabbitMQ — Publishers](https://www.rabbitmq.com/docs/publishers): publish confirmations, unroutable possibilities, and safe publisher design.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AUTO`, `MANUAL`, prefetch, and listener container mechanics.
- [Spring AMQP — Transaction Support](https://docs.spring.io/spring-amqp/reference/amqp/transactions.html): transaction management, coordinating external transaction managers, and limits of AMQP transactions.
- [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html): `TransactionTemplate` and transaction rollbacks.
- [Testcontainers — PostgreSQL Module](https://java.testcontainers.org/modules/databases/postgres/): using real PostgreSQL in JUnit integration tests.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): using isolated RabbitMQ brokers in integration tests.
- [Testcontainers — JUnit Jupiter](https://java.testcontainers.org/test_framework_integration/junit_5/): `@Testcontainers`/`@Container` container lifecycle.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): upserts and resolving unique constraint conflicts.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html): locking mechanics and interactions between concurrent transactions.
- [AWS Prescriptive Guidance — Transactional Outbox Pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html): dual-write problem, relays, and duplicates.

**Takeaway:** An **inbox** prevents the same event from applying duplicate side effects; an **outbox** ensures event-emit intent commits atomically with business state, though relays can still publish duplicates. Both patterns are trustworthy only when proved against **real PostgreSQL, real RabbitMQ, unique constraints, transaction rollbacks, concurrent consumers, and failure injection at commit/ack/publish boundaries**. Design and test for **at-least-once + idempotent effects**, never assuming the broker or outbox yields end-to-end exactly-once.
