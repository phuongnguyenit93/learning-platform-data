# Do Not Break Cycles by Opening All Modules

When `ApplicationModules.verify()` detects a dependency cycle, switching the involved modules to `OPEN` may stop the cycle check from reporting errors. However, the cycle in the source code still exists. Spring Modulith excludes open modules from its cycle detection algorithm; at the same time, `OPEN` exposes types in subpackages and allows other modules to access that module's internals.

Therefore, opening all modules only weakens boundary enforcement and forfeits part of the value of architectural verification. The right fix is to determine the business dependency direction, eliminate reverse relationships, and redesign communication contracts so the dependency graph becomes a directed acyclic graph (DAG).

After this lesson, you will be able to:

- Explain why `OPEN` modules are excluded from cycle detection.
- Recognize the difference between fixing a cycle and preventing the tool from detecting it.
- Evaluate the risks of opening multiple modules or opening all modules.
- Choose dependency directions based on business ownership.
- Use APIs, event contracts, dependency inversion, or orchestration modules to eliminate reverse edges.
- Re-verify the graph after refactoring.

## 1. A Cycle Is an Architectural Problem to Solve

A dependency graph has a cycle when you can follow dependency edges and return to the starting module. For example:

```mermaid
flowchart LR
    order["order"] --> inventory["inventory"]
    inventory --> catalog["catalog"]
    catalog --> order
```

The graph has three relationships:

- `order` needs `inventory`'s API to reserve stock.
- `inventory` needs `catalog`'s API to check products.
- `catalog` references `order` to find out whether a product has been ordered yet.

The three edges form the cycle `order → inventory → catalog → order`. The modules no longer have a clear dependency order. A change in one module's contract can force the remaining modules to change; dependency-ordered initialization also becomes difficult to determine.

Spring Modulith requires `CLOSED` modules not to participate in cycles. `ApplicationModules.verify()` checks the dependency graph to ensure module-level dependencies form a DAG. When a cycle exists, the verification failure is a signal to revisit boundaries and dependency directions.

## 2. What Does `OPEN` Change in Verification?

You can declare a module as `OPEN` in `package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.inventory;
```

An open module has two important characteristics:

1. Types in the root package and subpackages are placed into an unnamed named interface, except for types explicitly assigned to another named interface. Consequently, other modules can access types located in packages normally meant to be internal.
2. Open modules are excluded from the cycle detection algorithm.

The second characteristic is why changing all modules to `OPEN` can stop a cycle check from failing. The algorithm no longer considers open modules as nodes subject to cycle checking. This does not remove Java references, does not change runtime call flows, and does not make the actual dependency graph a DAG.

Comparing the two states:

| State | Package access | Cycle detection |
|---|---|---|
| `CLOSED` | Only the root API package and exposed named interfaces | The module must not participate in a cycle |
| `OPEN` | Subpackages are also placed in the unnamed interface; internal access is broadened | The module is excluded from the cycle detection algorithm |

If `order`, `inventory`, and `catalog` are all declared `OPEN`, cycle verification no longer proves that this group of modules forms a DAG. A `verify()` run that reports no cycle errors in this situation cannot be taken as proof that the cycle was fixed.

## 3. Why Is Opening All Modules the Wrong Fix?

### Loss of API Boundaries

When a module is opened, `internal`, `persistence`, `repository`, or other implementation packages are also included in the unnamed interface unless assigned to a separate named interface. Consuming modules can begin importing those implementation classes directly.

For example, `checkout` might depend on `inventory.internal.DefaultStockRepository` instead of the `InventoryManagement` contract. When the repository changes, the `checkout` module risks needing changes too. An implementation detail has turned into a cross-module dependency.

### Masking Cycles

If the modules in a cycle are all `OPEN`, they are excluded from cycle detection. The test no longer protects the DAG rule for that part of the graph. The cycle can still cause friction when changing code, organizing tests, initializing modules, or determining business ownership.

### Making New Dependencies Easier to Introduce

When every package is accessible, developers are tempted to pick an existing class from another module instead of designing a stable public contract. Cross-references can gradually grow without clear boundaries.

### Making It Harder to Close Modules Later

Once multiple modules depend on internal packages of an `OPEN` module, switching that module back to `CLOSED` can produce a wave of violations. The team has to locate and replace internal references that have become embedded across the codebase.

Spring Modulith primarily provides `OPEN` to support migrating legacy codebases into modularization incrementally. In an application that already has clear module boundaries, opening all modules is usually a sign that package structure or contract ownership needs to be re-examined.

## 4. Choosing Dependency Direction by Business Ownership

Before editing code, ask which module can exist independently and which module is consuming the other's capability. Let the module owning the business concept provide the API or event contract for consuming modules.

For example, `catalog` can exist without knowing the ordering workflow. `order` needs product information and the ability to update product state to complete the ordering business flow. The sensible direction is `order → catalog`.

```mermaid
flowchart LR
    order["order"] --> catalog["catalog"]
    inventory["inventory"] --> catalog
```

If `catalog` needs to know that a product was sold, design an operation or contract owned by `catalog`. `order` invokes that API or emits an event according to `catalog`'s contract. `catalog` does not need to import `OrderCompleted` to understand the ordering workflow.

## 5. Ways to Eliminate Reverse Edges

### Keep Calls One-Way Through a Public API

If `order` already depends on `catalog`, let `order` call `catalog`'s API when product status needs updating. `catalog` simply provides a business capability such as `markSold`, without needing to know which ordering use case triggered it.

```java
package com.acme.shop.catalog;

public interface ProductManagement {

    void markSold(String productId);
}
```

```java
package com.acme.shop.order;

import com.acme.shop.catalog.ProductManagement;
import org.springframework.stereotype.Service;

@Service
class CompleteOrderService {

    private final ProductManagement products;

    CompleteOrderService(ProductManagement products) {
        this.products = products;
    }

    void complete(String productId) {
        products.markSold(productId);
    }
}
```

The compile-time relationship is `order → catalog`. `catalog` does not need to depend back on `order` to update the product's state.

### Place Event Contracts in the Module Owning the Concept

Events also create dependency relationships. If `catalog` imports `OrderCompleted` owned by `order` to register a listener, the graph has the edge `catalog → order`. When `order` also calls `catalog`'s API, the cycle still exists.

Instead, let the module owning the product concept define an event contract or abstraction that other modules can emit. For example, `catalog` exposes a `ProductSold` contract; `order` depends on that contract and emits a matching event. The listener in `catalog` only references the contract type belonging to `catalog` itself.

```java
package com.acme.shop.catalog;

public interface ProductSold {

    String productId();
}
```

```java
package com.acme.shop.order;

import com.acme.shop.catalog.ProductSold;

public record OrderProductSold(String productId) implements ProductSold {
}
```

```java
package com.acme.shop.catalog;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ProductSoldListener {

    @ApplicationModuleListener
    void on(ProductSold event) {
        // Transition product status to SOLD
    }
}
```

In this example, `order` depends on the contract owned by `catalog`. `catalog` does not need to reference the `OrderProductSold` type or the `order` package. The event is dispatched according to the contract type accepted by the listener. Re-verify the event, transaction, and publication design with module integration tests.

### Invert Dependencies Using a Port Owned by the Consuming Module

When a module needs a capability but should not have a compile-time dependency on the module providing the implementation, the consuming module can define a port. The implementing module then depends on that abstraction.

For example, `order` defines a stock reservation port:

```java
package com.acme.shop.order;

public interface StockReservation {

    boolean reserve(String sku, int quantity);
}
```

The `inventory` module implements the port:

```java
package com.acme.shop.inventory;

import com.acme.shop.order.StockReservation;
import org.springframework.stereotype.Component;

@Component
class InventoryStockReservation implements StockReservation {

    @Override
    public boolean reserve(String sku, int quantity) {
        // Check and reserve stock inside the inventory module
        return true;
    }
}
```

`OrderService` only depends on the interface inside the `order` module. The compile-time relationship runs from `inventory → order` because the implementation in `inventory` imports `order`'s port. Spring can inject the implementation into the port at runtime. This fits well when the consuming module genuinely owns the abstraction and the providing module can fulfill that abstraction without knowing the calling workflow.

### Move Orchestration into a Use-Case Module

If two modules should not call each other directly, consider whether a use-case orchestration module can depend on both. For example, `checkout` calls the APIs of `order` and `inventory`; the two business modules do not need to import each other.

```mermaid
flowchart TD
    checkout["checkout · orchestration"] --> order["order"]
    checkout --> inventory["inventory"]
    order --> catalog["catalog"]
```

The orchestrating module maintains the use-case sequence. The business modules focus on the capabilities and data they own.

### Split or Merge Modules When Boundaries Are Wrong

If two feature areas always require deep access to each other and frequently change together, they may not be two independent modules yet. Revisit business boundaries, divide responsibilities cleanly, or merge them into one module with clear internal structure.

Create a shared module only when there is a genuinely shared concept or contract with independent ownership. Avoid dumping every type causing a cycle into a `common` package just to erase edges from the diagram.

## 6. Process for Resolving Cycles Without Opening Modules

When `verify()` reports a cycle, proceed in sequence:

1. Read the report to record the modules and edges forming the cycle.
2. Identify the type or contract producing each edge using the dependency model and source code.
3. Determine which module owns the business concept and which module merely consumes that capability.
4. Choose a fix: keep a one-way API, place the event contract in the right module, invert via a port, add an orchestration module, or adjust boundaries.
5. Remove the reverse reference in code and update the affected contracts.
6. Keep modules `CLOSED` unless there is an explicit reason to open one.
7. Re-run `ApplicationModules.of(ShopApplication.class).verify()` and inspect the affected modules.
8. Add tests for the business flow to ensure changing the dependency direction did not alter behavior.

Example architecture test:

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

After fixing, verify both conditions: `verify()` no longer detects a cycle, and modules only access permitted APIs. A passing result while modules remain `OPEN` does not prove a DAG for modules that were excluded from cycle detection.

## 7. When Can a Module Be Kept `OPEN`?

You can keep a module `OPEN` during a legacy codebase transition when many modules depend on subpackages and closing it immediately would cause too much churn. In that case, limit the scope and duration:

- Open only the specific module undergoing transition, not the entire application.
- Document which internal packages are currently used by other modules.
- Create APIs or named interfaces for stable contracts.
- Gradually migrate consumers off implementation packages.
- Close the module once internal references have been resolved.
- Maintain cycle verification for the remaining `CLOSED` modules.

If you need to track progress, treat transitioning `OPEN` back to `CLOSED` as an architectural work item with clear completion criteria. Do not treat the `OPEN` state as a permanent workaround for an unresolved cycle.

## 8. Key Takeaways

An `OPEN` module does not fix a dependency cycle. It widens the accessible API surface and is excluded from the cycle detection algorithm. Opening all modules can therefore stop `verify()` from detecting cycles in that part of the graph while exposing internal packages and increasing coupling. Determine dependency directions based on business ownership, eliminate reverse edges using APIs, event contracts, dependency inversion, or orchestration, and keep modules `CLOSED` so cycle detection continues protecting the architecture. Only use `OPEN` as a tightly scoped transitional step when modularizing a legacy codebase.

## References

- [Spring Modulith Fundamentals – Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API 2.2.0 – `ApplicationModule.Type`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.Type.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith discussion – Circular dependencies, events and aggregate associations](https://github.com/spring-projects/spring-modulith/discussions/493)
