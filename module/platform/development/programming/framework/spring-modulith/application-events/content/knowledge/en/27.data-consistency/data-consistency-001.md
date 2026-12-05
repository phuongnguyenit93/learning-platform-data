# Strong consistency

Strong consistency guarantees that reads observe committed data state in a consistent order. In a Spring Modulith application, this typically means that all changes required to be true together at the same point in time are executed within the same database transaction: either all commit together, or all roll back together.

Application events help modules communicate through event contracts, but publishing an event does not by itself create strong consistency. The outcome depends on how the listener is invoked, the transaction phase, the transaction manager, and where the data is stored. Asynchronous post-commit listeners fit eventual consistency; if the business logic requires strong consistency, the related changes must participate in the same synchronous transaction boundary.

## 1. What is strong consistency?

Strong consistency requires that a read operation after a write transaction commits must observe the latest state according to a guaranteed commit order. Within an ACID transaction, related changes are viewed as an atomic unit.

For example, when confirming an order, business rules may require:

- the order transitions to `CONFIRMED`;
- an inventory reservation is created;
- credit limit or payment status is updated;
- a critical read model is updated so subsequent queries see a consistent state.

If these changes belong to the same database transaction, readers after commit will see the entire new state. If one step fails before commit, all changes in the transaction are rolled back.

| Property | Meaning in this case |
| --- | --- |
| Atomicity | Changes in the transaction commit together or roll back together. |
| Consistency | Business constraints and invariants hold before and after commit. |
| Isolation | Concurrent transactions do not observe intermediate states according to the chosen isolation level. |
| Durability | After a successful commit, data is durably stored according to the database's guarantees. |

Strong consistency does not mean every query across every system automatically reads the same global snapshot. You need to define the scope clearly: a single database, a single transaction, an aggregate, or multiple distributed services. The database isolation level also affects what concurrent transactions can observe.

## 2. Distinguishing strong consistency and eventual consistency

With eventual consistency, the source module commits first, and projections or asynchronous listeners update later. In the interval between the two steps, the read model may still contain stale data. With strong consistency in the same database, all changes that need to be consistent are committed in one transaction before the request returns success.

| Criterion | Strong consistency | Eventual consistency |
| --- | --- | --- |
| Update timing | Within the same transaction or a synchronous mechanism with equivalent guarantees. | After commit, via a listener, queue, or worker. |
| Outcome when a step fails | The shared transaction rolls back all changes within that scope. | The write model may have committed while the projection awaits retry. |
| Read-after-write delay | The new state takes effect upon commit within the chosen consistency scope. | There is a delay before the read model catches up. |
| Coupling | Steps must be synchronous and depend on each other's availability. | Modules are more decoupled at runtime. |
| Scalability | Constrained by transactions, locks, and shared resources. | Consumers/projections can scale independently, at the cost of handling lag and duplicates. |
| Suitable scenarios | Invariants that must hold immediately when the operation completes. | Dashboards, search, reports, or notifications that can tolerate bounded delay. |

Not all data requires strong consistency. Apply it to invariants that truly need protection, such as disallowing order confirmation if inventory cannot be reserved. For dashboards or summary reports, eventual consistency is usually simpler and scales better.

## 3. Strong consistency within a single transaction boundary

Spring Modulith does not replace Spring's transaction manager. If modules share the same database and the same transaction manager, a use case can call another module's public API within the same transaction. Database operations participating in that transaction will commit or roll back together.

For example, the Order module orchestrates the order confirmation use case. The Inventory module exposes a business API to reserve stock:

```java
@Service
public class ConfirmOrderService {

    private final OrderRepository orders;
    private final InventoryManagement inventory;

    public ConfirmOrderService(
            OrderRepository orders,
            InventoryManagement inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        inventory.reserve(order.id(), order.lines());
        order.confirm();
        orders.save(order);
    }
}
```

```java
public interface InventoryManagement {
    void reserve(UUID orderId, List<OrderLine> lines);
}
```

```java
@Service
public class InventoryManagementImpl implements InventoryManagement {

    private final StockRepository stock;
    private final ReservationRepository reservations;

    public InventoryManagementImpl(
            StockRepository stock,
            ReservationRepository reservations) {
        this.stock = stock;
        this.reservations = reservations;
    }

    @Transactional(propagation = Propagation.REQUIRED)
    public void reserve(UUID orderId, List<OrderLine> lines) {
        for (OrderLine line : lines) {
            StockItem item = stock.findForUpdate(line.productId())
                    .orElseThrow(() -> new ProductNotFoundException(line.productId()));

            item.reserve(line.quantity());
            stock.save(item);
        }

        reservations.save(Reservation.forOrder(orderId, lines));
    }
}
```

With `Propagation.REQUIRED`, the call from `ConfirmOrderService` joins the current transaction if one is active. If stock is insufficient and `reserve` throws an exception, the stock changes, reservation, and order status all roll back, provided they use the same transaction manager and the same transactional resource.

This is a synchronous call through the module's public API. It preserves module boundaries: Order invokes a business contract exposed by Inventory without accessing Inventory's internal repositories or packages.

## 4. Using synchronous application events when a shared invariant is needed

If you want event-style communication while keeping changes in the same transaction, you can use a synchronous listener. A standard `@EventListener` is invoked directly on the event-publishing thread. If the publisher publishes an event inside a `@Transactional` method, the listener's database operations can join the current transaction when using the same transaction manager and the default `REQUIRED` propagation.

```java
public record OrderConfirmationRequested(
        UUID orderId,
        List<OrderLine> lines
) {}
```

```java
@Service
public class ConfirmOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public ConfirmOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        events.publishEvent(new OrderConfirmationRequested(
                order.id(),
                order.lines()
        ));

        order.confirm();
        orders.save(order);
    }
}
```

```java
@Component
public class ReserveInventoryOnOrderConfirmation {

    private final InventoryManagement inventory;

    public ReserveInventoryOnOrderConfirmation(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    @EventListener
    public void on(OrderConfirmationRequested event) {
        inventory.reserve(event.orderId(), event.lines());
    }
}
```

In this example, the synchronous listener runs right inside the `publishEvent` call. If `inventory.reserve` fails and the exception propagates outward, the `confirm` transaction can roll back. Use an event with an appropriate meaning: `OrderConfirmationRequested` represents an orchestration request within the transaction; `OrderConfirmed` should represent an event published only after the order has actually been confirmed.

`@EventListener` does not automatically create a new transaction. It executes on the calling thread. The listener's database operations share the transaction only if an active transaction exists and the propagation and resources match. If the listener catches and swallows the exception, the publisher may proceed to commit even though the invariant was not satisfied.

## 5. Transaction-bound listeners with BEFORE_COMMIT

Spring supports `@TransactionalEventListener` to bind a listener to a transaction phase. The default phase is `AFTER_COMMIT`, but you can choose `BEFORE_COMMIT` if the listener needs to perform synchronous changes before the transaction commits.

```java
@Component
public class UpdateOrderReadModel {

    private final OrderSummaryRepository summaries;

    public UpdateOrderReadModel(OrderSummaryRepository summaries) {
        this.summaries = summaries;
    }

    @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
    public void on(OrderConfirmationRequested event) {
        summaries.markConfirmed(event.orderId());
    }
}
```

A `BEFORE_COMMIT` listener is invoked when the source transaction is about to commit. If the listener performs database writes on the same transaction manager without switching to an independent transaction, the projection changes can commit together with the source transaction. If the listener throws an exception, the transaction can roll back.

Several important considerations:

- `BEFORE_COMMIT` is not equivalent to `AFTER_COMMIT`; do not use it to send emails or call external services as though commit were already guaranteed.
- Do not annotate the listener with `@Async` if the invariant must be checked synchronously before commit.
- Do not use `REQUIRES_NEW` for changes that must roll back together with the source transaction.
- The listener is triggered only when a suitable transaction is active, unless `fallbackExecution` is enabled; consider this carefully if the event might be published outside a transaction.
- If the listener writes to a different database or uses a different transaction manager, there is no shared atomicity by default.

`@ApplicationModuleListener` is designed for asynchronous post-commit inter-module communication with its own transaction listener under Spring Modulith semantics. Therefore, do not substitute `@ApplicationModuleListener` for a synchronous listener when the requirement is for all changes to commit together.

## 6. Including the read model in the same transaction when truly needed

A critical read model can be updated synchronously before commit so that queries immediately after commit see the new state. This fits when the projection resides in the same database and has a small, predictable update cost.

```java
@Component
public class SynchronousOrderProjection {

    private final OrderSummaryRepository summaries;

    public SynchronousOrderProjection(OrderSummaryRepository summaries) {
        this.summaries = summaries;
    }

    @TransactionalEventListener(phase = TransactionPhase.BEFORE_COMMIT)
    public void on(OrderConfirmed event) {
        summaries.upsert(
                event.orderId(),
                event.orderVersion(),
                event.status(),
                event.totalAmount()
        );
    }
}
```

When the publisher and projection participate in the same transaction, both the write model and read model reflect the new state after commit. If the projection update fails and the exception rolls back the transaction, the source business changes also roll back.

You should not make every projection synchronous. Dashboard, search, or reporting projections can usually tolerate eventual consistency. Synchronous updates increase transaction duration, increase lock contention, and couple command latency and availability to the performance of every participating listener.

## 7. Conditions for strong consistency to actually take effect

Putting `@Transactional` in multiple places is not enough to guarantee a single shared transaction. You must verify the following conditions:

1. **Same transaction manager:** repositories participate in the exact transaction manager used by the use case.
2. **Same transactional resource:** changes requiring atomicity share one database transaction or a clearly configured distributed coordination mechanism.
3. **Appropriate propagation:** listeners/services use `REQUIRED` when they must join the current transaction; avoid `REQUIRES_NEW` for changes that must roll back together.
4. **No thread handoff:** listeners that must be synchronous do not run on another executor or thread.
5. **Proper exception propagation:** errors violating an invariant must cause the transaction to fail; do not swallow exceptions and commit.
6. **Appropriate rollback rules:** check exception types and Spring transaction rollback rules. By default, runtime exceptions and errors trigger rollback; checked exceptions require explicit configuration if they must also trigger rollback.
7. **Appropriate isolation:** choose an isolation level and locking strategy to protect invariants against competing transactions.

For example, `@Transactional(propagation = Propagation.REQUIRES_NEW)` on a listener creates an independent transaction. If the listener commits successfully and the source transaction then rolls back, the listener's changes still persist. That is no longer shared atomicity.

Similarly, calling a REST API or sending a Kafka message inside a synchronous listener does not make the remote side effect roll back when the source database transaction rolls back. The network call may already have succeeded on the remote system. For external side effects, use outbox, idempotency, and compensation workflows rather than assuming a database transaction can roll them back.

## 8. Protecting invariants under concurrent transactions

Strong consistency also depends on how concurrency is handled. Two transactions can read the same value and both decide to update it, leading to lost updates or over-allocation if you rely solely on Java-level checks.

For example, there is one item left in stock and two concurrent orders request to reserve one unit. If both transactions read `available = 1` before updating, both may believe stock is available.

You can protect this with pessimistic locking:

```java
public interface StockRepository extends JpaRepository<StockItem, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select s from StockItem s where s.productId = :productId")
    Optional<StockItem> findForUpdate(UUID productId);
}
```

Or use optimistic locking with `@Version`:

```java
@Entity
public class StockItem {

    @Id
    private UUID productId;

    private int available;

    @Version
    private long version;

    public void reserve(int quantity) {
        if (available < quantity) {
            throw new InsufficientStockException(productId);
        }

        available -= quantity;
    }
}
```

When two transactions modify the same version concurrently, the later transaction may receive an optimistic locking failure and need retry handling at the use-case level. Pessimistic locking reduces conflicts by locking the row, but it can increase wait times and deadlocks. Choose a strategy based on contention levels and the invariant being protected.

For invariants that can be expressed as database constraints, use unique constraints, check constraints, or foreign keys as a final line of defense. Application-layer checks provide clear business error messages; database constraints protect against race conditions and alternative write paths.

## 9. Strong consistency across multiple modules and databases

Spring Modulith helps structure modules within a single application, but it does not automatically create distributed transactions. If modules share the same database and transaction manager, atomicity can be maintained via public APIs or synchronous listeners. If each module has its own database, a standard Spring transaction cannot commit atomically across all databases.

| Architecture | Achievable guarantee |
| --- | --- |
| Multiple modules, same database and transaction manager | A single ACID transaction can cover related changes. |
| Multiple modules, multiple datasources with a configured distributed transaction manager | 2PC/JTA can be used if all resources and systems support it; operational overhead and availability limits must be accepted. |
| Multiple independent services or databases communicating via events/broker | Typically uses eventual consistency, saga/process manager, and compensation. |
| Database + HTTP API or external broker | No shared atomicity by default; use outbox, idempotency, and retry/compensation. |

Two-phase commit (2PC) can coordinate XA-capable resources to commit or roll back as a distributed unit. However, 2PC increases complexity, can leave resources in a prepared state if the coordinator fails, and reduces fault tolerance. Use it only when your infrastructure, databases, drivers, and operational requirements genuinely support it.

In distributed systems, it is usually better to determine which invariants must be enforced immediately within the single service that owns the data, while modeling multi-step workflows with a saga. A saga does not provide global strong consistency; it provides stateful progress, retries, and compensation so the system converges to a valid business outcome.

## 10. Role of the Event Publication Registry

The Event Publication Registry tracks publications to Spring Modulith transactional listeners and records completion status. The registry is useful for detecting incomplete publications, supporting observability, and enabling recovery according to persistence configuration.

The registry does not by itself turn an asynchronous listener into strong consistency. With `@ApplicationModuleListener`, the listener runs after commit in its own transaction; the source command can commit before the listener completes. That is eventual consistency even though the publication is persisted durably and can be retried.

If you need a synchronous listener inside the source transaction, choose the appropriate listener mechanism and transaction phase, then verify whether publication tracking covers that listener in the Spring Modulith version you are using. Do not rely on internal registry tables or direct SQL updates to force publication completion.

Clearly distinguish three outcomes:

- **Command committed:** the source business transaction has committed.
- **Synchronous invariant satisfied:** required synchronous changes joined the transaction and committed together.
- **Async publication completed:** the asynchronous listener completed after commit.

These three outcomes can occur at different times. Your API should accurately reflect the milestone it promises to the caller.

## 11. Testing strong consistency

Tests should verify both commit and rollback states, especially when listeners participate in the same transaction:

1. When all modules succeed, the write model, reservation, and read model commit together.
2. When a synchronous listener throws an exception, the source transaction rolls back and leaves no partial changes.
3. When a checked exception must trigger rollback, the configured rollback rule executes properly.
4. When a listener accidentally uses `REQUIRES_NEW`, tests detect that the listener's data still commits even though the source transaction rolls back.
5. When two transactions concurrently reserve the last unit in stock, only one succeeds.
6. Unique/check constraints protect invariants under race conditions.
7. Post-commit queries observe a consistent state within the chosen database and isolation scope.
8. `@ApplicationModuleListener` listeners are tested separately with expectations for eventual consistency, retries, and incomplete publications.
9. Side effects outside the database are tested with outbox/idempotency or appropriate compensation.

Integration tests with a real database or Testcontainers help verify the transaction manager, locking, isolation, unique constraints, and rollback behavior. Simply mocking repositories does not prove operations actually share a transaction. With Spring Modulith, `@ApplicationModuleTest` and the Scenario API can help test event delivery; be sure to distinguish testing in-transaction synchronous listeners from post-commit asynchronous listeners.

## 12. Observability and operations

Strong consistency does not eliminate the need for observability. Useful metrics include:

- transaction duration and rollback rate;
- lock wait time, deadlocks, and optimistic locking failures;
- constraint violations by use case;
- connection pool utilization and transaction timeouts;
- incomplete publications and async listener lag for eventual consistency flows;
- retry rate and listener processing duration.

Logs should include correlation ID, aggregate ID, event ID, and module/listener name. Avoid logging sensitive payloads or full business data unnecessarily. When investigating, correlate the transaction ID, commit/rollback outcome, and publication state to determine whether a failure happened in the source transaction or in the post-commit async stage.

Overly long synchronous transactions can hold locks for too long, reduce throughput, and cause deadlocks. Avoid network calls inside transactions that require strong consistency. Keep transactions short, access resources in a consistent order, and set sensible timeouts.

## 13. Strong consistency checklist

- [ ] Identified which business invariants must hold immediately when the command returns success.
- [ ] Changes requiring atomicity use the same transaction manager and transactional resource.
- [ ] Synchronous listeners or `BEFORE_COMMIT` use the right phase when joining the source transaction.
- [ ] `@ApplicationModuleListener` is not used for steps that must complete before commit.
- [ ] Propagation, rollback rules, and isolation levels are configured intentionally.
- [ ] Locking or database constraints are in place to guard against concurrent updates.
- [ ] No assumption that HTTP, Kafka, or another database automatically joins the current transaction.
- [ ] Distributed flows are designed with outbox, saga, idempotency, and compensation where appropriate.
- [ ] Tests cover commit, rollback, race conditions, and asynchronous publications.
- [ ] Transaction duration, lock waits, rollbacks, and async lag are monitored.

Strong consistency fits invariants that must be enforced as soon as an operation completes. In Spring Modulith, you can achieve this when modules coordinate via public APIs or synchronous event listeners participating in the same database transaction. `@ApplicationModuleListener` and the Event Publication Registry support reliable asynchronous event delivery, but they introduce eventual consistency between the write model and projections. Choosing the right transaction boundary for each requirement keeps data consistent while preserving clear module boundaries.
