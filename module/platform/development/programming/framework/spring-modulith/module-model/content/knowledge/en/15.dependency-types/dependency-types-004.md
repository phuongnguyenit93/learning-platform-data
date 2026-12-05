# Event Publication and Event Listeners Create Relationships

Modules in a Spring Modulith application can collaborate without calling each other's services directly. One module publishes a business event when something happens; interested modules register listeners to react to that event. This style of communication keeps the event-publishing module unaware of how many modules are listening.

Even without direct service calls, an event listener still creates an architectural dependency. The listening module must reference the event type owned by the publishing module. Therefore, the dependency goes from the listener module to the module owning the event type. Understanding this dependency direction helps you design clean event APIs and avoid creating cycles between modules.

## 1. A Business Event Connects Two Modules

Suppose a sales application has two modules:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   └── events
│       └── OrderCompleted.java
└── inventory
    └── InventoryOnOrderCompleted.java
```

When an order completes, the `orders` module emits an `OrderCompleted` event. The `inventory` module listens for the event to update its reservation workflow or stock quantities.

```mermaid
flowchart LR
    orders[orders] -->|publish OrderCompleted| event((OrderCompleted))
    event -->|listener receives event| inventory[inventory]
```

The runtime execution flow runs from publisher to listener. However, the source-code dependency runs from `inventory` to `orders`, because the listener must import the `OrderCompleted` type. The `orders` module only calls Spring's event-publishing API and does not need to import `inventory`'s listener class.

## 2. Defining the Event Type as a Public Contract

Place the event type in a publicly exposed package of the `orders` module. If you want to manage event contracts as a separate Named Interface, annotate the `events` package:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Create the event payload:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderCompleted(
        UUID orderId,
        Instant completedAt
) {}
```

The event payload is the contract that listeners consume. It should contain the business data needed for consumers to process it, such as the order ID and completion timestamp. Avoid putting JPA entities or internal objects with complex lifecycles directly into the event; consumers should not have to access the publisher's persistence structure to understand the event.

If you do not need a separate Named Interface, you can place the event type directly in the root package `com.acme.shop.orders`. In that case, the root package serves as the module's default public API. Regardless of which location you choose, the event type must reside within the API surface that other modules are allowed to reference.

## 3. Publishing the Event from the Source Module

Spring provides `ApplicationEventPublisher` for beans to publish application events:

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.UUID;

import com.acme.shop.orders.events.OrderCompleted;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void complete(UUID orderId) {
        // Update order status in orders business logic.

        events.publishEvent(new OrderCompleted(orderId, Instant.now()));
    }
}
```

`OrderService` creates the event and passes it to `ApplicationEventPublisher`. The publisher does not need to know that `InventoryOnOrderCompleted` exists. When multiple modules are interested in `OrderCompleted`, each module can register its own listener without modifying `OrderService`.

To maintain business consistency, clearly define when the event is published. If the event signifies that the order has been saved successfully, publish the event within the appropriate transaction flow and choose a listener mechanism that ensures consumers only process it once the source transaction has committed. Do not publish `OrderCompleted` before the completed state is actually confirmed.

## 4. Listening to Events in Another Module

The `inventory` module references the event contract and declares a listener. Spring Modulith provides `@ApplicationModuleListener` for cross-module event handling:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderCompleted;
import org.springframework.stereotype.Component;
import org.springframework.modulith.events.ApplicationModuleListener;

@Component
public class InventoryOnOrderCompleted {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory workflow by orderId.
    }
}
```

`@ApplicationModuleListener` is Spring Modulith's way of supporting listeners for inter-module communication. This annotation combines transactional and asynchronous event handling under Spring Modulith's default configuration. When you need synchronous execution or different transactional behavior, choose the appropriate listener annotation and configuration, and explicitly test execution timing.

The listener only needs to know the event contract. It does not need to reference `OrderService`, repositories, or internal entities of `orders`. As a result, the publisher and consumer communicate through a small, stable contract.

## 5. Dependency Direction Created by Event Listeners

In the example above, `InventoryOnOrderCompleted` lives in the `inventory` module, while its method parameter is `OrderCompleted`, which belongs to the `orders` module. Consequently, the module model contains the dependency:

```mermaid
flowchart LR
    inventory[inventory] -->|references event type| orders[orders]
```

This is the dependency direction at the source-code level. At runtime when the event is published, data flows from the publisher `orders` to the listener `inventory`; these two directions describe two different aspects:

| Perspective | Relationship Direction | Reason |
|---|---|---|
| Runtime execution flow | `orders` → `inventory` | The publisher emits the event and the listener receives it |
| Architectural dependency | `inventory` → `orders` | The listener imports the event type owned by `orders` |

Do not infer that the publisher depends on all its listeners. If `orders` only publishes events through Spring and does not reference any classes belonging to `inventory`, it has no direct source-code dependency on the consumer module.

## 6. Declaring Allowed Dependencies

Because `inventory` references an event type belonging to `orders`, the allow-list (if used) must be declared on the `inventory` module.

If the event resides in the public root package of `orders`, you can declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shop.inventory;
```

If the event resides in the Named Interface `orders::events`, allow only that specific interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

Declaring `orders::events` states that `inventory` is allowed to reference the exposed event contract. It does not grant access to implementation packages such as `orders.internal`. If `inventory` also needs another API from `orders`, consider declaring the required dependencies scoped accurately to the contracts needed.

## 7. Verifying Event Relationships with Spring Modulith

Create an architecture test in the application's root package:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesEventBasedModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Spring Modulith analyzes modules and dependencies expressed in source code, including event types referenced by listeners. Therefore, a listener referencing another module's event type still counts as a dependency and must obey API rules as well as `allowedDependencies`.

When the test fails, identify the module containing the listener, the module owning the event type, and the package containing the event. If the listener is importing an internal class, move the event contract to a public package or a Named Interface. If the dependency is valid but not yet declared, update the allow-list according to the architectural intent.

`ApplicationModules.verify()` verifies static architectural relationships. It does not prove that the listener is actually invoked, succeeds in processing, or can recover from failures. For runtime behavior, write an integration test that publishes the event and verifies that the listener produces the expected outcome.

## 8. Distinguishing Event Listener Types

Spring Framework and Spring Modulith provide several ways to receive events. The choice of annotation affects when and how the listener executes, but it does not change the dependency rule: a listener that references an event type depends on the module owning that type.

| Mechanism | Key Characteristics | When to Consider |
|---|---|---|
| `@EventListener` | Regular application event listener, typically processed synchronously on the publishing thread | Simple handling requiring immediate response in the same thread |
| `@TransactionalEventListener` | Binds listener execution to a transaction phase, defaulting to after commit | Consumer must only run when the source transaction reaches the appropriate phase |
| `@ApplicationModuleListener` | Spring Modulith annotation for cross-module listeners, combining asynchronous and transactional handling under default configuration | Decoupling consumer processing from the publisher thread |

Do not treat these annotations as providing identical delivery guarantees in every situation. With asynchronous listeners, consider the executor, error handling, retry capability, and consumer idempotency. If you need to persist publication state to track and replay unprocessed events, configure an event publication registry appropriate for the application's storage infrastructure.

## 9. Avoiding Cycles Through Event Contracts

Event-based communication keeps the publisher from depending on the listener, but it does not automatically eliminate all cycles. For example, `orders` publishes `OrderCompleted` and `inventory` listens to that event. If `inventory` in turn publishes an event whose contract belongs to `inventory`, and a listener in `orders` references that contract, the two modules can form a bidirectional dependency.

```mermaid
flowchart LR
    inventory[inventory] -->|OrderCompleted| orders[orders]
    orders -->|InventoryAdjusted| inventory
```

Check event ownership. An event should be owned by the module responsible for that business event. If two modules genuinely need to share an independent contract, you can design an appropriate API or contract module, while avoiding creating an arbitrary shared package merely to bypass a dependency cycle.

In addition, do not include callbacks or references to consumer beans in the event payload. The publisher should not know which consumer handles the event, and the consumer should not call back into the publisher through internal objects.

## 10. Self-Check Exercise

With `orders` publishing `OrderCompleted` and `inventory` listening, evaluate these scenarios:

| Scenario | Architectural Dependency | Expected Outcome |
|---|---|---|
| `inventory` listener references an event in the public root package of `orders` | `inventory` → `orders` | Valid if the dependency is allowed |
| Event resides in `orders.events`, a package annotated with `@NamedInterface("events")` | `inventory` → `orders::events` | Valid when the allow-list permits the named interface |
| Listener imports `orders.internal.OrderEntity` | `inventory` → internal package of `orders` | API boundary violation |
| `orders` only publishes the event and does not reference `inventory` | No direct dependency `orders` → `inventory` | Publisher does not need to know about the listener |
| Two modules reference each other's event types | Bidirectional dependency | Risk of a module cycle |

Write an integration test that publishes `OrderCompleted`, verifies that the listener is invoked, and checks the resulting business state after processing. Then run `ApplicationModules.verify()` to confirm that the event contract is placed in the public API and the dependency graph has no unintended relationships. Through this exercise, you should clearly distinguish runtime event flow from the architectural dependency direction created by the event type.
