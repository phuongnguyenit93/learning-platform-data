# Ensuring Events Contain No Implementation Details

## Learning Objectives

In the **Event assertions** chapter of the **Spring Modulith Verification & Testing** module, confirming that an event was published is not enough. If an event carries a JPA entity, a repository, an object from an `internal` package, or database technical details, consuming modules will inadvertently depend on how the publishing module is implemented. A single internal refactor can then break the inter-module communication contract.

After this lesson, you can:

- Distinguish **business events** (public domain information) from **implementation details** (module-private implementation specifics).
- Design immutable snapshot events containing only the fields consuming modules actually need.
- Use `@ApplicationModuleTest` and `PublishedEvents` to verify **the right event, right payload, and right count**.
- Inspect event structure using Java Reflection to prevent internal fields or types from sneaking into the public contract.
- Understand the distinct roles of `ApplicationModules.verify()`, payload testing, serialization testing, and listener testing.
- Put event contract safeguards into CI quality gates to prevent regressions.

## 1. What Are Implementation Details in an Event?

An application module in Spring Modulith owns its domain model and implementation. For example, the `orders` module might use `OrderJpaEntity`, `OrderRepository`, `EntityManager`, caches, or internal tables. The `billing` module only needs to know that an order has been confirmed to issue an invoice; it normally **does not need to know** which database table was updated or which internal service performed the work.

Suppose we have an `OrderConfirmed` event. Distinguish two groups of content:

| Event content | Assessment | Reason |
| --- | --- | --- |
| `orderId` | Usually appropriate | Correlation key for consumers to identify the order |
| `customerId` | Appropriate if consumers are allowed to use it | Domain data for invoicing/notifications |
| `totalAmount` and `currency` | Appropriate if part of the contract | Business values needed by consumers |
| `OrderJpaEntity` or Hibernate proxy | Inappropriate for cross-module events | Couples consumers to persistence model and lazy loading |
| `OrderRepository`, `EntityManager` | Inappropriate | Technical dependencies, not domain state |
| Table name, SQL, connection string | Inappropriate | Varies with storage technology, can leak configuration |
| Service class name, bean name, stack trace | Usually inappropriate | For internal diagnostics, not domain contract |
| Access tokens, passwords, full payment details | Exclude unless strictly required and explicitly controlled | Increases data-leakage risk and access scope |
| `correlationId` or schema version | Can be appropriate | Acceptable when intentional metadata in the communication contract |

**Design rule:** A public event should describe **what just happened in the business**, with the minimal information needed for consumers to react; it does not need to explain **how the code accomplished it**.

This connects directly to Spring Modulith's goals: reducing coupling between application modules, keeping public APIs stable, and enabling changes to persistence mechanisms or algorithms without forcing edits in other modules.

## 2. What Problems Do "Leaked" Implementation Details Cause?

Consider the design to avoid below; `OrderJpaEntity` represents an entity living inside the module's internal package:

```java
// Anti-pattern: DO NOT use as a public event.
package com.example.shop.orders;

import com.example.shop.orders.internal.persistence.OrderJpaEntity;

public record OrderConfirmedUnsafe(
        OrderJpaEntity entity,
        String tableName,
        String repositoryBeanName) {
}
```

If the `billing` module reads `event.entity().getTotal()`, it becomes tied to `orders`'s JPA entity. Later, when `orders` switches to JDBC, changes lazy relationships, or splits the entity across multiple tables, the consumer may have to change even though the business meaning **order confirmed** has not changed.

Specific risks include:

1. **Reverse dependency on internal packages:** consumers must import types that module architecture intends to hide.
2. **Unclear object lifecycle:** JPA entities may be proxies or accessed after the persistence context closes.
3. **Payload mutates with mutable state:** the event holds an object reference; modifying the object after publishing can make consumers observe different data than existed when the event was emitted.
4. **Hard serialization and schema evolution:** serialization can drag in entity relationships, lazy fields, technical properties, and circular references.
5. **Excessive data exposure:** an event stores or transmits more data than consumers need.

The solution is to define a **public business contract** independent of implementation mechanisms:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderConfirmed(
        UUID orderId,
        UUID customerId,
        BigDecimal totalAmount,
        String currency) {
}
```

`OrderConfirmed` is a snapshot of domain values. It contains no `OrderJpaEntity`, `OrderRepository`, or database connection path. Using a `record` keeps the structure clear and prevents reassigning field references after creation; `UUID`, `String`, and `BigDecimal` in this example are also immutable.

> A `record` **does not automatically make nested objects immutable**. If an event contains a `List<LineItem>` or a mutable object, use immutable value types and defensive copies. Likewise, there is no rule requiring every event to be a record; what matters is the contract and the data it exposes.

## 3. Placing Events at the Right Module Boundary

Spring Modulith treats an application module's root package as part of its public API by convention. Subpackages such as `orders.internal` are typically implementation details restricted from cross-module access; selected packages can be exposed via named interfaces when genuinely needed.

Conceptual layout example:

```text
com.example.shop
├── orders
│   ├── OrderConfirmed.java        <-- public business event
│   ├── OrderConfirmationService.java
│   └── internal
│       ├── persistence
│       │   ├── OrderJpaEntity.java
│       │   └── OrderRepository.java
│       └── pricing
│           └── TotalCalculator.java
└── billing
    └── BillingOnOrderConfirmed.java
```

`billing` can depend on `com.example.shop.orders.OrderConfirmed`. It does not need to reference `orders.internal.persistence.OrderJpaEntity`. When you need to organize public events in a separate subpackage, define a corresponding named interface using Spring Modulith's mechanism and verify the exposure rules.

```mermaid
flowchart LR
    O["orders: internal logic and persistence"] -->|"publish OrderConfirmed"| E["OrderConfirmed: public snapshot"]
    E -->|"@ApplicationModuleTest + PublishedEvents"| T["Event contract assertions"]
    E -->|"@ApplicationModuleListener"| B["billing: consumer"]
    X["OrderJpaEntity / Repository / SQL"] -.->|"exclude from event"| E
    A["ApplicationModules.verify()"] -->|"verify module dependencies"| O
    A -->|"verify module dependencies"| B
```

**Boundaries to protect consist of two layers:**

- **Architecture:** the `billing` module does not access internal packages of `orders`. This is verified by `ApplicationModules.verify()`.
- **Event contract:** the `OrderConfirmed` type only exposes appropriate data, carries accurate payloads, and is not changed arbitrarily. This is verified by event assertions and event structure tests.

Dependency-graph checks **do not automatically prove** that an event lacks a connection string, sensitive field, or technical `String` property. Therefore, you must test both structure and payload content.

## 4. Example: Publishing an Event Without Exposing Implementation Details

The example uses Java 17+, Spring Boot, Spring Modulith, JUnit Jupiter, and AssertJ. In a real system, the order confirmation service typically loads the entity from a repository and computes business values. To keep the examples below concise and focused on the event contract, we pass **validated input values** directly to the service.

### 4.1. Service Publishing a Snapshot

Create `OrderConfirmationService.java` in package `com.example.shop.orders`:

```java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderConfirmationService {

    private final ApplicationEventPublisher publisher;

    public OrderConfirmationService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    public void confirm(
            UUID orderId,
            UUID customerId,
            BigDecimal totalAmount,
            String currency) {

        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(totalAmount, "totalAmount");
        Objects.requireNonNull(currency, "currency");

        if (totalAmount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "totalAmount must be positive");
        }
        if (currency.isBlank()) {
            throw new IllegalArgumentException(
                    "currency must not be blank");
        }

        publisher.publishEvent(new OrderConfirmed(
                orderId,
                customerId,
                totalAmount,
                currency));
    }
}
```

When moving to production, replace taking `customerId`, `totalAmount`, and `currency` directly from the caller with reading **verified domain state** inside the `orders` module; prevent callers from spoofing another order's data. After processing succeeds, map values from the domain object to `OrderConfirmed`. That mapping step stays inside the module, so receiving modules know nothing about storage details.

### 4.2. Verifying Published Events with PublishedEvents

Place the test in package `com.example.shop.orders`. Maven dependency required in test scope:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

File `src/test/java/com/example/shop/orders/OrderConfirmedEventTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderConfirmedEventTests {

    @Autowired
    OrderConfirmationService confirmationService;

    @Test
    void publishesOnlyExpectedBusinessPayload(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();
        BigDecimal totalAmount = new BigDecimal("125000.00");

        confirmationService.confirm(
                orderId, customerId, totalAmount, "VND");

        var forOrder = events.ofType(OrderConfirmed.class)
                .matching(event -> orderId.equals(event.orderId()));

        assertThat(forOrder)
                .hasSize(1)
                .allSatisfy(event -> {
                    assertThat(event.orderId())
                            .isEqualTo(orderId);
                    assertThat(event.customerId())
                            .isEqualTo(customerId);
                    assertThat(event.totalAmount())
                            .isEqualByComparingTo(totalAmount);
                    assertThat(event.currency())
                            .isEqualTo("VND");
                });
    }

    @Test
    void rejectsInvalidAmountWithoutPublishing(PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        assertThatThrownBy(() ->
                confirmationService.confirm(
                        orderId, customerId, BigDecimal.ZERO, "VND"))
                .isInstanceOf(IllegalArgumentException.class);

        assertThat(events.ofType(OrderConfirmed.class)
                .matching(event -> orderId.equals(event.orderId())))
                .isEmpty();
    }
}
```

This test guards **business values**:

1. `ofType(OrderConfirmed.class)` selects events belonging to the public contract under test.
2. `matching(…)` filters by `orderId` so events from other orders are not mixed in.
3. `hasSize(1)` guarantees exactly one event for the order being verified.
4. `allSatisfy(…)` checks the fields that consumers are allowed to rely on.
5. The error-branch test confirms the service does not publish `OrderConfirmed` when the total amount is invalid.

However, if someone adds a new field `String sqlQuery` to the record while keeping the old fields, value tests might not catch the contract expansion. To protect **structure**, another assertion is needed.

## 5. Verifying Record Structure with Reflection

Suppose the public contract has agreed on exactly four fields:

| Field | Java type | Meaning |
| --- | --- | --- |
| `orderId` | `UUID` | Order identifier |
| `customerId` | `UUID` | Customer identifier |
| `totalAmount` | `BigDecimal` | Amount in the unit of `currency` |
| `currency` | `String` | Currency code |

We can use Reflection to verify the **list of fields and data types**. For a Java record, `Class.getRecordComponents()` returns the record components publicly exposed via accessors.

File `src/test/java/com/example/shop/orders/OrderConfirmedContractTests.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.lang.reflect.RecordComponent;
import java.math.BigDecimal;
import java.util.Arrays;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

class OrderConfirmedContractTests {

    @Test
    void exposesOnlyTheAgreedBusinessFields() {
        assertThat(OrderConfirmed.class.isRecord()).isTrue();

        Map<String, Class<?>> actual = Arrays.stream(
                        OrderConfirmed.class.getRecordComponents())
                .collect(Collectors.toMap(
                        RecordComponent::getName,
                        RecordComponent::getType));

        Map<String, Class<?>> expected = Map.of(
                "orderId", UUID.class,
                "customerId", UUID.class,
                "totalAmount", BigDecimal.class,
                "currency", String.class);

        assertThat(actual).isEqualTo(expected);
    }

    @Test
    void eventLivesInThePublicModuleApi() {
        assertThat(OrderConfirmed.class.getPackageName())
                .isEqualTo("com.example.shop.orders");
    }
}
```

What structural tests catch:

- Adding a component `OrderJpaEntity entity` → **fails** because the component list differs from expectations.
- Adding a component `String tableName` → **fails** even though it is just a `String` that package checks cannot detect.
- Changing `BigDecimal totalAmount` to `double totalAmount` → **fails** because the contract type changed.
- Moving the event into `com.example.shop.orders.internal` → **fails** the API location check.

The assertion uses an **allowlist** (accepting only agreed-upon fields). This is stronger than a blocklist like `doesNotContain("password")`, because implementation details can appear under new names (`entityManager`, `jdbcUrl`, `hibernateProxy`, etc.). Whenever the contract genuinely needs extending, the team intentionally reviews, updates documentation, and adjusts the allowlist and tests.

### 5.1. When Should You Not Freeze Every Field?

Checking an exact set of four fields works well for events with a **stable public contract** requiring review for every schema change. However, if a product has a controlled payload extension mechanism, locking down every field will fail tests even on backward-compatible changes.

You can replace it with two test layers:

- **Required fields:** verify every field consumers must understand still exists with the right type.
- **Forbidden types:** block classes in `internal` packages, JPA proxies, persistence frameworks, and sensitive non-contract data.

For systems emitting events over JSON/Avro/Protobuf, add schema versioning and consumer compatibility testing; Reflection tests only inspect compiled Java structure.

### 5.2. Checking Generics and Nested Types

Reading only `RecordComponent.getType()` is **not enough** when generics are present. For example:

```java
public record OrderConfirmedItems(
        UUID orderId,
        List<InternalOrderLine> lines) {
}
```

Calling `getType()` on `lines` only returns `List.class`; `InternalOrderLine` is hidden inside the generic parameter. Also inspect `getGenericType()` or use bytecode-level architecture analysis tools to check generic signatures.

Example catching explicit references to internal packages in **component signatures**:

```java
@Test
void doesNotReferToInternalTypesInRecordComponents() {
    for (RecordComponent component
            : OrderConfirmed.class.getRecordComponents()) {

        String signature =
                component.getGenericType().getTypeName();

        assertThat(signature)
                .doesNotContain(
                        ".internal.",
                        "org.hibernate.",
                        "jakarta.persistence.");
    }
}
```

Place this method in `OrderConfirmedContractTests` and reuse the existing imports. This signature-string check is an **additional guardrail**, not a comprehensive type-graph analyzer: it does not recurse into fields of nested DTOs and may need adjustment for your project's libraries/architecture. A dedicated architectural check (such as ArchUnit) is better suited when applying recursive rules across many events.

## 6. Preventing Implementation Details Inside Payload Values

An event can still leak implementation details even when **field types look harmless**. For example:

```java
public record OrderConfirmedMetadata(
        UUID orderId,
        String details) {
}
```

The `String` type does not say what `details` contains. A publisher might accidentally assign:

```java
String details = "Order persisted to table order_v2 by OrderJpaRepository";
```

A test checking only the `String` type will miss that semantic leak. A more durable approach is **keeping vague fields out of the contract**, allowing only specific fields with agreed domain semantics.

If an event must carry an extensible metadata field, define:

1. **Who is authorized to use** that field and for what purpose?
2. **Valid formats/values**: can an enum or value object replace free-form strings?
3. **Data boundaries**: no tokens, passwords, database connections, implementation details, or redundant personal data.
4. **Verification mechanisms**: validators, serialization tests, and value assertions on risky cases.

A payload test should verify business values **independently** of how the service computes them. If both service and test pull expectations from a faulty object, comparisons can pass even when event data is wrong. Create explicit fixtures for allowed values and reconcile against verified source data.

### 6.1. Is Technical Metadata Always Forbidden?

No. `correlationId`, `occurredAt`, or `schemaVersion` can be intentional parts of the contract. They help with correlation, auditing, or message schema evolution. What to avoid is leaking implementation details **not needed by consumers and not governed as part of the contract**.

For example, `occurredAt` is when the business event occurred and can be valid domain data. Conversely, the Java method name `OrderServiceImpl.confirmInternal` should never become a field consumers must understand.

## 7. When Events Are Serialized or Sent Outside the JVM

`PublishedEvents` observes Spring application event objects published within the application context. When a listener forwards an event to Kafka, RabbitMQ, HTTP, or an outbox, the **final message** structure also depends on mapping and serialization steps.

For JSON messages, you can add a test at the conversion layer using Jackson if `jackson-databind` is on the test classpath:

```java
import static org.assertj.core.api.Assertions.assertThat;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.math.BigDecimal;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderConfirmedJsonTests {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void serializesOnlyPublicContractFields() {
        var event = new OrderConfirmed(
                UUID.fromString("11111111-1111-1111-1111-111111111111"),
                UUID.fromString("22222222-2222-2222-2222-222222222222"),
                new BigDecimal("125000.00"),
                "VND");

        JsonNode json = mapper.valueToTree(event);

        assertThat(json.isObject()).isTrue();
        assertThat(json.size()).isEqualTo(4);
        assertThat(json.has("orderId")).isTrue();
        assertThat(json.has("customerId")).isTrue();
        assertThat(json.has("totalAmount")).isTrue();
        assertThat(json.has("currency")).isTrue();

        assertThat(json.has("entityManager")).isFalse();
        assertThat(json.has("repositoryBeanName")).isFalse();
        assertThat(json.has("databaseUrl")).isFalse();
    }
}
```

This test checks the **JSON Jackson generates from the Java object**, which works well for a simple serialization check. If production uses a custom `ObjectMapper` configuration, custom serializers, annotations, or message wrappers, test using the **same mapper and conversion path** the real application uses. For versioned payloads, evaluate forward/backward schema compatibility as well, not just field counts.

**Note:** `PublishedEvents` passing does not prove a message was sent through a broker successfully, received by a listener, or conforms to the consumer's JSON schema. Those are additional integration testing layers.

## 8. Keep Tests Independent of the Publisher's Implementation Details

The "no implementation details" goal applies to **how tests are written** as well. Behavior tests should invoke stable business APIs and observe events; they should not need to know private methods, repository bean names, or how many times `save()` is called in a specific implementation just to prove the event contract.

For example:

```java
confirmationService.confirm(
        orderId, customerId, new BigDecimal("125000"), "VND");

var eventForOrder = events.ofType(OrderConfirmed.class)
        .matching(event -> orderId.equals(event.orderId()));

assertThat(eventForOrder).hasSize(1);
```

This tests the contract from outside the service. A test relying solely on `verify(internalRepository, times(1)).save(…)` can be brittle if the repository is replaced by a bulk update or another domain mechanism, even while the public contract remains intact.

Still, repository tests or integration tests remain necessary when the goal is verifying **persisted state**; simply keep that goal separate from checking "are the public event's fields clean?".

## 9. Role of ApplicationModules.verify()

To prevent dependencies on implementation details at the **module level**, Spring Modulith provides `ApplicationModules.verify()`. Example in an architectural test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void obeysModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` in this example is the project's root Spring Boot application class, which should be replaced by your actual class. This check catches module dependency rule violations, such as a consumer accessing types in a package not exposed by the other module.

However, clearly distinguish scopes:

| Question to verify | Primary tool | Limitation |
| --- | --- | --- |
| Does the consuming module depend on internal packages of the publishing module? | `ApplicationModules.verify()` | Does not inspect event field values |
| Does `OrderConfirmed` match the agreed public schema? | Reflection/architecture rules | Does not prove the event is published at runtime |
| On order confirmation, does the event have the right ID, amount, and currency? | `@ApplicationModuleTest` + `PublishedEvents` | Does not prove listeners finished processing |
| Does the JSON message leak technical fields? | Serialization/schema tests | Does not guarantee broker delivery |
| Do async/`AFTER_COMMIT` listeners produce expected side effects? | `Scenario` or transaction-aware integration tests | Does not replace module boundary checks |

Therefore, a passing `ApplicationModules.verify()` run is not proof that every event avoids sensitive data or lacks a technical `String` field. Assertions are layered to protect both architecture and runtime contracts.

## 10. Common Pitfalls and How to Fix Them

| Symptom | Possible cause | How to fix |
| --- | --- | --- |
| Consumer imports `orders.internal.persistence.OrderJpaEntity` | Event exposes internal entity | Switch to a snapshot/value object in public API |
| Event carries `Repository` or `EntityManager` | Mixed runtime dependencies into message | Keep only necessary business data |
| Payload test passes despite adding `String sqlQuery` | Only checked values of existing fields | Add structural checks with an allowlist |
| Direct class check passes while `List<InternalType>` slips through | Only inspected raw type of generic | Inspect generic signatures and nested DTOs |
| Serialization includes extra entity relationships | Serialized JPA entity / lazy proxy | Use a snapshot record DTO; test the real mapper |
| Event has wrong customer yet test passes | Derived expectations from the same buggy source | Use independent fixtures and reconcile with domain source |
| `PublishedEvents` passes but listener has not acted | Listener is async or runs `AFTER_COMMIT` | Use `Scenario`/integration tests waiting for side effects |
| One schema change forces edits across many modules | Consumers depended on internal types/fields | Publish a stable contract and manage versions |
| Test fails when adding a valid business field | Allowlist intentionally guards exact schema | Review change, update contract and tests deliberately |

## 11. Hands-on Exercise

Extend the `OrderConfirmed` example step by step:

1. **Matching contract:** run `OrderConfirmedEventTests` and `OrderConfirmedContractTests`. Explain which check protects event values and which protects schema shape.
2. **Add an implementation detail:** add `String repositoryBeanName` to `OrderConfirmed` and update constructor calls so it compiles. Verify the schema test fails, then revert.
3. **Put an internal type in the event:** create an `OrderJpaEntity` type in `orders.internal.persistence` and try using it as an event component. Identify why schema tests and/or architectural rules must catch this change.
4. **Add a valid business field:** propose `Instant occurredAt`. Describe which consumer needs it, what trustworthy time source should provide it, and how to update the contract/tests after review.
5. **Add generics:** create an event variant with `List<InternalOrderLine>`. Explain the limitation of `getType()` and how to inspect `getGenericType()`.
6. **Serialization:** if the project has Jackson, verify JSON contains only approved public fields. Try attaching a mutable entity and observe the resulting issues or risks.
7. **Quality gate:** add architectural checks, schema contracts, and event assertions to `mvn test` or `./gradlew test` in CI.

**Completion criteria:** structural checks fail when a technical field outside the public contract is added; runtime checks fail when an event has the wrong ID, amount, currency, or publication count. Learners can explain why a single test cannot replace all remaining verification layers.

## 12. Knowledge Check

**Question 1.** `OrderConfirmed` contains a field `String sqlQuery`. Will `ApplicationModules.verify()` definitely catch it?

**Answer:** No. `sqlQuery` has type `String`, so it does not necessarily create a module dependency violation. You need public schema checks or value validators to forbid non-contract fields.

**Question 2.** An event contains `List<InternalOrderLine>`, yet Reflection only sees `List.class`. Why?

**Answer:** `getType()` returns the raw type; the element type resides in the generic signature. Use `getGenericType()` or bytecode analysis for deeper inspection.

**Question 3.** A test sees exactly one `OrderConfirmed` with the right payload; can you conclude the asynchronous consumer already created the invoice?

**Answer:** No. `PublishedEvents` observes events on the publishing side. Verifying listener completion requires `Scenario` or integration tests checking side effects.

**Question 4.** Should all technical metadata be forbidden in events?

**Answer:** Not necessarily. `correlationId` or `schemaVersion` can be part of the contract if governed and clearly justified. Avoid unstable implementation details or redundant data.

**Question 5.** Why shouldn't an entire JPA entity be put into a cross-module event?

**Answer:** Consumers become coupled to the persistence model and lazy loading, mutable payloads are hard to control, and serialization errors or data leaks become likely. Using immutable snapshots protects module boundaries.

## Conclusion

A good business event in Spring Modulith communicates **essential business information** through a stable public contract. To keep implementation details out of events, design payloads as snapshots, place event types in the module's exposed API, use `PublishedEvents` to verify real events and their data, and validate record structure with an allowlist or architectural rules. When events are serialized or delivered to asynchronous consumers, add serialization and integration tests at the appropriate layers. Combining these checks with `ApplicationModules.verify()` in CI detects both dependency violations and event contract regressions before code moves to higher environments.

## References

- [Spring Modulith Reference — Fundamentals: Application modules and interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — PublishedEvents](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/PublishedEvents.html)
- [Java SE — Class.getRecordComponents()](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/Class.html#getRecordComponents())
- [Java SE — RecordComponent](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/reflect/RecordComponent.html)
