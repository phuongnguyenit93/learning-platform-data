# Testing Consumers and Producers at Boundaries in Spring Modulith

## 1. What Does Boundary-Based Testing Mean?

In the **Messaging testing** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` course, an event flow can travel from order business logic to a broker and then be handled by an inventory module. If there is only a single end-to-end test checking “after placing an order, inventory decreases”, when that test fails it is hard to know whether the bug is in the publisher, serializer, routing, listener, transaction, or database.

**Testing producers and consumers at boundaries** means placing tests at **communication points with clear contracts**:

- **Outbound boundary (producer):** from an application/domain event or use case to an outgoing message. Verify **the right message, destination, key, and metadata**, then test the adapter against a broker when needed.
- **Inbound boundary (consumer):** from a record received from the broker to a use case invocation inside the module. Verify **correct payload reading, validation, invoking the right business logic, and error handling per policy**.
- **Contract boundary:** ensure both sides agree on message format, version, data types, and semantics.
- **Infrastructure boundary:** ensure the broker, serializer, consumer group, and acknowledgments work properly under real configuration.

`ApplicationModules.verify()` protects the **static dependency graph and module APIs**, while `@ApplicationModuleTest`, unit tests, contract tests, and integration tests protect **behavior as messages cross each boundary**. One type of test does not automatically replace the others.

After this lesson, you will be able to read a message flow diagram and pinpoint where to place tests; write unit tests for both adapters; distinguish mocking Kafka from testing real Kafka; verify contracts, duplicates, retries, and transactions; and organize CI quality gates to prevent integration bugs and regressions.

## 2. A Business Flow Crossing Two Boundaries

Suppose a retail application has three application modules:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderConfirmed.java
│   └── OrderApplicationService.java
├── messaging
│   ├── InventoryReservationRequested.java
│   └── internal
│       └── ReservationEventProducer.java
└── inventory
    └── internal
        ├── ReservationMessageConsumer.java
        └── ReservationService.java
```

Under the default module detection strategy, `ordering`, `messaging`, and `inventory` are three application modules. `OrderConfirmed` and `InventoryReservationRequested` reside in their respective module root packages, while the adapters are kept internal.

Expected flow:

```mermaid
flowchart LR
    A["ordering: confirm order"] --> B["OrderConfirmed"]
    B --> C["messaging.internal.ReservationEventProducer"]
    C -->|"Outbound boundary"| K[("Kafka topic")]
    K -->|"Inbound boundary"| D["inventory.internal.ReservationMessageConsumer"]
    D --> E["inventory.internal.ReservationService"]
```

Here:

1. `ordering` completes order confirmation and publishes `OrderConfirmed` inside Spring.
2. The producer adapter in `messaging` converts the domain event into a **transport message**.
3. Kafka receives the message on the `inventory.reservations.v1` topic.
4. The consumer adapter in `inventory` reads the message and forwards it to the `ReservationService` use case.
5. The use case executes inventory reservation logic; persistence, transactions, and deduplication are separate responsibilities of the business layer.

The **outbound boundary** does not end when a Java method is called if the system requires proof that the broker received the record. The **inbound boundary** does not end when Kafka delivers the message if business logic has not completed processing. Therefore, different testing levels are needed.

## 3. Distinguishing Domain Events, Wire Messages, and Business Outcomes

Domain event of the `ordering` module:

```java
// ordering/OrderConfirmed.java
package com.example.shop.ordering;

import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        String sku,
        int quantity
) {
}
```

Message meant for transport:

```java
// messaging/InventoryReservationRequested.java
package com.example.shop.messaging;

import java.util.UUID;

public record InventoryReservationRequested(
        UUID eventId,
        UUID orderId,
        String sku,
        int quantity
) {
}
```

The two types have identical fields in the example for clarity, but **do not have to be the same Java type**. Domain events can evolve with the business model, whereas the wire contract must remain compatible with running consumers and schema evolution rules.

| Information | Producer Role | Consumer Role |
| --- | --- | --- |
| `eventId` | Generated once per business event, kept identical on retries of the same event | Detects redelivery/duplicates and supports idempotency |
| `orderId` | Business identifier, potentially used as Kafka key | Links reservation request to the order |
| `sku` | Product code requested for reservation | Checks product and stock availability |
| `quantity` | Positive integer quantity per contract | Validates before calling the use case |
| Topic/version | Selects channel and contract version | Subscribes to and decodes the right channel |
| Headers/correlation | Attaches trace, tenant, or schema version if required by design | Traces and routes based on metadata |

The **boundary contract** encompasses **data, encoding, topic, key, headers, and error-handling semantics**, not just the field list.

In the example, only `eventId` is used to identify the same event. A new order event for the same `orderId` could be a distinct event; do not arbitrarily use `orderId` alone to deduplicate every flow unless business rules allow it.

## 4. Outbound Adapter: Responsible Only for Mapping and Sending Messages

Example adapter inside the `messaging` module:

```java
// messaging/internal/ReservationEventProducer.java
package com.example.shop.messaging.internal;

import com.example.shop.messaging.InventoryReservationRequested;
import com.example.shop.ordering.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;

@Component
class ReservationEventProducer {

    static final String TOPIC = "inventory.reservations.v1";

    private final KafkaTemplate<String, InventoryReservationRequested> kafka;

    ReservationEventProducer(
            KafkaTemplate<String, InventoryReservationRequested> kafka) {
        this.kafka = kafka;
    }

    @EventListener
    void on(OrderConfirmed event) {
        var message = new InventoryReservationRequested(
                event.eventId(),
                event.orderId(),
                event.sku(),
                event.quantity()
        );

        kafka.send(TOPIC, event.orderId().toString(), message);
    }
}
```

The adapter receives `OrderConfirmed` and sends `InventoryReservationRequested` via `KafkaTemplate`. The example focuses on **mapping and routing**; it does not yet handle the asynchronous result returned from `send(...)` or reliability on database commit. A production adapter needs explicit policies for send failures, retries, observability, and transactional publication.

The producer does not call `inventory.internal.ReservationService`, thus avoiding a direct `messaging → inventory` type dependency just because inventory consumes the message.

### What Does This Boundary Need to Verify?

1. Does it receive **the right domain event** and construct **the right transport message**?
2. Does the message preserve `eventId`, `orderId`, `sku`, and `quantity`?
3. Are the topic, Kafka key, headers, and schema version right?
4. If Kafka fails to send, how does the system **observe, handle, or record** the error per policy?
5. Does it send **one message** or accidentally duplicate sends due to two externalization mechanisms running simultaneously?

Questions 1–3 are mostly answered by unit/contract tests; questions 4–5 require error-path and integration tests using real mechanisms.

## 5. Unit Testing the Outbound Boundary with Mockito

Place the test in the same `messaging.internal` package to access the package-private class:

```java
// src/test/java/com/example/shop/messaging/internal/ReservationEventProducerTests.java
package com.example.shop.messaging.internal;

import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import com.example.shop.messaging.InventoryReservationRequested;
import com.example.shop.ordering.OrderConfirmed;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.kafka.core.KafkaTemplate;

class ReservationEventProducerTests {

    @Test
    void mapsEventAndRoutesByOrderId() {
        @SuppressWarnings("unchecked")
        KafkaTemplate<String, InventoryReservationRequested> kafka =
                mock(KafkaTemplate.class);

        var producer = new ReservationEventProducer(kafka);
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        producer.on(new OrderConfirmed(eventId, orderId, "SKU-01", 3));

        verify(kafka, times(1)).send(
                eq("inventory.reservations.v1"),
                eq(orderId.toString()),
                argThat(message ->
                        message.eventId().equals(eventId)
                                && message.orderId().equals(orderId)
                                && message.sku().equals("SKU-01")
                                && message.quantity() == 3)
        );
    }
}
```

**What the test proves:** adapter mapping, topic, key, and calling `KafkaTemplate.send` once with the right object.

**What the test does not prove:** whether Spring registered `@EventListener`, whether the Kafka serializer encodes properly, whether the broker accepts the record, or whether the consumer processes it properly. Because `KafkaTemplate` is mocked, there is no real network or broker.

Besides success tests, test error conditions if the adapter processes the `send(...)` result. For example, when the `CompletableFuture` fails, the adapter must log, record publication status, retry, or throw per policy. Do not assume ignoring the `send` result guarantees delivery succeeded.

## 6. Verifying That Events Actually Reach the Outbound Adapter

A unit test calling `producer.on(...)` directly bypasses Spring's event dispatch mechanism. When you need to confirm annotations and bean wiring, test at the application module scope.

Example test for `messaging`, using a mock transport:

```java
// src/test/java/com/example/shop/messaging/OutboundModuleTests.java
package com.example.shop.messaging;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

import com.example.shop.ordering.OrderConfirmed;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.Scenario;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@ApplicationModuleTest
class OutboundModuleTests {

    @MockitoBean
    KafkaTemplate<String, InventoryReservationRequested> kafka;

    @Test
    void springEventTriggersOutboundAdapter(Scenario scenario) {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        scenario.publish(
                new OrderConfirmed(eventId, orderId, "SKU-01", 3)
        );

        verify(kafka, timeout(2000)).send(
                eq("inventory.reservations.v1"),
                eq(orderId.toString()),
                any(InventoryReservationRequested.class)
        );
    }
}
```

Under default configuration, `@EventListener` usually runs synchronously; `timeout(...)` makes the assertion resilient to async transitions, **without** replacing the payload checks of unit tests. If the event is only processed after transaction commit, set up the appropriate transaction scenario; `Scenario.publish(...)` does not by itself guarantee a commit.

**Version note:** `@MockitoBean` belongs to modern Spring Test (Spring Framework 6.2+); projects on older generations may need a different mock bean mechanism. `Scenario` and `@ApplicationModuleTest` require the appropriate Spring Modulith test dependency. The goal is keeping the adapter package-private in `messaging.internal` while testing that Spring dispatches events to it.

This test **does not** test real Kafka. If the flow uses Spring Modulith event externalization instead of a manual `@EventListener`, write a module test for the configured routing mechanism, and avoid enabling two externalization paths for the same event which would cause duplicate sends.

## 7. Inbound Adapter: Only Forwarding Messages into the Use Case

Kafka consumer belonging to the `inventory` module:

```java
// inventory/internal/ReservationMessageConsumer.java
package com.example.shop.inventory.internal;

import com.example.shop.messaging.InventoryReservationRequested;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
class ReservationMessageConsumer {

    private final ReservationService reservations;

    ReservationMessageConsumer(ReservationService reservations) {
        this.reservations = reservations;
    }

    @KafkaListener(
        topics = "inventory.reservations.v1",
        groupId = "inventory-reservation"
    )
    void on(InventoryReservationRequested message) {
        if (message.eventId() == null
                || message.orderId() == null
                || message.sku() == null
                || message.sku().isBlank()
                || message.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid reservation request");
        }

        reservations.reserve(
                message.eventId(),
                message.orderId(),
                message.sku(),
                message.quantity()
        );
    }
}
```

Internal business service inside the module:

```java
// inventory/internal/ReservationService.java
package com.example.shop.inventory.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class ReservationService {

    void reserve(UUID eventId, UUID orderId, String sku, int quantity) {
        // In a real application: check idempotency, inventory conditions,
        // update data and transaction; example omits implementation.
    }
}
```

The **inbound boundary** should not contain all business logic and persistence. It is responsible for receiving data, validating input at the boundary, mapping into a use case call, and letting the error handler policy decide retry/DLT on errors.

Here the consumer uses `InventoryReservationRequested` from `messaging`'s API, creating a static dependency edge **`inventory → messaging`**. This direction must be permitted if `inventory` declares `allowedDependencies`. A message arriving from Kafka does not by itself prove the message is trustworthy or contract-compliant; validation also depends on schema and security policies.

## 8. Unit Testing the Inbound Boundary: Mapping and Invalid Input

Place the test in `inventory.internal`, using Mockito to isolate business logic:

```java
// src/test/java/com/example/shop/inventory/internal/ReservationMessageConsumerTests.java
package com.example.shop.inventory.internal;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import com.example.shop.messaging.InventoryReservationRequested;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class ReservationMessageConsumerTests {

    @Test
    void delegatesValidMessageToReservationUseCase() {
        ReservationService service = mock(ReservationService.class);
        var consumer = new ReservationMessageConsumer(service);
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();

        consumer.on(new InventoryReservationRequested(
                eventId, orderId, "SKU-01", 3
        ));

        verify(service).reserve(eventId, orderId, "SKU-01", 3);
    }

    @Test
    void rejectsInvalidQuantityWithoutCallingUseCase() {
        ReservationService service = mock(ReservationService.class);
        var consumer = new ReservationMessageConsumer(service);

        assertThrows(IllegalArgumentException.class, () ->
                consumer.on(new InventoryReservationRequested(
                        UUID.randomUUID(), UUID.randomUUID(), "SKU-01", 0
                )));

        verifyNoInteractions(service);
    }
}
```

These two tests verify **decisions at the inbound adapter**. When validation fails, the listener throws an error; how the **Kafka error handler/retry/DLT** handles that error depends on container configuration and must be verified with dedicated tests.

Do not conclude you have tested inventory reservation correctness because `ReservationService` is mocked. Unit tests only verify use case invocation and validation branches, with no database or stock concurrency.

### Why Not Mock the Entire Message Broker in Every Test?

Mocking is a good choice when testing **transformation/orchestration functions**; it helps catch bugs early and diagnose easily. However, a consumer unit test **does not start `@KafkaListener`** and **does not deserialize messages**. An out-of-unit test is needed to confirm the real adapter is invoked by the broker.

## 9. Contract Testing in the Middle: Schemas Independent of One Side

If producer and consumer share `InventoryReservationRequested`, a JSON round-trip test can be written as follows:

```java
package com.example.shop.messaging;

import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class InventoryReservationContractTests {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void canEncodeAndDecodeWireMessage() throws Exception {
        var original = new InventoryReservationRequested(
                UUID.randomUUID(), UUID.randomUUID(), "SKU-01", 3
        );

        byte[] json = mapper.writeValueAsBytes(original);
        var decoded = mapper.readValue(
                json, InventoryReservationRequested.class
        );

        assertThat(decoded).isEqualTo(original);
    }
}
```

This is a basic step showing the object can be encoded and decoded under test configuration. However, **round-tripping with the same mapper can hide compatibility bugs**: both sides using the same faulty encoding will still pass the test.

To test contracts substantively:

- Maintain **independent JSON/Avro/Protobuf fixtures** matching the published contract; test both reading old fixtures and producing current payloads.
- Verify field names, numeric types, ID formats, required fields, defaults, and out-of-domain values.
- Ensure schema versions and evolution policies (adding optional fields, renaming, removing fields) stay compatible with running consumers.
- Check headers/correlation IDs, keys, content types, and routing when they are part of the contract.
- If using a schema registry, verify compatibility policies against deployed versions.
- Do not serialize JPA entities or sensitive information just to save DTO mapping effort.

Another perspective: **the producer is responsible for producing contract-compliant messages**, while **the consumer is responsible for accepting contracts it commits to support**. Both test suites must check the same managed specification, not just match the current Java class.

## 10. Broker Level: What Must Be Proven at Each Boundary?

When integrating real Kafka or RabbitMQ (e.g., via Testcontainers), separate two tests instead of having only one “everything flows end-to-end” scenario.

| Test | Trigger Point | Observation | What Is Proven |
| --- | --- | --- | --- |
| **Producer → broker** | Invoke real behavior/domain event | An independent test consumer/group reads the record from the topic | Spring wiring, mapping, serialization, topic/key, and broker acceptance |
| **Broker → consumer** | Test producer sends fixture message directly to broker | Consumer listener calls use case or creates business state | Subscription, deserialization, listener wiring, and inbound mapping |
| **End-to-end** | Invoke source business logic | Final database/business outcome | Flow connecting multiple boundaries, though failures can be harder to isolate |
| **Contract** | Fixture/schema | Payload encode/decode | Contract compatibility independent of network |

```mermaid
flowchart TD
    A["Producer boundary test"] --> P["Invoke behavior emitting event"]
    P --> K1[("Real broker")]
    K1 --> PROBE["Independent test consumer reads record"]
    B["Consumer boundary test"] --> SEND["Test producer sends fixture to broker"]
    SEND --> K2[("Real broker")]
    K2 --> LISTENER["Consumer app processes"]
    LISTENER --> EFFECT["Observe use case / DB"]
```

At the broker level, verify **the topic/queue exists**, the consumer is ready, groups do not compete for records, serializers match, and wait conditions are explicit. `Thread.sleep(100)` is an unreliable way to wait in CI.

## 11. Integration Test Example for the Inbound Adapter with Kafka Testcontainers

The example below boots real Kafka, sends a **fixture message** directly to the topic, and verifies that the listener receives it and calls the use case. `ReservationService` is intentionally mocked so the test focuses on the inbound boundary without testing the database.

```java
// src/test/java/com/example/shop/inventory/internal/ReservationConsumerKafkaIT.java
package com.example.shop.inventory.internal;

import static org.mockito.Mockito.timeout;
import static org.mockito.Mockito.verify;

import com.example.shop.messaging.InventoryReservationRequested;
import java.util.UUID;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.config.TopicBuilder;
import org.apache.kafka.clients.admin.NewTopic;
import org.springframework.context.annotation.Bean;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.kafka.KafkaContainer;
import org.testcontainers.utility.DockerImageName;

@SpringBootTest
@Testcontainers
class ReservationConsumerKafkaIT {

    @Container
    static final KafkaContainer KAFKA = new KafkaContainer(
            DockerImageName.parse("apache/kafka:3.8.0")
    );

    @DynamicPropertySource
    static void broker(DynamicPropertyRegistry properties) {
        properties.add("spring.kafka.bootstrap-servers",
                KAFKA::getBootstrapServers);
    }

    @TestConfiguration
    static class TopicConfig {
        @Bean
        NewTopic reservationTopic() {
            return TopicBuilder.name("inventory.reservations.v1")
                    .partitions(1).replicas(1).build();
        }
    }

    @Autowired
    KafkaTemplate<String, InventoryReservationRequested> kafka;

    @MockitoBean
    ReservationService reservations;

    @Test
    void brokerMessageReachesInventoryBoundary() throws Exception {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        var message = new InventoryReservationRequested(
                eventId, orderId, "SKU-01", 3
        );

        kafka.send("inventory.reservations.v1",
                orderId.toString(), message).get(10, TimeUnit.SECONDS);

        verify(reservations, timeout(15000))
                .reserve(eventId, orderId, "SKU-01", 3);
    }
}
```

**Configuration prerequisites:** requires Spring Kafka producer/consumer with appropriate serializer/deserializer (e.g., JSON), JUnit Jupiter, Testcontainers Kafka/JUnit, Spring Test supporting `@MockitoBean`, and an available Docker engine. The `TopicConfig` class above creates the topic for the example, though real configurations must ensure the broker/listener does not start before the topic is ready. The test uses images and APIs compatible with modern Testcontainers versions; align dependencies and image versions with your project's BOM.

You can use `spring.kafka.consumer.properties.spring.json.value.default.type` or another `JsonDeserializer` setting so the consumer knows the `InventoryReservationRequested` type, while configuring trusted packages to the required scope. This test **does not automatically supply** all necessary JSON configuration.

**Verification scope:** the broker receives the message, the Spring Kafka consumer deserializes and calls the listener, and the listener passes the right parameters to `ReservationService`. Because the service is mocked, it **does not** confirm that inventory is persisted/committed or that duplicates are safely handled.

### Test Naming and Build Tools

The `*IT` suffix is commonly used for integration tests and may **not be discovered by Maven Surefire by default**. If named as in the example, configure Failsafe or the corresponding test runner to ensure CI actually executes it. Another option is naming it `ReservationConsumerKafkaTests` and running it in a properly configured test task. Never treat “mvn verify” as proof the test ran if Failsafe has not been declared.

## 12. Integration Test Example for the Outbound Adapter: Observing the Broker from Outside

To verify the producer boundary, the test **should not call `KafkaTemplate.send(...)` itself**, because doing so bypasses the adapter under test. Instead:

1. Start `ReservationEventProducer` and a Kafka test broker.
2. Create a **test-only consumer** belonging to a **separate group** from the business consumer.
3. Wait for the consumer to be assigned partitions or configure offsets appropriately.
4. Publish `OrderConfirmed` into the Spring context via a real stimulus; ideally invoke `ordering` behavior that confirms an order.
5. Have the test consumer `poll(...)` the record from the `inventory.reservations.v1` topic.
6. Verify the `orderId` key, `eventId`, `sku`, `quantity`, and headers/serialization.

Java pseudocode example illustrating the observation point:

```java
// Pseudocode: pollConsumer is a test helper already subscribed and ready.
UUID eventId = UUID.randomUUID();
UUID orderId = UUID.randomUUID();

springEvents.publishEvent(
        new OrderConfirmed(eventId, orderId, "SKU-01", 3)
);

var record = pollConsumer.pollUntil(record ->
        record.value().eventId().equals(eventId));

assertThat(record.topic())
        .isEqualTo("inventory.reservations.v1");
assertThat(record.key()).isEqualTo(orderId.toString());
assertThat(record.value().sku()).isEqualTo("SKU-01");
assertThat(record.value().quantity()).isEqualTo(3);
```

This is **illustrative pseudocode**, not a built-in `pollUntil` method in the Kafka API. Write a helper using `KafkaConsumer.poll(Duration)` or use a test utility supporting record waiting/reading, with appropriate timeouts, match predicates, and partition assignment handling.

Strength: the test observes **the record traversing the broker** from outside the producer, so it can catch wrong topics, keys, serializers, and configurations. Limitation: it does not yet prove the business consumer processed the record or updated the database properly.

**Do not share the production service's consumer group for the observer test**, because Kafka splits partitions among members of the same group. The observer test might accidentally steal records from the business consumer and cause flaky tests.

## 13. Who Is Responsible for ACKs, Errors, and Retries?

Producer/consumer boundaries need an **error contract**, not just a data contract.

**On the producer:**

- `KafkaTemplate.send(...)` completes with an asynchronous result or error; the Java method returning does not mean the broker received it.
- You must decide how send failures are reported, retried, recorded as publications, or routed to recovery channels.
- For events originating inside a DB transaction, a consistency policy between business commits and externalization is required.

**On the consumer:**

- When a listener throws an error, the container/error handler decides retries, seeks, recovery, DLT forwarding, and acknowledgments per configuration.
- An undeserializable message usually fails **before** the `@KafkaListener` method is invoked.
- When a use case partially fails, define whether offsets/acks should be committed.
- A record may be redelivered; idempotency is a critical business responsibility.

| Failure Point | Small Test | Integration Test |
| --- | --- | --- |
| Wrong producer mapping | `ReservationEventProducer` unit test | Test real record on broker |
| Serializer bug | Contract test fixture | Producer/consumer broker integration |
| Broker unavailable | Test send-future failure handling | Fault/recovery test |
| Invalid message | `ReservationMessageConsumer` unit test | Error handler / DLT integration |
| Transient use case error | Service/error policy unit test | Retry/backoff and ack behavior |
| Duplicate message | Idempotency rule unit test | DB + broker test guaranteeing single effect |

**Do not infer end-to-end exactly-once** from a successful Kafka send or a unit test `verify(..., times(1))`. Real consumers must implement deduplication when required by business rules.

## 14. Transaction Boundaries and Publishing Before Commit

Suppose `ordering` saves an order inside a transaction and publishes `OrderConfirmed`. If the adapter uses a synchronous `@EventListener` and immediately sends to Kafka, the following can happen:

```mermaid
sequenceDiagram
    participant DB as Database
    participant App as Ordering transaction
    participant Broker as Kafka
    App->>DB: Save order (uncommitted)
    App->>Broker: Publish InventoryReservationRequested
    Broker-->>App: Message acknowledged
    App->>DB: Rollback transaction
    Note over DB,Broker: Broker has message even though order never committed
```

You can use `@TransactionalEventListener(phase = AFTER_COMMIT)` to trigger sending only after the relevant transaction commits. However, that **does not guarantee atomicity between DB and broker**: the process can still crash after DB commit and before the message finishes sending.

Depending on reliability requirements, consider a transactional outbox, Spring Modulith's event publication registry and externalization according to your version/configuration, or other recovery approaches. These are **design choices**, not built-in guarantees provided by an annotation alone.

Cases to test across the boundary:

1. **Successful commit:** outbound publication eventually appears on the broker.
2. **Rollback:** do not externalize events contradicting business state, if that is policy.
3. **Broker error after commit:** error trace exists and recovery proceeds per the chosen mechanism.
4. **Consumer redelivery:** do not create two reservations for the same `eventId` if business rules require idempotency.
5. **Consumer database error:** retry/ack policy does not falsely mark completion.

`@ApplicationModuleTest` can help verify internal events, while DB + broker + crash/recovery cases require integration/fault tests under appropriate conditions.

## 15. Idempotency and Duplicate Testing at the Consumer Boundary

A common strategy is storing a record of **processed `eventId`s** alongside the business effect in a transaction. For the inventory reservation example:

```text
BEGIN TRANSACTION
  INSERT processed_event(event_id) -- UNIQUE(event_id)
  CREATE/UPDATE reservation(order_id, sku, quantity)
COMMIT
```

This is a **conceptual model**, not verbatim SQL for every database. Handle unique constraint collisions, contention across multiple consumer instances, and rollback rules so an event is never marked “processed” when the business effect fails.

A reliable duplicate test must:

- Send the same message with the **same `eventId`** twice through the consumer path.
- Run the real `ReservationService` implementation and a suitable database, **without mocking the service**.
- Wait for both deliveries/processing paths to finish via an observable mechanism.
- Assert that **only one reservation / effective change** is recorded.
- Verify there is no data corruption or loss of ability to process subsequent messages.

If an integration test using a mock only checks `verify(service, times(2)).reserve(...)`, you only know the listener received it twice, **not that deduplication worked**.

## 16. Message Boundaries and Application Module Boundaries Do Not Completely Overlap

In the current example, Java type edges include:

```mermaid
flowchart LR
    M["messaging.internal.ReservationEventProducer"] --> O["ordering.OrderConfirmed"]
    I["inventory.internal.ReservationMessageConsumer"] --> D["messaging.InventoryReservationRequested"]
    M --> K[("Kafka")]
    K --> I
```

Under the default module detection strategy:

- `messaging → ordering` because the producer adapter references `OrderConfirmed`.
- `inventory → messaging` because the consumer references `InventoryReservationRequested`.
- **The Kafka path** does not itself create a direct Java dependency edge `ordering → inventory`.

JUnit architecture test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` detects static violations it can identify: module cycles, unexposed API access, and dependencies outside `allowedDependencies`. It **does not prove** the broker receives records, consumer groups run, or idempotency works.

You can use `@ApplicationModuleTest` and `Scenario` to trigger **domain events** and verify that the adapter listener is called within a single module's scope. Verifying that Kafka received the message and the consumer processed it requires broker/integration tests as covered above.

**Do not promote internal Kafka listeners or repositories to the root package just to test them.** Tests can live in the same internal package (unit) or verify through **message contracts / public effects** (module/integration).

## 17. Test Selection Matrix by Change Type

| Change | Producer Boundary | Consumer Boundary | Contract/Broker | Architecture |
| --- | --- | --- | --- | --- |
| Change topic or key | Producer unit & broker producer test | Subscription test if needed | Verify real topic/key | `verify()` does not know valid topic names |
| Add message field | Producer mapping | Consumer parsing/validation | Fixture/schema compatibility | Check module types/relations if affected |
| Change quantity validation | Producer unit if rules exist | Negative unit cases | Invalid-message/DLT test if needed | Does not replace business tests |
| Change retry mechanism | Producer failure policy | Consumer error handler | Fault/broker test | Does not guarantee retries |
| Add idempotency | Resend same `eventId` | Domain state test | DB + broker duplicate test | Does not evaluate runtime duplicates |
| Split package or module | Test adapter behavior unchanged | Test listener | Regression tests | `ApplicationModules.verify()` is crucial |
| Switch `@EventListener` to after-commit | Stimulus/commit test | Not necessarily changed | Transaction + broker test | Dependency rules still needed |

This matrix avoids two extremes: running real Kafka for every minor assertion, or relying solely on mocks when live flows depend completely on serialization and consumer groups.

## 18. Putting Boundary Tests into CI Quality Gates

A practical CI pipeline can separate fast and slow tests:

```mermaid
flowchart TD
    PR["Pull request"] --> ARCH["Architecture: ApplicationModules.verify()"]
    ARCH -->|"Fail"| BLOCK["Required check red"]
    ARCH -->|"Pass"| FAST["Producer + consumer unit tests"]
    FAST -->|"Fail"| BLOCK
    FAST -->|"Pass"| CONTRACT["Wire contract tests"]
    CONTRACT -->|"Fail"| BLOCK
    CONTRACT -->|"Pass"| BROKER["Broker integration tests"]
    BROKER -->|"Fail"| BLOCK
    BROKER -->|"Pass"| DOMAIN["DB, retry, duplicate, transaction tests"]
    DOMAIN -->|"Fail"| BLOCK
    DOMAIN -->|"Pass"| READY["Required checks passed"]
```

Execution commands depend on the project; for example:

```bash
# Maven unit and module tests
./mvnw test

# Gradle unit and module tests
./gradlew test

# If the project configures an integration verification lifecycle:
./mvnw verify
./gradlew check
```

**Do not assume** every class suffixed `*IT` runs during `mvn test`, or every integration test automatically belongs to `gradlew check`. Configure Maven Failsafe / Gradle `integrationTest` tasks or an equivalent runner and inspect actual reports.

For broker tests, runners need Docker/Testcontainers or a managed test broker; use isolated topics/groups and conditional waiting. Never let `@Disabled`, `-DskipTests`, `-x test`, or `continue-on-error: true` neutralize critical quality gates.

Configure branch protection/rulesets so mandatory jobs **actually block merges on failure**. Having a workflow without requiring checks to pass does not prevent regressions.

## 19. Diagnostic Checklist by Half-Flow

When an event fails to result in a reservation, split the problem into two halves before inspecting end-to-end:

### Producer → Broker

- Was `OrderConfirmed` published from **real business behavior**?
- Is the adapter a Spring bean and receiving the event at the right timing/transaction?
- Does mapping preserve `eventId`, `orderId`, `sku`, and `quantity`?
- Is it sending to the right topic/key and message type/headers?
- Did the serializer fail, the send future fail, or the broker become unavailable?
- Does the observer test use a dedicated group and finish subscribing/assigning before polling?

### Broker → Consumer

- Does the topic/queue exist, and did the consumer subscribe properly and get partition assignments?
- Is the consumer group competing for records with another test?
- Do the deserializer/schema/trusted packages match the message?
- Is `@KafkaListener` created and registered by Spring?
- Did validation reject the message; did the error handler trigger retry/DLT?
- Was the use case invoked with the right parameters and did the transaction commit?
- Is there redelivery, duplication, idempotency failure, or a race condition across multiple consumers?

### When to Return to the Full Flow?

When both independent boundary tests pass yet end-to-end still fails, check **alignment between contracts**, transactions, cross-process races, environment config, and topic/consumer initialization order. Testing each half narrows down root causes, but **does not automatically guarantee the halves fit together cleanly**.

## 20. Self-Check Exercises

**Question 1.** A Mockito test sees `KafkaTemplate.send(...)` called properly. Has it proven the Kafka broker received the record?

**Answer:** No. That is an outbound adapter unit test. A broker integration test with an independent observer consumer is needed to verify the real record across the network and serializer.

**Question 2.** A consumer unit test calls `ReservationMessageConsumer.on(...)` directly and verifies `ReservationService.reserve(...)`. Has `@KafkaListener` been tested?

**Answer:** No. It only tests method mapping/validation. A broker integration test is needed to verify listener container subscription, deserialization, and dispatch.

**Question 3.** Producer and consumer share the same Java record class, so JSON round-tripping succeeds. Is that enough for schema compatibility with an older consumer version?

**Answer:** No. Independent fixtures/schemas and compatibility checks across supported versions are required, not just a current round-trip.

**Question 4.** A Kafka test receives a message and runs `verify(mockService).reserve(...)`. Does it prove the inventory reservation committed in the database?

**Answer:** No. Mocking the use case isolates the inbound boundary without testing persistence; a database integration test with the real service is needed.

**Question 5.** A message with a given `eventId` is redelivered, and the system creates two reservations. Where should you fix and test this?

**Answer:** Design durable idempotency at the use case/database level and test duplicates using the consumer + database, ideally through broker integration as well.

**Question 6.** An adapter publishes to Kafka from `@EventListener` before the order-creation transaction commits. What is the risk?

**Answer:** A message can escape even if the transaction rolls back. Moving execution to after-commit reduces that risk, yet does not by itself solve crashes between DB and broker; consider an outbox/publication registry and fault tests.

**Question 7.** An outbound test uses the same Kafka consumer group as the business application. Why can it be flaky?

**Answer:** Members of the same group split partitions; records can go to another consumer instead of the test observer. Use a dedicated group and control partition assignment.

**Question 8.** `ApplicationModules.verify()` passes. Can you skip producer and consumer boundary tests?

**Answer:** No. `verify()` checks static dependencies; it does not test serializers, routing, listener registration, retries, or business effects.

**Question 9.** Does `ReservationConsumerKafkaIT` run during `mvn test` by default?

**Answer:** Never assume so. `*IT` names are commonly separated into Maven Failsafe; inspect test runner configuration, reports, and CI.

## 21. Summary and Pre-Merge Checklist

A reliable **boundary-based** test suite should include:

- **Producer unit test:** verifies mapping, topic, key, headers, and send failure handling per policy.
- **Producer Spring/module test:** verifies real domain events trigger the adapter without duplicate externalization.
- **Wire contract test:** independent fixtures/schemas protecting cross-version compatibility.
- **Producer broker integration:** uses a dedicated test consumer observing real records.
- **Consumer unit test:** validation, mapping, and error branches before invoking the use case.
- **Consumer broker integration:** verifies subscription, deserialization, listener dispatch, and correlation.
- **Domain/database integration:** verifies reservations, transactions, duplicate/idempotency handling, and concurrency.
- **Fault tests:** retries, DLT, broker unavailable, and transaction edge cases as needed.
- **Architecture test:** `ApplicationModules.verify()` protects module APIs, `allowedDependencies`, and static cycles.
- **CI required checks:** all critical test groups actually execute and fail the pipeline on errors.

**Key takeaway:** Testing producers and consumers at boundaries means **separating emission points, transport contracts, and reception points so each test has a clear observation responsibility**. Outbound unit tests do not replace broker tests; inbound mock tests do not replace persistence; static verification does not replace messaging runtime checks. Combine `@ApplicationModuleTest`, `ApplicationModules.verify()`, contract tests, broker/database integration tests, and CI to catch drift early while still isolating root causes when an event flow fails.
