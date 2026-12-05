# Bringing Dependency Cycles to Light

During **Refactoring an existing app**, a long-lived monolithic application may continue running smoothly even while business areas depend on each other in circles. Once those areas are separated into application modules, dependency cycles become barriers to making changes, testing independently, and clarifying data ownership.

This lesson sits within **SPRING_MODULITH_VERIFICATION_TESTING**: using `ApplicationModules` to verify Spring Modulith architectural boundaries, trace invalid dependencies, and protect refactoring outcomes with Java/JUnit and CI quality gates. The focus is on **detecting and resolving dependency cycles in existing code**, not redesigning the entire system from scratch.

**After this lesson, you can:**

- Distinguish **inter-module** dependency cycles from Spring bean initialization cycles or Maven/Gradle project cycles.
- Write a JUnit 5 test that surfaces existing dependency cycles as a reproducible failure.
- Read the dependency graph, trace the cyclic path, and choose an edge to cut based on business semantics.
- Refactor using events or an orchestration module, then verify architecture, data, integration, and CI.

## 1. Identify dependency cycles in a legacy monolith

Suppose a retail application has three business areas:

- `orders` creates and manages orders.
- `inventory` checks, reserves, and ships stock.
- `billing` evaluates and records payments.

After years of adding features, classes in `orders` directly call types from `inventory`; `inventory` needs types from `billing`; and `billing` uses types from `orders`. The static dependency graph becomes:

```mermaid
flowchart LR
    O["orders"] --> I["inventory"]
    I --> B["billing"]
    B --> O
```

The chain `orders → inventory → billing → orders` is a **directed cycle**: starting from one module, following dependency edges, and returning to that same module. A few imports or method signatures suffice to form a cycle; an infinite call loop at runtime is not required.

Common maintenance symptoms:

1. Modifying `Order`'s structure forces both warehouse and billing code to recompile and update.
2. Testing a small feature requires standing up numerous Spring beans from other modules.
3. No one can clearly say which module owns a business rule or data model.
4. Multiple `*Helper` or `*Util` classes—or calls into `internal` packages—keep popping up to dodge API design.

Distinguish three distinct problem levels:

| Symptom | Detection level | Meaning |
| --- | --- | --- |
| `orders → inventory → billing → orders` | Package/module dependency graph | Architectural cycle that Spring Modulith should expose |
| Bean A injects B and B injects A | Spring application context creation | Bean creation cycle; can prevent startup |
| Maven module A depends on B and B on A | Build tool | Project/artifact-level cycle; different from business modules in one app |

**Key point:** Successful application startup does not prove the architecture is free of dependency cycles. That is why we need a structural test running on compiled source code.

## 2. Define module boundaries before measuring dependencies

Spring Modulith needs to know where application modules live. Under the default layout, direct sub-packages under the application's root package are treated as candidate application modules.

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── OrderService.java
│   └── internal/
├── inventory/
│   ├── InventoryService.java
│   └── internal/
└── billing/
    ├── BillingService.java
    └── internal/
```

`ShopApplication` resides in `com.acme.shop`, the root class annotated with `@SpringBootApplication`. With this layout, `orders`, `inventory`, and `billing` are the three modules to verify. Module names in the example come from package names; module detection can be customized in real projects.

A module is not synonymous with a separate Maven library, nor does it require a Java Platform Module System `module-info.java`. Spring Modulith models **business modules within a single Spring Boot application**.

Before writing tests, settle three questions:

- **Where are the boundaries?** For instance, `com.acme.shop.inventory` is a module, while `com.acme.shop.inventory.internal` is its internal implementation.
- **Which APIs are allowed externally?** By default, public types in a module's root package form its API; internal sub-packages do not automatically become public APIs for other modules. Named interfaces can be declared when needed.
- **Which relationships have genuine business meaning?** Logging a dependency for review is different from assuming every import must be deleted.

Do not begin by dumping offending classes into a `common` package. That makes graphs look simpler while blurring business ownership.

## 3. Reproduce a dependency cycle with Java references

We can represent the cycle from section 1 using types alone. The snippets below are three separate files in their respective packages; they illustrate **compile-time dependencies** without creating a Spring bean injection cycle.

**`orders/OrderQuote.java`**

```java
package com.acme.shop.orders;

import com.acme.shop.inventory.StockSnapshot;

public record OrderQuote(StockSnapshot stock) {
}
```

**`inventory/StockSnapshot.java`**

```java
package com.acme.shop.inventory;

import com.acme.shop.billing.CreditDecision;

public record StockSnapshot(CreditDecision creditDecision) {
}
```

**`billing/CreditDecision.java`**

```java
package com.acme.shop.billing;

import com.acme.shop.orders.OrderQuote;

public final class CreditDecision {

    public boolean canCharge(OrderQuote quote) {
        return quote != null;
    }
}
```

Reading as **module owning the class → module owning the referenced type**:

| Source class | Referenced type | Graph edge |
| --- | --- | --- |
| `OrderQuote` | `StockSnapshot` | `orders → inventory` |
| `StockSnapshot` | `CreditDecision` | `inventory → billing` |
| `CreditDecision` | `OrderQuote` | `billing → orders` |

These three classes compile because Java allows cross-referencing types within the same project. They never need to be instantiated to form an architectural cycle. In real projects, dependency edges can also arise through constructor parameters, method return types, annotations, interface implementations, or calls to classes in other modules.

This is why type-and-package graph analysis is necessary. Simply running the app and watching logs gives no guarantee of catching such type reference chains.

## 4. Turn architecture into a JUnit 5 test

Create a test in `src/test/java/com/acme/shop/ArchitectureVerificationTests.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTests {

    @Test
    void verifiesApplicationModuleBoundaries() {
        ApplicationModules
                .of(ShopApplication.class)
                .verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model from the application. `verify()` checks architectural rules supported by Spring Modulith, including **absence of dependency cycles between application modules**, valid access through module APIs, and declared dependency restrictions.

If using Maven and Spring Modulith test support is not yet declared, a typical dependency is:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

The dependency version should be managed alongside the project's compatible Spring Boot/Spring Modulith BOM. This architecture test uses JUnit directly; it **does not need** `@SpringBootTest`, does not boot the full Spring context, and needs no database connection to detect static dependency cycles.

Running this test on the code state in section 3 is expected to be **red**: `verify()` detects the dependency cycle. Once refactored, the test must turn **green**. Keep this test in the repository so new cycles cannot silently creep back in.

## 5. Read failures by graph, not just error lines

Exact violation messages may vary across Spring Modulith versions and analyzed codebases. When `verify()` fails, extract three facts:

1. **Participating modules:** e.g., `orders`, `inventory`, `billing`.
2. **Direction of each edge:** which module knows types or APIs of which other module.
3. **Code evidence:** the exact imports, method signatures, fields, or calls forming each edge.

You can use a simple trace table in pull requests:

| Edge | Code evidence | Question to answer |
| --- | --- | --- |
| `orders → inventory` | `OrderQuote` holds `StockSnapshot` | Does ordering truly need the full warehouse model or just a confirmation result? |
| `inventory → billing` | `StockSnapshot` holds `CreditDecision` | Does credit evaluation really belong in inventory? |
| `billing → orders` | `CreditDecision` takes `OrderQuote` | Does billing need the full order object or a minimal snapshot? |

The right order is **module → Java types → business need**. IDE "Find Usages" or source-tree import searches help, though you must also check signatures, inheritance, annotations, and indirect dependencies that raw import lines omit.

Do not fix errors simply by renaming packages. Confirm which edge disappeared after changes by re-running `ApplicationModules.verify()`. Also never confuse architectural check results with business test results: a cycle-free graph can still have transaction or data bugs.

If the test reports both illegal `internal` access and cycles simultaneously, handle each violation according to its meaning. Promoting an internal type to public API does not automatically break a cycle.

## 6. Choose which edge to cut based on ownership and consistency

A three-edge cycle does not require deleting all three edges; graph-theoretically, **cutting at least one appropriate edge** eliminates the cycle. The harder question is which edge to cut while protecting correct business behavior.

Before editing, write down the order-placement flow's contract:

- **Who owns the data?** `orders` owns orders, `inventory` owns stock levels and reservations, `billing` owns payment decisions.
- **Is the result needed immediately?** If orders cannot be accepted when out of stock, reserving stock may need to complete synchronously before finalizing the order.
- **Is post-commit processing acceptable?** If an order enters `PENDING` before warehouse confirmation, asynchronous events may fit.
- **How many flows use this edge?** Sometimes a type is over-reused, and replacing it with a small DTO or narrow contract reduces blast radius.

Two practical refactoring directions:

| Business constraint | Edge-cutting direction | What must be tested |
| --- | --- | --- |
| Warehouse can process after order creation | `orders` publishes event, `inventory` consumes it | Event published, post-commit execution, duplicate/error handling |
| Stock must be confirmed before completing order | Move orchestration into `checkout` module depending on `orders` and `inventory` | Call order, rollback/compensation, out-of-stock outcome |

You can also cut `billing → orders` by replacing passing the entire `OrderQuote` with immutable data under an appropriate contract. However, simply moving types into `shared` to get green tests usually creates extra coupling without answering who owns the data model.

**Never use `@ApplicationModule(allowedDependencies = …)` to "fix" a cycle.** That annotation adds restrictions on **which edges are allowed to exist**; it does not remove an existing edge. Keep dependency declarations consistent after redesigning the flow.

## 7. Cut `orders → inventory` with a domain event when appropriate

Suppose the business accepts an order waiting on warehouse processing. Instead of `orders` holding or directly calling `StockSnapshot`/`InventoryService`, `orders` emits an event describing a business fact. `inventory` subscribes and reserves stock.

**Step 1 — Publish the event in `orders`.** Place the event in the module's API so other modules can consume it.

```java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {
}
```

**Step 2 — Publish the event within the order-creation transaction.**

```java
package com.acme.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public UUID place() {
        UUID orderId = UUID.randomUUID();

        // In a real application: persist the order in PENDING state
        // through the repository belonging to the orders module.
        events.publishEvent(new OrderPlaced(orderId));

        return orderId;
    }
}
```

**Step 3 — `inventory` receives the event.**

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.OrderPlaced;
import java.util.UUID;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;
import org.springframework.stereotype.Service;

@Component
class ReserveStockOnOrderPlaced {

    private final InventoryService inventory;

    ReserveStockOnOrderPlaced(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        inventory.reserve(event.orderId());
    }
}

@Service
class InventoryService {

    void reserve(UUID orderId) {
        // In a real application: record the reservation by orderId,
        // check stock, and ensure idempotent duplicate handling.
    }
}
```

The example above is an **architectural flow skeleton**: persisting orders and reservations must be implemented against the actual data model. `@ApplicationModuleListener` provides Spring Modulith's transactional event listener model, typically running asynchronously after the publishing transaction commits. It does not turn stock reservation into a synchronous operation with immediate return results.

When taking this approach, you must **remove the old `orders → inventory` references**, including signatures like `OrderQuote(StockSnapshot)` in section 3 if they remain. Simply adding an event listener while leaving old imports intact keeps the cycle alive.

The target graph becomes:

```mermaid
flowchart LR
    I["inventory"] --> B["billing"]
    B --> O["orders"]
    I --> O
```

Now `inventory` knows `orders`'s event API, while `orders` knows nothing about `inventory`'s implementation. The `orders → inventory` edge has been cut; no path returns to its starting point in the graph above.

When using events in real systems, agree explicitly on rules: the order stays `PENDING` until warehouse processing completes; event handlers must be **idempotent** by business ID; failed events need retry/recovery strategies; status-reading flows must tolerate eventual consistency. Never replace a mandatory synchronous operation with an event solely to turn architecture tests green.

## 8. When synchronous behavior is required: extract orchestration from business modules

For the rule "an order may be created only after stock reservation succeeds," synchronous execution may be a strict contract. One option is moving orchestration to a dedicated `checkout` module:

```text
checkout ──────> inventory ──────> billing ──────> orders
    │                                          ▲
    └──────────────────────────────────────────┘
```

`checkout` calls `inventory`'s public API to reserve stock, then calls `orders`'s public API to create the order. `orders` does not call back into `inventory`. `inventory` and `billing` retain only confirmed necessary relationships; **no module depends back on `checkout`**.

You can visualize orchestration with the following Java pseudocode, where `InventoryApi` and `OrdersApi` are public contracts owned by their respective modules:

```java
@Service
public class CheckoutService {

    private final InventoryApi inventory;
    private final OrdersApi orders;

    public CheckoutService(InventoryApi inventory, OrdersApi orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    public OrderId checkout(CheckoutCommand command) {
        inventory.reserve(command.sku(), command.quantity());
        return orders.create(command.customerId(), command.sku());
    }
}
```

`InventoryApi`, `OrdersApi`, `OrderId`, and `CheckoutCommand` here are **illustrative contracts** that must be defined per the project's domain before compiling. This code illustrates orchestration dependency direction without promising distributed transactions or rollback policies. In real systems, define clear rules to undo reservations if order creation fails, and test failure branches.

Whether using events or orchestration, the general rule holds: **an orchestrating use-case module may depend on business modules, but business modules must not know about their orchestrator**.

## 9. Lock refactoring results with architecture, module, and integration tests

After modifying code, re-run `ArchitectureVerificationTests`. That directly checks the cycle is gone. Next, test behavior because changing dependency direction often alters transactions, events, or execution order.

For the event-based refactoring in section 7, create `src/test/java/com/acme/shop/orders/OrdersModuleTests.java`:

```java
package com.acme.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersModuleTests {

    @Autowired
    OrderService orders;

    @Test
    void publishesOrderPlaced(PublishedEvents publishedEvents) {
        UUID id = orders.place();

        assertThat(publishedEvents.ofType(OrderPlaced.class))
                .anySatisfy(event ->
                        assertThat(event.orderId()).isEqualTo(id));
    }
}
```

`@ApplicationModuleTest` bootstraps module scope based on the test class's package. By default, it focuses on testing the module under inspection; wider modes can be selected when a test genuinely requires dependent modules.

For instance, an `inventory` test might use:

```java
package com.acme.shop.inventory;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class InventoryPersistenceTests {

    @Autowired InventoryService inventory;
    @Autowired ReservationRepository reservations;

    @Test
    void persistsReservation() {
        UUID orderId = UUID.randomUUID();

        inventory.reserve(orderId);

        assertThat(reservations.existsByOrderId(orderId)).isTrue();
    }
}
```

The second test assumes the project has `ReservationRepository` and a reservation-writing implementation; adapt to real entities/repositories. `DIRECT_DEPENDENCIES` also starts directly depended-upon modules, useful when that collaboration is part of the test scope. If reservation logic runs standalone, stick to the default mode to minimize fixtures and encourage clean module APIs.

The following test matrix prevents missing regressions:

| Verification layer | Scenarios to cover | Passing criteria |
| --- | --- | --- |
| Architecture | Run `ApplicationModules.verify()` | Zero cycles or API / allowed-dependency violations |
| Publisher | Placing order emits one `OrderPlaced` with right ID | `PublishedEvents` captures expected event |
| Database | Successful reservation, insufficient stock, duplicate `orderId` | Reservations and transactions behave as expected; retries do not duplicate |
| Listener/integration | Publish event then observe post-commit data | Event handled, final state right, reasonable timeout |
| Failure flows | Listener fails, republish, compensation or retry | No lost business state; error status/notifications handleable |

Because `@ApplicationModuleListener` may execute asynchronously, end-to-end integration tests should **await the business condition within a bounded timeout** rather than using a fixed `Thread.sleep(...)`. Never assume events finished the instant `orders.place()` returns. For transactional tests, note especially that auto-rolling-back tests can prevent "after-commit" listeners from firing properly.

## 10. Turn verification into a CI quality gate

Architecture tests only prevent regressions when executed consistently. Include them in the JUnit suite run on pull requests. Example Maven command:

```bash
./mvnw -B -Dtest=ArchitectureVerificationTests test
```

On Gradle, filter the corresponding test class:

```bash
./gradlew test --tests "*ArchitectureVerificationTests"
```

Example GitHub Actions step for a Maven Wrapper project:

```yaml
- name: Verify Spring Modulith boundaries
  run: ./mvnw -B -Dtest=ArchitectureVerificationTests test
```

These commands are **templates**—match them to your build tool, sub-module paths, and existing CI test pipeline. A solid quality gate typically has two tiers:

1. **Fast architecture gate:** runs JUnit `ApplicationModules.verify()` on every pull request. Any new cycle or dependency violating module interfaces fails the build.
2. **Behavior gate:** runs module tests, database tests, and integration tests to catch regressions after modifying inter-module communication.

For legacy apps with pre-existing cycles, start by recording violation evidence and defining a clearly scoped refactoring change. Once fixed and green, enable the mandatory gate for subsequent changes. Avoid disabling `verify()` across the whole app just to make pipelines green; doing so makes dependency cycles invisible again.

If the project declares `@ApplicationModule(allowedDependencies = ...)`, update those lists to match **the post-refactoring target graph**. Dependency allowlists provide preventive value, though they do not replace cycle verification.

## 11. Checklist and self-assessment exercise

Use this checklist when reviewing a legacy application refactoring pull request:

- [ ] Identified the root package and exact application module names recognized by Spring Modulith.
- [ ] Produced a pre-refactoring graph with at least one closed cycle and Java evidence for each edge.
- [ ] Created a JUnit `ApplicationModules.of(...).verify()` test reproducing the failure before fixing.
- [ ] Distinguished module dependency violations from Spring bean creation failures and build-tool dependency errors.
- [ ] Identified data-owning modules, synchronous/asynchronous requirements, and which edge to cut.
- [ ] **Removed old Java references** causing the cycle rather than merely adding events, renaming packages, or loosening `allowedDependencies`.
- [ ] Produced a post-refactoring graph; re-ran the architecture test and observed green.
- [ ] Wrote `@ApplicationModuleTest` tests for the new contract, including event payloads or orchestration APIs.
- [ ] Wrote database, retry/idempotency, or rollback/compensation tests matching transaction semantics.
- [ ] CI enforces both the architecture gate and required behavioral tests on pull requests.

**30–45 minute exercise:** In a sample app containing `orders`, `inventory`, and `billing`, implement the three illustrative types from section 3. Write the JUnit test from section 4 and confirm it fails with the `orders → inventory → billing → orders` cycle. Next, remove the `orders → inventory` reference, have `orders` publish `OrderPlaced`, and have `inventory` consume the event as in section 7. Re-run the architecture test, write a `PublishedEvents` test, and explain why the new design does not require `orders` to call back into inventory.

**Completion criteria:** you can demonstrate **before and after** with two directed graphs; the architecture test transitions from red to green; the event test proves the new contract works; and the choice between events and orchestration is justified by business consistency needs. That provides concrete proof that the dependency cycle was brought to light and resolved, rather than hidden behind a package rename.
