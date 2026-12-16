# Producer, Broker, Consumer, and Integration Boundaries to Test

## Learning Objectives

In messaging-based systems, a successful `producer.send()` call does not mean the business operation is complete. A message may have been written to the broker without the consumer having processed it yet; the consumer may write to the database successfully and crash before acknowledging the offset; or a service may commit an order and crash before sending the event. These failure cases only surface when testing the exact **boundaries between producer, broker, consumer, and business resources**.

This lesson belongs to the **Messaging and Events** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module, which focuses on designing integration tests to verify real interactions across API, service, database, messaging, and external dependencies. You will learn how to apply JUnit 5, Spring TestContext, Spring Kafka, Testcontainers, fixtures, transactions, and data isolation to build a reliable test suite in CI.

After this lesson, you will be able to:

- Map and clearly distinguish the `service → producer → broker → consumer → database/dependency` boundaries.
- Define an event contract containing `eventId`, aggregate ID, key, schema version, and metadata needed for tracing and deduplication.
- Verify that a message is actually serialized, published, stored, and consumed through a real broker rather than merely verifying a mock method.
- Explain delivery semantics such as **at-most-once**, **at-least-once**, retries, offset/ack, duplicates, and ordering.
- Write integration tests using Kafka and PostgreSQL Testcontainers, Spring TestContext, and bounded asynchronous assertions.
- Test transaction boundaries, transactional outbox, consumer idempotency, poison message errors, retries, and dead-letter topics/queues.
- Design tests that remain stable under repeated runs, parallel execution, or slow dependency responses in CI.

## 1. Where Does an Event Travel?

Suppose the order service receives an HTTP request to create an order and then emits `OrderCreated` so the reporting service can update its read model.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant A as Order API
    participant D as PostgreSQL (orders + outbox)
    participant P as Producer / Outbox relay
    participant K as Kafka broker
    participant U as Order consumer
    participant R as Projection database
    C->>A: POST /api/orders
    A->>D: BEGIN, INSERT order + outbox
    D-->>A: COMMIT
    A-->>C: 201 Created
    P->>D: Read unpublished outbox
    P->>K: Publish OrderCreated (key = orderId)
    K-->>P: Acknowledgement
    P->>D: Mark outbox as sent
    K->>U: Deliver record
    U->>R: Transaction: dedupe + update projection
    R-->>U: COMMIT
    U->>K: Commit offset / acknowledgement
~~~

There are at least **six independent boundaries**:

1. HTTP → application service: input, authentication, validation, idempotency.
2. Service → database: atomicity of the order, outbox, and business constraints.
3. Outbox relay/producer → broker: serialization, topic, key, headers, acknowledgement, and send errors.
4. Broker → consumer: subscription, group, partition, deserialization, offset, or acknowledgement.
5. Consumer → database/external API: turning the event into durable side effects, duplicate handling.
6. Consumer → broker (ack/retry/DLT): errors, retries, dead-letter routing, and progress commitment.

No single assertion such as `verify(kafkaTemplate).send(...)` can prove this entire journey. It only confirms that the code **called** a mock.

### Five Easily Confused Types of "Success"

| Observation | What Is Actually Proven | What Is Not Yet Proven |
| --- | --- | --- |
| `service.create()` returns an ID | The service returned a result | Whether DB committed, whether event was emitted |
| `kafkaTemplate.send(...)` returns a future | The client scheduled the send | Whether the broker stored the record and acked it |
| Send future completes successfully | The broker acknowledged according to producer config | Whether the consumer has processed it |
| Consumer receives the record | The broker delivered it to the consumer | Whether the business transaction committed |
| Database projection has a row | Side effects are observable | Whether the offset committed, whether replay is safe |

When reporting test results, explicitly state **which boundary was proven**, rather than lumping everything together as "event processed successfully".

## 2. Producer, Broker, and Consumer Have Different Responsibilities

### Producer

The producer receives an event from the domain/application, serializes it into wire format, chooses a topic/exchange, key/routing key, and headers, and sends it to the broker. In Kafka, `KafkaTemplate.send(...)` returns `CompletableFuture<SendResult<K,V>>` in modern Spring Kafka versions. Tests must verify the payload, key, partition/headers when needed, and send acknowledgement—not just method invocation.

### Broker

The broker is the intermediary system managing records, durability, routing, delivery, and replay capability according to the specific technology.

- **Kafka:** topics are split into partitions, records have offsets; consumer groups assign partitions, and reading progress is tied to committed offsets. Records remain retained according to retention policy rather than being deleted immediately just because one consumer read them.
- **RabbitMQ/AMQP:** exchanges route to queues via bindings/routing keys, and consumer acknowledgements handle message completion; on nack/requeue, the broker may redeliver depending on configuration.
- **Other systems:** SQS, NATS JetStream, Pulsar, or cloud-managed brokers have their own visibility timeout/ack/redelivery and ordering mechanisms.

### Consumer

The consumer receives the record, deserializes it, validates the contract, decides whether it can process it, invokes the service/domain, writes to the DB, and acknowledges processing. A correct consumer needs policies for duplicates, retries, poison messages, concurrency, and commit/ack.

| Aspect | Kafka | Typical RabbitMQ |
| --- | --- | --- |
| Target destination | Topic/partition | Exchange → queue |
| Ordering | Per partition; no topic-wide ordering guarantee | Depends on queue, concurrency, and requeue |
| Progress | Offset commit per consumer group | Ack/nack per delivery |
| Replay | Can seek/reset offsets within retention | Acked messages usually lack an equivalent replay mechanism |
| Dead-letter | Typically `.DLT` convention and error-handling publisher | DLX/DLQ via policy/binding |
| Key integration tests | Key, offset, group, partition, redelivery | Routing, binding, ack/nack, prefetch, DLQ |

This lesson uses **Kafka + Spring Kafka** as the implementation example. The principles of defining boundaries, transactions, idempotency, and isolated data apply more broadly, though you should not port Kafka APIs literally to RabbitMQ.

## 3. Event Contracts Must Be Independent of Java Entities

Define an event representing a newly created order:

~~~json
{
  "eventId": "f2b08ec5-d22d-4cbf-a3f4-cce0dbdc330c",
  "eventType": "order.created",
  "schemaVersion": 1,
  "orderId": "0b56eb6c-875a-45db-9cf7-4acdbe3d6f85",
  "tenantId": "tenant-a",
  "customerId": "customer-42",
  "totalAmount": 149.90,
  "occurredAt": "2026-05-14T09:30:00Z"
}
~~~

| Field | Purpose | What Integration Tests Should Check |
| --- | --- | --- |
| `eventId` | Unique identity of **a single event**, used for deduplication | Replaying the same event keeps the same ID |
| `eventType` | Business classification | Matches published value; independent of Java class name |
| `schemaVersion` | Distinguishes contract format | Consumer handles the exact versions it supports |
| `orderId` | Aggregate ID; used as Kafka key | Same order has a stable key |
| `tenantId` | Business partitioning/authorization | No cross-tenant data mixing; validate value |
| `customerId` | Business reference | Do not replace customer ID with fake data |
| `totalAmount` | Monetary amount from source of truth | No precision loss from binary floating point |
| `occurredAt` | Business occurrence timestamp | Do not use as the sole source for deciding processing order |

Events **should not** be directly serialized JPA entities. Entities may contain lazy associations, internal fields, or structures that change with ORM mappings. Use a versioned DTO/event to keep the contract stable.

In Java:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderCreatedEvent(
        UUID eventId,
        String eventType,
        int schemaVersion,
        UUID orderId,
        String tenantId,
        String customerId,
        BigDecimal totalAmount,
        Instant occurredAt
) {}
~~~

The illustrative code assumes Java 17+ and Jackson configured by Spring Boot to handle `Instant`; business validation and payload size limits should be added in the appropriate adapter.

### Key, Header, and Payload Are Three Separate Parts

- Kafka **record key** can be `orderId`, ensuring events for the same order go to the same partition (assuming unchanged partitioner/topic).
- **Headers** may carry correlation ID, trace ID, content type, and version when specified by the contract.
- **Value/body** is the JSON/Avro/Protobuf event requiring an explicit schema.

Do not blindly trust `tenantId` or `userId` in messages from any source if the system has multiple producers with varying trust levels. Verify signatures/ACLs/producer identity or network boundaries per architecture, and validate content before updating tenant data.

## 4. Draw Test Boundaries Before Writing Tests

The problem can be split into independent questions:

| Boundary | Question | Required Evidence |
| --- | --- | --- |
| Order API → DB | Are the order and outbox committed together? | PostgreSQL order row and outbox row after commit |
| Outbox → producer | Which event is picked up to publish? | Exact event ID/payload/key; uncommitted records are not sent |
| Producer → Kafka | Did the broker receive the real record? | Test Kafka consumer reads the exact record from the topic |
| Kafka → consumer | Does the listener subscribe to the right topic/group? | Real consumer runs and writes side effects |
| Consumer → DB | Is the record processed once in terms of **business effect**? | Inbox/dedupe and projection row |
| Consumer failure → retry/DLT | Are failing messages retried infinitely or lost? | Bounded attempt count; record appears on DLT |
| Schema evolution | Can old consumers read new events (or vice versa per policy)? | Versioned fixtures + contract test |
| CI isolation | Can reruns execute without affecting other tests? | Separate topic/group/ID namespace, cleanup, deadline |

**Principle:** When verifying **broker integration**, do not mock `KafkaTemplate` and do not call listener methods directly. When testing pure business calculation logic, unit tests may not need a broker. Pick the right layer and avoid overclaiming.

## 5. Reasonable Testing Levels

| Level | Real Components | Scope |
| --- | --- | --- |
| Producer/serializer unit test | Mapper and event builder | Field values, schema validation |
| Consumer handler unit test | Handler + fake/mock repository | Domain rules and error branches |
| Client integration | `KafkaTemplate` + Kafka Testcontainers + test consumer | Topic, key, serialization, broker acknowledgement |
| Consumer integration | Kafka Testcontainers + `@KafkaListener` + PostgreSQL Testcontainers | Listener, deserialization, DB transaction, ack/retry |
| End-to-end module | HTTP API/service + PostgreSQL/outbox + Kafka + consumer | Business journey and eventual consistency |
| Cross-service contract test | Producer/consumer schemas, old/new fixtures | Compatibility during staggered version deployments |

`@SpringBootTest` alone does not mean real Kafka or a real database is running; you must verify that test dependencies are properly wired. Conversely, having Kafka Testcontainers while mocking the repository does not prove post-consumer data effects.

## 6. Kafka, Offsets, Partitions, and Guarantees to Understand Correctly

### Ordering

Kafka guarantees record order by offset **within a single partition**. There is no global ordering across multiple partitions. Using `orderId` as the key routes events for the same order into the same partition given a stable partitioner and partition count; changing the partition count can affect key distribution for new records.

~~~mermaid
flowchart LR
    P["Producer: key=orderId"] --> K["Kafka topic: order-events"]
    K --> K0["Partition 0: offsets 0,1,2..."]
    K --> K1["Partition 1: offsets 0,1,2..."]
    K --> K2["Partition 2: offsets 0,1,2..."]
    K0 --> C0["Consumer instance A"]
    K1 --> C0
    K2 --> C1["Consumer instance B"]
~~~

Ordering tests must create **two events with the same key** and assert processing order based on the contract; do not rely on the ordering of two events across different keys/partitions. If multiple threads, retries, or async handlers are involved, specify the mechanism preserving order inside the consumer.

### Consumer Groups

- Consumers in the **same group** share the topic's partitions; not every instance receives every record.
- Two different groups maintain separate progress, and each group can process the same record.
- A test consumer using the same group ID as the production group may **compete for partitions** with the listener under test, causing flaky tests or altering application behavior.
- Use a separate group for observer/test probes and separate namespaces/topics if needed.

### Offset Commit Differs from Transaction Commit

Committing a Kafka offset states that the consumer group has recorded progress. Committing PostgreSQL states that business data is durably saved. Do not assume the two commits form a single atomic transaction. If the DB commits and the consumer crashes before committing the offset, the broker may redeliver the record. That is why consumers need idempotent processing.

## 7. Delivery Semantics and Testing Consequences

| Semantics | Behavior | Risk |
| --- | --- | --- |
| At-most-once | Processed at most once, but messages may be lost on error | Lost updates/events |
| At-least-once | May redeliver until successful | Duplicate side effects |
| Exactly-once within a specific scope | Certain broker/transaction APIs guarantee exactness within a defined boundary | Does not automatically guarantee external HTTP/DB side effects exactly once |

Kafka supports idempotent producers and transactional Kafka processing under specific conditions. However, "exactly-once" within a Kafka pipeline **does not automatically make** PostgreSQL, email, or external payments idempotent. For consumers writing to SQL, proper deduplication/transactions or a designed and verified coordination protocol is required.

### Two Typical Failure Windows

**Window A — sending after DB commit:**

1. Order commits.
2. Process crashes before producer sends the event.
3. Order exists, but downstream receives no notification.

**Window B — consumer commits DB before acking offset:**

1. Listener receives event.
2. Handler writes projection and commits.
3. Process crashes before offset commit.
4. Consumer restarts, rereads the record, and may write again.

A resilient architecture typically uses **transactional outbox at the producer** and **idempotent consumer/inbox at the consumer**. Integration tests should simulate or verify these two failure windows, not just the happy path.

## 8. Designing the Database Schema for Order, Outbox, and Inbox

PostgreSQL example:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(80) NOT NULL,
    customer_id VARCHAR(80) NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL
        CHECK (total_amount >= 0),
    status VARCHAR(24) NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    schema_version INTEGER NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON outbox_events(created_at, event_id)
    WHERE published_at IS NULL;

CREATE TABLE order_projection (
    consumer_name VARCHAR(80) NOT NULL,
    order_id UUID NOT NULL,
    tenant_id VARCHAR(80) NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL,
    PRIMARY KEY (consumer_name, order_id)
);

CREATE TABLE processed_events (
    consumer_name VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Here `order_projection` is a read model dedicated to a consumer, which may reside in a different DB/schema in a real architecture; putting them in the same PostgreSQL test instance is merely for ease of observation. In multi-service applications, do not accidentally turn a shared database into production coupling just because the tables appear together in an example.

### Why Are Both Outbox and `processed_events` Tables Needed?

- **Outbox** records the intent to publish in the **same transaction as the order**; the relay processes it after commit.
- **Processed events (inbox/dedupe)** records applied events in the **same transaction as the projection update**.
- The producer may publish an outbox event multiple times on crash/retry; the consumer deduplicates by `(consumer_name,event_id)` so business effects are not repeated.

The deduplication key must be tied to the **true event identifier**, not `orderId` in place of `eventId` if the same order can emit multiple valid events.

## 9. Producer Boundary: Creating Order and Outbox Atomically

Example service receiving an order creation command. Within the same transaction:

~~~java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

@Service
class OrderCreationService {
    private final JdbcTemplate jdbc;
    private final ObjectMapper mapper;
    private final Clock clock;

    OrderCreationService(
            JdbcTemplate jdbc, ObjectMapper mapper, Clock clock) {
        this.jdbc = jdbc;
        this.mapper = mapper;
        this.clock = clock;
    }

    @Transactional
    public UUID create(
            String tenantId, String customerId,
            BigDecimal amount) {

        if (tenantId == null || tenantId.isBlank()
                || customerId == null || customerId.isBlank()
                || amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        UUID orderId = UUID.randomUUID();
        OrderCreatedEvent event = new OrderCreatedEvent(
                UUID.randomUUID(),
                "order.created",
                1,
                orderId,
                tenantId,
                customerId,
                amount,
                Instant.now(clock));

        // Serialize before SQL so JSON errors do not leave
        // partial INSERT statements in the transaction.
        String payload;
        try {
            payload = mapper.writeValueAsString(event);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                    "Cannot serialize OrderCreated", ex);
        }

        jdbc.update("""
            INSERT INTO orders
                (id, tenant_id, customer_id, total_amount, status)
            VALUES (?, ?, ?, ?, 'CREATED')
            """, orderId, tenantId, customerId, amount);

        jdbc.update("""
            INSERT INTO outbox_events
                (event_id, aggregate_id, event_type,
                 schema_version, payload, created_at)
            VALUES (?, ?, ?, ?, CAST(? AS jsonb), ?)
            """,
            event.eventId(), event.orderId(),
            event.eventType(), event.schemaVersion(),
            payload,
            java.sql.Timestamp.from(event.occurredAt()));

        return orderId;
    }
}
~~~

An appropriately configured test/system `Clock` bean is assumed by the example. The code deliberately serializes **before both INSERT statements** and translates serialization errors into a runtime exception; thus, no business data is written if JSON is invalid. In Spring, a checked `JsonProcessingException` escaping a `@Transactional` method does not trigger rollback by default; if serialization happens after INSERT, you must set `rollbackFor` explicitly or wrap it in a runtime exception. Saving the order and outbox must still happen in the **same database transaction**.

**What tests must prove:**

- When order creation succeeds and the transaction commits, both the order and outbox row exist with the same `orderId`.
- When an order or outbox constraint fails, **both** roll back.
- When the service throws an error before commit, no unintended "success" event is sent to the broker.
- Schema version, total amount, and tenant ID in the outbox match the committed order.

Do not send to Kafka directly **before** PostgreSQL commits and assume it will roll back with the DB. There is no automatic atomicity across two independent resources.

## 10. Outbox Relay: After Commit Does Not Mean Exactly-Once Publish

An outbox relay may use a scheduler, CDC (e.g., reading the WAL), or a worker polling the unpublished table. A typical flow is:

~~~mermaid
flowchart TD
    A["SELECT unpublished outbox"] --> B["Serialize / pick Kafka key"]
    B --> C["Send record to broker"]
    C --> D{"Broker ack?"}
    D -->|No| E["Keep event unpublished, retry"]
    D -->|Yes| F["UPDATE outbox.published_at"]
    F --> G{"Crash before UPDATE?"}
    G -->|Yes| H["Relay will republish same eventId"]
    G -->|No| I["Marked as published"]
~~~

**Important property:** A process can crash after Kafka acks but before updating the outbox. When the relay restarts, the same event will be published again. Therefore, outbox **reduces the risk of losing events**, but does not by itself guarantee once-only processing at the consumer.

When multiple relay instances run, claiming/leasing/locking such as `SELECT ... FOR UPDATE SKIP LOCKED` or an appropriate CDC mechanism is needed to avoid claiming the same event repeatedly. Be careful about holding database transactions and row locks across a slow HTTP/Kafka call: it can cause lock contention. Design explicit leases/timeouts and publish acknowledgements.

### Producer Using KafkaTemplate

~~~java
import java.util.concurrent.CompletableFuture;
import org.apache.kafka.clients.producer.RecordMetadata;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.support.SendResult;
import org.springframework.stereotype.Component;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;

@Component
class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafka;
    private final ObjectMapper mapper;

    OrderEventPublisher(
            KafkaTemplate<String, String> kafka,
            ObjectMapper mapper) {
        this.kafka = kafka;
        this.mapper = mapper;
    }

    CompletableFuture<SendResult<String, String>> publish(
            String topic, OrderCreatedEvent event)
            throws JsonProcessingException {

        String key = event.orderId().toString();
        String payload = mapper.writeValueAsString(event);
        return kafka.send(topic, key, payload);
    }
}
~~~

The publisher returns a future; future completion represents **broker ack per producer config**. The relay only marks published according to the actual result (and must handle retries on failure). For Kafka, configuring producer `acks=all` and idempotence helps improve durability and reduce duplicates from producer retries, but does not eliminate duplicates from outbox relay crashes or consumer side effects.

## 11. Spring Kafka Configuration and Test Topics

Example application properties:

~~~yaml
app:
  events:
    topic: order-events
    consumer-group: order-projection

spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
      acks: all
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      auto-offset-reset: earliest
      enable-auto-commit: false
~~~

This is an illustrative configuration. In production, partition count, retention, durability, ACLs, retries, group ID, listener concurrency, and DLT must be implemented according to system requirements.

Define test topics (Spring Kafka `KafkaAdmin/NewTopic`) to avoid relying on broker auto topic creation:

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
class MessagingTopics {
    @Bean
    NewTopic orderEvents(
            @Value("${app.events.topic}") String topic) {
        return TopicBuilder.name(topic)
                .partitions(3)
                .replicas(1)
                .build();
    }

    @Bean
    NewTopic orderEventsDlt(
            @Value("${app.events.topic}") String topic) {
        return TopicBuilder.name(topic + ".DLT")
                .partitions(3)
                .replicas(1)
                .build();
    }
}
~~~

With three partitions, the DLT has the same partition count if the default recoverer writes to the matching partition. Kafka client/Spring Kafka/Testcontainers versions may change APIs and images; this snippet is a directional template and you must select compatible dependencies in a real project.

**Do not** use the production group ID in tests. If two test suites share a broker/topic and use the same consumer group, they will compete for partitions, causing each suite to receive only part of the data and become flaky.

## 12. Consumer Handler and Database-Transaction Idempotency

Use `processed_events` to distinguish a **redelivered message** from **business logic that needs to be applied again**.

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderProjectionHandler {
    private static final String CONSUMER_NAME = "order-projection-v1";

    private final JdbcTemplate jdbc;

    OrderProjectionHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreatedEvent event) {
        if (event == null || event.eventId() == null
                || event.orderId() == null
                || event.tenantId() == null
                || event.tenantId().isBlank()
                || event.totalAmount() == null
                || event.totalAmount().signum() < 0
                || !"order.created".equals(event.eventType())
                || event.schemaVersion() != 1) {
            throw new InvalidEventException(
                    "Invalid OrderCreated event");
        }

        int firstTime = jdbc.update("""
            INSERT INTO processed_events
                (consumer_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (consumer_name, event_id)
                DO NOTHING
            """, CONSUMER_NAME, event.eventId());

        if (firstTime == 0) {
            return; // Duplicate: event already processed in a prior commit.
        }

        jdbc.update("""
            INSERT INTO order_projection
                (consumer_name, order_id, tenant_id, total_amount)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (consumer_name, order_id)
            DO UPDATE SET
                tenant_id = EXCLUDED.tenant_id,
                total_amount = EXCLUDED.total_amount
            """,
            CONSUMER_NAME, event.orderId(),
            event.tenantId(), event.totalAmount());
    }
}

class InvalidEventException extends RuntimeException {
    InvalidEventException(String message) {
        super(message);
    }
}
~~~

The core point: INSERT into `processed_events` and INSERT/UPDATE on `order_projection` happen in the **same transaction**.

- If the projection update fails, the processed marker rolls back as well, allowing retries.
- If the projection commits successfully while the Kafka offset has not committed, redelivery carries the same `eventId`, so the handler does not reapply it.
- If the same event is re-emitted with a modified body under the same `eventId`, deduplicating solely by `eventId` can mask a bug; the contract should forbid reusing an `eventId` for different contents, and store a checksum if detection is needed.
- With multiple concurrent consumer processes, the unique constraint `(consumer_name,event_id)` provides concurrency protection rather than just an in-memory `Set`.

This provides an **idempotent effect**, without claiming the broker delivered the event exactly once. Kafka may hold two identical records; the handler protects the final state.

## 13. `@KafkaListener` as the Boundary from Broker to Application

~~~java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventsListener {
    private final ObjectMapper mapper;
    private final OrderProjectionHandler handler;

    OrderEventsListener(
            ObjectMapper mapper, OrderProjectionHandler handler) {
        this.mapper = mapper;
        this.handler = handler;
    }

    @KafkaListener(
        topics = "${app.events.topic}",
        groupId = "${app.events.consumer-group}"
    )
    public void consume(String json) {
        OrderCreatedEvent event;
        try {
            event = mapper.readValue(
                    json, OrderCreatedEvent.class);
        } catch (JsonProcessingException ex) {
            throw new InvalidEventException(
                    "Cannot deserialize event");
        }

        handler.apply(event);
    }
}
~~~

Ideally, the Kafka listener container confirms progress **after the handler returns successfully**. In the example, `OrderProjectionHandler.apply` is called through a Spring bean proxy, so the handler's DB transaction commits before the listener method returns. If the handler throws an exception, the Spring Kafka error handler decides on retry, seek/recover, or DLT according to configuration.

**Do not** commit the offset before the database transaction completes and assume no messages will be lost on crash. Likewise, do not rely on uncontrolled auto-commit when at least at-least-once processing is required.

### Kafka Ack Mode and Transaction Manager

Verify the specific runtime behavior:

- `enable-auto-commit=false` so progress is controlled by the listener container/application.
- Container ack modes like `BATCH` or `RECORD` affect when offsets are committed.
- Manual ack requires matching method signature and configuration; **do not** call `ack.acknowledge()` before DB processing succeeds.
- Kafka transactions and JDBC transactions are two separate resources. Transaction managers can be ordered within a pipeline, but do not by default turn Kafka + PostgreSQL into an atomic distributed transaction.

Tests can intentionally inject a DB failure and then restart/trigger redelivery to verify that markers and projections are not half-written.

## 14. Dead-Letter and Retry on Poison Messages

A *poison message* is a record that the consumer cannot process successfully under the contract—for example, invalid JSON, unsupported schema version, blank tenant ID, or negative monetary field.

Different error categories should not be handled identically:

| Error Type | Example | Typically Appropriate Policy |
| --- | --- | --- |
| Transient dependency | Temporary DB disconnect, HTTP 503 | Bounded retry with backoff |
| Invalid event | Malformed JSON, missing required field, unsupported version | DLT/quarantine, no infinite retry |
| Expiring business conflict | Locked resource | Conditional retry per use case |
| Authorization/tenant violation | Event from untrusted producer | Reject/monitor, prevent data propagation |
| Duplicate | Same `eventId` already committed | Skip effect, ack success |
| Unrecognized event type | Consumer does not support type yet | Routing/version policy or DLT |

Example Spring Kafka configuration with `DefaultErrorHandler` and `DeadLetterPublishingRecoverer`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
class KafkaErrorHandlingConfig {
    @Bean
    DefaultErrorHandler errorHandler(
            KafkaTemplate<String, String> template) {

        var recoverer =
                new DeadLetterPublishingRecoverer(template);

        // Two retries after the initial processing attempt.
        var handler = new DefaultErrorHandler(
                recoverer, new FixedBackOff(200L, 2L));

        handler.addNotRetryableExceptions(
                InvalidEventException.class);

        return handler;
    }
}
~~~

With this configuration, the recoverer's default convention is typically the source topic suffixed with `.DLT` and the original partition (depending on Spring Kafka configuration). Tests must verify that the DLT topic exists, has sufficient partitions, and retains the payload/metadata needed for investigation. Do not rely on the DLT auto-creating if broker auto-creation is disabled.

### What Must Failure Tests Verify?

1. Send an invalid JSON record to the real topic.
2. The consumer receives it, and the parser throws a non-retryable classified exception.
3. The record appears in the DLT with the right topic/key/headers or per application policy.
4. `processed_events` and `order_projection` contain no success marker/row for the failed record.
5. The consumer can still process a subsequent valid record; it is not stuck forever on one offset.
6. If the consumer hits a transient error, test the bounded retry count; do not route transient events straight to DLT when policy allows retries.

**Warning:** DLT does not mean "business processing finished". It is quarantine for failed records. It requires monitoring, alerting, secure access control, and a replay process after fixing the bug. Never put full sensitive payloads into logs or public queues.

## 15. Setting Up Kafka and PostgreSQL Testcontainers for Integration Tests

With Spring Boot `@ServiceConnection` (Spring Boot 3.1+) and compatible Testcontainers versions, two containers can run together:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest
class OrderMessagingIT {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Container
    static KafkaContainer kafka = new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));

    @DynamicPropertySource
    static void brokerProperties(
            DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                kafka::getBootstrapServers);
        registry.add("app.events.topic",
                () -> "order-events-it");
        registry.add("app.events.consumer-group",
                () -> "order-projection-it");
    }

    @Autowired OrderCreationService creationService;
    @Autowired OrderEventPublisher publisher;
    @Autowired org.springframework.jdbc.core.JdbcTemplate jdbc;

    // Illustrative tests in the following sections.
}
~~~

**Dependency limitation:** The `org.testcontainers.kafka.KafkaContainer` package and `apache/kafka-native` image require a Testcontainers version that supports them. Older versions use `org.testcontainers.containers.KafkaContainer` and their own compatible images; do not arbitrarily mix the two namespaces. The example needs Spring Kafka, Spring Boot Test, Testcontainers Kafka/PostgreSQL/JUnit, PostgreSQL driver, Jackson Java Time, and migration dependencies. When a project uses a different Spring Kafka version, check the matching `KafkaTemplate.send`/`NewTopic` signatures.

### Why Not Use EmbeddedKafka for Everything?

`@EmbeddedKafka` provides fast tests with an embedded Kafka broker and suits many scenarios. However, Kafka Testcontainers is closer to production in version and broker networking aspects, and pairs naturally with a PostgreSQL container. Whichever you choose, define the exact boundary you are testing. Do not use a shared external broker as the default CI fixture.

### Broker and DB Independence

Testcontainers starts the broker and DB; Spring Boot connects via dynamic properties. If multiple test classes share an application context cache, do not allow a container to stop while the cached context still holds Kafka consumer/client beans trying to connect. Across multiple classes, consider container lifetime/context isolation or an intentionally shared container environment.

## 16. Testing Producer → Broker with a Real `KafkaConsumer`

To test the producer, use an **observer consumer** in its own group so it does not compete for partitions with the business consumer.

Illustrative JUnit integration pattern:

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

@Test
void producerPublishesPayloadAndKey() throws Exception {
    String topic = "order-events-it";
    UUID orderId = UUID.randomUUID();
    OrderCreatedEvent event = new OrderCreatedEvent(
            UUID.randomUUID(), "order.created", 1,
            orderId, "tenant-a", "customer-42",
            new BigDecimal("149.90"), Instant.now());

    Properties props = new Properties();
    props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            kafka.getBootstrapServers());
    props.put(ConsumerConfig.GROUP_ID_CONFIG,
            "observer-" + UUID.randomUUID());
    props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
    props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);
    props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class);

    try (KafkaConsumer<String, String> observer =
                 new KafkaConsumer<>(props)) {
        observer.subscribe(List.of(topic));

        // Join group and wait for assignment via bounded poll before sending.
        long readyUntil = System.nanoTime()
                + Duration.ofSeconds(10).toNanos();
        while (observer.assignment().isEmpty()
                && System.nanoTime() < readyUntil) {
            observer.poll(Duration.ofMillis(200));
        }
        assertThat(observer.assignment()).isNotEmpty();

        publisher.publish(topic, event).get(10, TimeUnit.SECONDS);

        boolean found = false;
        long deadline = System.nanoTime()
                + Duration.ofSeconds(10).toNanos();
        while (!found && System.nanoTime() < deadline) {
            var records = observer.poll(Duration.ofMillis(200));
            for (var record : records) {
                if (!record.key().equals(orderId.toString())) {
                    continue;
                }
                OrderCreatedEvent actual = mapper.readValue(
                        record.value(), OrderCreatedEvent.class);
                if (event.eventId().equals(actual.eventId())) {
                    assertThat(actual.schemaVersion()).isEqualTo(1);
                    assertThat(actual.totalAmount())
                            .isEqualByComparingTo("149.90");
                    assertThat(actual.tenantId())
                            .isEqualTo("tenant-a");
                    found = true;
                }
            }
        }
        assertThat(found).isTrue();
    }
}
~~~

This is an illustrative test method placed inside a test class with `publisher`, `kafka`, and `mapper` injected/configured, along with AssertJ, `BigDecimal`, and `Instant` imports. `KafkaConsumer` is not thread-safe; use it only on this test thread.

The test proves that the producer/serializer sends the record to real Kafka and the observer reads it with the **right key and payload**. It does not yet prove the business consumer wrote to the database; that requires a separate test.

### Why Wait for Assignment?

Calling `subscribe` only registers intent; the consumer may not join the group or receive partition assignments until the first `poll`. If you publish before joining and `auto.offset.reset` or an existing offset behaves differently than expected, the test can miss the event. Using a fresh group, isolated topic, and **bounded polling** gives the test an explicit deadline.

## 17. Testing Consumer → Database with a Real Record

In this test, Spring Boot starts `OrderEventsListener` and subscribes it to the Kafka container topic. The test sends an event via `KafkaTemplate` and waits for the projection to appear.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

@Test
void consumerWritesProjectionAfterRealDelivery() throws Exception {
    UUID orderId = UUID.randomUUID();
    UUID eventId = UUID.randomUUID();

    OrderCreatedEvent event = new OrderCreatedEvent(
            eventId, "order.created", 1,
            orderId, "tenant-a", "customer-42",
            new BigDecimal("149.90"), Instant.now());

    publisher.publish("order-events-it", event)
            .get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> {
                Integer rows = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM order_projection
                    WHERE consumer_name = ?
                      AND order_id = ?
                      AND tenant_id = ?
                    """,
                    Integer.class,
                    "order-projection-v1", orderId, "tenant-a");
                assertThat(rows).isEqualTo(1);

                Integer processed = jdbc.queryForObject("""
                    SELECT COUNT(*)
                    FROM processed_events
                    WHERE consumer_name = ?
                      AND event_id = ?
                    """,
                    Integer.class,
                    "order-projection-v1", eventId);
                assertThat(processed).isEqualTo(1);
            });
}
~~~

To run this example, Awaitility and the imports must be included in the test class. If the project's Spring Boot starter test already provides Awaitility, use the current compatible version.

**Understand the assertion's limit:** The test proves the record reached the handler and the DB committed the projection/marker. It **does not yet** prove the consumer offset committed durably, or that replay after a crash is handled properly. Separate recovery/duplicate tests are required.

### Why Use Bounded Polling?

Broker delivery, consumer poll, DB transactions, and scheduling are asynchronous. Writing `Thread.sleep(1000)` and asserting will be flaky on slow CI and wasteful on fast machines. Use `await().atMost(...).untilAsserted(...)` so the test checks durable state up to a deadline, with concrete failure messages.

## 18. Testing Duplicate Delivery and Idempotent Effects

Send **two records with the same `eventId`** to real Kafka. The goal is not to prove the broker only holds one record; the goal is that the handler applies **only one business effect**.

~~~java
@Test
void repeatedEventIdDoesNotDuplicateProjection() throws Exception {
    OrderCreatedEvent event = new OrderCreatedEvent(
            UUID.randomUUID(), "order.created", 1,
            UUID.randomUUID(), "tenant-a", "customer-42",
            new BigDecimal("20.00"), Instant.now());

    publisher.publish("order-events-it", event)
            .get(10, TimeUnit.SECONDS);
    publisher.publish("order-events-it", event)
            .get(10, TimeUnit.SECONDS);

    await().atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> {
                Integer rows = jdbc.queryForObject("""
                    SELECT COUNT(*) FROM processed_events
                    WHERE consumer_name = ? AND event_id = ?
                    """, Integer.class,
                    "order-projection-v1", event.eventId());
                assertThat(rows).isEqualTo(1);
            });

    // Add observation of the second delivery or offset advancement past the event
    // if you need to prove the duplicate path ran, rather than only
    // observing state after the first delivery.
}
~~~

**Testing trap:** When `processed_events` counts 1 right after the first record, the test may finish **before the consumer receives the second record**. If you want to prove the duplicate branch ran, use a test-only listener probe/counter receiving both, controlled offset/lag observation, or a synchronization mechanism confirming the second delivery before concluding. Do not write a premature assertion and call it "tested replay".

### How Can Replay/Crash Recovery Be Tested?

- Create an event and wait for the projection to commit.
- Re-emit the **same `eventId`** from a fixture or reset/restart the consumer group in a controlled way.
- Wait for confirmation that the replay was observed by the consumer.
- Assert that the processed marker remains one and the projection reflects the effect only once.
- For balance-increment or inventory-decrement logic, tests must check the **final value**, not just row count; an `UPSERT` can accidentally mask duplication bugs in simple cases.

If a record is processed by multiple different consumer types, the deduplication key must include `consumer_name`, because each consumer may need to apply the same event once for its own function.

## 19. Testing Errors and DLT with a Real Kafka Broker

Send a malformed payload:

~~~text
{"eventId":"not-a-uuid","eventType":"order.created",
 "schemaVersion":1,"orderId":"missing"...}
~~~

With `OrderEventsListener`, Jackson fails to parse and the listener throws `InvalidEventException`. The `DefaultErrorHandler` from section 14 marks the error non-retryable and routes it to the DLT.

A reliable integration test should include a **DLT observer** with a separate group:

1. Subscribe to `order-events-it.DLT` and wait for assignment.
2. Publish an invalid record to `order-events-it`.
3. Poll the DLT until the matching fixture payload/record key appears.
4. Assert the DLT key, raw value, or headers per policy; do not assert exact stack trace text.
5. Assert that no successful projection or marker was written.
6. Publish a subsequent valid record and wait for its projection to appear, proving the consumer is not blocked indefinitely by the poison message.

If the handler configures backoff/retries, verify the **attempt count and maximum duration** without long sleeps. When DLT publishing fails, container policy may retry recovery; tests should include broker/DLT unavailability cases if system reliability requires them.

### DLT and Sensitive Information

Do not put raw payloads containing PII/secrets into metric labels or public APIs. DLTs need retention, access control, and a replay procedure. In CI, use benign fixtures, never production data.

## 20. Event Ordering, Keys, and Event Versions

Suppose an order lifecycle:

~~~json
{"eventId":"...","eventType":"order.created","orderId":"ORDER-1","version":1}
~~~

~~~json
{"eventId":"...","eventType":"order.paid","orderId":"ORDER-1","version":2}
~~~

If both events are sent with the same Kafka key `ORDER-1` and land in the same partition, Kafka preserves offset order. However, the consumer may experience retries, rebalances, or parallel application processing that leads to out-of-order side effects if not designed carefully.

Protective strategies:

- Use a monotonically increasing **aggregate version** and store the latest version in the projection; ignore older events or defer out-of-order arrivals.
- Use a stable per-aggregate key, not a random key per event when ordering is needed.
- Restrict concurrency/retries that invert order within the same partition.
- Define the meaning of replay/backfill: an older consumer version may encounter a newer event before an older one.
- Test events with the **same key** and versions 1 and 2; verify the final projection is version 2 and is not overwritten by a late event.

**Do not equate `eventId` with aggregate version.** Event ID serves uniqueness/deduplication; version serves ordering and detecting missing events. Timestamps are also unreliable for ordering if producers run across multiple nodes with clock skew.

## 21. Schema Evolution and Contracts Between Producer/Consumer

When a producer changes a payload, consumers may still be running an older version. Schema evolution must be tested as an **inter-service contract**.

| Event Change | Risk | Required Test |
| --- | --- | --- |
| Adding an optional field | Old consumer may fail due to strict unknown-field handling | Old consumer with new-version fixture |
| Removing/renaming a required field | Old consumer cannot deserialize | Schema compatibility test |
| Changing `totalAmount` from number to string | Type/precision change | Raw JSON and consumer DTO test |
| Adding an event type enum | Old listener might send to DLT | Routing/version policy |
| Changing `tenantId` semantics | Cross-tenant bug, wrong authorization | Multi-tenant fixture and consumer authorization |
| Changing Kafka key from `orderId` to `eventId` | Loss of per-order ordering | Assert record key/partition behavior |
| Changing `schemaVersion` | Consumer does not support version yet | DLT/rejection or compatibility path |
| Changing date/time structure | Wrong timezone/parsing | UTC/offset timestamp fixtures |
| Renaming topic | Producer/consumer no longer meet | End-to-end topic wiring test |

With JSON, define how Jackson handles unknown fields; do not treat tolerant or strict as an absolute rule. With Avro/Protobuf/JSON Schema + Schema Registry, test the concrete compatibility mode and schema ID/version rather than guessing from simple JSON.

### Consumer-Driven Contracts

One safeguard is keeping **canonical fixtures** of past emitted events and upcoming versions:

- Producer tests serialize new events against the published schema.
- Old consumer versions are tested against new payloads when forward compatibility is required.
- New consumer versions read old events still in retention/DLT during replay.
- Malformed schema/version payloads are handled cleanly.
- Tests cover missing fields, explicit nulls, defaults, unknowns, and numeric boundaries when relevant to the contract.

Do not distribute internal Java classes as a contract if services have independent deployment lifecycles.

## 22. Error Handling Is Not Just Retry and Ignore

A consumer may call additional databases, HTTP APIs, or another broker. Error policies must distinguish failure points:

~~~mermaid
flowchart TD
    A["Receive Kafka record"] --> B{"Deserialize/validate?"}
    B -->|No| C["Non-retryable → DLT"]
    B -->|Yes| D["Open DB transaction"]
    D --> E{"eventId already processed?"}
    E -->|Yes| F["No state change, ACK"]
    E -->|No| G["Apply business effect"]
    G --> H{"DB commit?"}
    H -->|Yes| I["ACK/commit offset"]
    H -->|Transient error| J["Rollback, bounded retry"]
    H -->|Permanent error| C
~~~

**Two opposing risks:**

- Acking too early causes **lost effects** if the DB has not committed and the process crashes.
- Acking too late without deduplication causes **duplicate effects** if the DB commits and the process crashes before ack.

Tests must verify state across both windows. DLT can handle permanent errors, but if the handler writes the `processed_events` marker **before** detecting the error and the marker still commits, replay after fixing the bug may be wrongly skipped; all mutations and markers must be atomic.

### Calling External HTTP from a Consumer

If a consumer calls a payment/notification service:

1. A DB transaction does not automatically roll back an HTTP request already processed externally.
2. A timeout does not prove the upstream service did not process the request.
3. Retrying after a timeout may trigger the action twice.
4. Use an idempotency key such as `eventId` with the external API if supported.
5. Test with controlled WireMock/MockWebServer to verify the request key, call count, 503/timeout errors, and retry policy.
6. When exactly-once cannot be guaranteed, implement reconciliation/compensation and observe real state.

Consumer integration tests must never call production Internet endpoints just to test timeouts.

## 23. Transactions and Offsets: Check on the Right Connection/Thread

In Spring TestContext, a `@Transactional` annotation on a test method usually creates a transaction on the test thread. `@KafkaListener` runs on a **container thread**, using a separate transaction/connection. Therefore:

- Rows seeded in an **uncommitted** test transaction may not be visible to the consumer.
- Rolling back at the end of a test **does not roll back** rows committed by the consumer.
- Querying via a repository inside a long test transaction may see a stale snapshot, leading to false assertions or timeouts.
- `@TransactionalEventListener(AFTER_COMMIT)` may not fire if the producer service inside a test transaction rolls back.
- Broker records sent from a test **do not** automatically roll back with the test's JDBC transaction.

An anti-pattern:

~~~java
@Test
@Transactional
void fragileMessagingTest() {
    repository.save(new SomeFixture(...)); // uncommitted
    publisher.publish(...);                // different consumer thread
    // Consumer may not see this fixture row.
}
~~~

Better design:

1. Create fixtures and **commit before publishing** if the consumer needs to read them.
2. Avoid wrapping eventual-consistency assertions in a test-managed transaction when isolation/snapshots hide new data.
3. Let the consumer manage its own DB transaction and ack only after the handler succeeds per policy.
4. Clean up committed data in a new transaction when the test finishes.
5. If testing producer after-commit/outbox behavior, use `TestTransaction.flagForCommit()/end()` or a real HTTP/service commit flow rather than expecting events under default rollback.

**Remember:** `entityManager.flush()` is not equal to `commit()`. Another consumer will not necessarily see flushed-but-uncommitted data.

## 24. CI Isolation and Determinism of Integration Tests

Messaging tests have many sources of nondeterminism: broker scheduling, group rebalances, topic retention, consumer offsets, context caching, network delays, and DB cleanup. Test organization must be intentional.

| Issue | Stable Design |
| --- | --- |
| Tests sharing topic and group | Use per-suite/test topics/groups or appropriate parallel locks |
| Consumer has not been assigned partitions | Wait for assignment/readiness with a deadline before publishing when timing matters |
| Test finishes before consumer processes | Bounded polling on **durable side effects**, no fixed sleep |
| Stale events remaining in topic | Use unique correlation/eventId, fresh topic/group, filter for exact fixture |
| DB rows from other tests | UUID/tenant namespace, clean up exact IDs, isolated schema/container |
| Stale records in DLT | Separate DLT observer group, filter by eventId/key, do not assert total topic record count |
| Background outbox relay running in tests | Explicit toggle/trigger to isolate each boundary |
| Parallel consumer count changes | Do not assert cross-partition ordering or non-contract call counts |
| Context cache holds old Kafka listener | Manage container/topic/lifecycle consistently with Spring TestContext |
| Retries/backoff needed | Configure small but finite test timeouts/backoff |
| Test fails mid-run | Clean up in `@AfterEach`/finally with a separate transaction; never delete others' data |
| Container fails to start | CI must support container runtime and emit diagnostic logs/mapping config |

**Do not use `Thread.sleep(5000)` as the primary synchronization mechanism.** It is slow when the system is fast and flaky when CI is busy. Use Awaitility or polling with a deadline and concrete assertions.

### Observe Directly Instead of Guessing

- Producer tests: inspect the real Kafka record (topic, key, payload, headers) in an observer group.
- Consumer tests: inspect the DB/outbox/external fake after the handler finishes.
- Retry tests: inspect attempt count, DLT, or ack rather than only asserting final database state.
- Ordering tests: inspect version/state per aggregate rather than relying on map/list iteration order.
- Throughput tests: measure on representative workloads; do not turn correctness tests into uncontrolled benchmarks.

## 25. Required Test Matrix

| Scenario | Producer/Broker Expectation | Consumer/DB Expectation |
| --- | --- | --- |
| Valid order creation | Outbox row committed; message published to right topic/key | Projection appears with right amount and tenant |
| Order transaction rollback | No committed outbox row | No projection or success event appears |
| Broker unavailable | Outbox stays pending for retry | Do not conclude business failed just from temporary missing event |
| Relay crashes after broker ack | Possible duplicate record | Deduplicates `eventId`, no duplicate effect |
| Consumer crashes after DB commit | Record may replay because offset uncommitted | Projection is not updated twice |
| Invalid event JSON | Record in topic/DLT per policy | No success marker or projection |
| Unsupported version | Error/DLT or compatibility handling | Wrong schema is not applied |
| Duplicate `eventId` | Possible two Kafka records | One processed marker and one effect |
| Same order, two versions | Consistent key, partition order | Final version reflects latest event |
| Different orders, different partitions | No global order assumed | Each order independent |
| Consumer DB temporarily disconnected | Bounded retry/backoff | No half-committed processed marker |
| HTTP dependency timeout | Retry/idempotency per contract | No double charge/erroneous success call |
| Invalid tenant | Reject/quarantine per policy | No projection written to another tenant |
| DLT publish failure | Recovery/retry/alert per policy | Event is not silently dropped |
| New schema adds optional field | Producer sends published version | Old consumer handles per compatibility |
| Second suite run | No interference from old offsets/messages | Stable result; cleanup does not affect other suites |

Cases can be split across layers; an expensive full journey is not needed for every variation. However, major risks—duplicates, crash windows, poison messages, transactions, and ordering—must have integration evidence in at least one appropriate place.

## 26. Strategy for Separating Test Groups

To keep CI fast and diagnosable:

### Group A — Event Contract

- Test serializer/deserializer with JSON fixtures.
- Check event ID, version, numeric precision, and missing/null/unknown fields.
- Check event key and header mapping via producer adapter unit tests or small broker tests.

### Group B — Producer + Broker

- Kafka Testcontainers and a real observer consumer.
- Verify topic, key, payload, headers, and send result.
- Configure acks/idempotence/timeout per test policy.

### Group C — Consumer + Database

- Kafka Testcontainers + PostgreSQL Testcontainers.
- Listener, deserialization, deduplication, transaction, retry, and DLT.
- DB assertions with bounded polling; do not mock the business repository.

### Group D — Application Flow

- HTTP/API/service → order + outbox → relay → Kafka → consumer → projection.
- Verify commit, post-commit events, and business outcomes.
- Add timeouts/outages and side-effect cleanup if required by architecture.

### Group E — Compatibility and Performance

- Producer/consumer version fixtures.
- Ordering by key/partition, batch size, lag/concurrency.
- Separate load/benchmark tests from most correctness tests if costly.

Groups A/B can run frequently on PRs, Groups C/D in integration pipelines with container runtimes, and Group E on an appropriate schedule/configuration. This is test organization, not a reduction in required security/data contracts.

## 27. Hands-On Exercise

**Scenario:** When creating an order, Order Service writes `orders` and `outbox_events` in PostgreSQL. A relay reads the outbox and publishes `OrderCreatedEvent` to a Kafka topic. The consumer receives the event, builds `order_projection`, and stores a `processed_events` marker.

Implement the following:

1. Write PostgreSQL migrations for the four tables in section 8.
2. Define `OrderCreatedEvent` per the contract in section 3, using a unique `eventId`, stable `orderId`, `schemaVersion=1`, `tenantId`, and `totalAmount` as `BigDecimal`.
3. Write a service creating order + outbox atomically inside `@Transactional`; verify rollback when a SQL constraint fails.
4. Implement a publisher with Kafka key = `orderId`, verified by a real observer `KafkaConsumer`.
5. Write a relay with a policy that marks published after broker ack and can re-send after a crash.
6. Implement `@KafkaListener` with validation, DB transaction, `processed_events` deduplication, and projection update.
7. Write a Kafka + PostgreSQL Testcontainers integration test for the consumer happy path, asserting the projection via Awaitility with a deadline.
8. Publish two records with the same `eventId`; confirm both are observed by the consumer and the DB has only one effect.
9. Publish malformed JSON; verify the message reaches `.DLT`, no marker/projection is created, and the listener continues processing valid events.
10. Create two events for the same order with versions 1 and 2; verify ordering/key and final projection version per design.
11. Simulate a broker outage or relay retry; after recovery, pending events are delivered without loss, though possibly duplicated.
12. Add tests for old/new schema versions, missing/unknown fields, and invalid tenant cases.
13. If an HTTP API/external service exists, test the full flow via MockMvc or real HTTP and post-commit side effects.
14. Run the suite twice with separate fixtures/topics/groups to prove independence from test order and stale offsets.

**Completion criteria:** The test suite clearly distinguishes *producer called*, *broker received*, *consumer processed*, *DB committed*, and *offset confirmed*. On duplicate records, data is not applied twice; on errors, retry/DLT follows policy with no false success effects.

## 28. Pre-Review Checklist

| Question | Expected Evidence |
| --- | --- |
| Are producer–broker–consumer–DB boundaries clearly drawn? | Diagram and tests mapped to each boundary |
| Does the event contract include ID/version/key/tenant/time? | Versioned fixtures and serializer assertions |
| Do producer tests use a real broker? | Kafka Testcontainers + consumer observer |
| Are key/partition/ordering tested when business rules require them? | Same-aggregate events, correct ordering |
| Is broker ack distinguished from business completion? | Send future and consumer side-effect assertions |
| Are order and outbox atomic in a DB transaction? | Commit/rollback tests on PostgreSQL |
| Does the relay handle crashes after broker ack? | Duplicate/re-publish test |
| Does the consumer perform idempotent processing? | Unique processed marker + same-event replay |
| Are marker and business effect in the same transaction? | Failure rollback test |
| Does ack/offset happen after successful processing? | Config/tests for redelivery and crash recovery |
| Is there a retry policy for transient errors? | Bounded attempts/backoff |
| Are poison messages routed to DLT/quarantine? | DLT observer + no business side effect |
| Is schema evolution tested? | Old/new version fixtures, compatibility policy |
| Are event tenant/authorization checks tested? | Cross-tenant/invalid metadata test |
| Do HTTP dependencies from consumers have idempotency? | WireMock verifying key/retries |
| Do tests avoid thread/test-transaction traps? | Committed fixtures, independent listener transaction |
| Are bounded waits and unique IDs used? | Awaitility + UUID/correlation ID |
| Are shared competing topics/groups avoided? | Test namespace/container isolation |
| Are DB, outbox, DLT, and side effects cleaned up? | No impact on data outside the fixture |
| Are limitations of mocks/embedded brokers understood? | No production claims without supporting evidence |

**Key Takeaway:** Messaging integration testing does not just ask "was `send()` called?"—it must ask **which boundaries the record crossed, when it was committed/acked, and what happens if the next step fails**. A resilient system requires a recoverable publisher, a real broker/test environment, and an idempotent consumer, paired with assertions on committed data and final business effects.
