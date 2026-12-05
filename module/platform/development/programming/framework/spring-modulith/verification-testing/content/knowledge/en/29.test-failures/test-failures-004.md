# Module Dependency Errors in ApplicationModules.verify

## Learning Objectives

In the **Test failure** chapter of the **Spring Modulith Verification & Testing** module, not every failing test is caused by a missing Spring bean, misconfigured DataSource, or wrong business assertion. `ApplicationModules.verify()` checks the **dependency structure between application modules**; it can detect a design flaw even when Java compiles and the Spring Boot application still starts up.

After this lesson, you will be able to:

- Understand what kind of contract `ApplicationModules.of(…).verify()` checks and why it differs from `@ApplicationModuleTest`.
- Read dependency violation messages to identify the **source module**, **target module**, **Java type causing the dependency**, and **broken rule**.
- Distinguish three common categories: **accessing non-exposed types of another module**, **module dependency cycles**, and **dependencies absent from `allowedDependencies`**.
- Fix violations using a **public API**, intentional `@NamedInterface`, adjusting dependency direction, or extracting an orchestration module; without widening component scanning to hide the issue.
- Write an architecture test with `ApplicationModules.verify()`, an `@ApplicationModuleTest` checking behavior, and explain why the two tests complement each other.
- Evaluate the consequences of moving packages, relocating interfaces, adding new modules, or altering dependency rules.
- Integrate architecture verification, event assertions, and database/integration tests into CI quality gates to prevent regressions.

## 1. Why Is the Spring Context Green While the Architecture Test Is Red?

A modular monolith project typically places application modules under the application's root package:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── CheckoutService.java
│   ├── OrderPlaced.java
│   └── internal
│       └── OrderRepositoryAdapter.java
├── inventory
│   ├── StockAvailability.java
│   └── internal
│       ├── StockTableReader.java
│       └── StockAvailabilityAdapter.java
└── billing
    ├── BillingFacade.java
    └── internal
        └── InvoiceRepositoryAdapter.java
```

Under Spring Modulith's common default detection, direct subpackages such as `orders`, `inventory`, and `billing` are application modules. Types in the **module's root package** are typically the default public API; subpackages such as `inventory.internal` do not automatically become API exposed to other modules.

Suppose `orders.CheckoutService` directly imports `inventory.internal.StockTableReader`. That type may be declared `public` in Java, so:

1. The Java compiler **does not necessarily report an error**.
2. Spring can scan both beans in a `@SpringBootTest`.
3. Order-processing tests and `PublishedEvents` can still pass.
4. **Yet `ApplicationModules.verify()` may fail** because the `orders` module depends on a type belonging to an unexposed part of `inventory`.

Java visibility validity and **module API boundary** validity are two separate matters.

| Question | Primary verification tool |
| --- | --- |
| Does Java compile the import? | Compiler, build |
| Can Spring create the beans needed for injection? | `@ApplicationModuleTest`, `@SpringBootTest` |
| Does the module depend on exposed APIs and follow the rules? | `ApplicationModules.verify()` |
| Does the service publish the right `OrderPlaced` after processing? | `PublishedEvents` |
| Did the post-commit listener create the data? | `Scenario` and repository/integration tests |

**Do not use one tool's pass result to substitute for another tool's conclusion.**

## 2. At What Layer Does Architecture Verification Operate?

Spring Modulith builds an application module model from your application code, including dependency relationships between types belonging to different modules. `ApplicationModules.verify()` validates that model against the supported architectural rules.

Core concerns to watch for:

- **Cycles between application modules:** for example `orders → inventory → orders`.
- **Accessing types outside the exposed API:** for example `orders` using `inventory.internal.StockTableReader`.
- **Violating the allowed dependencies list:** when authors restrict dependencies via `@ApplicationModule(allowedDependencies = …)`.
- **Additional rules if the project integrates other checks:** rule scope depends on configuration and actual verification dependencies.

### 2.1. Minimal Architecture Test

Assume `ShopApplication` is `@SpringBootApplication` in package `com.example.shop`. Write:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityVerificationTests {

    @Test
    void moduleDependenciesRespectArchitecture() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This is an **architectural** JUnit test; it does not need `@SpringBootTest` or `@ApplicationModuleTest` on this class. It analyzes module structure from the root application class instead of booting a full `ApplicationContext` to invoke services.

Note: a real project must have the Spring Modulith core/test dependencies and package scanning/module detection matching the project's actual layout. If modules are defined using custom detection settings, the verified model must apply the same expected rules; do not assume every project detects modules strictly by default package conventions.

### 2.2. What Does a Failure Mean?

When `verify()` throws an error, it tells you **the module model violated at least one active rule**. It does not on its own indicate:

- `DataSource` failed to connect.
- `@EventListener` did not receive an event.
- `OrderPlaced` has a wrong payload.
- The Spring bean `CheckoutService` was or was not created.

Those aspects require dedicated runtime tests.

```mermaid
flowchart TD
    A["Java source and module model"] --> B["ApplicationModules.of(ShopApplication.class)"]
    B --> C["verify()"]
    C --> D{"Structural violation?"}
    D -->|"Yes"| E["Report source/target module and dependency/rule"]
    D -->|"No"| F["Architecture gate passes"]
    F --> G["Proceed to module behavior tests"]
    G --> H["@ApplicationModuleTest + PublishedEvents"]
    H --> I["DB / listener / integration tests as needed"]
    E --> J["Refactor boundary then re-run verify()"]
```

## 3. Read Dependency Error Messages Instead of Guessing

Depending on the Spring Modulith version and underlying verification libraries, exact error wording may vary. The example below **illustrates the semantic structure of an error**, not verbatim output from a specific run:

```text
Architecture verification failed:

Module 'orders' has a dependency on
  com.example.shop.inventory.internal.StockTableReader
from
  com.example.shop.orders.CheckoutService

The referenced type is not exposed by module 'inventory'.
```

Extract the facts:

| Information | Example | Why does it matter? |
| --- | --- | --- |
| **Source module** | `orders` | Where the dependency is being created |
| **Source type** | `orders.CheckoutService` | Class to inspect and potentially refactor |
| **Target module** | `inventory` | Module owning the referenced type |
| **Target type** | `inventory.internal.StockTableReader` | Leaked implementation detail |
| **Rule** | Unexposed API | This is a boundary violation, not a missing bean |
| **Code location** | Import, field, constructor, method signature, annotation… | Actual site creating the dependency relationship |

**Effective reading workflow:**

1. Identify which application root `verify()` is running against.
2. Read the list of violations, not just the first outer wrapper message.
3. Determine **source module → target module** along the dependency direction.
4. Read the fully qualified name of the accessed type and decide whether it is a public contract.
5. Identify the corresponding rule: API exposure, module cycle, or `allowedDependencies`.
6. Choose the smallest change satisfying the design, then re-run the **same architecture test**.

Do not see `ApplicationModules.verify()` fail and start editing `application-test.yml` or adding `@MockBean`: structural dependencies generally do not change just through Spring bean wiring.

## 4. Case Study A: orders Depends on inventory's internal Package

### 4.1. A Public Class Is Not Necessarily a Public Module API

File `src/main/java/com/example/shop/inventory/internal/StockTableReader.java`:

```java
package com.example.shop.inventory.internal;

import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
public class StockTableReader {

    public boolean isInStock(UUID productId) {
        // Simple illustration: in a real project, this class reads an inventory table.
        return true;
    }
}
```

The class carries the `public` modifier so Java code in other packages can import it. However, it belongs to `inventory.internal`, meaning `inventory`'s implementation area, not an interface `orders` should depend on directly.

Violating code, file `src/main/java/com/example/shop/orders/CheckoutService.java` in its **unfixed** version:

```java
package com.example.shop.orders;

import com.example.shop.inventory.internal.StockTableReader;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final StockTableReader stockTableReader;
    private final ApplicationEventPublisher publisher;

    public CheckoutService(
            StockTableReader stockTableReader,
            ApplicationEventPublisher publisher) {
        this.stockTableReader = stockTableReader;
        this.publisher = publisher;
    }

    public void checkout(UUID orderId, UUID productId) {
        if (!stockTableReader.isInStock(productId)) {
            throw new IllegalStateException("Out of stock");
        }

        publisher.publishEvent(new OrderPlaced(orderId, productId));
    }
}
```

Public event file belonging to `orders`:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        UUID productId) {
}
```

The issue is not in `publishEvent` or the stock check itself: it is **the dependency type in `CheckoutService`'s signature**.

```text
orders.CheckoutService
  └── imports inventory.internal.StockTableReader
        └── internal type, not public API of the inventory module
```

A code review checking only Java compilation will not reliably catch this design flaw. `ApplicationModules.verify()` turns boundary rules into an automated check.

### 4.2. Proper Fix: Expose the Contract as inventory's Public API

Create a public port in the `inventory` root package.

File `src/main/java/com/example/shop/inventory/StockAvailability.java`:

```java
package com.example.shop.inventory;

import java.util.UUID;

public interface StockAvailability {

    boolean isAvailable(UUID productId);
}
```

The implementation remains inside `inventory.internal`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.StockAvailability;
import java.util.UUID;
import org.springframework.stereotype.Component;

@Component
class StockAvailabilityAdapter implements StockAvailability {

    private final StockTableReader reader;

    StockAvailabilityAdapter(StockTableReader reader) {
        this.reader = reader;
    }

    @Override
    public boolean isAvailable(UUID productId) {
        return reader.isInStock(productId);
    }
}
```

Now `orders` only imports the public API:

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final StockAvailability stock;
    private final ApplicationEventPublisher publisher;

    public CheckoutService(
            StockAvailability stock,
            ApplicationEventPublisher publisher) {
        this.stock = stock;
        this.publisher = publisher;
    }

    public void checkout(UUID orderId, UUID productId) {
        if (!stock.isAvailable(productId)) {
            throw new IllegalStateException("Out of stock");
        }

        publisher.publishEvent(new OrderPlaced(orderId, productId));
    }
}
```

> The two versions of `CheckoutService` above represent **before and after refactoring**; they must not coexist in a single project as two classes with the same fully qualified name.

New diagram:

```text
orders.CheckoutService
  └── inventory.StockAvailability          [Public API]
        ↑
inventory.internal.StockAvailabilityAdapter
  └── inventory.internal.StockTableReader   [Implementation detail]
```

The `inventory` module still decides on its own whether to use a database, cache, or HTTP adapter. The `orders` module only knows the "in stock or not" contract. This refactoring typically brings two benefits:

- **Architecture:** dependency goes through an exposed interface, not an implementation.
- **Testing:** `orders`'s `@ApplicationModuleTest` can easily provide a `StockAvailability` stub in the test context.

The second point does not replace the first: a test mocking the old `StockTableReader` bean can make the module test pass yet **does not remove the invalid dependency from the source code**.

### 4.3. When Should a Type Not Be Exposed?

Do not fix every error by moving an entire repository, entity, or adapter from `inventory.internal` up into the `inventory` root package. If a type embeds SQL table details, JPA queries, or internal DTOs, exposing it couples `orders` deeply to inventory's implementation.

Ask: "What **business capability** does the consumer need?" In the example, the answer is `StockAvailability.isAvailable(productId)`, not `InventoryJpaRepository.findById(…)`. Exposing a small port is usually better than exposing a large implementation.

## 5. Case Study B: Circular Dependencies Between Modules

Suppose the team refactored `orders` to call the public port `inventory.StockAvailability`. Later, `inventory` adds a listener importing `orders.OrderPlaced`:

```text
orders.CheckoutService
    └── inventory.StockAvailability

inventory.OrderPlacedListener
    └── orders.OrderPlaced

=> orders → inventory → orders
```

Even when each direction uses only **types in the public API**, two modules can still form a **dependency cycle**. Thus, "every import is public" is **not enough** to conclude the architecture is valid.

### 5.1. Events Do Not Automatically Erase Compile-Time Dependencies

In event-driven designs, a consumer may need to import the producer's public event class. For instance, an `@EventListener` in `inventory` accepting `orders.OrderPlaced` creates a compile-time dependency from `inventory` to `orders`.

Therefore, merely converting a synchronous call into an event listener **does not automatically** break a cycle if the receiving module must still import a type from the publishing module. When `verify()` reports a cycle, examine **all dependency edges**, not only where code uses `@EventListener`.

### 5.2. Reasonable Refactoring Directions

| Design issue | Options to consider | What to verify |
| --- | --- | --- |
| `orders` needs synchronous stock checks, while `inventory` calls back into orders | Extract the workflow calling both modules into a **checkout orchestration module** | `orders` and `inventory` have no circular dependency |
| `inventory` only needs a state event and does not need to call back into orders | Define the event contract in a module with clear ownership/dependency direction, or invert publish/consume roles | Dependency graph forms no cycle |
| Two modules share a very small, stable concept | Consider a shared API module with clear responsibility, avoiding a catch-all "common" dump | Shared module does not become a dumping ground for internal logic |
| Two business areas are actually one cohesive unit | Revisit module boundaries | Do not split modules solely by package names |

There is no single refactoring right for every project. What matters is that **the post-refactoring dependency direction is acyclic under active architectural rules** while preserving business behavior.

### 5.3. Illustrating Extracted Orchestration

An alternative design might be:

```text
checkout (orchestration)
  ├── orders.OrderPlacement
  └── inventory.StockAvailability

orders                         inventory
  (does not import inventory)    (does not import orders)
```

The `checkout` module coordinates the two public APIs. This approach requires careful transaction and event ownership design, yet removes the direct `orders → inventory` edge when business semantics allow separating orchestration.

**Note:** the diagram is an architectural option, not advice to add an extra module for every small system. Only increase complexity when it resolves real responsibility boundaries and observed violations.

## 6. Case Study C: allowedDependencies Restricting Callable Modules

Spring Modulith allows declaring permitted dependencies of an application module. When architecture requires `orders` to depend only on `inventory`, you can declare it in `package-info.java`.

File `src/main/java/com/example/shop/orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory")
package com.example.shop.orders;
```

This example sets the allowlist to the module name `inventory`. If `orders` later imports a public type from `billing`, that dependency may **violate the allowlist** even though `billing`'s type is public.

Example of a disallowed dependency:

```java
package com.example.shop.orders;

import com.example.shop.billing.BillingFacade;

// A class in orders directly uses BillingFacade.
// BillingFacade may be public, yet orders only has allowedDependencies=inventory.
```

This snippet illustrates the **dependency relationship**, not a complete Java class. Key takeaways:

- **Public API** answers "does the target module permit visibility of this type?".
- **`allowedDependencies`** answers "is the source module allowed to depend on the target module?".
- **Cycle checks** answer "do the modules form a cycle?".

The three rules can fail independently; fixing one does not automatically satisfy the others.

### 6.1. Should billing Be Added to allowedDependencies?

Add `billing` only if the **official design** allows `orders` to call billing's public API directly. If `orders` merely wants to announce "an order was placed", it may be better to keep ownership in `orders` and organize a valid event-driven integration flow in another layer.

Do not turn:

```java
@ApplicationModule(allowedDependencies = "inventory")
```

into an overly broad list just to turn the quality gate green. The allowlist exists to prevent accidental coupling; loosening it without an architectural decision removes the safeguard.

### 6.2. Allowed Dependencies Do Not Override Public API Rules

If configuration allows depending on `inventory`, that **does not implicitly** allow `orders` to import everything inside `inventory.internal`. Exposure rules must still be respected. Consequently, `orders → inventory.internal.StockTableReader` remains invalid even when `inventory` is listed in `allowedDependencies`.

## 7. Named Interfaces: Intentionally Exposing a Subpackage

Not every API belongs in a module's root package. When a module has multiple stable API groups, Spring Modulith supports **named interfaces** to intentionally expose a set of types in a subpackage.

Suppose instead of `inventory.StockAvailability`, the module prefers placing its stock-reading API in `inventory.api`.

File `src/main/java/com/example/shop/inventory/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("availability")
package com.example.shop.inventory.api;
```

File `src/main/java/com/example/shop/inventory/api/StockAvailability.java`:

```java
package com.example.shop.inventory.api;

import java.util.UUID;

public interface StockAvailability {

    boolean isAvailable(UUID productId);
}
```

This is an **alternative** to the `inventory.StockAvailability` API in the earlier example, not a requirement to maintain two interfaces simultaneously. A subpackage annotated as a named interface can be exposed as part of the module API under Spring Modulith rules.

If the `orders` module wants to restrict dependencies to a specific named interface, `allowedDependencies` supports referencing a module and interface name using syntax like `inventory :: availability`; use the exact module name and named interface name matching your project's actual definitions and library version.

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory :: availability")
package com.example.shop.orders;
```

**Value of a named interface:** exposes an intentional capability while keeping `inventory.internal` types hidden from consumers. Do not slap `@NamedInterface` onto an entire internal package just to silence errors; evaluate whether those types truly form a stable contract.

## 8. Fixing Architecture Does Not Equal Fixing Spring Bean Wiring

After switching from `StockTableReader` to `StockAvailability`, `ApplicationModules.verify()` may pass while `orders`'s `STANDALONE` `@ApplicationModuleTest` still reports:

```text
Failed to load ApplicationContext
Caused by: UnsatisfiedDependencyException:
  Error creating bean with name 'checkoutService' ...
Caused by: NoSuchBeanDefinitionException:
  No qualifying bean of type
  'com.example.shop.inventory.StockAvailability' available
```

This is a **different error**:

- Before refactoring: `orders` depended on an **internal type** of `inventory` → **architecture violation**.
- After refactoring: `orders` depends on `inventory`'s **public API** → valid dependency, yet a `STANDALONE` test may not bootstrap the implementation in the other module → **missing bean in the test context**.

The fix for the missing bean depends on the goal:

1. **Test `orders`'s isolated contract:** add a `StockAvailability` stub via `@TestConfiguration`.
2. **Test integration with real `inventory`:** use `@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)` when the dependency is modeled directly and the module has the needed infrastructure.
3. **Broader flows:** use an integration test bootstrapping the necessary modules and appropriate datasource/transaction setup.

Do not use `DIRECT_DEPENDENCIES` to "cure" importing `inventory.internal.StockTableReader`; expanding the context provides the bean yet **does not remove the invalid dependency from source code**.

### 8.1. Behavioral Module Test After Fixing the API

The following sample tests `orders`'s `CheckoutService` without requiring `inventory`'s real implementation to bootstrap:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.inventory.StockAvailability;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
@Import(OrdersBehaviorTests.StubInventory.class)
class OrdersBehaviorTests {

    @Autowired
    CheckoutService checkout;

    @TestConfiguration(proxyBeanMethods = false)
    static class StubInventory {

        @Bean
        StockAvailability stockAvailability() {
            return productId -> true;
        }
    }

    @Test
    void publishesOrderPlacedForAvailableProduct(
            PublishedEvents events) {
        UUID orderId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();

        checkout.checkout(orderId, productId);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(e -> orderId.equals(e.orderId())))
                .hasSize(1)
                .allSatisfy(e ->
                        assertThat(e.productId())
                                .isEqualTo(productId));
    }
}
```

The test uses the **public interface** `StockAvailability` and `PublishedEvents` to protect event-publishing behavior. It does not prove real inventory repositories, transactions, or cross-module consistency; those objectives require separate integration tests.

### 8.2. Combining Both Tests — They Do Not Replace Each Other

```text
ModularityVerificationTests
  └── ApplicationModules.of(ShopApplication.class).verify()
      => protects the module dependency graph

OrdersBehaviorTests
  └── @ApplicationModuleTest + PublishedEvents
      => protects contract when inventory returns "in stock"

OrdersInventoryIntegrationTests
  └── @ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)
      => verifies real wiring/side effects between the two modules
```

If module tests pass while the architecture test fails, that signals you must fix **dependency relationships**. If the architecture test passes while a module test fails with `NoSuchBeanDefinitionException`, that signals you must fix **bootstrap/test doubles** for the right scope.

## 9. Diagnosing the Three Violation Groups with One Matrix

| Symptom | What to inspect | Preferred fix | Unsuitable fix |
| --- | --- | --- | --- |
| `orders` imports `inventory.internal.*` | Public API of `inventory`; exposed types | Use a public port/contract or intentional named interface | Adding `@MockBean` and skipping verification |
| `orders → inventory → orders` | Dependency edges from Java source, including event listeners | Reverse dependency direction, orchestrate, adjust domain boundaries | Merely adding `@EventListener` while preserving a cycle |
| `orders` uses `billing` outside `allowedDependencies` | Is the allowlist still aligned with the design? | Remove invalid dependency or update rule with justification | Allowing every module without evaluation |
| Architecture test passes yet Spring test lacks bean | `@ApplicationModuleTest` bootstrap mode, test config | Stub public API or open dependent module | Moving internal implementation into another module |
| Spring context is green yet `PublishedEvents` fails | Business branch, transaction, payload, ID | Fix business logic/assertions | Removing `ApplicationModules.verify()` |
| `Scenario` timeout | Listener in context, commit, async, matching | Check side effects and transaction boundaries | Treating every timeout as a module cycle |

### 9.1. A Single Run Can Report Multiple Simultaneous Violations

If `verify()` reports:

```text
orders -> inventory.internal.StockTableReader
orders -> billing.BillingFacade (not allowed)
inventory -> orders.OrderPlaced
```

then all three layers must be addressed: exposure, allowlist, and cycle. Fixing only the `StockTableReader` import will not necessarily turn the entire architecture gate green.

While refactoring, re-run verification to inspect the **remaining violations** and confirm new edits do not introduce an unexpected dependency edge.

## 10. Step-by-Step Workflow to Fix ApplicationModules.verify Failures

### Step 1 — Preserve the Error and Identify the Test

Run the architecture test directly when execution is permitted. Example commands for later use:

```bash
./mvnw -Dtest=ModularityVerificationTests test
```

Or:

```bash
./gradlew test --tests "com.example.shop.ModularityVerificationTests" --stacktrace
```

These commands are **examples**, not proof this lesson ran tests. Keep logs detailed enough to show the list of modules and offending dependencies.

### Step 2 — Express the Dependency Edge in Architectural Terms

For example:

```text
Source module: orders
Source type: orders.CheckoutService
Target module: inventory
Target type: inventory.internal.StockTableReader
Rule: dependency on an unexposed type
```

Without identifying source and target modules, it is easy to edit the wrong package or expose an unrelated bean.

### Step 3 — Locate Where the Dependency Originates

Sources of dependency to check include:

- Constructor parameters/fields typed with another module's type.
- Imports of cross-module types in method signatures, return types, or generic arguments.
- Class inheritance or implementing interfaces from another module.
- Annotations, configuration, or code directly calling another module.
- Event listeners importing event types owned by another module.

Do not look solely for method calls inside business logic. A dependency already exists from type declarations alone in the source.

### Step 4 — Choose the Right API Boundary

Ask which capability the target module intends to expose. If `inventory` only exposes stock checking, a `StockAvailability` port suffices; do not expose repositories or table readers. If multiple API groups are needed, consider `@NamedInterface`. If the relationship forms a cycle, revisit ownership and orchestration direction.

### Step 5 — Check allowedDependencies

Check whether the source module has `@ApplicationModule(allowedDependencies = …)`. Even a public type can be rejected if its owning module is not on the allowlist. Only update the allowlist after architecturally accepting the dependency.

### Step 6 — Re-run the Architecture Test

`ApplicationModules.verify()` must pass on the post-refactoring module model. If violations remain, read the updated list and handle each edge. Do not tweak configuration to bypass rules just because an assertion is still red.

### Step 7 — Re-run Related Behavior and Integration Tests

After changing dependency types, you may need to update constructor injection and module test `@TestConfiguration`. Once module tests run, use `PublishedEvents` to verify events. For transactions or databases, you may need integration tests checking post-commit outcomes.

### Step 8 — Record the Decision in the Pull Request

A helpful note:

```text
Violation: orders -> inventory.internal.StockTableReader
Reason: orders imported a non-exposed inventory implementation type
Refactor: introduce inventory.StockAvailability as public API
Boundary: inventory implementation remains in inventory.internal
Verification: architecture test + orders module behavior test
Remaining coverage: inventory integration/database test
```

Never write "all tests passed" unless you actually ran verification. Distinguish **edited source** from **verified by build/tests**.

## 11. Common Wrong Fixes

### 11.1. Expanding ApplicationContext to Silence Architecture Errors

`@ApplicationModuleTest(mode = DIRECT_DEPENDENCIES)` can bring beans from other modules into the context, yet `verify()` does not evaluate bean availability. If the invalid internal type import remains, the architecture failure remains.

### 11.2. Moving Every Internal Class to the Public Package

This "turns boundaries green" by erasing boundaries. It forces consumers to depend on entities/repositories and raises the cost of changing implementations. Expose **small, stable contracts**, not entire persistence layers.

### 11.3. Putting @NamedInterface on the Entire Internal Package

`@NamedInterface` is an API design tool, not an exemption toggle. If you expose all of `inventory.internal` just so the verifier passes, the module no longer encapsulates its implementation effectively.

### 11.4. Loosening allowedDependencies Unconditionally

If the team intentionally constrained `orders` to depend only on `inventory`, adding every module to the allowlist destroys coupling control. Every dependency needs an explicit architectural decision.

### 11.5. Assuming Using Events Eliminates Java Dependencies

If an `inventory` listener imports `orders.OrderPlaced`, a static dependency still exists. Event-based communication reduces certain forms of runtime coupling, yet does not automatically remove cycles in the code graph.

### 11.6. Deleting the Architecture Test Because the App Runs Fine

The purpose of `ApplicationModules.verify()` is to block invalid coupling **before** it turns into major deployment issues. A green application context does not prove a valid dependency graph.

### 11.7. Confusing Architecture Violations with NoSuchBeanDefinitionException

A missing bean means Spring has no candidate in the context; an architecture violation means module relationships or API exposure rules are broken. Both errors can coexist after refactoring, yet **they cannot be fixed with a single operation**.

## 12. CI Quality Gates for Architecture and Behavior

The scope of **Spring Modulith Verification & Testing** goes beyond running verify once on a developer's machine. Dependency rules should become a quality gate whenever source code changes.

| Gate | Objective | Failure condition |
| --- | --- | --- |
| **Module architecture** | `ApplicationModules.of(…).verify()` | Added cycle, internal type import, or allowlist violation |
| **Module bootstrap** | `@ApplicationModuleTest` | Missing bean due to test config, profile, or scope |
| **Event contract** | `PublishedEvents` | Missing/duplicate event, wrong payload, or correlation key |
| **Async/event handling** | `Scenario` and listener tests | Consumer fails to process or completes incorrectly |
| **Persistence/integration** | Repository, DB/migration, transaction tests | Side effects not committed or invalid schema |

### 12.1. Recommended CI Workflow

1. Run JUnit architecture tests early to catch invalid dependencies quickly.
2. Run isolated module tests to verify behavior across public boundaries.
3. Run targeted integration tests for modules collaborating directly, especially database and post-commit events.
4. Keep test reports and stack traces accessible to see the **offending rule and dependency edge**.
5. Whenever refactoring packages, public APIs, or module ownership, re-run the architecture gate before merging.

### 12.2. When the Architecture Test Fails in CI

Do not delete the test or ignore the exception right away. Check whether the recent commit:

- Imported `*.internal.*` from another module?
- Used a new public interface whose owning module is absent from `allowedDependencies`?
- Introduced a reverse edge via an event listener, repository adapter, or configuration?
- Moved a class into a package belonging to a different module?
- Broadened `@NamedInterface` in a way that broke API ownership?

At minimum, a fix pull request should state the **original violating edge** and the **post-refactoring dependency graph**.

## 13. Practice Exercises

Perform the following on the `orders`, `inventory`, and `billing` sample application:

1. **Create the architecture test:** write `ApplicationModules.of(ShopApplication.class).verify()` in JUnit without `@SpringBootTest`.
2. **Reproduce internal dependency:** have `orders.CheckoutService` import `inventory.internal.StockTableReader`. Predict why Java compiles while the verifier must block it.
3. **Read the violation:** record source/target modules, target fully qualified type, and the broken exposure rule.
4. **Refactor via public API:** introduce `inventory.StockAvailability`; keep `StockTableReader` and the adapter inside `inventory.internal`. Re-run the architecture test.
5. **Verify behavior:** use `@ApplicationModuleTest` with a `StockAvailability` stub to assert `OrderPlaced` is published exactly once when in stock.
6. **Create a cycle:** add a class in `inventory` importing a public type of `orders` while `orders` already depends on inventory. Analyze why an event listener importing an event type also creates a dependency.
7. **Break the cycle:** try moving coordination logic to an orchestration module or changing ownership/dependency direction. Re-evaluate the architecture graph.
8. **Test allowedDependencies:** set `allowedDependencies = "inventory"` on `orders`, then add an import of public `billing.BillingFacade`. Choose to remove the dependency or update the policy with clear justification.
9. **Named interface:** move the public port to `inventory.api`, declare `@NamedInterface("availability")`, and verify rules permitting that exact API.
10. **Distinguish two failures:** after architecture passes, run a `STANDALONE` test without a stub to observe the missing bean; add a stub or widen bootstrap with a clear test objective.
11. **Integrate into CI:** place the architecture gate before module behavior tests and describe the logs/evidence to preserve on failure.

**Completion criteria:** the learner can pinpoint the cause of each dependency violation, keep internal implementations unexposed, prevent cycles, and avoid fixing verify failures with unrelated bean-wiring edits.

## 14. Self-Check Questions

**Question 1.** `CheckoutService` imports a `public` class in `inventory.internal`. Why can `ApplicationModules.verify()` fail?

**Answer:** `public` in Java does not mean that type belongs to the public API of the `inventory` application module. Internal packages are not exposed under default module rules.

**Question 2.** Does `ApplicationModules.verify()` passing guarantee `@ApplicationModuleTest` will start all required beans?

**Answer:** No. The verifier checks dependency rules; bean availability also depends on bootstrap mode, Spring configuration, profiles, and test doubles.

**Question 3.** Two modules only import each other's public types. Can the architecture still be invalid?

**Answer:** Yes. If they form `orders → inventory → orders`, a module cycle exists even though each individual import uses a public API.

**Question 4.** `orders` is allowed to depend on `inventory` yet imports `inventory.internal.StockTableReader`. Is the allowlist configuration sufficient?

**Answer:** No. `allowedDependencies` and public API exposure are two separate restrictions; dependencies on internal types can still be blocked by the verifier.

**Question 5.** Is moving `StockTableReader` to inventory's root package the preferred fix?

**Answer:** Usually not. It is better to expose a small contract such as `StockAvailability`, keeping readers/repositories inside the internal implementation.

**Question 6.** Does adding `@EventListener` for `orders` in `inventory` to receive `orders.OrderPlaced` necessarily break a cycle?

**Answer:** No. The listener still imports `orders`'s event type, creating a static dependency from inventory back to orders; you must inspect the whole graph.

**Question 7.** When should `@NamedInterface` be used?

**Answer:** When a module wants to intentionally expose a stable group of APIs located in a subpackage, not to expose an entire internal implementation.

**Question 8.** `PublishedEvents` checking `OrderPlaced` passes. Can we remove `ApplicationModules.verify()`?

**Answer:** No. Event assertions verify runtime behavior; the architecture gate protects dependency direction and module boundaries. Both are needed when module quality is the goal.

## Conclusion

**Module dependency errors in `ApplicationModules.verify()`** are flaws in **the dependency design between application modules**, not necessarily Spring startup errors or business logic bugs. Read violations along **source module → target type → target module → rule**, distinguishing internal package access, module cycles, and `allowedDependencies`. Fix them with public ports, intentional named interfaces, reversed dependency directions, or extracted orchestration; avoid exposing repositories or widening component scanning to mask bad architecture. Once verification passes, use `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and database integration tests to safeguard behavior. Building these steps into CI helps catch improper coupling and regressions as soon as code changes.

## References

- [Spring Modulith Reference — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Javadoc — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith Javadoc — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith Javadoc — NamedInterface](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith Reference — Named Interfaces and Module APIs](https://docs.spring.io/spring-modulith/reference/fundamentals.html#fundamentals.application-modules.explicitly-named-interfaces)
