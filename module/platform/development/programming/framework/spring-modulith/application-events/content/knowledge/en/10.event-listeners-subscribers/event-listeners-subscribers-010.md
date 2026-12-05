# Naming Handlers in Spring Modulith Application Events

## 1. Why do handler names matter?

In a **modular monolith**, the `order` module might publish `OrderPlaced` while several other modules decide how to react: `inventory` reserves stock, `notification` announces order receipt, and `analytics` records metrics. Event-receiving class and method names are the first place developers look to learn **who reacts to which event and what action they perform**.

This lesson belongs to the **Listeners and subscribers** chapter, topic **Naming handlers**, within **SPRING_MODULITH_APPLICATION_EVENTS**. The module's goal is organizing cross-module communication in Spring Modulith with application events to reduce coupling, preserve business boundaries, and ensure reliable delivery with publishers, post-commit listeners, the Event Publication Registry, retries, testing, and observability.

Names like `EventHandler`, `process()`, `doWork()`, or `onEvent()` are far too vague once a project has dozens of consumers. Conversely, a purely technical name like `AsyncTransactionAfterCommitEventListener` describes how it executes rather than its business purpose. **Good names highlight the behavior, event context, and ownership**, while annotations and configuration specify the execution mechanics.

After this lesson, you will be able to:

1. Distinguish names of **events**, **listeners/subscribers**, **handler methods**, and **domain/application services**.
2. Choose a consistent naming convention across classes, methods, packages, and tests.
3. Name handlers after behaviors without confusing "already happened" events with "please execute" commands.
4. Design multiple handlers for the same event while keeping each module's responsibility clear.
5. Assess the impact of renaming a handler on operations, logs, the registry, retries, and tests.

## 2. Distinguishing concepts that often get similar names

| Component | Role | Example name |
| --- | --- | --- |
| **Event type** | Announces a business fact that occurred | `OrderPlaced`, `PaymentCaptured` |
| **Publisher** | Emits the event after performing its own module's business work | `CheckoutService.placeOrder(...)` |
| **Listener/subscriber class** | Receives one or more event types and bridges them to a use case in the owning module | `ReserveStockWhenOrderPlaced` |
| **Handler method** | Annotated entry point invoked when an event arrives | `on(OrderPlaced event)` |
| **Application/domain service** | Executes module rules, transactions, and data updates | `StockReservationService.reserveOnce(...)` |
| **Listener target / operational identifier** | Execution target used in publication tracking depending on configuration | Depends on the actual listener class and method |

In Spring, `listener`, `subscriber`, and `handler` are often used interchangeably, yet **they do not mandate three separate annotations**. Spring offers `@EventListener` and `@TransactionalEventListener`, while Spring Modulith provides `@ApplicationModuleListener`; an annotated handler method receives events under the corresponding semantics.

Standardize on one term per codebase. For example, name event-adapter classes `...Listener` across the project while keeping business verbs in application services—or name classes by behavior like `ReserveStockWhenOrderPlaced` with `on(...)` as the entry point. Both approaches work well when documentation and package structure clarify roles.

**Important:** An event is a **past-tense fact**; a handler expresses **a consumer's reaction**; an internal service expresses **a business capability owned by the consumer**.

## 3. Recommended rule: name reflects "behavior when an event occurs"

Two naming patterns work well—pick one primary pattern for your project:

| Pattern | Example | Strength | Note |
| --- | --- | --- | --- |
| `<Action>When<Event>` | `ReserveStockWhenOrderPlaced` | Immediately shows **action and cause** | Names can grow long if the event name is long |
| `<Event><BusinessContext>Listener` | `OrderPlacedInventoryListener` | Easy to search by event and cleanly separates consumers | Must inspect the method to see the concrete action |

Illustrative example:

```text
order.OrderPlaced
    ├── inventory.internal.ReserveStockWhenOrderPlaced
    ├── notification.internal.SendOrderReceiptWhenOrderPlaced
    └── analytics.internal.RecordOrderMetricWhenOrderPlaced
```

Here `OrderPlaced` carries the same meaning for every consumer. `inventory` reserves stock; `notification` sends an **order-received receipt**, never falsely claiming "payment or shipment is confirmed". Handler names must accurately reflect what the consumer is authorized to do.

Sample convention:

```text
Event:           OrderPlaced
Handler class:   ReserveStockWhenOrderPlaced
Handler method:  on(OrderPlaced event)
Domain service:  StockReservationService.reserveOnce(...)
Package:         com.example.shop.inventory.internal
```

An alternative option:

```text
Handler class:   OrderPlacedInventoryListener
Handler method:  reserveStock(OrderPlaced event)
```

There is no need to cram both `Listener` and `Handler` into every name like `OrderPlacedEventListenerHandler`. Dropping redundant words keeps names concise and searchable.

### 3.1. Prefer business behavior over technical details

| Vague or misleading name | Better candidate | Reason |
| --- | --- | --- |
| `GenericEventHandler` | `ReserveStockWhenOrderPlaced` | Identifies both the event and the behavior |
| `ProcessOrderEventListener` | `SendOrderReceiptWhenOrderPlaced` | Avoids the overly broad word `process` |
| `AsyncOrderEventHandler` | `OrderPlacedInventoryListener` | Put async in annotations/config rather than obscuring business intent |
| `OrderPlacedListener1` | `RecordOrderMetricWhenOrderPlaced` | Split listeners by responsibility rather than numbering them |
| `UpdateEverythingOnOrderPlaced` | Independent listeners per use case | Avoids god classes doing too much |
| `SendOrderConfirmedEmailOnOrderPlaced` | `SendOrderReceiptWhenOrderPlaced` | Never claim an order is confirmed when the event only means placed |
| `OrderRepositoryListener` | `ReserveStockWhenOrderPlaced` | An event adapter is not a repository |

Words like `handle`, `on`, or `process` are not strictly forbidden. They work nicely as **short method names inside a clearly named class**. What matters is whether **class + method + package together** clearly communicate responsibility to readers.

## 4. Event names and handler names must not be conflated

Events are usually past-tense because they describe something that **already happened**; handlers name a **reaction**. Accordingly, avoid:

- `CreateOrderEvent`: sounds like a command ("create an order") rather than a fact; consider `OrderPlaced`.
- `ReserveStockEvent`: ambiguous between a reservation request and completed reservation; distinguish `ReserveStock` (command) from `StockReserved` (event).
- `StockReservedListener` handling `OrderPlaced`: the class name misstates which event type the listener subscribes to.
- `ConfirmPaymentOnOrderPlaced`: implies confirming payment solely because an order was placed; usually wrong domain semantics.

An event chain can carry distinct semantics:

```mermaid
flowchart TD
    A["OrderPlaced (placed)"] --> B["Inventory reserves stock"]
    B --> C{"Outcome"}
    C -->|In stock| D["StockReserved (reserved)"]
    C -->|Out of stock| E["StockReservationRejected (rejected)"]
```

When `inventory` owns the reservation decision, `ReserveStockWhenOrderPlaced` expresses the action it takes. If it later emits `StockReserved`, that event name expresses a **completed business outcome** and must not substitute for `ReserveStock` before the reservation is persisted.

Spring Modulith boundary note: `inventory` imports the public event type of `order`; the publisher does not know listeners exist. If both modules import events from each other, a **static circular dependency** still forms even when communicating via events. Good naming cannot fix inverted dependencies; design proper contracts and coordination modules.

## 5. Class, method, and package names should reinforce each other

For `com.example.shop`, a clean structure looks like:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderPlaced.java                        # Public event contract
│   └── internal/
│       ├── CheckoutService.java                # Publisher
│       └── OrderRepository.java
├── inventory/
│   └── internal/
│       ├── ReserveStockWhenOrderPlaced.java    # Listener adapter
│       ├── StockReservationService.java        # Business use case
│       └── ReservationRepository.java
├── notification/
│   └── internal/
│       ├── SendOrderReceiptWhenOrderPlaced.java
│       └── NotificationService.java
└── analytics/
    └── internal/
        └── RecordOrderMetricWhenOrderPlaced.java
```

Under Spring Modulith's default discovery structure, packages directly under the application package are **application modules**, while subpackages like `internal` hold implementation details. `order.OrderPlaced` lives in the public API; listeners in `inventory` never import `order.internal` directly.

### 5.1. When the method can simply be named `on`

```java
@Component
class ReserveStockWhenOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Calls inventory's stock-reservation use case.
    }
}
```

The combination of `ReserveStockWhenOrderPlaced` and `on(OrderPlaced event)` is crystal clear. With one listener per class, `on(...)` is concise and easy to scan. If the class is named `OrderPlacedInventoryListener`, naming the method `reserveStock(...)` adds helpful detail.

### 5.2. When the method should name the event

```java
@Component
class InventoryEventListeners {

    @ApplicationModuleListener
    void onOrderPlaced(OrderPlaced event) {
        // Create reservation.
    }

    @ApplicationModuleListener
    void onOrderCancelled(OrderCancelled event) {
        // Release reservation if business rules allow.
    }
}
```

This snippet illustrates **naming conventions** only; `OrderCancelled` is an assumed public event of `order`. When one class handles multiple event types, `onOrderPlaced` and `onOrderCancelled` distinguish entry points in logs and code reviews. However, grouping multiple listeners into one class becomes harder to maintain if handlers have different responsibilities or failure lifecycles. Splitting into `ReserveStockWhenOrderPlaced` and `ReleaseReservationWhenOrderCancelled` is then cleaner.

### 5.3. Avoid repeating excessive context in names

The `inventory.internal` package already indicates which module owns the behavior. A name like `InventoryOrderPlacedInventoryStockReservationEventListenerHandler` is bloated without adding clarity over `ReserveStockWhenOrderPlaced`.

Avoid renaming styles by personal preference whenever touching new code: consistency within each module and across the codebase usually matters more than picking a "perfect naming syntax".

## 6. End-to-end example: event, publisher, and two independent handlers

Suppose `order` accepts an order and stores `PENDING_STOCK`; `inventory` attempts to reserve stock, while `notification` sends an **order-received** notice. The publisher need not know which listener classes exist. The following example shows how class and method names communicate business ownership cleanly.

### 6.1. Public event contract owned by order

```java
// com/example/shop/order/OrderPlaced.java
package com.example.shop.order;

import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        List<Line> lines
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
        lines = List.copyOf(Objects.requireNonNull(lines, "lines"));
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain lines");
        }
    }

    public record Line(UUID skuId, int quantity) {
        public Line {
            Objects.requireNonNull(skuId, "skuId");
            if (quantity <= 0) {
                throw new IllegalArgumentException("Quantity must be positive");
            }
        }
    }
}
```

`OrderPlaced` belongs to `order`'s public API and states **the fact that an order was accepted**. `eventId` identifies the event, `orderId` identifies the order, `occurredAt` captures business time, and `lines` provides a line-item snapshot for consumers. None of these types expose internal JPA entities.

### 6.2. Publisher named after order's use case

```java
// Excerpt from com.example.shop.order.internal.PlaceOrderService
@Transactional
public UUID place(PlaceOrderCommand command) {
    Order order = Order.placePendingStock(command);
    orders.save(order);

    var lines = order.lines().stream()
            .map(line -> new OrderPlaced.Line(
                    line.skuId(), line.quantity()))
            .toList();

    publisher.publishEvent(new OrderPlaced(
            UUID.randomUUID(), order.id(), clock.instant(), lines
    ));
    return order.id();
}
```

`Order`, `PlaceOrderCommand`, `orders`, `publisher`, and `clock` are illustrative application components; `publisher` has type `ApplicationEventPublisher` and `clock` is an injected `java.time.Clock`. The name `PlaceOrderService.place(...)` reflects **an action owned by order**, never `DispatchOrderPlacedToInventoryService`. The publisher must not know the list of listeners.

### 6.3. Inventory names its handler after stock reservation

```java
// com/example/shop/inventory/internal/ReserveStockWhenOrderPlaced.java
package com.example.shop.inventory.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReserveStockWhenOrderPlaced {

    private final StockReservationService reservations;

    ReserveStockWhenOrderPlaced(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        var items = event.lines().stream()
                .map(line -> new ReservationItem(
                        line.skuId(), line.quantity()))
                .toList();

        reservations.reserveOnce(
                event.eventId(), event.orderId(), items
        );
    }
}
```

`ReservationItem` and `StockReservationService` are **inventory-internal** types defined by the application. The listener translates event data into the module's use case; `reserveOnce` owns inventory policy, transactions, idempotency, and outcomes. The class name clearly states reserving stock when an order is placed; `on` is purely the adapter entry point.

A name like `OrderStockManager` misleads readers into thinking the listener holds all inventory logic. In a well-bounded design, core behavior lives in the owning module's `StockReservationService`.

### 6.4. Notification names its handler accurately for the business fact

```java
// com/example/shop/notification/internal/SendOrderReceiptWhenOrderPlaced.java
package com.example.shop.notification.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class SendOrderReceiptWhenOrderPlaced {

    private final NotificationService notifications;

    SendOrderReceiptWhenOrderPlaced(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        notifications.sendOrderReceivedOnce(
                event.eventId(), event.orderId()
        );
    }
}
```

`NotificationService` is defined by `notification`. `SendOrderReceiptWhenOrderPlaced` conveys sending an **order-received** notice, without claiming the order has reserved stock or been paid. To email confirmation of stock reservation, react to the corresponding business fact rather than misusing `OrderPlaced`.

### 6.5. Reading responsibilities from the flow

```mermaid
flowchart LR
    P["PlaceOrderService.place"] --> E["OrderPlaced"]
    E --> I["ReserveStockWhenOrderPlaced"]
    E --> N["SendOrderReceiptWhenOrderPlaced"]
    I --> IS["StockReservationService.reserveOnce"]
    N --> NS["NotificationService.sendOrderReceivedOnce"]
```

This shows the runtime event flow. In terms of **Java dependencies**, listeners in `inventory` and `notification` import the public event from `order`, while `order` imports no listener implementations. Class names reveal responsibilities, though architecture must still be verified against actual dependencies.

## 7. When one event has multiple handlers

Each handler should have **one business purpose that can be tested and recovered independently**, even when all subscribe to the same event type.

| Event received | Owning module | Class name | Responsibility |
| --- | --- | --- | --- |
| `OrderPlaced` | `inventory` | `ReserveStockWhenOrderPlaced` | Reserve stock |
| `OrderPlaced` | `notification` | `SendOrderReceiptWhenOrderPlaced` | Send receipt acknowledgment |
| `OrderPlaced` | `analytics` | `RecordOrderMetricWhenOrderPlaced` | Update statistics |
| `PaymentCaptured` | `accounting` | `RecordRevenueWhenPaymentCaptured` | Record accounting entries |
| `OrderCancelled` | `inventory` | `ReleaseReservationWhenOrderCancelled` | Release valid reservations |
| `ShipmentDispatched` | `notification` | `NotifyCustomerWhenShipmentDispatched` | Send shipping notification |

Design to avoid when steps belong to different modules:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    reserveStock(event);
    sendEmail(event);
    recordAnalytics(event);
}
```

An email failure could cause **the entire callback** to rerun, risking double-reserving stock and double-counting analytics. When behaviors have separate transaction and retry policies, split them into independent, cleanly named listeners. Within **one use case and one internal transaction**, a service may still perform multiple steps to protect invariants; the split criterion is responsibility and recoverability, not line count.

## 8. Annotations determine execution, not class names

Spring and Spring Modulith offer multiple invocation mechanisms:

| Registration style | Typical characteristics | Naming pitfall |
| --- | --- | --- |
| `@EventListener` | Synchronous with publish call by default unless async is configured separately | Putting `Async` in the name when it still runs synchronously misleads readers |
| `@TransactionalEventListener` | Triggered by transaction phase; defaults to `AFTER_COMMIT` | Do not infer the callback runs on another thread |
| `@ApplicationModuleListener` | Post-commit async transactional listener, typically with a dedicated transaction | Do not infer `publishEvent` means every handler already succeeded |

Example with a synchronous internal event:

```java
@Component
class RefreshReadModelOnOrderPlaced {

    @EventListener
    void on(OrderPlaced event) {
        // Follows @EventListener semantics and active configuration.
    }
}
```

Example with Spring Modulith:

```java
@Component
class ReserveStockWhenOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Post-commit processing per annotation semantics.
    }
}
```

These two snippets illustrate **registration styles**, not two classes coexisting in one package with overlapping roles. Once annotations declare execution semantics, there is no reason to name every class `AsyncAfterCommitTransactional...`. Technical prefixes describe infrastructure and go stale when configuration changes, whereas business-behavior names endure.

Using `Listener`, `Subscriber`, or `Handler` in class names is a team language convention; you never need three separate classes for the same task. Pick one consistent convention and review against actual semantics.

## 9. Handler names go hand-in-hand with idempotency and failure policies

A name like `ReserveStockWhenOrderPlaced` sets an expectation: the handler must **drive stock reservation to a clear business state**. With post-commit async execution, work can fail and rerun. Handler names cannot replace idempotency or failure reporting rules.

**Principle:** Name the adapter after "on which event, perform what reaction"; keep durability policies inside the owning module's business logic:

```text
Adapter:
  ReserveStockWhenOrderPlaced.on(event)

Inventory use case:
  StockReservationService.reserveOnce(eventId, orderId, items)

Invariant:
  For the same business key (orderId, reservationPurpose),
  stock must never be reserved twice.
```

In production implementations, checking `existsByOrderId(...)` then calling `save(...)` is **insufficient** against two concurrent retries. Enforce transactions, unique constraints, and appropriate locking or version checks to protect stock counts.

### 9.1. Technical errors and business outcomes must differ

- **Recoverable technical errors:** database unreachable, transaction rollback, or infrastructure interruption. Listeners must surface the error rather than swallowing exceptions and returning as if successful.
- **Valid but negative business outcomes:** e.g., insufficient stock. `inventory` can persist the rejection and let the callback finish normally, because the request was **processed per business rules** even though no stock was reserved.
- **External actions:** sending email or calling a payment gateway may succeed while completion recording fails. Retries must pass through corresponding deduplication/outbox/reconciliation logic.

Example **to avoid** for technical errors requiring retry:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        reservations.reserveOnce(event.eventId(), event.orderId(), items);
    } catch (RuntimeException failure) {
        log.error("Reservation failed", failure);
        // Not rethrowing: the callback may be treated as completed.
    }
}
```

This is **pseudocode** illustrating why swallowing exceptions is dangerous; `items` and `log` are assumed placeholders. For infrastructure-tracked listeners, returning normally can mark a publication complete even though the business task failed.

### 9.2. A "right" name with the "wrong" implementation

`SendOrderReceiptWhenOrderPlaced` has little value if the implementation emails a **shipping confirmation**. Names, event contracts, side-effect content, and tests must align.

The same happens if `ReserveStockWhenOrderPlaced` only puts a reservation request onto an in-memory task and returns immediately. In that case, callback completion only means **work was scheduled**, not **stock was reserved**. When intentionally staging work, name the handler and contract after **durable request recording**—such as `EnqueueStockReservationWhenOrderPlaced`—paired with an outbox and dedicated processing lifecycle.

## 10. Renaming handlers and the Event Publication Registry

When a project enables the **Event Publication Registry** with appropriate storage, Spring Modulith tracks publications for each transactional listener and records completions. Incomplete publications may need recovery after bug fixes or new deployments.

Consequently, renaming a handler **is not always purely cosmetic**. Depending on the version and target-listener identification mechanism, class/method names or derived identifiers can relate to stored publication records. Deploying a new release while incomplete publications exist—and simultaneously renaming classes/methods or moving packages—can affect how old publications map back to listeners for reprocessing.

Before refactoring:

```text
com.example.shop.inventory.internal.OrderPlacedListener.on(OrderPlaced)
```

After refactoring:

```text
com.example.shop.inventory.internal.ReserveStockWhenOrderPlaced.on(OrderPlaced)
```

Both names represent the same responsibility, yet **do not assume old publications automatically migrate to the new listener**. Check how your Spring Modulith version stores target identifiers and handles replay.

### Checklist before renaming or moving a handler

1. Determine whether the application enables the registry, which storage backend it uses, and whether incomplete publications exist.
2. Check how your actual library version identifies target listeners instead of guessing from SQL column names.
3. Assess backlogged publications before deployment and plan how to handle them safely.
4. Check whether logs, metrics, alerts, and dashboards group by the old class or method name.
5. Keep **the business event contract unchanged** and verify replay idempotency; never emit a new event just because you renamed a handler.
6. Run integration tests for publications created by the old version and recovered by the new version if your system requires upgrade continuity.

This is a key point in the **publication lifecycle**: a compiler-safe refactor is not automatically safe against persisted event-processing state in the database. Never claim method names are always the registry key in every version; **verify against your actual version**.

## 11. Naming logs, metrics, and tests around handlers

Clear handler names are vital for operating asynchronous systems. When an event has three consumers, a log saying `OrderPlaced failed` fails to show whether failure happened during reservation, notification, or analytics.

### 11.1. Logs with identifiers and outcomes

Conceptual structured log example:

```text
eventType=OrderPlaced
eventId=6a02e29c-f89f-4b35-a63c-9419ff0c054b
orderId=c2c87638-cee9-4d6c-a35a-651c2f9c390a
handler=inventory.ReserveStockWhenOrderPlaced
outcome=RETRYABLE_FAILURE
cause=DATABASE_TIMEOUT
```

Combine these attributes:

| Attribute | Purpose |
| --- | --- |
| `eventType` | Identifies the event from the publishing module |
| `eventId`, `aggregateId` | Tracks one event and business entity across attempts |
| `handler`/`listener` | Pinpoints the exact consumer handling the task |
| `outcome` | Distinguishes `SUCCESS`, `BUSINESS_REJECTED`, `RETRYABLE_FAILURE` |
| `attempt` if tracked | Distinguishes attempts for the same publication |
| `duration` | Measures per-handler execution latency |

Class names help locate code, yet **never use a class name as a sole business identifier**. It can change during refactors. `eventId` and business keys enforce idempotency; `handler` is a deployment-dependent routing and observability attribute.

### 11.2. Metric names should be more stable than class names

Conceptual metric example:

```text
application_event_handler_total{
  event_type="OrderPlaced",
  consumer_module="inventory",
  operation="reserve_stock",
  outcome="success"
}
```

This is an **application-defined metric convention**, not a mandatory default metric from Spring Modulith. Avoid high-cardinality fields like `eventId` or `orderId` in metric labels: a metric with millions of label values exhausts memory and degrades dashboards. Individual IDs belong in logs and traces.

### 11.3. Test names reflect behavior, not just annotations

| Weak test name | Behavior-driven test name |
| --- | --- |
| `testListener()` | `reservesStockWhenOrderPlaced()` |
| `testEvent()` | `doesNotReserveStockTwiceForSameOrder()` |
| `testFailure()` | `leavesPublicationIncompleteWhenReservationFails()` |
| `testEmail()` | `sendsOrderReceiptNotShippingConfirmation()` |
| `testRollback()` | `doesNotHandleOrderPlacedAfterSourceRollback()` |

You do not need to copy the handler method name verbatim into every test. Each test should state **one behavioral guarantee**: reacting to the right event, preserving invariants, handling failures, or coordinating transactions.

## 12. Testing handler names and execution contracts

Good names must be backed by tests, not just code reviews. Suitable test layers include:

1. **Adapter unit test:** invoke `ReserveStockWhenOrderPlaced.on(event)` and verify the service receives the expected `eventId`, `orderId`, and line items. This does not prove post-commit execution.
2. **Business unit/integration test:** `StockReservationService.reserveOnce(...)` given the same business key twice still leaves one reservation; test concurrency against a real database when relying on unique constraints or locking.
3. **Spring integration test:** publish an event inside a transaction, commit, wait for listener completion, and check results; rollback must not trigger post-commit tasks as if succeeded.
4. **Failure/retry test:** listener throws a technical error, publication remains incomplete if registry is configured, and recovery reruns without duplicating side effects.
5. **Architecture test:** verify handlers in `inventory.internal` use only `order`'s public API and never touch `order.internal`.

Module boundary verification example:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void applicationModulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is the assumed `@SpringBootApplication` class in root package `com.example.shop`. `verify()` detects circular dependencies and internal implementation references according to Spring Modulith's model; it does **not** verify all event semantics or whether a handler name accurately reflects business logic.

### Testing a handler with a concrete event

```java
// Example adapter mapping test; class/service names are application-defined.
@Test
void forwardsOrderLinesToReservationUseCase() {
    var event = new OrderPlaced(
            UUID.randomUUID(),
            UUID.randomUUID(),
            Instant.parse("2026-11-25T08:00:00Z"),
            List.of(new OrderPlaced.Line(UUID.randomUUID(), 2))
    );

    var listener = new ReserveStockWhenOrderPlaced(reservations);
    listener.on(event);

    verify(reservations).reserveOnce(
            eq(event.eventId()),
            eq(event.orderId()),
            anyList()
    );
}
```

This snippet illustrates JUnit/Mockito; imports for `UUID`, `Instant`, `List`, `verify`, `eq`, `anyList`, and mock fixture `reservations` are omitted. It verifies **the adapter maps data correctly**, not whether Spring registered the listener, post-commit behavior, the registry, or transactions. Write separate integration tests for those contracts.

In async tests, avoid asserting success solely after a fixed `Thread.sleep(...)`. Wait on conditions with a timeout and assert business outcomes; rollback tests need transactions that genuinely commit or roll back at the right time.

## 13. Review checklist when creating or renaming handlers

Before merging a new handler, reviewers can use this table:

| Question | If the answer is "no" |
| --- | --- |
| Does the event name accurately express a business fact that occurred? | Revisit event/command semantics and the public contract |
| Does the handler name state **what** the consumer does when the event occurs? | Rename `GenericHandler` or `ProcessEvent` to a concrete behavioral name |
| Does the package show **which module owns** the task? | Move the listener to the responsible module or redesign modules |
| Do method and class names complement each other without useless repetition? | Pick `<Action>When<Event>` + `on`, or `<Event><Context>Listener` + behavioral method |
| Does the behavior truly belong to the consumer's domain? | Move rules back to the owning service/module |
| Does a single handler have a consistent transaction/retry policy? | Split when independent tasks need separate recovery |
| Does the name assert an outcome that has not happened yet? | Distinguish `OrderPlaced`, `StockReserved`, and `OrderConfirmed` |
| Are idempotency criteria defined for side effects? | Add business keys, transactions, and duplicate-handling tests |
| Could renaming affect incomplete publications? | Check registry/target identifiers and migration plans |
| Can logs, metrics, and tests locate the right handler? | Add event IDs, consumer, operation, outcome, and behavior-driven tests |

### Four-step naming workflow

```mermaid
flowchart TD
    A["Which event occurred?"] --> B["Which module reacts?"]
    B --> C["What is the concrete business behavior?"]
    C --> D{"Class dedicated to one event?"}
    D -->|Yes| E["<Action>When<Event> + on(event)"]
    D -->|No| F["<Context>EventListeners + on<Event>(event)"]
    E --> G["Check responsibilities, retries, and tests"]
    F --> G
```

This diagram shows a **suggested naming workflow**, not a mandatory Spring Modulith rule. When multiple distinct events feed one use case, you may name the class after the use case and name methods after each event. What matters is that **class + method + package + event type** leave no ambiguity.

## 14. Practice exercises

**Scenario:** An application has `order`, `inventory`, `payment`, `notification`, and `analytics` modules. When `OrderPlaced` is published, the system must reserve stock, send an order-received notice, and record metrics. When `PaymentCaptured` is published, it records successful payment and sends a receipt, potentially updating workflow state after commit.

### Exercise 1 — Renaming unclear handlers

Evaluate these names:

```text
GenericListener.onEvent(OrderPlaced)
OrderEventHandler.run(OrderPlaced)
AsyncHandler.handle(OrderPlaced)
OrderConfirmedEmailListener.on(OrderPlaced)
PaymentService.on(PaymentCaptured)
```

For each case, identify the owning module and true behavior, then propose better class/method names. For example, `OrderConfirmedEmailListener` is **semantically wrong** if `OrderPlaced` only means "received". A proper alternative is `notification.internal.SendOrderReceiptWhenOrderPlaced.on`.

### Exercise 2 — One event, three listeners

Given three classes:

```text
inventory.internal.ReserveStockWhenOrderPlaced
notification.internal.SendOrderReceiptWhenOrderPlaced
analytics.internal.RecordOrderMetricWhenOrderPlaced
```

Each class has exactly one `@ApplicationModuleListener void on(OrderPlaced event)` method. Sketch the Java dependency direction and explain why the publisher in `order` does not need to know those class names. Propose the internal use cases each adapter calls along with idempotency keys for each side effect.

### Exercise 3 — Naming when a result event is emitted

After reserving stock successfully, `inventory` produces a new fact: `StockReserved`. Name an appropriate handler to email a successful stock-reservation notice. Distinguish clearly:

- Business event name: `StockReserved`.
- Reaction name in `notification`, e.g., `SendStockReservedNoticeWhenStockReserved`.
- Sending use case name, e.g., `NotificationService.sendStockReservationNoticeOnce(...)`.

If `order` also needs to react to `StockReserved`, check the **import graph**: `inventory` already importing `order`'s `OrderPlaced` creates a static cycle if `order` imports `inventory`'s `StockReserved`. A coordinator module or redesigned contracts may be required; **handler naming alone cannot eliminate dependency cycles**.

### Exercise 4 — Refactoring with incomplete publications

Suppose the registry still holds publications targeting `inventory.internal.OrderPlacedListener.on`. You want to rename the class to `ReserveStockWhenOrderPlaced`. List how to inspect listener identifiers in the registry, handle incomplete publications, and verify after deployment. Never assume every Spring Modulith version maps old names to new names automatically.

### Exercise 5 — Testing behavior, not just names

Write tests fulfilling:

1. `forwardsOrderLinesToReservationUseCase`: listener maps line items from the event accurately.
2. `doesNotReserveStockTwiceForSameOrder`: processing the same business key twice leaves one reservation.
3. `doesNotSendShippingConfirmationOnOrderPlaced`: notification states order received, not shipped.
4. `doesNotCompletePublicationWhenTechnicalFailureOccurs`: with an appropriate registry, technical failures do not become fake completions.
5. `applicationModulesRespectBoundaries`: `ApplicationModules.of(ShopApplication.class).verify()` has no cycles or invalid internal imports.

**Self-assessment:** Without reading the method body, can a developer look at a handler's name and tell which event triggers it, which module owns it, and what specific task it performs? During failures or retries, can operators locate the right listener and explain its side effects? If the answer is "yes", the name serves development and operations well.

## 15. Key takeaways

- Name **events** after facts that occurred (`OrderPlaced`); name **handlers** after reactions owned by consumers (`ReserveStockWhenOrderPlaced`).
- You can use `<Action>When<Event>` with `on(event)`, or `<Event><Context>Listener` with a behavior-named method. Pick **one consistent convention** rather than mixing arbitrarily.
- `@ApplicationModuleListener`, `@TransactionalEventListener`, and `@EventListener` carry different execution semantics; **class names never replace annotations**.
- Handler names must match business reality: receiving `OrderPlaced` does not mean stock is reserved, paid, or shipped.
- Each module owns its rules and side effects; publishers never import listeners and handlers never read or write another module's internal repositories directly.
- When retries are needed, handlers and services must support idempotency. Swallowing errors or returning before work is secured easily causes publications to be falsely marked complete.
- Refactoring class/method names can affect recovery of backlogged publications depending on the registry and version; verify before deploying.
- Maintain logs, metrics, behavioral tests, and `ApplicationModules.verify()` to keep names, responsibilities, and module boundaries aligned over time.

Good handler naming is not merely Java code aesthetics. It expresses the **responsibility contract between modules**, helping developers understand application event flows and helping operators pinpoint where to investigate when events arrive late, replay, or fail.
