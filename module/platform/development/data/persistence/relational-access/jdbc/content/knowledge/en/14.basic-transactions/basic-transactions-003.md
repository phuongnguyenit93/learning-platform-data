# Starting a Business Scope by Configuring `autoCommit` Appropriately

## Learning objectives

In **JDBC**, a Java application can execute SQL through a driver using `Connection` and `PreparedStatement`, and read data using `ResultSet`. However, when a business operation consists of **multiple SQL statements that must all succeed or all be canceled together**, simply writing correct SQL statements is not enough. You need to define a **transaction boundary** on the right connection, and the critical starting step is configuring `autoCommit` appropriately **before executing SQL belonging to that business operation**.

This lesson in the **Basic Transactions** chapter focuses on when and how to use `Connection.setAutoCommit(false)`, how to maintain a single business scope across multiple `PreparedStatement`s, and the responsibility to conclude with `commit()` or `rollback()`. A clear understanding of boundaries helps prevent CRUD operations, batch writes, and error handling in JDBC from accidentally leaving partially saved data.

After this lesson, you will be able to:

- Explain the meaning of `autoCommit=true` and `autoCommit=false` for a `Connection`.
- Determine when a business operation requires **a manual transaction** and where to place `setAutoCommit(false)`.
- Execute multiple SQL statements on the **same connection**, then `commit` or `rollback` on the appropriate branch.
- Avoid pitfalls when re-enabling `autoCommit`, when each repository opens its own connection, and when returning connections to a pool.
- Distinguish pre-commit failures from exceptions thrown by `commit()` itself.

## 1. A business scope is not necessarily equal to a single SQL statement

Suppose a service transfers 250,000 VND from account A to account B. The business operation requires two changes:

1. Deduct 250,000 VND from A, provided A has sufficient balance.
2. Add 250,000 VND to B.

If money is only deducted from A and cannot be added to B, the data becomes inconsistent. We want both changes to be **one atomic unit**: either confirmed together or canceled together. That is why a transaction is needed.

Conversely, when you only need to read a public list or perform an independent `UPDATE` statement that already enforces its own required conditions, auto-commit mode is usually sufficient. Not every Java method or every HTTP request has to contain a manual transaction.

Points to distinguish:

- **Business scope:** the set of operations that must stay consistent together, such as "money transfer".
- **JDBC transaction scope:** the statements executed on one `Connection` under the corresponding transaction mode, from when operations in the transaction begin until `commit()` or `rollback()` ends it.
- **Resource scope:** the duration the application holds `Connection`, `PreparedStatement`, and `ResultSet`. Resources may be opened/closed around a business operation, but closing resources **does not replace** an explicit transaction-ending call.

For a local JDBC transaction, **the same `Connection`** is the core requirement. Two SQL statements using two different connections do not automatically become one transaction just because they point to the same database.

## 2. The two `autoCommit` modes

By the JDBC contract, a new `Connection` is normally created in **`autoCommit=true`** mode. However, a connection pool or environment configuration may supply a connection in a different state, so at the boundary you should check your assumptions when needed using `connection.getAutoCommit()`.

| Criterion | `autoCommit=true` | `autoCommit=false` |
| --- | --- | --- |
| How changes are confirmed | Each SQL statement is auto-committed per JDBC/driver statement-completion rules | Application explicitly requests `commit()` |
| When a subsequent SQL statement fails | The previous statement may already be committed and cannot be rolled back by a new transaction | Can roll back all **uncommitted** changes in the current transaction |
| Suitable for | Standalone SQL tasks where multiple statements do not need to be grouped | Multi-statement business operations requiring consistency, some batch write flows |
| Who ends the transaction? | Driver/database according to auto-commit mode | Business orchestration code calling `commit()` or `rollback()` |
| Manual `commit()`/`rollback()` calls | Inappropriate; these methods may throw `SQLException` when auto-commit is on per JDBC contract | The two fundamental operations for ending a transaction |

Under `autoCommit=true`, a statement is typically committed upon **completion**. For queries returning a `ResultSet`, the notion of "completion" can depend on iterating/closing the result; do not interpret every `executeQuery()` as instantaneously ending a read transaction. For standalone DML statements, this remains the commonly used mode.

### Example of the difference across two updates

```text
Auto-commit mode:
  UPDATE A (succeeds) -> change to A is committed
  UPDATE B (fails)    -> cannot undo the committed change to A

Manual transaction mode:
  setAutoCommit(false)
  UPDATE A (succeeds)
  UPDATE B (fails)
  rollback()           -> discards uncommitted changes for the entire operation

When both updates succeed:
  setAutoCommit(false)
  UPDATE A
  UPDATE B
  commit()             -> confirms both changes in the same transaction
```

**Key takeaway:** You must set `autoCommit=false` **before the first SQL statement** of a business operation requiring atomicity. If you wait until after updating A to disable auto-commit, A may already have been confirmed separately and will no longer be in the same transaction as B.

## 3. Where should the transaction boundary be placed?

For a money transfer operation, the scope usually belongs in the **orchestration service layer** rather than inside individual query functions or individual repositories. A sensible sequence is:

1. Perform simple input validation that does not need the database, such as ensuring the amount is positive and the source account differs from the destination account.
2. Obtain a `Connection` from the `DataSource`.
3. **Before the first business SQL statement**, call `connection.setAutoCommit(false)`.
4. Execute the SQL operations using `PreparedStatement` **on that connection**.
5. If all steps are valid, call `connection.commit()` once at the end of the scope.
6. If a step fails **before calling commit**, call `connection.rollback()` and propagate the error to the caller.
7. Close resources and let the connection management mechanism handle remaining state according to the driver/pool contract.

```mermaid
flowchart TD
    A["Receive business request"] --> B["Validate input"]
    B --> C["Obtain Connection from DataSource"]
    C --> D["setAutoCommit(false) before first SQL"]
    D --> E["Execute SQL statements on same Connection"]
    E --> F{"Error before commit?"}
    F -->|Yes| G["Request rollback()"]
    G --> H["Report error / handle rollback failure"]
    F -->|No| I["Call commit()"]
    I --> J{"commit() confirmed?"}
    J -->|Yes| K["Complete successfully"]
    J -->|Unclear| L["Preserve error and reconcile commit outcome"]
    H --> M["Release resources safely"]
    K --> M
    L --> M
```

Calling `setAutoCommit(false)` switches the **transaction control mode** to manual; it does not necessarily send a `BEGIN` statement to the server immediately. When the physical transaction actually starts can depend on the DBMS, driver, and first SQL statement. Think of this as **initializing the boundary on the JDBC side**, while the database implements the details according to its semantics.

If you need to set an *isolation level* or other transaction attributes, check the rules of the driver/DBMS and configure them **before business statements begin**. Do not arbitrarily change isolation in the middle of an active transaction.

## 4. Complete example with `DataSource` and `PreparedStatement`

Suppose the `accounts` table has:

| Column | Meaning |
| --- | --- |
| `id BIGINT` | Account primary key |
| `balance DECIMAL(19, 2)` | Monetary balance exact to the database scale |

The following example uses `BigDecimal` to represent monetary amounts and two `UPDATE` statements within one transaction. The sample SQL statements only illustrate an internal transfer business flow; a production system also needs authorization checks, a ledger, request uniqueness, concurrency control, and appropriate reconciliation mechanisms.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (fromId == toId || amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Two distinct accounts and a positive amount are required"
            );
        }

        try (Connection connection = dataSource.getConnection()) {
            // Transaction boundary: set before any business SQL.
            connection.setAutoCommit(false);

            try {
                int debited = debit(connection, fromId, amount);
                if (debited != 1) {
                    throw new SQLException(
                        "Source account does not exist or has insufficient balance"
                    );
                }

                int credited = credit(connection, toId, amount);
                if (credited != 1) {
                    throw new SQLException(
                        "Receiving account does not exist"
                    );
                }
            } catch (SQLException | RuntimeException error) {
                // This branch handles errors occurring BEFORE commit().
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    // Preserve original cause and rollback failure.
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }

            // Commit only when both UPDATE statements succeeded.
            // Errors right inside commit() may leave the outcome unclear;
            // hence it is outside the "pre-commit error" catch above.
            connection.commit();
        }
    }

    private static int debit(Connection connection,
                             long accountId,
                             BigDecimal amount) throws SQLException {
        String sql = """
            UPDATE accounts
               SET balance = balance - ?
             WHERE id = ? AND balance >= ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, amount);
            return ps.executeUpdate();
        }
    }

    private static int credit(Connection connection,
                              long accountId,
                              BigDecimal amount) throws SQLException {
        String sql = """
            UPDATE accounts
               SET balance = balance + ?
             WHERE id = ?
            """;

        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            return ps.executeUpdate();
        }
    }
}
```

The example uses **Java 17+** for multiline SQL strings (*text blocks*). Core transaction APIs `setAutoCommit`, `commit`, `rollback`, and `PreparedStatement` have long existed in JDBC. For older Java versions, replace text blocks with regular strings.

### Why does this design fit the business boundary?

- `DataSource.getConnection()` provides **one connection**; both `debit` and `credit` use that exact `connection` parameter.
- `setAutoCommit(false)` runs **before** creating/executing `PreparedStatement`s for the business updates.
- `executeUpdate()` returns the number of affected rows. If the debit or credit statement does not affect exactly one account, the code detects the failure and requests `rollback()`.
- `commit()` is placed **after** both operations, so there is no case where the application explicitly confirms the debit without the credit.
- `try-with-resources` closes each `PreparedStatement` and the `Connection` even on error; explicit rollback remains the application's responsibility.
- `BigDecimal` avoids floating-point numbers for representing money; schema, precision, and rounding rules must match real requirements.

The statement `UPDATE ... WHERE balance >= ?` embeds the sufficient-balance check directly inside the debit operation itself, instead of reading the balance and making a decision on a value that might already have changed. Correctness under transaction concurrency still relies on constraints, isolation levels, and characteristics of the DBMS in use.

### Which errors trigger rollback in the example?

The `catch` block wraps only **the two SQL statements before commit**. If a statement fails or logic inside the block throws `RuntimeException`, the application attempts `rollback()`. If rollback also fails, the second exception is recorded via `addSuppressed(...)` so the original error is not lost.

Placing `connection.commit()` **outside** this `catch` block is intentional: when the commit call itself throws `SQLException`, you must not immediately conclude that the transaction was not persisted. The database may have committed while the response was lost, for example due to a dropped connection. The state is then **indeterminate** until proven by the driver/DBMS or a reconciliation step.

The example illustrates a transaction boundary, **not a production-ready transfer implementation**. For critical operations, attach a unique request ID and audit trail within the same transaction to reconcile if a commit response is lost. If `Connection.close()` encounters an error after `commit()` has already succeeded, the resource-closing error does not mean the commit was canceled.

## 5. `autoCommit` state in the `Connection` lifecycle

`setAutoCommit(false)` is **not** a statement that "opens a transaction once and closes itself". It is a state property on `Connection`:

```mermaid
stateDiagram-v2
    [*] --> Auto: New/pooled Connection
    Auto --> Manual: setAutoCommit(false)
    Manual --> Manual: commit() or rollback(), mode stays false
    Manual --> Auto: setAutoCommit(true)
    Auto --> [*]: close()
    Manual --> [*]: close() / driver or pool handling
```

Two easily overlooked points:

**First, `commit()` or `rollback()` does not automatically re-enable `autoCommit=true`.** Once manual mode is set, subsequent SQL statements on the same connection remain in that mode until the property is changed or the connection is reset/closed according to the relevant contract.

**Second, changing `autoCommit` mode while a transaction is active may cause the transaction to commit.** JDBC specifies that calling `setAutoCommit` in a way that **actually changes the mode** during a transaction may end the current transaction by committing it. Thus, this is a very dangerous pattern:

```java
// ANTI-PATTERN: do not use in applications!
connection.setAutoCommit(false);
updateFirstTable(connection); // Succeeds
updateSecondTable(connection); // Might throw an error

// If placed carelessly in finally, setAutoCommit(true) may
// commit lingering changes instead of rolling back!
connection.setAutoCommit(true);
```

**Do not treat `setAutoCommit(true)` as a way to cancel a transaction.** If cancellation is needed, call `rollback()` first; only consider switching modes after confirming the transaction has ended safely.

### Should you restore `autoCommit` or just close the connection?

There are two different contexts:

| Context | Who owns the connection? | How to manage state |
| --- | --- | --- |
| Service acquires connection via `DataSource.getConnection()` and closes it after the business operation | Service owns the borrowed connection's lifecycle | Use `try-with-resources`; configure and verify that the pool rolls back/resets state on return; do not treat close as a guaranteed rollback |
| Function receives a connection passed in by the caller | Caller owns the connection | Function only executes SQL; **do not** arbitrarily `commit`, `rollback`, change `autoCommit`, or `close` |
| Application intentionally reuses the connection to run other work | Transaction management layer owns it | End the transaction via commit/rollback, then restore the original mode if needed; do not enable true if the transaction is still pending or in an unknown state |

Once the transaction is known to have ended safely, orchestration code can save and restore the initial state:

```java
boolean original = connection.getAutoCommit();
connection.setAutoCommit(false);
try {
    // ... business SQL statements
    connection.commit(); // Only proceed when confirmed successful.
} finally {
    // Only restore when the transaction is known to have ended safely.
    // Do not use finally to unconditionally enable true
    // if commit/rollback has not completed or has failed.
}
```

The snippet above illustrates **observing the original state** and warns about cleanup, not a complete error-management template to copy verbatim. When a transaction ends **definitely** and the connection remains usable, restoration can be done via `connection.setAutoCommit(original)`. If `commit()` or `rollback()` has an uncertain outcome, do not blindly switch modes; isolate/discard the connection according to driver and pool capabilities, and reconcile business state.

In many connection pools, `close()` on a logical connection effectively returns it to the pool, with mechanisms to reset `autoCommit` and roll back unfinished transactions. However, **do not assume every pool/driver behaves the same**. Check the configuration and contract of the pool in use, especially when a connection fails mid-transaction.

## 6. Avoid accidentally splitting one business operation across multiple connections

Below is an example with an **incorrect transaction boundary**:

```java
void transfer(long fromId, long toId, BigDecimal amount)
        throws SQLException {
    debitRepository.debit(fromId, amount); // Opens connection A on its own.
    creditRepository.credit(toId, amount); // Opens connection B on its own.
}
```

If each repository calls `dataSource.getConnection()` separately and allows auto-commit, the first call may already be saved even if the second fails. Even if each repository calls `setAutoCommit(false)` itself, they are still running **two independent transactions** on two connections.

A clear approach with plain JDBC is to **push the connection down from the orchestration layer**:

```java
void transferWithinTransaction(Connection connection,
                               long fromId, long toId,
                               BigDecimal amount) throws SQLException {
    debitRepository.debit(connection, fromId, amount);
    creditRepository.credit(connection, toId, amount);
}

// The service layer wraps the call above with:
// setAutoCommit(false) -> operations -> commit()/rollback().
```

Repositories should only execute SQL and return results, without deciding when to end a transaction owned by the service layer. If the project uses a transaction manager or framework like Spring, let the framework manage boundaries according to its contract; do not arbitrarily mix manual control with it.

You should also avoid placing HTTP calls, user waits, or long-running external service calls in the middle of a transaction. Those activities increase connection hold time and database lock duration, and external systems do not automatically belong to the JDBC transaction.

## 7. When do you not need to disable `autoCommit`?

`setAutoCommit(false)` is not always the best choice.

| Situation | Usually reasonable choice | Reason |
| --- | --- | --- |
| A standalone `UPDATE` where all conditions are inside the SQL | `autoCommit=true` | A single SQL statement is usually sufficient as a self-confirming unit |
| Multiple DML statements that must succeed or cancel together | `autoCommit=false` | Requires `commit()`/`rollback()` for the whole group |
| A simple `SELECT` not needing a multi-read snapshot | Usually keep default mode | No need to hold a manual transaction open unnecessarily |
| Reading multiple queries needing the same data snapshot | Read transaction with appropriate isolation | Disabling autoCommit alone **does not guarantee** a snapshot; understand your DBMS |
| Writing multiple statements via `executeBatch()` needing atomicity | Manual transaction when DBMS/driver supports the desired semantics | Auto-commit may let part of the batch succeed; per-statement errors must be evaluated |
| DDL statements like `CREATE TABLE` | Check DBMS documentation | Some DBMSs auto-commit around DDL regardless of transaction grouping intent |

This lesson does not lay down a rule that "every database query must disable autoCommit". The decision depends on business consistency requirements, lock/connection holding costs, and transaction capabilities of the SQL statements being executed.

## 8. Common mistakes when starting a transaction

### 8.1. Enabling manual mode too late

```java
updateAccountA(connection);       // May already have auto-committed.
connection.setAutoCommit(false);
updateAccountB(connection);       // New transaction.
connection.rollback();            // Cannot undo the already committed UPDATE A.
```

**Fix:** place `connection.setAutoCommit(false)` before the `updateAccountA` call.

### 8.2. Changing `autoCommit` inside a lower-layer query method

If a repository calls `setAutoCommit(true)` to "clean up" while the service still has an active transaction, it may prematurely commit part of the business operation. Each transaction needs **one boundary owner**: the orchestration layer decides when it starts and ends.

### 8.3. Forgetting to end the transaction after an error

If code only calls `commit()` on the success path and omits `rollback()` on the error path, the connection may retain unconfirmed changes and hold resources/locks. Pre-commit error paths must be handled with an explicit rollback, catching rollback failures as well and ensuring the connection is managed safely.

### 8.4. Treating a commit error as proof that the transaction did not commit

An exception from `commit()` may occur because the response was lost after the database already recorded the transaction. Do not retry an operation with irreversible effects solely because a `SQLException` occurred at that moment. Record request IDs, monitor errors, and reconcile; safe retryability depends on business idempotency mechanisms.

### 8.5. Holding a transaction open too long

Starting a transaction before a slow network API call or performing lengthy computations between SQL statements increases connection hold time and can hold locks for too long. Group the SQL operations requiring atomicity into a short scope that just covers the business operation.

### 8.6. Confusing a local transaction with a multi-datasource transaction

A regular JDBC `Connection` only controls the local transaction for that connection. Connections to two different databases or two different services do not automatically join a distributed transaction just because they share a `try` block. That scenario requires dedicated coordination, such as XA/JTA or an appropriate saga/outbox design.

## 9. Practical checks and hands-on exercises

You can verify a few assumptions by logging at the boundary (without logging sensitive data):

```java
try (Connection connection = dataSource.getConnection()) {
    boolean initialMode = connection.getAutoCommit();
    System.out.println("autoCommit before operation: " + initialMode);

    connection.setAutoCommit(false);
    System.out.println("autoCommit after setting: "
                       + connection.getAutoCommit());

    // Only a configuration check example, no DML executed yet.
    connection.rollback(); // End any manual transaction if present.
}
```

In an integration environment, test the following scenarios:

1. **Both updates succeed:** call `commit()` and read back from a new connection; both changes must appear.
2. **Second step fails before commit:** call `rollback()`; verify the first step no longer has effect.
3. **Repository accidentally uses a different connection:** observe that the transaction no longer shares a boundary, then refactor it to accept `Connection` from the caller.
4. **Switching to `autoCommit=true` while changes are pending:** in an isolated test environment, observe the behavior and compare against the driver contract; never use this technique in production logic.
5. **Failure right when calling commit:** instead of always assuming "rolled back", model the potentially indeterminate state and reconciliation plan.

### Self-check questions

**Question 1.** Why is it necessary to call `setAutoCommit(false)` before the first SQL statement of a two-update business operation?

*Answer hint:* If the first statement runs in auto-commit mode, it may already be confirmed; rolling back at a later statement cannot undo the earlier result.

**Question 2.** After calling `connection.commit()` successfully, does `getAutoCommit()` automatically change back to `true`?

*Answer:* No; `autoCommit` remains `false` until explicitly changed or the connection is reset per the management mechanism's contract.

**Question 3.** Two repositories use the same `DataSource`, but each acquires its own `Connection`. Are they automatically in the same transaction?

*Answer:* No. For a local JDBC transaction, the same `Connection` and the same orchestration boundary are required.

**Question 4.** Should `setAutoCommit(true)` be placed unconditionally in `finally` after a SQL statement fails?

*Answer:* No. If the transaction is still active, switching to auto-commit mode may commit changes that were not discarded. You must finish the transaction safely before restoring the mode.

**Question 5.** When `commit()` throws a connection-lost error, does the application have enough information to conclude the database rolled back?

*Answer:* No. The failure may have occurred after the database already committed; the indeterminate state must be handled according to driver, database, and business reconciliation policies.

## Conclusion

Starting a business scope in JDBC means deciding **which SQL statements must be processed together** and calling `setAutoCommit(false)` on the **right `Connection` before the first business SQL statement**. Operations sharing the connection are coordinated to a single `commit()` or `rollback()` point, while lower-layer repositories do not alter that boundary on their own. Connection lifecycle must be managed carefully, especially when returning connections to a pool, and `setAutoCommit(true)` must not be confused with rollback. For independent operations, auto-commit mode may be the simpler choice; for multi-step operations requiring atomicity, a short manual transaction with clear ownership is a safe foundation.
