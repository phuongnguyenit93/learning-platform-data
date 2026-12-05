# Mapping internal events to integration events

In a Spring Modulith application, business events **inside a module** are usually designed for components within the same application to understand and process. When an event is sent to a message broker for another system to consume, that data becomes an **integration contract** with its own lifecycle, security requirements, and compatibility rules. Therefore, you should not assume you can serialize a domain event as-is and publish it externally.

**Mapping internal events to integration events** is the step of converting a representation serving the business domain into one intentionally designed for out-of-application consumers. This step may include **selecting fields, renaming, converting currency units, normalizing timestamps, attaching versions/identifiers, and stripping sensitive information**.

This lesson belongs to the **Externalization** chapter of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module aims at verifying architectural boundaries with `ApplicationModules` and dependency rules, testing with `@ApplicationModuleTest`, events, databases, and integrations, and placing quality gates in CI to prevent invalid dependencies and regressions. Here, we focus on the **event transformation boundary**, API design, and tests for mapping; selecting an event to send to a broker is only part of the workflow.

## 1. Where do internal domain events and integration events differ?

Suppose upon successful payment, the `orders` module publishes a domain event containing the amount, customer, and risk check status:

```text
OrderPaidInternal
  eventId
  orderId
  amount: BigDecimal
  currency: Currency
  occurredAt: Instant
  customerEmail
  internalRiskFlag
```

External analytics only needs:

```text
OrderPaidV1
  eventId
  orderId
  amountMinorUnits: long
  currency: String
  occurredAt: Instant
```

There is no business reason forcing analytics to know the email or internal risk control flag. Using the domain event directly **widens the public data surface** and couples consumers to an internal detail of the `orders` module.

| Aspect | Internal domain event | Integration event |
| --- | --- | --- |
| Target audience | Domain logic and listeners inside the application | Out-of-process consumers or a published integration contract |
| Owner | Business module publishing the event | Business module, coordinated with external contract policy |
| Payload | May fit internal language/model | Minimal, safe, stable, with serialization conventions |
| Changes | Driven by refactoring and internal logic | Driven by compatibility rules, versioning, and deprecation |
| Currency/time units | May use Java `BigDecimal`, `Currency`, `Instant` | Requires agreed cross-language representation |
| Testing responsibility | Right business timing, event is published | Mapping, schema, routing, broker, consumer contract |

**Not every system needs two separate event classes.** If an internal event is already a stable public contract from the start, it can be reused. However, when internal and external requirements differ in data, semantics, or rate of change, separating a mapping layer usually keeps boundaries cleaner.

## 2. "Mapping" does not mean "externalization"

These are two related processes with distinct responsibilities:

1. **Mapping:** produces `OrderPaidV1` (or an equivalent wire DTO) from `OrderPaidInternal`, controlling **data and meaning**.
2. **Externalization:** decides which events/payloads are selected, routes, serializes, and sends them to an out-of-JVM transport via a suitable adapter.

```mermaid
flowchart LR
    D["orders domain<br/>OrderPaidInternal"] --> M["Mapper<br/>filter & normalize"]
    M --> I["OrderPaidV1<br/>integration contract"]
    I --> X["Spring Modulith<br/>externalization"]
    X --> B["Broker<br/>orders.paid.v1"]
    B --> C["Out-of-JVM consumer"]
```

A passing mapper unit test **does not prove** the message reached the broker. Conversely, a message acknowledged by the broker **does not prove** the mapping dropped sensitive fields properly, preserved monetary precision, or matches the consumer's schema.

The flow in the diagram is a conceptual model. **Whether mapping runs before or inside the externalization adapter** depends on the implementation approach. We will examine both approaches in later sections and must never assume they share identical transactional guarantees.

## 3. Setting module boundaries for the example

Example structure:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPaidV1.java                 # externalizable contract
│   ├── package-info.java
│   └── internal
│       ├── OrderPaidInternal.java      # event used only inside orders
│       ├── OrderPaidMapper.java        # mapping owned by orders
│       ├── PaymentCaptureService.java  # business service publishing events
│       └── PaymentLedger.java          # internal state persistence
└── reporting
    └── internal
        └── OrderPaidListener.java      # JVM listener if any
```

Under Spring Modulith's default detection, `orders` and `reporting` are application modules. Types inside `orders.internal` cannot be arbitrarily accessed by other modules as API; `orders.OrderPaidV1` in the root package is part of the closed module's default API.

**Ownership rule:** `orders` knows how to convert its own payment state into the `OrderPaidV1` contract. The `reporting` module, Kafka adapter, and analytics consumer **must not read internal entities of `orders`** to construct the payload.

## 4. Defining the internal domain event

We use a Java record to represent the event that occurred:

```java
// com/example/shop/orders/internal/OrderPaidInternal.java
package com.example.shop.orders.internal;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.UUID;

record OrderPaidInternal(
        UUID eventId,
        UUID orderId,
        BigDecimal amount,
        Currency currency,
        Instant occurredAt,
        String customerEmail,
        String internalRiskFlag
) {}
```

This record is **package-private** so only classes inside `orders.internal` use it directly in the example. `customerEmail` and `internalRiskFlag` are internal details that do not belong on the broker.

`eventId` identifies **a single occurrence of the business event**. If retries are needed to externalize **the same event**, keep this ID unchanged—do not generate a new UUID on each resend. If the entire payment command is retried due to an HTTP request retry, the business layer needs an appropriate idempotency key/persisted event identity to avoid creating **two distinct business events** for the same payment.

Do not use `OrderPaidInternal` to describe an "attempt payment" command: the `Paid` suffix must denote payment state actually recorded under the module's definition. If the business process is awaiting capture or settlement, name it accordingly.

## 5. Defining the public integration event

So out-of-JVM analytics receives data with a stable contract, define another record:

```java
// com/example/shop/orders/OrderPaidV1.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.modulith.events.Externalized;

@Externalized("orders.paid.v1")
public record OrderPaidV1(
        UUID eventId,
        UUID orderId,
        long amountMinorUnits,
        String currency,
        Instant occurredAt
) {}
```

`@Externalized("orders.paid.v1")` expresses the intent to **allow this event type to be externalized** through the configured adapter. The destination string is interpreted by transport/version: a Kafka topic, AMQP exchange/routing, or JMS destination do not share identical semantics.

**The record does not send itself to the broker.** There must be code publishing the Spring event, an externalization mechanism selecting it, a transport adapter, connection, destination, and proper serialization.

Why choose these fields?

| Integration field | Domain source | Rule |
| --- | --- | --- |
| `eventId` | `OrderPaidInternal.eventId` | Preserved, used for correlation/deduplication |
| `orderId` | `OrderPaidInternal.orderId` | Keeps business identifier, does not send full entity |
| `amountMinorUnits` | `amount: BigDecimal` | Converted to smallest unit per currency, no silent rounding |
| `currency` | `java.util.Currency` | Converted to ISO currency code, e.g., `USD` |
| `occurredAt` | `Instant` | Keeps business event timestamp, not replaced with broker publish time |
| Email and risk flag | Present in domain event | **Excluded from integration event** |

An integration event should be small and easy to consume from multiple languages, but do not trade away accuracy just for fewer fields: if processing requires a refund/settlement ID, evaluate and publish a well-defined field.

## 6. Writing a pure mapper: one place to govern conversion

The mapper only needs to accept the domain event and return the integration event. It does not need a database, Spring context, message broker, or HTTP client.

```java
// com/example/shop/orders/internal/OrderPaidMapper.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPaidV1;
import java.math.BigDecimal;
import java.util.Currency;
import java.util.Objects;

final class OrderPaidMapper {

    OrderPaidV1 toIntegration(OrderPaidInternal source) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(source.eventId(), "eventId");
        Objects.requireNonNull(source.orderId(), "orderId");
        Objects.requireNonNull(source.occurredAt(), "occurredAt");

        BigDecimal amount = Objects.requireNonNull(
                source.amount(), "amount");
        Currency currency = Objects.requireNonNull(
                source.currency(), "currency");

        if (amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Paid amount must be positive");
        }

        int digits = currency.getDefaultFractionDigits();
        if (digits < 0) {
            throw new IllegalArgumentException(
                    "Currency has no defined minor unit");
        }

        // EXACT conversion: e.g., USD 12.34 -> 1234.
        // Do not round an unrepresentable value.
        long minorUnits = amount.movePointRight(digits)
                .longValueExact();

        return new OrderPaidV1(
                source.eventId(),
                source.orderId(),
                minorUnits,
                currency.getCurrencyCode(),
                source.occurredAt()
        );
    }
}
```

In this example:

- `USD 12.34` with two decimal digits → `1234` minor units.
- `VND 150000` with zero default fraction digits → `150000`.
- `USD 12.345` **is not silently rounded** to `1235`; `longValueExact()` fails because it cannot be represented exactly in the chosen minor unit.
- Amounts exceeding `long` range also fail instead of overflowing silently.

These rules are **illustrative**; you must confirm allowed currencies, handling of negative/zero amounts (refunds may need a separate event), and the product's actual decimal policy. `Currency.getDefaultFractionDigits()` is not an absolute source of truth for all asset classes or payment conventions; verify financial contracts with the domain team.

### Do not feed sensitive data into serialization logic

The mapper **never calls** `source.customerEmail()` or `source.internalRiskFlag()`. Even better, the `OrderPaidV1` record **does not declare** those two fields, preventing serializers from accidentally exporting them into JSON via getters/record components.

This alone does not prove the entire system is safe: logs, headers, message keys, custom serializers, or other metadata can still leak data. Therefore, payload tests and access reviews are also needed.

## 7. Mapping mistakes: changing types while also changing meaning

A mapper does not merely move field names; it must preserve the **semantic contract**.

| Mistake | Consequence | Control |
| --- | --- | --- |
| Converting `BigDecimal` to `double` then multiplying by 100 | Binary precision loss, wrong rounding | Use exact decimal arithmetic and boundary tests |
| Using `Instant.now()` inside mapper | Replaces business timestamp with publish/retry time | Preserve `source.occurredAt()` |
| Generating `UUID.randomUUID()` for integration event on every map | Retries look like brand-new events | Preserve `source.eventId()` |
| Copying entire domain object into DTO | Leaks internal fields, couples schemas | Use an explicit field allowlist |
| Conflating `authorized` with `captured` | Consumers misinterpret payment status | Separate event names/types, document timing |
| Converting null to `"null"` string | Consumers struggle to detect missing data | Validate required fields, test error cases |
| Changing event version while reusing same schema route unchecked | Old consumers fail to deserialize | Versioning and contract tests |

If a field exists solely to support implementation, do not put it into the integration contract "just in case a consumer needs it later." Every public field raises long-term change cost.

## 8. Approach A — explicit mapping then publishing the integration event

An easy-to-follow implementation is to **transform inside the business-owning module**, then publish both the internal domain event and the public integration event:

```java
// com/example/shop/orders/internal/PaymentCaptureService.java
package com.example.shop.orders.internal;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.Currency;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PaymentCaptureService {

    private final PaymentLedger ledger;
    private final ApplicationEventPublisher events;
    private final OrderPaidMapper mapper = new OrderPaidMapper();
    private final Clock clock = Clock.systemUTC();

    PaymentCaptureService(
            PaymentLedger ledger,
            ApplicationEventPublisher events) {
        this.ledger = ledger;
        this.events = events;
    }

    @Transactional
    UUID capture(
            UUID orderId,
            BigDecimal amount,
            Currency currency,
            String customerEmail) {

        // In practice: validate payment state, idempotency,
        // consistency, and persist durable events/identifiers.
        ledger.recordPaid(orderId, amount, currency);

        var internal = new OrderPaidInternal(
                UUID.randomUUID(),
                orderId,
                amount,
                currency,
                Instant.now(clock),
                customerEmail,
                "internal-only"
        );

        events.publishEvent(internal); // internal orders listeners
        events.publishEvent(mapper.toIntegration(internal)); // outbound

        return internal.eventId();
    }
}
```

To make the missing dependency in the example explicit, `PaymentLedger` can be an internal interface:

```java
// com/example/shop/orders/internal/PaymentLedger.java
package com.example.shop.orders.internal;

import java.math.BigDecimal;
import java.util.Currency;
import java.util.UUID;

interface PaymentLedger {
    void recordPaid(UUID orderId, BigDecimal amount, Currency currency);
}
```

A real project must provide a bean implementing `PaymentLedger` with an appropriate repository/adapter and transaction control. The snippet above illustrates **the mapping/publish point**, not a production-grade payment workflow capable of handling concurrency, duplicate HTTP requests, and reconciliation.

### Why publishing two events does not necessarily mean two business operations?

In this approach, the two events express **the same business fact through two different contracts**. They share `eventId`, `orderId`, and `occurredAt`, yet are not used interchangeably:

- `OrderPaidInternal` is exclusively for internal listeners within `orders`; it has no `@Externalized`.
- `OrderPaidV1` is the public contract annotated with `@Externalized`.

**Do not simultaneously enable a broad selector that also externalizes `OrderPaidInternal`**, as that both leaks data and can emit two messages for one business event. Keep a single clear selection source, verified with positive/negative tests.

### Transaction warning

Both `publishEvent(...)` calls in the example occur inside a `@Transactional` method, yet code order **does not by itself guarantee Kafka only receives the message after the database commits**. Externalization, transaction-aware handling, and Event Publication Registry must be configured when durability is required.

If business logic rolls back, a "paid" integration event must not be successfully published contrary to database state. This must be **tested**, not proven merely by placing `@Transactional` on the service.

## 9. Approach B — mapping in externalization configuration

Another direction is to **publish the domain event once** and let the externalization layer:

1. Select which internal events are exported.
2. Transform that event into the integration payload.
3. Route the payload to the destination.

Spring Modulith versions support programmatic externalization configuration, for instance via APIs around `EventExternalizationConfiguration`. Type selection, mapping, and routing capabilities must be **checked against the exact API of the version in use**.

Conceptual model in pseudocode, **not copy-pasteable Java API**:

```text
externalization policy:
    select event type == OrderPaidInternal
    mapping: OrderPaidMapper.toIntegration(event)
    destination: "orders.paid.v1"
    transport: configured Kafka/AMQP/JMS adapter

producer:
    persist payment
    publish OrderPaidInternal ONCE
```

Advantage: the domain service does not need to know about `OrderPaidV1` if the mapping policy lives in the integration layer. However, **where mapping happens affects transactions and publication persistence**:

- Does the registry store **the source event**, **the mapped payload**, or something else? Depends on configuration/version; must be verified.
- If the source event contains email/risk flags, it might enter publication storage/logs before mapping. Security risks do not reside solely at the broker.
- Does the mapper run before or after commit, and how are mapper errors handled? Do not infer from conceptual diagrams.
- Mapping configuration may not emit a second `OrderPaidV1` event onto the internal Spring event bus; do not write `PublishedEvents` tests expecting the new event if the actual setup only transforms the payload right before externalization.

Therefore, **Approach A and Approach B are alternative strategies**, not two steps to turn on simultaneously by default. For strict isolation of sensitive payloads, Approach A (publishing a safe integration event right inside the transaction) is often easier to observe. For systems prioritizing keeping domain types adapter-independent, Approach B can be convenient once mapping/persistence behavior is verified.

## 10. Do not confuse an "after commit" listener with a pure mapper

A quick workaround often seen:

```java
// Idea requiring careful scrutiny, NOT default-safe for durability:
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPaidInternal event) {
    publisher.publishEvent(mapper.toIntegration(event));
}
```

This listener can publish a new Spring event **after the original transaction commits**. If the process dies after commit but before running the listener, is the mapped event durably persisted for recovery? That is **not automatically guaranteed**.

If `OrderPaidInternal` is durably persisted in the publication registry for that listener, you must understand completion/resubmission semantics and the listener's own transaction. Otherwise, "deferring mapping until after commit" can open an **event loss window**.

**Do not recommend this pattern merely because it looks convenient.** For critical flows, verify transaction boundaries and publication storage or apply a suitable outbox/registry design. A pure mapper (like `OrderPaidMapper`) makes testing easy, yet **where the mapper is invoked** determines operational guarantees.

## 11. Designing deterministic mappers

A good mapper should have these properties:

1. **Deterministic:** the same domain event yields the same integration payload if rules/version have not changed.
2. **Side-effect free:** makes no HTTP, database, or broker calls.
3. **Independent of current clock:** uses the existing `occurredAt`.
4. **Does not mint new IDs:** uses the source `eventId`.
5. **Validates required data:** never turns missing data into fake values.
6. **Meaningful conversions:** amount/currency/locale/time are interpreted per contract.
7. **Clearly versioned:** when contracts change incompatibly, the old mapper remains usable during migration.

```mermaid
flowchart LR
    D["OrderPaidInternal<br/>eventId E1, USD 12.34"] --> M["OrderPaidMapper"]
    M --> I["OrderPaidV1<br/>eventId E1, USD 1234"]
    D -.->|"re-map same data"| M
```

Mapping is not an operation guaranteed to run only once. In retry scenarios, it may run multiple times. If the mapper reads the system clock, generates UUIDs, or calls mutable services, the same event can yield different payloads across attempts, complicating reconciliation and deduplication.

## 12. Mapper unit tests: money, IDs, time

Because `OrderPaidMapper` is plain Java, it can be tested without Spring:

```java
// src/test/java/com/example/shop/orders/internal/OrderPaidMapperTests.java
package com.example.shop.orders.internal;

import static org.junit.jupiter.api.Assertions.*;

import com.example.shop.orders.OrderPaidV1;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderPaidMapperTests {
    private final OrderPaidMapper mapper = new OrderPaidMapper();

    @Test
    void mapsMoneyAndPreservesEventIdentity() {
        UUID eventId = UUID.randomUUID();
        UUID orderId = UUID.randomUUID();
        Instant when = Instant.parse("2026-11-26T01:00:00Z");

        var source = new OrderPaidInternal(
                eventId,
                orderId,
                new BigDecimal("12.34"),
                Currency.getInstance("USD"),
                when,
                "customer@example.test",
                "manual-review"
        );

        OrderPaidV1 actual = mapper.toIntegration(source);

        assertEquals(eventId, actual.eventId());
        assertEquals(orderId, actual.orderId());
        assertEquals(1234L, actual.amountMinorUnits());
        assertEquals("USD", actual.currency());
        assertEquals(when, actual.occurredAt());
        assertEquals(actual, mapper.toIntegration(source));
    }

    @Test
    void rejectsSubMinorUnitInsteadOfRoundingSilently() {
        var source = new OrderPaidInternal(
                UUID.randomUUID(),
                UUID.randomUUID(),
                new BigDecimal("12.345"),
                Currency.getInstance("USD"),
                Instant.parse("2026-11-26T01:00:00Z"),
                "customer@example.test",
                "internal"
        );

        assertThrows(ArithmeticException.class,
                () -> mapper.toIntegration(source));
    }
}
```

These tests verify **the mapper's conversion logic** without a broker. For currencies other than USD, add tests for VND/JPY (zero minor units), very large numbers, invalid amounts, and null fields. If business rules allow negative refunds, build a dedicated refund/adjustment contract and test that policy.

## 13. Structural tests: disallowed data never appears in the contract

Do not test only required fields; also guard **disallowed fields**:

```java
// Additional test in OrderPaidMapperTests:
@Test
void integrationRecordDoesNotDeclareSensitiveFields() {
    var fieldNames = java.util.Arrays.stream(
            com.example.shop.orders.OrderPaidV1.class.getRecordComponents())
            .map(java.lang.reflect.RecordComponent::getName)
            .toList();

    assertFalse(fieldNames.contains("customerEmail"));
    assertFalse(fieldNames.contains("internalRiskFlag"));
}
```

This reflection test is valuable as a **contract safeguard**, yet does not replace serialized payload tests. A custom serializer, message header, or another configuration mapping could still attach data to the message. When testing the broker, verify that **actual bytes/JSON/schema and headers** omit sensitive fields.

For systems subject to personal data regulations, also review classification, retention, ACLs, and whether identity can be inferred from `orderId` or other metadata. Removing `customerEmail` from the payload does not mean all data is anonymized.

## 14. Testing published events with `@ApplicationModuleTest`

To confirm the business service actually publishes the integration event after mapping, you can use Spring Modulith Test:

```java
// src/test/java/com/example/shop/orders/internal/PaymentEventsTests.java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.orders.OrderPaidV1;
import java.math.BigDecimal;
import java.util.Currency;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class PaymentEventsTests {

    @Autowired
    PaymentCaptureService service;

    @Test
    void publishesMappedIntegrationEvent(PublishedEvents publishedEvents) {
        service.capture(
                UUID.randomUUID(),
                new BigDecimal("12.34"),
                Currency.getInstance("USD"),
                "customer@example.test"
        );

        assertThat(publishedEvents.ofType(OrderPaidV1.class)).hasSize(1);
    }
}
```

This test illustrates **Approach A**. To run, the module test needs an active `PaymentLedger` bean and transaction/data fixtures; you can configure a test implementation or explicit test repository. If choosing **Approach B** (publishing only `OrderPaidInternal` and mapping in the adapter), Spring event bus tests must adapt accordingly: they will not necessarily see `OrderPaidV1`.

`PublishedEvents` observes **Spring application events published within the test scope**, not whether the broker received the message. Therefore, testing externalization requires the integration step in the later section.

### Module test scope

`@ApplicationModuleTest` provides bootstrap modes such as `STANDALONE`, `DIRECT_DEPENDENCIES`, and `ALL_DEPENDENCIES` to control initialized modules. The right mode depends on actual mapping/bean wiring. Do not widen scope to all modules just to hide a dependency cycle; keep architectural boundaries valid first.

## 15. Protecting dependency rules when adding a mapper

A design mistake is letting the `reporting` module or an infrastructure module import `orders.internal.OrderPaidInternal` to perform mapping:

```java
// Anti-example: inside reporting, accessing orders' internal domain event
import com.example.shop.orders.internal.OrderPaidInternal;
```

With a closed module, package `orders.internal` is not a public API for other modules. Regardless of whether Java modifiers allow the import, this design leaks implementation details and risks violating Spring Modulith boundaries.

**A clearer way:** keep the mapper in `orders.internal`, and publish `orders.OrderPaidV1` when Java listeners in other modules are desired. If mapping is handled entirely by external infrastructure outside the module, design an API with explicit access rules instead of letting an arbitrary module "read through" internal entities.

Verify with JUnit:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {
    @Test
    void verifiesArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces applicable architectural rules, including **no dependency cycles**, **no access to internal packages of other modules** outside published APIs, and **compliance with `allowedDependencies` when declared**.

If a listener in `reporting` accepts `orders.OrderPaidV1`, it creates a Java edge **`reporting → orders`**; that may be an allowed dependency if it does not violate policies or form a cycle. An **out-of-JVM** Kafka consumer is outside the application-module graph analyzed by `verify()`.

## 16. Can mapping introduce a cycle?

Yes, if the mapper is placed in the wrong dependency direction. Consider:

```mermaid
flowchart LR
    O["orders"] --> R["reporting"]
    R --> O
```

For example, `orders` uses `reporting.ReportFormatter` to build the integration event, while `reporting` listens to `orders.OrderPaidV1`. The two type references create **`orders → reporting → orders`**.

Break the cycle by placing **responsibility for constructing the integration payload** inside `orders` or a properly directed architectural contract, without requiring the domain-owning module to import consumers. Event externalization **does not automatically delete existing Java edges**.

Keeping the mapper in the business-owning module lets that module control published content; consumers only read the contract, without forcing the producer to know each consumer's implementation.

## 17. Testing schema/serialization of integration events

Java mapper code may be right while the serializer outputs JSON with wrong field names, timestamp formats, or unwanted metadata. Therefore, a **schema contract test** for the actual representation is needed:

```json
{
  "eventId": "4cf3409d-7a3c-4bd6-b3cc-7ea8cd4e65d1",
  "orderId": "130d6edf-9fd4-42ed-976d-2bfb22a2d7ac",
  "amountMinorUnits": 1234,
  "currency": "USD",
  "occurredAt": "2026-11-26T01:00:00Z"
}
```

This is a **desired contract sample**, not a claim that the default adapter always emits this exact JSON. Adapters may use headers/type metadata, different `ObjectMapper` configurations, or separate schema registries.

Contract tests should check:

- Field names and types: `amountMinorUnits` is an integer, not a string or floating point.
- `occurredAt` follows UTC/ISO-8601 or the published convention.
- No `customerEmail`, `internalRiskFlag`, or entities/proxies.
- `eventId`/`orderId` have valid formats; event ID stays unchanged on resubmission.
- Event name, schema version, and destination are consistent.
- Older consumers can deserialize the payload per the compatibility policy.

If using Avro/Protobuf/JSON Schema, test against the formal schema rather than merely asserting a few JSON substrings.

## 18. Versioning: changing the domain without forcing consumers to change

Suppose internally `OrderPaidInternal.amount` changes from `BigDecimal` to a new `Money` value object. If the mapper still produces `OrderPaidV1` with the same `amountMinorUnits`/`currency`, **external consumers need no changes**.

```mermaid
flowchart LR
    D1["Domain v1<br/>BigDecimal + Currency"] --> M1["Mapper"]
    D2["Domain v2<br/>Money value object"] --> M2["Updated mapper"]
    M1 --> C["Integration OrderPaidV1"]
    M2 --> C
```

This is the major value of mapping: **decoupling the evolution pace of the domain model and the integration schema**.

When an incompatible contract change is unavoidable, you can:

1. Create `OrderPaidV2` with a distinct definition and clear version.
2. Route to the new destination/schema per policy.
3. During migration, maintain both v1 and v2 adapters/mappings if consumers genuinely need both.
4. Track consumer migration and then deprecate v1 on schedule.

If emitting both v1 and v2 simultaneously for **the same business operation**, consumers must know they are **two representations**, not two separate payments. Correlation and `eventId` must follow clear rules; you may keep the same event identity for the same business fact per contract, yet must not share an idempotency key in a way that skips processing one version when both feed the same store.

**Never silently change `amountMinorUnits` to major currency units** in v1 simply because an internal column changed. That is a semantic change, even more dangerous than changing a JSON type.

## 19. Event Publication Registry and mapping timing

Spring Modulith provides an **Event Publication Registry** to track publications for listeners/externalization targets when configured with an appropriate storage/adapter component. This helps address part of **recovering incomplete publications** after failures, though it does not guarantee exactly-once by default.

Consider mapping timing:

| Option | Data that may enter publication storage | What to verify |
| --- | --- | --- |
| **A. Publish already-mapped `OrderPaidV1`** | Integration event already stripped of internal fields, depending on how registry persists/serializes | Which transaction writes it, how post-commit sending works |
| **B. Publish `OrderPaidInternal`, adapter maps** | Source event may contain email/risk flag prior to mapping | Does registry store source or mapped payload, who can read it, how retry works |
| **Manual post-commit mapper** | Mapped event might lack durable publication persistence | Event loss window if app crashes before publishing |

Do not assert that every adapter or every Spring Modulith version persists publications in the same format. **Inspect the application's actual implementation/configuration and run integration tests.**

An important scenario:

```text
DB transaction commits successfully
    ↓
Adapter sends integration event to broker
    ↓
Broker receives the message
    ↓
Application crashes before marking publication complete
    ↓
Recovery may resend the same event
```

Hence, the mapper must keep `eventId` stable, and consumers need **idempotency**. The producer marking complete does not mean the consumer has finished processing the message.

## 20. Reliability: right mapping is not enough

An externalization pipeline requires three kinds of correctness:

1. **Semantic correctness:** `OrderPaidV1` accurately describes the fact that happened, with right amount/currency/time.
2. **Architectural correctness:** no leaking `orders.internal`, no cycles, allowed dependencies only.
3. **Delivery correctness:** event selected, right routing/serialization, proper retry/recovery and consumer behavior.

For example: a mapper computing `USD 12.34 → 1234` accurately while sending to the wrong broker topic is a delivery error; the broker sending properly while the mapper impermissibly rounds `12.345` to `12.35` is a semantic error; both being right while `reporting` imports `orders.internal.PaymentLedger` is a boundary error.

No single test covers all three dimensions. Layer your tests:

| Test layer | What to prove |
| --- | --- |
| Mapper unit tests | Field mapping, validation, amount/currency, identity, determinism |
| Contract/serialization tests | Wire payload/schema, version, no PII exposure |
| `ApplicationModules.verify()` | Cycles, internal APIs, `allowedDependencies` |
| `@ApplicationModuleTest` | Domain service publishes right events within module scope |
| Broker integration tests | Adapter, destination, key/header, real wire message |
| Failure/recovery tests | Rollback, broker outage, retry, duplicate delivery |
| Consumer integration tests | Deduplication, side effects, and correct database state |

## 21. Consumer idempotency with `eventId`

When analytics receives `OrderPaidV1` multiple times, it must not record revenue multiple times for the same business event. A common pattern is a `processed_events` table with a unique key:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(36) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
```

Consumer task (logical description):

```text
BEGIN TRANSACTION
  INSERT INTO processed_events(event_id, processed_at)
  -- if unique violation because event was already processed: safely skip
  INSERT / UPDATE analytics_projection(...)
COMMIT
ACK MESSAGE
```

In practice, **ensure both marking processed and applying the side effect occur in the same transaction** or an equivalent idempotency mechanism. If you record processed first, fail writing the projection, and then skip on retry, you lose the business effect. Conversely, if you update the projection first without recording the marker, retries can create duplicate data.

`eventId` in `OrderPaidV1` comes from the **original domain event**, never regenerated by the mapper or adapter on retries. For an order with multiple valid payments, `orderId` is **not sufficient** as a deduplication key for every payment event.

## 22. Broker integration test: observing the mapped payload

With Kafka/RabbitMQ/JMS, tests must observe the **real wire message** after Spring Modulith externalization runs:

```text
given:
  externalization adapter of the right version/config
  test broker has destination orders.paid.v1
  valid test PaymentLedger data

when:
  payment capture actually succeeds and transaction commits

then:
  broker consumer receives message within finite timeout
  eventId == eventId generated by business logic
  amountMinorUnits == 1234 when source amount is USD 12.34
  currency == "USD"
  occurredAt matches source
  payload contains no customerEmail/internalRiskFlag

and:
  internal event OrderPaidInternal is not emitted externally
  unless the project intentionally has a different approved policy
```

With Kafka, also verify topic, message key/partition, and serializer; with AMQP, verify exchange/routing/queue bindings; with JMS, verify destination and converter. Do not write a test relying solely on `PublishedEvents` containing `OrderPaidV1` to conclude the broker received it.

**Rollback tests** must prove a "payment succeeded" event never reaches the broker when the domain transaction fails per policy. **Recovery tests** must prove failed publications are retained/recovered if a durable registry is configured. If no registry is configured, do not claim recovery capability from Spring Modulith.

## 23. Observability for the mapping pipeline

When a consumer reports "the amount is wrong," you need to pinpoint whether the bug lies in business logic, the mapper, serializer, broker, or consumer. Useful operational telemetry:

- `eventId`, `orderId`, and `eventType/version` in structured logs (never log emails/sensitive info).
- Metrics for internal event count, selected integration events, and publication successes/failures.
- Mapper error metrics categorized by cause: unsupported currency, invalid amount, overflow, missing field.
- Age of oldest incomplete publication and retry backlog count if the registry supports it.
- Broker publish latency, producer errors, consumer lag, and reprocessed message count.
- Schema/serialization failures and payloads rejected by consumers.

Do not merely log "published OrderPaid" when the event only entered the Spring event bus. Distinguish **internal publish, integration payload creation, broker acknowledgement, and consumer processing**.

If mapping fails, define the transaction policy: reject the command, flag an error requiring handling, or record an incident needing operational intervention. Never swallow mapping errors and treat payment and integration as complete.

## 24. CI quality gate protecting mapping and contracts

A pipeline might consist of:

```text
Pull request
  |
  v
Compile + OrderPaidMapper unit tests
  |-- amount/currency accurate?
  |-- eventId/occurredAt preserved?
  '-- sensitive fields omitted?
  |
  v
Schema/serialization contract test
  '-- OrderPaidV1 compatible with consumers?
  |
  v
ModularityTests -> ApplicationModules.verify()
  '-- valid API, allowedDependencies, no cycles?
  |
  v
@ApplicationModuleTest + PublishedEvents
  '-- business service publishes right internal/integration events?
  |
  v
Broker integration test
  |-- correct route/key/headers/wire payload?
  |-- source internal event not accidentally externalized?
  '-- rollback/retry paths tested?
  |
  v
Merge if required gates PASS
```

If a project uses different build systems, the pipeline must run the declared tests properly without bypassing them via `skipTests` or filters. Every field change, mapper change, serializer change, or externalization policy change can impact consumers; running only core service unit tests is insufficient.

When a newer Spring Modulith version changes mapping configuration APIs, re-verify how selector, mapper, and adapter interact. **Real tests are better than inferring identical behavior across versions just because API names look similar.**

## 25. Design and review checklist

Before externalizing a mapped event, review in order:

1. **Business fact:** does the event reflect a state that truly occurred?
2. **Ownership:** which module owns the domain event and the integration event?
3. **Mapping:** which fields are transferred, dropped, renamed, or normalized?
4. **Currency/time:** are minor units and timestamps unambiguously defined?
5. **Identity:** is `eventId` kept stable across mapping/retries?
6. **Privacy:** are sensitive fields removed and headers/logs/metadata reviewed?
7. **Versioning:** do consumers have schemas and compatibility policies?
8. **Selection:** is only the approved integration payload externalized?
9. **Transaction:** on rollback, is there any risk of emitting a false success event?
10. **Registry:** are durable publication storage and recovery configured if required by guarantees?
11. **Architecture:** is any other module importing `orders.internal`?
12. **Testing:** are unit, module, contract, broker, and failure tests thorough enough?
13. **Operations:** are incomplete publications, retries, lag, and mapping errors monitored?

Accompany the checklist with consumer contract docs: destination name, valid payload example, version, amount/time interpretation, and deprecation policy.

## 26. Exercises and answers

### Exercise 1 — Copy the entire domain event?

`OrderPaidInternal` contains `customerEmail`, `internalRiskFlag`, and `amount`. Analytics only needs the order amount.

**Question:** Should `OrderPaidInternal` be serialized directly to the broker?

**Answer:** **No.** Separate a minimal integration event and use a mapper that intentionally selects appropriate fields. That avoids coupling consumers to internal models and prevents sending unnecessary sensitive data.

### Exercise 2 — USD amount with three decimal places

Source has `amount = new BigDecimal("12.345")`, `currency = USD`. The contract requires integer minor units with no rounding allowed.

**Question:** What does the mapper return?

**Answer:** Per the lesson's mapper, `movePointRight(2).longValueExact()` detects that `1234.5` cannot be represented as an integer `long`, so it **throws `ArithmeticException`**. Do not silently convert to `1235` without a business rounding rule.

### Exercise 3 — Retry generates a new ID

Producer sent `OrderPaidV1` to the broker and crashed before marking the publication complete. During retry, the mapper generates a different UUID.

**Question:** What can happen?

**Answer:** The consumer may treat it as a brand-new event and record revenue twice. The mapper must preserve the original `eventId`; the consumer must enforce appropriate idempotency/unique constraints.

### Exercise 4 — Mapping after commit

A `@TransactionalEventListener(AFTER_COMMIT)` listener receives `OrderPaidInternal` and only then publishes `OrderPaidV1`. The application crashes immediately after commit and before the listener runs.

**Question:** Is there a risk of losing the integration event?

**Answer:** **Yes, possibly**, if no suitable publication persistence and recovery mechanism exists. `AFTER_COMMIT` only specifies when the listener executes; it does not turn the whole pipeline into a durable outbox.

### Exercise 5 — Externalized event means valid architecture?

`reporting` imports `orders.internal.OrderPaidInternal` to map into its own payload; meanwhile `orders` imports `reporting.ReportFormatter`.

**Question:** What violations may exist?

**Answer:** There may be **internal package access** into `orders` and an **`orders ↔ reporting` cycle**. Spring Modulith `verify()` checks structural boundaries; mapping should respect ownership instead of letting consumers read the producer's internal implementation.

### Exercise 6 — Is a `PublishedEvents` test enough?

`@ApplicationModuleTest` observes one `OrderPaidV1` published. There are no broker tests.

**Question:** Has externalization been proven successful?

**Answer:** **Not yet.** That test proves the event exists in the Spring context under Approach A. Broker integration tests are required to confirm the adapter, destination, serialization, routing, event selection, and actual delivery.

### Exercise 7 — Domain model changes

The domain replaces `BigDecimal amount + Currency currency` with `Money`, yet consumers still expect v1's `amountMinorUnits`/`currency`.

**Question:** Is emitting `OrderPaidV2` mandatory?

**Answer:** **Not necessarily.** If the updated mapper still produces the exact v1 contract in meaning and format, consumers need no changes. Mapping decouples the domain lifecycle from the integration contract.

### Exercise 8 — One event, two schemas

During migration, the producer needs to emit both v1 and v2 for the same payment.

**Question:** What confusion must be avoided?

**Answer:** Do not treat the two payloads as two separate payments. Link business fact, event identity, route, and version transparently; consumers must apply idempotency matching the contract/version they process.

### Exercise 9 — Hidden leak via headers

The `OrderPaidV1` mapper contains only safe fields, yet a custom adapter attaches `customerEmail` to a Kafka header.

**Question:** Is the contract safe?

**Answer:** **Not yet.** You must inspect payload, metadata, headers, message keys, logs, and access policies. Unit tests checking record components will not catch sensitive fields added externally by an adapter.

## 27. Summary

**Mapping internal events to integration events** is not an automatic data-copy operation. It is a **publication boundary** enabling the business-owning module to keep its internal model private, choose minimal fields, normalize units and timestamps, preserve identity, version contracts, and shield consumers from internal refactoring.

In Spring Modulith, you can **explicitly map and publish an integration event annotated with `@Externalized`**, or configure the externalization layer to **select and map the source event** where API/version supports it. Both strategies have trade-offs around ownership, mapping timing, data stored in the publication registry, and recovery; verify rather than assume.

To make a mapping flow reliable, combine **mapper unit tests**, **schema/serialization contract tests**, **`ApplicationModules.verify()`** for module boundaries, **`@ApplicationModuleTest`/`PublishedEvents`** for producers, and **broker/transaction/failure integration tests** for delivery. Keep these checks in CI quality gates to prevent monetary bugs, data leaks, dependency cycles, and cross-system contract regressions.

## References

- [Spring Modulith — Application Events, Publication Registry, and Externalization](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring for Apache Kafka — Reference Documentation](https://docs.spring.io/spring-kafka/reference/)
- [Spring AMQP — Reference Documentation](https://docs.spring.io/spring-amqp/reference/)
- [ArchUnit — User Guide](https://www.archunit.org/userguide/html/000_Index.html)
