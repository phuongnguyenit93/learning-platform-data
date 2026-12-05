# Configuring Message Brokers or Event Infrastructure

A Spring Modulith application can publish an `OrderPlaced` event from the `orders` module for the `notifications` module to handle. If it must also send information to external systems via Kafka or RabbitMQ, the team needs to configure **the message broker, serializers, routing, publication tracking, and transactions** so tests run reliably, never connect to production infrastructure by mistake, and genuinely catch delivery bugs.

These questions are **distinct**: "Did the service publish a Spring application event?", "Did the transaction commit?", "Did the event publication registry track the listener?", "Did the message reach the broker?", "Did the consumer process it successfully?" A test using only Mockito or `PublishedEvents` cannot answer all of them on its own.

This lesson belongs to the **Test configuration** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**: verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event/database/integration testing, and organizing CI quality gates to prevent invalid dependencies and regressions. We will learn how to configure **message brokers or event infrastructure** at the proper layer, from the internal Spring event bus to Kafka/RabbitMQ and durable publication tracking.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **Spring application events**, **transactional event listeners**, **Spring Modulith Event Publication Registry**, and **broker messages**.
2. Explain why `@ApplicationModuleTest` in `STANDALONE` mode can test the producer without Kafka/RabbitMQ.
3. Write `PublishedEvents` tests to verify event types, IDs, and payloads emitted by a module.
4. Use `Scenario` when testing asynchronous consumers or eventual state instead of arbitrary `Thread.sleep` calls.
5. Configure Kafka or RabbitMQ Testcontainers via `@ServiceConnection` or `@DynamicPropertySource`.
6. Verify **sending and receiving messages through a real broker** in a test environment while understanding the limits of such a smoke test.
7. Explain how Spring Modulith selects event externalization, `@Externalized`, and routing targets.
8. Understand transaction-bound publication tracking, resubmission, idempotency, and the limits of "successful delivery" guarantees.
9. Design transaction/DB tests, broker integration tests, and consumer contract tests without conflating their responsibilities.
10. Include `ApplicationModules.verify()` alongside producer, registry, broker, and consumer tests in CI.

## 2. Four Layers of an Event Flow

```mermaid
flowchart LR
    O["orders module<br/>ApplicationEventPublisher"]
    L["notifications module<br/>@ApplicationModuleListener"]
    R[("Event Publication Registry<br/>persistent store")]
    E["Spring Modulith<br/>event externalization"]
    K[("Kafka / RabbitMQ")]
    C["External consumer"]
    O -->|"Spring event"| L
    O -->|"Spring event"| E
    O -.->|"Tracks publication for eligible listeners"| R
    R -.->|"Complete / fail / resubmit"| E
    E -->|"Broker message"| K --> C
```

The diagram is a **conceptual model**, not a description of synchronous ordering for every case. The Event Publication Registry integrates with Spring's publication mechanism when the project configures matching persistence; it is not a mini Kafka broker. The `orders` module does not need to know the broker URL if integration infrastructure owns externalization.

| Layer | Technology/example | What question does the test answer? |
| --- | --- | --- |
| **Application event** | `ApplicationEventPublisher`, `OrderPlaced` | Did the producer emit an event with the right payload? |
| **Module listener + transaction** | `@TransactionalEventListener`, `@ApplicationModuleListener` | Did the listener run after commit and perform side effects? |
| **Publication registry** | `spring-modulith-starter-jdbc`, JPA/MongoDB... | Was the publication recorded, marked completed/failed, and safely reprocessed? |
| **External broker** | Kafka, RabbitMQ/AMQP, JMS | Did the message reach the topic/exchange/queue and did the consumer read/ack properly? |

**Not equivalent:** `publishEvent(...)` succeeding ≠ publication row committed ≠ broker received message ≠ consumer processed successfully. Every skipped equals sign can become a gap in your test suite.

### Two common integration directions

**In-process:** `orders` emits `OrderPlaced`, and `notifications` consumes it via a Spring event listener. Both application modules still run **inside the same process**.

**Externalized:** an event is selected for externalization; Spring Modulith infrastructure converts it into a broker message. An independent service reads Kafka/RabbitMQ. This data flow involves **networking, serialization, routing, and delivery semantics**, so it cannot be verified with mocks alone.

## 3. Example Architecture

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderManagement.java
│   ├── events/
│   │   ├── OrderPlaced.java
│   │   └── package-info.java
│   └── internal/
│       └── DefaultOrderManagement.java
└── notifications/
    └── internal/
        └── OrderPlacedListener.java

src/main/resources/
└── application.yml

src/test/java/com/acme/shop/
├── ArchitectureVerificationTest.java
└── orders/
    ├── OrdersEventModuleTest.java
    ├── KafkaTransportModuleTest.java
    └── RabbitTransportModuleTest.java

src/test/resources/
└── application-broker-test.yml
```

Application entry class in the root package:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Under default application module detection, `orders` and `notifications` are two modules. Because `notifications` references `orders`'s event, the Java type dependency edge is **`notifications → orders`**, even though events are emitted by `orders` and handled by `notifications`.

```mermaid
flowchart LR
    N["notifications<br/>listener"] -->|"References OrderPlaced type"| O["orders<br/>public events API"]
    O -->|"Runtime publish"| N
```

The **static** dependency graph and the **runtime** event flow direction are not the same thing. `ApplicationModules.verify()` verifies static dependencies; `@ApplicationModuleTest` and event tests verify runtime behavior.

## 4. Event Contract and Producer in the orders Module

Public API for the use case:

```java
// src/main/java/com/acme/shop/orders/OrderManagement.java
package com.acme.shop.orders;

import java.util.UUID;

public interface OrderManagement {
    UUID place(String sku, int quantity);
}
```

Immutable event definition:

```java
// src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String sku, int quantity) {
}
```

So another module can reference package `orders.events` in compliance with module boundaries:

```java
// src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Production service:

```java
// src/main/java/com/acme/shop/orders/internal/DefaultOrderManagement.java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.OrderManagement;
import com.acme.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderManagement implements OrderManagement {

    private final ApplicationEventPublisher publisher;

    DefaultOrderManagement(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Override
    public UUID place(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order data");
        }

        UUID id = UUID.randomUUID();
        publisher.publishEvent(new OrderPlaced(id, sku, quantity));
        return id;
    }
}
```

This **simplified** version does not persist to a database and **does not open a transaction**. It fits illustrating **producer event emission** tests. When moving on to `@TransactionalEventListener(AFTER_COMMIT)`, the registry, or externalization, we must add **a transaction that actually commits** (see section 14) rather than assuming `publishEvent(...)` creates a transaction by itself.

## 5. Fast Module Test: PublishedEvents Without a Broker

Place the test in the `orders` module's package:

```java
// src/test/java/com/acme/shop/orders/OrdersEventModuleTest.java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

@ApplicationModuleTest
class OrdersEventModuleTest {

    @Autowired
    OrderManagement orders;

    @Test
    void publishesExactlyOneOrderPlaced(PublishedEvents events) {
        var id = orders.place("SKU-42", 2);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, id)).hasSize(1);
        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::sku, "SKU-42")).hasSize(1);
    }

    @Test
    void rejectsInvalidInputWithoutPublishing(PublishedEvents events) {
        assertThrows(IllegalArgumentException.class,
                () -> orders.place("SKU-42", 0));
        assertThat(events.ofType(OrderPlaced.class)).isEmpty();
    }
}
```

With default `STANDALONE` bootstrapping:

1. Spring Modulith loads the **`orders` module**, without automatically loading `notifications`.
2. `DefaultOrderManagement` is a **real** bean.
3. The real `ApplicationEventPublisher` publishes `OrderPlaced`.
4. `PublishedEvents` collects Spring application events for JUnit assertions.
5. No Kafka, RabbitMQ, Docker, or external consumer is needed just to verify the producer.

**Mandatory limitation:** passing this test does not prove `notifications` handled it, Event Publication Registry wrote a record, a Kafka topic has a message, or an external consumer received the event. If a project enables externalization auto-configuration for `@Externalized` events, organize tests/profiles/dependencies so narrow tests do not accidentally start a broker; the sample code above has not yet marked the event for externalization.

### Scope configuration is an independent concern

`@ApplicationModuleTest` modes:

| Mode | Which application modules are loaded? | Used for |
| --- | --- | --- |
| `STANDALONE` | Only the module under test | Narrow producer or consumer tests; fake external ports if needed |
| `DIRECT_DEPENDENCIES` | Module under test and direct dependencies | Integrating modules with direct Java type dependencies |
| `ALL_DEPENDENCIES` | Module under test and full dependency tree | Broader integration tests, higher startup cost |

Because `notifications`'s listener **depends on** `orders`'s event, a test placed in `orders` with `DIRECT_DEPENDENCIES` **does not automatically load `notifications` either**: modes expand along **dependencies of the module under test**, not modules that depend back on it.

## 6. @ApplicationModuleListener and Transactions

Spring Modulith provides `@ApplicationModuleListener` to implement event-based cross-module communication. By default in modern lines, the annotation is a shortcut for an **asynchronous transactional event listener running in its own transaction** (conceptually matching `@Async` + `@Transactional(propagation = REQUIRES_NEW)` + `@TransactionalEventListener`).

Example `notifications` consumer:

```java
// src/main/java/com/acme/shop/notifications/internal/OrderPlacedListener.java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final NotificationGateway gateway;

    OrderPlacedListener(NotificationGateway gateway) {
        this.gateway = gateway;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        gateway.sendOrderConfirmation(event.orderId());
    }
}
```

`NotificationGateway` in this example is a **port defined by the `notifications` module**, not a standard Spring class; a real project needs the corresponding interface/bean. This snippet illustrates the consumer, not standalone copy-pasteable compilable code.

### Why doesn't the producer automatically see the listener run?

- `notifications` is another application module, sitting **outside `orders`'s `STANDALONE` context**.
- `@ApplicationModuleListener` cares about transactions/phases; the producer example in section 4 **has no transaction**, so it must not be used to infer after-commit behavior.
- The listener is **async**; even when bootstrapped, you cannot assert side effects immediately without a waiting mechanism.
- The gateway may call external APIs; fake/mock it in narrow consumer tests and write real integration tests for the adapter when needed.

### Scenario instead of sleep

Spring Modulith `Scenario` supports triggering an event and waiting for **another event or state change**:

```java
// Method fragment inside an @ApplicationModuleTest for notifications.
@Test
void recordsNotificationAfterEvent(Scenario scenario) {
    var id = UUID.randomUUID();
    var event = new OrderPlaced(id, "SKU-42", 2);

    scenario.publish(event)
            .andWaitForStateChange(
                    () -> notificationProjection.exists(id),
                    Boolean.TRUE::equals)
            .andVerify(found -> assertThat(found).isTrue());
}
```

Assume `notificationProjection` is a test-visible Spring bean/port querying the consumer's processing state and the test supplies required dependencies. This method is an **illustrative fragment**, lacking full configuration for transaction listeners. Import `Scenario` (Spring Modulith test), `UUID`, and AssertJ. A complete consumer test can use a real database, fake email adapter, bounded timeouts, and version-appropriate `Scenario` APIs.

**Note on test data:** `Scenario.publish(...)` and `Scenario.stimulate(...)` execute the stimulus inside a **separate transaction callback** so transactional listeners receive the event. Database changes from that stimulus **do not automatically roll back** with an outer test transaction; clean up data intentionally, e.g., via `Scenario.andCleanup(...)` or appropriate fixture cleanup.

**Do not call `Thread.sleep(200)` and assume an async listener definitely finished**: CI timing and schedulers vary. Waiting on a business condition with an explicit timeout is far more reliable.

## 7. Which Level of Event Infrastructure Should You Choose?

| Goal | Suitable configuration/test | Do not confuse with |
| --- | --- | --- |
| `orders` publishes the right payload | `@ApplicationModuleTest` + `PublishedEvents` | Broker having received the message |
| `notifications` processes the event | Consumer `@ApplicationModuleTest` + `Scenario`, intentional fake gateway | External consumer having acked |
| Durable transaction-bound publication tracking | Event Publication Registry + persistent store + integration test | Kafka offset/consumer commit |
| Kafka topic/serializer works | Kafka Testcontainers + real producer/consumer | Automatic event externalization working |
| RabbitMQ exchange/routing/queue works | RabbitMQ Testcontainers + real AMQP client | Order persistence transaction committed |
| Selecting `@Externalized` and sending to broker | Spring Modulith externalization + transaction + test broker + consumer assertion | Manually calling `KafkaTemplate.send(...)` only |
| External-service consumer processes idempotently | Consumer contract + appropriate broker/database/inbox | Producer unit test |

**Define the test before choosing infrastructure.** Having events does not mean spinning up Kafka in every module test; however, an end-to-end test of externalization must involve a real broker or an equivalent level of verification.

## 8. How Do Kafka and RabbitMQ Differ?

| Attribute | Kafka | RabbitMQ / AMQP |
| --- | --- | --- |
| Common routing unit | Topic, record key, partition | Exchange, routing key, queue, and binding |
| Spring client | Spring Kafka | Spring AMQP |
| Spring Boot config | `spring.kafka.bootstrap-servers`, serializers/deserializers, group ID | `spring.rabbitmq.host`, port, username/password, listener container |
| Testcontainers | `KafkaContainer` / `ConfluentKafkaContainer` depending on version | `RabbitMQContainer` |
| Consumer progress | Offsets, consumer groups | Delivery acknowledgement, requeue, prefetch |
| Testing risks | Auto topic creation, offsets, group rebalance, key/partition | Wrong exchange/binding, routing key, DLQ/ack/requeue |

JMS, Spring Messaging, and other brokers are also supported by Spring Modulith via matching artifacts. **Do not collapse brokers into a single generic "event bus" with identical semantics**: writing a message successfully and confirming consumer processing mean different things across platforms.

### Dependencies must be explicitly defined

For Spring Modulith **externalization to Kafka**, you typically need:

```groovy
// Example Gradle dependencies; versions are managed by the project BOM.
dependencies {
    implementation 'org.springframework.kafka:spring-kafka'
    implementation 'org.springframework.modulith:spring-modulith-events-kafka'

    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:kafka'
    testImplementation 'org.testcontainers:junit-jupiter'
}
```

For RabbitMQ/AMQP:

```groovy
// Choose AMQP configuration instead of Kafka if the app uses RabbitMQ.
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-amqp'
    implementation 'org.springframework.modulith:spring-modulith-events-amqp'

    testImplementation 'org.springframework.boot:spring-boot-testcontainers'
    testImplementation 'org.testcontainers:rabbitmq'
    testImplementation 'org.testcontainers:junit-jupiter'
}
```

These Gradle snippets are **not a complete build file**: you also need Spring Boot, compatible Spring Modulith BOM/versions, Spring Modulith testing, and project dependencies. Do not install both Kafka and RabbitMQ if the application uses only one broker.

## 9. Kafka Testcontainers: Supplying Dynamic Endpoints

In CI, never hard-code `localhost:9092`. A Kafka container exposes a bootstrap address on a **mapped port** known only after startup.

Spring Boot supports `@ServiceConnection` for compatible Kafka containers. Example:

```java
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.ConfluentKafkaContainer;

@Testcontainers
class KafkaConnectionExample {

    @Container
    @ServiceConnection
    static ConfluentKafkaContainer kafka =
            new ConfluentKafkaContainer(
                    "confluentinc/cp-kafka:7.8.1");
}
```

Testcontainers provides different Kafka container classes depending on version and Docker image. This example uses modern Testcontainers' `org.testcontainers.kafka.ConfluentKafkaContainer`; verify the version in your project. Spring Boot needs the matching `spring-boot-testcontainers` dependency to recognize service connections and produce `KafkaConnectionDetails`.

**`@ServiceConnection` creates connection details for auto-configuration**, rather than necessarily setting `spring.kafka.bootstrap-servers` as a literal property that `Environment.getProperty(...)` returns. To check the real endpoint, inspect the connection details used by the client or send/receive messages through the broker.

### The @DynamicPropertySource alternative

When not using `@ServiceConnection` or needing custom properties:

```java
// Alternative; NO need to attach @ServiceConnection to the same container.
@Container
static ConfluentKafkaContainer kafka =
        new ConfluentKafkaContainer(
                "confluentinc/cp-kafka:7.8.1");

@DynamicPropertySource
static void kafkaProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers);
}
```

The `@DynamicPropertySource` method must be `static` and accept `DynamicPropertyRegistry`. `registry.add` expects a **`Supplier`**, so pass `kafka::getBootstrapServers` instead of calling the getter at declaration time.

`@DynamicPropertySource` **does not start Kafka itself**; Testcontainers/JUnit or another mechanism must manage the lifecycle. Do not use both mechanisms for the same endpoint without a specific reason.

## 10. Profiles and Serializers for Kafka Transport Tests

Example test configuration for sending and receiving strings only:

```yaml
# src/test/resources/application-broker-test.yml
spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.apache.kafka.common.serialization.StringSerializer
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      auto-offset-reset: earliest
      group-id: orders-broker-probe
```

When a test declares `@ActiveProfiles("broker-test")`, Spring Boot loads this file as profile-specific configuration. Never put production credentials/endpoints into `src/test/resources`.

### Note on message serialization

A transport test uses `StringSerializer`/`StringDeserializer` to test **broker connectivity and topics**, not the final JSON format of `OrderPlaced`. When testing real externalization, you must:

- Choose a payload safe to expose externally, with proper versioning/schema.
- Identify the serializer/converter used by the Spring Modulith adapter and Spring Messaging/Kafka.
- Verify event IDs, event types, timestamps/schema versions, and required keys/routing.
- Test backward/forward compatibility if multiple consumers run different versions.

A passing string test **does not prove Jackson serialization or automatic event externalization is correct**.

## 11. Kafka Transport Test: Sending and Receiving via a Real Broker

This example starts a Kafka broker in Testcontainers and a **test-only Kafka listener** to observe records. It proves a broker round trip with Spring Kafka; **it does not automatically prove `@Externalized`** (covered by a separate test in section 16).

```java
// src/test/java/com/acme/shop/orders/KafkaTransportModuleTest.java
package com.acme.shop.orders;

import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.context.annotation.Bean;
import org.springframework.kafka.annotation.EnableKafka;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.config.TopicBuilder;
import org.springframework.kafka.core.KafkaTemplate;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.ActiveProfiles;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.ConfluentKafkaContainer;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ApplicationModuleTest
@ActiveProfiles("broker-test")
class KafkaTransportModuleTest {

    @Container
    @ServiceConnection
    static ConfluentKafkaContainer kafka =
            new ConfluentKafkaContainer(
                    "confluentinc/cp-kafka:7.8.1");

    @Autowired
    KafkaTemplate<String, String> template;

    @Autowired
    KafkaProbe probe;

    @TestConfiguration(proxyBeanMethods = false)
    @EnableKafka
    static class BrokerFixture {

        @Bean
        NewTopic ordersTopic() {
            return TopicBuilder.name("shop.orders.placed")
                    .partitions(1)
                    .replicas(1)
                    .build();
        }

        @Bean
        KafkaProbe kafkaProbe() {
            return new KafkaProbe();
        }
    }

    static class KafkaProbe {

        final BlockingQueue<String> messages =
                new LinkedBlockingQueue<>();

        @KafkaListener(
                topics = "shop.orders.placed",
                groupId = "orders-broker-probe")
        void receive(String payload) {
            messages.offer(payload);
        }
    }

    @Test
    void sendsMessageAndReceivesItThroughKafka() throws Exception {
        String payload = "order-created:00000000-0000-0000-0000-000000000042";

        template.send("shop.orders.placed", "order-42", payload)
                .get(15, TimeUnit.SECONDS);

        assertThat(probe.messages.poll(15, TimeUnit.SECONDS))
                .isEqualTo(payload);
    }
}
```

### Conditions for the example to run

- Spring Boot Kafka auto-configuration and Spring Kafka/`KafkaTemplate` are on the test classpath.
- Compatible `spring-boot-testcontainers` and Testcontainers Kafka/JUnit Jupiter are present, with a working Docker runtime.
- Spring Kafka topic administration is active so `NewTopic` is created on the test broker.
- Kafka listener infrastructure is enabled via `@EnableKafka` in `BrokerFixture`.
- Producer and consumer use `StringSerializer`/`StringDeserializer` in the `broker-test` profile.
- Test group ID/topic do not collide with other tests during parallel runs.

`BlockingQueue.poll(timeout)` waits up to a bounded duration and returns `null` if nothing arrives; it **does not guarantee the network always responds within 15 seconds on every CI runner**. Tune timeouts sensibly, collect broker logs on failure, and never "fix" races with unconditional `Thread.sleep`.

### What did the test verify?

| Verified | Not yet verified |
| --- | --- |
| Kafka container starts and Spring client connects | Whether `@Externalized` selects the right event type |
| Topic and producer send work with String payloads | JSON/Avro/Protobuf encoding of domain events |
| Test listener receives the record from the broker | Registry persistence/resubmission |
| Record payload matches | Business consumer DB writes/ack/idempotency |
| Test endpoint supplied by `@ServiceConnection` | Production Kafka cluster and ACL/TLS security |

Do not name this test "externalization works end-to-end" if inside the test you **manually call `KafkaTemplate.send(...)`** instead of triggering a use case that emits a domain event.

## 12. RabbitMQ Transport Test: Queues and Acknowledgements Are Not Kafka Offsets

If the application uses Spring AMQP, Testcontainers provides `RabbitMQContainer`. Spring Boot `@ServiceConnection` can produce `RabbitConnectionDetails` to connect to the test broker without hard-coding host ports or using production credentials.

```java
// src/test/java/com/acme/shop/orders/RabbitTransportModuleTest.java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
@ApplicationModuleTest
class RabbitTransportModuleTest {

    @Container
    @ServiceConnection
    static RabbitMQContainer rabbit =
            new RabbitMQContainer(
                    "rabbitmq:3.13-management-alpine");

    @Autowired
    RabbitTemplate rabbitTemplate;

    @Autowired
    AmqpAdmin amqpAdmin;

    @Test
    void roundTripsThroughRabbitQueue() {
        String queueName = "shop.orders.test-queue";
        amqpAdmin.declareQueue(new Queue(queueName, false));

        rabbitTemplate.convertAndSend(
                "", queueName, "order-created:42");

        Object received = rabbitTemplate.receiveAndConvert(
                queueName, 10_000L);

        assertThat(received).isEqualTo("order-created:42");
    }
}
```

Here the empty string `""` is RabbitMQ's **default exchange**, and `queueName` is the routing key targeting the declared queue. This is a **transport smoke test**; in production, event externalization may publish to a **dedicated exchange** with custom routing keys and bindings. Do not infer that production topology is right simply because a default-exchange test passes.

To run the example, you need the Spring AMQP/Rabbit starter, `spring-boot-testcontainers`, the Testcontainers RabbitMQ module, a Docker runtime, and `AmqpAdmin` auto-configuration. For projects using real exchanges/queues, add checks for exchange types, bindings, routing keys, dead-letter policies, ack/requeue, retries, and message conversion.

### When not using @ServiceConnection

You can register host and mapped port via `@DynamicPropertySource`:

```java
@DynamicPropertySource
static void rabbitProperties(DynamicPropertyRegistry registry) {
    registry.add("spring.rabbitmq.host", rabbit::getHost);
    registry.add("spring.rabbitmq.port",
            () -> rabbit.getMappedPort(5672));
}
```

This snippet is an **alternative configuration fragment**, assuming `rabbit` is a started `@Container static` and the app uses the test broker's credentials. For containers with non-default credentials, supply username/password via an appropriate source. `@DynamicPropertySource` **does not start RabbitMQ** or declare queues/exchanges.

## 13. Spring Modulith Event Externalization: Selecting Events to Send to a Broker

Spring Modulith supports **event externalization**: selecting which Spring application events may be forwarded to a broker, preparing messages, and determining routing targets. Matching artifacts include:

| Platform | Spring Modulith artifact | Notes |
| --- | --- | --- |
| Kafka | `spring-modulith-events-kafka` | Topic and record key per routing config |
| AMQP/RabbitMQ | `spring-modulith-events-amqp` | Exchange/routing key; requires Spring AMQP |
| JMS | `spring-modulith-events-jms` | Different routing characteristics from Kafka/AMQP |
| Spring Messaging | `spring-modulith-events-messaging` | Forwards to a defined `MessageChannel` |

**Not every application event is sent externally by default.** Selection and payload mapping must be deliberate to avoid accidentally publishing internal-only events or sensitive data.

### Marking an event as externalizable

When `OrderPlaced` should become an integration event sent to Kafka topic `shop.orders.placed`, mark it as:

```java
// VARIANT for integration with event externalization.
// Replaces the unannotated OrderPlaced definition in section 4.
package com.acme.shop.orders.events;

import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("shop.orders.placed")
public record OrderPlaced(UUID orderId, String sku, int quantity) {
}
```

`@Externalized` belongs to the Spring Modulith Events API; adding the annotation does not start Kafka or create topics. You also need:

1. The matching broker externalization artifact and Spring Kafka/AMQP configuration.
2. A valid broker endpoint, serializer/converter, and topology.
3. The event type selected by externalization rules.
4. Appropriate **transaction/event infrastructure** so the externalization listener triggers properly.
5. An integration test receiving the real message from the broker.

`@Externalized("shop.orders.placed")` creates a **static routing target**. For Kafka, this target usually maps to a topic; for AMQP, understand the adapter's exchange/routing behavior and broker bindings. When dynamic routing keys are needed, Spring Modulith supports `target::key` conventions and SpEL expressions; avoid stuffing complex routing logic into every domain event if centralized mapping config is clearer.

### Choosing events and DTOs meant for external consumers

An internal `OrderPlaced` might hold details external consumers do not need. Sending a JPA entity or an object with lazy-loading associations directly to a broker easily causes serializer failures and data leaks.

Prefer immutable value objects or dedicated **integration DTOs** with:

- A unique `eventId` for consumer deduplication.
- A `schemaVersion` or clear contract evolution strategy.
- `orderId` and required business fields.
- No passwords, tokens, or personal data beyond the agreed contract.
- Consistent timestamp/timezone formats.

Spring Modulith provides `EventExternalizationConfiguration` for programmatic selection, mapping, header enrichment, and routing. Exact APIs evolve across versions; manage dependencies consistently and check version-specific documentation before copying complex DSLs.

## 14. Why Are Transactions Needed When Events Tie to Database Changes?

The `DefaultOrderManagement` example in section 4 publishes a Spring event **without a transaction**. To illustrate the guarantee of "only emit for committed orders," a real production implementation might look like:

```java
// ILLUSTRATIVE FRAGMENT of DB write + event logic inside a @Transactional service.
@Transactional
public UUID place(String sku, int quantity) {
    UUID id = UUID.randomUUID();
    orderRepository.insert(id, sku, quantity);

    publisher.publishEvent(new OrderPlaced(id, sku, quantity));
    return id;
}
```

This method must live inside a Spring-managed bean with a repository backed by a real transaction manager. It is **not a drop-in replacement for section 4's class without adding dependencies**. `@Transactional` only takes effect when invoked through a matching Spring proxy/transaction interceptor, not simply because Java has transactions natively.

### Logical flow of a transactional event listener

```mermaid
sequenceDiagram
    participant C as Caller
    participant S as orders service
    participant D as Database
    participant P as Spring event publisher
    participant L as AFTER_COMMIT listener
    C->>S: place(...)
    S->>D: INSERT order in transaction
    S->>P: publish OrderPlaced
    P-->>L: Registers phase handling
    S->>D: COMMIT
    D-->>S: Commit succeeded
    P-->>L: Post-commit callback
    L-->>C: Async or sync processing
```

The diagram explains **phase boundaries**, not a promise that async callbacks finish before the caller receives a response. With `@TransactionalEventListener(phase = AFTER_COMMIT)`, the event must be published inside a real transaction; without a transaction or an enabled fallback, the listener will not necessarily be invoked.

### The @Transactional pitfall on test methods

```java
@Test
@Transactional
void publishesEventButTestTransactionRollsBack() {
    orders.place("SKU-42", 2);
    // Test method normally rolls back after returning.
}
```

When a test transaction wraps from outside, a `@Transactional` service with `REQUIRED` propagation typically joins that transaction. The test can assert `PublishedEvents` saw `OrderPlaced`, yet the method **rolls back** at the end, so `AFTER_COMMIT` listeners do not trigger as in a real committed transaction.

When testing **post-commit** events, you can:

- Omit `@Transactional` on the test method so the service opens/commits its own transaction.
- Or use `TestTransaction.flagForCommit()` and `TestTransaction.end()` at the right point, then assert after commit.
- When listeners are async, use `Scenario`/Awaitility with timeouts to observe side effects.

**Do not use `@Commit`, assert inside the same test method, and assume post-commit callbacks already ran before your assertion**: a test transaction's commit normally occurs when the method completes.

## 15. Event Publication Registry: Not a Message Broker

Spring Modulith provides an **Event Publication Registry** to track event publications to eligible transactional listeners. With persistence integration (JDBC/JPA/MongoDB/Neo4j depending on version) and an event serializer, the registry stores publication records inside the business transaction to support recovery/resubmission.

```mermaid
flowchart TD
    TX["Business transaction"]
    ORDER[("orders table")]
    LOG[("event publication log")]
    EVENT["publish OrderPlaced"]
    LISTENER["Transactional listener<br/>or externalizer"]
    DONE["Mark completed / failed"]
    TX --> ORDER
    TX --> EVENT --> LOG
    LOG -.-> LISTENER --> DONE
```

**Both eligible listeners and a matching persistence module are required.** In a `STANDALONE` test loading only `orders` with no bootstrapped transactional listener for `OrderPlaced`, you cannot assume every emitted event creates a registry record.

### Persistence starters

| Persistent store | Example Spring Modulith starter |
| --- | --- |
| JDBC | `spring-modulith-starter-jdbc` |
| JPA | `spring-modulith-starter-jpa` |
| MongoDB | `spring-modulith-starter-mongodb` |
| Neo4j | `spring-modulith-starter-neo4j` |

These starters provide publication storage and default serializers when dependencies are met. They **do not replace** Kafka/RabbitMQ clients. To externalize to a broker, you need both the event externalization artifact and broker infrastructure.

For JDBC, the starter includes **event publication table initialization** unless the schema already exists or the project disables schema initialization to use Flyway/Liquibase. Example when a project manages schemas via migrations:

```yaml
# Example configuration when the team manages schema via migrations:
spring:
  modulith:
    events:
      jdbc:
        schema-initialization:
          enabled: false
```

**Do not copy the configuration above without creating the version-appropriate schema table via migrations**: disabling auto-initialization without creating the table prevents the registry from recording publications.

### Publication lifecycle and states

In Spring Modulith 2.x, publications can transition through states such as `PUBLISHED`, `PROCESSING`, `COMPLETED`, `FAILED`, and `RESUBMITTED`; exact capabilities vary by version and resubmission policies. Avoid writing tests tightly coupled to schemas/status enums from a different version than your project's.

A "completed" publication normally means **the corresponding listener completed according to registry rules**, not that an external application definitely committed its own side effects. Kafka producer acknowledgments, RabbitMQ confirms, and consumer commits/acks remain separate contracts.

### Do not confuse Event Publication Registry with a full outbox

Spring Modulith's native externalization relies on transactional event listeners and registry tracking/resubmission; the official docs note this mechanism **is not equivalent to a full outbox implementation** with every guarantee distributed systems may require. Newer Spring Modulith lines integrate outbox patterns via solutions like Namastack/JobRunr when projects need them.

For systems with strict requirements on **atomic business records + message delivery**, evaluate outbox/inbox designs, atomicity, crash windows, ordering, and idempotency with dedicated integration/failure tests rather than merely checking a registry row exists.

## 16. Testing Real Externalization: From Use Case to Kafka Message

Unlike `KafkaTransportModuleTest` in section 11 (sending directly via `KafkaTemplate`), testing **event externalization** must trigger the **business use case**:

```mermaid
flowchart LR
    TEST["JUnit calls orders.place()"]
    SERVICE["@Transactional service<br/>INSERT + publishEvent"]
    REG[("Event registry / DB")]
    EXT["Spring Modulith externalizer"]
    K[("Kafka topic<br/>shop.orders.placed")]
    PROBE["Test consumer reads record"]
    TEST --> SERVICE
    SERVICE --> REG
    SERVICE -->|"OrderPlaced after commit"| EXT --> K --> PROBE
```

A reliable integration test needs:

1. **Registered event:** `OrderPlaced` annotated with `@Externalized("shop.orders.placed")` or equivalent programmatic configuration.
2. **Broker module:** `spring-modulith-events-kafka` dependency and compatible Spring Kafka.
3. **Business transaction:** service actually uses a repository/DataSource and transaction manager, committing on success.
4. **Publication store if needed:** Spring Modulith JDBC/JPA starter and valid schema/migrations.
5. **Kafka Testcontainers:** `@ServiceConnection` or `@DynamicPropertySource` providing test bootstrap servers, with the topic created before assertions.
6. **Consumer/probe:** reads real messages from Kafka, decodes the format, and verifies `orderId`/payload/schema.
7. **Waiting condition:** never assume async listeners or broker sends finish instantly; use polling/`Scenario`/Awaitility with timeouts.
8. **Rollback control case:** when the business transaction rolls back, an event for an uncommitted order must not be treated as successfully published externally.

### Illustrative test specification

```text
Given
  - Test PostgreSQL has run orders + publication log migrations
  - Test Kafka has created topic shop.orders.placed
  - Spring Modulith externalization and @Externalized are enabled
  - No other consumer competes for the test probe's group

When
  - Call OrderManagement.place("SKU-42", 2) on the real service
  - Service writes DB and transaction commits

Then
  - SELECT finds the committed order
  - Test Kafka consumer receives a record on shop.orders.placed
  - Payload contains the expected orderId, sku, quantity
  - If registry is configured, publication lifecycle matches

And when
  - Intentionally trigger an SQL error to roll back the transaction

Then
  - No order record is committed
  - No success message representing the rolled-back order is sent
```

This is an **integration test specification**, not a self-contained copy/paste JUnit class. How records are read depends on serializers, consumer factories, and event design; how the registry is checked depends on persistence/version. Do not assert "no message" with just `poll(0)`: use a **bounded observation window** and controlled consumer groups/offsets.

### Two independent failure modes to guard against

- **Broker down before send:** externalization fails, and the registry can record an incomplete/failed publication per its lifecycle for recovery.
- **Broker received message, yet app crashes before marking completed:** the system may resend, producing **duplicate messages**. Consumers need idempotency; you cannot rely solely on "one event = exactly one message."

## 17. Resubmission, Completion Mode, and Error Policies

Spring Modulith provides APIs/rules for managing incomplete or failed publications. Notable properties:

```yaml
# Intentional configuration example; review per project version.
spring:
  modulith:
    events:
      republish-outstanding-events-on-restart: false
      completion-mode: UPDATE
```

- `republish-outstanding-events-on-restart` normally defaults to **`false`**; enabling it carelessly in multi-instance deployments can re-run events while another instance is still processing them.
- `completion-mode = UPDATE` keeps completed records with a completion timestamp by default; some versions support `DELETE` to remove on completion, trading auditability for table size.
- Retry/resubmission management needs backoff, attempt limits, failure visibility, and idempotency — **never enable infinite retries just to make tests pass**.
- Newer Spring Modulith lines expand event publication lifecycle states and tools for failed/abandoned publications; check the API for your exact version.

### Testing retries on target

A test should simulate a **controlled failure**:

1. Make the transactional listener/externalizer fail once or stop the broker after creating a publication.
2. Verify the publication is not falsely marked completed.
3. Restore the dependency and trigger resubmission via the appropriate mechanism/API.
4. Verify the side effect/record succeeded.
5. Replay the event and verify the consumer produces no duplicate business effects.

**You do not need to kill processes in every pull request**, yet systems promising recovery need at least a suite of failure-path integration tests running periodically or in an appropriate pipeline.

## 18. Consumer Idempotency: Broker ACK Does Not Equal Business Processing

A broker can redeliver messages after crashes or timeouts. Even when the producer has a registry, a consumer can receive duplicates if:

- The message was processed yet the consumer crashed before committing the Kafka offset or RabbitMQ ack.
- The producer retried because it missed the confirmation.
- The registry resubmitted a publication after an error or timeout.
- Consumer group rebalancing or retry/requeue caused redelivery.

### Design rule

**Use a stable event identifier.** A consumer stores `eventId` or an appropriate business key in an inbox/processed-events table (inside the same transaction as the side effect) to prevent duplicate handling:

```sql
-- Example inbox schema idea; table names/SQL depend on your project.
CREATE TABLE processed_events (
    event_id UUID PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL
);
```

Conceptual consumer flow:

```text
BEGIN TRANSACTION
  - Attempt to INSERT event_id into processed_events
  - If already exists: conclude event already processed / safely skip
  - If new: perform business side effect
COMMIT
After appropriate commit: ACK / commit offset
```

Ack/commit ordering, concurrency, isolation, and DB-broker failure modes differ between Kafka and RabbitMQ. Do not turn pseudocode into an **exactly-once** promise for every infrastructure stack without verifying coordinated transaction capabilities.

### What do consumer contract tests need?

| Risk | Check |
| --- | --- |
| JSON/schema drift | Read real payloads; deserialize into contract DTO/version |
| Duplicate events | Deliver the same `eventId` twice; side effect occurs only once |
| Repeatedly failing messages | Verify retry/backoff/DLQ or failure policy |
| Offset/ACK happens too early | Simulate DB failure; verify redelivery capability |
| Ordering across multiple messages | Test partitions/keys and out-of-order handling per requirements |
| Wrong headers/correlation IDs | Assert message metadata and log correlation |

Consumer contracts should run inside the service that actually **owns the consumer**, not solely inside the producer's module tests.

## 19. Testing Events + Database: What Commits First?

When `orders` persists an order and publishes `OrderPlaced`, there are at least three observation points:

| Milestone | What is guaranteed | What is NOT yet guaranteed |
| --- | --- | --- |
| After `publisher.publishEvent(...)` | Producer called the API and matching listeners may be triggered/registered | Transaction committed, broker received, consumer ran |
| After business transaction commit | Order record committed; transactional event phase can run | Broker definitely has message and consumer finished |
| After broker send acknowledgement | Broker acknowledged per producer/config semantics | Consumer application persisted side effects |

This leads to three distinct tests:

1. **Producer module test:** `PublishedEvents` and payloads, no broker needed.
2. **Transaction/registry integration test:** real PostgreSQL and listeners/registry, testing commits/rollbacks and publication states.
3. **Broker/consumer integration test:** real Kafka/RabbitMQ and consumer tests asserting payloads/side effects.

### When to keep the real publisher?

When checking `PublishedEvents` or event lifecycles, **do not mock `ApplicationEventPublisher`**. A Mockito mock lets you `verify(publisher).publishEvent(...)`, yet loses the real dispatch pipeline the test aims to verify.

When testing a pure method without Spring, you may mock the publisher as a **unit test**; state that limitation clearly and do not call it an event infrastructure integration test.

## 20. Verifying Architecture Before Starting Brokers

Kafka/RabbitMQ working properly cannot legitimize an invalid Java dependency. For example, `notifications` may import `orders.events.OrderPlaced` when the package declares `@NamedInterface("events")`; yet it must not reference `orders.internal.DefaultOrderManagement` or `orders`'s repository.

A constraint on the `notifications` side:

```java
// src/main/java/com/acme/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: events"
)
package com.acme.shop.notifications;
```

Verifying structure with JUnit:

```java
// src/test/java/com/acme/shop/ArchitectureVerificationTest.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureVerificationTest {

    @Test
    void expectedModulesExist() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("notifications").isPresent());
    }

    @Test
    void dependenciesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces critical rule groups:

- No **dependency cycles** between application modules.
- No references to **internal types** of other modules under the closed module model.
- Compliance with `allowedDependencies` restrictions when declared by the source module.

**No Docker, Kafka, or RabbitMQ is needed** to run this architectural test. It does not validate serialization or broker routing, yet catches illegal imports before spending resources bootstrapping containers.

### Where should broker clients live?

If the `orders` module uses `KafkaTemplate` directly in every use case, the business module becomes coupled to infrastructure technology. In many designs, Spring Modulith event externalization lets `orders` emit only **domain events**, while an **integration adapter/auto-configuration** forwards events to the broker.

When a broker client must be used directly, place it behind a clear interface/port and expose only necessary cross-module APIs. Never let `orders` import `notifications`'s repositories, HTTP clients, or internal Kafka consumers just to "get events delivered."

## 21. Troubleshooting Message Broker and Event Infrastructure Errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `PublishedEvents` lacks `OrderPlaced` | Use case did not publish, validation exited early, or service was mocked | Keep real producer; check inputs and publisher |
| Producer test passes yet listener does not run | `orders` `STANDALONE` excludes `notifications` | Write tests in the consumer module or integration tests with the listener |
| `@ApplicationModuleListener` does not handle event | Event not emitted in a proper transaction; listener excluded from context | Check transactions, listener registration, use `Scenario` to publish stimulus |
| `AFTER_COMMIT` listener does not run in test | `@Transactional` test rolled back | Trigger a real commit or `TestTransaction.flagForCommit()` + `end()` |
| `NoSuchBeanDefinitionException` for Kafka/Rabbit client | Missing starter/dependency or auto-configuration restricted | Check test classpath and Spring Boot auto-config |
| `Connection refused` to broker | Container not running, wrong bootstrap servers, or context cache holds stale endpoint | Check `@Container`, connection details, lifecycle |
| Kafka send times out | Topic not created, broker not ready, wrong security/serializer | Check `NewTopic`, bootstrap config, serializers, and logs |
| Kafka listener receives unexpected data | Consumer group/offset from another test, stale messages, schema mismatch | Use isolated test topics/group IDs, controlled data and offsets |
| RabbitMQ receives `null` | Wrong queue/exchange/routing/binding or message not yet sent | Declare topology, check routing keys, timeouts |
| Queue has messages yet consumer stays idle | Listener not registered or different ack/requeue/config | Check listener containers, groups/queues, and error handlers |
| Event emitted yet no registry record exists | Missing persistence starter or no eligible transactional listener loaded | Check artifacts, schema, listener types, and scope |
| Registry logs record yet never marks completed | Listener failed, broker unresponsive, or process crashed before completion | Inspect failed/incomplete publications and retry policy |
| Consumer processes twice | Redelivery, producer retry, or resubmission | Enforce idempotency via `eventId`/inbox; test duplicates |
| Message sent yet external system cannot parse it | Incompatible JSON/schema/headers/versions | Test real contracts and consumer deserialization |
| Broker test passes yet `verify()` fails | Production code has cycle/internal access/allowlist violation | Fix module design; do not adjust broker to dodge |

### Investigation sequence to follow

1. **Identify which layer is failing:** Spring publisher, transactional listener, registry, Kafka/Rabbit transport, or external consumer.
2. Check the package and mode of `@ApplicationModuleTest` to see which listeners/adapters are bootstrapped.
3. Check whether the use case actually published the event; does `PublishedEvents` capture the expected type/payload?
4. If the event ties to DB changes, check whether a real transaction commits or a test method rolls back.
5. Check broker containers, connection details, serializers, and topic/exchange/queue topology.
6. Check `@Externalized`, Spring Modulith artifacts, event selection, and routing.
7. When using a registry, check schema, publication status, and version-specific resubmission policies.
8. Check consumer groups/offsets or Rabbit ACKs, consumer state, and idempotency.
9. When failures only appear across the full suite, inspect container lifecycles, `ApplicationContext` caching, and parallel execution.
10. Run `ApplicationModules.verify()` separately so structural bugs are never conflated with messaging runtime bugs.

## 22. Context Cache and Parallel Broker Tests

Spring TestContext caches `ApplicationContext` instances. Meanwhile, Testcontainers `@Container static` fields are normally scoped per test class. If a Spring context is reused after the broker container it pointed to has stopped, producers/listeners may keep using an **expired bootstrap address**.

```text
Test class A
  Kafka container A -> host:port A
  Spring context A  -> Kafka client uses port A

Test class A finishes -> container A stops

Test class B
  Reuses old context? -> Kafka client still points to port A
  Kafka container B -> host:port B
  => flaky test suite / connection refused
```

This is a **risk depending on how lifecycles and caching are organized**, not a claim that every `@ServiceConnection` test encounters this issue.

### Design guidance

- Use a test broker/container **stable across the context's lifetime** when sharing contexts.
- If each test class needs a distinct broker, truly separate context configurations or use `@DirtiesContext` selectively.
- When inheriting a static `@DynamicPropertySource` from a superclass while subclasses run different containers, remember supplier values **do not automatically create new cache keys solely because ports change**.
- Isolate Kafka topics, consumer groups, and Rabbit queues when running in parallel to avoid data contention.
- Clean up test records/queues deterministically; never rely on data left over from prior runs.
- Never activate global production broker credentials/profiles in CI.

### @DirtiesContext is not the first resort

`@DirtiesContext` forces Spring to bootstrap a fresh context, which can be very slow when loading broker clients, transaction infrastructure, and schemas. Prefer designing data/container lifecycles cleanly; refresh the context only when no simpler isolation option exists.

## 23. CI Quality Gate: Each Verification Tier Guards a Specific Risk

A sound pipeline can be tiered:

```mermaid
flowchart TD
    PR["Pull request"] --> COMPILE["Compile + unit tests"]
    COMPILE --> ARCH["ApplicationModules.verify()<br/>module dependencies"]
    ARCH --> PASS_ARCH{"Architecture valid?"}
    PASS_ARCH -->|"No"| FAIL["Block merge / investigate error"]
    PASS_ARCH -->|"Yes"| PRODUCER["@ApplicationModuleTest<br/>PublishedEvents"]
    PRODUCER --> P{"Producer events valid?"}
    P -->|"No"| FAIL
    P -->|"Yes"| LOCAL["Scenario consumer + DB transaction tests"]
    LOCAL --> L{"Commit / listeners valid?"}
    L -->|"No"| FAIL
    L -->|"Yes"| BROKER["Kafka/Rabbit Testcontainers<br/>transport & externalization tests"]
    BROKER --> B{"Messages and contracts valid?"}
    B -->|"No"| FAIL
    B -->|"Yes"| RELIABILITY["Failure/retry/idempotency tests<br/>as required"]
    RELIABILITY --> END{"Required gates pass?"}
    END -->|"No"| FAIL
    END -->|"Yes"| MERGE["Allow merge per workflow"]
```

| Quality gate | Typical requirement | Runnable without Docker? |
| --- | --- | --- |
| Architecture | `verify()` + core module-set checks | **Yes** |
| Producer module | Payload/event types and error branches via `PublishedEvents` | Usually **yes** |
| Consumer module | Real listeners, `Scenario`, and side effects | Depends on DB/external ports |
| Transaction/registry | Real DB, commits/rollbacks, publication lifecycle | Usually needs a test DB |
| Transport | Kafka/RabbitMQ broker round trip | Needs broker/container |
| Externalization | Business use case → `@Externalized` → broker | Needs broker + matching transaction/context |
| Reliability | Broker down, retries, duplicates, consumer idempotency | Needs failure-simulation infrastructure |

Illustrative commands when the project has configured builds:

```bash
# Maven Wrapper, with integration tests wired into lifecycle:
./mvnw verify

# Gradle Wrapper, with integration test suites wired into check:
./gradlew check
```

Do not assume the commands above **automatically run every broker integration test**. If Maven Failsafe or Gradle integration suites are not wired into the lifecycle/tasks, the team must configure them and verify CI reports. Authoring this lesson **does not run Maven/Gradle, Docker, or specialized STEP 6 QA**.

### CI infrastructure requirements

1. Runners have Docker/container runtimes or properly managed test broker infrastructure.
2. Kafka/RabbitMQ images are intentionally pinned by version; avoid unexpected shifts on `latest` tags.
3. Spring Boot/Spring Modulith/Spring Kafka/Testcontainers use compatible versions.
4. Never hard-code broker host ports; obtain them from service connections or dynamic properties.
5. Test topics/groups/queues/schemas are created by fixtures and cleaned up per lifecycle.
6. Never place production secrets into test files or logs.
7. Use finite timeouts and diagnostic logs when consumers fail to receive messages.
8. Separate producer, externalization, and consumer tests when needed to pinpoint which tier failed.
9. Retry/redelivery tests use idempotency keys and verify business side effects, not merely message counts.
10. Architecture tests still run independently even if container infrastructure is experiencing issues.

## 24. Practice Exercise: Picking the Right Test for Each Guarantee

Suppose a ticketing system has three application modules:

```text
com.example.ticket
├── TicketApplication.java
├── booking/
│   ├── BookingManagement.java
│   ├── events/BookingConfirmed.java
│   └── internal/DefaultBookingManagement.java
├── seats/
│   ├── SeatAvailability.java
│   └── internal/JdbcSeatAvailability.java
└── notifications/
    └── internal/BookingConfirmedListener.java
```

The system uses PostgreSQL to persist bookings, the Spring application event `BookingConfirmed` for `notifications`, and the Kafka topic `ticket.booking-confirmed` for an external reporting system.

An existing test:

```java
@ApplicationModuleTest
class BookingEventTest {

    @Autowired
    BookingManagement booking;

    @MockitoBean
    SeatAvailability seats;

    @Test
    void publishesBookingEvent(PublishedEvents events) {
        when(seats.available("SHOW-1", 2)).thenReturn(true);
        var bookingId = booking.confirm("SHOW-1", 2);

        assertThat(events.ofType(BookingConfirmed.class)
                .matching(BookingConfirmed::bookingId, bookingId))
                .hasSize(1);
    }
}
```

This is a **hypothetical test fragment** assuming `SeatAvailability`, `BookingManagement`, `BookingConfirmed`, and corresponding imports already exist in the project. It only illustrates producer testing with Spring Modulith.

### Questions

1. Does the test above prove the Spring producer published `BookingConfirmed`? Within what scope?
2. Does the test prove a Kafka topic has a record? Why?
3. If `BookingConfirmedListener` lives in `notifications`, does a `STANDALONE` test of `booking` load that listener?
4. If the listener uses `@ApplicationModuleListener`, why are transactions/`Scenario` or appropriate commit tests needed?
5. If producer code only calls `KafkaTemplate.send(...)` in a transport smoke test, what remains unverified about Spring Modulith externalization?
6. When using Kafka Testcontainers, which properties/connection details must come from the container's mapped endpoint?
7. For RabbitMQ, what else must be checked beyond "connection succeeded"?
8. Does `@Externalized("ticket.booking-confirmed")` automatically start Kafka and create the database publication log?
9. If the JDBC event publication registry is enabled yet **no eligible transactional listener** exists in the test context, should you unconditionally assert a publication row for every event?
10. If a test method has `@Transactional` and rolls back, does the test prove the `AFTER_COMMIT` listener ran?
11. When the Kafka broker goes down right at externalization time, what should recovery tests check?
12. If the producer sent a message yet crashed before marking the publication completed, what risk arises?
13. What must a consumer receiving the same `eventId` twice do to avoid sending duplicate emails or double-charging?
14. If `notifications` imports `booking.internal.JdbcBookingRepository`, does a passing transport test make that module dependency valid?
15. What should you check if the Kafka test passes standalone yet fails in the full suite with `Connection refused` on an old port?
16. Design a CI quality gate verifying module boundaries, producer, transactions, broker externalization, and consumers in turn.

### Suggested Answers

1. **Yes, inside the `booking` module test context**, if the method succeeds and `PublishedEvents` observes the right event. It does not guarantee the broker or consumers.
2. **Not yet.** `PublishedEvents` records Spring application events; it does not read Kafka topics.
3. **Not automatically.** `STANDALONE` loads only the `booking` module, not other modules that depend back on `booking`.
4. `@ApplicationModuleListener` ties into transactional events/async; you need an event stimulus with a committed transaction and a wait for side effects to complete.
5. **Event selection, `@Externalized`, routing/mapping, and externalizer lifecycle** performed by Spring Modulith remain unverified.
6. Use `@ServiceConnection` so Boot creates `KafkaConnectionDetails`, or `@DynamicPropertySource` registering `spring.kafka.bootstrap-servers` from `kafka::getBootstrapServers`.
7. Exchanges, routing keys, queue bindings, converters, ack/requeue, dead-letter/retries, consumer processing, and idempotency per design.
8. **No.** You need broker-specific artifacts/clients, test/production infrastructure, configuration, and persistence starters/schemas if using the registry.
9. **No.** The registry tracks publications to eligible transactional listeners; without matching listeners/registry persistence, rows are not guaranteed.
10. **No.** Default rollback prevents after-commit callbacks from firing; use a real commit or `TestTransaction`.
11. Publication status, recovery/resubmission capability, broker delivery once restored, side effects, and actual processing counts.
12. It may **resend and create duplicate messages**; consumers must be idempotent.
13. Use a stable `eventId` with an inbox/processed-events table or matching constraints/transactions, ACKing only after successful processing.
14. **No.** Importing an internal API remains a Spring Modulith violation; fix the dependency and run `ApplicationModules.verify()`.
15. Check `@Container` lifecycles and Spring TestContext caching; a cached context/client may still hold the bootstrap endpoint of a stopped broker.
16. `verify()`; module `PublishedEvents`; transaction + registry/`Scenario`; Kafka/Rabbit Testcontainers + externalization; consumer idempotency/retries — all enforced per risk.

### Extension Exercise

Design four independent tests:

- **BookingProducerTest:** `@ApplicationModuleTest` `STANDALONE`, fake `SeatAvailability`, asserting `PublishedEvents`.
- **BookingTransactionEventTest:** test PostgreSQL + `@Transactional` service + `AFTER_COMMIT` listener; assert DB commit and side effects.
- **BookingKafkaExternalizationTest:** Kafka Testcontainers + `@Externalized` event + real business use case; consumer reads the message and asserts the contract.
- **BookingConsumerIdempotencyTest:** same `eventId` delivered twice, only one business side effect, and proper ACK/offset handling.

Explain **why a test calling `KafkaTemplate.send(...)` manually cannot replace `BookingKafkaExternalizationTest`**, even though both use the same Kafka container.

## 25. Pre-Merge Checklist

- [ ] Tests clearly distinguish whether they verify **Spring events**, listeners, registry, brokers, or consumers.
- [ ] `@ApplicationModuleTest` resides in the right module package and uses an appropriate mode.
- [ ] Producer module tests retain the real `ApplicationEventPublisher` when using `PublishedEvents`.
- [ ] Event types/payloads/IDs are asserted, rather than merely checking no exception was thrown.
- [ ] Async listeners are awaited via `Scenario` or appropriate tools with bounded timeouts.
- [ ] `AFTER_COMMIT` tests perform real transaction commits, not just test-method rollbacks.
- [ ] Event Publication Registry has matching starters, serializers, schemas, and eligible listeners in scope.
- [ ] Completion/resubmission policies match your version and desired behavior.
- [ ] Infinite retries or multi-instance-unsafe republish-on-restart are not blindly enabled.
- [ ] Kafka/RabbitMQ endpoints come from Testcontainers/service connections; host ports are never hard-coded.
- [ ] Serializers/deserializers and event mappings match schemas/contracts.
- [ ] Kafka topics/groups or Rabbit exchanges/queues/bindings are deliberately provisioned.
- [ ] Transport smoke tests and use-case-to-externalization tests are clearly distinguished.
- [ ] Consumers safely handle duplicate messages using `eventId`/idempotency policies.
- [ ] Failure-path tests exist for broker-unavailable/retry scenarios when recovery is promised.
- [ ] The broker client, repository, or listener actually under verification is not mocked out.
- [ ] Container lifecycles align with Spring TestContext caching, especially in parallel test runs.
- [ ] No production secrets or sensitive info appear in test resources or logs.
- [ ] `ApplicationModules.verify()` and module-set assertions run independently in CI.
- [ ] Mandatory integration tests are genuinely wired into Maven/Gradle CI tasks.

**Key takeaway:** Spring application events, transactional listeners, the Event Publication Registry, and Kafka/RabbitMQ are **distinct boundaries of responsibility**. `@ApplicationModuleTest` + `PublishedEvents` verifies narrow producers, `Scenario` verifies listener/event-driven behavior, Testcontainers and `@ServiceConnection`/`@DynamicPropertySource` run real brokers, and externalization integration tests must go **from business use case to actual message**. The registry supports observability/recovery, yet does not eliminate the need for idempotency or turn every delivery into "exactly once." `ApplicationModules.verify()` protects architecture while event/broker/database tests protect runtime; both belong in CI quality gates.

## References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Working with Application Events, Registry and Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Appendix Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Boot — Testcontainers and Service Connections](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html)
- [Spring Boot — Apache Kafka Support](https://docs.spring.io/spring-boot/reference/messaging/kafka.html)
- [Spring Boot — AMQP Support](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Framework — Transaction-Bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — TestContext Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html)
- [Testcontainers for Java — Kafka Module](https://java.testcontainers.org/modules/kafka/)
- [Testcontainers for Java — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/)
