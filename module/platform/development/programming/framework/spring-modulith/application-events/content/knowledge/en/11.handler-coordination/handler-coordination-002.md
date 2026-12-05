# Listener Priority in Spring Modulith Handler Coordination

## 1. Why understand listener priority?

Spring Modulith helps modules communicate via application events to reduce direct service-to-service calls. For example, when the `orders` module confirms an order, it publishes `OrderConfirmed`; the `notifications` module sends an email, the `loyalty` module credits points, and the `analytics` module updates statistics.

When multiple listeners subscribe to the same event, several questions commonly arise:

- Which listener is invoked first?
- Can `@Order` be used to require one listener to finish before another?
- What happens when listeners run after transaction commit or asynchronously?
- If one listener fails, what happens to lower-priority listeners and other publications?

**Listener priority** is a mechanism for sorting **invocation or registration order**, based on Spring Framework's event system. It does not automatically become a business workflow with preceding and succeeding steps. In Spring Modulith, it is especially important to distinguish **dispatch order**, **post-commit timing**, and **completion order**.

Lesson objectives: use `@Order` appropriately; understand the limits of `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`; and choose the right coordination approach when modules actually have dependency relationships.

## 2. Three concepts that must be kept separate

| Concept | Question answered | Example |
|---|---|---|
| **Invocation order** | Which listener does Spring deliver the event to first? | `@Order(10)` before `@Order(20)` in a synchronous flow |
| **Transaction phase** | When is the listener triggered relative to commit/rollback? | `AFTER_COMMIT` reacts only when the source transaction commits successfully |
| **Completion order** | Which listener's work finishes first? | Listener A is scheduled first, yet listener B may finish first when running async |

Suppose two listeners A and B both receive `OrderConfirmed`. Spring invokes the registration callback for A before B, but A calls a network service taking 800 ms, while B only writes one record to the DB taking 30 ms. If both run asynchronously, B finishing before A is completely normal.

```mermaid
sequenceDiagram
    autonumber
    participant P as Publisher
    participant D as Spring event dispatch
    participant A as Listener A / executor
    participant B as Listener B / executor
    P->>D: publishEvent(OrderConfirmed)
    D-->>A: Schedule A (priority 10)
    D-->>B: Schedule B (priority 20)
    B->>B: Fast processing (completes)
    A->>A: Slow processing (completes later)
    Note over A,B: Scheduling order does not guarantee completion order
```

Therefore, **do not use listener priority to express a critical business prerequisite**. If B may start only after A succeeds, express that relationship with orchestration or a subsequent business event.

## 3. How does `@Order` work?

Spring Framework supports the `org.springframework.core.annotation.Order` annotation on listener methods to prioritize listener invocation. The rules of the `Ordered` interface are:

- **Lower numbers have higher priority:** `@Order(5)` takes precedence over `@Order(50)`.
- Negative numbers, zero, or positive numbers may be used; starting at 1 is not required.
- `Ordered.HIGHEST_PRECEDENCE` corresponds to the highest priority; `Ordered.LOWEST_PRECEDENCE` is the lowest.
- A listener without `@Order` typically defaults to the lowest priority.
- When two listeners share the **same priority**, do not rely on the order between them: their relative position is not guaranteed as a business contract.

Example of relative ordering:

| Listener | Annotation | Relative priority |
|---|---|---|
| `first` | `@Order(-10)` | Highest in the table |
| `second` | `@Order(0)` | After `first` |
| `third` | `@Order(100)` | After `second` |
| `last` | No `@Order` | Typically lowest |

The values serve purely for **comparison**; they do not mean Spring waits 10 ms, opens 10 threads, retries 10 times, or grants OS thread priority.

This mechanism **does not determine bean creation order**. `@Order` on a listener is distinct from bean initialization dependencies and does not replace `@DependsOn`.

## 4. Using `@Order` with synchronous listeners

Suppose the `orders` module has an event to record local processing steps:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderConfirmed(UUID eventId, UUID orderId) {}
```

Two synchronous listeners observe that event:

```java
package com.example.shop.orders;

import org.springframework.context.event.EventListener;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;

@Component
class OrderDiagnostics {

    private final DiagnosticLog diagnostics;

    OrderDiagnostics(DiagnosticLog diagnostics) {
        this.diagnostics = diagnostics;
    }

    @EventListener
    @Order(10)
    void recordReceipt(OrderConfirmed event) {
        diagnostics.record("received:" + event.eventId());
    }

    @EventListener
    @Order(20)
    void recordCompletionOfDispatch(OrderConfirmed event) {
        diagnostics.record("dispatched:" + event.eventId());
    }
}
```

`DiagnosticLog` is an illustrative application-defined dependency. With the **default synchronous event multicaster**, Spring calls `recordReceipt(...)` before `recordCompletionOfDispatch(...)` when they receive the same event. Note the following:

1. A regular `@EventListener` is invoked **immediately while `publishEvent(...)` dispatches the event**; if a transaction is active on the same thread, the listener typically participates in that scope.
2. If a higher-priority listener throws an exception, the exception may propagate to the publisher and **prevent subsequent listeners from running**, unless special error handling is configured. With a transaction, propagating the error can lead to rollback.
3. If the multicaster is configured with an async executor, or the method uses `@Async`, `@Order` no longer guarantees **completion order** between the two methods.
4. Do not use the two diagnostics entries here as a business precondition: logs do not share consistency with a DB transaction and may persist even if the transaction rolls back.

**Appropriate scope:** use `@Order` when you want **synchronous callback invocations** to have a clear relative order, such as certain technical extension points. If two actions must always run sequentially in a business flow, an explicit coordinator service is usually easier to understand and test.

## 5. What changes with `@TransactionalEventListener`?

`@TransactionalEventListener` binds a listener to **a phase of the source transaction**. The default is `AFTER_COMMIT`; others are `BEFORE_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`.

```java
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderTransactionObservers {

    @TransactionalEventListener(
            phase = TransactionPhase.BEFORE_COMMIT)
    @Order(10)
    void beforeCommit(OrderConfirmed event) {
        // Observe pre-commit step; do not call external systems directly.
    }

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    @Order(10)
    void afterCommitFirst(OrderConfirmed event) {
        // Handle after the source transaction has committed.
    }

    @TransactionalEventListener(
            phase = TransactionPhase.AFTER_COMMIT)
    @Order(20)
    void afterCommitSecond(OrderConfirmed event) {
        // Post-commit callback with lower priority order.
    }
}
```

*The example only illustrates the listeners; each method needs a concrete business implementation in a real application.*

Two factors must be understood independently:

- **Transaction phase first:** `BEFORE_COMMIT` occurs at a different point than `AFTER_COMMIT`. You cannot put `@Order(-100)` on `AFTER_COMMIT` to make that listener run **before** a `BEFORE_COMMIT` callback.
- **Ordering among compatible callbacks:** within the same phase and synchronous execution, `@Order(10)` takes precedence over `@Order(20)` when Spring processes transaction synchronizations. Having a callback registered does not mean the listener's business work is done if it delegates to async execution.

When the publisher **has no active transaction**, `@TransactionalEventListener` is **not invoked** by default. Setting `fallbackExecution = true` changes this behavior, but does not fabricate a committed transaction.

Especially for `AFTER_COMMIT` listeners: the source transaction has already committed; new DB writes require an appropriate separate transaction, and you should not expect post-commit changes to commit inside the old transaction.

## 6. `@ApplicationModuleListener`: invocation priority differs from completion order

In Spring Modulith, `@ApplicationModuleListener` is a shortcut combining three mechanisms: **`@Async` + `@TransactionalEventListener` + `@Transactional(propagation = REQUIRES_NEW)`**. It is designed so a receiving module processes secondary tasks **after the main business logic has committed**, in a new transaction and on an asynchronous thread.

Example of `notifications` and `loyalty` both receiving `OrderConfirmed`:

```java
package com.example.shop.notifications;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.core.annotation.Order;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class NotificationHandler {

    private final NotificationService notifications;

    NotificationHandler(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    @Order(10)
    void on(OrderConfirmed event) {
        notifications.sendConfirmationOnce(
                event.eventId(), event.orderId());
    }
}
```

```java
package com.example.shop.loyalty;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.core.annotation.Order;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyHandler {

    private final LoyaltyService loyalty;

    LoyaltyHandler(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    @Order(20)
    void on(OrderConfirmed event) {
        loyalty.creditPointsOnce(
                event.eventId(), event.orderId());
    }
}
```

`NotificationService` and `LoyaltyService` are illustrative internal services, left unimplemented. Method names ending in `...Once` indicate that the business logic **requires idempotency** in its implementation—the method name itself does not enforce deduplication.

Spring may prioritize scheduling the `notifications` callback with `@Order(10)`, yet the two tasks execute asynchronously. `loyalty` **may finish crediting points before `notifications` sends the email**. Moreover, one task might fail and be recovered hours later.

Hence, `@Order` on `@ApplicationModuleListener` **is not a contract guaranteeing A completes before B**, does not guarantee commit order across new transactions, and establishes no global ordering across application instances.

## 7. Ordering mechanism and asynchrony: examining a concrete scenario

Suppose both handlers are in the `AFTER_COMMIT` phase:

| Milestone | `@Order(10)` Listener | `@Order(20)` Listener |
|---|---|---|
| Publisher commits | Selected for activation | Selected for activation |
| Callback processed | May be submitted to the executor earlier | May be submitted to the executor later |
| Execution duration | Calling email API takes 2 seconds | Recording internal points takes 50 ms |
| Completion | After 2 seconds | Possibly after 50 ms |
| On error | May retry per policy | May already be completed with no retry needed |

The two execution intervals **can overlap**. When using an executor, thread scheduling, network availability, and transaction duration all affect completion order. You should not treat the order observed in logs from a single run as proof of a stable ordering guarantee.

Furthermore, using `@Order(1)` hoping a listener will be placed on a higher-priority thread is a misconception. `@Order` does not adjust OS thread priority, pool size, or queue capacity.

## 8. Should listeners be coordinated with `@Order`?

Use the following table to choose a coordination mechanism:

| Need | Suitable mechanism | Why |
|---|---|---|
| Two synchronous, independent callbacks needing a clear call order | `@EventListener` + `@Order` | Orders callbacks with a synchronous multicaster |
| Two post-commit, independent callbacks | Separate `@ApplicationModuleListener`s | Reduces coupling and allows parallel processing |
| Listener B must run only **after A succeeds** | Orchestrator or chained events | Expresses causality through business semantics |
| Multiple steps must succeed/roll back together | Synchronous service in one transaction and proper boundary | Requires atomicity; unsuitable for splitting into async listeners |
| Long-running cross-module flow with retries and compensation | Stateful Process manager/Saga | Tracks progress and failures at each step |
| Must publish events to a broker in order | Key/partition design, transactional outbox, or proper serialization setup | Internal listener `@Order` does not establish message order on the broker |

**Practical rule:** if two listeners can execute independently and order does not affect correctness, keep them independent. If order is a business requirement, encode that dependency in the **event flow or coordinator service**, rather than just adding `@Order` values.

## 9. Approach 1: sequential coordination within a single module

If two steps belong to the **same module** and truly must run sequentially, place them in a single handler with an explicit call order. For example, the `fulfillment` module needs to prepare a packing slip before creating a shipment draft:

```java
package com.example.shop.fulfillment;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class FulfillmentCoordinator {

    private final PackingSlipService packingSlips;
    private final ShipmentDraftService shipments;

    FulfillmentCoordinator(
            PackingSlipService packingSlips,
            ShipmentDraftService shipments) {
        this.packingSlips = packingSlips;
        this.shipments = shipments;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        var slip = packingSlips.prepareOnce(
                event.eventId(), event.orderId());

        shipments.createDraftOnce(
                event.eventId(), event.orderId(), slip.id());
    }
}
```

The example services are **internal details of `fulfillment`**. The handler above ensures that **`prepareOnce(...)` returns before `createDraftOnce(...)` is called**, all within one execution pass. With `@ApplicationModuleListener`, the listener transaction is opened separately after the source commit.

Think carefully if one step calls an external service: a DB transaction cannot roll back an email already sent or an HTTP request already accepted externally. For cross-system tasks, use workflow state, idempotency, and appropriate compensation instead of expecting total atomicity.

## 10. Approach 2: chaining business events when module A completes

If the next step belongs to **another module**, represent the completion milestone with a new event rather than raising the priority of listener B on the original event.

For example: `billing` prepares an invoice after `OrderConfirmed`; `fulfillment` creates a shipment draft only after the invoice is prepared.

```mermaid
flowchart LR
    O["orders: OrderConfirmed"] --> B["billing handler"]
    B -->|"transaction completes"| I["InvoicePrepared"]
    I --> F["fulfillment handler"]
    F --> S["ShipmentDraftCreated"]
```

The `billing` handler:

```java
package com.example.shop.billing;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class BillingHandler {

    private final InvoiceService invoices;
    private final ApplicationEventPublisher events;

    BillingHandler(InvoiceService invoices,
                   ApplicationEventPublisher events) {
        this.invoices = invoices;
        this.events = events;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        var invoice = invoices.prepareOnce(
                event.eventId(), event.orderId());

        events.publishEvent(new InvoicePrepared(
                invoice.id(), event.orderId()));
    }
}
```

The `InvoicePrepared` event must reside in **`billing`'s public API**, for instance as a `public record InvoicePrepared(UUID invoiceId, UUID orderId)`. The `fulfillment` module has an `@ApplicationModuleListener` listening only for `InvoicePrepared`. Here, `billing` publishes the next event **within the listener's new transaction**, and `fulfillment` is triggered **after that transaction commits successfully**.

As a result, there is clear causality: processing `InvoicePrepared` begins only from a valid completed invoice preparation. If `billing` fails and the transaction rolls back, the post-commit listener for `InvoicePrepared` does not run.

**Note:** retries can cause re-publication of the event or the same business action. Idempotency is needed in both `prepareOnce(...)` and the consumer of `InvoicePrepared`. This provides **logical ordering by business milestone**, not an exactly-once delivery guarantee for every message.

## 11. Approach 3: process manager when many dependent steps exist

When a workflow requires multiple stages, conditions, timeouts, compensation, or retries, a **process manager** or **Saga** makes state much clearer to observe:

```mermaid
stateDiagram-v2
    [*] --> ORDER_CONFIRMED
    ORDER_CONFIRMED --> INVOICE_PREPARING
    INVOICE_PREPARING --> INVOICE_READY: InvoicePrepared
    INVOICE_PREPARING --> RETRY_INVOICE: Temporary error
    RETRY_INVOICE --> INVOICE_PREPARING: Retry
    INVOICE_READY --> SHIPPING_PREPARING
    SHIPPING_PREPARING --> SHIPPING_READY: ShippingReady
    SHIPPING_PREPARING --> MANUAL_REVIEW: Unrecoverable error
    SHIPPING_READY --> [*]
```

The process manager persists per-step state keyed by `orderId`/`processId`, managing deadlines, transition rules, and idempotency. It fits when two modules have independent lifecycles and may need to resume after an application restart.

You do not need to build a Saga for every event; independent post-commit listeners are sufficient for secondary tasks without dependencies. However, for a requirement like "B must not execute until A has truly succeeded," a process manager is a clearer tool than `@Order`.

## 12. How does priority affect errors and transactions?

Compare three scenarios:

| Processing style | When a higher-priority listener fails | Effect on other listeners |
|---|---|---|
| Synchronous `@EventListener` | The exception may propagate through `publishEvent(...)`, rolling back the source transaction | Uninvoked listeners may be skipped; depends on multicaster and error handler |
| Synchronous `@TransactionalEventListener(AFTER_COMMIT)` | The source transaction **has already committed** and cannot be rolled back | Check transaction synchronization exception handling; do not assume "`@Order` means all callbacks will finish" |
| Asynchronous `@ApplicationModuleListener` | The exception is handled within its own work item; the listener transaction rolls back per configuration | Other listeners can still execute/complete independently |

With a synchronous `@EventListener`, an exception in a higher-priority callback can **prevent subsequent callbacks from running** before `publishEvent(...)` returns control. If the business logic must tolerate per-consumer failures independently, move to post-commit listeners and configure appropriate error handling.

With `@ApplicationModuleListener`, priority order does not mean an error in listener A will **block** B: each callback runs separately. If B depends on A, use an event chain as in Section 10 or a stateful coordinator.

## 13. The Event Publication Registry does not manage business order

Spring Modulith's **Event Publication Registry** supports persisting publications for each eligible transactional listener within the original transaction. When a listener finishes, its corresponding publication is marked completed; if it fails, the publication can be recovered according to policy.

For example, the same `OrderConfirmed` has two publications:

```text
Event OrderConfirmed(eventId=E-123)
  Publication P-1 → notifications  @Order(10): FAILED
  Publication P-2 → loyalty        @Order(20): COMPLETED
```

Such an outcome is valid when the two listeners run independently. **The registry tracks delivery/execution per listener**; it does not wait for P-1 to succeed before allowing P-2 to run, and it does not turn `@Order` into a dependency queue.

After the network error is fixed, `notifications` can be re-invoked and process the old event. That retry may run **after many newer events**, so `@Order` values must never be treated as a chronological guarantee across different events.

You should design idempotent consumers (for example, keyed by `consumer + eventId`), log `eventId` and `orderId`, and monitor pending publications, retries, and post-commit processing failures. The goal is reliable event delivery, not inferring exactly-once semantics from callback ordering.

## 14. Ordering across multiple events differs from ordering across multiple listeners

Two kinds of ordering are easily conflated:

- **Listener order:** listeners A and B receive *the same event*. `@Order` primarily affects callback invocation order in an appropriate context.
- **Event order:** a consumer receives multiple events for *the same business entity*, such as `OrderConfirmed` followed by `OrderCancelled`. This is an event-stream ordering problem requiring a dedicated solution.

If two events are published back-to-back, `@ApplicationModuleListener` runs asynchronously, so the later event can finish before the earlier one. With retries, out-of-order execution becomes even more likely.

Some protective approaches:

1. Attach an **aggregate version** or sequence number from the data source when consumers must distinguish older/newer states.
2. Use an appropriate key when externalizing through a broker to preserve per-partition/aggregate order **within the limits of the broker and producer**.
3. If the consumer only needs the final state, design idempotent updates and reject events with stale versions.
4. If steps must execute strictly in sequence, use an event chain or process manager; do not expect `@Order` to order an entire event stream.

## 15. Testing priority and coordination properly

### 15.1. Testing synchronous `@Order`

With `@EventListener` listeners and a synchronous multicaster, you can verify the observed order:

```java
// Assumes the test class has injected ApplicationEventPublisher events
// and DiagnosticLog diagnostics from Section 4; uses JUnit + AssertJ.
@Test
void synchronousListenersAreInvokedByPriority() {
    UUID eventId = UUID.randomUUID();
    diagnostics.clear();
    events.publishEvent(
            new OrderConfirmed(eventId, UUID.randomUUID()));

    assertThat(diagnostics.entries())
            .containsExactly(
                    "received:" + eventId,
                    "dispatched:" + eventId);
}
```

The test should use a `DiagnosticLog` that records entries in order and run under a synchronous multicaster configuration. Do not use this test to prove completion order between two `@ApplicationModuleListener` methods. For async tests, assert the **final outcome** using a time-bounded wait condition.

### 15.2. Testing two independent asynchronous listeners

For two listeners receiving `OrderConfirmed`, tests should verify:

- Source transaction commits → both modules eventually process the event as required.
- Source transaction rolls back → post-commit listeners perform no side effects.
- `notifications` listener fails → `loyalty` can still complete.
- After fixing the error and resubmitting the publication → `notifications` applies its business effect only once thanks to idempotency.

Use observable conditions, such as repository state or a timeout-bounded await utility; avoid sleeping for a fixed `Thread.sleep` duration and inferring deterministic ordering.

### 15.3. Testing dependencies via follow-up events

If `fulfillment` must wait for `InvoicePrepared`, assert that **no shipment is created** when invoice preparation fails, then assert that the shipment is created once `InvoicePrepared` has committed. Also test reprocessing of the event. This tests the business rule much more strongly than asserting that a callback carries `@Order(10)`.

## 16. Common mistakes when assigning priority

| Misuse | Consequence | Correct approach |
|---|---|---|
| Using larger numbers to mean higher priority | Callback runs after listeners with smaller numbers | Remember **lower number = higher priority** |
| Giving two listeners the same `@Order(10)` and relying on source file order | No stable ordering contract between them | Use distinct values if relative order is needed |
| Adding `@Order` to `@ApplicationModuleListener` and expecting B to wait for A to finish | B can finish before A | Use a coordinator or chained event |
| Adding `@Order` to "wait for commit" | `@Order` does not define a transaction phase | Use `@TransactionalEventListener`/`@ApplicationModuleListener` |
| Using `@Order` to fix DB race conditions | Does not prevent concurrent access or multi-instance races | Use locks/versions/idempotency and explicit transactions |
| Treating `@Order` as deciding Kafka event order | Does not guarantee partition/message ordering | Design keys, outbox, or broker mechanisms |
| Republishing all events in old order when one listener fails | Can cause duplicates in already-completed listeners | Use per-publication registry tracking and idempotent consumers |

## 17. Design checklist before adding `@Order`

- Are the listeners running synchronously or asynchronously? Does the event multicaster have a custom executor?
- Does the listener use `@EventListener` or `@TransactionalEventListener`, and what is its transaction phase?
- Do you truly need **invocation order**, or does the business need **completion order**?
- If two listeners share the same priority, is the application relying on an unguaranteed order?
- Does it need to roll back with the transaction, or run independently after commit?
- If listener A fails, should B be allowed to continue? Is that answer reflected in the handler structure?
- If B depends on A, can A emit an `ACompleted` milestone event or use a coordinator/process manager?
- Do the Event Publication Registry, retries, and idempotency protect against out-of-order reprocessing?
- Do tests verify **business outcomes**, rollbacks, failures, and duplicates instead of relying on sleep timing?

**Conclusion:** In Spring Modulith, `@Order` is a Spring Framework callback-prioritization tool, most valuable when listeners are synchronous and only relative invocation order is needed. Post-commit listeners—especially asynchronous `@ApplicationModuleListener`s—have separate lifecycles and transactions, so **there is no completion guarantee based on `@Order`**. When one module must wait for another module's successful outcome, express that relationship with a follow-up event, coordinator, or process manager, combined with the publication registry, retries, and idempotency to keep the flow reliable.

### References

- [Spring Framework – Additional Capabilities of ApplicationContext](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html): `@EventListener`, `@Async`, and `@Order`.
- [Spring Framework – Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and transaction phases.
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener` and the Event Publication Registry.
