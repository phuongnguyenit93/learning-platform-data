# Benefits of Events in Spring Modulith

## 1. What Problem Do Events Solve?

A Spring Boot application structured with Spring Modulith typically contains several business modules: **Orders**, **Payments**, **Inventory**, **Notifications**, **Loyalty**. All modules run inside the same application, yet they need clear boundaries so they remain easy to develop, test, and maintain.

Suppose a customer places an order successfully. The system must save the order, send a confirmation email, record an activity history entry, and award loyalty points. If the Orders module calls each remaining module directly, dependencies grow with every new requirement:

~~~text
OrderService.placeOrder()
  -> orderRepository.save(...)
  -> notificationService.sendConfirmation(...)
  -> loyaltyService.addPoints(...)
  -> auditService.record(...)
~~~

The order-processing code must know every post-order task and call the corresponding module APIs. Whenever a new behavior is added, developers typically have to go back and edit Orders code.

With **application events**, the Orders module simply publishes the business event **OrderPlaced** (an order has been created). Interested modules register their own listeners:

~~~mermaid
flowchart LR
    O["Orders Module"] -->|"publish OrderPlaced"| E(("Application event"))
    E --> N["Notifications Module"]
    E --> L["Loyalty Module"]
    E --> A["Audit Module"]
~~~

**An event is a notification of a fact that has occurred in the business**, such as OrderPlaced, PaymentReceived, or ShipmentDispatched. It differs from a command (a request to perform an action), such as SendConfirmationEmail. An event states *what happened*; receivers decide *how to react*.

In this scope, Spring Modulith events are **Spring application events published and received within the same application process**. Using events does not automatically create a message broker, a distributed system, or guaranteed durable event delivery. Those capabilities require corresponding mechanisms and configuration.

## 2. Key Benefits

### 2.1. Reduce dependencies between modules

Without events, the Orders module might depend directly on interfaces from Notifications, Loyalty, and Audit. The more direct calls there are, the more deeply a module gets coupled to how other modules work.

When using events:

- **Publishers** only know the OrderPlaced event contract and how to publish it via ApplicationEventPublisher.
- **Listeners** only need to understand the data exposed in the event contract.
- Publishers do not need to import or call concrete service classes of the listeners.
- New modules can subscribe to OrderPlaced without modifying order-creation logic.

This protects module boundaries: **Orders owns deciding when an order is successfully created; other modules own how to handle the consequences of that event**.

Reducing dependencies does not mean eliminating all dependencies. Consuming modules still depend on the publishing module's **event contract**. Therefore, event contracts must be stable, business-meaningful, and avoid exposing internal structure.

### 2.2. Easily extend behavior without editing the originating business flow

After implementing OrderPlaced, the system can add listeners for logging, push notifications, or report updates. Each feature lives inside the module responsible for it.

For example, when adding a loyalty program:

1. The Orders module keeps publishing OrderPlaced just as before.
2. The Loyalty module adds a listener for OrderPlaced.
3. Loyalty's listener calculates and records points according to its own rules.
4. Tests for the Orders module do not need to contain loyalty point calculation logic.

This extensibility is especially valuable for **auxiliary behaviors triggered after a business event**, such as notifications, auditing, statistics, search indexing, and read-model projections.

### 2.3. Keep logic in the responsible place

Events allow describing processing flows in business language:

- OrderPlaced: an order has been created.
- PaymentCompleted: payment has succeeded.
- ShipmentHandedOver: the parcel has been handed over.

The publishing module is responsible for establishing the business fact, while listening modules enforce their own policies. This avoids concentrating decisions from multiple modules into one giant orchestrating service.

It also helps maintenance: to change how emails are sent, look in Notifications; to change point-awarding policies, look in Loyalty.

### 2.4. Separate primary processing from post-commit tasks

A common bug is sending an email or calling an external system inside the order-creation transaction. Suppose the email sends, and then the order-saving transaction rolls back: the customer receives confirmation for an order that does not exist.

Spring supports **transactional event listeners** so handling begins only after the publishing transaction commits. Spring Modulith provides the **@ApplicationModuleListener** annotation for an asynchronous listener model triggered after commit with its own transaction for listener execution.

Benefits of this approach:

- Auxiliary tasks are triggered only after the primary business action commits successfully.
- Listeners can run decoupled from the original request thread.
- Errors in a post-commit listener do not roll back the already-committed order-creation transaction.

**Note:** post-commit processing does not turn two operations into a single atomic transaction. For instance, an order may be saved successfully while email delivery fails. The application must explicitly define how to track and handle that state.

### 2.5. Provide a foundation for reliable event delivery

Spring Modulith includes the **Event Publication Registry** to track event delivery to transactional event listeners. When configured with a suitable storage mechanism, the registry records pending publications and marks them complete once listeners succeed.

If a listener fails, the publication can remain incomplete so the application can inspect or replay it according to the configured recovery/retry mechanism. This is a major advantage over merely publishing an in-memory event and ignoring processing outcomes.

However, distinguish carefully:

| Mechanism | Capability |
| --- | --- |
| Plain ApplicationEventPublisher | Publishes events inside the Spring process; by itself does not persist events durably for crash recovery. |
| Post-commit transactional listener | Prevents running auxiliary tasks when the publishing transaction rolls back. |
| Event Publication Registry with persistent store | Tracks incomplete publications and supports replay/recovery per configuration. |
| Idempotency in listeners | Prevents applying duplicate side effects when an event is processed multiple times. |

**The registry does not provide an exactly-once guarantee for external side effects.** For example, a listener might send an email successfully and crash before marking the publication complete; replay may send the email again. Operations with important side effects therefore need idempotency keys or suitable deduplication mechanisms.

### 2.6. Test and observe behavior by module

With events acting as explicit contracts, testing splits cleanly into two parts:

- **Publisher:** after the business operation, the right event type is published with the right identifiers and data.
- **Listener:** upon receiving a valid event, the consuming module performs the expected behavior, handles errors, and deduplicates per policy.

Spring Modulith supports module testing via **@ApplicationModuleTest** and inspecting published events via **PublishedEvents**. This testing style reduces the need to pull every consuming module into a publisher's test.

Events also provide natural observability points: you can log event type, orderId, listener, and processing outcome, and monitor incomplete publications, processing duration, and retry counts. Specific metrics/traces depend on the application's observability setup; defining an event alone does not automatically generate dashboards.

## 3. Example: Creating an Order and Sending Confirmation

Suppose the module structure is:

~~~text
com.example.shop
├── orders
│   ├── OrderPlaced.java                 # Module public contract
│   └── internal
│       └── OrderService.java
└── notifications
    └── internal
        └── OrderPlacedListener.java
~~~

### Step 1. Declare an immutable event

~~~java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {
}
~~~

The record expresses what happened with minimal data: **orderId** to identify the order and **occurredAt** to record the timestamp. In a Spring Modulith module, placing the event contract in an appropriate public API lets other modules reference the event without accessing internal packages.

Do not pass full JPA entity objects into events because entities carry mutable state, lazy-loading relationships, and internal implementation structure.

### Step 2. Publisher emits the event from the originating business flow

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(NewOrder request) {
        Order saved = orders.save(Order.create(request));
        UUID orderId = saved.getId();

        events.publishEvent(new OrderPlaced(orderId, Instant.now()));
        return orderId;
    }
}
~~~

**Order**, **OrderRepository**, and **NewOrder** are illustrative domain types to be defined in a real application. The key point to notice is that OrderService does not call NotificationService. It only saves the order and publishes OrderPlaced.

Here, publishEvent runs inside the order-creation transaction; when listeners actually execute depends on listener annotations and configuration. Never assume all listeners are asynchronous or post-commit: plain **@EventListener** has different semantics from **@TransactionalEventListener** and **@ApplicationModuleListener**.

### Step 3. Listener processes after the transaction commits

~~~java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    private final NotificationService notifications;

    OrderPlacedListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notifications.sendOrderConfirmation(event.orderId());
    }
}
~~~

Here, Notifications knows about OrderPlaced, whereas Orders knows nothing about OrderPlacedListener or NotificationService.

With @ApplicationModuleListener, listener handling occurs post-commit and asynchronously per Spring Modulith semantics. If sending the notification fails, log the cause, monitor failed publications, and define a retry policy; never treat publishEvent returning as proof the email was sent.

### Step 4. Adding new behavior

To award points after an order is created, the Loyalty module can add another listener for the same OrderPlaced event:

~~~java
@Component
class AwardPointsOnOrderPlaced {

    private final LoyaltyService loyalty;

    AwardPointsOnOrderPlaced(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        loyalty.awardForOrder(event.orderId());
    }
}
~~~

This snippet illustrates a listener placed in the Loyalty module (imports/package omitted). There is no need to add a LoyaltyService call to OrderService. In real operations, awardForOrder must enforce idempotency—such as a unique constraint on orderId and point-award category—to prevent awarding points twice.

## 4. Processing Flow Across Commit, Failure, and Replay

~~~mermaid
sequenceDiagram
    participant Client as Client/API
    participant Orders as Orders Module
    participant DB as Database
    participant Registry as Publication Registry
    participant Listener as Notifications Module

    Client->>Orders: placeOrder()
    Orders->>DB: Save order in transaction
    Orders->>Registry: Record publication (if configured)
    Orders->>DB: COMMIT
    Orders-->>Client: Return orderId
    DB-->>Listener: Trigger post-commit listener
    Listener->>Listener: Send confirmation / execute business logic
    alt Processing succeeds
        Listener->>Registry: Mark complete
    else Processing fails
        Note over Registry: Publication incomplete
        Registry-->>Listener: Replay per recovery/retry mechanism
    end
~~~

*This diagram illustrates the logical flow, not a fixed sequence of internal calls across every Spring Modulith version. Publication persistence and replay exist only when the Event Publication Registry and corresponding persistence/recovery are configured.*

Three scenarios to verify:

1. **Order save fails and rolls back:** post-commit listeners must not execute for that failed transaction.
2. **Order save succeeds, but listener fails:** the order already exists; the application must detect the incomplete publication and recover processing.
3. **Listener executes the side effect without confirming completion:** the event may be redelivered; the event-handling logic must prevent duplicate processing.

## 5. Comparing Direct Calls and Publishing Events

| Aspect | Direct service call | Publishing an application event |
| --- | --- | --- |
| Coupling | Caller knows the callee module's API. | Publisher only knows the event contract; receivers depend on the event. |
| Extending behavior | Typically requires modifying the existing call flow. | Independent listeners can be added for the same event. |
| Execution timing | Usually immediate within the call; can share a transaction if design permits. | Can be synchronous or post-commit/async depending on listener type. |
| Error handling | Errors can propagate directly to the caller. | Post-commit listeners need dedicated tracking, retries, and failure handling. |
| Observability | Easy to follow via normal call stacks. | Requires correlating logs/traces by event ID, business ID, and listener. |
| Consistency | Fits when immediate results and atomic guarantees are required. | Fits tasks that can run later and tolerate bounded delay. |
| Complexity | Easy to follow for short flows with clear relationships. | Requires managing event contracts, listeners, idempotency, and operations. |

**Examples of picking the right approach:**

- **Sending an email after an order is saved:** post-commit events usually fit well because sending can be retried on failure.
- **Updating search indexes or reports:** events fit if short display lag is acceptable.
- **Mandatory stock check before confirming a sale:** usually needs synchronous interaction or an explicitly designed reservation workflow; emitting a post-commit event and assuming the order succeeded can break business constraints.
- **Fetching an exchange rate immediately to quote a user:** a direct call usually fits better because the caller needs an immediate answer.

Thus, events reduce coupling when communicating **facts that happened** and modular reactions, but they do not replace all synchronous calls.

## 6. Limitations to Keep in Mind

### Events do not guarantee delivery by themselves

ApplicationEventPublisher is fundamentally an in-memory event dispatch mechanism within the application. Without a persistent publication registry, a process crash can make unfinished work hard to recover. Even with the registry, you still must configure storage, replay policies, and handling for repeatedly failing publications.

### Post-commit listeners introduce eventual consistency

For example, the Orders screen might display "Created" before the Loyalty module finishes awarding points. This is a normal consequence of asynchronous processing. APIs and UIs should represent state accurately rather than promising all auxiliary tasks finished the instant the order-creation request returned.

### Replays can cause duplicate side effects

An event can be processed multiple times during retries or crashes between applying a side effect and marking the publication complete. Operations such as awarding points, charging money, or generating records must use business keys and idempotency controls. In particular, **never treat exactly-once as an automatic property of events or the registry**.

### Business flows become distributed across listeners

Publishers have fewer dependencies, yet to understand the entire reaction to OrderPlaced, developers must find all subscribed listeners. Document events, use clear names, write integration tests, and maintain cross-module logs/traces to avoid "invisible workflows."

### Event contracts require governance

Renaming or restructuring OrderPlaced can affect all listeners. Use small, immutable payloads with stable semantics; when schema changes are necessary, evaluate compatibility and how persisted events in the publication registry will be read.

## 7. Realizing Benefits in a Production Project

| Practice | Purpose |
| --- | --- |
| Name events after past-tense business facts. | Helps publishers and listeners communicate in a shared language. |
| Publish events from the module owning the business logic. | Clarifies accountability for deciding when an event is valid. |
| Place event contracts in an appropriate public API; keep internal services in an internal package. | Protects Spring Modulith module boundaries. |
| Pass identifiers and minimal data; avoid passing JPA entities. | Reduces coupling to data structure and persistence state. |
| Use post-commit listeners for work that reacts only to successful transactions. | Prevents side effects from rolled-back transactions. |
| Configure the Event Publication Registry with appropriate storage when recovery is needed. | Tracks and handles incomplete publications after failures. |
| Design idempotency and retry policies directly at the listener. | Limits duplicate side effects and controls recurring failures. |
| Test publishers, listeners, and rollback/failure/replay scenarios. | Confirms success criteria and reliability of the event flow. |
| Monitor incomplete publications, processing times, business IDs, and listener errors. | Detects stuck events, investigates causes, and supports operational recovery. |

You can start with a small use case: **after placing an order successfully, send a confirmation email**. Separate the listener from OrderService, verify the event is consumed only after commit, intentionally inject a failure in the email service and inspect incomplete publications (when the registry is enabled), perform recovery, and verify the email is not sent twice.

## 8. Self-Check Questions

1. Why does adding a listener for OrderPlaced require fewer changes to the Orders module than calling multiple services directly?
2. What is the practical difference between a plain synchronous listener and a post-commit @ApplicationModuleListener?
3. If the order-creation transaction rolls back, should the confirmation email be sent? Which listener type should you choose?
4. If the email was sent but the publication was not marked complete, what problem can a retry cause and how do you solve it?
5. When is calling another module directly a better choice than using an event?

**Key takeaway:** Events bring the greatest value when announcing a **business fact** so multiple modules can react independently: reducing dependencies, extending behavior, and separating post-commit tasks. To realize those benefits safely in operations, combine stable event contracts, appropriate transactional listeners, the publication registry when recovery is needed, idempotency, thorough testing, and observability.
