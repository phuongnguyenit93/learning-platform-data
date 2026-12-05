# One Listener, Multiple Events

In Spring Modulith, a module may need to react to **multiple kinds of business events** emitted by another module. For example, the `loyalty` module awards points upon receiving `OrderPaid`, then adjusts points upon receiving `OrderRefunded`. Both events relate to orders, yet they represent **two distinct facts** and require two distinct business effects.

This lesson belongs to the **Listeners and subscribers** chapter of **SPRING_MODULITH_APPLICATION_EVENTS**. The focus is on how a single listener handles multiple event types in a Spring Modulith application—covering method structure, annotation selection, exposing event contracts across modules, post-commit processing, the Event Publication Registry, retries, testing, and observability for reliable event delivery.

After this lesson, you will be able to distinguish three common structures: **one bean with multiple listener methods**, **one parameterless method subscribing to multiple event classes**, and **one method accepting a common supertype of multiple events**. You will also understand why "one listener receiving multiple events" does not mean all events arrive simultaneously, in exact order, or only once.

## 1. Understanding the term "listener" accurately

In Spring, a single bean can contain one or more methods annotated with `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener`. In source code, we often call the whole bean a *listener class*. At the dispatch-mechanism level, however, **each registered method can act as a separate handling target**.

Example:

~~~java
@Component
class LoyaltyOrderEventListener {

    @ApplicationModuleListener
    void on(OrderPaid event) {
        // Handle successful payment
    }

    @ApplicationModuleListener
    void on(OrderRefunded event) {
        // Handle refund
    }
}
~~~

This is **one bean** containing **two listener methods**. Whenever `OrderPaid` is published, the method accepting `OrderPaid` is the matching candidate; whenever `OrderRefunded` is published, the other method is the matching candidate. Spring does not automatically invoke both methods for every event just because they live in the same class.

It is also possible to declare **one method** capable of receiving multiple event types, subject to type-matching and method-signature rules. These two approaches are not strictly equivalent when reading payloads or managing failures.

| Structure | Beans | Handler methods | Receives specific payload? | When to use |
| --- | --- | --- | --- | --- |
| One bean, multiple typed methods per event type | One | Multiple | Yes, each method has a specific parameter | Events need different business behaviors |
| Parameterless `@EventListener(classes = {...})` | One | One | No event parameter for branching | Multiple events trigger the same payload-free action |
| One handler accepting a common supertype/interface | One | One | Yes, via the supertype or subtype checks | Events genuinely share a common contract and handling policy |
| One bean accepting overly broad `ApplicationEvent` | One | One | Depends on event/wrapper type | Rarely suitable for business logic; easily catches unintended events |

**Distinguish from fan-out:** "One event → multiple listeners" means multiple modules care about `OrderPaid`; "one listener → multiple events" means the same consumer needs to react to `OrderPaid`, `OrderRefunded`, and other events. In real applications, both patterns often coexist.

~~~mermaid
flowchart LR
    Paid["orders publishes OrderPaid"] --> Listener["LoyaltyOrderEventListener"]
    Refunded["orders publishes OrderRefunded"] --> Listener
    Listener --> Credit["on(OrderPaid): credit points"]
    Listener --> Debit["on(OrderRefunded): adjust points"]
~~~

The arrows in the diagram depict paths by **event type**, not that a single publish executes both branches.

## 2. End-to-end business example

An e-commerce application consists of these modules:

| Module | Ownership | When does it participate? |
| --- | --- | --- |
| `orders` | Order status, confirmed payments/refunds, and corresponding event contracts | Publishes `OrderPaid` or `OrderRefunded` on valid transitions |
| `loyalty` | Rewards points ledger and earn/adjust rules | Receives both events to create points entries |
| `notifications` | Notification requests and delivery status | Can receive both events to send business-specific notices |
| `reporting` | Revenue projections | Can handle payments and refunds as offsetting movements |

This lesson assumes an order can receive payment and later be refunded in full or in part. On a partial refund, `loyalty`'s reaction **is not necessarily deducting all points**; it must apply rules based on the refunded amount and previously recorded points history. This illustrates why the two events should have dedicated handler methods even though both belong to an order's lifecycle.

### Event names must reflect facts

- `OrderPaid`: the order has had payment confirmed by the `orders` module under system rules.
- `OrderRefunded`: a valid refund transaction was recorded; it may be a partial refund, so it needs a refund identifier and amount.
- `SendPaymentEmail`: a **command** expressing a request to perform work, not a fact that happened.

The producer does not need to know how `loyalty` adds or deducts points. The producer only emits events with stable semantics. The consumer owns its reactions, transactions, and data.

## 3. Designing two public event contracts

To avoid coupling to internal entities or repositories, `orders` can expose an `orders.events` package containing immutable records. Include only the data consumers genuinely need in the payload.

Example structure:

~~~text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   ├── OrderPaid.java
│   │   └── OrderRefunded.java
│   └── internal
│       ├── OrderPaymentService.java
│       └── OrderRepository.java
├── loyalty
│   ├── package-info.java
│   └── internal
│       ├── LoyaltyOrderEventListener.java
│       └── LoyaltyLedger.java
└── notifications
    └── internal
        └── ...
~~~

`orders/events/OrderPaid.java`:

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID paymentId,
        BigDecimal paidAmount,
        Instant occurredAt
) {}
~~~

`orders/events/OrderRefunded.java`:

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderRefunded(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID refundId,
        BigDecimal refundedAmount,
        Instant occurredAt
) {}
~~~

In multi-currency systems, add currency code or a clearly designed monetary value object to the API. The example uses `BigDecimal` to focus on listener-event relationships; rounding and points conversion remain `loyalty`'s responsibility.

**`eventId` identifies a single event occurrence**, distinct from `orderId` (the order identifier) and `paymentId`/`refundId` (business transaction identifiers). If the producer republishes the same event after a failure, consumers rely on `eventId` to detect duplicate delivery. If the producer generates two `eventId` values for the same payment due to duplicate callbacks, deduplicate at the producer using the payment reference and state constraints.

### Exposing a named interface for events

Under Spring Modulith module conventions, the `orders.events` subpackage is not automatically public API for other modules. It can be exposed via `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

In `loyalty/package-info.java`, dependencies can be restricted:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.loyalty;
~~~

The example assumes the module identifier is `orders`. The notation `orders::events` names a Spring Modulith **API surface**, not a topic or queue name. `loyalty` may import `OrderPaid` and `OrderRefunded`, but must not import `orders.internal.OrderRepository`. Module structure verification catches invalid dependencies when configured appropriately.

## 4. Approach 1 — One bean with multiple listener methods

This is usually the clearest option when each event requires its own rules. Both methods live in the same bean, can share dependencies and helpers, yet each method has a specific parameter type and responsibility.

~~~java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.events.OrderPaid;
import com.example.shop.orders.events.OrderRefunded;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyOrderEventListener {

    private final LoyaltyLedger ledger;

    LoyaltyOrderEventListener(LoyaltyLedger ledger) {
        this.ledger = ledger;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        ledger.creditForPaymentOnce(
                event.eventId(),
                event.paymentId(),
                event.orderId(),
                event.customerId(),
                event.paidAmount()
        );
    }

    @ApplicationModuleListener
    void on(OrderRefunded event) {
        ledger.adjustForRefundOnce(
                event.eventId(),
                event.refundId(),
                event.orderId(),
                event.customerId(),
                event.refundedAmount()
        );
    }
}
~~~

`creditForPaymentOnce` and `adjustForRefundOnce` are **illustrative business APIs of the loyalty module**, not APIs provided by Spring Modulith. You must implement them yourself, including points rules, ledger state, and duplicate-prevention mechanics.

Points to note:

1. Spring dispatches by event type, so `on(OrderPaid)` handles the payment branch and `on(OrderRefunded)` handles the refund branch.
2. The method name `on` can be overloaded thanks to distinct parameter types; **method signature and annotation**, not the name `on`, determine event matching.
3. One bean does not mean only one publication. Each transactional listener method can be **a separate publication target** tracked by the registry.
4. When adding `OrderCancelled`, add another method only if `loyalty` genuinely reacts to that event.
5. Keep each method single-purpose, testable, and independently idempotent.

Spring Modulith's `@ApplicationModuleListener` supports **post-commit**, asynchronous transactional event handling in a dedicated transaction. When a payment commits, loyalty can record points; when a refund commits, loyalty can adjust points. If the listener fails, the already-committed source transaction cannot be rolled back.

### Why not merge both workflows into one giant method?

Payments and refunds can differ in rules, idempotency keys, reconciliation logic, retry priority, and late-event handling. Having two separate methods makes each contract's meaning explicit right at the entry point.

You can still share a technical helper or service (for logging, tracing, or event identification) without forcing both branches to share all business logic.

## 5. Approach 2 — One `@EventListener` method registering multiple classes

Spring allows declaring **multiple event classes** via the `classes` (or `value`) attribute of `@EventListener`:

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderPaid;
import com.example.shop.orders.events.OrderRefunded;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class SalesDashboardCacheListener {

    private final SalesDashboardCache cache;

    SalesDashboardCacheListener(SalesDashboardCache cache) {
        this.cache = cache;
    }

    @EventListener(classes = {
            OrderPaid.class,
            OrderRefunded.class
    })
    void invalidateSalesSummary() {
        cache.invalidateSummary();
    }
}
~~~

**Important rule:** when `@EventListener` lists **multiple event classes**, the annotated method must take **no parameters**. Therefore, this fits when *any* event in the listed set triggers the exact same work and **does not need to inspect the payload**, such as invalidating an aggregate cache.

The following example is **not a valid signature for multiple event classes**:

~~~java
// WRONG: declaring multiple classes while also requiring a parameter.
@EventListener(classes = {OrderPaid.class, OrderRefunded.class})
void on(Object event) {
    // Do not use this form to branch on payload.
}
~~~

If you need to read `orderId`, `paymentId`, `refundedAmount`, or know which concrete event occurred, use **multiple methods with concrete types** or design a **common supertype** as shown in the next section.

Also remember `@EventListener` typically executes **synchronously on publish** with the default multicaster, potentially before producer commit. If cache invalidation must only happen after commit, choose the corresponding transaction handling rather than using this example verbatim in production. This section illustrates multi-event registration syntax, not transaction or durability guarantees.

### When is the parameterless form appropriate?

| Need | Suitable? | Reason |
| --- | --- | --- |
| Clear reporting cache on payment or refund | Yes | Both trigger the same operation without inspecting payload |
| Credit/debit points based on event amount | No | Needs subtype and data fields |
| Send different emails for payment and refund | No | Needs specific data and rules |
| Increment a generic "order activity occurred" metric | Possibly | Must clarify whether the metric tracks publish/receive or post-commit |
| Guarantee durable processing after crash | Insufficient | Needs transactional listener, registry/storage, and appropriate recovery |

## 6. Approach 3 — One method accepting a common type for multiple events

When events truly share a common contract, you can define a parent interface so a single listener method receives all subtypes. Unlike the parameterless `classes` approach, the handler **receives the payload** and can use shared properties or branch by subtype.

Create the interface in the public `orders.events` package:

~~~java
package com.example.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public interface OrderLifecycleEvent {
    UUID eventId();
    UUID orderId();
    UUID customerId();
    Instant occurredAt();
}
~~~

Then update the two public records to implement the interface:

~~~java
public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID paymentId,
        BigDecimal paidAmount,
        Instant occurredAt
) implements OrderLifecycleEvent {}

public record OrderRefunded(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        UUID refundId,
        BigDecimal refundedAmount,
        Instant occurredAt
) implements OrderLifecycleEvent {}
~~~

*These are abbreviated signatures for illustration; each record resides in its own `public` file with `package` and imports as shown earlier.* For accessor names to satisfy the interface, the records must keep shared components such as `eventId`, `orderId`, `customerId`, and `occurredAt`.

A listener can handle shared logging or auditing:

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderLifecycleEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderEventAuditListener {

    private final OrderEventAuditLog auditLog;

    OrderEventAuditListener(OrderEventAuditLog auditLog) {
        this.auditLog = auditLog;
    }

    @EventListener
    void on(OrderLifecycleEvent event) {
        auditLog.record(
                event.eventId(),
                event.orderId(),
                event.occurredAt()
        );
    }
}
~~~

For event payloads implementing `OrderLifecycleEvent`, Spring selects the listener based on the shared parameter type. This works well when there is **one shared behavior** meaningful across every event in the family. `OrderEventAuditLog.record` is an illustrative business method you implement.

If specialized behavior is needed inside one handler, you can branch:

~~~java
@ApplicationModuleListener
void on(OrderLifecycleEvent event) {
    if (event instanceof OrderPaid paid) {
        ledger.creditForPaymentOnce(
                paid.eventId(), paid.paymentId(),
                paid.orderId(), paid.customerId(), paid.paidAmount()
        );
        return;
    }

    if (event instanceof OrderRefunded refunded) {
        ledger.adjustForRefundOnce(
                refunded.eventId(), refunded.refundId(),
                refunded.orderId(), refunded.customerId(),
                refunded.refundedAmount()
        );
        return;
    }

    throw new IllegalArgumentException(
            "Unsupported order event: " + event.getClass().getName()
    );
}
~~~

This snippet illustrates **a single conditional handler method**; it assumes placement in a Spring bean with `ledger` properly injected. This is not the default approach to prefer: every new subtype added to the shared interface may force updates to the handler. If a handler subscribes to **every implementation of an interface**, expanding the event family must be reviewed like a contract change.

### Considerations before introducing a supertype

- **Do they truly share business meaning?** `OrderPaid` and `OrderRefunded` both have `orderId`, yet overlapping fields alone do not mean every consumer should treat them as the same business operation.
- **Do they share transaction and retry policies?** A shared handler shares one annotation configuration; a specialized branch may require a different policy.
- **What happens when subtypes expand?** Adding `OrderCancelled` may cause a generic listener to start receiving events it never previously received.
- **Does it create overly broad coupling?** Consumers depending on a broad interface can get pulled into changes across more event types than they actually need.
- **Do generic and specific listeners collide?** If both `on(OrderLifecycleEvent)` and `on(OrderPaid)` are registered, a single `OrderPaid` can match **both methods**. Control side effects and idempotency to avoid running the same business logic twice.

When events need different logic—such as posting credit versus debit points entries—**two typed methods in the same bean** are usually easier to read, test, and debug than one method with multiple `instanceof` branches.

## 7. One bean, multiple events, yet each event has its own transaction

Placing two handlers in the same bean **does not merge their transactions into one overarching transaction**. Each event has its own source transaction, and the listener triggers relative to the commit point of that specific transaction.

Example:

~~~mermaid
sequenceDiagram
    participant O as orders
    participant DB as Database
    participant Spring as Spring Modulith Events
    participant L as LoyaltyOrderEventListener
    O->>DB: T1: record payment
    O->>Spring: publish OrderPaid in T1
    O->>DB: COMMIT T1
    Spring-->>L: on(OrderPaid), transaction T2
    L->>DB: Credit points and COMMIT T2
    O->>DB: T3: record refund
    O->>Spring: publish OrderRefunded in T3
    O->>DB: COMMIT T3
    Spring-->>L: on(OrderRefunded), transaction T4
    L->>DB: Adjust points and COMMIT T4
~~~

The diagram shows a happy-path scenario in the **desired business order**. In reality, asynchronous listeners can lag or retry, so `on(OrderRefunded)` may execute before `on(OrderPaid)` finishes. Never treat the order shown in the diagram as a guaranteed execution order.

### Role of the annotations

| Annotation | Typical execution timing | What to watch out for |
| --- | --- | --- |
| `@EventListener` | Synchronous in publish flow with default multicaster | May run before commit and propagate exceptions |
| Default `@TransactionalEventListener` | After the publisher transaction commits | Does not automatically enable async or a new transaction |
| `@TransactionalEventListener(phase = BEFORE_COMMIT)` | Before commit | Unsuitable for non-rollbackable side effects |
| `@ApplicationModuleListener` | After commit, asynchronous, new transaction | Reactions may finish late, fail, or be redelivered |

`@ApplicationModuleListener` is Spring Modulith's convenience combining transactional event listener semantics, async execution, and a new transaction (`REQUIRES_NEW`). It fits multiple independent consumers in a modular monolith.

If a producer publishes outside a transaction, `@TransactionalEventListener` **does not trigger by default**, unless `fallbackExecution` is intentionally configured. If a `@Transactional` method is invoked via self-invocation bypassing the proxy, no transaction may exist despite what the code appears to show. Verifying real active transactions is part of diagnosing "missing" events.

## 8. Producer: emitting the right event for the right transition

For consumers to handle multiple events reliably, the producer must preserve the semantics of each event. Never emit `OrderPaid` on every payment API call, and never emit `OrderRefunded` when a refund is merely requested rather than confirmed.

Abbreviated producer example:

~~~java
package com.example.shop.orders.internal;

import com.example.shop.orders.events.OrderPaid;
import com.example.shop.orders.events.OrderRefunded;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderLifecycleService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderLifecycleService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void recordVerifiedPayment(
            UUID orderId, VerifiedPayment payment
    ) {
        Order order = orders.findById(orderId).orElseThrow();

        // Only true when this new payment produces a valid transition.
        if (!order.markPaidIfNew(payment.id())) {
            return;
        }

        orders.save(order);
        publisher.publishEvent(new OrderPaid(
                UUID.randomUUID(), orderId, order.getCustomerId(),
                payment.id(), payment.amount(), clock.instant()
        ));
    }

    @Transactional
    public void recordVerifiedRefund(
            UUID orderId, VerifiedRefund refund
    ) {
        Order order = orders.findById(orderId).orElseThrow();

        // Only true when this new refund is recorded.
        if (!order.recordRefundIfNew(refund.id(), refund.amount())) {
            return;
        }

        orders.save(order);
        publisher.publishEvent(new OrderRefunded(
                UUID.randomUUID(), orderId, order.getCustomerId(),
                refund.id(), refund.amount(), clock.instant()
        ));
    }
}
~~~

`Order`, `OrderRepository`, `VerifiedPayment`, `VerifiedRefund`, `markPaidIfNew`, and `recordRefundIfNew` are **illustrative types/methods to be implemented by the project**. The code assumes payment/refund results were verified against an authoritative source, the repository saves inside the active transaction, and monetary rules are defined.

**Publishing inside the source transaction** is a crucial choice when durable publications must align with the commit of the business change. `publishEvent` itself does not guarantee commit, post-commit execution, or durability; those properties depend on the listener and configured Event Publication Registry.

## 9. Event Publication Registry when a bean has multiple handlers

Suppose `LoyaltyOrderEventListener` has two methods `on(OrderPaid)` and `on(OrderRefunded)`, both annotated with `@ApplicationModuleListener`. Spring Modulith can track event publications for supported transactional listeners when the **Event Publication Registry** and a persistent repository are properly configured.

When `OrderPaid` is published inside a transaction, the registry can store a publication for the handler matching `OrderPaid`; likewise, `OrderRefunded` gets a publication for its corresponding handler. **One listener class does not mean a single shared publication across all event types.** Each target handler, contract, and publication completion state must be tracked individually.

~~~mermaid
flowchart TD
    Paid["Publish OrderPaid"] --> PaidPub["Publication for OrderPaid handler"]
    Refund["Publish OrderRefunded"] --> RefundPub["Publication for OrderRefunded handler"]
    PaidPub --> Credit["on(OrderPaid)"]
    RefundPub --> Debit["on(OrderRefunded)"]
    Credit --> CP{"Succeeds?"}
    Debit --> RP{"Succeeds?"}
    CP -->|Yes| DonePaid["Paid publication complete"]
    CP -->|No| PendingPaid["Paid publication incomplete"]
    RP -->|Yes| DoneRefund["Refund publication complete"]
    RP -->|No| PendingRefund["Refund publication incomplete"]
~~~

The registry helps bridge the gap where **the source transaction has committed yet the consumer has not finished**, or the JVM stops before completion is recorded. With appropriate persistent storage and a resubmission mechanism, incomplete publications can be discovered and reprocessed.

| Scenario | State to examine |
| --- | --- |
| Transaction publishing `OrderPaid` rolls back | Post-commit listener does not run; publication in the same transaction is not committed |
| `OrderPaid` commits, `on(OrderPaid)` succeeds | Publication for that handler is marked complete |
| `on(OrderRefunded)` fails after commit | Publication for the refund event can remain incomplete |
| Consumer updates ledger then crashes before completion | Publication may be resubmitted; consumer must deduplicate |
| Another handler is added that also listens to `OrderPaid` | Adds another matching target whose status must be observed independently |

Merely adding `@ApplicationModuleListener` **does not automatically guarantee** persistent publication storage or infinite retries. Configure a publication persistence integration (such as JDBC/JPA matching your version), verify publication writes within the source transaction, and establish an incomplete-publication resubmission process. Do not infer publication record counts from class names; verify the actual registered listeners.

## 10. Idempotency must be separated by each event's effect

An `OrderPaid` event can be delivered twice after a failure, and an `OrderRefunded` event can be redelivered as well. If a consumer simply adds or subtracts points on every invocation, customers will end up with corrupted balances.

An illustrative ledger on PostgreSQL can store a deduplication key for **each handler effect**:

~~~sql
CREATE TABLE loyalty_event_effects (
    event_type    VARCHAR(100) NOT NULL,
    event_id      UUID NOT NULL,
    handler_name  VARCHAR(100) NOT NULL,
    order_id      UUID NOT NULL,
    points_delta  INTEGER NOT NULL,
    processed_at  TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (event_type, event_id, handler_name)
);
~~~

For example, processing `OrderPaid(E1)` successfully inserts `(OrderPaid, E1, credit-points)`. Upon receiving `E1` again, the consumer must not award points a second time. For `OrderRefunded(E2)`, the record `(OrderRefunded, E2, refund-adjustment)` is independent; a refund must not be ignored simply because `orderId` already had a payment.

**Recording idempotency and applying the business effect must be a single safe logical transaction.** If you mark "processed" and crash before writing points, retries will wrongly skip it. If you write points and crash before marking processed, retries will double-credit. Use transactions and unique constraints to guard against concurrent executions too.

### Distinguishing duplicate events from duplicate business operations

| Kind of duplicate | Example | Where to handle |
| --- | --- | --- |
| Single event redelivered | `OrderPaid` with same `eventId = E1` arrives a second time | Consumer uses event/handler key |
| Multiple events for one payment | Producer emits `OrderPaid(E1)` and `OrderPaid(E2)` due to duplicate webhook | Producer checks `paymentId` and state transition; consumer can add business key |
| Multiple partial refunds | `OrderRefunded(E3)` and `OrderRefunded(E4)` for two valid `refundId`s | Never collapse blindly by `orderId`; accumulate adjustments properly |
| Same event matching two handlers | Both generic and typed methods receive `OrderPaid` | Design clean registration; prevent two handlers from applying one effect twice |

Idempotency does not mean ignoring anything once an `orderId` has appeared. One order can legitimately emit many events over its lifecycle; the deduplication key must reflect **a single unique business effect**.

## 11. Handling ordering when a listener receives multiple event types

Two event types are not always processed in the order they were published. With `@ApplicationModuleListener`, each invocation can run asynchronously; retrying after a failure can cause an older event to finish after a newer event.

For instance, `OrderPaid` is published and commits before `OrderRefunded`, yet `on(OrderPaid)` hits a transient error. The refund handler may arrive before the payment entry has been recorded.

~~~mermaid
sequenceDiagram
    participant O as orders
    participant L as LoyaltyOrderEventListener
    O-->>L: OrderPaid(E1)
    Note over L: Paid handler fails, awaiting retry
    O-->>L: OrderRefunded(E2)
    L->>L: Must not assume paid entry already exists
    O-->>L: Resubmit OrderPaid(E1)
    L->>L: Reconcile per ledger rules and current state
~~~

Several approaches exist depending on business invariants:

1. **Event-driven additive ledger:** each entry is independent and total points are computed from valid entries. Clear rules are needed for partial refunds, over-limit refunds, and missing prior entries.
2. **Aggregate versioning:** e.g., an incrementing business sequence assigned in `orders`'s transaction. Consumers apply only valid transitions or buffer early events for later processing.
3. **Ordered orchestration:** when workflows cannot tolerate out-of-order execution. Use a workflow/process manager or serialize processing by aggregate key.

Do not rely on `occurredAt` alone to guarantee ordering. Clocks can skew, multiple events can share a timestamp, and an earlier-started transaction does not necessarily commit first.

If the rule is "never deduct points before points were credited", the refund handler must handle a **pending/reconciliation state** rather than throwing and retrying infinitely with no visibility into progress.

## 12. Testing the three listener registration styles

Tests must verify that each event type enters the right branch, transactions occur at the right time, and overlapping registrations do not cause double effects.

| Scenario | Setup | Expectation |
| --- | --- | --- |
| Dedicated payment handler | Publish valid `OrderPaid` | Runs only the credit branch; never invokes refund branch |
| Dedicated refund handler | Publish valid `OrderRefunded` | Runs only the adjustment branch; never credits new points |
| Parameterless `classes = {...}` method | Publish each listed type | Shared action runs for each event |
| `classes = {...}` method with a parameter | Write invalid signature | Fix design; do not treat this as a multi-type payload receiver |
| Common interface | Publish an event implementing the interface | Generic handler receives and handles per contract |
| Overlapping generic and typed registration | Both methods match `OrderPaid` | Identify double-processing risk; eliminate overlap or make idempotent |
| Producer rollback | Publish inside transaction then roll back | No post-commit side effects occur |
| Two committed transactions | Emit `OrderPaid` then `OrderRefunded` | Consumer handles business logic accurately even if completion order flips |
| Retry with same `eventId` | Redeliver `OrderPaid(E1)` or `OrderRefunded(E2)` | No duplicate ledger entries written |
| Listener fails after commit | Handler throws exception | Committed source does not roll back; publication stays incomplete if registry is configured |
| Event contract changes | Add/change field or subtype | Build, tests, and business semantics re-verified |

You can verify Spring Modulith boundaries with an architecture test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ShopModuleBoundaryTests {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`ShopApplication` is the illustrative root application class; the test assumes Spring Modulith and JUnit dependencies are present.

Spring Modulith provides `@ApplicationModuleTest`, `PublishedEvents`, and `Scenario` to support testing events and module interactions according to your chosen dependencies and version. For async listeners, wait on **business conditions with a timeout** rather than fixed `Thread.sleep` calls.

### Two testing traps that are easy to miss

**Transaction trap:** tests wrapped in `@Transactional` that auto-roll back at the end typically do not trigger `AFTER_COMMIT`. To prove a listener receives events after commit, let the source transaction genuinely commit.

**Supertype trap:** a test publishing only `OrderPaid` will not reveal that a generic handler accidentally starts receiving `OrderCancelled` after a new record implements the shared interface. List the exact set of events each listener subscribes to, and write negative tests for types that must not cause side effects.

## 13. Observability: one bean, multiple publication types

To diagnose incidents, do not log only the class name `LoyaltyOrderEventListener`: the same class can house methods with completely different effects. Logs and metrics should distinguish **event type, eventId, method/handler, attempt count, processing status, and latency**.

| Observable data | Why is it needed? |
| --- | --- |
| `eventType`, `eventId` | Distinguishes `OrderPaid(E1)` from `OrderRefunded(E2)` |
| `orderId`, `paymentId`, or `refundId` | Correlates with a specific business transaction |
| `listenerClass`, `handlerMethod` | Shows which branch in the same bean is executing |
| `occurredAt`, `receivedAt`, `completedAt` | Analyzes producer-to-consumer latency |
| `attempt`, `errorCategory` | Tracks errors, retries, and failure causes |
| Incomplete publications by event/handler | Pinpoints exact backlogged items |
| Idempotency entries rejected as duplicates | Shows how many redelivered events the system blocked |
| Age of oldest incomplete publication | Spots handlers stuck for a long time |

You can track two separate metrics like `loyalty_paid_processing_duration` and `loyalty_refunded_processing_duration` (illustrative names), or one shared metric tagged with `event_type` and `handler`. Control metric cardinality: `eventId` belongs in logs/traces, **not as a metric label with unbounded cardinality**.

When a consumer fails:

1. Inspect `eventId`, `eventType`, and source transaction to check whether the business fact actually committed.
2. Check the exact registered handler method, not just the bean name.
3. Verify whether the ledger/side effect already occurred before resubmitting.
4. Check open publications, retry counts, and the latest exception.
5. Fix the root cause and redeliver in a controlled manner; confirm no duplicate entry is written.
6. If out-of-order execution is suspected, compare versions and business state, not just timestamps.

Never log full payloads containing sensitive data. Use correlation identifiers sufficient for tracing and enforce proper log access policies.

## 14. Practice exercise: one listener for three order events

### Problem statement

A ticketing application has `payments`, `tickets`, `loyalty`, and `notifications` modules. `payments` emits `PaymentCompleted` and `PaymentRefunded`; `tickets` emits `TicketCancelled`.

`notifications` must react to all three event types to create corresponding notifications. `loyalty` only needs payments and refunds; `notifications` also maintains a "recent transaction history" cache that must refresh whenever any of the three events occurs.

### Steps

1. **Publish contracts:** design `PaymentCompleted`, `PaymentRefunded`, and `TicketCancelled` records in the public API of the owning module.
2. **One bean, multiple methods:** write `NotificationEventListener` with three typed `@ApplicationModuleListener` methods, each delegating to the corresponding notification request creation logic.
3. **One parameterless shared method:** create an `@EventListener(classes = {...})` method to invalidate the cache when matching events occur. Explain why the method does not read the payload.
4. **Evaluate a common supertype:** if considering a shared `OrderLifecycleEvent` or `PaymentLifecycleEvent`, identify which fields are genuinely shared and which subtypes are permitted.
5. **Prevent duplicates:** use unique keys `(eventType, eventId, handler)` or appropriate business keys so notifications and points are never duplicated.
6. **Test commit/rollback:** when a payment transaction rolls back, post-commit methods must not create notification requests.
7. **Test single-branch failure:** make the refund handler throw an exception while the payment handler succeeds; verify distinct publications.
8. **Test ordering:** process a refund before the paid handler finishes, then define the policy for handling the pending state.
9. **Enable persistent registry:** configure appropriate storage to query incomplete publications; test resubmission and idempotency.
10. **Observability:** record logs/metrics by event type, handler, and outcome; pinpoint which handling branch is stuck.

### Self-assessment questions

**Q1. If a class contains three `@ApplicationModuleListener` methods, does a single publish invoke all three?**

No. Spring selects methods by compatible event type and phase. If the three methods have distinct parameter types, only methods matching the published event are considered. One event can match multiple methods if there is a shared or overlapping supertype.

**Q2. Why doesn't `@EventListener(classes = {A.class, B.class})` take an `Object` parameter?**

Because the annotation contract for **multiple event classes** requires a **parameterless** method. If you need to know the concrete type and payload, use multiple typed methods or a common supertype.

**Q3. Is `OrderRefunded` arriving before the `OrderPaid` listener finishes necessarily a producer bug?**

No. Asynchronous consumers or retries can finish in a different order than publish order. Design invariants, versioning/ledgers, and appropriate recovery paths.

**Q4. Even with a registry, can the same event be delivered twice?**

Yes. A consumer can commit a side effect and crash before the registry marks completion; resubmission will redeliver the event. Idempotency must live where business effects are persisted.

**Q5. If a listener method is not invoked, what should you check?**

Verify the bean is Spring-scanned, annotation/signature is valid, event type matches, application context matches, and verify source transaction and listener phase. With `@ApplicationModuleListener`, also inspect async infrastructure, the publication registry, and logged exceptions.

## 15. Pre-adoption checklist

- [ ] Clearly distinguish "one bean, multiple methods" from "one method, multiple event types".
- [ ] Choose events with clear business semantics, not disguised commands.
- [ ] Expose contracts in the source module's API, avoiding internal package imports.
- [ ] Use multiple typed methods when events require different handling rules.
- [ ] Use **parameterless** `@EventListener(classes = {...})` when all listed events trigger the same payload-free task.
- [ ] Use a common supertype only when events genuinely share a compatible contract and policy.
- [ ] Avoid overlapping generic and specific handlers that produce the same side effect.
- [ ] Distinguish immediate publish-time execution from post-commit execution.
- [ ] Verify a real source transaction exists; do not assume `@Transactional` is always active.
- [ ] Every event has its own identifier; producers prevent duplicate inputs/transitions.
- [ ] Consumers use transactions and unique constraints to prevent duplicate processing.
- [ ] Have an out-of-order strategy for events affecting the same aggregate.
- [ ] Configure registry/storage/recovery when durable event delivery is required.
- [ ] Test paid/refund, rollback, failures, retries, overlapping handlers, and ordering.
- [ ] Separate logs/metrics by `eventType`, `handler`, and completion status.

## Key takeaway

**One listener, multiple events** in Spring Modulith can be organized as **one bean holding multiple typed methods** or **one method accepting a shared supertype**. With `@EventListener(classes = {A.class, B.class})`, the method has no parameters and suits a shared task that needs no event data. When each event has distinct business rules, multiple `@ApplicationModuleListener` methods in one bean are usually clearer and give each reaction clean responsibility boundaries.

Crucially, **one bean does not mean one transaction, one publication, or one-time execution**. Each event can be received after commit, run asynchronously, fail, and be redelivered. Public event contracts, a configured Event Publication Registry, controlled retries, idempotency, transaction tests, and per-event/per-handler observability form the foundation for reliable cross-module communication that preserves business boundaries.
