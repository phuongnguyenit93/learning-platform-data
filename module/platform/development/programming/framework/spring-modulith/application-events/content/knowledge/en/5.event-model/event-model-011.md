# Goals of Events in Spring Modulith

In a multi-module application, a single business action often triggers several reactions. When a customer successfully places an order, the system may need to send an email, update statistics, credit reward points, or initiate fulfillment. If the `ordering` module directly invokes services across all those modules, every new feature adds another dependency into the order-placement flow.

**The core goal of an event is to announce a business-meaningful fact so interested components decide on their own how to react, while the publisher remains unaware of the list or implementations of receivers.** With Spring Modulith, application events achieve this inside a modular monolith, where modules run in the same Spring Boot application while maintaining distinct business boundaries.

This lesson belongs to the **Event Model** chapter within the `SPRING_MODULITH_APPLICATION_EVENTS` module: organizing inter-module communication with application events to reduce coupling and protect business boundaries. Starting from that goal, we determine when to use events, when not to, how to choose post-commit timing, and what conditions are required for reliable delivery via the registry, retries, testing, and observability.

## 1. What Should You Be Able to Do After This Lesson?

- Explain *why* a business operation should emit an event, rather than merely knowing how to call `publishEvent(...)`.
- Identify specific goals: reducing source-code coupling, separating responsibilities, adding independent reactions, and controlling transaction boundaries.
- Distinguish **architectural goals** from **runtime guarantees**: publishing does not mean committed, listeners finished, or messages durably delivered.
- Choose among events, direct calls, commands, and integration messages based on the outcome the business needs.
- Design an event contract enabling consumers to understand the fact that occurred without accessing the publisher's internals.
- Define testing and observability criteria to verify whether an event genuinely delivers its intended benefits.

## 2. An Event Must Answer: "What Happened?"

An **event** represents an occurrence that already happened within a business scope. Examples:

| Event | What Has Happened | Parties That May Care |
| --- | --- | --- |
| `OrderPlaced` | The system accepted an order under business rules | Notifications, analytics, fulfillment preparation |
| `PaymentCaptured` | A payment capture transaction was confirmed | Ordering, billing, accounting |
| `InventoryReserved` | Stock was reserved for a specific request | Ordering, shipping |
| `CustomerRegistered` | A customer registered successfully | Onboarding, promotions, analytics |

Event names usually express a **past outcome**, not an action request. `OrderPlaced` describes a fact; `SendOrderEmail` tells a party to do work, so semantically it aligns closer to a **command**.

A useful event answers three questions: **what happened**, **which business entity it happened to**, and **why other modules need to know**. The event does not need to list the actions each listener must perform.

For example, the following record is a simple event contract:

~~~java
package com.example.shop.ordering.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

`OrderPlaced` is a Java record and can be published directly by Spring as an application event without extending `ApplicationEvent`. `eventId` identifies the event, `orderId` identifies the order, and `occurredAt` captures when the business recorded the event. When the same event is reprocessed, `eventId` must remain stable.

Crucially, the name `OrderPlaced` must have a consistent meaning in the domain model. If "placed" means *order request accepted*, the event must not be interpreted as *paid* or *shipped*. Clear naming keeps consumers from relying on hidden assumptions.

## 3. First Goal: Reducing Dependencies of the Publishing Module

### 3.1. The Problem with Calling Multiple Modules Directly

Suppose the order-placement flow initially only sends an email:

~~~java
public void placeOrder(PlaceOrderRequest request) {
    UUID orderId = orderService.save(request);
    notificationService.sendConfirmation(orderId);
}
~~~

Later, analytics and loyalty points are added:

~~~java
public void placeOrder(PlaceOrderRequest request) {
    UUID orderId = orderService.save(request);
    notificationService.sendConfirmation(orderId);
    analyticsService.recordOrder(orderId);
    loyaltyService.awardPoints(orderId);
}
~~~

This is **illustrative code showing poor structure**, not a complete service. Every new consumer forces the ordering module to know another service and add orchestration logic. Failure in one consumer can also immediately disrupt order placement if transaction timing and error policies are not separated.

### 3.2. Solution via a Public Event

With application events, the ordering module simply announces the fact:

~~~java
events.publishEvent(new OrderPlaced(
        UUID.randomUUID(),
        orderId,
        clock.instant()
));
~~~

`notification`, `analytics`, and `loyalty` independently register listeners for `OrderPlaced`. When adding a fourth consumer, you typically only implement the receiving module without modifying call lists inside the publishing service.

~~~mermaid
flowchart LR
    O["ordering<br/>Save order"] --> P["ApplicationEventPublisher<br/>OrderPlaced"]
    P --> N["notification<br/>Send confirmation"]
    P --> A["analytics<br/>Record metrics"]
    P --> L["loyalty<br/>Calculate reward points"]
~~~

The diagram shows **information flow**, not a claim that listeners run simultaneously or complete exactly once.

**Architectural goal:** add or modify an independent reaction without `ordering` importing any consumer implementations. This benefit can be verified by inspecting module dependency directions.

### 3.3. Reducing Coupling Does Not Mean Zero Dependencies

Consumers still need to understand the type and semantics of `OrderPlaced`. This is an intentional **contract dependency**. If the publisher changes `orderId` incompatibly, consumers can be impacted.

Hence, the goal is not eliminating all dependencies, but **anchoring dependencies on a stable public contract**, avoiding access to internal classes such as `OrderingService`, `OrderRepository`, or `OrderEntity`.

## 4. Second Goal: Protecting Business Boundaries and Responsibilities

Each module should own its own decisions and data:

| Module | Owns Decisions | Should Not Know |
| --- | --- | --- |
| `ordering` | When an order is accepted and `OrderPlaced` is valid | How emails are sent or dashboards computed |
| `notification` | What content to send and via which channel | `ordering`'s internal entities/repositories |
| `analytics` | How metrics are aggregated and reports updated | How `ordering` opens transactions or uses JPA |
| `loyalty` | Point-awarding rules and duplicate-award prevention | How the publisher invokes other listeners |

An event contract should reside in an API exposed by the source module. Under Spring Modulith's default module conventions, you can place the record in `ordering`'s root package or expose subpackage `ordering.events` via a named interface:

~~~java
// com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
~~~

The `notification` module can restrict dependencies to this event group:

~~~java
// com/example/shop/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ordering::events"
)
package com.example.shop.notification;
~~~

`ordering::events` declares that `notification` may depend only on the `events` named interface of `ordering` per the specified constraint. The Java compiler does not enforce all Spring Modulith rules on its own; running an architecture test with `ApplicationModules.verify()` catches unauthorized access to internals or disallowed dependencies.

**The goal is achieved when:** each consumer understands only the published contract, owns its own side effects, and never requires the publisher to expose full object graphs or internal repositories.

## 5. Third Goal: Letting Multiple Reactions Evolve Independently

An event can have **zero, one, or many listeners**. `ordering` simply emits `OrderPlaced`; each listener addresses its own purpose:

~~~text
OrderPlaced
  ├── notification: send confirmation info
  ├── analytics: increment accepted order count
  ├── loyalty: award points once conditions pass
  └── audit: append trace record
~~~

This property is especially valuable when:

1. Multiple parties must react to the same fact.
2. Reactions evolve at different speeds and follow different error-handling policies.
3. The publisher does not need to wait for all reactions to finish before returning the initial business result.
4. Additional consumers may be added in the future.

However, **multiple consumers** also make the system harder to observe: the same event can succeed in `analytics` yet fail in `notification`. Track outcomes per listener rather than equating "event published" with "all post-processing complete."

When an action has exactly one responsible party, must finish before returning, and the caller needs to know success or failure, a **facade call or command with response** expresses the need better. Using events is not a goal in itself.

## 6. Fourth Goal: Separating Core Decisions from Post-Commit Reactions

An order is valid only once mandatory checks pass and primary data is persisted successfully. Sending emails or updating statistics are typically **secondary actions after the primary business step succeeds**. Therefore, one goal of events is letting them occupy separate transaction boundaries.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as ordering
    participant DB as Database
    participant E as Spring events
    participant N as notification
    C->>O: placeOrder()
    O->>DB: Save order in transaction
    O->>E: publish OrderPlaced
    O->>DB: Commit transaction
    DB-->>O: Commit succeeded
    O-->>C: Return orderId
    E-->>N: AFTER_COMMIT listener
    N->>N: Send notification
~~~

The diagram illustrates a **post-commit listener** approach. Exact ordering between returning the response and starting an asynchronous listener varies by executor/runtime configuration; what is certain is that an `AFTER_COMMIT` listener reacts only after the source transaction commits successfully.

### 6.1. Publishing Does Not Mean the Transaction Committed

Inside a `@Transactional` service, `publishEvent(...)` may be called **before commit**. With a default synchronous `@EventListener`, the listener typically executes immediately upon publish and may run side effects before the transaction finishes. If the transaction later rolls back, the external side effect already happened.

For tasks that must run only after the order commits, you can use `@TransactionalEventListener`:

~~~java
import org.springframework.context.event.EventListener;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(OrderPlaced event) {
    // React only after a successful commit.
}
~~~

`@TransactionalEventListener` defaults to the `AFTER_COMMIT` phase as well; specifying the phase explicitly makes intent clear. If published without an active transaction, this listener does not run by default unless `fallbackExecution` is enabled.

### 6.2. Spring Modulith Supports Module-Boundary Listeners

Spring Modulith provides `@ApplicationModuleListener`, an annotation combining post-commit listening, asynchronous execution, and a fresh transaction (`REQUIRES_NEW`) when corresponding execution infrastructure is enabled/configured:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;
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

`ConfirmationSender` is an abstraction owned by `notification` in this example. The `ordering` module knows nothing about the listener class or how confirmation is sent.

With post-commit listeners, **an already committed order is not rolled back** merely because a subsequent email send fails. Nevertheless, email failures still require detection, retries, compensation, or manual handling depending on criticality.

### 6.3. Do Not Defer Everything to Events

If business rules require inventory to be reserved **before accepting an order**, you cannot blindly emit `OrderPlaced` and treat reservation as an optional post-commit reaction. You may need a synchronous call/appropriate transaction, a stateful workflow, or a saga with compensation steps. Splitting transactions provides flexibility without sacrificing business invariants.

## 7. Complete Example: From Core Business Logic to Event Reactions

Suppose `ordering` owns order creation. External callers need only a public facade; the implementation has no direct dependency on consumers.

~~~java
// com/example/shop/ordering/OrderFacade.java
package com.example.shop.ordering;

import java.util.UUID;

public interface OrderFacade {
    UUID placeOrder(PlaceOrderRequest request);
}
~~~

~~~java
// com/example/shop/ordering/internal/OrderingService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderFacade;
import com.example.shop.ordering.PlaceOrderRequest;
import com.example.shop.ordering.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderingService implements OrderFacade {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    OrderingService(
            OrderRepository repository,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.repository = repository;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Override
    @Transactional
    public UUID placeOrder(PlaceOrderRequest request) {
        UUID orderId = repository.createOrder(request);

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                clock.instant()
        ));

        return orderId;
    }
}
~~~

`OrderRepository` and `PlaceOrderRequest` are sample application types: the repository must implement persistence, requests must be validated per business rules, and a `Clock` bean must be configured. The snippet shows **the event emission point** right after saving the order. `publishEvent` still happens inside the transaction; post-commit listeners are responsible for reacting at the right moment.

Adding `analytics` without modifying `OrderingService`:

~~~java
package com.example.shop.analytics.internal;

import com.example.shop.ordering.events.OrderPlaced;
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
        metrics.recordAcceptedOrder(event.eventId(), event.orderId());
    }
}
~~~

`OrderMetrics` is a service in the `analytics` module. A solid implementation can use `eventId` as an idempotency key to avoid double-counting metrics when the listener is reprocessed.

This pattern achieves its goal when `ordering` has no imports or bean dependencies on `notification` or `analytics`, while consumers depend solely on the published `OrderPlaced` contract.

## 8. Fifth Goal: Clarifying Events for Extensibility and Integration

When multiple modules share an event, the event contract becomes an **intentional shared language**. For instance, `PaymentCaptured` communicates that funds were captured without requiring listeners to know which payment gateway, SQL transaction, or provider status mechanism was used.

Inside a single modular monolith, Java objects travel via `ApplicationEventPublisher`. When notifying an external service, you can **map** an internal event to an integration event or message:

~~~mermaid
flowchart LR
    A["payment<br/>PaymentCaptured"] --> B["Application event<br/>Spring context"]
    B --> C["Externalization / adapter"]
    C --> D[("Message broker")]
    D --> E["Accounting service"]
~~~

This is an **extension path**, not default behavior. `publishEvent(...)` does not create Kafka topics, serialize JSON, or guarantee broker delivery on its own. Externalization requires selecting/configuring infrastructure, routing, payload contracts, and error-handling policies.

An integration message might use an envelope such as:

~~~json
{
  "eventId": "69e343b4-9373-40c7-a4f6-1ea4af7dff96",
  "eventType": "order.placed.v1",
  "occurredAt": "2026-11-25T08:15:00Z",
  "payload": {
    "orderId": "38841130-a2ec-42a2-89d5-c4fe72c5f165"
  }
}
~~~

The JSON envelope above is an **illustrative design**, not a format automatically imposed by Spring Modulith. What matters is that **an event expresses a business fact**, whereas a message is **a unit of data sent over a channel** and may need independent metadata or versioning.

## 9. Architectural Goals Differ from Delivery Guarantees

A common misconception is: "Using events automatically makes the system asynchronous, durable, retryable, and guaranteed to process exactly once." In reality, **events are a communication model**; runtime properties must still be designed and configured.

| Desired Property | What Events Help With | What Else Must Be Done |
| --- | --- | --- |
| Reduced coupling | Publisher emits one contract instead of calling each consumer | Keep APIs small and verify module dependencies |
| No emails sent for rolled-back orders | Lets listeners tie into transaction phases | Choose `AFTER_COMMIT` listeners and ensure a source transaction |
| Publisher does not wait for emails | Listeners can execute asynchronously | Configure async/executors, measure load, handle errors |
| No dropped reactions when listeners fail | Spring Modulith offers publication tracking | Configure registry/persistence and recovery/resubmission |
| No duplicate points awarded | Events carry stable identifiers | Design consumer idempotency and data constraints |
| Send messages to external systems | Events can serve as integration inputs | Configure externalization/brokers, serialization, retries, schema versions |
| Spot slow or failing events | Events establish observable business milestones | Add tracing, logs, metrics, and per-listener alerts |

### 9.1. What Is the Event Publication Registry For?

Spring Modulith provides the **Event Publication Registry** to track publications for compatible listeners when required persistence is configured. The registry can record pending, completed, or incomplete publications, supporting strategies to find and reprocess unfinished ones.

The business goal here is **preventing a transient listener failure from turning into forgotten work**. Yet the registry does not automatically turn every side effect into "exactly once": if a listener already sent an email before the process crashed prior to marking completion, reprocessing may send the email again.

Therefore, separate three questions:

1. **Are publications persisted durably?** Depends on registry and transaction/persistence configuration.
2. **Can listeners be re-run?** Depends on recovery mechanisms, retries, and operational settings.
3. **Is re-running safe?** Depends on business and external-service idempotency.

### 9.2. Do Not Equate Async with Durable Persistence

`@Async` offloads work onto an executor when enabled and properly configured. It does not persist executor queues to disk, guarantee retries after a crash, or replace a message broker. A "reliable" design must provide guarantees at each boundary that can fail.

## 10. Designing Events True to Their Goals

### 10.1. Names Reflecting Facts That Occurred

| Prefer | Reconsider | Rationale |
| --- | --- | --- |
| `OrderPlaced` | `SendConfirmationEmail` | First expresses a fact; second commands work |
| `PaymentCaptured` | `UpdatePaymentTable` | First is a business outcome; second leaks persistence details |
| `InventoryReserved` | `NotifyOrderingAndShipping` | First does not hardcode specific consumers |

Command-style names are not always wrong; commands are valid when you genuinely need a party to perform an action. What to avoid is calling a command an "event" while hoping for loose coupling.

### 10.2. Payloads Sufficient for Reaction Without Leaking Implementation

Events should favor value objects, enums, IDs, and essential snapshots, avoiding raw JPA entities or infrastructure types:

~~~java
// Avoid:
public record OrderPlaced(OrderEntity entity) {}

// Prefer an explicit business contract:
public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
~~~

However, **"IDs only" is not an absolute rule**. If a consumer needs state at the *moment* the event occurred and querying later could return newer values, include an appropriate snapshot in the payload. Select fields based on business needs, security, and acceptable coupling.

### 10.3. Meaningful Timestamps

`occurredAt` is when the fact was recorded, not synonymous with each listener's `processedAt` or when a message hits a broker. Those timestamps diverge under transactions, async execution, and retries. Use consistent timestamps such as `Instant`, and separate event time from processing time when designing metrics.

### 10.4. Versioning and Compatibility

A Java record may be shared by multiple modules within the same build. When changing fields or semantics, consumers must be updated. When externalizing events to independently deployed systems, manage schemas/versions and migration paths more strictly. Breaking an old contract can cause legacy consumers to misread messages even when the publisher runs without errors.

### 10.5. Idempotency from the Start

If the same `OrderPlaced(eventId=E1, orderId=O1)` is retried, consumers must recognize it is still **event E1**. For metric updates, use a `processed_events` table with a unique constraint on `(consumer_name, event_id)` inside the same transaction as the data update. For external APIs like email, check whether the API supports idempotency keys or another duplicate-mitigation approach.

## 11. When to Use Events, and When Not To

Communication choices should follow **the outcome the business requires at that moment**.

| Requirement | Usually Appropriate Pattern | Rationale |
| --- | --- | --- |
| Calculate totals and check credit limits before confirming order | Synchronous service/query or facade | Current decision needs an immediate result |
| After order commits, send confirmation email | Event + post-commit listener | Reaction to a fact that already happened |
| After order commits, update dashboard | Event + listener | Multiple consumers; delay is acceptable |
| Require inventory to reserve stock before confirming order | Command/synchronous call or stateful workflow | Must know outcome to preserve invariants |
| External accounting system needs to know funds were captured | Integration event via adapter/broker or integration API | Crosses process boundaries with transport contracts |
| Execute a mandatory sequence with compensation on failure | Orchestration/saga per business rules | Events can participate without replacing orchestration |

### Decision Questionnaire

Before introducing a new event, answer:

1. **What fact occurred?** Can it be named in the past tense and agreed upon by the domain?
2. **Who owns that fact?** Is the publisher the module responsible for deciding that state?
3. **Must the consumer return an immediate result?** If yes, fire-and-forget events may not fit.
4. **What must hold when the event takes effect?** Distinguish published in-transaction from committed.
5. **What if a consumer fails?** Should the order stay intact? Are retries or compensation needed?
6. **Can it be reprocessed?** Do the event and consumers have identifiers/idempotency mechanisms?

If you cannot answer these questions yet, do not assume adding `ApplicationEventPublisher` improves the architecture.

## 12. Proving Events Actually Achieve Their Goals

Architectural goals should be expressed as **verifiable criteria**. A test plan can combine:

| Goal | Verification Method |
| --- | --- |
| Publisher does not depend on listeners | Inspect packages/imports and run `ApplicationModules.verify()` |
| Events are permitted API contracts | Check named interfaces, `allowedDependencies`, and architecture tests |
| Emits the right event when order succeeds | `@ApplicationModuleTest` with `PublishedEvents` verifying type and payload |
| Does not react to rolled-back orders | Test creating a real transaction then rolling back; assert `AFTER_COMMIT` listener side effects never occur |
| One listener failing does not roll back committed orders | Test post-commit failure across explicit transactions |
| Safe replay | Test redelivering the same `eventId` and assert no duplicate business outcomes |
| Failed/slow publications are observable | Test and monitor registry state, logs/tracing/metrics per configuration |

Architecture test example:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTest {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Event verification example using Spring Modulith test support (assuming valid test fixtures exist):

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ordering.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderEventTest {

    @Autowired
    OrderFacade orders;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        PlaceOrderRequest request = validOrderRequest();
        UUID orderId = orders.placeOrder(request);

        assertThat(events.ofType(OrderPlaced.class))
                .extracting(OrderPlaced::orderId)
                .contains(orderId);
    }

    private PlaceOrderRequest validOrderRequest() {
        // Replace with a valid fixture for your specific application.
        throw new UnsupportedOperationException("Create project fixture");
    }
}
~~~

The second snippet illustrates **how to use the test API**; `validOrderRequest()` intentionally leaves a hook for your domain model, so it is not standalone runnable yet. `PublishedEvents` verifies that the event was emitted in the test context—it **does not prove** commit occurred, all listeners finished, or delivery was "exactly once."

When testing `AFTER_COMMIT`, note that tests wrapped in `@Transactional` that roll back at test end may never trigger post-commit listeners. Establish transaction boundaries that genuinely commit, such as via a Spring-managed service or `TransactionTemplate`. For async listeners, use appropriate awaiting utilities or assertions rather than assuming side effects occurred the instant a method returns.

## 13. Misconceptions That Derail Event Goals

| Misconception | Accurate Understanding |
| --- | --- |
| "Adding an event makes the system completely loosely coupled." | Consumers still depend on contracts; maintain proper APIs and ownership boundaries. |
| "With events, direct service calls are bad architecture." | Direct calls are right when immediate results and strict constraints are needed. |
| "`publishEvent` succeeding means the order committed." | Publish may occur before commit or be rolled back afterward. |
| "An event is a Kafka message." | Application events can execute entirely inside the JVM; externalization is a separate step. |
| "`@Async` guarantees events are never lost." | Async does not automatically provide persistence or retries. |
| "Having an Event Publication Registry gives exactly-once." | The registry tracks publications; duplicate side effects still require idempotency. |
| "Packing full entities into events makes consumers convenient." | Passing entities leaks internals, increases coupling, and triggers lazy-loading errors. |
| "If a listener fails, roll back the committed order." | Post-commit transactions are already complete; apply retry, compensation, or error policies. |
| "Testing only the publisher is enough." | Also verify transactions, listeners, reliability, and module boundaries. |

## 14. Practice Exercise: Defining Goals Before Writing Code

**Context:** An e-commerce application has `ordering`, `notification`, `analytics`, and `loyalty` modules. After an order is accepted, the latter three modules may each need to run their own tasks; however, email may fail transiently, analytics may lag, and loyalty points must never be double-awarded.

### Exercise 1 — Propose Architectural Goals

Write at least four verifiable goals:

1. `ordering` does not import implementations of `notification`, `analytics`, or `loyalty`.
2. An `OrderPlaced` event accurately expresses the business milestone "order accepted."
3. Reactions run only after a successful commit when required by the business.
4. Retrying the same `eventId` causes no duplicate side effects in consumers.

Explain why **"use as many events as possible"** is not a good goal.

### Exercise 2 — Separate Direct Calls from Events

Classify these steps as **needs synchronous result**, **event reaction**, or **orchestrated workflow**:

- Checking whether a product is still active before confirming the order.
- Calculating the order total inside the order-creation transaction.
- Sending an email after the order commits.
- Recording daily sales totals.
- Guaranteeing stock is reserved before promising delivery.
- Syncing payment records to an external accounting system.

Justify each choice in terms of invariants, transactions, latency, retries, and reliability.

### Exercise 3 — Write the Contract and Consumer

Create `OrderPlaced(UUID eventId, UUID orderId, Instant occurredAt)` in `ordering.events` and expose the `events` named interface. Publish the event in the order-creation service; write a `notification` listener depending solely on the event contract.

Verify:

- Does adding an `analytics` listener change `OrderingService` source code?
- Are there any imports of `ordering.internal` inside consumers?
- Does `ApplicationModules.verify()` pass?
- Does the listener send a notification when the order-creation transaction rolls back?

### Exercise 4 — Simulate Failures and Replay

After the order commits, simulate the email listener throwing an exception. Observe the failed publication per your system configuration; replay the same event; verify duplicate-send prevention. If your email integration lacks idempotency keys, describe the limits on preventing duplicate sends during crashes at awkward moments.

### Exercise 5 — Define Observability Data

Build a table per event tracking `eventId`, `orderId`, event type, emission time, listener name, completion status, attempt count, and processing duration. Identify which metric reveals event backlogs and which metric specifically indicates the `notification` consumer is failing.

## 15. Self-Assessment

**Q1. What is the single most important goal when `ordering` publishes `OrderPlaced`?**

To announce a business fact to interested modules while removing the need for `ordering` to know or directly invoke individual consumer implementations.

**Q2. If an operation needs an immediate result before creating an order, is an event mandatory?**

No. A synchronous facade or command with a clear contract may fit better. Events are chosen based on business requirements, not to force a specific technique.

**Q3. Why should `OrderPlaced` be exposed in the module's public API?**

Because consumers need a stable contract describing what happened. They must never import internal services, repositories, or entities from the publisher.

**Q4. Does `@ApplicationModuleListener` guarantee email sending will succeed?**

No. The annotation supports post-commit and asynchronous/new-transaction execution when configured; network failures, crashes, retries, and duplicate handling still require explicit design.

**Q5. Is an event being published and received twice always a bug?**

Not necessarily. Retries and certain delivery semantics can cause the same event to be processed again. Business logic must define and enforce idempotency rather than assuming all side effects are "exactly once."

## 16. Conclusion

The goal of events in Spring Modulith is **expressing a business fact through a public contract so other modules react according to their own responsibilities**. This communication style reduces publisher coupling, keeps module boundaries clean, and allows additional behaviors to evolve independently. When listeners run post-commit, events also separate secondary reactions from core business-deciding transactions.

Reducing coupling does not automatically mean events are delivered reliably. A production system must combine **well-defined event contracts**, **accurate transaction conditions**, **the Event Publication Registry and recovery mechanisms where needed**, **safe retries via idempotency**, and **thorough testing and observability**. Start from business goals and verify those benefits before deciding how to publish and process events.
