# SQLTimeoutException and Distinguishing Connection Errors from Query Errors in JDBC

## 1. Objectives and Real-World Scenarios

In a Java application using JDBC, a request can be slow or fail at **two very different stages**:

1. **Before obtaining a connection**: the application is locating a driver, opening a socket, authenticating, acquiring a connection from a `DataSource`, or waiting for a pool to hand out a logical connection.
2. **After obtaining a connection, while executing a query**: the application calls `PreparedStatement.executeQuery()`, `executeUpdate()`, `Statement.execute()`, or reads data from a `ResultSet`.

**`java.sql.SQLTimeoutException`** can appear in both stages. Therefore, **merely seeing the exception name “timeout” is not enough** to conclude whether the database connection is broken, the SQL ran too long, or whether a retry should happen.

Several typical scenarios:

- `DataSource.getConnection()` exceeds the login/connection-establishment limit → login timeout.
- `PreparedStatement.executeQuery()` exceeds the time from `setQueryTimeout` → query timeout.
- Network connection drops while running a query → `SQLTransientConnectionException`, `SQLRecoverableException`, another `SQLException`, or a driver-specific error.
- Malformed SQL syntax → `SQLSyntaxErrorException`, not a network error even if the request also took time.
- Database rejects a transaction due to a serialization conflict → `SQLTransactionRollbackException`, so consider **re-executing the entire transaction**, not only re-issuing the final SQL statement.
- Network timeout expires and the driver closes the connection → the connection/statement can no longer be used, unlike a query timeout where cancellation succeeds.

This topic belongs to **JDBC Exceptions**. The lesson focuses on **`SQLTimeoutException` and distinguishing connection errors from query errors**, then provides an appropriate retry/rollback/cleanup workflow. The content uses only JDBC APIs and knowledge **still current through Java SE 26**, noting where behavior depends on the driver and database.

**Learning outcomes**:
- Understand the position of `SQLTimeoutException` in the exception hierarchy and the fact that it **has no dedicated standard SQLState**.
- Distinguish login timeout, query timeout, network timeout, pool acquisition timeout, and application deadline.
- Know how to use `Statement.setQueryTimeout(seconds)`, `DataSource.setLoginTimeout(seconds)`, `DriverManager.setLoginTimeout(seconds)`, and `Connection.setNetworkTimeout(...)` without confusing their purpose or units.
- Distinguish `SQLTransientConnectionException`, `SQLNonTransientConnectionException`, `SQLRecoverableException`, `SQLTransactionRollbackException`, `SQLSyntaxErrorException`, and generic `SQLException`.
- Read `getSQLState()`, `getErrorCode()`, and `getNextException()`; do not assume every driver has the same message or SQLState.
- Decide **whether to replace the connection, retry the transaction, or fix SQL/config** without creating duplicate writes.
- Have a **compilable/runnable Java 17+** example and integration snippets using a real `DataSource`.

**Verification**: The `JdbcTimeoutDemo.java` example in section 10 ran on OpenJDK 24, compiled with `javac --release 17`, with result **33/33 assertions PASS**. The example uses JDBC dynamic proxies to simulate failures; it verifies exception classification and resource handling, and **does not pretend to measure timeouts from a real database**.

## 2. `SQLException` Hierarchy: “Timeout” Does Not Mean “Connection Lost”

JDBC exceptions are not just a single `SQLException` type. Current Java SE provides meaningful subclasses:

```text
java.lang.Exception
  └── java.sql.SQLException
      ├── SQLTransientException
      │   ├── SQLTimeoutException
      │   ├── SQLTransientConnectionException
      │   └── SQLTransactionRollbackException
      ├── SQLNonTransientException
      │   ├── SQLNonTransientConnectionException
      │   ├── SQLSyntaxErrorException
      │   ├── SQLInvalidAuthorizationSpecException
      │   └── SQLIntegrityConstraintViolationException
      └── SQLRecoverableException
```

The tree above shows only **some relevant subclasses**, not the complete `java.sql` list.

**Key point:** `SQLTimeoutException extends SQLTransientException`. “Transient” here describes **an error that might not repeat when tried again under appropriate conditions**; it **does not guarantee** that it is safe to automatically replay an `INSERT`, `UPDATE`, or a request that already produced side effects.

### 2.1. Error Group Identification Table

| Type or Signal | Primary JDBC Meaning | Initial Response |
| --- | --- | --- |
| `SQLTimeoutException` in `getConnection` | Login/acquire timeout per JDBC or driver | Analyze ACQUIRE phase and pool/network; bounded retry if reasonable |
| `SQLTimeoutException` in `execute...` | Query timeout after the driver determined the limit expired and at least attempted cancel | Do not assume connection is broken; verify transaction/result status before retrying |
| `SQLTransientConnectionException` | Connection error, often SQLState class `08` or vendor condition; potentially retryable | Use a new connection if appropriate; evaluate transaction/replay safety |
| `SQLNonTransientConnectionException` | Connection operation is unlikely to succeed unless the cause is fixed | Check endpoint, credentials, TLS, configuration, permissions |
| `SQLRecoverableException` | Requires recovery: **at least close the old connection, acquire a new connection** | Consider retrying the **entire transaction/branch** after recovery, not just the last statement |
| `SQLTransactionRollbackException` | Transaction rolled back/aborted, often SQLState class `40` or vendor condition | May retry the **entire transaction** when permitted |
| `SQLSyntaxErrorException` | SQLState class `42` or vendor condition | Fix SQL/schema; do not blind-retry |
| Generic `SQLException`, SQLState starting with `08` | Suggests connection error group | Analyze error/vendor/phase; do not treat SQLState as sole proof |
| Generic `SQLException`, SQLState starting with `40` | Suggests transaction rollback | Check transaction state and retry policy |
| `SQLException` with unknown subclass/state | Insufficient information to conclude automatically | Log safe diagnostics, stop/investigate |

**Note:** A driver may throw a plain `SQLException` instead of a specialized subclass, and `getSQLState()` may be `null`. Types/subclasses may also follow vendor-specific conditions. Do not classify errors solely by `message.contains("timeout")` or guessed error numbers.

### 2.2. An `SQLTimeoutException` Has No Standard SQLState

Java SE 26 Javadoc states clearly: **`SQLTimeoutException` does not correspond to a standard SQLState**. The default constructor can create an exception with `getSQLState() == null` and `getErrorCode() == 0`.

Therefore:

```java
SQLException ex = new SQLTimeoutException("deadline exceeded");

System.out.println(ex instanceof SQLTransientException); // true
System.out.println(ex.getSQLState() == null);             // true
```

This is an illustrative snippet with `java.sql.*` imports; the output matches the exception just created in Java. However, with a real database **the driver may attach a specific SQLState/vendor code**; do not claim every runtime SQLTimeoutException returns `null`.

If you only check `sqlState.startsWith("08")`, you may miss real login timeouts or query timeouts. **Check exception type, operation phase, SQLState, and driver-specific fields together.**

## 3. Four Timeouts to Separate Clearly

### 3.1. Login Timeout — Connection Not Yet Handed to Caller

`DriverManager.setLoginTimeout(seconds)` specifies the time limit a driver waits **to establish a connection** after finding an appropriate driver. `DataSource.setLoginTimeout(seconds)` also specifies the limit for the datasource when obtaining a database connection under the `CommonDataSource` contract.

Example:

```java
dataSource.setLoginTimeout(5);
try (Connection c = dataSource.getConnection()) {
    // New Connection acquired for SQL operations.
}
```

This snippet requires a real configured `javax.sql.DataSource dataSource`. `setLoginTimeout` takes **seconds**, not milliseconds. With `DriverManager`:

```java
DriverManager.setLoginTimeout(5);
Connection c = DriverManager.getConnection(jdbcUrl, user, password);
```

This snippet requires a real `jdbcUrl/user/password`/driver. `DriverManager.setLoginTimeout` is a **global setting** on DriverManager, so be careful in multi-datasource applications. In real systems, a separately configured `DataSource`/pool is usually used.

**Important:** Timing out in `getConnection()` can throw `SQLTimeoutException` per the JDBC contract. In a pool, **waiting for an idle connection** may have its own configured timeout and pool-specific exception type. Do not assume `DataSource.setLoginTimeout` completely controls queue wait time for every connection pool.

### 3.2. Query Timeout — Statement Currently Running

`Statement.setQueryTimeout(int seconds)` specifies the number of seconds a driver waits for a `Statement` to execute. Per JDBC Javadoc:
- The driver **must apply this limit** to `execute`, `executeQuery`, and `executeUpdate`.
- A value of `0` means **there is no query timeout limit from this setting**.
- Negative values are invalid and typically throw `SQLException`.
- Expiration results in `SQLTimeoutException` **after the driver determines the timeout has expired and has at least attempted to cancel the statement**.
- Drivers may apply the limit to `ResultSet` methods, but this is **vendor-specific**.
- For `executeBatch`, whether the limit applies per item or to the entire batch is **implementation-defined**.

Example:

```java
try (PreparedStatement ps =
        conn.prepareStatement("SELECT amount FROM orders WHERE id = ?")) {
    ps.setQueryTimeout(3); // 3 seconds
    ps.setLong(1, id);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read results within appropriate scope.
        }
    }
}
```

This snippet requires a real `Connection conn`, `id`, and `orders` table; it is not a JDK-only program. The timeout applies per statement object; do not think `setQueryTimeout(3)` means “all socket, pool, and parsing activity in the request is guaranteed to stop after 3 seconds”.

### 3.3. Network Timeout — Database Operation Blocked by Network

`Connection.setNetworkTimeout(Executor executor, int milliseconds)` sets the wait limit for **network/database operations** on the connection per JDBC. **The unit is milliseconds**, unlike `setQueryTimeout`.

Java SE 26 `Connection` Javadoc describes a subtle point:
- If the **query timeout expires before** the network timeout, the driver has a chance to cancel the query; if the network is still working, **the statement and connection may still remain usable**.
- If the **network timeout expires before** the query timeout, or cancelling the query fails because of the network, the driver **marks the connection closed**, releases resources, and both the connection and statement become unusable.

Therefore, setting a network timeout is **not** an equivalent substitute for `Statement.setQueryTimeout`. Network timeout is a safeguard protecting the connection against a hung network, and usually needs to be **higher** than the query timeout to give cancellation a chance.

Configuration snippet (requires an `Executor` owned by the application):

```java
Executor executor = ...; // Executor managed by the application.
conn.setNetworkTimeout(executor, 8_000); // 8 seconds
```

This is a **pseudocode snippet**, not standalone because it requires a real `Executor` and `conn`. JDBC may throw `SQLFeatureNotSupportedException` if the driver does not support it; check driver docs and pool policy. Do not create an unbounded thread pool or leave an un-shutdown executor just to set a timeout.

### 3.4. Pool Acquisition Timeout and Application Deadline

Beyond JDBC, there are also:
- **Pool acquisition timeout**: the application waits to obtain an available connection from the pool.
- **Socket connect/read timeout**: driver-specific properties controlling TCP/network.
- **Database server statement timeout**: the database itself cancels an operation by policy.
- **HTTP/request deadline**: the maximum time the entire business operation is allowed to spend.
- **Transaction timeout**: framework/transaction manager sets a limit for the transaction.

These mechanisms **do not necessarily use the same exception class** and are not required to use the same unit. Each pool/driver/server has its own options; consult documentation for the exact version. **Do not** take a single number `setQueryTimeout(5)` and infer that the entire request (including pool, login, SQL, row reading, and downstream calls) will stop in exactly 5 seconds.

## 4. Using “Operation Phase” to Distinguish Timeout Types

Record the phase right where the JDBC call is made, rather than trying to infer it from the exception message after it has been wrapped across multiple layers.

```text
        HTTP / service operation
                  |
                  v
           DataSource.getConnection()
                  |
            [ ACQUIRE PHASE ]
              /          \
           fail          success
             |             |
  login/pool/network       v
      diagnostics       PreparedStatement
                           |
                           v
                executeQuery/executeUpdate
                           |
                      [ EXECUTE PHASE ]
                        /          \
                     fail         success
                       |            |
              timeout / SQL error   v
                                    ResultSet
                                       |
                                  [ FETCH PHASE ]
                                       |
                                  process rows
```

For example, the **same class** `SQLTimeoutException` has different meanings:
- Thrown in `getConnection()` → log `phase=ACQUIRE`, no valid `Connection` to close/reuse.
- Thrown in `executeQuery()` → log `phase=EXECUTE`, must determine whether the query was successfully cancelled or the connection was closed, and whether the transaction is still valid.
- Thrown in `ResultSet.next()` if the driver applies query timeout to fetch → log `phase=FETCH`, inspect driver and reader path.

**SQLState does not replace phase.** An `SQLTimeoutException` has no dedicated standard SQLState; drivers may use a custom state. Phase helps decide whether to investigate **DB authentication/network/pool** or **SQL execution plan/locks/load**.

### 4.1. Safe Logging

A log structure should contain:
- `operation`: business name or query identifier (not SQL with secrets).
- `phase`: `ACQUIRE`, `EXECUTE`, `FETCH`, `COMMIT`.
- `elapsedMs` and remaining budget.
- Exception class, `getSQLState()` (may be null), `getErrorCode()`.
- Whether a `Connection` was acquired, and connection state if checked legitimately.
- Retry attempt and deadline.
- Idempotency key/request ID if policy allows.
- Pool name/driver version at a level that does not include credentials.

Do not log raw passwords, tokens, database URLs containing secrets, full parameter values containing PII, or SQL containing sensitive literals. With `SQLException.getNextException()`, there may be additional errors to aggregate, but sensitive information must still be redacted.

## 5. SQLState and Exception Subclasses: How to Read Them Properly

`SQLException` provides the methods:
- `getSQLState()`: code per SQLState convention if supplied by the driver, **may be null**.
- `getErrorCode()`: vendor-specific integer, not portable across databases.
- `getNextException()`: a subsequent JDBC exception in the chain.
- `iterator()`: iterates over SQLExceptions and causes per contract.
- `getCause()`: standard underlying cause of Java exceptions.

Common codes:

| SQLState Class Prefix | Common Error Group | Notes |
| --- | --- | --- |
| `08` | Connection exception | May need reconnect; transient vs non-transient depends on subclass/cause |
| `40` | Transaction rollback | Retry **entire transaction** when safe |
| `42` | Syntax/access rule issues | Usually requires fixing SQL/schema/permissions |
| `23` | Integrity constraint violation | Do not blind-retry on unique/FK violations |
| `28` | Invalid authorization specification | Fix credentials/permissions |
| `22` | Data exception | Fix data or binding |
| `HY...` | Common vendor/ODBC-style general codes | Do not assume portability solely from this prefix |

These are **diagnostic heuristics**, not a complete mapping for every driver. JDBC subclasses may be created based on SQLState classes **or vendor-specified conditions**. Some vendors use non-standard SQLStates, especially for network/socket errors.

**Classify by type first, then use SQLState as a hint**:

```java
static boolean connectionStateHint(SQLException e) {
    String s = e.getSQLState();
    return s != null && s.startsWith("08");
}
```

This is an illustrative method. Do not call `e.getSQLState().startsWith("08")` when state can be null; it will cause a `NullPointerException`.

### 5.1. `SQLRecoverableException` Is Not “Retry Immediately on Old Connection”

`SQLRecoverableException` Javadoc requires **recovery steps** before retrying. At a minimum:
- **Close the current connection**.
- **Acquire a new connection**.
- Retry the **entire transaction** (or transaction branch) when policy allows.

Simply catching `SQLRecoverableException` and calling `executeUpdate()` again on the **same `PreparedStatement`** does not follow the recovery contract.

### 5.2. SQLTransient vs SQLNonTransient

`SQLTransientException`: an operation that failed might succeed when retried without changing application functionality. However, that does not guarantee side effects are safe to replay.

`SQLNonTransientException`: retrying the same operation is unlikely to succeed unless the cause is fixed. Examples include SQL syntax errors or wrong credentials.

**Do not oversimplify to** “transient = always retry”, “non-transient = ignore”. You must evaluate operation idempotency, transaction state, deadline, driver guidance, and business correctness.

## 6. Timeout and Transaction: Outcome May Be Unknown

A dangerous point in distributed systems: **a client timeout does not mean the server definitely rolled back all changes**.

Example:
1. App sends `INSERT INTO payments ...`.
2. Server processed it and may have committed the transaction at some point.
3. Client receives no response due to network timeout or cancel race.
4. App automatically re-sends `INSERT` → may create a **double charge/duplicate record**.

Thus there are **two independent questions**:

- **Can the connection/SQL run again?** Determined by transient error, health, and timeout budget.
- **Does replaying preserve business correctness?** Determined by idempotency key, transaction outcome, unique constraints, deduplication, and domain semantics.

A simple read-only `SELECT` is usually easier to retry, **but still not by default** if the query calls a stored procedure/function with side effects, holds critical locks, or depends on a transaction snapshot.

### 6.1. How to Handle Each Case

| Case | Can Retry? | Safe Action |
| --- | --- | --- |
| Login timeout, no connection yet | Usually yes, if transient and deadline remains | Retry connecting with bounds/backoff, check pool/network |
| Query timeout, pure SELECT, replay-safe | Possibly | Rollback if transaction requires, use new statement or appropriate connection, budget/backoff |
| Query timeout, UPDATE/INSERT without idempotency | **Not automatically** | Verify outcome, reconcile by PK/idempotency key |
| `SQLTransientConnectionException` inside transaction | Possibly, but old connection is untrusted | Check state, usually get new connection, retry whole unit if safe |
| `SQLRecoverableException` | After recovery | Close old connection, get new connection, retry **entire transaction/branch** if safe |
| `SQLTransactionRollbackException` | Possibly | Retry **entire transaction** if replay-safe and policy allows |
| `SQLSyntaxErrorException` | Not for the same SQL/config | Fix SQL/schema |
| `SQLNonTransientConnectionException` | Not before fixing cause | Fix endpoint/TLS/auth/config |
| Generic SQLState `08` | Hint only | Investigate type/driver/phase/connection liveness |
| Unknown `SQLException` | Not by default | Log safe diagnostics and stop to avoid cascading errors |

### 6.2. Setting a Retry Budget

A policy can include:
- At most 2–3 attempts for a **replay-safe** operation (numbers are examples, not a JDBC standard).
- Backoff with jitter to avoid causing a “thundering herd”.
- **Absolute deadline** of the request: do not retry if past the deadline.
- Circuit breaker/rate limit when the database is overloaded.
- Idempotency key or unique constraint when sending writes.
- Transaction wrapper retrying **from the beginning**, not just the final method.
- Metrics for attempts, categories, and final outcomes.

Do not allow infinite retries on a request thread. If the connection pool is already exhausted, every retry can make the situation worse.

## 7. Modern Timeout APIs and Precedence Relationships

| API | Target | Unit | What It Controls |
| --- | --- | --- | --- |
| `DriverManager.setLoginTimeout(int)` | DriverManager | seconds | Time to open connection when using DriverManager |
| `DataSource.setLoginTimeout(int)` | DataSource | seconds | Login timeout per datasource contract |
| `Statement.setQueryTimeout(int)` | Statement/PreparedStatement | seconds | Statement execution time |
| `Connection.setNetworkTimeout(Executor,int)` | Connection | milliseconds | Network/database operation limit; expiration can mark connection closed |
| Pool acquisition timeout | Pool implementation | driver/pool-specific | Time waiting to obtain an idle connection |
| Driver socket/connect timeout | Driver implementation | vendor-specific | Network socket connect/read |
| Server-side statement timeout | Database server | vendor-specific | Database-side query cancellation |
| Request deadline | Application/framework | application-defined | Total time for the business operation |

### 7.1. Intentional Ordering of Configurations

Suppose the business request deadline is 10 seconds. An illustrative policy might have:
- Pool acquire budget 1–2 seconds.
- Separate login/network connection budgets.
- Query timeout 3 seconds on the statement.
- Network timeout 6–8 seconds so query cancellation has a chance to work.
- Remaining budget reserved for fetch, mapping, rollback, cleanup, and response.

This is **only a design example**, not a universal formula or a claim that JDBC guarantees an exact wall-clock deadline. On some drivers, timeout granularity/rounding and cancel behavior differ. Do not take multiple independent timeouts and mechanically add their seconds together; an **absolute deadline** on the request helps maintain the total budget.

### 7.2. Does `Statement.cancel()` Replace Query Timeout?

`Statement.cancel()` sends a cancellation request for the statement if supported by the driver. An `SQLTimeoutException` from JDBC query timeout means the driver detected the timeout and **at least attempted to cancel**; it does not mean cancellation completed immediately or that SQL had no side effects. `Statement.cancel()` can be called by the app when a user cancels a request, but you must distinguish **attempted cancel** from **transaction confirmed rolled back**.

### 7.3. Exceptions Thrown by a Pool May Differ in Class

For example, a pool implementing its own acquisition timeout may wrap the cause in an `SQLException` or a pool/framework type. Know the pool library/version in use and log `phase=ACQUIRE`. Do not assume `SQLTimeoutException` always strictly means “slow SQL query”.

## 8. Designing a Safe Classifier

A useful classifier should return at least:
- **Category**: login timeout, query timeout, transient connection, recoverable connection, rollback, syntax error, unknown.
- **Action hint**: bounded retry, replace connection and retry transaction, fix SQL/config, or reconcile.
- **Context**: operation phase and **replaySafe** determined by the business layer.

Do not let the classifier determine side-effect safety from a single exception object alone. An `INSERT` and a `SELECT` can throw the same subclass; retry safety differs.

Pseudocode:

```text
SQLException
    |
    +-- instanceof SQLTimeoutException?
    |      +-- phase=ACQUIRE -> LOGIN_TIMEOUT
    |      +-- phase=EXECUTE -> QUERY_TIMEOUT
    |
    +-- SQLRecoverableException?
    |      -> close old connection, borrow new, retry entire txn if safe
    |
    +-- SQLTransientConnectionException?
    |      -> investigate link; new connection and bounded retry if safe
    |
    +-- SQLNonTransientConnectionException?
    |      -> fix cause, not blind retry
    |
    +-- SQLTransactionRollbackException?
    |      -> retry whole transaction if replay-safe
    |
    +-- SQLSyntaxErrorException?
    |      -> fix SQL/schema
    |
    +-- generic SQLState prefix "08"/"40"?
    |      -> classification HINT only
    |
    +-- otherwise -> inspect and stop
```

In practice, the subclass check order can vary by codebase, but **`SQLTimeoutException` must be handled before a general `SQLTransientException`** so the timeout signal is not lost. `SQLRecoverableException` is not a subclass of `SQLTransientException`; it has its own recovery contract.

## 9. Testing with Mock JDBC Without a Real Database

To build a standalone example, we construct:
- A fake `DataSource` returning a `Connection` or throwing `SQLTimeoutException` in `getConnection`.
- A fake `Connection` returning a `PreparedStatement` and counting `close` calls.
- A fake `PreparedStatement` accepting `setQueryTimeout`, throwing a timeout in `executeQuery`, or returning a `ResultSet` with one row.
- A fake `ResultSet` returning value `7` and supporting `close`.
- A classifier reading exception type, SQLState, phase, and `replaySafe` flag.
- An assertion suite testing both success/failure flows, cleanup, and retry safety.

No `H2`, PostgreSQL, MySQL, or other driver is needed: everything is Java SE `java.sql`, `javax.sql`, and `java.lang.reflect.Proxy`. The mock only supports the methods needed for testing; other methods throw `SQLFeatureNotSupportedException`.

**Note:** The mock generates SQLTimeoutException on demand for the test; it does not measure real elapsed time, does not actually open sockets/cancel SQL, and does not replace integration tests with a real driver/server.

## 10. Complete Java 17+ Program — `JdbcTimeoutDemo.java`

Save the contents below into a **single file** `JdbcTimeoutDemo.java`. The source uses Java 17 `record` and `switch expression`. Verified with `javac --release 17`/OpenJDK 24.

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLNonTransientConnectionException;
import java.sql.SQLRecoverableException;
import java.sql.SQLSyntaxErrorException;
import java.sql.SQLTimeoutException;
import java.sql.SQLTransactionRollbackException;
import java.sql.SQLTransientConnectionException;
import java.sql.SQLTransientException;
import javax.sql.DataSource;

public final class JdbcTimeoutDemo {
    enum Phase { ACQUIRE, EXECUTE }
    record Decision(String category, String action) { }
    static int passed;

    static void check(String label, boolean ok) {
        if (!ok) throw new AssertionError("FAIL " + label);
        System.out.println("PASS " + label);
        passed++;
    }

    static Decision classify(
            SQLException e, Phase phase, boolean replaySafe) {
        if (e instanceof SQLTimeoutException) {
            if (phase == Phase.ACQUIRE) {
                return new Decision(
                        "LOGIN_TIMEOUT", "RECONNECT_WITH_BUDGET");
            }
            return new Decision("QUERY_TIMEOUT",
                    replaySafe ? "RETRY_IF_CONFIRMED_SAFE"
                            : "RECONCILE_BEFORE_RETRY");
        }
        if (e instanceof SQLRecoverableException) {
            return new Decision("RECOVERABLE_CONNECTION",
                    replaySafe ? "NEW_CONNECTION_RETRY_TRANSACTION"
                            : "NEW_CONNECTION_RECONCILE");
        }
        if (e instanceof SQLTransientConnectionException) {
            return new Decision("TRANSIENT_CONNECTION",
                    replaySafe ? "RECONNECT_WITH_BUDGET"
                            : "RECONCILE_BEFORE_RETRY");
        }
        if (e instanceof SQLNonTransientConnectionException) {
            return new Decision(
                    "NONTRANSIENT_CONNECTION", "FIX_CAUSE");
        }
        if (e instanceof SQLTransactionRollbackException) {
            return new Decision("TRANSACTION_ROLLBACK",
                    replaySafe ? "RETRY_ENTIRE_TRANSACTION"
                            : "RECONCILE_BEFORE_RETRY");
        }
        if (e instanceof SQLSyntaxErrorException) {
            return new Decision("SYNTAX_ERROR", "FIX_SQL");
        }

        String state = e.getSQLState();
        if (state != null && state.length() >= 2
                && state.startsWith("08")) {
            return new Decision("SQLSTATE_08_HINT",
                    "INSPECT_CONNECTION_AND_OPERATION");
        }
        if (state != null && state.length() >= 2
                && state.startsWith("40")) {
            return new Decision("SQLSTATE_40_HINT",
                    "INSPECT_TRANSACTION");
        }
        return new Decision("UNKNOWN_SQL", "INSPECT_AND_STOP");
    }

    @SuppressWarnings("unchecked")
    static <T> T proxy(Class<T> api, InvocationHandler h) {
        return (T) Proxy.newProxyInstance(
                JdbcTimeoutDemo.class.getClassLoader(),
                new Class<?>[] { api },
                h);
    }

    static final class MockDb {
        final SQLException acquireFailure;
        final SQLException executeFailure;
        final boolean queryTimeoutSupported;
        int loginTimeout;
        int requestedQueryTimeout = -1;
        int connectionCloseCount;
        int statementCloseCount;
        int resultCloseCount;

        MockDb(
                SQLException acquireFailure,
                SQLException executeFailure,
                boolean queryTimeoutSupported) {
            this.acquireFailure = acquireFailure;
            this.executeFailure = executeFailure;
            this.queryTimeoutSupported = queryTimeoutSupported;
        }

        DataSource dataSource() {
            return proxy(DataSource.class, (p, m, a) -> {
                return switch (m.getName()) {
                    case "setLoginTimeout" -> {
                        loginTimeout = (Integer) a[0];
                        yield null;
                    }
                    case "getLoginTimeout" -> loginTimeout;
                    case "getConnection" -> {
                        if (acquireFailure != null) {
                            throw acquireFailure;
                        }
                        yield connection();
                    }
                    default ->
                            throw new SQLFeatureNotSupportedException(
                                    "Not implemented by mock: "
                                            + m.getName());
                };
            });
        }

        Connection connection() {
            return proxy(Connection.class, new InvocationHandler() {
                boolean closed;

                @Override
                public Object invoke(
                        Object p, Method m, Object[] a)
                        throws SQLException {
                    return switch (m.getName()) {
                        case "close" -> {
                            if (!closed) {
                                closed = true;
                                connectionCloseCount++;
                            }
                            yield null;
                        }
                        case "isClosed" -> closed;
                        default -> {
                            if (closed) {
                                throw new SQLNonTransientConnectionException(
                                        "connection is closed", "08003");
                            }
                            if (m.getName().equals(
                                    "prepareStatement")) {
                                yield statement();
                            }
                            throw new SQLFeatureNotSupportedException(
                                    m.getName());
                        }
                    };
                }
            });
        }

        PreparedStatement statement() {
            return proxy(PreparedStatement.class,
                    new InvocationHandler() {
                boolean closed;
                int seconds;

                @Override
                public Object invoke(
                        Object p, Method m, Object[] a)
                        throws SQLException {
                    return switch (m.getName()) {
                        case "close" -> {
                            if (!closed) {
                                closed = true;
                                statementCloseCount++;
                            }
                            yield null;
                        }
                        case "isClosed" -> closed;
                        default -> {
                            if (closed) {
                                throw new SQLException(
                                        "closed statement");
                            }
                            yield switch (m.getName()) {
                                case "setQueryTimeout" -> {
                                    if (!queryTimeoutSupported) {
                                        throw new SQLFeatureNotSupportedException(
                                                "query timeout unsupported");
                                    }
                                    int n = (Integer) a[0];
                                    if (n < 0) {
                                        throw new SQLException(
                                                "negative timeout");
                                    }
                                    seconds = n;
                                    requestedQueryTimeout = n;
                                    yield null;
                                }
                                case "getQueryTimeout" -> seconds;
                                case "executeQuery" -> {
                                    if (executeFailure != null) {
                                        throw executeFailure;
                                    }
                                    yield result();
                                }
                                default ->
                                        throw new SQLFeatureNotSupportedException(
                                                m.getName());
                            };
                        }
                    };
                }
            });
        }

        ResultSet result() {
            return proxy(ResultSet.class,
                    new InvocationHandler() {
                boolean closed;
                boolean visited;
                boolean onRow;

                @Override
                public Object invoke(
                        Object p, Method m, Object[] a)
                        throws SQLException {
                    return switch (m.getName()) {
                        case "close" -> {
                            if (!closed) {
                                closed = true;
                                resultCloseCount++;
                            }
                            yield null;
                        }
                        case "isClosed" -> closed;
                        default -> {
                            if (closed) {
                                throw new SQLException(
                                        "closed result");
                            }
                            yield switch (m.getName()) {
                                case "next" -> {
                                    onRow = !visited;
                                    visited = true;
                                    yield onRow;
                                }
                                case "getInt" -> {
                                    if (!onRow) {
                                        throw new SQLException("no row");
                                    }
                                    yield 7;
                                }
                                default ->
                                        throw new SQLFeatureNotSupportedException(
                                                m.getName());
                            };
                        }
                    };
                }
            });
        }
    }

    static SQLException runQuery(
            DataSource ds, int timeoutSeconds) {
        try (Connection conn = ds.getConnection();
             PreparedStatement stmt =
                     conn.prepareStatement("SELECT 7")) {
            stmt.setQueryTimeout(timeoutSeconds);

            try (ResultSet rs = stmt.executeQuery()) {
                check("query-row",
                        rs.next() && rs.getInt(1) == 7);
            }
            return null;
        } catch (SQLException failure) {
            return failure;
        }
    }

    public static void main(String[] args) throws Exception {
        SQLTimeoutException login =
                new SQLTimeoutException("login deadline");
        SQLTimeoutException query =
                new SQLTimeoutException("query deadline");

        check("timeout-is-transient",
                login instanceof SQLTransientException);
        check("timeout-no-standard-state",
                login.getSQLState() == null);
        check("login-phase",
                classify(login, Phase.ACQUIRE, true).category()
                        .equals("LOGIN_TIMEOUT"));
        check("login-action",
                classify(login, Phase.ACQUIRE, true).action()
                        .equals("RECONNECT_WITH_BUDGET"));
        check("query-phase",
                classify(query, Phase.EXECUTE, true).category()
                        .equals("QUERY_TIMEOUT"));
        check("safe-query-retry-guarded",
                classify(query, Phase.EXECUTE, true).action()
                        .equals("RETRY_IF_CONFIRMED_SAFE"));
        check("unsafe-query-not-retried-blindly",
                classify(query, Phase.EXECUTE, false).action()
                        .equals("RECONCILE_BEFORE_RETRY"));

        MockDb loginDb = new MockDb(login, null, true);
        DataSource source = loginDb.dataSource();
        source.setLoginTimeout(3);
        check("login-timeout-configured",
                source.getLoginTimeout() == 3);

        SQLException observedLogin = runQuery(source, 2);
        check("login-failure-during-acquire",
                observedLogin instanceof SQLTimeoutException);
        check("no-connection-acquired",
                loginDb.connectionCloseCount == 0);

        MockDb queryDb = new MockDb(null, query, true);
        SQLException observedQuery =
                runQuery(queryDb.dataSource(), 2);
        check("query-failure-during-execute",
                observedQuery instanceof SQLTimeoutException);
        check("query-timeout-configured",
                queryDb.requestedQueryTimeout == 2);
        check("query-resources-closed",
                queryDb.connectionCloseCount == 1
                && queryDb.statementCloseCount == 1);
        check("query-no-row-produced",
                queryDb.resultCloseCount == 0);

        MockDb successDb = new MockDb(null, null, true);
        check("successful-query",
                runQuery(successDb.dataSource(), 2) == null);
        check("successful-resources-closed",
                successDb.connectionCloseCount == 1
                && successDb.statementCloseCount == 1
                && successDb.resultCloseCount == 1);

        MockDb unsupportedDb =
                new MockDb(null, null, false);
        check("unsupported-timeout",
                runQuery(unsupportedDb.dataSource(), 2)
                    instanceof SQLFeatureNotSupportedException);
        check("unsupported-cleanup",
                unsupportedDb.connectionCloseCount == 1
                && unsupportedDb.statementCloseCount == 1);

        SQLTransientConnectionException temporary =
                new SQLTransientConnectionException(
                        "link down", "08006");
        check("transient-connection",
                classify(temporary, Phase.EXECUTE, true).category()
                        .equals("TRANSIENT_CONNECTION"));
        check("transient-unsafe-no-blind-retry",
                classify(temporary, Phase.EXECUTE, false).action()
                        .equals("RECONCILE_BEFORE_RETRY"));

        SQLNonTransientConnectionException badConfig =
                new SQLNonTransientConnectionException(
                        "wrong endpoint", "08001");
        check("nontransient-connection",
                classify(badConfig, Phase.ACQUIRE, true).category()
                        .equals("NONTRANSIENT_CONNECTION"));
        check("nontransient-fix-cause",
                classify(badConfig, Phase.ACQUIRE, true).action()
                        .equals("FIX_CAUSE"));

        SQLRecoverableException recoverable =
                new SQLRecoverableException(
                        "replace connection", "08006");
        check("recoverable-new-connection",
                classify(recoverable, Phase.EXECUTE, true).action()
                        .equals("NEW_CONNECTION_RETRY_TRANSACTION"));
        check("recoverable-unsafe-reconcile",
                classify(recoverable, Phase.EXECUTE, false).action()
                        .equals("NEW_CONNECTION_RECONCILE"));

        SQLTransactionRollbackException rollback =
                new SQLTransactionRollbackException(
                        "serialization", "40001");
        check("rollback-transaction",
                classify(rollback, Phase.EXECUTE, true).action()
                        .equals("RETRY_ENTIRE_TRANSACTION"));
        check("rollback-unsafe",
                classify(rollback, Phase.EXECUTE, false).action()
                        .equals("RECONCILE_BEFORE_RETRY"));

        SQLSyntaxErrorException syntax =
                new SQLSyntaxErrorException(
                        "invalid SQL", "42000");
        check("syntax-fix",
                classify(syntax, Phase.EXECUTE, true).action()
                        .equals("FIX_SQL"));

        SQLException generic08 =
                new SQLException("driver specific", "08S01");
        check("generic-sqlstate08-hint",
                classify(generic08, Phase.EXECUTE, true).category()
                        .equals("SQLSTATE_08_HINT"));

        SQLException generic40 =
                new SQLException("rollback vendor", "40P01");
        check("generic-sqlstate40-hint",
                classify(generic40, Phase.EXECUTE, true).category()
                        .equals("SQLSTATE_40_HINT"));

        check("unknown-sql-requires-inspection",
                classify(new SQLException("unknown"),
                        Phase.EXECUTE, true)
                    .action().equals("INSPECT_AND_STOP"));

        SQLException withNext =
                new SQLException("root", "08001", 23);
        withNext.setNextException(
                new SQLException("detail", "HY000", 44));
        check("diagnostics-next-sql-exception",
                withNext.getNextException().getErrorCode() == 44);
        check("diagnostics-vendor-code",
                withNext.getErrorCode() == 23);

        System.out.println("passed=" + passed);
    }
}
```

### 10.1. Running with JDK 17+

In the folder containing the file:

```bash
javac --release 17 -encoding UTF-8 JdbcTimeoutDemo.java
java JdbcTimeoutDemo
```

Runnable on Linux/macOS or Windows PowerShell if JDK 17+ is in PATH. No need to start a database, install a driver, or set environment variables with credentials.

### 10.2. Verified Exact Stdout

```text
PASS timeout-is-transient
PASS timeout-no-standard-state
PASS login-phase
PASS login-action
PASS query-phase
PASS safe-query-retry-guarded
PASS unsafe-query-not-retried-blindly
PASS login-timeout-configured
PASS login-failure-during-acquire
PASS no-connection-acquired
PASS query-failure-during-execute
PASS query-timeout-configured
PASS query-resources-closed
PASS query-no-row-produced
PASS query-row
PASS successful-query
PASS successful-resources-closed
PASS unsupported-timeout
PASS unsupported-cleanup
PASS transient-connection
PASS transient-unsafe-no-blind-retry
PASS nontransient-connection
PASS nontransient-fix-cause
PASS recoverable-new-connection
PASS recoverable-unsafe-reconcile
PASS rollback-transaction
PASS rollback-unsafe
PASS syntax-fix
PASS generic-sqlstate08-hint
PASS generic-sqlstate40-hint
PASS unknown-sql-requires-inspection
PASS diagnostics-next-sql-exception
PASS diagnostics-vendor-code
passed=33
```

The fixture was compiled with `javac --release 17` and run on OpenJDK 24: **33/33 checks PASS**. The label names and output order above come from the fixture code, not from a real JDBC driver.

### 10.3. Key Parts of the Code

- `Phase.ACQUIRE` vs `Phase.EXECUTE` lets the same `SQLTimeoutException` be classified appropriately by stage.
- `Decision` is a Java `record` holding only a **hint**, without performing automatic retries.
- `replaySafe` is decided by the caller: `false` prevents auto-replaying writes even when the timeout is transient.
- `MockDb` creates dynamic proxies for `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`.
- `source.setLoginTimeout(3)` is recorded by the mock; no socket is opened and no real 3-second wait occurs.
- `stmt.setQueryTimeout(2)` is recorded by the mock; there is no real timer.
- Two timeout events are simulated in **two different methods**: `getConnection` and `executeQuery`.
- `try-with-resources` closes ResultSet/Statement/Connection by ownership, even when execute throws an error.
- `SQLFeatureNotSupportedException` tests the branch where the driver does not support the setter.
- `SQLTransientConnectionException` and `SQLNonTransientConnectionException` test type-based classification.
- `SQLRecoverableException` requires replacing the connection and handling the entire transaction.
- `SQLTransactionRollbackException` requires retrying the entire transaction, not only the last query.
- `SQLException.getSQLState` serves only as a hint for generic errors and does not decide replay by itself.
- `getNextException`/`getErrorCode` illustrate diagnostic metadata.

**Scope of evidence:** The mock does not prove that a current driver implements query cancellation accurately, does not test lock waits on a real database, does not measure deadlines, does not simulate partial commits, and does not claim every pool throws the exact same subclass. Integration tests on a real driver/server/pool are required.

## 11. Realistic Code Pattern with `DataSource`: Keep Phase Clear

A helper for a read-only query (illustrative only; requires datasource/schema):

```java
import java.sql.*;
import javax.sql.DataSource;

static int readAmount(DataSource source, long id)
        throws SQLException {

    final Connection conn;
    try {
        conn = source.getConnection();
    } catch (SQLTimeoutException loginTimeout) {
        // phase=ACQUIRE: no borrowed Connection yet.
        throw loginTimeout;
    }

    try (conn) {
        try (PreparedStatement ps = conn.prepareStatement(
                "SELECT amount FROM orders WHERE id = ?")) {
            ps.setQueryTimeout(3);
            ps.setLong(1, id);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("order not found");
                }
                return rs.getInt(1);
            }
        } catch (SQLTimeoutException queryTimeout) {
            // phase=EXECUTE/FETCH inside try:
            // do not assume conn is broken; still needs transaction policy.
            throw queryTimeout;
        }
    }
}
```

This is a **method snippet**, not standalone, requiring a real `orders` table and `DataSource`. `try (conn)` is Java 9+ syntax when an effectively final variable already holds a value, compatible with `--release 17`.

Why split the two `try/catch` blocks?
- `getConnection` is in its own block → a timeout here is in the **acquisition/login phase**.
- The query block only begins after a connection is granted → easier to distinguish the **execution/fetch phase**.
- `Connection` is closed when finished, without accidentally trying to close a connection that was never granted.
- Timeout and SQLState propagate up to the orchestration layer for retry/metrics decisions; exceptions are not swallowed.

**Pitfall with this snippet:** `ps.setQueryTimeout(3)` only limits the statement; it does not govern the total duration of `rs.next()` on all drivers. If you need to distinguish `EXECUTE` and `FETCH` precisely, place separate catches around each method call rather than one catch covering the whole block.

### 11.1. A Classifier Helper for Real Systems

You can catch specific types in order:

```java
try {
    // JDBC call with known phase and replay policy.
} catch (SQLTimeoutException timeout) {
    // Handle login/query based on phase.
} catch (SQLRecoverableException recoverable) {
    // Close old connection, acquire new, retry entire txn if safe.
} catch (SQLTransientConnectionException transientConnection) {
    // Investigate/replace connection, bounded retry if safe.
} catch (SQLNonTransientConnectionException permanentConnection) {
    // Fix root cause, no blind retry.
} catch (SQLTransactionRollbackException rollback) {
    // Entire-transaction retry when replay-safe.
} catch (SQLException other) {
    // Read SQLState, vendor code, chained exceptions.
}
```

This is **Java pseudocode** because the `try` block contains a placeholder comment and makes no DB calls; it must be placed inside actual methods and handler bodies. `SQLTimeoutException` must not be swallowed by a general `catch (SQLTransientException)` before it; if you catch the superclass first, the subclass-specific catch can become unreachable.

### 11.2. `getConnection` Failures Differ from Query Failures

A query may time out because of:
- Missing appropriate index, poor execution plan.
- Database lock wait/deadlock.
- CPU/I/O overload on the system.
- Too much data and slow server.
- Statement timeout set too low relative to SLO.

A connection acquisition may time out because of:
- Pool exhausted of logical connections or connection leaks.
- Database out of slots, overloaded, or restarting.
- Slow network firewall/TLS handshake.
- Unstable DNS/endpoint.
- Slow credentials/auth server.
- Inappropriate driver connect/socket settings.

Do not solve **pool exhaustion** by increasing `Statement.setQueryTimeout`; likewise, do not solve a **slow SQL plan** merely by increasing pool size. Observe the right phase and metrics.

## 12. A “Timeout” Event Does Not Reveal Connection Health by Itself

After a query timeout, several outcomes are possible:
- The statement was cancelled, and the connection remains usable.
- The transaction was marked aborted and requires rollback, depending on the database.
- The driver could not cancel due to a network error; the connection is unusable.
- The network timeout already closed the connection.
- The server-side operation is still continuing or already produced side effects, depending on timing/semantics.

Therefore, **do not** design by default:

```java
catch (SQLTimeoutException ex) {
    // Wrong: always assuming connection is healthy and retrying the same statement.
    statement.executeUpdate();
}
```

Nor should you always treat a query timeout as a lost connection and destroy the entire pool. With a pooled connection, **close the borrowed logical handle** via try-with-resources; the pool is responsible for discarding an unhealthy underlying physical connection if it has an appropriate detection mechanism.

### Does `Connection.isValid(int seconds)` Solve Everything?

`Connection.isValid(timeout)` checks the connection via the JDBC driver; it can be used to check liveness when needed and permitted by contract. However:
- It does not verify whether the transaction committed or rolled back.
- It does not determine whether an INSERT had side effects before timing out.
- It does not replace query timeout or network timeout.
- It incurs an extra roundtrip/driver operation.
- The pool may already have its own health-check and use `isValid` internally.

Use `isValid` only when appropriate for your architecture, and do not add redundant checks on every query if the pool already manages health.

## 13. Retry at the Transaction Boundary, Not Scattered Across DAO Methods

In a transactional app, an operation may consist of:

```text
BEGIN
   UPDATE inventory
   INSERT order
   INSERT audit event
COMMIT
```

If the database aborts the transaction after a statement timeout/serialization conflict, retrying only `INSERT audit event` **cannot** restore the correctness of the entire unit. Even if the statement could execute again, the transaction still needs a new boundary.

A practical strategy:
1. The orchestration layer identifies a **replay-safe business operation**.
2. Catch transient/recoverable/rollback errors by type and context.
3. Ensure the old transaction is rolled back/closed per policy (or reconcile unknown outcomes).
4. **Acquire a new connection** when the connection is broken or per the `SQLRecoverableException` contract.
5. Run the **entire transaction** again within the deadline and max-attempt budget.
6. If a write has an uncertain outcome, use an **idempotency key/unique constraint** or read status before retrying.
7. Do not hammer an overloaded server with continuous retries; use backoff/jitter/circuit breaker.

**Note:** Some transaction managers (Spring, Jakarta Transactions, JTA, etc.) already own commit/rollback and transaction propagation. Do not manually call `conn.commit()` in a helper if a framework manages the transaction.

### 13.1. Idempotency Keys for Writes

For example, an application receives a payment request with a unique `paymentRequestId`:
- The DB has a unique constraint on the request ID.
- All attempts processing the same request use the same idempotency key.
- When a timeout leaves the outcome unknown, the application queries state by request ID and decides whether to return the existing result or perform the remaining work.
- No double charge or duplicate order occurs merely because the client timed out.

This is a **system pattern**, not a JDBC method. `SQLTimeoutException` only states that a timeout occurred in JDBC; business safety must be managed by the application.

### 13.2. Setting Max Attempts and Absolute Deadline

Do not use:

```java
while (true) {
    try {
        performDatabaseWrite();
        break;
    } catch (SQLTimeoutException e) {
        // Wrong: infinite retry, no side-effect check.
    }
}
```

This is an **illustrative anti-pattern**, not standalone due to the placeholder method. Production retries should be bounded, use backoff/jitter, and obey a request deadline. Retry budgets have no single standard JDBC value; configure them according to real workload.

## 14. Diagnostic Chain and Error Handling

An `SQLException` can be chained to other SQLExceptions:

```java
SQLException root = new SQLException(
        "connection failed", "08001", 23);
root.setNextException(
        new SQLException("detail", "HY000", 44));

System.out.println(root.getSQLState()); // 08001
System.out.println(root.getErrorCode()); // 23
System.out.println(
        root.getNextException().getErrorCode()); // 44
```

This is an illustrative snippet; the output is determined by the constructor calls themselves. The codes `23` and `44` here **are not error codes of a specific vendor**.

In a real handler:
- Record class name, SQLState, vendor code, phase.
- Read the exception chain and root cause (such as `SocketTimeoutException` inside `getCause()` if wrapped by the driver).
- Use `getNextException()` to see additional errors, while guarding against long multi-part chains and not logging secrets.
- Do not rely solely on `e.getMessage()` for classification, because messages can change across driver versions, locales, or SQL.
- If the error is a generic `SQLException` with SQLState `08...`, treat it as a **hint of a connection issue**, without automatically labeling it recoverable or replay-safe.
- When retrying, log the attempt number and final outcome; do not log each error as a separate noisy alert.

### 14.1. `SQLException` from `close` May Be Suppressed

In `try-with-resources`, if the body throws `SQLException` and closing also throws an exception, the close error usually appears in `getSuppressed()`. Do not log only the root message and lose cleanup errors. Before replacing a connection, check pool/driver handling and do not try to reuse a resource that failed to close.

`SQLWarning` is a separate branch for warnings (typically not causing `executeQuery` to throw immediately). Do not confuse warnings with fatal timeouts; use `getWarnings()` when truly needed.

## 15. Integrating with a Connection Pool

Each pool has its own configuration. For example, with HikariCP or an application server pool, you may encounter three sets of timeouts:
1. Pool acquisition timeout — waiting for a borrowed handle.
2. Driver login/connect/socket timeouts — network setup and login.
3. JDBC statement query timeout — SQL execution.

A system might set pool acquire to 2 seconds, driver login to 5 seconds, and query timeout to 3 seconds, but these numbers **do not automatically form a 10-second absolute request deadline**. Each step may involve retries, queueing, and cleanup overhead.

### 15.1. Pool Metrics to Monitor

- Active connections, idle connections.
- Threads waiting on the pool, borrow wait time.
- Connection creation errors/login timeouts.
- Query latency histograms (p50/p95/p99).
- Number of `SQLTimeoutException`s per phase.
- Connection reset/broken counts.
- SQLState class `08` and rollback errors class `40`.
- Retry rate, rejected retries, deadline exceeded.
- Database server-side wait events/locks/query plans.

Do not blame every query timeout on a “dead” database. The database may be healthy while an overly expensive query plan or long-held application connections cause pool congestion.

### 15.2. Close and the Pool

`try (Connection c = dataSource.getConnection())` is very important:
- The caller owns the **borrowed logical handle**.
- `close()` usually returns the handle to the pool.
- The pool is responsible for determining whether the underlying connection is healthy and should be recycled.
- Do not call physical driver `connection.close()` directly outside the pool's authority.
- If `SQLRecoverableException` occurs, do not retry on the same failed handle; let the pool handle closing and creating/borrowing a new connection.

## 16. Integration Testing on Real Driver/Database

The Java fixture in section 10 shows that the classifier works with intentionally constructed exceptions. To confirm JDBC behavior in production, test against the **exact database/driver/pool versions**.

| Test Group | How to Reproduce | What to Verify |
| --- | --- | --- |
| Acquisition timeout | DB unresponsive/slow login or pool exhausted | Exception class, phase=ACQUIRE, elapsed, cleanup |
| Query timeout | Query execution/lock exceeds query timeout | `SQLTimeoutException` or actual vendor mapping |
| Query cancel | Query cancelled on timeout | Whether statement/connection remain usable |
| Network timeout | Simulate hung network/partition with test tool | Connection marked closed by driver, not reused |
| Pool acquire timeout | No idle/available connections left | Pool-specific error mapping, wait time |
| Driver login timeout | Configure `DataSource.setLoginTimeout` | Whether actually supported by driver/pool |
| Timeout zero | `setQueryTimeout(0)` | No query limit from this setting |
| Timeout negative | `setQueryTimeout(-1)` | Reports SQLException |
| Unsupported setter | Driver does not support timeout | Do not silently assume timeout is protected |
| Fetch timeout | Slow ResultSet reading | Whether driver applies timeout to `next` |
| Batch timeout | Slow `executeBatch` | Whether timeout applies per item or entire batch per vendor |
| Lost connection | Kill server/socket | Exception class/SQLState, transaction state |
| Recoverable exception | Simulate transient network/session failure | Close old, acquire new, retry whole txn if safe |
| Serialization failure | Two competing transactions | Rollback/retry entire transaction |
| SQL syntax error | Syntactically invalid query | No blind auto-retry |
| Ambiguous write outcome | Timeout right after write/commit | Idempotency/reconcile, no double write |
| Cleanup exception | Driver close fails | Suppressed errors are not lost |
| Deadline stress | Many concurrent requests | Retry budget does not stretch past SLO |
| Driver upgrade | Upgrade driver/JDK | No regression in error mappings/timeout support |

**Do not use SQL `SELECT pg_sleep(...)` as a universal default:** that is PostgreSQL-specific. Oracle, MySQL, and SQL Server have different ways to simulate delays/locks; consult the exact vendor documentation. The test suite should create scenarios in a test environment without congesting the production database.

## 17. Common Mistakes

**Mistake 1 — Catching `SQLTimeoutException` and concluding the connection was lost.**  
Wrong. It could be a login timeout **or** a query timeout; phase and network context are needed.

**Mistake 2 — Catching `SQLTimeoutException` and immediately retrying an `UPDATE`.**  
Unsafe if the outcome is unknown; use idempotency/reconcile and transaction policy.

**Mistake 3 — Assuming `SQLTimeoutException` always has SQLState `HYT00` or `08xxx`.**  
Java SE states the exception has no dedicated standard SQLState; drivers may or may not supply one.

**Mistake 4 — Treating every `SQLTransientException` as automatic retry.**  
Transient does not guarantee replay-safe side effects, transaction liveness, or remaining deadline.

**Mistake 5 — Retrying `SQLRecoverableException` on the same Connection.**  
Violates the recovery contract. At a minimum, close the old and acquire a new connection; retry the **entire transaction** when safe.

**Mistake 6 — Retrying only the last SQL statement after `SQLTransactionRollbackException`.**  
Wrong if the entire transaction rolled back. Retry the entire unit of work per policy.

**Mistake 7 — Treating `SQLNonTransientConnectionException` as an error fixable by a retry loop.**  
Usually requires fixing the endpoint/auth/TLS/config root cause.

**Mistake 8 — Relying solely on `SQLException.getMessage()`.**  
Messages change by driver/version. Use type + phase + state + vendor code.

**Mistake 9 — Not checking SQLState for null.**  
`getSQLState()` can be null; calling `startsWith` directly causes NPE.

**Mistake 10 — Using `Statement.setQueryTimeout` to limit time waiting for a connection from the pool.**  
Wrong phase. Query timeout applies to statement execution; pools have their own acquire timeout.

**Mistake 11 — Using `DataSource.setLoginTimeout` to limit SQL execution.**  
Wrong. It limits login/acquisition per datasource, not replacing `setQueryTimeout`.

**Mistake 12 — Confusing seconds and milliseconds.**  
`setLoginTimeout` and `setQueryTimeout` use seconds; `setNetworkTimeout` uses milliseconds.

**Mistake 13 — Thinking `setQueryTimeout(0)` cancels the query immediately.**  
No. `0` means no query timeout limit from that setting.

**Mistake 14 — Thinking `setQueryTimeout` is guaranteed to apply to every `ResultSet.next()`.**  
Vendor-specific. Javadoc specifies a minimum only for execute methods.

**Mistake 15 — Expecting batch timeout to always apply per statement.**  
JDBC Javadoc states batch timeout semantics are implementation-defined.

**Mistake 16 — Thinking “at least attempted cancel” means the server definitely rolled back.**  
No. DB transaction/outcome must be verified; cancellation may be delayed or fail.

**Mistake 17 — Treating network timeout and query timeout as the same thing.**  
Network timeout can close the connection; if a query timeout is cancelled successfully, the connection may remain usable.

**Mistake 18 — Reusing an old connection after a network timeout.**  
If the driver marked it closed, the connection is unusable; close the borrowed handle and acquire a new one.

**Mistake 19 — Failing to distinguish pool acquire timeout from driver login timeout.**  
Both can surface in `getConnection`, yet come from different mechanisms.

**Mistake 20 — Increasing pool size when the root cause is a slow SQL plan.**  
Does not solve the query bottleneck and sometimes increases database load.

**Mistake 21 — Raising query timeout indefinitely during lock contention.**  
Can exhaust the request queue/pool and prolong the incident. Measure wait events/plans first.

**Mistake 22 — Failing to close PreparedStatement/ResultSet/Connection on timeout.**  
Use try-with-resources, especially for failed executions.

**Mistake 23 — Losing `getNextException` and suppressed cleanup errors.**  
Can hide root causes/driver errors. Record sufficient metadata and redact secrets.

**Mistake 24 — Unit testing only fake exceptions and assuming the production driver behaves the same.**  
Mocks do not perform networking/cancellation. Integration-test vendor-specific JDBC/pool/server behavior.

**Mistake 25 — Logging SQL with passwords/PII to analyze errors.**  
Unnecessary and risky; log query identifiers, phase, and safe metadata.

**Mistake 26 — Infinite retries when the database is already overloaded.**  
Set max attempts, backoff, jitter, deadline, and circuit breaker.

**Mistake 27 — Failing to verify write outcome when the connection drops right after commit.**  
It may have committed even though the client received no response. Reconcile/use idempotency before retrying.

## 18. Self-Check Questions

**1. Which class does `SQLTimeoutException` directly inherit from?**  
`SQLTransientException`, which inherits from `SQLException`.

**2. Does `SQLTimeoutException` have its own standard SQLState?**  
No. Java SE Javadoc states this exception does not correspond to a standard SQLState.

**3. Does the same `SQLTimeoutException` occurring in `getConnection` and `executeQuery` mean the same thing?**  
No. One is the login/acquisition phase, the other is the statement execution phase.

**4. What is the standard JDBC method to configure query timeout?**  
`Statement.setQueryTimeout(int seconds)`, inherited by `PreparedStatement`.

**5. What does `setQueryTimeout(0)` mean?**  
No query timeout limit from this setting.

**6. Which methods does JDBC require query timeout to apply to?**  
`execute`, `executeQuery`, `executeUpdate`.

**7. Is query timeout required to apply to all ResultSet methods?**  
No. It depends on the driver vendor implementation.

**8. Does query timeout guarantee the SQL server has rolled back data?**  
No. Driver attempting to cancel does not mean confirmed rollback or side-effect-free.

**9. What unit does `DataSource.setLoginTimeout` use?**  
Seconds.

**10. What unit does `Connection.setNetworkTimeout` use?**  
Milliseconds, and it requires a valid `Executor`.

**11. What can happen if the network timeout expires before the query timeout?**  
The driver marks the connection closed; both statement and connection become unusable per the JDBC contract.

**12. At a minimum, what must be done when encountering `SQLRecoverableException`?**  
Close the old connection, acquire a new connection; retry the entire transaction if safe.

**13. After `SQLTransactionRollbackException`, should only the last SQL statement be re-issued?**  
No. Consider retrying the entire transaction/branch.

**14. What does SQLState starting with `08` typically suggest?**  
Connection error class, though subclass/driver/phase must still be checked.

**15. Why can't every `INSERT` be automatically retried after a timeout?**  
The client does not know for certain whether the server committed; there is a risk of duplicate writes.

**16. If `getSQLState()` returns null, what must a classifier do?**  
Check for null and use exception class, phase, cause, and vendor diagnostics.

**17. If the database pool is exhausted of connections, will increasing query timeout fix the root cause?**  
No. You must observe pool waits/connection leaks, query latency, and workload.

**18. Why does a pure Java example with 33 PASS not prove a PostgreSQL/Oracle driver will throw the same subclass?**  
The fixture creates exceptions via mocks and does not run real network/database/driver code.

## 19. Official Documentation and Update Recommendations

- [Oracle Java SE 26 — `SQLTimeoutException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTimeoutException.html): inheritance from `SQLTransientException`, timeout sources, and no dedicated standard SQLState.
- [Oracle Java SE 26 — `Statement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Statement.html): `setQueryTimeout`, `getQueryTimeout`, `cancel`, applies to execute methods and vendor-dependent batch/ResultSet.
- [Oracle Java SE 26 — `PreparedStatement`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/PreparedStatement.html): executeQuery/executeUpdate, `SQLTimeoutException` when driver detects timeout and attempts cancel.
- [Oracle Java SE 26 — `DataSource`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/javax/sql/DataSource.html): `setLoginTimeout/getLoginTimeout` and connection acquisition.
- [Oracle Java SE 26 — `DriverManager`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/DriverManager.html): `setLoginTimeout` and timeout in `getConnection`.
- [Oracle Java SE 26 — `Connection`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/Connection.html): `setNetworkTimeout`, `isValid`, `close`, query/network timeout ordering, and transaction semantics.
- [Oracle Java SE 26 — `SQLException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, next exception, iterator.
- [Oracle Java SE 26 — `SQLTransientConnectionException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransientConnectionException.html): transient connection errors.
- [Oracle Java SE 26 — `SQLNonTransientConnectionException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLNonTransientConnectionException.html): connection errors that cannot be resolved simply by retrying without fixing the cause.
- [Oracle Java SE 26 — `SQLRecoverableException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLRecoverableException.html): recovery steps and new connection/entire-transaction retry requirements.
- [Oracle Java SE 26 — `SQLTransactionRollbackException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLTransactionRollbackException.html): transaction rollback errors.
- [Oracle Java SE 26 — `SQLSyntaxErrorException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.sql/java/sql/SQLSyntaxErrorException.html): syntax/access rule errors.

**Remember:** `SQLTimeoutException` states that **a JDBC time limit has expired**; it **does not by itself tell you** whether the time expired at login or query, whether the connection is still healthy, or whether a write already occurred. Distinguish **phase + exception subclass + SQLState/vendor diagnostics**, then choose the right resource closing, recovery, and retry approach based on **transaction outcome, idempotency, and deadline**. For real systems, test the exact JDBC driver, database, and connection pool before enabling automatic retries.
