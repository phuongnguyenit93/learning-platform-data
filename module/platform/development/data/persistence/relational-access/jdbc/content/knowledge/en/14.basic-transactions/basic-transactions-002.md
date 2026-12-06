# Distinguishing `autoCommit` from Application-Controlled Transactions in JDBC

In the **Basic Transactions** chapter, one of the first decisions when working with **JDBC** is: **is each SQL statement confirmed automatically, or will the application decide when to confirm or cancel the entire group of operations?**

JDBC allows Java applications to access relational databases through `Driver`, `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. When performing CRUD, parameterized SQL, batching, or error handling, accurately understanding `autoCommit` determines whether data changes remain consistent when a step fails.

This lesson distinguishes the two modes, illustrates a money transfer transaction, guides connection management, and points out common mistakes at transaction boundaries.

## 1. What does `autoCommit` actually mean?

Every `java.sql.Connection` object has an **auto-commit mode** property, read via `getAutoCommit()` and changed via `setAutoCommit(boolean)`.

- **`autoCommit = true`**: the database automatically `COMMIT`s the transaction of each statement when the statement **completes** according to JDBC rules. The application does not call `commit()` for each statement.
- **`autoCommit = false`**: statements on the **same `Connection`** participate in an application-managed transaction. The application decides whether to call `commit()` to persist changes or `rollback()` to discard changes of the current transaction.

A new JDBC connection defaults to `autoCommit = true`. However, **`DataSource` and connection pools may configure or restore a different state**. When establishing a transaction boundary, inspect `getAutoCommit()` rather than guessing.

### “Statement completion” does not always mean “right after calling `execute()`”

For simple `INSERT`, `UPDATE`, or `DELETE` statements, the operation typically completes when the execution result has been received. For queries returning a `ResultSet`, completion timing may relate to reading through/closing the results; statements with multiple results must also be handled accordingly. Therefore, the accurate phrasing is **auto-commit when the statement completes per JDBC**, not necessarily immediately when invoking an `execute...` method.

Even though it automatically confirms each statement, `autoCommit = true` **does not mean the database bypasses transactions**. A single `UPDATE` statement is still executed under the transaction mechanism and guaranteed to be atomic according to the capabilities of the DBMS/transaction engine.

## 2. Quick comparison table

| Aspect | `autoCommit = true` | `autoCommit = false` |
| --- | --- | --- |
| Who decides `COMMIT`? | JDBC/driver auto-confirms when each statement completes | Application calls `Connection.commit()` |
| When a subsequent statement fails | Previously committed statements are not automatically undone | Can `rollback()` to discard uncommitted changes of the entire transaction |
| Typical atomic scope | Each completed statement | A group of multiple statements on the same `Connection` |
| Application calls to `commit()`/`rollback()` | Unnecessary and invalid while still in auto-commit | Must be managed on success/failure |
| Suitable for | A standalone CRUD operation not tied to other steps | Money transfers, creating orders with line items, multi-table updates |
| Complexity | Easy to use | Must ensure every branch commits/rolls back and manage the connection |
| Transaction hold duration | Usually short for a single statement | Depends on the application; holding too long can increase lock/resource contention |

**Examples of mode selection:**

- Changing a display name with a single `UPDATE users SET display_name = ? WHERE id = ?`: auto-commit is usually sufficient.
- Creating an order **and** deducting inventory **and** inserting order line items: if the business rule requires *either all succeed or nothing changes*, an application-controlled transaction is required.

Note: if the entire required change can be expressed in **one atomic SQL statement**, auto-commit may still be appropriate. Do not create a multi-statement transaction just because an operation carries complex business meaning.

## 3. Scenario: transferring money between two accounts

Suppose the table has the following illustrative structure:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance_cents BIGINT NOT NULL CHECK (balance_cents >= 0)
);
```

Account `101` has `500_00` cents and account `202` has `100_00` cents. We need to transfer `150_00` cents from `101` to `202`, consisting of two changes:

```sql
-- Debit funds, rejecting if balance is insufficient.
UPDATE accounts
SET balance_cents = balance_cents - ?
WHERE id = ? AND balance_cents >= ?;

-- Credit funds to the receiving account.
UPDATE accounts
SET balance_cents = balance_cents + ?
WHERE id = ?;
```

`?` is a `PreparedStatement` placeholder; the amount and account ID values are passed separately via `setLong(...)`. Do not concatenate user input directly into SQL strings.

### 3.1. If using `autoCommit = true`

```text
UPDATE account 101: -150_00
    └─ Succeeds → automatic COMMIT

UPDATE account 202: +150_00
    └─ Fails (e.g., destination account does not exist)

Result: money was deducted with no corresponding credit.
```

Calling `rollback()` afterward **cannot reverse the first `UPDATE` that was already committed**. When the second `executeUpdate()` returns `0`, that can represent a business failure even if JDBC does not throw a `SQLException`. The application must check the affected row count.

### 3.2. If using `autoCommit = false`

```mermaid
flowchart TD
    A["Obtain Connection and setAutoCommit(false)"] --> B["UPDATE source account: deduct funds"]
    B --> C{"Updated exactly 1 row?"}
    C -- "No" --> R["rollback()"]
    C -- "Yes" --> D["UPDATE destination account: add funds"]
    D --> E{"Updated exactly 1 row?"}
    E -- "No" --> R
    E -- "Yes" --> F["commit()"]
    R --> G["Do not persist changes in the transaction"]
    F --> H["Persist both changes"]
```

Both statements execute on the **same `Connection`** before `commit()` is called. If a step fails, `rollback()` can discard the uncommitted changes, provided the DBMS and involved tables support transactions.

In manual commit mode, JDBC **does not require sending a separate `BEGIN` SQL statement** for typical cases: the transaction starts implicitly when a statement requiring a transaction is executed. After `commit()` or `rollback()`, subsequent statements on the connection while still at `autoCommit = false` belong to a new transaction.

## 4. Related JDBC APIs

| API | Meaning | Key point to remember |
| --- | --- | --- |
| `connection.getAutoCommit()` | Inspect current state | Useful with connection pools |
| `connection.setAutoCommit(false)` | Switch to manual transaction management | Perform at the business boundary, before related SQL statements |
| `connection.commit()` | Confirm the current transaction | Only use when auto-commit is off |
| `connection.rollback()` | Discard uncommitted changes of the current transaction | Must be called when a step fails |
| `connection.setAutoCommit(true)` | Re-enable auto-commit | **If a transaction is active, changing mode may commit that transaction** |
| `connection.setSavepoint()` | Mark a point for partial rollback | Only usable in a manual transaction if driver/DBMS supports it |
| `connection.setTransactionIsolation(...)` | Set isolation level | Controls visibility of concurrent changes, distinct from `autoCommit` |

In JDBC, calling `commit()` or `rollback()` while auto-commit is enabled is an API misuse and typically results in a `SQLException`.

**Important warning:** According to the `Connection.setAutoCommit` contract, **if the auto-commit mode is changed while a transaction is in progress, the transaction may be committed**. In particular, calling `setAutoCommit(true)` to "clean up state" **before rolling back** risks confirming data the application intended to discard. You must finish the transaction via `commit()` or `rollback()` before restoring state.

## 5. Java/JDBC: an independent update using auto-commit

This is the case where each request modifies only one independent attribute:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public class UserRepository {
    private final DataSource dataSource;

    public UserRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public boolean rename(long userId, String newName) throws SQLException {
        String sql = """
            UPDATE users SET display_name = ? WHERE id = ?
            """;

        try (Connection conn = dataSource.getConnection()) {
            // This example expects the pool to provide autoCommit = true.
            // Do not arbitrarily setAutoCommit(true) in the middle of someone else's transaction.
            if (!conn.getAutoCommit()) {
                throw new IllegalStateException(
                    "Connection is not in the expected auto-commit mode"
                );
            }

            try (PreparedStatement ps = conn.prepareStatement(sql)) {
                ps.setString(1, newName);
                ps.setLong(2, userId);
                return ps.executeUpdate() == 1;
            }
        }
    }
}
```

In auto-commit mode, when the `UPDATE` statement completes successfully, the change is committed automatically. `try-with-resources` closes the `PreparedStatement` and returns/closes the `Connection`, but it is the auto-commit mechanism that confirms the transaction, not closing the connection.

Here, if the `UPDATE` affects `0` rows, it usually means no matching `userId` exists. For statements with a version condition such as `WHERE id = ? AND version = ?`, `0` rows can also indicate a version conflict.

## 6. Java/JDBC: an application-controlled transaction

The example below demonstrates a **transaction boundary** at the service layer. Both `PreparedStatement` instances are created from the same connection obtained from `DataSource` and only commit when both update exactly one row.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void transfer(
        long sourceId, long targetId, long amountCents
    ) throws SQLException {
        if (sourceId == targetId || amountCents <= 0) {
            throw new IllegalArgumentException(
                "Accounts must be different and amount must be positive"
            );
        }

        try (Connection conn = dataSource.getConnection()) {
            // Save initial state; do not guess pool configuration.
            boolean originalAutoCommit = conn.getAutoCommit();
            conn.setAutoCommit(false);

            boolean transactionEnded = false;
            Throwable failure = null;

            try {
                // Conditional update to avoid overdrawing the balance.
                String debitSql = """
                    UPDATE accounts
                    SET balance_cents = balance_cents - ?
                    WHERE id = ? AND balance_cents >= ?
                    """;

                try (PreparedStatement debit =
                         conn.prepareStatement(debitSql)) {
                    debit.setLong(1, amountCents);
                    debit.setLong(2, sourceId);
                    debit.setLong(3, amountCents);
                    if (debit.executeUpdate() != 1) {
                        throw new SQLException(
                            "Source account does not exist or has insufficient funds"
                        );
                    }
                }

                String creditSql = """
                    UPDATE accounts
                    SET balance_cents = balance_cents + ?
                    WHERE id = ?
                    """;

                try (PreparedStatement credit =
                         conn.prepareStatement(creditSql)) {
                    credit.setLong(1, amountCents);
                    credit.setLong(2, targetId);
                    if (credit.executeUpdate() != 1) {
                        throw new SQLException(
                            "Receiving account does not exist"
                        );
                    }
                }

                // Commit only when both operations succeed.
                conn.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException ex) {
                failure = ex;
                try {
                    conn.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
                throw ex;

            } finally {
                // Only revert to the previous mode if commit/rollback has completed.
                // If rollback failed, avoid setAutoCommit(true) accidentally committing.
                if (transactionEnded) {
                    try {
                        conn.setAutoCommit(originalAutoCommit);
                    } catch (SQLException resetError) {
                        if (failure != null) {
                            failure.addSuppressed(resetError);
                        } else {
                            throw resetError;
                        }
                    }
                }
            }
        }
    }
}
```

**Key points in the example:**

1. **`DataSource.getConnection()` once** for the whole workflow. If each repository opens its own connection, each statement may belong to a different transaction, and `rollback()` on one connection cannot cancel statements on another.
2. **`setAutoCommit(false)` before the first SQL statement** in the workflow.
3. **`executeUpdate() == 1`** is the success condition for a primary-key update. If no row was debited/credited, that is a business error and the transaction must roll back.
4. **`commit()` at the end**, only after checks pass.
5. **`rollback()` on `SQLException` or `RuntimeException`**. If rollback also fails, the rollback error is attached via `addSuppressed(...)`, preserving the original cause.
6. **Restore connection state** after the transaction finishes successfully. This is especially important when using a pool because the connection may be reused.

To stay focused on `autoCommit`, the example does not implement integer overflow protection, ledger entries, transfer limits, or deadlock handling strategies. In real financial applications, those constraints must be added and tested against the target DBMS. The condition `balance_cents >= ?` prevents overdrawing at the statement level, but does not by itself solve all concurrency issues.

### Subtlety when `commit()` throws an error

If the network connection drops right at `commit()`, it may be **uncertain** whether the server wrote the commit or not. The example still attempts `rollback()` to clean up unconfirmed transaction work, but you cannot conclude that "rollback was called" guarantees the earlier commit did not happen. For critical business operations, design an **idempotency key**, record a unique transaction identifier, check status from the database, and retry only with duplicate-prevention safeguards.

If `rollback()` fails, the example intentionally **does not switch auto-commit back to `true`** because doing so could commit lingering work. The connection will be `close()`d/returned to the pool via `try-with-resources`; pool configuration and broken-connection eviction policies must be set appropriately. Do not rely on `close()` as a substitute for `rollback()`.

## 7. States and transition points

```mermaid
stateDiagram-v2
    [*] --> Auto: New connection usually defaults to true
    Auto --> Manual: setAutoCommit(false)
    Auto --> Auto: Each statement completes -> auto commit
    Manual --> Manual: execute SQL in transaction
    Manual --> Manual: commit() or rollback()\nThen new statement opens next transaction
    Manual --> Auto: Finish transaction then setAutoCommit(true)
```

**Three practical rules:**

- When you want a sequence of operations to **all succeed or all fail**, start a manual transaction right before the sequence and end it as soon as you have an outcome.
- After `commit()` or `rollback()`, `autoCommit` **does not automatically revert to `true`**. The state remains `false` until the application explicitly changes it.
- Do not place `setAutoCommit(true)` unconditionally in `finally` if you do not yet know whether the transaction has actually ended. Handle all error branches properly.

## 8. Transactions, connection pools, and layered architecture

### Transaction scope belongs to the `Connection`

A local JDBC transaction is managed through **a single `Connection`**. This is a common mistake:

```java
// Misguided example: each DAO acquires a different connection.
orderDao.insertOrder(dataSource, order);
inventoryDao.decreaseStock(dataSource, sku, quantity);
```

If the two calls above open their own connections and commit independently, they cannot be rolled back together through another `Connection`.

Appropriate design in plain JDBC:

```java
try (Connection conn = dataSource.getConnection()) {
    conn.setAutoCommit(false);
    try {
        orderDao.insertOrder(conn, order);
        inventoryDao.decreaseStock(conn, sku, quantity);
        conn.commit();
    } catch (SQLException | RuntimeException ex) {
        try {
            conn.rollback();
        } catch (SQLException rollbackEx) {
            ex.addSuppressed(rollbackEx);
        }
        throw ex;
    }
}
```

This short snippet only illustrates **passing the same connection**. In production code, you still need to handle state restoration and rollback-failure scenarios as in the full example above. A DAO inside a transaction **must not commit, roll back, or close the connection** passed in by the service; the layer owning the transaction decides its lifecycle.

### Notes about pools

`Connection.close()` on a pooled connection typically **returns the connection to the pool**, rather than necessarily closing the physical socket. Therefore:

- Acquire a connection for an appropriately sized business scope, then close it promptly.
- Restore `autoCommit` after the transaction completes; drivers/pools may have automatic reset mechanisms, but application code should not rely on unverified behavior.
- If a severe error leaves the transaction state uncertain, configure eviction/validation policies in the pool according to the documentation of the library in use.
- Do not hold a connection open across user wait time, long HTTP calls, or unrelated processing: long transactions can hold locks and increase deadlock risk.

### Local transactions do not span external systems

`conn.rollback()` only discards changes participating in the transaction on that connection/DB. It **does not automatically revoke** sent emails, completed HTTP payment requests, or writes to another DB. Cross-system workflows require separate design, such as transactional outbox, idempotency, or compensating orchestration; that is outside the scope of a single `Connection.commit()`.

## 9. Common misconceptions and mistakes

### “Auto-commit means there is no transaction”

**False.** Each individual statement is still processed by the DBMS within a transaction; the difference is that the application does not control commit timing for **multiple statements together**.

### “Just call `rollback()` when a statement fails”

**Insufficient.** If `autoCommit = true`, previously completed statements may already be committed. To roll back the entire sequence, disable auto-commit **before executing** the sequence of operations.

### “`executeUpdate()` not throwing an error means the business operation succeeded”

**False.** An `UPDATE ... WHERE id = ?` statement may affect `0` rows. Depending on business rules, you must check the row count and roll back.

### “Closing the `Connection` will always roll back”

**Cannot be assumed.** Behavior when closing a connection with an active transaction can depend on the driver/DBMS/pool. Always explicitly confirm or discard the transaction.

### “Re-enabling auto-commit in `finally` is harmless”

**False.** Switching auto-commit from false to true while a transaction still exists can cause the transaction to be committed unintentionally. You must `commit()` or `rollback()` first.

### “With a manual transaction, isolation does not matter”

**False.** `autoCommit` determines **who/when to commit**; isolation determines **how concurrent transactions can observe and affect one another**. Having a transaction does not mean all concurrency bugs, lost updates, deadlocks, or phantom reads are solved. The appropriate isolation level depends on requirements and the DBMS.

### “Running a batch under auto-commit is guaranteed to be atomic overall”

**There is no general guarantee of this.** `PreparedStatement.addBatch()` and `executeBatch()` optimize sending/executing multiple operations but do not automatically replace a business transaction. If you want a batch—or a batch plus other updates—to commit/roll back together, place them inside a manual transaction and check `BatchUpdateException`/update counts according to the driver.

### “DDL statements always roll back like DML”

**Depends on the DBMS.** Some DBMSs have implicit commit rules for DDL (`CREATE`, `ALTER`, `DROP`). Do not apply the assumption that "every SQL statement can be rolled back" without verifying the documentation of the DBMS and storage engine in use.

## 10. Self-check with scenarios

**Scenario 1.** A service runs two `UPDATE` statements on the same connection, with default `autoCommit = true`. The first succeeds; the second fails. Does calling `rollback()` undo the first statement?

**Answer:** no. The first statement already committed upon completion. To make the operation atomic, disable auto-commit before the first statement and explicitly commit/roll back after the steps.

**Scenario 2.** After calling `connection.commit()` successfully with `autoCommit = false`, will the next `UPDATE` statement auto-commit?

**Answer:** no. `autoCommit` remains `false`. The next statement belongs to a new application-controlled transaction and needs its own commit/rollback.

**Scenario 3.** A function receives a `Connection` from a service, then calls `setAutoCommit(true)` before running a `SELECT` for convenience. What could happen?

**Answer:** if the connection has an unfinished transaction, changing the mode may commit the service's changes, breaking the business boundary. A function receiving a connection should respect the transaction owner.

**Scenario 4.** You execute a batch of 500 `INSERT` statements. The requirement is "if any record is invalid, none of the 500 records may be saved". What should you do?

**Answer:** run the batch inside a manual transaction, check results/errors per the driver; commit only when the entire group is valid, otherwise roll back. Do not rely on `executeBatch()` alone to guarantee atomicity.

**Scenario 5.** The database has deducted the source account balance, but the update on the receiving account returns `0` rows. Can the application call commit?

**Answer:** no. Since both steps form one transfer transaction, `0` rows on the credit step is a business failure; roll back the entire transaction and return an appropriate failure result.

## Takeaways

- **`autoCommit = true`**: each SQL statement is confirmed automatically upon completion; suitable for standalone operations.
- **`autoCommit = false`**: SQL statements on the same connection are grouped into one transaction; the application explicitly calls `commit()` or `rollback()`.
- **Transaction boundary belongs to the connection**: do not open a new connection in each DAO when you want to share a transaction.
- **Check both business results and `SQLException`**: `0` updated rows can still require a rollback.
- **Restore auto-commit only after the transaction has ended**; do not rely on `close()` to discard uncommitted data.
- **Isolation, batching, performance, and network errors during commit** are related concerns that must be evaluated separately; manual commit does not automatically solve everything.
