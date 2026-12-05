# Direct Dependencies and Transitive Dependencies

In a modular monolith, each application module may use the API of several other modules. Some modules are used directly in the source code; others only appear further down a dependency chain. These two cases are called **direct dependencies** and **transitive dependencies**.

Spring Modulith builds the dependency model from references between types belonging to application modules. From that model, you can inspect the modules that a module depends on directly and all the modules reachable across multiple hops. Distinguishing these two scopes helps read coupling accurately, design APIs, and assess the impact when changing a module.

In `SPRING_MODULITH_MODULE_MODEL`, a dependency is understood at the application module level within the same Spring Boot application. This is an architectural relationship between modules, distinct from Maven or Gradle library dependencies declared in a build file.

## 1. Dependencies between two application modules

A module has a dependency on another module when code in the source module references types or contracts belonging to the target module. For example, `order` uses `InventoryAvailability` from `inventory` to check stock before creating an order:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.InventoryAvailability;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryAvailability inventory;

    PlaceOrderService(InventoryAvailability inventory) {
        this.inventory = inventory;
    }

    void place(String sku, int quantity) {
        if (!inventory.hasAvailableStock(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        // Continue processing the order.
    }
}
```

In this example, `order` is the source module (consumer), and `inventory` is the target module (provider). The dependency direction is read from the consuming module to the used module:

```mermaid
flowchart LR
    Order["order"] -->|uses InventoryAvailability| Inventory["inventory"]
```

The arrow `order → inventory` means that changes to the contract `order` uses from `inventory` can affect `order`.

## 2. What is a direct dependency?

A direct dependency is a direct dependency relationship between two modules. Code in the source module references types belonging to the target module without going through an intermediate module.

For example, `order` directly uses the APIs of both `inventory` and `payment`:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.InventoryAvailability;
import com.example.shop.payment.PaymentProcessing;

class PlaceOrderService {

    private final InventoryAvailability inventory;
    private final PaymentProcessing payment;

    PlaceOrderService(
            InventoryAvailability inventory,
            PaymentProcessing payment) {
        this.inventory = inventory;
        this.payment = payment;
    }
}
```

At the module level, the two direct relationships are:

- `order → inventory`
- `order → payment`

The set of direct dependencies of `order` consists of `inventory` and `payment`. These are the modules that `order` directly knows about through references recognized by Spring Modulith in the model.

Direct dependencies are usually the first place to look when evaluating coupling. Each direct relationship makes the source module depend on a contract owned by the target module.

## 3. What is a transitive dependency?

A transitive dependency is a relationship reachable indirectly by following one or more direct dependencies. The source module does not necessarily reference the final module in the chain directly.

Suppose the application has the following relationships:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Order --> Payment["payment"]
    Inventory --> Catalog["catalog"]
    Payment --> Fraud["fraud"]
```

From `order`, we have two dependency paths:

- `order → inventory → catalog`
- `order → payment → fraud`

`catalog` is a transitive dependency of `order` via `inventory`. `fraud` is a transitive dependency of `order` via `payment`. In this example, `order` does not directly reference the APIs of `catalog` or `fraud`.

We can distinguish the sets as follows:

| Scope seen from `order` | Modules |
|---|---|
| Direct dependencies | `inventory`, `payment` |
| Transitive-only dependencies | `catalog`, `fraud` |
| All dependencies (direct and indirect) | `inventory`, `payment`, `catalog`, `fraud` |

In Spring Modulith's API usage, `getAllDependencies()` represents all reachable dependencies, including direct and transitive ones. When referring specifically to the transitive-only portion, understand it as the part present in all dependencies that is not in direct dependencies.

## 4. Reading direct and all dependencies using `ApplicationModule`

`ApplicationModules` creates the model from the application class. Then, look up the module to analyze by its logical name and read the dependency relationships:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDependencyReport {

    void printOrderDependencies() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule order = modules.getModuleByName("order")
                .orElseThrow(() -> new IllegalStateException("order module not found"));

        System.out.println("Direct dependencies of order:");
        order.getDirectDependencies().forEach(System.out::println);

        System.out.println("All dependencies of order:");
        order.getAllDependencies().forEach(System.out::println);
    }
}
```

The two methods answer two different questions:

- `getDirectDependencies()` shows the relationships going directly out from the module under inspection.
- `getAllDependencies()` shows the direct relationships as well as the indirect relationships reachable through intermediate modules.

The returned elements are dependency descriptors in the Spring Modulith model, not just package names. You can iterate over them to print reports or use them in architectural analysis tools.

### Reading dependencies of an intermediate module

With the same model, you can inspect the `inventory` module separately:

```java
ApplicationModule inventory = modules.getModuleByName("inventory")
        .orElseThrow(() -> new IllegalStateException("inventory module not found"));

System.out.println("Direct dependencies of inventory:");
inventory.getDirectDependencies().forEach(System.out::println);

System.out.println("All dependencies of inventory:");
inventory.getAllDependencies().forEach(System.out::println);
```

In the example graph, `inventory` directly depends on `catalog`. If `catalog` does not depend on any other module, both direct and all dependencies of `inventory` show the relationship to `catalog`.

## 5. A transitive path does not create a direct reference

An important point when reading dependencies is not to infer that the source module may directly use every module that appears in all dependencies.

With the graph:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Inventory --> Catalog["catalog"]
```

`order` can reach `catalog` along the path `order → inventory → catalog`. That does not mean code in `order` is allowed to import `catalog` directly. If `order` needs a capability belonging to `catalog`, define the contract and declare an intentional direct dependency.

For example, `order` should call the exposed API of `inventory`; `inventory` is responsible for coordinating with `catalog`. When `order` directly imports types from `catalog`, the model gains an additional edge `order → catalog`, and that dependency must comply with the architectural rules of `order`.

A transitive dependency describes a path in the graph, not access permission inherited from an intermediate module.

## 6. Direct dependencies must go through exposed APIs

A detected direct dependency does not mean it is valid with respect to encapsulation. The consuming module must use the root package or a named interface exposed by the providing module, unless the provider is configured as open.

For example, the `inventory` module has:

```text
com.example.shop.inventory
├── InventoryAvailability.java
└── internal
    ├── InventoryAvailabilityImpl.java
    └── InventoryRepository.java
```

The `order` module should reference `InventoryAvailability` in the root package. If `order` imports `InventoryRepository` in `inventory.internal`, the dependency is still direct, but the access can violate the closed module boundary.

If a subpackage genuinely needs to be shared, the providing module can mark it with `@NamedInterface`. The consuming module declares a dependency on the corresponding named interface, such as `inventory::spi`. If it only wants to use the root package API, the dependency can be `inventory`.

## 7. `allowedDependencies` controls direct dependencies

When a module declares `allowedDependencies`, this list describes the modules or named interfaces that the current module is permitted to depend on. This is an allowlist for the dependency relationships of that module itself.

For example, `order` directly uses `inventory` and `payment`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = { "inventory", "payment" }
)
package com.example.shop.order;
```

If `inventory` depends on `catalog` and `payment` depends on `fraud`, `order` does not need to declare `catalog` or `fraud` just because they appear in all dependencies. They are transitive dependencies through intermediate modules, not direct dependencies of `order`.

If later the code in `order` starts referencing a type in `catalog` directly, the graph changes to include the edge `order → catalog`. When using an allowlist, you must evaluate and declare this direct dependency if it is an accepted architectural relationship.

This keeps the allowlist expressing the contracts a module actually uses, rather than listing every module that might appear at the end of a dependency chain.

## 8. Impact when an intermediate module changes

Transitive dependencies are very useful when assessing impact scope. Given the chain:

```text
order → inventory → catalog
```

`order` does not call `catalog` directly, but changes in `catalog` can affect `order` if they alter the contract that `inventory` uses and impact the API output that `inventory` provides to `order`.

However, not every change in `catalog` propagates to `order`. If `catalog` only changes internal implementation while preserving the contract used by `inventory`, the impact can be contained inside `inventory`.

Therefore, when performing impact analysis:

1. Use direct dependencies to find modules that directly use the contract of the changing module.
2. Use all dependencies or traverse the graph backward to find further upstream modules that might be affected indirectly.
3. Examine the specific contract changing and whether the dependency path uses that contract.
4. Choose appropriate tests for the direct modules and related end-to-end business flows.

All dependencies represent the reachable scope in the graph, not a conclusion that every module in the set will definitely be affected by every change.

## 9. Multiple paths to the same module

A module can be reached through multiple dependency chains. For example:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Order --> Shipping["shipping"]
    Inventory --> Catalog["catalog"]
    Shipping --> Catalog
```

`order` has two paths to `catalog`:

- `order → inventory → catalog`
- `order → shipping → catalog`

`catalog` remains an indirect dependency for `order` if there is no direct reference from `order`. When analyzing impact, the two paths show that changes in `catalog` can affect `order` through two different intermediate modules.

If `order` starts directly referencing `catalog`, that relationship becomes an additional direct dependency, even though `catalog` was already transitively reachable before.

## 10. Avoiding dependency cycles

Direct and transitive dependencies also help reveal dependency cycles. For example:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Inventory --> Catalog["catalog"]
    Catalog --> Order
```

This chain forms the cycle `order → inventory → catalog → order`. When modules depend on each other in a cycle, changing a contract can propagate in multiple directions and business ownership boundaries become hard to understand.

Consider:

- Moving the shared contract to the module that actually owns it.
- Inverting the dependency direction through an appropriate abstraction.
- Using business events when a module needs to react to another module's outcome without a direct reverse call.
- Extracting a responsibility shared across improper boundaries into a module or contract with a clear owner.

Spring Modulith can detect dependency cycles when verifying module structure. Address the design root cause instead of just adding exceptions to ignore the error.

## 11. Distinguishing module dependencies from Maven/Gradle dependencies

The terms direct and transitive also appear in Maven and Gradle, but the scope here is different.

| Aspect | Dependency between application modules | Maven/Gradle dependency |
|---|---|---|
| Subject | Packages/modules inside the application | Artifacts or project dependencies |
| Origin | Type references and relationships recognized by the architectural model | Declarations in build files and the build tool's dependency graph |
| Direct | Source module directly uses target module | Project directly declares an artifact/project dependency |
| Transitive | Target module is reachable via intermediate modules in the module graph | Artifact pulled in through a dependency of a dependency |
| Inspection tool | Spring Modulith and `ApplicationModules` | Maven or Gradle dependency reports |

An application may be a single Maven/Gradle project while still containing multiple application modules inside. `ApplicationModules.getAllDependencies()` is not a Maven/Gradle library dependency report.

## 12. Verifying dependencies with `ApplicationModules.verify()`

After organizing packages and declaring allowed dependencies, verify the model:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the architectural rules supported by Spring Modulith, including disallowed dependencies, internal package access, and dependency cycles. Reading direct/all dependencies helps you understand the graph; `verify()` enforces the designed constraints.

When a test fails, identify the source module, target module, and referenced type. Then check:

1. Is this an intentional direct dependency or a reference that should not exist?
2. Has the source module allowed the dependency on the target module?
3. Is the referenced type in an exposed API package or named interface?
4. Does it create a dependency cycle?
5. Can the relationship be kept through a stable API or moved to events to reduce coupling?

## 13. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| A transitive dependency means the source module directly imports the final module | It only has a path through one or more intermediate modules. |
| `getAllDependencies()` only returns the transitive portion | It includes both direct and transitive dependencies. |
| A module appearing in all dependencies is allowed to be imported | Presence in the graph does not grant direct API access permission. |
| `allowedDependencies` must list every module in all dependencies | The allowlist specifies the direct dependencies that the source module is permitted to make. |
| Module dependencies are the same as Maven/Gradle dependencies | One is a package/module relationship inside the app; the other is a project/artifact relationship in the build. |
| Changing a distant module definitely affects all upstream modules | Impact depends on the changed contract and whether the dependency path actually uses that contract. |
| Having a direct dependency means the dependency is valid | It must also comply with exposed APIs, the allowlist, and the acyclic rule. |

## 14. Checklist for analyzing direct and transitive dependencies

- [ ] Identify the source module to analyze.
- [ ] Use `getDirectDependencies()` to inspect directly referenced modules.
- [ ] Use `getAllDependencies()` to inspect all reachable modules.
- [ ] Distinguish the direct subset from the transitive-only subset.
- [ ] Read arrow direction from consumer to provider.
- [ ] Do not infer direct import permission from a transitive dependency.
- [ ] Confirm that direct dependencies go through exposed API packages or named interfaces.
- [ ] Check `allowedDependencies` on the source module if an allowlist is used.
- [ ] Inspect duplicate paths and dependency cycles.
- [ ] Use all dependencies to support impact scope assessment, then check actual contracts.
- [ ] Run `ApplicationModules.verify()` to confirm architectural rules.

## 15. Conclusion

A direct dependency is a relationship where a source module directly references another module. A transitive dependency is a relationship reachable through one or more intermediate modules. In Spring Modulith, `getDirectDependencies()` shows the direct relationships, while `getAllDependencies()` provides a view that includes both direct and transitive dependencies.

These two scopes help evaluate direct coupling and understand propagating dependency paths. However, a transitive dependency does not grant direct import permission, does not replace exposed APIs, and is not automatically added to the source module's allowlist. Combine graph inspection with `allowedDependencies`, encapsulation, and `ApplicationModules.verify()` to maintain clear module boundaries.

## References

- [Spring Modulith — Fundamentals: Application Module Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `ApplicationModule` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
