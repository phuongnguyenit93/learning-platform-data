# What is an Application Event?

> **Chapter:** Application Events Overview  
> **Scope:** `SPRING_MODULITH_APPLICATION_EVENTS` — inter-module communication in Spring Modulith using application events, reducing direct dependencies and preserving business boundaries.

## 1. Problem Statement: One Business Action, Multiple Interested Modules

Suppose an e-commerce system is divided into three modules:

- **Orders** manages the order lifecycle.
- **Billing** creates an invoice after an order is confirmed.
- **Notifications** sends a confirmation notification to the customer.

When a user confirms an order, a direct implementation typically looks like this:

```java
@Transactional
public void confirmOrder(UUID orderId) {
    orderRepository.confirm(orderId);
    billingService.createInvoice(orderId);
    notificationService.sendConfirmation(orderId);
}
```

The issue is that the `Orders` module has to know about and invoke the other two modules. When adding `Loyalty` to award points, `Orders` has to be modified again. If sending the email fails, the order confirmation flow might be affected even though email is a secondary task. Such direct calls blur module boundaries.

**Application Events** allow `Orders` to simply announce a fact that has occurred or a meaningful state change: *an order has been confirmed*. Interested modules subscribe to handle that information on their own.

```mermaid
flowchart LR
    C[User confirms order] --> O[Orders]
    O --> E["OrderConfirmed event"]
    E --> B[Billing]
    E --> N[Notifications]
    E --> L[Loyalty]
```

Events do not require `Orders` to know how many listeners exist. This is a key mechanism for **organizing communication between Spring Modulith modules, reducing dependencies, and protecting business boundaries**.

## 2. What is an Application Event?

In Spring, **an application event is a Java object representing something meaningful to the application, published via `ApplicationEventPublisher` and received by appropriate listeners**.

Three basic components:

| Component | Role | Example |
|---|---|---|
| **Event** | Describes what happened or an application signal to announce | `OrderConfirmed` |
| **Publisher** | Publishes the event, usually where the originating business logic executes | `ApplicationEventPublisher.publishEvent(...)` |
| **Listener** | Subscribes to a specific event type and performs the corresponding reaction | Create invoice, send email, award points |

Spring supports publishing any plain Java object, including a `record`; there is no need to extend `ApplicationEvent`. For example:

```java
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

The name `OrderConfirmed` describes **something that has already happened**. `eventId` uniquely identifies a single event occurrence, `orderId` identifies the relevant business entity, and `occurredAt` records when it occurred. These fields provide the data listeners need without forcing them to accept a JPA entity from another module.

**Important distinction:** By default, `ApplicationEventPublisher` is an event-publishing mechanism **within the same Spring process**. It does not automatically turn an event into a message on Kafka, RabbitMQ, or a separate service. Spring Modulith builds additional capabilities on top to manage and track event processing across modules within a modular monolith application.

### 2.1. Event, command, and integration event

| Concept | Meaning | Example | Characteristics |
|---|---|---|---|
| **Command** | Requests a component to perform a task | `ConfirmOrder` | Carries intent; the receiver is responsible for handling or rejecting it |
| **Application/domain event** | Announces that a meaningful occurrence has happened | `OrderConfirmed` | One or more listeners may be interested |
| **Integration event** | Message exchanged across process/system boundaries | `OrderConfirmedV1` sent to a broker | Requires data contracts, versioning, transport, and independent operations |

Application events and domain events often overlap in representation. In domain design, **domain event** emphasizes business meaning; **application event** emphasizes the dispatch mechanism in Spring. An object such as `OrderConfirmed` can be both a domain event and published as an application event.

A listener receiving `OrderConfirmed` should not assume it is being commanded to perform a single specific task. Each interested module reacts according to its own responsibilities.

## 3. How It Works in Spring

Basic flow:

1. A service completes or performs a business state change.
2. The service calls `ApplicationEventPublisher.publishEvent(event)`.
3. Spring looks up listeners matching the event type.
4. Listeners execute according to their registration mechanism: synchronously, tied to a transaction phase, or asynchronously depending on annotations and configuration.

Example publisher in `Orders`:

```java
@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm(); // Validate rules and update business state

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now()
        ));
    }
}
```

In this JPA example, `order` is managed within the transaction, so changes are synchronized to the database when the transaction completes. The repository and entity are illustrative; the key point is that **publishing the event is placed within the same business flow as confirming the order**.

A plain Spring listener:

```java
@Component
public class OrderAuditListener {

    @EventListener
    public void on(OrderConfirmed event) {
        // Record the event according to this module's needs.
        System.out.println("Confirmed order: " + event.orderId());
    }
}
```

With the default configuration, `@EventListener` executes **synchronously at the moment of publishing**. If the publisher is inside a transaction, the listener usually runs **before commit**. An exception from a synchronous listener can propagate back to the publisher, causing the calling operation to fail and the transaction to roll back.

Therefore, publishing an event **does not automatically mean** asynchronous processing, post-commit processing, or durable delivery.

## 4. Three Common Listener Options

| Listening approach | Timing and execution model | Best suited for |
|---|---|---|
| `@EventListener` | Invoked synchronously by default during `publishEvent` | Fast reactions in the same context that intentionally participate in the current flow |
| `@TransactionalEventListener` | Bound to a transaction phase, defaulting to `AFTER_COMMIT` | Reacting only after the source data commits successfully |
| `@ApplicationModuleListener` | Spring Modulith convenience annotation: transactional event listener, asynchronous, new transaction for handling | Cross-module reactions, decoupling execution time and transactions |

### 4.1. `@TransactionalEventListener` and commit timing

If an email is sent immediately inside an `@EventListener` and the order confirmation transaction rolls back, the customer may receive a notification for an unconfirmed order. To prevent this, use a post-commit listener:

```java
@Component
public class ConfirmationNotificationListener {

    private final NotificationGateway notifications;

    public ConfirmationNotificationListener(NotificationGateway notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        notifications.sendOrderConfirmation(event.orderId());
    }
}
```

Common phases:

| Transaction phase | Meaning |
|---|---|
| `BEFORE_COMMIT` | Runs right before the transaction is about to commit |
| `AFTER_COMMIT` | Runs after the transaction commits successfully; this is the default |
| `AFTER_ROLLBACK` | Runs when the transaction rolls back |
| `AFTER_COMPLETION` | Runs after the transaction completes, whether committed or rolled back |

Important notes:

- `@TransactionalEventListener` is normally **not invoked if there is no active transaction when publishing**, unless `fallbackExecution = true` is explicitly set. Ensure the publisher actually runs inside a transaction if the business logic requires post-commit processing.
- `AFTER_COMMIT` means the source data has already committed; a listener failure cannot roll back that commit.
- During a post-commit callback, some transaction resources may still be bound to the thread. If a listener needs to **persist new data reliably**, open a new transaction—for example, via `@Transactional(propagation = Propagation.REQUIRES_NEW)` on a service invoked through a Spring proxy.
- `@TransactionalEventListener` alone does not guarantee asynchronous execution. It can still run on the publisher's thread if no async mechanism is configured.

### 4.2. `@ApplicationModuleListener` in Spring Modulith

Spring Modulith provides `@ApplicationModuleListener` for cases where one module needs to react to an event from another module. This annotation combines the semantics of a post-commit transactional listener, `@Async`, and a new transaction (`REQUIRES_NEW`).

Example of the `Billing` module reacting to an event published by `Orders`:

```java
@Component
public class InvoiceCreationListener {

    private final InvoiceService invoices;

    public InvoiceCreationListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        invoices.createInvoiceIfAbsent(event.orderId());
    }
}
```

Because the listener uses `@Async`, the application must enable and configure asynchronous execution appropriately, such as `@EnableAsync` with a resource-bounded executor. Processing can begin after commit, on another thread, in its own transaction. Do not assume the listener finishes before the publisher's HTTP request returns.

```mermaid
sequenceDiagram
    participant Client
    participant Orders
    participant DB as Database
    participant Billing
    participant Notifications

    Client->>Orders: confirm(orderId)
    Orders->>DB: Save confirmed state (transaction A)
    Orders-->>Orders: publish OrderConfirmed
    DB-->>Orders: Commit transaction A
    Orders-->>Client: Confirmation result
    par Post-commit reactions
        Orders-->>Billing: Receive OrderConfirmed
        Billing->>DB: Create invoice (transaction B)
    and
        Orders-->>Notifications: Receive OrderConfirmed
        Notifications->>Notifications: Send notification
    end
```

The diagram shows the logical order; exact response timing and async execution scheduling depend on the actual configuration. There is no guarantee that the two listeners will complete in a deterministic order.

## 5. Why Are Application Events Useful in Spring Modulith?

**Spring Modulith** organizes a Spring Boot application into application modules with clear boundaries. Each module owns its business logic, data, and exposed public API; other modules interact through those contracts.

Event-based communication helps to:

1. **Reduce direct dependencies:** `Orders` publishes `OrderConfirmed` without injecting `InvoiceService` or `NotificationService`.
2. **Preserve business ownership:** `Orders` decides when an order is confirmed; `Billing` decides how an invoice is created.
3. **Easily extend reactions:** Adding a `Loyalty` module simply means adding a listener without modifying the order confirmation flow.
4. **Isolate failures by timing:** With post-commit listeners, a failure in a secondary task does not revert a committed source transaction.
5. **Provide clear observability points:** Each event type, listener, publication, and processing outcome can be tracked.

However, **fewer direct calls do not mean zero dependencies**. Listeners still depend on the **event contract**: its name, type, semantics, and payload data. Place the event in the publisher's permitted API surface—such as an API package or a named interface declared according to Spring Modulith rules. Avoid letting receiving modules import internal entities or repositories from the publishing module.

Each module must maintain its own business invariants. If a step must succeed atomically with order confirmation, consider handling it in the same transaction rather than arbitrarily pushing it into an eventually consistent reaction.

## 6. Transaction Boundaries and Consistency

Suppose `Orders` writes the `CONFIRMED` status, while `Billing` creates an invoice after commit. These are two separate transactions:

- **Transaction A:** confirm the order, publish the event, commit order data.
- **Transaction B:** `Billing`'s listener opens its own transaction and creates the invoice.

In the window between A and B, the system may have a confirmed order without an invoice yet. That is **eventual consistency**. The application must accept and represent this intermediate state, such as `invoiceStatus = PENDING`.

| Scenario | Possible outcome | Design approach |
|---|---|---|
| Transaction A rolls back | `AFTER_COMMIT` listener does not run | Only trigger reactions when the source commits |
| A commits, B has not run yet | Order confirmed, invoice not yet created | Pending state, monitor latency |
| A commits, B fails | Order remains confirmed, invoice not created | Track failures and retry |
| B re-runs for the same event | Risk of creating duplicate invoices | Idempotent listener, unique constraint |
| Multiple listeners exist | Different completion speeds and order | Do not rely on implicit execution order |

**Design question:** "Is confirming an order considered successful even if the email has not been sent or the invoice has not been created yet?" If the answer is "yes", post-commit handling is usually appropriate. If the answer is "no", re-evaluate the transaction boundary or business workflow before using events.

## 7. Event Publication Registry: Tracking Unfinished Events

Spring provides an in-memory event mechanism, but simply calling `publishEvent` is not enough to guarantee that post-transaction reactions will complete if the application stops unexpectedly or a listener fails.

Spring Modulith's **Event Publication Registry** adds tracking for **event publications targeting transactional event listeners**: publication records are stored in a configured data store, marked complete when the listener succeeds, and can be queried to identify incomplete publications.

Conceptual flow:

```mermaid
flowchart TD
    A["Orders publishes OrderConfirmed in transaction"] --> B["Registry records publication for listener"]
    B --> C{Source transaction commits?}
    C -->|No| X["Roll back data and publication"]
    C -->|Yes| D["Listener processes after commit"]
    D --> E{Succeeded?}
    E -->|Yes| F["Mark publication complete"]
    E -->|No| G["Publication remains incomplete"]
    G --> H["Operations / retry, resubmit mechanism"]
    H --> D
```

For real durability, you must **configure an appropriate publication store** (e.g., JDBC/JPA or another storage option supported by your Spring Modulith version), schema, transactions, and a reprocessing mechanism. Merely adding an annotation to a listener **does not automatically create an end-to-end durable delivery guarantee**.

Key points to understand:

- The registry helps identify incomplete publications after listener errors or process crashes, but it **does not promise exactly-once processing**.
- Automatic retry policies, resubmission timing, and operational behavior can vary by version and configuration; configure and test against your project's actual version.
- If an event is published outside a transaction or an integration bypasses the registry's publication mechanism, do not assume the event was durably recorded.
- The registry manages reactions inside the application. Delivering events to Kafka/RabbitMQ or external systems still requires a dedicated integration design and separate delivery guarantees.

### 7.1. Why must retries go hand in hand with idempotency?

Suppose `Billing` creates an invoice and commits transaction B, but the process crashes before the registry marks the publication complete. After the application restarts, the incomplete publication may be resubmitted for processing. Without duplicate prevention, the system would create a second invoice.

One way to structure the business logic:

```java
@Service
public class InvoiceService {

    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    @Transactional
    public void createInvoiceIfAbsent(UUID orderId) {
        if (invoices.existsByOrderId(orderId)) {
            return;
        }

        invoices.save(Invoice.forOrder(orderId));
    }
}
```

**You must also add a database unique constraint on `invoice.order_id`** (or an equivalent mechanism) because two concurrent executions could both pass the `existsByOrderId` check. For operations with external side effects such as sending emails or calling payment APIs, use an idempotency key, a processed-events table, or a deduplication-capable API. `eventId` or the `(listenerId, eventId)` pair can serve as an appropriate identifier key.

Retries must also have bounded limits, backoff schedules, classification of retryable errors, and alerts when backlogs build up. "Retrying" does not mean "guaranteed to succeed" if the underlying data or business contract is invalid.

## 8. Designing a Good Event

An inter-module event contract should satisfy:

- **Name expresses what happened:** `OrderConfirmed`, `PaymentCaptured`, `StockReserved`. Avoid vague names like `OrderChanged` if listeners need to distinguish specific state transitions.
- **Small, immutable payload:** use a `record` or immutable value object; prefer IDs and essential data, avoiding JPA entities, lazy proxies, or complex object graphs.
- **Enough context to process:** when needed, include `eventId`, business IDs, timestamp, version, and correlation ID. Distinguish `occurredAt` from when the listener receives it.
- **No leakage of module internals:** the event belongs to an appropriate public API surface and does not expose `Orders`'s entire data model.
- **Semantic stability:** changing field names, data types, or event meaning can affect multiple listeners. Consider versioning when payloads are persisted or sent out of process.
- **No unnecessary secrets:** avoid passwords, tokens, or redundant personal data because events may be logged or persisted in the registry.

**Events are not a query mechanism.** When a module needs an immediate result from another module to make a decision, calling a public API can be clearer and easier to control. Application events fit especially well for *"when X has happened, interested modules can react"*.

## 9. Testing Publishers and Listeners

Test across multiple layers, each verifying a specific guarantee.

### 9.1. Testing that the right event is published

Spring Modulith provides `@ApplicationModuleTest` to run tests scoped to module boundaries and `PublishedEvents` to verify published events. Skeleton example:

```java
@ApplicationModuleTest
class OrderEventTests {

    @Autowired
    OrderService orderService;

    @Test
    void publishesConfirmationEvent(PublishedEvents publishedEvents) {
        UUID orderId = prepareOrderReadyToConfirm();

        orderService.confirm(orderId);

        assertThat(publishedEvents.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, orderId))
                .hasSize(1);
    }

    private UUID prepareOrderReadyToConfirm() {
        // Prepare data suitable for the application domain.
        throw new UnsupportedOperationException("Implement for the project");
    }
}
```

This is a **reference template**; replace the data-preparation helper with a real fixture. What gets verified is that the event is published with the right type and `orderId`, independent of whether a listener succeeds in sending an email.

### 9.2. Testing post-commit reactions

With `@TransactionalEventListener` or `@ApplicationModuleListener`, you must test **actual commits**. If a test defaults to rolling back its own transaction, an `AFTER_COMMIT` listener may never trigger, leading to false conclusions.

Spring Modulith also supports `Scenario` for tests following the pattern *trigger action → wait for event or state change → verify*. For async listeners, wait on a condition or use an appropriate testing API rather than a fixed `Thread.sleep(...)`.

Scenarios that should have integration tests:

1. Order confirmation succeeds and commits → invoice and corresponding reactions are created.
2. Order confirmation transaction rolls back → post-commit listener does not create an invoice.
3. Listener throws an exception → already-committed source keeps its valid state; failed publication is recorded when the registry is configured.
4. Reprocessing the same `eventId` or `orderId` → no duplicate data is created.
5. Application restarts with incomplete publications → recovery runs according to the configured policy.

For event publishing, unit tests are often enough to verify the payload and publishing conditions. For the registry and failure recovery, integration tests must use a real persistence store and real commit/rollback paths.

## 10. Observing and Operating Reliable Events

When listeners run post-commit or asynchronously, a successful HTTP request **does not prove that all cross-module reactions have completed**. Therefore, you need observability across the downstream processing flow:

| What to observe | Example useful data | Purpose |
|---|---|---|
| Event publishing | `eventType`, `eventId`, `orderId`, `occurredAt` | Trace the publishing source and business entity |
| Listener execution | `listenerId`, status, duration, attempt count | Identify which module is failing or slow |
| Publication registry | Count of incomplete publications, age of oldest publication | Detect backlogs and risk of out-of-sync secondary data |
| Retries | Retry count, failure reason, next attempt | Diagnose transient vs. recurring errors |
| Request correlation | `traceId`/`correlationId` when available | Trace across HTTP request, publisher, and listeners |

Use structured logging, Micrometer metrics, tracing, and dashboards depending on your stack. With async execution, explicitly propagate or restore observability context if the executor and tracing system do not do so automatically. Avoid logging sensitive payloads.

A practical alert to monitor: **incomplete publications growing continuously or backlog age exceeding business thresholds**. Looking only at HTTP 200 responses from `Orders` can hide failures inside `Billing`.

## 11. Common Misconceptions and Design Pitfalls

| Misconception | Reality / fix |
|---|---|
| Calling `publishEvent` automatically runs asynchronously | `@EventListener` is synchronous by default; configure async explicitly when needed |
| Publishing inside a transaction means listeners see committed data | Listeners can run before commit; use `AFTER_COMMIT` when needed |
| `AFTER_COMMIT` allows freely writing to the DB in the same transaction | To commit new changes, open a new transaction and test it |
| `@TransactionalEventListener` is always invoked | If there is no active transaction, the listener does not run by default |
| Sending an email even if the source transaction rolls back is normal | Send emails after commit if the email reflects a confirmed outcome |
| Having a registry means exactly-once processing | Redelivery can still occur; listeners must be idempotent |
| Using events means zero coupling | Coupling shifts to the event contract and semantics; manage APIs and versioning |
| A listener failure can roll back an already-committed source transaction | A completed commit cannot be undone; use retries or compensation if business logic requires it |
| The registry is a distributed message broker | The registry tracks in-application publications; out-of-process integration requires its own design |
| Async listeners definitely execute in publish order | Processing and completion order can vary; do not rely on implicit ordering |

## 12. Hands-On Exercise: Event-Driven Order Confirmation

**Context:** A Spring Boot application using Spring Modulith, split into `Orders`, `Billing`, and `Notifications`. The requirement is that after an order is confirmed successfully, create an invoice and send a notification without `Orders` directly calling services in the other two modules.

**Suggested steps:**

1. Create an immutable `OrderConfirmed(eventId, orderId, occurredAt)` event in `Orders`'s accessible public API.
2. In the `Orders` service, confirm the order under `@Transactional` and call `publishEvent` once for that business state transition.
3. In `Billing`, write an `@ApplicationModuleListener` to create the invoice idempotently; add a unique constraint on `orderId`.
4. In `Notifications`, create a post-commit listener. If executed asynchronously, configure an executor and decide how sending failures are recorded.
5. Configure the event publication registry with real persistence supported by your Spring Modulith version; verify both completed and incomplete publications.
6. Write tests for commit, rollback, listener failure, duplicate handling, publication recovery, and async timing.
7. Add logs with `eventId`, metrics for pending publications, and alerts on continuous retries.

**Completion criteria:** Order state commits once; adding a new listener requires no changes to `OrderService`; rollback creates no invoice; retrying an event does not duplicate invoices; failed publications can be detected and handled; operators can trace which event, which listener, and what error occurred.

### Self-Check Questions

1. Why can a default `@EventListener` observe an event before the transaction commits?
2. How does `@TransactionalEventListener(AFTER_COMMIT)` differ from `@ApplicationModuleListener`?
3. When a publication is retried after a crash, why are `eventId` and a unique constraint useful?
4. How do application events reduce coupling between modules, and what coupling still remains?
5. What needs to be added if events must be sent from Spring Modulith to a service running in another process?

## 13. Key Takeaways

**Application Events** are Spring's publish/subscribe mechanism for announcing a meaningful occurrence to multiple listeners in an application. In **Spring Modulith**, they provide a natural way for modules to react to business changes without directly calling each other's internal services.

What determines reliability is not merely publishing an event, but choosing the right **execution timing relative to transactions**, understanding **consistency boundaries**, using the **publication registry** when recovery is needed, designing **idempotent listeners**, testing failure paths, and having **operational observability**. Together, these mechanisms form a solid foundation for reliable cross-module event delivery.
