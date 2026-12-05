# Processing Events in the Spring Modulith Publication Lifecycle

An application event only has value when interested components **process the business fact that the event represents correctly**. In Spring Modulith, `ApplicationEventPublisher.publishEvent(...)` is the starting point of publication, while **event processing** encompasses the entire flow of finding listeners, determining execution timing, running the receiving module's business logic, recording the outcome, and recovering on failure.

For example, the `orders` module completes order placement and emits `OrderPlaced`. The `billing` module must generate an invoice; `notifications` must send a confirmation message. These two tasks are **owned by two distinct modules** and carry different guarantees. Invoicing may require durable retries, whereas notification delivery may have a bounded attempt count; one listener failing does not automatically mean the order itself failed to place.

This lesson belongs to the **Event Publication Lifecycle** chapter. Its goal is to understand the journey from the moment an event is published until each listener completes, fails, or is reprocessed; choose appropriately among `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`; and apply the Event Publication Registry, idempotency, and testing/observability for reliable inter-module communication in Spring Modulith.

## 1. What steps make up "event processing"?

An event's processing lifecycle can be broken into logical steps:

1. **Business logic establishes a fact:** the owning module transitions state and forms an appropriate event, such as `OrderPlaced`.
2. **Publication:** the producer calls `publishEvent(event)` within the Spring context.
3. **Recipient resolution:** the application event mechanism selects listeners compatible with the event type.
4. **Execution timing selection:** a listener may run immediately, during a transaction phase, or asynchronously after commit.
5. **Execution:** the listener invokes its own module's business logic, possibly writing data or calling an external system.
6. **Outcome recording:** depending on the mechanism, the publication is marked completed or remains pending recovery.
7. **Recovery:** transient failures may trigger retries or resubmission; recipients must guard against duplicate processing.

```mermaid
flowchart LR
    A[orders saves order] --> B[Publish OrderPlaced]
    B --> C{Source transaction?}
    C -->|Commit| D[After-commit listeners]
    C -->|Rollback| X[Do not execute AFTER_COMMIT]
    D --> E[billing processes]
    D --> F[notifications processes]
    E --> G{Success?}
    G -->|Yes| H[Publication completes]
    G -->|Error| I[Retain error info / incomplete]
    I --> J[Controlled retry or resubmission]
    J --> E
```

The diagram illustrates **after-commit** listeners and a flow with publication persistence/tracking when configured. With a regular synchronous `@EventListener`, the listener may run **immediately at publish time**, before the transaction finishes.

**Three concepts must be distinguished:**

- **Event constructed:** business code builds an object describing the intended fact.
- **Event published:** `ApplicationEventPublisher` has been called and the dispatch mechanism triggered.
- **Event processed successfully:** a specific listener has fulfilled its responsibility according to the contract.

These three milestones are not equivalent. Even after the publisher returns normally, an asynchronous listener may not have run yet or may be failing.

## 2. Boundary between publisher and listener

In Spring Modulith, a module should only emit events representing facts it owns. Other modules listen to events from the source module's **public API** and execute their own behavior.

Example structure:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java                # Public event
│   └── internal
│       ├── Order.java
│       ├── OrderRepository.java
│       └── PlaceOrderService.java      # Publisher
├── billing
│   └── internal
│       ├── OrderPlacedInvoiceListener.java
│       ├── InvoiceService.java
│       └── InvoiceRepository.java
└── notifications
    └── internal
        ├── OrderPlacedEmailListener.java
        └── NotificationService.java
```

- `orders` knows the `OrderPlaced` event and the `ApplicationEventPublisher` API.
- `billing` can import `com.example.shop.orders.OrderPlaced` but does not access `orders.internal.OrderRepository`.
- `notifications` also listens to `OrderPlaced`, without needing to know `billing`'s implementation.
- How `billing` and `notifications` execute belongs to each respective module.

Source-code dependencies point from receiving modules to the publishing module's **event contract**. The publisher does not have to inject every listener. Spring Modulith lets you verify these boundaries with `ApplicationModules.verify()` when the module layout is properly configured.

### Commands and events have different goals

If `orders` **must know** that inventory reservation succeeded before confirming the order, it should call a public command/API on `inventory` and handle the result. `OrderPlaced`, by contrast, fits modules reacting after the order is already valid. Never turn a command requiring an immediate result into an asynchronous event and claim the workflow is already complete.

## 3. Creating immutable events and publishing at the right moment

A public event can be a Java record:

```java
// com.example.shop.orders.OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

`eventId` helps track the event; `orderId` is the business key allowing receiving modules to identify the order; `occurredAt` is the contract timestamp when the event was created, **not automatically the commit timestamp**.

Example publisher:

```java
// com.example.shop.orders.internal.PlaceOrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public UUID place(UUID customerId, String sku, int quantity) {
        // Order and OrderRepository are illustrative internal components
        // to be implemented alongside real business rules.
        Order order = Order.place(customerId, sku, quantity);
        orders.save(order);

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                Instant.now(clock)
        ));

        return order.id();
    }
}
```

In this example, a `Clock` bean must be declared, such as via `Clock.systemUTC()`. `orders.save(...)` and `publishEvent(...)` run inside the application service's `@Transactional` scope; the transaction may **still be uncommitted** when the publish code executes.

**Critical invariant:** `OrderPlaced` must only be constructed once the use case has passed the business checks required to record the order. If the transaction ultimately rolls back, `AFTER_COMMIT` listeners do not run as though the order were durably saved.

Do not pass whole mutable or lazy-loaded JPA entities inside an event, especially when listeners run on another thread or transaction. An immutable event DTO/record reduces internal model leakage and avoids entity access after the persistence context closes.

## 4. Three common processing mechanisms in Spring

| Mechanism | Typical timing | Execution model | Use when |
| --- | --- | --- | --- |
| `@EventListener` | When `publishEvent` dispatches, immediately at call time by default | Synchronous under Spring's default multicaster | Lightweight reaction intentionally bound to the calling flow |
| `@TransactionalEventListener` | `AFTER_COMMIT` phase by default | Not asynchronous by itself | Should execute only when the source transaction commits successfully |
| `@ApplicationModuleListener` | After commit, asynchronous, own transaction | Spring Modulith component | Cross-module work decoupled from the source transaction |

**Annotation names do not replace transaction design.** You must know what work the listener performs and whether that work is allowed to complete after the main business operation.

### 4.1. Synchronous listener with `@EventListener`

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderMetricsListener {

    @EventListener
    void on(OrderPlaced event) {
        // Illustrates a lightweight operation without side effects
        // depending on whether the order committed.
        System.out.println("Published order event " + event.orderId());
    }
}
```

With Spring's default event multicaster, this method runs on the publisher's thread when `publishEvent` is called. If the listener throws an unhandled runtime exception, the exception can propagate back to the publisher and trigger a transaction rollback if transaction rules apply.

Consequently, a synchronous listener sending a slow email or calling an external HTTP endpoint can prolong the order-placement transaction and cause an ancillary error to fail the primary use case. Even if the listener only logs or records metrics, consider metric accuracy when the source transaction rolls back.

### 4.2. Transaction-bound listener with `@TransactionalEventListener`

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderNotificationListener {

    private final NotificationService notifications;

    OrderNotificationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        notifications.enqueueConfirmation(event.orderId());
    }
}
```

`@TransactionalEventListener` defaults to `AFTER_COMMIT`; writing the phase explicitly clarifies the contract. The listener normally **does not run** if no transaction is active at publish time, unless `fallbackExecution = true` is configured.

**Note on writing data after commit:** an `AFTER_COMMIT` callback may still see previous transaction resources bound to the thread, even though that transaction has already committed. If the listener needs to write to the database with a new commit, call a service that opens an independent transaction, such as `@Transactional(propagation = REQUIRES_NEW)` on another bean's method. Simply adding a default `@Transactional` without analyzing propagation can lead to confusing behavior.

In addition to `AFTER_COMMIT`, `@TransactionalEventListener` supports phases such as `BEFORE_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`. Choose the phase according to requirements; do not use `AFTER_ROLLBACK` to execute consequences of a fact declared as committed.

### 4.3. Module listener with `@ApplicationModuleListener`

```java
// com.example.shop.billing.internal.OrderPlacedInvoiceListener.java
package com.example.shop.billing.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedInvoiceListener {

    private final InvoiceService invoices;

    OrderPlacedInvoiceListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        invoices.issueOnce(event.orderId(), event.eventId());
    }
}
```

In Spring Modulith, `@ApplicationModuleListener` is an annotation combining the concepts of a **transactional after-commit event listener**, **asynchronous execution**, and a **new transaction** (analogous to configurations such as `@Async` and `@Transactional(propagation = REQUIRES_NEW)`). Exact behavior also depends on the application's transaction/async infrastructure and matching framework dependencies.

In the example above, `InvoiceService.issueOnce(...)` is an assumed internal service of the `billing` module that must be implemented with idempotency. `orders` has no knowledge of which listeners receive the event or how invoices are generated.

## 5. Processing timing relative to the source transaction

The diagram below highlights a common point of confusion: `publishEvent` executes before the source transaction finishes.

```mermaid
sequenceDiagram
    actor Customer as Customer
    participant Orders as orders
    participant DB as Database
    participant P as Event Publisher
    participant Sync as @EventListener
    participant Async as @ApplicationModuleListener

    Customer->>Orders: PlaceOrder
    Orders->>DB: Save order in transaction
    Orders->>P: publishEvent(OrderPlaced)
    P->>Sync: Runs synchronously at publish time
    alt Commit succeeds
        Orders->>DB: Commit
        P-->>Async: Dispatch after commit
        Async->>Async: Process independently in new transaction
    else Rollback
        Orders->>DB: Rollback
        Note over P,Async: AFTER_COMMIT does not run
    end
```

Do not infer HTTP response timing or thread scheduling from the diagram: asynchronous listeners may start or finish at different times relative to the response.

Cases to check:

1. **Rollback:** synchronous `@EventListener` handlers may already have executed; `@TransactionalEventListener(AFTER_COMMIT)` does not run.
2. **Publish outside a transaction:** `@EventListener` can still receive; `@TransactionalEventListener` skips by default.
3. **After-commit listener fails:** the order transaction already completed; a listener failure does not automatically roll back the saved order.
4. **Self-invocation:** a `@Transactional` method called internally within the same bean may bypass the Spring proxy, causing the expected transaction not to take effect.
5. **Multiple resources:** writing to a database and sending to a broker/external HTTP endpoint do not inherently belong to a single atomic transaction.

**Decoupling transactions does not mean the system is always immediately consistent.** An invoice may not be created yet while the order has already succeeded. This is an eventual consistency scenario that must be reflected in status, monitoring, and recovery policy.

## 6. Running business logic in a listener: preserving ownership

A listener is not a place to arbitrarily mutate the publisher's data. It must translate the event into **behavior owned by the receiving module itself**.

Example of two subscribers to `OrderPlaced`:

```text
OrderPlaced
├── billing.OrderPlacedInvoiceListener
│   └── InvoiceService.issueOnce(orderId, eventId)
└── notifications.OrderPlacedEmailListener
    └── NotificationService.sendConfirmationOnce(orderId, eventId)
```

The `billing` module owns invoice creation rules and invoice data. The `notifications` module owns notification history and interacting with the email provider. Both read the `OrderPlaced` contract and neither grabs `orders`' internal repository to update order state.

### Characteristics good listener behavior should have

- **Clear responsibility:** a listener or the service it calls performs one well-defined business task.
- **Idempotent:** receiving the same event again produces no erroneous extra side effects.
- **Explicit on failure:** never swallow an exception and return normally if a critical operation has not finished.
- **Correlation keys:** `eventId` and `orderId` aid logging, testing, and tracing.
- **Independent of the publisher's mutable JPA state:** rely on public DTOs/events or public query APIs.
- **Appropriate retry policy:** permanent errors must be routed for different handling rather than blindly retried.

If a single listener both generates an invoice and sends an email, ask whether those are two responsibilities that belong in `billing` and `notifications` separately. Splitting them gives each module independent completion and failure states.

## 7. One event with multiple listeners: separate completion states

An event can have 0, 1, or many listeners. There is no requirement that all listeners succeed together.

Example:

| Publication | Outcome | Meaning |
| --- | --- | --- |
| `OrderPlaced E-01 → billing listener` | Completed | Invoice created or already validly exists |
| `OrderPlaced E-01 → notifications listener` | Transient failure | Notification delivery may need a retry |
| `OrderPlaced E-01 → analytics listener` | Pending | Reports not updated yet |

When the Event Publication Registry supports transactional listeners, **delivery to each listener** is tracked under corresponding publications per the framework contract. Thus, "has this event completed yet?" must always be framed per **listener/target**; never use a single global flag to conclude all recipients finished.

A newly added listener introduced after past events were published does not automatically receive all historical events. If the product requires historical processing, design a separate replay/backfill mechanism, time scope, and idempotency handling.

## 8. What does the Event Publication Registry track?

Spring Modulith provides the **Event Publication Registry** to track application event delivery to transactional listeners. When an application configures a suitable persistence implementation (such as JDBC, JPA, or MongoDB), the registry can record incomplete publications, mark them completed once the listener succeeds, and help identify items needing resubmission/recovery.

Concepts to distinguish:

- **Event:** the business payload `OrderPlaced`.
- **Target listener:** the specific handler supposed to receive the event.
- **Publication:** the record tracking delivery of the event to that target.
- **Completed publication:** the listener has been recorded as succeeding per the framework mechanism.
- **Incomplete/failed publication:** processing has not been recorded as complete, requiring error inspection and a recovery policy.

An illustrative logical table, not an official database schema:

| eventId | Listener | Logical status | Handling |
| --- | --- | --- | --- |
| E-01 | `billing.on(OrderPlaced)` | COMPLETED | No redelivery needed |
| E-01 | `notifications.on(OrderPlaced)` | INCOMPLETE | Investigate, retry when appropriate |
| E-02 | `billing.on(OrderPlaced)` | INCOMPLETE | Recover if source committed |

Actual storage mechanisms, statuses, and record fields depend on the Spring Modulith version, dependencies, and application configuration. Do not treat the table above as a mandatory SQL table named `event_publication` or a standardized enum list across every version.

### The registry does not replace every reliability layer on its own

- You must **configure persistence** properly; having a listener does not mean publications are durably stored.
- You need an appropriate **recovery/resubmission policy**; do not assume every application automatically retries infinitely or replays immediately on startup.
- The registry does not guarantee **exactly-once** delivery for emails, HTTP calls, or external side effects.
- The registry is not inherently a message broker; internal events differ from events externalized to Kafka/RabbitMQ.
- For high-durability workloads, verify that publications are recorded in the right transaction/lifecycle relative to the source operation and that recovery works when the process stops.

## 9. Important failure states in the processing lifecycle

Consider the following scenarios:

| Failure point | Possible outcome | What is required |
| --- | --- | --- |
| `orders` validation fails | No valid `OrderPlaced` exists | Do not publish before the business decision is made |
| `orders` transaction rolls back | `AFTER_COMMIT` listeners do not run | Set transaction boundaries accurately |
| Synchronous `@EventListener` throws exception | May fail the publisher / roll back transaction | Use only if joint failure is intended |
| `orders` commits, app crashes before async listener runs | After-commit work remains unfinished | Publication persistence and recovery |
| `billing` creates invoice then crashes before marking publication complete | Invoice already exists, event may be redelivered | Idempotent listener and unique constraint |
| `notifications` email request times out | Uncertain whether email provider received it | Provider idempotency/receipt if supported |
| Event payload becomes incompatible with listener after upgrade | Retries keep failing | Permanent-error handling and contract governance |
| Two publications for the same order process concurrently | Risk of race conditions | Unique constraints, transactions, and ordering rules |

**A processing failure is not always a reason to replay the entire event from the business operation.** If the order was already saved successfully, do not call `PlaceOrder` again just to "re-trigger the listener"; that can create extra orders or events. Recover the missing publication or re-run the recipient's idempotent task through the designed mechanism.

## 10. Retry, resubmission, and idempotency

**Retry** usually means re-attempting a recently failed operation according to a backoff policy. **Resubmission/republication** means feeding an incomplete publication back into processing, possibly after a restart or operational intervention. Both can cause the same event to be received multiple times by a listener.

### Example of idempotent invoice creation

Suppose the same `OrderPlaced` is delivered twice:

```text
on(OrderPlaced(eventId=E-01, orderId=O-42))
  -> create invoice(orderId=O-42)     # Attempt 1
on(OrderPlaced(eventId=E-01, orderId=O-42))
  -> ensure invoice exists            # Retry attempt
```

The business requirement is **each order has at most one invoice per the rules**, so `orderId` should serve as the business uniqueness key. Different event IDs could also represent the same order due to a producer bug or command-level retry.

Processing pseudocode:

```java
// Illustrative logic in billing, not complete code for every DB.
@Transactional
public void issueOnce(UUID orderId, UUID eventId) {
    if (invoiceRepository.existsByOrderId(orderId)) {
        return; // Already completed by business key
    }

    // Obtain needed data via public contract or snapshot.
    Invoice invoice = createInvoice(orderId, eventId);
    invoiceRepository.save(invoice);
    // DB needs UNIQUE(order_id) to guard against two concurrent listeners.
}
```

**Checking `existsByOrderId` and then inserting is not enough** if two threads execute concurrently. You need a database unique constraint/index and safe conflict handling. If an insert hits a uniqueness conflict, the transaction may be marked rollback-only; handle conflicts across appropriate transaction boundaries instead of simply swallowing the exception and continuing inside a broken transaction.

If a listener calls an external system, choose a stable idempotency key and rely on the receiver's contract. When the provider offers no idempotency, accept and handle possible duplication if a crash occurs between side-effect success and completion recording.

### A retry policy should define

1. Which errors **can be retried** (transient timeouts, deadlocks, connection drops).
2. Which errors **must not be retried blindly** (invalid schema, permanent permission failures, rejected business data).
3. Attempt limits, intervals/backoff, and load throttling.
4. When to escalate to manual inspection or a dead-letter-like mechanism.
5. Conditions for marking a publication completed and verifying side effects.
6. Who owns dashboards/alerts for long-pending publications.

Do not assume Spring Modulith automatically provides an identical retry/backoff schedule across all storage backends or versions. Configure and verify your application's actual recovery mechanism.

## 11. Ordering, concurrency, and event redelivery

Suppose `orders` emits `OrderPlaced` and then `OrderCancelled` in rapid succession. Two asynchronous listeners do not automatically execute sequentially in **global order**.

```text
OrderPlaced(orderId=O-42)   -> invoice processing starts slowly
OrderCancelled(orderId=O-42) -> cancellation processing starts fast
```

If `billing` has ordering invariants, it must design an appropriate state machine. Possible approaches:

- Store an incrementing **aggregate version** on state changes if the event contract requires ordered processing.
- Check current business state or meaningful snapshots before applying state transitions.
- Apply optimistic locking / unique constraints to prevent erroneous concurrent processing.
- If using a broker, partition/route by aggregate key and verify broker/consumer ordering semantics.
- Establish procedures to detect, hold, or discard stale events when needed.

**Do not rely solely on `occurredAt` to determine order** in all situations: timestamp resolution, clock skew, and transaction commit concurrency can make timestamp comparisons unreliable.

Within an internal Spring Modulith application, multiple listeners receiving the same event also does not imply one listener finishes before another. If `notifications` needs to be **certain the invoice was issued** before emailing the invoice, listen to `billing`'s `InvoiceIssued` event rather than depending on the relative execution order of two `OrderPlaced` listeners.

## 12. Protecting module boundaries during event processing

Application events reduce coupling when the publisher only knows the **public event contract** and listening modules independently execute their own responsibilities.

Common mistakes:

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `billing` listener imports `orders.internal.OrderRepository` | Breaks module boundary | Use event DTO or `orders`' public query API |
| `orders` directly calls `notifications.internal.EmailSender` | Publisher depends on implementation | Emit `OrderPlaced`; notification module listens |
| Listener receives event and runs direct SQL updates on publisher tables | Violates data ownership; dependency checks may miss it | Call public command API or emit event owned by receiving module |
| Event carries mutable/lazy-loaded entity | Errors outside transaction, leaks domain model | Use immutable public events |
| Listener swallows exception despite unfinished side effect | Publication may be falsely marked completed | Let failures be recorded, control retries per contract |
| Listener unconditionally re-emits the same event | Event loops, duplicate data | Emit a new event only upon a new state transition |

Boundaries can be guarded by tests:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void verifyModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Structural tests check the module rules Spring Modulith knows about (such as internal imports, cyclic dependencies, and `allowedDependencies` when configured). They do not automatically guarantee listeners execute at the right time, exactly once, or after transaction commit; those require behavioral and operational testing.

## 13. Testing event processing

### 13.1. Testing that the publisher emitted the event

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify published events:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderEventTest {

    @Autowired Orders orders;

    @Test
    void placingOrderPublishesEvent(PublishedEvents events) {
        UUID orderId = orders.place(
                new PlaceOrder(UUID.randomUUID(), "BOOK-01", 2)
        );

        assertThat(events.ofType(OrderPlaced.class)
                         .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
    }
}
```

This example assumes `Orders`/`PlaceOrder`, persistence, and test dependencies are configured. The test only proves the event **was published**; it does not prove `AFTER_COMMIT` listeners ran or that publications were marked completed.

### 13.2. Testing after-commit listeners

Design integration tests with an appropriate test database:

1. When placing an order and the transaction **commits**, wait for the listener to finish and verify the invoice exists in the database.
2. When the source transaction **rolls back**, ensure no invoice is created by `AFTER_COMMIT` listeners.
3. When the invoice handler intentionally fails, verify the order still commits and the publication is not considered completed when the registry is configured.
4. After fixing the error and triggering recovery, verify the invoice appears and the publication status is recorded as completed.
5. Replay the same `OrderPlaced` twice, including concurrently, and verify only one invoice exists.

For asynchronous listeners, tests must **wait on a condition with a timeout** instead of arbitrary sleeps or asserting right after `publishEvent` returns.

A separate unit test for `InvoiceService.issueOnce(...)` can verify business rules and idempotency. Integration tests verify the interaction across transactions, registry, and listeners. You do not need to mock every framework class to prove the lifecycle; what matters is verifying real business outcomes and publication states.

### 13.3. Testing each failure mode

| Test case | Conclusion to verify |
| --- | --- |
| Event published outside transaction | Transactional listeners do not run by default |
| Event inside a rolled-back transaction | No side effects from `AFTER_COMMIT` |
| `@EventListener` throws exception | Can propagate back to publisher under default configuration |
| Slow async listener | Order-placement API does not need to wait for secondary tasks |
| Listener fails after commit | Order remains persisted; receiving module's error is recorded |
| Retry of same event | Produces no duplicate side effects |
| Two events for same aggregate arrive out of order | Receiving module still protects invariants |
| App shuts down and restarts | Durable publications recover according to configured policy |

## 14. Observing event processing

To operate a reliable event-driven system, you must be able to answer:

- **Which event?** Type, `eventId`, `orderId`, creation time.
- **Which source?** Publishing module, triggering use case, and originating transaction.
- **Which listener?** Receiving module, handler, start and end timestamps.
- **What outcome?** Completed, in progress, failed, or awaiting completion confirmation.
- **What error?** Exception, attempt count, latest attempt, how long the publication has been pending.
- **What impact?** Whether the invoice/email has been created/sent yet.
- **Can it recover?** Resubmission policy, deduplication, and operational permissions.

**Illustrative** structured log example, not a default schema emitted by Spring Modulith:

```json
{
  "eventType": "OrderPlaced",
  "eventId": "011b7e76-8a32-4724-a7b0-8975737b7ca2",
  "aggregateId": "2fdd81fb-6ea9-4b9d-b726-fbd9b3d4b5ad",
  "sourceModule": "orders",
  "listener": "billing.OrderPlacedInvoiceListener",
  "status": "INCOMPLETE",
  "attempt": 2,
  "lastErrorCategory": "DATABASE_TIMEOUT",
  "correlationId": "0ddc696f-1e0b-4f91-bbe6-983b192af9e6"
}
```

Never log secrets, payment credentials, or full customer data. With tracing, tie events via `correlationId` and per-listener spans; with a registry, monitor pending/failed publications and wait ages. Never confuse **publication completion** with **the entire business journey completing**: one listener finishing does not prove external consumers or other listeners have finished.

You can build dashboards around metrics such as: incomplete publication count, max pending age, processing success rate, retry count, errors by listener, and commit-to-completion latency. Alert thresholds should reflect the criticality of each event type.

## 15. End-to-end scenario: delayed invoice after order placement

Suppose a customer places order `O-42` at 10:00. `orders` saves the order and emits `OrderPlaced(E-01, O-42)`. The order transaction commits. The `billing` listener tries to create an invoice, but the database is temporarily unreachable; the `notifications` listener sends confirmation successfully.

| Milestone | `orders` | `billing` | `notifications` |
| --- | --- | --- | --- |
| 10:00 — Source commit | Order `O-42` placed | No invoice yet | Not sent yet |
| 10:00 — Listener runs | Unchanged | DB error, publication incomplete | Email sent successfully |
| 10:05 — Recovery | Order unchanged | Redelivers `E-01`, creates invoice | No reason to send email twice |
| 10:06 — Completion | Order unchanged | Invoice recorded; publication completed | Publication already completed earlier |

Times are illustrative; actual retry schedules depend on configuration. Key points:

- Do not roll back a committed order simply because a listener is slow.
- Do not replay the `PlaceOrder` business operation to fix an invoicing failure.
- Recover **`billing`'s missing publication** using registry/recovery capabilities.
- `billing` must be idempotent: if the invoice was already created yet publication completion was not saved before a crash, retries remain safe.
- Each module maintains its own actual state and observability; when needed, APIs can indicate "order placed, invoice processing."

## 16. Common mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Assuming `publishEvent` means all listeners finished | Inaccurate status reporting | Distinguish publish, commit, and listener completion |
| Using `@EventListener` for slow email/HTTP calls | Prolongs transaction or propagates errors to publisher | Use after-commit listeners as required |
| Writing to DB in `AFTER_COMMIT` without opening a new transaction when needed | Changes do not commit as expected | Use an appropriate independent service/transaction |
| Using `@ApplicationModuleListener` assuming automatic durability | Events can be lost on app crash without a durable registry | Configure registry store and recovery |
| Listener catches all exceptions and returns normally | Publication may be falsely marked completed despite business failure | Return normally only when the responsibility is fulfilled |
| Retrying without deduplication keys | Creates duplicate invoices/emails | Design idempotency and unique constraints |
| Reading historical data from current entities | Event is misinterpreted if data later changed | Use immutable snapshots or valid read contracts |
| Relying on execution order across async listeners | Race conditions | Coordinate via outcome events or state machines |
| Replaying by re-invoking the original command | Triggers extra state transitions and events | Resubmit incomplete publications |
| Testing only `PublishedEvents` and assuming full coverage | Misses after-commit, retry, and crash bugs | Add lifecycle and recovery integration tests |

## 17. Self-assessment exercises

In an application with `orders`, `billing`, and `notifications`, answer:

1. Why can a synchronous `@EventListener` in `billing` cause the `orders` transaction to roll back?
2. Does a `@TransactionalEventListener(AFTER_COMMIT)` listener execute if an event is published outside a transaction?
3. How does `@ApplicationModuleListener` differ from `@EventListener` in terms of thread, transaction, and impact on the publisher?
4. One `OrderPlaced` has two listeners; one succeeds and one fails. Can we conclude "the event has been completely processed"?
5. Why is idempotency still needed even if the registry persists publications?
6. If `billing` creates an invoice and crashes before marking completion, how must the next resubmission behave?
7. Which test verifies the publisher? Which test verifies after-commit listener processing and recovery?
8. If `OrderPlaced` and `OrderCancelled` arrive at a listener out of order, what should be controlled?

<details>
<summary>Suggested answers</summary>

1. Under the default dispatcher, a synchronous listener executes inside the publish call; runtime exceptions can propagate back and affect the transaction.
2. Not by default, unless `fallbackExecution` is appropriately configured.
3. `@ApplicationModuleListener` targets after-commit, asynchronous execution in its own transaction; `@EventListener` is synchronous at publish time by default.
4. No. Completion must be tracked per listener/publication; the failing listener may need retries.
5. Crashes or retries can cause redelivery of the same event, even after the actual side effect already succeeded.
6. Check the business key and ensure no second invoice is created; complete the publication once reprocessing succeeds.
7. `PublishedEvents` verifies publishing; integration tests with commit/rollback, real listeners, registry persistence, and recovery verify the lifecycle.
8. Protect invariants with state machines, versioning/ordering strategies, and idempotency rather than assuming async listeners always run sequentially.

</details>

## 18. Key takeaways

- **Event processing** is the entire chain from publication, listener selection, execution, and completion confirmation to retries/recovery on failure.
- `@EventListener` usually runs synchronously at publish time; `@TransactionalEventListener` runs after commit by default; `@ApplicationModuleListener` targets cross-module after-commit, asynchronous processing in its own transaction.
- **Publish does not mean commit**, and **commit does not mean listeners have finished**.
- The Event Publication Registry tracks publications for transactional listeners when persistence is configured; an appropriate recovery policy and verification of every state are required.
- Each module owns its own side effects; retries must be safe through idempotency, unique constraints, and proper transactions.
- Tests should verify source transactions, listener completion, crash/retry, ordering, and business outcomes; publication observability is essential for reliable operations.

**Official references:**

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
