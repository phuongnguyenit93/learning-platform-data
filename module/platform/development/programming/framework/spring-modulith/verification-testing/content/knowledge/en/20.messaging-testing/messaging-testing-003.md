# Testing Events Across a Message Broker in Spring Modulith

## 1. Why Is Application Event Testing Not Enough to Guarantee Broker Messaging?

In a Spring Modulith application, the `ordering` module may publish `OrderPlaced` using `ApplicationEventPublisher`. An integration module `messaging` receives the event and sends a message to Kafka; a consumer in `payment` reads the message and creates a payment request.

An `@ApplicationModuleTest` with `Scenario.publish(new OrderPlaced(...))` can prove that a listener **inside the Spring application context** reacts properly. Yet by itself that does not prove:

- The message was serialized into a format the consumer can read.
- The producer sent to the **right topic**, right key, headers, or routing destination.
- The broker accepted the record, and the real consumer group actually processed it.
- The consumer can retry/recover on transient disconnects, deserialization errors, or business errors.
- Duplicate sent/received messages will not cause dangerous side effects.
- Database transactions and broker delivery achieve the guarantees required by the design.

That is why **testing events across a message broker** is needed as a dedicated testing layer, with observation points on both sides of the infrastructure boundary.

This lesson belongs to the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course: building skills in verifying architectural boundaries with `ApplicationModules.verify()`, testing module behavior with `@ApplicationModuleTest` and events, and combining database/integration tests with CI quality gates to prevent invalid dependencies and regressions.

After this lesson, you will be able to:

1. Distinguish **Spring application events** from **messages sent through a broker**.
2. Separate business event contracts, transport message contracts, and routing configuration.
3. Test producers, serializers, brokers, and consumers at appropriate levels.
4. Build Kafka integration tests with Testcontainers and reliable asynchronous assertions.
5. Verify transactions, retries, idempotency, ordering, and error cases.
6. Position these tests alongside `ApplicationModules.verify()` and `@ApplicationModuleTest` in CI.

## 2. Path of an Event from a Module to the Broker

Example with three application modules:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderApplicationService.java
│   └── OrderPlaced.java
├── messaging
│   ├── OrderPlacedMessage.java
│   └── internal
│       └── OrderEventsKafkaAdapter.java
└── payment
    └── internal
        ├── PaymentKafkaListener.java
        └── PaymentRequestService.java
```

With default module detection, `ordering`, `messaging`, and `payment` are application modules. `OrderPlaced` and `OrderPlacedMessage` are contracts residing in their respective root packages; concrete adapters and listeners are kept in `internal` packages.

```mermaid
sequenceDiagram
    participant Order as ordering
    participant Event as Spring application events
    participant Adapter as messaging adapter
    participant Kafka as Kafka broker
    participant Consumer as payment listener
    participant DB as Payment database
    Order->>Event: publish OrderPlaced
    Event->>Adapter: Receive internal event
    Adapter->>Kafka: Serialize, route, publish message
    Kafka-->>Consumer: Consumer group receives record
    Consumer->>DB: Process and persist payment request
    Note over Adapter,Consumer: Test each boundary and the flow across the broker
```

**Distinction:** the `ordering → Spring event → adapter` path occurs inside the application process. The `adapter → broker → consumer` path requires transport, serializers, networking, and consumption configuration. In a monolith, routing through a broker just for two internal modules to talk is usually unnecessary; this pattern fits integration with external services or a real deployment boundary.

| Layer | Contract Type | Testing Question |
| --- | --- | --- |
| Domain event | `OrderPlaced` | Does order business logic emit the right event? |
| Outbound adapter | `OrderEventsKafkaAdapter` | Does it pick the right topic/key and map the payload properly? |
| Transport message | `OrderPlacedMessage` | Are schema, JSON, data types, and version compatible? |
| Broker | Topic, partition, acknowledgment | Is the record accepted by the broker and consumable? |
| Consumer adapter | `PaymentKafkaListener` | Does it deserialize and invoke the right use case? |
| Domain effect | Payment request processed | Is data accurate, non-duplicated, with valid error handling? |

## 3. Designing Domain Events and Transport Messages Separately

Domain event owned by `ordering`:

```java
// src/main/java/com/example/shop/ordering/OrderPlaced.java
package com.example.shop.ordering;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        BigDecimal total
) {
}
```

Message on Kafka published by the integration area:

```java
// src/main/java/com/example/shop/messaging/OrderPlacedMessage.java
package com.example.shop.messaging;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderPlacedMessage(
        UUID eventId,
        UUID orderId,
        BigDecimal amount
) {
}
```

Separating the two types is not mandatory in every application, but brings several benefits: the message can preserve a **stable schema** for external consumers while the domain model evolves; the integration layer is where versioning, routing, headers, and security policies are applied.

Using `eventId` helps consumers identify repeated processing of the **same event**. Using `orderId` as the Kafka key can help messages for the same order go to the same partition **within the same topic and partitioning strategy**, yet **does not by itself guarantee** that an entire system will process in order under every circumstance or across multiple topics.

Fields that should be defined in the contract:

| Field | Purpose | What to Test |
| --- | --- | --- |
| `eventId` | Event identifier for deduplication/tracing | Value is preserved on retry or replay of the same event. |
| `orderId` | Business identifier and potential message key | Payload and key do not conflict. |
| `amount` | Payment processing value | Correct unit, precision, and validity constraints. |
| Schema version/header | Contract evolution | Consumers remain compatible with supported versions. |
| Topic/routing target | Identifies consumption channel | Never sent to the wrong environment or topic. |

In a real payment system, currency units, tenant/correlation IDs, and avoiding unnecessary sensitive personal data must be considered.

## 4. Producer Example: From Application Event to Kafka

Suppose the publisher in `ordering` emits a domain event after confirming an order:

```java
// src/main/java/com/example/shop/ordering/OrderApplicationService.java
package com.example.shop.ordering;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final ApplicationEventPublisher events;

    public OrderApplicationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void confirm(UUID orderId, BigDecimal amount) {
        // Example omits order persistence, validation, and transaction logic.
        events.publishEvent(new OrderPlaced(UUID.randomUUID(), orderId, amount));
    }
}
```

Adapter inside `messaging.internal` converts the event:

```java
// src/main/java/com/example/shop/messaging/internal/OrderEventsKafkaAdapter.java
package com.example.shop.messaging.internal;

import com.example.shop.messaging.OrderPlacedMessage;
import com.example.shop.ordering.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class OrderEventsKafkaAdapter {

    static final String TOPIC = "orders.placed.v1";

    private final KafkaTemplate<String, OrderPlacedMessage> kafka;

    OrderEventsKafkaAdapter(KafkaTemplate<String, OrderPlacedMessage> kafka) {
        this.kafka = kafka;
    }

    @EventListener
    void on(OrderPlaced event) {
        var payload = new OrderPlacedMessage(
                event.eventId(), event.orderId(), event.total()
        );
        kafka.send(TOPIC, event.orderId().toString(), payload);
    }
}
```

Here `KafkaTemplate.send(...)` is an asynchronous operation at the producer layer. **Returning from `on(...)` does not prove the broker received the message.** If send acknowledgment is needed, handle the asynchronous result and errors according to system policy.

`@EventListener` is used to illustrate the adapter layer. When a database transaction is involved, this publishing style may run before commit and does not by itself solve the risk of losing messages or sending messages despite a DB rollback. Transactions and outbox are discussed in section 12.

### Spring Modulith Event Externalization

Spring Modulith also provides an **externalization** mechanism for events over supported transports when the application declares the appropriate starters and configurations. This is an alternative to hand-writing `OrderEventsKafkaAdapter`: you can configure which events are externalized, along with routing and serialization according to your version's API.

These two approaches are **design alternatives**; do not accidentally configure both auto-externalization and a manual adapter for the same event, as that risks **duplicate sends**. Regardless of which approach you use, integration tests must verify that the message **actually traverses the broker**, not just that an event appeared in the Spring context.

## 5. Consumer Example: Receiving Messages and Calling an Internal Use Case

A Kafka listener inside the `payment` module:

```java
// src/main/java/com/example/shop/payment/internal/PaymentKafkaListener.java
package com.example.shop.payment.internal;

import com.example.shop.messaging.OrderPlacedMessage;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class PaymentKafkaListener {

    private final PaymentRequestService payments;

    PaymentKafkaListener(PaymentRequestService payments) {
        this.payments = payments;
    }

    @KafkaListener(
        topics = "orders.placed.v1",
        groupId = "shop-payment"
    )
    void on(OrderPlacedMessage message) {
        payments.requestPayment(
                message.eventId(), message.orderId(), message.amount()
        );
    }
}
```

The internal use case is kept inside `payment.internal`:

```java
// src/main/java/com/example/shop/payment/internal/PaymentRequestService.java
package com.example.shop.payment.internal;

import java.math.BigDecimal;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class PaymentRequestService {

    void requestPayment(UUID eventId, UUID orderId, BigDecimal amount) {
        // Example: validate, check whether eventId was already processed,
        // save PaymentRequest, and orchestrate the payment gateway.
    }
}
```

The `PaymentRequestService` snippet is an **illustrative skeleton**, not a full persistence or idempotency implementation. Because the listener accepts `messaging.OrderPlacedMessage`, there is a static dependency **`payment → messaging`**. Because the producer adapter accepts `ordering.OrderPlaced`, there is a **`messaging → ordering`** dependency.

```mermaid
flowchart LR
    O["ordering.OrderPlaced"] <--|"API reference"| A["messaging.internal.OrderEventsKafkaAdapter"]
    M["messaging.OrderPlacedMessage"] <--|"API reference"| C["payment.internal.PaymentKafkaListener"]
    A --> K[("Kafka topic")]
    K --> C
```

Do not interpret the transport arrow across Kafka as a Java type dependency edge between `ordering` and `payment`. `ApplicationModules.verify()` inspects static relationships visible from types; **topic strings and broker exchanges do not directly create Java type edges**.

## 6. Configuring Serializer/Deserializer So Real Messages Can Be Read

When testing with Spring Kafka and JSON, producer and consumer need consistent configuration. An **illustrative** configuration in `application-test.yml`:

```yaml
spring:
  kafka:
    producer:
      key-serializer: org.apache.kafka.common.serialization.StringSerializer
      value-serializer: org.springframework.kafka.support.serializer.JsonSerializer
    consumer:
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      auto-offset-reset: earliest
      properties:
        spring.json.value.default.type: com.example.shop.messaging.OrderPlacedMessage
        spring.json.trusted.packages: com.example.shop.messaging
app:
  messaging:
    topic: orders.placed.v1
```

In the sample producer/consumer, the topic is hardcoded for readability; real projects should use a unified configuration source for topics, consumer groups, and schemas. If using type headers added by default by `JsonSerializer`, check how the consumer uses headers; when exchanging with non-Spring applications, a JSON/schema convention independent of Java class names is usually needed.

**Do not blindly use `spring.json.trusted.packages: "*"`** in environments with untrusted data. Only allow the necessary packages and enforce validation policies at the consumer boundary.

Keep in mind:

- A producer test that only asserts `kafka.send` was called **does not prove** serializer configuration works.
- Deserialization tests can fail if data types, headers, or schemas are incompatible.
- If switching from JSON to Avro/Protobuf, test the schema registry and corresponding compatibility rules.
- If Kafka payloads contain `BigDecimal`, establish a consistent encoding convention to avoid rounding or altering monetary semantics.

## 7. Three Testing Layers: Unit, Contract, and Integration

A balanced strategy does not need a live broker in every unit test.

| Testing Layer | Infrastructure | What It Proves | What It Does Not Prove |
| --- | --- | --- | --- |
| Adapter unit test | Mock `KafkaTemplate` | Routing key, topic, and object mapping match code. | Serializer, network, broker acknowledgment. |
| Consumer unit test | Call listener with valid message and mock service | Message-to-use-case mapping and branches are right. | Kafka container/consumer group works. |
| Contract/serialization test | ObjectMapper/serializer/schema tool | Payload and version can encode/decode per contract. | Records actually traverse the broker. |
| Broker integration test | Kafka/Testcontainers or real test broker | Publish/consume, deserialization, listener registration, observable outcomes. | Full production SLAs, complex network faults. |
| End-to-end integration test | Broker + DB + matching adapter/gateway | Business effect across the real path. | Every fault case unless explicitly tested. |
| Architecture test | `ApplicationModules.verify()` | API boundaries, static dependency direction, module cycles. | Delivery, retries, JSON, database, and broker. |

`@ApplicationModuleTest` and `Scenario` remain very useful at the **in-Spring application event** layer. However, `Scenario.publish(new OrderPlaced(...))` does not replace Kafka producer, serialization, or consumer group tests when the system operates over a broker.

## 8. Producer Unit Test: Checking Topic, Key, and Mapping

Place the test in `com.example.shop.messaging.internal` to access the package-private adapter. Mockito can verify calls to `KafkaTemplate` without a broker:

```java
// src/test/java/com/example/shop/messaging/internal/OrderEventsKafkaAdapterTests.java
package com.example.shop.messaging.internal;

import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.Mockito.verify;

import com.example.shop.messaging.OrderPlacedMessage;
import com.example.shop.ordering.OrderPlaced;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.kafka.core.KafkaTemplate;

import static org.mockito.Mockito.mock;

class OrderEventsKafkaAdapterTests {

    @Test
    void routesOrderEventToExpectedTopicAndKey() {
        @SuppressWarnings("unchecked")
        KafkaTemplate<String, OrderPlacedMessage> kafka =
                mock(KafkaTemplate.class);

        var adapter = new OrderEventsKafkaAdapter(kafka);
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        BigDecimal total = new BigDecimal("125000");

        adapter.on(new OrderPlaced(eventId, orderId, total));

        verify(kafka).send(
                eq("orders.placed.v1"),
                eq(orderId.toString()),
                argThat(message ->
                        message.eventId().equals(eventId)
                                && message.orderId().equals(orderId)
                                && message.amount().compareTo(total) == 0)
        );
    }
}
```

This test protects the adapter's **mapping and routing logic**. Since it invokes `on(...)` directly, it **does not prove `@EventListener` is registered by Spring**, does not test serializers, and does not confirm the broker received the message.

If the real application requires message headers, trace IDs, versions, or tenant IDs, add corresponding assertions. For asynchronous producer APIs, also unit test **send failure** handling if the adapter has callback/result-handling logic.

## 9. Contract Test: Do Not Only Compare Java Objects

A message can match when comparing Java records yet fail when serialized to the JSON expected by an external consumer. Thus, the **wire contract** must be verified.

Example JSON test with Jackson:

```java
package com.example.shop.messaging;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPlacedMessageJsonTests {

    private final ObjectMapper json = new ObjectMapper();

    @Test
    void roundTripsMessage() throws Exception {
        var source = new OrderPlacedMessage(
                UUID.randomUUID(),
                UUID.randomUUID(),
                new BigDecimal("125000.00")
        );

        byte[] bytes = json.writeValueAsBytes(source);
        OrderPlacedMessage restored =
                json.readValue(bytes, OrderPlacedMessage.class);

        assertThat(restored.eventId()).isEqualTo(source.eventId());
        assertThat(restored.orderId()).isEqualTo(source.orderId());
        assertThat(restored.amount().compareTo(source.amount())).isZero();
    }
}
```

Round-trip tests help catch some serialization/deserialization bugs. However, **a producer and consumer sharing the same misconfiguration can still pass a round-trip test**. For systems with external consumers, also add:

- JSON/Avro/Protobuf fixtures **matching the published contract**, not only fixtures generated from current code.
- Checks for field names, data types, enums, timestamp formats, null values, and versions.
- Compatibility checks between a **newer producer version** and a **currently running consumer version**.
- Checks ensuring sensitive data is not exposed and JPA entities are not accidentally serialized.

**Result:** contract tests protect message format, but do not replace broker integration tests.

## 10. Kafka Integration Testing with Testcontainers

When you need to prove **a real Kafka consumer receives and processes records**, use an isolated broker via Testcontainers. The following example tests the **broker → Spring Kafka listener → use case** path; the test publishes a message directly to isolate the consumer side.

For the example to work, the project needs appropriate test dependencies (with compatible version management): `spring-boot-starter-test`, `spring-kafka`, Testcontainers Kafka/JUnit Jupiter, Awaitility, and Spring Test's Mockito bean support. Also, the test environment must have an accessible Docker engine.

### Starting a Kafka Container in a Test

```java
// src/test/java/com/example/shop/payment/internal/PaymentKafkaIntegrationTests.java
package com.example.shop.payment.internal;

import static org.mockito.Mockito.verify;
import static org.awaitility.Awaitility.await;

import com.example.shop.messaging.OrderPlacedMessage;
import java.math.BigDecimal;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class PaymentKafkaIntegrationTests {

    @Container
    static final KafkaContainer KAFKA = new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0")
    );

    @DynamicPropertySource
    static void kafkaProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.kafka.bootstrap-servers",
                KAFKA::getBootstrapServers);
    }

    @Autowired
    KafkaTemplate<String, OrderPlacedMessage> kafka;

    @MockitoBean
    PaymentRequestService payments;

    @Test
    void brokerRecordReachesPaymentUseCase() throws Exception {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        BigDecimal amount = new BigDecimal("125000");
        var message = new OrderPlacedMessage(eventId, orderId, amount);

        kafka.send("orders.placed.v1", orderId.toString(), message)
                .get(10, TimeUnit.SECONDS);

        await().atMost(Duration.ofSeconds(15))
                .untilAsserted(() ->
                        verify(payments).requestPayment(
                                eventId, orderId, amount
                        ));
    }
}
```

**Example scope:** this test snippet uses Spring Test's `@MockitoBean` (suitable for modern Spring Framework versions) to isolate `PaymentRequestService`. For projects on older versions, the bean replacement mechanism in tests may differ; use annotations/configurations compatible with your dependencies. `KafkaContainer` syntax and images also depend on the Testcontainers version; align them with your project's BOM and environment.

The test assumes topic `orders.placed.v1` has already been created via application config, a `NewTopic` bean, or appropriate test provisioning. Do not blindly rely on broker topic auto-creation; another environment may disable auto-create.

### What Does This Test Actually Prove?

- The test container boots a Kafka broker.
- `KafkaTemplate` sends a serialized message, and `get(...)` waits for the producer result (or throws an error if sending fails).
- The application's Spring Kafka listener subscribes to the real topic and consumer group.
- JSON is deserialized back into `OrderPlacedMessage` per configuration.
- The listener invokes `PaymentRequestService` with the right content; Awaitility waits because the consumer runs asynchronously.

**What the test does not prove:** that the real implementation of `PaymentRequestService` writes to the database properly, commits transactions, or handles the payment gateway accurately. Since the use case was replaced with a mock, supplementary database/service integration tests are needed for those behaviors.

### Avoiding Cross-Test Interference

For stable tests, isolate topics or consumer groups per test suite, use fresh `eventId`/`orderId` values, and clean up data appropriately. If two tests run concurrently on the same topic and group, messages may be consumed by the other test's consumer, making tests flaky. With a broker shared across multiple suites, a topic/group isolation strategy is essential.

## 11. Testing the Producer Through the Broker, Not Only Calling `send(...)`

The integration test in section 10 starts **after the producer**: it publishes a message directly to Kafka and verifies the consumer. To test the entire `ordering → event → Kafka` path, a dedicated test is needed:

1. Boot a Spring context containing `OrderApplicationService`, `OrderEventsKafkaAdapter`, and a Kafka test broker.
2. Prepare an **independent test consumer** with its own group and subscribe to the topic before triggering the publisher.
3. Call `OrderApplicationService.confirm(orderId, amount)`, without calling `kafka.send(...)` directly.
4. Poll the broker, retrieve the `ConsumerRecord`, and check topic, key, headers, and JSON/payload.
5. Verify that only eligible business events are externalized.

```mermaid
flowchart LR
    TEST["Integration test calls confirm()"] --> ORDER["ordering"]
    ORDER --> EVENT["OrderPlaced application event"]
    EVENT --> ADAPTER["Kafka adapter / event externalization"]
    ADAPTER --> KAFKA[("Kafka test broker")]
    KAFKA --> PROBE["Dedicated test consumer group"]
    PROBE --> CHECK["Assert topic, key, schema, payload"]
```

Why use a **dedicated test consumer**? If the test only does `verify(kafkaTemplate).send(...)`, it still fails to verify serializer/networking. A test consumer with its own group observes the record through the broker itself, rather than sharing offsets with the business consumer under test.

With this approach, pay attention to subscription/assignment timing, offsets, and the possibility of missing messages sent before the consumer is ready. A common strategy is waiting for partition assignment or setting `auto.offset.reset=earliest` on a fresh group, then polling with a bounded timeout.

## 12. Transactions, Event Publication, and Outbound Reliability

This is a major difference between **internal Spring application events** and **reliable message externalization**.

Suppose the application saves an order in a transaction and publishes an event. An `@EventListener` calls Kafka immediately **before the DB commits**; if the transaction rolls back, the sent message may falsely announce “order placed” even though no data exists.

One approach is sending only after commit:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    // Initiate message sending only after the DB transaction commits.
}
```

The snippet above only illustrates the annotation on a method of a Spring-managed component. With `@TransactionalEventListener(AFTER_COMMIT)`, if there is no suitable active transaction, the listener may not run by default. Tests must produce a **genuine commit**, not confuse it with a transaction rolled back after the test.

**Important:** sending **after commit** avoids some “sent before DB rollback” cases, yet **does not create an atomic commit between the database and Kafka**. If the process crashes after DB commit but before the message is successfully sent, the message can still be lost.

Solutions to increase reliability can include:

- **Transactional outbox:** record the intent to publish a message in the same transaction as business data, and have a separate component forward the outbox to the broker.
- **Spring Modulith event publication registry/externalization** when configured properly, tracking publications and supporting recovery according to the mechanism, version, and transport in use.
- **Idempotent consumers:** tolerate an event being sent or received multiple times without duplicating business effects.
- **Retry/error handling and observability:** distinguish transient errors from unprocessable messages.

Do not infer **end-to-end exactly-once** merely because the Kafka producer returns success, the broker supports transactions, or Spring Modulith has a publication registry. DB, broker, and consumer boundaries must each be analyzed separately.

### Transaction Cases to Test

| Case | Expectation to Define Clearly |
| --- | --- |
| Order commits successfully | Message is eventually externalized per the chosen mechanism. |
| Order rolls back | Do not externalize an event contradicting business state, if that is policy. |
| Broker unavailable at publish time | Observable error, retry/recovery according to design. |
| Process crashes between commit and publish | Publication has a recovery mechanism or is marked for reprocessing. |
| Consumer finishes processing before ack and restarts | Event may be redelivered; business effect must remain safe. |

These cases require fault-injection or controlled integration tests, not merely an adapter unit test.

## 13. Retries, Duplicate Messages, Idempotency, and DLQ

Broker messaging is often designed around **at-least-once** delivery in certain configurations/pipelines, meaning a consumer can see a repeated record during retries, rebalancing, or crashes. Therefore, for payments, **preventing duplicate transactions** is a critical requirement.

Sample consumer strategy:

1. Read `eventId` and check whether the event has already been processed.
2. If already processed, exit safely per policy.
3. If not, record it and execute the effect within an appropriate transaction/unit of work.
4. Use a **unique key constraint on `eventId`** or equivalent mechanism to guard against race conditions.
5. Handle transient errors via retry/backoff, and unrecoverable errors via a DLQ or dedicated error channel when required by design.

Do not rely solely on an in-memory `ConcurrentHashMap` as a production idempotency guarantee: restarts, multiple instances, or data loss can cause events to be reprocessed.

### Testing Duplicate Events

A test can send the same `OrderPlacedMessage` **twice** through Kafka, wait for the consumer to finish, and verify:

- Only **one payment request** is persisted or only one external transaction is initiated.
- The system still accepts redeliveries without corrupting state.
- Logs/metrics indicate a duplicate was received if helpful for operations.

If `PaymentRequestService` is mocked as in section 10, two listener calls to the mock **are not enough to prove idempotency**. You must run the real implementation with persistence and inspect the final state.

### Testing Retries and Dead-Letter Queues

| Scenario | Test Type | Assertion |
| --- | --- | --- |
| Broker temporarily disconnects while producer sends | Integration/fault test | Producer/recovery responds or retries properly. |
| Consumer encounters transient processing error | Listener integration | Retries/backoff per configuration without committing invalid state. |
| Undeserializable message | Deserialization/error handler test | Does not permanently kill the consumer; handles error per policy. |
| Unprocessable message with invalid schema | DLQ integration | Record arrives in dead-letter topic/queue with proper metadata if configured. |
| Same `eventId` arrives multiple times | DB + broker integration | Business effect is not duplicated. |

**Do not assume DLQ, retries, or exactly-once exist by default.** Spring Kafka and transports provide configurable mechanisms, but actual behavior must be verified against application policy.

## 14. Ordering, Partition Keys, and Consumer Groups

In Kafka, messages within the **same partition** have offset ordering; however, an application with multiple partitions, multiple consumers, or multiple event sources does not have a simple global ordering.

Choosing `orderId` as the key helps route messages for the same order to the same partition under a consistent partitioning strategy. However, do not assume:

- Messages on **two different topics** have guaranteed processing order.
- Retries after errors will never invert business effects.
- Two events with different keys must be processed in order.
- A consumer group always has only one consumer handling the entire topic.

Ordering tests should clearly state their scope:

- Pick the same `orderId`, send `OrderPlaced` then `OrderCancelled` on one topic if the contract requires it.
- Wait for the consumer to process both events and verify the final state.
- Run under multi-partition conditions if the real architecture uses multiple partitions.
- Add versions/sequences or business invariants when the application cannot rely solely on broker order.

With RabbitMQ, concepts like exchanges, routing keys, queues, competing consumers, acknowledgments, and ordering work differently; do not copy all Kafka rules verbatim.

## 15. When Using RabbitMQ or Another Broker

If the system uses Spring AMQP/RabbitMQ, the testing strategy still covers **publisher → broker → consumer → business effect**, though tools and verification points differ:

| Aspect | Kafka | RabbitMQ |
| --- | --- | --- |
| Destination addressing | Topic, partition, key | Exchange, routing key, queue binding |
| Delivery progress | Consumer offset/group | Message ack/nack, queue state |
| Unprocessable errors | Retry topic/DLT per configuration | Retry/dead-letter exchange/queue per configuration |
| Test infrastructure | Kafka Testcontainers or embedded broker where appropriate | RabbitMQ Testcontainers or dedicated test broker |
| Delivery signals | Producer send result and consumer poll | Publisher confirm/return per configuration; consumer ack/effect |
| What to protect | Schema, partition key, offsets, duplication | Routing, binding, ack/nack, requeue, redelivery |

For example, a RabbitMQ test should not merely verify `RabbitTemplate.convertAndSend(...)` was called. It must verify the message **enters the right exchange/routing key and reaches the queue**, the listener receives the right payload, and dead-letter routing works if configured. Just like Kafka, **the broker receiving a message** does not prove **the use case finished processing**.

## 16. Application Module Tests and Broker Tests Complement Each Other

A complete testing setup for the same order/payment flow:

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["ApplicationModules.verify(): API and dependencies"]
    ARCH -->|"Fail"| STOP["CI failed"]
    ARCH -->|"Pass"| MODULE["ApplicationModuleTest: domain events/listeners"]
    MODULE -->|"Fail"| STOP
    MODULE -->|"Pass"| CONTRACT["Contract + serialization tests"]
    CONTRACT -->|"Fail"| STOP
    CONTRACT -->|"Pass"| BROKER["Kafka/RabbitMQ integration test"]
    BROKER -->|"Fail"| STOP
    BROKER -->|"Pass"| DB["DB + retry/idempotency/transaction tests"]
    DB -->|"Fail"| STOP
    DB -->|"Pass"| READY["Required checks passed"]
```

| Test | Question Protected |
| --- | --- |
| `ApplicationModules.verify()` | Does `messaging` only reference `ordering`'s API, and does `payment` follow dependency direction? |
| `@ApplicationModuleTest` for `ordering` | Does order confirmation actually publish `OrderPlaced` under the right conditions? |
| `@ApplicationModuleTest` for appropriate adapter/module | Does the internal event trigger the configured externalization logic? |
| Contract test | Does the message object preserve the right schema, fields, and encoding for consumers? |
| Producer broker integration | Does the broker actually receive the right record after a business stimulus? |
| Consumer broker integration | Does the real Kafka listener deserialize and invoke the use case properly? |
| Database/end-to-end integration | Does the payment request commit, stay safe on duplicates, and handle errors/recovery properly? |

**Do not replace `ApplicationModules.verify()` with broker tests:** a system can publish/consume successfully while still accessing internal APIs against design. **Nor replace broker tests with `verify()`:** a valid module graph does not guarantee topics, serializers, retries, or databases are right.

## 17. CI: Running Real Broker Tests Without Making Pipelines Unreliable

Broker integration tests are usually slower than unit/architecture tests and require Docker or a managed test broker. For fast feedback and reliable quality gates:

1. Run unit tests and `ApplicationModules.verify()` in an early step.
2. Run contract/serialization tests before broker integration tests.
3. Run Testcontainers broker tests on runners with Docker; prepare the right dependencies and images.
4. Use isolated topics/consumer groups, random IDs, and conditional timeouts to minimize flaky tests.
5. Collect broker logs, consumer logs, and JUnit reports on failure.
6. Configure critical architecture, module, broker, and database jobs as **required checks** under branch protection/ruleset policies.

Common build commands:

```bash
# Maven Wrapper
./mvnw test

# Run a specific broker integration test for debugging
./mvnw -Dtest=PaymentKafkaIntegrationTests test

# Gradle Wrapper
./gradlew test

# Run a specific test by class name
./gradlew test --tests "com.example.shop.payment.internal.PaymentKafkaIntegrationTests"
```

Do not use `@Disabled`, `-DskipTests`, `-x test`, or `continue-on-error: true` on mandatory jobs without a clear alternative mechanism. If a local environment lacks Docker, unit/contract tests can run first; **CI still needs an environment capable of running broker integration tests** if that is a required gate.

### Avoiding Blind Timeout Increases

When tests occasionally fail, check:

- Are the broker and consumer group ready and partitions assigned?
- Was the event consumed by another consumer in the same group?
- Did the message fail deserialization or route incorrectly?
- Is the assertion checking the message with the matching `eventId`/`orderId`?
- Did the listener hit a transaction/DB lock or retry?

Simply increasing timeouts can slow down tests without fixing the root cause. Prefer **conditional waiting on state**, isolated configuration, and diagnostic logging.

## 18. Diagnostic Workflow When an Event Is Sent but the Consumer Never Receives It

An ordered checklist:

| Step | Question |
| --- | --- |
| 1. Domain publisher | Was `OrderPlaced` actually published by real business behavior? |
| 2. Externalization | Did the adapter or Spring Modulith configuration select this event for externalization? |
| 3. Producer | Did `KafkaTemplate` send to the right topic/key, and did the send result succeed without errors? |
| 4. Serializer | Do the payload and headers/type info match the contract? |
| 5. Broker | Does the topic/queue exist, and is the broker reachable from the test runner? |
| 6. Consumer | Are the group, subscription, partition assignment, or queue binding correct? |
| 7. Deserializer | Does the consumer read the right schema and trusted types? |
| 8. Listener | Is the listener registered as a bean, throwing exceptions, or blocked by a transaction? |
| 9. Domain effect | Did `PaymentRequestService` run, and was the DB state committed? |
| 10. Retry/recovery | Was there a redelivery, DLQ entry, duplicate, or reprocessed record? |

When only `Scenario.publish(...)` passes while the Kafka integration test sees no record, prioritize checking the **externalization adapter, serializer, and broker**. When the broker has the record but domain state does not change, inspect the **consumer, deserialization, listener, and persistence**.

Do not “fix” things by exposing internal repositories to the public API just to test; transport errors must be resolved at the right layer.

## 19. Practice Exercises and Self-Check Questions

**Exercise 1.** `ApplicationModules.verify()` passes, yet `payment` receives no `OrderPlacedMessage` from Kafka. Is architecture verification enough to conclude messaging works?

**Answer:** No. `verify()` checks static type dependencies and module boundaries; it does not execute Kafka networking, serializers, or consumers. Broker integration tests and contract tests are needed.

**Exercise 2.** A Mockito test confirms `kafka.send("orders.placed.v1", key, message)` was called. Does that prove the broker accepted the message?

**Answer:** No. It only tests adapter mapping and invocation. A broker test with producer send results and a consumer observing the record is required.

**Exercise 3.** Why do Kafka integration tests commonly need `Awaitility` or a conditional wait mechanism?

**Answer:** Consumers process asynchronously. Completing the producer send does not mean the listener has finished. Conditional waiting avoids timing races and fixed `Thread.sleep` delays.

**Exercise 4.** A message with a given `eventId` is delivered twice. What protection should the payment consumer have?

**Answer:** Durable idempotency keyed by `eventId`/business key, such as a unique constraint and proper transaction. Duplicate handling must be tested against the real implementation and DB state.

**Exercise 5.** Does simply replacing `@EventListener` with `@TransactionalEventListener(AFTER_COMMIT)` guarantee no messages are lost on process crash?

**Answer:** Not yet. A crash after DB commit but before publishing can still lose messages. An outbox/publication registry/recovery mechanism per design and fault-case tests are needed.

**Exercise 6.** When using `@ApplicationModuleTest` and `Scenario.publish(new OrderPlaced(...))`, have you definitely tested the Kafka serializer, topic, and consumer group?

**Answer:** No. `Scenario` tests interactions inside the Spring application context. The broker must be tested at the appropriate integration layer.

**Exercise 7.** `PaymentKafkaIntegrationTests` uses `@MockitoBean PaymentRequestService`. Does it confirm the database persisted `PaymentRequest` properly?

**Answer:** No. The mock confirms the call from the listener, not persistence. A database integration/end-to-end test with the real service is needed.

**Exercise 8.** If two parallel tests share the same consumer group ID, what can happen?

**Answer:** Consumers in the same group can split partitions, causing messages to go to the other test's consumer. Isolate groups/topics or design non-competing tests.

**Exercise 9.** Does Kafka guarantee global message ordering across all topics and partitions?

**Answer:** No. Offset ordering applies within each individual partition. Keys/partitions and business logic must be designed appropriately, and specific ordering assumptions must be tested.

**Exercise 10.** Does Testcontainers Kafka always run on every CI runner?

**Answer:** No. Tests require a Docker runtime, images, and proper network configuration; CI must be prepared accordingly. Never silently skip a required check if broker testing is a quality gate.

## 20. Checklist Before Accepting a Broker Event Flow

- **Module boundaries:** `OrderPlaced` and `OrderPlacedMessage` are exposed contracts; concrete adapters and listeners live inside their owning modules.
- **Business signal:** the publisher externalizes events only at the right transactional timing.
- **Routing:** topic/exchange, key/routing key, headers, version, and environment match.
- **Serializer:** JSON/Avro/Protobuf are tested against real consumer contracts.
- **Producer:** has mapping tests and broker integration tests proving records are genuinely written.
- **Consumer:** has real broker tests proving deserialization and listener execution.
- **Effects:** has integration tests verifying DB/business effects, not just mocked methods.
- **Errors:** has strategies for retries, DLQ, duplicates/idempotency, ordering, and crash handling.
- **Transactions:** clearly understands the intended consistency between DB and broker; does not assume exactly-once.
- **Architecture:** runs `ApplicationModules.verify()` to block cycles, internal API access, and invalid `allowedDependencies`.
- **Module tests:** uses `@ApplicationModuleTest` and `Scenario` for event publish/consume behavior inside the Spring context.
- **CI:** critical unit, contract, module, and broker/database integration tests actually run and are required checks.

**Key takeaway:** Testing events across a message broker in Spring Modulith must confirm that **business events are properly externalized, payloads traverse a real broker, and consumers produce expected outcomes**. Unit tests and `Scenario` help isolate the Spring side, but do not replace testing serializers, topics, consumer groups, transactions, retries, and idempotency. Combine broker integration tests with `ApplicationModules.verify()`, `@ApplicationModuleTest`, database tests, and CI quality gates to protect both architecture and messaging flows as the system evolves.
