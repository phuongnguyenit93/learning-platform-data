# Waiting for Messages to Be Processed and Observing Side Effects

> **Chapter:** Messaging and Events  
> **Module Scope:** `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` — learn to design integration tests to verify real interactions across API, service, database, messaging, and external dependencies. This lesson practices with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build stable test suites in CI.

## 1. Learning Objectives

After this lesson, learners can distinguish producer send, broker acknowledgement, consumer delivery, handler completion, database commit, and business side effects; choose the right wait condition; use JUnit, Spring TestContext, Kafka Testcontainers, and Awaitility; observe side effects by event ID; design idempotent consumers; test retry/DLT/business rejection; and isolate fixtures for CI.

## 2. Problem: Producer Send Succeeds While Consumer Is Still Processing

Order Service writes the order and outbox in PostgreSQL. The publisher sends `OrderCreated` to Kafka. The consumer receives the event and updates the downstream projection. A completed producer future only proves broker acknowledgement per configuration; the consumer may not have polled, deserialized, or committed to the DB yet.

~~~mermaid
sequenceDiagram
    participant T as JUnit
    participant P as Producer
    participant K as Kafka
    participant C as Consumer
    participant DB as PostgreSQL
    T->>P: send event E
    P->>K: publish E
    K-->>P: broker acknowledgement
    P-->>T: send future complete
    Note over T,C: Consumer may not have polled yet
    K->>C: deliver E
    C->>C: deserialize + validate
    C->>DB: BEGIN / apply effect / COMMIT
    C-->>K: offset commit per policy
    Note over T,DB: Test awaits committed side effect
~~~

"Finished processing" must be defined by the goal: broker receipt, consumer receipt, handler completion, DB side-effect commit, offset commit, or entire workflow completion. Each milestone has a different oracle.

## 3. Different Milestones of a Message

| Milestone | Appropriate Evidence | Not Yet Proven |
|---|---|---|
| Event created | Unit assertion/payload validation | Record left the process |
| Producer send | Send future/callback | Broker received it |
| Broker ack | `SendResult` + topic/partition/offset | Consumer polled it |
| Consumer delivery | Listener/consumer probe by event ID | Handler committed |
| Deserialize/validate | Typed event/schema validation | Business rules accept it |
| Handler completion | Listener terminal/ack path | DB commit if transaction boundary differs |
| DB commit | Independent SQL query by event ID | Kafka offset commit |
| Offset commit | Consumer group offset/Ack metrics | All non-DB side effects finished |
| Workflow terminal | Business projection/status by correlation | No further retries if contract is silent |

Producer acknowledgement is not consumer completion. Consumer delivery is not yet business success either: the handler may reject for business reasons, retry, roll back, or commit the DB and then receive redelivery because the offset has not committed. Under a JDBC transaction independent of Kafka offsets, the window where DB commits before offset commits is why idempotency is required.

## 4. Choosing an Oracle: What to Wait For Before Calling It "Processed"?

| Conclusion | Oracle |
|---|---|
| Broker received event | Producer acknowledgement + metadata |
| Consumer received event | Consumer-side trace/probe by event ID |
| Projection updated | SQL query by event ID |
| Business rejection for right reason | Terminal outcome `REJECTED` + reason code |
| Duplicate creates no duplicate effect | Dedup marker + final side-effect count |
| Offset committed | Consumer group offset |
| Event routed to DLT | DLT record with key/headers/reason |

Not every test needs every oracle. Choose the smallest observation point that causes a broken implementation to FAIL. "Absence of projection" does not prove business rejection: the consumer may not have received the event yet or may be retrying. Counting the whole table is also insufficient under parallel tests.

## 5. Waiting on a Condition with a Timeout, Not Fixed Sleep

Fixed sleep wastes time when the consumer is fast and still FAILS when CI is busy. Use Awaitility to poll a condition:

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow row = probe.findByEventId(eventId)
            .orElseThrow();
        assertThat(row.status()).isEqualTo("CREATED");
    });
~~~

Polling must query an independent data source, by a unique event ID, with a finite timeout. Do not swallow DB errors and return `true`. If multiple side effects are needed, await a workflow terminal state or an aggregate query. Negative assertions must have a completion marker; "wait two seconds and see no row" does not prove the consumer rejected the event.

## 6. Event Contract and Identifiers

An `OrderCreatedV1` may carry `eventId`, `eventType`, `eventVersion`, `orderId`, `requestKey`, `sku`, `quantity`, and `occurredAt`. Each identifier has a distinct purpose:

- `eventId`: identifies a single logical event, kept stable across publish retries/redeliveries.
- `orderId`: identifies the aggregate; one order can emit multiple events.
- `requestKey`: tracks the business request.
- `eventVersion`: schema/contract version.
- Kafka key: controls partitioning/ordering, typically by aggregate ID.

Consumers must not generate a new event ID on each delivery. Projections/ledgers should record the source event ID to query side effects and place a unique constraint preventing an event from being applied twice. Never use `orderId` as a dedup key if an order can emit `OrderCreated`, `OrderPaid`, and `OrderCancelled`.

## 7. Idempotent Consumer: Handling Duplicates Without Duplicate Side Effects

Store the dedup marker and DB side effect inside the **same transaction**. If the side effect fails, the marker rolls back; if the transaction commits, duplicate deliveries become no-ops. External side effects outside the DB need their own outbox/idempotency/compensation. Kafka exactly-once within Kafka boundaries does not automatically turn PostgreSQL and an HTTP payment provider into a shared ACID transaction.

## 8. JUnit, Spring TestContext, and Kafka Testcontainers

The hands-on setup builds a consumer integration test across a **real Kafka broker** and real PostgreSQL. The producer sends an event to the topic, a Spring Kafka listener processes it, and the handler commits the dedup marker and projection; the test uses Awaitility to wait for the projection to appear by `eventId`.

### 8.1. Illustrative Dependencies

With Gradle Groovy DSL and the Spring Boot BOM:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter'
    implementation 'org.springframework.kafka:spring-kafka'
    implementation 'org.springframework.boot:spring-boot-starter-jdbc'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:kafka'
    testImplementation 'org.testcontainers:postgresql'
    testImplementation 'org.awaitility:awaitility'
    testRuntimeOnly 'org.postgresql:postgresql'
}
~~~

Dependency versions must be managed consistently with the Spring Boot and Testcontainers BOMs. The example uses JUnit Jupiter, Spring Kafka, PostgreSQL JDBC, Kafka Testcontainers, and Awaitility; do not mix major versions arbitrarily.

### 8.2. Kafka Container and Dynamic Bootstrap Servers

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@TestConfiguration(proxyBeanMethods = false)
class KafkaITConfig {
    @Bean
    @ServiceConnection
    KafkaContainer kafka() {
        return new KafkaContainer(
            DockerImageName.parse("apache/kafka-native:3.8.0"));
    }
}
~~~

The example uses `org.testcontainers.kafka.KafkaContainer` and an Apache Kafka image; compatible classes/APIs and images depend on the Testcontainers version. Spring Boot supports service connections for Kafka in matching versions with `spring-boot-testcontainers`. If your project version does not recognize the container, supply `spring.kafka.bootstrap-servers` via `@DynamicPropertySource` using `kafka.getBootstrapServers()` and manage container lifecycle properly.

Do not hardcode `localhost:9092`: Testcontainers maps ports dynamically and broker listeners may differ. Use the bootstrap servers provided by the container.

### 8.3. PostgreSQL Container and Migrations

~~~java
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.containers.PostgreSQLContainer;

@TestConfiguration(proxyBeanMethods = false)
class ProjectionDbITConfig {
    @Bean
    @ServiceConnection
    PostgreSQLContainer<?> postgres() {
        return new PostgreSQLContainer<>("postgres:16-alpine");
    }
}
~~~

Connection details must point to the exact `DataSource` used by the consumer handler. Migrations must create `processed_events` and `order_projection` before the test publishes. A started container does not prove migrations ran; verify with a smoke query through the application's `JdbcTemplate`.

### 8.4. Topic and Listener

~~~java
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.annotation.EnableKafka;
import org.springframework.kafka.config.TopicBuilder;

@Configuration
@EnableKafka
class OrderEventsKafkaConfiguration {
    @Bean
    NewTopic orderCreatedTopic() {
        return TopicBuilder.name("it-order-created")
            .partitions(1)
            .replicas(1)
            .build();
    }
}
~~~

~~~java
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderCreatedListener {
    private final OrderCreatedHandler handler;
    OrderCreatedListener(OrderCreatedHandler handler) {
        this.handler = handler;
    }
    @KafkaListener(
        topics = "it-order-created",
        groupId = "it-order-projection-v1")
    public void onMessage(OrderCreatedV1 event) {
        handler.apply(event);
    }
}
~~~

`handler.apply()` is invoked via a Spring bean proxy, so the JDBC transaction in `OrderCreatedHandler` takes effect. The listener only returns after the service transaction method finishes; with a `@Transactional` proxy, commit/rollback completes before the proxy call returns. The Kafka container then applies acknowledgement/offset commit according to `AckMode` and error handler. These are two distinct resources and two distinct commit milestones.

Spring Kafka needs a serializer/deserializer matching `OrderCreatedV1`. You can use `JsonSerializer`/`JsonDeserializer` with safely configured trusted packages/target type. Never let tests use a permissive JSON deserializer while production uses a different schema registry/Avro/Protobuf setup.

## 9. Publishing and Waiting for Side Effects with Awaitility

### 9.1. Producer Acknowledgement

~~~java
import java.util.concurrent.TimeUnit;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderEventPublisher {
    private final KafkaTemplate<String, OrderCreatedV1> kafka;
    OrderEventPublisher(KafkaTemplate<String, OrderCreatedV1> kafka) {
        this.kafka = kafka;
    }
    public void publish(OrderCreatedV1 event) throws Exception {
        // Wait for broker ack, not consumer completion.
        kafka.send("it-order-created",
                event.orderId().toString(), event)
            .get(5, TimeUnit.SECONDS);
    }
}
~~~

Keying by `orderId` lets events for the same aggregate land in the same partition. `send().get()` here is only producer acknowledgement. The subsequent test must await the projection.

### 9.2. Repository Probe Reading from PostgreSQL

~~~java
import java.util.Optional;
import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

record ProjectionRow(
    UUID orderId, UUID lastEventId, String sku,
    int quantity, String status) {}

@Repository
class ProjectionProbe {
    private final JdbcTemplate jdbc;
    ProjectionProbe(JdbcTemplate jdbc) { this.jdbc = jdbc; }
    Optional<ProjectionRow> findByEventId(UUID eventId) {
        return jdbc.query(
            "select order_id, last_event_id, sku, quantity, status " +
            "from order_projection where last_event_id = ?",
            rs -> rs.next()
                ? Optional.of(new ProjectionRow(
                    rs.getObject("order_id", UUID.class),
                    rs.getObject("last_event_id", UUID.class),
                    rs.getString("sku"), rs.getInt("quantity"),
                    rs.getString("status")))
                : Optional.empty(),
            eventId);
    }

    long processedEventCount(UUID eventId) {
        Long count = jdbc.queryForObject(
            "select count(*) from processed_events where event_id = ?",
            Long.class, eventId);
        return count == null ? 0L : count;
    }
}
~~~

Query via `JdbcTemplate` with connections taken from the pool after the handler transaction. Do not put `@Transactional` on the test class/method when your goal is observing the consumer's commit. Do not query from a persistence context caching old entities to conclude the consumer has not updated.

### 9.3. Integration Test: Producer → Broker → Listener → PostgreSQL

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;
import java.time.Duration;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;

@SpringBootTest
@Import({KafkaITConfig.class, ProjectionDbITConfig.class,
         OrderEventsKafkaConfiguration.class})
class OrderConsumerSideEffectIT {
    @Autowired OrderEventPublisher publisher;
    @Autowired ProjectionProbe probe;
    @Autowired org.springframework.jdbc.core.JdbcTemplate jdbc;

    private UUID eventId;
    private UUID orderId;

    @org.junit.jupiter.api.AfterEach
    void cleanupOwnedRows() {
        if (eventId == null) return;
        jdbc.update(
            "delete from order_projection where last_event_id = ?",
            eventId);
        jdbc.update(
            "delete from processed_events where event_id = ?",
            eventId);
    }

    @Test
    void waitsUntilConsumerCommitsProjection() throws Exception {
        eventId = UUID.randomUUID();
        orderId = UUID.randomUUID();
        String sku = "it-sku-" + UUID.randomUUID();
        OrderCreatedV1 event = new OrderCreatedV1(
            eventId, "OrderCreated", 1, orderId,
            "it-request-" + UUID.randomUUID(),
            sku, 2, Instant.now());

        assertThat(probe.findByEventId(eventId)).isEmpty();
        publisher.publish(event); // Broker acknowledgement.

        await()
            .alias("projection committed for eventId=" + eventId)
            .atMost(Duration.ofSeconds(15))
            .pollInterval(Duration.ofMillis(100))
            .untilAsserted(() -> {
                ProjectionRow row = probe.findByEventId(eventId)
                    .orElseThrow();
                assertThat(row.orderId()).isEqualTo(orderId);
                assertThat(row.lastEventId()).isEqualTo(eventId);
                assertThat(row.sku()).isEqualTo(sku);
                assertThat(row.quantity()).isEqualTo(2);
                assertThat(row.status()).isEqualTo("CREATED");
            });
    }
}
~~~

This is an integration test skeleton: you need to declare the `OrderCreatedV1` record, configure Kafka producer/consumer JSON serde, Spring component scanning, schema migrations, and container beans. Dedicated event ID and SKU let you query the exact scenario data.

**Evidence:** The broker acknowledged the record, and afterward the consumer created the right projection in PostgreSQL. The test does not yet assert that the Kafka offset committed; if offsets are in scope, observe consumer group offset/ack paths separately.

### 9.4. Why Is `untilAsserted` Better Than Boolean Polling?

`untilAsserted` lets you verify the full row, status, and marker on every poll. If the projection exists with the wrong `orderId`, `quantity`, or `status`, assertions keep failing; the test only PASSES when **every invariant** holds.

~~~java
await()
    .until(() -> true); // Wrong: checks neither message nor side effect.
~~~

Do not swallow DB errors and return `true`; when the database goes down, the test would produce a false PASS. If the probe throws an unexpected connection/SQL error, let the test fail with proper diagnostics.
## 10. Observing Business Rejections and Terminal States

Not every event produces a `CREATED` projection. A consumer may receive a valid event that business rules reject. Merely waiting for "no row" cannot distinguish between consumer rejected, consumer has not received yet, consumer is retrying, deserialization failed, or the probe used the wrong key.

### 10.1. Recording Structured Processing Outcomes

~~~sql
create table event_outcomes (
    event_id uuid primary key,
    event_type varchar(100) not null,
    outcome varchar(40) not null,
    reason_code varchar(100),
    completed_at timestamptz not null default now()
);
~~~

Terminal outcomes may be `APPLIED`, `REJECTED`, or `QUARANTINED` per contract. `RETRYING`/`PENDING` are incomplete states. Do not use free-form messages as the primary reason under test.

### 10.2. Consumer Processing Valid Events with Business Rejection

~~~java
@Transactional
public void handle(InventoryReservedEvent event) {
    int claimed = claimEvent(event.eventId(), event.eventType());
    if (claimed == 0) return;
    if (event.quantity() > availableQuantity(event.sku())) {
        recordOutcome(event.eventId(), "REJECTED", "OUT_OF_STOCK");
        return;
    }
    applyReservation(event);
    recordOutcome(event.eventId(), "APPLIED", null);
}
~~~

This is illustrative pseudocode; `claimEvent`, `availableQuantity`, `applyReservation`, and `recordOutcome` must share the transaction/resource to ensure atomicity of marker + business outcome. If `OUT_OF_STOCK` is a valid business decision, the listener can finish and ack the event per policy while recording outcome `REJECTED`. If the handler throws an exception, the container may retry/DLT; that is a different error path.

### 10.3. Test Waiting for the Exact Terminal State

~~~java
await()
    .atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        EventOutcome outcome = outcomeProbe.find(eventId)
            .orElseThrow();
        assertThat(outcome.status()).isEqualTo("REJECTED");
        assertThat(outcome.reasonCode()).isEqualTo("OUT_OF_STOCK");
    });
assertThat(paymentProbe.countFor(eventId)).isZero();
~~~

This is a stronger oracle than "payment row does not exist": it proves the event was processed by the consumer to a **business rejection terminal state**, and created no unintended payment. If event outcomes are stored in a different transaction from side effects, specify atomicity/retry semantics for both.

### 10.4. Negative Assertions Need a Completion Boundary

Asserting `payment count = 0` immediately after producer ack does not prove the consumer rejected it; the consumer may not have polled yet. To verify no payment occurred due to a business rejection:

1. Await the `REJECTED` outcome for that `eventId`.
2. Verify the exact reason code.
3. Once the terminal state is committed, query payments/projections and confirm zero side effects.

Never use "wait 2 seconds and see no row" as absolute proof that the consumer will never create a row. In asynchronous workflows, you need a terminal state, a published deadline/horizon, or a barrier indicating the handler completed.
## 11. Duplicate Delivery and Idempotency

### 11.1. Dedup and Side-Effect Schema

~~~sql
create table processed_events (
    event_id uuid primary key,
    event_type varchar(100) not null,
    processed_at timestamptz not null default now()
);

create table order_projection (
    order_id uuid primary key,
    last_event_id uuid not null,
    sku varchar(120) not null,
    quantity integer not null,
    status varchar(40) not null
);
~~~

This schema illustrates only one `OrderCreated` event per aggregate. If an order has multiple events updating the projection, design an appropriate history/version/sequence key; do not force `order_id` unique if the domain allows multiple side effects.

### 11.2. Marker and Side Effect in the Same Transaction

~~~java
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderCreatedHandler {
    private final JdbcTemplate jdbc;
    OrderCreatedHandler(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void apply(OrderCreatedV1 event) {
        int inserted = jdbc.update(
            "insert into processed_events(event_id, event_type) " +
            "values (?, ?) on conflict (event_id) do nothing",
            event.eventId(), event.eventType());
        if (inserted == 0) return;

        jdbc.update(
            "insert into order_projection(" +
            "order_id, last_event_id, sku, quantity, status) " +
            "values (?, ?, ?, ?, ?)",
            event.orderId(), event.eventId(),
            event.sku(), event.quantity(), "CREATED");
    }
}
~~~

`ON CONFLICT DO NOTHING` is PostgreSQL syntax. Because marker and projection share one transaction:

- If projection insert fails, the transaction rolls back the marker; redelivery can reprocess.
- If the transaction commits, both marker and projection exist.
- If the same event is redelivered after commit, `inserted == 0`, so the handler creates no duplicate projection.

**Important:** the example assumes all handler side effects reside in the same PostgreSQL transaction. If the handler also sends an email, calls a payment API, or publishes directly to Kafka, DB rollback does not undo external side effects. Use outbox/command idempotency/compensation per contract.

### 11.3. Test Sending the Same Event ID Twice

~~~java
@Test
void duplicateDeliveryDoesNotDuplicateBusinessEffect() throws Exception {
    OrderCreatedV1 event = new OrderCreatedV1(
        UUID.randomUUID(), "OrderCreated", 1,
        UUID.randomUUID(), "it-request-" + UUID.randomUUID(),
        "it-sku-" + UUID.randomUUID(), 2, Instant.now());
    publisher.publish(event);
    publisher.publish(event); // Same eventId, same payload.

    await()
        .atMost(Duration.ofSeconds(15))
        .untilAsserted(() -> {
            assertThat(probe.processedEventCount(event.eventId()))
                .isEqualTo(1);
            assertThat(probe.findByEventId(event.eventId()))
                .isPresent();
        });
}
~~~

Both records sent must carry the same event ID and same semantic payload; creating two different event IDs is not duplicate delivery. The probe verifies exactly one marker and that the projection for the event exists.

### 11.4. Two Common Wrong Write Orders

**Marker commits first, side effect fails afterward:**

~~~text
INSERT processed_events; COMMIT
INSERT projection; FAIL
Redelivery -> marker exists -> skip
Result: event marked processed, yet side effect is lost.
~~~

**Side effect commits first, marker fails afterward:**

~~~text
INSERT projection; COMMIT
INSERT processed_events; FAIL
Redelivery -> projection inserted again
Result: duplicate side effect.
~~~

Putting the dedup marker and DB side effect inside the **same transaction** eliminates both half-finished states for that database.

### 11.5. Duplicate Delivery Does Not Always Mean Producer Sent Two Records

A record can be redelivered by the broker due to an uncommitted offset, rebalance, or consumer crash. Sending the same event twice actively tests the handler's idempotency; it does not fully simulate every Kafka offset-commit failure window. To test a crash after DB commit but before offset commit, use controlled container/listener lifecycles or fault injection at that exact point.

### 11.6. Exactly-Once Requires Scoped Claims

Kafka transactions/EOS can support exactly-once processing within appropriate Kafka boundaries. They **do not automatically turn PostgreSQL and an HTTP payment provider into one shared ACID transaction**. For side effects outside Kafka, idempotency and transaction design remain essential. In many systems, the practical model is **at-least-once delivery + idempotent effects**.
## 12. Transactional Outbox: Waiting for Publisher and Consumer at Two Boundaries

In Order Service, a reliable way to write orders and emit events is typically:

~~~mermaid
sequenceDiagram
    participant API as Order API
    participant DB as PostgreSQL
    participant PUB as Outbox Publisher
    participant K as Kafka
    participant CON as Consumer
    participant D as Downstream DB
    API->>DB: BEGIN
    API->>DB: INSERT orders
    API->>DB: INSERT outbox_events
    API->>DB: COMMIT
    PUB->>DB: SELECT unpublished outbox
    PUB->>K: Publish eventId E
    K-->>PUB: Broker ack
    PUB->>DB: Mark published / store offset metadata
    K->>CON: Deliver E
    CON->>D: Commit projection
~~~

The order and outbox row must commit in the **same PostgreSQL transaction**. If the publisher crashes after broker ack but before marking the outbox published, the publisher may resend the same event. Consumer idempotency handles duplicates; do not rely on the publisher guaranteeing it sends only once.

### 12.1. Transactional Outbox Oracles

| Scenario | Orders | Outbox | Broker | Consumer Projection |
|---|---:|---:|---|---|
| Order transaction rollback | 0 | 0 | No valid event to publish | 0 |
| Order commit | 1 | 1 | Not necessarily published immediately | Not necessarily processed yet |
| Publisher receives broker ack | 1 | Published per design | Broker received per ack policy | Not necessarily processed by consumer yet |
| Consumer commit | 1 | 1/published | Record delivered | Downstream side effect committed |
| Publisher sends duplicate | 1 | One logical outbox | Multiple physical deliveries possible | One business effect if consumer is idempotent |

### 12.2. Testing Order and Outbox Atomicity

An API–DB integration test should:

1. Call the API to create an order with a unique request key.
2. Query PostgreSQL outside the transaction boundary.
3. On success, verify one order and one outbox event with matching aggregate/request key.
4. On a SQL error after order insert but before commit, verify neither order nor outbox exists.
5. Clean up fixtures only after assertions.

Do not use a test that sends directly from a producer to Kafka as a substitute for testing the outbox; it bypasses the transaction between order and outbox. Conversely, testing outbox commit does not yet prove broker/consumer processing.

### 12.3. Event ID Generated Once in the Outbox

`eventId` should be created when writing the outbox and kept unchanged when the publisher retries. If each publish attempt generates a new UUID, consumer deduplication cannot recognize it as the same logical event. The outbox row must store enough payload/version/key for the publisher to resend with identical semantics.

## 13. Retries, Error Handlers, and Dead Letter Topics

Consumers can encounter transient or unrecoverable errors:

| Error Type | Example | Policy Usually Considered |
|---|---|---|
| Transient dependency | DB connection reset, provider 503 | Bounded retry with backoff |
| Throttle | HTTP 429 | Respect `Retry-After`/policy |
| Invalid schema | Unparseable JSON/Avro | No infinite retry; quarantine/DLT |
| Business rejection | Valid `OUT_OF_STOCK` | Record `REJECTED`, ack per contract |
| Poison event | Payload consistently breaks handler | Finite retry then DLT |
| Duplicate | Event ID already processed | Idempotent no-op/ack |

### 13.1. Retries Are Not Business Outcomes

When a consumer throws an exception due to a transient dependency, the record may be retried. During the retry window, a `PENDING` status or absent projection **does not mean business rules rejected it**. Tests must wait for:

- A terminal side effect `APPLIED`.
- A terminal business outcome `REJECTED`.
- A terminal routing outcome `DLT`/`QUARANTINED`.

Or wait for the retry budget to exhaust and inspect the DLQ. Never assert row absence after a brief wait and conclude the consumer rejected the event.

### 13.2. Illustrative Error Handler and DLT Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
class KafkaErrorHandlingConfiguration {
    @Bean
    DefaultErrorHandler kafkaErrorHandler(
            KafkaTemplate<Object, Object> template) {
        DeadLetterPublishingRecoverer recoverer =
            new DeadLetterPublishingRecoverer(template);
        FixedBackOff backOff = new FixedBackOff(500L, 1L);
        return new DefaultErrorHandler(recoverer, backOff);
    }
}
~~~

This is an illustrative Spring Kafka configuration; the error handler must be registered with the application's actual listener container factory. The recoverer uses the default DLT topic convention (usually source topic plus `.DLT` suffix, matching partition) unless a custom resolver is configured. The DLT topic must exist or broker/topic policy must permit creation; the DLT serializer must handle failing payloads and header metadata.

Do not apply the error handler identically to all exceptions without classification. An `IllegalArgumentException` from a business rejection may need to record a terminal outcome and ack, whereas database unavailability may need retries. Error handlers must match listener semantics and the transaction manager.

### 13.3. Observing DLT Records with a Separate Consumer

A DLT test can:

1. Send a poison event with a unique event ID to the source topic.
2. Configure a test handler that intentionally throws a repeatable exception.
3. Await the record appearing on the DLT using an independent Kafka consumer with `auto.offset.reset=earliest` and a dedicated group ID.
4. Assert key, payload bytes/headers, original topic/partition/offset, and exception/reason headers per recoverer config.
5. Query the downstream DB to confirm no erroneous business side effects exist.

**Broker receiving the record on the DLT** proves routing happened per the recoverer's producer ack. It does not prove an operator resolved the DLQ or that the message was fixed and replayed.

### 13.4. Retry and DLT Tests Should Not Rely on Fixed Timing

Use Awaitility or bounded consumer polling for DLT records. If retries have backoff, total test timeout must exceed total retry budget + broker/consumer startup time with reasonable margin. Print attempt count and event ID on timeout.

## 14. Observing Kafka Offsets and Acknowledgements

If test requirements include **whether the consumer group committed the offset**, inspect offsets rather than inferring from DB rows.

### 14.1. Ack Mode and Commit Position

Spring Kafka offers acknowledgement modes such as `RECORD`, `BATCH`, `MANUAL`, and `MANUAL_IMMEDIATE` with distinct semantics. Offset commits normally store the **next offset to read**, not the offset of the record just processed. Therefore, if a record was written at offset `n`, the committed group offset usually must be **greater than `n`** to prove the consumer group advanced past that record.

With `AckMode.RECORD`, the listener processes a record and the container commits the offset per configuration. With `BATCH`, commits may wait until all records in a poll batch finish. With manual ack, the listener must ack per contract. Transactional listeners also depend on the transaction manager and commit behavior.

### 14.2. Probing Committed Offsets with `AdminClient`

~~~java
import java.util.Map;
import java.util.concurrent.TimeUnit;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.admin.AdminClient;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;

long committedOffset(
        String bootstrapServers,
        String groupId,
        TopicPartition partition) throws Exception {
    try (Admin admin = AdminClient.create(
            Map.of("bootstrap.servers", bootstrapServers))) {
        return admin.listConsumerGroupOffsets(groupId)
            .partitionsToOffsetAndMetadata()
            .get(5, TimeUnit.SECONDS)
            .getOrDefault(partition, new OffsetAndMetadata(0L))
            .offset();
    }
}
~~~

Imports illustrate the Admin API; use the matching Kafka client version and handle cases where a group/partition has no committed offset yet. Tests capture record metadata from the producer send result (topic, partition, offset) and then poll until the partition's committed offset is **greater than the record offset**.

### 14.3. Why Should DB Rows and Offsets Be Observed Separately?

| DB Side Effect | Offset Commit | Can Happen? | Meaning |
|---|---|---|---|
| Uncommitted | Uncommitted | Yes | Consumer has not finished processing or rolled back |
| Committed | Uncommitted | Yes | Crash after DB commit, before offset commit; redelivery possible |
| Uncommitted | Committed | Possible if misconfigured/uncoordinated | Event may be skipped without side effect |
| Committed | Committed | Usually desired goal | DB effect durable and group advanced past record |

Under a JDBC transaction independent of Kafka offsets, the second window is why idempotency is needed. A DB query does not prove the offset; a committed offset does not prove the business side effect committed if commit ordering/configuration is wrong.

### 14.4. Do Not Force Offset Commits into Every Test

If the question is only "did the consumer create the projection?", SQL side effects may suffice. Only add `AdminClient`/offset assertions when commit semantics are a requirement to prove. Adding unrelated oracles complicates tests and increases flakiness points.

## 15. Transaction Boundaries in Listeners

### 15.1. Handler DB Transaction and Kafka Offset Are Two Separate Actions

~~~text
Kafka container delivers record
  -> listener calls handler proxy
     -> DB BEGIN
     -> insert processed_events
     -> insert projection
     -> DB COMMIT
  -> listener returns
  -> container acks/commits offset per AckMode
~~~

If the DB commits successfully and the process dies before offset commit, Kafka redelivers the record. The dedup marker in the same DB transaction prevents redelivery from creating a duplicate projection.

### 15.2. Do Not Put `@Transactional` on the Test and Mask Consumer Transactions

If a JUnit test is wrapped in a test-managed transaction by Spring TestContext, probe queries sharing that persistence context may see uncommitted data, or snapshot/isolation may hide when the consumer committed. To observe real side effects:

- Do not put `@Transactional` on the test class/method in this pattern.
- The handler service owns its own transaction managed by Spring proxy.
- The probe queries via `JdbcTemplate` afterward, outside any test transaction.
- Clean up only after terminal assertions PASS/FAIL.

### 15.3. Kafka Transactions Do Not Automatically Include PostgreSQL

A Kafka transaction can atomically commit output Kafka records and consumed offsets within an appropriate Kafka transaction. A PostgreSQL JDBC transaction is a different resource. If an application uses a chained transaction manager or coordination mechanism, you must understand failure windows and actual semantics; do not call it a shared atomic ACID transaction without proof. Outbox/inbox and idempotency are usually clearer patterns for DB + broker.

### 15.4. Testing Failures After Writing Marker but Before Side Effect

Fault injection in the handler can:

1. Insert the marker.
2. Intentionally throw an exception before inserting the projection.
3. Let the transaction roll back.
4. Allow retry/redelivery.
5. Wait for the projection to eventually commit and confirm only one marker exists.

Do not let the handler catch the exception and return normally if the goal is testing rollback. Exceptions must propagate across the transaction boundary, or the transaction must be marked rollback-only per policy.
## 16. Event Ordering, Partitions, and Consumer Groups

A test awaiting side effects by event ID must account for partitioning and ordering. Kafka only guarantees order within **a single partition**, not total order across partitions.

### 16.1. Keys Determine Partitioning

~~~text
Order O-1:
  OrderCreated  -> key=O-1 -> partition 2
  OrderPaid     -> key=O-1 -> partition 2
  OrderShipped  -> key=O-1 -> partition 2

Order O-2:
  OrderCreated  -> key=O-2 -> partition 0
~~~

Events with the same key typically route to the same partition per the producer's partitioner. If a test must prove ordering for an aggregate, send them with the same key and observe sequence/version at the consumer. Do not assert ordering between two orders in two partitions unless the contract specifies it.

### 16.2. Testing Event Ordering with Version/Sequence

An event can carry an `aggregateVersion` field:

~~~json
{
  "eventId": "event-2",
  "orderId": "order-1",
  "aggregateVersion": 2,
  "eventType": "OrderPaid"
}
~~~

A consumer can apply only the next valid version, ignore already-applied older versions, route out-of-order early arrivals into a retry buffer/quarantine, or detect version gaps and wait for missing events.

Tests should send events in intentional order and query the final projection version. To test reordering, use multiple partitions/controlled producer concurrency; never assume sending two messages close together will always reorder them.

### 16.3. Consumer Groups and Parallelism

A consumer group assigns partitions to consumer instances. If a topic has one partition, only one consumer in the group can own that partition at a time. Increasing listener concurrency does not automatically process a single partition in parallel in arbitrary order.

For integration tests:

- Use a dedicated group ID per test class/job when you do not want old offsets to interfere.
- Use dedicated topics or unique event keys/IDs to avoid records from other tests.
- Never run two consumer tests sharing the same group ID and topic without clear ownership.
- When testing rebalances, arrange appropriate partition/consumer conditions and observe assignment/offsets.

### 16.4. Why Waiting for the Exact Event ID Matters More Than Counting

If a projection table retains records from a previous test, `count(*) > 0` PASSES immediately. If other tests run concurrently, row counts can grow unexpectedly. Querying by unique `eventId` or `requestKey` proves the **exact event from the current scenario** created the side effect.
## 17. Spring Kafka Test Infrastructure: Choosing the Right Tool

### 17.1. Embedded Kafka and Kafka Testcontainers

| Option | Pros | Limitations | When to Use |
|---|---|---|---|
| Handler unit test | Fast, focuses on business rules | No real broker/serialization | Testing domain logic |
| Spring Kafka test utilities | Supports listener/container tests | May not simulate real broker distribution | Testing listener configs, serializers, ack behavior |
| Embedded Kafka | Test broker inside JVM/test dependency | Semantics/version differ from deployed cluster; separate lifecycle | Fast Spring Kafka integration tests |
| Kafka Testcontainers | Real broker process/container, closer to production config | Needs Docker, slower startup | Broker protocol, partitions, consumer groups, retry/DLT |
| Provider/cluster sandbox | Close to deployment environment | External credentials/network/data | End-to-end contracts and compatibility |

Not every messaging test needs Kafka Testcontainers. However, if conclusions depend on broker behavior, partitions, group offsets, broker acks, or DLT routing, a real broker is a better oracle than mocks.

### 17.2. Spring Context Cache and Container Lifecycle

Spring TestContext can cache `ApplicationContext` across test classes with compatible configurations. If a container is declared as a bean inside the test context, its lifecycle should align with the context so these do not happen:

- Test A closes the Kafka container while the context stays cached.
- Test B reuses an old `KafkaTemplate` pointing to a shut-down bootstrap server.
- Topic/consumer group state leaks from the previous scenario.
- One test stops a shared broker and breaks parallel tests.

Use container beans/managed lifecycles consistently or Testcontainers static containers per the chosen model; do not mix container management styles such that startup/shutdown becomes ambiguous.

### 17.3. Isolated Topics and Group IDs

~~~text
topic = it-order-created-<runId>
group = it-order-projection-<runId>
eventId = UUID
requestKey = it-<runId>-<testCase>
~~~

Topic names can be provisioned via `NewTopic` beans or `AdminClient` before the listener starts. If listener annotations require compile-time topic names, use property placeholders or suitable container factory configuration. With fixed topics, use unique event IDs and clean up broker/group state in a supported manner; never delete a shared topic while other tests run.

### 17.4. JSON Serde Is Not a Schema Registry Test

If production uses Avro/Protobuf/JSON Schema + Schema Registry, tests using only `JsonSerializer`/`JsonDeserializer` do not prove schema registry compatibility, subject naming strategies, or schema evolution. Use the corresponding serializer/registry test service when those factors are in scope.

## 18. Designing Tests for Outbox Publisher and Consumer Separately

An event-driven pipeline has at least two independent components:

1. **Outbox publisher:** reads committed rows and sends to Kafka.
2. **Consumer:** reads from Kafka and creates downstream side effects.

Do not cram every oracle into a single test if doing so obscures where failures occur.

### 18.1. Publisher Test

Given:

- PostgreSQL has a committed outbox row with event ID E.
- Publisher is running or triggered.
- Real Kafka broker has the matching topic.

When the publisher sends the event.

Then:

- An independent test consumer reads a record with event ID E, right key, and right headers.
- The outbox row is marked published per publisher mechanism.
- If the publisher crashes after broker ack before updating status, retries can republish the **same event ID**.

The publisher's oracle is **broker record + outbox state**, not the downstream payment projection.

### 18.2. Consumer Test

Given:

- Kafka has a record with valid payload/schema and a unique event ID.
- Consumer group is subscribed to the topic.
- PostgreSQL projection schema/migrations are ready.

When the consumer receives the record.

Then:

- Consumer decodes/validates the event.
- Dedup marker and side effect commit in a transaction.
- Querying the projection by event ID returns right contents.
- Duplicate delivery creates no duplicate side effects.

The consumer's oracle is **downstream committed state**, not the producer future.

### 18.3. Integrated Publisher + Consumer Test

Only build large tests spanning outbox publisher, broker, and consumer when proving the connected workflow:

~~~text
API -> PostgreSQL order/outbox
   -> publisher -> Kafka
   -> consumer -> downstream PostgreSQL
~~~

Await both order/outbox and downstream projection by correlation/event ID. Overall timeout must reflect workflow SLA; on failure, report the last milestone reached (outbox committed, broker ack, consumer received, downstream committed). Otherwise, a generic timeout obscures whether the bug was in the publisher or the consumer.

## 19. Isolating Fixtures, Cleanup, and Parallel Execution in CI

### 19.1. Every Test Owns Its Data

Generate dedicated IDs:

~~~java
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();
String requestKey = "it-" + UUID.randomUUID();
String sku = "it-sku-" + UUID.randomUUID();
~~~

These IDs must flow across producer, payload, key/headers (if used by contract), consumer, and SQL probe. Never use hardcoded SKUs or request keys if DBs/topics are shared across tests.

### 19.2. Cleanup in the Right Order and by the Right Owner

- Delete downstream child rows by event ID/order ID.
- Delete dedup/outcome markers belonging to the test's event ID.
- Delete parent orders if fixtures created them in the DB.
- Never `FLUSHALL` Redis or delete all Kafka topics/groups on a shared broker.
- If using dedicated topics, delete the topic after the consumer stops and no other test owns it.
- When a JVM is hard-killed, `@AfterEach` may not run; use dedicated containers/schemas, TTL/namespaces, or ownership-aware cleanup jobs.

### 19.3. Do Not Clean Up Before Asserting

Wrong:

~~~java
try {
    publisher.publish(event);
} finally {
    deleteProjection(event.eventId());
}
assertThat(probe.findByEventId(event.eventId())).isEmpty();
~~~

This snippet may delete the side effect prematurely before checking it. Right is awaiting the terminal outcome, asserting projection/marker/DLT first, and then cleaning up in `@AfterEach` or `finally`.

### 19.4. Parallel Tests and Broker State

When running JUnit in parallel:

- Use dedicated topics/groups/event IDs or partition namespaces per run.
- Do not share uncorrelated response queues or stateful fakes.
- Avoid multiple tests seeking/committing the same group offset.
- Do not reset topics/offsets while another consumer is active.
- Use Awaitility queries by event ID rather than whole-table counts.
- Keep timeouts finite yet generous enough for broker/consumer startup on runners.

### 19.5. Diagnostics on Awaitility Timeout

~~~text
topic=it-order-created-...
eventId=...
orderId=...
consumerGroup=...
producerAck=success / pending / error
expectedState=projection CREATED
lastObservedState=absent / PENDING / REJECTED
processedMarkerCount=...
partition/offset=...
lastConsumerError=...
elapsedMs=...
~~~

This is a suggested diagnostic schema; instrumenting real data may require listener interceptors, error handlers, traces, or `AdminClient`. Never log sensitive payloads, tokens, PII, or unnecessary payment data.
## 20. Event DTO, Serialization, and Consumer Configuration

### 20.1. Illustrative Event Record

~~~java
import java.time.Instant;
import java.util.UUID;

public record OrderCreatedV1(
    UUID eventId,
    String eventType,
    int eventVersion,
    UUID orderId,
    String requestKey,
    String sku,
    int quantity,
    Instant occurredAt
) {}
~~~

This record is for the JSON serde example. In real systems, contracts must specify required fields, unknown fields, timestamp formats, enum/version compatibility, and old-event handling. If a schema registry manages schemas, generated classes and serializers must use the exact registered schema artifacts.

### 20.2. Illustrative JSON Serializer/Deserializer Configuration

~~~yaml
spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
    consumer:
      group-id: it-order-projection-v1
      enable-auto-commit: false
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        spring.json.value.default.type: com.example.events.OrderCreatedV1
        spring.json.trusted.packages: com.example.events
    listener:
      ack-mode: record
~~~

The package name `com.example.events` must be replaced with the real package. Only trust necessary packages; never open uncontrolled wildcards if payloads arrive from untrusted sources. `auto-offset-reset=earliest` only applies when the group has no committed offset; it does not rewind a group that already has offsets.

This is a simplified configuration. Spring Boot/Spring Kafka versions may differ in property binding, type mapping, header type info, and serializer behavior. If producer/consumer use type mappings across different packages, configure explicit mappings rather than expecting class names to match automatically.

### 20.3. Verifying Bytes/Headers When Schema Is Part of the Contract

For a contract test, observe:

- Topic, partition key, and event ID.
- Content type/schema ID or version header per serializer.
- Required fields and data types in the payload.
- Timestamp/UUID serialization.
- Unknown field/version policy.
- Consumer deserialization into the right event class and business values.

A valid Java object in memory does not prove the serializer emits the right bytes. If serialization is an integration risk, tests must send through the broker and read back with a real deserializer or inspect bytes/headers per contract.

### 20.4. Poison Payloads and Deserialization Errors

When a payload cannot deserialize, the listener method may **never be called**. Therefore, do not assert "handler recorded FAILED" if the error happened before the handler received a DTO. Depending on error-handling configuration, deserialization errors may flow through `ErrorHandlingDeserializer`, a container error handler, or a DLT recoverer. Tests must pinpoint where failures are recorded:

- Raw record enters the broker.
- Deserializer fails and preserves exception/header metadata.
- Error handler decides retry vs DLT.
- Consumer business handler creates no side effects.

Do not send malformed JSON and then wait for a business outcome row created by a handler that never received an object.

## 21. Integration Test Matrix for Asynchronous Side Effects

| ID | Given / When | Wait Condition | Side Effect / Oracle |
|---|---|---|---|
| MSG-01 | Publish valid event | Producer future completes | Broker ack and topic/partition/offset metadata |
| MSG-02 | Consumer receives event | Listener/consumer probe by event ID | Confirms delivery; does not conclude commit yet |
| MSG-03 | Consumer processes successfully | Awaitility queries projection | Projection committed with right event/order/value |
| MSG-04 | Consumer business rejection | Await terminal outcome `REJECTED` | Right reason code, no unauthorized payment/projection |
| MSG-05 | Send duplicate with same event ID | Await handler completion | One dedup marker and one business effect |
| MSG-06 | DB error inside handler | Retry or terminal failure per policy | No half-written marker/side effect |
| MSG-07 | Poison message | Retry budget exhausted | Record in DLT with key/payload/headers/reason |
| MSG-08 | Broker unavailable on publish | Producer send error/timeout | Outbox remains pending, not falsely marked published |
| MSG-09 | Publisher crashes after broker ack | Restart/retry publisher | Possible duplicate delivery while preserving same event ID |
| MSG-10 | DB commits, offset uncommitted | Controlled redelivery | Consumer deduplicates, side effect stays one |
| MSG-11 | Consumer group commits offset | `AdminClient`/group offset probe | Offset exceeds record offset |
| MSG-12 | Events for same aggregate with versions | Send with same partition key | Projection version/order matches contract |
| MSG-13 | Unsupported event version | Consumer contract validation | Quarantine/DLT or published policy |
| MSG-14 | Schema/deserialization error | Error handler observation | Handler creates no side effect |
| MSG-15 | Run tests in parallel | Dedicated topics/groups/IDs | No mixed events/offsets/cleanup |
| MSG-16 | Outbox order transaction rollback | Query PostgreSQL past boundary | No order, no outbox |
| MSG-17 | Outbox commits and publisher sends | Await broker record | Order/outbox committed together, record has right event ID |
| MSG-18 | Full workflow to downstream | Await terminal downstream projection | Correlation from API through final side effect |

Not every case must run in one test class. MSG-01/02 can use broker consumer probes; MSG-03/04/05 need the DB; MSG-07 needs DLT; MSG-10 needs offset fault injection; MSG-18 is a large workflow test. Separating by oracle makes failures easy to localize.
## 22. Hands-On Exercises

### Exercise A — Distinguishing Broker Ack from Consumer Commit

A test calls `KafkaTemplate.send(...).get()` successfully. Immediately afterward, querying the projection table returns empty.

List at least four possibilities and design the next observation steps:

1. Consumer has not polled the record yet.
2. Consumer polled, yet deserialization failed.
3. Handler is retrying or blocked.
4. Handler ran, yet the transaction rolled back.
5. Consumer wrote to a different database/schema than the probe.
6. Probe queried the wrong event ID.

**Solution approach:** verify producer metadata, consumer group/listener delivery, error handler/DLT, correlation/event ID, and ensure queries target the exact downstream datasource. Only conclude after reaching a terminal outcome or timing out with clear diagnostics.

### Exercise B — Writing an Awaitility Assertion by Event ID

Given table `payment_projection` with columns `source_event_id`, `order_id`, `amount_minor_units`, `currency`. Write a wait condition checking:

- One row has the right source event ID.
- Right order ID.
- Right amount/currency.
- No duplicate rows.

Do not use `count(*) > 0` across the whole table and do not use `Thread.sleep`.

**Hint:** use `await().atMost(...).untilAsserted(...)`, query by source event ID, assert all fields, and assert unique count equals 1.

### Exercise C — Business Rejection or Consumer Not Yet Run?

After publishing an event, the payment table has no rows. Can you conclude `OUT_OF_STOCK`? Why or why not?

**Answer:** no. You need an outcome record or terminal `REJECTED` signal with a reason code, followed by confirming no payment exists. Having no row might simply mean the consumer has not received the event yet or is retrying.

### Exercise D — Duplicate Delivery After DB Commit

Describe the failure window:

~~~text
1. Consumer receives E.
2. DB transaction writes processed_events + projection.
3. DB COMMIT succeeds.
4. Process crashes before Kafka offset commits.
5. Kafka redelivers E.
~~~

Explain why the handler must be idempotent, why marker and projection must share the same transaction, and which assertions prove only one side effect ultimately occurred.

### Exercise E — DLT Does Not Mean Business Reject

An event enters the DLT after three attempts. List possible causes: prolonged dependency outage, schema/deserialization error, handler exception, business exception misclassified as retryable, DB constraint. Design a DLT record assertion including reason/headers and determine whether the handler created a business outcome.

### Exercise F — Proving Offset Commit

The producer send result reports partition P, offset 12. What committed offset must consumer group G have to prove it advanced past that record?

**Answer:** committed offsets store the next position to read, so it must be greater than 12 (usually at least 13) for that partition. Querying committed offsets alone does not prove DB side effects; combine them if both are required.

### Exercise G — Splitting Tests by Boundary

A requirement: "Order is created successfully, event is published, payment projection is updated." Split this into three tests:

1. Order + outbox atomicity in PostgreSQL.
2. Outbox publisher sending the event to Kafka.
3. Consumer processing the event and committing the projection.

Then define one necessary end-to-end test proving correlation across all three steps. Do not cram every retry/DLT error into one single test.

## 23. Checklist Before Merging Messaging Integration Tests into CI

- [ ] Clearly states whether the target is producer ack, consumer delivery, handler completion, DB commit, offset commit, or workflow completion.
- [ ] Events carry an `eventId` stable across publish retries/redeliveries.
- [ ] Side effects are queried by unique event ID/correlation/request key.
- [ ] Terminal conditions are awaited via Awaitility/bounded polling, never fixed sleep.
- [ ] Predicates check exact contents/status, not merely row count > 0.
- [ ] Negative assertions have a processing-complete milestone; never infer rejection from an absent row alone.
- [ ] Real Kafka broker is used when tests depend on broker protocol/partitions/groups/acks/DLT.
- [ ] PostgreSQL Testcontainers is used when proving transactions and DB side effects.
- [ ] Producer ack is never treated as consumer completion.
- [ ] Consumer delivery is never treated as business success.
- [ ] DB commit and Kafka offset commit are understood as two separate boundaries under local JDBC transactions.
- [ ] Dedup marker and DB side effects share the same transaction.
- [ ] Duplicate delivery is tested with the same event ID and same semantic payload.
- [ ] Non-DB side effects have appropriate idempotency/outbox/compensation.
- [ ] Business rejections have a terminal reason code, never confused with retries/DLT.
- [ ] Retries have explicit attempt counts/backoff/budget; poison messages have a verified DLT path.
- [ ] Serializer/deserializer tests use production formats/versions within the scope being proven.
- [ ] Consumer groups, topics, event IDs, and fixtures are isolated across tests.
- [ ] Cleanup runs after assertions, by the right owner, and in proper FK order.
- [ ] `@Transactional` is not placed on tests where it masks consumer commits.
- [ ] When asserting offsets, the exact partition is checked and committed offset is compared against record offset.
- [ ] Awaitility/test harness timeouts emit diagnostics: event ID, topic, group, last state, and exceptions.
- [ ] CI actually runs integration tests on suitable Docker/broker/database runners without silently skipping.

## 24. Summary

**Waiting for a producer to finish sending is not the same as waiting for a message to finish processing.** Producer acknowledgement only confirms the broker received the record per configuration; the consumer still has to poll, deserialize, validate, execute business rules, commit its transaction, and possibly commit its offset. To assert that a side effect occurred, await durable state queryable by event ID/correlation—such as a projection or ledger row after transaction commit. If offsets must be proven, observe consumer group offsets separately.

With JUnit, Spring TestContext, Kafka Testcontainers, PostgreSQL Testcontainers, and Awaitility, you can verify the real path from producer through broker to consumer and database without relying on `Thread.sleep`. Stable event IDs, dedup markers in the same transaction as side effects, bounded retries/DLT, and isolated fixtures make duplicate deliveries and asynchronous errors reproducible in CI. Every assertion should state explicitly whether it proves **broker ack**, **consumer completion**, **business outcome**, or **committed side effects**—never letting one milestone stand in for all of them.
