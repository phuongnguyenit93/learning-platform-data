# Keeping the Module Model Synchronized with Package Organization

When a development team renames a package, moves a service to another module, or adds a technical package under the application root, the source code structure changes. **Spring Modulith's application module model can change along with it**, even if nobody intentionally edited an architecture diagram. If you only check that the application compiles and runs, several of those changes can slip past code review unnoticed.

Spring Modulith uses `ApplicationModules` to **infer the module model from code, Java package structure, and detection configuration**. To keep the model aligned with design intent, you need a control loop: define which modules must exist, which types belong to which module, which APIs are exposed, and which dependencies are allowed; then verify automatically whenever packages change.

This lesson belongs to the **Module Model** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. It focuses on synchronizing package organization with `ApplicationModules` and using `ApplicationModules.verify()` as a quality gate; `@ApplicationModuleTest`, event, database, and integration tests complement this to prevent behavioral regressions after refactoring.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the relationship between the **application root package**, **module base packages**, **sub-packages**, and the `ApplicationModules` model.
2. Predict the impact of **adding, renaming, moving, or splitting packages** on the module set, APIs, and dependency graph.
3. Distinguish **intentional structural changes** from **architecture drift** caused by accidental refactors.
4. Write JUnit tests verifying the **expected module set**, base packages, and modules owning key types.
5. Apply `@NamedInterface` and `allowedDependencies` to keep public APIs and dependency directions stable.
6. Use `verify()` to detect cyclic dependencies, internal type access, and unlisted dependencies.
7. Organize a package refactoring workflow, architectural change reviews, and CI quality gates.
8. Know when database/event/integration testing is mandatory because `verify()` cannot check runtime behavior.

## 2. What Is the Module Model Inferred From?

Suppose the Spring Boot startup class resides in `com.acme.market`:

```java
package com.acme.market;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class MarketApplication {
}
```

To build the model, an independent inspection class can be used:

```java
package com.acme.market;

import com.acme.market.MarketApplication;
import org.springframework.modulith.core.ApplicationModules;

public class ModuleModelInspect {

    public static void main(String[] args) {
        ApplicationModules modules =
                ApplicationModules.of(MarketApplication.class);

        modules.forEach(System.out::println);
    }
}
```

Under the **default detection strategy**, Spring Modulith scans direct sub-packages of the package containing `MarketApplication` to recognize application modules. Results are based on Java code placed on the analysis classpath, **not** directly on Maven/Gradle project names or scanned Spring bean lists.

| Component | Example | Role |
| --- | --- | --- |
| Application root package | `com.acme.market` | Starting point for module discovery |
| Module base package | `com.acme.market.orders` | Marks the code region belonging to the `orders` module |
| Sub-package | `com.acme.market.orders.internal` | Normally still belongs to `orders` and is internal |
| Module identifier | `orders` | Logical name for querying the module and declaring dependencies |
| Named interface | `orders :: events` | An exposed API portion from a sub-package |
| Module dependency | `orders → inventory` | A type in `orders` references a type owned by `inventory` |

```mermaid
flowchart TD
    R["Application class + application root"]
    J["Java packages and types on classpath"]
    D["Module detection strategy"]
    M["ApplicationModules<br/>modules, APIs, dependencies"]
    V["verify() and model tests"]
    R --> D
    J --> D
    D --> M --> V
```

**The model is a result of actual structure, not a diagram inferred by Spring Modulith from business intent.** If package names or discovery config change, the new model can differ from what the team previously approved.

## 3. Running Example: Three Modules to Protect

The development team agreed on an architecture for a retail system:

- `inventory` owns stock information and provides the `InventoryAvailability` API.
- `orders` owns orders and uses the stock API when placing orders.
- `notifications` listens to public events emitted by `orders`, without accessing `orders`'s repository.

Intended package structure:

```text
src/main/java/
└── com/acme/market/
    ├── MarketApplication.java
    ├── inventory/
    │   ├── InventoryAvailability.java
    │   └── internal/
    │       ├── DefaultInventoryAvailability.java
    │       └── persistence/
    │           └── InventoryRepository.java
    ├── orders/
    │   ├── OrderOperations.java
    │   ├── OrderId.java
    │   ├── events/
    │   │   ├── package-info.java
    │   │   └── OrderPlaced.java
    │   └── internal/
    │       ├── DefaultOrderOperations.java
    │       └── persistence/
    │           └── OrderRepository.java
    └── notifications/
        ├── NotificationOperations.java
        └── internal/
            └── OrderPlacedListener.java
```

Intended code dependency graph:

```mermaid
flowchart LR
    N["notifications"] -->|"orders :: events"| O["orders"]
    O -->|"InventoryAvailability"| I["inventory"]
```

Dependency direction reads from **the module containing the referencing type** to **the module owning the referenced type**. Event flow at runtime may run from `orders` to `notifications`, yet the listener in `notifications` imports `orders`'s `OrderPlaced` type, so the code dependency graph has the edge `notifications → orders`.

### Architectural Contract Table

| Module | Base Package | APIs Used Cross-Module | Internals Forbidden from Other Modules | Allowed Dependencies |
| --- | --- | --- | --- | --- |
| `inventory` | `com.acme.market.inventory` | `InventoryAvailability` | `internal`, `internal.persistence` | Needs no other business modules in this example |
| `orders` | `com.acme.market.orders` | `OrderOperations`, `OrderId`, and `orders :: events` | `internal`, `internal.persistence` | `inventory` |
| `notifications` | `com.acme.market.notifications` | `NotificationOperations` | `internal` | `orders :: events` |

This is the **intended (to-be) model**. To keep it synchronized with the actual (as-is) model, the details in the table must be encoded in packages, annotations, and tests; leaving the table in documentation alone is not enough.

## 4. Java References Determine Inter-Module Relationships

In the `inventory` base package, expose a public interface:

```java
// com/acme/market/inventory/InventoryAvailability.java
package com.acme.market.inventory;

public interface InventoryAvailability {
    boolean available(String sku, int quantity);
}
```

In the `orders` base package, declare contracts:

```java
// com/acme/market/orders/OrderId.java
package com.acme.market.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

```java
// com/acme/market/orders/OrderOperations.java
package com.acme.market.orders;

public interface OrderOperations {
    OrderId place(String sku, int quantity);
}
```

`orders`'s implementation uses `InventoryAvailability`:

```java
// com/acme/market/orders/internal/DefaultOrderOperations.java
package com.acme.market.orders.internal;

import com.acme.market.inventory.InventoryAvailability;
import com.acme.market.orders.OrderId;
import com.acme.market.orders.OrderOperations;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final InventoryAvailability inventory;

    DefaultOrderOperations(InventoryAvailability inventory) {
        this.inventory = inventory;
    }

    @Override
    public OrderId place(String sku, int quantity) {
        if (!inventory.available(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        // Abbreviated: database persistence or event publishing omitted.
        return new OrderId(UUID.randomUUID());
    }
}
```

Architectural analysis identifies `DefaultOrderOperations` as belonging to `orders` and `InventoryAvailability` to `inventory`. The resulting edge is **`orders → inventory`**. It does not depend on how method names or build project folders are named.

What happens if `InventoryAvailability` is moved from `com.acme.market.inventory` into `com.acme.market.orders.internal`? Then that type **changes its owning module**, and the former relationship can become an internal reference within `orders`. More than just a package name changed: **responsibilities and the architectural dependency graph changed too**.

## 5. Which Package Changes Cause Architecture Drift?

### Scenario A — Renaming a Base Package Renames the Module

Suppose the team renames:

```text
com.acme.market.orders
    ↓
com.acme.market.checkout
```

Under the default strategy, `orders` is no longer present as a module; `checkout` may appear instead. Impacts to check:

1. `getModuleByName("orders")` no longer returns the expected result.
2. `allowedDependencies = "orders :: events"` in `notifications` becomes a stale reference to a nonexistent module name.
3. Package imports in listeners, DTOs, and contracts must be updated.
4. Module names in documentation, dashboards, or architectural tests must be reviewed.
5. The business logic itself may not have changed, yet **the module's identity** changed.

**Do not** merely fix `import`s so the project compiles while ignoring dependency lists and model tests. If the rename is intentional, update all dependency declarations and approved baselines in sync.

### Scenario B — Moving a Sub-package Up to Base Package Exposes Public API

Initially:

```text
com.acme.market.orders.internal.persistence.OrderRepository
```

After refactoring:

```text
com.acme.market.orders.OrderRepository
```

If `OrderRepository` is `public`, moving it to the base package turns it into **the default public API** of the `orders` module. The owning module stays `orders`, the module count is unchanged, and the current dependency graph may not yet have an invalid edge.

**Consequence:** `ApplicationModules.verify()` may still pass, even though the package reorganization unintentionally widened the API surface. This is why you need **reviews of sensitive type placements** (repositories, entities, adapters) and additional assertions if package policy must be locked down.

### Scenario C — Moving an API from Base Package Down to a Sub-package

Initially:

```text
com.acme.market.inventory.InventoryAvailability
```

After refactoring:

```text
com.acme.market.inventory.api.InventoryAvailability
```

Under default closed modules, `inventory.api` is **an internal sub-package**, even though its name contains `api` and the interface remains `public`. If `orders` keeps importing the interface after the move, `verify()` can report internal access.

Two sensible fixes:

- Keep cross-module contracts in the `inventory` base package.
- Or expose `inventory.api` as a **named interface** and allow that specific API group in consuming modules.

**Renaming a package to `api` does not automatically create a Spring Modulith public API.**

### Scenario D — Adding a Sibling Package Accidentally Creates a Module

Suppose someone adds:

```text
com.acme.market.common.Strings
com.acme.market.common.ClockProvider
```

Because `common` is a direct sub-package under `com.acme.market`, the default strategy can detect a **fourth `common` module**. `verify()` will not necessarily fail if it causes no cycles or invalid accesses.

The team must decide whether `common` carries an independent architectural responsibility or is just a technical detail. If it is not an intended module, reorganize packages or pick an appropriate detection strategy instead of silently accepting a new node.

### Scenario E — Moving the Startup Class Shifts the Application Root

Initially:

```text
com.acme.market.MarketApplication
```

After refactoring:

```text
com.acme.market.bootstrap.MarketApplication
```

If you still call `ApplicationModules.of(MarketApplication.class)`, the default root is now `com.acme.market.bootstrap`. Packages `com.acme.market.orders`, `inventory`, and `notifications` sit as **siblings**, no longer under the analyzed root.

Dangerous consequence: the model can miss key modules yet `verify()` finds no violations because there are no longer enough nodes to check. You must have **tests confirming the expected module set** to prevent this scenario.

### Scenario F — Switching Detection Strategy Without Annotations

Suppose a project switches to:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Packages not explicitly declared with `@ApplicationModule` or a matching annotation may no longer be detected. If the team has not added metadata on the right base packages, the new model will be **missing modules**, even though Java sources stay in place.

Example metadata on a base package:

```java
// com/acme/market/orders/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.market.orders;
```

When changing strategies, check the node set **before and after**, rather than only running `verify()` on the new output.

## 6. One Change That Does Not Create a New Module: Moving Inside Sub-packages

Not every package refactor alters application module boundaries:

```text
com.acme.market.orders.internal.OrderRepository
    ↓
com.acme.market.orders.internal.persistence.OrderRepository
```

With default closed modules, both paths belong to **the `orders` module** and remain in the internal part. When only changing the placement of `orders`'s persistence details:

- The application module set does not change.
- `orders`'s default public API does not change.
- References between classes **within the same module** stay internal.
- Java code in affected packages still needs updated `import`s.
- Repository, database, transaction, and mapping tests still need to run.

**However**, if the project uses nested modules or a custom detection strategy, results can differ. Query the real model rather than always assuming sub-packages at every depth belong solely to the outermost module.

## 7. Keeping Public APIs Synchronized with Package Structure

In Spring Modulith with closed application modules:

1. `public` types in the **base package** are the default exposed API.
2. Types in **sub-packages** are treated as internal by default, even when Java permits imports.
3. To publish an API group in a sub-package, use `@NamedInterface` or corresponding named interface configuration.

For example, `orders` exposes an event:

```java
// com/acme/market/orders/events/OrderPlaced.java
package com.acme.market.orders.events;

import com.acme.market.orders.OrderId;

public record OrderPlaced(OrderId orderId, String customerId) {
}
```

Declare the named interface on the event package itself:

```java
// com/acme/market/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.market.orders.events;
```

And constrain the `notifications` module:

```java
// com/acme/market/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.acme.market.notifications;
```

This is a **dependency contract keyed by module name and interface name**. If refactored:

```text
com.acme.market.orders.events
    ↓
com.acme.market.orders.integration.events
```

you must re-check `package-info.java` in the new package, the `@NamedInterface("events")` annotation, exported events, consumer imports, and the `orders :: events` string. Moving `package-info.java` while leaving the old `package` line is a package declaration bug, not just an architectural error.

**Named interfaces do not create new application modules.** `orders.integration.events` still belongs to `orders` when no special nested module detection is active.

### Do Not Open an Entire Module to Avoid Updating APIs

Spring Modulith supports *open modules*, yet switching to open merely because a refactor broke internal access weakens boundaries. Prefer moving types that ought to be public to the base package or defining a named interface for **the contract group needing sharing**, keeping entities, repositories, and implementations internal.

## 8. Keeping allowedDependencies Synchronized with Module Names and Directions

The `orders` module in our example is only permitted to call `inventory`'s default API:

```java
// com/acme/market/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.market.orders;
```

For `notifications`, `allowedDependencies = "orders :: events"` permits only the named event API group. Both constraints together with `verify()` help catch:

| Reference | Expected | If Code Is Refactored Wrong |
| --- | --- | --- |
| `orders → inventory.InventoryAvailability` | Valid | If moved down to `inventory.internal`, it becomes internal access |
| `notifications → orders.events.OrderPlaced` | Valid | If `@NamedInterface("events")` is missing, it becomes internal access |
| `orders → notifications.NotificationOperations` | Not in design | `orders`'s `allowedDependencies` forbids it |
| `notifications → orders.internal.OrderRepository` | Not in design | Target type is internal even though `orders` is mentioned in config |
| `inventory → orders.OrderOperations` | Unneeded in design | Risks creating a cycle with `orders → inventory` |

**`allowedDependencies` is placed on the source module** and restricts **outgoing dependencies** of that module. It does not move Java types to another module, create new dependencies, or open access to the target module's internals.

### Dependency Edges Differ from Runtime Data Paths

An event may be emitted from `orders` to `notifications`, yet the listener in `notifications` declares a parameter `OrderPlaced` belonging to `orders`. Thus, the **code dependency edge** is `notifications → orders`. Do not change `allowedDependencies` along runtime data flow without checking which module imports which type.

## 9. Three Test Categories to Combine

`ApplicationModules.verify()` checks structure against rules the framework knows. To keep **the model synchronized with intended packages**, combine it with model contract tests and runtime tests.

| Test Group | Primary Question | Example |
| --- | --- | --- |
| **Discovery/ownership test** | "Which exact modules are discovered and which module owns key classes?" | `orders`, `inventory`, `notifications` exist with expected base packages |
| **Architectural verification** | "Are there any internal accesses, unlisted dependencies, or cycles?" | `ApplicationModules.verify()` |
| **Runtime behavior test** | "Do services, event listeners, database, and transactions run properly after refactoring?" | `@ApplicationModuleTest` and integration tests |

A system can **PASS `verify()` yet FAIL discovery contracts** if a module dropped out of the analysis scope. Conversely, the model may contain the exact three modules yet **FAIL `verify()`** due to a bad import. Both test groups are essential.

## 10. JUnit: Confirming the Expected Module Set

Keep an architectural test in the package containing the application class:

```java
// src/test/java/com/acme/market/ModuleModelContractTest.java
package com.acme.market;

import com.acme.market.inventory.InventoryAvailability;
import com.acme.market.orders.OrderOperations;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleModelContractTest {

    private final ApplicationModules modules =
            ApplicationModules.of(MarketApplication.class);

    @Test
    void discoversExactlyExpectedModules() {
        Set<String> actual = modules.stream()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertEquals(Set.of("inventory", "orders", "notifications"),
                actual);
    }

    @Test
    void keepsCriticalTypesInTheirOwningModules() {
        ApplicationModule orders = modules.getModuleByType(
                OrderOperations.class).orElseThrow();

        ApplicationModule inventory = modules.getModuleByType(
                InventoryAvailability.class).orElseThrow();

        assertEquals("orders",
                orders.getIdentifier().toString());
        assertEquals("com.acme.market.orders",
                orders.getBasePackage().getName());

        assertEquals("inventory",
                inventory.getIdentifier().toString());
        assertEquals("com.acme.market.inventory",
                inventory.getBasePackage().getName());
    }

    @Test
    void mapsNestedPackagesToTheIntendedOwner() {
        ApplicationModule owner = modules.getModuleForPackage(
                "com.acme.market.orders.internal.persistence"
        ).orElseThrow();

        assertEquals("orders",
                owner.getIdentifier().toString());
    }

    @Test
    void verifiesModuleBoundaries() {
        modules.verify();
    }
}
```

### Why Is This Test Helpful?

1. `discoversExactlyExpectedModules()` fails if an unplanned `common` appears or `orders` vanishes after renaming the root.
2. `keepsCriticalTypesInTheirOwningModules()` fails if an important interface is moved into another module.
3. `mapsNestedPackagesToTheIntendedOwner()` confirms how the model maps sub-package names back to owning modules.
4. `verifiesModuleBoundaries()` enforces dependency relationship rules.

**Important limitation:** `getModuleForPackage("...")` answers which module that package maps to according to the model; it **does not necessarily prove a class actually exists inside the stated package**. To confirm a specific type still exists and sits in the right place, use `getModuleByType(SomeClass.class)` or inspect the package of a known type.

If the module set includes dynamic plugins, an assertion checking **strict equality** can be too rigid. In that case, assert the mandatory module set and rules for plugin-provided modules, but **never** auto-generate the expected list from the `ApplicationModules` output of the same run.

## 11. JUnit: Protecting a Package Rule Not Covered by verify()

`verify()` does not automatically forbid moving a `public` type from an internal package up to the base package if no violating dependency exists yet. If package organization mandates that **repositories must stay inside internal persistence regions**, add a dedicated check:

```java
package com.acme.market;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PackagePolicyTest {

    @Test
    void orderRepositoryStaysInternal() throws ClassNotFoundException {
        // Use the fully qualified name because the repository may be package-private.
        Class<?> repository = Class.forName(
                "com.acme.market.orders.internal.persistence.OrderRepository");

        assertEquals("com.acme.market.orders.internal.persistence",
                repository.getPackageName());
    }
}
```

The example assumes `OrderRepository` actually exists in the project as structured above. If the type is moved to another package, `Class.forName(...)` no longer finds the old name and the test fails. This is a *package policy guard*, not a built-in Spring Modulith rule. For projects with many entities/repositories, you can write a custom ArchUnit rule instead of listing every type individually.

**Do not write tests based on nonexistent classes or guessed package names.** If a `persistence` package contains no classes, comparing `getModuleForPackage(...)` does not substitute for checking a type's presence.

## 12. Safe Package Refactoring Workflow

Whenever renaming, moving, or splitting packages affecting application modules, follow an ordered workflow:

1. **State the intent clearly:** just tidying internal structure, or changing business boundaries?
2. **Capture the current model:** note module names, base packages, named interfaces, dependency directions, and any existing errors.
3. **Sketch the new structure:** which modules keep their identity, and which are renamed/split/merged?
4. **Move code and package declarations:** update `package ...;`, imports, annotations, and related bean configuration.
5. **Synchronize metadata:** review `package-info.java`, `@ApplicationModule`, `@NamedInterface`, and `allowedDependencies`.
6. **Synchronize discovery scope:** check application root placement, `additionalPackages`, `ApplicationModuleDetectionStrategy`, and classpath.
7. **Run discovery/ownership tests:** verify the module set and type ownership before checking dependencies alone.
8. **Run `verify()`:** resolve internal access, cycles, and unlisted dependencies.
9. **Run runtime tests:** `@ApplicationModuleTest`, event, repository, transaction, integration, or end-to-end tests per scope.
10. **Review architecture:** update diagrams/baselines only when the change is an approved decision.

```mermaid
flowchart TD
    A["Define refactor and intended contracts"]
    B["Update package structure + metadata"]
    C{"Right module set and ownership?"}
    D{"verify() passes?"}
    E{"Module / event / DB tests pass?"}
    F["Review architectural changes"]
    X["Fix discrepancies"]
    G["Allow merge"]
    A --> B --> C
    C -->|"No"| X --> B
    C -->|"Yes"| D
    D -->|"No"| X
    D -->|"Yes"| E
    E -->|"No"| X
    E -->|"Yes"| F --> G
```

### How to Decide Whether Expected Tests Must Be Updated

| Change | Keep Old Invariants? | When to Update Baseline? |
| --- | --- | --- |
| Moving repository from `internal` to `internal.persistence` | Yes, since it remains in the module and internal | Only if there is a specific policy on persistence paths |
| Renaming `orders` module to `checkout` | No if rename is approved | Once the new name and responsibility are approved |
| Adding sibling `common` | Should warn first | When `common` is genuinely designed as a module |
| Exposing `orders.events` via named interface | Requires reviewing the new API | Once there are clear consumers/contracts |
| Updating `allowedDependencies` to allow an extra target module | Do not update blindly | Only after checking dependency direction and cycle risk |
| Moving `MarketApplication` down to `bootstrap` | Usually keep requiring discovery of the three modules | Only change root config after confirming scope |

**Never use the currently inferred model as "expected" inside the test itself.** If both expected and actual are constructed from the same code, every change is automatically approved and the test stops catching drift.

## 13. Packages and Spring Component Scanning Are Two Separate Matters

When moving packages, a passing architectural test does not guarantee Spring still loads all beans:

| Mechanism | What Does It Check? | How Can Package Refactoring Affect It? |
| --- | --- | --- |
| `ApplicationModules.of(...)` | Package regions, modules, and type relationships | Modules go missing/added or change owner |
| `@SpringBootApplication` / component scan | Discovered Spring beans | Services/handlers fall outside the scan region |
| Spring Data repository scanning | Registered repositories | Repository changes package and stops being scanned |
| JPA entity scanning | Managed entities | Entity changes package and lacks JPA metadata |
| `@ApplicationModuleTest` | Scoped integration context per module | Beans or dependencies fall outside bootstrap scope |

For example, after moving `orders.internal.persistence.OrderRepository` to another package, `verify()` may still pass because the repository still belongs to `orders`. Yet Spring Data/JPA may need matching scan config, and queries, schemas, and transactions can still regress.

**Application module discovery does not mean Spring automatically registers every bean of that module.** Conversely, a bean successfully scanned by Spring does not prove its code obeys Spring Modulith boundaries.

## 14. @ApplicationModuleTest and Events After Package Refactoring

A module test placed in the `orders` package:

```java
// src/test/java/com/acme/market/orders/OrdersModuleTest.java
package com.acme.market.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTest {

    @Test
    void moduleContextStarts() {
        // Add business assertions once beans and test fixtures are configured.
    }
}
```

When refactoring `orders` to `checkout`, if the test stays in the old `orders` package, it may no longer identify the right module under test. Therefore, **moving test packages** and updating fixtures is a mandatory part of refactors that alter module identity.

### Connection to Event Testing

The `notifications` module has a listener:

```java
// com/acme/market/notifications/internal/OrderPlacedListener.java
package com.acme.market.notifications.internal;

import com.acme.market.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @EventListener
    void handle(OrderPlaced event) {
        // Illustrates reacting to the event.
    }
}
```

After moving `OrderPlaced`, you must verify **type references** (architecture), **listener beans** (component scan), **event publishing timing**, **transactions**, and **business outcomes**. `verify()` can detect access into a no-longer-exposed sub-package, yet it does not prove the listener is actually invoked.

### Connection to Database Testing

After moving repositories/entities between sub-packages, check:

- Repositories and entities are still recognized by Spring Data/JPA.
- Transactions still cover required data changes.
- Repositories are not directly imported by other modules after refactoring.
- Test fixtures and corresponding migrations/schemas still work.

A **package refactor** may leave business algorithms untouched yet still break **mapping, wiring, event delivery, or test bootstrap**. Hence, `verify()` alone cannot replace module/integration tests.

## 15. CI Quality Gate: Catching Both Structural and Scope Errors

At least three check groups are recommended in the pipeline:

| Quality Gate | Example Test | Prevents Issue |
| --- | --- | --- |
| **Module model contract** | `ModuleModelContractTest` | Missing/extra modules, classes unexpectedly changing owner |
| **Architecture verification** | `ApplicationModules.of(...).verify()` | Internal access, wrong dependencies, or cycles |
| **Runtime behavior** | `@ApplicationModuleTest` + database/event integration | Broken Spring context, transactions, repositories, listeners |

Example CI with Gradle, when tests belong to the `test` task:

```yaml
name: module-boundaries

on:
  pull_request:

jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'
      - name: Run checks
        run: ./gradlew test
```

The CI snippet is an **illustrative template**: adapt it to the project's Java version, Gradle/Maven tool, network/secrets, and CI policies. If integration tests use database containers or run in a separate task, the pipeline must include those tasks. `verify()` must be in the **mandatory pre-merge** group, not run only when someone remembers to invoke it manually.

### Extra Checks When Using Multiple Maven/Gradle Projects

Spring Modulith analyzes classes on the test **classpath**. If a subproject contains business packages yet is absent from the test classpath, modules inside it can be skipped. Tests for the expected module set will catch this, yet check **build dependencies** first before editing annotations.

For packages outside the application root, consider `@Modulithic(additionalPackages = ...)` or `ApplicationModuleSourceFactory` if you genuinely want them modeled as application modules. Do not just add `@ComponentScan` and assume architecture analysis sources changed along with it.

## 16. Quick Diagnostics When the Model Goes Out of Sync

| Symptom | Common Cause | Resolution Step |
| --- | --- | --- |
| `getModuleByName("orders")` returns no module | Base package renamed, root shifted, or strategy changed | Print the model; inspect the application class package and actual module names |
| Unexpected `common` module appears | New direct sub-package added | Review responsibility, structure, or detection strategy |
| `verify()` reports internal access after moving API into `api` | Sub-package is not public API by default | Use base package or intentional `@NamedInterface` |
| `verify()` reports dependency on old module name | Module renamed yet `allowedDependencies` not updated | Fix name; re-review direction and allowed interfaces |
| `verify()` passes even though repository moved up to base package | API widened without an invalid edge yet | Review package policy or add dedicated checks |
| `@ApplicationModuleTest` boots the wrong module | Test package or base package changed | Update test package and bootstrap scope |
| Spring context lacks beans after refactor | Component/repository/entity scan does not cover them | Check Spring configuration, scans, and test fixtures |
| Event listener stops receiving events | Event type, package, wiring, or publishing timing changed | Run event and transaction tests |
| CI stays green despite a module vanishing | Only `verify()` runs without asserting module discovery | Add module-set/ownership contract tests |

### Error Investigation Workflow

1. Read the actual **package declaration** of the moved class.
2. Identify the **application root** and configured module detection mode.
3. Build `ApplicationModules` and inspect module identifiers and base packages.
4. Look up the owning module of key types via `getModuleByType(...)`.
5. Inspect `package-info.java`, named interfaces, and `allowedDependencies`.
6. Run `verify()`, reading source/target types causing any violation.
7. Run relevant bootstrap, event, database, transaction, or integration tests.
8. Only update the intended model/baseline after the architectural change has been reviewed.

## 17. Practice Exercise: One Refactor, Multiple Drift Forms

Suppose a ticketing system has the structure:

```text
com.example.ticket
├── TicketApplication.java
├── booking/
│   ├── BookingOperations.java
│   ├── BookingId.java
│   ├── events/
│   │   ├── package-info.java  (@NamedInterface("events"))
│   │   └── BookingConfirmed.java
│   └── internal/
│       ├── BookingService.java
│       └── persistence/BookingRepository.java
├── payment/
│   ├── PaymentOperations.java
│   └── internal/PaymentAdapter.java
└── notification/
    └── internal/BookingConfirmedListener.java
```

Intended design:

- Three modules: `booking`, `payment`, `notification`.
- `booking` depends on `payment`'s default API.
- `notification` depends only on `booking :: events`.
- `BookingRepository` and `PaymentAdapter` are internal.

### Proposed Changes

**Change 1:** move `booking.internal.persistence.BookingRepository` to `booking.BookingRepository`.

**Change 2:** move `booking.events.BookingConfirmed` to `booking.integration.events.BookingConfirmed` but forget `package-info.java`.

**Change 3:** rename `com.example.ticket.booking` to `com.example.ticket.reservations` and only update Java imports.

**Change 4:** add `com.example.ticket.common` for shared utility classes.

**Change 5:** move `TicketApplication` into `com.example.ticket.bootstrap` without reconfiguring module discovery.

**Change 6:** move `payment.internal.PaymentAdapter` to `payment.internal.adapters.StripePaymentAdapter`, still inside `payment`.

### Questions

1. In Change 1, is `verify()` guaranteed to report an error? What is the real risk?
2. With Change 2, what architectural risk does `notification`'s listener face?
3. How does Change 3 affect module identifiers and `allowedDependencies`?
4. How many modules can Change 4 add to the default model?
5. Why is Change 5 especially dangerous if the pipeline only runs `verify()`?
6. Does Change 6 introduce a new module? Which types of tests need to run?
7. Propose three CI tests to prevent changes from drifting the model and behavior off-plan.

### Answers and Explanations

1. **Not guaranteed.** `BookingRepository` in the base package as `public` can become default API even if nothing depends on it yet. Public API/package policy review beyond `verify()` is required.
2. The event type moved into a deeper sub-package without a valid named interface declaration. Consumers risk violating the `booking` module's internal access rules.
3. The `booking` module may vanish and `reservations` appear; `booking :: events` in `notification`'s `allowedDependencies` must be reviewed and renamed appropriately.
4. **One new `common` module**, if the direct sub-package contains analyzable classes and no special strategy excludes it.
5. Because the default detection root becomes `com.example.ticket.bootstrap`, the three business modules risk being omitted; `verify()` does not replace checking the expected module set.
6. **No**, under default detection, because the class stays under the `payment` base package. You still need to verify wiring, adapters, transactions, and appropriate database/integration tests.
7. **Discovery/owner contract test**, **`ApplicationModules.verify()`**, and **`@ApplicationModuleTest` + relevant event/DB tests**. If forbidding repositories in base packages is an important invariant, add a package policy test.

### Extension Exercise

You receive a pull request renaming `notification` to `notifications` and adding a new `audit` module. Outline a short review plan: how the expected identifier set changes, how test packages must be updated, which `allowedDependencies` must be edited, and which events/transactions need re-testing.

## 18. Checklist for Keeping Model and Packages Consistent

- [ ] `@SpringBootApplication` placement produces the intended application root.
- [ ] Module base packages are discovered accurately under the active strategy.
- [ ] No modules are unexpectedly added or lost when adding, moving, or renaming packages.
- [ ] Key business classes and API types belong to their proper owning modules.
- [ ] Sub-packages maintain internal visibility; entities/repositories/adapters do not accidentally become public API.
- [ ] Named interfaces are declared in the exact sub-packages meant to be exposed.
- [ ] `allowedDependencies` matches module identifiers and required contracts after refactoring.
- [ ] The dependency graph has no internal imports or unintended cycles.
- [ ] Tests exist for **module set**, **ownership**, **`verify()`**, and critical package policies if needed.
- [ ] `@ApplicationModuleTest` and event/database/integration tests are updated and run after refactoring.
- [ ] Checks reside in the mandatory CI quality gate.
- [ ] Architecture diagrams or baselines are updated only when changes undergo intentional review.

**Remember:** **Package organization is part of Spring Modulith's architectural contract.** Changing packages can change which module owns a type, open or close APIs, rename modules, and alter dependency directions. To keep the model synchronized, verify **the right module set and right ownership** first, use `verify()` to protect structural rules, and run runtime tests to confirm the application still works properly.

## References

- [Spring Modulith Reference — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
