# @EventListener

> **Chapter:** Listeners and subscribers  
> **Scope:** `SPRING_MODULITH_APPLICATION_EVENTS` — communication between Spring Modulith modules via application events to reduce coupling and protect business boundaries. This lesson focuses on Spring's `@EventListener` mechanism, then clarifies when to use `@TransactionalEventListener`, `@ApplicationModuleListener`, the Event Publication Registry, retries, testing, and observability for reliable processing flows.

## 1. Goal: reacting to events without directly calling other modules

In an e-commerce application, the **Orders** module confirms an order. The **Billing** module wants to create an invoice; **Notifications** wants to send a notification; **Analytics** wants to record statistics. If Orders calls each service directly, adding a new reaction often forces modifying Orders code.

Spring supports an internal publish/subscribe model with two components:

- `ApplicationEventPublisher` publishes an event object.
- `@EventListener` declares a method that Spring invokes when a matching event type is received.

```mermaid
flowchart LR
    A["Orders.confirmOrder()"] --> P["ApplicationEventPublisher"]
    P --> E(("OrderConfirmed"))
    E --> L1["@EventListener\nBilling"]
    E --> L2["@EventListener\nNotifications"]
    E --> L3["@EventListener\nAnalytics"]
```

The publisher only needs to know `OrderConfirmed`; it does not need to inject every consumer. Each listener owns its own reaction behavior, separating responsibilities across modules.

**Very important:** `@EventListener` is by default a **synchronous listener**, usually running **right inside the `publishEvent(...)` call**. This annotation **does not automatically move execution to another thread**, **does not automatically wait for the transaction to commit**, and **does not automatically persist events for retries**. Those capabilities require choosing additional annotations and configuration.

## 2. How does `@EventListener` work?

`@EventListener` is a Spring Framework annotation used to register a bean method as a listener for one or more application event types. During application context initialization, Spring detects annotated methods and registers the appropriate event-handling adapters.

Basic flow:

1. A bean calls `ApplicationEventPublisher.publishEvent(event)`.
2. Spring's event dispatching system (application event multicaster) finds matching listeners.
3. The `@EventListener`-annotated method receives the event and executes.
4. Under the default configuration, the listener invocation finishes or throws an exception before `publishEvent(...)` returns.

```mermaid
sequenceDiagram
    participant C as Caller
    participant O as OrderService
    participant P as Event publisher
    participant L as @EventListener
    C->>O: confirm(orderId)
    O->>P: publishEvent(OrderConfirmed)
    P->>L: on(OrderConfirmed)
    L-->>P: Return or throw exception
    P-->>O: publishEvent finishes
    O-->>C: Result
```

Spring can be configured to use an asynchronous multicaster, and a listener can use `@Async`. Therefore, **synchronous execution is the default behavior**, not an invariant guarantee across every configuration.

### 2.1. Does an event need to extend `ApplicationEvent`?

No. Spring allows publishing plain Java objects (POJOs) or `record` types:

```java
import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

When a POJO is published, Spring has a wrapping mechanism to dispatch according to the event object's type. The listener can still declare an `OrderConfirmed` parameter directly.

For Spring Modulith, this event type should reside in an **accessible API** of the Orders module if Billing/Notifications need to use it. Do not put JPA entities or internal repositories into the event contract.

## 3. Minimal example: publishing and receiving `OrderConfirmed`

### 3.1. Publisher in Orders

```java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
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
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        // true when a valid transition to CONFIRMED just occurred.
        if (!order.confirmIfAllowed()) {
            return;
        }

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock)
        ));
    }
}
```

The example assumes `Order` is an entity managed within the transaction; `confirmIfAllowed()` is a business API defined by the project. Ensure that repeated or concurrent requests do not emit multiple `OrderConfirmed` events for the same state transition. Optimistic locking, database locks, or an appropriate concurrency control mechanism can be used.

### 3.2. Listener in a Spring bean

```java
package com.acme.shop.analytics.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderAuditListener {

    private static final Logger log =
            LoggerFactory.getLogger(OrderAuditListener.class);

    @EventListener
    public void on(OrderConfirmed event) {
        log.info("Order confirmed: eventId={}, orderId={}",
                event.eventId(), event.orderId());
    }
}
```

Spring manages `OrderAuditListener` via `@Component`; after the application context initializes, the `on(...)` method becomes an event listener. When Orders publishes `OrderConfirmed`, Spring invokes the method if both the bean and listener are registered.

If you write the same method in an object instantiated manually with `new`, or a class not scanned/imported by Spring, **the listener will not register automatically**.

In this example, auditing only logs, making it easy to observe the mechanism. For side effects like emails or writing to another DB transaction, consider execution timing and reliability rather than just adding `@EventListener` and assuming it is safe.

## 4. Method signatures and how Spring selects listeners

### 4.1. Single event parameter

The most common form:

```java
@EventListener
public void on(OrderConfirmed event) {
    // Receives events of type OrderConfirmed.
}
```

Spring infers the event type from the parameter type. A typical event listener method should have **one event parameter**; if additional services or repositories are needed, inject them via the bean's constructor instead of adding them as method parameters.

### 4.2. Declaring event types via `classes`

You can declare the event type explicitly:

```java
@EventListener(classes = OrderConfirmed.class)
public void onConfirmation(OrderConfirmed event) {
    // Equivalent to inferring from the parameter in this example.
}
```

When listening for multiple event types without needing the payload directly, you can declare:

```java
@EventListener(classes = {
        OrderConfirmed.class,
        OrderCancelled.class
})
public void onOrderLifecycleChange() {
    // A shared hook when either type occurs.
}
```

`OrderCancelled` is another assumed event published by Orders. When a listener needs data specific to each type, it is usually clearer to use two methods with concrete parameter types. Using a superclass/interface as the parameter type can also allow matching subtypes; verify the contract if the system relies on complex generic event types.

### 4.3. Filtering events with SpEL conditions

`@EventListener` supports the `condition` attribute using Spring Expression Language (SpEL) to filter before execution:

```java
public record OrderAlert(UUID orderId, boolean urgent) {}

@EventListener(condition = "#root.args[0].urgent()")
public void onUrgentAlert(OrderAlert event) {
    // Invoked only if urgent == true.
}
```

`#root.args[0]` references the listener's first argument. Parameter names can be used when appropriate parameter-name metadata is present, but `#root.args[0]` is explicit when examples do not rely on the `-parameters` compiler flag.

Only use `condition` for lightweight filtering. Complex business rules, DB queries, or frequently changing conditions should be checked explicitly inside the consumer service for easier testing and observability.

### 4.4. A listener can return another event

Spring Framework allows an `@EventListener` method to return an object; a non-null return value is published as another event. With an array/collection, elements can be published as separate events:

```java
@EventListener
public InvoiceRequested requestInvoice(OrderConfirmed event) {
    return new InvoiceRequested(event.orderId());
}
```

This is an example of **event chaining**. It can be handy in simple flows, yet it easily creates implicit coupling, event cycles, or hard-to-control ordering. With `@Async`, you should not rely on a listener's return value to publish the next event; when publishing from asynchronous processing, inject `ApplicationEventPublisher` and publish explicitly after appropriate processing.

## 5. Execution timing: synchronous by default

Suppose `OrderService.confirm()` runs inside a transaction:

```java
@Transactional
public void confirm(UUID id) {
    Order order = orders.findById(id).orElseThrow();
    order.confirm();
    publisher.publishEvent(new OrderConfirmed(
            UUID.randomUUID(), id, Instant.now()
    ));
}
```

When using a regular `@EventListener` and the default multicaster:

1. The listener is invoked **while `publishEvent(...)` is running**.
2. The Orders transaction has typically **not committed yet**.
3. Synchronous listeners can see state currently in the persistence context; external systems do not necessarily see committed state.
4. Unchecked exceptions from the listener can propagate back to the publisher.
5. If the exception escapes the `@Transactional` service, the transaction is typically rolled back according to Spring rules.

```mermaid
sequenceDiagram
    participant O as Orders
    participant DB as Database
    participant P as Publisher
    participant L as @EventListener
    O->>DB: Update Order (transaction A)
    O->>P: publishEvent
    P->>L: on(OrderConfirmed)
    L-->>P: Synchronous handling
    P-->>O: Return
    O->>DB: Commit transaction A
```

This is a key difference between **notifying within the same call** and **reacting after an event has been committed**. Naming an event in the past tense is **not enough** to guarantee the database has committed when the listener receives it.

### 5.1. How do listener exceptions affect the publisher?

```java
@EventListener
public void on(OrderConfirmed event) {
    throw new IllegalStateException("Cannot update local projection");
}
```

With the default synchronous listener, this exception propagates to the `publishEvent` call. If uncaught and of a type that triggers Spring rollback, the Orders transaction may roll back. If the publisher or another layer **catches the error and continues**, the outcome can differ; do not assume every listener error guarantees a rollback.

For **non-rollbackable side effects** such as sending emails, calling HTTP APIs, or writing to external systems, running before commit is risky: the email might be sent while the Orders transaction rolls back. Those reactions should generally run **after commit**.

### 5.2. Does `@Order` solve listener ordering?

You can add `@Order` to define invocation order in Spring's synchronous listener mechanism:

```java
@Order(10)
@EventListener
public void first(OrderConfirmed event) {
    // Typically invoked before the listener with order 20.
}

@Order(20)
@EventListener
public void second(OrderConfirmed event) {
    // Typically invoked after the listener with order 10.
}
```

Smaller order values have higher priority. However, **`@Order` is not a workflow orchestration mechanism that guarantees completion order** when listeners run asynchronously or perform post-commit work in separate transactions. If Billing must finish before Notifications, model that dependency with an `InvoiceIssued` event or an explicit process manager.

## 6. When is `@EventListener` the right choice?

`@EventListener` works well for:

- Local, fast, synchronous reactions that are **intended** to participate in the current invocation.
- Updating state in the same transaction when intentional and without introducing unwanted coupling.
- Logging, instrumentation, or lightweight auditing/data collection.
- Non-transactional events requiring only best-effort reactions.
- Small applications needing a clear observer mechanism without persistence or replay requirements.

Conversely, be cautious with:

- Sending emails, webhooks, broker communication, or calling external services.
- Creating derived data that must be **guaranteed only after source data commits**.
- Long-running, CPU/I/O-heavy work that slows down requests.
- Critical reactions that must recover after a crash and retry in a controlled way.

Those latter cases usually call for `@TransactionalEventListener`, `@ApplicationModuleListener`, or a durable integration architecture depending on requirements.

## 7. `@EventListener` with `@Async`

If you want a listener to execute asynchronously, Spring can combine `@EventListener` and `@Async`. Example executor configuration:

```java
package com.acme.shop.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class EventAsyncConfiguration {

    @Bean("eventExecutor")
    Executor eventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("event-");
        executor.initialize();
        return executor;
    }
}
```

Listener:

```java
@Async("eventExecutor")
@EventListener
public void on(OrderConfirmed event) {
    analytics.record(event.orderId());
}
```

With async enabled and a Spring-managed bean/method:

- The publisher normally does not wait for the listener's work to finish.
- Errors occurring in an async listener do not simply propagate back to the publisher's transaction/HTTP response.
- The listener thread does not share the publisher thread's transaction context by default.
- MDC, trace context, or security context are not propagated completely by default; proper propagation and authorization must be configured.
- Executors have pool/queue bounds; when full, rejection behavior and error observability must be designed.
- An async listener is not persisted by default for automatic retry after a process crash.

**Warning:** `@Async @EventListener` does **not** mean "after commit". The task may run **before the source transaction commits**, failing to see the new data or performing side effects for a transaction that later rolls back. If post-commit execution is required, choose a listener bound to the transaction phase.

## 8. Comparing the three listener types in Spring Modulith

| Criterion | `@EventListener` | `@TransactionalEventListener` | `@ApplicationModuleListener` |
|---|---|---|---|
| Origin | Spring Framework | Spring Framework | Spring Modulith |
| Default timing | On publish | `AFTER_COMMIT` | After commit |
| Sync / async | Synchronous by default | Not automatically async | Combines async |
| Listener transaction | Usually shares caller context when sync | Bound to phase; after commit needs a separate transaction for new writes | Opens a new transaction for the reaction |
| On publisher rollback | Listener may already have run before rollback | `AFTER_COMMIT` does not run | No post-commit processing |
| When published outside a transaction | Can still run | Does not run by default, unless `fallbackExecution = true` | Requires a source transaction for post-commit semantics |
| Registry publication tracking | Not by default | Can be tracked with an appropriate Spring Modulith registry | Can be tracked when registry is configured |
| Use case | Lightweight, synchronous internal reactions | Reactions tied to a transaction phase | Cross-module communication after commit with a dedicated transaction |

### 8.1. `@TransactionalEventListener`: reacting only after commit

For example, Notifications only wants to send an alert once Orders has committed:

```java
@Component
class OrderNotificationListener {

    private final NotificationGateway notifications;

    OrderNotificationListener(NotificationGateway notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        notifications.sendOrderConfirmed(event.orderId());
    }
}
```

`AFTER_COMMIT` is the default for `@TransactionalEventListener`. If the publisher runs outside a transaction, this listener **ignores the event by default** unless `fallbackExecution = true` is configured. Other phases include `BEFORE_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`.

A post-commit callback may still touch old transaction resources. If the listener must **write and commit new DB data**, open a new transaction, such as calling a Spring service annotated with `@Transactional(propagation = Propagation.REQUIRES_NEW)`. This differs from a listener that only emits an external signal.

`@TransactionalEventListener` by itself **does not guarantee asynchronous execution**. If it needs to run on another thread, configure async execution and error handling appropriately.

### 8.2. `@ApplicationModuleListener`: convenience for cross-module reactions

In Spring Modulith:

```java
@Component
class InvoiceCreationListener {

    private final InvoiceService invoices;

    InvoiceCreationListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        invoices.createIfAbsent(event.orderId(), event.eventId());
    }
}
```

`@ApplicationModuleListener` combines post-commit transactional event listener semantics, `@Async`, and a new transaction (equivalent to `REQUIRES_NEW` for processing). This fits when the Billing module needs to react independently to a committed Orders transaction.

However, you still must configure an appropriate executor/async setup, ensure Billing data deduplication, and configure a publication store if recovery is needed. **No annotation guarantees end-to-end exactly-once delivery on its own.**

## 9. Module boundaries: listeners depend only on public APIs

In Spring Modulith, the fact that Billing can listen to Orders events does not mean Billing may access internal repositories or entities of Orders.

Example structure:

```text
com.acme.shop
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderConfirmed.java
│   └── internal
│       ├── OrderService.java
│       └── OrderRepository.java
└── billing
    ├── package-info.java
    └── internal
        └── InvoiceCreationListener.java
```

Declaring the contract package:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Declaring dependency restrictions on Billing:

```java
// billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.billing;
```

Billing can import `OrderConfirmed` via the named interface, while closed module boundaries forbid importing `orders.internal.OrderRepository`. Event contracts should carry immutable values and IDs rather than JPA entities to avoid leaking implementation details.

`ApplicationModules.verify()` helps verify API/named interface boundaries and module dependency cycles; it does **not** verify transaction phases, retries, or listener side effects. Separate integration tests are needed for those properties.

## 10. One event, multiple listeners: fan-out and independence

When Orders publishes `OrderConfirmed`, there may be multiple independent listeners. One listener can succeed while another fails, especially during post-commit/async execution.

```mermaid
flowchart LR
    O["Orders"] --> E(("OrderConfirmed"))
    E --> B["Billing\nCreate invoice"]
    E --> N["Notifications\nSend email"]
    E --> A["Analytics\nRecord stats"]
```

Decisions to make:

| Question | Impact |
|---|---|
| Should a Billing failure fail Orders confirmation? | Determines same-transaction vs. post-commit reaction |
| Does Notifications need to wait for Billing to issue an invoice? | Requires an `InvoiceIssued` event or orchestration if dependent |
| Can Analytics tolerate a few seconds of delay? | Allows async execution and eventual consistency |
| How many times should a listener retry? | Defines durability, backoff, alerts, and stop thresholds |
| Which listener has high business priority? | Shapes dedicated monitoring/SLAs per consumer |

**Do not use `@Order` on listeners to model long-lived business dependencies.** When moving to async, post-commit, or retries, completion order can vary. If Notifications should only send after Billing creates an invoice, use an `InvoiceIssued` event published by Billing upon completion.

## 11. Error handling, retries, and the Event Publication Registry

With a regular `@EventListener`, if a synchronous listener throws an exception, the error usually propagates to the publisher. If a listener uses `@Async`, the task may fail after the publisher has already returned. Neither approach **creates a durable queue on its own**.

Spring Modulith provides the **Event Publication Registry** to track publications for matching transactional event listeners when a storage mechanism is configured. In a design using a persistent publication store:

1. The publisher modifies business data and publishes an event within a transaction.
2. Pending publications are persisted alongside the source transaction via the supported mechanism.
3. After commit, transactional listeners execute.
4. A publication is marked complete after its listener succeeds.
5. Incomplete publications can be queried and resubmitted according to configured policies.

```mermaid
flowchart TD
    O["Orders: modify and publish"] --> P["Record publication for transactional listener"]
    P --> C{"Source transaction commits?"}
    C -->|No| X["Roll back changes and publication"]
    C -->|Yes| L["Listener processes after commit"]
    L --> S{"Succeeds?"}
    S -->|Yes| D["Mark complete"]
    S -->|No| U["Incomplete publication"]
    U --> R["Recovery / resubmit per configuration"]
    R --> L
```

**Important distinction:** the Event Publication Registry **does not by default track every synchronous `@EventListener` method**. A listener using only `@EventListener` does not automatically receive durable publication guarantees. To use the registry/retries for reactions requiring reliability, choose a transactional listener and configure the store, transactions, and reprocessing appropriate for your Spring Modulith version.

### 11.1. Why is idempotency needed even with a registry?

Suppose Billing has already committed the invoice, but the process crashes before the listener's publication is marked complete. The registry may resubmit it, causing Billing to receive the same `OrderConfirmed` again.

Consumer example:

```java
@Service
public class InvoiceService {

    private final InvoiceRepository invoices;

    public InvoiceService(InvoiceRepository invoices) {
        this.invoices = invoices;
    }

    @Transactional
    public void createIfAbsent(UUID orderId, UUID eventId) {
        if (invoices.existsByOrderId(orderId)) {
            return;
        }
        invoices.save(Invoice.forOrder(orderId, eventId));
    }
}
```

If the business rule requires **one invoice per order**, add a **unique constraint on `invoice.order_id`**. Checking `existsByOrderId` before inserting does not fully protect when two listeners run concurrently.

`eventId` identifies the same event instance; `orderId` is the appropriate business invariant key in this example. For emails, payments, or external side effects, use the target API's idempotency key or reconciliation and compensation mechanisms. **The registry and retries do not guarantee exactly-once delivery.**

### 11.2. Do not swallow listener errors silently

If a listener catches an exception, only logs it, and returns normally, the tracking system may treat that execution as **successful** even though the business work did not happen:

```java
@ApplicationModuleListener
public void on(OrderConfirmed event) {
    try {
        invoices.createIfAbsent(event.orderId(), event.eventId());
    } catch (RuntimeException ex) {
        log.error("Failed to create invoice", ex);
        // Swallowing the error allows the infrastructure to mark the listener as completed.
    }
}
```

If you want the publication to remain incomplete for retry, let the error propagate according to the framework mechanism and configured policy (or explicitly track state and coordinate retries with another clearly designed mechanism). Classify retryable errors versus permanent business errors; never retry indefinitely without bounds.

## 12. Testing `@EventListener` and transactional behavior

A solid test suite should distinguish **event published**, **listener received**, **side effect committed**, and **event reprocessed after failure**.

### 12.1. Testing the publisher with `PublishedEvents`

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify published event types and payloads:

```java
@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired
    OrderService orders;

    @Test
    void publishesOnValidConfirmation(PublishedEvents publishedEvents) {
        UUID orderId = prepareConfirmableOrder();

        orders.confirm(orderId);

        assertThat(publishedEvents.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, orderId))
                .hasSize(1);
    }

    private UUID prepareConfirmableOrder() {
        // The project needs to implement a real order data fixture.
        throw new UnsupportedOperationException("Implement test fixture");
    }
}
```

This is an illustrative skeleton; add the corresponding imports, fixtures, and test dependencies. Also test invalid orders, already-confirmed orders, and duplicate requests to ensure the publisher does not emit unintended events.

### 12.2. Testing synchronous listeners

For the default `@EventListener`, an integration test can publish an event from `ApplicationEventPublisher` and verify the listener bean is invoked before the publish call finishes. If the listener throws, check whether the exception propagates to the publisher under the actual configured multicaster.

For tests using transactions, decide explicitly whether a commit is required. A synchronous `@EventListener` can run **before commit**, so a test that only publishes and receives an event does not prove source data committed.

### 12.3. Testing post-commit and async behavior

For `@TransactionalEventListener(AFTER_COMMIT)` and `@ApplicationModuleListener`:

- Create a **source transaction that truly commits**. If the test method is annotated with `@Transactional` and the framework rolls back at the end, `AFTER_COMMIT` callbacks may not run.
- For async execution, wait on an **outcome condition** using Spring Modulith's `Scenario` or a polling utility with a timeout instead of a fixed `Thread.sleep(...)`.
- Trigger a source rollback to verify the post-commit listener does not perform side effects.
- Simulate listener failure, inspect incomplete publications, and resubmit against an actual persistent publication store.
- Replay the same event to verify idempotency and unique constraints.

### 12.4. Testing module boundaries

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test detects invalid dependencies between modules, not email delivery failures or transaction reliability.

## 13. Observing listeners and investigating failures

In a multi-consumer system, the publisher returning HTTP 200 **does not prove** all post-commit/async reactions completed. Each listener needs observable signals:

| Signal | Example | Value |
|---|---|---|
| **Event identity** | `eventId`, `eventType` | Identifies which instance is being processed |
| **Business identity** | `orderId` | Traces along the business flow |
| **Listener identity** | `InvoiceCreationListener` | Identifies the responsible consumer |
| **Transaction outcome** | committed/rolled back | Distinguishes source rollback from consumer failure |
| **Processing outcome** | succeeded/failed/retrying | Shows which steps remain pending |
| **Latency** | Time from publish to completion | Measures eventual consistency lag |
| **Registry backlog** | Incomplete publication count, oldest age | Detects persistent failures |
| **Correlation** | `correlationId`, tracing context | Connects the request to downstream processing |

Structured log example:

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "f7e62d29-3a0e-4704-9dbd-41f53a723031",
  "orderId": "1d41811e-87a7-4f24-b7e1-7436b599177d",
  "listener": "InvoiceCreationListener",
  "outcome": "FAILED",
  "errorCategory": "DATABASE_TIMEOUT"
}
```

This is an **application-chosen** log schema, not a default Spring Modulith format. Avoid logging sensitive payload fields; avoid putting very high-cardinality IDs like `eventId` or `orderId` into **metrics labels**. Those IDs belong in structured logs and trace attributes.

When using `@Async`, MDC and trace context may not automatically propagate across threads. For reprocessing after a restart, the original request context may also be gone; therefore, business correlation data should be stored durably in the event or persisted metadata.

## 14. Common mistakes when using `@EventListener`

| Mistake or false assumption | Consequence | Fix |
|---|---|---|
| Assuming `@EventListener` is async by default | Requests blocked by slow listeners | Check dispatch behavior; enable async appropriately |
| Assuming listeners always run after commit | Emails sent for transactions that roll back | Use `@TransactionalEventListener(AFTER_COMMIT)` |
| Writing a listener in an unmanaged object | Method is never registered | Use `@Component`/`@Bean` and proper component scanning |
| Adding extra service parameters to handler | Listener method violates event-binding rules | Inject dependencies via the constructor |
| Using `@Async` without configuring async/executor | Unexpected behavior or unsuitable resource usage | Enable/configure async and test |
| Relying on `@Order` to orchestrate async workflows | Completion order is not guaranteed | Use follow-up events or orchestration |
| Letting a sync listener call external systems | Side effects do not roll back with source DB | Choose post-commit or outbox pattern appropriately |
| Catching and swallowing exceptions in reliable listeners | Publications may be marked complete despite business failure | Design explicit error propagation/retry |
| Assuming `@EventListener` is automatically tracked by Event Publication Registry | Crashes can lose reactions | Use transactional listeners and an appropriate persistent store |
| Listener creates invoices on duplicate event delivery | Duplicate invoices or payments | Idempotency, unique constraints, and concurrency tests |
| Putting Orders entities into the event contract | Consumers couple to source implementation | Publish immutable events with needed IDs/snapshots |
| Using events like synchronous queries for immediate results | Unclear control flow and return state | Call a public API when a synchronous result is truly required |

## 15. Practice exercise: migrating from direct calls to listeners

**Scenario:** a Spring Boot/Spring Modulith application has `Orders`, `Billing`, and `Notifications` modules. Orders confirms orders; Billing needs to generate invoices; Notifications needs to send confirmations. The goal is to reduce direct coupling, preserve module boundaries, and handle reactions reliably.

**Steps:**

1. Define `OrderConfirmed(eventId, orderId, occurredAt)` under an API/named interface package of Orders.
2. In `OrderService.confirm`, publish the event only after a valid state transition inside the transaction.
3. Write a synchronous `@EventListener` to **log** the event and observe execution order relative to `publishEvent`.
4. Write a test forcing the synchronous listener to throw an exception; inspect how the publisher/transaction is affected.
5. Add an `@EventListener(condition = "...")` for a separate alert event and verify only matching events are handled.
6. Switch the invoice-creation listener to `@ApplicationModuleListener`; verify the source transaction commits before creating the invoice.
7. Switch the notification reaction to `@TransactionalEventListener(AFTER_COMMIT)` or an appropriate post-commit mechanism with retries.
8. Configure an executor if using async; bound queue size and observe failed/rejected tasks.
9. If recovery is required, configure the Event Publication Registry with persistence and a resubmission policy matching your Spring Modulith version.
10. Add a unique constraint `invoice.order_id`, reprocess the event, and verify no duplicate invoice is created.
11. Write `ApplicationModules.verify()` and integration tests for commit/rollback, async listeners, and registry recovery.
12. Add logs with `eventId`, metrics by event type/listener, and alerts for backlogged publications.

### 15.1. Acceptance criteria

| Criterion | How to verify |
|---|---|
| Orders has no direct dependency on Billing services | Inspect imports/constructors and module tests |
| `@EventListener` is registered properly | Integration test publishing and receiving the event |
| Synchronous listener runs inside publish call by default | Call-order and exception tests |
| No notification sent for rolled-back transactions | Post-commit callback test |
| Billing creates invoices after source commit | Real-transaction integration test |
| Reprocessing does not duplicate invoices | Idempotency and unique-constraint tests |
| Failed publications can be detected/retried when configured | Persistent registry and recovery tests |
| Failed events and listeners can be traced | Structured logs, metrics, and tracing |

### Self-check questions

1. How does Spring register `@EventListener` on an object's method?
2. Why can `@EventListener` run before the publisher's transaction commits by default?
3. How does Spring select listeners by event type and `condition`?
4. Does `@Order` guarantee that two asynchronous listeners finish in order?
5. What is the difference between `@Async @EventListener` and `@TransactionalEventListener(AFTER_COMMIT)`?
6. When is `@ApplicationModuleListener` a better fit than plain `@EventListener`?
7. Why does the Event Publication Registry not guarantee tracking for every synchronous listener by default?
8. How do you design an invoice-creation listener that can run again without producing duplicate invoices?
9. Why does a test that rolls back by default fail to prove an `AFTER_COMMIT` listener works?
10. When a request returns success but Billing has no invoice yet, what observability signals should you inspect?

## 16. Key takeaways

`@EventListener` is the mechanism for declaring a listener method for **application events** in Spring. It enables modules to react to events without the publisher directly calling each consumer. **By default, the method runs synchronously on publish**, often within the active transaction context, so listener exceptions and side effects can affect the publisher.

In Spring Modulith, when a reaction is only allowed **after source data commits** or must run **asynchronously in a new transaction**, choose `@TransactionalEventListener` or `@ApplicationModuleListener` according to the required semantics. When crash recovery is needed, add the **Event Publication Registry with persistent storage**, retries, idempotency, commit/rollback tests, and per-consumer observability. Module boundaries and public event contracts must remain cleanly enforced.

### References

- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events): `ApplicationEventPublisher`, `@EventListener`, `condition`, and `@Order`.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener`, transaction phases, and fallback execution.
- [Spring Framework — Annotation-driven Asynchronous Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async): `@EnableAsync`, `@Async`, and executors.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and Event Publication Registry.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
