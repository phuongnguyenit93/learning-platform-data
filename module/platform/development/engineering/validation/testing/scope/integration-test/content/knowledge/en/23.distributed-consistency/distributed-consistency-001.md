# Eventual Consistency and Setting Bounded Wait Conditions

## 1. Why Can an Integration Test Fail Even When the System Works Correctly?

In the **Distributed Consistency** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we learn how to design integration tests to verify real interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help build a stable test suite in CI. One of the biggest challenges arises when components **do not update data at the exact same moment**.

Suppose an order creation API performs the following steps:

1. Writes the order to PostgreSQL inside a transaction.
2. Writes an outbox event in the same transaction.
3. Returns HTTP `201 Created` after the transaction commits.
4. A publisher later reads the outbox and sends the message to Kafka.
5. A consumer receives the message and updates the `order_summaries` table used for queries.

Immediately after HTTP `201`, the record in the `orders` table is committed, yet `order_summaries` **might still not exist**. If an integration test reads the projection right away and asserts that the result must already be present, the test can fail depending on scheduling, network/broker latency, and consumer speed—even when the system is operating strictly according to its eventual consistency contract.

Conversely, replacing the assertion with `Thread.sleep(5000)` is also wrong:

- If the projection updates after 30 ms, the test always wastes nearly 5 seconds.
- If CI is slower than 5 seconds, the test becomes flaky again.
- If the event is lost completely, the test just waits blindly and fails with very little diagnostic evidence.
- If the row appears with the wrong tenant, amount, or status, the test can produce a false pass because it only checks `exists`.

**Lesson objective:** understand eventual consistency and its limits; choose an **observable convergence condition**; wait for that condition using polling with a finite deadline; design real integration tests with JUnit/Spring/Testcontainers; and distinguish timeouts, duplicates, out-of-order deliveries, retries, transaction visibility, and business errors.

> **Core principle:** do not wait an arbitrary amount of time *hoping* the system has become consistent. Wait for **a specific state that must be reached**, check repeatedly at a reasonable sampling interval, and **stop deterministically** when the time budget expires.

## 2. Strong Consistency, Eventual Consistency, and Observed Latency

### 2.1. Three Possible Outcomes After a Write

For an API call:

```http
POST /api/orders
Content-Type: application/json

{"customerId":"C-42","totalMinor":1999}
```

returning:

```http
HTTP/1.1 201 Created
Content-Type: application/json

{"orderId":"5af7b5db-24f1-4444-8d10-8a9758a04db1"}
```

Receiving `201` can mean three different things depending on the contract:

| Contract type | What is guaranteed after `201`? | What can be demanded immediately? |
| --- | --- | --- |
| Write/read within one synchronous transaction | Primary data committed before response | Reading from the appropriate consistent source will see the committed data. |
| Command commit, async projection | Command and outbox committed; projection will be processed later | Querying the command store sees the record; the read model may still be stale. |
| Async processing accepted, e.g., HTTP `202 Accepted` | Request has been accepted per policy | A separate task status endpoint is needed to know completion; do not assume the order is committed. |

**HTTP 201 does not automatically mean “every read model is already consistent.”** That is an API contract decision. If the application promises read-your-writes immediately after the response, it must provide an appropriate read path (e.g., reading the command store, a session consistency token, or synchronous projection for that flow), rather than weakening the test to eventual consistency when the contract requires synchronous behavior.

### 2.2. Practical Definition of Eventual Consistency

In a system with asynchronous updates, **eventual consistency** means that replicas/read models may temporarily differ from the primary data source, but **will converge** to the appropriate state **if no new continuous updates occur and required operational conditions hold** (messages are persisted/delivered, consumers remain processing, retries succeed, and no unrecoverable error occurs).

This does **not** mean:

- Every read is up to date immediately after a write.
- Data is guaranteed to converge in exactly 100 ms.
- Lost events or poison messages can be ignored.
- Waiting long enough in a test proves the system is definitely correct.
- Any intermediate state is allowed to trigger dangerous business side effects.

A system with a **bounded staleness** requirement (for example, 99.9% of projections catch up within 3 seconds) must explicitly define and measure that SLO. Eventual consistency alone **does not provide a finite upper bound** on convergence time.

### 2.3. Safety and Liveness: Two Different Kinds of Assertions

- **Safety:** something that must never happen—for example, never returning tenant B's orders to tenant A; a consumer must not revert a paid order back to `NEW` due to a stale event.
- **Liveness:** something that must eventually happen if components are functioning—for example, a committed order eventually appears in the read model.

A test that polls until it sees the right row primarily proves **liveness within the observation window**. It does not prove every intermediate state is safe; separate tests are needed for no data leakage, no double charge, no stale event application, and no unauthorized message emission.

A test asserting “no invalid data ever appears for 2 seconds” only checks a **2-second window** and cannot prove a perpetual property of a distributed system.

## 3. Identifying Exact Time and Commit Boundaries

```mermaid
sequenceDiagram
    participant API as REST / Order service
    participant DB as PostgreSQL: orders + outbox
    participant PUB as Outbox publisher
    participant K as Kafka
    participant CON as Projection consumer
    participant READ as Read model
    participant TEST as Integration test
    TEST->>API: POST createOrder
    API->>DB: BEGIN; INSERT orders + outbox
    API->>DB: COMMIT
    DB-->>API: Commit succeeded
    API-->>TEST: 201 + orderId
    Note over TEST,READ: Read model may not have the order yet
    loop Poll until deadline
        TEST->>READ: Query order_summary(orderId)
        READ-->>TEST: Not found / old state
    end
    PUB->>DB: Read committed outbox
    PUB->>K: Publish OrderStateChanged
    K-->>CON: Deliver event
    CON->>READ: UPSERT summary in transaction
    READ-->>CON: Commit
    TEST->>READ: Poll again
    READ-->>TEST: State matches contract
```

Let us name the milestones:

| Milestone | Meaning | How can it be observed? |
| --- | --- | --- |
| `T0` | Test starts sending the command | Before invoking HTTP/service. |
| `Tcommit` | Command store and outbox transaction commits | API/service returns success after the transaction boundary or observed via an independent connection. |
| `Tpublish` | Publisher sends message to Kafka | Broker record, producer acknowledgment, outbox state. |
| `Tconsume` | Consumer receives/processes message | Consumer logs/metrics, test probe, or instrumented handler. |
| `Tproject` | Read model commits change | Query from an independent connection sees the row and expected values. |
| `Tobserve` | Polling test observes the expected state | Awaitility condition passes. |

Normally `Tcommit <= Tpublish <= Tconsume <= Tproject <= Tobserve` along a single successful flow. In practice, retries, batching, parallelism, and out-of-order processing can complicate the ordering across **different events**; the diagram illustrates **one** message.

Observed latency is `Tobserve - Tcommit`, which includes publish latency, broker latency, consumer latency, database visibility, **and polling interval**. Do not mistake polling time for pure consumer processing time.

### 3.1. Outbox Does Not Automatically Make DB and Kafka One Transaction

Writing `orders` and `outbox_events` **in a single PostgreSQL transaction** prevents the state where “an order is committed with no intent to publish an event” in this model. However, the publisher sends to Kafka at a different point in time; there is no **atomic commit between PostgreSQL and Kafka** merely by naming a table “outbox.”

A publisher can:

1. Send to Kafka successfully.
2. Crash before marking the outbox row `published_at`.
3. Restart and publish **the same event again**.

Therefore, an outbox typically provides at-least-once delivery with the risk of duplicates, and the consumer must be idempotent. A test that only sees an event appear once under normal conditions does not prove duplicates can never occur.

### 3.2. A Producer-ACKed Event Does Not Guarantee Projection Commit

A successful Kafka producer `send(...).get(...)` proves the broker accepted the record according to the acknowledgment configuration; it **does not** prove the consumer has read, processed, and committed the projection.

Similarly, a consumer having polled an event **does not** prove the projection DB transaction has committed. Tests should choose the observation boundary closest to the business contract: if the GET API reads `order_summaries`, observe **that GET API or projection database**.

## 4. Test Oracle: Which Convergence Condition Is Truly Meaningful?

A good wait condition must be a **specific predicate**, repeatedly observable, free of side effects, and independent of thread timing. For example:

```text
An order with orderId = X must exist in order_summaries,
customerId = C-42,
totalMinor = 1999,
status = NEW,
version = 1,
and there must be exactly one row matching orderId.
```

Weak condition:

```java
await().until(() -> repository.count() > 0);
```

Because the test can pass due to data from another test, another customer, or an old order. A condition that is still weaker than desired:

```java
await().until(() -> repository.existsById(orderId));
```

It only proves **a row exists**, not that the amount/status/tenant is right. If the consumer inserts a row with wrong defaults and updates it later, the test can pass prematurely.

Good condition:

```java
await()
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() -> {
            OrderSummary summary =
                    findSummary(orderId).orElseThrow();

            assertThat(summary.customerId())
                    .isEqualTo(customerId);
            assertThat(summary.totalMinor())
                    .isEqualTo(1999L);
            assertThat(summary.status())
                    .isEqualTo("NEW");
            assertThat(summary.version())
                    .isEqualTo(1L);
        });
```

The pattern above illustrates Awaitility + AssertJ with the `findSummary` helper and imports shown later. `untilAsserted` retries the assertions until all pass together or the deadline expires. If the query may not yet find a row, `orElseThrow()` makes the iteration fail transiently; ensure that retried exceptions truly represent “not yet converged” rather than a **serious DB/config error** being swallowed indefinitely.

### 4.1. Conditions Must Be Anchored to a Unique Identity

Avoid querying by a generic status like “at least one PAID order.” Use:

- A unique `orderId`/`eventId` generated by the test itself.
- The appropriate tenant/customer ID.
- The aggregate version (`version`) or monotonic timestamp per contract.
- Exact business values (amount, status, owner).
- Cardinality and absence of duplicate side effects if required.

A late event from a previous run can cause an overly broad condition to false-pass. Dedicated UUIDs and database/schema isolation help prevent this.

### 4.2. Observe the API or the Database?

| Observation target | What it proves | Limitation |
| --- | --- | --- |
| Query `order_summaries` via JDBC | Consumer committed projection data readable from DB | Does not prove the GET API reads the right projection/cache. |
| Call HTTP `GET /api/orders/{id}` | Reader/controller path returns expected state | May return from another source/cache; must understand the architecture. |
| Consume Kafka record via test consumer | Event was emitted by broker and received by test consumer | Does not prove the production consumer/projection processed it. |
| Query outbox `published_at` | Publisher updated the marker in DB | Does not guarantee the business consumer committed. |
| Read mock service request journal | An outbound request was made to the stub | Does not prove the real remote provider processed it. |

If the requirement is “users see the order via the GET API,” the best integration test waits for the **GET API to return the expected representation** and, when helpful for diagnostics, also inspects PostgreSQL/Kafka. Do not wait solely on `published_at` and assume the reader is definitely updated.

### 4.3. Test Conditions Must Match the Business Model

An order may transition `NEW → PAID → SHIPPED`. If the projection updates quickly, a test waiting strictly for `NEW` **after a PAID event has already been emitted** may miss the valid intermediate state. When the contract only requires reaching at least version 2 and `PAID`, use a predicate for the final state; when verifying a sequence of state transitions, instrument/observe **event history** instead of polling a current-state table to catch each transient moment.

## 5. Why `Thread.sleep` Is an Anti-Pattern in Eventual-Consistency Tests

What not to do:

```java
orderService.createOrder(command);

Thread.sleep(3_000);

OrderSummary result = projectionRepository.findById(orderId)
        .orElseThrow();
assertThat(result.status()).isEqualTo("NEW");
```

Problems:

1. **Not condition-driven:** the test sleeps 3 seconds even if the row is already right after 25 ms.
2. **Arbitrary threshold:** there is no basis for why 3 seconds suffices on every runner.
3. **Flaky under slowness:** database/container/JIT/Kafka rebalancing makes tests occasionally exceed the threshold.
4. **Hard to diagnose:** the test does not report what state was observed while waiting.
5. **Masks bugs:** raising sleep to 30 seconds can hide a consumer stuck in continuous retries.

**Waiting on a condition with a deadline** solves most of these issues:

```java
await("projection for " + orderId)
        .atMost(Duration.ofSeconds(20))
        .pollDelay(Duration.ZERO)
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
                assertThat(loadSummary(orderId))
                        .hasValueSatisfying(summary ->
                                assertThat(summary.status())
                                        .isEqualTo("NEW")));
```

The test can finish early as soon as the condition holds, and fails if the deadline expires. It **does not guarantee** the system converges within 20 seconds in production; 20 seconds is only the test's observation budget in this CI environment.

### 5.1. Awaitility Is a Tool, Not a Definition of Correctness

Awaitility helps repeat assertions with a timeout:

| Component | Meaning | Common misconception |
| --- | --- | --- |
| `atMost(20s)` | Deadline allowed to wait for the condition | Not a proven upper latency bound for all operations. |
| `pollInterval(200ms)` | Frequency of reading state | Not the guaranteed consumer speed. |
| `pollDelay(ZERO)` | Allows checking immediately the first time | Does not make the data synchronous. |
| `untilAsserted(...)` | Re-runs assertions until they pass | Does not turn a weak assertion into a valid one. |
| `until(supplier, matcher)` | Waits for value matching matcher | Supplier must read state without side effects. |
| `failFast(...)` if used | Stops upon evidence of unrecoverable error | Must distinguish terminal errors from normal in-progress state. |

For typical test cases, polling every 100–500 ms with a deadline of a few to tens of seconds can be an **illustrative** starting point, not a universal rule. Choose values based on SLOs, CI environment, DB cost, consumer startup, and risk level. Do not poll every 1 ms and cause hundreds of tests to hammer the database with queries.

### 5.2. Only Retry Transient State, Do Not Swallow Every Exception

An assertion `findSummary(id).orElseThrow()` can fail transiently before the projector inserts the row. However, if the query hits:

- Wrong table name because migrations did not run.
- PostgreSQL shut down.
- Missing SELECT privileges.
- Wrong schema/column mapping.

then continuing to poll without surfacing the cause is a **setup error, not eventual consistency**. It is better for the helper to return `Optional.empty()` when **no row exists**, while letting other SQL/config errors propagate and be reported clearly:

```java
Optional<OrderSummary> findSummary(UUID id) {
    List<OrderSummary> rows = jdbc.query(
            "select order_id, customer_id, total_minor, status, version "
                    + "from order_summaries where order_id = ?",
            (rs, index) -> new OrderSummary(
                    rs.getObject("order_id", UUID.class),
                    rs.getObject("customer_id", UUID.class),
                    rs.getLong("total_minor"),
                    rs.getString("status"),
                    rs.getLong("version")),
            id);
    return rows.stream().findFirst();
}
```

This illustrative example uses `JdbcTemplate` and an `OrderSummary` record declared later; the query returns an empty list when the row does not yet exist. Connection/SQL errors are still thrown by Spring JDBC, separating infrastructure failures from the **waiting** state.

### 5.3. Avoid Hand-Rolled Loops Without a Deadline

Do not use:

```java
while (projectionRepository.findById(orderId).isEmpty()) {
    // Infinite busy-wait, burns CPU and can hang CI.
}
```

If not using Awaitility, you can still write polling with a monotonic clock, deadline, interval, and careful interruption handling. However, hand-rolled loops are more error-prone around timeouts, exceptions, sleep between polls, and diagnostics. For Java integration tests, Awaitility is usually clearer and more concise.

## 6. Running Example: Command Store, Transactional Outbox, and Projection

Let us model an order management application:

```mermaid
flowchart TB
    HTTP["POST /api/orders"] --> CMD["OrderApplicationService"]
    CMD --> TX["PostgreSQL transaction"]
    TX --> ORD[("orders")]
    TX --> OUT[("outbox_events")]
    OUT --> PUB["Outbox publisher"]
    PUB --> KAF[("Kafka topic: order.events")]
    KAF --> CON["OrderProjector consumer"]
    CON --> PTX["Independent DB transaction"]
    PTX --> DEDUP[("processed_events")]
    PTX --> PROJ[("order_summaries")]
    GET["GET /api/order-summaries/{id}"] --> PROJ
```

To keep the example focused, **both the command tables and projection tables reside in one PostgreSQL Testcontainer** but are updated across **two independent transactions**: command commits first, consumer commits later. This remains a valid eventual-consistency path even on the same database engine. If production uses two separate databases, tests can provision two containers/datasources; what matters is that **no synchronous transaction spans command and projection**.

### 6.1. Illustrative PostgreSQL Schema

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_minor BIGINT NOT NULL CHECK (total_minor >= 0),
    version BIGINT NOT NULL CHECK (version >= 1)
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events (created_at, event_id)
    WHERE published_at IS NULL;

CREATE TABLE order_summaries (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_minor BIGINT NOT NULL,
    version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

This is a **lesson schema**, not a pre-existing learner schema. In a real project, run Flyway/Liquibase migrations matching the application version in integration tests; do not let Hibernate auto-generate a schema different from production and conclude the real outbox path works.

This design separates:

- `orders`: source of truth for business state.
- `outbox_events`: intent to emit an event committed atomically with the order.
- `order_summaries`: query-facing projection that may lag behind temporarily.
- `processed_events`: idempotency trail keyed by event ID and consumer.

### 6.2. Event Contract: Identity, Version, and Full-State Payload

We use an event **carrying the full state** of the order at a specific version:

```java
import java.util.UUID;

public record OrderStateChanged(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        String status,
        long totalMinor,
        long version) {
}
```

`eventId` is the unique identity of the **event**, while `orderId` identifies the **aggregate**. Two different events can share `orderId` with different versions; a single event can be delivered **multiple times** with the same `eventId`.

`version` is a monotonic aggregate version managed by the command side. Because the payload carries **full state**, the projector can retain the highest version without applying every delta change in order; with **delta events** (e.g., “add 10”), you cannot arbitrarily skip version 1 if version 2 arrives first. In that case, ordering guarantees, buffering/replay, or a different data design is required.

### 6.3. Command Transaction Writes Both Order and Outbox

Example Spring JDBC service:

```java
import java.util.UUID;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {

    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;

    public OrderApplicationService(
            JdbcTemplate jdbc, ObjectMapper mapper) {
        this.jdbc = jdbc;
        this.mapper = mapper;
    }

    @Transactional
    public UUID createOrder(UUID orderId, UUID customerId,
                            long totalMinor) {
        if (totalMinor < 0) {
            throw new IllegalArgumentException(
                    "totalMinor must be non-negative");
        }

        jdbc.update("""
                INSERT INTO orders(
                    id, customer_id, status, total_minor, version)
                VALUES (?, ?, 'NEW', ?, 1)
                """, orderId, customerId, totalMinor);

        OrderStateChanged event = new OrderStateChanged(
                UUID.randomUUID(), orderId, customerId,
                "NEW", totalMinor, 1L);
        try {
            String payload = mapper.writeValueAsString(event);
            jdbc.update("""
                    INSERT INTO outbox_events(
                        event_id, aggregate_id, aggregate_version,
                        event_type, payload)
                    VALUES (?, ?, ?, 'OrderStateChanged', CAST(? AS jsonb))
                    """,
                    event.eventId(), orderId, event.version(), payload);
        } catch (JsonProcessingException e) {
            throw new IllegalStateException(
                    "Cannot serialize outbox event", e);
        }
        return orderId;
    }
}
```

In this model, both INSERT statements run in **the same Spring-managed PostgreSQL transaction**, provided the service is invoked through a Spring proxy using the same `DataSource`/transaction manager. If serialization fails or the outbox insert fails, a runtime exception rolls back the transaction by default; never return success and drop the event.

**Correctness only on the command side:** after `createOrder` returns and the transaction commits, `orders` and `outbox_events` exist, while `order_summaries` **does not necessarily have a row yet**. This is precisely the eventual consistency window that the test must observe within bounds.

Do not place `@Transactional` on the test method when you want the command to truly commit and be visible to a consumer running in another transaction. Test-managed transaction rollback often prevents the consumer from **ever seeing** uncommitted outbox rows.

### 6.4. Outbox Publisher: Sending Committed Events and Accepting Possible Duplicates

A minimal publisher can select unpublished outbox rows, send to Kafka, and mark them published. The example below **illustrates the logic** and omits full production batching/backoff/leasing/observability:

```java
import java.util.List;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OutboxPublisher {

    private final JdbcTemplate jdbc;
    private final KafkaTemplate<String, String> kafka;

    record PendingEvent(
            UUID eventId, UUID aggregateId, String payload) {}

    public OutboxPublisher(
            JdbcTemplate jdbc,
            KafkaTemplate<String, String> kafka) {
        this.jdbc = jdbc;
        this.kafka = kafka;
    }

    @Transactional
    public void publishAvailable() {
        List<PendingEvent> pending = jdbc.query("""
                SELECT event_id, aggregate_id,
                       payload::text AS payload
                FROM outbox_events
                WHERE published_at IS NULL
                ORDER BY created_at, event_id
                LIMIT 25
                FOR UPDATE SKIP LOCKED
                """,
                (rs, rowNum) -> new PendingEvent(
                        rs.getObject("event_id", UUID.class),
                        rs.getObject("aggregate_id", UUID.class),
                        rs.getString("payload")));

        for (PendingEvent event : pending) {
            try {
                kafka.send(
                        "order.events",
                        event.aggregateId().toString(),
                        event.payload()
                ).get(10, TimeUnit.SECONDS);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(
                        "Interrupted publishing outbox", interrupted);
            } catch (Exception failure) {
                throw new IllegalStateException(
                        "Kafka publish failed", failure);
            }

            jdbc.update("""
                    UPDATE outbox_events
                    SET published_at = now()
                    WHERE event_id = ?
                      AND published_at IS NULL
                    """, event.eventId());
        }
    }
}
```

**Why must its limits be stated explicitly?** This snippet holds PostgreSQL transaction/row locks while waiting on Kafka network I/O. It is easy to understand for a lesson and small tests, but it is **not** an optimal high-throughput design: you must consider publisher leases/claims, retry/backoff, lock duration, batch sizing, parallelism, and recovery. A successful `kafka.send(...).get()` only indicates the broker responded to the producer per configuration; the transaction marking `published_at` can still roll back or crash after the broker receives the event.

When a crash happens in the gap “Kafka received it, DB has not committed the marker yet,” the outbox row can be republished. Hence **consumer-side deduplication** is mandatory to avoid duplicating side effects.

For integration tests, you can call `outboxPublisher.publishAvailable()` **after the command transaction commits**, rather than waiting for a cron/scheduler running at unpredictable times. That verifies real Kafka publishing code, though it **does not prove the production scheduler triggers properly**; the scheduler needs its own test if that poses a risk.

### 6.5. Consumer: Idempotent Upsert and No Version Regression

Example projector using `JdbcTemplate` and an independent transaction:

```java
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderProjector {

    private final JdbcTemplate jdbc;

    public OrderProjector(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderStateChanged event) {
        int inserted = jdbc.update("""
                INSERT INTO processed_events(
                    consumer_name, event_id)
                VALUES ('order-projector', ?)
                ON CONFLICT DO NOTHING
                """, event.eventId());

        if (inserted == 0) {
            return; // Same eventId already processed successfully.
        }

        jdbc.update("""
                INSERT INTO order_summaries(
                    order_id, customer_id, status,
                    total_minor, version, updated_at)
                VALUES (?, ?, ?, ?, ?, now())
                ON CONFLICT (order_id)
                DO UPDATE SET
                    customer_id = EXCLUDED.customer_id,
                    status = EXCLUDED.status,
                    total_minor = EXCLUDED.total_minor,
                    version = EXCLUDED.version,
                    updated_at = now()
                WHERE order_summaries.version < EXCLUDED.version
                """,
                event.orderId(),
                event.customerId(),
                event.status(),
                event.totalMinor(),
                event.version());
    }
}
```

Marking the **event as processed** and **updating the projection** happen in the same DB transaction. If the upsert fails, the transaction rolls back `processed_events` as well; the message can be retried according to consumer policy. For an event with the **same `eventId`**, a subsequent attempt sees the unique key already exists and skips repeating the side effect.

The clause:

```sql
WHERE order_summaries.version < EXCLUDED.version
```

prevents an older-version event from overwriting newer state. For example, if version 2 of an order was applied and version 1 arrives later, the row keeps version 2. This is **only valid** when events carry a **full-state snapshot** at that version; if a message is a delta “add 10,” skipping an older version corrupts the total. When processing deltas, you must store/enforce ordering or choose a different design.

**Additional checks needed:** validate event schema, disallow untrusted events from setting an unauthorized customer/tenant, handle conflicts if two events have different `eventId` values at the same version with different payloads, and record/reconcile divergence. A version guard prevents regression but **does not by itself prove** that every latest state has arrived.

### 6.6. Kafka Listener Invoking Projector via a Real Spring Bean

Example if the JSON event is deserialized by the Kafka consumer as a `String`:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.core.JsonProcessingException;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventsListener {

    private final ObjectMapper mapper;
    private final OrderProjector projector;

    public OrderEventsListener(
            ObjectMapper mapper,
            OrderProjector projector) {
        this.mapper = mapper;
        this.projector = projector;
    }

    @KafkaListener(
            topics = "order.events",
            groupId = "order-projector")
    public void consume(String payload)
            throws JsonProcessingException {
        OrderStateChanged event = mapper.readValue(
                payload, OrderStateChanged.class);
        projector.apply(event);
    }
}
```

Here the Kafka listener runs on a Spring Kafka container/thread, while the projector is a separate Spring bean with `@Transactional`, so `apply` is invoked through a proxy and the projection transaction commits when the method returns normally. Kafka acknowledgment/offset commit and the database transaction **do not automatically commit atomically together**. If the DB commits and the consumer crashes before committing the Kafka offset, the event is redelivered; idempotency handles the duplicate.

In practice, when offsets commit depends on `AckMode`, consumer group, error handler, retry/DLT, and Spring Kafka configuration. Do not assume “returning from the listener means Kafka and PostgreSQL committed atomically.” Fault/restart tests should specifically check the case where DB succeeds while the offset remains uncommitted.

### 6.7. Four Crucial Invariants to Protect

| Invariant | Expected condition | Required test data |
| --- | --- | --- |
| Atomic command/outbox | When an order commits, its corresponding event exists in outbox | New order, committed eventId/aggregateId and payload. |
| Eventual projection | After publish/consume, summary reaches exact final state | Unique orderId, customerId, amount, status, version. |
| Idempotent processing | Reprocessing the same eventId does not duplicate side effects | Send/call apply with the same event twice; check processed log and projection. |
| Monotonic projection | Lower version does not regress state | Event version 2 before version 1. |

A test with only `assertThat(summary).isNotNull()` does not protect all four invariants. Choose the right assertions for each test, including **negative conditions** and exact identities.

## 7. JUnit 5 + Spring Boot + Testcontainers: Waiting for Projection via Real Kafka

The following test suite uses:

- PostgreSQL Testcontainers: real schema/migrations, command/outbox/projection, and idempotency records.
- Kafka Testcontainers: real topic and broker, real producer/consumer network clients.
- Spring TestContext: wires `OrderApplicationService`, `OutboxPublisher`, `OrderEventsListener`, and `OrderProjector` as real beans.
- Awaitility: waits for **specific data conditions** instead of sleep.
- JUnit Jupiter/AssertJ: checks outcomes and explicit bounds.

### 7.1. Preparing Dependencies and Test Configuration

Assume the project uses Spring Boot 3.x, Spring JDBC, Spring Kafka, PostgreSQL driver, Jackson, JUnit 5, AssertJ, Awaitility, and compatible PostgreSQL/Kafka Testcontainers modules. For example, using Kafka module API `org.testcontainers.kafka.KafkaContainer` with image `apache/kafka-native:3.8.0`; depending on your Testcontainers version, the supported class/module or image may differ. **Always use the exact dependency versions and Kafka image verified by your project's CI.**

If using Flyway, migrations must create **the four tables in section 6.1**. Do not let Hibernate auto-generate a schema solely for tests and claim production migrations are verified.

The test assumes the Kafka topic `order.events` is created before the producer/listener uses it—for example, by declaring a `NewTopic` bean via `KafkaAdmin`:

```java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration(proxyBeanMethods = false)
class OrderTopicsConfig {

    @Bean
    NewTopic orderEventsTopic() {
        return TopicBuilder.name("order.events")
                .partitions(1)
                .replicas(1)
                .build();
    }
}
```

This is an illustrative configuration for a **single-instance test broker**. Production usually has multiple partitions/replicas and dedicated topic management policies; the test does not prove ordering across partitions. For the same order, the publisher uses `orderId` as the key so events have a chance of landing on the same partition, though that alone does not prevent out-of-order versions caused by retries or multiple sources.

For tests creating a new consumer group, `auto-offset-reset=earliest` helps the consumer pick up events published before the group has a committed offset. In a shared production environment, do not arbitrarily change offset reset or group IDs without understanding the impact.

### 7.2. Integration Test Harness: Two Containers and Dynamic Properties

```java
import java.time.Duration;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

@SpringBootTest(properties = {
        "spring.kafka.consumer.auto-offset-reset=earliest",
        "spring.kafka.producer.key-serializer="
            + "org.apache.kafka.common.serialization.StringSerializer",
        "spring.kafka.producer.value-serializer="
            + "org.apache.kafka.common.serialization.StringSerializer",
        "spring.kafka.consumer.key-deserializer="
            + "org.apache.kafka.common.serialization.StringDeserializer",
        "spring.kafka.consumer.value-deserializer="
            + "org.apache.kafka.common.serialization.StringDeserializer"
})
@Testcontainers
class OrderProjectionIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static final KafkaContainer kafka = new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void infrastructure(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
                postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
                postgres::getUsername);
        registry.add("spring.datasource.password",
                postgres::getPassword);
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired OrderApplicationService commands;
    @Autowired OutboxPublisher outboxPublisher;
    @Autowired OrderProjector projector;

    record OrderSummary(
            UUID orderId,
            UUID customerId,
            String status,
            long totalMinor,
            long version) {
    }

    List<OrderSummary> summaries(UUID orderId) {
        return jdbc.query("""
                SELECT order_id, customer_id, status,
                       total_minor, version
                FROM order_summaries
                WHERE order_id = ?
                """,
                (rs, index) -> new OrderSummary(
                        rs.getObject("order_id", UUID.class),
                        rs.getObject("customer_id", UUID.class),
                        rs.getString("status"),
                        rs.getLong("total_minor"),
                        rs.getLong("version")),
                orderId);
    }

    // The @Test methods in the following sections belong to this class.
}
```

**Explicit assumption:** the real project application imports/scans the beans in section 6 and has the matching migrations, datasource, and Kafka topic; if `@SpringBootTest` on an application also requires Redis or another HTTP service at startup, supply the scoped dependency or configure a suitably narrowed test context. The harness snippet **is not a standalone runnable application when those beans are missing**.

With Testcontainers, a static `@Container` lives for the class lifecycle; test methods must use fresh identity data or intentional cleanup. Do not place `@Transactional` on the test class/method so the Kafka consumer can read committed service transactions.

### 7.3. Primary Test: Command Commits and Read Model Eventually Converges

```java
@Test
void committedOrderEventuallyAppearsInProjection() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    // When the @Transactional method returns, the command transaction
    // has committed because the test is not inside an outer transaction.
    commands.createOrder(orderId, customerId, 1999L);

    Long commandRows = jdbc.queryForObject("""
            SELECT count(*)
            FROM orders
            WHERE id = ? AND customer_id = ?
                  AND total_minor = 1999 AND version = 1
            """, Long.class, orderId, customerId);
    assertThat(commandRows).isEqualTo(1L);

    Long outboxRows = jdbc.queryForObject("""
            SELECT count(*)
            FROM outbox_events
            WHERE aggregate_id = ?
              AND aggregate_version = 1
              AND event_type = 'OrderStateChanged'
            """, Long.class, orderId);
    assertThat(outboxRows).isEqualTo(1L);

    // Invoke the real publisher after commit: producer sends to real Kafka.
    // Do not wait on a scheduler in this test.
    outboxPublisher.publishAvailable();

    await("projection of order " + orderId)
            .atMost(Duration.ofSeconds(20))
            .pollDelay(Duration.ZERO)
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                assertThat(summaries(orderId))
                        .containsExactly(new OrderSummary(
                                orderId, customerId,
                                "NEW", 1999L, 1L));
            });
}
```

**Evidence obtained:**

1. The command side committed `orders` and `outbox_events` for the isolated identity.
2. The real publisher read the outbox and sent to `order.events` via a real Kafka broker.
3. The consumer received the JSON event and invoked the real projector bean.
4. The projection transaction committed successfully and **a fresh JDBC query** observed the exact row.
5. The test finishes as soon as the condition holds, or fails after at most 20 seconds.

Not yet proven: whether the publisher scheduler fires automatically on production schedules; crash recovery; zero data loss under every failure mode; production throughput/SLO; multi-broker Kafka cluster; or HTTP endpoint representation.

**Why not assert “projection is empty” right after the command?** A consumer can update very quickly if a publisher/scheduler is running; in an eventually consistent system, **convergence can happen almost instantaneously**, so asserting “the row definitely does not exist yet” is a flawed timing-race test. To test pre-processing state, intentionally **control/gate the publisher or consumer** instead of relying on timing luck.

### 7.4. Reading the Projection via API When the Contract Targets an HTTP Consumer

If users read the projection via:

```http
GET /api/order-summaries/{orderId}
```

and that is the contract to protect, you can use `MockMvc` or a real HTTP client inside the condition:

```java
await("GET summary " + orderId)
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
                mvc.perform(get(
                            "/api/order-summaries/{id}", orderId))
                        .andExpect(status().isOk())
                        .andExpect(jsonPath("$.orderId")
                                .value(orderId.toString()))
                        .andExpect(jsonPath("$.status")
                                .value("NEW"))
                        .andExpect(jsonPath("$.totalMinor")
                                .value(1999)));
```

This snippet assumes the application has a real GET endpoint, appropriate MockMvc/`get`/matcher imports, and configured authentication policy. If the endpoint initially returns `404` until the projection exists, `untilAsserted` will retry that assertion until the deadline.

However, if the API returns `401` due to a missing Bearer token or `500` due to a broken schema, do not mask that failure indefinitely as a “waiting” state. A stronger design ensures the condition **only treats 404 or a stale version as transient**, failing fast on 401/403/5xx unless explicitly part of the scenario. Do not disable security filters or inject unintended mock users just to make Awaitility pass.

### 7.5. Do Not Use `@Transactional` on an Async Test Spanning Two Threads

Common mistake:

```java
@Transactional
@Test
void wrongAsyncTest() {
    commands.createOrder(orderId, customerId, 1999L);

    await().atMost(Duration.ofSeconds(20))
            .untilAsserted(() -> {
                assertThat(summaries(orderId)).hasSize(1);
            });
}
```

When Spring TestContext starts a transaction for the test method, `commands.createOrder` can **participate in that transaction** rather than committing when it returns. A publisher running on another transaction/thread will not see the uncommitted outbox row; the consumer gets no event. The test times out even though production logic is correct. Worse, reading from the same test transaction can see uncommitted rows that later roll back at the end, yielding misleading conclusions about commits.

**Correct way to test async flows after commit:** have no outer test transaction, call the service through a Spring proxy so the command transaction commits, then observe via an independent connection/transaction. If using `TestTransaction`, explicitly manage ending/committing it before waiting, and perform cleanup since committed data will not auto-rollback.

## 8. Testing Duplicates and Out-of-Order Events: Convergence Alone Is Not Safe

Eventual consistency is not merely “eventually seeing a row”; the system must also behave properly under **duplicate deliveries** and **arrival orders different from creation order**.

### 8.1. Projection Test Against Real PostgreSQL: Duplicate Event

With a fixed event identity:

```java
@Test
void duplicateEventDoesNotDuplicateProjectionOrSideEffects() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    OrderStateChanged event = new OrderStateChanged(
            eventId, orderId, customerId,
            "NEW", 1999L, 1L);

    projector.apply(event);
    projector.apply(event);

    assertThat(summaries(orderId))
            .containsExactly(new OrderSummary(
                    orderId, customerId, "NEW", 1999L, 1L));

    Long processed = jdbc.queryForObject("""
            SELECT count(*)
            FROM processed_events
            WHERE consumer_name = 'order-projector'
              AND event_id = ?
            """, Long.class, eventId);
    assertThat(processed).isEqualTo(1L);
}
```

This test **calls the real projector bean twice**, letting the database verify that unique deduplication and upsert work; Kafka is unnecessary for this case because it tests **handler idempotency**. Each `apply` call runs in an independent transaction when invoked through the Spring proxy from a test with no outer transaction.

To test **end-to-end Kafka duplicate delivery**, send the same payload/eventId twice through a real `KafkaTemplate`, then **wait for evidence that the consumer received/processed both delivery attempts** (such as a test probe/latch instrumented in the listener or appropriate consumer progress), and only then assert that the projection still has one row and side effects were not duplicated. **Do not** publish twice and inspect the row immediately: the consumer may not have processed the second delivery yet, producing a false pass.

### 8.2. Out-of-Order: Version 2 Arrives Before Version 1

```java
@Test
void olderEventCannotOverwriteNewerProjection() {
    UUID orderId = UUID.randomUUID();
    UUID customerId = UUID.randomUUID();

    OrderStateChanged newer = new OrderStateChanged(
            UUID.randomUUID(), orderId, customerId,
            "PAID", 1999L, 2L);
    OrderStateChanged older = new OrderStateChanged(
            UUID.randomUUID(), orderId, customerId,
            "NEW", 1999L, 1L);

    projector.apply(newer);
    projector.apply(older);

    assertThat(summaries(orderId))
            .containsExactly(new OrderSummary(
                    orderId, customerId, "PAID", 1999L, 2L));
}
```

Because the event carries a **full snapshot**, PostgreSQL's `WHERE order_summaries.version < EXCLUDED.version` retains the highest version. Tests should also cover **same version with a different payload** to enforce a clear policy: reject/quarantine with a divergence alert rather than silently treating conflicting events as equivalent.

**Kafka ordering note:** Kafka only guarantees record ordering within **a single partition** under producer/broker/consumer conditions; there is no global order across partitions. Using aggregate ID as the key is typically part of a per-aggregate ordering design, yet retries, multiple producers, reprocessing, or external integrations still require version/idempotency checks.

### 8.3. Dedup Records and Projections Must Commit Together

If `processed_events` is written in transaction A and the summary is updated in transaction B, the following can happen:

1. Mark the event as successfully processed.
2. Crash before updating the summary.
3. Redelivery sees the event is already processed and skips it.
4. The projection **never converges** even though the broker redelivered the message.

That is a severe bug. Place the dedup insert and upsert in the same PostgreSQL transaction as in `OrderProjector.apply`, then write a fault-injection test for upsert failure: both the processed marker and summary must roll back. If the projection uses a different database or triggers an HTTP side effect outside the DB transaction, dedicated idempotency/compensation is needed—a single local transaction cannot span both.

## 9. Testing Non-Converged States Without Timing Luck

Sometimes you must prove the API **can return stale data during lag** while still honoring its contract, or test timeouts/fallbacks when a downstream pauses. Do not use `Thread.sleep` to keep a consumer “slow enough”; control an **explicit boundary**.

### 9.1. Controlled Gate: Pausing the Projector Before Processing

A test harness can use:

- A test-only pause/resume hook in the publisher/consumer.
- A `CountDownLatch` blocking right before the projection commit.
- A mock/controlled scheduler for the **trigger**, while keeping real DB/Kafka when needed.
- Pausing the Kafka listener container via its lifecycle management API, then intentionally resuming it.

Verification sequence:

```text
Given: Consumer is held at a test-controlled gate.
When:  Command commits and the event is published.
Then:  Read model may not yet have the order per contract.
When:  Test releases the gate / resumes the consumer.
Then:  Bounded-wait until the row reaches version 1.
```

The pre-release check must be anchored to **proof that the gate has taken effect**, not merely “immediately after create there is surely no row.” If the consumer was already running before the gate took control, the “not yet present” assertion still races.

### 9.2. Real Infrastructure Failure vs. Temporary Absence of Projection

To test Kafka being down or the consumer not running:

1. Keep the command DB running with committed outbox events.
2. Stop/interrupt the broker or consumer using a deterministic test mechanism.
3. Prove the command API does not falsely report projection success when absent.
4. Wait with a deadline and expect timeout (or fallback) per contract.
5. Restore the broker/consumer, let the publisher retry, and wait for convergence.

For timeout cases, **the test expects non-convergence within a specific window**, so you must control the dependency and verify it is actually interrupted before starting the deadline. Do not use a fake 1 ms timeout and claim the system is inconsistent.

### 9.3. Stopping a Wait Is Not Stopping the System

When `await.atMost(20s)` throws `ConditionTimeoutException`, the only certainty is that **the predicate was not observed true within that interval**. The consumer might converge at second 21; the event might be a poison message; Kafka might be disconnected; the projector might hit a SQL error; or the test condition might be wrong.

A **test** timeout does not by itself prove the event was lost or that the system violates eventual consistency in theory. It proves the system **did not meet the test's deadline / defined operational criterion** on that run. Calling it an SLO violation requires an official deadline and representative measurements.

## 10. Diagnosing Timeouts: Do Not Just Raise `atMost`

A failure after 20 seconds should provide enough trace evidence to pinpoint the bottleneck:

| Check | Question | How to observe |
| --- | --- | --- |
| Command row | Did the order commit? | `SELECT` from an independent connection by orderId. |
| Outbox row | Was the event written with the order? | `event_id`, `aggregate_id`, `aggregate_version`, payload. |
| Publish marker | Did the publisher mark it sent? | `published_at` and publisher logs. |
| Kafka record | Did the broker receive the event? | Independent test consumer / offset / scoped producer ACK. |
| Consumer group | Is a listener assigned partitions and reading offsets? | Group lag/assignment/rebalance logs. |
| Deserialization | Can the consumer parse JSON/event schema? | Exception chain, DLT/poison event logs. |
| Projection transaction | Did SQL upsert/constraints/locks succeed? | PostgreSQL errors, transaction commit, SQLState. |
| Dedup marker | Was the event falsely treated as duplicate? | `processed_events` by consumer/event ID. |
| Projection row | Does the row exist with right status/version/tenant? | Uncached DB `SELECT` by orderId. |
| Test predicate | What is the assertion waiting for? | Expected/last observed state, deadline/poll interval. |

### 10.1. Capturing Evidence on Awaitility Timeout

Example combining Awaitility with a safe snapshot:

```java
import org.awaitility.core.ConditionTimeoutException;

try {
    await("order projection " + orderId)
            .atMost(Duration.ofSeconds(20))
            .pollInterval(Duration.ofMillis(200))
            .untilAsserted(() -> {
                assertThat(summaries(orderId))
                        .containsExactly(expectedSummary);
            });
} catch (ConditionTimeoutException timeout) {
    Long outboxPending = jdbc.queryForObject("""
            SELECT count(*)
            FROM outbox_events
            WHERE aggregate_id = ?
              AND published_at IS NULL
            """, Long.class, orderId);

    List<OrderSummary> lastSeen = summaries(orderId);

    throw new AssertionError(
            "Projection did not converge; orderId=" + orderId
                    + ", unpublishedOutbox=" + outboxPending
                    + ", lastSeen=" + lastSeen,
            timeout);
}
```

This snippet assumes `expectedSummary` and helper `summaries` exist in the test. Log only **synthetic test data** and safe metadata; never log raw messages containing PII, API keys, or production bearer tokens. For SQL/schema or broker errors, preserve the root cause rather than swallowing exceptions with an overly broad `ignoreExceptions()`.

### 10.2. Common Symptoms and Likely Causes

| Symptom | High-probability cause | Remediation direction |
| --- | --- | --- |
| No row in `orders` | Command rolled back/did not commit, wrong test transaction boundary | Check service proxy, `@Transactional` on test, validation/constraints. |
| `orders` present, no outbox row | Two tables written in separate transactions or event insert failed | Enforce atomic command/outbox, test rollback. |
| Outbox exists, `published_at` null | Publisher did not run, crashed, or Kafka error | Trigger/schedule, retries, producer error logs. |
| `published_at` set, Kafka has no record | Wrong topic/bootstrap/ACL, wrong test consumer group or premature mark | Check producer ACK, broker offsets/topic. |
| Kafka has event, projection missing | Listener unassigned, deserialization/handler error, tx rollback | Consumer logs, DLT, version/schema, DB exceptions. |
| Projection row present, wrong amount | Mapper schema mismatch or stale payload | Assert event JSON and projector mapping, not just existence. |
| Projection stuck at lower version | Consumer lag/out-of-order event or newer event never arrived | Compare aggregate versions and Kafka offsets. |
| State went from PAID back to NEW | Stale event overwrote state | Version guard/ordering/idempotency. |
| Test only fails when run in suite | Shared broker group/DB IDs/topic, races/CI resources | Unique IDs, isolation, listener readiness. |
| Repeated polls return same stale state | Cache/transaction snapshot, uncommitted write, or broken listener | Fresh JDBC reads, transaction isolation, handler health. |

**Do not treat increasing `atMost(20s)` to 120 seconds as a fix** if the outbox publisher is not running at all. Raising the deadline is only justified after proving the system works and showing the previous budget did not reflect environment/test SLOs.

## 11. Choosing Deadlines, Poll Intervals, and “Fast Enough” Criteria

There is no single `atMost` value valid for every integration test. Distinguish between:

1. **Functional correctness:** the condition holds within a reasonable test window.
2. **Test infrastructure timeout:** preventing the suite from hanging forever when Kafka/DB/consumer fails.
3. **Product SLO:** promised convergence time at a defined percentile and load level.
4. **Service startup budget:** broker, containers, listener group rebalancing, and warmup can slow down the first request.

### 11.1. A Time-Budgeting Model

For a single event:

\[
T_{\text{observed}}
\approx T_{\text{publisher wait}}
+ T_{\text{Kafka dispatch}}
+ T_{\text{consumer wait}}
+ T_{\text{handler + DB commit}}
+ T_{\text{poll sampling}}.
\]

If Kafka/consumers were already started before measurement began, do not include container startup in event latency; if the test starts sending before listeners are ready, startup/rebalance may actually be included in the wait time. State **when measurement starts** clearly to avoid comparing non-equivalent numbers.

Illustrative example (not a mandatory SLO):

| Attribute | Example test value | Rationale |
| --- | --- | --- |
| Poll delay | `Duration.ZERO` | Allows finishing immediately when projection is already ready. |
| Poll interval | 200 ms | Fewer queries than busy-wait; ideal-case observation overhead is at most roughly one poll interval. |
| Deadline | 20 s | Leaves margin for CI container scheduling and consumer readiness, yet still fails finitely. |
| Assertion | Exact orderId/customerId/amount/status/version | Prevents false positives from stale/wrong data. |
| Failure diagnostics | Last observed row, pending outbox, Kafka/consumer logs | Pinpoints which stage failed to converge. |

Do not pick a deadline by observing 500 ms once locally and setting 550 ms for CI. Look at the distribution across multiple runs, CI load, warm/cold state, and test criticality.

### 11.2. Test Timeouts and SLOs Are Different

Suppose the product sets a goal:

```text
99.9% of order projections are updated within 3 seconds
after the command transaction commits,
measured under defined operational conditions.
```

A JUnit test running once with `atMost(20s)` **does not prove a 3-second SLO**. It only proves this single run converged no later than the 20-second deadline (plus polling observation error). Verifying an SLO requires measuring event/commit/projection timestamps with telemetry, sufficient sample sizes, target load levels, and defined percentile criteria—typically in load/performance tests or production monitoring.

Conversely, setting `atMost(3s)` on one local test also **does not prove** p99.9 without a representative sample distribution. You can have a separate **performance gate** for stable environments and a **correctness gate** waiting up to 20 seconds; the two gates answer different questions.

### 11.3. Measuring Time with the Right Clock

To measure duration within a single JVM, prefer a monotonic clock such as `System.nanoTime()`/`Duration` rather than subtracting `Instant.now()` in case NTP adjusts the wall clock. When measuring across multiple services, do not naively subtract timestamps from two hosts if clocks are unsynchronized; use distributed tracing/event-time metrics and account for clock skew.

Example measuring wait time only after command commit:

```java
long started = System.nanoTime();

await("projection " + orderId)
        .atMost(Duration.ofSeconds(20))
        .pollInterval(Duration.ofMillis(200))
        .untilAsserted(() ->
                assertThat(summaries(orderId))
                        .containsExactly(expectedSummary));

Duration observed = Duration.ofNanos(
        System.nanoTime() - started);
```

This is **test-observed duration**, not exact latency from `Tcommit` if there is delay before `started`, and it includes sampling. You can log histograms in suitable test environments, but avoid strict millisecond assertions tied to a fluctuating CI runner.

### 11.4. Polling Puts Load on the System Under Test

With 100 concurrent tests each polling every 10 ms, the system can receive thousands of queries per second purely from tests, slowing down the consumer itself and causing test-load-induced failures. Pick a sensible polling interval; if many tests monitor the same event stream, use a suitable signal/latch/probe to reduce queries. Still, **a signal that a listener ran does not replace asserting that the DB actually committed**.

## 12. Waiting for Positive Conditions vs. Proving Negative Conditions

### 12.1. Positive Liveness Condition

```java
await()
        .atMost(Duration.ofSeconds(20))
        .untilAsserted(() ->
                assertThat(summaries(orderId))
                        .containsExactly(expectedSummary));
```

Passes once the condition becomes true at least once. If a late event subsequently overwrites the row incorrectly, this test **will not detect it** unless a poll happens to land during the corrupted moment.

### 12.2. Safety Conditions Require Different Observation

For example, the requirement **order version never goes backward**. We can send two intentionally out-of-order events and assert the final state, as in `olderEventCannotOverwriteNewerProjection`. Because the test controls when `apply` is invoked, it provides much stronger evidence than “sleep 1 second and see no regression.”

If you want to verify a state **persists** over a window, Awaitility offers forms such as `during(...)`/`atLeast(...)` depending on version. Still, every finite check observes only within the chosen window; a single test cannot prove “never happens” across all distributed schedules. Combining schema/transaction/version-guard invariants, property-based tests, and fault injection is far stronger.

### 12.3. “No Row Yet” Right After Create Is Not an Invariant

Immediately after commit, the projector **may** already have inserted the row. Hence:

```java
commands.createOrder(...);
assertThat(summaries(orderId)).isEmpty();
```

is an **invalid contract assertion** in an eventually consistent system. It may pass on slow CI and fail on fast machines—the opposite of what the author intended. To test non-converged state, lock/control the consumer before publishing, verify the gate is active, and then assert the pre-release state.

### 12.4. Negative Assertions Must Have Clear Observation Anchors

For example, the requirement “do not send a second payment notification within 5 seconds” may require capturing **all event deliveries** during that window rather than querying a table at the end that only keeps one row (which misses duplicate emails already sent). For external side effects like emails/payments, use a fake provider with a request journal or a test probe recording history, since final state alone may not reflect how many times an action executed.

## 13. CQRS, Read Replicas, and Caches: Place Wait Conditions at the Right Target

Not all eventual consistency involves Kafka. Three common cases:

### 13.1. CQRS Read Model

The write side persists the order, and the read side updates asynchronously from events; the test waits for the read model to reach the expected version/fields. This is the running example of this lesson.

### 13.2. Database Read Replica

The write transaction commits on the primary, and the replica applies WAL later. Querying the primary sees the row, while querying the read replica may temporarily miss it. The test must:

- Write via the primary connection.
- Target **the actual read replica endpoint/datasource** for observation.
- Wait for the row/version to appear on the replica.
- Avoid querying the primary and claiming “replication lag was tested.”
- Distinguish snapshot transactions/long-running transactions from actual replication delay.

With PostgreSQL replication, concepts such as WAL LSN/replay LSN can help measure progress, though measurement depends on environment configuration. A single `PostgreSQLContainer` **does not create a read replica**; to test real replication, provision an actual replication topology, or restrict your claim to an async projection DB.

### 13.3. Cache Invalidation

After a DB update, Redis/local cache may still hold an older version until an invalidation event is processed. The test must:

1. Warm the cache by reading the **old** value.
2. Update the source of truth and commit.
3. Wait for the API reading through the cache to return the **new** value via the real read path.
4. Also verify TTL/invalidation/retry behavior if required by the contract.

If you only query the database after the update, you have not tested cache eventual consistency. If you always use keys never previously cached, the test can pass even when invalidation is completely broken.

### 13.4. External HTTP Services and Saga Workflows

A saga can traverse payment, inventory, and shipping with states `PENDING → CONFIRMED` or `COMPENSATING → CANCELLED`. Tests need conditions based on **workflow state/side effects** with per-step deadlines/terminal failures; do not use a single large `Thread.sleep` and check only a status string.

When an external party actually processes a request before the response times out, idempotency keys, reconciliation, or appropriate compensation are required. A predicate checking `CONFIRMED` alone can miss that the customer was charged twice; request journals/provider tests or DB ledger assertions are needed to protect the invariant.

## 14. Designing Conditions Around State Machines and Terminal Failures

Not every non-`SUCCESS` state should be retried. For instance, a background job might have:

```text
RECEIVED -> PENDING -> RUNNING -> SUCCEEDED
                       \-> RETRYING -> RUNNING
                       \-> FAILED_PERMANENTLY
```

Once `FAILED_PERMANENTLY` appears, continuing to wait for `SUCCEEDED` for the full 20 seconds wastes time and obscures diagnosis. You can use a fail-fast condition:

```java
await("job " + jobId)
        .atMost(Duration.ofSeconds(20))
        .failFast("job reached terminal failure", () -> {
            return loadJobState(jobId)
                    .filter(state ->
                            state.status().equals(
                                    "FAILED_PERMANENTLY"))
                    .isPresent();
        })
        .untilAsserted(() -> {
            assertThat(loadJobState(jobId))
                    .hasValueSatisfying(state ->
                            assertThat(state.status())
                                    .isEqualTo("SUCCEEDED"));
        });
```

This snippet is **illustrative**, assuming an Awaitility version supporting `failFast(String, Callable<Boolean>)` and a helper `loadJobState` returning `Optional<JobState>`. In a real project, import the corresponding types.

Classification:

- **Transient:** row missing, older version, valid `PENDING`/`RETRYING` states.
- **Terminal:** `FAILED_PERMANENTLY`, confirmed DLQ/DLT, business rollback completed per policy.
- **Infrastructure/config error:** SQL syntax error, DB connection refused, missing topic/security ACL — fail immediately, do not poll pointlessly.

**Do not** fail fast merely because one consumer attempt hit a transient error that still has valid retries remaining; rely on the actual state machine and policy. Similarly, do not treat every SQL exception as transient.

### 14.1. Polling Queries Must Be Side-Effect Free

Avoid:

```java
await().untilAsserted(() -> {
    // Wrong goal: state-mutating action repeats on every poll.
    orderService.createOrder(command);
    assertThat(projection(...)).isPresent();
});
```

Awaitility can invoke the condition **many times**. If the condition performs a POST, Kafka publish, counter increment, email send, or state transition, the test will cause duplicate side effects and corrupt the system under test.

**Correct:** execute the command **once**, then poll using idempotent read-only state queries:

```java
UUID id = orderService.createOrder(command);
await().atMost(Duration.ofSeconds(20))
        .untilAsserted(() ->
                assertThat(readProjection(id))
                        .hasValueSatisfying(this::assertCorrect));
```

If a read query has side effects like updating “last accessed” or acknowledging messages, use a separate observation API or justify why it is appropriate; polling that mutates the flow under test is a subtle source of races and flakiness.

## 15. At-Least-Once Delivery, Exactly-Once Delivery, and Common Misconceptions

### 15.1. At-Least-Once Does Not Mean Duplicates Are a Kafka Bug

With crash-tolerant publishers and consumers, at-least-once delivery routinely involves **redelivery**. It is an engineering tradeoff to avoid silently dropping events; applications must ensure repeated application of events/side effects preserves correctness.

For example, an outbox publisher crashing right after sending and before updating `published_at` is an **expected possibility**, not a Kafka “logic bug.” Tests should deliberately inject faults at that boundary and verify recovery.

### 15.2. “Exactly Once” Must Specify Its Defined Scope

Kafka provides transactions/idempotent producers and exactly-once processing **within defined boundaries**. They do not automatically turn a PostgreSQL update, HTTP payment, or email send into end-to-end exactly-once. If an application consumes from Kafka and writes to PostgreSQL in an independent transaction, you must still account for:

- DB commit succeeding while the Kafka offset has not committed.
- Consumer rebalancing after processing.
- Message retry after a process crash.
- Outbox publisher replays.
- Non-DB side effects outside any shared transaction.

In this lesson, **an idempotent consumer using event ID and a transaction** is a concrete technique to protect the projection. It is not sufficient for every side effect; an external payment needs a provider idempotency key, ledger, or reconciliation mechanism.

### 15.3. Checking Only the Final Row Does Not Prove All Side Effects

If a consumer sends two emails while the projection table still has only one row, `summaries(orderId).size() == 1` still passes. When the business rule requires “send at most one email,” you need a fake SMTP/outbound HTTP provider **recording request counts**, or a dispatch ledger table with a unique key; test duplicate delivery and assert the exact number of observed side effects.

## 16. Isolating Data When Multiple Integration Tests Run in Parallel

When tests share Kafka and PostgreSQL, sources of cross-test contamination include:

- Tests A and B sharing the same topic, consumer group, and non-unique UUIDs.
- Consumers from a previous run still processing late events as the next test starts.
- Publishers picking up another test's outbox rows because `WHERE published_at IS NULL` is unscoped.
- Cleanup deleting rows before the Kafka consumer finishes processing.
- Parallel tests sharing resource names, consumer offsets, or database schemas.
- A test injecting a poison message without clearing retry topics/DLT, causing later suites to fail.

### 16.1. Isolation Strategies by Scope

| Strategy | Pros | Caveats |
| --- | --- | --- |
| Unique event/order/customer UUIDs per test | Simple, lets assertions filter exact data | Insufficient if a test mutates global broker config or crashes the whole listener. |
| Dedicated database/schema per class/test path | Reduces fixture interference | Requires consistent Flyway/datasource setup and clear lifecycle cleanup. |
| Dedicated topic/group per test class | Isolates offsets/consumer progress | May require dynamic topic/group configuration in the app; manage topic count. |
| Dedicated container per suite/class | Clear resource ownership | Startup time/resource cost, especially in parallel CI. |
| Dedicated test probe/conditional gate | Controls concurrency to reproduce races | Ensure test hooks never leak into production behavior. |

Do not assume “using Testcontainers means everything is clean”: **a static container shared across tests still holds state**. Define who owns the DB/topic/consumer group, when cleanup runs, and which tests may run in parallel.

### 16.2. Cleanup After Commit and Consumer Lag

Because async tests have no outer `@Transactional` rollback, fixture data commits. Cleanup approaches:

- Create isolated databases/schemas/containers and let the test harness own their lifecycle.
- Delete by `orderId`/`eventId` once you are sure publishers/consumers are no longer processing those keys.
- In shared suites, wait for consumers to reach completion or stop listeners during teardown before cleaning up.
- Do not `TRUNCATE` whole tables while other tests may still be running; do not delete unpublished outbox rows just to “keep the suite clean.”

If cleanup fails, the test should surface it clearly rather than hiding it with `catch (Exception ignored)`. Broken teardown causes phantom flakiness in subsequent tests.

### 16.3. Consumer Readiness and Auto-Offset-Reset

A common race:

1. Test publishes an event to Kafka.
2. The listener group has not yet subscribed/been assigned partitions.
3. If the group has no committed offset and uses `latest`, the consumer starts at the end of the log.
4. The just-published event is skipped by this group.
5. Awaitility times out even though projector code is correct.

For tests with a new group, `auto-offset-reset=earliest` helps receive events written before assignment. However, this **does not replace** verifying consumer readiness and topic initialization when the test requires it; do not alter production group/offset policies carelessly.

One way to increase determinism is awaiting listener assignment via a test hook/framework utility before emitting events, and using a suite-specific group ID to avoid leftover offsets. On a shared broker, old events must be filtered by ID/tenant and schema isolation.

## 17. When to Use Await, Latches, Virtual Time, or Polling APIs

| Problem | Appropriate tool | Rationale |
| --- | --- | --- |
| DB projection updated from Kafka in another transaction | Awaitility + JDBC/API read | Observes **committed state** across a real boundary. |
| Pure Java retry delay logic tests | Fake clock / virtual scheduler | Fast, independent of wall-clock timing. |
| Holding consumer before commit to reproduce a race deterministically | `CountDownLatch` / test gate with timeout | Controls event ordering instead of sleeping. |
| Reactive `Mono`/`Flux` with time-based operators | Reactor `StepVerifier.withVirtualTime` for suitable pipelines | Tests virtual time at the reactive layer; does not speed up real Kafka/DB. |
| Waiting for HTTP read-model GET to return expected JSON | Awaitility + MockMvc/WebTestClient/real HTTP client | Verifies observable API contract including cache/serialization. |
| Measuring p99 convergence SLO under load | Telemetry / load test | Sufficient samples and clear timestamps, not a single JUnit functional test. |

**Virtual time does not accelerate real databases, Kafka brokers, or HTTP services.** When a test waits on a consumer running on real threads and real connections, `StepVerifier.withVirtualTime` cannot replace physical convergence. Conversely, for a pure Reactor pipeline using `delayElement`/`retryWhen` on virtualizable schedulers, virtual time keeps tests fast and deterministic.

### 17.1. Gates/Latches Must Have Deadlines

Example test instrumenting a listener with `CountDownLatch` to prove it reached a checkpoint:

```java
CountDownLatch entered = new CountDownLatch(1);
CountDownLatch release = new CountDownLatch(1);

// Test hook inside handler, not production logic:
entered.countDown();
if (!release.await(5, TimeUnit.SECONDS)) {
    throw new IllegalStateException("test gate expired");
}

// Inside JUnit:
assertThat(entered.await(5, TimeUnit.SECONDS)).isTrue();
try {
    // Assert state while handler is genuinely paused at the gate.
} finally {
    release.countDown();
}
```

These are **snippets at two different locations** (handler hook and test method), not one block pasted into the same method. The `finally` block ensures release even if assertions fail, avoiding a hung consumer that breaks the rest of the suite. Restrict gates to test environments so production handlers never depend on latches.

### 17.2. Testing Event Loss vs. Slow Convergence

If you want to detect truly unprocessed events:

- Inspect outbox pending/error/retry metadata.
- Observe Kafka offsets/consumer lag and DLT/poison messages.
- Intentionally stop/restart consumers and verify recovery.
- Use deadlines for test failure detection, **not** as proof that an event was permanently lost.

In production operations, configure alarms on outbox age, consumer lag, projection version gaps, and dead-letter counts. Functional tests alone cannot prove self-healing across every possible outage.

## 18. Anti-Patterns That Make Eventual-Consistency Tests False-Pass or False-Fail

1. **`Thread.sleep(5000)` instead of awaiting a condition.** Wastes time, flakes, and provides no state evidence.
2. **Unbounded polling without a deadline.** Can hang CI indefinitely if consumer/broker dies.
3. **Asserting only row existence.** Projection can have wrong amount/status/tenant/version.
4. **Shared IDs or `count() > 0`.** Test passes using another test's data.
5. **Issuing the command on every poll.** Polling generates duplicate side effects.
6. **Putting `@Transactional` on a test while waiting on another Kafka consumer thread.** Consumer cannot see uncommitted outbox data.
7. **Asserting only Kafka producer ACK.** Does not prove consumer/projection committed.
8. **Waiting on outbox `published_at` and assuming the GET API is consistent.** Wrong observation boundary.
9. **Fixed sleep then asserting the projection does not exist yet.** Consumer may already have processed it legitimately.
10. **Letting a SQL error retry forever as “row not yet found.”** Hides migration/config errors.
11. **Ignoring duplicate messages.** Crash after Kafka ACK before outbox marker can republish duplicates.
12. **Ignoring out-of-order events.** Older-version events can overwrite newer state if unguarded.
13. **Putting processed markers in a separate transaction from the projection.** Crash prevents future processing even though the projection was never written.
14. **Sending a duplicate twice then checking the DB immediately.** Consumer may not have processed the second attempt yet, producing a false pass.
15. **Treating `atMost(20s)` passing as proof of production p99 <= 20s.** SLOs must be measured with representative samples/load.
16. **Using virtual time to “wait” for real brokers/databases.** Virtual schedulers do not drive external processes.
17. **Sharing topic/group/database state across unisolated parallel tests.** Contaminates offsets/events/fixtures.
18. **Repeatedly raising timeouts instead of inspecting logs/outbox/lag.** Masks dead publishers or broken schemas.
19. **Testing only convergence on the happy path.** Misses poison events, broker outages, consumer restarts, or duplicate side effects.
20. **Claiming end-to-end exactly-once when using only Kafka-internal transactions.** DB/HTTP side effects still require idempotency or dedicated protocols.

## 19. Scenario Exercises

### Scenario A — Green Locally, Red in CI with `sleep(1000)`

A test creates an order, runs `Thread.sleep(1000)`, then queries the read model. Locally processing takes 40 ms; in CI it occasionally takes 1.8 seconds.

**Guidance:** replace sleep with a justified Awaitility deadline (e.g., 20 seconds for functional integration tests), poll around 200 ms, and assert exact order ID/customer/amount/status/version. Log the last observed state on timeout. Do not conclude production timeouts need raising based on one CI run.

### Scenario B — Test Waits Forever and Never Converges

`@Transactional` is placed on the JUnit test method; the command service writes to the outbox without committing; the Kafka publisher runs on another thread and only sees committed data.

**Guidance:** remove the outer test transaction, call the service via its Spring proxy, ensure commit happens before waiting. Use dedicated UUID fixtures and clean up after commit. Inspect orders/outbox through an independent connection.

### Scenario C — Checking Only `existsById`

The consumer inserts a row with wrong `totalMinor=199900` instead of `1999`, yet the test passes because the row exists.

**Guidance:** conditions must assert all business fields and cardinality. Use concrete record equality/JSON assertions; use reference data sufficient to catch mapping/unit errors.

### Scenario D — Duplicate Kafka Event Sends Two Emails

The projection uses UPSERT by order ID so only one row exists, but the handler sends an email on every delivery. The test only asserts `count(order_summaries)=1`.

**Guidance:** beyond the projection, add idempotency for the email side effect and a test probe/mock SMTP server storing a request journal; deliver the same event twice, **wait for both attempts to finish processing**, and assert exactly one email was actually sent.

### Scenario E — `PAID` Event Arrives Before `NEW`

Two snapshot events for the same order arrive in order version 2 before version 1. The consumer updates without a version guard, reverting the final state to `NEW`.

**Guidance:** use `UPSERT ... WHERE order_summaries.version < EXCLUDED.version` for full-state events, explicitly test calling the projector with v2 then v1, and assert `PAID`/version 2. If events are deltas, do not mechanically apply version skipping.

### Scenario F — Publisher Sends to Kafka Successfully Then Crashes

The broker ACKs `OrderStateChanged` before the publisher commits `published_at`; after restarting, it republishes.

**Guidance:** simulate crash/retry, send the same `eventId` twice, design the processed marker in the same transaction as the projection. Test outbox replay and duplicate side effects; do not mistake outbox for exactly-once delivery.

### Scenario G — Kafka Has the Event, Yet API GET Returns 404 Forever

The publisher reports success, but consumer deserialization fails because `total_minor` changed to `totalMinor` in the message schema while the converter was not updated.

**Guidance:** inspect the event payload/schema version, consumer exceptions, and DLT. Do not increase the Awaitility timeout; fix serialization/compatibility and add a versioned-event contract test.

### Scenario H — Two Tests Contaminate Each Other

Tests A and B both use `orderId=1` and a shared Kafka topic/group; a late event from A causes B to observe a projection and false-pass.

**Guidance:** dedicated UUIDs and correlation IDs per test, query by aggregate ID, isolate schemas/topics/groups by risk; never assert `count()>0` on shared data.

### Scenario I — Verifying Empty State During the First 500 ms

The author asserts an empty projection right after create and sees flakiness.

**Guidance:** eventual consistency **permits immediate updates**; empty state is not an invariant. If the business needs to verify UI shows `PENDING` before the consumer runs, use a test gate/deliberate consumer pause to establish the precondition, then release and await final state.

### Scenario J — 20-Second Test Passes, Yet Product Commits to 3 Seconds

A test passes after 12 seconds and the team calls it “eventual consistency achieved.”

**Guidance:** a correctness test can satisfy its condition before a 20-second deadline while still **failing the operational target if the SLO is 3 seconds**. Separate functional CI gates from latency/SLO tests and telemetry; measure from commit to projection across representative samples and loads.

### Scenario K — DB Has Fresh Data, Cache Remains Stale

The test updates an order and waits until a SQL query on the primary shows `PAID`, yet the GET API returns `NEW` from Redis.

**Guidance:** the wrong boundary was observed. If the contract is users reading the API through the cache, polling must call the GET API through that same cache path, warm the cache with the stale value beforehand, wait for invalidation/refresh, and test TTL/retries as required.

### Scenario L — Kafka Topic Has Messages, Consumer Receives Nothing

The test sends an event before the new consumer group is assigned partitions while `auto-offset-reset=latest`. Producer ACKs; the consumer starts reading at the end of the topic.

**Guidance:** for tests with new groups, set `earliest` or await listener assignment before publishing; verify topic/group/offset, avoid shared consumer state, and confirm the test actually talks to the Testcontainers Kafka broker.

### Capstone Exercise: An Evidence-Based Suite Across Every Boundary

Design a suite with PostgreSQL and Kafka Testcontainers:

1. **Atomic command/outbox:** create an order via the real Spring service; after commit query both tables and assert row/event IDs, version, and payload. Inject an outbox insert error intentionally and verify the order also rolls back in a separate test.
2. **Eventual projection:** invoke the real publisher, await with Awaitility until the summary has the exact customer, amount, status, version, and cardinality within the deadline.
3. **HTTP read-model path:** call the real GET API after the command; wait for the response to contain the final JSON, rather than checking only the DB.
4. **Duplicates:** apply the same `eventId` twice via the real projector; assert one processed marker and one projection. Extend to Kafka duplicate delivery with test probe/offset evidence for the second attempt.
5. **Out-of-order:** send version 2 before version 1, assert the projection keeps version 2 and accurate fields.
6. **Crash/retry:** simulate publisher crash after Kafka ACK before DB marker; replay after restart and ensure the consumer does not duplicate side effects.
7. **Terminal failure:** inject a poison event; observe the DLT/failure record and fail fast instead of waiting 20 seconds pointlessly.
8. **Controlled pause:** hold the consumer at a gate, assert pre-release state per contract; release and bounded-await final state.
9. **Isolation:** run two tests in parallel with distinct UUIDs, verify zero state contamination; if tests manipulate global Kafka consumer groups, isolate resource ownership.
10. **SLO outside functional CI:** describe measuring `Tproject - Tcommit` over 1,000+ events under representative load, reporting percentiles instead of inferring an SLO from a single test.

Each test should document **Given – When – Then**, transaction boundaries, identity fixtures, predicate, poll interval, deadline, failure evidence, and **what remains unproven**. Do not put long-running tests on every PR when only a focused subset belongs on the merge gate.

## 20. Checklist Before Putting Eventual-Consistency Integration Tests Into CI

- [ ] The read/write contract explicitly states **which paths are synchronous and which are eventual**.
- [ ] Boundaries `Tcommit`, publish, consume, projection commit, and observation are identified.
- [ ] Tests wait on a **predicate over real data**; no fixed sleeps or unbounded busy-waits.
- [ ] Predicates filter by dedicated order/event/customer/tenant IDs and assert business fields, version, and cardinality.
- [ ] Awaitility has a finite `atMost`, reasonable poll interval, and avoids unnecessary DB polling load.
- [ ] Conditions are read-only; commands/publishes are never repeated inside each poll.
- [ ] Only “row absent / older version” is treated as transient where appropriate; schema/DB/security errors are not swallowed.
- [ ] Tests carry no outer `@Transactional` if an independent consumer must see committed data.
- [ ] Command/outbox atomicity is verified using real transactions and migrations/schemas.
- [ ] Kafka producer ACK, outbox published marker, and projection commit are never conflated.
- [ ] Outbox/consumer implement sensible at-least-once, idempotency, and retry policies.
- [ ] Duplicate tests include proof the second attempt processed before asserting side effects.
- [ ] Out-of-order tests prevent older versions from overwriting newer state; limitations of full-state vs. delta events are understood.
- [ ] Real Spring beans/consumers/publishers are used in integration tests instead of mocking the boundary under proof.
- [ ] PostgreSQL/Kafka Testcontainers have explicit topics, serializers/deserializers, group IDs, and lifecycles.
- [ ] Consumer readiness and offset reset strategies suit tests with fresh consumer groups.
- [ ] Databases/topics/groups/IDs are isolated with no dependency on test order or leftover state.
- [ ] Test cleanup never deletes rows while consumers are still running and never truncates shared tables.
- [ ] When proving non-converged states, a gate/pause precedes publish/consume rather than relying on timing luck.
- [ ] Timeouts report last observed state, pending outbox rows, Kafka/consumer logs, and reproducible context.
- [ ] Test deadlines are kept distinct from production SLOs/latency percentiles.
- [ ] Read models are observed through the API when the user-facing contract requires it, not only via source DB queries.
- [ ] For caches/read replicas/sagas, tests wait on the true observation target and related side effects.
- [ ] CI does not print raw tokens/PII/payment data in failure logs; artifacts have proper permissions and retention.
- [ ] JUnit reports confirm the intended integration tests actually ran; a green build with 0 tests is not proof.
- [ ] Tests state **limits**: they do not prove every schedule, every outage, or end-to-end exactly-once.

## Conclusion

**Eventual consistency** allows a read model, cache, or replica to temporarily lag behind committed source data; correctness is not measured by every read immediately seeing the latest state. In integration tests, identify the boundaries for commit, event publish, consumer processing, and projection commit; then use **specific convergence conditions with finite deadlines** instead of `Thread.sleep`. JUnit + Awaitility + Spring TestContext + PostgreSQL/Kafka Testcontainers can verify the real command/outbox → Kafka → read-model path while protecting identity, data accuracy, versions, and transaction visibility. Tests for duplicates, out-of-order deliveries, faults/retries, terminal failures, and CI isolation are essential to avoid systems that merely “appear to converge” while corrupting business invariants. Finally, a **test timeout** only proves a predicate was not observed true within the allotted budget; it does not prove an event was permanently lost, and a passing test does not replace measuring convergence SLOs in production. Choosing the right condition, the right boundary, and the right evidence makes distributed systems testing both far more stable and trustworthy.
