# Fan-out Events in Spring Modulith: One Event, Multiple Independent Handlers

## 1. What is a fan-out event?

A **fan-out event** is a pattern where an event is published **once** and can be received and processed by **multiple interested listeners (handlers/subscribers)**. In Spring Modulith, this is a form of communication between application modules: the module owning the business action emits a fact that happened, and other modules register reactions according to their own responsibilities.

For example, when `orders` successfully creates an order, a single `OrderPlaced` event can trigger:

- `notifications`: send order confirmation.
- `loyalty`: evaluate and award reward points.
- `analytics`: update order metrics.
- `audit`: record a business audit entry.

The publisher **does not call those four services**, does not need to know how many handlers exist, and does not need to be modified when a new consumer is added.

~~~mermaid
flowchart LR
    O["orders<br/>OrderService"] -->|"publish OrderPlaced"| E(("OrderPlaced"))
    E --> N["notifications<br/>SendConfirmation"]
    E --> L["loyalty<br/>AwardPoints"]
    E --> A["analytics<br/>ProjectOrder"]
    E --> U["audit<br/>RecordOrder"]
~~~

In the **Handler Coordination** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`, the focus is designing **distribution of one event to multiple handlers while preserving business boundaries, handling per-consumer errors, and tracking event delivery status**.

> Fan-out means **one event → multiple independent reactions**; it does not mean multiple handlers are guaranteed to finish simultaneously or all succeed.

### Learning objectives

After this lesson, you can explain the difference between fan-out and work sharing, implement listeners across multiple modules, choose post-commit processing mechanisms, design per-handler idempotency, recognize the consequences of partial failure, and test/observe an event processed by multiple consumers.

## 2. Distinguishing fan-out, direct calls, and competing consumers

Three ways of coordinating work look similar on the surface but have different semantics.

| Coordination style | How it operates | Consequence |
| --- | --- | --- |
| **Direct service calls** | `orders` sequentially calls `notificationService`, `loyaltyService`, `analyticsService`. | Publisher knows consumers directly and depends on their API signatures, latency, and failures. |
| **Fan-out event** | `orders` publishes `OrderPlaced`; each interested listener has a chance to process it. | Publisher does not need to know consumers. Each module decides its own reaction. |
| **Competing consumers / work-sharing** | Multiple workers compete to pull jobs from the same queue; each job is typically claimed by one worker per queue semantics. | Primary goal is load distribution, not having every worker execute the same event. |

**Spring application events within a single `ApplicationContext` are not a competing-consumers queue by default**. When three listeners subscribe to `OrderPlaced`, the standard meaning is that **all three listeners can receive the same publication**. If you want multiple workers where only one worker executes each job, you must design a different work-distribution mechanism rather than inferring it from fan-out.

Similarly, fan-out in Spring Modulith **does not mean publishing to Kafka or RabbitMQ**. `ApplicationEventPublisher` operates within Spring's application event mechanism; forwarding to a broker is a separate integration decision and may use a different integration event contract.

## 3. Running example: one order, four outcomes

Suppose a customer places order `O-100` worth 550,000 VND. The `orders` domain is responsible for creating the order and establishing the fact `OrderPlaced`. After a successful commit, the system expects four outcomes:

| Consumer | Task | Is an immediate result needed to accept the order? |
| --- | --- | --- |
| Notifications | Send confirmation. | No; can complete after commit. |
| Loyalty | Award points if eligible. | No, under this illustrative policy. |
| Analytics | Write to placed-order statistics projection. | No; delayed update is acceptable. |
| Audit | Record event trail. | Depends on compliance requirements; if required to be atomic with order placement, you cannot rely solely on async listeners. |

The example implements the first three consumers as `@ApplicationModuleListener`. Audit may follow a different design if the system requires audit records to commit strictly within the order transaction.

Not every feature "triggered after placing an order" should be fanned out. For example, validating a credit limit *before accepting an order* requires an explicit business outcome; do not emit `OrderPlaced` and hope an async listener rejects the order in time.

## 4. Each module owns a piece of work

A reference package layout for Spring Modulith's default module detection:

~~~text
com/acme/shop/
├── ShopApplication.java
├── orders/
│   ├── events/
│   │   ├── package-info.java       # @NamedInterface("events")
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderService.java
│       ├── OrderRepository.java
│       └── OrderEntity.java
├── notifications/
│   ├── package-info.java
│   └── internal/
│       ├── SendOrderConfirmation.java
│       └── ConfirmationService.java
├── loyalty/
│   ├── package-info.java
│   └── internal/
│       ├── AwardPointsForOrder.java
│       └── LoyaltyService.java
└── analytics/
    ├── package-info.java
    └── internal/
        ├── ProjectOrderPlaced.java
        └── OrderProjectionRepository.java
~~~

Ownership rules:

1. **Orders owns `OrderPlaced`.** This module knows when an order is accepted per business rules.
2. **Notifications owns the confirmation-sending listener.** It decides email templates, delivery channels, and deduplication policy.
3. **Loyalty owns the points-awarding listener.** It holds point rules and controls point entries.
4. **Analytics owns the projection listener.** It manages report data and staleness tolerances.
5. **No consumer imports `orders.internal`.** Consumers see only the public event contract.

If `OrderPlaced` resides in subpackage `orders.events`, expose the package via a named interface:

~~~java
// File: orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
~~~

Example restricting dependencies of notifications:

~~~java
// File: notifications/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.notifications;
~~~

Loyalty and analytics can similarly declare `allowedDependencies = "orders::events"` as needed. This annotation **does not publish or register events**; it declares **allowed source-code dependencies** between modules. Listener registration still happens via Spring beans and listener annotations.

If the event sits directly in the root `orders` package, it belongs to the module's default API; creating a separate named interface is optional.

## 5. Designing a shared contract, not tailored to one handler

An event should describe a **business fact**, not carry consumer directives in its payload.

~~~java
package com.acme.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        BigDecimal totalAmount,
        String currencyCode,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(totalAmount, "totalAmount");
        Objects.requireNonNull(currencyCode, "currencyCode");
        Objects.requireNonNull(occurredAt, "occurredAt");

        if (totalAmount.signum() < 0) {
            throw new IllegalArgumentException("Negative totalAmount");
        }
        if (!currencyCode.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Invalid currencyCode");
        }
    }
}
~~~

Meaning of each field:

| Field | Role |
| --- | --- |
| `eventId` | Stable ID of **one event occurrence**, aiding tracing and duplicate suppression. |
| `orderId` | Order reference; does not replace the event ID. |
| `customerId` | Customer ID so consumers can reference the appropriate entity if authorized. |
| `totalAmount` and `currencyCode` | Finalized order amount and currency code. |
| `occurredAt` | Timestamp when the business fact was recorded; not when a handler finishes. |

Including `customerId` and monetary amount in the event must stem from genuine consumer needs. Avoid placing full customer profiles, tokens, or card data inside an event received by multiple modules.

**Do not define:**

~~~java
public record OrderPlaced(
        UUID orderId,
        boolean sendEmail,
        boolean awardPoints,
        boolean updateAnalytics
) {}
~~~

Flags like `sendEmail`, `awardPoints`, and `updateAnalytics` force the publisher to know consumers' internal policies, undermining the very purpose of fan-out. The name `OrderPlaced` states that an order was placed; each consumer decides whether to react.

## 6. The publisher only needs to create and publish one event

The orders module emits the event where business logic runs:

~~~java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderPlaced;
import java.time.Clock;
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
    public UUID placeOrder(PlaceOrderCommand command) {
        OrderEntity order = OrderEntity.create(command);
        OrderEntity saved = orders.save(order);

        var event = new OrderPlaced(
                UUID.randomUUID(),
                saved.getId(),
                saved.getCustomerId(),
                saved.getTotalAmount(),
                saved.getCurrencyCode(),
                clock.instant()
        );

        publisher.publishEvent(event);
        return saved.getId();
    }
}
~~~

`OrderEntity`, `OrderRepository`, and `PlaceOrderCommand` are illustrative domain types to implement in a real project; a `Clock` bean must also be provided. The example assumes the repository returns the entity with its finalized ID and values.

A single `publishEvent(event)` call is enough for Spring to deliver the event to **every matching registered listener**. There is no need for:

~~~java
// Do not do this: orders knows consumers directly.
notificationService.sendConfirmation(orderId);
loyaltyService.awardPoints(orderId);
analyticsService.projectOrder(orderId);
~~~

Crucially, the publisher **knows only the fact it owns**, not how many reactions exist for that fact.

**Distinction:** creating the Java event object, calling `publishEvent`, committing the transaction, listener processing, and marking the publication completed are distinct steps. `publishEvent` returning **does not guarantee** all async handlers have succeeded.

## 7. Registering three independent handlers

### 7.1. Notifications: sending confirmation

~~~java
package com.acme.shop.notifications.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class SendOrderConfirmation {

    private final ConfirmationService confirmations;

    SendOrderConfirmation(ConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        confirmations.sendOnce(
                event.eventId(),
                event.orderId(),
                event.customerId()
        );
    }
}
~~~

`sendOnce` is just a method name **the application itself must implement**. The listener annotation does not automatically provide deduplication or exactly-once email delivery.

### 7.2. Loyalty: awarding reward points

~~~java
package com.acme.shop.loyalty.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class AwardPointsForOrder {

    private final LoyaltyService loyalty;

    AwardPointsForOrder(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        loyalty.awardOnce(
                event.eventId(),
                event.orderId(),
                event.totalAmount(),
                event.currencyCode()
        );
    }
}
~~~

Point rules, currency eligibility, point caps, and idempotency belong to **loyalty**, and should not be controlled by a flag inside the event.

### 7.3. Analytics: updating projection

~~~java
package com.acme.shop.analytics.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ProjectOrderPlaced {

    private final OrderAnalytics analytics;

    ProjectOrderPlaced(OrderAnalytics analytics) {
        this.analytics = analytics;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        analytics.recordOnce(
                event.eventId(),
                event.orderId(),
                event.occurredAt(),
                event.totalAmount(),
                event.currencyCode()
        );
    }
}
~~~

`OrderAnalytics` is an internal component to implement. Here `OrderPlaced` represents **placed order value**; it does not automatically equate to **captured revenue**. If a metric requires completed payment, listen to an event with semantics like `PaymentCaptured` rather than misusing `OrderPlaced`.

Listener registration works when classes are instantiated as Spring beans (`@Component` within component scan scope) and handler parameter types match the published event. Instantiating a listener object with `new` outside the `ApplicationContext` **does not cause Spring to register it**.

## 8. How Spring executes fan-out

In Spring Framework, `ApplicationEventPublisher` hands the event to the `ApplicationContext` event subsystem, where listeners are discovered and registered. With three methods accepting `OrderPlaced`, Spring has three matching handlers.

Logical flow:

~~~mermaid
sequenceDiagram
    autonumber
    participant API as Client
    participant O as orders
    participant DB as Orders DB
    participant S as Spring Event Infrastructure
    participant N as notifications
    participant L as loyalty
    participant A as analytics

    API->>O: placeOrder(command)
    O->>DB: Save order (transaction)
    O->>S: publishEvent(OrderPlaced)
    O->>DB: Commit
    par Post-commit listeners
        S-->>N: OrderPlaced
        N->>N: Send confirmation
    and
        S-->>L: OrderPlaced
        L->>L: Award points
    and
        S-->>A: OrderPlaced
        A->>A: Write projection
    end
    O-->>API: orderId
~~~

This diagram illustrates **post-commit fan-out** semantics; it does not dictate the exact instant async tasks begin relative to the HTTP response, nor does it promise all three tasks always execute physically in parallel. Concurrency depends on the executor and system resources.

### Must a Java event extend `ApplicationEvent`?

No. A Java record or POJO can be published with `ApplicationEventPublisher`; Spring supports arbitrary objects. If events must be stored or sent out-of-process, serialization formatting is a separate concern from creating and dispatching objects inside `ApplicationContext`.

### Which listeners receive the event?

Listeners whose method signature and annotations match the published event type. `@EventListener(condition = "...")` can filter specific events, meaning not every listener registered for the same type processes every instance. Dispatch also considers supertype/subtype relationships, so matching is not limited to exact class names.

**Fan-out is not a fixed "exactly N consumers" contract**. As the system adds or removes listeners, the number of reactions can change without modifying the publisher.

## 9. Three execution-timing models and their impact on fan-out

| Mechanism | Typical timing | Considerations with multiple handlers |
| --- | --- | --- |
| `@EventListener` | Synchronous at publish time under default config. | One handler throwing an exception can fail the publisher; other handlers may have run already or be skipped. |
| `@TransactionalEventListener` | Bound to a transaction phase; defaults to `AFTER_COMMIT`. | Triggered only when the transaction reaches the corresponding phase; skipped by default if no transaction is active. |
| `@ApplicationModuleListener` | Spring Modulith shortcut combining post-commit, async, and dedicated transaction. | Fits cross-module fan-out with independent post-processing tasks; needs monitoring and safe retries. |

With synchronous `@EventListener`, fan-out can produce *one handler already sent an email, the next handler failed, and the transaction rolled back*. This is a common source of invalid side effects when sending emails directly before an order commits.

With `@ApplicationModuleListener`, handlers execute post-business logic after `orders` commits; a failing handler **cannot roll back the already-committed order**. Still, per-task failure isolation does not replace replay/idempotency policies.

### What does the publisher's transaction mean?

By default, `@TransactionalEventListener` requires an active transaction when the event is published. If `OrderService` does not actually run inside a transaction, transactional listeners **are not triggered** by default unless fallback execution is configured. With Spring's transaction proxies, self-invocation or bean configuration issues can invalidate transaction assumptions. Always test real commit and rollback behavior.

### Should you force handlers to run in order?

Do not use `@Order` as a business coordination mechanism when handlers are asynchronous. Callback invocation order does not guarantee completion order; one handler may be slower, retry, or fail. If one task genuinely depends on another task's result, model a **new event, coordination step, or explicit workflow state**.

## 10. Fan-out leads to separate completion states per consumer

One `OrderPlaced(eventId=E-101)` is fanned out to three handlers. Possible outcomes include:

| Notifications | Loyalty | Analytics | Meaning |
| --- | --- | --- | --- |
| Succeeded | Succeeded | Succeeded | All secondary tasks completed. |
| Failed | Succeeded | Succeeded | Order committed; notification needs recovery without unconditionally re-awarding points or rewriting projection. |
| Succeeded | Failed | Succeeded | Points processing needs recovery; email need not resend if already completed. |
| Succeeded | Succeeded | Failed | Projection may update late; must not be conflated with an uncreated order. |
| Failed | Failed | Failed | Multiple post-processing tasks backlogged; needs per-consumer monitoring and recovery. |

**Do not use a single shared `eventProcessed = true/false` flag to represent all consumers finishing.** One event may need delivery to several listeners, each with its own execution and failure lifecycle.

This also highlights the difference between:

- **Consistency of the `orders` domain:** the order was created successfully.
- **Eventual consistency of consuming modules:** emails, points, and reports may update later.

An appropriate UX might display `ORDER_CREATED` alongside `EMAIL_PENDING` or `POINTS_PENDING` if secondary states truly need exposure; never claim points were already credited the moment `placeOrder` returns.

## 11. The Event Publication Registry tracks fan-out

Spring Modulith provides the **Event Publication Registry** to track event delivery to **transactional event listeners**. When configured with an appropriate persistence backend, the registry records **listener-bound publications** and marks them completed when consumers succeed.

Conceptually, a fanned-out event produces separate tracking entries:

~~~text
Event: OrderPlaced(E-101)
├── Publication for notifications.OnOrderPlaced : COMPLETED
├── Publication for loyalty.OnOrderPlaced       : INCOMPLETE
└── Publication for analytics.OnOrderPlaced     : COMPLETED
~~~

This is an **illustrative logical model**, not mandatory table names or storage formats across every integration. Registry presence, storage format, listener identification, and completion timing depend on actual configuration and version.

### Benefits of per-listener status

Suppose sending the email and updating the projection succeed while loyalty fails. Per-publication tracking lets the application know **which consumer needs further processing**, rather than blindly republishing and risking duplicate side effects across all handlers.

However, do not infer that **every** application using `@ApplicationModuleListener` automatically has persistent recovery. For durability across shutdowns, configure the Event Publication Registry and persistence properly, define how incomplete publications are recovered, and test the recovery path.

### Recovery differs from immediate automatic retries

An incomplete publication can be inspected or reprocessed via recovery/republication mechanisms configured by the application. Do not assume the system automatically retries infinitely with backoff, schedules, and attempt limits just because a listener throws an exception.

When implementing, clarify: who triggers retries, when retries run, whether backoff/jitter exist, maximum attempts, where permanent failures are reported, and how recovery behaves after deployments.

## 12. Why must every handler be idempotent?

**Fan-out does not automatically guarantee exactly-once side-effect execution.** If a handler completes its side effect but the process stops before the publication is marked completed, the same event may be redelivered.

Example:

~~~text
OrderPlaced(eventId=E-101) committed
  notifications: email sent, completion not yet recorded
  loyalty:       points awarded and completed
  analytics:     projection updated and completed

Application restarts:
  notifications publication still incomplete -> may be replayed
  without idempotency -> duplicate email
~~~

Each consumer can use a **distinct key**:

- Notifications: `(eventId, "send-confirmation")`.
- Loyalty: `(eventId, "award-loyalty-points")`.
- Analytics: `(eventId, "record-order-projection")`.

Do not share a single `consumed(eventId)` record across all three consumers and block the others; the same event **must be allowed to execute once per independent task**.

Example deduplication table:

~~~sql
CREATE TABLE consumer_processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(36) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

For consumers updating data in the same database, unique constraints and transactions can make marking and business mutations atomic. Avoid unlocked check-then-insert (`exists` followed by `insert`) because two concurrent workers can both pass the check.

For **emails or external APIs**, a database transaction does not make external systems atomic. If you mark completion **before sending the email**, a send failure can cause retries to skip and drop the email. If you mark **after sending**, crashing in between can cause duplicate emails. Choose a fitting strategy: use idempotency keys if downstream supports them, an outbox/dispatch pattern, status reconciliation, or controlled tolerance for duplicates.

**The registry tells you which publication is incomplete; idempotency protects side effects from duplication. Both capabilities complement each other.**

## 13. Fan-out can amplify load and backlog

One event processed by three listeners creates three work items. As consumers are added or event volume rises, fan-out multiplies total work.

Suppose an average of \(N\) events occur per minute and each event is consumed by \(K\) listeners. The theoretical handler invocation count is roughly:

\[
H = N \times K
\]

For example, 1,000 orders/minute with 4 handlers generates about 4,000 handler invocations/minute **before counting retries**. This does not assert the system runs 4,000 threads concurrently; thread counts and scheduling depend on the executor, resources, and configuration.

Areas to manage:

| Risk | Consequence | Mitigation |
| --- | --- | --- |
| Under-provisioned executor | Handlers slow down, overload, or get rejected. | Size executors properly; monitor queue depth, active tasks, and rejections. |
| Multiple handlers hitting one downstream | Overloads email API, DB, or reporting system. | Rate limiting, timeouts, backoff, and resource allocation. |
| Slow or hanging handler | Publication backlog grows; update speed drops. | Timeouts, latency monitoring, and failure handling policies. |
| Too-aggressive retries | Amplifies load on an already struggling system. | Bounded retries, backoff/jitter, and alerting. |
| Oversized event payloads | Increases memory/storage overhead for publications. | Minimal contract snapshots; omit unnecessary large data. |
| Uncontrolled consumer growth | Increases operational complexity and data surface. | Review contracts, module dependencies, and listener ownership. |

**Spring application events are not a durable message queue buffer by default**. If fan-out requires distributed load balancing across multiple processes and high throughput/retention, consider integrating a message broker or suitable architecture. Do not implicitly treat in-process fan-out as a distributed pub/sub system.

## 14. Ordering, concurrency, and correctness

Two consecutive events for the same order:

~~~text
OrderPlaced(orderId=O-100, eventId=E-1)
OrderCancelled(orderId=O-100, eventId=E-2)
~~~

Do not assume an async consumer always finishes `OrderPlaced` before `OrderCancelled` just because the publisher emitted them in that order. Execution time, errors, retries, and executors can cause delayed or out-of-order outcomes.

Strategies:

1. **Keep semantics distinct:** `OrderPlaced` and `OrderCancelled` are separate facts; do not lump them into a vague `OrderChanged` event.
2. **Per-aggregate versioning if needed:** add an `orderVersion` managed by `orders` so consumers detect stale updates, though versioning **does not automatically force** ordered delivery.
3. **Idempotent projections:** consumers compare version/state before applying changes, avoiding backward overwrites from late events.
4. **Conditional workflows:** if a step must run only after another finishes, use coordination state or a new event proving the prerequisite happened.
5. **Do not rely on `@Order` to enforce completion order across async listeners.**

### Parallel or sequential fan-out?

`@ApplicationModuleListener` is designed for asynchronous post-commit execution; whether handlers overlap or serialize depends on the executor and actual configuration. **Fan-out specifies how many consumers receive an event, not a scheduling policy.**

If a project wants to cap concurrency across handlers, design executors, transactions, locks, or consumer workflows explicitly; do not assume every Spring Modulith listener executes on a dedicated thread per event.

## 15. When fan-out is not enough: coordination and business dependencies

Suppose the requirement is:

1. The order is created.
2. Payment must be captured successfully.
3. **Only after payment succeeds** is a shipment command issued.

If `PaymentHandler` and `ShippingHandler` both listen to `OrderPlaced`, shipping could execute before payment completes. That is a **flawed domain model**, not a Spring bug.

~~~mermaid
flowchart LR
    A["OrderPlaced"] --> P["payments<br/>Process payment"]
    P --> PC(("PaymentCaptured"))
    PC --> S["shipping<br/>Prepare shipment"]
    PC --> N["notifications<br/>Notify payment received"]
~~~

`PaymentCaptured` is emitted by the module owning the fact **payment has been captured**. Fan-out can still be used in the subsequent step: shipping and notifications both react when payment succeeds. If payment fails, the workflow needs other appropriate states or events.

Distinguish:

- **Fan-out**: independent reactions to **the same fact**.
- **Event chaining**: a handler finishes its business logic and emits a **new fact**.
- **Orchestration/workflow**: a coordinator tracks state, ordering, errors, timeouts, and compensation.
- **Distributed saga**: coordinates a multi-step distributed process with compensation policies; not provided automatically just by adding listeners.

Do not substitute fan-out for a workflow with completion preconditions, and do not abuse event chaining to create hard-to-control event loops.

## 16. Testing fan-out: publish once, verify each handler

Good testing separates verification layers cleanly.

### 16.1. Does the publisher emit exactly one event?

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to observe published events.

~~~java
package com.acme.shop.orders;

import com.acme.shop.orders.events.OrderPlaced;
import com.acme.shop.orders.internal.OrderService;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

import static org.assertj.core.api.Assertions.assertThat;

@ApplicationModuleTest
class OrderEventsTest {

    @Autowired
    OrderService orders;

    @Test
    void publishesExactlyOneOrderPlaced(PublishedEvents published) {
        // Project-defined fixture to create a valid request.
        var request = TestOrders.validPlaceOrder();
        UUID orderId = orders.placeOrder(request);

        assertThat(published.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
                .hasSize(1);
    }
}
~~~

`TestOrders` is an illustrative fixture to implement in test code. This test proves only that **the publisher emitted a matching `OrderPlaced`**. It **does not prove** the three listeners ran or completed.

### 16.2. Each consumer handles data properly

In `notifications`, write tests confirming `SendOrderConfirmation` calls the gateway with the right `orderId`. Likewise, `loyalty` must apply the right point rules; `analytics` must record projections with the right timestamp and amount. Internal logic can be unit tested with mocks/fixtures, while integration tests are needed to confirm listener annotations actually register in the Spring context.

Each consumer should be tested against the **same event contract type**, without needing to know other consumers' implementations.

### 16.3. Post-commit fan-out integration testing

A thorough scenario:

1. Boot a context containing both the publisher and all three listeners.
2. Call `placeOrder` so a real transaction runs and commits.
3. Await **each consumer's** outcome using observable conditions, rather than a fixed `Thread.sleep`.
4. Verify all three reactions correspond to one `eventId`.
5. Trigger a transaction rollback after publish and verify no side effects occur from post-commit listeners.

Note that tests annotated with `@Transactional` are sometimes rolled back automatically by the framework at test end, preventing after-commit listeners from running. Control commits explicitly or structure the test so the business service manages its own transaction.

### 16.4. Single-branch fault injection

Make the `loyalty` listener throw an exception while `notifications` and `analytics` run normally. Verify:

- The committed order still exists.
- The other two consumers complete.
- If registry/persistence is enabled, the incomplete publication for `loyalty` is recorded per actual behavior.
- Trigger recovery for the failing branch and verify it subsequently completes.
- No duplicate emails or projections occur when replaying the same event.

This is the most important test to prove fan-out handles **partial failure**, rather than merely demonstrating the happy path.

### 16.5. Verifying module boundaries

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This check detects consuming modules depending illegally on the publishing module's internals. It does not replace tests for transactions, recovery, or side-effect success.

## 17. Observability must reach down to individual handlers

Logging only:

~~~text
OrderPlaced published: E-101
~~~

cannot tell whether notifications, loyalty, or analytics finished. Fan-out needs **tracing by `(eventId, consumer)` pair**.

A useful set of observability fields:

| Signal | Meaning |
| --- | --- |
| `eventType`, `eventId` | Identifies the shared fanned-out event. |
| `orderId` | Links to the business entity. |
| `publisherModule` | Identifies the module owning the fact. |
| `consumerModule`, `listenerName` | Identifies which branch is running or failing. |
| `occurredAt`, `startedAt`, `completedAt` | Measures latency from event to each reaction. |
| `attempt`, `errorType` | Spots persistently retrying branches. |
| `publicationStatus` | Distinguishes completed/incomplete when using the registry. |
| Executor queue/rejections | Identifies bottlenecks in the async layer. |

Example **application-designed** log output:

~~~text
event=OrderPlaced eventId=E-101 listener=notifications status=COMPLETED attempt=1
event=OrderPlaced eventId=E-101 listener=loyalty       status=FAILED    attempt=1 reason=DB_TIMEOUT
event=OrderPlaced eventId=E-101 listener=analytics     status=COMPLETED attempt=1
event=OrderPlaced eventId=E-101 listener=loyalty       status=COMPLETED attempt=2
~~~

This is not a default log format automatically emitted by Spring Modulith. Configure per-consumer logging, metrics, tracing, and publication monitoring; avoid logging entire payloads containing sensitive data.

A solid operational dashboard distinguishes **how many events were published**, **how many publications reached each listener**, **how many completed**, **how many are retrying**, and **which publications are stuck**.

## 18. Common mistakes when designing fan-out

### 18.1. Publisher calls every service and still publishes an event

~~~java
notificationService.send(orderId);
loyaltyService.award(orderId);
publisher.publishEvent(new OrderPlaced(...));
~~~

If listeners already handle the same tasks, this can cause duplicate side effects while keeping `orders` directly coupled to consumers. Call directly only when there is a clear synchronous business reason, never mixing arbitrarily with fan-out.

### 18.2. A single "GodListener" doing everything

~~~java
@ApplicationModuleListener
void on(OrderPlaced event) {
    sendEmail(event);
    awardPoints(event);
    updateAnalytics(event);
}
~~~

All failures and dependencies are lumped into one handler, blurring ownership across modules. Split handlers into the modules owning each side effect; if a mandatory sequence truly exists, build a stateful workflow.

### 18.3. Assuming all three listeners succeeded because publish succeeded

With asynchronous listeners, the publisher can return while handlers are still running or failing. Observe outcomes at consumers and the publication registry when used.

### 18.4. Sharing one deduplication key across all consumers

If notifications inserts `processed(eventId)` into a shared table, and loyalty sees the event as already handled and skips it, fan-out breaks down. Keys must distinguish **consumer and event**, or each consumer should maintain its own processed-event store.

### 18.5. Relying on registration order to express dependencies

Do not use `@Order` to make loyalty wait for notifications to complete when handlers run asynchronously. Domain models must express dependencies through state or follow-up events.

### 18.6. Failing to protect side effects from retries

A publication can be replayed when a listener already sent an email but did not finish recording completion. Idempotency and recovery policies are required; never infer exactly-once from annotations alone.

### 18.7. Passing live entities between handlers

If `OrderPlaced` carries a mutable `OrderEntity`, async handlers can encounter lazy-loading errors, mutated state, or illegal package dependencies. Use immutable records/snapshots, or IDs paired with public query APIs when appropriate.

### 18.8. Confusing application events with broker fan-out

Spring in-process events do not automatically provide consumer groups, durable topics, partition ordering, or broker replay. Those capabilities require dedicated integration and configuration.

## 19. Safe fan-out design workflow

~~~mermaid
flowchart TD
    A["A business fact occurs"] --> B["Define event contract in owning module"]
    B --> C["List independent consumers and tasks"]
    C --> D{"Do tasks require mandatory ordering?"}
    D -->|"Yes"| E["Design workflow / follow-up event"]
    D -->|"No"| F["Register listeners in each module"]
    F --> G{"Are tasks valid only after commit?"}
    G -->|"Yes"| H["@ApplicationModuleListener or transactional listener"]
    G -->|"No"| I["Consider @EventListener and transaction impact"]
    H --> J["Design per-consumer idempotency"]
    I --> J
    J --> K{"Need publication recovery after errors?"}
    K -->|"Yes"| L["Configure registry, persistence, recovery"]
    K -->|"No"| M["Define acceptable task-loss bounds"]
    L --> N["Test rollback, partial failure, retry, and metrics"]
    M --> N
    E --> N
~~~

This is a decision aid, not a rule saying every event must have multiple listeners. If only one consumer needs to react, events can still reduce coupling; if a task needs an immediate synchronous result, async event fan-out may not fit.

## 20. Implementation checklist

| Question | Acceptance criterion |
| --- | --- |
| Does the event accurately describe a business fact? | `OrderPlaced` is emitted only when `orders` confirms order creation. |
| Who owns the event? | The publishing module exposes the contract via API/named interface. |
| Who owns each handler? | Each corresponding module owns its processing and data. |
| Is each handler a Spring bean? | Bean is scanned/`@Bean`, with proper method annotation and parameter type. |
| Are the tasks truly independent? | No reliance on completion order across async listeners. |
| Are transactions valid? | Post-commit listeners run only when the publisher commits, never on rollback. |
| Is the event payload immutable and minimal? | No JPA entities, secrets, or unnecessary data passed. |
| Can partial failures happen? | Per-consumer status is tracked and recovered independently. |
| Is persistent delivery required? | Registry/storage/recovery are configured and tested properly. |
| Is idempotency properly scoped? | Keyed by consumer + event or business operation. |
| Is load controlled? | Timeouts, executors, backoff, and observability are in place. |
| Are tests comprehensive? | Publisher, each consumer, commit/rollback, fault injection, replay, module boundaries. |

## 21. Practice exercise: one event, three processing branches

Build a sample Spring Modulith e-commerce application containing `orders`, `notifications`, `loyalty`, and `analytics`.

**Business requirement:** when creating an order worth `550000 VND`, `orders` publishes one `OrderPlaced`. Notifications sends one confirmation, loyalty awards points by its own rules, and analytics records placed order value.

Follow these steps:

1. Create an immutable `OrderPlaced(eventId, orderId, customerId, totalAmount, currencyCode, occurredAt)` record in the `orders` module.
2. Use `@NamedInterface("events")` to expose the contract; restrict consumers to depend on `orders::events`.
3. In `OrderService.placeOrder`, save the order within a transaction and call `publishEvent` **once**.
4. Write three `@ApplicationModuleListener` methods across the three modules, each handling only its own module's task.
5. Test that the publisher emits exactly one event; test each consumer's logic and data independently.
6. Verify the three post-commit handlers do not execute when the order-creation transaction rolls back.
7. Simulate `loyalty` failing while `notifications` and `analytics` succeed; observe each consumer's separate status.
8. With a properly configured persistent/recoverable Event Publication Registry, recover the incomplete `loyalty` publication.
9. Replay the same `eventId`; verify each consumer still produces only one business side effect.
10. Track `eventId`, `listenerName`, processing duration, attempt count, and remaining incomplete publications.

**Extension exercise:** change the requirement so **points are awarded only after successful payment**. Do not make loyalty and payment both listen to `OrderPlaced` and use `@Order`; instead, define a `PaymentCaptured` fact published by `payments` and have loyalty listen to it. Explain why this is a domain-model change rather than merely a thread-configuration change.

**Self-check:** How does fan-out differ from a queue with competing consumers? Why does one event need separate per-listener processing state? Why does `@ApplicationModuleListener` not imply exactly-once? Must one failing consumer force other consumers to roll back? If a new subscriber is added after events were already emitted, does it automatically receive historical events?

**Remember:** Fan-out events in Spring Modulith allow **one business fact to trigger independent reactions across multiple modules**. The publisher knows only the event contract; each consumer owns its handler, transaction, and side effects. When applying post-commit processing, manage partial failures, use the Event Publication Registry when publication persistence is needed, enforce bounded retries, implement per-consumer idempotency, test failure scenarios, and maintain per-branch observability. Fan-out reduces coupling, yet it never replaces workflow orchestration when the domain requires ordering or mandatory outcomes.
