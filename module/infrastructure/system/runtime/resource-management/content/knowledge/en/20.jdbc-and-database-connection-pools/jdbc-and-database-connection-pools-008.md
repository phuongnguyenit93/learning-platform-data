# Closing ResultSet and Statement in Streaming Queries

When reading JDBC data via streaming, `ResultSet`, `Statement`, and `Connection` typically must remain alive together throughout result consumption. `ResultSet` represents the cursor and current read position; `Statement` holds execution context and resources allocated by the driver/database; `Connection` maintains the database session and usually occupies a slot in a connection pool. Closing in the wrong order, forgetting a resource, or holding a cursor longer than needed can retain connections, server cursors, buffers, and transactions unexpectedly.

Try-with-resources is the default way to ensure `ResultSet` and `Statement` are closed upon completion, even when row mapping throws an exception or a loop exits early. However, syntactically closing resources is not enough: you must understand fetch size, driver buffering behavior, transaction scope, LOB streams, cancellation, and connection hold time. A streaming query can reduce heap usage while holding a connection pool slot much longer.

This lesson focuses on the lifecycle of `ResultSet` and `Statement` in streaming queries, closing resources in the right order, avoiding letting cursors escape their scope, and choosing between streaming and pagination to balance memory against connection hold time.

## Learning objectives

After this lesson, learners will be able to:

- Explain the ownership relationship between `Connection`, `Statement`, and `ResultSet`.
- Close `ResultSet` before `Statement` and `Connection` using try-with-resources.
- Understand scenarios where JDBC auto-closes `ResultSet` and why explicit `close()` is still necessary.
- Use forward-only/read-only `ResultSet`s and appropriate fetch sizes.
- Distinguish fetch size from row-count limits and memory limits.
- Identify whether a driver buffers entire results or uses cursor/server-side fetching.
- Handle `ResultSet` on mapping errors, early exits, or query timeouts/cancellations.
- Manage `InputStream`/`Reader` from BLOB, CLOB, and large data types.
- Avoid holding connections and transactions while slow downstreams process rows.
- Choose streaming, keyset pagination, or batching according to workload.
- Monitor cursor open duration, connection checkout duration, and pool pressure.
- Test cleanup across success, exception, cancellation, and shutdown paths.

## 1. Three resources with linked lifecycles

A JDBC query typically creates three primary resources:

| Resource | Role | Resources it may retain |
|---|---|---|
| `Connection` | Session connecting to the database | Socket, protocol state, transaction, pool lease |
| `Statement` / `PreparedStatement` | Represents a prepared or executing statement | Driver state, parameters, server-side statement/cursor |
| `ResultSet` | Cursor reading result rows | Read position, fetch buffers, server cursor, and LOB handles |

Typical relationship:

~~~mermaid
flowchart TD
    A[Connection] --> B[Statement / PreparedStatement]
    B --> C[ResultSet]
    C --> D[Read rows with next]
    D --> E[Close ResultSet]
    E --> F[Close Statement]
    F --> G[Close Connection or return to pool]
~~~

`Connection` typically owns `Statement`; `Statement` creates or returns `ResultSet`. When streaming, `ResultSet` may depend on both `Statement` and `Connection` until the cursor finishes.

### `Connection.close()` in a pool

When a `Connection` comes from a pooled `DataSource`, calling `close()` normally returns the logical connection to the pool rather than closing the physical socket immediately. The pool can safely reuse the connection only after associated statements/result sets are closed or the driver/pool has cleaned up per contract.

Do not keep a `Connection` alive merely because a `ResultSet` was returned out of a method. A `ResultSet` is not standalone data; it usually requires an active connection and statement.

### Ownership

Common rules:

- The method that opens `Connection` is responsible for closing it or returning it to the pool.
- The method that creates `Statement` is responsible for closing `Statement`.
- The method that creates `ResultSet` is responsible for closing `ResultSet`.
- If ownership is transferred to a caller, the API contract must state clearly which resources the caller must close.
- Never let two layers each assume the other will close a resource.
- Do not close a `Connection` managed by a transaction manager/framework if the contract requires the framework to retain ownership.

If a `Connection` is provided or bound to the current transaction by a transaction manager, let the transaction manager decide commit/rollback and end the connection scope. Do not manually commit, roll back, or close a managed connection against the framework's contract.

## 2. `ResultSet` is a cursor, not a collection

`ResultSet` provides a cursor to read data. After `executeQuery()`, the cursor normally starts before the first row. Each `next()` call advances to the next row; when data ends, `next()` returns `false`.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "SELECT id, name FROM customer ORDER BY id")) {

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long id = resultSet.getLong("id");
            String name = resultSet.getString("name");
            processCustomer(id, name);
        }
    }
}
~~~

The loop reads row by row instead of forcing the application to hold all results in a `List`. However, you cannot conclude from the loop alone that the driver is not buffering the entire result. Fetch behavior depends on the JDBC driver, database, connection mode, and fetch size.

### `ResultSet` is stateful

A typical `ResultSet` has a cursor position and state:

- Before first: positioned before the first row.
- On row: positioned on a row.
- After last: past the final row.
- Closed: cursor is closed.

With a forward-only `ResultSet`, you cannot arbitrarily move backward or jump to random positions. This is the right type for most streaming queries.

### Reading columns on the current row

Getters such as `getLong()`, `getString()`, and `getTimestamp()` read data from the current row. Never call getters before `next()` or after `next()` returns `false`. Also do not keep references to mutable/driver-backed data valid only while the cursor remains open.

If a SQL column can be `NULL`, check `wasNull()` immediately after primitive getters when you need to distinguish SQL `NULL` from default values like `0`/`false`.

~~~java
long value = resultSet.getLong("optional_count");
boolean wasNull = resultSet.wasNull();

if (wasNull) {
    handleMissingCount();
} else {
    useCount(value);
}
~~~

## 3. Closing `ResultSet` and `Statement` in order

Recommended pattern:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(SQL)) {

    statement.setFetchSize(500);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processRow(resultSet);
        }
    }
}
~~~

Resources declared in try-with-resources close in the reverse order of declaration:

1. `ResultSet` closes when the `ResultSet` block exits.
2. `PreparedStatement` closes next.
3. `Connection` closes last and returns to the pool if pooled.

This keeps dependencies alive long enough for child resources and closes them in the proper order.

### Why not close only `Connection`?

JDBC defines cleanup rules when `Connection` closes: dependent `Statement` and `ResultSet` objects may close along with it. However, relying solely on `Connection.close()` obscures cursor and statement lifecycles, and certain errors or pool abstractions can make cleanup harder to observe.

Closing each resource in the scope nearest creation helps:

- End cursors early.
- Release server-side cursors and buffers.
- Return statements to driver/pool statement caches if enabled.
- Avoid accidentally retaining resources while the connection is reused for another operation.
- Make ownership obvious during code review.

### `Statement` closes its current `ResultSet`

When a `Statement` closes, any open `ResultSet`s created by that `Statement` also close per the JDBC contract. Re-executing a `Statement` or advancing to the next result via the corresponding APIs can also close the current `ResultSet` per JDBC rules.

This is API cleanup behavior, not an excuse to omit try-with-resources. Closing `ResultSet` explicitly clarifies when the cursor ends, especially if the `Statement` is used for further operations.

### Do not reuse `Statement` while `ResultSet` is still needed

Incorrect lifecycle example:

~~~java
try (Statement statement = connection.createStatement()) {
    ResultSet first = statement.executeQuery("SELECT ...");
    ResultSet second = statement.executeQuery("SELECT ...");
}
~~~

The second execution may close the first `ResultSet`. If two result sets are needed concurrently, use separate `Statement`s/`Connection`s per driver/database capabilities, or materialize the small subset needed and close the cursor before running the next query.

Many drivers do not support multiple active `ResultSet`s on the same `Statement` or `Connection` the way applications expect. Never rely on driver-specific behavior without verifying driver documentation.

## 4. try-with-resources handles exceptions and early exits

try-with-resources calls `close()` upon exiting the block whether code finishes via:

- Exhausting the `ResultSet`.
- `break` out of a loop.
- `return` out of a method.
- Exceptions during row mapping.
- `RuntimeException` from business logic.
- Exceptions during fetching or type conversion.

~~~java
List<Customer> loadCustomers(DataSource dataSource)
        throws SQLException {
    List<Customer> customers = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT id, name FROM customer ORDER BY id");
         ResultSet resultSet = statement.executeQuery()) {

        while (resultSet.next()) {
            customers.add(new Customer(
                resultSet.getLong("id"),
                resultSet.getString("name")
            ));
        }
    }

    return customers;
}
~~~

Here `ResultSet` is declared after `Statement` and `Connection`, so it closes before `Statement` and then `Connection`.

### Exceptions inside `close()`

If the `try` body throws an exception and `close()` also throws, the body's exception remains the primary exception; the `close()` error is preserved as a suppressed exception. If the `try` body finishes normally but `close()` fails, the `close()` error propagates to the caller.

Never swallow `SQLException` on `close()` just to make a method always return a result. Errors closing cursors/statements can indicate the driver or connection is in an abnormal state.

Inspect suppressed exceptions during diagnostics:

~~~java
try {
    loadRows();
} catch (SQLException failure) {
    for (Throwable suppressed : failure.getSuppressed()) {
        logCloseFailure(suppressed);
    }
    throw failure;
}
~~~

This is an illustrative snippet; avoid logging sensitive information from SQL parameters or row data.

### Manual `finally` is error-prone

The legacy approach must handle each branch:

~~~java
ResultSet resultSet = null;
PreparedStatement statement = null;

try {
    statement = connection.prepareStatement(SQL);
    resultSet = statement.executeQuery();
    readRows(resultSet);
} finally {
    if (resultSet != null) {
        resultSet.close();
    }
    if (statement != null) {
        statement.close();
    }
}
~~~

This code can also fail if `resultSet.close()` throws: `statement.close()` may never run without nested `finally` blocks. try-with-resources handles ordering and exception propagation far more consistently.

## 5. Never return a `ResultSet` out of a closed scope

A common bug:

~~~java
ResultSet loadRows(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(SQL)) {
        return statement.executeQuery();
    }
}
~~~

When the method returns, `Statement` and `Connection` are already closed. The returned `ResultSet` can no longer be used safely.

Similarly, do not return an `Iterator`, `Spliterator`, or `Stream` backed by a `ResultSet` once the scope managing the connection has exited.

### Returning mapped data

If the result is small enough to fit in heap, map to objects before closing:

~~~java
List<Customer> loadCustomers(DataSource dataSource)
        throws SQLException {
    List<Customer> rows = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(SQL);
         ResultSet resultSet = statement.executeQuery()) {

        while (resultSet.next()) {
            rows.add(new Customer(
                resultSet.getLong("id"),
                resultSet.getString("name")
            ));
        }
    }

    return rows;
}
~~~

This is simple, but heap usage scales with row count and data size. Do not use it for unbounded results.

### Callbacks keep scope explicit

A callback API lets callers process each row while resources remain open:

~~~java
void forEachCustomer(
        DataSource dataSource,
        Consumer<Customer> consumer) throws SQLException {

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(SQL);
         ResultSet resultSet = statement.executeQuery()) {

        while (resultSet.next()) {
            Customer customer = new Customer(
                resultSet.getLong("id"),
                resultSet.getString("name")
            );
            consumer.accept(customer);
        }
    }
}
~~~

The callback runs while `ResultSet` is open. Therefore, the callback must execute quickly and never retain a reference to `ResultSet`. If the callback calls HTTP, writes slow files, or waits on queues, the connection and cursor stay held for the entire duration.

For slow downstream tasks, read by page/chunk, close the cursor, and process the page outside the scope.

## 6. When do `Statement` and `ResultSet` close automatically?

JDBC defines several important auto-close behaviors:

- Closing `Statement` closes the current `ResultSet` created by it.
- Re-executing `Statement` may close the current `ResultSet` before executing the new result.
- Calling `getMoreResults()` via its default overload closes the current `ResultSet`; the parameterized overload lets you choose how to handle the current result.
- Closing `Connection` closes dependent `Statement` and `ResultSet` objects per connection lifecycle.
- Certain transaction/commit operations may close cursors depending on holdability and driver.

Do not rely on these behaviors as your primary lifecycle mechanism. Closing explicitly in the resource-creation scope makes code less dependent on API call ordering.

### `closeOnCompletion()`

`Statement.closeOnCompletion()` asks the `Statement` to close automatically once all dependent `ResultSet`s have closed. It is useful in some multi-ResultSet flows, but does not replace try-with-resources for `Statement` and `Connection`.

~~~java
try (PreparedStatement statement =
         connection.prepareStatement(SQL)) {

    statement.closeOnCompletion();

    try (ResultSet resultSet = statement.executeQuery()) {
        readRows(resultSet);
    }
}
~~~

Once `ResultSet` closes, `Statement` can close automatically. try-with-resources still keeps ownership clear and guarantees cleanup if control flow changes.

## 7. Choosing forward-only and read-only `ResultSet`

For sequential reads, normally request:

~~~java
PreparedStatement statement = connection.prepareStatement(
    SQL,
    ResultSet.TYPE_FORWARD_ONLY,
    ResultSet.CONCUR_READ_ONLY
);
~~~

Meaning:

- `TYPE_FORWARD_ONLY`: the cursor advances forward only.
- `CONCUR_READ_ONLY`: `ResultSet` is not used to update data through the cursor.

This is the right choice for streaming reads and allows drivers to optimize memory/cursors. However, it does not guarantee the driver uses a server-side cursor or avoids buffering.

### Fetch direction

`setFetchDirection(ResultSet.FETCH_FORWARD)` can provide a hint to the driver about read direction. For forward-only `ResultSet`s, forward is already the direction; this is rarely a major performance knob.

### Scrollable `ResultSet`

`TYPE_SCROLL_INSENSITIVE` or `TYPE_SCROLL_SENSITIVE` allow moving the cursor or observing changes per driver/database semantics. They can require extra buffering or resources. Use them only when business logic genuinely needs backward/random cursor movement.

Never request a scrollable `ResultSet` just to count rows or re-read data; consider a `COUNT` query, keyset pagination, or bounded materialization.

## 8. What does fetch size mean?

`Statement.setFetchSize(n)` is a hint to the driver about how many rows to fetch per round trip. For streaming queries, the driver can fetch a batch of rows from the database instead of loading all results at once.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             SQL,
             ResultSet.TYPE_FORWARD_ONLY,
             ResultSet.CONCUR_READ_ONLY)) {

    statement.setFetchSize(500);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processRow(resultSet);
        }
    }
}
~~~

A fetch size of 500 does not mean the query only returns 500 rows; it is only a batch-fetch hint. The `ResultSet` can still contain millions of rows if the query returns them.

### Fetch size is not a row-count limit

- `setFetchSize(n)`: hints how the driver fetches data.
- `setMaxRows(n)`: limits the maximum rows the `Statement` returns per the JDBC API.
- SQL `LIMIT`/`FETCH FIRST`: limits results at the SQL layer per dialect.
- Application page size: how many rows the app keeps in one page before processing/closing the cursor.

Never use fetch size as a safeguard against queries returning too much data. To cap results, use appropriate business and SQL limits.

### Too small a fetch size

A tiny fetch size can increase round trips between client and database, increasing latency and protocol CPU. It may lower peak memory while causing connections to be held longer.

### Too large a fetch size

A huge fetch size can reduce round trips, but increases driver buffers, heap/native memory, and retained batch size. Many concurrent queries with large fetch sizes can cause total memory to spike rapidly.

Choose a value via benchmarking based on row width, network RTT, concurrent queries, driver, and database. Do not pick based on row count alone.

## 9. Streaming depends on JDBC driver and database

The standard JDBC API does not guarantee all drivers stream results the same way. Some drivers buffer the entire result set on the client; others support cursor/server-side fetching when specific conditions are met.

Check documentation for your exact driver and database versions.

### PostgreSQL JDBC

The PostgreSQL JDBC driver can use cursor-based fetching when a query meets driver prerequisites, typically:

- Connection is not in auto-commit mode.
- `ResultSet` is forward-only.
- Fetch size is positive.
- Transaction remains open while the cursor is consumed.

Conceptual example:

~~~java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);
    try {
        try (PreparedStatement statement =
                 connection.prepareStatement(
                     SQL,
                     ResultSet.TYPE_FORWARD_ONLY,
                     ResultSet.CONCUR_READ_ONLY)) {

            statement.setFetchSize(500);

            try (ResultSet resultSet = statement.executeQuery()) {
                while (resultSet.next()) {
                    processRow(resultSet);
                }
            }
        }

        connection.commit();
    } catch (SQLException | RuntimeException | Error failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
~~~

This example reflects PostgreSQL JDBC cursor fetch behavior, not a universal requirement across all JDBC drivers. If processing, fetching, or committing fails, code rolls back and preserves the rollback error as a suppressed exception. Long transactions also hold connections and snapshots longer, so use this only when genuine cursor streaming is needed. If a framework manages transactions, use the framework's transaction API instead of manual commit/rollback.

### MySQL Connector/J

MySQL Connector/J offers multiple fetch modes. Depending on version and configuration, the driver may buffer results or use cursor fetch/server-side prepared statements. Some streaming modes impose specific rules on fetch size and disallow executing other queries on the same connection while the `ResultSet` remains open.

Never copy PostgreSQL settings onto MySQL. Check your Connector/J version, `useCursorFetch`, server prepared statements, and streaming guidance for that exact driver.

### Never assume fetch size is honored

Drivers may ignore or interpret fetch size in their own way. Verify via:

- Heap profiling during large queries.
- Driver/database metrics.
- Round-trip counts or network bytes.
- Execution time vs. fetch time.
- Cursor/session state on the database.
- Documentation for your deployed driver.

## 10. Reading BLOB, CLOB, and large data

Large columns can be accessed via:

- `getBinaryStream()` for binary data.
- `getCharacterStream()` for character data.
- `getBlob()`/`getClob()` for LOB objects.
- `getSQLXML()` for SQLXML.
- `getBytes()`/`getString()` to materialize the whole value if appropriate.

Never call `getBytes()` or `getString()` on a huge BLOB/CLOB when streaming is the goal. It can load the entire content onto the heap.

### Streaming a BLOB

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             "SELECT id, payload FROM attachment WHERE id = ?")) {

    statement.setLong(1, attachmentId);

    try (ResultSet resultSet = statement.executeQuery()) {
        if (resultSet.next()) {
            try (InputStream input =
                     resultSet.getBinaryStream("payload")) {
                input.transferTo(destination);
            }
        }
    }
}
~~~

The `InputStream` comes from `ResultSet` and depends on the driver/connection. Close the stream after consumption and before closing `ResultSet`. If an API returns the stream to a caller, the caller must own the lifetimes of `ResultSet`, `Statement`, and `Connection`; this easily holds pool slots too long. It is usually safer to stream to a file/object storage within a deadline-bounded scope or use an upload/download API with explicit lifecycles.

`InputStream.transferTo()` was added in Java 9. On older JDKs, use a buffer read/write loop to copy to the destination.

### `Blob.free()` and `Clob.free()`

If you retrieve a `Blob` or `Clob` object, call `free()` when done to release driver-allocated resources:

~~~java
Blob blob = resultSet.getBlob("payload");
try {
    try (InputStream input = blob.getBinaryStream()) {
        input.transferTo(destination);
    }
} finally {
    blob.free();
}
~~~

This example assumes `Blob` is non-null. Keep `ResultSet` and `Connection` open during reading if required by the driver. For `SQLXML`, `Array`, and `Struct`, check the driver's contract for `free`/cleanup.

### Never hold a LOB stream after closing `ResultSet`

A stream from `ResultSet` may become invalid once `ResultSet`/`Statement`/`Connection` closes. Do not push that stream onto an async queue and immediately close the cursor. For async processing, copy to a temp file/bounded staging or use a design with explicit ownership handoff.

## 11. Avoid holding `Connection` during slow downstream processing

Streaming avoids materializing all results, but can stretch `Connection` hold time. If each row is sent over HTTP, written to a remote file, or awaited on a message broker, the connection pool slot remains occupied throughout downstream processing.

Risky example:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(SQL);
     ResultSet resultSet = statement.executeQuery()) {

    while (resultSet.next()) {
        sendToRemoteService(mapRow(resultSet));
    }
}
~~~

If `sendToRemoteService` takes 100 ms per row and the query returns 100,000 rows, the connection can be held for hours. Other requests wait on the pool even though the database query itself fetched fast.

### Processing by page/chunk

A balanced approach fetches a small page, closes `ResultSet`/`Statement`/`Connection`, and then processes the page outside:

~~~java
long lastSeenId = 0;
boolean more = true;

while (more) {
    List<Customer> page = new ArrayList<>();

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "SELECT id, name FROM customer " +
                 "WHERE id > ? ORDER BY id")) {

        statement.setLong(1, lastSeenId);
        statement.setMaxRows(500);

        try (ResultSet resultSet = statement.executeQuery()) {
            while (resultSet.next()) {
                Customer customer = new Customer(
                    resultSet.getLong("id"),
                    resultSet.getString("name")
                );
                page.add(customer);
                lastSeenId = customer.getId();
            }
        }
    }

    more = !page.isEmpty();

    for (Customer customer : page) {
        sendToRemoteService(customer);
    }
}
~~~

This example uses keyset pagination by ascending ID and `setMaxRows` to cap rows returned by JDBC. It assumes ID is a unique key with stable ordering and an initial value of 0 below every ID to scan. In production, prefer dialect-appropriate `LIMIT`/`FETCH FIRST` so the database bounds the page directly at the SQL layer; `setMaxRows` can serve as an additional safeguard. If data changes during the scan, define an appropriate consistency contract, watermark, or snapshot strategy.

A page size of 500 is illustrative. Too large a page raises heap usage; too small a page increases query round trips and connection acquisition overhead.

### Keyset pagination vs. offset pagination

Keyset pagination uses the last key value from the prior page to fetch the next slice:

~~~sql
SELECT id, name
FROM customer
WHERE id > ?
ORDER BY id
LIMIT ?
~~~

`LIMIT` syntax varies by database; use `FETCH FIRST` or equivalent where appropriate. The filter and `ORDER BY` should leverage a suitable index.

Offset pagination:

~~~sql
SELECT id, name
FROM customer
ORDER BY id
OFFSET ? ROWS FETCH NEXT ? ROWS ONLY
~~~

Syntax support varies across databases. Large offsets force the database to skip many rows, degrading performance. Keyset is generally more efficient for sequential scanning over an indexed key, though it does not suit every sort/filter pattern.

## 12. Transactions and cursor lifetime

Some drivers only use server-side cursors while a transaction is open. In those cases, `ResultSet` can depend on the transaction, preventing the connection from returning to the pool until the cursor closes.

Long transactions can:

- Occupy a connection pool slot.
- Hold a database snapshot long-term.
- Slow vacuum/cleanup depending on the database.
- Hold locks if the query/transaction acquires locks.
- Increase replication lag or undo/version retention depending on the engine.
- Complicate drain during deployment/shutdown.

Never keep a transaction open merely to hold a cursor while the application waits on users or slow downstreams.

### Auto-commit and cursors

Default auto-commit is usually `true`. For some drivers, server-side cursor fetch requires `autoCommit=false`; for others, semantics differ. Check driver documentation.

If a transaction is needed for a cursor, keep its scope as short as possible, set query timeouts/deadlines, and ensure commit/rollback after `ResultSet` closes.

### Cursor holdability

JDBC supports holdability modes such as `CLOSE_CURSORS_AT_COMMIT` and `HOLD_CURSORS_OVER_COMMIT`. Support varies by driver/database. Do not rely on cursors surviving across commits unless the application explicitly verifies holdability and contracts.

For most streaming queries, closing `ResultSet` before commit produces a simpler, less surprising lifecycle.

## 13. Query timeout, cancellation, and in-flight fetches

`Statement.setQueryTimeout(seconds)` sets an execution wait limit per driver support. On timeout, the driver attempts to cancel the statement and may throw `SQLTimeoutException` or an appropriate `SQLException`.

~~~java
try (PreparedStatement statement =
         connection.prepareStatement(SQL)) {

    statement.setQueryTimeout(20);
    statement.setFetchSize(500);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            processRow(resultSet);
        }
    }
}
~~~

Query timeout is not the overall deadline for the entire application operation. Row mapping, file writes, or calling other services can continue after database execution finishes or where the timeout API no longer applies. Enforce a separate business deadline for the full operation.

### `Statement.cancel()`

`Statement.cancel()` allows another thread to request cancelling an executing statement if supported by the driver and database. It is a cooperative mechanism; it does not guarantee the server stops instantaneously or that all resources free at the exact moment of the call.

After cancellation:

- Stop reading `ResultSet` along the cancelled flow.
- Close `ResultSet` and `Statement` inside the owner scope.
- Handle the transaction appropriately; rollback may be needed.
- Do not return `Connection` to the pool if connection/transaction remains in an error state the pool has not cleaned up.
- Let the pool/driver mark the connection invalid if the protocol is broken.

Never close a `Connection` from another thread just to try to interrupt a query if the connection is managed by a transaction manager or another operation. Use cancellation APIs and timeouts per driver contract.

### Interruption does not automatically cancel a JDBC query

Interrupting a thread does not guarantee all JDBC drivers stop the query. Some drivers react, others do not. Use query timeout, `Statement.cancel()`, or network timeout as supported by the driver/database, and still close resources within the proper scope.

## 14. Never share a `ResultSet` across threads

`ResultSet` and `Statement` are generally not designed for concurrent reading/closing across multiple threads. Do not submit a `ResultSet` to an executor and have another thread call `next()` while the owner continues fetching.

Potential issues:

- Unexpected cursor position changes.
- Non-thread-safe driver internal state.
- `ResultSet` closed when `Statement` re-executes or `Connection` closes.
- Cancellation and close races.
- Connection pool lease held by an untracked worker.

If parallel processing is needed, read and map each page into immutable objects and then dispatch the page to workers. The parent closes JDBC resources once reading completes; workers process data decoupled from JDBC resources.

### Do not run secondary queries on the same connection while a cursor is open

Some drivers/databases do not support multiple simultaneous active result sets on a single connection. Even when supported, running a secondary query may cause the current cursor to buffer or close.

If row processing needs additional data, consider:

- Joining data in SQL.
- Batch-fetching related data per page.
- Using another connection with an explicit concurrency budget.
- Materializing small keys/values before closing the cursor.

Never open an extra connection per row; that can trigger a connection storm and exhaust the pool.

## 15. Statement batching vs. streaming `ResultSet`

Batch updates use `addBatch()`/`executeBatch()` to send multiple write commands in groups. This is a different mechanism from `ResultSet` fetch size.

- Fetch size affects reading results.
- Batch size affects how many write commands execute in one `executeBatch`.
- Transaction boundaries determine which commands commit/roll back together.

Do not infer how many `ResultSet` rows are buffered from batch size. When reading and writing simultaneously, verify whether the driver allows write operations on the same connection while a `ResultSet` remains open.

## 16. Common mistakes and consequences

| Mistake | Consequence | Fix |
|---|---|---|
| Not closing `ResultSet` | Cursors and buffers may stay held | try-with-resources |
| Closing only `Connection` at the end | Cursors stay held longer than needed | Close `ResultSet` and `Statement` in scope |
| Returning `ResultSet` out of a method | Caller receives cursor without owner | Return DTO/page or scoped callback |
| Re-executing `Statement` while `ResultSet` is in use | Previous `ResultSet` may close | Use separate `Statement` or close first |
| Using fetch size as row limit | Query can still return huge row counts | `setMaxRows` or SQL limit |
| Assuming fetch size always streams | Driver may buffer everything | Verify driver mode |
| Fetch size too large | Driver buffers and heap grow | Benchmark by row width/concurrency |
| Fetch size too small | More round trips and longer cursor holds | Measure network RTT and throughput |
| Sending HTTP while cursor is open | Pool slot stays held long | Page/chunk and process outside DB scope |
| Reading BLOB into huge `byte[]` | Sudden heap spike | `getBinaryStream` and cleanup |
| Not closing LOB streams | Driver/native resources held | Close stream and free LOB when needed |
| Swallowing close errors | Masks abnormal connection/driver state | Preserve suppressed exceptions |
| Cancelling without cleanup | Cursor/transaction stays alive | Close `ResultSet`/`Statement` and handle rollback |
| Using `ResultSet` across multiple threads | Races and corrupted driver state | Map to DTOs then dispatch |
| Keeping transactions open too long | Holds pool slots/snapshots/locks | Narrow scope or use pagination |
| Closing framework-managed `Connection` | Breaks transaction scope | Respect transaction manager ownership |

## 17. Metrics to detect long-held cursors and statements

Monitor at application/pool level:

- Connection active, idle, pending, and maximum.
- Connection acquisition wait time.
- Connection checkout duration.
- `Statement` execution duration.
- `ResultSet` open duration.
- Number of currently streaming queries.
- `ResultSet`/`Statement` opened and closed counts if instrumentation supports it.
- Query timeout and cancellation counts.
- Connection leak detection events.
- Pool eviction/validation failures.
- Rows fetched and bytes fetched.
- Per-page processing duration.
- Downstream processing duration after fetching.

Monitor at database level:

- Active sessions.
- Running query duration.
- Open cursors or server-side portal count if exposed by the database.
- Transaction age.
- Idle-in-transaction sessions.
- Lock waits and blocked sessions.
- Temp file/spill and query plans.
- Network bytes and fetch round trips.

Never use full query text, customer IDs, or sensitive bind parameters as metric labels. Use query fingerprints, repositories/methods, or stable operation names.

### Distinguishing slow queries from slow consumers

If `executeQuery()` is fast while `ResultSet` open duration is long, the application may be reading slowly, a downstream may be blocking, or many network batches are being fetched.

If database query duration is long before the first row arrives, the bottleneck may be the query plan, lock waits, or database execution.

Measure separately:

1. Connection acquisition.
2. Execute to first row.
3. Time to fetch/consume rows.
4. Mapping/processing time.
5. Time to close cursor and return connection.

This breakdown pinpoints exactly where the connection is being held.

## 18. Troubleshooting pool exhaustion caused by streaming queries

When pool active hits maximum and other requests wait for connections:

1. Inspect connection checkout duration and pool pending count.
2. Locate long-running queries and transaction age.
3. Check whether `ResultSet`/`Statement` close on every error path.
4. Check whether code returns `ResultSet`/LOB streams out of scope.
5. Verify whether the driver buffers all rows or uses a server-side cursor.
6. Inspect fetch size and row width.
7. Check whether the application performs HTTP/file I/O while `ResultSet` stays open.
8. Check whether downstream callbacks/workers are blocking.
9. Verify whether cancellation and query timeout actually clean up cursors.
10. Compare streaming against keyset pagination or batching.
11. Re-measure connection checkout duration and pool waits.
12. Raise pool size only if database capacity and query workload allow.

Enlarging pool size can push extra concurrency onto the database and make queries slower. Before enlarging, determine whether connections are held by essential work or broken lifecycles.

## 19. Testing cleanup of `ResultSet` and `Statement`

A test suite should include:

- Query returning 0 rows.
- Query returning 1 row.
- Query returning multiple pages.
- Exception while mapping a row mid-`ResultSet`.
- Caller breaking/returning early.
- Query timeout.
- `Statement.cancel()` while query is running.
- Network error while fetching the next batch.
- Error closing `ResultSet` or `Statement` if test driver supports it.
- Large BLOB/CLOB and errors during copying.
- Slow downstream while reading pages.
- Transaction rollback after exception.
- Connection returned to pool after scope exits.
- Pool shutdown while an operation is running.

Verify not only correct results but also resource state:

- Pool active count returns to baseline after the operation.
- Pending requests do not grow unboundedly.
- Connections are not left in broken/dirty state.
- Server cursors/transactions are closed or ended.
- No LOB streams remain open.
- Primary exceptions and suppressed close exceptions are recorded.

Avoid relying on GC to close resources in tests. Assert explicit closure and borrowed connection counts.

## 20. Code review checklist

- [ ] `Connection`, `Statement`, and `ResultSet` have clear ownership.
- [ ] Resources are declared with try-with-resources.
- [ ] `ResultSet` closes before `Statement` and `Connection`.
- [ ] Neither `ResultSet` nor LOB streams escape a scope closed by its owner.
- [ ] `Statement` is never re-executed while the current `ResultSet` is still needed.
- [ ] `ResultSet` is forward-only/read-only where appropriate.
- [ ] Fetch size is chosen based on driver and workload.
- [ ] Fetch size is not confused with max rows.
- [ ] Verified whether the driver actually streams.
- [ ] Large LOBs are read via streams.
- [ ] Streams/`Blob`/`Clob`/`SQLXML` are cleaned up per contract.
- [ ] Slow network/file I/O is not called while holding a cursor if separable.
- [ ] Cursor transactions are kept as short as possible.
- [ ] Query timeout is distinguished from operation deadline.
- [ ] Cancellation closes `ResultSet`/`Statement` and handles the transaction.
- [ ] `ResultSet` is never shared across threads.
- [ ] Pages/queues are bounded.
- [ ] Metrics measure connection checkout and `ResultSet` open duration.
- [ ] Exceptions, early exits, timeouts, and cancellations are tested.

## Conclusion

`ResultSet` is a cursor dependent on `Statement` and `Connection`. When streaming, all three must typically stay alive throughout data consumption. try-with-resources ensures closing in the order `ResultSet`, `Statement`, `Connection` and guarantees cleanup when exiting via exceptions, `return`, or `break`.

Fetch size is only a hint to the driver; it does not limit row counts and does not guarantee every driver uses a server-side cursor. Verify fetch modes for your exact database/driver. For large data, stream BLOB/CLOB columns, close LOBs and `ResultSet` in the proper scope, and avoid materializing full payloads onto the heap.

Streaming can cut memory usage while lengthening connection and transaction hold times. Do not hold cursors open while calling slow services or waiting on downstreams if you can read by page and close resources before processing. Monitor connection checkout duration, `ResultSet` open duration, query/fetch latency, and pool pending counts to spot long-held cursors.

Every `ResultSet` and `Statement` needs one owner, an explicit close point, and a deadline on the work using it. When cleanup is guaranteed across success, failure, timeout, and cancellation paths, applications reduce the risk of cursor leaks, pool exhaustion, and database resource pressure.
