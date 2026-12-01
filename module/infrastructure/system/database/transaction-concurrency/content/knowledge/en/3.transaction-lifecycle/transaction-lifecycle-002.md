# Autocommit and Explicit Transactions

## 1. Why Does the Transaction Boundary Matter?

An application often executes multiple SQL statements to complete a single business operation. For example, when placing an order, the system must deduct inventory, create the order, and save the line items. If each statement is finalized independently, an error during order creation can leave inventory deducted with no corresponding order.

This is a **transaction boundary** problem: which changes must be accepted or discarded together?

In relational databases, two common modes of operation are:

- **Autocommit:** each statement is processed and completed in its own transaction, unless an explicit transaction is already open or special DBMS rules apply.
- **Explicit transaction:** the application proactively starts a unit of work, runs multiple operations, and then decides to `COMMIT` or `ROLLBACK`.

This distinction directly affects **atomicity, the transaction lifecycle, change visibility, and how concurrent transactions compete**. Understanding autocommit means understanding *who decides when a transaction ends*.

### Opening example

Suppose 5 units of a product remain. A user orders 2 units:

```sql
UPDATE inventory
SET available = available - 2
WHERE product_id = 10 AND available >= 2;

INSERT INTO orders (customer_id, status)
VALUES (101, 'CREATED');
```

If the `UPDATE` succeeds and auto-commits, but the `INSERT` fails, the stock count has decreased without an order being created. By contrast, if both statements belong to **the same transaction**, an error during order creation can lead to rolling back the inventory deduction as well.

A transaction does not replace the application's responsibility to validate whether the order is valid. The application must still check affected row counts, enforce constraints, and handle concurrency conflicts.

## 2. Key Milestones in the Transaction Lifecycle

Before comparing the two modes, it helps to distinguish the states:

1. **Begin transaction:** a read/write scope is established. The DBMS may actually start the transaction upon receiving `BEGIN`, when the first SQL statement runs, or when the driver requires one, depending on the engine and API.
2. **Active:** read, insert, update, and delete statements run within the same scope. Uncommitted changes are managed under the DBMS's transaction mechanism.
3. **Commit:** the transaction is accepted. Confirmed changes become published data according to the system's isolation and replication rules.
4. **Rollback:** uncommitted changes made by the transaction are discarded.
5. **End:** the old transaction is no longer active; the connection session can start a new transaction or return to autocommit mode.

A typical transaction:

```text
Begin transaction
       |
       v
Execute SQL
       |
       +---------------------+
       |                     |
   Valid, work done        Error / condition not met
       |                     |
       v                     v
     COMMIT                ROLLBACK
       |                     |
       +----------+----------+
                  |
                  v
           Transaction ends
```

**`COMMIT` does not mean "an SQL statement finished executing."** An SQL statement inside an open transaction may execute successfully while its changes remain uncommitted. Conversely, once committed, a `ROLLBACK` in a subsequent transaction cannot undo records confirmed by the earlier transaction.

## 3. What Is Autocommit?

In autocommit mode, each standalone SQL statement is normally executed in its own transaction and, if it succeeds, that transaction is committed automatically. If the statement fails, the DBMS performs a rollback according to the statement and engine rules.

You can picture it as:

```text
SQL Statement A
    |
    v
[Transaction A: run A -> auto-COMMIT]
    |
    v
SQL Statement B
    |
    v
[Transaction B: run B -> auto-COMMIT]
```

This explains why autocommit is convenient when only a single independent statement is needed. It also explains the risk when multiple SQL statements must succeed together.

### 3.1. Example of two independent statements

Suppose the following two statements are sent in autocommit mode with no explicit transaction open:

```sql
UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

UPDATE accounts
SET balance = balance + 100
WHERE id = 2;
```

After the first statement succeeds, the debit may already be **permanently committed per the DBMS's guarantees** before the second statement even starts. If the second statement fails, a later `ROLLBACK` cannot automatically undo the committed debit.

You could write another `UPDATE` statement to compensate, but that is **a new business operation**, which can face concurrency races, fail in turn, or distort accounting history. For changes that must be atomic, they must be placed in one transaction from the start.

### 3.2. A single statement still has a transaction

Autocommit does not mean the DBMS "skips transactions" or ACID. An auto-committed `INSERT` or `UPDATE` still executes using the transactional mechanism supported by the engine.

The key takeaway is that **the default atomic unit is typically only the current statement**, not the entire sequence of statements in an application function, an HTTP request, or a block of code between two comments.

### 3.3. `SELECT` queries also have a transaction scope

In many transactional DBMSs, a `SELECT` running under autocommit is processed within a read/transaction scope that exists only for the duration of the statement. Data snapshots, read locks, or resource release timing depend on the engine and isolation level.

For example:

```sql
SELECT SUM(amount) FROM payments WHERE status = 'SUCCESS';
SELECT COUNT(*) FROM payments WHERE status = 'SUCCESS';
```

If these two queries run individually under autocommit, another transaction may commit between them. The sum and the count may then reflect **two different states of the data**. If a report requires a consistent snapshot, consider a multi-statement transaction with an appropriate isolation level/snapshot mechanism; merely wrapping them in `BEGIN` while keeping `READ COMMITTED` does not always pin the snapshot across statements.

## 4. What Is an Explicit Transaction?

With an explicit transaction, the application explicitly defines the start and end points. Familiar syntax:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

UPDATE accounts
SET balance = balance + 100
WHERE id = 2;

COMMIT;
```

Both `UPDATE` statements are placed in the same transaction. If an error occurs or a business condition fails, the application must execute `ROLLBACK` instead of `COMMIT`:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 1;

-- If it turns out the operation cannot be completed:
ROLLBACK;
```

The SQL snippets above illustrate the boundary mechanism. A real money transfer must verify a positive amount, account existence, valid balances, affected row counts, and handle conflicts. Simply grouping two `UPDATE` statements in a transaction is not enough to prove the business logic is correct.

### 4.1. Three defining characteristics

**First, the group of changes is committed or rolled back together.** If the work is invalid, do not finalize half the result.

**Second, consecutive statements in the same transaction can share lock context, snapshot, and isolation level.** Exactly which data is visible still depends on the DBMS and isolation level, not solely on using `BEGIN`.

**Third, the transaction ends when the application decides.** While it remains open, the DBMS may hold locks, versions, resources, or required state. Leaving transactions open too long prevents other transactions from making progress.

### 4.2. Ending commands and consequences

| Action | Transactional outcome |
| --- | --- |
| `BEGIN` / `START TRANSACTION` | Begins an explicit transaction scope per DBMS syntax. |
| `COMMIT` | Accepts all pending changes of the current transaction. |
| `ROLLBACK` | Discards uncommitted changes in the current transaction. |
| Connection lost while transaction is uncommitted | The DBMS normally aborts the open transaction once it detects the session ended; detection and cleanup may not be instantaneous. |
| Connection lost right at `COMMIT` | The application may not know whether the transaction committed; verify by business ID rather than blindly retrying. |

Closing a connection should not be treated as a reliable rollback command across all drivers. **Always explicitly commit or roll back when the application owns the transaction**, including on error paths.

## 5. Comparing Autocommit and Explicit Transactions

| Criterion | Autocommit (no explicit transaction open) | Explicit transaction |
| --- | --- | --- |
| Typical boundary | A single standalone statement | One or more statements grouped by the application |
| Who ends it? | DBMS/driver auto-commits when the statement succeeds | The application issues `COMMIT` or `ROLLBACK` |
| When the second statement fails | The first statement may already be committed | Uncommitted steps in the same transaction can be rolled back |
| Lock and state duration | Usually brief, per SQL statement | May span multiple SQL statements |
| Consistency across multiple reads | May observe different snapshots between statements | Depends on isolation level; can establish a consistent snapshot |
| Application-side complexity | Simple for independent operations | Requires managing errors, rollbacks, connections, and retries |
| Best suited for | Single reads, independent single writes, compatible admin tasks | Transfers, multi-table updates, writes forming one business unit |

**Autocommit and explicit transactions are not fundamentally different kinds of transactions.** They differ primarily in **how the boundary is defined and controlled**.

## 6. End-to-End Example: Placing an Order and Deducting Inventory

Suppose the `inventory` table stores available stock and the `orders` table stores orders. Three units remain, and a buyer orders 2.

### 6.1. Error-prone approach using autocommit

```sql
-- Statement 1: runs independently and auto-commits
UPDATE inventory
SET available = available - 2
WHERE product_id = 20
  AND available >= 2;

-- Statement 2: also runs independently and auto-commits
INSERT INTO orders (customer_id, product_id, quantity)
VALUES (501, 20, 2);
```

Statement 1 succeeds, leaving 1 unit in stock. If Statement 2 hits a constraint violation or drops the connection before being sent, the database keeps inventory at 1 with no order record.

Even if Statement 1 updates **0 rows** because stock is depleted, Statement 2 can still create an order if the application ignores the affected row count.

### 6.2. Placing them under the same explicit boundary

Business flow:

```text
Receive request to order 2 items
    |
    v
BEGIN
    |
    v
UPDATE inventory
SET available = available - 2
WHERE product_id = 20 AND available >= 2
    |
    +-- affected_rows != 1 --> ROLLBACK --> reject order
    |
    v
INSERT INTO orders (...)
    |
    +-- any error -----------> ROLLBACK --> return error / controlled retry
    |
    v
COMMIT
    |
    v
Confirm order succeeded
```

The core SQL can be expressed as:

```sql
BEGIN;

UPDATE inventory
SET available = available - 2
WHERE product_id = 20 AND available >= 2;

-- The application must verify that exactly 1 row was updated.
-- Otherwise, ROLLBACK immediately and do not run INSERT.

INSERT INTO orders (customer_id, product_id, quantity)
VALUES (501, 20, 2);

COMMIT;
```

This is a **sequence pattern**, not a script that handles error branches automatically if pasted wholesale into an SQL client. Checking the row count and deciding to roll back must be done by the application, a stored procedure, or equivalent control logic.

### 6.3. What if two people order at the same time?

T1 and T2 both order 2 items while only 3 remain in stock. The statement `UPDATE ... WHERE available >= 2` both checks the condition and deducts stock in one conditional write. On an appropriate transactional engine, the two transactions contending for this row will be coordinated so they do not both subtract 2 from a quantity only sufficient for one order.

- The winning transaction updates 1 row and can proceed to create the order.
- The other transaction may wait, receive a conflict error, or update 0 rows depending on the DBMS/isolation level.
- The application must handle the outcome properly and not accept the order if inventory deduction failed.

**`BEGIN` and `COMMIT` guarantee the atomic scope; the conditional update protects the inventory invariant at the point of contention.** Both solve different parts of the problem.

## 7. Enabling/Disabling Autocommit in Applications and DBMSs

### 7.1. Autocommit mode usually belongs to the connection session

A DB connection carries settings such as isolation level, autocommit, and transaction state. Two connections in the same program can be in different states.

Never infer that because "autocommit is enabled somewhere in the application," all queries across all connections share a single scope. Likewise, a `BEGIN` on connection A **does not automatically include** commands run on connection B.

### 7.2. PostgreSQL

Clients such as `psql` and drivers typically provide client-side autocommit modes. When enabled, individual statements are sent and completed in their corresponding transaction scope. PostgreSQL supports explicit control via `BEGIN`, `COMMIT`, and `ROLLBACK`:

```sql
BEGIN;
UPDATE accounts SET balance = balance - 50 WHERE id = 1;
UPDATE accounts SET balance = balance + 50 WHERE id = 2;
COMMIT;
```

In `psql`, `\set AUTOCOMMIT off` is a **client-tool setting**, not a PostgreSQL server parameter like `SET autocommit = 0`. When a statement raises an error inside a PostgreSQL transaction, the transaction usually enters an aborted/error state and subsequent statements cannot run normally until `ROLLBACK` (or handling via a savepoint if appropriate).

### 7.3. MySQL with InnoDB

In a standard MySQL/InnoDB session, the session variable `autocommit` is enabled by default, so standalone statements are committed automatically. You can inspect its status with:

```sql
SELECT @@autocommit;
```

Start an explicit transaction with:

```sql
START TRANSACTION;

UPDATE accounts SET balance = balance - 50 WHERE id = 1;
UPDATE accounts SET balance = balance + 50 WHERE id = 2;

COMMIT;
```

MySQL also supports setting session autocommit:

```sql
SET autocommit = 0;
-- Operations belong to the session-managed transaction.
-- After COMMIT/ROLLBACK, the session remains in autocommit-off mode.
COMMIT;

SET autocommit = 1;
```

Toggling the mode can have **unintended commit side effects** (especially when re-enabling autocommit while a transaction is still active). Therefore, understand the exact semantics of the command and prefer a consistent transaction management strategy via your driver or framework.

Do not assume every MySQL table engine rolls back like InnoDB; non-transactional engines behave differently.

### 7.4. SQL Server and other systems

SQL Server supports `BEGIN TRANSACTION` / `COMMIT TRANSACTION` / `ROLLBACK TRANSACTION` syntax and a mode called `IMPLICIT_TRANSACTIONS`. This mode must be understood in SQL Server's terms; it is **not completely identical** to what every driver or DBMS calls "autocommit off."

Oracle and other systems also differ in transaction management commands and implicit commit triggers. When writing SQL or integrating an ORM, verify the exact **engine, driver, client, and connection scope** before assuming default behavior.

### 7.5. JDBC: `setAutoCommit(false)`

In Java/JDBC, `Connection` provides an API to control autocommit:

```java
try (Connection connection = dataSource.getConnection()) {
    boolean previousAutoCommit = connection.getAutoCommit();
    try {
        connection.setAutoCommit(false);

        // SQL statements executed on this exact connection
        // participate in the same transaction.
        performFirstUpdate(connection);
        performSecondUpdate(connection);

        connection.commit();
    } catch (SQLException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    } finally {
        connection.setAutoCommit(previousAutoCommit);
    }
}
```

This pattern **illustrates the JDBC transaction scope**, where `performFirstUpdate` and `performSecondUpdate` represent application operations to implement. A production implementation must carefully handle commit errors or connection-state restoration failures, ensure only healthy connections are returned to the pool, and distinguish retryable errors.

Key points to understand:

- `connection.setAutoCommit(false)` causes subsequent statements on this connection to participate in an application-managed transaction per JDBC/driver rules.
- `connection.commit()` finalizes the current transaction's changes; `connection.rollback()` discards unconfirmed changes.
- If a repository opens **another connection** on its own, operations on that connection do not automatically join the transaction just created.
- Switching `setAutoCommit(true)` while a transaction is still open may trigger a commit per JDBC/driver semantics. Always finish the transaction before restoring the state.
- When using a connection pool, the connection's state must be reset or properly managed by the pool/framework.

## 8. Framework-Managed Transactions

In Spring, the familiar pattern is declaring a business scope with `@Transactional`:

```java
@Service
public class OrderService {
    private final InventoryRepository inventoryRepository;
    private final OrderRepository orderRepository;

    public OrderService(
            InventoryRepository inventoryRepository,
            OrderRepository orderRepository) {
        this.inventoryRepository = inventoryRepository;
        this.orderRepository = orderRepository;
    }

    @Transactional
    public void placeOrder(long productId, int quantity, long customerId) {
        int changed = inventoryRepository.decreaseIfAvailable(
                productId, quantity);

        if (changed != 1) {
            throw new IllegalStateException("Insufficient stock");
        }

        orderRepository.create(customerId, productId, quantity);
    }
}
```

With an appropriate transaction manager configured, the framework opens or joins a transaction, binds the connection/context to the execution flow, and decides commit/rollback based on the method's outcome. The example above assumes the repository methods use the right data source and transaction manager rather than committing on separate connections.

Some practical limitations:

- **`@Transactional` does not automatically cover multiple DBs or HTTP calls.** A second data source requires a dedicated coordination mechanism if cross-system guarantees are needed.
- **Rollback rules depend on the framework:** in default Spring, runtime exceptions and `Error` normally trigger rollback; checked exceptions require configuration if rollback is desired. Never assume every exception type triggers rollback automatically.
- **Invocation/proxy:** in standard proxy configurations, calling a `@Transactional` method from another method on the same object may bypass interception, so the desired transaction is not created.
- **Do not keep a transaction open while waiting on HTTP calls, message brokers, or users** without a dedicated orchestration design.
- With async execution or thread switching, the transaction context does not automatically follow every task; check the actual framework mechanics.

Thus, annotations manage boundaries at the application layer. To know which SQL statements actually execute inside a transaction, you must understand how the framework binds repository calls to connections.

## 9. Autocommit, Isolation Levels, and Data Visibility

**Autocommit answers "when does the transaction end?"** Meanwhile, **isolation level** answers "how is an active transaction allowed to observe the effects of other transactions?"

Suppose T1 wants to read the order count and total revenue:

```sql
SELECT COUNT(*) FROM orders WHERE status = 'PAID';
SELECT SUM(total_amount) FROM orders WHERE status = 'PAID';
```

If each query runs in autocommit, T2 could insert a new order and commit between the two queries. T1 could then read the count from the old state and the revenue from the new state.

Switching to an explicit transaction:

```sql
BEGIN;
SELECT COUNT(*) FROM orders WHERE status = 'PAID';
SELECT SUM(total_amount) FROM orders WHERE status = 'PAID';
COMMIT;
```

This **does not automatically** guarantee both reads see the same snapshot. For instance, in many engines under `READ COMMITTED`, each statement can acquire a fresh snapshot. If an entire report requires one consistent point-in-time view, you must choose an isolation level or snapshot mechanism suitable for your DBMS.

### 9.1. Relevant isolation levels

| Isolation level | Effect when multiple reads run inside one transaction |
| --- | --- |
| `READ UNCOMMITTED` | Under the standard model, may allow reading uncommitted data; in practice many DBMSs implement it differently. |
| `READ COMMITTED` | Does not read uncommitted changes; two consecutive reads can still see different commits. |
| `REPEATABLE READ` | Protects repeated reads as defined by the engine; verify the engine's snapshot, phantom, and write skew semantics. |
| `SERIALIZABLE` | Committed transactions correspond to a valid serial execution order; may require retries when the DBMS reports serialization conflicts. |

Do not choose an isolation level just to "run fast." State clearly which data must be consistent within **a single business decision**.

### 9.2. Commit and visibility do not mean "data is visible everywhere"

When a transaction commits, finalized changes become observable to other transactions according to isolation rules. However:

- A transaction holding an older snapshot may continue reading the older version.
- Asynchronous read replicas may receive changes after a replication lag.
- Application caches or search indexes may need separate updates.

Therefore, "committed" does not automatically guarantee that every query or downstream system sees the change immediately.

## 10. When Do Errors Occur?

Let's divide the lifecycle into three stages: **before commit, during commit, and after commit**.

### 10.1. Errors before commit

For example, after deducting inventory, the order creation statement violates a `UNIQUE` constraint. If both operations belong to one transaction, the application can roll back and discard the unconfirmed stock deduction.

However, SQL error handling differs across DBMSs. For example, certain errors in PostgreSQL put the entire transaction into an aborted state; the application must roll back or return to a valid savepoint before proceeding. Do not assume all DBMSs allow running more SQL after an error.

### 10.2. Errors right at commit

A harder case: the application sends `COMMIT` but loses the connection before receiving a response. There are at least two possibilities:

1. The DBMS already finalized the data, and only the response was lost.
2. The DBMS did not finalize it or aborted the transaction.

The application **cannot reliably deduce from a network error** that the transaction rolled back. Blindly retrying the entire money transfer without idempotency risks transferring twice.

A safe design typically uses a **unique business request ID** stored with a `UNIQUE` constraint inside the same transaction, so after an ambiguous error you can query and determine whether the request already completed.

### 10.3. Errors after commit

Once commit has succeeded, you cannot use the old transaction's rollback to undo the changes. If sending a confirmation email, calling a partner API, or publishing a message fails afterward, you need dedicated handling such as a transactional outbox, idempotent retries, or a compensating workflow.

Do not stretch a DB transaction across an external API call and assume the external action will roll back along with the data.

## 11. Mode Switching and Easy-to-Miss "Implicit Commits"

Autocommit settings, explicit transactions, and DDL statements can interact differently across engines. Several situations require attention:

### 11.1. Re-enabling autocommit before a transaction finishes

In some APIs/DBMSs, turning autocommit back on from an off state can **commit the active transaction**. In JDBC, toggling autocommit while a transaction is active can trigger a commit. Therefore, never treat `setAutoCommit(true)` as a way to "abort and clean up a transaction." Always call `rollback()` when you intend to discard changes.

### 11.2. Running DDL inside a transaction

Not every database lets you roll back `CREATE TABLE` or `ALTER TABLE` the way you roll back `UPDATE`. Some systems, such as MySQL with many DDL statements, may issue an **implicit commit** before or after DDL; PostgreSQL supports many DDL operations inside a transaction, though with specific exceptions and limits.

Do not apply the assumption "once `BEGIN` is called, every DDL command inside can definitely be rolled back" to every engine. When writing migrations, rely on your engine's documentation and migration tool behavior.

### 11.3. A batch of SQL statements is not a transaction by default

JDBC `executeBatch()` or sending multiple statements in one API call does not mean all of them commit atomically. Transaction scope depends on autocommit, the driver, and engine behavior. If atomicity is required, manage the transaction explicitly and handle partial failures per the API contract.

### 11.4. "Nested transactions" are usually not two independent commits

If a method running inside transaction T1 calls another method also marked transactional, you cannot assume an independent transaction T2 will be created. The framework may **join T1**, create a savepoint, or open a new transaction depending on propagation configuration.

`SAVEPOINT` lets you roll back part of the changes within the same transaction:

```sql
BEGIN;

UPDATE inventory SET available = available - 1 WHERE product_id = 20;

SAVEPOINT after_inventory;

-- Subsequent operations
-- If you need to discard operations after the savepoint:
ROLLBACK TO SAVEPOINT after_inventory;

COMMIT;
```

Rolling back to a savepoint does not finalize the changes before the savepoint. They still belong to the overall transaction and will still be discarded if the main transaction rolls back.

## 12. Transactions and Connection Pools

Applications serving concurrent requests typically use a **connection pool**. Connections are borrowed, used, and returned so other requests can reuse them.

This creates three requirements:

1. **Never leave an open transaction** when returning a connection to the pool. If an exception occurs, the application/framework must handle rollback and state cleanup.
2. **Never leak session configuration**, including autocommit, isolation level, session variables, or related state, to the next request. Pools/frameworks often have reset hooks, but they must be properly configured and understood.
3. **Never accidentally open a second connection** for a step that must belong to the same transaction. Otherwise two SQL statements can commit independently even though they sit side by side in source code.

A suspicious sign is code structured like:

```text
service.placeOrder()
    -> inventoryRepository.decrease()  [connection A, auto commit]
    -> orderRepository.create()         [connection B, auto commit]
```

Two operations in the same method do not mean they are in the same transaction. You must ensure the transaction manager actually coordinates both within the proper context.

Long-running open transactions also withhold connections from the pool. If many transactions wait on slow APIs, the pool can exhaust before the database CPU is overloaded.

## 13. When to Use Autocommit vs. Explicit Transactions?

### Autocommit is usually reasonable when

- Reading a single standalone query, such as fetching product details.
- Writing a single record with **one atomic SQL statement**, backed by complete constraints.
- The operation does not need to coordinate with a second statement to preserve a business invariant.
- Running administrative queries or tasks that require autocommit per DBMS rules (verify exact syntax/behavior).

Example of updating reward points with a single atomic increment:

```sql
UPDATE reward_accounts
SET points = points + 10
WHERE account_id = 7;
```

If this is the entire business unit and no audit event needs to be recorded in the same transaction, autocommit may fit. If you must both add points and record a history entry to prevent double counting, a multi-statement transaction or another atomic write design is usually required.

### Explicit transactions are usually needed when

- Multiple records/tables must change as **one business unit**.
- A condition is read and then used to decide subsequent operations, requiring protection against concurrency races.
- Multiple queries must share a consistent snapshot and matching isolation level.
- The system needs explicit commit/rollback control on error.
- A sequence of operations must be bound together by locks or versioning within the same scope.

Examples: money transfers, payment confirmations, reservations, order status transitions with audit history, ledger entries, and balance updates.

### A design principle

Set transaction boundaries around **invariants that must hold true**, not merely around statement counts. A transaction should be wide enough to group related changes, yet short enough to minimize lock and connection hold times.

## 14. Common Design Mistakes

### 14.1. Assuming one method equals one transaction

An application method might call two repositories, each acquiring its own connection and committing on its own. Inspect actual boundaries from the transaction manager/JDBC rather than inferring them from code structure.

### 14.2. Forgetting to commit after disabling autocommit

SQL statements execute successfully, yet the transaction remains open; other programs may not see the written data while locks and connections stay held. If the session closes, uncommitted transactions are usually aborted. Ensure commit or rollback on every valid execution path.

### 14.3. Catching an exception and continuing to commit

If a step fails and the error is swallowed, the transaction may proceed to commit incomplete or wrong data. Let errors trigger rollback or route to an explicitly designed recovery branch, with savepoints if truly appropriate.

### 14.4. Reading then writing without handling concurrency

Two explicit transactions can still both read "in stock," both decide to sell, and break an invariant if locking, conditional updates, versioning, or proper isolation are missing. Atomicity does not replace concurrency control.

### 14.5. Treating every retry as safe

When commit returns a network error, the outcome may be unknown. Blind retries easily create duplicate orders or double transfers. You need unique business IDs, verification queries, and an idempotency policy.

### 14.6. Holding a transaction open while waiting on external services

HTTP calls, waiting for users, long computations, or sleeps prolong lock hold times, causing deadlocks and pool exhaustion. Prepare external data beforehand when possible, keep the DB work concise inside the transaction, and handle post-commit steps with reliable mechanisms.

### 14.7. Changing autocommit without knowing the scope

Session settings persist per connection and can affect the next request when pooled. Avoid toggling modes mid-flight outside the transaction manager governing the scope.

## 15. Reasoning Through Scenarios

**Scenario 1 — Two update operations.** An application runs a balance debit statement followed by a credit statement under autocommit. The first succeeds; the second errors. Can a later `ROLLBACK` save it?

No. The first statement may have already committed. Both must be placed in one transaction from the start, with condition checks before committing.

**Scenario 2 — Two reporting queries.** Two `SELECT` queries are placed inside `BEGIN` / `COMMIT`, but the isolation level is `READ COMMITTED`. Are they guaranteed to read the same snapshot?

Not guaranteed. In many DBMSs, each query at this level can see newly committed changes from other transactions. Check the snapshot mechanics and pick an appropriate isolation level.

**Scenario 3 — Switching `setAutoCommit(true)` to handle an exception.** An application disables autocommit, runs an `UPDATE`, then detects an error. The developer skips rollback and turns autocommit back on. Is this safe?

No. Switching the mode may commit the pending changes. You must roll back when work fails before restoring connection state.

**Scenario 4 — Network drop during commit.** An application sends `COMMIT` for an order creation operation but receives no response. Should it automatically re-create the order?

Do not re-create it blindly. The commit outcome is unknown from the client's viewpoint. You need a unique request ID or outcome verification mechanism before retrying.

**Scenario 5 — A single conditional inventory `UPDATE`.** An application only decreases inventory without creating an order or writing history. Is an explicit transaction mandatory?

Not necessarily. If that truly is the entire business unit and the atomic write protects all invariants, autocommit can meet the requirement. Once dependent changes must succeed together, revisit the boundary.

## 16. Takeaways on the Transaction Lifecycle

- **Autocommit** is convenient for standalone statements; successful statements usually finalize automatically.
- **Explicit transactions** let the application proactively group operations and decide `COMMIT` or `ROLLBACK`.
- A statement succeeding **does not mean** the transaction has committed.
- Autocommit, isolation level, locking, and snapshots are related but distinct aspects.
- Ensuring multiple SQL statements belong to one transaction requires them to use **the exact same transaction/connection context**.
- A good transaction boundary both preserves business invariants and avoids holding locks and connections too long.
- When the commit outcome is indeterminate due to connection loss, handle it via **idempotency and state verification**, not by assuming rollback.

Viewed through the transaction lifecycle, the most useful design question is: **"At what point does the application have the right to declare the entire business operation complete, and if a step fails before that point, which changes must be discarded?"** Answering this helps choose between autocommit and explicit transactions and shows where concurrency control is needed.
