# When to Use Synchronous Processing

> **Chapter:** Synchronous and Asynchronous  
> **Module:** `SPRING_MODULITH_APPLICATION_EVENTS` — inter-module communication in Spring Modulith via application events to reduce coupling, preserve business boundaries, use publishers/listeners, post-commit processing, the Event Publication Registry, retries, testing, and observability for reliable event reactions.

## 1. The right question is not "is synchronous outdated?"

In an e-commerce application structured with Spring Modulith, a user clicks **Confirm Order**. To return an accurate result, the system may need to verify permissions, order state, and business invariants. Afterward, multiple follow-up tasks arise:

- Recalculate the total amount and confirm the order status.
- Check or reserve inventory according to business rules.
- Issue an invoice.
- Send a confirmation email.
- Update analytics and loyalty points.

If you push **everything** to asynchronous execution, the API might return "success" before a mandatory condition has even been verified. If you keep **everything** synchronous, requests slow down because emails, analytics, or external systems are degraded.

The right decision starts from **business semantics and required consistency levels**:

> **Use synchronous processing when the caller needs an immediate result to decide the next step, or when a mandatory condition must be verified and completed within an appropriate transactional boundary.** Use asynchronous/post-commit processing for reactions that can complete later, have explicit intermediate states, and are designed for recovery on failure.

In Spring Modulith, **two synchronous forms must be distinguished**:

1. **Direct, synchronous API call:** module A invokes a public interface of module B and receives an explicit return value or exception.
2. **Synchronous event handling:** A publishes an event via `ApplicationEventPublisher`; a default `@EventListener` executes during the publish call, even though A does not directly know about B.

These two forms are not equivalent in terms of **call contract**, outcome control, or workflow clarity.

## 2. "Synchronous" and "after commit" are two independent axes

A common misconception is that synchronous means "runs in transaction" and asynchronous means "after commit." In reality:

- **Synchronous/asynchronous** describes **whether the caller waits for the task to finish**.
- **Pre/post-commit** describes **when the task runs relative to the source transaction**.
- **Durable/best-effort** describes **whether work can be recovered if the process fails**.

```mermaid
flowchart TD
    P["Orders updates state and publishes"] --> Q{"Listener execution style?"}
    Q -->|"Default @EventListener"| S["Synchronous\nusually before commit"]
    Q -->|"@TransactionalEventListener AFTER_COMMIT"| C["After commit\nnot automatically async"]
    Q -->|"@Async @EventListener"| A["Asynchronous\ndoes not wait for commit"]
    Q -->|"@ApplicationModuleListener"| M["After commit + async\nnew transaction"]
    S -.-> R["Durability and recovery\nare separate decisions"]
    C -.-> R
    A -.-> R
    M -.-> R
```

| Mechanism | Does caller wait? | Relation to source transaction | Default reliability |
|---|---|---|---|
| Direct Java service call | Yes | Can join the same transaction if sharing thread and transaction manager | Does not automatically persist work for retries |
| `@EventListener` | Yes with default multicaster | Typically runs immediately on publisher's thread/transaction | No persistent publication by default |
| `@Async @EventListener` | Usually no | May start **before commit**; does not share transaction context automatically | Not durable by default |
| Default `@TransactionalEventListener` | Callback after commit; not `@Async` automatically | `AFTER_COMMIT`; source has committed | Does not automatically imply durable retries |
| `@ApplicationModuleListener` | Asynchronous | After commit; reacts in a new transaction | Can integrate with Publication Registry when a store is configured |

This table reflects **typical default behavior**; an application can customize multicasters, executors, transaction configuration, or library versions. To make guarantees for a real system, inspect your configuration and test it.

## 3. First criterion: immediate decision or eventual result?

Ask: **If this reaction has not finished yet, can the current API still truthfully return "success" from a business standpoint?**

Examples:

| Task | Needed immediately by caller? | Usually suitable choice |
|---|---|---|
| Check that order is still eligible for confirmation | Yes | Synchronous inside domain/application service |
| Verify permission to confirm order | Yes | Synchronous before persisting state |
| Compute final total to display to buyer | Yes if response guarantees the total | Synchronous in the module owning pricing logic |
| Check transaction limit before approval | Yes if mandatory precondition | Synchronous API or explicit pending/approval flow |
| Persist order status and local data constraints | Yes | Synchronous source transaction |
| Send confirmation email | Usually no | Post-commit/asynchronous |
| Build reports, projections, loyalty points | Usually tolerates delay | Post-commit with retries/idempotency when important |
| Issue invoice | Depends on HTTP contract and business rules | Synchronous, or post-commit reaction with `PENDING` status |

No universal list fits every project. If `confirmOrder` is defined as **succeeding only when the invoice is issued**, Billing cannot be treated as an "optional" reaction merely because the team likes event-driven style. You must change either the **status/response contract** or how the workflow is structured.

### 3.1. Two distinct API contracts

**Contract A — immediate completion:**

```http
POST /orders/{id}/confirm

200 OK
{
  "status": "CONFIRMED",
  "invoiceStatus": "ISSUED"
}
```

If the response promises `invoiceStatus: "ISSUED"`, the server must have solid proof that invoicing finished before returning. If Billing is an external system, a local DB transaction cannot span invoice issuance.

**Contract B — deferred post-processing accepted:**

```http
POST /orders/{id}/confirm

200 OK
{
  "status": "CONFIRMED",
  "invoiceStatus": "PENDING"
}
```

Billing can later publish `InvoiceIssued` and the system updates its state. Returning `202 Accepted` may also fit if **even order confirmation itself** has only been accepted for later processing. The HTTP status code depends on **exactly which part of the work is complete**, not merely on having an async listener behind the scenes.

## 4. Second criterion: must changes succeed or roll back together?

In a modular monolith, multiple modules can run **in the same process**, even sharing a datasource and transaction manager. This makes synchronous calls and participating in a local transaction technically possible. However, **technical possibility** does not mean every cross-module action **should** share a transaction.

### 4.1. Invariants that must be atomic

Suppose the rule is: "Whenever an order is confirmed, the total amount and order status must be updated **together**; a new total with an old status is unacceptable."

Both updates belong in one synchronous transaction inside the **order-owning module**. Domain method:

```java
@Transactional
public ConfirmedOrder confirm(UUID orderId) {
    Order order = orders.findById(orderId).orElseThrow();

    order.recalculateTotal();
    order.confirm(); // Enforces mandatory invariants.

    return new ConfirmedOrder(
            order.getId(),
            order.getConfirmedTotal()
    );
}
```

`ConfirmedOrder` is an illustrative response DTO. Here there is no need to publish an event to validate a condition that the application service **must know** before finishing.

### 4.2. Synchronous cross-module calls: allowed, with an explicit contract

Suppose Orders must check local stock reservation policies owned by Inventory **before confirming**. If both modules share a datasource and an appropriate transaction manager, Orders can call a **public API** of Inventory:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public interface InventoryReservation {

    ReservationResult reserveForOrder(UUID orderId);
}
```

```java
package com.acme.shop.inventory;

public record ReservationResult(
        boolean reserved,
        String reasonCode
) {}
```

Orders consumes the contract:

```java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.InventoryReservation;
import com.acme.shop.inventory.ReservationResult;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final InventoryReservation inventory;

    public OrderService(
            OrderRepository orders,
            InventoryReservation inventory
    ) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();

        ReservationResult result =
                inventory.reserveForOrder(orderId);

        if (!result.reserved()) {
            throw new StockNotAvailableException(result.reasonCode());
        }

        order.confirm();
    }
}
```

`StockNotAvailableException` is a project-defined business exception. This example assumes `InventoryReservation` executes **synchronously within the same transaction management system**, does not call a remote inventory service, and does not catch/swallow exceptions in a way that defeats rollback.

**Architectural boundary:** Orders imports only `com.acme.shop.inventory.InventoryReservation` and API DTOs; it does not import `inventory.internal.StockRepository`. Verify boundaries with Spring Modulith while also weighing whether pulling Inventory into the source transaction increases lock contention or coupling.

### 4.3. When inventory lives in an external service

If `reserveForOrder` makes an HTTP call to an independent Inventory service, `@Transactional` in Orders **cannot automatically roll back** state already persisted in Inventory. A synchronous HTTP call gives an immediate answer, not **cross-system atomicity**.

Coordinating multiple independent systems requires a **stateful workflow**, timeouts, retries, idempotency, and compensation (saga/orchestration) where appropriate. Never promise "one transaction for everything" just because the caller's code is synchronous.

## 5. Direct service call or synchronous event?

This is the single most important decision when organizing communication via application events.

| Criterion | Direct synchronous API call | Synchronous `@EventListener` |
|---|---|---|
| Contract | "Do X and return a result or error" | "Fact Y has happened" |
| Result style | Explicit return value/exceptions | Publisher does not directly receive results from each listener |
| Receivers | Typically one known target API | One event can fan out to many listeners |
| Clarity of mandatory step | High | Low if events are abused as disguised commands |
| Error impact | Clear in the call stack | Synchronous listeners can throw errors back to the publisher |
| Source coupling | Caller depends on target module API | Consumer depends on publishing module's event API |
| Execution order | Explicit in caller code | Can depend on listener/registration order, hard to govern |
| Extending reactions | Usually requires editing the caller | New listeners can be added without modifying the publisher |

### 5.1. When to call directly

Suppose to confirm an order, Orders **must know** whether Inventory succeeded in reserving stock. Write:

```java
ReservationResult result =
        inventory.reserveForOrder(orderId);

if (!result.reserved()) {
    throw new StockNotAvailableException(result.reasonCode());
}
```

This is a **command/query with a mandatory outcome**. Turning it into `OrderConfirmationRequested` and waiting for some listener to throw an error obscures business boundaries: the caller would have to wonder whether a listener exists, ran, and finished.

### 5.2. When a synchronous event can fit

For example, a module wants to update a fast **auxiliary projection** in the same transaction by design. The publisher emits `OrderStatusChanged`; a synchronous listener writes to a read model that the team deliberately chose to keep atomic with source state:

```java
@Component
class OrderSummaryProjector {

    private final SummaryRepository summaries;

    OrderSummaryProjector(SummaryRepository summaries) {
        this.summaries = summaries;
    }

    @EventListener
    public void on(OrderStatusChanged event) {
        summaries.apply(event);
    }
}
```

This example assumes the listener executes synchronously inside the **source transaction**, sharing the necessary transaction manager and datasource. If the listener fails and the exception escapes, the transaction can roll back. The team must **consciously accept** that error coupling; if the projection is merely secondary post-processing not critical to order confirmation, move it after commit.

**Selection rule:** Synchronous events are useful when you want **a single notification to multiple receivers inside the same workflow** and fully understand the failure coupling. When the publisher requires **one specific mandatory outcome**, a synchronous public API is clearer and more reliable.

## 6. Synchronous `@EventListener` inside a transaction: what actually happens?

By default, Spring Framework uses `ApplicationEventPublisher` and a multicaster that invokes matching listeners **immediately on publish**. Example:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

Publisher:

```java
@Transactional
public void confirm(UUID orderId) {
    Order order = orders.findById(orderId).orElseThrow();
    order.confirm();

    events.publishEvent(new OrderConfirmed(
            UUID.randomUUID(),
            orderId,
            clock.instant()
    ));
}
```

Listener:

```java
@Component
class LocalOrderObserver {

    @EventListener
    public void on(OrderConfirmed event) {
        // Runs synchronously under the default multicaster configuration.
        // The Orders transaction has usually not committed yet.
    }
}
```

```mermaid
sequenceDiagram
    participant C as Caller
    participant O as Orders
    participant P as ApplicationEventPublisher
    participant L as @EventListener
    participant DB as DB
    C->>O: confirm(orderId)
    O->>DB: Write state (transaction T)
    O->>P: publishEvent(OrderConfirmed)
    P->>L: on(event) synchronously
    L-->>P: Complete / exception
    P-->>O: return
    O->>DB: Commit T or rollback
    O-->>C: Result
```

Even though the event is named `OrderConfirmed`, invoking a synchronous listener **does not prove the source transaction committed**. After `publishEvent(...)` returns, the `@Transactional` service method still has to finish before the transaction manager commits.

### 6.1. Exceptions and rollbacks

If a synchronous listener throws an uncaught `RuntimeException`, it normally unwinds into `publishEvent(...)` and can cause the source transaction to roll back under Spring's rules:

```java
@EventListener
public void on(OrderConfirmed event) {
    throw new IllegalStateException("Projection failed");
}
```

That is **not** a dependable way to enforce hidden business rules inside a listener in another module. Someone changing an annotation, enabling async, or catching exceptions can accidentally alter order confirmation behavior. Mandatory conditions require explicit call contracts and tests.

If a listener causes external side effects before commit (sending email, calling a payment API), rolling back the transaction **does not undo** those side effects. When side effects must occur only after commit, use a transactional listener or an appropriate outbox design.

### 6.2. Can `@Order` be used?

`@Order` adjusts listener execution priority during synchronous dispatch:

```java
@Order(10)
@EventListener
public void observeFirst(OrderConfirmed event) { /* ... */ }

@Order(20)
@EventListener
public void observeLater(OrderConfirmed event) { /* ... */ }
```

Lower order values have higher priority. However, `@Order` cannot turn a fan-out into a **completion-guaranteed dependency workflow** once listeners run asynchronously or post-commit with independent retries. If Notifications needs **the issued invoice**, let Billing publish `InvoiceIssued` and have Notifications listen to that event.

## 7. When is a synchronous listener genuinely useful?

Evaluate a synchronous listener with these questions:

1. **Is the work small and tightly time-bounded?** If an HTTP call can take seconds, avoid holding requests/transactions idle needlessly.
2. **Must the result complete before the caller proceeds?** If yes, why not use a clearer synchronous API?
3. **If the listener fails, is it acceptable for the publisher to fail/roll back?** If not, choose post-commit.
4. **Can the side effect roll back within the current transaction?** For sending email, no.
5. **Does it depend on uncommitted data?** If so, understand isolation and transaction propagation.
6. **Could the listener move to async in the future?** If moving it would break invariants, hidden coupling already exists.

Examples of synchronous reactions that can make sense within clear boundaries:

- Observing local state for brief, non-I/O-heavy metrics.
- Updating an in-memory structure scoped solely to the current call, with awareness of rollback and without treating it as durable data.
- Synchronizing a local projection that must stay in the same transaction, after weighing a direct service call vs. an event.
- An extension-point mechanism with an explicit contract stating that extension failures fail the source operation.

**Do not use** for sending emails, calling external APIs, or long-running processing unless there is a special reason and the transaction/latency risks are accepted.

## 8. When to choose post-commit or asynchronous over synchronous?

After Orders commits, several reactions can complete independently:

```mermaid
flowchart LR
    O["Orders transaction"] --> C{"Source commit?"}
    C -->|Rollback| X["Do not run post-commit work"]
    C -->|Success| E(("OrderConfirmed"))
    E --> B["Billing\nCreate invoice"]
    E --> N["Notifications\nSend notification"]
    E --> A["Analytics\nUpdate metrics"]
```

Cases favoring post-commit/async reactions:

- Work does not have to finish before the HTTP response.
- Cross-module reactions with their own data ownership and transactions.
- Calling external systems with unpredictable response times.
- Need to shorten lock, DB connection, or request-thread hold times.
- Intermediate states like `INVOICE_PENDING` or `NOTIFICATION_PENDING` are acceptable.
- Consumers need independent observability and retries without rolling back committed source state.

**Asynchronous is not automatically more reliable.** If the app dies between source commit and running an async task without durable publication persistence, reactions can be lost. Reliability must be designed explicitly.

### 8.1. `@TransactionalEventListener`: synchronous, yet after commit

```java
@Component
class OrderNotificationListener {

    private final NotificationGateway notifications;

    OrderNotificationListener(NotificationGateway notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT
    )
    public void on(OrderConfirmed event) {
        notifications.sendConfirmation(event.orderId());
    }
}
```

`@TransactionalEventListener` defaults to the `AFTER_COMMIT` phase and **does not add `@Async` automatically**. The post-commit callback can still run on the source thread; thus the caller may still wait for **callback execution time**, even though the primary commit has finished. If the callback throws, the already-committed source transaction **cannot roll back** just because the callback failed.

If a post-commit callback needs to **write new DB data**, open an appropriate new transaction—such as calling a `@Transactional(propagation = Propagation.REQUIRES_NEW)` service. Source transaction resources remaining bound to the thread right after commit can prevent writes from getting a new commit as expected.

An event published **outside a transaction** will not invoke a transactional listener by default unless `fallbackExecution = true` is enabled.

### 8.2. `@Async @EventListener`: asynchronous, not necessarily after commit

```java
@Async
@EventListener
public void on(OrderConfirmed event) {
    analytics.update(event.orderId());
}
```

If published inside a source transaction, this task **may start before commit**, miss new data, or process work that the source later rolls back. Enable/configure `@EnableAsync` and a suitable executor. Do not use `@Async` as a substitute for selecting the right transaction phase.

### 8.3. `@ApplicationModuleListener`: a well-suited convenience across modules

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
                event.orderId(),
                event.eventId()
        );
    }
}
```

Spring Modulith's `@ApplicationModuleListener` combines **post-commit transactional listener** semantics, **async** execution, and a **new transaction** for the listener (following `REQUIRES_NEW` semantics). It is typically the right choice for cross-module reactions that tolerate delayed completion.

The application must configure and verify the executor for async processing, Billing's idempotency, and a publication store if recovery is required. **A single annotation does not automatically guarantee exactly-once delivery.**

## 9. Module boundaries still matter in synchronous calls

Calling synchronously does not mean sacrificing modular architecture. The proper boundary is that the caller references only **published APIs**:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   └── internal
│       └── OrderService.java
├── inventory
│   ├── InventoryReservation.java    # Inventory public API
│   ├── ReservationResult.java       # Public DTO
│   └── internal
│       ├── StockRepository.java
│       └── InventoryReservationService.java
└── billing
    └── internal
        └── OrderConfirmedHandler.java
```

In a closed module under the default strategy, public types in the **base package** form the public API, while subpackages are internal unless exposed via `@NamedInterface`.

If Orders needs to call the Inventory API:

```java
// orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

This rule lets Orders reference Inventory's default API. It **does not** permit importing `inventory.internal.StockRepository`.

If using an `orders.events` event contract for Billing:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

```java
// billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.billing;
```

Use `ApplicationModules.verify()` to enforce declared dependencies:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Module verification catches invalid imports into internal packages and certain dependency cycles; it **does not prove** transaction boundaries or the safety of calling external systems.

## 10. Latency: is synchronous "faster" than asynchronous?

Synchronous does not mean fast; asynchronous does not mean shorter total processing time.

For an order confirmation request:

```text
Synchronous:
  request -> validate -> update -> call Billing -> send email -> response
  Response time incurs the sum of all awaited steps.

Post-commit/async:
  request -> validate -> update -> commit -> response
                                  ├-> Billing
                                  ├-> Email
                                  └-> Analytics
  Response can return sooner; end-to-end completion may occur later.
```

What to measure in both approaches:

| Metric | Why does it matter? |
|---|---|
| `p50/p95/p99 request latency` | User wait time and tail latency |
| Transaction duration | Lock/connection hold times and contention risk |
| Concurrent requests | Thread consumption and load capacity |
| Queue depth / executor rejection | Async processing bottlenecks |
| Event-to-completion latency | Actual degree of eventual consistency |
| Failure/retry rate | Health of post-commit processing |
| Publication backlog and oldest record age | Risk of accumulating unprocessed work |

A synchronous call to an external service that times out can hang a request far longer than intended. Design proper timeouts, circuit breakers, rate limiting, and fallbacks when crossing process boundaries. **Never** silently turn a mandatory check into "ignore on timeout" unless the business explicitly approves a fail-open policy.

### 10.1. Blocking and thread pools

In a traditional request-per-thread model, synchronous calls occupy threads while waiting on I/O. If many requests wait simultaneously, pool exhaustion reduces throughput. Async reduces request-thread occupancy, yet **does not make the work vanish**: tasks still need CPU, threads/connections, and queues elsewhere.

An async system with an unbounded queue can return HTTP responses quickly while backlogs grow past business tolerances. Therefore **compare via end-to-end SLOs**, not just controller response times.

## 11. Reliability: choosing synchronous does not remove error-handling needs

With synchronous calls inside a single DB transaction, failures can roll back all local changes. That helps **atomic invariants**, yet does not solve:

- Side effects already sent to external brokers, email providers, or payment gateways.
- Errors occurring **after the source transaction commits**.
- Client retries when it is uncertain whether the previous request succeeded.
- Two concurrent requests attempting the same action.

For post-commit fan-out, Spring Modulith provides the **Event Publication Registry** to track publications for supported transactional listeners when a persistence store is configured.

```mermaid
flowchart TD
    O["Orders: update and publish"] --> R["Record publication in source transaction"]
    R --> C{"Source commit?"}
    C -->|Rollback| X["Roll back data and publication"]
    C -->|Success| H["Post-commit handler runs"]
    H --> Y{"Succeeded?"}
    Y -->|Yes| D["Publication completed"]
    Y -->|No| U["Incomplete publication"]
    U --> Q["Recovery / resubmit per policy"]
    Q --> H
```

**Prerequisites:** A properly configured persistent publication store, compatible transactional listeners, and a resubmission/recovery mechanism operated and tested for your Spring Modulith version. A plain synchronous `@EventListener` **is not tracked as a transactional publication by default**. Merely calling `publishEvent` does not create a durable queue.

### 11.1. What guarantees apply on reprocessing?

If Billing commits an invoice and the process stops before the publication is marked completed, a retry may invoke Billing again. Whether synchronous or async, **idempotency** is always required whenever an action can be requested more than once:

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
        invoices.save(Invoice.forOrder(orderId, eventId));
    }
}
```

In this **one invoice per order** example, the database needs a **unique constraint on `invoice.order_id`**; `existsByOrderId` alone is not concurrency-safe. Handle unique violations properly and avoid retrying unrecoverable data errors forever.

`eventId` identifies one event instance, while `orderId` is the business invariant key in this example. If an external provider supports an idempotency key, use it per the provider's contract. **Never promise end-to-end exactly-once delivery** based solely on the registry or annotations.

## 12. A pragmatic decision matrix

Choose from **observable user requirements**, not from the buzzword "event-driven."

| Question | If the answer is "yes" | Usually suitable approach |
|---|---|---|
| Does the caller need a return value immediately? | Yes | Synchronous API with explicit return/exception |
| Is this a mandatory condition for the current operation to succeed? | Yes | Synchronous check before commit |
| Are updates in one datasource/transaction and required to be atomic? | Yes | Execute synchronously in the appropriate transaction |
| Is the task slow or dependent on an unstable external API? | Yes | Consider post-commit/async if business rules permit |
| Must the side effect happen only if the source committed? | Yes | `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener` |
| Does a consumer need its own transaction? | Yes | `@ApplicationModuleListener` or suitable transactional listener |
| Must work recover across process crashes? | Yes | Persistent publication/outbox + recovery |
| Can handlers finish at different times? | Yes | Post-commit fan-out with intermediate states |
| Does one handler need another handler's output? | Yes | Result event like `InvoiceIssued` or orchestration |
| External dependency needs atomicity with DB? | Yes | Not guaranteed by local `@Transactional`; redesign workflow |

### 12.1. Classifying examples by requirement

**A. Authorization check:** synchronous; the request must not proceed without authentication and authorization.

**B. Stock reservation before confirmation:** if it is a mandatory invariant and Inventory is local in the same transaction, a synchronous API call works. If Inventory is an independent system, design timeouts, reservation states, and corresponding workflows.

**C. Confirmation email after order confirmation:** post-commit/async; never let a sent email become proof that the order committed. If email delivery is important, include retries and idempotency.

**D. Analytics updates:** usually post-commit; accept eventual consistency and ensure projections can be rebuilt.

**E. Showing the invoice number immediately in the response:** if the business contract guarantees an issued invoice number, complete that step before responding or change the response to a pending state; never assume a post-commit handler has already finished.

## 13. Observe to verify whether your choice works

After choosing synchronous or async, measure **actual runtime behavior**.

### 13.1. For synchronous paths

Track:

- Per-step API processing time and total latency.
- Transaction duration, lock waits, and active connections.
- Errors caused by validation/invariants, timeouts, and downstream service failures.
- Client retry counts and duplicate-request scenarios.
- Direct inter-module coupling and public API churn.

### 13.2. For post-commit/async paths

Track:

- `eventType`, `eventId`, `orderId`, `correlationId` in structured logs.
- Listener/consumer and outcomes `SUCCEEDED/FAILED/RETRYING`.
- Incomplete publication counts, oldest age, and failure causes.
- Event-to-handler-completion latency.
- Executor queue depth, task rejections, retries/backoff, and actual delay.

Example log:

```json
{
  "eventType": "OrderConfirmed",
  "eventId": "90d6c18d-f6c7-4fbc-adcc-3d343cc5d1f4",
  "orderId": "e79a653b-755e-41a7-802d-91c409f8c6b2",
  "listener": "BillingOrderConfirmedHandler",
  "outcome": "RETRYING",
  "errorCategory": "DB_TIMEOUT"
}
```

This is an **illustrative log schema** designed by the application. Never put high-cardinality fields like `eventId`, `orderId`, or `correlationId` into metric labels; keep them in logs/traces. Metric labels should stay bounded, such as `eventType`, `listener`, and `outcome`.

With async, MDC/trace context may not follow threads or may no longer exist during a post-restart resubmission. If durable correlation is needed, pass stable IDs in the event contract or persist appropriate metadata.

## 14. Testing synchronous choices with concrete scenarios

Do not only assert that a method was called; verify **state and commit conditions**.

### 14.1. Testing mandatory synchronous conditions

For the Orders-requiring-Inventory example:

1. Inventory returns `reserved = true`: order is confirmed and transaction commits.
2. Inventory returns `reserved = false`: Orders raises a business error; order is not confirmed.
3. Inventory throws an unchecked exception in the same transaction: verify local data rolls back.
4. Two concurrent requests confirm the same order: no duplicate reservations or invalid state transitions occur.
5. Inventory API placed in an internal package: Spring Modulith boundary test must report a violation.

### 14.2. Testing synchronous `@EventListener`

```java
@Component
class SynchronousObserver {

    private final List<UUID> observed = new CopyOnWriteArrayList<>();

    @EventListener
    public void on(OrderConfirmed event) {
        observed.add(event.orderId());
    }

    boolean hasObserved(UUID orderId) {
        return observed.contains(orderId);
    }
}
```

In a test using the default multicaster configuration, publish the event and check `hasObserved(orderId)` right after `publishEvent(...)` to prove the handler ran synchronously. `CopyOnWriteArrayList` is only **in-memory state for test illustration**; it is neither production event persistence nor system-wide thread safety.

To test rollback: create a synchronous listener that throws `RuntimeException`, invoke the `@Transactional` service through the **Spring proxy**, and verify source data did not commit. Do not instantiate with `new` or self-invoke the transactional method, which bypasses AOP.

### 14.3. Testing post-commit events and eventual consistency

```java
@ApplicationModuleTest
class OrderPublishingTests {

    @Autowired
    OrderService orders;

    @Test
    void publishesConfirmedEvent(PublishedEvents publishedEvents) {
        UUID orderId = createConfirmableOrder();

        orders.confirm(orderId);

        assertThat(publishedEvents.ofType(OrderConfirmed.class)
                .matching(OrderConfirmed::orderId, orderId))
                .hasSize(1);
    }

    private UUID createConfirmableOrder() {
        // Implement a fixture matching the project's domain.
        throw new UnsupportedOperationException("Implement fixture");
    }
}
```

This is an **illustrative skeleton** needing imports, fixtures, and module-test configuration. It proves the event was published; it **does not** automatically prove Billing processed it after commit.

With `@TransactionalEventListener` or `@ApplicationModuleListener`, verify that:

- The source transaction **genuinely commits**; default-rollback test transactions do not trigger `AFTER_COMMIT` listeners.
- Spring Modulith's `Scenario` or a conditional waiter with timeout verifies async outcomes.
- Source rollback produces no post-commit side effects.
- Simulated consumer failures leave incomplete publications and recover on resubmission with a real persistent store.
- Replaying an event with the same ID checks idempotency.

### 14.4. Testing architectural boundaries

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTests {

    @Test
    void verifyModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test catches invalid code dependencies and dependency cycles; it does not prove "synchronous is right" from a business standpoint. Business logic, transactions, concurrency, and performance still require separate tests.

## 15. Misconceptions to avoid

| Misconception | Consequence | Correct understanding |
|---|---|---|
| "Event-driven means it must be async" | Pushes mandatory preconditions out of the request | Synchronous APIs or synchronous events can be used when appropriate |
| "Synchronous means data is committed when the listener runs" | Listener sees uncommitted state | Default `@EventListener` runs at publish time, before source commit |
| "`@TransactionalEventListener` is async" | Surprise when the caller still waits for the callback | After commit is a transaction phase, not async |
| "`@Async` means after commit" | Side effects happen before the source commits | Select the transaction phase separately |
| "`@Order` guarantees Billing finishes before Notifications" | Workflow breaks under async/retries | Use `InvoiceIssued` or explicit orchestration |
| "Calling another module synchronously breaks Modulith architecture" | Creates unnecessary events | Synchronous public APIs remain valid with clear contracts |
| "Calling an external API synchronously under `@Transactional` is atomic" | External side effects do not roll back | Use workflows/compensation across independent systems |
| "`publishEvent` persists durably on its own" | Lost reactions on crash | Use a registry/outbox and persistent store when needed |
| "The registry means exactly-once" | Duplicate side effects on retry | Enforce idempotency and unique constraints |
| "HTTP 200 means all handlers finished" | UI displays misleading state | Responses must distinguish source commit from post-processing |
| "Async always makes the system faster" | Queues/backlogs grow silently | Measure end-to-end latency and bound resources |
| "Seeing an event published in tests means it committed" | Misjudges post-commit callbacks | Test actual transactions and side effects |

## 16. Hands-on exercise: choosing synchronous based on business contracts

**Scenario:** A Spring Boot/Spring Modulith application has Orders, Inventory, Billing, Notifications, and Analytics. A user confirms an order; stock must be validly reserved before confirmation; invoicing and notifications can complete afterward.

### 16.1. Implementation tasks

1. Define the response clearly: if the Order is confirmed and Inventory reserves stock successfully, return `CONFIRMED`; invoice status may start as `PENDING`.
2. Create the public API `InventoryReservation.reserveForOrder(orderId)` with DTO `ReservationResult`.
3. Have `OrderService.confirm(...)` call Inventory **synchronously** before confirming; handle rollback/concurrency for the shared-datasource case.
4. If Inventory is actually an external system, redesign the flow with timeouts, reservation states, idempotency, and compensation; **never** assume an atomic transaction.
5. Have Orders publish `OrderConfirmed` after a valid state transition inside its transaction.
6. Write a local `@EventListener` to observe and test the synchronous behavior of default dispatch.
7. Have Billing use `@ApplicationModuleListener` to create invoices in a new post-commit transaction with an appropriate unique constraint.
8. Have Notifications run after commit; avoid sending emails while Orders can still roll back.
9. If reactions must not be lost across crashes, configure the Event Publication Registry with a persistent store and recovery/resubmission.
10. Write integration tests for Inventory rejection, transaction rollback, Billing failure, duplicate retries, concurrency, and latency.
11. Run `ApplicationModules.verify()` to confirm Orders calls only Inventory's public API and Billing sees only Orders' event API.
12. Add logs/metrics for request latency, transaction duration, publication backlog, event-to-completion latency, and per-consumer errors.

### 16.2. Acceptance criteria

| Criterion | How to prove |
|---|---|
| When Inventory rejects, Order is not confirmed | Integration test with real transaction |
| Synchronous Inventory call returns clear outcome | Public API/exception test |
| No imports of another module's internal repositories | `ApplicationModules.verify()` |
| Orders publishes event only on valid transition | `PublishedEvents` and business test |
| Sync listener finishes before `publishEvent` returns | Test with default multicaster |
| Orders rollback does not trigger post-commit Billing | Rollback integration test |
| Billing failure does not roll back committed Orders | Failure-isolation test |
| Retries do not create duplicate invoices | Unique constraint + concurrency test |
| Stalled publications recover when configured | Registry/recovery test with persistence |
| Response does not claim incomplete steps are done | API contract test |

### Self-check questions

1. How do "synchronous" and "after commit" differ?
2. Why can `@EventListener` handle `OrderConfirmed` even though the Orders transaction has not committed yet?
3. When is calling a direct API clearer than publishing a synchronous event?
4. Why should a mandatory validation not be hidden inside a listener whose existence the publisher does not know?
5. If Inventory runs in a separate process, can `@Transactional` roll back a remote stock reservation?
6. Does `@TransactionalEventListener(AFTER_COMMIT)` automatically run asynchronously?
7. Does `@Async @EventListener` always run after commit?
8. Why must async queues be monitored alongside HTTP latency?
9. When is the Event Publication Registry needed?
10. What exactly-once challenge can arise in a post-commit reaction even after the source has committed?

## 17. Key Takeaways

**Use synchronous processing** when a mandatory decision or invariant must finish before the current operation can report success, when the caller needs an immediate return value, or when local updates must share one transaction. In Spring Modulith, **calling another module's public API synchronously is valid** when responsibilities, dependencies, and transactions are explicit; events are not compulsory for every interaction.

Default `@EventListener` is **synchronous at publish time**, usually **pre-commit**. `@TransactionalEventListener` targets a transaction phase (default `AFTER_COMMIT`) but **is not async by itself**. `@ApplicationModuleListener` fits post-commit, async, separate-transaction cross-module reactions when eventual consistency is acceptable. When reliability across crashes is required, configure durable publication persistence, recovery/retries, idempotency, and matching tests.

### References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): inter-module listeners, `@ApplicationModuleListener`, and Event Publication Registry.
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module APIs and dependency control.
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario`.
- [Spring Framework — Standard and Custom Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events): `ApplicationEventPublisher`, `@EventListener`, and default dispatch.
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): transaction phases and `@TransactionalEventListener`.
- [Spring Framework — Annotation-driven Async Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async): `@EnableAsync`, `@Async`, and executors.
