# Static Dependencies Differ from Runtime Choreography

This lesson belongs to the **Model and events** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith models application modules in a Spring Boot application to clarify business boundaries, public APIs, and dependency relationships across packages. When one module publishes an application event and another module listens for that event, two perspectives must be distinguished: **static dependencies in source code** and **choreography flow at runtime**.

These two perspectives can point in opposite directions. The event-publishing module does not need to know the receiving module's listener classes, yet the listener still needs to reference the event type to process the data. Thus, events reduce direct coupling between producer and consumer rather than meaning the two modules have no dependency relationship at all.

## 1. Two Graphs Answer Two Different Questions

Suppose the order module emits the `OrderConfirmed` event; the shipping and payment modules register listeners to process that event.

~~~text
Module order
  └── publishes OrderConfirmed

Module shipping
  └── listens to OrderConfirmed

Module payment
  └── listens to OrderConfirmed
~~~

From a source-code perspective, shipping and payment need to know the `OrderConfirmed` type owned by order. Order does not import the listeners:

~~~text
STATIC DEPENDENCY (compile-time)

shipping ───────> order
payment  ───────> order


RUNTIME EVENT FLOW

order ──────────> shipping
      └─────────> payment
~~~

The two graphs answer two different questions:

- **Static dependency:** which module needs to reference types or contracts owned by which module in order to compile?
- **Runtime choreography:** when an event is published, which modules receive and react to that event?

Do not read arrows in the static graph as if they were runtime method call order. With events, the source-code reference direction can be the reverse of the message flow when the application runs.

## 2. Static Dependencies Form from the Event Contract

The order module owns the domain event:

~~~java
package com.acme.shop.order;

import java.time.Instant;

public record OrderConfirmed(
        String orderId,
        Instant confirmedAt
) {
}
~~~

When order confirms an order, it publishes the event using Spring's `ApplicationEventPublisher`:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderConfirmed;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Component;

import java.time.Instant;

@Component
class OrderConfirmationService {

    private final ApplicationEventPublisher events;

    OrderConfirmationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    void confirm(String orderId) {
        // Enforce order confirmation rules.
        events.publishEvent(new OrderConfirmed(orderId, Instant.now()));
    }
}
~~~

The order module references an event type owned by itself and Spring's event-publishing API. It does not need to import `ShippingOrderConfirmedListener` or `PaymentOrderConfirmedListener`.

Therefore, in the producer's source code there is no direct dependency on the event-receiving modules. The producer simply announces a meaningful business occurrence.

## 3. Listeners Create Static Dependencies Toward the Event-Owning Module

The shipping module must reference the `OrderConfirmed` type to declare its listener:

~~~java
package com.acme.shop.shipping.internal;

import com.acme.shop.order.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingOrderConfirmedListener {

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // Create a shipping request from confirmed order details.
    }
}
~~~

Because the listener imports and accepts `OrderConfirmed`, shipping's source code references a type owned by order. At the application module level, this is a static dependency:

~~~text
shipping ───────> order
        OrderConfirmed
~~~

The payment module with a similar listener likewise creates a static dependency payment → order.

This has architectural significance: the event contract is part of the API exposed by the producer. Consumers depend on that event schema/type, even though the producer does not know which consumers are listening.

## 4. Runtime Choreography Flows from Publisher to Listeners

When order publishes `OrderConfirmed`, the Spring application event infrastructure dispatches the event to matching listeners. From a business perspective, the coordination flow is:

~~~text
Order is confirmed
        |
        v
publish OrderConfirmed
        |
        +--------------------+
        |                    |
        v                    v
Shipping listener      Payment listener
        |                    |
        v                    v
Create shipping request  Initialize payment processing
~~~

This is runtime choreography: the producer emits a notification about what happened, and consumers decide their subsequent actions on their own.

Order does not need to call services in shipping or payment directly. When adding a new consumer, the producer typically does not need source-code changes just to become aware of that listener.

However, the event flow also depends on how listeners are configured: synchronous or asynchronous listeners, transactional event listeners, or other processing mechanisms. Distinguish the business direction of the event from execution details and listener invocation timing.

## 5. Spring Modulith Classifies Event Listener Dependencies

Spring Modulith does not treat every dependency merely as a regular component invocation. The module model can classify a listener's relationship to another module's event using `DependencyType.EVENT_LISTENER`.

For example:

- Shipping listens to `OrderConfirmed` published by order: static dependency shipping → order, recognized as an event listener dependency.
- Payment listens to `OrderConfirmed`: static dependency payment → order, also an event listener dependency.
- Order directly calls a bean in inventory: regular dependency from order → inventory, typically classified as `DEFAULT` or the type matching the used component.

Classification helps the model express the nature of each dependency. It does not flip the static reference direction into the runtime direction, nor does it eliminate the dependency on the event contract.

## 6. Events Reduce Direct Coupling, Not the Contract

Compare the two coordination styles.

Direct call:

~~~java
class OrderConfirmationService {

    private final ShippingService shipping;

    OrderConfirmationService(ShippingService shipping) {
        this.shipping = shipping;
    }

    void confirm(String orderId) {
        // Confirm order.
        shipping.prepareShipment(orderId);
    }
}
~~~

The producer must know shipping's service type. Order's source code depends on shipping; the runtime flow also calls shipping directly.

Publishing an event:

~~~java
class OrderConfirmationService {

    private final ApplicationEventPublisher events;

    OrderConfirmationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    void confirm(String orderId) {
        // Confirm order.
        events.publishEvent(new OrderConfirmed(orderId, Instant.now()));
    }
}
~~~

The producer does not know specific listeners. Consumers depend on order's event contract and handle processing independently when receiving the event.

Events eliminate direct dependencies from producer to consumers, yet consumers still depend on the event type and the meaning of the data inside the event. If the producer changes the package name, class name, or event schema, consumers may need updates.

## 7. Exposing Event Contracts via Module APIs

Events referenced by consumers should belong to the producer module's exposed API surface. If events reside in a subpackage, that package can be exposed using a named interface.

For example:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
~~~

Event contract:

~~~java
package com.acme.shop.order.events;

import java.time.Instant;

public record OrderConfirmed(
        String orderId,
        Instant confirmedAt
) {
}
~~~

Shipping's listener imports the event from the named interface:

~~~java
package com.acme.shop.shipping.internal;

import com.acme.shop.order.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingOrderConfirmedListener {

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // Handle shipping.
    }
}
~~~

The shipping module can declare allowed dependencies:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::events"
)
package com.acme.shop.shipping;
~~~

Thus, the order module exposes the group of event contracts via `events`; shipping only needs to depend on this named interface. Other internal packages of order remain hidden.

Named interfaces govern the API surface; they do not turn events into dependency-free communication. Listeners still have a static dependency on the module owning the event.

## 8. @ApplicationModuleListener and How Listeners Execute

Spring Modulith provides `@ApplicationModuleListener` to declare listeners at application module boundaries. This annotation is a composed annotation combining Spring's event-handling mechanism with semantics suited for module listeners.

For example:

~~~java
@Component
class ShippingOrderConfirmedListener {

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        // Handle shipping business logic.
    }
}
~~~

In a typical Spring Modulith setup, `@ApplicationModuleListener` is designed for module-level event processing, including asynchronous execution and a dedicated transaction for the listener. Inspect your application's transaction, executor, and event publication configuration to understand exact runtime behavior.

When using `@EventListener` or `@TransactionalEventListener` directly, synchronicity, transaction phase, and error-handling semantics may differ. Do not infer that a listener is asynchronous merely because a method carries any event listener annotation.

## 9. Events Are Not Request-Response Calls

Events typically describe something that has happened, such as `OrderConfirmed`, `StockReserved`, or `PaymentCaptured`. Consumers receive the notification and decide their reactions independently.

If order needs an immediate answer to decide whether an order can be confirmed, a one-way event may not fit. A synchronous API or port may be more appropriate:

| Need | Typically Appropriate Coordination |
|---|---|
| Immediate result needed to proceed with or reject a use case. | Call a synchronous API/port. |
| Announce a business event that has happened. | Publish an application event. |
| Multiple independent modules need to react to the same event. | Event with multiple listeners. |
| Processing status and post-commit retry capability needed. | Consider Event Publication Registry and appropriate retry policies. |
| Need to query current data owned by another module. | Use a query API/port with an explicit contract. |

Do not use events merely to replace every method call. Events change the semantics from "ask the other side to do work" to "announce an occurrence so the other side can react on its own."

## 10. Transactions and Event Flow Reliability

When an event is published inside a business transaction, the team needs to decide when listeners should execute and what happens if a listener fails.

Important questions:

- Must the listener run after the producer's transaction commits?
- If the application stops between commit and listener execution, does the event need to be recorded for reprocessing?
- Can the listener be invoked more than once, and is the operation idempotent?
- Does one listener's failure affect other listeners?
- Are retries, dead-letter handling, or processing status observability needed?

The Spring Modulith Event Publication Registry can record publications to listeners within the same transaction to support tracking and reprocessing incomplete publications when configured appropriately. The registry and retry policies address runtime reliability; they do not remove the static dependency on the event contract.

Design consumers to tolerate repeated processing if recovery or retry mechanisms may re-invoke a listener. For external side effects such as sending emails or calling payment providers, implement idempotency keys or equivalent safeguards.

## 11. Verifying the Dependency Model and Events

You can build the module model and verify boundaries:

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

Verification checks dependencies between modules, including whether consumers access event contracts through exposed APIs or internal packages.

To inspect classified relationships, you can iterate direct dependencies:

~~~java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule shipping = modules.getModuleByName("shipping")
        .orElseThrow();

shipping.getDirectDependencies(modules).forEach(dependency ->
        System.out.printf(
                "%s -> %s [%s]%n",
                dependency.getSourceType().getName(),
                dependency.getTargetType().getName(),
                dependency.getDependencyType()
        )
);
~~~

When there is a listener for an event from order, the dependency model can display type `EVENT_LISTENER`. This helps the team distinguish event contract dependencies from regular component-usage dependencies.

Verification does not prove that the runtime event flow succeeds. Listeners, transactions, the publication registry, and error handling must still be tested separately according to system requirements.

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Using events means there are no dependencies between modules. | Listeners still reference the producer's event contract. |
| The static dependency arrow is the direction events travel at runtime. | The static graph and runtime choreography can point in opposite directions. |
| The producer knows every listener. | The producer only publishes events; consumers register their own listeners. |
| Named interfaces automatically eliminate cycles. | Named interfaces constrain APIs; redesign dependencies if cycles remain. |
| Every event listener runs asynchronously. | Semantics depend on annotations and configuration; `@ApplicationModuleListener` has its own semantics. |
| Events guarantee listeners always succeed exactly once. | Appropriate reliability, retry, and idempotency configuration is required. |
| `verify()` checks runtime delivery. | `verify()` checks the static architectural model and does not replace runtime integration tests. |

## 13. Process for Designing Cross-Module Events

1. **Identify the domain event.** Choose an event describing what happened rather than disguising a method call as an event.
2. **Choose the module owning the event.** The publishing module is responsible for the meaning and schema of the contract.
3. **Place the event in the public API.** Use the root package or an appropriate named interface.
4. **Design a stable payload.** Include only data consumers need; avoid putting entities or internal objects in events.
5. **Register listeners in consumers.** Consumers reference the event contract and execute their own behavior.
6. **Check static dependencies.** Confirm consumer → event owner is intentional and allowed.
7. **Check runtime choreography.** Verify the producer publishes and listeners receive and process properly.
8. **Define transaction/retry behavior.** Choose appropriate semantics and ensure consumers handle failures or repeats if needed.
9. **Automate checks.** Use `ApplicationModules.verify()` for module structure and integration tests for event flows.

## Takeaways

Static dependencies describe which module references types or contracts of which module. Runtime choreography describes how events are published and how listeners react. With application events, listeners typically have a static dependency on the module owning the event contract, while the runtime flow goes from producer to listener.

Events relieve the producer from knowing specific consumers, yet the event contract remains an API to manage. Expose events via an API package or named interface, verify dependencies with Spring Modulith, and test transactions, delivery, and runtime error handling.
