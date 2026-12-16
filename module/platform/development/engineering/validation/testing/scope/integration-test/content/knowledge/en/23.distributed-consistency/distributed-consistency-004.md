# Consumer Inbox and Duplicate Processing Prevention

> **Chapter:** Distributed Consistency  
> **Module:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`  
> **Focus:** Learning to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable CI test suite.

An `OrderCreated` message that was already processed successfully can still be redelivered by the broker: the consumer writes to the database and then crashes **before acknowledging the offset**, the listener rebalances, or the producer sends a duplicate because it could not tell whether the first send succeeded. If every delivery issues another voucher, charges the customer again, or sends another email, the system produces **duplicate side effects** even though every individual operation appears valid.

A **consumer inbox** is one way to establish the guarantee that *each logical event triggers its intended business side effect once* for a specific consumer. The inbox records that an event has been processed in a durable database, ideally **in the same transaction** as the business state mutation. Combined with a unique constraint and proper ack/retry strategy, it handles *at-least-once* delivery without assuming the broker will deliver only a single copy.

However, an inbox is not magic that guarantees *exactly-once* across every system. When the side effect is an HTTP call, an email, or a write to another database, commit boundaries outside the transaction must still be analyzed. This lesson guides you through identifying, designing, **verifying against real PostgreSQL/Kafka**, and accurately interpreting the remaining guarantees.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish message **delivery**, listener **attempt**, business **effect**, and broker **ack/offset commit**; explain why they can occur multiple times.
2. Compare *at-most-once*, *at-least-once*, Kafka *exactly-once semantics*, and **effectively-once business processing**.
3. Define stable event identities, per-consumer deduplication scopes, and the risk of two distinct events colliding on one key.
4. Design a `consumer_inbox` schema with a unique constraint, writing the marker and business state inside **one PostgreSQL transaction**.
5. Write Spring `@Transactional`, JDBC `INSERT ... ON CONFLICT DO NOTHING`, Kafka listeners, and exception handling so **offsets are not acked before the business commit**.
6. Test concurrent deliveries, crashes before/after DB commit, retries, poison messages, DLQs, consumer recovery, and controlled event reprocessing.
7. Separate service–database, Kafka–listener–database, HTTP–outbox–Kafka, and external side-effect tests with clear oracles.
8. Use JUnit 5, Spring TestContext, PostgreSQL/Kafka Testcontainers, isolated fixtures, and bounded polling to prevent CI flakiness.
9. Explain inbox storage limits, TTLs, schema evolution, tenant boundaries, API idempotency, and observability.

## 1. Running Scenario: `OrderCreated` Reaching the Notification Consumer

Suppose the Orders API accepts `POST /orders`, writing the order and an outbox event in one PostgreSQL transaction. The outbox publisher sends `OrderCreated` to Kafka. `NotificationConsumer` reads the event and creates a **notification intent** in its database so another worker can notify the customer.

```mermaid
flowchart LR
    U["HTTP client"] --> API["Orders API"]
    API --> DB[("Orders PostgreSQL")]
    DB --> O["Outbox publisher"]
    O --> K[("Kafka: order.events")]
    K --> C["NotificationConsumer"]
    C --> T["Transaction: claim inbox + create notification intent"]
    T --> P[("Notification PostgreSQL")]
    P --> W["Notification sender"]
    W --> EXT["Email/SMS provider"]
```

**Why write only a notification intent instead of sending the email inside the transaction?** PostgreSQL can roll back the notification row and inbox marker together; an HTTP call sending an email **cannot roll back** with PostgreSQL. We therefore separate the **decision to send** into a durable record so the actual sender worker can apply its own idempotency and retry policy.

A sample message:

```json
{
  "eventId": "3b580f52-4baf-46cc-812f-c94fa2afed41",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "orderId": "57a45c1e-d05e-4de5-af73-c8739e22d511",
  "customerId": "d8453b76-812a-4dc9-b58e-6321c584ac3f",
  "occurredAt": "2026-12-12T03:00:00Z"
}
```

`eventId` is **generated once** when the logical event occurs; upon republish or Kafka redelivery, `eventId` is **preserved**. Generating a fresh UUID per retry prevents the consumer from recognizing duplicates.

### Distinguishing Identifiers

| Identifier | Purpose | Suitable as deduplication key? |
| --- | --- | --- |
| `eventId` | Identity of a specific logical event | **Yes**, when kept stable by the producer and unique within the trust boundary |
| Kafka `topic/partition/offset` | Identity of a **physical record** in Kafka | Suitable only for replaying the exact same Kafka record; misses producers publishing the same event at two offsets |
| `orderId` | Identity of the aggregate/order | **Insufficient** if one order has multiple valid events like Created, Paid, Cancelled |
| `requestId`/Idempotency-Key | Deduplicates an HTTP command | Can map to an event ID, but semantics differ from message delivery |
| `correlationId` | Traces an entire HTTP/message flow | Should not be used as a dedup key if one trace spans multiple events |
| `consumerName` | Logical identity of each consuming business capability | Should be combined with `eventId` to isolate independent consumers |
| `tenantId` | Data partitioning and access boundary | Requires a trust policy; does not replace event identity by itself |

## 2. Three Delivery Guarantees and What They Actually Mean

### At-Most-Once

The application may acknowledge/advance the offset **before** the side effect is durable, or accept message loss on failure. An event might **never be processed**, though redeliveries are rare. Unsuitable when notifications/ledgers must be guaranteed.

### At-Least-Once

The consumer acknowledges only after processing succeeds; on crash or lost ack, the broker can redeliver. **An event is attempted one or more times**, so business handlers must tolerate duplicates.

### Exactly-Once

This phrase must specify its **scope**. Kafka supports producer idempotence, Kafka transactions, and exactly-once processing for qualifying pipelines **within Kafka**, such as read–process–write across records/topics while committing offsets inside the Kafka transaction. That **does not automatically make PostgreSQL, email, or HTTP providers part of the Kafka transaction**.

**Effectively-once at the business level** is the practical goal: multiple message delivery attempts yield **only one logical side effect** in the database. Inbox + unique constraint + single transaction can achieve that **within the shared database transaction**, provided implementation and tests verify it.

| Level | Can broker redeliver? | Can DB side effect repeat? | Required action |
| --- | --- | --- | --- |
| At-most-once | Rarely / no active retry | Side effect may be skipped | Accept loss, or change policy |
| At-least-once, non-idempotent handler | **Yes** | **Yes** | Add dedup/unique constraints/business invariants |
| At-least-once + atomic inbox/DB | **Yes** | **No**, within protected invariant/schema | Ack after DB commit, monitor, and test |
| Kafka EOS pipeline | Within transactional Kafka scope | **Possible** if external DB is outside | Inbox/DB dedup or another consistency protocol |

**Do not cite “Kafka `enable.idempotence=true` is on” to claim the consumer cannot double-process.** An idempotent producer mainly guards producer writes to Kafka under protocol conditions; it does not deduplicate consumer business effects.

## 3. Why Consumers Receive Duplicates

```mermaid
sequenceDiagram
    participant K as Kafka broker
    participant C as Consumer thread
    participant DB as PostgreSQL
    K->>C: Deliver E, offset=41
    C->>DB: BEGIN; inbox(E) + notification(E)
    DB-->>C: COMMIT succeeded
    Note over C: Process killed before offset commit
    K->>C: Redeliver E, offset=41
    C->>DB: INSERT inbox(E) ON CONFLICT
    DB-->>C: Duplicate => 0 inserted, no new notification
    C-->>K: Ack / offset commit
```

Typical causes:

- Consumer commits PostgreSQL then crashes before committing the offset.
- Rebalance/restart causes another consumer to re-read records lacking committed offsets.
- Offset commit fails or consumer group metadata changes.
- Producer is uncertain whether `send` succeeded and **republishes the same event** at a new offset.
- Operators intentionally replay a topic using a new group or seek to an older offset.
- Retry topics, delayed retries, or error handlers re-enqueue the same payload.
- Upstream workflow bugs emit **two logical events with different IDs** for the same business action — `eventId`-only inbox dedup cannot block this type.

A test that invokes a listener method **twice directly** proves service-layer idempotency, not Kafka broker/container redelivery, group offsets, acks, or rebalancing. Separate tests by the boundary being proven.

## 4. What Is an Inbox and How Does It Differ from an Outbox?

| Pattern | Written by | Solves | Critical atomic transaction |
| --- | --- | --- | --- |
| **Transactional outbox** | Producer/Orders service | Prevents losing events when DB commits yet broker publish fails | Business write + outbox row in producer DB |
| **Consumer inbox** | Consumer/Notification service | Prevents applying a logical event twice on broker redelivery | Inbox marker + DB side effect in consumer DB |
| **Idempotent endpoint** | HTTP provider | Prevents retrying an HTTP request from running business logic twice | Idempotency record + business mutation at provider |
| **Dedup cache (Redis)** | Consumer/cache layer | Reduces duplicate checks or short-lived optimization | Insufficient unless atomic with durable side effect |

```mermaid
flowchart LR
    A["Orders DB TX"] --> O["Orders outbox"]
    O --> K[("Kafka")]
    K --> I["Notification inbox TX"]
    I --> N["Notification DB row"]
    N --> P["Sender / external provider"]
```

Outbox guarantees the **producer DB → publish intent** relationship; inbox guarantees the **received event → single consumer DB change** relationship. Both patterns complement each other yet **do not automatically guarantee exactly-once external emails/payments**. External side effects still require provider idempotency, durable status tracking, and/or recovery models.

## 5. Distinguishing Four “Done” Moments

| Milestone | Measurable evidence | Why it is insufficient alone |
| --- | --- | --- |
| Producer calls `send(...)` | Future succeeds / broker ack per config | Consumer may not have read it yet |
| Listener starts processing | Attempt metric/log/trace with `eventId` | DB transaction may still roll back |
| Consumer DB transaction commits | Inbox marker and business row visible from an independent connection | Broker offset may remain uncommitted; event can be redelivered |
| Kafka ack/offset commit | Consumer group position/offset evidence | Does not prove DB side effect if acked early |

**Core invariant:** a consumer reports success to Kafka **only after the event-processing transaction commits**, or error handling follows an explicit policy. If the inbox marker commits and acks before writing the business row, a crash leaves the system “marked processed with no side effect.”

## 6. Designing the Consumer Boundary: Exactly One Side Effect

Suppose `NotificationConsumer` inserts one `order_notifications` row per `OrderCreated`. We require:

1. For a valid event E, the first run creates exactly **one** notification intent and **one** inbox marker.
2. When E is redelivered 2, 20, or 200 times, the number of logical notifications **remains one**.
3. If the business write fails, the inbox insert must **roll back**, allowing a real retry next time.
4. If the worker is killed after DB commit but before Kafka ack, redelivery detects the duplicate and completes without new side effects.
5. If the event has a bad schema or missing required fields, never mark it “processed”; route to retry/DLT per error policy.
6. When two distinct consumers both read E for different jobs, **each consumer processes E once**.

An idempotent consumer does not mean all events sharing `orderId` are processed only once. `OrderCreated`, `OrderPaid`, and `OrderCancelled` are three distinct business transitions, each handled according to its own event identity/version/ordering.

### Logical Consumer Identity

For example, `notification-intent-v1`, `analytics-projector-v2`. Two consumers receiving the same `eventId` maintain separate markers if the composite key includes `consumer_name, event_id`. Never accidentally share **one `consumerName`** across two genuinely different capabilities, causing the second to skip valid events.

Conversely, when scaling out instances of **the same** consumer, keep **the same `consumerName` and the same dedup database**; naming it after a pod ID causes every pod to treat E as unseen, defeating protection.

## 7. PostgreSQL Schema: Unique Constraints as the Final Arbiter

Illustrative schema, applied via the project's official migrations:

```sql
CREATE TABLE consumer_inbox (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX idx_consumer_inbox_processed_at
    ON consumer_inbox(processed_at);

CREATE TABLE order_notifications (
    id UUID PRIMARY KEY,
    event_id UUID NOT NULL UNIQUE,
    order_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    template TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

In PostgreSQL, `PRIMARY KEY (consumer_name, event_id)` guarantees **two concurrent transactions on the same key cannot both commit markers**. The `UNIQUE(event_id)` constraint on the notification table provides **defense in depth** for that side effect, though it does not substitute for distinguishing consumers if multiple capabilities later need distinct effects from the same event.

In multi-tenant systems, `(consumer_name, tenant_id, event_id)` may be used, but only when **event identity and trust boundaries are clearly established**. If `eventId` is guaranteed globally unique by a trusted producer, adding tenant to the key adds no extra safety; if tenant claims come from an untrusted payload, an attacker could alter the tenant to bypass dedup. Source/ACL/tenant ownership must be verified before processing.

**Never rely solely on `SELECT COUNT(*)` followed by `INSERT`** to avoid duplicates. Two threads can both read 0 before either inserts. A unique constraint + atomic insert is essential even if the service adds a pre-check optimization.

## 8. Atomic Operation: Claim Inbox and Write Business State in One Transaction

In PostgreSQL, we can use:

```sql
INSERT INTO consumer_inbox
    (consumer_name, event_id, aggregate_id)
VALUES
    ('notification-intent-v1', :eventId, :orderId)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

It is critical to check the **actual number of inserted rows**:

- `1`: this transaction won the right to process event E; **do not ack yet**, because the business effect has not committed.
- `0`: a marker for E was already committed by another transaction (or a racing transaction won after waiting on the unique lock); skip E's side effect in **this consumer**.
- Any other `SQLException` (DB down, deadlock, lock timeout, schema error): **throw the error** so the transaction rolls back and the broker retries per policy; **never** treat every SQL error as “duplicate.”

PostgreSQL handles contention on unique indexes: if transaction A inserted the marker **uncommitted**, transaction B with the same key waits for A's outcome. If A commits, B sees the conflict and inserts 0 rows; if A rolls back, B proceeds to insert. This is part of atomicity, though CI requires proper timeouts, locking awareness, and connection-pool sizing.

### Illustrative Service Using Spring JDBC

Assume the payload is already deserialized to the target type:

```java
import java.util.UUID;
import com.fasterxml.jackson.annotation.JsonIgnoreProperties;

@JsonIgnoreProperties(ignoreUnknown = true)
public record OrderCreatedEvent(
    UUID eventId,
    UUID orderId,
    UUID customerId,
    String eventType,
    int schemaVersion
) {}
```

The illustrative record extracts only the fields needed by the consumer; `@JsonIgnoreProperties(ignoreUnknown = true)` lets it ignore extra envelope fields such as `occurredAt`. **Do not** omit required-field validation or permit unsupported `schemaVersion` values because of this; systems needing strict schemas can swap in a schema registry/validator.

The service runs through a Spring-managed proxy and uses **the same datasource/transaction manager** for inbox and notification:

```java
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderCreatedInboxService {
    private static final String CONSUMER = "notification-intent-v1";
    private final JdbcTemplate jdbc;

    public OrderCreatedInboxService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreatedEvent event) {
        if (event == null ||
            event.eventId() == null ||
            event.orderId() == null ||
            event.customerId() == null ||
            !"OrderCreated".equals(event.eventType()) ||
            event.schemaVersion() != 1) {
            throw new IllegalArgumentException(
                "Unsupported or invalid OrderCreated event");
        }

        int claimed = jdbc.update(
            """
            INSERT INTO consumer_inbox
                (consumer_name, event_id, aggregate_id)
            VALUES (?, ?, ?)
            ON CONFLICT (consumer_name, event_id) DO NOTHING
            """,
            CONSUMER, event.eventId(), event.orderId());

        if (claimed == 0) {
            // Event already processed successfully by this logical consumer.
            return;
        }

        jdbc.update(
            """
            INSERT INTO order_notifications
                (id, event_id, order_id, customer_id, template)
            VALUES (?, ?, ?, ?, ?)
            """,
            UUID.randomUUID(), event.eventId(),
            event.orderId(), event.customerId(), "ORDER_CREATED");

        // Transaction interceptor commits AFTER the method returns.
        // Do not send email/HTTP directly inside this transaction.
    }
}
```

### What This Code Does Right

1. **Validates before claiming**: malformed events are never marked complete.
2. **Unique claim**: two consumer threads cannot both insert `(consumer_name, event_id)`.
3. **Inbox + notification in one transaction**: either both commit or both roll back.
4. **Duplicate branch simply returns**: the listener can treat it as success and proceed to ack without creating another notification.
5. **DB side effect has an extra UNIQUE `eventId`**: if a handler bug occurs or `consumer_name` is accidentally changed, a second logical guard remains.

### What This Code Does Not Do Yet

- Does not send real emails or confirm delivery with an external provider.
- Does not guarantee events with **different IDs** representing duplicate business commands are detected; separate business invariants are needed.
- Does not handle v2 event schemas, cancellations, ordering, or intentional reprocessing.
- Does not authenticate the producer/tenant: multi-tenant systems need Kafka ACLs, signed/trusted source policies, schema validation, and business authorization.
- Does not by itself configure the Kafka listener's retry/DLT policy.
- Does not handle side effects in **a different database**, since two DBs do not automatically share one local transaction.

**Technical prerequisite:** `@Transactional` must actually be triggered by Spring AOP. Calling `new OrderCreatedInboxService(jdbc)` directly or self-invoking within the bean bypasses the interceptor and loses the transaction guarantee above. Tests must invoke real Spring-context beans, not private methods or fake datasources.

## 9. Never Mark `PROCESSED` in One Transaction and Do Business Work in Another

A very common anti-pattern:

```text
BEGIN TX-1
INSERT inbox(eventId=E, status=PROCESSED)
COMMIT TX-1

BEGIN TX-2
INSERT notification(E)
<crash before COMMIT>

Broker redelivers E
SELECT inbox(E) -> PROCESSED
=> skips E, notification was never committed
```

An inbox needs more than a unique key: its **transaction boundary** must enclose the side effects it protects. If long-running work cannot fit in one transaction, separate it into:

- Transaction A records **durable pending work** or an event receipt in state `RECEIVED`.
- A worker claims the work using a lease/lock, state machine, and retries.
- Transaction B commits the business effect and transitions to the terminal state **in the same transaction**, or uses a dedup key on the business table.
- Consider work complete only upon durable terminal evidence, never upon enqueueing.

A `PENDING`/`PROCESSING`/`PROCESSED`/`FAILED` design helps long workflows, but must also address **lease expiry, crashes, retries, and concurrent owners**. Never leave `status=PROCESSING` permanently so all later duplicates get skipped.

### When Is a State Machine Appropriate?

| Condition | Minimal atomic marker | Inbox state machine / durable work queue |
| --- | --- | --- |
| Short DB transaction committing alongside side effect | **Appropriate** | Likely unnecessary overhead |
| Long external HTTP call without shared DB tx | Insufficient | Fits well with outbox/idempotency |
| Workflow needing retries over hours/days | Marker alone insufficient | Needs state, attempts, nextRetryAt/lease |
| Replaying after a business bug fix | Needs separate reset/version mechanism | Audited state/reprocessing |
| One event triggering multiple independent side effects | Single marker works only if all atomic in same DB | Each effect needs its own marker/outbox |

## 10. Kafka Listeners Must Let the Processing Transaction Finish Before Reporting Success

Example Spring Kafka listener (Spring Boot + `spring-kafka`):

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventsListener {
    private final ObjectMapper json;
    private final OrderCreatedInboxService inbox;

    public OrderEventsListener(
            ObjectMapper json, OrderCreatedInboxService inbox) {
        this.json = json;
        this.inbox = inbox;
    }

    @KafkaListener(
        topics = "${app.kafka.order-created-topic}",
        groupId = "notification-intent-v1")
    public void onRecord(ConsumerRecord<String, String> record)
            throws JsonProcessingException {
        OrderCreatedEvent event = json.readValue(
            record.value(), OrderCreatedEvent.class);
        inbox.apply(event);
        // Listener container sees success only
        // after service.apply(...) finishes its transaction.
    }
}
```

**Configuration note:** the `@KafkaListener` placeholder here is the Spring property `${app.kafka.order-created-topic}`, not a literal topic name. The topic must be created via `KafkaAdmin`/`NewTopic` or test setup. `groupId` is the Kafka consumer group name; it may **match** `consumer_name` in the inbox, though it does not always have to: the group coordinates record distribution across instances, whereas the inbox key coordinates business deduplication in the database.

To prevent uncontrolled auto-committed offsets, an illustrative configuration:

```properties
spring.kafka.consumer.enable-auto-commit=false
spring.kafka.consumer.auto-offset-reset=earliest
spring.kafka.listener.ack-mode=record
spring.kafka.consumer.properties.isolation.level=read_committed
```

`ack-mode=record` causes the container to commit/ack offsets per successfully processed record **according to Spring Kafka and specific container settings**. Do not assume an exception from a listener will commit offsets cleanly or retry as expected: Spring Kafka error handlers/retries/DLTs have distinct semantics that must be tested directly.

`isolation.level=read_committed` governs consumers reading Kafka records from committed **Kafka transactions**, not the handler's PostgreSQL transaction. It **does not** make a DB commit and a Kafka offset commit atomic.

### Never Catch Errors and Return Success Arbitrarily

```java
@KafkaListener(topics = "${app.kafka.order-created-topic}")
void wrong(String payload) {
    try {
        inbox.apply(json.readValue(payload, OrderCreatedEvent.class));
    } catch (Exception e) {
        log.error("Failed event", e);
        // BUG if returning makes container treat record as handled!
    }
}
```

Catching and returning normally tells the container to ack/commit the offset even though the business transaction rolled back. Classify **retryable** vs. **non-retryable** errors and configure `DefaultErrorHandler`, backoff, and recoverer/DLT appropriately. Never “fix” a poison message by silently writing a processed marker.

### Never Use Kafka Offsets as the Sole Idempotency Key

If a producer publishes the same `eventId` E at offsets 41 and 55, deduplicating by `topic+partition+offset` treats them as two different records and creates duplicates. Use the stable `eventId` in the business event envelope; Kafka offsets are great for diagnostics, not a substitute for logical event identity.

## 11. Crash Matrix: DB Commit vs. Offset Commit Boundaries

| Where did the crash happen? | Inbox row | Business row | Can broker redeliver? | Desired outcome |
| --- | --- | --- | --- | --- |
| Before DB transaction starts | No | No | Yes | Processed normally next time |
| After inbox insert, **before** business insert, uncommitted | Rolled back | No | Yes | Processed normally next time |
| After business insert, uncommitted | Both roll back | Rolled back | Yes | Processed normally next time |
| After DB commit, **before offset commit** | Committed | Committed | **Yes** | No-op next time, zero duplicate effects |
| After offset commit | Committed | Committed | Normally not replayed by same group if offset durable | Complete |
| DB commit fails yet listener returns success | None/rolled back | None/rolled back | Offset may commit wrongly | **Design bug, risk of lost work** |
| External HTTP side effect done, inbox uncommitted | Rolled back/missing | External effect happened | Yes | Risk of duplicate effect: need provider idempotency |

**The most critical test criterion** is usually not “Kafka never redelivers,” but that **redelivery after DB commit never increases business effects**, and **failures before commit never leave an inbox marker blocking retries**.

## 12. Why Tests Must Avoid `@Transactional` on JUnit Methods

A Spring TestContext test marked `@Transactional` starts a **test-managed transaction** on the JUnit thread and usually rolls back by default. If the test invokes `OrderCreatedInboxService.apply(...)` synchronously on that same thread, `@Transactional(REQUIRED)` joins the test transaction, meaning **it never actually commits**. The test still sees inbox/notification rows through the shared transaction connection and falsely concludes the Kafka listener will commit too.

For integration tests proving commits/retries:

- Omit `@Transactional` from test methods invoking services/HTTP/workers when observing committed state.
- Call real beans through Spring proxies so service transactions commit on completion.
- Assert via `JdbcTemplate` afterward using an independent connection/transaction.
- When testing through Kafka, the listener runs on another consumer thread with its own transaction; JUnit rollback will not clean up rows committed by the consumer.
- Clean up by dedicated `eventId` in `@AfterEach` or use isolated PostgreSQL containers/schemas rather than relying on JUnit rollback.

**Warning:** `@DirtiesContext` rebuilds the Spring application context, yet **does not delete** committed inbox rows in PostgreSQL or Kafka messages/offsets. Overusing it also slows down suites significantly.

## 13. JUnit + PostgreSQL Testcontainers: Duplicates and Transaction Rollback

The first goal is proving **atomicity at the service–database layer** without Kafka. That isolates SQL/transaction bugs before bringing in the broker, consumer groups, and offsets.

The example assumes a Spring Boot project with `OrderCreatedInboxService` from section 8, migrations creating the two tables from section 7, PostgreSQL JDBC driver, JUnit Jupiter, AssertJ, and Testcontainers. Those files are not read/written during authoring of this lesson; the classes below are **integration guidance for learners' projects**, not build output.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.NONE,
    properties = {
        "spring.kafka.listener.auto-startup=false",
        "spring.datasource.hikari.maximum-pool-size=12"
    })
class InboxPostgresIT {
    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("inbox_it")
            .withUsername("it")
            .withPassword("it");

    @DynamicPropertySource
    static void db(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", pg::getJdbcUrl);
        p.add("spring.datasource.username", pg::getUsername);
        p.add("spring.datasource.password", pg::getPassword);
    }

    @Autowired OrderCreatedInboxService inbox;
    @Autowired JdbcTemplate jdbc;
    final List<UUID> usedEventIds = new ArrayList<>();

    OrderCreatedEvent newEvent() {
        UUID eventId = UUID.randomUUID();
        usedEventIds.add(eventId);
        return new OrderCreatedEvent(
            eventId, UUID.randomUUID(), UUID.randomUUID(),
            "OrderCreated", 1);
    }

    long count(String table, UUID eventId) {
        String sql = switch (table) {
            case "consumer_inbox" ->
                "SELECT count(*) FROM consumer_inbox WHERE event_id = ?";
            case "order_notifications" ->
                "SELECT count(*) FROM order_notifications WHERE event_id = ?";
            default -> throw new IllegalArgumentException(table);
        };
        return jdbc.queryForObject(sql, Long.class, eventId);
    }

    @Test
    void sequentialDuplicateHasExactlyOneDbEffect() {
        OrderCreatedEvent e = newEvent();

        inbox.apply(e);
        inbox.apply(e);
        inbox.apply(e);

        assertThat(count("consumer_inbox", e.eventId())).isEqualTo(1);
        assertThat(count("order_notifications", e.eventId()))
            .isEqualTo(1);
    }

    @Test
    void concurrentDuplicateHasExactlyOneDbEffect()
            throws Exception {
        OrderCreatedEvent e = newEvent();
        int concurrentCalls = 8;
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService workers =
            Executors.newFixedThreadPool(concurrentCalls);
        try {
            List<Future<?>> futures = new ArrayList<>();
            for (int i = 0; i < concurrentCalls; i++) {
                futures.add(workers.submit(() -> {
                    if (!start.await(10, TimeUnit.SECONDS)) {
                        throw new IllegalStateException(
                            "Start gate timeout");
                    }
                    inbox.apply(e); // Real Spring bean/proxy.
                    return null;
                }));
            }
            start.countDown();
            for (Future<?> f : futures) {
                f.get(20, TimeUnit.SECONDS);
            }
        } finally {
            start.countDown();
            workers.shutdownNow();
        }
        assertThat(count("consumer_inbox", e.eventId())).isEqualTo(1);
        assertThat(count("order_notifications", e.eventId()))
            .isEqualTo(1);
    }

    @Test
    void businessInsertFailureRollsBackInboxClaim() {
        OrderCreatedEvent e = newEvent();

        // Pre-occupy the business table's UNIQUE event_id
        // WITHOUT creating an inbox marker: forces real failure on step 2.
        jdbc.update(
            """
            INSERT INTO order_notifications
                (id, event_id, order_id, customer_id, template)
            VALUES (?, ?, ?, ?, ?)
            """,
            UUID.randomUUID(), e.eventId(),
            e.orderId(), e.customerId(), "PREEXISTING");

        assertThatThrownBy(() -> inbox.apply(e))
            .isInstanceOf(DataIntegrityViolationException.class);

        // Service transaction rolled back the claim even though it ran first.
        assertThat(count("consumer_inbox", e.eventId())).isZero();

        jdbc.update(
            "DELETE FROM order_notifications WHERE event_id = ?",
            e.eventId());
        inbox.apply(e); // Retry after removing the failure cause.

        assertThat(count("consumer_inbox", e.eventId())).isEqualTo(1);
        assertThat(count("order_notifications", e.eventId()))
            .isEqualTo(1);
    }

    @AfterEach
    void cleanOnlyThisTestsEvents() {
        for (UUID eventId : usedEventIds) {
            jdbc.update(
                "DELETE FROM order_notifications WHERE event_id = ?",
                eventId);
            jdbc.update(
                "DELETE FROM consumer_inbox WHERE event_id = ?",
                eventId);
        }
    }
}
```

### Why Is This Test Valuable?

- Uses **real PostgreSQL**, not an in-memory `Map<UUID, Boolean>` faking concurrency.
- Has no `@Transactional` on JUnit methods, so `inbox.apply(...)` transactions **commit independently**.
- Concurrent test runs through the **Spring proxy** contending on a real unique constraint, rather than relying on in-JVM `synchronized`.
- Business-failure test triggers a **real SQL constraint violation** on step two, proving step one's marker insert did not commit.
- Once the error is cleared, retrying the same `eventId` succeeds and produces the business effect because no stray marker blocks it.
- Uses dedicated fixture IDs and ownership-scoped cleanup without `TRUNCATE` on shared tables.

### Limitations to State Explicitly

This test **does not run Kafka**; it proves nothing about offsets/acks/rebalancing. `@SpringBootTest` may load extra beans from the real application, so use a test profile disabling out-of-scope listeners/side effects, real schema migrations, and a DB pool sized for 8 threads. `@DirtiesContext` prevents reusing a context whose datasource points to a class-scoped container; it **does not replace** database cleanup.

If you catch an exception and keep executing SQL inside **the same** PostgreSQL transaction after a unique violation, that transaction enters an aborted state. Here the exception exits `@Transactional`, Spring rolls back the transaction, and test cleanup runs on **a separate connection/transaction after the method ends**.

### Avoid Over-Claiming from Concurrency Tests

Eight calls hitting the same service bean and database unique index provide evidence of **in-process concurrency**. They do not yet prove behavior across two application instances on separate JVMs/hosts; however, when both share the same PostgreSQL schema and composite key, the unique constraint serves as the **shared coordination point**. When multi-instance behavior matters operationally, run two real consumers against the same DB/broker in another test.

## 14. Kafka Testcontainers: From Duplicate Publish to Real Consumer

Once service–DB behavior is verified, add the Kafka broker and `@KafkaListener`. An end-to-end test has value only when producer, broker, consumer, inbox, and database **are all genuinely on the execution path**.

Example using a Testcontainers version providing `ConfluentKafkaContainer` (verify exact package/API against the version pinned in your project). Minimal integration test class:

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.KafkaTemplate;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.kafka.ConfluentKafkaContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(properties = {
    "spring.kafka.consumer.auto-offset-reset=earliest",
    "spring.kafka.consumer.enable-auto-commit=false",
    "spring.kafka.listener.ack-mode=record"
})
@Import(InboxKafkaIT.TopicSetup.class)
class InboxKafkaIT {
    static final String TOPIC = "order-created-it-" + UUID.randomUUID();

    @Container
    static final PostgreSQLContainer<?> pg =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final ConfluentKafkaContainer kafka =
        new ConfluentKafkaContainer(
            DockerImageName.parse("confluentinc/cp-kafka:7.6.1"));

    @DynamicPropertySource
    static void endpoints(DynamicPropertyRegistry p) {
        p.add("spring.datasource.url", pg::getJdbcUrl);
        p.add("spring.datasource.username", pg::getUsername);
        p.add("spring.datasource.password", pg::getPassword);
        p.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
        p.add("app.kafka.order-created-topic", () -> TOPIC);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TopicSetup {
        @Bean
        NewTopic topic() {
            return TopicBuilder.name(TOPIC)
                .partitions(1).replicas(1).build();
        }
    }

    @Autowired KafkaTemplate<String, String> producer;
    @Autowired ObjectMapper mapper;
    @Autowired JdbcTemplate jdbc;

    @Test
    void twoKafkaRecordsWithSameLogicalEventCreateOneEffect()
            throws Exception {
        UUID eventId = UUID.randomUUID();
        OrderCreatedEvent e = new OrderCreatedEvent(
            eventId, UUID.randomUUID(), UUID.randomUUID(),
            "OrderCreated", 1);
        String payload = mapper.writeValueAsString(e);

        producer.send(TOPIC, eventId.toString(), payload)
            .get(10, TimeUnit.SECONDS);
        producer.send(TOPIC, eventId.toString(), payload)
            .get(10, TimeUnit.SECONDS);

        await().atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                Long notifications = jdbc.queryForObject(
                    "SELECT count(*) FROM order_notifications " +
                    "WHERE event_id = ?",
                    Long.class, eventId);
                Long markers = jdbc.queryForObject(
                    "SELECT count(*) FROM consumer_inbox " +
                    "WHERE consumer_name = ? AND event_id = ?",
                    Long.class, "notification-intent-v1", eventId);
                assertThat(notifications).isEqualTo(1L);
                assertThat(markers).isEqualTo(1L);
            });
    }
}
```

**Prerequisites to run this example:** compatible Spring Boot/Kafka JSON/String producer–consumer serializers, `@EnableKafka`/listener infrastructure configured, schema migrations, JUnit/Testcontainers Kafka module, Awaitility, Spring Kafka `KafkaAdmin`, DB driver, and Docker engine ready. `ConfluentKafkaContainer` and its image/tag are an illustrative choice; check compatibility with your pinned Testcontainers version. `TopicSetup` can create the topic before the listener subscribes via Spring `KafkaAdmin`; if the application manages topics elsewhere, use an equivalent test setup.

### An Oracle Gap in the Two-Records Test

Two successful producer futures only confirm Kafka **received two records** per ack policy; the single notification in the database **could have appeared right after the listener processed the first record**, while the second record has not yet been read by the consumer. If the test exits at that point, claiming “both deliveries were processed without duplication” is **insufficient**.

To tighten the oracle, add evidence that **both listener attempts finished**: a test-only counter/probe updated after `inbox.apply(...)` returns, Spring Kafka partition/offset metrics, or a scoped test listener interceptor. Wait until completed-attempt count >= 2 before asserting notification count == 1. Avoid measuring “consumer method entered” because the second attempt may still be executing when the DB is inspected.

### Strengths and Weaknesses of Each Test

| Test | Solid evidence | Not proven by itself |
| --- | --- | --- |
| `InboxPostgresIT` sequential duplicate | Service handling the same event repeatedly produces one DB effect | Kafka broker/group |
| `InboxPostgresIT` concurrent | Unique constraint/transaction withstands contention | Multi-pod, offset commit |
| `InboxPostgresIT` failure rollback | Inbox does not commit when DB effect fails | Kafka retry policy |
| `InboxKafkaIT` two records | Kafka send + at least one real consumer business effect | Both listener attempts finished if lacking probe |
| `InboxKafkaIT` + completed-attempt probe | Both listener attempts completed, single DB effect | Process kill after commit before ack unless injected |

**Do not fix false positives with `Thread.sleep(2000)`.** Use meaningful signals or states/metrics, Awaitility with a timeout, and an explicit condition that “the second delivery finished.”

## 15. Fault Injection: Crash After PostgreSQL Commit but Before Kafka Ack

This is the classic failure point an inbox must survive. Simply publishing two copies verifies parts of deduplication, yet fails to exercise the exact **post-DB-commit, pre-offset-commit** failure window.

### Placing the Interception Point Accurately

```text
Listener receives event E
  → inbox.apply(E)
       BEGIN DB TX
       INSERT consumer_inbox(E)
       INSERT notification(E)
       COMMIT DB TX
  → [FAULT HOOK: kill or throw exception exactly once]
  → listener returns success / container commits offset
```

The fault point must sit **after `inbox.apply(E)` returns successfully** and **before the container considers record processing successful**. Placing the fault **inside** `@Transactional` before commit only exercises pre-commit rollback/retry, not the crash window under test.

Two testing levels:

1. **Deterministic listener exception**: inject a `FailureAfterCommitHook` at the end of the listener that throws `RuntimeException` once after the DB transaction has committed. Spring Kafka's error handler retries/redelivers per config; on the next attempt `inbox.apply(E)` is a no-op. Easy to run in CI, though it does not simulate real process kills/kernel/network drops.
2. **Real process kill/restart**: run the consumer in a separate container/process with a test control channel signaling right after DB commit; kill the consumer before offset ack; restart with the same group pointing at the same PostgreSQL, and verify the duplicate causes no new effect. Stronger, yet heavier to orchestrate and prone to flakiness without signal coordination.

### Fault Hook Snippet in Listener Test Configuration

One way to implement this without modifying the business service:

```java
// Integration-test hook concept: listener invokes after service.apply().
// If the hook throws, DB transaction already committed while listener failed.
if (testFaults.shouldFailAfterCommit(event.eventId())) {
    throw new IllegalStateException(
        "Synthetic crash window after DB commit");
}
```

Use a test-only implementation under `@Profile("inbox-fault-it")` or a hook interface with a production no-op. **Never let test hook logic run in production.** Hook state must be thread-safe and fail **exactly once** per event ID (e.g., `ConcurrentHashMap<UUID, AtomicBoolean>`), never by timestamp or sleep.

### The Oracle Needs All Three Conditions

1. On the first attempt, the listener called the service and **both rows committed** before throwing.
2. Kafka/Spring error handler triggered **a second attempt** for the same logical event E, proven via a completed-attempt probe, test log/event, or metrics.
3. After the second attempt completes, `consumer_inbox(E) = 1` and `order_notifications(E) = 1`; the offset advances per policy without infinite retries.

If the test checks only for one DB row, the second attempt may never have run; if it sees two attempts without confirming the first transaction committed, it may just be testing a pre-commit rollback. **Evidence is required at all three boundaries.**

### Why Not Explicitly Ack and Then Kill?

Manual acknowledgment **before** DB commit allows a crash to skip the event on restart. That is an anti-pattern, not an inbox safety test. When using `Acknowledgment.acknowledge()` or batch listeners, test exact ack ordering according to container and error-handler configuration.

## 16. Retries, Backoff, Poison Messages, and Dead-Letter Topics

Not every failure should retry indefinitely:

| Error category | Example | Typically appropriate behavior |
| --- | --- | --- |
| **Transient DB** | PostgreSQL failover, deadlock, pool timeout | Bounded retries, backoff, and observability |
| **Transient downstream** | Temporary `503`, Kafka broker unavailable | Bounded retries/idempotency, or durable pending work |
| **Permanent schema/validation** | Malformed JSON, missing event ID, unsupported schema version | Quarantine/DLT + alert, do not block partition forever |
| **Invalid authorization/source** | Untrusted producer, invalid tenant | Safe rejection, security audit/DLT |
| **Unique duplicate** | `ON CONFLICT` marker E already exists | **Success/no-op**, do not retry as error |
| **Application bug** | NPE/parser mapping bug | Fail + alert, never mark inbox succeeded |

### Example Spring Kafka ErrorHandler Policy

Illustrative configuration, requiring the DLT topic to exist and compatible serializers/templates:

```java
import org.apache.kafka.common.TopicPartition;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
class ConsumerErrorPolicy {

    @Bean
    DefaultErrorHandler inboxErrorHandler(
            KafkaTemplate<Object, Object> template) {
        var recoverer = new DeadLetterPublishingRecoverer(
            template,
            (record, exception) -> new TopicPartition(
                record.topic() + ".DLT", record.partition()));

        var handler = new DefaultErrorHandler(
            recoverer, new FixedBackOff(500L, 3L));

        handler.addNotRetryableExceptions(
            IllegalArgumentException.class);
        return handler;
    }
}
```

**Versions and scope:** `DefaultErrorHandler`, `DeadLetterPublishingRecoverer`, template types, and error classification vary with Spring Kafka version, deserializer paths, and configuration. When using `ErrorHandlingDeserializer`, deserialization errors may arrive as headers/exceptions before the listener method runs; not every malformed JSON payload manifests as `IllegalArgumentException` in the service. **Test real DLT and commit/seek behavior** per error class rather than declaring a bean and assuming it works.

### DLT Errors Must Not Be Silently Lost

When the recoverer publishes to a DLT while Kafka/DLT topic is unavailable, do not treat the record as recovered unless guaranteed by error-handler policy. Determine:

- Does the DLT topic have matching partitions or another routing strategy, with compatible serializers/schema?
- Which record fields and metadata go to the DLT; could they expose PII/tokens?
- If DLT publishing fails, does the container retry, stop, or log and drop?
- When is the source offset committed after a successful recover?
- Does operational redrive from the DLT preserve the old event ID or mint a new one; what is the consumer's replay policy?

### Why Routine Errors Must Never Become Duplicates

`ON CONFLICT DO NOTHING` handles only the inbox unique key. If the database throws `Connection refused`, timeout, or a transaction rollback from another constraint, the code must **throw**. Never write `catch(DataAccessException e) { return; }` — it turns failures into “processed,” causing data loss.

## 17. External Side Effects: An Inbox Alone Cannot Deliver Emails Exactly Once

Suppose instead of writing `order_notifications`, the consumer did:

```java
@Transactional
public void process(OrderCreatedEvent event) {
    claimInbox(event);
    emailProvider.sendWelcomeEmail(event.customerId());
    // Suppose the DB transaction rolls back here.
}
```

If the email provider sent the email and the DB rolled back, Kafka redelivers E. Because no inbox marker remains, the consumer calls the provider a second time. Result: **two emails**.

Conversely, committing the inbox before calling the provider and then crashing leaves the provider **uncalled**, while the inbox blocks future retries. Both orderings fail without an extra protocol.

### More Resilient Model: Consumer Inbox + Intent/Outbox

```mermaid
flowchart LR
    K[("Kafka OrderCreated")] --> C["Notification consumer"]
    C --> T["One PostgreSQL transaction"]
    T --> I[("Inbox marker E")]
    T --> N[("Notification intent / outbox N")]
    N --> S["Sender worker"]
    S --> P["Email provider"]
    P -.->|"request idempotency key N if supported"| S
```

The consumer creates **one intent N** for E. The sender uses a durable state machine (pending/in-flight/sent/retry) and, if supported by the provider, sends **the same idempotency key N** across retries.

### Remaining Limits

If the provider actually sent the email and the response was lost, the sender cannot be sure whether to retry. If the provider **supports neither idempotency keys nor status lookup**, it is impossible to simultaneously guarantee “never duplicate” and “never drop” under all network failures using a single local PostgreSQL transaction. Choose appropriate semantics, reconciliation, and business UX.

For payments/refunds, provider idempotency and uniqueness constraints are essential; never accept duplicate financial side effects with the excuse “Kafka is at-least-once so duplicates are normal.”

### A Mock Email Provider Does Not Prove Delivery

`verify(emailClient).send(...)` checks a mock invocation, **not** an HTTP request or provider email delivery. To test the adapter, use a real HTTP stub/server and assert idempotency keys, headers, and retry/failure handling. To verify provider sandbox compatibility, write a dedicated contract test without hitting production with real data in CI.

## 18. Event Identity: Block True Duplicates Without Dropping Valid Events

**Choosing the wrong unique key can be as bad as having no dedup**:

| Chosen key | Possible failure |
| --- | --- |
| `orderId` only | `OrderPaid` is skipped because `OrderCreated` was processed |
| `eventType` only | Every `OrderCreated` after the first is skipped |
| Kafka offset only | Duplicates of the same logical event at another offset slip through |
| `eventId` regenerated on producer retry | Business duplicates carry distinct IDs; inbox cannot block them |
| Stable `consumer_name + eventId` | Good per logical consumer, yet must still handle ID collisions/payload mismatches |
| `tenantId + eventId` from unverified payload | Attackers can alter tenant to bypass dedup policy |

### Repeated `eventId` with a Different Payload

Suppose E succeeded with `orderId=A`, and later a producer bug sends `eventId=E` with `orderId=B`. The minimal service in section 8 sees the unique marker and returns, silently **dropping B**. If the contract requires each `eventId` to represent immutable content, store a fingerprint/canonical payload hash or critical identity fields:

```sql
-- Illustrative schema when designing up front:
CREATE TABLE consumer_inbox_strict (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    payload_sha256 CHAR(64) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

When receiving a duplicate:

1. Compare identity/`payload_sha256` against the committed marker.
2. If canonical contents match, no-op.
3. If the same `eventId` arrives with a **different** payload, log a conflict/alert and quarantine per policy; never silently treat it as a valid duplicate.

**Caution:** the fingerprint must hash a well-defined canonical serialization (business fields, stable order, encoding/version), not raw JSON bytes when producers might change whitespace or key order without semantic change. Never log raw PII solely to compare payloads.

### Deduplicating Different-ID Events from the Same Business Command

Two `OrderCreated` events with `eventId=E1/E2` for the same order can result from a producer processing **two HTTP retries** without upstream idempotency. A per-event inbox treats them as two distinct valid events. If an order must be created only once, add:

- Idempotency keys at the Orders API/source persisted alongside the command outcome.
- Unique business invariants on `orderId` or business operation ID in the consumer DB.
- Event type/version and aggregate state machine validation prior to mutation.
- Audits of abnormal collisions rather than relying solely on inbox markers.

**Two separate layers of protection:** inbox prevents **repeating the same event**; business invariants/idempotency prevent **repeating the same action under different event IDs**.

## 19. Ordering, Aggregate Versions, and Concurrent Events

An inbox that blocks duplicates **does not guarantee ordering**. An aggregate may emit events:

```text
OrderCreated(orderId=O, aggregateVersion=1)
OrderPaid(orderId=O, aggregateVersion=2)
OrderCancelled(orderId=O, aggregateVersion=3)
```

If a consumer sees `OrderCancelled(version=3)` before `OrderPaid(version=2)`, it can:

- Reject/wait for the missing event (gap) per its state machine.
- Update the projection with a **monotonic version**: accept only newer events per policy; still handle business transition rules rather than only comparing integers.
- Store pending events and apply them in order once prerequisites arrive.
- Design commutative consumers where the domain permits.

### Conditional Version Update

```sql
UPDATE order_projection
   SET status = :newStatus,
       aggregate_version = :newVersion
 WHERE order_id = :orderId
   AND aggregate_version < :newVersion;
```

This SQL only **prevents overwriting newer state with an older event**. It **does not** replace business transition invariants: an `OrderCancelled` arriving before `OrderPaid` may invoke different rules, and skipping all older versions can drop independent per-event side effects. Design for the domain; ordering and duplicates are **two separate test matrices**.

### Kafka Keys and Ordering

Kafka preserves record order within **a single partition**. Using `orderId` as the Kafka key routes events for the same order to one partition in a topic per partitioner/config, yet does not guarantee global order across the topic, across topics, or across multiple producers/downstream retry streams. With retry/DLT topics, records can re-enter **out of order**; test this scenario explicitly.

## 20. Inbox Retention and Intentional Reprocessing

The inbox grows over time; retaining every event forever increases storage/index costs and affects DB performance. Yet **purging markers too early** causes old replays to be treated as brand new.

### The Retention Horizon Problem

```text
Producer emits event E at T0
  Kafka normal retention: e.g., 7 days
  Retry/DLT replay: possibly after 30 days
  Manual disaster recovery replay: possibly after 90 days
  Inbox TTL: if only 3 days → replaying E after 7 days causes duplicates
```

These numbers are illustrative; retention must match **actual redelivery/replay windows and business risk**. For financial or audit workflows, markers/ledgers may need longer lifespans and controlled archival policies.

### Common Strategies

| Strategy | Pros | Limitations |
| --- | --- | --- |
| Keep inbox indefinitely | Easy to prove very old replays still dedup | Storage/index growth, privacy/retention rules |
| TTL with sufficiently long horizon | Saves storage | Replays beyond horizon can re-execute |
| Time-partitioned inbox | Easier volume management and pruning | Must ensure unique semantics across partition keys |
| Archive markers/tombstones | Preserves dedup proof longer | Needs reliable archive lookup and atomic restore |
| Durable business uniqueness | Protects invariants even after inbox purge | Does not cover all side effects or multi-event streams |

With PostgreSQL partitioned tables, unique constraints on the partitioned parent carry partition-key restrictions; **never** assume global `(consumer_name, event_id)` uniqueness across all partitions unless the partitioning scheme supports it. Test concurrency and replay after pruning on the **actual schema structure**.

### Fixing a Bug and Replaying History

A working inbox **blocks** events already processed under the old version. For intentional reprocessing, follow a procedure:

1. Identify the business effect to rebuild/backfill and the consumer version.
2. Decide whether to use **a new logical consumer name** (e.g., `analytics-projector-v2`) or clear markers for a controlled set of events.
3. Prepare database idempotency/invariants for existing effects; never blindly wipe markers and replay everything.
4. Rehearse on synthetic/staging backfill data, auditing event and effect counts.
5. Ensure emails/payments are not re-sent when merely rebuilding a read model.

**Never mint new producer `eventId` values for historical events** just to bypass the inbox; doing so destroys logical identity and replay traceability.

## 21. Consumer Groups, Partitions, Concurrency, and Rebalancing

A group splits partitions across consumer instances; normally a partition is assigned to one consumer in the group. Yet **rebalancing and in-flight processing** can cause overlap, retries, or stale owners:

- Instance A receives E and begins a long DB transaction.
- A group rebalance assigns the partition to B, which receives E (or related records) again.
- A and B contend on the inbox unique key in PostgreSQL.
- The unique constraint ensures **only one** marker transaction for `(consumer_name, eventId)` commits.

**However**, if A and B both trigger an **external side effect before inbox commit**, the unique constraint cannot protect that external call. That is why keeping local DB transactions tight and turning external work into durable intents is central, rather than relying solely on Kafka group assignment.

### Additional Concurrency Tests

| Risk | Appropriate test |
| --- | --- |
| Two threads processing same E | PostgreSQL concurrency test with latches / 8 workers |
| Two pods processing same E | Two consumer processes/containers sharing one DB |
| Rebalance mid-processing | Stop/kill one consumer, migrate partition, wait for completion |
| Listener exceeds `max.poll.interval.ms` | Controlled slow processing, observe rebalance/retry |
| Pool exhaustion under concurrency | Concurrency test with pool/pending metrics and timeouts |
| Kafka retry topic reorders events | Publish v1/v2 events and observe aggregate version |
| Same group shared by two different consumers | Separate groups if both capabilities must receive every record |

A Kafka E2E test with one partition, one consumer, and two sequential sends **does not prove** cluster rebalancing or multi-instance contention; it only verifies the configured single-consumer path.

## 22. Outbox → Kafka → Inbox Boundary: Do Not Lump Into “One Transaction”

Real systems typically involve **at least three** distinct transaction/commit domains:

```mermaid
sequenceDiagram
    participant API as Orders API
    participant ODB as Orders PostgreSQL
    participant PUB as Outbox publisher
    participant K as Kafka
    participant CON as Notification consumer
    participant NDB as Notification PostgreSQL
    API->>ODB: TX-A: INSERT order + outbox
    ODB-->>API: COMMIT TX-A
    PUB->>ODB: Load pending outbox
    PUB->>K: Publish E
    K-->>PUB: Broker ack
    PUB->>ODB: Update outbox as published (TX-B)
    Note over PUB,K: PUB can crash between send ack and TX-B
    K->>CON: Deliver E
    CON->>NDB: TX-C: inbox(E) + notification(E)
    NDB-->>CON: COMMIT TX-C
    CON-->>K: Commit offset
    Note over CON,K: CON can crash between TX-C and offset ack
```

### Two Windows That Cause Duplicates

1. **Outbox publisher crashes after Kafka broker ack, before marking published in PostgreSQL:** the publisher can resend E; Kafka ends up with two records bearing the same logical `eventId` at different offsets.
2. **Consumer crashes after PostgreSQL commit, before Kafka offset ack:** Kafka can redeliver one or more records.

An inbox handles both **provided the same logical `eventId`** stays stable and the consumer uses one marker table/transaction. It does not fix producer bugs emitting E1/E2 for one business operation; that requires producer idempotency and additional invariants.

### Testing Each Boundary for Diagnosability

| Test | Execution path | Oracle |
| --- | --- | --- |
| Orders HTTP → DB/outbox | `@SpringBootTest(RANDOM_PORT)`, PostgreSQL Testcontainers | Order + outbox commit together; failures roll back both |
| Outbox publisher → Kafka | Pending outbox, real publisher, broker Testcontainers | Kafka record has fixed event ID; retries never drop event |
| Kafka → Inbox/notification DB | Broker + listener + real PostgreSQL | Single logical DB effect despite duplicates |
| Notification intent → external provider | Worker + HTTP provider stub/sandbox | Idempotency key, retries, provider side effect per contract |
| Full pipeline | All selected boundaries | HTTP/DB/outbox/Kafka/inbox/intent linked by correlation ID |

Do not write a single test with 12 mocks and claim full distributed consistency is proven. Conversely, full pipeline tests do not replace **isolated failure-injection tests**, because when an E2E test fails it is harder to isolate which transaction violated the invariant.

## 23. Risk-Based Inbox Test Matrix

| ID | Given | Fault/action | Expected oracle |
| --- | --- | --- | --- |
| `INBOX-01` | Empty DB, valid E | First `apply(E)` | 1 inbox marker, 1 notification |
| `INBOX-02` | E already committed | Second `apply(E)` | Both counts remain 1 |
| `INBOX-03` | Empty DB | Two threads contend on E | Single DB effect, no leaked unique violation |
| `INBOX-04` | Empty DB | Business SQL fails after claim | Inbox rolls back, no notification added |
| `INBOX-05` | SQL error resolved | Retry **same `eventId`** | Claim succeeds, side effect created |
| `INBOX-06` | Real Kafka topic | Two records same E, different offsets | Both listener attempts complete; 1 DB effect |
| `INBOX-07` | DB commit succeeded | Listener throws before ack | Redelivery no-op, 1 DB effect |
| `INBOX-08` | Transaction open | Kill process **before DB commit** | No marker/effect, restart processes E |
| `INBOX-09` | Valid keypair/tenant/source | Event payload missing `eventId` | Reject/DLT, no marker or effect inserted |
| `INBOX-10` | E already processed for aggregate A | Receive E for aggregate B | Alert/conflict per strict identity policy |
| `INBOX-11` | E1/E2 distinct IDs, same business command | Both delivered | Business invariant protects, not inbox alone |
| `INBOX-12` | Two logical consumers | Same event E reaches both | Each consumer records one matching effect |
| `INBOX-13` | Consumer ownership changing | Kafka rebalance | Zero duplicate DB effects |
| `INBOX-14` | Event v1 processed | Replay v1 + valid event v2 | Duplicate v1 skipped, v2 updates state |
| `INBOX-15` | Retry/DLT enabled | Poison JSON | Clear DLT/retry handling, not falsely processed |
| `INBOX-16` | Kafka broker briefly unreachable | Listener/producer reconnect | No false ack, durable state preserved |
| `INBOX-17` | Inbox marker still retained | Kafka replay after 30 days | No new effect within retention policy |
| `INBOX-18` | Inbox marker purged | Old replay | Business invariant or retention test surfaces risk |
| `INBOX-19` | Consumer wrote durable notification intent | Provider times out after executing | Provider idempotency/reconciliation; no blind exactly-once promise |
| `INBOX-20` | Two app instances on one DB | Concurrent same event | Shared unique constraint, independent of JVM locks |

### Multi-Layer Oracles

| Layer | Primary evidence | Avoiding false positives |
| --- | --- | --- |
| Producer/Kafka | Futures/broker records + `eventId` | `send()` success does not prove consumer processed |
| Listener attempts | Count of **completed** handler runs, group/offset/probe | DB count 1 before the second attempt finishes |
| Inbox table | `(consumer_name, eventId)` present after commit | Uncommitted row inside test-managed TX |
| Business table | Exactly 1 notification/ledger row with right fields | Asserting only the marker does not prove side effect |
| Transaction rollback | DB has no marker after injected failure | Exception log alone does not prove rollback |
| Broker ack | Listener/group offset per policy | Returning normally does not prove offset committed immediately |
| External provider | Idempotency key + provider-visible effect | Mockito `verify` does not prove provider delivery |
| Concurrency | Multiple real threads/instances + DB constraints | Two sequential calls create no race |

## 24. Troubleshooting: Same Symptom, Multiple Root Causes

| Symptom | Likely root cause | What to check |
| --- | --- | --- |
| Two notifications for same `eventId` | Missing unique constraint, inbox and effect in different tx, changing `consumerName` | Migration/unique constraint, transaction manager, SQL counts |
| Inbox 1 row, notification 0 rows | Marker committed before business write, or app skipped effect | Transaction boundaries, DB failure sequence |
| Inbox 0, notification 1 row | Business effect committed in separate transaction | `REQUIRES_NEW` propagation, different datasource |
| Inbox 1, provider sent two emails | External side effect non-atomic/non-idempotent | Intent/outbox, provider idempotency key |
| Kafka listener sees no records | Wrong topic/group/config/offset init | Bootstrap servers, subscriptions, `auto-offset-reset`, group |
| Test asserts count 1 too early | Consumer finished only the first attempt | Completed-attempt probe / offset evidence |
| Poison event retries forever | Error handler fails to classify permanent errors | Deserializer, DLT, retry counts |
| No retry when PostgreSQL briefly fails | Listener caught exception and returned, acking early | Exception propagation, error handler/ack mode |
| Two different-ID events on one order create two effects | Per-event dedup worked, business uniqueness missing | Request idempotency, unique business operation |
| Kafka offset committed yet DB row missing | Ack before DB commit or swallowed exception | Container ack mode, listener, transaction |
| Passes locally, times out in CI | Small pool, unique-lock wait, Kafka readiness, slow Docker | Hikari pending, thread dump, container readiness |
| Later test hits duplicate key | Uncleaned committed rows, hardcoded `eventId` | Dynamic IDs, DB/container lifecycle |
| Schema v2 skipped | Wrong consumer validation, overly broad marker key, swallowed error | `schemaVersion`, event identity, DLT |
| Replay after purge creates new effect | Inbox retention shorter than replay horizon | Marker lifecycle, immutable business invariants |
| Kafka EOS enabled yet emails duplicate | EOS covers only Kafka transactions, external effects are outside | End-to-end boundaries and provider contract |

### Evidence-Based Investigation

When tracking down a bug, collect **milestones** (using synthetic or redacted correlation/event IDs):

```text
T0 producer created eventId E
T1 publisher sent Kafka record (topic/partition/offset)
T2 consumer attempt #1 began
T3 BEGIN DB transaction (consumer_name, E)
T4 inbox claim result = 1
T5 notification insert result = 1
T6 COMMIT DB transaction
T7 listener returned / fault injected / exception
T8 Kafka offset commit result
T9 consumer attempt #2 began
T10 inbox claim result = 0 (duplicate)
T11 listener #2 completed
T12 DB count inbox=1, notifications=1
```

Never use a `"processed event E"` log printed **before** DB commit as proof the transaction committed. For rare bugs, logs should capture transaction phases, listener attempts, unique conflicts, and retry/DLT outcomes. Avoid logging full payloads containing PII, secrets, or sensitive data.

## 25. Fixtures, Resources, and Isolation in CI

A message-consumer test interacts with Kafka topics/groups/offsets, PostgreSQL rows, background workers, and external stubs. Without clear ownership, suites become “green alone, red together.”

### Isolation Principles

- Generate **random or scenario-scoped** `eventId`/`orderId`/`customerId`; within a retry test, **keep the same `eventId`** across all attempts.
- Use dedicated topics per test class/suite when needed; avoid resetting/truncating a topic used by another test's listener.
- Scope consumer groups per test when measuring from scratch; keep **inbox `consumerName`** tied to business capability rather than pod ID.
- Use dedicated PostgreSQL Testcontainers/schemas or delete owned event IDs; never globally `TRUNCATE consumer_inbox` while other tests run.
- Never use `@Transactional` on JUnit test methods expecting it to roll back transactions committed by Kafka listener threads.
- Use `@DynamicPropertySource` or `@ServiceConnection` matching your Spring Boot version to supply mapped ports; never hardcode `localhost:9092` or `5432`.
- Spring TestContext caches contexts; avoid reusing contexts pointing at stopped static `@Container` instances. Use `@DirtiesContext` only when truly needed, not as a substitute for DB/Kafka cleanup.
- When fault injection stops/restarts consumers or containers, give each test an explicit lifecycle so stopped dependencies never leak into the next class.
- In concurrent tests, size DB pools with enough connections and use finite timeouts so latches/worker threads never hang on test failure.
- Consumers can keep receiving messages **after JUnit assertions finish**; wait for completion/terminal states and prevent late writes before cleanup.
- Use test-only IdPs/credentials and synthetic events; never push messages to production topics or real providers.

### Readiness Is a Condition, Not an Arbitrary Sleep

A producer sending right as a broker starts can succeed while the consumer listener container has not yet joined the group/been assigned partitions. A **single-message** test might still receive it upon joining if offset reset fits, yet depending on topic/offset/group it can be missed. When testing message delivery:

1. Create the topic before the listener subscribes, or verify the topic is ready.
2. Confirm the consumer container has assigned partitions or use suitable Spring Kafka test utilities.
3. Publish uniquely identified events after readiness.
4. Await **business/attempt completion** with Awaitility and a timeout.
5. Collect metrics/consumer lag on timeout rather than increasing `Thread.sleep`.

If a test class uses `auto-offset-reset=latest` and publishes **before** partition assignment, the consumer can miss the message. Using `earliest` with fresh topics/groups reduces some races, though it does not replace readiness and isolation.

### Controlling Background Side Effects

If a notification sender polls `order_notifications` while a test tries to assert a pending row exists, the sender may move/delete the row before JUnit queries it. Solutions:

- HTTP/Kafka → **notification intent** scope: disable the sender or configure it to ignore test data; assert up to the DB intent only.
- Sender scope: separately test pending → sending → sent/retry against a real provider stub.
- Full pipeline scope: enable the sender and assert **terminal state** or a durable delivery receipt rather than an ephemeral pending row.

Never disable the sender in a full pipeline test and claim email delivery was verified. Never leave the sender enabled during marker-transaction tests if it creates needless oracle races.

### Suggested CI Pipelines and Naming

| Test suite | Target | Typical expected speed/stability |
| --- | --- | --- |
| `InboxPolicyUnitTest` | Event validation, dedup keys, state decisions | Fast, no Docker |
| `InboxPostgresIT` | Real unique constraints, rollbacks, concurrency | Needs PostgreSQL Testcontainers |
| `InboxKafkaIT` | Real broker → listener → DB, retries/acks | Needs Kafka + PostgreSQL, controlled timeouts |
| `InboxCrashRecoveryIT` | Crash/restart after commit before ack | May need container/process orchestration, run selectively |
| `OutboxToInboxPipelineIT` | HTTP → DB/outbox → broker → inbox | Full integration; needs solid observability |
| `NotificationProviderContractIT` | HTTP provider idempotency/timeouts | Stub or sandbox, run per contract |

### Illustrative Commands for Learners

If Maven Failsafe is configured to run `*IT`:

```bash
./mvnw "-Dit.test=InboxPostgresIT" verify
./mvnw "-Dit.test=InboxKafkaIT" verify
```

If Gradle defines an `integrationTest` task:

```bash
./gradlew integrationTest --tests "com.example.notifications.InboxPostgresIT"
./gradlew integrationTest --tests "com.example.notifications.InboxKafkaIT"
```

**These are reference commands**, not commands run by the author in this session. Packages/tasks/plugins must exist in the real project; inspect JUnit reports to confirm test methods **actually executed** rather than being skipped/0 tests. A passing build alone does not prove inbox idempotency.

## 26. Guided Practice Exercises

**Context:** Orders API uses a PostgreSQL transactional outbox and publishes `OrderCreated` to Kafka. The Notification service has a Spring Kafka listener and its own PostgreSQL database, receiving events and creating notification intents. The requirement is **at most one logical notification intent** per event even under Kafka redelivery. Later, a sender calls the email provider.

### Exercise 1 — Identify the Four Milestones and Spot the Crash Window

Given the sequence:

```text
T1 Kafka delivers E (offset=71)
T2 consumer begins DB transaction
T3 INSERT inbox(E)
T4 INSERT notification(E)
T5 COMMIT DB transaction
T6 process crashes
T7 broker redelivers E (offset=71)
T8 listener resumes
```

Questions:

1. At T6, have the inbox and business row committed?
2. At T7, what should the consumer do with E?
3. If the marker insert at T3 had committed **separately**, then crashed at T4, how would the outcome differ?
4. Why cannot offset commits be inferred directly from DB commits?

**Expected direction:** T5 committed both; on retry `ON CONFLICT` returns 0 and the listener succeeds with no extra effect. If the marker committed early, the business row does not exist yet retries get blocked → lost work. PostgreSQL and Kafka offsets belong to two separate commit domains.

### Exercise 2 — Implement an Atomic Inbox with PostgreSQL

Design `consumer_inbox` and `order_notifications` as in section 7. Write a `@Transactional` method in the exact order:

1. Validate required fields and `schemaVersion`.
2. `INSERT ... ON CONFLICT (consumer_name, event_id) DO NOTHING`.
3. If 0 inserted, handle duplicate per policy (optionally comparing payload hashes).
4. If 1 inserted, insert notification.
5. If notification SQL fails, the exception must roll back the transaction.

**Acceptance criteria:** Calling the same event three times sequentially leaves inbox/notification counts at 1; forcing a SQL failure on step two leaves inbox count at 0; clearing the fault and retrying the same `eventId` succeeds.

### Exercise 3 — Two Threads Processing One Event Concurrently

Two workers receive E **at the same time**. Why is the following code wrong?

```java
if (!repository.existsByEventId(eventId)) {
    notificationRepository.save(new Notification(eventId));
    inboxRepository.save(new Inbox(eventId));
}
```

**Expected direction:** Both threads can read `false`. Use a unique key/atomic insert, transaction, and **run concurrency tests against real PostgreSQL**. Even when pre-checking for performance, a unique constraint must remain the final arbiter.

Practice using `CountDownLatch` to release 8 threads together, `Future.get(timeout)` to await completion, and assert both counts == 1. Explain why `synchronized` alone is insufficient across multiple JVMs/pods.

### Exercise 4 — Measuring Exactly Two Completed Deliveries Through Kafka

Publish two Kafka records at **two different offsets** sharing the same `eventId`. Extend `InboxKafkaIT`:

- Attach a completed-attempt probe at the end of the listener **after `inbox.apply(E)` returns**.
- Wait for completed-attempt count == 2 using Awaitility.
- Assert PostgreSQL holds exactly one inbox row and one notification intent.
- Run another scenario with a distinct `eventId=E2` on the same `orderId` to verify whether business rules accept two distinct-ID events.

**Expected direction:** Do not take “2 producer futures + 1 notification” as proof both listener attempts finished; you may only be observing the first attempt's result.

### Exercise 5 — Testing Crash After DB Commit Before Ack

Place a hook in the listener right after `OrderCreatedInboxService.apply(E)`. The hook throws an exception **once** for E. Ensure:

1. The first DB commit completes.
2. The listener sees the exception and the Spring Kafka error handler retries per config.
3. The retry encounters the already-committed marker E.
4. After two completed attempts, business row count = 1 and inbox count = 1.

As an extension, run the consumer in a separate container/process, kill it on signal at the exact moment, and restart with the same group. Distinguish **throwing an exception** from **killing a process**, and explain why identical DB results do not prove identical infrastructure failover behavior.

### Exercise 6 — Malformed Data Must Never Be Marked Completed

Publish:

```json
{
  "eventId": null,
  "eventType": "OrderCreated",
  "schemaVersion": 99
}
```

Requirements:

- State two rejection reasons: missing event ID and unsupported schema version.
- Configure an appropriate retry/permanent-error/DLT policy.
- Assert **no inbox/notification row** exists for the invalid record.
- Ensure the DLT received the record (if required by contract), and do not test “processed” merely because Kafka offsets advanced after recovery.
- If payloads contain PII, restrict DLT/log contents and retention policies.

**Expected direction:** Poison messages are quarantined per policy; never assign a random UUID or swallow exceptions and return success as if valid.

### Exercise 7 — Two Different Types of Duplicates

Given:

```text
E1: eventId=abc, orderId=O, eventType=OrderCreated
E1': eventId=abc, orderId=O, eventType=OrderCreated  (redelivery)
E2: eventId=xyz, orderId=O, eventType=OrderCreated  (producer bug?)
E3: eventId=def, orderId=O, eventType=OrderPaid
```

Analyze:

- `E1'` is a duplicate by event identity; blocked by the inbox.
- `E2` has a different `eventId` yet may be a duplicate business command; needs a unique business invariant or producer idempotency.
- `E3` is a distinct valid business event; deduplicating by `orderId` would be wrong.

Design an additional `business_operation_id`/`aggregateVersion` or constraint and explain why one single key cannot cover all kinds of duplication.

### Exercise 8 — Handling an Email Provider Lost Response

The sender called the provider with request key N; the provider **sent the email**, yet TCP reset before the response reached the app. Notification DB remains in state `SENDING`.

Propose:

1. How to persist the notification intent before calling the provider.
2. How to retry using **the same idempotency key N** if supported by the provider.
3. How to query provider status or reconcile if an endpoint exists.
4. How to update DB status and handle duplicate callbacks.
5. Which guarantees **cannot be absolute** if the provider supports neither idempotency nor status receipts.

**Expected direction:** The Kafka consumer inbox ensures one intent is created, yet sender/provider forms **a new consistency boundary**; a local DB transaction cannot roll back an already-sent email.

### Exercise 9 — Retention and Historical Replay

Inbox markers are retained for 14 days, while Kafka DLTs may be replayed after 60 days. Answer:

- What risk arises if a 30-day-old event is redriven?
- How should retention, archival, or business uniqueness be adjusted?
- When rebuilding a v2 projection, should all v1 inbox markers be deleted?
- If the table is partitioned by day, does unique `(consumer_name, event_id)` still hold globally?

**Expected direction:** Replaying past 14 days can duplicate effects without remaining markers/invariants. Backfilling projection v2 should use a separate consumer/version and suppress unintended email/payment re-sends. Verify unique constraints on the real partitioned schema.

### Exercise 10 — Writing a Coverage Report for an Integration Test

Fill in an evaluation table:

```text
Test: InboxKafkaIT.twoKafkaRecordsWithSameLogicalEventCreateOneEffect
Real dependencies:
  Kafka Testcontainers; Spring Kafka listener; JdbcTemplate;
  PostgreSQL Testcontainers; Spring transaction manager
Stimulus:
  Two broker records with same logical eventId
Evidence:
  Producer futures; completed listener attempts >= 2;
  inbox marker count = 1; notification intent count = 1
Excluded:
  Producer HTTP/outbox; process kill/rebalance; email provider;
  legacy event replay after inbox retention purge
Residual risk:
  Different eventIds for duplicate business action;
  provider idempotency; multi-instance operation
```

**Passing criterion:** the report never claims the test verified process crashes, email delivery, or producer idempotency unless those boundaries were actually exercised.

### Acceptance Criteria for the Practical Exercises

| Area | Concrete evidence |
| --- | --- |
| At-least-once | Explicitly traces broker redelivery and offset commit path |
| Inbox schema | Unique `(consumer_name, event_id)`, proper migration |
| Atomicity | Inbox marker + side effect commit/roll back in same transaction |
| Duplicates | Sequential/concurrent calls yield exactly one business row |
| Failures | Pre-commit fault allows retry; post-commit fault prevents duplicate |
| Kafka | Real broker/listener when making delivery/ack claims |
| Poison events | Schema validation, bounded retries, DLT policy |
| External effects | Idempotency/intents/reconciliation; no blind exactly-once promise |
| Retention | Horizon fits replay windows, data handled per policy |
| CI | Mapped ports, isolated groups/topics/IDs, timeouts/readiness, and cleanup |

## 27. Checklist Before Adding Consumer Inbox Tests to the Integration Suite

- [ ] A **logical event identity** is defined and preserved across publish/retry/redelivery.
- [ ] `eventId`, Kafka `topic/partition/offset`, `orderId`, `requestId`, and `correlationId` are clearly distinguished.
- [ ] `consumer_name` is a stable **logical consuming capability name**, not generated per pod/instance.
- [ ] Different logical consumers do not accidentally share markers and skip valid work.
- [ ] `consumer_inbox` has a unique/primary key enforced by the **real database**.
- [ ] `SELECT exists` followed by insert is never used as the sole deduplication mechanism.
- [ ] Inbox marker and **business DB effect** are written using the same datasource/transaction manager inside one transaction.
- [ ] Spring `@Transactional` actually runs via proxy; no self-invocation or direct instantiation bypassing advice.
- [ ] DB/validation exceptions actually roll back the transaction, never caught-and-swallowed to let the listener return success.
- [ ] The duplicate branch is a controlled no-op creating no new side effects.
- [ ] Logic distinguishes payload/aggregate conflicts from valid same-`eventId` duplicates when required by the domain.
- [ ] Separate business uniqueness/invariants protect cases where two distinct `eventId`s represent a duplicate command.
- [ ] Verified that `REQUIRES_NEW` propagation or a secondary datasource does not unintentionally decouple the marker from the business effect.
- [ ] The Kafka listener returns success only after the DB commit; ack/offset policy is verified.
- [ ] `enable-auto-commit`, `ack-mode`, and retry/error handlers are explicitly configured for the Spring Kafka version.
- [ ] Kafka EOS/idempotent producers are not assumed to cover PostgreSQL or HTTP providers.
- [ ] Tests verify first-time event processing creates 1 marker and 1 business effect with exact field values.
- [ ] Sequential repetitions of the same event do not increase business effects.
- [ ] Concurrency tests run at least two threads/instances against real DB unique constraints.
- [ ] Business SQL failures **after inbox claim** are tested to verify marker rollback.
- [ ] Retrying the same `eventId` after clearing a failure is verified to succeed.
- [ ] Kafka integration tests actually send two records with the same `eventId` and confirm **both listener attempts completed**.
- [ ] Crash-recovery claims inject faults right **after DB commit, before offset commit**.
- [ ] `Thread.sleep` is never used as proof of offset/worker completion; probes/terminal states and timeouts are used.
- [ ] Malformed schemas / missing `eventId` are rejected without writing “processed” markers.
- [ ] Retryable vs. permanent errors are classified; DLT flow/ack semantics are tested when in scope.
- [ ] Producer, Kafka, and consumer are modeled as distinct commit boundaries.
- [ ] External email/payment/HTTP side effects are **not** assumed to roll back with the inbox.
- [ ] External deliveries use durable intents/outboxes and provider idempotency/reconciliation where possible.
- [ ] Consumers do not confuse event versioning/ordering with deduplication; domain state transition/version policies are applied.
- [ ] Inbox retention covers replay/DLT horizons, or durable business protections remain active.
- [ ] Reprocessing/backfills define clear consumer versions/ownership without re-sending sensitive side effects.
- [ ] Multi-tenant/source authentication is verified before trusting `eventId`/payloads.
- [ ] Kafka topics/groups/offsets, PostgreSQL schemas, and event fixtures are isolated in CI.
- [ ] Test methods do not use JUnit rollback as evidence that listener transactions committed.
- [ ] Spring TestContext caching never reuses mapped ports of stopped containers.
- [ ] Consumer readiness, retry timers, thread pools, and DB pools have finite timeouts.
- [ ] Background senders do not mutate/delete asserted state unless inside test scope.
- [ ] Logs/metrics include `eventId`, consumer name, duplicate/retry counts, and commit/failure stages without leaking PII/secrets.
- [ ] CI reports verify test methods actually executed, not skipped or 0 tests.
- [ ] Conclusions explicitly state what is **at-least-once delivery**, what is **effectively-once database effect**, and what remains residual risk.

## Summary

**A consumer inbox solves one very specific problem in distributed consistency: the same logical event may be delivered multiple times, yet the business mutation inside a database transaction must execute only once.** The crux is not merely having a `processed_messages` table, but **stable event identity + real database unique constraints + inbox marker and business effect committing/rolling back in the same transaction**. Broker offsets/acks are usually a separate commit boundary, so redeliveries after a database commit must be safe no-ops, while pre-commit failures must leave retries open.

For trustworthy verification, start with JUnit/Spring/PostgreSQL Testcontainers for sequential duplicates, concurrency, and rollbacks, then move to Kafka Testcontainers to verify real listeners, retries, and offset semantics. To prove **crash after DB commit before ack**, inject the fault at the exact boundary and wait for evidence of two completed attempts. Never observe a single surviving row and assume both records were processed.

For **emails, payments, HTTP providers, other Kafka topics, or other databases**, a PostgreSQL inbox **does not automatically create a distributed transaction**. Use durable intents/outboxes, provider idempotency, and reconciliation where required; avoid promising “exactly once” beyond what tests can actually prove. Also account for business duplicates with different event IDs, out-of-order events, retention/purges, reprocessing, and test data isolation in CI.

**Self-check question:** If the consumer commits DB then crashes before offset ack, will the system create a second notification? If the inbox marker commits yet the business insert does not, will replay be lost? If the producer emits two distinct event IDs for the same order command, what protects the invariant? And if an email provider sent the email before the response dropped, does the Kafka consumer inbox alone prevent resending? A solid design answers with **concrete transaction boundaries and test evidence**, not annotation names or Kafka settings alone.
