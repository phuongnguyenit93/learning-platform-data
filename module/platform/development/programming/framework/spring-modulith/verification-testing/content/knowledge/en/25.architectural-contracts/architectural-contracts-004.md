# Event Name, Payload, and Version Contracts

## 1. When an Event Still Fires, Yet Consumers Stop Understanding It

Suppose a Spring Modulith application has an `orders` module that publishes an event when an order is accepted. The `notifications` module listens to the event to send emails; another adapter forwards the event to Kafka for a reporting system to process. The development team renames `OrderSubmitted` to `OrderCreated`, renames `amountCents` to `total`, and keeps the same Kafka topic. Service unit tests may stay green, yet downstream consumers run into three categories of trouble:

1. **Event name:** consumers subscribe or route by the old name and no longer receive/recognize the event.
2. **Payload:** consumers read a field that was deleted, changed type, or changed units.
3. **Version:** producer and consumer disagree on schema or event semantics without compatibility and versioning rules.

Together, these three elements form the **event contract**. The contract is not merely a Java `record`; it describes what the **source module commits to publishing** and what **consuming modules can rely on**.

This lesson belongs to the **Architectural contracts** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. Following the module's learning objectives, we must guard boundaries with `ApplicationModules` and dependency rules; use `@ApplicationModuleTest` to test events; verify databases, messaging, and transactions when needed; and then assemble a CI quality gate to block contract-breaking changes.

**Foundational conclusion:** "called `publishEvent(...)`" does not prove the right **name, payload, and version**; and "`PublishedEvents` contains the event" does not prove consumers or brokers succeeded in processing it.

## 2. Distinguishing Three Names That Are Easily Mixed Up

In Spring Modulith, a domain event can cross multiple boundaries:

```mermaid
flowchart LR
    S["orders service"] --> E["Java event · OrderSubmitted"]
    E --> J["Spring event listener · notifications"]
    E --> M["Externalization mapper"]
    M --> X["Logical name · shop.orders.order-submitted"]
    X --> B["Kafka topic · shop.order-events.v1"]
    B --> C["Out-of-JVM consumer"]
```

You must distinguish:

| Element | Example | Who Cares? | Impact When Changed |
| --- | --- | --- | --- |
| **Java event type** | `com.example.shop.orders.OrderSubmitted` | Java listeners in the same application; compile-time code | Renaming class/package can break compilation in consuming modules |
| **Logical event name/type** | `shop.orders.order-submitted` | Envelopes, dispatchers, registry/schema contracts, consumers | Renaming can cause misrouting even when the topic stays the same |
| **Transport destination** | Kafka topic `shop.order-events.v1` or RabbitMQ exchange/routing key | Adapters, brokers, consumer groups/subscriptions | Changing routes can prevent messages from reaching consumers |
| **Payload schema name** | `OrderSubmittedPayloadV1` | Registries and compatibility tooling | Changing subject/schema can break compatibility workflows |
| **Schema version** | `1` in envelope | Producers, consumers, serializers/deserializers | Mismatched versions can cause readers to reject events |

**Do not assume all five names must be identical.** Java types can be refactored internally while external event names remain stable for independent consumers. Conversely, changing topics is not synonymous with changing schemas.

For events used solely **within the same JVM**, the Java type and publication/listener behavior are typically the main contract. When events are externalized to Kafka, RabbitMQ, HTTP webhooks, or event logs, the logical name, schema, version, route, and consumer readability become long-term contracts.

## 3. What Must an "Event Contract Card" Specify?

Before writing code, define the event in a table listing its owner and verification method:

| Field | Example for `OrderSubmitted` |
| --- | --- |
| **Owner** | `orders` application module |
| **Business milestone** | Submit command accepted after validation and stock check |
| **Java event type** | `orders.OrderSubmitted` in public API |
| **Logical event name** | `shop.orders.order-submitted` |
| **Current external schema version** | `1` |
| **Event identity** | Unique `eventId` for a single logical publication |
| **Aggregate identity** | `orderId` |
| **Occurred at** | `occurredAt`, UTC/ISO-8601 timestamp |
| **Required payload** | `orderId`, `sku`, `quantity`, `currency`, `totalMinor` |
| **Units and invariants** | `quantity > 0`, `totalMinor > 0`, `currency` per currency convention |
| **Must not publish when** | Invalid input or insufficient stock |
| **Consumers** | `notifications` and analytics adapter |
| **Delivery/ordering** | Explicit: duplicates and delays possible; per-aggregate ordering if needed |
| **Transaction semantics** | Which transaction publishes it; externalized after commit or not? |
| **Evolution policy** | Additive changes allowed per policy; breaking changes require a new version |
| **Security** | Do not place unnecessary PII/secrets in the payload |
| **Evidence** | `PublishedEvents`, mapper/serialization tests, consumer/integration tests, `ApplicationModules.verify()` |

This is a **contract template**, not a claim that Spring Modulith guarantees all items above by default. For example, `ApplicationEventPublisher` does not automatically guarantee "exactly once", and a `KafkaTemplate.send(...)` call does not automatically prove durable delivery to every consumer.

### Distinguishing Events from Commands

An event expresses **something that happened** (e.g., "order was submitted"), not a direct command like "send email." The name `OrderSubmitted` carries historical fact semantics better than `SendConfirmationEmail`. When using events to reduce coupling, the `orders` module does not need to know how many consumers exist.

However, the event name must reflect **the exact business milestone**: if only the request was received and payment has not been checked yet, do not name the event `OrderPaid` or `OrderFinalized`.

## 4. Event Name: Naming After Stable Business Facts

Good names are easy to recognize and avoid leaking implementation details. One convention you can use:

```text
<domain>.<module>.<past-tense-business-fact>
shop.orders.order-submitted
shop.orders.order-cancelled
shop.payments.payment-authorized
```

This is an **example project convention**, not mandatory Spring Modulith syntax. A project may use `order.submitted` or `com.example.OrderSubmitted`, as long as it is stable and follows clear rules.

### 4.1. Names to Avoid

| Name | Problem |
| --- | --- |
| `OrderServiceExecuted` | Tied to implementation rather than stating a business fact |
| `OrderTableUpdated` | Forces consumers to know persistence details |
| `SendEmail` | Command targeted at a specific consumer; increases coupling |
| `Event1` or `Update` | Ambiguous; hard to route and trace in logs |
| `OrderPaid` when only authorized | Wrong semantics: authorization differs from capture/settlement |
| `OrderSubmittedV2` renamed casually for an optional field | Can create breaking routing changes even though core semantics did not change |

Decouple the **logical event name** from the **Java class name** if the event must support out-of-JVM consumers across deploy versions. You can keep `shop.orders.order-submitted` in the envelope while refactoring internal Java packages, provided the mapper/consumer contract preserves semantics.

### 4.2. Rules for Versioning in Names

Two common strategies:

1. **Stable logical name, version as metadata:** `type = "shop.orders.order-submitted"`, `schemaVersion = 1`. Routing can inspect both type and version.
2. **Major version in name/type or topic:** `shop.orders.order-submitted.v1`, `shop.order-events.v1`. On breaking changes, the new version runs in parallel or switches routes.

Both are valid depending on the organization. The key is **not mixing ad hoc changes**: simultaneously changing Java class, event type, topic, and version without a consumer migration plan.

## 5. Payload: Contracts Are Fields, Types, and Semantics

An illustrative JSON payload:

```json
{
  "eventId": "b4e30ea2-1b25-42af-89e2-48619723b347",
  "type": "shop.orders.order-submitted",
  "schemaVersion": 1,
  "aggregateId": "ORD-1001",
  "occurredAt": "2026-11-26T03:00:00Z",
  "data": {
    "orderId": "ORD-1001",
    "sku": "SKU-7",
    "quantity": 2,
    "currency": "VND",
    "totalMinor": 125000
  }
}
```

This is a **suggested external envelope**, not a JSON format automatically emitted by Spring Modulith by default. The `data` field carries the business payload; the envelope carries shared metadata for routing, correlation, replay, and deduplication.

| Field | Expected Type | Rules to Make Explicit |
| --- | --- | --- |
| `eventId` | UUID as string | Remains stable when the **same event** is resent/retried |
| `type` | Stable string literal | Not identical to the Java class name |
| `schemaVersion` | Positive integer | Incremented per defined breaking/additive change policy |
| `aggregateId` | String | Business key for grouping/ordering; e.g., `orderId` |
| `occurredAt` | UTC ISO-8601 timestamp string | Time the event occurred, not necessarily broker ingestion time |
| `data.orderId` | Non-blank string | Order identifier, not an assumed database key |
| `data.sku` | String | Case conventions, if any |
| `data.quantity` | Positive integer | Unit: item count |
| `data.currency` | Currency code | Agreed standard such as ISO 4217 where applicable |
| `data.totalMinor` | 64-bit integer | Smallest currency unit per contract; note per-currency rules |

**A field name with the right type can still violate the contract:** if `totalMinor` used to mean dong and then changes to "thousands of dong" while keeping the old name and version, consumers can silently miscalculate money. Changing semantics or units is a **breaking change**, even when JSON parsers report no errors.

### 5.1. Avoid Leaking Internal Data and Sensitive Information

Do not pass raw JPA entities, lazy proxies, access tokens, payment card details, or entire user profiles directly in events just so consumers "have enough data." Problems include:

- Unintentionally serializing JPA relationships, including unneeded data.
- Turning internal database schemas into cross-module contracts.
- Exposing PII and expanding data access scope when messages are stored/replayed.
- Consumers depending on fields whose stability the owner never promised.

Payloads should be **owned, immutable DTO/event types containing only required data**. If a consumer needs extra data, consider a query API or dedicated read model with proper access control.

## 6. Public Event APIs in Spring Modulith

Suppose the modules are:

```text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderSubmitted.java         // public event API
│   ├── OrderSubmissionService.java
│   ├── internal/OrderPolicy.java
│   └── integration/OrderExternalMapper.java
├── inventory/
│   ├── InventoryAvailability.java // public API
│   └── internal/JdbcInventoryAvailability.java
└── notifications/
    └── internal/OrderSubmittedListener.java
```

Under the common default model, `orders` and `inventory` are application modules; subpackages `orders.internal` and `orders.integration` belong to `orders`. The `OrderSubmitted` event sits in `orders`'s base package so the `notifications` module can reference it via the default API.

### 6.1. Domain Event Record

```java
// src/main/java/com/example/shop/orders/OrderSubmitted.java
package com.example.shop.orders;

import java.time.Instant;

public record OrderSubmitted(
    String eventId,
    String orderId,
    String sku,
    int quantity,
    String currency,
    long totalMinor,
    Instant occurredAt
) {
}
```

This is an **in-JVM domain event**. It does not have to share the Java name with the literal `shop.orders.order-submitted`. The fields on this record are chosen to map explicitly to the external envelope while keeping event IDs stable across retries.

### 6.2. API `orders` Is Allowed to Call

```java
// src/main/java/com/example/shop/inventory/InventoryAvailability.java
package com.example.shop.inventory;

public interface InventoryAvailability {

    boolean hasStock(String sku, int quantity);
}
```

`orders` references only `inventory`'s API. The `inventory.internal.JdbcInventoryAvailability` implementation does not need to be present in `STANDALONE` logic tests for `orders`.

### 6.3. Source Module Policy

```java
// src/main/java/com/example/shop/orders/internal/OrderPolicy.java
package com.example.shop.orders.internal;

import org.springframework.stereotype.Component;

@Component
public class OrderPolicy {

    public void validate(
            String orderId,
            String sku,
            int quantity,
            String currency,
            long totalMinor) {

        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                "Order ID must not be blank");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException(
                "SKU must not be blank");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive");
        }
        if (!"VND".equals(currency)) {
            throw new IllegalArgumentException(
                "Only VND is supported in this example");
        }
        if (totalMinor <= 0) {
            throw new IllegalArgumentException(
                "Total must be positive");
        }
    }
}
```

The currency rule is purely an **example application constraint**, not a claim that all applications handle only VND. In multi-currency systems, contracts must distinguish decimal precision, minor units, and rounding rules per currency.

## 7. Source Module Publishes Events at the Right Business Milestone

The `orders` service:

```java
// src/main/java/com/example/shop/orders/OrderSubmissionService.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import com.example.shop.orders.internal.OrderPolicy;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderSubmissionService {

    private final OrderPolicy policy;
    private final InventoryAvailability inventory;
    private final ApplicationEventPublisher events;

    public OrderSubmissionService(
            OrderPolicy policy,
            InventoryAvailability inventory,
            ApplicationEventPublisher events) {
        this.policy = policy;
        this.inventory = inventory;
        this.events = events;
    }

    public String submit(
            String orderId,
            String sku,
            int quantity,
            String currency,
            long totalMinor) {

        policy.validate(
            orderId, sku, quantity, currency, totalMinor);

        if (!inventory.hasStock(sku, quantity)) {
            throw new IllegalStateException(
                "Stock unavailable: " + sku);
        }

        var event = new OrderSubmitted(
            UUID.randomUUID().toString(),
            orderId,
            sku,
            quantity,
            currency,
            totalMinor,
            Instant.now());

        events.publishEvent(event);

        return "SUBMITTED:" + orderId;
    }
}
```

The service keeps rules simple so we can focus on the contract:

- Create the event only after validation and stock checks succeed.
- Each event contains `eventId`, `orderId`, payload, and timestamp.
- When input is invalid or stock is insufficient, **do not** publish the event.

**Important limitation of this example:** the service does not persist the order to a database yet, has no transaction boundary, and does not enforce idempotency when the same HTTP command arrives twice. Calling `submit(...)` twice can generate **two different event IDs** for the same `orderId`. If business rules require "each order can be submitted only once", production must add a unique business key/idempotency mechanism and dedicated tests. Do not treat `UUID.randomUUID()` as an exactly-once solution.

`ApplicationEventPublisher.publishEvent(...)` also does not guarantee that a transaction committed, a listener finished processing, or a broker received the message. Those guarantees require corresponding infrastructure and verification tests.

## 8. Verifying Publication Conditions and Payloads with `PublishedEvents`

An `@ApplicationModuleTest` verifies the **behavior of the `orders` module** without needing to load the real `inventory` implementation.

Example with Spring Framework 6.2+:

```java
// src/test/java/com/example/shop/orders/OrderEventContractTest.java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.verifyNoInteractions;

@ApplicationModuleTest
class OrderEventContractTest {

    @Autowired
    OrderSubmissionService orders;

    @MockitoBean
    InventoryAvailability inventory;

    @Test
    void publishesWellFormedEvent(PublishedEvents events) {
        given(inventory.hasStock("SKU-7", 2))
            .willReturn(true);

        String result = orders.submit(
            "ORD-1001", "SKU-7", 2, "VND", 125000);

        assertThat(result).isEqualTo("SUBMITTED:ORD-1001");

        assertThat(events.ofType(OrderSubmitted.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.eventId()).isNotBlank();
                assertThat(event.orderId())
                    .isEqualTo("ORD-1001");
                assertThat(event.sku())
                    .isEqualTo("SKU-7");
                assertThat(event.quantity()).isEqualTo(2);
                assertThat(event.currency()).isEqualTo("VND");
                assertThat(event.totalMinor())
                    .isEqualTo(125000);
                assertThat(event.occurredAt()).isNotNull();
            });
    }

    @Test
    void rejectsBadQuantityBeforeCheckingInventory(
            PublishedEvents events) {

        assertThatThrownBy(() ->
            orders.submit(
                "ORD-1002", "SKU-7", 0, "VND", 125000))
            .isInstanceOf(IllegalArgumentException.class);

        verifyNoInteractions(inventory);
        assertThat(events.ofType(OrderSubmitted.class))
            .isEmpty();
    }

    @Test
    void doesNotPublishWhenStockUnavailable(
            PublishedEvents events) {

        given(inventory.hasStock("SKU-X", 1))
            .willReturn(false);

        assertThatThrownBy(() ->
            orders.submit(
                "ORD-1003", "SKU-X", 1, "VND", 10000))
            .isInstanceOf(IllegalStateException.class);

        assertThat(events.ofType(OrderSubmitted.class))
            .isEmpty();
    }
}
```

**What this test establishes:**

1. `@ApplicationModuleTest` typically selects `STANDALONE` for the test class's module—here, `orders`.
2. `OrderSubmissionService` and `OrderPolicy` **run for real**.
3. `@MockitoBean InventoryAvailability` acts as a test double at the external module API.
4. `PublishedEvents` records matching events published during the test; assertions inspect payloads and negative cases.
5. This test does not check the `notifications` listener, Kafka topics, or JSON schemas.

`@MockitoBean` arrived in Spring Framework 6.2. On older Spring Boot stacks, use the compatible `@MockBean`; Boot's annotation was deprecated as of Boot 3.4. Also note that `PublishedEvents` APIs can vary across Spring Modulith versions; use the API matching your actual dependency version.

### Why Not Just Assert "An Event Exists"?

Asserting `events.ofType(OrderSubmitted.class)` is insufficient to protect the contract unless you check `orderId`, `currency`, `totalMinor`, publication conditions, and negative cases. A refactoring that accidentally converts `amount` to another unit might not turn a mere "event exists" test red.

## 9. Boundary Between Domain Events and External Payloads

You do not have to push every Java domain event straight onto Kafka. When an event has out-of-JVM consumers, a **boundary mapper** helps:

- Freeze the logical event name, schema version, and external field names.
- Prevent consumers from depending on implementation packages or Java-specific serialization.
- Hide internal-only metadata and avoid leaking JPA entities.
- Evolve external schemas independently of domain record refactors.
- Explicitly test JSON contracts.

### 9.1. V1 Payload

```java
// src/main/java/com/example/shop/orders/integration/OrderSubmittedV1.java
package com.example.shop.orders.integration;

public record OrderSubmittedV1(
    String orderId,
    String sku,
    int quantity,
    String currency,
    long totalMinor
) {
}
```

`OrderSubmittedV1` here is an **external contract DTO**, not an in-JVM domain event for listeners. The `orders.integration` package is internal to the `orders` module under the default model; out-of-JVM consumers do not import this Java class—they read the published JSON/schema.

### 9.2. Envelope Carrying Routing and Version Metadata

```java
// src/main/java/com/example/shop/orders/integration/EventEnvelope.java
package com.example.shop.orders.integration;

import java.time.Instant;

public record EventEnvelope<T>(
    String eventId,
    String type,
    int schemaVersion,
    String aggregateId,
    Instant occurredAt,
    T data
) {
}
```

The envelope is **a design decision of the example system**, not an API enforced by Spring Modulith. When using Avro/Protobuf or a schema registry, versions may be stored in schema metadata/headers differently.

### 9.3. Mapper Producing a Stable External Contract

```java
// src/main/java/com/example/shop/orders/integration/OrderEventMapper.java
package com.example.shop.orders.integration;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.stereotype.Component;

@Component
public class OrderEventMapper {

    public static final String TYPE =
        "shop.orders.order-submitted";

    public static final int VERSION = 1;

    public EventEnvelope<OrderSubmittedV1> toV1(
            OrderSubmitted domain) {

        var payload = new OrderSubmittedV1(
            domain.orderId(),
            domain.sku(),
            domain.quantity(),
            domain.currency(),
            domain.totalMinor());

        return new EventEnvelope<>(
            domain.eventId(),
            TYPE,
            VERSION,
            domain.orderId(),
            domain.occurredAt(),
            payload);
    }
}
```

**Core point:** the mapper reuses `eventId` and `occurredAt` from the domain event. If the **same event** is resent due to a retry, the ID must remain stable so consumers have a basis for deduplication. Do not call `UUID.randomUUID()` **on every serialization/retry**, as doing so turns the same logical event into multiple distinct IDs.

This mapper only creates a Java DTO; **it does not send messages**. Externalizing requires a Kafka/RabbitMQ adapter or Spring Modulith event externalization configured for your library version and setup.

## 10. Testing External Event Names, Versions, and JSON Schemas

A dedicated mapper test protects the external contract. In a Spring Boot app with properly configured Jackson, a plain JUnit test can verify the mapping:

```java
// src/test/java/com/example/shop/orders/integration/OrderEventMapperTest.java
package com.example.shop.orders.integration;

import com.example.shop.orders.OrderSubmitted;
import java.time.Instant;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class OrderEventMapperTest {

    private final OrderEventMapper mapper =
        new OrderEventMapper();

    @Test
    void mapsStableExternalIdentityAndPayload() {
        var domain = new OrderSubmitted(
            "evt-100",
            "ORD-1001",
            "SKU-7",
            2,
            "VND",
            125000,
            Instant.parse("2026-11-26T03:00:00Z"));

        var external = mapper.toV1(domain);

        assertThat(external.type())
            .isEqualTo("shop.orders.order-submitted");
        assertThat(external.schemaVersion())
            .isEqualTo(1);
        assertThat(external.eventId()).isEqualTo("evt-100");
        assertThat(external.aggregateId())
            .isEqualTo("ORD-1001");
        assertThat(external.occurredAt())
            .isEqualTo(domain.occurredAt());

        assertThat(external.data().orderId())
            .isEqualTo("ORD-1001");
        assertThat(external.data().currency())
            .isEqualTo("VND");
        assertThat(external.data().totalMinor())
            .isEqualTo(125000);
    }
}
```

The test above protects the **mapper-level contract**, not yet the exact JSON bytes on the wire. If JSON is emitted externally, add a serialization contract test using an `ObjectMapper` configured like production:

```java
// Illustrative snippet placed inside a Spring test with @Autowired ObjectMapper json
// and a constructed EventEnvelope<OrderSubmittedV1> external.
String encoded = json.writeValueAsString(external);
var tree = json.readTree(encoded);

assertThat(tree.path("type").asText())
    .isEqualTo("shop.orders.order-submitted");
assertThat(tree.path("schemaVersion").asInt())
    .isEqualTo(1);
assertThat(tree.path("data").path("totalMinor").asLong())
    .isEqualTo(125000L);
assertThat(tree.path("occurredAt").asText())
    .isEqualTo("2026-11-26T03:00:00Z");
```

This snippet requires importing `com.fasterxml.jackson.databind.ObjectMapper` and AssertJ, along with `@Autowired ObjectMapper json` or creating a mapper with the Java Time module registered properly. Do not instantiate a bare `new ObjectMapper()` and assume `Instant` serializes in the expected format without configuring Jackson Java Time.

### Golden JSON to Catch Regressions

Some teams maintain a **golden example** of external messages or JSON Schema/Avro schemas and verify that newly serialized output stays compatible. When comparing JSON objects, compare the **parsed structure** rather than raw string property order, unless the wire format itself guarantees key ordering.

Do not write snapshot tests that are too easy to update unconditionally. If required fields change, CI should force contract, version, and consumer impact reviews.

## 11. Building an Explicit Schema Contract

For JSON, V1 `data` can be described with JSON Schema. Example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "OrderSubmittedPayloadV1",
  "type": "object",
  "required": [
    "orderId",
    "sku",
    "quantity",
    "currency",
    "totalMinor"
  ],
  "properties": {
    "orderId": { "type": "string", "minLength": 1 },
    "sku": { "type": "string", "minLength": 1 },
    "quantity": { "type": "integer", "minimum": 1 },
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

This is a **sample schema for the example application**. `additionalProperties: true` allows extending fields for validators using this schema, yet Java consumers might still reject unknown fields depending on deserializer configuration. **A schema permitting extra fields does not mean every consumer is compatible.**

Beyond field schemas, document:

- Currency codes and monetary representation (minor units and rounding rules).
- Whether IDs are case-sensitive.
- UTC timestamps, second/milli/nano precision, clock requirements.
- Fields that may be `null`, absent, blank strings, or default values.
- Message size limits and character encoding.
- Rules distinguishing a new event from a retry/duplicate delivery.

When using Avro or Protobuf, compatibility rules differ from JSON Schema. Never copy the rule "adding an optional field is always safe" across serialization technologies without checking defaults, reader schemas, and registry compatibility modes.

## 12. Version: Which Changes Are Compatible vs. Contract-Breaking?

**Backward compatibility** and **forward compatibility** must be defined relative to producers and consumers:

- **New consumer reads old events:** important when replaying historical events or deploying consumers ahead of producers.
- **Old consumer reads new events:** important when producers deploy ahead of consumers.
- **Full compatibility:** both directions within the committed policy/format and version range.

There is no meaningful "still compatible" answer without knowing how readers handle unknown fields, defaults, enums, nulls, and versions.

### Compatibility Assessment Table for JSON Event V1

| Change | Risk Level | Conditions to Maintain Compatibility |
| --- | --- | --- |
| Add **optional** field `sourceChannel` | Usually low risk | Old consumers ignore unknown fields; new consumers handle absence/defaults |
| Add **required** field `customerTier` | Easily breaking | New consumers reading historical V1 events may lack the field |
| Remove required `sku` | Breaking | Existing consumers may fail to process |
| Rename `totalMinor` to `totalAmount` | Breaking | Old readers look for old field; requires mapping/version |
| Change `totalMinor` from integer to string | Breaking | JSON type changed |
| Change `totalMinor` unit without changing name/version | **Semantically breaking** | Parsers will not catch wrong monetary values |
| Add enum value `PARTIALLY_CONFIRMED` | Potentially breaking | Consumers may have exhaustive switches or validators accepting only old values |
| Change `occurredAt` format | Potentially breaking | Readers/serializers differ in format or timezone |
| Add field containing PII | Security risk | Requires privacy and retention review, not just schema checks |
| Reorder JSON properties | Usually non-breaking | Assuming readers parse JSON by key rather than raw string order |
| Change Kafka topic while keeping schema | Routing-breaking | Subscriptions/ACLs/consumers need migration |
| Change logical event name while keeping payload | Classification-breaking | Dispatchers may stop recognizing old types |

Treat **schema compatibility**, **semantic compatibility**, **routing compatibility**, and **operational compatibility** as separate layers. A valid JSON schema can still cause business errors if timestamp semantics change or events publish before commit.

### 12.1. Practical Versioning Rules

A straightforward policy:

- **V1 unchanged:** internal code edits keeping event name, shape, units, and semantics.
- **V1 adding an optional field:** only after verifying old consumers ignore unknown fields and new consumers accept older messages.
- **V2:** required changes, field renames/type changes, semantics, or routing changes that cannot preserve compatibility.
- **Deprecate V1:** dual-publish or translate via adapters during migration over an agreed support window.
- **Retire V1:** once consumers have migrated and historical replay/backfill needs are addressed.

Versions are a **change coordination tool**, not an auto-incrementing number bumped on every deploy or commit.

## 13. Adding a V2 Field: Do Not Rely Solely on Java Record Constructors

Suppose we need to add `channel` to identify order origin. A V2 external DTO might be:

```java
// New DTO, if V2 contract is approved.
package com.example.shop.orders.integration;

public record OrderSubmittedV2(
    String orderId,
    String sku,
    int quantity,
    String currency,
    long totalMinor,
    String channel
) {
}
```

V2 consumers must not naively assume all historical events contain `channel`. A policy might state:

- When reading V1: infer `channel = "UNKNOWN"` **if the business agrees to that meaning**.
- When reading V2: use the new `channel` and handle unknown/future values.
- Do not reinterpret old V1 data with a misleading default value.
- Keep V1 consumers operating during migration while producers still emit V1.

If moving from V1 to V2 is a **breaking change**, create separate V1/V2 mappers and keep name, version/route contracts consistent. Never silently alter the payload shape of V1 while consumers still depend on it.

```mermaid
flowchart LR
    D["Domain OrderSubmitted"] --> M1["Mapper V1"]
    D --> M2["Mapper V2"]
    M1 --> C1["Consumer V1"]
    M2 --> C2["Consumer V2"]
```

**Dual-publish strategy:** if the same domain event is published in two external schemas, explicitly document that these are **two representations of the same event**. You can keep the shared `eventId` across V1/V2 and use `eventId + type + schemaVersion` when distinguishing representations. Business action deduplication must still rely on proper business keys/idempotency semantics, not solely on version numbers.

## 14. Does Version Live in the Envelope, Header, or Topic Name?

There is no single right choice. A solid contract specifies where consumers read the version:

| Strategy | Pros | Cons |
| --- | --- | --- |
| `schemaVersion` in body/envelope | Easy to read in JSON; convenient for replay | Consumers must parse envelope; can duplicate headers |
| Version in message header | Kept out of domain data | Headers can be stripped across transport bridges/replays |
| Major version in topic/routing key | Easy for consumers to isolate breaking streams | Managing multiple topics/ACLs/retention; complex rollouts |
| Schema registry ID/version | Great for Avro/Protobuf and tooling | Coupled to serializer/registry and compatibility policies |
| Intentional combination | Supports both routing and validation | Must designate a source of truth and test against conflicts |

If both `shop.order-events.v1` and `schemaVersion: 2` appear together, **what should the consumer do?** The contract must define a rule: reject/dead-letter, warn, or accept via an approved mapping. Never leave consumers to guess silently.

In our example, we chose `type` + `schemaVersion` in the envelope as the source of truth for schema; topic is a separate transport configuration. Organizations may choose differently, provided it is documented and tested.

## 15. Spring Modulith Event Publication Differs from Kafka Delivery

An event passes through several steps:

```mermaid
flowchart TD
    A["orders submit"] --> B["ApplicationEventPublisher.publishEvent"]
    B --> C["Spring Modulith / Spring listeners"]
    B --> D["Externalization adapter if configured"]
    D --> E["Serialize DTO + envelope"]
    E --> F["Producer sends to broker"]
    F --> G["Broker stores/routes"]
    G --> H["Consumer deserializes V1/V2"]
    H --> I["Handle + idempotency"]
```

Each step has distinct failure modes:

- **Publication:** code fails to publish on success paths, or publishes before validation.
- **Mapping:** wrong logical name or schema version.
- **Serialization:** Instant formatting, integers, required fields, unknown fields.
- **Transport:** topics, serializers, ACLs, connections, broker acknowledgements.
- **Consumption:** deserializer rejects version, handler throws, async transaction issues.
- **Business side effects:** duplicate emails, wrong state updates, unsafe retries.

Spring Modulith offers event publication and event externalization features depending on library modules and configuration. They help manage publication and after-commit execution; **never assume adding a dependency gives end-to-end exactly-once delivery**. You must still decide on persistence backends, retries, transaction boundaries, and consumer idempotency.

`@ApplicationModuleTest` with `PublishedEvents` is valuable at the publication layer. The Kafka/RabbitMQ layer requires testing adapters, brokers, and consumers in an integration environment when protecting that contract.

## 16. Illustrative Kafka Adapter: Externalize Only After Commit

An organization might build a dedicated adapter using the V1 mapper. The example below illustrates an after-commit event **strategy** with Spring Kafka:

```java
// src/main/java/com/example/shop/orders/integration/KafkaOrderEventAdapter.java
package com.example.shop.orders.integration;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.context.annotation.Profile;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
@Profile("kafka-integration")
public class KafkaOrderEventAdapter {

    private final OrderEventMapper mapper;
    private final KafkaTemplate<
        String, EventEnvelope<OrderSubmittedV1>> kafka;

    public KafkaOrderEventAdapter(
            OrderEventMapper mapper,
            KafkaTemplate<
                String, EventEnvelope<OrderSubmittedV1>> kafka) {
        this.mapper = mapper;
        this.kafka = kafka;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT)
    public void afterOrderCommit(OrderSubmitted domain) {
        var external = mapper.toV1(domain);

        kafka.send(
            "shop.order-events.v1",
            domain.orderId(),
            external);
    }
}
```

**Mandatory assumptions:**

1. This is an **integration variant of the application** equipped with a Kafka producer and serializer for `EventEnvelope<OrderSubmittedV1>`; the example does not auto-create topics/brokers.
2. `@Profile("kafka-integration")` enables the adapter only when that profile is active.
3. `@TransactionalEventListener(AFTER_COMMIT)` runs only after a Spring-managed transaction commits. **The illustrative `OrderSubmissionService` in Section 7 had no transaction**, so running Section 7's code unchanged without adding a transaction may prevent this listener from running (no fallback execution by default). That is a design difference to address in integration tests.
4. `kafka.send(...)` can be **asynchronous**. The listener method returning does not mean the broker confirmed durable delivery. Production needs failure/retry monitoring and suitable persistent publication mechanisms.
5. "After commit" does not automatically turn database updates and Kafka sends into a single atomic transaction; evaluate outbox/event publication registries, recovery, and idempotency as required.

If your project uses Spring Modulith's built-in event externalization instead of a custom adapter, apply the APIs/configuration matching your library version. **Type/version/payload contracts must still be tested** even when externalization tooling handles routing.

## 17. Consumer Contracts: Accepting the Right Version and Handling Duplicates

A `notifications` consumer can receive the Java domain event inside the same JVM:

```java
// src/main/java/com/example/shop/notifications/internal/OrderSubmittedListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderSubmitted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderSubmittedListener {

    private final NotificationPort notificationPort;

    public OrderSubmittedListener(
            NotificationPort notificationPort) {
        this.notificationPort = notificationPort;
    }

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        notificationPort.sendOrderReceived(
            event.orderId(), event.sku());
    }
}
```

`NotificationPort` is an assumed interface owned by the `notifications` module. The snippet only illustrates the listener; running it requires defining the port and an appropriate adapter/test double. `@ApplicationModuleListener` carries Spring Modulith transaction/async semantics; tests must verify the listener bean is in context, transactions, and completion timing.

An `@ApplicationModuleTest` of the **`orders` module** in `STANDALONE` does not by default instantiate the `notifications` listener. To test the consumer, write tests in the consuming module or integration tests with the real listener, combined with `Scenario`/condition waiting with a bounded timeout.

### 17.1. Out-of-JVM Consumers Must Recognize Versions

A Kafka consumer receiving envelopes can dispatch by `type` and `schemaVersion`:

```java
// Java pseudocode illustrating dispatch strategy.
if (!"shop.orders.order-submitted".equals(type)) {
    return; // Only if the consumer contract permits ignoring other types.
}

switch (schemaVersion) {
    case 1 -> consumeV1(payload);
    case 2 -> consumeV2(payload);
    default -> rejectUnsupportedVersion(
        type, schemaVersion, payload);
}
```

`consumeV1`, `consumeV2`, and `rejectUnsupportedVersion` are hypothetical methods, not built-in Spring APIs. **Do not silently parse unknown versions as V1.** Depending on requirements, consumers may send messages to a dead-letter queue, raise alerts, park for later handling, or retry per an explicit policy.

A new version that a consumer cannot recognize can trigger infinite retries. Distinguish **transient failures** (broker/database timeouts) from **permanent schema failures** (unsupported version), designing retry/DLQ handling accordingly.

### 17.2. Idempotency in Event Processing

Events can be republished/stored/redelivered due to retries, network partitions, or consumer restarts. If a handler sends emails or updates state, redelivery can trigger duplicate effects.

A common strategy:

- Use `eventId` to identify logical events already processed.
- Persist processing markers in durable storage.
- Combine unique keys and transactions when updating internal data.
- For side effects outside transactions such as email, design idempotency or deduplication in the adapter.
- Distinguish **event ID** from **business idempotency keys** like `orderId`; both may be required.

Do not simply write:

```java
if (!processed.contains(eventId)) {
    sendEmail();
    processed.add(eventId);
}
```

against an in-memory `Set` and claim safety across multiple processes, crashes, and concurrency. Test duplicate delivery, failures before/after side effects, and race conditions against realistic system mechanics.

## 18. Consumer Testing: What Must Be Verified?

Consumer tests should not merely assert "was called once" under ideal conditions. For versioned event contracts, verify at least:

| Scenario | Key Assertion |
| --- | --- |
| Valid V1 received | Deserializes properly; handler produces expected effect |
| Historical V1 received after V2 code deploy | New consumer still reads it or applies explicit migration |
| V2 received by older consumer | Optional fields ignored per policy, or rejected via intentional route/version |
| Missing required field | Validation fails clearly; no invalid side effects occur |
| Monetary field has wrong unit/negative value | Consumer enforces rules; never records bogus amount |
| Unknown event name | Never invokes wrong handler |
| Unsupported schemaVersion | Routed to DLQ/alert per policy; no infinite retry |
| Duplicate `eventId` | Does not duplicate business side effects |
| Different events sharing `orderId` | Processed per defined business idempotency and ordering |
| Unexpected timestamp | Parses timezone/precision or rejects intentionally |
| Handler fails after partial DB commit | Recovery/retry leaves state consistent |

These scenarios need **concrete assertions** on persisted state, outgoing ports, classified messages, or DLQs. Never wait a fixed `Thread.sleep(...)` and declare asynchronous processing finished.

## 19. Version Evolution and Phased Rollout

When a breaking change genuinely requires V2, plan the rollout:

```mermaid
flowchart TD
    A["V1 in production"] --> B["Define V2 schema + semantics"]
    B --> C["Write V1/V2 compatibility tests"]
    C --> D["Deploy consumers supporting V1+V2"]
    D --> E["Producer emits V2 or intentionally dual-publishes"]
    E --> F["Monitor errors, DLQ, unknown versions"]
    F --> G["Retire V1 once consumers and replay obligations finish"]
```

The steps above represent **one recommended strategy**, not the only sequence. With independently deployed consumers, it is usually preferable to let consumers read the new format before producers emit it. However, if topics, ACLs, retention, or schema registries need migration, the plan must include that infrastructure.

### 19.1. When Dual-Publishing V1 and V2

Keep in mind:

- Two representations of the same event may arrive at consumers in different orders.
- If a consumer subscribes to both, it may observe duplicate business facts.
- Event IDs should be stable enough for tracing; business action deduplication may need `orderId` or another business key.
- Correlation/causation metadata may be needed to debug linked flows.
- Never stop publishing V1 while any consumer or replay job still requires V1.
- Check historical event retention windows before dropping support for old versions.

**Versioning is not just adding fields to a Java record**; it is a deployment and coordination workflow between owners and consumers.

## 20. Event Contracts and Architectural Boundaries

A public event type belongs to the source module; consumers using that type create a **consumer-to-producer** dependency in the Java model.

Example:

```text
notifications.OrderSubmittedListener
  -> imports orders.OrderSubmitted
  -> dependency notifications -> orders
```

There is no `orders → notifications` dependency merely because `orders` publishes the event.

If a project wants to constrain dependencies, it can declare:

```java
// src/main/java/com/example/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.example.shop.notifications;
```

This is an example under the default module model; if `notifications` needs other modules as well, the list must reflect all valid approved dependencies rather than copying verbatim.

An architecture test:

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

`ShopApplication` is the `@SpringBootApplication` class in package `com.example.shop` of the example project.

`verify()` can detect a consumer importing a type in `orders.internal`, dependency cycles, or dependencies outside `allowedDependencies` per module configuration. However, the check **cannot automatically tell** whether the JSON event type changed from `shop.orders.order-submitted` to another string, or whether an out-of-JVM Python consumer can still read V1. That is why **event contract tests** are needed alongside architecture tests.

### 20.1. Place Events in Base Package or Named Interface?

If `orders` exposes multiple events, they can live in `orders.events` exposed via `@NamedInterface("events")`:

```java
// src/main/java/com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Then the public event type sits at `orders.events.OrderSubmitted`, and consumers can restrict dependencies to `orders::events`. However, **that is a different organizational option** than Section 6 where the event sits directly in `orders`. Do not move classes in the sample without updating corresponding imports and metadata.

If a codebase already has consumers importing `orders.OrderSubmitted`, moving to `orders.events.OrderSubmitted` is a compile-time API change requiring migration; the external logical name can remain stable if the mapper contract stays intact.

## 21. Transactions and Event Publication Registry: What Versions Do Not Solve

The right version does not guarantee an event reaches consumers. You need contracts for **transactions and reliability**:

| Question | Risk If Ignored |
| --- | --- |
| Does the event publish before or after database commit? | Consumers see uncommitted orders or events for rolled-back data |
| Is the publication persisted if the JVM crashes? | Events are lost between commit and send |
| Can the handler execute more than once? | Duplicate side effects |
| Do retries reuse the original `eventId`? | Deduplication fails |
| Are broker acknowledgements observed? | Producer assumes success when `send` merely enqueued locally |
| Does the consumer commit offsets before or after its business transaction? | Messages can be lost or processed twice |
| How are historical events reprocessed under old schemas? | New consumers cannot read archived events |
| Where do permanent version errors go? | Infinite retries or silent drops |

Spring Modulith provides mechanisms supporting event publication and integration depending on library modules, yet real behavior still depends on the event publication backend, transaction manager, adapters, and configuration. An `@ApplicationModuleTest` with `PublishedEvents` **does not prove** the registry committed or Kafka received the message.

If the contract states "the order is saved and the event is reliably published," you need a **real integration test** with repositories/transactions, the event publication backend if used, and assertions on publication state across failure/recovery scenarios.

## 22. Testing Database and Events in the Same Flow

A production flow might look like:

```mermaid
sequenceDiagram
    participant API as Orders API
    participant DB as Orders database
    participant PUB as Event publication
    participant MSG as Broker
    participant C as Consumer
    API->>DB: Save order
    API->>PUB: Publish domain event
    DB-->>API: Commit succeeds
    PUB->>MSG: Externalize after commit (if configured)
    MSG-->>C: Deliver OrderSubmitted V1
    C->>C: Validate type/version, dedup, and handle
```

This is a **target design flow**, not guaranteed atomic across every arrow by default. To write a trustworthy integration test:

1. Use a test database (e.g., PostgreSQL Testcontainers) with proper schemas/migrations.
2. Keep the real `orders` repository when testing transactions/persistence.
3. Define `@Transactional` on the service or transaction boundary matching the use case.
4. Configure listeners/externalization to run after commit per chosen semantics.
5. Observe publications/outgoing messages through a test adapter/broker.
6. Verify event name, schema version, business payload, and event ID.
7. Verify rollbacks: do not externalize events for rolled-back data if that is the contract.
8. Verify retries/duplicates with idempotency mechanisms.

Putting `@Transactional` on a **test method** rolls back the test transaction at method exit, preventing `AFTER_COMMIT` listeners from running as expected. When observing after-commit behavior, design tests with **real commits** (e.g., via `TestTransaction` or separate transactions as appropriate) and explicit cleanup. Never use `Thread.sleep(...)` as a substitute for controlling transaction completion.

## 23. What Out-of-JVM Contract Tests Must Verify

For Kafka/RabbitMQ/HTTP webhooks, an integration test can verify:

- Topic/exchange/routing key or HTTP endpoint matches configuration.
- Key/partitioning strategy uses `aggregateId` if per-order ordering must be preserved.
- Serializers emit valid JSON/Avro/Protobuf envelopes.
- `type` and `schemaVersion` are accurate and decoupled from Java class names.
- Payload field names, required/nullable/default rules, integer precision, and timestamps.
- Event ID remains identical when retrying the same event.
- Consumers deserialize and handle both historical V1 and new V2 messages properly.
- Unsupported version errors are classified and routed to dead-letter/recovery per policy.
- Consumers can re-run without duplicating side effects.
- Security: no sensitive fields emitted; topic permissions and retention match requirements.

### Do Not Mismatch Test Scope

- **Mapper unit test:** protects name/schema/payload mapping without needing a broker.
- **Module test:** protects event publication conditions and domain payloads via `PublishedEvents`.
- **Producer integration:** protects serialization/routing/acks/retries against a test broker.
- **Consumer integration:** protects schema versions and side effects with real data/ports or external stubs.
- **Selected end-to-end:** protects cross-module collaboration in a few high-value scenarios.
- **Architecture test:** protects module ownership, API/internal boundaries, and allowed dependencies.

A test verifying only that a `KafkaTemplate` bean exists does not prove events reach the broker. A test mocking the repository does not prove transactions and the event publication registry work.

## 24. Diagnostic Table for Event Name/Payload/Version Failures

| Symptom | Likely Error Source | Investigation Path |
| --- | --- | --- |
| `PublishedEvents` records no event | Service did not publish, different branch taken, test called wrong use case | Check business rules, event publisher, positive/negative assertions |
| `PublishedEvents` has event but Kafka has no message | Adapter disabled, transaction uncommitted, producer error | Profiles, listener beans, after-commit semantics, broker config |
| Consumer silently ignores message | Wrong logical `type` or routing rule | Compare contract name/type and topic |
| Deserialization fails on missing field | Producer removed/renamed required field | Compare V1/V2 schemas, default/required rules |
| Deserialization fails on unknown field | Consumer reader configured too strictly | Compatibility policy and deserializer configuration |
| Monetary amount wrong yet JSON parses | Unit/semantics of `totalMinor` changed | Semantic contract, negative tests, and versioning |
| New consumer cannot read V1 archive | Missing V1 reader/migration | Replay contract and historical fixtures |
| Old consumer cannot read V2 | Breaking change emitted before consumer deploy | Rollout order or dual-publish |
| Email sent twice | Duplicate delivery or duplicate command | Event/business idempotency and state transactions |
| Timestamp shifted | Mismatched timezone/precision/serialization | UTC ISO-8601, Java Time codec |
| Messages loop endlessly in DLQ | Unsupported version or permanent error | Reject vs. retry policy, alerts |
| Architecture `verify()` fails due to listener importing internal | Event type placed inside `orders.internal` | Expose properly in API/base package/named interface |
| Module test lacks `InventoryAvailability` bean | `STANDALONE` scope | Mock/fake API or run dedicated integration test |
| Event publication registry JPA error | DB transaction/schema backend | Migrations, datasource, transactions, fixtures |

Errors must be fixed at the **right layer**. For example, adding `@MockitoBean` does not fix a wrong schema version on the broker; raising `BootstrapMode` does not fix a renamed logical event name.

## 25. How Do CI Quality Gates Protect Contracts?

An effective verification pipeline can include:

| Gate | Tests | Protected Contract |
| --- | --- | --- |
| **Architecture** | `ApplicationModules.of(ShopApplication.class).verify()` | Module ownership, public/internal boundaries, dependency direction |
| **Module behavior** | `@ApplicationModuleTest` + `PublishedEvents` | Publication conditions, domain payloads, negative cases |
| **Mapper/schema** | JUnit mapper + JSON schema/serialization tests | Logical event name, fields, types, version |
| **Compatibility** | Consumer reading sample V1/V2, schema registry checks | Backward/forward compatibility per policy |
| **Persistence/transaction** | PostgreSQL/JPA/registry integration | Commits/rollbacks and publication persistence |
| **Broker adapter** | Kafka/RabbitMQ Testcontainers or test broker | Routing, serializers, producers/consumers, retries |
| **Consumer** | Listener/handler integration + idempotency | Proper handling, no duplicate side effects |
| **Selected E2E** | High-value cross-module scenarios | Full path with real integration |

Pay attention to **ordering and scope**:

1. Architecture and module behavior tests run fast on every pull request.
2. Mapper/schema compatibility tests should be mandatory gates whenever event DTOs/mappings change.
3. Broker/database integration tests run in pipelines matched to their cost; critical contracts must gate releases.
4. V1/V2 changes must be reviewed as **API changes**, not merely editing a record.
5. Store historical message fixtures in controlled locations and verify new consumers read them before producers roll out.
6. When CI fails, report clearly whether the failure belongs to architecture, domain events, schemas, transactions, or brokers.

Do not bump a version to cover up an accidental mapper field rename; make an explicit contract decision and update consumer tests accordingly.

## 26. Review Checklist Before Modifying an Event

- [ ] **Owner module** and where the event type is exposed are identified.
- [ ] **Java class name**, **logical event name**, **schema name/version**, and **topic/routing key** are distinguished.
- [ ] A contract card exists covering publication conditions, payload, units, timestamps, IDs, and consumers.
- [ ] No JPA entities, internal implementations, or sensitive data are exposed.
- [ ] The change is classified: compatible additive or breaking.
- [ ] Can old consumers read the new event? Can new consumers read historical events?
- [ ] If changing versions, V1/V2 mappers/schemas and a rollout strategy exist.
- [ ] A single source of truth for version is agreed upon when body/header/topic coexist.
- [ ] Event ID remains unchanged on retries of the same event; business idempotency is evaluated separately.
- [ ] `PublishedEvents` tests verify **payloads and negative conditions**, not just "event exists."
- [ ] Mapper/serialization tests lock logical event names, versions, schemas, and fields.
- [ ] Listener/consumer tests verify success, duplicates, unknown versions, and failure recovery.
- [ ] Integration tests verify transactions/commits and brokers when required.
- [ ] `ApplicationModules.verify()` runs independently in CI to protect ownership and API boundaries.
- [ ] Integration parts are not mocked away when the goal is testing real delivery.
- [ ] External routes are not changed and V1 is not retired while consumers/replays still need it.

## 27. Practice Exercise: Migrating Event V1 to V2

**Context:** the `orders` producer currently emits:

```json
{
  "eventId": "evt-42",
  "type": "shop.orders.order-submitted",
  "schemaVersion": 1,
  "aggregateId": "ORD-42",
  "occurredAt": "2026-11-26T03:00:00Z",
  "data": {
    "orderId": "ORD-42",
    "sku": "SKU-7",
    "quantity": 2,
    "currency": "VND",
    "totalMinor": 125000
  }
}
```

The product team wants to add `salesChannel` with values `WEB` or `STORE`, and rename `totalMinor` to `total`.

### Analysis Before Editing

**Adding `salesChannel`:** can be an additive change if optional/defaulted and both producers and consumers are compatible; verify old readers ignore unknown fields and new readers accept historical messages missing the field.

**Renaming `totalMinor` to `total`:** must not be treated as a "harmless" rename. Determine whether `total` remains in minor units or becomes a decimal; V1 consumers definitely look for `totalMinor`. Typically this is a breaking change requiring migration or retaining the legacy field during a compatibility window.

**A safe plan:**

1. Keep V1 unchanged while preparing V2.
2. Publish V2 with clear contracts for `total` and `salesChannel`.
3. Write golden JSON tests for V1 and V2, plus tests for new consumers reading V1.
4. Deploy consumers capable of handling both versions.
5. Roll over the producer per the agreed routing/dual-publish strategy.
6. Verify the same business event is not double-processed under dual-publish.
7. Monitor DLQ/unknown versions and complete migration before retiring V1.

### Exercises for Learners

Write additional tests verifying:

- `OrderSubmissionService` does not publish an event when quantity is invalid.
- `OrderEventMapper` always emits logical name `shop.orders.order-submitted` and version `1` for V1.
- Mapping the same domain `OrderSubmitted` twice preserves `eventId`.
- V2 consumer reads a V1 message missing `salesChannel` using the defined default.
- V1 consumer encountering a V2 message follows policy (reject/dedicated topic/compatibility) instead of silently miscalculating money.
- Duplicate messages do not trigger duplicate notification side effects.

## 28. Self-Check Questions

1. Must Java event class name, logical event name, and Kafka topic be identical?
2. Why does renaming the Java class `OrderSubmitted` have a different impact from changing `type` in the external envelope?
3. Is `schemaVersion` an application release number or the external contract's version?
4. Can `eventId` and `orderId` substitute for each other in every deduplication scenario?
5. Why is changing `totalMinor`'s unit while keeping the JSON number type a breaking change?
6. Is adding an optional field always safe for every JSON consumer?
7. Why does `additionalProperties: true` in JSON Schema not guarantee an older Java consumer can read new fields?
8. What does `PublishedEvents` prove, and what does it not prove about a Kafka broker?
9. Does `@TransactionalEventListener(AFTER_COMMIT)` run when no transaction exists and `fallbackExecution` stays default?
10. Why might an after-commit listener not run in a test annotated with `@Transactional` that rolls back at method end?
11. When resending an event to a consumer, should the mapper generate a new event ID on every serialization?
12. If the `notifications` module imports `orders.internal.OrderSubmitted`, which check should catch it?
13. Why can `ApplicationModules.verify()` not prove a Python consumer is compatible with schema V1?
14. What should a consumer do upon encountering an unknown version instead of parsing it as V1?
15. If a producer dual-publishes V1 and V2, what risk threatens business side effects?
16. Why can publishing an event before database commit break contracts?
17. How do you verify messages do not leak JPA entities or sensitive data?
18. When are PostgreSQL/Testcontainers tests needed versus module tests with mocks?
19. Why can changing only the topic without changing the payload still be breaking?
20. What minimum test groups should a CI quality gate have to protect event name/payload/version?

**Suggested answers:** (1) no; (2) Java classes affect compile-time consumers while external `type` affects routing/dispatch; (3) contract/schema version per policy; (4) no, event identity differs from aggregate/business identity; (5) parsers do not catch monetary semantic errors; (6) no, depends on reader/default configuration; (7) a JSON Schema validator and a Jackson consumer are two different mechanisms; (8) proves publication and domain payload, does not guarantee broker delivery; (9) not by default; (10) there is no commit to trigger the phase; (11) no, the same event keeps a stable ID; (12) `ApplicationModules.verify()`; (13) Java architecture differs from out-of-JVM serialization compatibility; (14) reject/route to DLQ/alert per policy; (15) double-processing the same business fact; (16) consumers can see uncommitted or rolled-back data; (17) contract reviews, mapper tests, and serialization tests; (18) use a database when verifying real persistence/commits; (19) consumer subscriptions/ACLs/routing break; (20) architecture, module/`PublishedEvents`, mapper/schema compatibility, and risk-based producer/consumer integration.

## 29. Summary: Three Invariants to Lock in CI

**Event name:** agree on **logical name**, owner, route, and consumer recognition; never let Java refactorings accidentally rename out-of-JVM events.

**Payload:** specify fields, types, required/optional status, units, timestamps, sensitive data rules, and publication conditions; test both success branches and suppressed branches.

**Version:** maintain compatibility policies, migrations, replay support, and old/new consumer coverage; do not merely increment a number after editing a schema.

**Remember:** in Spring Modulith, `ApplicationModules.verify()` protects **module boundaries and event API ownership**, `@ApplicationModuleTest` with `PublishedEvents` protects **publication conditions and domain payloads**, and mapper/schema/consumer/database/messaging tests protect **logical names, external payloads, versions, and delivery**. Only by combining these layers of evidence in the CI quality gate are event contracts truly protected across code changes and independent deployments.
