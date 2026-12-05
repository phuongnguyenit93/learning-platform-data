# Events Occurring in the Past: Modeling Business Facts in Spring Modulith

## 1. An Event Is a Fact That Has Already Occurred

In an **event model**, a *domain event* describes a business event that **has already happened**, carries meaning for the system, and may prompt other components to react. The word "already" is the defining feature: an event talks about a **recorded outcome or state change**, rather than asking someone to perform an action in the future.

For example, after a customer successfully places an order under the system's rules, the `orders` module can publish `OrderPlaced` (the order has been placed). The `notifications` module uses that information to send a notification; the `inventory` module can prepare a follow-up stock reservation step if the workflow allows. Consumers **react to a business reality**, rather than receiving a disguised method invocation.

This lesson falls within the scope of **SPRING_MODULITH_APPLICATION_EVENTS**: organizing communication across Spring Modulith modules via application events to reduce coupling, protect business boundaries, and build publisher/listener flows accounting for after-commit execution, event publication persistence, retries, testing, and observability.

After this lesson, you will be able to:

- Distinguish an event that **has already occurred** from commands, intents, and prospective states.
- Name events in the **past tense**, pinpointing the exact business boundary the event confirms.
- Select minimal, immutable payload data with sufficient context for consumers to understand the event.
- Distinguish **an event created inside a transaction** from **a committed transaction** and **a processed consumer**.
- Design publishers and listeners in Spring Modulith, handle errors, and prevent duplicate processing.
- Write tests and observe event flows across modules.

> **Core Principle:** When someone reads an event's name and payload, they should understand **what happened** and **its business meaning** without needing to know which consumers will handle it.

## 2. How Do Commands, Events, and State Differ?

Three concepts are frequently conflated:

| Concept | Question It Answers | Timing / Semantics | Example |
|---|---|---|---|
| **Command** | "What should be done?" | Intent/request; can succeed or fail | `PlaceOrder`, `ReserveStock`, `CancelOrder` |
| **Domain event** | "What happened?" | Business fact confirmed by the authoritative module | `OrderPlaced`, `StockReserved`, `OrderCancelled` |
| **State** | "What is it like right now?" | Current snapshot/status being stored | `Order.status = PLACED`, `Stock.available = 12` |

Suppose the application receives a `PlaceOrder` command. **Receiving an order placement request** does not mean **the order has been successfully placed**. Only after validating rules and transitioning to a valid state can the module emit `OrderPlaced`.

```mermaid
flowchart LR
    A["Command: PlaceOrder"] --> B["Check business rules"]
    B --> C{"Valid?"}
    C -->|"Yes"| D["Update order state"]
    D --> E["Fact: OrderPlaced"]
    C -->|"No"| F["Reject request or record a failure fact if domain requires"]
    E --> G["Consumers react"]
```

A simple input validation failure does not necessarily warrant a domain event. However, if the system **records a declined payment** as a business event requiring an audit trail, `PaymentDeclined` is a genuine event: it describes an outcome that occurred, not merely an exception.

Avoid assuming that any word ending in `Requested` is a command. For instance, `RefundRequested` can be an **event** if a refund request has been created and persisted, whereas `RequestRefund` is a **command** asking the system to create that request. The distinction lies in **semantics and established state**, not just English phrasing.

### 2.1. Why "Already Happened" Matters to Modules

When events describe facts:

1. **The publisher retains decision authority:** `orders` confirms the order was placed according to its own rules.
2. **Consumers retain reaction autonomy:** `notifications` decides on its own whether to send an email, which template to use, and how to handle errors.
3. **The publisher is not forced to know consumers:** `orders` does not need to inject `EmailService` or call `InventoryService` directly just to notify them.
4. **New consumers can be added easily:** an analytics module can listen to `OrderPlaced` without requiring changes to publisher logic, provided the event contract remains satisfied.

Conversely, if a publisher emits `SendConfirmationEmail` or `UpdateInventory`, it is instructing other modules on what to do. That may be a valid command in an explicit orchestration architecture, but it should not masquerade as a domain event to claim loose coupling.

## 3. Naming Events in the Past Tense

An event name should express **a specific completed business change** to the degree the module can genuinely guarantee.

| Name to Consider | Promised Semantics | Misleading Name | Why to Avoid |
|---|---|---|---|
| `OrderPlaced` | The system recorded the order placement | `PlaceOrderEvent` | Named after the requested action; unclear if command or fact |
| `OrderCancelled` | The order transitioned cleanly to cancelled status | `CancelOrderEvent` | Does not say whether the action succeeded |
| `PaymentCaptured` | Funds were captured per the payment gateway | `ProcessPayment` | Too generic and sounds imperative |
| `StockReserved` | An inventory reservation was recorded | `ReserveStockEvent` | Does not express the outcome |
| `ShipmentDispatched` | The parcel was handed over for shipping | `ShipOrder` | Suggests a command to execute next |
| `EmailDeliveryFailed` | An email delivery failure was recorded | `RetryEmail` | Suggests a future action |

There is not just one universally right event name for an action. `OrderSubmitted`, `OrderPlaced`, and `OrderConfirmed` can carry **three distinct meanings** depending on the business:

- `OrderSubmitted`: the customer submitted an order request and the app logged it.
- `OrderPlaced`: the order was created under the system's ordering conditions.
- `OrderConfirmed`: the order met final confirmation rules, such as payment/inventory acceptance if required by the domain.

If payment has not occurred, never emit `OrderPaid`; if the system only created a reservation request, never emit `StockReserved`. **An event name is a semantic commitment** that consumers will rely on.

### 3.1. How to Test an Event Name

Read this sentence aloud: **"An [event] occurred because [business rule] was satisfied."**

A good name answers:

- **What** happened? E.g., "an order was cancelled."
- **Where** in the domain? E.g., order, payment, reservation.
- **Who has authority to confirm it?** E.g., `orders`, `payments`, `inventory`.
- **To what extent is it complete?** E.g., "dispatched" differs from "delivered."

If the name needs an explanation like "this is just a request consumers should try to fulfill", consider modeling it as a command or a `...Requested` event meaning **the request was recorded**, paired with its own outcome flow.

## 4. "Happened in the Past" Does Not Mean "Everything Is Done"

An event confirms only **the fact described by that event itself**. It does not necessarily mean the entire broader business process has finished.

For example, after `OrderPlaced`, the system may not yet have reserved stock, captured funds, or sent an email. Those tasks are **downstream consequences or subsequent steps** that can emit their own events:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as orders
    participant I as inventory
    participant P as payments
    participant N as notifications
    C->>O: PlaceOrder (command)
    O->>O: Record order PENDING
    O-->>I: OrderPlaced (post-commit fact)
    O-->>P: OrderPlaced (post-commit fact)
    O-->>N: OrderPlaced (post-commit fact)
    I->>I: Process reservation request
    I-->>O: StockReserved / StockReservationRejected
    P->>P: Process payment
    P-->>O: PaymentSucceeded / PaymentFailed
    O->>O: Decide next status
```

This diagram illustrates a **multi-step workflow**: publishing post-commit events and reacting does not create a cross-module atomic transaction. If the UI returns `CONFIRMED` before inventory/payment processing completes while business rules require those steps to succeed, the state model is wrong. Use `PENDING` or an equivalent intermediate state until conditions finish, and provide timeouts, retries, compensation, or failure handling.

A well-designed event also does not impose an imperative "every consumer must handle this" if the business does not require it. Analytics may log `OrderPlaced`; notifications may send an email; each module maintains its own lifecycle and reliability level.

## 5. Choosing Event Content: An Immutable Fact with Sufficient Context

Events typically carry two groups of information:

- **Business payload**: data describing the fact that occurred, such as `orderId`, `customerId`, or locked-in total if consumers need it.
- **Metadata**: information aiding tracing/recovery, such as `eventId`, `occurredAt`, schema version, or correlation ID.

Example Java `record` for a public event in the `orders` module:

```java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        int schemaVersion
) {
    public OrderPlaced {
        if (eventId == null || orderId == null || occurredAt == null) {
            throw new IllegalArgumentException("Event metadata must be present");
        }
        if (schemaVersion < 1) {
            throw new IllegalArgumentException("schemaVersion must be positive");
        }
    }
}
```

A `record` is a convenient way to build an event **without setters and immutable at a shallow level**. If the payload contains collections or mutable objects, make defensive copies or choose immutable data types. The example above uses immutable types (`UUID`, `Instant`, primitive int).

Meanings of these fields:

| Field | Purpose | Notes |
|---|---|---|
| `eventId` | Identifies one occurrence of the fact | Supports per-event tracing/deduplication; not automatically a business key |
| `orderId` | Identifies the referenced order | Consumers may use it as a key for "once per order" side effects |
| `occurredAt` | Timestamp when the fact originated in the domain | Distinct from when consumers receive or process it |
| `schemaVersion` | Indicates the payload contract version | Useful when managing or deserializing persisted events |

You may add `correlationId` or `causationId` when workflow tracing is genuinely needed. Avoid adding fields "just in case", especially JPA entities, secret tokens, unnecessary personal data, or entire object graphs. The more a payload depends on publisher implementation details, the harder independent module evolution becomes.

### 5.1. Events Announce Facts, Not Full Aggregate Snapshots

Example to avoid:

```java
// Avoid using a JPA Entity directly as a cross-module payload.
public record OrderPlaced(OrderJpaEntity order) {}
```

Consumers might inadvertently trigger lazy associations after the publisher's transaction closes, or couple to internal fields of `OrderJpaEntity`. A DTO/record defining a clear public contract keeps changes controlled. When consumers need additional data, you can:

1. Carry an **intentional snapshot** of required fields, subject to security and versioning rules.
2. Query a public read API of the data-owning module post-commit, if consistency and availability allow.
3. Emit a richer event when the domain has another distinct business fact to announce.

There is no rule saying "events may only contain IDs." Choose payloads based on consumer needs and ownership policies; what matters is preventing consumers from sneaking dependencies onto internals.

### 5.2. One Actual Change Must Not Become Two Unfounded Facts

If an API receives an order placement command and a repository retries a transaction, publishing two `OrderPlaced` events with different `eventId`s for **the same order that never transitioned again** can cause consumers to treat them as two distinct facts. Design event emission, transactions, and business idempotency so **one valid state transition** produces one corresponding logical fact.

However, the exact same event can be **delivered or processed multiple times** due to retries or resubmission. Therefore, separate two concepts:

- **Unique business event**: one `eventId`/fact.
- **Delivery attempts by the system to a consumer**: may be greater than one.

That is why listeners must be idempotent even though the event record itself is immutable.

## 6. In Spring Modulith, When Is a "Past" Event Published?

Two points in time must be distinguished: **the business moment updating state inside the transaction** and **the database commit making that change durable**.

Consider the `orders` module:

```java
package com.example.shop.orders;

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
    public UUID place(PlaceOrderCommand command) {
        // Domain rules validate that the order can be placed.
        Order order = orders.save(Order.createPlaced(command));

        // Event represents the state just established in the transaction.
        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                clock.instant(),
                1
        ));

        return order.id();
    }
}
```

`Order`, `OrderRepository`, and `PlaceOrderCommand` are illustrative types of the `orders` module. For a runnable project, define them along with a `Clock` bean, transaction manager, and persistence setup.

The `place` method creates the event right after the domain accepts the order state. Yet when `publishEvent` is called, **the transaction may not have committed yet**. This leads to two outcomes:

| Scenario | Order Data | Event Created/Published in Code | Correct Consequence for Post-Commit Side Effects |
|---|---|---|---|
| Transaction commits successfully | Order durably persisted | Yes | Post-commit listeners may begin processing |
| Transaction rolls back due to exception/rule violation | Order not durably persisted | `publishEvent` may have run | `AFTER_COMMIT` listeners must not treat the event as a committed fact |

**Trap:** If you use a synchronous `@EventListener` to send an email immediately at `publishEvent`, the email may be sent **before commit**. If the transaction later rolls back, the email becomes an invalid business side effect. Therefore, for post-processing consumers, use post-commit transactional listeners or an appropriate integration mechanism.

### 6.1. Three Distinct Moments

```mermaid
sequenceDiagram
    participant O as OrderService
    participant D as Database transaction
    participant E as Spring Event infrastructure
    participant L as Module listener
    O->>D: save(order)
    O->>E: publishEvent(OrderPlaced)
    Note over O,E: Event published in code; TX still open
    O->>D: commit
    alt Commit succeeds
        D-->>E: AFTER_COMMIT
        E-->>L: Deliver event for processing
        L->>L: Execute side effect and record completion
    else Rollback
        D-->>E: TX rollback
        Note over E,L: AFTER_COMMIT listener does not run
    end
```

In this system, `OrderPlaced` **means the fact that the order was placed per domain rules and committed successfully** to post-commit consumers. Constructing the record before commit is an implementation detail of publishing within the transaction; it does not alter the event's guarantee to consumers.

Crucially, standard event mechanisms do not make sending an email, calling an external API, or writing to another system part of the original database transaction. After commit, a consumer failure **does not automatically roll back the order**.

## 7. Consumers Receive the Fact and Decide Their Own Reaction

Spring Modulith integrates with Spring Framework's application events mechanism. The publishing module uses `ApplicationEventPublisher`; consuming modules can declare `@ApplicationModuleListener`:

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
    void on(OrderPlaced event) {
        notifications.sendOrderReceivedOnce(
                event.orderId(),
                event.eventId()
        );
    }
}
```

The example assumes `NotificationService` implements a retry-safe notification operation. The `@ApplicationModuleListener` annotation combines post-commit transactional listening, asynchronous execution, and a dedicated transaction for the listener in supported versions. Async/transaction infrastructure must be configured accordingly, and an event publication store must be chosen separately if the application requires reliable crash recovery.

Semantic differences between annotations:

| Listener | Timing | Implications for Fact Events |
|---|---|---|
| `@EventListener` | Invoked synchronously by default at `publishEvent` (unless separately configured async) | Can execute **before commit**; be careful with side effects |
| `@TransactionalEventListener` with `AFTER_COMMIT` | Only after the originating transaction commits | Respects the boundary of durably committed facts |
| `@ApplicationModuleListener` | Modulith convenience for post-commit, asynchronous listeners in a new transaction | Suitable for post-processing across application modules |

`@TransactionalEventListener` defaults to `AFTER_COMMIT`. If an event is published **without an active transaction**, this listener generally does not execute unless `fallbackExecution` is enabled. When post-commit semantics are required, ensure the publisher actually runs within an appropriate transaction.

### 7.1. Separating the Publisher from Consumer Tasks

A proper publisher:

```java
events.publishEvent(new OrderPlaced(
    eventId, order.id(), occurredAt, 1
));
```

A hard-to-maintain publisher assuming consumer behavior:

```java
// Avoid turning an event into a renamed command to send email.
events.publishEvent(new SendOrderEmail(order.id()));
```

In the second snippet, `SendOrderEmail` represents a command-style message. If an integration model genuinely needs to send commands, call it a command explicitly and define ownership, success/failure protocols, and timeout handling; do not call it a domain event simply because it travels through `publishEvent`.

### 7.2. Consumers Must Not Read More Into an Event Than It Asserts

`OrderPlaced` tells you an order was recorded, not that funds were captured or goods were shipped. A consumer sending a "Payment completed" email based solely on `OrderPlaced` is wrong. For that email, depend on an accurate fact such as `PaymentCaptured` or `OrderConfirmed` once the authoritative module guarantees the corresponding condition.

Whenever adding a new consumer, check: "Can this consumer make its decision using only the promised meaning of the event?" If not, either the contract or the business flow needs adjustment.

## 8. Past Facts and Reliable Delivery Are Two Separate Problems

The fact that an event describes something that already happened **does not mean it will automatically be processed exactly once**. Real-world failure points include:

1. The originating transaction commits successfully.
2. The application stops before the listener starts processing.
3. The listener encounters a network error while sending the email.
4. The side effect succeeds, yet the listener crashes before recording completion.
5. Upon recovery, the exact same event is delivered again.

Therefore, you must design **both the semantic model and the delivery model**.

### 8.1. Event Publication Registry

Spring Modulith provides a mechanism to track **event publications to listeners**. With appropriate persistence configuration, incomplete publications can be stored to detect, inspect, and attempt reprocessing. Available storage options, schemas, and replay/resubmission APIs should be verified for your Spring Modulith version.

Example logical status for one `OrderPlaced` event with two listeners:

| Fact | Consumer | Processing Status | Sensible Action |
|---|---|---|---|
| `event-123` | `notifications` | Completed | No reprocessing needed |
| `event-123` | `analytics` | Incomplete | Inspect error, schedule replay/resubmit per configured mechanism |

**Distinction:** "persisting a publication" and "automatically retrying" are two different capabilities. Do not assume every Spring Modulith starter/version enables infinite retries or recovers every application failure automatically.

When crash recovery is needed, evaluate a publication persistence starter (such as JDBC or JPA where appropriate), schema migrations, transaction infrastructure, event serialization, and monitoring for stuck publications. If events must go to an external broker, design an appropriate adapter/outbox; plain `ApplicationEventPublisher` does not guarantee broker delivery.

### 8.2. Consumers Must Be Idempotent

A listener can be invoked again after an error. Ensure duplicate execution does not produce invalid business effects:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    // Illustrative API: use a business key/unique constraint to prevent duplicate processing.
    notifications.sendOrderReceivedOnce(event.orderId(), event.eventId());
}
```

`sendOrderReceivedOnce(...)` is an illustrative API, not a library method. An implementation must choose a deduplication key matching **the semantics of the side effect**:

- If the rule is "send at most one confirmation email per order", the key might be `(orderId, notificationType)`.
- If the rule is "process each fact once", you can use `(consumerId, eventId)`.
- If an external system supports idempotency keys, pass the appropriate key in the outbound request.

A check like `if (!exists) insert(...)` without a unique constraint or atomic condition can still race under concurrent retries. For external side effects outside the database, account for the window between "send succeeded" and "marked as sent." Never claim exactly-once processing when underlying delivery is *at-least-once*.

### 8.3. Event ID, Business ID, and Correlation ID

These three IDs are not interchangeable:

| ID | Question Solved | Example |
|---|---|---|
| `eventId` | Is this **the exact same fact** being redelivered? | `event-123` |
| `orderId` | Which **order** is this fact about? | `order-45` |
| `correlationId` | Which **business workflow/request chain** does this fact belong to? | `checkout-789` |

One order can legitimately have multiple events (`OrderPlaced`, `OrderCancelled`), so never use `orderId` to claim every event for that order is a duplicate. Conversely, a side effect like "one confirmation email per order" may need keying by order and email type rather than by event ID.

## 9. Temporal Semantics and Event Ordering

Past-tense names evoke a single neat timeline, yet delivery across listeners can be **asynchronous, delayed, reprocessed, or out of order**.

Suppose `orders` emits:

```text
t1: OrderPlaced(order-42)
t2: OrderCancelled(order-42)
```

A slow consumer could process `OrderCancelled` before `OrderPlaced` without an explicit ordering guard. Never rely solely on `occurredAt` to assert strict global order: clocks can drift, timestamps have finite precision, and occurrence time differs from commit time and delivery time.

When ordering truly matters, consider:

- A monotonically increasing aggregate version (`orderVersion`) or sequence defined by the data owner.
- Consumers detecting stale/duplicate events and querying current state via a public contract when needed.
- Designing a state machine that rejects invalid transitions.
- Ordering and coordination guarantees from the transport, when using a transport with explicit ordering contracts.

Do not invent global ordering or derive sequence numbers from timestamps if business rules only require ordering within **a single aggregate**.

## 10. Evolving Published Events

An event is a contract relied upon by multiple consumers; once emitted and potentially stored in the publication registry, schema changes can impact **both running consumers and older unprocessed events**.

For example, `OrderPlaced` initially has `eventId`, `orderId`, and `occurredAt`. When adding `customerSegment` or renaming a field, check:

- Can older consumers read the new event?
- Can previously persisted events still deserialize after deploying new code?
- Is a default value for a new field **business-accurate**, or merely a hack to pass deserialization?
- Do you need two parallel event versions, an upcaster/publication data migration, or a multi-step rollout plan?

### 10.1. Name Changes Reflecting *Semantic* Changes

Do not keep the name `PaymentSucceeded` if the business shifts its meaning from "payment authorization succeeded" to "funds actually captured" while payloads/consumers still expect the old meaning. When semantics diverge, prefer sharper names such as `PaymentAuthorized` and `PaymentCaptured`.

Adding a field may be structurally backward-compatible yet still break the contract if the fact's meaning changed. **Schema compatibility does not equal semantic compatibility.**

### 10.2. Do Not Turn Domain Events Into Technical Logs

A business event does not need to capture every method call, database query, or email rendering duration. That data belongs in technical logs, traces, and metrics. For example:

| Information | Domain Event? | Rationale |
|---|---|---|
| `OrderCancelled` | Usually yes | Meaningful business change for consumers |
| `PaymentCaptured` | Usually yes | Payment fact requiring coordination with other modules |
| `RepositorySaveFinished` | Usually no | Persistence detail with little business meaning |
| `HttpRequestStarted` | Not necessarily | Observability telemetry, not directly a domain fact |
| `EmailDeliveryFailed` | Possibly yes | Valid if notification failure is a business fact requiring reaction |

## 11. Testing: Verifying the Fact, Commit, and Reprocessing

Event tests should not stop at checking that the publisher called `publishEvent`. For past-tense events, distinguish **the fact being decided**, **the transaction committing**, and **consumers processing**.

### 11.1. Testing That the Publisher Emits the Right Fact

Spring Modulith supports `@ApplicationModuleTest` and observing `PublishedEvents` (with the appropriate test starter dependency):

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderModuleTests {

    @Autowired OrderService orders;
    @Autowired PublishedEvents publishedEvents;

    @Test
    void publishesOrderPlacedAfterValidBusinessTransition() {
        // Illustrative fixture, to be defined in the project.
        PlaceOrderCommand command = OrderFixtures.validCommand();

        var orderId = orders.place(command);

        assertThat(publishedEvents.ofType(OrderPlaced.class))
                .anySatisfy(event -> {
                    assertThat(event.orderId()).isEqualTo(orderId);
                    assertThat(event.schemaVersion()).isEqualTo(1);
                });
    }
}
```

This test verifies that the event was emitted with a payload matching the business action. It **does not yet prove the transaction committed** or that asynchronous listener side effects finished.

### 11.2. Testing the Commit Boundary

With `@ApplicationModuleListener` or `@TransactionalEventListener(phase = AFTER_COMMIT)`, test two cases:

1. **Successful commit:** The consumer receives the fact and executes the side effect.
2. **Rollback:** Post-commit consumers do not execute side effects for unpersisted data.

Note: a test method annotated with `@Transactional` typically rolls back at the end in Spring Test. If the test never actually commits, after-commit listeners will not run as expected. Ensure the transaction commits or use appropriate transaction test support.

For async listeners, wait for a **business condition with a timeout**—such as notification status transitioning to `SENT`—rather than a fixed `Thread.sleep(...)`.

### 11.3. Testing Duplicates and Failures

Add cases such as:

| Scenario | What to Verify |
|---|---|
| Sending the same `eventId` twice | Consumer produces no duplicate side effects when contract requires |
| Same `orderId` with two distinct facts | Consumer does not mistake a valid event for a duplicate |
| Listener throws an exception | Incomplete publication is detected via the configured registry |
| Replay after partial consumer processing | Idempotency prevents invalid business state |
| Deserializing an older event payload version | Consumer/deserializer stays compatible or migrates cleanly |
| Two events for the same aggregate arrive out of order | Consumer detects/resolves them validly |
| Event published outside a transaction | Listener behavior matches `fallbackExecution` and design |

If the event triggers external systems (email, payment), integration tests should explicitly simulate send success/failure and crashes right when recording outcomes.

## 12. Observing Events as Facts with a Delivery Lifecycle

An event that "already happened" passes through multiple technical stages. When debugging, track them separately:

```mermaid
flowchart TD
    A["Business transition"] --> B["Event created / published"]
    B --> C{"DB transaction?"}
    C -->|"Commit"| D["Publication awaiting consumer"]
    C -->|"Rollback"| X["Do not deliver to AFTER_COMMIT listener"]
    D --> E["Listener processing"]
    E --> F{"Succeeded?"}
    F -->|"Yes"| G["Record publication completed"]
    F -->|"Error"| H["Publication still pending"]
    H --> I["Investigate, controlled retry / resubmission"]
    I --> E
```

Useful operational signals:

| Signal | Helps Answer |
|---|---|
| `eventId`, event type, `orderId` | Which fact is the consumer processing? |
| `occurredAt`, receive/process timestamps | How delayed was the fact? |
| Correlation/trace ID | Which request or workflow originated the event? |
| Listener identity | Which module received the event? |
| Count of incomplete publications | Is there a backlog needing recovery? |
| Listener error, retry count | Why hasn't the event finished processing? |
| Processing duration and executor queue | Is the async pipeline or an external service congested? |

Never log full payloads containing personal data or secrets. Availability of automatic metrics/tracing spans depends on version, starters, and configuration; where absent, add instrumentation at publisher/listener boundaries and around the registry.

Do not mistake seeing `publishEvent(OrderPlaced)` in logs as proof that listeners succeeded. You need logs, metrics, and registry visibility for downstream steps.

## 13. Common Modeling Mistakes

| Mistake | Why It Is Wrong or Risky | Fix |
|---|---|---|
| Naming an unprocessed request `PlaceOrderEvent` | Unclear whether it is a command or a fact | Use `PlaceOrder` for commands, `OrderPlaced` for facts |
| Publishing `PaymentCaptured` when capture merely started | Claims a false business state | Emit `PaymentCaptureRequested` if request was recorded; `PaymentCaptured` once confirmed |
| Sending emails from a synchronous pre-commit `@EventListener` | Transaction may roll back after the side effect | Use a post-commit listener when the action depends on committed data |
| Letting consumers read `orders.internal.OrderRepository` | Leaks internal models, increases coupling | Use public event contracts or an appropriate public read API |
| Putting JPA entities in payloads | Lazy loading issues, schema coupling, tricky serialization | Use immutable event DTOs/records with necessary fields |
| Naming every event `SomethingChanged` | Forces consumers to guess what changed | Publish events representing specific business facts |
| Treating retries as exactly-once processing | Events can be redelivered after failures | Design idempotency with keys and atomic updates |
| Treating `OrderPlaced` as "paid" | Consumers infer beyond what the event promises | Define events aligned with actual state boundaries |
| Assuming async consumers run in order | Executors/scheduling/retries can reorder execution | Use versions/sequences or stale-event rules where required |
| Changing payloads while forgetting stored events | Replaying older events may fail | Plan schema evolution, compatibility, and migrations |

## 14. Practice Exercises

### Exercise 1 — Turning Commands into Facts

Classify the following names as *command*, *domain event*, or *unclear semantics*: `SendEmail`, `InvoiceIssued`, `MakePayment`, `PaymentDeclined`, `ProductUpdated`, `StockReservationRequested`, `RequestRefund`.

**Task:** For unclear names, describe **the before/after business states** and who holds confirmation authority. Rename any command that was mislabeled as an event.

**Hint:** `InvoiceIssued` is a fact once the invoice is genuinely issued; `MakePayment` is a command; `StockReservationRequested` can be a fact if a reservation request was recorded, yet it does not mean stock has been reserved.

### Exercise 2 — Designing a Public Event

Given the flow: "User submits a cancellation request; the system accepts the cancellation and saves the state, then releases stock and sends an email."

Design:

1. The cancellation request command.
2. The past-tense event confirming successful cancellation.
3. The required payload with `eventId`, `orderId`, and `occurredAt`.
4. Listeners for `inventory` and `notifications`, each owning its own responsibility.
5. Tests covering rollback and duplicate handling.

Add a follow-up question if the rule is "cancellation is allowed only after refund completes": when should the cancellation event be published so it **never asserts a fact that has not occurred yet**?

### Exercise 3 — Tracing an Event Delivery Failure

Suppose logs show `OrderPlaced(eventId=abc)` was published, the order committed, the listener sent the email successfully, and the process crashed before marking the publication complete. After replay, the customer received two emails.

Explain:

- Why is the event name still accurate despite duplicate delivery?
- Why doesn't the publication registry alone prevent duplicate emails?
- Which idempotency key fits the rule "one confirmation email per order"?
- Which logs/metrics are needed to investigate and verify the fix?

## 15. Summary

A **past-tense domain event** is an assertion about a business fact that has already happened, published by the module owning that fact. Accurate names such as `OrderPlaced`, `PaymentCaptured`, or `StockReserved` help consumers understand **what occurred**, limit coupling to publishers, and evolve independently via application events.

In Spring Modulith, an event can be instantiated and passed to `publishEvent` **before the transaction commits**; post-commit consumers should react only to durably persisted facts. After commit, listener execution is a separate stage that can fail, lag, or repeat. Consequently, **accurate event semantics, commit boundaries, the event publication registry, retries, idempotency, testing, and observability** must be designed together for reliable inter-module communication.
