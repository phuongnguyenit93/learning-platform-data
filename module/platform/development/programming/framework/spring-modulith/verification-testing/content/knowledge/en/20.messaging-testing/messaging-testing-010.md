# Isolating Brokers Between Tests in Spring Modulith

## 1. Why Must Brokers Be Isolated in Messaging Tests?

In a Spring Modulith application, the `ordering` module may publish `OrderPlaced`, an adapter emits a message through Kafka, and the `payment` module's listener receives the message to create a payment request. That path is typically tested against a real broker in integration tests.

If multiple tests share **topics, consumer groups, offsets, or data with each other**, outcomes easily become flaky: test A reads B's message, a business listener steals a record a test observer is waiting for, or a message from an earlier run turns an assertion green even though the publisher is broken.

Familiar symptoms:

- Running a **single test alone** passes, while running the full suite fails.
- Local runs usually pass, while parallel CI runs time out randomly.
- A consumer test waits forever for a message while another test receives it.
- A test uses `auto.offset.reset=earliest` and accidentally reprocesses batches of old records.
- A DLT test finds an error from another scenario and reaches the wrong conclusion.
- A test uses `@DirtiesContext`, yet old messages remain inside the broker.

This is not necessarily a bug in Kafka or Spring Modulith. Mostly it is a **lack of test resource ownership boundaries**.

This lesson belongs to the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course. The overall goal is verifying architecture with `ApplicationModules.verify()` and dependency rules, practicing `@ApplicationModuleTest`, testing events, databases, and integrations, and protecting them with CI quality gates. This lesson focuses specifically on **isolating broker infrastructure and data across tests** so test conclusions stay trustworthy.

After this lesson, you will be able to:

1. Identify isolation dimensions: broker, topic, group, offset, queue, key, data, Spring context, and CI job.
2. Choose a **dedicated broker** or **shared broker with dedicated namespaces** strategy based on cost and risk.
3. Configure Kafka Testcontainers with per-test-class topics and groups.
4. Design producer/consumer tests that do not compete for records.
5. Test readiness, cleanup, DLT, retries, duplicates, and transactions without `Thread.sleep(...)`.
6. Distinguish Kafka from RabbitMQ regarding resource units needing isolation.
7. Organize tests in CI and detect “false-green” tests caused by state leaks.

## 2. Distinguishing Broker Isolation from Application Module Isolation

Spring Modulith lets you test individual application modules via `@ApplicationModuleTest`. A module test can use `Scenario.publish(...)` to inject a **Spring application event** into the context and observe listeners.

However, a test using Kafka or RabbitMQ involves resources **outside the Spring context**:

```mermaid
flowchart LR
    O["ordering: domain event"] --> A["Outbound adapter"]
    A --> K[("Kafka broker")]
    K --> C["payment: consumer listener"]
    C --> DB[("Database")]
    T1["ApplicationModuleTest"] -.->|"Context/module only"| O
    T2["Broker integration test"] -.->|"Topic, group, offset"| K
    T3["Database test"] -.->|"Business state"| DB
```

If a test creates a fresh Spring context, **old Kafka topics do not automatically disappear**. If a test rolls back a JPA transaction, **Kafka offsets and published messages do not roll back by default**. If a test switches consumer groups, **database state does not automatically separate either**.

Therefore, good isolation design must answer simultaneously:

- **Who owns the broker?** A test method, a class, a suite, or the whole CI environment?
- **Who owns the topic/queue?** Does it have a unique name or share a namespace?
- **Who owns consumption progress?** Are group IDs, offsets, or ack states separate?
- **Who owns the outcomes?** Are database records, correlation IDs, and external side effects separate?
- **Who cleans up resources and when?** Test framework, container lifecycle, or explicit cleanup?

`ApplicationModules.verify()` inspects static dependencies and does not manage these runtime resources. Tests must complement one another, not replace one another.

## 3. Isolation Layers to Consider

| Isolation Layer | Kafka | RabbitMQ | What Happens If Ignored? |
| --- | --- | --- | --- |
| **Broker process** | Dedicated Kafka container/cluster | Dedicated RabbitMQ container/node | Data, config, and errors bleed across suites |
| **Namespace** | Unique topic, test prefix/suffix | Dedicated virtual host, exchange/queue | Messages from test A leak into test B |
| **Consumer ownership** | Dedicated group ID | Dedicated queue/binding or consumer | Test observer competes for records with business consumer |
| **Progress state** | Committed offsets per group/topic/partition | Ack state and queued messages | Test reads stale records or skips the target record |
| **Input identity** | `eventId`, `orderId`, Kafka key | Correlation/message ID, routing key | Assertions match another test's result by mistake |
| **Output state** | DB rows, caches, service state | DB rows, caches, service state | False-green test due to preexisting results |
| **Failure path** | DLT, retry topics, backoff | DLX/DLQ, retry queues | Stale failing messages break recovery tests |
| **Runtime context** | Spring beans/listener factories/config | Spring beans/listener containers/config | Unintended beans or subscriptions keep running |
| **Execution scope** | JVM, parallel workers, CI jobs | JVM, parallel workers, CI jobs | In-JVM locks cannot stop another CI job |

Distinguish two concepts:

- **Physical isolation:** spinning up a dedicated broker/container per test class or group.
- **Logical isolation:** sharing a broker while keeping internal resource names and progress independent.

There is no single optimal choice for every suite. Selection depends on observation needs, test count, infrastructure startup cost, concurrency level, and whether tests mutate broker-wide configuration.

## 4. Example: Same Topic, Same Group Makes Tests Compete for Records

Suppose both tests use topic `orders.placed.v1` and group `shop-payment`:

```mermaid
sequenceDiagram
    participant A as Test A
    participant B as Test B
    participant K as Kafka partition
    participant C1 as Consumer A
    participant C2 as Consumer B
    A->>K: Publish event A
    B->>K: Publish event B
    Note over C1,C2: Same group shop-payment
    K-->>C1: Assigns available partitions
    Note over C2: May get zero partitions assigned
    C1->>C1: Receives one or more records
    B->>B: Waits for record B on consumer B and times out
```

In Kafka, consumers in the **same group** split partitions. One partition is typically owned by one consumer member of the group at a time; other consumers do not receive every record. Therefore, using the same group for two test observers watching the same topic makes tests **compete for messages**.

Conversely, two **different** groups can read that topic's log independently according to each group's offsets. Yet that only isolates reading progress, **not input**: both groups still see messages from other tests if the topic is shared.

A reliable test setup usually combines:

- A dedicated topic per test class or well-defined test group.
- A dedicated group for the test's business consumer.
- A **separate** group for a test observer reading records, never reusing the business listener's group.
- Fresh `eventId` and `orderId` in every test method.
- State queries filtering by those exact IDs.

## 5. Choosing Broker Lifetime Scope: Method, Class, or Suite?

| Strategy | Advantages | Trade-Offs | When to Use |
| --- | --- | --- | --- |
| Fresh broker **per test method** | Very strong isolation, easy config reset | Slow startup, heavy Docker resource usage | Tests altering broker config, fault tests hard to isolate via namespaces |
| Fresh broker **per test class** | Balances isolation and speed | Methods in the same class still share broker state | Integration tests needing real Kafka, moderate method count |
| Shared broker **per suite/JVM** | Speeds up many tests | Requires strict per-test topic/group/key naming and disciplined cleanup | Many parallel contract/integration tests |
| Shared broker **across CI environment** | No container startup per job | Cross-job contention risks, lingering data | Only with strict namespaces, ACLs, lifecycle, and ownership |

**Default preference for this lesson:** Kafka Testcontainers **one static container per class**, paired with **class-specific** topic/group names and method-specific correlation keys. This is easy to read and avoids accidental external dependencies.

Note: `static @Container` in a class normally follows the **class lifecycle** when using the JUnit Testcontainers extension, not a suite-wide singleton. If opting for a shared singleton container under another pattern, actively manage lifecycle and namespaces.

### Avoid Premature Speed Optimization

Reusing one broker across all tests can cut runtime, yet **increases the cost of investigating flaky tests**. For critical suites like payment/inventory, a per-class container is often a worthwhile trade-off. When migrating to reuse, prove isolation by running the suite in parallel and repeatedly.

## 6. Defining a Shared Contract for the Example

For hands-on practice, use a message published by the `messaging` module:

```java
// src/main/java/com/example/shop/messaging/OrderPlacedMessage.java
package com.example.shop.messaging;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlacedMessage(
        UUID eventId,
        UUID orderId,
        BigDecimal total
) {
}
```

`payment` consumer receiving the message and forwarding to an internal use case:

```java
// src/main/java/com/example/shop/payment/internal/OrderPlacedConsumer.java
package com.example.shop.payment.internal;

import com.example.shop.messaging.OrderPlacedMessage;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedConsumer {

    private final PaymentRequestService payments;

    OrderPlacedConsumer(PaymentRequestService payments) {
        this.payments = payments;
    }

    @KafkaListener(
        id = "order-placed-listener",
        topics = "${app.messaging.order-topic}",
        groupId = "${app.messaging.order-group}"
    )
    void on(OrderPlacedMessage message) {
        payments.requestPayment(
                message.eventId(),
                message.orderId(),
                message.total()
        );
    }
}
```

Internal use case:

```java
// src/main/java/com/example/shop/payment/internal/PaymentRequestService.java
package com.example.shop.payment.internal;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class PaymentRequestService {

    void requestPayment(UUID eventId, UUID orderId,
                        BigDecimal total) {
        // Real application: validation, idempotency, transaction, and persistence.
    }
}
```

Placeholders `${app.messaging.order-topic}` and `${app.messaging.order-group}` live in the Java annotation config. When running the real app, declare the corresponding properties, e.g., in deployment config:

```yaml
app:
  messaging:
    order-topic: orders.placed.v1
    order-group: shop-payment
```

**This is an important design point for testability:** never hardcode all listeners to the same production topic/group. An integration test can override **both properties** with a dedicated test namespace so other Spring contexts do not accidentally share the listener group.

**Note:** if another listener subscribes to a hardcoded topic inside the same `@SpringBootTest`, overriding properties for just this listener does not isolate the whole context. Audit all consumers, producers, and adapters bootstrapped in the test.

## 7. Kafka Testcontainers with Per-Test-Class Topic and Group

The Spring Boot integration test below focuses on **broker → consumer → use-case call**. It uses `@MockitoBean` to replace the real service to test wiring/transport without pulling a database into this test.

```java
// src/test/java/com/example/shop/payment/internal/OrderBrokerIsolationTests.java
package com.example.shop.payment.internal;

import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

import com.example.shop.messaging.OrderPlacedMessage;
import java.math.BigDecimal;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Import;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.apache.kafka.clients.admin.NewTopic;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
@Import(OrderBrokerIsolationTests.TestTopics.class)
class OrderBrokerIsolationTests {

    static final String TOPIC =
            "orders.placed.it." + UUID.randomUUID();
    static final String GROUP =
            "payment-it-" + UUID.randomUUID();

    @Container
    static final KafkaContainer KAFKA = new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0")
    );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                KAFKA::getBootstrapServers);
        registry.add("app.messaging.order-topic", () -> TOPIC);
        registry.add("app.messaging.order-group", () -> GROUP);
    }

    @TestConfiguration
    static class TestTopics {
        @Bean
        NewTopic ordersTopic() {
            return TopicBuilder.name(TOPIC)
                    .partitions(1).replicas(1).build();
        }
    }

    @Autowired
    KafkaTemplate<String, OrderPlacedMessage> kafka;

    @MockitoBean
    PaymentRequestService payments;

    @Test
    void brokerEventReachesThisConsumer() throws Exception {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        var total = new BigDecimal("125000");
        var message = new OrderPlacedMessage(
                eventId, orderId, total
        );

        kafka.send(TOPIC, orderId.toString(), message)
                .get(10, TimeUnit.SECONDS);

        verify(payments, timeout(15000)).requestPayment(
                eventId, orderId, total
        );
    }
}
```

**Meaning of the isolation:**

- `KAFKA` is a static container scoped to the class lifecycle.
- `TOPIC` and `GROUP` are two unique names generated once when the class loads.
- `@DynamicPropertySource` injects bootstrap servers, topic, and group into the exact Spring context.
- `NewTopic` creates a single-partition topic for the test scenario when Spring Kafka admin provisioning is configured.
- Each method generates fresh `eventId` and `orderId` values, avoiding matching calls from another method.
- `@MockitoBean` restricts the test to confirming the listener forwards the message to the service; committed data is not checked yet.

**Prerequisites for running the example:** Spring Boot/JUnit Jupiter, Spring Kafka, Docker, Testcontainers Kafka/JUnit, compatible `JsonSerializer`/`JsonDeserializer` config, and related properties. `@MockitoBean` belongs to Spring Framework 6.2+; older projects use the corresponding mock bean mechanism. `KafkaContainer` and image follow newer Testcontainers packages; align dependencies with your BOM.

Other listeners initialized by `@SpringBootTest` may still subscribe to production topics if unparameterized; in that case, the test has not isolated the entire application. Review bootstrapped context components when applying this pattern.

## 8. Configuring Serializer/Deserializer Alongside Isolation

Dedicated topics and groups do not help if producer and consumer use mismatched serializers. Example test environment JSON config:

```yaml
spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
      properties:
        spring.json.add.type.headers: false
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      auto-offset-reset: earliest
      properties:
        spring.json.use.type.headers: false
        spring.json.value.default.type: com.example.shop.messaging.OrderPlacedMessage
        spring.json.trusted.packages: com.example.shop.messaging
```

This configuration is **illustrative specifically for `OrderPlacedMessage`**, not a universal setup for every consumer in a large application.

If another test uses a different JSON schema, Avro, or deserializer, configure it explicitly per test scope; never let a shared consumer factory silently reuse another test's type or default type.

**Warning:** `auto-offset-reset: earliest` only determines the starting offset **when the consumer group has no committed offset yet** for the relevant partition. It **does not** erase old offsets or rewind a group that already committed offsets. Hence, creating a fresh group is usually more reliable than trying to reset offsets on a shared group.

Never open `spring.json.trusted.packages: "*"` carelessly on untrusted data; trust only the specific types/packages required by your serializer strategy.

## 9. Dedicated Topics Prevent Input Leaks Across Tests

When sharing a broker, name topics using an easily traceable convention:

```text
orders.placed.it.<test-run-id>.<test-class>
orders.placed.it.<test-run-id>.<another-class>
inventory.reserve.it.<test-run-id>.<another-class>
```

Kafka allows valid topic characters per broker rules; you can use a hyphen-stripped UUID or a short safe string. In real tests, mind topic name length limits and collision-avoidance rules.

Java example:

```java
static final String RUN_ID =
        UUID.randomUUID().toString().replace("-", "");

static final String TOPIC =
        "orders.placed.it." + RUN_ID;
```

**Strength:** records from test A are never written to topic B if application config, adapters, and listeners all use the exact property. This is stronger than merely filtering `eventId` on a shared topic.

**Requirement:** all participating components must read **the exact same topic value**. A publisher hardcoding `orders.placed.v1` while the consumer switches to `orders.placed.it...` causes the test to time out even though listener isolation looks right.

### What If You Want a Dedicated Topic per Test Method?

Spring listeners usually resolve topics when the context and container start. Mutating a static property between two methods **does not automatically re-subscribe the listener to a new topic**. If per-method topics are needed, control context/container lifecycles or design dynamic listeners/subscriptions intentionally.

At lower cost, **a class-level dedicated topic + method-level dedicated keys/`eventId`s** is usually enough, provided methods do not run concurrently over shared mutable state.

## 10. Dedicated Consumer Groups Solve a Different Problem Than Dedicated Topics

A Kafka group ID identifies **an independent consumption progress stream**.

- Group `payment-it-A` has its own committed offsets.
- Group `wire-probe-it-A` has separate committed offsets.
- Both groups can read **the same topic**, because they are not members of the same group.
- Two consumers in the same group split partitions, so **never share one group between the app listener and a test observer**.

Example when testing a producer with a test observer:

```java
String appGroup = "payment-it-" + runId;
String observerGroup = "wire-probe-" + runId;

// Observer group differs from appGroup, even on the same topic.
```

If the observer uses `appGroup`, a partition can only be assigned to one group member at a time; the test may miss records because the business consumer owns the partition.

If the observer uses a dedicated group yet shares a topic with another test, it may see **unrelated messages**. In that case, filter strictly by `eventId` or use a dedicated topic.

**Do not confuse group IDs with Kafka keys**: keys control partitioning/ordering; groups control consumer coordination and offset ownership. They solve different isolation problems.

## 11. Stale Offsets, Stale Groups, and the Risk of Reading Wrong Records

A common faulty scenario:

```text
Test A runs first: group=payment-tests, topic=orders.placed.v1
Test B runs later: group=payment-tests, topic=orders.placed.v1
B expects to read everything from the beginning using auto.offset.reset=earliest
```

If group `payment-tests` already committed offsets, `earliest` **does not reset** the read position automatically. Test B may miss the record it expects or see unrelated data depending on partition assignment and progress.

Deliberate ways to handle this:

1. **Preferred:** a fresh group ID per test suite/class; read from a dedicated topic.
2. **When history must be replayed:** use a fresh test consumer group with `earliest` or controlled `seek`.
3. **When forced to use a fixed group:** actively manage offset reset/deletion via Kafka admin while consumers are inactive and authorized, never touching production groups.
4. **When testing ordering:** track partition and offset of the exact sent record, not just total message counts.

Never blindly invoke an admin offset reset on a group actively used by another suite. That mutates a shared resource and creates harder-to-trace failures.

## 12. Readiness: Wait for Subscription and Assignment, Never Fixed Sleeps

Even after a Kafka container is marked running, the consumer listener may not have partition assignments yet. A test that sends immediately and waits can still work with `earliest` and a fresh group, yet tests sensitive to subscription timing often need an explicit **readiness barrier**.

With Spring Kafka Test's `ContainerTestUtils`, you can wait for listener container assignment:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.test.utils.ContainerTestUtils;

@Autowired
KafkaListenerEndpointRegistry listenerRegistry;

// Inside test/setup after the Spring context has started:
var listener = listenerRegistry
        .getListenerContainer("order-placed-listener");

assertThat(listener).isNotNull();

ContainerTestUtils.waitForAssignment(listener, 1);
```

The test in section 7 sets `id = "order-placed-listener"`, allowing the registry to look up the container by ID. The example assumes the topic has **one partition** and the framework/test dependency supplies the corresponding `waitForAssignment` API. With multiple partitions, assignment expectations must reflect real consumer/partition counts; do not expect one container to receive all partitions when multiple group members exist.

For custom test consumers built with `KafkaConsumer`, call `subscribe(...)` and `poll(...)` until `assignment()` is non-empty, within a finite deadline.

**Never use `Thread.sleep(1000)` as proof the consumer is ready.** On CI, even with a running container, networking, topic provisioning, or rebalancing can take longer.

## 13. Testing Producers with a Dedicated Observer Without Competing with Business Consumers

A producer-to-broker test must observe **real records** from Kafka, yet should not rely on the business listener as the sole tool for checking wire payloads.

Diagram:

```mermaid
flowchart LR
    TEST["Producer boundary test"] --> DOMAIN["Trigger domain event"]
    DOMAIN --> PRODUCER["Outbound Kafka adapter"]
    PRODUCER --> BROKER[("Class-scoped dedicated topic")]
    BROKER --> APP["Application consumer group"]
    BROKER --> PROBE["Dedicated observer group"]
    PROBE --> RAW["Verify key, headers, raw JSON bytes"]
```

The test observer can use `KafkaConsumer<String, byte[]>` to read **raw bytes**, preventing producer and consumer from sharing broken JSON settings and still passing a round-trip.

Observer setup:

```java
import java.util.Properties;
import java.util.UUID;
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;
import org.apache.kafka.common.serialization.ByteArrayDeserializer;

Properties properties = new Properties();
properties.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        KAFKA.getBootstrapServers());
properties.put(ConsumerConfig.GROUP_ID_CONFIG,
        "observer-" + UUID.randomUUID());
properties.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
properties.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class);
properties.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        ByteArrayDeserializer.class);

try (var observer = new KafkaConsumer<String, byte[]>(properties)) {
    observer.subscribe(java.util.List.of(TOPIC));

    // Poll until assigned (with timeout).
    // Trigger the real publisher.
    // Poll record, filter by eventId, and assert bytes/headers.
}
```

This is a **configuration skeleton**, not a complete test. Polling needs a deadline, match predicate, and failure when no record appears; the test must trigger the **real publisher** (e.g., calling the use case or publishing a domain event to the Spring context), not simply sending a fixture directly through `KafkaTemplate`.

### Filtering the Exact Record

Do not inspect “the first record” if other records might exist. Select the record with the exact `eventId`, then verify:

- Right topic and key.
- Payload carries the exact `eventId`, `orderId`, and amount.
- Headers or schema version per contract.
- No unauthorized sensitive data.
- If verifying single externalization, observe the count of records with that correlation ID over a window or past an explicit completion milestone, rather than stopping at the first record.

**Dedicated topics/groups reduce noise**, yet correlation IDs are still necessary to prove a record came from the current stimulus.

## 14. Every Test Method Needs Independent Business Data

Suppose one class has three tests:

- `publishesOrderEvent()`: emits a valid event.
- `retriesTransientFailure()`: mocks the use case failing twice.
- `deadLettersInvalidMessage()`: sends an invalid message.

Even within the same class broker/topic, each test should create its **own `eventId`, `orderId`, and fixture**. One test must never rely on data created by another.

```java
@Test
void consumesItsOwnEvent() throws Exception {
    UUID eventId = UUID.randomUUID();
    UUID orderId = UUID.randomUUID();

    var message = new OrderPlacedMessage(
            eventId, orderId, new BigDecimal("125000")
    );

    kafka.send(TOPIC, orderId.toString(), message)
            .get(10, TimeUnit.SECONDS);

    verify(payments, timeout(15000)).requestPayment(
            eventId, orderId, new BigDecimal("125000")
    );
}
```

**Never just assert `verify(payments).requestPayment(any(), any(), any())`.** With asynchronous listeners or busy contexts, an invocation from another test can make that assertion pass.

When checking a database, use:

```java
await().atMost(Duration.ofSeconds(15))
        .untilAsserted(() ->
                assertThat(paymentQuery.existsByOrderId(orderId))
                        .isTrue());
```

Here `paymentQuery` is an application-provided read API. The wait condition must filter by **the current test's `orderId`**, never `repository.count() > 0`.

### Inter-Method Cleanup Still Matters

Methods in the same class share a topic and group, so older records remain in the log. In Kafka, **deleting individual records is not a simple cleanup operation**. Better strategies are per-class dedicated topics, dedicated groups, unique IDs, and never relying on total record counts.

If one method alters mock/consumer state in ways affecting subsequent methods, reset mocks/contexts or avoid sharing mutable state. Do not assume broker isolation automatically handles Spring singleton beans or databases.

## 15. Isolating Retries, DLTs, and Error Branches

When a listener fails, Spring Kafka may retry and send records to a dead-letter topic (DLT). If tests share a DLT, one test may read a leftover failing record from an earlier test and turn **falsely green**.

Naming example:

```text
orders.placed.it.<runId>
orders.placed.it.<runId>.DLT
orders.placed.it.<runId>.retry-0
```

This is an **example convention**: retry topic names are determined by the specific framework/configuration and do not necessarily end in `.retry-0`. DLTs are configured explicitly or by convention; verify the **actual destination resolver**.

Ensure:

1. Main topic and DLT belong to the **same isolated test namespace**.
2. Recoverer uses the test topic name, **never hardcoding the production DLT**.
3. DLT is provisioned with partition counts matching the resolver.
4. DLT observer has a **dedicated group ID**.
5. Assertions filter by `eventId` and verify error metadata.
6. Tests after retry exhaustion wait for **the real record in the DLT**, not merely checking a mocked recoverer call.

```mermaid
flowchart TD
    INPUT[("orders.placed.it.<runId>")] --> LISTENER["Test consumer"]
    LISTENER --> OK{"Processed cleanly?"}
    OK -->|"Yes"| DONE["Business effect"]
    OK -->|"No"| RETRY["Retry per error policy"]
    RETRY --> RECOVER["Recoverer"]
    RECOVER --> DLT[("orders.placed.it.<runId>.DLT")]
    DLT --> OBS["Dedicated observer group"]
```

**Important:** if a test shares a `DefaultErrorHandler` and DLT across a broad application context, verify no other listeners in the context emit into the same destination. Isolating only the main topic **is not enough** if the DLT resolver points to a fixed name.

## 16. Duplicate, Replay, and Ordering Tests Still Need Isolation

Isolating brokers does not mean skipping specialized messaging tests. With Kafka, you still need:

- **Ordering:** same key/`orderId` routes to the same partition per config, with increasing offsets in the test scenario.
- **Duplicate delivery:** same `eventId` sent twice yields only one effective business change.
- **Replay:** a record replayed from a DLT/history topic does not corrupt newer state.
- **Consumer restart/rebalance:** already-committed data is not unintentionally re-applied.

Isolation removes **noise outside the scenario**, so observed changes can be attributed directly to the test.

A clean example:

```text
Topic = stock.commands.it.<classRunId>
Group = inventory.it.<classRunId>
OrderId = Fresh UUID per method

Ordering test:
    RESERVE(sequence=1), CANCEL(sequence=2)

Duplicate test:
    RESERVE(eventId=A) sent twice
    DB holds only 1 effective reservation

Replay test:
    Same eventId=A replayed after restart/recovery
    DB still holds 1 effective reservation
```

**Important trap:** after sending the second duplicate, seeing `reservationCount == 1` and ending immediately **does not guarantee** the consumer already read the duplicate. You need a completion/audit signal, verifiable offset milestone, or durable invariants, checking after both deliveries are processed.

Do not use a broker full of other tests' records to “make ordering tests harder”. To test concurrency/ordering, introduce **controlled noise inside the test itself**, preserving clear cause-and-effect boundaries.

## 17. Spring Context Caching and `@DirtiesContext` Do Not Replace Broker Cleanup

Spring Test can cache `ApplicationContext` instances across tests to reduce startup time. This helps, yet understand its scope:

- Spring context caching reuses beans, listener factories, and certain properties when configurations are considered equivalent.
- `@DirtiesContext` closes/prevents reuse of the context per Spring Test rules.
- Kafka topics, committed offsets, and retained records **still live on the broker**; closing a context does not delete them.
- Container lifecycles are controlled by Testcontainers, not `@DirtiesContext`.

With `@DynamicPropertySource`, a common pitfall is test subclasses supplying different dynamic properties while an older context gets reused. When using inheritance or complex shared context configs, ensure contexts are properly keyed or use `@DirtiesContext` as documented by Spring Test.

**Do not put `@DirtiesContext` on every method just to mask unisolated shared topics/groups**. It slows the suite down while leaving old records in Kafka.

### Unintentionally Bootstrapped Listeners

`@SpringBootTest` often boots a much broader application than a module test. That can activate:

- `payment` consumers.
- `inventory` consumers.
- Event externalization adapters.
- Schedulers/recovery jobs.
- Listeners in unrelated features.

If a test intends to isolate `payment`, inspect which beans actually get bootstrapped. Use test configurations, Spring profiles, or appropriate module-scoped tests—without disabling a bean the test itself is trying to prove works.

## 18. Database Isolation Must Accompany Broker Isolation

Consider two tests with separate Kafka topics sharing one database:

```text
Test A: topic-A -> Consumer A -> INSERT payment(orderId=42)
Test B: topic-B -> Consumer B -> SELECT payment(orderId=42)
```

If both use the same `orderId` and same database, B can read A's row. Separate topics alone cannot stop **false-green results in the database**.

Options:

| Data Strategy | Advantages | Limitations |
| --- | --- | --- |
| Dedicated DB container per class/suite | Strong, clean isolation | Container startup and resource cost |
| Dedicated schema/database per test | Clear logical isolation | Needs matching migrations/config/cleanup |
| Random IDs + ID-filtered queries | Fast, easy to adopt | Insufficient if tests mutate global data or shared unique keys |
| Truncate/cleanup before/after tests | Keeps data small and steady | Dangerous when tests run concurrently on the same schema |
| Transaction rollback on test thread | Useful in some unit/integration setups | **Does not automatically roll back listener-thread transactions or Kafka offsets** |

When a listener executes in a separate thread/transaction, `@Transactional` on the test method does not necessarily roll back what the listener committed. Tests may need explicit database cleanup or a separate test database/schema.

To verify business effects downstream of a broker, always observe **committed state** using unique `orderId`/`eventId` values. If assertions run inside a read transaction holding an old snapshot, Awaitility polling can still time out even though the listener committed.

## 19. Isolating via Correlation IDs and Exact Target Assertions

Even with a dedicated broker, a class still runs multiple events. Therefore, every assertion should pinpoint the **exact current event**.

Avoid writing:

```java
// Weak assertion: may match a record from another test.
verify(payments, timeout(10000))
        .requestPayment(any(), any(), any());
```

Or:

```java
// Weak assertion if the database already has earlier rows.
await().until(() -> paymentRepository.count() > 0);
```

Prefer writing:

```java
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();

await()
        .atMost(Duration.ofSeconds(10))
        .untilAsserted(() -> {
            var payment = paymentQuery.findByOrderId(orderId)
                    .orElseThrow();

            assertThat(payment.eventId()).isEqualTo(eventId);
            assertThat(payment.status()).isEqualTo("PENDING");
        });
```

Here `paymentQuery` and `PaymentView` are illustrative business APIs, not default Spring Modulith classes. To verify persistence, use a real database implementation and an appropriate read transaction.

**Principle:** broker/topic/group isolation reduces **input noise**; correlation and business assertions reduce **the risk of wrong conclusions**.

## 20. RabbitMQ: Isolating Vhosts, Exchanges, Queues, and Consumers

In RabbitMQ, consumers do not use Kafka groups/offsets. Messages route via exchanges/bindings into queues; consumers on the same queue can **compete for deliveries**, depending on acknowledgment modes.

Appropriate isolation levels:

| Layer | How to Isolate in RabbitMQ | What to Check |
| --- | --- | --- |
| Broker | Fresh `RabbitMQContainer` per test class/suite | Independent infrastructure |
| Strong namespace | Dedicated virtual host (if admin/setup permissions allow) | Exchanges/queues never collide |
| Routing | Dedicated test exchanges and routing keys | Never routes into production or other tests' queues |
| Delivery | Dedicated queues and consumer ownership | No unintended competing consumers |
| Error path | Dedicated DLX/DLQ with matching bindings | Failing messages reach the right queue with metadata |
| State | Dedicated message IDs + DB fixtures | Never misread another test's effect |

Naming example:

```text
exchange = shop.orders.it.<runId>
queue    = shop.payment.it.<runId>
routing  = order.placed.it.<runId>
dlx      = shop.dlx.it.<runId>
dlq      = shop.payment.dlq.it.<runId>
```

**Do not rely on a shared queue merely because each test creates its own consumer.** In RabbitMQ, multiple consumers on one queue act as **competing consumers**: each message goes to one consumer, not broadcast to all.

If two tests must both receive the same publication, they may need **two separate queues** bound to the exchange. When using auto-delete/exclusive queues, understand lifecycle and connection ownership; do not treat auto-delete as guaranteed cleanup in every failure case.

DLQs and retry queues must also be uniquely named. Changing only the main queue while the DLX still routes to one fixed DLQ lets failing tests bleed into each other.

## 21. Testcontainers Reuse: Faster but Prone to Retaining Unwanted State

Testcontainers supports container reuse or singleton sharing by design. This reduces bootstrap time, yet requires care with message brokers:

- Containers retain topics, offsets, data, and configs from earlier runs unless the broker is reset.
- Fixed topic/group names reuse prior progress unintentionally.
- Parallel test classes or CI jobs may share a broker when runtime configuration permits.
- Poor test cleanup can make a suite pass only in one execution order.

**Do not enable container reuse by default for required CI tests.** If a team adopts reuse, enforce per-run namespaces, cleanup, health checks, disk limits, permissions, and periodic isolation-verification jobs.

A suite using per-class containers may run slower, yet is usually much easier to troubleshoot. Measure speed and stability before optimizing lifecycles.

### Docker Images and Broker Configuration Are Part of the Fixture

Pin the same image version or an approved version range per test policy so two runs do not randomly change behavior after an image update. Ensure Docker runtime availability in CI and sufficient broker resources.

However, **image pinning does not replace isolation**: two tests on the exact same Kafka version sharing a group/topic will still compete for records.

## 22. Parallel Execution: One Lock Cannot Protect Every Process

JUnit 5 can run tests in parallel, and CI can split suites across independent jobs/processes.

If test classes share a broker and mutable namespaces:

- Test A deletes a topic right as B publishes.
- Test B resets A's group offsets.
- Listener A receives B's messages when sharing a group.
- Cleanup in one test truncates another test's database.
- A DLT test receives records belonging to a different case.

Three approaches:

1. **Resource isolation:** dedicated topics, groups, queues, schemas, and IDs; preferred for parallelism.
2. **In-JVM coordination:** use `@ResourceLock` or `@Execution(SAME_THREAD)` when a resource genuinely demands serial execution.
3. **CI-job isolation:** dedicated broker/container or namespace per worker/job.

Example JUnit annotations (when shared resources cannot be avoided):

```java
import org.junit.jupiter.api.parallel.ResourceLock;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;

@ResourceLock("shared-test-broker")
@Execution(ExecutionMode.SAME_THREAD)
class LegacySharedBrokerTests {
    // Tests sharing a common resource inside the same JVM.
}
```

**Limitation:** JUnit resource locks coordinate within the active test engine/process; they **cannot lock** tests in another JVM, another Docker runner, or an independent CI job. When multiple jobs share an external broker, use dedicated namespaces or cross-process coordination.

Running suites sequentially can temporarily mask sharing bugs; a better goal is **making every test order-independent** whenever possible.

## 23. Cleanup: Clean the Right Resources Owned by the Right Test

A test should take responsibility for resources it creates. Safe cleanup strategy:

1. Use prefixes/suffixes to identify test-owned **topics, queues, groups, and schemas**.
2. Close manually created **test consumers/producers** inside `try-with-resources` or lifecycle fixtures.
3. Stop test listener contexts/containers per framework lifecycle.
4. Delete test topics/queues if the broker stays alive and cleanup is configured, **never deleting production names**.
5. Clean database fixtures scoped strictly to the matching schema/tenant/test ID.
6. If cleanup fails, preserve logs and fail the job or rely on managed TTL/reaper policies.

Never run a command like “delete all Kafka topics matching orders” on a shared broker. Before deleting, scope strictly to the **current test run**, especially in parallel CI.

With per-class Testcontainers, stopping the container removes all broker state along with the container when reuse/persistent volumes are disabled. With shared brokers, design topic/group/queue cleanup proactively.

**Never introduce cleanup that causes interference:** for instance, an `@AfterEach` deleting a class-level topic while another method runs concurrently. Clean class-level topics at the right class lifecycle hook, not between concurrent methods.

## 24. Common Mistakes and Fixes

| Mistake | Symptom | Fix |
| --- | --- | --- |
| Using `orders.placed.v1` for all tests | Tests receive unrelated records | Per-class/run dedicated topics |
| Observer sharing app listener's group | One consumer misses records | Dedicated group for observer |
| Fixed group across repeated runs | Old offsets skip test messages | Fresh group; controlled offsets if needed |
| Using UUIDs for events while sharing a mutable DB | False-green tests from old/global rows | DB isolation + exact-ID queries |
| Sharing one DLT for all failure cases | DLT test sees errors from other cases | Dedicated DLT or correlation/probe isolation |
| Relying solely on `@DirtiesContext` | Old Kafka records persist | Isolate broker namespace/lifecycle |
| Using `Thread.sleep(...)` for subscription readiness | Intermittent CI timeouts | Conditional assignment/readiness waits |
| Using `auto.offset.reset=earliest` with an old group | Does not replay as expected | Fresh group or controlled seek/reset |
| Test publishes and asserts `count()>0` | Passes even if publisher broke | Assert `eventId`/`orderId` and payload |
| Using `@Transactional` test expecting Kafka rollback | Messages still exist | Separate transaction tests and broker cleanup |
| Sharing production broker for tests | Data and operational risks | Testcontainers / isolated test environment |
| Reusing containers without namespaces | CI flakiness / lingering offsets | Per-run prefixes, cleanup, disable reuse by default |
| JUnit `@ResourceLock` across multi-job CI | Cross-job races still happen | Dedicated broker or namespace per job |
| Silencing flaky tests with `@Disabled` | False-green required CI | Fix isolation/readiness and run real tests |

A good test must **fail when the component under test is broken** and **never fail solely because unrelated tests run concurrently**.

## 25. Diagnosing Tests That Only Fail in Full-Suite Runs

If `OrderBrokerIsolationTests` passes solo yet times out in the suite:

```mermaid
flowchart TD
    START["Solo PASS, suite FAIL"] --> TOPIC{"Is topic isolated?"}
    TOPIC -->|"No"| FIXT["Use per-class/run topic"]
    TOPIC -->|"Yes"| GROUP{"Are group/observer isolated?"}
    GROUP -->|"No"| FIXG["Create dedicated group; avoid partition contention"]
    GROUP -->|"Yes"| STATE{"Are DB and correlation IDs isolated?"}
    STATE -->|"No"| FIXS["Separate fixtures/queries; check cleanup"]
    STATE -->|"Yes"| READY{"Did consumer receive partition assignment?"}
    READY -->|"No"| FIXR["Wait for assignment; verify provisioning"]
    READY -->|"Yes"| CONTEXT{"Are Spring context and listener config right?"}
    CONTEXT -->|"No"| FIXC["Check context cache, beans, profiles, topic props"]
    CONTEXT -->|"Yes"| ERR["Inspect listener/broker logs, retry/DLT, and timeout"]
```

Investigation checklist:

1. Log the topic name, group, and `eventId` of **the failing test**.
2. Verify which broker/namespace is actually connected via `bootstrap-servers`.
3. Verify the topic was created with the right partition count and listener assignment.
4. Verify no other test consumer shares the same group.
5. Inspect offsets: fresh group or a group with pre-committed offsets?
6. Verify the actual payload carries the right `eventId`, `orderId`, and serialization.
7. Check whether the Spring context was cached and inherited unexpected properties.
8. Check whether DB/cache/mock state leaked from a previous method.
9. Check whether DLT, retries, or background exceptions consumed/delayed the message.
10. Check whether two tests run concurrently in one JVM or two separate CI jobs.

**Raising timeouts alone will never fix an observer placed in the wrong consumer group.** A test can wait for minutes and still receive zero records because the partition belongs to another member.

## 26. Layering Tests to Avoid Real Brokers Everywhere

Good isolation also means **keeping broker infrastructure out of tests that do not need it**.

| Goal | Tool | Real Broker? | Primary Isolation |
| --- | --- | --- | --- |
| Verify domain event → DTO mapping | JUnit/Mockito | No | Fresh object fixtures |
| Verify JSON contract | Jackson/schema fixtures | No | Independent golden fixtures |
| Verify in-module event listener | `@ApplicationModuleTest`/`Scenario` | Not required | Module Spring context/IDs/beans |
| Verify producer emits right bytes | Kafka Testcontainers + observer | Yes | Topic + observer group + `eventId` |
| Verify Kafka consumer wiring | Kafka Testcontainers + listener | Yes | Topic + app group + mock/service state |
| Verify retries/DLT | Broker/error-handler integration | Yes | Main/DLT topics + group + IDs |
| Verify DB idempotency | Database integration | May not need Kafka | Dedicated schema/rows/transactions |
| Verify end-to-end | Broker + DB + use case | Yes | Broker, schema, consumer, IDs, cleanup |
| Verify module architecture | `ApplicationModules.verify()` | No | Static package/dependency analysis |

Unit/contract/module tests should stay fast. Broker integration should verify **properties only a broker can prove**, avoiding duplicating dozens of pure-logic scenarios at Docker cost.

Still, critical producer, consumer, serialization, retry, and idempotency paths need appropriate integration or end-to-end tests based on risk.

## 27. Keeping `ApplicationModules.verify()` Alongside Broker Tests

In the example:

- `payment.internal.OrderPlacedConsumer` depends on `messaging.OrderPlacedMessage`.
- That is the static edge **`payment → messaging`**.
- `OrderPlacedMessage` belongs to the default public API of `messaging`.
- `PaymentRequestService` remains an internal implementation of `payment`.
- Kafka topic or group names are **runtime configuration**, not Java type edges.

JUnit architecture test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void modulesStayWithinBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` checks dependency cycles, internal package access, and declared `allowedDependencies` constraints. It **does not** verify isolated topics/groups, offsets, listener readiness, or broker cleanup.

Conversely, a passing broker integration suite could still illegally access another module's internal repository. That is why an independent architecture test is required.

`@ApplicationModuleTest` and `Scenario` remain valuable for testing event behavior inside a module without pulling in a broker every time. When a test does require a real broker, declare the **isolation boundaries** of both infrastructure and data explicitly.

## 28. CI Quality Gates and Per-Worker Broker Isolation

A pipeline can verify in sequence:

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Required check red"]
    ARCH -->|"Pass"| FAST["Unit + contract + ApplicationModuleTest"]
    FAST -->|"Fail"| BLOCK
    FAST -->|"Pass"| BROKER["Kafka/RabbitMQ integration tests"]
    BROKER -->|"Fail / timeout"| BLOCK
    BROKER -->|"Pass"| DB["DB/idempotency/fault tests"]
    DB -->|"Fail"| BLOCK
    DB -->|"Pass"| READY["Required checks passed"]
```

Example build commands:

```bash
# Maven tests configured by Surefire
./mvnw test

# Maven verify; runs integration tests only if Failsafe/plugins are configured
./mvnw verify

# Gradle verification tasks wired in the project
./gradlew test
./gradlew check
```

**Verify test discovery:** `*IT` classes may not match Maven Surefire's default pattern; if using Maven Failsafe or a Gradle `integrationTest` task, configure the job accordingly and inspect test reports.

For parallel CI workers:

- If using per-job/class Testcontainers, each worker gets its own broker/namespace.
- If using a shared broker, allocate a unique `RUN_ID` per job and test class.
- Groups/queues/DB schemas and DLTs must share the same namespace.
- Never run global cleanup across jobs.
- Provision enough Docker/CI resources for concurrent containers.
- Log topic/group/run IDs on failure for investigation.
- Configure critical jobs as **required status checks**.

Never mark critical integration tests `@Disabled`, skip them via `-DskipTests`/`-x test`, or enable `continue-on-error: true` on required gates. A green pipeline that never ran broker tests **does not prove isolation was achieved**.

## 29. Self-Check Exercises

**Exercise 1.** Tests A and B share a topic, yet their two consumer observers use different group IDs. Are the two tests completely isolated?

**Answer:** No. Offsets/reading progress are separate, yet both groups still see each other's records on the shared topic. Use separate topics or strict correlation filtering; for strong isolation, use both.

**Exercise 2.** `auto.offset.reset=earliest` is set on a group ID that already committed offsets yesterday. Will the consumer definitely read from the start of the log?

**Answer:** No. `earliest` applies only when a group has no valid committed offset; to read from the beginning, use a fresh group or controlled seek/offset reset.

**Exercise 3.** A test sets the observer group to `shop-payment`, matching the application consumer's group. Why does it frequently time out?

**Answer:** Consumers in the same group split partitions, so the observer may not be assigned the partition holding the record. Use a dedicated group for the observer.

**Exercise 4.** `@DirtiesContext` forces Spring Test to create a fresh context. Are old Kafka topics and records deleted?

**Answer:** No. The context is a Spring resource; the broker has an independent lifecycle and storage.

**Exercise 5.** A static `KafkaContainer` is annotated with `@Container` in a test class. Does that mean all methods are completely independent?

**Answer:** No. Methods in the same class share the broker, topic, and group unless further isolation is added. Use unique IDs and manage cleanup/mutable state appropriately.

**Exercise 6.** Two test methods run in parallel, and one deletes the class topic in `@AfterEach`. What can happen?

**Answer:** The other method may still be publishing/consuming and fail. Class-level topics must be cleaned up at the right class lifecycle hook, or per-method topics must have dedicated container/listener setups.

**Exercise 7.** A DLT test always passes because the DLT topic already held an old failing record. What should be fixed?

**Answer:** Use a dedicated test DLT and filter by `eventId`/payload metadata. Never use “DLT has at least one record” as a sufficient assertion.

**Exercise 8.** CI shares one broker across four jobs while using `@ResourceLock("kafka")` in JUnit. Is that enough to stop jobs from colliding?

**Answer:** No. Resource locks only coordinate within the relevant JUnit engine/process. Separate CI jobs need dedicated brokers/namespaces or cross-process coordination.

**Exercise 9.** A Kafka test sends a message cleanly, yet the database assertion passes because `orderId=42` lingered from an earlier test. What should you do?

**Answer:** Generate fresh `orderId`s, query by exact ID, use dedicated database fixtures/namespaces, or perform controlled cleanup; separate topics alone do not solve shared DB state.

**Exercise 10.** An observer test uses the same `JsonDeserializer` as the producer and round-tripping passes. Does that guarantee the wire contract has not drifted unexpectedly?

**Answer:** No. Check raw bytes/golden fixtures or independent consumer contracts instead of letting producer and consumer of the same version validate each other.

**Exercise 11.** A test configures a dedicated Kafka topic, yet one adapter still hardcodes the production name. What are the symptoms?

**Answer:** Listener tests time out because the producer sent to a different topic, or shared production/test environments are affected. Parameterize every related endpoint and assert actual topics.

**Exercise 12.** Why does a passing `ApplicationModules.verify()` not prove broker tests are independent?

**Answer:** `verify()` checks static dependencies; it does not manage Kafka topics, groups, offsets, Docker, DBs, or parallel processes.

## 30. Pre-Merge Checklist

- **Resources:** every test class/suite clearly knows who owns the Kafka/RabbitMQ broker and when resources are created/destroyed.
- **Topics/queues:** test destinations have dedicated namespaces; producers and consumers point to the exact same names.
- **Groups/observers:** app consumers and test observers never share Kafka groups.
- **Offsets/acks:** never expect `earliest` to rewind committed groups; verify readiness and reading progress.
- **Correlation:** every test method creates fresh `eventId`/`orderId` values; all assertions filter exact data.
- **Spring context:** know which beans/listeners are bootstrapped; never treat `@DirtiesContext` as broker cleanup.
- **Database:** business state is isolated via schemas/containers/fixtures or unique IDs and read after commit.
- **Error paths:** DLT/DLQ and retry resources are not improperly shared across scopes.
- **Parallelism:** cleanup never breaks concurrent tests; shared brokers use per-CI-job namespaces.
- **Testcontainers:** Docker, image versions, lifecycles, and reuse policies are controlled.
- **Readiness:** wait conditionally for topic/consumer assignment instead of fixed `Thread.sleep(...)`.
- **Architecture:** `ApplicationModules.verify()` protects module boundaries and `allowedDependencies`.
- **Behavior:** `@ApplicationModuleTest`/`Scenario` alongside broker/database integration cover their intended scopes.
- **CI:** tests are genuinely discovered and executed by runners; failures/timeouts turn required checks red.

**Key takeaway:** Isolating brokers between tests **is not merely spinning up a new container**; it means defining ownership of **brokers, topics/queues, consumer groups, offsets/acks, DLTs, data, and Spring contexts**. With Testcontainers, start with per-class brokers, dedicated topics/groups, per-method correlation keys, and conditional readiness waits. When sharing brokers or running parallel CI, strengthen namespaces and controlled cleanup. Combine this with `ApplicationModules.verify()`, `@ApplicationModuleTest`, database/integration tests, and quality gates so messaging tests remain both stable and capable of catching real bugs.
