# Closing Connections, Statements, and Result Sets with try-with-resources

A Java application calls a database to read customer information. Each request may create a `Connection`, a `PreparedStatement`, and a `ResultSet`. If these objects are not closed at the right time, the application can hold onto connection sessions, database-side cursors, and connection pool slots, even after business logic has finished. The visible consequences are slow responses, many requests waiting for connections, and connection pool exhaustion errors.

This lesson belongs to the **Connections and Resources** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners will design the JDBC resource lifecycle in Java using **try-with-resources**, identify who is responsible for closing each resource, distinguish `close()` from commit/rollback, and know how to handle both success paths and exceptions. This is the foundation of reliable persistence in applications dealing with queries, transactions, concurrency control, and connection error handling.

## 1. Three Critical JDBC Resources

| Resource | Purpose | Usually created via | What can happen if not closed |
| --- | --- | --- | --- |
| **`Connection`** | Connection session, SQL execution context, and transaction | `dataSource.getConnection()` | Occupies a pool slot, holds session resources, and may leave transactions open |
| **`Statement` / `PreparedStatement`** | Sends SQL statements, holds statement state and parameters | `connection.prepareStatement(sql)` | Holds statements, cursors, or driver/server resources |
| **`ResultSet`** | Iterates returned rows and columns | `statement.executeQuery()` | Holds buffers or cursors and prolongs connection hold time |

`PreparedStatement` is a type of `Statement`, generally preferred because it supports typed parameter binding and reduces SQL injection risks. All of the above implement `AutoCloseable` under the JDBC API, so they can be declared inside `try-with-resources`.

Per JDBC, closing a `Statement` also closes its current `ResultSet`; closing a `Connection` may render dependent resources unusable. However, **explicitly declaring and closing each resource** ensures early release and shows readers the exact ownership scope. Do not rely on cascading closes as your sole management mechanism.

~~~mermaid
flowchart TD
    A[DataSource] -->|getConnection| B[Connection]
    B -->|prepareStatement| C[PreparedStatement]
    C -->|executeQuery| D[ResultSet]
    D --> E[Close ResultSet]
    E --> F[Close PreparedStatement]
    F --> G[Close Connection / return to pool]
~~~

One connection can execute multiple statements sequentially within the same transaction. The diagram illustrates the release order once a query has finished.

## 2. Why Can't We Rely on the Garbage Collector?

The garbage collector handles Java memory, not giving the application a deterministic time to release JDBC sessions and return connections to the pool. Some drivers have cleanup mechanisms for unreferenced resources; that is not a contract an application should rely on.

For example, the method below easily leaks resources:

~~~java
public String findNameBad(DataSource dataSource, long id)
        throws SQLException {
    Connection connection = dataSource.getConnection();
    PreparedStatement statement = connection.prepareStatement(
            "SELECT name FROM customers WHERE id = ?");
    statement.setLong(1, id);
    ResultSet result = statement.executeQuery();

    if (result.next()) {
        return result.getString("name"); // Does not close resources.
    }
    return null;                         // Does not close resources.
}
~~~

Even if three `close()` calls are added at the end of the method, an early `return` or exceptions thrown by `prepareStatement()`, `executeQuery()`, or `result.next()` can still bypass cleanup. Manual `finally` blocks can solve this, but nested resource layers and exceptions during closing make the code verbose and error-prone.

If a pool has 10 connections and 10 requests forget to return their connections, the 11th request may wait or time out even when the database is not overloaded. Resource management is part of **reliability and performance**, not just a memory issue.

## 3. How Does try-with-resources Work?

Since Java 7, a `try` block can declare objects implementing `AutoCloseable`:

~~~java
try (ResourceA a = openA();
     ResourceB b = openB(a);
     ResourceC c = openC(b)) {
    use(c);
}
~~~

Java automatically invokes `close()` when leaving the block, whether the block runs to completion, executes an early `return`, or throws an exception. If creating resource `c` fails, Java still closes `b` and `a` that were already created successfully.

**Resources close in the reverse order of initialization:** `c`, then `b`, then `a`. This fits JDBC well: close `ResultSet` first, followed by `PreparedStatement`, and finally `Connection`.

In Java 9 and later, a previously declared variable can appear in the resource header if it is `final` or *effectively final*:

~~~java
Connection connection = dataSource.getConnection();
try (connection) {
    // Use connection.
}
// connection is closed; do not continue using it.
~~~

While that syntax is valid, for simple JDBC it is better to declare directly inside `try` so no code sits between acquiring the connection and protecting its lifecycle:

~~~java
try (Connection connection = dataSource.getConnection()) {
    // Use connection.
}
~~~

## 4. Complete Example: Reading Data with Three Resources

The following method accepts a `DataSource` and returns Java data independent of JDBC:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

public final class CustomerRepository {
    private final DataSource dataSource;

    public CustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Optional<String> findNameById(long id) throws SQLException {
        String sql = "SELECT name FROM customers WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setLong(1, id);

            try (ResultSet result = statement.executeQuery()) {
                if (result.next()) {
                    return Optional.ofNullable(result.getString("name"));
                }
                return Optional.empty();
            }
        }
    }
}
~~~

Things to observe:

1. `Connection` is provided by `DataSource` and declared in the outer block.
2. `PreparedStatement` is created from that exact connection; `id` is passed via `setLong()` instead of string concatenation in SQL.
3. The inner block opens `ResultSet` **after** parameters have been set on the statement.
4. `return` inside the block does not skip cleanup: Java closes the result set, statement, and connection upon leaving scope.
5. If executing SQL, reading columns, or closing resources throws an error, created resources are handled per `try-with-resources` rules.

All three resources can be written concisely in a single block when statement configuration before execution is not needed:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT id, name FROM customers");
     ResultSet result = statement.executeQuery()) {
    while (result.next()) {
        // Read each row.
    }
}
~~~

Both approaches are valid. The nested block style is easier to read for parameterized queries or statement configuration such as `setFetchSize()`.

## 5. Lifetime of ResultSet and Returned Data

`ResultSet` depends on the statement, connection, and query execution state. Returning a `ResultSet` from a method and then closing the statement/connection is an **ownership** bug:

~~~java
public ResultSet findCustomersBad(DataSource ds) throws SQLException {
    try (Connection connection = ds.getConnection();
         PreparedStatement statement = connection.prepareStatement(
                 "SELECT id, name FROM customers")) {
        return statement.executeQuery(); // Leaving scope closes statement.
    }
}
~~~

When the caller invokes `result.next()`, the statement and connection may already be closed. A safer approach is to **read and map data within the same try scope**:

~~~java
public record CustomerRow(long id, String name) {}

public List<CustomerRow> listCustomers(DataSource ds) throws SQLException {
    List<CustomerRow> rows = new ArrayList<>();
    try (Connection connection = ds.getConnection();
         PreparedStatement statement = connection.prepareStatement(
                 "SELECT id, name FROM customers ORDER BY id");
         ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            rows.add(new CustomerRow(
                    result.getLong("id"),
                    result.getString("name")));
        }
    }
    return rows;
}
~~~

The illustrative snippet assumes `java.util.List` and `java.util.ArrayList` imports; `record` was introduced in Java 16. For older Java versions, use a regular DTO class.

If the data is large, do not force collecting all rows into a `List`. You can process row by row while `ResultSet` is alive, use pagination, or design a streaming object **with an explicit resource-closing contract**. A lazy `Stream` returned after the connection closes suffers from the exact same problem as `ResultSet`.

### Sequential Reading and Fetch Size

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(
             "SELECT id, balance FROM accounts WHERE active = ?")) {
    ps.setBoolean(1, true);
    ps.setFetchSize(200);
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long accountId = rs.getLong("id");
            java.math.BigDecimal balance = rs.getBigDecimal("balance");
            processAccount(accountId, balance);
        }
    }
}
~~~

`setFetchSize(200)` is a **hint to the driver**, not a guarantee that memory is strictly limited to 200 rows or that streaming is always enabled. Some drivers have requirements regarding transactions, auto-commit, or cursors for batch fetching. Consult driver documentation and observe actual behavior.

Do not hold a cursor open and make HTTP calls or run prolonged computations on each iteration. The connection remains held; in some configurations, it also holds snapshots, transactions, or server resources.

## 6. Writing Data: Still Must Close Without a ResultSet

`INSERT`, `UPDATE`, and `DELETE` statements usually use `executeUpdate()`. Even without calling `executeQuery()`, the statement and connection still need to be released:

~~~java
public int changeEmail(DataSource ds, long id, String email)
        throws SQLException {
    try (Connection c = ds.getConnection();
         PreparedStatement ps = c.prepareStatement(
                 "UPDATE customers SET email = ? WHERE id = ?")) {
        ps.setString(1, email);
        ps.setLong(2, id);
        return ps.executeUpdate();
    }
}
~~~

Note the affected row count: `0` may mean no matching record was found, `1` means exactly one customer was updated by primary key. In transactional applications, whether writes commit together depends on transaction boundaries, not whether the statement has been closed.

### Generated Keys ResultSet Must Also Be Closed

An `INSERT` retrieving database-generated IDs can return results via `getGeneratedKeys()`:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(
             "INSERT INTO customers(name) VALUES (?)",
             java.sql.Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, "An");
    if (ps.executeUpdate() != 1) {
        throw new SQLException("Failed to create customer");
    }
    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("Database did not return new key");
        }
        long newCustomerId = keys.getLong(1);
        // Use ID before keys leaves scope.
    }
}
~~~

Support for generated keys and result set contents depends on the driver/DB. Whether results come from `executeQuery()` or `getGeneratedKeys()`, the same lifecycle principle applies.

## 7. Connection Pools: Close Usually Means Returning the Connection

With a pooled `DataSource`, calling `getConnection()` typically **borrows a logical connection**. Calling `close()` on a borrowed connection usually returns it to the pool to reuse the physical connection if still valid; it does not necessarily close the TCP socket to the DB.

~~~mermaid
sequenceDiagram
    participant R as Java Request
    participant P as Connection pool
    participant D as Database
    R->>P: getConnection()
    P-->>R: Borrowed connection
    R->>D: Execute SQL
    D-->>R: Result
    R->>P: close()
    Note over P: Return to pool or discard if invalid
~~~

Three durations to distinguish:

| Duration | Measurement interval | Why monitor it |
| --- | --- | --- |
| **Query duration** | From query execution to completion | Slow SQL, lock waits, I/O waits |
| **Connection hold time** | From borrowing connection to returning to pool | Pool exhaustion even when SQL is fast |
| **Transaction duration** | From transaction start to commit/rollback | Locks, snapshots, or transaction state being held |

For example, a pool has 20 connections. If 20 requests open connections and each waits 5 seconds on an external HTTP API outside the DB, the 21st request may wait on the pool even though the database is nearly idle. **`try-with-resources` prevents forgetting to close, but the `try` scope must be placed properly** so connections are not held during non-DB work.

Increasing pool size only helps if there is evidence the database can handle more load; it is no substitute for fixing leaks or narrowing connection borrow scopes.

## 8. Close Does Not Automatically Commit or Rollback

`Connection.close()` ends usage of the connection; it is **not synonymous** with `commit()` or `rollback()`. When auto-commit is disabled and a transaction is left open when closing the connection, behavior can vary by driver, pool, and DB. Do not rely on an implicit outcome.

Example lacking transaction resolution:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    // UPDATE ...
    // Forgot both commit and rollback.
}
~~~

Proper design is to **commit when all steps succeed**, or **rollback when an error occurs**, and only then end the connection borrow scope.

### JDBC Example: Money Transfer in One Transaction

The following code focuses on resources and transactions, assuming both accounts belong to the same transaction-supporting database and `balance` uses exact decimal arithmetic:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (amount == null || amount.signum() <= 0 || fromId == toId) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection c = dataSource.getConnection()) {
            c.setAutoCommit(false);
            try {
                // Close statements before committing.
                try (PreparedStatement debit = c.prepareStatement(
                             "UPDATE accounts SET balance = balance - ? " +
                             "WHERE id = ? AND balance >= ?");
                     PreparedStatement credit = c.prepareStatement(
                             "UPDATE accounts SET balance = balance + ? " +
                             "WHERE id = ?")) {
                    debit.setBigDecimal(1, amount);
                    debit.setLong(2, fromId);
                    debit.setBigDecimal(3, amount);
                    if (debit.executeUpdate() != 1) {
                        throw new IllegalStateException("Insufficient balance");
                    }

                    credit.setBigDecimal(1, amount);
                    credit.setLong(2, toId);
                    if (credit.executeUpdate() != 1) {
                        throw new IllegalStateException(
                                "Destination account does not exist");
                    }
                }
                c.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

Here both statements share one connection and one transaction. If crediting fails, the debit must roll back. Statements are closed before commit; if closing a statement throws an error, the catch branch also has a chance to roll back.

Limitations to understand:

- `setAutoCommit(false)` changes commit behavior; with a pool, use standard configuration so the connection returns in a properly reusable state.
- If the connection drops during `commit()`, the transaction outcome **may be indeterminate**. Calling rollback afterward is an attempt to clean up state, not proof the transaction did not commit. Critical operations need unique request IDs and reconciliation before retrying.
- The illustrative code omits ledgers, transfer deduplication, and security rules of real financial systems.
- Closing a connection does not undo side effects already emitted to external systems such as email or payment gateways.

## 9. Exceptions During Close and Suppressed Exceptions

Closing a statement, result set, or connection can also throw `SQLException`. Suppose the main SQL statement fails, and then `statement.close()` also fails. If a manual `finally` block is written carelessly, the close error can mask the original error.

`try-with-resources` handles this via **suppressed exception** rules:

1. The error occurring inside the `try` block is preserved as the primary exception.
2. Errors thrown while automatically closing resources are attached to `getSuppressed()` of the primary exception.
3. If the `try` body succeeds without error but closing fails, the first close error becomes the primary exception; subsequent close errors may be suppressed.

Tracing example:

~~~java
try (Connection c = dataSource.getConnection();
     PreparedStatement ps = c.prepareStatement(
             "SELECT id FROM products");
     ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        // Process row.
    }
} catch (SQLException failure) {
    System.err.println("Primary error: " + failure.getMessage());
    for (Throwable secondary : failure.getSuppressed()) {
        System.err.println("Secondary close error: " + secondary.getMessage());
    }
    throw failure;
}
~~~

In real applications, use a logger, request ID, and proper tracing info while avoiding logging sensitive data. Never unconditionally ignore close errors, as they may reflect connection or driver failures.

If `prepareStatement()` fails while initializing the second resource, Java still closes the previously created connection. That guarantee is hard to uphold reliably when calling `close` only at the end of a method.

Do not use `return` inside `finally`, as it can discard results or mask earlier exceptions.

## 10. Who Owns the Resource?

Practical rule: **the component that creates or is granted ownership of a resource is responsible for closing it**. With JDBC inside a framework, the connection may belong to the transaction manager rather than an individual small repository.

| Usage pattern | Lifecycle manager | How to handle |
| --- | --- | --- |
| Repository calls `dataSource.getConnection()` itself | Repository borrows connection | Use `try-with-resources` for connection, statement, result set |
| Service opens connection, passes down to repository | Service/caller | Repository closes statements/result sets it creates, **never closes** the passed connection |
| Spring `JdbcTemplate` | Framework/transaction manager | Let the framework manage JDBC resources per contract |
| Container-managed JPA `EntityManager` | Container/framework | Do not manually close the entity manager/connection of a managed transaction |
| Ownership-transferring streaming API | Caller if explicitly specified by API | Caller must close the returned `AutoCloseable` |

### Repository Receiving a Connection from a Service

~~~java
public int debit(Connection connection, long id, BigDecimal amount)
        throws SQLException {
    try (PreparedStatement ps = connection.prepareStatement(
            "UPDATE accounts SET balance = balance - ? " +
            "WHERE id = ? AND balance >= ?")) {
        ps.setBigDecimal(1, amount);
        ps.setLong(2, id);
        ps.setBigDecimal(3, amount);
        return ps.executeUpdate();
    }
    // Do not close connection: service/caller owns the transaction.
}
~~~

If the repository closes this connection, the service cannot continue writing the rest of the transaction. A common design mistake is mixing two method styles: methods that **acquire and close their own connection** with methods that **accept a connection belonging to the caller's transaction**.

### When the Application Uses Spring

`JdbcTemplate` and Spring's transaction-aware utility APIs know how to participate in transactions according to the transaction manager configuration. Manually calling `dataSource.getConnection()` and `close()` inside a Spring-managed transaction without using compatible mechanisms may prevent queries from joining the expected transaction or corrupt the connection lifecycle.

With Spring, prefer framework-managed APIs; when direct JDBC access inside a Spring transaction is necessary, follow the contract of `DataSourceUtils`/the corresponding transaction manager. Never assume every obtained `Connection` is owned by the repository to close at will.

## 11. Asynchronous Processing and Streaming ResultSets

Keeping a `ResultSet` alive across multiple threads or after the repository method returns usually makes ownership hard to control.

- Do not return a lazy `Stream<T>` from a method that has already closed the connection.
- Do not launch an async task reading a `ResultSet` and exit the `try` block before the task finishes reading.
- Do not use the same connection concurrently across multiple threads if the driver/contract does not guarantee it.
- Do not keep cursors open while waiting on HTTP, users, or lengthy computations.

If an API truly requires streaming, there must be a clear **closing contract**: who borrows the connection, who closes it if the user stops halfway, how to cancel the query, how to handle errors, and the maximum duration to hold the cursor. For common workflows, stable keyset pagination and batch reading are usually simpler.

## 12. Monitoring Leaks and Long-Held Connections

Resource leaks do not always produce errors on the exact request that leaked. They can surface as gradually increasing wait times hours later:

| Symptom | Likely cause | Investigation direction |
| --- | --- | --- |
| Pool always has many active connections | Connection not returned or held too long | Track borrow duration, requests/traces, and acquisition paths |
| `getConnection()` timeout | Pool exhaustion or overloaded database | Measure pending/idle/active, acquisition latency |
| Many `idle in transaction` sessions | Open transaction doing no work | Find code paths missing commit/rollback or holding transactions across long tasks |
| Growing DB-side cursor/statement counts | `ResultSet`/`Statement` still open | Inspect resource scopes, streaming, and driver |
| "Connection is closed" error | Resource closed before use | Check ownership and async paths |
| Fast queries, slow API | Holding connection for non-DB processing or pool wait | Compare query duration, connection hold time, and request latency |

Some connection pools have a **leak detection threshold**: it warns when a connection is held longer than the threshold. This warning does not necessarily prove a leak, since legitimate long queries or transactions can trigger it too. Investigate the cause and verify whether the resource is returned after the request completes.

Useful metrics include active/idle/pending connection counts, connection acquisition wait time, connection hold time, transaction duration, lock waits, and timeout counts. Attach correlation IDs to tie metrics back to specific execution paths.

## 13. Testing Success, SQL Errors, and Close Errors

To verify resource lifecycles, test both normal cases and exceptions:

| Scenario | What to verify |
| --- | --- |
| Results present and early `return` | ResultSet, statement, and connection are all closed |
| Zero rows | Returns empty result and resources are still released |
| Error during `prepareStatement()` | Already-acquired connection is still closed |
| Error during `executeQuery()` or `result.next()` | All opened resources are closed |
| Error while mapping rows to DTOs | Cleanup is not skipped and no orphaned cursors remain |
| Processing error alongside `close()` error | Primary exception is preserved, close error is in `getSuppressed()` |
| Transaction fails on second SQL statement | Rolls back and returns connection to pool |
| Multiple consecutive pool requests | Active connections return to normal levels after each turn |

You can use a fake `AutoCloseable` to see the closing order without needing a database:

~~~java
final class DemoResource implements AutoCloseable {
    private final String name;

    DemoResource(String name) {
        this.name = name;
        System.out.println("open " + name);
    }

    @Override
    public void close() {
        System.out.println("close " + name);
    }
}

try (DemoResource a = new DemoResource("Connection");
     DemoResource b = new DemoResource("Statement");
     DemoResource c = new DemoResource("ResultSet")) {
    System.out.println("use");
}
~~~

Output:

~~~text
open Connection
open Statement
open ResultSet
use
close ResultSet
close Statement
close Connection
~~~

The example only illustrates Java syntax. To test real JDBC, use integration tests against a database and pool close to your deployment environment; mocks cannot prove transaction, cursor, or driver behavior.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `return` before manual `close()` | Leaks on early-exit paths | Place resources inside `try-with-resources` |
| Closing connection only at end of request | Holds statements/result sets too long | Narrow the scope of each resource |
| Returning `ResultSet` from a repository with a closed connection | Caller accesses expired resources | Map to DTOs or define clear streaming ownership |
| Closing a connection passed in by caller | Breaks caller's transaction | Only close statements/result sets created by the method |
| Relying on garbage collector | Unpredictable pool exhaustion | Close intentionally, do not wait for GC |
| Treating `close()` as commit | Indeterminate transaction state | Commit/rollback explicitly |
| Swallowing close exceptions | Loses resource error trace | Preserve primary exception, inspect suppressed, and log properly |
| Waiting on HTTP while borrowing connection | Pool waits and increased latency | Shorten connection usage scope |
| Allowing two threads to share a connection arbitrarily | Races, cursor and driver errors | Separate connections/transactions per task |
| Repository borrowing another connection in an atomic use case | SQL statements do not share a transaction | Use service/framework-managed transaction boundaries |

## 15. Exercise: Fix a Leaking Method

Consider the code:

~~~java
public List<String> loadNames(DataSource ds) throws SQLException {
    Connection c = ds.getConnection();
    PreparedStatement ps = c.prepareStatement(
            "SELECT name FROM customers WHERE active = ?");
    ps.setBoolean(1, true);
    ResultSet rs = ps.executeQuery();

    List<String> names = new ArrayList<>();
    while (rs.next()) {
        names.add(rs.getString("name"));
    }
    rs.close();
    ps.close();
    c.close();
    return names;
}
~~~

Identify the leak paths when `prepareStatement()`, `executeQuery()`, or `rs.getString()` throws an error. Then rewrite it with `try-with-resources`, ensuring the final result is a `List<String>` independent of JDBC.

One solution:

~~~java
public List<String> loadNames(DataSource ds) throws SQLException {
    List<String> names = new ArrayList<>();
    try (Connection c = ds.getConnection();
         PreparedStatement ps = c.prepareStatement(
                 "SELECT name FROM customers WHERE active = ?")) {
        ps.setBoolean(1, true);
        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                names.add(rs.getString("name"));
            }
        }
    }
    return names;
}
~~~

Assume appropriate Java/JDBC imports. The fixed method closes resources on both success and failure paths, including errors occurring during statement creation or while reading rows.

## 16. Things to Remember

- **Close `Connection`, `Statement`, and `ResultSet`** with `try-with-resources` when managing JDBC manually; `close()` executes in reverse order of initialization.
- **`ResultSet` lives within the scope of its statement/connection.** Return mapped Java data or define an explicit streaming contract.
- **Connection pools need connections returned** via `close()` on time; narrow borrow scopes to reduce pool waits and contention.
- **Close does not replace commit/rollback.** When `autoCommit=false`, transactions must be ended intentionally.
- **Identify resource ownership.** Repositories do not manually close connections managed by a service or framework.
- **Close exceptions also merit attention.** `try-with-resources` preserves the primary exception and attaches close errors as suppressed exceptions.
- **Test failure paths as well.** Simply running a successful query once does not prove the resource lifecycle is correct.

Correct JDBC lifecycle management helps Java applications use connection pools stably, release cursors and statements promptly, and keep transactions within necessary scopes. `try-with-resources` solves resource closing at the language level; persistence design still requires clear ownership boundaries, transaction scopes, and error-handling strategies.
