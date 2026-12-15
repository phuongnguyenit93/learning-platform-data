# JDBC in Java: Automatically Closing Connection, Statement, and ResultSet

## 1. Why Is Closing JDBC Resources Part of Correctness?

An application reading customer information via JDBC typically must open **three layers of resources**:

1. `Connection`: a logical connection to the database, usually supplied via a `DataSource` or connection pool.
2. `Statement` or `PreparedStatement`: an SQL statement, which may hold JDBC driver/database-side resources.
3. `ResultSet`: a result set/cursor, which may hold buffers, streams, or a server-side cursor.

If a method returns early, throws an exception, or is interrupted before calling `close()`, these resources can remain open longer than necessary, leading to connection-pool exhaustion, cursor leaks, locks not being released promptly, memory pressure, and request timeouts.

Since **Java 7**, the **try-with-resources** syntax automatically calls `close()` on objects implementing `AutoCloseable`. The JDBC interfaces **`Connection`, `Statement`, `PreparedStatement`, and `ResultSet`** all fit this mechanism in modern Java.

Pattern to remember:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT name FROM customers WHERE id = ?")) {
    statement.setLong(1, customerId);
    try (ResultSet results = statement.executeQuery()) {
        while (results.next()) {
            System.out.println(results.getString("name"));
        }
    }
}
```

This is an **illustrative snippet inside a method that handles `SQLException`**, with `dataSource` and `customerId` already declared. Upon exiting the blocks — even if an exception is thrown — Java automatically closes them in the order **ResultSet first, PreparedStatement second, Connection last**.

**Key point:** try-with-resources manages the **Java/JDBC resource lifecycle**; it does **not** automatically decide to commit or roll back a transaction properly for business logic, nor does it guarantee that closing a pooled `Connection` closes the physical TCP connection to the database.

This article focuses specifically on **"Automatically Closing Connection, Statement, and ResultSet"**, covering syntax, closing order, suppressed exceptions, transactions and connection pooling, common mistakes, and testing approaches. All APIs mentioned **still apply**; it does not use mandatory manual `Class.forName("...")` per legacy driver patterns or deprecated JDBC APIs.

## 2. How Do the Three Resources Depend on One Another?

Common relationship:

```text
DataSource / connection pool
          |
          v
Connection c
    |
    +-- PreparedStatement ps
            |
            +-- ResultSet rs
                    |
                    +-- read each row, column, stream/LOB
```

In this diagram, the lifetime of `rs` depends on `ps`, and `ps` depends on `c`. Therefore, the resource **created last should be closed first**.

### 2.1. Connection

`Connection` represents a JDBC session capable of creating statements, managing auto-commit/transactions, and releasing JDBC resources. When no longer needed, the **logical connection** should be closed as soon as reasonably possible.

For server applications:

- Prefer acquiring connections from a **`DataSource`/pool** rather than keeping a single shared global `Connection`.
- Only hold a connection within the scope needed for a query or transaction.
- Calling `close()` on a pool-supplied connection usually **returns the logical connection to the pool** rather than immediately closing the physical database socket. Exact behavior depends on the pool/provider.
- Do not hold a `Connection` or child resource beyond the scope where it was closed.
- Do not treat `isClosed()==false` as an end-to-end health check in place of attempting a JDBC operation or provider-supported validation.

### 2.2. Statement and PreparedStatement

`Statement` executes SQL, while `PreparedStatement` supports parameterized statements and is usually the safer, clearer choice when data is user-supplied.

```java
PreparedStatement ps = connection.prepareStatement(
        "SELECT name FROM customers WHERE id = ?");
ps.setLong(1, customerId);
```

This is an illustrative snippet **without try-with-resources yet**; in practice, `ps` should be declared in the resource list of a `try`. `PreparedStatement` is a subinterface of `Statement` and implements `AutoCloseable`.

**Do not concatenate parameters directly into SQL strings** to prevent SQL injection. Try-with-resources solves resource lifetime, while parameter binding solves input data safety; these are two separate responsibilities and both are needed.

### 2.3. ResultSet

`ResultSet` holds the cursor and data from a query. With `executeQuery()`:

```java
try (ResultSet rs = statement.executeQuery()) {
    while (rs.next()) {
        String name = rs.getString("name");
        // Map to a DTO or business result.
    }
}
```

The illustrative snippet assumes `statement` is still open and the method handles `SQLException`. `rs.next()` advances the cursor; reaching the end of the loop does not necessarily mean the cursor was closed **at that moment**. Closing the scope helps release it sooner.

**Do not return `ResultSet` directly from a method if the method closes `Statement`/`Connection` before the caller reads it.** Instead, read the rows within scope and return a DTO/list/map decoupled from JDBC resources.

## 3. How Does Try-with-resources Close Resources?

Java 7 syntax:

```java
try (ResourceType r = acquire()) {
    use(r);
}
```

This is illustrative syntax, where `ResourceType` implements `AutoCloseable`; `acquire` and `use` are application-defined methods.

The JVM/compiler manages:

1. Initializing resources inside `try(...)` in **left-to-right order**.
2. Executing the body.
3. Upon exiting the scope, calling `close()` in **reverse order**.
4. Continuing to attempt to close **remaining resources** even if one `close` call throws an exception.
5. If the body threw an exception and close also throws an error, **the exception from the body remains the primary**; close errors are attached to `getSuppressed()`.

### 3.1. Closing Order in JDBC

```java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    // Use rs.
}
```

Creation: `Connection → PreparedStatement → ResultSet`.

Closing: `ResultSet → PreparedStatement → Connection`.

This structure matches the dependency graph. In real applications, SQL with bound parameters usually requires `ps.set...` before calling `executeQuery`; in that case, use **nested try blocks** like the example in Section 1 or declare resources in appropriate scopes.

### 3.2. No Need to Catch Just for Manual Closing

Previously, developers often wrote multiple nested `finally` blocks and called `close()` manually on each resource, making it easy to forget cleanup or accidentally let an exception from close mask the real error.

In modern Java, you generally **do not need**:

```java
Connection c = null;
PreparedStatement ps = null;
ResultSet rs = null;
// ... lots of null checks then close in finally ...
```

This is a **briefly presented anti-pattern example**. Using try-with-resources keeps the lifecycle concise and manages suppressed exceptions properly.

### 3.3. If Initializing the Second Resource Fails

Suppose `dataSource.getConnection()` succeeds, but `connection.prepareStatement(sql)` throws `SQLException`.

With:

```java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql)) {
    // ...
}
```

Java automatically closes `c` that was successfully initialized, even though `ps` was never assigned. **You do not need a separate `finally` block just to close the connection in this case**.

If closing `c` also fails, the close exception is handled according to try-with-resources' suppressed exception rules.

### 3.4. If There Is an Early Return or Break

```java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {
    if (!rs.next()) {
        return java.util.Optional.empty();
    }
    return java.util.Optional.of(rs.getString(1));
}
```

This is an illustrative snippet from a method returning `Optional<String>`, with suitable `dataSource`, `sql`, and `throws SQLException`. When the method executes `return`, Java **still closes** all three resources before actually returning to the caller.

This also applies when the body throws an unchecked exception, provided resource initialization succeeded.

### 3.5. ResultSet Already Closes When Statement.close Is Called, So Why Declare It?

Per the Javadoc, a `ResultSet` created by a statement is **automatically closed** when that statement is closed, re-executed, or moved to the next result per the JDBC contract. However, declaring `ResultSet` in try-with-resources is still good when:

- You want to release the cursor **immediately after finishing reading**, before the statement/connection ends.
- You want to make the cursor's ownership and scope explicit.
- You need to handle `ResultSet.close()` errors separately and observe suppressed exceptions.
- You want to avoid depending on a statement remaining open long after the result set is no longer used.

**Do not claim that a result set is only closed if `rs.close` is called directly:** `statement.close` also automatically closes the current `ResultSet` per JDBC. And **do not** rely on the garbage collector to close resources on time.

## 4. Recommended SQL Query Pattern in Services

Example of a method returning a list of customer names:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = java.util.Objects.requireNonNull(dataSource);
    }

    public List<String> namesByStatus(String status) throws SQLException {
        List<String> names = new ArrayList<>();
        String sql = "SELECT name FROM customers WHERE status = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, status);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    names.add(rows.getString("name"));
                }
            }
        }
        return List.copyOf(names);
    }
}
```

This is a **compilable Java class**, though **running against a real database** requires an appropriate `DataSource`/driver and a schema with a `customers` table and `name/status` columns. No DB is configured in this article, so **we do not claim to have run real SQL**. A runnable test-double example without a database is in Section 10.

### 4.1. Order of Operations

1. Pool provides a connection.
2. JDBC prepares SQL with a parameter placeholder.
3. Bind `status` to the first parameter.
4. Execute query, creating ResultSet.
5. Read all rows and map them to Java strings.
6. Exit ResultSet block: close cursor.
7. Exit outer block: close statement then connection in order.
8. Return immutable list to caller after resources are closed.

### 4.2. Do Not Leak ResultSet Outside Its Scope

Wrong:

```java
ResultSet loadRows(Connection connection) throws SQLException {
    try (PreparedStatement ps =
            connection.prepareStatement("SELECT name FROM customers")) {
        return ps.executeQuery();
    }
}
```

This is a syntactically valid Java method, but **wrong in terms of lifetime**: `ps` is already closed before the caller uses `ResultSet`, and JDBC normally closes that result set along with the statement.

Right: create a DTO inside the scope and return it, or transfer ownership of **all related resources** to an abstraction with an explicit `close`. For typical service code, returning a DTO/list is the easiest and safest option.

### 4.3. Do Not Return a Lazy Stream Backed by a Closed ResultSet

A `Stream` whose pipeline executes after the method returns may try to read an already-closed ResultSet/connection. If you need to stream large results, use an API abstraction with clear ownership/cancellation/close semantics, or a callback receiving rows within scope — do not simply wrap `ResultSet` into a Stream and close the resources immediately.

### 4.4. PreparedStatement Is Not Safe If Arbitrarily Shared Across Threads

A `PreparedStatement` holds mutable state such as parameters, current result set, and execution status. Do not turn it into a global singleton shared cross-thread and assume `try-with-resources` handles all races. Typically, **each operation/request** owns its own statement within the corresponding connection scope.

## 5. Statement.closeOnCompletion() — A Current Java 7 Feature

Besides try-with-resources, JDBC provides:

- `Statement.closeOnCompletion()`
- `Statement.isCloseOnCompletion()`

These are APIs **from Java 7, still present in modern Java SE**. `closeOnCompletion()` requests that the statement **automatically close when all dependent ResultSets have closed**. If an execution produces no result set, that call has no immediate closing effect.

Pattern:

```java
try (Connection c = dataSource.getConnection();
     Statement st = c.createStatement()) {
    st.closeOnCompletion();

    try (ResultSet rs = st.executeQuery("SELECT name FROM customers")) {
        while (rs.next()) {
            System.out.println(rs.getString(1));
        }
    }
    // Once the last ResultSet closes, the statement may have closed itself.
}
```

This is an illustrative snippet in a method with `throws SQLException` and `DataSource` already declared. This feature **does not replace Connection closing rules**, and can end the statement earlier than intended if the code wants to execute another query after the last ResultSet closes.

### 5.1. When Is closeOnCompletion Not Needed?

In the common pattern:

```java
try (Connection c = ...;
     PreparedStatement ps = ...) {
    try (ResultSet rs = ps.executeQuery()) {
        // ...
    }
}
```

try-with-resources already guarantees the statement closes on scope exit. `closeOnCompletion` **is not required** just to prevent leaks here. Enable it only when the statement's lifetime **truly** ends with the last ResultSet and you understand the driver/provider's behavior.

### 5.2. Statement.close Does Not Automatically Close Connection

Distinguish two relationships:

- On **`Statement.close()`**, the associated current `ResultSet` is closed per JDBC.
- With **`Statement.closeOnCompletion()`**, the statement closes itself once its dependent result sets are closed.
- Neither **means** JDBC automatically closes the Connection when the statement closes.

The Connection still needs its own owner and lifecycle.

### 5.3. Re-executing a Statement Can Also Close the Current ResultSet

Per the Javadoc, by default a statement normally keeps only one current result set; calling execute again or moving to the next result may automatically close the old result set. If code needs multiple result sets alive concurrently, you must inspect driver/database capabilities, JDBC `getMoreResults`/holdability, and usually use independent statements.

Do not treat a `ResultSet` as an in-memory dataset that lives forever after the statement has been reused.

## 6. SQLException, Suppressed Exceptions, and nextException

What makes try-with-resources most valuable is **preventing cleanup errors from masking the primary error**.

Suppose:

- The SQL body reading rows throws `SQLException("query failed")`.
- `ResultSet.close()` throws `SQLException("close result")`.
- `Statement.close()` throws `SQLException("close statement")`.
- `Connection.close()` throws `SQLException("close connection")`.

Then:

- `SQLException("query failed")` is the **primary exception**, thrown to the caller.
- The close errors appear in the `primary.getSuppressed()` array in closing order: result, statement, connection.
- Java **still attempts to close** the statement and connection even though closing the ResultSet failed.

This is **Java language-level** semantics for try-with-resources. A JDBC driver may provide additional details via `SQLException.getNextException()`; that is a **different** mechanism from `Throwable.getSuppressed()`.

### 6.1. Reading Suppressed Exceptions

```java
try {
    performDatabaseWork();
} catch (SQLException error) {
    System.err.println(error.getMessage());
    for (Throwable suppressed : error.getSuppressed()) {
        System.err.println("Suppressed during close: "
                + suppressed.getMessage());
    }
    throw error;
}
```

This snippet belongs in a method with `throws SQLException` and an application-defined `performDatabaseWork` method. Do not log credentials or sensitive SQL parameters in exception messages.

**Do not swallow suppressed exceptions** if they indicate an important cleanup issue, but also do not replace the primary query error with a secondary close error.

### 6.2. If the Body Succeeds but Close Throws an Error

One `close()` error becomes primary. If multiple close calls fail, the remaining close errors become suppressed exceptions on the primary close error, in reverse order of resource declaration.

Therefore, **do not** assume: "try-with-resources can only throw exceptions from executeQuery". It can also throw from `close`, even if the SQL body completed.

### 6.3. SQLException.getNextException() Differs from getSuppressed()

`SQLException` has a linked chain so a JDBC driver can attach additional database errors. `getNextException()` is not a copy of `getSuppressed()`.

When diagnosing:

- Check the primary `SQLException`: message, SQLState, vendor error code.
- Check `getSuppressed()`: cleanup errors attached by Java during try-with-resources.
- Check `getNextException()` if the driver provides a chain of additional SQL errors.
- Check `getCause()` to see the general causal chain.

Do not assume every driver populates all four kinds of information on every error.

### 6.4. Resource Close Errors Should Be Reported Per Policy

When closing a connection fails, the pool may have marked the logical connection unusable or hit a network failure. The repository layer should propagate or record sufficient telemetry; do not blindly retry the entire transaction without knowing whether the SQL committed or not.

## 7. Transactions: close Does NOT Replace commit and rollback

When a `Connection` operates with `autoCommit=false`, the application is responsible for completing the transaction with `commit` or `rollback` per business logic.

The `Connection.close()` Javadoc emphasizes that applications **should commit or roll back an active transaction before closing**. Closing while a transaction is still active has **implementation-defined** results.

Therefore:

- **Do not** assume `Connection.close` automatically rolls back on every JDBC driver/pool.
- **Do not** assume `try-with-resources` automatically commits on success.
- **Do not** write `finally { c.close(); }` as a substitute for transaction state management.
- For pooled connections, do not rely on the pool's reset policy to replace the application's transaction protocol.

### 7.1. Transaction Pattern with Explicit commit/rollback

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class AccountRepository {
    private final DataSource dataSource;

    public AccountRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, long amount)
            throws SQLException {
        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                String debitSql =
                        "UPDATE accounts SET balance = balance - ? " +
                        "WHERE id = ? AND balance >= ?";
                String creditSql =
                        "UPDATE accounts SET balance = balance + ? " +
                        "WHERE id = ?";

                try (PreparedStatement debit =
                             c.prepareStatement(debitSql);
                     PreparedStatement credit =
                             c.prepareStatement(creditSql)) {
                    debit.setLong(1, amount);
                    debit.setLong(2, fromId);
                    debit.setLong(3, amount);

                    credit.setLong(1, amount);
                    credit.setLong(2, toId);

                    if (debit.executeUpdate() != 1
                            || credit.executeUpdate() != 1) {
                        throw new SQLException(
                                "Transfer rejected or account absent");
                    }
                }
                c.commit();
            } catch (SQLException | RuntimeException error) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
```

This is an **example class for transaction lifecycle**, not a complete production banking business model. Running it in practice requires a DB, schema, positive amount validation, currency units, isolation level, transfer concurrency protection, deadlock retry, idempotency, and authorization. Do not use directly for real financial systems without proper design.

Resource points:

1. `Connection` is the outermost resource, closing automatically last.
2. Both `PreparedStatement`s close automatically when the inner block finishes.
3. Commit **after the statements finish**, **before Connection closes**.
4. If a query/update or statement close throws `SQLException`, the code rolls back before closing the connection.
5. If rollback also fails, the rollback error is added to `error.getSuppressed()` and the primary error is rethrown.

**Note:** if `c.setAutoCommit(false)` fails before the inner `try` block, try-with-resources still closes the connection. If an active transaction exists in an unexpected state, a provider-specific policy is needed. The example illustrates the common path rather than covering every failure mode of a distributed transaction.

### 7.2. Why Not Put commit Inside finally?

If you always call `commit()` in `finally`, you can commit half-finished changes when business logic threw an error. Commit must happen on the **success branch**; rollback on the **failure branch** per the transaction contract.

### 7.3. If Using a Framework-Managed Transaction

In Spring/Jakarta EE or another transaction manager, the framework may be the **owner of the Connection and transaction**. In that case, do not manually close a framework-provided connection in a way that breaks an active transaction; use the scope-management API specified by that framework. Try-with-resources remains appropriate for JDBC resources that your own code truly owns.

**Ownership matters more than forcing every object into try-with-resources.**

## 8. Connection Pools and Request Scope

### 8.1. The Phrase "Close the Connection" Has Two Meanings

With unpooled `DriverManager.getConnection`, `Connection.close` normally closes the JDBC/physical resource. With a pooled `DataSource`, `close` on the connection wrapper typically **returns the logical connection to the pool** for another request, while the physical connection is kept for reuse.

Thus, the production rule remains **always close the logical Connection on time**, even when the pool does not actually close the network socket.

### 8.2. Pool Leaks Are More Dangerous Than a Slow Query

If code borrows 10 connections from a 10-slot pool and fails to return them, the 11th request may block until timeout even though the database is healthy. Leaks frequently appear in exception/early-return branches — the exact places where try-with-resources helps most.

Measure:

- Active/idle/pending connections from pool metrics.
- Connection borrow duration.
- SQL duration and number of open result sets/cursors.
- Execution errors and close errors.
- Transaction commit/rollback outcomes.

Do not rely on garbage collection to return connections to the pool on time.

### 8.3. Who Owns the Connection?

| Source | Common Owner | How to Close |
| --- | --- | --- |
| Repository calls `dataSource.getConnection()` itself | That repository/method | TWR around Connection |
| Framework transaction context provides Connection | Framework/transaction manager | Follow framework contract; do not close arbitrarily |
| Method receives Connection from caller | Caller or explicit contract | Do not close in callee if not owned |
| Test double Connection | Test harness | TWR and assertions per mock contract |

A method receiving `Connection c` from a caller **must not automatically** close it: the caller may still need it for a multi-statement transaction. Ownership should be clearly documented in the API.

### 8.4. Do Not Hold a Connection in a Singleton Field

`private final Connection connection` living for the lifetime of a service can become a contention point, hold unexpected transaction state, and bypass connection pooling. Usually keep `DataSource` in the repository, then borrow and return connections per required scope.

## 9. Subtleties with ResultSet, Statement, and I/O

### 9.1. ResultSet Can Be Closed by Statement Re-execution

`Statement.executeQuery`, `execute`, or moving to the next result can close the current `ResultSet` managed by the statement. Thus:

```java
ResultSet old = statement.executeQuery("SELECT id FROM a");
ResultSet newer = statement.executeQuery("SELECT id FROM b");
// old has normally already been closed when statement executed the second query.
```

This is an illustrative snippet **without proper cleanup** to highlight lifetime. In production, use separate statements/appropriate scopes and close resources properly.

### 9.2. getGeneratedKeys Also Returns a ResultSet

After an insert, `statement.getGeneratedKeys()` returns a `ResultSet`. It must be read and closed within its proper scope just like an `executeQuery` result set. Failing to close the generated keys cursor can cause leaks.

```java
try (ResultSet keys = statement.getGeneratedKeys()) {
    while (keys.next()) {
        long generatedId = keys.getLong(1);
        // Save ID into DTO/result.
    }
}
```

This is an illustrative snippet; the statement must be prepared with a driver-supported generated-key mode and the method must handle `SQLException`.

### 9.3. BLOB/CLOB/Streams Depend on ResultSet and Connection

If code obtains an `InputStream` or `Reader` from column data, the lifetime of the streaming data may depend on the cursor and connection. Do not send a lazy-reading stream outside try-with-resources and close the ResultSet/Connection before the caller reads it.

When returning bytes/text is needed, process/read the data within scope, or transfer ownership of the entire resource chain through an abstraction with an explicit `close`.

### 9.4. No Need to Close Everything Twice

`ResultSet.close` and `Statement.close` define behavior when already closed per Javadoc. However, in normal code, avoid calling close manually and then closing again via TWR unless specifically required; that creates noise and can confuse ordering/logging.

To keep scopes clear, write resource declarations and let Java close them automatically.

### 9.5. Not Every SQL Statement Has a ResultSet

`executeUpdate` returns a row count, not a `ResultSet`. `execute` may return a result set or an update count, requiring appropriate logic for each case. **Do not fabricate a dummy ResultSet just to have three resources in TWR**; only close what was actually created and is owned by you.

### 9.6. ResultSet Metadata Is Not a ResultSet

`ResultSetMetaData` is a metadata information abstraction; do not assume it has `close()` like `ResultSet`. Read metadata within the ResultSet scope when needed, and do not force every JDBC object into try-with-resources if it does not implement `AutoCloseable`.

### 9.7. closeOnCompletion Does Not Auto-Commit

Closing a Statement when its last ResultSet closes **does not** mean the transaction committed. Commit/rollback belongs to the Connection or transaction manager; do not conflate cursor lifecycle with transaction finalization.

## 10. Runnable Java 17+ Program Without a Real Database

To test **Java try-with-resources semantics and JDBC interface contracts** without depending on a server/driver, `JdbcResourceLifecycleDemo.java` uses a **dynamic proxy** implementing minimal `Connection`, `PreparedStatement`, and `ResultSet`.

This is a **test double**: it simulates returning one row named "Ada" and records the order of `close` calls. It does **not** verify that a real JDBC driver/database executes SQL properly, does not test network/pool behavior, and does not implement every JDBC method. When testing real SQL queries, use a configured test database/driver or appropriate integration tests.

The demo covers:

1. Running a repository method calling `prepareStatement`, `setLong`, `executeQuery`, `next`, and `getString`.
2. Exiting try-with-resources and verifying **ResultSet, PreparedStatement, Connection** closed in reverse order.
3. Creating another test double whose `close` on **all three resources** intentionally throws `SQLException`.
4. Inside the try body, intentionally throwing `SQLException("body failure")`.
5. Verifying the body exception stays primary, all three `close` calls are attempted, and there are exactly three suppressed exceptions in closing order.
6. Printing six deterministic status lines.

### 10.1. Full Code: JdbcResourceLifecycleDemo.java

```java
import java.lang.reflect.InvocationHandler;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

public final class JdbcResourceLifecycleDemo {
    @FunctionalInterface
    interface ConnectionSupplier {
        Connection open() throws SQLException;
    }

    private static void check(boolean condition, String reason) {
        if (!condition) throw new AssertionError(reason);
    }

    static List<String> findNames(ConnectionSupplier source, long customerId)
            throws SQLException {
        List<String> names = new ArrayList<>();
        try (Connection connection = source.open();
             PreparedStatement statement = connection.prepareStatement(
                     "SELECT name FROM customers WHERE id = ?")) {
            statement.setLong(1, customerId);
            try (ResultSet results = statement.executeQuery()) {
                while (results.next()) {
                    names.add(results.getString("name"));
                }
            }
        }
        return names;
    }

    static final class Session implements InvocationHandler {
        final List<String> closeOrder = new ArrayList<>();
        final boolean failClose;
        final Connection connection;
        final PreparedStatement statement;
        final ResultSet results;
        private boolean firstRow = true;

        Session(boolean failClose) {
            this.failClose = failClose;
            connection = proxy(Connection.class);
            statement = proxy(PreparedStatement.class);
            results = proxy(ResultSet.class);
        }

        private <T> T proxy(Class<T> type) {
            return type.cast(Proxy.newProxyInstance(
                    type.getClassLoader(), new Class<?>[] {type}, this));
        }

        @Override
        public Object invoke(Object proxy, Method method, Object[] arguments)
                throws Throwable {
            String methodName = method.getName();
            if ("prepareStatement".equals(methodName)) return statement;
            if ("setLong".equals(methodName)) return null;
            if ("executeQuery".equals(methodName)) return results;
            if ("next".equals(methodName)) {
                boolean result = firstRow;
                firstRow = false;
                return result;
            }
            if ("getString".equals(methodName)) return "Ada";
            if ("close".equals(methodName)) {
                String type;
                if (proxy == connection) type = "Connection";
                else if (proxy == statement) type = "PreparedStatement";
                else type = "ResultSet";
                closeOrder.add(type);
                if (failClose) throw new SQLException("close " + type);
                return null;
            }
            if ("toString".equals(methodName)) return "JDBC test double";
            throw new UnsupportedOperationException(
                    "Test double: " + methodName);
        }
    }

    public static void main(String[] args) throws Exception {
        Session normal = new Session(false);
        List<String> names = findNames(() -> normal.connection, 7);
        check(names.equals(List.of("Ada")), "query row result");
        check(normal.closeOrder.equals(
                        List.of("ResultSet", "PreparedStatement", "Connection")),
                "resources must close in reverse order");
        System.out.println("query mapped = Ada");
        System.out.println(
                "close order = ResultSet,PreparedStatement,Connection");

        Session failures = new Session(true);
        SQLException primary = null;
        try (Connection c = failures.connection;
             PreparedStatement st = c.prepareStatement("SELECT 1");
             ResultSet rs = st.executeQuery()) {
            check(rs != null, "expected test ResultSet");
            throw new SQLException("body failure");
        } catch (SQLException expected) {
            primary = expected;
        }
        check(primary != null
                        && "body failure".equals(primary.getMessage()),
                "body exception must remain primary");
        check(failures.closeOrder.equals(
                        List.of("ResultSet", "PreparedStatement", "Connection")),
                "failed closes should still run in order");

        Throwable[] suppressed = primary.getSuppressed();
        check(suppressed.length == 3,
                "all close failures must be suppressed");
        List<String> messages = Arrays.stream(suppressed)
                .map(Throwable::getMessage).toList();
        check(messages.equals(List.of(
                        "close ResultSet", "close PreparedStatement",
                        "close Connection")), "suppressed close order");

        System.out.println("body exception stayed primary = true");
        System.out.println("three close exceptions suppressed = true");
        System.out.println("all close attempts performed = true");
        System.out.println("checks = PASS");
    }
}
```

### 10.2. Compile and Run Commands

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 JdbcResourceLifecycleDemo.java
java JdbcResourceLifecycleDemo
```

Compiled without warnings and ran successfully on JDK 17. **Exact stdout:**

```text
query mapped = Ada
close order = ResultSet,PreparedStatement,Connection
body exception stayed primary = true
three close exceptions suppressed = true
all close attempts performed = true
checks = PASS
```

No real SQL database was connected in this test run. The test double only verifies method calls and Java resource lifecycles; when using a real driver, add connection, query, and transaction/pool behavior tests appropriate for the environment.

### 10.3. Why Use a Proxy Instead of Building a Fake Database?

`Connection`, `Statement`, and `ResultSet` have many required methods. Dynamic proxies allow a test double to implement only the methods invoked in the demo and record `close` calls in order. This fits testing **Java's mechanism** without external dependencies.

It is not recommended to use this incomplete test double as a replacement for a database in integration tests; it does not test SQL syntax, isolation, cursor behavior, or JDBC driver protocols.

### 10.4. Why Test the Primary Exception When the Body Fails?

If both the query and close fail, it is crucial that **the root cause of the body execution failure is not replaced** just because cleanup also failed. `getSuppressed()` preserves the cleanup errors for observation/diagnosis.

In the demo, the primary exception has the message "body failure"; the errors closing the result, statement, and connection appear in order in the suppressed array.

### 10.5. What Has This Test Not Proven?

It has **not** tested:

- Pool returning the logical Connection to the pool.
- Server-side cursors on a specific database.
- Commit/rollback in a real transaction.
- Correct SQL parameter binding against a real schema.
- Whether statement re-execution closes the current ResultSet per driver behavior.
- Network timeouts or socket/server disconnect errors.

Those belong in separate integration/contract tests once the project has an appropriate driver and database.

## 11. Testing Strategy for Production JDBC Code

### 11.1. Unit Tests

For repositories allowing injection of `DataSource` or `ConnectionSupplier`:

- Test that SQL is prepared and parameters are bound properly.
- Test mapping `ResultSet` to DTOs.
- Test resource closing on the success path.
- Test resource closing when query/mapping throws an exception.
- Test close ordering and suppressed exceptions when needed.
- Test not returning a closed ResultSet outside scope.

Dynamic proxies/mocks are suitable for assertions that do not need a real DB.

### 11.2. Integration Tests with a Real Database

Use a DB/driver matching the project's environment to verify:

- Actual SQL results and schema.
- Transaction commit/rollback, isolation, locks, and timeouts.
- Pool checkout/checkin and connection leak detection.
- Cursor/LOB streaming and resource closing.
- SQLState/vendor error codes that may occur.
- Prepared statement caching and driver behavior if used by the project.

Mocked unit tests **do not replace** real DB tests.

### 11.3. Load Testing for Connection Leaks

Under load, measure active/idle/pending connections and checkout durations. A repository can pass unit tests and still leak when an async callback or stream retains references. Designs need clear ownership boundaries along error or cancellation paths.

### 11.4. Do Not Rely on Driver Close Counts as a Universal Invariant

JDBC specifies some close operations as no-ops when already closed, and `statement.close` closes the current ResultSet. Drivers/pools may perform internal cleanup differently. Java-layer tests should assert **the close calls made by owned code** when mocking, rather than claiming every backend receives exactly three close network messages in the same order.

## 12. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not closing ResultSet | May hold cursors/buffers long-term | Short TWR scope |
| Only closing Connection when query succeeds | Exception branch leaks connection | TWR wrapping entire operation |
| Returning ResultSet from method then closing Statement | Caller receives a closed cursor | Map DTO within scope |
| Using `Statement` with concatenated SQL input | SQL injection | `PreparedStatement` + bind |
| Thinking ResultSet only auto-closes on explicit rs.close | JDBC also auto-closes on statement close/re-execute | Understand dependencies + close explicitly when helpful |
| Thinking closing ResultSet auto-closes Connection | No such guarantee | Owner closes Connection separately |
| Thinking `closeOnCompletion` auto-commits transaction | Unrelated to commit | Commit/rollback via Connection |
| Enabling closeOnCompletion then reusing Statement | Statement may already be closed | Use only if lifecycle fits |
| Using `try(Connection)` while forgetting Statement | Statement resources may live until connection closes | Declare PS/RS in TWR |
| Closing resources in declaration order | Wrong dependency order | TWR closes in reverse order |
| Catching exceptions only to ignore them | Loss of diagnostics and hides primary error | Propagate/log per policy |
| Ignoring getSuppressed | Misses cleanup failures | Inspect suppressed alongside primary |
| Confusing getNextException with getSuppressed | Fails to find error in the right place | Understand JDBC exception chain |
| Closing Connection thinking it always rolls back | Active transaction outcome is implementation-defined | Explicit commit/rollback |
| Putting commit in finally | May commit failed partial work | Commit on success branch |
| Not rolling back when partial update fails | Inconsistent data | Transaction rollback |
| Using TWR on framework-owned Connection | May break active transaction | Respect ownership contract |
| Singleton Connection across all requests | Contention/state/leak risk | Pool per-scope checkout |
| Not closing pooled Connection to keep socket open | Exhausts pool | Close logical wrapper to return to pool |
| Thinking Connection.close always closes physical socket | Pools usually reuse physical DB links | Understand pool provider |
| Using ResultSet after Statement re-execution | Old cursor usually closed | Proper scopes and statements |
| Not closing getGeneratedKeys | Result set/cursor leak | TWR with generated keys |
| Returning lazy Stream backed by closed cursor | Read failure after scope | Map within scope or clear ownership |
| Sharing mutable PreparedStatement across threads | Parameter/result races | Per-operation statement |
| Using SQL mocks and claiming real DB works | Mocks lack engine/driver | Integration test |
| Ignoring close SQLException | Cleanup errors masked | Propagate/telemetry, suppressed |
| Forgetting pool metrics | Leaks go unobserved | Checkout/active/pending metrics |
| Using JVM GC as lifecycle management | Non-deterministic | TWR/explicit owner |
| Neglecting cancellation/error paths | Leaks when request is canceled | TWR wrapping entire flow |

## 13. Exercises with Answers

### Exercise 1 — Three Resources

Which JDBC objects should have explicit closing scopes for a simple query?

**Answer:** `Connection`, `Statement`/`PreparedStatement`, and `ResultSet`, according to operation ownership. TWR supports `AutoCloseable` for all three.

### Exercise 2 — Close Order

A TWR declares `Connection c`, `PreparedStatement ps`, `ResultSet rs` in that order. Upon exiting scope, what is the close order?

**Answer:** `rs.close()` → `ps.close()` → `c.close()`.

### Exercise 3 — Early Return

A method executes `return` inside the ResultSet block because there are no rows. Are resources automatically closed?

**Answer:** Yes. TWR closes resources upon leaving scope before the return completes.

### Exercise 4 — Init Failure

`getConnection()` succeeds, `prepareStatement()` throws an error. Is the created Connection automatically closed?

**Answer:** Yes. TWR closes previously initialized resources that succeeded.

### Exercise 5 — Auto-closing ResultSet

If `Statement.close()` is called while a current ResultSet exists, does JDBC close the ResultSet?

**Answer:** Yes, the current ResultSet is closed by the statement per Javadoc. TWR on ResultSet still makes the scope shorter and clearer.

### Exercise 6 — getMoreResults

A Statement executes multiple results. Can you always continue using the old ResultSet after fetching a new result?

**Answer:** Not by default. Execution/getMoreResults has semantics that close the current result depending on mode; follow the contract and driver support.

### Exercise 7 — TWR with Parameters

Why do production examples usually nest the `ResultSet` block inside the PS/Connection block?

**Answer:** Because parameters must be bound on `PreparedStatement` **before** calling `executeQuery()`, and the ResultSet should close right after reading finishes.

### Exercise 8 — closeOnCompletion

What is `closeOnCompletion()` used for?

**Answer:** Requests that the statement close itself once all dependent result sets have closed; it does not automatically close the Connection or commit the transaction.

### Exercise 9 — Statement Producing No ResultSet

`closeOnCompletion()` was called, but the statement execution returns no ResultSet. Must the statement close immediately because of this feature?

**Answer:** No; per Javadoc, when an execution creates no ResultSet, the call has no such auto-closing effect.

### Exercise 10 — Body Exception

The SQL body throws an error, and then closing ResultSet also throws an error. Which exception is primary?

**Answer:** The body error is primary; the close error is added to `getSuppressed()`.

### Exercise 11 — Multiple Close Errors

ResultSet, Statement, and Connection close all throw errors after a body failure. Does TWR stop after the first ResultSet close?

**Answer:** No. Java continues attempting to close the remaining resources; cleanup errors are attached as suppressed.

### Exercise 12 — Next Exception

Is `SQLException.getNextException()` the exact same thing as `Throwable.getSuppressed()`?

**Answer:** No. NextException is the JDBC exception chain; suppressed holds secondary errors attached to the primary via Java exception handling.

### Exercise 13 — Auto-commit False

`c.setAutoCommit(false)` was called and operations succeeded; code only exits TWR without committing. Are changes guaranteed to be committed?

**Answer:** No. An active transaction on close has an implementation-defined outcome; explicit commit/rollback is required.

### Exercise 14 — Rollback

The second query in a transaction fails. Should you commit in `finally`?

**Answer:** No. Roll back per the error policy before closing the Connection; commit only when the entire transaction succeeds.

### Exercise 15 — Connection Pool

In an application with a pool, what does `Connection.close()` normally do?

**Answer:** Returns the logical connection to the pool for reuse; it does not necessarily close the physical DB socket immediately.

### Exercise 16 — Framework Ownership

A framework supplies a Connection participating in a framework-managed transaction. Should a repository always close it itself?

**Answer:** Do not close arbitrarily. Follow the framework's ownership/transaction contract.

### Exercise 17 — Returning ResultSet

`loadRows` returns a `ResultSet`, but `PreparedStatement` closes before the method returns. Can the caller use that cursor?

**Answer:** No, it shouldn't. Closing the statement closes its current ResultSet; return a DTO/list mapped inside the scope.

### Exercise 18 — getGeneratedKeys

An insert returns generated keys via a `ResultSet`. Must this result be closed?

**Answer:** Yes, it should be read and closed within an appropriate TWR scope.

### Exercise 19 — Lazy Stream

A Stream reading from a ResultSet is returned outside after TWR closes the connection. What is the risk?

**Answer:** When the lazy stream is evaluated, the resources are already closed. Map within scope or use a streaming abstraction that retains ownership and closes properly.

### Exercise 20 — Cross-Thread PreparedStatement

Should a single global mutable PreparedStatement be used across multiple concurrent requests?

**Answer:** Not recommended. Parameters, current result, and lifetime can race. Use statements scoped to individual operations.

### Exercise 21 — No Database

A test using Proxy successfully records close order. Does that prove production SQL runs properly on PostgreSQL/MySQL?

**Answer:** No. It only verifies TWR semantics and interface calls; integration tests with a real driver/database are required.

### Exercise 22 — Testing a Query with Zero Rows

Inside a TWR method, `rs.next()` immediately returns false. Does an empty ResultSet cause TWR to skip closing?

**Answer:** No. TWR closes resources even when there are no rows.

### Exercise 23 — isClosed

Does `Connection.isClosed()==false` guarantee the socket to the database is healthy?

**Answer:** No. Use provider-supported validation/real operations; do not treat `isClosed` as a sufficient health check.

### Exercise 24 — ResultSet.close Failure

If `ResultSet.close` throws `SQLException` while Statement/Connection `close` succeed, can TWR still throw?

**Answer:** Yes. If the body had no error, the close SQLException can become primary; handle/log per policy.

## 14. Project Adoption Checklist

- [ ] Identify **who owns** each Connection/Statement/ResultSet.
- [ ] Prefer `DataSource`/pool and short connection scopes in servers.
- [ ] Use `PreparedStatement` + bound parameters for input instead of string-concatenated SQL.
- [ ] Declare resources in `try(...)` for automatic closing.
- [ ] Close in dependency order: ResultSet → Statement → Connection.
- [ ] Use TWR even when code has early returns or may throw exceptions.
- [ ] Understand that successfully created resources still close when a later resource fails to initialize.
- [ ] Read the entire needed ResultSet and map to DTOs within scope.
- [ ] Do not return a ResultSet/lazy Stream whose resource owner has closed.
- [ ] Do not hold a global mutable PreparedStatement cross-thread.
- [ ] Understand `statement.close` closes the current ResultSet; explicit early closing is still fine.
- [ ] Know `closeOnCompletion`, and do not enable it automatically if reusing the statement later.
- [ ] Close the ResultSet from `getGeneratedKeys` when present.
- [ ] Do not treat `close()` as a substitute for commit/rollback.
- [ ] With `autoCommit=false`, explicitly commit on success and roll back on error before closing.
- [ ] If rollback fails, preserve suppressed/telemetry without masking the primary error.
- [ ] Distinguish `getSuppressed`, `getNextException`, and `getCause`.
- [ ] Do not swallow significant close SQLExceptions.
- [ ] Do not manually close a Connection owned by a transaction framework.
- [ ] Always return logical pooled Connections promptly via close per provider.
- [ ] Monitor pool active/idle/pending, checkout duration, and leak metrics.
- [ ] Test happy path, early return, init failure, body failure, and close failure.
- [ ] Test close order with unit doubles, and test real SQL separately with a database.
- [ ] Do not use GC as a cleanup mechanism.
- [ ] Do not use deprecated/legacy APIs when modern Java provides TWR/current JDBC.

## 15. Official Java SE Documentation

- [Java SE 17 — Connection](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Connection.html): `close`, transactions, autoCommit, commit/rollback, `isClosed`.
- [Java SE 17 — Statement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/Statement.html): `close`, closing current ResultSet, `closeOnCompletion`, `getMoreResults`.
- [Java SE 17 — PreparedStatement](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/PreparedStatement.html): parameter binding and queries/updates.
- [Java SE 17 — ResultSet](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/ResultSet.html): `next`, `close`, cursor, and dependency on Statement.
- [Java SE 17 — SQLException](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/java/sql/SQLException.html): SQLState, vendor code, and `getNextException`.
- [Java SE 17 — AutoCloseable](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/AutoCloseable.html): `close()` contract for try-with-resources.
- [Java SE 17 — Java Language Specification, try-with-resources](https://docs.oracle.com/javase/specs/jls/se17/html/jls-14.html#jls-14.20.3): initialization/closing order and suppressed exceptions.
- [Java SE 17 — DataSource](https://docs.oracle.com/en/java/javase/17/docs/api/java.sql/javax/sql/DataSource.html): abstraction for acquiring connections and provider configuration.

## 16. Summary

To write clear JDBC code that is safe regarding resource lifecycles, place `Connection`, `PreparedStatement/Statement`, and `ResultSet` inside **try-with-resources** so Java **closes them in reverse declaration order** and never skips cleanup on return, exceptions, or resource initialization failures. Use `PreparedStatement` for parameterized SQL, read data within the ResultSet scope, and **return mapped DTOs**, not an already-closed cursor.

`Statement.close()` automatically closes the current ResultSet, but explicitly closing the ResultSet makes the scope and release timing clearer. `Statement.closeOnCompletion()` is a current Java 7 API for when you genuinely want the statement to close alongside its dependent result sets — not a way to auto-close Connections or commit.

For **transactions**, commit or roll back **before closing the Connection**; do not leave the transaction outcome to implementation-defined close behavior. For **connection pools**, close typically returns the logical connection to the pool; you must still call close according to ownership. When multiple errors occur, Java preserves the body error as primary and stores close errors via **suppressed exceptions** for thorough investigation.

Finally, JDBC test doubles can prove **Java's** closing semantics, but verifying real driver/SQL/transaction/pool behavior still requires integration tests with an actual database. All of these principles remain important in **Java 17+ and current Java releases**.
