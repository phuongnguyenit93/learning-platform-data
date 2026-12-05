# Designing Events to Reduce Coupling While Preserving Semantics

In a modular monolith, application modules must coordinate to complete business processes. If an event-publishing module has to call every service interested in that change directly, it ends up knowing too much about the structure of the other modules. Spring Modulith encourages modules to communicate via application events so the publishing module does not need to know all consumers upfront.

However, using events does not automatically make a system less coupled or semantically accurate. An event must express a business fact that has occurred, carry enough data for consumers to understand that fact, and be processed at the right moment. If an operation requires an immediate result to decide whether the current transaction succeeds or fails, a direct call may be more appropriate. If other modules merely need to react independently after business state is confirmed, events are usually a strong choice.

In `SPRING_MODULITH_MODULE_MODEL`, well-designed events preserve module boundaries and reduce direct dependencies between beans while retaining the meaning of state, business ordering, and failure recovery when listeners encounter errors.

## 1. Where Do Events Reduce Coupling?

Suppose the `order` module finishes recording an order. The `notification` module needs to send an email, `analytics` needs to update metrics, and `loyalty` needs to award points.

If each module is called directly, `OrderManagement` must know every consumer:

```java
@Service
class OrderManagement {

    private final NotificationService notifications;
    private final AnalyticsService analytics;
    private final LoyaltyService loyalty;

    OrderManagement(
            NotificationService notifications,
            AnalyticsService analytics,
            LoyaltyService loyalty) {
        this.notifications = notifications;
        this.analytics = analytics;
        this.loyalty = loyalty;
    }

    void submit(Order order) {
        // Persist order state.
        notifications.sendOrderReceived(order);
        analytics.recordOrder(order);
        loyalty.awardPoints(order);
    }
}
```

Whenever a new consumer is added, the `order` module must change its constructor and orchestration logic. The modules also become directly bound to one another's APIs.

With events, the `order` module publishes an event describing what happened:

```java
public record OrderSubmitted(
        UUID orderId,
        UUID customerId,
        Instant submittedAt) {
}
```

The publisher only needs to know `ApplicationEventPublisher` and the event type:

```java
@Service
class OrderManagement {

    private final ApplicationEventPublisher events;

    OrderManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    void submit(Order order) {
        order.submit();
        events.publishEvent(new OrderSubmitted(
                order.getId(),
                order.getCustomerId(),
                Instant.now()));
    }
}
```

Interested modules register their own listeners:

```java
@Component
class OrderNotificationListener {

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        // Send notification that the order has been recorded.
    }
}
```

```java
@Component
class OrderAnalyticsListener {

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        // Record order metrics.
    }
}
```

```mermaid
flowchart LR
    Order["order module"] -->|publishes OrderSubmitted| Event(("OrderSubmitted"))
    Event --> Notification["notification module"]
    Event --> Analytics["analytics module"]
    Event --> Loyalty["loyalty module"]
```

The publisher does not need to know how many listeners exist. New consumers can be added without modifying `OrderManagement`. Consumers still depend on the event contract, yet do not depend directly on the publisher's service bean.

## 2. Distinguishing Commands from Events

Commands and events can both be represented as objects, yet they carry different semantics.

| Criterion | Command | Event |
|---|---|---|
| Meaning | Requests an action to be performed | Announces a fact that has occurred |
| Naming | Imperative verb, e.g., `ReserveStock` | Past-tense occurrence, e.g., `StockReserved` |
| Recipient | Usually has one responsible handler | May have zero, one, or multiple consumers |
| Result | Caller typically needs to know success/failure | Publisher does not wait for each consumer to return a result |
| Timing | Usually tied to a current decision | Usually published after a business fact is established |

For example:

- `ReserveStock` is a command: it asks the inventory module to attempt reserving a quantity of stock.
- `StockReserved` is an event: it announces that stock reservation has succeeded.
- `OrderSubmitted` is an event: it announces that an order has been recorded for further processing.

Do not phrase an unexecuted request as an event that already happened. If the publisher emits `StockReserved` before stock is actually reserved, the event name misrepresents state and consumers may make wrong decisions.

If the `order` module needs to know immediately whether stock reservation succeeds in order to decide whether to confirm the order, call `inventory`'s API/command and handle the result. If reserving stock is an independent step after accepting the order, publish `OrderSubmitted`, let inventory process asynchronously, and publish an outcome event such as `StockReservationAccepted` or `StockReservationRejected`.

## 3. Choosing Event Publication Timing Based on Business State

An event must be published after the fact it describes has been established. Clearly identify which state has been finalized at publication time.

For example, an order workflow has the following states:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: customer submits order
    SUBMITTED --> STOCK_RESERVED: inventory reserves stock successfully
    SUBMITTED --> REJECTED: unable to reserve stock
    STOCK_RESERVED --> CONFIRMED: payment is accepted
    CONFIRMED --> [*]
```

Corresponding events could be:

| Event | Established Fact |
|---|---|
| `OrderSubmitted` | The order has been submitted and recorded in state `SUBMITTED` |
| `StockReservationAccepted` | Inventory has reserved sufficient quantity for the order |
| `StockReservationRejected` | The stock reservation request was rejected |
| `OrderConfirmed` | The order satisfied confirmation conditions under business rules |

An event name should not promise more than actual state. `OrderSubmitted` does not mean stock has been reserved or payment has completed. If consumers need to know one of those outcomes, the publisher must emit a dedicated event when that outcome actually occurs.

For each event, answer:

1. Which business occurrence just happened?
2. Which conditions were verified before publishing?
3. Which state was persisted successfully?
4. What can consumers safely rely on from this event without guessing?

## 4. Naming Events as Facts That Have Occurred

Event names should use the past tense or describe an established state:

| Recommended Name | Misleading Name | Reason |
|---|---|---|
| `OrderSubmitted` | `SubmitOrder` | `OrderSubmitted` describes a fact; `SubmitOrder` looks like a command |
| `PaymentCaptured` | `CapturePayment` | Event states that payment has been captured |
| `StockReserved` | `ReserveStock` | Event is published only when reservation succeeds |
| `CustomerAddressChanged` | `ChangeCustomerAddress` | Event describes a change that has been saved |
| `OrderCancelled` | `CancelOrder` | Event describes an order that transitioned to cancelled |

Names should align with the ubiquitous language of the module owning the event. Avoid overly generic names such as `DataChanged`, `ProcessFinished`, or `UpdateCompleted`, because consumers cannot tell which data or process changed.

## 5. Which Module Owns an Event?

The module owning a business fact should own the event type describing that fact. For example, `OrderSubmitted` belongs to the `order` module because this module is responsible for the order lifecycle.

```text
com.example.shop.order
├── OrderManagement.java
├── OrderSubmitted.java
└── internal
    └── OrderSubmissionPolicy.java

com.example.shop.notification
└── internal
    └── OrderNotificationListener.java
```

Consumers depend on `order`'s event contract. The publisher does not need to import or know `notification`'s listener.

If an event needs to be referenced by multiple modules, the event type must reside in the API surface exposed by its owning module. You can place the event in the root package or an appropriate named interface. Do not put the event in an `internal` package and ask other modules to import it directly.

For example, if the event lives in the root `order` package:

```java
package com.example.shop.order;

public record OrderSubmitted(
        UUID orderId,
        UUID customerId,
        Instant submittedAt) {
}
```

If the team prefers grouping event contracts into a named interface:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.order.events;
```

Consumers declare a dependency on `order::events` if the module uses an allowlist:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order::events"
)
package com.example.shop.notification;
```

A named interface makes the group of exposed event contracts explicit. It does not create a new module and does not change which module owns the event.

## 6. Designing Semantically Sufficient Payloads

An event payload must carry enough data for consumers to understand and process the event accurately. An event containing only `orderId` may fit if consumers need to read the latest state from order's API. However, that adds a dependency and can cause consumers to read state that has changed since the event occurred.

Conversely, an overly large payload can leak the entire aggregate, persistence details, or unrelated data. Select data based on event semantics.

Example of an event carrying a minimal snapshot for a notification listener:

```java
public record OrderSubmitted(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        List<OrderLine> lines,
        Instant submittedAt) {

    public OrderSubmitted {
        lines = List.copyOf(lines);
    }
}

public record OrderLine(
        String productCode,
        int quantity,
        BigDecimal unitPrice,
        String currency) {
}
```

This payload provides the order identity, customer, line items, and submission timestamp. `List.copyOf` protects the list structure from being mutated after event creation; its elements should also be immutable value objects.

### Choosing Between IDs and Snapshots

| Payload Style | Appropriate When | Risks to Consider |
|---|---|---|
| Aggregate ID only | Consumers need latest state and a stable read API exists | Consumers must call back into the provider; data may have changed or been deleted |
| Essential snapshot | Consumers need to understand the exact fact at publication time | Larger payload; requires managing schema and sensitive data |
| Both ID and partial snapshot | Consumers need both identity and selected historical values | Must clarify which fields are snapshots and which are references |

Do not put JPA entities or object graphs with lazy associations into event contracts. Entities can mutate, contain persistence proxies, reference internal data, and resist stable serialization. Build standalone event payloads using IDs and necessary value objects.

## 7. Preserving Semantics of Time, Currency, and Quantities

Events may be processed later than publication time, so time-dependent or configuration-dependent values must be represented explicitly.

- Use `Instant` for absolute points in time; avoid timezone-less date-time strings when timing has business meaning.
- For money, include both amount and currency, such as `BigDecimal amount` alongside `String currency`.
- For quantities, specify the unit of measure if the domain involves multiple unit types.
- If prices or taxes must reflect the values at order placement time, include snapshot values in the event instead of letting listeners recalculate from current price lists.
- If consumers need to process according to aggregate version, consider including `aggregateVersion` or a sequence number.

For example:

```java
public record PaymentCaptured(
        UUID eventId,
        UUID paymentId,
        UUID orderId,
        BigDecimal amount,
        String currency,
        Instant capturedAt,
        long paymentVersion) {
}
```

`PaymentCaptured` carries the captured amount and currency at capture time. Consumers should not infer currency from current system configuration.

## 8. Distinguishing Domain Events from Integration Events

A domain event expresses a fact within a module's domain model. An integration event is a contract designed for exchange across broader boundaries, such as between bounded contexts or external systems.

| Criterion | Domain Event | Integration Event |
|---|---|---|
| Audience | Modules within the same domain or modular monolith | Other modules, other services, or integration partners |
| Language | May use internal domain terminology | Needs a stable, clear contract for external consumers |
| Data | Reflects business occurrence in the source model | Contains only information permitted to be shared and needed by consumers |
| Evolution | Can evolve alongside the internal model | Requires stricter compatibility and versioning management |

You do not necessarily need two event classes for every occurrence. However, if an internal event contains domain-specific types or data that external systems should not see, translate it into a dedicated integration event before externalizing.

For example:

```java
// Internal event of the order module.
public record OrderSubmitted(
        UUID orderId,
        UUID customerId,
        List<OrderLine> lines,
        Instant submittedAt) {
}

// Contract intended for partners or external systems.
public record OrderReceivedV1(
        String orderReference,
        Instant receivedAt) {
}
```

The integration event exposes only the fields external consumers need. It does not force external systems to understand `order`'s aggregate structure or internal types.

## 9. Publishing Events Inside the Publisher's Transaction

A service can update an aggregate and emit an event using `ApplicationEventPublisher`:

```java
@Service
class OrderManagement {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderManagement(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void submit(Order order) {
        order.submit();
        orders.save(order);

        events.publishEvent(new OrderSubmitted(
                UUID.randomUUID(),
                order.getId(),
                order.getCustomerId(),
                order.getLines().stream()
                        .map(line -> new OrderLine(
                                line.getProductCode(),
                                line.getQuantity(),
                                line.getUnitPrice(),
                                line.getCurrency()))
                        .toList(),
                Instant.now()));
    }
}
```

The event is published inside the transaction after the aggregate has transitioned state. With a standard synchronous listener, the listener can be invoked immediately on the publishing thread and participate in the same active transaction. If the listener throws an error, that error can cause the publisher's transaction to roll back.

This provides a simple consistency model, yet coupling in execution time and failure propagation is higher: secondary logic in a listener can fail the primary transaction. Choose this only when the synchronous reaction is genuinely part of the same business decision.

## 10. Choosing Synchronous, Post-Commit, or Asynchronous Execution

Spring events are dispatched synchronously by default. How a listener is declared determines when and in which transaction the listener executes.

| Handling Approach | Timing | Transaction | Impact on Publisher |
|---|---|---|---|
| Standard `@EventListener` | Immediately when the event is published | Typically same thread, can share open transaction | A listener error can fail the publish call and current transaction |
| Default `@TransactionalEventListener` | After transaction commits | Runs in post-commit phase; does not automatically start a new transaction | Cannot roll back the already-committed publisher transaction |
| `@TransactionalEventListener` + `@Async` + `@Transactional(REQUIRES_NEW)` | After commit, processed asynchronously | Runs in a separate transaction | Publisher does not wait for listener; errors require recovery mechanisms |
| `@ApplicationModuleListener` | After commit, asynchronously | `REQUIRES_NEW` | Concise declaration for integration between application modules |

Spring Modulith provides `@ApplicationModuleListener` as a shortcut for the commonly recommended module integration listener setup. This annotation combines `@Async`, `@Transactional(propagation = REQUIRES_NEW)`, and `@TransactionalEventListener`.

With `@TransactionalEventListener`, the default phase is `AFTER_COMMIT`. The listener binds to the transaction publishing the event; if there is no active matching transaction, the listener is not invoked by default. Enable `fallbackExecution` only when processing an event outside a transaction is genuinely meaningful and intentionally designed, since the listener may then run without a commit milestone.

For example:

```java
@Component
class OrderNotificationListener {

    private final NotificationGateway notifications;

    OrderNotificationListener(NotificationGateway notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        notifications.sendOrderReceived(
                event.customerId(),
                event.orderId());
    }
}
```

With this approach, `order`'s transaction completes before the listener executes. The listener runs asynchronously in a separate transaction, so an error sending the notification does not roll back recording the order.

This also means the publisher does not receive the listener's success/failure result within the `submit()` call. If business logic needs to know the processing outcome to decide order state, model a separate step and outcome event or use an appropriate synchronous call.

## 11. Transactional Event Publication Registry

When using post-commit listeners, there is a window of risk: the business transaction has committed, yet the application might stop before the listener finishes executing. If you use only a plain async listener without a publication persistence mechanism, events can fail to be reprocessed after an outage.

Spring Modulith provides the Event Publication Registry to track event delivery to transactional listeners. When an event is published, the registry creates a publication entry for each relevant listener within the originating transaction. If the publisher transaction rolls back, the entry rolls back as well. When a listener completes successfully, the publication is marked complete. If a listener fails, the publication remains incomplete so the application can perform resubmission.

```mermaid
sequenceDiagram
    participant O as Order transaction
    participant R as Publication Registry
    participant L as Async listener
    O->>R: publish OrderSubmitted
    R->>R: record publication entry in transaction
    O->>O: commit order + publication entry
    R->>L: deliver event after commit
    alt listener succeeds
        L->>R: mark COMPLETED
    else listener fails
        L-->>R: publication incomplete
        Note over R,L: Can resubmit per operational policy
    end
```

The registry prevents losing track of publications when the application or a listener encounters errors. To use a persistent registry, the application must configure an appropriate persistence integration such as JPA, JDBC, or MongoDB along with the corresponding Spring Modulith Events artifacts. Simply adding `ApplicationEventPublisher` or `@ApplicationModuleListener` does not automatically create a durable publication store.

The registry does not mean every event is automatically retried forever under every configuration. Teams must choose a resubmission policy, monitor incomplete publications, and operate error handling suited to the version of Spring Modulith in use.

## 12. Listeners Must Be Idempotent

When retries or resubmission occur, the same publication may be delivered to a listener multiple times. Consumers must handle repeated execution safely so a single event does not produce duplicate business effects.

For example, a listener awarding loyalty points:

```java
@ApplicationModuleListener
void on(OrderSubmitted event) {
    loyaltyPoints.awardForOrder(
            event.customerId(),
            event.orderId());
}
```

If the listener runs again after awarding points but before the publication is marked complete, the customer could be awarded points twice. A deduplication key is required, such as a unique key `(event_id)` or `(order_id, reward_type)` in a tracking table:

```java
@ApplicationModuleListener
@Transactional
void on(OrderSubmitted event) {
    if (processedEvents.existsById(event.eventId())) {
        return;
    }

    loyaltyPoints.awardForOrder(
            event.customerId(),
            event.orderId());

    processedEvents.save(new ProcessedEvent(event.eventId()));
}
```

The example above illustrates the concept; marking the event as processed and applying the business effect must happen within the same transaction to avoid a failure window between the two steps. For effects on external systems, use an idempotency key supported by the external API or persist processing state reliably.

Do not rely on the assumption that "an event is delivered strictly once." Designing listeners to tolerate repeated execution is much safer.

## 13. Handling Event Ordering

Asynchronous events may be processed at different times. When multiple events for the same aggregate are published consecutively, do not assume listeners will always process them in publication order, especially across multiple threads, multiple instances, or retries.

If ordering has business significance:

- Carry `aggregateVersion` or a sequence number in the payload.
- Consumers check the version before applying changes.
- Ignore stale already-processed events or detect out-of-order arrivals.
- If necessary, configure per-aggregate serialization or partition keys at the messaging layer.
- Design handlers capable of recovering when receiving delayed events.

For example:

```java
public record OrderStatusChanged(
        UUID eventId,
        UUID orderId,
        long orderVersion,
        OrderStatus newStatus,
        Instant changedAt) {
}
```

`orderVersion` allows consumers to detect that a version 5 event arrived after version 6 was already processed. The consumer can ignore the stale event or request resynchronization per business policy. Simply adding a timestamp is insufficient to guarantee ordering because clocks and execution scheduling across instances can differ.

## 14. Keeping Coupling Low Without Turning Events into Circular Queries

Events keep the publisher unaware of consumers, yet consumers can inadvertently call back into the publisher to fetch all the data they need:

```java
@ApplicationModuleListener
void on(OrderSubmitted event) {
    Order order = orderApi.findById(event.orderId());
    // Read the entire aggregate to send email.
}
```

If a listener always has to call back into `order` to understand the event, the event contract may be missing data or the consumer may be depending on unnecessary details.

Choose one of two clear intentions:

- **Snapshot event:** the payload carries historical data needed for the reaction. Consumers do not have to call back to reconstruct the state at publication time.
- **Reference event:** the payload carries only an ID because consumers intentionally want the latest state. The read dependency must go through the provider's public API and be declared in the module model.

Do not mix the two intentions without documenting it clearly. For example, an event containing `orderId` and `submittedAt` while consumers need line-item prices at order placement time; if prices changed afterward, querying the current aggregate may return different data than the fact at publication time.

## 15. Do Not Emit Events for Every Technical Change

Event contracts are part of the API that consumers depend on. Publishing events for every CRUD operation or every setter invocation creates numerous granular contracts that are hard to evolve and fail to reflect business language.

Prefer events tied to business meaning:

| Semantic Event | Technical Coupling-Prone Event |
|---|---|
| `OrderSubmitted` | `OrderRowInserted` |
| `PaymentCaptured` | `PaymentStatusColumnUpdated` |
| `CustomerAddressChanged` | `CustomerEntitySaved` |
| `StockReservationRejected` | `InventoryQueryReturnedZero` |

Events should not expose table names, ORM structures, or internal transaction details. Consumers need to know business facts and permitted data, not how the publisher persists records.

## 16. Externalizing Events to External Systems

Some internal events may need to be sent to Kafka, AMQP, JMS, or other systems. Spring Modulith supports event externalization via the `@Externalized` annotation and corresponding integrations.

Example event contract for external consumption:

```java
import org.springframework.modulith.events.Externalized;

@Externalized("orders")
public record OrderReceivedV1(
        String orderReference,
        Instant receivedAt) {
}
```

To externalize, the application needs the broker-specific integration artifact and routing/serialization configuration. Selected events are forwarded through Spring Modulith's externalization mechanism.

Do not treat calling `publishEvent()` as having already sent the event to a broker. Internal application events and broker messages are two distinct steps. For high reliability requirements at system boundaries, evaluate suitable outbox solutions, serialization, schema evolution, retries, duplicate delivery, and observability.

Spring Modulith's Event Publication Registry tracks publications to transactional listeners within the application. It does not automatically turn every event into a message broker contract or guarantee strictly once delivery across all external systems.

## 17. Evolving Event Contracts

When multiple consumers depend on an event, payload changes can impact multiple modules. Treat events like an API:

- Do not change the meaning of a field already used by consumers without assessing impact.
- Prefer adding optional fields or fields with compatible defaults.
- For incompatible changes, consider a new versioned event type such as `OrderReceivedV2`.
- Do not reuse an old event name for a different business meaning.
- For externalized events, manage schemas and compatibility more strictly since consumers may lie outside the application's control.
- Expose only necessary data; avoid turning events into full copies of aggregates.

Versioning in event names or schemas is a contract decision. Not every internal event needs versioning from day one, yet every change should be evaluated according to the number and independence of consumers.

## 18. Testing Events and Module Integration

Testing events requires verifying both event contents and consumer reactions.

**Testing publishers:** invoke business behavior and assert that the right event is emitted with a payload reflecting committed state. Do not check merely that an event with the right name was sent; verify IDs, quantities, amounts, timestamps, and required statuses.

**Testing listeners:** supply a valid event to the listener and verify the business side effect. Verify that the listener handles duplicate events without duplicating effects.

**Testing module integration:** use Spring Modulith's testing support to test publishers and listeners within an appropriate module scope. For asynchronous listeners, await completion conditions using proper test utilities rather than arbitrary `Thread.sleep()`.

**Testing failures and recovery:** verify that publications remain incomplete when a listener throws an error, then test resubmission according to application configuration. Verify idempotency when the event is reprocessed.

**Architecture tests:** use `ApplicationModules.verify()` to ensure event types live in exposed API packages or named interfaces and that consumers declare valid dependencies.

Architecture test example:

```java
@Test
void verifiesModuleBoundaries() {
    ApplicationModules.of(ShopApplication.class).verify();
}
```

Architecture tests do not replace tests for event content or listener behavior. Conversely, passing listener tests do not prove module dependencies respect boundaries.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| An event is just a command with another name | An event describes a fact that occurred; a command requests an action. |
| Using events always makes processing asynchronous | Spring application events dispatch synchronously by default; choose appropriate listeners for post-commit or async execution. |
| `@ApplicationModuleListener` runs in the publisher transaction | It runs after commit and in a separate transaction (`REQUIRES_NEW`). |
| The publisher knows which listeners are registered | The publisher only emits events; consumers register their own listeners. |
| Events only ever need to contain an ID | Consumers may need a snapshot to capture exact data at publication time. |
| Bigger event payloads are always better | Carry only necessary data; avoid leaking aggregates and persistence models. |
| Listeners are invoked strictly once | Retries or crashes can lead to repeated execution; listeners must be idempotent. |
| Events always arrive in exact publication order | Async execution, multiple threads, and retries can alter processing order. |
| Publication Registry retries every failure infinitely by itself | The registry tracks publications; resubmission and recovery policies must be configured/operated. |
| `publishEvent()` means sending a message to Kafka | Externalization requires separate integration and broker configuration. |
| Every entity change should publish an event | Events should express business facts, not CRUD or persistence details. |

## 20. Process for Designing an Event for a Module

When adding a new event, follow this sequence:

1. **Identify the business fact.** Write one sentence describing what happened and which conditions were completed.
2. **Choose the owner.** The event belongs to the module responsible for that fact.
3. **Distinguish command from event.** If requesting an action and needing an immediate outcome, use a command/API; if announcing a fact, use an event.
4. **Choose publication timing.** Decide whether to publish inside the transaction, after commit, or after another business milestone.
5. **Design the payload.** Choose required IDs, snapshots, timestamps, currencies, units, and versions.
6. **Expose the contract.** Place the event in an appropriate API package or named interface.
7. **Select listener semantics.** Choose synchronous, `@TransactionalEventListener`, or `@ApplicationModuleListener` per consistency requirements.
8. **Design recovery.** If listeners are async and publication loss is unacceptable, configure the Event Publication Registry with suitable persistence.
9. **Guard against duplicates and ordering issues.** Use idempotency keys and aggregate versions where business rules require them.
10. **Test publisher and consumer.** Verify payloads, side effects, errors, retries, and module boundaries.
11. **Review new consumers.** Confirm consumers genuinely need the event and do not introduce unnecessary reverse dependencies.

## 21. Checklist for Low Coupling and Accurate Semantics

- [ ] The event describes a business fact that has occurred.
- [ ] The event name uses domain language and does not look like a command.
- [ ] The publishing module owns the fact being described.
- [ ] The event type resides in an exposed API package or Named Interface.
- [ ] The payload is immutable and contains no JPA entities/proxies.
- [ ] The payload carries sufficient data needed by consumers at the right business moment.
- [ ] Monetary values, currencies, units, and timestamps have unambiguous semantics.
- [ ] The event is never published before the corresponding business condition is complete.
- [ ] Synchronous vs. asynchronous processing is chosen according to consistency and response needs.
- [ ] `@ApplicationModuleListener` is used for asynchronous post-commit module integration when appropriate.
- [ ] Event Publication Registry is configured when tracking and recovering transactional listener publications is needed.
- [ ] Listeners are idempotent and handle duplicates safely.
- [ ] An ordering strategy exists if multiple events for the same aggregate require sequential handling.
- [ ] Internal domain events are distinguished from externalized integration events.
- [ ] Schema/compatibility is managed when multiple consumers depend on the event.
- [ ] Payloads, listeners, retries, and `ApplicationModules.verify()` are tested.

## 22. Conclusion

Events reduce coupling because the publishing module does not need to know upfront which modules will react to an occurrence. Yet to preserve semantics, an event must describe a fact that has already occurred, belong to the module owning that fact, and carry sufficiently accurate data for consumers. Commands remain appropriate when a module needs to request an action and obtain a result to drive the current business decision.

Spring Modulith supports module integration through application events and `@ApplicationModuleListener`, an asynchronous listener running after commit in a separate transaction. The Event Publication Registry helps track publications to transactional listeners and aids recovery on failure when configured with appropriate persistence. Consumers must still be idempotent, account for processing order, and treat event contracts as APIs. By selecting the right publication timing, payload, listener semantics, and recovery policy, events reduce direct dependencies without distorting business meaning.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — `@ApplicationModuleListener` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
- [Spring Modulith — Event Publication Registry](https://docs.spring.io/spring-modulith/reference/events.html#events-publication-registry)
- [Spring Modulith — Event Externalization](https://docs.spring.io/spring-modulith/reference/events.html#events-externalization)
- [Spring Framework — Application Events and Listeners](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events)
