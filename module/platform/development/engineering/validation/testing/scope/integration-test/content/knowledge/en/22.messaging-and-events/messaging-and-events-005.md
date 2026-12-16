# Acknowledgment, Offset Commit, and When Processing Is Considered Complete

## 1. Why Does "Message Received" Not Mean "Processing Finished"?

Suppose `OrderService` writes an order to PostgreSQL and then emits an `OrderCreated` event to Kafka. A consumer receives the event to build the `order_projection` read model, send an email, or update inventory. The logs might show:

```text
Producer: "message sent successfully"
Consumer: "received event evt-42"
Consumer: "acknowledged evt-42"
API:      "order processing completed"
```

These four lines **do not necessarily** refer to the same technical event. The producer may have just received an acknowledgment from the Kafka broker; the consumer may have just polled the record into memory; `acknowledge()` may have just asked the container to commit an offset; PostgreSQL may not have committed yet; and the email provider may have accepted the request without delivering the email yet. Unless the team defines the **completion point**, tests easily pass green even when data is lost or side effects are duplicated.

In the **Messaging and Events** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, we design integration tests to verify real interactions across **APIs, services, databases, messaging, and external dependencies**, using **JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation**. This lesson focuses on three frequently confused concepts:

1. **Acknowledgment (ACK):** a confirmation signal at a defined layer—producer, broker, consumer framework, application, or client.
2. **Offset commit:** a consumer group saving its read progress on a Kafka partition; this is a **cursor**, not a receipt certifying every side effect succeeded.
3. **Completion boundary:** an observable condition under which the business considers an operation complete, such as database committed, event published, projection updated, or user notified.

**Principle:** before writing an `assert completed=true`, ask "**which layer finished, where is the evidence, and if the process dies immediately afterward, what gets replayed?**"

### Learning Outcomes

After this lesson, you will be able to:

- Distinguish producer acknowledgment, consumer acknowledgment, Kafka offset commit, broker delivery, and business completion.
- Explain offset `N`, committed offset `N+1`, consumer groups, partitions, and read positions after a crash.
- Identify failure windows when **committing offset before processing** or **finishing processing before committing offset**.
- Configure and test Spring Kafka `AckMode.RECORD`, `BATCH`, `MANUAL`, and `MANUAL_IMMEDIATE` appropriately.
- Design consumers using PostgreSQL transactions and an idempotent inbox/deduplication table before acknowledging.
- Distinguish at-most-once, at-least-once, and Kafka exactly-once semantics; avoid confusing Kafka transactions with distributed DB transactions.
- Test retries, DLT, poison messages, partition rebalances, concurrency, backpressure, and shutdowns.
- Use Kafka + PostgreSQL Testcontainers/JUnit to verify producer ACK, DB commit, and consumer group offsets with independent probes.
- Build an incident/CI matrix specifying **which messages count as complete** and when replay is required.

## 2. Layers That Can Send or Receive an ACK

```mermaid
sequenceDiagram
    participant A as Order API
    participant P as Kafka Producer
    participant K as Kafka Broker
    participant C as Kafka Consumer
    participant D as PostgreSQL
    participant N as Notification Service
    A->>P: send OrderCreated(E)
    P->>K: Produce(E)
    K-->>P: Produce ACK (per acks config)
    P-->>A: send future completed
    C->>K: poll partition offset 41
    K-->>C: record E, offset 41
    C->>D: BEGIN + apply E
    D-->>C: COMMIT projection/inbox
    C->>K: commit offset 42
    K-->>C: Offset commit confirmation
    C->>N: Optional downstream action
    N-->>C: Provider-specific response
```

Each milestone in the diagram has a specific meaning:

| Milestone | Possible Evidence | Does **Not** Automatically Prove |
|---|---|---|
| API returns `202 Accepted` | Request accepted for later processing | Message is in Kafka or business logic finished |
| Producer `send()` called | Application requested publish | Broker received it; future may still fail |
| Producer future succeeds | Broker ACK per producer/topic config | Consumer polled or DB projection updated |
| Consumer `poll()` returns record | Client pulled data from broker into process | Listener handled it safely |
| Listener finishes processing | Method returned or future completed per contract | DB committed if transaction has not ended |
| DB transaction commits | Row/inbox/projection durable in DB per config | Kafka group offset committed |
| `Acknowledgment.acknowledge()` | Listener tells container it may process ACK | Broker durably wrote offset in every `AckMode` |
| Offset commit confirmed | Kafka group cursor advanced | Email sent; all business side effects succeeded |
| Event enters DLT | Failure isolated for follow-up | Business operation succeeded |
| Client receives notification | Message reached client per transport | User read/understood; consumer replay guaranteed |

Never use a generic `processed` log across all layers. Give them clearer names: `producer_ack_received`, `db_commit_done`, `consumer_offset_committed`, `event_sent_to_dlt`, `client_delivery_observed`.

## 3. Kafka Offsets: Record Position Differs from Next-Read Position

A Kafka topic is divided into **partitions**. Every record in a partition has a non-negative offset assigned by the log; offsets only have meaning **within that partition**, not as a topic-wide sequence number.

Suppose partition `orders-0` contains:

```text
Partition orders-0
record E1   offset=40
record E2   offset=41
record E3   offset=42
record E4   offset=43

Consumer processed through offset 41
Group committed position = 42
Next position after restart = offset 42
```

**The committed offset is normally the position of the next record to read**, not the last record processed. Thus, if a consumer successfully processes the record at offset 41, committing position `42` represents completion up through record 41 under group protocol.

### 3.1. Offset and Key Are Not the Same Identifier

- `topic` + `partition` + `offset` locate a record in the Kafka log.
- `key` guides partition/ordering selection as decided by the producer partitioner.
- `eventId` identifies the **business event**; the same `eventId` may be republished at a new offset.
- `requestId` links to a request; one request may produce multiple events.
- `consumer group ID` identifies the subscriber group splitting partitions, not a business user.

For business deduplication, do not store only the offset. An event can reappear at a **different offset** after a republish, migration, or DLT replay. Use a valid business `eventId` and schema/version policy.

### 3.2. Where Does Kafka Store Offsets?

With group management, Kafka stores consumer groups' committed offsets in the broker's offset management system. Clients can query them via `AdminClient.listConsumerGroupOffsets(...)` or read them through consumer group APIs. This is **broker state**, not automatically stored inside the application's PostgreSQL database.

A `SELECT COUNT(*) FROM order_projection` does not prove offset commit, and an advanced group offset does not prove the projection is right.

### 3.3. `auto.offset.reset` Does Not Mean "Reset from Scratch Every Run"

`earliest`/`latest` controls where a consumer starts when **there is no valid committed offset** or when the offset falls outside retention per policy. If a group already has a committed offset, changing to `auto.offset.reset=earliest` does not force the group back to the first record.

In tests, use a **dedicated group ID** and isolated topic/partition fixtures so findings are reproducible. Never reuse a group ID across CI runs and assume `earliest` gives a clean suite.

## 4. Kafka Producer Acknowledgment Differs from Consumer Offset Commit

When a producer calls:

```java
CompletableFuture<SendResult<String, String>> result =
    kafkaTemplate.send("order-events", "order-42", json);

SendResult<String, String> ack =
    result.get(10, TimeUnit.SECONDS);

RecordMetadata metadata =
    ack.getRecordMetadata();

assertThat(metadata.topic()).isEqualTo("order-events");
assertThat(metadata.partition()).isGreaterThanOrEqualTo(0);
assertThat(metadata.offset()).isGreaterThanOrEqualTo(0L);
```

This is an **example of producer-side acknowledgment**. The future completes per Kafka producer configuration; it does not wait for the consumer group to process the record.

### 4.1. Configuring `acks`

| Producer `acks` | Short Meaning | What to Understand |
|---|---|---|
| `0` | Do not wait for broker acknowledgment | API-level send success does not guarantee broker receipt |
| `1` | Wait for leader receipt/write per leader semantics | Data-loss window exists if leader fails before adequate replication |
| `all` / `-1` | Wait for required in-sync replicas per broker/topic config | Stronger, yet depends on `min.insync.replicas`, replication, and failure model |

When durability is needed, configure `enable.idempotence=true`, `acks=all`, replication factor, and `min.insync.replicas` consistently. **Producer ACK does not automatically make a consumer handler exactly-once and does not guarantee external side effects.**

### 4.2. Example of Three Distinct Moments

```text
T0  Producer send() called
T1  Broker acks record (producer future completes)
T2  Consumer polls record
T3  Consumer DB transaction commits
T4  Consumer group offset commit succeeds
T5  Email provider accepts send request
```

If business declares "order created" at `T3`, do not wait for `T5` to return HTTP success unless the contract demands it. If business declares "email delivered", ACK at `T1`, `T3`, or provider HTTP 202 is insufficient: a matching provider delivery status or callback is needed.

## 5. Three Delivery Strategies: Trade-Offs at Crash Windows

### 5.1. Committing Offset **Before** Processing: Risk of Lost Processing

```text
Poll record E @ offset 41
Commit group offset 42
Crash BEFORE business DB update
Restart reads from 42
E is skipped for this group
```

This exhibits **at-most-once–like behavior** at the processing layer: it reduces re-execution risk, yet a record can be left unapplied. Suitable only when losing occasional messages is acceptable to the business or another recovery mechanism exists.

### 5.2. Processing **Before** Committing Offset: Risk of Duplicates

```text
Poll record E @ offset 41
BEGIN DB transaction
Insert projection + processed_event
COMMIT DB successful
Crash BEFORE commit Kafka offset 42
Restart reads record @ offset 41 again
Handler attempts E again
```

This is typical **at-least-once processing**: replay is normal behavior after a crash. Consumers must therefore be **idempotent** or protect against duplicate side effects.

### 5.3. "Exactly-Once" Needs an Explicit Boundary

Kafka supports idempotent producers and transactional processing to achieve exactly-once semantics for **Kafka-to-Kafka read-process-write** when configured properly. However:

- A Kafka transaction can atomically publish output Kafka records and commit **input offsets** inside the same Kafka transaction.
- It **does not** automatically pull PostgreSQL transactions, emails, partner HTTP APIs, or Redis into that atomic commit.
- Databases maintain separate transactions; there is no magic simply from annotating `@Transactional`.
- For external effects, design outbox, inbox/dedupe, saga/compensation, or an explicitly supported distributed transaction mechanism.

A practical criterion: **"effectively once" in the domain** if replaying the same `eventId` multiple times changes database/business state only once.

### Quick Comparison

| Order / Strategy | Risk | How to Observe |
|---|---|---|
| Offset commit → DB work | Lost effect on crash | Offset advances while DB has no effect |
| DB commit → offset commit | Duplicate delivery on crash | Record replays; DB dedup prevents double effect |
| Kafka input+output transaction | Atomic Kafka output and offsets when properly configured | `read_committed` consumer never sees aborted output |
| DB transaction + dedup inbox | Once-only business effect in DB | Unique `eventId` + projection updated once |
| Outbox + Kafka relay | Atomic DB row + outbox, eventual publish | Row/outbox commit together; relay retries/idempotent |

## 6. Spring Kafka: Container Commit Policies and Listener Acknowledgment

Spring Kafka `@KafkaListener` typically runs inside a listener container where `KafkaConsumer` polling and offset commits are coordinated. What matters is the **effective container configuration**, not merely the presence of the method.

### 6.1. Common `AckMode` Options

| AckMode | Approximate Meaning | When Appropriate |
|---|---|---|
| `RECORD` | Container commits after each record is successfully processed by listener, per config | Sequential processing needing per-record commit granularity |
| `BATCH` | Commits after a poll's records finish processing per batch/container semantics | Higher throughput, tolerating more reprocessed records on crash |
| `TIME`/`COUNT`/`COUNT_TIME` | Commits when time/record thresholds are reached post-processing | Tuning throughput/latency; must understand replay window |
| `MANUAL` | Listener calls `acknowledge()`; container handles commit when poll/batch conditions allow | Explicitly signaling completion without demanding immediate commit |
| `MANUAL_IMMEDIATE` | Container attempts to commit immediately upon acknowledge on consumer thread per config | Clear ack point; still verify async/sync commit confirmation |

From Spring Kafka 2.3 onward, containers usually set `enable.auto.commit=false` unless configured otherwise, because the container manages offsets. **Do not apply raw `KafkaConsumer` `enable.auto.commit=true` assumptions to Spring Kafka without reading the effective config.**

### 6.2. Manual Acknowledgment Is Not Equal to DB Commit

In a listener:

```java
@KafkaListener(
    id = "orderProjectionListener",
    topics = "order-created",
    groupId = "order-projection"
)
public void onMessage(
        ConsumerRecord<String, String> record,
        Acknowledgment acknowledgment) {

    projectionService.apply(record.value());  // DB transaction
    acknowledgment.acknowledge();              // Offset policy
}
```

Putting acknowledgment afterward is only meaningful if `projectionService.apply(...)` is a bean method actually running `@Transactional` and **returns after commit**. If it merely calls `repository.save(...)` in an uncommitted transaction, or if the service catches errors and returns success, source code order does not prove data durability.

With `MANUAL`, `acknowledge()` may queue the record for a later commit per container; with `MANUAL_IMMEDIATE` on the consumer thread, the container may commit more immediately. When using async commits, when the listener calls ack and when the **broker confirms commit** remain two different milestones. When testing exact committed offsets, query broker group state after the commit actually occurs.

### 6.3. Manual ACK Requires a Container Factory

```java
@Bean
ConcurrentKafkaListenerContainerFactory<String, String>
orderListenerFactory(
        ConsumerFactory<String, String> consumerFactory) {

    var factory =
        new ConcurrentKafkaListenerContainerFactory<String, String>();

    factory.setConsumerFactory(consumerFactory);
    factory.getContainerProperties().setAckMode(
        ContainerProperties.AckMode.MANUAL_IMMEDIATE
    );
    return factory;
}
```

The listener specifies `containerFactory="orderListenerFactory"` if the project uses a custom factory. Imports and serializers/deserializers, error handler, concurrency, sync/async commits, and Kafka config are declared in the real application. Merely adding an `Acknowledgment` parameter while the factory still uses an `AckMode` without manual support can fail at runtime or lack expected semantics.

### 6.4. Avoid Uncoordinated Dual Commit Management

Never let raw client auto-commit run independently while code assumes Spring container manual ack is the sole source of commits. Check effective `enable.auto.commit`, listener factory, error handler, transaction manager, and listener return type. Having a single configuration responsible for progress makes testing and operations much easier.

## 7. Listener Completion Time Can Differ from Business Completion Time

### 7.1. Synchronous Listener

With synchronous code:

```java
public void consume(Event event, Acknowledgment ack) {
    projectionService.applyAndCommit(event);
    ack.acknowledge();
}
```

This path is safe **only if** `applyAndCommit` genuinely finishes the DB transaction before returning, and all critical side effects fall within that contract. Kicking off an async email callback and returning immediately **does not prove the email finished**.

### 7.2. Asynchronous Listener

Counterexample:

```java
public void consume(Event event, Acknowledgment ack) {
    CompletableFuture.runAsync(() -> apply(event));
    ack.acknowledge(); // Dangerous: work has not finished.
}
```

If the process crashes after ack but before the async task writes to the DB, the message can be skipped upon restart. Where Spring Kafka supports async listener return types/async acknowledgments by version, follow the framework contract, manage offset ordering, and wait for the real result before committing.

**Never call `acknowledge()` from arbitrary threads** without understanding consumer threads, pending acknowledgments, `asyncAcks`, and gap handling. Kafka commits/rebalances have per-partition semantics, not just a per-message boolean.

### 7.3. Batch Listeners and Partial Success

If a poll receives offsets 40, 41, and 42 and handles 40/41 successfully while 42 fails, you must not commit "done through 43" while 42 remains unresolved. Partial acknowledgments, nacks, or error handlers behave differently across record/batch listeners and Spring Kafka versions. Design tests with concrete records verifying how far offsets are allowed to advance and what gets replayed.

## 8. Idempotent Consumer: Protecting the DB Against Duplicate Delivery

Suppose an `OrderCreated` event has a UUID `eventId`. Relying on Kafka offsets alone for deduplication is insufficient: the same business event can appear at a different offset or via DLT replay. An inbox/dedupe table in PostgreSQL protects against this.

### 8.1. Assumed Schema

```sql
CREATE TABLE processed_event (
    event_id UUID PRIMARY KEY,
    source_topic VARCHAR(200) NOT NULL,
    source_partition INTEGER NOT NULL,
    source_offset BIGINT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_projection (
    order_id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    status VARCHAR(32) NOT NULL,
    event_version BIGINT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Table `processed_event` records business events processed in **this database**. A unique `event_id` prevents applying the same event twice. `event_version` protects the projection from stale late arrivals (when the contract versions per aggregate).

### 8.2. One DB Transaction for Inbox + Effect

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
    public void apply(OrderCreated event, String topic,
                      int partition, long offset) {

        int claimed = jdbc.update(
            """
            INSERT INTO processed_event(
                event_id, source_topic,
                source_partition, source_offset
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT (event_id) DO NOTHING
            """,
            event.eventId(), topic, partition, offset
        );

        if (claimed == 0) {
            // This business event was already processed in this DB.
            return;
        }

        jdbc.update(
            """
            INSERT INTO order_projection(
                order_id, customer_id, status, event_version
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT (order_id) DO UPDATE SET
                status = EXCLUDED.status,
                event_version = EXCLUDED.event_version,
                updated_at = CURRENT_TIMESTAMP
            WHERE order_projection.event_version
                    < EXCLUDED.event_version
            """,
            event.orderId(), event.customerId(),
            event.status(), event.version()
        );
    }
}
```

Assumed domain record:

```java
public record OrderCreated(
    UUID eventId,
    UUID orderId,
    UUID customerId,
    String status,
    long version
) {}
```

**Why does a single transaction matter?** If the inbox marker commits before the projection update and the update fails, retries will see `event_id` already processed and skip the effect, causing data loss. Inside one transaction: both inbox + projection commit, or both roll back. A test should intentionally trigger a failure after inserting the inbox row to prove marker rollback.

### 8.3. Per-Aggregate Ordering and Duplicates Are Different

An older event `version=1` arriving after `version=2` is an **out-of-order event**. The clause `WHERE existing.event_version < incoming.version` prevents regressing status. However, a business policy might require detecting missing intermediate versions rather than skipping them; that calls for an event store/reconciliation flow.

When a duplicate `eventId` is already present, the handler must not repeat external side effects. If sending an email outside the DB transaction, a single inbox row **is not enough** to guarantee the email is sent once if sent before/between steps. Use an outbox for side effects or a provider idempotency key.

## 9. Example Listener: Commit DB Before Acknowledging

Spring Kafka pattern:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.support.Acknowledgment;
import org.springframework.stereotype.Component;

@Component
public class OrderProjectionListener {

    private final ObjectMapper json;
    private final OrderProjectionService service;

    public OrderProjectionListener(
            ObjectMapper json, OrderProjectionService service) {
        this.json = json;
        this.service = service;
    }

    @KafkaListener(
        id = "orderProjectionListener",
        topics = "order-created",
        groupId = "order-projection",
        containerFactory = "orderListenerFactory"
    )
    public void onRecord(
            ConsumerRecord<String, String> record,
            Acknowledgment acknowledgment) throws Exception {

        OrderCreated event = json.readValue(
            record.value(), OrderCreated.class
        );

        service.apply(
            event,
            record.topic(),
            record.partition(),
            record.offset()
        );

        // Only after the service transaction returns successfully.
        acknowledgment.acknowledge();
    }
}
```

**Assumptions:**

- The Spring listener container actually uses `MANUAL_IMMEDIATE` (or an agreed manual policy).
- `OrderProjectionService` is a separate Spring bean invoked via `@Transactional` proxy, so when the method returns normally, commit has completed per transaction manager.
- Spring Boot datasource and Flyway/Liquibase run the corresponding migrations.
- `OrderCreated` JSON is parseable; malformed JSON must have an error handler/DLT policy rather than retrying a poison pill infinitely.
- Topics/groups and IDs are configured explicitly in production. Fixed topic names in the example are for readability; parallel suites need separate topics/groups.
- Ack is a signal to the container; if **broker commit proof** is needed, use `AdminClient` to query group offsets or test restarting with that group ID.

### What If `apply(...)` Throws an Error?

Execution never reaches `acknowledge()` in the listener. The container/error handler decides retry, seek, DLT, pause, or stop per config. Valid evidence is **no partial DB commit** and the record is not dropped outside the failure policy—not merely "the listener logged an exception".

### What If the Listener Catches Exceptions and Returns?

```java
try {
    service.apply(event, topic, partition, offset);
} catch (Exception ignored) {
    // Wrong if still acknowledging or framework treats return as success.
}
acknowledgment.acknowledge();
```

This turns a business failure into a successful ACK. If failures must be written to a DLT, execute the real recovery path, verify DLT publish per policy, and only then advance the source offset. If a partition needs pausing, never ack before an explicit recovery decision.

## 10. Failure Matrix: Where a Crash Happens Determines What Happens Next

| Crash/Failure Point | PostgreSQL Inbox/Projection | Kafka Group Offset | Expected Outcome |
|---|---|---|---|
| Before poll | No effect | Unchanged | Record is polled next time |
| After poll, before DB transaction starts | None | Should not advance | Same record replayed |
| Inside DB transaction before commit | Transaction rolls back | Should not advance | Replayed and reprocessed |
| After DB commit, before calling ack | Effect durable | Not yet committed | Replayed; inbox deduplicates |
| After calling ack, before broker confirms commit | Effect durable | May or may not have advanced | Replay possible; dedup still needed |
| After broker commit | Effect durable | Advanced | Group advances normally |
| After DLT publish succeeds, before source commit | Business effect likely not applied | Source offset may not have advanced | Risk of DLT duplicate; needs idempotency |
| Source committed, DLT publish fails | Business effect unprocessed | Advanced (if misconfigured) | **Recovery path may be lost** |

Tests should intentionally exercise meaningful failure windows, without needing fault injection on every PR. For production reliability, at least include regressions for **DB rollback before ACK** and **duplicate replay after DB commit**.

### "Exactly One INSERT" Does Not Prove No Duplicate Delivery

When inbox deduplication works, the listener can be invoked twice for the same event while the projection keeps one row. That is **desired** behavior under at-least-once delivery. Tests should distinguish two metrics:

- `delivery_count`/handler invocations may exceed 1.
- `business_effect_count` must equal 1 per idempotency contract.

Never fail just because a listener receives a record twice; fail if effects repeat in violation of requirements.

## 11. RabbitMQ Consumer Acknowledgment Differs from Kafka Offset Commit

Messaging systems may use RabbitMQ instead of Kafka; the term "ACK" sounds alike yet means something different.

| Aspect | Kafka | Traditional RabbitMQ Queue |
|---|---|---|
| Consumption progress | Group committed offset per partition | Broker tracks unacked message deliveries per consumer/channel |
| Consumer ACK | Commit offset per group or framework container | `basicAck(deliveryTag, multiple)` confirms delivery on channel |
| When consumer dies before ACK | Group resumes from committed position | Unacked messages can be requeued/redelivered |
| When ACK happens then crashes before DB commit | Group may skip the record | Queue may have deleted/completed the message |
| Duplicate delivery | Possible, via retry/rebalance/replay | Possible, via redelivery/requeue/connection failure |
| Re-read position | Partition offset | No equivalent "commit offset N+1" semantic |
| Failure isolation | Retry topics/DLT/error handlers | Nack/requeue/DLX/TTL policies |

With RabbitMQ:

- **Consumer `basicAck`** differs from **publisher confirms**. Publisher confirms reflect only that the broker handled publishing per durability/routing policy, not consumer processing.
- Delivery tags are scoped to a channel; do not store a tag and ACK on a different channel.
- `basicNack`/`basicReject` carries `requeue` controlling redelivery; infinite requeue on a poison message is an operational bug.
- Auto-ACK before processing risks losing business effects; manual ACK after DB commit allows redelivery.
- Queue durability, message persistence, and quorum/classic queue policies affect durability; never equate ACK with "the message lives forever".

**Never use one rule "ACK = offset commit" across all brokers.** This lesson dives into Kafka because offsets are native to Kafka; for RabbitMQ, design tests around queue delivery/ack/requeue/dead-lettering.

## 12. Retries, Poison Messages, and DLT: What Does "Completed with Error" Mean?

Some messages fail due to transient outages (DB down, 503 from external services). Others are **unprocessable** by the same code (malformed JSON, unsupported schema version, missing required fields).

### 12.1. Grouping Failures to Decide Policy

| Category | Example | Reference Behavior |
|---|---|---|
| Transient dependency | DB connection timeout, temporary Kafka outage | Finite retry with backoff; do not commit as success |
| Reconcilable business conflict | Missing entity because event arrived early | Bounded retry or pending reconciliation per contract |
| Permanent schema error | Malformed JSON, unsupported event type/version | DLT/quarantine + alert; avoid infinite loop |
| Security/data integrity | Forged event, tenant mismatch | Reject/isolate/audit; never treat as success |
| Non-idempotent side-effect ambiguity | HTTP timeout after provider accepted POST | Reconciliation/idempotency key; never blind-retry |

### 12.2. Dead Letter Topic Is Not Business Success

If a message goes to `order-created.DLT`, the system may consider **processing on the main consumer** *recovered/isolated*; it must not consider the order projection updated successfully.

Distinguish metrics and API statuses:

```text
business_processed = false
failure_isolated_in_dlt = true
main_consumer_may_advance = true
requires_operator_or_replay = true
```

If an error handler publishes to DLT and the container commits the source offset per configuration, that is a **decision boundary** to test: the DLT record must actually be received by the broker before the main consumer skips the source record, or a lossless recovery mechanism must be designed. Handler details, transactional recoverers, ack-on-error, and commit behaviors vary by Spring Kafka version/config; never infer from the class name `DefaultErrorHandler` that every failure automatically goes to DLT.

### 12.3. Negative Tests Must Inspect at Least Three Places

1. **Business DB:** no unintended effects or partial inbox markers outside contract.
2. **Source group offset:** has not advanced while retries continue, or advances per DLT recovery policy.
3. **DLT:** holds a record containing `eventId`, source topic/partition/offset, and sanitized reason (no leaked secrets).

Merely asserting the listener received an exception does not prove the message was not silently dropped.

## 13. Kafka Transactions and Different Kinds of "Commit"

An application may involve:

- **DB transaction**: PostgreSQL `BEGIN/COMMIT/ROLLBACK`.
- **Kafka producer transaction**: atomically publishes multiple Kafka records and commits input group offsets via Kafka mechanisms when configured right.
- **Consumer group offset commit**: advances the cursor, possibly via container/transaction.
- **HTTP provider action**: completes separately, outside both transactions above.
- **Local in-memory ACK**: merely a method/callback call.

### 13.1. Kafka-to-Kafka Exactly-Once Flow

```mermaid
sequenceDiagram
    participant C as Kafka Consumer
    participant T as Kafka Transactional Producer
    participant K as Kafka Broker
    C->>K: poll input offset 41
    K-->>C: input record
    C->>T: begin transaction
    T->>K: produce transformed output
    T->>K: send input offsets + group metadata
    T->>K: commit transaction
    K-->>C: Output + offset atomic visibility
```

With Kafka clients, consumers reading output must set `isolation.level=read_committed` to avoid seeing data from aborted transactions. `read_uncommitted` can expose uncommitted/aborted records depending on semantics, so transactional-guarantee tests must set the right isolation level.

Spring Kafka provides container transaction/EOS support, though APIs/configs change across major versions; to test accurately, verify your Spring Kafka version, `KafkaTransactionManager`/listener container factory, producer transactional IDs, `sendOffsetsToTransaction` policy, retries, and broker prerequisites.

### 13.2. Why Is PostgreSQL Not Automatically Inside a Kafka Transaction?

A sequence such as:

```text
DB COMMIT successful
Kafka transaction ABORTED
```

can still occur without an explicit cross-resource atomic mechanism. Simply annotating `@Transactional` on a method touching both JDBC and Kafka **does not automatically** create a distributed 2PC transaction.

Two common strategies:

- **Transactional outbox:** producer writes business row + outbox inside one DB transaction; relay publishes to Kafka with retries. Duplicate publishes are possible, so consumers are idempotent.
- **Transactional inbox:** consumer writes the `processed_event` marker and business effect inside one DB transaction; Kafka offset commits after DB commit. Replay does not duplicate effects.

Both deliver reliable pragmatic behavior without claiming every external system is exactly-once.

## 14. When Should an HTTP API or Job Report "Completed"?

An event-emitting system may return HTTP `202 Accepted` right after enqueueing or after outbox commit. Another workflow returns `200/201` only after the business DB commits.

| Contract Returned to Caller | Milestone to Define | Evidence to Test |
|---|---|---|
| `202 Accepted`: queued | Request durably recorded in queue/outbox per policy | Outbox/queue record confirmed; do not infer processed |
| `201 Created`: order persisted | Order row committed | Query PostgreSQL by `requestId` after API call |
| `202 Processing`: async consumer pending | Job state transitions to queued/processing | Job table/message ID and status endpoint |
| `200 Completed`: projection ready | Consumer updated projection, meeting business rules | Real read model reflects event/version |
| `200 Notified`: user notification delivered | Define delivered = broker ACK, WebSocket send, client ACK, or provider receipt | Assert at the exact promised boundary |
| Failure isolated to DLT | Main consumer resolved failure path, not yet business success | DLT record + source offset + incident status |

**Lesson:** status `done` in the database, a consumer success log, and a Kafka offset commit are not automatically equivalent. Define a state machine:

```mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> DurableQueued: outbox/queue persisted
    DurableQueued --> Published: broker ACK
    Published --> Processing: consumer polled
    Processing --> BusinessCommitted: DB transaction success
    BusinessCommitted --> OffsetCommitted: consumer group progress
    Processing --> RetryPending: transient error
    RetryPending --> Processing: retry/replay
    Processing --> DeadLettered: permanent failure isolated
    DeadLettered --> Processing: manual replay
    OffsetCommitted --> [*]
```

This is an **observational diagram**; not every app must implement every state. Business may consider completion at `BusinessCommitted`, while `OffsetCommitted` is technical progress that may lag behind. When a consumer only emits Kafka output, the completion boundary differs accordingly.

## 15. Partitions, Concurrency, and the Contiguous Offset Rule

A consumer group can process multiple partitions concurrently, yet committed offsets are tracked **independently per topic-partition**.

### Dangerous Asynchronous Processing Example

```text
Partition P0:
  offset 100 -> async task still running
  offset 101 -> async task finished
  offset 102 -> async task finished

Bad commit position: 103
Crash now -> offset 100 effect is lost
```

To commit position 103, all records from the prior committed position through 102 must be resolved per group policy. Committing "across a gap" at offset 100 loses replay capability if task 100 has not finished.

### Spring Kafka `asyncAcks`

In certain versions, Spring Kafka supports asynchronous acknowledgments/out-of-order ACKs by pausing or tracking pending offsets until contiguous progress can commit. This carries trade-offs in throughput, pausing, and duplicate risk on crash. Never enable `asyncAcks` and ignore ordering constraints; tests should intentionally create **slow offset N, fast N+1**, verifying the broker commit does not advance past unresolved N.

### Rebalance When a Consumer Dies or Partitions Change Ownership

If a consumer loses group membership while processing, the partition can be reassigned to another instance. The old listener may still be writing to the DB while the new consumer receives the record again. You need:

- Idempotent business transactions.
- Poll/processing models fitting `max.poll.interval.ms` and heartbeats.
- Stop/shutdown handling avoiding commits of stale offsets no longer owned.
- Task isolation preventing effects after losing ownership if fencing is required.
- Monitoring rebalance events and retries rather than assuming callbacks fire once.

## 16. Consumer Lag: Monitor It, Never Rely on It Alone for Completion

Lag is typically estimated from log end offset minus committed/consumer position per topic-partition. For example:

```text
log end offset = 150
group committed offset = 146
lag ≈ 4 records
```

Low lag can mean the consumer is keeping up; **lag = 0 does not prove business state is right** when:

- Auto-commit advanced before DB writes finished.
- Listener swallowed exceptions while the container treated them as success.
- DLT recovery advanced the group even though the business effect failed.
- Outbox/event schema was wrong and the listener wrote bad data.
- No consumer is running, or offsets/queries are stale/cached.

To confirm completion, combine **broker cursors** with **DB readbacks**, event IDs, and application statuses.

### Metrics to Separate

| Metric/Event | Meaning | When Useful |
|---|---|---|
| `records_polled_total` | How many records were fetched | Detecting silent consumers |
| `business_commits_total` | DB/application effects committed | Tracking real throughput |
| `duplicate_event_total` | Replays deduplicated by inbox | Distinguishing at-least-once from double-effect bugs |
| `offset_commit_success_total` | Group cursor commits succeeded | Spotting slow cursor advancement |
| `offset_commit_failure_total` | Coordinator/commit errors | Investigating rebalances, timeouts |
| `retry_attempts_total` | Re-executions per policy | Spotting transient failures |
| `dlt_publish_total` | Isolated failed records | Avoiding confusion with business success |
| `consumer_lag` | Lag in records | Capacity, backlog, and operations |
| `processing_latency` | Poll → DB/business finish | Timeouts/SLOs |
| `completion_latency` | Event created → domain-completed | Business SLOs |

## 17. Testcontainers: Real Kafka + Real PostgreSQL at the Right Scope

To obtain offset-commit evidence, **mocking `Acknowledgment` in a unit test is not enough**. A real Kafka broker or integration environment with a real consumer coordinator is required. For PostgreSQL, use the real engine to verify transactions and unique constraints.

### 17.1. Required Resources and Configuration

- Kafka broker Testcontainers, image/version compatible with Kafka client libraries.
- PostgreSQL Testcontainers for `processed_event` and `order_projection`.
- Spring Boot context with `KafkaTemplate`, `@KafkaListener`, manual ACK container factory, and DB transaction manager.
- Real migrations (Flyway/Liquibase) creating tables/constraints.
- Dedicated test topic/consumer group namespaces when running in parallel.
- Producer serializer and consumer deserializer matching the event contract.
- Listener assigned partitions before the test sends events when avoiding readiness races.

Structural example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest
class OrderProjectionMessagingIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("messaging_it");

    // Add KafkaContainer matching your Testcontainers version:
    // static final KafkaContainer kafka = ...;

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);

        // registry.add("spring.kafka.bootstrap-servers",
        //              kafka::getBootstrapServers);
    }

    // @Autowired KafkaTemplate<String,String> producer;
    // @Autowired JdbcTemplate jdbc;
    // @Autowired KafkaListenerEndpointRegistry listeners;
}
```

This is a **guide skeleton**, not a complete class: it omits the Kafka container, topic, group, publisher/consumer config, migrations, and assertions. Never claim "tested with real Kafka" while container and property lines remain commented out. `KafkaContainer` package names change across Testcontainers versions; pick the module/container matching your actual dependency.

### 17.2. Using `KafkaContainer` Compatible with Your Version

Recent Testcontainers lines support `org.testcontainers.kafka.KafkaContainer` and supported Kafka images; older versions use different classes/packages. When applying, check:

- Image supports KRaft/ZooKeeper per test configuration.
- Bootstrap servers come from `getBootstrapServers()`, never hardcoded `localhost:9092`.
- Topics are created explicitly via `NewTopic` beans/`AdminClient` or test setup.
- Partitions/replication factor fit single-node Kafka tests.
- Spring Kafka consumer group ID and serializer/deserializer target the container.

When the dependency is real Kafka and Docker is unavailable, required integration tests should **fail or report blocked**, never silently mock Kafka and still claim committed-offset verification.

## 18. JUnit Integration Test: Distinguishing Producer ACK, DB Completion, and Offset Commit

A thorough technical test can split into **three independent assertions**, rather than only checking that a consumer received an event:

1. `KafkaTemplate.send(...).get(...)` returns metadata: producer ACK.
2. PostgreSQL has inbox/projection matching `eventId` after the consumer transaction.
3. Kafka consumer group committed offset surpasses the published record's offset **for that exact partition**.

### 18.1. Sending the Event and Observing the Projection

```java
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
UUID customerId = UUID.randomUUID();

String payload = """
    {
      "eventId":"%s",
      "orderId":"%s",
      "customerId":"%s",
      "status":"created",
      "version":1
    }
    """.formatted(eventId, orderId, customerId);

SendResult<String, String> sendResult =
    producer.send(
        topicName, orderId.toString(), payload
    ).get(10, TimeUnit.SECONDS);

RecordMetadata sent = sendResult.getRecordMetadata();
assertThat(sent.topic()).isEqualTo(topicName);
assertThat(sent.offset()).isGreaterThanOrEqualTo(0L);

// Wait for observable business DB effect; do not sleep statically.
await().atMost(Duration.ofSeconds(15))
    .untilAsserted(() -> {
        Long inboxCount = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM processed_event
            WHERE event_id = ?
            """,
            Long.class, eventId
        );

        String status = jdbc.queryForObject(
            """
            SELECT status FROM order_projection
            WHERE order_id = ?
            """,
            String.class, orderId
        );

        assertThat(inboxCount).isEqualTo(1L);
        assertThat(status).isEqualTo("created");
    });
```

This snippet assumes `producer`, `jdbc`, and `topicName` are injected test fixtures; `UUID`, `Duration`, `SendResult`, `RecordMetadata`, `TimeUnit`, and Awaitility/AssertJ imports belong in the project. It verifies **broker publish + DB completion**. It does not yet check offset commit; use the separate probe below.

### 18.2. Querying Committed Group Offsets via `AdminClient`

```java
TopicPartition partition = new TopicPartition(
    sent.topic(), sent.partition()
);

try (AdminClient admin = AdminClient.create(
        Map.of(
            AdminClientConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers()
        )
    )) {

    await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            Map<TopicPartition, OffsetAndMetadata> offsets =
                admin.listConsumerGroupOffsets(groupId)
                    .partitionsToOffsetAndMetadata()
                    .get(5, TimeUnit.SECONDS);

            OffsetAndMetadata committed = offsets.get(partition);

            assertThat(committed).isNotNull();

            // Committed position must surpass the processed offset.
            assertThat(committed.offset())
                .isGreaterThan(sent.offset());
        });
}
```

This is a **Kafka consumer group probe**, not a mock `Acknowledgment` method. It requires:

- `kafka` is a real `KafkaContainer`, and `groupId` is the listener's group.
- The listener was assigned and processed that exact record.
- No concurrent tests advance the group offset on the same partition and cause a false green assertion.
- When a partition holds multiple records, `committed.offset() > sent.offset()` only proves the group cursor passed that record; **combine with inbox/projection assertions** to prove the effect.
- Broker/clients and ACLs permit `AdminClient` to read offsets.
- With transactional Kafka listeners, check visibility/commits per matching transaction config.

### 18.3. Avoiding Races When Sending Immediately After Startup

A started listener container is not necessarily **assigned** topic partitions yet. Wait for assignment via `KafkaListenerEndpointRegistry` and `spring-kafka-test` utilities like `ContainerTestUtils.waitForAssignment(...)` (by version), or an application/test-supported readiness barrier.

If a consumer group uses `auto.offset.reset=latest` and a record is published **before the first assignment**, the new listener may start at the end of the log and miss the test record. That is a harness race, not evidence that the business consumer drops events once validly subscribed.

## 19. Crash-Injection Tests: When Should Real Failures Be Simulated?

A passing integration test reading offsets still does not protect the window between DB commit and ACK. To test reliability, use intentional fault injection rather than killing processes randomly and hoping a race happens.

### 19.1. Failure Mid-DB Transaction

**Given:** record E, clean DB fixture.

**When:** the handler inserts `processed_event` and then fails before updating `order_projection`, inside the **same DB transaction**.

**Then:** no inbox marker, no projection effect; listener does not ACK success; after fix/retry the record processes successfully.

Crucially, the fault triggers after the inbox insert; if a test only forces invalid JSON parsing **before the transaction**, it has not tested rollback atomicity.

### 19.2. DB Commit Succeeds While ACK Has Not Run

**Given:** event E not yet committed by the group.

**When:** the handler applies DB changes and commits, yet a fault-injection barrier blocks right before acknowledgment and the consumer process/container stops or the record is replayed under control.

**Then:** the event may be redelivered; `processed_event.event_id` is unique; the projection is not applied twice; finally the group offset advances after successful replay.

If using a test-only hook, place it at the **boundary after DB commit before ack** without diverging far from production logic. Never use `Thread.sleep` hoping to kill at the right moment.

### 19.3. DLT Recovery

**Given:** an event with bad schema/unsupported version and finite retry policy.

**When:** the listener cannot process it and the error handler really publishes to DLT.

**Then:** DLT contains a record with the same `eventId` and origin; the business DB is unmutated; the source group offset advances **per recovery contract**, not as business success. If the DLT producer fails, never consider recovery complete.

### 19.4. Shutdown/Rebalance

**Given:** a consumer processing a slow record while another instance joins the group.

**When:** rebalance/revocation occurs.

**Then:** do not commit offsets past unprocessed records; DB idempotency protects against duplicates; processing does not hang forever. Run with bounded timeouts and assert group state after settling.

## 20. Isolating Data, Topics, Groups, and Transactions for CI

### 20.1. Use Dedicated Identities per Scenario

- Unique UUID `eventId` per business event.
- Unique `orderId`/`requestId`, not relying on absolute offset order.
- Unique group ID per test class/run unless explicitly testing resume behavior.
- Dedicated topics or test namespaces/partitions with explicit ownership.
- Dedicated PostgreSQL databases/schemas or fixture keys.
- DLT and retry topics also require cleanup/isolation, not just source topics.

### 20.2. Never Truncate the DB While Consumers Are Still Writing

If JUnit deletes `order_projection` and a listener from a prior test event commits a row afterward, the next test sees stale data. With async consumers:

1. Wait for the scenario to reach a terminal state (committed/recovered/DLT).
2. Pause/stop consumers and relays if needed.
3. Clean up FKs/inbox/outbox/projections by ownership.
4. Resume listeners once fixtures/migrations are ready.
5. Never reset an entire shared database while parallel tests run.

### 20.3. JUnit `@Transactional` Has Limits

In `@SpringBootTest` tests, Kafka listeners run on a different thread/transaction from JUnit. Rolling back a test-managed transaction does not undo DB transactions committed by the consumer. Use committed fixtures and cleanup by `eventId`, or disposable Testcontainers databases.

### 20.4. Never Use Absolute Offsets as Expected Values

A topic may already contain prior writes or changed retention; offsets do not always start at 0 on every run. Assert using the **`RecordMetadata.offset()`** of the event just published and the group's committed offset **after** that event is actually processed—never assert `offset == 0`.

### 20.5. Protect Builds from False Greens

- Ensure Gradle/Maven runs `*IT` classes, the JUnit Jupiter engine, and the right test source set.
- Inspect JUnit XML for required tests; never silently skip when Docker is unavailable.
- When Kafka/PostgreSQL fails to start, classify the failure as **infrastructure/setup**, rather than blaming consumer code.
- Log sanitized topic, partition, offset, group ID, `eventId`, DB row count, and DLT decision.
- Never log payloads containing PII, credentials, or real tokens.

## 21. When Should a Real System Be Considered "Done"?

A practical question is **"Can the HTTP API return success after Kafka producer ACK?"** The answer depends on the contract.

### Example A — API Only Needs to Accept the Request

The API writes a durable job/outbox row, returns `202 Accepted` and a `jobId`. Callers poll `GET /jobs/{id}` for status. Producer/consumer continue asynchronously. When testing HTTP 202, assert only that the job was saved; do not require the projection immediately.

### Example B — API Guarantees the Order Was Created

The API writes the PostgreSQL order row inside a transaction and returns `201 Created` after commit. Kafka notifications may follow later. Testing 201 requires querying the committed row; do not wait for the Kafka consumer unless the contract promises the projection is ready at 201.

### Example C — API Guarantees the Projection Is Readable

If callers receive `200 Completed` only when the read model is ready, the app needs business completion coordination (job state, bounded polling/waiting, callback/response) and tests for the right projection. **Advancing consumer group offset** is insufficient as a completion condition if the DB projection could be wrong.

### Example D — Payment/Email Dispatch Workflows

A downstream provider returning HTTP 202 means the request was accepted, not that funds settled or the email was delivered. Provider events/callbacks or matching reconciliation state are needed. Kafka ACK/offset commits do not supply that final proof.

**Contract governance lesson:** API docs, event schemas, metrics, and test assertions must agree on the **definition of done** at the exact same layer.

## 22. Hands-On Exercise: Verifying Three Completion Boundaries of `OrderCreated`

**Scenario:** Service `orders` writes PostgreSQL and outbox; a relay publishes `OrderCreated`; consumer `projection-service` updates `order_projection` in PostgreSQL and manually ACKs Kafka.

### Task A — Producer ACK Is Not Consumer Completion

**Given:** a fresh Kafka topic/test group and a database with no `order_projection` for `eventId=E`.

**When:** the producer publishes E and `KafkaTemplate.send(...).get(...)` returns metadata.

**Then:** record the broker ACK including topic/partition/offset. Do not assert the projection at ACK time; await DB readback separately and measure time to completion.

**Question:** If the event goes to DLT, producer send succeeded while DB projection stays empty; how should system status report this?

### Task B — DB Rollback Before ACK

**Given:** the service transaction inserts `processed_event` marker and intentionally fails while updating the projection.

**When:** the Kafka listener processes E.

**Then:** both marker and projection roll back; acknowledgment does not run on the success path; retry/DLT policy applies properly. Tests must read back from real PostgreSQL.

**Question:** Why does verifying the service exception type with Mockito not prove PostgreSQL transaction rollback?

### Task C — Replay After DB Commit, Before ACK

**Given:** an event E processed and DB-committed, with offset uncommitted due to fault injection.

**When:** the consumer restarts/replays E.

**Then:** only one inbox marker and one business effect exist; group offset eventually advances past E; duplicate delivery is observed without creating duplicate business side effects.

**Question:** Why can at-least-once delivery and effectively-once database effects both hold true?

### Task D — Out-of-Order Versions

**Given:** order version 2 has already been applied, and version 1 arrives late with a different `eventId`.

**When:** the listener processes the version 1 event.

**Then:** the projection does not regress to the older state; ignore/reconcile/missing-event decisions follow policy. Do not rely solely on `eventId` uniqueness to prevent out-of-order updates across distinct IDs.

### Task E — What Kind of Completion Is DLT?

**Given:** an unparseable malformed event with bounded retries.

**When:** the recovery path sends the record to DLT.

**Then:** DLT holds the event info and origin, the consumer group advances past the main topic per policy, and business status remains failed/pending reconciliation. Never publish `order_processed=true` when the effect never occurred.

### Required Evidence Sheet

| Boundary | Expected | Probe / Assertion |
|---|---|---|
| Producer → broker | Broker ACK per producer config | `SendResult.RecordMetadata` |
| Broker → consumer | Consumer assigned, record polled | Listener probe/record metadata |
| Consumer → DB | Inbox + projection commit once | JDBC query by `eventId`/`orderId` |
| Listener → Kafka group | Offset commit after DB completion | `AdminClient` group offsets |
| Failure → DLT | Poison message isolated | DLT consumer/probe and metadata |
| Replay/duplicate | Business effect not doubled | Unique inbox + projection version |
| API status | Accepted/Created/Completed matches contract | HTTP + DB/job-state assertions |
| CI | Required tests run, isolation works | JUnit XML, topic/group/test IDs |

**Completion criteria:** at least one integration test using **real Kafka broker and real PostgreSQL**, separating the three assertions (producer ACK, DB committed effect, group offset commit); one negative test proving no success ACK runs before the effect completes; and clear documentation of what remains unproven when mocks or DLT are involved.

## 23. Pre-Merge Checklist

- [ ] Defined whether ACK belongs to producer, broker, listener, consumer group, or business client?
- [ ] Explicitly stated whether completed = durable queued, DB committed, projection ready, or delivered?
- [ ] For Kafka, distinguished record offset N from committed **next position** N+1?
- [ ] Tracked consumer group, topic, partition, and `eventId` separately?
- [ ] Did not treat `KafkaTemplate.send` success as proof of consumer completion?
- [ ] Did not treat an `acknowledge()` call as guaranteed broker offset commit?
- [ ] Did not commit offset before DB/business effects reached their completion boundary?
- [ ] When using `MANUAL`/`MANUAL_IMMEDIATE`, factory, listener, and thread semantics align?
- [ ] Raw consumer auto-commit is not enabled in conflict with container ownership?
- [ ] With async work, ack happens only after real completion and never commits across an offset gap?
- [ ] DB inbox marker + business effect live in the **same** transaction?
- [ ] `eventId` dedup and aggregate version/ordering have replay/out-of-order tests?
- [ ] Retry/DLT policies are bounded and never swallow exceptions into success?
- [ ] DLT publish failure does not cause source records to lose recovery contrary to contract?
- [ ] Kafka transactions are scoped properly to Kafka-to-Kafka rather than faking atomicity with DB?
- [ ] Outbox/inbox protect dual-write/crash windows where needed?
- [ ] Rebalances/shutdowns do not commit offsets while processing is incomplete?
- [ ] Dedicated group IDs/topics/DB fixtures are used for parallel integration tests?
- [ ] Real Testcontainers broker and PostgreSQL start up; migrations/assignments are ready?
- [ ] Broker offset probes and post-transaction DB queries exist rather than mock listeners alone?
- [ ] Timeouts, Awaitility/polling, DLT, and cleanup do not rely on arbitrary `Thread.sleep`?
- [ ] CI runs required tests and stores sanitized logs with topic/partition/offset/`eventId`?
- [ ] Never labeled a DLT-routed record as "business processed successfully"?

## 24. Self-Check Questions

**1. Does a producer ACK with `acks=all` prove the consumer processed the message?** No. It only confirms publishing per broker replication/ack policy; consumer and DB are downstream milestones.

**2. Consumer polls record offset 41, and committed offset is 42—what does that mean?** Under typical group semantics, 42 is the next position to read; records prior to 42 are considered passed by the group.

**3. Why is committing offset before DB updates dangerous?** A crash after offset commit but before the effect causes the restarting consumer to skip the unprocessed record.

**4. Why can committing the DB before offset cause replay?** A crash between the two commits leaves Kafka unaware of progress, so the record is redelivered.

**5. Must replay always cause double business effects?** No, if the service keeps an inbox/unique event ID and the effect inside the same DB transaction.

**6. Does `acknowledge()` guarantee the broker committed immediately?** Not in every mode; `MANUAL`/`MANUAL_IMMEDIATE` and sync/async commits differ in semantics.

**7. Does the Spring Kafka container always run with Kafka `enable.auto.commit=true`?** No. Modern versions typically manage offsets themselves with auto-commit disabled unless configured otherwise.

**8. Can offset 103 be committed while offset 100 is still processing?** Unsafe if record 100 is unresolved, because a restart may skip it.

**9. Does Kafka exactly-once automatically include PostgreSQL and email?** No. Kafka EOS primarily protects transactional Kafka processing/output/offsets, not cross-resource atomic commits.

**10. Does a unique `eventId` replace aggregate ordering/versioning?** No. Two events with different IDs can arrive out of order; versioning/cursors or reconciliation rules are still needed.

**11. Why must the inbox marker commit together with the projection update?** If the marker commits before the effect and the effect fails, retries will treat the event as processed and wrongly skip it.

**12. Does a DLT record mean the business task succeeded?** No. It shows a failure was isolated; the business effect may not have occurred.

**13. When group lag equals 0, is the projection guaranteed right?** No. Auto-commit, swallowed errors, DLT recoveries, or data bugs can advance offsets while the DB is wrong.

**14. Is RabbitMQ `basicAck` a Kafka offset commit?** No. RabbitMQ ACK confirms delivery on a queue/channel; Kafka tracks group offsets per partition.

**15. Do `KafkaProducer` future success and an `AdminClient` group offset probe test the same layer?** No. The future tests producer broker ACK; `AdminClient` tests consumer group progress.

**16. Does `auto.offset.reset=earliest` replay all records for an existing group ID?** No. Existing committed offsets are normally used if valid.

**17. If a consumer handler does async work, when should it ack?** After the work and contracted side effects have genuinely finished, following framework-supported ack/offset ordering.

**18. Should HTTP 202 be treated as "consumer finished writing to DB"?** Not by default. 202 usually only confirms acceptance; an explicit contract and separate status/projection probe are needed.

**19. What should a durable integration test observe?** Producer ACK, business DB commit, committed group offset, along with `eventId` and failure recovery if in scope.

**20. What is the most important question when hearing "message done"?** **Done at which boundary, confirmed by whom, which state is durable, and will crashing right afterward trigger replay or lost effects?**

**Conclusion:** Acknowledgment, Kafka offset commit, and business completion are **three distinct milestones**. Producer ACK does not say the consumer processed anything; listener ACK does not automatically prove the broker persisted the cursor; an advancing offset does not guarantee PostgreSQL, emails, or read models are right. Reliable designs typically place business DB transaction + idempotent inbox before consumer offset commit, use an outbox for publishing from DB, verify retries/DLT, and define API completion boundaries explicitly. With JUnit, Spring Kafka, PostgreSQL/Kafka Testcontainers, isolated fixtures, DB readbacks, and `AdminClient` offset probes, integration tests provide real evidence that the system **completes the right work**, even across crashes, replays, and rebalances.
