# Business Events in the Spring Modulith Application Events Model

## 1. What Is a Business Event?

A **business event** (often expressed as a *domain event*) is a fact that is meaningful to the business and **has already occurred** in the system. An event typically marks a state change or an important milestone that other parts of the system may need to know about.

Examples in an e-commerce system:

- `OrderConfirmed`: the order has been confirmed.
- `PaymentCaptured`: the payment has been successfully captured.
- `InventoryReserved`: the required stock has been reserved.
- `CustomerRegistered`: the customer account has been created.

In **Spring Modulith**, business events are how application modules exchange information while preserving their boundaries. The `orders` module publishes `OrderConfirmed`; the `notifications` module can send an email, the `loyalty` module can award points, and the `analytics` module can record metrics. The `orders` module does not need to call those three services directly.

The goal of this lesson is to understand how to **identify, name, design payloads for, and use business events** in the application events model, while seeing the impact of transactions, reprocessing, and reliability.

## 2. Distinguishing Events, Commands, State, and Technical Signals

Not every piece of information passed through `ApplicationEventPublisher` should be treated as a business event.

| Concept | Meaning | Example | Characteristics |
|---|---|---|---|
| **Command** | A request to perform an action; can be rejected | `ConfirmOrder`, `CapturePayment` | Future-oriented, usually requires handling the outcome |
| **Business/domain event** | Records a business fact that has occurred | `OrderConfirmed`, `PaymentCaptured` | Past-oriented, not a request for action |
| **State** | Current status of an entity | `order.status = CONFIRMED` | Changes over time |
| **Technical event** | Signal from infrastructure, not necessarily meaningful to the business | `CacheInvalidated`, `ConnectionOpened` | Primarily for operations/infrastructure |

For instance, `ConfirmOrder` is the **requested** action; the application must check whether the order is valid and still confirmable. Only after the business decision succeeds does `OrderConfirmed` accurately express the fact that occurred.

An event should state **what changed** or **which business milestone was reached**, not describe in detail what a specific consumer should do:

- Good: `OrderConfirmed`. Any interested module can react on its own.
- Poor fit: `SendOrderConfirmationEmail`. This name encodes the action of the email module alone, creating a reverse dependency on a consumer's needs.
- Too generic: `OrderUpdated`. Consumers can hardly tell which change is meaningful or why they should react.

**Naming rule:** use concrete business names, usually in the past tense; do not overuse the `Event` suffix when the context is already clear. For a business event, the name matters more than the technology used to transport it.

## 3. From Business Flows to an Event List

Consider the scenario where a customer confirms an order:

1. The user submits a confirmation request.
2. The `orders` module checks preconditions: line items, quantities, order status.
3. The `orders` module transitions the order status to `CONFIRMED`.
4. Other modules react to the fact that the order has been confirmed.

We can model this as follows:

```mermaid
flowchart TD
    C["Command: ConfirmOrder"] --> O["orders: check conditions"]
    O --> D{"Confirmable?"}
    D -->|No| X["Return business error<br/>do not publish OrderConfirmed"]
    D -->|Yes| S["Save CONFIRMED state"]
    S --> E["Publish OrderConfirmed"]
    E --> TX["Transaction commits successfully"]
    TX --> N["notifications<br/>send notification"]
    TX --> L["loyalty<br/>award points"]
    TX --> A["analytics<br/>update metrics"]
```

This is a **business flow diagram**: at the `Publish OrderConfirmed` step, the publisher calls the event API inside the transaction, whereas post-commit listeners only begin processing **once the transaction completes successfully**. Consumers must not assume an execution order of N → L → A.

A reliable way to identify valuable events is to ask:

1. **What just happened that a domain expert also understands?** For example: order confirmed, funds captured, inventory reserved.
2. **Which modules need to know?** Even if there is no current consumer, an event can still make sense for auditing or future extension, but you should not publish every minor change.
3. **When does it become true?** After invariants are verified and the data-modifying transaction succeeds.
4. **If a consumer receives it a few seconds later or receives it multiple times, can it still handle it?** The answer shapes payload design and idempotency.

## 4. The Event Contract: Sufficient, Immutable, Meaningful Data

A Java `record` is well suited to represent an event on the JVM:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
}
```

In this example:

| Field | Meaning | Notes |
|---|---|---|
| `eventId` | Identifier of **this event occurrence** | Supports log correlation and detecting reprocessing of **the same event** |
| `orderId` | Identifier of the business entity | Consumers can correlate or look up details via an appropriate public API |
| `occurredAt` | Timestamp when the business recorded the event | Differs from when a listener receives it; does not necessarily match commit time |

A `record` keeps the payload immutable as long as its components are also immutable. `UUID` and `Instant` satisfy this; for `List`, `Map`, or mutable objects, you must still make defensive copies or use truly immutable types.

### What Should Be Included in the Payload?

- **Enough data for consumers to understand the event:** event type, entity ID, and truly necessary business attributes.
- **Stable IDs for correlation:** `eventId` for redelivery of the same event; `orderId` for the related entity. These two IDs solve two different problems.
- **Version info for long-lived contracts:** you can add `eventVersion` or version via type/schema name when compatibility is needed.
- **Tracing metadata for cross-flow observability:** `correlationId` helps link steps of the same business journey. Do not use it in place of `eventId`.

Avoid putting into the payload:

- Managed JPA entities, Hibernate proxies, or lazy associations.
- Services/repositories, HTTP requests, `SecurityContext`, or thread-bound objects.
- Secrets or personal data unnecessary for the consumer.
- An oversized copy of the entire entity just because "someone might need it later."

**A minimal payload does not always mean IDs only.** If a listener must know the state at **the moment the event occurred**, querying the order later might return different data. In that case, include a snapshot of **the necessary, shareable fields** in the event rather than relying solely on querying mutable state.

For example, to calculate points based on the total at confirmation time, `OrderConfirmed` can include `confirmedTotal` and `currency`. This value is a business snapshot and requires clear conventions for rounding and currency units.

## 5. Module Boundaries and Dependency Direction

Modules can be organized as follows:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderConfirmed.java          # Public contract
│   ├── OrderConfirmationService.java
│   └── internal
│       ├── Order.java
│       └── OrderRepository.java
├── notifications
│   └── OrderNotificationListener.java
└── loyalty
    └── OrderLoyaltyListener.java
```

In Spring Modulith's default package-based module structure, direct subpackages of the application root package correspond to application modules. Placing `OrderConfirmed` in the root `orders` package as `public` lets consuming modules use the contract without depending on `orders.internal`.

Consumers **still depend on the publisher's public event type**; events do not eliminate all dependencies. What improves is that the publishing module does not need to know the names of consuming modules, the interfaces of consuming services, or the downstream chain of actions.

If events live in a subpackage such as `orders.events`, check the module's API rules and expose that package via Spring Modulith's **named interface** if needed. Never expose an entire internal package just to share one event.

```mermaid
flowchart LR
    subgraph Orders["orders"]
        P["OrderConfirmationService"]
        E["public OrderConfirmed"]
        P -->|"publish"| E
    end
    subgraph Notifications["notifications"]
        N["OrderNotificationListener"]
    end
    subgraph Loyalty["loyalty"]
        L["OrderLoyaltyListener"]
    end
    N -.->|"API dependency"| E
    L -.->|"API dependency"| E
```

Dashed arrows represent **type/contract dependencies** from consumers to the publisher; runtime emission and delivery are managed by Spring.

## 6. Publishing Events at Valid Business Boundaries

After verifying that the order transitions from an unconfirmed state to confirmed, the `orders` module publishes `OrderConfirmed` via `ApplicationEventPublisher`:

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
public class OrderConfirmationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderConfirmationService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found: " + orderId));

        if (order.isConfirmed()) {
            return;  // Example: if already confirmed, do not emit another event.
        }

        order.confirm(); // Validate invariants and transition state.
        orders.save(order);

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                clock.instant()));
    }
}
```

The `Order` and `OrderRepository` types belong to the `orders` module for illustration; their implementations are omitted. The example assumes a `Clock` bean and an appropriate database/transaction manager are configured.

There are three common pitfalls here:

1. **"Published" does not mean "committed."** `publishEvent(...)` is called while the transaction is still in progress. The transaction may still fail or roll back afterward.
2. **Publish events after intentional business state changes.** Do not generate an event simply because the repository called `save(...)`; the same entity can be saved multiple times without producing a new business milestone.
3. **Deduplication at command level and event level are two separate layers.** Checking `isConfirmed()` avoids emitting an event when the order is already confirmed, yet under concurrent access you still need concurrency control such as optimistic locking to avoid making two confirmation decisions simultaneously.

### When Can Events Be Created from an Aggregate?

In Domain-Driven Design, an aggregate can register its own domain events during state transitions. Spring Data provides mechanisms such as `@DomainEvents` or `AbstractAggregateRoot` to publish events registered by the aggregate through repository operations.

This approach is useful when you want **business decisions and event registration to live together inside the aggregate**. However, it is a design choice rather than a requirement for using Spring Modulith. In the example above, having the application service publish via `ApplicationEventPublisher` keeps the flow explicit. Whichever approach you choose, ensure the event is published exactly once per meaningful transition and within the intended transaction boundary.

## 7. Consumers Reacting to Business Events

In the `notifications` module, we only depend on `OrderConfirmed`:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final NotificationService notifications;

    OrderNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        notifications.sendConfirmation(
                event.eventId(), event.orderId());
    }
}
```

`NotificationService` is a dedicated service inside `notifications`; the example assumes this module looks up contact information and sends notifications according to its own policy. If it needs order details, it should use the **public API** of `orders` rather than calling the internal `OrderRepository`.

Similarly, `loyalty` can register another listener for the same `OrderConfirmed` without modifying `OrderConfirmationService`. An event can have **0, 1, or many consumers**.

Spring Modulith's **`@ApplicationModuleListener`** is a convenience annotation combining **post-commit** listening, **asynchronous** execution, and opening a **new transaction** for the listener logic. Consequently, the confirm-order call does not have to wait for email sending or points calculation to finish. This also means state across modules can achieve **eventual consistency**.

Never assume an `@ApplicationModuleListener` can read HTTP request attributes or access the publisher thread's session/security context; the listener may run on a different thread and at a later time.

## 8. Events, Transactions, and When the "Fact" Takes Effect

Consider the timeline when `confirm(...)` is annotated with `@Transactional`:

```mermaid
sequenceDiagram
    autonumber
    actor Client as Client
    participant Orders as orders
    participant DB as Database
    participant Spring as Spring Events
    participant Notification as notifications

    Client->>Orders: confirm(orderId)
    Orders->>DB: Update order status (uncommitted)
    Orders->>Spring: publishEvent(OrderConfirmed)
    Note over Spring: Register AFTER_COMMIT listener
    Orders->>DB: Commit
    alt Commit succeeds
        DB-->>Spring: Transaction committed
        Spring-->>Notification: Schedule async processing
        par Response to caller
            Orders-->>Client: Success
        and Consumer processing
            Notification->>Notification: Execute in new transaction
        end
    else Rollback
        DB-->>Orders: Rollback / error
        Note over Notification: AFTER_COMMIT listener does not run
        Orders-->>Client: Report error
    end
```

Distinguishing listener types:

| Annotation | Typical Timing | Impact on Publishing Operation |
|---|---|---|
| `@EventListener` | Runs synchronously by default when Spring dispatches the event, potentially before commit | Exceptions in a synchronous listener can propagate back and cause the main transaction to roll back |
| `@TransactionalEventListener(phase = AFTER_COMMIT)` | After the publisher's transaction commits | Does not automatically open a new transaction; if writing to the DB post-commit, you must explicitly start an appropriate transaction |
| `@ApplicationModuleListener` | After commit, runs asynchronously in a new transaction | Consumer executes independently of the publisher's transaction |

Note: `@TransactionalEventListener` by default does not process events published **outside an active transaction**, unless `fallbackExecution` is enabled. Spring Modulith's annotation builds on transactional event listeners, so make sure the publisher executes within a transaction.

Do not interpret the name `OrderConfirmed` as an assertion that every consumer has finished. It only expresses that the `orders` module confirmed the order in business terms; downstream actions may take time, retries, or recovery.

## 9. Event Publication Registry and Reprocessing Capability

An application may stop after the order-confirmation transaction succeeds but before a listener finishes. Or a listener may encounter network failures, timeouts, or an unavailable external service. If events live only in memory, downstream work risks being lost.

Spring Modulith provides an **Event Publication Registry** to track event publications to transactional listeners. When an appropriate persistence module is installed and configured (such as JDBC or JPA, depending on version and infrastructure), the registry records publications, marks listeners as completed on success, and detects incomplete publications to support recovery.

Remember that a single **business event** can have **multiple publications, one per listener**. The email listener may have completed while the points listener failed; processing status must be tracked separately per consumer.

```mermaid
flowchart TD
    E["OrderConfirmed"] --> P1["Publication: notifications"]
    E --> P2["Publication: loyalty"]
    P1 --> S1["Email sent successfully"]
    P2 --> F2["Error awarding points"]
    S1 --> C1["Marked complete"]
    F2 --> R2["Incomplete<br/>needs reprocessing"]
```

**The registry does not automatically make side effects exactly-once.** During retries or recovery, a consumer may receive the same event again. Moreover, if an email was sent right before the application crashed prior to marking completion, replay may cause the email to be sent a second time.

A baseline idempotency pattern:

- Attach a stable `eventId` to **the same event across reprocessings**.
- Persist a processing key scoped to **(consumer, eventId)** and enforce uniqueness in the consumer's data store.
- Perform the completion marking in the same transaction as the **local data mutation** whenever possible.
- For external side effects (email, HTTP, payments), leverage provider-supported idempotency keys and design compensation or reconciliation workflows when needed.
- Monitor incomplete publications and choose a controlled resubmit/retry mechanism. Never assume the application retries every error automatically unless explicitly configured.

Spring Modulith application events are primarily aimed at **in-process inter-module communication**. When sending events to another process or external system, evaluate integration events, message brokers, or an outbox pattern based on operational requirements; do not assume `ApplicationEventPublisher` automatically sends messages to Kafka or RabbitMQ.

## 10. Event Versioning and Contract Stability

When multiple modules share `OrderConfirmed`, changing the event is changing a **public API** across modules. Common decisions include:

| Change | Risk | Approach |
|---|---|---|
| Renaming `OrderConfirmed` to `OrderStatusChanged` | Consumers must change type references and may reinterpret business meaning | Avoid if only renaming; consider a new event type when semantics change |
| Adding a field to a Java `record` | Record instantiations may fail to compile due to constructor change | Update consumers/publishers in a controlled manner; provide secondary constructors when compatibility is truly needed |
| Changing the meaning of `orderId` or `occurredAt` | Consumers misinterpret data even though the code still compiles | Never reuse an existing field with a new meaning |
| Turning `OrderConfirmed` into an event carrying the entire entity | Increases coupling to internal domain models and serialization overhead | Keep the payload tied to a stable contract using intentional snapshot fields |
| Moving the event onto a message broker | Introduces schema serialization and cross-version compatibility requirements | Design a dedicated integration event/schema if needed |

For Java application events within the **same JVM**, constructor/type changes are caught at compile time; when events are persisted or sent to a broker, you must also consider **serializability, recovery of legacy records, and schema compatibility**. Never treat plain Java objects as a stable wire format by default for all purposes.

## 11. Testing Business Events by Responsibility

Tests should prove three things: the publisher creates events under the right conditions, consumers react properly, and module boundaries are respected.

### 11.1. Testing the Event Emission Decision

You can test the application service or write an integration test using Spring Modulith's test support:

- When an order transitions from unconfirmed to `CONFIRMED`, exactly the expected `OrderConfirmed` event with the right `orderId` is published.
- When the order is already `CONFIRMED` and nothing changes, no extra event is published.
- When `order.confirm()` fails, the transaction rolls back and no post-commit listener work runs.

Spring Modulith supports testing via `@ApplicationModuleTest` and utilities for collecting published events. What matters is verifying **business behavior**, not merely verifying that `publishEvent` was invoked in source code.

### 11.2. Testing Consumers and Idempotency

Create an event with a fixed `eventId` and exercise the consumer across scenarios:

1. First processing → produces the expected business effect.
2. Reprocessing **the exact same eventId** → produces no duplicate effect.
3. Simulated external service failure → records failure status for retry rather than mistakenly marking success.
4. Consumer receives the event after order data changes further → uses snapshot attributes when the output must reflect confirmation time.

For asynchronous `@ApplicationModuleListener` methods, integration tests must wait for observable output state in a controlled manner; never assume processing finishes immediately when `publishEvent(...)` returns.

### 11.3. Verifying Module Dependencies

Spring Modulith provides a way to verify module relationships via `ApplicationModules`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test assumes `ShopApplication` is the root application class and the project includes the required Spring Modulith dependencies. Beyond automated verification, review consumer imports: a consumer is allowed to reference the `orders.OrderConfirmed` contract, but should not reference `orders.internal.OrderRepository`.

## 12. Common Modeling Mistakes

**1. Using an event as a disguised service call.** For example, `SendEmailEvent` serves a single detailed action. Instead, publish `OrderConfirmed` and let `notifications` decide what notification to send.

**2. Publishing events for every property change.** Changing a display name, repeatedly saving drafts, or updating technical metadata rarely warrants a distinct business event each time. Prioritize transitions that are meaningful to consumers.

**3. Publishing before checking invariants.** If you publish `PaymentCaptured` before payment is confirmed, the event name asserts an unfounded fact. There must be a clear business verification point before publishing.

**4. Putting stateful entities into the payload.** Consumers may hit lazy-loading exceptions or observe mutating data. Prefer immutable records with only the required contract fields.

**5. Equating "persisted" with "fully processed."** The publisher transaction committing does not indicate that the email was sent or points were awarded. With post-commit listeners, reactions are independent flows.

**6. Assuming retries are always safe.** Retrying after a side effect already occurred—but before completion was recorded—can cause duplicates. Design idempotency right into the event contract and consumer.

## 13. Self-Assessment Criteria for a Business Event

Before adding a new event to a module's API, verify:

- The event name describes **a fact that has occurred**, meaningful in the domain language.
- There is a clear emission point after the business decision and inside an appropriate transaction.
- The contract resides in the publisher's accessible API without exposing internal entities, repositories, or services.
- The payload is immutable, carries only necessary data, and is sufficient for consumers to process accurately later.
- Correlation and deduplication identifiers are present if consumer side effects matter.
- The designer knows which listeners require `AFTER_COMMIT` and which operations require synchronous outcomes.
- There is a plan for logging, observing failed publications, retrying, and testing consumer redelivery of the same event.
- When evolving the event, compatibility with consuming modules and persisted event data has been evaluated.

**Conclusion:** A business event is **a contract describing what happened** within a module's area of responsibility. In Spring Modulith, events are published via application events and consumed by other modules via listeners; well-designed events reduce direct coupling, preserve business boundaries, and support extensible post-commit reactions. Reliability additionally demands proper transaction boundaries, an event publication registry where appropriate, retry strategies, idempotency, and tests covering real failure scenarios.
