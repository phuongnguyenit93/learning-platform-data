# JDBC in Java: closeOnCompletion and ResultSet Lifecycles

## 1. Lesson Goals

In JDBC, queries typically create a chain of related resources:

```text
Connection
    |
    +-- Statement / PreparedStatement / CallableStatement
              |
              +-- ResultSet (one or more dependent results)
```

A question that determines application correctness and resource usage is: **When a `ResultSet` closes, which `Statement` must close, and who is responsible?**

The lesson **"closeOnCompletion and ResultSet Lifecycles"** belongs to the **JDBC** topic, focusing on APIs introduced in **Java 7 (JDBC 4.1)** that remain valid in **Java 17+**. You need to understand:

- By default, `ResultSet.close()` closes the result set itself; it **does not automatically close the statement** that created it.
- `Statement.close()` closes the statement and any open dependent result sets.
- `Statement.closeOnCompletion()` requests that the statement **close itself once all dependent ResultSets have closed**; this method **does not close immediately** and **does not automatically close the Connection**.
- `Statement.isCloseOnCompletion()` reflects the **configuration**, unlike `Statement.isClosed()` which reflects the **closed state**.
- `closeOnCompletion` applies to **currently open result sets** and result sets created in subsequent executions; calling it multiple times does not toggle it off.
- If an execution **produces no ResultSet**, `closeOnCompletion` alone **has no effect**.
- Re-executing a statement or calling `getMoreResults()` can **implicitly close the current ResultSet**.
- When multiple dependent ResultSets exist, check `KEEP_CURRENT_RESULT` and driver support limits.
- `try-with-resources` remains the most verifiable resource management choice; `closeOnCompletion` does not replace it on all error paths.

The examples use **two kinds of code**: a self-running Java 17+ demo using an *in-memory test double* to illustrate lifecycles, and a real JDBC example that is **compiled** yet requires a driver, database, and credentials to run. Distinguish the two clearly; do not use a self-built model to claim compliance for every driver.

## 2. Distinguishing Three Resource Closing Levels

### 2.1. `Connection`

`Connection` provides the SQL execution environment, transaction state, and the ability to create `Statement`s. Its lifecycle is independent of individual statements. An application may own the connection directly or obtain it from a pool.

In a pool, `Connection.close()` on the logical handle usually means **returning to the pool**, not necessarily closing the physical database socket. `closeOnCompletion()` belongs solely to the statement and does not alter this ownership.

### 2.2. `Statement`

`Statement` executes SQL and retrieves associated results. In Java:
- `Statement` is usually used for fixed SQL without untrusted parameters.
- `PreparedStatement` binds parameters; suitable for external input to prevent SQL injection in values.
- `CallableStatement` invokes stored procedures, which may produce both result sets and update counts.

`PreparedStatement` and `CallableStatement` **extend `Statement`**, thus inheriting `closeOnCompletion` and `isCloseOnCompletion`. Calling `stmt.close()` closes/invalidates `ResultSet`s created by that statement per contract. Vendors may also manage server-side cursors/caches; never skip `close()` relying on JDBC objects being garbage collected.

### 2.3. `ResultSet`

`ResultSet` is a cursor; initially positioned **before the first row**, `next()` advances to the next row and returns a boolean. `ResultSet.close()` releases the result set's resources; `isClosed()` indicates whether the result was closed explicitly or automatically. A loop `while (rs.next())` running until `false` **is not a `close` call**.

A result set can be closed:
1. Explicitly via `rs.close()` / `try-with-resources`.
2. Implicitly when the statement that created it is closed.
3. Implicitly when the statement is re-executed.
4. Implicitly when the statement is used to retrieve the next result in a multi-part result sequence, per `getMoreResults` mode.

With `closeOnCompletion`, these ResultSet close events can also affect the **statement's** lifecycle, so avoid continuing to use a statement after its last dependent ResultSet closes.

## 3. Contract of `closeOnCompletion` in Java SE 17

### 3.1. Signatures

```java
void closeOnCompletion() throws SQLException;
boolean isCloseOnCompletion() throws SQLException;
boolean isClosed() throws SQLException;
```

These methods belong to `java.sql.Statement`.

**`closeOnCompletion()`** enables closing the statement **when all dependent ResultSets are closed**. It is a setting on a specific statement, not an immediate `close()` command when called.

**`isCloseOnCompletion()`** returns `true` when this mode has been enabled for a statement that is still open.

**`isClosed()`** returns `true` if the statement closed via explicit `close` or auto-close; it can be used to verify after the last ResultSet closes.

Per the Javadoc, `closeOnCompletion`/`isCloseOnCompletion` may throw `SQLException` if the statement is already closed. Therefore, do not call `isCloseOnCompletion()` after a statement auto-closes to "check if it closed"; use `isClosed()`.

### 3.2. Calling Twice Does Not Toggle On/Off

```java
statement.closeOnCompletion();
statement.closeOnCompletion();
boolean enabled = statement.isCloseOnCompletion(); // true if still open
```

This option has **no toggle-off counterpart** in the API. If you want a statement without auto-close, create another statement or choose an appropriate scope/resource policy from the start.

### 3.3. Applies to Already-Open ResultSets

```java
Statement stmt = connection.createStatement();
ResultSet rs = stmt.executeQuery("SELECT id FROM orders");
stmt.closeOnCompletion();
rs.close(); // If this is the last dependent result, stmt will close itself.
```

This is a snippet in a method with a valid `connection` and schema. Java SE 17 documentation specifically states that calling `closeOnCompletion` applies to **subsequent executions** and **currently open dependent result sets**. You do not need to wait for the next query for the setting to take effect.

### 3.4. Without a ResultSet, It Has No Effect

The Javadoc also notes: if a statement execution **does not produce any result sets**, `closeOnCompletion` **has no effect**. For example, calling only `executeUpdate()` producing an update count cannot rely on this policy to close the statement after the update.

### 3.5. Does Not Mean the Connection Closes Too

`Statement.closeOnCompletion()` never calls `Connection.close()`. If the connection belongs to the method, use an outer scope. If the connection belongs to a pool/transaction manager, return it properly per the framework's API. Never equate "statement closed" with "database transaction committed".

## 4. Illustrative State Table

| Action | ResultSet | Statement | Connection |
| --- | --- | --- | --- |
| Create `stmt` | None yet | Open | Open |
| `stmt.closeOnCompletion()` | None yet | **Open, policy enabled** | Open |
| `stmt.executeQuery(...)` | Open | Open | Open |
| Exhaust `rs.next()` | Usually still needs close | Not guaranteed closed | Open |
| `rs.close()` when **policy not enabled** | Closed | Usually still open | Open |
| `rs.close()` when **policy enabled** and no dependent results remain | Closed | **Auto-closed** | Open |
| Another dependent ResultSet still open | One closed | **Still open** | Open |
| `stmt.close()` | Dependent results closed | Closed | Not auto-closed |
| `executeUpdate()` without ResultSet | None | Not auto-closed by policy | Open |
| `connection.close()` | Unusable from that connection | Statements no longer usable | Closed/logically returned |

This table reflects the API contract and a flow with proper ownership. When stored procedures, generated keys, or interleaved results are involved, closing order and continued method validity must be verified on the real driver.

### 4.1. Reading All Rows Is Not Equivalent to `rs.close()`

```java
ResultSet rs = stmt.executeQuery("SELECT id FROM orders");
while (rs.next()) {
    // Read rows.
}
// Here you must still close rs even though no rows remain.
rs.close();
```

Do not treat `rs.next()==false` as proof that the server cursor has been released.

### 4.2. Calling `rs.close()` Before Reading All Rows Is Allowed

You do not need to read every row before calling `close()`. If only the first row is needed or you decide to stop early, closing the ResultSet immediately releases resources earlier. On a statement with `closeOnCompletion` enabled, closing the last ResultSet early can also cause the statement to auto-close.

## 5. Without `closeOnCompletion`: Normal Flow

```java
try (Statement stmt = connection.createStatement()) {
    try (ResultSet rs = stmt.executeQuery("SELECT id FROM orders")) {
        while (rs.next()) {
            long id = rs.getLong(1);
            // Use the read value.
        }
    }
    // rs is closed, while stmt remains open in this scope.
}
// stmt closes when exiting the outer try.
```

This snippet requires an `orders` table and an open `connection`. It shows:
- **Closing `ResultSet`** only closes the cursor.
- **Closing `Statement`** happens in the outer try; without the policy enabled, the statement does not auto-close when `rs` closes.
- Separating scopes clearly helps reviewers see when resources remain alive.

If a statement is designed to run multiple sequential queries, the usual flow **does not enable `closeOnCompletion`** and ensures each ResultSet closes before reusing the statement. If two ResultSets must be open concurrently for two independent queries, typically create **two separate statements**, rather than keeping an old query's ResultSet and re-executing the same statement.

## 6. With `closeOnCompletion`: Auto-Closing Statement When Last ResultSet Closes

```java
Statement stmt = connection.createStatement();
try {
    stmt.closeOnCompletion();
    try (ResultSet rs = stmt.executeQuery("SELECT id FROM orders")) {
        while (rs.next()) {
            long id = rs.getLong(1);
        }
    }
    if (!stmt.isClosed()) {
        throw new IllegalStateException("Expected auto-close");
    }
} finally {
    stmt.close(); // No-op if already auto-closed.
}
```

This snippet is inside a method with a valid connection and SQL. **Keeping `finally` is intentional:** if `executeQuery` fails before creating a ResultSet, or if the driver does not support the feature, there is no dependent ResultSet to trigger auto-close. `Statement.close()` on an already-closed statement is a no-op per Javadoc.

### 6.1. When Should This Option Be Used?

Use it when the flow means "the Statement stays open until all ResultSets it spawned have been processed and closed" and ownership is clearly defined.

However, if both statement and result set are owned by the same method, **standard nested try-with-resources is already enough**, easier to verify, and less surprising. `closeOnCompletion` is a supplemental mechanism, not something every JDBC method must call.

### 6.2. When Should It Not Be Used?

Avoid enabling it when code needs to **continue reusing the Statement after all Results close**. The statement may auto-close before the next processing iteration runs, leading to `SQLException`. Create a new Statement per query scope or actively manage the statement throughout the method instead of enabling auto-close.

### 6.3. No Effect on Pure Update-Count DML

```java
Statement stmt = connection.createStatement();
try {
    stmt.closeOnCompletion();
    int count = stmt.executeUpdate(
        "UPDATE orders SET archived = TRUE WHERE id = 10");
    // No ResultSet => policy does not auto-close stmt.
} finally {
    stmt.close();
}
```

Schema-dependent, with no fixed stdout. `finally`/try-with-resources is required to close it.

## 7. Implicit Closing on Re-Execution or Getting Next Results

Java SE 17 `ResultSet` Javadoc states that a ResultSet is automatically closed when the `Statement` that generated it **is closed**, **is re-executed**, or **is used to retrieve the next result from a sequence of multiple results**.

### 7.1. Re-Executing the Same Statement

```java
ResultSet first = stmt.executeQuery("SELECT id FROM orders");
ResultSet second = stmt.executeQuery("SELECT id FROM users");
// first has been implicitly closed by re-execution.
```

This is a **counter-example** if code still intends to read `first`. By default, a Statement has only one open current ResultSet. If you need to interleave two query results, create two Statements or read/map the first result before running the second.

When `closeOnCompletion` is enabled, implicitly closing a result via re-execution might cause the statement to auto-close; do not write logic relying on reusing the statement in that case.

### 7.2. Parameterless `getMoreResults()`

`stmt.getMoreResults()` moves to the next result and by default **closes the current ResultSet**. Therefore, after calling it, the current result object may no longer be usable. `getMoreResults()==false` can mean the next result is an **update count**, not necessarily that all results are exhausted.

Normally, the result sequence ends when:
- `getMoreResults() == false` **and**
- `getUpdateCount() == -1`.

If `closeOnCompletion` auto-closes the statement as the last ResultSet closes, code must not continue calling `getMoreResults` on the closed statement. With stored procedures returning multiple result types, design the protocol per DBMS/driver; sometimes **not enabling closeOnCompletion** and closing the statement after traversing everything is simpler.

### 7.3. `getMoreResults(int)` and the Three Flags

| Call | Meaning |
| --- | --- |
| `getMoreResults()` | Moves to next result, closing current result |
| `getMoreResults(Statement.CLOSE_CURRENT_RESULT)` | Closes current result |
| `getMoreResults(Statement.KEEP_CURRENT_RESULT)` | Keeps current ResultSet open when advancing (if supported by driver) |
| `getMoreResults(Statement.CLOSE_ALL_RESULTS)` | Closes Results previously kept open per contract |

Do not assume all three modes are supported on every driver. `DatabaseMetaData.supportsMultipleOpenResults()` helps check capability. If unsupported and you call `KEEP_CURRENT_RESULT` / `CLOSE_ALL_RESULTS`, the driver may throw `SQLFeatureNotSupportedException`.

### 7.4. "All Dependent ResultSets" with Multiple Results

```text
Statement S: closeOnCompletion enabled
  |
  +-- ResultSet R1: OPEN
  |
  +-- ResultSet R2: OPEN (kept via KEEP_CURRENT_RESULT)

close(R1) => S remains OPEN (R2 still open)
close(R2) => S CLOSED
Connection remains OPEN
```

This is a **model applicable only when the driver supports multiple open results**. You cannot assume two result sets remain open simultaneously without checking driver capabilities.

## 8. `PreparedStatement`, `CallableStatement`, and Generated Keys

### 8.1. PreparedStatement Also Has This API

`PreparedStatement extends Statement`, so you can use:

```java
try (PreparedStatement ps = connection.prepareStatement(
         "SELECT id, name FROM users WHERE id = ?")) {
    ps.setLong(1, requestedId);
    ps.closeOnCompletion();

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            String name = rs.getString("name");
        }
    }
}
```

This snippet depends on the `users` table, `connection`, and `requestedId` being defined. Use **bind parameters** for untrusted input; close-on-completion **does not prevent SQL injection**.

### 8.2. CallableStatement Can Have Multiple Results

Stored procedures can return ResultSets, update counts, and out parameters in a DBMS-dependent sequence. `closeOnCompletion` is inherited, but be careful: once the final dependent ResultSet closes, the statement may already be closed, so do not try to read more information from the statement afterward. Build an ordered workflow for fetching parameters/results and explicit cleanup per driver specification.

### 8.3. `getGeneratedKeys()` Returns a ResultSet

When using `Statement.RETURN_GENERATED_KEYS`, JDBC's `getGeneratedKeys()` returns a ResultSet. Close it explicitly:

```java
try (PreparedStatement ps = connection.prepareStatement(
         "INSERT INTO users(name) VALUES (?)",
         Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, "Alice");
    ps.executeUpdate();

    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (keys.next()) {
            long id = keys.getLong(1);
        }
    }
}
```

SQL dialect, auto-generated key setup, and key types vary by vendor; integration testing on a real DB is required. If `closeOnCompletion` is enabled, dependent ResultSets produced for generated keys can affect the auto-close condition. Do not rely on unverified internal driver ordering; nested try-with-resources still ensures proper cleanup.

## 9. Transactions and Connection Pooling Are Separate Concerns

### 9.1. Closing a Statement Does Not Commit

If `connection.setAutoCommit(false)`, the transaction requires `commit()` or `rollback()` per policy. Never treat `stmt.isClosed()==true` as proof that database changes were committed.

```java
connection.setAutoCommit(false);
try {
    // SQL inside transaction.
    connection.commit();
} catch (SQLException ex) {
    connection.rollback();
    throw ex;
}
```

This is an illustrative transaction snippet, excluding production connection-cleanup/rollback-failure policies. `closeOnCompletion` does not replace transaction handling.

### 9.2. Holdability Across Commit

JDBC has two related modes:
- `ResultSet.HOLD_CURSORS_OVER_COMMIT`;
- `ResultSet.CLOSE_CURSORS_AT_COMMIT`.

`Statement.getResultSetHoldability()` reports whether cursors close on commit per configuration/capability. If a cursor closes at commit, that may trigger the statement's auto-close condition if `closeOnCompletion` is enabled.

Holdability is **not a substitute** for clean ResultSet disposal; actual behavior also depends on driver, DBMS, and transaction boundaries.

### 9.3. Connection Pool

Connection may be a pool's logical wrapper. When `Statement` auto-closes, the **logical Connection remains open** in scope. When the request completes, return the connection to the pool with `connection.close()` per ownership. Do not store connections in shared static fields merely because Statements were closed.

### 9.4. Streaming and Fetch Size

For large result sets, drivers may stream or cursor-fetch. `Statement.setFetchSize` is a **hint**, not a promise to hold at most N rows in RAM on every DB. Closing a result set before reading all data cuts off reading; closing after finishing releases cursor/network resources early.

### 9.5. Blob/Clob Have Their Own Resources

The `ResultSet.close()` Javadoc notes that it **does not automatically close `Blob`, `Clob`, or `NClob` objects** created from the ResultSet. Those objects have their own lifecycles and `free()` methods; if reading LOBs, clean up per API and driver. Never assume "ResultSet auto-closed => all related resources vanished".

## 10. `try-with-resources` Remains Preferred

### 10.1. Default Pattern

```java
try (Connection conn = DriverManager.getConnection(url, user, password);
     PreparedStatement ps = conn.prepareStatement(
             "SELECT id FROM users WHERE active = ?")) {
    ps.setBoolean(1, true);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong(1);
        }
    }
}
```

This snippet needs an appropriate database URL, driver, and schema. Resources close in the right scopes even if `next()` or row-processing code throws an exception. You do not need `closeOnCompletion` if the statement is already neatly scoped in try-with-resources.

### 10.2. Is Using Both Okay?

Not necessarily an error:

```java
try (Statement stmt = connection.createStatement()) {
    stmt.closeOnCompletion();
    try (ResultSet rs = stmt.executeQuery("SELECT id FROM users")) {
        // Read result.
    }
    // stmt may already be auto-closed.
}
// outer try calls stmt.close() again: no-op if already closed.
```

However, if code tries to use `stmt` after the inner try closes ResultSet, it may already be closed. To avoid surprises, only enable it when intentionally ending the statement's lifecycle together with its dependent results.

### 10.3. Failure Before Creating a ResultSet

If `executeQuery` throws `SQLException` before returning a ResultSet, there is no result set resource to trigger auto-close. An outer `try (Statement ...)` or `finally { stmt.close(); }` is still required. This is why **`closeOnCompletion` does not replace comprehensive resource management**.

### 10.4. Suppressed Exceptions

`Statement.close` and `ResultSet.close` can throw SQLException. When both the try body and closing throw exceptions, `try-with-resources` preserves close exceptions in `getSuppressed()`. With manual cleanup, avoid letting close errors mask the root cause. Also inspect `SQLException.getNextException()`, `getSQLState()`, and vendor error codes when diagnosing.

### 10.5. Do Not Rely on GC/Finalizers

GC has no deadline for closing server cursors/connections. Do not let JDBC resources leave scope hoping the JVM will free them promptly. Use explicit close, try-with-resources, and clear ownership.

## 11. Runnable Java 17+ Demo Without a Database: JDBC Test Double

Because the JDK provides `java.sql` interfaces without bundling a universal database driver/server, this program builds an **in-memory test double** using `java.lang.reflect.Proxy`, implementing only the few methods needed for testing. It **simulates the lifecycle rules described**, executes no real SQL, and does not prove a real driver implements `closeOnCompletion` properly. The name `MULTI` below is a simulation signal, **not an SQL statement**.

The demo verifies:
- Normally closing ResultSet does not auto-close Statement.
- With close-on-completion enabled, Statement stays open while ResultSet is open.
- Closing the last result auto-closes Statement while **Connection remains open**.
- Enabling close-on-completion after a ResultSet already exists.
- Update count only, with no result set, does not auto-close statement.
- Keeping two results (simulating `KEEP_CURRENT_RESULT`): closing the first is insufficient; closing the second triggers auto-close.
- Explicitly closing Statement closes ResultSet.
- Outer try closes Connection last.

### 11.1. Code `JdbcCloseOnCompletionDemo.java`

```java
import java.lang.reflect.*;
import java.sql.*;
import java.util.*;

public final class JdbcCloseOnCompletionDemo {
    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }
    static <T> T proxy(Class<T> api, InvocationHandler h) {
        return api.cast(Proxy.newProxyInstance(
                JdbcCloseOnCompletionDemo.class.getClassLoader(),
                new Class<?>[]{api}, h));
    }

    // Educational in-memory TEST DOUBLE, not a real JDBC driver.
    static final class FakeConnection {
        boolean closed;
        final List<FakeStatement> statements = new ArrayList<>();
        final Connection api = proxy(Connection.class, this::invoke);

        Object invoke(Object p, Method m, Object[] a) throws SQLException {
            return switch (m.getName()) {
                case "isClosed" -> closed;
                case "close" -> {
                    if (!closed) {
                        closed = true;
                        for (FakeStatement s : statements) s.close();
                    }
                    yield null;
                }
                case "createStatement" -> {
                    if (closed) throw new SQLException("connection closed");
                    FakeStatement s = new FakeStatement(this);
                    statements.add(s);
                    yield s.api;
                }
                default -> throw new SQLFeatureNotSupportedException(
                        "fake connection: " + m.getName());
            };
        }
    }

    static final class FakeStatement {
        final FakeConnection owner;
        final Statement api = proxy(Statement.class, this::invoke);
        final List<FakeResultSet> results = new ArrayList<>();
        FakeResultSet current;
        boolean closed, closeOnCompletion, producedRows, nextPending;

        FakeStatement(FakeConnection owner) {
            this.owner = owner;
        }
        void ensureOpen() throws SQLException {
            if (closed || owner.closed) throw new SQLException("statement closed");
        }
        FakeResultSet newResult() {
            FakeResultSet r = new FakeResultSet(this);
            results.add(r);
            current = r;
            producedRows = true;
            return r;
        }
        void close() {
            if (!closed) {
                closed = true;
                for (FakeResultSet r : results) r.closed = true;
            }
        }
        void onResultClose() {
            if (closeOnCompletion && producedRows
                    && results.stream().allMatch(r -> r.closed)) {
                close();
            }
        }
        Object invoke(Object p, Method m, Object[] a) throws SQLException {
            String method = m.getName();
            if (method.equals("isClosed")) return closed;
            if (method.equals("close")) {
                close();
                return null;
            }
            ensureOpen();
            return switch (method) {
                case "closeOnCompletion" -> {
                    closeOnCompletion = true;
                    yield null;
                }
                case "isCloseOnCompletion" -> closeOnCompletion;
                case "executeQuery" -> newResult().api;
                case "executeUpdate" -> 1;
                case "execute" -> {
                    nextPending = "MULTI".equals(a[0]);
                    newResult();
                    yield true;
                }
                case "getResultSet" ->
                        current == null ? null : current.api;
                case "getMoreResults" -> {
                    int flag = a == null || a.length == 0
                            ? Statement.CLOSE_CURRENT_RESULT : (Integer) a[0];
                    if (flag != Statement.KEEP_CURRENT_RESULT
                            && flag != Statement.CLOSE_CURRENT_RESULT
                            && flag != Statement.CLOSE_ALL_RESULTS)
                        throw new SQLException("bad getMoreResults flag");
                    boolean more = nextPending;
                    nextPending = false;
                    FakeResultSet old = current;
                    if (more) newResult(); else current = null;
                    if (flag == Statement.CLOSE_ALL_RESULTS) {
                        for (FakeResultSet r : List.copyOf(results)) {
                            if (r != current) r.close();
                        }
                    } else if (flag == Statement.CLOSE_CURRENT_RESULT
                            && old != null) {
                        old.close();
                    }
                    yield more;
                }
                default -> throw new SQLFeatureNotSupportedException(
                        "fake statement: " + method);
            };
        }
    }

    static final class FakeResultSet {
        final FakeStatement owner;
        final ResultSet api = proxy(ResultSet.class, this::invoke);
        boolean closed;
        int cursor;
        FakeResultSet(FakeStatement owner) {
            this.owner = owner;
        }
        void close() {
            if (!closed) {
                closed = true;
                owner.onResultClose();
            }
        }
        Object invoke(Object p, Method m, Object[] a) throws SQLException {
            String method = m.getName();
            if (method.equals("isClosed")) return closed;
            if (method.equals("close")) {
                close();
                return null;
            }
            if (closed) throw new SQLException("result set closed");
            return switch (method) {
                case "next" -> ++cursor == 1;
                case "getInt" -> {
                    if (cursor != 1) throw new SQLException("no current row");
                    yield 42;
                }
                case "getStatement" -> owner.api;
                default -> throw new SQLFeatureNotSupportedException(
                        "fake result set: " + method);
            };
        }
    }

    public static void main(String[] args) throws Exception {
        FakeConnection fake = new FakeConnection();
        try (Connection connection = fake.api) {
            Statement regular = connection.createStatement();
            try (ResultSet rs = regular.executeQuery("SELECT 42")) {
                check(rs.next() && rs.getInt(1) == 42, "regular row");
            }
            check(!regular.isClosed(), "regular must remain open");
            System.out.println("regular.statementOpenAfterResult=true");
            regular.close();

            Statement automatic = connection.createStatement();
            automatic.closeOnCompletion();
            check(automatic.isCloseOnCompletion(), "flag");
            ResultSet rows = automatic.executeQuery("SELECT 42");
            check(rows.next() && rows.getInt(1) == 42, "row");
            check(!automatic.isClosed(), "too early");
            System.out.println("automatic.flagEnabled=true");
            System.out.println("automatic.openWhileRowsOpen=true");
            rows.close();
            check(automatic.isClosed(), "not closed when result closed");
            check(!connection.isClosed(), "should not close connection");
            System.out.println("automatic.closedAfterResult=true");
            System.out.println("automatic.connectionRemainsOpen=true");

            Statement late = connection.createStatement();
            ResultSet already = late.executeQuery("SELECT 42");
            late.closeOnCompletion();
            already.close();
            check(late.isClosed(), "existing result ignored");
            System.out.println("late.closedAfterExistingResult=true");

            Statement noResult = connection.createStatement();
            noResult.closeOnCompletion();
            noResult.executeUpdate("UPDATE x SET y = 1");
            check(!noResult.isClosed(), "no result should not close");
            System.out.println("noResult.remainsOpen=true");
            noResult.close();

            Statement multi = connection.createStatement();
            multi.closeOnCompletion();
            check(multi.execute("MULTI"), "first result");
            ResultSet one = multi.getResultSet();
            check(multi.getMoreResults(Statement.KEEP_CURRENT_RESULT),
                    "second result");
            ResultSet two = multi.getResultSet();
            one.close();
            check(!multi.isClosed(), "second remains open");
            System.out.println("multiple.afterFirstStillOpen=true");
            two.close();
            check(multi.isClosed(), "last result should close statement");
            System.out.println("multiple.afterLastClosed=true");

            Statement explicit = connection.createStatement();
            ResultSet open = explicit.executeQuery("SELECT 42");
            explicit.close();
            check(explicit.isClosed() && open.isClosed(), "close cascade");
            System.out.println("explicit.statementClosesResult=true");
        }
        check(fake.closed, "connection must close");
        System.out.println("connection.closedAtEnd=true");
        System.out.println("checks=PASS");
    }
}
```

### 11.2. Compile and Run

```bash
javac -encoding UTF-8 JdbcCloseOnCompletionDemo.java
java JdbcCloseOnCompletionDemo
```

Code **compiled and ran successfully** on JDK 17+, exit code 0, with no database server and no third-party JDBC driver downloaded.

### 11.3. Exact Stdout of the Executed Program

```text
regular.statementOpenAfterResult=true
automatic.flagEnabled=true
automatic.openWhileRowsOpen=true
automatic.closedAfterResult=true
automatic.connectionRemainsOpen=true
late.closedAfterExistingResult=true
noResult.remainsOpen=true
multiple.afterFirstStillOpen=true
multiple.afterLastClosed=true
explicit.statementClosesResult=true
connection.closedAtEnd=true
checks=PASS
```

### 11.4. Reading the Results Responsibly

- `regular.statementOpenAfterResult=true`: test double illustrates not auto-closing the statement when the policy is not enabled.
- `automatic.flagEnabled=true` and `automatic.openWhileRowsOpen=true`: configured, yet the statement stays open until the result closes.
- `automatic.closedAfterResult=true`: closing the last ResultSet closes the statement.
- `automatic.connectionRemainsOpen=true`: closing the statement does not close the connection.
- `late.closedAfterExistingResult=true`: enabling the policy while a dependent ResultSet is open still takes effect.
- `noResult.remainsOpen=true`: without a result set, the policy does not trigger.
- `multiple.afterFirstStillOpen=true` then `multiple.afterLastClosed=true`: multiple dependents in the model.
- `explicit.statementClosesResult=true`: closing the statement closes its associated result.
- `connection.closedAtEnd=true`: outer try cleans up the connection.

**Verification boundary:** The results reflect the behavior of a **test double programmed to mirror the contract**, not empirical proof for a specific Oracle/PostgreSQL/MySQL/SQL Server/H2 driver. To verify a driver, use the program in Section 12 and integration tests.

## 12. Real JDBC Driver Example: Compiled, Needs a Database to Run

The code below uses the real JDBC API and **has been compiled** with JDK 17+. It requires a driver, URL, user, password, and a valid `SELECT` to run, as the JDK does not bundle a full database to test every driver.

### 12.1. `RealJdbcCloseOnCompletionExample.java`

```java
import java.sql.*;

public final class RealJdbcCloseOnCompletionExample {
    public static void main(String[] args) throws SQLException {
        if (args.length != 3) {
            throw new IllegalArgumentException(
                    "Usage: <jdbcUrl> <username> <trustedSelectSql>");
        }
        String password = System.getenv("DB_PASSWORD");
        if (password == null) {
            throw new IllegalArgumentException("DB_PASSWORD not set");
        }
        try (Connection connection = DriverManager.getConnection(
                args[0], args[1], password)) {
            Statement statement = connection.createStatement();
            try {
                statement.closeOnCompletion();
                int rowsRead = 0;
                try (ResultSet rs = statement.executeQuery(args[2])) {
                    while (rs.next()) {
                        rowsRead++;
                    }
                }
                System.out.println("rowsRead=" + rowsRead);
                System.out.println("statementClosed=" + statement.isClosed());
            } finally {
                statement.close(); // Safe even if already auto-closed.
            }
            System.out.println("connectionStillOpen=" + !connection.isClosed());
        }
    }
}
```

### 12.2. Usage

```bash
javac -encoding UTF-8 RealJdbcCloseOnCompletionExample.java
```

Set the `DB_PASSWORD` environment variable per your OS, add the appropriate JDBC driver to the runtime classpath, and invoke with three arguments `<jdbcUrl>`, `<username>`, and a **developer-trusted** SELECT statement.

Illustrative form, **not a command executed against a DB**:

```text
java -cp "<driver-jar><platform-classpath-separator>." \
  RealJdbcCloseOnCompletionExample "<jdbc-url>" "<username>" "<select-sql>"
```

On Windows the classpath separator is `;`, and on Unix-like systems it is `:`. Do not put passwords on the command line or in logs. In production applications, **never allow untrusted users to pass arbitrary SQL strings** to be executed; use developer-controlled SQL and `PreparedStatement` with bound parameters.

### 12.3. Expected Output When the Driver Complies with the API

```text
rowsRead=<actual row count>
statementClosed=true
connectionStillOpen=true
```

`rowsRead` depends on actual data, **not fixed executed stdout**. If the driver does not support `closeOnCompletion` or the query fails, the method may throw `SQLException` / `SQLFeatureNotSupportedException`; the statement is still cleaned up in `finally`.

### 12.4. Integration Tests to Run on a Real Driver

- Create a connection with the production driver.
- `stmt.closeOnCompletion()` succeeds; `isCloseOnCompletion()==true` while statement is open.
- While ResultSet is open, `stmt.isClosed()==false`.
- After closing the last ResultSet, `stmt.isClosed()==true`.
- `connection.isClosed()==false` until the owner closes the connection.
- `executeUpdate` producing no ResultSet does not replace explicit cleanup.
- If using stored procedures/multiple results, test `supportsMultipleOpenResults` and flags.
- Test failure paths, generated keys, and transaction/holdability behavior with that driver.

## 13. Test Matrix

| Test | Expectation |
| --- | --- |
| Close-on-completion not enabled | Closing ResultSet does not automatically close Statement |
| Enable policy before execute | `isCloseOnCompletion()==true` |
| ResultSet still open | Statement not yet auto-closed |
| Close sole dependent ResultSet | Statement auto-closes |
| Enable policy while result already open | When result closes, policy takes effect |
| Call policy repeatedly | Does not toggle off |
| Two dependent ResultSets open simultaneously | Closing the first does not close stmt while the second remains open |
| Close final dependent ResultSet | Statement closes |
| ExecuteUpdate producing no ResultSet | Statement not auto-closed by policy |
| ExecuteQuery fails before returning result | Outer finally/try must close stmt |
| `Statement.close()` | Dependent result sets close |
| Re-execute Statement | Previous current ResultSet closed implicitly |
| Default `getMoreResults()` | Current result closed when advancing |
| `getMoreResults(KEEP_CURRENT_RESULT)` | Depends on driver support |
| `isClosed()` after auto-close | True |
| `isCloseOnCompletion()` after auto-close | Do not use instead of isClosed; may throw SQLException |
| Open `Connection` | Does not close merely because Statement closed |
| `try-with-resources` repeated close | Statement.close on closed statement is a no-op |
| Transactions | Auto-closing Statement does not commit/rollback |
| LOB resources | Mind separate Blob/Clob/NClob lifecycles |
| Connection pool | Return logical Connection to proper owner |
| Driver lacks feature support | Clean up via try/finally without leaking |
| Test double vs real DB | Only DB integration tests verify real drivers |

## 14. Common Mistakes

| Mistake | Problem | Fix |
| --- | --- | --- |
| Thinking exhausting `rs.next` closes it | Exhausted cursor differs from closed | `try-with-resources` |
| Thinking `rs.close` closes stmt by default | No policy enabled | `stmt.close`/outer try |
| Thinking `closeOnCompletion` closes immediately | Only enables policy | Check isClosed after closing final dependent |
| Confusing `isCloseOnCompletion` with `isClosed` | Config ≠ state | Use the right method |
| Enabling policy then reusing statement after result closes | Statement already auto-closed | Create new Statement |
| Calling policy repeatedly to turn it off | API does not toggle | Use a new statement if needed |
| Query without ResultSet expecting auto-close | No trigger | Explicit cleanup |
| Query fails before creating ResultSet | Auto-close never triggers | try-with-resources/finally |
| Keeping old ResultSet and re-executing Statement | Old ResultSet closed implicitly | Two statements |
| Calling getMoreResults then still reading old result | Default closes current | Process beforehand or supported KEEP |
| Using KEEP when driver lacks support | SQLFeatureNotSupportedException | Check metadata and fallback |
| Thinking Statement closing closes Connection | Separate ownership | Outer connection scope |
| Treating Statement.close as transaction commit | Cleanup is not transaction control | Explicit commit/rollback |
| Not closing generated keys ResultSet | Resource leak | Nested try-with-resources |
| Treating `setFetchSize` as a RAM guarantee | Only a hint | Test driver streaming |
| Reading ResultSet after Statement closed | SQLException | Map data beforehand |
| Returning ResultSet out of method that closed stmt | ResultSet no longer valid | Return DTO/list or design clear ownership |
| Ignoring SQLException on close | Lost diagnostics/leak | Handle while preserving root cause |
| Sharing JDBC objects across multiple threads | No universal safety contract | Thread-confined usage |
| Relying on GC to free resources promptly | No deadline | Explicit close |
| Treating mock tests as driver certification | Fake simulates semantics | Integration tests on real DB |

## 15. Diagnosing When a Statement "Suddenly Closes"

When logs show `SQLException: Statement is closed`:

1. Check where `closeOnCompletion` was called; the feature might have been enabled in a helper.
2. Check whether the last `ResultSet` was just closed via `try-with-resources`, `rs.close`, or an implicit close.
3. Check if code **re-executed the same Statement** while holding an older ResultSet.
4. For stored procedures, check whether `getMoreResults` closed the current result.
5. Check whether the Statement is still used after an inner try block ended.
6. Check whether a Connection/transaction manager closed the connection when a method returned.
7. Check whether the driver has multiple-result or cursor-holdability limitations.
8. Inspect `SQLException.getSQLState()`, `getErrorCode()`, `getNextException()`, and suppressed exceptions; avoid printing passwords, raw tokens, or PII.
9. Write a minimal integration test with the exact driver and version, rather than treating test double results as proof.
10. Prefer simplifying ownership: each query has a short statement/result scope, never passing a ResultSet outward without an explicit lifecycle abstraction.

Do not try to work around it by polling `isClosed()` in a busy loop or caching a closed statement. Closed is the terminal state of the object's lifecycle; create a new object when needed.

## 16. FAQ

**1. Does `closeOnCompletion()` close the Statement immediately?**  
No, it enables the policy and waits until dependent ResultSets have closed.

**2. Does `isCloseOnCompletion()==true` mean the statement is closed?**  
No. Use `isClosed()` to check state.

**3. Does closing a ResultSet automatically close the Statement by default?**  
No. Only when a mechanism like close-on-completion is active or the statement closed for another reason.

**4. Does closing a Statement close its ResultSet?**  
Yes. Current/dependent ResultSets created by the statement become unusable.

**5. Does reading all rows close the ResultSet?**  
Never assume so. Use `close()` or try-with-resources.

**6. Does enabling the policy after opening a ResultSet still take effect?**  
Yes, per the Java SE 17 Javadoc.

**7. Can calling `closeOnCompletion` multiple times turn it off?**  
No. It is not a toggle.

**8. Does running only an UPDATE trigger auto-close?**  
If no ResultSet is produced, `closeOnCompletion` has no trigger.

**9. Two ResultSets are open; what happens if one closes?**  
The statement does not close yet while another dependent ResultSet remains open (on drivers supporting multiple open results).

**10. Does parameterless `getMoreResults()` close the current ResultSet by default?**  
Yes.

**11. Is `getMoreResults(KEEP_CURRENT_RESULT)` always supported?**  
No. Check `supportsMultipleOpenResults()`.

**12. Does auto-closing a Statement close the Connection?**  
No. Connection has its own owner.

**13. Does `PreparedStatement` have this API?**  
Yes, because it extends `Statement`.

**14. Does auto-closing a Statement commit a transaction?**  
No.

**15. Should you rely solely on `closeOnCompletion` for resource cleanup?**  
No. `try-with-resources`/`finally` also protects error paths before a ResultSet exists or executions without a ResultSet.

**16. Does `Statement.close()` after the statement auto-closed throw an error?**  
Per Javadoc, closing an already-closed statement is a no-op.

**17. Does closing a ResultSet close extracted Blob/Clob/NClob objects?**  
Not by default; those objects have their own lifecycles.

**18. Why might a Java test double pass while real drivers differ?**  
A test double is a custom model; real drivers differ in feature support, server cursors, transactions, and multiple results.

## 17. Code Review Checklist

- [ ] `Connection` has a clear owner and separate scope.
- [ ] Statement/ResultSet are explicitly closed with try-with-resources.
- [ ] `closeOnCompletion` is enabled only when the lifecycle genuinely needs it.
- [ ] `isCloseOnCompletion` (policy) is distinguished from `isClosed` (state).
- [ ] Never assume `closeOnCompletion` closes immediately.
- [ ] Never treat exhausting rows as closing the cursor.
- [ ] Never reuse a Statement after its last dependent ResultSet closes and triggers auto-close.
- [ ] DML returning no ResultSet still has explicit close.
- [ ] Query failures before a ResultSet exists do not leak the statement.
- [ ] Understand the policy applies to current/future results and does not toggle.
- [ ] With multiple open results, check metadata and close all of them.
- [ ] Do not miss generated-key ResultSets.
- [ ] Do not call `getMoreResults` while still needing the current result unless KEEP is supported.
- [ ] Avoid re-executing the same statement while holding a prior result.
- [ ] Never conflate Statement.close with Connection.close.
- [ ] Never conflate cleanup with commit/rollback.
- [ ] Understand holdability on commit/streaming.
- [ ] LOB resources have separate cleanup.
- [ ] Avoid SQL injection when using Statement.
- [ ] Never swallow SQLException/suppressed exceptions.
- [ ] Never rely on GC to release JDBC resources.
- [ ] Have integration tests with the exact database driver in use.
- [ ] Never treat self-contained test doubles as real driver tests.
- [ ] Explanations use only APIs still applicable in Java 17+.

## 18. Conclusion and Official Documentation

**Most important rules:**

- `ResultSet.close()`: closes the result set.
- `Statement.close()`: closes the statement and associated results; does not auto-close Connection.
- `Statement.closeOnCompletion()`: configures the Statement to **auto-close when all dependent ResultSets have closed**; does not close immediately and does not auto-close on executions that create no ResultSet.
- `Statement.isCloseOnCompletion()` differs from `Statement.isClosed()`.
- When re-executing or moving to the next result, the old ResultSet may be closed implicitly, interacting with the auto-close policy.
- `try-with-resources` is the clearest and safest option for resource scoping; `closeOnCompletion` does not replace all cases.
- To verify a specific JDBC driver, use **integration tests on the real driver and DBMS**; test doubles only prove illustrative code logic.

This Java 7/JDBC 4.1 feature **remains supported in Java 17+**, with no need to wait on GC or rely on obsolete methods.

Official Java SE 17 documentation:

- [`java.sql.Statement`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html): `closeOnCompletion`, `isCloseOnCompletion`, `isClosed`, `getMoreResults`, `execute`, `close`.
- [`java.sql.ResultSet`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ResultSet.html): `next`, `close`, implicit closing, cursor holdability, LOB resources.
- [`java.sql.Connection`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html): connection ownership, transaction lifecycle, commit/rollback, and holdability.
- [`java.sql.PreparedStatement`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding, `executeQuery`, and `executeUpdate`.
- [`java.sql.CallableStatement`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/CallableStatement.html): stored procedures and multiple results.
- [`java.sql.DatabaseMetaData`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/DatabaseMetaData.html): `supportsMultipleOpenResults()`.
- [`java.sql.SQLFeatureNotSupportedException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLFeatureNotSupportedException.html): handling when a driver does not support a feature.
- [`java.sql.DriverManager`](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/DriverManager.html): obtaining a Connection via registered JDBC drivers.
