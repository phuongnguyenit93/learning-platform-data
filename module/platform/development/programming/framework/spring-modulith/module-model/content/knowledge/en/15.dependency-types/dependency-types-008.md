# Intra-Module Dependencies and Outgoing Dependencies

This lesson belongs to the **Dependency types** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith models a Spring Boot application as application modules, helping the team see business boundaries, public APIs, and dependency directions between capabilities. When reading this model, you need to distinguish two scopes: **dependencies between classes within the same module** and **dependencies going from one module to another**.

Both can exist in the codebase, yet their significance at the architectural level differs. An intra-module dependency is an internal relationship inside one ownership boundary; an outgoing dependency creates an edge in the application module graph and must comply with the designed API and dependency rules.

## 1. Two Dependency Scopes

Suppose a sales application has the modules `order` and `inventory`:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       ├── application
│       │   └── PlaceOrderHandler.java
│       ├── domain
│       │   └── Order.java
│       └── persistence
│           └── OrderRepository.java
└── inventory
    ├── StockAvailability.java
    └── internal
        └── StockRepository.java
~~~

The direct subpackages `order` and `inventory` are application modules under the default detection strategy. Packages nested inside `order` belong to the internal structure of the same `order` module.

In this structure, there are two kinds of relationships:

- **Intra-module dependency:** `PlaceOrderHandler` uses `Order` or `OrderRepository`. Both ends belong to the `order` module.
- **Outgoing dependency:** `PlaceOrderHandler` uses `StockAvailability`. The source class belongs to `order`, while the target type belongs to `inventory`.

You can visualize this as:

~~~text
             order module
       ┌──────────────────────┐
       │ PlaceOrderHandler    │
       │       │              │
       │       ├──> Order     │  intra-module dependency
       │       │              │
       │       └──────────────┼──────────┐
       └──────────────────────┘          │
                                         v
                               inventory module
                               ┌──────────────────┐
                               │ StockAvailability│
                               └──────────────────┘
                                  outgoing dependency
~~~

Both relationships are references between types. The distinction is whether the two types are owned by the same application module or by two different modules.

## 2. What Is an Intra-Module Dependency?

An intra-module dependency arises when a type in a module references another type that also belongs to that module.

Example:

~~~java
package com.acme.shop.order.internal.application;

import com.acme.shop.order.internal.domain.Order;
import com.acme.shop.order.internal.persistence.OrderRepository;

class PlaceOrderHandler {

    private final OrderRepository orders;

    PlaceOrderHandler(OrderRepository orders) {
        this.orders = orders;
    }

    Order place(String orderId) {
        Order order = orders.findById(orderId);
        order.confirm();
        return order;
    }
}
~~~

`PlaceOrderHandler`, `Order`, and `OrderRepository` live in subpackages of `com.acme.shop.order`. Under the default model, they all belong to the `order` application module.

The relationships between these classes still exist and can be analyzed at the class level. However, when aggregated into the application module graph, they do not create an edge from `order` to another module, because both source type and target type belong to `order`.

This allows a module to organize internally into multiple classes and packages: an application service can call domain objects, a domain service can coordinate types within the same module, and a persistence adapter can implement a repository owned by the module.

## 3. What Is an Outgoing Dependency?

An outgoing dependency arises when a type belonging to module A references a type belonging to module B.

For example, `order` needs to check stock availability from `inventory`:

~~~java
package com.acme.shop.inventory;

public interface StockAvailability {

    boolean hasAvailableStock(String productCode, int quantity);
}
~~~

The order-handling class uses this contract:

~~~java
package com.acme.shop.order.internal.application;

import com.acme.shop.inventory.StockAvailability;

class PlaceOrderHandler {

    private final StockAvailability stockAvailability;

    PlaceOrderHandler(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    boolean canPlace(String productCode, int quantity) {
        return stockAvailability.hasAvailableStock(productCode, quantity);
    }
}
~~~

Here, the source type belongs to `order` and the target type belongs to `inventory`. Because the two types reside in two different application modules, Spring Modulith records an outgoing dependency:

~~~text
order  ─────────>  inventory
       StockAvailability
~~~

The arrow points from the module using the type to the module owning the type. It does not automatically create the reverse direction: `inventory` does not depend on `order` merely because `order` calls `inventory`.

## 4. Comparing Intra-Module Dependencies and Outgoing Dependencies

| Criterion | Intra-Module | Outgoing |
|---|---|---|
| Source and target | Belong to the same application module. | Belong to two different application modules. |
| Scope | Internal to one module boundary. | Crosses a module boundary. |
| Module graph | Does not create an edge between two different modules. | Creates an edge from the source module to the target module. |
| Public API | Does not require opening module APIs for those internal classes themselves. | Must use the default API or an exposed named interface. |
| Dependency rules | Not a dependency between two modules. | May need to be declared in `allowedDependencies`. |
| Main risk | Overly tight internal coupling, unclear responsibilities. | Cross-coupling, encapsulation violations, or creating cycles. |

“Intra-module” should not be mistaken for having no dependencies. Class-level relationships are still real; they simply do not cross the application module boundary.

Conversely, an outgoing dependency is not automatically wrong. A modular monolith requires modules to collaborate with one another. What must be controlled is which contract the consuming module depends on, in which direction, and whether it is permitted.

## 5. Nested Packages Do Not Automatically Create New Modules

Under the default detection strategy, direct subpackages of the application base package are top-level modules. Deeper nested packages belong to their enclosing module, unless the application uses a different detection strategy to define boundaries.

Example:

~~~text
com.acme.shop
├── order
│   ├── internal
│   │   ├── application
│   │   ├── domain
│   │   └── persistence
│   └── reporting
└── inventory
    ├── internal
    │   └── persistence
    └── availability
~~~

If `order` and `inventory` are top-level modules, the packages `order.internal.domain`, `order.reporting`, and `inventory.internal.persistence` still belong to their respective parent modules.

Therefore:

- `order.internal.application.PlaceOrderHandler` using `order.internal.domain.Order`: intra-module dependency.
- `order.internal.application.PlaceOrderHandler` using `inventory.availability.StockAvailability`: outgoing dependency.
- `inventory.internal.persistence.StockRepository` using `inventory.availability.StockAvailability`: intra-module dependency.

Package names like `internal`, `domain`, or `persistence` do not define a new application module on their own. Rely on the module base package detected by Spring Modulith.

## 6. Intra-Module Dependencies Are Not Restricted by the Module's Public API

A module's default API typically lives in its root package; subpackages are considered internal unless exposed with a named interface. This rule primarily governs how other modules access the module.

Classes inside the same module can collaborate across internal packages according to the module's internal design. For example, `PlaceOrderHandler` can use `OrderRepository` in `order.internal.persistence` without turning that repository into a named interface for the entire application.

This does not mean every internal class should arbitrarily access every other class. The team still needs to keep the internal structure easy to understand:

- The application layer orchestrates use cases.
- The domain layer holds business rules.
- Persistence adapters handle storage.
- Web adapters handle the HTTP protocol.
- Internal packages communicate via contracts suited to the module's design.

Spring Modulith helps protect boundaries between application modules. Detailed internal organization within a module may require separate package conventions or additional architecture checks if the team wants stricter internal constraints.

## 7. Outgoing Dependencies Must Go Through an Exposed API

Suppose `inventory` has the structure:

~~~text
com.acme.shop.inventory
├── StockAvailability.java
└── internal
    └── persistence
        └── StockRepository.java
~~~

`order` should depend on `StockAvailability` in the root package or an exposed named interface. `order` should not directly reference `StockRepository` in the internal package.

If the contract resides in a subpackage, the provider can expose it using `@NamedInterface`:

~~~java
@org.springframework.modulith.NamedInterface("availability")
package com.acme.shop.inventory.availability;
~~~

The consumer declares the allowed dependency on the root package of the `order` module:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"inventory::availability"}
)
package com.acme.shop.order;
~~~

The string `inventory::availability` denotes the `availability` named interface of the `inventory` module. This configuration documents the intent that `order` only needs the stock availability capability.

If the consumer accesses an internal package, the module relationship is still `order → inventory`, but it may violate the API boundary rule. Therefore, separate two questions:

1. Which module does the dependency point to?
2. Does the referenced type belong to the part of the API that module exposes?

## 8. External Libraries Are Not Application Modules

A class can reference types from the JDK or external libraries:

~~~java
package com.acme.shop.order.internal;

import java.time.Instant;
import java.util.UUID;

class OrderIdentity {

    private final UUID id;
    private final Instant createdAt;
}
~~~

References to `UUID` and `Instant` are class-level dependencies. However, they do not create edges to an application module in the application, because the JDK is not a business module discovered by Spring Modulith in this model.

Similarly, types from external libraries such as logging, persistence frameworks, or HTTP clients can appear in bytecode without becoming dependencies between two application modules in the application.

When reading the module graph, focus on the relationships between discovered internal modules. That graph is not an inventory of every library each class uses.

## 9. Intra-Module Dependencies Can Still Be a Design Smell Worth Reviewing

Even though they do not create module dependency edges, internal relationships still affect maintainability.

For example, an application service class depending directly on many entities and repositories can make use-case flows hard to test. A domain package depending on a persistence adapter can couple business rules to storage technology.

These issues do not necessarily appear as boundary violations between two application modules. The team may need separate package conventions or additional ArchUnit checks to protect dependency directions inside a module.

Some signs worth reviewing:

- The domain layer depends on web or persistence adapters.
- Multiple classes call each other's repositories directly, bypassing use cases.
- One internal package becomes a dumping ground for every responsibility.
- A module has too many cyclic dependencies at the class level.
- Subpackages cannot be explained by a clear responsibility.

The goal is to keep the module's internal structure understandable, even when Spring Modulith does not represent those individual relationships as edges between modules.

## 10. Dependency Cycles Only Have Meaning at the Right Scope

A module can have many internal dependencies between classes. These references do not form a cycle between application modules if both ends still belong to the same module.

Example:

~~~text
order.internal.application.PlaceOrderHandler
                 |
                 v
order.internal.domain.Order
                 |
                 v
order.internal.policy.OrderPolicy
                 |
                 └────────> PlaceOrderHandler
~~~

This can be a cycle at the class level if the types reference each other back around. However, at the application module level, all types belong to `order`, so no cycle between `order` and another module is created by those edges.

Conversely, if `order` depends on `inventory` and `inventory` depends on `order`, the application module graph has a cycle:

~~~text
order  ─────>  inventory
  ^                 |
  └─────────────────┘
~~~

Cycles between modules are usually a sign to revisit ownership and coordination direction. Perhaps a contract is placed in the wrong module, two modules know too many details about each other, or a different coordination style such as application events is needed.

## 11. Checking Module Dependencies with ApplicationModules.verify()

You can ask Spring Modulith to verify architectural rules:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This check focuses on the application module model: whether modules depend on internal packages of other modules, whether dependencies are permitted, and whether there are cycles between modules under the applied rules.

An intra-module dependency is not a reason to declare `allowedDependencies` between two modules, because it does not cross an application module boundary. Conversely, outgoing dependencies must be reviewed against APIs and dependency rules.

If you want deeper checks on internal module structure, the team can add dedicated ArchUnit rules. Do not expect `ApplicationModules.verify()` to replace all checks on internal layering.

## 12. Workflow for Classifying a Dependency

When you see class A referencing class B, follow these steps:

1. **Find the packages of classes A and B.** Use full package names to avoid mistaking a subpackage for a separate module.
2. **Identify module base packages.** Check which module owns each class according to the active detection strategy.
3. **Compare the two owning modules.** If they are the same module, it is an internal dependency; if different modules, it is an outgoing dependency.
4. **If outgoing, check the API boundary.** Is the target type in the root package, a named interface, or an internal package?
5. **Check the dependency direction.** Should the source module be using the capability of the target module?
6. **Check against permission rules.** Verify whether the `allowedDependencies` declaration accurately reflects the architectural intent.
7. **Check for cycles.** See whether the dependency creates a cycle between application modules.
8. **Run verification.** Use `ApplicationModules.verify()` to verify the model after adjustments.

## Key Takeaways

An intra-module dependency is a reference between classes belonging to the same application module; it contributes to internal structure without creating edges between different modules. An outgoing dependency connects a class in a source module to a type in a target module and creates a directed relationship in the application module graph.

When analyzing a reference, first determine which modules own the two types. If they belong to the same module, review the internal structure according to the team's conventions. If they belong to different modules, inspect the public API, named interfaces, dependency direction, and `allowedDependencies`, then use `ApplicationModules.verify()` to protect modular monolith boundaries.
