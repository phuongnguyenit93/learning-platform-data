# One Event, Multiple Listeners

## 1. Why can one event have multiple listeners?

In a **modular monolith**, multiple modules run inside a single Spring Boot application while keeping independent business boundaries. For example, once an order is confirmed, the system often needs to do several things:

- The `notifications` module sends a confirmation notification.
- The `reporting` module updates reporting data.
- The `loyalty` module records eligibility to award points.
- The `audit` module saves a business audit trail for incident investigation.

If `orders` calls those four services one by one, adding every new side task requires modifying the module that owns orders. `orders` also has to know about the receiving modules directly, causing the dependency graph to bloat and risking dependency cycles.

With **Spring Application Events**, `orders` simply publishes one business fact: `OrderConfirmed`. Each interested module registers its own listener for that event type. **One publish can trigger multiple listeners** without the publisher needing to know their names, count, or order.

~~~mermaid
flowchart LR
    C["Confirm order request"] --> O["orders"]
    O -->|"publishEvent"| E(["OrderConfirmed"])
    E --> N["notifications<br/>Send email"]
    E --> R["reporting<br/>Update projection"]
    E --> L["loyalty<br/>Record points"]
    E --> A["audit<br/>Save audit trail"]
~~~

This is the **fan-out** pattern: a single input event is distributed to multiple consumers with separate responsibilities. For the `SPRING_MODULITH_APPLICATION_EVENTS` module, fan-out reduces coupling between modules and clarifies the responsibilities of publishers, listeners, transactions, the Event Publication Registry, retries, and event delivery monitoring.

After this lesson, you should be able to explain why one event can have multiple listeners, distinguish execution order and timing per annotation, implement listeners for independent modules, and test scenarios where one listener succeeds while another fails.

## 2. Publisher and subscribers link via event type

Spring provides the `ApplicationEventPublisher` interface to publish events. Listeners subscribe to an event type that Spring can route to them; each listener can be a separate bean residing in a different module.

**The publisher does not call each listener directly.** When it calls:

~~~java
publisher.publishEvent(new OrderConfirmed(
        eventId, correlationId, orderId, occurredAt));
~~~

Spring dispatches the event to listeners matching the **event type** and their registration conditions. There is no need to call `notificationListener.on(event)`, `reportListener.on(event)`, or `loyaltyListener.on(event)` from the `orders` module.

However, runtime event delivery direction differs from **source-code dependency direction**:

~~~mermaid
flowchart TB
    N["notifications"] -->|"imports OrderConfirmed"| O["orders (event API)"]
    R["reporting"] -->|"imports OrderConfirmed"| O
    L["loyalty"] -->|"imports OrderConfirmed"| O
~~~

Each consumer **depends on the public event contract** of `orders`; `orders` does not need to import any consumer service or listener. This separation lets you add a new consumer without modifying order confirmation behavior, provided the event contract already carries sufficient information.

Multiple listeners for one event does **not** mean those listeners all modify the same database table or share the same responsibility. Each consumer should own its own data, transactions, and error handling. `notifications` can store email delivery state; `reporting` stores projections; `loyalty` stores a points ledger. Do not allow them to arbitrarily mutate `orders`'s internal entities or repositories.

## 3. Designing one event for multiple receivers

When multiple consumers read the same event, **the contract must stay stable and independent of any single listener**. Event names express a business fact, not a consumer action.

Good meaning:

~~~text
OrderConfirmed
    eventId
    correlationId
    orderId
    occurredAt
~~~

Do not name the event `SendOrderEmail` if reporting and loyalty also consume it: that name describes an email command rather than the outcome of confirming an order.

Example record in the `orders` module's public API:

~~~java
// com/example/shop/orders/OrderConfirmed.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID correlationId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
~~~

Key rules:

1. **Listeners receive the same logical event:** `eventId` identifies this `OrderConfirmed` and does not change just because more subscribers exist.
2. **`correlationId` links a workflow:** follow-up events emitted by listeners can inherit this ID while having their own `eventId`.
3. **Do not pass JPA entities:** post-commit listeners may no longer have the source persistence context; entities also leak the publisher's implementation.
4. **Do not cram consumer-specific data into the event:** before adding a field, verify it truly belongs in the public contract rather than serving just one custom report.
5. **Preserve backward readability:** if events are persisted for recovery, changing record/enum shapes must consider how incomplete publications are serialized and deserialized.

A record holding only immutable values prevents one consumer from mutating the event in memory before another consumer receives it. If a payload contains mutable objects, design them so they cannot be shared for arbitrary modification.

## 4. Example layout with three event-receiving modules

Suppose Spring Modulith discovers direct subpackages under `com.example.shop` as application modules:

~~~text
com.example.shop/
├── ShopApplication.java
├── orders/
│   ├── OrderConfirmed.java            # Public event API
│   └── internal/
│       ├── OrderEntity.java
│       ├── OrderRepository.java
│       └── OrderService.java          # Publisher
├── notifications/
│   └── internal/
│       ├── ConfirmationListener.java  # Listener 1
│       └── NotificationService.java
├── reporting/
│   └── internal/
│       ├── OrderReportListener.java   # Listener 2
│       └── OrderReportService.java
└── loyalty/
    └── internal/
        ├── LoyaltyListener.java       # Listener 3
        └── LoyaltyService.java
~~~

The `orders` module owns order confirmation. The publisher calls only the Spring API:

~~~java
// com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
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

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher events,
                        Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId, UUID correlationId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();

        if (order.isConfirmed()) {
            return; // State unchanged: do not publish a new event.
        }

        order.confirm(); // Checks business rules owned by orders.

        events.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                correlationId,
                order.getId(),
                Instant.now(clock)));
    }
}
~~~

`OrderEntity`, `OrderRepository`, and the `Clock` bean are illustrative components to be implemented and configured. In a real system, state checks and transitions must be concurrency-safe under simultaneous requests (for example, via optimistic locking).

**Notable point:** Nowhere in `OrderService` is there an import from `notifications`, `reporting`, or `loyalty`. A single `publishEvent(...)` call serves every registered consumer.

## 5. Three independent listeners for the same OrderConfirmed

For secondary tasks that should only start after the order commits, Spring Modulith provides `@ApplicationModuleListener`. This annotation combines post-commit processing, asynchronous execution (`@Async`), and a new transaction (`REQUIRES_NEW`); the application must configure appropriate async infrastructure and executors.

### 5.1. notifications sends confirmation

~~~java
// com/example/shop/notifications/internal/ConfirmationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ConfirmationListener {
    private final NotificationService notifications;

    ConfirmationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        notifications.sendConfirmationOnce(
                event.eventId(), event.orderId());
    }
}
~~~

`sendConfirmationOnce(...)` is an illustrative business contract. The implementation requires a proper duplicate-prevention mechanism; the method name **does not create an exactly-once guarantee on its own**.

### 5.2. reporting writes a projection

~~~java
// com/example/shop/reporting/internal/OrderReportListener.java
package com.example.shop.reporting.internal;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderReportListener {
    private final OrderReportService reports;

    OrderReportListener(OrderReportService reports) {
        this.reports = reports;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        reports.recordConfirmationOnce(
                event.eventId(), event.orderId(), event.occurredAt());
    }
}
~~~

`OrderReportService` writes to read or summary tables owned by `reporting`. There is no need to modify the `orders` table to update reports. Because the listener runs after commit and can lag, the projection may be **eventually consistent** relative to the source order data.

### 5.3. loyalty records reward eligibility

~~~java
// com/example/shop/loyalty/internal/LoyaltyListener.java
package com.example.shop.loyalty.internal;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class LoyaltyListener {
    private final LoyaltyService loyalty;

    LoyaltyListener(LoyaltyService loyalty) {
        this.loyalty = loyalty;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        loyalty.grantForConfirmedOrderOnce(
                event.orderId(), event.correlationId());
    }
}
~~~

`LoyaltyService` must manage its own ledger rules, transactions, idempotency, and concurrent updates to balances. If the same order may only be rewarded once, a unique constraint on `(orderId, rewardType)` is usually more suitable than relying solely on `eventId`.

**All three listeners receive `OrderConfirmed`**, yet share no repositories, state tables, or business responsibilities. Consumer implementations do not need to be exposed to `orders`.

## 6. Which listener runs first? Do they run in parallel?

Having multiple listeners for one event **does not automatically create a business-ordered processing chain**. Distinguish the mechanisms:

| Declaration style | Typical execution timing | Relationship to publisher | Ordering / concurrency |
| --- | --- | --- | --- |
| `@EventListener` | Immediately on publish under default multicaster config | Synchronous, potentially same transaction | `@Order` can be used for sync listeners, but do not turn it into business orchestration |
| `@TransactionalEventListener` | Defaults to `AFTER_COMMIT` | After the source transaction commits | Not automatically async; callback order must not create data dependencies |
| `@ApplicationModuleListener` | After commit | Asynchronous, new transaction | Listeners can run on different threads and finish in no fixed order |

For instance, `notifications` might finish before `reporting`, or `reporting` might succeed while `loyalty` is retrying. The system must not assume:

~~~text
OrderConfirmed
  -> notifications done
  -> reporting done
  -> loyalty done
~~~

In practice, fan-out usually expresses three **independent** reactions:

~~~mermaid
sequenceDiagram
    participant O as orders
    participant DB as Database
    participant N as notifications
    participant R as reporting
    participant L as loyalty
    O->>DB: Confirm order (transaction A)
    O->>DB: COMMIT A
    par Post-commit consumers
        DB-->>N: OrderConfirmed
        N->>N: Send confirmation
    and
        DB-->>R: OrderConfirmed
        R->>R: Write projection
    and
        DB-->>L: OrderConfirmed
        L->>L: Award points
    end
~~~

The diagram depicts branches that **can run independently**, not a promise that all three necessarily execute concurrently: actual concurrency depends on the executor, thread count, transaction manager, and runtime setup. Never rely on `@Order` to force completion order among async listeners.

If `notifications` **must wait for** the points-awarding result before sending an email, the relationship between those two steps is part of the business workflow. In that case, have `loyalty` publish `PointsGranted` after persisting the points, and have `notifications` listen to `PointsGranted`. Do not let `ConfirmationListener` assume `LoyaltyListener` always runs first.

## 7. Source transaction and the three consumer outcomes

When `OrderService.confirm(...)` publishes an event inside a transaction, there are two distinct moments: **publish** and **commit**. With `@ApplicationModuleListener`, listeners receive the event after the source transaction commits successfully.

Example outcomes:

| Source status | notifications | reporting | loyalty | Meaning |
| --- | --- | --- | --- | --- |
| `orders` transaction rolls back | Does not run after commit | Does not run after commit | Does not run after commit | Order was not confirmed successfully |
| `orders` transaction commits | Succeeds | Succeeds | Succeeds | All three effects completed |
| `orders` transaction commits | Succeeds | Fails | Succeeds | Order confirmed; only reporting needs recovery |
| `orders` transaction commits | Fails | Succeeds | Fails | Order confirmed; two consumers need error recovery |

One consumer failing **cannot roll back the committed `orders` transaction**. With asynchronous listeners in separate transactions, a `reporting` error should not force `notifications` to redo work that already succeeded.

With a **synchronous `@EventListener`**, the situation differs: an exception from a listener can propagate back to `publishEvent(...)` and roll back the source transaction. If one consumer sends an email before another listener throws an error, the sent email cannot be automatically rolled back by the database. Therefore, choose annotations according to business rules and desired consistency.

`@TransactionalEventListener(AFTER_COMMIT)` by default **does not execute** when an event is published outside an active transaction, unless `fallbackExecution = true` is set. `@ApplicationModuleListener` also builds on post-commit transaction semantics; the publisher must have a valid transaction if these listeners are expected to receive events as designed.

## 8. Event Publication Registry tracks each listener

Basic Spring Application Events dispatch in memory. If the JVM stops after the order commits but before an async listener executes, downstream work risks being lost.

Spring Modulith's **Event Publication Registry** records event delivery to tracked transactional listeners. With an appropriate persistent storage backend, **one event with multiple listeners can correspond to multiple publication records**: each record represents delivering **that event to one target listener**.

Conceptual model when `orders` publishes `OrderConfirmed(E-100)`:

| Logical event | Target listener | Publication status |
| --- | --- | --- |
| `E-100` | `ConfirmationListener` | Completed |
| `E-100` | `OrderReportListener` | Incomplete due to failure |
| `E-100` | `LoyaltyListener` | Completed |

`E-100` is **the same event**, not three new events. The registry tracks delivery progress per consumer so the system knows exactly **which record needs inspection or republication**.

~~~mermaid
flowchart TB
    E["OrderConfirmed / eventId=E-100"]
    E --> N["Publication: notifications"]
    E --> R["Publication: reporting"]
    E --> L["Publication: loyalty"]
    N --> NS["COMPLETED"]
    R --> RF["INCOMPLETE / FAILED"]
    L --> LS["COMPLETED"]
    RF --> REC["Recover reporting"]
~~~

To use a durable registry, the application must configure an appropriate storage implementation—such as JDBC/JPA, database/schema, and transaction manager. **Merely adding `@ApplicationModuleListener` does not guarantee a persistent publication store is configured.** Plain synchronous `@EventListener` methods should also not be assumed to receive the same transactional publication guarantees from the registry.

Typically, publications are registered in the source transaction when the event is published, then marked complete after the listener finishes successfully. Exact statuses, storage schema, and resubmission mechanisms depend on the Spring Modulith version and configured implementation.

**Do not assume all failed publications automatically retry forever.** Configure or enable the recovery mechanism appropriate for your version, or operate a suitable resubmission job. The registry helps identify incomplete work; it does not fix broken listener logic on its own.

## 9. When one listener fails, what happens to the other two?

Suppose `OrderConfirmed(E-100)` has committed. `notifications` sent the email and `loyalty` awarded points, while `reporting` failed due to a temporary database outage.

With post-commit fan-out:

1. The order remains in the confirmed state.
2. The email and reward points that succeeded are **not undone** simply because reporting failed.
3. The publication for `OrderReportListener` must be tracked; once recovered, the resubmission path can reprocess **that same event E-100**.
4. Consumers that already completed do not need to rerun just because another consumer failed, provided the recovery mechanism targets specific publications.
5. If a consumer is re-invoked due to a crash before completion was recorded, that consumer must still be **idempotent**.

Important: the Event Publication Registry **does not create an exactly-once guarantee for side effects**. For example, the email may be sent and the JVM stops before the registry marks `notifications`'s publication complete. On recovery, the listener may receive `E-100` again even though sending already occurred.

Design an appropriate idempotency key for each consumer:

| Consumer | Effect | Common deduplication key |
| --- | --- | --- |
| `notifications` | One confirmation notification per order | `(orderId, notificationType)` |
| `reporting` | One record of each event in the projection | `(eventId, projectionName)` |
| `loyalty` | One reward per order under policy | `(orderId, rewardType)` |

These keys are only patterns; if business rules allow sending multiple confirmations or granting multiple reward types for the same order, design keys around the **meaning of each side effect** rather than applying them mechanically.

Do not use `correlationId` alone for deduplication: multiple valid events in the same workflow can share a correlation ID. `eventId` identifies the logical event, while a business key determines which effect may truly happen only once.

## 10. Example: enforcing idempotency with a database

Suppose `reporting` must record each confirmation event exactly once. It can own its own projection/log table:

~~~sql
-- PostgreSQL example, inside a schema owned by reporting.
CREATE TABLE reporting.confirmed_order_events (
    event_id     UUID PRIMARY KEY,
    order_id     UUID NOT NULL,
    occurred_at  TIMESTAMPTZ NOT NULL
);

INSERT INTO reporting.confirmed_order_events
    (event_id, order_id, occurred_at)
VALUES
    (:eventId, :orderId, :occurredAt)
ON CONFLICT (event_id) DO NOTHING;
~~~

Only update aggregated metrics if that `INSERT` actually created a new row. **Marking the event and incrementing the aggregate must happen in the same transaction**, avoiding a state where the event is marked processed without updating the aggregate (or vice versa).

If the projection only stores one row per confirmed order, a unique key on `orderId` may make more sense. Decide based on whether an order can have multiple valid confirmations.

When multiple listeners receive an event, **each listener must manage idempotency independently for its own effect**. Never create a single application-wide `event_processed` flag marked by the first consumer; otherwise, the second consumer may falsely think it already finished and skip processing.

## 11. One event does not guarantee ordering across different events

Two requests might consecutively produce `OrderConfirmed(E1)` and `OrderCancelled(E2)`. Post-commit listeners may be scheduled differently. A projection processing E2 before E1 risks reverting to a confirmed state after the order was actually cancelled.

Therefore, listeners maintaining **latest state** need an ordering strategy in addition to idempotency:

- Carry `aggregateVersion` or a per-aggregate increasing sequence in the event, assigned when source data changes.
- When updating projections, accept only versions newer than the stored version using an atomic update or optimistic locking.
- If exact transition order is required, process sequentially per aggregate key or use controlled persistence/replay mechanisms.
- Do not rely on timestamps or listener completion order to infer guaranteed business order.

~~~text
Event E1: orderId=O-42, aggregateVersion=2, status=CONFIRMED
Event E2: orderId=O-42, aggregateVersion=3, status=CANCELLED

Projection is at version 3:
    receives E1 (version 2) -> ignore
    receives E2 (version 3) -> no change
~~~

One event with multiple listeners and multiple events for the same aggregate are **two different problems**: the first is independent fan-out; the second is temporal and version ordering.

## 12. When should you NOT use independent fan-out?

One event with multiple listeners fits secondary tasks that can execute independently. However, some workflows require a joint decision:

| Need | Suggested structure | Why |
| --- | --- | --- |
| Send email and update reports after order confirmation | Two listeners receiving `OrderConfirmed` | Two independent effects that tolerate deferred processing |
| Send email only after reward points are successfully granted | `loyalty` publishes `PointsGranted`; `notifications` listens to it | Accurately reflects the prerequisite |
| Confirm an order only when stock is sufficient and payment is approved | Synchronous API or explicitly orchestrated state workflow | Publisher needs results to make a business decision |
| Send a notification only after all three side tasks complete | Workflow coordinator tracking individual outcomes | Fan-out itself has no "all done" barrier |

If you need to know **all listeners finished**, never infer that from `publishEvent(...)` returning. Under async execution, the publisher typically finishes before consumers. The registry provides publication visibility, while a business workflow needing a barrier, timeout, or compensation must be explicitly designed; the registry does not turn fan-out into a workflow engine.

## 13. Testing one event with multiple listeners

Test **the publisher**, **each listener**, and **independence under delivery failures** separately.

### 13.1. Unit testing the publisher

In a unit test, mock `ApplicationEventPublisher` and capture the payload:

~~~java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

import com.example.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.context.ApplicationEventPublisher;

class OrderServiceTest {

    @Test
    void publishesOneEventForConfirmedOrder() {
        OrderRepository orders = mock(OrderRepository.class);
        OrderEntity order = mock(OrderEntity.class);
        ApplicationEventPublisher publisher =
                mock(ApplicationEventPublisher.class);
        Clock clock = Clock.fixed(
                Instant.parse("2026-02-03T04:05:06Z"), ZoneOffset.UTC);

        UUID orderId = UUID.randomUUID();
        UUID correlationId = UUID.randomUUID();
        when(orders.findById(orderId)).thenReturn(Optional.of(order));
        when(order.isConfirmed()).thenReturn(false);
        when(order.getId()).thenReturn(orderId);

        new OrderService(orders, publisher, clock)
                .confirm(orderId, correlationId);

        ArgumentCaptor<OrderConfirmed> captor =
                ArgumentCaptor.forClass(OrderConfirmed.class);
        verify(publisher, times(1)).publishEvent(captor.capture());
        assertThat(captor.getValue().orderId()).isEqualTo(orderId);
        assertThat(captor.getValue().correlationId())
                .isEqualTo(correlationId);
    }
}
~~~

This unit test only confirms the publisher **emits one event** with the expected data. It does not prove three listeners received it, because a mocked publisher does not dispatch events.

### 13.2. Integration testing multiple listeners

With a real Spring context and test database, cover these scenarios:

1. **Successful commit:** invoke `orders.confirm(...)` via the Spring bean, commit the source transaction, wait for all three consumers with a timeout, and assert notification, report, and loyalty points.
2. **Source rollback:** force `orders` to throw before commit. None of the three `AFTER_COMMIT` listeners may execute as if the order were confirmed.
3. **One consumer fails:** make reporting throw an exception while notifications and loyalty succeed. Verify that only reporting's publication remains incomplete in the configured registry.
4. **Recover reporting:** fix the failure and trigger your version's recovery/resubmit mechanism; verify only reporting reprocesses the original `OrderConfirmed`, without asking the publisher to emit a new event.
5. **Crash after side effect:** simulate redelivering the same event to notifications; verify idempotency prevents duplicate notifications.
6. **Out-of-order events:** feed `OrderCancelled` before `OrderConfirmed` to the projection and verify aggregate versioning prevents stale state overwrites if supported.

Note that tests annotated with `@Transactional` automatically roll back at the end and typically **do not trigger `AFTER_COMMIT`**. Structure tests so the source transaction genuinely commits, and because `@ApplicationModuleListener` is asynchronous, wait on conditions with a timeout rather than asserting immediately.

### 13.3. Checking module boundaries

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {

    @Test
    void modulesRespectTheirPublicApis() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` catches invalid module dependencies, dependency cycles, and internal API references within Spring Modulith's analysis scope. It does not replace publication, transaction, idempotency, or cross-schema SQL access tests.

## 14. Observing fan-out in production

When an event has three listeners, the question "**did the event succeed?**" cannot be answered with a single boolean from the publisher. Observe at least three groups of signals:

| Information | Purpose |
| --- | --- |
| `eventId` and `correlationId` | Locate the source event, publisher logs, and retry attempts |
| Listener/consumer name and publication status | See which subscribers finished and which are still failing |
| Processing duration, retry count, error, and publication age | Spot slow consumers, persistent failures, or congested executors |

Example consumer log:

~~~java
log.info("Processing OrderConfirmed eventId={} correlationId={} listener={}",
        event.eventId(), event.correlationId(), "reporting");
~~~

With async listeners, `MDC` or `ThreadLocal` values from the original HTTP thread are not guaranteed to carry over to the new thread. To correlate logs after commit and after restarts, put IDs inside the event and re-populate logging context in listeners or use appropriate propagation/instrumentation.

Do not use UUIDs like `eventId` or `correlationId` as metric labels for time series, as cardinality will explode. Use event name, listener name, status, and error category as metric tags, and look up specific IDs in logs or traces.

A helpful operational status view:

~~~text
OrderConfirmed eventId=E-100, orderId=O-42
  notifications: COMPLETED
  reporting:     INCOMPLETE (database timeout)
  loyalty:       COMPLETED

Action: inspect reporting error and resubmit reporting publication
~~~

This status summary is **illustrative**; it is not an official table schema or enum naming used by all Event Publication Registry backends.

## 15. Practice exercise: adding a consumer without modifying orders

Create a Spring Modulith system with `orders`, `notifications`, `reporting`, and `loyalty`. Confirming an order emits exactly one `OrderConfirmed`.

Requirements:

1. Write the `OrderConfirmed` record in `orders`'s API with `eventId`, `correlationId`, `orderId`, and `occurredAt`.
2. Write `OrderService.confirm(...)` with `@Transactional`; validate the state transition before publishing.
3. Create three `@ApplicationModuleListener` beans in the three receiving modules, all consuming the same event while writing to their own data stores.
4. Choose an idempotency key for each consumer; explain why a single shared `processed` flag must not be used for all three.
5. Configure a persistent Event Publication Registry and observe three publications for one event when using tracked listeners.
6. Intentionally fail `reporting`, verify the other two consumers still succeed and the order remains confirmed.
7. Recover reporting through the configured retry/resubmit path, preserving the original `eventId` and ensuring the projection does not record duplicates.
8. Run `ApplicationModules.verify()` and confirm `orders` imports no consumer implementations.

**Self-assessment questions:**

- Are three listeners receiving a single `OrderConfirmed` receiving three different events?
- If reporting fails after commit, should you re-invoke `OrderService.confirm(...)` to emit a new event?
- Why should `@Order` not be used to guarantee completion order of async listeners?
- If notifications sends an email and the JVM stops before marking completion, what prevents sending the email again on resubmission?
- If notification may only run after loyalty succeeds in awarding points, how should you change event types or workflow design?

## 16. Key takeaways

**One event, multiple listeners** is the pattern for fanning out a business fact to multiple independent modules. The publisher only knows `ApplicationEventPublisher` and events in its public API; consumers know the event type while owning their own data and behavior. The number of consumers can grow without adding direct calls from the publishing module.

In Spring Modulith, `@ApplicationModuleListener` fits post-commit side tasks because it runs asynchronously in a new transaction. However, multiple listeners **do not create a fixed completion order or guarantee all succeed together**. When reliability matters, configure a persistent Event Publication Registry, monitor publications per consumer, and design controlled retries and per-listener idempotency. When steps depend on each other's outcomes, use chained events or an explicit stateful orchestration workflow.

**Official references:**

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
