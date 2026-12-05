# No Cycles at the Module Level

An application module should depend on other modules in a clear direction. When those relationships are represented as a dependency graph, the graph must not contain any cycles. Spring Modulith checks this rule when you call `ApplicationModules.verify()`: closed modules must form a directed acyclic graph (DAG).

A cycle can be direct, such as `order → inventory → order`, or indirect across multiple modules, such as `order → inventory → catalog → order`. Regardless of how many edges are on the path, if it is possible to return to the starting module, the graph contains a cycle. Eliminating cycles gives business boundaries a stable dependency direction that is easier to understand and evolve.

After this lesson, you will be able to:

- Explain the acyclic dependency graph rule at the application module level.
- Identify direct cycles and indirect cycles.
- Distinguish module-level cycles from cyclic relationships among classes inside a single module.
- Use `ApplicationModules.verify()` to detect violations.
- Trace the edges creating a cycle and choose an appropriate refactoring approach.
- Understand why changing a module to `OPEN` is not a way to fix a cycle.

## 1. The Module-Level Dependency Graph Must Be a DAG

Spring Modulith treats each application module as a node. If module A uses an API exposed by module B, the graph has a directed edge `A → B`. The edge direction goes from the consumer module to the provider module.

A graph with no cycles is called a directed acyclic graph (DAG). A DAG makes it possible to determine a dependency order: provider modules can be reasoned about before consumer modules. This helps with understanding structure, controlling change, and organizing independent modules.

For example, `checkout` uses `inventory` and `payment`; `inventory` uses `catalog`:

```mermaid
flowchart TD
    checkout["checkout"] --> inventory["inventory"]
    checkout --> payment["payment"]
    inventory --> catalog["catalog"]
```

This graph has no path returning to an originating node. `checkout` can depend on `inventory` and `payment`; `inventory` depends on `catalog`. `catalog` and `payment` do not need to depend back on `checkout`.

A module can have multiple direct and transitive dependencies. That does not violate the DAG rule as long as no path leads back to the source module.

## 2. Identifying Direct and Indirect Cycles

A direct cycle occurs when two modules depend on each other:

```mermaid
flowchart LR
    order["order"] --> inventory["inventory"]
    inventory --> order
```

The two edges `order → inventory` and `inventory → order` form a cycle. One module needs the other module's API, and the other module also needs an API back. The two boundaries are no longer independent in dependency direction.

An indirect cycle can pass through multiple modules:

```mermaid
flowchart LR
    order["order"] --> inventory["inventory"]
    inventory --> catalog["catalog"]
    catalog --> pricing["pricing"]
    pricing --> order
```

In this example, no pair of modules necessarily depends directly on each other. However, the path `order → inventory → catalog → pricing → order` still returns to `order`, so the entire graph contains a cycle.

When reading a diagram, do not look only for two opposite arrows between the same pair of nodes. Follow longer paths as well. Just one path capable of returning to the starting node is enough to form a cycle.

## 3. Module-Level Cycles Differ from Cycles Within a Module

Spring Modulith's acyclic rule applies to the dependency graph between application modules. It is not a rule forbidding all cyclic call relationships among classes across the entire codebase.

For example, two classes located inside the same `order` module can reference each other:

```text
com.acme.shop.order
├── OrderService.java
└── OrderPolicy.java
```

If `OrderService` uses `OrderPolicy` and `OrderPolicy` also uses an abstraction belonging to the same `order` module, this is an internal relationship. It does not create a cycle between two application modules because both types belong to the single `order` node.

Conversely, if `OrderService` references `InventoryManagement` from the `inventory` module, and a type in `inventory` references an API of `order`, the module graph has the cycle `order ↔ inventory`.

This distinction helps you interpret verification messages accurately. A module may still have internal code that needs refactoring due to class coupling, but that is a different issue from the acyclic rule between application modules.

## 4. `ApplicationModules.verify()` Checks for Cycles

Create the module model from the main Spring Boot class and call `verify()`:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    void verifiesApplicationStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In a project, place this call inside a JUnit test to verify architecture alongside the automated test suite:

```java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks the module arrangement, including dependency rules and the absence of cycles at the module level. If violations are detected, the method throws an exception containing details about the architectural issues. The test fails and provides a starting point for investigation.

You can also build the model and print each module to inspect it before verifying:

```java
var modules = ApplicationModules.of(ShopApplication.class);
modules.forEach(System.out::println);
modules.verify();
```

The output helps match each module's logical name and base package against the structure the team expects. When you need to pinpoint a specific edge, examine the source type and target type listed in the dependency information or violation message, then locate the imports, constructor injections, event listeners, and entity references creating that edge.

## 5. Why Do Cycles Weaken Module Boundaries?

Cycles make modules hard to change independently. If `order` and `inventory` depend on each other, changing one side's contract can force the other side to update. When a cycle is longer, impact can ripple across multiple modules.

Common consequences include:

- **Unclear ownership:** both modules need to understand each other's details to complete a business operation.
- **Cascading changes:** changing a type or contract in one module affects multiple modules in the cycle.
- **Harder independent testing:** testing one module may pull in several other modules to satisfy dependencies.
- **Reduced reusability:** a module cannot be moved to another application without pulling in the entire dependency cycle.
- **No initialization ordering:** no topological order exists for a graph with a cycle.

Not every two-way business interaction requires a two-way code dependency. For example, `order` may need to know the reservation result from `inventory`, while `inventory` does not need to know the entire ordering workflow. Represent the business relationship through an API or event contract provided by the module that owns the concept.

## 6. Tracing the Edges That Create a Cycle

When verification reports a cycle, map the information from the graph back to the code. For each edge `A → B`, find the type in module A referencing an API of B.

Common sources of edges:

| Dependency source | Example to look for |
|---|---|
| Type reference | Importing a public type from another module's package |
| Spring component | Constructor or field injection of a bean from another module |
| Event listener | A listener in A receiving an event type published by module B, creating edge `A → B` |
| Entity reference | A type in A referencing an entity owned by B |
| Named interface | Importing a type belonging to a sub-package API of another module |

For example, if module `order` injects `InventoryManagement` and module `inventory` listens to `OrderCompleted` from `order`, the dependency graph may look like:

```mermaid
flowchart LR
    order["order"] -->|"USES_COMPONENT"| inventory["inventory"]
    inventory -->|"EVENT_LISTENER"| order
```

Using events does not automatically eliminate cycles. The listener in `inventory` still has to reference the event type published by `order`, so the edge `inventory → order` still exists. If `order` also calls a component of `inventory`, the two edges form a cycle.

When investigating, inspect all dependency types. Do not only look for direct `import` statements in services; relationships can come from event listeners, entities, or component injection.

## 7. Refactoring Strategies to Eliminate Cycles

### Keep a Single Call Direction via Public API

If `order` is the module orchestrating the ordering workflow and needs stock reservation capability, let `order` depend on `inventory`. `inventory` exposes the reservation contract; it does not need to reference `order`.

```java
package com.acme.shop.inventory;

public interface InventoryManagement {

    boolean reserve(String sku, int quantity);
}
```

```java
package com.acme.shop.order;

import com.acme.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {

    private final InventoryManagement inventory;

    PlaceOrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    void place(String sku, int quantity) {
        inventory.reserve(sku, quantity);
    }
}
```

The graph has a single edge `order → inventory`. `inventory` focuses on inventory rules and does not need to know which use case requested the reservation.

### Use Events to Decouple Flows While Keeping Contract Direction Clear

If `inventory` needs to react when an order completes, the `order` module can publish an `OrderCompleted` event; the `inventory` module listens to the event. Then `inventory → order` is a dependency via the event type. If `order` also calls `inventory`, the cycle remains.

To keep a DAG, choose a single direction of communication. For example, `order` can emit an event contract owned by `order` and `inventory` listens; `order` does not simultaneously depend on a reverse API of `inventory` if doing so creates a back edge. If a synchronous result is needed before completing the use case, you can keep a one-way API call and move post-processing notifications to another module without creating a return path.

Events reduce reliance on synchronous calls, but the dependency graph must still be read according to the event type that listeners reference.

### Invert the Dependency Direction Using a Port

If an abstraction belongs to the consumer module, let that module own the interface and let the provider module implement it. For example, `order` defines `StockReservation`; `inventory` implements this interface. Code in `inventory` has a compile-time dependency on `order`'s abstraction, while `order` does not need to import `inventory`'s implementation.

```java
package com.acme.shop.order;

public interface StockReservation {

    boolean reserve(String sku, int quantity);
}
```

```java
package com.acme.shop.inventory;

import com.acme.shop.order.StockReservation;
import org.springframework.stereotype.Component;

@Component
class InventoryStockReservation implements StockReservation {

    @Override
    public boolean reserve(String sku, int quantity) {
        // Stock reservation rules owned by inventory
        return true;
    }
}
```

This is dependency inversion. Ensure the port expresses the needs of the consumer module and does not leak internal details of the provider module.

### Move Orchestration into a Use-Case Module

If two business modules need to coordinate but should not depend on each other, create an orchestration module that depends on both:

```mermaid
flowchart TD
    checkout["checkout · orchestration"] --> order["order"]
    checkout --> inventory["inventory"]
    inventory --> catalog["catalog"]
```

The orchestration module calls the APIs of the business modules in the required sequence. The business modules do not need to import each other to control the overall use case.

### Adjust Boundaries or Merge Modules

If two business areas constantly need deep access to each other, the module boundary may be misplaced. Consider moving functionality to the module that owns the right data, extracting an independent capability, or merging the two modules if they genuinely cannot evolve separately.

Avoid creating a `common` package or shared module merely to move a type out and make a cycle disappear from the diagram. A shared contract needs a clear concept, an owner, and a stable lifecycle.

## 8. Do Not Use `OPEN` to Make Cycles Disappear

An `OPEN` module has broader access semantics and is excluded from the cycle detection algorithm. Therefore, switching modules in a cycle to `OPEN` may stop `verify()` from reporting the cycle, yet the dependency edges in code still remain.

When a module is open, types in its root package and sub-packages not assigned to a separate named interface are placed into the unnamed interface. Other modules can access types located in packages normally meant to be internal. This increases coupling and makes closing the module later harder.

| Approach | Result |
|---|---|
| Refactor and remove the back edge | The cycle is genuinely removed from the dependency graph |
| Change modules to `OPEN` | Modules are excluded from cycle detection; the code cycle may still exist |
| Only add `allowedDependencies` | Restricts allowed dependencies; does not by itself remove edges or break cycles |
| Only annotate `@NamedInterface` | Clarifies exposed APIs; does not by itself change dependency direction |

`OPEN` can be useful as a transitional step when modularizing a legacy codebase. Limit its scope, document which packages are being accessed, and plan to move the module back to `CLOSED`. Do not use the open state as a substitute for resolving cycles.

## 9. Workflow for Verifying Acyclicity

Apply the following workflow when designing new modules or resolving verification errors:

1. Build the module model using the proper main Spring Boot class.
2. Run `ApplicationModules.verify()` to identify cycles and related violations.
3. Record the sequence of modules forming the cycle, following the direction from dependent module to depended-upon module.
4. Trace the types or contracts creating each edge.
5. Determine which module owns the business concept and the sensible dependency direction.
6. Choose a refactoring strategy: one-way API, event contract, port, orchestration, or boundary adjustment.
7. Keep modules in the `CLOSED` state unless there is a specific reason to open them.
8. Re-run the architecture test and tests for the affected business flows.

Architecture test example:

```java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void applicationModulesAreAcyclic() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Keep this test in CI so any change introducing a reverse dependency is caught early. After the test passes, re-check the detection strategy and module type configuration to make sure the business modules you intend to verify are actually included in cycle detection.

## 10. Practice Exercise

An application has three modules:

```text
order
inventory
catalog
```

Current relationships:

- `order` injects `InventoryManagement` from `inventory`.
- `inventory` uses `ProductCatalog` from `catalog`.
- `catalog` listens to `OrderCompleted` declared in `order`.

Complete the following steps:

1. Draw the dependency graph and indicate the cycle.
2. Identify the type or contract creating each edge.
3. Explain why the event listener still creates the dependency `catalog → order`.
4. Propose how to place the event contract or adjust the call flow so the dependency graph no longer has a return path.
5. Write an architecture test using `ApplicationModules.of(ShopApplication.class).verify()`.
6. Keep the modules in the `CLOSED` state and explain why.

The expected outcome is a DAG that accurately reflects business ownership while keeping the order placement and catalog update flows working as required.

## 11. Key Takeaways

The dependency graph at the application module level must be acyclic. Cycles can be direct or indirect; even a single path returning to the starting module violates the DAG rule. `ApplicationModules.verify()` enforces this rule alongside other module rules. Trace every edge to the type, component, event listener, or entity creating it, then refactor toward a one-way dependency direction. `OPEN`, `allowedDependencies`, and `@NamedInterface` do not automatically eliminate cycles. Keep modules closed and run architecture tests in CI to protect boundaries over time.

## References

- [Spring Modulith Fundamentals – Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith – Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
