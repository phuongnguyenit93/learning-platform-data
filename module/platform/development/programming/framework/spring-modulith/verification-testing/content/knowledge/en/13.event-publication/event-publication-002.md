# Event Payload and Module Boundary

## 1. How Does an Event Payload Relate to Module Boundaries?

In a Spring Modulith application, an **event payload** is the data a module publishes when a business event occurs. For example, when a customer submits an order, the `checkout` module publishes `OrderSubmitted`; the `inventory` module receives the event to handle its own inventory logic.

A **module boundary** defines which types, services, and dependencies are allowed to cross that boundary. Because the receiving module usually needs to know the **Java type of the event**, the payload structure becomes part of the **public contract between modules**. If a payload contains entities, repositories, or internal types of the source module, the event can create invalid architectural dependencies even when two modules never call each other's services directly.

Example:

~~~java
// Avoid: OrderEntity is an internal type of checkout.
public record OrderSubmitted(OrderEntity order) {}
~~~

The `inventory` module is forced to understand `OrderEntity` in order to handle `OrderSubmitted`. Thus, an event meant to reduce coupling instead forces the receiving module to depend on the publishing module's persistence model.

A cleaner contract:

~~~java
// Prefer: publish only the facts the receiving module is allowed to use.
public record OrderSubmitted(UUID orderId, Instant occurredAt) {}
~~~

In another case, if `inventory` truly needs quantities and item codes to reserve stock, the payload can include immutable line items. The goal is not to make the event have **the fewest fields at all costs**, but to make the event **contain only the necessary, stable business facts valid for publication**.

In the **SPRING_MODULITH_VERIFICATION_TESTING** module, this topic supports verifying architecture with `ApplicationModules`, practicing `@ApplicationModuleTest`, testing events with transactions/databases, and establishing CI quality gates against regressions.

### Learning Objectives

After this lesson, you can:

1. Explain why an event payload is part of a module's API.
2. Design immutable payloads that do not leak entities or internal implementation objects.
3. Expose event types using `@NamedInterface` and restrict dependencies with `allowedDependencies`.
4. Distinguish compile-time Java dependencies from runtime event delivery.
5. Test event contracts, verify boundaries with `ApplicationModules.verify()`, and test event publication with `@ApplicationModuleTest`.
6. Account for compatibility, transactions, data, and cases where events must leave the process.

## 2. Four Elements of a Good Event Contract

| Element | Design question | Consequence if ignored |
| --- | --- | --- |
| **Business meaning** | What happened that the event describes? | Generic names or turning an event into a disguised command call. |
| **Public data** | Which fields is the receiving module allowed to know? | Leaking sensitive data or implementation details. |
| **Stable data types** | Do fields depend on internal entities/proxies/services? | Invalid module dependencies, lazy-loading errors, serialization difficulty. |
| **Time and version semantics** | What point in time does the event reflect; how do payload changes evolve? | Listeners misread state, consumers break when the event changes. |

In Spring Framework, `ApplicationEventPublisher.publishEvent(Object)` can publish a POJO or record; extending `ApplicationEvent` is not required. This mechanism delivers a **Java object** to listeners within the same application context. Spring Modulith adds the module model, testing support, event publication management, and related utilities; **it does not automatically guarantee that every published object has a boundary-compliant payload**.

A plain Java record is often well suited for describing an event:

- Properties reflect a **fact that has occurred**: `OrderSubmitted`, `PaymentReceived`.
- Fields have clear types: `UUID`, `String`, `int`, `BigDecimal`, `Instant`, or value objects belonging to the public API.
- It does not contain `JpaRepository`, `EntityManager`, `ApplicationContext`, services, ORM entities, sessions, or framework proxies.
- Lists and nested structures are copied or genuinely immutable; a `record` by itself only guarantees `final` **field references**, not the immutability of the objects those fields point to.
- Do not include personal data or business secrets in an event if consumers do not need them.

### Choosing ID, Snapshot, or Value Object?

| Payload shape | Suitable when | Watch out for |
| --- | --- | --- |
| **ID only**: `OrderSubmitted(UUID orderId)` | The receiving module needs an identifier to correlate its own data, or there is an appropriate public query API. | Do not implicitly allow the receiving module to access internal entities/repositories of the publishing module. |
| **Minimal snapshot**: ID, item codes, quantities, timestamp | The receiving module needs facts as of when the event occurred without calling back to the publishing module. | Facts may become stale relative to current state; choose fields carefully. |
| **Public value object** | Multiple consumers share a stable concept such as `Money`. | The value object must also belong to an exposed API; avoid pulling in an internal type graph. |
| **Direct entity/aggregate** | Almost never suitable for cross-module-boundary communication. | Leaks the persistence model, exposes mutable state, increases coupling and serialization risks. |

If you only pass an ID, yet consumers secretly query another module's tables or repositories to fetch data, the design still violates the boundary along the **data-read path**. Consider a small snapshot or a public query API and verify the corresponding dependency rules.

## 3. Example: Designing an Event API Between checkout and inventory

Assume the application has the root package `com.example.shop` and two modules `checkout` and `inventory` detected by Spring Modulith under the default package structure:

~~~text
com.example.shop
├── ShopApplication.java
├── checkout
│   ├── CheckoutService.java
│   ├── events
│   │   ├── OrderSubmitted.java
│   │   └── package-info.java
│   └── internal
│       ├── OrderEntity.java
│       └── OrderRepository.java
└── inventory
    ├── package-info.java
    └── StockReservationListener.java
~~~

Both `checkout.internal` and `checkout.events` sub-packages belong to the `checkout` module, but only `checkout.events` is intentionally exposed externally via a named interface. Under custom module-detection configurations, confirm the actual boundaries from the `ApplicationModules` model.

~~~mermaid
flowchart LR
    subgraph C["Module checkout"]
        CS["CheckoutService"]
        E["events.OrderSubmitted<br/>public contract"]
        I["internal.OrderEntity<br/>internal implementation"]
        CS -->|"publishEvent"| E
        CS --> I
    end
    subgraph V["Module inventory"]
        L["StockReservationListener"]
    end
    E -->|"allowed to import and listen"| L
~~~

The arrow from the public event to the listener represents the **payload-type usage relationship**. Publishing happens in `checkout`; Spring handles actual delivery. `inventory` does not need to import `checkout.internal.OrderEntity`.

### 3.1. Defining an Immutable Payload

File `checkout/events/OrderSubmitted.java`:

~~~java
package com.example.shop.checkout.events;

import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderSubmitted(
        UUID orderId,
        List<Line> lines,
        Instant occurredAt
) {
    public OrderSubmitted {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(lines, "lines");
        Objects.requireNonNull(occurredAt, "occurredAt");

        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain items");
        }
    }

    public record Line(String sku, int quantity) {
        public Line {
            if (sku == null || sku.isBlank()) {
                throw new IllegalArgumentException("sku must not be blank");
            }
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
        }
    }
}
~~~

Because `Line` is a record containing only `String` and `int`, combining it with `List.copyOf(lines)` prevents callers from mutating the list after the event is constructed. If elements are mutable objects, `List.copyOf` does **not** deep-copy those elements.

The three fields were chosen for specific reasons:

- `orderId`: lets consumers identify the order and prevent duplicate processing if a deduplication record is kept.
- `lines`: provides a snapshot of SKUs and quantities that `inventory` needs for its task, without containing `OrderLineEntity`.
- `occurredAt`: records when the business event was created, without implying when a consumer processed it.

If the system requires an independent event identifier, an `eventId` generated at the source can be added to support idempotency. Do not implicitly assume `orderId` always uniquely identifies a single publication: one order can emit multiple events across its lifecycle.

### 3.2. Exposing the Event Package as a Named Interface

File `checkout/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.checkout.events;
~~~

By default, Spring Modulith treats public types in the **module's base package** as the module API; types in sub-packages are normally implementation details unless exposed through a mechanism such as `@NamedInterface`. Do not equate the Java `public` keyword with "allowed across modules": a class can be `public` in Java while remaining outside the API permitted by Spring Modulith.

Declaring a named interface lets `inventory` use `OrderSubmitted` as a contract named `checkout :: events`, rather than widening access to all of `checkout`.

### 3.3. Publishing the Event from the Source Module's Business Logic

File `checkout/CheckoutService.java` (minimal example):

~~~java
package com.example.shop.checkout;

import com.example.shop.checkout.events.OrderSubmitted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

@Service
public class CheckoutService {

    private final ApplicationEventPublisher events;

    public CheckoutService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void submit(UUID orderId, List<OrderSubmitted.Line> lines) {
        // Real application: validate and persist the order within the transaction.
        var payload = new OrderSubmitted(orderId, lines, Instant.now());
        events.publishEvent(payload);
    }
}
~~~

This example demonstrates how to construct and publish the payload; order persistence has been omitted. In a real project, you need a repository, business rules, a transaction manager, and error handling suited to the runtime environment. Code outside the `checkout` module should not instantiate `OrderSubmitted` to pretend an order was submitted: the module owning the business capability must decide **when that fact is published**.

### 3.4. The Receiving Module Depends Only on the Event API

File `inventory/StockReservationListener.java`:

~~~java
package com.example.shop.inventory;

import com.example.shop.checkout.events.OrderSubmitted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class StockReservationListener {

    @ApplicationModuleListener
    void reserve(OrderSubmitted event) {
        for (OrderSubmitted.Line line : event.lines()) {
            // Real application: call inventory's internal logic/repository.
            System.out.printf("Reserve %s x %d%n",
                    line.sku(), line.quantity());
        }
    }
}
~~~

`@ApplicationModuleListener` in Spring Modulith provides transactional event listener semantics with asynchronous processing. This listener should update data managed by `inventory`, rather than borrowing repositories from `checkout`. At this point, `inventory` has an **intentional Java type dependency** on `checkout`'s event API, without depending on persistence details or internal services.

File `inventory/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "checkout :: events"
)
package com.example.shop.inventory;
~~~

This constraint allows `inventory` to depend on the `events` named interface of `checkout`. If `inventory` imports `checkout.internal.OrderRepository`, architectural verification must detect the violation. When a project declares custom module names, use the actual module name in `allowedDependencies`.

## 4. Distinguishing Statically Checked Boundaries from Runtime Contracts

**Static boundaries** verify which modules import which modules and whether imported types belong to a public API. **Runtime behavior** verifies whether a business call publishes the right payload and whether consumers handle it properly. Both must be tested.

| Question | Appropriate mechanism | What that mechanism does not prove |
| --- | --- | --- |
| Does `inventory` use internal classes from `checkout`? | `ApplicationModules.of(...).verify()` | Whether the event is published in a specific use case. |
| Does `checkout.submit(...)` publish the right `OrderSubmitted`? | `@ApplicationModuleTest` and `PublishedEvents` | Whether the `inventory` listener processes and commits successfully. |
| Is the payload immutable and valid? | Direct unit tests for record/validation | Whether the overall application dependency graph is valid. |
| Does the listener update inventory after commit? | Integration tests with transaction/database; `Scenario` can be used | Whether the contract stays compatible with out-of-JVM consumers across versions. |
| Can the payload be serialized/deserialized? | Serializer tests using real configuration | Whether event delivery is guaranteed exactly once. |

Even without any direct service call, `inventory` still depends on the `OrderSubmitted` class when declaring its listener parameter. That is a **compile-time dependency**. The goal is not to eliminate all dependencies, but to **constrain them to a verified public contract**.

### 4.1. Verifying Architecture with ApplicationModules

Example test placed in package `com.example.shop`:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void respectsPublishedEventApi() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This is an important quality gate for the `SPRING_MODULITH_VERIFICATION_TESTING` module: if a developer changes the listener to depend on `checkout.internal.OrderEntity`, the architecture test must fail under module API rules. However, `verify()` **does not directly evaluate the minimality, security, or business semantics of every payload field**; those criteria must be reviewed through design and dedicated tests.

### 4.2. Testing Published Events with @ApplicationModuleTest

Place the test in package `com.example.shop.checkout` so Spring Modulith infers the target module from the test location:

~~~java
package com.example.shop.checkout;

import com.example.shop.checkout.events.OrderSubmitted;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import java.util.List;
import java.util.UUID;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class CheckoutEventTests {

    @Autowired
    CheckoutService checkout;

    @Test
    void publishesPublicPayload(PublishedEvents events) {
        UUID id = UUID.randomUUID();
        var lines = List.of(new OrderSubmitted.Line("SKU-42", 2));

        checkout.submit(id, lines);

        assertThat(events.ofType(OrderSubmitted.class)
                .matching(OrderSubmitted::orderId, id))
                .singleElement()
                .satisfies(event -> {
                    assertThat(event.lines()).containsExactlyElementsOf(lines);
                    assertThat(event.occurredAt()).isNotNull();
                });
    }
}
~~~

This illustrative test verifies both the **event type** and the **payload data**, instead of only checking that `submit` does not throw an exception. To run in a real project, configure Spring Boot/Modulith, a transaction manager, and test data fixtures matching the use case implementation.

Tests targeting mutation are also useful:

~~~java
@Test
void eventCopiesLineList() {
    var original = new java.util.ArrayList<>(
            java.util.List.of(new OrderSubmitted.Line("SKU-42", 2)));
    var event = new OrderSubmitted(
            java.util.UUID.randomUUID(), original, java.time.Instant.now());

    original.clear();

    assertThat(event.lines()).hasSize(1);
    assertThatThrownBy(() -> event.lines().clear())
            .isInstanceOf(UnsupportedOperationException.class);
}
~~~

This is a **standalone test snippet**: place it in a test class with the appropriate JUnit/AssertJ imports (including `assertThatThrownBy`). It verifies that the list snapshot is unaffected after creating the event; it does not replace integration tests.

### 4.3. Testing Listeners and the Database

Assume `submit` persists order changes and then publishes an event inside a transaction:

1. A source-module test confirms `OrderSubmitted` is published with the right `orderId` and `lines`.
2. An integration test verifies that the transaction **actually commits**; if the transaction rolls back, default `AFTER_COMMIT` listeners do not run.
3. A receiving-module/integration test confirms inventory data changes according to the payload, with appropriate waiting if processed asynchronously.
4. Test scenarios where the event may be reprocessed to ensure inventory updates are **idempotent** when the system has retries or duplicate publications.

Distinguish standard `@EventListener` (which runs synchronously in the publishing thread by default) from `@TransactionalEventListener` (which defaults to `AFTER_COMMIT`); Spring Modulith's `@ApplicationModuleListener` also has transactional and asynchronous execution behavior. If a test opens a transaction that always rolls back at the end, expecting an after-commit listener to update the database is inappropriate. You can use Spring Modulith's `Scenario` testing support or wait on business conditions; avoid fixed `Thread.sleep`.

When using the **Event Publication Registry**, you can add tests for publication records and completion status for supported listeners. The registry helps track and reprocess events depending on storage configuration; **it does not automatically make the entire flow exactly-once**. Consumers still need to handle idempotency according to business requirements.

## 5. Common Boundary Violations

### 5.1. Putting a JPA Entity in the Payload

~~~java
// Wrong: the event exposes checkout's implementation to the receiving module.
public record OrderSubmitted(OrderEntity entity) {}
~~~

Consequence: coupling to the persistence model; risks exposing unloaded JPA associations, lazy proxies, or mutated entity state. If line items are needed, map them to `OrderSubmitted.Line` before publishing.

### 5.2. Using a Mutable Collection

~~~java
// Risk: the List can be modified elsewhere after publication.
public record OrderSubmitted(List<Line> lines) {}
~~~

A record only makes the `lines` reference final, not the list immutable. Copy defensively with `List.copyOf`; if elements are mutable, convert them into immutable value objects.

### 5.3. Overloaded Events with Too Much Data

~~~java
// Avoid publishing data that inventory does not need:
public record OrderSubmitted(
        UUID orderId,
        String customerPasswordHash,
        String internalFraudScore,
        List<OrderEntity> entities
) {}
~~~

The wider the payload, the greater the data exposure surface and contract-change cost. Sensitive, internal, or independently lifecycle-managed data should be excluded from the event unless essential to consumers.

### 5.4. Passing an ID and Then Accessing an Internal Repository

~~~java
// Flawed design: an inventory listener depends on checkout's private repository.
class StockReservationListener {
    // CheckoutOrderRepository is an internal type of the checkout module.
    CheckoutOrderRepository repository;
}
~~~

Putting an ID in the payload does not by itself guarantee a clean boundary. If consumers need facts stable as of publication time, consider a snapshot; if they must query the latest state, use an exposed query API and evaluate the coupling impact.

### 5.5. Confusing Events with Commands

`OrderSubmitted` describes a fact. `ReserveStockNow` is typically a request to perform an operation. A business event should be independent of how many consumers exist and what they will do. If you need a command with an immediate response or strict consistency guarantees, evaluate whether a synchronous business API call is more appropriate than an asynchronous event.

## 6. Payload Contracts Over Time: Versioning and Compatibility

Because a payload is an API, modifying it can affect every module compiling against it or reading persisted events. For example, changing:

~~~java
public record OrderSubmitted(UUID orderId, Instant occurredAt) {}
~~~

into:

~~~java
public record OrderSubmitted(
        UUID orderId,
        Instant occurredAt,
        String salesChannel
) {}
~~~

Adding a field to a Java record changes its canonical constructor; callers invoking `new OrderSubmitted(id, at)` may fail to compile unless a compatible constructor is provided. For persisted events or events sent to a message broker, changes can also break serialization/deserialization and schemas in consumers running different versions.

To manage contract evolution:

1. Identify all consumers and the fields they actually read before modifying an event type.
2. Consider a compatibility constructor when changing only the Java API and doing so is valid for the business domain.
3. For major semantic changes, consider a new event such as `OrderSubmittedV2` along with a consumer migration plan.
4. When persisting or sending events out-of-process, test round-trip serialization using the actual serializer, type-mapping configuration, and schema version.
5. Add `eventId` or `schemaVersion` fields **when there is a clear requirement**, rather than assuming Spring Modulith generates and manages those fields by default for every POJO event.

### How Do Internal Events Differ from Integration Events?

An `ApplicationEvent` in a Spring context can pass a Java object to listeners in the same JVM without JSON formatting. Once a payload is written to a registry, broker, file store, or external API, serialization constraints, versioning, and event replayability become much more critical.

Architectural boundaries between modules and process boundaries are two separate concerns:

| Level | What to verify |
| --- | --- |
| **Between modules in one application** | Event type is exposed via a proper named interface; receiving modules do not import internal implementations. |
| **Across transactions/databases** | Commit timing, rollback possibilities, data snapshots, retries, and idempotency. |
| **To brokers/external systems** | Serialization format, schema compatibility, event identifiers, security policies, and version-independent consumers. |

Do not assume that because Spring dispatches a POJO internally without error, the payload is automatically suitable for Kafka, RabbitMQ, or long-term storage. Externalizing an event is a separate architectural decision and configuration.

## 7. Integrating Payload and Boundary Verification into CI

An appropriate quality gate for the verification/testing module should run at least the following test groups:

| Test group | When does it fail? | Protection value |
| --- | --- | --- |
| **Architecture test**: `ApplicationModules.verify()` | A receiving module imports `internal` types, introduces a cycle, or violates `allowedDependencies`. | Prevents module boundary erosion. |
| **Event publication test**: `@ApplicationModuleTest` + `PublishedEvents` | A use case fails to publish the event, publishes the wrong type, or emits the wrong payload. | Keeps the source business contract stable. |
| **Payload unit test** | A collection is mutated unexpectedly, or invalid data enters the event. | Preserves immutability and basic invariants. |
| **Transaction/database integration test** | A listener fails to run after commit, updates data incorrectly, or lacks idempotency. | Catches module-and-database coordination bugs. |
| **Serialization/compatibility test** (if applicable) | Persisted/sent events cannot be read by expected serializer/consumer versions. | Reduces regressions during contract upgrades. |

Integrate these tests into the standard CI test task and configure the job to fail on test failures. For instance, Gradle projects typically run `./gradlew test`, while Maven projects may run `./mvnw test` if using Maven Wrapper. These are quality-gate recommendations and do not assume every project uses the exact same tooling or setup.

Note: **No single `verify()` call is sufficient to validate business correctness, payload security, transactions, and version compatibility**. Static boundary analysis must be combined with behavioral and context-appropriate integration tests.

## 8. Scenario Exercise

An application has three modules: `sales`, `shipment`, and `analytics`. A developer creates an event:

~~~java
// com.example.shop.sales.events.OrderPaid
public record OrderPaid(
        SalesOrderEntity order,
        List<PaymentEntity> payments
) {}
~~~

`shipment` only needs `orderId` and the confirmed shipping address; `analytics` only needs the order amount, currency, and payment timestamp.

**Questions:**

1. Why is the payload above a poor choice for module boundaries?
2. Which fields should be published?
3. Is `ApplicationModules.verify()` alone enough to confirm `shipment` processes it properly?
4. If consumers run after commit and support retries, what additional requirement is needed?

**Suggested Answers:**

1. `SalesOrderEntity` and `PaymentEntity` are internal persistence types; consumers are forced to understand the storage model and risk reading mutable/lazy state.
2. You can use an immutable event containing `orderId`, the required address snapshot, `totalAmount`, `currency`, and `paidAt`. Consider the sensitivity of the address; if the two consumers have very different access requirements, consider splitting contracts or publishing only what each consumer truly needs.
3. No. `verify()` checks dependency relationships; you need event publication tests and integration tests observing outcomes in `shipment`.
4. There should be an event identification mechanism and safe duplicate handling (idempotency), post-commit tests, and verification that data is not updated multiple times by the same event.

## 9. Design and Testing Checklist

- [ ] The event describes a business fact that occurred, with a clear name and timestamp meaning.
- [ ] The payload contains only fields meant to be public; exclude entities, repositories, services, and unnecessary sensitive data.
- [ ] Nested types belong to the public API; collections are copied and elements are designed to be immutable.
- [ ] The event package is exposed via the base package API or `@NamedInterface` when needed.
- [ ] Receiving modules depend only on allowed APIs, and `allowedDependencies` is declared accurately.
- [ ] `ApplicationModules.verify()` runs in tests/CI to catch invalid dependencies.
- [ ] `@ApplicationModuleTest` or equivalent tests verify the event type, payload, and publishing context.
- [ ] If the event involves transactions, databases, the registry, or async listeners, commit behavior and idempotency are tested.
- [ ] If the event is persisted or sent out-of-process, serialization and version compatibility are tested.

**Conclusion:** An event enables healthy collaboration between modules when its payload represents an **intentionally published business contract**. Design suitable records/value objects, restrict dependencies with named interfaces and module rules, and combine architectural tests with behavioral tests so boundaries remain protected across every code change.
