# Designing Error-Handling Blocks That Preserve the Original Exception

A JDBC transaction typically executes multiple SQL statements as a single unit: either all changes are confirmed via `commit()`, or unconfirmed changes are discarded via `rollback()`. However, when `rollback()` itself, the `Connection` state-restoration step, or resource closing also fails, **which exception should be returned to the caller?**

For a Java application using JDBC, `DataSource`, `PreparedStatement`, `ResultSet`, and transactions, the critical answer is: **keep the exception that caused the business/SQL failure as the primary exception; attach errors arising during cleanup as supplementary information**. If error-handling code accidentally replaces the primary error with a `rollback()` error, operators might only see "connection closed" without knowing which SQL statement violated a constraint or caused a deadlock.

This lesson focuses on designing `try/catch/finally` blocks in the **Basic Transactions** chapter: distinguishing primary and secondary errors, using `Throwable.addSuppressed()`, leveraging `try-with-resources`, managing `autoCommit`, and testing cascading failure scenarios. Examples use standard JDBC APIs; specific transaction and connection pool behaviors must be verified against the actual driver and database.

## 1. Why can an error in `finally` mask the original error?

Suppose an application transfers money from account A to B. When the second `UPDATE` statement fails, the application must roll back. But the connection just dropped, so `rollback()` also throws a `SQLException`:

```text
executeUpdate()  -> SQLException A: deadlock / constraint / network ...
rollback()       -> SQLException B: connection is closed
close()          -> SQLException C: cannot return connection to pool
```

In this context, **A is the primary cause of the failure flow**, while B and C explain why recovery/cleanup also did not complete. If only B or C is returned, the information needed to identify the original failing operation is lost.

A common but unsafe way of writing this:

```java
try {
    connection.setAutoCommit(false);
    doBusinessUpdates(connection);
    connection.commit();
} catch (SQLException original) {
    connection.rollback();  // May throw a new error, masking original.
    throw original;
} finally {
    connection.close();     // Can also mask the propagating exception.
}
```

If `rollback()` fails, the `throw original` line is never executed. If `close()` throws an error inside `finally`, that error can replace the exception currently propagating. Both make incident diagnostics harder.

In particular, **never use `return` inside `finally`**. A `return` here can completely discard both the exception and the return value of the `try/catch` block. Likewise, do not use `catch (SQLException e) { /* ignore */ }` to turn a failed data write into a false success.

## 2. Classifying exceptions by transaction phase

| Phase | Failure example | What to preserve |
| --- | --- | --- |
| Acquire connection | `dataSource.getConnection()` fails | Connection-acquisition exception is the primary error; no connection exists yet to roll back |
| Prepare transaction | `getAutoCommit()` or `setAutoCommit(false)` fails | Setup error is the primary error; do not assume the transaction has started |
| Execute SQL | `prepareStatement()`, `executeUpdate()`, `ResultSet`, or logic fails | SQL/logic exception is the primary error; attempt rollback |
| `commit()` | Connection loss, timeout, or DB reports error | Commit error is the primary error; **commit outcome may be indeterminate** |
| `rollback()` on error path | Connection is no longer usable | Attach rollback error to the primary exception, do not replace it |
| Restore configuration | `setAutoCommit(original)` fails | Attach to primary error if one exists; otherwise, this is the first error to report |
| Close `Statement`, `ResultSet`, `Connection` | `close()` fails | `try-with-resources` automatically attaches as `suppressed` when a primary error exists |

From a system perspective, the first exception is usually the most informative because it occurred before cascading errors. However, "first" does not necessarily indicate the **deepest infrastructure cause**: an error during commit sometimes simply reflects a lost DB connection. Therefore, preserve **both the primary exception and cleanup error traces**, SQL messages, and operation context.

## 3. Java's tools: `addSuppressed()`, `getSuppressed()`, and `try-with-resources`

Every `Throwable` can hold *suppressed* exceptions (retained as secondary information):

```java
SQLException original =
        new SQLException("INSERT failed", "23505");
SQLException rollbackFailure =
        new SQLException("Rollback failed", "08006");

original.addSuppressed(rollbackFailure);

System.out.println(original.getMessage());            // INSERT failed
System.out.println(original.getSuppressed().length);  // 1
original.printStackTrace(); // Prints the Suppressed branch as well.
```

When a method throws `original`, the caller still catches the **exact original `SQLException` object**. `rollbackFailure` is only inside `original.getSuppressed()`. Do not call `original.addSuppressed(original)`, because Java forbids self-suppression.

`try-with-resources` handles this automatically for `AutoCloseable` resources:

```java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.executeUpdate(); // Throws error A.
}                     // ps.close() throws error B.
```

In the case above, A remains the primary exception and B is attached by Java to A. If the `try` body succeeds but `close()` fails, the closing error becomes the primary exception since there was no prior error. With multiple resources, they are closed in **reverse order of declaration**; subsequent closing errors continue to be stored as suppressed if an exception is already propagating.

Points to distinguish:

- **`getCause()`** describes an exception wrapped by another exception, such as `throw new RepositoryException("...", sqlError)`.
- **`getSuppressed()`** describes additional errors that occurred while handling or cleaning up after the primary error.
- **`SQLException.getNextException()`** is a chain of SQL error details provided by the driver/DB; it **does not replace** `getSuppressed()` and should not be ignored when diagnosing JDBC errors.

If an application wraps a `SQLException` in a business exception, it must preserve it as the **cause**; wrapping the error should not strip away the `nextException` chain or suppressed exceptions already on the original SQL object.

## 4. Rules for designing a safe transaction block

A transaction block structure should follow this order:

1. Acquire the connection and ensure it is closed via `try-with-resources`.
2. Record the `autoCommit` state before changing it.
3. Only after disabling `autoCommit` succeeds should the transaction be considered started under the method's management.
4. Run all SQL statements on the **same `Connection`**, then call `commit()` upon completion.
5. If an error occurs, attempt `rollback()`; any rollback error is attached to the initial error and the initial error is rethrown.
6. Restore `autoCommit` only after confirming the transaction ended via a **successful** `commit()` or `rollback()`. If rollback failed, do not arbitrarily call `setAutoCommit(true)` because transitioning from `false` to `true` can confirm an unfinished transaction.
7. Let `try-with-resources` close the connection; verify that the connection pool evicts unsafe connections after connection/rollback errors.

Two state variables must be understood accurately:

- `transactionStarted`: the method called `setAutoCommit(false)` successfully, so it is eligible to attempt rollback when processing fails.
- `transactionEnded`: `commit()` or `rollback()` **returned successfully**, providing sufficient basis to proceed with restoring `autoCommit`.

These track code-flow state, not an absolute assertion about the fate of the data when connectivity is lost. For instance, `commit()` may have been executed by the DB while the application received no response; catching a `SQLException` from `commit()` **does not prove the DB rolled back**.

## 5. Complete example: money transfer preserving the original error

The example uses a PostgreSQL schema:

```sql
CREATE TABLE bank_accounts (
    id BIGINT PRIMARY KEY,
    balance NUMERIC(19, 2) NOT NULL CHECK (balance >= 0)
);
```

The application considers the transaction successful only when the source account has been debited, the destination account has been credited, and `commit()` completes. `PreparedStatement` is used to parameterize SQL, and helpers close statements properly.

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
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        Objects.requireNonNull(amount, "amount");
        if (fromId == toId || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid account or amount");
        }

        try (Connection con = dataSource.getConnection()) {
            boolean previousAutoCommit = con.getAutoCommit();
            boolean transactionStarted = false;
            boolean transactionEnded = false;
            Throwable originalFailure = null;

            try {
                con.setAutoCommit(false);
                transactionStarted = true;

                debit(con, fromId, amount);
                credit(con, toId, amount);

                con.commit();
                transactionEnded = true;
            } catch (SQLException | RuntimeException | Error failure) {
                originalFailure = failure;

                if (transactionStarted) {
                    try {
                        con.rollback();
                        transactionEnded = true;
                    } catch (SQLException | RuntimeException | Error rollbackFailure) {
                        if (rollbackFailure != failure) {
                            failure.addSuppressed(rollbackFailure);
                        }
                    }
                }

                throw failure; // Always rethrow the exact caught error.
            } finally {
                if (transactionStarted && transactionEnded) {
                    try {
                        con.setAutoCommit(previousAutoCommit);
                    } catch (SQLException | RuntimeException | Error resetFailure) {
                        if (originalFailure != null) {
                            if (resetFailure != originalFailure) {
                                originalFailure.addSuppressed(resetFailure);
                            }
                        } else {
                            // Commit succeeded but restoring connection failed.
                            throw resetFailure;
                        }
                    }
                }
            }
        } // If close() fails, try-with-resources preserves the primary error if one exists.
    }

    private static void debit(
            Connection con, long accountId, BigDecimal amount)
            throws SQLException {
        String sql = """
                UPDATE bank_accounts
                SET balance = balance - ?
                WHERE id = ? AND balance >= ?
                """;

        try (PreparedStatement ps = con.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            ps.setBigDecimal(3, amount);
            if (ps.executeUpdate() != 1) {
                throw new SQLException(
                        "Source account does not exist or has insufficient balance");
            }
        }
    }

    private static void credit(
            Connection con, long accountId, BigDecimal amount)
            throws SQLException {
        String sql = """
                UPDATE bank_accounts
                SET balance = balance + ?
                WHERE id = ?
                """;

        try (PreparedStatement ps = con.prepareStatement(sql)) {
            ps.setBigDecimal(1, amount);
            ps.setLong(2, accountId);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Destination account does not exist");
            }
        }
    }
}
```

The example uses text blocks and thus requires Java 15+ (Java 17+ recommended for new projects). If your application uses an older Java version, replace text blocks with standard strings. The sample code assumes `DataSource` supplies a dedicated connection for the operation and connection closing is properly managed by the driver/pool. Only use amounts with scale matching `NUMERIC(19, 2)` after validating per business rules.

### Why is each piece important?

| Mechanism | Role |
| --- | --- |
| `try (Connection con = ...)` | Closes the connection even if SQL, rollback, or state restoration fails; `close()` errors do not mask a propagating error |
| `previousAutoCommit` | Restores initial configuration, avoiding leaking transaction state to the next use of the connection |
| `transactionStarted` | Attempts rollback only when transaction mode was set successfully |
| `transactionEnded` | Avoids calling `setAutoCommit(true)` after rollback fails |
| `originalFailure` | Indicates an error occurred before `finally` so restoration errors can be attached as suppressed |
| `failure.addSuppressed(rollbackFailure)` | Preserves the causing error while adding why rollback did not succeed |
| `throw failure` | Rethrows the primary exception, preserving its stack trace and SQLState |
| `PreparedStatement` + `executeUpdate() == 1` | Binds typed parameters and rejects operations that do not affect exactly one account |

Do not catch `SQLException` and silently turn it into `false` or a default value: the caller needs to know the transaction failed so it can respond, log, and handle it appropriately.

### Important limitations of the example

- **If `rollback()` fails**, the connection may no longer be trustworthy. The example skips restoring `autoCommit`, leaving `close()` to handle it; in production, configure the pool to discard/not reuse failed connections or use the pool's specific invalidation API. Standard JDBC APIs do not guarantee every pool will evict a broken connection on `close()`.
- **If `commit()` throws an error**, the final transaction state may be indeterminate, even if rollback is attempted afterward. Do not automatically retry the transfer based solely on the exception; verify status or use an idempotency key/transaction reference.
- **If `setAutoCommit(previousAutoCommit)` fails after `commit()` succeeds**, the method reports a cleanup error even though the data may already have been committed. Callers must distinguish cleanup errors from SQL errors when deciding on retries.
- **If `setAutoCommit(false)` throws an error**, the code does not consider the transaction started and does not blindly call rollback; close and inspect the connection. Actual connection state after a setup error may depend on the driver.
- **If the driver throws a severe `Error`**, the program still rethrows the original `Error` after cleanup attempts. Under JVM resource exhaustion, not all cleanup operations are guaranteed to complete; the pattern's goal is a sound exception flow, not claiming recovery from every system error.

In real transfer systems, beyond transactions you also need concurrency control (locks, isolation levels, deadlocks), idempotency, transaction logs, and reconciliation. This lesson is scoped to **preserving exceptions when a transaction block fails**.

## 6. How cascading failures unfold

Trace the code above when the second `UPDATE` fails:

```text
1. debit()                 -> succeeds; uncommitted changes
2. credit()                -> SQLException A
3. catch holds A           -> originalFailure = A
4. con.rollback()          -> SQLException B
5. A.addSuppressed(B)      -> A remains the primary error
6. transactionEnded=false  -> skips restoring autoCommit
7. con.close()             -> SQLException C
8. try-with-resources      -> A.getSuppressed() contains B and C
9. Caller receives         -> the exact SQLException A
```

If rollback **succeeds** but restoring `autoCommit` fails, A will carry the restoration failure as suppressed. If closing the connection also fails, the close error is also suppressed. If SQL, commit, and restore all succeed and **only close fails**, the close error is the sole primary exception.

An outcome matrix:

| SQL/commit error | Rollback error | Restore/close error | Exception received by caller |
| --- | --- | --- | --- |
| None | Not applicable | None | No exception |
| Yes: A | None | None | A |
| Yes: A | Yes: B | Yes: C on close | A; B and C are suppressed |
| Yes: A | Rollback succeeded | Yes: C on restore | A; C is suppressed |
| None, commit succeeded | Not applicable | Yes: C on restore | C, as this is the first error |
| None, commit succeeded | Not applicable | Yes: C on close | C, as this is the first error |

The key point: **do not hide the original error**, yet **do not erase subsequent errors**. This reveals both the incident cause and the risk that the transaction might not have been cleanly disposed of.

## 7. Handling `SQLException`: SQLState, vendor codes, and error chains

Beyond `getMessage()`, `SQLException` provides:

- `getSQLState()`: SQL state code (for instance, class `23` commonly relates to integrity constraints; `40` relates to transaction rollback; `08` relates to connections). Specific codes and compliance levels vary by driver/DB.
- `getErrorCode()`: vendor-specific error code defined by the database vendor.
- `getNextException()`: chain of additional exceptions supplied by the driver, such as multiple errors from one batch.
- `getSuppressed()`: secondary errors such as rollback, restore, or close attached by the application/Java.
- `getCause()`: underlying cause when one exception wraps another.

Example of logging with appropriate context:

```java
import java.sql.SQLException;
import java.util.logging.Level;
import java.util.logging.Logger;

public static void logSqlFailure(Logger logger, SQLException e) {
    logger.log(Level.SEVERE,
            "JDBC transaction failed: SQLState=" + e.getSQLState()
            + ", vendorCode=" + e.getErrorCode(), e);

    for (SQLException next = e.getNextException();
         next != null; next = next.getNextException()) {
        logger.log(Level.SEVERE,
                "Additional SQL error: state=" + next.getSQLState()
                + ", vendorCode=" + next.getErrorCode(), next);
    }
}
```

Place this method in an appropriate logging utility class. `Logger.log(..., e)` typically prints the stack trace and suppressed/cause branches; the `getNextException()` loop illustrates why inspecting the JDBC chain as well is important. When integrating with logging frameworks, avoid printing the same object multiple times unnecessarily.

Include enough context to identify the operation being performed (business action name, correlation ID, internal transaction ID, normalized SQL statement), while avoiding logging passwords, connection strings with sensitive details, or parameter values containing personal data.

With `BatchUpdateException`, code also needs to inspect `getUpdateCounts()`/`getLargeUpdateCounts()` and `getNextException()`. The exception from an `executeBatch()` must still be preserved as the primary error, while any rollback error is suppressed just as in single-statement cases.

## 8. Avoiding error loss when wrapping in a repository-layer exception

An application may not want the service layer to depend directly on `SQLException`. When translating to a domain-specific exception, **keep the SQL error as the cause**, not just by copying its message:

```java
public final class DataAccessFailure extends RuntimeException {
    public DataAccessFailure(String message, Throwable cause) {
        super(message, cause);
    }
}

public void runBusinessOperation() {
    try {
        transferService.transfer(101L, 202L, new BigDecimal("50.00"));
    } catch (SQLException sqlFailure) {
        throw new DataAccessFailure(
                "Unable to complete money transfer", sqlFailure);
    }
}
```

These are illustrative snippets to place into appropriate classes, with the corresponding `transferService` field and `BigDecimal`/`SQLException` imports. `sqlFailure` preserves `SQLState`, vendor code, `nextException`, and suppressed exceptions; all remain accessible via `getCause()`.

The following loses critical information and should be avoided:

```java
// Drops cause and secondary errors:
throw new DataAccessFailure(sqlFailure.getMessage(), null);
```

Similarly, do not catch `Exception` at every layer and construct a new exception with only a message; source stack traces, SQLState, and suppressed exceptions will be buried.

## 9. Retries, timeouts, and unknown commit status

Preserving the original exception is necessary for proper analysis, but **not sufficient** to decide whether to rerun a transaction:

1. **Pre-commit failure, rollback succeeded**: the current transaction was rolled back; bounded retries may be considered for appropriate transient errors according to business policy.
2. **Connection error or timeout during `commit()`**: the DB **may already have committed** even though the application received a `SQLException`. Unconditional retries can cause duplicate writes, double transfers, or duplicate orders.
3. **Rollback failed**: both transaction state and connection should be treated as untrustworthy. Preserve both the initial error and the rollback error so the system can alert, evict the unsafe connection, and reconcile.
4. **Error only during restore/close after commit**: the data operation may already have succeeded. Retrying as if the transaction definitely failed is dangerous.

For example, an API creating financial transactions can accept a unique `request_id` stored alongside the record inside the transaction. When a commit response is lost, the client queries status by `request_id` before creating a new request. In supporting DBMSs, a `UNIQUE(request_id)` constraint helps prevent duplicate writes; however, handling the "already exists" outcome must still be clearly defined.

For errors whose SQLState falls in the transaction-rollback class (such as serialization conflicts or deadlocks), retry only when the entire operation can be re-executed safely and commit status has been verified per the DB's contract. Do not apply one blanket retry policy to every `SQLException`.

## 10. Anti-patterns to avoid

| Anti-pattern | Why it causes bugs | Alternative |
| --- | --- | --- |
| `catch (SQLException e) { rollback(); throw e; }` | Rollback throwing an error masks e | Catch rollback failure separately, `e.addSuppressed(...)`, rethrow e |
| Manual `finally { connection.close(); }` | `close()` throwing an error can replace the primary exception | `try-with-resources` for JDBC resources |
| `finally { return false; }` | Drops the propagating exception | Never `return` from `finally` |
| `catch (Exception e) { log(e); }` then return success | Hides failure and may leave transaction incomplete | Log with sufficient context and propagate, or return a typed error result |
| `throw new RuntimeException(e.getMessage())` | Loses cause, SQLState, nextException, suppressed | `throw new RuntimeException(message, e)` |
| `setAutoCommit(true)` regardless of whether rollback errored | May commit pending changes when re-enabling autoCommit | Restore only after successful commit/rollback; handle broken connections separately |
| Using a different connection to roll back | Transaction is bound to the **connection that ran the SQL** | Call rollback on that exact connection |
| Closing the connection between statements needing atomicity | Statements may belong to different transactions | Use a single connection throughout |
| Leaving `autoCommit=true` across multiple SQL statements | Each statement may commit separately; later rollback cannot undo earlier statements | Disable `autoCommit` before executing |
| Retrying every error including uncertain commit results | May write duplicate data | Verify status, use idempotency or reconciliation |

`try-with-resources` solves resource-closing lifecycles, but **does not automatically roll back** as a general JDBC guarantee. You must call `rollback()` when needed, and never rely on `close()` as the sole substitute for transaction handling.

## 11. Testing tricky error chains

Tests need to verify not only successful SQL execution, but also **the identity of the original exception and the suppressed list**. You can use controlled fake/stub `Connection` and `PreparedStatement` objects to trigger multiple consecutive failures, then run integration tests on a real DB/driver for actual transaction behavior.

### Test matrix

| Scenario | Expected outcome |
| --- | --- |
| SQL succeeds, commit succeeds, close succeeds | No exception thrown; data is committed |
| SQL error A, rollback succeeds | Caller receives exact A; data is rolled back |
| SQL error A, rollback error B | Caller receives exact A; `A.getSuppressed()` contains B |
| SQL error A, rollback error B, close error C | Caller receives A; B and C are in suppressed |
| SQL error A, rollback succeeds, restore error B | Caller receives A; B is in suppressed |
| Commit succeeds, restore error B | Caller receives B; must recognize transaction may have committed |
| Commit succeeds, close error C | Caller receives C; must not assume transaction rolled back |
| Commit error A | Caller receives A; commit outcome is uncertain, may have additional rollback error |
| `setAutoCommit(false)` error A | Do not treat transaction as initialized successfully; A is preserved |
| Statement error A, Statement close error B | A is primary, B is suppressed via `try-with-resources` |
| Business code throws `RuntimeException` A | Also attempts rollback, preserves A even if rollback/close fails |

Illustrative assertion showing the meaning of what to verify:

```java
SQLException sqlError = new SQLException("DML failed");
SQLException rollbackError = new SQLException("Rollback failed");
sqlError.addSuppressed(rollbackError);

assert sqlError.getSuppressed().length == 1;
assert sqlError.getSuppressed()[0] == rollbackError;
```

This is a small Java-level illustration; `assert` only runs when `-ea` is enabled. A more important test invokes `transfer(...)` with resources configured to throw at specific points, then uses the test framework's assertions to compare **the exact same Throwable reference** (`assertSame`, if supported by the framework). On a real DB, test constraint errors, deadlocks, timeouts, and connection failures under controlled test conditions.

For multi-statement transactions, verify that data after rollback actually returns to its prior state. If a connection/pool is broken, verify that the connection is not handed out again to another request; this part cannot be concluded with mocks alone.

## 12. Practice exercises

**Exercise 1 — Fix the broken block.** The following snippet can lose the original error. Refactor it to use `try-with-resources`, rollback with `addSuppressed`, and preserve the exception from `executeUpdate()`.

```java
Connection con = dataSource.getConnection();
try {
    con.setAutoCommit(false);
    updateA(con);
    updateB(con);
    con.commit();
} catch (SQLException e) {
    con.rollback();
    throw e;
} finally {
    con.close();
}
```

**Exercise 2 — Error chain.** Suppose `updateB` throws A, `rollback` throws B, and `Connection.close` throws C. Which exception should the caller receive? How do you use `getSuppressed()` to find B and C?

**Exercise 3 — Distinguish cleanup error from data outcome.** `commit()` succeeds, but `setAutoCommit(true)` throws an error. Why can you not conclude the transaction was rolled back and arbitrarily retry the transfer?

**Exercise 4 — Wrap errors.** In the repository layer, translate `SQLException` to `DataAccessFailure` while still allowing access to SQLState, vendor code, `getNextException()`, and suppressed rollback errors. Write a log entry containing the request correlation ID without including sensitive data in the log.

**Hints:** Exercise 1: refer to the structure in Section 5. Exercise 2: A is the primary error, B/C are suppressed. Exercise 3: the commit decision may already have been executed by the DB before the cleanup failure. Exercise 4: set the SQL exception as `cause`, and inspect `((SQLException) error.getCause()).getSuppressed()` when needed.

## 13. Checklist before finalizing a JDBC transaction

- [ ] All SQL statements requiring consistency run on the same `Connection` and `autoCommit` is controlled.
- [ ] When an error occurs in the main path, code attempts rollback and **rethrows the first exception**.
- [ ] Rollback/restore errors are attached via `addSuppressed`, without overwriting the primary error.
- [ ] `Connection`, `PreparedStatement`, and `ResultSet` are managed using `try-with-resources`.
- [ ] No `return` in `finally`, no swallowing errors and reporting success.
- [ ] Do not re-enable autoCommit when rollback fails and the transaction might still be open.
- [ ] Connection pool has a policy for handling untrustworthy connections.
- [ ] Commit/cleanup errors are distinguished from data state; retries are controlled and idempotent when needed.
- [ ] Logs/monitoring preserve SQLState, vendor code, cause, nextException, and relevant suppressed errors.
- [ ] Tests cover SQL failure, rollback failure, restore failure, close failure, and verify rolled-back data on a real DB.

When a JDBC transaction encounters cascading errors, **the original exception tells the story of which operation failed; suppressed exceptions tell the story of how recovery attempts also failed**. Designing the `catch/finally` blocks properly preserves both pieces of information together, enabling more accurate diagnostics and avoiding dangerous retry decisions when commit status is unclear.
