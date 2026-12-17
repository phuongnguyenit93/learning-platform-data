# Closing Logical Connections and Returning Them to the Pool

In applications using a JDBC connection pool, a call to `dataSource.getConnection()` usually does not open a new TCP connection to the database. The pool hands the application a logical connection representing a physical connection managed by the pool. When the application calls `Connection.close()`, the wrapper typically ends the current borrow, cleans up necessary state, and returns the physical connection to the pool for another request to use.

Therefore, `close()` is a mandatory part of the connection lifecycle. If close is forgotten, the connection remains in an active state even though the query has finished; the pool gradually runs out of connections, and new requests must wait or time out. If closed with wrong ownership, the application might close a shared pool or cause a connection to be returned while another task is still using it.

This lesson belongs to the **RUNTIME_RESOURCE_MANAGEMENT** module: learning to manage application runtime resources including CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers. Learners control allocation and reclamation lifecycles, set timeouts, enforce load limits, monitor JVM/container metrics, and handle bottlenecks or leaks. The focus here is distinguishing a logical connection from a physical connection and returning connections to the pool at the right time.

## 1. Logical connection vs. physical connection

When using JDBC directly without a pool:

~~~text
Application
    |
    | DriverManager / DataSource
    v
JDBC Connection
    |
    v
Database socket/session
~~~

When using a pool:

~~~text
Application
    |
    | dataSource.getConnection()
    v
Logical Connection / Proxy
    |
    v
Connection Pool
    |
    +---- Physical JDBC Connection A ---- Database session
    |
    +---- Physical JDBC Connection B ---- Database session
    |
    +---- Physical JDBC Connection C ---- Database session
~~~

The pool holds physical connections and hands a logical handle to the borrower. The handle may be a proxy/wrapper intercepting calls such as close, commit, rollback, setAutoCommit, and Statement creation.

| Concept | Meaning | Who manages the lifecycle |
|---|---|---|
| Logical connection | Handle the application receives when borrowing from the pool | The code borrowing the connection must close it |
| Physical connection | Actual connection/session to the database | Managed by the pool/driver |
| DataSource/pool | Factory and manager of physical connections | Managed by the application/container |
| Statement/ResultSet | Resources created from a connection | The code using them must close them |

When using a pool, `connection.close()` usually does not close the database socket immediately. It returns the logical connection to the pool. Without a pool, close typically closes the physical connection or releases driver-managed resources.

Do not infer implementation details solely from the `Connection` type because proxies and wrappers still implement the standard JDBC interface. The application should follow the contract: the borrower always closes the handle after use; the pool is responsible for deciding whether to retain or discard the physical connection.

## 2. Why close immediately after completion?

Connections are a finite resource. A physical connection may hold:

- A database session and server-side state.
- Sockets/file descriptors in both the application process and the database.
- An active transaction, locks, or snapshot.
- Prepared statements/caches/session state.
- Memory in the driver and pool.
- A slot within the database's concurrency limit.

Suppose a pool has 20 connections. If 20 requests borrow connections and forget to close them, the 21st request cannot acquire a connection even though the previous 20 queries finished. The application will see pending borrowers rise, high acquire latency, and timeout errors.

Closing early right after finishing database work lets the pool reuse the connection and reduces transaction/lock hold time. Do not hold a connection while making HTTP calls, sending messages, waiting on a queue, or performing long computations if that work does not need the database.

## 3. Use try-with-resources

This is the default way to ensure logical connections are closed on both success and exception paths:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement(
                     "select id, name from customer where id = ?")) {
    statement.setLong(1, customerId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            return new Customer(
                    resultSet.getLong("id"),
                    resultSet.getString("name"));
        }
    }
}
~~~

Upon exiting the block, Java closes ResultSet, PreparedStatement, and Connection in the reverse order of declaration. If a statement or mapping throws an exception, the resources are still closed. If multiple close operations throw exceptions, the primary exception is preserved and cleanup errors are added as suppressed exceptions.

Declaring multiple resources in try-with-resources clarifies lifetime ordering. If a ResultSet is needed outside the block, extract the required data into independent objects before closing; do not return a ResultSet or a stream backed by a connection that has already been returned to the pool.

### 3.1. Closing in ownership order

Typically:

1. Close ResultSet after reading finishes.
2. Close Statement/PreparedStatement.
3. Close Connection to return the lease to the pool.

Closing a connection generally triggers closing any Statements and ResultSets still attached to it per JDBC contract/driver behavior. Still, closing child resources explicitly makes lifetimes clear and avoids holding cursors/server-side resources longer than needed.

Do not close the DataSource/pool in a request handler. A shared DataSource belongs to the application lifecycle, not to an individual request.

## 4. Transactions must finish before close

With auto-commit enabled on a connection, each statement is usually committed separately according to driver/database rules. When auto-commit is disabled, the application controls the transaction and must commit or roll back explicitly.

Do not rely on the pool's default behavior when a connection is closed with an unfinished transaction. The outcome of closing a connection with an active transaction can be implementation-dependent; pools usually roll back to avoid handing an incomplete transaction to the next borrower, but the application must manage transactions properly itself.

### 4.1. Commit on success, rollback on error

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        updateAccount(connection, fromId, -amount);
        updateAccount(connection, toId, amount);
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
~~~

This example is simplified to illustrate transaction boundaries. In production code, clearly define which business exceptions trigger rollback, handle ambiguous commit failures, and do not blindly retry non-idempotent transactions. try-with-resources still closes the logical connection after the transaction has committed or rolled back.

### 4.2. Do not hold a transaction across external non-database work

Avoid:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    updateOrder(connection);
    callRemotePaymentService();
    publishMessage();
    connection.commit();
}
~~~

HTTP calls or message publishing can be slow, time out, or retry while the connection and transaction remain held. This reduces pool capacity and can hold database locks for a long time.

Prefer short transactions: write the necessary changes, commit, close the connection, and then perform external work. If an event must be guaranteed to publish along with the transaction, consider a transactional outbox or an appropriate idempotent protocol rather than holding the connection while waiting on a broker.

## 5. Resetting state before returning to the pool

A connection carries session state. A borrower may modify:

- Auto-commit.
- Transaction isolation.
- Read-only mode.
- Catalog/schema.
- Holdability.
- Network timeout.
- Client info or driver-specific session variables.
- Warnings, savepoints, or transaction state.

If a previous borrower's state leaks to the next borrower, the subsequent request may run at the wrong isolation level, unexpectedly in read-only mode, or against the wrong schema.

Pools typically snapshot initial state and reset certain properties when the logical connection closes. The exact list depends on the pool, driver, and configuration. Do not assume all custom session variables are reset automatically.

### 5.1. Do not arbitrarily reset after close

Do not invoke setters on a logical connection after it has been closed. Some wrappers throw SQLException; some implementations may no longer represent the borrowed physical connection.

If the application alters schema/session variables, restore them while the connection is still borrowed, or use a pool-supported reset/init SQL mechanism. Verify behavior against pool documentation and integration tests with the actual driver.

### 5.2. Transaction state must be handled first

Resetting auto-commit does not replace rollback. If a transaction is open, toggling auto-commit or closing may have driver-dependent semantics. The safe sequence is to end the transaction via explicit commit/rollback before closing.

Never return a connection to the pool with an unfinished transaction, even if the pool has defensive rollback mechanisms.

## 6. How does a connection pool handle returning a connection?

A pool typically tracks states/groups:

- **Idle:** physical connections ready for a borrower.
- **Active/in-use:** connections currently used by a borrower.
- **Pending borrowers:** threads waiting for a connection.
- **Evicted/broken:** physical connections that need to be discarded and recreated.

Basic flow:

~~~text
getConnection()
      |
      v
Pool issues logical handle
      |
      v
Application uses connection
      |
      v
Connection.close()
      |
      v
Pool reclaims logical handle
      |
      +---- reset state + validate connection ----> Idle
      |
      +---- broken/invalid connection ------------> Evict physical connection
~~~

When a borrower calls close, the pool may:

1. Mark the logical handle closed so the borrower cannot keep using it.
2. Check transaction status or roll back if required by the implementation.
3. Reset connection state managed by the pool.
4. Clear warnings/statement state and release auxiliary resources.
5. Return the physical connection to the idle queue if valid.
6. Wake up a waiting borrower.

This is a conceptual model. Ordering and reset details depend on the pool. If reset fails or the connection is marked broken, the pool usually evicts the physical connection rather than reusing it.

## 7. Do not accidentally close the DataSource or pool

A DataSource is usually created once at application/container scope and shared across many requests/repositories. A request only borrows a Connection:

~~~java
try (Connection connection = dataSource.getConnection()) {
    performQuery(connection);
}
~~~

Do not create a pool and close it on every request, nor call an implementation-specific close API after each query. The standard `DataSource` interface does not implement `AutoCloseable` in general; some pools expose their own close method. Only the application shutdown coordinator or the component owning the pool should call that API.

During shutdown:

1. Stop accepting new requests/jobs.
2. Wait for active borrowers to finish within a deadline.
3. Handle cancelled tasks and open transactions.
4. Close the pool using the implementation's API.
5. Record still-active connections or shutdown timeouts.

Do not close the pool while other requests are still borrowing connections.

## 8. Connection is not an arbitrarily thread-shared object

A JDBC Connection typically represents a session with mutable transaction and session state. JDBC does not guarantee that all drivers allow multiple threads to use the same Connection safely at the same time.

Practical rules:

- Each unit of work/transaction borrows its own connection.
- Use a connection on one thread/task at a time.
- Do not store a connection in a static field or shared singleton.
- Do not pass a connection to an async callback and close it on another thread before the callback completes.
- Do not let a child task continue using a connection after the parent task has returned it to the pool.

If an async task needs DB access, that task should borrow and close a connection within its own scope. Do not pass a single logical connection across multiple executor tasks without an explicit ownership and transaction protocol.

## 9. Do not hold a Connection while waiting on network or queues

An active connection reduces pool capacity even when the thread is not running a query. For example:

~~~java
try (Connection connection = dataSource.getConnection()) {
    Customer customer = loadCustomer(connection, id);
    waitForRemoteService();
    writeAuditRecord(connection, customer);
}
~~~

If the remote service is slow, the connection remains held. Under many requests, the pool can exhaust connections even though database queries are very fast.

Split the work:

~~~java
Customer customer;
try (Connection connection = dataSource.getConnection()) {
    customer = loadCustomer(connection, id);
}

waitForRemoteService();

try (Connection connection = dataSource.getConnection()) {
    writeAuditRecord(connection, customer);
}
~~~

Splitting transactions can alter data consistency semantics. If business logic requires a consistent snapshot, explicitly design transaction boundaries, optimistic version checks, or an outbox; do not hold a connection across a network wait just to avoid designing consistency.

## 10. Statement and ResultSet also need closing

Closing the connection is not a reason to skip cleaning up child resources. Statements can hold server cursors, prepared statements, result sets, buffers, or protocol state.

Use nested try-with-resources:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement("select id from orders")) {
    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processId(resultSet.getLong(1));
        }
    }
}
~~~

For batches/updates, close the statement immediately upon completion. Do not store a ResultSet in a field or return a ResultSet from the repository layer; convert to independent DTO/domain objects while the connection is still open.

## 11. Distinguishing close, abort, and pool eviction

These operations serve different purposes:

| Operation | Meaning |
|---|---|
| `Connection.close()` | Ends the logical handle; with a pool, usually returns the lease to the pool |
| `Connection.abort(executor)` | Requests aborting the connection per JDBC API; pool/driver may discard the physical connection |
| Pool eviction | Pool removes a physical connection from the reusable set |
| DataSource/pool close | Shuts down the lifecycle of the pool and the connections it manages |

Do not use `abort()` as a normal way to return a connection. It is meant for situations requiring connection cancellation; exact semantics depend on driver/pool. Do not invoke vendor APIs to close the underlying physical connection behind a proxy, as that can corrupt pool bookkeeping.

If a connection encounters a network error or a SQLState indicating a broken session, let the pool/driver mark it broken via the proper integration. If the application unwraps the physical connection and closes it directly, the pool might still view the logical handle as active or idle while the socket is gone.

## 12. `isClosed()` does not test whether a connection is alive

`Connection.isClosed()` typically reflects whether the logical handle has been closed. It is not a comprehensive check of whether the database session is still active or the network path is healthy.

`Connection.isValid(timeout)` is the JDBC API to check connection validity within a timeout, but it can incur network/database work and its behavior depends on the driver. Pools usually have their own validation mechanisms such as a test query or JDBC validation. Do not manually call validation before every query if the pool already manages it.

Do not hold a connection long-term and repeatedly check `isClosed()` to decide reuse. Borrow a connection for the proper scope, handle SQLException, close it, and let the pool manage the physical lifecycle.

## 13. Timeouts and limiting connection hold time

There are different types of timeouts:

| Timeout | What it controls |
|---|---|
| Connection acquisition timeout | Time waiting for the pool to grant a logical connection |
| Statement/query timeout | Time a statement is allowed to execute per driver/database |
| Network/socket timeout | Time waiting on network operations per driver |
| Transaction timeout | Time a transaction is allowed to exist per framework/database |
| Pool max lifetime | Maximum age of a physical connection before the pool replaces it |
| Leak detection threshold | Threshold for warning that a connection has been held too long |

Do not confuse leak detection threshold with a timeout that automatically closes connections. Many pools only log a warning when a connection is held too long; they do not necessarily reclaim a connection currently in use by the application.

Set an acquisition timeout so requests do not wait indefinitely when the pool is exhausted. Set appropriate query/network timeouts and ensure exception paths roll back/close. Monitor connection hold time (borrow duration), not just query time.

## 14. Connection leaks and how to detect them

A connection leak occurs when code borrows a connection and does not return it to the pool in time. Causes:

- Not using try-with-resources.
- Early returns or exception paths skipping close.
- Callbacks holding a connection after the request finishes.
- Connections stored in fields/static collections.
- Cancelled tasks where resource cleanup fails to run.
- Transactions waiting too long on remote calls or queues.
- Unwrapping/closing physical connections causing the pool to lose track of handles.

Key metrics:

- Active, idle, and total connections.
- Pending borrowers and acquisition timeout count.
- Acquire latency p50/p95/p99.
- Borrow duration and count of connections exceeding the leak threshold.
- Connection creation/destroy/eviction rates.
- Query/transaction duration.
- Rollback count on close or state reset failures if provided by the pool.

If active connections stay near max pool size while database query times are low, look for connection hold time outside queries. Thread dumps can show threads waiting on HTTP, queues, locks, or futures while still holding connections.

## 15. Handling invalid connections or close failures

`close()` can throw SQLException. Do not silently ignore this error because the pool may fail to reclaim the logical handle or clean up a problematic physical connection.

In try-with-resources, if the query already threw an exception and close also fails, the close error is attached as a suppressed exception. When logging, record both the primary exception and suppressed exceptions.

If close fails:

1. Preserve the primary business/query exception.
2. Log the close failure along with SQLState/vendor code.
3. Let the pool/driver handle eviction per contract.
4. Do not manually call close/abort repeatedly via an unwrapped physical handle.
5. Monitor active count and pool pending after the incident.

Do not retry close indefinitely. Calling close multiple times on different wrappers has varying semantics; let a single owner handle cleanup exactly once.

## 16. Repository example returning DTOs, not JDBC resources

Repositories should keep Connection, Statement, and ResultSet inside the method:

~~~java
public Optional<Customer> findById(long id) throws SQLException {
    String sql = "select id, name from customer where id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, id);

        try (ResultSet resultSet = statement.executeQuery()) {
            if (!resultSet.next()) {
                return Optional.empty();
            }

            Customer customer = new Customer(
                    resultSet.getLong("id"),
                    resultSet.getString("name"));
            return Optional.of(customer);
        }
    }
}
~~~

The method returns an object independent of the connection. When the caller receives the DTO, the logical connection has already been closed and returned to the pool. The caller cannot accidentally retain a ResultSet or session state.

If streaming many rows is required, the API must make lifetimes explicit: the stream/iterator owns the connection and the caller is required to close it. Alternatively, use a callback-scoped API so consumption happens inside the resource scope; avoid returning a lazy stream without an explicit close mechanism.

## 17. Common mistakes

1. **Thinking `Connection.close()` always closes the physical socket:** with a pool, it usually returns the logical handle to the pool.
2. **Not closing because you assume the pool auto-reclaims:** the pool cannot reuse a lease that is still active.
3. **Closing the DataSource on every request:** destroys the shared pool.
4. **Closing before an async callback finishes:** another task uses a handle already returned to the pool.
5. **Not committing/rolling back before close:** leaves transactions unfinished and relies on implementation-specific cleanup.
6. **Holding a connection during HTTP calls or queue waits:** exhausts the pool even when the DB is idle.
7. **Sharing one Connection across multiple threads:** races on transaction and session state.
8. **Returning ResultSet/Statement out of a repository:** resources outlive the connection scope.
9. **Using `isClosed()` as a health check:** logical state does not prove the network/session is healthy.
10. **Treating leak detection as auto-reclaim:** many pools only warn.
11. **Unwrapping and closing the physical connection directly:** breaks pool management.
12. **Ignoring SQLException from close:** hides cleanup/eviction failures.
13. **Increasing max pool size to cure a leak:** increases database pressure and only delays pool exhaustion.
14. **Setting timeouts only on queries:** acquisition and connection hold times can still be excessive.

## 18. Checklist for returning connections to the pool

- Every `getConnection()` call has a single owner responsible for closing it.
- Connections are used within the short scope of a unit of work/transaction.
- try-with-resources wraps Connection, Statement, and ResultSet.
- Commit on success, roll back on failure before closing.
- Do not rely on pool reset as a substitute for transaction management.
- Do not hold connections while waiting on networks, queues, or other tasks.
- Do not pass connections to callbacks after the owner has closed them.
- Do not share a single connection across threads.
- Do not close DataSource/pool from requests/repositories.
- Do not unwrap and close the underlying physical connection beneath the pool.
- Acquisition/query/network timeouts are distinguished and properly configured.
- Monitor active/idle/pending, acquire latency, and borrow duration.
- Understand leak detection as an implementation-dependent warning, not default auto-close.
- Close failures and suppressed exceptions are recorded.
- Load tests verify connections return to the pool across success, exception, rollback, and cancellation paths.

Closing a logical connection on time is returning a finite resource lease. When borrowers use try-with-resources, explicitly finish transactions, close child resources, avoid holding connections across non-database work, and let the pool manage physical connections, the application avoids pool exhaustion and minimizes socket/session/transaction hold times.
