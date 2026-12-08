# Propagating Transaction Context Across Internal Calls and Nested Use Cases

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module (Learning to organize software using layered architecture), this lesson explains how a database transaction is maintained when the application layer calls multiple internal services or when one use case invokes another use case. We use an order placement flow to understand transaction context, Spring propagation, rollback impact, and limitations when execution leaves the current flow.

A create-order request may need to save the order, record order lines, update reserved inventory, and create an outbox record. If these changes form a single unit of consistency in one database, they usually need to commit or roll back together. When an application service calls a repository or another service, the application needs to know whether that call joins the existing transaction or starts a new one.

## 1. What Is Transaction Context?

A transaction is a unit of execution with a start and end boundary. With relational databases, transactions typically guarantee that changes within that unit are committed together or rolled back according to the DBMS rules.

**Transaction context** is the execution state maintained by the framework and transaction manager so that related database operations can participate in the same transaction. In imperative Spring, this context is usually bound to the executing thread and resources such as a JDBC connection or `EntityManager` managed by the transaction manager.

In typical application code, we do not pass a transaction object through every method:

```java
public void placeOrder(PlaceOrderCommand command) {
    // No need to accept Connection or Transaction as parameters.
}
```

Instead, Spring manages boundaries via `@Transactional` or `TransactionTemplate`. When a `@Transactional` method is invoked through a Spring proxy, the transaction manager checks whether a suitable transaction already exists, then applies the propagation policy.

A single transaction can span multiple internal calls:

```mermaid
sequenceDiagram
    participant C as OrderController
    participant A as PlaceOrderService
    participant I as InventoryService
    participant R as OrderRepository
    participant DB as Database
    C->>A: placeOrder()
    Note over A,DB: Spring opens transaction T1
    A->>I: reserveItems()
    Note over I,DB: REQUIRED joins T1
    I->>R: saveReservation()
    R->>DB: INSERT reservation
    A->>R: saveOrder()
    R->>DB: INSERT order
    DB-->>A: Result
    Note over A,DB: T1 commits when outermost call ends
    A-->>C: OrderResult
```

In this example, `PlaceOrderService` opens transaction T1. `InventoryService` is called on the same thread and uses the default `REQUIRED` propagation, so it joins T1. Completing `reserveItems()` does not immediately commit the transaction; the outermost transaction decides the final outcome.

## 2. Choosing Transaction Boundaries by Unit of Consistency

Determine which data must be consistent with one another when a use case succeeds. For example, if creating an order requires saving the order and its order lines in the same database, we usually want:

- If saving the order succeeds, the corresponding order lines are also saved.
- If saving an order line fails, the newly created order must not leave partial invalid data behind.
- If updating an inventory record in the same database is a mandatory part of the operation, that change needs the same transaction boundary or protection by another consistency mechanism.

An appropriate boundary is usually placed at the application service representing the use case, because it knows the business goal and the operations that must be coordinated.

```java
@Service
@RequiredArgsConstructor
public class PlaceOrderService {
    private final OrderRepository orderRepository;
    private final InventoryService inventoryService;
    private final OutboxRepository outboxRepository;

    @Transactional
    public OrderResult handle(PlaceOrderCommand command) {
        var reservation = inventoryService.reserveItems(command.items());

        var order = Order.place(command.customerId(), command.items());
        var saved = orderRepository.save(order);

        outboxRepository.append(new OrderPlaced(saved.id()));

        return new OrderResult(saved.id(), reservation.reference());
    }
}
```

This example illustrates coordinating components within one transaction. It assumes the repositories use the same transaction manager and matching database resource. If `InventoryService` calls a remote inventory system over HTTP, the order database transaction cannot automatically roll back effects that happened in the other system. That case requires workflow design, reservations, retries, or compensating actions.

Not every repository method needs to declare a new transaction. Many repository operations simply join the active transaction. Creating transactions at every layer without understanding propagation can make data boundaries unpredictable.

## 3. Propagation Determines How Nested Calls Join a Transaction

Propagation is the policy defining how a transactional method behaves when invoked inside or outside an existing transaction.

Spring provides the following propagation modes:

| Mode | When a Transaction Exists | When No Transaction Exists |
|---|---|---|
| `REQUIRED` | Joins the current transaction | Starts a new transaction |
| `REQUIRES_NEW` | Suspends the current transaction, starts a new one | Starts a new transaction |
| `SUPPORTS` | Joins the current transaction | Runs without a transaction |
| `NOT_SUPPORTED` | Suspends the current transaction, runs without one | Runs without a transaction |
| `MANDATORY` | Joins the current transaction | Throws an error because no transaction exists |
| `NEVER` | Throws an error because a transaction is active | Runs without a transaction |
| `NESTED` | Creates a savepoint within the current transaction if supported | Starts a new transaction |

### REQUIRED: The Default Choice for Most Internal Calls

`REQUIRED` is the default propagation for `@Transactional`. If a transaction already exists, the call joins it. If none exists, Spring starts a new transaction.

```java
@Service
public class InventoryService {
    @Transactional(propagation = Propagation.REQUIRED)
    public Reservation reserveItems(List<OrderItem> items) {
        // Read and update inventory data within the current transaction.
        return reservationRepository.reserve(items);
    }
}
```

When `PlaceOrderService.handle()` calls `reserveItems()` through the Spring proxy, both methods share the same transaction if using a compatible transaction manager. If `handle()` rolls back, inventory changes within that transaction also roll back.

This is usually the right choice when an internal call is part of the same business unit. You can omit the `propagation` attribute since `REQUIRED` is the default.

### REQUIRES_NEW: An Independent Transaction from the Outer One

`REQUIRES_NEW` always requires an independent transaction. If an outer transaction is running, Spring suspends it, opens a new transaction for the invoked method, and resumes the outer transaction after the inner one completes.

```java
@Service
public class AuditLogService {
    private final AuditRepository auditRepository;

    public AuditLogService(AuditRepository auditRepository) {
        this.auditRepository = auditRepository;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(UUID orderId, String action) {
        auditRepository.save(new AuditEntry(orderId, action));
    }
}
```

Suppose `PlaceOrderService` calls `recordAttempt()`; the audit entry can commit even if the order-creation transaction later rolls back. This is an important property: a `REQUIRES_NEW` transaction is independent, so data committed inside the inner transaction is not rolled back alongside the outer transaction.

Use this mode when you genuinely want an independent operation, such as saving an audit trail that must persist even if the main business operation fails. Do not use it merely to "make a service work." If the audit record must commit together with order changes to accurately reflect saved state, `REQUIRED` may be more appropriate.

The new transaction normally requires another connection while the outer transaction is still holding its own connection. If many concurrent threads hold outer transactions and open `REQUIRES_NEW`, the connection pool can exhaust resources or experience contention. Consider connection pool limits and transaction hold times.

### NESTED: Savepoints Inside a Transaction

`NESTED` attempts to create a savepoint inside the current transaction. If the nested part rolls back to the savepoint, the outer transaction can continue, depending on the transaction manager and resource usage.

Conceptual example:

In this example, `InvalidRowException` is an unchecked exception so the interceptor rolls back the nested part when the exception exits the proxy-invoked method.

```java
@Service
public class BatchImportService {
    private final RowImportService rowImportService;

    public BatchImportService(RowImportService rowImportService) {
        this.rowImportService = rowImportService;
    }

    @Transactional
    public void importBatch(List<Row> rows) {
        for (Row row : rows) {
            try {
                rowImportService.importOneRow(row);
            } catch (InvalidRowException ex) {
                // Record failed row and continue the batch.
            }
        }
    }
}

@Service
public class RowImportService {
    @Transactional(propagation = Propagation.NESTED)
    public void importOneRow(Row row) {
        // Single-row operation; can roll back to savepoint.
    }
}
```

Note that `NESTED` is not an independent transaction like `REQUIRES_NEW`. The example above calls `RowImportService` via a separate Spring bean so the call goes through the proxy; calling `importOneRow()` via self-invocation inside the same class may bypass propagation. Savepoints only have meaning within the same physical transaction. Support depends on the transaction manager and database. With `JpaTransactionManager`, nested savepoint support is limited: a savepoint affects the JDBC connection, whereas managed entity states in the persistence context are not automatically reverted accordingly. Therefore, do not assume a nested rollback reverts every change in the JPA object graph. Verify the provider, transaction manager, and how the application manages entities before using it.

### Remaining Propagation Modes

- `MANDATORY` is useful when an operation only makes sense inside a transaction opened by an outer use case. If anyone calls it directly without a transaction, Spring throws an error immediately.
- `SUPPORTS` allows the same method to run inside a transaction if present, or non-transactionally if absent. It does not guarantee that database operations are always protected.
- `NOT_SUPPORTED` suspends the current transaction to run non-transactionally. It can fit work that should not keep a transaction open, though you must understand that writes inside no longer share the same rollback unit.
- `NEVER` asserts that a method must not be called within a transaction. If a transaction is active, Spring throws an error.

Choose propagation according to the consistency semantics of the use case, not out of habit or merely to silence an immediate exception.

## 4. What Happens When One Use Case Calls Another?

In a layered application, one use case sometimes needs to reuse an existing capability. For example, `PlaceOrderService` needs to reserve inventory; `ScheduleShipmentService` needs to check and retrieve order details; or an administrative workflow invokes multiple business operations.

If two use cases belong to the same unit of consistency, the outer use case can call the inner service with `REQUIRED`. The outer transaction encompasses both:

```java
@Service
@RequiredArgsConstructor
public class CheckoutService {
    private final ReserveInventoryService reserveInventory;
    private final CreateOrderService createOrder;

    @Transactional
    public CheckoutResult checkout(CheckoutCommand command) {
        var reservation = reserveInventory.handle(command.items());
        var order = createOrder.handle(command.toOrderCommand());

        return new CheckoutResult(order.id(), reservation.id());
    }
}
```

```java
@Service
@RequiredArgsConstructor
public class ReserveInventoryService {
    private final InventoryRepository inventoryRepository;

    @Transactional(propagation = Propagation.REQUIRED)
    public ReservationResult handle(List<OrderItem> items) {
        // Check and update inventory within the current transaction.
        return inventoryRepository.reserve(items);
    }
}
```

In this scenario, `ReserveInventoryService` does not commit on its own. If `CreateOrderService` fails and an exception rolls back the transaction, the reservation in the same database also rolls back.

However, having two use cases does not automatically mean they should be nested. If the inner use case is designed as an independent operation callable from multiple flows, clarify whether it should own its transaction or only join the caller's transaction. Another organizational option is extracting shared logic into a dedicated application/domain service and having both use cases call that component. The goal is to avoid confusing chains of use cases and maintain clear transaction boundaries.

## 5. Transactional Proxies and the Self-Invocation Pitfall

In Spring's default proxy mode, `@Transactional` is applied when calls pass through the Spring-generated proxy. If a method on the same object calls another method directly via `this`, that call bypasses the proxy and the annotation on the target method may not take effect as expected.

Misleading example:

```java
@Service
public class OrderService {

    @Transactional
    public void checkout() {
        saveAudit(); // internal call, does not go through proxy
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void saveAudit() {
        // Not guaranteed to get a new transaction as expected.
    }
}
```

If `checkout()` calls `saveAudit()` directly on the same instance, the Spring proxy cannot intercept that internal call. Consequently, `REQUIRES_NEW` on `saveAudit()` is not activated as expected.

A clearer structure is moving the operation needing separate propagation into another bean:

```java
@Service
@RequiredArgsConstructor
public class OrderService {
    private final AuditLogService auditLogService;

    public void checkout(UUID orderId) {
        auditLogService.recordAttempt(orderId, "CHECKOUT");
    }
}
```

```java
@Service
public class AuditLogService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(UUID orderId, String action) {
        // Call goes through AuditLogService's proxy.
    }
}
```

Another option is using `TransactionTemplate` when programmatic boundary control is needed. Avoid relying on self-injecting the bean into itself or accessing the current proxy unless there is a compelling reason; doing so obscures call flows and easily introduces circular dependencies.

Beyond self-invocation, ensure methods and classes match the active proxy mechanism. In typical proxy-based setups, place `@Transactional` on public methods of Spring beans called from other beans and avoid assuming annotations on private methods act as independent transaction boundaries.

## 6. How Is Rollback Decided?

By default, Spring rolls back a transaction when a transactional method exits with an unchecked exception (typically `RuntimeException`) or `Error`. Checked exceptions do not trigger rollback automatically by default.

Example:

```java
@Transactional
public void placeOrder(PlaceOrderCommand command)
        throws InventoryUnavailableException {
    // ...
}
```

If `InventoryUnavailableException` is a checked exception, the transaction may not roll back by default. You can declare it explicitly:

```java
@Transactional(rollbackFor = InventoryUnavailableException.class)
public void placeOrder(PlaceOrderCommand command)
        throws InventoryUnavailableException {
    // ...
}
```

Or use `noRollbackFor` when there is an exception type the application intentionally wants not to roll back. Design exceptions around business semantics and define clearly what must roll back; do not convert every exception into a `RuntimeException` just to avoid configuration.

### Where Are Exceptions Caught?

A surprising situation occurs when a nested transactional call throws a runtime exception, its interceptor marks the shared transaction as rollback-only, and the outer method catches the exception and continues:

```java
@Transactional
public void outerOperation() {
    try {
        innerService.perform();
    } catch (BusinessFailure ex) {
        // Continue processing
    }

    // May still fail to commit.
}
```

If `innerService.perform()` joins the same transaction via `REQUIRED` and the exception passes through that call's interceptor, Spring may mark the transaction rollback-only. Catching the exception outside does not clear this flag. When the outer method finishes and attempts to commit, the application may receive an `UnexpectedRollbackException`.

If you need to catch an error and continue within the same transaction, determine whether operations prior to the error can validly remain. If part of the work needs independent rollback, consider a savepoint with `NESTED` when supported, or an independent transaction with `REQUIRES_NEW` if the business allows separate commits. Do not swallow exceptions and assume the transaction will definitely commit.

## 7. Configuration When Joining an Existing Transaction

A method using `REQUIRED` joins the existing transaction rather than creating a new physical one. Thus, attributes such as isolation, timeout, or read-only declared on the inner method generally do not alter the configuration of the physical transaction already opened by the outer method.

For example, if an outer use case opens a transaction with default isolation, an inner service declaring a different isolation with `REQUIRED` typically still joins the outer transaction. To obtain a separate transaction with its own configuration, you need a propagation that opens a new transaction like `REQUIRES_NEW`, while understanding its independent commit impact.

Distinguish between these attributes:

- **Isolation:** controls isolation level between transactions and concurrent read/write phenomena. It does not decide whether a call joins an outer transaction.
- **Timeout:** limits transaction duration according to transaction manager capabilities; not every driver or operation stops immediately upon timeout.
- **readOnly:** hints to the transaction manager/provider to optimize read operations. It is not an authorization mechanism and should not be treated as an absolute guarantee that all write commands are blocked.
- **rollbackFor / noRollbackFor:** defines which exceptions trigger or do not trigger rollback per Spring's policy.
- **Propagation:** determines the relationship between the current call's transaction and an existing transaction.

When multiple transaction managers exist, specify the right one explicitly, such as `@Transactional("ordersTransactionManager")`. Two services using two different transaction managers do not automatically share a single transaction. If atomicity is required across multiple independent databases or systems, use an appropriate distributed transaction solution or design a saga/outbox; propagation does not turn multiple resources into a single ACID transaction.

## 8. Transaction Context Does Not Cross Every Execution Boundary Automatically

In imperative Spring, transaction context is usually bound to the thread. Thus, synchronous calls on the same thread can join the current transaction if using compatible transaction managers and resources.

When work moves to another thread, the current transaction is not automatically propagated. Situations requiring attention:

- Calling a method annotated with `@Async`.
- Creating a `CompletableFuture` running on an executor.
- Using parallel streams or spawning threads manually.
- Sending messages to a broker for another worker to process.
- Submitting work to a scheduler or background job.

For example, an `@Async` task normally runs on another thread. If it calls a transactional service, that service may open a new transaction per its own configuration; it does not automatically join the transaction running on the calling thread.

Do not manually copy ThreadLocal transaction resources across threads. Connections and `EntityManager` instances are not designed for arbitrary concurrent use across threads. If work must execute after the outer transaction commits, emit an event after commit or write to an outbox for a worker to process independently.

With reactive Spring, transaction context is managed via Reactor Context rather than ThreadLocal as in the imperative model. Operations must stay within the same reactive pipeline and use an appropriate reactive transaction manager. Do not mix imperative and reactive context propagation arbitrarily.

## 9. Coordinating Side Effects Outside the Database: After-Commit and Outbox

A database transaction cannot automatically roll back a sent email, an HTTP request already issued, or a message already accepted by a broker. If a notification is sent before the database commits, it might claim an order was created even if the transaction subsequently rolls back.

Two common approaches:

**Run side effects after commit.** Spring supports `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` to handle events after the transaction commits successfully:

```java
@Component
public class OrderNotificationListener {

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderPlaced(OrderPlaced event) {
        // Send notification after the order-creation transaction has committed.
    }
}
```

This prevents sending notifications before data commits. However, an in-process listener alone does not guarantee durable event delivery if the application crashes immediately after commit before the listener completes.

**Use a transactional outbox.** Write the business change and an outbox record within the same database transaction. A worker reads the outbox, dispatches the message to the broker, and then marks it processed. If the worker fails, it can retry. Consumers should still be idempotent because messages can be delivered multiple times.

```mermaid
flowchart TD
    U["Use case in transaction"] --> O["Write Order"]
    U --> B["Write Outbox record"]
    O --> DB[("Same database transaction")]
    B --> DB
    DB -->|Commit| W["Outbox worker"]
    W --> Q["Message broker"]
    Q --> C["Idempotent consumer"]
```

The outbox solves writing to the database and recording the intent to emit a message in the same local transaction. It does not create an atomic transaction spanning database and broker; message publishing can repeat, so consumers must handle duplicates safely.

## 10. Testing Propagation and Transaction Boundaries

Do not test only business outputs; verify that transactions actually participate as expected.

| Case | Outcome to Verify |
|---|---|
| Outer and inner both use `REQUIRED` | Same commit/rollback unit |
| Outer rolls back after `REQUIRED` inner | Inner changes within the same transaction also roll back |
| Inner uses `REQUIRES_NEW` | Inner transaction can commit even when outer rolls back |
| Inner uses `MANDATORY` with no outer transaction | Call fails |
| Inner uses `NOT_SUPPORTED` | Outer transaction is suspended while inner runs |
| Inner uses `NESTED` | Rolls back to savepoint if manager and resource support it |
| Call via self-invocation | Annotation on called method is not applied via proxy as expected |
| Async execution | Does not inherit the calling thread's transaction by default |

An integration test can verify the `REQUIRED` scenario:

```java
@Test
void requiredWorkRollsBackWithOuterTransaction() {
    assertThrows(RuntimeException.class, () ->
        placeOrderService.createThenFail(command)
    );

    assertFalse(orderRepository.existsById(expectedOrderId));
    assertFalse(reservationRepository.existsFor(expectedOrderId));
}
```

And another test can verify `REQUIRES_NEW` preserves an independent record after an outer rollback:

```java
@Test
void requiresNewAuditSurvivesOuterRollback() {
    assertThrows(RuntimeException.class, () ->
        orderService.createAndFailAfterAudit(command)
    );

    assertFalse(orderRepository.existsById(expectedOrderId));
    assertTrue(auditRepository.existsFor(expectedOrderId));
}
```

These examples assume tests invoke Spring beans through proxies and the test database actually executes transactions. Avoid letting the test method unintentionally open an outer transaction, as a test transaction can make observed outcomes differ from production flows. For `NESTED`, write integration tests against the actual transaction manager and database in use; unit tests do not prove savepoints and the persistence context behave properly.

You can use `TransactionSynchronizationManager.isActualTransactionActive()` in tests or diagnostic logs to observe active transactions. This is an inspection tool and should not be used for regular business logic branching.

## 11. Common Mistakes

**Every service opens a new transaction.** If every call uses `REQUIRES_NEW`, a use case gets fragmented into separate commits; outer rollback cannot undo committed inner work. Use `REQUIRED` for steps belonging to the same consistency unit.

**Assuming an inner method returning means the transaction committed.** With `REQUIRED`, the inner method only finishes its own execution. The transaction may only commit when the outermost transactional method finishes.

**Putting `@Transactional` on private methods or calling via `this`.** In proxy mode, calls bypassing the proxy do not trigger the interceptor as expected. Place boundaries on beans called externally or use `TransactionTemplate`.

**Catching an exception and assuming the transaction will still commit.** A `REQUIRED` inner call may have marked it rollback-only. Understand where exceptions cross interceptors and whether rollback decisions can be altered.

**Treating `NESTED` like `REQUIRES_NEW`.** A savepoint is not an independent transaction. Rolling back a savepoint does not automatically restore all object states in a JPA persistence context.

**Assuming transactions propagate automatically to `@Async` or new threads.** Imperative transactions are normally thread-bound; new work needs its own transaction boundary or post-commit coordination.

**Using database transactions to cover remote services.** HTTP calls, emails, and brokers do not automatically roll back with the database. Use outbox, sagas, or compensating mechanisms where needed.

**Confusing propagation with isolation.** Propagation decides whether to join or create a transaction; isolation controls isolation levels between transactions.

## 12. How to Choose Propagation for an Internal Call

When adding a nested service or use case, answer these in order:

1. Does this operation belong to the same business unit and need to roll back with the caller? If yes, usually choose `REQUIRED`.
2. Must the operation commit independently even if the caller fails? If there is a clear business reason, consider `REQUIRES_NEW`.
3. Do you only need partial rollback to a savepoint within the current transaction? Only consider `NESTED` after verifying support and persistence context limitations.
4. Must the method force the caller to have an open transaction beforehand? Consider `MANDATORY`.
5. Does the work need to run outside the current transaction? Consider `NOT_SUPPORTED` and the impact of any writes.
6. Does the call go through a Spring proxy, or is it a self-invocation?
7. Do the components use the same transaction manager and resource?
8. Does the work switch to another thread, message consumer, or reactive pipeline?
9. If an exception occurs and is caught, is the transaction marked rollback-only?
10. Do side effects outside the database need after-commit hooks, outbox, retries, or compensation?

Transaction context enables multiple internal calls to coordinate over a consistent unit of data. By choosing the right propagation and placing boundaries at application use cases, development teams can predict which changes commit together, which parts are independent, and what happens when failures occur mid-way through a multi-step process.
