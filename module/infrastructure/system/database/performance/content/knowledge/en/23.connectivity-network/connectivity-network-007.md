# Result Size, Streaming, and Holding Connections Long-Term

A query can run fast inside the DBMS yet the API still responds slowly because it must transfer a large result set over the network, decode every row, map it to objects, and send it onward to the client. If the driver loads the entire result into RAM before the application processes it, application memory can surge. If the application reads incrementally while holding a cursor and connection for too long, the connection pool gets tied up, transactions stretch out, and other requests must wait.

In the **DATABASE_PERFORMANCE** module, performance optimization must be grounded in load measurement, execution plans, statistics, and data access mechanisms. The **Connectivity and Network** chapter helps learners understand the impact of result size, streaming, and connection hold times. This lesson focuses on reducing returned data volume, choosing between pagination and streaming, tuning fetch size, handling backpressure, managing cursors and transactions, and separately measuring DBMS processing time, network transfer time, and client consumption time.

After this lesson, learners will be able to:

- Estimate result size from row count, row width, and selected columns.
- Explain why `SELECT *` and large LOB columns increase RAM, I/O, and transfer time.
- Distinguish buffered results, batched fetching, cursor streaming, and pagination.
- Choose fetch size based on network latency, row width, memory, and client processing time.
- Identify backpressure when the application reads results slower than the DBMS produces rows.
- Understand how long-running cursors and transactions affect connection pools, snapshots, locks, and vacuum/undo.
- Design connection pools, timeouts, and concurrent stream limits.
- Evaluate TCP/TLS, round trips, compression, batching, and N+1 queries.
- Measure execute time, fetch time, transferred bytes, client memory, and connection hold time.
- Choose safe large-data export patterns while still meeting business requirements.

## 1. Result size is part of query cost

### 1.1. Query duration does not end when the DBMS finds rows

A read request typically passes through multiple stages:

1. The application sends SQL and parameters via the driver.
2. The DBMS parses, plans, and executes.
3. The DBMS produces result rows.
4. The driver receives data over the network protocol.
5. The driver decodes data types and builds row structures.
6. The application reads, transforms, or processes each row.
7. The application serializes results and sends them onward to users or another service.

User-observed time can be represented generally as:

\[
T_{end-to-end} =
T_{queue} + T_{execute} + T_{fetch} +
T_{decode} + T_{application} + T_{response}
\]

These stages can overlap when streaming or pipelining is active. The formula helps classify where time is spent, rather than serving as an exact additive sum across every driver.

Measuring only DBMS execute time can miss fetching and client processing. A query returning 10 rows may finish quickly; a query returning 5 million rows can take minutes to transfer and consume even if the execution plan shows no obvious bottleneck.

### 1.2. Row count and row width

Result size depends on both row count and average bytes per row.

Estimation model:

\[
ResultBytes \approx RowCount \times AverageRowWidth
\]

For example, a query returning 2 million rows averaging 600 bytes produces roughly 1.2 GB of raw data before accounting for protocol overhead, metadata, application objects, and JSON/CSV formatting.

Actual width can differ from declared column length. `VARCHAR(500)` does not mean every row always takes 500 bytes; measure the actual data distribution. Conversely, a `JSON`, `TEXT`, `XML`, or `BLOB` column can hold huge payloads and spike row size dramatically.

When estimating, inspect:

- Actual row count after filtering.
- Average and high-percentile lengths of each column.
- Encoding and charset.
- `NULL` values and representation overhead.
- Whether LOB types transfer inline or via a separate mechanism.
- Protocol, driver, and object serialization overhead.

### 1.3. SELECT * can multiply costs severalfold

Example:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :start_time
  AND created_at < :end_time;
~~~

If the application needs only `order_id`, `created_at`, and `status`, also fetching `payload`, `notes`, `JSON`, or LOB columns increases:

- Bytes the DBMS must read or access.
- Bytes sent over the network.
- Driver RAM used to buffer rows.
- Application RAM used to allocate objects.
- Decoding, mapping, and serialization time.
- Garbage collection or memory allocation pressure.
- Connection time spent serving the request.

List only the required columns:

~~~sql
SELECT order_id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :start_time
  AND created_at < :end_time;
~~~

Proper projection can cut both DBMS I/O and network overhead. With a covering index, the DBMS can sometimes even avoid full table access; that depends on the index and execution plan.

### 1.4. One large column can dominate the entire result

Suppose each row has `order_id`, `created_at`, `status`, a `description` averaging 2 KB, and a `document_blob` averaging 200 KB. If an API only displays order ID and status yet still selects `document_blob`, payload size can grow hundreds of times. Separate frequently read metadata from large content, or load the large content only when the user opens details.

For LOBs, a two-step query can help: fetch the ID list and metadata first, then fetch large payloads by ID only when genuinely needed. Avoid N+1 requests when loading LOBs individually; batch by ID groups or use a dedicated bounded download endpoint.

### 1.5. Client-side cost also scales with row count

A row in a `ResultSet` does not occupy only its wire bytes. The driver can allocate objects, buffers, and metadata; the application can map rows into entities, DTOs, maps, or JSON objects. Object heap overhead is often larger than the raw data.

For example, 1 million rows with a 200-byte payload does not mean the application needs only 200 MB of heap. If each row allocates multiple separate objects and strings, total heap can be substantially higher. Measure heap allocation and peak memory in the actual runtime.

## 2. Reduce data volume before optimizing transfer

### 2.1. Filter in the DBMS

If the client needs only data for one tenant or one time window, push predicates into SQL so the DBMS eliminates rows before sending:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :from_time
  AND created_at < :to_time
  AND status = 'PAID';
~~~

Filtering in the DBMS typically lowers rows sent over the wire and data the application must process. Ensure predicates have an appropriate access path and preserve semantics.

### 2.2. Aggregate where the data lives

If the application only needs daily total revenue, do not download every order row and sum them in application code:

~~~sql
SELECT
    CAST(created_at AS DATE) AS order_day,
    SUM(total_amount) AS revenue,
    COUNT(*) AS order_count
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :from_time
  AND created_at < :to_time
GROUP BY CAST(created_at AS DATE)
ORDER BY order_day;
~~~

The DBMS returns far fewer aggregated rows. However, check expressions on date columns, indexes, and partition keys if any; you can filter directly on a timestamp range and cast to date only in the grouping step.

Aggregating in the DBMS can raise query CPU or workspace usage. Still, when the final output is much smaller than the input, reducing network transfer and client processing usually pays off.

### 2.3. Return only fields needed by the current screen

A list API usually needs only a small subset of columns. Do not reuse the same detail query for both the list page and the single-record detail page.

You can separate:

- List endpoint: ID, name, status, timestamp, and a few display fields.
- Detail endpoint: full fields and LOBs.
- Export endpoint: large-data download flow with its own limits.

Separating them gives each flow an appropriate payload budget, timeout, and concurrency cap.

### 2.4. Avoid N+1 queries

N+1 occurs when the application reads N rows and then sends an extra query per row to fetch related data. For instance, fetching 500 customers and firing a separate query for each customer's order count creates 501 round trips.

Instead of:

~~~text
1 query fetching 500 customers
500 queries fetching order info for each customer
Total: 501 queries / logical round trips
~~~

Use a JOIN, aggregate, or batch query:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE c.region_id = :region_id
GROUP BY c.customer_id, c.customer_name;
~~~

A JOIN can cause duplicates or fan-out if the grain is not well defined. Preserve exact semantics and inspect the execution plan. Alternatively, fetch the ID list and query in chunks using `WHERE customer_id IN (...)`, bounded by batch size and DBMS parameter limits.

### 2.5. Batching cuts round trips, but avoid oversized batches

Sending a batch of multiple operations reduces network round trips and parse/execute overhead. However, overly large batches can:

- Hold excessive data in client RAM.
- Create long transactions.
- Hold locks or old versions longer.
- Increase log volume and rollback costs.
- Cause I/O and CPU bursts.
- Make timeouts or retries costly.

Choose batch size based on row count, payload size, network latency, and rollback cost. For import/export, checkpointed batches usually recover more cleanly than one giant transaction.

## 3. Full buffering, batched fetching, and streaming

### 3.1. Full result buffering (buffered result)

Some drivers or APIs load the entire result into the client before returning control to the application. This is simple: once the query finishes, the application can iterate multiple times without holding the connection across reads.

Drawbacks:

- Peak memory scales with the full result size.
- Delay before the application starts processing can be long.
- A large result can trigger GC pressure or `OutOfMemoryError`.
- Concurrent buffered requests multiply client RAM usage with concurrency.

Buffered results fit small, strictly bounded result sets that may be traversed multiple times. Do not use them by default for millions of rows or large LOB payloads.

### 3.2. Batched fetching (fetch size)

Fetch size controls how many rows the driver requests or receives per fetch round, depending on the driver and cursor mode. Instead of pulling the entire result, the driver receives one batch, the application processes it, and then fetches the next batch.

Small fetch size:

- Reduces data buffered in memory at once.
- Can increase the number of round trips.
- Can raise protocol overhead and network latency impact.

Large fetch size:

- Reduces the number of round trips.
- Can raise throughput over high-latency links.
- Increases driver and application RAM usage.
- Can hold connections longer if each batch is processed slowly.

Fetch size is a trade-off parameter with no single universal optimum. Tune it according to actual row width and latency.

### 3.3. Cursor-based streaming

Streaming lets the application read results incrementally rather than materializing everything in client memory. The driver may use a server-side cursor, protocol portal, or internal fetch mechanism depending on DBMS and driver.

General flow:

~~~text
Application sends query
      |
      v
DBMS executes and prepares results
      |
      v
Driver receives a batch
      |
      v
Application processes rows in the batch
      |
      v
Driver requests the next batch
      |
      v
Repeat until results are exhausted
~~~

Streaming caps client peak memory, yet usually keeps the statement, cursor, and connection open throughout reading. If the cursor depends on a transaction, the transaction may also stay open long.

### 3.4. Streaming does not mean the DBMS always produces rows on demand

A query with `ORDER BY`, `DISTINCT`, `GROUP BY`, a hash join, or window functions may need to process much or all of its input before emitting the first row. Driver streaming does not eliminate DBMS workspace or sorting.

Distinguish:

- Driver-layer streaming: the client receives chunks incrementally.
- Execution-plan pipelining: plan operators pass rows continuously.
- Blocking operators: operators that must accumulate or sort data before emitting output.

If a query contains a blocking operator, time to first row can still be high even when the client uses a cursor.

### 3.5. Choosing between buffered and streaming

| Criterion | Buffered result | Batched fetch / streaming |
|---|---|---|
| Client peak RAM | Scales with total result | Generally bounded by batch and in-flight objects |
| Round trips | May be fewer once loaded | May require multiple fetch exchanges |
| Start of processing | May wait for substantial data load | Can start after the first batch |
| Connection hold time | Can be shorter if download completes fast | Can span the entire client read duration |
| Complexity | Simple | Must close cursors and handle mid-stream errors |
| Best suited for | Small, bounded results | Large results, sequential processing, or exports |

## 4. Fetch size and network latency

### 4.1. Round trips carry fixed overhead

Each fetch typically incurs protocol overhead and network latency. If fetch size is too small, the driver must send many requests to retrieve all rows.

For example, a result with 100,000 rows:

- Fetch size 100: roughly 1,000 batch fetches.
- Fetch size 1,000: roughly 100 fetches.
- Fetch size 5,000: roughly 20 fetches.

This is an idealized division; drivers may fetch extra rows, prefetch, or adjust framing per protocol. Actual round trips should be measured using driver metrics or network tracing.

If RTT between application and DBMS is 5 ms, 1,000 sequential fetches can add substantial wait time. Raising batch size can cut round trips, while requiring accounting for bytes per batch and RAM.

### 4.2. Estimating batch memory

An estimate:

\[
BatchMemory \approx FetchSize \times AverageRowWidth
\]

If fetch size is 2,000 rows and average row width is 1.5 KB, raw payload per batch is roughly 3 MB. Driver buffers and object mapping can require more than that.

With 20 concurrent streams each holding 3 MB of raw payload, batches alone consume roughly 60 MB before overhead. Use p95 row width when data is heavily skewed, not just the mean.

### 4.3. Tuning for bandwidth and latency

Over high-latency links with ample bandwidth, larger batches can boost throughput by reducing round trips. Over bandwidth-constrained links or RAM-limited clients, smaller batches help control peak memory and avoid oversized buffers.

Measure:

- RTT between application and DBMS.
- Network throughput.
- Bytes received/sent.
- Number of fetch round trips.
- Effective batch size.
- Decode and processing time per batch.
- Connection hold duration.
- Client peak heap.

Do not raise fetch size merely because a query returns many rows. If each row carries a 1 MB LOB, a 1,000-row batch creates roughly 1 GB of payload.

### 4.4. Prefetching and pipelining

Some drivers prefetch the next batch while the application processes the current one or use pipelining. This can hide network latency, yet increases in-flight buffers and complicates backpressure.

Read the specific driver's documentation. Do not assume fetch size equals the exact number of rows held in RAM or a fixed round-trip count.

## 5. Backpressure: when the client consumes slowly

### 5.1. What is backpressure?

Backpressure occurs when the consumer cannot process data as fast as the producer or transport delivers it. For DB queries, the DBMS/driver may produce rows quickly while the application reads, transforms, or writes downstream slowly.

Example:

- DBMS produces 20,000 rows/sec.
- Network transfers 15,000 rows/sec.
- Application processes only 5,000 rows/sec.

If buffer layers are unbounded, queued data accumulates and drives up RAM. If buffers are bounded, the producer must wait or throttle. In a synchronous JDBC loop, slow application reads delay the next fetch; the cursor and connection remain held.

### 5.2. Impact on the DBMS and connection pool

A slow-reading stream can:

- Hold a connection for a long time.
- Keep cursors and statements open.
- Pin a transaction or snapshot long if the cursor requires a transaction.
- Exhaust connection pool slots.
- Increase wait times for new requests.
- Retain server-side resources tied to the cursor or query.
- Delay dependent operations sharing the transaction.

Not every DBMS holds locks for a streaming `SELECT` in the same way. Snapshots, MVCC, isolation level, and cursor semantics determine which resources stay pinned. Verify the specific engine and transaction mode.

### 5.3. Bounded buffers

In application pipelines, use bounded queues or fixed-size buffers instead of unbounded queues. When the consumer slows down, the producer must block or slow down rather than piling data onto the heap.

Pseudocode example:

~~~java
BlockingQueue<RowBatch> queue =
    new ArrayBlockingQueue<>(4);

// Producer reads at most 4 pending batches.
// Consumer processes and frees a batch before producer continues.
~~~

This illustrates the coordination model, not production-ready code. Handle errors, cancellation, cursor closing, and shutdown so the producer does not hang if the consumer stops.

### 5.4. Cancelling streams when the client aborts

If the client disconnects or a user leaves the page, the application must cancel in-flight work:

1. Mark the request as cancelled.
2. Stop reading additional rows.
3. Cancel the statement if supported by driver/DBMS.
4. Close the `ResultSet`/cursor and statement.
5. Roll back the transaction if one was opened for the task.
6. Return the connection to the pool only after confirming clean state.

Never return a connection to the pool while a cursor or transaction remains open. A dirty connection can break the next request, leak resources, or expose unintended session state.

## 6. Cursors and connection hold time

### 6.1. Cursors are typically bound to a connection

Server-side cursors are usually created within a specific session/connection. The application must keep using that same connection to fetch subsequent batches. You cannot arbitrarily fetch the first batch on connection A and the next on connection B unless the system provides dedicated support.

Thus, streaming saves client RAM yet can occupy a connection much longer. If the application reads a million rows and processes them over several minutes, that connection can stay pinned the entire time.

### 6.2. Connection pools have finite slots

Suppose a pool has 40 connections. If 30 connections are held by export streams for 2 minutes, only 10 slots remain for OLTP requests. As request traffic rises, connection wait times climb even though the DBMS has spare CPU and RAM.

Monitor:

- Active, idle, and pending connections.
- Connection acquire wait time.
- Connection hold time.
- Number of open streams.
- Fetch time per batch.
- Active transaction/cursor counts.
- Requests timing out waiting on the pool.

Do not simply raise pool size to eliminate queues. A larger pool allows more concurrent queries, increasing memory pressure and DBMS load.

### 6.3. Long transactions have engine-specific impacts

A long read transaction can pin an old snapshot or hinder data-version cleanup:

- PostgreSQL: long transactions/snapshots can pin an old `xmin`, preventing vacuum from removing dead tuples and contributing to table/index bloat.
- MySQL InnoDB: long read views can retain old versions in undo history, slowing purge cleanup.
- Oracle: consistent reads rely on undo; long read transactions increase undo retention needs and risk `snapshot too old` if undo space runs low.
- SQL Server: impact depends on isolation level and row versioning; long transactions under version-store modes keep versions longer, while lock-based isolation may hold locks depending on the query.

A long `SELECT` does not automatically hold all row locks in every engine. Check isolation level, cursor type, and transaction semantics before concluding.

### 6.4. Late cursor closure

Common mistakes:

- Failing to close `ResultSet` across all error branches.
- Keeping transactions open while calling external services.
- Streaming results directly to an HTTP client without handling client disconnects.
- Using a connection inside a callback that outlives query completion.
- Leaving a cursor open while a user downloads data slowly.

Close resources with `try-with-resources` or equivalent constructs, set timeouts, and separate non-DB processing time from transactions whenever possible.

## 7. Pagination or streaming?

### 7.1. User-driven pagination

Pagination fits when users view small pages at a time and may navigate back later. The API returns 20 or 50 rows per request, and the client asks for the next page when ready.

`OFFSET`/`LIMIT` is simple, yet large offsets force the DBMS to skip many rows. Keyset pagination uses the last key values from the previous page to resume, which is typically more stable on large datasets when backed by an index.

Keyset example by timestamp and ID:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at AND order_id < :last_order_id)
  )
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
~~~

The first page omits the cursor predicate; subsequent pages bind the two values from the last row of the prior page. An appropriate index could be `(tenant_id, created_at DESC, order_id DESC)`, depending on the DBMS.

### 7.2. Streaming suits large sequential processing

Streaming fits when the entire dataset must be processed without holding all of it in RAM:

- Data exports.
- Report file generation.
- Syncing data to another system.
- Stream-based calculations.
- Sequential batch processing.

If the user needs only one page, streaming the entire table is wasteful. If a job needs every row, multi-request pagination adds many round trips and struggles to maintain a consistent snapshot; cursor streaming may fit better if transaction lifetime is controlled.

### 7.3. Keyset pagination does not solve everything

Keyset pagination requires deterministic ordering and a unique cursor key. If sorting by a non-unique column, add a tie-breaker. If data mutates between requests, rows can shift order, duplicate, or drop depending on semantics.

If a consistent snapshot across pages is required, define how to preserve the snapshot or use a fixed watermark. Keeping a transaction open across the entire time a user browses pages causes long-running issues; a watermark or snapshot export may fit better depending on business rules.

### 7.4. Very large exports may need async jobs

For tens of millions of rows, keeping an HTTP request and DB connection open until the user finishes downloading is often unsuitable. An alternative pattern:

1. The user submits an export request.
2. The system enqueues a job.
3. A worker reads data via bounded batches/cursors.
4. The worker writes the file to object storage or a file store.
5. The job updates status and download expiration.
6. The user downloads the file once ready.

This decouples DB connection lifetime from browser download speed. Manage file access permissions, retention expiry, retries, checkpoints, and worker concurrency limits.

## 8. Driver and DBMS examples

Fetch size and cursor APIs are not uniform across drivers. Verify the exact driver version, auto-commit behavior, prepared statement settings, and protocol in use.

### 8.1. JDBC: reading a ResultSet in batches

General Java example:

~~~java
String sql = """
    SELECT order_id, created_at, total_amount
    FROM orders
    WHERE tenant_id = ?
    ORDER BY order_id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
         connection.prepareStatement(
             sql,
             ResultSet.TYPE_FORWARD_ONLY,
             ResultSet.CONCUR_READ_ONLY)) {

    statement.setLong(1, tenantId);
    statement.setFetchSize(500);

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long orderId = resultSet.getLong("order_id");
            Timestamp createdAt = resultSet.getTimestamp("created_at");
            BigDecimal total = resultSet.getBigDecimal("total_amount");

            process(orderId, createdAt, total);
        }
    }
}
~~~

This is an illustrative template. `setFetchSize(500)` is a driver hint, not a guarantee that every driver uses a server-side cursor or buffers exactly 500 rows. Verify behavior via documentation and measurement.

### 8.2. PostgreSQL JDBC

With PostgreSQL JDBC, cursor-based fetching typically requires:

- Forward-only `ResultSet`.
- Positive fetch size.
- Auto-commit disabled while reading the cursor.
- Transaction remaining open during fetch.

Example:

~~~java
connection.setAutoCommit(false);

try (PreparedStatement statement = connection.prepareStatement(
        sql,
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {

    statement.setFetchSize(1000);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            processRow(rs);
        }
    }

    connection.commit();
} catch (Exception e) {
    connection.rollback();
    throw e;
}
~~~

When using a cursor, the transaction stays open until fetching completes and commits/rolls back. Avoid slow non-DB work inside the loop if it prolongs the snapshot. Verify exact settings and behavior against your pgJDBC version.

### 8.3. MySQL Connector/J

MySQL Connector/J offers multiple buffering and cursor-fetch modes. In some configurations, the driver buffers the entire `ResultSet` by default. Cursor-based fetching with server-side prepared statements may require configuring `useCursorFetch=true`, enabling server-side prepared statements, and setting a positive fetch size. Exact behavior depends on the Connector/J version and statement type.

Do not assume calling `setFetchSize()` alone suffices. Inspect driver configuration, memory profile, and round-trip counts. Certain specialized streaming modes restrict running other queries on the same connection until the `ResultSet` is completely consumed.

### 8.4. SQL Server JDBC

The SQL Server JDBC driver supports buffering and adaptive buffering modes for results, alongside fetch size options. Consult driver docs to see how they apply to large data types and specific `ResultSet` configurations.

With adaptive buffering, the driver can read data on demand rather than holding entire rows in memory. Even so, the `ResultSet` still holds the connection and statement until closed. Measure connection hold duration and behavior when clients read slowly.

### 8.5. Oracle JDBC

Oracle JDBC provides row prefetch/fetch size settings to tune how many rows are fetched per round trip. Raising prefetch can reduce round trips while increasing memory usage and potentially reading ahead of what the application actually consumes.

For LOBs, streaming via locators or chunked read APIs can be better than materializing the entire payload. Verify transaction semantics and connection hold time while reading LOBs.

### 8.6. Driver-specific behavior must be measured

A similarly named setting can carry different semantics across drivers. Document:

- Driver name and version.
- Protocol mode.
- Auto-commit and transaction isolation.
- Fetch size/prefetch.
- Whether a server-side cursor is actually used.
- Buffered vs. adaptive result mode.
- Number of fetch round trips.
- Client peak memory and connection hold time.

## 9. Network, protocol, and encryption

### 9.1. Throughput and round trips are distinct limits

A network link can have high bandwidth yet high latency. If the application performs many small sequential fetches, latency can dominate total time even when total bytes are modest.

Conversely, a huge batch reduces round trips yet can hit throughput limits or hold large buffers longer.

Distinguish:

- Latency: time for one exchange.
- Throughput: data transferred per second.
- Bandwidth: maximum capacity of the link.
- RTT: round-trip time of a packet/exchange.
- Packet loss and retransmissions: can degrade throughput.
- Connection setup: DNS, TCP handshake, TLS handshake, and authentication.

Reusing connections via a pool reduces connection setup overhead, while idle connections need proper timeouts and validation.

### 9.2. TLS and encryption

TLS protects data in transit yet incurs CPU and minor protocol overhead. With reused connections, handshakes do not happen per query. When opening too many short-lived connections, handshake and authentication costs can become substantial.

Never disable TLS solely to lower latency when data requires protection. Measure CPU, handshake rate, connection churn, and latency before tuning connection reuse or TLS configuration.

### 9.3. Compression

Compression can shrink transferred bytes, especially for JSON, text, or repetitive payloads. However, compression consumes CPU and can increase latency when payloads are small or CPU is already saturated.

Inspect:

- Actual compression ratio.
- CPU on DBMS, proxy, and client.
- Bytes before/after compression.
- Batch size.
- End-to-end latency.
- Compression support in the protocol/driver/proxy in use.

Not every database protocol supports compression identically. Some engines offer protocol-level compression; some workloads compress at the application or gateway layer.

### 9.4. Connection reuse and keepalive

Connection pools avoid TCP/TLS/authentication per request. Yet holding too many idle connections adds overhead and can hit server or proxy limits.

TCP keepalive helps detect certain dead connections after idle intervals, though it does not replace pool validation, query timeouts, or transaction timeouts. Configure idle timeout, max lifetime, and keepalive according to network, firewall, load balancer, and DBMS policies.

### 9.5. Proximity to the DBMS reduces network latency

If the application and DBMS sit in different network regions, every round trip takes longer. Placing services near the DBMS or adding a data-processing tier close to the source can cut latency and transfer costs.

However, topology changes must weigh availability, security, replication, data locality, and operational cost. Moving applications is not always feasible; batching and cutting round trips can be a lower-impact first step.

## 10. Connection pools and timeouts for long streams

### 10.1. Separate pools by workload type

A shared pool can have all slots consumed by long exports or reports. You can maintain separate pools or quotas for:

- Short OLTP requests.
- Reporting.
- Exports/streams.
- Background jobs and batches.
- Administrative tasks.

Splitting pools does not create extra DBMS resources. Total maximum connections across all pools must still fit within the server budget and workload limits.

### 10.2. Limit concurrent streams

If each stream holds a connection for 90 seconds, 20 streams can tie up 20 slots for a minute and a half. A 30-connection pool would have only 10 slots left for other requests.

Apply a semaphore or quota for exports:

~~~text
If running exports < limit:
    accept job and open cursor
Else:
    enqueue job or return waiting status
When export finishes:
    close cursor, transaction, and connection
    release slot
~~~

Base the limit on connection hold time, memory workspaces, I/O, and interactive workload SLOs.

### 10.3. Distinguish timeout types

Timeouts serve different purposes:

- Connection timeout: maximum time to establish a connection.
- Pool acquire timeout: time waiting to borrow a connection from the pool.
- Query/statement timeout: allowed runtime for a statement.
- Socket/network timeout: time waiting for data on the socket.
- Transaction timeout: max time to hold a transaction where supported by framework/DBMS.
- Idle-in-transaction timeout: limit on open yet inactive transactions in certain DBMSs.
- HTTP/request timeout: request duration at the application layer.

Set timeouts coherently and sensibly. An HTTP timeout shorter than the query timeout can make the client abandon the request while the DBMS keeps running if cancellation is not propagated. Too short a query timeout aborts valid tasks. Verify the driver's cancellation mechanism.

### 10.4. Cancelling queries and returning connections to the pool

Upon timeout or client disconnect:

1. Send cancellation if supported by the driver.
2. Wait for the DBMS to finish or confirm state.
3. Close the `ResultSet` and statement.
4. Roll back the transaction if needed.
5. Reset session state if required by the pool.
6. Return the connection to the pool only when it is in a reusable state.

If you cannot confirm the connection is clean, evict it from the pool rather than reusing it in an indeterminate state.

## 11. Measuring execute, fetch, and application processing time

### 11.1. Do not lump everything into query time

Separate these milestones:

- Connection pool wait time.
- Time to send query and wait for first row.
- DBMS execute time if separately measurable.
- Time to fetch the full `ResultSet`.
- Decode and object-mapping time.
- Per-row processing time.
- Serialization time.
- Response transmission time.
- Total connection hold time.

A query can have a 100 ms execute time yet an 8-second fetch time. In that case, index tuning helps far less than trimming payload, raising fetch size appropriately, or speeding up client processing.

### 11.2. Time to first row

Time to first row measures the duration from sending the query until the application receives the first row. This matters for UIs and streams because users can begin seeing data early.

Time to first row can be high when:

- The DBMS must sort or hash the entire set before emitting.
- The query plan contains a blocking operator.
- Network or connection setup is slow.
- The driver buffers many rows before returning control.
- The DBMS must scan large amounts of data before producing the first matching row.

Lowering fetch size cannot fix a large blocking sort in the execution plan. Analyze both the plan and the driver.

### 11.3. Time to last row

Time to last row reflects total time to finish fetching everything. For exports, this is often the primary metric. Record it alongside total row count and total bytes for fair comparisons.

If a query version returns fewer columns, duration can drop due to fewer transferred bytes even when DBMS execute time is unchanged. Record payload size to explain the result.

### 11.4. Application instrumentation

A general measurement pattern:

~~~java
long acquireStart = System.nanoTime();
long acquiredAt = 0;
long queryStart = 0;
long firstRowAt = 0;
long finishedAt = 0;
long rowCount = 0;

try (Connection connection = dataSource.getConnection()) {
    acquiredAt = System.nanoTime();

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setFetchSize(fetchSize);
        queryStart = System.nanoTime();

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                if (firstRowAt == 0) {
                    firstRowAt = System.nanoTime();
                }
                processRow(rs);
                rowCount++;
            }
            finishedAt = System.nanoTime();
        }
    }
}

long releasedAt = System.nanoTime();
recordMetrics(
    acquiredAt - acquireStart,
    firstRowAt == 0 ? 0 : firstRowAt - queryStart,
    finishedAt - queryStart,
    releasedAt - acquiredAt,
    rowCount
);
~~~

This is illustrative pseudocode. In production code, set `finishedAt` right after the fetch loop exits, record metrics in an appropriate `finally` branch, and handle zero-row results, errors, cancellation, and transactions per your framework. `releasedAt` is captured after the `Connection` closes and returns to the pool. If query execution takes a long time before returning the first row, `firstRowAt` will reflect that.

### 11.5. Measuring bytes and throughput

Record:

- Rows returned.
- Protocol bytes received.
- Compressed bytes if applicable.
- JSON/CSV payload size.
- Fetch duration.
- Throughput in bytes/sec and rows/sec.
- RTT and fetch round-trip count.
- Decode/serialization CPU.
- Peak heap and allocation rate.

If the driver does not expose byte counts, use network metrics, proxy telemetry, or application-layer payload sizing. Distinguish database protocol bytes from HTTP response bytes because encoding and serialization change sizes.

## 12. Example: export API exhausting the connection pool

### 12.1. Symptoms

An order export API uses cursor streaming to avoid loading all data into the heap. When multiple users export concurrently:

- Client heap stays much steadier than before.
- The connection pool frequently runs out of slots.
- OLTP requests wait to acquire connections.
- Export connection hold times reach up to 3 minutes.
- Some read transactions remain alive long.
- API p95 climbs even though DBMS CPU is not saturated.

Streaming solved one client memory issue yet exposed a connection concurrency limit.

### 12.2. Hypotheses

- Exports have no concurrency limit.
- Clients download files slowly, keeping cursors open long.
- The application streams rows directly into the HTTP response while holding the DB connection.
- Transactions stay open throughout file serialization and transfer.
- Fetch size is too small, inflating round trips.
- The query pulls unnecessary LOB columns.
- Clients disconnect without cancelling the query.

### 12.3. Experimental changes

1. Move exports to an asynchronous job.
2. Have workers read data in batches and write files to object storage.
3. Cap concurrent export workers.
4. Close cursors/transactions immediately once file generation finishes.
5. Let users download the generated file without holding a DB connection during browser transfer.
6. Select only needed columns and exclude LOBs unless mandatory.
7. Tune fetch size based on payload and RTT.
8. Add cancellation, timeouts, and checkpoints to the job.

### 12.4. Illustrative results

| Metric | Before | After experiment |
|---|---:|---:|
| Concurrent exports | 20 | 4 workers |
| Average DB connection hold time | 180 s | 24 s |
| OLTP pool acquire p95 | 1,200 ms | 35 ms |
| Worker peak heap | 3.8 GB | 620 MB |
| Export completion | 180 s | 205 s |
| OLTP p95 | 420 ms | 95 ms |

These figures are illustrative only. Exports finished slightly slower due to worker caps and staged file handling, yet the connection pool and OLTP stabilized. This can be an appropriate trade-off when exports do not require immediate synchronous responses.

## 13. Common mistakes

**Measuring only execute time on the DBMS.**  
Fetching, decoding, serialization, and network transfer can dominate end-to-end duration.

**Using `SELECT *` for list APIs.**  
Unneeded large columns inflate I/O, payload, RAM, and connection hold time.

**Buffering huge results in the client.**  
Peak heap can explode with row count and object overhead.

**Assuming streaming is always faster.**  
Streaming cuts client RAM yet can increase round trips and hold connections/cursors longer.

**Setting fetch size too small.**  
Many sequential fetches let network latency dominate.

**Setting fetch size too large.**  
Oversized batches increase heap, processing time, and wasted work if the client cancels.

**Leaving transactions open during external calls.**  
Long transactions can pin snapshots, locks, or old versions depending on engine and isolation.

**Enlarging the connection pool to fix waiting requests.**  
A larger pool permits more concurrent queries and can overload the DBMS.

**Using cursor streaming for a small UI page.**  
Bounded pagination is usually better when the user only needs a slice of results.

**Using deep `OFFSET` for large exports.**  
The DBMS may skip vast numbers of rows; keyset or batched cursors often fit better depending on workload.

**Not cancelling queries on client disconnect.**  
The DBMS keeps working and the connection stays held even when nobody is reading the output.

**Confusing protocol bytes with HTTP bytes.**  
Compression, JSON serialization, and encoding produce different sizes at each layer.

## 14. Workflow for optimizing result size and connectivity

You can follow this sequence:

1. **Identify data needs:** how many rows and columns does the screen or job actually need?
2. **Estimate payload:** row count, average/p95 row width, LOBs, and encoding.
3. **Read the execution plan:** output row count, blocking operators, sorts, aggregates, and I/O.
4. **Reduce data:** filter, project, aggregate, join at the right grain, and eliminate N+1.
5. **Choose read mode:** buffered for small sets; pagination for UIs; cursor/streaming for large sequential processing.
6. **Tune fetch size:** balance batch memory, RTT, throughput, and client processing.
7. **Design backpressure:** bounded buffers, cancellation, and concurrent stream caps.
8. **Bound connections:** pools, per-workload quotas, and admission control.
9. **Manage transactions:** close cursors, commit/roll back, and avoid holding transactions during non-DB work.
10. **Set timeouts:** pool acquire, statement, socket, transaction, and request.
11. **Measure end-to-end:** execute, first row, fetch, last row, byte counts, heap, and connection hold time.
12. **Mixed benchmarking:** run OLTP alongside exports/reports while stepping up concurrency.
13. **Test failure paths:** client disconnects, timeouts, mid-batch errors, and retries.
14. **Verify results:** complete data, no duplicates/gaps, intact access controls, and SLOs met.

### 14.1. Strategy selection table

| Scenario | Usually appropriate strategy | What to control |
|---|---|---|
| List page of 20–100 rows | Pagination | Stable sort, indexes, cursors |
| Small result set iterated multiple times | Buffered result | Cap row count and payload |
| Sequential processing of millions of rows | Batched cursor/fetch | Connection hold, transactions, backpressure |
| Very large user exports | Async job + file | Worker concurrency, storage, expiry |
| Large LOB payloads | Separate fetch by ID or LOB streaming | Batch size, cancellation, access control |
| Many related queries | JOIN/aggregate or batching | Fan-out, cardinality, semantics |
| High-RTT networks | Appropriate batching/prefetching | RAM and throughput |
| Slow-processing clients | Bounded queues and admission control | Prevent unbounded resource holding |

### 14.2. Acceptance criteria

A change is acceptable when:

- Returned bytes align with API requirements.
- Client peak heap stays within budget.
- Fetch throughput meets targets.
- Time to first row and time to last row meet SLOs.
- Connection hold time and pool waits cause no bottlenecks.
- Transactions/cursors close on both success and error paths.
- No abnormal DBMS spill or I/O spike occurs.
- Client disconnects and timeouts release resources properly.
- Results have no missing/duplicate rows and access permissions remain intact.
- OLTP workloads still meet p95/p99 while exports or reports run.

## 15. Conclusion

Result size is a major part of database and application performance. Row count, row width, LOBs, round trips, and client consumption speed determine transfer and processing cost. Proper projection, filtering, and aggregation cut payload before data ever leaves the DBMS.

Buffered results are simple yet can consume RAM proportional to the full dataset. Batched fetching and cursor streaming cap client memory, yet can increase round trips and hold connections, cursors, or transactions longer. Pagination fits UIs needing a slice of data; streaming fits large sequential processing; very large exports should generally run as async jobs so DB connection lifetimes are decoupled from browser download speeds.

Optimization requires measuring execute, first row, fetch, last row, byte counts, heap, connection hold time, and pool waits separately. Control fetch size, backpressure, cancellation, concurrency, and timeouts according to your actual driver and DBMS. A sound solution shrinks transferred data, keeps memory and connections within budget, and preserves completeness and correctness.

## Self-check questions

1. Why does DBMS execute time not reflect the entire time a user waits?
2. Which factors determine result size besides row count?
3. Why can `SELECT *` increase DBMS I/O, network transfer, and client heap all at once?
4. How do buffered results differ from batched fetching and cursor streaming?
5. Why can streaming reduce client RAM while starving the connection pool of slots?
6. What costs do overly small and overly large fetch sizes create?
7. Why can a query with `ORDER BY` or hash aggregation still be slow before returning the first row?
8. How does backpressure arise when producer and consumer speeds diverge?
9. How can long read transactions affect vacuum, undo, or the version store on different DBMSs?
10. Why should you not enlarge the connection pool just to handle waiting requests?
11. When is keyset pagination better than `OFFSET`, and when is cursor streaming better than pagination?
12. Why should very large exports often run asynchronously and write to a file before the user downloads?
13. Which metrics must be measured to distinguish slow DBMS execution from slow fetch/network/client processing?
14. Design a benchmark for 10 concurrent streams with different fetch sizes, capturing heap, round trips, and connection hold time.

When reviewing a query returning large data, ask: how many rows and columns does the application actually need, how many bytes is the payload, how fast can the client consume it, how long is the connection held, and what happens if the client stops midway? Those questions help optimize the entire data path from DBMS to user.
