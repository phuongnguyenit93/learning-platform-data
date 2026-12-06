# Undoing Data Changes with `rollback` in JDBC

In Java applications using JDBC, a business operation often requires multiple SQL statements to succeed together. For example, transferring 150,000 VND from account A to account B must **debit account A and credit account B**. If the second SQL statement fails while the first has already been permanently saved, the total amount becomes wrong. A **transaction** groups related changes into a single unit; `rollback` is the operation that **discards uncommitted changes within that transaction**.

This lesson belongs to the *Basic Transactions* chapter of JDBC. We will use `Connection.setAutoCommit(false)`, `commit()`, `rollback()`, `PreparedStatement`, `Savepoint`, and `SQLException` handling to roll back within the right scope, safely handle errors, and clearly understand what `rollback` **cannot** undo.

## 1. What scope does `rollback` operate on?

A transaction has two common ways of ending:

- **`commit()`:** confirms the changes of the current transaction so they are persisted according to the DBMS's guarantees.
- **`rollback()`:** discards uncommitted changes of the current transaction, returning transaction-managed data to its state prior to those changes.

Mental diagram:

```text
Start transaction on a Connection
              |
     UPDATE / INSERT / DELETE
              |
      +-------+-------+
      |               |
  All valid      Error / cancel
      |               |
   commit()        rollback()
      |               |
   Confirm       Discard changes
```

Crucially, **rollback scope is tied to the transaction of the exact `Connection` executing the SQL**:

- `connection.rollback()` affects uncommitted changes on that connection; it does not automatically undo committed transactions or transactions on other connections.
- If a transaction modifies multiple tables, rollback can discard changes across the entire transaction, provided the objects and operations are transaction-supported by the DBMS.
- Rollback does not mean every side effect in the program is reversed. Sending emails, calling payment APIs, writing files, or emitting events to external systems require separate compensation/orchestration mechanisms.
- Rolling back to a **savepoint** only discards work after the savepoint, rather than discarding the entire transaction; this is illustrated in a later section.

The **atomicity** property of ACID is precisely the "all or nothing" requirement for changes belonging to a transaction. Other ACID properties—isolation, consistency, durability—still affect correctness, but `rollback` primarily serves atomicity when a transaction fails.

## 2. Mandatory prerequisite: controlling `autoCommit`

A new JDBC connection is usually in `autoCommit = true` mode. In that mode, each completed SQL statement is typically committed according to JDBC and DBMS rules. If you run two separate `UPDATE` statements, the first may already commit before the second reports an error; **calling rollback at that point cannot revert the first statement**.

To explicitly group multiple SQL statements into one transaction:

```java
Connection connection = dataSource.getConnection();
connection.setAutoCommit(false);

// Execute SQL statements belonging to the same transaction...
connection.commit();     // When everything succeeds
// Or:
// connection.rollback(); // When discarding uncommitted changes
```

The snippet above only shows the key calls; application code must close the connection using `try-with-resources` and handle errors as shown in the complete examples below.

When `autoCommit=false`:

1. A transaction is initiated per the DBMS/JDBC transaction-start mechanism when suitable SQL is executed.
2. Multiple `INSERT`, `UPDATE`, and `DELETE` statements on the **same connection** can belong to one transaction.
3. `commit()` or `rollback()` ends the current transaction; subsequent SQL statements can start a new transaction in this mode.
4. Switching to `setAutoCommit(true)` while a transaction is active **may cause that transaction to be committed according to JDBC rules**. Therefore, never use changing auto-commit mode as cleanup after an error.

| State | Two consecutive `UPDATE` statements | Can `rollback()` rescue the first statement? |
|---|---|---|
| `autoCommit=true` | Each statement may be committed individually upon completion | **No**, if the first statement already committed |
| `autoCommit=false`, before `commit()` | Both statements belong to the same transaction on the connection | **Yes**, if the DB/table and operations support transactions |
| `commit()` already succeeded | Changes have been confirmed | **No**; a new compensating transaction is needed if business rules allow |

Normally, calling `rollback()` when a connection is at `autoCommit=true` is invalid per JDBC and may throw `SQLException`. To use explicit rollback, disable auto-commit **before** statements requiring atomicity.

## 3. Small example: update then undo

Suppose there is an accounts table:

```sql
CREATE TABLE accounts (
    id       BIGINT PRIMARY KEY,
    owner    VARCHAR(100) NOT NULL,
    balance  DECIMAL(18, 2) NOT NULL
);

INSERT INTO accounts (id, owner, balance)
VALUES (1, 'An', 500000.00),
       (2, 'Binh', 300000.00);
```

Use a connection obtained from `DataSource`. The example below intentionally performs an update and then calls **rollback for demonstration**, so the balance after the transaction must return to its original value:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class RollbackDemo {
    private RollbackDemo() {}

    public static void run(DataSource dataSource) throws SQLException {
        String sql = "UPDATE accounts SET balance = balance - ? " +
                     "WHERE id = ?";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try (PreparedStatement ps =
                         connection.prepareStatement(sql)) {
                ps.setBigDecimal(1, new BigDecimal("50000.00"));
                ps.setLong(2, 1L);

                int rows = ps.executeUpdate();
                if (rows != 1) {
                    throw new SQLException(
                            "Source account does not exist");
                }

                // Discard the change just made to demonstrate rollback.
                connection.rollback();

            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

After `RollbackDemo.run(...)` completes successfully:

```sql
SELECT id, balance FROM accounts ORDER BY id;
-- 1 | 500000.00
-- 2 | 300000.00
```

Point to observe: `executeUpdate()` can return 1 even though the change **has not been committed**. The connection executing the operation can typically read its own uncommitted changes; other connections may not see those changes depending on isolation level. `rollback()` ends the transaction and removes the effect of the `UPDATE`. The verification `SELECT` afterward should be run after the method finishes, or on a connection whose rollback has completed.

When writing actual business operations, do not unconditionally place `rollback()` after every SQL statement; you need `commit()` on the success branch and `rollback()` on the failure branch.

## 4. Complete JDBC pattern: money transfer with `commit` or `rollback`

Suppose a user wants to transfer money between two accounts in the same database. Business steps:

1. Validate that the transfer amount is positive and the two accounts are different.
2. Debit the source account **only if the balance is sufficient**.
3. Credit the destination account.
4. If both statements update exactly one row, `commit()`; if a step fails, `rollback()`.

Use `BigDecimal` for monetary values and `PreparedStatement` to parameterize SQL:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public final class TransferRepository {
    private TransferRepository() {}

    public static void transfer(
            DataSource dataSource,
            long fromAccount,
            long toAccount,
            BigDecimal amount) throws SQLException {

        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Transfer amount must be greater than 0");
        }
        if (fromAccount == toAccount) {
            throw new IllegalArgumentException(
                    "Both accounts must be different");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                int debited = debit(connection, fromAccount, amount);
                if (debited != 1) {
                    throw new SQLException(
                            "Source account does not exist or has insufficient funds");
                }

                int credited = credit(connection, toAccount, amount);
                if (credited != 1) {
                    throw new SQLException(
                            "Receiving account not found");
                }

                // Confirm only when all steps succeed.
                connection.commit();

            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    // Preserve original error and record rollback error for investigation.
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }

    private static int debit(
            Connection connection, long accountId, BigDecimal amount)
            throws SQLException {

        String sql = "UPDATE accounts " +
                "SET balance = balance - ? " +
                "WHERE id = ? AND balance >= ?";

        try (PreparedStatement ps =
                     connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, amount);
            return ps.executeUpdate();
        }
    }

    private static int credit(
            Connection connection, long accountId, BigDecimal amount)
            throws SQLException {

        String sql = "UPDATE accounts " +
                "SET balance = balance + ? " +
                "WHERE id = ?";

        try (PreparedStatement ps =
                     connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            return ps.executeUpdate();
        }
    }
}
```

Example call:

```java
TransferRepository.transfer(
        dataSource,
        1L,
        2L,
        new BigDecimal("150000.00"));
```

If both SQL statements succeed, starting from initial balances `500000.00` and `300000.00`, the results are `350000.00` and `450000.00`. If the receiving account does not exist, the credit statement updates 0 rows; the method throws `SQLException`, calls `rollback()`, and the source account balance reverts to its pre-transaction value.

### Why is this design safer than just "checking beforehand"?

The condition `balance >= ?` lives right inside the debit `UPDATE` statement, so it does not rely on a stale `SELECT` balance result read prior to updating. Returning exactly 1 row is part of the business condition. However, production applications still need **isolation/locking** design, deadlock handling policies, monetary precision rules, and data constraints tailored to the DBMS.

In particular, both `UPDATE` statements must use the **same `Connection`**. If each `debit`/`credit` method opens a new connection on its own, two different transactions may be created; calling `rollback()` on the outer connection will not undo what the other connection already committed.

### Distinguishing business result from commit result

If an error occurs **before calling commit**, a successful rollback can discard unconfirmed changes. However, if `connection.commit()` throws a `SQLException` due to connection loss or network failure, the application may **not know for sure** whether the DBMS committed or not. Calling rollback in `catch` is a handling effort, not proof that the transaction was never committed. For money transfers, unique transaction IDs, duplicate-processing prevention, and status reconciliation are needed before automatically retrying.

## 5. Error handling without losing the root cause of failure

A JDBC statement can throw `SQLException` due to foreign key constraints, unique constraints, timeouts, deadlocks, connection loss, or driver errors. Some data-processing steps can also throw `RuntimeException`. The principles are:

- When a transaction has uncommitted changes and a step fails, **attempt to roll back immediately on that connection**.
- If rollback also fails, preserve the original exception and attach the rollback failure so the root cause is not lost.
- Do not continue using the connection for new business queries inside a failed transaction. With some DBMSs (notably PostgreSQL), after a SQL error inside a transaction, subsequent statements may be rejected until rollback.
- Always close `ResultSet`, `PreparedStatement`, and `Connection` with `try-with-resources`. Closing a connection only releases/returns the resource; **do not rely on `close()` as a guarantee replacing `rollback()`** because behavior when an unfinished transaction remains depends on the driver, DBMS, and pool.

Core pattern:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // All JDBC operations of the same transaction.
        // ...
        connection.commit();

    } catch (SQLException | RuntimeException original) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            original.addSuppressed(rollbackFailure);
        }
        throw original;
    }
}
```

In some cases you may want to log and throw a different business exception instead of rethrowing `SQLException`, but you must retain `SQLState`, error codes, and rollback errors for investigation. Never **swallow exceptions**, return success, or silently ignore errors after a failed rollback.

### Why not blindly place `setAutoCommit(true)` in `finally`?

According to the JDBC contract, changing a connection's auto-commit state while a transaction is active may cause the current transaction to be committed. If the error branch could not roll back, a "cleanup" call to `setAutoCommit(true)` could have unpredictable consequences.

With a pooled `DataSource`, configure the pool to reset connection state upon return and verify that behavior. If your system manages/holds long-lived connections directly, restore the original mode only **after confirming the transaction ended safely**, and handle state-restoration errors separately. Do not toggle auto-commit between SQL statements belonging to one transaction.

## 6. Full rollback and partial rollback with `Savepoint`

Sometimes a transaction has completed a mandatory part and the next step is only a **tentative** operation that can be discarded while keeping the earlier part. JDBC supports `Savepoint` to mark a position within a transaction.

| JDBC command | Effect |
|---|---|
| `connection.setSavepoint()` | Creates a marker in the transaction |
| `connection.setSavepoint("name")` | Creates a named marker if supported by the driver |
| `connection.rollback(savepoint)` | Undoes changes made after that marker |
| `connection.rollback()` | Discards all uncommitted changes in the transaction |
| `connection.releaseSavepoint(savepoint)` | Releases the marker; not equivalent to `commit()` |

Example: create an order, try adding a draft note, then decide **not to save the draft note** while still saving the order:

```sql
CREATE TABLE orders (
    id      BIGINT PRIMARY KEY,
    status  VARCHAR(30) NOT NULL
);

CREATE TABLE order_notes (
    order_id BIGINT NOT NULL,
    note     VARCHAR(200) NOT NULL
);
```

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Savepoint;

public final class SavepointDemo {
    private SavepointDemo() {}

    public static void createWithoutDraftNote(
            DataSource dataSource, long orderId) throws SQLException {

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement ps = connection.prepareStatement(
                        "INSERT INTO orders(id, status) VALUES (?, ?)")) {
                    ps.setLong(1, orderId);
                    ps.setString(2, "CREATED");
                    ps.executeUpdate();
                }

                Savepoint beforeDraft = connection.setSavepoint();

                try (PreparedStatement ps = connection.prepareStatement(
                        "INSERT INTO order_notes(order_id, note) " +
                        "VALUES (?, ?)")) {
                    ps.setLong(1, orderId);
                    ps.setString(2, "Draft note");
                    ps.executeUpdate();
                }

                // Discard only the note added AFTER the savepoint.
                connection.rollback(beforeDraft);

                // The order added BEFORE the savepoint is still committed.
                connection.commit();

            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

After running successfully, the row in `orders` exists, while the draft row in `order_notes` does not. That is a **partial rollback**, not a nested transaction. If you do not call `commit()` after `rollback(savepoint)`, the part before the savepoint remains uncommitted.

Some conditions to keep in mind:

- A savepoint must belong to the **same connection/transaction**, and is only usable when `autoCommit=false`.
- The DBMS and driver might not support savepoints or may have limitations. You can check `connection.getMetaData().supportsSavepoints()` before using them.
- `rollback(savepoint)` does not guarantee undoing side effects outside the transactional system.
- When SQL in an optional step fails, only ignore the error and roll back to the savepoint if **that error type is allowed to be skipped by business rules**. Do not treat every `SQLException` (connection loss, deadlock, infrastructure failure) as an optional error you can continue past.

## 7. Rollback in JDBC batching and multi-table CRUD

`PreparedStatement.addBatch()`/`executeBatch()` sends multiple operations efficiently, but **a batch does not automatically create a safe transaction**. If you want all rows written or no rows written, place the batch inside a transaction with `autoCommit=false`.

```java
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;

public static void insertAccounts(
        Connection connection, List<Long> ids) throws SQLException {

    // Method receives a connection actively managed from outside.
    // The caller starts the transaction with setAutoCommit(false).
    String sql = "INSERT INTO accounts(id, owner, balance) " +
                 "VALUES (?, ?, ?)";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        for (Long id : ids) {
            ps.setLong(1, id);
            ps.setString(2, "New account " + id);
            ps.setBigDecimal(3, new java.math.BigDecimal("0.00"));
            ps.addBatch();
        }
        ps.executeBatch();
    }
}
```

The `insertAccounts` method only executes SQL statements; the **transaction owner** must ensure `commit()` or `rollback()` is called. For `BatchUpdateException`, the driver may have executed part of the batch before reporting the error and may provide `getUpdateCounts()`; do not assume data "reverted intact automatically" just because the batch threw an error. To achieve atomicity, roll back the entire transaction if the batch fails.

Caller pattern at the service layer:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        insertAccounts(connection, List.of(3L, 4L, 5L));
        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    }
}
```

The illustrative snippets from the two blocks above can be placed in the same method/class after adding the necessary imports and `dataSource` parameter. `List.of(...)` requires Java 9+. The key rule is **never let individual CRUD helpers commit on their own when they are a step in a larger transaction**.

## 8. What `rollback` cannot promise

Rollback has clear power within transaction scope, but it is not a "system-wide undo" operation.

### 8.1. Cannot reverse an already successful commit

After `commit()` succeeds, you cannot call `rollback()` to delete that commit. If the business needs to correct an error (such as refunding after payment), create a **compensating operation** in a new transaction, record the history, and ensure consistency.

### 8.2. Cannot undo operations outside the database

Suppose a JDBC transaction sent an "order placed successfully" email, then failed and rolled back the order. The sent email will not disappear. For systems involving queues, emails, or external APIs, consider **transactional outbox**, saga, or an equivalent coordination pattern as required, rather than treating DB rollback as a rollback of every side effect.

### 8.3. Does not guarantee every SQL type and DB object can be rolled back

Behavior depends on the DBMS and storage engine. Some DDL statements can implicitly commit; sequences/identity generators may allocate numbers that stay incremented even if the transaction rolls back; non-transactional tables/engines may not undo data. For example, do not test rollback by running `CREATE TABLE` and assuming every RDBMS will drop the table on rollback. Experiment with **DML on transactional tables** in the DBMS you use.

### 8.4. Does not automatically resolve deadlocks, timeouts, or broken connections

A deadlock or timeout may cause the DBMS to abort a single statement or the entire transaction, depending on the product and error type. After an exception, calling rollback is usually the appropriate state-cleanup step, though it may fail because the connection was lost. When implementing retries:

- Determine which errors are retryable based on SQLState/error codes and DBMS policy.
- Start a **new transaction** and re-execute the **entire business unit**, not just the last failed SQL statement.
- Ensure operations are idempotent or carry a business key/unique request ID to avoid double execution when commit state is unclear.

### 8.5. Does not replace isolation requirements

Two separate transactions can still contend over data. Transaction A's `rollback()` does not control transaction B; locking mechanisms, isolation levels, and data constraints are separate design responsibilities. In the money transfer example, the `balance >= ?` condition guards the debit directly at the SQL statement; real applications still need to account for concurrent access and deadlocks.

## 9. Common mistakes when using `rollback`

| Incorrect practice | Consequence | Fix |
|---|---|---|
| Forgetting `setAutoCommit(false)` before a SQL sequence needing atomicity | Earlier successful statements may already be committed | Disable auto-commit on the connection before the sequence of operations |
| Calling `rollback()` only when catching `SQLException`, while code can also throw `RuntimeException` | Business error branches may leave the transaction unfinished | Handle runtime errors appropriately as well, always ending the transaction explicitly |
| Using multiple connections for steps and rolling back one connection | Only rolls back that connection's transaction | Pass the same `Connection` to helpers participating in the transaction |
| Putting `commit()` inside a child DAO when the service still has further steps | Transaction is confirmed prematurely | Keep `commit/rollback` authority at the layer owning the whole business flow |
| Calling `setAutoCommit(true)` to "reset" before rolling back | May commit an active transaction | Roll back/commit before restoring state |
| Relying solely on `Connection.close()` | Behavior with unfinished transactions can differ across drivers/pools | Call `rollback()` or `commit()` explicitly |
| Ignoring errors from `rollback()` | Loses diagnostic info and risks misinterpreting transaction state | Attach rollback errors via `addSuppressed`/logging |
| Automatically re-running the transaction right after a `commit()` error | The previous transaction may actually have committed | Reconcile the result and use duplicate-prevention mechanisms |
| Assuming `rollback(savepoint)` also discards work before the marker | Persists unintended data upon subsequent commit | Distinguish full rollback from rollback to savepoint |
| Testing rollback using DDL or non-transactional tables | Draws wrong conclusions about atomicity | Test DML on the actual engine/configuration |

## 10. Hands-on self-check with JDBC

Using the `accounts` table from Section 3, assume initial balances are `500000.00` and `300000.00`.

**Scenario A — success:** run `transfer(dataSource, 1L, 2L, 150000.00)`. Check after commit: A has `350000.00` remaining, B has `450000.00`.

**Scenario B — destination account does not exist:** use `toAccount=999`. The debit on A may succeed temporarily, but the credit updates 0 rows; the code calls rollback. Verify A was not debited after the transaction finishes.

**Scenario C — insufficient funds:** try transferring more than A's balance. The debit statement with condition `balance >= ?` updates 0 rows; the program rolls back and does not credit B.

**Scenario D — savepoint:** create an order, add a note, roll back to the savepoint before the note, and commit. Verify only the order remains.

**Scenario E — mid-batch error:** insert rows with a duplicate primary key so a batch step fails. Verify rows inserted earlier in the same transaction do not remain after rollback, provided the DB/engine supports transactions.

An integration test can verify values before and after the transaction:

```java
// Illustrative test pseudocode, not a standalone Java method:
BigDecimal beforeA = queryBalance(1L);
BigDecimal beforeB = queryBalance(2L);

assertThrows(SQLException.class, () ->
        TransferRepository.transfer(
                dataSource, 1L, 999L,
                new BigDecimal("150000.00")));

assertEquals(beforeA, queryBalance(1L));
assertEquals(beforeB, queryBalance(2L));
```

`queryBalance` and `assertThrows`/`assertEquals` are test-suite helpers (e.g., JUnit) provided by the test author. Read balances **on a new connection after the method finishes**, to verify whether results were actually committed or not. Also verify no connections are left open or transactions left dangling when exceptions occur.

## 11. Checklist before applying in a project

1. Have you identified all SQL statements belonging to the **same business transaction**?
2. Are you using **a single `Connection`**, with auto-commit disabled before operations requiring atomicity?
3. Do you check affected rows, data constraints, and all success conditions before calling `commit()`?
4. Do you roll back on error, preserve the original error if rollback also fails, and close JDBC resources properly?
5. Do you distinguish "rollback failed" from "uncertain whether the transaction committed"?
6. Have you accounted for DDL, sequences, external side effects, and boundaries that rollback does not control?
7. If using savepoints, have you identified which part is undone and which part still must be committed?
8. Have you tested at least one **commit** path, one **rollback** path, and one **mid-step failure** case on the real DBMS/driver?

## Takeaways

- **`rollback()`** undoes **uncommitted** changes of the transaction on **that exact `Connection`**.
- **`setAutoCommit(false)`** is the standard step to group JDBC SQL statements into one transaction, and **`commit()`** is called only when all business conditions are met.
- **`rollback(savepoint)`** undoes part of a transaction; the portion before the savepoint remains uncommitted and must still be handled.
- **Rollback does not reverse an already successful commit**, operations outside the DB, or all types of DDL/sequences/engines.
- **Proper error handling** must preserve the original exception, record rollback failures, and avoid guessing state after commit/connection-loss errors.

Using `rollback` within the right scope keeps multi-step CRUD operations, JDBC batches, and critical business workflows consistent even when a SQL statement fails.
