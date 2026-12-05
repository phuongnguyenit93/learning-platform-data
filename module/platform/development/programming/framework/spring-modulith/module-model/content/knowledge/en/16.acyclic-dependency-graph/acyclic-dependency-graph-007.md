# Routing Dependencies Through an Abstraction or Named Interface

This lesson belongs to the **Acyclic graph** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps model business boundaries, public APIs, and dependencies between application modules in a Spring Boot application. One of the key goals of a modular monolith is keeping the dependency graph directed and acyclic.

When two modules depend directly on each other, changes in one module easily spread to the other and ownership boundaries become hard to follow. You can address this by **routing the dependency through an abstraction (port/interface) owned by the module that needs the capability**, or by **exposing the right contract via a named interface**. The two techniques are related but solve different problems: an abstraction changes the dependency direction; a named interface specifies the portion of the API permitted for use.

## 1. Why Do Bidirectional Dependencies Cause Problems?

Suppose the order module needs to call inventory to reserve stock. At the same time, inventory calls order directly to check the order status before reserving stock.

~~~text
order  ─────────>  inventory
  ^                    |
  |                    |
  └────────────────────┘
~~~

Example code might be structured like this:

~~~java
// Inside the order module
package com.acme.shop.order.internal;

import com.acme.shop.inventory.StockReservation;

class PlaceOrderHandler {

    private final StockReservation stockReservation;

    PlaceOrderHandler(StockReservation stockReservation) {
        this.stockReservation = stockReservation;
    }
}
~~~

~~~java
// Inside the inventory module
package com.acme.shop.inventory.internal;

import com.acme.shop.order.OrderQuery;

class ReservationService {

    private final OrderQuery orderQuery;

    ReservationService(OrderQuery orderQuery) {
        this.orderQuery = orderQuery;
    }
}
~~~

The first relationship is order → inventory because order references `StockReservation`. The second relationship is inventory → order because inventory references `OrderQuery`.

When combining both edges, the graph contains a cycle. Common consequences include:

- Difficulty determining which module owns the coordination rule.
- Contract changes on one side forcing changes on the other side.
- Difficulty testing or reusing each module in isolation.
- Modules gradually knowing too much about each other's internal structure.
- Architecture verification reporting a dependency cycle between application modules.

The goal during refactoring is to preserve the business need while changing how the modules know about each other so the graph becomes one-way.

## 2. What Does Routing a Dependency Through an Abstraction Mean?

An abstraction is a contract describing what the consumer needs, such as an interface or port. The party needing a capability depends on the contract; an adapter on the providing side implements that contract.

The key rule of the Dependency Inversion Principle is: **place the abstraction on the side that owns the need**, so implementation details depend on the abstraction rather than forcing the abstraction to depend on details.

For example, inventory needs to know whether an order is confirmed. Instead of directly importing `OrderQuery` from the order module, inventory defines a port describing the information it needs:

~~~java
package com.acme.shop.inventory.spi;

public interface OrderReservationContext {

    boolean isOrderConfirmed(String orderId);
}
~~~

The implementation will be provided by the order module. Inventory only knows the `OrderReservationContext` interface; it does not know the concrete adapter class, repository, or entities of order.

At that point, the inventory module's source code depends on an abstraction owned by inventory itself. The order module depends on this abstraction to implement the adapter. The module-level dependency direction becomes order → inventory rather than inventory → order.

## 3. Example: Inverting a Dependency with a Port

Suppose inventory exposes the stock reservation capability:

~~~java
package com.acme.shop.inventory;

public interface StockReservation {

    void reserve(String orderId, String productCode, int quantity);
}
~~~

The inventory module defines the required port in its `spi` package:

~~~java
package com.acme.shop.inventory.spi;

public interface OrderReservationContext {

    boolean isOrderConfirmed(String orderId);
}
~~~

Inventory's internal service only depends on the port:

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.spi.OrderReservationContext;
import org.springframework.stereotype.Component;

@Component
class ReservationService {

    private final OrderReservationContext orderContext;

    ReservationService(OrderReservationContext orderContext) {
        this.orderContext = orderContext;
    }

    void reserve(String orderId, String productCode, int quantity) {
        if (!orderContext.isOrderConfirmed(orderId)) {
            throw new IllegalStateException("Order is not confirmed");
        }

        // Apply reservation rules and update stock levels.
    }
}
~~~

The order module provides an adapter implementing the port. The adapter can call order's internal components because they belong to the same module:

~~~java
package com.acme.shop.order.internal.integration;

import com.acme.shop.inventory.spi.OrderReservationContext;
import com.acme.shop.order.internal.OrderQueryService;
import org.springframework.stereotype.Component;

@Component
class OrderReservationContextAdapter implements OrderReservationContext {

    private final OrderQueryService orderQueryService;

    OrderReservationContextAdapter(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Override
    public boolean isOrderConfirmed(String orderId) {
        return orderQueryService.isConfirmed(orderId);
    }
}
~~~

Dependency relationship after inversion:

~~~text
order ─────────────> inventory
  │                       ▲
  │ implements            │ owns
  │                       │
  └── OrderReservationContext
       (port / abstraction)
~~~

Explanation:

- Inventory owns the port because inventory is the module that needs order status information.
- ReservationService only knows the interface inside the inventory module.
- The order adapter implements that interface and uses the internal OrderQueryService.
- The inventory module does not import or reference types from the order module.
- The order module depends on inventory to use the SPI contract.

In Spring, the adapter can be registered as a bean and injected into inventory's service. Ensure the application's component scanning configuration and bean initialization conditions fit the module organization.

## 4. Graph Before and After Inversion

| Before refactoring | After refactoring |
|---|---|
| order → inventory | order → inventory |
| inventory → order | No source-code dependency inventory → order remains |
| Cycle order ↔ inventory exists | Graph is one-way order → inventory only |
| Inventory directly references OrderQuery | Inventory references the OrderReservationContext port it owns |
| Order and inventory know each other's details | Order supplies an adapter for inventory's contract |

Inverting the dependency does not eliminate the runtime coordination need. Inventory still receives the answer from order's adapter. What changes is the source-code dependency and contract ownership: the module needing the information defines what it needs; the other module implements that contract.

This approach fits especially well when one module needs to synchronously invoke a capability or query information from another module while keeping the dependency direction from pointing back.

## 5. What Part Does a Named Interface Solve?

A named interface is a Spring Modulith mechanism used to **expose a subpackage as a named part of the API** of an application module. It allows consumer modules to depend specifically on the contract that the provider intentionally opens.

For example, inventory's SPI package is exposed under the name `reservation-spi`:

~~~java
@org.springframework.modulith.NamedInterface("reservation-spi")
package com.acme.shop.inventory.spi;
~~~

The order module needing to implement this port can declare the permitted dependencies:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory",
        "inventory::reservation-spi"
    }
)
package com.acme.shop.order;
~~~

Where:

- `inventory` allows order to use inventory's default API, such as `StockReservation`.
- `inventory::reservation-spi` allows order to reference the `OrderReservationContext` interface inside the named interface.
- The name after `::` must match the value in `@NamedInterface`.

A named interface makes contracts explicit and keeps other internal packages closed. It works well when a module wants to expose a specialized group of interfaces or data types to another module.

## 6. Named Interfaces Do Not Break Cycles on Their Own

Clearly distinguish the two goals:

- **Abstraction/port** changes where the contract lives and the dependency direction between modules.
- **Named interface** exposes a subpackage so another module can depend on the contracts inside it.

If order still references inventory's API and inventory still references order's API, turning both packages into named interfaces does not remove the two edges. The graph remains:

~~~text
order  ─────────> inventory
  ^                    |
  |                    |
  └────────────────────┘
~~~

A named interface only clarifies that the edges go through exposed APIs. To eliminate the cycle, the team still has to change the dependency direction, such as moving a port to the module owning the need, converting an interaction into an event, or extracting a genuinely shared contract.

Do not use `@NamedInterface` as a way to "bypass" cycle errors. It is an API surface management mechanism, not an automatic dependency-inversion algorithm.

## 7. When to Use an Abstraction, a Named Interface, or a Shared Contract Module?

| Situation | Approach |
|---|---|
| Module A needs a behavior or data from B, while B is also directly calling A. | Identify B's need and place a port in the module owning the need; A implements the port if appropriate. |
| The providing module already has a group of stable APIs in a subpackage. | Annotate the package with `@NamedInterface` and restrict dependencies to that named interface. |
| Multiple modules genuinely share the same stable concept or contract. | Consider a small contract module that the parties both depend on. |
| A module only needs to announce that an event happened, without synchronously calling the other module. | Consider application events so the publisher does not need to reference the listener. |
| Two modules have a concept with the same name but different semantics. | Keep separate models inside each module and translate at the boundary. |

A shared contract module should contain only truly stable abstractions with clear ownership. Do not arbitrarily dump entities, repositories, or helpers into a `common` package, as that easily turns into an oversized shared module.

## 8. Another Option: Use Events to Eliminate Reverse Calls

If the inventory module only needs to announce that stock has been reserved, it can publish an event without directly calling the order module.

For example, inventory defines and publishes its event:

~~~java
package com.acme.shop.inventory;

public record StockReserved(
    String orderId,
    String productCode,
    int quantity
) {
}
~~~

~~~java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.StockReserved;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

@Component
class StockReservationPublisher {

    private final ApplicationEventPublisher events;

    StockReservationPublisher(ApplicationEventPublisher events) {
        this.events = events;
    }

    void publishReservation(String orderId, String productCode, int quantity) {
        events.publishEvent(new StockReserved(orderId, productCode, quantity));
    }
}
~~~

The order module listens to the event:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.inventory.StockReserved;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class StockReservedHandler {

    @EventListener
    void on(StockReserved event) {
        // Update order processing status according to the stock reservation event.
    }
}
~~~

In this case, order references the event type exposed by inventory, creating the dependency order → inventory. Inventory does not need to import order's handler; it simply emits an event under its own ownership.

Events are suitable when the emitter only needs to announce a business fact. If the emitter needs a synchronous answer to decide whether to continue or stop, a port/interface may be more appropriate. Also consider transaction semantics, idempotent/repeated handling, and data consistency when using events.

## 9. Avoid Refactorings That Make Cycles Harder to Understand

**Moving interfaces into a common package without defining ownership.** If a shared package holds every interface in the application, it can become a centralized dependency hub that is hard to change.

**Letting the interface depend on implementations.** An abstraction stops being useful if its signature returns internal entities or repositories from the implementing module.

**Exposing entire packages just to make verification pass.** Widening the API can mask encapsulation issues without removing the cycle.

**Keeping both the direct call and the new port.** After migrating the consumer to the abstraction, remove the old dependency path if it is no longer needed; otherwise, the cycle remains.

**Splitting modules too early.** Not every shared interface warrants a new application module. Split only when the contract has independent meaning and clear ownership.

**Creating forwarding adapters without a clear boundary.** An adapter should translate between models or protocols, rather than merely adding an extra indirection layer that makes code harder to trace.

## 10. Checking Dependencies After Refactoring

After changing contracts and dependency directions, run architectural verification:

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

You can inspect a module's direct dependencies to confirm the post-refactoring graph:

~~~java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule order = modules.getModuleByName("order")
        .orElseThrow();

order.getDirectDependencies(modules).forEach(dependency ->
        System.out.printf(
                "%s -> %s%n",
                dependency.getSourceType().getName(),
                dependency.getTargetType().getName()
        )
);
~~~

When verification fails, look up the source type and target type producing the edge. Determine whether the remaining dependency comes from a field, parameter, return type, method call, or another reference. Then consider whether the contract should become a port, be exposed via a named interface, or be replaced with an event.

`verify()` checks the rules represented by the Spring Modulith model. It does not automatically judge whether an abstraction has the right business ownership or whether an event has suitable semantics; those decisions require human review.

## 11. Process for Routing Dependencies Through an Abstraction or Named Interface

1. **Draw the current cycle.** Record the source module, target module, and the classes creating each edge.
2. **Identify the need in each direction.** Which module needs behavior, data, or notifications from the other?
3. **Choose the abstraction owner.** Place the port in the module that has the need and define a minimal contract.
4. **Move the implementation to an adapter.** The other module implements the port and translates to its internal model.
5. **Expose the right package.** If an adapter in another module needs to reference a port in a subpackage, use `@NamedInterface`.
6. **Declare allowed dependencies.** Use `allowedDependencies` in the form `module::interface` where appropriate.
7. **Remove old direct references.** Delete the reverse dependency path that was replaced.
8. **Verify the graph.** Run `ApplicationModules.verify()` and review direct dependencies.
9. **Test behavior.** Run use-case tests to ensure dependency inversion did not unexpectedly alter business rules.

After refactoring, the module graph should have simple, explainable dependency directions. If a cycle still remains, examine whether another contract or an event interaction can replace the remaining edge.

## Key Takeaways

Routing a dependency through an abstraction allows the module that owns a need to define the port it requires; another module can implement that port via an adapter. This inverts the source-code dependency and can turn a bidirectional graph into a unidirectional one.

A named interface exposes the exact package containing the contract and restricts which packages consumer modules are allowed to reference. It does not automatically remove a cycle if two modules still reference each other. Combine the two techniques properly: use an abstraction to redirect the dependency, use a named interface to express the API surface, and verify the graph with `ApplicationModules.verify()`.
