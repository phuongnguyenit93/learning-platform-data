# How Does ApplicationModules Represent Module Structure?

In Spring Boot, many classes can reside in the same application and run together in a single `ApplicationContext`. However, not every class should be allowed to depend on every other class. Spring Modulith provides `ApplicationModules` to **read the source code structure, build a model of the application modules, and define the boundaries they must follow**. This model is the starting point for architectural verification with `verify()`.

This lesson belongs to the **Module Model** chapter of the **SPRING_MODULITH_VERIFICATION_TESTING** topic. The overarching goal is to understand the `ApplicationModules` model before using it to check inter-module dependencies, write tests, and integrate architectural rules into CI quality gates.

## 1. Distinguishing Application, Application Module, and ApplicationModules

Spring Modulith organizes a Spring Boot application into logical functional units. For example, a retail application has an `order` module responsible for orders and an `inventory` module responsible for stock.

| Concept | Meaning | In the Example |
| --- | --- | --- |
| Spring Boot application | Starting point to determine source scope and module structure | `ShopApplication` in package `com.acme.shop` |
| *Application module* | A business unit with a provided API, internal implementation, and required dependencies | `order`, `inventory` |
| `ApplicationModule` | An object describing **one** discovered module | The `order` module with its base package, types, interfaces, and dependencies |
| `ApplicationModules` | An object containing and allowing queries over the **collection** of the application's `ApplicationModule`s | The model consisting of `order` and `inventory` |

Key point: a module here is a **logical architectural boundary**, not necessarily matching a Maven module, Gradle module, or Java Platform Module System (JPMS) module. `ApplicationModules` is an analysis model built from source code/bytecode, **not** a booted `ApplicationContext` running business logic.

Each application module has three perspectives:

- **Provided interface (provided API):** types, Spring beans, or events that the module intentionally exposes for other modules to use.
- **Internal implementation:** types serving the module itself, which cannot be accessed directly by other modules under the default closed module model.
- **Required interface (required API):** outgoing dependencies of the module, for example the `order` module referencing `inventory`'s API.

`ApplicationModules` combines this information into an overall picture: **which modules exist, what is allowed to be used, and which module depends on which**.

## 2. ApplicationModules Discovers Module Boundaries from Packages

With the default detection strategy, each **direct sub-package** under the package containing the main Spring Boot class is treated as an application module.

Suppose the source code is laid out as follows:

```text
src/main/java/
└── com/acme/shop/
    ├── ShopApplication.java
    ├── order/
    │   ├── package-info.java
    │   ├── OrderOperations.java
    │   └── internal/
    │       └── DefaultOrderOperations.java
    └── inventory/
        ├── InventoryOperations.java
        └── internal/
            ├── DefaultInventoryOperations.java
            └── InventoryRepository.java
```

When analyzing `com.acme.shop.ShopApplication`, Spring Modulith infers by default:

1. `com.acme.shop.order` is a module with the logical name `order`.
2. `com.acme.shop.inventory` is a module with the logical name `inventory`.
3. `order.internal` and `inventory.internal` are **internal packages of their parent module**, not automatically two peer modules.
4. `public` types in the base package of each module can belong to the exposed API; types in sub-packages are internal by default.

Example of the application class:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Creating the model using the `spring-modulith-core` API:

```java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModules;

public class InspectModules {

    public static void main(String[] args) {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
    }
}
```

Calling `ApplicationModules.of(ShopApplication.class)` builds an **in-memory** model based on the package of the passed class and related Spring Modulith configuration (if any). When printing the `ApplicationModule` instances, developers can inspect their logical names, base packages, recognized Spring beans, and whether they are exposed or internal. This analysis does not require calling `SpringApplication.run(...)`.

> **Scope of applicability:** the "direct sub-package" rule is the **default**. A project can change the detection strategy using `spring.modulith.detection-strategy=explicitly-annotated`, customize `ApplicationModuleDetectionStrategy`, or declare additional root packages. Therefore, check the actual configuration if a package does not appear as expected.

## 3. Modeling the API and Internal Implementation

In this example, `inventory` exposes the contract for checking stock:

```java
// com/acme/shop/inventory/InventoryOperations.java
package com.acme.shop.inventory;

public interface InventoryOperations {
    boolean isAvailable(String sku);
}
```

The implementation resides in the `inventory.internal` sub-package:

```java
// com/acme/shop/inventory/internal/DefaultInventoryOperations.java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.InventoryOperations;
import org.springframework.stereotype.Service;

@Service
class DefaultInventoryOperations implements InventoryOperations {

    @Override
    public boolean isAvailable(String sku) {
        // Illustration; a real application would query inventory data.
        return true;
    }
}
```

The `order` module has a similar public contract:

```java
// com/acme/shop/order/OrderOperations.java
package com.acme.shop.order;

public interface OrderOperations {
    void placeOrder(String sku);
}
```

The implementation in `order` calls through `inventory`'s **exposed API**:

```java
// com/acme/shop/order/internal/DefaultOrderOperations.java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.InventoryOperations;
import com.acme.shop.order.OrderOperations;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final InventoryOperations inventory;

    DefaultOrderOperations(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    @Override
    public void placeOrder(String sku) {
        if (!inventory.isAvailable(sku)) {
            throw new IllegalStateException("Out of stock: " + sku);
        }
        // Order creation logic is omitted to focus on module boundaries.
    }
}
```

With this organization:

| Component | Owning Module | Default Classification | Can Other Modules Reference It? |
| --- | --- | --- | --- |
| `inventory.InventoryOperations` | `inventory` | API in base package, `public` type | Yes, if the dependency is allowed |
| `inventory.internal.DefaultInventoryOperations` | `inventory` | Internal implementation | No |
| `inventory.internal.InventoryRepository` | `inventory` | Internal implementation | No |
| `order.OrderOperations` | `order` | API in base package, `public` type | Yes, if the dependency is allowed |
| `order.internal.DefaultOrderOperations` | `order` | Internal implementation | No |

Spring Modulith allows an internal class of **the same module** to use other APIs or internal implementations within that same module. Restrictions apply to **references crossing module boundaries**. If an internal class is declared `public` for convenient use across packages inside the same module, that **does not automatically** make it a valid API for other modules.

## 4. Representing Structure as a Dependency Graph

When `DefaultOrderOperations` has a constructor taking `InventoryOperations`, the model recognizes a module-level dependency:

```mermaid
flowchart LR
    O["order<br/>API: OrderOperations<br/>Internal: DefaultOrderOperations"]
    I["inventory<br/>API: InventoryOperations<br/>Internal: DefaultInventoryOperations"]
    O -->|"References InventoryOperations"| I
```

The arrow **`order → inventory`** means that `order`'s source code references a type belonging to `inventory`. It does **not** mean `order` owns `inventory`, nor is it necessarily a mandatory runtime call flow for every request.

A useful way to read the model:

- **Node:** a discovered `ApplicationModule`, along with its base package, API, and internal types.
- **Directed edge:** a reference from a type in the source module to a type in the target module, lifted to a relationship between the two modules.
- **Valid edge rules:** the target must be an exposed API and must be within the allowed dependency set if the source module declares `allowedDependencies`.
- **Whole-graph rule:** dependencies between application modules must not form cycles.

Because `ApplicationModules` relies on code analysis, the model can catch errors right in an architectural test, before a user traverses a business flow that triggers the bug. Conversely, relationships that arise only dynamically via reflection or runtime configuration are not necessarily fully represented by static dependency analysis.

## 5. Declaring Which Dependencies Are Allowed

By default, a module can reference the exposed API of another module as long as it does not violate structural rules. To tighten boundaries, declare `@ApplicationModule(allowedDependencies = ...)` in `package-info.java` of the **calling module**.

For example, `order` is only allowed to depend on `inventory`:

```java
// com/acme/shop/order/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.order;
```

Then:

- `order.internal.DefaultOrderOperations` referencing `inventory.InventoryOperations` is **valid**, because `inventory` is allowed and the target type is in the exposed API.
- `order` directly referencing `inventory.internal.InventoryRepository` is **invalid**, even though `order` lists `inventory` in `allowedDependencies`.
- `order` referencing the API of a new `payment` module is **invalid** if `payment` has not been added to the allowed list.

`allowedDependencies` describes **which modules (or named interfaces) a module is permitted to use**, without turning every type inside the target module into public API. The two checks—"which modules can it depend on?" and "which types of that module can it use?"—complement each other.

### When You Need to Expose an API in a Sub-package: Named Interface

Sometimes the `inventory` module wants to expose a group of events in package `inventory.events`, even though it is a sub-package. In that case, use `@NamedInterface`:

```java
// com/acme/shop/inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.inventory.events;
```

Suppose this package contains `public record StockChanged(String sku)`. The `order` module can be permitted to use **both the base package API and the `events` named interface** as follows:

```java
// com/acme/shop/order/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"inventory", "inventory :: events"}
)
package com.acme.shop.order;
```

The string `inventory :: events` refers to the `events` named interface of the `inventory` module. It does not implicitly allow using the base package API; if both are needed, declare `inventory` as well, as in the example. Do not mark `internal` as a named interface just to hide a violation: determine whether it truly is a contract meant to be exposed long-term.

### Two Model Variants to Know

- **Nested application module:** a sub-package can be declared as a nested module using `@ApplicationModule` to manage boundaries inside a large module. Regular sub-packages remain internal packages only.
- **Open application module:** `@ApplicationModule(type = Type.OPEN)` relaxes the rule hiding internal types, which is useful when migrating legacy codebases; this relaxation should be weighed carefully because it weakens encapsulation.

For new applications, start from default closed modules, expose minimal APIs, and use named interfaces when there is a clear reason.

## 6. Querying the ApplicationModules Model

Besides printing the model, we can query it to verify the discovered structure:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleDiscoveryTest {

    @Test
    void discoversBusinessModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("order").isPresent());
        assertTrue(modules.getModuleByName("inventory").isPresent());

        modules.forEach(System.out::println);
    }
}
```

Commonly used operations:

| API | Role |
| --- | --- |
| `ApplicationModules.of(ShopApplication.class)` | Builds the model from the application root |
| `modules.forEach(...)` or `modules.stream()` | Iterates over the set of `ApplicationModule` instances |
| `modules.getModuleByName("order")` | Finds a module by logical name; returns `Optional<ApplicationModule>` |
| `modules.getModuleByType(InventoryOperations.class)` | Finds the module owning a specific Java type |
| `modules.verify()` | Applies architectural rules and throws an exception if violations are detected |
| `modules.detectViolations()` | Obtains the set of violations for custom handling/diagnostics |

Note: a module discovery test only confirms that the model has the expected nodes. To protect **dependency boundaries**, you need to call `verify()`.

## 7. From Model to Architectural Verification

Spring Modulith uses ArchUnit to check relationships between types in the model. Under default configuration, `verify()` focuses on three core rule groups:

1. **No cyclic dependencies between application modules.** For example, `order → inventory → order` forms a cycle and must be eliminated.
2. **No access to internal types from another module.** For example, `order` cannot depend directly on `inventory.internal.InventoryRepository`, even when that Java type is declared `public`.
3. **Respect `allowedDependencies` if declared.** For example, if `order` only allows `inventory`, referencing `payment` is a violation.

Additional rules may depend on libraries present on the classpath, such as integrating jMolecules architectural rules.

Place the following test in `src/test/java/com/acme/shop/ModuleArchitectureTest.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This is a structural test and does not need to boot the entire application with `@SpringBootTest`. If cross-boundary references break the rules, `verify()` fails the test and reports the violating modules and types/relationships so developers can trace the root cause.

### Failure Scenario 1: Piercing an Internal Layer

An **intentionally wrong** example, written in `order`'s package:

```java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.internal.InventoryRepository;

// Suppose InventoryRepository is declared public so Java still compiles.
class DirectInventoryAccess {
    private final InventoryRepository repository;

    DirectInventoryAccess(InventoryRepository repository) {
        this.repository = repository;
    }
}
```

Because `InventoryRepository` belongs to `inventory.internal`, `verify()` detects that `order` is referencing an **unexposed** type of `inventory`. The right fix is for `inventory` to provide an operation via `InventoryOperations` or an appropriate API contract, and have `order` use that contract.

### Failure Scenario 2: Introducing a Dependency Cycle

Suppose `order` calls `inventory.InventoryOperations`; later, a class in `inventory` injects `order.OrderOperations`:

```mermaid
flowchart LR
    O[order] --> I[inventory]
    I --> O
```

Even when both directions go through types in API packages, the module graph still has a cycle. In that case, reconsider the business dependency direction: you can move orchestration responsibility to `order`, publish events for the other side to observe, or redesign the contract in the appropriate module. You should not "fix" it by opening entire modules.

### Distinguishing Types of Tests

| Type | Primary Question | Example Tool |
| --- | --- | --- |
| Architectural verification | "Do packages, APIs, and dependency directions match the design?" | `ApplicationModules.of(...).verify()` |
| Module integration testing | "Does one module work properly when running in a Spring context with selected dependencies?" | `@ApplicationModuleTest` |
| Event, DB, system testing | "Are events processed, data persisted, and business flows executed properly?" | JUnit, Spring Test, integration testing tools |

`verify()` is a **guardrail for structure**; it does not replace business logic testing, data consistency testing, or asynchronous event processing tests. However, when integrated into the CI test command, any change that introduces an invalid dependency will fail the quality gate before code is merged.

## 8. Short Practice: Reading a Module Model Yourself

Given the following structure:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── ProductQuery.java
│   └── internal/ProductJpaRepository.java
├── checkout
│   ├── CheckoutFacade.java
│   └── internal/CheckoutService.java
└── shipping
    ├── ShippingGateway.java
    └── internal/ShippingAdapter.java
```

Suppose `CheckoutService` depends on `ProductQuery` and `ShippingGateway`, while no other module references `checkout` back.

**Self-check questions:**

1. How many application modules does `ApplicationModules` detect by default?
2. Which types are public API in the base packages? Can `ProductJpaRepository` be called directly by `checkout`?
3. Which edges must exist in the dependency graph? Is there any cycle?
4. If `@ApplicationModule(allowedDependencies = "catalog")` is declared for `checkout`, which relationship becomes a violation?

**Suggested answers:**

1. Three modules: `catalog`, `checkout`, and `shipping`.
2. `public` types in the base packages such as `ProductQuery`, `CheckoutFacade`, and `ShippingGateway` can be APIs; `ProductJpaRepository` belongs to `catalog.internal` and cannot be called directly from `checkout`.
3. The two edges are `checkout → catalog` and `checkout → shipping`; by assumption, there are no cycles.
4. The edge `checkout → shipping` violates the rule because `shipping` is not in `allowedDependencies`, even though `ShippingGateway` is a public API type.

## 9. Checklist When Reading and Protecting the Model

- Is the root class passed to `ApplicationModules.of(...)` in the right package enclosing the business modules?
- Does each module have a clear responsibility? Are classes meant to be exposed placed in the API package or an intentionally designed named interface?
- Is any class in another module importing types from `.internal`?
- Do dependency edges point in the right direction without forming cycles?
- Does `allowedDependencies` describe the permitted relationships according to the design?
- Does the `verify()` test run in CI and fail the pipeline when a violation occurs?

**Remember:** `ApplicationModules` is a **verifiable architecture map**. It turns package structure and type references into a set of `ApplicationModule`s and a dependency graph; `verify()` uses that map to protect boundaries against source code changes.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Java API: `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
