# Writing Tests to Verify Dependencies and Cycles

> **Chapter:** Practice Project  
> **Scope:** `SPRING_MODULITH_VERIFICATION_TESTING` — verifying Spring Modulith architectural boundaries with `ApplicationModules` and inter-module dependency rules; combining `@ApplicationModuleTest`, event testing, database/integration testing, and CI quality gates to prevent invalid dependencies and regressions.

## 1. Problem Statement: Three Valid Modules, Yet One Wrong Dependency Breaks the Architecture

Keep a Spring Boot application with three direct business packages under `com.example.shop`:

| Module | Responsibility | May Use APIs Of | Must Not Depend On |
| --- | --- | --- | --- |
| `inventory` | Provide stock availability lookup results | No other business modules | `orders`, `billing` |
| `orders` | Check stock, accept commands, publish `OrderPlaced` | `inventory` via public API | `billing` or `inventory.internal` |
| `billing` | Receive `OrderPlaced` for post-order processing | `orders` via public event contract | `inventory` directly, `orders.internal` |

Target static dependency model:

```mermaid
flowchart LR
    B["billing"] -->|"orders.OrderPlaced"| O["orders"]
    O -->|"inventory.StockAvailability"| I["inventory"]
```

The goal is to write **automated tests** proving three invariants simultaneously:

1. **No module cycles**: `orders → inventory → orders` or `orders → billing → orders` must fail.
2. **No dependency on internal packages**: a Java `public` type residing in `inventory.internal` must still not be used by the `orders` module.
3. **No direct dependencies outside the whitelist**: `billing → inventory` is a dependency that **creates no cycle** in the diagram above yet still violates policy; cycle checking alone is not enough.

**Acceptance criteria:**

- JUnit runs `ApplicationModules.of(ShopApplication.class).verify()` and PASSes with valid source code.
- `allowedDependencies` rules block unintended direct imports, plus an explicit rule for the module that must have **no outgoing dependencies**.
- Intentionally introducing a bad dependency in source on a temporary branch: tests must FAIL; restoring the source makes them PASS.
- Tests are discovered in Maven/Gradle/CI, never `@Disabled` or swallowing exit codes.

**Distinguish immediately:** The *static* dependency from Java type references is `billing → orders` because the listener uses `OrderPlaced`. Events at *runtime* flow from publisher `orders` to consumer `billing`. Do not draw both arrows as a cycle when there is only Spring event dispatch.

## 2. Creating Minimal Code with Proper Dependency Directions to Test

The following examples are sufficient for a structural verification exercise; do not create DB schemas, HTTP controllers, payment gateways, or brokers solely to verify Java dependencies.

### 2.1. Layout to Observe

```text
src/main/java/com/example/shop/
├── ShopApplication.java
├── inventory/
│   ├── StockAvailability.java
│   └── internal/FixedStockAvailability.java
├── orders/
│   ├── package-info.java
│   ├── PlaceOrderCommand.java
│   ├── OrderPlaced.java
│   └── OrderManagement.java
└── billing/
    ├── package-info.java
    └── internal/OrderPlacedListener.java

src/test/java/com/example/shop/
├── ModuleArchitectureTest.java
├── DependencyDirectionTest.java
└── orders/OrderModuleEventTest.java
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

When using default module detection, the three direct subpackages `inventory`, `orders`, and `billing` are three application modules. The `inventory.internal` package is internal to `inventory`, **not** a fourth module.

### 2.2. Public Port and Internal Implementation of `inventory`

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

`FixedStockAvailability` is `public` so Java code in another package **can** reference it when testing a violation. However, the `inventory` module only exposes `StockAvailability` in its root package. That exact difference between compilation visibility and module API makes the internal-dependency probe useful.

### 2.3. `orders` Uses Only the Public Port

`src/main/java/com/example/shop/orders/PlaceOrderCommand.java`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(
        UUID orderId, String sku, int quantity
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
        UUID eventId, UUID orderId, String sku, int quantity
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
        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                command.orderId(),
                command.sku(),
                command.quantity());
        events.publishEvent(event);
        return event;
    }
}
```

In this production code, `orders` **imports only** `inventory.StockAvailability`; there are no imports to `inventory.internal` or `billing`.

### 2.4. `billing` Knows Only the Published Event

`src/main/java/com/example/shop/billing/internal/OrderPlacedListener.java`:

```java
package com.example.shop.billing.internal;

import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import com.example.shop.orders.OrderPlaced;

@Component
public class OrderPlacedListener {

    @EventListener
    public void on(OrderPlaced event) {
        // Illustrates consumer dependency only.
        // Ledger entry persistence requires a separate integration test.
    }
}
```

The presence of `OrderPlaced` in the method signature creates a real **type dependency** from `billing` to `orders`. No direct call from `orders` to `billing` is needed for the listener to receive the event; Spring dispatches based on the event.

### 2.5. Input Invariants of the Practice Exercise

```text
Model:
  inventory: public StockAvailability, internal FixedStockAvailability
  orders:    public PlaceOrderCommand, OrderPlaced, OrderManagement
  billing:   internal OrderPlacedListener, uses orders.OrderPlaced

Expected direct dependencies:
  inventory -> none
  orders    -> inventory (public)
  billing   -> orders (public)
```

Do not build architecture tests based on mocking or execution results of `OrderManagement.place`. Doing so would miss an invalid import in a type that is not executed on the happy path.

## 3. Core Test with `ApplicationModules.verify()`

`ApplicationModules` constructs the application model from types/packages. `verify()` checks architectural conditions provided by Spring Modulith, including module cycles and references to non-exposed APIs.

`src/test/java/com/example/shop/ModuleArchitectureTest.java`:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void expectedThreeModulesArePresent() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("billing").isPresent());

        AtomicInteger count = new AtomicInteger();
        modules.forEach(module -> count.incrementAndGet());
        assertEquals(3, count.get());
    }

    @Test
    void dependenciesAndCyclesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

**Why two tests?** `verify()` can PASS when a new `reports` module is added with valid dependencies; the count test catches unexpected changes outside the three-module model the team is practicing. Conversely, having three modules does not prove the relationships between them are valid.

### 3.1. Test Needs No Application Context

Do not add `@SpringBootTest`, `@Transactional`, SQL seeds, or `@DirtiesContext` to the structural test. It checks **architecture from Java classes**, without needing to invoke event listeners or a database.

When the test FAILs:

- If the module count is wrong: check the root package `ShopApplication`, direct subpackages, and module detection configuration.
- If `verify()` FAILs: read the offending dependency path/type before editing code. Do not assume removing an unused import automatically solved it.

### 3.2. What a PASS Does Not Mean

A structural PASS **does not** prove that inventory has stock, billing was recorded, the event has the right payload, or HTTP returns the right status code. Those are assertions belonging to module behavior, database, and integration tests; they need separate quality gates.

### 3.3. Reading Output to Identify Which Violation Was Caught

Architectural error messages can include the source module, target module, offending package/class, or cycle chain. Exact formatting varies by library version; **do not parse stack traces by fixed line numbers** or assert exact character-for-character messages.

When debugging, record at minimum: test name, source → target, reference type, violated rule, and reviewed fix. Do not embed verbatim stack trace paths into brittle assertions that break on framework upgrades.

## 4. Blocking Invalid Non-Cyclic Dependencies with `allowedDependencies`

Cycle detection alone is not enough for a whitelisted architecture. Suppose a developer lets `billing` import `inventory.StockAvailability` to query stock directly. The resulting graph is still **acyclic**:

```mermaid
flowchart LR
    B["billing"] --> O["orders"]
    B -->|"New: not allowed"| I["inventory"]
    O --> I
```

If you only check "acyclic," this change could slip through. Because `billing` is only permitted to depend on `orders`, encode the architectural decision into **module policy**.

### 4.1. Restricting Dependencies of `orders`

`src/main/java/com/example/shop/orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory")
package com.example.shop.orders;
```

Meaning: `orders` may depend only on application modules matching the whitelist — here `inventory` — in addition to non-application-module dependencies such as Spring/JDK. This rule **does not** force `orders` to actually reference `inventory`; it forbids other module targets if referenced.

### 4.2. Restricting Dependencies of `billing`

`src/main/java/com/example/shop/billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders")
package com.example.shop.billing;
```

`billing` needs only public `OrderPlaced` from `orders`, so direct dependencies on `inventory` are forbidden.

**Important:** Do not treat an empty `@ApplicationModule(allowedDependencies = {})` annotation as a reliable way to express "forbid all module dependencies": an empty default array means an unrestricted whitelist under standard annotation semantics. For the `inventory` module, which must **not depend on `orders` or `billing`**, we will add an explicit test rule in section 7.

### 4.3. JUnit Still Only Needs to Call `verify()`

The two annotations above are **configuration rules**, not a separate CI job by themselves. `ModuleArchitectureTest.dependenciesAndCyclesRemainValid()` in section 3 calls:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

That is the enforcement point. If the test is missing or skipped, the whitelist will not be enforced as a required quality gate.

### 4.4. Negative Probe: Violating the Whitelist Without Creating a Cycle

On a **test branch**, create a production class in `billing`:

```java
package com.example.shop.billing.internal;

import com.example.shop.inventory.StockAvailability;

// Used only to prove the test catches the violation. Must be deleted after testing.
class IntentionallyForbiddenBillingDependency {

    private StockAvailability stock; // Real reference in bytecode.
}
```

Prediction:

| Check | Outcome |
| --- | --- |
| Java compile | May PASS because interface `StockAvailability` is `public` |
| Pure cycle detection | No new cycle created by edge `billing → inventory` |
| `ApplicationModules.verify()` with `billing` whitelist | **FAIL** due to disallowed direct dependency |
| Unrelated order unit tests | May PASS; does not mean architecture is valid |

After confirming `ModuleArchitectureTest` turns red, delete the temporary class and re-run to turn it green. Do not "fix" it by adding `inventory` to `billing`'s whitelist unless the business domain has an approved design decision allowing that dependency.

### 4.5. Whitelists Do Not Override Public API Rules

Even when `orders` is allowed to depend on the `inventory` module, it is still not automatically permitted to reference **every class inside `inventory.internal`**. There are two independent conditions:

1. **Valid module target:** `orders → inventory` is whitelisted.
2. **Valid API target:** the referenced type belongs to `inventory`'s public interface, not its internal implementation.

The internal-package test in the next section proves the second condition.

## 5. Testing Public API Violations: Java `public` Is Not Module Public

A common architectural mistake happens when a developer does a "quick fix" for a test: instead of injecting `StockAvailability`, they import `FixedStockAvailability` directly because the test wants to control stock counts.

### 5.1. Negative Probe Using a Real Type Reference

Temporarily create a class in production `orders`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.FixedStockAvailability;

// TEST BRANCH ONLY, do not merge.
class AccidentalInternalCoupling {

    private FixedStockAvailability concreteStock;
}
```

Because `FixedStockAvailability` is a Java `public class`, the source compiles. However, it belongs to `inventory.internal`, outside the public API of application module `inventory`; `verify()` must FAIL with a module boundary violation (exact message depends on version).

### 5.2. Why Not Just Add an Import?

```java
// Not reliable enough as a negative probe:
import com.example.shop.inventory.internal.FixedStockAvailability;

class ImportOnlyButUnused {}
```

The compiler may omit an unused import from bytecode. Structural tools analyze compiled references, so use **a field type, method signature, constructor parameter, or real call**. Once the test FAILs for the right reason, **delete** the intentionally broken code.

### 5.3. Interpreting Red Results Properly

If `verify()` reports an error other than the expected `inventory.internal` violation:

- Check whether another cycle or dependency experiment is still left in the source.
- Check whether the updated source was compiled before running the test.
- Verify the target type truly resides under `com.example.shop.inventory.internal`.
- Check whether package detection/named interface configuration differs from the example model.
- Do not use `@NamedInterface` to expose an entire `internal` package just to avoid a FAIL.

A FAIL caused by a missing H2 database or Spring bean **does not** prove the dependency test catches architectural violations. For pure `ModuleArchitectureTest`, you must see a cause involving module structure and type dependencies.

### 5.4. Proper Refactoring

Production `orders` should use only:

```java
import com.example.shop.inventory.StockAvailability;
```

If an `orders` test needs to cover the "out of stock" branch, create a test stub implementing the **public interface**. If a new API from inventory is genuinely required, propose a clearly named and scoped exposed API reviewed by architecture, rather than allowing cross-module access to internal adapters/repositories.

### 5.5. When a Public API Lives in a Subpackage

If the `OrderPlaced` event later moves from `orders` to `orders.events`, the subpackage is not automatically part of the module's public API. One option is:

```java
// File: com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

After **actually moving the class and updating imports**, `billing`'s whitelist can be narrowed to:

```java
// File: com/example/shop/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events")
package com.example.shop.billing;
```

This is an **alternative option** to the source in section 2, not a snippet to paste alongside the old code. A named interface must never be used to mask a dependency cycle or arbitrarily open up an `internal` package.

## 6. Testing Cycles: Two Directions Forming a Real Cycle

With the valid source from section 2:

```text
orders  --> inventory (StockAvailability)
billing --> orders    (OrderPlaced)
```

Create a cycle by **having `inventory` reference back into `orders`**. Then two edges exist:

```text
orders    --> inventory
inventory --> orders
```

### 6.1. A Compilable Negative Probe

On a test branch only, add the file:

`src/main/java/com/example/shop/inventory/internal/IllegalOrdersReference.java`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderPlaced;

// Experiment only, do not leave in production code.
class IllegalOrdersReference {

    private OrderPlaced orderPlaced;
}
```

`OrderPlaced` belongs to `orders`' public API, so the Java code compiles. Yet the `orders` module already depends on `inventory` via `StockAvailability`; adding `inventory → orders` creates a **module cycle**. `ModuleArchitectureTest.dependenciesAndCyclesRemainValid()` must FAIL.

### 6.2. Why Is This Probe Different from the Internal API Probe?

| Violation | What Is Wrong | Mechanism Tested |
| --- | --- | --- |
| `orders → inventory.internal` | Accessing non-exposed API | Public API boundary |
| `billing → inventory` | Outside whitelist, but no cycle | `allowedDependencies` |
| `inventory → orders` | Mutual circular dependency between two modules | Cycle detection |

One probe may cause multiple rules to FAIL at once; a red JUnit result does not have to contain only one error line. Because this exercise aims to understand each rule, **enable only one probe per run**, read the error, and revert before the next probe.

### 6.3. "Three-Edge" Cycles vs. Event Workflows

If you add `orders → billing` (e.g., the service injects a `billing` listener), `billing → orders` already exists because the event listener uses `OrderPlaced`. That is also a cycle. However, there is **no** cycle when `orders` only calls `ApplicationEventPublisher.publishEvent(event)`: `orders` holds no type reference to `billing`.

In an event-driven system, distinguish:

- **Static architecture:** source/compiled types, checked by `verify()`.
- **Runtime execution path:** listeners selected by Spring when receiving an event.
- **Business dependency:** a module needing data from another module per contract.

A bidirectional event flow can still be poor design if it creates business coupling, but you **cannot conclude a static cycle** merely by looking at workflow arrows.

### 6.4. Do Not Write a Test "Expecting `verify()` to Throw" on the Main Branch

A dangerous anti-pattern:

```java
@Test
void architectureTestAcceptsBrokenSource() {
    // Wrong: this test PASSes when architecture IS VIOLATED.
    assertThrows(RuntimeException.class,
            () -> ApplicationModules.of(ShopApplication.class).verify());
}
```

This is a **pseudocode anti-pattern**; it must not be used to guard an application. Standard architecture tests must require `verify()` to run **without producing violations**. To test the detector, create an intentional violation on a temporary branch, observe the standard test **FAIL**, then remove the change and require the test to PASS.

### 6.5. Confirming the Normal Case

After removing `IllegalOrdersReference`:

1. Recompile production classes.
2. Run `ModuleArchitectureTest`.
3. Confirm exactly three modules and that `verify()` PASSes.
4. Check source to ensure no temporary type reference to `orders` remains inside `inventory`.
5. Merge the branch only when all relevant architectural and behavioral gates PASS.

**Do not rewrite the test to `assertDoesNotThrow(...verify)` just to "make it stronger"**: calling `verify()` directly in JUnit already fails the test when a violation occurs. Add extra assertions only if they express another concrete goal, not for decoration.

## 7. Locking Down Dependency Direction Strictly: Adding ArchUnit for `inventory`

Whitelists on `orders`/`billing` already block unwanted direct dependencies. Meanwhile, `inventory` is a foundational module: per the problem statement, it **must not depend on** `orders` or `billing`.

Do not assume an empty `@ApplicationModule(allowedDependencies = {})` enforces a "no outgoing dependencies" policy reliably. Write an **explicit rule**. Spring Modulith builds on Java packages/dependencies and can be paired with ArchUnit to enforce additional organizational rules.

### 7.1. ArchUnit Test Blocking Any Reference from `inventory` to the Other Two Modules

Once the project has test dependency `com.tngtech.archunit:archunit-junit5` (choose a version compatible with your active Spring Boot/Modulith/BOM), create:

`src/test/java/com/example/shop/DependencyDirectionTest.java`:

```java
package com.example.shop;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import org.junit.jupiter.api.Test;

class DependencyDirectionTest {

    private final JavaClasses classes =
            new ClassFileImporter()
                    .importPackages("com.example.shop");

    @Test
    void inventoryDoesNotKnowOrdersOrBilling() {
        noClasses()
            .that().resideInAPackage("com.example.shop.inventory..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                    "com.example.shop.orders..",
                    "com.example.shop.billing..")
            .check(classes);
    }
}
```

This rule analyzes Java class dependencies in those packages without calling the inventory service or booting a Spring context. With `IllegalOrdersReference` from section 6, this test must FAIL because `OrderPlaced` appears inside an `inventory` class.

**Distinction:** This is an **additional organizational rule**, not a requirement that every Spring Modulith application must use ArchUnit directly. If your policy does not strictly forbid `inventory → billing`, do not copy the rule blindly; adjust the whitelist to match reviewed business boundaries.

### 7.2. Explicit Cycle Test Using ArchUnit Slices (Optional)

`ApplicationModules.verify()` already checks cycles in the Spring Modulith model. If you want a dedicated cycle report on top-level packages, you can add this inside `DependencyDirectionTest`:

```java
// Additional import:
// import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@Test
void businessModulePackagesHaveNoCycles() {
    slices()
        .matching("com.example.shop.(*)..")
        .should().beFreeOfCycles()
        .check(classes);
}
```

This method is an **addition** inside the existing class holding `classes`, not a standalone file. The pattern treats each segment directly under `com.example.shop` as a slice, catching cycles at the package/module level corresponding to the current model.

Limitation to remember: ArchUnit slice rules operate on **package patterns**, while `ApplicationModules.verify()` operates on Spring Modulith's **module/public-interface model**. The two tools may differ in module detection, package filters, or which dependencies are counted. Do not rely on ArchUnit slices alone for named interfaces/`allowedDependencies`.

### 7.3. Separating the Two Kinds of Policies

| Policy | Primary Tool | Probe |
| --- | --- | --- |
| No cycles per Spring Modulith module model | `ApplicationModules.verify()` | Add `inventory → orders` |
| No access to another module's internal API | `ApplicationModules.verify()` | `orders → inventory.internal` |
| Allow only `orders → inventory` and `billing → orders` | `@ApplicationModule(allowedDependencies=...)` + `verify()` | `billing → inventory` |
| `inventory` does not depend on `orders`/`billing` even without creating a cycle | ArchUnit `noClasses()...dependOnClassesThat()` | `inventory → billing` in a design without a cycle-forming edge |
| No cycles across package segments | ArchUnit slices (optional) | Two packages referencing each other |

### 7.4. An Acyclic Negative Probe to Test ArchUnit Separately

In the initial graph `billing → orders → inventory`, adding `inventory → billing` creates a three-module cycle. Hence that probe **simultaneously** violates direction and cycle rules; it cannot be used to claim the inventory rule protects an independent acyclic case.

To distinguish tools, test an **acyclic** case already shown in section 4: `billing → inventory`. `allowedDependencies` must FAIL even though the cycle detector stays quiet. Meanwhile, the ArchUnit inventory-direction rule should be verified with `inventory → orders` or `inventory → billing`, accepting that they also create cycles in the current three-module graph.

**Do not try to write an always-green test to prove a rule would FAIL.** The way to prove it is to run the actual architecture/direction test you wrote, break the source on a test branch, see it turn red, and revert.

### 7.5. Cost and Test Selection

If a project only needs default boundary enforcement, `ApplicationModules.verify()` is usually sufficient as a structural baseline. Add explicit ArchUnit rules only when there is a **specific invariant that the module model/`allowedDependencies` does not express sufficiently**. A test class with 20 generic, overlapping rules can bloat output without making failures easier to diagnose.

## 8. Cross-Checking with `@ApplicationModuleTest`: Never Confuse Architectural with Behavioral Tests

`ApplicationModules.verify()` protects static dependencies. Yet if `OrderManagement.place` drops `events.publishEvent(...)`, there is no invalid cross-module dependency and the structural test can still PASS. Therefore, the practice exercise needs **a small behavioral cross-check**.

### 8.1. Module Test Providing Only the Public Port Stub

`src/test/java/com/example/shop/orders/OrderModuleEventTest.java`:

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
@Import(OrderModuleEventTest.StockStub.class)
class OrderModuleEventTest {

    @TestConfiguration(proxyBeanMethods = false)
    static class StockStub {

        @Bean
        StockAvailability availableStockForTest() {
            return (sku, quantity) -> true;
        }
    }

    @Autowired
    OrderManagement orders;

    @Test
    void publishesEventUsingOnlyPublicInventoryContract(
            PublishedEvents published) {
        UUID id = UUID.randomUUID();
        PlaceOrderCommand command =
                new PlaceOrderCommand(id, "SKU-001", 2);

        OrderPlaced result = orders.place(command);

        assertThat(result.orderId()).isEqualTo(id);
        assertThat(result.sku()).isEqualTo("SKU-001");
        assertThat(result.quantity()).isEqualTo(2);
        assertThat(published.ofType(OrderPlaced.class))
                .anySatisfy(observed -> {
                    assertThat(observed.orderId()).isEqualTo(id);
                    assertThat(observed.eventId())
                            .isEqualTo(result.eventId());
                    assertThat(observed.quantity()).isEqualTo(2);
                });
    }
}
```

This is an **`orders` module test**, so under the default standalone bootstrap mode, other modules are not necessarily loaded. The test uses `StockAvailability` via its public interface rather than injecting `FixedStockAvailability` from `inventory.internal`.

Depending on Spring Boot/Modulith version and bootstrap mode, other test collaborators in the context may need configuration. If enabling a mode that includes dependent modules, avoid creating two `StockAvailability` candidates; use the replacement/qualifier supported by that framework version. Do not change the production service to depend on a concrete internal implementation just to get the test to boot.

### 8.2. Evidence Provided by the Module Test

| Assertion | Faults It Can Catch | Does Not Prove |
| --- | --- | --- |
| Returned `OrderPlaced` has right order ID/quantity | Service builds event with wrong data | DB committed |
| `PublishedEvents` contains matching event | Service fails to publish event | Exactly-once delivery |
| Test uses only public `StockAvailability` | Test setup respects module boundary | Full production code is clean — must run `verify()` |
| `@ApplicationModuleTest` boots | Module wiring within test scope is valid | Broker, async callbacks, retries |

Since `anySatisfy` only requires **at least one** matching event, if the contract requires exactly one event, add a count assertion using the `PublishedEvents` API of your chosen version. Do not treat a passing test here as proof that the `billing` listener posted a ledger entry.

### 8.3. Three Probes for Three Verification Layers

```text
Probe A: orders imports inventory.internal.FixedStockAvailability
  Structural test: FAIL
  Module behavior: may still PASS

Probe B: billing imports inventory.StockAvailability
  Allowed-dependency test: FAIL (no cycle)
  Module behavior: may still PASS

Probe C: remove events.publishEvent(event) in OrderManagement
  Structural test: may still PASS
  @ApplicationModuleTest / PublishedEvents: FAIL
```

Each probe has **one target** and must be reverted. Three-layer verification prevents false conclusions like "dependencies are right so all behavior is right" or "events are right so architecture must be right."

### 8.4. When Adding Database and Listener Integration

If `OrderManagement` later persists orders and `billing` writes receipts to the DB, add a `@SpringBootTest` or module integration test with proper DataSource/migrations to verify:

- Reading order/receipt state by scenario ID.
- Rollback when a write step fails.
- Duplicate events/redelivery and consumer idempotency when implemented.
- Distinguishing synchronous `@EventListener` from after-commit/async `@ApplicationModuleListener`; never assert immediate effects once the contract becomes eventual.

However, **do not stuff SQL fixtures into `ModuleArchitectureTest`**. They do not improve how `verify()` checks dependencies.

## 9. CI Quality Gate: Dependency and Cycle Tests Must Be Discovered Automatically

A `verify()` test sitting in the repository that the test runner never discovers still fails to protect pull requests. For this lesson, verify **test discovery + exit code + required CI status**.

### 9.1. Dependencies Needed in the Build

A Spring Boot project uses JUnit Jupiter via `spring-boot-starter-test` and Spring Modulith test support. Required dependencies (XML snippet placed inside `dependencies` of `pom.xml`):

```xml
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

Choose **compatible** Spring Boot and Spring Modulith BOMs; do not mix arbitrary versions. If using direct ArchUnit rules from section 7, declare a test dependency on `com.tngtech.archunit:archunit-junit5` (with a version managed by the BOM/dependencyManagement or a compatible version chosen by the project). Do not rely on transitive dependencies that can shift silently.

### 9.2. Running Structural Tests First

Maven Wrapper:

```bash
# Run the specific test class and check the Surefire report:
./mvnw -B -Dtest=ModuleArchitectureTest test

# If ArchUnit was added directly:
./mvnw -B -Dtest=ModuleArchitectureTest,DependencyDirectionTest test

# Run the full lifecycle with verification:
./mvnw -B verify
```

Gradle Wrapper with `useJUnitPlatform()`:

```bash
./gradlew test --tests 'com.example.shop.ModuleArchitectureTest'
./gradlew test --tests 'com.example.shop.DependencyDirectionTest'
./gradlew check
```

These are two **options by build tool**; learners are not required to run both. The critical checkpoint is that structural test results appear in the report and `verify()` is genuinely invoked.

Maven `verify` does not by default run integration tests named `*IT` unless Failsafe/lifecycle is configured; Gradle `check` does not automatically wire a custom `integrationTest` task outside the task graph. In this lesson, classes ending in `Test` ensure the structural/module suite is discovered by normal test tasks when JUnit Platform/Surefire are configured properly.

### 9.3. Minimal GitHub Actions Workflow

Example CI file in **the learner's project**, not a file created as part of documentation tasks:

```yaml
name: modulith-boundaries

on:
  pull_request:
  push:

jobs:
  architecture:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: "21"
          cache: maven
      - name: Check module dependencies and cycles
        run: ./mvnw -B verify
```

For production CI, pin action revisions per security policy, pick the JDK matching the project, and configure the `architecture` job as a **required check**. Do not set `continue-on-error: true` on a mandatory quality gate.

### 9.4. Key Gate Matrix

| Gate | Target Violation | Expected Failure |
| --- | --- | --- |
| `ModuleArchitectureTest.expectedThreeModulesArePresent` | Unintended module added | Count/name assertion FAILs |
| `ModuleArchitectureTest.dependenciesAndCyclesRemainValid` | Internal dependency, whitelist, cycle | `verify()` FAILs |
| `DependencyDirectionTest.inventoryDoesNotKnowOrdersOrBilling` | `inventory` references other modules | ArchUnit FAILs |
| `OrderModuleEventTest` | Service omits publish or sends wrong payload | `PublishedEvents` assertion FAILs |
| Integration tests when DB/broker present | Wrong runtime effect/transaction | DB/event assertions FAIL |

Check `target/surefire-reports` (Maven) or `build/test-results/<task>` and `build/reports/tests/<task>` (Gradle) to confirm tests **were executed**, not skipped. A "SUCCESS" build missing `ModuleArchitectureTest` from the report can be a false green caused by misconfigured test discovery patterns.

### 9.5. Do Not Turn Architectural Verification Errors into Warnings

Ways to defeat the gate:

```bash
# Anti-pattern; DO NOT use as a required gate:
./mvnw verify -DskipTests
./mvnw test || true
./gradlew check -x test
```

`@Disabled`, Gradle `ignoreFailures`, shell swallowing exit codes, or advisory CI jobs all strip the check of its ability to block merges. When `verify()` FAILs, fix the dependency or review the architecture. Never widen an allowlist just to clear the red status.

### 9.6. Verification Flow

```mermaid
flowchart TD
    PR["Pull request"] --> COMP["Compile production + tests"]
    COMP --> MODEL["Expected module count/name"]
    MODEL -->|"Invalid"| RED["CI FAIL"]
    MODEL --> VER["ApplicationModules.verify()"]
    VER -->|"Internal / unauthorized / cycle"| RED
    VER --> ARCH["Extra ArchUnit direction rule"]
    ARCH -->|"Invalid"| RED
    ARCH --> MOD["@ApplicationModuleTest + PublishedEvents"]
    MOD -->|"Invalid event"| RED
    MOD --> REPORT["Check JUnit reports and task coverage"]
    REPORT --> PASS["Required checks PASS"]
```

If you have not yet added `DependencyDirectionTest` or `OrderModuleEventTest` to the project, do not depict those steps as "already running in CI." Actually add them, or clearly note which gates are not yet implemented.

## 10. Reading Dependency/Cycle Errors by Evidence Rather Than Guessing

A `verify()` failure can contain multiple layers of detail: source module, target module, offending class, public interfaces, and cycle chains. The fastest diagnosis is to **identify the exact dependency edge** and compare it against the policy in section 1.

### 10.1. Lookup Table

| Symptom | Likely Cause | Check and Fix |
| --- | --- | --- |
| Compiles in Java, yet `verify()` FAILs on `inventory.internal` | Internal API used by another module | Switch import to public `StockAvailability` |
| `billing → inventory` causes `verify()` FAIL without a cycle | `billing` whitelist allows only `orders` | Remove direct dependency; do not loosen whitelist arbitrarily |
| `inventory → orders` and `orders → inventory` | Two-module cycle | Relocate responsibility; invert dependency via a valid public contract/port |
| `orders → billing` and `billing → orders` | Cycle from producer calling concrete consumer | Publish an event or redefine the boundary |
| `@NamedInterface` added yet `verify()` still FAILs | `package-info` in wrong location, wrong imported type, wrong whitelist | Check path and actual public API |
| `verify()` PASSes yet module count test FAILs | New module added without violating dependency rules | Review expected model |
| `verify()` PASSes yet order event test FAILs | Business publisher wrong or missing event | Fix the service, not the structural test |
| `@ApplicationModuleTest` fails to boot due to missing bean | Standalone module does not load dependent modules | Supply a public interface stub |
| CI PASSes yet structural test is absent | Surefire/Gradle task/discovery skipped | Fix task and required check |
| Dependency output differs between local and CI | Different classpath, module detection, JDK/BOM/build cache | Lock down environment; inspect compiled classes/test reports |

### 10.2. Capturing an Error with a Real Reference Path

When the `AccidentalInternalCoupling` negative probe triggers a FAIL, an investigation note should look like:

```text
Expected:
  orders -> inventory.StockAvailability (public)

Actual:
  orders.AccidentalInternalCoupling
    -> inventory.internal.FixedStockAvailability

Rule:
  A module must not depend on a non-exposed internal package
  of another module.

Action:
  Remove the concrete reference.
  Use the public StockAvailability port instead.
  Re-run verify() and module behavior test.
```

Spring Modulith's real output does not have to match this exact format verbatim. This is a **structured interpretation** so reviewers understand the violation source and fix the right layer.

### 10.3. Distinguishing Type Cycles from Event Flows

If a learner sees:

```text
OrderManagement.publishEvent(OrderPlaced)
BillingListener.on(OrderPlaced)
```

there is no Java dependency `orders → billing`. If `verify()` reports a cycle, look for another reference: for example, `OrderManagement` injecting `BillingService`, a return type from `billing`, or a utility class in `orders` using a `billing.internal` type. **Do not remove events thinking events themselves create cycles.**

### 10.4. If Multiple Negative Probes Are Active

When `billing → inventory`, `orders → inventory.internal`, and `inventory → orders` exist simultaneously, one JUnit run may report multiple errors or multiple cycle paths. To learn effectively:

1. Restore a clean baseline.
2. Introduce **only one** violation.
3. Run the structural test, recording the dependency path and rule type.
4. Remove the violation and confirm PASS.
5. Move on to the next probe.

An unrelated failure such as a missing Maven dependency, syntax error, or failing Spring bean startup **is not** evidence that the architecture detector works. The test must FAIL **for the right cause**.

## 11. Short Practice Flow, Checklist, and Self-Assessment

### 11.1. Practicing in Four Verification Passes

**Pass A — Valid baseline.** Write the small classes from section 2, add `package-info.java` for `orders` and `billing`, and run both JUnit methods in `ModuleArchitectureTest`. Confirm exactly three modules and that `verify()` PASSes.

**Pass B — Forbidden non-cyclic dependency.** Add `IntentionallyForbiddenBillingDependency` using `StockAvailability` directly inside `billing`. Re-run `ModuleArchitectureTest`. Expected: compilation may PASS, verification FAILs because `allowedDependencies="orders"`. Revert.

**Pass C — Internal API and cycle.** One at a time, add `AccidentalInternalCoupling` in `orders` and then `IllegalOrdersReference` in `inventory`. Each time, identify the forbidden dependency path or cycle, observe the test FAIL, then delete the test class.

**Pass D — Behavior and CI cross-check.** Run `OrderModuleEventTest`; temporarily remove `publishEvent(...)` to confirm the event test FAILs while the structural test may PASS. Revert, run Maven `verify`/Gradle `check`, and inspect the JUnit report and required check.

### 11.2. Acceptance Data Table

| Source State | Expected `verify()` | Expected Additional Rule/Test |
| --- | --- | --- |
| `billing → orders → inventory`, public API | PASS | Inventory direction PASSes |
| Direct `billing → inventory` | FAILs per whitelist | Pure cycle test may PASS |
| `orders → inventory.internal` | FAILs per public API boundary | Behavior may PASS |
| `inventory → orders` | FAILs due to cycle | ArchUnit inventory direction FAILs |
| `orders` omits publishing `OrderPlaced` | May PASS | `PublishedEvents` test FAILs |
| New `reports` module without dependency violations | May PASS | Expected module count FAILs |

### 11.3. Pre-Merge Review Checklist

- [ ] Exactly three application module packages match the design: `inventory`, `orders`, `billing`.
- [ ] `ApplicationModules.of(ShopApplication.class)` targets the right application root.
- [ ] JUnit checks module names/count to catch unplanned package additions.
- [ ] `ApplicationModules.verify()` runs directly in JUnit on valid source.
- [ ] `orders/package-info.java` permits dependencies only on `inventory`.
- [ ] `billing/package-info.java` permits dependencies only on `orders`.
- [ ] An explicit rule exists if `inventory` must not reference any remaining application module.
- [ ] An empty `@ApplicationModule(allowedDependencies = {})` is not assumed to mean "forbid all dependencies."
- [ ] `orders` does not import `inventory.internal`; `billing` does not import `orders.internal`.
- [ ] Public `OrderPlaced` or an exposed named interface is used instead of concrete listeners/repositories.
- [ ] At least one **acyclic yet forbidden** dependency was tested and made `verify()` FAIL.
- [ ] A reference into an `internal` package was tested and made `verify()` FAIL.
- [ ] A real module cycle via a field/method type reference was tested and made `verify()` FAIL.
- [ ] Negative probes were **deleted** after testing; baseline tests PASS again.
- [ ] `@ApplicationModuleTest` uses a public stub and `PublishedEvents` to check behavior, not replacing structural gates.
- [ ] When DB/brokers are present, integration tests verify transaction/event effects separately.
- [ ] Maven/Gradle reports show all tests discovered, none skipped.
- [ ] CI quality gate is a required check without `ignoreFailures`, `-DskipTests`, or swallowed exit codes.
- [ ] When architecture legitimately changes, policy/diagrams/tests are reviewed and updated in the same PR.

### 11.4. Self-Check

1. Why can `billing → inventory` violate policy even without creating a cycle?
2. Why can Spring Modulith block `orders → inventory.internal` even though Java compiles it?
3. What two distinct aspects do `allowedDependencies` and public API exposure check?
4. Why should an empty `allowedDependencies` array not be relied upon to infer a zero-dependency guarantee?
5. How can you construct a module cycle starting from the `orders → inventory` dependency?
6. Why is adding an unused import an unreliable negative probe?
7. Why is a test using `assertThrows(..., verify())` unsuitable as a required architecture gate?
8. How does the `billing → orders` arrow in the class graph differ from the `orders → billing` event flow?
9. When should you add an ArchUnit rule for `inventory` instead of relying only on `verify()`?
10. If `verify()` PASSes yet the `PublishedEvents` test FAILs, what is the accurate conclusion?
11. If a fourth module is added cleanly with valid dependencies, will `verify()` necessarily FAIL?
12. What must you verify in Surefire/Gradle reports to be certain the architectural test was not skipped?

**Remember:** "Writing tests to verify dependencies and cycles" must protect **three distinct layers**: module API exposure, whitelisted direct dependencies, and cycle-free architecture. `ApplicationModules.verify()` is the central structural gate; `@ApplicationModule(allowedDependencies=...)` expresses directional constraints; ArchUnit adds explicit rules when outgoing dependencies must be prohibited; `@ApplicationModuleTest`/`PublishedEvents` verify runtime event behavior separately. Consider the exercise complete only once you have intentionally broken the source, seen **the exact JUnit/CI gate turn red**, reverted, and confirmed the baseline PASSes.
