# When to Use Asynchronous Processing in Spring Modulith?

## 1. Short answer: choose asynchronous based on business boundaries

In a **Spring Modulith** application, modules such as `ordering`, `inventory`, `billing`, and `notification` often need to coordinate to fulfill a request. There are two very different categories of needs:

- **Synchronous:** the caller must receive the result of another step **before it can make a decision or respond truthfully to the user**.
- **Asynchronous:** the caller can finish its own responsibility, while the next step is processed **later**, possibly in a separate transaction, with intermediate states and recovery mechanisms on failure.

**Use asynchronous processing when executing the follow-up step is not a prerequisite for committing the previous step's result**, and the business tolerates latency, an incomplete intermediate state, and reprocessing. For example, once a payment is recorded as successful, scheduling a receipt email, updating a dashboard, or crediting points can happen after commit if business policy allows.

**Do not choose asynchronous merely because it sounds faster.** If the customer may only be told "order confirmed" once stock is reserved, running stock reservation after commit requires a `PENDING_STOCK` state, follow-up notifications, and explicit workflow design. If the system cannot allow that intermediate state, a synchronous call through a module's **public API** may be more appropriate.

This lesson sits within **SPRING_MODULITH_APPLICATION_EVENTS**: organizing inter-module communication with Spring application events to reduce coupling and protect business boundaries; practicing publishers, post-commit listeners, the Event Publication Registry, retries, testing, and observability for reliable event delivery. Deciding between synchronous and asynchronous is a **business and consistency** decision; annotations are merely implementation tools.

## 2. Distinguishing three easily confused concepts

### 2.1. Synchronous calls

`ordering` calls a public API of `inventory` and awaits the outcome:

```java
// Public API owned by the inventory module.
public interface InventoryAvailability {
    boolean canReserve(UUID productId, int quantity);
}

// Inside ordering, call and act on the result immediately.
if (!inventoryAvailability.canReserve(productId, quantity)) {
    throw new InsufficientStockException(productId);
}
```

A synchronous call establishes an intentional dependency from the calling module to the target module's **public contract**. This is not an architectural mistake when that dependency is genuinely needed. However, `canReserve()` only checks stock at a single point in time; **it does not guarantee stock is reserved**. If the business needs guaranteed stock reservation, use an atomic update operation or an explicit stateful reservation workflow.

### 2.2. Events do not automatically mean asynchronous

`ApplicationEventPublisher.publishEvent(...)` publishes an event within Spring's `ApplicationContext`:

```java
events.publishEvent(new OrderSubmitted(orderId));
```

If a consumer uses `@EventListener` with the default multicaster, the listener **usually runs synchronously** right on the event-publishing call stack. A listener failure can impact the publisher call. Therefore, you cannot deduce from the presence of `publishEvent()` that execution has been decoupled from the synchronous path.

### 2.3. Post-commit, asynchronous, and separate-transaction listeners

Spring Modulith provides `@ApplicationModuleListener` to represent the idiomatic inter-module communication pattern:

```java
@ApplicationModuleListener
public void on(OrderPaid event) {
    receiptRequests.scheduleOnce(event.orderId(), event.eventId());
}
```

This annotation combines the semantics of a **post-commit transactional event listener**, **asynchronous execution**, and a **new transaction for the listener**. Conceptually it can be compared to:

```java
@Async
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void on(OrderPaid event) {
    // ...
}
```

This is a **semantic explanation**, not an instruction to add all three annotations alongside `@ApplicationModuleListener`. Executors, transaction managers, the registry, and retries still need to be configured and verified for your project's Spring Boot/Spring Modulith version.

| Concept | Question it answers | What it does not guarantee by itself |
| --- | --- | --- |
| Event | What business fact is the publishing module announcing? | Does not make listeners asynchronous |
| Async | Must the caller wait for the work to finish? | Does not guarantee durable storage or exactly-once delivery |
| After commit | Has the publisher's data committed before the listener runs? | Does not merge two transactions into one |
| Separate transaction | If the consumer fails, do its local changes roll back? | Cannot roll back an already-committed publisher |
| Event Publication Registry | Which publications have not yet been marked complete? | Does not replace business idempotency |

## 3. Five conditions that favor asynchronous processing

Before choosing `@ApplicationModuleListener`, evaluate five questions:

1. **The follow-up step's result is not required for the immediate response.** The user only needs to know the order was accepted; confirmation emails or dashboards can update later.
2. **There is a clear business commit point.** The publisher announces a fact such as `OrderPaid` after persisting valid state in a transaction. Listeners can trust that fact is committed.
3. **Intermediate states can be represented.** If awaiting stock allocation or invoicing, the system has `PENDING_*` states and API/UX messaging showing "processing."
4. **The follow-up step can be retried without creating duplicate effects.** Idempotency keys, concurrency controls, and reconciliation for uncertain outcomes are in place.
5. **Observability and recovery exist.** You can see incomplete publications, failing listeners, stuck orders, and processing deadlines; retry, alerting, and intervention policies exist.

When these five conditions hold, asynchronous processing typically **reduces main-path latency**, **contains failures in secondary modules**, and **decouples publishers from direct consumer knowledge**.

Conversely, if conditions 3–5 are missing, switching to async may simply turn an immediate request error into a silent failure minutes later.

## 4. When should you stay synchronous?

Synchronous processing makes sense when an outcome is a **non-deferrable precondition** of the current action:

| Situation | Why synchronous or a different design is needed? | Approach |
| --- | --- | --- |
| Must verify permissions before accepting the operation | Cannot commit first and later discover the caller lacked authority | Synchronous permission check at the request/use-case boundary |
| Must enforce a credit limit before approving a transaction | Returning "approved" too early violates invariants | Synchronous public API with appropriate atomic update mechanics |
| Must reserve stock **before** declaring the order confirmed | Late stock reservation can fail | Keep synchronous, or return `PENDING_STOCK` for an async workflow |
| Second step must roll back together with the first change | Two post-commit transactions share no atomicity | Same transaction when resources permit; otherwise workflow/compensation |
| User must receive a computed value immediately | Cannot return a valid response without the result | Synchronous API/query call |
| Receiving module cannot retry safely and has no reconciliation | Duplicate delivery after failure could lose money or data | Design idempotency/recovery before moving to async |

**Transaction note:** Calling two modules synchronously inside one JVM does not automatically guarantee they share a transaction. That depends on the transaction manager, propagation, and data resources. With external services like payment gateways, an internal SQL transaction **cannot** guarantee rolling back an action already executed in the external system.

**Inventory invariant example:** if the rule is "only sell while sufficient stock remains," use a reservation or stock decrement protected by locks, versions, or atomic constraints. A read-only `isAvailable()` check does not enforce concurrency invariants, even when synchronous.

## 5. Quick decision matrix

| Criterion | Favors synchronous | Favors asynchronous |
| --- | --- | --- |
| Caller needs consumer's result immediately | Yes | No |
| Task is a precondition for the main transaction to count as successful | Yes | No |
| Tolerates a few seconds/minutes of delay | No | Yes, with an SLA |
| Has transparent pending states | No | Has `PENDING_*` and a timeout policy |
| Consumer mainly performs external I/O or secondary work | Risks blocking requests | Often suitable with queues/recovery |
| Needs independent retries and error handling | Hard to isolate errors | Fits publication registry and idempotency |
| Cannot create effective idempotency keys | Risky under reprocessing | Needs design work first |
| Sudden traffic spikes | Request threads bottleneck easily | Can be absorbed by **bounded** executors/queues |
| Wants clean module boundaries | Public API suffices when justified | Events keep publisher unaware of consumer count |

A **hybrid workflow** is usually better than forcing one style everywhere: validate and enforce mandatory invariants synchronously; publish domain events at committed milestones; then use async listeners for outcomes that can finish later.

## 6. Scenario A: sending a receipt after payment — prefer asynchronous

Suppose the modules are:

- `ordering`: marks the order `PAID` and publishes `OrderPaid`.
- `notification`: creates a receipt-sending request, which a worker later emails.
- `analytics`: updates revenue reports and summary views.

The customer only needs to know payment was confirmed per system rules. Sending the email and updating reports are **not preconditions for the payment to be valid**, so they can run after commit.

```mermaid
sequenceDiagram
    autonumber
    actor U as Customer
    participant O as ordering
    participant DB as Database
    participant N as notification
    participant A as analytics
    U->>O: Confirm valid payment
    O->>DB: Transition state to PAID (TX-A)
    O->>O: publish(OrderPaid)
    O->>DB: Commit TX-A
    O-->>U: Return payment result
    par Post-commit work
        O-->>N: OrderPaid
        N->>DB: Schedule receipt send (TX-B)
    and Report update
        O-->>A: OrderPaid
        A->>DB: Update projection (TX-C)
    end
```

The diagram depicts logical relationships. In practice, because of asynchronous execution, listeners may start **before or after the HTTP response reaches the client**; the requirement is that post-commit listeners start after the publisher's transaction commits, not after the HTTP response is sent.

TX-A, TX-B, and TX-C are not one shared transaction. If the email system fails, committed TX-A still retains `PAID` state. Persist the send request for retry rather than reversing payment simply because the email has not gone out yet.

### 6.1. Publishing a minimal event contract

```java
// ordering/OrderPaid.java — public API of the ordering module
package com.example.shop.ordering;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt) {

    public OrderPaid {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(customerId);
        Objects.requireNonNull(occurredAt);
    }
}
```

The payload uses IDs and meaningful data without carrying JPA entities or internal repositories. `eventId` identifies a specific occurrence; `orderId` identifies the business entity. These two IDs serve distinct roles in deduplication and tracing.

### 6.2. Publisher emits only on a successful state transition

```java
// ordering/internal/OrderPaymentService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderPaid;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderPaymentService(OrderRepository orders,
                        ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void recordSuccessfulPayment(UUID orderId) {
        PaymentUpdate result = orders.markPaidIfEligible(orderId);

        if (result == PaymentUpdate.ALREADY_PAID) {
            return; // Retries do not emit a new event.
        }
        if (result != PaymentUpdate.CHANGED_TO_PAID) {
            throw new IllegalStateException("Cannot mark order paid");
        }

        events.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                orderId,
                orders.customerIdOf(orderId),
                Instant.now()));
    }
}
```

`OrderRepository` and `PaymentUpdate` are **illustrative internal types** that must be declared and implemented fully in a runnable project. `markPaidIfEligible()` must protect against concurrency with appropriate transactions/data constraints; it does not represent payment gateway integration. The system should invoke this use case only after verifying valid payment proof.

### 6.3. Async listener persists durable work

```java
// notification/internal/PaidReceiptListener.java
package com.example.shop.notification.internal;

import com.example.shop.ordering.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaidReceiptListener {

    private final ReceiptRequestRepository receipts;

    PaidReceiptListener(ReceiptRequestRepository receipts) {
        this.receipts = receipts;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        receipts.scheduleOnce(event.orderId(), event.eventId());
    }
}
```

`ReceiptRequestRepository.scheduleOnce(...)` is an assumed operation with a **unique business key**: each order gets only one payment receipt request under this example's policy. Recording the request is a local change committed in the listener's transaction; actual email delivery can be handled later by a separate worker. An email-sending failure must not force payment recording to rerun.

## 7. Scenario B: reserving stock before confirmation — evaluate very carefully

Suppose business rules require: **an order counts as confirmed only when stock is firmly reserved**.

**Synchronous approach:** `ordering` calls the public API `inventory.reserve(...)`, awaits the result, and then confirms the order. Evaluate transaction boundaries and inventory invariants, including database/external system failures. This fits if latency is low, reservation runs safely on the synchronous path, and the product needs an immediate final answer.

**Asynchronous approach:** `ordering` creates the order in `PENDING_STOCK` status, publishes `OrderSubmitted`, and returns `orderId` with the pending status. `inventory` reserves stock after commit and publishes `StockReserved` or `StockRejected`. A coordinator module receives the outcome and calls `ordering`'s public API to finalize the order.

```mermaid
stateDiagram-v2
    [*] --> PENDING_STOCK: Submit order
    PENDING_STOCK --> CONFIRMED: StockReserved
    PENDING_STOCK --> REJECTED: StockRejected
    PENDING_STOCK --> EXPIRED: Processing deadline elapsed
    CONFIRMED --> [*]
    REJECTED --> [*]
    EXPIRED --> [*]
```

Having an `EXPIRED` state in the diagram is **a design choice** that must be paired with checking/compensating reserved stock if a listener or result arrives late. Never automatically treat "timed out" as "stock was not reserved": stock might have been reserved while the result message was lost or delayed.

| Question | If synchronous | If asynchronous |
| --- | --- | --- |
| When return `CONFIRMED`? | After stock reservation succeeds | Only after the workflow processes `StockReserved` |
| When return initial response? | Once final result or error is known | Can return `PENDING_STOCK` right away |
| If stock reservation fails? | Caller receives error/result immediately | Order stays pending, retries, or moves to `REJECTED` |
| If result message arrives late? | No async listener at this step | Must guard state transitions and reconcile |
| If a later step fails? | Depends on transaction and sync call | Does not roll back publisher; requires workflow/compensation |

**Decision boundary:** never keep an API returning "order placed and confirmed successfully" when all it actually did was publish `OrderSubmitted` to an async consumer. Switching from sync to async is usually an **API contract and user-experience change**, not just swapping an annotation.

## 8. After commit is a critical boundary of business truth

With `@TransactionalEventListener`, the default phase is `AFTER_COMMIT`; `@ApplicationModuleListener` builds on this model to run post-commit in a separate transaction. Distinguish three moments:

1. **Publishing the event:** the publisher calls `publishEvent(...)` inside a transaction that may not have committed yet.
2. **Source transaction commit:** the publisher's data is durably recorded.
3. **Listener processing:** asynchronous work starts in its own transaction and may fail and be retried.

```text
TX-A: ordering updates data + publishes event
   ├── rollback → AFTER_COMMIT listener does not run
   └── commit   → post-commit listener is triggered
                    └── TX-B: notification processes
                          ├── succeeds
                          └── rolls back / needs retry
```

**No cascading rollback:** once TX-A commits, a failure in TX-B does not undo TX-A. That is the *eventual consistency* trade-off of choosing asynchronous execution.

**Common pitfall:** if the publisher emits an event **without an active transaction**, `@TransactionalEventListener` is not invoked by default (unless `fallbackExecution` is configured). Verify `@Transactional` is genuinely active through a Spring-managed proxy, avoiding self-invocation or call paths that drop the transaction.

**Async infrastructure:** when using `@Async`, ensure async execution is enabled or auto-configured properly, and that the executor has appropriate threads, queue capacity, and bounds. Do not assume using the annotation automatically gives you a thread pool safely tuned for all loads.

## 9. Asynchronous processing needs the Event Publication Registry to know what is unfinished

Suppose one `OrderPaid` event has two listeners: `notification` and `analytics`. The analytics listener might succeed while receipt sending fails. Spring Modulith provides the **Event Publication Registry** to track publications to supported transactional listeners:

```text
OrderPaid(eventId = E-100)
   ├── notification.on(...)  → publication P-1: incomplete
   └── analytics.on(...)     → publication P-2: completed
```

The **business event ID** in the payload differs from the **publication record ID** managed by the infrastructure. One event can produce multiple publications, one per listener.

When backed by a properly configured durable storage implementation (such as JDBC/JPA support in the Spring Modulith ecosystem), the registry helps detect publications not yet marked complete and supports operational recovery after failures.

**Never conclude "adding `@ApplicationModuleListener` gives me infinite automatic retries and exactly-once."** Automatic resubmission policies, retry schedules, how publications are queried, and persistence details depend on version and configuration. Inspect your storage backend, completion timing, and how stuck publications are handled.

### 9.1. Why is idempotency still needed with the registry?

Suppose `notification` persists the send request successfully to the database, yet the process terminates before the publication is marked completed. On reprocessing, the same event arrives again. If the listener blindly runs `INSERT`, the system ends up with two send requests.

Consider two layers of deduplication:

| Layer | Example key | What it protects against |
| --- | --- | --- |
| Per event | `(consumerName, eventId)` | The same event being reprocessed |
| Per business effect | `(orderId, notificationType)` | Two events with different IDs still cannot create the same receipt twice |

Example table storing send requests:

```sql
CREATE TABLE receipt_request (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    kind VARCHAR(40) NOT NULL,
    source_event_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    UNIQUE (order_id, kind)
);
```

Repositories should use concurrency-safe insert/upsert operations; do not rely solely on `SELECT` followed by `INSERT` without a unique constraint. For consumers using a `consumed_event` inbox table, recording the processed marker and applying local changes must happen in **the same transaction** so an event is not marked complete while business work rolls back.

For external email, HTTP, or payment gateways, local transactions do not cover side effects at the provider. If a request succeeded externally but the response was lost, retries can repeat it. Use provider-side idempotency keys, status lookups, or business reconciliation.

## 10. Async reduces waiting, not total work or capacity limits

A common misconception: switching from sync to async makes the system "process faster." In reality:

- **Caller-perceived latency** can drop because it does not wait on consumers.
- **Total work** does not decrease, and can rise due to serialization, publication storage, retries, or reconciliation.
- **Maximum throughput** remains bounded by CPU, database connection pools, executors, external APIs, and consumer speed.
- **End-to-end business completion latency** can actually be higher, especially as backlogs build.

Therefore, choosing async requires a **backpressure** policy: bounded executors/queues, timeouts, retry caps, downstream rate controls, and overload alerting. An unbounded executor or endlessly growing queue only moves the bottleneck elsewhere.

### 10.1. Appropriate measurements

| Metric | Sync | Async |
| --- | --- | --- |
| API response time | Includes synchronous consumers | Mostly publisher time |
| Task completion time | Close to API response time in simple flows | Must be measured separately |
| Backlog | Mostly visible as waiting request threads | Requires monitoring queues/pending publications |
| Errors | Often returned via call stack | Requires logs, metrics, registry, and retries |
| Cancellation/timeout | Caller can stop waiting | Must define explicit recovery states and actions |

When an SLA states "send email within 30 seconds," measuring only `placeOrder()` response time is insufficient. Measure from business event creation/commit until sending completes, and alert when thresholds are breached.

## 11. Ordering and consistency: a later-arriving event is not necessarily newer

Async listeners can process events duplicated or out of order. Example:

```text
T1: OrderStatusChanged(orderId=A, status=PENDING_STOCK, version=2)
T2: OrderStatusChanged(orderId=A, status=CONFIRMED, version=3)
T3: Analytics consumer receives version=3 first
T4: Analytics consumer receives version=2 later
```

If the projection blindly overwrites `newStatus` with whichever event arrived last, T4 will regress the status back to `PENDING_STOCK`. For consumers maintaining **latest state**, use a monotonically increasing `aggregateVersion` controlled by the owning module:

```sql
UPDATE order_projection
SET status = :incoming_status,
    aggregate_version = :incoming_version
WHERE order_id = :order_id
  AND aggregate_version < :incoming_version;
```

For records that do not exist yet, use conditional insert/upsert with concurrency protection. Consumers recording a **full audit history** have a different need: they cannot discard older events merely because the projection already holds a higher version.

`@ApplicationModuleListener` does not automatically enforce global ordering across all events, listeners, or transactions. If ordering is a strict business requirement, model and test it explicitly, or consider keeping that step synchronous.

## 12. Decisions around errors, timeouts, and compensation

When splitting steps into separate transactions, mid-workflow failures become **normal operational states**, not architectural exceptions. Distinguish:

| Situation | Example | Appropriate action |
| --- | --- | --- |
| Transient technical error | Database timeout, provider returns 503 | Retry with backoff/cap, monitor pending items |
| Valid business outcome | Insufficient inventory | Publish `StockRejected` or equivalent domain outcome; do not retry forever |
| Unknown external operation outcome | HTTP timeout after submitting payment | Reconcile via idempotency key; do not resend blindly |
| Past SLA while work still pending | Invoice not issued after 10 minutes | Alert, bounded retries, timeout/compensation policy |
| Event data violates contract | Missing order ID, unsupported version | Block bad processing, log error, fix payload/schema |

In stock-reservation or payment workflows, "compensation" is not a SQL rollback of the original transaction. It is **a new business command**—such as releasing reserved stock when an order expires—complete with idempotency and state checks.

**Crucial rule:** If a task cannot be compensated, its outcome cannot be verified, and it cannot be retried safely, do not move it to async until those gaps are solved.

## 13. Do not let async break module boundaries

Events are valuable because the publishing module only states **what happened**, without knowing who listens. Yet if a consumer imports `ordering.internal.OrderRepository` or receives raw JPA entities from an event, coupling remains unbroken.

Example structure:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderPaid.java                 # Public event
│   └── internal
│       ├── OrderPaymentService.java
│       └── OrderRepository.java
├── notification
│   └── internal
│       ├── PaidReceiptListener.java
│       └── ReceiptRequestRepository.java
└── analytics
    └── internal
        └── SalesProjectionListener.java
```

In the default module layout, application modules are typically derived from direct subpackages of the base package. Events referenced by other consumers belong in the **public API or an exposed named interface**. Never export `internal` classes merely for listener convenience.

A typical architectural test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTest {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test detects invalid dependencies and module cycles. Note the Java source dependency direction: the consumer imports the publisher's public event type. If two modules import each other's events, a **dependency cycle** can still appear even though runtime communication uses events; in that case, consider a coordinator module or redesign contract ownership.

## 14. Testing asynchronous decisions

Tests must verify both the **benefits** and the **costs** of splitting transactions: publisher response, intermediate states, post-commit listeners, reprocessing capability, and eventual completion timing.

| Test case | Expected behavior |
| --- | --- |
| Publisher emits event in TX and commits | Post-commit listener can process the event |
| Publisher rolls back | `@ApplicationModuleListener` does not run |
| Email listener fails | `PAID` order does not roll back; publication remains incomplete when a compatible registry is configured |
| Listener receives the same event again | Does not create a duplicate email request |
| Two events with different IDs imply the same effect | Business uniqueness still prevents duplicate effects |
| Analytics receives version 3 then 2 | Projection retains version 3 state |
| Executor overloaded or consumer slow | Metrics/backlogs and defined overload policy take effect |
| `PENDING_STOCK` order exceeds deadline | Alerting and timeout/compensation workflow triggers |
| Consumer accesses `internal` package | Architecture check catches the violation |

Spring Modulith provides `@ApplicationModuleTest` and event testing tools such as `PublishedEvents` or `Scenario` in supported versions. Skeleton example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderingModuleTests {

    @Test
    void publishesOrderPaidOnlyForCommittedTransition() {
        // Arrange: create an unpaid order.
        // Act: record valid payment through the public API.
        // Assert: status is PAID and exactly one OrderPaid is published.
        // Repeat: no new OrderPaid is emitted if status is already PAID.
    }
}
```

This is an **illustrative skeleton**, not a runnable standalone test; real fixtures and assertions are needed. For async listeners, await conditions/events with a bounded timeout instead of a fixed `Thread.sleep()`.

**Specific note on transaction tests:** tests marked `@Transactional` with default rollback can prevent `AFTER_COMMIT` listeners from ever firing. To test post-commit behavior, let the publisher transaction genuinely commit or control test transactions appropriately. Never alter a production listener just to make a test pass that did not simulate a real commit.

## 15. Observe async via business state, not just event logs

A well-designed async flow answers three operational questions: **was the event published? which consumers completed? where does the business state stand now?**

Track:

- **Source state:** counts of `PAID`, `PENDING_STOCK`, `CONFIRMED`, `REJECTED` orders and time spent in intermediate states.
- **Publications:** incomplete publication count, age of the oldest entry, failing listener names, and retry attempts per policy.
- **Latency:** time from initial commit to listener start and completion; end-to-end workflow latency.
- **Reliability:** duplicate events suppressed by idempotency, reconciliation runs, and compensations.
- **Load:** executor queue depth, active threads, database connections, and downstream timeouts.

Example consumer log:

```json
{
  "eventType": "OrderPaid",
  "eventId": "e2e590c7-dca7-4773-bf78-1b46ef82354a",
  "orderId": "ab853510-8887-43eb-8a89-4c9077c908ad",
  "module": "notification",
  "listener": "PaidReceiptListener",
  "result": "RECEIPT_REQUEST_SCHEDULED"
}
```

To correlate multiple events in the same workflow, include `correlationId` in contracts and logs. Combine with Spring Boot Actuator, Micrometer Tracing, or your observability stack when configured; do not assume the framework exports every metric automatically. Avoid placing sensitive data in payloads or logs without clear justification and safeguards.

## 16. Common misconceptions

| Misconception | Consequence | Correct understanding |
| --- | --- | --- |
| "Using `publishEvent()` makes it async" | Default `@EventListener` may still run synchronously | Choose annotations/listeners and executors intentionally |
| "Async is always faster" | Total work stays the same; backlogs grow | Measure caller latency and end-to-end completion separately |
| "After commit means still sharing the publisher's transaction" | Consumers cannot roll back publisher data | Design separate transactions, retries, or compensations |
| "The registry guarantees exactly-once" | Redeliveries can cause duplicate effects | Enforce event-level and business-level idempotency |
| "Sending the order event means it's confirmed" | API/UX reports incorrect status | Model `PENDING_*` states and explicit confirmation criteria |
| "A timeout means the step did nothing" | Action may have succeeded while the response was lost | Reconcile state and use idempotency keys |
| "Async needs no load management" | Queues/threads exhaust resources | Use bounded executors, backpressure, and SLAs |
| "Publish order equals processing order" | Projections get overwritten backward | Use aggregate versions and explicit ordering rules |
| "Just pass the entity from publisher to consumer" | Leaks persistence and internal coupling | Use immutable payloads and public APIs |
| "Testing with `Thread.sleep()` is enough" | Flaky tests that miss commit bugs | Use conditional waits/`Scenario` with timeouts |

## 17. Hands-on exercise: choosing sync vs. async with justification

**Scenario:** A store has four modules: `ordering`, `inventory`, `notification`, and `analytics`. A customer places an order; the system must reserve stock before confirming, send a confirmation email, and update revenue. The product team wants fast responses without sacrificing accuracy.

**Tasks:**

1. Build a table of steps: authenticate request, check permissions, reserve stock, create order, send email, update dashboard. For each step, state **whether an immediate result is required**, whether intermediate states are acceptable, and pick sync vs. async.
2. Propose two flows: (a) reserve stock synchronously then confirm; (b) create a `PENDING_STOCK` order then reserve after commit. Compare API contracts, transactions, and UX.
3. For option (b), define `OrderSubmitted`, `StockReserved`, and `StockRejected` events, terminal states, timeouts, and compensation conditions.
4. Use `ApplicationEventPublisher` to emit an event inside the owning module's transaction; create an `@ApplicationModuleListener` so another module reacts after commit.
5. Attach a secondary task like email or analytics to an async listener; design appropriate idempotency keys and durable work persistence.
6. With a durable Event Publication Registry, simulate a listener throwing an exception and run resubmission via the mechanism supported by your version. Verify source business state does not roll back automatically.
7. Write tests for publisher rollback, duplicate events, downstream errors, out-of-order events, and slow consumers. Do not use fixed sleeps to make tests pass.
8. Add logs with `eventId`, `orderId`, listener, and processing status; write a query to find `PENDING_STOCK` orders exceeding the SLA.
9. Run `ApplicationModules.of(ShopApplication.class).verify()` to ensure event listeners do not access the publishing module's internal packages.

**Self-check question:** If customers must know "stock reserved successfully" the moment the API returns, yet the dev team wants to move stock reservation to a post-commit listener, what must change in the API contract and state machine? If the email succeeded yet the publication remained incomplete, why can a retry send a duplicate? If the dashboard lags by 20 seconds while the order is already paid, is that a consistency bug or an acceptable SLA trade-off?

**Completion criteria:** The learner can identify conditions favoring async processing; knows when to keep steps synchronous to protect invariants; distinguishes event publication from listener execution style; explains post-commit/separate transactions; and implements intermediate states, retries/idempotency, and tests/observability for a cross-module flow.

## 18. Key Takeaways

Choose **asynchronous processing** in Spring Modulith when a step can finish **after the primary business commit point**, does not need to block the response, and the system accepts **eventual consistency** backed by intermediate states, retries, and observability. Choose **synchronous processing** when a result is needed to guard an invariant or make an immediate commitment. `@ApplicationModuleListener` runs listeners asynchronously after commit in a separate transaction; the Event Publication Registry helps track incomplete publications without replacing idempotency or compensation. Good designs typically combine both: synchronous for non-deferrable decisions, asynchronous for independent consequences, always backed by explicit state contracts, recoverability, and thorough tests.
