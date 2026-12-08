# Coordinating Multiple Repositories, Commits, Rollbacks, and Concurrent Writes

A use case in an order system often needs to update multiple kinds of data: creating an order, decrementing inventory, recording a payment, or saving an event to send to another system. If each repository commits independently, part of the work can succeed while the rest fails. For example, inventory is decremented but the order is not created; or the order is saved while the confirmation event is never recorded.

The Application layer is responsible for orchestrating the steps of a use case and defining the transaction boundary. When multiple repositories participate in a business operation requiring atomicity, they must join an appropriate shared transaction. The database enforces commit or rollback; repositories provide read/write operations inside that transaction. In addition, when multiple requests concurrently update the same record, protection against lost updates, overwrites, or invariant violations is required.

In the **Learning to organize software using a layered architecture** module, this lesson focuses on coordinating multiple repositories in a Java/Spring application, understanding precisely when commits and rollbacks occur, and selecting concurrency control strategies suited to business characteristics.

## 1. Why does one use case need to coordinate multiple repositories?

A repository typically represents persistence for one aggregate or one cohesive data group. A use case may need to coordinate multiple repositories because one business action affects multiple data sets.

For example, when a customer places an order:

1. Read product information and sellable price.
2. Reserve or deduct inventory.
3. Create the order and order lines.
4. Write an OrderPlaced event to the outbox for post-commit processing.

These operations are linked by business rules. If inventory reservation fails, a confirmed order must not be created. If saving the order fails after inventory was decremented, the inventory decrement must roll back if both operations belong to the same database transaction.

~~~mermaid
sequenceDiagram
    participant C as OrderController
    participant A as PlaceOrderService
    participant P as ProductRepository
    participant I as InventoryRepository
    participant O as OrderRepository
    participant X as OutboxRepository
    participant DB as Database
    C->>A: place(command)
    A->>P: findProduct(productId)
    P-->>A: Product
    A->>I: reserve(productId, quantity)
    I->>DB: UPDATE inventory
    A->>O: save(order)
    O->>DB: INSERT order
    A->>X: append(OrderPlaced)
    X->>DB: INSERT outbox
    A-->>C: result (after transaction commits)
~~~

The diagram assumes the repositories write to the same database and share the same transaction manager. If they use independent databases or call remote services, an ordinary Spring transaction does not automatically make the entire operation atomic.

## 2. Place transaction boundaries on the application service

The application service knows which steps make up a use case and what conditions determine overall success. Thus, transaction boundaries are typically placed on the use case method rather than letting each repository commit on its own.

~~~java
@Service
public class PlaceOrderService {
    private final ProductRepository products;
    private final InventoryRepository inventory;
    private final OrderRepository orders;
    private final OutboxRepository outbox;

    public PlaceOrderService(
            ProductRepository products,
            InventoryRepository inventory,
            OrderRepository orders,
            OutboxRepository outbox) {
        this.products = products;
        this.inventory = inventory;
        this.orders = orders;
        this.outbox = outbox;
    }

    @Transactional
    public PlaceOrderResult place(PlaceOrderCommand command) {
        Product product = products.findById(command.productId())
                .orElseThrow(ProductNotFoundException::new);

        boolean reserved = inventory.reserve(
                product.getId(),
                command.quantity()
        );

        if (!reserved) {
            throw new InsufficientStockException();
        }

        Order order = Order.place(
                command.customerId(),
                product.getId(),
                product.currentPrice(),
                command.quantity()
        );

        orders.save(order);
        outbox.append(new OrderPlacedEvent(order.getId()));

        return new PlaceOrderResult(order.getId());
    }
}
~~~

This example illustrates repositories participating in a single transaction. Product, Order, and repository types must be defined according to the application's model. Ordering rules belong in Domain; the Application service simply orchestrates loading data, invoking business behavior, and persisting results.

With the default transaction propagation `REQUIRED`, repository calls with their own transaction configuration usually join the existing transaction if they share the same transaction manager. If no outer transaction exists, one is opened when the service method is invoked through the Spring proxy.

Verify that the repositories truly share the same transaction manager and database resource if atomic commit/rollback is expected. Placing `@Transactional` on a service alone cannot combine multiple databases or an HTTP service into one local transaction.

## 3. When does commit happen?

When a caller invokes a Spring bean through its proxy, the transaction interceptor roughly performs these steps:

1. Start a new transaction or join an existing one according to propagation.
2. Invoke the application service method.
3. If the method completes normally, the interceptor requests a commit if this boundary owns the transaction.
4. If the method throws an exception matching the rollback policy, the transaction is rolled back.
5. The caller receives the result only after the proxy finishes transaction handling.

~~~mermaid
sequenceDiagram
    participant Caller as Controller / Caller
    participant Proxy as Spring Transaction Proxy
    participant S as Application Service
    participant DB as Database
    Caller->>Proxy: place(command)
    Proxy->>DB: BEGIN
    Proxy->>S: invoke target method
    S->>DB: repository reads/writes
    S-->>Proxy: return result
    Proxy->>DB: COMMIT
    DB-->>Proxy: commit success
    Proxy-->>Caller: result
~~~

This has an important consequence: a service method may already reach its `return` statement, yet commit can still fail—for example, due to a constraint violation, deadlock, or connection failure at flush/commit time. Callers outside the proxy receive a successful result only once the commit actually completes.

With JPA, `save` may only update the persistence context without sending SQL immediately. SQL may be executed at flush or commit. Thus, constraint violations or optimistic locking errors sometimes surface only at the end of the transaction. Returning from `save` without error does not mean data has been committed.

If a service method is called internally via self-invocation—for instance, one method in the same object calling another `@Transactional` method—that call typically bypasses the proxy in Spring's default proxy mode. The annotation may not apply as expected. Place transaction boundaries on methods called through a bean proxy or restructure services to avoid self-invocation.

## 4. When do multiple repositories commit and roll back together?

Suppose `inventory.reserve` updated inventory, and then `orders.save` fails. If both operations use the same database transaction, the error causes the transaction to roll back, reverting the inventory change as well.

| Scenario | Expected outcome within the same transaction |
|---|---|
| Inventory reserved, order saved, outbox written | Commit all |
| Insufficient stock and use case throws error | No order created; no inventory changes |
| Inventory updated but order save fails | Roll back the inventory change too |
| Order saved but outbox write fails | Roll back both the order and other changes in the same transaction |
| Commit succeeds but response is lost | Data remains committed; client must retry safely or query the result |

Rollback applies only to changes belonging to the managed transaction. It cannot undo emails already sent, HTTP requests processed by a partner, or messages already published to a broker. Effects outside the database need separate mechanisms such as Transactional Outbox, idempotency, or compensating actions.

## 5. Spring's rollback policy

By default, Spring marks a transaction for rollback when a transactional method throws a `RuntimeException` or `Error`. Checked exceptions generally do not trigger rollback automatically by default.

~~~java
@Transactional
public void placeOrder() throws PricingException {
    // If PricingException is a checked exception,
    // by default the transaction may not roll back.
}
~~~

If a checked exception must trigger rollback, declare it explicitly:

~~~java
@Transactional(rollbackFor = PricingException.class)
public void placeOrder() throws PricingException {
    // ...
}
~~~

Other options include `rollbackFor = Exception.class` or designing appropriate application exceptions. Do not mechanically configure rollback for every exception if some business outcomes are meant to persist normally. Define the policy according to the use case contract.

Common pitfalls:

- Catching an exception, merely logging it, and returning normally: the transaction may commit because the interceptor sees normal method completion.
- Catching an exception and continuing to write other data: can leave inconsistent state behind.
- Throwing a checked exception while expecting Spring to roll back automatically: configure `rollbackFor` if policy requires it.
- Calling `setRollbackOnly` to abort the transaction while returning a success result: callers can be misled since data is ultimately not committed.

If you catch an error and decide the transaction must roll back, rethrow the exception or mark rollback-only via the appropriate transaction API. Usually the cleanest approach is letting errors propagate to the transaction boundary and translating them into responses in an outer layer.

## 6. Transaction propagation: REQUIRED, REQUIRES_NEW, and NESTED

Propagation determines how a transactional method participates in an active transaction:

| Propagation | Core behavior | When to consider |
|---|---|---|
| REQUIRED | Join current transaction; create a new one if none exists | Default and usually right for repositories/use cases in one business action |
| REQUIRES_NEW | Suspend current transaction and start an independent one | Only when an effect intentionally needs to commit independently |
| NESTED | Uses a nested transaction/savepoint if supported by the transaction manager | When controlled partial rollback within the same physical transaction is needed |

For instance, if `inventory.reserve` uses `REQUIRES_NEW`, it can commit the inventory deduction before the order placement transaction finishes. If `orders.save` later fails, the outer transaction rolls back while the committed inventory change stays. That breaks the requirement "failed order placement must not reserve stock" unless a separate compensation workflow exists.

Therefore, do not put `REQUIRES_NEW` on every repository method. Choose propagation based on business semantics. `REQUIRED` is typically the right choice when multiple operations must succeed or fail together.

`NESTED` depends on the transaction manager and savepoint support; not all JPA/database configurations behave as expected with nested transactions. Verify behavior against your stack before relying on it.

## 7. Multiple repositories across different databases or remote systems

An ordinary JDBC/JPA transaction manager governs a single resource scope. If Orders writes to database A and Billing calls database B or a remote payment service, `@Transactional` in Orders cannot roll back changes in B.

Distinguish three cases:

- **Same database, same transaction manager:** a local transaction can provide atomic commit/rollback.
- **Multiple independent datasources:** each datasource has its own transaction unless an explicitly configured and supported distributed transaction solution is used.
- **HTTP service or broker:** does not participate in local database transactions; requires workflows, outbox/inbox, idempotency, or saga/compensation.

For example, after saving an order, do not call a payment gateway directly and assume a database rollback will reverse the charge. Save `PAYMENT_PENDING` status and an outbox event within the transaction; let a worker call the provider with an idempotency key and update payment status in a separate transaction.

~~~mermaid
flowchart LR
    A[Place Order use case] --> T[(Order + Outbox commit)]
    T --> W[Outbox worker]
    W --> P[Payment provider]
    P --> R[Payment result]
    R --> U[Update order/payment state]
~~~

This is a multi-step workflow with intermediate states and eventual consistency. If payment fails, the system updates status or runs an appropriate compensating action. Do not describe it as a single ACID rollback spanning both database and provider.

## 8. Concurrent writes: how lost updates occur

Suppose a product has `available = 5`. Two customers concurrently order 4 units each:

1. Request A reads `available = 5`.
2. Request B also reads `available = 5`.
3. A checks stock is sufficient and computes remaining = 1.
4. B also checks stock is sufficient and computes remaining = 1.
5. Both write `available = 1`.

The final value is 1, even though 8 units were ordered in total. The system oversold stock while the data fails to reflect the units sold. This is a lost update / race condition caused by unprotected read-then-write operations.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Inventory DB
    A->>DB: Read available = 5
    B->>DB: Read available = 5
    A->>A: Check 5 >= 4
    B->>B: Check 5 >= 4
    A->>DB: Write available = 1
    B->>DB: Write available = 1
    Note over DB: Both requests accepted even though total ordered is 8
~~~

An ordinary transaction does not always prevent lost updates. Under `READ COMMITTED` isolation, two transactions can read the same value before either writes. Choose concurrency control suited to the data and business rules.

## 9. Optimistic locking with @Version

Optimistic locking assumes conflicts are infrequent. The entity carries a version field; on update, JPA checks whether the current database version still matches the version read earlier. If another transaction updated first, the second transaction fails instead of silently overwriting.

~~~java
@Entity
public class InventoryItem {
    @Id
    private UUID productId;

    private int available;

    @Version
    private long version;

    public void reserve(int quantity) {
        if (quantity <= 0 || available < quantity) {
            throw new InsufficientStockException();
        }
        available -= quantity;
    }
}
~~~

When two transactions read version 7, the first updates successfully and increments version to 8. The second tries to write expecting version 7 and receives an optimistic locking conflict. The application handles the conflict by reloading and re-evaluating business rules, or returning an error so the client can retry.

Optimistic locking fits when conflicts are rare, transactions are short, and retrying is inexpensive. It does not automatically resolve race conditions across multiple aggregates or multiple tables; identify which data must be protected together.

With JPA, `OptimisticLockException` can be thrown at flush or commit. Catching the exception right around `save` may miss errors that occur when the transaction interceptor commits. Place retries outside the transaction boundary so each attempt runs in a fresh transaction.

## 10. Pessimistic locking when records must be locked

Pessimistic locking locks rows during transaction processing so competing transactions wait or fail on timeout. With Spring Data JPA, you can use `LockModeType.PESSIMISTIC_WRITE`:

~~~java
public interface InventoryJpaRepository
        extends JpaRepository<InventoryItem, UUID> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select i from InventoryItem i
         where i.productId = :productId
        """)
    Optional<InventoryItem> findForUpdate(
            @Param("productId") UUID productId);
}
~~~

The application service loads the locked record, checks quantity, and updates inside the transaction:

~~~java
@Transactional
public void reserve(UUID productId, int quantity) {
    InventoryItem item = inventory.findForUpdate(productId)
            .orElseThrow(ProductNotFoundException::new);

    item.reserve(quantity);
    inventory.save(item);
}
~~~

The transaction holds the lock until commit or rollback. A second request must wait for the lock to be released before reading the latest state and checking remaining stock.

Pessimistic locking fits when contention is frequent and read-then-decide logic must be serialized. The trade-off is higher wait times, deadlock risk, and connection pool pressure. Keep transactions short, set reasonable timeouts, and acquire locks in a consistent order.

## 11. Atomic conditional updates in the database

For inventory operations, a conditional `UPDATE` is often clean and strong:

~~~sql
UPDATE inventory
   SET available = available - :quantity
 WHERE product_id = :productId
   AND available >= :quantity;
~~~

The database evaluates the condition and performs the update atomically for the target row. Application checks the affected row count:

- 1 row: reservation succeeded.
- 0 rows: product does not exist or insufficient stock; run an additional query to distinguish if the contract requires separate error messages.

The repository interface can express this intent:

~~~java
public interface InventoryRepository {
    boolean reserve(ProductId productId, int quantity);
}
~~~

The adapter returns `true` when exactly one row is updated. This avoids a separate read-check-write pattern. Still, validate positive `quantity` before executing SQL, guard against arithmetic overflow, and be aware of how the ORM syncs its persistence context if the same entity was already loaded earlier. Bulk updates can bypass entity state cached in the persistence context; clear/refresh or design the flow not to hold stale entities.

Not every rule can be solved with one conditional `UPDATE`. When rules span multiple aggregates or tables, combine transactions, optimistic/pessimistic locking, and database constraints.

## 12. Isolation levels and read/write anomalies

Isolation levels define to what extent a transaction sees changes made by other transactions. Exact names and behaviors vary across databases:

| Isolation level | High-level meaning | Notes |
|---|---|---|
| READ UNCOMMITTED | May read uncommitted data | Some databases do not support it or upgrade it to another level |
| READ COMMITTED | Reads only committed data | Reading the same row twice can return different values |
| REPEATABLE READ | Ensures previously read data does not change per DB semantics | Phantom handling and concurrent write behavior vary by DBMS |
| SERIALIZABLE | Attempts to produce results equivalent to serial execution | Can raise serialization failures requiring retry |

Commonly discussed anomalies include dirty reads, non-repeatable reads, phantom reads, and lost updates. Do not assume an isolation level with the same name shares identical details across PostgreSQL, MySQL, and SQL Server. Consult your database's exact semantics and test concurrency scenarios.

Raising isolation to `SERIALIZABLE` is not a default silver bullet. It can reduce concurrency and increase serialization errors requiring retries. Choose the lowest level that still protects invariants, combined with constraints, locking, or atomic updates where appropriate.

## 13. Deadlocks and resource acquisition order

Deadlocks can occur when two transactions acquire locks in opposite orders:

- Transaction A locks inventory for product X, then waits for product Y.
- Transaction B locks product Y, then waits for product X.
- Both wait on each other and the database must abort one transaction to unblock the system.

To reduce the risk:

- Access multiple records in a deterministic order, such as sorting by `productId`.
- Keep transactions short and never make HTTP calls or wait on user input while holding locks.
- Add appropriate indexes so locking queries scan and lock fewer unintended rows.
- Treat deadlocks/lock timeouts as bounded-retryable errors if the use case is safe.
- Monitor database deadlock logs and inspect actual queries and lock order.

Do not catch every database error and retry indefinitely. Syntax errors, business constraint violations, or invalid data will not vanish on retry. Only retry recognized transient errors, with bounded attempts, backoff, and jitter.

## 14. Retry the whole transaction, not an arbitrary single statement

When optimistic locking or serialization failure occurs, the current transaction has usually failed or been marked rollback-only. Do not catch the error and continue using the same persistence context and transaction to rerun part of the logic.

A safer pattern places retry logic outside the transactional bean. Each call into the transactional service creates a new transaction:

~~~java
@Service
public class PlaceOrderRetryFacade {
    private final PlaceOrderTransaction transaction;

    public PlaceOrderRetryFacade(PlaceOrderTransaction transaction) {
        this.transaction = transaction;
    }

    public PlaceOrderResult place(PlaceOrderCommand command) {
        int attempts = 0;

        while (true) {
            try {
                return transaction.execute(command);
            } catch (OptimisticLockingFailureException ex) {
                attempts++;
                if (attempts >= 3) {
                    throw ex;
                }
                // Backoff and jitter can be applied here.
            }
        }
    }
}

@Service
public class PlaceOrderTransaction {
    @Transactional
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        // Each call through the Spring proxy gets its own transaction.
        // Reload data, re-check rules, and execute the full use case.
        return doPlaceOrder(command);
    }
}
~~~

This example illustrates only the retry boundary. In real implementations, accurately identify transient database/ORM exceptions, cap total retry duration, and never retry business errors. Calling a separate transactional bean from the facade ensures the call passes through the Spring proxy; placing both methods in the same class and calling internally may not start a new transaction as expected.

Retries are only safe when the use case does not repeat external side effects. If a payment gateway was charged or an email sent before the transaction failed, retrying could trigger the side effect again. Use provider idempotency keys, outbox, or saga/compensation as appropriate.

## 15. Configurations and code patterns that easily break atomicity

| Implementation pattern | Risk | Adjustment |
|---|---|---|
| Every repository uses `REQUIRES_NEW` | One repository commits even when outer use case rolls back | Use `REQUIRED` when sharing a transaction |
| Catch exception and return success | Transaction may commit or caller gets misled | Rethrow or mark rollback-only and return accurate result |
| Repositories use different datasources under one `@Transactional` | No atomicity across two databases | Separate transaction managers, intentional distributed transaction, or saga |
| Calling HTTP providers inside a long transaction | Holds connections/locks across network waits; cannot roll back provider | Outbox/workflow and idempotency |
| Unlocked read-then-write | Lost update | Version column, lock, or conditional update |
| Retrying inside a failed transaction | Transaction may already be rollback-only | Retry from outside with a new transaction |
| Assuming `save` means commit | Errors may surface at flush/commit | Test and handle errors at transaction boundaries |

One more note: `@Transactional` typically works via Spring proxies. Invoke transactional methods through Spring-managed beans and understand actual propagation. Standard imperative transactions are bound to the current execution thread; offloading work to a new thread or `@Async` does not carry the transaction over automatically.

## 16. Testing commits, rollbacks, and concurrent writes

Unit tests with mocks verify that the Application service calls repositories properly, but they do not prove database rollbacks or locks work. Those properties require integration tests against a compatible database—ideally the same DBMS as production when behavior relies on locking/isolation.

Scenarios to test:

- **Commit:** multiple repositories update successfully and all data persists after the transaction finishes.
- **Mid-flow rollback:** first repository writes, second throws an error; after rollback, none of the transaction's changes remain.
- **Commit-time constraint:** unique/foreign key violations can appear at flush or commit; callers receive an error rather than a success response.
- **Contention:** two transactions reserve stock concurrently; total succeeded quantity does not exceed available stock.
- **Optimistic lock:** two transactions read the same version; one wins, the other receives a conflict.
- **Deadlock/serialization retry:** transient failures undergo bounded retries in fresh transactions.
- **Outbox:** business changes and outbox records commit or roll back together.

With Testcontainers, you can spin up PostgreSQL/MySQL for tests, run two concurrent requests using `ExecutorService`, and synchronize read timing with `CountDownLatch`. Once both transactions finish, query the database again in a fresh transaction to verify actual stock counts and order counts. Do not assert solely against in-memory objects held by the test.

If a test method itself carries `@Transactional` and rolls back at the end, it can mask the real commit behavior the test aims to verify. Structure test boundaries cleanly: invoke the service through its proxy, let the transaction finish, then inspect data in a new transaction.

## 17. Checklist for designing multi-repository use cases

Before finalizing a business operation updating multiple data sets, ask:

1. Which repositories participate, and do they share the same database/transaction manager?
2. On which application service is the transaction boundary placed?
3. Do repositories join with `REQUIRED` or use unintended independent propagation?
4. Does an error at any step roll back all necessary changes?
5. Are there external non-database side effects that this transaction cannot roll back?
6. Can two requests update the same data concurrently?
7. Should optimistic versioning, pessimistic locking, unique constraints, or conditional updates be used?
8. Is lock acquisition order deterministic to reduce deadlocks?
9. Are commit/flush failures handled at the caller boundary?
10. Are retries bounded, with each attempt running in a fresh transaction?
11. Do integration tests verify commit, rollback, and concurrency against an appropriate database?

Coordinating multiple repositories properly requires the application service to define the use case boundary, repositories to join the right transaction, and the database to guard concurrent writes. Commits are confirmed only when the transaction completes; rollbacks revert only resources managed by that transaction. When concurrent requests write together, apply constraints, optimistic/pessimistic locking, or atomic updates matching the invariants to protect. Explicit boundaries keep the order system free of half-written data, incorrect overwrites, and states that are hard to reconcile.
