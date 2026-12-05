# Application Events Published by a Module

An application module often needs to notify other parts of the application when a business event has occurred. For example, after the `order` module successfully creates an order, the `shipping` module needs to prepare delivery and the `notification` module needs to send a confirmation email. If `order` calls each module directly, it has to know many implementation details and easily becomes coupled to the recipients.

Spring Modulith supports module communication through Spring application events. The publishing module announces a business fact; interested modules register listeners to react. The publisher does not need to know how many recipients exist. When designed properly, events become part of the module's public API and are governed just like other package contracts.

## 1. An application event is a notification of a business fact

An application event is an object describing something that has happened in the application. In Spring, a module can publish that object using `ApplicationEventPublisher`.

For example:

- `OrderPlaced`: an order has been created.
- `PaymentReceived`: the system has received a payment.
- `StockReserved`: inventory quantity has been reserved for an order.

Event names typically use the past tense because they describe an event that has already occurred. The event content should represent a stable fact, such as the order ID, total amount, and order creation timestamp.

An event differs from a command. `PlaceOrder` is a request to create an order; `OrderPlaced` is a notification that the order has been created. Event consumers must not interpret that notification as an optional request they can execute or reject at will. If the business action has not occurred, the module owning the business logic should not publish an event asserting that it has.

A good event typically has the following characteristics:

- **Immutable:** data does not change after being published. A Java `record` is a suitable choice for simple payloads.
- **Business-meaningful:** names and fields describe what happened, without exposing table structures or ORM details.
- **Sufficient information for consumers:** listeners can understand and process the event without having to directly access the publishing module's internal repositories.
- **Stable as a contract:** changing an event's name, data types, or semantics can affect every module consuming it.

Avoid sending an entire JPA entity or managed aggregate as the payload. Such objects can contain proxies, lazy relationships, or mutable state. A small event carrying only the necessary values keeps the contract clear and less coupled to the persistence model.

## 2. The publishing module owns the event contract

Suppose the application has the root package `com.acme.shop` and the `order` module is responsible for creating orders. This module exposes events in a dedicated package:

```text
com.acme.shop
├── order
│   ├── OrderManagement.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal
│       └── PlaceOrderService.java
└── shipping
    └── ShippingOnOrderPlaced.java
```

Define the event payload:

```java
package com.acme.shop.order.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        BigDecimal total,
        Instant occurredAt
) {}
```

`OrderPlaced` is placed in the `order.events` package. Because sub-packages of an application module are internal by default, the `order` module needs to explicitly expose this package if it wants other modules to use the event.

In `package-info.java`, declare a Named Interface:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

After this declaration, `order.events` becomes a public interface named `events` of the `order` module. Other modules can depend on the published event contract without accessing implementation packages such as `order.internal`.

The publishing module is responsible for the semantics and compatibility of the event. If `OrderPlaced` is changed to a different structure, listeners consuming this contract must be considered. Do not change the payload merely because of an internal change in how orders are persisted.

## 3. Publishing events within a business flow

The publishing module uses `ApplicationEventPublisher` to publish events. In the example below, the order creation service persists the order and then publishes `OrderPlaced` within the same transaction:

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
    OrderId place(PlaceOrder command) {
        Order order = Order.create(command);
        orders.save(order);

        events.publishEvent(new OrderPlaced(
                order.id().value(),
                order.total(),
                Instant.now()
        ));

        return order.id();
    }
}
```

The code snippet illustrates the sequence of responsibilities: the `order` module creates and saves the order, then announces the `OrderPlaced` event. Types like `Order`, `OrderRepository`, `PlaceOrder`, and `OrderId` are illustrative internal components of the module; external listeners only need the `OrderPlaced` contract.

`publishEvent()` sends the event into the Spring application context. This call by itself does not mean the event has been written to a message broker or transferred to another process. How listeners receive and process the event depends on the type of listener declared.

When an event is published inside a transaction as in the example, an appropriate processing timing must be chosen. A regular listener with `@EventListener` is invoked synchronously under Spring's default mechanism, on the event-publishing thread. If you want to process only after the business transaction commits, you can use `@TransactionalEventListener` or Spring Modulith's integrated annotation.

## 4. Other modules consuming the event

The `shipping` module can register a listener to receive `OrderPlaced`. With Spring Modulith, `@ApplicationModuleListener` is the standard way to declare a listener for communication between application modules:

```java
package com.acme.shop.shipping;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingOnOrderPlaced {

    private final ShippingService shipping;

    ShippingOnOrderPlaced(ShippingService shipping) {
        this.shipping = shipping;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        shipping.prepareShipment(event.orderId());
    }
}
```

The listener only knows the event contract and `shipping`'s internal service. It does not need to import `OrderRepository`, call `OrderManagement`, or know how `order` persists data.

`@ApplicationModuleListener` combines Spring's post-commit event handling with asynchronous processing and a dedicated transaction for the listener. As a result, shipment preparation can run after the order creation transaction has committed, in an independent transaction. For asynchronous processing with `@Async`, the application must enable Spring's async support, such as with `@EnableAsync` in an appropriate configuration.

If you do not want asynchronous processing, you can use `@TransactionalEventListener`:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    shipping.prepareShipment(event.orderId());
}
```

With the default configuration, `@TransactionalEventListener` only runs when an appropriate transaction is present and defaults to handling in the `AFTER_COMMIT` phase. If an event is published outside a transaction, the listener will not be invoked unless `fallbackExecution` is enabled. A regular listener using `@EventListener` has no such commit-waiting rule.

## 5. Declaring dependencies on a Named Interface

Events are a public contract of `order`, so `shipping`'s dependency should be restricted to that exact Named Interface. This can be declared on the `shipping` module's package:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.acme.shop.shipping;
```

This declaration states that `shipping` is allowed to depend on the `events` interface of the `order` module. It does not grant access to `order.internal` or any other package of `order`.

When running architectural verification:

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

Spring Modulith can detect `shipping` accessing an unexposed package or violating `allowedDependencies`. Thus, event usage still respects module boundaries instead of becoming a backdoor to access internal implementations.

## 6. Event publishing and handling timing tied to transactions

When publishing an event from a `@Transactional` method, distinguish three moments:

1. **Inside the transaction:** business logic is being processed; data is not yet guaranteed to commit.
2. **After commit:** business data has committed successfully; listeners can begin work that depends on that data.
3. **After rollback:** the transaction failed; an event describing a fact that occurred should not be processed as if the business operation succeeded.

Spring provides `@TransactionalEventListener` to bind listeners to transaction phases:

| Phase | When the listener runs |
| --- | --- |
| `BEFORE_COMMIT` | Before the transaction commits |
| `AFTER_COMMIT` | After the transaction commits successfully; this is the default |
| `AFTER_ROLLBACK` | After the transaction rolls back |
| `AFTER_COMPLETION` | After the transaction completes, whether commit or rollback |

For a notification like `OrderPlaced`, `AFTER_COMMIT` is usually appropriate because the order must be saved successfully before another module prepares delivery. If a listener runs before commit, it might perform side effects while the order creation transaction ultimately rolls back.

One point to understand clearly: `AFTER_COMMIT` only determines when the listener is invoked. It does not automatically turn an event into a durable message in a broker and does not guarantee that an asynchronous listener will always finish if the process terminates abruptly.

## 7. Event Publication Registry and resilience

For transactional listeners, Spring Modulith provides the Event Publication Registry to track event delivery to each listener. When configured with a suitable persistent storage mechanism, the registry records publications within the event-publishing transaction. Each publication is marked complete when the listener processes it successfully.

This addresses a practical scenario: the order creation transaction has committed, but the listener has not finished processing due to an error or process interruption. Incomplete publications can be observed and re-dispatched for processing via Spring Modulith's recovery mechanism. Operations teams can inspect publication status to investigate which listener is failing.

You can visualize the publication lifecycle as follows:

```text
Inside the order creation transaction, the event is published
          |
          v
Registry records the publication for the listener
          |
          v
Business transaction commits
          |
          v
Listener receives and processes the event
          |
      +---+---+
      |       |
   Success  Failure/interruption
      |       |
      v       v
  Completed  Incomplete publication remains
                  |
                  v
             Recoverable

If the business transaction rolls back, the event and the publication recorded
within the transaction also roll back; after-commit listeners are not invoked.
```

The registry helps track and recover publications for transactional listeners. It does not replace the application's error-handling design, nor does it guarantee that every external side effect is executed exactly once. If a listener calls an external service and then fails before the publication is marked complete, a retry may repeat that side effect. Therefore, listeners should be designed to be idempotent whenever possible: receiving the same event multiple times still does not produce incorrect or duplicate business outcomes.

Persistence and recovery capabilities depend on the persistence implementation the application configures, such as the corresponding JDBC or JPA integration. Merely calling `ApplicationEventPublisher.publishEvent()` does not mean a durable registry is enabled.

## 8. When to use events instead of direct API calls?

Not every call between modules should be turned into an event. Choose the communication approach based on business semantics and the desired degree of coupling.

| Need | Appropriate communication approach |
| --- | --- |
| A module invokes a business operation and needs an immediate result | Call that module's public API |
| A fact has occurred and multiple modules may care | Publish an application event |
| The caller needs to know whether the operation succeeded before continuing | Make a synchronous API call or use a workflow with explicit feedback |
| Secondary work can run after the primary business transaction commits | Use an appropriate transactional event listener |

Events are especially useful when the publishing module does not need to know the list of recipients. Today `OrderPlaced` might only be handled by `shipping`; later `notification` or `analytics` can register additional listeners without modifying the order creation flow in `order`.

In return, communicating via events typically causes outcomes in other modules to appear later. This is eventual consistency: after an order commits, shipment preparation or sending a notification might not be finished yet at the exact moment the order creation API returns. User interfaces and business processes must reflect this properly.

Do not use events to disguise a synchronous call that requires an immediate result. If `order` must know immediately whether inventory has enough stock before confirming an order, it needs an appropriate synchronous query or check contract. Publishing `OrderPlaced` and waiting for another listener to reply makes control flow hard to follow and contradicts the meaning of event notification.

## 9. Common design mistakes

| Practice | Problem | Resolution |
| --- | --- | --- |
| Placing an event in an `internal` package and importing it from another module | The consumer is accessing internal implementation | Expose the event via the root package or an intentional Named Interface |
| Publishing an event before the business operation succeeds | Consumers may react to a fact that has not been committed | Publish within the transaction and use a listener at the appropriate phase |
| Using an event like a command | Consumers cannot tell whether they are being notified or instructed to perform a task | Use past tense for facts that occurred; use APIs/commands for requests |
| Sending entities or ORM objects as payloads | The contract depends on storage structure and mutable state | Create small, immutable, business-meaningful event payloads |
| Assuming `publishEvent()` automatically sends to Kafka or RabbitMQ | Spring application events operate within the application context by default | Configure externalization/message broker integration separately when cross-process communication is needed |
| Assuming asynchronous listeners always complete exactly once | Failures and recovery can lead to reprocessing | Monitor publications, handle errors, and design idempotent listeners |
| Exposing too many event packages | The public API becomes wide and hard to maintain | Only expose events that are genuinely cross-module integration contracts |

## 10. Workflow for designing events between modules

When adding a new event, you can follow this sequence:

1. Identify the business fact that occurred and the module that owns that fact.
2. Name the event in the past tense, choosing stable and immutable data fields.
3. Place the event in the publishing module's API package or a dedicated Named Interface such as `events`.
4. Publish the event from the business flow at the moment appropriate for the transaction.
5. Register listeners in consuming modules and declare dependencies on the exact Named Interface.
6. Choose synchronous, after-commit, or asynchronous handling based on business requirements; define error handling and recovery strategies.
7. Verify the architecture with `ApplicationModules.verify()` and test event publishing/consumption behavior.

A well-designed event creates a clear contract between modules. The publishing module exposes the business facts it owns; consuming modules decide how to react within their own scope of responsibility. Spring Modulith helps model that contract using packages, Named Interfaces, listeners, and the Event Publication Registry, while providing tools to verify and operate internal communication.

## References

- [Spring Modulith Reference — Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Framework Reference — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
