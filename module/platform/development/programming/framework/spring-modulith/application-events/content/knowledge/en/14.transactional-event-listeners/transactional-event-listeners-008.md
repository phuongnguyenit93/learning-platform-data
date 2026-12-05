# Listeners and New Transactions in Spring Modulith

## 1. The problem: receiving an event after commit—which transaction writes data?

In a Spring Modulith application, the `order` module accepts an order and publishes `OrderPlaced`. The `inventory` module needs to reserve stock; `notification` needs to send an acknowledgment notification. Modules react to a **business fact that has already happened** without requiring `order` to import internal repositories or services of the receivers.

A decisive question for correctness is: **when a listener is triggered after the order-creation transaction commits, which transaction contains the listener's data writes?** Running *after commit* only answers **when** execution occurs; it does not automatically create a new transaction capable of committing the receiving module's data.

This lesson, **Listeners and New Transactions**, belongs to the **Transactional listener** chapter of **SPRING_MODULITH_APPLICATION_EVENTS**. The whole learning module focuses on communicating between Spring Modulith application modules via application events, preserving business boundaries, practicing publishers, listeners, post-commit processing, the Event Publication Registry, retries, testing, and observing reliable event delivery.

Upon completing it, you will be able to:

1. Clearly explain the difference between **the source transaction** and **the listener's transaction**.
2. State why `AFTER_COMMIT` typically must be paired with `REQUIRES_NEW` when a listener writes to the database.
3. Use `@ApplicationModuleListener` or an appropriate combination of Spring annotations.
4. Analyze rollbacks, post-commit failures, retries, and idempotency without mistaking them for a distributed transaction.
5. Design tests verifying **committed data**, not merely checking that a method was called.

## 2. Two independent transactions in one business flow

Consider an order placement request with initial status `PENDING_STOCK`:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Order service
    participant DB as Database
    participant I as Inventory listener
    C->>O: placeOrder()
    O->>DB: Transaction A: save Order(PENDING_STOCK)
    O->>O: publishEvent(OrderPlaced)
    DB-->>O: COMMIT A
    O-->>C: Return orderId
    Note over O,I: Dispatch to listener after commit
    O-->>I: OrderPlaced
    I->>DB: Transaction B: reserve stock
    alt Valid reservation
        DB-->>I: COMMIT B
    else Technical error
        DB-->>I: ROLLBACK B
    end
```

**Transaction A** belongs to the `order` module: saving the order and finishing acceptance. **Transaction B** belongs to the `inventory` module: recording the reservation after the order has committed. If B rolls back, A **remains committed**; a listener cannot turn back time to roll back a finished source transaction.

| Property | Transaction A: publisher | Transaction B: listener |
| --- | --- | --- |
| Starts from | Order placement use case (`placeOrder`) | Handler processing `OrderPlaced` |
| Responsible module | `order` | `inventory` |
| Owned data | Orders, order status | Stock levels, reservations |
| Timing | Before event is processed post-commit | After transaction A commits |
| Commit result | Order saved successfully | Stock reserved successfully |
| Rollback | Order is not committed | Reservation is not committed, **order still exists** |
| Recovery path | Depends on placement use case | Retries/idempotency and business outcome handling |

A system sharing the same database across two modules can still have **two independent transactions**. Simply having tables in the same database does not mean `@ApplicationModuleListener` can rejoin the already-committed source transaction.

### 2.1. Difference between "timing" and "transaction"

- **`AFTER_COMMIT`**: a listener is invoked once the source transaction commits successfully.
- **`REQUIRES_NEW`**: Spring's transaction interceptor creates a new independent transaction for the applied execution scope.
- **`@Async`**: schedules asynchronous execution via a configured executor; it is not a command to open a database transaction.

These three concepts do not substitute for one another. A listener can run after commit without a new transaction; it can also open a new transaction without an `AFTER_COMMIT` callback; or run asynchronously inside another transaction.

## 3. Why is `AFTER_COMMIT` alone insufficient for writing data?

In Spring Framework, a post-commit callback triggers **when the original transaction has committed**. However, at the moment this callback runs, transactional resources such as the connection or entity manager may still be bound to the thread prior to final cleanup. Hence database-access code inside the callback can still encounter the old transactional resource.

The crucial consequence: **there is no subsequent commit of the source transaction** for new changes made inside the callback. Consequently, Spring's transactional event listener documentation recommends **`PROPAGATION_REQUIRES_NEW`** for transactional operations that must write data in the post-commit phase.

Misleading example:

```java
@Component
class OrderPlacedListener {

    private final InventoryRepository inventory;

    OrderPlacedListener(InventoryRepository inventory) {
        this.inventory = inventory;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        // Do not assume save() here gets a new commit.
        // inventory.save(...);
    }
}
```

`InventoryRepository` and the written data are illustrative components. The issue is not the `save` method name, but the fact that **no new transaction has been explicitly established** for post-commit work.

### 3.1. Actively opening a new transaction

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderPlacedListener {

    private final StockReservationService reservations;

    OrderPlacedListener(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void on(OrderPlaced event) {
        reservations.reserveOnce(event.orderId());
    }
}
```

`StockReservationService` is an application-defined type. The snippet illustrates combining `@TransactionalEventListener` with `@Transactional(propagation = REQUIRES_NEW)` on the callback method. Depending on bean organization, you can also place the new transaction on **another service** called by the listener through a Spring proxy, separating event orchestration from business processing.

The critical requirement is that the call is **properly intercepted by Spring**, with a transaction manager governing the target resources; with different proxy types or configurations, verify actual commits rather than merely inspecting annotations.

### 3.2. Do not use `REQUIRED` just because it is the default

If a method uses `@Transactional` with the default `REQUIRED` propagation, Spring joins an existing transaction **if one is present**; when called post-commit, resource state may not be cleaned up as normal. Therefore, do not vaguely rely on `REQUIRED` to guarantee durable writes from an `AFTER_COMMIT` callback.

**`REQUIRES_NEW` expresses intent more clearly:** the consumer's work requires an independent transaction that commits or rolls back on its own. That matters even more when annotations, executors, or service call paths evolve later.

## 4. How does `@ApplicationModuleListener` combine these semantics?

Spring Modulith provides `org.springframework.modulith.events.ApplicationModuleListener`, a convenience annotation for communication between application modules. In standard Spring Modulith configurations, it combines:

- `@TransactionalEventListener`: reacts by transaction phase, defaulting to post-commit.
- `@Async`: runs the handler asynchronously via an executor.
- `@Transactional(propagation = REQUIRES_NEW)`: runs listener work in a new transaction.

Therefore:

```java
@Component
class ReserveStockWhenOrderPlaced {

    private final StockReservationService reservations;

    ReserveStockWhenOrderPlaced(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reservations.reserveOnce(event.orderId());
    }
}
```

expresses the intent to **receive events after commit, process independently, and use a new transaction** without repeating all three annotations. The example omits imports to focus on semantics; in implementation, import `org.springframework.modulith.events.ApplicationModuleListener` and your application types.

### 4.1. Comparison table of common mechanisms

| Mechanism | Bound to commit phase? | Async by default? | Opens new transaction by default? | When to use |
| --- | --- | --- | --- | --- |
| `@EventListener` | No | No | No | Synchronous reaction or intentional in-flow processing |
| `@TransactionalEventListener(AFTER_COMMIT)` | Yes | No | No | Only need post-commit timing, or custom transaction management |
| `@TransactionalEventListener` + `@Transactional(REQUIRES_NEW)` | Yes | No | Yes, when interceptor applies | Need synchronous post-commit handling with independent listener commit |
| `@ApplicationModuleListener` | Yes (after commit) | Yes | Yes | Another module's consumer doing independent post-commit work |

**Note:** plain `@TransactionalEventListener` does not automatically turn a method async. Enabling a custom multicaster or `@Async` can change the execution path, so tests must run under the real configuration. With `@ApplicationModuleListener`, async execution and new transactions depend on the required Spring infrastructure being enabled and properly managed.

### 4.2. What if there is no source transaction by default?

Transactional event listeners are registered to react to transactions. When an event is published **outside an eligible transaction**, transactional listeners do not execute callbacks by default. Some annotations/configurations allow `fallbackExecution = true`, yet when fallback occurs **there is no source commit to wait on**; its contract differs.

Do not enable fallback just to make an integration test appear to PASS. If `OrderPlaced`'s contract requires publishing inside the order-creation transaction, tests must start and commit a real transaction, then prove the listener processes it. If the application supports non-transactional publishing, document and test those semantics separately.

### 4.3. Public API types and source state

Place the event in the public API of the module owning the fact. The `inventory` listener imports only `order.OrderPlaced`, not `order.internal.OrderRepository`; the event should carry necessary snapshot data instead of JPA entities. This avoids lazy loading outside a transaction and keeps transaction B from directly reading transaction A's private data.

## 5. End-to-end example: from publisher to consumer's new transaction

Design two clear boundaries:

```text
com.example.shop
├── ShopApplication.java
├── order/
│   ├── OrderPlaced.java                   # Public event contract
│   └── internal/
│       ├── PlaceOrderService.java          # Publisher, transaction A
│       └── OrderRepository.java
└── inventory/
    └── internal/
        ├── ReserveStockOnOrderPlaced.java # Listener, transaction B
        ├── StockReservationService.java   # Reservation business logic
        └── ReservationRepository.java
```

Under Spring Modulith's default module layout, direct subpackages under the application package are typically application modules. Only `OrderPlaced` sits on `order`'s public surface; repositories stay inside `internal`. This lets `inventory` react via events while preserving responsibility boundaries.

### 5.1. Immutable event contract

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
            throw new IllegalArgumentException("lines must not be empty");
        }
    }

    public record Line(UUID skuId, int quantity) {
        public Line {
            Objects.requireNonNull(skuId, "skuId");
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }
        }
    }
}
```

`eventId` identifies one published event; `orderId` identifies the order; `occurredAt` is when the business fact occurred, not when the listener started. When the same publication is reprocessed, preserve the original values rather than generating a new `eventId` or timestamp.

### 5.2. Publisher owns transaction A

```java
// Excerpt from com.example.shop.order.internal.PlaceOrderService
@Service
class PlaceOrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    PlaceOrderService(OrderRepository orders,
                      ApplicationEventPublisher events,
                      Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        Order order = orders.save(Order.placePendingStock(command));

        var lines = order.lines().stream()
                .map(line -> new OrderPlaced.Line(
                        line.skuId(), line.quantity()))
                .toList();

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(), order.id(), clock.instant(), lines));

        return order.id();
    }
}
```

`OrderRepository`, `Order`, and `PlaceOrderCommand` are application-defined types; this is an excerpt focusing on transaction and event boundaries, not a standalone compilable project. `events` is `ApplicationEventPublisher`, and `clock` is an injected `java.time.Clock` (for instance a `Clock.systemUTC()` bean).

When Spring's transaction interceptor properly wraps `place(...)`, `publishEvent` occurs **inside transaction A**, before commit. If A rolls back, the fact "the order was successfully saved" never became durable; post-commit listeners must not process it as a saved order.

### 5.3. Consumer owns transaction B

```java
// com/example/shop/inventory/internal/ReserveStockOnOrderPlaced.java
package com.example.shop.inventory.internal;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReserveStockOnOrderPlaced {
    private final StockReservationService reservations;

    ReserveStockOnOrderPlaced(StockReservationService reservations) {
        this.reservations = reservations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        var lines = event.lines().stream()
                .map(line -> new ReservationLine(
                        line.skuId(), line.quantity()))
                .toList();

        reservations.reserveOnce(event.orderId(), lines);
    }
}
```

`StockReservationService` and `ReservationLine` live in `inventory.internal`, checking available stock and saving reservations. `ReserveStockOnOrderPlaced` is an **event-receiving adapter**: it does not own `order`'s validation, data, or transaction.

In this example, the listener runs inside transaction B provided by `@ApplicationModuleListener`. If `reserveOnce` uses a repository participating in the same transaction manager, `inventory`'s data changes commit/roll back in B. If code touches multiple databases/transaction managers or external systems, you cannot assume all changes are atomic: identify which resources belong to transaction B.

### 5.4. What if the internal service itself declares a transaction?

You can move the transaction boundary onto a Spring-managed service:

```java
@Service
class StockReservationService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reserveOnce(UUID orderId, List<ReservationLine> lines) {
        // Validate, reserve and save within a transaction.
    }
}
```

When the call **passes through this bean's Spring proxy**, the transaction interceptor can open a new transaction for the use case. If the adapter is already wrapped by `@ApplicationModuleListener` with `REQUIRES_NEW`, adding `REQUIRES_NEW` on the service **can create a transaction B2 nested in call order yet independent of B**, instead of simply guarding B itself. That is not always desirable.

**Decide clearly where the transaction lives.** If the service uses `@Transactional(REQUIRED)` and is called inside the listener's B, it joins B; only if the service truly needs an independent B2 boundary should you choose `REQUIRES_NEW` on the service. Avoid stacking duplicate transaction annotations without understanding propagation.

## 6. Comparing `REQUIRED`, `REQUIRES_NEW`, and `NESTED`

These three propagation modes have easily confused names yet very different semantics:

| Propagation | When a current transaction exists | When no transaction exists | Use in listeners |
| --- | --- | --- | --- |
| `REQUIRED` | Joins existing transaction | Opens a new transaction | Reasonable for internal services joining an already-opened B |
| `REQUIRES_NEW` | Suspends existing transaction, opens an independent one | Opens a new transaction | Must be considered when writing data in post-commit callbacks; isolates B from A |
| `NESTED` | Uses a savepoint if supported by transaction manager | May act like `REQUIRED` per config | Does not replace an independent B; still tied to outer transaction |

`REQUIRES_NEW` does not mean running on another thread. It describes a **transaction boundary**. Meanwhile, `@Async` describes **asynchronous execution**: an executor creates or reuses another thread, and thread-local transaction context does not transfer automatically.

### 6.1. Self-invocation: annotation present yet interceptor doesn't run

```java
@Service
class InventoryService {

    public void react(OrderPlaced event) {
        reserveInNewTransaction(event.orderId());
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void reserveInNewTransaction(UUID orderId) {
        // Write to database.
    }
}
```

If `react()` calls `reserveInNewTransaction()` directly **on the same object** via a standard internal call, the call can bypass Spring's AOP proxy. The annotation then fails to open a new transaction B as expected. A safer approach is placing the transactional method on **another bean** and calling through the Spring-injected bean; or choosing programmatic transactions with `TransactionTemplate` when explicit boundary control is needed.

### 6.2. `TransactionTemplate` as an explicit option

```java
@Component
class ReserveStockOnOrderPlaced {
    private final TransactionTemplate newTransaction;
    private final StockReservationService reservations;

    ReserveStockOnOrderPlaced(TransactionTemplate template,
                             StockReservationService reservations) {
        this.newTransaction = template;
        this.reservations = reservations;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        var lines = event.lines().stream()
                .map(line -> new ReservationLine(
                        line.skuId(), line.quantity()))
                .toList();

        newTransaction.executeWithoutResult(status -> {
            reservations.reserveOnce(event.orderId(), lines);
        });
    }
}
```

This is a **sketch** showing where a transaction begins; `StockReservationService`, `ReservationLine`, and imports are application-defined. In practice, the `TransactionTemplate` bean injected here **must be configured with `PROPAGATION_REQUIRES_NEW`** for post-commit callbacks, and must select the right transaction manager. Using a default `REQUIRED` template after commit **does not cleanly resolve** lingering source-transaction resources bound to the thread.

Conceptual configuration example:

```java
TransactionTemplate newTransaction = new TransactionTemplate(transactionManager);
newTransaction.setPropagationBehavior(
        TransactionDefinition.PROPAGATION_REQUIRES_NEW);
```

`transactionManager` must govern the exact database the listener writes to. Production code should define clear beans or factories rather than instantiating new templates ad hoc inside every callback.

### 6.3. Resources and connection pools

`REQUIRES_NEW` can require an independent connection while an outer transaction still holds resources. If many threads or nested transactions hold connections concurrently, an undersized pool can stall or exhaust connections. For async listeners with a thread pool, balance executor size, connection pool size, and concurrency limits; blindly increasing listener threads does not automatically improve throughput.

Do not rely on `@Async` to fix transaction propagation issues: running on a fresh thread avoids lingering source-transaction resources, yet if the method must persist durable data, **an explicitly managed transaction is still required**.

## 7. How do rollbacks across the two transactions interact?

Good testing or debugging must pinpoint where a failure occurred and which transaction committed:

| Scenario | Order's transaction A | Inventory's transaction B | Consequence |
| --- | --- | --- | --- |
| Validation fails before publishing event | Rolls back / no order created | Does not run | No saved order |
| Event published, then A rolls back | Rolls back | Post-commit listener does not run for A | Must not reserve stock for uncommitted order |
| A commits, listener queued in executor | Commits | Not started yet | Order in `PENDING_STOCK`, awaiting consumer |
| A commits, B saves reservation successfully | Commits | Commits | Order exists, reservation saved |
| A commits, B throws exception before commit | Commits | Rolls back | Reservation incomplete, requires reprocessing |
| A commits, B commits, yet marking publication complete fails | Commits | May already have committed | Retries must prevent duplicate reservation |
| A commits, `inventory` out of stock | Commits | May commit rejection result | Do not infinitely retry deterministic business rejections |
| A commits, `notification` fails after B succeeded | Commits | Inventory committed | Consumer states are independent; do not retroactively roll back B |

If a **synchronous** `AFTER_COMMIT` callback throws an exception causing the caller to receive HTTP 500, **transaction A may still have committed**. Therefore, never infer "HTTP error means the order definitely doesn't exist" if the exception occurred after commit. For asynchronous `@ApplicationModuleListener`, consumer errors are handled through the executor and event infrastructure, rather than rolling back the order-creation request.

### 7.1. Designing explicit states instead of expecting one giant transaction

```mermaid
stateDiagram-v2
    [*] --> PENDING_STOCK: OrderPlaced committed
    PENDING_STOCK --> CONFIRMED: Stock reserved and state validly updated
    PENDING_STOCK --> REJECTED: Insufficient stock
    PENDING_STOCK --> NEEDS_ATTENTION: Prolonged failure, processing deadline expired
```

`PENDING_STOCK` is a meaningful business state because B may not have happened yet when A commits. Once B finishes, the module owning order state—or an authorized coordinator module—updates state via a public contract; `inventory` must not directly mutate `order`'s private tables or entities.

## 8. Event Publication Registry: post-commit errors must not lose work

Post-commit asynchronous listeners establish crisp boundaries, yet introduce a **vulnerable time window**: transaction A has committed while B has not started or finished yet. The application might stop, the executor might overload, or the listener might throw an exception.

Spring Modulith provides the **Event Publication Registry** to track deliveries to eligible transactional listeners when the application configures a corresponding store. The registry identifies which publications have not been recorded as complete and lays the groundwork for recovery mechanisms suited to your version and configuration.

```mermaid
flowchart TD
    A["Transaction A publishes OrderPlaced"] --> R["Registry records publication per listener"]
    R --> C{"Transaction A?"}
    C -->|Rollback| X["No committed source business state"]
    C -->|Commit| L["Listener runs transaction B"]
    L --> O{"Transaction B and callback succeed?"}
    O -->|Yes| D["Publication recorded as completed"]
    O -->|No| P["Publication incomplete, needs observation / recovery"]
```

This diagram is a conceptual model: how the registry writes, queries, marks complete, or purges publications depends on the repository type and Spring Modulith version. **Never assume** every app has a durable registry merely because `@ApplicationModuleListener` is used; verify dependencies, storage config, and actual recovery flows.

### 8.1. Listener completion and business completion are not identical

If transaction B commits the reservation and the listener returns normally, `inventory`'s publication can be marked complete. Yet if `notification` fails to send an email, `notification`'s publication can remain incomplete.

Conversely, `inventory`'s callback might return normally after **merely kicking off an unpersisted external call**. Completion then reflects only that the callback returned, without proving the business outcome completed.

Define each listener's contract clearly: **does success mean persisting the business outcome, or persisting a durable outbox command for another system to process next?** Saying "the listener completed" alone is not enough.

### 8.2. Failure window after B commits but before registry marks completion

```text
T1. OrderPlaced(eventId=E1, orderId=O42) is delivered to inventory.
T2. Transaction B commits Reservation(orderId=O42).
T3. Application or connection fails before recording completion.
T4. Registry may still view publication E1 as incomplete.
T5. On recovery, handler receives the exact same event E1 again.
```

If `reserveOnce` deducts inventory a second time, data becomes corrupted even though the recovery logic is doing its exact job: **finishing an unconfirmed publication**. Hence new transactions and the Event Publication Registry must be paired with **idempotency**; do not promise "exactly-once side effects" from those two mechanisms alone.

### 8.3. Do not swallow exceptions when work is incomplete

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        reservations.reserveOnce(event.orderId());
    } catch (RuntimeException exception) {
        log.warn("Reservation failed", exception);
        // Swallows exception and returns normally.
    }
}
```

This is an **anti-pattern**; `reservations` and `log` are hypothetical fields. If the database fails to commit the reservation yet the listener does not report an error, the infrastructure may consider the callback complete and mark the publication successful. Logging alone does not signal a failed execution to the tracking mechanism.

Technical errors requiring retries should propagate properly into the error path. Conversely, **insufficient stock** can be a **valid business outcome**: the listener durably records `REJECTED_OUT_OF_STOCK` and returns successfully; it must not be treated like a database timeout to be retried endlessly.

## 9. Idempotency must live inside the consumer's transaction

For reservations, a common invariant is: **never reserve stock twice for the same order and the same reservation purpose**. `eventId` helps detect a replayed event; `(orderId, purpose)` is an example business key preventing duplicate side effects.

```text
Receive E1/O42 first time:
    INSERT reservation(orderId=O42, purpose=INITIAL_HOLD)
    Decrease available stock per inventory rules
    COMMIT B

Receive E1/O42 again:
    Detect valid reservation already exists
    Do not decrease stock a second time
    Return already-processed outcome
```

### 9.1. Only data constraints protect against concurrent processing

A repository might check `existsByOrderIdAndPurpose`, yet check-then-insert **does not prevent races**:

```text
Listener 1: SELECT no reservation yet
Listener 2: SELECT no reservation yet
Listener 1: INSERT reservation
Listener 2: INSERT reservation
```

Design transaction B with a **unique constraint** on the appropriate business key, locking, and atomic stock-update conditions. One option is `UNIQUE(order_id, purpose)`, though the actual schema depends on the reservation model; do not treat this example as a universal invariant for all systems.

When hitting a unique conflict, do not swallow every `DataIntegrityViolationException`: read the existing record and verify whether it carries the same intent/request. Data from two distinct events sharing an order ID yet differing in payload must be distinguished from a valid duplicate replay.

### 9.2. Event ID, aggregate version, and ordering

Even when every `OrderPlaced` carries `occurredAt`, that **does not guarantee processing order**. Two async listeners may process an older event after a newer one; retries further drift processing time away from creation time.

If an aggregate emits `OrderPlaced` and `OrderCancelled`, consider adding an **aggregate version** generated by the owning module and valid state checks so a stale `OrderPlaced` cannot resurrect a cancelled reservation. Clocks and callback order cannot replace business state-transition rules.

## 10. Side effects outside transaction B: email, REST, and outbox

A new transaction only manages resources controlled by its transaction manager. Sending emails or calling payment providers typically **cannot roll back** if database transaction B fails.

Example with the `notification` module:

```text
Transaction A (order): commits order.
Notification listener starts.
Email provider accepts email.
Application crashes before saving sent/completion state.
Publication needs retry.
Retry may send the email a second time.
```

You cannot eliminate this risk merely by putting `@Transactional(REQUIRES_NEW)` around `mailGateway.send(...)`. To achieve durable recording, consider a **transactional outbox**:

```mermaid
flowchart LR
    A["OrderPlaced after commit"] --> L["Notification listener"]
    L --> B["Transaction B: persist outbox command"]
    B --> C["Outbox worker"]
    C --> D["Email / external API"]
    C --> E["Track delivery, retry, and deduplication"]
```

When the listener only persists an outbox entry inside transaction B, **the listener's publication completes once the send request is durably stored**, while actual delivery belongs to the outbox worker's separate lifecycle. Do not label this state "customer received the email."

| Task | Can outcome be protected inside B? | What else is needed |
| --- | --- | --- |
| Create reservation in inventory database | Yes, with proper transaction/locks/constraints | Idempotency on publication replay |
| Write outbox command in same database | Yes, if sharing transaction manager | Outbox worker and duplicate-send protection |
| Send email directly | Not atomic with B | Deduplication, reconciliation, and/or outbox |
| Call payment gateway | Not atomic with B by default | Provider idempotency key, status queries/compensation |
| Write to another database with separate transaction manager | Not atomic with B by default | Coordination workflow, result events, and eventual consistency |

## 11. Performance and concurrency limits of new transactions

Separating A and B is valuable, yet it does not mean unlimited listeners can run simultaneously. Event-heavy applications must consider:

1. **Async executor:** worker thread count, queue size, overload rejection policy, and shutdown affect when B executes.
2. **Connection pool:** each transaction B needs a connection and may wait on locks for the same inventory rows.
3. **Transaction duration:** listeners holding transactions too long cause resource contention; avoid slow HTTP calls inside database transactions unless truly necessary.
4. **Business-key concurrency:** two events for the same SKU or order may run concurrently; locking or optimistic versioning must be tested.
5. **Ordering and redelivery:** do not assume an executor processes orders in strict order without a dedicated ordering mechanism.
6. **Backpressure:** when publishing outpaces consumer throughput, incomplete publications grow. Metrics and backlog-handling policies are required.

**A new transaction does not make a listener more reliable if execution can be lost before starting.** Reliability requires combining publication persistence, idempotency, and monitoring.

## 12. Testing that the new transaction truly committed

A unit test calling `listener.on(event)` directly only tests Java logic and payload mapping; it **does not prove** Spring registered the listener for the right phase, transaction A committed, or B was opened by the transaction interceptor. Combine unit tests with integration tests using a Spring context and a real database.

### 12.1. Testing post-commit and rollback with explicit transactions

With synchronous `@TransactionalEventListener(AFTER_COMMIT)`, you can use `TransactionTemplate` to create boundary A and a test fixture receiving the event. Example:

```java
// Test in Spring context using transactionTemplate,
// publisher, and probe beans injected from fixture.
@Test
void notifiesAfterCommitButNotBefore() {
    UUID orderId = UUID.randomUUID();
    OrderPlaced event = testOrderPlaced(orderId);

    transactionTemplate.executeWithoutResult(status -> {
        publisher.publishEvent(event);
        assertThat(probe.received(orderId)).isFalse();
    });

    assertThat(probe.received(orderId)).isTrue();
}
```

`probe` in the example is a **synchronous test listener** registered with `@TransactionalEventListener(phase = AFTER_COMMIT)`. `testOrderPlaced(...)` is a test event factory. Do not assert immediately after the transaction for an asynchronous `@ApplicationModuleListener`, as the worker thread may not have finished yet.

Corresponding rollback test:

```java
@Test
void doesNotNotifyAfterSourceRollback() {
    UUID orderId = UUID.randomUUID();
    OrderPlaced event = testOrderPlaced(orderId);

    transactionTemplate.executeWithoutResult(status -> {
        publisher.publishEvent(event);
        status.setRollbackOnly();
    });

    assertThat(probe.received(orderId)).isFalse();
}
```

These tests need isolated fixtures, data/probes reset between tests, and a real transaction manager. Do not put `@Transactional` on the entire test method assuming it commits: many Spring tests roll back by default when the method ends, so `AFTER_COMMIT` callbacks may never run.

### 12.2. Verifying transaction B via durable data

To prove `@ApplicationModuleListener` actually commits B:

1. Invoke `order.place(...)` through a Spring-managed bean with a real transaction A.
2. Wait for transaction A to commit and return `orderId`.
3. Wait for a durable database condition in `inventory`, such as the `Reservation` row appearing, instead of merely waiting for the callback method to be entered.
4. Read the reservation in a fresh transaction or entity manager to exclude data sitting only in an old persistence context.
5. Verify an intentional rollback in transaction B **does not delete** the `Order` committed in A.

Awaitility example if the project includes this test dependency:

```java
UUID orderId = orderService.place(command); // Transaction A finishes via proxy.

await().atMost(Duration.ofSeconds(10))
       .untilAsserted(() ->
           assertThat(reservationQueries.countByOrderId(orderId))
                   .isEqualTo(1)
       );
```

`orderService`, `command`, and `reservationQueries` are application-defined test fixtures; `await()` comes from Awaitility, not a built-in Spring Modulith API. Tests must ensure `orderService.place(...)` was actually invoked through its transactional proxy with no outer transaction still open. Wait durations must be bounded, and results must be asserted from **durable storage**.

### 12.3. Testing failures and replays

Intentionally fail in `inventory` on the first attempt, then verify:

```text
1. Order committed: queries still see PENDING_STOCK status.
2. Inventory transaction B rolled back: no committed reservation exists.
3. With registry configured, the publication needing recovery remains identifiable.
4. After fixing the fault, rerun the publication / listener via the appropriate API.
5. Inventory commits the reservation; publication can be marked complete.
6. Retrying the same event again does not deduct stock or insert another reservation.
```

The case where **B commits yet marking completion fails** is even more important than a pre-processing failure because it tests true idempotency. Repository/database tests for unique constraints under concurrency are required rather than relying solely on mocks.

### 12.4. Verifying module boundaries

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void respectsApplicationModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ShopApplication` is a hypothetical `@SpringBootApplication` class in the root package. `verify()` detects cyclic dependencies and illegal references to another module's internals. It **does not verify** whether transaction B actually exists; separate integration tests are needed.

### 12.5. Minimal verification matrix

| Test | What it proves | Bugs it catches |
| --- | --- | --- |
| A commits, B succeeds | Both order and reservation commit | Listener failed to open/commit B |
| A rolls back | No post-commit side effects | Misused synchronous `@EventListener` |
| A commits, B throws error | Order stays persisted, reservation does not commit | Cross-module rollback misconception |
| B succeeds, completion fails, replay | Still only one reservation | Missing idempotency |
| Two concurrent replays for same order | Data constraint preserves invariant | Check-then-insert race condition |
| Listener swallows exception | Detects callback reporting false success | Registry falsely marking completion |
| Consumer writes outbox | Outbox commits independently of email | Confusing listener completion with delivered email |
| Increased concurrency | No pool exhaustion or prolonged deadlocks | Undersized connection pool or executor |

## 13. Observing transaction B and pending publications

In operations, the count of successful order HTTP requests **does not indicate** how many listeners have completed. A dashboard counting only emitted `OrderPlaced` events does not reflect reservation status either.

Information worth collecting (field names are **illustrative application conventions**, not a mandatory Spring Modulith schema):

| Property | Used for |
| --- | --- |
| `eventId`, `orderId` | Correlating publisher and consumer logs |
| `listener`/`consumerModule` | Pinpointing exactly which target publication is failing |
| `occurredAt`, `receivedAt` | Estimating publish-to-receive latency; distinguishing source timestamp |
| `transactionOutcome` | Distinguishing B commit, B rollback, and business outcome |
| `attempt`, `failureCategory` | Tracking retry counts and error classes |
| `publicationStatus` | Determining whether publication is complete or pending when registry is configured |
| `reservationStatus` | Knowing business meaning, not just infrastructure status |

Example structured log at the consumer:

```text
eventType=OrderPlaced
eventId=E1
orderId=O42
consumerModule=inventory
listener=ReserveStockOnOrderPlaced
transactionOutcome=ROLLED_BACK
failureCategory=TRANSIENT_DATABASE_ERROR
publicationStatus=INCOMPLETE
```

This log is strictly an **example**; populate fields from real telemetry rather than guessing publication state. Never log passwords or unnecessary personal data. Individual order IDs belong in logs/traces, **not as high-cardinality metric labels**.

Key metrics to watch: incomplete publications per listener, oldest publication age, callback failure rate, transaction B duration, idempotency deduplication hits, orders stuck in `PENDING_STOCK`, and connection pool/executor saturation.

## 14. Misconceptions to avoid

| Misconception | Correct fact to remember |
| --- | --- |
| "AFTER_COMMIT means a new transaction automatically." | Listener phase and transaction propagation are two separate concerns. |
| "`@Transactional` with default REQUIRED is always safe after commit." | Watch for resources still bound to the thread; use `REQUIRES_NEW` when an independent transaction is needed. |
| "Just adding `@Async` creates a separate transaction." | `@Async` only changes execution path; transactions must be declared/managed explicitly. |
| "`REQUIRES_NEW` makes both A and B commit/roll back together." | B is independent; it never rolls back an already-committed A. |
| "Calling a `@Transactional` method via `this.method()` always activates a transaction." | Under standard AOP proxies, self-invocation bypasses the interceptor. |
| "Every repository in the callback shares transaction B." | Check transaction managers, data sources, propagation, and actual resources. |
| "Having the Event Publication Registry prevents duplicate delivery." | Publications can replay; consumers need idempotency. |
| "Listener returning normally means the business work is done." | Errors may have been swallowed or non-transactional work only kicked off. |
| "Increasing executor threads makes listeners infinitely faster." | Can exhaust connection pools, increase contention, and amplify retries. |
| "After commit means the email was definitely sent." | Listener may not have run yet; sending email is an external side effect. |
| "Calling the listener directly in a unit test tests transactions." | You need a Spring context, real transactions, and durable state assertions. |

## 15. Hands-on exercise: new transaction for a stock-reservation listener

**Scenario:** a modular monolith has `order`, `inventory`, and `notification` modules. When an order is accepted, `order` saves `PENDING_STOCK` and publishes `OrderPlaced`. `inventory` reserves stock after commit; `notification` sends an acknowledgment through its own flow.

**Tasks:**

1. Create `OrderPlaced(eventId, orderId, occurredAt, lines)` under `order`'s public API, ensuring the payload is a snapshot and validates positive quantities.
2. Create `PlaceOrderService.place(...)` with `@Transactional`, saving the order and calling `ApplicationEventPublisher.publishEvent(...)` inside transaction A.
3. Create `ReserveStockOnOrderPlaced` in `inventory.internal` with `@ApplicationModuleListener`; identify which work transaction B wraps and why B is independent of A.
4. Try using `@TransactionalEventListener(AFTER_COMMIT)` **without declaring a new transaction** for writes, and compare via integration test with the `REQUIRES_NEW` approach.
5. Induce an error before A commits: prove the post-commit listener records no reservation for the rolled-back order.
6. Induce an error inside B: prove A still commits, B rolls back, and the order stays in waiting status.
7. Add idempotency key `(orderId, INITIAL_HOLD)` and a unique constraint; receiving the same event twice reserves stock only once.
8. Trigger two concurrent retries to test race conditions; do not rely solely on an in-memory mock repository.
9. Configure the Event Publication Registry with a suitable store for your project; observe incomplete publications when B fails and how recovery works in your version's API.
10. Let B commit, then simulate a failure before recording publication completion; run replay and prove no duplicate side effects occur.
11. For `notification`, replace direct email sending with persisting an outbox entry inside transaction B; explain how "listener completed" differs from "email delivered."
12. Add integration tests using `TransactionTemplate` for boundary A, timeout-bounded waiting for async listeners, durable data checks, and run `ApplicationModules.verify()`.

### Self-check questions

**Question 1.** If transaction B rolls back, can throwing an exception roll back transaction A?

**Answer:** Not if A has already committed. B can communicate failure back to the business workflow and rely on retries or compensation, but cannot revert a completed transaction A.

**Question 2.** Can you put `@Transactional(REQUIRES_NEW)` on a service method called internally within the same object by the listener and conclude B was opened?

**Answer:** You cannot conclude that from the annotation alone; self-invocation via standard AOP proxies is not intercepted. Call a separate transactional bean or use programmatic transactions and test actual commits.

**Question 3.** Why is idempotency still needed after B commits successfully?

**Answer:** B can commit before the Event Publication Registry records completion. When replaying incomplete publications, the same event may be redelivered. The reservation service must protect its invariant.

**Question 4.** Is `@ApplicationModuleListener` suitable when `order` must know the reservation result before returning HTTP 200?

**Answer:** Not by default. Asynchronous post-commit listeners do not return synchronous results to the source use case. You may need a synchronous API, orchestration, and different response states depending on business requirements.

**Question 5.** The callback returns successfully after writing to the outbox, yet the email provider has not received the request yet. What does "publication completed" mean?

**Answer:** It means the callback's **durable outbox-persistence** job completed per contract; actual email delivery is a separate task and status tracked independently.

## 16. Checklist for choosing listener transactions

Before implementing, answer in order:

1. In which transaction is the event published, and has it **committed** before the consumer starts?
2. Is the handler using `@EventListener`, `@TransactionalEventListener`, or `@ApplicationModuleListener`?
3. Should the handler run synchronously or asynchronously, and in which phase?
4. Does the listener write to the database or only read/observe? If writing, **where is the new transaction opened**?
5. Is the effective propagation `REQUIRED` or `REQUIRES_NEW`? Does the call pass through a Spring proxy?
6. Which transaction manager governs the exact database resource the consumer writes to?
7. If B rolls back after A commits, what are the business state and recovery path?
8. Is the publication durably stored, and is the replay mechanism configured and tested?
9. What are the idempotency key, unique constraint, and concurrent delivery policy?
10. Does the callback have side effects on email, brokers, or external APIs; if so, is an outbox/reconciliation needed?
11. Do tests prove **real commits**, properly scoped rollbacks, and duplicate-free replays?
12. Do metrics/logs distinguish transaction B outcome, publication status, and business result?

## 17. Takeaways

**Listeners and new transactions** are two decisions that must go together: **running after commit** ensures consumers only react to succeeded source transactions; **an independent transaction** ensures consumer data changes have their own commit/rollback boundary.

- `@TransactionalEventListener(AFTER_COMMIT)` specifies the phase; it does not automatically open a new transaction.
- `REQUIRES_NEW` is the propagation for cases genuinely needing a new transaction; `REQUIRED` has different semantics and self-invocation can bypass Spring's AOP proxy.
- Spring Modulith's `@ApplicationModuleListener` is a convenient way to combine post-commit, async, and separate-transaction execution in a modular application.
- Once A commits, B failing **does not roll back** A. Use pending states, business feedback, recovery, and idempotency.
- The Event Publication Registry helps track publications, yet does not eliminate failures between B committing and completion being marked.
- External side effects need dedicated mechanisms such as an outbox, deduplication, or reconciliation; they do not automatically participate in database transactions.
- Merely testing that a listener is called is insufficient: prove real transactions, durable data, concurrent handling, and safe replays.

Understanding the boundary between the publisher's transaction and the listener's new transaction helps Spring Modulith maintain low coupling between modules while keeping errors, data consistency, and application-event flow reliability under control.
