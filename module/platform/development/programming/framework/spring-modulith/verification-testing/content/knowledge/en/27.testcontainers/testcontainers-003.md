# Message Broker Containers for Event Flows

## 1. Learning Objectives

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, learners use `ApplicationModules` and dependency rules to verify architectural boundaries; and use `@ApplicationModuleTest`, events, databases, integration, and CI quality gates to prevent invalid dependencies and regressions. The **Testcontainers** chapter adds the ability to verify behavior against real infrastructure.

The lesson **"Message Broker Containers for Event Flows"** focuses on the question:

> How do you verify that an event in Spring Modulith **is actually delivered through Kafka or RabbitMQ**, with the right topic/queue, key, and payload, rather than merely observing the event inside `ApplicationContext`?

We will:

1. Distinguish **Spring application events** from **messages received by a broker**.
2. Choose a Kafka/RabbitMQ Testcontainer based on the contract under test.
3. Provision a Kafka container with Spring Boot `@ServiceConnection` inside `@ApplicationModuleTest`.
4. Use a real Kafka consumer/probe to receive messages and verify the correlation ID.
5. Write condition-based waits instead of `Thread.sleep(...)`.
6. Understand two integration paths: an adapter using `KafkaTemplate` and Spring Modulith event externalization with `@Externalized`.
7. Manage transactions, serialization, topics, idempotency, cleanup, and CI infrastructure.

**Version note:** the primary examples use **Testcontainers Java 2.x**, with `org.testcontainers.kafka.KafkaContainer` and artifact `testcontainers-kafka`. Projects using 1.x must check the corresponding dependencies/packages. The Java examples are reference configurations for a Spring Boot/Spring Modulith application with an appropriate build/BOM; the STEP 4 lesson has not yet run a build or Content QA cycle.

## 2. Three Distinct Event Layers

A messaging flow can have the following milestones:

```mermaid
sequenceDiagram
    participant T as JUnit / Module Test
    participant O as Order module
    participant S as Shipping adapter
    participant K as Kafka broker
    participant C as Kafka consumer / probe

    T->>O: publishEvent(OrderPaid)
    O->>S: Spring ApplicationEvent
    Note over S: Bridge builds key + payload
    S->>K: Kafka producer send(shipping.requests)
    K-->>S: Producer ack (per configuration)
    K->>C: Consumer poll / @KafkaListener
    C-->>T: Probe records ConsumerRecord
    Note over T: Assert topic, key, value, orderId
```

| Milestone | How It Can Be Proven | What It Does Not Automatically Prove |
| --- | --- | --- |
| `ApplicationEventPublisher.publishEvent(...)` called | Service unit/module test and `PublishedEvents` | That the broker received the message. |
| `@EventListener` / `@ApplicationModuleListener` received event | Listener test and business state | That the Kafka producer sent successfully. |
| Producer future completed successfully | Kafka broker acknowledged per producer/`acks` config | That a consumer read or processed the message. |
| Test consumer read the record | Message passed through Kafka and was observed by a consumer | That the production consumer succeeded in business processing. |
| DB/read model updated by consumer | State query observes matching result | That every external system finished. |

Therefore, **`Scenario.andWaitForEventOfType(...)` only observes Spring events**, whereas broker tests require a **consumer/adapter or signal from the real broker**. Never treat `PublishedEvents` as substitute proof for Kafka/RabbitMQ delivery.

### Kafka or RabbitMQ?

| Infrastructure | Core Concepts | Contract to Verify |
| --- | --- | --- |
| **Kafka** | Topic, partition, record key, consumer group, offset | Correct topic, correlation key, serializer, consumer reads record, partition/offset behavior. |
| **RabbitMQ (AMQP)** | Exchange, routing key, binding, queue, consumer acknowledgment | Message routed to right queue, payload, publisher confirms / consumer behavior. |

The two brokers have different semantics. **A Kafka topic is not equivalent to a RabbitMQ queue**; do not apply offset or partition assertions directly to RabbitMQ.

## 3. When Does a Module Test Need a Broker Container?

| Test Case | Needs Broker Container? | Why |
| --- | --- | --- |
| `ApplicationModules.verify()` | **No** | Only verifies module structure and package dependencies. |
| Pure Java business rules | **No** | Unit tests suffice and run much faster. |
| Service publishing `OrderPaid` inside Spring context | **Usually no** | `@ApplicationModuleTest` + `PublishedEvents`/`Scenario` suffice. |
| Adapter builds right key and payload before calling producer | **Not necessarily** | Can mock the producer to test data transformation. |
| Real Kafka producer acknowledged by broker | **Yes** | Must verify broker, serializer, topic, and connectivity. |
| Kafka consumer deserialization and record handling | **Yes** | Needs real broker, consumer group, offsets, and serialization. |
| RabbitMQ exchange/queue binding | **Yes** | A fake does not prove routing/binding correctness. |
| Outbox/registry and full event flow retries | **Often yes** (broker + DB) | Must verify both durable transactions and message delivery. |

**Rule of thumb:** containers should only cover **risks that fakes/mocks cannot catch**. Do not start Kafka in every `@ApplicationModuleTest` when the test does not traverse the broker.

## 4. `@ApplicationModuleTest` Scope Does Not Change Because of a Container

Suppose:

```text
com.acme
├── Application.java
├── order/
│   ├── OrderPaid.java           # Public Spring event contract
│   └── OrderService.java
└── shipping/
    ├── ShippingKafkaBridge.java
    ├── ShippingService.java
    └── ShippingBrokerModuleTests.java
```

`@ApplicationModuleTest` defaults to booting the **module containing the test class** (`STANDALONE`). When testing inside `com.acme.shipping`, the `ShippingKafkaBridge` bean is bootstrapped; the `order` module does not need its real services started if the test constructs `OrderPaid` directly.

The `DIRECT_DEPENDENCIES` and `ALL_DEPENDENCIES` modes only add modules along the **dependency graph of the module under test**. They do not automatically start downstream modules that consume events in the reverse direction.

**Testcontainers creates real Kafka/RabbitMQ infrastructure**; it does not inject Spring beans from other modules into the context.

### Architecture Diagram

```mermaid
flowchart TD
    A["@ApplicationModuleTest: shipping"] --> B["ShippingKafkaBridge bean"]
    A --> C["BrokerProbe (test-only bean)"]
    A --> D["KafkaContainer via @ServiceConnection"]
    E["OrderPaid: order public API"] --> B
    B -->|"KafkaTemplate send"| D
    D -->|"@KafkaListener receives record"| C
    C --> F["JUnit assertion: ID/key/value"]
    A --> G["ApplicationModules.verify() is an independent test"]
```

Importing `OrderPaid` from the `order` module's API does not mean the shipping test must boot every bean in `order`. Avoid depending on `com.acme.order.internal.*`; Spring Modulith treats the root package as the default API, while other subpackages must be exposed via named interfaces if meant to be shared APIs.

## 5. Dependencies for Kafka Testcontainers

Maven example for an application using Spring Boot and Spring Modulith BOMs with compatible versions:

```xml
<!-- Spring Kafka client, producer, consumer, and KafkaAdmin. -->
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>

<!-- Spring Boot + Spring Modulith testing. -->
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
</dependency>

<!-- Testcontainers Java 2.x. -->
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-kafka</artifactId>
    <scope>test</scope>
</dependency>
```

Spring Boot 4.x projects can use Boot's corresponding Kafka starter instead of declaring `spring-kafka` directly. **Do not use incompatible Kafka client versions simultaneously**; let your project's BOM/plugins manage versions. The snippet above does not replace a full application `pom.xml`.

With Gradle (Groovy DSL):

```groovy
dependencies {
    implementation 'org.springframework.kafka:spring-kafka'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:testcontainers-kafka'
}
```

### Distinguishing APIs by Testcontainers Version

| Component | Testcontainers 1.x or Legacy API | Testcontainers 2.x in This Lesson |
| --- | --- | --- |
| Kafka artifact | `org.testcontainers:kafka` | `org.testcontainers:testcontainers-kafka` |
| Apache Kafka container | Legacy classes existed in `org.testcontainers.containers` in earlier versions | `org.testcontainers.kafka.KafkaContainer` |
| Confluent Kafka image | Choose container matching the image | `org.testcontainers.kafka.ConfluentKafkaContainer` |
| JUnit Jupiter extension | `org.testcontainers:junit-jupiter` | `org.testcontainers:testcontainers-junit-jupiter` |

Use `KafkaContainer` with `apache/kafka` or `apache/kafka-native` images; if using `confluentinc/cp-kafka`, select `ConfluentKafkaContainer` per Testcontainers documentation. Do not mix incompatible container types and images.

**Lesson example:** `new KafkaContainer("apache/kafka-native:3.8.0")`. In real projects, pin an image/version verified by CI and compatible with your Kafka client.

## 6. Input Event and Kafka Sending Bridge

To illustrate the **broker flow** without requiring a second database/transaction manager, the primary example uses a plain `@EventListener` to forward a Spring event as a Kafka record. This tests **delivery to the broker**; later sections cover the `@ApplicationModuleListener` and `@Externalized` variants.

### 6.1. Public Event of the Order Module

File `src/main/java/com/acme/order/OrderPaid.java`:

```java
package com.acme.order;

import java.util.UUID;

public record OrderPaid(UUID orderId) {}
```

### 6.2. Adapter Inside the Shipping Module

File `src/main/java/com/acme/shipping/ShippingKafkaBridge.java`:

```java
package com.acme.shipping;

import com.acme.order.OrderPaid;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class ShippingKafkaBridge {

    private static final Logger log =
            LoggerFactory.getLogger(ShippingKafkaBridge.class);

    private static final String TOPIC = "shipping.requests";

    private final KafkaTemplate<String, String> kafka;

    ShippingKafkaBridge(KafkaTemplate<String, String> kafka) {
        this.kafka = kafka;
    }

    @EventListener
    public void whenOrderPaid(OrderPaid paid) {
        String id = paid.orderId().toString();

        // String format purely to illustrate transport in this lesson.
        String payload = "SHIPMENT_REQUESTED|" + id;

        kafka.send(TOPIC, id, payload)
                .whenComplete((ack, error) -> {
                    if (error != null) {
                        log.error("Kafka send failed: orderId={}", id, error);
                    }
                });
    }
}
```

**Boundaries of this example:**

- `ApplicationEventPublisher.publishEvent(new OrderPaid(id))` triggers the Spring `@EventListener`.
- `KafkaTemplate.send(...)` sends **asynchronously** and returns a future; the listener method can return before the broker acknowledges.
- `TOPIC` is the Kafka topic, `id` is the record key, and payload is a test string.
- The callback logs send failures, but **does not implement durable retry/outbox**. This illustrates broker communication, not crash-safe delivery guarantees.
- Production should use versioned payload schemas (JSON, Avro, Protobuf, etc.) and proper retry/idempotency mechanisms rather than custom string formatting.

**Why not use `@ApplicationModuleListener` yet?** That annotation runs after commit and in a separate transaction. A Kafka-only example does not assume a `PlatformTransactionManager` is configured. To test after-commit/registry behavior, add appropriate transactional infrastructure—such as a database Testcontainer—and use `Scenario.publish(...)` as a committed stimulus.

## 7. Provisioning the Kafka Broker as a Spring Bean

Spring Boot supports Testcontainers `@ServiceConnection`. When the container is a Spring bean inside `@TestConfiguration`, Kafka's lifecycle is managed alongside the Spring `ApplicationContext`, aligning cleanly when test contexts are cached across classes.

File `src/test/java/com/acme/shipping/KafkaBrokerTestConfig.java`:

```java
package com.acme.shipping;

import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.kafka.annotation.EnableKafka;
import org.springframework.kafka.config.TopicBuilder;
import org.testcontainers.kafka.KafkaContainer;

@TestConfiguration(proxyBeanMethods = false)
@EnableKafka
class KafkaBrokerTestConfig {

    @Bean
    @ServiceConnection
    KafkaContainer kafkaBroker() {
        return new KafkaContainer("apache/kafka-native:3.8.0");
    }

    @Bean
    NewTopic shippingRequestsTopic() {
        return TopicBuilder.name("shipping.requests")
                .partitions(1)
                .replicas(1)
                .build();
    }

    @Bean
    BrokerProbe brokerProbe() {
        return new BrokerProbe();
    }
}
```

**Explanation:**

1. `@TestConfiguration` keeps broker configuration in test scope without replacing production config.
2. `KafkaContainer` belongs to the Testcontainers Java 2.x package and runs a single Kafka node for tests.
3. `@ServiceConnection` lets Spring Boot generate `KafkaConnectionDetails` and configure bootstrap servers; no hardcoded `localhost:9092`.
4. `@Bean NewTopic` uses Spring Kafka's `KafkaAdmin` to create the topic with one partition and replication factor 1 for the single-node container.
5. `@EnableKafka` enables `@KafkaListener` processing for the probe in the next section.
6. `BrokerProbe` is a **test-only bean**, not a real business consumer.

A single-node broker with one partition suits testing the **basic record path**. It does not verify multi-node cluster fault tolerance, complex rebalancing, or production replication.

**Do not call `kafkaBroker().start()` inside the bean method.** Spring Boot manages the container bean's lifecycle. `@Testcontainers`/`@Container` are also unnecessary when using container beans this way.

## 8. Building a Real Kafka Consumer Probe

The test must observe the message **after it passes through the broker**. We declare a `@KafkaListener` in the test to receive `ConsumerRecord<String,String>` and store it in a thread-safe collection.

File `src/test/java/com/acme/shipping/BrokerProbe.java`:

```java
package com.acme.shipping;

import java.util.Optional;
import java.util.UUID;
import java.util.concurrent.ConcurrentLinkedQueue;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.springframework.kafka.annotation.KafkaListener;

class BrokerProbe {

    private final ConcurrentLinkedQueue<ConsumerRecord<String, String>>
            received = new ConcurrentLinkedQueue<>();

    @KafkaListener(
            topics = "shipping.requests",
            groupId = "shipping-probe-${random.uuid}")
    public void onMessage(ConsumerRecord<String, String> record) {
        received.add(record);
    }

    Optional<ConsumerRecord<String, String>> findFor(UUID orderId) {
        String id = orderId.toString();

        return received.stream()
                .filter(record -> id.equals(record.key()))
                .findFirst();
    }

    void discardFor(UUID orderId) {
        String id = orderId.toString();
        received.removeIf(record -> id.equals(record.key()));
    }
}
```

`groupId` uses Spring Boot's `${random.uuid}` property placeholder so each test context gets a distinct consumer group. The Java string literal in the code block above does not need escaping for `$`; Spring resolves it when creating the Kafka listener.

**Why `ConcurrentLinkedQueue`?**

- The consumer listener executes on a Spring Kafka thread, distinct from the JUnit thread.
- The test reads the queue on its own thread, requiring a thread-safe data structure.
- Records are matched by `orderId`/Kafka key so tests don't pick up other tests' messages.
- `discardFor(orderId)` clears only that test's records without erasing messages from parallel tests.

**Important:** this test consumer observes **records at Kafka**, not a production consumer. To verify that a business consumer committed to a DB, write a test with the real production consumer and corresponding state query.

### Serializer/Deserializer for the String Example

We use `KafkaTemplate<String,String>` and `ConsumerRecord<String,String>`, so configure String producer/consumer serializers. Without them, consumers may receive `byte[]` or producers may fail to serialize values properly.

```properties
spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer
spring.kafka.producer.value-serializer=org.apache.kafka.common.serialization.StringSerializer

spring.kafka.consumer.key-deserializer=org.apache.kafka.common.serialization.StringDeserializer
spring.kafka.consumer.value-deserializer=org.apache.kafka.common.serialization.StringDeserializer
spring.kafka.consumer.auto-offset-reset=earliest
```

In the test below, these properties are declared via `@TestPropertySource` to avoid modifying production config files. `auto-offset-reset=earliest` prevents a new consumer group from missing records that arrive before partition assignment completes; it **does not create an exactly-once guarantee**.

## 9. End-to-End Module Test at the Kafka Boundary

File `src/test/java/com/acme/shipping/ShippingBrokerModuleTests.java`:

```java
package com.acme.shipping;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;

import com.acme.order.OrderPaid;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.TestPropertySource;

@ApplicationModuleTest
@Import(KafkaBrokerTestConfig.class)
@TestPropertySource(properties = {
    "spring.kafka.producer.key-serializer="
            + "org.apache.kafka.common.serialization.StringSerializer",
    "spring.kafka.producer.value-serializer="
            + "org.apache.kafka.common.serialization.StringSerializer",
    "spring.kafka.consumer.key-deserializer="
            + "org.apache.kafka.common.serialization.StringDeserializer",
    "spring.kafka.consumer.value-deserializer="
            + "org.apache.kafka.common.serialization.StringDeserializer",
    "spring.kafka.consumer.auto-offset-reset=earliest"
})
class ShippingBrokerModuleTests {

    @Autowired ApplicationEventPublisher events;
    @Autowired BrokerProbe probe;

    @Test
    void sendsShipmentRequestThroughRealKafka() {
        UUID orderId = UUID.randomUUID();

        try {
            // WHEN: a Spring application event is published.
            events.publishEvent(new OrderPaid(orderId));

            // THEN: wait for a real RECORD from the test Kafka consumer.
            await().atMost(Duration.ofSeconds(12))
                    .untilAsserted(() -> {
                        var observed = probe.findFor(orderId);

                        assertThat(observed).isPresent();

                        var record = observed.orElseThrow();
                        assertThat(record.topic())
                                .isEqualTo("shipping.requests");
                        assertThat(record.key())
                                .isEqualTo(orderId.toString());
                        assertThat(record.value())
                                .isEqualTo(
                                        "SHIPMENT_REQUESTED|" + orderId);
                    });
        } finally {
            // Clean up only in-memory data for this orderId.
            probe.discardFor(orderId);
        }
    }
}
```

**What this test proves:**

- `@ApplicationModuleTest` boots the `shipping` module and `ShippingKafkaBridge` adapter.
- Spring Boot provisions a Kafka container and creates the topic via `KafkaAdmin`.
- The `OrderPaid` Spring event triggers the adapter.
- The producer serializes key/value and sends to a real Kafka topic.
- The consumer probe **receives the record from the broker**, finding the matching `orderId`.
- Payload and topic match the contract within a finite timeout.

**What this test does not prove:**

- That a source transaction / `AFTER_COMMIT` completed, since the example uses a standard `@EventListener`.
- That the production consumer processed logic or updated a DB.
- That there are no duplicate messages or retries after the assertion moment.
- Crash/restart durability or end-to-end exactly-once semantics.

### Why Use Awaitility Here Instead of `Scenario.andWaitForEventOfType`?

`Scenario.andWaitForEventOfType(...)` waits for a **Spring application event**, whereas our requirement is that **the record actually appeared in Kafka**. `BrokerProbe` is the broker observation source, so `Awaitility.untilAsserted(...)` waiting on the probe condition is appropriate.

In a module test that has a transaction manager, you could use `Scenario.stimulate(...)` and `andWaitForStateChange(...)` to poll probe state, but **there is no need to force `Scenario`** into a broker test just for extra DSL. The goal is to wait on the **exact signal of the contract**.

## 10. Avoiding Race Conditions When the Consumer Starts Slowly

A subtle failure mode:

1. The test publishes `OrderPaid` right after context startup.
2. The Kafka producer sends the message before the probe's consumer group is assigned partitions.
3. A consumer with default `auto.offset.reset=latest` skips older records on initial group join.
4. The test times out even though the broker stored the message.

Design practices:

- Declare topics via `NewTopic` and let `KafkaAdmin` finish bootstrapping.
- Use a dedicated group for the test context, never the production consumer group.
- With a fresh group, `auto-offset-reset=earliest` reads previously sent records; **always filter by correlation ID**.
- If you must verify **the consumer is ready before sending**, check partition assignment or use Spring Kafka container listener readiness.
- Do not fix races with `Thread.sleep(2000)`; on CI that may still be insufficient.

Some checks only need to read any matching record within the wait window. Tests verifying offsets, partitions, or consumer group rebalances must configure explicit assignment/seek and stricter isolation.

## 11. Production Scenario: From `@ApplicationModuleListener` to the Broker

The primary example uses `@EventListener` to keep test infrastructure minimal. In Spring Modulith applications, many teams choose to publish events **after commit** to avoid sending messages from a business transaction that ultimately rolls back.

An alternative adapter:

```java
@Component
class ShippingKafkaBridge {

    private final KafkaTemplate<String, String> kafka;

    ShippingKafkaBridge(KafkaTemplate<String, String> kafka) {
        this.kafka = kafka;
    }

    @ApplicationModuleListener
    public void whenOrderPaid(OrderPaid paid) {
        String id = paid.orderId().toString();

        // Broker sending must include appropriate failure handling/retry.
        kafka.send("shipping.requests", id,
                "SHIPMENT_REQUESTED|" + id);
    }
}
```

**This is a replacement variant** for the `@EventListener` in Section 6; do not register both beans simultaneously to avoid duplicate sends.

Properties of `@ApplicationModuleListener`:

- The listener triggers **after the event-publishing transaction commits**;
- Executes asynchronously and in its own transaction;
- Requires a transaction manager / transactional infrastructure in the test context;
- If sending to Kafka via an async API and returning immediately, **listener completion does not automatically prove the broker acknowledged the record**.

If the goal is durable tracked publication, configure Spring Modulith's **Event Publication Registry** alongside a retry/resubmission strategy and consider how the bridge signals completion after producer acknowledgment. A broker Testcontainer is only one link; it does not replace a database/event registry when durability is required.

### With `Scenario.publish(...)`

When the module test has an appropriate transaction manager:

```java
scenario.publish(new OrderPaid(orderId))
        .andWaitForStateChange(
                () -> probe.findFor(orderId),
                java.util.Optional::isPresent)
        .andVerify(found -> {
            var record = found.orElseThrow();
            assertThat(record.key()).isEqualTo(orderId.toString());
        });
```

`probe` is the test bean from Section 8. This snippet uses `Scenario` to emit the stimulus **in a new transaction** and poll the **broker result** via the probe rather than waiting on the incoming Spring event. It only runs in a context configured with proper transactional infrastructure and requires cleaning up the probe by ID.

Do not put `Scenario.publish` into a Kafka-only test lacking a `PlatformTransactionManager` and conclude the Kafka container is broken when the test fails to boot.

## 12. Spring Modulith `@Externalized`: No Custom Bridge Needed

Spring Modulith supports externalizing selected domain events via artifacts:

- `spring-modulith-events-kafka` for Kafka;
- `spring-modulith-events-amqp` for AMQP/RabbitMQ;
- `spring-modulith-events-jms` for JMS;
- Other modules depending on the framework version.

Example externalized event:

```java
package com.acme.shipping;

import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("shipping.requests")
public record ShipmentRequested(UUID orderId, String serviceLevel) {}
```

When the application configures `spring-modulith-events-kafka` and publishes `ShipmentRequested` within an appropriate transactional flow, the externalization mechanism picks up the event and forwards it to the `shipping.requests` Kafka topic. Events not annotated with `@Externalized` do not automatically become broker messages merely because a `KafkaContainer` is present.

**This is an alternative design** to `ShippingKafkaBridge` in Section 6. Enabling both framework externalization and a custom adapter sending the same event will easily produce **double publications**; pick a single owner for externalizing the event.

### Distinguishing Internal Events and Externalized Events

| Characteristic | Spring `ApplicationEventPublisher` | Spring Modulith `@Externalized` |
| --- | --- | --- |
| Scope | Application's `ApplicationContext` | Broker outside the application |
| Triggering API | `publishEvent(event)` | Still starts with an appropriate domain event |
| Event selection | Spring listeners matching the type | Externalization mechanism selects annotated/configured types |
| Required test infrastructure | Spring context | Spring context + real Kafka/RabbitMQ |
| Appropriate assertions | `PublishedEvents`, `Scenario` | Consumer/queue/broker state and payload |
| Failure/retry | Depends on listener and transaction | Depends on event publication infrastructure and recovery config |

Spring Modulith supports routing targets. For example, deriving a routing key from `orderId` in the annotation looks like:

```java
@Externalized("shipping.requests::#{orderId()}")
public record ShipmentRequested(UUID orderId) {}
```

With Kafka, the routing target maps to the **topic**, and the routing key maps to the **record key** via the externalizer. Check the exact expression syntax supported in your Spring Modulith version and configure serializers/key conversion before production use.

**Never assume `@Externalized` converts every message into an identical JSON format across versions.** Tests should verify the actual serializer, payload schema, headers, and contract version.

## 13. Serialization: Strings, JSON, Avro, and Schemas

The `"SHIPMENT_REQUESTED|<orderId>"` demo merely makes transport visible. Real systems require an agreed-upon format on both sides.

Example JSON contract:

```json
{
  "eventId": "77777777-7777-4777-8777-777777777777",
  "orderId": "11111111-1111-4111-8111-111111111111",
  "eventType": "SHIPMENT_REQUESTED",
  "schemaVersion": 1
}
```

Assertions should check:

- **Key:** business key `orderId` or an intentional partitioning key.
- **Payload:** fields, numeric/UUID types, required values, and semantic version.
- **Headers:** content type, trace/correlation ID, schema version if present.
- **Topic/exchange:** physical route name must match the configured contract.
- **Deserializer:** a test consumer may receive `byte[]` if the matching serializer/deserializer isn't configured.

For JSON, parse the payload with a JSON parser and assert individual fields rather than relying on `contains(orderId.toString())`, as the string could appear in another field. For Avro/Protobuf, use compatible schemas and decoders.

**Message identity:** giving each record its own ID (`eventId`) helps deduplication. `orderId` is a correlation ID, yet multiple distinct events can share an `orderId`; when individual publications must be distinguished, include a dedicated event ID.

## 14. RabbitMQ Testcontainer: Variant for AMQP Flows

For systems using RabbitMQ, Testcontainers Java 2.x provides the `testcontainers-rabbitmq` artifact and `org.testcontainers.rabbitmq.RabbitMQContainer` class.

Additional/replacement dependencies instead of Kafka:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>testcontainers-rabbitmq</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-testcontainers</artifactId>
    <scope>test</scope>
</dependency>
```

Spring-managed RabbitMQ test configuration:

```java
package com.acme.shipping;

import org.springframework.amqp.core.Queue;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.testcontainers.rabbitmq.RabbitMQContainer;

@TestConfiguration(proxyBeanMethods = false)
class RabbitBrokerTestConfig {

    @Bean
    @ServiceConnection
    RabbitMQContainer rabbitBroker() {
        return new RabbitMQContainer("rabbitmq:4.1-management");
    }

    @Bean
    Queue shippingRequestsQueue() {
        return new Queue("shipping.requests", false);
    }
}
```

Spring Boot generates Rabbit connection details from the typed container; Spring AMQP infrastructure can declare the queue via `RabbitAdmin` when appropriately configured/auto-configured.

Example adapter sending via the **default exchange**, with the routing key as the queue name:

```java
rabbitTemplate.convertAndSend(
        "shipping.requests", "SHIPMENT_REQUESTED|" + orderId);
```

Here `rabbitTemplate` is a `RabbitTemplate` injected into the bean/module test. To verify the message **passed through RabbitMQ**, use a test `@RabbitListener(queues = "shipping.requests")` with a thread-safe probe or a real queue consumer, then assert the payload.

If production uses **custom exchanges and bindings**, declare the matching `Exchange`/`Queue`/`Binding`; a message accepted by the broker is not guaranteed to reach the right queue if bindings or routing keys are misconfigured.

**Note:** `spring-modulith-events-amqp` uses framework routing targets, which is not identical to manually calling `rabbitTemplate.convertAndSend(queueName, payload)`. Write tests matching the infrastructure production code actually uses.

## 15. Never Use `Thread.sleep` to Wait for a Broker

Anti-pattern:

```java
events.publishEvent(new OrderPaid(orderId));
Thread.sleep(2_000);
assertThat(probe.findFor(orderId)).isPresent();
```

If the consumer takes 2.5 seconds to receive a partition assignment, the test fails even though the code is correct. If 10 ms was enough, the test wastes time. If the producer threw an exception, sleeping longer accomplishes nothing.

Correct:

```java
events.publishEvent(new OrderPaid(orderId));

await().atMost(Duration.ofSeconds(12))
        .untilAsserted(() ->
                assertThat(probe.findFor(orderId)).isPresent());
```

The condition must be meaningful. `probe.findFor(orderId)` checks a **record from the broker**, not just a flag set before the producer sent anything.

When you need to verify the production consumer updated the database:

```java
await().atMost(Duration.ofSeconds(12))
        .untilAsserted(() ->
                assertThat(shipments.findStatus(orderId))
                        .contains("READY"));
```

In this snippet, `shipments` is a repository provided by the application; do not assume it exists in a Kafka-only test. When DB transactions/consumer handlers are the focus, pair with the matching database Testcontainer and clean up committed data.

## 16. Transactions, Retries, and Broker Semantics

Broker tests must set realistic expectations:

### 16.1. Producer Acknowledgment Is Not Consumer Success

A Kafka producer future succeeding under `acks` proves the broker acknowledged the producer record under current settings. It **does not prove a consumer read it**, let alone that a consumer transaction/DB committed.

### 16.2. Distinguishing Spring Listeners and Broker Listeners

- `@EventListener`: receives Spring application events, synchronous by default.
- `@ApplicationModuleListener`: transactional, after commit, asynchronous, new transaction.
- `@KafkaListener`: receives Kafka records from the broker; offset acknowledgment and consumer groups are independent of the publisher's transaction.
- `@RabbitListener`: receives AMQP deliveries; acknowledgment/requeue follows Rabbit configuration.

These annotations are not interchangeable.

### 16.3. At-Least-Once Delivery and Idempotency

With producer retries, consumer redeliveries, outbox republishing, or transient network errors, an event may be processed more than once. **A passing `await(...).untilAsserted(...)` does not prove end-to-end exactly-once processing.**

If the application stores shipments by `orderId`, use unique business keys/constraints, idempotent upserts, and/or a dedup table keyed by `eventId`. Add a test deliberately replaying the same event and assert the DB does not accumulate duplicate side effects.

### 16.4. Ordering

Kafka preserves ordering within **a single partition**, not across a multi-partition topic or across consumer groups. Record keys are critical for partitioning. RabbitMQ has different ordering/ack semantics, and redeliveries can alter observed order.

If a contract requires A before B, model causal relationships or per-aggregate versions/sequences; do not verify ordering via timestamps across two threads.

### 16.5. Event Publication Registry

Spring Modulith's Event Publication Registry tracks publications for transactional event listeners **when persistence is configured**. It does not appear automatically just because a project adds a Kafka Testcontainer. Moreover, marking a publication completed reflects externalizer/listener completion by design, without automatically guaranteeing every downstream consumer succeeded.

Realistic recovery scenarios often need **both container types**:

- Database (holding domain state, publications/outbox);
- Kafka/RabbitMQ (where records are distributed).

Separate broker happy-path tests from failure/retry/resubmission tests for easier diagnostics.

## 17. Lifecycle, Test Isolation, and CI

There are at least three distinct scopes:

| Component | Lifecycle | What Needs Management |
| --- | --- | --- |
| Kafka/RabbitMQ container | Spring context or JUnit extension | Start/stop and proper context caching. |
| Consumer probe | Test bean in Spring context | Queue/memory, correlation IDs, group IDs. |
| Messages written to broker | Container's topics/queues | Offsets, consumer groups, retained messages, parallel tests. |
| Database/outbox (if present) | Dedicated datasource | Transactions, migrations, data cleanup. |
| Async listeners | Threads/executors | Completion, errors, retries, avoiding bleed into later tests. |

### Why Prefer Spring-Managed Containers?

Spring TestContext can **cache `ApplicationContext`** across multiple test classes. A `static @Container` stopped by a JUnit extension at the end of a test class while cached Spring clients still point to the stopped broker can break the next test.

`@TestConfiguration @Bean @ServiceConnection` ties broker lifetime to the Spring context. However, a reused broker **retains messages/offsets**, so you must still filter by ID and use isolated groups/namespaces.

### Running in Parallel

- Never reuse fixed correlation IDs.
- Probe consumer groups must avoid competing for partitions with production consumers or probes from other contexts.
- Never call a global `probe.clear()` while another test is reading the queue; clean up by ID.
- When multiple tests share a topic, assert only against the current test's key/`eventId`.
- When a test explicitly requires a completely clean topic, create a topic per suite/test context or use a dedicated container rather than deleting a topic used by other tests.
- For inherently global broker state that cannot be isolated, apply test serialization / `@ResourceLock` with justification.

### CI

- Runners must have a Docker-compatible runtime and permission to pull/start containers.
- Pin `apache/kafka-native:3.8.0` or a project-approved tag; never use `latest`.
- Provision adequate CPU/RAM/disk for brokers; Kafka can consume more resources than pure Java tests.
- Avoid exposing unnecessary public broker ports; `@ServiceConnection` uses dynamic mapped ports.
- Never grant a production Docker socket to jobs running untrusted code.
- Avoid infinite retries to mask flaky tests; archive producer/consumer and container logs on failure.
- Separate architecture checks, brokerless module tests, and broker integration tests to balance speed and risk coverage.

## 18. Common Errors

| Symptom | Possible Cause | Diagnostic Steps |
| --- | --- | --- |
| `Could not find a valid Docker environment` | Missing container runtime or insufficient permissions | Check Docker/runner setup. |
| Kafka container fails to start | Bad image tag, registry network, resource limit | Check logs, image version, CPU/RAM. |
| Spring still connects to `localhost:9092` | `@ServiceConnection` not imported/applied | Check test config and bootstrap servers. |
| `No qualifying bean of type KafkaTemplate` | Missing `spring-kafka` or excluded auto-config | Check dependencies and `KafkaAutoConfiguration`. |
| Topic does not exist | `NewTopic` not declared / `KafkaAdmin` not running | Check topic bean, admin logs, broker metadata. |
| Producer logs success but probe times out | Consumer unassigned, wrong deserializer, wrong group/offset | Check `auto-offset-reset`, assignment, group ID, serializers. |
| Probe receives `[B@...` or cast error | Default value deserializer is not String | Configure `StringDeserializer`/converter matching payload. |
| Spring event test passes yet broker test fails | Only published internal event or adapter didn't run | Check bridge, externalization config, and broker send. |
| Event reaches broker yet business consumer doesn't update DB | Consumer error, transaction rollback, wrong business rule | Check `@KafkaListener`/`@RabbitListener` logs and DB state. |
| Test passes alone yet fails in suite | Context cache, group collision, stale topic, shared probe state | Dedicated groups/IDs, Spring-managed lifecycle. |
| Duplicate effects after retry | Consumer lacks idempotency or dedup | Unique key, `eventId`, retry tests. |
| Random CI timeouts | Slow broker startup/consumer assignment or scarce resources | Check readiness, logs, resource metrics, grounded deadlines. |

### Layer-by-Layer Diagnostic Procedure

1. **Container:** Did the broker start and become ready?
2. **Connection:** Is `KafkaTemplate`/`RabbitTemplate` connecting to the container?
3. **Destination:** Do the topic, exchange/queue/binding exist with exact names?
4. **Publisher:** Did the Spring event enter the bridge/externalizer? Any exceptions or failed futures?
5. **Serialization:** Do keys/values use compatible serializers/deserializers?
6. **Consumer:** Did the listener subscribe/get assigned partitions or bind the queue properly?
7. **Correlation:** Does the record match the test's `orderId`/`eventId`?
8. **Business state:** If a DB commit is required, did the test query via an independent repository?
9. **CI isolation:** Are other tests competing for the consumer group, deleting queues, or shifting offsets?

Never crank up timeouts indefinitely before pinpointing the failing layer.

## 19. Quality Gate: Architecture and Broker Behavior Are Two Separate Checks

Architecture is checked with:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` is the project's Spring Boot application class; replace it with the actual class.

`ApplicationModules.verify()` detects cyclic dependencies, internal package access, and violated module dependency rules. It does **not** prove Kafka received `ShipmentRequested`.

Conversely, the consumer probe might receive the message properly even while the `shipping` module illegally depends on `com.acme.order.internal.*`. Thus, keep both check layers in CI.

```mermaid
flowchart LR
    A["Commit / PR"] --> B["Unit tests"]
    B --> C["ApplicationModules.verify()"]
    C --> D["@ApplicationModuleTest, Spring events"]
    D --> E["Kafka/RabbitMQ Testcontainer integration"]
    E --> F["DB / registry recovery tests if needed"]
    F --> G["Quality gate PASS"]
```

### Acceptance Checklist

- [ ] Clearly identified whether the target is a Spring event, broker record, or downstream state.
- [ ] Broker chosen to match production technology: Kafka or RabbitMQ.
- [ ] Testcontainers, Spring Boot, and Spring Kafka/AMQP dependencies are compatible.
- [ ] `@ApplicationModuleTest` placed in the module owning the bridge/listener under test.
- [ ] `@ServiceConnection` supplies connection details; no hardcoded `localhost:9092`/`5672`.
- [ ] Topics/queues/bindings declared and ready before the stimulus.
- [ ] Serializers/deserializers match the payload contract.
- [ ] Probe is a consumer **through the real broker**, not a mocked `KafkaTemplate`.
- [ ] Waits use conditions and finite timeouts, never `Thread.sleep`.
- [ ] Correlation IDs/business keys and matchers prevent picking up wrong messages.
- [ ] Consumer groups/offsets and context caching follow proper lifecycles.
- [ ] Manual bridge and `@Externalized` are not both active to double-send.
- [ ] When after-commit is needed, proper transaction manager/registry configuration exists.
- [ ] When DB state is needed, database integration tests and cleanup exist.
- [ ] Idempotency verified when messages may be re-emitted or redelivered.
- [ ] Architecture test `ApplicationModules.verify()` continues running independently of Docker.

## 20. Practice Exercises

1. **Distinguishing layers:** Does a `PublishedEvents` test receiving `OrderPaid` prove Kafka received a record? What additional observation is required?
2. **Module scope:** Why should a Kafka bridge test live in `com.acme.shipping` if the bridge belongs to that module?
3. **Kafka dependencies:** Write the Testcontainers 2.x artifact name and exact import for the Apache Kafka container.
4. **Provisioning:** Create a `@TestConfiguration` with `@Bean @ServiceConnection KafkaContainer` and a single-partition `NewTopic`.
5. **Serializers:** The producer sends a `String`, yet the consumer receives `byte[]`. Which properties must be fixed?
6. **Probe:** Write a `@KafkaListener` storing `ConsumerRecord<String,String>` in a thread-safe structure and searching by `orderId`.
7. **Sleepless waiting:** Use Awaitility to wait until the probe has a record with the right ID, asserting topic/key/value within a finite deadline.
8. **Consumer readiness:** Why can a new group with `auto-offset-reset=latest` miss records sent before partition assignment? What ways reduce that risk?
9. **@ApplicationModuleListener:** When switching the bridge from `@EventListener` to `@ApplicationModuleListener`, what must be added for transactions and event publication/retry?
10. **Externalization:** Annotate an event with `@Externalized("shipping.requests")`. Why shouldn't you keep a custom bridge sending the same event?
11. **RabbitMQ:** Create a `RabbitMQContainer`, a `shipping.requests` queue, and send via `RabbitTemplate` through the default exchange. What extra beans are needed for a custom exchange?
12. **Ordering:** Does Kafka guarantee ordering across all partitions? What keys/sequences are needed to test per-aggregate ordering?
13. **Idempotency:** A consumer processes the same `eventId` twice. Write a DB assertion confirming two shipments were not created.
14. **Isolation:** Two tests share a broker and also share a consumer group. What issue can occur and how do you fix it?
15. **Context cache:** Why can a JUnit class-level `static @Container` conflict with the Spring context cache? What is the right solution?
16. **CI:** List at least four environment conditions required for broker containers to run reliably and securely.
17. **Quality gate:** Design two independent tests to catch (a) `shipping` illegally importing `order.internal`, and (b) `shipping` sending a message to the wrong topic.

**Guidance:** (1) no, need a consumer/broker probe; (2) module bootstraps the right beans; (3) `testcontainers-kafka` / `org.testcontainers.kafka.KafkaContainer`; (4) container bean + KafkaAdmin topic; (5) String serializer/deserializer; (6) thread-safe queue; (7) `untilAsserted`; (8) earliest/group readiness; (9) commit and transaction manager; (10) avoid double publishing; (11) exchange/binding/routing; (12) Kafka ordering is per partition; (13) business key dedup; (14) group partition contention; (15) Spring-managed lifecycle; (16) runtime/images/resources/permissions; (17) `verify()` and broker test.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, module scope, `Scenario`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, `@Externalized`, Kafka/AMQP event externalization, and registry.
- [Spring Modulith — Event Externalization Sample](https://github.com/spring-projects/spring-modulith/tree/main/spring-modulith-examples/spring-modulith-example-kafka): example of externalizing Spring events to Kafka.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()`.
- [Spring Boot — Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html): `@ServiceConnection`, Kafka/Rabbit connection details, and Spring-managed container lifecycle.
- [Testcontainers for Java — Kafka Module](https://java.testcontainers.org/modules/kafka/): `KafkaContainer`, `ConfluentKafkaContainer`, and appropriate Kafka images.
- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): RabbitMQ module, container config, and AMQP endpoints.
- [Spring Kafka — Serialization, Deserialization and Message Conversion](https://docs.spring.io/spring-kafka/reference/kafka/serdes.html): key/value serializers and message converters.
- [Spring Framework — TestContext Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html): context caching and bean scope.
- [Awaitility — Documentation](https://github.com/awaitility/awaitility/wiki/Usage): `untilAsserted` and condition-based wait limits.
