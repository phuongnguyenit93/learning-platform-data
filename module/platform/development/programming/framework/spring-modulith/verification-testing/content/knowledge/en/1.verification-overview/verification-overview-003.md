# What Contracts Do Module Boundaries, Dependencies, and Events Represent?

In a Spring Modulith application, splitting source code into `orders`, `inventory`, or `payments` is only the first step. For business areas to evolve independently over time, a team must answer three questions clearly: **what a module exposes externally**, **which modules are allowed to depend on which**, and **when a domain event is published, what do the parties commit to**.

These three questions correspond to three groups of **architectural and integration contracts**. A contract is not necessarily a separate interface definition file: it is the set of rules, APIs, data, and behavioral expectations that modules agree to follow. Spring Modulith helps model and verify most structural contracts; module, event, database, and integration tests verify runtime contracts.

This lesson belongs to the **Introduction** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The topic focuses on using `ApplicationModules` and dependency rules to protect architectural boundaries, using `@ApplicationModuleTest` to test behavioral contracts, and integrating event, data, and integration checks into a **CI quality gate** to curb invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain how module boundaries are formed from **business ownership**, **public APIs**, and **internal details**.
2. Distinguish a call that is valid in Java from a **dependency that is valid architecturally**.
3. Use `@ApplicationModule`, `allowedDependencies`, and `@NamedInterface` when clarifying dependency rules in Spring Modulith.
4. Explain why **runtime event flow** can go from `orders` to `inventory` while **source-code dependency** goes from `inventory` to `orders`'s event contract.
5. Describe how an event contract covers **schema/payload**, **business meaning**, **publication timing**, **error handling**, and **duplicate-handling guarantees**.
6. Choose the appropriate verification for each contract and put those checks into CI.

## 2. What Are Contracts in a Modular Monolith?

Suppose an e-commerce application has three modules:

- `orders` owns creating and managing order status;
- `inventory` owns stock rules and stock reservation;
- `payments` owns payment requests and transaction status.

All modules run inside one Spring Boot application, potentially sharing a process and even the same database. Even so, the team wants an internal change in `inventory` not to force code changes in `orders`.

We can view contracts across three layers:

| Contract layer | Question to answer | Example |
|---|---|---|
| **Module boundary** | Which business capability does the module own? Which types/APIs may outsiders use? | `inventory` exposes `StockAvailability` and keeps `StockRepository` internal |
| **Dependency** | Which module may use another module's contract, and in which direction? | `inventory` may depend on `orders::events` but must not call `orders.internal` |
| **Event** | What happened, with what data is it announced, and how must consumers handle it? | `OrderPlaced(orderId, productId, quantity)` represents an accepted order |

The first two layers primarily describe **structure and dependency direction**; the third describes **communication and behavioral contracts**. They are closely related yet cannot replace one another.

> Example: using `inventory`'s proper public API may satisfy boundary rules, yet if `orders` is forbidden from depending on `inventory`, the call still violates the dependency contract. Conversely, an event with a public type and valid dependency can still be emitted at the wrong time or carry wrong data.

## 3. The First Contract: Module Boundaries and API Ownership

### 3.1. Packages Alone Do Not Create Strong Enough Boundaries

With Spring Modulith's default detection, direct subpackages beneath the application's root package typically represent application modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlacement.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── package-info.java
│   ├── StockAvailability.java
│   └── internal
│       ├── StockAvailabilityService.java
│       └── StockRepository.java
└── payments
    ├── PaymentFacade.java
    └── internal
        └── PaymentRepository.java
```

Under default detection conventions, each module's public interface consists of eligible types in the **module's root package**. Subpackages such as `inventory.internal` are treated as internal unless explicitly exposed via interface configuration.

Here is an important distinction between two visibility levels:

- **Java visibility:** a `public` type can be referenced by code in another package according to Java language rules.
- **Modulith API visibility:** the same `public` type can still belong to an **internal part** of an application module and must not be used by other modules.

Therefore, making `StockRepository` `public` so `orders` can import it **does not make the dependency valid**. The code may compile while architectural verification reports a violation.

### 3.2. API Contracts Should Be Narrow and Stable

For example, `inventory` wants to expose the ability to query available quantity without exposing its repository:

```java
package com.example.shop.inventory;

import java.util.UUID;

public interface StockAvailability {
    boolean hasAvailableQuantity(UUID productId, int quantity);
}
```

An implementation in `inventory.internal` can use inventory's own repository or service:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockAvailability;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
class StockAvailabilityService implements StockAvailability {

    private final StockRepository repository;

    StockAvailabilityService(StockRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean hasAvailableQuantity(UUID productId, int quantity) {
        if (quantity <= 0) {
            return false;
        }
        return repository.availableFor(productId) >= quantity;
    }
}
```

Here, `StockRepository` and `availableFor` represent internal parts of inventory; the example assumes they are implemented inside the `inventory` module. External callers should only see `StockAvailability`.

The benefit of this structure is that the inventory module can swap its repository, cache, or stock model while preserving the same public contract. However, a narrow API is only beneficial when its **semantic promise** is also clear: `hasAvailableQuantity(...)` is a point-in-time read check and does not guarantee stock remains available when the order is finalized. If reservation guarantees are needed, define a reservation use case with its own transaction and outcome.

### 3.3. Named Interfaces: Intentionally Exposing a Subpackage

Not every API has to live directly in the root package. For instance, `orders` may want to expose **events** from `orders.events` without exposing other subpackages.

In `com/example/shop/orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

This defines a **named interface** called `events` on the `orders` module. Other modules can reference types in this exposed interface according to configured rules. Declaring a named interface **does not make the whole module public** and does not automatically allow every module to use it when dependency restrictions apply.

Key contract decisions to clarify when exposing an API:

| Decision to make | Verification question |
|---|---|
| Ownership | Which module is responsible for changing the API? |
| Public scope | Only which types in the root package or named interfaces may be used? |
| Stability | Which consumers are affected by renaming a method, type, or parameter? |
| Business semantics | How are return values and failure conditions interpreted? |
| Verifiability | Are there tests describing the API and blocking internal references? |

## 4. The Second Contract: Dependencies Define Allowed Direction

Boundaries answer **"what may outsiders use?"**; dependency contracts answer **"who is allowed to use it, and in which direction?"**.

### 4.1. Reading Arrow Directions Correctly

Convention in the diagram below: `A --> B` means **code in A references types/APIs of B**.

```mermaid
flowchart LR
    Orders["orders"] --> InventoryAPI["inventory: public API"]
    Inventory["inventory"] --> OrdersEvents["orders::events"]
    OrdersEvents ~~~ Orders
```

If `orders` synchronously calls `inventory`'s `StockAvailability`, there is a dependency `orders -> inventory`. If `inventory` simultaneously uses `orders`'s `OrderPlaced`, there is a direction `inventory -> orders`. Combining both directions can create a **cyclic dependency between application modules**, which must be detected and addressed.

Thus, both sides must be designed together: **which APIs are exposed** and **which dependency directions are permitted**. A valid API alone does not guarantee a valid relationship between two modules.

### 4.2. Allow Only Truly Necessary Modules

Spring Modulith lets you restrict a module's dependencies using annotations on `package-info.java`.

For example, `inventory` is only allowed to reference the `orders::events` event interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.inventory;
```

This declaration expresses clear design intent:

- `inventory` may reference types belonging to the `events` named interface published by `orders`.
- `inventory` still cannot call `orders.internal.OrderRepository`.
- `inventory` also cannot arbitrarily call `payments` APIs if that dependency is not in the allowed list.

A configuration using only `allowedDependencies = "orders"` is broader, permitting dependencies on the `orders` module's public interface per module rules. When finer restriction is needed, `orders::events` makes the intent explicit.

**Note:** do not assume an empty `allowedDependencies` list intuitively means "forbid all dependencies." Follow the exact configuration semantics of the Spring Modulith version your project uses. What matters is keeping the declared contract list and scope intentional and test-verified.

### 4.3. What Can Become a Dependency?

A dependency does not appear only when code invokes a service method. One module can become coupled to another through:

- fields, constructor parameters, return types, or method parameters;
- implemented/extended interfaces, annotations, or types used in generics;
- the class of a domain event declared by a listener;
- static calls or direct references to a type in another module.

Example:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;

// This is an inventory dependency on the orders::events event contract.
class EventSignatureExample {
    void inspect(OrderPlaced event) {
        // Illustrative business handling.
    }
}
```

Even if `inventory` never calls `OrderPlacement`, declaring `OrderPlaced` in a method signature creates a **source-code dependency** on the `orders` module.

On the other hand, do not assume every indirect dependency via reflection, class names in strings, raw SQL, or infrastructure configuration is fully detected by a type scan. Teams still need code reviews and dedicated tests for boundaries beyond static tool visibility.

## 5. The Third Contract: Events as Business Announcements

An event typically describes **something that has happened in the business**, such as `OrderPlaced`, `PaymentApproved`, or `StockReserved`. An event contract consists of its **type**, **payload structure**, and **semantics**; it must also specify **when the producer emits it**, **what the consumer is responsible for**, and **how errors/duplicates are handled**.

### 5.1. An Event Is Not Just a Java Class

Consider an event exposed via `orders::events`:

```java
package com.example.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID productId,
        int quantity
) {}
```

The three fields need unambiguous meaning:

| Element | Commitment to clarify |
|---|---|
| `orderId` | Stable identifier of the accepted order; can serve as an idempotency key in consumers |
| `productId` | Product identifier per the shared contract; not a JPA entity from `orders` |
| `quantity` | Valid requested quantity in an agreed unit of measure |
| `OrderPlaced` name | Producer guarantees the event represents an order placement that met defined conditions |
| Emission timing | At which transaction step does the event appear? Has it committed yet? |
| Redelivery rules | What does the consumer do if it receives the same event multiple times? |

**Event names must match business reality.** If the call merely accepted a request that might still be rejected later, `OrderPlacementRequested` may be more accurate than `OrderPlaced`. If the order state has not committed yet, do not claim `OrderPlaced` guarantees a durably persisted order without corresponding transaction guarantees.

### 5.2. Choose Sufficient Data Without Leaking Internals

An event should carry the information consumers need to understand what happened rather than shipping the producer's entire aggregate or JPA entity. Passing an `OrderEntity` directly can couple consumers to table schemas, lazy loading, and internal domain details that become hard to change later.

Prefer small, immutable identifiers and values with long-term meaning. For instance, `OrderPlaced` only needs `orderId`, `productId`, and `quantity` if the inventory consumer reserves stock using those three fields. If an order has multiple line items, the contract must describe line-item lists and partial-handling behavior; the three-field record above only fits a **single-product order** case.

In systems requiring traceability and versioning, you can consider adding `eventId`, `occurredAt`, `schemaVersion`, or `correlationId`. Add these fields only with clear conventions on generation, usage, and consistency. There is no single default field set for all events.

### 5.3. Distinguishing Dependency Structure from Runtime Event Flow

Suppose `orders` publishes `OrderPlaced` and `inventory` subscribes to it. At runtime, the event flows from producer to consumer:

```mermaid
flowchart LR
    Producer["orders: publish OrderPlaced"] --> Bus["Spring Application Events"]
    Bus --> Consumer["inventory: handle OrderPlaced"]
    Consumer --> Stock[("Inventory data")]
```

Yet in **source code**, only `inventory` needs to know the `OrderPlaced` type exposed by `orders.events`. `orders` does not need to know how many listeners exist or which modules contain them:

```mermaid
flowchart LR
    Inventory["inventory (consumer code)"] --> Contract["orders::events / OrderPlaced"]
    Orders["orders (producer code)"] --> Contract
```

The two diagrams illustrate **two different relationships**:

- **Runtime data flow:** producer `orders` emits, consumer `inventory` receives.
- **Type dependency:** both producer and consumer reference the `OrderPlaced` contract owned by `orders`; between modules, there is a dependency from `inventory` to `orders::events`.

This is why event-driven communication often lets producers avoid calling consumers directly. Even so, **consumers still depend on the event's schema and semantics**. Events do not eliminate coupling; they shift coupling onto a contract that must be maintained.

## 6. Example Combining All Three Contracts in an Application

### 6.1. Producer Exposes Events via a Named Interface

API structure:

```text
orders/
  OrderPlacement.java             (use case)
  events/
    package-info.java             (@NamedInterface("events"))
    OrderPlaced.java              (event contract)
  internal/
    ...                           (orders data and implementation)
```

`OrderPlacement` illustrates input validation and event publication:

```java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacement {

    private final ApplicationEventPublisher events;

    public OrderPlacement(ApplicationEventPublisher events) {
        this.events = events;
    }

    public UUID place(UUID productId, int quantity) {
        if (productId == null || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order item");
        }

        UUID orderId = UUID.randomUUID();
        events.publishEvent(new OrderPlaced(orderId, productId, quantity));

        return orderId;
    }
}
```

The example above **intentionally illustrates only the event contract**: it does not yet save the order to a database and has no enclosing transaction. Here `OrderPlaced` should be understood as "the example request was accepted and the event was published," not proof that the order committed. In a real application, the producer must explicitly define order state, emission timing, and transaction boundaries per business rules.

### 6.2. Consumer Receives Only the Allowed Event Interface

`inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.inventory;
```

Minimal synchronous listener:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class ReserveStockOnOrderPlaced {

    private final StockReservationService reservations;

    ReserveStockOnOrderPlaced(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @EventListener
    void on(OrderPlaced event) {
        reservations.reserve(
            event.orderId(),
            event.productId(),
            event.quantity()
        );
    }
}
```

`StockReservationService` above is a placeholder internal service of `inventory` responsible for enforcing stock reservation rules. It must be implemented and tested in a real application.

With standard `@EventListener`, the listener executes synchronously under default Spring Events behavior; listener exceptions can affect the producer call. That pattern is helpful for understanding basic flow, though it does not cover post-commit, asynchronous, or retry requirements of many systems.

### 6.3. When Post-Commit Handling and Transaction Separation Are Needed

Spring Modulith supports `@ApplicationModuleListener` to conveniently declare listeners using a transactional, asynchronous module event model. For example, replacing `@EventListener` with:

```java
@org.springframework.modulith.events.ApplicationModuleListener
void on(OrderPlaced event) {
    reservations.reserve(
        event.orderId(),
        event.productId(),
        event.quantity()
    );
}
```

This replacement **illustrates only the annotation syntax**. When using a listener that depends on post-commit transaction behavior, the producer must publish the event inside an active transaction and the application must have a transaction manager configured. The `OrderPlacement.place(...)` sample above does not start such a transaction; therefore you cannot simply swap annotations and expect identical execution.

If the publisher persists orders to a database, a production model usually specifies:

1. The order is saved within `orders`'s transaction.
2. The event is published within that transaction per the chosen semantics.
3. The consumer processes only at the designed point, such as after commit.
4. If the consumer fails, the system follows an appropriate policy for tracking incomplete publications, retries, idempotency, or compensation.

Spring Modulith provides event publication management to track and reprocess events in suitable configurations; however, **end-to-end reliability** also depends on the event publication registry, persistence store, transaction configuration, retry handling, and consumer logic. One annotation alone does not create an "exactly once" guarantee.

## 7. How Do Contracts Evolve Over Time?

A shared contract is a commitment to consumers. Internal module changes can happen fairly freely; changes to public APIs, dependency policies, or event schemas require compatibility consideration.

| Change | Who is affected? | What to verify |
|---|---|---|
| Changing internal `StockRepository` implementation | Primarily `inventory` | Module and database tests; outsiders should not depend on the repository |
| Renaming or deleting `StockAvailability` | Modules using inventory's API | Locate valid consumers, update in sync, run tests and `verify()` |
| Adding a dependency from `inventory` to `payments` | Architecture and dependency direction | Review business ownership, `allowedDependencies`, and cycle risk |
| Changing `OrderPlaced.quantity` type or meaning | All consumers of `orders::events` | Contract tests, migrations, and compatibility with persisted/replayed events |
| Moving publication from pre-commit to post-commit | Consumers and transaction consistency | Transaction tests, ordering, failures, and retries |
| Switching a listener from synchronous to asynchronous | Use cases, error handling, and result observation | Latency, eventual consistency, concurrency, and idempotency tests |

A change like **adding a new field to an event** may or may not be compatible depending on serialization technology, constructors/records, consumers, and versioning strategy. Never assume "adding a field" is always safe. For Java events passed in-JVM, changing a record/constructor signature can break consumer compilation; for persisted or brokered events, schema compatibility and historical payloads also matter.

**Practical principle:** versioning must follow where the event is actually consumed. In-JVM events, registry-persisted events, and Kafka-published events have different compatibility constraints; do not apply one versioning rule blindly to all of them.

## 8. Four Common Contract Violations

### Scenario A — Using an Internal Type Even Though Code Compiles

`orders` imports `inventory.internal.StockRepository`. This pierces `inventory`'s internal boundary even if the repository is `public` in Java.

**How to fix:** expose a public use case/API with clear semantics, or design an event flow if asynchronous communication fits requirements; do not expose the entire repository externally just to silence the check.

### Scenario B — Using a Valid API in the Wrong Dependency Direction

`orders` calls `inventory`'s public `StockAvailability`; at the same time, `inventory` consumes `OrderPlaced` and thus depends on `orders::events`. Each individual public API usage looks valid, yet together they create an `orders <-> inventory` cycle.

**How to fix:** reassess the business flow. If `orders` needs synchronous stock confirmation, consider coordinating in an appropriate orchestration module or restructuring contracts so no cycle forms. If asynchronous handling is acceptable, `orders` can emit events without calling back into `inventory`. Base the choice on data consistency, UX, and module ownership.

### Scenario C — Event Contract Violates Business Semantics

The producer publishes `OrderPlaced` before knowing whether the database write succeeded, whereas consumers treat it as a committed order. Name and schema are structurally valid, yet the **event semantics** are violated.

**How to fix:** align on which state the event represents and when it is emitted; configure transactions properly or use a differently named event like `OrderPlacementRequested` if that matches the actual state.

### Scenario D — Valid Event, Non-Idempotent Processing

`inventory` receives the same `OrderPlaced` twice and deducts stock twice. There is no broken architectural dependency and the event payload is valid, yet the consumer violates duplicate-handling requirements.

**How to fix:** define an idempotency key (e.g., `orderId` if one order corresponds uniquely to one stock reservation), storage constraints, and duplicate/concurrency test cases. Exact mechanics must account for multi-line orders, cancellations, retries, and reservation operations.

## 9. Verifying Each Contract with Spring Modulith

### 9.1. Verifying Modules and Dependencies

A JUnit test focused on structure:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test uses Spring Modulith's application module model to detect violations such as cyclic dependencies, internal references, or dependencies outside allowed rules.

**Scope of conclusion:** `verify()` enforces architectural rules over code/module models. It does not prove producers emit events accurately, consumers process them successfully, databases commit, or payloads carry valid business semantics. Those contracts require behavioral tests.

### 9.2. Testing Producer Contracts with @ApplicationModuleTest

A test for the `orders` module can verify that `OrderPlacement` publishes an event under the right conditions:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.example.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderEventContractTests {

    @Autowired OrderPlacement placement;

    @Test
    void publishesOrderPlacedWithExpectedPayload(PublishedEvents events) {
        UUID productId = UUID.randomUUID();

        UUID orderId = placement.place(productId, 2);

        assertThat(events.ofType(OrderPlaced.class))
            .singleElement()
            .satisfies(event -> {
                assertThat(event.orderId()).isEqualTo(orderId);
                assertThat(event.productId()).isEqualTo(productId);
                assertThat(event.quantity()).isEqualTo(2);
            });
    }

    @Test
    void rejectsInvalidQuantity() {
        assertThatThrownBy(
            () -> placement.place(UUID.randomUUID(), 0)
        ).isInstanceOf(IllegalArgumentException.class);
    }
}
```

This is a **producer** test in an example without persistence, using `PublishedEvents` to verify event emission. It **does not** guarantee a consumer processed the event or that the order was persisted in a database.

### 9.3. Testing Consumer Contracts and Transactions

For `inventory`, tests must verify the **business state change** after receiving the event rather than merely checking that a listener has an `on(OrderPlaced)` method. For example, verify:

- An event with `quantity = 2` reserves exactly two units (when stock is sufficient).
- Re-receiving an event with the same `orderId` does not create a duplicate reservation.
- Insufficient stock produces a rejection/pending outcome per the agreed contract.
- A failing listener that is retried does not leave data in a contradictory state.

If the listener is asynchronous, use Spring Modulith Test's `Scenario` to await **an observable outcome event or state**, avoiding `Thread.sleep(...)`. When JPA/SQL is involved, use a properly configured test database and consider Testcontainers to verify real transactions, constraints, and isolation.

A green producer test **does not replace** a consumer test; a consumer test with mocked repositories **does not prove** real database transaction behavior.

### 9.4. Contract and Evidence Matrix

| Contract to protect | Recommended check | Typical violation |
|---|---|---|
| Outsiders do not use internal packages | `ApplicationModules.verify()` | Importing `inventory.internal.*` |
| Dependencies follow valid direction, no cycles | `verify()` and `allowedDependencies` | `orders -> inventory -> orders` |
| Named interface exposes only intended parts | `verify()` plus API review | Consumer accessing outside `orders::events` |
| Producer emits event with valid payload | `@ApplicationModuleTest`, `PublishedEvents` | `OrderPlaced` has wrong `quantity` |
| Consumer handles event properly | Module/integration tests | Wrong or duplicate stock deduction |
| Transactions and data are consistent | Integration tests with appropriate DB | Wrong publish/commit order, partial writes |
| Cross-module flow works end-to-end | Integration/API tests | Order reports success when stock failed to reserve |
| Violations do not recur | Mandatory CI checks | PR adding invalid dependency gets merged |

## 10. Putting Contracts into the CI Quality Gate

A purely verbal contract is easily forgotten as a project grows. To sustain boundaries long-term, put architectural verification and behavioral testing into automated checks before merging code.

```mermaid
flowchart TD
    PR["Source code change / PR"]
    PR --> ARCH["Module + dependency verification<br/>ApplicationModules.verify()"]
    PR --> EVENT["Producer/consumer tests<br/>@ApplicationModuleTest"]
    PR --> DATA["Transaction / database / integration tests"]
    ARCH --> GATE{"All required checks pass?"}
    EVENT --> GATE
    DATA --> GATE
    GATE -->|Yes| PASS["Eligible for merge review"]
    GATE -->|No| FAIL["Block merge; fix violation or regression"]
```

When the project has the corresponding wrapper, these commands run tests configured in the test phase:

```bash
# Maven
./mvnw test

# Gradle
./gradlew test
```

Some projects separate integration tests into another phase or task; in that case, CI must execute that configured phase/task as well. Runners must have the database setup, Docker/Testcontainers, environment variables, and migrations needed by the tests. Never report the gate as passing if critical test groups were skipped.

When CI fails, remediation depends on which contract broke:

- **Red architecture test:** review public APIs, named interfaces, `allowedDependencies`, and dependency direction. Do not make tests pass by exposing every internal package.
- **Red event contract test:** review schema, payload data, publish timing, and event semantics.
- **Red database/consumer test:** review transactions, idempotency, constraints, retries, and post-failure state.

To better protect contracts, a pull request changing a public API or event schema should be reviewed from impacted consumers' perspectives, even when all existing tests remain green.

## 11. Practice Exercise: Define and Protect All Three Contracts

**Assignment:** build a minimal Spring Boot application with two modules `orders` and `inventory`, where `orders` publishes `OrderPlaced` and `inventory` receives the event and records a single stock reservation.

**Step 1 — Define boundaries.** List each module's ownership. Place `OrderPlaced` in `orders.events` and expose `@NamedInterface("events")`. Keep repositories and entities internal under `internal`.

**Step 2 — Declare dependencies.** In `inventory/package-info.java`, restrict dependencies to `orders::events`. Draw the arrow from consumer `inventory` to `orders`'s event type; contrast it with runtime event delivery direction.

**Step 3 — Intentionally violate boundaries.** Add a real type reference from `inventory` to `orders.internal.OrderRepository` (you may need to make the type Java-accessible to compile). Predict the `verify()` output, run the test, and fix it by removing the invalid dependency. Do not just add an unused import, as the compiler may strip it so it does not register as a dependency.

**Step 4 — Intentionally violate dependencies.** Have `inventory` reference a `payments` API if that module exists, while `allowedDependencies` still allows only `orders::events`. Inspect the error message and explain why "public API" alone is insufficient to permit a dependency.

**Step 5 — Test the producer.** Write an `@ApplicationModuleTest` for `orders` using `PublishedEvents`, asserting the event carries the right `orderId`, `productId`, and `quantity`; confirm invalid input is rejected.

**Step 6 — Test the consumer.** Write a test for `inventory` checking that one processing pass creates one reservation. Publish the same event a second time and assert the expected outcome per your idempotency policy. If a database is present, verify final data state.

**Step 7 — Verify transactions and CI.** For a post-commit listener, create a real transaction on the producer and observe consumer results after commit. Intentionally break an architecture or event test and confirm CI turns red; fix it and confirm CI passes.

**Deliverables:** module and dependency diagram, a well-defined event contract, at least one architecture test, one producer test, one consumer test, and evidence that the gate detects violations.

## 12. Review Questions

**1. Are module boundaries and dependencies the same contract?**

No. Boundaries define which APIs are public or internal; dependencies define which modules are allowed to use those APIs and in which direction. An API may be public while the current module is not allowed to depend on it.

**2. Why can `public class StockRepository` still be considered internal by Spring Modulith?**

Because Java visibility and application module boundaries are not identical. A type placed in an internal subpackage does not automatically become the module's public API just by adding the `public` modifier.

**3. If `orders` emits `OrderPlaced` and `inventory` listens, which way does the module dependency point?**

When `OrderPlaced` belongs to `orders::events`, `inventory` code references the contract inside `orders`, so the type dependency is `inventory -> orders::events`. Runtime notification flow goes from `orders` to `inventory`.

**4. What different problems do `@NamedInterface` and `allowedDependencies` solve?**

Named interfaces intentionally expose a part of a module's API; `allowedDependencies` limits which modules or named interfaces the current module may use. Together they establish explicit dependency contracts.

**5. If an event has the right type and is published once, does that guarantee successful processing?**

No. You must also consider transaction timing, listener configuration, consumer failures, retries, duplicate handling, and database state. Producer tests and consumer tests provide two different pieces of evidence.

**6. Why keep event contracts small and immutable?**

To reduce coupling to producer internal details, make breaking changes easier to spot, and give consumers a stable understanding of the data. Carrying only necessary IDs and fields also reduces the risk of leaking unnecessary data.

**7. Can architecture tests be dropped if all module/integration tests are green?**

No. Behavioral tests only verify outcomes of written scenarios; they do not substitute for checking boundaries and dependency directions with `ApplicationModules.verify()`.

## Conclusion

In Spring Modulith, a **module boundary** is a contract of ownership and exposed APIs; a **dependency** is a contract of which modules may reference another module's contracts; and an **event** is a contract of domain occurrences, payload data, timing, and processing expectations between producer and consumer. These three contracts must be designed together: use `@NamedInterface` and `allowedDependencies` to express intentional boundaries, `ApplicationModules.verify()` to verify structure, and `@ApplicationModuleTest` alongside event, database, and integration tests to verify behavior. Putting all checks into a **CI quality gate** helps catch both invalid dependencies and regressions as the application evolves.
