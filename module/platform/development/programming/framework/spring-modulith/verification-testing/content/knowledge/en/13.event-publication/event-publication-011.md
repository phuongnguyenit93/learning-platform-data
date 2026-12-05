# Event Externalization and Message Contracts

## 1. From Internal Application Events to Messages for External Systems

Spring Modulith encourages application modules to communicate via events so the publishing module does not have to know every receiving module. For example, `orders` publishes `OrderPlaced`, and `inventory` receives it via `@ApplicationModuleListener` to reserve stock. However, an external system—such as an independent shipping service—cannot directly register a Spring application listener inside the same `ApplicationContext`.

**Event externalization** is the mechanism of selecting certain Spring application events and sending them over messaging infrastructure such as Kafka, AMQP, JMS, or Spring Messaging. It acts as a **bridge between internal events and out-of-process systems**.

A **message contract** is a verifiable agreement between producer and consumer regarding *which messages are sent, where they are routed, and what structure and semantics the payload and headers have*. If a producer changes a field, topic name, timestamp format, or key without preparing consumers, the source application may keep running fine while external integrations break.

Distinguish three layers:

| Layer | Scope | Example |
| --- | --- | --- |
| **Domain/application event** | Communication inside the Spring Modulith application. | `OrderPlaced` published from `orders`. |
| **Externalized message** | Data, headers, target, and key sent to a broker. | JSON `OrderPlacedMessageV1` to topic `orders.placed.v1`. |
| **Consumer side effect** | External system receives and processes the message. | Shipping service schedules delivery. |

**Sending a message does not mean the consumer has finished processing it.** A broker can acknowledge a publish before the external service reads it, commits its offset, or updates its database.

This lesson belongs to the **Event publication** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** module. The goal is to verify module boundaries with `ApplicationModules`, test source events with `@ApplicationModuleTest`, and extend into integration/contract tests for brokers, databases, and CI quality gates.

### Learning Objectives

After this lesson, you can:

1. Explain the difference between publishing an application event, externalizing to a broker, and consumer processing.
2. Select events for externalization with `@Externalized` or `EventExternalizationConfiguration`.
3. Design **targets**, **routing keys**, **headers**, **public payloads**, and schema versions.
4. Decouple external message contracts from JPA models and internal module structures.
5. Predict commit/rollback behavior, broker send failures, resubmission, and duplicate handling.
6. Write unit/contract tests for selection-mapping-routing and integration tests with real brokers.
7. Combine architectural boundary tests, publication tests, and message contract tests in CI.

## 2. The Externalization Flow in Spring Modulith

Spring Modulith-native event externalization operates on top of **transactional event listeners** paired with broker-specific senders. In a typical flow:

1. `OrderService` opens a transaction, updates data, and calls `publishEvent(new OrderPlaced(...))`.
2. Infrastructure determines which events should be externalized.
3. The Event Publication Registry—if configured with appropriate persistence—records a publication for the externalization target within the business transaction.
4. Once the source transaction **commits**, the externalization listener dispatches the message to the broker.
5. Infrastructure can map the payload to an external DTO, attach headers, and compute the routing target/key.
6. Once delivery to the broker is acknowledged according to the client mechanism, the publication can be marked completed.
7. External consumers receive the message per broker protocol and manage their own errors, retries, and idempotency.

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders.OrderService
    participant DB as Database
    participant App as ApplicationEventPublisher
    participant Ext as Spring Modulith Externalizer
    participant Registry as Event Publication Registry
    participant Broker as Message Broker
    participant Consumer as External Consumer

    Client->>Orders: place(orderId)
    Orders->>DB: Persist order in transaction
    Orders->>App: publishEvent(OrderPlaced)
    App->>Registry: Record publication for externalizer target
    Orders->>DB: Source COMMIT
    App-->>Ext: Deliver after commit
    Ext->>Ext: Select / map / headers / route
    Ext->>Broker: Publish OrderPlacedMessageV1
    Broker-->>Ext: Acknowledge per broker client
    Ext-->>Registry: Mark publication completed
    Broker-->>Consumer: Deliver message
    Consumer->>Consumer: Process and acknowledge independently
~~~

The diagram presents the logical flow and does not detail every thread, callback, or broker acknowledgment level. Consumers may process messages **after** the Registry marks the publication completed. Spring Modulith does not combine the source database transaction, the broker, and the consumer's database into a single distributed transaction.

### 2.1. Three Technical Steps of Externalization

| Step | Question | Testing value |
| --- | --- | --- |
| **Selection** | Should this event be externalized? | `OrderPlaced` is selected; `InternalPriceRecalculated` is excluded. |
| **Mapping** | What object is sent externally? | `OrderPlaced` maps to `OrderPlacedMessageV1`, without serializing JPA entities. |
| **Routing** | Which topic/target and key are used? | Topic `orders.placed.v1`, keyed by `orderId`. |

Failing to test each step individually invites integration bugs: the producer emits an event yet selection skips it; a message is sent yet leaks internal fields; or the payload is right while topic/key is wrong.

### 2.2. What Happens on Rollback?

If the source calls `publishEvent` inside a transaction that **rolls back**, a `PublishedEvents` test can still observe the publish call. However, the `AFTER_COMMIT` transactional externalization listener is **never triggered**, and the publication record written in the source transaction rolls back too.

Therefore, verify that **no message is sent when the transaction rolls back**, rather than asserting that `publishEvent` never ran. Side effects executed synchronously before commit by regular `@EventListener` methods do not automatically roll back with the database.

## 3. Broker Infrastructure Supported by Spring Modulith

Spring Modulith provides dedicated integration modules:

| Infrastructure | Artifact | Routing behavior |
| --- | --- | --- |
| **Apache Kafka** | `spring-modulith-events-kafka` | Logical target becomes the topic; routing key is used as the message key. |
| **AMQP** | `spring-modulith-events-amqp` | Logical routing key becomes the AMQP routing key; requires matching broker library/config such as Spring Rabbit. |
| **JMS** | `spring-modulith-events-jms` | Uses Spring JMS; does not support routing keys in the Kafka/AMQP style. |
| **Spring Messaging** | `spring-modulith-events-messaging` | Target is a `MessageChannel` bean name; routing info is forwarded via the `springModulith_routingTarget` header. |

All adapters involve **selection**, **payload**, and **routing**, yet the same target/key names do not carry identical infrastructure semantics everywhere. Brokers may require topics/exchanges/queues, serializers, ACLs, delivery acknowledgments, and specific topologies.

Example Gradle dependencies for Kafka, in an application already configured with Spring Boot and dependency version management:

~~~groovy
dependencies {
    implementation 'org.springframework.modulith:spring-modulith-events-kafka'
    implementation 'org.springframework.modulith:spring-modulith-starter-jdbc'
    implementation 'org.springframework.kafka:spring-kafka'

    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
    testImplementation 'org.springframework.kafka:spring-kafka-test'
}
~~~

**Distinct dependency roles:** `spring-modulith-events-kafka` supplies the externalization adapter; `spring-modulith-starter-jdbc` is an example persistence starter for the Event Publication Registry. The application also needs a JDBC driver/datasource, transaction manager, publication schema, and Kafka producer/serializer settings. Projects may use JPA/MongoDB or other registry persistence; JDBC is not mandatory everywhere.

Example broker configuration—**illustrative values**, not production endpoints:

~~~properties
spring.kafka.bootstrap-servers=localhost:9092
spring.kafka.producer.key-serializer=org.apache.kafka.common.serialization.StringSerializer
spring.kafka.producer.value-serializer=org.springframework.kafka.support.serializer.JsonSerializer
~~~

Serializer configuration must match the **mapped payload**, not just the original domain event. Operationally, topics and producer/consumer permissions should be provisioned via infrastructure workflows; do not assume every broker auto-creates topics.

## 4. Message Contracts: Never Arbitrarily Mirror Internal Models

A Spring application event is a Java object owned by the application. Serializing that raw object externally means refactoring a package name, field type, or internal detail can silently become a breaking change for consumers.

Design an **explicit external contract**:

| Contract element | Example | Reason stability matters |
| --- | --- | --- |
| **Event name** | `orders.placed` | Consistent business meaning. |
| **Schema version** | `1` | Consumers know how to interpret the payload. |
| **Event ID** | UUID | Deduplication when brokers or the registry retry. |
| **Aggregate ID** | `orderId` | Correlates with the business entity; serves as Kafka key. |
| **Occurred at** | ISO-8601 UTC | Business timestamp, distinct from send/receive timestamps. |
| **Payload** | `total`, `currency` | Data consumers actually require. |
| **Routing** | `orders.placed.v1` | Governed topic/target name. |
| **Headers** | `eventType`, `schemaVersion`, `eventId` | Supports observability/routing where supported by the broker. |

### 4.1. Example JSON Contract

~~~json
{
  "schemaVersion": 1,
  "eventId": "0f8b419b-8d34-4d96-8f05-536ae96559f1",
  "orderId": "96b97f50-2ad5-4a42-9f11-fc4c174f71d5",
  "occurredAt": "2026-11-26T01:30:00Z",
  "total": 129900.00,
  "currency": "VND"
}
~~~

The JSON above is purely illustrative, not a live system record. A solid contract must also specify:

- Whether `total` uses **decimal** or minor currency units (integer), plus rounding and precision rules.
- Which currency code standard `currency` follows and whether case matters.
- Whether `occurredAt` is always UTC and what sub-second precision applies.
- Which fields are **required**, optional, or nullable.
- How consumers handle unknown fields or higher message versions.
- Which sensitive fields are prohibited in messages, logs, and headers.

For example, changing `total` from `129900.00` to the string `"129900 VND"` breaks numeric consumers even though the producer's Java code still compiles.

### 4.2. A Message Is Not a Dump of the Entire Aggregate

Never emit `OrderEntity` along with JPA associations, Hibernate lazy proxies, sensitive payment data, or the entire customer profile merely because they are in scope. A contract should:

1. Contain just enough data for consumers to fulfill their committed responsibilities.
2. Provide stable event/aggregate identities.
3. Require no knowledge of internal classes or implementation packages.
4. Support schema evolution with backward/forward compatibility strategies.
5. Be stored and tested across deployment versions.

If consumers need extra data outside the contract, consider versioned extensions or a dedicated query API; never open the source module's database directly for "convenience."

## 5. Module Structure Example: orders Publishes, outbound Externalizes

Assume `ShopApplication` is in `com.example.shop`. Under direct sub-package module detection:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── internal
│   │   ├── OrderEntity.java
│   │   └── OrderRepository.java
│   └── events
│       ├── OrderPlaced.java
│       └── package-info.java
└── outbound
    ├── OrderExternalizationConfiguration.java
    ├── package-info.java
    └── contract
        └── OrderPlacedMessageV1.java
~~~

**The `orders` module is the publishing source.** The `outbound` module owns the policy translating domain events into public message contracts. `orders` does not import Kafka templates, Rabbit templates, or externally published DTOs. The Spring Modulith externalization adapter handles broker communication.

### 5.1. Internal Event Exposed via a Named Interface

File `orders/events/OrderPlaced.java`:

~~~java
package com.example.shop.orders.events;

import org.springframework.modulith.events.Externalized;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

@Externalized("orders.placed.v1")
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        BigDecimal total,
        String currency
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(occurredAt);
        Objects.requireNonNull(total);
        Objects.requireNonNull(currency);
    }
}
~~~

`@Externalized` is an **opt-in** marker selecting an event type for broker delivery. The value `orders.placed.v1` specifies the **logical target** (such as a Kafka topic name); it does not replace an event name or version field inside the payload.

File `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

The named interface permits the `outbound` module to depend on `orders`'s public event API. `@Externalized` selects externalization, while `@NamedInterface` governs **module boundaries**—two annotations solving two distinct concerns.

### 5.2. Source Service Saves Data and Publishes Inside a Transaction

File `orders/OrderService.java`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderEntity;
import com.example.shop.orders.internal.OrderRepository;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public void place(UUID orderId, BigDecimal total, String currency) {
        orders.save(new OrderEntity(orderId, total, currency));
        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(), orderId, Instant.now(), total, currency));
    }
}
~~~

`OrderEntity`/`OrderRepository` are internal JPA components whose definitions are omitted to focus on externalization. Real applications require validation, unique constraints, state management, and use-case idempotency per business rules.

The event is **published inside the transaction**, yet the transactional-listener-based externalization adapter dispatches it after commit. If the transaction rolls back, no external message may be emitted from this event.

### 5.3. Public DTO for the Integration Contract

File `outbound/contract/OrderPlacedMessageV1.java`:

~~~java
package com.example.shop.outbound.contract;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPlacedMessageV1(
        int schemaVersion,
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        BigDecimal total,
        String currency
) {}
~~~

`OrderPlacedMessageV1` is the payload intended for the broker; it is **not a JPA entity** and contains no methods tied to services or repositories. Including `V1` in the Java name helps organize code, yet the **wire contract** consists of the event/topic name, `schemaVersion` field, and actual serializer schema—not the producer's Java class name.

File `outbound/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.example.shop.outbound;
~~~

## 6. Selection, Mapping, Headers, and Routing via Java Configuration

Spring Modulith provides `EventExternalizationConfiguration` to select events and customize messages. The example below combines:

- `@Externalized` to mark events.
- `mapping(...)` to construct the `OrderPlacedMessageV1` DTO.
- `headers(...)` to attach identity/version metadata.
- `routeKey(...)` to use `orderId` as the Kafka key.

File `outbound/OrderExternalizationConfiguration.java`:

~~~java
package com.example.shop.outbound;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.outbound.contract.OrderPlacedMessageV1;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.modulith.events.EventExternalizationConfiguration;

import java.util.Map;

@Configuration(proxyBeanMethods = false)
class OrderExternalizationConfiguration {

    @Bean
    EventExternalizationConfiguration eventExternalizationConfiguration() {
        return EventExternalizationConfiguration.externalizing()
                .select(EventExternalizationConfiguration
                        .annotatedAsExternalized())
                .mapping(OrderPlaced.class, event ->
                        new OrderPlacedMessageV1(
                                1,
                                event.eventId(),
                                event.orderId(),
                                event.occurredAt(),
                                event.total(),
                                event.currency()))
                .headers(OrderPlaced.class, event -> Map.of(
                        "eventType", "orders.placed",
                        "schemaVersion", "1",
                        "eventId", event.eventId().toString()))
                .routeKey(OrderPlaced.class,
                        event -> event.orderId().toString())
                .build();
    }
}
~~~

In this example, `@Externalized("orders.placed.v1")` supplies the target while `routeKey` computes the key from the event. With Kafka, the target serves as the **topic**, and the key routes records for the same order to partitions according to producer/broker configuration.

**Important API note:** `select(annotatedAsExternalized())` performs programmatic selection. Per Spring Modulith documentation, customizing selection this way replaces the default base-package filter; any matching annotated event on the classpath may be considered. If you need to restrict by module/package, use an appropriate selector and test that **disallowed events are not externalized**.

### 6.1. Default vs. Explicit Routing

If you only declare:

~~~java
@Externalized("orders.placed.v1")
public record OrderPlaced(/* ... */) {}
~~~

then the logical target is explicitly declared. If the value is omitted, Spring Modulith may default to the type name relative to the application base package as the target, such as `orders.events.OrderPlaced`. That may not be a stable topic name for external consumers because refactoring Java packages could accidentally alter the topic. Always use an **explicit target** when broker topics are long-lived contracts.

With the annotation, you can also specify a key:

~~~java
@Externalized("orders.placed.v1::#{#this.orderId()}")
public record OrderPlaced(/* ... */) {}
~~~

The `target::key` pattern lets the key portion evaluate a SpEL expression against the event, though you must test actual SpEL accessor/record method evaluation. This is an **alternative** to `routeKey(...)` above; do not configure both redundantly if one suffices.

### 6.2. Mapping Is Distinct from Routing

By default, routing is evaluated against the **original event**, not the mapped DTO. Thus:

~~~text
OrderPlaced (original event)
  |-- selection: @Externalized
  |-- mapping  : OrderPlacedMessageV1
  |-- routing  : orders.placed.v1 + key(orderId from original event)
  +-- headers  : eventType/schemaVersion/eventId
~~~

Do not assume mapping the payload to `OrderPlacedMessageV1` automatically changes the target to `OrderPlacedMessageV1`. Spring Modulith provides `routeMapped()` when you want routing evaluated on the **mapped payload**, which is an explicit choice requiring dedicated tests to avoid silent routing changes.

### 6.3. Selecting Events via Predicates Instead of Annotations

An application wishing to keep domain events completely free of externalization annotations can select programmatically:

~~~java
@Bean
EventExternalizationConfiguration externalization() {
    return EventExternalizationConfiguration.externalizing()
            .select(event -> event instanceof OrderPlaced)
            .route(OrderPlaced.class, event ->
                    RoutingTarget.forTarget("orders.placed.v1")
                            .andKey(event.orderId().toString()))
            .build();
}
~~~

This is an **alternative configuration**; do not simultaneously register another competing `EventExternalizationConfiguration` bean alongside the previous section's bean. Import `RoutingTarget` and `OrderPlaced`. When using programmatic selectors, include negative tests proving other internal events are not accidentally externalized.

## 7. Contract Compatibility: How to Evolve Without Breaking Consumers

Message contracts live independently of the producer's deployment cadence. A module may be refactored weekly while external consumers upgrade only quarterly.

### 7.1. Schema Compatibility Does Not Come Automatically from Java Compilation

| Change | Usually safe? | Condition |
| --- | --- | --- |
| Add optional field `promotionCode` | Possibly | Consumer ignores unknown fields and the new field has a clear default/nullable semantics. |
| Add required field with no default | Risky | Old/new consumers require a compatibility strategy. |
| Change `orderId` from UUID string to integer | Breaking change | Requires a schema version bump or migration phase. |
| Change `total` from decimal to string | Breaking change | Consumers fail parsing the type. |
| Change timestamp from UTC to server-local timezone | Risky | Alters time semantics. |
| Change Kafka key from `orderId` to `eventId` | Potentially behavior-breaking | Per-aggregate partitioning/ordering can break. |
| Rename topic `orders.placed.v1` to `orders.placed` | Routing-breaking | Consumers must update subscriptions/ACLs. |
| Rename internal class while keeping public DTO/serializer/topic | Potentially safe | Provided nothing relies on Java type headers or package-name contracts. |

Compatibility depends on format (JSON, Avro, Protobuf, etc.), serializers, and consumer policies. "Adding a field is always safe" is false when consumers enforce strict deserialization or rigid schema validation.

### 7.2. Versioning Payloads and Topics

Two common strategies exist:

- **One topic, multiple versions**: keep a stable logical target while each message carries `schemaVersion`; consumers understand multiple versions or use a schema registry.
- **Topic per major version**: e.g., `orders.placed.v1` and `orders.placed.v2`; producers may dual-publish during a governed migration window.

No single approach fits every system. For incompatible schema changes, define a **migration plan**: contract documentation, release notes, consumer tests, shadow/dual-read or dual-publish when needed, and deprecation timelines for older versions.

**Warning:** dual-publishing can cause an external system subscribed to both topics/versions to process the same business event twice. Clear event identity and deduplication policies are mandatory.

### 7.3. Semantics Before Syntax

Even when JSON remains valid and schemas are unchanged, shifting an event's **meaning** is a breaking change:

- Previously `OrderPlaced` meant the order was **committed**, then changes to "request received but not yet saved."
- `total` previously included tax, then changes to tax-excluded.
- `occurredAt` shifts from order placement time to Kafka dispatch time.

Such changes may not fail consumer deserialization yet still corrupt business logic. Message contracts must document **emission conditions, field semantics, and delivery guarantees**, not just list field names.

## 8. Testing Selection, Mapping, and Routing Without Kafka

Using the configuration from Section 6, you can unit test `EventExternalizationConfiguration` directly in `com.example.shop.outbound`. This is fast, deterministic, and catches configuration mistakes before broker integration tests run.

~~~java
package com.example.shop.outbound;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.outbound.contract.OrderPlacedMessageV1;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.events.EventExternalizationConfiguration;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

class OrderExternalizationConfigurationTests {

    private final EventExternalizationConfiguration config =
            new OrderExternalizationConfiguration()
                    .eventExternalizationConfiguration();

    @Test
    void selectsMapsAndRoutesOrderPlaced() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        Instant occurredAt = Instant.parse("2026-11-26T01:30:00Z");
        var amount = new BigDecimal("129900.00");

        var event = new OrderPlaced(
                eventId, orderId, occurredAt, amount, "VND");

        assertThat(config.supports(event)).isTrue();
        assertThat(config.supports(new Object())).isFalse();

        assertThat(config.map(event)).isEqualTo(
                new OrderPlacedMessageV1(
                        1, eventId, orderId, occurredAt, amount, "VND"));

        var route = config.determineTarget(event);
        assertThat(route.getTarget()).isEqualTo("orders.placed.v1");
        assertThat(route.getKey()).isEqualTo(orderId.toString());

        assertThat(config.getHeadersFor(event))
                .containsEntry("eventType", "orders.placed")
                .containsEntry("schemaVersion", "1")
                .containsEntry("eventId", eventId.toString());
    }
}
~~~

This test verifies the **config-level contract**: the event is selected, payload mapping works, and target/key/headers match expectations. It **does not prove** that the Spring Kafka serializer sends a real message, that the broker acknowledged it, or that consumers can parse it.

### 8.1. Verifying Serialized JSON Structure

If using JSON with Jackson, test the DTO with the **exact ObjectMapper/serializer configuration** used by the producer:

~~~java
@Test
void serializesExternalPayloadWithStableShape() throws Exception {
    var event = new OrderPlaced(
            UUID.fromString("0f8b419b-8d34-4d96-8f05-536ae96559f1"),
            UUID.fromString("96b97f50-2ad5-4a42-9f11-fc4c174f71d5"),
            Instant.parse("2026-11-26T01:30:00Z"),
            new BigDecimal("129900.00"),
            "VND");

    var dto = config.map(event);
    String json = objectMapper.writeValueAsString(dto);
    var tree = objectMapper.readTree(json);

    assertThat(tree.path("schemaVersion").asInt()).isEqualTo(1);
    assertThat(tree.path("eventId").asText())
            .isEqualTo(event.eventId().toString());
    assertThat(tree.path("orderId").asText())
            .isEqualTo(event.orderId().toString());
    assertThat(tree.path("currency").asText()).isEqualTo("VND");
    assertThat(tree.has("customerPassword")).isFalse();
}
~~~

This is a **supplemental test snippet**; place it in a test class with `config`, `objectMapper`, and required imports. To serialize `Instant`, `ObjectMapper` needs proper date/time support (such as the Java Time module). Maintain team-governed **golden JSON fixtures** or schemas so CI catches breaking changes over time, rather than only comparing a DTO against recently modified mapping code.

### 8.2. Why Negative Tests Are Essential

If a selector is accidentally configured to "externalize all events," it might ship `InternalPriceRecalculated`, `PasswordResetRequested`, or events containing sensitive data to the broker. A test like:

~~~java
assertThat(config.supports(new InternalPriceRecalculated(...)))
        .isFalse();
~~~

catches **event selection** mistakes. `InternalPriceRecalculated` is an illustrative type; replace it with an actual internal event and valid fixture data from your project.

## 9. @ApplicationModuleTest Verifies Source Event Publication

Place the test in package `com.example.shop.orders`:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import java.math.BigDecimal;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired OrderService orders;

    @Test
    void publishesPublicOrderPlacedEvent(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        orders.place(orderId, new BigDecimal("129900.00"), "VND");

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.eventId()).isNotNull();
                    assertThat(event.total())
                            .isEqualByComparingTo("129900.00");
                    assertThat(event.currency()).isEqualTo("VND");
                });
    }
}
~~~

`PublishedEvents` observes the test's application events; this is a **producer module test**, not a broker delivery test. A `STANDALONE` module test may not bootstrap outbound/broker integrations in other modules. Even if this test passes, if the Kafka topic is misconfigured or the mapper drops `eventId`, external consumers will still fail.

**Testing responsibility split:**

- `orders` tests: which events are emitted and whether domain payloads are accurate.
- `outbound` tests: selection, mapping, routing, headers, and schema shape.
- Broker integration tests: messages actually dispatch after commit and deserialize with real serializers.
- Consumer contract tests: consumers understand the message and handle duplicates/versioning.

## 10. Integration Testing with a Real Broker

After unit contract tests, write integration tests for Kafka/AMQP/JMS depending on your stack. Use Testcontainers or an embedded broker compatible with your dependencies. The goal is **not merely verifying `KafkaTemplate.send(...)` was called**, but observing the actual message on the broker.

### 10.1. Minimal End-to-End Kafka Scenario

1. Start the test application with `spring-modulith-events-kafka`, Registry persistence, datasource, and a test Kafka broker.
2. Provision topic `orders.placed.v1`; configure producer serializers matching the DTO.
3. Create an order in a transaction and let `OrderService.place(...)` **genuinely commit**.
4. Have a test consumer subscribe to `orders.placed.v1` and poll for the record with a timeout.
5. Assert topic, key, headers, JSON payload, `eventId`, `orderId`, `schemaVersion`, and monetary values.
6. Verify only selected events reach the broker; unselected events produce no unexpected messages.
7. In a separate test, trigger a rollback after `publishEvent` and verify no corresponding externalized message appears.

Example **assertion block** once the test harness receives `ConsumerRecord<String, String> record` and has an `ObjectMapper`:

~~~java
assertThat(record.topic()).isEqualTo("orders.placed.v1");
assertThat(record.key()).isEqualTo(orderId.toString());

var body = objectMapper.readTree(record.value());
assertThat(body.path("schemaVersion").asInt()).isEqualTo(1);
assertThat(body.path("orderId").asText())
        .isEqualTo(orderId.toString());
assertThat(body.path("eventId").asText()).isNotBlank();
assertThat(body.path("currency").asText()).isEqualTo("VND");
~~~

This is not a self-contained runnable test class: creating consumers, bootstrapping the broker, configuring serializers, polling records, and isolating offsets must be implemented with your test toolkit. If the producer uses `JsonSerializer`, Kafka values may deserialize into objects or byte arrays depending on consumer settings; **inspect the actual on-wire bytes** before choosing `ConsumerRecord` types.

### 10.2. Testing That Rollback Does Not Externalize

In an `@SpringBootTest` **without** an outer `@Transactional`:

~~~java
var tx = new TransactionTemplate(transactionManager);
UUID orderId = UUID.randomUUID();

tx.executeWithoutResult(status -> {
    publisher.publishEvent(new OrderPlaced(
            UUID.randomUUID(),
            orderId,
            Instant.now(),
            new BigDecimal("129900.00"),
            "VND"));
    status.setRollbackOnly();
});
~~~

Here `publishEvent` **was called**; `PublishedEvents` tests may still see the event. Yet `AFTER_COMMIT` externalization is never triggered. Pair this with a **commit control branch** proving the adapter works, and assert that the Registry retains no durable publication for the rolled-back event.

**Note on async negative assertions:** "no record seen within 100 ms" does not prove a record can never arrive. Design tests with unique IDs, isolated consumer offsets, sensible deadlines, transaction/registry verification, and commit control branches instead of relying solely on `Thread.sleep`.

### 10.3. When the Broker Is Unavailable

Broker-failure integration tests should verify:

- Did the source transaction commit and does business data persist?
- Is the externalization publication persisted for recovery?
- Does the adapter report an error or leave the publication incomplete per configuration?
- Once the broker recovers, does resubmission send the message with the **right topic/key/payload**?
- If the broker received the message yet the producer missed the ack, can retries produce duplicate messages?

This tests **durability and retry behavior**, distinct from simple JSON contract tests. With multiple internal listeners plus an externalizer, inspect publications **per target**, rather than counting all Registry rows as broker sends.

## 11. Registry, Acknowledgments, and Delivery Guarantee Limits

Spring Modulith-native externalization relies on transactional listeners. Combined with Event Publication Registry persistence, failures during **broker dispatch** can leave incomplete publications for reprocessing.

However, separate these milestones:

| Milestone | What can be asserted | What cannot be asserted |
| --- | --- | --- |
| `PublishedEvents` sees the event | Producer application event was emitted. | Database committed; broker received it. |
| Registry persists publication after commit | Delivery record exists for externalizer target. | Broker received the message. |
| Externalizer completes publication | Send via broker adapter succeeded per ack/config. | Consumer read and committed side effects. |
| Consumer reads record | Message arrived at consumer. | Consumer updated its database or will not re-read it. |
| Consumer commits business tx + idempotency marker | DB side effect confirmed within that transaction. | Every other external system achieved exactly-once. |

### 11.1. Sent Successfully Yet Registry Did Not Mark Completed

1. Producer calls broker and broker accepts the message.
2. Connection drops or process crashes before Registry marks publication completed.
3. Recovery resubmits the incomplete publication.
4. Broker may receive a **second message** with the same `eventId`.

Therefore, **externalization does not automatically guarantee exactly-once delivery or exactly-once business effects**. Consumers must deduplicate by `eventId`/business key using proper transactions and unique constraints. If an external service sends emails or calls payment APIs, pass idempotency keys where supported.

### 11.2. Native Externalization vs. Dedicated Transactional Outbox

Spring Modulith-native externalization using async listeners provides clean integration, yet does not replace every capability of a full outbox implementation. **Starting in Spring Modulith 2.1**, official documentation describes delegating externalization through integrations such as Namastack Outbox and JobRunr for advanced outbox requirements.

Example in supported versions once the appropriate integration starter is added:

~~~properties
spring.modulith.events.externalization.mode=outbox
~~~

This **selects a mode once the implementation is properly configured**; the property alone does not give any project a complete outbox. When choosing an architecture, evaluate transactional coupling, ordering, retry scheduling, failure recovery, backpressure, consumer idempotency, and operational behavior of the chosen implementation.

### 11.3. Message Ordering

A Kafka key of `orderId` helps partition events for the same order together; however, ordering also depends on partition counts, producer settings, instance counts, and retries. When multiple threads externalize concurrently, a newer event can be dispatched **before** an older event.

Spring Modulith offers an option to serialize broker interactions:

~~~properties
spring.modulith.events.externalization.serialize-externalization=true
~~~

This serializes externalization within the scope of the provided mechanism, yet **does not promise global ordering across all instances and consumers**. If consumers require processing `OrderPlaced` before `OrderShipped`, include an aggregate version/sequence in messages and handle out-of-order arrivals.

## 12. Consumer Contracts, Idempotency, and Schema Migration

External consumers must not treat `eventId` as decorative metadata:

~~~java
@Transactional
public void on(OrderPlacedMessageV1 message) {
    if (processedEventRepository.existsById(message.eventId())) {
        return;
    }

    shipmentRepository.createFromOrder(
            message.orderId(), message.total(), message.currency());
    processedEventRepository.save(
            new ProcessedEvent(message.eventId()));
}
~~~

This is illustrative: implement repositories, validation, and a unique key on `eventId`. Calling `existsById` alone does not fully eliminate races: two concurrent consumers could both see it unprocessed. Require a unique constraint, proper transactions, and commit conflict handling.

### 12.1. Consumers Receiving New Versions

An explicit version-handling strategy:

~~~java
switch (message.schemaVersion()) {
    case 1 -> handleV1(message);
    default -> throw new UnsupportedMessageVersionException(
            message.schemaVersion());
}
~~~

This describes policy rather than standalone runnable code: implement `handleV1` and the exception. If a consumer does not yet support a new version, decide whether to **reject + dead-letter/bounded retry**, or maintain a backward-compatible reader. Never infinitely retry a permanently unsupported schema.

### 12.2. Contract Tests Should Cover Both Sides

A contract can be tested through:

- **Producer contract tests:** JSON payloads, headers, target, key, and emission semantics stay stable.
- **Consumer contract tests:** consumers deserialize supported fixtures and interpret field values accurately.
- **Compatibility tests:** new schemas do not break older consumers, and new consumers can still read older queued messages.
- **Broker integration tests:** actual headers/types/serialization and topics/keys emitted by the adapter match the contract.

When two teams deploy independently, use a schema registry, consumer-driven contract testing, or shared fixtures depending on your stack—but **never force consumers to depend directly on the producer's JPA entities**.

## 13. Observability and Security for Externalization

### 13.1. Metrics Worth Monitoring

| Metric | Meaning |
| --- | --- |
| Incomplete externalizer publications per target | Broker dispatch backlog. |
| Age of oldest externalizer publication | Risk of events stuck beyond SLA. |
| Resubmission count and completion rate | Recovery effectiveness during broker outages. |
| Producer send error/timeout rate | Broker connection and configuration stability. |
| Message serialization failures | Schema/serializer incompatibility. |
| Consumer lag and dead-letter count | Processing health after messages reach the broker. |
| Duplicates detected by event ID | Effectiveness of idempotency and actual retry levels. |
| Out-of-order arrivals per aggregate ID | Need for version/sequence numbers in contracts. |

Registry backlog and consumer lag are **two different queues**: the former reflects incomplete producer dispatches to the broker, while the latter reflects messages sitting on the broker not yet processed by consumers.

### 13.2. Do Logs and Traces Suffice for Investigation?

An application-standard log record should include: `eventId`, `orderId` where permitted, `eventType`, `schemaVersion`, `target`, `routingKey`, `publicationId` (if present), `attempt`, `correlationId`, `result`, and `errorCategory`.

Do not log full payloads containing PII or payment details. Never use `eventId`/`orderId` as high-cardinality metric labels; keep them in access-controlled logs/traces with appropriate retention.

For async listeners or post-restart resubmissions, MDC/thread-local tracing contexts are not automatically inherited. Include a non-sensitive correlation ID in contract headers and start dedicated processing spans on the consumer side.

### 13.3. Securing Message Contracts

- Export only fields reviewed under data-classification rules.
- Encrypt transport channels and configure topic/queue ACLs.
- Never store access tokens, passwords, or entire customer entities in broker messages.
- Define retention, read permissions, dead-letter policies, and data deletion workflows per organizational rules.
- If messages carry monetary values, payment IDs, or critical business decisions, enforce appropriate validation and auditing.
- In multi-tenant systems, enforce tenant/authorization boundaries at producer, broker, and consumer; routing keys alone are not authorization.

## 14. CI Quality Gates: Verifying Both Module Boundaries and Message Contracts

### 14.1. Architecture Tests

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` catches cyclic dependencies, access to unexposed APIs, and `allowedDependencies` violations. In this example, `outbound` is permitted to use `orders.events.OrderPlaced`, yet must not import internal repositories of `orders`.

**Limitation:** `ApplicationModules.verify()` does not start Kafka, inspect JSON, or know whether external consumers can read `OrderPlacedMessageV1`. Therefore, pair it with contract and integration tests.

### 14.2. Quality Gate Matrix

| Gate | What regressions does it catch? | Check |
| --- | --- | --- |
| **Architecture** | `outbound` depends on internal `orders` code or creates cycles. | `ApplicationModules.of(...).verify()`. |
| **Source publication** | Use case forgets to emit or emits wrong `OrderPlaced` payload. | `@ApplicationModuleTest` + `PublishedEvents`. |
| **Selection** | Externalizable events skipped, secret events accidentally emitted. | Positive and negative `config.supports(...)` tests. |
| **Mapping/schema** | Dropped fields, wrong types/units, leaked sensitive data. | Mapping unit tests + JSON fixture/schema compatibility. |
| **Routing** | Topic/key/headers drift from contract. | `determineTarget`, `getHeadersFor`, broker record assertions. |
| **Commit/rollback** | Messages sent for rolled-back source transactions. | Integration tests with transaction manager and broker/Registry. |
| **Broker integration** | Adapter, serializer, or ACL/broker config errors. | Testcontainers/embedded broker and consumer tests. |
| **Failure recovery** | Broker errors lose publications or retry incorrectly. | Fault injection + Registry incomplete/resubmit. |
| **Consumer idempotency** | Retries cause duplicate side effects. | DB unique marker, replaying same event ID. |
| **Compatibility** | Schema changes break legacy consumers. | Golden fixtures / schema registry / consumer contract tests. |
| **Observability** | Failure to distinguish dispatch backlog from consumer lag. | Metric/log contracts and alert checks. |

Run these gates in CI ordered by cost: fast architecture and mapping tests first, with broker/database integration tests in dedicated jobs that remain mandatory gates for externalization changes.

**Do not equate "passing `PublishedEvents` test" with "message delivered to the right broker."** Source publication tests are necessary yet insufficient to protect external contracts.

## 15. Common Design Mistakes

1. **Externalizing every internal event.** Leaks sensitive payloads and creates unnecessary coupling.
2. **Serializing JPA entities to Kafka.** Pulls in lazy proxies, DB relations, internal fields, and Java class-name coupling.
3. **Omitting schema versions.** Makes it hard for consumers to distinguish compatible vs. breaking changes.
4. **Coupling topic names to Java package names.** Code refactors cause breaking routing changes.
5. **Assuming Kafka keys do not matter.** Consumers relying on per-aggregate ordering depend on keys/partitioning.
6. **Confusing Registry completed with consumer completed.** The Registry tracks application dispatch, not end-to-end processing across every consumer.
7. **Ignoring duplicates.** Broker acks can be lost and publications resubmitted.
8. **Re-invoking the source use case to retry externalization.** Can emit new business events; reprocess the publication instead.
9. **Using fixed `Thread.sleep` in async tests.** Causes flakiness and weak CI protection.
10. **Skipping rollback tests.** Risks emitting messages for uncommitted source data.
11. **Missing consumer contract tests.** Producer serializer tests alone do not prove legacy consumers can still parse messages.
12. **Enabling outbox mode without configuring an implementation.** A property does not replace persistence, scheduling, migrations, and operations.

## 16. Scenario Exercise

An e-commerce system needs to send `OrderPaid` from the `payments` module to the `shipping` service via Kafka. The current payload is:

~~~json
{
  "schemaVersion": 1,
  "eventId": "4d6d6867-691d-4936-b9c8-4051f9246ec3",
  "orderId": "b860be3d-838b-4e62-bc74-173109662692",
  "paidAt": "2026-11-26T03:00:00Z",
  "amount": 150000,
  "currency": "VND"
}
~~~

Topic: `payments.order-paid.v1`; key: `orderId`. The producer publishes the event inside a transaction and uses Spring Modulith Kafka externalization with Registry persistence.

**Questions:**

1. Why shouldn't `payments` send `PaymentEntity` directly to Kafka?
2. Does a `PublishedEvents` test in `payments` prove Kafka received the message?
3. If the payment transaction rolls back after `publishEvent`, should the message appear on the topic?
4. If the broker receives the message yet the Registry fails to mark completed before an app crash, what can happen after resubmission?
5. How could changing the key to `eventId` affect the consumer?
6. If adding a required `taxAmount` field that v1 consumers do not know about, what must be evaluated?
7. Why are Registry backlog and Kafka consumer lag two separate metrics?
8. What minimum test suite should pass in CI before releasing this change?

**Suggested Answers:**

1. Because the entity is an internal model that may carry proxies, sensitive fields, and unstable database coupling; use a message DTO with an explicit contract.
2. No. `PublishedEvents` proves internal event emission; real adapter, serializer, and broker tests are required.
3. No; post-commit externalization must skip rolled-back source transactions.
4. A duplicate message with the same `eventId` may be sent; the consumer needs idempotency.
5. Kafka keys control partitioning and per-order ordering; changing it can break consumer ordering assumptions.
6. Evaluate backward/forward compatibility, defaults, and versioning/migration strategy—not just editing the Java record.
7. Registry backlog is incomplete producer dispatches; consumer lag is broker records not yet processed by the consumer group.
8. Include `ApplicationModules.verify()`, `PublishedEvents`, selection/mapping/routing contract tests, broker commit/rollback tests, consumer compatibility, and idempotency/recovery tests.

## 17. Design and Verification Checklist

- [ ] Clearly define which business events are **internal** and which are **externalized**.
- [ ] External contract covers event name, `schemaVersion`, `eventId`, `aggregateId`, timestamp, payload semantics, target/key/headers.
- [ ] Send only required fields to the broker; never serialize raw JPA entities or unnecessary PII.
- [ ] Use explicit targets/topics independent of refactorable package names.
- [ ] Producer serializer configuration matches the public DTO rather than unverified defaults.
- [ ] Routing keys match partitioning/ordering needs; test keys per aggregate.
- [ ] Selection includes negative tests for events prohibited from leaving the app.
- [ ] Mapping and JSON/schema contracts have golden fixtures or consumer contract tests.
- [ ] Externalization listeners dispatch only after commit; pair rollback tests with commit control tests.
- [ ] Registry persistence and recovery policies exist when durable delivery is required.
- [ ] Understand that Registry completed does not mean consumers finished processing.
- [ ] Consumers are idempotent and handle duplicates, out-of-order messages, and unsupported versions.
- [ ] If advanced outbox guarantees are needed, evaluate version-compatible modes/implementations.
- [ ] Metrics/logs/traces cover publication backlog, broker send errors, and consumer lag.
- [ ] The publishing module has no direct dependency on Kafka/Rabbit implementations or external modules.
- [ ] `ApplicationModules.verify()`, `@ApplicationModuleTest`, mapping/contract tests, and integration tests run in CI.

**Conclusion:** Event externalization carries selected Spring Modulith application events out to messaging infrastructure, while the **message contract** determines whether producers and consumers stay compatible across versions. Test selection, mapping, routing, schemas, transaction commit/rollback, broker dispatch, recovery, and idempotency separately. Combining those checks with `ApplicationModules.verify()` and `@ApplicationModuleTest` keeps module boundaries clean while integrating reliably with external services.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): externalization, broker adapters, annotations, programmatic configuration, registry, and outbox.
- [EventExternalizationConfiguration API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventExternalizationConfiguration.html): `supports`, `map`, `determineTarget`, and `getHeadersFor`.
- [RoutingTarget API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/RoutingTarget.html): target, key, and builder.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): after-commit listeners.

> Compatibility note: Native externalization behavior, configuration APIs, and outbox integrations can vary across versions. Examples in this lesson must be adapted to your project's specific dependencies, serializers, and transaction managers; this lesson has completed the drafting step and does not replace a Content QA pass or running real integration tests.
