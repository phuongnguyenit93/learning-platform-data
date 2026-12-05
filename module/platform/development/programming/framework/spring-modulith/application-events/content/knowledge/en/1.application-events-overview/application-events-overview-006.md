# Events and Messages in Spring Modulith

When splitting a Spring Boot application into **application modules** with Spring Modulith, each module should own a clear business scope. A change in one module sometimes needs to trigger work in another: once an order is created, send a confirmation email, update sales metrics, or initiate fulfillment. If the ordering module directly calls every remaining service, dependencies grow and changing individual modules becomes difficult.

**Events** and **messages** represent that communication from two different perspectives: *what happened in the business* and *how that information is transported*. In Spring Modulith, this distinction is especially important because modules can communicate using application events **within the same Java process**, and only later consider forwarding events to a message broker.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish between **domain event**, **application event**, **integration event**, **message**, and **command**.
- Explain why Spring Modulith commonly uses events to reduce direct dependencies between modules.
- Create an immutable event, publish it via `ApplicationEventPublisher`, and consume it with a listener in another module.
- Distinguish between when an event is published and when a listener runs, especially with transactions.
- Identify the boundary between in-process event dispatch, publishing messages to a broker, and guaranteeing reliable event delivery.
- Choose a communication mechanism suited to business consistency, error handling, and latency requirements.

## 2. Event: A Fact That Has Happened

An **Event** describes something that has happened and matters to the system. Events are typically named using past-tense verbs: `OrderPlaced`, `PaymentCaptured`, `InventoryReserved`.

For example, after the `ordering` module records a valid order, it can publish:

~~~java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID orderId,
        Instant occurredAt
) {}
~~~

`OrderPlaced` is **a plain Java record**—it does not need to extend `ApplicationEvent` or implement any Spring-specific interface. The two fields `orderId` and `occurredAt` convey *which order* and *when the business recorded the event*. Using a record keeps event data structurally immutable and clearly expresses the contract between modules.

A good event has these traits:

1. **Describes an outcome that has happened**, rather than ordering receivers to perform an action.
2. **Carries business meaning:** receivers understand the event without knowing the publisher's internal workflow.
3. **Has a clear data contract:** names, types, field semantics, and version changes are governed.
4. **Does not carry managed JPA entities** or depend on the publisher's session/lazy loading; prefer IDs and minimal plain data needed.

Note: an event *created in code* does not automatically mean the business transaction *has committed successfully*. When listeners run depends on the listener registration mechanism, explained next.

### Domain event vs. application event

These two terms answer different questions:

| Concept | Focus | Example |
| --- | --- | --- |
| **Domain event** | Meaningful occurrence in the domain model; reflects a business state change | `OrderPlaced`, `PaymentFailed` |
| **Application event** | Mechanism for publishing/receiving events inside a Spring application | Calling `ApplicationEventPublisher.publishEvent(orderPlaced)` |
| **Integration event** | Event contract intended for external systems or services, with independent compatibility/versioning requirements | `commerce.order-placed.v1` sent to the shipping system |

An object such as `OrderPlaced` can **both be a domain event semantically and serve as the payload Spring dispatches as an application event**. When external integration is needed, the same business fact can be mapped to an integration event with its own format and publishing policy. There is no need to treat these three labels as three mandatory separate class hierarchies.

## 3. Message: A Unit of Data Transferred Over a Channel

A **Message** is a unit of data transferred between components or systems. A message typically consists of:

- **Payload:** the core data, such as the contents of `OrderPlaced`.
- **Metadata/headers:** identifiers, event type, version, correlation ID, creation timestamp, routing or tracing info depending on infrastructure.
- **Transport context:** channel, queue, topic, protocol, or acknowledgment mechanism.

An *illustrative* JSON message sent to an external system:

~~~json
{
  "eventId": "98f7bc42-9f77-49bd-8a73-b5f05f45f6a8",
  "eventType": "order.placed.v1",
  "occurredAt": "2026-11-25T08:00:00Z",
  "correlationId": "checkout-42",
  "payload": {
    "orderId": "e01d1a86-9a4b-4745-b03d-13d22def0df6"
  }
}
~~~

This is an **illustrative application-defined envelope**, not a default JSON layout generated automatically by Spring Modulith. `eventId` should stay stable for the same occurrence on replays so receivers can deduplicate.

In the Spring ecosystem, `org.springframework.messaging.Message<T>` is an abstraction comprising a payload and headers. However, **not every Spring application event is a `Message<T>`**, and calling `ApplicationEventPublisher.publishEvent(...)` **does not automatically send a message to Kafka, RabbitMQ, or an external system**. Forwarding to a broker requires an externalization mechanism or separately configured adapter/producer.

### How do event, message, and command differ?

| Criterion | Event | Message | Command |
| --- | --- | --- | --- |
| Primary question | What happened? | In what form is data transported? | What action must be performed? |
| Example | `OrderPlaced` | A message carrying `OrderPlaced` and headers | `ReserveInventory` |
| Meaning | Announces a past fact | Packages/transports data | Requests a party to process |
| Receiver | Usually multiple interested parties possible | Depends on channel and routing model | Usually a specific accountable party |
| Expected outcome | Publisher need not specify each reaction | Depends on payload and protocol | Success, failure, or request result |

**An event can be a message's payload; a message can carry an event, a command, or other data.** Therefore, the two terms are not synonymous. For instance, `OrderPlaced` is an event, whereas the message published onto the `orders.events` topic is the transport wrapper for that event.

## 4. Why Does Spring Modulith Use Application Events Between Modules?

Suppose an application has `ordering`, `notification`, and `analytics` modules. If the ordering service calls both `NotificationService` and `AnalyticsService` directly, the `ordering` module must know about and depend on the other two modules.

With events, `ordering` only publishes the event per a shared contract. Each consuming module decides independently whether to handle it.

~~~mermaid
flowchart LR
    O["ordering<br/>Save order"] --> P["ApplicationEventPublisher<br/>OrderPlaced"]
    P --> N["notification<br/>Send email"]
    P --> A["analytics<br/>Update stats"]
    P --> F["fulfillment<br/>Start shipping"]
~~~

The arrows represent **event-driven information flow**, not an implication that all three listeners run concurrently or that delivery is durably persisted. Actual execution depends on listener type and runtime configuration.

Key benefits:

- **Reduced coupling on the publisher side:** add a module listening to `OrderPlaced` without modifying order-placement logic.
- **Preserved responsibility boundaries:** `ordering` does not need to know how emails are sent, reports aggregated, or shipments initialized.
- **Reactive extensibility:** multiple independent listeners can subscribe to the same event.
- **Fits modular monolith applications:** modules remain architecturally separated while running inside one Spring Boot application.

However, events **do not erase all dependencies**. Consuming modules still depend on the **event contract** exposed by the publishing module. Changing field names or meanings arbitrarily can still break listeners. Nor do events inherently provide fault tolerance or process isolation like a message broker.

## 5. Example: Publishing and Consuming Events Within One Application

Suppose the source layout is structured as follows:

~~~text
com.example.shop
├── ordering/
│   ├── OrderPlaced.java             # Public event contract
│   └── internal/
│       ├── OrderingService.java
│       └── OrderRepository.java
├── notification/
│   └── OrderNotificationListener.java
└── analytics/
    └── OrderAnalyticsListener.java
~~~

In Spring Modulith's default module layout, **a module's root package is the API visible to other modules**, while `internal` holds internal implementation. Exposing `OrderPlaced` in `ordering` lets `notification` depend only on the event contract instead of importing `OrderingService` or internal repositories.

### Step 1: Source module publishes the event

~~~java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderPlaced;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderingService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderingService(
            OrderRepository orders,
            ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public UUID placeOrder(OrderDraft draft) {
        // Illustrative example assuming the repository returns the newly saved order ID.
        UUID orderId = orders.save(draft);

        events.publishEvent(new OrderPlaced(orderId, Instant.now()));

        return orderId;
    }
}
~~~

`OrderDraft` and `OrderRepository` are assumed business types in `ordering`; this code focuses on event communication. `ApplicationEventPublisher` accepts a plain object and does not require `OrderPlaced` to extend any Spring class.

Key insight: `publishEvent(...)` is called **inside the `placeOrder` transaction**. With a plain synchronous listener, the reaction can start *right at publish time*, before the transaction ends. Thus, the name `OrderPlaced` alone does not guarantee every receiver sees a committed order.

### Step 2: Another module listens post-commit

~~~java
package com.example.shop.notification;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final ConfirmationSender sender;

    OrderNotificationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        sender.sendConfirmation(event.orderId());
    }
}
~~~

`ConfirmationSender` is a notification gateway managed by the `notification` module. The listener never calls back into `ordering.internal`.

In Spring Modulith, `@ApplicationModuleListener` is a convenience annotation combining **post-commit transactional event listener semantics**, **asynchronous execution** (when `@Async` infrastructure is enabled), and **a new transaction with `REQUIRES_NEW`** for listener execution. It is therefore suited for reactions that run after the source business state is confirmed, such as recording email dispatch or creating records in another module.

When using `@Async`, the application needs appropriate async execution configuration (such as `@EnableAsync` and an appropriate executor). Do not infer ordering, completion timing, or retry capability from the annotation alone without verifying your actual configuration.

### Step 3: Add another subscriber without editing the publisher

~~~java
package com.example.shop.analytics;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderAnalyticsListener {

    private final OrderMetrics metrics;

    OrderAnalyticsListener(OrderMetrics metrics) {
        this.metrics = metrics;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        metrics.recordOrder(event.orderId());
    }
}
~~~

Both `notification` and `analytics` consume `OrderPlaced`. The `ordering` module does not need to know how many consumers exist, whether they send emails or record stats, or which classes/services implement them.

## 6. Listener Timing Determines an Event's Practical Meaning

**Publishing an event** and **completing event handling** are two distinct operations. The same `OrderPlaced` object can be processed via different mechanisms:

| Mechanism | When does it typically run? | Key implication |
| --- | --- | --- |
| Plain `@EventListener` | Synchronously at publish time, on the publisher thread by default | Listener may run before commit; exceptions can propagate back and fail the transaction |
| `@TransactionalEventListener` with `AFTER_COMMIT` | After the publishing transaction commits successfully | Prevents reacting to rolled-back data; does not automatically start a new transaction to write new data |
| `@ApplicationModuleListener` | Post-commit transactional listener; supports async and an independent transaction via composed annotation | Decouples from publisher transaction flow; requires error handling and duplicate protection |
| Message broker / externalization | Once an adapter forwards the event to an external channel and a consumer receives it | Depends on configuration, acknowledgment, durability, and integration retry policies |

For `@TransactionalEventListener`, the default phase is `AFTER_COMMIT`. You can specify it explicitly to show intent:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    // Runs only after the event-publishing transaction commits.
}
~~~

By default, `@TransactionalEventListener` requires an active transaction at publish time; without one, the listener is not invoked unless `fallbackExecution = true` is configured. If the handler needs to write data post-commit, use a proper new transaction—such as `REQUIRES_NEW` or `@ApplicationModuleListener`—rather than assuming an already-committed transaction can still accept writes.

Consider a failure flow:

1. `placeOrder` writes the order and publishes `OrderPlaced`.
2. A subsequent error rolls back the `ordering` transaction.
3. A synchronous `@EventListener` **may already have sent the email** before rollback, causing inconsistent state.
4. A `@TransactionalEventListener(AFTER_COMMIT)` **does not run** when the transaction rolls back.

Therefore, tasks with external side effects—like sending emails, calling shipping APIs, or pushing events outward—usually need explicit commit boundaries. For operations that must succeed atomically together and return an immediate result, an explicit service call inside an appropriate transaction is often easier to control than emitting an event.

## 7. Internal Events Are Not Outgoing Messages Yet

In a **modular monolith**, `ApplicationEventPublisher` and listeners can operate entirely within a single JVM. There is no requirement to deploy Kafka or RabbitMQ just for `notification` to receive `OrderPlaced` from `ordering`.

When an external system needs to receive the information, the architecture introduces another boundary:

~~~mermaid
flowchart LR
    A["ordering<br/>OrderPlaced"] --> B["In-JVM<br/>application events"]
    B --> C["Adapter/externalization<br/>Map contract"]
    C --> D[("Broker / topic / queue")]
    D --> E["Consumer<br/>another system"]
~~~

**Externalization** is selecting and forwarding appropriate application events to messaging infrastructure, typically via Spring Modulith's integration support or an application-built adapter. This step may involve event name mapping, payload transformation, routing, serialization, and security. Having an `OrderPlaced` class or calling `publishEvent` **is not enough** to automatically guarantee an external message.

Key differences to remember:

| Aspect | Inter-module application event | Message via broker |
| --- | --- | --- |
| Execution scope | Usually within one application/JVM | Can span multiple processes/machines |
| Wiring | Spring event infrastructure and listeners | Producer, broker/channel, consumer |
| Payload form | Plain in-memory Java objects | Must support wire format/serialization |
| Latency | Typically low, depending on sync/async listeners | Includes network, broker, and consumer overhead |
| Retries and durability | Needs dedicated mechanisms and configuration | Depends on broker, producer/consumer, and app policy |
| Compatibility | Depends on Java contracts between modules | Must manage data contract compatibility across deployments |

Never equate **async** with **durable messaging**: `@Async` merely offloads work to an executor; it does not turn an event into a durably stored broker message.

## 8. What Happens If a Listener Fails?

Suppose the order committed, but sending the email fails because the email service is temporarily down. Three separate concerns arise:

1. **Consistency:** should a successfully saved order be cancelled because the email failed? Usually no; email is a post-commit reaction.
2. **Recoverability:** if a listener fails or the application process stops, is there a record of unfinished events to replay?
3. **Idempotency:** if the same event is re-executed, will the system send duplicate emails or double-count statistics?

Spring Modulith provides the **Event Publication Registry** to track event publications and completion for supported listeners when an appropriate persistence component is configured. The registry helps detect incomplete publications and forms the basis for a retry strategy. This feature must be **enabled and configured** for your Spring Modulith version and dependencies; never treat calling `publishEvent` as sufficient for durable retries.

When designing listeners, the safe practical assumption is that **an event may be processed more than once**:

~~~text
OrderPlaced(eventId=E-123, orderId=O-456)
                  |
                  v
     Check if eventId already processed?
             /             \
           Yes             No
            |               |
      Safely skip      Perform task
                            |
                  Record processed marker
~~~

This pattern illustrates the idempotency principle; actual implementation requires transactions, unique constraints, or an appropriate recording mechanism to prevent race conditions when two workers process concurrently. For external operations like sending emails, end-to-end idempotency also depends on whether the receiving API/provider supports deduplication keys.

**The registry does not replace the full delivery design.** For instance, when events are externalized, you must also address adapter retries, broker failures, cases where delivery succeeded before acknowledgment was recorded, and duplicate consumer receipts. Exact requirements for at-least-once delivery, ordering, atomicity, or outbox patterns depend on your implementation.

## 9. Designing Event Contracts So Modules Evolve Independently

**Name events after what happened.** `OrderPlaced` describes business state; `SendConfirmationEmail` is a disguised command dictating another module's action. If an event exists solely to command one specific consumer, consider whether it is actually a command or direct call.

**Expose contracts on the module's public API surface.** Place public events in an accessible API package and keep internal services/repositories inside `internal`. Spring Modulith provides module boundary verification; even with proper package placement, verify listeners never reach into the source module's implementation.

**Pass just the required data.** IDs let consumers query data when truly necessary, though cross-module queries can create hidden coupling or race conditions. Pick a payload sufficient for the event's semantics—such as `orderId`, `occurredAt`, and key confirmed attributes—while avoiding full entities, JPA graphs, secrets, or unnecessary personal data.

**Distinguish publish time from effective time.** An event published before commit does not prove state is durably saved. Choose post-commit listeners when receivers should react only to confirmed data.

**Design for replays, failures, and ordering.** Never assume every event arrives strictly once or strictly in order. When ordering matters, consider adding `aggregateId`, per-aggregate version numbers, event IDs, state transition guards, and appropriate handling logic.

**Manage contract versions.** Once an event becomes a contract shared by multiple consumers, renaming fields or changing semantics can break listeners. Especially for integration events, plan backward-compatible field additions, explicit versioning, and rollout strategies.

**Make the lifecycle observable.** Log by `eventId` and `correlationId`, and monitor publish-to-completion latency, retry counts, and incomplete publications. This is essential for catching event delivery failures in real environments.

## 10. Event or Direct Call?

Consider four needs in a checkout flow:

| Scenario | Typically suitable approach | Reason |
| --- | --- | --- |
| Compute order total immediately to decide whether to accept the order | Call a service/query with an explicit contract | Result is needed immediately to decide the current transaction |
| Send confirmation email after the order commits | Application event + post-commit listener | Reaction depends on an occurred event and can run separately |
| Update sales reports after the order commits | Application event + listener | Multiple independent consumers and delay is acceptable |
| Notify a shipping service running in another system | Integration event/message via broker or integration API | Cross-process boundary and independent transport contract |

Pragmatic rule: **choose an event when the goal is announcing a fact and letting other modules decide their reactions; choose a direct call or command when the business flow needs a specific action or value before proceeding**. If the entire flow must complete immediately within one transaction, forcing events carelessly can obscure dependencies and make error handling harder to reason about.

## 11. Common Confusions

| Confusion | Accurate understanding |
| --- | --- |
| "An event is a message." | An event is a business fact; a message is a transport envelope that may carry an event. |
| "Calling `publishEvent` means all modules received and finished processing." | Publishing and completion are distinct steps depending on listeners, transactions, and runtime. |
| "Spring Modulith requires Kafka for inter-module communication." | Application events can run completely inside a single Spring Boot application. |
| "`@EventListener` always runs after commit." | Plain listeners normally run right at publish time; use an appropriate transactional listener for post-commit. |
| "`@Async` guarantees events will never be lost." | Async only changes execution threading; durability requires dedicated storage and recovery. |
| "Having the registry means listeners don't need idempotency." | Retries, crashes, and acknowledgment gaps can still cause duplicate processing. |
| "Modules using events are completely independent." | Consumers still depend on event contracts and shared processing policies. |

## 12. Self-Check Exercise

Suppose the `ordering` module has just saved an order successfully; `notification` must send an email and `analytics` must record sales metrics.

1. Create an `OrderPlaced` record with `eventId`, `orderId`, and `occurredAt`. Explain which field identifies the event occurrence and which identifies the order.
2. In an `@Transactional` ordering service, publish the event after saving the order.
3. Create two `@ApplicationModuleListener` components in two separate modules. Each listener uses only the public event contract and its own module's APIs.
4. Simulate an error causing the ordering transaction to roll back: explain why post-commit listeners do not run.
5. Simulate the email listener failing after commit: determine whether the order remains saved and what is needed to retry safely.
6. Suppose fulfillment is an independent service: sketch an adapter mapping `OrderPlaced` to an integration message with an event ID and version.

You have met the goal when you can explain **which business fact an event announces, when listeners are triggered, which boundaries messages cross, and who owns error handling**. This builds the foundation for diving deeper into publishers/listeners, post-commit execution, the event publication registry, retries, testing, and observability in Spring Modulith.
