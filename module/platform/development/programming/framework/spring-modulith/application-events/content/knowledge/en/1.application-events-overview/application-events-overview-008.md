# Basic Flow of Application Events in Spring Modulith

## 1. Purpose and Context

In an application built with **Spring Modulith**, each application module handles a part of the business domain and must keep clear dependency boundaries. **Application events** allow a module to announce that an occurrence has happened; interested modules subscribe to handle it on their own instead of the publishing module directly calling every other module.

For example, the `orders` module accepts orders, and the `notifications` module sends confirmation notices. When an order is created, `orders` simply publishes `OrderPlaced`. `notifications` decides for itself what to do upon receiving that event. This coordination reduces direct dependencies and allows adding new business reactions without modifying the order-creation flow.

After this lesson, you will be able to:

- Identify the **publisher → event → event infrastructure → listener** components and each one's responsibility.
- Trace the timing of event publishing, transaction commit, and listener execution.
- Write a basic flow using `ApplicationEventPublisher` and `@ApplicationModuleListener`.
- Choose a listening mechanism suited to data consistency requirements and recognize potential failure points.

## 2. Four Components in the Flow

| Component | Role | Example |
|---|---|---|
| **Publisher** | Executes the primary business logic and announces the event | `CheckoutService` in `orders` |
| **Event** | Immutable data describing what **has happened**, exposed as a cross-module contract | `OrderPlaced(orderId, occurredAt)` |
| **Event infrastructure** | Spring's event mechanism receiving and dispatching events to registered listeners; transaction support can defer listener invocation | `ApplicationEventPublisher`, event multicaster, transaction synchronization |
| **Listener** | Reacts to the event according to the receiving module's responsibilities | `OrderNotificationListener` in `notifications` |

The `OrderPlaced` message should state **a past occurrence**, without imperative commands like "send email now." The publishing module does not need to know how many listeners exist or what business logic they execute.

Keep in mind: by default, `ApplicationEventPublisher` is an **in-process event mechanism within a single Spring application**—it does not automatically send messages to Kafka/RabbitMQ or guarantee durable persistence. Spring Modulith adds listener organization and publication tracking when appropriately configured.

## 3. Illustrating the Flow from Request to Listener

Suppose a user places an order. The desired flow is: save the order successfully, then let the notifications module process the event.

```mermaid
sequenceDiagram
    autonumber
    actor Client as Client
    participant Orders as Orders: CheckoutService
    participant DB as Database
    participant Publisher as ApplicationEventPublisher
    participant TX as Transaction synchronization
    participant Notify as Notifications: Listener

    Client->>Orders: placeOrder(...)
    Orders->>DB: Save Order (uncommitted)
    Orders->>Publisher: publishEvent(OrderPlaced)
    Publisher->>TX: Register AFTER_COMMIT listener
    Publisher-->>Orders: Return control
    Orders->>DB: COMMIT transaction
    DB-->>TX: Commit succeeded
    TX-->>Notify: Trigger post-commit listener
    Note over Notify: @ApplicationModuleListener runs async<br/>and uses a new transaction
    Notify->>Notify: Send notification / record outcome
```

This diagram shows configuration with `@ApplicationModuleListener`. When using a plain `@EventListener`, the listener is typically invoked **immediately while `publishEvent(...)` is running** (under default synchronous behavior), before the order-creation transaction commits. Therefore, not all listener types can be treated as equivalent.

If the order-saving transaction **rolls back**, an `@ApplicationModuleListener` registered for the `AFTER_COMMIT` phase will not execute its post-commit work. This prevents sending a notification for an order that was never successfully persisted.

## 4. Implementing a Minimal Example

Place `orders` and `notifications` as two module packages under the Spring Boot application's root package:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java
│   └── CheckoutService.java
└── notifications
    └── OrderNotificationListener.java
```

Under Spring Modulith's default module detection model, direct subpackages of the application package can serve as application modules. The `public` event is placed in the `orders` root package so other modules can reference it as part of the exposed API; `orders`'s internal persistence details do not need to be exposed.

### Step 1 — Declare an immutable event

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {
}
```

`record` is a concise choice in modern Java: it provides a constructor and accessors while keeping event data shallowly immutable. Include only the data receiving modules truly need; avoid passing JPA entities directly because entities carry persistence-managed state and may contain lazy relationships.

### Step 2 — Publisher persists data and emits the event

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CheckoutService {

    private final OrderRepository orderRepository;
    private final ApplicationEventPublisher eventPublisher;

    public CheckoutService(
            OrderRepository orderRepository,
            ApplicationEventPublisher eventPublisher) {
        this.orderRepository = orderRepository;
        this.eventPublisher = eventPublisher;
    }

    @Transactional
    public UUID placeOrder(CreateOrderCommand command) {
        Order order = orderRepository.save(Order.from(command));

        eventPublisher.publishEvent(
                new OrderPlaced(order.getId(), Instant.now()));

        return order.getId();
    }
}
```

`OrderRepository`, `Order`, and `CreateOrderCommand` here represent domain types of the `orders` module; entity and repository implementations are omitted to focus on the event flow.

In this method:

1. `@Transactional` opens a transaction scope for creating the order.
2. `orderRepository.save(...)` writes data within the active transaction.
3. `publishEvent(...)` publishes `OrderPlaced` to Spring's event mechanism. **This call by itself does not mean the transaction has committed**.
4. Only when the method completes normally does the transaction manager commit. Post-commit listeners are triggered only if the commit phase succeeds.

A publisher can emit multiple event types without knowing the names, count, or business ordering of listener modules.

### Step 3 — Another module receives via `@ApplicationModuleListener`

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final NotificationService notificationService;

    OrderNotificationListener(NotificationService notificationService) {
        this.notificationService = notificationService;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notificationService.sendOrderConfirmation(event.orderId());
    }
}
```

`NotificationService` is an internal service of the `notifications` module; the example assumes this service knows how to look up required information via an appropriate public API and send the notification. `notifications` does not need to call `CheckoutService` directly to ask for events, and `orders` does not depend on `NotificationService`.

In Spring Modulith, `@ApplicationModuleListener` is a convenience annotation designed for module listeners: it integrates **post-commit transactional event listener semantics**, **asynchronous execution**, and **a new transaction for listener execution**. The listener is therefore suited for secondary tasks that can run separately after the primary business action is confirmed. To use this annotation, the project needs the corresponding Spring Modulith dependency and required Spring infrastructure.

### Step 4 — Verify the execution flow

For a successful order-creation command, the expected results are:

- One `Order` is committed to the database.
- One `OrderPlaced` is published with the matching `orderId`.
- The `notifications` listener receives the event **after commit** and sends the notification.
- The caller of `placeOrder(...)` does not wait for notification delivery to finish when the listener runs asynchronously.

If `placeOrder(...)` throws an exception causing the transaction to roll back, the listener's post-commit work is not triggered. If sending the notification fails **after the order has already committed**, the order record is not rolled back; listener failures must be handled separately.

## 5. Distinguishing Three Common Listening Styles

| Registration style | Typical execution timing | Relation to event-creating transaction | Suitable scenario |
|---|---|---|---|
| `@EventListener` | Immediately when Spring dispatches the event; synchronous by default | If the listener runs on the same thread, it runs inside the existing transaction | Immediate logic needing the same execution scope, internal checks |
| `@TransactionalEventListener(phase = AFTER_COMMIT)` | After the publisher transaction commits successfully | Does not open a new transaction automatically; if writing to the DB post-commit, configure a separate transaction | Reactions only when primary data commits |
| `@ApplicationModuleListener` | Post-commit, asynchronous per Spring Modulith semantics | Executes inside a new transaction | Cross-module communication for independent secondary work that can run afterward |

Plain Spring Framework example with `AFTER_COMMIT`:

```java
@Component
class AuditListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        // Record reaction after the order has committed.
        // If writing to the DB, open a separate transaction.
    }
}
```

The corresponding imports are `org.springframework.transaction.event.TransactionalEventListener` and `org.springframework.transaction.event.TransactionPhase`. By default, `@TransactionalEventListener` participates only when the event is published inside an active transaction; without a transaction, the listener is not called unless `fallbackExecution` is enabled.

**Note on annotation behavior:** `@ApplicationModuleListener` provides a convenient experience, but it does not automatically make every listener in the application asynchronous or guarantee each event is processed strictly once.

## 6. Failure Scenarios and Real-World Outcomes

| Scenario | What happens | How to handle |
|---|---|---|
| Publisher fails before commit | Main transaction rolls back; post-commit listeners are not triggered | Handle business/transaction errors in the publisher module |
| Synchronous `@EventListener` throws an exception right during `publishEvent` | Exception can propagate back to publisher and roll back the main transaction if unhandled | Use synchronous listeners only when you intentionally couple both steps' fate |
| Post-commit listener fails to send email | Order creation transaction already committed; listener failure cannot undo a completed commit | Log errors, design retries and duplicate protection |
| Service stops after commit before listener finishes | Post-commit work risks being missed if there is no tracking and recovery mechanism | Configure the **Event Publication Registry** with a supported storage backend; monitor incomplete publications |
| Listener is re-executed | Side effects can repeat, such as sending two emails or awarding points twice | Use business keys/event IDs to ensure **idempotency** |

### Where does the Event Publication Registry fit in the flow?

Spring Modulith supports the **Event Publication Registry** to track event publications to transactional listeners. When using an appropriate persistence integration (such as JDBC or JPA depending on your version), the application can store publication state and detect unfinished deliveries to trigger reprocessing.

Distinguish two steps: **publishing an event** only initiates dispatch; **completing listener execution** is a separate state. The registry helps recover work between these two steps, but it does not eliminate duplicate processing possibilities, nor does it replace inter-process messaging. Storage configuration, retry policies, and observing publications are covered in advanced lessons.

## 7. Principles for Preserving Module Boundaries

**Events are contracts between modules.** Event design should be stable, business-meaningful, and minimize coupling to implementation details:

- Place shared events in the publishing module's public API; let receiving modules depend on the event type while avoiding direct access to internal repositories or services of the publishing module.
- Name events after **what happened**, such as `OrderPlaced` or `PaymentCompleted`, rather than imperative commands like `SendConfirmationEmail`.
- Prefer small, immutable payloads with business identifiers. When extra details must be queried, use an appropriate public API and account for data potentially changing between publish time and handling time.
- With post-commit, async listeners, do not assume completion order or response latency; plan for idempotency, retries, and error observability.
- If multiple steps must succeed or fail **in the same transaction**, evaluate using synchronous calls or internal orchestration rather than pushing everything into async listeners.

## 8. How to Test and Observe

Split verification into three questions to make bugs easier to locate:

1. **Does the publisher emit the right event?** In an `orders` module test, create an order and verify an `OrderPlaced` with the right `orderId`. Spring Modulith provides module testing support such as `@ApplicationModuleTest` and published-event capture.
2. **Does the listener handle it properly?** In a `notifications` test, invoke the listener with a sample `OrderPlaced` and verify the notification service is called with the expected arguments. Also test when the notification service fails or the event is redelivered.
3. **Is the transaction flow accurate?** Write integration tests verifying that transaction rollback does not trigger `AFTER_COMMIT` work, and that a listener failure post-commit does not revert the persisted order.

In operational environments, log `eventType` and `orderId` at both publish and receive sites for correlation; if the registry is enabled, monitor incomplete publication counts and failure causes. Never log full payloads containing sensitive data.

## 9. Summary of the Processing Flow

The basic flow of Spring Modulith application events can be remembered as this sequence:

**Business logic transitions state → publisher constructs immutable event → Spring dispatches/registers listener → transaction commits → post-commit listener handles according to receiving module's responsibility.**

In the order example, `orders` decides **when** `OrderPlaced` happens; `notifications` decides **how to react** to that event. Choose `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener` based on execution timing and transaction constraints. When post-commit processing has critical side effects, add publication persistence, retries, and idempotency to strengthen the reliability of the event flow.
