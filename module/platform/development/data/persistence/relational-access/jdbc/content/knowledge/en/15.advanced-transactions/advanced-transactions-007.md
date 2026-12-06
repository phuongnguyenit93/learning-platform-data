# Handling Transaction State After an SQL Statement Fails in JDBC

In the **Advanced Transactions** chapter, the hard part is not just detecting that an SQL statement failed. The more important question is: **what state is the transaction in, which changes remain in effect, and what is the application allowed to do next?**

With **JDBC**, a Java application accesses a relational database via `Connection`, `PreparedStatement`, and `ResultSet`. When managing CRUD operations, transactions, batching, and SQL errors, an `SQLException` does not automatically indicate that all prior changes were undone. Nor can you assume the connection is still ready to execute the next statement.

This lesson establishes a systematic approach: distinguishing a single-statement failure from a transaction-wide failure, checking `autoCommit`, choosing `rollback()` or `rollback(Savepoint)`, handling `commit()` errors, and deciding when to discard a connection or retry.

## 1. Three Levels to Distinguish When SQL Fails

Suppose a transaction has three steps:

```text
Step A: UPDATE inventory ...           -- succeeds
Step B: INSERT reservations ...        -- fails
Step C: UPDATE orders ...              -- not yet executed
```

After the error in step B, there are **three independent questions**:

1. **Statement B's status:** Did B partially execute? When an SQL statement fails, many DBMSs enforce statement-level atomicity, but the scope and side effects depend on statement type, engine, and DBMS. Do not assume every part of the business operation reverted as before.
2. **Transaction status:** Are the changes from A still in an open transaction? Does the transaction still permit executing other statements, has it been marked failed, or has the DBMS already rolled it back completely?
3. **Connection status:** Is `Connection` still alive and safe to reuse? Network failures, timeouts, or severe errors can leave the application uncertain of what the server actually did.

A `catch (SQLException e)` only signals an exception on the JDBC side. **There is no universal JDBC rule that every `SQLException` rolls back the entire transaction, or that SQL can continue running after every exception.**

### Initial Decision Flow

```mermaid
flowchart TD
    A["A JDBC operation fails"] --> B{"Is autoCommit enabled?"}
    B -- "Yes" --> C["Prior completed statements may already be committed"]
    C --> D["Stop flow; evaluate business compensation if needed"]
    B -- "No" --> E{"Is Connection still usable?"}
    E -- "Unknown / No" --> F["Record uncertain state and discard broken connection"]
    E -- "Yes" --> G{"Valid savepoint before failed step and recoverable error?"}
    G -- "Yes" --> H["rollback(savepoint), check result, then continue intentionally"]
    G -- "No" --> I["rollback() entire transaction"]
    I --> J["Open a new transaction if reprocessing is needed"]
    H --> K["Finally commit or roll back remaining transaction"]
```

The diagram represents a **decision workflow**, not a standard API for automatically detecting every DBMS state. Evaluating "Connection still usable" and "recoverable error" must rely on the driver, DBMS, SQLState/error code, and business contract; when unsure, prefer stopping the transaction and rolling back in full.

## 2. `autoCommit` Determines What Can Still Be Rolled Back

`Connection.getAutoCommit()` returns the current mode:

| Before the error occurred | Characteristic | What can be done after the error |
| --- | --- | --- |
| `autoCommit = true` | Each SQL statement is automatically committed on completion per JDBC rules | Cannot use `rollback()` to undo earlier committed statements; business compensation is needed if required |
| `autoCommit = false` | Multiple SQL statements run on **the same `Connection`** inside an application-controlled transaction | Can roll back the uncommitted transaction, or roll back to a savepoint if supported and state remains valid |

Example:

```java
// Two independent UPDATE statements if connection has autoCommit = true.
debit.executeUpdate();   // Succeeds, may already be committed.
credit.executeUpdate();  // Throws SQLException.
```

A `rollback()` called afterward **cannot reverse the already-committed `debit` statement**. Moreover, `commit()` and `rollback()` are not valid usage while the connection remains in auto-commit mode.

If the business requirement is "both steps succeed together or fail together," disable auto-commit **before the first step**, use the same connection, and manage the entire transaction.

> With `SELECT` and operations returning a `ResultSet`, "statement completion" can depend on reading or closing the result. Do not interpret auto-commit rigidly as every statement committing at the exact instant `executeQuery()` is called.

## 3. State After `SQLException` Depends on DBMS and Error Type

Do not apply a single blanket branch like "on any error, undo only the failed statement and keep going." After the same constraint violation or deadlock, different DBMSs can behave differently.

| Situation | Possible behavior | Safe handling approach |
| --- | --- | --- |
| `UNIQUE` or foreign key violation | DBMS may abort only the statement, or mark the whole transaction failed | Default to full rollback; continue only if you know the DBMS and designed a savepoint |
| PostgreSQL: an SQL statement inside a transaction errors | Transaction typically enters **aborted** state; subsequent ordinary SQL may fail with `25P02` | Full `ROLLBACK`, or `ROLLBACK TO SAVEPOINT` created **before** the error |
| MySQL/InnoDB: ordinary duplicate key error | Failed statement may roll back while the transaction remains alive | Do not continue by default; identify error and choose rollback or controlled recovery |
| Deadlock or serialization failure | DBMS may abort the whole transaction or force retry | Roll back/clean up if applicable; retry **entire transaction** in a new transaction when safe |
| Lock timeout | Some DBs roll back only the statement; settings can alter rollback scope | Check DBMS rules and config; do not assume transaction is valid |
| Dropped connection or communication failure | Client may not know whether statement or commit completed on server | Stop using broken connection; verify state before retrying non-idempotent operations |
| `executeUpdate()` returns `0` | **Not an `SQLException`**; SQL may execute validly without matching any rows | Decide rollback based on business logic |

For example, in PostgreSQL without a savepoint:

```sql
BEGIN;
UPDATE inventory SET available = available - 1 WHERE product_id = 10;
INSERT INTO reservations (reservation_id, product_id)
VALUES (99, 10); -- suppose UNIQUE violation

-- Transaction is now marked failed;
-- subsequent SQL will be rejected with SQLSTATE 25P02.
SELECT * FROM inventory; -- cannot be treated as running normally
ROLLBACK;
```

Not every error returns `25P02` on the failing statement itself: the offending statement returns its specific SQLState, such as `23505` for a PostgreSQL unique violation; **subsequent statements** report that the transaction is in an aborted state.

With MySQL/InnoDB, a deadlock error typically causes the engine to roll back the entire transaction, while many other errors may roll back only the statement. Therefore, you cannot apply habits from one DBMS blindly to every driver.

### States the Application Must Track Itself

JDBC **does not provide a universal standard API** like `connection.getTransactionState()` to ask "is the transaction active, aborted, or committed?" across all DBMSs. Applications should track at least:

- `originalAutoCommit`: the mode present when receiving the connection.
- `transactionEnded`: whether the application completed `commit()` or `rollback()` successfully.
- `commitAttempted`: whether commit has been sent; if an error happens right here, the outcome may be unknown.
- `SQLException`/`SQLState` type, plus DBMS info if needed to decide retry or recovery.
- Scope of work that produced external side effects, since those are not undone by JDBC `rollback()`.

These state flags help structure code paths. They **do not prove internal server state** when a connection drops or commit throws an error.

## 4. Default Rule: Roll Back the Entire Transaction When a Mandatory Step Fails

Suppose reservation consists of:

1. Deducting remaining product inventory.
2. Creating a reservation record with a unique `reservation_id`.

If step 2 fails, the system must restore the quantity deducted in step 1. Thus both belong to **one transaction**.

Reference schema (table and key syntax may vary by DBMS):

```sql
CREATE TABLE inventory (
    product_id BIGINT PRIMARY KEY,
    available BIGINT NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    reservation_id BIGINT PRIMARY KEY,
    product_id BIGINT NOT NULL,
    quantity BIGINT NOT NULL CHECK (quantity > 0),
    FOREIGN KEY (product_id) REFERENCES inventory(product_id)
);
```

### Implementation Using `Connection` and `PreparedStatement`

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Objects;

public final class ReservationService {
    private final DataSource dataSource;

    public ReservationService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void reserve(
            long reservationId, long productId, long quantity
    ) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (Connection conn = dataSource.getConnection()) {
            boolean originalAutoCommit = conn.getAutoCommit();
            conn.setAutoCommit(false);

            boolean transactionEnded = false;
            Throwable originalFailure = null;

            try {
                String decreaseSql = """
                    UPDATE inventory
                    SET available = available - ?
                    WHERE product_id = ? AND available >= ?
                    """;

                try (PreparedStatement ps =
                         conn.prepareStatement(decreaseSql)) {
                    ps.setLong(1, quantity);
                    ps.setLong(2, productId);
                    ps.setLong(3, quantity);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                            "Product missing or insufficient inventory"
                        );
                    }
                }

                String insertSql = """
                    INSERT INTO reservations
                        (reservation_id, product_id, quantity)
                    VALUES (?, ?, ?)
                    """;

                try (PreparedStatement ps =
                         conn.prepareStatement(insertSql)) {
                    ps.setLong(1, reservationId);
                    ps.setLong(2, productId);
                    ps.setLong(3, quantity);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                            "Failed to create exactly one reservation record"
                        );
                    }
                }

                conn.commit();
                transactionEnded = true;

            } catch (SQLException | RuntimeException ex) {
                originalFailure = ex;

                try {
                    conn.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }

                throw ex;

            } finally {
                // Only restore mode after confirming transaction has ended.
                // setAutoCommit(true) while transaction is open can COMMIT!
                if (transactionEnded) {
                    try {
                        conn.setAutoCommit(originalAutoCommit);
                    } catch (SQLException restoreFailure) {
                        if (originalFailure != null) {
                            originalFailure.addSuppressed(restoreFailure);
                        } else {
                            throw restoreFailure;
                        }
                    }
                }
            }
        }
    }
}
```

The example above describes a plain JDBC transaction, without a transaction management framework, assuming the tables use a transaction-supporting engine.

**Path explanation when `INSERT` fails:**

1. `UPDATE inventory` succeeds but is **uncommitted**.
2. `INSERT reservations` fails, e.g., duplicate `reservation_id`, and throws `SQLException`.
3. `catch` attempts `conn.rollback()` to discard all uncommitted work, **including the reduction of `available`**.
4. If rollback succeeds, the transaction ends; the method rethrows the original error for the upper layer to handle.
5. If rollback fails, the rollback error is attached via `addSuppressed(...)`. Do not call `setAutoCommit(true)` in an uncertain state because changing that mode can cause an unintended commit.
6. `try-with-resources` closes/returns the connection; it does not replace an explicit `rollback()` call.

If the `UPDATE` statement returns `0`, the method also throws an exception and rolls back, even though SQL raised no technical error. That is a **business condition failure**, not synonymous with the server rejecting the SQL statement.

**Important limitation:** If an error occurs **right during `commit()`**, the application receiving an `SQLException` does not prove the DBMS did not commit. Certain network errors create an **unknown** state: the server may have committed while the response failed to reach Java. Even though the code attempts rollback, the caller must account for this scenario per section 7 and not blindly retry.

### Why Keep the Same `Connection`?

```java
// Wrong transaction split: each DAO acquires a new connection from the pool.
inventoryDao.decrease(dataSource, productId, quantity);
reservationDao.insert(dataSource, reservationId, productId, quantity);
```

If two DAOs acquire and commit on two different connections, they cannot be rolled back together from a third connection. When you want the same transaction, pass **the exact connection managed by the service layer** to the DAOs:

```java
inventoryDao.decrease(conn, productId, quantity);
reservationDao.insert(conn, reservationId, productId, quantity);
```

A DAO receiving a connection from the service must not `commit()`, `rollback()`, `close()`, or alter `autoCommit`; the transaction-owning layer is responsible for those operations.

## 5. When Can You Continue Using a `Savepoint`?

A **Savepoint** lets you mark a point in a transaction, then discard changes **after** that point while preserving changes **before** it:

```text
Transaction starts
  ├─ A: UPDATE order        (mandatory)
  ├─ SAVEPOINT S
  ├─ B: INSERT optional tag (may fail on duplicate)
  │     └─ If expected error: ROLLBACK TO S
  ├─ C: UPDATE audit count  (continue)
  └─ COMMIT
```

To use a savepoint validly:

- Connection must be in `autoCommit = false` mode.
- DBMS/driver must support savepoints (`DatabaseMetaData.supportsSavepoints()` helps verify).
- Create the savepoint **before** the SQL statement that might fail.
- Only permit continuing for **known error types** where business policy genuinely allows skipping the optional operation.
- If the entire transaction was already rolled back by the DBMS (e.g., certain deadlocks), rolling back to an old savepoint may no longer be valid.
- If rolling back to the savepoint fails, **do not continue executing SQL**; switch to the full-rollback path or handle the broken connection.

### Code Sample for Rolling Back to a Savepoint

The following snippet illustrates adding an **optional** tag within an active transaction. Catching duplicates uses **PostgreSQL** SQLState `23505` as an example; this is **not a universal way to detect duplicate keys across all DBMSs**. In practice, you should also verify the exact constraint name or business condition, avoiding accidentally ignoring an unexpected unique error.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Savepoint;

public final class OptionalTagStep {
    // This method only performs the optional step; the caller must manage
    // commit/rollback of the outer transaction.
    public static void insertIfAbsent(
            Connection conn, long orderId, String tag
    ) throws SQLException {
        if (conn.getAutoCommit()) {
            throw new SQLException("autoCommit must be disabled before using savepoints");
        }

        Savepoint beforeOptionalInsert = conn.setSavepoint();

        try (PreparedStatement ps = conn.prepareStatement("""
                INSERT INTO order_tags (order_id, tag) VALUES (?, ?)
                """)) {
            ps.setLong(1, orderId);
            ps.setString(2, tag);
            ps.executeUpdate();

        } catch (SQLException failure) {
            // PostgreSQL: 23505 = unique_violation.
            // Illustrative only when known that the sole constraint involved
            // is (order_id, tag), and duplicate tags may be skipped.
            if (!"23505".equals(failure.getSQLState())) {
                throw failure;
            }

            // PostgreSQL can recover an aborted transaction
            // via ROLLBACK TO SAVEPOINT created before the error.
            conn.rollback(beforeOptionalInsert);
            // Afterward, the caller can proceed with other steps.
        }
    }
}
```

Because the savepoint belongs to the current transaction, calling code must still `commit()` or `rollback()` the overall transaction. You may call `releaseSavepoint()` when the marker is no longer needed if supported by the driver/DBMS; releasing **does not commit the transaction**.

In PostgreSQL, this approach recovers from an SQL error that puts the transaction in an aborted state, provided a valid savepoint was established beforehand. For other DBMSs, verify both savepoint support and rollback scope for the specific error types.

### When You Should Not Use a Savepoint to Force Continuing

If the failed operation is **mandatory** for consistency (for example, failing to deduct inventory when creating an order), rolling back to a savepoint and committing the rest will corrupt data. Perform a full rollback.

If the error is a **deadlock, serialization failure, connection loss, or transaction-state error**, you typically need to terminate the current transaction and consider retrying at a broader level. Savepoints do not guarantee recovery from every situation.

## 6. Reading `SQLException` to Classify, Not Guess Transaction State

JDBC provides important diagnostic details:

```java
try {
    statement.executeUpdate();
} catch (SQLException e) {
    String sqlState = e.getSQLState();
    int vendorCode = e.getErrorCode();

    System.err.println(
        "SQL failed: state=" + sqlState
        + ", vendorCode=" + vendorCode
    );

    for (SQLException next = e.getNextException();
         next != null;
         next = next.getNextException()) {
        System.err.println(
            "Additional SQL error: " + next.getSQLState()
        );
    }

    throw e; // Let the transaction owner decide rollback/retry.
}
```

**Remember:**

- `getSQLState()` provides the SQL state code returned by the driver. When a driver uses standard SQLState, prefix `08` usually relates to connection exceptions, `23` to constraint violations, and `40` to transaction rollbacks. **Not all drivers provide the same level of detail or exact mapping.**
- `getErrorCode()` is the vendor code, useful when consulting DBMS documentation.
- `getNextException()` reads the chain of linked exceptions, especially when a batch has multiple errors.
- Subclasses such as `SQLIntegrityConstraintViolationException`, `SQLTransactionRollbackException`, `SQLTransientException`, and `SQLRecoverableException` hint at how to handle errors, but **do not replace verifying DBMS/driver behavior**.
- `SQLWarning` is a warning, not automatically equivalent to a failed SQL statement.
- Exceptions can also happen while iterating `ResultSet.next()` or closing/manipulating JDBC resources, not only at `executeUpdate()`.

Do not put SQL containing personal data, passwords, or sensitive values into logs. Log error codes, operation names, correlation IDs, and access-controlled information.

## 7. The Hardest Case: `commit()` Throws `SQLException`

Consider this sequence of events:

```text
Java Application           Network                 Database
      |                      |                       |
      |------ COMMIT ------->|------ COMMIT -------->|
      |                      |                Durable commit succeeds
      |                      X  response lost        |
      |<--- SQLException ----|                       |
```

On the Java side, `commit()` throws an error. Yet **you cannot deduce that the transaction definitely did not commit**: the server may have durably persisted it while the success acknowledgment was lost over the network.

The application must distinguish:

1. **SQL error before attempting commit:** If rollback succeeds on a usable connection, uncommitted changes can be discarded according to the DBMS's transactional capabilities.
2. **Error when calling commit:** The result can be an **unknown outcome**. A subsequent rollback call does not prove the server did not commit earlier.
3. **Rollback error or lost connection:** The connection is no longer a reliable basis for continuing; you need a connection-eviction policy and business state verification.

How to handle operations that must not create duplicate records:

- Assign a unique **idempotency key** or `transaction_id` to the request before writing.
- Establish a corresponding `UNIQUE` constraint in the database.
- After a commit error, check status using a **fresh, healthy connection** and that business key.
- If the transaction already exists, return the corresponding result; if not, re-execute under safe rules when concurrent processing risks still exist.
- Only retry automatically when your design ensures repetition causes no wrong side effects.

For sending emails, calling payment gateways, or writing to another DB, a local JDBC transaction cannot roll back external side effects. You may need a transactional outbox or separate coordination/reconciliation workflows.

## 8. Retrying After Failure: Retry the Statement or the Whole Transaction?

Transient errors like deadlocks, serialization failures, or some timeouts may be suitable for retrying. However, immediately retrying **only the last SQL statement** inside the old transaction is rarely safe:

- The transaction may already have been marked aborted or destroyed by the DBMS.
- Previously read data may be stale; calculations depending on old data must be recomputed.
- Unrollbackable external side effects may already have occurred.
- If commit just returned a network error, the previous attempt may **have already succeeded**.

For retryable errors where the prior transaction's outcome is confirmed **uncommitted**, the sound pattern is usually to **retry the entire business unit from a new transaction**:

```mermaid
flowchart TD
    S["Create new transaction"] --> R["Read required data and run all steps"]
    R --> C{"Commit succeeded?"}
    C -- "Yes" --> OK["Success"]
    C -- "No" --> T{"Retryable error and outcome clear?"}
    T -- "No" --> STOP["Stop / reconcile / report error"]
    T -- "Yes" --> N{"Retries remaining?"}
    N -- "No" --> STOP
    N -- "Yes" --> W["Bounded backoff"]
    W --> S
```

Set a maximum attempt limit, reasonable backoff, track elapsed time, and distinguish errors **requiring the user to fix input** (like data constraint violations) from transient errors. Never retry infinitely and never blindly retry after an ambiguous commit state.

## 9. When an SQL Statement Fails Inside a Batch

A JDBC batch can throw `BatchUpdateException`. Depending on the driver and DBMS, a batch may stop at the failing command or continue executing subsequent commands. `getUpdateCounts()` provides info on processed commands, which may include `Statement.SUCCESS_NO_INFO` or `Statement.EXECUTE_FAILED`.

```java
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

public void saveBatch(Connection conn, long[] ids)
        throws SQLException {
    if (conn.getAutoCommit()) {
        throw new SQLException("Atomic batch requires a manual transaction");
    }

    try (PreparedStatement ps = conn.prepareStatement(
            "DELETE FROM stale_rows WHERE id = ?")) {
        for (long id : ids) {
            ps.setLong(1, id);
            ps.addBatch();
        }
        ps.executeBatch();

    } catch (BatchUpdateException e) {
        // Can inspect e.getUpdateCounts() for diagnostics.
        // Do not commit just because some operations in the batch succeeded.
        throw e; // Caller is responsible for rolling back the entire transaction.
    }
}
```

If the requirement is **either the entire batch succeeds or nothing changes**, the connection-owning layer must run with `autoCommit = false`, roll back on error, and commit only when the whole batch and related business steps succeed.

**`executeBatch()` by itself is not a promise of atomicity for the entire batch.** Checking `updateCounts` is for diagnostics; it does not replace `rollback()` or the commit decision.

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `catch(SQLException)` then run next SQL right away | May hit aborted state, or commit partial data | Stop and decide to roll back or recover from a valid savepoint |
| Assuming unique errors are always harmless | Can hide data errors, or continue in a failed transaction | Ignore only precisely identified errors permitted by business rules |
| Setting `setAutoCommit(true)` in `finally` before rollback | Risks committing unintended partial changes | End the transaction cleanly first, then restore mode |
| Ignoring `rollback()` errors | Masks uncertain database state | Record rollback error, stop reusing connections with unknown state |
| Treating `close()` as rollback | Behavior when closing a connection with an active transaction depends on environment | Explicitly roll back before returning connection to pool |
| Retrying individual SQL right after deadlock | Reuses a destroyed transaction or stale data | Retry the entire business unit in a new transaction, with limits |
| Assuming every `BatchUpdateException` means zero rows ran | Risks committing partial data | Manage batch inside a transaction, roll back on error |
| Assuming a `commit()` error definitely means failure | May create duplicate transactions on retry | Track idempotency keys and reconcile outcome |
| Not checking `executeUpdate()` | Business failure silently ignored even without JDBC exception | Check affected row count against business conditions |

One more detail: some DBMSs have **implicit commit** rules for DDL (`CREATE`, `ALTER`, `DROP`), or special handling for non-transactional storage engines. Never assume every SQL command can be canceled via `rollback()` without verifying your environment.

## 11. Self-Check with Scenarios

**Scenario A.** Step 1 deducts inventory successfully; step 2 inserts a reservation violating `UNIQUE`. Both belong to the same manual transaction, and business rules require all to succeed together. What should you do?

**Answer:** Call `rollback()` on the entire transaction (if the connection is still usable), report the error, and do not commit step 1. Do not attempt another insert on an unhandled failed transaction.

**Scenario B.** In PostgreSQL, a unique violation aborts the transaction. The next `SELECT` reports `25P02`. Should you retry that `SELECT` repeatedly?

**Answer:** No. First you must `ROLLBACK` the entire transaction, or `ROLLBACK TO SAVEPOINT` created before the error if supported by the workflow; only then run valid SQL.

**Scenario C.** Creating a tag is optional and may be skipped on duplicate. To still commit the mandatory steps, what must you prepare **before** the tag-creation statement?

**Answer:** Set a savepoint in the current transaction, precisely identify the allowed duplicate error, then roll back to the savepoint when that error occurs. If recovery at the savepoint fails, stop the transaction and roll back in full.

**Scenario D.** The driver throws a connection error during `commit()`. Can you be sure data was not committed and immediately resend the request?

**Answer:** No. The outcome may be unknown. Reconcile using a business/idempotency key on a reliable new connection; only retry when guaranteed not to duplicate the operation.

**Scenario E.** `executeUpdate()` returns `0` for a balance deduction conditioned on `balance >= amount`. Is this a technical SQL error?

**Answer:** Not necessarily. The SQL can be valid yet match no rows. That can be a business failure requiring rollback of the whole transfer transaction.

**Scenario F.** After a successful rollback, does `autoCommit` automatically revert to `true`?

**Answer:** No. `rollback()` ends the current transaction but does not automatically change the auto-commit mode. The connection-owning layer must restore state after the transaction has ended; with connection pools, ensure reused connections do not carry stale state.

## Key Takeaways

- **A failed SQL statement does not mean the whole transaction rolled back**, nor does it guarantee the transaction can keep running.
- **Safe default for mandatory steps:** stop the business flow, `rollback()` the entire transaction on a usable connection, and report the error.
- **Only use `rollback(Savepoint)` to continue** when a savepoint was created before the error, the DBMS/driver supports it, and the error falls under an allowed business case.
- **Read `SQLState`, error codes, and `getNextException()`** for diagnostics; do not treat them as a global transaction-state API.
- **Do not restore `autoCommit` before ending the transaction**, especially when rollback fails.
- **Errors at `commit()` can produce an unknown outcome**; idempotency and reconciliation matter more than immediate retries.
- **Retry the entire transaction in a fresh connection/transaction** for eligible transient errors, with bounds and duplicate-write protection.
