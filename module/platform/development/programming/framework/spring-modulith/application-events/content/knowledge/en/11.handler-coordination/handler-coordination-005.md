# One Handler, One Responsibility in Spring Modulith

## 1. Why limit the responsibility of an event handler?

In Spring Modulith, **application modules** can coordinate via application events without directly calling each other's internal services or repositories. For example, the `ordering` module publishes `OrderPaid` once order payment is recorded; `billing` issues an invoice, `loyalty` awards points, and `notification` sends a confirmation. Each action has a different owner, different rules, and different error-handling needs.

An undisciplined approach is writing a single handler that receives `OrderPaid` and executes all three tasks:

```java
// ANTI-EXAMPLE: a single handler taking on multiple independent responsibilities.
@ApplicationModuleListener
void on(OrderPaid event) {
    invoices.createInvoice(event.orderId());
    points.addPoints(event.customerId());
    emails.sendPaidReceipt(event.orderId());
}
```

This short snippet raises many difficult questions:

- If the invoice succeeds and awarding points fails, will a retry create a second invoice?
- If sending the email fails, why must the entire handler rerun the invoice-issuing work?
- Which module does this handler belong to when it simultaneously holds rules for three business capabilities?
- To change how notifications are sent, why must invoice-issuing code be modified and retested?
- How will event observability distinguish which step succeeded and which is still pending?

The **"one handler, one responsibility"** principle (*Single Responsibility Principle* applied to event handling) means **each handler has one clear business reason to change** and is responsible for **one unified business outcome or policy**.

That does not mean a handler may only call one method, touch one table, or contain one line of code. A handler may coordinate several internal operations if they together serve **one invariant or one atomic outcome**. What you must avoid is bundling independent outcomes into a single unit of failure, retry, deployment, and testing unnecessarily.

Within **SPRING_MODULITH_APPLICATION_EVENTS**, separating responsibilities helps preserve module boundaries, apply publishers/listeners post-commit, and properly leverage the Event Publication Registry, retries, and idempotency—while making testing and workflow observability far more reliable.

## 2. Understanding "responsibility" in business terms, not lines of code

For an event handler, start with the question: **"When this event occurs, what outcome is this handler responsible for ensuring?"**

| Handler | Event received | Outcome under handler's responsibility | Should not do |
| --- | --- | --- | --- |
| `PaidOrderInvoiceHandler` | `OrderPaid` | One valid invoice issued for the paid order | Send emails or award points directly |
| `PaidOrderPointsHandler` | `OrderPaid` | Reward points for the order recorded exactly once | Access the invoice table |
| `InvoiceNotificationHandler` | `InvoiceIssued` | An invoice delivery request created and tracked | Issue a new invoice itself |
| `SalesProjectionHandler` | `OrderPaid` | Revenue projection updated per its own rules | Mutate `ordering`'s payment state |

These are **business responsibilities**; updating data, checking duplicates, or writing an audit trail for that single responsibility can still live inside the same handler/service. For example, `PaidOrderInvoiceHandler` can check if an invoice exists, persist the invoice, and store an idempotency marker in **one transaction**. That is still a single responsibility: *issuing exactly one invoice*.

### 2.1. A handler is not where all domain logic lives

An ideal handler is usually thin: it receives the event, triggers one behavior in the receiving module, and delegates invariant enforcement to an **internal domain/application service**.

```java
@ApplicationModuleListener
public void on(OrderPaid event) {
    invoiceIssuer.issueOnce(event);
}
```

Do not replace `invoiceIssuer.issueOnce(...)` with dozens of tax checks, discount calculations, invoice number formatting, and calls to repositories from other modules right inside the listener. Checking invoice issuance conditions belongs to `billing`'s service/aggregate; the listener is simply the **event entry point that initiates the use case**.

### 2.2. "One handler, one responsibility" does not mean "one event, one handler"

The same event can have **multiple independent listeners**, each pursuing a different consequence. Conversely, one handler can also listen to different events if they represent triggers for **the same policy**, provided the method and contract remain clear.

Do not split an atomic operation into three listeners just to keep methods small. For instance, creating an invoice and saving its line items must be consistent and belong in **one transaction** inside `billing`. Splitting them into two independent listeners risks committing the first transaction while the second fails, leaving an invoice missing its lines.

## 3. Example design: three modules reacting according to their own responsibilities

Consider an e-commerce system with four application modules:

1. **`ordering`:** manages orders and payment status; publishes `OrderPaid`.
2. **`billing`:** receives `OrderPaid`, issues an invoice; publishes `InvoiceIssued`.
3. **`loyalty`:** receives `OrderPaid` and records reward points for the order.
4. **`notification`:** receives `InvoiceIssued` and schedules sending the invoice to the customer.

```mermaid
flowchart LR
    O["ordering<br/>OrderPaid"]
    B["billing<br/>Issue invoice"]
    L["loyalty<br/>Award points"]
    I["InvoiceIssued"]
    N["notification<br/>Schedule invoice email"]
    O -->|OrderPaid| B
    O -->|OrderPaid| L
    B -->|publish event| I
    I --> N
```

The diagram shows **runtime data flow**. In source code, `billing` and `loyalty` depend on the public event `ordering.OrderPaid`; `notification` depends on the public event `billing.InvoiceIssued`. `ordering` does not import listeners or repositories from the other modules.

**Why does `notification` listen to `InvoiceIssued` instead of `OrderPaid`?** Because sending an **issued invoice** must wait until the invoice actually exists. If it listened to `OrderPaid` and ran independently of `billing`, the email could be sent before the invoice was created or when invoice issuance failed. Choosing **the right triggering event** is part of the single-responsibility principle.

By contrast, awarding reward points can be completely independent of invoice issuance if business policy requires only that the order be paid. Two handlers listening to `OrderPaid` makes sense when the two outcomes do not have to succeed together.

## 4. Package structure that protects ownership

In Spring Modulith's default structure, direct subpackages under the application base package are recognized as application modules:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderPaid.java                    # Public event contract
│   └── internal
│       ├── PaymentService.java
│       └── OrderRepository.java
├── billing
│   ├── InvoiceIssued.java                # Public event contract
│   └── internal
│       ├── PaidOrderInvoiceHandler.java
│       ├── InvoiceIssuer.java
│       └── InvoiceRepository.java
├── loyalty
│   └── internal
│       ├── PaidOrderPointsHandler.java
│       └── PointsLedger.java
└── notification
    └── internal
        ├── InvoiceNotificationHandler.java
        └── NotificationOutbox.java
```

Event contracts should be exposed through a **valid API of the publishing module** (such as the root module package or a named interface if subpackages are used). Handler and service classes can reside in the `internal` package of the **receiving module**. Never let `billing` import `ordering.internal.OrderRepository`, preventing consumer modules from depending directly on the publisher's persistence details.

## 5. Defining events suited to each responsibility

Example public event `OrderPaid`:

```java
// ordering/OrderPaid.java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID correlationId,
        Instant occurredAt) {

    public OrderPaid {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

`OrderPaid` states that the order **has been successfully paid**, rather than issuing a direct command like "send email." `eventId` identifies a single event occurrence, `orderId` is the business key, and `correlationId` links steps across the same workflow.

The `billing` module owns `InvoiceIssued` because only it can assert that an invoice has been issued:

```java
// billing/InvoiceIssued.java
package com.example.shop.billing;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record InvoiceIssued(
        UUID eventId,
        UUID invoiceId,
        UUID orderId,
        UUID correlationId,
        UUID causationId,
        Instant occurredAt) {

    public InvoiceIssued {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(invoiceId, "invoiceId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(causationId, "causationId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

When `InvoiceIssued` is created as a consequence of `OrderPaid`, it receives a **new event ID**, preserves `correlationId`, and sets `causationId = OrderPaid.eventId`. On retry of the same `OrderPaid`, the listener must not create a new invoice or emit a new `InvoiceIssued` if an invoice already exists under the one-invoice-per-order policy.

**Illustrative limitation:** In real accounting systems, multiple valid documents may be issued for one order (credit notes, replacements, refunds). Keying by `orderId` suffices for an example of **one original invoice per order**, whereas real products need document types, versions, and domain-specific rules rather than imposing this constraint everywhere.

## 6. Publisher emits facts only on successful state transitions

The publisher lives in `ordering`, performs the state change inside a transaction, and then publishes the event:

```java
// ordering/internal/PaymentService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderPaid;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    PaymentService(OrderRepository orders, ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void markPaid(UUID orderId, UUID correlationId) {
        PaymentResult result = orders.markPaidIfEligible(orderId);

        if (result == PaymentResult.ALREADY_PAID) {
            return; // Command retry does not emit another OrderPaid.
        }
        if (result != PaymentResult.CHANGED_TO_PAID) {
            throw new IllegalStateException("Cannot mark order as paid");
        }

        events.publishEvent(new OrderPaid(
                UUID.randomUUID(), orderId, orders.customerIdOf(orderId),
                correlationId, Instant.now()));
    }
}
```

`OrderRepository` and `PaymentResult` are internal types **requiring further implementation**; the code only illustrates business sequencing. Recording actual payment results must rely on verified proof from the payment provider rather than equating an incoming HTTP request with a successful payment.

The crucial rule is that **an event is published only when an actual state transition occurs**. If the publisher already recorded `PAID` earlier and the request is retried, do not emit a second event for the same milestone merely because the method was called again. The repository must guard against write contention via transactions and appropriate data constraints.

## 7. First handler: issue an invoice and only issue an invoice

`billing` receives `OrderPaid` post-commit, runs the invoice-issuing use case in its own transaction, and emits an outcome event when a **new issuance** occurs:

```java
// billing/internal/PaidOrderInvoiceHandler.java
package com.example.shop.billing.internal;

import com.example.shop.billing.InvoiceIssued;
import com.example.shop.ordering.OrderPaid;
import java.util.Optional;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaidOrderInvoiceHandler {

    private final InvoiceIssuer invoices;
    private final ApplicationEventPublisher events;

    PaidOrderInvoiceHandler(InvoiceIssuer invoices,
                            ApplicationEventPublisher events) {
        this.invoices = invoices;
        this.events = events;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        Optional<InvoiceIssued> issued = invoices.issueOnce(event);
        issued.ifPresent(events::publishEvent);
    }
}
```

**Assumed contract of `InvoiceIssuer.issueOnce(event)`:** validates input, creates the original invoice if absent, persists it, and returns `Optional.of(InvoiceIssued)` **only when newly issued**; if a duplicate event arrives, returns `Optional.empty()`. This service must enforce unique constraints and concurrency handling so two listener executions cannot both issue two invoices. Tax calculation, invoice numbering, and line-item tables belong inside `billing`, not inside the handler.

`events.publishEvent(...)` is called inside the listener's transaction upon successful issuance. A downstream `@ApplicationModuleListener` for `InvoiceIssued` runs only **after the invoice-issuing transaction commits**, ensuring invoices are not sent before their data is persisted.

If `issueOnce` fails due to a transient error, let the technical error be handled via the listener/registry failure mechanism. If the order is ineligible by business rules, the service should record an explicit domain result or failure state rather than swallowing errors and pretending the invoice was issued.

### 7.1. Why can a handler still call two methods?

Here the handler calls `invoices.issueOnce(...)` and then `events.publishEvent(...)`. Both actions belong to **a single responsibility: completing and announcing invoice issuance**. Method call count is not the measure of the Single Responsibility Principle.

An alternative design is having a domain service/aggregate register domain events via Spring Data `@DomainEvents`, if suited to the persistence model. Avoid publishing `InvoiceIssued` simultaneously through two uncontrolled mechanisms for the same transition, as consumers could receive two business events.

## 8. Second handler: awarding points independently

The `loyalty` module cares directly about successful payment. It **does not need to wait for an invoice** if the points policy depends only on `OrderPaid`:

```java
// loyalty/internal/PaidOrderPointsHandler.java
package com.example.shop.loyalty.internal;

import com.example.shop.ordering.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaidOrderPointsHandler {

    private final PointsLedger ledger;

    PaidOrderPointsHandler(PointsLedger ledger) {
        this.ledger = ledger;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        ledger.awardForPaidOrderOnce(
                event.orderId(), event.customerId(), event.eventId());
    }
}
```

`PointsLedger` is an internal API to implement. It guarantees **each order receives payment points only once**, for instance by inserting a ledger record with a unique `(orderId, rewardType)` in the same transaction that updates the balance. If points were already awarded, reprocessing adds nothing; if updating fails, the transaction rolls back so retries can safely try again.

When a new policy requires awarding points only after an invoice is issued, **changing the triggering event** from `OrderPaid` to `InvoiceIssued` (or adding an appropriate public business condition) is much cleaner than cramming invoice-lookup logic into the old handler.

## 9. Third handler: scheduling invoice delivery after issuance

The `notification` module listens only to `InvoiceIssued`. It creates a trackable, retryable invoice-delivery request:

```java
// notification/internal/InvoiceNotificationHandler.java
package com.example.shop.notification.internal;

import com.example.shop.billing.InvoiceIssued;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InvoiceNotificationHandler {

    private final NotificationOutbox outbox;

    InvoiceNotificationHandler(NotificationOutbox outbox) {
        this.outbox = outbox;
    }

    @ApplicationModuleListener
    public void on(InvoiceIssued event) {
        outbox.scheduleInvoiceOnce(
                event.invoiceId(), event.orderId(), event.eventId());
    }
}
```

`NotificationOutbox` is an internal component to implement. It persists a delivery request keyed uniquely by `(invoiceId, notificationType)` so redelivering an event does not create two identical requests. A separate email/HTTP worker can read requests from the outbox using its own retry policy and provider-supported idempotency keys.

Why not send the email directly inside the `@ApplicationModuleListener` transaction? You can in small problems, but outbound I/O does not participate in SQL transactions. An email sent successfully followed by a failure marking the database complete could cause the listener to retry and **send a duplicate**. Persisting durable work and dispatching separately decouples local data updates from unrollbackable network effects—though the sending worker itself must still be designed for deduplication.

## 10. Transactions, post-commit timing, and handler independence

In Spring Modulith, `@ApplicationModuleListener` carries semantics combining a **post-commit transactional event listener**, **asynchronous execution**, and a **dedicated transaction**. The publisher must emit the event within an active transaction for transactional listeners to trigger by default.

Example sequence:

```mermaid
sequenceDiagram
    autonumber
    participant O as ordering
    participant B as billing
    participant L as loyalty
    participant N as notification
    O->>O: TX-A writes PAID + publishes OrderPaid
    O->>O: Commit TX-A
    par On OrderPaid
        O-->>B: OrderPaid (post-commit)
        B->>B: TX-B issues invoice
        B->>B: publish InvoiceIssued + commit TX-B
    and On OrderPaid
        O-->>L: OrderPaid (post-commit)
        L->>L: TX-C awards points + commit TX-C
    end
    B-->>N: InvoiceIssued (post TX-B commit)
    N->>N: TX-D schedules invoice email + commit TX-D
```

Key takeaways:

- **TX-A** commits before listeners react. Failures in TX-B or TX-C **do not automatically roll back** the `PAID` status.
- **TX-B and TX-C are independent**. A failure when awarding points does not force the invoice-issuing handler to rerun, and vice versa.
- **TX-D** starts only after the invoice is published within a committed transaction. Execution order relative to other async tasks is not strictly guaranteed.
- If a handler is retried, a new dedicated transaction may open; effects must be **idempotent** in each module.

An anti-example is using a synchronous `@EventListener` without realizing it may run inside the publisher's transaction and pull consumer errors into the synchronous path. Spring Framework's `@TransactionalEventListener` lets you choose a phase; `@ApplicationModuleListener` packages a listener style tailored to post-commit inter-module communication.

**Exception to evaluate:** If a business rule requires atomic confirmation alongside payment, splitting it into a post-commit listener may **fail to meet the requirement**. Use an appropriate synchronous transaction design, or redefine intermediate states and when "success" may be reported.

## 11. Failure independence does not mean ignoring business ordering

Splitting handlers is suitable only when outcomes **do not need simultaneous completion** or when an explicit protocol/workflow governs them. If the invoice must exist before sending an email attaching the invoice, sending the email must not be a parallel `OrderPaid` handler alongside the invoice handler.

Two common coordination patterns:

| Pattern | Implementation | Best suited when | Risk |
| --- | --- | --- | --- |
| **Independent fan-out** | Multiple handlers listen to the same `OrderPaid` | Independent consequences like loyalty, analytics | No default completion order |
| **Conditional event chain** | `OrderPaid → InvoiceIssued → notification` | Next step requires the prior step's outcome | Must monitor intermediate steps and failures |
| **Orchestration** | One module manages workflow state and calls public APIs/receives outcome events | Multiple branches, timeouts, compensation | Orchestrator can bloat if absorbing every module's domain logic |

Designers must distinguish **business dependencies** from **implementation dependencies**. Notification needing an existing invoice is a valid business dependency; notification importing `billing.internal.InvoiceRepository` to load data is an undesirable implementation dependency. Use `billing`'s public query API or include the needed facts in `InvoiceIssued`.

### 11.1. Coordinators must also have bounded responsibilities

In a multi-step flow, a `CheckoutWorkflowCoordinator` may be responsible for **tracking progress, timeouts, and requesting compensation**. Its responsibility is **coordinating workflow state**, not calculating taxes, checking stock, sending mail, or awarding points. Deep domain logic stays in the owning modules.

An orchestrator should exist only when it solves a real problem: mutually dependent steps, branching conditions, retry/compensation decisions, or centralized progress state. A simple flow emitting an event to two independent consumers rarely needs a separate coordinator module.

## 12. The Event Publication Registry tracks each handler

Spring Modulith provides the **Event Publication Registry** to track event publications to transactional event listeners. A single `OrderPaid` can produce **multiple distinct publications** corresponding to its listeners:

```text
OrderPaid(eventId = E-100)
    ├── billing.PaidOrderInvoiceHandler.on   → publication P-1
    └── loyalty.PaidOrderPointsHandler.on    → publication P-2

P-1: processed successfully, completed
P-2: transient error, still incomplete
```

This enables responsibility-accurate observability: **billing finished, loyalty still failed**, rather than seeing a monolithic "handler failed" without knowing what to rerun. When `InvoiceIssued` is published, the `notification` handler gets its own publication for that outcome event.

With persistent storage and proper configuration, the registry helps identify incomplete publications across process crashes. However, automatic resubmission, scheduled retries, attempt limits, and operational APIs **depend on version and configuration**; do not assume `@ApplicationModuleListener` guarantees all of these on its own.

`eventId` is the business ID of the event; the publication ID is the tracking ID of one delivery of an event to a listener. One event can have multiple publications, so do not equate the two IDs.

### 12.1. Retries should not rerun already-succeeded parts

When `billing` succeeds and `loyalty` fails, the system should reprocess only `loyalty`'s incomplete publication per policy, **without forcing the entire payment and invoice-issuing flow to run from scratch**.

That is the practical payoff of giving each handler one responsibility and one unit of observability. Conversely, **any listener can still be invoked again** due to errors or completion-marking failures, so handlers themselves must never assume "the registry will never redeliver."

## 13. Per-responsibility idempotency

Each handler needs a deduplication key reflecting the outcome it owns:

| Responsibility | Suggested business key | On replay |
| --- | --- | --- |
| Issue original invoice | `(orderId, invoiceKind)` | Do not create a second original invoice |
| Award points for a paid order | `(orderId, rewardType)` | Do not add duplicate points |
| Schedule sending an invoice | `(invoiceId, notificationType)` | Do not create duplicate delivery requests |
| Apply the exact same event at a consumer | `(consumerName, eventId)` | Recognize the event was already processed |

Example schema illustration for `billing` using PostgreSQL:

```sql
CREATE TABLE invoice (
    invoice_id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    invoice_kind VARCHAR(32) NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    UNIQUE (order_id, invoice_kind)
);
```

The `loyalty` module might have a ledger table:

```sql
CREATE TABLE loyalty_award (
    order_id UUID NOT NULL,
    reward_type VARCHAR(32) NOT NULL,
    customer_id UUID NOT NULL,
    points INTEGER NOT NULL,
    PRIMARY KEY (order_id, reward_type)
);
```

These constraints illustrate a policy of **one** record of each kind per order. For workflows allowing multiple issuances/adjustments or multiple reward campaigns, design keys for the actual domain rather than copying mechanically.

### 13.1. Do not separate duplicate-tracking markers from the protected effect

If persisting `consumed_event(consumerName, eventId)` to prevent duplicates, recording that marker and mutating local data should happen in **the same transaction** whenever possible. If you mark it processed first and then the invoice-writing transaction fails, retries may skip it even though no invoice was created.

For external email/HTTP calls, local transactions do not enclose sent side effects. Therefore, `notification` can write work to an outbox inside the listener's transaction and use a separate delivery worker; that worker needs external idempotency policies and reconciliation.

**One handler, one responsibility** makes it straightforward to identify the exact **deduplication key, transaction, and completion status** for each task.

## 14. Exception handling, retries, and listener limits

A well-designed handler distinguishes **technical errors** from **valid business outcomes**:

- **Transient technical errors:** database timeouts, HTTP 503. Let exceptions propagate so the publication stays incomplete and retries per policy.
- **Business outcomes:** ineligible for points, invoice cannot be issued because the order is invalid. Record an explicit state/result rather than retrying endlessly like a network blip.
- **Malformed contract data:** missing event ID, incompatible schema. Log, alert, and fix the root cause; never default to success.
- **Uncertain external effects:** email provider times out after sending. Use idempotency keys/reconciliation instead of blind resends.

Anti-example:

```java
@ApplicationModuleListener
public void on(OrderPaid event) {
    try {
        invoices.issueOnce(event);
    } catch (Exception ex) {
        log.warn("Cannot issue invoice", ex);
        // Dangerous: the listener completes normally even though the main task failed.
    }
}
```

Without a separate durable failure-queue mechanism, **swallowing exceptions** can lead the infrastructure to treat the publication as completed. Unhandled technical errors should be reflected accurately through transactions/the registry and monitoring. Conversely, do not throw exceptions endlessly just because a business rule says "this order is excluded from the rewards program."

### 14.1. Avoid handlers bloated with secondary responsibilities

If a handler has to manage timeouts, multiple compensation branches, permissions across five modules, three unrelated data stores, and several external systems, that is usually a sign that:

1. Multiple independent responsibilities need to be split into separate handlers.
2. A large business use case should move its logic into an application service/aggregate.
3. A genuinely order-dependent workflow needs a coordinator with its own state.
4. A long I/O task needs a queue/outbox rather than holding a transaction open.

The goal is **boundaries aligned with the business**, not fragmenting code until every method becomes a listener and nobody can see the overall flow.

## 15. Testing by responsibility, not just event counts

Spring Modulith provides `@ApplicationModuleTest` for module testing; event-testing helpers such as `Scenario` or `PublishedEvents` help await and assert event publication conditions depending on library version. Combine service unit tests, listener integration tests, and architecture tests.

| Test level | Scenario | What to prove |
| --- | --- | --- |
| `ordering` | Unpaid order transitions to `PAID` | Emits one `OrderPaid` with expected payload |
| `billing` | Receives valid `OrderPaid` | Issues exactly one original invoice and `InvoiceIssued` |
| `billing` retry | Receives the same event again | Creates no new invoice or `InvoiceIssued` |
| `loyalty` | Receives `OrderPaid` | Records one valid points entry |
| `notification` | Receives `InvoiceIssued` | Records one invoice delivery request |
| Sequencing | `OrderPaid` has not issued invoice yet | Does not send "invoice issued" before `InvoiceIssued` |
| Publisher rollback | Payment TX fails | Post-commit listeners do not execute |
| Isolated failure | `loyalty` fails, `billing` succeeds | Independent publications; invoice/order not rolled back |
| Replay | Resubmit failed handler's publication | Final outcomes have no duplicates |
| Architecture | Handler imports `ordering.internal` | Caught by boundary verification tests |

### 15.1. Architecture and module-scope tests

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void verifyModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.verify()` catches dependency cycles and illegal access into module internals. Thanks to public events, handlers remain in their own modules without pulling publisher repositories via Java imports.

### 15.2. Listener test skeleton

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class BillingModuleTests {

    @Test
    void issuesInvoiceOnceOnOrderPaid() {
        // Arrange: create data and prepare OrderPaid event.
        // Act: submit event into the appropriate module test scope.
        // Assert: exactly one invoice and one InvoiceIssued when newly created.
        // Replay: keep existing invoice; do not emit a second outcome event.
    }
}
```

This is an **illustrative skeleton**, not runnable as-is because fixtures and assertions are omitted; rely on the testing helpers of your Spring Modulith version. For asynchronous listeners, wait for events/conditions with a timeout rather than fixed `Thread.sleep()` synchronization.

**Important note:** Tests annotated with `@Transactional` roll back by default, which can prevent `AFTER_COMMIT` listeners from ever running. To test post-commit behavior, let the publisher transaction genuinely commit or use transaction test utilities to control commits explicitly. Do not alter production listeners just to work around this test difference.

### 15.3. Testing isolated per-handler failures

Simulate `PointsLedger` failing once while `InvoiceIssuer` succeeds. When the publisher commits:

1. `billing` issues the invoice and its publication can complete.
2. `loyalty` fails; its publication remains incomplete when an appropriate registry is configured.
3. Retry `loyalty` alone and verify points are awarded only once.
4. Do not force `billing` to create a new invoice or `ordering` to re-record payment.

Tests like this demonstrate **the purpose of splitting responsibilities**, rather than merely counting how many listeners were declared.

## 16. Observing progress through each handler's outcome

In an asynchronous application, an HTTP success response only means the publisher step completed; **it does not prove every handler has finished**. Dashboards or logs should distinguish:

| Component | Information to observe | Question answered |
| --- | --- | --- |
| `ordering` | `OrderPaid` event ID, order ID, commit timestamp | Was the order paid and when was the event emitted? |
| `billing` | Newly created/deduplicated invoices, issuance errors | Are any orders `PAID` without an invoice? |
| `loyalty` | Saved reward entries, retry count | Were points awarded? |
| `notification` | Pending, failed, and sent delivery requests | Was the invoice queued for delivery? |
| Registry | Incomplete publications per listener, age/latest error | Which handler needs retrying? |
| Tracing | `eventId`, `correlationId`, `causationId` | Which workflow do related steps belong to? |

Structured log example:

```json
{
  "module": "billing",
  "handler": "PaidOrderInvoiceHandler",
  "eventType": "OrderPaid",
  "eventId": "43e5ffed-42c8-4249-8a9e-394eed9907bb",
  "orderId": "4b7bd7d0-6d17-4702-9cc7-a9c8032311dc",
  "correlationId": "da73fa98-9c62-4e05-9e23-d143a8389eb1",
  "result": "INVOICE_ISSUED"
}
```

Logs do not replace the Event Publication Registry and business databases. Tracing/metrics via Micrometer, Spring Boot Actuator, or other tools must be configured accordingly; do not assume Spring Modulith builds every dashboard out of the box. Avoid logging payloads with sensitive payment data or unnecessary personal information.

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| One listener issues invoice, awards points, and sends email | Retrying one failure repeats already-succeeded operations | Split by responsibility/module and failure policy |
| Turning every database statement into its own listener | Breaks atomic transactions for a single invariant | Keep steps for the same outcome in one service/transaction |
| Using `OrderPaid` to email an invoice before it is issued | Race between billing and notification | Listen to `InvoiceIssued` |
| Handler accesses `ordering.internal.OrderRepository` | Coupling and boundary violation | Use public events/APIs |
| Assuming multiple independent listeners have a default order | Dependent steps may execute too early | Event chain or coordinator |
| Swallowing exceptions so listeners always succeed | Registry fails to reflect uncompleted business work | Surface technical errors properly and persist work durably |
| Retrying without business uniqueness | Duplicate invoices, points, or emails | Enforce idempotency in the owning module |
| Treating the registry as exactly-once for email | Duplicate external effects on crash | Outbox/provider idempotency/reconciliation |
| Reusing the publisher's transaction in post-commit listeners | Same transaction is no longer open for rollback | Design separate transactions and intermediate states |
| Testing only an end-to-end happy path | Cannot tell which handler fails under partial errors | Test per responsibility and per publication |
| Adding a coordinator to replace all handlers | Turns into a "god module" knowing every detail | Coordinator manages workflow only; logic stays in owners |

## 18. Practice exercise

**Context:** A store has `ordering`, `billing`, `loyalty`, and `notification` modules. An order confirmed as paid emits `OrderPaid`. The invoice must exist before sending the email with attachment; reward points can be awarded in parallel.

**Requirements:**

1. Draw the event flow diagram and identify the owners of `OrderPaid`, `InvoiceIssued`, and each handler.
2. Define `OrderPaid(eventId, orderId, customerId, correlationId, occurredAt)` in `ordering`'s API and `InvoiceIssued` in `billing`'s API.
3. Implement publisher `markPaid()` in a transaction that emits the event only upon a successful transition to the new state.
4. Implement `PaidOrderInvoiceHandler` listening to `OrderPaid` with `@ApplicationModuleListener`, calling `InvoiceIssuer.issueOnce` and publishing `InvoiceIssued` when an invoice is created.
5. Implement `PaidOrderPointsHandler` independently, using a unique key by order and reward type.
6. Implement `InvoiceNotificationHandler` listening only to `InvoiceIssued` and recording a delivery request in an outbox.
7. Simulate invoice issuance succeeding while email delivery fails; verify the order stays `PAID` and the notification task can retry.
8. Simulate points awarding failing while invoice issuance succeeds; resubmit only loyalty's publication without re-issuing an invoice.
9. Test duplicate event deliveries and two concurrent executions; unique constraints must protect business outcomes.
10. Write `ApplicationModules.of(ShopApplication.class).verify()` and observe incomplete publications per listener.

**Self-assessment questions:**

- Why does putting three separate helper methods inside one "mega handler" still fail to solve failure boundaries and retries?
- If issuing an invoice and saving invoice line items must commit together, should they be split into two listeners?
- Why should `notification` listen to `InvoiceIssued` instead of `OrderPaid` when the email must attach the invoice?
- When `OrderPaid` has two listeners and only one fails, what must the registry track?
- If the email worker sends successfully but updating status in the database fails, what effect must be protected on retry?

**Completion criteria:** Able to define one clear business outcome per handler, distinguish handlers from domain services and coordinators, apply fan-out/chaining coordination appropriately, manage per-module transactions and idempotency, test failures independently, and observe progress through the registry.

## 19. Remember

**One handler, one responsibility** means each Spring Modulith event handler is responsible for triggering and completing **one cohesive business action**, without bundling independent side effects into a single block that is hard to retry and monitor. Multiple handlers may listen to the same domain event when their outcomes are independent; when a later step requires an earlier step's result, publish an appropriate milestone event or use a narrowly scoped coordinator. With `@ApplicationModuleListener`, post-commit handlers typically execute asynchronously in their own transactions, requiring public contracts, explicit error handling, business-effect idempotency, a durable Event Publication Registry where appropriate, per-failure-state testing, and per-handler observability. This reduces coupling and protects business boundaries without sacrificing reliability across the event flow.
