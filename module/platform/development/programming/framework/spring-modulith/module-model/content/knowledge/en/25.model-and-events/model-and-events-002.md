# One Module Publishes an Event and Another Module Listens

Application events allow one module to announce a domain occurrence for other modules to react to without the publishing module needing to know which specific listeners exist. In Spring Modulith, an event is also a contract between application modules: the receiving module needs access to the event type exposed by the publishing module, while the publishing module simply emits the event once its business operation reaches the corresponding state.

For example, the `orders` module publishes `OrderPlaced` after recording an order. The `inventory` module listens to the event to reserve stock. The static dependency is formed by `inventory` referencing the event type from `orders`, whereas the runtime event flow goes from `orders` to the listener in `inventory`. Distinguishing between these two directions is essential when reading the dependency graph.

## 1. Roles of Publisher and Listener

An event flow between two modules has three components:

| Component | Responsibility |
|---|---|
| Event contract | Public data type describing the business event that occurred |
| Publisher module | Publishes the event after performing its own business state change |
| Listener module | Registers to handle the event and executes the business logic within its responsibility |

The publisher does not directly invoke the listener's service. It publishes the event through `ApplicationEventPublisher`, a Spring abstraction. Spring finds matching listeners and delivers the event to the registered methods.

```text
Static dependency model:
inventory ───── depends on type OrderPlaced ─────> orders

Runtime event flow:
orders ───── publishes OrderPlaced ─────> inventory listener
```

The first arrow describes which module needs to know which module's contract. The second arrow describes where the event is emitted and where it is received at runtime. The `orders` module does not need to import `InventoryOnOrderPlaced` or know that `inventory` is listening.

## 2. Place the Event Contract in the Publisher's Public API

Events used by other modules must reside in the exposed API of the publishing module. You can place the event in the module's root package or create a dedicated named interface for events.

For an e-commerce application, the package structure might look like:

```text
com.acme.shop
├── orders
│   ├── package-info.java
│   ├── OrderManagement.java
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal
│       └── OrderRepository.java
└── inventory
    ├── package-info.java
    └── InventoryOnOrderPlaced.java
```

Mark the event package as a named interface of the `orders` module:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Then define the event contract as an immutable type:

```java
// OrderPlaced.java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        Instant occurredAt,
        List<PlacedOrderLine> lines) {
    public OrderPlaced {
        lines = List.copyOf(lines);
    }
}
```

```java
// PlacedOrderLine.java
package com.acme.shop.orders.events;

import java.util.UUID;

public record PlacedOrderLine(
        UUID productId,
        int quantity) {
}
```

`OrderPlaced` is a business event in the past tense: an order has been placed. The payload carries only the information the listener needs to fulfill its responsibility. `PlacedOrderLine` is also part of the event contract, so it resides in the same API package.

Avoid directly passing JPA entities or internal objects of the publishing module. The event contract should be stable, immutable, and clear enough that listeners do not have to access the publisher's repository or internal state. If the payload contains collections, use immutable collections or copy the input data when constructing the event to prevent mutation after publication.

## 3. Restrict the Listener Module to the Named Interface

The `inventory` module needs to use the event contract of `orders`. You can declare an allowlist on the root package of `inventory`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

`orders::events` allows the `inventory` module to depend on the `events` named interface of `orders`. The listener module does not need access to `orders.internal` or other implementation types.

Even without `allowedDependencies`, Spring Modulith still detects the dependency through the referenced event type. When you want to explicitly restrict which contracts a consuming module is allowed to use, declaring a named interface and an allowlist makes architectural intent easier to read and verify.

## 4. Publisher Emits Events Using ApplicationEventPublisher

The publisher executes its business logic and then emits the event. The following example creates an order within a transaction and publishes `OrderPlaced` after persisting the data:

```java
package com.acme.shop.orders;

import java.time.Instant;
import java.util.List;
import java.util.UUID;

import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.orders.events.PlacedOrderLine;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderManagement(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    UUID place(PlaceOrderCommand command) {
        Order order = Order.create(command);
        orders.save(order);

        List<PlacedOrderLine> lines = order.getLines().stream()
                .map(line -> new PlacedOrderLine(
                        line.getProductId(), line.getQuantity()))
                .toList();

        events.publishEvent(new OrderPlaced(
                order.getId(), Instant.now(), lines));

        return order.getId();
    }
}
```

`ApplicationEventPublisher.publishEvent(...)` sends the event into the Spring application event infrastructure. The publisher knows only the event type and the event-publishing abstraction; it does not reference listeners or services in `inventory`.

In the example, `@Transactional` wraps both saving the order and publishing the event in a transaction. This matters when listeners use the transactional event listener mechanism: listeners are triggered only after the publisher's transaction commits successfully. If the transaction rolls back, listeners do not process that event by default.

## 5. Listener Processes Events with @ApplicationModuleListener

In the `inventory` module, create a component that listens for the event:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderPlaced {

    private final InventoryManagement inventory;

    InventoryOnOrderPlaced(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        event.lines().forEach(line ->
                inventory.reserve(
                        line.productId(),
                        line.quantity(),
                        event.orderId()));
    }
}
```

`@ApplicationModuleListener` is Spring Modulith's convenience annotation for cross-module listeners. This annotation combines asynchronous processing with a transactional event listener and a dedicated transaction for listener execution. In essence, it combines behaviors corresponding to `@Async`, `@Transactional(propagation = REQUIRES_NEW)`, and `@TransactionalEventListener`.

With the default configuration:

- The listener is invoked after the publisher's transaction commits.
- Listener execution runs asynchronously via Spring's task executor mechanism.
- The listener runs in a separate transaction with `REQUIRES_NEW` propagation.
- If the publisher's transaction rolls back, the transactional listener is not called.

This allows the publisher to complete its business transaction without waiting for all listener work to finish. In exchange, an error occurring inside the listener cannot roll back the publisher's already-committed transaction.

## 6. Distinguishing @EventListener and @ApplicationModuleListener

Spring provides `@EventListener` and `@TransactionalEventListener`; Spring Modulith adds `@ApplicationModuleListener` to express integration between application modules clearly.

| Annotation | Key Characteristics | When Appropriate |
|---|---|---|
| `@EventListener` | Handles events via standard listener mechanism; invoked synchronously by default when the event is published | Simple internal reactions without needing binding to transaction commit |
| `@TransactionalEventListener` | Binds execution timing to a transaction phase, `AFTER_COMMIT` by default | Need explicit control over whether the listener runs before or after commit |
| `@ApplicationModuleListener` | Asynchronous, transactional listener using a separate transaction and tailored for module integration | Receiving module processing an event published by another module |

Do not choose an annotation merely because its name is shorter. Determine whether the listener needs to run synchronously or asynchronously, whether it needs a transaction, and whether it must execute only after the publisher commits.

## 7. Event Publication Registry Tracks Processing

When using transactional event listeners, Spring Modulith can track publications via the Event Publication Registry. The registry records event publications to be delivered to each transactional listener, then updates their status once the listener processes them successfully.

High-level lifecycle:

```text
Publisher transaction begins
        │
        ▼
Write business data + publish event
        │
        ▼
Record event publication for listener
        │
        ▼
Publisher transaction commits
        │
        ▼
Listener is triggered
        │
        ├── Processing succeeds ──> Publication is marked completed
        │
        └── Processing fails ────> Publication remains incomplete
```

The publication registry helps identify which listeners have finished processing and which listeners still have incomplete publications. When configured with an appropriate durable storage implementation (such as JDBC, JPA, or MongoDB), publication records can survive application restarts. This provides the foundation for observing and resubmitting incomplete publications through mechanisms offered by Spring Modulith.

The registry does not turn a listener into strictly exactly-once processing. A listener may be executed again during recovery or when a publication is resubmitted. Therefore, handlers should be designed to be idempotent: repeatedly processing the same `orderId` must not produce incorrect results or reserve stock twice.

## 8. Handling Errors and Designing Idempotent Listeners

Suppose a listener reserves stock for an order. If processing succeeds but the application stops before the publication is marked completed, the publication may be treated as incomplete and reprocessed. Or a resubmission may invoke the handler again after an infrastructure issue is resolved.

One design approach is to use `orderId` as a business key to avoid duplicate reservations:

```java
@Service
class InventoryManagement {

    private final ReservationRepository reservations;

    @Transactional
    void reserve(UUID productId, int quantity, UUID orderId) {
        if (reservations.existsByOrderIdAndProductId(orderId, productId)) {
            return;
        }

        reservations.save(Reservation.create(orderId, productId, quantity));
        // Update inventory levels within the same transaction.
    }
}
```

This example illustrates the idea; repositories and deduplication mechanisms must be implemented appropriately for the actual database. If multiple workers process concurrently, use a unique constraint or an atomic write operation rather than relying solely on a pre-insert existence check.

When a listener fails, inspect the exception and the incomplete publications. Depending on the persistence implementation and operational setup, teams can use Spring Modulith's APIs or Actuator support to inspect and resubmit incomplete publications. Do not delete failed publications manually before understanding the root cause and defining a recovery policy.

## 9. Choosing Event Data and Contract Boundaries

Events are public contracts and should be designed carefully:

- **Use names representing occurrences that already happened:** `OrderPlaced`, `PaymentCaptured`, `CustomerRegistered`.
- **Include only necessary data:** listeners receive enough information to carry out their responsibilities without accessing internal packages of the publisher.
- **Prefer immutable types:** Java records suit data-oriented payloads well.
- **Avoid passing entities or repositories:** listeners should not hold onto the internal persistence lifecycle of the publishing module.
- **Keep the contract stable:** changing field names, data types, or event semantics can impact all listeners.
- **Do not assume ordering across multiple asynchronous listeners:** if business logic depends on ordering, model that relationship explicitly or design an orchestration workflow.
- **Design for repeated processing:** listeners should tolerate receiving the same event again during recovery or retries.

If an event needs to be sent to a message broker or external system, that is a separate externalization step. Internal application events do not automatically become Kafka messages, RabbitMQ messages, or network integration events. Distinguish between events among modules in the same application and integration events published externally.

## 10. Verifying Dependencies and Event Flow

You can use `ApplicationModules` to verify module boundaries:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleEventContract() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If the `inventory` module references `OrderPlaced` from the `orders::events` named interface, that dependency is verified against API rules and `allowedDependencies`. The listener module does not need access to internal implementations of `orders`.

Beyond architecture checks, integration tests are needed to confirm that events are actually published and listeners handle them properly. You can use `@ApplicationModuleTest` to bootstrap the required module scope, then publish an event or invoke a use case that produces the event. With asynchronous and transactional listeners, tests must await the completion condition or use appropriate verification mechanisms; asserting immediately after calling the publisher can execute before the listener finishes.

For example, a business test might verify that after placing an order, the corresponding reservation appears. When writing tests, control test transactions carefully: if a test wraps the entire method in an uncommitted transaction, an `AFTER_COMMIT` listener will not run until that transaction completes.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| The publisher must call the listener's service | The publisher emits events through an abstraction; listeners register themselves to receive them |
| The dependency arrow must point in the same direction as the event | The listener module depends on the publisher's event contract; runtime events flow from publisher to listener |
| Event classes can live in internal packages | Events referenced by other modules must belong to the exposed API |
| `@ApplicationModuleListener` runs immediately inside the publisher transaction | By default the listener runs after commit and in a separate transaction |
| The listener still processes the event if the publisher rolls back | Transactional listeners do not run by default when the publisher transaction rolls back |
| A listener failure rolls back the publisher | The publisher already committed before the listener was triggered; listener errors belong to a separate transaction |
| Event Publication Registry guarantees exactly-once delivery | The registry tracks publications and completion status; handlers still need to be idempotent |
| `publishEvent()` automatically sends messages to a broker | These are internal Spring application events; externalization requires separate configuration |
| Tests can assert listener effects right after calling the publisher | Listeners are asynchronous and post-commit; tests must wait for outcomes and manage transactions properly |

## 12. Module Event Implementation Checklist

- [ ] Event contracts describe a business occurrence that has already taken place.
- [ ] Event types and related payload types reside in the exposed API of the publishing module.
- [ ] Consuming modules are permitted to depend only on the required named interface.
- [ ] Publishers emit events via `ApplicationEventPublisher` after completing the relevant business change.
- [ ] Publisher transactions are configured properly when listeners must process after commit.
- [ ] Listeners use `@ApplicationModuleListener` when asynchronous, transactional, publisher-independent processing is needed.
- [ ] Handlers have an idempotency strategy to tolerate repeated processing.
- [ ] The Event Publication Registry has suitable persistence if publications must be tracked across restarts.
- [ ] Observability and recovery mechanisms exist for incomplete publications.
- [ ] Architecture tests verify module dependencies and integration tests confirm actual event flows.
- [ ] No processing order is assumed across asynchronous listeners unless orchestration is explicitly designed.

Spring Modulith turns events into verifiable module contracts. Publishers announce business events via stable APIs, and listeners depend on those contracts to handle work belonging to their own modules. By combining transactional listeners, the Event Publication Registry, and idempotent handlers, a modular monolith can separate responsibilities across modules while maintaining control over the event lifecycle.

## References

- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
- [EventPublicationRegistry API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/core/EventPublicationRegistry.html)
- [Spring Framework – Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Modulith – Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
