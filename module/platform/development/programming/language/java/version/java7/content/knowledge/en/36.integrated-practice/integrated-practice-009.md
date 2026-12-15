# Testing JDBC by Fault Type and Resource Lifecycle

JDBC provides the `Connection`, `PreparedStatement`, and `ResultSet` interfaces for database access in Java. An operation can fail when **opening a connection, preparing SQL, binding parameters, executing, iterating results, committing/rolling back, or closing resources**. For a system to be safe, tests must verify the **primary error**, **secondary cleanup errors**, **transaction state**, and **any open resources**.

This practice uses JDBC APIs still supported in Java 17+, featuring **11 scenarios runnable without a database**. It then contrasts simulation limits with integration tests against a real driver and database. The emphasis is on correctness and resource lifecycles rather than assuming every RDBMS returns identical error codes.

## 1. JDBC Lifecycle Map

```text
DataSource.getConnection()
    -> Connection
        -> prepareStatement(sql)
            -> PreparedStatement
                -> setInt / setString / ...
                -> executeQuery()
                    -> ResultSet
                        -> next()
                        -> getString / getInt / ...
                        -> close ResultSet
                -> close PreparedStatement
        -> commit / rollback (when managing transactions)
        -> close Connection
```

`try-with-resources` initializes header resources **left-to-right** and attempts to close successfully initialized resources **in reverse order**. With `Connection` → `PreparedStatement` → `ResultSet`, closing runs **ResultSet → PreparedStatement → Connection**.

Actual execution paths can diverge before all three objects are created:

- **`getConnection()` fails:** caller never received a connection, so there is no valid object to call `close()` on.
- **`prepareStatement()` fails:** connection exists; Java still attempts to close the connection. No valid statement exists yet.
- **`executeQuery()` fails:** connection and statement are attempted to close; result set was never returned.
- **`ResultSet.next()` or `getXxx()` fails:** result set, statement, and connection are all attempted to close.
- **`close()` fails:** remaining close calls are still attempted; close exceptions become primary or suppressed.

Per JDBC, `Statement.close()` also closes its current `ResultSet` if open, yet **closing `ResultSet` explicitly** remains a helpful habit: it defines early when results are no longer needed, simplifies ownership testing, and avoids holding cursors longer than necessary.

With connection pools, `Connection.close()` usually returns a **logical connection** to the pool rather than closing a physical socket. Pool leak tests must monitor borrowed/active counts and connection state resets rather than only counting `close()` invocations on a mock.

## 2. Fault Categories to Test

| Java exception type | Situation | Handling direction |
| --- | --- | --- |
| `SQLTransientConnectionException` | Transient connection failure | May retry within bounds if safe |
| `SQLNonTransientConnectionException` | Connection error unrecoverable via simple retry | Fix config/credentials or replace connection |
| `SQLTimeoutException` | Query or login timeout per API | Determine execution outcome before retrying |
| `SQLSyntaxErrorException` | Malformed SQL or invalid syntax | Fix SQL, schema, or privileges |
| `SQLIntegrityConstraintViolationException` | Unique/foreign key/check constraint failure | Fix input data or business flow |
| `SQLTransactionRollbackException` | Deadlock or serialization conflict (DB-dependent) | Roll back, then optionally retry the **entire transaction** |
| `SQLRecoverableException` | Error requiring a dedicated recovery step | At minimum close old connection and acquire a fresh one |
| `SQLFeatureNotSupportedException` | Driver lacks feature support | Change implementation; do not retry blindly |
| `BatchUpdateException` | Failure during batch execution | Inspect `getUpdateCounts()`, `getNextException()`, and transaction state |
| General `SQLException` | Read, execute, close error, or uncategorized driver error | Inspect SQLState, vendor code, and exception chain |

These classes live in modern `java.sql`. `SQLTransientException` indicates a retry might succeed; **it does not guarantee business-safe retries**, especially after network/timeout errors during writes. `SQLRecoverableException` calls for recovery actions, typically obtaining a new connection.

### Reading errors properly

`SQLException` exposes **`getMessage()`**, **`getSQLState()`**, **`getErrorCode()`**, and **`getNextException()`**. SQLState follows SQL or XOPEN standards; the first two characters typically denote class: `08` connection, `23` integrity, `40` transaction rollback, `42` syntax/access. Detailed codes and vendor codes **vary across databases and drivers**, and some errors have a `null` SQLState.

Three distinct chains/fields:

- `getNextException()`: linked `SQLException` chain provided by JDBC/driver.
- `getCause()`: underlying cause when wrapping exceptions.
- `getSuppressed()`: secondary errors during cleanup or explicit `addSuppressed()`; **not** the `getNextException()` chain.

In integration tests, assert behavior and SQLState against the **real driver**; avoid asserting locale- or version-dependent error messages unless specifically required.

## 3. Fault-Point and Cleanup Matrix

| Failure point | Resources possibly open | Attempted close order |
| --- | --- | --- |
| `getConnection` | None in caller | None |
| `prepareStatement` | Connection | Connection |
| `setInt` / bind | Connection, statement | Statement → Connection |
| `executeQuery` / `executeUpdate` | Connection, statement | Statement → Connection |
| `ResultSet.next` / `getString` | Connection, statement, result | Result → Statement → Connection |
| `ResultSet.close` | Result present | Result (fails) → Statement → Connection |
| `Statement.close` | Statement present | Statement (fails) → Connection |
| `Connection.close` | Connection present | Connection (fails) |
| Execute fails + statement & connection closes fail | Statement + connection | Both closes still attempted; execute error is **primary** |
| Commit/rollback fails | Connection inside transaction | Handle outcome and secondary error; never leave transaction dangling |

If a header resource fails before **completing initialization**, `try-with-resources` cannot auto-close the unreturned object. Inside constructors/factories/drivers, resources opened prior to throwing must be cleaned up by that component itself.

## 4. Java 17+ Practice: Simulating 11 JDBC Failures Without a Database

The program uses `java.lang.reflect.Proxy` to create lightweight fakes of JDBC interfaces. The fake records each step into an event list and throws `SQLException` at the configured point. **There is no SQL parser, network, transaction engine, or real driver**; SQLState codes are simulated values illustrating classification.

Save code to **`JdbcFailureLab.java`**:

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Proxy;
import java.sql.*;
import java.util.*;

public final class JdbcFailureLab {
    enum Fault {
        NONE, CONNECT, PREPARE, TIMEOUT, INTEGRITY, DEADLOCK,
        READ, CLOSE_RESULT, CLOSE_STATEMENT, CLOSE_CONNECTION,
        TIMEOUT_AND_CLOSE
    }

    static final class Fake {
        final Fault fault;
        final List<String> events = new ArrayList<>();

        Fake(Fault fault) {
            this.fault = fault;
        }

        private static <T> T proxy(
                Class<T> api, InvocationHandler handler) {
            return api.cast(Proxy.newProxyInstance(
                    api.getClassLoader(),
                    new Class<?>[] { api }, handler));
        }

        Connection connect() throws SQLException {
            events.add("connect");
            if (fault == Fault.CONNECT) {
                throw new SQLTransientConnectionException(
                        "connect failed", "08001");
            }
            return proxy(Connection.class, (obj, method, args) -> {
                return switch (method.getName()) {
                    case "prepareStatement" -> {
                        events.add("prepare");
                        if (fault == Fault.PREPARE) {
                            throw new SQLSyntaxErrorException(
                                    "prepare failed", "42000");
                        }
                        yield statement();
                    }
                    case "close" -> {
                        events.add("close connection");
                        if (fault == Fault.CLOSE_CONNECTION
                                || fault == Fault.TIMEOUT_AND_CLOSE) {
                            throw new SQLException(
                                    "connection close failed", "08006");
                        }
                        yield null;
                    }
                    default -> throw new UnsupportedOperationException(
                            "Not simulated: Connection."
                                    + method.getName());
                };
            });
        }

        PreparedStatement statement() {
            return proxy(PreparedStatement.class, (obj, method, args) -> {
                return switch (method.getName()) {
                    case "setInt" -> {
                        events.add("bind");
                        yield null;
                    }
                    case "executeQuery" -> {
                        events.add("executeQuery");
                        if (fault == Fault.TIMEOUT
                                || fault == Fault.TIMEOUT_AND_CLOSE) {
                            throw new SQLTimeoutException(
                                    "query timed out", "HYT00");
                        }
                        yield resultSet();
                    }
                    case "executeUpdate" -> {
                        events.add("executeUpdate");
                        if (fault == Fault.INTEGRITY) {
                            throw new SQLIntegrityConstraintViolationException(
                                    "duplicate key", "23505");
                        }
                        if (fault == Fault.DEADLOCK) {
                            throw new SQLTransactionRollbackException(
                                    "deadlock", "40001");
                        }
                        yield 1;
                    }
                    case "close" -> {
                        events.add("close statement");
                        if (fault == Fault.CLOSE_STATEMENT
                                || fault == Fault.TIMEOUT_AND_CLOSE) {
                            throw new SQLException(
                                    "statement close failed", "HY000");
                        }
                        yield null;
                    }
                    default -> throw new UnsupportedOperationException(
                            "Not simulated: PreparedStatement."
                                    + method.getName());
                };
            });
        }

        ResultSet resultSet() {
            boolean[] alreadyRead = { false };
            return proxy(ResultSet.class, (obj, method, args) -> {
                return switch (method.getName()) {
                    case "next" -> {
                        events.add("next");
                        if (fault == Fault.READ) {
                            throw new SQLException(
                                    "row read failed", "HY000");
                        }
                        if (!alreadyRead[0]) {
                            alreadyRead[0] = true;
                            yield true;
                        }
                        yield false;
                    }
                    case "getString" -> "sample";
                    case "close" -> {
                        events.add("close result");
                        if (fault == Fault.CLOSE_RESULT) {
                            throw new SQLException(
                                    "result close failed", "HY000");
                        }
                        yield null;
                    }
                    default -> throw new UnsupportedOperationException(
                            "Not simulated: ResultSet."
                                    + method.getName());
                };
            });
        }
    }

    static void run(Fault fault) {
        Fake fake = new Fake(fault);
        boolean write = fault == Fault.INTEGRITY
                || fault == Fault.DEADLOCK;
        String sql = write
                ? "INSERT INTO demo(id) VALUES (?)"
                : "SELECT label FROM demo WHERE id = ?";

        try (Connection connection = fake.connect();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setInt(1, 7);

            if (write) {
                fake.events.add("rows=" + statement.executeUpdate());
            } else {
                try (ResultSet result = statement.executeQuery()) {
                    if (result.next()) {
                        fake.events.add(
                                "row=" + result.getString(1));
                    }
                }
            }
        } catch (SQLException error) {
            fake.events.add(
                    "error=" + error.getClass().getSimpleName()
                            + "/" + error.getSQLState());
            for (Throwable ignoredDuringClose
                    : error.getSuppressed()) {
                fake.events.add(
                        "suppressed="
                                + ignoredDuringClose.getMessage());
            }
        }
        System.out.println(
                fault + ": " + String.join(" > ", fake.events));
    }

    public static void main(String[] args) {
        for (Fault fault : Fault.values()) {
            run(fault);
        }
    }
}
```

Compile and run (JDK 17+, no extra libraries needed):

```bash
javac -encoding UTF-8 JdbcFailureLab.java
java JdbcFailureLab
```

**Exact stdout** of the program:

```text
NONE: connect > prepare > bind > executeQuery > next > row=sample > close result > close statement > close connection
CONNECT: connect > error=SQLTransientConnectionException/08001
PREPARE: connect > prepare > close connection > error=SQLSyntaxErrorException/42000
TIMEOUT: connect > prepare > bind > executeQuery > close statement > close connection > error=SQLTimeoutException/HYT00
INTEGRITY: connect > prepare > bind > executeUpdate > close statement > close connection > error=SQLIntegrityConstraintViolationException/23505
DEADLOCK: connect > prepare > bind > executeUpdate > close statement > close connection > error=SQLTransactionRollbackException/40001
READ: connect > prepare > bind > executeQuery > next > close result > close statement > close connection > error=SQLException/HY000
CLOSE_RESULT: connect > prepare > bind > executeQuery > next > row=sample > close result > close statement > close connection > error=SQLException/HY000
CLOSE_STATEMENT: connect > prepare > bind > executeQuery > next > row=sample > close result > close statement > close connection > error=SQLException/HY000
CLOSE_CONNECTION: connect > prepare > bind > executeQuery > next > row=sample > close result > close statement > close connection > error=SQLException/08006
TIMEOUT_AND_CLOSE: connect > prepare > bind > executeQuery > close statement > close connection > error=SQLTimeoutException/HYT00 > suppressed=statement close failed > suppressed=connection close failed
```

### Reading Results by Fault Type

- **NONE:** opens connection, creates statement, binds, reads one row; closes result → statement → connection.
- **CONNECT:** fails right on the first step; caller owns no resources to close.
- **PREPARE:** connection opened so it still closes; statement was never created.
- **TIMEOUT:** execute never returned a result set; only statement and connection need closing. `HYT00` is chosen by the mock, not a mandatory code on every DB.
- **INTEGRITY:** simulates a constraint violation in `executeUpdate()`; never retry with the same invalid data.
- **DEADLOCK:** simulates `SQLTransactionRollbackException` on write; against a real DB, roll back and optionally retry the **whole transaction**.
- **READ:** fails in `ResultSet.next()`; Java still attempts to close all three resources.
- **CLOSE_RESULT / CLOSE_STATEMENT / CLOSE_CONNECTION:** earlier work succeeded, yet cleanup failure becomes primary; remaining closes still run.
- **TIMEOUT_AND_CLOSE:** primary error stays `SQLTimeoutException`; the two close failures become **suppressed** in order. Avoid chaining unprotected `close()` calls in `finally`, because the first close failure would mask the primary error and skip remaining closes.

This fake does not test `Statement.close()` auto-closing an open `ResultSet`, because the program closes `ResultSet` explicitly. Auto-closing behavior of a real JDBC driver needs dedicated integration tests.

## 5. Testing Transactions: Commit, Rollback, and Uncertain Outcomes

**Closing a connection is neither commit nor rollback.** Under Java SE `Connection`, when using `setAutoCommit(false)`, applications should **explicitly commit or roll back before closing**. Calling `close()` with an open transaction yields implementation-dependent behavior. Never rely on "the driver will safely roll back automatically".

Sample method for a real `DataSource` (**integration** snippet requiring a matching DB/schema):

```java
static int insertInTransaction(
        javax.sql.DataSource source,
        long id,
        String label) throws java.sql.SQLException {

    try (java.sql.Connection connection =
                 source.getConnection()) {
        connection.setAutoCommit(false);

        try {
            int count;

            try (java.sql.PreparedStatement statement =
                         connection.prepareStatement(
                                 "INSERT INTO demo(id, label) VALUES (?, ?)")) {
                statement.setLong(1, id);
                statement.setString(2, label);
                count = statement.executeUpdate();
            }

            connection.commit();
            return count;

        } catch (java.sql.SQLException primary) {
            try {
                connection.rollback();
            } catch (java.sql.SQLException rollbackFailure) {
                primary.addSuppressed(rollbackFailure);
            }
            throw primary;
        }
    }
}
```

Cases required against a real DB:

1. **Commit succeeds:** data becomes visible on another connection; connection returns to pool / closes.
2. **Insert fails before commit:** rollback is attempted; no partial changes exist after rollback.
3. **Rollback also fails:** original SQL primary error is preserved, rollback failure stays suppressed; suspect connection is not blindly reused.
4. **Commit throws `SQLException`:** it may be **uncertain whether the server committed** (e.g., lost reply). Attempting rollback afterward **does not prove** the transaction never committed. Reconcile via business keys, idempotency, and DB rules before retrying.
5. **Closing connection fails:** preserve the exception; do not assume the connection was returned cleanly.
6. **Pool reuse:** verify auto-commit/isolation/read-only state does not leak from one request to the next.

Do not unconditionally put `setAutoCommit(true)` inside `finally` while a transaction may still be active: switching modes can trigger an implicit commit per JDBC. Connection pools may reset state per their own contracts; test your exact pool.

## 6. Designing Reliable Real Tests

**Unit tests:** inject faults into each called method, record events, and assert **cleanup order**; the runnable example uses plain JDK `Proxy`. For JUnit, extract `run` into a helper returning the primary `SQLException` and fake events; then assert `getSuppressed().length == 2` in `TIMEOUT_AND_CLOSE`.

**Integration tests:** use a test database with real schema/migrations, the same driver/version, and pooling settings matching production. Crucial cases include:

| Case | Key assertions |
| --- | --- |
| Successful query/insert | Correct rows and connection/statement closed |
| Duplicate unique key | No bogus row inserted; real SQLState matches chosen driver |
| Syntax error | Verify error at prepare or execute without assuming which |
| Deadlock/serialization conflict | Use **two coordinated transactions**; verify rollback and safe full-transaction retry |
| Query timeout | Verify query cancellation, connection health, and DB state afterward |
| Error mid-row iteration | Partial reads detected instead of silently returning "success" |
| Commit/rollback failure | Primary preserved, suppressed preserved, suspect connection handled |
| Returning connection to pool | Borrowed count returns to baseline; state resets properly |
| Driver disconnect | Broken connection evicted, failure observable, retries bounded |

Never rely on `Thread.sleep()` to stage deadlocks reliably; use synchronization points between two connections. Never assume constraint/timeout errors share identical subclasses or SQLState codes across PostgreSQL, MySQL, Oracle, SQL Server, or other drivers.

**Resilience tests:** simulate database restarts, network drops, exhausted connection pools, and lost commit replies. These need dedicated test environments. Retries must enforce **caps, backoff, deadlines, and idempotency**; never retry a write merely because the exception is `SQLTransientException`.

## 7. Common Mistakes

| Mistake | Consequence and fix |
| --- | --- |
| Opening connection outside `try-with-resources` | Prepare failure can leak connection; put connection in `try` header from the start |
| Not closing `ResultSet` promptly | Cursors/statements stay open too long; use `try (ResultSet rs = ...)` |
| Chaining multiple `close()` calls in `finally` | First close error skips later closes; use `try-with-resources` |
| Logging only `getMessage()` | Loses stack trace, suppressed, and exception chains; log full exception and redact secrets |
| Confusing `getNextException()` with `getSuppressed()` | Two separate structures; inspect both as needed |
| Retrying every `SQLException` | Can duplicate writes and amplify load; classify per contract + idempotency |
| Treating simulated SQLStates as universal DB standards | Integration tests must verify real driver SQLStates |
| Treating `Connection.close()` as rollback | Commit or roll back explicitly before closing |
| Treating `executeUpdate()` success as committed | With `autoCommit=false`, `commit()` and verification are required |
| Using mocks as proof the driver does not leak | Mocks only verify calls; measure real pool/DB behavior |
| Ignoring uncertain commit outcomes | Retrying can create duplicate transactions; use reconciliation/idempotency |

## 8. Self-Check Exercises

1. Inject a fault in `PreparedStatement.setInt`; predict the log closing statement then connection without executing.
2. Inject a fault in `ResultSet.getString` instead of `next`; verify all three resources are still attempted to close.
3. Modify the fake so both `ResultSet.close` and `Statement.close` fail after a successful read. Predict **primary is the result close error**, statement close error becomes suppressed, and connection still attempts to close.
4. Extract `run` to return the primary exception; write unit tests checking subtype, injected SQLState, event order, and suppressed count/order.
5. Add a `BatchUpdateException` test inspecting `getUpdateCounts()`; distinguish executed counts from whether the whole transaction committed.
6. Against a real test DB, attempt inserting two rows colliding on a unique key, roll back, then query from another connection to confirm no uncommitted changes remain.
7. Write an integration test for a connection pool: borrow a connection, toggle `autoCommit`, close/return it; borrow again and verify the pool resets state per contract.
8. Design a safe retry policy for deadlock/serialization failures with bounded attempts and duplicate-write protection.

## 9. Production Readiness Checklist

- [ ] Clear ownership and `try-with-resources` for Connection, Statement, and ResultSet?
- [ ] Tested faults across connect, prepare, bind, execute, read, and close?
- [ ] Primary and suppressed exceptions both preserved?
- [ ] Transaction commit/rollback handled explicitly before returning connections?
- [ ] Tested uncertain commit outcomes and idempotency policies?
- [ ] Integration tests verify real SQLState and vendor error codes?
- [ ] Deadlocks and timeouts not handled by unbounded retries?
- [ ] Metrics and alerts in place for connection leaks and pool exhaustion?
- [ ] No credentials or sensitive SQL parameters logged?
- [ ] DB tests clean up properly and never touch production data?

## Conclusion

JDBC testing must cover **fault classification, failure points along the flow, and full resource lifecycles**. `try-with-resources` guarantees reverse-order close attempts and preserves secondary close failures via suppressed exceptions. Still, transaction consistency, network timeout behavior, connection pool state, and real SQLState codes **must be verified against a real database and driver**. Combining fault-injection unit tests, integration tests, and explicit transaction management is the sound approach for modern Java.

## Official References

- [java.sql package — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/package-summary.html)
- [Connection — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html)
- [Statement — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Statement.html)
- [PreparedStatement — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html)
- [ResultSet — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/ResultSet.html)
- [SQLException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html)
- [SQLRecoverableException — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLRecoverableException.html)
- [Try-with-resources — JLS SE 25 §14.20.3](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.20.3)
