# Application Events as a Communication Channel Between Modules

In a modular monolith, application modules run together within a single application yet still need to maintain clear boundaries. If the `orders` module directly calls a service in `inventory`, the order-creation module must know that another module cares about order completion. When billing, notifications, or analytics are added, the original service continues to accumulate dependencies and changes with every integration requirement.

Application events decouple those two responsibilities. The publishing module describes something that has happened in the domain; interested modules register their own listeners to react. The publisher does not need to know who is listening. Spring Modulith recommends event publication and consumption as the primary means of interaction between application modules when reducing coupling.

## Objectives

After this lesson, you will be able to:

- Explain how application events help reduce direct dependencies between modules.
- Design events that represent business occurrences that have taken place.
- Publish events with `ApplicationEventPublisher` and consume them with listeners.
- Expose event types via a named interface so other modules only depend on the necessary contract.
- Distinguish between synchronous listeners, `@TransactionalEventListener`, and `@ApplicationModuleListener`.
- Understand the impact of transaction commits, asynchronous processing, and listener failures.
- Use the Event Publication Registry to track and recover event publications when needed.
- Test published events with `@ApplicationModuleTest` and `PublishedEvents`.

## Why Do Modules Communicate via Events?

Suppose `orders` manages orders and `inventory` manages stock. A direct call typically looks like this:

```java
@Service
class OrderManagement {

    private final InventoryManagement inventory;

    OrderManagement(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    @Transactional
    void complete(Order order) {
        order.complete();
        inventory.updateStockFor(order);
    }
}
```

`OrderManagement` has to know about `InventoryManagement`. When it becomes necessary to send an email, award loyalty points, or update reports, this service may keep accumulating dependencies. That forces the publishing module to know about consuming modules and increases the scope of changes and testing.

With events, `orders` simply publishes `OrderCompleted`. `inventory`, `notifications`, or other modules can listen independently:

```mermaid
flowchart LR
    Orders[orders module] -->|OrderCompleted| Event[Application event]
    Event --> Inventory[inventory module]
    Event --> Notifications[notifications module]
    Event --> Analytics[analytics module]
```

The `orders` module does not call the listeners and does not need to know how many modules are consuming the event. When adding a new listener, the team can add it in the corresponding module without modifying the event-publishing business flow.

Events do not eliminate all dependencies. Consuming modules still need to reference the event type to compile. Therefore, the event type must be an intentional public contract, typically placed in a named interface of the publishing module.

## An Application Event Is a Domain Occurrence

An application event should describe something that has happened, usually named in the past tense:

- `OrderCompleted`: an order has been completed.
- `PaymentReceived`: a payment has been recorded.
- `CustomerRegistered`: a customer has registered.
- `StockReserved`: stock has been reserved.

An event typically carries the data needed for consuming modules to process it without directly accessing the internal state of the publishing module. For example:

```java
package com.acme.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderCompleted(
    UUID orderId,
    Instant completedAt
) {}
```

This is an immutable contract containing the order identifier and the completion timestamp. Consuming modules can use `orderId` to perform their business logic without receiving the entire `Order` JPA entity.

When designing events, keep the following in mind:

- Name them after what has occurred, not as a command requesting an action. `OrderCompleted` is an event; `CompleteOrder` is typically a command.
- Carry only the data required by consumers. Prefer IDs, immutable values, and minimal snapshots with business meaning.
- Avoid passing JPA entities, repositories, Spring beans, or internal object graphs in events.
- Treat events as a public contract. Changing field names, data types, or semantics can affect all listeners.
- If events are persisted or sent to external systems, consider compatibility when adding, modifying, or removing fields.

## Publishing Events with `ApplicationEventPublisher`

Spring Framework provides `ApplicationEventPublisher` for a component to publish events. The publishing module only needs to depend on this abstraction:

```java
package com.acme.orders;

import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.acme.orders.events.OrderCompleted;

@Service
class OrderManagement {

    private final ApplicationEventPublisher events;
    private final OrderRepository orders;

    OrderManagement(
            ApplicationEventPublisher events,
            OrderRepository orders) {
        this.events = events;
        this.orders = orders;
    }

    @Transactional
    void complete(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.complete();

        events.publishEvent(new OrderCompleted(
            order.getId(),
            Instant.now()
        ));
    }
}
```

`publishEvent(…)` notifies the application context of the event. `OrderManagement` does not directly call `InventoryManagement` or `NotificationManagement`.

Publish the event after the aggregate has performed a valid business state transition. An event should describe what has happened, so do not publish `OrderCompleted` before the order is actually completed.

In the example above, the event is published inside the transaction of `complete()`. How a listener handles the event determines whether the listener participates in the current transaction, runs after commit, or runs in a separate transaction.

## Exposing Events via a Named Interface

Other modules need to import the event type, so the package containing the event must be exposed. You can place the event in the `events` named interface of the `orders` module:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.orders.events;
```

Consuming modules declare a dependency on that exact named interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.acme.inventory;
```

Thus, `inventory` is allowed to reference the event types exposed by `orders::events`. The `orders.internal` package remains hidden. If a project does not declare `allowedDependencies`, the named interface is still part of the module's public API; declaring dependencies explicitly helps restrict the contracts a consumer is permitted to use.

The source-level dependency graph points from the consumers to the module owning the event type:

```mermaid
flowchart LR
    Inventory[inventory] -->|orders :: events| OrdersEvents[orders events API]
    Notifications[notifications] -->|orders :: events| OrdersEvents
    OrdersInternal[orders implementation] --> Publisher[ApplicationEventPublisher]
    OrdersInternal --> OrdersEvents
```

The key point is that the `orders` module does not need to import the listeners of `inventory` or `notifications`. Consuming modules depend on the event contract of `orders`, while the publishing module only emits the event.

## Consuming Events with Listeners

A Spring bean can listen for events using `@EventListener`:

```java
package com.acme.inventory;

import com.acme.orders.events.OrderCompleted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InventoryManagement {

    @EventListener
    void on(OrderCompleted event) {
        // Handle when the order is completed.
    }
}
```

Spring invokes the method when a matching event is published in the application context. By default, event publication and listener invocation occur synchronously. Therefore, a listener can execute on the thread calling `publishEvent(…)` and extend the processing time of the original use case.

If the listener updates inventory, call an internal service within the `inventory` module itself:

```java
import com.acme.orders.events.OrderCompleted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InventoryManagement {

    private final StockReservationService reservations;

    InventoryManagement(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @EventListener
    void on(OrderCompleted event) {
        reservations.updateForCompletedOrder(event.orderId());
    }
}
```

The listener acts as an adapter receiving the event; domain logic and inventory ownership remain inside the `inventory` module.

## How Do Synchronous and Asynchronous Processing Affect Transactions?

Merely using `ApplicationEventPublisher` does not mean events automatically run asynchronously. Spring processes listeners synchronously by default. You must explicitly choose the semantics suited to the use case.

### Synchronous Listeners with `@EventListener`

```java
@EventListener
void on(OrderCompleted event) {
    inventory.updateFor(event.orderId());
}
```

The listener runs during event publication. If the call is made inside a transaction and the listener participates in the current transaction, a listener failure can roll back the original business transaction. The advantage is a simple consistency model: operations in the same transaction can succeed or fail together. The disadvantage is that the transaction and execution time of the use case grow with every synchronous listener.

### Transactional Listeners with `@TransactionalEventListener`

```java
@Component
class InventoryManagement {

    @TransactionalEventListener
    void on(OrderCompleted event) {
        // Executed after the event-publishing transaction commits.
    }
}
```

`@TransactionalEventListener` binds the listener to the `AFTER_COMMIT` phase by default. The listener is invoked only when a matching transaction finishes committing. If there is no active transaction, the listener does not run by default; only enable `fallbackExecution` when you genuinely want to handle cases without a transaction.

A post-commit listener does not extend the original transaction. However, if the listener fails after commit, the original transaction has already completed and cannot roll back to undo the event-publishing operation. Without a mechanism to persist publications, an event can be lost if the listener has not finished running or the application stops abruptly.

### Module Listeners with `@ApplicationModuleListener`

Spring Modulith provides `@ApplicationModuleListener` as a shortcut for the recommended module integration style. This annotation is equivalent to an async, transactional event listener running in its own transaction with `REQUIRES_NEW` propagation:

```java
import com.acme.orders.events.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryManagement {

    private final StockReservationService reservations;

    InventoryManagement(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        reservations.updateForCompletedOrder(event.orderId());
    }
}
```

The listener is invoked after the event-publishing transaction completes, processes asynchronously, and runs in a separate transaction. This helps isolate secondary processing failures from the main transaction and reduces coupling between modules.

| Listener Type | Execution Timing | Transaction | Characteristics |
|---|---|---|---|
| `@EventListener` | When the event is published | Usually runs synchronously on the publishing thread; can participate in the current transaction | Simple, but listeners can prolong or fail the original use case |
| `@TransactionalEventListener` | After commit by default | Does not automatically create a new transaction | Decouples execution timing from the publishing transaction; requires attention to post-commit failures |
| `@ApplicationModuleListener` | After commit, asynchronously | Separate transaction with `REQUIRES_NEW` | Well suited for integration between application modules |

No single option automatically fits every scenario. If the listener's outcome must complete within the same business transaction, synchronous handling may make sense. If it is secondary work or can be processed after commit, `@ApplicationModuleListener` is usually a better fit.

## The Event Publication Registry Protects Event Delivery

When using transactional listeners such as `@TransactionalEventListener` or `@ApplicationModuleListener`, Spring Modulith can record publications in the Event Publication Registry. The registry creates a record for each listener that needs to receive the event within the same original business transaction.

```mermaid
sequenceDiagram
    participant O as orders
    participant DB as Database
    participant R as Event Publication Registry
    participant I as inventory listener

    O->>DB: Update order
    O->>R: Publish OrderCompleted
    R->>DB: Record publication for listener
    Note over O,DB: Same event-publishing transaction
    O->>DB: Commit
    I->>R: Start processing publication
    I->>DB: Update inventory in separate transaction
    I->>R: Mark as completed
```

If the event-publishing transaction rolls back, the publication record in that transaction also rolls back. If the transaction commits, the publication is persisted for the listener to process. When the listener completes successfully, the registry marks the publication as completed. If the listener fails, the record remains so the team can investigate and resubmit it according to operational policy.

The registry tracks each listener individually. An event with three consumers can have three separate publications, so a single failing listener does not force already completed listeners to run again.

### Choosing a Persistence Starter

To store the publication log durably, add the starter corresponding to your persistence technology:

| Technology | Starter |
|---|---|
| JPA | `spring-modulith-starter-jpa` |
| JDBC | `spring-modulith-starter-jdbc` |
| MongoDB | `spring-modulith-starter-mongodb` |
| Neo4j | `spring-modulith-starter-neo4j` |

For example, with JDBC:

```groovy
dependencies {
    implementation("org.springframework.modulith:spring-modulith-starter-jdbc")
}
```

These starters integrate the publication repository with the corresponding persistence transaction. With JDBC, Spring Modulith can initialize the publication table if schema initialization is enabled; if the project uses Flyway or Liquibase, manage the schema according to your existing migration workflow.

If you only use `ApplicationEventPublisher` and regular listeners without configuring a registry, do not assume events are persisted durably. In-memory events are not a message broker and do not automatically create a durable queue.

## Publication States and Reprocessing

Starting in Spring Modulith 2.0, publications have an explicit lifecycle:

| State | Meaning |
|---|---|
| `PUBLISHED` | The publication has been persisted and is awaiting processing |
| `PROCESSING` | The listener has picked up the publication and is executing |
| `COMPLETED` | The listener finished successfully |
| `FAILED` | The listener threw an error or the publication was marked stale as failed |
| `RESUBMITTED` | A failed publication has been queued for reprocessing |
| `ABANDONED` | Since 2.2, the publication was determined by policy not to be retried |

The `FailedEventPublications` and `ResubmissionOptions` APIs allow selecting failed publications to resubmit, limiting batch size, the number of in-flight publications, minimum age, or filters. Depending on configuration, the Staleness Monitor can mark publications stuck for too long as `FAILED` for the team to handle next.

Retries should not be treated as a guarantee that a listener runs strictly once. A listener may be invoked again after a failure or recovery. Therefore, consumers must be idempotent: processing the same event multiple times must not produce incorrect side effects, such as deducting inventory twice or issuing the same refund multiple times.

Several ways to design idempotency:

- Store processed event IDs or business keys and check them before applying changes.
- Use unique constraints on operations tied to `orderId` or `paymentId`.
- Design conditional state updates, for example transitioning a reservation from `PENDING` to `CONFIRMED` only once.
- When calling external services, pass an idempotency key if the target API supports it.

The Publication Registry helps track and recover listener publications; it does not replace consumer idempotency design.

## Internal Events vs. Events Sent to External Systems

Application events in this lesson are primarily a communication channel between modules within the same application context. If certain events need to be sent to Kafka, AMQP, or JMS, that is a separate externalization step.

Spring Modulith supports selecting events to externalize using `@Externalized` and the corresponding broker artifact. For example, an event published to Kafka requires configuring a routing target and the Spring Modulith Kafka dependency. Not every application event is automatically sent to a broker.

Distinguish between:

- **Module event:** consumers are other modules within the same application.
- **Externalized event:** an event converted into a message for an external system or process.
- **Event Publication Registry:** stores and tracks publications for transactional listeners; can assist recovery when listeners fail.
- **Outbox integration:** a separate option when specialized outbox characteristics are needed for sending messages to a broker.

Avoid putting Kafka topics, Rabbit exchanges, or external message schemas into internal events if other modules do not need to know about them. You can map a domain event to a dedicated integration payload at the externalization boundary.

## Testing Published Events

Spring Modulith supports `@ApplicationModuleTest` and `PublishedEvents` to verify whether a module emits the expected events:

```java
package com.acme.orders;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;

import com.acme.orders.events.OrderCompleted;
import com.acme.orders.OrderManagement;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderIntegrationTests {

    @Autowired
    OrderManagement orders;

    @Autowired
    OrderTestData testData;

    @Test
    void publishesOrderCompleted(PublishedEvents events) {
        UUID orderId = testData.createOpenOrder();

        orders.complete(orderId);

        assertThat(events.ofType(OrderCompleted.class)
            .matching(OrderCompleted::orderId, orderId))
            .hasSize(1);
    }
}
```

The example assumes a test fixture has prepared the corresponding order and uses AssertJ. `PublishedEvents` allows filtering events by type and properties to verify specific payloads rather than merely counting total events.

When you need to test the full interaction of an `@ApplicationModuleListener`, use module integration testing or the `Scenario` API to trigger an action, wait for the listener to finish, and assert side effects. This verifies the event contract together with actual consumer behavior.

## Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Producer directly calls every consumer | Publishing module knows about interested modules and accumulates dependencies | Publish events and let consumers register their own listeners |
| Event contains JPA entities or internal objects | Consumers become coupled to persistence and implementation details | Use IDs, value objects, or small snapshots as payloads |
| Event type resides in an internal package | Consumers violate module boundaries when importing the event | Expose the event package using `@NamedInterface` |
| Assuming `publishEvent()` always runs async | Synchronous listeners can prolong or break the original transaction | Choose `@ApplicationModuleListener` when async post-commit processing is needed |
| Using `@TransactionalEventListener` without a transaction | Listener is not invoked by default | Publish the event inside a transaction or configure fallback intentionally |
| Expecting events not to be lost without a publication registry | Listeners might not be called if the application stops after commit | Add registry persistence when durability guarantees are required |
| Non-idempotent listeners | Retries can duplicate side effects | Use event/business keys and conditional operations |
| Replacing every synchronous call with events | Execution flow becomes hard to follow and lacks an immediate return value | Only use events when business semantics fit publish/subscribe |

## Process for Designing Communication Between Two Modules

When module A needs to notify module B about a business event:

1. Identify what occurred in module A and name it in the past tense.
2. Design an immutable payload containing only the data consumers need.
3. Place the event type in an API package or named interface of module A.
4. Use `ApplicationEventPublisher` to publish the event after updating business state.
5. In module B, write a listener and call an internal service to handle B's business logic.
6. Choose `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` based on synchronicity and transaction requirements.
7. If recovery on listener failure is needed, configure the Event Publication Registry with appropriate persistence.
8. Design idempotent consumers and provide observability for failed publications.
9. Test published events and listener behavior; verify module boundaries with `ApplicationModules.verify()`.

## Self-Assessment Exercise

An e-commerce application has `orders`, `inventory`, and `notifications` modules. When an order completes, `orders` needs to notify the other two modules. Currently `OrderManagement` injects both `InventoryManagement` and `NotificationService`.

Redesign this:

1. What event should be published when an order completes and what data should its payload contain?
2. Which package should hold the event type so both consuming modules are allowed to import it?
3. How should `inventory` and `notifications` declare their listeners?
4. When should `@ApplicationModuleListener` be used instead of `@EventListener`?
5. If the notification listener throws an error during processing, how does the Event Publication Registry help with investigation and retries?
6. What must consumers do so retries do not send an email or update stock twice?

One design direction is to have `orders` publish `OrderCompleted(orderId, completedAt)` from the `orders::events` named interface. `inventory` listens to update the reservation; `notifications` listens to send the notification. Neither consumer needs to be injected into `OrderManagement`. If processing happens asynchronously after commit, use `@ApplicationModuleListener`; if durable publication tracking is required, configure the Event Publication Registry and make listeners idempotent.

## Conclusion

Application events allow a publishing module to announce a domain occurrence without knowing which modules care about it. Event types are public contracts, so they should be designed for stability and exposed via an API package or named interface. Spring Modulith adds `@ApplicationModuleListener` for asynchronous, post-commit processing in a dedicated transaction, while the Event Publication Registry helps track and recover publications when listeners fail. Combining clear event contracts, idempotent consumers, and module testing helps a modular monolith grow in features while keeping dependencies directed.

## References

- [Spring Modulith Reference — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith API — `ApplicationModuleListener`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
- [Spring Modulith API — `EventPublication`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/EventPublication.html)
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
