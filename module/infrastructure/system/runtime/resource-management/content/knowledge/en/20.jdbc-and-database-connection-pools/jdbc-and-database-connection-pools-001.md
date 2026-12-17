# Ownership of DataSource, Connection, Statement, and ResultSet

## Why does JDBC require clear ownership?

A JDBC query involves multiple nested resources: the application acquires a `Connection` from a `DataSource`, creates a `Statement` or `PreparedStatement`, executes SQL, and receives a `ResultSet`. Each resource has its own lifecycle and depends on its parent resource. Forgetting to close a `ResultSet`, `Statement`, or `Connection` can cause the application to hold cursors, server-side statements, sockets, and connection pool slots longer than necessary.

In an application using a connection pool, the `Connection` returned by `DataSource.getConnection()` is typically a **logical connection handle**. `Connection.close()` usually returns the handle to the pool for reuse; it does not necessarily close the physical TCP connection to the database. The pool owns the physical connection and decides when to create, reset, evict, or close it.

Each resource needs a well-defined owner:

- The `DataSource`/pool has a lifecycle tied to the application or component.
- A `Connection` is borrowed by an operation/transaction and must be returned on time.
- A `Statement` is created from a connection and belongs to the operation executing the SQL.
- A `ResultSet` is created from a statement and belongs to the process of reading results.

Clear ownership helps prevent connection leaks, cursor leaks, using a connection after returning it to the pool, sharing JDBC objects across threads, and holding a transaction open while waiting on other I/O.

## 1. Ownership tree and lifecycle order

```mermaid
flowchart TD
    A[Application / service lifecycle] --> B[DataSource / connection pool]
    B --> C[Physical DB connections]
    B --> D[Logical Connection lease]
    D --> E[Statement / PreparedStatement]
    E --> F[ResultSet]
    F --> G[Read and map rows]
    G --> H[Close ResultSet]
    H --> I[Close Statement]
    I --> J[Commit / rollback and close Connection]
    J --> K[Pool resets and reuses or evicts physical connection]
    A --> L[Shut down pool after stopping incoming requests]
```

Typically, the closing order is the reverse of the creation order: `ResultSet` → `Statement` → `Connection`. When the application shuts down, the pool's owner closes the `DataSource`/pool after in-flight operations have been drained or cancelled according to the shutdown policy.

### 1.1. Role of each resource type

| Resource | Who creates/provides it | Responsible owner | When to close/return |
|---|---|---|---|
| `DataSource` | Application/container/configuration | Application or container managing the pool | Upon service/application shutdown |
| Physical connection | Driver/pool | Connection pool | On eviction, idle/max lifetime, error, or pool shutdown |
| Logical `Connection` | `DataSource.getConnection()` | Operation/transaction borrowing the connection | After commit/rollback and when no longer needed |
| `Statement` | `Connection.createStatement()` | Operation creating the statement | Immediately after executing and reading results |
| `PreparedStatement` | `Connection.prepareStatement()` | Operation creating the prepared statement | When no longer needed for execution/reuse in that scope |
| `ResultSet` | `Statement.executeQuery()` | Code reading the results | When finished reading or stopping early |

Some JDBC drivers automatically close the current `ResultSet` when the statement is closed or re-executed; closing a connection also closes its associated statements. This is JDBC's cascading close mechanism. Nevertheless, code should close each resource explicitly using try-with-resources so that lifecycles remain clear, cleanup errors are managed, and parent resources are not held longer than necessary.

## 2. DataSource outlives individual requests

`DataSource` is a factory that provides connections. In server applications, a single shared instance is typically created per database configuration and reused across many requests.

Do not create a new `DataSource` or connection pool per request. Doing so will:

- Create multiple independent pools, causing total connections to exceed the database budget.
- Increase TCP/TLS/authentication handshakes and socket churn.
- Degrade connection reuse.
- Complicate shutdown, metric monitoring, and leak detection.

### 2.1. Who closes the DataSource?

The JDBC `DataSource` interface does not define `close()` as a standard method. Pool shutdown lifecycle depends on the implementation/container:

- If the container/application server creates and manages the DataSource, the container is responsible for shutdown.
- If the application creates a concrete pool itself, the component owning that implementation must invoke the pool's shutdown/close API when the application stops.
- Do not call pool close from a repository or request handler.

HikariCP example:

```java
HikariDataSource dataSource = new HikariDataSource(config);
try {
    startApplicationServices(dataSource);
} finally {
    dataSource.close(); // Only the pool owner calls this at shutdown.
}
```

This example uses HikariCP's specific API; `close()` cannot be applied uniformly to every `DataSource` implementation. In a dependency injection framework, declare a bean/lifecycle hook so the framework closes the pool after stopping incoming requests and waiting for operations to finish.

### 2.2. Do not confuse DataSource with Connection

A `DataSource` typically lives for the lifetime of the service; a `Connection` lives only for a single operation or transaction. Storing a `Connection` in a singleton field to reuse across multiple requests is a design flaw: a connection holds transaction, isolation, auto-commit, warning, schema, and cursor state; it is not a thread-safe shared object.

## 3. Connection is a lease from the pool

### 3.1. Acquiring and returning a connection

```java
try (Connection connection = dataSource.getConnection()) {
    // Use the connection within the scope of this operation.
}
```

When `dataSource` is pooled, `getConnection()` acquires a connection lease. `close()` returns the logical connection to the pool. The pool may:

- Validate whether the connection is still healthy.
- Roll back any unfinished transaction according to pool policy.
- Reset auto-commit, isolation, read-only, schema/catalog, and pool-managed state.
- Return the physical connection to the idle pool.
- Evict the physical connection if it is broken or past its lifetime.

Exact reset behavior depends on the pool/driver. Code must still commit or roll back explicitly; do not rely on `close()` to decide transaction outcomes.

### 3.2. Do not use a connection after close

After calling `connection.close()`, the logical handle has been returned to the pool. Do not continue using it, even if the Java object reference still exists. The pool may already have handed the same physical connection to another operation via a different logical handle.

Do not store `Connection`, `Statement`, or `ResultSet` in caches, static fields, or singleton fields, or return them out of a repository. Return data mapped into DTOs/domain objects, or a streaming abstraction with explicit ownership/lifecycle.

### 3.3. A Connection should not be shared across threads

JDBC provides no general guarantee that a `Connection`, `Statement`, or `ResultSet` can be used concurrently by multiple threads. A connection has shared state: transaction, cursor, auto-commit, isolation, and currently executing commands. Two threads sharing it can interleave statements, commit/roll back the wrong transaction, or close each other's cursors.

Each operation/transaction should borrow its own connection from the pool. If multiple queries must be coordinated within the same transaction, execute them sequentially on the same connection within a single owner scope; do not pass the connection to another asynchronous task.

## 4. Statement and PreparedStatement belong to Connection

A `Statement` is created from a connection and used to execute SQL. `PreparedStatement` adds parameter binding and is typically the default choice for SQL with input data.

```java
String sql = "SELECT id, email FROM customer WHERE id = ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setLong(1, customerId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return new Customer(resultSet.getLong("id"),
                    resultSet.getString("email"));
        }
        return null;
    }
}
```

When exiting the scope, Java closes `ResultSet`, then `PreparedStatement`, then `Connection`. This matches the ownership relationship.

### 4.1. Parameter binding and SQL injection

Never concatenate user input directly into SQL:

```java
// Unsafe: userInput can alter SQL structure.
String sql = "SELECT * FROM customer WHERE email = '" + userInput + "'";
```

Use placeholders and parameter binding:

```java
String sql = "SELECT id, email FROM customer WHERE email = ?";
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, userInput);
    try (ResultSet resultSet = statement.executeQuery()) {
        // Map results.
    }
}
```

Parameter binding separates data from SQL syntax. Placeholders are typically used for values, not to substitute table names, column names, or keywords; dynamic SQL parts such as sort columns require an allowlist.

### 4.2. Statement timeout and cancellation

`Statement.setQueryTimeout(seconds)` asks the driver to limit statement execution time per the JDBC contract. A value of `0` typically means unlimited. Drivers/databases may differ in level of support and how queries are cancelled.

`Statement.cancel()` allows a thread to request cancellation of a currently executing statement if supported by the driver. Cancellation is best-effort; after cancelling, inspect error state, clean up `ResultSet`/statement, and check whether the connection is still usable. Do not close the entire `DataSource` to cancel a single query.

## 5. ResultSet is a cursor with a finite lifecycle

A `ResultSet` represents query results and typically maintains a cursor on the driver/database. It depends on the statement that created it; the statement depends on the connection.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT id, name FROM product WHERE active = ?")) {

    statement.setBoolean(1, true);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long id = resultSet.getLong("id");
            String name = resultSet.getString("name");
            processRow(id, name);
        }
    }
}
```

`next()` advances the cursor to the next row; it returns `false` when results are exhausted. Do not access a row after the result set has been closed or the cursor has been replaced.

### 5.1. Do not return ResultSet outside the repository

The following code creates an ownership bug:

```java
ResultSet findRows() throws SQLException {
    Connection connection = dataSource.getConnection();
    PreparedStatement statement = connection.prepareStatement("SELECT ...");
    return statement.executeQuery(); // Connection/statement no longer have a clear owner.
}
```

The caller does not know which resources to close and may use the result set after the connection has been closed. Instead, map rows inside the scope and return a completed DTO/list; for large datasets, use a streaming abstraction with an explicit `close()` that retains the connection/statement/result set until the consumer finishes.

### 5.2. Close ResultSet when stopping early

If only a few rows are needed, still close the result set as soon as enough data has been read. `try-with-resources` closes it when `break`, `return`, or an exception exits the block.

`Statement.setMaxRows()` can be used to limit the number of rows the driver returns per contract; however, this does not limit the byte size of each row or the total payload. Limit row count, large column size, and total data if a query can return large payloads.

## 6. try-with-resources and exception handling

### 6.1. Closing in reverse order

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql);
     ResultSet resultSet = statement.executeQuery()) {
    while (resultSet.next()) {
        consume(resultSet);
    }
}
```

Java closes resources in the reverse order of declaration. Since `ResultSet` depends on `Statement` and `Statement` depends on `Connection`, this order is appropriate.

Many drivers automatically close the current result set when the statement closes; closing the connection also closes statements. However, declaring each resource makes ownership easy to read and ensures cleanup in the smallest scope.

### 6.2. Exceptions on close

`close()` can throw `SQLException`. If the `try` body already threw an exception, the close error is retained as a suppressed exception. Do not catch and silently ignore all cleanup errors; log/record metrics with context and decide whether the pool needs to evict the connection.

Do not hold onto a connection just to retry closing indefinitely. With a pool, calling `Connection.close()` returns the logical handle; if the pool detects a broken physical connection, the pool will decide on eviction according to its implementation.

### 6.3. Avoid managing close manually with deeply nested finally blocks when unnecessary

`try-with-resources` reduces the risk of forgetting to close across multiple return/exception paths. If ownership must be transferred via a callback/streaming API, define clearly who calls close and when; do not let both caller and callee assume the other owns the resource.

## 7. Transactions and Connection ownership

A transaction belongs to a single connection. Statements executed on that connection participate in the same transaction when auto-commit is off.

### 7.1. Auto-commit

New JDBC connections typically default to `autoCommit=true`. Each completed statement is committed as a separate transaction per driver/database semantics.

When multiple SQL statements must succeed or roll back together, disable auto-commit, execute the statements on the same connection, and then commit:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateInventory(connection, productId, quantity);
        insertOrder(connection, orderId, productId, quantity);
        connection.commit();
    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

If a step fails, roll back before the connection is returned to the pool. After the transaction finishes, `close()` returns the connection lease to the pool. The pool typically resets state such as auto-commit upon return; verify the configuration/implementation and do not let transaction state leak to the next borrower.

### 7.2. Do not hold a transaction across network calls

Avoid making HTTP calls, sending emails, writing to object storage, or waiting on a message broker while a database transaction is open whenever possible. Long-running transactions hold connections and may hold row/table locks; slow downstreams cause database contention and pool exhaustion.

A better pattern is usually:

1. Open a short transaction, write a `PENDING` state and an outbox event.
2. Commit and return the connection to the pool.
3. Have a worker execute the network call outside the transaction.
4. Open a new transaction to update the result if the version/state is still valid.

For cross-system workflows, use outbox/saga/idempotency rather than holding a JDBC connection throughout remote waits.

### 7.3. Do not share a transaction across threads

A JDBC transaction does not automatically propagate to a new thread. If you submit a task to an executor while a connection is in a transaction, the child task should not use that connection concurrently. If the child task needs to query, it must have its own connection/transaction scope and independent commit semantics.

Avoid spawning nested tasks that wait for a new connection while the parent holds a connection for a long time; a small pool can suffer starvation when all connections are held by parents waiting on children to acquire connections.

## 8. Streaming ResultSet and memory management

Queries returning millions of rows should not default to mapping everything into a `List`. Streaming can reduce heap usage, but it holds the cursor, statement, and connection longer.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
             "SELECT id, payload FROM event_log ORDER BY id")) {

    statement.setFetchSize(500); // Hint; drivers may interpret this differently.

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            Event event = mapEvent(resultSet);
            process(event);
        }
    }
}
```

`setFetchSize()` is a hint to the driver for how many rows to fetch at a time; it is not a total row limit and does not guarantee that every driver streams the same way. Some drivers require specific transaction/autocommit settings or URL properties to use cursor/fetch streaming. Check the documentation for your deployed database/driver.

### 8.1. Streaming holds the connection longer

While the consumer processes each row, the connection remains leased. If `process(event)` makes a slow HTTP call or waits for user input, the connection and cursor can be held for a long time. Decouple by reading small batches into DTOs/a bounded queue and returning the connection before slow processing, if data semantics permit.

Do not rapidly read all results into an unbounded queue; the queue simply replaces a heap list with another backlog. Use a bounded queue and backpressure.

### 8.2. Limiting results

Apply:

- Pagination/keyset pagination for large exports.
- Max rows or page size.
- Max payload bytes and limits on BLOB/CLOB columns.
- Query timeout and overall deadline.
- Bounded downstream queues.
- Cancellation when the consumer no longer needs results.

Large offset pagination can be expensive for the database; keyset pagination is often more suitable when scanning sequentially along a stable key.

## 9. Connection pool manages physical connections

A connection pool keeps physical connections ready and issues logical handles to borrowers. The pool enables reuse of TCP/database sessions, but it is a finite resource that requires sizing.

Common configurations:

| Setting | Meaning |
|---|---|
| Maximum pool size | Maximum number of physical connections managed by the pool |
| Minimum idle | Minimum number of idle connections the pool tries to maintain |
| Connection/acquire timeout | How long a borrower waits for a connection |
| Idle timeout | Idle age before a connection may be evicted per pool semantics |
| Max lifetime | Maximum lifetime of a physical connection |
| Validation/keepalive | Checking or maintaining connections per driver/pool |
| Leak detection threshold | Threshold for logging a warning when a connection is borrowed too long in pools that support it |

Exact names and semantics depend on the pool. Do not treat `idleTimeout` as a query timeout; do not treat the pool's `connectionTimeout` as a TCP connect timeout.

### 9.1. Sizing the pool from the database budget

A database has a total connection limit. Subtract reservations for DBA/admin, replication, migration, monitoring, other services, and safety headroom before dividing the pool across application replicas.

\[
C_{application}=C_{database}-C_{reserved}-C_{otherServices}-C_{headroom}
\]

\[
C_{perReplica}\le\left\lfloor\frac{C_{application}}{N_{maxReplicas}}\right\rfloor
\]

For example, suppose a database allows 400 connections. Reserve 40 for admin/replication, 80 for other services, and 40 for headroom. The application has 240 connections remaining. If the maximum replica count (including rollout surge) is 6, the preliminary pool max must not exceed 40 connections per replica.

This is a combined limit. If an application has multiple `DataSource` instances, you must sum the pool sizes of all datasources per replica. Do not configure each pool independently while forgetting the shared DB budget.

### 9.2. A larger pool is not always faster

An oversized pool can cause the database to execute too many concurrent queries, increasing lock contention, context switching, memory usage, and latency. If the database can only handle 40 concurrent queries effectively, raising the pool to 200 can slow everything down.

Pool size should be based on throughput, connection hold time, query mix, DB CPU/IO, lock waits, and replica count. Monitor active/pending/idle counts and benchmark under realistic load.

### 9.3. Little's Law for estimating demand

A rough estimate of connections in active use:

\[
L=\lambda\times W
\]

Where `λ` is completed database operations per second and `W` is average connection hold time (seconds). For example, 120 operations/second with an average hold time of 0.1 seconds yields an average concurrency of roughly 12 connections.

This is not the final formula for setting pool max. You must add burst/headroom, account for p95/p99, long transactions, streaming queries, replica count, and DB limits. Reducing connection hold time is often more effective than increasing pool size indefinitely.

## 10. Timeouts in JDBC and connection pools

| Timeout | What it bounds | Common configuration |
|---|---|---|
| Pool acquire timeout | Wait time to acquire a logical connection from the pool | `connectionTimeout` or pool equivalent |
| Login/connect timeout | Time to open a new DB session/connection | `DataSource`/driver login timeout |
| Query timeout | Statement execution time per driver | `Statement.setQueryTimeout(seconds)` |
| Network timeout | Time waiting for DB response over a connection per JDBC/driver | `Connection.setNetworkTimeout(executor, ms)` |
| Transaction timeout | Maximum allowed lifetime of a transaction | Framework/transaction manager or DB policy |
| Idle timeout | Time a physical connection sits idle in the pool | Pool setting |
| Max lifetime | Maximum age of a physical connection | Pool setting |

These timeouts do not substitute for one another. Pool acquire timeout does not bound query execution once a connection is granted; query timeout does not bound time waiting for a connection from the pool.

### 10.1. Network timeout

`Connection.setNetworkTimeout(Executor, milliseconds)` is provided by JDBC to limit how long a connection or objects created from it wait for a database response per contract. The driver must support it; a timeout may mark the connection broken/closed so it cannot be reused.

Do not pass an already-shut-down executor for network timeout. Configure the executor according to driver/JDBC guidance and test timeout behavior.

### 10.2. Query timeout and cancellation

`setQueryTimeout()` accepts whole seconds; `0` usually means unlimited. Some drivers only send a cancellation request to the database, and the server may take additional time to stop. After a timeout/cancel, handle `SQLException`, roll back if a transaction is open, and return the connection according to the lifecycle.

### 10.3. Overall deadline

A request can spend time in pool acquire, query execution, reading the result set, and processing results. Track an overall deadline using a monotonic clock; before each step, compute remaining time and do not start a new query if the deadline has expired.

If a request is cancelled, invoke the appropriate cancellation API, close the result set/statement, and only return the connection after the operation has finished per driver contract. Do not release the connection lease merely because the caller stopped waiting.

## 11. Connection leaks and diagnostics

### 11.1. What is a connection leak?

A connection leak occurs when a borrower acquires a connection and fails to return it to the pool after the operation finishes. Common causes:

- Not closing the connection on exception/early return paths.
- Holding a connection in a field or cache.
- Returning a `ResultSet` out of scope, forcing the connection to stay alive.
- A streaming consumer hanging or failing to close.
- Performing long network/CPU work inside a transaction.
- Blocking on a lock while holding a connection.
- Cancelling a task without cleaning up statements/connections.
- Acquiring a second connection while holding the first and waiting on another task.

When the pool runs out of connections, new requests wait until acquire timeout even though the database may still be healthy. Pool metrics show active/leased hitting max and pending increasing.

### 11.2. Leak detection threshold

Some pools such as HikariCP support a leak detection threshold to log warnings when a connection is borrowed longer than the threshold. This is a diagnostic tool, not an automatic connection reclamation mechanism.

A valid long query or long streaming transaction can also exceed the threshold and trigger false-positive warnings. Inspect the borrow stack trace, hold duration, and actual activity before concluding there is a leak.

### 11.3. Metrics to monitor

| Metric | Signal |
|---|---|
| Active/leased connections | Number of connections currently held by borrowers |
| Idle connections | Number of ready physical connections |
| Pending threads/acquire | Requests waiting on the pool |
| Acquire latency/timeout | Pool lacking capacity or connections held too long |
| Connection usage duration | Which operations hold connections the longest |
| Query duration/timeout | Slow database processing |
| Transaction age | Transactions open too long |
| Leak detection warnings | Borrowers exceeding the hold threshold |
| Physical create/close/evict | Churn or broken connections |
| DB active sessions/lock wait | Distinguishing a small pool from database contention |

Do not look only at active connections. Combine pending, idle, acquisition latency, query latency, and database session/lock metrics to pinpoint the root cause.

## 12. Common ownership mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Creating a pool per request | Many physical connections and socket churn | Singleton/application-lifecycle DataSource |
| Closing DataSource in a repository | Breaks the shared pool | Only the owner/container shuts down the pool |
| Not closing Connection | Pool exhaustion | try-with-resources at the operation boundary |
| Not closing Statement/ResultSet | Cursors/driver resources held | Nested scopes, close in reverse order |
| Using Connection after close | Logical handle already returned to pool | Do not let resources escape owner scope |
| Sharing Connection across threads | Interleaved transaction/cursor/state | One connection per operation/transaction |
| Returning ResultSet externally | Caller does not control connection lifetime | Map DTOs or use a streaming scope with explicit close |
| Relying on close to auto-commit | Unclear transaction outcome | Explicit commit/rollback |
| Holding a transaction across HTTP | Connections/row locks held too long | Short transactions, outbox/saga |
| Sizing pool max from thread count | DB overloaded and contention rises | Size by DB budget and measured hold time |
| Confusing acquire timeout with query timeout | Queries can still run too long | Configure each phase separately |
| Assuming leak detector reclaims connections | Pool can still exhaust | Fix ownership/cleanup; use warnings to find call sites |

## 13. JDBC ownership review checklist

Before merging database access code, verify:

1. Who owns the DataSource and who closes the pool on shutdown?
2. Is the DataSource/pool reused rather than created per request?
3. Does every `getConnection()` have a try-with-resources or equivalent owner scope?
4. Is `Connection` ever stored in a field, cache, or passed to another thread?
5. Are Statement/PreparedStatement closed after the operation?
6. Is ResultSet closed and prevented from escaping the connection scope?
7. Does the transaction explicitly commit/roll back before returning the connection?
8. Is any network call, lock wait, or long CPU work executed inside a transaction?
9. Do queries/streaming bound rows, payload, fetch size, and deadline?
10. Are pool acquire, login/connect, query, and network timeouts kept distinct?
11. Does the sum of pool max across all datasources and all replicas fit within the DB connection budget?
12. Are active/idle/pending, acquisition latency, transaction age, and leak warnings monitored?
13. Does cancellation close statement/result set and return the connection only after the driver completes the operation?
14. Have exceptions, early returns, timeouts, rollbacks, shutdown, and pool exhaustion been tested?

## Conclusion

The `DataSource`/pool belongs to the application or container lifecycle; `Connection` is a lease belonging to an operation/transaction; `Statement` belongs to the connection; `ResultSet` belongs to the statement. Close resources in reverse order using try-with-resources, map data before exiting the scope, and never share JDBC objects across threads. With a pool, `Connection.close()` usually returns the logical handle to the pool rather than closing the physical socket.

Explicitly commit/roll back transactions, keep transactions short, avoid network calls while holding a connection, bound streaming and queries, and size all pools according to the database budget at maximum replica count. Monitor active/idle/pending, acquisition latency, query/transaction duration, and leak warnings to detect pool exhaustion. Clear ownership ensures connections, cursors, and physical sessions are reclaimed promptly, preventing leaks and keeping runtime resources stable.
