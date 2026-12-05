# Externalized Event Contracts with Consumers

## 1. When a Domain Event Is Valid Yet Out-of-JVM Consumers Still Fail

Suppose a **Spring Modulith** application has an `orders` module that publishes `OrderConfirmed` after an order is confirmed. Inside the same JVM, the `notifications` module can listen to the event via a Java method accepting `OrderConfirmed`. However, an independently deployed warehouse system receiving events over Kafka does not read Java objects directly: it receives **bytes/messages** with a name, schema, payload, key, headers, and delivery rules.

A seemingly harmless change can break consumers:

- A developer renames the Java record and uses the class name as the event type on the wire.
- The `totalMinor` field is changed to `totalAmount`; `PublishedEvents` tests stay green.
- A Spring callback calls `KafkaTemplate.send(...)`, yet the producer never receives a broker acknowledgement.
- A consumer receives the same event again after a restart and creates two fulfillment orders.
- The producer emits V2 before consumers have a V2 reader.
- `orders` module tests pass, yet Kafka routes/topics or serializers in the production profile are wrong.

These issues can only be handled properly by treating an **externalized event as an API contract between producer and consumer**, with an owner, version, business semantics, and independent verification.

This lesson belongs to the **Architectural contracts** chapter in `SPRING_MODULITH_VERIFICATION_TESTING`. The module's goal is verifying module boundaries with `ApplicationModules`, practicing `@ApplicationModuleTest`, testing events, data, and integration, and applying CI quality gates. Specifically, this lesson focuses on **the boundary from an in-JVM application module to out-of-JVM consumers**.

**Key point:** calling `ApplicationEventPublisher.publishEvent(...)` does not mean the message was serialized properly, acknowledged by the broker, or processed once by the consumer.

## 2. Three Contract Layers of an Externalized Event

```mermaid
flowchart LR
    subgraph M["Spring Modulith"]
        O["orders · OrderConfirmed"]
        X["Externalization boundary"]
        O -->|"Java domain event"| X
    end
    X -->|"wire contract V1"| B["Kafka topic"]
    B -->|"message / redelivery"| C["Warehouse consumer"]
    C --> D["Warehouse database"]
```

| Layer | Subject | Suitable Verification |
| --- | --- | --- |
| **Module architecture** | Who owns the event, which modules may import the public type, are there internal dependencies/cycles? | `ApplicationModules.verify()` |
| **Domain publication** | When does the use case publish, what payload, and when does it suppress on error? | `@ApplicationModuleTest` + `PublishedEvents` |
| **External producer/consumer contract** | Name, schema/version, JSON/Avro bytes, topic/key, compatibility, retries, idempotency | Mapper/schema tests, consumer tests, broker/database integration |

Never conflate these layers. `ApplicationModules.verify()` analyzes code dependencies inside the application—it **has no idea what JSON schema a Python/Go/Java consumer in another repository reads**. `PublishedEvents` observes events inside the Spring context—it **does not replace producer acknowledgement or consumer processing assertions**.

## 3. Distinguishing Names: Java Type, Logical Type, Schema, and Destination

One domain event can carry multiple names simultaneously.

| Value | Example | Stability Scope |
| --- | --- | --- |
| Java class | `com.example.shop.orders.OrderConfirmed` | Java callers/listeners in the same codebase |
| Logical event type | `shop.orders.order-confirmed` | Consumer classification of business facts |
| Schema identity | `OrderConfirmedPayloadV1` | Serialization and compatibility registry |
| Schema version | `1` | Wire reader/writer contract |
| Kafka topic | `shop.order-events.v1` | Subscriptions, retention, ACLs, routing |
| Kafka key | `ORD-1001` | Partitioning and per-aggregate ordering if configured consistently |
| Event ID | UUID of **one logical confirmation** | Replay/deduplication/tracing |
| Aggregate ID | `ORD-1001` | Order identity; does not replace event ID |
| Correlation ID | ID of the business request flow | Cross-step observability |

**Do not force these names to be identical.** Refactoring Java packages can remain valid while external logical types and schemas stay untouched; changing topics or logical types can be breaking even when Java classes do not change.

Never automatically use `event.getClass().getName()` as the external event type when consumers deploy independently. That turns a Java package refactor into an out-of-JVM breaking change.

## 4. Event Contract Card: Designing Before Sending Messages

Example **externalized `OrderConfirmed` V1 contract**:

| Item | Commitment |
| --- | --- |
| Producer owner | `orders` application module |
| Consumers | Warehouse fulfillment service and registered consumers |
| Business fact | An order has been confirmed per business rules, not merely HTTP request receipt |
| Java domain type | `orders.OrderConfirmed` |
| Wire logical type | `shop.orders.order-confirmed` |
| Current wire version | `1` |
| Destination | Kafka `shop.order-events.v1` (example product config) |
| Message key | `orderId` |
| Event identity | UUID `eventId`; **preserved when retrying the same event** |
| Event time | `occurredAt` UTC, ISO-8601 |
| V1 Payload | `orderId`, `currency`, `totalMinor` |
| Currency units | `totalMinor` is an integer in the specified currency unit; e.g., `VND` |
| Publish precondition | Order passed validation and confirmation action inside source transaction |
| Delivery | Consumers must **tolerate duplicates**; do not assume end-to-end exactly-once |
| Ordering | Specify whether per-order ordering is required; never promise global ordering |
| Version policy | Incompatible changes require V2/migration; keep V1 fixtures |
| Invalid messages | Validate; unsupported versions go to reject/DLQ policy instead of infinite retries |
| Sensitive data | Never emit PII/payment secrets or JPA entities unnecessarily |
| Evidence | Architecture, publication, mapper/schema, producer/consumer, persistence/replay tests |

The choices above are **specifications of the example system**, not defaults generated by Spring Modulith. In a real project, explicitly document schema owners, V1 consumer support windows, retention, and alerting channels.

### Out-of-Scope for the V1 Contract

This message **does not promise** that emails were sent, inventory was shipped, payment was captured, or delivery occurred. A consumer must never infer from `OrderConfirmed` that it can skip its own authorization checks, inventory checks, or state machine.

## 5. Domain Event Contracts Differ from Wire Message Contracts

| In-JVM Domain Event | External Message |
| --- | --- |
| Typically represented by a Java record/class | Can be JSON, Avro, or Protobuf |
| Java listeners have compiler-checked types | Consumers may deploy in other languages |
| Package/method refactors affect Java callers | Field/name/version/route changes affect consumers |
| `ApplicationEventPublisher` publishes inside Spring context | Producer adapter serializes and sends over transport |
| `PublishedEvents` observes publication | Broker/consumer integration observes delivery and handling |
| Spring transaction phases affect listeners | Also needs acks, retention, replay, DLQ, idempotency |

This separation lets you refactor domain models without forcing Kafka consumers to update on every change.

If you only have in-process listeners, designing an external schema/registry suite may be unnecessary. Once independently deployed consumers exist, however, **wire contracts must be treated as long-lived public APIs**.

## 6. Example Architecture: Orders Emits Events, Warehouse Is External

```text
com.example.shop/
├── ShopApplication.java
├── orders/
│   ├── OrderConfirmed.java                   // public domain event
│   ├── ConfirmOrderService.java
│   └── internal/
│       ├── OrderLedger.java                 // persistence port
│       ├── persistence/                      // production adapter
│       └── integration/
│           ├── OrderConfirmedPayloadV1.java
│           ├── ExternalEvent.java
│           ├── OrderConfirmedWireMapper.java
│           └── KafkaOrderConfirmedBridge.java
├── catalog/
│   └── CatalogLookup.java
└── notifications/
    └── internal/
        └── OrderConfirmedListener.java

Warehouse service (independent application, illustrative)
└── consumer/
    ├── OrderConfirmedKafkaConsumer.java
    ├── FulfillmentUseCase.java
    └── ProcessedEventRepository.java
```

Under common Spring Modulith defaults, `orders`, `catalog`, and `notifications` are application modules, while `orders.internal.integration` still **belongs to the `orders` module**. Naming a package `integration` does not create a new application module.

### Dependency Direction

```mermaid
flowchart TD
    N["notifications.internal.OrderConfirmedListener"] -->|"uses public type"| O["orders.OrderConfirmed"]
    S["orders.ConfirmOrderService"] --> O
    X["orders.internal.integration.KafkaBridge"] --> O
    X --> K["Kafka"]
    K --> W["External warehouse consumer"]
    N -.->|"forbidden"| R["orders.internal.OrderLedger"]
    W -.->|"no Java import"| R
```

In-JVM receiving modules may import `orders`'s public event type; out-of-JVM applications use **schemas and payloads**, never importing `orders.internal` implementations. An out-of-JVM consumer must never read `orders`'s internal tables directly instead of honoring the event contract.

## 7. Declaring Dependency Permissions Between Application Modules

If `notifications` only needs `orders`'s public event, you can declare:

```java
// src/main/java/com/example/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.example.shop.notifications;
```

Here `OrderConfirmed` resides in `orders`'s base package, part of the default API. If you move the event into `orders.events`, intentionally expose a named interface, such as:

```java
// Alternative option: orders.events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Then Java consumers can restrict access to `orders::events`. **Do not treat both event locations as the same source example simultaneously**; moving packages requires updating imports and can break compile-time APIs of JVM consumers.

### Architecture Test

```java
// src/test/java/com/example/shop/ModuleArchitectureTest.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesEventOwnershipAndModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the `@SpringBootApplication` class in `com.example.shop`. The test detects modeled dependency violations, yet **does not inspect external topics, JSON schemas, or consumer versions**. Additional gates are needed.

## 8. Public Domain Event Owned by `orders`

```java
// src/main/java/com/example/shop/orders/OrderConfirmed.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
    UUID eventId,
    String orderId,
    String currency,
    long totalMinor,
    Instant occurredAt
) {
}
```

Meaning:

- `eventId` identifies **one logical event**; keep the original ID when republishing/replaying the same event.
- `orderId` identifies the aggregate. One order may have multiple events across milestones, so do not substitute `orderId` for `eventId` in every deduplication case.
- `totalMinor` is not `double` to avoid floating-point currency rounding errors.
- `occurredAt` is **when the event occurred**, not necessarily when the broker ingested it.

**Production note:** if the service generates `UUID.randomUUID()` each time a caller retries a confirmation command, the same business operation can emit multiple event IDs. Production needs persistent event identities/unique state transitions or command outboxes/idempotency rather than relying solely on a fresh UUID inside the method.

## 9. Port Saving Orders: Internal Interface, Not a Cross-Module API

```java
// src/main/java/com/example/shop/orders/internal/OrderLedger.java
package com.example.shop.orders.internal;

public interface OrderLedger {

    void confirm(
        String orderId, String currency, long totalMinor);
}
```

`OrderLedger` is declared Java `public` so classes in `orders` or tests can reference it. However, because it lives in `orders.internal`, **other modules are not allowed to use it** under default rules.

A production implementation can use JPA/JDBC inside `orders.internal.persistence`. The contract here assumes `confirm(...)` writes an order's state; unique keys, transactions, and concurrency protection will need dedicated integration tests.

## 10. Source Service: Publish Inside Transaction, Do Not Send to Kafka Directly

```java
// src/main/java/com/example/shop/orders/ConfirmOrderService.java
package com.example.shop.orders;

import com.example.shop.orders.internal.OrderLedger;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ConfirmOrderService {

    private final OrderLedger ledger;
    private final ApplicationEventPublisher events;

    public ConfirmOrderService(
            OrderLedger ledger,
            ApplicationEventPublisher events) {
        this.ledger = ledger;
        this.events = events;
    }

    @Transactional
    public void confirm(
            String orderId, String currency, long totalMinor) {

        if (orderId == null || orderId.isBlank()
                || !"VND".equals(currency)
                || totalMinor <= 0) {
            throw new IllegalArgumentException(
                "Invalid confirmed order");
        }

        ledger.confirm(orderId, currency, totalMinor);

        events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            orderId,
            currency,
            totalMinor,
            Instant.now()));
    }
}
```

Explaining **responsibility boundaries**:

1. `ConfirmOrderService` knows order confirmation business logic, not Kafka topics.
2. `ledger.confirm(...)` is an operation owned by `orders`.
3. `ApplicationEventPublisher` publishes the domain event inside the Spring context.
4. `@Transactional` takes effect only when called **through a Spring-managed proxy** with the right transaction manager.
5. While inside a transaction, calling `publishEvent(...)` **does not mean commit succeeded**.
6. This class lacks logic preventing calling `confirm(...)` twice or emitting two events for the same state. This is a lesson on external contracts, not a complete production implementation.

In production, events usually represent an **accepted state transition**. Verify transaction constraints, concurrency, and command idempotency to avoid publishing `OrderConfirmed` when state did not actually change.

### Why Not Call Kafka Directly Here?

```java
// Anti-pattern if the requirement is "publish only once order commits".
ledger.confirm(orderId, currency, totalMinor);
kafkaTemplate.send(topic, orderId, payload);
```

If the database transaction rolls back after the Kafka call, external consumers can receive events for orders that **never committed**. Furthermore, a Kafka send does not automatically join a JPA atomic transaction. Separate publication policies/adapters from the use case.

## 11. Module Test: Proving Publish Conditions and Domain Payloads

`@ApplicationModuleTest` of `orders` verifies source logic at the module level. To isolate persistence when testing only domain publication, override `OrderLedger` with a Mockito bean:

```java
// src/test/java/com/example/shop/orders/OrderPublicationContractTest.java
package com.example.shop.orders;

import com.example.shop.orders.internal.OrderLedger;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ApplicationModuleTest
class OrderPublicationContractTest {

    @Autowired
    ConfirmOrderService orders;

    @MockitoBean
    OrderLedger ledger;

    @Test
    void publishesDomainEventWithExpectedFields(
            PublishedEvents events) {

        orders.confirm("ORD-1001", "VND", 125000L);

        verify(ledger).confirm(
            "ORD-1001", "VND", 125000L);

        assertThat(events.ofType(OrderConfirmed.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.eventId()).isNotNull();
                assertThat(event.orderId())
                    .isEqualTo("ORD-1001");
                assertThat(event.currency()).isEqualTo("VND");
                assertThat(event.totalMinor())
                    .isEqualTo(125000L);
                assertThat(event.occurredAt()).isNotNull();
            });
    }

    @Test
    void invalidOrderDoesNotWriteOrPublish(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.confirm("", "VND", 125000L))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(ledger);
        assertThat(events.ofType(OrderConfirmed.class))
            .isEmpty();
    }
}
```

**Running requirements:** `ConfirmOrderService` is annotated `@Transactional`, so the test context needs a compatible `PlatformTransactionManager` (e.g., DataSource/JPA test infrastructure). The test code above mocks `OrderLedger` and does **not** prove database commits. For logic-only module tests, supply a suitable test transaction manager; for transaction/DB contracts, use the real adapter. If JPA auto-configuration requires schemas, prepare a test datasource or adjust test configuration intentionally.

**Version note:** `@MockitoBean` is available in Spring Framework 6.2+; on older Spring Boot, compatible `@MockBean` may be required. `PublishedEvents` comes from Spring Modulith Test; pick a version compatible with your stack.

### What Has This Test Not Proven Yet?

- That the Java event was externalized.
- That the producer emitted the right `type`/`schemaVersion`.
- That the Kafka broker received or stored the message.
- That the source transaction committed if using a mocked ledger or rollback.
- That the warehouse consumer read the message.
- That replays do not cause duplicate side effects.

Those require **external contract tests and integration tests**.

## 12. Designing a Clear External Envelope

An illustrative V1 JSON message:

```json
{
  "eventId": "1b2bb5da-6de6-4279-b92b-a3c8b9052841",
  "type": "shop.orders.order-confirmed",
  "schemaVersion": 1,
  "source": "urn:shop:orders",
  "aggregateId": "ORD-1001",
  "occurredAt": "2026-11-26T03:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "currency": "VND",
    "totalMinor": 125000
  }
}
```

This is a **custom envelope of the example application**, not JSON auto-generated by Spring Modulith. If choosing **CloudEvents**, required attributes, field names like `id`, `source`, `specversion`, `type`, `time`, `data`, and version mapping must strictly follow the CloudEvents spec; never call the envelope above CloudEvents just because a few field names overlap.

### Separating Metadata and Business Payload

| Group | Field | What Consumers Use It For |
| --- | --- | --- |
| Identity | `eventId` | Deduplication and correlation |
| Classification | `type` | Selecting the handler for the business fact |
| Schema | `schemaVersion` | Choosing the versioned reader/migration |
| Producer owner | `source` | Distinguishing origins when systems share event types |
| Ordering key | `aggregateId` | Grouping/partitioning per order if required by contract |
| Time | `occurredAt` | Event time, replay, and auditing |
| Business data | `data.orderId` | Identifying the order |
| Business data | `data.currency`, `data.totalMinor` | Business units and monetary amount |

Never make consumers infer `schemaVersion` from Java package names or `occurredAt`. Versions must be declared explicitly per organizational policy.

## 13. Mapping from Domain Event to V1 Wire Contract

External DTOs sit in `orders`'s internal adapter; out-of-JVM consumers never import these classes.

```java
// src/main/java/com/example/shop/orders/internal/integration/OrderConfirmedPayloadV1.java
package com.example.shop.orders.internal.integration;

public record OrderConfirmedPayloadV1(
    String orderId,
    String currency,
    long totalMinor
) {
}
```

```java
// src/main/java/com/example/shop/orders/internal/integration/ExternalEvent.java
package com.example.shop.orders.internal.integration;

import java.time.Instant;

public record ExternalEvent<T>(
    String eventId,
    String type,
    int schemaVersion,
    String source,
    String aggregateId,
    Instant occurredAt,
    T data
) {
}
```

Mapper with **explicit** name and version, decoupled from Java class names:

```java
// src/main/java/com/example/shop/orders/internal/integration/OrderConfirmedWireMapper.java
package com.example.shop.orders.internal.integration;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.stereotype.Component;

@Component
public class OrderConfirmedWireMapper {

    public static final String TYPE =
        "shop.orders.order-confirmed";

    public static final int VERSION = 1;

    public ExternalEvent<OrderConfirmedPayloadV1> toV1(
            OrderConfirmed event) {

        var data = new OrderConfirmedPayloadV1(
            event.orderId(),
            event.currency(),
            event.totalMinor());

        return new ExternalEvent<>(
            event.eventId().toString(),
            TYPE,
            VERSION,
            "urn:shop:orders",
            event.orderId(),
            event.occurredAt(),
            data);
    }
}
```

**Critical invariant:** the mapper **never generates a new event ID**, never calls `Instant.now()` on retries, and never alters `totalMinor`. Remapping the same domain event multiple times must preserve identical metadata and event identity. This is the foundation for deduplication and replay.

### Why Is a Mapper a Good Boundary?

- Changing internal Java records/implementations can still preserve the external V1 schema.
- Producers have a clear spot to verify type/version/fields/units.
- You can add a V2 mapper alongside V1 on breaking changes.
- No JPA entities, lazy proxies, tokens, or internal DTOs leak to consumers.
- Serialization can be unit-tested without booting Kafka.

## 14. JSON Schema V1 and Field Policy

A minimal JSON Schema for `data`:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderConfirmedPayloadV1",
  "type": "object",
  "required": ["orderId", "currency", "totalMinor"],
  "properties": {
    "orderId": {
      "type": "string",
      "minLength": 1
    },
    "currency": {
      "type": "string",
      "enum": ["VND"]
    },
    "totalMinor": {
      "type": "integer",
      "minimum": 1
    }
  },
  "additionalProperties": true
}
```

`additionalProperties: true` allows a V1 validator **not to reject new fields**, yet it does not guarantee every JSON consumer ignores unknown properties. Consumers using strict deserializers or exhaustive enums can still fail.

The schema also needs envelope specifications: valid `eventId`, fixed `type`, valid `schemaVersion`, UTC timestamps. The `VND` restriction above is **solely due to the sample domain**; multi-currency systems must define minor-unit/decimal-precision rules per currency.

### Contracts That Schema Validation Alone Cannot Replace

A schema can verify `totalMinor` is a positive integer, yet cannot know whether **125000** means dong or thousands of dong after a refactor. **Semantic compatibility** requires concrete value examples, business tests, and contract reviews.

## 15. Producer Contract Test: Checking Both Mapper and JSON Bytes

Create a deterministic fixture instead of random UUIDs/clocks:

```java
// src/test/java/com/example/shop/orders/OrderConfirmedWireContractTest.java
package com.example.shop.orders;

import com.example.shop.orders.internal.integration.OrderConfirmedWireMapper;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderConfirmedWireContractTest {

    private final OrderConfirmedWireMapper mapper =
        new OrderConfirmedWireMapper();

    private final ObjectMapper json =
        new ObjectMapper()
            .registerModule(new JavaTimeModule())
            .disable(
                SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    private static OrderConfirmed sample() {
        return new OrderConfirmed(
            UUID.fromString(
                "1b2bb5da-6de6-4279-b92b-a3c8b9052841"),
            "ORD-1001",
            "VND",
            125000L,
            Instant.parse("2026-11-26T03:00:00Z"));
    }

    @Test
    void keepsLogicalNameVersionAndBusinessFields()
            throws Exception {

        var external = mapper.toV1(sample());
        var tree =
            json.readTree(json.writeValueAsString(external));

        assertThat(tree.path("eventId").asText())
            .isEqualTo(
                "1b2bb5da-6de6-4279-b92b-a3c8b9052841");
        assertThat(tree.path("type").asText())
            .isEqualTo("shop.orders.order-confirmed");
        assertThat(tree.path("schemaVersion").asInt())
            .isEqualTo(1);
        assertThat(tree.path("aggregateId").asText())
            .isEqualTo("ORD-1001");
        assertThat(tree.path("occurredAt").asText())
            .isEqualTo("2026-11-26T03:00:00Z");
        assertThat(tree.path("data").path("currency").asText())
            .isEqualTo("VND");
        assertThat(tree.path("data").path("totalMinor").asLong())
            .isEqualTo(125000L);
    }

    @Test
    void remappingSameEventKeepsEventIdentity() {
        var first = mapper.toV1(sample());
        var second = mapper.toV1(sample());

        assertThat(first.eventId())
            .isEqualTo(second.eventId());
        assertThat(first.occurredAt())
            .isEqualTo(second.occurredAt());
    }
}
```

The example uses the **Jackson 2 API** common in Spring Boot 3.x (`com.fasterxml.jackson...`). Other Spring Boot/Jackson stacks may use different namespaces/configuration; pick APIs matching your project dependencies.

The unit test builds its own `ObjectMapper` with the Java Time module to serialize `Instant`. When an application uses Jackson via Spring Boot, supplement with tests using a **production-configured `ObjectMapper`**; if custom serializers, naming strategies, or headers alter the wire format, the test above will not catch them.

### What Tests Should Lock Down vs. Not Lock Down

Lock down: field names, types, values, `type`/version, units, timestamp policy, source/aggregate identity, and required fields.

Do not lock down key ordering inside JSON objects if consumers parse by field name and the contract makes no ordering promise. Comparing **JSON trees/JSON Schemas** is usually more resilient than raw byte-string comparisons with arbitrary property order.

## 16. Externalization Adapter: Send After Commit, Still Not Guaranteed Durable Delivery

One way to **write a custom adapter** using Spring Kafka and `@TransactionalEventListener`:

```java
// src/main/java/com/example/shop/orders/internal/integration/KafkaOrderConfirmedBridge.java
package com.example.shop.orders.internal.integration;

import com.example.shop.orders.OrderConfirmed;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
@Profile("external-messaging")
public class KafkaOrderConfirmedBridge {

    private final OrderConfirmedWireMapper mapper;
    private final ObjectMapper json;
    private final KafkaTemplate<String, String> kafka;
    private final String topic;

    public KafkaOrderConfirmedBridge(
            OrderConfirmedWireMapper mapper,
            ObjectMapper json,
            KafkaTemplate<String, String> kafka,
            @Value("${shop.order-events.topic}") String topic) {
        this.mapper = mapper;
        this.json = json;
        this.kafka = kafka;
        this.topic = topic;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(OrderConfirmed event) {
        var external = mapper.toV1(event);

        try {
            String body = json.writeValueAsString(external);
            kafka.send(topic, event.orderId(), body);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException(
                "Cannot serialize OrderConfirmed V1", ex);
        }
    }
}
```

**This is an illustrative adapter, not a complete durable production solution.** It intentionally highlights key boundaries:

1. `@Profile("external-messaging")` requires the matching profile and Kafka configuration in integration/production environments.
2. `@TransactionalEventListener(AFTER_COMMIT)` runs only after the source transaction commits successfully; **by default it does not run without a transaction** unless `fallbackExecution` is enabled. Never enable fallback just to make tests pass when the contract requires after-commit.
3. `kafka.send(...)` returns asynchronously in common Spring Kafka versions. Returning from the method above **does not mean the broker acknowledged the message**.
4. If the JVM crashes **after DB commit and before broker ack**, the publication can be lost or have an unknown outcome; add an appropriate registry/outbox/recovery mechanism.
5. The `catch` block here handles only synchronous serialization errors. Asynchronous producer/broker errors must be observed via send results, monitoring/retries, and recovery policies.
6. Sending to Kafka from a post-commit callback **does not turn DB and Kafka into an atomic distributed transaction**.
7. Production adapters require retry limits, safe logging, duplicate handling, and observability.

Merely changing `@TransactionalEventListener` to synchronous `@EventListener` can send messages **before the source transaction commits**; that alters contract semantics and must be caught by integration tests.

## 17. Using Spring Modulith's Externalization Mechanism When Appropriate

Spring Modulith provides **event externalization** capabilities via broker-supporting modules and matching configuration in appropriate library versions. It helps applications select events to externalize, resolve routes/keys, optionally apply mapping/serialization, and integrate with event publication infrastructure.

However, never claim that merely having `@ApplicationModuleTest` or `ApplicationEventPublisher` makes **every domain event automatically go out to Kafka**. You must select appropriate dependencies, broker starters/modules, configurations, event selection, and adapters. Extension APIs, annotations, and externalization DSLs can vary across Spring Modulith versions; consult documentation for **the exact version your project uses** before copying configuration.

To avoid confusion, this lesson uses the explicit `KafkaOrderConfirmedBridge` adapter to explain **wire contracts**. In production projects using Spring Modulith's built-in externalization, still keep full tests for:

- Event selection: only intended events are externalized.
- Logical type and schema version not accidentally derived from Java classes.
- Route/key matching the contract.
- Mappers producing accurate payloads without leaking internals/JPA entities.
- Transaction phases and eventual delivery/recovery.
- Acks, outstanding publications, and idempotency.
- Consumer V1/V2 compatibility.
- Serialization failures, broker failures, and replays.

**An externalization framework is a tool implementing the contract, not the contract itself.**

## 18. Event Publication Registry and Failure Windows

Post-commit has three typical failure windows:

```mermaid
sequenceDiagram
    participant DB as Orders DB
    participant REG as Publication registry / outbox
    participant PUB as Kafka producer
    participant K as Broker
    DB->>DB: Commit order
    Note over DB,PUB: Without a durable registry/outbox, a crash can lose the send
    REG->>PUB: Recover pending publication
    PUB->>K: Send event V1
    K-->>PUB: Ack or timeout
    Note over PUB,K: Timeout does not always prove the broker never stored the message
    PUB->>REG: Mark completed per policy
```

The Spring Modulith Event Publication Registry can track publications to transactional listeners when corresponding persistence/backend modules are configured. Resubmission/recovery mechanisms, outstanding/completed states, and completion tracking depend on library versions, configuration, and adapter design.

**Never automatically assume** that if a listener calls `kafka.send(...)` asynchronously and returns, the registry waited for broker acknowledgement. If listener completion happens **before** the producer future settles, the registry may fail to reflect delivery failures as operators expect. For high durability, explicitly define **what counts as publication completed** and verify it with integration tests.

### Comparing Guarantee Levels

| Mechanism | What It Helps With | Does Not Automatically Guarantee |
| --- | --- | --- |
| `@TransactionalEventListener(AFTER_COMMIT)` | Prevents post-commit handler from running before commit | No lost events after crashes |
| Event Publication Registry with durable backend | Tracks publications/recovery per config | Exactly-once consumer side effects |
| Transactional outbox | Records intent in same DB transaction | Producer never sends duplicates on retry |
| Kafka producer acknowledgement | Broker receives per producer settings | Consumer completes business side effects |
| Consumer idempotency | Avoids reprocessing same event within designed scope | Absence of other business bugs |
| Broker exactly-once features | Certain guarantees within Kafka transaction/processing scope | Atomicity with external email/DB outside Kafka |

For critical financial or fulfillment flows, pick durability matching requirements and **prove it through failure scenarios**, not just annotations.

## 19. Consumers Should Not Import Domain Java Implementations

An independently deployed warehouse consumer might be written in Java, Kotlin, Go, or Python. Its contract is the **external message**; it should never depend on:

- `orders.internal.persistence.OrderEntity`;
- `orders.internal.integration.KafkaOrderConfirmedBridge`;
- `com.example.shop.orders.ConfirmOrderService`;
- An implementation JAR pinned to the producer's version just to deserialize JSON.

Sharing a Java DTO artifact can work in some co-located JVM setups, yet with independent deployments it easily turns internal producer refactors into mandatory consumer upgrades. Schema registries/golden messages/IDLs and compatibility tests usually establish cleaner boundaries.

### Why Not Send JPA Entities as Payloads?

- Lazy proxies/relationships can be serialized unintentionally.
- The source module's database schema becomes a public API.
- Private data can leak.
- Consumers become coupled to ORM implementations and lifecycles.
- Database migrations break consumers even when business event semantics stayed stable.

Use dedicated external DTOs like `OrderConfirmedPayloadV1` and test-protected mappers.

## 20. Consumers Must Dispatch Handlers by Type and Version

Example Java consumer using Spring Kafka (this is an **independent application**, not part of the `orders` module):

```java
// Example package of the standalone warehouse service.
package com.example.warehouse.consumer;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.UUID;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConfirmedKafkaConsumer {

    private final ObjectMapper json;
    private final FulfillmentUseCase fulfillment;

    public OrderConfirmedKafkaConsumer(
            ObjectMapper json,
            FulfillmentUseCase fulfillment) {
        this.json = json;
        this.fulfillment = fulfillment;
    }

    @KafkaListener(
        topics = "${warehouse.orders.topic}",
        groupId = "warehouse-order-confirmed")
    public void onMessage(String body) throws Exception {
        JsonNode root = json.readTree(body);

        String type = root.path("type").asText();
        int version =
            root.path("schemaVersion").asInt(-1);

        if (!"shop.orders.order-confirmed".equals(type)) {
            throw new UnsupportedEventContractException(
                "Unexpected type: " + type);
        }

        if (version != 1) {
            throw new UnsupportedEventContractException(
                "Unsupported schemaVersion: " + version);
        }

        UUID eventId = UUID.fromString(
            root.path("eventId").asText());

        JsonNode data = root.path("data");
        String orderId = data.path("orderId").asText();
        String currency = data.path("currency").asText();
        long amount = data.path("totalMinor").asLong(-1);

        if (orderId.isBlank()
                || !"VND".equals(currency)
                || amount <= 0) {
            throw new InvalidEventPayloadException(
                "Invalid OrderConfirmed V1");
        }

        fulfillment.fulfillOnce(
            eventId, orderId, currency, amount);
    }
}
```

`FulfillmentUseCase`, `UnsupportedEventContractException`, and `InvalidEventPayloadException` are **assumed consumer-owned types** that must be defined alongside matching error handler/DLQ configuration. The example uses `JsonNode` to make validation steps explicit; production should use schema validation and type-safe readers, avoiding `path(...).asText()` silently coercing missing/wrongly typed values.

To make it production-safe, also validate:

- `root` is non-null (empty/invalid JSON).
- `eventId` is a valid UUID and `aggregateId` matches `orderId` per contract.
- Timestamps/UTC, field lengths, enum values, and schema constraints.
- Required fields have exact JSON types rather than silent default conversions.
- Consumer groups, offsets, error handlers, and DLQ policies.
- Whether messages arriving on the wrong topic/type are skipped, rejected, or DLQ'd per the **topic contract**.

**Never catch every exception and return normally.** If the Kafka container treats the method as succeeding, the message can be acked/committed and lose its chance to be handled properly.

## 21. Consumer Contract Tests: Run the Real Reader Against Producer Fixtures

A consumer contract can be tested using a **fixed V1 message** published by the producer:

```json
{
  "eventId": "1b2bb5da-6de6-4279-b92b-a3c8b9052841",
  "type": "shop.orders.order-confirmed",
  "schemaVersion": 1,
  "source": "urn:shop:orders",
  "aggregateId": "ORD-1001",
  "occurredAt": "2026-11-26T03:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "currency": "VND",
    "totalMinor": 125000
  }
}
```

Consumer-side tests should prove:

| Case | Input | Expected Outcome |
| --- | --- | --- |
| `CON-001` | Valid V1 | Invokes fulfillment for exactly one business operation |
| `CON-002` | Missing `orderId` | Rejects/DLQs, creates no fulfillment |
| `CON-003` | Negative or wrong-typed `totalMinor` | Validation error, writes no data |
| `CON-004` | `schemaVersion=2` when only V1 supported | Unsupported version classified cleanly, no infinite retry |
| `CON-005` | Unknown `type` | Follows topic contract: filter or DLQ |
| `CON-006` | V1 with added optional field | Old reader still accepts if compatibility policy demands |
| `CON-007` | Already-processed event with same `eventId` | No duplicate business side effects |
| `CON-008` | Historical event from archive | New reader still decodes it |
| `CON-009` | Malformed timestamp | Rejects/alerts per schema |
| `CON-010` | Two distinct events for the same order | Handled via state machine/ordering, not just event ID |

**Never write consumer contract tests using a mock of the consumer itself.** Use the consumer's real parser, validator, and handler, with fake ports if isolating databases/remote adapters. Add real integration tests when verifying idempotency and persistence.

## 22. Version Compatibility Is a Matrix, Not an Auto-Incrementing Number

Suppose the producer adds `salesChannel` in V2. Distinguish:

- **New consumers reading old V1 events** during historical replays.
- **Old consumers reading new events** during staggered rollouts.
- **Syntactic schema compatibility:** fields, types, nullability/defaults/unknowns.
- **Semantic compatibility:** currency/units/meaning/publish conditions.
- **Routing compatibility:** topics, headers, logical types, keys.
- **Operational compatibility:** retention, replay, retries, ACLs, and deploy order.

### V1 Change Matrix

| Change | Potentially Safe? | Conditions |
| --- | --- | --- |
| Add optional `salesChannel` field | Potentially | Old readers ignore unknowns; new readers handle absence/defaults |
| Add required `customerTier` | Usually breaking | New consumers reading historical V1 lack the field |
| Rename `totalMinor` to `totalAmount` | Breaking | Consumers look for old field |
| Change integer to string | Breaking | Parser/validator type mismatch |
| Change currency unit while keeping integer | **Semantically breaking** | Parses cleanly yet computes wrong money |
| Add enum value | Potentially breaking | Exhaustive switches/strict validators |
| Reorder JSON object properties | Usually non-breaking | Readers parse by field name |
| Change `occurredAt` from UTC ISO to epoch | Format breaking | Readers no longer parse as before |
| Change Kafka topic | Routing breaking | Subscriptions/ACLs/retention change |
| Change `type` while keeping payload | Classification breaking | Handlers fail to match logical type |
| Change key from `orderId` to random UUID | Potentially ordering breaking | Per-order partitioning no longer preserved |

Never claim "adding an optional field is always safe"; it depends on deserializers and schema compatibility policies. With Avro/Protobuf, reader/writer/default rules differ from JSON; use tooling matching the chosen format.

## 23. Migrating V1 → V2 on Breaking Changes

A compatible rollout typically requires:

```mermaid
flowchart TD
    A["V1 running"] --> B["Define V2 + consumer impact"]
    B --> C["V1/V2 golden fixtures and schema tests"]
    C --> D["Deploy consumers reading V1 and V2"]
    D --> E["Producer emits V2 or controlled dual-publish"]
    E --> F["Monitor DLQ/unknown versions/lag"]
    F --> G["Retire V1 after consumer/replay obligations finish"]
```

When **dual-publishing** the same business fact in V1 and V2:

- The two messages may arrive out of order.
- A consumer subscribed to both can process duplicates.
- Preserve stable event identity and explicitly define whether `eventId` is shared across representations.
- Consumers can deduplicate by event ID **for the business fact**, while producers/transports may distinguish `eventId + version/type` to track individual representations.
- If V2 alters semantics so much that it is no longer the same fact, do not mechanically reuse the same identity.
- Retire V1 only after confirming no consumer or replay/backfill job still needs it.

A schema version is not a Git commit counter. Bump versions when contracts change per policy, not to bypass reviews for compatibility-breaking edits.

## 24. Kafka Keys, Partitions, and Processing Order

In Kafka, the producer sends:

```java
kafka.send(
    "shop.order-events.v1",
    event.orderId(),
    encodedJson);
```

Using `orderId` as the key can route events for **the same order** to the same partition with appropriate partitioner/config. However, distinguish:

- Kafka guarantees record ordering **within a single partition**, not global ordering across all partitions/topics.
- Consumer groups can process multiple partitions in parallel.
- Changing partition counts, custom partitioners, or key strategies can break per-aggregate ordering over time without careful design.
- Retries/DLQs can cause an older event to be processed after a newer event.
- Duplicates/replays require checking sequence/state transitions, not just arrival order.

If the warehouse requires `OrderConfirmed` before `OrderCancelled`, the contract can include an owner-controlled `aggregateVersion` or sequence number. **Timestamps are not a total ordering guarantee.**

### Example of Out-of-Order Arrival

```text
Producer:
  1. OrderConfirmed(ORD-1001, version=5)
  2. OrderCancelled(ORD-1001, version=6)

Actual consumer:
  OrderCancelled arrives first (due to separate replay/retry stream)
  OrderConfirmed arrives later
```

If a consumer blindly applies "the latest message received", it can reopen a cancelled order. You need state machines and version checks matching the business contract, not sleep/delay hacks.

## 25. Event Identity and Consumer Idempotency

Broker delivery should generally be assumed **capable of duplicates**. A consumer receives an event, writes fulfillment successfully, and crashes before committing its offset. Upon restart, the broker redelivers the same event.

Consumers need state keyed by identity:

```text
processed_events
  consumer_name      VARCHAR
  event_id           UUID
  processed_at       TIMESTAMP
  PRIMARY KEY (consumer_name, event_id)
```

Use `(consumer_name, event_id)` if multiple logical consumers share storage; one event can validly apply to each distinct consumer.

### Idempotent Flow for Side Effects in the Same Database

```mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Consumer
    participant D as Warehouse DB
    K->>C: OrderConfirmed(eventId=E)
    C->>D: BEGIN
    C->>D: INSERT processed_events(E) if absent
    alt E is new
        C->>D: INSERT/UPDATE fulfillment
        C->>D: COMMIT
        C-->>K: acknowledge per container policy
    else E already processed
        C->>D: No-op / finish transaction
        C-->>K: acknowledge
    end
```

With PostgreSQL, you can use a unique constraint and an atomic insert such as:

```sql
INSERT INTO processed_events (consumer_name, event_id, processed_at)
VALUES ('warehouse-fulfillment', :eventId, CURRENT_TIMESTAMP)
ON CONFLICT (consumer_name, event_id) DO NOTHING;
```

**Design requirement:** claiming the event and updating fulfillment must happen within the **same appropriate DB transaction**. If the insert affects 0 rows, it is an already-processed duplicate; if the business action fails, the transaction must roll back the claim too. Never do `existsById(...)` followed by `save(...)` in two unsynchronized steps: races between consumers can duplicate side effects.

### When Side Effects Are External Emails/HTTP

A DB transaction cannot automatically roll back an already-sent email. If a consumer sends an email and crashes before persisting `processed_events`, a retry can send a second time. You need remote idempotency keys, intent outboxes, state machines, or appropriate reconciliation. **Never claim end-to-end exactly-once merely because a unique index exists.**

## 26. Consumer Error Contracts: Retryable, Permanent, and Outcome Unknown

| Consumer Error | Category | Example Policy |
| --- | --- | --- |
| Unparseable JSON | Permanent format error | DLQ/quarantine, no infinite retries |
| Unsupported schema version | Permanent contract mismatch | Alert/schema migration/DLQ |
| Missing required field | Permanent payload error | Reject/DLQ; do not fulfill |
| Currency/amount violates invariant | Semantic contract error | Reject, owner investigates |
| Transient DB connection drop | Potentially transient | Bounded retry + backoff |
| Rolled-back deadlock/serialization failure | Transaction retryable | Ensure no external side effect before rollback |
| Remote warehouse API post-send timeout | Outcome unknown | Status lookup/idempotency, no blind retries |
| Already-processed duplicate `eventId` | Expected redelivery | Idempotent no-op |
| Out-of-order event | State/ordering conflict | Buffer/reconcile or reject per policy |
| Wrong permissions/ACLs | Operational/configuration | Alert, no infinite hot retries |

Spring Kafka provides error handlers/recoverers and supports dead-letter routing depending on version/configuration. **Merely throwing an exception does not automatically route messages to a DLQ**; you must configure retry counts, backoff, exception classification, DLT topics/producers, and offset commit rules.

Consumers must never do:

```java
try {
    handle(message);
} catch (Exception ignored) {
    // Returns normally -> broker may treat as handled.
}
```

This pattern can silently drop messages. Conversely, endlessly retrying unsupported versions builds up backlog without fixing data.

## 27. Consumption Contracts Do Not End at Deserialization

A valid consumer contract must answer:

1. Which business fact does `OrderConfirmed` carry?
2. Is the consumer permitted to create fulfillment when an order is confirmed yet unpaid?
3. Can the consumer reprocess an event? What is the idempotent behavior?
4. When cancellation arrives before confirmation, what happens?
5. Can the consumer replay history without re-triggering unwanted external actions?
6. Can a single `orderId` have multiple valid event versions?
7. When data is missing after a producer contract change, who gets alerted?
8. How long are events retained and how long is V1 supported?
9. Is sensitive data present in payloads or logs?
10. What defines "done": DB commit, HTTP success, or broker ack?

**Successful deserialization is only a necessary condition.** Semantic correctness and side-effect correctness must be verified by consumer-side contract tests.

## 28. Producer-Driven and Consumer-Driven Contract Testing

Two complementary approaches:

### Producer-Driven

The `orders` owner publishes schemas, golden fixtures, and version policies. Producer tests prove output **matches the published schema**. Whenever mappers/DTOs change, CI forces checks against schemas/golden fixtures.

### Consumer-Driven

The warehouse consumer publishes its real expectations: required fields, supported versions, currency semantics, and missing/duplicate/out-of-order handling. The producer runs provider verification or matching contract suites before shipping V2.

| Question | Producer Test | Consumer Test |
| --- | --- | --- |
| Is `type` right? | Mapper emits exact literal | Dispatcher matches/routes accurately |
| Is `schemaVersion` preserved? | V1 mapper always emits 1 | V1 reader parses; unknown V2 classified |
| Is `totalMinor` in the right unit? | Assertions use concrete values | Consumer computes/persists in right unit |
| Is timestamp format right? | Deterministic serialization | Deterministic parse/replay |
| New optional field? | Permitted by schema policy | Old consumer survives extra fields |
| Duplicate event? | Stable event ID on resend | Does not duplicate fulfillment |
| Right broker route? | Producer integration | Consumer subscribes to right topic |
| Transactions/recovery? | Registry/outbox tests | Retry/idempotency tests |

In a **single-repository modulith**, Java event types provide compile-time safety for **in-JVM** modules; out-of-JVM consumers still require wire compatibility even when producer and consumer use the same language.

## 29. Testing Transactions: Published Differs from Committed and Delivered

A practical question: if `ConfirmOrderService` calls `publishEvent(...)` and the transaction later fails, does the external event reach Kafka?

Tests must distinguish:

- `PublishedEvents` records events inside the Spring context.
- `@TransactionalEventListener(AFTER_COMMIT)` qualifies only when the transaction commits.
- A durably configured registry/outbox tracks publication state alongside transactions.
- Kafka sends have their own acknowledgements.
- Consumers have their own processing outcomes.

### Testing Transaction Phases with a Synchronous Probe

```java
// Idea inside a test with PlatformTransactionManager manager,
// ApplicationEventPublisher publisher, and synchronous probe.
var transactions = new TransactionTemplate(manager);

transactions.executeWithoutResult(status -> {
    publisher.publishEvent(sampleOrderConfirmed());
    assertThat(probe.observed()).isEmpty();
});

assertThat(probe.observed())
    .containsExactly("ORD-1001");
```

The probe must be a bean with a **synchronous** `@TransactionalEventListener(AFTER_COMMIT)`, and `sampleOrderConfirmed()` is a test factory. This snippet illustrates the technique rather than being a standalone test. Similar rollback tests can throw an exception/`setRollbackOnly()` and assert the probe remains empty.

**Crucial trap:** if a test class carries Spring Test-managed `@Transactional`, it usually rolls back after each method; `TransactionTemplate` with `REQUIRED` may merely join the outer transaction. When testing real commits, omit the outer test transaction, or use `TestTransaction.flagForCommit()` with `TestTransaction.end()` and clean up data.

### Why Is a Post-Commit Adapter Alone Still Not Enough?

A synchronous post-commit listener can call `kafka.send(...)`, yet the send is asynchronous. If the method returns before acknowledgement, a green probe test proves only **the send was initiated**, not that the broker stored the message. Test producer results/acks or consume the message from a test broker.

## 30. Persistence Integration: Order State, Outbox, and Identity

To prove **orders commit before externalization**, the `orders` module needs a database integration test with the real `OrderLedger` implementation, proper schemas/migrations, and production-compatible transaction manager.

Skeleton using PostgreSQL Testcontainers:

```java
// src/test/java/com/example/shop/orders/OrdersPersistenceContractTest.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@ApplicationModuleTest
class OrdersPersistenceContractTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(
            DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url",
            postgres::getJdbcUrl);
        registry.add("spring.datasource.username",
            postgres::getUsername);
        registry.add("spring.datasource.password",
            postgres::getPassword);
    }

    @Test
    void confirmsOrderAndCommitsPublicationState() {
        // TODO: use real JPA/JDBC OrderLedger;
        // set up fixtures/schema, invoke service via proxy;
        // verify order readable after commit;
        // verify registry/outbox if configured.
    }
}
```

**This is an infrastructure skeleton, not a complete test.** It requires Postgres driver, Testcontainers, Docker, entities/repositories/schemas, migrations, fixtures, transaction assertions, and cleanup. `@ApplicationModuleTest` does not auto-create tables or prove commits simply because a DataSource exists in context.

Core scenarios:

| Scenario | Required Assertion |
| --- | --- |
| Confirmation succeeds | Order state committed; event identity durable if contracted |
| Validation fails | No order written, no domain event published |
| DB constraint fails at flush/commit | No external event emitted for rolled-back transaction |
| Confirmation called twice for same order | Does not create two state transitions/events off-contract |
| Crash after commit, before send | Outstanding publication/outbox recovers |
| Send ack lost yet broker wrote message | Retry reuses same event ID; consumer deduplicates |
| Outbox/registry retries | Does not alter `type`/`schemaVersion`/payload of same event |
| Schema migration | Historical V1 fixtures still read properly |

An `@MockitoBean OrderLedger` can be useful for module behavior tests, yet **must never** serve as proof of SQL, unique constraints, isolation, or commits.

## 31. Broker Integration: Verifying Bytes Actually Leave Producer and Reach Consumer

With Kafka Testcontainers or a suitable test broker, an integration test should:

1. Start the broker with application-compatible configuration.
2. Enable profile `external-messaging` and supply `shop.order-events.topic`.
3. Configure producer JSON serializers identically to production.
4. Execute a real committed source transaction so the `AFTER_COMMIT` listener runs.
5. Subscribe to the topic from an independent consumer test or test Kafka client.
6. Read key, payload, headers, `type`, and `schemaVersion`.
7. Validate JSON Schema V1 and business values.
8. Test rollback: no new message emitted for that transaction.
9. Test broker unavailable/future failure: observe exceptions/acks and registry/outbox as needed.
10. Test duplicates/replays with identical `eventId` and consumer idempotency.
11. Clean up consumer groups/topics/fixtures to avoid cross-test flakiness.

### Intentional Test Sketch

```java
// Once broker and producer test are set up:
// 1. Confirm through service with real transaction and DB.
orders.confirm("ORD-1001", "VND", 125000L);

// 2. Poll one ConsumerRecord<String, String>
//    from topic shop.order-events.v1 within a bounded timeout.
ConsumerRecord<String, String> record =
    pollOneRecordWithTimeout();

// 3. Assert both key and wire payload.
assertThat(record.key()).isEqualTo("ORD-1001");

JsonNode root = objectMapper.readTree(record.value());
assertThat(root.path("type").asText())
    .isEqualTo("shop.orders.order-confirmed");
assertThat(root.path("schemaVersion").asInt())
    .isEqualTo(1);
assertThat(root.path("data").path("totalMinor").asLong())
    .isEqualTo(125000L);
```

`pollOneRecordWithTimeout()`, `orders`, `objectMapper`, and broker setup are assumed test fixtures. **Do not treat this as a runnable standalone test.** Across versions, Testcontainers Kafka container classes/packages differ; pick compatible dependencies rather than copying unconfigured snippets.

Most importantly: **a test that only runs `verify(kafkaTemplate).send(...)` is not a broker integration test.** It only proves the adapter invoked a method.

## 32. Consumer DB Integration: Handling Duplicates and Concurrent Delivery

A consumer idempotency integration test using PostgreSQL or a suitable database should keep the real repository:

| Case | Data/Conditions | Assertion |
| --- | --- | --- |
| Valid single event | Fresh `eventId` | Creates exactly one fulfillment |
| Redelivery of same event | Identical `eventId` | Creates no second fulfillment |
| Two threads receive same event | Concurrent | Unique constraint/transaction blocks race |
| New event for same order | Different `eventId` | Follows state machine; not broken by deduplicating only on `orderId` |
| Database rollback | Error between claim and business write | No stale processed marker remains |
| Consumer crashes after commit before offset commit | Broker redelivery | Idempotent no-op |
| External HTTP side effect succeeds then crash | Remote result unknown | Never blindly re-invoke; use remote idempotency/reconcile |
| Unsupported version | V2 on V1 reader | DLQ/alert; never records success state |

**Do not test only `processedRepository.existsById(eventId)`.** Exercise the production execution path (atomic claim + business update), including unique constraints and races.

For emails or external HTTP APIs, a local transaction alone cannot prevent duplicate effects. Consumers need explicit contracts with outbound adapters.

## 33. Observability: Knowing Where an Event Got Stuck

An ideal trace links:

```text
HTTP command / correlationId
  -> orders transactionId / orderId
  -> domain eventId
  -> publication registry/outbox record
  -> Kafka topic/partition/offset
  -> consumer group / delivery attempt
  -> warehouse processed_event record
  -> fulfillmentId
```

Metrics helping isolate failures:

- Domain-published events count by type.
- Externalized events count by type/version.
- Producer send failures/ack latency.
- Outstanding publication count and age.
- Consumer lag by group/partition.
- Unknown event type/version count.
- Validation failures by schema version.
- Suppressed duplicate events count.
- Retry budget exhausted count and DLQ age.
- Reconciliation/manual repair backlog.

Never log full payloads containing PII/tokens/card information. Use correlation IDs/event IDs and stable error codes for investigation.

### A Common Monitoring Trap

**Producer acked by Kafka** does not mean **consumer fulfilled**. If dashboards monitor only producer metrics, failures in the consumer database go unnoticed. Monitoring must measure through to **business outcomes** as required.

## 34. Anti-Patterns to Block in Code Review

### 34.1. Serializing Domain Entities Directly

```java
// Anti-pattern: leaks implementation/schema.
kafka.send(topic, objectMapper.writeValueAsString(orderEntity));
```

Replace with mappers producing contract payloads; never put JPA entities or lazy proxies on the wire.

### 34.2. Using Java Class Names as Logical Types

```java
// Anti-pattern with independent consumers:
String type = event.getClass().getName();
```

Renaming Java packages breaks out-of-JVM dispatchers. Keep contracted logical type literals or schema identities.

### 34.3. Generating a New UUID When Replaying the Same Event

```java
// Anti-pattern: every retry creates a new identity.
String eventId = UUID.randomUUID().toString();
producer.send(originalBusinessEvent, eventId);
```

When replaying **the same event**, preserve the original ID. For a new business command, generating a new event ID can be valid; distinguish the two cases.

### 34.4. Treating Post-Commit Callbacks as Outboxes

`@TransactionalEventListener(AFTER_COMMIT)` only shifts execution timing. It does not create durable publication records or handle async producer failures.

### 34.5. Ignoring Unsupported Versions and Acking

If a handler catches schema errors and returns normally, messages vanish unprocessed. Use error taxonomies and observable DLQs/reconciliation.

### 34.6. Infinitely Retrying Every Exception

Poison messages or type mismatches will loop forever. Retries apply only to transient failures with budgets/backoff, and consumers must be idempotent.

### 34.7. Using `ApplicationModules.verify()` Instead of Schema Tests

Architecture tests cannot see contracts of independently deployed out-of-JVM consumers. You must verify names/types/schemas/routes with fixtures/schemas/integration tests.

### 34.8. Running One Giant `@SpringBootTest` Without Payload Assertions

A booting full context does not mean the contract is right. Tests need assertions **on wire bytes and consumer outcomes**.

## 35. Failure Scenario Matrix by Breakpoint

| Breakpoint | Impact | Gate That Must Catch It |
| --- | --- | --- |
| Service fails to publish event | Consumers lack information | `@ApplicationModuleTest`, `PublishedEvents` |
| Service publishes before validation | Consumers receive bad events | Negative module tests |
| Transaction rolls back after publish call | Event must not externalize per policy | Transaction/after-commit tests |
| Mapper renames `type` | Consumer picks no handler | Producer wire contract |
| Mapper changes currency unit | Consumer miscalculates despite parsing | Semantic fixtures/assertions |
| Producer topic/key wrong | Consumer misses messages or loses ordering | Kafka broker integration |
| JVM crashes after DB commit, before send | Lost events if non-durable | Registry/outbox recovery integration |
| Kafka ack lost | Producer may resend | Duplicate producer/consumer scenarios |
| Consumer unsupported version | Infinite retries or lost messages | Consumer error/DLQ tests |
| Consumer DB fails after parse | Redelivery | Transaction + retry integration |
| Consumer commits DB before offset commit | Redelivery of same event | Idempotency tests |
| Consumer processes same event concurrently | Duplicate side effects | Unique constraint/concurrency tests |
| Consumer sees out-of-order events | Invalid state transitions | Aggregate version/state machine tests |
| V1 retired too early | Old consumers/replays break | Compatibility matrix and rollout gates |

When CI fails, classify clearly as **domain publication**, **wire mapping**, **transport**, **consumer behavior**, **persistence/idempotency**, or **architecture dependency**. Never fix schema errors by widening `BootstrapMode`.

## 36. CI Quality Gates: Protecting Producer and Consumer Independently

| Gate | Tests | Protected Contract |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.of(ShopApplication.class).verify()` | Ownership/API boundaries/cycles/dependencies |
| **Module behavior** | `OrderPublicationContractTest` | Publish conditions, domain payloads |
| **Producer mapping** | `OrderConfirmedWireContractTest` | `type`, version, fields, timestamps, event ID |
| **Schema compatibility** | JSON Schema/Avro/Protobuf checks + historical fixtures | V1/V2 readers/writers |
| **Transactions** | Commit/rollback/JPA tests | No externalization on rolled-back orders |
| **Reliability** | Registry/outbox/recovery tests | Outstanding handling, resends, acks |
| **Kafka producer** | Broker/Testcontainers | Topics/keys/bytes/acks |
| **Consumer contract** | Reader/validator/handler on golden fixtures | Parsing, business invariants, unsupported versions |
| **Consumer DB** | PostgreSQL/unique keys/concurrency | Duplicate suppression |
| **Consumer messaging** | Container error handler/DLQ tests | Retries/backoff/permanent errors |
| **Selected end-to-end** | Confirm → broker → warehouse | Business outcomes along critical paths |

A pipeline can run architecture, publication, and schema tests on every pull request, and broker/database/recovery tests at integration gates. However, if a critical contract's only integration test is skipped prior to deploy, the quality gate fails to protect it.

### Checks That Should Block Merges

- [ ] Changing `type`/`schemaVersion`/fields without updating contracts and consumer verification.
- [ ] Removing historical golden message tests.
- [ ] Externalizing entities or sensitive data directly.
- [ ] Moving public events into `internal` forcing other Java modules to import internal types.
- [ ] Firing adapters pre-commit when contracts require post-commit.
- [ ] Retiring V1 while consumers/replays are not ready.
- [ ] Dropping consumer idempotency while retaining at-least-once delivery.
- [ ] Allowing unknown schemas/poison events to retry endlessly.
- [ ] Omitting broker ack/recovery assertions while claiming durable delivery.
- [ ] Leaving key/ordering requirements unproven.

## 37. Case Study: Adding V2 While Warehouse Consumer Has Not Upgraded

**Context:** `orders` V1 has payload:

```json
{
  "orderId": "ORD-1001",
  "currency": "VND",
  "totalMinor": 125000
}
```

The producer team changes it to:

```json
{
  "orderId": "ORD-1001",
  "currency": "VND",
  "total": 125.0,
  "salesChannel": "WEB"
}
```

The producer still sends `type=shop.orders.order-confirmed` and `schemaVersion=1`.

### Why Is This Wrong?

1. `totalMinor` disappeared; V1 readers lose the field they expect.
2. Changing `total` from integer minor units to decimal breaks both **syntax and semantics**.
3. Keeping `schemaVersion` unchanged disguises a breaking change.
4. Independently deployed consumers may remain on V1 for days.
5. Historical replays require consumers to understand **both** old and new schemas during migration.

### Alternative Plan

- Define `OrderConfirmedPayloadV2` and a new schema version.
- Explicitly define `total`'s unit and whether to use decimal/string or keep minor units.
- Keep V1 tests and add V2 producer tests.
- Write consumer tests reading historical V1 and V2.
- Deploy consumers supporting both versions before producers emit V2, if policy allows.
- If dual-publishing, verify consumers do not create two fulfillments for the same business event.
- Monitor unknown versions, DLQs, lag, and error rates before retiring V1.

**Never rename fields just for aesthetics.** External payloads are APIs with real consumers, not internal objects free to mutate casually.

## 38. Practice Exercise: Building a 3-Layer Contract Test

### Requirements

The system has an `orders` module and an independently deployed warehouse consumer. Write tests for three objectives.

**Layer A — Domain publication**

- Valid order confirmation → exact single `OrderConfirmed` with `eventId`, `orderId`, `currency`, `totalMinor`.
- Invalid input → ledger never called, nothing published.
- If the service runs a real transaction, rollback produces no external side effects per policy.

**Layer B — Wire contract**

- Mapper outputs `type=shop.orders.order-confirmed`, `schemaVersion=1`.
- `occurredAt` is UTC ISO-8601.
- Event ID stays unchanged when mapping the same domain event multiple times.
- V1 JSON has all required fields, exact types, and semantic values.
- No ORM entities, tokens, or unnecessary personal data serialized.

**Layer C — Consumer behavior**

- V1 fixture accepted by real reader.
- Missing `orderId` and unknown version → rejected/DLQ'd per policy.
- Duplicate `eventId` does not create two fulfillments.
- Two concurrent messages with identical ID blocked by unique constraint.
- Replaying V1 on the new consumer still succeeds.
- Producer/consumer tested across Kafka Testcontainers when transport proof is needed.

### Implementation Hints

Do not mock everything in one giant test. Pick intentional boundaries: A mocks the ledger when testing pure publication while providing suitable transaction infrastructure; B uses the real mapper/serializer; C uses the real consumer reader and real database for idempotency; separate broker tests run real Kafka.

## 39. Self-Check Questions

1. At what boundary do domain events and externalized messages differ?
2. Must a Java class name always be the wire logical `type`?
3. Why does `ApplicationModules.verify()` not prove out-of-JVM consumers can read V1?
4. Does `PublishedEvents` prove the Kafka broker received a message?
5. Can `eventId` and `orderId` replace each other for every deduplication case?
6. Why must mappers not generate a new event ID when retrying the same event?
7. Should `schemaVersion` track application releases or wire contracts?
8. Can renaming a Kafka topic be breaking even when JSON stays identical?
9. Is adding an optional field always compatible for every JSON consumer?
10. What is wrong with replacing `totalMinor` with decimal `total` while keeping V1?
11. Why does `@TransactionalEventListener(AFTER_COMMIT)` not automatically guarantee durable delivery?
12. If no transaction is active, does a transactional listener run by default?
13. Does `KafkaTemplate.send(...)` returning mean broker acknowledgement arrived?
14. Do registries/outboxes automatically produce end-to-end exactly-once delivery?
15. When a producer misses an ack, what must consumers guard against?
16. Why do consumers use unique constraints for deduplication instead of `existsById(...)` alone?
17. If a consumer sends an external email outside the DB and crashes, what bug can replay trigger?
18. Does Kafka guarantee global ordering across all events of all orders?
19. When must consumers use `aggregateVersion`/state machines?
20. Should unknown event versions be retried indefinitely?
21. Why does a message callback swallowing all exceptions risk losing messages?
22. Why does a V1 schema validator allowing `additionalProperties` still not guarantee old consumers can read V2?
23. With independently deployed consumers, should V2 consumers or V2 producers generally deploy first?
24. When dual-publishing V1 and V2, what business side-effect risk arises?
25. Which tests need Kafka Testcontainers and which do not?
26. Why might an `@Transactional` test with default rollback fail to trigger `AFTER_COMMIT` callbacks?
27. Which test checks that DB orders committed and messages survived a crash?
28. When changing an event's Java package while keeping the wire schema, which consumers can break?
29. Why should JPA entities not be externalized directly?
30. Which minimum evidence groups does a complete CI quality gate require?

**Suggested answers:** (1) in-JVM Spring event boundary vs. out-of-JVM transport/serialization; (2) no; (3) does not inspect external readers/schemas; (4) no; (5) no; (6) consumers need to deduplicate the same logical event; (7) wire schema/contract; (8) yes; (9) no, depends on reader policy; (10) syntax/semantic breaking change without migration; (11) does not persist durably or await broker acks by default; (12) no, unless intentional fallback is set; (13) no; (14) no; (15) duplicates or unknown outcomes; (16) prevents races/concurrent deliveries; (17) duplicate side effects; (18) no, ordering is per partition; (19) when events for one aggregate can arrive out of order; (20) no; (21) broker may treat processing as succeeded; (22) validators and deserializers are separate mechanisms; (23) usually consumers supporting V1+V2 first; (24) processing the same fact twice; (25) broker integration needs Kafka; mapper/schema tests do not; (26) no commit occurred; (27) persistence + registry/outbox/broker recovery integration; (28) in-JVM Java listeners, whereas wire consumers survive if logical type stays unchanged; (29) schema/PII/lazy-proxy leaks; (30) architecture, publication, mapper/schema, compatibility, transaction/reliability, broker, and consumer idempotency tests.

## 40. Checklist Before Accepting an Externalized Event

- [ ] Event has a clear **owner module** and business fact.
- [ ] Java domain event sits in an intentional public API/named interface if other JVM modules consume it.
- [ ] Logical event type does not accidentally depend on Java class/package names.
- [ ] Schema version, name, route/topic, key, and source are documented in the contract.
- [ ] Payload DTOs leak no ORM entities, secrets, or unnecessary PII.
- [ ] Fields specify required/type/unit/default/nullability clearly.
- [ ] Event ID stays stable across resends/replays of the same event.
- [ ] Event ID, aggregate ID, and correlation ID are distinguished.
- [ ] Publish conditions and transaction commit phases are verified.
- [ ] Mapper/serialization tests exist with golden JSON/schemas.
- [ ] Consumers read historical V1 fixtures and handle newer versions per policy.
- [ ] Breaking changes, V2 rollouts, and conditional V1 retirement plans exist.
- [ ] Broker key/ordering/partition semantics are defined.
- [ ] Producer acknowledgement and publication completion have clear definitions.
- [ ] Registry/outbox is configured and tested when durable recovery is required.
- [ ] Consumers implement idempotency, retry budgets, DLQs, and error classification.
- [ ] Duplicate/concurrent redeliveries do not duplicate database side effects.
- [ ] External HTTP/email side effects are guarded independently.
- [ ] `PublishedEvents` is never mistaken for broker delivery or consumer success.
- [ ] `ApplicationModules.verify()` is a mandatory CI architecture gate.
- [ ] Broker/database integration tests cover key runtime promises.
- [ ] Metrics/tracing exist for outstanding publications, lag, unknown versions, DLQs, and duplicates.
- [ ] Dependencies are not loosened, `internal` is not exposed, and tests are not disabled just to make pipelines green.

## 41. Summary: Keeping Promises Once Messages Leave the JVM

Four questions must always be answered:

1. **Who owns the event?** — source module, public API, and architectural dependencies guarded by `ApplicationModules.verify()`.
2. **What travels on the wire?** — logical type, schema version, envelope, payload, units, and routes locked down by mapper/schema tests.
3. **How do consumers handle it?** — readers/validators, state machines, idempotency, retries/DLQs, and compatibility tested on the consumer side.
4. **Will messages arrive?** — transaction commits, registries/outboxes, producer acks, brokers, and recovery proven by integration tests at the required reliability level.

**Remember:** in Spring Modulith, `@ApplicationModuleTest` and `PublishedEvents` protect **domain publication**, whereas externalized events with consumers are **contracts across serialization, transport, and independent deployment boundaries**. Only by combining `ApplicationModules.verify()`, mapper/schema tests, consumer contract tests, and broker/database/reliability integration in the CI quality gate can we verify that an internal module change does not silently break systems consuming its events.
