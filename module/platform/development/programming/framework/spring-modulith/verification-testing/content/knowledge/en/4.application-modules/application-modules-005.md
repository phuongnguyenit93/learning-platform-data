# Reading Dependencies Between `ApplicationModule` Instances

## Learning Objectives

After this lesson, you will be able to:

- Explain the meaning and **direction of a dependency** between two application modules in Spring Modulith.
- Retrieve **direct** and **transitive** dependencies from an `ApplicationModule` using `getDirectDependencies(...)` and `getAllDependencies(...)`.
- Use `ApplicationModuleDependencies` to inspect the list of target modules, check whether a dependency exists, and trace back to the Java types that create the dependency.
- Classify dependencies by `DependencyType`, recognizing service calls, entity references, and event listeners.
- Combine dependency reporting with `ApplicationModules.verify()`, `allowedDependencies` rules, and JUnit tests in CI to prevent boundary violations or architectural regressions.

This lesson belongs to the **ApplicationModules** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. Dependency inspection results represent a **static dependency model** detected from source code. It helps clarify coupling direction and isolate architectural issues, but it does not by itself verify event delivery, database access, or external system integrations at runtime.

## 1. What Does a Dependency Between Two Modules Mean?

Suppose the `checkout` module uses an `InventoryReservation` interface exposed by the `inventory` module:

```java
// com.example.store.checkout.internal.CheckoutService
package com.example.store.checkout.internal;

import com.example.store.inventory.InventoryReservation;

class CheckoutService {
    private final InventoryReservation inventory;

    CheckoutService(InventoryReservation inventory) {
        this.inventory = inventory;
    }
}
```

Spring Modulith can detect **`checkout → inventory`**, because a type belonging to `checkout` references a type owned by `inventory`. The arrow means:

> **The source module** needs to know about a type/contract belonging to **the target module**.

Do not read the arrow backwards. If `checkout` calls `inventory`'s API, that does not mean `inventory` depends on `checkout`.

| Term | Meaning | Example |
| --- | --- | --- |
| Source module (*source*) | Module containing the type that creates the reference | `checkout` |
| Target module (*target*) | Module owning the referenced type | `inventory` |
| Direct dependency | A reference from a type in the source to a type in the target | `CheckoutService → InventoryReservation` |
| Transitive dependency | The target depends on a third module; there is a path across multiple modules | `checkout → inventory → catalog` |

One module can have **multiple Java references** to the same target module. Therefore, it is important to distinguish the number of *Java-level dependency edges* from the number of *unique target modules*.

## 2. Running Example: E-Commerce System

Consider the `com.example.store` application:

```text
src/main/java/com/example/store/
├── StoreApplication.java
├── catalog/
│   ├── ProductCatalog.java
│   └── internal/
├── inventory/
│   ├── InventoryReservation.java
│   └── internal/
│       └── InventoryService.java
├── checkout/
│   ├── OrderPlaced.java
│   └── internal/
│       └── CheckoutService.java
└── notifications/
    └── internal/
        └── OrderNotificationListener.java
```

Under the default detection convention, `catalog`, `inventory`, `checkout`, and `notifications` are sibling application modules. In this example:

- `checkout` requires the `InventoryReservation` interface from `inventory`.
- `inventory` requires the `ProductCatalog` interface from `catalog`.
- `notifications` listens to the `OrderPlaced` event published by `checkout`.

```mermaid
flowchart LR
    N["notifications"] -->|"listens to OrderPlaced"| C["checkout"]
    C -->|"uses InventoryReservation"| I["inventory"]
    I -->|"uses ProductCatalog"| P["catalog"]
```

**Reading the diagram:** `checkout` has a direct dependency on `inventory` and a transitive dependency path to `catalog`. `notifications` depends on `checkout`'s **event type** `OrderPlaced`. That does not mean `checkout` has to import or call `notifications`.

### Creating the Application Class as the Scan Entry Point

```java
// src/main/java/com/example/store/StoreApplication.java
package com.example.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

With a class in the root package `com.example.store`, you can build the architectural model:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);
```

Reading `ApplicationModules` does not require starting a Spring context. When running code in a JUnit test, you do not need `@SpringBootTest` just to query dependencies.

## 3. Creating Several Intentional Dependencies

### From `checkout` to `inventory`

```java
// com.example.store.inventory.InventoryReservation
package com.example.store.inventory;

public interface InventoryReservation {
    boolean reserve(String productId, int quantity);
}
```

```java
// com.example.store.checkout.internal.CheckoutService
package com.example.store.checkout.internal;

import com.example.store.inventory.InventoryReservation;
import org.springframework.stereotype.Service;

@Service
class CheckoutService {

    private final InventoryReservation inventory;

    CheckoutService(InventoryReservation inventory) {
        this.inventory = inventory;
    }

    boolean checkout(String productId, int quantity) {
        return inventory.reserve(productId, quantity);
    }
}
```

This is a dependency through the `inventory` module's public API. An implementation of the interface can reside in `inventory.internal`; `checkout` does not need to know the implementation class name or repository.

### From `inventory` to `catalog`

```java
// com.example.store.catalog.ProductCatalog
package com.example.store.catalog;

public interface ProductCatalog {
    boolean exists(String productId);
}
```

```java
// com.example.store.inventory.internal.InventoryService
package com.example.store.inventory.internal;

import com.example.store.catalog.ProductCatalog;
import org.springframework.stereotype.Service;

@Service
class InventoryService {

    private final ProductCatalog catalog;

    InventoryService(ProductCatalog catalog) {
        this.catalog = catalog;
    }

    boolean productExists(String productId) {
        return catalog.exists(productId);
    }
}
```

The reference above creates `inventory → catalog`. Hence there is a path `checkout → inventory → catalog`, even though code in `checkout` **does not import** `ProductCatalog`.

### From `notifications` to `checkout` via an Event

```java
// com.example.store.checkout.OrderPlaced
package com.example.store.checkout;

public record OrderPlaced(String orderId) {}
```

```java
// com.example.store.notifications.internal.OrderNotificationListener
package com.example.store.notifications.internal;

import com.example.store.checkout.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    @EventListener
    void on(OrderPlaced event) {
        System.out.println("New order: " + event.orderId());
    }
}
```

The event object is declared in `checkout`, while the listener belongs to `notifications`. Because the listener references the `OrderPlaced` type, the architectural arrow is **`notifications → checkout`**. Whether the event is actually published or the listener runs successfully must be checked by a separate behavioral test.

## 4. Reading Direct Target Modules

The primary API of this lesson:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

var checkout = modules.getModuleByName("checkout").orElseThrow();

var direct = checkout.getDirectDependencies(modules);
```

`getDirectDependencies(modules)` returns `ApplicationModuleDependencies`, **not** a `List<String>`. This collection describes the actual dependencies detected from types in `checkout` to types in other modules.

To retrieve only **unique target modules**, use `uniqueModules()`:

```java
checkout.getDirectDependencies(modules)
        .uniqueModules()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .forEach(System.out::println);
```

Expected output for the scenario with a single relationship from `checkout`:

```text
inventory
```

In a real application, the result depends on compiled code, module scope, and the reference types detected by the library. If `checkout` adds references to other modules, the list will expand.

### Listing the Direct Dependency Table for the Whole Application

```java
package com.example.store;

import java.util.Comparator;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class DependencyInventoryTests {

    @Test
    void printDirectModuleDependencies() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        modules.stream()
                .sorted(Comparator.comparing(
                        module -> module.getIdentifier().toString()))
                .forEach(source -> {
                    List<String> targets = source
                            .getDirectDependencies(modules)
                            .uniqueModules()
                            .map(target -> target.getIdentifier().toString())
                            .sorted()
                            .toList();

                    System.out.printf("%s -> %s%n",
                            source.getIdentifier(), targets);
                });
    }
}
```

Illustrative result:

```text
catalog -> []
checkout -> [inventory]
inventory -> [catalog]
notifications -> [checkout]
```

This is the **table of direct edges**, equivalent to the diagram in section 2. `catalog -> []` means the model currently sees no dependencies from `catalog` to other modules within the analyzed scope; it does not assert that `catalog` calls no external libraries.

> Do not write tests by comparing the entire `toString()` string of `ApplicationModuleDependencies`. Use the API methods to extract IDs or type details, and sort when a deterministic report is needed.

## 5. Reading Transitive Dependencies

In the chain:

```mermaid
flowchart LR
    C["checkout"] --> I["inventory"]
    I --> P["catalog"]
```

`checkout → inventory` is a **direct** dependency. `checkout → catalog` is a **transitive** relationship through `inventory`; it is not necessarily represented by an `import` statement in the `checkout` package.

Compare the two APIs:

```java
var checkout = modules.getModuleByName("checkout").orElseThrow();

var direct = checkout.getDirectDependencies(modules);
var all = checkout.getAllDependencies(modules);

System.out.println("Direct:");
direct.uniqueModules()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .forEach(System.out::println);

System.out.println("All (including transitive):");
all.uniqueModules()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .forEach(System.out::println);
```

With the references from section 3, the illustrative output is:

```text
Direct:
inventory
All (including transitive):
catalog
inventory
```

| Need | API | Meaning |
| --- | --- | --- |
| View modules directly referenced from the source | `getDirectDependencies(modules)` | Edges originating directly from the source module |
| View all modules reachable along dependency edges | `getAllDependencies(modules)` | Includes both direct and transitive target modules |
| View only one hop or the full dependency path by depth | `getDependencies(modules, DependencyDepth.IMMEDIATE/ALL, ...)` | Control query depth |

The APIs above exist in Spring Modulith versions with the corresponding `ApplicationModuleDependencies` model; consult the Javadoc for your project's exact version. For **Spring Modulith 1.3 and above**, prefer `getDirectDependencies` and `getAllDependencies` over the deprecated `getDependencies(modules, DependencyType...)` overload.

**Note:** Transitive dependencies are useful for understanding architectural paths. You cannot rely on `getAllDependencies()` alone to claim that the source module imports types from every listed module. To pinpoint which edge causes an error, go back to direct dependencies and source/target type details.

## 6. Inspecting Individual Edges: Which Class Depends on Which Class?

`ApplicationModuleDependencies.stream()` returns a stream of `ApplicationModuleDependency`. Each element provides:

- `getSourceType()`: the Java type in the source module creating the dependency.
- `getTargetType()`: the referenced Java type.
- `getTargetModule()`: the application module owning the target type.
- `getDependencyType()`: the dependency kind according to Spring Modulith's classification.

The following test prints each edge clearly:

```java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class DetailedDependencyTests {

    @Test
    void printCheckoutDependencyDetails() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        var checkout = modules.getModuleByName("checkout").orElseThrow();

        checkout.getDirectDependencies(modules)
                .stream()
                .forEach(dependency -> {
                    System.out.printf(
                            "%s -> %s | module=%s | type=%s%n",
                            dependency.getSourceType().getName(),
                            dependency.getTargetType().getName(),
                            dependency.getTargetModule().getIdentifier(),
                            dependency.getDependencyType()
                    );
                });
    }
}
```

A result line might look like:

```text
com.example.store.checkout.internal.CheckoutService -> com.example.store.inventory.InventoryReservation | module=inventory | type=USES_COMPONENT
```

This is an **illustration**, not a fixed output string. Depending on code structure and how ArchUnit collects references, there may be multiple lines targeting one type/module or different relationship kinds. Analyzing `sourceType`/`targetType` information helps locate the code to fix faster than looking only at module names.

### Quickly Checking Whether a Dependency Exists

```java
var direct = checkout.getDirectDependencies(modules);

boolean needsInventory = direct.containsModuleNamed("inventory");
boolean needsCatalogDirectly = direct.containsModuleNamed("catalog");

System.out.println(needsInventory);      // true in this example
System.out.println(needsCatalogDirectly); // false in this example
```

`containsModuleNamed(...)` checks whether a target module is present in the dependency set. Call it on `direct` when asking about **direct dependencies**; if called on `checkout.getAllDependencies(modules)`, `catalog` may appear due to the transitive path.

## 7. Filtering Dependencies by `DependencyType`

Spring Modulith distinguishes reference kinds to support module observation and testing:

| `DependencyType` | Meaning | Typical Example |
| --- | --- | --- |
| `USES_COMPONENT` | Source module uses a component/bean of the target module; the target module may need to be bootstrapped alongside the source | Constructor injection of `InventoryReservation` |
| `ENTITY` | Source module references an entity owned by another module | Using an entity type from an external module |
| `EVENT_LISTENER` | Source module listens to an event published by the target module | `notifications` has an `@EventListener` receiving `OrderPlaced` |
| `DEFAULT` | Other references not belonging to the specific categories above | Certain plain Java type relationships |

Example retrieving only direct dependencies classified as component usage:

```java
import org.springframework.modulith.core.DependencyType;

var checkout = modules.getModuleByName("checkout").orElseThrow();

checkout.getDirectDependencies(modules, DependencyType.USES_COMPONENT)
        .uniqueModules()
        .map(module -> module.getIdentifier().toString())
        .forEach(System.out::println);
```

Or fetch all edges first and then filter:

```java
var allDirect = checkout.getDirectDependencies(modules);

allDirect.withType(DependencyType.USES_COMPONENT)
        .stream()
        .forEach(dependency ->
                System.out.println(dependency.getTargetType().getName()));
```

For event listeners:

```java
var notifications =
        modules.getModuleByName("notifications").orElseThrow();

notifications.getDirectDependencies(
                modules, DependencyType.EVENT_LISTENER)
        .uniqueModules()
        .map(module -> module.getIdentifier().toString())
        .forEach(System.out::println);
```

In a scenario where the event is detected like the example in section 3, the expected output includes `checkout`. If the result is empty, check whether the event type resides in a detected module, whether the listener is recognized under the current Spring/Modulith configuration, and whether the test classpath contains the types to be analyzed.

**Do not equate every dependency with a requirement to bootstrap a Spring context.** An `EVENT_LISTENER` relationship differs from a component relationship: the listener knows the event type in the target module, but merely listening to an event does not necessarily require bootstrapping the event-publishing module when testing the listener module. Therefore, when designing `@ApplicationModuleTest`, you need to understand the **dependency type** as well as the **dependency target**.

## 8. Using Dependencies to Verify Boundaries

Inspecting dependencies helps spot issues before running verification. For example:

```java
// Architecturally invalid: checkout knows internal details of inventory
package com.example.store.checkout.internal;

import com.example.store.inventory.internal.StockRepository;

class CheckoutService {
    private final StockRepository repository;

    CheckoutService(StockRepository repository) {
        this.repository = repository;
    }
}
```

Even though `StockRepository` is declared `public` so Java compiles, it still resides in an internal package of the `inventory` module. The `checkout → inventory` relationship still exists, but the target type does not belong to the API exposed by that module.

The fix is to have `checkout` depend on `InventoryReservation` in the base package `com.example.store.inventory`, while keeping the repository inside `inventory.internal`.

`ApplicationModules.verify()` can catch the following violations:

1. **Cyclic dependencies**: for example `checkout → inventory → catalog → checkout`.
2. **Access to internal types of another module** when that module has not exposed a corresponding access surface.
3. **Dependencies outside the allowed list** if `@ApplicationModule(allowedDependencies = ...)` has been configured.

Write the test:

```java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesMustBeValid() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

A cyclic dependency will fail the test even if every individual edge uses a public API. That is why you must inspect the **entire graph**, not just relationships from a single source module.

### Explicitly Declaring Allowed Modules

In the example, if `checkout` is only allowed to depend on `inventory`, you can add to `checkout`'s base package:

```java
// com.example.store.checkout.package-info
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.example.store.checkout;
```

When `checkout` code accidentally adds a dependency on `catalog` or `notifications`, `verify()` will detect a relationship outside the allowed list. An `allowedDependencies` list does not grant direct access to another module's internal packages; API exposure rules still apply.

If dependencies are configured via *named interfaces* or open modules, public surface verification may behave differently. Read your project's actual rules and consult the Javadoc matching your Spring Modulith version.

## 9. Writing Tests to Block Unexpected Dependencies

Sometimes `verify()` is not strict enough for a team's specific requirements: a new dependency that is **valid under default rules** can still violate the intended design direction. You can write tests checking `checkout`'s direct target modules:

```java
package com.example.store;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Set;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDependencyContractTests {

    @Test
    void checkoutDependsDirectlyOnlyOnInventory() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        var checkout = modules.getModuleByName("checkout").orElseThrow();

        Set<String> directTargets = checkout
                .getDirectDependencies(modules)
                .uniqueModules()
                .map(module -> module.getIdentifier().toString())
                .collect(Collectors.toSet());

        assertEquals(Set.of("inventory"), directTargets);
    }

    @Test
    void catalogIsReachableTransitivelyFromCheckout() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        var checkout = modules.getModuleByName("checkout").orElseThrow();

        assertTrue(checkout.getAllDependencies(modules)
                .containsModuleNamed("catalog"));
    }
}
```

The first test confirms the list of **direct targets** (not confused with transitive dependencies). The second test describes a path in the sample architecture; keep it only if `checkout → inventory → catalog` is an agreed constraint rather than a temporary implementation detail.

To avoid over-constraining the architecture, you can check only truly mandatory rules, such as `checkout` must not directly depend on `notifications`:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;

assertFalse(checkout.getDirectDependencies(modules)
        .containsModuleNamed("notifications"));
```

Combining graph assertions with `verify()` catches both **dependency direction regressions** and **default architectural violations**.

## 10. Integrating Dependency Verification into CI

Organize two complementary tests:

| Test | Question Verified | When Does It Need Updating? |
| --- | --- | --- |
| `ModuleDependencyContractTests` | Does the module directly and transitively depend only on the intended design targets? | When the team approves changing direction or adding/removing a relationship |
| `ModuleArchitectureTests` | Does the graph have cyclic dependencies, invalid API access, or `allowedDependencies` violations? | Usually no edits needed if source code is fixed to be valid |

Run in the existing Java test pipeline:

```bash
./gradlew test
```

Or with Maven Wrapper:

```bash
./mvnw test
```

These commands assume the project has Spring Modulith, JUnit 5, and the corresponding test task configured. When a violation causes either test to fail, CI must report failure so code review has a chance to adjust before integrating the change.

**Limits of static testing:** Even when the dependency graph is valid, the application can still fail when connecting to a database, handling transactions, publishing events, or calling external APIs. Use `@ApplicationModuleTest` and event/database integration tests for those behaviors. Reading `DependencyType.EVENT_LISTENER` does not replace testing that an event is actually published and consumed successfully.

## 11. Common Pitfalls and How to Diagnose Them

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `getDirectDependencies` is empty even though links are expected | Classes are not compiled/outside scan scope, or there is no static reference to types in another module | Check root package, Java type packages, and relationships in code |
| Two or more lines appear for the same target module | Multiple types/relationships in the source reference the same target module | Use `uniqueModules()` when a module-level report is needed |
| `getAllDependencies` contains `catalog` but direct does not | `catalog` is reached through an intermediate module | Inspect `inventory.getDirectDependencies(modules)` to trace the path |
| Graph is inverted compared to expectations | Source → target direction was read backwards, especially for events | Check `getSourceType()`, `getTargetType()`, and `getTargetModule()` |
| `verify()` reports internal access | Source module imports a type from another module's `internal` sub-package | Switch to an API in the root package or an exposed named interface |
| `verify()` reports a cycle | A chain of module dependencies loops back to the starting module | Draw the graph, adjust responsibilities/call direction; consider events where appropriate |
| Dependency is flagged as disallowed | The module's `allowedDependencies` does not include the target module | Review the architectural contract, fix code, or update constraints if approved |
| Graph is valid, but integration test fails | Static dependency analysis does not run databases/brokers | Add runtime tests with the required scope |

### Three Steps When Investigating an Unexpected Edge

1. **Identify the edge:** print `source module ID → target module ID` from `getDirectDependencies(modules).uniqueModules()`.
2. **Find the types creating the edge:** iterate `.stream()` and read `getSourceType().getName()`, `getTargetType().getName()`.
3. **Check against the module contract:** verify whether the target type is public API or internal, and whether a cycle or `allowedDependencies` rule applies; then re-run `verify()`.

## 12. Hands-On Exercise

**Context:** The e-commerce system consists of `catalog`, `inventory`, `checkout`, and `notifications`. The team wants to prevent `checkout` from using `catalog` directly and ensure `notifications` is not called back by `checkout`.

**Requirements:**

1. Create the package structure and the `ProductCatalog`, `InventoryReservation` interfaces as shown in sections 2–3.
2. Write `DependencyInventoryTests` printing every module-level direct edge in ascending name order.
3. Use `checkout`'s `getDirectDependencies(modules)` and `getAllDependencies(modules)` to explain the difference between the two result sets.
4. Use `stream()` from `ApplicationModuleDependencies` to print the source type, target type, target module, and dependency type.
5. Add a listener for `OrderPlaced` in `notifications`; explain why the dependency direction is `notifications → checkout`.
6. Write an assertion that `checkout` depends directly only on `inventory`; add `verify()` to the architecture test.
7. Intentionally add an import from `checkout` to `catalog.internal` on a practice branch; run the test, read the error, and then fix it using the appropriate module's public API.
8. Try adding an edge that creates a cycle, such as `catalog → checkout`; observe the test detecting the cycle, then restore the valid model.

**Completion Criteria:** You can distinguish between *direct edges* and *transitive paths*, explain event dependency direction, locate the source/target classes causing a reference, and write a quality gate for critical architectural rules.

## 13. Self-Check Questions

1. Why can `checkout.getAllDependencies(modules)` contain `catalog` even if `CheckoutService` does not import any class from `catalog`?
2. What scenario does `ApplicationModuleDependencies.uniqueModules()` address when one module references multiple classes from the same target module?
3. In a model where `notifications` listens to the `OrderPlaced` event from `checkout`, which dependency arrow is detected?
4. Why can a `public` Java type inside `inventory.internal` still cause `verify()` to fail if `checkout` uses it?
5. What is the difference between `getDirectDependencies(modules, DependencyType.USES_COMPONENT)` and `getDirectDependencies(modules).uniqueModules()`?
6. Why do `ModuleDependencyContractTests` and `ApplicationModules.verify()` not replace `@ApplicationModuleTest` or database connection tests?

## Summary

To inspect dependencies between `ApplicationModule` instances, build an `ApplicationModules` model, retrieve the source module with `getModuleByName(...)`, and call **`getDirectDependencies(modules)`** to read actual edges. Use `uniqueModules()` when you need a list of target modules, `stream()` to locate the Java types forming an edge, `getAllDependencies(modules)` to inspect transitive dependencies, and `DependencyType` to understand the role of a relationship. Once you understand the graph, integrate **`verify()`**, `allowedDependencies`, and JUnit assertions into CI to prevent invalid dependencies and regressions. `@ApplicationModuleTest`, event tests, and database tests continue to verify runtime application behavior.

### References

- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — ApplicationModuleDependencies API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependencies.html)
- [Spring Modulith — ApplicationModuleDependency API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html)
- [Spring Modulith — DependencyType API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
