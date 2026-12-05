# Cycle Appears After Adding an Event Listener

## Why can adding a listener create a dependency cycle?

In Spring Modulith, application events let a module publish notifications about a business event without calling each consumer directly. Even so, a listener still creates a dependency in the module model: the module containing the listener must know the event type it receives.

Therefore, when adding a listener, the dependency graph can change even if the publishing module adds no direct calls to the receiving module.

A cycle typically appears when two modules already have a direct dependency in one direction, and then a listener adds a dependency in the opposite direction. For example:

- The **orders** module calls an API on **inventory** to check or reserve stock before confirming an order.
- The **inventory** module registers a listener to receive the **OrderCompleted** event published by **orders**.
- The listener references an event type belonging to **orders**, so the model records that **inventory** depends on **orders**.
- The earlier API call creates a dependency direction from **orders** to **inventory**.

As a result, the two modules form a cycle. `ApplicationModules.verify()` can detect this cycle and fail architecture verification.

## Understand the dependency direction created by an event listener

Suppose the event is declared in the `orders` module:

~~~java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {}
~~~

The `inventory` module has a listener:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.orders.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOrderCompletedListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory for the completed order.
    }
}
~~~

Code in `inventory` imports `OrderCompleted` from `orders`. Therefore, the dependency direction in the module model is:

~~~mermaid
flowchart LR
    I["inventory<br/>event listener"] -->|"references OrderCompleted"| O["orders<br/>event contract"]
~~~

This direction can be confusing if you look only at runtime execution flow. At runtime, `orders` publishes the event and `inventory` receives it. However, the static dependency inferred from source code runs from the module with the listener to the module owning the event type.

The publishing module does not need to import the listener. Hence, publishing an event by itself does not create a reverse dependency from `orders` to `inventory`. The reverse dependency may already exist because `orders` calls an API, imports a type, or uses a bean from `inventory`.

## Complete example that forms a cycle

Suppose `orders` needs to check remaining stock before accepting an order. It injects an `inventory` API:

~~~java
package com.acme.shop.orders;

import com.acme.shop.inventory.api.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class OrderAcceptance {

    private final StockAvailability stock;

    OrderAcceptance(StockAvailability stock) {
        this.stock = stock;
    }

    void accept(String productCode, int quantity) {
        if (!stock.isAvailable(productCode, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        // Confirm the order and publish OrderCompleted when business logic finishes.
    }
}
~~~

The inventory API is exposed from `inventory`:

~~~java
package com.acme.shop.inventory.api;

public interface StockAvailability {
    boolean isAvailable(String productCode, int quantity);
}
~~~

The API package is annotated as a named interface:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.inventory.api;
~~~

The `orders` module declares a dependency on this API:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
~~~

In the opposite direction, a listener in `inventory` receives `OrderCompleted` from `orders`. The dependency graph becomes:

~~~mermaid
flowchart LR
    O["orders"] -->|"StockAvailability"| I["inventory"]
    I -->|"OrderCompleted listener"| O
~~~

The two arrows form a cycle `orders → inventory → orders`. Having each direction use an exposed API does not eliminate the cycle. A named interface restricts which packages are accessible; it does not change the dependency direction between two modules.

## Confirm the cause from the verification message

When an error occurs after adding a listener, run verification on the module model:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Read the full violation message and determine:

1. Which module is the source of the dependency?
2. Which module is the target of the dependency?
3. Does the relationship come from a bean/API call, a type import, or an event listener?
4. Which package owns the event type referenced by the listener?
5. Are there other paths forming a cycle between the two modules?

You can use `detectViolations()` to inspect the list of violations while investigating:

~~~java
var modules = ApplicationModules.of(ShopApplication.class);

modules.detectViolations()
    .forEach(System.out::println);
~~~

Do not conclude the listener is the sole cause simply because the error appeared right after adding it. The listener may just be exposing a reverse dependency that already existed in the codebase. Inspect both directions of the graph as well as types referenced indirectly in the event payload.

## Inspect the event payload and nested types as well

An event can create dependencies through the primary event type and through types appearing in its payload. For example:

~~~java
public record OrderCompleted(
    Order order,
    List<OrderLine> lines
) {}
~~~

If `Order` or `OrderLine` belongs to an internal package of `orders`, external listeners can pull in dependencies on internal implementation details. This widens the event contract beyond what consumers need.

Define payloads using public, stable types:

~~~java
package com.acme.shop.orders.events;

import java.util.List;
import java.util.UUID;

public record OrderCompleted(
    UUID orderId,
    List<CompletedOrderLine> lines
) {
    public OrderCompleted {
        lines = List.copyOf(lines);
    }
}
~~~

~~~java
package com.acme.shop.orders.events;

public record CompletedOrderLine(
    String productCode,
    int quantity
) {}
~~~

Switching the payload to public DTOs does not automatically remove the dependency from the listener to the module containing the event. It ensures the dependency goes only through a stable contract and avoids leaking internal entities or packages. To break the cycle, you must also address the reverse dependency direction.

## Option 1: Remove the reverse call and use event choreography

If `orders` does not need the inventory result immediately within the same business call, you can convert the interaction into a two-way event workflow.

Example:

1. `orders` publishes `OrderPlaced`.
2. `inventory` listens to `OrderPlaced` and reserves stock.
3. `inventory` publishes `StockReserved` or `StockRejected`.
4. `orders` listens to the outcome and updates order status.

Dependency graph when event contracts are placed in an independent module:

~~~mermaid
flowchart LR
    O["orders"] --> C["ordercontracts"]
    I["inventory"] --> C
~~~

In a real model, you can keep event contracts in the owning module or in a separate contract module. What matters is avoiding a reverse direct call solely for a synchronous result when the business flow can proceed through states and events.

This approach changes business semantics. An order may sit in `PENDING_STOCK` while waiting for the result. You need to clearly design:

- Intermediate states and valid state transitions.
- Idempotent handling of duplicate events.
- Retries when a consumer fails temporarily.
- Timeouts or fallback handling when no result arrives.
- Compensation or releasing reservations if an order is canceled.
- Monitoring publication and processing status when high reliability is required.

Event choreography fits when the business accepts eventual consistency and modules can coordinate via explicit states.

## Option 2: Move the event contract into an independent module

If `orders` still needs to call the `inventory` API synchronously while `inventory` also needs notifications about orders, you can extract the event type into an independent contract module.

Example structure:

~~~text
com.acme.shop
├── orders
│   └── OrderManagement.java
├── inventory
│   ├── api
│   │   └── StockAvailability.java
│   └── OrderCompletedListener.java
└── ordercontracts
    └── OrderCompleted.java
~~~

The event type is placed in the `ordercontracts` module:

~~~java
package com.acme.shop.ordercontracts;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {}
~~~

Both `orders` and `inventory` use the event type from the contract module. The `inventory` module registers the listener:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.ordercontracts.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderCompletedListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory.
    }
}
~~~

The `orders` module publishes the same event type:

~~~java
package com.acme.shop.orders;

import com.acme.shop.ordercontracts.OrderCompleted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
class OrderEventPublisher {

    private final ApplicationEventPublisher events;

    OrderEventPublisher(ApplicationEventPublisher events) {
        this.events = events;
    }

    void publishCompleted(java.util.UUID orderId) {
        events.publishEvent(new OrderCompleted(orderId));
    }
}
~~~

The relationships are now:

- `orders` depends on `inventory::api` to call `StockAvailability`.
- `orders` depends on `ordercontracts` to construct the event.
- `inventory` depends on `ordercontracts` to receive the event.

There is no longer an `inventory → orders` dependency solely because the listener references the event type, so the `orders ↔ inventory` cycle is eliminated provided no other reverse relation exists.

~~~mermaid
flowchart TD
    O["orders"] -->|"Inventory API"| I["inventory"]
    O --> C["ordercontracts"]
    I --> C
~~~

The `ordercontracts` module should remain purely a contract module without reverse dependencies on `orders` or `inventory`. Put only the necessary event types and public data types in it. Avoid turning this module into a shared package holding entities or business logic from multiple modules.

## Option 3: Use dependency inversion for synchronous calls

If `orders` needs to call an inventory capability synchronously, consider placing a port on the side of the module needing that capability. The `inventory` module provides an implementation for the port.

For example, `orders` owns the interface:

~~~java
package com.acme.shop.orders.api;

public interface StockReservation {
    boolean reserve(String productCode, int quantity);
}
~~~

The `inventory` module implements the interface:

~~~java
package com.acme.shop.inventory;

import com.acme.shop.orders.api.StockReservation;
import org.springframework.stereotype.Component;

@Component
class InventoryStockReservation implements StockReservation {

    @Override
    public boolean reserve(String productCode, int quantity) {
        // Execute inventory's stock reservation rules.
        return true;
    }
}
~~~

`orders` calls the interface it owns:

~~~java
package com.acme.shop.orders;

import com.acme.shop.orders.api.StockReservation;
import org.springframework.stereotype.Service;

@Service
class OrderAcceptance {

    private final StockReservation reservation;

    OrderAcceptance(StockReservation reservation) {
        this.reservation = reservation;
    }
}
~~~

In terms of static dependencies, `inventory` depends on the contract exposed by `orders`; `orders` does not need to depend back on the `inventory` package. Spring can inject the implementation from `inventory` into `orders`'s bean when both modules initialize in the same application context.

This approach works well when the port expresses `orders`'s requirement and `inventory` can implement that contract without distorting business ownership. If the interface is truly an API owned by `inventory` that other modules also need, do not move it into `orders` solely to remove a cycle from the graph. Choose the owner according to domain semantics.

If `inventory` also has a listener receiving events from `orders`, both static relationships point from `inventory` to `orders`. The dependency graph has no cycle as long as `orders` does not import another type or bean from `inventory`.

## Option 4: Merge modules when business boundaries are not independent

Sometimes a cycle indicates that two package groups actually belong to the same capability. If `orders` and `inventory` always need to call each other directly, share the same consistency rules, and have no clear independent contracts, consider merging them into one module.

Merging should be based on business ownership, data, and change lifecycle. Do not merge solely to turn verification green. After merging, redefine the internal API and what external modules are permitted to use.

If the two modules still have independent responsibilities, prefer extracting contracts or inverting dependencies instead.

## Why shouldn't you just relax rules to ignore the cycle?

Several changes do not resolve the root cause:

- Adding each module to `allowedDependencies` on both sides does not remove the cycle; it merely permits those dependency edges.
- Marking modules as `OPEN` widens package access, yet does not alter dependency direction.
- Putting the event type in a named interface of the `orders` module still makes the listener depend on `orders`.
- Catching the error or skipping verification tests removes the architectural signal about module structure.
- Renaming packages without changing the module owning the type does not change the dependency graph either.

`allowedDependencies` is an allowlist for a module's outgoing dependencies. It is not a tool for removing edges or merging modules. If both directions of dependency have a reason to exist, change the design so one direction is eliminated or routed through an independent contract.

## Investigation and resolution workflow

When a cycle appears after adding a listener, proceed in order:

1. Identify the module containing the listener and the module owning the event type.
2. Identify the dependency created by the listener from consumer to event owner.
3. Locate the reverse dependency, typically a service call, API import, or another data type.
4. Check whether the event payload references internal entities or types.
5. Determine whether the business flow requires synchronous responses or accepts event choreography.
6. Choose a fix: remove the reverse call, extract the event contract, apply dependency inversion, or merge modules.
7. Re-run `ApplicationModules.verify()` and read the full output.
8. Check affected module tests and event flows.
9. Keep architecture verification in CI to catch recurring cycles.

Do not make multiple changes at once. Fix one relationship, re-verify the graph, and then proceed. This pinpoints exactly which change eliminated the cycle.

## Practice exercise

An application has two modules, `orders` and `inventory`:

- `OrderService` injects `StockAvailability` from `inventory.api`.
- `InventoryOrderCompletedListener` receives `OrderCompleted` from the `orders.events` package.
- `ApplicationModules.verify()` reports a dependency cycle.

Perform the following:

1. Draw the two dependency edges and identify the edge created by the listener.
2. Confirm whether `orders` needs to call `StockAvailability` synchronously.
3. If eventual consistency is acceptable, design `OrderPlaced`, `StockReserved`, and `StockRejected`.
4. If synchronous calls are still needed, consider placing the event into an independent `ordercontracts` module or placing a port on the side owning the requirement.
5. Verify the event payload contains no `Order` entity or internal types.
6. Re-run verification and explain why the new graph no longer has a cycle.

Expected outcome: the team identifies the reverse dependency caused by the event listener, chooses a change based on business semantics, and keeps event/API contracts in clearly exposed packages.

## Completion criteria

You have mastered this topic when you can explain why a listener creates a dependency from the event-receiving module to the module owning the event type, identify the reverse edge forming the cycle, inspect nested payloads, choose among event choreography, a contract module, dependency inversion, or module merging, and confirm changes with `ApplicationModules.verify()`.

References:

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
