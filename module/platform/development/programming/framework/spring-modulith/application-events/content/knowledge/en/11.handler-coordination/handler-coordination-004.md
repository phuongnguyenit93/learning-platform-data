# Independent Handlers

> **Chapter:** Handler Coordination  
> **Module:** `SPRING_MODULITH_APPLICATION_EVENTS` — inter-module communication in Spring Modulith using application events to reduce coupling and protect business boundaries; practicing publishers, listeners, post-commit processing, the Event Publication Registry, retries, testing, and observability for reliable event delivery.

## 1. What problem do independent handlers solve?

In an e-commerce application, when **Orders** confirms an order, multiple modules need to react:

- **Billing** issues an invoice for the confirmed order.
- **Notifications** sends an order confirmation notice.
- **Loyalty** calculates reward points.
- **Analytics** records sales statistics.

If `OrderService` calls each service directly, Orders becomes aware of every recipient and must coordinate their work:

```java
@Transactional
public void confirm(UUID orderId) {
    orders.confirm(orderId);
    billing.issueInvoice(orderId);
    notifications.sendOrderConfirmed(orderId);
    loyalty.awardPoints(orderId);
}
```

This snippet **illustrates the problem**: sending emails or calling external systems inside the source transaction also creates the risk of non-rollbackable side effects. When adding Analytics or changing how notifications are sent, Orders code may have to change even though order confirmation business logic has not changed.

With **independent handlers**, Orders simply publishes a business fact: `OrderConfirmed`. Other modules register listeners and handle the reactions they own:

```mermaid
flowchart LR
    O["Orders\nConfirm order"] --> E(("OrderConfirmed"))
    E --> B["Billing handler\nCreate invoice"]
    E --> N["Notifications handler\nSend confirmation"]
    E --> L["Loyalty handler\nAward points"]
    E --> A["Analytics handler\nUpdate metrics"]
```

**Independent handlers** means each handler has **its own responsibility, data, and processing outcome**, without requiring another handler to finish in order for it to complete its own reaction. Multiple handlers may receive the **same event instance**, but they do not share a common post-processing transaction or a simultaneous completion guarantee.

Independence here has three dimensions:

1. **Code independence:** Billing's listener does not import internal services or repositories from Notifications.
2. **Business independence:** Billing does not require Notifications to succeed in sending an email before issuing an invoice.
3. **Failure-handling independence:** Billing can complete while Notifications fails, provided both reactions are designed as post-commit with their own transactions and error-handling mechanisms.

This is an **architectural goal**, not an automatic property of every `@EventListener`. If you use synchronous pre-commit listeners, an exception in one handler can still affect the publisher's transaction and other listeners.

## 2. One event, multiple handlers: fan-out

The pattern where one publisher emits an event and multiple consumers listen to it is called **fan-out**. The publisher announces **what happened**, rather than sending a list of commands to individual handlers.

```mermaid
sequenceDiagram
    participant O as Orders
    participant DB as Database
    participant B as Billing
    participant N as Notifications
    participant L as Loyalty
    O->>DB: Confirm Order in transaction A
    O->>O: publish OrderConfirmed
    DB-->>O: Commit A succeeds
    par Independent post-commit reactions
        O-->>B: OrderConfirmed
        B->>B: Create invoice (transaction B)
    and
        O-->>N: OrderConfirmed
        N->>N: Send confirmation
    and
        O-->>L: OrderConfirmed
        L->>L: Award points (transaction L)
    end
```

The diagram depicts **logically independent processing branches**. It **does not claim** that all three handlers always run on three separate threads, always start at the same time, or finish in a fixed order. That depends on listener types and executor/transaction configuration.

### 2.1. What you may and may not assume

| Aspect | Can be designed/expected | Should not be assumed |
|---|---|---|
| Publisher | Orders knows only the event contract | All listeners finish before the request returns |
| Handler | Each handler owns its own data and actions | Another handler has already succeeded |
| Transaction | Each post-processing step can have its own transaction | All handlers commit or roll back together |
| Ordering | Dependencies can be expressed explicitly via another event | `@Order` guarantees async completion order |
| Errors | Each handler can be tracked/retried separately | A handler failure is safely ignored without monitoring |
| Delivery | Durability can be improved with a publication store | Calling `publishEvent` alone guarantees durable delivery |
| Reprocessing | Idempotency can prevent duplicate effects | Events are delivered strictly once |

The goal of this lesson is to organize fan-out so that **each branch can be developed, tested, operated, and recovered cleanly**.

## 3. Defining each handler's responsibility boundary

An independent handler should be able to answer four questions:

1. **Why** does it care about this event?
2. **Which data** does it own?
3. **How is completion** defined?
4. **If processing fails or repeats**, what must it do?

Example:

| Module | Why does it consume `OrderConfirmed`? | Owned resource | Success condition |
|---|---|---|---|
| Billing | Create an invoice | Billing's invoice table | Valid invoice is committed |
| Notifications | Send order confirmation | Notification delivery state, mail integration | Sent/status recorded per provider contract |
| Loyalty | Record reward points | Loyalty's points ledger | Valid points entry committed |
| Analytics | Update metrics | Analytics read model/report | Projection updated validly |

Avoid letting Billing modify Loyalty tables directly or letting Notifications depend on `BillingInvoiceListener` having run. Each handler **should update only state owned by its own module**.

### 3.1. Independence does not mean ignoring business invariants

If issuing an invoice **must be a prerequisite before the order is confirmed**, you cannot arbitrarily push it into an independent post-commit handler while still promising "confirming the order and issuing the invoice are atomic." In that case, revisit transaction boundaries and state semantics.

Conversely, if the business accepts "order confirmed, invoice being issued," post-commit fan-out is a reasonable choice. The system can represent `invoiceStatus = PENDING` until Billing finishes.

## 4. Shared event contract without leaking implementation

In Spring Modulith, Orders owns order confirmation and publishes `OrderConfirmed`. Other modules only need to know the **public event**, and should not import internal entities or repositories of Orders.

Illustrative module layout:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   └── OrderConfirmed.java
│   └── internal
│       ├── OrderService.java
│       └── OrderRepository.java
├── billing
│   ├── package-info.java
│   └── internal
│       ├── OrderConfirmedHandler.java
│       └── InvoiceService.java
├── notifications
│   └── internal
│       └── OrderConfirmationHandler.java
└── loyalty
    └── internal
        └── OrderPointsHandler.java
```

Mark the events package as a named interface:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

An immutable, concise contract with identity:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        UUID correlationId
) {
    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        Objects.requireNonNull(correlationId, "correlationId");
    }
}
```

`eventId` identifies a **single event occurrence**; `orderId` identifies the business entity. `correlationId` helps link steps within the same workflow. Do not equate `eventId` with `orderId`, because a single order can emit multiple events at different times.

If Billing is allowed to depend only on Orders' `events` interface:

```java
// billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.billing;
```

Similarly, other receiving modules can allow only `orders::events`. This rule protects **source-code dependency boundaries**; it does not determine listener ordering or retry behavior.

## 5. The publisher emits only when the business fact actually occurs

Example of Orders confirming an order in a transaction:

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
    public void confirm(UUID orderId, UUID correlationId) {
        Order order = orders.findById(orderId).orElseThrow();

        // Example domain API: true only when a valid state transition occurs.
        if (!order.confirmIfAllowed()) {
            return;
        }

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock),
                correlationId
        ));
    }
}
```

This is illustrative code, assuming `Order` is a managed entity and `confirmIfAllowed()` enforces all business invariants. In practice, prevent **two concurrent requests** from emitting two events for the same state transition; use optimistic locking, pessimistic locking, or atomic conditional updates depending on the domain.

**The publisher does not inject `InvoiceService`, `EmailGateway`, or `PointsLedger`**. Adding or removing a handler in another module does not require editing `confirm(...)`.

Calling `publishEvent` inside a transaction does not prove the transaction has committed. For reactions valid only after commit, consumers must choose listeners with the appropriate transaction phase.

## 6. Implementing two independent handlers with `@ApplicationModuleListener`

### 6.1. Billing: creating an invoice under its own ownership

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedHandler {

    private final InvoiceService invoices;

    OrderConfirmedHandler(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        invoices.issueIfAbsent(
                event.orderId(), event.eventId()
        );
    }
}
```

Billing consumes only the event contract, then calls a service **belonging to the Billing module**. Billing owns the invoice commit timing and data.

### 6.2. Notifications: sending confirmation without waiting for Billing

```java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmationHandler {

    private final ConfirmationDeliveryService delivery;

    OrderConfirmationHandler(ConfirmationDeliveryService delivery) {
        this.delivery = delivery;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        delivery.sendIfNeeded(
                event.orderId(), event.eventId()
        );
    }
}
```

`ConfirmationDeliveryService` is an application-implemented service. The name `sendIfNeeded` **does not automatically prevent duplicate emails**: if the provider does not support idempotency and the handler can retry, you must design delivery state, deduplication keys, idempotency keys, or channel-specific reconciliation.

The two listeners do not call each other. `BillingOrderConfirmedHandler` does not need to know `OrderConfirmationHandler` exists. They can be added, modified, or disabled independently if business contracts and requirements permit.

### 6.3. Why use `@ApplicationModuleListener`?

Spring Modulith provides `@ApplicationModuleListener` as a convenience combining a transaction-bound listener with the **post-commit phase**, **asynchronous** execution, and a **new transaction** for the reaction (with `REQUIRES_NEW` semantics).

This fits cross-module fan-out because:

- When Orders **rolls back**, post-commit listeners are not triggered to produce post-commit side effects.
- Billing and Notifications can run in transactions/steps **isolated from Orders' transaction**.
- A failure in Billing **cannot roll back** the already-committed Orders transaction.
- Processing can continue after the source request has returned its response.

The application still needs appropriate async configuration, such as enabling `@EnableAsync` and selecting a bounded executor. Listeners can compete for executor threads or database connections, so "logical independence" **does not mean zero mutual performance impact**.

## 7. Independent handlers and transactions: no all-or-nothing across handlers

A post-commit fan-out workflow can reach these states:

| Orders | Billing | Notifications | Assessment |
|---|---|---|---|
| Uncommitted/rolled back | Does not run post-commit | Does not run post-commit | No source fact to react to |
| Committed | Processing | Processing | System in intermediate state |
| Committed | Succeeded | Succeeded | Reactions complete |
| Committed | Succeeded | Failed | Valid invoice; notification needs retry |
| Committed | Failed | Succeeded | Order confirmed; invoice needs recovery |
| Committed | Failed | Failed | Source committed; consumers must reprocess |

For example, a successful email **does not prove** Billing created the invoice. If the UI needs to show status, model `invoiceStatus = PENDING/ISSUED/FAILED` or corresponding states in the owning module, avoiding collapsing all reactions into a single "order completed" boolean.

### 7.1. Comparing three listener types

| Type | Timing | Notes when independence is desired |
|---|---|---|
| `@EventListener` | Typically runs synchronously on publish | Exceptions can affect the publisher and block remaining listeners; not post-commit |
| `@TransactionalEventListener` | Defaults to `AFTER_COMMIT`, not automatically async | Can be used post-commit; writing new data needs an appropriate new transaction |
| `@ApplicationModuleListener` | Post-commit, async, new transaction | Suits cross-module fan-out; still needs executor, registry/retry, and idempotency setup |

With `@TransactionalEventListener`, an event published **outside a transaction** does not trigger the listener by default unless `fallbackExecution = true` is set. Clarify how publishers emit events and test with real transactions.

### 7.2. Do not use exceptions to "roll back everything"

If Billing fails post-commit, **throwing an exception** from Billing does not roll back Orders. This is an intentional consequence of separating transactions. If a failed reaction requires compensating business logic, model an **explicit compensating action**, such as transitioning invoice processing state to failed or emitting an outcome event owned by Billing; do not expect a single transaction to wrap every handler.

## 8. Ordering coordination: truly independent or only superficially independent?

**Anti-example:** Notifications wants to email *including the invoice number* while listening only to `OrderConfirmed`:

```java
@ApplicationModuleListener
public void on(OrderConfirmed event) {
    Invoice invoice = invoices.findByOrderId(event.orderId());
    mail.sendInvoice(invoice);
}
```

The code above has three problems:

1. Notifications depends on **Billing's internal output**.
2. Billing may not have created the invoice yet when Notifications runs.
3. Notifications may break module boundaries if it directly reads Billing's internal repositories/entities.

In this case, the two reactions are **not independent in business terms**. Do not add `@Order` and assume Billing will definitely finish before Notifications, because post-commit handlers can run asynchronously and retry differently.

### 8.1. Proper design: publish an event when the next fact is produced

If Notifications must send only after the invoice is issued:

```mermaid
flowchart LR
    O["Orders"] --> E1(("OrderConfirmed"))
    E1 --> B["Billing\nIssue invoice"]
    B --> E2(("InvoiceIssued"))
    E2 --> N["Notifications\nSend invoice"]
    E1 --> L["Loyalty\nAward points"]
```

Billing owns `InvoiceIssued` and publishes it once invoice issuance has occurred per contract. For reactions requiring a committed fact, Notifications listens to that event **after Billing's commit**. This is choreography with **explicit** causality, rather than an implicit order between two handlers both listening to `OrderConfirmed`.

### 8.2. When should you use orchestration?

| Situation | Option worth considering |
|---|---|
| Analytics and Loyalty react on their own without waiting for each other | Independent handlers |
| Sending order confirmation email without needing the invoice | Independent Notifications handler on `OrderConfirmed` |
| Sending invoice PDF only once Billing finishes issuing it | Listen to `InvoiceIssued` |
| Flow with multiple mandatory steps, timeouts, retries, cancellation/compensation | Process manager/orchestrator |
| Immediate aggregated result required from multiple tasks | Synchronous API/coordination flow fits better than post-commit fan-out |

A simple rule of thumb: **if one handler needs to check "has the other handler run yet?" to know whether it can do its work, they are not independent**. Model the intermediate fact, workflow, or orchestration properly.

## 9. Failure independence: separating completion status per handler

With post-commit listeners, each handler can succeed or fail independently. In Spring Modulith, the **Event Publication Registry** can help track publications corresponding to transactional event listeners when configured with an appropriate store.

Conceptually, one `OrderConfirmed(E-42)` event instance has two publications to handle:

```text
Event instance: OrderConfirmed, eventId = E-42
  ├── Listener Billing        -> publication P-B  -> COMPLETED
  └── Listener Notifications  -> publication P-N  -> INCOMPLETE
```

`P-B` and `P-N` are **hypothetical IDs for illustration**. They do not necessarily match `eventId` in the payload or follow Spring Modulith's exact table schema.

Core point: one handler succeeding **does not erase the remaining processing obligation of another handler**. The publication for Notifications must be tracked/recovered according to policy without forcing Billing to recreate the invoice.

```mermaid
flowchart TD
    O["Orders changes and publishes"] --> R["Register durable publications\nfor each transactional listener"]
    R --> C{"Source transaction commits?"}
    C -->|No| X["Roll back changes and publications"]
    C -->|Yes| F["Post-commit fan-out"]
    F --> B["Billing"]
    F --> N["Notifications"]
    B --> BS{"Succeeded?"}
    N --> NS{"Succeeded?"}
    BS -->|Yes| BC["Billing publication completed"]
    BS -->|No| BR["Billing remains pending/retry"]
    NS -->|Yes| NC["Notifications publication completed"]
    NS -->|No| NR["Notifications remains pending/retry"]
```

**Configuration caveat:** The registry must be **configured with an appropriate persistent event publication store** and a real source transaction; merely calling `publishEvent` or adding `@ApplicationModuleListener` does not automatically guarantee crash recovery. Marking completion, automatic resubmission, and cleanup behaviors depend on the Spring Modulith version and configuration. Do not assume every synchronous `@EventListener` has durable publications.

## 10. Per-handler retries and the risk of duplicate processing

An event delivery **can happen more than once** if recovery retries. Suppose:

1. Billing receives `E-42` and saves the invoice successfully.
2. The application stops before Billing's publication is marked completed.
3. The registry detects the incomplete publication and resubmits it.
4. Billing receives `E-42` again.

Without deduplication, the system could create **two invoices for one order**.

### 10.1. Idempotency must align with each handler's business semantics

| Handler | Business invariant | Potential deduplication key |
|---|---|---|
| Billing | One invoice per order in the example | `orderId` with a unique constraint |
| Loyalty | Each order credited once per point type | `(orderId, pointType)` or `(consumerId, eventId)` |
| Analytics | An event is applied only once to a projection | `(projectionId, eventId)` |
| Notifications | One notification/send per policy | `(orderId, notificationType)` plus provider-side idempotency when available |

Not every handler needs the same key. `eventId` fits when preventing reprocessing of the **same event instance**. A business key fits when preventing two events with different IDs from violating a **business invariant**.

Example Billing service:

```java
package com.acme.shop.billing.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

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

        invoices.save(Invoice.forOrder(orderId, eventId));
    }
}
```

`existsByOrderId` is a readable helper check, but **it cannot prevent race conditions** when two processes both observe "does not exist yet." In a model with at most one invoice per order, the database must enforce a **unique constraint on `orderId`** and the code must handle conflicts properly. If business rules allow multiple invoices per order, choose a different key reflecting the **true uniqueness condition**.

### 10.2. Do not swallow errors and accidentally report success

```java
@ApplicationModuleListener
public void on(OrderConfirmed event) {
    try {
        invoices.issueIfAbsent(event.orderId(), event.eventId());
    } catch (Exception error) {
        log.error("Cannot issue invoice", error);
        // Wrong if the registry treats a normal return as completed.
    }
}
```

If a listener merely logs and returns normally despite a failed side effect, the infrastructure may mark the publication **completed** and stop retrying. Handlers must distinguish transient errors from permanent errors, log with context, and then **propagate the error** per retry policy or transition to an explicitly managed error state.

For email/payment via external providers, the handler's database transaction **does not enclose** the provider-side effect. A timed-out call may have already succeeded on the receiver's side. Therefore, external idempotency design, reconciliation, or compensation is an essential part you cannot omit.

### 10.3. Retries require bounds and observability

Design a retry policy for each consumer:

- Classify **transient errors** such as timeouts/connection pool exhaustion versus **permanent errors** such as invalid contract payloads.
- Use backoff and resource limits to avoid a thundering herd of publications retrying simultaneously when a service recovers.
- Monitor incomplete publication count, oldest age, and attempt counts.
- Maintain procedures for data fixes and manual recovery/resubmission when needed.
- Plan how to handle "poison events" so one perpetually failing record does not block the entire stream.

Do not claim the Event Publication Registry inherently provides a specific retry policy without checking the **deployed version and configuration**.

## 11. Logical independence still shares resource dependencies

Billing and Notifications do not call each other, yet they may share:

- The thread pool for async listeners.
- The database connection pool.
- CPU, memory, and I/O limits of the same Spring Boot application.
- Logging/metrics pipelines or network bandwidth.

If slow email sending in Notifications saturates all worker threads, Billing can **be delayed** even though the two handlers are completely independent in business logic.

### 11.1. Designing an appropriate executor

A baseline configuration:

```java
package com.acme.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class EventAsyncConfiguration {

    @Bean("applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("module-event-");
        executor.initialize();
        return executor;
    }
}
```

This is an **example configuration**, not optimal sizing. When using `@ApplicationModuleListener` (an annotation meta-annotated with `@Async`), verify how the framework selects the executor in your running Spring version; naming a bean `applicationTaskExecutor` in the example does not automatically prove every listener will use it. If Billing and Notifications need resource isolation, configure separate executors per group through supported async mechanisms or offload long I/O tasks to dedicated queues/workers.

**Also observe task rejections:** if the queue is full, an unstarted reaction must still be recorded and recovered per promised guarantees. A persistent publication store can help track incomplete work, but retry/recovery must be configured and tested.

### 11.2. Avoid holding locks for too long

Each handler should keep DB transactions and locks narrow. Do not hold a database lock across a slow email call unless strictly necessary. Separate delivery state persistence from external calls when needed, while also designing intermediate states, idempotency, and failure points.

## 12. Eventual consistency across handlers

With post-commit fan-out, module states **do not appear simultaneously**. After Orders commits:

```text
t0: Orders.status = CONFIRMED
t1: Billing.invoice = PENDING, Notifications = PENDING
t2: Billing.invoice = ISSUED, Notifications = PENDING
t3: Billing.invoice = ISSUED, Notifications = SENT
```

The order of `t2` and `t3` can swap. There is no default guarantee that Billing completes before Notifications.

This is **eventual consistency** when the system tolerates intermediate states and converges toward the desired state. Clarify:

1. Which state is displayed to the user immediately after `confirmOrder`?
2. What is the maximum acceptable reaction latency?
3. If a handler fails repeatedly, should a `FAILED_RETRYING` status or alert be surfaced?
4. Does any business rule require halting/reversing work because another handler failed?
5. Can operators detect and remediate stuck publications?

If an invariant requires all steps to **commit together** before returning a result, independent post-commit fan-out handlers are **not** the right pattern for that invariant.

## 13. Testing independent handlers across assurance layers

Do not test only that `publishEvent(...)` was called. Prove **right event, right listener, right transaction, right outcome, and right error handling**.

### 13.1. Testing that the publisher emits the right event

With Spring Modulith, `@ApplicationModuleTest` and `PublishedEvents` help verify published events:

```java
@ApplicationModuleTest
class OrderPublicationTests {

    @Autowired
    OrderService orders;

    @Test
    void emitsEventOnlyForConfirmedOrder(PublishedEvents published) {
        UUID orderId = createConfirmableOrder();
        UUID correlationId = UUID.randomUUID();

        orders.confirm(orderId, correlationId);

        assertThat(published.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, orderId)
                .matching(OrderConfirmed::correlationId, correlationId))
                .hasSize(1);
    }

    private UUID createConfirmableOrder() {
        // Replace with actual fixture in the project.
        throw new UnsupportedOperationException("Provide test fixture");
    }
}
```

This is an **illustrative skeleton** requiring proper imports, fixtures, and test dependencies. Also test already-confirmed orders, invalid orders, and concurrent requests so no event is emitted without a valid state transition.

### 13.2. Testing module boundaries

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test verifies part of module boundaries: APIs/named interfaces, disallowed dependencies, and dependency cycles. It does not prove two handlers are genuinely independent in **business semantics**, nor does it measure latency or retries.

### 13.3. Testing that when one handler fails, the other still completes

A high-value integration test:

1. Uses a test database and **genuinely commits** the Orders transaction.
2. Configures a Notifications fake to **throw a transient error**.
3. Awaits Billing completion via a condition and verifies the invoice is committed.
4. Verifies the notification has not been sent while its status/publication still needs processing.
5. Clears the Notifications error and resubmits the corresponding publication.
6. Awaits Notifications completion; verifies Billing did not create an extra invoice.

This proves **failure isolation**, idempotency, and recoverability under realistic configuration.

### 13.4. Test scenario matrix

| Scenario | What to prove |
|---|---|
| Orders rolls back | No post-commit side effects in Billing/Notifications |
| Orders commits; both succeed | Both invoice and notification complete |
| Billing fails, Notifications succeeds | Invoice remains pending/retrying; Notifications is not rolled back |
| Notifications fails, Billing succeeds | Invoice remains valid; Notifications is tracked for retry |
| Resubmit Billing publication | No duplicate invoice created |
| Resubmit Notifications publication | No duplicate notification beyond policy |
| Both handlers run concurrently | No dependency on completion order |
| Executor overloaded | Alerting and recovery plan exist; critical reactions are not silently dropped |
| Publisher retries sending the same event | Preserves `eventId` and per-handler idempotency |
| Old event contract after new deployment | Serializer/handler still understands it or migration exists |

For post-commit listeners, a test method wrapped in a test transaction with **default rollback** can prevent `AFTER_COMMIT` callbacks from running. Ensure the source transaction actually commits. For async execution, use condition- and timeout-based waiting (such as Spring Modulith's `Scenario` API) instead of fixed `Thread.sleep(...)`.

Real recovery tests require a persistent publication store, failure simulation, and a resubmission workflow; unit tests mocking the publisher are **not enough**.

## 14. Observing each handler independently

A successfully published event does not mean every handler processed it successfully. When multiple listeners subscribe to an event, logs and metrics must answer **which branch completed, which is delayed, and which needs retry**.

| Tracked data | Example | Purpose |
|---|---|---|
| Event type + ID | `OrderConfirmed`, `eventId` | Locate the exact event instance |
| Business ID | `orderId` | Correlate with the order |
| Listener/consumer | `BillingOrderConfirmedHandler` | Isolate failing branches |
| Outcome | `COMPLETED`, `FAILED`, `RETRYING` | Know each handler's status |
| Error rate | Failures by event type and handler | Detect degradation |
| Processing latency | From event receipt to completion | Measure handler throughput |
| End-to-end latency | From `occurredAt` to consumer completion | Measure eventual consistency lag |
| Backlog and publication age | Incomplete count, oldest age | Alert on accumulating failures |
| Executor queue/rejection | Queue depth, rejected tasks | Spot shared-resource contention |
| Correlation | `correlationId`, tracing context | Link source request to reactions |

Illustrative structured log record:

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "af273eed-7b25-4bd9-95e8-124782fac011",
  "orderId": "71049141-cf4e-4b75-8bf7-5ccb40e07401",
  "consumer": "BillingOrderConfirmedHandler",
  "outcome": "RETRYING",
  "errorCategory": "DB_TIMEOUT"
}
```

This is a **project-chosen log schema**, not a format auto-generated by Spring Modulith. Avoid logging payloads containing unnecessary PII/tokens. Do not use `eventId`, `orderId`, or `correlationId` as high-cardinality metric labels; keep those in logs/traces, while using bounded dimensions like `eventType`, `consumer`, and `outcome` for metric labels.

When an async listener runs on another thread or a publication is resubmitted after restart, the source HTTP request's MDC/trace context **may no longer be present**. If durable business correlation is needed, pass it via the event contract or persisted and restored metadata.

## 15. Practices that break handler independence

| Anti-pattern | Why it is problematic | Remediation |
|---|---|---|
| Handler A directly calls handler B's internal bean | Cross-module coupling and implementation dependency | Split responsibilities or emit an outcome event from the owner |
| Notifications uses `@Order` to wait for Billing | No completion-order guarantee under async/retry | Listen to `InvoiceIssued` if invoice is needed |
| Multiple handlers update the same business table | Unclear data ownership, higher transaction contention | Place the data under one module owner |
| A handler catches exceptions and ignores them | Publication may be marked completed despite business failure | Propagate errors or manage error state explicitly |
| Adding synchronous `@EventListener` for slow pre-commit work | Blocks request; consumer failure can roll back source | Consider post-commit listeners or appropriate mechanisms |
| Assuming async is automatically post-commit | Task may execute before the source transaction commits | Use an appropriate transactional event listener |
| Assuming a shared registry means "all-or-nothing" | Publications/consumers have independent states | Track per target and compensate when required |
| Retrying without idempotency | Invoices/points/emails may duplicate | Use business keys, unique constraints, provider keys |
| Leaving all handlers on an unbounded executor | Resource exhaustion, higher latency, cascading impact | Bound queues/pools, monitor, and consider isolation |
| Payload contains Orders JPA entities | Consumers depend on lazy state/source schema | Use public immutable event contracts |
| UI shows only "order succeeded" and hides failed handlers | Users/operators miss intermediate states | Surface progress states and alerts appropriately |
| Tests assert only that publisher emitted an event | Does not prove rollback, retries, or failure isolation | Write integration tests following the matrix |

## 16. When should you NOT use multiple independent handlers?

Independent fan-out fits when reactions **do not depend on each other's outcomes** and the business accepts eventual consistency. Do not apply it mechanically in these cases:

- **An invariant requires atomicity:** all updates must succeed/fail together in one transaction. Revisit module boundaries or use synchronous transactional communication.
- **Multiple steps have mandatory ordering:** requires follow-up outcome events, a process manager, or orchestration.
- **The caller needs an immediate aggregated result:** async fan-out does not fit if the HTTP response promises all steps are finished.
- **Complex timeout/compensation control is needed:** use an explicit stateful workflow instead of an implicit chain of callbacks.
- **External side effects are non-idempotent and cannot be reconciled:** delivery design must be carefully evaluated before enabling automatic retries.

Sometimes a public synchronous API between modules is clearer and easier to control than an event. The goal is **reducing unnecessary coupling**, not turning every call into an event.

## 17. Practice exercise: proving Billing and Notifications are independent

**Context:** A Spring Boot application organized with Spring Modulith has Orders, Billing, and Notifications. A confirmed order must lead to an invoice and a confirmation notice; the two reactions are business-independent.

**Tasks:**

1. Define an immutable `OrderConfirmed` in Orders' API/named interface.
2. Have the publisher emit the event inside `@Transactional` **only when** the order validly transitions to `CONFIRMED`.
3. Write two `@ApplicationModuleListener` methods—one in Billing, one in Notifications. Do not let either handler inject the other's internal services or repositories.
4. Design Billing's `issueIfAbsent` with a **unique constraint on the business key**.
5. Design Notifications with delivery-attempt controls suited to the channel and business rules.
6. Configure a bounded executor along with a queue-full/rejection handling policy.
7. If no post-processing may be lost, configure the Event Publication Registry with a persistent store and a recovery/resubmission procedure.
8. Write a test where **Notifications fails** while **Billing still completes**. Conversely, test **Billing fails** while Notifications still reacts.
9. Resubmit the event with the same `eventId`, verifying neither handler causes duplicate side effects.
10. Write `ApplicationModules.verify()` and integration tests with **real commits and rollbacks**.
11. Add logs/metrics for each handler, publication backlog, publication age, and executor errors.
12. Change the requirement: "send PDF only after the invoice has been issued." Redesign using `InvoiceIssued` instead of trying to force Billing/Notifications order with `@Order`.

### 17.1. Acceptance criteria

| Criterion | Verification method |
|---|---|
| Orders does not depend on Billing/Notifications services | Code review and architecture tests |
| Billing and Notifications do not call each other | Package/import review |
| Rolled-back events cause no post-commit reactions | Rollback integration test |
| Both handlers can complete independently | Test each branch while the other throws |
| A failed handler remains tracked for retry when configured | Inspect incomplete publications for that listener |
| Resubmission creates no duplicate invoices | Concurrency/idempotency tests and unique constraint |
| Notifications are not duplicated beyond policy | Mock provider tests, retries, and idempotency logic |
| No assumption on processing order | Run tests with varied delays/randomized execution times |
| Per-handler backlog is observable | Per-consumer metrics, logs, traces, and alerts |
| When invoice is needed, Notifications waits for `InvoiceIssued` | Test event flow with explicit causality |

### Self-check questions

1. What forms of independence does an "independent" handler encompass? Why can handlers still contend for thread pools?
2. Why must two handlers receiving `OrderConfirmed` **not** be assumed to succeed or roll back together?
3. How does `@EventListener` differ from `@ApplicationModuleListener` in transactions, asynchrony, and error handling?
4. Why does `@Order` not make Notifications wait for Billing to finish creating an invoice in async fan-out?
5. When Billing fails while Notifications succeeds, how should system state be modeled?
6. How does the Event Publication Registry tracking publications per listener help failure isolation?
7. Why do handlers still need idempotency even with a persistent publication store?
8. Must Billing's and Notifications' deduplication keys necessarily be identical?
9. Why is a test that only mocks `ApplicationEventPublisher` insufficient to prove handler independence under failure?
10. When should you use outcome events or orchestration instead of multiple independent handlers?

## 18. Remember

**Independent handlers** is a model where each consumer owns its own reaction to a **shared event**, without requiring other handlers to have finished first. In Spring Modulith, this design works effectively when event contracts are exposed across module boundaries, publishers own only the source truth, and consumers run post-commit with their own transactions, data, and error policies.

However, **fan-out does not create a global transaction, fixed completion order, or exactly-once delivery**. For reliability, use the Event Publication Registry with an appropriate store where needed, design per-handler retries and idempotency, test individual branch failures, monitor backlogs, and embrace eventual consistency. If one reaction must wait for another reaction's outcome, express that causality with an **outcome event** or a **process manager/orchestrator**, rather than pretending the handlers are independent.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, Event Publication Registry, and publication reliability.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): module boundaries, named interfaces, and allowed dependencies.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and post-commit phases.
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events): application event dispatch and `@EventListener`.
