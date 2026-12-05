# Direct Cycles Between Two Modules

In a modular monolith, the dependency graph at the Application Module level must be a directed acyclic graph (DAG). A direct cycle between two modules occurs when **module A depends on module B while module B also depends on module A**. Two modules can reference only each other's public APIs and still form a cycle; using interfaces or declaring **allowedDependencies** does not by itself eliminate that bidirectional relationship.

Spring Modulith detects module-level cycles when running **ApplicationModules.verify()**. This lesson analyzes an A ↔ B cycle, explains why it makes module boundaries hard to change, and presents ways to restore unidirectional dependencies.

## 1. What Is a Direct Cycle?

Suppose the application has two Application Modules:

- **orders**: manages orders.
- **inventory**: manages quantities and stock reservations.

If **orders** calls the API of **inventory** to reserve stock, we have the edge:

~~~text
orders ─────> inventory
~~~

If **inventory** also calls the API of **orders** to look up order information, we have the reverse edge:

~~~text
inventory ─────> orders
~~~

Combining both edges:

~~~text
orders ─────────> inventory
   ^                  |
   |                  |
   └──────────────────┘
~~~

This is a direct cycle with two vertices and two edges. Each module is both a consumer of the other module and a provider that the other module needs.

In the dependency graph, the arrow goes from the module containing the referencing source code to the module owning the referenced type. Therefore, read **A → B** as "A depends on B", not "A calls B at runtime in every case".

## 2. Example: Creating a Cycle Using Public APIs

Suppose **inventory** exposes a reservation API in its root package:

~~~java
package com.acme.shop.inventory;

public interface InventoryReservation {

    boolean reserve(String orderId);
}
~~~

The **orders** module uses this API in its implementation:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.InventoryReservation;
import org.springframework.stereotype.Service;

@Service
class OrderPlacementService {

    private final InventoryReservation inventoryReservation;

    OrderPlacementService(InventoryReservation inventoryReservation) {
        this.inventoryReservation = inventoryReservation;
    }

    boolean placeOrder(String orderId) {
        return inventoryReservation.reserve(orderId);
    }
}
~~~

In the reverse direction, **orders** exposes an order lookup API:

~~~java
package com.acme.shop.orders;

public interface OrderLookup {

    boolean exists(String orderId);
}
~~~

The **inventory** module uses that API:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.OrderLookup;
import org.springframework.stereotype.Service;

@Service
class InventoryService {

    private final OrderLookup orderLookup;

    InventoryService(OrderLookup orderLookup) {
        this.orderLookup = orderLookup;
    }

    boolean canReserveFor(String orderId) {
        return orderLookup.exists(orderId);
    }
}
~~~

Both imports point to exposed root packages. Neither references the other module's internal packages, yet the dependency graph is still:

~~~text
orders ─────> inventory
   ^              |
   └──────────────┘
~~~

This shows that **a public API is not synonymous with a one-way dependency**. A module can expose a clean API while two modules remain tightly coupled because they require each other's APIs.

## 3. allowedDependencies Does Not Fix a Cycle

The allowlists below can describe both edges as permitted dependencies:

In **com.acme.shop.orders/package-info.java**:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.orders;
~~~

In **com.acme.shop.inventory/package-info.java**:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.inventory;
~~~

Both declarations permit **orders** to depend on **inventory** and **inventory** to depend on **orders**. They only answer the question "what is this module allowed to depend on?". They do not turn the dependency graph into a DAG.

Spring Modulith checks for cycles at the Application Module level as an independent rule. Therefore, even if both edges are listed in **allowedDependencies**, verification still detects the direct cycle.

## 4. Verifying with ApplicationModules.verify()

Create an architecture test:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

When the **orders ↔ inventory** cycle exists, **verify()** throws an exception because the dependency graph is no longer a DAG. The violation message helps identify the modules involved in the cycle so you can trace the imports creating each edge.

If you want to collect violations before deciding how to handle them, you can use:

~~~java
var violations = ApplicationModules.of(ShopApplication.class)
    .detectViolations();
~~~

**detectViolations()** returns the collection of architectural violations so they can be inspected or processed further. In architecture guard tests, **verify()** is usually the direct way to fail the test when a cycle is detected.

## 5. Why Is a Direct Cycle a Problem?

A cycle prevents both modules from being understood and modified independently along a clear dependency direction:

- **Hard to determine business ownership:** each module needs to know part of the other module's responsibilities.
- **Cascading changes:** changing the order lookup API can affect **inventory**; changing the reservation API can affect **orders**.
- **Hard to test independently:** when bootstrapping a single module, beans from the other module can become dependencies that must be mocked or pulled into the context.
- **Hard to reuse:** extracting one module into a separate service or swapping its implementation can drag along the other module as well.
- **Prone to responsibility loops:** each module may keep adding APIs to satisfy reverse requests, blurring boundaries further over time.

Module-level cycles should also be distinguished from circular dependencies between Spring beans. Two beans can reference each other within the same module without creating a cycle between Application Modules. Conversely, two modules can form a cycle in the dependency graph through type imports even before Spring encounters any bean initialization error.

## 6. Approach 1: Move Orchestration into a Third Module

If a use case needs to coordinate both orders and inventory, an orchestrating module can sit above the two modules:

~~~text
             checkout
              /    \
             v      v
          orders  inventory
~~~

The **checkout** module calls the APIs of both **orders** and **inventory**. The two business modules do not need to call each other back.

Example:

~~~java
package com.acme.shop.orders;

public interface OrderManagement {

    void confirm(String orderId);
}
~~~

~~~java
package com.acme.shop.checkout;

import com.acme.shop.inventory.InventoryReservation;
import com.acme.shop.orders.OrderManagement;
import org.springframework.stereotype.Service;

@Service
class CheckoutService {

    private final OrderManagement orderManagement;
    private final InventoryReservation inventoryReservation;

    CheckoutService(
            OrderManagement orderManagement,
            InventoryReservation inventoryReservation) {
        this.orderManagement = orderManagement;
        this.inventoryReservation = inventoryReservation;
    }

    boolean checkout(String orderId) {
        if (!inventoryReservation.reserve(orderId)) {
            return false;
        }

        orderManagement.confirm(orderId);
        return true;
    }
}
~~~

**checkout** owns the coordination workflow. **orders** owns the order lifecycle; **inventory** owns stock reservation. The dependency graph has two outgoing edges from **checkout** and no edges pointing back from the two business modules to **checkout**.

Only add an orchestrating module if the use case genuinely represents a distinct capability. Avoid creating a generic **common** or **orchestrator** module merely to group calls without clear business ownership.

## 7. Approach 2: Use Application Events to Remove the Reverse Dependency

If **inventory** only needs to react when an order is created, **orders** can publish an event:

~~~java
package com.acme.shop.orders.events;

public record OrderPlaced(String orderId) {
}
~~~

To expose the event type across modules, expose the event package with a Named Interface:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

The **inventory** module declares a dependency only on the event interface:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.acme.shop.inventory;
~~~

The **orders** module publishes the event after completing its business logic:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class OrderPlacementService {

    private final ApplicationEventPublisher events;

    OrderPlacementService(ApplicationEventPublisher events) {
        this.events = events;
    }

    void placeOrder(String orderId) {
        // Save the order and complete the required rules.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
~~~

**inventory** listens to the published event:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Create a stock reservation request for the newly placed order.
    }
}
~~~

At the source-code level, **inventory** references the event type owned by **orders**, creating the edge:

~~~text
inventory ─────> orders
~~~

At runtime, the event flows from the publisher **orders** to the listener **inventory**. These are two different perspectives: the dependency graph follows the direction of imported types, whereas the event flow follows the direction of emitted messages.

Events do not automatically mean that all processing is asynchronous. Spring application events are published synchronously by default; **@ApplicationModuleListener** is Spring Modulith's module-integration listener model, with transactional and asynchronous execution according to the annotation's default configuration. When switching from direct calls to events, explicitly define when the listener runs, the transaction boundaries, and how listener failures are handled. This changes the semantics of the use case, even though the architectural goal is to eliminate a dependency edge.

To break the cycle, **orders** must no longer import the API of **inventory** in the same dependency graph. If **orders** still calls **InventoryReservation** directly, the **orders → inventory** edge remains and the cycle is not resolved.

## 8. Approach 3: Invert the Dependency with an SPI

If **orders** needs a stock reservation behavior but should not know which module provides it, **orders** can define an SPI under its own ownership:

~~~java
package com.acme.shop.orders.spi;

public interface InventoryReservation {

    boolean reserve(String orderId);
}
~~~

Expose the SPI package:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.orders.spi;
~~~

The **orders** module uses its own interface:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.spi.InventoryReservation;
import org.springframework.stereotype.Service;

@Service
class OrderPlacementService {

    private final InventoryReservation reservation;

    OrderPlacementService(InventoryReservation reservation) {
        this.reservation = reservation;
    }
}
~~~

The **inventory** module implements the SPI:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.spi.InventoryReservation;
import org.springframework.stereotype.Component;

@Component
class InventoryReservationAdapter implements InventoryReservation {

    @Override
    public boolean reserve(String orderId) {
        // Perform stock reservation using inventory's data model.
        return true;
    }
}
~~~

The source-code dependency now goes from **inventory** to **orders :: spi**, because the implementation in **inventory** imports the interface owned by **orders**. Spring injects the implementation into **orders** at runtime; that does not introduce a reverse import from **orders** to **inventory**.

The **inventory** module restricts its dependency to the exposed SPI:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.acme.shop.inventory;
~~~

An SPI is suitable when the module owning the use case can define a stable extension point. Do not create an SPI just to hide a design with unclear ownership; first determine which module owns the contract and who is responsible for providing the implementation.

## 9. Approach 4: Extract a Shared Contract into an Independent Module

Sometimes two modules genuinely need the same stable concept or contract. That contract can be moved into a small foundational module independent of both:

~~~text
orders ───────> commerce-contracts

inventory ────> commerce-contracts
~~~

The **commerce-contracts** module contains only the contract types that need to be shared and does not depend back on **orders** or **inventory**. As a result, both business modules depend on one foundational module instead of depending on each other.

Do not move all entities or services of both modules into a shared module. Place only truly stable abstractions with multiple consumers there. If the contract module starts containing business logic from both sides, the cycle may simply be hidden behind a new boundary.

## 10. Process for Finding and Breaking a Direct Cycle

When **ApplicationModules.verify()** reports a cycle between two modules, follow these steps:

1. Record the two modules and two edges in the cycle, for example **orders → inventory** and **inventory → orders**.
2. Locate the imports producing each edge; distinguish whether the referenced type belongs to the root API package, a Named Interface, or an internal package.
3. Identify which use case actually needs to coordinate both modules and which module should own that workflow.
4. Choose an appropriate refactoring approach: an orchestrating module, application events, an SPI, or a shared contract module.
5. Remove at least one source-code dependency direction so the dependency graph has no cycles.
6. Adjust **allowedDependencies** to match the remaining intentional edges.
7. Re-run **ApplicationModules.verify()** and check the affected consumer modules.

Do not merely delete an import or move a class to another package without considering business ownership. The goal is to establish a meaningful dependency direction so each module can change its implementation without forcing the other module to change with it.

## 11. Verifying the Result After Refactoring

After fixing the cycle, keep the architecture test in the test suite:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void keepsApplicationModuleGraphAcyclic() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Beyond the test passing, inspect the generated dependency graph or direct dependency list to confirm:

- No reverse edge remains that forms an **A ↔ B** cycle.
- Consumers only reference exposed API packages or Named Interfaces.
- **allowedDependencies** still permits the intentional edges.
- Any new events or SPIs reflect proper contract ownership.

**verify()** guards the architectural rules of the entire analyzed model. Unit tests and module integration tests are still required to verify business behavior after changing how modules collaborate.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): the rule that the dependency graph must be a directed acyclic graph and how to invoke **ApplicationModules.verify()**.
- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): Application Modules, API packages, and Named Interfaces.
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): publishing events and integrating modules through application events.
