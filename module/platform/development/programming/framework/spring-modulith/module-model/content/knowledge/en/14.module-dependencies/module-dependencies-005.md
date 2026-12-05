# Dependencies from Application Event Listeners

When an application module publishes an application event, another module can register a listener to react to that event. For example, after `order` confirms an order, `shipping` prepares shipment and `notification` sends a confirmation email. The event-publishing module does not need to call each consuming module directly.

In Spring Modulith's module model, this relationship is still a dependency. What is special is that the dependency direction goes from **the module declaring the listener** to **the module owning and publishing the event**. Spring Modulith classifies this relationship as `EVENT_LISTENER`. As a result, the dependency graph accurately shows which module needs which module's event contract, even when the two sides do not invoke each other's Spring beans.

## 1. Which direction does an event listener dependency point?

Suppose an application has three modules:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── events
│       └── OrderPlaced.java
├── shipping
│   └── ShippingOrderEvents.java
└── notification
    └── NotifyOnOrderPlaced.java
```

The `order` module publishes `OrderPlaced`. The two modules `shipping` and `notification` register listeners for that event. The dependency graph has the direction:

```text
shipping ------ EVENT_LISTENER ------> order
notification -- EVENT_LISTENER ------> order
```

The arrow starts from the consumer because the consumer must know the event type it listens to. The `order` module does not need to know which listeners exist; it simply publishes a business-meaningful event.

This differs from a bean dependency:

```text
order -------- USES_COMPONENT ------> inventory
```

Here `order` calls a bean from `inventory`, so `order` depends on a component provided by `inventory`. With events, `shipping` and `notification` depend on `order`'s event contract, while `order` does not depend on the consumers.

## 2. What does `EVENT_LISTENER` mean in Spring Modulith?

`DependencyType.EVENT_LISTENER` indicates that the source module depends on the target module by declaring an event listener for an event published by the target module. Spring Modulith distinguishes this type from `USES_COMPONENT`, which represents a dependency via a Spring component and requires the target module to be bootstrapped in order to run the source module.

With `EVENT_LISTENER`, the target module does not need to be bootstrapped just to run the source module. The source module needs to know the event contract, but does not need to call a bean from the event-publishing module. This is why events are often suitable for side actions that the publisher does not need to coordinate directly.

For example, `shipping` needs to know that an order was placed to create a shipment. It does not need to call `OrderManagement` to ask `order` what to do next. `OrderPlaced` is a sufficient contract for `shipping` to carry out its own responsibility.

`EVENT_LISTENER` is still an architectural dependency that must be managed. If `shipping` listens to `order`'s event, renaming, moving packages, or changing the event payload structure can impact `shipping`. Events reduce direct control coupling, but do not eliminate contract dependencies.

## 3. The publishing module owns the event contract

An event should describe a business fact that has occurred, use a past-tense name, and contain stable data needed by consumers. Avoid putting JPA entities or internal repositories into the payload.

For example, the `order` module publishes an event:

```java
package com.acme.shop.order.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        Instant occurredAt
) {
}
```

`OrderPlaced` describes that an order has been created. The event does not need to contain the `Order` entity, `OrderRepository`, or the entire aggregate. Consumers only receive the data needed to perform their work.

If the `events` package is a subpackage of the `order` module, expose it using a Named Interface:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

A Named Interface makes clear that the events in this package are contracts provided by the `order` module to other modules. Packages such as `order.internal` remain internal implementation.

If an event is placed directly in the root package `com.acme.shop.order`, it belongs to the default API package of the closed module. For a group of events with multiple types, a separately exposed `events` package often helps organize contracts more clearly.

## 4. Publishing events without knowing consumers

The `order` module uses `ApplicationEventPublisher` to publish an event after completing a business state change:

```java
package com.acme.shop.order.internal;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.Instant;

@Service
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    void place(PlaceOrder command) {
        Order order = Order.create(command);
        orders.save(order);

        events.publishEvent(new OrderPlaced(
                order.id(),
                Instant.now()
        ));
    }
}
```

`ApplicationEventPublisher` is a Spring Framework API. The `order` module does not need to inject `ShippingService` or `NotificationService`, nor maintain a list of consumers. When a new module wants to react to `OrderPlaced`, that module registers a listener itself.

In the example, the event is published inside the order creation transaction. When the listener executes depends on the listener annotation the consumer uses. Do not assume every event listener automatically runs after commit or asynchronously.

## 5. Consuming modules register listeners

The `shipping` module listens to the event via `@ApplicationModuleListener`:

```java
package com.acme.shop.shipping;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingOrderEvents {

    private final ShippingService shipping;

    ShippingOrderEvents(ShippingService shipping) {
        this.shipping = shipping;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        shipping.prepareShipment(event.orderId());
    }
}
```

The `notification` module can register a listener independently:

```java
package com.acme.shop.notification;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotifyOnOrderPlaced {

    private final NotificationService notifications;

    NotifyOnOrderPlaced(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notifications.sendOrderConfirmation(event.orderId());
    }
}
```

The two listeners do not need to know about each other. They only need to know `OrderPlaced`, which is the event contract owned by `order`. Therefore, Spring Modulith records two separate dependencies: `shipping -> order` and `notification -> order`.

## 6. Which listeners create event dependencies?

Spring Modulith detects Spring listener styles to determine which module is consuming an event. Common forms include:

| Declaration style | Meaning |
| --- | --- |
| `@EventListener` | Standard Spring application listener |
| `@TransactionalEventListener` | Listener bound to a transaction phase |
| `@ApplicationModuleListener` | Spring Modulith shortcut for event-based module integration |
| Bean implementing `ApplicationListener<E>` | Spring Framework interface-based listener |

The core architectural condition is that the listener resides in an application module and references an event type exposed by another module. A listener for an internal event within the same module does not create a dependency between two different modules.

Merely calling `ApplicationEventPublisher.publishEvent()` does not automatically create an event listener dependency. This dependency is inferred from the module declaring the listener and the event type the listener accepts. If there is no consumer in another module, there is no corresponding `EVENT_LISTENER` edge.

## 7. Comparing `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`

The listener annotations differ in timing and transaction semantics. Those differences do not change the dependency direction in the module graph: the consumer still depends on the event-publishing module.

| Listener | Execution timing | Characteristics |
| --- | --- | --- |
| `@EventListener` | Follows default event publication mechanism, typically synchronous | Easy to use for simple reactions; not automatically bound to transaction commit |
| `@TransactionalEventListener` | Defaults to `AFTER_COMMIT` when a matching transaction exists | Can choose `BEFORE_COMMIT`, `AFTER_ROLLBACK`, or `AFTER_COMPLETION` |
| `@ApplicationModuleListener` | Shortcut for inter-module event handling: asynchronous, after commit, separate transaction | Suited for reactions independent of the publisher's transaction |

`@ApplicationModuleListener` is provided to express common inter-module event integration. It combines transactional listener mechanics with asynchronous processing and a new transaction for the listener. When using this listener, design consumers to handle failures and the possibility of an event being redelivered for processing.

Because this annotation includes `@Async`, the application must enable Spring asynchronous processing, typically with `@EnableAsync` on a configuration or application class. If async processing is not enabled, do not assume a listener runs on a separate executor just because the method has `@ApplicationModuleListener`.

When using `@TransactionalEventListener` directly, the listener defaults to running in the `AFTER_COMMIT` phase; when no transaction is active, the listener is not invoked unless `fallbackExecution` is enabled. A plain `@EventListener` has no such transaction binding.

## 8. Declaring `allowedDependencies` for event listeners

Because the consuming module depends on the event contract, the allowlist must be declared on the consuming module. For example, `shipping` is only allowed to use the `events` Named Interface of `order`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.acme.shop.shipping;
```

Similarly, `notification` also needs to declare its own dependency:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.acme.shop.notification;
```

There is no need to declare `shipping` or `notification` in `order`'s allowlist just because those two modules listen to events. The dependency direction goes from the listener to the event owner.

If a consumer also uses `order`'s root package API, declare the dependency on the `order` module accordingly as well. `order :: events` only permits the `events` Named Interface; it does not open internal packages or the rest of the module's APIs.

## 9. Event listeners reduce coupling but do not remove dependencies

Compare the two integration approaches:

**Direct bean invocation:**

```text
order --inject/call--> shipping.ShippingService
```

The `order` module knows the concrete component of `shipping`. When adding another consumer, `order`'s orchestration code may have to change.

**Event publication:**

```text
shipping ------ EVENT_LISTENER ------> order :: events
notification -- EVENT_LISTENER ------> order :: events
```

The `order` module only publishes `OrderPlaced`. New consumers can register without modifying `PlaceOrderService`. However, each consumer still depends on the event contract and must be updated when that contract changes.

Therefore, events reduce direct control coupling and support adding consumers independently. They do not make modules completely independent. Event types are still APIs and must be designed stably and managed for compatibility.

## 10. Event dependencies do not equate to a message broker

Application events are published within the Spring ApplicationContext by default. Modules can exchange events in-process without needing Kafka, RabbitMQ, or an external broker.

`EVENT_LISTENER` in the module model describes a relationship between application modules within the same application. It does not by itself imply that events are sent over the network or that consuming modules run in separate processes.

If events need to be sent to external systems, that is a separate topic: event externalization. In that case, the application needs to configure broker integration or an appropriate outbox mechanism, select events to externalize, and define routing. Do not infer inter-process communication capability solely from an `EVENT_LISTENER` edge.

## 11. Tracking event publications and handling failures

For transactional listeners, Spring Modulith provides the Event Publication Registry to record publications per listener. The registry records an entry within the event-publishing transaction; when the listener completes successfully, the entry is marked complete. If the listener fails, incomplete publications can be inspected for recovery or resubmission according to configuration.

This is useful when the `order` module has committed an order but `shipping` encounters an error while creating the shipment. The registry enables observing incomplete publications and supports retry workflows. However, retries can cause a listener to receive the same event multiple times. Consumers should be idempotent so they do not create duplicate shipments or send duplicate notifications.

The registry is a mechanism for tracking and recovering event publications; it does not alter the dependency direction in the module graph. `shipping` still depends on `order`'s event contract.

## 12. Verifying dependencies from event listeners

You can use `ApplicationModules.verify()` to check module rules, including dependency allowlists, internal package access, and dependency cycles:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesEventListenerDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If `shipping` listens to events in `order.events`, that package must be exposed via a Named Interface or the event must reside in the default API package. If `shipping` declares `allowedDependencies`, the `order :: events` dependency must be in the list.

When generating module documentation or inspecting module arrangements via Actuator, the dependency from the listener module to the event owner may appear with type `EVENT_LISTENER`. Component dependencies may appear under type `USES_COMPONENT`, helping distinguish the two integration styles.

An architecture test can confirm that the dependency graph does not violate allowlists, but you should still have behavioral tests for each listener: the event is published at the right time, the listener performs the right reaction, and errors are handled according to business requirements.

## 13. Common mistakes

| Practice | Problem | Resolution |
| --- | --- | --- |
| Event-publishing module declares dependencies on all consumers | Reverses dependency direction | Declare dependencies on listener modules pointing to the event owner |
| Consumer imports an event from an `internal` package | Consumer depends on an implementation package | Move the event to an API package or Named Interface |
| Assuming event listeners create no dependencies | Consumer still depends on the event type and its semantics | Manage `EVENT_LISTENER` edges as architectural dependencies |
| Assuming `@EventListener` always runs after commit | Standard listeners have no automatic transaction phase | Use `@TransactionalEventListener` or `@ApplicationModuleListener` when those semantics are needed |
| Assuming `EVENT_LISTENER` implies Kafka/RabbitMQ | It is a module relationship inside the application context | Configure event externalization separately if a broker is needed |
| Assuming publishing an event guarantees exactly-once consumer processing | Listeners can fail and be redelivered | Design idempotent consumers, monitor publications, and handle retries |
| Adding an event type to the API without updating the allowlist | Actual dependency goes beyond declared contracts | Permit the exact module or Named Interface in `allowedDependencies` |

## 14. Summary

Dependencies from application event listeners point from the consuming module to the module publishing the event. Spring Modulith represents that relationship with `DependencyType.EVENT_LISTENER`. The event-publishing module does not need to know consumers; consumers need to know the event contract, so a clear architectural dependency still exists.

Let the publishing module own the event, expose types through the root package or a Named Interface, and let each consumer register listeners inside its own module. Use `allowedDependencies` on the consumer side to restrict permitted contracts. Choose `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` according to the desired transaction semantics; do not confuse internal application events with a message broker. Finally, use `ApplicationModules.verify()` to check boundaries and the dependency graph, and test listener behavior and resilience.

## References

- [Spring Modulith API — `DependencyType.EVENT_LISTENER`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
- [Spring Modulith API — `ApplicationModuleListener`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Fundamentals and Application Module Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
