# Verifying Producer, Broker, Consumer, and Final Side Effects

## 1. Comprehensive Practice Testing an Event Flow, Not Just a Single Method Call

In the **Comprehensive Practice** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, we combine JUnit, Spring TestContext, Testcontainers, fixtures, transactions, a message broker, and data isolation mechanisms to verify a multi-component flow. The goal is not writing yet another unit test for `KafkaTemplate`, but proving the path from event creation through consumer processing to **committed final business side effects**.

Consider the **order confirmation and loyalty points award** feature:

```text
POST /orders/{orderId}/confirm
           |
           v
OrderConfirmationService
           |
           v
PostgreSQL transaction
   orders: NEW -> CONFIRMED
   order_outbox: OrderConfirmed(eventId, orderId, customerId, points)
           |
           | COMMIT
           v
OutboxPublisher -- KafkaTemplate.send() --> Kafka broker
                                              |
                                        order.confirmed topic
                                              |
                                              v
                                     @KafkaListener consumer
                                              |
                                       PostgreSQL transaction
                                       points_ledger INSERT
                                       customers.points_balance += points
                                              |
                                              v
                                 Committed business side effect
```

This is a **cross-boundary integration test**. Correctness cannot be inferred merely from `producer.send()` returning a successful future: the broker might accept the record while the consumer has a broken deserializer, reads the wrong topic, throws an exception, or fails to commit to the DB. Similarly, `verify(listener).on(...)` only shows a Java method call on a mocked listener, never proving the event traversed real Kafka.

### 1.1. Learning Outcomes

After this lesson, learners will be able to:

1. Define an end-to-end **producer → broker → consumer → side effect** contract and oracles at each hop.
2. Run real PostgreSQL and Kafka via Testcontainers, wiring Spring TestContext via dynamic properties.
3. Keep DB writes, JSON serialization, publishing, and `@KafkaListener` real, controlling external boundaries only when needed.
4. Generate isolated fixtures and correlation IDs, awaiting side effects via **committed** predicates instead of `Thread.sleep`.
5. Verify duplicates/redeliveries do not award points twice, distinguishing message attempts from logical effects.
6. Inject deliberate failures to test transaction rollback, retry/DLT, and behavior when the broker ACKs before the outbox marker updates.
7. Capture evidence including Kafka record metadata, offsets, message identities, database rows, and final state.
8. Organize suites to run stably in CI when executed individually, in full, reordered, or in parallel.

### 1.2. What Is Proven and What Remains Unproven

| Path | Kept Real in Test | What Can Be Concluded |
|---|---|---|
| Order service → PostgreSQL | Spring bean, JDBC, transaction, migrations | Order and outbox commit in the same transaction. |
| Outbox publisher → Kafka | `KafkaTemplate`, JSON serializer, Kafka Testcontainers | Broker accepted record on expected topic/partition/offset. |
| Kafka → listener | Broker, group/offset, deserializer, Spring Kafka listener container | Real app can receive and process emitted records. |
| Listener → PostgreSQL | Transaction, unique constraints, SQL update | Ledger and point balance update accurately without duplicating per key. |
| Final HTTP notification (extension) | Real HTTP client to fake HTTP server | Request method/path/headers/JSON match adapter contract. |
| Production Kafka cluster/cloud provider | Not running in local tests | ACLs, network topology, multi-broker failover, provider policies, or production latency remain unproven. |

**The test does not automatically prove "system-wide exactly-once".** Kafka, databases, and HTTP providers maintain separate transaction boundaries. We design for **at-least-once delivery + consumer idempotency**, using an outbox to avoid losing publish intent on DB commit while accepting that identical events may be resent.

## 2. Business Contract and Acceptance Conditions

Assume a `NEW` order with `loyalty_points=40` belonging to customer C with `points_balance=100`.

```text
Given
  customer C: balance = 100
  order O: status = NEW, loyalty_points = 40
  no outbox/ledger exists yet for order O

When
  confirm(O)
  publish committed outbox event E to Kafka
  consumer receives E and applies loyalty points

Then
  orders[O].status = CONFIRMED
  order_outbox contains exactly one intent E for O
  Kafka broker accepted a record with eventId E / key O
  points_ledger contains exactly one row for E and O
  customers[C].points_balance = 140

And when E is delivered again
  points_ledger still contains exactly one row for O
  balance remains 140 (not 180)
```

### 2.1. Business Invariants

| Invariant | Protection Mechanism | Oracle |
|---|---|---|
| One order cannot be confirmed twice by the same workflow | `orders.status` + lock/conditional update | One `order_outbox` row per order ID. |
| DB confirmation and outbox intent are atomic | Same local DB transaction | Both roll back if outbox write fails. |
| Event identity stays stable across resends | `event_id` persisted in outbox | Resent records carry the same `eventId`. |
| Each order awards points at most once | `points_ledger.event_id` and `order_id` unique | One ledger row, balance incremented once. |
| Consumer commits ledger and balance together | Local transaction | If balance update fails, ledger rolls back. |
| Kafka offset never counts as DB commit proof if listener fails | Transaction/callback/error handling | Query committed DB; inspect offsets/attempts separately. |
| Each test reads only rows it owns | Distinct order/customer/event UUIDs | Assert by exact IDs, never table-wide counts. |

If the product allows multiple point awards per order for **different reward types**, the unique key must include the business operation type. This lesson assumes a single `ORDER_CONFIRMED_REWARD` operation per order.

### 2.2. Observable Units

- **Order:** state of the source aggregate.
- **Outbox intent:** committed event pending publish, carrying a stable event ID.
- **Kafka record:** topic, partition, offset, key, and JSON payload.
- **Consumer processing:** real listener, group offset, deserialization/handler errors.
- **Ledger:** record proving points were applied once.
- **Balance:** final business effect visible post-commit.
- **Secondary event:** notification outbox or HTTP request in extensions.

Never assert merely that `KafkaTemplate.send` threw no exception or that topic record count > 0. Those assertions can pass even if the consumer updates the wrong balance or credits the wrong customer.

## 3. Path Design: Transaction Boundaries and Crash Scenarios

```mermaid
sequenceDiagram
    actor U as Test / API client
    participant S as Order service
    participant DB as PostgreSQL
    participant P as Outbox publisher
    participant K as Kafka
    participant C as Kafka listener
    U->>S: confirm(orderId)
    S->>DB: BEGIN; update order + insert outbox
    DB-->>S: COMMIT
    S-->>U: eventId
    U->>P: publishOne(eventId)
    P->>DB: Read committed outbox row
    P->>K: send(key=orderId, payload=E)
    K-->>P: RecordMetadata(topic, partition, offset)
    P->>DB: Mark outbox published
    K->>C: Deliver E (may redeliver)
    C->>DB: BEGIN; insert ledger if new + add points
    DB-->>C: COMMIT
    C-->>K: Listener completed; offset may commit
    U->>DB: Await ledger + balance
    DB-->>U: Ledger count=1, balance=140
```

### 3.1. Why Use a Transactional Outbox?

If `OrderConfirmationService` updates the order and calls Kafka directly before transaction commit:

```text
DB BEGIN
orders.status = CONFIRMED
Kafka send(E) succeeds
DB ROLLBACK

=> Consumer may award points for an order never confirmed in DB.
```

If DB commits first and Kafka is called afterward without an outbox:

```text
DB COMMIT
Process crashes before Kafka send(E)

=> Order is confirmed, leaving no durable record that E needs publishing.
```

With an outbox, the local transaction commits both the order and the event intent. A separate worker publishes committed events to the broker and marks them published only after Kafka ACKs. This prevents **losing events**, while creating a duplicate window if the process crashes **after Kafka ACK yet before updating the marker**.

### 3.2. Checkpoints to Test

| Failure / Stopping Point | Expected DB/Kafka State | What Must Be Verified |
|---|---|---|
| Failure before DB commit | No confirmed order / no outbox | Zero points effect. |
| DB commit, publisher not yet run | Order CONFIRMED, outbox pending, no corresponding Kafka event yet | System can resume publishing. |
| Kafka send failure | Outbox remains pending | Never falsely marked published. |
| Kafka ACK, marker update failure | E may be resent | Consumer must be idempotent. |
| Listener inserts ledger then DB update fails | Transaction rolls back ledger + balance | Offset/error policy leads clearly to retry/DLT. |
| Listener commits DB then crashes before offset commit | Kafka may redeliver E | Points are not credited twice. |
| Poison payload/unsupported schema | No corrupt DB edits | Retry/DLT/monitoring per policy. |

**Never** rely on Kafka's "exactly-once guarantees" to omit DB idempotency: Kafka transactions/exactly-once processing have their own scope and do not make PostgreSQL and external HTTP providers commit atomically.

## 4. Real PostgreSQL Schema: Where Final Invariants Live

Assume migrations are managed by Flyway/Liquibase in the application. Minimal tables:

```sql
CREATE TABLE customers (
    id UUID PRIMARY KEY,
    points_balance BIGINT NOT NULL DEFAULT 0
        CHECK (points_balance >= 0)
);

CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL REFERENCES customers(id),
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'CONFIRMED', 'CANCELLED')),
    loyalty_points BIGINT NOT NULL CHECK (loyalty_points > 0)
);

CREATE TABLE order_outbox (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE REFERENCES orders(id),
    customer_id UUID NOT NULL REFERENCES customers(id),
    awarded_points BIGINT NOT NULL CHECK (awarded_points > 0),
    schema_version INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_order_outbox_pending
    ON order_outbox (created_at, event_id)
    WHERE published_at IS NULL;

CREATE TABLE points_ledger (
    event_id UUID PRIMARY KEY,
    order_id UUID NOT NULL UNIQUE REFERENCES orders(id),
    customer_id UUID NOT NULL REFERENCES customers(id),
    delta_points BIGINT NOT NULL CHECK (delta_points > 0),
    applied_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_points_ledger_customer
    ON points_ledger (customer_id, applied_at, event_id);
```

### 4.1. Data Boundaries

- `order_outbox.order_id UNIQUE`: one confirmation business event per order in this problem.
- `points_ledger.event_id PRIMARY KEY`: redelivery of the same event ID creates no second ledger row.
- `points_ledger.order_id UNIQUE`: even a different event ID for the same order will not award points again.
- `points_balance` is incremented atomically in SQL rather than reading stale balances and writing literals.
- Foreign keys/constraints execute on real PostgreSQL, never mocked.
- `TIMESTAMPTZ` stores an absolute instant, not the original business timezone display.

### 4.2. What a Unique Constraint Alone Cannot Tell You

If an already-processed event ID is replayed with a modified `customerId` or `awardedPoints`, `ON CONFLICT DO NOTHING` skips the insert without flagging the **conflicting payload**. Production code should compare the existing ledger row on duplicates or check a payload hash/operation identity and raise alerts on mismatches; never treat every duplicate key as benign.

### 4.3. Test Schemas Must Use Real Migrations

Never replace production schemas with `spring.jpa.hibernate.ddl-auto=create-drop` in integration tests and claim unique constraints/foreign keys/indexes were verified. Suites should run production-matching migrations in PostgreSQL Testcontainers rather than spinning up a stripped-down schema just to make tests green.

**Caution:** the minimal schema above serves this practice lesson only. Real systems may add `tenant_id`, `order_version`, claim leases, retry counts, error states, and optimistic locking. Those fields must participate in keys/guards/fixtures when multi-tenant or retry contracts require them.

## 5. Event Contract: Identity, Version, and Self-Contained Payload

Use a Java 17+ record as the shared producer/consumer JSON contract:

```java
package com.example.orders.events;

import java.util.UUID;

public record OrderConfirmedEvent(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        long awardedPoints,
        int schemaVersion
) {}
```

Example wire JSON:

```json
{
  "eventId": "37f842d0-5005-4c07-b448-7c8c8ad687bc",
  "orderId": "a66b1665-43a5-45d8-9950-b4870e735fe9",
  "customerId": "fa983cde-b1d5-40db-a29d-b6de4628b3e5",
  "awardedPoints": 40,
  "schemaVersion": 1
}
```

### 5.1. Event Identity Differs from Business Aggregate Identity

`eventId` identifies one logical event and must stay constant across outbox resends. `orderId` acts as the Kafka key so events for the same aggregate tend to land on the same partition while partitioner/configs remain unchanged. This **does not** automatically guarantee global ordering across all partitions.

### 5.2. Versioning Prevents "Consumer Compiles Yet Misreads Payload"

`schemaVersion` allows consumers to explicitly reject unsupported events or route to migration/upcast rules; never assume JSON deserializing successfully implies semantic compatibility. Tests should assert version and required fields on Kafka records, not just `eventId`.

### 5.3. Resending Must Resend the Same Identity/Payload

The publisher reads the stored outbox row and reconstructs the exact payload. It never calls external APIs at retry time to recompute points; if business rules later change from 40 to 50, an older logical event must still carry 40. To alter business outcomes, emit a **controlled new business event**, never rewrite the meaning of an old event ID.

## 6. Producer-Side Business Service: Updating Order and Writing Outbox in One Transaction

Implementation using Spring JDBC so SQL is explicit:

```java
package com.example.orders;

import java.sql.Timestamp;
import java.time.Clock;
import java.util.List;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderConfirmationService {

    private record EligibleOrder(UUID customerId, long points) {}

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public OrderConfirmationService(
            JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @Transactional
    public UUID confirm(UUID orderId) {
        List<EligibleOrder> matches = jdbc.query("""
                SELECT customer_id, loyalty_points
                FROM orders
                WHERE id = ? AND status = 'NEW'
                FOR UPDATE
                """,
                (rs, row) -> new EligibleOrder(
                        rs.getObject("customer_id", UUID.class),
                        rs.getLong("loyalty_points")),
                orderId);

        if (matches.size() != 1) {
            throw new IllegalStateException(
                    "Order is missing or not NEW");
        }

        EligibleOrder current = matches.get(0);
        int changed = jdbc.update("""
                UPDATE orders
                SET status = 'CONFIRMED'
                WHERE id = ? AND status = 'NEW'
                """, orderId);
        if (changed != 1) {
            throw new IllegalStateException(
                    "Concurrent order state change");
        }

        UUID eventId = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO order_outbox (
                    event_id, order_id, customer_id,
                    awarded_points, schema_version,
                    created_at, published_at)
                VALUES (?, ?, ?, ?, 1, ?, NULL)
                """,
                eventId,
                orderId,
                current.customerId(),
                current.points(),
                Timestamp.from(clock.instant()));

        return eventId;
    }
}
```

### 6.1. What the Service Guarantees

- `SELECT ... FOR UPDATE` and `UPDATE` execute in the **same transaction**, holding the lock between read and write.
- A second transaction trying to confirm the same order waits on the lock/observes the updated status per PostgreSQL semantics; no two confirmations succeed for one `NEW` order.
- Order update and outbox insert commit or roll back together.
- `eventId` is generated **once when creating the outbox row**, never regenerated per publish attempt.
- `Clock` is an explicit dependency; tests can inject `Clock.fixed` for deterministic timestamps while keeping real SQL.

### 6.2. Must Be Called Through the Spring Proxy

With proxy-based Spring transaction management, calling `confirm` via an injected Spring bean from a test/controller/other bean passes through the transaction advice; self-invocation within the same object bypasses the proxy. Fault-rollback tests must verify **committed database state**, never trusting the mere presence of an annotation.

### 6.3. How to Test Atomicity When Outbox Insert Fails

Induce a deliberate constraint violation on outbox insert **after the order status has updated**. Expect the method to throw, then query via an independent connection/transaction:

```text
order.status must still be NEW
order_outbox row for O must not exist
points_ledger row for O must not exist
customers.points_balance must be unchanged
```

If a test wraps everything in an outer `@Transactional` that rolls back at the end, it can mask broken propagation in the service. To test production service atomicity, fixtures and observations must sit outside any outer test transaction.

## 7. Real Producer: Publishing Kafka Records from Committed Outbox Rows

The publisher uses real `KafkaTemplate` and waits for broker ACK before marking published:

```java
package com.example.orders;

import java.sql.Timestamp;
import java.time.Clock;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

import com.example.orders.events.OrderConfirmedEvent;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Component;

@Component
public class OrderOutboxPublisher {

    private record OutboxRow(
            UUID eventId, UUID orderId,
            UUID customerId, long points, int schemaVersion) {}

    private final JdbcTemplate jdbc;
    private final KafkaTemplate<String, OrderConfirmedEvent> kafka;
    private final Clock clock;
    private final String topic;

    public OrderOutboxPublisher(
            JdbcTemplate jdbc,
            KafkaTemplate<String, OrderConfirmedEvent> kafka,
            Clock clock,
            @Value("${app.order-events-topic}") String topic) {
        this.jdbc = jdbc;
        this.kafka = kafka;
        this.clock = clock;
        this.topic = topic;
    }

    public RecordMetadata publishOne(UUID eventId) {
        List<OutboxRow> rows = jdbc.query("""
                SELECT event_id, order_id, customer_id,
                       awarded_points, schema_version
                FROM order_outbox
                WHERE event_id = ?
                """,
                (rs, row) -> new OutboxRow(
                        rs.getObject("event_id", UUID.class),
                        rs.getObject("order_id", UUID.class),
                        rs.getObject("customer_id", UUID.class),
                        rs.getLong("awarded_points"),
                        rs.getInt("schema_version")),
                eventId);
        if (rows.size() != 1) {
            throw new IllegalArgumentException(
                    "Outbox event does not exist");
        }

        OutboxRow item = rows.get(0);
        OrderConfirmedEvent payload = new OrderConfirmedEvent(
                item.eventId(), item.orderId(),
                item.customerId(), item.points(),
                item.schemaVersion());

        RecordMetadata brokerAck;
        try {
            SendResult<String, OrderConfirmedEvent> ack =
                    kafka.send(
                            topic,
                            item.orderId().toString(),
                            payload)
                    .get(10, TimeUnit.SECONDS);
            brokerAck = ack.getRecordMetadata();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(
                    "Interrupted while publishing", e);
        } catch (ExecutionException | TimeoutException e) {
            throw new IllegalStateException(
                    "Kafka publish has no confirmed ACK", e);
        }

        jdbc.update("""
                UPDATE order_outbox
                SET published_at = ?
                WHERE event_id = ?
                  AND published_at IS NULL
                """,
                Timestamp.from(clock.instant()), eventId);

        return brokerAck;
    }
}
```

**Key takeaway:** this method **does not wrap send + mark in `@Transactional`**. The two systems do not share a local transaction. If Kafka send succeeds while updating the marker fails, the event remains on the broker; a subsequent resend with the same `eventId` is valid and the consumer must deduplicate it.

### 7.1. What Does Producer ACK Prove?

`RecordMetadata` returns the topic, partition, and offset for the acknowledged record. It proves the producer received acknowledgement per Kafka producer config (e.g., `acks=all`); it does **not** prove:

- The consumer has run;
- The consumer DB transaction committed;
- The notification provider received HTTP;
- No redelivery will occur;
- Production cluster replication/broker behaviors are verified if testing against a single local broker.

### 7.2. Why Preserve the Original Event ID?

The publisher reads `event_id` from the outbox rather than generating a fresh ID on resend. If after a crash it generated a new event ID, a consumer deduplicating solely by event ID would credit points twice. Enforcing `UNIQUE(order_id)` in the ledger also blocks that bug, yet mismatched event identities must still be logged/alerted as anomalies.

### 7.3. Minimal Publisher Is Not a Full Production Worker

`publishOne` above is an API invoked deliberately in integration tests. Production outbox publishers typically require:

- Claiming/leasing batches via DB locks or appropriate assignment;
- Batch sizes and backpressure;
- Bounded retries/backoff, error states, and metrics;
- Multiple publisher instances running without needless duplicate sends;
- Post-crash recovery;
- Visibility into long-stuck pending events;
- Monitoring outbox backlog age.

Even with claiming/leasing, crashing after Kafka ACK still causes duplicates. **The primary job of the outbox is preserving intent; consumer deduplication protects final side effects.**

## 8. Real Consumer: Transactional Ledger + Balance, Idempotent on Redelivery

```java
package com.example.loyalty;

import java.sql.Timestamp;
import java.time.Clock;

import com.example.orders.events.OrderConfirmedEvent;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

@Component
public class LoyaltyEventListener {

    private final JdbcTemplate jdbc;
    private final Clock clock;

    public LoyaltyEventListener(
            JdbcTemplate jdbc, Clock clock) {
        this.jdbc = jdbc;
        this.clock = clock;
    }

    @KafkaListener(
            topics = "${app.order-events-topic}",
            groupId = "${spring.kafka.consumer.group-id}")
    @Transactional
    public void on(OrderConfirmedEvent event) {
        if (event.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                    "Unsupported event schema version");
        }
        if (event.awardedPoints() <= 0) {
            throw new IllegalArgumentException(
                    "Points must be positive");
        }

        int inserted = jdbc.update("""
                INSERT INTO points_ledger (
                    event_id, order_id, customer_id,
                    delta_points, applied_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT DO NOTHING
                """,
                event.eventId(), event.orderId(),
                event.customerId(), event.awardedPoints(),
                Timestamp.from(clock.instant()));

        if (inserted == 0) {
            // Duplicate event/order: ledger already exists, do not credit again.
            // Production should check duplicate payload consistency.
            return;
        }

        int updated = jdbc.update("""
                UPDATE customers
                SET points_balance = points_balance + ?
                WHERE id = ?
                """,
                event.awardedPoints(), event.customerId());

        if (updated != 1) {
            throw new IllegalStateException(
                    "Customer missing or changed");
        }
    }
}
```

### 8.1. Why Insert Ledger First and Update Balance Second?

The DB transaction spans both writes. If the event was already processed, the unique constraint makes insert count = 0 and skips adding points. If insert succeeds yet updating balance fails, the transaction rolls back so the ledger never commits alone.

If two consumers process the same event/order concurrently, PostgreSQL's unique constraint lets only one insert win; the other waits and hits `ON CONFLICT DO NOTHING`. Points are awarded exclusively inside the transaction whose ledger insert succeeded.

### 8.2. No Shared Transaction Between Kafka Offsets and PostgreSQL

With standard Spring Kafka listener containers, offsets are acknowledged/committed per acknowledgement/error-handler policy after the listener finishes. `@Transactional` on the listener method uses the DB transaction manager to commit ledger/balance; it **does not enlist Kafka offset commits into the PostgreSQL transaction**.

If the listener commits DB changes yet crashes before committing the offset, Kafka redelivers the record—which is why the business effect must be idempotent. Conversely, if an error handler swallows an exception and commits the offset as processed, the business effect can be silently lost; test retry/DLT policies separately.

### 8.3. Limitations of the Sample Implementation

This consumer is intentionally simple to test the core flow. Production should:

- Validate tenant/authorization boundaries and the `orderId`/`customerId` relationship;
- Compare existing ledger contents on duplicate IDs and alert if payloads conflict;
- Define semantics for a new event ID referencing the same order;
- Implement retry, DLT, or terminal failure policies;
- Emit metrics/tracing keyed by event ID;
- Prevent deserialization failures from looping indefinitely without observability;
- Verify migrations, exception translation, transaction proxies, and offset policies in realistic setups.

If one order can legitimately emit two different reward types, `UNIQUE(order_id)` is too strict; expand the schema key to include the business operation type. **Deduplication keys must match business invariants, not just a pattern that looks safe.**

## 9. Spring Kafka/Testcontainers Configuration: No Mocked Broker

The test suite assumes Java 17+, Spring Boot with Spring Kafka, Spring JDBC, PostgreSQL driver, Flyway or Liquibase, and project-compatible JUnit Jupiter/AssertJ/Awaitility/Testcontainers.

### 9.1. Serializer and Deserializer Configuration

Example `application-integration.properties` or test class properties:

```properties
app.order-events-topic=it.orders.confirmed
app.outbox.scheduler-enabled=false

spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer
spring.kafka.producer.value-serializer=org.springframework.kafka.support.serializer.JsonSerializer
spring.kafka.producer.acks=all

spring.kafka.consumer.key-deserializer=org.apache.kafka.common.serialization.StringDeserializer
spring.kafka.consumer.value-deserializer=org.springframework.kafka.support.serializer.JsonDeserializer
spring.kafka.consumer.properties.spring.json.use.type.headers=false
spring.kafka.consumer.properties.spring.json.value.default.type=com.example.orders.events.OrderConfirmedEvent
spring.kafka.consumer.properties.spring.json.trusted.packages=com.example.orders.events
spring.kafka.consumer.auto-offset-reset=earliest
spring.kafka.listener.ack-mode=record
```

Property lines are **illustrative shapes**; ensure Java packages, JSON types, Spring Kafka versions, and configuration match your project. Never set `trusted.packages=*` as a lazy shortcut just to make deserialization work; restrict trust to explicit event packages and enforce schema validation.

### 9.2. Creating the Topic Before Listeners Start

```java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration(proxyBeanMethods = false)
class OrderEventTopicConfiguration {
    @Bean
    NewTopic confirmedOrdersTopic(
            @Value("${app.order-events-topic}") String topic) {
        return TopicBuilder.name(topic)
                .partitions(1)
                .replicas(1)
                .build();
    }
}
```

A single partition/replica reduces complexity in local integration tests. **Never** extrapolate production failover/replication guarantees from a single-node broker. When testing partition routing, consumer rebalances, multi-broker replication, or leader failover, build an appropriate multi-node topology in a dedicated suite.

### 9.3. Why Disable the Publisher Scheduler in the Main Test?

`app.outbox.scheduler-enabled=false` works only if the production scheduling bean honors that property (e.g., via `@ConditionalOnProperty`). The test invokes `publishOne(eventId)` explicitly to know **precisely when** an event is sent. If a background production scheduler runs simultaneously, it may publish the event before or during test assertions, muddying record counts and creating artificial contention.

Disabling the scheduler in **flow correctness tests** does not prove production scheduling works. Add a separate scheduler-trigger test with a controlled clock/trigger and the same business invariants.

## 10. Test Harness: PostgreSQL + Kafka Testcontainers + Spring TestContext

### 10.1. Test Class Skeleton

```java
package com.example.orders;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import java.time.Duration;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.context.annotation.Primary;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import com.example.orders.events.OrderConfirmedEvent;
import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(properties = {
        "app.order-events-topic=it.orders.confirmed",
        "app.outbox.scheduler-enabled=false",
        "spring.kafka.consumer.auto-offset-reset=earliest",
        "spring.kafka.listener.ack-mode=record",
        "spring.kafka.producer.acks=all",
        "spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer",
        "spring.kafka.producer.value-serializer=org.springframework.kafka.support.serializer.JsonSerializer",
        "spring.kafka.consumer.key-deserializer=org.apache.kafka.common.serialization.StringDeserializer",
        "spring.kafka.consumer.value-deserializer=org.springframework.kafka.support.serializer.JsonDeserializer",
        "spring.kafka.consumer.properties.spring.json.use.type.headers=false",
        "spring.kafka.consumer.properties.spring.json.value.default.type=com.example.orders.events.OrderConfirmedEvent",
        "spring.kafka.consumer.properties.spring.json.trusted.packages=com.example.orders.events"
})
@Import(OrderConfirmedFlowIT.IntegrationClockConfig.class)
@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
class OrderConfirmedFlowIT {

    static final String TOPIC = "it.orders.confirmed";
    static final String GROUP_ID =
            "it-loyalty-" + UUID.randomUUID();
    static final Instant FROZEN =
            Instant.parse("2026-01-02T12:00:00Z");

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka =
            new KafkaContainer(DockerImageName.parse(
                    "apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void supplyDependencyEndpoints(
            DynamicPropertyRegistry registry) {
        registry.add(
                "spring.datasource.url", postgres::getJdbcUrl);
        registry.add(
                "spring.datasource.username", postgres::getUsername);
        registry.add(
                "spring.datasource.password", postgres::getPassword);
        registry.add(
                "spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
        registry.add(
                "spring.kafka.consumer.group-id",
                () -> GROUP_ID);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class IntegrationClockConfig {
        @Bean
        @Primary
        Clock fixedIntegrationClock() {
            return Clock.fixed(FROZEN, ZoneOffset.UTC);
        }
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired OrderConfirmationService confirmations;
    @Autowired OrderOutboxPublisher publisher;
    @Autowired KafkaTemplate<String, OrderConfirmedEvent> kafkaTemplate;

    UUID customerId;
    UUID orderId;

    @BeforeEach
    void arrangeCommittedFixture() {
        customerId = UUID.randomUUID();
        orderId = UUID.randomUUID();

        jdbc.update("""
                INSERT INTO customers(id, points_balance)
                VALUES (?, 100)
                """, customerId);
        jdbc.update("""
                INSERT INTO orders(
                    id, customer_id, status, loyalty_points)
                VALUES (?, ?, 'NEW', 40)
                """, orderId, customerId);
    }

    @AfterEach
    void cleanupOnlyOwnedRows() {
        if (orderId == null || customerId == null) return;

        jdbc.update(
                "DELETE FROM points_ledger WHERE order_id = ?",
                orderId);
        jdbc.update(
                "DELETE FROM order_outbox WHERE order_id = ?",
                orderId);
        jdbc.update(
                "DELETE FROM orders WHERE id = ?",
                orderId);
        jdbc.update(
                "DELETE FROM customers WHERE id = ?",
                customerId);
    }

    // Detailed @Test methods in sections 11-15.
}
```

**This is an integration skeleton**, not a standalone buildable source tree without the Spring Boot app, beans/services from sections 6–9, and migrations from section 4. Exact `KafkaContainer` packages/APIs, serializers, and Spring Kafka versions follow your project's dependency BOM; this example pins explicit image tags to avoid `latest`.

### 10.2. Why `@Execution(SAME_THREAD)` in the Example?

Methods in this class share fixture fields (`customerId`/`orderId`) and a shared topic/consumer group/DB container. `SAME_THREAD` keeps the example easy to follow, though it **does not** stop other classes or CI jobs from running concurrently. To run methods concurrently, move fixture ownership into per-test instances/namespaces, ensure no method cleans up another's rows, and size groups/topics/connection pools accordingly.

### 10.3. Why Is the Fixture Not Inside a Test-Managed Transaction?

`@BeforeEach` uses plain `JdbcTemplate` to insert rows and lets the connection commit per DataSource configuration. Putting `@Transactional` on the test method keeps fixtures uncommitted and invisible to the Kafka listener running on another thread. Furthermore, end-of-method test rollback cannot roll back Kafka records. To test **real cross-thread flows**, commit fixtures before publishing.

### 10.4. Container Lifecycle and Spring Context Must Be Compatible

With `static @Container`, the Testcontainers Jupiter extension starts/stops containers with the class lifecycle. Spring may cache `ApplicationContext` across classes sharing equivalent configurations; if a cached context is reused after a container stops or changes its mapped port, clients/datasources point to dead endpoints. A real suite must ensure:

- Class-specific contexts or shared containers outliving every context using them;
- Distinguishing dynamic properties/bean configurations across classes;
- Justified `@DirtiesContext` when a context genuinely cannot be reused;
- Never assuming Testcontainers wipes rows between test methods automatically.

### 10.5. Consumer Readiness on a Fresh Kafka Group

A newly created consumer group may still be starting up/rebalancing when the publisher sends a message. `auto-offset-reset=earliest` on a fresh topic prevents missing records lacking committed offsets, though it does not substitute for readiness checks in ordering/latency-sensitive scenarios. For this correctness test, we await final DB state with a finite timeout; when testing exact assignment behavior, wait for partitions via Spring Kafka listener container registry or Kafka Admin/consumer group metadata before publishing.

### 10.6. Never Assume One Docker Image Tag Fits Every Version

Pin PostgreSQL/Kafka images, JDK, Spring Kafka/Testcontainers versions, and migrations in your pipeline. Example tags may need adjustment for your runtime; verify image compatibility with the pinned Testcontainers module. Record exact versions for CI reproducibility—never use wildcard `latest`.

## 11. Happy Path End-to-End Test: All the Way to Committed Loyalty Points

Inside `OrderConfirmedFlowIT` from section 10, add this test:

```java
import java.util.UUID;
import org.apache.kafka.clients.producer.RecordMetadata;
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

@Test
void confirmedOrderIsPublishedConsumedAndCreditedOnce() {
    UUID eventId = confirmations.confirm(orderId);

    String orderStatus = jdbc.queryForObject("""
            SELECT status FROM orders WHERE id = ?
            """, String.class, orderId);
    assertThat(orderStatus).isEqualTo("CONFIRMED");

    Long outboxCount = jdbc.queryForObject("""
            SELECT count(*) FROM order_outbox
            WHERE event_id = ? AND order_id = ?
            """, Long.class, eventId, orderId);
    assertThat(outboxCount).isEqualTo(1L);

    Long unpublished = jdbc.queryForObject("""
            SELECT count(*) FROM order_outbox
            WHERE event_id = ? AND published_at IS NULL
            """, Long.class, eventId);
    assertThat(unpublished).isEqualTo(1L);

    RecordMetadata brokerAck =
            publisher.publishOne(eventId);
    assertThat(brokerAck.topic()).isEqualTo(TOPIC);
    assertThat(brokerAck.partition())
            .isGreaterThanOrEqualTo(0);
    assertThat(brokerAck.offset())
            .isGreaterThanOrEqualTo(0L);

    await("loyalty effect of event " + eventId)
            .atMost(Duration.ofSeconds(20))
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                Long ledger = jdbc.queryForObject("""
                        SELECT count(*)
                        FROM points_ledger
                        WHERE event_id = ?
                          AND order_id = ?
                          AND customer_id = ?
                          AND delta_points = 40
                        """, Long.class,
                        eventId, orderId, customerId);
                assertThat(ledger).isEqualTo(1L);

                Long balance = jdbc.queryForObject("""
                        SELECT points_balance
                        FROM customers
                        WHERE id = ?
                        """, Long.class, customerId);
                assertThat(balance).isEqualTo(140L);
            });

    Long published = jdbc.queryForObject("""
            SELECT count(*) FROM order_outbox
            WHERE event_id = ? AND published_at IS NOT NULL
            """, Long.class, eventId);
    assertThat(published).isEqualTo(1L);
}
```

### 11.1. Meaning of Each Assertion

| Oracle | Real Boundary Verified |
|---|---|
| `orders.status = CONFIRMED` | Business service and PostgreSQL commit. |
| One outbox row matching `eventId`/`orderId` | Atomic business event intent. |
| Outbox pending before publish | Does not assume publishing happened magically before trigger. |
| `RecordMetadata(topic, partition, offset)` | Kafka producer serializer/network/broker ACK. |
| `points_ledger` matching event/customer/order/amount | Listener + DB transaction applied the event. |
| `points_balance = 140` | Final business side effect is right (not just handler invocation). |
| `published_at IS NOT NULL` | Publisher wrote marker post-ACK. |

**Important:** ledger and balance assertions run inside the same `untilAsserted` loop. The consumer must commit before the test passes. Asserting only `published_at` would miss a consumer that never ran.

### 11.2. Why Not Assert Immediately After `publishOne`?

`KafkaTemplate.send(...).get()` confirms broker ACK; the listener runs on another thread and may not have received/processed the record yet. Reading balance right after ACK can still see `100` even when the system works perfectly.

**Avoid:**

```java
publisher.publishOne(eventId);
Thread.sleep(500);
assertThat(balance(customerId)).isEqualTo(140);
```

Replace with a bounded await on the business predicate. When the consumer is fast, the test finishes quickly; when broken, the test fails after the deadline with diagnostics. `Thread.sleep` guarantees no ordering between broker ACK and consumer DB commit.

### 11.3. Why Must Count Assertions Filter by Exact IDs?

If a test asserts `SELECT count(*) FROM points_ledger > 0`, a leftover ledger row from a prior test passes the test even when the current event failed to process. Always filter by `eventId`, `orderId`, `customerId`, and `delta_points`. This enforces both isolation and oracle quality.

### 11.4. What This Test Has Not Yet Concluded

A single-record happy-path test does not prove duplicate safety, DLT handling, multi-broker failover, concurrent consumer rebalances, or external HTTP provider effects. Each claim needs its own scenario with deliberate faults/duplicates.

## 12. Reading the Real Kafka Record: Verifying Wire Key, Payload, and Schema

To verify that serialized data matches expectations, spin up a **probe consumer** with a distinct group—without mocking the producer or calling the listener directly. The probe observes passively while the application consumer keeps running in `GROUP_ID`.

### 12.1. Independent Probe Consumer Pattern

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.springframework.kafka.support.serializer.JsonDeserializer;

static ConsumerRecord<String, OrderConfirmedEvent> findRecord(
        String bootstrapServers,
        String topic,
        UUID expectedEventId) {

    Map<String, Object> props = Map.of(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            bootstrapServers,
            ConsumerConfig.GROUP_ID_CONFIG,
            "probe-" + UUID.randomUUID(),
            ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest",
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

    JsonDeserializer<OrderConfirmedEvent> valueDeserializer =
            new JsonDeserializer<>(
                    OrderConfirmedEvent.class, false);
    valueDeserializer.addTrustedPackages(
            "com.example.orders.events");

    try (KafkaConsumer<String, OrderConfirmedEvent> probe =
                 new KafkaConsumer<>(
                         props,
                         new StringDeserializer(),
                         valueDeserializer)) {
        probe.subscribe(List.of(topic));
        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(15);

        while (System.nanoTime() < deadline) {
            ConsumerRecords<String, OrderConfirmedEvent> batch =
                    probe.poll(Duration.ofMillis(250));
            for (ConsumerRecord<String, OrderConfirmedEvent> item :
                    batch) {
                if (item.value() != null
                        && expectedEventId.equals(
                                item.value().eventId())) {
                    return item;
                }
            }
        }
    }
    throw new AssertionError(
            "Kafka event not observed: " + expectedEventId);
}
```

Test invocation:

```java
@Test
void brokerContainsEventWithExpectedKeyAndJsonContract() {
    UUID eventId = confirmations.confirm(orderId);
    RecordMetadata ack = publisher.publishOne(eventId);

    ConsumerRecord<String, OrderConfirmedEvent> record =
            findRecord(
                    kafka.getBootstrapServers(),
                    TOPIC,
                    eventId);

    assertThat(record.topic()).isEqualTo(TOPIC);
    assertThat(record.partition())
            .isEqualTo(ack.partition());
    assertThat(record.offset()).isEqualTo(ack.offset());
    assertThat(record.key()).isEqualTo(orderId.toString());
    assertThat(record.value().eventId()).isEqualTo(eventId);
    assertThat(record.value().orderId()).isEqualTo(orderId);
    assertThat(record.value().customerId())
            .isEqualTo(customerId);
    assertThat(record.value().awardedPoints()).isEqualTo(40L);
    assertThat(record.value().schemaVersion()).isEqualTo(1);

    await("consumer applied probed event")
            .atMost(Duration.ofSeconds(20))
            .untilAsserted(() ->
                    assertThat(jdbc.queryForObject("""
                            SELECT points_balance
                            FROM customers WHERE id = ?
                            """, Long.class, customerId))
                            .isEqualTo(140L));
}
```

### 12.2. Probe Must Not "Compete" for Events with the App Consumer

Kafka delivers each record across members of a **consumer group**, not globally to a single consumer across the cluster. If the probe reuses the app's **group ID**, Kafka rebalances partitions between probe and listener, altering the flow under test. Use a distinct group for observation so it receives an independent copy tracked by its own offset.

### 12.3. Why Does the Probe Use `earliest` and Filter by Event ID?

The probe is created after the publisher has already sent the event. Using `latest` on a fresh group can skip the already-published record. Using `earliest` reads from the log start, yet shared topics may hold records from other tests—so **filter strictly by `eventId`** rather than asserting "the first record is mine".

### 12.4. Typed JSON Deserializer Does Not Cover Every Wire-Contract Need

Reading a typed record proves consumer JSON aligns with the test's Java type. When protecting **JSON field names, date formats, headers, schema registry subjects**, or cross-language consumers, build a probe with `ByteArrayDeserializer` and inspect raw bytes/headers against Jackson/Avro/Protobuf schemas. Typed deserializers can silently ignore extra fields or permissive mapper defaults.

### 12.5. Do Not Turn the Probe Into the Listener Under Test

The probe proves the record reached the broker with the right payload. It does **not** prove the application's listener processed it; you still must assert final ledger/balance as in test 11. Running the probe and then directly calling `LoyaltyEventListener.on(event)` bypasses the real consumer group and listener container.

## 13. Duplicate/Redelivery: Verifying Side Effects Do Not Double

### 13.1. Resending the Exact Same Logical Event

First complete the positive flow and await committed ledger/balance. Then send the **same event ID/key/payload again**:

```java
import java.util.concurrent.TimeUnit;
import org.springframework.kafka.support.SendResult;

@Test
void redeliveryDoesNotCreditPointsTwice()
        throws Exception {
    UUID eventId = confirmations.confirm(orderId);
    publisher.publishOne(eventId);

    await("first delivery")
            .atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                assertThat(jdbc.queryForObject("""
                        SELECT points_balance FROM customers
                        WHERE id = ?
                        """, Long.class, customerId))
                        .isEqualTo(140L);
                assertThat(jdbc.queryForObject("""
                        SELECT count(*) FROM points_ledger
                        WHERE order_id = ?
                        """, Long.class, orderId))
                        .isEqualTo(1L);
            });

    OrderConfirmedEvent same = new OrderConfirmedEvent(
            eventId, orderId, customerId, 40, 1);

    SendResult<String, OrderConfirmedEvent> duplicateAck =
            kafkaTemplate.send(
                    TOPIC, orderId.toString(), same)
                    .get(10, TimeUnit.SECONDS);

    // Important: do not assert DB immediately after ACK.
    // Wait for the application group to commit offset past the duplicate
    // using the helper in section 13.2.
    awaitGroupCommittedBeyond(
            GROUP_ID,
            duplicateAck.getRecordMetadata());

    assertThat(jdbc.queryForObject("""
            SELECT count(*) FROM points_ledger
            WHERE event_id = ? AND order_id = ?
            """, Long.class, eventId, orderId))
            .isEqualTo(1L);
    assertThat(jdbc.queryForObject("""
            SELECT points_balance FROM customers
            WHERE id = ?
            """, Long.class, customerId))
            .isEqualTo(140L);
}
```

### 13.2. Group Offset Observation Barrier to Prevent False Greens

If you send the duplicate and immediately assert balance is still 140, the test can pass simply because the **listener hasn't processed the duplicate yet**. With `ack-mode=record` and a dedicated group, wait for the committed consumer offset to advance past the duplicate's offset:

```java
import java.time.Duration;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.admin.AdminClientConfig;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.apache.kafka.common.TopicPartition;
import static org.awaitility.Awaitility.await;
import static org.assertj.core.api.Assertions.assertThat;

void awaitGroupCommittedBeyond(
        String groupId, RecordMetadata lastPublished) {

    TopicPartition partition = new TopicPartition(
            lastPublished.topic(),
            lastPublished.partition());

    try (AdminClient admin = AdminClient.create(Map.of(
            AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()))) {

        await("consumer group offset after duplicate")
                .atMost(Duration.ofSeconds(20))
                .pollInterval(Duration.ofMillis(250))
                .untilAsserted(() -> {
                    Map<TopicPartition, OffsetAndMetadata> offsets =
                            admin.listConsumerGroupOffsets(groupId)
                                    .partitionsToOffsetAndMetadata()
                                    .get(3, TimeUnit.SECONDS);
                    OffsetAndMetadata committed =
                            offsets.get(partition);
                    assertThat(committed).isNotNull();
                    assertThat(committed.offset())
                            .isGreaterThan(lastPublished.offset());
                });
    }
}
```

Committed Kafka offsets represent the **next offset to read**, so they must exceed the verified record's offset. This test uses a single partition and dedicated group; with multiple partitions/consumers, target the record's exact `TopicPartition` and correlate clearly.

**Critical limitation:** a committed offset proves the group moved past the record per ACK/recovery policy; it **does not prove business processing succeeded** if an error handler recovered/skipped/DLT'd it. Therefore combine offset checks with ledger, balance, and DLT/error metric assertions. For duplicate tests, the desired business outcome is **no second increment**; the offset barrier ensures redelivery was actually observed rather than passing prematurely.

### 13.3. Can a Test Probe Replace the Offset Barrier?

A test listener observer could record `processedAttempt(eventId)` after transaction commit via `TransactionSynchronization`, and the test awaits attempt count = 2. Yet placing the observer before commit counts attempts even on DB rollbacks, and swapping the real listener for a fake probe loses fidelity.

Pick a barrier suited to your architecture: committed group offset, after-commit instrumentation, or explicit processed-event markers. Each proves a specific scope.

### 13.4. What About a Different Event ID for the Same Order?

`points_ledger.order_id UNIQUE` serves as the last line of defense if the outbox/publisher mistakenly generates a new event ID for an already-confirmed order. An extended test can send `eventId2` with the old `orderId`, await group offset progress, and assert balance remains 140 and ledger count remains 1. Monitoring should still alert because **two event IDs** for one business operation is an anomaly, not something to ignore silently.

## 14. Fault Injection: Breaking Each Boundary Without Corrupting Business Effects

An integration test covering only the happy path misses the worst failures in event-driven systems: broker ACK received before outbox marking, consumer DB commit followed by crash before offset commit, or ledger insert followed by failed balance update.

### 14.1. Simulating the Crash Window After Broker ACK, Before Outbox Marker

In `publishOne` (section 7), Kafka ACKs before `published_at` updates. To reproduce **"outbox still pending even though broker received the event"** deterministically, reset the marker **only in test-owned database rows** and invoke the publisher again:

```java
@Test
void pendingOutboxCanBeRepublishedWithoutDoubleCredit()
        throws Exception {
    UUID eventId = confirmations.confirm(orderId);
    publisher.publishOne(eventId);

    await("first credit")
            .atMost(Duration.ofSeconds(20))
            .untilAsserted(() ->
                    assertThat(jdbc.queryForObject("""
                            SELECT points_balance FROM customers
                            WHERE id = ?
                            """, Long.class, customerId))
                            .isEqualTo(140L));

    // Fault setup: represents the state where the process ACKed the broker
    // yet the marker has not committed. Does not simulate a real crash.
    jdbc.update("""
            UPDATE order_outbox
            SET published_at = NULL
            WHERE event_id = ?
            """, eventId);

    RecordMetadata again = publisher.publishOne(eventId);
    awaitGroupCommittedBeyond(GROUP_ID, again);

    assertThat(jdbc.queryForObject("""
            SELECT count(*) FROM points_ledger
            WHERE order_id = ?
            """, Long.class, orderId))
            .isEqualTo(1L);
    assertThat(jdbc.queryForObject("""
            SELECT points_balance FROM customers
            WHERE id = ?
            """, Long.class, customerId))
            .isEqualTo(140L);
}
```

This is a **state-based recovery simulation**: the test constructs the DB state following a crash window rather than literally killing the process at the exact nanosecond. Infrastructure crash/failover tests require controlled fault hooks/network proxies/process orchestration in a separate suite. The key assertion remains: **the same `eventId` is resent, reprocessed by the consumer, and ledger/balance do not double**.

### 14.2. Failing the Consumer DB Update After Inserting the Ledger

We can prove both SQL writes in the listener share a real transaction via a deterministic PostgreSQL failure: set balance near `BIGINT` max and add 40, causing numeric overflow on balance update after ledger insert:

```java
import org.springframework.dao.DataAccessException;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Autowired LoyaltyEventListener loyaltyListener;

@Test
void failingBalanceUpdateRollsBackLedgerInsert() {
    long before = Long.MAX_VALUE - 10;
    jdbc.update("""
            UPDATE customers SET points_balance = ?
            WHERE id = ?
            """, before, customerId);

    UUID eventId = UUID.randomUUID();
    OrderConfirmedEvent event =
            new OrderConfirmedEvent(
                    eventId, orderId, customerId, 40, 1);

    assertThatThrownBy(() -> loyaltyListener.on(event))
            .isInstanceOf(DataAccessException.class);

    assertThat(jdbc.queryForObject("""
            SELECT count(*) FROM points_ledger
            WHERE event_id = ?
            """, Long.class, eventId))
            .isZero();
    assertThat(jdbc.queryForObject("""
            SELECT points_balance FROM customers
            WHERE id = ?
            """, Long.class, customerId))
            .isEqualTo(before);
}
```

**State this test's boundary explicitly:** it invokes the listener bean via the Spring proxy to test **real DB transactions and SQL**, **without traversing Kafka** on this call. Tests 11–13 prove producer/broker/listener; test 14.2 adds rollback proof when the final DB step fails. If the project uses different transaction proxy/AOP rules, confirm `LoyaltyEventListener` is injected as a real proxied bean and rollback occurs.

SQLSTATE `22003` typically occurs in PostgreSQL when addition overflows `BIGINT`; Spring may translate it into different `DataAccessException` subtypes depending on driver/version. Never tie tests to arbitrary driver message strings when the contract is DB rollback; to check SQLSTATE, inspect the cause chain.

### 14.3. What If Outbox Insert Fails?

To prove the confirmation transaction:

1. Create a committed `NEW` order.
2. Use a fault hook/test configuration **scoped strictly to this test** to fail outbox insert (e.g., deliberate constraint conflict).
3. Call `OrderConfirmationService.confirm` via the Spring bean and expect an exception.
4. Query committed `orders.status`: still `NEW`.
5. Query `order_outbox` for the order: zero committed rows.
6. No Kafka record emitted, because the publisher must never read uncommitted outbox rows.

Never create a `TRIGGER` on a shared DB for all tests and forget to drop it; subsequent tests will break. If using a PostgreSQL trigger/fault function, confine it to a dedicated schema/container and clean up reliably. Test-specific fault hooks between UPDATE and INSERT work too, provided core production logic never depends on test frameworks.

### 14.4. Kafka Unavailable Is Not Simply "Send Returns False"

`KafkaTemplate.send` is asynchronous; errors can happen during serialization, future completion, timeouts, or broker metadata/authorization failures. The publisher must **never mark outbox published** without receiving the contracted ACK. Infrastructure tests can use a network proxy dropping Kafka traffic or a dedicated broker container lifecycle—never stop a shared broker container while other tests' consumers point at it.

When a timeout occurs, **broker outcome can be ambiguous**: the record may have appended while the ACK dropped/delayed. The proper response remains retrying with the stable event ID and consumer idempotency, never assuming "timeout = Kafka definitely did not receive it".

## 15. Poison Messages, Retries, DLT, and Offset Completion Policies

### 15.1. Distinguishing Transient vs. Unprocessable Failures

| Error | Example | Typically Appropriate Policy |
|---|---|---|
| Transient database | Connection timeout/lock conflict | Bounded retry, backoff, metrics. |
| Transient broker | Broker temporarily unavailable | Retry producer/consumer per policy without losing outbox intent. |
| Business precondition | Missing customer, invalid order | Stop/investigate or DLT; never retry infinitely. |
| Unsupported schema version | `schemaVersion=99` | Explicit DLT/version handling. |
| Malformed JSON | Cannot deserialize record | `ErrorHandlingDeserializer` and proper error handler. |
| Valid duplicate event | Same event ID/order already handled | Consumer no-ops cleanly; offset advances, zero new effects. |

### 15.2. Sample Error Handler for **Deserializable** Errors

When a consumer receives a valid object with an unsupported `schemaVersion`, you can pair `DefaultErrorHandler` with `DeadLetterPublishingRecoverer` and a bounded backoff:

```java
import org.apache.kafka.common.TopicPartition;
import org.springframework.context.annotation.Bean;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Bean
DefaultErrorHandler orderEventErrorHandler(
        KafkaTemplate<String, OrderConfirmedEvent> kafka) {
    DeadLetterPublishingRecoverer recoverer =
            new DeadLetterPublishingRecoverer(
                    kafka,
                    (record, failure) ->
                            new TopicPartition(
                                    record.topic() + ".DLT",
                                    record.partition()));
    return new DefaultErrorHandler(
            recoverer, new FixedBackOff(200L, 2L));
}
```

This is an **illustrative configuration** for a dedicated application context/test profile targeting the DLT scenario, paired with `it.orders.confirmed` and `it.orders.confirmed.DLT` topics having matching partition counts. Never inject a new handler blindly into a suite governed by a different policy; exact retry counts/recovery/offset commits depend on Spring Kafka version and configuration.

### 15.3. DLT Tests Must Go Beyond "Threw Exception"

For an event with `schemaVersion=99`, the acceptance contract might be:

```text
Given: customer=100 points, no ledger for event E
When: Kafka receives OrderConfirmedEvent E with schemaVersion 99
Then:
  listener rejects it
  error handler retries according to configured policy
  DLT topic receives E + useful failure metadata
  loyalty ledger has no row for E
  customer balance remains 100
  main consumer group can continue processing healthy records
```

The test must:

1. Send the invalid version to the broker via real `KafkaTemplate`.
2. Use a **separate-group** probe consumer to await the DLT record matching `eventId`.
3. Verify DLT topic, key/payload, and sanitized exception metadata/headers.
4. Query committed DB to confirm **zero** wrong side effects.
5. Publish a new valid event and await final balance/ledger to prove the poison record did not stall the group per policy.

Never just wrap `KafkaTemplate.send` in `assertThrows`: the producer sends the valid object normally; the version error arises **inside the consumer**.

### 15.4. Malformed JSON Requires Handling at the Deserializer Layer

If bytes fail to deserialize into `OrderConfirmedEvent`, the listener method is never invoked. A plain `DefaultErrorHandler` may not handle deserializer exceptions as intended unless `ErrorHandlingDeserializer` is configured. With Spring Kafka, wrap an `ErrorHandlingDeserializer` delegate and configure a DLT producer serializer capable of writing raw bytes. Testing malformed bytes is a **separate scenario** from a deserializable unsupported `schemaVersion`; never conflate them.

### 15.5. DLT Is Not a Trash Bin That Lets Tests Pass Automatically

If an error handler recovers by routing to DLT and committing the offset, happy-path tests must fail when the side effect never appears despite the Kafka group offset advancing. Production requires alerts/reconciliation/operational handling for DLTs; never treat landing in a DLT as completed business work.

### 15.6. Why Wait Until a Terminal State?

In async tests, querying the DB right after sending an invalid event and observing no ledger row **does not prove** the system rejected it; the event may simply not have reached the listener yet. Wait for the DLT/attempt probe/consumer offset per policy before asserting absence of side effects. This avoids false positives in negative tests.

## 16. Kafka Offsets, Transactions, and Ordering: What Needs Separate Testing?

### 16.1. Producer ACK, Consumer Offset, and Business Commit Are Three Distinct Signals

```text
Producer ACK:
  Kafka accepted record under producer acks policy.

Consumer group committed offset:
  Group has advanced past record according to listener/error handler policy.

Business side effect committed:
  PostgreSQL ledger/balance actually changed as contract requires.
```

Never substitute the first two signals for the last one. A consumer can ACK/recover a record without creating a ledger row due to business/schema errors; a producer can ACK before any consumer starts.

### 16.2. Ordering by Aggregate and Partition

Setting Kafka key = `orderId` causes the partitioner to route events for the same order consistently while topic partition counts remain fixed. However:

- Different orders land on different partitions with no global order.
- Increasing partition count changes key-to-partition mappings.
- Producer retries/concurrency/transaction settings affect ordering guarantees.
- Listener concurrency and downstream async work can finish application side effects out of poll order.

When contracts require version ordering, include an event version/sequence and guard DB updates with monotonic version predicates. Never just sort projection queries with `ORDER BY` and claim events processed in order.

### 16.3. Rebalances and Restarts Cannot Be Tested by Calling the Listener Directly

To verify rebalancing:

1. Run a consumer group with at least two listener instances and a multi-partition topic.
2. Publish events with known keys.
3. Start/stop one instance in a controlled way.
4. Await reassignment/offset progress without fixed sleeps.
5. Assert each logical event applies at most once in the ledger.

This test is expensive and complex; reserve it for dedicated suites. **Never** run it against a singleton broker/listener and claim multi-consumer rebalancing was verified.

### 16.4. End-to-End "Exactly-Once" Is Not a Property of a Single Annotation

Local `@Transactional` spans PostgreSQL only. Kafka producer transactions cover Kafka logs/consumer offsets when configured with a Kafka processing topology, yet never span DBs or HTTP providers automatically. Achieving **non-duplicated business effects** requires unique operation identities, transactional writes, and idempotent consumers; preserving intent requires an outbox or a distributed design whose boundaries and risks are explicitly proven.

### 16.5. Observing Duplicates Is Not Automatically a Bug

At-least-once delivery can send event E twice and invoke the consumer twice. What is buggy is crediting 40 twice when the contract permits one reward. Tests should distinguish:

```text
Broker records for E:       may be 1 or more (attempts)
Listener attempts for E:    may be 1 or more (attempts)
points_ledger rows for O:   exactly 1 (business effect)
Customer balance delta:     exactly +40 (business effect)
```

Avoid asserting `Kafka record count == 1` in fault tests when the design explicitly supports at-least-once redelivery. Meanwhile, if architecture demands avoiding duplicates during normal operation, test publisher claim/leasing in a separate efficiency/concurrency test.

## 17. Extension: Final Side Effect Is an HTTP Notification

In the core exercise, the final side effect is a **committed ledger and balance** in PostgreSQL. If the system must also send an email/notification via an HTTP provider, add an out-of-database boundary:

```mermaid
flowchart LR
    K[("Kafka")] --> L["Loyalty consumer"]
    L --> DB[("PostgreSQL TX: ledger + balance + notification_outbox")]
    DB --> D["Notification dispatcher"]
    D --> H[("HTTP fake provider")]
    H --> J["JUnit request journal + effect ledger"]
```

### 17.1. Never Call HTTP Inside the Balance-Updating Transaction

If the listener calls the HTTP provider and the DB transaction then rolls back, the provider may already have sent the notification. Kafka redelivery will send another. Instead, insert a **`notification_outbox` intent inside the same DB transaction as ledger/balance**, and let a separate HTTP dispatcher deliver committed intents with a stable idempotency key.

Extended schema:

```sql
CREATE TABLE notification_outbox (
    event_id UUID PRIMARY KEY
        REFERENCES points_ledger(event_id),
    order_id UUID NOT NULL REFERENCES orders(id),
    customer_id UUID NOT NULL REFERENCES customers(id),
    kind VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    delivered_at TIMESTAMPTZ
);
```

After inserting the ledger and updating the balance, inside the **same transaction**, add:

```java
jdbc.update("""
        INSERT INTO notification_outbox (
            event_id, order_id, customer_id,
            kind, created_at, delivered_at)
        VALUES (?, ?, ?, 'POINTS_AWARDED', ?, NULL)
        ON CONFLICT (event_id) DO NOTHING
        """,
        event.eventId(), event.orderId(),
        event.customerId(),
        Timestamp.from(clock.instant()));
```

**Test adjustments before using this extension:** migrations must add the new table, the consumer must execute this insert, and cleanup must delete `notification_outbox` before `points_ledger`. This is an **integration variant**, not automatically included in the core schema/harness of sections 4 and 10.

### 17.2. Keep the HTTP Client Real, Fake the Provider at the Socket Boundary

Example dispatcher (abbreviated; requires matching bean/client configuration):

```java
public void sendPointsAwarded(
        UUID eventId, UUID orderId, UUID customerId) {
    http.post()
            .uri("/v1/notifications")
            .contentType(MediaType.APPLICATION_JSON)
            .header("Idempotency-Key",
                    "points-awarded:" + eventId)
            .body(Map.of(
                    "orderId", orderId.toString(),
                    "customerId", customerId.toString(),
                    "kind", "POINTS_AWARDED"))
            .retrieve()
            .toBodilessEntity();

    jdbc.update("""
            UPDATE notification_outbox
            SET delivered_at = ?
            WHERE event_id = ?
              AND delivered_at IS NULL
            """,
            Timestamp.from(clock.instant()), eventId);
}
```

Tests with MockWebServer/WireMock must keep real `RestClient`/Jackson/HTTP calls and assert:

```text
HTTP method = POST
Path = /v1/notifications
Content-Type = application/json
Idempotency-Key = points-awarded:<eventId>
JSON orderId/customerId/kind match
Provider response 202
notification_outbox.delivered_at NOT NULL after ACK
```

### 17.3. HTTP Retries Still Require Provider Idempotency

If the provider applies the effect and the response drops, the dispatcher resends the same request. A fake HTTP server can track a business-effect ledger by `Idempotency-Key`, returning 503 on the first attempt and 202 on the second. Tests await **both requests completing**, asserting `attempts=2` yet `logical notification effect=1`. Sending an `Idempotency-Key` header alone does not guarantee the live provider deduplicates—verify with contract/sandbox tests when critical.

### 17.4. Define "Sent" vs. "Received" Clearly

HTTP 202 usually means the provider **accepted** the request, not that the user received the email/SMS. If the business contract requires delivered/opened callbacks, verify those callbacks/status queries separately rather than treating `notification_outbox.delivered_at` as end-user delivery proof when it only records provider acceptance.

## 18. Extending to the HTTP/API Gate: Never Equate Response with Async Completion

Test 11 calls `OrderConfirmationService` directly to focus on producer → broker → consumer. To cover API binding, validation, authentication, and response formatting, add an HTTP controller:

```java
import java.util.Map;
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderConfirmationService confirmations;

    OrderController(OrderConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @PostMapping("/{orderId}/confirm")
    ResponseEntity<Map<String, String>> confirm(
            @PathVariable UUID orderId) {
        UUID eventId = confirmations.confirm(orderId);
        return ResponseEntity.accepted().body(
                Map.of("eventId", eventId.toString()));
    }
}
```

### 18.1. Assert the Response, Then Await the Business Effect

```java
@Autowired MockMvc mockMvc;

@Test
void httpConfirmationEventuallyCreditsCustomer()
        throws Exception {
    MvcResult response = mockMvc.perform(
            post("/orders/{id}/confirm", orderId))
            .andExpect(status().isAccepted())
            .andExpect(jsonPath("$.eventId").isNotEmpty())
            .andReturn();

    String body = response.getResponse()
            .getContentAsString();
    UUID eventId = UUID.fromString(
            new ObjectMapper().readTree(body)
                    .path("eventId").asText());

    // Scheduler is intentionally disabled for this test flow.
    publisher.publishOne(eventId);

    await("HTTP to final points")
            .atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                assertThat(jdbc.queryForObject("""
                        SELECT status FROM orders WHERE id = ?
                        """, String.class, orderId))
                        .isEqualTo("CONFIRMED");
                assertThat(jdbc.queryForObject("""
                        SELECT count(*) FROM points_ledger
                        WHERE event_id = ?
                        """, Long.class, eventId))
                        .isEqualTo(1L);
                assertThat(jdbc.queryForObject("""
                        SELECT points_balance
                        FROM customers WHERE id = ?
                        """, Long.class, customerId))
                        .isEqualTo(140L);
            });
}
```

This snippet requires `@AutoConfigureMockMvc`, Spring MVC Test dependencies, and imports for `MockMvc`/`MvcResult`/`ObjectMapper`/`post`/`status`/`jsonPath`. If the Spring Security filter chain enforces auth, pass an appropriate valid principal/token—never misinterpret `401`/`403` as a Kafka failure.

### 18.2. When Do You Need a Real HTTP Socket?

`MockMvc` exercises the servlet/filter/controller stack in-JVM without opening a real HTTP socket. To verify the embedded server, connection handling, or proxy headers, use `@SpringBootTest(webEnvironment=RANDOM_PORT)` and a real HTTP client hitting the mapped port. The Kafka/DB pipeline behind it stays real, and final-effect assertions stay identical.

### 18.3. Does the HTTP Status Represent **Acceptance** or **Completion**?

In an async architecture, `202 Accepted` fits when the endpoint only guarantees order/outbox commit and the rest follows asynchronously. Never return `200 Points credited` before consumer DB commit if the contract demands "points already awarded". Tests should assert:

- The response reflects what **actually happened at return time**;
- Subsequently, via the broker, the consumer eventually produces the business effect;
- Terminal consumer failures surface via state/monitoring rather than forever claiming workflow success.

### 18.4. Security and Tenant Isolation Are Also Integration Boundaries

If user A must not confirm tenant B's order, API tests must verify authorization before any event is created. Rejected requests must leave `orders`/`outbox`/`ledger` untouched. Never query directly with a client-supplied `tenantId` when tenant identity must come from the authenticated principal.

## 19. Concurrency: Two Confirmations, One Outbox Event, One Points Award

A system with multiple API replicas can receive two concurrent confirm requests for the same order. `SELECT ... FOR UPDATE` + status guard + unique outbox order key enforce single confirmation.

### 19.1. Controlled Concurrency Test Across Two Real Transactions

Inside `OrderConfirmedFlowIT`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

@Test
void simultaneousConfirmationsCreateOnlyOneOutboxEvent()
        throws Exception {

    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    Callable<UUID> confirm = () -> {
        ready.countDown();
        if (!start.await(10, TimeUnit.SECONDS)) {
            throw new AssertionError("Gate not reached");
        }
        return confirmations.confirm(orderId);
    };

    try {
        Future<UUID> a = pool.submit(confirm);
        Future<UUID> b = pool.submit(confirm);
        assertThat(ready.await(10, TimeUnit.SECONDS))
                .isTrue();
        start.countDown();

        List<UUID> successes = new ArrayList<>();
        int expectedConflicts = 0;

        for (Future<UUID> future : List.of(a, b)) {
            try {
                successes.add(future.get(20, TimeUnit.SECONDS));
            } catch (java.util.concurrent.ExecutionException e) {
                if (e.getCause() instanceof IllegalStateException) {
                    expectedConflicts++;
                } else {
                    throw e;
                }
            }
        }

        assertThat(successes).hasSize(1);
        assertThat(expectedConflicts).isEqualTo(1);

        UUID eventId = successes.get(0);
        assertThat(jdbc.queryForObject("""
                SELECT count(*) FROM order_outbox
                WHERE order_id = ?
                """, Long.class, orderId))
                .isEqualTo(1L);

        publisher.publishOne(eventId);

        await("one reward after concurrent confirm")
                .atMost(Duration.ofSeconds(20))
                .untilAsserted(() ->
                        assertThat(jdbc.queryForObject("""
                                SELECT points_balance
                                FROM customers WHERE id = ?
                                """, Long.class, customerId))
                                .isEqualTo(140L));
    } finally {
        start.countDown();
        pool.shutdownNow();
        assertThat(pool.awaitTermination(
                10, TimeUnit.SECONDS)).isTrue();
    }
}
```

**Oracle goal:** exactly one confirm request is accepted by business logic—not two succeeding requests that happen to leave one event by luck. Production controllers may map conflicts to `409`/`412` per contract; in this service test, the expected exception is `IllegalStateException`.

### 19.2. Why Must the Barrier Sit Before the DB Lock?

If both workers waited on a barrier **after** `SELECT FOR UPDATE` on the same order, worker B would block before reaching the barrier while worker A holds the lock waiting for B—deadlocking the test itself. Place the start gate **before** calling `confirm` so both race into the lock; PostgreSQL serializes row access.

### 19.3. Pool Size Must Not Turn the Test Into Fake Serialization

If the pool holds only one connection, one worker acquires it while the other waits outside; the test sees one success/one conflict without truly overlapping transactions as intended. For lock-contention proof, size the pool adequately and optionally inspect distinct PostgreSQL `pg_backend_pid()` values while both transactions hold connections.

### 19.4. Execution Timing Is Not a Pass/Fail Condition

Never assert worker A always wins, or that confirmation finishes within 35 ms on all CI nodes. The valid outcome is "whichever worker wins, only one business operation succeeds"; finite deadlines to prevent hangs are harness guards, not business invariants.

## 20. Controlling Time for Stable Tests While Keeping Real DB and Broker

### 20.1. Application Business Clock

`Clock.fixed(FROZEN, ZoneOffset.UTC)` in the harness makes `created_at`/`applied_at` reproducible. We can assert:

```java
Instant outboxCreated = jdbc.queryForObject("""
        SELECT created_at FROM order_outbox
        WHERE event_id = ?
        """,
        (rs, row) ->
                rs.getTimestamp("created_at").toInstant(),
        eventId);
assertThat(outboxCreated).isEqualTo(FROZEN);
```

A fake clock controls only timestamps **read by the application from `Clock`**; it does not freeze Kafka broker timestamps, PostgreSQL `now()`, or network timeouts. Here the service/consumer read `Clock` for business timestamps while network/async waiting uses real elapsed time and bounded waits.

### 20.2. Eventual Consistency Requires Predicate Waiting

Consumers receive Kafka events asynchronously. Use:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(readCommittedBalance(customerId))
            .isEqualTo(140L));
```

`readCommittedBalance` is a helper querying a fresh DB read or `JdbcTemplate` free of stale snapshots. Never guess listener commit with `Thread.sleep`. If using JPA, avoid stale entities sitting in the test transaction's first-level cache after producer/consumer commits on other threads.

### 20.3. Layered Timeouts

| Layer | Illustrative Example | Role |
|---|---|---|
| Kafka producer send future | 10 s | Avoid waiting forever for ACK. |
| Consumer group offset query | 3 s per poll | Avoid hanging AdminClient APIs. |
| Awaitility final effect | 20 s | Business predicate must converge within integration test budget. |
| Future/latch concurrency | 10–20 s | Prevent test harness deadlocks. |
| JDBC statement/connection timeout | Per scenario | Prevent infinite DB waits. |
| JUnit/CI task timeout | Longer than inner reasonable budgets | Protect the whole suite when code hangs. |

Numbers are **examples**, not production SLOs. Tune test timeouts to CI resource budgets; never stretch them indefinitely just to mask schema/topic/consumer bugs.

### 20.4. Readiness Is Not Just an Open Port

PostgreSQL can accept TCP before migrations finish; Kafka can accept TCP before topics/consumer groups are ready. Design Testcontainers wait strategies, `KafkaAdmin` topic creation, and listener readiness around the actions being tested. If a producer sends before a new group is ready, `earliest` recovers it, yet tests should understand these semantics rather than relying on lucky timing when contracts expect immediate post-startup delivery.

### 20.5. When Is Virtual Time Useful?

Reactor `StepVerifier.withVirtualTime` helps pure Reactor retry/delay pipelines with virtualized schedulers; it **does not** control PostgreSQL transactions, Kafka Testcontainers, or HTTP sockets. For this lesson's real flow, use a fixed business `Clock` + bounded real `await`. Never advance a virtual scheduler expecting a real broker process to finish.

## 21. Fixture Ownership and Isolation When Running Full Suites or in Parallel

### 21.1. Dedicated Fixtures per Business Operation

Each test should generate:

```text
testRunId          = Unique UUID per CI job (if needed)
customerId         = Unique UUID per test
orderId            = Unique UUID per test
eventId            = Service-generated UUID upon confirm
topic              = Per class/suite when needed
consumerGroupId    = Per class/suite when needed
external key       = Namespaced by eventId/orderId
```

Tests **never need hardcoded UUIDs** to be repeatable. They read and clean up by the exact UUIDs they created. Using a fixed `orderId=000...001` across methods causes unique violations or false passes from leftover ledger rows when repeated or parallelized.

### 21.2. Foreign-Key-Ordered Cleanup

For the core schema:

```text
points_ledger (references orders/customers) -> DELETE first
order_outbox (references orders/customers)  -> DELETE second
orders (references customers)               -> DELETE third
customers                                   -> DELETE last
```

If enabling the notification outbox extension in section 17, delete `notification_outbox` **before** `points_ledger` because it references the ledger's `event_id`.

### 21.3. Never Clean Data While the Listener Is Still Processing

A test that publishes an event and immediately deletes customer/order in `@AfterEach` can trigger FK failures, retries/DLTs in the running listener, or pollute the next test's state. Therefore:

- Wait for the final committed effect **and** group offset/barrier completion when needed;
- Prevent background publishers/schedulers from touching test fixtures after teardown;
- Stop/cancel custom executors before cleanup;
- Clean up by owned IDs, never `TRUNCATE` shared tables;
- On timeout before terminal state, preserve diagnostics and isolate/cancel workers before deleting rows.

Never rely on `@Transactional` test rollback to clean up Kafka side effects; appended broker records do not roll back with the test transaction.

### 21.4. Kafka Topics and Groups Are Shared Resources

- One class owning one `KafkaContainer`: a fixed topic `it.orders.confirmed` inside the class is straightforward.
- When sharing a `KafkaContainer` across classes, namespace topics/groups or filter by event IDs.
- A new group with `earliest` can consume older records on a shared broker; a unique group alone **is insufficient** if old events on the topic reference rows/schemas in a newer run.
- Never reset offsets or delete a suite-shared topic while another test is using it.
- Probe consumers use a **separate group** and must close via `try-with-resources`; never let a probe steal partitions from the app group.

### 21.5. Spring Context Cache and Testcontainers Lifecycle

Spring's TestContext cache can retain `KafkaTemplate`/`KafkaListener`/`DataSource` pointing at stopped containers if dynamic properties/cache keys diverge from container lifetimes. Track:

- Static container lifetime vs. `ApplicationContext` lifetime;
- `@DynamicPropertySource` suppliers and endpoints at context startup;
- Justified `@DirtiesContext` when shutting down contexts/listeners, never as a substitute for fixture cleanup;
- `KafkaAdmin`/topic creation, consumer startup, Hikari pool shutdown;
- Custom listeners/executors created outside Spring bean lifecycles.

### 21.6. Never Create a Single Mutable Global Fake Clock Across Classes

An immutable `Clock.fixed` is safe per test context. If using a mutable Clock to advance business time, scope its lifecycle per test and prevent parallel methods from mutating each other's time. `Clock.fixed` does not freeze Kafka broker timestamps or `AdminClient` timeouts.

### 21.7. Parallel Tests and Connection Pools

If 4 test classes run in parallel, each running 2 concurrent DB transactions, pool sizes and PostgreSQL `max_connections` must accommodate them; otherwise tests time out from Hikari pool starvation rather than SQL deadlocks. Tune pools/parallelism with measurements of active/pending connections. Use `pg_backend_pid()` when proving workers hold distinct DB sessions.

### 21.8. Run Individually, Reordered, and Repeated

Once an integration flow passes:

1. Run the method alone.
2. Run the entire class against the same `KafkaContainer`.
3. Run the integration suite with shared Spring context/resource topology.
4. Randomize test order with a replayable seed.
5. Enable modest parallelism once fixtures and resources are isolated.
6. Repeat selected scenarios to uncover late writes/races.

If a test passes only in isolation, never "fix" it by raising timeouts or adding `@Order`; find the shared/leaked resource.

## 22. Diagnosing When Producer Succeeds Yet Final Side Effects Never Appear

### 22.1. Asking the Right Question at Each Hop

```mermaid
flowchart TD
    A["Business transaction committed?"] -->|No| A1["Check SQL/FK/rollback/transaction proxy"]
    A -->|Yes| B["Outbox event exists and pending?"]
    B -->|No| B1["Check event creation/migration"]
    B -->|Yes| C["Producer got broker ACK?"]
    C -->|No| C1["Check serializer/topic/bootstrap/ACL/timeouts"]
    C -->|Yes| D["Application consumer receives/deserializes?"]
    D -->|No| D1["Check group/offset/assignment/schema/DLT"]
    D -->|Yes| E["Ledger + balance committed?"]
    E -->|No| E1["Check transaction/constraint/retry/error policy"]
    E -->|Yes| F["Final business effect confirmed"]
```

### 22.2. Symptom and Evidence Matrix

| Symptom | Causes to Check | Useful Evidence |
|---|---|---|
| Order CONFIRMED yet no outbox | Writes not in same transaction / insert skipped | SQL logs, transaction boundaries, `orderId`. |
| Outbox pending long, no broker record | Publisher not running or send failing | Publisher logs, topic, bootstrap servers, error type. |
| Kafka producer ACK yet no ledger | Consumer unready, wrong group/topic, deserializer error | Consumer group offsets, listener errors, DLT. |
| Event on broker, listener throws `ClassCastException` | `ValueDeserializer` type mismatch | JSON serde config, type headers, trusted packages. |
| Ledger inserted then balance unchanged | Transaction rollback or update=0, stale cache | SQLSTATE, fresh DB query, customer ID. |
| Balance increased by 80 instead of 40 | Non-idempotent duplicate processing | Event IDs, ledger rows, unique constraints, retries. |
| One ledger row yet balance increased twice | Balance update ran outside insert-won guard | SQL branch, transaction code, affected row counts. |
| `published_at` set yet no ledger | Publisher ACK is not consumer commit | `RecordMetadata`, listener status, DLT/offsets. |
| Group offset past record yet effect missing | Error handler skip/DLT or listener bug | Error handler policy, DLT record, DB transaction. |
| Awaitility times out even though DB has row | Wrong predicate/tenant ID, JPA cache, stale replica | Fresh JDBC query, exact IDs, replica lag. |
| Duplicate test passes too fast | Asserted before replay reached listener | Committed group offset > duplicate offset / after-commit probe. |
| Fails only in CI | Broker readiness, resource contention, container lifecycle | Versions, Docker logs, Hikari metrics, consumer assignment. |
| HTTP side effect duplicated despite single ledger | Dispatcher retried after unknown outcome, non-idempotent provider | Request journal, stable key, provider effect ledger. |

### 22.3. Structured Logs Without Sensitive Data Exposure

Emit consistent correlation fields at each hop:

```text
eventId=<uuid>
orderId=<uuid>
customerId=<test-only uuid>
topic=<topic> partition=<n> offset=<n>
consumerGroup=<group>
schemaVersion=<n>
outboxState=PENDING|PUBLISHED
ledgerApplied=true|false
balanceDelta=<points>
errorClass=<exception type>
sqlState=<if available>
elapsedMs=<duration>
```

With production data, order/customer IDs can be PII/linkable identifiers; mask/hash them and restrict log access. Never write Kafka credentials, JWTs, payment tokens, API keys, or raw sensitive payloads into CI artifacts.

### 22.4. SQLSTATE Is Not a Kafka Error Code

PostgreSQL returning `23505` (unique conflict), `23503` (FK violation), `22003` (numeric overflow), or `40P01` (deadlock) is a DB error. Producer `TimeoutException`/`SerializationException` or consumer deserialization failures belong to Kafka/serde. Never catch everything as "temporary broker lag"; doing so hides bugs and can retry poison events forever.

### 22.5. Distinguishing Producer Timeout from Confirmed Broker Non-Delivery

A producer timeout can leave an ambiguous outcome: the broker appended the record while the ACK dropped. The outbox stays pending so resends use the same `eventId`. Never conclude from a timeout that "Kafka has no record". In production, metrics/offsets/probes/reconciliation clarify state, while business idempotency remains the primary defense.

### 22.6. Preserving First Failure on Flaky Tests

If a run fails once and passes on JUnit retry:

- Preserve the first failure stack trace, seed, and fixture IDs;
- Save Kafka broker/consumer logs and outbox/ledger snapshots;
- Inspect background jobs, context caches, and topic/group offsets;
- Replay with identical versions and test order;
- Never treat a passing retry as proof a race was fixed.

## 23. CI Strategy for Producer–Consumer Comprehensive Suites

### 23.1. Tiering Execution Time

| Test Layer | Frequency | Boundary | Oracle |
|---|---|---|---|
| Event contract/unit | Every PR | Pure serialization, schema validation, business mapping | JSON fields, `schemaVersion`, arithmetic. |
| PostgreSQL integration | Every PR | Real schema/transactions/unique constraints | Outbox + ledger atomicity. |
| Kafka integration happy + duplicate | Every PR or selective merge gate | Real producer/broker/consumer + DB | Committed effect/offset/dedupe. |
| DLT/poison/fault-recovery | Critical PRs or nightly | Error handler, broker, retries, DB | Terminal state + no wrong effects. |
| Real HTTP adapter fake provider | PR per risk | RestClient/Jackson/HTTP socket | Request journal + accepted marker. |
| Multi-broker/rebalance/chaos | Nightly/release | Topology/failover | Recovery + business invariants. |
| Provider sandbox | Scheduled/release | Real external provider | IAM/auth/idempotency/response semantics. |

### 23.2. Avoid One "Monolith" Suite for Everything

A flow spanning PostgreSQL + Kafka + HTTP gets very slow if every test method spins up fresh containers. Split tests by risk:

- Many fast unit tests for pure logic.
- Focused integration tests guarding DB migrations/transactions.
- Focused tests guarding Kafka broker/serialization/consumer end-to-end.
- Focused tests guarding external adapter wire contracts.
- Contract/sandbox tests for live provider semantics that fakes cannot prove.

Strong coverage comes from **the right boundaries** and fault modes backed by real oracles, not repeating assertions against mocks.

### 23.3. Pin Dependencies and Environments

Pin JDK, Spring Boot/Spring Kafka, Testcontainers versions, PostgreSQL/Kafka images, database migrations, and serializers/schemas. Never use `latest` images in critical gates. Record versions in failure reports; when upgrading Kafka, rerun the full suite to catch policy/config shifts.

### 23.4. Verify Integration Tests Actually Ran

Gradle/Maven tasks may discover `*Test` only and ignore `*IT`; a green build with 0 integration tests executed proves nothing. Inspect JUnit XML/reports to verify:

- Number of executed integration test classes/methods;
- Matching tags/filters and tasks;
- Kafka/PostgreSQL containers actually started;
- Zero tests skipped due to wrong profiles/assumptions;
- Failure artifacts retained after red CI.

### 23.5. Resource Limits When Parallelizing

Kafka, PostgreSQL, Spring contexts, and Docker images consume CPU/RAM/ports. Running too many containers at once slows CI down or causes resource-contention timeouts. Size parallelism to real budgets, keep load/soak tests out of correctness gates, and avoid hardcoded host ports.

### 23.6. Quarantine Flakiness Temporarily Only

If a test is quarantined due to instability, track the first failure and schedule a fix; never delete it permanently because "Kafka tests are flaky". Root causes—shared fixtures, consumer readiness/offsets, missing awaits, resource leaks, or inconsistent timeouts—are all fixable.

## 24. Anti-Patterns: Paths That Look Complete Yet Prove Zero Side Effects

1. **Mocking `KafkaTemplate`**, verifying `send` was called, and calling it broker integration.
2. **Mocking `@KafkaListener`**, invoking the handler directly, and calling it Kafka consumer integration.
3. **Asserting producer future success** without querying committed ledger/balance.
4. **Asserting the Kafka topic has any record** without filtering by event ID/key.
5. **Annotating tests `@Transactional`**, keeping fixtures uncommitted and invisible to the listener thread.
6. **Calling `Thread.sleep(1000)`** and assuming the listener finished processing.
7. **Sharing `consumerGroupId` between probe and app**, causing the probe to steal partitions.
8. **Probe starting with `latest` after publish**, silently missing the event.
9. **Skipping schema version/JSON contract checks**, deserializing with broken semantics.
10. **Producer generating a new event ID per retry**, breaking consumer event-ID deduplication.
11. **Consumer updating balance before checking duplicates**, crediting points twice.
12. **Putting ledger insert and balance update in separate transactions**, leaving partial effects on error.
13. **Swallowing exceptions in the listener and committing the offset**, silently dropping effects.
14. **Retrying poison events forever**, wedging the consumer group.
15. **Treating DLT routing as business success**, ignoring the missing effect.
16. **Asserting balance stayed right immediately after sending a duplicate**, before the second message was processed.
17. **Treating Kafka offset progress as DB commit proof**, ignoring error handler skips.
18. **Assuming Kafka exactly-once spans PostgreSQL/HTTP**, misreading transaction boundaries.
19. **Calling an HTTP provider inside a DB transaction**, leaving unrollbackable external effects.
20. **Failing to use stable idempotency keys on HTTP retries**, sending duplicate notifications.
21. **Treating HTTP 202 as end-user delivery**, misreading provider semantics.
22. **Hardcoding IDs/topics/groups suite-wide**, causing interference from old records and sibling tests.
23. **`TRUNCATE` cleanup on shared tables**, wiping concurrent tests' data.
24. **Stopping containers while listeners/executors remain active**, throwing connection refused in later tests.
25. **Omitting broker/container versions**, hindering CI failure replay.
26. **Using `@DirtiesContext` to "wipe Kafka/DB state"**, confusing context cache with data cleanup.
27. **Stretching timeouts indefinitely**, masking serializer/schema/consumer bugs.
28. **Running 0 `*IT` tests and marking the gate green**, due to broken test discovery.
29. **Testing only the happy path**, missing duplicates, rollbacks, and terminal errors.
30. **Stubbing fake HTTP servers to return 202 for everything**, without asserting paths/headers/payloads.

## 25. Scenario-Based Practice Exercises

### Scenario A — Producer Succeeds, Consumer Creates No Ledger

The team only has `assertDoesNotThrow(() -> kafkaTemplate.send(...))`. In CI, the producer sends successfully yet the consumer never runs because `@KafkaListener` specifies a misspelled topic.

**Guidance:** keep Kafka Testcontainers, explicitly create the topic, use `send().get()` for metadata, and await committed ledger/balance. With a misspelled topic, the test must fail within a **bounded timeout** preserving logs/consumer group metadata. Never mock the listener to turn it green.

### Scenario B — Event Sent Twice, Loyalty Points Credited Twice

The publisher crashes after broker ACK before updating the outbox marker; upon restart it resends the old `eventId`. The consumer executes `UPDATE balance = balance + 40` every time without a unique ledger guard.

**Guidance:** enforce ledger unique `event_id`/`order_id` and transactional `INSERT ... ON CONFLICT DO NOTHING` before adding points. Test by sending a real Kafka duplicate, awaiting group progress past the second record, and asserting `ledger=1` and `balance=140`.

### Scenario C — Ledger Row Exists, Customer Balance Never Increases

The listener inserts the ledger in transaction A and updates customer balance in transaction B; B fails due to missing customer or overflow.

**Guidance:** wrap both SQL writes in one PostgreSQL transaction; fault-inject update failure after insert and assert ledger rolls back and balance stays unchanged. Never assume transaction behavior from annotations alone.

### Scenario D — Broker ACKs, Then Outbox Marker Update Fails

The event is on Kafka while `published_at` remains `NULL`. The worker reads the pending row and republishes on restart.

**Guidance:** resend with the **same event ID/payload**; consumer idempotency preserves single effect. Test state-based recovery as in section 14, and optionally test controlled process/network crash recovery separately.

### Scenario E — Kafka Test Passes, Yet JSON Schema Is Wrong

In-JVM consumer reads the Java record directly and the team has no raw payload assertions. An external consumer expects `awarded_points`, while the producer emits `awardedPoints`.

**Guidance:** publish an explicit JSON/schema contract and verify raw bytes/schema registry or external consumer contract tests. Typed `JsonDeserializer` tests prove compatibility only with the test's Java type, not all wire expectations.

### Scenario F — DLT Receives Event, Points Are Never Credited

A `schemaVersion=99` message is rejected by the consumer and routed to DLT by the error handler. The team asserts offset progress and concludes the order completed.

**Guidance:** DLT is a terminal **failure/recovery state**, not business success. Test waiting for the DLT `eventId`, asserting zero ledger effects, verifying alerts, and confirming subsequent valid events still process.

### Scenario G — Kafka Listener Cannot See Newly Created Order

A `@Transactional` JUnit test inserts order/outbox and publishes the event before the test transaction commits; the listener thread on another connection cannot see the order.

**Guidance:** commit fixtures before publishing, call the production service via proxy, and avoid wrapping the whole test in rollback. Query committed state from an independent connection.

### Scenario H — Duplicate Test Passes Only Because Consumer Hasn't Processed the Duplicate

The team publishes the second record and immediately checks that balance is still 140. It passes even after modifying the listener to double-credit.

**Guidance:** wait for the committed group offset to advance past the second record or use an after-commit processing probe before asserting effects. Also inspect error-handler skips/DLTs.

### Scenario I — Probe Steals Messages Using the Same Group ID

A test spins up a manual `KafkaConsumer` using the application listener's `GROUP_ID`. Kafka rebalances partitions, starving the app of events intermittently.

**Guidance:** give probes a separate group, use `earliest` when subscribing post-publish, filter by `eventId`, or use a record interceptor/test observer that does not interfere with the production consumer group.

### Scenario J — Two Confirm Requests, Two Outbox Rows

Two API instances concurrently read `status=NEW` and insert events when the service lacks row locks/guards/unique constraints.

**Guidance:** use `SELECT FOR UPDATE`/conditional updates in the transaction plus `UNIQUE(order_id)`. Test two concurrent transactions behind a pre-lock barrier; assert one success, one conflict, `outbox=1`, and accurate final balance.

### Scenario K — Message Ordering Test False-Passes via Sorting

Version 2 update arrives before version 1, overwriting projection state backward. Because the test sorts rows before asserting, it misses the regression.

**Guidance:** test out-of-order event sequences deliberately, guard updates with version predicates, and assert final version never regresses. Kafka key/partition ordering alone does not protect out-of-order downstream async writes.

### Scenario L — Wrong Tenant in Consumer, Yet Ledger Still Has One Row

The listener processes an event pairing tenant B's `customerId` with tenant A's order; asserting only `ledger count=1` passes.

**Guidance:** add tenant-context/relationship validation, assert exact order/customer/tenant IDs in ledger and business effects, and test that unauthorized/mismatched events update nothing. Foreign keys alone do not verify cross-tenant ownership rules.

### Scenario M — HTTP Notification Sent Twice on Provider Timeout

The dispatcher generates a fresh random `Idempotency-Key` on each retry. The provider executes on attempt 1 before dropping the response; attempt 2 fires a second notification.

**Guidance:** derive a stable idempotency key per logical event, back the fake HTTP provider with an effect ledger, wait for both attempts, and assert one logical effect. Live provider sandbox contract testing remains necessary when production relies on provider idempotency.

### Scenario N — Fresh CI Kafka Container, Stale Spring Context

Test class A stops its Kafka container while class B reuses a cached Spring `ApplicationContext` holding the old bootstrap URL.

**Guidance:** align context/container lifecycles, scope dynamic properties appropriately, or apply `@DirtiesContext` where needed; never leave a singleton client pointing at a stopped container. Include port/container IDs in failure diagnostics.

### Scenario O — Parallel Suite Hits FK Constraint Failures

Test A wipes `customers` via `TRUNCATE CASCADE` while test B's consumer is inserting into `points_ledger`.

**Guidance:** delete only owned customer/order/event IDs after listeners settle; never truncate shared tables. If a global outbox worker scans across scopes, isolate schemas/databases or namespace workloads per contract.

### Scenario P — Producer Retry Alters Points Value

An order confirmed with `loyalty_points=40`. Later the reward config changes to 50; a retrying publisher recomputes points from current tables, emitting the old event ID with a new value.

**Guidance:** the outbox freezes the event payload at commit time; the publisher serializes directly from the outbox without recomputing business rules. Test changing mock config between confirm and publish to ensure payload stays 40.

### Scenario Q — Broker Holds Valid Record, Yet API Reports Completion Too Soon

The controller responds "points credited" right after outbox insert before the Kafka consumer runs.

**Guidance:** return `202 Accepted` for async workflows or await completion if the API contract is synchronous. Assert API response at its own boundary, then await final committed balance—never collapse the two milestones.

### Scenario R — Kafka Consumer Throws, Yet Offset Commits

The error handler recovers by skipping the record without DLT or alerting; the group advances while no ledger row exists.

**Guidance:** test sending a deterministic failing event, check retry/DLT/recovery records, verify final effect and alerts. Never treat group offset alone as a business oracle.

### Scenario S — Points Credited Right, Yet Kafka Event ID Is Wrong

The producer generates a new event ID on each publish; the current consumer deduplicates by `orderId` so balance looks fine, yet another downstream service deduplicating by `eventId` sees two logical events.

**Guidance:** assert `eventId` in the Kafka record equals the outbox row's ID, and verify resends preserve ID and payload; balance alone does not protect the event-identity contract.

### Scenario T — Build Green Despite Zero Kafka Integration Tests Running

The Gradle `test` task matches `*Test` only, skipping `*IT` classes while the integration task was never invoked.

**Guidance:** verify JUnit XML/test discovery, task/tag filters, and executed method counts. CI gates must fail or flag clearly when expected integration suites execute 0 tests.

### Comprehensive Practice Exercise — Prove All Four Hops Yourself

Design a suite executing these steps:

1. Generate independent `customerId`/`orderId` and committed fixtures.
2. Confirm the order via the real Spring service; assert status + outbox event in the same DB.
3. Publish the exact event ID via real `KafkaTemplate`; assert broker `RecordMetadata`.
4. Read the real record via a separate-group probe, verifying key/JSON version/amount/IDs.
5. Wait for the app consumer group and query committed ledger/balance.
6. Resend the exact same event; await group offset advancing past the duplicate; assert no double credit.
7. Simulate uncommitted outbox marker post-ACK, resend, and verify idempotency.
8. Trigger a DB failure after ledger insert and assert balance+ledger roll back.
9. Send an invalid schema event, await DLT/terminal state, and verify zero corrupt effects.
10. Test two concurrent confirmations yielding one outbox row and one reward.
11. Extend with a notification intent in the same transaction dispatched to a fake HTTP server.
12. Fake a 503/unknown HTTP outcome, retry with the same idempotency key, and check the logical-effect ledger.
13. Run isolated, full suite, randomized order/parallel per ownership, recording failing seeds.
14. Preserve producer ACK, group offsets, SQLSTATE, and outbox/ledger snapshots in diagnostics.
15. Verify JUnit actually executed every registered `*IT` class.

For every test, document **Given – When – Then**, transaction boundaries, real vs. fake components, operation identity, expected committed state, wait condition, deadline, and what remains **unproven**. Never substitute broker ACK or method verification for the final business effect oracle.

## 26. Checklist Before Accepting a Producer–Broker–Consumer Flow

### 26.1. Contracts and Event Identity

- [ ] Business invariant of final side effects defined (one order, one reward).
- [ ] Events include explicit `eventId`, `orderId`, `customerId`, amount, and `schemaVersion`.
- [ ] Producer resends identical event ID/key/payload across retries.
- [ ] Consumer validates schema version and required business fields.
- [ ] Kafka key/partition semantics align with ordering requirements.
- [ ] Never treat a newly generated random event ID as a valid idempotency key for the same operation.

### 26.2. Producer and Outbox

- [ ] Order state and outbox row commit in the same PostgreSQL transaction.
- [ ] Appropriate unique constraints prevent duplicate confirmations/outbox entries.
- [ ] Real fixture migrations/DDL run on PostgreSQL Testcontainers.
- [ ] Publisher reads only committed outbox rows.
- [ ] Real `KafkaTemplate`/serializer/network/broker execute; no mocks.
- [ ] Producer metadata (topic/partition/offset) is asserted accurately.
- [ ] Outbox marks published only after ACK per policy.
- [ ] When send outcome is unknown, outbox permits resending with the same stable event ID.
- [ ] Crash-window test (post-ACK/pre-marker) causes no double credits.

### 26.3. Broker and Consumer

- [ ] Kafka Testcontainers starts cleanly and topics exist with expected partitions.
- [ ] Consumer group/offset policies are configured explicitly.
- [ ] `@KafkaListener` executes for real rather than mocking/invoking directly.
- [ ] JSON serde/headers/trusted packages match the contract.
- [ ] Probe consumers use separate groups, filter by event ID, and do not trigger app rebalances.
- [ ] Consumer DB transaction wraps both ledger and balance updates.
- [ ] Unique ledger guards block duplicates by both event and business operation.
- [ ] Affected row counts/DB errors are never swallowed before ACKing.
- [ ] Negative/poison messages follow retry/DLT policies without silent loss.
- [ ] Offset progress is never treated as side-effect proof if handlers recover/skip.

### 26.4. Final Side Effects

- [ ] Tests assert ledger matches exact event/order/customer/amount.
- [ ] Tests assert exact balance delta, not merely ledger count.
- [ ] Assertions query committed DB state through an appropriate transaction/connection.
- [ ] Duplicate tests wait for the second attempt to process before asserting effects.
- [ ] When HTTP notifications are in contract, real client/socket/JSON/headers run against a fake server.
- [ ] HTTP retries use stable idempotency keys and verify logical effects separately from request attempts.
- [ ] Never invoke HTTP inside a local DB transaction assuming rollback undoes external effects.
- [ ] Never treat provider `202` as end-user delivery when the contract only promises acceptance.

### 26.5. Test Harness and CI

- [ ] Tests create independent customer/order/event IDs, isolated from other tests' state.
- [ ] Fixtures commit before Kafka listeners/HTTP workers read them.
- [ ] No outer test transaction masks business commits.
- [ ] Cleanup follows foreign-key order and deletes owned IDs only.
- [ ] Background tasks/listeners/probes cease touching fixtures before teardown.
- [ ] Spring context lifetime aligns with container lifetimes and dynamic ports.
- [ ] Fixed `Clock` is never confused with Kafka/database wall clocks.
- [ ] Awaitility/producer futures/`AdminClient` queries use finite deadlines.
- [ ] Never use `Thread.sleep` as an eventual-consistency oracle.
- [ ] Diagnostics capture event ID, group, partition, offset, and SQLSTATE.
- [ ] Tests pass standalone, in-suite, reordered, and in parallel where ownership allows.
- [ ] Docker images/JDK/Spring/Testcontainers versions are pinned/recorded.
- [ ] CI reports confirm `*IT` tests actually executed (never 0).
- [ ] First-attempt failures are preserved; JUnit retries never mask races/failures.
- [ ] Test conclusions note which production cluster/provider behaviors remain unverified.

## 27. Conclusion

**A producer sending successfully is not business success.** Proving an event-driven integration flow requires traversing all four legs: **producer → Kafka broker → consumer → committed side effect**. This lesson established a path with observable evidence at every hop: PostgreSQL order/outbox transaction, `KafkaTemplate` broker ACK with topic/partition/offset, real Spring Kafka listener, and final PostgreSQL ledger/balance. In the extension, HTTP notifications are verified through a real client against a fake server at the protocol boundary.

The hardest challenge in event-driven integration tests is not waiting for data to appear, but **preventing false-green conclusions**. Broker ACK does not substitute for consumer commit; consumer offset does not substitute for ledger assertions; sending a duplicate does not prove idempotency if asserted before the duplicate is processed; HTTP 202 does not mean the end user received a notification. Because Kafka and PostgreSQL do not share a single transaction, the outbox preserves durable event intent while unique ledger guards and consumer transactions prevent duplicate side effects upon redelivery.

Ultimately, a suite is trustworthy only when tests use **isolated fixtures, real transaction boundaries, clear consumer group/topic ownership, bounded awaits, and event-ID-scoped diagnostics**, while running reliably standalone and in reordered/parallel CI. Whenever a bug hits SQL migrations, serializers, topics, consumers, retries, DLTs, or side effects, **tests must turn red with enough evidence to pinpoint the failing stage**. That is the true standard of comprehensive integration testing—not mock counts or `verify(send)` calls.
