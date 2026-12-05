# Exploring the Model with ApplicationModules

> **Chapter:** Practice Project  
> **Learning Module:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying Spring Modulith architectural boundaries with `ApplicationModules` and inter-module dependency rules; combining `@ApplicationModuleTest`, event testing, database/integration testing, and CI quality gates to detect invalid dependencies and regressions.

## 1. Practice Goals and Expected Model

You are given a small Spring Boot application with three business areas: `inventory` (stock checking), `orders` (accepting and placing orders), and `billing` (receiving order-placed events). Your task in this lesson is **not to rewrite the entire sales functionality**, but to use `ApplicationModules` to answer with evidence:

1. How many **application modules** is Spring Modulith currently detecting?
2. Do the names and root packages of each module match `inventory`, `orders`, and `billing`?
3. Which module **statically depends** on which; where do events flow from and to?
4. Which types belong to a module's **public API**, and which belong to `internal`?
5. When an import violates a boundary, does `verify()` turn JUnit and CI red?
6. When architecture PASSes, does a module event test truly prove the published behavior?

**Target model**:

```mermaid
flowchart LR
    B["billing"] -->|"uses orders.OrderPlaced"| O["orders"]
    O -->|"uses inventory.StockAvailability"| I["inventory"]
```

This shows **Java type dependency direction**, not a business flow diagram. At runtime, `orders` **publishes** the event and `billing` **receives** it; therefore, the information flow is `orders → billing`, whereas the static dependency from importing `OrderPlaced` is `billing → orders`. Confusing these two arrows often leads to the false conclusion that the system has a cycle.

### Required Evidence to Submit

| Evidence | What Needs to Be Visible |
| --- | --- |
| `ApplicationModules` inspection output | Three modules, matching names and public packages |
| JUnit module-count test | Exactly three modules, no unintended fourth package |
| JUnit `verify()` | PASSes with valid design |
| Negative probe | A dependency into `internal` makes `verify()` FAIL |
| `@ApplicationModuleTest` | Service publishes `OrderPlaced` with accurate ID/payload |
| CI test report | Tests are executed; failures cause the build to FAIL |

Scope limitation: `ApplicationModules` is a **static architectural model**; a PASS result does not replace SQL, transaction, listener retry, or delivery semantics tests. Those areas are noted in the appropriate places so learners know which verification tools to use, without expanding this into a full-fledged billing project.

## 2. Preparing Three Modules with Clear Dependencies to Explore

Start from a Spring Boot project with JDK 21, Spring Modulith core, and test support matching your chosen Spring Boot version. JUnit Jupiter/AssertJ must be available via the test starter; the following examples assume you have configured Maven Wrapper `./mvnw` or a Gradle `test` task with JUnit Platform.

Place the startup class in the **root package** `com.example.shop`. Minimal layout:

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/
│       └── FixedStockAvailability.java
├── orders/
│   ├── PlaceOrderCommand.java
│   ├── OrderPlaced.java
│   └── OrderManagement.java
└── billing/
    └── internal/
        └── BillingEventListener.java

src/test/java/com/example/shop/
├── ModuleDiscoveryTest.java
├── ModuleArchitectureTest.java
└── orders/
    └── OrdersModuleEventTest.java
```

`src/main/java/com/example/shop/ShopApplication.java`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Under default module detection, direct subpackages of the package containing `ShopApplication` are application module candidates. Hence `com.example.shop.inventory`, `com.example.shop.orders`, and `com.example.shop.billing` are **three modules**, while `inventory.internal` lies **inside the inventory module**, rather than being a fourth application module.

### 2.1. `inventory` Module: Exposing Only One Port

`src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

public interface StockAvailability {

    boolean hasStock(String sku, int quantity);
}
```

`src/main/java/com/example/shop/inventory/internal/FixedStockAvailability.java`:

```java
package com.example.shop.inventory.internal;

import org.springframework.stereotype.Component;
import com.example.shop.inventory.StockAvailability;

@Component
public class FixedStockAvailability implements StockAvailability {

    @Override
    public boolean hasStock(String sku, int quantity) {
        return "SKU-001".equals(sku)
                && quantity > 0
                && quantity <= 10;
    }
}
```

The implementation is Java `public` so that the negative probe later can reference it. However, a `public class` **does not mean the type belongs to the Spring Modulith module's public API**; the `inventory.internal` package does not automatically become an exposed API.

### 2.2. `orders` Module: Using a Public Port and Publishing a Public Event

`src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId,
        String sku,
        int quantity
) {
    public PlaceOrderCommand {
        if (orderId == null || sku == null || sku.isBlank()
                || quantity <= 0) {
            throw new IllegalArgumentException("INVALID_ORDER");
        }
    }
}
```

`src/main/java/com/example/shop/orders/OrderPlaced.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String sku,
        int quantity
) {}
```

`src/main/java/com/example/shop/orders/OrderManagement.java`:

```java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import com.example.shop.inventory.StockAvailability;

@Service
public class OrderManagement {

    private final StockAvailability stock;
    private final ApplicationEventPublisher events;

    public OrderManagement(
            StockAvailability stock,
            ApplicationEventPublisher events) {
        this.stock = stock;
        this.events = events;
    }

    public OrderPlaced place(PlaceOrderCommand command) {
        if (!stock.hasStock(command.sku(), command.quantity())) {
            throw new IllegalStateException("OUT_OF_STOCK");
        }

        OrderPlaced placed = new OrderPlaced(
                UUID.randomUUID(),
                command.orderId(),
                command.sku(),
                command.quantity()
        );
        events.publishEvent(placed);
        return placed;
    }
}
```

There is only **one cross-module dependency** in `orders`: `StockAvailability` in the root package of `inventory`. At the model-exploration stage, this service does not need a database or transactions; those add no clarity to the structural questions being answered. It can be extended later to persist orders and verify transactions.

### 2.3. `billing` Module: Importing Only the Event Contract

`src/main/java/com/example/shop/billing/internal/BillingEventListener.java`:

```java
package com.example.shop.billing.internal;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import com.example.shop.orders.OrderPlaced;

@Component
public class BillingEventListener {

    private static final Logger log =
            LoggerFactory.getLogger(BillingEventListener.class);

    @EventListener
    public void on(OrderPlaced event) {
        // Demo only of a consumer for the public event contract.
        // Does not create a billing entry or receipt in the database yet.
        log.debug("Received order event={}, order={}",
                event.eventId(), event.orderId());
    }
}
```

The `billing` module statically depends on `orders` because it references `orders.OrderPlaced`. `orders` does **not** import `billing.internal.BillingEventListener`; instead, it publishes through Spring's `ApplicationEventPublisher`. Therefore, no cycle forms between the two modules.

**Clear limitation:** A logging listener is an example **sufficient to establish the dependency and observe the model**; it does not prove that the order was billed, nor does it prove exactly-once event delivery, JDBC commit, or idempotency. If your next goal is billing behavior, add a port/storage/transaction and verify it with a dedicated integration test.

## 3. Calling `ApplicationModules.of(...)` to Inspect the Model

You do not need to start a server, create schemas, or insert orders to explore the model from Java structure. The key entry point is:

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);
```

`ApplicationModules` models the application modules that Spring Modulith discovers from the application root. Initializing it does not execute business services. Use it early to inspect **what the framework actually sees**, rather than trusting a package diagram you drew by hand.

### 3.1. A JUnit Test Printing the Model for Visual Inspection

`src/test/java/com/example/shop/ModuleDiscoveryTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDiscoveryTest {

    @Test
    void printsTheApplicationModuleModel() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
    }
}
```

The test report/console will output a description for each module. The exact format depends on the Spring Modulith version; this is **exploratory output**, not a text snapshot file that a test should compare character by character. Learners should check:

- Are there exactly `inventory`, `orders`, and `billing`?
- Which root package does each module correspond to?
- Do the API types and dependency relationships match the production imports?
- Did an unintended fourth module appear, such as `config`, `common`, or `shared`, due to misplaced packages?

**Note:** A print-only test acts as a "flashlight," **not a CI protection gate**. Even if the model detects the wrong modules or contains forbidden dependencies, the test above can still PASS if it only prints output. The next step turns observation into assertion-based verification.

### 3.2. Do Not Use `@SpringBootTest` Just to List Modules

`ApplicationModules.of(ShopApplication.class)` does not need the entire Spring Boot application context to run. Attaching `@SpringBootTest` to a discovery test unnecessarily starts databases, brokers, or web infrastructure, making it harder for learners to tell whether an error comes from the **architectural model** or **runtime wiring**.

Later, you will use `@ApplicationModuleTest` to run behavior within a single module's scope; it is **a different tool** from `ApplicationModules`.

## 4. Turning Observation into a Test Confirming Exactly Three Modules

Human-readable output is helpful in the first pass, but a quality gate requires **explicit assertions**. An important invariant of this mini project is that the application must be recognized as **exactly three modules** matching the intended business design.

Add to `ModuleDiscoveryTest` or write a standalone test class:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ThreeModulesModelTest {

    @Test
    void discoversTheExpectedBusinessModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("billing").isPresent());
        assertFalse(modules.getModuleByName("payments").isPresent());

        AtomicInteger count = new AtomicInteger();
        modules.forEach(module -> count.incrementAndGet());
        assertEquals(3, count.get(), "Expected exactly three modules");
    }
}
```

The test uses the lookup-by-name API and iterates over `ApplicationModules`. If the codebase adds a new business package directly under `com.example.shop`, the count assertion flags the model change even though `verify()` by itself might still PASS. That is the benefit of **separating "the expected model" from "a model violating no rules."**

### 4.1. Why Check Both Names and Count?

| Assertion | What It Catches | What It Does Not Catch |
| --- | --- | --- |
| `getModuleByName("orders").isPresent()` | The `orders` module is not missing or renamed | An unintended fourth module could still exist |
| All three names present | The expected modules are discovered | Does not ensure there are only three modules |
| `count == 3` | No fourth module appeared | Does not verify names or valid dependencies |
| `verify()` | No violations of Modulith rules | Does not enforce having exactly three modules |

For an application that will expand to a fourth module in the future, do not keep the `count==3` assertion indefinitely. When a **reviewed architectural decision** changes, update the expected model in the same PR; do not delete the count test just to force a green build.

### 4.2. Do Not Inspect the Model via `toString()` Strings

Avoid:

```java
// Fragile: depends on the output format of a specific library version.
assertTrue(modules.toString().contains("orders"));
```

Checking through the published API of `ApplicationModules` and object query methods is far more resilient than "grepping" console content. `toString()` should be reserved for manual investigation, not used as the architectural source of truth.

## 5. Reading Public APIs, Internal Packages, and Dependency Direction

Once you know the model has three modules, expand your exploration from "which modules exist" to "what each module **allows the rest to see**." This is the most critical step to catch coupling risks before runtime regressions happen.

### 5.1. Root Package vs. Nested Packages

Under the default public interface model:

```text
inventory/
  StockAvailability.java            <- public API at module root
  internal/
    FixedStockAvailability.java     <- internal implementation

orders/
  PlaceOrderCommand.java            <- API at module root
  OrderManagement.java              <- API at module root
  OrderPlaced.java                  <- published event contract

billing/
  internal/
    BillingEventListener.java       <- internal listener
```

A Java `public` class inside `inventory.internal` is still not a **public Spring Modulith module API** under default package boundaries. In other words, `public` is visibility at the Java language level; a module API is the dependency access permitted by the architectural model.

### 5.2. Building a Dependency Table from the Current Source

| Source Module | Referenced Type | Target Module | Assessment |
| --- | --- | --- | --- |
| `orders` | `inventory.StockAvailability` | `inventory` | Public API: valid |
| `billing` | `orders.OrderPlaced` | `orders` | Public event: valid |
| `inventory` | Needs no types from other modules | — | Independent |
| `orders` | `inventory.internal.FixedStockAvailability` | `inventory` | **Invalid**: internal API |
| `billing` | `orders.internal.JdbcOrderRepository` if present | `orders` | **Invalid**: internal API |
| `inventory` | `orders.OrderPlaced` | `orders` | Adds dependency cycle `inventory ↔ orders` |

Read the module output from `modules.forEach(System.out::println)` and cross-check this table against actual imports/type usages. If the model does not match your expectation, do not immediately add `allowedDependencies` or package annotations to "beautify" the output; verify where the types belong first.

### 5.3. Static Dependencies Are Not Event Processing Order

These are two distinct diagrams:

```mermaid
flowchart TD
    subgraph STATIC["Architectural dependencies (import/type)"]
       SB["billing"] --> SO["orders"]
       SO --> SI["inventory"]
    end
    subgraph RUNTIME["Business flow (event)"]
       RO["orders publisher"] --> RB["billing listener"]
    end
```

Events remove `orders`' need to import `billing`, keeping the dependency graph unidirectional. Yet `billing` still imports `OrderPlaced` from `orders`, so the module model rightly records `billing → orders`. Mixing both arrow types in one diagram easily misleads learners into thinking there is a cycle.

### 5.4. When an API Needs a Nested Package: `@NamedInterface`

Suppose the project wants to separate events from commands inside `orders`:

```text
orders/
  OrderManagement.java
  PlaceOrderCommand.java
  events/
    package-info.java
    OrderPlaced.java
  internal/
    ...
```

If `OrderPlaced` **is moved** to `com.example.shop.orders.events`, that package is a nested package; you must declare a named interface if you want another consumer module to depend on it by policy:

`src/main/java/com/example/shop/orders/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Example restricting `billing` to depend only on that named interface:

`src/main/java/com/example/shop/billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events")
package com.example.shop.billing;
```

**This is an alternative refactoring option**, not code to add alongside the skeleton in section 2. If applied, you must:

1. Move `OrderPlaced` into the `orders.events` package.
2. Update imports in `OrderManagement` and `BillingEventListener` to the new package.
3. Re-inspect the model and run `verify()` to confirm `orders::events` is an allowed exposed API.
4. Check that `billing` does not simultaneously use root `orders.OrderManagement` or `orders.internal` types against policy.

A named interface is **not a way to legitimize an internal repository** for another module just to avoid designing a proper API.

### 5.5. Checking Module Names When Applying Package Annotations

After changing packages or adding `@NamedInterface`, re-run `ModuleDiscoveryTest` and `ThreeModulesModelTest`. The total number of **application modules remains three** if you only create `orders.events` under `orders`. A named interface is **an API surface belonging to the orders module**, not automatically a fourth application module.

If the output shows a separate `events` module, you most likely placed it at `com.example.shop.events` instead of `com.example.shop.orders.events`, or configured module detection differently from what was expected.

## 6. Running `verify()` and Proving It Detects Violations

Inspecting the model is the first step; `ApplicationModules.verify()` enforces the architecture according to the rules Spring Modulith recognizes.

### 6.1. Architectural JUnit Test

`src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test **does not need to start a Spring context, H2, or a broker**. It is well suited to run early in CI because an invalid import is an architectural error, not an SQL configuration error.

If the test FAILs, do not make it green by removing `verify()`, adding `@Disabled`, or exposing the entire `internal` package. Read the reported dependency path and fix the producer/consumer to go through a public API or deliberately redesign the boundary.

### 6.2. Negative Probe A: Compiles in Java but Violates Module API

On a **test branch only**, create a production type under the `orders` package:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.FixedStockAvailability;

// Experimental only; MUST be removed from source after testing.
class WrongCrossModuleReference {

    private FixedStockAvailability forbiddenImplementation;
}
```

Here the field has an **actual Java type** belonging to `inventory.internal`. `FixedStockAvailability` is a `public class` so Java can compile it, yet Spring Modulith detects the dependency on a non-exposed package and makes `ModuleArchitectureTest` FAIL.

Merely adding an unused import line is a weak probe: the Java compiler may omit it from bytecode. A field/constructor/return-type reference like the example leaves a concrete dependency trace for structural verification to analyze.

Revert by **deleting the experimental class** and keeping `orders` injecting `inventory.StockAvailability`.

### 6.3. Negative Probe B: Intentionally Creating a Cycle

Another violation is having `inventory` reference `orders.OrderPlaced`. At that point:

```text
orders    --> inventory (StockAvailability)
inventory --> orders    (OrderPlaced)
```

The two modules mutually depend on each other, forming a cycle. An actual field or method parameter using `orders.OrderPlaced` inside a production class in `inventory` triggers `verify()` to report a cycle violation. After confirming, **remove the dependency**. Do not use an event like `OrderPlaced` as an API for `inventory`, because that cycle also indicates misplaced responsibilities.

### 6.4. Identifying PASS and FAIL Evidence

| Code State | `ThreeModulesModelTest` | `ModuleArchitectureTest` |
| --- | --- | --- |
| Three valid modules | PASS | PASS |
| Added `orders → inventory.internal` | May still PASS (still three modules) | **FAIL** |
| Created `inventory ↔ orders` cycle | May still PASS | **FAIL** |
| Added `com.example.shop.reports` detected as new module | **FAIL** (becomes four modules) | May PASS if no rules violated |

The two tests complement each other: **does the model match the intended scope** and **are the relationships inside that model valid**.

### 6.5. What `verify()` Does Not Prove

Do not infer the following from an architectural PASS:

- The order service actually checks stock correctly.
- `billing` received the event or recorded a ledger entry.
- Events are delivered **exactly once** or survive a crash.
- Database migrations and transaction rollbacks behave properly.
- The REST API returns accurate HTTP statuses.
- Sensitive information does not appear in events/logs.

For runtime requirements, corresponding unit/module/event/DB/integration tests are required. The next step illustrates how to cross-check the discovered model against **observable module behavior**.

## 7. Cross-Checking the Model with `@ApplicationModuleTest` and `PublishedEvents`

The `ApplicationModules` model states that `orders` is allowed to depend on `inventory.StockAvailability` and publish `OrderPlaced`. A module test verifies that the application **actually uses the public port and publishes the expected event contract**, rather than merely having a neat package layout on paper.

### 7.1. Booting Only the `orders` Module with Minimal Collaborators

`src/test/java/com/example/shop/orders/OrdersModuleEventTest.java`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;
import com.example.shop.inventory.StockAvailability;

@ApplicationModuleTest
@Import(OrdersModuleEventTest.StockStub.class)
class OrdersModuleEventTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class StockStub {

        @Bean
        StockAvailability stockAvailableForModuleTest() {
            // Contract stub only; does not import inventory.internal.
            return (sku, quantity) -> true;
        }
    }

    @Autowired
    OrderManagement orders;

    @Test
    void publishesEventWithOriginalOrderIdentity(
            PublishedEvents published) {
        UUID orderId = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(orderId, "SKU-001", 2);

        OrderPlaced result = orders.place(command);

        assertThat(result.orderId()).isEqualTo(orderId);
        assertThat(result.sku()).isEqualTo("SKU-001");
        assertThat(result.quantity()).isEqualTo(2);

        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.eventId())
                            .isEqualTo(result.eventId());
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.sku()).isEqualTo("SKU-001");
                    assertThat(event.quantity()).isEqualTo(2);
                });
    }
}
```

**Why is there a test stub?** `@ApplicationModuleTest` with its default bootstrap targets the `orders` module scope, so `inventory.internal.FixedStockAvailability` is not necessarily present in the context. The test supplies `StockAvailability` **via the public interface**, preserving the boundary from the production design.

If the test changes bootstrap mode or a framework version loads implementations from other modules as well, two beans of the same type may conflict; in that case, adjust the bootstrap scope or use the appropriate test bean replacement mechanism. Do not fix it by injecting `FixedStockAvailability` directly into the `orders` service.

### 7.2. Which Faults Are the Assertions Sufficient to Catch?

| Intentional Change in Production Code | Expected Result |
| --- | --- |
| Omit `publishEvent(...)` | `OrdersModuleEventTest` FAILs |
| Publish event with wrong `orderId` | `OrdersModuleEventTest` FAILs |
| Publish event with wrong `sku`/`quantity` | `OrdersModuleEventTest` FAILs |
| Import `inventory.internal.FixedStockAvailability` in `orders` | `ModuleArchitectureTest` FAILs |
| `billing` produces no business effect | This test may still PASS; requires a billing/integration test |

`PublishedEvents.ofType(...).anySatisfy(...)` proves **at least one matching event exists**, not that it was published exactly once or that a consumer committed. If exact count verification is required, add a cardinality assertion compatible with the `PublishedEvents` API of your chosen version.

### 7.3. Do Not Confuse the Purpose of the Two Annotations

- `@ApplicationModuleTest`: boots and verifies **module behavior** inside a scoped Spring context.
- `ApplicationModules.of(...).verify()`: builds and checks the **architectural model** from Java types/dependencies without running a Spring context.
- `@SpringBootTest`: integrates multiple modules and runtime infrastructure, useful for testing real transactions/DB/event listeners.

Do not write an `@ApplicationModuleTest` solely to invoke `ApplicationModules.of(...)`; doing so adds boot overhead without adding boundary evidence. Conversely, calling `verify()` alone does not prove the service actually publishes events.

### 7.4. When the Module Service Moves to Using a Database

Suppose `orders` later saves `placed_orders` before publishing the event. At that point, the module test above needs a DataSource/migrations or a test collaborator replacing the storage port. Keep the boundaries clear:

```text
Architectural:
  ApplicationModules.verify()       -> No database needed

Module behavior:
  @ApplicationModuleTest            -> Requires proper collaborators
  PublishedEvents                   -> Observe published events

Database integration:
  Call the real service through Spring proxy
  Query persisted rows by scenario ID
  Verify transactions/constraints/cleanup
```

Do not assume `PublishedEvents` inherently confirms that the DB transaction committed or that an asynchronous event listener has finished. When using after-commit events, default test-transaction rollback can prevent listeners from running; design tests around the right lifecycle.

## 8. Investigating When the Model Differs from the Design Diagram

A common real-world mistake during bootstrapping is seeing `ModuleDiscoveryTest` print **four modules** instead of three, or seeing `orders` disappear even though the service still boots.

### 8.1. Extra Package at the Same Level

Experiment on a test branch:

```text
com.example.shop/
  ShopApplication.java
  inventory/
  orders/
  billing/
  reports/              <-- new direct subpackage
    ReportDefinition.java
```

With standard default module detection, a direct subpackage containing production Java types can be recognized as a new application module. When that happens:

- `ThreeModulesModelTest` should FAIL because the total module count is no longer 3.
- `ModuleArchitectureTest` **may still PASS** if `reports` is a valid module with no dependency violations.

This is not a bug in `ApplicationModules`: the model exposed that the package structure **no longer matches the architectural decision of "only three modules."** If `reports` is a genuine business module, update the design and tests per the reviewed decision. If it is merely supporting code, move it to an appropriate location or configure detection explicitly per project guidelines.

### 8.2. Internal Packages Do Not Become Separate Modules

`inventory.internal` holds implementations of `inventory`. Adding another class `inventory.internal.OtherStockAdapter` should not turn into a fourth `internal` module under the default model. If the output shows an unexpected `internal` module, check the root package and the actual location of that class.

### 8.3. Do Not Infer Module Structure from Bean Presence Alone

A `@Component` can reside in a package scanned by Spring Boot without residing in the module you intended. Conversely, `ApplicationModules` can recognize a module containing **non-Spring-bean Java types** (records, interfaces, DTOs). Therefore:

- Component scan answers "Which beans does Spring find?"
- ApplicationModules discovery answers "Which packages/types make up the application modules?"
- `verify()` answers "Are any dependency/module rules violated?"

Do not treat a successful `@Autowired` injection as sole proof that public API boundaries were respected.

### 8.4. Causes to Check When Model Tests FAIL

| Symptom | Investigation Path |
| --- | --- |
| `orders` is missing | Is `ShopApplication` in the right root? Does `orders` have production classes in its base package? |
| `config` shows up as a module | Was `com.example.shop.config` placed directly beside the three modules? |
| `inventory.internal` used by another module | Inspect actual type-level references in production Java code |
| Added named interface but still FAILs | Is `package-info.java` in the exact package? Which type is the consumer importing? |
| Added `allowedDependencies` and got more FAILs | Did you restrict it more narrowly than existing valid dependencies? |
| `orders ↔ inventory` cycle | Check the reverse dependency too, not just where compilation might fail |
| `verify()` PASSes but behavior is wrong | Run `@ApplicationModuleTest` and integration tests at the proper layer |
| Module count differs across environments | Check classpath, plugin versions, source sets, and consistent root/configuration |

### 8.5. A Short, Repeatable Debugging Workflow

1. Write down the **expected model**: three packages, two dependency directions.
2. Run `ModuleDiscoveryTest` and inspect whether the output shows exactly three modules.
3. Run `ThreeModulesModelTest` to verify the expected names/count.
4. Run `ModuleArchitectureTest` and read the dependency path if it FAILs.
5. Identify the **specific Java file** creating the invalid reference.
6. Fix it via a public API or redesign the module boundary.
7. Re-run the model tests before runtime tests to save time.
8. Once structure PASSes, run `OrdersModuleEventTest` and relevant integration suites.

Do not delete a model test simply because the project changed its architecture. If the change is approved, update the diagram, policy, and assertions **in the same pull request**, so the next person does not have to guess why the model changed.

## 9. Integrating Model Discovery and Verification into the CI Quality Gate

A model printed only on a local machine is evidence for discussion. To block bad imports in pull requests, at least `ThreeModulesModelTest` and `ModuleArchitectureTest` must be **discovered and executed in CI**. `OrdersModuleEventTest` is an additional guard for the event contract.

### 9.1. Required Test Dependencies

For the Spring Boot/Maven project in use, you need Spring Modulith core on the runtime/classpath and Spring Modulith test support plus JUnit Jupiter in test scope. Example artifact IDs:

```xml
<!-- Manage the Spring Modulith version via a Boot-compatible BOM. -->
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-core</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

This is the **dependency snippet to check**, not a complete `pom.xml`. The project must have a compatible parent/BOM and appropriate plugins/test engine. Do not pin individual versions on each Modulith dependency when already using the BOM.

### 9.2. Running Focused Tests First, Then the Full Suite

Maven Wrapper:

```bash
# Discover model + verify boundaries, no runtime boot needed.
./mvnw -B -Dtest=ThreeModulesModelTest,ModuleArchitectureTest test

# Run the project's standard verification suite.
./mvnw -B verify
```

If using Gradle with a `test` task configured with `useJUnitPlatform()`:

```bash
./gradlew test --tests 'com.example.shop.ThreeModulesModelTest'
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew check
```

These are **two options by build tool**; you do not need to run both. Maven `verify` runs `*IT` integration tests only if Failsafe/the corresponding lifecycle is configured; Gradle `check` runs a custom `integrationTest` task only if wired into the task graph. Whichever tool you pick, confirm that the test report lists the expected class names.

### 9.3. Sample Workflow for a Pull Request

If the project uses GitHub Actions and already has Maven Wrapper:

```yaml
name: spring-modulith-architecture

on:
  pull_request:
  push:

jobs:
  verification:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven
      - name: Verify architecture and module behavior
        run: ./mvnw -B verify
```

In a real environment, pin action revisions per your organization's security policy, select the JDK matching your project, and set the `verification` job as a **required check** in branch protection/rulesets. Do not use `continue-on-error: true` to make a failing architectural job merely advisory while still allowing merges.

### 9.4. Reading the Test Report, Not Just `BUILD SUCCESS`

| Test Class | Evidence Required |
| --- | --- |
| `ModuleDiscoveryTest` | May contain console output describing the model |
| `ThreeModulesModelTest` | Executed and confirms exactly three modules |
| `ModuleArchitectureTest` | `verify()` executed, not skipped |
| `OrdersModuleEventTest` | Module context ran; service event observed |
| Other integration tests if any | DB/listener groups not skipped due to wrong naming/task |

For Maven, check `target/surefire-reports` and `target/failsafe-reports` if Failsafe is configured. For Gradle, check `build/test-results/<task>` and `build/reports/tests/<task>` per subproject. **Having a JUnit class in source is not enough**: if a plugin fails to discover the test, CI can report green without checking boundaries.

### 9.5. How Should Negative Probes Be Performed in CI?

Do not commit `WrongCrossModuleReference` to keep the main branch permanently red. Practice on a **temporary branch**:

1. Add a type reference violating a boundary.
2. Run `ModuleArchitectureTest`.
3. Confirm the test FAILs with the dependency involving `orders → inventory.internal`.
4. Remove the violating type, then re-run `verify()` and the full test suite.
5. Save **a description of the result**, without keeping artifacts containing intentionally broken code in the main branch.

The result to report is "the gate caught the violation," not merely "after fixing it, the build went green." This verifies that `ApplicationModules` actually works rather than being added cosmetically.

### 9.6. Two-Layer Pipeline and Evidence Limits

```mermaid
flowchart TD
    P["Pull request"] --> C["Compile / Test discovery"]
    C --> E["Expected modules: inventory/orders/billing"]
    E -->|"Wrong count/name"| R["CI FAIL"]
    E --> V["ApplicationModules.verify()"]
    V -->|"Dependency violation"| R
    V --> M["@ApplicationModuleTest + PublishedEvents"]
    M -->|"Wrong behavior/event"| R
    M --> I["DB/integration suites if configured"]
    I -->|"FAIL"| R
    I --> G["Required checks PASS"]
```

A module model gate does not replace runtime tests. It is especially valuable because an architectural flaw may **not immediately break compilation or HTTP tests**, yet over time it makes refactoring, test isolation, and module ownership hard to control.

## 10. Short Exercises: Read, Break Controlledly, Fix the Model

### Exercise A — Identify the Model Without Running the Server

**Given:** The `com.example.shop` structure from section 2.

**Steps:**

1. Run `ModuleDiscoveryTest` to print the model.
2. List the exact three module IDs and root packages.
3. Draw the static dependency direction `billing → orders → inventory`.
4. Write one sentence distinguishing dependency direction from event flow.

**Expected:** The model has three application modules; the event flow `orders → billing` is not a reverse static dependency.

### Exercise B — Turn Discovery into a Protective Assertion

**Steps:** Run `ThreeModulesModelTest`. Temporarily create package `com.example.shop.reports` with one simple production Java class, and run the test again.

**Expected:** Under default discovery configuration, the count test should FAIL if that package is detected as a fourth module. If the result does not change, check the root package and module detection configuration rather than assuming the test succeeded.

**Question:** Why can `verify()` PASS even when `ThreeModulesModelTest` FAILs?

### Exercise C — A Wrong Cross-Module Dependency

**Steps:** Add `WrongCrossModuleReference` from section 6 referencing `inventory.internal.FixedStockAvailability`, run `ModuleArchitectureTest`, then remove it.

**Expected:** Java may compile, yet structural verification detects the non-exposed internal dependency. After removal, the test PASSes.

**Question:** If you only add an unused `import`, is the probe still reliable?

### Exercise D — Separate Model Verification from Behavior Verification

**Steps:** Run `OrdersModuleEventTest` with the `StockAvailability` stub. Temporarily remove `events.publishEvent(placed)` from `OrderManagement`.

**Expected:**

- `ThreeModulesModelTest` may still PASS.
- `ModuleArchitectureTest` may still PASS.
- `OrdersModuleEventTest` must FAIL because the contracted event is missing.

Restore publication. Note why the two types of tests produced different results.

### Exercise E — Named Interface Dedicated to Events

**Steps:** Move `OrderPlaced` to `orders.events`, add `@NamedInterface("events")`, update `billing` to allow depending on `orders::events`, fix imports, and re-run tests.

**Expected:** The number of application modules remains three, `billing` references only the public named event interface, structural `verify()` PASSes, and the module event test still observes the expected event.

**Hint:** If you only add `@NamedInterface` without moving the event or updating imports, you have not actually tested the new structure.

### Exercise F — CI Catches Errors Instead of Just Running Green

**Steps:** Run Maven `verify` or Gradle `check` for your project. Check the executed test names and counts in the report. Repeat the negative probe from Exercise C on a temporary branch.

**Expected:** The required check job fails when `ModuleArchitectureTest` FAILs; after restoring the code, the full suite is green.

### Submission Criteria Table

| Deliverable | Acceptance Criteria |
| --- | --- |
| Module diagram | Separates dependency arrows from runtime event arrows |
| Discovery output | Exact three module IDs and base packages |
| JUnit model assertion | Checks names and count without grepping output |
| Architectural verification | PASSes on valid code; FAILs on internal dependency |
| Event module test | Calls real service; asserts `PublishedEvents` with matching payload |
| CI report | Shows required tests executed and non-zero exit on failure |

## 11. Acceptance Checklist and Self-Check Questions

### Architecture and Discovery Checklist

- [ ] `ShopApplication` sits in the root package `com.example.shop`, not inside a module subpackage.
- [ ] `inventory`, `orders`, and `billing` are three **direct subpackages** as intended.
- [ ] `ApplicationModules.of(ShopApplication.class)` is used to explore the model without booting the full runtime.
- [ ] `ModuleDiscoveryTest` aids model inspection but is not treated as the sole quality gate.
- [ ] `ThreeModulesModelTest` verifies **both names and module count**, independent of `toString()` formatting.
- [ ] `orders` depends only on exposed `inventory.StockAvailability`, never importing `inventory.internal`.
- [ ] `billing` imports only public `orders.OrderPlaced` or an exposed named event interface.
- [ ] Static dependency direction is **not** confused with runtime event information flow.
- [ ] `internal` packages are never opened to other modules merely to let the compiler or tests pass.
- [ ] When a nested public API is needed, `@NamedInterface` and `allowedDependencies` accurately reflect policy.
- [ ] `ApplicationModules.verify()` runs in JUnit and FAILs on internal package references or cycles.
- [ ] Negative probes use **real type references**, not unused imports stripped from bytecode.
- [ ] `@ApplicationModuleTest` calls real `OrderManagement`, with collaborators from other modules supplied via public stubs.
- [ ] `PublishedEvents` is used to verify event publication without inferring exactly-once or DB commit.
- [ ] When structure changes intentionally, the expected model is updated in the same review rather than disabling tests.
- [ ] CI test reports confirm discovery, architecture, and module event tests all executed.
- [ ] Builds/jobs do not skip tests or swallow exit codes; the quality gate is a required check.

### Self-Check Questions

1. How does `ApplicationModules.of(ShopApplication.class)` differ from running `SpringApplication.run(...)`?
2. Why is `inventory.internal` part of `inventory` rather than automatically becoming a fourth module?
3. Is a `public` class in `inventory.internal` part of the Spring Modulith module's public API?
4. Why is the dependency diagram `billing → orders` even though events flow from `orders` to `billing`?
5. What does `modules.forEach(System.out::println)` help investigate, and why is it insufficient as a CI gate on its own?
6. How do the two assertions "contains module `orders`" and "has exactly three modules" differ?
7. Why can `verify()` PASS when a `reports` package is added as a fourth module?
8. What problem does `@NamedInterface("events")` solve when `OrderPlaced` moves to `orders.events`?
9. Why can importing a type from `inventory.internal` compile while `verify()` still FAILs?
10. Why is adding only an unused import a weak negative probe?
11. Why might `@ApplicationModuleTest` for `orders` need a `StockAvailability` stub?
12. What does `PublishedEvents` prove, and which tools are needed to verify DB transactions or async listeners?
13. If a test PASSes locally but is absent from the CI report, is the gate complete?
14. When the expected model changes from three to four modules, which documentation and assertions must you update?

**Remember:** Exploring the model with `ApplicationModules` turns package structures and Java type dependencies into **an observable, comparable, and verifiable model**. Use `ApplicationModules.of(...)` to see the actual modules; assert IDs/count to keep the expected diagram; use `verify()` to catch `internal` dependencies and cycles; then use `@ApplicationModuleTest`, `PublishedEvents`, and integration tests for runtime behavior. When checks are genuinely run by CI and reflect failures, every change that drifts module boundaries has a chance to be caught before merge.
