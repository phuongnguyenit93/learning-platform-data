# Application Events in Spring Modulith

## 1. What Is an Application Event?

In a Spring Boot application, an **application event** is an object conveying that something of interest has occurred. A **publisher** component emits that object into Spring's event mechanism; registered **listener** components can receive and handle it.

In Spring Modulith, application events are also a primary mechanism for **communicating across business modules without calling each other's services directly**. For example:

- The `orders` module creates an order successfully and publishes `OrderPlaced`.
- The `notifications` module listens to `OrderPlaced` to send a notification.
- The `loyalty` module listens to the same event to award points.
- The `audit` module records a business audit trail.

The publisher does not need to know that the three consuming modules exist or how many listeners are registered. Modules recognize events through the **event contract** exposed by the publishing module.

~~~mermaid
flowchart LR
    A["orders<br/>Order created successfully"] -->|"publish OrderPlaced"| E(("Spring<br/>Application Event"))
    E --> N["notifications<br/>Send notification"]
    E --> L["loyalty<br/>Award points"]
    E --> U["audit<br/>Record history"]
~~~

Remember: **Spring application events are an in-application event mechanism**. By default, they do not go through Kafka/RabbitMQ, do not run asynchronously by default, and do not guarantee redelivery after an application restart. Those properties depend on the listener type and configured infrastructure.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the structure and meaning of an application event.
2. Distinguish events from commands, service calls, and integration event messages.
3. Design immutable events that carry sufficient data without exposing module internals.
4. Publish events via `ApplicationEventPublisher` and choose listener types matching transaction semantics.
5. Explain why Spring Modulith adds `@ApplicationModuleListener` and the Event Publication Registry.
6. Identify limits around retries, consistency, ordering, and idempotency.
7. Test and observe event flows along business boundaries.

## 2. Events Express Business Facts, Not Commands

Naming helps distinguish intent:

| Name | Kind | Meaning |
| --- | --- | --- |
| `PlaceOrder` | Command | Asks the system to create an order. |
| `OrderPlaced` | Event | The order has been created. |
| `SendOrderConfirmation` | Command | Asks a component to send confirmation. |
| `PaymentCompleted` | Event | The payment has completed. |
| `CancelOrder` | Command | Asks to cancel an order. |
| `OrderCancelled` | Event | The order has been cancelled. |

A **Command** typically has a designated handler responsible for executing it and returning success or failure. An **Event** describes a fact that has already been established and may be acted upon by multiple interested parties. Therefore, name events after what happened—such as `OrderPlaced`—rather than `SendEmailEvent`: the latter ties the event to a consumer's task.

Example business flow:

~~~text
Customer --> PlaceOrder (command)
  orders --> validate rules and save order
  orders --> OrderPlaced (event)
    notifications --> send confirmation
    loyalty       --> evaluate points eligibility
    audit         --> save log
~~~

Not every operation should use events. When an immediate result is needed to decide whether a transaction can proceed, a synchronous call via a public API or an explicit orchestration flow is usually more appropriate.

### Application Events, Domain Events, and Integration Events

These are **design concepts** that can overlap, not three separate Java event classes you are forced to split:

| Concept | Focus | Example |
| --- | --- | --- |
| **Domain event** | A meaningful fact within the domain model. | `OrderPlaced` asserts that an order was created. |
| **Application event** | Mechanism for publishing and receiving events inside a Spring application. | An `OrderPlaced` object dispatched via `ApplicationEventPublisher`. |
| **Integration event** | Contract for exchanging information between systems or processes. | An `OrderPlacedV1` message sent over a broker to a shipping service. |

`OrderPlaced` can simultaneously be a domain event semantically and an application event in how it is published within Spring. If it needs to leave the process, you must design the corresponding integration contract, serialization, versioning, and transport mechanism; **never assume broker emission simply because `publishEvent` was called**.

## 3. Data Model of an Event

A good event should be an **immutable value** describing a past occurrence. A Java `record` fits this shape well:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt
) {
}
~~~

Meaning of each component:

| Field | Meaning | Notes |
| --- | --- | --- |
| `eventId` | Unique identifier of the event occurrence. | Useful for logging, tracing, and duplicate prevention. |
| `orderId` | Identifier of the related business entity. | Consumers can correlate back to the right order. |
| `customerId` | Related data required by use cases. | Include only with clear justification; avoid unnecessary sensitive data. |
| `occurredAt` | Timestamp when the business occurrence took place. | Differs from when a listener receives or processes the event. |

Not every event must have these exact four fields. A minimal event might contain only `orderId`; systems requiring idempotency or tracking multiple state transitions can add `eventId`, version, or timestamps as needed.

### Desirable Characteristics

- **Immutable once published:** different listeners read the same information and cannot mutate it to affect one another.
- **Clear name and semantics:** `OrderPlaced` is published only when order creation conditions have been satisfied in business terms.
- **Sufficient necessary data:** consumers are not forced to directly access the publisher's internal repositories.
- **Small and stable payload:** do not pass JPA entities, lazy proxies, or whole aggregate graphs.
- **Safe to persist/replay:** avoid references to connections, threads, Spring beans, or non-serializable objects when using a persistent registry.
- **Reconciliation identifiers:** when business logic risks duplicate processing, use a stable business key or a consistent `eventId`.

Field selection is part of contract design. Adding, removing, or changing field types can affect all listeners as well as persisted events awaiting replay.

### Events Represent a Point in Time

Suppose an order is created at 10:00 and its shipping address is edited at 10:05. A listener processes `OrderPlaced` at 10:07. If the listener only receives `orderId` and queries the current entity, the data it sees may differ from the data at creation time. That is not necessarily wrong: many consumers only need the latest state. However, if exact historical state is required, the event must include immutable data from the moment of occurrence or rely on a specifically designed snapshot/version mechanism.

**Design question:** does the consumer need to know *that the event happened* or does it need *a snapshot of state at the moment it happened*? Answer this before choosing the payload.

## 4. Event Ownership and Module Boundaries

With Spring Modulith's default module detection, each direct subpackage beneath the application package can be an application module:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/
│       └── OrderService.java
├── notifications/
│   └── internal/
│       └── OrderPlacedListener.java
└── loyalty/
    └── internal/
        └── LoyaltyListener.java
~~~

`orders` owns `OrderPlaced`, because `orders` decides when an order is created. Listeners live in the modules **responsible for reacting**, such as `notifications` or `loyalty`.

If events reside in a subpackage like `orders.events`, you can declare a **named interface** to expose the contract publicly:

~~~java
// File: com/example/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

The `notifications` module can restrict its allowed dependencies in `notifications/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.notifications;
~~~

Consumers then depend on `OrderPlaced` through the published contract rather than accessing `orders.internal.OrderRepository` or `orders.internal.OrderService`.

For very small modules, placing `OrderPlaced` directly in the root `orders` package—which belongs to the module's default API—also works. Named interfaces are an intentional choice when you need to separate distinct groups of contracts.

## 5. Spring's Application Event Mechanism

Spring provides two core elements:

- **`ApplicationEventPublisher`**: interface for publishing an event.
- **`@EventListener`** and its listener variants: receive events matching the object type and configuration.

A Spring event does not need to extend `ApplicationEvent`: you can publish any plain Java object, such as `record OrderPlaced`.

~~~java
applicationEventPublisher.publishEvent(
        new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                customerId,
                Instant.now()
        )
);
~~~

`publishEvent` itself is a publication signal for Spring's infrastructure to handle. **Do not interpret the return of this method as a guarantee that all consumers have finished processing successfully.** Execution timing, synchronous/asynchronous behavior, and error handling depend on listener type, transactions, and event multicaster configuration.

### Basic Flow with Synchronous Listeners

~~~mermaid
sequenceDiagram
    autonumber
    participant C as API
    participant O as OrdersService
    participant P as ApplicationEventPublisher
    participant L as @EventListener

    C->>O: placeOrder()
    O->>P: publishEvent(OrderPlaced)
    P->>L: on(OrderPlaced)
    L-->>P: Processing completed
    P-->>O: Return
    O-->>C: orderId
~~~

The diagram above depicts Spring's default configuration with a **synchronous `@EventListener`**, not the universal behavior of all listeners. In this case, the listener can execute inline during the publish call, and listener exceptions can propagate back to the publisher.

Example:

~~~java
package com.example.shop.audit.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderAuditListener {

    @EventListener
    void on(OrderPlaced event) {
        System.out.println("Order created: " + event.orderId());
    }
}
~~~

Using a plain `@EventListener` can fit cases where you need an immediate in-process reaction and clearly understand how failures affect the transaction. Never perform irreversible side effects (such as sending real emails) inside a synchronous listener that runs before the order-creation transaction commits.

## 6. Complete Example: From Order Creation to Event

### 6.1. Publisher in the `orders` Module

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher publisher) {
        this.orders = orders;
        this.publisher = publisher;
    }

    @Transactional
    public UUID placeOrder(CreateOrderRequest request) {
        Order order = Order.create(request);
        orders.save(order);

        OrderPlaced event = new OrderPlaced(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                Instant.now()
        );

        publisher.publishEvent(event);
        return order.getId();
    }
}
~~~

`OrderRepository`, `Order`, and `CreateOrderRequest` are domain types to be defined in a real project; the snippet illustrates where and how publication aligns with transactions.

Key points:

1. **`OrderService` decides to emit the event** after performing a valid order creation operation.
2. The event is published inside a `@Transactional` method tied to saving the order.
3. The `orders` module does not need to import `NotificationService` or `LoyaltyService`.
4. If the order-creation transaction rolls back, listeners configured to run **only after commit** will not process that transaction's event.

Note that point 4 does not apply to a regular synchronous `@EventListener`: that kind of listener may already have executed before the transaction rolled back.

### 6.2. Post-Commit Listener in the `notifications` Module

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final NotificationService notificationService;

    OrderPlacedListener(NotificationService notificationService) {
        this.notificationService = notificationService;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notificationService.sendConfirmation(
                event.eventId(),
                event.orderId(),
                event.customerId()
        );
    }
}
~~~

`NotificationService` is a service in `notifications`, which may use an email gateway or another notification channel. Its API in the example is illustrative; implementation and idempotency management still need to be added.

`@ApplicationModuleListener` is designed by Spring Modulith for inter-module communication: the listener executes **asynchronously**, runs after the publishing transaction commits, and has its own transaction for its processing.

Therefore, in this example, successful order creation does not mean the email has already been sent when `placeOrder()` returns. The accurate interpretation is that the order has been established and post-processing actions may be underway.

### 6.3. One Event with Multiple Consumers

The `loyalty` module can register another listener:

~~~java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyListener {

    private final LoyaltyService loyaltyService;

    LoyaltyListener(LoyaltyService loyaltyService) {
        this.loyaltyService = loyaltyService;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        loyaltyService.awardPointsForOrder(
                event.eventId(), event.orderId()
        );
    }
}
~~~

Adding loyalty requires no changes to `OrderService`. However, the execution order between the `notifications` and `loyalty` listeners **must not be implicitly assumed to be fixed**, especially when running asynchronously. Never rely on listener order to model a mandatory business sequence.

## 7. Choosing a Listener Type Based on Transaction Requirements

Three common options:

| Mechanism | When Does It Process? | Key Characteristics to Note |
| --- | --- | --- |
| `@EventListener` | Normally as soon as the event is published, synchronously with the publish call by default. | Can run before the transaction commits; exceptions can affect the publisher. |
| `@TransactionalEventListener` | Tied to a transaction phase, defaulting to `AFTER_COMMIT`. | Triggered only when the transaction passes the matching phase; if there is no transaction, it does not run by default. |
| `@ApplicationModuleListener` | After commit, asynchronously, with its own transaction. | Suited for cross-module post-processing; requires observability for errors, retries, and idempotency. |

You can specify the phase explicitly using Spring Framework:

~~~java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void on(OrderPlaced event) {
    // Triggered only after the publishing transaction commits.
}
~~~

Common phases of `@TransactionalEventListener` include `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`. Do not mistake `AFTER_COMMIT` for automatically providing a new writable database transaction: writing data in a post-commit listener requires an appropriate new transaction, because the original transaction has already committed.

**When no transaction is active:** by default, `@TransactionalEventListener` does not handle events if no transaction is active; `fallbackExecution = true` can override this behavior when specifically justified. This is a frequent source of confusion when testing a publisher that runs without a transaction.

### The Rollback Scenario

Suppose `placeOrder()` saves an order, publishes `OrderPlaced`, and then throws an exception causing the transaction to roll back:

- A synchronous `@EventListener` **may already have executed**, since it is invoked immediately at publish time.
- `@TransactionalEventListener(AFTER_COMMIT)` **does not process** events from the rolled-back transaction.
- `@ApplicationModuleListener` likewise only processes when the publishing transaction commits successfully under that same mechanism.

Hence, for sending a confirmation email for a saved order, choosing a post-commit listener aligns much better with business semantics.

## 8. Event Flow Inside Spring Modulith

~~~mermaid
sequenceDiagram
    autonumber
    participant Client as Customer
    participant Orders as orders
    participant DB as orders DB
    participant Registry as Publication Registry
    participant Notify as notifications
    participant Loyalty as loyalty

    Client->>Orders: placeOrder()
    Orders->>DB: Save order in transaction
    Orders->>Registry: Track publication if registry is configured
    Note over Orders,Registry: Publish OrderPlaced inside transaction
    Orders->>DB: Commit transaction
    Orders-->>Client: orderId
    par Independent post-commit listeners
        Registry-->>Notify: Deliver OrderPlaced
        Notify->>Notify: Send notification
        Notify-->>Registry: Complete on success
    and
        Registry-->>Loyalty: Deliver OrderPlaced
        Loyalty->>Loyalty: Record points
        Loyalty-->>Registry: Complete on success
    end
~~~

This diagram shows a **logical** model when an appropriate registry/persistence mechanism is configured. Exact internal event dispatch and technical ordering depend on version, transaction manager, and configuration; the registry is not a message broker.

In this model, two kinds of success must be separated:

- **Primary business success:** the order-creation transaction committed.
- **Secondary processing success:** each listener completed its own task.

A listener failing after commit does not make the committed order disappear. This enables module decoupling while requiring the application to inspect and recover critical post-processing work.

## 9. Event Publication Registry and Reliability Boundaries

Spring Modulith adds the **Event Publication Registry** to track event publications to **transactional event listeners**. With a configured persistence backend, the registry can record incomplete publications and mark them completed when listeners succeed.

It helps to distinguish four levels:

| Level | What You Can Expect | What You Must Not Infer |
| --- | --- | --- |
| Plain `publishEvent` | Spring dispatches the event to listeners in the application. | That the event is durably stored or that listeners have finished. |
| Post-commit listener | Prevents executing post-processing when the publishing transaction rolls back. | That the task is guaranteed to succeed exactly once. |
| Registry with persistence | Tracks publication status for inspection and configured recovery. | That any out-of-process failure resolves automatically without policy. |
| Idempotent listener | Can reject or skip side effects already executed previously. | That all external systems support atomic transactions. |

### Why Is Idempotency Still Necessary?

Consider this scenario:

1. `orders` commits the order and the publication is recorded.
2. The `notifications` listener sends the email successfully.
3. The application stops before the publication is marked complete.
4. After recovery, the incomplete publication may be replayed.
5. Without deduplication, the customer receives two emails.

For `loyalty`, the same failure could cause **points to be awarded twice**, directly affecting customer balances. Consumers must use a consistent key to detect prior processing, for example:

~~~text
deduplication key = (consumer_name, event_id)

notifications : (send-order-confirmation, eventId)
loyalty       : (award-points, eventId)
~~~

When designing database-backed idempotency, use a unique constraint or an appropriate atomic recording mechanism. If the side effect hits an external service (email, webhook, payment), check whether that service supports an idempotency key; recording in a local database and calling an external service still leaves a failure window to account for.

**The registry does not equate to an exactly-once guarantee for all side effects.** Events may be reprocessed, so consumers must tolerate duplicate delivery.

### Retries and Recovery

Some failures are transient: timeouts, SMTP connection failures, downstream overload. Other failures are data or contract bugs that cannot self-heal.

When implementing retries/recovery, determine:

- Which errors should be retried and which require manual intervention?
- Are there attempt limits, wait intervals, and backoff?
- After a restart, what triggers processing of incomplete publications?
- How do you look up each publication, event ID, listener, and latest error?
- Are side effects idempotent so replay is safe?

The exact publication replay mechanism depends on Spring Modulith options and the configured persistence layer. Do not assume that merely adding an annotation to a listener provides a complete, reliable retry strategy.

## 10. Ordering, Latency, and Consistency

Events in Spring Modulith pave the way for **eventual consistency** across modules when using asynchronous post-commit listeners.

For example, right after an order is created, the API returns `orderId`, while the notification has not yet been sent or loyalty points credited immediately. If the UI needs to show status, it can display:

~~~text
Order: CREATED
Confirmation: PENDING
Loyalty points: PENDING
~~~

Once listeners complete, secondary statuses can transition to `SENT` and `AWARDED`. This is only a suggested state model; a real system stores these statuses in the modules owning each behavior.

Error-prone assumptions:

1. **All listeners run in declaration order:** false under asynchronous processing; never build logic on this.
2. **An event will never be duplicated:** false during retries, replay, or publisher re-emission.
3. **Events always arrive instantaneously:** latency can occur due to thread pools, dependency failures, or recovery.
4. **The publisher knows consumers succeeded:** with asynchronous post-commit listeners, processing outcomes have their own lifecycle.
5. **An event replaces cross-module transactions:** an event only carries information; it does not create an atomic transaction across independent operations.

If the business requires a strict sequence such as "ship only after payment completes", you can use status events and an explicit orchestrating module, but you must design the workflow, states, and compensation properly—never rely on accidental listener execution order.

## 11. Testing Application Events

A solid test suite should verify the **publisher**, **consumer**, **transaction semantics**, and **failure scenarios**.

### 11.1. Testing the Publisher

Spring Modulith provides `@ApplicationModuleTest` for module-scoped tests and `PublishedEvents` to inspect emitted events.

Illustrative example:

~~~java
package com.example.shop.orders;

import com.example.shop.orders.events.OrderPlaced;
import com.example.shop.orders.internal.OrderService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderEventTests {

    @Autowired
    OrderService orders;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        // Assume the test fixture prepares a valid request.
        var request = TestOrders.validCreateRequest();
        var orderId = orders.placeOrder(request);

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
    }
}
~~~

`TestOrders` is an illustrative fixture that must be defined in the project's test code. `PublishedEvents` verifies that an event of the right type carrying the expected `orderId` was emitted; this test **does not prove on its own** that asynchronous listeners finished processing.

When the order must commit, combine this with transaction tests to verify that the event accompanies valid committed business state.

### 11.2. Testing the Consumer

Tests for the `notifications` listener should verify:

- A valid event creates the expected notification request.
- Redelivering the same event produces no duplicate side effects.
- Downstream errors are recorded and the publication is not falsely marked complete.
- The listener does not need to import internal services or repositories of `orders`.

For asynchronous listeners, use conditional awaiting or appropriate test synchronization; never insert an arbitrary sleep and assume processing finished.

### 11.3. Testing Rollback and Recovery

Two high-value scenarios:

- **Rollback:** order creation publishes an event but the transaction fails; post-commit listeners must produce no side effects.
- **Partial failure:** a listener performs part of its work and then fails; replay must yield a valid business outcome without duplicating side effects.

If using the Event Publication Registry, test publication state directly against real persistence and verify the chosen recovery mechanism. Do not just mock `ApplicationEventPublisher` and infer delivery guarantees.

### 11.4. Verifying Module Boundaries

You can add an architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTest {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test detects when one module imports disallowed internal packages of another module. The event contract must sit in an appropriately exposed API; merely changing Java visibility is not enough to define architectural boundaries.

## 12. Observing Events in Production

When a bug occurs such as "order created but email never arrived", logs containing only `OrderService.placeOrder` are insufficient. You need data linking the publisher to each consumer:

| Signal | Question It Answers |
| --- | --- |
| `eventId`, `eventType`, `orderId` | Which order's event are we looking at? |
| `publisherModule` | Which module created the event? |
| `listenerName` / consumer | Which consumer processed it or still has it pending? |
| Publish, start, and completion timestamps | Which stage delayed the event? |
| Attempt count, exception, completion status | Did the event fail or is it retrying? |
| Count of incomplete publications | Is there an abnormal backlog? |

Sample application-designed log lines:

~~~text
event=OrderPlaced eventId=e-123 orderId=o-123 publisher=orders status=PUBLISHED
event=OrderPlaced eventId=e-123 listener=notifications status=FAILED attempt=1
event=OrderPlaced eventId=e-123 listener=notifications status=COMPLETED attempt=2
event=OrderPlaced eventId=e-123 listener=loyalty status=COMPLETED attempt=1
~~~

This is an **illustrative format**, not default automatic output from Spring Modulith. You can integrate logging, metrics, tracing, or module observability tools as needed by your system. Avoid logging payloads containing sensitive data merely for debugging convenience.

In practice, alert when publications stay incomplete for too long, retry counts rise continuously, or a consumer exhibits abnormal latency. The goal is visibility into **each listener's processing status**, rather than only knowing the publisher called `publishEvent`.

## 13. Common Mistakes

### 13.1. Using an Event to Invoke a Specific Action

~~~java
publisher.publishEvent(new SendEmailToCustomer(...));
~~~

This name describes an execution request, not a business fact. When multiple modules need to react to order placement, using `OrderPlaced` lets consumers decide their own behavior. Even though command-style messages can make sense in other messaging models, what matters is keeping semantics and responsibilities clear.

### 13.2. Passing a JPA-Managed Entity

~~~java
publisher.publishEvent(new OrderPlaced(orderEntity));
~~~

When a consumer runs after commit or on another thread, the entity may be detached, lazy fields inaccessible, or state already mutated. Publish an immutable DTO/record with the needed fields instead.

### 13.3. Sending Emails in a Synchronous Pre-Commit Listener

If the transaction rolls back after the email was sent, the customer receives confirmation for a non-existent order. Use a post-commit listener when an action is only valid once the primary transaction completes.

### 13.4. Having No Error-Handling Policy

Because publishers are decoupled from consumers, consumer failures can go unnoticed without observability. Record publications, define retry/recovery strategies, and alert on stuck events for critical tasks.

### 13.5. Confusing Events with Exactly-Once Execution Guarantees

Retries can redeliver the same event. Idempotency is the responsibility of consumers and integrated systems; never assume exactly-once semantics solely from `@ApplicationModuleListener` or the registry.

### 13.6. Changing Event Contracts Without Evaluating Consumers

Events are inter-module APIs. Renaming fields or changing the meaning of `occurredAt` can break listeners and publications persisted from older versions. Review consumers, persistence serialization, and upgrade paths before making changes.

## 14. Suggested Hands-On Exercise

Build an **order confirmation** flow involving `orders`, `notifications`, and `loyalty`:

1. Declare `record OrderPlaced(eventId, orderId, customerId, occurredAt)` in the `orders` module API.
2. In `placeOrder()` inside a transaction, save the order and publish the event via `ApplicationEventPublisher`.
3. Implement two `@ApplicationModuleListener` methods: one to send a notification and one to award points.
4. Test transaction rollback: no confirmation may be sent for a rolled-back order.
5. Intentionally fail the notification listener and observe publication status if the registry is configured.
6. Execute replay using your application's recovery mechanism and verify idempotency.
7. Write module tests for publisher/consumers and verify dependencies with `ApplicationModules.verify()`.

Answer the following questions:

- Can a single event be both a domain event and an application event? Why?
- Why can `@EventListener` and `@ApplicationModuleListener` yield different results when a transaction rolls back?
- Why does `publishEvent` returning not mean all consumers have finished?
- If an email was sent successfully before the publication was marked complete, what must happen during replay?
- If `loyalty` must wait until `notifications` finishes before awarding points, should you rely on listener ordering? How should the flow be redesigned?

**Key takeaway:** An application event is **a contract announcing a fact that has occurred**, published and dispatched by Spring within the application process. Spring Modulith leverages this mechanism so modules communicate across clear business boundaries: the publisher owns the event, and consumers react independently. Achieving reliable event delivery requires combining immutable event design, transaction-appropriate listeners, a registry/persistence layer when needed, controlled retries, idempotency, testing, and observability.
