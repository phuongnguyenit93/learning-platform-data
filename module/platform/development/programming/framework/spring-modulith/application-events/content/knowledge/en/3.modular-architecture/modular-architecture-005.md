# Reducing Direct Coupling Between Modules with Application Events

## 1. Why does direct coupling make a modular architecture hard to scale?

In a modular architecture, each module should manage one business capability and expose a small, stable interface. With **Spring Modulith**, a common problem is that a single business operation needs to trigger multiple actions belonging to other modules.

For example, when the `orders` module successfully creates an order, the system also needs to:

- Send a confirmation email via the `notifications` module.
- Award customer points via the `loyalty` module.
- Record analytics data via the `analytics` module.

An initial implementation often calls all three services directly:

```java
@Service
class CheckoutService {

    private final OrderRepository orders;
    private final NotificationService notifications;
    private final LoyaltyService loyalty;
    private final AnalyticsService analytics;

    @Transactional
    public UUID placeOrder(CreateOrderCommand command) {
        Order order = orders.save(Order.from(command));

        notifications.sendOrderConfirmation(order.getId());
        loyalty.awardPointsFor(order.getId());
        analytics.recordOrderPlaced(order.getId());

        return order.getId();
    }
}
```

*This is illustrative code showing dependency structure; repository, command, entity, and service types are omitted.*

This calling pattern creates several problems:

1. **Compile-time coupling:** `orders` must import the APIs of `notifications`, `loyalty`, and `analytics`. Adding a new business reaction requires editing `CheckoutService`.
2. **Runtime coupling:** the speed and availability of order creation become tied to three secondary operations. One slow service can drag out response times.
3. **Failure and transaction coupling:** an exception from one call can directly disrupt the order-creation transaction; calling external services such as email inside the transaction can also produce side effects even if the transaction later rolls back.
4. **Hard to preserve boundaries:** the author of `orders` needs to know business details of other modules. Calling another module's internal repositories or services breaks encapsulation boundaries.

```mermaid
flowchart LR
    O["orders<br/>CheckoutService"] --> N["notifications<br/>NotificationService"]
    O --> L["loyalty<br/>LoyaltyService"]
    O --> A["analytics<br/>AnalyticsService"]
```

What needs to be reduced is **dependency on the recipients' actions**. With events, the ordering module publishes a business fact: **an order has been placed**. Interested modules subscribe and react on their own.

## 2. Reversing dependency direction: from method calls to events

Instead of `orders` orchestrating the steps of `notifications`, `loyalty`, and `analytics`, the `orders` module simply emits an `OrderPlaced` event via `ApplicationEventPublisher`:

```mermaid
flowchart TD
    O["orders<br/>CheckoutService"] -->|"publishEvent(OrderPlaced)"| E["Spring Application Events"]
    E -->|"after commit"| N["notifications<br/>OrderPlaced listener"]
    E -->|"after commit"| L["loyalty<br/>OrderPlaced listener"]
    E -->|"after commit"| A["analytics<br/>OrderPlaced listener"]
```

Key shifts:

- **The publisher** specifies *which business event occurred*, without commanding recipients what to do.
- **The event** describes the fact through a small contract, such as the order ID and timestamp.
- **Listeners** in each module decide their own actions and can be added or removed without changing publisher code.
- **Spring** provides the mechanism to publish and dispatch events within the same application. Spring Modulith provides annotations and components that help coordinate inter-module event communication.

In terms of inter-module dependencies, `notifications` still needs to **know the `OrderPlaced` type** to declare a listener. So not all dependencies disappear: the dependency direction shifts so **consuming modules depend on the publishing module's public contract**, while the publishing module does not directly depend on consuming modules.

| Aspect | Direct service calls | Event publishing and listening |
|---|---|---|
| Code relationship | Publisher imports each recipient service | Publisher uses only its own event and `ApplicationEventPublisher`; listeners import the event |
| Adding a new reaction | Usually edits the publisher's orchestration | Adds a listener in the relevant module |
| Return value | Can receive a value directly from the callee | No synchronous return value from individual listeners |
| Error handling | Exceptions can propagate directly to the caller | With post-commit listeners, errors are handled in a separate execution flow |
| Transactions | Can share one transaction when called synchronously in-process | Depends on listener type; post-commit listeners run after the source transaction succeeds |
| Best suited for | Mandatory steps needing an immediate result; synchronous queries | Announcing events that occurred; reactions that can execute afterward |

## 3. Designing event contracts to protect boundaries

In Spring Modulith, modules are typically detected from direct subpackages of the application's root package. For example:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java             # Public API of orders
│   ├── CheckoutService.java
│   └── internal
│       ├── Order.java
│       └── OrderRepository.java
├── notifications
│   └── OrderNotificationListener.java
├── loyalty
│   └── OrderLoyaltyListener.java
└── analytics
    └── OrderAnalyticsListener.java
```

Place the `public` event in the `orders` root package so consumers import it as part of the module interface. If you want to place events in a dedicated subpackage, configure an appropriate **named interface** so other modules are allowed to access it under Spring Modulith's boundary verification model. Avoid letting consumers import entities or repositories from `orders.internal`.

Events use a `record` (Java 17+) to represent immutable data:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

In this contract:

- `eventId` uniquely identifies this event emission, useful for detecting reprocessed events.
- `orderId` identifies the business entity that changed; recipients can use it for logging or looking up details via exposed APIs.
- `occurredAt` reflects when the business event occurred and should not be assumed to be when a listener processes it.

**Name events after facts that happened**, such as `OrderPlaced`, `PaymentCompleted`, or `InventoryReserved`. A name like `SendEmailNow` expresses a command targeted at a specific module, forfeiting the decoupling benefits.

Payloads should stay concise and avoid managed JPA entities or references to internal services. Limit sensitive data and avoid requiring recipients to rely on uncommitted transaction state.

## 4. Publisher example: the orders module only emits the event

```java
package com.example.shop.orders;

import com.example.shop.orders.internal.Order;
import com.example.shop.orders.internal.OrderRepository;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutService {

    private final OrderRepository orderRepository;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public CheckoutService(
            OrderRepository orderRepository,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.orderRepository = orderRepository;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(CreateOrderCommand command) {
        Order order = orderRepository.save(Order.from(command));

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.getId(),
                clock.instant()));

        return order.getId();
    }
}
```

`OrderRepository`, `Order`, and `CreateOrderCommand` are illustrative business APIs internal to the `orders` module; the example assumes the application already configures a `Clock` bean.

Read the execution flow carefully:

1. `placeOrder()` starts a transaction and persists the order.
2. `publishEvent(...)` publishes the event through Spring's event infrastructure. At this point, the order-saving transaction **has not necessarily committed yet**.
3. If using a post-commit listener, Spring registers the corresponding callback and triggers the listener **after the source transaction commits successfully**.
4. The publisher returns the order ID without needing to know how many other modules will react.

Adding a `fraud-monitoring` module later only requires creating a new listener for `OrderPlaced`. The order-creation business logic does not have to take on a dependency on `FraudMonitoringService`.

## 5. Consumer example: each module handles the event itself

In `notifications`, a listener subscribes to `OrderPlaced`:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final NotificationService notifications;

    OrderNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        notifications.sendOrderConfirmation(
                event.eventId(), event.orderId());
    }
}
```

Similarly, `loyalty` can define an independent listener:

```java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderLoyaltyListener {

    private final LoyaltyService loyalty;

    OrderLoyaltyListener(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    public void on(OrderPlaced event) {
        loyalty.awardPointsOnce(event.eventId(), event.orderId());
    }
}
```

The `sendOrderConfirmation(...)` and `awardPointsOnce(...)` methods are examples of each module's internal business logic that need real implementations in an application. The *Once* suffix implies the consumer guards against duplicate application—for instance, storing `eventId` in a processed-events table with a unique constraint alongside the business operation in an appropriate transaction.

**`@ApplicationModuleListener`** in Spring Modulith is a convenience annotation combining **post-commit** listening, **asynchronous** execution, and running listener logic in a **new transaction**. As a result, sending notifications or awarding points does not need to sit inside the order-creation transaction.

This brings **eventual consistency**: immediately after the order-creation API returns, a user may see that the order exists while loyalty points have not yet been credited. The UI and business processes must tolerate that delay.

## 6. How transactions impact coupling

Reducing coupling between modules is not just removing service calls; more importantly, it is determining **which parts must succeed together**.

```mermaid
sequenceDiagram
    autonumber
    participant Client as Client
    participant Orders as orders
    participant DB as Database
    participant Events as Spring Events
    participant Consumer as notifications / loyalty

    Client->>Orders: placeOrder()
    Orders->>DB: Save Order in transaction
    Orders->>Events: publishEvent(OrderPlaced)
    Note over Events: Register AFTER_COMMIT callback
    Orders->>DB: Commit transaction
    DB-->>Events: Commit succeeded
    Events-->>Consumer: Schedule @ApplicationModuleListener (async)
    par Return response to client
        Orders-->>Client: orderId
    and Consumer processes independently
        Consumer->>Consumer: Execute business logic in a new transaction
    end
```

The diagram shows the **logical** relationship between commit and event processing; because listeners run asynchronously, do not infer a specific ordering between when the client receives its response and when consumers finish.

| Listener type | Typical timing | Implication for coupling |
|---|---|---|
| `@EventListener` | By default runs synchronously when `publishEvent(...)` dispatches | Publisher can still suffer listener errors and latency |
| `@TransactionalEventListener(phase = AFTER_COMMIT)` | After the source transaction commits | Consumer only reacts when source writes succeed; does not open a new transaction on its own |
| `@ApplicationModuleListener` | After commit, asynchronously, and in a new transaction | Business reactions are processed independently of the publisher's transaction |

Important differences to remember:

- **If the source transaction rolls back:** `AFTER_COMMIT` listeners do not run. A synchronous `@EventListener` may have already executed before the rollback.
- **If a consumer fails after commit:** the order-creation transaction has already completed and cannot be rolled back retroactively. Retries, error tracking, or recovery must be managed on the consumer side.
- **If the publisher emits an event outside a transaction:** `@TransactionalEventListener` does not run by default without a transaction; `@ApplicationModuleListener` builds on this same behavior. Ensure the publishing point has an active transaction where needed.
- **If data must be modified after commit:** with a plain `@TransactionalEventListener`, consider opening a new transaction such as `@Transactional(propagation = REQUIRES_NEW)` on the handling service; `@ApplicationModuleListener` already provides execution in a new transaction.
- **If an immediate result is needed to decide whether to create the order:** keep a controlled direct call; post-commit events are unsuitable for logic that must return synchronous results.

## 7. Reducing coupling does not automatically guarantee absolute event delivery

`ApplicationEventPublisher` dispatches events inside the Spring process. Events do **not automatically** become durable messages in Kafka or RabbitMQ, and consumers are **not inherently** guaranteed exactly-once processing.

For example: the order commits, but the application stops abruptly before the listener sends the notification. That reaction can be missed if there is no mechanism to persist event state and reprocess it.

Spring Modulith provides the **Event Publication Registry** to track publications for transactional listeners. When configured with an appropriate persistence integration (such as JDBC or JPA, depending on version and setup), the application can record pending publications, mark completed ones, and republish those not yet processed successfully.

Using the registry requires configuring proper storage infrastructure, transactions, and recovery policies. The registry does not replace **idempotency** in listeners; upon redelivery, the same event can trigger side effects again.

For critical business logic, consumer design should include at least:

1. **Event identification:** record `eventId` or a business key identifying the action.
2. **Duplicate execution prevention:** unique constraints or already-processed checks placed in the appropriate transaction.
3. **Recovery:** process incomplete publications via controlled retry and republishing policies.
4. **Observability:** logs with `eventId`/`orderId`, incomplete publication counts, consumer errors, and processing durations.

If you need communication **across multiple applications or processes**, evaluate an appropriate broker solution and outbox/integration event pattern. Spring Modulith's internal application events primarily coordinate modules **within the same application**.

## 8. Verifying that architectural boundaries are actually respected

Having events alone is not enough to prove the architecture has reduced coupling. You must ensure consumers reference only the publisher's exposed APIs and introduce no module dependency cycles.

Spring Modulith provides `ApplicationModules` to verify module structure in tests:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The test uses `ShopApplication` as the root application class; the example assumes the project declares the required Spring Modulith test dependency. Verification catches boundary violations against configured module rules, including invalid dependencies or dependency cycles.

Add tests from three perspectives:

- **Publisher:** create an order and verify `OrderPlaced` is published with the expected `orderId`. Ensure no calls to internal services of other modules appear.
- **Consumer:** feed a sample event into the listener, verify business side effects, and test reprocessing the same `eventId`.
- **Transactions:** roll back the order-creation transaction and verify post-commit tasks do not run; simulate a consumer failure after commit to ensure the order stays persisted.

For asynchronous listeners, integration tests must synchronize when observing outcomes—such as awaiting an expected state—rather than using fixed sleeps or assuming side effects occur immediately after `publishEvent(...)`.

## 9. When should you use events, and when should you call directly?

| Need | Suitable approach | Reason |
|---|---|---|
| After creating an order, send notifications and update reports | Post-commit event | Secondary actions can complete separately |
| After payment, emit info for the loyalty module to award points | Post-commit event, idempotent listener | Reduces direct coupling; supports reprocessing |
| Credit limit check must be confirmed **before** accepting an order | Direct call to public API or within the same business flow | Needs an immediate response to decide commit/rollback |
| Fetch current pricing table to calculate order total | Query via an appropriate public API | Synchronous data request, not an event that happened |
| Transmit data to an independent external process | Integration event/broker and suitable reliability mechanisms | Internal application events do not transport across processes automatically |

When choosing events, be able to answer three questions:

- **Did a business fact just happen?** If yes, name the event after that fact.
- **Can consumers finish after the main transaction?** If yes, post-commit listeners decouple processing lifecycles.
- **What if processing is slow, fails, or duplicates?** Design retries, observability, and idempotency before treating the flow as reliable.

## 10. Summary

To reduce direct coupling in a Spring Modulith architecture, the event-publishing module only needs to know **its own business logic and the event contract**, while each consuming module owns its own listener and reaction. That way, `notifications`, `loyalty`, or `analytics` can be added without expanding a list of service calls in `orders`.

Practical benefits come from combining **clearly exposed event contracts**, **post-commit listeners**, **module boundary tests**, and **error handling/retries/idempotency**. Keep direct calls for steps requiring an immediate answer or the same transaction; events work best for announcing business changes that have already occurred to multiple autonomous modules.
