# Identifying Modules in a Legacy Application

When introducing Spring Modulith into a legacy application, the first step is to find the business parts that can become application modules. Legacy source code is often organized by technical layers such as `controller`, `service`, and `repository`, or has evolved over many years with inconsistent packages. If you apply the default detection rules immediately without reviewing the structure, Spring Modulith may recognize technical packages as modules, even though they do not represent business boundaries.

Start by identifying the capabilities, data, and business rules that each group of code owns. Then, map from the current packages to the target modules, use `ApplicationModules` to inspect the model, and migrate piece by piece. Spring Modulith supports `OPEN` modules as a transitional step for existing codebases, allowing access to subpackages to remain while the team gradually establishes clear APIs and boundaries.

After this lesson, you will be able to:

- Distinguish technical-layer packages from business-aligned application modules.
- Identify capabilities, responsibilities, and data ownership in a legacy codebase.
- Evaluate the current package structure using `ApplicationModules`.
- Design target packages aligned with business modules.
- Use `@ApplicationModule(type = OPEN)` in a controlled way during the transition phase.
- Migrate module by module and tighten boundaries with verification.

## 1. Why identify modules before refactoring?

A legacy application often contains multiple structural patterns at the same time:

- Packages split by technical layer: `web`, `service`, `repository`, `entity`.
- Packages split by screen or use case: `order-entry`, `customer-search`, `stock-report`.
- Classes grouped by development history, author name, or older frameworks.
- One business flow spanning multiple packages, while a single package contains code for multiple business domains.

Spring Modulith detects modules based on package arrangement and metadata. Therefore, the package structure must reflect the boundaries the team wants to enforce. If the top-level packages are technical layers, the resulting module model may carry no business meaning.

For example, the current structure:

```text
com.acme.shop
├── ShopApplication.java
├── controller
│   ├── OrderController.java
│   ├── CustomerController.java
│   └── InventoryController.java
├── service
│   ├── OrderService.java
│   ├── CustomerService.java
│   └── InventoryService.java
├── repository
│   ├── OrderRepository.java
│   ├── CustomerRepository.java
│   └── InventoryRepository.java
└── entity
    ├── OrderEntity.java
    ├── CustomerEntity.java
    └── InventoryEntity.java
```

With the default `directSubpackages` detection strategy, the direct subpackages under `com.acme.shop` may be detected as the `controller`, `service`, `repository`, and `entity` modules. This is accurate according to the package structure, but it is usually not the business boundary the team wants.

The goal of the identification step is to find groups with relatively independent business responsibilities—such as `order`, `customer`, and `inventory`—and organize the code so that module-level packages reflect those groups.

## 2. Finding capabilities and business boundaries in the codebase

Do not start by moving classes around one by one based on their names. First, identify the capabilities the application actually provides and determine who is responsible for each business rule.

Some helpful questions:

1. Which features usually change together?
2. Which group of code executes a complete business workflow?
3. Which data has a clear owner responsible for creating, updating, and protecting invariants?
4. Which terms are used consistently across requirements, UI, and source code?
5. When a change is made in this group of code, which other group of code typically has to change?
6. Which module can expose a small contract for other modules to use without revealing its implementation?

For example, in an e-commerce system:

| Capability | Typical responsibilities | Data it may own |
|---|---|---|
| `order` | Create, confirm, cancel, and track order status | Order, OrderLine, OrderStatus |
| `customer` | Manage customer profiles and information | Customer, CustomerAddress |
| `inventory` | Track stock levels and reserve items | StockItem, Reservation |
| `catalog` | Manage products and sales information | Product, ProductCategory |
| `payment` | Initiate and track payment transactions | Payment, PaymentAttempt |

This is an initial hypothesis, not a conclusion based solely on entity names. Check the business flows, transactions, write permissions, and the invariants being protected. An `OrderEntity` table might be used by many screens, but that does not mean all those screens belong to the `order` module; conversely, an entity might merely be the persistence model of another capability.

## 3. Distinguishing business modules from technical layers

A business module typically contains multiple technical layers serving the same capability. Instead of placing all controllers in a global package, place the web adapter inside the module that owns that use case.

For example, the target structure could be:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderController.java
│   ├── OrderService.java
│   ├── Order.java
│   └── internal
│       └── OrderRepository.java
├── customer
│   ├── CustomerController.java
│   ├── CustomerService.java
│   └── Customer.java
└── inventory
    ├── InventoryController.java
    ├── InventoryService.java
    └── internal
        └── InventoryRepository.java
```

The top-level modules are `order`, `customer`, and `inventory`. Subpackages such as `internal`, `web`, `application`, `domain`, or `persistence` are ways to organize code inside a module. They do not become separate application modules unless explicitly declared or selected by an appropriate detection strategy.

It is not required for every module to share the exact same subpackage tree. A small module can keep its classes in the root package; a larger module can separate `domain`, `application`, `web`, and `persistence`. Choose a structure that helps the team understand the module's responsibilities and API, rather than creating empty packages just to make every module look identical.

## 4. Using `ApplicationModules` to inspect the current structure

Before moving packages, build the module model from the main Spring Boot application class:

```java
import org.springframework.modulith.core.ApplicationModules;

class LegacyModuleInspection {

    void inspect() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
    }
}
```

`ApplicationModules` creates an in-memory representation of the module arrangement inferred from packages and metadata. Printing each module helps inspect:

- The module's logical name.
- The selected base package.
- The Spring beans detected within the module.
- Visibility and package structure details.

If the output shows `controller`, `service`, and `repository` as separate modules, it indicates that the root packages currently reflect technical layers. Record this result as a snapshot of the current structure and compare it with your desired capability map.

You can use `ApplicationModules.of(ShopApplication.class).verify()` to check module rules. In a legacy codebase, the first verification run may uncover many violations because packages and references existed before module boundaries were defined. Use that information to build a backlog of items to address; do not rush to ignore all findings or open every module just to make the test pass.

## 5. Mapping from legacy packages to target modules

After identifying capabilities, create a mapping table assigning existing classes to their owning modules. This table helps uncover shared classes, misplaced classes, and tricky dependencies.

For example:

| Current package/class | Target module | Reason |
|---|---|---|
| `controller.OrderController` | `order` | Handles requests for order placement use cases |
| `service.OrderService` | `order` | Orchestrates order creation and confirmation rules |
| `repository.OrderRepository` | `order` | Accesses data owned by order |
| `entity.OrderEntity` | `order` | Represents order state |
| `controller.InventoryController` | `inventory` | Handles inventory operations |
| `service.InventoryService` | `inventory` | Reserves stock and adjusts inventory |
| `repository.InventoryRepository` | `inventory` | Accesses inventory data |
| `service.PricingService` | `pricing` or `catalog` | Needs ownership review of pricing rules before deciding |
| `util.DateHelper` | Undecided | Could be a technical utility or misplaced business logic |

Do not automatically put every `util`, `common`, or `shared` class into a shared module. Determine whether the class represents an independent business concept or is merely a technical utility function. If a class is used by multiple modules but contains business rules, identify the module that owns those rules instead of moving it into a common package to avoid dependencies.

## 6. Choosing how Spring Modulith detects legacy modules

There are three common approaches, depending on how well the package structure aligns.

### Using direct subpackages when feature packages already exist

If the codebase already has capability-based packages beneath the application class package, the default detection is usually sufficient:

```text
com.acme.shop
├── ShopApplication.java
├── order
├── customer
└── inventory
```

Spring Modulith detects each direct subpackage as a module. You do not need to add `@ApplicationModule` just for a package to be detected.

### Using `additionalPackages` when there are multiple root packages

A legacy application may contain independent namespaces, such as business modules in `com.acme.shop` and a set of shared capabilities in `com.acme.shared`. `@Modulithic(additionalPackages = ...)` allows adding extra roots to the module model:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@Modulithic(additionalPackages = "com.acme.shared")
@SpringBootApplication
public class ShopApplication {
}
```

Spring Modulith runs module detection for both the application class package and the additional roots. Check the logical identifiers if two roots have subpackages with the same name; when disambiguation is needed, you can configure fully qualified module names.

### Using explicit or custom detection when packages do not follow conventions

If you only want to recognize explicitly marked packages, configure:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Then, module packages must be marked with `@ApplicationModule` or jMolecules `@Module`. This is useful when a codebase has many direct subpackages under the root, but only some of them are business modules.

If module packages follow a custom naming convention or live in different locations, implement `ApplicationModuleDetectionStrategy` to select the appropriate packages. The strategy receives the root package and returns the packages to be treated as module base packages. Use a custom strategy when the existing package convention can be described clearly and stably; otherwise, restructuring packages is usually easier to understand than a complex filter.

## 7. Using `OPEN` as a controlled transitional step

A legacy application may have numerous cross-references to classes inside subpackages. Switching all modules to `CLOSED` immediately can produce hundreds of access errors, even when the team is just starting to establish boundaries.

Spring Modulith provides the `OPEN` module type primarily for existing codebases gradually migrating toward the recommended package organization. To declare the `inventory` module as open, create `package-info.java` in its root package:

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.inventory;
```

With an `OPEN` module:

- Access from other modules to internal types is more broadly permitted.
- Types in the root package and subpackages are included in the unnamed named interface, except for types explicitly assigned to another named interface.
- API boundaries are not as strict as in a `CLOSED` module.

This lets the team bring a legacy module into the module model without having to move or explicitly expose every subpackage right away. However, if a module stays open indefinitely, other modules may continue depending on repositories, entities, or internal implementations. Therefore, document why the module is open, which packages are still being used, and the target for switching back to `CLOSED`.

Do not open every module just to make verification stop reporting errors. Open only the specific modules being transitioned and continue monitoring the dependency graph, public contracts, and new dependencies.

## 8. Migrating one module slice at a time

You do not need to migrate the entire application in one go. Pick a module with relatively clear boundaries, few incoming dependencies, and sufficient business tests to start with.

A practical roadmap:

1. Select a capability, such as `inventory`, and list its controller, service, repository, entity, and related helper classes.
2. Move those classes into the `com.acme.shop.inventory` package and its subpackages. Keep behavior unchanged in the first step if possible.
3. Run existing tests to confirm the package refactoring did not alter functionality.
4. Build the module model using `ApplicationModules.of(ShopApplication.class)` and verify that `inventory` is detected properly.
5. If needed, temporarily declare `inventory` as `OPEN` to support legacy consumers referencing subpackages.
6. Identify the types that other modules genuinely need; place them in the root package or a named interface.
7. Migrate consumers to the exposed API instead of importing internal implementations.
8. Close the module by removing `type = OPEN`, then run `verify()` to find any remaining internal references.
9. Repeat with the next module.

```mermaid
flowchart TD
    inventory["Select inventory capability"] --> map["Map classes and data"]
    map --> move["Group packages by module"]
    move --> inspect["ApplicationModules: verify detected module"]
    inspect --> open["Temporarily OPEN if legacy consumers need internals"]
    open --> api["Create public API / named interface"]
    api --> migrate["Migrate consumers to API"]
    migrate --> close["Close module and run verify()"]
    close --> next["Select next module"]
```

Each step should produce a small change that can be reviewed and rolled back independently. This helps the team pinpoint which package change caused an issue if a test or business flow fails.

## 9. Handling cross-module dependencies when moving packages

When classes are grouped into business modules, references that previously sat within the same technical package may become cross-module dependencies. Evaluate each dependency in terms of business ownership.

For example, `OrderService` calls `InventoryRepository` directly. Once packages are organized by module, this indicates that `order` is accessing `inventory`'s internal data:

```java
package com.acme.shop.order;

import com.acme.shop.inventory.internal.InventoryRepository;

class OrderService {

    private final InventoryRepository inventoryRepository;
}
```

Instead of exposing the repository, the `inventory` module should provide a business contract:

```java
package com.acme.shop.inventory;

public interface InventoryManagement {

    boolean reserve(String sku, int quantity);
}
```

The `order` module references only that contract:

```java
package com.acme.shop.order;

import com.acme.shop.inventory.InventoryManagement;

class OrderService {

    private final InventoryManagement inventory;

    OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }
}
```

If a module needs to expose multiple API groups, place them in separate named interfaces and declare `allowedDependencies` to restrict consumers. Do not turn an `internal` package into an API simply because one legacy consumer needs a specific class.

## 10. Tracking modularization progress with verification

After grouping packages or changing APIs, create an architecture test:

```java
package com.acme.shop.architecture;

import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the core rules:

- The module-level dependency graph has no cycles.
- Closed modules only reference exposed API packages of other modules.
- Dependencies comply with `allowedDependencies` if declared.

Early on, the test may fail due to pre-existing legacy references. Use the error messages to identify which edges to address first. You can call `detectViolations()` to retrieve the list of violations for reporting or controlled remediation, but you should not ignore all violations as a default state.

Once a module is closed, keep the architecture test in CI so new internal references do not creep back in. If you use a custom detection strategy, `additionalPackages`, or fully qualified module naming, ensure that tests and runtime share the same configuration.

## 11. Signs that module boundaries need a second look

| Sign in the codebase | Question to ask |
|---|---|
| Multiple modules directly import each other's repositories | Which module actually owns the data and write operations? |
| A `common` package contains multiple business services | Do these capabilities have their own owners? |
| Two modules depend on each other | Can a contract or event be moved to the module that owns the concept? |
| One module has a large number of classes from many areas | Is the module bundling too many capabilities together? |
| An `OPEN` module stays open long-term | Which consumers still use internals and which APIs need to be exposed? |
| A module contains only controllers or repositories | Do the packages still reflect technical layers instead of capabilities? |
| The same entity is updated by multiple modules | Is ownership of invariants and transactions clear? |

A good boundary is not necessarily the smallest possible module. Keep parts that change together and jointly protect a set of invariants in the same module. Only split modules when there is a clear reason regarding ownership, rate of change, API, or business lifecycle.

## 12. Legacy module identification checklist

- [ ] Identified the root package of the `@SpringBootApplication` class.
- [ ] Distinguished technical-layer packages from capability-based packages.
- [ ] Listed capabilities and the data owned by each capability.
- [ ] Mapped legacy classes to target modules.
- [ ] Inspected the output of `ApplicationModules.of(...).forEach(System.out::println)`.
- [ ] Chosen a detection strategy suited to the package structure.
- [ ] Identified which modules need temporary `OPEN` status and the specific reason.
- [ ] Defined APIs for consumers to use instead of internal packages.
- [ ] Migrated module by module and tested behavior after each step.
- [ ] Run `ApplicationModules.verify()` and added the architecture test to CI.
- [ ] Planned to close `OPEN` modules once consumers no longer access internals.

## 13. Takeaways

To identify modules in a legacy application, look for capabilities, business rules, and data ownership before changing packages. Module-level packages should reflect business domains, while controllers, services, repositories, and domain models live inside the module. Use `ApplicationModules` to inspect the current structure, adjust root packages or detection strategies when needed, and migrate one capability at a time. `OPEN` can help transition legacy codebases incrementally because it allows subpackage access, but you need a plan to expose APIs and close the modules. Keep `verify()` in CI so the new boundaries remain protected.

## References

- [Spring Modulith Fundamentals – Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Fundamentals – Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.advanced.open)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API – `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith – Quickstart](https://spring.io/projects/spring-modulith/)
