# Implementing an Idempotent Consumer with an Inbox or Unique Key

An application consuming events via `@RabbitListener` typically processes a record and updates a database. However, the exact same event can arrive **multiple times**: the producer retries after missing a publisher confirm, the broker redelivers after the consumer loses its connection before ACK, or an operator replays from a dead-letter queue (DLQ). If the consumer credits money, deducts inventory, or creates an order on every delivery, a single network blip can cause **duplicate business side effects**.

An **idempotent consumer** is designed to re-process **the same logical event** without applying **the same business effect** multiple times. An effective PostgreSQL technique uses an **inbox / processed-events table**, placing a unique constraint on `(consumer_name, event_id)` and recording the marker **in the same transaction as the business update**. Once the database holds the marker, redeliveries verify the event, skip the already-applied effect, and ACK normally.

This comprehensive lab belongs to the **SPRING_AMQP** module, combining `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms, ACK/NACK, retries, DLQs, JDBC transactions, and Testcontainers. Beyond the inbox pattern, it also presents the **business-table unique key approach** when no separate inbox table is needed.

> **Example Code Scope:** Java 17+, Spring Boot **3.5.x**, Spring AMQP **3.2.x**, RabbitMQ AMQP **0-9-1**, and PostgreSQL 16, with Testcontainers **1.21.x** for integration tests. In Boot 4.x, the RabbitMQ starter and Testcontainers packages change; do not mix dependency branches. This content is an implementation guide; writing this Markdown file does not imply the snippets were compiled/executed in a project environment.

## 1. Objectives and Completion Criteria

After this lesson, you can:

1. Distinguish **delivery**, **event**, **business effect**, and **ACK**, explaining why standard RabbitMQ provides *at-least-once processing opportunities* rather than guaranteeing exactly-once business effects.
2. Design a **stable event ID** across retries, redeliveries, republishes, and replays; understand when `messageId` or `redelivered` is insufficient for deduplication.
3. Create a `consumer_inbox` table with a `(consumer_name, event_id)` unique constraint and payload fingerprint to detect ID reuse for different payloads.
4. Execute `INSERT ... ON CONFLICT DO NOTHING` and update business state **within the same PostgreSQL transaction**.
5. Configure listener `AcknowledgeMode.AUTO` to ACK **after the transactional service returns normally**, never ACKing before commit.
6. Write complete producer, exchange–queue–binding, listener, and DLQ code with Spring AMQP.
7. Test **sequential duplicates**, **concurrent duplicates**, **rollbacks**, and **same `eventId` with differing payloads**.
8. Compare the dedicated inbox with a unique key on a business table; recognize limits with external HTTP/payment APIs or publishing a downstream event.
9. Add retries, a parking lot, an outbox, and observability without breaking idempotency.
10. Build an operational checklist for safe retention and replay.

### Lab Acceptance Criteria

Suppose an order starts with a recorded payment amount of 0, and payment event E-100 arrives with `amountMinor=125000`:

| Scenario | Message Deliveries | Correct Business Outcome |
| --- | --- | --- |
| Single event, first time | 1 | Recorded total **125000**, events applied **1**. |
| Producer publishes E-100 twice | 2 | Still **125000**, events applied **1**. |
| Consumer COMMITs then loses ACK | 2 or more | Still **125000**. |
| Two consumers receive two copies of E-100 concurrently | Concurrent | Only **one** transaction applies the effect. |
| E-100 resent with a different amount | Multiple | **Do not** apply the mismatched event; alert/quarantine as conflict. |
| First delivery causes DB transaction rollback | 1 or more | No "processed" marker left from failed attempt; valid retry can apply. |

**Do not aim for "the listener is invoked only once".** Aim for **"even if the listener runs multiple times, the committed business effect appears at most once per event ID"**.

## 2. Why Messages Are Redelivered Even After Successful Processing

In AMQP 0-9-1, the broker manages **deliveries** while the database manages **business transactions**. There is no built-in distributed XA transaction guaranteeing both always commit at the exact same moment.

```mermaid
sequenceDiagram
    participant P as Producer
    participant B as RabbitMQ
    participant L as @RabbitListener
    participant DB as PostgreSQL
    P->>B: Publish eventId=E-100
    B->>L: Delivery #1 (E-100)
    L->>DB: INSERT inbox + UPDATE order
    DB-->>L: COMMIT succeeded
    Note over L,B: Connection drops before ACK reaches broker
    B-->>L: Delivery #2 (E-100)
    L->>DB: INSERT ... ON CONFLICT DO NOTHING
    DB-->>L: Row already exists → DUPLICATE
    L->>B: ACK delivery #2
```

Common causes:

- **Lost publisher confirm:** the broker accepted the message, the producer missed the confirm, and the producer resent the same event.
- **Lost ACK:** the consumer committed the database, then the connection dropped before the broker received ACK.
- **Consumer crash:** unacked messages are automatically requeued by the broker once it detects the closed connection/channel.
- **Broker/connection recovery:** unsettled deliveries can reappear.
- **Operator replay:** a message in the DLQ is replayed to recover from an earlier incident.
- **Two pipelines sending the same event:** an outbox dispatcher may republish when `SENT` state was not yet persisted.
- **Upstream duplicates:** an HTTP transaction is retried or a webhook fires multiple times.

### Which IDs Cannot Replace Event ID?

| Value | Role | Suitable as Inbox Key? |
| --- | --- | --- |
| Stable **`eventId`** in payload/envelope issued by producer | Identifies **logical event** | **Yes**, combined with consumer identity. |
| AMQP `messageId` | Publisher-set metadata; may be missing or changed on republish | Use only if the producer contract guarantees it equals the stable event ID. |
| AMQP `deliveryTag` | Identifies a delivery on one specific channel | **No**, changes on redelivery and across channels. |
| AMQP `redelivered` | Hint that the broker previously delivered this message | **No**; `false` does not prove the producer didn't publish a copy. |
| Trace ID / span ID | Follows a request across services | **No**; one trace spans multiple events, and one event can span traces. |
| `orderId` | Identifies the aggregate/order | Insufficient if one order has **multiple distinct payments**. |
| Publisher confirm correlation ID | Tracks one publish attempt | **No**; publish retries usually create new correlation IDs. |

**Lab convention:** every event carries a `UUID eventId` unchanged when republishing the same event. `orderId` identifies the business record, not message identity.

## 3. Two Common Idempotency Strategies

### 3.1 Strategy A — Dedicated Inbox Table

The inbox records **which events a consumer has applied**, while domain tables hold business state:

```text
consumer_inbox
  PK (consumer_name, event_id)
  payload_sha256
  processed_at

payment_orders
  PK order_id
  currency
  applied_amount_minor
  payment_events_applied
```

Inside a single DB transaction:

1. Try to **claim the event** via `INSERT inbox ... ON CONFLICT DO NOTHING`.
2. If insert succeeds (1 row), execute the business update.
3. If conflict (0 rows), verify fingerprint then return `DUPLICATE`.
4. COMMIT both inbox marker and business effect, or roll back both.

This fits well when one consumer updates multiple tables **in the same database** or coordinates multiple side effects atomically.

### 3.2 Strategy B — Unique Key Directly on the Business Table

When the business action naturally inserts a row with a **natural unique key**:

```sql
CREATE TABLE payment_credits (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

When an event simply inserts one credit row, you can `INSERT ... ON CONFLICT DO NOTHING` straight into `payment_credits`. No second inbox table is required **if** that unique constraint protects every related effect.

If you also update `payment_orders.applied_amount_minor`, keep **credit insert + order update in the same transaction** so the order is never updated twice when the credit insert conflicts.

| Criterion | Dedicated Inbox | Unique Key on Business Table |
| --- | --- | --- |
| Processing marker | Separated from domain | The domain row itself is the marker |
| Best fit | Multi-table/domain effects, independent consumers | Single business record with a clear natural key |
| Key | `(consumer_name, event_id)` | Typically `event_id`, `external_transaction_id`, or unique business key |
| Tables to manage | Adds an inbox table | Can avoid adding extra tables |
| Observability/retention | Controlled per consumer | Tied to domain record retention |
| Adding new consumers | Each consumer gets its own namespace | Must check if a domain row is shared |
| Risk | Marker saved in wrong transaction → lost processing | Wrong unique key → drops valid events |
| With external API side effects | Insufficient; needs outbox/target idempotency | Also insufficient |

**The main lab uses Inbox Strategy A**, then practices Strategy B separately.

## 4. Invariants Matter More Than APIs

Name the logical consumer `payment-ledger:v1`. Invariant:

> For each `(consumer_name, event_id)` pair, **at most one business effect is COMMITTED**; if the event was already recorded, equivalent deliveries simply ACK/no-op. If the same ID arrives with changed content, it must not be treated as a valid duplicate.

This requires:

- **A database-enforced unique constraint**, not merely a `SELECT` check beforehand.
- Inbox insert and business updates **inside the same transaction**.
- **Transaction rollback** whenever any required business update fails.
- Returning success / ACK **after the transactional service commits**.
- A stable consumer identity across replicas/restarts; never embed hostnames or random instance IDs into `consumer_name`.
- A stable event ID across publish retries/replays; never generate a new ID on the listener.
- Mismatched content under the same ID classified as an **identity collision**, never silently skipped.

```mermaid
flowchart TD
    M["Delivery eventId=E"] --> VAL["Validate payload + eventId"]
    VAL --> TX["BEGIN DB TRANSACTION"]
    TX --> INS["INSERT inbox ON CONFLICT DO NOTHING"]
    INS --> DEC{"Inserted row?"}
    DEC -- "Yes (1)" --> BIZ["Apply business update"]
    BIZ --> COMMIT["COMMIT marker + effect"]
    COMMIT --> ACK["Listener returns → AUTO ACK"]
    DEC -- "No (0)" --> HASH{"Fingerprint matches?"}
    HASH -- "Yes" --> DUP["DUPLICATE / no-op"]
    DUP --> ACK
    HASH -- "No" --> FAIL["Identity conflict → quarantine"]
    FAIL --> ROLLBACK["Rollback / reject without requeue"]
```

**Never commit a `PROCESSED` marker in a separate transaction before running business logic.** If the app crashes between the two steps, redeliveries see the marker and skip work that never happened—a classic anti-pattern.

## 5. Illustrative Project Structure

We use Spring Boot 3.5 / Spring AMQP 3.2 with PostgreSQL and RabbitMQ.

```text
src/main/java/com/example/ledger/
  LedgerApplication.java
  LedgerTopology.java
  PaymentSettledEvent.java
  PaymentPublisher.java
  LedgerInboxService.java
  LedgerListener.java
  Sha256.java

src/test/java/com/example/ledger/
  LedgerRabbitIntegrationTest.java

src/test/resources/
  application-test.yml
  schema.sql

build.gradle
```

The code snippets below describe **contents for files in a sample project**. In this lesson workflow, we do not create external Java/SQL files outside Markdown; learners place the code into their practice project.

### 5.1 Gradle Dependencies

```gradle
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-amqp")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.springframework.boot:spring-boot-starter-json")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.boot:spring-boot-testcontainers")
    testImplementation("org.testcontainers:rabbitmq")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.awaitility:awaitility")
}

tasks.named("test") {
    useJUnitPlatform()
}
```

- Spring Boot 3.5 BOM manages compatible versions for Spring AMQP and Testcontainers 1.x.
- `spring-boot-starter-jdbc` auto-configures `JdbcTemplate` and transaction management given a DataSource.
- `spring-boot-starter-json` provides Jackson/`ObjectMapper` for explicit JSON serialization.
- `spring-boot-testcontainers` enables `@ServiceConnection` to inject RabbitMQ and PostgreSQL connection details into the Boot context.
- Do not substitute H2 for PostgreSQL in a lesson testing `ON CONFLICT DO NOTHING` and PostgreSQL unique/concurrency semantics.

**Spring Boot 4.x differences:** the AMQP 0-9-1 starter is renamed `spring-boot-starter-rabbitmq`; Testcontainers 2.x moves `RabbitMQContainer` to `org.testcontainers.rabbitmq.RabbitMQContainer` with artifact `org.testcontainers:testcontainers-rabbitmq`. Do not mix those imports with the 1.x dependencies above.

### 5.2 Spring Boot Application

```java
package com.example.ledger;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class LedgerApplication {
    public static void main(String[] args) {
        SpringApplication.run(LedgerApplication.class, args);
    }
}
```

Place all classes below in package `com.example.ledger` (or subpackages) so component scanning and auto-configuration find them.

## 6. Declaring Exchange, Work Queue, Binding, and DLQ

A durable work queue with a DLX stores terminal failures. This DLQ path **does not auto-retry**; it isolates failures for inspection and controlled replay.

```java
package com.example.ledger;

import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class LedgerTopology {
    public static final String WORK_X = "demo.ledger.events.x";
    public static final String WORK_KEY = "payment.settled";
    public static final String WORK_Q = "demo.ledger.work.q";

    public static final String DLX = "demo.ledger.dead.x";
    public static final String DL_KEY = "payment.failed";
    public static final String DLQ = "demo.ledger.dead.q";

    @Bean
    DirectExchange ledgerWorkExchange() {
        return new DirectExchange(WORK_X);
    }

    @Bean
    DirectExchange ledgerDeadExchange() {
        return new DirectExchange(DLX);
    }

    @Bean
    Queue ledgerWorkQueue() {
        return QueueBuilder.durable(WORK_Q)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DL_KEY)
                .build();
    }

    @Bean
    Queue ledgerDeadQueue() {
        return QueueBuilder.durable(DLQ).build();
    }

    @Bean
    Binding ledgerWorkBinding(
            @Qualifier("ledgerWorkQueue") Queue queue,
            @Qualifier("ledgerWorkExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(WORK_KEY);
    }

    @Bean
    Binding ledgerDeadBinding(
            @Qualifier("ledgerDeadQueue") Queue queue,
            @Qualifier("ledgerDeadExchange") DirectExchange exchange) {
        return BindingBuilder.bind(queue)
                .to(exchange).with(DL_KEY);
    }
}
```

With Spring Boot's default `RabbitAdmin`, `@Bean` queues/exchanges/bindings are declared when connecting to the broker. In production, manage topology via your organization's migrations/IaC/policies. Never redeclare an existing queue with different arguments to "upgrade" in place without a migration plan.

**Distinction:** durable queues and persistent messages help the broker retain references/messages across restarts, yet **do not replace publisher confirms** and definitely do not guarantee single-execution semantics on consumers.

### 6.1 application-test.yml

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        acknowledge-mode: auto
        concurrency: 2
        prefetch: 8
        default-requeue-rejected: false
        retry:
          enabled: false
  sql:
    init:
      mode: always

logging:
  level:
    com.example.ledger: INFO
```

In the core lab, **retry is disabled** so every exception has an easily observable outcome: errors escaping the listener are rejected without requeue and enter the DLQ. Once idempotency tests pass, Section 14 shows how to enable bounded retries for transient failures.

- Spring listener container `AUTO` mode means **ACK when the listener finishes normally**, not AMQP broker no-ack.
- `default-requeue-rejected=false` avoids infinite hot requeue loops for poison messages.
- `concurrency=2` lets two consumers receive **two copies of the same event ID** concurrently; the unique constraint prevents races.
- `prefetch=8` bounds unacked deliveries per consumer; it is not a retry count.
- `spring.sql.init.mode=always` runs `schema.sql` against the **test PostgreSQL container**. In production, use Flyway/Liquibase or proper migrations rather than re-running schema init on every deploy.

**Do not** hardcode RabbitMQ/PostgreSQL hosts in the test config: `@ServiceConnection` injects dynamic host, port, and credentials.

## 7. PostgreSQL Schema: The Unique Constraint Truly Guards the Event

Place the illustrative SQL in `src/test/resources/schema.sql` in your practice project:

```sql
CREATE TABLE payment_orders (
    order_id UUID PRIMARY KEY,
    currency VARCHAR(3) NOT NULL,
    applied_amount_minor BIGINT NOT NULL DEFAULT 0,
    payment_events_applied INTEGER NOT NULL DEFAULT 0,
    CHECK (applied_amount_minor >= 0),
    CHECK (payment_events_applied >= 0)
);

CREATE TABLE consumer_inbox (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),

    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX consumer_inbox_processed_at_idx
    ON consumer_inbox (processed_at);
```

Design notes:

- **`consumer_name`** is the **logical consumer** (e.g., `payment-ledger:v1`), not an instance hostname or thread name; all replicas share this value.
- **`event_id`** is minted once by the producer per logical event. Uniqueness on the **pair** `(consumer_name, event_id)` lets consumer A process the event without skipping it for consumer B.
- **`payload_sha256`** fingerprints the received body so accidental reuse of an event ID for a different payload is caught.
- **`processed_at`** is for operations/retention only; never use it as an idempotency key.
- **`payment_orders.applied_amount_minor`** illustrates a monetary credit effect. Real systems enforce full payment, refund, and currency domain rules.

> Important: if two messages share an event ID yet their JSON bytes differ (e.g., field order or whitespace), a SHA-256 over **raw bytes** will differ even when semantically equivalent. This lesson assumes a **same event → same serialized bytes** contract. Where heterogeneous producer serializers exist, canonicalize serialization or hash normalized business fields.

**The unique constraint must live in the database**, not solely in an in-JVM `HashSet`. Consumers restart, scale to 10 replicas, or process duplicate deliveries simultaneously; in-memory caches neither coordinate across machines nor survive crashes.

## 8. Event Model, Checksum, and Producer

### 8.1 Event Record

In `PaymentSettledEvent.java`:

```java
package com.example.ledger;

import java.util.UUID;

public record PaymentSettledEvent(
        UUID eventId,
        UUID orderId,
        long amountMinor,
        String currency) {
}
```

**Example:** `amountMinor=125000` represents the amount in the smallest unit of the chosen currency. Using an integer avoids floating-point rounding errors; real domains must define minor-unit rules per currency.

### 8.2 SHA-256 Over Bytes

In `Sha256.java`:

```java
package com.example.ledger;

import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class Sha256 {
    private Sha256() {}

    public static String hex(byte[] data) {
        try {
            return HexFormat.of().formatHex(
                    MessageDigest.getInstance("SHA-256").digest(data));
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 unavailable", ex);
        }
    }
}
```

Hashing here is an **integrity check for accidental event ID reuse**, not a producer authentication signature. Against an attacker able to alter both payload and hash, use authentication/authorization, signing, or transport security.

### 8.3 Publisher Keeping `eventId` Stable and Awaiting Confirms

In `PaymentPublisher.java`:

```java
package com.example.ledger;

import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class PaymentPublisher {
    private final RabbitTemplate rabbit;
    private final ObjectMapper mapper;

    public PaymentPublisher(RabbitTemplate rabbit, ObjectMapper mapper) {
        this.rabbit = rabbit;
        this.mapper = mapper;
    }

    public void publish(PaymentSettledEvent event) throws Exception {
        if (event.eventId() == null) {
            throw new IllegalArgumentException("Missing eventId");
        }

        String json = mapper.writeValueAsString(event);
        CorrelationData cd =
                new CorrelationData(UUID.randomUUID().toString());

        rabbit.convertAndSend(
            LedgerTopology.WORK_X,
            LedgerTopology.WORK_KEY,
            json,
            message -> {
                var properties = message.getMessageProperties();
                properties.setMessageId(event.eventId().toString());
                properties.setContentType("text/plain");
                properties.setContentEncoding(
                    StandardCharsets.UTF_8.name());
                properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                return message;
            },
            cd
        );

        var confirm = cd.getFuture().get(10, TimeUnit.SECONDS);

        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Publisher NACK: " + confirm.getReason());
        }
        if (cd.getReturned() != null) {
            throw new IllegalStateException(
                    "Unroutable payment event");
        }
    }
}
```

With the default `SimpleMessageConverter`, publishing a **JSON String** uses AMQP content type `text/plain`; the listener below receives **raw `org.springframework.amqp.core.Message`** and decodes with Jackson explicitly. **JSON in the body does not require AMQP header `application/json`** when both sides share that contract. If using an automatic converter to map JSON directly to DTOs, align converters on both ends.

Correlated confirms + returns + mandatory settings from Section 6 are required for this verification. **Publisher confirm ACK differs from consumer ACK**: confirms mean the broker accepted the publish under its semantics, not that the consumer's database committed.

**Critical:** when `getFuture().get(10s)` times out, the publish outcome is **indeterminate**. The broker may have received it while the confirm was lost. On retry, preserve **the exact same `eventId` and JSON payload** from a durable outbox; the publish attempt's correlation ID may differ. Never generate a new event ID merely because of a timeout.

**Throughput note:** waiting per message simplifies the lab. Production should use async confirms / an outbox dispatcher with bounded in-flight publishes.

## 9. Idempotent Processing Interface with `@Transactional`

We put `@Transactional` on a **dedicated Spring bean** rather than embedding SQL directly inside `@RabbitListener`. This ensures:

- The Spring AOP proxy genuinely intercepts `@Transactional` (avoiding self-invocation traps).
- The DB transaction **commits/rolls back** before control returns to the listener.
- Inbox logic can be unit/integration tested **without a broker**.
- Business boundaries stay cleanly separated from retry/ACK/AMQP routing.

### 9.1 `ProcessingOutcome` and Conflict Exception

In two separate Java files:

```java
package com.example.ledger;

public enum ProcessingOutcome {
    APPLIED,
    DUPLICATE
}
```

```java
package com.example.ledger;

public class EventIdentityConflict extends RuntimeException {
    public EventIdentityConflict(String message) {
        super(message);
    }
}
```

`APPLIED` means **this invocation's** transaction wrote the new effect; `DUPLICATE` means the event was already processed earlier so no effect was repeated. A normal duplicate is **not an exception** and does not belong in the DLQ.

### 9.2 `LedgerInboxService`: Insert First, Effect Second, Same Transaction

In `LedgerInboxService.java`:

```java
package com.example.ledger;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class LedgerInboxService {
    private static final String CONSUMER = "payment-ledger:v1";

    private final JdbcTemplate jdbc;

    public LedgerInboxService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ProcessingOutcome applyOnce(
            PaymentSettledEvent event, String payloadHash) {

        int claimed = jdbc.update(
            """
            INSERT INTO consumer_inbox (
                consumer_name, event_id, payload_sha256
            ) VALUES (?, ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            CONSUMER, event.eventId(), payloadHash
        );

        if (claimed == 0) {
            String oldHash = jdbc.queryForObject(
                """
                SELECT payload_sha256
                FROM consumer_inbox
                WHERE consumer_name = ? AND event_id = ?
                """,
                String.class, CONSUMER, event.eventId()
            );

            if (oldHash == null
                    || !payloadHash.equalsIgnoreCase(oldHash.trim())) {
                throw new EventIdentityConflict(
                    "Same eventId but different payload: "
                    + event.eventId());
            }
            return ProcessingOutcome.DUPLICATE;
        }

        int changed = jdbc.update(
            """
            UPDATE payment_orders
            SET applied_amount_minor = applied_amount_minor + ?,
                payment_events_applied = payment_events_applied + 1
            WHERE order_id = ? AND currency = ?
            """,
            event.amountMinor(), event.orderId(), event.currency()
        );

        if (changed != 1) {
            throw new IllegalStateException(
                    "Order missing or currency mismatch: "
                    + event.orderId());
        }

        return ProcessingOutcome.APPLIED;
        // @Transactional COMMITs as the Spring proxy call returns.
    }
}
```

The **core sequence** is:

```text
BEGIN TRANSACTION
  INSERT inbox marker ON CONFLICT DO NOTHING
  if inserted = 1:
      UPDATE business state
  else:
      validate existing fingerprint; no-op
COMMIT or ROLLBACK all together
```

If `UPDATE payment_orders` fails, the exception **rolls back the new inbox row too**. Future redeliveries remain eligible to apply once the underlying data/condition is fixed.

If the DB crashes after COMMIT yet before RabbitMQ ACK, the inbox row persists and redelivery returns `DUPLICATE`—the business balance is never incremented again.

### 9.3 Why Does This Protect Against Concurrent Consumers?

Two copies with the same `(CONSUMER, eventId)` run in two PostgreSQL transactions:

1. Transaction A attempts to insert the inbox row with the unique key.
2. Transaction B attempts to insert the same key; PostgreSQL's unique index prevents both from committing two rows.
3. If A **COMMITs**, B sees the conflict with `claimed=0` and skips the business update.
4. If A **ROLLs BACK**, B can insert successfully and apply the business update.
5. If a transaction hits a timeout/deadlock, Spring rolls back and bounded retries re-attempt the event.

No Java `synchronized` block or distributed Redis lock is needed to enforce this invariant, provided **all writers of the business effect go through the same database constraint and transaction**.

> PostgreSQL `INSERT ... ON CONFLICT DO NOTHING` may block briefly waiting on a concurrent transaction holding the unique index entry. **Never configure overly tight isolation, lock timeouts, or tiny connection pools** and then mistake a transaction timeout for a successful duplicate. Database errors must roll back and follow your retry policy.

### 9.4 What Is Still Unprotected?

This method only protects effects **inside the PostgreSQL transaction**. If `applyOnce` calls an external payment HTTP API after inserting the marker, the DB transaction **cannot roll back the HTTP call**. If it calls the API before inserting the marker, two concurrent consumers could both call the API. That problem requires **target-accepted idempotency keys, a transactional outbox, or a recoverable workflow state machine**.

## 10. `@RabbitListener`: Parse, Validate, Transaction, ACK

In `LedgerListener.java`:

```java
package com.example.ledger;

import java.io.IOException;
import java.util.Set;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class LedgerListener {
    private static final Logger log =
            LoggerFactory.getLogger(LedgerListener.class);

    private final ObjectMapper mapper;
    private final LedgerInboxService inbox;

    public LedgerListener(
            ObjectMapper mapper,
            LedgerInboxService inbox) {
        this.mapper = mapper;
        this.inbox = inbox;
    }

    @RabbitListener(
        id = "payment-ledger-listener",
        queues = LedgerTopology.WORK_Q)
    public void receive(Message message) {
        PaymentSettledEvent event;

        try {
            event = mapper.readValue(
                message.getBody(), PaymentSettledEvent.class);
            validate(event);
        }
        catch (IOException | IllegalArgumentException ex) {
            throw new AmqpRejectAndDontRequeueException(
                    "Malformed payment event", ex);
        }

        String checksum = Sha256.hex(message.getBody());

        try {
            ProcessingOutcome outcome =
                    inbox.applyOnce(event, checksum);

            log.info("payment event={} outcome={} redelivered={}",
                event.eventId(), outcome,
                message.getMessageProperties().isRedelivered());
        }
        catch (EventIdentityConflict ex) {
            // Same ID with a different payload is not a valid duplicate.
            throw new AmqpRejectAndDontRequeueException(
                    "Event identity collision", ex);
        }
        // AUTO ACK after listener returns normally.
        // inbox.applyOnce transaction has already committed.
    }

    private void validate(PaymentSettledEvent e) {
        if (e == null
                || e.eventId() == null
                || e.orderId() == null
                || e.amountMinor() <= 0
                || e.amountMinor() > 10_000_000_000L
                || e.currency() == null
                || !Set.of("VND", "USD").contains(e.currency())) {
            throw new IllegalArgumentException("Invalid payment payload");
        }
    }
}
```

**Explaining the ACK line:** with `AcknowledgeMode.AUTO`, the Spring AMQP listener container ACKs when the method returns normally. Because `inbox.applyOnce(...)` is a separate `@Transactional` bean, its transaction committed before returning to the listener. If the service throws, the listener exits abnormally and the container rejects/requeues per policy.

Conditions to note:

- On invalid schema or reused ID with a different body, the listener throws `AmqpRejectAndDontRequeueException` → reject without requeue; since the work queue has a DLX, the broker moves it to the DLQ.
- On PostgreSQL failure, `applyOnce` rolls back. Under the test config (`default-requeue-rejected=false`, retry disabled), the message moves to the DLQ; Section 14 adds bounded retries for transient errors.
- When the service returns `DUPLICATE`, the listener **returns normally** so the current delivery is ACKed.
- `isRedelivered()` is strictly for logging/diagnostics, **never for deduplication decisions**.
- **Never use `AcknowledgeMode.NONE` by default**, because the broker treats the delivery as settled before DB commit is known.

**Avoid confusion:** `@Transactional` on the service **does not merge RabbitMQ ACK and PostgreSQL COMMIT into one distributed transaction**. The DB COMMIT → lost ACK window still exists; the inbox neutralizes duplicates across that window.


## 11. Integration Tests: Real RabbitMQ + PostgreSQL with Testcontainers

We must prove **two separate layers**:

- **Transport layer:** two copies of the event actually traverse the exchange and queue, and the listener **is invoked twice**.
- **Database layer:** despite two invocations, only **one** inbox marker and **one** business effect commit.

If a test merely publishes two messages and waits for `applied_amount_minor=125000`, it can **false-pass** as soon as the first copy finishes while the second copy hasn't even been delivered yet. Hence we use Spring AMQP's `RabbitListenerTestHarness` to await **two completed listener invocations** before asserting DB state.

### 11.1 Adding the Test Harness Dependency

In Section 5's `dependencies { ... }` block, add:

```gradle
testImplementation("org.springframework.amqp:spring-rabbit-test")
```

`spring-rabbit-test` provides `@RabbitListenerTest` and `RabbitListenerTestHarness`. They do **not** replace RabbitMQ: here the harness merely records listener calls while messages flow through a **real `RabbitMQContainer`**.

### 11.2 Test Class with Two Containers and `@ServiceConnection`

Place in `src/test/java/com/example/ledger/LedgerRabbitIntegrationTest.java`:

```java
package com.example.ledger;

import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.test.RabbitListenerTest;
import org.springframework.amqp.rabbit.test.RabbitListenerTestHarness;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(classes = LedgerApplication.class)
@ActiveProfiles("test")
@Testcontainers
@Import(LedgerRabbitIntegrationTest.HarnessConfig.class)
class LedgerRabbitIntegrationTest {

    @Container
    @ServiceConnection
    static final RabbitMQContainer rabbit =
        new RabbitMQContainer("rabbitmq:4.1-management");

    @Container
    @ServiceConnection
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @TestConfiguration(proxyBeanMethods = false)
    @RabbitListenerTest(spy = false, capture = true)
    static class HarnessConfig {
        // Replaces annotation processor to capture listener invocations.
    }

    @Autowired PaymentPublisher publisher;
    @Autowired RabbitTemplate rabbitTemplate;
    @Autowired LedgerInboxService inbox;
    @Autowired RabbitListenerTestHarness harness;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper mapper;

    @Test
    void duplicateDeliveriesApplyBusinessEffectOnce() throws Exception {
        UUID orderId = UUID.randomUUID();
        UUID eventId = UUID.randomUUID();

        jdbc.update(
            """
            INSERT INTO payment_orders(order_id, currency)
            VALUES (?, ?)
            """,
            orderId, "VND"
        );

        var event = new PaymentSettledEvent(
                eventId, orderId, 125_000L, "VND");

        // Two identical publishes of the same logical event.
        publisher.publish(event);
        publisher.publish(event);

        // Wait for both listener invocations to finish.
        for (int i = 0; i < 2; i++) {
            var call = harness.getNextInvocationDataFor(
                "payment-ledger-listener", 15, TimeUnit.SECONDS);

            assertThat(call)
                .as("Two actual listener calls must complete")
                .isNotNull();
            assertThat(call.getThrowable()).isNull();

            Message delivered = (Message) call.getArguments()[0];
            var decoded = mapper.readValue(
                delivered.getBody(), PaymentSettledEvent.class);
            assertThat(decoded.eventId()).isEqualTo(eventId);
        }

        Long amount = jdbc.queryForObject(
            """
            SELECT applied_amount_minor
            FROM payment_orders WHERE order_id = ?
            """,
            Long.class, orderId
        );
        Integer appliedCount = jdbc.queryForObject(
            """
            SELECT payment_events_applied
            FROM payment_orders WHERE order_id = ?
            """,
            Integer.class, orderId
        );
        Integer inboxCount = jdbc.queryForObject(
            """
            SELECT count(*)
            FROM consumer_inbox
            WHERE consumer_name = ? AND event_id = ?
            """,
            Integer.class, "payment-ledger:v1", eventId
        );

        assertThat(amount).isEqualTo(125_000L);
        assertThat(appliedCount).isEqualTo(1);
        assertThat(inboxCount).isEqualTo(1);
    }
}
```

**Why can't this false-pass before the second delivery runs?** `getNextInvocationDataFor(...)` blocks until an instrumented method invocation **completes or throws**; looping twice verifies both ran with **the same `eventId`** before querying the database.

Use an isolated queue for the suite and run tests sharing a queue sequentially so one test's message is not captured by another test's harness. When expanding multiple tests sharing one harness, inspect `eventId` in captured invocations and filter out unrelated events.

**Testcontainers lifecycle:** `@Container` on a static field ties the container to one test class. If Spring TestContext caches an `ApplicationContext` across classes after JUnit stops the container, the cached context points at a stopped broker/DB. In larger suites, consider Spring-managed `@Bean @ServiceConnection` containers or explicitly isolate contexts.

**Why not put `@Transactional` on the JUnit test method?** A JUnit test transaction runs on the **JUnit thread**; the listener runs on a separate consumer thread and cannot see uncommitted rows from JUnit's transaction. The `payment_orders` seed row would be **invisible** to the listener, causing confusing failures. The example intentionally omits `@Transactional` on the test method so the `jdbc.update(...)` seed commits before publishing.

### 11.3 Testing Concurrent Duplicates at the Database Layer

The test above verifies messages flowing through the broker. Now **hammer the unique constraint directly** with 8 threads to prove the DB transaction prevents races. Add this test method to the same class:

```java
@Test
void concurrentClaimsAllowExactlyOneBusinessUpdate()
        throws Exception {

    UUID orderId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();
    jdbc.update(
        "INSERT INTO payment_orders(order_id, currency) VALUES (?, ?)",
        orderId, "VND"
    );

    var event = new PaymentSettledEvent(
            eventId, orderId, 77_000L, "VND");
    String fingerprint = Sha256.hex(
            mapper.writeValueAsBytes(event));

    int workers = 8;
    var executor = java.util.concurrent.Executors
            .newFixedThreadPool(workers);
    var start = new java.util.concurrent.CountDownLatch(1);
    var futures = new java.util.ArrayList<
            java.util.concurrent.Future<ProcessingOutcome>>();

    try {
        for (int i = 0; i < workers; i++) {
            futures.add(executor.submit(() -> {
                start.await();
                return inbox.applyOnce(event, fingerprint);
            }));
        }

        start.countDown();

        int applied = 0;
        int duplicate = 0;
        for (var future : futures) {
            ProcessingOutcome outcome =
                future.get(20, TimeUnit.SECONDS);
            if (outcome == ProcessingOutcome.APPLIED) {
                applied++;
            }
            else if (outcome == ProcessingOutcome.DUPLICATE) {
                duplicate++;
            }
        }

        assertThat(applied).isEqualTo(1);
        assertThat(duplicate).isEqualTo(workers - 1);

        Long amount = jdbc.queryForObject(
            """
            SELECT applied_amount_minor
            FROM payment_orders WHERE order_id = ?
            """,
            Long.class, orderId
        );
        Integer count = jdbc.queryForObject(
            """
            SELECT payment_events_applied
            FROM payment_orders WHERE order_id = ?
            """,
            Integer.class, orderId
        );

        assertThat(amount).isEqualTo(77_000L);
        assertThat(count).isEqualTo(1);
    }
    finally {
        executor.shutdownNow();
    }
}
```

**Explanation:** even when all 8 threads attempt to insert the same inbox key at once, PostgreSQL's unique constraint permits only **one** transaction to claim it; the remaining threads hit `ON CONFLICT DO NOTHING` and return `DUPLICATE` once the winning transaction commits.

Under heavy load, the connection pool can throttle concurrent DB operations, so tests also wait on the pool. Size timeouts and Hikari pool limits appropriately for the worker count instead of mistaking pool exhaustion for an inbox bug.

### 11.4 Testing Rollback Leaves No "Phantom" Marker

Add another test method:

```java
@Test
void failedBusinessUpdateRollsBackInboxMarker()
        throws Exception {

    UUID missingOrder = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    var event = new PaymentSettledEvent(
            eventId, missingOrder, 9_000L, "VND");
    String fingerprint = Sha256.hex(
            mapper.writeValueAsBytes(event));

    org.assertj.core.api.Assertions.assertThatThrownBy(
        () -> inbox.applyOnce(event, fingerprint))
        .isInstanceOf(IllegalStateException.class);

    Integer markers = jdbc.queryForObject(
        """
        SELECT count(*) FROM consumer_inbox
        WHERE consumer_name = ? AND event_id = ?
        """,
        Integer.class, "payment-ledger:v1", eventId
    );
    assertThat(markers).isZero();

    // Fix root cause: create order, retry with the same event ID.
    jdbc.update(
        "INSERT INTO payment_orders(order_id, currency) VALUES (?, ?)",
        missingOrder, "VND"
    );

    assertThat(inbox.applyOnce(event, fingerprint))
        .isEqualTo(ProcessingOutcome.APPLIED);

    Long amount = jdbc.queryForObject(
        "SELECT applied_amount_minor FROM payment_orders WHERE order_id = ?",
        Long.class, missingOrder
    );
    assertThat(amount).isEqualTo(9_000L);
}
```

**Verified invariant:** when the business update fails, the new inbox marker **must not commit**. If the marker ran in a separate transaction before the service failed, this test catches the bug when the retry is wrongly skipped.

### 11.5 Testing `eventId` Collision

A buggy producer resending the same ID with a changed amount must be blocked, never falsely "safely skipped":

```java
@Test
void reusedEventIdWithDifferentPayloadIsRejected()
        throws Exception {

    UUID orderId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    jdbc.update(
        "INSERT INTO payment_orders(order_id, currency) VALUES (?, ?)",
        orderId, "VND"
    );

    var original = new PaymentSettledEvent(
            eventId, orderId, 50_000L, "VND");
    var changed = new PaymentSettledEvent(
            eventId, orderId, 900_000L, "VND");

    String h1 = Sha256.hex(mapper.writeValueAsBytes(original));
    String h2 = Sha256.hex(mapper.writeValueAsBytes(changed));

    assertThat(inbox.applyOnce(original, h1))
        .isEqualTo(ProcessingOutcome.APPLIED);

    org.assertj.core.api.Assertions.assertThatThrownBy(
        () -> inbox.applyOnce(changed, h2))
        .isInstanceOf(EventIdentityConflict.class);

    Long amount = jdbc.queryForObject(
        "SELECT applied_amount_minor FROM payment_orders WHERE order_id = ?",
        Long.class, orderId
    );
    assertThat(amount).isEqualTo(50_000L);
}
```

This tests the **service transaction**. By publishing `changed` through the broker after `original` and reading the DLQ, you can also verify `LedgerListener` maps `EventIdentityConflict` to `AmqpRejectAndDontRequeueException`; do that in a test/suite with an isolated DLQ so another consumer does not drain your test message.

### 11.6 Broker-Level Poison Message Test

To verify bad messages are never ACKed as successful:

```java
@Test
void invalidJsonIsDeadLettered() {
    String broken = "{not-valid-json";

    // Publish String body using the injected RabbitTemplate.
    rabbitTemplate.convertAndSend(
        LedgerTopology.WORK_X,
        LedgerTopology.WORK_KEY,
        broken
    );

    Message deadLetter = rabbitTemplate.receive(
        LedgerTopology.DLQ, 10_000);

    assertThat(deadLetter).isNotNull();
    assertThat(new String(
        deadLetter.getBody(),
        java.nio.charset.StandardCharsets.UTF_8))
        .isEqualTo(broken);
}
```

This test uses the `@Autowired RabbitTemplate rabbitTemplate;` field declared in Section 11.2. In suites with multiple failure tests or parallel runs, the DLQ may contain messages from other tests. Use dedicated queues or correlation markers/event IDs rather than assuming the first DLQ message is yours.

**Note:** `receive(queue, timeout)` **consumes the message from the DLQ**. Use it only on test-dedicated DLQs; never pull failed messages out of a production DLQ just to "check if it's there".

## 12. Variant Practice: Using a Unique Key Directly on the Business Table

Not every system needs a separate `consumer_inbox` table. When the business effect is "insert one credit line" carrying a unique event ID, `payment_credits` itself can act as the inbox.

### 12.1 Schema

```sql
CREATE TABLE payment_credits (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency VARCHAR(3) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

In real ledger systems, ledgers commonly use append-only entries. Uniqueness on `event_id` prevents inserting **two credit entries** for the same event. Still, if the same `eventId` arrives with a different amount/currency, **check for conflicts** rather than silently treating it as an identical duplicate.

### 12.2 Service Without a Separate Inbox

```java
package com.example.ledger;

import java.util.Map;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class UniqueBusinessKeyService {
    private final JdbcTemplate jdbc;

    public UniqueBusinessKeyService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public ProcessingOutcome applyOnce(PaymentSettledEvent event) {
        int created = jdbc.update(
            """
            INSERT INTO payment_credits(
                event_id, order_id, amount_minor, currency
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT (event_id) DO NOTHING
            """,
            event.eventId(), event.orderId(),
            event.amountMinor(), event.currency()
        );

        if (created == 0) {
            Map<String, Object> old = jdbc.queryForMap(
                """
                SELECT order_id, amount_minor, currency
                FROM payment_credits
                WHERE event_id = ?
                """,
                event.eventId()
            );

            boolean same =
                event.orderId().equals(old.get("order_id"))
                && ((Number) old.get("amount_minor")).longValue()
                      == event.amountMinor()
                && event.currency().equals(old.get("currency"));

            if (!same) {
                throw new EventIdentityConflict(
                    "Event ID reused with different credit details");
            }

            return ProcessingOutcome.DUPLICATE;
        }

        int changed = jdbc.update(
            """
            UPDATE payment_orders
            SET applied_amount_minor = applied_amount_minor + ?,
                payment_events_applied = payment_events_applied + 1
            WHERE order_id = ? AND currency = ?
            """,
            event.amountMinor(), event.orderId(), event.currency()
        );

        if (changed != 1) {
            throw new IllegalStateException(
                    "Cannot update matching order");
        }

        return ProcessingOutcome.APPLIED;
    }
}
```

**Remember:** `payment_credits` and `payment_orders` must share **the same PostgreSQL transaction**. If the credit insert commits first and the order update fails, redelivery sees the credit already present and skips the missing order update—the exact same bug as committing an inbox row in a separate transaction.

In domain designs where one payment event creates multiple ledger entries (debit/credit), keep **all entries under the same unique business constraint and transaction**; one `payment_credits` row alone does not guard side effects outside the transaction.

### 12.3 When to Choose Which Approach?

Choose a **dedicated inbox** when the consumer handles multiple event types, updates multiple tables, needs per-consumer auditing/retention, or when multiple downstream consumers observe the same event.

Choose a **unique key on the domain table** when the event naturally inserts a single row carrying a stable business ID (e.g., `external_payment_transaction_id`), and that uniqueness is already a domain rule so no extra marker table is necessary.

**Never use `orderId` as the unique key instead of `eventId`** when an order can have multiple transactions: installments, partial captures, refunds, or adjustments. Picking the wrong key will silently drop legitimate events.

## 13. "Deduplication" Patterns That Look Reasonable Yet Fail

### Mistake A — SELECT Then UPDATE, Followed by INSERT

```java
// UNSAFE WHEN TWO CONSUMERS RUN CONCURRENTLY:
if (!repository.existsByEventId(eventId)) {
    addPayment(amount);
    repository.saveProcessed(eventId);
}
```

Both consumers can observe `exists=false` before either writes the marker. Without a unique constraint and enclosing transaction, both apply the effect.

**Fix:** start with an atomic `INSERT ... ON CONFLICT DO NOTHING` backed by a unique key; only the winning transaction applies the business update in that same transaction.

### Mistake B — Commit the Marker First, Then Run Business Logic

```text
Transaction 1: INSERT inbox(E) -> COMMIT
Process crash
Transaction 2: UPDATE payment_orders -> never ran

Redelivery E -> inbox present -> skip -> lost business effect
```

**Fix:** marker and business effect must commit/roll back **in the same transaction** when sharing a database. If long-running work cannot share one transaction, build an explicit state machine and resume logic, never treating a `PROCESSING` marker as `DONE`.

### Mistake C — Write Business Effect First, Marker Later

```text
UPDATE payment_orders -> COMMIT
Crash before INSERT inbox
Redelivery -> no marker -> UPDATE again
```

**Fix:** combine the entire business effect and marker in one transaction or use a domain unique business key.

### Mistake D — ACK Immediately Upon Delivery

```java
// Anti-pattern, do not copy:
channel.basicAck(deliveryTag, false);
doBusinessWorkThatCanFail();
```

If business logic fails after ACK, the broker already deleted the delivery and will not redeliver. With Spring `AUTO` mode and a synchronous transactional service, the container sends ACK only after the method returns normally.

### Mistake E — Using `redelivered=false` to Assume an Event Is New

A producer can publish **two brand-new messages** carrying the same event ID; both deliveries have `redelivered=false`. A publisher retry can also change the AMQP `messageId`. **Only a stable business event ID and a durable constraint** are reliable for idempotency.

### Mistake F — Using Redis `SETNX` as a Pre-DB Marker

```text
Redis SETNX eventId = 1 (succeeded)
Crash / DB update fails
Redelivery => Redis still claims it was processed
=> business effect is lost
```

Redis works as a **speedup cache**, not as a replacement for transactions + unique constraints in the primary effect store. Distributed claims via Redis require leases, fencing tokens, recovery states, and race handling on lock expiry—far more complex than a PostgreSQL unique key.

## 14. Retries, DLQs, and Idempotency Must Work Together

The base lab sets `default-requeue-rejected=false` with retry off for clear observation. Production usually needs **bounded retries** for transient DB/HTTP glitches.

### 14.1 A Bounded Retry Config to Test in Another Profile

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        default-requeue-rejected: false
        retry:
          enabled: true
          max-attempts: 3
          initial-interval: 300ms
          multiplier: 2.0
          max-interval: 2s
```

In Spring Boot 3.5, Boot's auto-configured retry advice enforces a bounded retry budget and defaults to a reject-without-requeue recoverer once exhausted. When the work queue has a DLX, the broker moves exhausted messages to the DLQ.

**Caution:** enabling generic retries for all exceptions wastes retries on permanent data/contract errors. To exclude `JsonProcessingException`, `EventIdentityConflict`, or validation errors from retries, configure a **classified retry policy** and recoverer per your version. Never assume `AmqpRejectAndDontRequeueException` is automatically skipped by every Spring Retry interceptor configuration.

### 14.2 Different Retry Mechanisms

| Mechanism | How It Works | Best Fit |
| --- | --- | --- |
| **In-listener Spring Retry** | Re-invokes the handler on the same delivery before deciding ACK/NACK. | Very brief glitches, hundreds of ms; must be bounded since it ties up a consumer worker. |
| **RabbitMQ TTL/DLX retry queue** | Rejects without requeue to a retry queue, waits for TTL, dead-letters back to work queue. | Delays of tens of seconds/minutes; frees consumer workers, adds topology and delivery windows. |
| **Application republish/scheduler** | Publishes a fresh retry message and ACKs the old one once confirmed. | Dynamic schedules; requires confirms, returns, outbox, and stable event IDs. |

Regardless of where retries live, **every attempt reuses the same event ID**. If the effect committed before a lost ACK, the retry becomes a `DUPLICATE`; if the transaction rolled back, no marker exists and the next attempt can apply cleanly.

**Never blindly sum `x-death.count` to compute attempt counts** across multiple delay queues: `x-death` entries are aggregated by `(queue, reason)`. For application-driven republishes, RabbitMQ 4.x does not trust client-supplied `x-death`; use an explicit attempt header such as Spring AMQP 3.2+'s `retry_count` or an application-managed `app_retry_attempt`.

### 14.3 A DLQ Does Not Mean "Safe to Repeat the Side Effect"

When an event lands in the DLQ, it may be due to bad schema or prolonged infra failure. Before replaying:

1. Check if `eventId` already exists in `consumer_inbox`.
2. If present, inspect the hash and business state—the event may have **already committed** before an ACK failure.
3. If absent, verify payload/schema, order state, and permissions.
4. Fix the data/code/config issue through an approved change process.
5. Republish with the **same `eventId`** when it remains the same logical event.
6. Await publisher confirm + mandatory returns and observe the consumer outcome.
7. Maintain an audit trail, owner, timestamp, ticket status, and attempt count.

**Never manually delete an inbox marker to "allow replay"** without understanding why it was recorded. Doing so can trigger duplicate business effects.

### 14.4 Crash After COMMIT Before ACK

This is the hardest window to simulate deterministically against RabbitMQ:

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant L as Listener
    participant DB as PostgreSQL
    B->>L: Delivery E-100
    L->>DB: INSERT inbox + UPDATE
    DB-->>L: COMMIT
    Note over L,B: Kill consumer connection before ACK
    B->>L: Redeliver E-100
    L->>DB: Unique conflict; hash matches
    DB-->>L: DUPLICATE
    L->>B: ACK redelivery
```

With `AcknowledgeMode.AUTO`, the window between commit and ACK is tiny, so **never rely on `Thread.sleep` hoping to catch it**. For deterministic fault injection, add a test seam/hook after the transactional service returns and before the listener returns, using a latch to drop the connection right there, or write a dedicated manual-ACK test to control exact timing. Never leave connection-drop hooks in production code.

## 15. Limits: Side Effects Outside the PostgreSQL Transaction

A payment consumer often also calls partner APIs, sends emails, or publishes a downstream `PaymentApplied` event. Those effects do not participate in the DB transaction automatically.

### 15.1 Failure Example When Calling an HTTP Payment API

```text
BEGIN DB transaction
  INSERT inbox eventId E-100
  call payment API -> API charges successfully
  local DB errors and ROLLs BACK
Redelivery E-100:
  no inbox marker exists
  calls API again -> double charge
```

**Solution:** external APIs must accept a **stable idempotency key** (if supported), and you must persist request/result state, use controlled retries, and reconcile. If an API lacks idempotency support, design a compensating business workflow with explicit risk handling; the inbox protects only your database.

### 15.2 Transactional Outbox When Consumers Emit Downstream Events

When a consumer applies a payment and then emits `OrderPaid`:

```text
Inside the same PostgreSQL transaction:
  INSERT consumer_inbox
  UPDATE payment_orders
  INSERT event_outbox (OrderPaid, eventId/outboxId)
COMMIT

Separate dispatcher:
  reads unsent event_outbox rows
  RabbitTemplate publish + correlated confirm / mandatory return
  marks SENT
```

Example outbox table:

```sql
CREATE TABLE event_outbox (
    outbox_id UUID PRIMARY KEY,
    caused_by_event_id UUID NOT NULL,
    destination_exchange TEXT NOT NULL,
    routing_key TEXT NOT NULL,
    payload_json JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    attempts INT NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ
);
```

**Writing the outbox in the same transaction** ensures each applied event creates its durable publish intent once. Still, the dispatcher can publish successfully and crash before marking `SENT`, so **downstream consumers also need idempotency**. This yields *effectively-once business processing* via constraints and recovery, **not broker exactly-once delivery**.

### 15.3 `PROCESSING`/`DONE` Inbox States for Long-Running Work

If a handler takes minutes or hours, avoid holding a DB transaction open and an AMQP delivery unacked for that long. Use a state machine:

```text
RECEIVED -> LEASED/PROCESSING -> DONE
          -> FAILED / RETRY_PENDING
```

Enforce owner/lease tokens, lease expirations, retry scheduling, optimistic locking/fencing, and idempotent steps. **Never see a `PROCESSING` row and ACK the message as if finished.** Mark `DONE` only once the effect is durably persisted or handed off to a durable work queue/outbox.

The main lab uses **short, synchronous** DB processing so keeping marker and effect in one transaction is straightforward.

## 16. Throughput, Contention, and Inbox Retention

An inbox is not free:

- Every valid event requires at least one insert and one update in PostgreSQL.
- The unique index creates contention when concurrent copies of the **same key** arrive—that is the intended protection.
- The marker table can grow to millions/billions of rows, affecting indexes, vacuuming, and statistics.
- Overly long `consumer_name` and `eventId` strings bloat index overhead.
- Consumer DB transactions hold connections; raising `@RabbitListener` concurrency with a small DB pool can **hurt throughput**.
- Hashing huge raw JSON payloads costs CPU/memory; consider canonical envelope fingerprints or streaming hashes when appropriate.

### 16.1 Tuning Before Raising Concurrency

1. Measure **business-COMMITTED events/sec**, not just deliveries/sec.
2. Measure p50/p95 latency of `INSERT ON CONFLICT`, DB lock waits, and Hikari active/waiting connections.
3. Match listener concurrency/prefetch to your DB pool; never run 100 consumers over 10 database connections.
4. Avoid unused secondary indexes on the inbox table.
5. Partition or batch at the DB layer **only if** global uniqueness per event ID remains enforced.
6. Never make an in-JVM "processed" cache the sole source of truth.
7. Under heavy duplicate traffic, a read cache layer can reduce DB lookups, **yet the database unique constraint remains the final authority**.
8. Manage connections/channels and retry backoffs so incidents do not overload the broker or DB.

### 16.2 Inbox Retention Must Exceed the Replay Window

If you purge markers after 7 days while the DLQ retains events for 30 days, an operator replaying on day 20 will cause the event **to be processed a second time**.

```text
Safe inbox retention >=
    max duration an event can remain in broker/backlog
    + committed retry/delay/DLQ/replay window
    + backup/recovery and safety margin
```

This is a **set of horizons to cover**, not necessarily strictly additive if windows overlap. If business rules forbid repeating an effect **forever**, retain a permanent unique business record or a marker outliving queue lifetimes.

When partitioning and dropping old partitions, ensure the unique constraint still covers the active/replay horizon. A unique index scoped only to the current partition is insufficient if an old event replays into a new partition lacking the marker.

### 16.3 Consumer Identity and Schema Versions

`consumer_name="payment-ledger:v1"` remains stable scaling from 1 to 20 replicas. When changing to v2 with new business semantics, decide:

- Does v2 perform **the same business effect** and thus preserve v1 idempotency markers, or
- Is v2 a distinct consumer logic building a separate projection?

Casually bumping the version string makes v2 treat all prior events as **unprocessed** and re-apply effects. Changing `consumer_name` is a **business migration decision**, never a shortcut past unique constraints.

## 17. Observability and Duplicate Investigation Runbook

Track three areas separately:

| Group | Metrics / Signals | Value |
| --- | --- | --- |
| RabbitMQ | Queue ready/unacked, deliveries/redeliveries, consumer count | Measures transport workload and backlog. |
| Inbox DB | Unique conflict rate, transaction commits/rollbacks, lock waits | Measures duplicate processing and contention. |
| Business | Applied events/sec, total amount, failed invariants, reconciliation status | Measures real business effects rather than delivery counts. |
| Producer | Confirm ACK/NACK/timeouts, unroutable returns, outbox pending age | Explains why republishes/duplicates happen. |
| DLQ | Depth, oldest message age, failure category | Tracks poison items and manual recovery needs. |

Suggested business metrics:

```text
payment_event_applied_total{consumer="payment-ledger"}
payment_event_duplicate_skipped_total{consumer="payment-ledger"}
payment_event_identity_conflict_total{consumer="payment-ledger"}
payment_event_processing_failed_total{category="database|schema|unknown"}
payment_inbox_transaction_seconds
payment_outbox_oldest_pending_seconds
```

These are **custom metrics**, not built-in Spring AMQP metrics. Use low-cardinality tags only (service, consumer, error category). **Never put `eventId`, `orderId`, email, or payload hashes in Prometheus labels**, because every event creates a new time series. To trace specific events, use structured logs/traces with appropriate access controls:

```text
timestamp=... eventId=E-100 consumer=payment-ledger
outcome=DUPLICATE redelivered=true
```

### 17.1 When Operations Reports "A Transaction Was Processed Twice"

1. **Separate two deliveries from two business effects.** RabbitMQ may deliver twice while the DB commits once; that is not a double-charge incident.
2. Query `consumer_inbox` by `(consumer_name,eventId)` to check the hash and `processed_at`.
3. Query domain ledger/credit rows by event ID and external transaction ID.
4. Check producer outbox/confirm timeouts, RabbitMQ `redelivered` flags, and consumer connection restarts.
5. If two business effects actually exist, look for writers **bypassing the inbox** or side effects outside the transaction.
6. If the same event ID shows two different hashes, lock/quarantine and trace back to producer serializers/event contracts.
7. If an inbox marker expired due to retention yet replay is permitted, reconstruct from audit/business unique records and extend retention.
8. Only replay after verifying current state, rollback/compensation plans, and approval.

## 18. Pre-Production Test Matrix

| Test | Trigger | Expected Result |
| --- | --- | --- |
| Happy path | Publish new event via `RabbitMQContainer`. | One inbox marker and one business update. |
| Producer duplicate | Publish same event ID twice. | Two listener calls, **one** effect. |
| Concurrent duplicate | Two (or 8) transactions claim the same key. | One `APPLIED`, rest `DUPLICATE`. |
| Business rollback | Missing order or DB update failure. | **No** inbox marker committed. |
| Identity collision | Same ID, different amount/currency/hash. | No update, alert and DLQ/quarantine. |
| Poison JSON | Publish invalid JSON. | DB untouched, rejected without requeue into DLQ. |
| Missing `eventId` | Payload lacks UUID. | Quarantined; consumer never invents a random ID. |
| ACK loss | DB COMMIT then drop channel before ACK. | Redelivery returns `DUPLICATE`, no extra effect. |
| Publisher confirm timeout | Broker may accept while producer misses confirm. | Retry with same event ID; consumer stays safe. |
| Retries exhausted | Repeated transient DB/HTTP failures. | Bounded attempts, DLQ/parking with evidence. |
| Consumer restart | Stop/start pod while unacked. | Redelivery causes no extra side effect. |
| Multi-consumer groups | Two distinct logical consumers read same event ID. | Each group applies its valid effect if contract permits. |
| Inbox retention/replay | Delete marker in sandbox and replay old event. | Test exposes double-effect risk and validates retention rules. |
| DB deadlock/lock timeout | Heavy concurrent updates or fault injection. | Transaction rolls back; bounded retry preserves invariant. |
| Outbox downstream publish | COMMIT inbox+outbox; dispatcher fails/retries. | No lost durable intent; downstream consumer is idempotent. |

**Never run destructive disconnect fault injection or delete data on production brokers/DBs.** Use Testcontainers, isolated staging environments, and synthetic record IDs.

## 19. Extension Exercises

### A. Replacing Inbox with Unique Credit ID

Use `UniqueBusinessKeyService` from Section 12 to process the same event 10 times. Prove only one `payment_credits` row exists and `applied_amount_minor` increments exactly once. Explain when a unique business key is insufficient if an event spans multiple systems.

### B. Blocking Event ID Collisions

Send E-200 with amount 100000, then E-200 with amount 150000. Require the consumer to detect `EventIdentityConflict`, route the second message to DLQ, keep the amount unchanged, and leave the first event's checksum marker intact.

### C. Testing the Broken Design Before Fixing It

Move `INSERT inbox` into a `REQUIRES_NEW` method and intentionally throw during `UPDATE payment_orders`. Observe the marker committing while the effect does not. Combine them back into one shared transaction, run the rollback test, and prove the fix.

### D. Adding Delayed Retries and DLQ

Create a 5-second TTL retry queue routing back to the work queue; use `x-death` or an application counter to cap cycles. Verify the same event ID persists across every retry; after max attempts, move to DLQ with no hot loop.

### E. Scaling Replicas

Run two Spring Boot consumer instances connected to the same RabbitMQ/PostgreSQL. Publish two copies of E-300, increase concurrency, and inject an artificial delay between `INSERT inbox` and `UPDATE` in a test transaction. Prove the unique index still guarantees one business effect even when two pods receive the copies.

### F. Adding an Outbox

Inside `LedgerInboxService.applyOnce`, also insert a `PaymentApplied` outbox event in the same transaction. Write a dispatcher publishing with confirms/returns, inject a crash after publish before `SENT`, and prove the downstream inbox still blocks duplicates.

### G. Configuring Migration and Retention

Suppose the inbox retains 14 days while the DLQ retains 60 days. Redesign retention periods or permanent unique business records. Define who may purge markers, audit trails, and recovery steps for operator replays.

## 20. Common Mistakes

| Mistake | Harm | Fix |
| --- | --- | --- |
| Assuming RabbitMQ guarantees exactly-once business processing. | DB can apply twice on redelivery. | Stable event ID + DB unique constraint + transaction. |
| Treating `redelivered=false` as proof an event is new. | Producer duplicates also arrive with `false`. | Rely on the inbox, not the delivery flag. |
| Using `deliveryTag` or trace ID as the key. | Changes across deliveries/retries. | Use business/`eventId` key. |
| Using `orderId` as unique when multiple payment events occur per order. | Drops legitimate transactions. | Use domain-appropriate event/transaction IDs. |
| `SELECT exists` followed by business update. | Two concurrent consumers pass `SELECT` together. | Atomic unique `INSERT` claim. |
| Inserting inbox in a separate transaction before the effect. | Crash leaves a phantom marker and drops work. | Share one DB transaction. |
| Writing effect first and marker afterward without a transaction. | Crash causes duplicate effect. | Share one DB transaction. |
| ACKing immediately before DB COMMIT. | Business work can be lost permanently. | `AUTO` after synchronous transactional service. |
| Putting everything in one bean and self-invoking `@Transactional`. | AOP proxy may skip creating the transaction. | Inject a separate Spring service bean. |
| Skipping same `eventId` even when payload differs. | Masks producer bugs or tampering. | Compare canonical fingerprint and quarantine. |
| Keeping markers in an in-JVM `HashSet`. | Restarts/replicas do not share state. | Durable unique DB key. |
| Expiring inbox markers sooner than DLQ/replay horizons. | Replaying old events re-applies effects. | Align retention or keep domain uniqueness. |
| Retrying with a brand-new event ID. | Retry looks like a new event; inbox misses duplicate. | Retry with the same logical event ID. |
| Setting `defaultRequeueRejected=true` for all errors. | Poison-message hot loop, overload. | Bounded retries, error classification, DLQ. |
| Enabling a generic retry interceptor assuming permanent errors aren't retried. | Wastes retry attempts. | Exception-classified policy/recoverer. |
| Assuming `@Transactional` DB protects an HTTP charge. | External payment can still fire twice. | External idempotency key + outbox/orchestration. |
| Test publishes two messages without verifying listener ran twice. | False positive while second delivery is still pending. | Harness/capture plus DB assertions. |
| `@Transactional` on JUnit test while listener uses another thread. | Seed row uncommitted; listener cannot see it. | Commit seed before publishing. |
| Raising concurrency without measuring DB connections/locks. | Pool exhaustion, lock waits, latency spikes. | Measured sizing and backpressure. |
| Using `eventId` as a Prometheus label. | Cardinality explosion. | Keep event ID in logs/traces; use bounded metric tags. |

## 21. Completion Checklist

1. [ ] Events carry a stable `eventId` minted once by the producer per logical event.
2. [ ] Producer retries with the same event ID/payload, checking confirms/returns and using an outbox when needed.
3. [ ] Work queue/exchange/binding exist with a DLQ to isolate failures.
4. [ ] Listener uses `AUTO` ACK after a synchronous transactional method succeeds; `NONE` is not used for reliable work.
5. [ ] Inbox enforces **PRIMARY KEY `(consumer_name, event_id)`** in PostgreSQL.
6. [ ] Inbox insert and all PostgreSQL business effects **commit/roll back in the same transaction**.
7. [ ] Identical duplicates return `DUPLICATE` and the listener returns normally.
8. [ ] Same ID with a different fingerprint is quarantined rather than silently accepted.
9. [ ] No `SELECT`-before-insert or in-JVM cache acts as the source of truth.
10. [ ] Retries/broker redeliveries preserve `eventId` with bounded attempts/backoff and DLQ.
11. [ ] Tests prove **two listener calls** and one business effect via Testcontainers/harness.
12. [ ] Concurrent claims and rollback leaving zero markers are tested.
13. [ ] Crash after commit before ACK, confirm uncertainty, and sandbox replay are tested.
14. [ ] Markers are never purged before retention/replay windows expire; auditing and ACLs are enforced.
15. [ ] External HTTP/publish side effects use external idempotency keys / transactional outboxes.

## 22. Key Takeaways

- **An idempotent consumer does not stop RabbitMQ from redelivering messages**; it ensures **redeliveries do not repeat the business effect**.
- **Core mechanism:** stable event ID + database unique constraint + **marker and effect in the same transaction**.
- **Dedicated inbox** fits multi-table/multi-consumer workloads; **unique key on the domain table** fits single-row records with a natural unique key.
- **ACK after COMMIT**, accepting that ACKs can still get lost; redeliveries safely turn into no-ops and ACK cleanly.
- **Concurrent consumers are safe via unique indexes**, not via `synchronized` inside one JVM.
- **Duplicates with different payloads are identity conflicts**, not normal duplicates; checksums/canonical fingerprints detect them.
- **An inbox does not protect side effects outside the DB**; payment APIs, emails, or downstream publishes need dedicated idempotency/outboxes.
- **Integration tests must prove both deliveries executed**, not merely inspect DB state after the first message.

## References

- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): publisher retries, duplicate messages, consumer idempotency, and redeliveries.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): delivery tags, ACK/NACK, redelivery, and publisher confirms.
- [Spring AMQP 3.2 — Transactions](https://docs.spring.io/spring-amqp/reference/3.2/amqp/transactions.html): channel transactions, database transaction synchronization, and messaging transaction limits.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `AcknowledgeMode.AUTO`, `NONE`, requeue, and listener settings.
- [Spring AMQP 3.2 — Error Recovery](https://docs.spring.io/spring-amqp/reference/3.2/amqp/resilience-recovering-from-errors-and-broker-failures.html): `AmqpRejectAndDontRequeueException`, retries, recoverers, and DLQs.
- [Spring AMQP 3.2 — RabbitTemplate Confirms and Returns](https://docs.spring.io/spring-amqp/reference/3.2/amqp/template.html): `CorrelationData.getFuture()` and returned messages before confirm.
- [Spring AMQP 3.2 — Testing Support](https://docs.spring.io/spring-amqp/reference/3.2/testing.html): `@RabbitListenerTest`, `RabbitListenerTestHarness`, and capturing invocation data.
- [Spring Boot 3.5 — Testcontainers](https://docs.spring.io/spring-boot/3.5/reference/testing/testcontainers.html): `@ServiceConnection` with `RabbitMQContainer` and `PostgreSQLContainer`.
- [Spring Boot — Database Initialization](https://docs.spring.io/spring-boot/how-to/data-initialization.html): `spring.sql.init.mode=always`, `schema.sql`, and DB initialization conditions.
- [PostgreSQL — INSERT ... ON CONFLICT](https://www.postgresql.org/docs/16/sql-insert.html): unique keys and atomic conflict resolution.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/16/transaction-iso.html): concurrent inserts, uniqueness, and transaction visibility.
- [Enterprise Integration Patterns — Idempotent Receiver](https://www.enterpriseintegrationpatterns.com/patterns/messaging/IdempotentReceiver.html): pattern for safely handling duplicate messages.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): DLX and rules for routing failed messages to a DLQ.
