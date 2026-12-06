# Holding Connections and Transactions Open While Consuming Results in JDBC

## 1. The problem: a query returns millions of records while the app must process row by row

Suppose a Java application needs to export 5 million orders to compute totals, build a report, or feed an analytics system. By calling `PreparedStatement.executeQuery()` and using `ResultSet.next()`, the application can **process row by row** without explicitly creating a `List<Order>` holding the entire result. This pattern is especially important in the **Large-scale Queries** chapter.

However, a seemingly reasonable design causes a bug:

```java
// WRONG: ResultSet is returned after Connection and Statement have closed.
ResultSet findOrders(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
                 "SELECT order_id, total_amount FROM orders");
         ResultSet rows = statement.executeQuery()) {
        return rows;
    }
}
```

The `ResultSet` reference is returned syntactically, yet the `try-with-resources` block has already closed it and its associated resources. The caller no longer has a valid result set to read.

Even if `ResultSet` is omitted from the `try` header, closing `Statement` or `Connection` too early can still close the DB cursor. Relying on a driver that happens to preload everything into memory so reading still works ties the program to fragile implementation behavior.

**Central principle of this lesson:**

> For a result set consumed incrementally via JDBC, `ResultSet`, `Statement`, `Connection`, and — when cursor or consistency semantics require it — the **transaction** must remain in an appropriate open state **until traversal and data processing finish**.

This lesson belongs to the **JDBC** module: using drivers, `DataSource`, `PreparedStatement`, `ResultSet`, parameterized SQL, connection management, transactions, batching, error handling, and performance. After this lesson, you will know when to hold a transaction open, how to write a row-by-row consumption API, avoid connection leaks, and balance large queries against resource limits.

## 2. Lifecycle of a sequentially consumed query

A query with a large result typically passes through these steps:

```mermaid
sequenceDiagram
    participant A as Service
    participant D as DataSource
    participant C as Connection
    participant S as PreparedStatement
    participant R as ResultSet
    A->>D: getConnection()
    D-->>A: Connection
    A->>C: setAutoCommit(false) if transaction needed
    A->>C: prepareStatement(sql)
    A->>S: bind parameters, setFetchSize()
    A->>S: executeQuery()
    S-->>A: ResultSet
    loop While rows remain
        A->>R: next()
        R-->>A: true + current row
        A->>R: getXxx(...)
        A->>A: process DTO/aggregate for row
    end
    A->>R: close()
    A->>S: close()
    alt Success
        A->>C: commit() if managing transaction
    else Failure
        A->>C: rollback() if needed
    end
    A->>C: close() / return to pool
```

Points to understand:

- `executeQuery()` returns a `ResultSet`, yet **does not guarantee** all rows have transferred from DB to JVM when the method returns. Depending on configuration, the driver may fetch in batches, use a server cursor, or buffer everything.
- `ResultSet.next()` can perform I/O and throw `SQLException` at the 10,000th row, even though `executeQuery()` succeeded.
- `Statement.close()` typically closes `ResultSet`s created by that statement; `Connection.close()` can invalidate associated result sets and cursors.
- Within an explicit transaction, calling `commit()` or `rollback()` can close cursors, depending on **holdability** and driver behavior.
- With a pooled `DataSource`, `Connection.close()` usually returns the logical connection to the pool, yet **does not** detach the `ResultSet`'s data from that connection.

### 2.1. Reading row by row does not mean the driver always streams

These two patterns differ in **memory used by application code**:

```java
// Accumulates every row in Java.
List<OrderRow> rows = new ArrayList<>();
while (rs.next()) {
    rows.add(mapOrder(rs));
}

// Processes row by row without keeping all DTOs.
while (rs.next()) {
    process(mapOrder(rs));
}
```

The second pattern keeps active DTO count tiny, yet the driver **may still buffer data**. To know whether the query actually uses a server-side cursor or batched fetch, check driver documentation and settings, and measure memory, network traffic, and DB activity.

`mapOrder` and `process` above are illustrative application-defined helpers.

## 3. Relationship among ResultSet, Connection, and transaction

### 3.1. Default auto-commit and when transactions end

In JDBC, a newly obtained `Connection` usually starts with `autoCommit=true`. In this mode, a statement commits upon completion per the JDBC contract. For statements returning a `ResultSet`, completion relates to when **all rows have been retrieved or the ResultSet is closed**; however, how cursors are held and whether the driver buffers data can differ.

For small read-only queries, default auto-commit is usually sufficient. Some drivers, however, require an **explicit transaction** to support batched cursor fetching. A classic example is PostgreSQL JDBC's cursor-based fetching configuration, which typically requires `autoCommit=false` along with a positive fetch size and a matching result set type.

**Do not generalize this rule to every DB**: MySQL Connector/J, SQL Server JDBC, Oracle JDBC, and other drivers each have their own large-read mechanisms, fetch semantics, and streaming prerequisites.

### 3.2. How long must the transaction live?

When a cursor depends on a transaction, the safe sequence is:

```text
getConnection()
    |
setAutoCommit(false)
    |
prepareStatement(... TYPE_FORWARD_ONLY, CONCUR_READ_ONLY)
    |
executeQuery()
    |
  next() -> process
  next() -> process
  ...
  next() -> false   (exhausted)
    |
close(ResultSet)
close(PreparedStatement)
    |
commit() or rollback()
    |
restore state if needed
close(Connection)
```

Strictly avoid:

```text
executeQuery()
commit()
  |
next(), next(), ...
```

After `commit()`, the cursor may no longer be valid. Even if a driver supports `HOLD_CURSORS_OVER_COMMIT`, that capability is **no default reason** to commit mid-read: cursor retention, memory usage, and data consistency still require verification.

**Distinction:** "Holding a connection" and "holding a transaction" are related decisions, not identical ones. Some queries only need an open connection; some cursor modes require a live transaction as well. Decide based on driver requirements and business consistency.

### 3.3. A single connection cannot be freely shared across threads

`Connection`, `PreparedStatement`, and `ResultSet` are stateful. While one thread iterates `rs.next()`, another thread must not concurrently commit, rollback, or close the same connection, or manipulate that statement in ways not guaranteed by the driver.

In parallel applications, never hand one `ResultSet` to multiple worker threads to read together. To parallelize work, map each row to a DTO and pass it into a **bounded** queue, or partition the query into key ranges across separate transactions, while controlling consistency and ordering.

## 4. Setting up an example: scanning orders in key order

Suppose a table has this logical structure:

```sql
CREATE TABLE orders (
    order_id      BIGINT PRIMARY KEY,
    total_amount  DECIMAL(18, 2) NOT NULL,
    status        VARCHAR(20) NOT NULL
);
```

This DDL is an illustrative outline; exact syntax and type limits vary across DBs. The application needs to scan all orders whose key exceeds an input threshold:

```sql
SELECT order_id, total_amount
FROM orders
WHERE order_id > ?
ORDER BY order_id
```

Two reasons for this SQL design:

1. `WHERE order_id > ?` bounds the range and uses `PreparedStatement.setLong(...)` instead of concatenating values into SQL.
2. `ORDER BY order_id` makes traversal deterministic within a single query execution. When partitioning data by key in other scenarios, it also avoids depending on arbitrary DB return order.

Never add `SELECT *` when only two columns are needed: unneeded BLOB/CLOB columns or long strings inflate network transfer and memory usage.

## 5. Complete Java example: row-by-row consumption inside a transaction

This is a **callback** pattern: external callers supply the per-row handler, while the JDBC layer owns the entire lifecycle of the connection and transaction. Consequently, callers never receive a closed `ResultSet`.

### 5.1. Implementation with DataSource and PreparedStatement

Java 17+, standard JDBC example:

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.util.Objects;

public final class OrderScanner {
    private static final String SQL = """
            SELECT order_id, total_amount
            FROM orders
            WHERE order_id > ?
            ORDER BY order_id
            """;

    public record OrderRow(long id, BigDecimal totalAmount) {}

    @FunctionalInterface
    public interface RowHandler {
        void accept(OrderRow order) throws SQLException;
    }

    private final DataSource dataSource;

    public OrderScanner(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    /**
     * Reads row by row inside an explicit transaction.
     * Caller processes DTO synchronously and does not retain ResultSet.
     */
    public long scanAfter(
            long lastSeenId, RowHandler handler
    ) throws SQLException {
        Objects.requireNonNull(handler, "handler");

        try (Connection connection = dataSource.getConnection()) {
            // This runner owns the transaction itself.
            // If the caller already opened a transaction, provide an overload
            // taking the caller-owned Connection instead of starting one here.
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "DataSource returned Connection already in manual transaction");
            }
            connection.setAutoCommit(false);

            boolean resolved = false;
            Throwable primaryFailure = null;

            try {
                long consumed = 0;

                try (PreparedStatement ps = connection.prepareStatement(
                        SQL,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {

                    // This is a hint; drivers may behave differently.
                    ps.setFetchSize(200);

                    // Applies to statement execution per driver support;
                    // not a total deadline for the entire iteration loop.
                    ps.setQueryTimeout(60);

                    ps.setLong(1, lastSeenId);

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            long id = rs.getLong("order_id");
                            if (rs.wasNull()) {
                                throw new SQLException(
                                        "order_id must not be NULL");
                            }

                            BigDecimal amount =
                                    rs.getBigDecimal("total_amount");
                            if (amount == null) {
                                throw new SQLException(
                                        "total_amount must not be NULL");
                            }

                            // DTO holds only values, no JDBC resources.
                            handler.accept(new OrderRow(id, amount));
                            consumed++;
                        }
                    }
                }

                // Commit only after ResultSet/Statement have closed
                // and every callback invocation has completed.
                connection.commit();
                resolved = true;
                return consumed;
            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;

                try {
                    connection.rollback();
                    resolved = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }

                throw failure;
            } finally {
                // Restore autoCommit only if commit/rollback succeeded;
                // enabling autoCommit while a transaction remains open
                // could trigger an unintended commit.
                if (resolved) {
                    try {
                        connection.setAutoCommit(true);
                    } catch (SQLException restoreFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(restoreFailure);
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

**Explanation of design points:**

- `Connection` is opened **before** preparing the statement and lives **past** the final `rs.next()`.
- `setAutoCommit(false)` establishes an explicit transaction context, suitable for drivers requiring a transaction to maintain a server cursor.
- `TYPE_FORWARD_ONLY` and `CONCUR_READ_ONLY` declare forward-only, read-only intent. By themselves, they do not guarantee driver streaming.
- `setFetchSize(200)` is a **fetch-batch hint**, neither a total row limit nor a promise of capping memory at 200 DTOs.
- `setQueryTimeout(60)` is a statement-level time limit; on some drivers, it does not cover total Java processing time or individual `ResultSet.next()` calls.
- `ResultSet` and `PreparedStatement` close **before** `commit()`, avoiding reliance on cursors outliving commit.
- If a getter, `next()`, or `handler.accept(...)` throws, the transaction owner attempts a rollback. If rollback also fails, the secondary exception is attached via `addSuppressed(...)`.
- If `commit()` throws a connection error, commit outcome may be **indeterminate**; attempting rollback does not prove the transaction had not already committed before the link dropped.
- `try-with-resources` closes or returns the connection to the pool even if the callback throws. In pooled environments, follow pool configuration and state-reset policies.

The code assumes `DataSource` yields connections with `autoCommit=true`. If the application uses a framework transaction manager or a pool defaulting to `autoCommit=false`, **never arbitrarily start a nested transaction**. Instead, accept a `Connection` supplied by the transaction owner and let the owner decide commit/rollback.

Some drivers throw `SQLFeatureNotSupportedException` for `setFetchSize`, `setQueryTimeout`, or the requested result set type/concurrency combination. Verify supported capabilities explicitly; never catch every `SQLException` and silently treat it as success.

### 5.2. Calling the scanner without building a million-element List

Example summing amounts and counting rows with a small accumulator:

```java
import java.math.BigDecimal;

final class SummaryAccumulator {
    long rows = 0;
    BigDecimal total = BigDecimal.ZERO;
}

SummaryAccumulator summary = new SummaryAccumulator();

long scanned = scanner.scanAfter(0L, order -> {
    summary.rows++;
    summary.total = summary.total.add(order.totalAmount());
});

// When scanAfter returns normally, ResultSet is consumed,
// transaction has ended, and Connection is closed/returned to pool.
System.out.println(
        "Scanned=" + scanned
        + ", rows=" + summary.rows
        + ", total=" + summary.total);
```

`scanner` is an `OrderScanner` constructed with a suitable `DataSource`; `SummaryAccumulator` is a tiny internal holder. The example keeps **one counter and one sum**, instead of retaining all orders in a collection.

Summing can be pushed straight into SQL via `SUM(total_amount)` if only the aggregate is needed and the DB can compute it efficiently. Row-by-row scanning is shown here to illustrate cases where **business logic genuinely needs per-record handling**, such as transformation, validation, or export.

### 5.3. Why must callbacks process synchronously?

Avoid writing:

```java
scanner.scanAfter(0L, order -> {
    executor.submit(() -> doSlowWork(order));
});
```

This pattern does not safely parallelize DB work; it simply queues tasks into an executor and can accumulate millions of pending tasks in memory. The scanner will finish and close the connection once every callback returns, while submitted tasks may not yet be complete.

A callback can push **immutable DTOs** into a backpressure-bounded queue, yet if downstream work must be part of the same transaction, it must finish and be verified before commit. If downstream is HTTP, a message broker, or a file, JDBC rollback **does not undo** those external side effects.

## 6. Resource lifecycle anti-patterns

### 6.1. Returning ResultSet outside try-with-resources

```java
ResultSet load() throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(SQL)) {
        return ps.executeQuery(); // Wrong: ps/connection are about to close.
    }
}
```

`ResultSet` depends on both statement and connection. Fix: **map data and invoke callbacks inside the open resource scope**, then return DTOs, aggregates, or independent results.

### 6.2. Returning a lazy Java Stream after closing Connection

```java
Stream<OrderRow> streamOrders() throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement ps = connection.prepareStatement(SQL);
         ResultSet rs = ps.executeQuery()) {
        return createLazyStream(rs); // Broken lifecycle.
    }
}
```

A lazy `Stream` does not consume data upon return. By the time the caller runs `stream.forEach(...)`, `ResultSet` is already closed.

If a lazy API is truly needed, design an `AutoCloseable` wrapper owning **Connection, Statement, and ResultSet together** and require callers to use `try-with-resources`. You also need cleanup on exhaustion, callback error, early termination, and unconsumed streams. The callback pattern in section 5 avoids most of those hazards.

### 6.3. Committing right after executeQuery before iterating

```java
connection.setAutoCommit(false);
ResultSet rs = ps.executeQuery();

connection.commit(); // Wrong if cursor requires a live transaction.

while (rs.next()) {
    // Driver may report the cursor is already closed.
}
```

Fix: finish reading all rows, close `ResultSet`/`PreparedStatement`, and then commit. Even on DBs offering holdable cursors, inspect semantics and overhead rather than relying on them by default.

### 6.4. Closing Connection in a child repository

A scanner API participating in a service's transaction must not let a per-row handler call `connection.close()`. Nor may a child repository call `commit()` or `rollback()` on a caller-owned connection. One owner manages transaction boundaries; subordinate layers only **borrow** the connection when needed.

### 6.5. Calling getConnection() for every row

```java
while (rs.next()) {
    try (Connection other = dataSource.getConnection()) {
        // Extra connection and secondary query for every single row...
    }
}
```

This is an N+1 query pattern, draining the pool and multiplying round trips. For large row counts, use a SQL JOIN, batch lookup, or separate chunking strategy. Never borrow new connections across millions of loop iterations while a large cursor stays open unless there is a clear rationale and strict bound.

## 7. Interaction with fetch size, cursors, and drivers

### 7.1. Fetch size is a hint, not a guarantee

`Statement.setFetchSize(int rows)` or `ResultSet.setFetchSize(int rows)` hints how many rows to retrieve from the DB when more rows are needed:

```java
ps.setFetchSize(200);
```

Do not confuse:

| Property | Meaning |
|---|---|
| `setFetchSize(200)` | Hints how many rows to fetch **per batch**; driver may ignore or interpret differently |
| `setMaxRows(200)` | Caps **total rows** a ResultSet may contain per API contract |
| `setQueryTimeout(60)` | Statement execution timeout per driver, in **seconds** |
| `DataSource.setLoginTimeout(5)` | Timeout for **establishing a connection**, does not bound read loops |
| `ResultSet.TYPE_FORWARD_ONLY` | Restricts cursor movement to forward-only, **does not enable server cursors by itself** |

A driver may stream rows in chunks even without `setFetchSize`, or buffer everything despite the hint. With large data, test your driver and measure real memory and throughput.

### 7.2. Different DBMSs have different streaming prerequisites

| System / driver | What to verify |
|---|---|
| PostgreSQL JDBC | Cursor-based fetching typically requires `autoCommit=false`, positive fetch size, forward-only ResultSet, and compatible queries |
| MySQL Connector/J | Has version-dependent fetch/cursor mechanisms and options; simply calling `setFetchSize(200)` is not necessarily enough |
| Microsoft SQL Server JDBC | Driver's server-cursor and response-buffering handling differs; check specific properties/result-set types |
| Oracle JDBC | Prefetch/fetch size mechanics and cursor lifecycle must be verified per driver |
| Other DB/driver | Do not infer from standard APIs that RAM is hard-capped or cursors survive commit |

The table above provides **verification guidance**, not guarantees across all versions and configurations. Certain SQL constructs, scrollable `ResultSet`s, or pooling configurations can alter driver behavior relative to a simple forward-only `SELECT`.

### 7.3. What to measure when choosing fetch size

Suppose a query returns millions of rows, averaging 200 bytes per row (illustrative). A fetch size of 200 suggests around 40 KB of row data per batch before protocol/metadata overhead. Yet **never conclude the heap only uses 40 KB**: drivers maintain internal buffers, Java objects have overhead, and callbacks may allocate additional data.

Small fetch sizes can increase DB round trips; large ones raise memory and per-batch wait time. Test candidates like `100`, `500`, `1000` (purely test values) on real data to compare:

- Rows/second and total scan duration.
- Peak heap and application allocation rate.
- Network round trips/latency and DB load.
- Connection hold duration in the pool.
- Latency on cancellation and mid-loop errors.
- How the driver behaves when callbacks are deliberately slow.

No single fetch size is optimal for all systems.

## 8. Long transactions: ensuring data correctness comes at a price

### 8.1. Read-only transactions still consume resources

A very long read-only query can hold a connection and cursor for minutes or hours, and depending on the DB and isolation level, can retain snapshots, MVCC resources, server memory, locks, or block cleanup of old row versions.

Thus, keeping a transaction open until results are consumed is a **technical prerequisite when cursors demand it**, not advice to "make transactions as long as possible." Shorten scan times, keep heavy unrelated work out of callbacks, and consider chunking queries when data is huge.

### 8.2. Isolation levels affect consistency

JDBC constants:

- `Connection.TRANSACTION_READ_COMMITTED`.
- `Connection.TRANSACTION_REPEATABLE_READ`.
- `Connection.TRANSACTION_SERIALIZABLE`.

These influence how data is seen during long transactions, though exact semantics differ across DBs. Do not claim that `REPEATABLE_READ` always gives identical results across subsequent queries or that `READ_COMMITTED` always suffices for exporting a fixed report snapshot.

When a consistent snapshot is needed across multiple SQL statements or a long scan, pick isolation and transaction boundaries according to actual DB behavior. The connection owner sets isolation at a valid point and restores it before returning to the pool if policy requires; child repositories should not mutate isolation mid-scan.

### 8.3. Holdability: does commit keep a ResultSet open?

JDBC defines:

- `ResultSet.CLOSE_CURSORS_AT_COMMIT`.
- `ResultSet.HOLD_CURSORS_OVER_COMMIT`.

You can check `connection.getHoldability()`, `rs.getHoldability()`, and metadata for holdability support. They indicate whether cursors stay open across commits per driver/DB capabilities.

**Do not treat holdability as a default solution for long-running exports**: if a consistent snapshot is needed or the driver lacks support, committing mid-read can fail or change semantics. In section 5's code, all rows are consumed and the result set is closed before commit, so it does not depend on holdability.

## 9. When the consumer is slower than the data source

### 9.1. Do not perform arbitrary slow I/O inside callbacks

Example:

```java
scanner.scanAfter(0L, order -> {
    slowHttpClient.send(order); // Avoid slow per-row network calls
});
```

This snippet illustrates the concept; `slowHttpClient` is application-supplied. In this model, the connection and transaction stay **held** until every HTTP request finishes. Sending one million rows at 50 ms per network call makes holding a cursor untenable. Furthermore, JDBC rollback cannot undo already-sent HTTP requests.

Likewise, waiting on user interaction, external APIs, network downloads, or sleeps inside callbacks can starve the connection pool and prolong snapshot retention.

### 9.2. Bounded queues and backpressure

If DB reading and downstream processing must be decoupled:

1. The JDBC layer reads rows and maps them to DTOs.
2. Push DTOs into a **bounded-capacity** queue.
3. The consumer processes DTOs, freeing slots in the queue.
4. The producer blocks when the queue is full so millions of DTOs do not pile up.
5. If the consumer fails or cancels, the producer must notice, close `ResultSet`/`Connection`, and rollback if inside a transaction.

Note that backpressure slows down the producer, **and the connection can still stay open throughout the wait**. This is an intentional trade-off, not an automatic cure for long transactions. To shorten connection hold times, spool data to temporary files or process independent pages.

### 9.3. Exporting CSV/files: external resources are outside the transaction

Suppose you read a `ResultSet` and write rows to a `Writer`. If row 500,000 triggers a driver error, rolling back the JDBC transaction **does not erase** CSV lines already written to a file or HTTP response.

For report exports that must be complete, a common design is:

- Write to a **temporary file** on the same destination storage.
- Read all data, close statements, commit/rollback the transaction, and finalize/close the temporary file in proper order.
- Publish/rename the temporary file to the final path only after all steps succeed.
- On error, delete or flag the temporary file as incomplete; keep any prior output intact.

Renaming a file **is not** an atomic commit shared with the DB transaction. If atomicity between DB and files/message brokers is required, use a dedicated protocol or business design such as outbox and reconciliation.

With HTTP streaming, once headers/body have partially streamed, you cannot "rollback" bytes the client already received. APIs need a contract for aborted responses, checksums/trailers, or pre-generating exports and serving download URLs.

## 10. Timeouts, cancellation, and errors while reading rows

### 10.1. Query timeout is not a deadline for the entire callback

`PreparedStatement.setQueryTimeout(int seconds)` sets an execution timeout per JDBC/driver mechanics. Do not assume it bounds **every `rs.next()`, mapping overhead, and Java callback**.

```java
ps.setQueryTimeout(60);
try (ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        processRow(rs);
    }
}
```

If `processRow` takes 10 minutes, `setQueryTimeout(60)` is not meant to automatically interrupt that Java code. Socket/network timeouts and request/job deadlines are also separate mechanisms with their own units and behavior.

### 10.2. Cancellation is a request, not a rollback guarantee

JDBC provides `Statement.cancel()` to request canceling a running statement, though support and thread/connection interactions are **driver-dependent**. A timeout may fail a statement; afterward the application must still:

- Close the result set and statement.
- Check whether the transaction is still usable or marked aborted by the DB.
- Attempt rollback in the transaction-owning layer on error.
- Never return a connection in an unknown state for reuse.
- Record which external side effects (files/HTTP/messages) were already processed.

If using thread interruption or `Future.cancel(true)` to cancel a job, do not assume the JDBC driver immediately aborts blocking I/O. Use driver-supported timeouts and test with fault injection.

### 10.3. Errors occurring at row N

`ResultSet.next()`, getters, or callbacks can throw after thousands of elements have already been processed. Example:

```java
long seen = 0;
try (ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        seen++;
        // Conversion error at row 100_000 can still happen.
        OrderRow order = mapOrder(rs);
        process(order);
    }
}
```

For read-only DB code, rollback releases snapshots and cursors, yet external side effects already emitted do not disappear. On retry, know where to resume, snapshot stability, and idempotency requirements. Never simply record "scanned 100,000 rows" and resume at position 100,001 if underlying data can change order.

Recording the **last primary key processed successfully**, request/job ID, version/snapshot if any, row count, start time, and failure cause supports safer resume design.

## 11. Connections and transactions of child queries

### 11.1. N+1 queries while a large ResultSet is open

If for every order, the application queries customer details separately:

```java
while (rs.next()) {
    long customerId = rs.getLong("customer_id");
    Customer customer = customerRepository.findById(customerId);
    // ...
}
```

The repository may open a fresh connection each time. This creates N+1 queries, strains the pool, multiplies round trips, and can cause the two queries to read from **two different transactions** with inconsistent visibility.

Alternatives:

- Use a SQL `JOIN` returning only needed columns, watching cardinality to avoid row multiplication on 1-to-N joins.
- Preload small lookup data into a memory-bounded map before starting the scan.
- Batch IDs and fetch related data in groups.
- When business logic needs a single consistent snapshot, run queries within the same transaction/connection per driver contract, without opening concurrent active result sets on one connection if the driver disallows it.

Do not assume you can open another `PreparedStatement` to execute SQL on the same connection while iterating a server cursor: the driver and DB may disallow concurrent result sets or alter buffering behavior.

## 12. When to split queries into pages instead of holding a long transaction

For very large datasets or slow callbacks, **keyset pagination** is often worth considering. Example using unique key `order_id`:

```sql
-- PostgreSQL/MySQL syntax example; LIMIT is not universal across all DBs.
SELECT order_id, total_amount
FROM orders
WHERE order_id > ?
ORDER BY order_id
LIMIT ?;
```

Workflow:

1. Start `lastSeenId` at a value matching the key domain or saved bookmark.
2. Query up to `pageSize` rows with `order_id > lastSeenId`.
3. Consume/persist page results while `ResultSet`, statement, and connection are open.
4. Close resources or finish the page transaction.
5. Update `lastSeenId` to the **last successfully processed key** and fetch the next page.
6. Stop when a page returns fewer rows than `pageSize`, or per designed termination rules.

**Benefits:** connections and transactions are held per page rather than across millions of rows; checkpoints enable resume and per-page timeouts.

**Trade-offs:** pages are queried at **different points in time**. If rows are inserted, deleted, or updated between pages, results do not necessarily match a single snapshot. For monotonically increasing keys, you can capture `maxId` at start and add `order_id <= maxId` to exclude newly created higher IDs, though that does **not** eliminate all mutations (updates/deletes, lower-ID inserts, filter attribute changes). If an exact point-in-time snapshot is required, use DB-supported snapshot/isolation or export tools.

### 12.1. Keyset vs. OFFSET

With large `OFFSET`, the DB may have to traverse many preceding rows before returning the next page. Keyset with `WHERE order_id > ?` can often utilize an index efficiently when sort keys align. Still, measure performance on your real schema, indexes, and workload.

Never use a non-unique `ORDER BY` as a sole bookmark; if sorting by `created_at`, use a composite key like `(created_at, order_id)` and matching pagination predicates per DB dialect.

### 12.2. Setting commit boundaries by goal

| Requirement | Recommended direction |
|---|---|
| Single consistent snapshot across entire scan | One consistent transaction/cursor per DB; measure long-transaction cost |
| Process all records while allowing mutations between chunks | Keyset pagination and verified checkpoints |
| Run write-batch processing | Partition ranges and explicit write transactions; avoid indefinitely open read transactions |
| Stream immediate HTTP response | Address deadlines, backpressure, cancellation, and partial responses |
| Export a complete file | Write temp file, verify, publish only on success; DB snapshot per requirement |
| Data needed once and small dataset | Bounded `List<DTO>` is sometimes simpler than cursor streaming |

No single choice fits every scenario. Hold transactions only **as long as necessary**, and change architecture if that duration exceeds infrastructure limits.

## 13. Monitoring pool exhaustion and troubleshooting

A `ResultSet` consumed over 2 minutes holds a connection for roughly 2 minutes (often longer including setup, cleanup, and transaction overhead). If 30 jobs run concurrently against a 20-connection pool, other requests wait for connections.

Metrics to track:

| Metric | What it reveals |
|---|---|
| `DataSource.getConnection()` duration | Pool wait, physical connect latency, or infrastructure errors per config |
| Active/idle/pending connections | Pool saturation |
| Connection/transaction hold duration | Resource occupancy and long-transaction risk |
| Rows read per second | Loop throughput |
| `executeQuery()` time vs. total `ResultSet.next()` time | Separates query startup from data retrieval |
| Peak heap and GC | Whether processing truly streams or retains DTOs/buffers |
| Timeouts, cancellations, connection resets | Driver/network stability |
| Per-row callback duration | Whether the consumer delays connection release |
| Last processed key and job ID | Reconciliation/resume capability after failures |

Never log full order payloads or sensitive fields. Favor operation name, row counts, latencies, `SQLException.getSQLState()`, vendor code, request/job ID, and permitted correlation keys.

Some connection pools provide **leak detection** alerts based on connection hold thresholds. A legitimate long scan can trigger warnings; do not disable leak detection altogether just because of large scans — distinguish valid long-running jobs from real leaks and cap job concurrency.

## 14. Integration testing for large ResultSets

Test against a DB/driver and connection pool close to production, because mock `ResultSet`s cannot validate real cursors, fetch size, or connection close timing.

| Scenario | How to test | Expected outcome |
|---|---|---|
| Empty result set | `WHERE` matches zero rows | Callback never runs, `scanAfter` returns 0, resources close |
| Small set | 3–10 rows in exact order | Each row processed once, DTOs and order match |
| Large set | Hundreds of thousands or millions of test rows | Heap stays bounded; no full `List` created |
| Driver batched fetching | Configure fetch size and transaction appropriately | Observe actual behavior and cost |
| Callback throws at row N | Handler throws `SQLException` after several rows | Scan stops, ResultSet/Statement close, transaction rolls back |
| Getter error mid-scan | Corrupt data/driver fault simulation | No connection leak; exception propagates |
| Job cancellation | Trigger mid-loop stop via supported mechanism | Statement/connection cleaned up, transaction handled |
| Query timeout | DB executes slow query | Observe real timeout, distinct from callback duration |
| Very slow client read | Export to backpressure-throttled sink | Track connection hold time; verify abort and cleanup plan |
| Small pool | Run multiple concurrent jobs | Observe connection wait time within budget |
| Commit before exhausting rows | Test separately in controlled environment | Observe holdability and cursor closure |
| Isolation and concurrent changes | Concurrent transaction modifies data mid-scan | Results align with DB's consistency guarantees |
| Network drop at row N | Fault injection in DB test | Partial job recorded; external side effects not blindly retried |
| Commit fails with connection error | Simulate failure at commit | Do not assert rollback/commit when outcome is indeterminate |
| Keyset pages | Multiple pages with mutations between pages | Understand consistency trade-offs and bookmarks |

### Hands-on exercises

Create an `orders` table and write an order export service:

1. Use `PreparedStatement` with `?` placeholders and `ORDER BY order_id`; test scanning 100, 10,000, and 1,000,000 rows.
2. Design an `OrderRow` callback as in section 5, keeping only count and sum rather than a full list.
3. Configure `TYPE_FORWARD_ONLY`, `CONCUR_READ_ONLY`, and several `setFetchSize` values; measure total runtime, heap, and round trips if tooling permits.
4. On a driver supporting cursor-based fetch with `autoCommit=false`, scan inside an explicit transaction and verify `ResultSet` stays valid until iteration completes.
5. Intentionally close `Connection` or `PreparedStatement` before `rs.next()`; observe the actual error thrown by the test DB/driver.
6. Make the handler throw `SQLException` at row 50; verify transaction rollback and zero borrowed connections remaining in the pool afterward.
7. Introduce a bounded slow step inside the callback and track connection hold time; propose a keyset-paginated version.
8. Export to a temporary file, simulate a failure after partial output, and verify the final file is not published on failure.
9. Run 10 concurrent scan jobs against a small pool and observe how other requests are affected.

## 15. Summary and checklist

- **Keep `Connection`, `PreparedStatement`, and `ResultSet` open until result consumption finishes**; never return a `ResultSet` or lazy `Stream` outside a closed resource scope.
- **Some drivers require an explicit transaction for batched cursors.** In that case, commit/rollback **after** iterating and closing ResultSet, rather than committing mid-read by habit.
- **`setFetchSize` is a hint**, not a guarantee of small RAM usage, a total row limit, or a uniform streaming switch across all drivers.
- **Use synchronous callbacks or explicit resource-owning wrappers**; pass only JDBC-detached DTOs to downstream layers.
- **Avoid overly slow callbacks**, N+1 queries, and unbounded queues while a connection remains held.
- **Long transactions have a cost:** connection pool capacity, snapshots, cursors, locks, and recoverability; prefer keyset pagination/chunking when business consistency permits.
- **Handle errors even after reading many rows:** rollback, cleanup, logging, idempotency, and reconciling data or external side effects.
- **Test the real driver, DB, and pool:** observe resources, timeouts, holdability, isolation, and performance before assuming multi-million-row scans are safe.
