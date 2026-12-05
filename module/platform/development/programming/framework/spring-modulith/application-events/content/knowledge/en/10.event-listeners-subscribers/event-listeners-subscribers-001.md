# ApplicationListener in Spring Modulith

## 1. What is ApplicationListener?

`ApplicationListener` is **a Spring Framework interface** for a component to subscribe to events published within the `ApplicationContext`. When a publisher sends an event through `ApplicationEventPublisher`, Spring's event publishing mechanism finds matching listeners and dispatches the event to them for processing.

In a **Spring Modulith** architecture, listeners allow a business module to react to changes in another module without requiring the publishing module to directly call internal services on the receiving side. For example, `orders` publishes an order-created event; `inventory` receives the event to reserve stock and `billing` receives the event to initiate the payment flow. The `orders` module only knows its own event contract and does not need to import `InventoryService` or `PaymentService`.

```mermaid
flowchart LR
    O["orders: OrderService"] -->|"publishEvent"| E(("OrderPlaced"))
    E -->|"dispatch"| I["inventory: listener"]
    E -->|"dispatch"| B["billing: listener"]
    I --> R["Reserve inventory"]
    B --> P["Process payment"]
```

In the `SPRING_MODULITH_APPLICATION_EVENTS` learning module, three responsibilities should be distinguished:

1. **Event subscription:** `ApplicationListener` or `@EventListener` defines which code receives and reacts to which event types.
2. **Timing and transactions:** whether the event is dispatched immediately upon publish, after commit, or asynchronously depends on the listener type and configuration.
3. **Reliability:** the Event Publication Registry, retries, idempotency, testing, and observability help detect and recover incomplete publications.

`ApplicationListener` is a Spring Framework concept, not a Kafka or RabbitMQ consumer interface. It receives events dispatched within the Spring application context; delivering events to external systems requires designing integration events and an appropriate messaging mechanism.

## 2. The ApplicationListener interface contract

The core shape of the interface:

```java
public interface ApplicationListener<E extends ApplicationEvent>
        extends java.util.EventListener {

    void onApplicationEvent(E event);
}
```

Two important points:

- The generic type `E` **must extend `org.springframework.context.ApplicationEvent`**.
- When registered in the Spring container, `onApplicationEvent(E event)` is invoked for compatible events dispatched by Spring.

An implementation class is commonly registered via `@Component` or a `@Bean` method returning the listener. Calling `new SomeListener()` manually outside the Spring container does not automatically register that object as an application listener.

**Common point of confusion:** `@EventListener` can receive a record/POJO directly, whereas `ApplicationListener<OrderPlaced>` will not compile if `OrderPlaced` is only a plain record. To implement the interface with a POJO, you can listen for `PayloadApplicationEvent<OrderPlaced>`, as shown in section 4.

## 3. Approach 1: ApplicationListener with ApplicationEvent

First, define an event extending `ApplicationEvent`:

```java
// orders/OrderPlacedEvent.java
package com.example.shop.orders;

import java.util.Objects;
import java.util.UUID;
import org.springframework.context.ApplicationEvent;

public final class OrderPlacedEvent extends ApplicationEvent {

    private final UUID orderId;

    public OrderPlacedEvent(UUID orderId) {
        super(Objects.requireNonNull(orderId, "orderId"));
        this.orderId = orderId;
    }

    public UUID getOrderId() {
        return orderId;
    }
}
```

The `ApplicationEvent` superclass requires a non-null `source`. Here we use an immutable ID as the `source` to avoid holding a reference to `OrderEntity` or an internal service. This is a choice in this example, not a Spring requirement that `source` must be a business ID. If you want to record the business timestamp, you can add an `occurredAt` field; the timestamp inherited from `ApplicationEvent` should not be assumed to be the transaction commit time.

Publisher:

```java
// orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlacedEvent;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {

    private final ApplicationEventPublisher publisher;

    OrderService(ApplicationEventPublisher publisher) {
        this.publisher = publisher;
    }

    @Transactional
    public void placeOrder(UUID orderId) {
        // Assume the repository has saved the order within this transaction.
        publisher.publishEvent(new OrderPlacedEvent(orderId));
    }
}
```

Listener in the inventory module:

```java
// inventory/internal/OrderPlacedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderPlacedEvent;
import org.springframework.context.ApplicationListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener
        implements ApplicationListener<OrderPlacedEvent> {

    private final InventoryService inventory;

    OrderPlacedListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @Override
    public void onApplicationEvent(OrderPlacedEvent event) {
        inventory.reserveForOrder(event.getOrderId());
    }
}
```

`InventoryService` is an assumed internal business bean of `inventory`. The listener only receives the published `OrderPlacedEvent` contract and processes it according to the inventory module's responsibility, without importing repositories or entities from the `orders` module.

**Default limitation:** a plain `ApplicationListener` does not wait for the publisher's transaction to commit. In a typical synchronous multicaster configuration, the listener is invoked right inside the `publishEvent(...)` call, potentially still within the publisher's transaction. Therefore, you must not assume this example represents post-commit processing.

## 4. Approach 2: ApplicationListener with a record/POJO event

A modern event contract can be an immutable Java record without extending a framework class:

```java
// orders/events/OrderPlaced.java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {

    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

The publisher can publish the record directly:

```java
publisher.publishEvent(
    new OrderPlaced(
        java.util.UUID.randomUUID(),
        orderId,
        java.time.Instant.now()
    )
);
```

For an object that is **not** an `ApplicationEvent`, Spring wraps the payload in `PayloadApplicationEvent<T>`. If you still want to implement the `ApplicationListener` interface, the generic parameter must use that wrapper:

```java
// inventory/internal/OrderPlacedPayloadListener.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.context.ApplicationListener;
import org.springframework.context.PayloadApplicationEvent;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedPayloadListener
        implements ApplicationListener<PayloadApplicationEvent<OrderPlaced>> {

    private final InventoryService inventory;

    OrderPlacedPayloadListener(InventoryService inventory) {
        this.inventory = inventory;
    }

    @Override
    public void onApplicationEvent(
            PayloadApplicationEvent<OrderPlaced> springEvent) {
        OrderPlaced event = springEvent.getPayload();
        inventory.reserveForOrder(event.orderId());
    }
}
```

Here Spring dispatches `PayloadApplicationEvent<OrderPlaced>` to the listener, and the listener retrieves the record via `getPayload()`. The form `ApplicationListener<OrderPlaced>` is **invalid** because the `OrderPlaced` record does not extend `ApplicationEvent`.

| Publisher publishes | Valid listener interface type | How to read order ID |
| --- | --- | --- |
| `OrderPlacedEvent extends ApplicationEvent` | `ApplicationListener<OrderPlacedEvent>` | `event.getOrderId()` |
| `OrderPlaced` as a record | `ApplicationListener<PayloadApplicationEvent<OrderPlaced>>` | `springEvent.getPayload().orderId()` |
| `OrderPlaced` as a record, using an annotation listener | `@EventListener` on a method taking `OrderPlaced` | `event.orderId()` |

One benefit of a record is a small, value-clear contract that is easy to test. Avoid passing JPA entities or mutable collections across module boundaries, because a record only guarantees shallow immutability when its components contain mutable objects.

## 5. Comparison with @EventListener

`@EventListener` is a way to declare an event-receiving method directly inside a Spring bean. The method receives the record without handling a wrapper:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InventoryEventHandlers {

    private final InventoryService inventory;

    InventoryEventHandlers(InventoryService inventory) {
        this.inventory = inventory;
    }

    @EventListener
    void on(OrderPlaced event) {
        inventory.reserveForOrder(event.orderId());
    }
}
```

In Spring, methods annotated with `@EventListener` are registered as listeners through the event processing infrastructure. This does not change the nature of the event: the publisher still calls `ApplicationEventPublisher.publishEvent(...)` and the dispatcher still finds matching consumers.

| Aspect | `ApplicationListener` | `@EventListener` |
| --- | --- | --- |
| Declaration | Class implementing the interface, overriding `onApplicationEvent` | Annotated method inside a bean |
| `ApplicationEvent` subclass | Received directly | Received directly |
| Plain record/POJO | Received via `PayloadApplicationEvent<T>` | Receives `T` directly |
| Organizing multiple handlers | Can use multiple beans/matching interface types | Can place multiple methods in one bean |
| Default dispatch | Typically synchronous | Typically synchronous |
| Post-commit transaction | Not built-in | Not built-in |

The interface listener example and the `@EventListener` example are **alternatives**, not snippets meant to be registered simultaneously for the same side effect. If two beans listen for the same `OrderPlaced` event and both reserve stock, an order could be reserved twice on the very first publish.

## 6. Default dispatch: synchronous and potentially inside the publisher's transaction

Under typical configuration, Spring uses `SimpleApplicationEventMulticaster` to dispatch events. When no asynchronous executor is configured, listeners are usually invoked on **the same thread calling `publishEvent(...)`**.

```mermaid
sequenceDiagram
    participant C as Controller
    participant O as Orders Service
    participant M as Event Multicaster
    participant I as ApplicationListener
    C->>O: placeOrder()
    O->>O: Save order
    O->>M: publishEvent(OrderPlaced)
    M->>I: onApplicationEvent(...)
    I-->>M: Processing complete
    M-->>O: Return from publishEvent
    O-->>C: Return result
```

Consequences:

- **Does not automatically wait for commit.** If the publisher is inside `@Transactional`, a synchronous listener may run right inside that transaction before knowing whether it will commit or roll back.
- **Errors can propagate to the publisher.** An unhandled exception in a synchronous listener typically bubbles up to the `publishEvent(...)` call and can affect the transaction.
- **Slow listeners slow down the publisher.** Network calls or heavy data processing inside a listener can increase request latency.
- **Do not assume a fixed order.** When there are multiple listeners, ordering can be controlled via ordering mechanisms if needed, but you must not rely on that order for asynchronous flows or across independent transactions.

If the application configures an event multicaster with an executor, some listeners may be dispatched asynchronously depending on listener type and configuration. Do not infer that the name `publishEvent` always means enqueuing and returning immediately, or always waiting for all listeners to finish.

For business steps that **must complete before accepting the request**, calling synchronously via a module API can be clearer than using an event. Events are suitable for publishing a fact that has occurred so modules can react independently according to the designed workflow.

## 7. @TransactionalEventListener and @ApplicationModuleListener

Suppose `orders` publishes `OrderPlaced` when creating an order. The inventory module must only reserve stock **after the order transaction commits successfully**; if the transaction rolls back, inventory should not react to an order that does not exist. A plain `ApplicationListener` does not provide this condition.

Spring Framework provides `@TransactionalEventListener`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class TransactionalInventoryEvents {

    private final InventoryService inventory;

    TransactionalInventoryEvents(InventoryService inventory) {
        this.inventory = inventory;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        inventory.reserveForOrder(event.orderId());
    }
}
```

`AFTER_COMMIT` is the default phase of this annotation, written explicitly here to emphasize the behavior. When an event is published within an active transaction, a listener of this kind is triggered in the phase after a successful commit; if the transaction rolls back, the `AFTER_COMMIT` handler does not run.

**Two important notes:**

1. If there is no active transaction at publish time, `@TransactionalEventListener` **does not invoke the listener by default**, unless the application enables `fallbackExecution = true`.
2. After commit, resources of the original transaction may briefly remain bound to the thread. If the handler needs to persist data, you must design a **genuinely new transaction** for the write operation, such as `@Transactional(propagation = REQUIRES_NEW)` at a Spring-managed boundary. A post-commit listener annotation does not by itself guarantee that every write inside it has an independent transaction.

Spring Modulith provides `@ApplicationModuleListener` to support the cross-module event-handling pattern:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryModuleEvents {

    private final InventoryService inventory;

    InventoryModuleEvents(InventoryService inventory) {
        this.inventory = inventory;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        inventory.reserveForOrder(event.orderId());
    }
}
```

`@ApplicationModuleListener` combines transaction-bound listening mechanisms, **after-commit** execution, **asynchronous** execution, and a **dedicated transaction** for the listener in an appropriate environment. Verify the transaction manager and async infrastructure when deploying in practice.

| Listening approach | When it triggers in common setups | Async by default? | Dedicated write transaction |
| --- | --- | --- | --- |
| `ApplicationListener<E>` | When the multicaster dispatches the event | No, with default config | Not created automatically |
| `@EventListener` | When the event is published and dispatched | No, with default config | Not created automatically |
| `@TransactionalEventListener` | After commit if a transaction exists | Not enabled automatically | Must be designed explicitly |
| `@ApplicationModuleListener` | After commit if a transaction exists | Yes, per annotation support | Yes, per annotation mechanism |

The examples above are **different options**. Do not register multiple listeners handling the same side effect without intention and deduplication guarantees.

## 8. Protecting module boundaries when receiving events

A listener in `inventory` may import the event contract of `orders` but should not reference `orders.internal.OrderRepository` or `orders.internal.OrderEntity`. If the event resides in the `orders.events` subpackage, it can be exposed as a named interface:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Restrict dependencies on the consuming module:

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.inventory;
```

Then `inventory` is allowed to depend on `orders::events` as a public contract without needing to know how `orders` stores entities or builds services. The architecture can be verified:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {
    @Test
    void verify() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

An event record containing immutable data such as `eventId`, `orderId`, and `occurredAt` ensures listeners read the same business fact, even when running after commit or being replayed. Avoid passing mutable JPA entities or lazy proxies to other modules.

## 9. Listener failures, registry, and retries

A plain `ApplicationListener` is not a durable queue. With synchronous listeners, errors typically propagate back to the publisher; with post-commit listeners, errors occur after the order transaction has already completed and cannot be used to roll back the committed transaction.

Spring Modulith provides the **Event Publication Registry** to track publications to matching transactional event listeners **when a publication repository is integrated and configured**. The registry can record incomplete publications as a basis for reprocessing according to application configuration and policies.

Do not assume the registry automatically records **every** synchronous `ApplicationListener`, or that merely adding `@ApplicationModuleListener` instantly provides durable retries across every version and infrastructure setup. Listener type, storage, transactions, republication mechanisms, and observability must be verified together.

```mermaid
sequenceDiagram
    participant O as Orders
    participant R as Publication Registry
    participant I as Inventory Module Listener
    O->>O: Save order, publish OrderPlaced
    O->>R: Record publication (if configured)
    O-->>O: Commit succeeds
    R-->>I: Deliver event after commit
    alt Listener succeeds
        I-->>R: Complete publication
    else Listener fails
        Note over R,I: Incomplete publication
        R-->>I: Retry per policy
    end
```

Reliable event delivery requires combining:

- **Stable ID:** `eventId` only changes when a new business event occurs, not when retrying the same publication.
- **Idempotency:** a listener reprocessing `OrderPlaced` must not reserve stock twice. You can use `orderId` as a reservation key or `(consumerName, eventId)` per side effect according to business requirements.
- **Retry policy:** distinguish transient errors from data errors, and define limits, retry schedules, and procedures for handling backlogged publications.
- **Observability:** log with `eventId`/`orderId`, count of incomplete publications, post-commit latency, and retry counts.

Do not promise end-to-end `exactly once` delivery solely from a listener or registry. Consumers must tolerate receiving an event again during failures or recovery mechanisms.

## 10. Testing ApplicationListener at the right level

### 10.1. Unit testing payload reception and reading

A listener implementing the interface can be tested directly by calling `onApplicationEvent(...)`. The following example verifies that the listener accurately reads `orderId` from the record wrapped by Spring in `PayloadApplicationEvent`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import com.example.shop.orders.events.OrderPlaced;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.context.ApplicationListener;
import org.springframework.context.PayloadApplicationEvent;

class OrderPlacedListenerTest {

    @Test
    void readsOrderIdFromPayloadApplicationEvent() {
        List<UUID> reservedOrders = new ArrayList<>();

        ApplicationListener<PayloadApplicationEvent<OrderPlaced>> listener =
            event -> reservedOrders.add(event.getPayload().orderId());

        UUID orderId = UUID.randomUUID();
        OrderPlaced payload = new OrderPlaced(
            UUID.randomUUID(),
            orderId,
            Instant.parse("2026-01-01T00:00:00Z")
        );

        listener.onApplicationEvent(
            new PayloadApplicationEvent<>("test-source", payload)
        );

        assertEquals(List.of(orderId), reservedOrders);
    }
}
```

This example tests **the payload-reading contract**. It does not prove that Spring registered the bean, dispatched the right event type, or committed a transaction. To test those, you need a real Spring context and the corresponding transaction configuration.

### 10.2. Integration testing event dispatch

With a real application, verify that the listener is registered in `ApplicationContext`, that publishing `OrderPlaced` triggers the right listener, and that an unrelated event does not accidentally trigger inventory processing.

For post-commit mechanisms, test two separate cases:

1. **Successful commit:** the publisher creates the event inside a transaction; after the transaction commits, the matching listener processes it and inventory data is updated.
2. **Rollback:** the publisher publishes the event, but the transaction rolls back; the `AFTER_COMMIT` listener does not execute the business logic.

Spring Modulith provides `@ApplicationModuleTest` and module-level event testing utilities. If the listener is asynchronous, use conditional waiting or suitable test utilities instead of assuming that calling `publishEvent` means the listener has already finished.

| Test type | What to verify |
| --- | --- |
| Listener unit test | Listener reads the right data and calls the right service in the receiving module |
| Dispatch test | Spring actually recognizes the `ApplicationListener` bean or `@EventListener` method |
| Type filtering test | Only matching events are routed to the handler |
| Commit/rollback test | Transactional listeners run only at the chosen phase |
| Async test | A reliable wait mechanism is used rather than depending on arbitrary thread ordering |
| Failure/retry test | Failures are tracked per registry configuration and retries do not duplicate side effects |
| Architecture test | `ApplicationModules.verify()` checks valid cross-module API usage |

**Common pitfall:** A test annotated with `@Transactional` that rolls back by default at the end will not trigger listeners running only at `AFTER_COMMIT`. When testing post-commit behavior, manage transactions so a real commit happens in the test scenario.

### 10.3. Observing listener flows in production

An event can be received by multiple listeners, each with different execution times and failure states. Logs, traces, and metrics should clearly capture:

- Event type, `eventId`, and business IDs such as `orderId`.
- Publishing module, receiving module, and consumer name when correlation is needed.
- Timestamp when the publisher created the event, when the listener processed it, and the latency between milestones.
- Number of incomplete publications, retry attempts, and errors requiring manual intervention.

Do not log entire entities or sensitive payloads solely for diagnostics. Observability data should help correlate work while still respecting data boundaries and ownership.

## 11. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| “`ApplicationListener<OrderPlaced>` receives the record directly.” | Generic `E` is bounded by `ApplicationEvent`; use `PayloadApplicationEvent<OrderPlaced>` or `@EventListener` |
| “Just implementing the interface makes Spring find the object everywhere.” | The listener must be registered in the Spring context or via an appropriate listener registration mechanism |
| “Calling `publishEvent` means every listener runs after commit.” | Plain listeners normally receive the event immediately upon dispatch, even before commit |
| “Every listener runs asynchronously.” | The default configuration is typically synchronous; async requires appropriate configuration/annotations |
| “An exception after commit rolls back the committed transaction.” | The transaction is already complete; errors must be tracked and reprocessed via another mechanism |
| “`@ApplicationModuleListener` guarantees exactly-once by itself.” | Requires registry/persistence, retry policies, and consumer idempotency |
| “An event can only have one listener.” | Multiple beans can listen to the same event; each consumer manages its own side effects |
| “Listeners can use internal repositories because they share a JVM.” | Spring Modulith boundaries still require using only public module APIs |
| “`ApplicationListener` is a broker consumer.” | Application events in the Spring context and integration events via a broker are two distinct mechanisms |

## 12. Choosing a listener type and practice exercise

| Need | Approach |
| --- | --- |
| Want a class receiving events extending `ApplicationEvent` | `ApplicationListener<MyApplicationEvent>` |
| Want to receive a record/POJO while still implementing the interface | `ApplicationListener<PayloadApplicationEvent<MyRecord>>` |
| Want a concise handler method for a record/POJO | `@EventListener` |
| Want to run after commit and control the listener's transaction yourself | `@TransactionalEventListener(AFTER_COMMIT)` combined with an appropriate write transaction |
| Want cross-module event handling after commit, async, with a dedicated transaction | `@ApplicationModuleListener` |
| Want to send events to another application | Integration event/adapter or appropriate externalization mechanism with designed schema and reliability |

**Exercise:** Module `orders` publishes the record `OrderPlaced(UUID eventId, UUID orderId, Instant occurredAt)`. Implement three consumer variants in the `inventory` module:

1. An `ApplicationListener` receiving the record through the proper wrapper class and reading `orderId`; explain why `ApplicationListener<OrderPlaced>` does not compile.
2. A method annotated with `@EventListener`, then replaced with `@ApplicationModuleListener`. Explain when each listener runs and the effect when the order-placement transaction rolls back.
3. Simulate a transient error when the inventory listener processes the event, then redeliver the same event. Design an idempotency key so the same order does not get stock reserved twice, and state the conditions required for the publication to be recorded, tracked, and retried.

**Key takeaway:** `ApplicationListener` is the foundational interface for handling application events in Spring. For records/POJOs, Spring uses `PayloadApplicationEvent` when an interface listener is needed, while `@EventListener` allows receiving payloads directly. In Spring Modulith, protecting module boundaries and choosing execution timing are just as important as writing the handler: post-commit execution, dedicated transactions, the Event Publication Registry, retries, testing, and observability must be explicitly designed so modules collaborate reliably.
