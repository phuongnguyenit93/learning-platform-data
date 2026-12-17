# Fetch Size, Pagination, and Memory Budgets for Query Results

In the **RUNTIME_RESOURCE_MANAGEMENT – Runtime Resource Management** module, learners manage CPU, heap and off-heap memory, threads, files, sockets, connection pools, and buffers; control allocation, reclamation, timeouts, and load limits; and monitor JVM/container metrics to resolve bottlenecks or leaks. Large JDBC results are a significant resource consumer: drivers can buffer rows on the heap, applications can retain mapped objects, `ResultSet` holds statements and connections while reading, and the database can hold cursors or transaction snapshots.

The three techniques to coordinate are **fetch size**, **pagination**, and **memory budgets**. Fetch size adjusts the hint for how many rows the driver fetches per trip; pagination splits a large query into bounded pages; memory budgets cap driver-buffered data, application objects, LOBs, concurrent queries, and held connections. No single technique guarantees bounded memory by itself: a driver can ignore fetch size, an application can still collect every row into a `List`, or many large queries can execute concurrently.

## 1. Why do large query results create runtime pressure?

A query returning many rows traverses multiple layers:

1. Database executes the plan, scans indexes/tables, and produces row results.
2. Database/driver exchanges data over the network protocol.
3. JDBC driver buffers one or more row batches.
4. `ResultSet` converts column values into Java types as the application reads.
5. Mapper creates DTOs/entities/strings/collections.
6. Application processes, caches, or retains results for the next step.

Multiple layers can retain data simultaneously. For instance, the driver holds the next batch while the application still holds DTOs from the previous batch. If the application adds every DTO into an `ArrayList`, memory grows with total row count even with a small fetch size.

### Primary memory consumers

- **Driver buffers:** byte buffers, row caches, decoded values, and metadata managed by the JDBC driver.
- **Application objects:** DTOs, entities, `String`s, arrays, collections, and object graphs mapped from `ResultSet`.
- **LOB data:** `BLOB`/`CLOB` values can materialize as huge `byte[]` or `String`s if read with the wrong API.
- **In-flight work:** multiple concurrent queries/workers, each retaining its own batch.
- **Queues and downstream buffers:** read data awaiting processing or transmission to another service.
- **Native/network memory:** socket buffers and some driver/JVM memory regions not necessarily residing entirely on the Java heap.

Therefore, measure heap, allocation rate, RSS/native memory, connection pool usage, and open query counts together.

## 2. What is fetch size in JDBC?

`Statement.setFetchSize(int)` is a hint to the JDBC driver specifying how many rows to retrieve when more rows are needed from the database. It can be set on `Statement` or `PreparedStatement` before execution:

```java
try (PreparedStatement statement = connection.prepareStatement(SQL)) {
    statement.setFetchSize(500);
    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            processRow(rows);
        }
    }
}
```

A value of `500` hints that the driver should fetch roughly 500 rows per trip. It is **not** a cap on total rows returned by the query, nor an exact byte limit. Drivers may treat it as a hint, apply their own policy, or ignore it depending on the database, protocol, and configuration.

### Key points to remember

- Fetch size counts rows, not bytes.
- A row with 3 small columns and a row with a multi-megabyte LOB have vastly different costs.
- `setFetchSize(0)` typically requests the driver's default behavior.
- Fetch size usually must be set before executing the query to influence how the driver fetches.
- Fetch size does not stop an application from accumulating every row on the heap.
- Larger fetch sizes can reduce round trips while increasing batch buffers and peak memory.
- Too small a fetch size can increase network round trips and connection/transaction hold times.

## 3. Fetch size is not pagination

These two mechanisms solve different problems:

| Mechanism | What does it control? | Does it bound total results? |
|---|---|---|
| Fetch size | How the driver fetches rows in batches | No |
| SQL pagination (`LIMIT/OFFSET`, `FETCH`) | Number of rows a query returns in a page | Yes, per query |
| Keyset pagination | Continuation position based on a sort key | Yes, per query |
| `Statement.setMaxRows()` | Maximum rows a JDBC statement returns | Yes, but does not replace page navigation |

For example, a query returning 2 million rows with fetch size 200 is still a 2-million-row result set. If the application iterates sequentially without retaining old rows, memory may remain bounded by driver batches and the current object. However, the cursor/connection may be held long. If the application needs checkpoints, retries, or workload splitting, pagination is usually a better fit.

## 4. Choosing fetch size by row size and workload

Fetch size must be measured against realistic workloads. You can start with values like 100, 500, or 1,000 rows, though no single number fits every driver/query.

Influencing factors:

- Number of selected columns and data types.
- Average and p95/p99 lengths of `VARCHAR`, JSON, binary, and LOB columns.
- How the driver buffers: row-based, byte-based, cursor, or prefetch.
- Network latency between application and database.
- Row processing speed in the application.
- Number of concurrent queries.
- Heap limits, container memory limits, and connection pool size.
- Allowed duration for transactions/cursors.

### Practical guidelines

- Start with a moderate fetch size and increase incrementally during benchmarks.
- Monitor peak heap, allocation rate, GC pauses, query duration, and connection hold time.
- For wide rows or LOBs, lower fetch size and stream LOBs separately.
- For narrow rows, high network latency, and fast consumers, larger batches can improve throughput.
- Never choose fetch size by row count alone; factor in bytes/row and concurrency.

## 5. Driver behaviors differ

JDBC specifies `setFetchSize()` as a hint. How that hint turns into cursor or batch fetching depends on the driver.

### PostgreSQL JDBC

In the PostgreSQL JDBC driver, cursor-based fetching typically requires a non-auto-commit transaction, a forward-only `ResultSet`, and a positive fetch size. When auto-commit is enabled, the driver may fetch the entire result under default behavior rather than using a cursor as expected. Details also depend on driver version and query structure.

### MySQL Connector/J

MySQL Connector/J supports multiple result-reading modes. Server-side cursor fetching generally requires configuring `useCursorFetch=true` alongside a positive fetch size; the driver may use server-side prepared statements depending on configuration. Some older streaming versions/modes use a special sentinel value `Integer.MIN_VALUE`. That is specific to Connector/J, not a portable JDBC rule; never copy that sentinel to other drivers.

### Oracle JDBC

Oracle JDBC uses row prefetch/fetch size mechanisms to control rows fetched per round trip. API names and defaults can change across driver/versions. LOB prefetching and data types also affect memory.

### SQL Server and other drivers

Drivers may use cursors, adaptive buffering, or custom mechanisms. Read documentation for your exact driver version and verify by observing network/memory. Never conclude streaming is active merely because `setFetchSize(500)` did not throw an exception.

## 6. Streaming `ResultSet` and connection lifecycle

Streaming lets the application process rows or batches without materializing the entire result. However, an open `ResultSet` typically keeps `Statement` and `Connection` occupied until reading completes or closes. With a connection pool, that connection remains borrowed and unavailable to other requests.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

void exportRows(DataSource dataSource) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             "SELECT id, status FROM orders ORDER BY id",
             ResultSet.TYPE_FORWARD_ONLY,
             ResultSet.CONCUR_READ_ONLY)) {
        statement.setFetchSize(500);
        statement.setQueryTimeout(30);

        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                exportOne(rows.getLong("id"), rows.getString("status"));
            }
        }
    }
}
```

This example demonstrates scoped ownership: `ResultSet` closes before `PreparedStatement`, and then `Connection` returns to the pool. `TYPE_FORWARD_ONLY` and `CONCUR_READ_ONLY` declare a forward-only read query; the driver still decides how fetching works. `setQueryTimeout(30)` is a statement timeout per contract/driver, not an overall deadline for the entire export.

### Streaming can hold connections very long

If `exportOne()` calls a network service or performs heavy CPU work inside every iteration, the cursor can stay open for minutes. Consequently:

- Connections stay held, starving the pool of slots.
- Transactions/cursors live long on the database.
- Snapshots/MVCC may retain old row versions and raise vacuum/cleanup pressure depending on the database.
- A mid-stream failure may force restarting the query from scratch without checkpoints.

Keep per-iteration loop processing fast and bounded. If downstreams are slow, consider reading finite pages into small batches, closing the connection, and then processing downstream; in return, you must manage checkpoints and cross-page consistency.

## 7. Transactions and cursor fetching

Some drivers stream via server-side cursors only while a transaction is open. For example, PostgreSQL JDBC generally requires `autoCommit=false` for cursor fetch. This keeps a transaction alive throughout reading.

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setReadOnly(true);
    connection.setAutoCommit(false);
    try {
        try (PreparedStatement statement = connection.prepareStatement(
                SQL, ResultSet.TYPE_FORWARD_ONLY, ResultSet.CONCUR_READ_ONLY)) {
            statement.setFetchSize(500);
            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    processRow(rows);
                }
            }
        }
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

This is a generic transaction template; cursor prerequisites and driver transaction handling must be verified for your database. Never leave read transactions open longer than necessary. `setReadOnly(true)` is a driver connection hint/property; it does not replace database read-only permissions.

### Do not confuse streaming with zero server resource usage

Cursors shrink data held on the client simultaneously, yet the server still retains cursor state, query execution context, and transaction resources. Streaming shifts some pressure from client heap to connection/transaction duration and database-side state. Both sides must be balanced.

## 8. Select needed columns and reduce row width

`SELECT *` can load unnecessary columns, including JSON, large text, binary, or LOBs. A fetch size of 500 wide rows can consume more memory than 2,000 narrow rows.

Prefer:

- Selecting only columns actually needed for the task.
- Avoiding fetching LOBs when only metadata or length is needed.
- Using projections/DTOs instead of materializing unneeded entity graphs.
- Avoiding eager-loading child relations per row where N+1 queries could arise.
- Checking driver data types and conversions.
- Using indexes and suitable query plans so the database does not scan/sort excessive rows.

Fetch size does not fix a bad query plan. If the database takes 40 seconds sorting an entire table before returning the first page, lowering fetch size will not remove that execution cost.

## 9. Pagination with LIMIT and OFFSET

Offset pagination splits results into positional pages:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = ?
ORDER BY created_at, id
LIMIT ? OFFSET ?;
```

The application computes `offset = pageNumber * pageSize` and binds `LIMIT` and `OFFSET` per database syntax. PostgreSQL/MySQL support `LIMIT/OFFSET`; SQL Server and Oracle use version-dependent pagination syntax. Use prepared statements to bind values and avoid concatenating SQL strings from inputs.

### Deterministic ordering is mandatory

Never paginate with `LIMIT/OFFSET` without a deterministic `ORDER BY`. Databases do not guarantee row order without ordering. Even when ordering by a non-unique column, tied rows can shift positions between pages.

Add a unique tie-breaker, such as `ORDER BY created_at, id`, where `id` is unique. Ordering must stay consistent across every page.

### Large offsets can be expensive

To return a page at offset 900,000, the database may have to read/discard many rows before returning the final 100, depending on the plan and indexes. Cost grows with offset and can cause high latency. Offset suits small pages or UIs jumping to arbitrary page numbers; for deep batch exports, keyset pagination is usually more efficient.

## 10. JDBC code for LIMIT/OFFSET

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;

List<OrderRow> loadPage(Connection connection, long tenantId,
                        int pageSize, long offset) throws SQLException {
    if (pageSize <= 0 || pageSize > 1_000) {
        throw new IllegalArgumentException("Invalid page size");
    }
    if (offset < 0) {
        throw new IllegalArgumentException("offset must be non-negative");
    }

    String sql = "SELECT id, created_at, status FROM orders "
        + "WHERE tenant_id = ? ORDER BY created_at, id LIMIT ? OFFSET ?";

    List<OrderRow> page = new ArrayList<>(pageSize);
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, tenantId);
        statement.setInt(2, pageSize);
        statement.setLong(3, offset);
        statement.setFetchSize(pageSize);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                page.add(new OrderRow(
                    rows.getLong("id"),
                    rows.getTimestamp("created_at").toInstant(),
                    rows.getString("status")));
            }
        }
    }
    return page;
}
```

This example assumes database support for `LIMIT ? OFFSET ?` and a small `OrderRow` DTO. Page size is capped at 1,000 to prevent clients from requesting an oversized page. `setFetchSize(pageSize)` is only a driver hint; `LIMIT` actually caps SQL rows returned. Do not return `page` and accumulate infinite pages into one large list if bounded memory is the goal.

## 11. Keyset pagination (seek method)

Keyset pagination uses the key values of the previous page's final row to seek the next page instead of skipping huge numbers of rows.

Assuming ascending order by `(created_at, id)`, the next query can be:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = ?
  AND (
      created_at > ?
      OR (created_at = ? AND id > ?)
  )
ORDER BY created_at, id
LIMIT ?;
```

After reading a page, capture the `(created_at, id)` pair of the last row as the cursor for the next page. The lexicographic predicate ensures rows sharing the same timestamp remain disambiguated by `id`.

### Why is keyset usually stabler than offset?

- Avoids scanning/skipping all prior rows in many matching plans.
- Inserting new rows before the cursor does not shift subsequent page positions as offset does.
- No large offset calculations required.
- Fits sequential batch jobs and key-based checkpointing well.

Keyset does not support jumping directly to page 500 without the prior page's cursor. The query needs a suitable index, such as a composite index `(tenant_id, created_at, id)` matching the query order.

### Nulls and sort direction

The example above assumes `created_at` is non-null and sorted ascending. If sort keys allow nulls, specify `NULLS FIRST/LAST` and express the cursor predicate accordingly. For descending sorts, flip comparison operators and sort direction. Always include a unique, stable tie-breaker.

## 12. Keyset pagination in JDBC

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

List<OrderRow> loadAfter(Connection connection, long tenantId,
                         Instant lastCreatedAt, long lastId,
                         int pageSize) throws SQLException {
    if (pageSize <= 0 || pageSize > 1_000) {
        throw new IllegalArgumentException("Invalid page size");
    }
    String sql = "SELECT id, created_at, status FROM orders "
        + "WHERE tenant_id = ? AND (created_at > ? "
        + "OR (created_at = ? AND id > ?)) "
        + "ORDER BY created_at, id LIMIT ?";

    List<OrderRow> page = new ArrayList<>(pageSize);
    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, tenantId);
        statement.setTimestamp(2, Timestamp.from(lastCreatedAt));
        statement.setTimestamp(3, Timestamp.from(lastCreatedAt));
        statement.setLong(4, lastId);
        statement.setInt(5, pageSize);
        statement.setFetchSize(pageSize);

        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                page.add(mapOrder(rows));
            }
        }
    }
    return page;
}
```

This snippet illustrates a non-null cursor and `OrderRow` DTO; `mapOrder()` is the application mapper. Preserve exact cursor precision matching the database column: truncating timestamp precision before reusing it can skip or duplicate rows with closely spaced timestamps. For the first page, run a separate query without cursor predicates or use a clearly designed sentinel; never pass `null` into a `>` comparison expecting SQL to treat it as the start of the table.

## 13. Consistency across pages

Multi-query pagination does not automatically produce a consistent snapshot. While the job runs, rows may be inserted, deleted, or updated:

- Offset pages can miss or duplicate rows when rows before the position are added/removed.
- Keyset avoids offset drift, yet rows whose sort keys are modified can still be skipped or reappear.
- Newly inserted rows with keys greater than the cursor can appear on later pages even though they did not exist when the job started.

Choose semantics per business needs:

- **Snapshot export:** needs a consistent snapshot; use appropriate transaction/isolation or database snapshot mechanisms, while watching out for long transactions holding connections and MVCC resources.
- **Incremental scan:** use immutable monotonic keys or watermarks, persist checkpoints, and let new rows beyond the watermark belong to the next run.
- **Best-effort listing:** accept concurrent mutations during traversal, explicitly documenting potential omissions/duplicates.

### Watermarks and checkpoints

You can fix an upper bound at start, such as `max(id)` or `created_at <= cutoff`, and keyset-scan up to that bound. This prevents most rows added after start time from leaking into the run, provided keys are immutable and suitable. For updates/deletes, stronger snapshot or version/checkpoint logic is needed.

Checkpoints must be persisted only after the page is processed successfully according to side-effect semantics. Checkpointing before committing side effects risks data loss on crash; committing side effects before checkpointing risks duplicate processing on retry. Use idempotency/deduplication or transactions/outbox when needed.

## 14. How do page size and fetch size work together?

Pagination caps the rows returned per query; fetch size tunes how the driver retrieves those rows. With page size 500 and fetch size 500, the driver might fetch the page in one batch, though one round trip is not guaranteed. With page size 5,000 and fetch size 500, the driver may fetch multiple batches per page.

Common pairings:

- Small page + matching fetch size: predictable memory, more queries/round trips.
- Large page + small fetch size: fewer page queries, but holds cursors longer and performs more fetches.
- Large page + large fetch size: higher potential throughput, higher peak memory and batch decode time.
- Small page + fetch size larger than page: hint may have no effect since SQL already caps rows.

Choose page size based on checkpointing/retry/consistency; choose fetch size based on driver/network/memory. The two values are related but not synonymous.

## 15. Memory budgets for query results

Estimate peak memory for one query:

\[
M_{query} \approx F \times (B_{driverRow} + B_{mappedRow}) + B_{appQueue} + B_{LOB}
\]

Where `F` is effective fetch size (not necessarily the hint value), `B_driverRow` is bytes/buffers retained by the driver per row, `B_mappedRow` is mapped object cost, `B_appQueue` is data queued for processing, and `B_LOB` is materialized/streamed LOB buffers.

With `C` concurrent queries:

\[
M_{concurrent} \approx C \times M_{query} + M_{fixed}
\]

This is an approximate sizing model. Object headers, alignment, string representations, driver internals, direct/native buffers, compression, and GC timing alter actual numbers. Calibrate with heap dumps, JFR, allocation profiling, and RSS/NMT.

### Rough calculation example

Suppose an effective batch of 500 rows averages 4 KiB per row after decoding and mapping (driver + DTO combined), and each query retains 2 MiB of auxiliary buffers:

\[
500 \times 4\,KiB + 2\,MiB \approx 4\,MiB
\]

With 20 such concurrent queries, data alone is roughly 80 MiB before accounting for baseline heap, downstream queues, LOBs, connection objects, and other overhead. If the application retains all 100,000 DTOs, fetch size is no longer the primary memory bound.

## 16. Bounding concurrency by memory and connection pool

A streaming query usually holds a connection for as long as `ResultSet` remains open. If the pool has 30 connections and 30 export jobs run concurrently, other business requests may have zero connections available.

Set separate bounds:

- Concurrent export/report queries.
- Page workers actively reading the database.
- Batches awaiting downstream processing.
- Connections allowed for bulk workloads.
- Total bytes retained in batch queues.

Use a semaphore/bulkhead to allow only a limited number of large exports concurrently. Never let batch jobs consume the entire connection pool; consider a separate pool or workload class if database and operations support it.

### Pool sizing is not thread count

A worker thread holds a connection while a streaming query runs; a virtual thread still holds a connection too. Adding threads does not give the database extra capacity. Pool size must reflect database `max_connections`, query latency, transaction duration, downstream limits, and service replica count.

## 17. Avoid retaining entire results on the heap

The following code scales heap usage with total row count:

```java
List<OrderRow> all = new ArrayList<>();
while (rows.next()) {
    all.add(mapOrder(rows));
}
```

A small fetch size does not solve this because every DTO stays inside `all`. Instead, process row by row or in bounded batches:

```java
List<OrderRow> batch = new ArrayList<>(500);
while (rows.next()) {
    batch.add(mapOrder(rows));
    if (batch.size() == 500) {
        processBatch(batch);
        batch.clear();
    }
}
if (!batch.isEmpty()) {
    processBatch(batch);
}
```

`processBatch()` must finish or transfer ownership into a bounded queue before `clear()`. Pushing batches into an unbounded executor queue still grows memory with total results. Do not retain references to DTOs after processing unless needed.

### Downstream backpressure

If the database reads faster than the destination service processes, the producer must slow down. Use bounded queues, semaphores, or reactive backpressure. Do not spawn thousands of futures holding DTOs or submit unbounded pages to an executor. If the downstream stalls, pause database reads or abort the job upon deadline.

## 18. BLOB/CLOB and large row payloads

LOBs can cause row sizes to vary dramatically. Avoid calling `getBytes()`/`getString()` on multi-megabyte values unless full heap retention is needed. Use `getBinaryStream()` or `getCharacterStream()` and process in chunks.

```java
try (ResultSet rows = statement.executeQuery()) {
    while (rows.next()) {
        try (InputStream content = rows.getBinaryStream("document_blob")) {
            copyToBoundedSink(content);
        }
    }
}
```

LOB streams typically depend on `ResultSet`, statement, and connection remaining open. Read/close the stream before advancing to the next row or closing the result set, per driver contract. Do not enqueue a LOB stream to another worker after closing the connection. If async processing is required, spool to a quota-bounded temp file with clear ownership or copy to a bounded buffer before releasing the connection.

### A single LOB row can exceed budget even with fetch size 1

Fetch size 1 is still unsafe if a single row holds a 2 GiB BLOB and the application materializes it completely. Cap LOB bytes, stream them, and check size before loading when the database supplies reliable metadata; still count actual bytes while reading.

## 19. Query timeout, network timeout, and deadlines

`Statement.setQueryTimeout(seconds)` sets a statement execution time limit per the JDBC driver. Drivers normally try to cancel the statement on timeout, though ability to interrupt the DB operation and return timing depend on driver/server.

`Connection.setNetworkTimeout(executor, milliseconds)` bounds waiting for a network response on the connection per the JDBC API; on expiration, the connection may be marked closed. This API does not replace query timeouts or business deadlines and requires a suitable executor.

Distinguish:

| Limit | Scope |
|---|---|
| Pool acquisition timeout | Waiting to borrow a connection |
| Query timeout | Statement/query runtime per driver |
| Network timeout | Waiting on connection network response |
| Overall deadline | Combined queue wait, query, fetch, mapping, and downstream processing |

A query may return rows quickly while downstream processing drags; `setQueryTimeout()` does not bound the full export. Track a monotonic deadline at the application layer and stop paging/processing when expired. On cancellation, close `ResultSet`/statement per owner and check whether the connection is healthy enough to return to the pool.

## 20. Indexes, query plans, and page latency

Good pagination requires a good query plan. For a keyset query on `(tenant_id, created_at, id)`, a matching composite index allows the database to seek straight to the cursor and read sequentially. If filters/sorts miss the index, the database may scan/sort huge datasets for every page.

Inspect:

- `EXPLAIN`/execution plans for your database.
- Estimated vs. actual rows.
- Rows scanned/read vs. rows returned.
- Sort/hash spills to disk and temp space.
- Index selectivity and index column ordering.
- Query latency across page depths.
- Lock waits, I/O waits, and buffer cache behavior.

Do not add indexes for one query without weighing write overhead and storage. Fetch size is client fetch control; it does not reduce rows the database scans when the SQL plan is inefficient.

## 21. Pool occupancy and connection hold time

A streaming query may use little heap yet hold a connection long. Connection pools measure active/idle/pending and acquisition wait; track duration from borrow to return.

If a batch job reads 10 million rows over 20 minutes on one connection, a pool slot stays occupied for 20 minutes. Splitting into keyset pages, closing connections between pages, and checkpointing frees the slot; in trade, each page opens a new transaction/query and consistency must be designed.

### Avoid holding connections across external service calls

If every row requires an HTTP call, avoid keeping `ResultSet`/connection open during slow network calls whenever possible. Read a bounded page, close result set/connection, and then process the page. Alternatively, decouple the pipeline via a bounded queue with backpressure. The choice depends on snapshot consistency, latency, and pool capacity.

## 22. Observability for large queries

Track by query class/job, avoiding unbounded-cardinality labels like raw SQL literals or raw tenant IDs:

| Metric | Meaning |
|---|---|
| Query duration p50/p95/p99 | Execution/fetch duration per query class |
| Rows returned | Actual rows read by the application |
| Rows per page | Actual page size |
| Effective fetch behavior | Fetch/batch count if exposed by driver |
| Page count and page latency | Analyzing cost across page depth |
| Bytes/LOB bytes read | Estimated network and LOB volume |
| Active cursor/resultset age | Detecting long-open cursors |
| Connection hold duration | How long connections stay borrowed |
| Pool active/idle/pending/acquire wait | Detecting pool exhaustion |
| Heap used/allocated/GC pause | Detecting full materialization or oversized batches |
| RSS/native/direct memory | Detecting off-heap driver/network memory |
| Transaction age | Detecting long-lived transactions/cursors |
| Cleanup/cancel failures | Detecting result sets/statements failing to stop cleanly |

### Useful alerts

- Rising pool pending alongside high connection hold duration.
- Heap growing proportionally to rows read rather than staying flat per batch.
- Spiking GC pauses/allocations while exports run.
- Page latency climbing steeply with offset.
- Transactions/cursors living too long.
- LOB bytes or row width exceeding budgets.
- Cancelled queries failing to return connections or triggering repeated evictions.

## 23. Testing fetch size and pagination

Benchmarks should cover varied data sizes and concurrency levels:

1. Result set smaller than one fetch batch.
2. Result set many times larger than fetch size.
3. Narrow rows and wide rows.
4. Small/large LOBs and LOB streaming.
5. Fetch size 0/default, 100, 500, 1,000, and driver-appropriate levels.
6. First offset page and deep offset pages.
7. Keyset pages with proper index vs. missing index.
8. Single query and many concurrent queries.
9. Fast consumers and slow consumers.
10. Timeouts/cancellations mid-batch and connection pool return.
11. Concurrent inserts/updates/deletes during pagination.
12. Restarting/resuming a job from a checkpoint.

Measure throughput, p95/p99, peak heap, allocations, GC, RSS, FDs, connection hold duration, pool waits, database CPU/I/O, and temp disk. Run against the exact production database/JDBC driver/protocol versions.

## 24. Runbook when large queries spike heap or exhaust pools

1. **Identify query and row count:** how many rows, what row width, and how many LOB bytes does the query return?
2. **Check reading behavior:** does the driver materialize everything or cursor-fetch; is fetch size actually applied?
3. **Check application code:** are DTOs collected into a list, cache, or unbounded queue?
4. **Check concurrency:** how many large queries run concurrently and how many batches does each hold?
5. **Check the pool:** connection hold duration, pending borrowers, cursor/transaction age.
6. **Check pagination:** deep offsets, unstable ordering, or mismatched keyset predicates/indexes?
7. **Check LOBs:** are `getBytes()`/`getString()` called on large payloads?
8. **Check query plan:** rows scanned, sorts, spills, and indexes.
9. **Check cancellation:** do timeouts close result sets/statements and return/evict connections cleanly?
10. **Adjust carefully:** test changes to fetch size, page size, concurrency, and bounded batches; re-measure heap/latency/pool.

Do not raise fetch size just because a query is slow; the cause may be the query plan, database locks, or downstream processing. Do not raise pool size if exports hold connections too long; that can overload the database further.

## 25. End-to-end example: exporting data with keyset pages and bounded batches

A job needs to export millions of orders. A sound design might:

1. Select only required columns, omitting LOBs if the export does not need their contents.
2. Define an immutable/unique ordering `(created_at, id)` with a matching index.
3. Establish watermark or snapshot semantics for the export run.
4. Read 500-row pages via keyset pagination.
5. Set fetch size appropriate to the driver and measure behavior.
6. Map pages into small DTOs without keeping the full export on the heap.
7. Process/write batches to a temporary file or bounded sink.
8. Close `ResultSet`, statement, and connection after each page if consistency permits.
9. Persist checkpoints after each page is durably written per idempotent semantics.
10. Bound job concurrency, disk/memory budgets, deadlines, and cancellation.
11. On restart, resume after the checkpoint cursor; avoid duplicate writes via output partitioning or an idempotent sink.
12. Monitor rows/page, page duration, heap, pool wait, connection hold, and checkpoint lag.

If a single consistent snapshot is strictly required, do not arbitrarily open/close transactions between pages; use database-supported snapshot/export mechanisms and evaluate the cost of long transactions. If the workload allows incremental watermark scans, keyset pages with short-lived connections are usually easier to keep pool-safe.

## 26. Review checklist

When reviewing JDBC code reading large results, check:

1. Are only needed columns selected, avoiding overly wide rows/LOBs?
2. Is `setFetchSize()` set before execute and verified against the exact driver/version?
3. Does the driver genuinely use a cursor/stream or materialize all results?
4. Are `ResultSet`, `Statement`, and `Connection` closed according to ownership?
5. Do cursors/transactions hold connections too long?
6. Are fetch size, page size, and concurrency covered by a memory budget?
7. Does the application collect full results or use unbounded queues?
8. Does pagination have deterministic `ORDER BY` with a unique tie-breaker?
9. Do deep offsets cause heavy scan/skip overhead; is keyset suitable?
10. Do keyset predicates, null ordering, and indexes align?
11. Are cross-page consistency, watermarks, and checkpoints defined?
12. Are LOBs streamed rather than materialized?
13. Are query timeout, network timeout, and overall deadline kept distinct?
14. Does cancellation clean up cursors/statements and return/evict connections properly?
15. Are metrics present for heap, GC, row counts, fetch/page duration, pool wait, and transaction age?

## 27. Key takeaways

- `setFetchSize()` is a driver hint for rows per trip; it does not cap total rows and is not a byte budget.
- Drivers differ on cursor/streaming; verify documentation and behavior for your exact database/JDBC driver/version.
- Streaming can reduce client heap while holding connections, cursors, and transactions longer.
- `ResultSet`, `Statement`, and `Connection` must be closed per ownership; never return a connection to the pool while workers still read results/LOB streams.
- Fetch size and page size are distinct parameters: fetch size controls batch fetching, while pagination bounds each query.
- Offset pagination supports jumping to arbitrary pages, but grows costly at deep offsets and is sensitive to mutations.
- Keyset pagination uses stable cursor keys, unique tie-breakers, and matching indexes; great for sequential/checkpointed scans.
- Multiple page queries do not automatically create a snapshot; specify isolation, watermarks, or mutation-tolerant semantics.
- Never retain all DTOs in a list; use bounded batches/queues and backpressure.
- Stream BLOB/CLOB columns in chunks; a small fetch size does not protect against materializing a single huge LOB.
- Memory budgets must account for fetch batches, mapped objects, LOBs, concurrency, queues, and native memory.
- Monitor heap/GC/RSS, connection hold/pool waits, query/page latency, row/LOB bytes, and transaction/cursor age.

Fetch size, pagination, and memory budgets must be designed together. When drivers fetch in controlled batches, queries paginate stably, applications process bounded batches, and connections/transactions close on time, large queries can run with predictable memory without exhausting connection pools or overloading the database.
