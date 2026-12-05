# Cycles Created by Event Listeners

Events are an important way for application modules to communicate without directly calling each other's Spring beans. However, **an event listener still introduces a module-level dependency**: the module declaring the listener depends on the module that owns the event type. Therefore, using events does not automatically guarantee an acyclic module graph.

A one-way listener normally creates a single dependency edge. A cycle occurs when an opposite relationship also exists—for example, two modules listen to each other's events, or one module both listens to another module's event and directly calls that module's components in the reverse direction.

## 1. Which Direction Does an Event Listener Dependency Point?

Suppose the `orders` module publishes the `OrderCompleted` event, while the `inventory` module listens to that event to update stock:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderCompleted.java
│   └── OrderManagement.java
└── inventory
    └── InventoryEventHandler.java
```

The event is owned by the publishing module:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {
}
```

The `orders` module publishes the event using `ApplicationEventPublisher`:

```java
package com.example.shop.orders;

import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderManagement {

    private final ApplicationEventPublisher events;

    public OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void complete(UUID orderId) {
        // Finalize the order state before publishing the event.
        events.publishEvent(new OrderCompleted(orderId));
    }
}
```

The `inventory` module listens to the event:

```java
package com.example.shop.inventory;

import com.example.shop.orders.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryEventHandler {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory based on the completed order.
    }
}
```

In the Spring Modulith model, the relationship is represented in the direction **listening module → event-publishing module**:

```text
inventory ──[EVENT_LISTENER]──> orders
```

The reason is that `inventory` needs to know the `OrderCompleted` type to declare the listener. Conversely, `orders` only calls Spring's `ApplicationEventPublisher` and does not need to know which module will receive the event. The publisher does not need to inject the listener bean.

Spring Modulith classifies this relationship as `DependencyType.EVENT_LISTENER`. Its Javadoc describes it as a dependency caused by a module declaring a listener for an event published by another module; the target module does not need to be bootstrapped just to run the source module. That makes this dependency different from `USES_COMPONENT`, yet it is still a module relationship that must be included in architectural analysis.

## 2. A Single Event Listener Does Not Form a Cycle on Its Own

In the example above, there is only a single edge `inventory → orders`. There is no reverse edge `orders → inventory`, because `orders` does not call components of `inventory` and does not import types from that module.

This is an acyclic graph:

```text
inventory ──[EVENT_LISTENER]──> orders
```

Multiple modules can listen to events from `orders` at the same time:

```text
inventory ──[EVENT_LISTENER]──> orders
shipping  ──[EVENT_LISTENER]──> orders
loyalty   ──[EVENT_LISTENER]──> orders
```

These are still edges all pointing toward the event-publishing module. `orders` does not need to know how many listeners exist and does not need to change when a new event-consuming module is added. This integration style reduces direct coupling from the publishing module to receiving modules.

## 3. A Cycle Appears When a Reverse Relationship Exists

Suppose `orders` still injects `InventoryManagement` to invoke an operation directly, while `inventory` listens to `OrderCompleted`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

import com.example.shop.orders.Order;

@Service
class OrderManagement {

    private final InventoryManagement inventory;

    OrderManagement(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    void complete(Order order) {
        // Complete the order...
        inventory.updateStockFor(order);
    }
}
```

Suppose `InventoryEventHandler` still listens to the event published by `orders`. Then the model has two edges:

```text
orders    ──[USES_COMPONENT]──> inventory
inventory ──[EVENT_LISTENER]─> orders
```

The two edges form the cycle `orders ↔ inventory`. The fact that one edge is an event listener does not eliminate the dependency edge in the model. `ApplicationModules.verify()` inspects the application-module-level dependency graph and can report a cycle violation.

To break the cycle, determine which functionality must be called synchronously and which can be triggered via an event. If updating stock is a reaction after an order completes, `orders` can simply publish `OrderCompleted` and drop the direct call to `InventoryManagement`. Then only the `inventory → orders` edge remains.

## 4. Two Modules Listening to Each Other's Events

A cycle can also form even without any direct Spring bean calls. For example:

- `inventory` listens to `OrderCompleted` published by `orders`.
- `orders` listens to `StockReserved` published by `inventory`.

Both events are placed in the API package of their owning module:

```java
package com.example.shop.inventory;

import java.util.UUID;

public record StockReserved(UUID orderId) {
}
```

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {
}
```

The listeners create two edges:

```text
inventory ──[EVENT_LISTENER: OrderCompleted]──> orders
orders    ──[EVENT_LISTENER: StockReserved]────> inventory
```

This is a module-level cycle even though both sides only use events. Thus, event-driven does not mean dependency-free. Every event-consuming module still depends on the publishing module's event contract.

If the business domain truly requires bidirectional exchange, review use-case ownership and state flow. Perhaps one module should orchestrate the process, or a dedicated orchestrating module is needed to receive events and decide the next step. Avoid letting two modules continuously react to each other without a clear orchestration direction.

## 5. Distinguishing Architectural Cycles from Runtime Event Loops

The two concepts are related but not identical:

| Phenomenon | Meaning | Example |
|---|---|---|
| Dependency graph cycle | A dependency path goes from module A through module B and back to A | `orders → inventory → orders` |
| Runtime event loop | Listeners publish new events causing the listener chain to trigger repeatedly | `OrderCompleted` → `StockReserved` → `OrderCompleted` → ... |

A cycle in the graph does not necessarily cause an infinite loop. Two modules may listen to each other's events while each listener runs once and does not emit an event that re-triggers the chain.

Conversely, an event loop is often a symptom of a bidirectional dependency relationship, yet its immediate cause is handler logic publishing new events without a termination condition or state guard. Merely switching listeners to asynchronous execution does not resolve a business loop.

When designing events, use names representing business facts that have occurred, such as `OrderCompleted` or `StockReserved`, rather than using events like circular commands bouncing between two modules. Listeners should check current state, handle events idempotently, and avoid re-publishing the same or equivalent event unless a new state transition occurred.

## 6. Inspecting Event Listener Dependencies in the Model

You can filter specifically for dependencies created by event listeners using `getDirectDependencies(...)`:

```java
package com.example.shop;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.DependencyType;

class EventDependencyReport {

    void printEventListenerDependencies() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        for (ApplicationModule module : modules) {
            module.getDirectDependencies(modules, DependencyType.EVENT_LISTENER)
                    .stream()
                    .forEach(dependency -> System.out.printf(
                            "%s listens to event from %s: %s%n",
                            module.getIdentifier(),
                            dependency.getTargetModule().getIdentifier(),
                            dependency.getTargetType().getName()));
        }
    }
}
```

In the output:

- `module.getIdentifier()` is the identifier of the module declaring the listener, i.e., the side creating the dependency.
- `dependency.getTargetModule()` is the module owning the event type.
- `dependency.getTargetType()` is the referenced type, typically the event type.
- `DependencyType.EVENT_LISTENER` filters specifically for dependencies detected from listeners.

When you see two modules appearing in both directions, inspect each event type and listener method to pinpoint which contract creates the reverse edge.

## 7. Checking Cycles with ApplicationModules.verify()

Spring Modulith provides architectural verification at the application module level. The test is typically written as follows:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Verification covers the rule that the module graph must be acyclic, that other modules are accessed through API packages, and that dependencies lie within the allow-list if the module declares `allowedDependencies`.

If `inventory` listens to events from `orders`, the `inventory` module must be allowed to depend on `orders` when `allowedDependencies` is configured. Event listeners do not bypass the dependency allow-list rule just because the event-publishing module does not need to be bootstrapped.

Example declaration in `inventory/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.example.shop.inventory;
```

If the `orders` module also depends back on `inventory`, the allow-list cannot make the cycle vanish. The allow-list answers whether a dependency is permitted; the DAG check answers whether the relationships form a cycle.

## 8. How to Break a Cycle Created by Event Listeners

When `verify()` reports a cycle containing `EVENT_LISTENER`, follow this sequence:

1. List the direct edges of each module and label them as `EVENT_LISTENER`, `USES_COMPONENT`, `ENTITY`, or `DEFAULT`.
2. For each listener edge, identify the event-publishing module and the event-consuming module.
3. Find the reverse path from the publishing module back to the consuming module. The reverse path may come from a second listener, a component call, an entity reference, or an API type.
4. Decide which module should own the use case and business state. Avoid having two modules orchestrate a single workflow bidirectionally.
5. Replace unnecessary direct calls with one-way events, or move the orchestration to an appropriately responsible module.
6. Update `allowedDependencies` according to the remaining contracts and re-run `ApplicationModules.verify()`.
7. Separately test for the risk of runtime event loops using tests for publish/listen chains and termination conditions.

A small analysis table helps clarify the path forming the cycle:

| Source module | Target module | Dependency type | Question to answer |
|---|---|---|---|
| `inventory` | `orders` | `EVENT_LISTENER` | Does inventory genuinely need to consume this event? |
| `orders` | `inventory` | `USES_COMPONENT` | Can the direct call be replaced with a business event? |
| `orders` | `inventory` | `EVENT_LISTENER` | Is orders reacting back to an inventory event? |

Not every bidirectional dependency should be resolved by converting everything into events. Sometimes module boundaries are misplaced, or a use case belongs in a different owning module. Fix dependency directions based on business responsibilities rather than merely making the test pass.

## 9. Designing Intentional One-Way Events

A maintainable flow is one where the module owning the event publishes a fact after completing a state transition, and interested modules register listeners on their own:

```text
                  OrderCompleted
orders ───────────────────────────────────┐
                                          │
                    ┌─────────────────────┼─────────────────────┐
                    ▼                     ▼                     ▼
               inventory              shipping               loyalty
               (listener)              (listener)             (listener)
```

The `orders` module does not need to know the list of listeners. Each receiving module handles the work belonging to its responsibility. If a listener needs to ask another module to perform an action, consider a command API with a clear owner or a dedicated orchestration flow rather than creating a chain of back-and-forth reactive events.

Spring's default event publication runs synchronously; asynchronous or transactional listeners can alter execution timing and transaction boundaries. Those choices affect consistency, error handling, and retryability, but do not alter the architectural dependency direction that Spring Modulith infers from event types and listeners.

For listeners requiring durable processing, Spring Modulith provides the Event Publication Registry for transactional event listeners to record publications and support handling incomplete publications. This mechanism supports reliability in event processing; it does not replace designing an acyclic module graph.

## 10. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Using events leaves modules with no dependencies | The listener module still depends on the module owning the event type |
| `EVENT_LISTENER` is identical to `USES_COMPONENT` | A listener dependency does not require bootstrapping the target module to run the source module; a component dependency does |
| A single listener always creates a cycle | A one-way listener creates only one edge; a reverse dependency path is required for a cycle |
| Two modules listening to each other's events always cause an infinite loop | They create a dependency cycle; a runtime loop only happens if handlers emit events triggering a repeated chain |
| Making listeners async removes the dependency cycle | Async changes execution mode, not the module listener relationship |
| Allowing the dependency in `allowedDependencies` resolves the cycle | An allow-list does not change graph structure and cannot break a cycle |

Use events to decouple the publishing module from the list of consuming modules, while still governing the dependency direction of listeners. An event listener is an intentional architectural edge; when those edges lead back to the starting module, re-examine use-case ownership, event direction, and orchestration responsibilities.

References: [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html), [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html), [DependencyType Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html), [ApplicationModule Javadoc](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html).
