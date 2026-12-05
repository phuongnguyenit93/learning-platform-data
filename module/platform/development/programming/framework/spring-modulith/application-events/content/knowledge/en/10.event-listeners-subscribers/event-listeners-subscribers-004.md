# Registering Listeners in Spring Modulith Application Events

## 1. What is listener registration?

In a Spring Boot application, an **event listener** is a component that receives notifications when an application event is published. With Spring Modulith, a listener also acts as a **subscriber to a business event coming from another module**: the publishing module only emits the event, while the module registering the listener handles the work belonging to its own responsibility.

For example, when the `orders` module creates an order successfully, it emits `OrderPlaced`. The `notifications` module needs to send a confirmation email, and the `loyalty` module needs to calculate points. Each module registers its own listener for `OrderPlaced` without requiring `orders` to call their services.

~~~mermaid
flowchart LR
    P["orders<br/>ApplicationEventPublisher"] --> E(("OrderPlaced"))
    E --> N["notifications<br/>@ApplicationModuleListener"]
    E --> L["loyalty<br/>@ApplicationModuleListener"]
    E --> A["audit<br/>@EventListener"]
~~~

Three steps should be distinguished:

1. **Defining the event contract:** the data type and meaning of `OrderPlaced`.
2. **Registering the listener:** having Spring discover a bean with a method handling `OrderPlaced`.
3. **Publishing the event:** the publisher calls `ApplicationEventPublisher.publishEvent(...)` so Spring infrastructure delivers it to matching listeners.

When using annotations, **registration typically means declaring a method on a Spring bean**, rather than manually calling `subscribe("OrderPlaced", callback)` or maintaining a listener list inside `OrderService`.

This lesson belongs to the **Listeners and subscribers** chapter of `SPRING_MODULITH_APPLICATION_EVENTS` and focuses on proper listener registration, selecting annotations based on transactions, protecting module boundaries, and the requirements for reliable reception, retries, testing, and observability.

## 2. How does Spring discover and wire listeners?

With annotation-based registration, Spring handles two distinct responsibilities:

- **Bean registration:** creating a bean in the `ApplicationContext` via component scanning or `@Bean` declarations.
- **Event listener registration:** Spring's event annotation processing mechanism detects `@EventListener` (and corresponding) methods on beans and registers matching methods to be invoked when an event is published.

~~~mermaid
sequenceDiagram
    autonumber
    participant Boot as Spring Boot
    participant Ctx as ApplicationContext
    participant Listener as OrderPlacedListener Bean
    participant Publisher as OrderService

    Boot->>Ctx: Initialize context, scan configuration
    Ctx->>Listener: Instantiate bean
    Ctx->>Ctx: Detect listener-annotated methods
    Publisher->>Ctx: publishEvent(new OrderPlaced(...))
    Ctx-->>Listener: Deliver event per type and listener policy
~~~

If a class has `@EventListener` but **does not become a Spring bean**, that method will normally not be registered as a listener by Spring. Likewise, if the bean lies outside component-scan scope and is not imported via configuration, Spring will not discover it.

Basic example:

~~~java
package com.acme.shop.audit.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderAuditListener {

    @EventListener
    void on(OrderPlaced event) {
        System.out.println("Placed order: " + event.orderId());
    }
}
~~~

`@Component` makes the class a bean candidate; `@EventListener` marks the event-handling method. The parameter type `OrderPlaced` tells Spring which event type to handle.

**Note:** the example above uses a plain `@EventListener`. Under default configuration, this method is invoked **synchronously on publish**, potentially before the order-creation transaction commits. This is not yet the ideal choice for post-commit email sending.

## 3. Placing listeners in the module owning the reaction behavior

Suppose the application organizes packages by business domain:

~~~text
com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderService.java
│       └── OrderRepository.java
├── notifications/
│   ├── package-info.java
│   └── internal/
│       ├── OrderConfirmationListener.java
│       └── ConfirmationSender.java
├── loyalty/
│   ├── package-info.java
│   └── internal/
│       └── AwardPointsListener.java
└── audit/
    └── internal/
        └── OrderAuditListener.java
~~~

Under default module detection, `orders`, `notifications`, `loyalty`, and `audit` are application modules. The `orders` module **owns the `OrderPlaced` fact**, so the event contract belongs to `orders`'s API. The `notifications` module **owns sending notifications**, so the email-sending listener lives inside `notifications`.

Event-receiving modules should only import the **public contract**; do not access `orders.internal.OrderRepository` to arbitrarily read or mutate internal data.

To expose `orders.events` as a named interface:

~~~java
// com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

To restrict the dependencies the `notifications` module is allowed to use:

~~~java
// com/acme/shop/notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.notifications;
~~~

Here `allowedDependencies` specifies that **the notifications module is allowed to depend on the events named interface of orders**. It **does not register the listener automatically**; registration still comes from the Spring bean and listener annotation.

If the event is placed directly in the `orders` root package (the module's default API), `@NamedInterface` is not required just to use that event type. Organizing `orders.events` is helpful when a module has multiple API groups and wants explicit access control.

## 4. Designing the event contract for listeners to consume

An event does not need to extend `ApplicationEvent`. A Java record holding immutable data can serve as a Spring application event:

~~~java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
~~~

The fields in the example play these roles:

| Field | Meaning | Why listeners need it |
| --- | --- | --- |
| `eventId` | Identifies **this occurrence** of the event. | Tracing, reconciliation, preventing duplicate processing on replay. |
| `orderId` | Identifies the created order. | Links downstream work to the order. |
| `occurredAt` | Timestamp when the business event occurred. | Historical data, measuring processing latency. |

`eventId` and `occurredAt` are design choices, **not mandatory requirements of `ApplicationEventPublisher`**. A minimal event `record OrderPlaced(UUID orderId) {}` is also valid. However, when using an event publication registry, retries, or tracking multiple consumers, a stable `eventId` is usually very useful.

Avoid using mutable JPA entities as event payloads. Asynchronous listeners may run after the order-creation transaction, when entities are detached or data has changed. If you need names and prices finalized at checkout, design an immutable snapshot inside the event rather than having the listener reach into internal data or read current prices.

## 5. Publisher emitting events from the orders module

The business method can emit the event after establishing valid state:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(PlaceOrderCommand request) {
        Order order = Order.create(request);
        Order persisted = orders.save(order);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                persisted.getId(),
                clock.instant()
        ));
        return persisted.getId();
    }
}
~~~

`OrderRepository`, `Order`, and `PlaceOrderCommand` are illustrative domain types to be defined in a real application. The example also requires a `Clock` bean and assumes a stable ID exists after saving the entity.

Key point: `OrderService` does not import or call `OrderConfirmationListener`. The publisher only knows `ApplicationEventPublisher` and its own module's event contract. Adding a new consumer does not require modifying the publish call.

With `@Transactional`, order creation happens inside a transaction. When using a **post-commit** listener, the listener reacts only if that transaction commits successfully. However, `publishEvent(...)` **does not force every listener to run after commit**: the annotation on each listener determines its behavior.

## 6. Approach 1 — Registering with `@EventListener`

This is Spring Framework's foundational API:

~~~java
package com.acme.shop.audit.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class LogOrderPlaced {

    @EventListener
    void on(OrderPlaced event) {
        System.out.printf(
                "Order %s placed at %s%n",
                event.orderId(),
                event.occurredAt()
        );
    }
}
~~~

Once this Spring bean is registered in the `ApplicationContext`, the listener can receive `OrderPlaced` published by the application.

### Characteristics of `@EventListener`

- Under default configuration, the listener runs **synchronously in the event-publishing flow**.
- If the publisher is inside a transaction, the listener may execute **before the transaction commits**.
- Exceptions from a standard synchronous listener can propagate back to the publisher, causing the business method to fail and the transaction to roll back.
- Slow processing can increase the latency of the publisher call.
- `@Async` can be added when appropriate async processing is configured, though **`@Async` does not bring after-commit semantics**.

Therefore, `@EventListener` is typically suited for short internal reactions that need to run immediately and have a clearly designed error relationship with the publisher. For sending emails or calling external systems only valid after the order is persisted, consider transaction-bound listeners.

### Can a listener handle multiple event types?

You can declare multiple methods, each taking one event type:

~~~java
@Component
class OrderAuditListener {

    @EventListener
    void onPlaced(OrderPlaced event) {
        // Audit order creation.
    }

    @EventListener
    void onCancelled(OrderCancelled event) {
        // Audit order cancellation.
    }
}
~~~

`OrderCancelled` is another contract published by the orders module; this snippet illustrates registering multiple event types on one bean. There is no need for `instanceof` or manual string-based dispatching when concrete-parameter handler methods work.

## 7. Approach 2 — Registering with `@TransactionalEventListener`

If a listener must only run when the order-creation transaction **commits successfully**, Spring Framework provides `@TransactionalEventListener`:

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class SendOrderConfirmationAfterCommit {

    private final ConfirmationSender sender;

    SendOrderConfirmationAfterCommit(ConfirmationSender sender) {
        this.sender = sender;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        sender.sendForOrder(event.orderId());
    }
}
~~~

In this example, the listener is not triggered in the `AFTER_COMMIT` phase if the publishing transaction rolls back. **`AFTER_COMMIT` is the default phase** of `@TransactionalEventListener`; writing it explicitly clarifies intent for readers.

Other phases include `BEFORE_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`. Choose the phase based on task semantics; not every event needs the same phase.

### Is a transaction required when publishing?

By default, **yes** for `@TransactionalEventListener`. If an event is published with no active transaction, transactional listeners **are not triggered** under default behavior. You can configure `fallbackExecution = true` when there is a clear reason, though that also changes the expectation that the listener waits for a commit.

Risky example:

~~~java
// If the calling method has no active transaction,
// a @TransactionalEventListener does not run by default.
events.publishEvent(new OrderPlaced(
        UUID.randomUUID(), orderId, Instant.now()
));
~~~

When testing post-commit listeners, verify the publisher's actual transaction. Placing `@Transactional` on a method called via **intra-object self-invocation** may bypass the transaction proxy under standard AOP; merely seeing the annotation in source code is not enough.

### Writing to the DB inside a post-commit listener

`AFTER_COMMIT` means the publishing transaction **has already committed**. Do not assume the listener automatically gets a fresh write transaction. When a listener needs to persist data, provide an explicit new transaction, such as calling another service annotated with `@Transactional(propagation = REQUIRES_NEW)`.

~~~java
@Service
class NotificationDeliveryService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordDelivery(UUID orderId) {
        // Record notification delivery status in a new transaction.
    }
}
~~~

The snippet requires importing `Service`, `Transactional`, `Propagation`, `UUID`, and the corresponding repository. `REQUIRES_NEW` helps when an independent transaction is needed, though it does not make an external email side effect atomic with the database.

## 8. Approach 3 — Registering with `@ApplicationModuleListener`

Spring Modulith provides `@ApplicationModuleListener` for event communication between application modules.

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmationListener {

    private final ConfirmationSender sender;

    OrderConfirmationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendForOrder(event.eventId(), event.orderId());
    }
}
~~~

`ConfirmationSender` is an internal service of the notifications module whose implementation must be provided in a real application.

In Spring Modulith, `@ApplicationModuleListener` is an annotation combining three core semantics:

- **Transactional event listener:** reacts after commit of the publishing transaction.
- **Asynchronous execution:** processes asynchronously, decoupled from the order-creation request.
- **Dedicated transaction:** uses a dedicated transaction for the listener (via the annotation's transaction configuration, with `REQUIRES_NEW` propagation).

The benefit is that the notifications module can handle sending notifications without forcing the order-creation transaction to wait for email delivery. If the listener fails after the orders transaction has committed, that failure **does not roll back the committed order**.

However, `@ApplicationModuleListener` **does not automatically guarantee successful delivery or exactly-once side-effect execution**. Persisting publications, replays, and idempotency require infrastructure and explicit design covered in subsequent sections.

### One event, multiple independent listeners

The loyalty module can subscribe to the same `OrderPlaced`:

~~~java
package com.acme.shop.loyalty.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class AwardPointsListener {

    private final LoyaltyService loyalty;

    AwardPointsListener(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        loyalty.awardForOrder(event.eventId(), event.orderId());
    }
}
~~~

Both `OrderConfirmationListener` and `AwardPointsListener` receive `OrderPlaced`, yet you must not assume they run **in a fixed order**. If loyalty may only award points after another business step completes, model that dependency with a proper event or state orchestration rather than relying on execution order between two asynchronous listeners.

## 9. Comparing the three listener registration styles

| Aspect | `@EventListener` | `@TransactionalEventListener` | `@ApplicationModuleListener` |
| --- | --- | --- | --- |
| Foundation | Spring Framework | Spring Framework | Spring Modulith |
| Transaction requirement | Optional | Required by default | Designed for post-commit transactions |
| Execution timing | Typically immediately on publish | Defaults to `AFTER_COMMIT` | After commit |
| Asynchronous | Not by default; configurable separately | Not async just from this annotation | Has async semantics |
| New transaction for work | Not by default | Not by default | Has a dedicated transaction |
| Good fit | Short, synchronous reactions | Work bound to a transaction phase | Post-processing cross-module communication |
| Common pitfall | Assuming it is always after commit | Publishing outside a transaction and missing events | Assuming exactly-once side effects |

This summarizes typical behavior in Spring Boot/Spring Modulith. Exact outcomes depend on Spring transaction, asynchronous execution, event multicaster, and related infrastructure configuration.

**Do not place `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener` together on the same handler.** Choose the annotation matching your desired timing and execution model, then verify with transaction tests.

## 10. `@Component` and `@Bean`: two ways to create a listener bean

For a listener annotation to take effect, the object containing the method must be managed by Spring.

### Approach A. Component scanning

~~~java
@Component
class OrderConfirmationListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Post-commit processing.
    }
}
~~~

If the bean resides in a scanned package with satisfied dependencies, Spring creates the bean and registers the listener. This is usually the cleanest approach.

### Approach B. Explicit registration with `@Bean`

When you want explicit control over object instantiation or dependency wiring, declare the bean via `@Configuration`:

~~~java
package com.acme.shop.notifications.internal;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class NotificationConfiguration {

    @Bean
    OrderConfirmationListener orderConfirmationListener(
            ConfirmationSender sender
    ) {
        return new OrderConfirmationListener(sender);
    }
}
~~~

In approach B, `OrderConfirmationListener` still holds the listener-annotated method but **does not need `@Component`**. Pick one registration mechanism per bean to avoid accidentally creating **two instances of the same listener**, which causes duplicate execution.

Approach B assumes `OrderConfirmationListener` is in the same package and has a constructor accepting `ConfirmationSender`. When combining examples, keep one actual bean-creation mechanism rather than copying both A and B and enabling them simultaneously.

### Do not instantiate listeners with `new` inside the publisher

~~~java
// Incorrect for Spring-bean listener registration:
OrderConfirmationListener listener =
        new OrderConfirmationListener(sender);
events.publishEvent(event);
~~~

If a manually instantiated object is not registered in the `ApplicationContext`, Spring will not automatically treat it as a subscriber. Decoupling the publisher from consumer instantiation is a core benefit of application events.

## 11. Matching event types and method configuration

In the simplest form, **the method's parameter type** determines which event type the listener receives:

~~~java
@EventListener
void on(OrderPlaced event) {
    // Receives OrderPlaced.
}
~~~

You can declare the event type in the annotation, though when a concrete parameter is already present, that is usually unnecessary:

~~~java
@EventListener(classes = OrderPlaced.class)
void onOrderPlaced() {
    // Triggered for OrderPlaced without receiving the payload.
}
~~~

A parameterless signature fits when the listener only needs to know an event occurred. When processing needs `orderId`, use a method explicitly taking `OrderPlaced`.

**Options to understand accurately:**

- `@EventListener(condition = "...")` filters using a SpEL expression over event data. If false, the listener is skipped by design.
- Event inheritance or implementing a supertype can cause dispatch to listeners registered for the supertype; do not assume exact class-name matching in every situation.
- `@Order` can influence the order of synchronous listeners within the dispatching mechanism, but **does not guarantee completion order** across asynchronous listeners.
- For Spring AOP-proxied beans, ensure the listener method is accessible and usable through the proxy. Avoid `private` methods, self-invocation, or incompatible bean/proxy types when expecting transaction/async behavior.

For cross-module communication, a clear method such as `on(OrderPlaced event)` is much easier to read and test than a generic listener taking `Object` and branching manually.

## 12. Transaction lifecycle when a listener is registered

Consider the order example:

~~~mermaid
sequenceDiagram
    autonumber
    participant Client as Client
    participant Order as orders / publisher
    participant DB as Orders DB
    participant Event as Spring event infrastructure
    participant Notify as notifications / listener
    participant Loyalty as loyalty / listener

    Client->>Order: placeOrder()
    Order->>DB: Save order in transaction
    Order->>Event: publishEvent(OrderPlaced)
    alt Transaction COMMIT
        Order->>DB: COMMIT
        Event-->>Notify: Trigger post-commit listener
        Event-->>Loyalty: Trigger post-commit listener
        Notify->>Notify: Send confirmation
        Loyalty->>Loyalty: Award points
    else Transaction ROLLBACK
        Order->>DB: ROLLBACK
        Note over Notify,Loyalty: Do not trigger AFTER_COMMIT listeners
    end
~~~

The diagram illustrates **trigger conditions**, not exact callback timing relative to the HTTP response or execution order between notifications and loyalty.

If both listeners use `@ApplicationModuleListener`, any of these outcomes can happen after orders commits:

- Notifications succeeds, loyalty succeeds.
- Notifications fails, loyalty succeeds.
- Notifications succeeds, loyalty fails.
- Both experience downstream errors.

Because each consumer owns its own responsibility, **publisher success does not mean all subscribers have completed**. Registering listeners must be paired with result observability and recovery policies.

## 13. How does the Event Publication Registry support listeners?

Spring Modulith provides the **Event Publication Registry** to track event delivery to **transactional event listeners**. When an appropriate storage integration is configured, the registry records pending publications and marks each consumer complete once its listener succeeds.

This is especially important when listeners are registered as post-commit and asynchronous:

~~~text
orders commits OrderPlaced
    ├── notifications.on(OrderPlaced): FAILED
    └── loyalty.on(OrderPlaced): COMPLETED
~~~

If notifications fails, the system needs to know one publication remains incomplete. With persistence and an appropriate recovery/republication mechanism configured, the incomplete publication can be reprocessed without cancelling the already-committed order.

Distinguish the guarantee levels:

| Component | Can provide | Does not guarantee by itself |
| --- | --- | --- |
| Bean with `@EventListener` | Registers a handler inside the context. | Durable event persistence or redelivery after failure. |
| `@TransactionalEventListener` | Binds execution to a transaction phase. | A new transaction or automatic retries for all failures. |
| `@ApplicationModuleListener` | Post-commit, asynchronous execution in a dedicated transaction. | Side effects executing exactly once. |
| Event Publication Registry with storage | Tracks incomplete/completed publications and supports recovery. | Automatic replay across every setup without an appropriate recovery mechanism. |
| Consumer idempotency | Prevents duplicate side effects using an appropriate key. | Turning external email/broker/DB systems into a single shared transaction. |

**Never treat `publishEvent()` returning as proof that listeners finished.** With publishers and consumers running in separate transactions, outcomes must be verified at the actual processing boundary.

### Listener identity also needs to stay stable

When publications are persisted for replay, handle changes to bean names, method names, or event types carefully. Depending on the infrastructure and version, listener-related identifiers can be used to identify pending publications. Renaming or refactoring a listener while incomplete publications exist should be tested against actual persistence before deployment.

## 14. Retries and idempotency at the subscriber

A typical failure window:

1. `orders` commits `OrderPlaced(eventId = E-1)`.
2. The notifications listener sends the email successfully.
3. The application stops before recording listener completion.
4. The incomplete publication is republished.
5. The notifications listener receives the same `E-1` a second time.

If the listener simply calls `sendEmail()` every time, the customer may receive duplicate emails. The solution is **idempotency**: recognizing an already-applied side effect using a stable key such as `(consumerName, eventId)` or `(orderId, notificationType)`.

Example tracking table:

~~~sql
CREATE TABLE consumed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(36) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

If the side effect updates data in **the same database**, placing the `consumed_events` insert and the business change in one transaction works well. Use unique constraints and atomic concurrency handling instead of separate `exists` checks followed by `insert` across threads.

For external emails, webhooks, or payments, the database transaction **does not cover** external side effects. If you mark processed before sending the email and sending fails, a skipped retry causes a lost notification. Design delivery/reconciliation mechanisms, leverage external idempotency keys where available, or accept and handle at-least-once semantics according to business needs.

**Successfully registering a listener only ensures there is a receiver; handling redelivery safely is a separate responsibility.**

## 15. Reasons a listener is not invoked

If an event is published yet the handler never runs, check in order:

| Symptom | Likely cause | How to verify |
| --- | --- | --- |
| Handler is never called. | Listener class is not a Spring bean or is outside component scan. | Check context, `@Component` or `@Bean`, and package location. |
| `@EventListener` does not run. | Event was published in a different `ApplicationContext` or event type mismatch. | Check publishing/receiving contexts, actual event class, and method signature. |
| `@TransactionalEventListener` does not run. | Publisher has no active transaction; no fallback by default. | Check transaction boundary, self-invocation, and `fallbackExecution`. |
| Listener runs only on commit, not rollback. | Handler is registered for the `AFTER_COMMIT` phase. | This may be intended behavior; test rollback separately. |
| Handler runs but failures surface on an async thread. | `@ApplicationModuleListener` or `@Async` runs off the publisher thread. | Check exception logs, registry/recovery, and executor. |
| Same event handled twice. | Two listener beans, two handlers, or publication redelivery. | Check bean registration, `eventId`, and retry/idempotency logic. |
| Some specific events are missed. | A `condition` filter exists or the listener takes a different type. | Verify SpEL condition and parameter/annotation types. |
| Old publications fail to deserialize after deploy. | Event schema/class/package or serializer changed. | Inspect persisted events, compatibility, and listener support. |
| AOP proxy registration behaves unexpectedly. | Method is not accessible via proxy/adapter. | Check proxy mode, visibility, and annotation placement. |

For post-commit listeners, do not just check "is `@Transactional` in the source code"—confirm **a transaction is actually active at publish time**.

### `@Transactional` self-invocation trap

~~~java
@Service
class OrderFacade {

    void handleRequest() {
        createOrder(); // Intra-object self-invocation.
    }

    @Transactional
    void createOrder() {
        // May bypass the transaction proxy under default AOP mechanics.
    }
}
~~~

Under Spring's standard proxy configuration, this internal call does not trigger the `@Transactional` interceptor. If the publisher emits an event along that path, transactional listeners may not receive the event as expected. Structure transaction boundaries across beans/methods invoked through the proper proxy or use explicit transaction mechanisms.

## 16. Listener ordering, errors, and performance

### Synchronous listeners

When there are multiple synchronous `@EventListener` methods, execution time and errors of each listener can affect the publisher call. `@Order` can adjust dispatch order where appropriate, though it should not be relied on as a long-term business orchestration solution.

### Asynchronous listeners

With `@ApplicationModuleListener`, consumers can run concurrently; they must not be assumed to execute in registration order or source-file order. Any failing listener must be monitored and recovered independently.

If notifications must wait for payment processing to finish, listen to an event representing **payment completed** or build an explicit state-coordination workflow. Never let `notifications` rely on assuming a `payments` listener always runs first.

### Keep listeners bounded in scope

A listener should have crisp responsibility boundaries:

- Handle a single business task belonging to its module.
- Access another module's public API only when justified.
- Enforce sensible timeouts and error handling for dependent services.
- Log and track status by `eventId`, `orderId`, and consumer.
- Tolerate retries/replays under the published policy.
- Avoid holding database transactions open during external calls whenever avoidable.

Asynchronous listeners also consume executor resources; under high load, configure bounds, monitor queues, and evaluate scaling needs. Listener annotations do not solve backpressure on their own.

## 17. Testing listener registration

The goal of testing is proving **Spring actually discovers the bean, wires the handler, honors transactions, and delivers the right event types**.

### 17.1. Testing that the publisher emits the right event

Spring Modulith supports `@ApplicationModuleTest` and `PublishedEvents` to inspect events published during a module test.

Illustrative example:

~~~java
@ApplicationModuleTest
class OrderModuleTests {

    @Autowired
    OrderService orderService;

    @Test
    void publishesOrderPlaced(PublishedEvents published) {
        var request = OrderTestFixtures.validOrder();
        UUID orderId = orderService.placeOrder(request);

        assertThat(published.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
    }
}
~~~

The example needs JUnit, AssertJ, `@Autowired`, Spring Modulith testing APIs, and a project-defined `OrderTestFixtures` helper. `PublishedEvents` verifies **the event was published**; it does not by itself prove asynchronous listeners finished.

### 17.2. Testing listener discovery in the context

A real integration test should boot a Spring context containing the `OrderConfirmationListener` bean, publish a test `OrderPlaced`, and assert the side effect on `ConfirmationSender` or consumer state.

For synchronous `@EventListener`, outcomes can be checked right after publishing under suitable conditions. For `@ApplicationModuleListener`, wait deterministically on a condition (such as via async testing tools) and ensure the publishing transaction committed.

**Do not call `new OrderConfirmationListener(...).on(event)` directly and treat it as proof that Spring registered the listener.** That only tests method logic while bypassing component scanning and event infrastructure.

### 17.3. Testing commit and rollback

Key scenario:

1. Publisher opens a transaction, saves the order, publishes `OrderPlaced`, and commits.
2. `@ApplicationModuleListener` processes after commit.
3. Publisher opens another transaction, publishes, and rolls back.
4. Post-commit listener **does not process** the rolled-back publication.

When setting up test transactions, beware that test-framework transaction annotations often roll back at the end of the test. If a test both publishes and waits for an after-commit listener while the test transaction has not committed yet, the listener has no condition to trigger. Commit explicitly or let the business flow manage a real transaction in the test.

### 17.4. Testing failures and replays

When the Event Publication Registry is configured with persistence and recovery:

- Intentionally trigger an error in the listener.
- Verify the corresponding publication remains incomplete.
- Trigger the application's recovery mechanism.
- Verify the listener reprocesses and marks completion.
- Replay the same `eventId` to prove side effects are not duplicated.

These tests require the corresponding storage and configuration; unit tests mocking the publisher cannot validate crash recovery.

### 17.5. Checking module boundaries

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTest {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Architecture tests detect listeners importing internal classes of other modules or introducing undeclared dependencies. `ApplicationModules.verify()` does not test full event-handling logic or prove delivery reliability; that belongs to behavioral and operational tests.

## 18. Observing the system with multiple registered listeners

When a user reports "order created but no email received", you must distinguish whether the listener **was not registered**, **was never triggered**, **is still pending**, or **ran and its side effect failed**.

A useful observability set:

| Signal | Meaning |
| --- | --- |
| `eventType`, `eventId` | Identifies the event being tracked. |
| `publisherModule`, `consumerModule` | Shows which modules published/received. |
| `listenerName` | Pinpoints the specific handling listener. |
| `publishedAt`, `startedAt`, `finishedAt` | Measures queue wait time and execution duration. |
| `publicationStatus` | Shows incomplete vs. completed publication when using a registry. |
| `attempt`, `errorCategory` | Diagnoses retries and recurring errors. |
| `executorQueueDepth` if available | Tracks asynchronous processing load. |

Example **application-designed** log output, not default Spring Modulith output:

~~~text
event=OrderPlaced id=E-101 listener=notifications status=STARTED
event=OrderPlaced id=E-101 listener=notifications status=FAILED reason=MAIL_TIMEOUT
event=OrderPlaced id=E-101 listener=loyalty status=COMPLETED
event=OrderPlaced id=E-101 listener=notifications status=COMPLETED attempt=2
~~~

Avoid logging full events containing sensitive data. When using the Event Publication Registry, monitor long-lived incomplete publications to catch stuck subscribers instead of relying solely on `publishEvent` logs.

## 19. Workflow for choosing and registering a listener

~~~mermaid
flowchart TD
    A["Have a business event needing a reaction"] --> B{"Is the reaction only valid after transaction commit?"}
    B -->|"No"| C["Consider synchronous @EventListener"]
    B -->|"Yes"| D{"Want post-commit and async module handling?"}
    D -->|"Yes"| E["@ApplicationModuleListener"]
    D -->|"No or need a specific phase"| F["@TransactionalEventListener"]
    C --> G["Create Spring bean and register typed handler"]
    E --> G
    F --> G
    G --> H["Test bean discovery, publish, commit/rollback"]
    H --> I{"Need recovery for failed work?"}
    I -->|"Yes"| J["Configure registry/storage/recovery and idempotency"]
    I -->|"No"| K["Observe errors and acceptable bounds"]
    J --> L["Verify delivery/replay in a realistic environment"]
    K --> L
~~~

This workflow is a decision aid. In practice, whether dedicated transactions, async executors, a registry, and retries are needed depends on side-effect criticality and deployment architecture.

## 20. Practice exercise

Build three modules `orders`, `notifications`, and `loyalty` with these requirements:

1. Module `orders` exposes event contract `OrderPlaced(eventId, orderId, occurredAt)` in its public API.
2. `OrderService.placeOrder()` is transactional, saves the order, and publishes `OrderPlaced`.
3. Module `notifications` registers an `@ApplicationModuleListener` to send confirmation after commit.
4. Module `loyalty` registers another `@ApplicationModuleListener` to award points.
5. Use `@NamedInterface("events")` and `allowedDependencies = "orders::events"` so listeners cannot access `orders.internal`.
6. Write tests verifying the Spring context registers both handlers and both process a valid `OrderPlaced`.
7. Trigger a transaction rollback after publish; confirm neither after-commit handler causes side effects.
8. Inject a transient error in notifications; with an Event Publication Registry configured with storage and recovery, inspect publication status and trigger republication.
9. Verify redelivering the same `eventId` does not send two emails or award points twice.
10. Observe separate logs/metrics per listener and confirm nothing relies on completion order between notifications and loyalty.

**Self-check questions:** Why can adding `@ApplicationModuleListener` to a non-Spring-bean class still fail to create a subscriber? If the publisher has no transaction, what does `@TransactionalEventListener` do by default? Why is `@Order` insufficient for coordinating asynchronous listeners? How do the registry and idempotency solve two different problems?

**Key takeaway:** Registering a listener in Spring Modulith means creating a **Spring bean with a method handling the right event type and right transaction semantics**. `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener` serve different scenarios; choosing the right annotation keeps module communication clean and business boundaries intact. For production reliability, verify bean registration, transactions, rollbacks, publication tracking, recovery, idempotency, and observability.
