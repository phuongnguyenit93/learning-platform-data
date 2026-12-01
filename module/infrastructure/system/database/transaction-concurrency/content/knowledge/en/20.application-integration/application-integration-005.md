# Distinguishing Independent Transactions, Participating Transactions, and SAVEPOINT

When an application calls multiple services or multiple functions that all interact with the database, the key question is not just "is there a transaction or not," but also **which transaction each piece of work shares and what scope a rollback will affect**.

There are three common ways to organize this:

- **Participating transaction:** the inner processing shares the same physical transaction with the outer caller. In Spring, this is the default behavior of `PROPAGATION_REQUIRED`.
- **Independent transaction:** the inner processing temporarily detaches from the outer transaction and opens a new physical transaction. In Spring, `PROPAGATION_REQUIRES_NEW` typically represents this approach.
- **SAVEPOINT or savepoint-based nested transaction:** the inner processing creates a marker inside the current transaction. If that part fails, it can roll back to the marker and preserve the work prior to the marker. In Spring, `PROPAGATION_NESTED` typically uses this mechanism when the transaction manager supports it.

These three approaches differ in commit timing, rollback scope, data visibility, and database resources held. Choosing the wrong one can cause auxiliary data to commit even though the main business operation failed, or cause a minor error to roll back the entire unit of work.

## 1. Physical Transactions and Logical Scopes in an Application

A physical database transaction normally begins when the connection enters transaction-managed mode, executes SQL statements, and ends with `COMMIT` or `ROLLBACK`. The database uses that transaction to guarantee atomicity and consistency for changes within its scope.

At the application layer, a business operation may pass through multiple methods:

~~~text
OrderService.placeOrder()
    |
    +--> InventoryService.reserve()
    |
    +--> PaymentRecordService.createAttempt()
    |
    +--> AuditService.record()
~~~

Each method may declare its own transaction boundary. However, having multiple annotations or multiple service calls does not mean the database automatically creates multiple independent transactions. Actual behavior depends on the propagation (transaction propagation rules) of the framework and transaction manager.

Distinguish between:

- **Logical transaction scope:** the method scope or unit of work that the application treats as a transaction.
- **Physical transaction:** the actual transaction managed by the database on a connection.
- **Savepoint:** a rollback marker residing inside an existing physical transaction.

Multiple logical scopes can participate in a single physical transaction. Conversely, a method called from inside a transaction may temporarily open a new physical transaction if propagation requires it.

## 2. Participating in an Existing Transaction: REQUIRED

In Spring, `PROPAGATION_REQUIRED` is the default propagation for `@Transactional`. If no transaction exists yet, the framework creates a new one. If a transaction already exists on the current execution flow, the called method joins that transaction.

~~~text
Caller
  BEGIN physical transaction T1
      |
      +--> Service A
      |      UPDATE Order
      |
      +--> Service B (REQUIRED)
             UPDATE Inventory
             same transaction T1
      |
  COMMIT or ROLLBACK T1
~~~

Both services share the same physical transaction. Service B does not independently `COMMIT` when its method finishes. Changes in B are only committed when the outer transaction T1 commits successfully.

### 2.1. Spring example

~~~java
@Service
public class OrderService {

    private final InventoryService inventoryService;
    private final OrderRepository orderRepository;

    public OrderService(
            InventoryService inventoryService,
            OrderRepository orderRepository) {
        this.inventoryService = inventoryService;
        this.orderRepository = orderRepository;
    }

    @Transactional
    public void placeOrder(Long productId, int quantity) {
        orderRepository.createPendingOrder(productId, quantity);

        inventoryService.reserve(productId, quantity);

        orderRepository.markReady(productId);
    }
}

@Service
public class InventoryService {

    @Transactional(propagation = Propagation.REQUIRED)
    public void reserve(Long productId, int quantity) {
        // UPDATE inventory within OrderService's transaction.
    }
}
~~~

If `OrderService` has already opened a transaction, `reserve()` joins that transaction. If `reserve()` throws an exception that triggers a rollback and the exception propagates outward, the order creation changes roll back together with it.

This is usually the right choice when the operations together form a single business unit: either all succeed together, or all fail together.

### 2.2. An inner scope can mark the transaction rollback-only

A common source of confusion: a method participating in a transaction does not have the authority to commit the shared transaction on its own. However, it can cause the shared transaction to be marked `rollback-only` when an error occurs per the framework's rollback rules.

Example:

~~~java
@Transactional
public void placeOrder() {
    orderRepository.createOrder();

    try {
        inventoryService.reserve();
    } catch (InventoryException ex) {
        // Application catches exception and continues.
    }

    auditRepository.writeAttempt();
}
~~~

Suppose `reserve()` joins the same transaction and a runtime exception causes the transaction to be marked `rollback-only`. `OrderService` catches the exception so Java continues running, yet the transaction state is no longer permitted to commit.

When the outer method ends, Spring attempts to commit, but the transaction manager detects `rollback-only` and rolls back the entire transaction. The caller may receive `UnexpectedRollbackException` indicating that the commit call could not succeed.

Therefore, **catching an exception in Java does not clear the `rollback-only` state**. If part of the work is allowed to fail while the rest still commits, choose an appropriate transaction boundary or a savepoint instead of merely catching the exception.

### 2.3. Inner transaction settings usually do not override the outer transaction

When a `REQUIRED` method joins an existing transaction, it normally inherits the caller's physical transaction. Attributes such as isolation, timeout, or `readOnly` declared on the inner method may not be applied as a fresh transaction.

For example, if the caller opens a `READ COMMITTED` transaction and the inner method declares `SERIALIZABLE` while using `REQUIRED`, that does not mean the database automatically upgrades the running transaction to `SERIALIZABLE`. To detect incompatible configurations, Spring offers the `validateExistingTransaction` option on the transaction manager.

Isolation level and timeout should be configured at the boundary that starts the physical transaction, typically the top-level orchestrating service.

## 3. Independent Transaction: REQUIRES_NEW

`PROPAGATION_REQUIRES_NEW` always requires a separate physical transaction. If an outer transaction is active, Spring temporarily suspends it, opens a new transaction for the inner method, and resumes the outer transaction after the new transaction ends.

~~~text
Caller
  BEGIN T1
  UPDATE Order
      |
      +--> Service B (REQUIRES_NEW)
      |       Suspend T1
      |       BEGIN T2
      |       INSERT AuditRecord
      |       COMMIT or ROLLBACK T2
      |       Resume T1
      |
  COMMIT or ROLLBACK T1
~~~

T1 and T2 have independent commit outcomes. If T2 commits successfully and T1 later rolls back, the data written by T2 still persists. This is the biggest difference compared to `REQUIRED` and `SAVEPOINT`.

### 3.1. Example: recording an independent processing attempt

~~~java
@Service
public class AuditService {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordAttempt(Long orderId, String action) {
        // INSERT audit record and commit in a separate transaction.
    }
}

@Service
public class OrderService {

    private final AuditService auditService;

    public OrderService(AuditService auditService) {
        this.auditService = auditService;
    }

    @Transactional
    public void approve(Long orderId) {
        auditService.recordAttempt(orderId, "APPROVE");

        // Validate and update the order.
        // If this step fails, the Order transaction can roll back.
    }
}
~~~

If `recordAttempt()` commits T2 and `approve()` subsequently rolls back T1, the audit record remains. This may be appropriate if the audit means "an approval attempt occurred," even when the approval business operation failed.

However, if the audit record means "the order was approved successfully," writing it in `REQUIRES_NEW` before T1 commits creates false data: the audit reports success while the order ultimately rolled back.

Determine the event's semantics before choosing an independent transaction. Data written in T2 can persist even if the main business operation in T1 fails.

### 3.2. An independent transaction does not see uncommitted data of the outer transaction

T2 is a different physical transaction. By default, it cannot read uncommitted changes held by T1.

Example:

1. T1 updates `Order.Status` to `APPROVING` without committing yet.
2. T1 calls a `REQUIRES_NEW` service.
3. T2 reads `Order`.
4. T2 typically sees only the previously committed state, such as `PENDING`, rather than `APPROVING`.

If T2 tries to update the same row locked by T1, T2 may block waiting for T1. But T1 is suspended waiting for T2 to finish, so the two sides can create a self-waiting situation until timeout.

This is a common design flaw: the outer transaction holds a lock on a row that the inner `REQUIRES_NEW` needs to access. Because the outer transaction cannot proceed to commit or roll back, the inner transaction cannot acquire the lock.

### 3.3. REQUIRES_NEW requires an extra connection

In a typical JDBC/Spring environment, the outer transaction holds its connection. When opening `REQUIRES_NEW`, the transaction manager usually needs another connection for the new physical transaction.

If many concurrent requests hold an outer transaction and then call `REQUIRES_NEW`:

~~~text
Connection pool has 10 connections

10 requests:
  each request holds 1 connection for T1
  each request calls REQUIRES_NEW and needs a second connection

Pool has no free connections left.
Requests wait for a new connection.
All T1s keep holding connections and wait for T2s to finish.
~~~

Connection pool starvation or a pool-level deadlock can occur. Size the pool according to concurrency and nested independent transactions, while avoiding holding outer transactions for long durations. Increasing pool size is not a substitute for reviewing the design, since load can grow and the database still has resource limits.

### 3.4. When should REQUIRES_NEW be used?

Consider it when the sub-work genuinely needs to persist independently of the outer transaction's outcome, such as:

- Recording an attempt or failure event that business requirements mandate saving even if the main transaction rolls back.
- Saving an independent checkpoint for a workflow with an explicit recovery design.
- Writing a technical record that does not depend on uncommitted data from the outer transaction.

Do not use it merely to "avoid rollback" for a critical step of the same business operation. If that step must succeed or fail with the order, it should join the main transaction.

For events that must be emitted after the main transaction commits, Transactional Outbox is usually more suitable: write the event in the same transaction as the business data, then let a publisher send it once committed. `REQUIRES_NEW` does not inherently guarantee the event reflects T1's committed state.

## 4. SAVEPOINT: Partial Rollback Within the Same Transaction

`SAVEPOINT` creates a marker inside an open transaction. If part of the work fails, the application can roll back to that marker, discarding changes made after the marker while keeping changes made before it.

~~~text
Physical transaction T1
BEGIN
  UPDATE Order
  SAVEPOINT S1
      |
      +--> INSERT OptionalDetail
      +--> UPDATE OptionalCounter
      |
      +--> Error occurs
           ROLLBACK TO S1
           Discard changes after S1
  Continue other operations
COMMIT T1
~~~

`SAVEPOINT` does not create a new physical transaction and does not commit independently. All remaining work still belongs to transaction T1.

If T1 eventually rolls back, both changes before and after the savepoint are discarded. If T1 commits, the changes remaining after savepoint handling commit together.

### 4.1. SQL example

PostgreSQL syntax:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PROCESSING'
WHERE order_id = 1001;

SAVEPOINT optional_step;

INSERT INTO order_optional_detail(order_id, note)
VALUES (1001, 'Special handling');

-- If the optional part fails:
ROLLBACK TO SAVEPOINT optional_step;

-- Transaction is still active; execution can continue.
UPDATE orders
SET processed_at = CURRENT_TIMESTAMP
WHERE order_id = 1001;

RELEASE SAVEPOINT optional_step;

COMMIT;
~~~

`ROLLBACK TO SAVEPOINT` only undoes changes made after the marker. The transaction remains open and the caller can continue if the error is handled appropriately.

`RELEASE SAVEPOINT` removes the marker name when rolling back to it is no longer needed. Releasing does not commit the transaction. The final `COMMIT` ends the physical transaction.

If multiple savepoints exist, they form ordered markers. Rolling back to a savepoint discards operations after that marker; savepoints created after that marker are also no longer usable.

### 4.2. JDBC example

JDBC exposes the `Savepoint` API on `Connection`:

~~~java
Connection connection = dataSource.getConnection();

try {
    connection.setAutoCommit(false);

    updateOrder(connection, orderId);

    Savepoint savepoint =
        connection.setSavepoint("before_optional_step");

    try {
        insertOptionalDetail(connection, orderId);
        updateOptionalCounter(connection, orderId);

        connection.releaseSavepoint(savepoint);
    } catch (SQLException optionalFailure) {
        connection.rollback(savepoint);

        // Handle optional part failure.
        // Outer transaction remains open.
    }

    updateOrderCompletion(connection, orderId);
    connection.commit();

} catch (Exception failure) {
    connection.rollback();
    throw failure;
} finally {
    connection.close();
}
~~~

This example assumes the driver and database support savepoints. In a Spring application, do not grab another connection from `DataSource` to create a savepoint if you want it to belong to the managed transaction. Use the transaction manager or the connection already bound to the current transaction; otherwise the savepoint may end up on a different connection/transaction.

When using Spring JDBC, `JdbcTemplate` and the appropriate transaction manager help ensure the connection participating in the active transaction is used.

### 4.3. SAVEPOINT is not an independent transaction

| Property | SAVEPOINT | REQUIRES_NEW |
|---|---|---|
| Physical transaction | Uses existing transaction | Creates a new transaction |
| Connection | Usually shares the same connection | Usually needs a separate connection |
| Rollback of inner part | Can roll back to savepoint | Rolls back inner transaction |
| Commit of inner part | Cannot commit separately | Can commit independently |
| Outer rollback | Discards both pre- and post-savepoint changes in T1 | Does not undo changes committed in T2 |
| Locks and resources | Belong to the same transaction | Separate transaction; outer may still hold locks |
| Purpose | Allow an optional step to fail while the overall transaction continues | Persist work with an independent commit lifecycle |

If data must survive after the outer transaction rolls back, `SAVEPOINT` does not meet that requirement. If you only want to discard a subset of operations and continue the overall transaction, `REQUIRES_NEW` may introduce overly independent semantics and unnecessary overhead.

## 5. Spring Propagation: Comparing the Options

Spring provides several propagation modes. The three most important to distinguish are `REQUIRED`, `REQUIRES_NEW`, and `NESTED`.

| Propagation | Active Transaction Exists | No Active Transaction Exists |
|---|---|---|
| `REQUIRED` | Joins existing transaction | Creates a new transaction |
| `REQUIRES_NEW` | Suspends existing transaction, creates a new one | Creates a new transaction |
| `NESTED` | Creates a savepoint in existing transaction if supported | Creates a new transaction |
| `SUPPORTS` | Joins if active; otherwise runs non-transactionally | Runs non-transactionally |
| `MANDATORY` | Requires active transaction; throws error if none | Throws error |
| `NOT_SUPPORTED` | Suspends existing transaction and runs non-transactionally | Runs non-transactionally |
| `NEVER` | Throws error if a transaction is active | Runs non-transactionally |

`NESTED` is not always available. It depends on the transaction manager and the resource's savepoint support. If no transaction currently exists, `NESTED` usually behaves like `REQUIRED` and opens a new transaction.

### 5.1. REQUIRED: commit together, roll back together

Use when services are steps of the same business operation and must have an atomic outcome. Note that an error in an inner scope can mark the shared transaction `rollback-only`.

### 5.2. REQUIRES_NEW: independent commit

Use when inner data has its own standalone meaning and must persist even if the outer transaction rolls back. Account for connection pool sizing, locks held by the outer transaction, and the fact that the inner transaction does not see the outer transaction's uncommitted data.

### 5.3. NESTED: partial rollback

Use when the outer transaction must still continue if a child step fails, and the database/transaction manager supports savepoints. Do not use if the child step must commit independently.

## 6. Spring NESTED and Transaction Manager Limitations

`PROPAGATION_NESTED` is typically implemented via a JDBC savepoint inside the same physical transaction. Specific behavior depends on the transaction manager:

- `DataSourceTransactionManager` supports nested transactions based on JDBC savepoints when the driver/database supports them.
- `JpaTransactionManager` does not support nested transactions by default. Even if savepoints are enabled, a savepoint only controls JDBC connection state; the JPA/Hibernate persistence context is not necessarily restored to match. Therefore, do not assume rolling back a savepoint will revert every entity managed in the `EntityManager`.
- JTA transaction managers typically do not provide savepoint-style nested transactions via `NESTED` propagation. Check your specific implementation.

Declaration example:

~~~java
@Service
public class OptionalDetailService {

    @Transactional(propagation = Propagation.NESTED)
    public void addOptionalDetail(Long orderId) {
        // SQL statements inside the savepoint scope.
    }
}
~~~

If invoked while `OrderService` has an active transaction, Spring creates a savepoint before the nested execution. If the nested method fails and the exception is handled by the caller, the outer transaction can continue after the nested part rolls back to the savepoint.

If the exception continues propagating out of the outer method and causes the outer transaction to roll back, the entire transaction still fails as normal. A savepoint does not force the outer transaction to commit.

### 6.1. NESTED and the JPA persistence context

JPA/Hibernate maintains entity state in the persistence context. A JDBC savepoint is only a marker on the database connection. When rolling back to a savepoint, in-memory object state may still contain modifications that the database undid.

Example:

1. An `Order` entity is loaded into the `EntityManager`.
2. The nested scope modifies the entity and flushes SQL.
3. The nested scope rolls back to the savepoint.
4. The database returns to its pre-savepoint state.
5. The entity object in the persistence context may still carry the modified values.

If you keep using that entity, a later flush could write those changes back or produce desynchronized state between memory and the database.

With JPA, exercise caution when using `NESTED`. You may need to clear/refresh the persistence context or implement the savepoint portion with plain JDBC inside a controlled boundary. Do not treat `NESTED` as a complete partial rollback of all application state.

## 7. Exceptions, Rollback Rules, and Error Handling

Propagation decides whether transactions are shared or separated. Rollback rules decide which errors cause a transaction to roll back. These two concerns are related but not identical.

In Spring, by default `@Transactional` usually rolls back on `RuntimeException` and `Error`; checked exceptions do not automatically trigger rollback unless an appropriate `rollbackFor` is configured.

Example:

~~~java
@Transactional(rollbackFor = PaymentException.class)
public void processOrder() throws PaymentException {
    // ...
}
~~~

If an exception is caught and not propagated past the transaction interceptor, the framework may not see the exception to apply rollback rules. Yet the transaction may already have been marked `rollback-only` by another participating scope.

Guiding principles:

- Do not catch an exception and assume the transaction is guaranteed to still be committable.
- Check whether the exception came from a `REQUIRED`, `REQUIRES_NEW`, or `NESTED` scope.
- With `REQUIRED`, an error in an inner scope can mark the shared transaction `rollback-only`.
- With `REQUIRES_NEW`, the inner transaction can roll back independently; the outer transaction can continue if the caller handles the error.
- With `NESTED`, rolling back to a savepoint can allow the outer transaction to continue, but only if the exception is handled and the outer transaction state remains valid.
- If the database has already marked the transaction uncommittable, a savepoint does not automatically revive it.

In JDBC, after certain SQL errors, transaction state depends on the DBMS. PostgreSQL, for instance, marks the current transaction as aborted after an SQL error until a rollback or a rollback to a valid savepoint. Therefore, if you want to continue after an error in a child step, set the savepoint before the step that might fail and roll back to the savepoint properly.

## 8. Scenarios Prone to Choosing the Wrong Propagation

### 8.1. Writing an audit log in REQUIRES_NEW that claims the business action succeeded

If the audit commits before the outer transaction commits, the audit can persist while the main change rolls back. Distinguish "attempted" from "completed." If an event should only be emitted after the business change commits, write to an outbox in the main transaction and publish after commit.

### 8.2. Using REQUIRES_NEW to evade rollback-only

An inner service using `REQUIRES_NEW` can commit independently, but that does not make the entire business workflow safe. If the inner service writes state dependent on uncommitted outer data, it may read stale state or block on locks held by the outer transaction.

### 8.3. Using NESTED expecting the inner commit to survive an outer rollback

Savepoints do not create independent commits. When the outer transaction rolls back, all changes inside the same physical transaction roll back, including the inner work past the savepoint.

### 8.4. Using REQUIRED expecting inner errors not to affect the outer transaction

If the inner scope joins the shared transaction and marks it `rollback-only`, catching the exception in the outer scope does not restore the transaction to a committable state. If the child step is truly optional, consider `NESTED` with savepoints or model the workflow with appropriate intermediate states.

### 8.5. Calling a transactional method internally on the same object

In Spring's default proxy configuration, calls from one method to another within the same instance (self-invocation) do not pass through the proxy. Consequently, `@Transactional` on the internally called method may not be applied; `REQUIRES_NEW` or `NESTED` propagation may not take effect as expected.

Example:

~~~java
@Service
public class OrderService {

    public void process() {
        this.writeAudit(); // Self-invocation
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeAudit() {
        // Annotation may not be triggered through the proxy.
    }
}
~~~

Move the transactional logic to another Spring bean and invoke it through the proxy, or use programmatic transaction management appropriately. Do not rely on annotations if the call bypasses transaction management.

## 9. Thread-Bound Transactions and Async Boundaries

In the standard imperative Spring model, transaction context is bound to the current thread. A task executed via `@Async`, an executor, or a new thread does not automatically join the calling thread's transaction.

~~~text
Thread A
  BEGIN T1
  dispatch async task
  COMMIT T1

Thread B
  run async task
  does not automatically join T1
~~~

If an async task needs a transaction, it must open its own transaction on the executing thread or use a different coordination mechanism. Do not assume the outer transaction will wait for the task to finish or roll back with the task just because the call was initiated inside a `@Transactional` method.

With Spring reactive, transaction context is propagated via Reactor Context rather than imperative `ThreadLocal`. Do not blindly apply thread-bound transaction assumptions to reactive pipelines; use the reactive transaction manager and corresponding APIs.

## 10. Choosing a Mechanism by Business Intent

| Need | Usually Appropriate Choice | Reason |
|---|---|---|
| Creating Order and deducting Inventory must succeed together | `REQUIRED` | Same physical transaction; simultaneous rollback |
| An optional step can fail while earlier work proceeds | `NESTED`/`SAVEPOINT` if resource supports it | Roll back post-savepoint work; outer can continue |
| Recording an attempt even if the main workflow rolls back | `REQUIRES_NEW` | Auxiliary record can commit independently |
| Writing an event to be emitted only when the main workflow commits | `REQUIRED` + Outbox | Event and business changes commit together |
| Inner needs to read uncommitted changes of outer | `REQUIRED` | Same transaction sees its own changes |
| Inner must commit separately yet needs data outer just modified | Revisit the design | `REQUIRES_NEW` cannot see uncommitted data and may block on outer's locks |
| Operation that can run non-transactionally if caller has no transaction | `SUPPORTS` | Joins if active, otherwise runs non-transactionally |
| Caller must provide an active transaction | `MANDATORY` | Detects incorrect call boundaries early |
| Temporarily run outside an active transaction | `NOT_SUPPORTED` | Suspends current transaction for the method scope |

Base the decision on this question: if the child step succeeds and the outer step then fails, should the child step's data be allowed to persist? If the answer is no, you usually need the same transaction or a savepoint. If yes, `REQUIRES_NEW` may fit, provided the child step does not rely on the outer transaction's uncommitted changes.

## 11. End-to-End Example: Processing an Order with an Optional Step

Suppose an order-creation workflow has three parts:

1. Create `Order` and reserve `Inventory`: mandatory to succeed together.
2. Record special packaging details: optional, can be skipped if invalid.
3. Record a notification send attempt: needs to be saved separately for operations.

This can be designed as:

~~~text
OrderService (REQUIRED, T1)
  |
  +--> INSERT Order
  |
  +--> InventoryService (REQUIRED, T1)
  |      UPDATE Inventory
  |
  +--> PackagingService (NESTED, savepoint S1)
  |      INSERT PackagingDetail
  |      If error: roll back to S1
  |      Outer continues if business logic permits
  |
  +--> NotificationAttemptService (REQUIRES_NEW, T2)
         INSERT NotificationAttempt
         COMMIT T2

OrderService COMMIT or ROLLBACK T1
~~~

Verify the semantics of `NotificationAttempt`. If it records "send attempted," persisting even when `Order` rolls back may be valid. If it records "order notification sent successfully," emit the event after commit or use an Outbox to avoid false state.

If `PackagingService` uses JPA and the transaction manager does not properly support nested savepoints, redesign the optional step: save state to be processed later, use constraints, or use a separate business transaction with clear semantics. Do not assume `NESTED` can always partially roll back every kind of state in the persistence context.

## 12. Principles to Remember

- Multiple `@Transactional` methods can participate in a single physical transaction; the annotation does not automatically create a new transaction.
- `REQUIRED` joins an existing transaction or creates a new one if none exists; changes commit/roll back with the physical transaction.
- An inner `REQUIRED` scope can mark the shared transaction `rollback-only`; catching an exception does not automatically clear this state.
- `REQUIRES_NEW` suspends the outer transaction and opens a separate physical transaction; the inner one can commit even if the outer rolls back.
- `REQUIRES_NEW` usually requires a separate connection and can block on locks held by the outer transaction.
- `SAVEPOINT` creates a rollback marker within the same transaction; it does not commit independently.
- `NESTED` usually uses a savepoint if supported by the transaction manager and resource; if no transaction exists yet, it usually opens a new transaction.
- An outer rollback discards all changes remaining in the same physical transaction, including work before or after a savepoint.
- `JpaTransactionManager` does not support nested transactions by default; a JDBC connection savepoint also does not automatically restore the persistence context.
- Rollback rules depend on exception type and configuration; understand what state the transaction is in after an error.
- Self-invocation in Spring proxy mode can prevent `@Transactional` and propagation on internal methods from being applied.
- Standard imperative transactions are bound to a thread; async tasks do not automatically join the calling thread's transaction.
- Use `REQUIRED` for an atomic business unit, `NESTED` for controlled partial rollback, and `REQUIRES_NEW` only when the sub-work requires an independent commit lifecycle.

Participating in a transaction, opening an independent transaction, and creating a `SAVEPOINT` all help structure work at the application layer, yet they produce three distinct rollback scopes. Identify which data must live together, which data may persist independently, and which parts can be skipped before choosing propagation. When those boundaries match the business semantics, commit and rollback behavior becomes much more predictable.

