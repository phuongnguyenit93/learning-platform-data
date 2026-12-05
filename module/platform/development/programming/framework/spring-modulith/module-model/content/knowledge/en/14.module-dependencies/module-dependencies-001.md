# Dependency Graph Between `ApplicationModule` Instances

Spring Modulith's dependency graph represents which module needs to use the API of which other module. Each application module is a node; a directed edge from a consuming module to an API-providing module represents a direct dependency relationship. For example, if `checkout` uses `InventoryManagement` from `inventory`, the graph has an edge `checkout → inventory`.

The graph helps visualize the level of coupling between business domains, detect dependency cycles, and identify modules that depend too heavily on other modules. Spring Modulith builds the model from packages and references in the source code, then provides `ApplicationModules.verify()` to check architectural rules on that graph.

After this lesson, you will be able to:

- Explain nodes, edges, and edge direction in a dependency graph between application modules.
- Distinguish between direct dependencies and indirect dependencies.
- Read a module graph and recognize cycles.
- Understand the relationship between public APIs, named interfaces, and dependency edges.
- Build and verify the model using `ApplicationModules`.

## 1. Nodes and edges in a dependency graph

Each `ApplicationModule` is represented as a node. A module can provide APIs to other modules while simultaneously using APIs from a third module.

An edge `A → B` means **module A depends on module B**: code belonging to A uses part of the API exposed by B. The edge direction goes from the consumer to the provider. Therefore, outgoing edges from A show the modules that A needs; incoming edges to B show the modules that need B.

For example, an e-commerce application has four modules:

```text
checkout
inventory
payment
catalog
```

Suppose:

- `checkout` calls the stock reservation API of `inventory`.
- `checkout` calls the payment API of `payment`.
- `inventory` uses the product lookup API of `catalog`.

Dependency graph:

```mermaid
flowchart TD
    checkout["checkout"] --> inventory["inventory"]
    checkout --> payment["payment"]
    inventory --> catalog["catalog"]
```

This graph has three direct edges. There is no direct edge `checkout → catalog` if the code in `checkout` does not reference the API of `catalog`.

Do not read the arrows as function call flows or business processing order. The arrows represent architectural dependency relationships: the module at the tail of the arrow needs the module at the head of the arrow.

## 2. Direct dependencies and indirect dependencies

In the graph above, `checkout` directly depends on `inventory` and `payment`. Because `inventory` depends on `catalog`, `checkout` has an indirect dependency path to `catalog` through `inventory`.

| Source module | Direct dependencies | Indirectly reachable via graph |
|---|---|---|
| `checkout` | `inventory`, `payment` | `catalog` via `inventory` |
| `inventory` | `catalog` | None in this example |
| `payment` | None | None |
| `catalog` | None | None |

An indirect dependency is a path through multiple edges. It indicates that changes in a deeper module can affect the chain of upstream modules if contracts or behaviors propagate through intermediate layers. However, an indirect path does not by itself create a direct dependency in the source code. If `checkout` directly imports a type from `catalog`, the graph will gain an additional edge `checkout → catalog`.

Distinguishing between these two types helps you understand a module's scope. A module with many outgoing edges typically needs many other modules to fulfill its functionality. A module with many incoming edges is typically used by many modules and needs to keep its API stable.

## 3. Where does Spring Modulith detect dependencies from?

Spring Modulith builds the application module model from the application's packages and code structure. A module typically has:

- **Provided interface:** APIs that the module exposes via its root package, named interfaces, Spring beans, or event contracts.
- **Required interface:** APIs of other modules that the module needs to use.
- **Internal implementation:** classes and packages serving internal implementation within the module.

When code in module A references a type exposed by module B, Spring Modulith records a dependency relationship from A to B. Bean relationships and application contracts, such as a consuming module listening to an event type exposed by another module, are also ways modules interact that need to be expressed through APIs.

For example, the `inventory` module exposes a contract in its root package:

```java
package com.acme.shop.inventory;

public interface InventoryManagement {

    boolean reserve(String sku, int quantity);
}
```

The `checkout` module uses that contract:

```java
package com.acme.shop.checkout;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class CheckoutService {

    private final InventoryManagement inventory;

    CheckoutService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    void placeOrder(String sku, int quantity) {
        inventory.reserve(sku, quantity);
    }
}
```

This reference creates the dependency `checkout → inventory`. The `checkout` module does not need to know which repository or reservation algorithm `inventory` uses internally.

## 4. API boundaries determine which edges are valid

An edge can exist in the dependency graph and still violate the architecture. For a `CLOSED` module, other modules may only reference public APIs: the root package and declared named interfaces. An internal subpackage does not become an API just because a Java class inside it has the `public` modifier.

For example, the `inventory` module has:

```text
com.acme.shop.inventory
├── InventoryManagement.java        <- API in root package
├── spi
│   ├── package-info.java            <- @NamedInterface("spi")
│   └── StockReservation.java
└── internal
    └── DefaultStockRepository.java  <- internal
```

Other modules can depend on `InventoryManagement` or `StockReservation` if the named interface `spi` is exposed. Referencing `DefaultStockRepository` from another module is a rule-violating internal access.

Declaring a named interface:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

If `checkout` is configured with an allowlist, it can be restricted to the named interface:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::spi"
)
package com.acme.shop.checkout;
```

Then `checkout` is allowed to reference `inventory::spi`; referencing the root package `inventory` or another module may be disallowed by this allowlist. If you want to allow both the root package and named interfaces, you can declare `inventory::**`.

This shows that the dependency graph is not just a list of related modules. Verification also checks whether edges pass through exposed APIs and whether they are in the allowed dependencies list.

## 5. The module graph must be acyclic

Spring Modulith requires the dependency graph at the application module level to be a directed acyclic graph (DAG). A cycle occurs when you can follow dependency edges and return to the starting module.

For example:

```mermaid
flowchart LR
    order["order"] --> inventory["inventory"]
    inventory --> catalog["catalog"]
    catalog --> order
```

In this example:

- `order` depends on `inventory`.
- `inventory` depends on `catalog`.
- `catalog` in turn depends on `order`.

The three edges form the cycle `order → inventory → catalog → order`. The modules become tightly coupled in a loop: changing one module's contract can ripple through the remaining modules and make responsibility boundaries hard to determine.

To break a cycle, identify the business relationship that is pointing in the wrong direction. Some common approaches:

1. Move shared contracts to the module that owns the right business concept.
2. Have a module publish events and let reacting modules register listeners, instead of creating reverse call dependencies.
3. Extract a stable abstraction into a clearly owned API.
4. Merge modules if they always change together and do not actually have independent boundaries.

You should not merely remove an edge from a diagram by hiding the reference. The source code and contract ownership must be adjusted so the graph reflects the real architecture.

## 6. Creating and inspecting the dependency graph with `ApplicationModules`

Spring Modulith provides `ApplicationModules` to analyze the application and hold the module model in memory. Pass the main Spring Boot class to create the model:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModuleGraphInspection {

    void inspect() {
        var modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
    }
}
```

Printing each module helps inspect its logical name, base package, and the Spring beans belonging to the module. To check dependency relationships and architectural rules, call `verify()`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks at least the following important rules:

- There are no dependency cycles at the application module level.
- Modules only access allowed API packages; referencing internal packages of a `CLOSED` module is rejected.
- If a module declares `allowedDependencies`, direct dependencies must match that list.

When violations occur, `verify()` throws an exception describing the architectural error. You can use `detectViolations()` if you want to collect and process the list of violations in your own way before deciding to throw an error.

## 7. Reading the graph to evaluate coupling

When inspecting a dependency graph, don't just count the number of nodes. Read both incoming edges and outgoing edges:

| Sign | Interpretation | What to examine |
|---|---|---|
| A module has many outgoing edges | The module needs many other modules to perform its function | Check whether responsibilities are too broad or contracts are scattered |
| A module has many incoming edges | Many modules consume this module's API | Keep the API stable and avoid breaking changes |
| Two modules have bidirectional edges | A direct cycle may exist | Split contracts or move communication to events |
| An intermediate module lies on many paths | This module sits on many dependency chains | Check whether it is becoming an overly critical coupling point |
| An edge is only valid due to an overly broad API | The consuming module may know too many details | Narrow the API and use named interfaces |

A graph with few edges does not automatically mean a good architecture. Check whether the edges can be explained by clear business relationships, whether the right module owns the API, and whether a change in one module forces many other modules to be modified as well.

## 8. Summary

A dependency graph represents application modules as nodes and direct dependency relationships as directed edges. An edge `A → B` means A needs an API provided by B. A multi-edge path represents an indirect dependency, but does not by itself create an extra direct edge. Spring Modulith checks that the graph has no cycles, references go through exposed APIs, and dependencies match `allowedDependencies` if a module declares an allowlist. Use `ApplicationModules.of(ShopApplication.class)` to build the model, inspect the modules, and call `verify()` to check architectural boundaries.

## References

- [Spring Modulith Fundamentals – Application Modules and Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Runtime Support – Application Module Initializers](https://docs.spring.io/spring-modulith/reference/runtime.html)
