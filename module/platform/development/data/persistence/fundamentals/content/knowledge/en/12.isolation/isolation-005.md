# Lost Update

In multi-user applications, two requests can read the same record concurrently, compute a new result, and then write it back. If the later request overwrites the earlier request's result using previously read data, a valid change can **disappear** even though both transactions report success. That phenomenon is called a **lost update**.

This is a central issue of **transaction isolation** in the **DATA_PERSISTENCE_FUNDAMENTALS** module. When designing persistence for Java, understanding lost updates helps determine how to update data, select isolation levels, design concurrency control strategies, and test accurately. Examples use SQL and Java/JDBC; specific locking and isolation behavior must be verified on the target database management system.

## 1. What Is a Lost Update?

A lost update occurs when two or more tasks rely on a stale value to produce changes, and a later write **overwrites** another write, causing one task's result to no longer be reflected in the final data.

For example, a product has an initial stock quantity of **10**. Two customers A and B each buy one unit. The correct result, if both orders are accepted, is **8**.

```text
Initial value: stock = 10

Request A reads 10, computes 10 - 1 = 9
Request B reads 10, computes 10 - 1 = 9
Request A writes stock = 9
Request B writes stock = 9

Actual final value:   stock = 9
Expected value:       stock = 8
```

When B writes `9`, the one-unit decrement made by A is overwritten in business terms. The system may have confirmed **two** orders while only reducing stock by **one** unit.

Lost updates can appear across many business domains:

| Context | Value read concurrently | Consequence when overwritten |
| --- | --- | --- |
| E-wallet | Two tasks read the balance to deduct money | One deduction does not appear in the final balance |
| Shopping cart | Two devices edit quantities or item lists simultaneously | One cart change disappears |
| User profile | Two administrators edit the same record | The later update erases fields just changed by the previous one |
| Counter | Two requests increment page views from the same value | The counter only increments by one instead of two |
| Inventory allocation | Two orders read stale stock | Actual inventory does not reflect all accepted orders |

**Core idea:** SQL statements can succeed technically, yet **the final state does not fully reflect every business change that was accepted**.

## 2. How Two Transactions Cause a Lost Update

Consider two transactions, each reading stock and then using that result to build an update statement:

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: SELECT stock = 10
    DB-->>A: 10
    B->>DB: SELECT stock = 10
    DB-->>B: 10
    Note over A: Computes new value = 9
    Note over B: Computes new value = 9
    A->>DB: UPDATE stock = 9
    DB-->>A: Success
    A->>DB: COMMIT
    B->>DB: UPDATE stock = 9
    DB-->>B: May succeed depending on concurrency control
    B->>DB: COMMIT
    Note over DB: If both commit: stock = 9
```

This is an **execution schedule illustrating a system that permits overwriting stale values**. Under certain isolation levels or MVCC mechanisms, transaction B may be rejected at the update or commit step due to a concurrency conflict; in that case, a lost update does not actually occur. Do not infer from the diagram that every DB at every isolation level allows both to commit.

The two SQL blocks below show the **read-modify-write** pattern that carries this risk:

```sql
-- Each transaction may run the following on a separate connection:
BEGIN;
SELECT stock FROM products WHERE id = 42;
-- Java receives stock = 10, computes newStock = 9.
UPDATE products SET stock = 9 WHERE id = 42;
COMMIT;
```

In real code, the value `9` comes from computing `newStock = oldStock - 1`; the `UPDATE` statement writes an **absolute value** calculated from a read that may no longer be current. Without conflict detection, the statement only says "set stock to 9", rather than "decrement by exactly one unit from the current value".

### Why Can Transactions Still Lose Updates?

A transaction protects the atomicity of **the operations inside itself**, yet multiple different transactions can still interleave their steps. If the isolation level allows a lost-update schedule and the application lacks concurrency control, wrapping each flow in `BEGIN ... COMMIT` **is not enough**.

A dangerous situation typically exhibits three signs:

1. Multiple tasks read a mutable value concurrently.
2. Each task uses that read to compute a replacement value.
3. The write statement does not verify that the read is still valid, or the DBMS does not automatically block this conflict.

## 3. Distinguishing Lost Updates from Similar Phenomena

| Phenomenon | Characteristic | Example |
| --- | --- | --- |
| **Lost update** | An accepted change is overwritten by another operation based on stale data | Two requests each subtract `1`, ultimately only decreasing by `1` |
| **Dirty read** | A transaction reads uncommitted data from another transaction | B reads a balance A just modified, then A rolls back |
| **Non-repeatable read** | The same transaction re-reads the same record and sees a changed value after another transaction commits | First read sees `10`, next sees `9` |
| **Write skew** | Two transactions update **different records** based on a shared state, violating a cross-record constraint | Two doctors both see someone on call and each drops their own shift |
| **Dirty write** | A transaction overwrites **uncommitted** changes of another transaction | B overwrites a value A just modified before A finishes |

In particular, **non-repeatable read is not synonymous with lost update**: a transaction can observe data changing between two reads without overwriting anyone's update. Conversely, a statement writing a value computed from a stale read can lose an update even if the application performs only one read.

Some products intentionally adopt a **last write wins** policy—for instance, a description field where the business allows full replacement. In that case, overwriting may be acceptable per product requirements. However, do not apply this policy to counters, balances, inventory, or data with invariants to protect.

## 4. Approach 1: Atomic Update Directly in SQL

When the modification can be expressed directly in a single SQL statement, this is usually the simplest and most effective approach.

**Pattern prone to lost updates:**

```java
int oldStock = repository.findStock(productId);
int newStock = oldStock - 1;
repository.updateStock(productId, newStock);
```

**More appropriate approach for deducting inventory:**

```sql
UPDATE products
SET stock = stock - 1
WHERE id = :productId
  AND stock >= 1;
```

The database performs the subtraction based on the current value during the update operation, rather than accepting a precomputed `9` from an earlier read. Common transactional databases coordinate concurrent updates on the same record through locking or conflict detection. If the SQL executes successfully and affects exactly one row, the value has been decremented by one unit.

The `AND stock >= 1` clause also helps prevent fulfilling orders beyond available stock. The application must check the **updated row count**:

- `1`: found exactly one product and deducted inventory.
- `0`: product does not exist, stock is insufficient, or the condition is no longer satisfied.
- Greater than `1`: anomalous for a unique identifier; review schema/query.

Counter example:

```sql
UPDATE articles
SET view_count = view_count + 1
WHERE id = :articleId;
```

For funds transfers, **both updates and related business records must be in a single transaction**, even if each statement uses atomic addition/subtraction. An atomic update on a single column does not replace atomicity for the entire use case.

### When Is a Single SQL Update Not Enough?

If the calculation depends on multiple fields, multiple tables, logic in Java, or data just read from an external source, expressing everything in one `UPDATE` may be difficult. In such cases, combine transactions with **optimistic locking**, **pessimistic locking**, database constraints, or an appropriate isolation level.

## 5. Approach 2: Optimistic Locking with Versioning

**Optimistic locking** allows multiple tasks to read concurrently, but **accepts a write only if no one has modified the data since that read**. A common technique is storing a `version` column (version number).

Initial record example:

```text
products(id = 42, stock = 10, version = 3)
```

Both tasks read `version = 3`. Task A updates first:

```sql
UPDATE products
SET stock = 9,
    version = version + 1
WHERE id = 42
  AND version = 3;
```

A updates 1 row: the record becomes `stock = 9, version = 4`. Task B proceeds to attempt writing the result computed from its old read:

```sql
UPDATE products
SET stock = 9,
    version = version + 1
WHERE id = 42
  AND version = 3;
```

B updates **0 rows** because the current version is no longer `3`. Thus the system detects the conflict and refuses to let B overwrite A.

### Conflict Handling Flow

```mermaid
flowchart TD
    A[Read data and version] --> B[Compute change to write]
    B --> C[UPDATE with old version condition]
    C --> D{Updated row count = 1?}
    D -- Yes --> E[Commit and return success]
    D -- No --> F[Rollback or end failed transaction]
    F --> G{Safe to recompute?}
    G -- Yes --> H[Read fresh data in a new transaction]
    H --> B
    G -- No --> I[Report conflict for user decision]
```

**Do not** treat `0` rows as success. Return a conflict error, reload data, or retry the entire calculation from the fresh version if the business permits. Infinite retries or re-sending external effects like payments/emails can create duplicate side effects.

### Example in JPA/Hibernate

JPA supports optimistic locking with `@Version`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class Product {
    @Id
    private Long id;

    private int stock;

    @Version
    private Long version;

    protected Product() { }

    public void decreaseStock() {
        if (stock <= 0) {
            throw new IllegalStateException("Out of stock");
        }
        stock--;
    }
}
```

Inside a `@Transactional` service, fetching a managed entity, calling `decreaseStock()`, and then flushing/committing causes the JPA provider to check the version under the optimistic locking mechanism. If another transaction made changes, the provider may throw an optimistic lock exception at `flush` or `commit`. You must manage rollback, exception mapping, and retry **in a new transaction** according to business capabilities.

Note: the JPA example uses `jakarta.persistence` as in modern Jakarta Persistence applications; older projects may still use `javax.persistence`. Bulk updates via JPQL/native SQL may **not automatically increment or check the version** like managed entity updates; verify the exact execution mechanism.

### Costs and Limitations

Optimistic locking fits when conflicts are rare and retries are manageable. When many requests concurrently modify a very hot record, conflict, rollback, and retry rates can become high. It also only protects the records and invariants included in the check condition; a `version` column on one row **does not automatically prevent** write skew across multiple rows.

## 6. Approach 3: Pessimistic Locking (Lock Before Modifying)

**Pessimistic locking** asks the database to lock the relevant resources before reading them to modify. Example with a DB supporting `SELECT ... FOR UPDATE`:

```sql
BEGIN;

SELECT stock
FROM products
WHERE id = 42
FOR UPDATE;

-- Application checks stock > 0 and computes :newStock = stock - 1
-- from the value just read while holding the lock.
UPDATE products
SET stock = :newStock
WHERE id = 42;

COMMIT;
```

Transaction B requesting a lock on the same row will usually have to **wait for A to finish**, or fail/timeout according to configuration and lock options. Once resumed, B must read and recompute from the current state according to DB semantics, avoiding reusing a `stock` value obtained before acquiring the lock.

**The lock must be held within the same transaction and on the appropriate connection/transaction context.** Running `SELECT ... FOR UPDATE` on one connection and `UPDATE` on another does not create the intended protective boundary.

Pessimistic locking is often suitable when contention is high, calculation logic is complex, or decisions must be guaranteed against freshly locked data. However, it carries costs: lock waiting, reduced concurrency, deadlock risk, and holding connections longer. Do not hold a locking transaction while making HTTP calls, waiting for user input, or performing long-running processing.

### Lock Ordering to Reduce Deadlocks

If a funds transfer must lock two accounts, establishing a convention to always lock in ascending ID order reduces the risk of two transactions locking in opposite orders. This is a risk-reduction measure, **not an elimination of all deadlocks**. The application must still roll back and consider retrying when the DB reports a deadlock or serialization error.

## 7. JDBC Example: Deducting Stock and Recording a Reservation Safely

When a purchase request both deducts inventory and creates a reservation record, both SQL statements must commit together. The example below uses a **conditional update** and JDBC transaction management.

Assumptions:

- `inventory(product_id, available)` has a unique `product_id`.
- `reservations(order_id, product_id, quantity)` has appropriate constraints; in the example, one `order_id` represents one product reservation.
- DB constraints enforce non-negative quantities when needed, transactions are supported, and repositories do not open separate external transactions on their own.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class InventoryService {
    private final DataSource dataSource;

    public InventoryService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void reserve(long orderId, long productId, int quantity)
            throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement update = connection.prepareStatement(
                        "UPDATE inventory " +
                        "SET available = available - ? " +
                        "WHERE product_id = ? AND available >= ?")) {
                    update.setInt(1, quantity);
                    update.setLong(2, productId);
                    update.setInt(3, quantity);

                    if (update.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Product not found or insufficient inventory");
                    }
                }

                try (PreparedStatement insert = connection.prepareStatement(
                        "INSERT INTO reservations(order_id, product_id, quantity) " +
                        "VALUES (?, ?, ?)")) {
                    insert.setLong(1, orderId);
                    insert.setLong(2, productId);
                    insert.setInt(3, quantity);
                    insert.executeUpdate();
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

Two important points:

1. The `UPDATE` directly decrements the **current** value while requiring `available >= quantity`, so it does not rely on a stale stock value precomputed by Java. With proper DB conditions and locking, two competing requests cannot both pass the condition when stock is only enough for one.
2. If the `INSERT` fails, the stock deduction is **rolled back**, because both statements are on the same `Connection` and have not yet committed. The transaction protects the atomicity of the entire reservation operation.

The example focuses on inventory protection; a real implementation also needs a unique `order_id` constraint, idempotency keys, and outcome lookup capability to avoid creating multiple orders on retry. If the connection drops right during `COMMIT`, the application may **not know** whether the commit succeeded or not, so it must not automatically re-execute the business action without reconciliation.

For an atomic increment/decrement requiring only **one** `UPDATE` statement, single-statement auto-commit transactions may suffice. When multiple changes must succeed together, manage the transaction deliberately as shown.

## 8. Do Isolation Levels Automatically Prevent Lost Updates?

**You cannot infer from the isolation level name alone** that a read–compute–write program will always be safe. Behavior depends on how the DB implements isolation, SQL statement type, engine version, and how write-time conflicts are handled.

| Isolation level | Relation to lost update |
| --- | --- |
| **Read Uncommitted** | Offers very few guarantees about read data; do not rely on this level to prevent lost updates. Some DBs execute it similarly to Read Committed. |
| **Read Committed** | Usually allows each read statement to see the most recently committed data; read–compute–write with stale values can cause lost updates without additional protection. |
| **Repeatable Read** | Some DBs detect/reject conflicting updates, while others can allow a form of overwriting from stale data. Verify the implementation and query type. |
| **Serializable** | Requires outcomes equivalent to a serial execution order of committed transactions, thereby preventing invalid lost-update schedules. In exchange, transactions may be forced to abort/retry or wait more. |

For example, **PostgreSQL** at `REPEATABLE READ` can raise a serialization error when a transaction tries to update a row already modified by a concurrent transaction after its snapshot. Meanwhile, `READ COMMITTED` with a pattern of reading and then writing an absolute value still needs protection. **MySQL/InnoDB** has different rules between consistent reads and locking reads; do not assume the name `REPEATABLE READ` guarantees the exact same behavior as PostgreSQL.

Even at strong isolation levels, the application must **handle rejected transactions** properly. "No lost updates" can mean one transaction must roll back and the user is asked to retry, rather than both transactions always succeeding.

### `@Transactional` Is Not a Guarantee Against Lost Updates

The following example is risky if the repository reads and writes an absolute value and the DB permits the overwriting schedule:

```java
@Transactional
public void decrease(long productId) {
    int current = inventoryRepository.findStock(productId);
    inventoryRepository.setStock(productId, current - 1);
}
```

`@Transactional` can ensure both operations belong to one transaction, but it does not automatically add a version check or turn `setStock` into an atomic subtraction. You must change the update algorithm, use `@Version`, apply appropriate locking, or use strong enough isolation depending on the requirement.

## 9. Choosing a Solution by Business Scenario

| Scenario | Typically suitable approach | Notes |
| --- | --- | --- |
| View counter, single-column increment/decrement | `UPDATE count = count + 1` | Reduces round-trips and avoids sending stale values from Java |
| Inventory deduction with non-negative condition | `UPDATE stock = stock - ? WHERE stock >= ?` | Check row count; combine with order creation in a transaction if needed |
| Profile edit form taking several minutes | Optimistic locking `version` | On conflict, display fresh data and support resolution |
| Writing multiple interdependent tables | Transaction + constraints + appropriate concurrency control | Do not split commits in ways that break invariants |
| High-contention workflow on one record | Atomic SQL, pessimistic locking, or load partitioning | Monitor lock waits, deadlocks, retries, and throughput |
| Rules spanning multiple records | Lock the right dataset or use Serializable and retry | A single row's `version` does not automatically protect the whole constraint |

Choose **optimistic locking** when conflicts are rare, editing takes a long time, or you need to detect that someone else changed the data (e.g., user forms). Choose **pessimistic locking** when multiple steps must be computed over current state and competing tasks must be blocked from modifying data for a short span. Prefer **conditional atomic SQL** for simple updates expressible completely in the DB.

Under high contention, all of these options have costs: locks can increase waiting queues, while optimistic locking can increase failed attempts and retries. No single mechanism is optimal for every kind of data.

## 10. Testing Lost Updates in a Controlled Way

Because lost updates depend on the interleaved ordering of requests, testing requires **two independent transactions on two connections** and controlling read/write timing. A sequential test running A to completion and then B cannot reproduce the bug.

### Issue Reproduction Scenario

With row `id = 42, stock = 10` and an isolation level allowing the overwrite pattern:

| Step | Connection A | Connection B |
| --- | --- | --- |
| 1 | `BEGIN` | `BEGIN` |
| 2 | `SELECT stock` → `10` | |
| 3 | | `SELECT stock` → `10` |
| 4 | `UPDATE products SET stock = 9 WHERE id = 42` | |
| 5 | `COMMIT` | |
| 6 | | `UPDATE products SET stock = 9 WHERE id = 42` |
| 7 | | `COMMIT` |
| 8 | Read final state | If DB allows both to commit, `stock = 9` |

If the DB rejects one transaction due to a serialization/update conflict, that is a **valid result of the protection mechanism**; record the error code and verify rollback instead of forcing the scenario to produce `9`. Do not test on production data.

### Fixed Test Scenario

Re-initialize `stock = 10`, and have both connections execute:

```sql
BEGIN;
UPDATE products
SET stock = stock - 1
WHERE id = 42 AND stock >= 1;
COMMIT;
```

If both operations succeed and commit, **the final value must be `8`**. In the case where only `stock = 1` remains and two concurrent requests try to decrement by `1`, only one request is accepted, while the other updates `0` rows or receives an error to handle depending on the DB and isolation level.

With optimistic locking, have both A and B read `version = 3`, then let A update first. Verify B receives `0` rows or an optimistic lock error, and **must never silently return success**. If the application retries, verify the retry reads the fresh version, recomputes in a new transaction, and avoids creating duplicate side effects.

### Integration Testing in Java

You can use two `Connection` instances from the pool and a `CountDownLatch` or barrier to synchronize when both tasks have finished reading, then let them update and commit. Use a real database or Testcontainers with the same engine expected in deployment: mock repositories do not reproduce locking, MVCC, and isolation.

Results to verify:

- The final value accurately reflects the number of updates **that were actually accepted**.
- A rejected conflict results in rollback, an appropriate business error, or controlled retry.
- When deducting insufficient stock, state never goes negative and no order is confirmed erroneously.
- Deadlocks, lock timeouts, or serialization failures leave no dangling transactions.
- Tests do not depend on `sleep` or thread-scheduling assumptions; use explicit synchronization points.

Note: some test frameworks wrap each test in a transaction and roll back at the end. If all test steps run inside that outer transaction, the test can mask real commit behavior. Structure test connections and transactions so the sessions are genuinely independent.

## 11. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Reading a value into Java then running `UPDATE column = newValue` | Overwrites newer updates | Use atomic SQL, `version`, or locks when needed |
| Assuming the default transaction always blocks lost updates | Multiple transactions can still use stale data | Verify actual isolation and conflict-detection mechanisms |
| Using `SELECT FOR UPDATE` outside a transaction or on a different connection | Lock does not protect the entire read–modify–write | Hold the lock and perform the update in the same transaction |
| Having `@Version` but ignoring conflict errors | Users believe the update was saved | Handle exceptions, roll back, and decide retry/merge |
| Retrying the whole request blindly after any error | Can create duplicate orders, charges, or events | Classify errors, use idempotency keys, and reconcile |
| Holding locks while calling external APIs | Increases lock waits and timeouts | Keep transactions short; use outbox/intermediate states |
| Protecting only one row when constraints span multiple rows | Can still violate cross-record invariants | Identify the full dataset to lock or use Serializable appropriately |
| Optimizing by skipping version checks in bulk updates | Another write path bypasses optimistic locking | Enforce version conditions or a unified conflict mechanism |

## 12. Observing and Handling Concurrency Errors in Operations

Lost updates are **hard to detect from latency alone** because both `UPDATE` statements can be fast and both return success. Combine prevention right at the data layer with observability and invariant checks:

- Track counts of optimistic lock conflicts, serialization failures, deadlocks, lock timeouts, and retries per use case.
- Monitor `0`-row update counts from `UPDATE ... WHERE version = ?` or `WHERE available >= ?`; distinguish out-of-stock, missing rows, and data conflicts.
- Use `CHECK`, `UNIQUE`, foreign-key constraints, and suitable data models to protect invariants expressible in the DB.
- Reconcile ledgers, orders, inventory levels, and update histories against trusted source data; log only necessary IDs, versions, error codes, and traces, avoiding exposure of sensitive data.
- Keep transactions short, and only retry when the error/operation is genuinely safe to retry. For connection failures right at commit, look up by request ID before re-issuing the business operation.

A system using optimistic locking may show many **detected conflicts** without any actual lost updates; that is a signal to review contention levels and user experience. Conversely, a system reporting zero errors is not necessarily safe if SQL statements always silently overwrite stale values.

## 13. Self-Assessment Exercise

**Scenario:** A reservation system has 5 tickets remaining. Two users concurrently request to reserve 4 tickets. Each transaction runs `SELECT available`, checks `available >= 4`, computes `newAvailable = available - 4`, and calls `UPDATE seats SET available = newAvailable`. Afterward, the system creates two reservation records.

Answer the following:

1. Why can two reservations appear while `available` ultimately only decreases from `5` to `1`?
2. Is wrapping each request in `@Transactional` enough to solve this?
3. Write a SQL statement ensuring only one request succeeds when 5 tickets remain.
4. If the `UPDATE` reducing tickets succeeds but `INSERT reservation` fails, how must the application handle it?
5. When using optimistic locking and both users read `version = 7`, what is the proper behavior for the second update?

**Suggested solution:** Both requests can read `5`, both compute `1`, and then overwrite with the same value. Each individual transaction does not guarantee blocking the bug if the isolation level and queries permit that schedule. An appropriate SQL statement is:

```sql
UPDATE seats
SET available = available - 4
WHERE event_id = :eventId
  AND available >= 4;
```

Check the affected row count: with 5 initial tickets, only one request gets to reserve 4 tickets if the two updates are coordinated properly. `INSERT reservation` must be inside **the same transaction** as `UPDATE` so the whole operation rolls back if saving the reservation fails. With optimistic locking, the update using `version = 7` after the version has incremented must be rejected or report a conflict; the application reloads fresh data and decides to notify sold-out or retry per business rules.

## 14. Key Points to Remember

- A **lost update** is when a write based on stale data causes the effect of another update to disappear.
- **Wrapping code in a transaction does not guarantee avoiding lost updates.** You must evaluate isolation levels, DB behavior, and the read–compute–write algorithm.
- For simple increments/decrements, prefer **`UPDATE column = column + delta`** and include business conditions like `available >= quantity`; always check the updated row count.
- For long-lived edits or when detecting concurrent changes, use **optimistic locking** via `version` and handle conflicts explicitly.
- For logic requiring locks before computation, use **pessimistic locking** in a short transaction on the same connection and handle deadlocks/timeouts.
- **Serializable** protects serial equivalence but can cause transactions to abort and require retries. `Repeatable Read` and other levels must be evaluated per engine and query type.
- Test with **at least two independent transactions**, verifying post-commit state and rejected updates.

Proper persistence design turns the rule "every accepted change must be reflected in the data" into conditions that can be checked and enforced at the database. When that is achieved, concurrent Java requests will not silently lose each other's results.
