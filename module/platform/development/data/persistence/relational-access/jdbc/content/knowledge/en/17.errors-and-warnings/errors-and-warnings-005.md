# Distinguishing Transient, Non-Transient, and Recoverable Connection Errors

When a Java application calls a database via **JDBC**, a `PreparedStatement.executeUpdate()` call can fail for very different reasons: brief connection loss, deadlock, invalid SQL syntax, unique key violation, wrong password, or a connection that is no longer usable. If the application handles every `SQLException` with the same `retry` statement, the result can be infinite loops, database overload, or worse, **writing data twice** when the `commit()` outcome is unclear.

This lesson belongs to the **Errors and Warnings** chapter of the **JDBC** module. The focus is on properly reading the `java.sql` exception hierarchy, analyzing `SQLState` and driver error codes, deciding when retries are possible, when requests or configurations must be fixed, and when an old connection must be discarded for recovery. These decisions apply across acquiring a `Connection` from a `DataSource`, running parameterized SQL with `PreparedStatement`, reading `ResultSet`, performing CRUD, batching, and managing transactions.

## 1. Three Questions Before Reacting to an `SQLException`

When a JDBC operation fails, separate three questions:

1. **Can the cause disappear on retry?** A deadlock or brief network blip might disappear; invalid SQL syntax or data violating `UNIQUE` normally will not.
2. **Is the current connection still trustworthy?** A constraint error usually does not break the connection, whereas a connection error may force closing or evicting the connection from the pool.
3. **Is retrying the operation business-safe?** A read-only `SELECT` can be re-executed more easily than a payment command. A timed-out `commit()` may already have succeeded at the DB, even though the application received an exception.

These three questions are partially independent. **"Transient" does not mean "automatic retry is always safe,"** and **"non-transient" does not mean "keep reusing the old connection."**

| Situation | Might Disappear on Retry? | Connection Needs Replacement? | Typical Action |
| --- | --- | --- | --- |
| Deadlock or serialization conflict | Possibly | Usually not necessarily | Roll back old transaction; retry **entire transaction** if business-safe |
| Transient connection drop when opening connection | Possibly | Use a new connection | Bounded retry, backoff, and inspect pool/DB |
| SQL invalid column name, syntax error | No if SQL stays unchanged | Usually not | Fix code/schema |
| Unique key violation | No if data stays unchanged | Usually not | Handle duplicate per business rules, do not retry blindly |
| Connection lost mid-`commit()` | Cannot be inferred from error | Connection may be broken | Verify commit outcome before re-executing |
| Driver requires connection recovery | Possibly after recovery step | Yes, at minimum dispose of old connection | Close/evict connection, acquire new connection, re-establish state, then evaluate retry |

## 2. JDBC Exception Hierarchy

`SQLException` is the base class for many JDBC errors. Since JDBC 4, subclasses help express the expected nature of the error. Java organizes notable branches as follows:

```text
java.sql.SQLException
├── SQLTransientException
│   ├── SQLTransientConnectionException
│   ├── SQLTransactionRollbackException
│   └── SQLTimeoutException
├── SQLNonTransientException
│   ├── SQLNonTransientConnectionException
│   ├── SQLIntegrityConstraintViolationException
│   ├── SQLSyntaxErrorException
│   ├── SQLInvalidAuthorizationSpecException
│   ├── SQLDataException
│   └── SQLFeatureNotSupportedException
├── SQLRecoverableException
└── SQLWarning
```

The diagram lists only representative classes. `SQLRecoverableException` is a **separate direct branch** from `SQLTransientException` and `SQLNonTransientException`; do not check for it by only asking `instanceof SQLTransientException`. `SQLWarning` also inherits from `SQLException` but usually indicates a **warning** attached to a JDBC object, not an operation that definitely failed.

Drivers may throw a generic `SQLException` instead of a specialized subclass, or choose an exception type that does not completely align with the meaning of an `SQLState` code. Therefore, you need to understand **exception type, SQLState, vendor code, the stage at which the error occurred, and documented DB/driver behavior** together.

### 2.1. `SQLTransientException`: Transient Errors

Per API semantics, this error may disappear if the operation is retried **without the application needing to fix the cause**. Common subclasses:

- `SQLTransientConnectionException`: temporary connection issue, such as being unable to grant a connection at a moment; a subsequent attempt may succeed.
- `SQLTransactionRollbackException`: DB requires aborting the transaction, e.g., due to deadlock or concurrency conflict; re-running a **new transaction** may succeed.
- `SQLTimeoutException`: operation did not complete within the applied time limit; a subsequent attempt may succeed, **but there is no guarantee the previous operation had no effect**.

Do not infer that simply being `instanceof SQLTransientException` allows immediately re-running an `INSERT` on the same connection. You may need to roll back, start a new transaction, replace the connection, wait with backoff, or verify results first.

### 2.2. `SQLNonTransientException`: Errors That Do Not Resolve on Identical Retry

Errors in this group are defined as normally **failing again if the same operation is retried without fixing the cause**. Examples:

- `SQLIntegrityConstraintViolationException`: violations of `UNIQUE`, `FOREIGN KEY`, `CHECK`, `NOT NULL`, etc.
- `SQLSyntaxErrorException`: invalid SQL syntax, invalid table/column name.
- `SQLInvalidAuthorizationSpecException`: invalid authentication credentials or access permissions.
- `SQLDataException`: invalid data value, conversion error, or out-of-range value.
- `SQLFeatureNotSupportedException`: driver or DB does not support the feature.
- `SQLNonTransientConnectionException`: connection error where simply retrying the same way is not expected to suffice, such as configuration or service state requiring a fix.

**Easy-to-confuse case:** an `SQLNonTransientConnectionException` can still indicate that **the current connection is unusable**. It belongs to the non-transient group regarding *retryability*, yet regarding *connection lifecycle* you still must close/evict the broken connection per pool policy.

### 2.3. `SQLRecoverableException`: Recovery Steps Required

`SQLRecoverableException` expresses a situation where the operation **may** succeed after the application performs recovery steps. Per API semantics, at minimum this means **closing the current connection, obtaining a new connection**, and restoring necessary state before retrying.

This is not a promise that merely calling `dataSource.getConnection()` fixes everything. For example, the application may also have to:

- Start a new transaction and configure isolation/read-only/schema/session settings required by business logic.
- Verify the outcome if the old connection dropped while sending `COMMIT`.
- Recreate `PreparedStatement`, `ResultSet`, and JDBC resources bound to the new connection.
- Restore business state from the DB rather than relying on assumptions that may not have committed on the old connection.

A `ResultSet` or `PreparedStatement` from a broken connection **cannot be carried over to a new connection**. These objects must be recreated.

### 2.4. Generic Exceptions and Unclassified Branch

An `SQLException` outside the three branches above is a valid scenario; many drivers throw generic errors for specific incidents. A safe policy is **not to auto-retry yet**, inspect `SQLState`, `getErrorCode()`, `getNextException()`, and driver documentation. Once official DB details are confirmed, the application can add tested handling rules.

## 3. What Do SQLState and Vendor Error Codes Add?

An `SQLException` has three primary sources of information:

```java
catch (SQLException e) {
    String sqlState = e.getSQLState(); // May be null.
    int vendorCode = e.getErrorCode(); // 0 if no specific code.
    String message = e.getMessage();
}
```

`SQLState` is usually a **5-character string**. The first two characters indicate the error *class* in SQLState conventions; the remaining three provide a more specific code. Many DBMSs extend with proprietary codes. `vendorCode` also carries meaning specific to the DB/driver in use, not a universal standard code across all databases.

| Illustrative SQLState Class/Code | Common Meaning | Reaction to Consider |
| --- | --- | --- |
| `08xxx` | Connection error | Treat connection as untrustworthy; close/evict from pool, do not default-retry DML |
| `23xxx` | Data integrity violation | Handle constraint and input data |
| `28xxx` | Authentication/authorization issue | Check account, permissions, or configuration |
| `40xxx` | Transaction rolled back / conflict | Roll back per DB contract, consider retrying **the entire transaction** |
| `42xxx` | SQL syntax / access rule violation | Fix SQL, schema, or permissions per specific code |
| `40001` | Serialization failure in many DBs | May retry a new transaction with bounds |
| `23505` (PostgreSQL) | Unique key violation | Resolve duplicate data or idempotency |
| `40P01` (PostgreSQL) | Deadlock detected | Usually roll back and then retry an appropriate transaction |
| `08006` (PostgreSQL) | Connection failure | Discard old connection; verify state if just wrote/committed |
| `57014` (PostgreSQL) | Query canceled, possibly due to timeout/cancel | Determine who canceled, whether any impact occurred, and whether to retry |

Examples naming PostgreSQL **are not universal guarantees**. For instance, deadlock or timeout errors in another system may have different vendor codes and SQLStates. Also do not treat the entire class `40` as safe to retry: the decision still depends on the operation, side effects, and transaction state.

**A class `08` SQLState indicates risk to the connection; it does not answer whether a prior `commit()` succeeded.** If receiving `08006` after sending a write statement or `COMMIT`, inspect DB state and business keys before writing again.

## 4. Two-Axis Classification Model: Retry and Connection Health

To avoid mixing concepts, classify errors along two axes:

1. **Retry nature:** `TRANSIENT`, `NON_TRANSIENT`, `RECOVERABLE`, `UNKNOWN`.
2. **Connection suspect:** whether the connection shows signs of being unsafe to continue using.

Java 17+ example:

```java
import java.sql.SQLException;
import java.sql.SQLNonTransientConnectionException;
import java.sql.SQLNonTransientException;
import java.sql.SQLRecoverableException;
import java.sql.SQLTransientConnectionException;
import java.sql.SQLTransientException;

public final class JdbcFailureClassifier {
    private JdbcFailureClassifier() {}

    public enum RetryNature {
        TRANSIENT, NON_TRANSIENT, RECOVERABLE, UNKNOWN
    }

    public record Assessment(
            RetryNature nature,
            boolean connectionSuspect,
            String sqlState) {}

    public static Assessment assess(SQLException error) {
        String state = error.getSQLState();
        boolean stateSignalsConnection =
                state != null && state.startsWith("08");

        if (error instanceof SQLRecoverableException) {
            return new Assessment(RetryNature.RECOVERABLE, true, state);
        }
        if (error instanceof SQLTransientConnectionException) {
            return new Assessment(RetryNature.TRANSIENT, true, state);
        }
        if (error instanceof SQLNonTransientConnectionException) {
            return new Assessment(RetryNature.NON_TRANSIENT, true, state);
        }
        if (error instanceof SQLTransientException) {
            return new Assessment(
                    RetryNature.TRANSIENT, stateSignalsConnection, state);
        }
        if (error instanceof SQLNonTransientException) {
            return new Assessment(
                    RetryNature.NON_TRANSIENT, stateSignalsConnection, state);
        }
        // The driver may throw only a generic SQLException.
        return new Assessment(
                RetryNature.UNKNOWN, stateSignalsConnection, state);
    }
}
```

This is a **conservative** classifier, not a complete retry decision engine. It does not automatically turn `SQLState=40001` on a generic `SQLException` into "allowed to retry": SQLState/vendor-based retry policies must be added based on DB documentation and real tests.

Example usage:

```java
JdbcFailureClassifier.Assessment result =
        JdbcFailureClassifier.assess(sqlException);

if (result.connectionSuspect()) {
    // Stop using Statements/ResultSets from the failing connection.
    // Close the connection (or request pool eviction when needed).
}

// result.nature() is only an input fact for the handling policy.
// Final action still depends on transaction and business safety.
```

| Classification Result | Meaning | Initial Policy |
| --- | --- | --- |
| `TRANSIENT + false` | Retryable, connection not marked broken by current evidence | Check transaction; roll back/start new transaction as needed; bounded retry |
| `TRANSIENT + true` | Error may be temporary and connection-related | Do not reuse broken connection; acquire new connection, verify safety before retry |
| `NON_TRANSIENT + false` | Not expected to resolve by repeating identically | Fix SQL, permissions, or data; return appropriate error |
| `NON_TRANSIENT + true` | Must address both root cause and connection | Close/evict connection; do not retry blindly |
| `RECOVERABLE + true` | Hopeful after performing recovery steps | New connection and restore state; **only then** consider retry |
| `UNKNOWN` | Insufficient evidence | Collect codes and context, avoid automatic retry |

Check `state.startsWith("08")` only when `state != null`; some drivers do not supply SQLState. Do not compare `getMessage()` alone for classification because messages can change across versions, locales, or error wrapping.

## 5. Proper Retry Rules: Whole Unit of Work and Business Safety

A transient error is only a **necessary condition**, not a sufficient condition for retry:

- **Retry scope:** if a transaction is rolled back by the DB due to deadlock/serialization conflict, you must retry **the entire transaction** against fresh state; do not merely replay the failed `UPDATE` after the old transaction aborted.
- **Bounds:** set a maximum attempt count and time budget; use exponential backoff with jitter so multiple clients do not retry simultaneously.
- **Idempotency:** write requests need a stable identifying key, anti-duplication constraint, or result-checking mechanism; retries must not create unintended duplicate business effects.
- **External side effects:** if the transaction also sends emails, calls payment gateways, or publishes messages, those steps must have outbox/idempotency/compensation before permitting retries.
- **Commit outcome:** an `SQLException` from `commit()` due to timeout/connection loss may occur **after the DB already committed**. Do not automatically re-run transactions with side effects.
- **Connection management:** in pooled environments, close broken connections via standard APIs; for severe errors, pool policies must evict physical connections rather than assuming `close()` always destroys the physical socket.

### Retrying an Entire Transaction vs. Retrying One Statement

```text
BEGIN
  UPDATE inventory
  INSERT invoice
  COMMIT
```

If the transaction fails due to a serialization conflict, you cannot keep the inventory update and retry only `INSERT`. The unit to retry is **the entire inventory update + invoice creation logic**, re-reading necessary data and finishing with a new commit.

On PostgreSQL, after an SQL error puts a transaction into an aborted state, subsequent SQL statements are usually rejected until `ROLLBACK` (excluding properly used savepoints). Thus repeating a statement on a connection still inside a failed transaction will not fix the problem. Other DBMSs have different transaction-abort policies; know the rules of the DB you use.

## 6. JDBC Example: Bounded Retry for a Read-Only Query

The following example uses `DataSource`, `PreparedStatement`, `ResultSet`, and `Optional` to look up a customer's name. This is a simple `SELECT` query **with no side effects**. Each attempt opens a new connection and closes resources via `try-with-resources`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLTransientException;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerReader {
    private static final int MAX_ATTEMPTS = 3;
    private final DataSource dataSource;

    public CustomerReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findName(long customerId) throws SQLException {
        String sql = "SELECT full_name FROM customers WHERE id = ?";
        SQLException previousFailure = null;

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            try (Connection con = dataSource.getConnection();
                 PreparedStatement ps = con.prepareStatement(sql)) {
                ps.setLong(1, customerId);

                try (ResultSet rs = ps.executeQuery()) {
                    if (!rs.next()) {
                        return Optional.empty();
                    }
                    // Schema contract: full_name must be NOT NULL.
                    String name = rs.getString("full_name");
                    if (name == null) {
                        throw new SQLException("full_name unexpectedly NULL");
                    }
                    return Optional.of(name);
                }
            } catch (SQLException error) {
                // Preserve prior attempts when throwing the final error.
                if (previousFailure != null && previousFailure != error) {
                    error.addSuppressed(previousFailure);
                }

                boolean retryable =
                        error instanceof SQLTransientException;
                if (!retryable || attempt == MAX_ATTEMPTS) {
                    throw error;
                }
                previousFailure = error;
                // Short illustration: production needs backoff + jitter
                // and a total time limit before the next attempt.
            }
        }
        throw new AssertionError("Should not reach this line");
    }
}
```

**Intentional limitations of this example:**

- Policy retries only when the driver throws `SQLTransientException`; `SQLRecoverableException` and generic `SQLException` require separate policies after recovery/verification. Do not treat this snippet as a full retry engine.
- The example assumes `customers.full_name` has a `NOT NULL` constraint. If a row violates that contract, the code throws an error rather than confusing `Optional.empty()` (row not found) with a `NULL` name.
- Each iteration creates a new connection and statement, suitable for an independent read query. For multi-step write transactions, you must open/roll back/commit **the entire transaction per attempt**, not apply this structure directly.
- `getConnection()` can throw while creating statements, and `close()` can throw too. `try-with-resources` keeps the primary error and attaches resource-closing errors via `getSuppressed()`.
- The example omits backoff to focus on error classification. Production applications need jittered backoff and must stop when exceeding the request deadline. Do not sleep indefinitely on web-handling threads.
- Before retrying, ensure the query is genuinely read-only by contract. A `SELECT` invoking a stored function that mutates data or calls an external service is **no longer** a pure read operation.

To retry `SQLRecoverableException`, perform driver/DB recovery steps (at least replacing the connection) and assess whether prior results are deterministic. Do not simply change the condition to `error instanceof SQLRecoverableException` and retry every write statement.

## 7. When the Connection Needs Recovery

Actions on a connection depend on exception type, SQLState, and the operation just executed:

1. **Stop using** the current `PreparedStatement`/`ResultSet` and transaction if the connection is suspected broken.
2. **Close or evict the connection** through the appropriate pool API. With a pooled `Connection`, regular `close()` may return the logical connection to the pool; evicting the physical connection must follow the pool's mechanism and broken-connection detection.
3. **Acquire a new connection** from `DataSource`, checking transaction/connection settings needed by business logic: isolation, `autoCommit`, `readOnly`, schema, session parameters.
4. **Verify data state** if the error happened after a write operation or during `commit()`. Do not assert "rollback succeeded" just because the socket dropped.
5. **Re-run the entire unit of work** if retry policy permits and prior effects are controlled.

A decision flowchart:

```mermaid
flowchart TD
    A[SQLException] --> B{Connection-related error?}
    B -->|Yes| C[Stop using connection and evict/close]
    B -->|No| D[Assess retry nature and SQLState]
    C --> E{Write or COMMIT with unclear outcome?}
    E -->|Yes| F[Verify data by request ID]
    E -->|No| D
    F --> D
    D --> G{Fix cause required?}
    G -->|Yes| H[Return error or fix SQL / permissions / data]
    G -->|No| I{Is retry safe?}
    I -->|Yes| J[Bounded retry with backoff]
    I -->|No| K[Return state needing reconciliation]
```

**`Connection.isValid(timeout)` does not replace a recovery strategy**: the check only reflects health at the moment of probing, does not prove whether a previous transaction committed or rolled back, and cannot prevent the connection from dropping right after the check.

With connection pools, monitor evicted connection counts, connection acquisition errors, and wait times. If failures persist due to a wrong password or wrong endpoint, increasing retry counts will worsen system health.

## 8. Especially Dangerous: Timeout or Connection Loss During `commit()`

Consider a transaction creating an order:

```text
Java API            Database
  |  BEGIN             |
  |  INSERT order      |
  |  COMMIT ---------->|
  |                    | Commit succeeds
  |       X network    |
  |         drops      |
  |<-- SQLException ---|
```

The application sees an error, yet the DB **may already have saved the order**. If it generates a new ID and re-runs, the system may end up with two orders. Even if `rollback()` afterward returns another exception, it does not prove the earlier commit did not occur.

Application-level solution:

- Create and store a stable **request/idempotency key** before sending the transaction.
- Use a `UNIQUE(request_id)` constraint or meaningful business primary key to prevent duplicates.
- If commit outcome is indeterminate, query status by that key on a **new** connection once the DB is reachable.
- If data is found, verify it matches the exact request/payload, then return the appropriate outcome; do not treat every duplicate error as success.
- If not yet verifiable, keep an **indeterminate/needs-reconciliation** status; retry only when business rules prove safety.

This issue also applies when `autoCommit=true` and an `INSERT` auto-commits: losing the response from a write statement leaves the write outcome unclear. **The `SQLException` hierarchy cannot verify business outcomes by itself.**

## 9. Distinguishing `executeBatch()` Errors from Single Statements

`PreparedStatement.addBatch()` and `executeBatch()` can improve performance, but a failing batch complicates retry decisions.

`BatchUpdateException` is a form of `SQLException` that can carry:

- `getUpdateCounts()`: row update counts or `Statement.SUCCESS_NO_INFO`/`Statement.EXECUTE_FAILED` codes depending on driver capability.
- `getLargeUpdateCounts()`: `long[]` form when using the corresponding API.
- `getNextException()`: other related SQL exceptions.

Observation example:

```java
import java.sql.BatchUpdateException;
import java.sql.Statement;
import java.util.Arrays;

try {
    statement.executeBatch();
} catch (BatchUpdateException error) {
    int[] counts = error.getUpdateCounts();
    System.err.println("Batch counts: " + Arrays.toString(counts));
    for (int count : counts) {
        if (count == Statement.EXECUTE_FAILED) {
            System.err.println("A batch element failed");
        }
    }
    throw error; // Let transaction layer decide rollback/retry.
}
```

This is an illustrative snippet that must be placed inside a method where `Statement statement` is properly created/closed and `throws SQLException`. Drivers differ on whether they **stop at the first error** or **continue executing subsequent items after an error**, so do not infer final data solely from the length of `counts`.

If all statements in a batch must succeed together, run inside an explicit transaction, roll back on error, and check the DB policy on aborted transactions. If commit outcome is unclear, idempotency/reconciliation is still needed before re-running the batch.

## 10. `SQLWarning` Is a Separate Information Channel

Not every abnormal notice JDBC provides is an error that halts the operation. `SQLWarning` inherits from `SQLException`, but is typically **attached to** `Connection`, `Statement`, or `ResultSet` for the application to retrieve as needed:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLWarning;
import javax.sql.DataSource;

public static void inspectWarnings(DataSource dataSource)
        throws SQLException {
    try (Connection con = dataSource.getConnection();
         PreparedStatement ps =
                 con.prepareStatement("SELECT id FROM customers")) {
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                // Process data row.
                long id = rs.getLong("id");
            }

            for (SQLWarning w = rs.getWarnings();
                 w != null; w = w.getNextWarning()) {
                System.out.println("ResultSet warning: " + w.getSQLState());
            }
        }

        for (SQLWarning w = ps.getWarnings();
             w != null; w = w.getNextWarning()) {
            System.out.println("Statement warning: " + w.getMessage());
        }
        for (SQLWarning w = con.getWarnings();
             w != null; w = w.getNextWarning()) {
            System.out.println("Connection warning: " + w.getMessage());
        }

        // clearWarnings() when appropriate and while resources remain open.
        ps.clearWarnings();
    }
}
```

`SQLWarning.getNextWarning()` traverses the warning chain. Warning content and when warnings appear depend on DB/driver; many queries produce no warnings. JDBC may automatically clear some warnings when a new operation runs on the same object, so read them while still in context and before closing. `clearWarnings()` clears warnings attached to **the target object**, without fixing DB errors.

Warning examples: the DB/driver may report data truncation, suboptimal execution conditions, or other product-specific details. For data truncation, do not assume every driver returns `SQLWarning`: some cases may throw `DataTruncation` or `SQLException`. Cross-check DB configuration and test.

**Do not treat a warning as equivalent to `SQLTransientException`.** Warnings can appear even when an operation succeeds; handle them according to business severity, logging or converting to an application-level error when needed.

## 11. Reading the Full Error Chain, Cause, and Suppressed Exceptions

`SQLException` often exposes multiple error channels:

| Channel | API | Purpose |
| --- | --- | --- |
| Primary error | `getMessage()`, `getSQLState()`, `getErrorCode()` | Identify the thrown error and DB status |
| Related SQL errors | `getNextException()` | May hold additional driver, batch, or DB errors |
| Nested cause | `getCause()` | Preserves lower-level exception when another layer wraps the error |
| Errors during cleanup | `getSuppressed()` | Preserves rollback/close/reset errors occurring after the primary error |

Example logger capturing full facts:

```java
import java.sql.SQLException;
import java.util.logging.Level;
import java.util.logging.Logger;

public static void logJdbcFailure(Logger logger, SQLException error) {
    logger.log(Level.SEVERE,
            "JDBC failure; SQLState=" + error.getSQLState()
            + "; vendorCode=" + error.getErrorCode(), error);

    for (SQLException next = error.getNextException();
         next != null; next = next.getNextException()) {
        logger.log(Level.WARNING,
                "Additional SQL error; SQLState=" + next.getSQLState()
                + "; vendorCode=" + next.getErrorCode(), next);
    }
}
```

`Logger.log(..., error)` prints the stack trace and usually displays cause/suppressed; the `nextException` chain may need separate traversal. If the system wraps errors into an application `DataAccessException`, pass the original `SQLException` as `cause`, rather than merely copying `getMessage()`.

Include operation name, correlation/request ID, and failure stage (`getConnection`, `execute`, `commit`, `rollback`), but avoid logging passwords, connection strings with secrets, and parameter values containing private data. Do not catch and log the full exception repeatedly at every layer, creating duplicate records that are hard to follow.

## 12. Error Decisions Across Application Layers

A simple architecture can assign responsibilities as follows:

| Layer | Responsibility |
| --- | --- |
| JDBC DAO/repository | Throw original `SQLException` or wrap with `cause`; close resources; do not auto-retry arbitrary errors |
| Transaction service | Own transaction, roll back when appropriate, understand retry unit and commit consequences |
| Retry policy | Take error type, SQLState/vendor code, attempt count, deadline, idempotency capability |
| Connection pool | Supply new connections, validate and evict untrustworthy physical connections |
| API/controller | Map business outcomes: invalid input, conflict, temporary service failure, unknown outcome |
| Monitoring/operations | Track rates of timeouts, deadlocks, connection failures, retries, pool errors, and pending reconciliation |

For example, the same `SQLIntegrityConstraintViolationException` can have **two business handling paths**:

- When registering a duplicate username: return an already-exists message or appropriate conflict code.
- When re-receiving an order-creation request with the same `request_id`: check whether the existing record has the exact same content; if it matches, return the prior result as part of idempotency.

The SQL error remains in the same **non-transient** group, yet application reaction differs by business contract. That is why you should not build an unconditional "one exception → one action" mapping for every endpoint.

## 13. Common Anti-Patterns

| Anti-Pattern | Consequence | Appropriate Practice |
| --- | --- | --- |
| `catch (SQLException e) { retry(); }` for all errors | Retries invalid SQL, duplicate data, increases load | Classify and evaluate business safety |
| Infinite retry, no backoff | Causes overload and cascading failure when DB recovers | Limit attempts, deadline, exponential backoff + jitter |
| Retrying only a statement after transaction rollback | Old transaction is no longer valid | Retry the entire new transaction |
| Keeping `Statement`/`ResultSet` from a broken connection | Cascading errors, invalid state | Close/evict connection and create fresh resources |
| `SQLNonTransientConnectionException` yet reusing connection | Broken connection stays in pool | Separate retryability from connection health |
| `SQLRecoverableException` then retrying same connection | Skips recovery steps required by API | Close connection, acquire new connection, re-establish state |
| `commit()` times out then creating a different request | May write data twice | Stable ID, state lookup, idempotency |
| Substring matching on `getMessage()` | Fragile when driver or message wording changes | Use verified exception class, SQLState, vendor code |
| Logging only rollback error, losing initial SQL error | Loses primary cause | Keep original error and attach cleanup errors via `addSuppressed()` |
| Reading warnings after resources are closed | Loses warning information | Read `getWarnings()` on the right object and at the right time |
| Treating every class `40` `SQLState` as safe to retry | May duplicate external side effects | Check specific codes and idempotency |
| Wrapping error with message only | Loses SQLState, vendor code, cause/suppressed | Wrap using constructor accepting `cause` |

## 14. Testing Classification and Recovery

Test at **two layers**: unit tests for classification logic, and integration tests against a real DB/driver to verify driver-returned errors, transaction state, and connection pool behavior.

### Unit Test Matrix

| Simulated Error Data | Classifier Result | Handling Expectation |
| --- | --- | --- |
| `new SQLTransientConnectionException(...)` | `TRANSIENT`, connection suspect | Acquire a different connection if retrying |
| `new SQLTransactionRollbackException(...)` | `TRANSIENT`, not suspect by default | Roll back then retry new transaction when safe |
| `new SQLTimeoutException(...)` | `TRANSIENT` | Must check stage and whether side effects occurred |
| `new SQLSyntaxErrorException(...)` | `NON_TRANSIENT` | Do not retry same SQL |
| `new SQLIntegrityConstraintViolationException(...)` | `NON_TRANSIENT` | Resolve data/constraint |
| `new SQLNonTransientConnectionException(...)` | `NON_TRANSIENT`, connection suspect | Evict/close connection and address root cause |
| `new SQLRecoverableException(...)` | `RECOVERABLE`, connection suspect | Close connection, acquire new connection, re-establish state |
| `new SQLException("x", "08006")` | `UNKNOWN`, connection suspect | Do not reuse old connection; do not auto-retry yet |
| `new SQLException("x", null)` | `UNKNOWN`, insufficient facts | Log, handle per driver contract |

Sample assertions:

```java
import java.sql.SQLException;
import java.sql.SQLRecoverableException;
import java.sql.SQLSyntaxErrorException;

JdbcFailureClassifier.Assessment a =
        JdbcFailureClassifier.assess(
                new SQLRecoverableException("Connection lost", "08006"));
assert a.nature() == JdbcFailureClassifier.RetryNature.RECOVERABLE;
assert a.connectionSuspect();

JdbcFailureClassifier.Assessment b =
        JdbcFailureClassifier.assess(
                new SQLSyntaxErrorException("Invalid SQL", "42000"));
assert b.nature() == JdbcFailureClassifier.RetryNature.NON_TRANSIENT;

JdbcFailureClassifier.Assessment c =
        JdbcFailureClassifier.assess(new SQLException("Unknown", "08006"));
assert c.nature() == JdbcFailureClassifier.RetryNature.UNKNOWN;
assert c.connectionSuspect();
```

In real applications, use a testing framework whose assertions always run; Java's `assert` keyword executes only when `-ea` is enabled. The snippet above is an example based on the `JdbcFailureClassifier` class in section 4.

### Integration Test Matrix

1. **Unique/foreign-key constraint:** send violating data, confirm actual exception/SQLState, avoid retry.
2. **SQL syntax/permission:** run invalid SQL or insufficient privilege, confirm error belongs to the group not fixable by identical retry.
3. **Deadlock or serialization conflict:** reproduce with two controlled transactions; confirm rollback and bounded retry of **the entire transaction**.
4. **Query timeout:** set a real timeout per JDBC/DB, record exception, and distinguish pre-write timeout from unclear outcomes.
5. **Broken connection:** sever connection in test environment; confirm client stops using old statement and pool does not hand out broken connections again.
6. **Commit with unclear outcome:** simulate lost response after DB processes commit, confirm use of idempotency key and reconciliation before retry.
7. **Batch with mid-batch error:** inspect update counts, rollback, and final data state.
8. **Warnings:** if DB/driver has a controlled warning case, read warnings on the right object and at the right time.

In tests, assert **final DB data** and business effect counts, not only whether the exception matches a class. Drivers can change exception types across versions; use documented SQLState/vendor codes and re-verify on upgrades.

## 15. Practice Exercises

**Exercise 1 — Classification.** A service encounters four errors: `SQLTransactionRollbackException`, `SQLIntegrityConstraintViolationException`, `SQLRecoverableException`, and `SQLNonTransientConnectionException`. For each error, explain: can it be retried, should the old connection be reused, and what additional information is needed before deciding.

**Exercise 2 — Retrying a transaction.** A JDBC transaction deducts inventory and then creates an invoice, hitting a deadlock in the second step. Design the rollback, backoff, and retry sequence, ensuring it does not re-run only the final `INSERT`.

**Exercise 3 — Ambiguous commit.** API `POST /orders` uses `requestId=R-001`, and `commit()` throws a connection error. Describe the verification steps, handling when a matching order is found, when a non-matching order is found, and when the DB remains unreachable.

**Exercise 4 — Connection pool.** Design a test that breaks a physical connection, then verify the old connection is not handed to another request. List metrics to monitor when broken connection counts rise.

**Exercise 5 — Warnings and batch.** Run a `PreparedStatement` with a batch; simulate one item violating a constraint. Explain how to read `BatchUpdateException`, `getNextException()`, and warnings (if any), then inspect results after rollback.

## 16. Checklist for JDBC Code

- [ ] When catching `SQLException`, record the exact failure stage: acquiring connection, running SQL, reading `ResultSet`, commit, rollback, or close.
- [ ] Distinguish `SQLTransientException`, `SQLNonTransientException`, `SQLRecoverableException`, and unclassified `SQLException`.
- [ ] Handle `SQLState` possibly being `null`; interpret vendor codes per the exact DB/driver.
- [ ] Decide whether to close/evict based on connection health, not solely on the transient group.
- [ ] After `SQLRecoverableException`, perform recovery and create fresh connection/statement/result set objects.
- [ ] Bound retries with max attempts, deadline, backoff, and jitter; re-run only safe business units.
- [ ] After a transaction abort, retry the whole transaction rather than only the last SQL statement.
- [ ] For `commit()` or DML with lost response, have an idempotency key and verification mechanism before retrying.
- [ ] Preserve original SQL exception and rollback/close errors via cause/suppressed; never swallow errors.
- [ ] Read `SQLWarning`, `getNextException()`, and batch counts when relevant to diagnostics.
- [ ] Have tests against a real driver and database for critical error types, including indeterminate commit states.

Properly classifying JDBC exceptions helps applications **respond according to root cause**: transient errors are retried only when the unit of work is safe; non-transient errors require fixing data, SQL, or configuration; recoverable errors require redoing the connection lifecycle. Combining exception classification with SQLState, transaction status, idempotency, and real testing avoids both dangerous extremes: giving up too early on a recoverable error, or retrying an operation that may already have succeeded.
