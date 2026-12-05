# Event-Driven Architecture Within an Application

> **Chapter:** Application Events Overview  
> **Module scope:** `SPRING_MODULITH_APPLICATION_EVENTS` — organizing communication between Spring Modulith modules using application events, reducing direct dependencies, and protecting business boundaries. This lesson focuses on **how to think about, design, and operate event-based processing flows within an application**, laying the groundwork for publishers, listeners, post-commit processing, the event publication registry, retries, testing, and observability.

## 1. Event-Driven Is a Way to Organize Behavior, Not Just an API

In an order management application, **confirming an order** can trigger several behaviors:

- The **Orders** module records that the order is confirmed.
- The **Billing** module issues an invoice.
- The **Notifications** module sends an email or push notification.
- The **Loyalty** module calculates reward points.
- The **Analytics** module updates metrics.

With a direct-call design, the order confirmation service must know every follow-up task and every dependent service:

```java
@Transactional
public void confirmOrder(UUID orderId) {
    orders.confirm(orderId);
    billing.createInvoice(orderId);
    notifications.sendConfirmation(orderId);
    loyalty.addPoints(orderId);
}
```

This example illustrates a design problem, not how you should implement sending emails inside a transaction. Whenever a reaction is added or removed, code in the Orders module has to change as well. A failure in a secondary task can drag down the primary task, and it becomes hard to tell which module owns which responsibility.

In an **event-driven** design, the Orders module publishes a business-meaningful event such as `OrderConfirmed`; each interested module reacts on its own:

```mermaid
flowchart LR
    A["Order confirmation request"] --> O["Orders\nBusiness owner"]
    O --> E(("OrderConfirmed"))
    E --> B["Billing\nCreate invoice"]
    E --> N["Notifications\nSend notification"]
    E --> L["Loyalty\nAward points"]
    E --> T["Analytics\nUpdate reports"]
```

**Event-driven architecture (EDA)** is a design approach where notable changes or occurrences are represented as events, and interested components subscribe to react to them. **In-application event-driven design** applies this mindset to components within the same application, such as Spring Modulith application modules.

An event-driven application typically separates three kinds of responsibilities:

1. **Publisher:** owns the business decision and announces the event.
2. **Event contract:** describes what happened and what data may be shared.
3. **Subscriber/listener:** owns the reaction within its own module.

Crucial point: **publishing an event does not automatically make processing asynchronous, guarantee durable delivery, or remove all dependencies**. Those properties depend on listener choices, transactions, the publication store, and overall system design.

## 2. Shifting from "Who to Call?" to "What Happened?"

Compare two ways of framing the problem:

- **Direct orchestration:** "After confirming an order, Orders must call Billing, then Notifications, then Loyalty."
- **Event-driven thinking:** "The order has been confirmed. Which modules are responsible for reacting to that fact?"

This shift frees Orders from knowing who is listening. Each module keeps its own logic and constraints while communicating through a clear contract.

| Aspect | Direct cross-module calls | Event-driven between modules |
|---|---|---|
| What does the source module know? | Knows target module APIs and when to call them | Knows which event type to publish |
| Adding a new reaction | Usually edits the source module's call flow | Adds an appropriate listener |
| Dependency relationship | Direct dependency on target services | Dependency on the event contract |
| Getting an immediate result | Natural with synchronous calls | Not suited for notification-style events |
| Controlling order | Explicit in caller code | Must be explicitly designed if business ordering exists |
| Error handling | Can propagate directly back to the caller | Depends on synchronous, post-commit, async, and retry listeners |
| Data consistency | Can share a transaction if architecture permits | Usually involves intermediate states when processed post-commit |

This does not mean every direct call is bad. When Orders needs to verify a condition **before accepting an order** and requires an immediate answer, a public cross-module API can be clearer than an event. Events fit best when the goal is to **announce that something happened** so other modules can react under their own ownership.

### 2.1. Events vs. commands and queries

| Message | Intent | Example | Expectation |
|---|---|---|---|
| **Command** | Requests an action to be performed | `ConfirmOrder` | A specific party is responsible for executing or rejecting it |
| **Query** | Requests information to be read | `GetOrderStatus` | Produces a direct result |
| **Event** | Announces what has happened | `OrderConfirmed` | Does not require a specific listener to reply |

A name like `SendEmailRequested` may represent a work request rather than a pure business event. Conversely, `OrderConfirmed` expresses a fact multiple modules may care about. Naming should help readers distinguish **a decision** from **the consequences of that decision**.

## 3. Event-Driven in a Modular Monolith vs. Distributed Systems

Spring Modulith supports building a **modular monolith**: multiple business modules with independent code boundaries and responsibilities running together inside one Spring Boot application.

```mermaid
flowchart TB
    subgraph APP["Single Spring Boot process"]
        subgraph O["Application module: Orders"]
            OP["Publisher"]
            OE["OrderConfirmed (public API)"]
        end
        subgraph B["Application module: Billing"]
            BL["Listener"]
            BS["Invoices"]
        end
        subgraph N["Application module: Notifications"]
            NL["Listener"]
            NS["Notifications"]
        end
        OP --> OE
        OE --> BL
        OE --> NL
        BL --> BS
        NL --> NS
    end
```

In Spring, `ApplicationEventPublisher` can dispatch Java objects to listeners within the **same `ApplicationContext`**. With Spring Modulith, these events provide a convenient communication mechanism between application modules.

Keep these distinct:

- **In-application events:** dispatched via Spring's event mechanism within the same process; no message broker is needed to start.
- **Cross-service events:** transmitted to another application/process via a broker, HTTP, or integration infrastructure; requires solving cross-system contracts, authentication, serialization, versioning, and delivery separately.
- **Event publication registry:** tracks publications for transactional event listeners in Spring Modulith when configured. The registry is not a general-purpose message broker.

An application can use both internal application events and publish integration events to Kafka/RabbitMQ. Never assume that merely calling `publishEvent` sends a message to a broker.

## 4. Choosing the Right Event Boundaries

In Spring Modulith, each module should own its business logic and data. The author of an event should be the module **with the authority to conclude that the event occurred**.

Examples:

| Event | Owning module | Condition for publishing | Modules that may care |
|---|---|---|---|
| `OrderConfirmed` | Orders | Order validly transitions to `CONFIRMED` | Billing, Notifications, Loyalty |
| `PaymentCaptured` | Payments | Payment capture is confirmed | Orders, Accounting |
| `InvoiceIssued` | Billing | Invoice is successfully issued | Notifications, Reporting |
| `StockReserved` | Inventory | Stock has been reserved for the order request | Orders, Shipping |

Do not let one module publish an event on behalf of another if it does not own that fact. For example, Notifications cannot decide `OrderConfirmed`, because sending an email successfully does not prove the order state changed.

### 4.1. Expose the contract, hide the implementation

Event contracts should reside in the publishing module's public API, following package conventions or named interfaces declared according to Spring Modulith rules:

```text
com.example.shop
├── orders
│   ├── OrderService.java
│   ├── OrderRepository.java
│   └── api
│       └── OrderConfirmed.java   <-- public contract
├── billing
│   ├── InvoiceService.java
│   └── OrderConfirmedListener.java
└── notifications
    └── ConfirmationListener.java
```

This is an example layout; projects may choose another way to expose module APIs. The main point is that Billing only depends on the allowed `OrderConfirmed` contract, not on Orders's internal repositories or entities.

Sample contract:

```java
package com.example.shop.orders.api;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

`eventId` identifies a single event occurrence; `orderId` is the business identifier; `occurredAt` records when the event happened. An immutable payload prevents listeners from accidentally mutating shared data. Avoid placing JPA entities/lazy proxies, large object graphs, or unnecessary sensitive data inside events.

### 4.2. An event is a fact, not an entire entity

For example, an `OrderConfirmed` event does not need to contain the entire `Customer`, `OrderLine`, and `PaymentMethod`. Include only the fields needed for the cross-module contract. If listeners strictly need data as it existed at the moment the event occurred, add a **small, semantically stable snapshot** to the payload; if they only need the latest state, they can query through an allowed API of the source module.

Both approaches involve trade-offs:

- **ID-only payload:** compact, minimal leakage, easy to maintain; listeners may need an extra read and will observe state newer than publish time.
- **Payload carrying required business data:** listeners can process independently based on the event-time snapshot, but the contract is larger and more likely to need versioning.

No single payload shape fits every use case; decide based on data requirements and module boundaries.

## 5. Sample Implementation Flow: Orders Publishes, Billing Reacts

### 5.1. Publisher owns the originating business logic

```java
package com.example.shop.orders;

import com.example.shop.orders.api.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirmOrder(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm(); // Validate state transition; do not confirm twice.

        publisher.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock)
        ));
    }
}
```

Assume `Order` is a JPA-managed entity and `confirm()` validates legal state transitions. Ensure the event is only published when **an actual state transition occurs**. If a repeated confirmation request leaves the state unchanged, depending on the business contract, the service should return an idempotent result without publishing a new event.

The publisher does not inject Billing's `InvoiceService`. Orders does not need to know whether Billing is running invoice-creation logic.

### 5.2. Listener reacts after commit

```java
package com.example.shop.billing;

import com.example.shop.orders.api.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderConfirmedListener {

    private final InvoiceService invoices;

    public OrderConfirmedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        invoices.issueIfAbsent(event.orderId(), event.eventId());
    }
}
```

Spring Modulith's `@ApplicationModuleListener` combines transactional event listening, asynchronous execution, and processing in a new transaction. Configure appropriate async execution (such as `@EnableAsync` with a resource-bounded executor). Billing's task only begins after the source transaction commits; do not expect it to have finished when `confirmOrder` returns.

Another option is `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` when you want post-commit handling without the default async combination of `@ApplicationModuleListener`. In both cases, test with **real transactions**.

### 5.3. Two timelines: source transaction and reaction transactions

```mermaid
sequenceDiagram
    participant U as Client
    participant O as Orders
    participant R as Event Registry
    participant DB as Database
    participant B as Billing
    participant N as Notifications

    U->>O: confirmOrder(id)
    O->>DB: Update Order in transaction A
    O->>R: Publish OrderConfirmed (when registry is configured)
    O->>DB: Commit transaction A
    DB-->>O: Commit succeeded
    par Post-commit listeners
        O-->>B: OrderConfirmed
        B->>DB: Create invoice in transaction B
        B-->>R: Complete Billing publication
    and Post-commit listeners
        O-->>N: OrderConfirmed
        N->>N: Send notification
        N-->>R: Complete Notifications publication
    end
    O-->>U: confirmOrder result
```

The diagram shows causal relationships; the post-commit arrows do not imply fixed completion order or timing. Marking publications complete only applies when **the registry is enabled and listeners are of a tracked type**. The registry also needs a durable event publication store to support crash recovery.

## 6. Separating Three Decisions: Coupling, Timing, and Durability

When discussing event-driven design, three distinct concerns are often conflated:

| Decision | Design question | Common options |
|---|---|---|
| **Coupling** | Does the publisher need to know consumers? | Direct call or publish event |
| **Execution timing** | Does the listener run before or after commit, on the same or a different thread? | `@EventListener`, `@TransactionalEventListener`, `@ApplicationModuleListener` |
| **Reliability** | If the listener fails or the process crashes, is the event tracked for retry? | In-memory dispatch, event publication registry, retry mechanism |

Publishing via events reduces coupling to **receivers**, but it does not automatically choose execution semantics or durability.

### 6.1. Synchronous listeners can participate in the source transaction

With default `@EventListener`, the listener runs synchronously when `publishEvent` is called. If publishing occurs inside a transaction, the listener can run before commit. An exception from a synchronous listener can propagate back to the publisher and roll back the transaction, depending on error handling.

This fits when the reaction is genuinely part of the ongoing business operation, but is inappropriate if you want emails sent **only after order confirmation succeeds**.

### 6.2. Post-commit listeners accept intermediate states

With `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener`, the source transaction completes before the listener performs its work. For instance:

1. Orders commits the `CONFIRMED` status.
2. Billing has not created the invoice yet.
3. Billing creates the invoice and commits its own transaction.

Between steps 1 and 3, the state "order confirmed without an invoice yet" is valid if the business accepts **eventual consistency**.

This model requires UIs and APIs to represent intermediate states clearly, such as `invoiceStatus = PENDING`, `ISSUED`, or `FAILED_RETRYING`. Never promise users that all post-processing tasks are complete when the order confirmation request has only committed the source business state.

### 6.3. Post-commit listeners cannot roll back source data

If invoice issuance fails in step 3, the Orders transaction has already committed. A Billing exception cannot automatically revert transaction A. Handling depends on business needs: retry invoice issuance, report an error state, or run a compensating process if business state truly needs to be reversed.

Furthermore, callbacks during `AFTER_COMMIT` may still have old transaction resources bound. To **write and commit new data**, use a new transaction—such as via a Spring-managed `@Transactional(propagation = REQUIRES_NEW)` service, or `@ApplicationModuleListener` following its semantics.

## 7. One Event, Many Listeners: Freedom to Extend and Its Limits

Dispatching one event to multiple listeners is **fan-out**. This is a clear advantage of event-driven design, but introduces concerns that must be designed explicitly:

- **No implicit ordering:** Billing and Loyalty may finish before or after Notifications. If Loyalty strictly must wait for Billing, express that dependency explicitly.
- **No atomicity across post-commit listeners:** Billing can succeed while Notifications fails.
- **Different criticality levels:** creating invoices may require durable retries; updating real-time metrics may tolerate delayed processing.
- **Each listener is an independent unit of work:** track completion/failure and idempotency separately per listener.

Never write a Billing listener that implicitly assumes Notifications has already run. If another module needs data produced by Billing, use a subsequent event like `InvoiceIssued` or an explicit orchestration workflow.

## 8. Choreography or Orchestration?

**Choreography** is when multiple modules react to events without a central coordinator dictating every step:

```mermaid
flowchart LR
    O["Orders"] --> A(("OrderConfirmed"))
    A --> B["Billing"]
    A --> L["Loyalty"]
    B --> I(("InvoiceIssued"))
    I --> N["Notifications"]
```

In this example, Notifications only sends an invoice notice upon hearing `InvoiceIssued`, avoiding the assumption that an invoice already exists right after `OrderConfirmed`.

**Orchestration** places a multi-step workflow inside a coordinator/process manager. That component actively decides the next step, timeouts, retries, or compensation. It is useful when steps have strict ordering dependencies or many failure branches.

| Scenario | Recommendation |
|---|---|
| Multiple independent modules react to the same event | Choreography |
| Adding an analytics or notification module | Choreography |
| Workflow with many steps and strict ordering/timeout rules | Consider orchestration |
| Payment, inventory reservation, and shipping with complex compensation | Process manager/orchestration is usually easier to follow |
| Triggering reactions after a single action | Event-driven with post-commit listeners |

**Risk of overly deep choreography:** event A triggers B, B triggers C, and C triggers A again. The system can develop cycles, become hard to trace, or hide implicit race conditions. Document business journeys, assign clear event ownership, and curb uncontrolled reaction chains.

## 9. Event-Driven Differs from Event Sourcing and CQRS

These three concepts often appear together, but they are not synonymous:

| Concept | Primary purpose | Required for Spring Modulith events? |
|---|---|---|
| **Event-driven** | Components react when events occur | This is the model under study |
| **Event sourcing** | Store event streams as the source of truth to rebuild state | No |
| **CQRS** | Separate command-handling models from query models | No |

A Spring Modulith application can persist `Order` state in ordinary relational tables, publish `OrderConfirmed` for other modules to react, and **not use event sourcing**. Similarly, Analytics updating a read model from events is one event-driven application; the entire system does not have to adopt CQRS.

Do not confuse the **event publication registry** with an event sourcing event store. The registry tracks publication processing; it does not turn your entire business history into a long-term source of truth.

## 10. Reliability: Lost Events, Retries, and Duplicate Processing

A practical event-driven design must answer three questions:

1. If the process stops unexpectedly after source data commits, how do we know a listener hasn't processed the event?
2. If a listener fails transiently, how is it retried?
3. If an event is reprocessed, how do we avoid producing duplicate results?

### 10.1. Risk zone of in-memory events

Spring's internal events are not a durable queue by default. If you use post-commit listeners and the application crashes before a listener runs or mid-execution, relying solely on memory may leave no way to recover.

### 10.2. Spring Modulith's Event Publication Registry

When configured with an appropriate store, Spring Modulith's event publication registry can track **publications per transactional listener**. The idea is that the same transaction modifying the source business data records the publications to be delivered; after commit, listeners run and each corresponding publication is marked complete upon success.

```mermaid
flowchart TD
    P["Orders modifies data and publishes"] --> R["Record transactional listener publications"]
    R --> C{"Source transaction commits?"}
    C -->|No| X["Roll back data and publications"]
    C -->|Yes| L["Listeners run after commit"]
    L --> S{"Listener succeeded?"}
    S -->|Yes| D["Mark publication complete"]
    S -->|No| U["Publication remains incomplete"]
    U --> Q["Recover / resubmit per policy"]
    Q --> L
```

Recording and recovery capabilities depend on your Spring Modulith version, event publication store type, application configuration, transactions, and actual resubmission mechanism. **Simply adding a listener annotation does not replace persistence configuration and a retry strategy.**

### 10.3. "At-least-once" requires idempotency

When incomplete publications are allowed to retry, an event **can be processed more than once**. For example:

1. Billing receives the event and successfully writes the invoice.
2. The application stops before the publication is marked complete.
3. The recovery mechanism runs the listener again.
4. Without duplicate protection in Billing, a second invoice appears.

Therefore, design listeners so that **reprocessing the same event does not corrupt business outcomes**.

Simple pattern for Billing:

```java
@Service
public class InvoiceService {

    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    @Transactional
    public void issueIfAbsent(UUID orderId, UUID eventId) {
        if (invoices.existsByOrderId(orderId)) {
            return;
        }

        invoices.save(Invoice.issueFor(orderId, eventId));
    }
}
```

Checking `existsByOrderId` is **not sufficient under concurrent execution**. The invoice table needs a unique constraint on `orderId` (if the business rule is one invoice per order), paired with consistent write-conflict handling. If the business allows multiple invoices per order, the deduplication key must use a different business key, such as `(listenerId, eventId)`.

For side effects outside the database—such as sending emails or calling payment APIs—retries can also repeat side effects. You need an idempotency key supported by the receiver or an appropriate deduplication mechanism; avoid claiming that the listener's database transaction covers external APIs.

### 10.4. Retry policies must be designed

A practical policy defines:

- **Retryable errors:** timeouts, transient connection loss, overloaded downstream services.
- **Errors that must not retry forever:** invalid input data, incompatible event contracts, violated business invariants.
- **Retry intervals:** backoff, attempt limits, backlog handling after restart.
- **Alerting conditions:** persistently failing publications, high failure rates, aging incomplete publications.
- **Manual intervention:** fixing bad data or configuration, then performing controlled resubmission.

Spring Modulith provides the foundation to track publications, while automatic resubmission details and schedules must be verified against the version and configuration in use.

## 11. Practical Rules to Protect Module Boundaries

In an event-driven application, "independence" is not measured solely by how many service calls were deleted. Uphold these principles:

**One module, one data owner.** Billing never updates Orders tables directly; Billing updates its own data in response to permitted events.

**Place events in the exposed public API.** Consumers may depend on `OrderConfirmed`, but must not import internal classes like `OrderRepository` or `OrderEntity`. Spring Modulith can verify module boundaries; architecture tests should catch illegal dependencies.

**Keep events immutable and semantically clear.** Avoid publishing a generic `OrderUpdated` when receivers must distinguish "confirmed," "cancelled," and "shipped."

**Do not let listeners re-decide source truth.** Orders is responsible for determining `OrderConfirmed`; Billing only handles consequences within Billing's scope.

**Do not publish duplicate events when no state transition happened.** An HTTP retry must not accidentally turn a single confirmation into multiple distinct business events.

**Govern contract versioning.** When events are stored durably, older records may be processed after code updates. Payload structure changes must consider compatibility, data migration, serialization, and deployment policies.

**Minimize hidden coupling from event chains.** If a workflow has complex conditions and ordering, model an explicit process manager rather than scattering orchestration logic across unowned listeners.

## 12. When to Choose (and Not Choose) Event-Driven Design

| Use case | Assessment | Reason |
|---|---|---|
| Sending email after an order is confirmed | **Great fit** | Independent reaction, no immediate result needed |
| Updating loyalty/analytics from business events | **Good fit** | Listeners can be added or removed with minimal source changes |
| Creating an invoice post-commit when slight delay is acceptable | **Fits if retries and idempotency are in place** | Must tolerate eventual consistency |
| Checking inventory before accepting an order | **Consider direct calls / validation APIs** | Confirmation step needs an immediate answer |
| Writing two pieces of data that must be atomic under one invariant | **Re-evaluate transaction boundaries** | Post-commit events do not provide atomicity |
| Order fulfillment with multiple compensating steps | **Consider orchestration / process manager** | Many failure branches, ordering, and timeouts |
| Looking up order details on user request | **Do not replace queries with events** | Queries need to return data directly |

In short, good event-driven design starts with **business invariants and user commitments**, and only then selects annotations or infrastructure. Do not convert every interaction into an event just to appear "loosely coupled."

## 13. Testing an Event-Driven System by Its Guarantees

Tests should distinguish three levels:

### 13.1. Publisher emits the event at the right time

With Spring Modulith, `@ApplicationModuleTest` combined with `PublishedEvents` can verify published events without invoking target module services. Illustrative example:

```java
@ApplicationModuleTest
class OrderPublishingTests {

    @Autowired
    OrderService orderService;

    @Test
    void publishesOrderConfirmed(PublishedEvents events) {
        UUID orderId = createConfirmableOrder();

        orderService.confirmOrder(orderId);

        assertThat(events.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, orderId))
                .hasSize(1);
    }

    private UUID createConfirmableOrder() {
        // Replace with a real test fixture for the Orders domain.
        throw new UnsupportedOperationException("Provide test fixture");
    }
}
```

This is a guiding skeleton; provide real fixtures and imports for your project. Tests should cover invalid state transitions and repeated confirmation calls to verify the publisher does not emit invalid events.

### 13.2. Listener runs after commit and preserves state

Integration tests must produce **real commits** when verifying `AFTER_COMMIT`. If the test method itself runs inside a transaction that rolls back by default, post-commit listeners may not fire as expected.

For asynchronous listeners, tests should wait on business conditions or Spring Modulith's `Scenario` API rather than fixed `Thread.sleep(...)`; verify outcomes in the database or receiving components within an appropriate timeout.

### 13.3. Testing failures and recovery

| Scenario | Guarantee to verify |
|---|---|
| Orders rolls back after changes | Billing creates no invoice |
| Orders commits, Billing processes normally | Invoice is created exactly once |
| Billing throws an exception | Orders retains its committed state |
| Listener is invoked again for the same event | No duplicate invoice is created |
| Incomplete publication exists and app restarts | Publication is detected and resubmission behaves as configured |
| Multiple listeners exist | Notifications failure does not revert Billing's committed data |
| Event contains incompatible data | Appropriate logs/metrics and error-handling policy apply |

Registry tests must use an actual event publication store and real transactions; unit tests mocking the publisher do not prove crash recovery.

## 14. Observing a System Where Reactions Arrive Later

In a synchronous flow, callers usually see the result or failure within the same request. With post-commit event-driven flows, many reactions occur outside the request lifetime. Therefore, an "HTTP 200" log is not enough to conclude all modules updated successfully.

What to observe:

| Data | Example | Purpose |
|---|---|---|
| **Event identity** | `eventId`, `eventType`, `occurredAt` | Identify source and occurrence |
| **Business identity** | `orderId`, `invoiceId` when present | Trace by business entity |
| **Listener identity** | `BillingOrderConfirmedListener` | Know where processing happens |
| **Processing status** | `PENDING`, `COMPLETED`, `FAILED` | Detect success vs. failure |
| **Latency** | Time from publish to completion | Measure eventual consistency lag |
| **Backlog** | Incomplete publication count, oldest age | Alert on growing queues |
| **Retry information** | Attempt count, last error, next retry time | Investigate recurring failures |
| **Correlation** | `traceId`, `correlationId` | Connect originating request and reactions |

When using `@Async`, logging/tracing context may need explicit propagation across threads; do not assume MDC or trace context transfers automatically. Avoid logging event payloads containing unnecessary sensitive personal data.

Meaningful alerts include: "Billing incomplete publications older than SLA," "abnormal spike in retries," or "oldest unprocessed event age continuously rising."

## 15. Hands-On Exercise: Splitting Order Confirmation into Event-Driven Flows

**Problem:** A Spring Boot application built with Spring Modulith has Orders, Billing, Notifications, and Loyalty modules. Requirements:

- Orders is only responsible for confirming orders and publishing `OrderConfirmed`.
- Billing creates an invoice when the confirmation transaction commits successfully.
- Notifications sends confirmation after commit and has a way to handle delivery failures.
- Loyalty can be added via a listener without editing `OrderService`.
- Retries do not create duplicate invoices or duplicate loyalty points.

**Implementation steps:**

1. Sketch module boundaries, identifying who owns which data and which event represents the business fact.
2. Define an immutable `OrderConfirmed` contract in Orders's allowed public API.
3. Publish the event from a `@Transactional` method after completing validation and state transition.
4. Implement Billing's listener with `@ApplicationModuleListener`; configure an appropriate executor and transactions.
5. Add duplicate protection using unique constraints or business-based idempotency keys.
6. Configure a persistent event publication store for the registry; set up a resubmission strategy for incomplete publications per your Spring Modulith version.
7. Write tests for confirmation, rollback, duplicate events, listener failures, and restart/recovery.
8. Add logs/metrics keyed by `eventId`, listener, retry count, and pending publications.

**Acceptance criteria:**

| Criterion | How to verify |
|---|---|
| Orders does not depend on internal Billing/Notifications/Loyalty services | Module boundary tests, package import review |
| Only validly confirmed orders emit the event | Unit/module tests on publisher |
| Orders rollback creates no post-processing data | Transaction integration test |
| Successful confirmation leads to an invoice after commit | Listener integration test with conditional wait |
| Re-running an event does not duplicate invoices | Retry and unique constraint test |
| Incomplete publications can be detected and recovered | Registry persistence and recovery test |
| Operators can trace failing events | Logs with correlation IDs, metrics, and alerts |

### Self-Check Questions

1. Why does switching from direct calls to events reduce module coupling while still leaving coupling through the event contract?
2. Why can "Orders committed successfully while Billing has no invoice yet" be a valid state by design?
3. How do `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener` differ in timing and execution behavior?
4. What gap in post-commit flows does the Event Publication Registry close? Why is idempotency still required?
5. When should a workflow use a process manager instead of a chain of listeners triggering one another?
6. Why are event sourcing and CQRS not prerequisites for event-driven design in Spring Modulith?
7. Which metrics reveal that a module is falling behind even while HTTP requests succeed?

## 16. Knowledge Summary

**In-application event-driven design** is a way for one module to state "something meaningful has happened" while related modules own their own reactions. In Spring Modulith, this mechanism helps **reduce direct calls, clarify responsibilities, and protect module boundaries**.

To implement it properly, distinguish **events** from commands/queries; distinguish internal events from cross-system messages; design stable event contracts; choose listener timing relative to transactions; accept and model eventual consistency; add the event publication registry, retries, and idempotency when durability is needed; and test and observe every reaction.

Having many listeners does not automatically make a system a reliable event-delivery platform. Correctness comes from **business rules, transaction boundaries, recovery mechanisms, and observability of actual outcomes**.
