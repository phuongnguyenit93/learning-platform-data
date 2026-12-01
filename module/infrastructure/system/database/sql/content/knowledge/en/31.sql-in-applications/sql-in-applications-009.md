# Large Result Sets, Fetch Sizes, and Resource Limits

An SQL query can be logically sound yet still slow down an application, exhaust memory, or degrade the entire system if it returns too many rows, each row is too wide, or data arrives faster than the application can process it. When an endpoint runs `SELECT *` and materializes the entire result into a list of objects, the cost goes far beyond the query itself. Data must be read by the database, sorted or joined, sent across the network, decoded by the driver, held in application memory, serialized into JSON, and passed through additional layers.

**Managing large result sets** means designing the entire data pipeline: picking the right columns and rows, capping counts, paginating or reading sequentially, setting appropriate fetch/batch sizes, throttling consumption, canceling unneeded work, and enforcing time/resource limits. The goal is not merely a "fast query," but **a query with bounded, predictable cost that does not exhaust database, connection pool, network, or application resources**.

> **Principle:** before fetching data, clarify how many rows, how many columns, over what range, and how the caller will process them. Use `LIMIT`, pagination, cursors/streams, or batching as appropriate; enforce timeouts and concurrency caps; measure on representative data. Never rely on "the server has plenty of RAM" to justify unbounded result sets.

This lesson belongs to **Database SQL → SQL in Applications**. Practical examples use PostgreSQL alongside Java/JDBC, Python, and Node.js, while also comparing MySQL, SQL Server, Oracle, and SQLite. Key topics include cardinality, row width, projection, OFFSET/keyset pagination, cursor streaming, fetch size, backpressure, exports, query timeouts, connection pools, cancellation, execution plans, indexes, transaction snapshots, and 30 exercises.

## 1. Why Are Large Result Sets a Resource Problem?

Consider an endpoint:

```sql
SELECT *
FROM orders
WHERE tenant_id = $1;
```

If a tenant has a few hundred orders, the query may run fine. If a tenant has tens of millions of orders, an unbounded SQL query can produce an enormous volume of data. Even if the database locates rows via an index, the application still has to receive and process every result.

A large read request consumes multiple kinds of resources:

| Resource | Potential cost |
| --- | --- |
| Database CPU | JOINs, sorts, aggregates, expressions, type conversions |
| Database RAM | Hash tables, sort memory, cursors/portals, buffer cache |
| Disk I/O | Table/index reads, temporary files, sort/hash spills |
| Network | Bytes transferred from database to application |
| Application RAM | Driver buffers, object graphs, lists, DTOs, JSON serialization |
| Application CPU | Decoding, ORM mapping, validation, compression, formatting |
| Connection pool | Connections held while reading long streams |
| Transactions | Long snapshots, retained old row versions, blocked vacuum/purge |
| Other users | Locks, queues, connection starvation, CPU/I/O contention |
| Logs/monitoring | Huge payloads, slow logs, over-logged sensitive data |

### 1.1. Row Count Is Not the Only Factor

Two queries may both return 100,000 rows with vastly different costs:

```sql
SELECT order_id
FROM orders
WHERE tenant_id = $1;
```

versus:

```sql
SELECT *
FROM orders
WHERE tenant_id = $1;
```

The second query may read and transfer many extra columns, large JSON, binaries, long notes, or unused fields. Therefore, examine all of:

- **Cardinality:** how many rows.
- **Row width:** how many bytes per row.
- **Selectivity:** what fraction of rows passes the filter.
- **Result bytes:** total payload size returned.
- **Consumption rate:** how fast the application reads and processes rows.
- **Lifetime:** how long connections, cursors, and transactions remain open.

### 1.2. Rough Size Estimation

Suppose a result has 500,000 rows averaging 1.5 KB of decoded data each:

\[
500\,000 \times 1.5\text{ KB} \approx 750\text{ MB}
\]

Real memory consumption can be much higher because every object in Java/Python/JavaScript carries object headers, string encoding overhead, pointers, collection capacities, DTOs, JSON buffers, and temporary copies. An application can consume several times the received payload size in RAM.

Do not treat this back-of-the-envelope calculation as an exact measurement. It illustrates why a query with "only a few hundred thousand rows" can spike heap usage quickly.

### 1.3. A Fast Database Query Does Not Mean a Fast Endpoint

User-perceived latency can include:

```text
Request
  -> authorize and validate
  -> acquire connection
  -> parse/plan/execute SQL
  -> database reads data
  -> transfer results over network
  -> driver decodes
  -> application maps objects
  -> serialize JSON/CSV
  -> send response
```

If the database finishes in 100 ms while the application spends 15 seconds mapping 2 million objects, adding an index will not solve the whole problem. Measure every stage, not just SQL duration.

## 2. Define the Data Contract Before Querying

Before writing a query, answer:

1. Does the caller need **one row**, one page, an aggregated summary, or the full dataset?
2. Is there a maximum business limit?
3. Which columns are actually needed?
4. What time range or tenant scope is permitted?
5. Must result ordering be deterministic?
6. Can rows be processed sequentially one by one, or must the whole set be held for computation?
7. Can the user cancel the request mid-flight?
8. Is a consistent snapshot required across multiple pages?
9. Does the task run synchronously inside an HTTP request or in a background job?
10. What are the maximum time, RAM, network, and connection budgets?

### 2.1. Different Request Patterns Need Different Access Strategies

| Need | Usually suitable access approach |
| --- | --- |
| Single record detail | `SELECT` by key, at most one row |
| UI list | Pagination with capped page size |
| Autocomplete | Prefix/search with small limit, short timeout |
| Dashboard | Aggregate in database, return compact metrics |
| Export hundreds of thousands of rows | Streaming/cursor or batched background job |
| Data synchronization | Keyset/checkpoint, batches, idempotency |
| Computation over full dataset | Push aggregates/joins into SQL or process by partition/batch |
| Multi-page report needing snapshot | Designed transaction/snapshot or materialized report |
| Queue worker | Claim a batch, process, and acknowledge by state |
| Large file download | Background job, object storage, expiring download link |

A normal list endpoint should never silently turn into an unbounded export tool just because its query can return every row.

## 3. Creating PostgreSQL Practice Data

The examples below use `TEMP` tables in a single PostgreSQL session. Run table creation and queries in the **same session**. If running via JDBC, Python, or Node on another connection, recreate the sample data on that connection or use a dedicated lab schema.

```sql
CREATE TEMP TABLE demo_large_customers (
    tenant_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL,
    display_name TEXT NOT NULL,
    email TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, customer_id)
);

CREATE TEMP TABLE demo_large_orders (
    tenant_id INTEGER NOT NULL,
    order_id BIGINT NOT NULL,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PAID', 'PENDING', 'CANCELED')
    ),
    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    note TEXT,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_id)
        REFERENCES demo_large_customers (tenant_id, customer_id)
);

INSERT INTO demo_large_customers VALUES
    (10, 1, 'An', 'an@example.com', '2026-10-01 08:00:00+07'),
    (10, 2, 'Bình', 'binh@example.com', '2026-10-02 08:00:00+07'),
    (10, 3, 'Chi', 'chi@example.com', '2026-10-03 08:00:00+07'),
    (20, 1, 'An tenant 20', 'an20@example.com', '2026-10-01 08:00:00+07');

INSERT INTO demo_large_orders (
    tenant_id, order_id, customer_id, status, amount,
    note, payload, created_at
)
SELECT
    10,
    n,
    ((n - 1) % 3) + 1,
    CASE
        WHEN n % 10 = 0 THEN 'CANCELED'
        WHEN n % 3 = 0 THEN 'PENDING'
        ELSE 'PAID'
    END,
    (n % 10000)::NUMERIC / 10,
    CASE
        WHEN n % 5 = 0 THEN repeat('Long note ', 30)
        ELSE 'Short note'
    END,
    jsonb_build_object(
        'source', CASE WHEN n % 2 = 0 THEN 'web' ELSE 'mobile' END,
        'sequence', n,
        'tags', jsonb_build_array('demo', 'order')
    ),
    TIMESTAMPTZ '2026-10-01 00:00:00+07'
        + n * INTERVAL '1 second'
FROM generate_series(1, 10000) AS n;

INSERT INTO demo_large_orders (
    tenant_id, order_id, customer_id, status, amount,
    note, payload, created_at
)
VALUES
    (20, 1, 1, 'PAID', 999.00, 'Other tenant',
     '{"source":"partner"}', '2026-10-15 10:00:00+07');
```

Check lab sizes:

```sql
SELECT
    tenant_id,
    COUNT(*) AS order_count,
    MIN(order_id) AS min_order_id,
    MAX(order_id) AS max_order_id
FROM demo_large_orders
GROUP BY tenant_id
ORDER BY tenant_id;
```

Tenant 10 has 10,000 orders; Tenant 20 has 1 order. This data skew is helpful when discussing plans, pagination, and scope limits.

## 4. Select Only the Columns You Need

`SELECT *` is convenient while experimenting, yet a poor choice for endpoints or exports with explicit contracts.

Example when only an order list is needed:

```sql
SELECT
    order_id,
    status,
    amount,
    created_at
FROM demo_large_orders
WHERE tenant_id = $1
ORDER BY created_at DESC, order_id DESC
LIMIT $2;
```

There is no reason to fetch long `note` text and JSONB `payload` if the response never uses them.

### 4.1. Projection Reduces Row Width

Projection means selecting only required columns in `SELECT`. It can reduce:

- Bytes read and transferred.
- Driver decoding work.
- Objects and strings allocated in the application.
- Response payload size and serialization cost.
- Risk of exposing unnecessary data.

Some DBMSs can leverage covering/index-only scans when an index contains all needed columns and conditions allow. However, avoid stuffing every column into an index just to skip table lookups: wide indexes increase storage, write amplification, and cache pressure.

### 4.2. Avoid Fetching Large Blobs/JSON in Lists

If a list UI displays only name, status, and date, let a detail endpoint load large payloads by key once a user opens a record.

Two-step pattern:

```sql
-- Lightweight list
SELECT order_id, status, amount, created_at
FROM demo_large_orders
WHERE tenant_id = $1
ORDER BY created_at DESC, order_id DESC
LIMIT $2;

-- Detail only when requested
SELECT order_id, note, payload
FROM demo_large_orders
WHERE tenant_id = $1
  AND order_id = $2;
```

Ensure the detail query also enforces tenant/authorization checks. Never load huge payloads for every list row just because a small fraction of users open details.

### 4.3. Do Not Serialize Entire Tables Into JSON in SQL Unnecessarily

`json_agg`/`jsonb_agg` is helpful for small JSON structures, yet aggregating hundreds of thousands of rows into a single JSON array creates an enormous value in both database and application. Returning **one SQL row** does not mean the payload is small.

For large exports, stream row by row or write batched files instead of building one giant JSON document.

## 5. LIMIT Is the First Guardrail, Not the Whole Solution

A list query should enforce a limit:

```sql
SELECT order_id, status, amount, created_at
FROM demo_large_orders
WHERE tenant_id = 10
ORDER BY order_id
LIMIT 50;
```

`LIMIT 50` caps rows returned to the client. However, it does not guarantee the database only reads 50 rows: if sorting many rows or filtering poorly, the engine may still process a huge set before identifying the top 50.

### 5.1. LIMIT Does Not Replace Predicates

Out-of-scope mistake:

```sql
SELECT *
FROM demo_large_orders
ORDER BY order_id
LIMIT 50;
```

If the endpoint belongs to tenant 10, the query must include the authenticated tenant predicate. `LIMIT` does not ensure those 50 rows belong to the right tenant.

### 5.2. Enforcing Limits in the Application

Never allow clients to request arbitrary unbounded page sizes. Example contract:

```text
default page size = 25
minimum page size = 1
maximum page size = 100
maximum export rows per synchronous request = 5,000
```

These numbers are illustrative. Choose caps based on row width, latency, server capacity, UX, and actual SLAs.

Validate before binding:

```java
int limit = requestedLimit == null ? 25 : requestedLimit;
if (limit < 1 || limit > 100) {
    throw new IllegalArgumentException("Page size must be 1..100");
}
```

A `LIMIT 100000000` is completely safe from SQL injection when bound, yet can still exhaust RAM, network, or CPU time.

### 5.3. LIMIT Needs a Deterministic ORDER BY

```sql
SELECT order_id, created_at
FROM demo_large_orders
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

With only `ORDER BY created_at DESC`, rows sharing the same timestamp can be returned in arbitrary order. Add a unique key tie-breaker so pages have deterministic ordering on a given snapshot.

Never rely on physical table order, insertion order, or incidental index order.

## 6. Pagination: OFFSET/LIMIT

OFFSET pagination is convenient for UIs with numbered pages:

```sql
SELECT order_id, status, amount, created_at
FROM demo_large_orders
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 25 OFFSET 0;
```

Next page:

```sql
SELECT order_id, status, amount, created_at
FROM demo_large_orders
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 25 OFFSET 25;
```

Page three uses `OFFSET 50`, and so on.

### 6.1. Large OFFSET Can Be Expensive

Suppose page 20,000 is requested at 25 rows/page. The database may have to locate and step past roughly 500,000 rows before discarding them and returning the next 25, depending on plan and indexes.

`OFFSET` is not a free jump inside a table. It generally represents rows that must be skipped in the sorted stream.

### 6.2. Data Changes Between Pages

Suppose page 1 returns IDs:

```text
100, 99, 98, 97, 96
```

Before fetching page 2 with `OFFSET 5`, a new row is inserted at the top of the ordering:

```text
101, 100, 99, 98, 97, 96, ...
```

`OFFSET 5` now starts at `96`; the user sees `96` duplicated. Conversely, if a row before the offset is deleted, a row gets skipped.

Even with a deterministic `ORDER BY`, **pages queried across different snapshots** can shift under concurrent inserts, deletes, or updates.

### 6.3. When Is OFFSET Appropriate?

`OFFSET` is generally reasonable when:
- The dataset is small or moderate.
- Users need to jump to specific page numbers.
- Page depth is shallow.
- Data changes infrequently or the contract permits page drift.
- Indexes and query plans meet SLAs.

For large lists, deep pagination, or exports, consider keyset/cursor pagination.

## 7. Keyset Pagination (Seek Pagination)

Keyset pagination uses the **last row's sort values from the previous page** as a cursor to seek the next page, instead of counting and discarding thousands of prior rows.

Example ordered newest-first:

```sql
SELECT order_id, created_at, status, amount
FROM demo_large_orders
WHERE tenant_id = $1
  AND (created_at, order_id) < ($2, $3)
ORDER BY created_at DESC, order_id DESC
LIMIT $4;
```

Parameters:
- `$1`: authenticated tenant.
- `$2`: `created_at` of the last row on the previous page.
- `$3`: `order_id` of the last row on the previous page.
- `$4`: capped page size.

For the first request without a cursor, use a separate query shape:

```sql
SELECT order_id, created_at, status, amount
FROM demo_large_orders
WHERE tenant_id = $1
ORDER BY created_at DESC, order_id DESC
LIMIT $2;
```

### 7.1. Why Include Both Columns in the Cursor?

If you write only:

```sql
WHERE created_at < $last_created_at
```

rows sharing `last_created_at` with different `order_id`s can be skipped. The sort order `(created_at DESC, order_id DESC)` is defined by both values; the cursor must carry both.

### 7.2. Equivalent Form Without Row-Value Comparison

In PostgreSQL, when both columns are non-NULL and both sort `DESC`:

```sql
WHERE created_at < $last_created_at
   OR (
       created_at = $last_created_at
       AND order_id < $last_order_id
   )
```

The comparison predicate must match each sort direction. If one column is `ASC` and another is `DESC`, write the exact lexicographic predicate; never copy `<` blindly.

### 7.3. Cursors Should Be Safely Encapsulated

An API can return an opaque cursor containing:
- Last sort values.
- Tie-breakers.
- Cursor schema version.
- Optionally query filters or a query fingerprint.
- Signature/HMAC if clients must not tamper with contents.

Example internal payload:

```json
{
  "v": 1,
  "createdAt": "2026-10-01T02:46:40Z",
  "orderId": 10000
}
```

Never trust client-modified cursors. Validate format, types, length, and bind the cursor to the proper filter/tenant. If the cursor carries sensitive fields, never return it unprotected.

### 7.4. Keyset Does Not Solve Every Mutation

Keyset eliminates deep-offset scanning and avoids duplicates/skips from new rows inserted ahead of the cursor. However, if a row's sort column is **updated across the cursor boundary**, that row can still appear twice or be skipped. Use immutable sort keys where possible, or define snapshot/version semantics.

### 7.5. When Does Keyset Fit?

- Chronological feeds and large lists.
- Resumable exports from checkpoints.
- Batched synchronization jobs.
- No requirement to jump directly to arbitrary deep page numbers.
- Stable sort key, unique tie-breaker, and supporting index exist.

## 8. Consistent Snapshots Across Multiple Pages

Another requirement is reading **a consistent point-in-time dataset**. If a user browses pages over several minutes, rows may be inserted, updated, or deleted in the meantime.

Several contracts exist:

| Contract | Meaning | Trade-off |
| --- | --- | --- |
| Fresh snapshot per page | Continuously sees live updates | Pages can shift/skip/duplicate |
| Snapshot in one long transaction | Pages read one snapshot under suitable isolation | Holds connections and snapshots long |
| Snapshot/materialized report | Builds a fixed report dataset | Needs storage, lifecycle, and refresh |
| Watermark/checkpoint | Reads only up to a fixed boundary | Needs sort keys and late-arriving rules |
| Versioned dataset | Each read targets a data version | More complex, explicit semantics |

### 8.1. Long Transactions Have Operational Cost

In PostgreSQL, holding a snapshot open in a long transaction prevents `VACUUM` from reclaiming dead row versions still visible to that snapshot. Other engines have their own versioning/undo mechanisms, yet long transactions still tie up resources and connections.

Never hold an HTTP transaction open for tens of minutes while a user clicks through pages unless explicitly designed and justified.

### 8.2. Watermarks

A job can establish a boundary:

```sql
SELECT MAX(order_id)
FROM demo_large_orders
WHERE tenant_id = 10;
```

and then process only rows with `order_id <= watermark`. This works when IDs increase monotonically and data rules guarantee late-arriving rows never receive IDs below the watermark. If IDs can be backfilled, sort keys mutate, or older rows are edited, a simple watermark is insufficient.

### 8.3. Exports Needing an Explicit Snapshot

When an export must reflect an exact point in time, you can:
- Populate a staging/materialized snapshot table for the export job.
- Use appropriate transaction isolation in a time-bounded worker.
- Fix a watermark and document semantics for late-arriving data.
- Persist a report version and stream from that version.

Choose based on business needs and operability; never assume pagination alone provides a global snapshot.

## 9. Cursors and Streaming: Reading Sequentially Instead of Buffering Everything

Pagination splits results across requests/pages. Streaming reads results continuously in small pieces, often suited for exports or sequential processing.

### 9.1. Conceptual Streaming

```text
Open query/cursor
  -> database sends a batch of rows
  -> application processes that batch
  -> driver fetches the next batch
  -> repeat until exhausted or canceled
Close ResultSet/cursor/connection per lifecycle
```

Streaming can cut peak client memory because the application does not hold the entire result set. Yet it is not free:
- Connections may stay held throughout the stream.
- Transactions/snapshots may stay open long.
- Slow networks keep cursors alive longer.
- Stopping consumption without closing leaks resources.
- Misconfigured drivers may still buffer more than expected.

### 9.2. Streaming Does Not Mean the Database Needs No RAM

The database may still need sort/hash/temporary memory to produce rows. If `ORDER BY` lacks a supporting index, the server may still have to read and sort a huge dataset before emitting the first row.

Streaming primarily controls **transport and client-side memory**, not making the execution plan itself cheaper.

### 9.3. Cursors vs. Pagination

| Aspect | Pagination | Cursor/stream |
| --- | --- | --- |
| Unit | One page per request | Continuous read stream |
| Connection | Can return to pool between pages | Typically holds connection while cursor active |
| Resume | Cursor token/keyset can be saved | May require reopening from checkpoint |
| UI | Suits page controls | Suits exports/workers |
| Cancellation | Stop current request/page | Must cancel and close cursor |
| Snapshot | Each page may use a different snapshot | Can hold a transaction snapshot long |
| Backpressure | Per request/page | Driven by consumer speed and fetching |

Do not choose cursors merely because "streaming saves RAM"; evaluate connection lifetime, transactions, driver behavior, and consumer speed.

## 10. JDBC: ResultSet, Fetch Size, and Cursors

In JDBC, `Statement.setFetchSize()` is a **driver hint** for how many rows to fetch per round trip. Actual behavior depends on the driver/database. It is not `LIMIT` and does not guarantee every driver streams properly.

PostgreSQL JDBC cursor-based fetching typically requires:
- Autocommit disabled.
- Forward-only `ResultSet`.
- Positive fetch size.
- Active transaction open while reading.
- Closing `ResultSet`/`Statement` and committing/rolling back cleanly.

```java
String sql = """
    SELECT order_id, status, amount, created_at
    FROM demo_large_orders
    WHERE tenant_id = ?
    ORDER BY order_id
    """;

try (Connection conn = dataSource.getConnection()) {
    conn.setAutoCommit(false);

    try (PreparedStatement ps = conn.prepareStatement(
            sql,
            ResultSet.TYPE_FORWARD_ONLY,
            ResultSet.CONCUR_READ_ONLY
    )) {
        ps.setInt(1, 10);
        ps.setFetchSize(500);

        try (ResultSet rs = ps.executeQuery()) {
            while (rs.next()) {
                long orderId = rs.getLong("order_id");
                String status = rs.getString("status");
                BigDecimal amount = rs.getBigDecimal("amount");

                processOneOrder(orderId, status, amount);
            }
        }

        conn.commit();
    } catch (Exception ex) {
        conn.rollback();
        throw ex;
    }
}
```

`processOneOrder` is hypothetical application logic. If it calls slow services or runs long work, the connection and transaction stay pinned. Real code needs timeouts, cancellation, error handling, and pool/framework lifecycle integration.

### 10.1. Fetch Size Is a Batch Transfer Hint

`setFetchSize(500)` does not mean the database returns at most 500 rows. It hints batch fetch size while the `ResultSet` can still iterate through millions of rows.

- Fetch size too small: excessive round trips.
- Fetch size too large: large buffers and memory spikes.
- Moderate fetch size: balances network latency, memory, and consumer speed.

Benchmark on realistic row widths rather than treating 500 as a universal constant.

### 10.2. PostgreSQL JDBC and Autocommit

With PostgreSQL JDBC, cursor-based fetching normally requires auto-commit to be off. With default auto-commit on, setting fetch size may not activate a server cursor and the driver can buffer the entire result set. Check driver docs/version and verify with memory/network measurements.

### 10.3. Close ResultSet Before Returning Connection to Pool

Never return a connection to the pool with an open `ResultSet`/`Statement`. Never pass a `ResultSet` across threads or after the connection closes. Use try-with-resources or a stream wrapper with explicit lifecycle ownership.

### 10.4. Never Map the Whole Result Into a List

Memory-heavy pattern:

```java
List<OrderDto> all = new ArrayList<>();
while (rs.next()) {
    all.add(map(rs));
}
return all;
```

For large results, `all` retains every DTO until the request finishes. Process sequentially, use bounded streams, or write batches in a background job.

## 11. Python: fetchone, fetchmany, fetchall, and Server-Side Cursors

DB-API typically provides:
- `fetchone()`: fetch one row.
- `fetchmany(size)`: fetch a batch.
- `fetchall()`: fetch all remaining rows.

`fetchmany()` lets application code process in batches, yet **not every driver guarantees the server sends only one batch at a time**. Some default cursors buffer the whole result set on the client. Distinguish client-side cursors from driver server-side cursors.

### 11.1. fetchall Can Spike Peak Memory

```python
cur.execute(
    "SELECT order_id, amount FROM orders WHERE tenant_id = %s",
    (tenant_id,),
)
rows = cur.fetchall()
```

With millions of rows, `rows` holds the entire result set. Building DTO lists and JSON strings afterward creates multiple copies in RAM.

### 11.2. fetchmany for Batched Processing

```python
cur.execute(
    """
    SELECT order_id, amount
    FROM orders
    WHERE tenant_id = %s
    ORDER BY order_id
    """,
    (tenant_id,),
)

while True:
    batch = cur.fetchmany(500)
    if not batch:
        break

    process_batch(batch)
```

This illustrates DB-API batching. Whether true streaming occurs still depends on the cursor/driver. `process_batch` must not accumulate all batches into another list if bounded memory is the goal.

### 11.3. Psycopg Named Cursors

In psycopg, server-side cursors (named cursors) fetch data incrementally:

```python
import psycopg

with psycopg.connect("dbname=training user=training_user") as conn:
    with conn.cursor(name="large_order_export") as cur:
        cur.itersize = 500
        cur.execute(
            """
            SELECT order_id, status, amount
            FROM demo_large_orders
            WHERE tenant_id = %s
            ORDER BY order_id
            """,
            (10,),
        )

        for row in cur:
            process_one(row)
```

This shows psycopg API usage; exact cursor, transaction, and `itersize` details differ between psycopg 2/3 and other drivers. Check docs for your version. Named cursors are tied to transactions/connections; do not close the transaction while iterating.

### 11.4. Generators Do Not Automatically Guarantee Driver Streaming

A Python `yield` function can emit row by row, yet if it calls `fetchall()` upfront and then yields, the entire result was already buffered. Inspect the generator's **data source**, not just the presence of `yield`.

## 12. Node.js: Streams, Async Iteration, and Backpressure

Node.js can use cursor/stream APIs depending on the package. One async-iterator style:

```javascript
for await (const row of queryStream) {
  await processRow(row);
}
```

This is illustrative; `queryStream` must be a genuine stream/cursor from the driver or supporting package. Ordinary `pool.query()` may buffer all rows before resolving `result.rows`—never assume it streams just because the code uses `async`.

### 12.1. Backpressure

If the database produces 10,000 rows/sec while the application processes 500 rows/sec, buffers grow unbounded unless the producer is throttled.

**Backpressure** is the mechanism letting a slow consumer pause or slow down the producer. With Node streams, honor `write()` returning `false`, `drain` events, `pipeline()`, and library cancellation/error hooks.

### 12.2. Never Use Async Callbacks Inside forEach for Streams

Buggy pattern:

```javascript
rows.forEach(async (row) => {
  await processRow(row);
});
```

`forEach` does not await Promise callbacks. The application can launch thousands of concurrent tasks, exhaust connection/API limits, or signal completion before work finishes.

When sequential processing is needed:

```javascript
for (const row of rows) {
  await processRow(row);
}
```

When bounded concurrency is needed, use a worker pool or semaphore with an explicit cap—never spawn unbounded Promises.

### 12.3. Streaming to HTTP Responses Must Handle Client Disconnects

If a client closes the connection mid-export, the application must:
- Cancel the query/cursor if no longer needed.
- Close the `ResultSet`/stream.
- Release the connection.
- Stop serializing millions of rows into dead buffers.
- Record the appropriate job status.

Not every framework automatically cancels database queries when an HTTP client disconnects; verify actual wiring.

## 13. Batch Processing and Checkpoints

For jobs processing millions of records, batching is often easier to operate than one giant transaction or a long-lived HTTP request.

Pattern:

```text
last_key = confirmed checkpoint

loop:
    fetch at most B rows after last_key
    process batch
    write results/checkpoint in appropriate transaction
    commit
    last_key = last successfully processed key
    if batch empty: finish
```

### 13.1. Keyset Batch

```sql
SELECT order_id, status, amount
FROM demo_large_orders
WHERE tenant_id = $1
  AND order_id > $2
ORDER BY order_id
LIMIT $3;
```

Where:
- `$1`: tenant.
- `$2`: last order ID.
- `$3`: batch size.

Each batch is bounded in size. On success, the job saves the new checkpoint.

### 13.2. Checkpoints Must Align with Committed Results

If a job updates the checkpoint before batch results commit, a crash can skip data. If results commit before the checkpoint commits, a crash can reprocess the batch. Share one transaction where possible, or design **idempotent** operations with deduplication state.

### 13.3. Batching Does Not Make the Whole Job Atomic

When each batch commits separately, a job can complete partially before failing. This differs from a single all-or-nothing transaction. Decide:
- Is partial progress acceptable?
- Can batches be re-run?
- Are effects idempotent?
- Can execution resume from a checkpoint?
- Is there a reject/error records table?
- What is the job state upon cancellation?

### 13.4. Pick Batch Size by Measurement

Whether 100, 500, 2,000, or 10,000 is best has no single answer. It depends on row width, updated index count, triggers, WAL/transaction logs, network, per-row processing time, and concurrency. Start modestly and measure throughput, p95 latency, memory, lock duration, and replication lag.

### 13.5. OFFSET Is Poor for Checkpointing Mutable Sets

If a job reads and updates/deletes rows within the same query set, `OFFSET` positions shift. Keysets over stable keys resume cleanly without skipping rows due to position drift.

## 14. Resource Limits: Timeouts, Row Caps, Byte Caps, and Concurrency

A system needs multiple guardrails because each addresses a different cost vector.

| Guardrail | What does it limit? | Example |
| --- | --- | --- |
| Predicate/scope | Permitted dataset | Tenant, status, date range |
| `LIMIT`/page size | Rows returned | Max 100 |
| Projection | Columns per row | Only ID, status, amount |
| Byte/field size cap | Overly wide fields | Blob/note limit |
| Query timeout | SQL execution time | Statement timeout |
| Request timeout | Endpoint lifetime | HTTP deadline |
| Pool size | Concurrent connections | Max pool size |
| Worker concurrency | Concurrent tasks | Max N exports |
| Rate limit | Call frequency | Requests/minute |
| Job quota | Export volume | Max rows/bytes per job |
| Cancellation | Unneeded work | Client disconnect/cancel |
| Monitoring | Threshold breaches | Memory, latency, pool wait |

### 14.1. Database-Side Timeouts

PostgreSQL provides `statement_timeout` and related timeout settings. It can be configured per session/transaction or per role/database according to policy. Lab session example:

```sql
SET statement_timeout = '5s';

SELECT COUNT(*)
FROM demo_large_orders
WHERE tenant_id = 10;

RESET statement_timeout;
```

5 seconds is just an example. Do not enforce a tiny global timeout across everything if legitimate long-running reports exist; separate workloads/report roles or job queues with distinct deadlines.

### 14.2. Lock Timeout Differs from Statement Timeout

`lock_timeout` caps how long a statement waits for a lock in PostgreSQL; `statement_timeout` caps overall statement execution. A query can stall waiting on locks or burn CPU/I/O. Set the right timeout and handle each error accordingly.

### 14.3. Application Timeouts Do Not Automatically Stop DB Queries

If the HTTP server returns a timeout while SQL keeps running on the database, resources remain consumed. The driver/framework must support statement cancellation; the application must invoke cancel when requests expire or clients disconnect, and close resources. Test this end-to-end—never assume a reverse proxy timeout cancels database queries.

### 14.4. The Connection Pool Is a Critical Guardrail

If each export request holds a connection for 10 minutes, a few dozen exports can exhaust the pool. Short requests like login or checkout then block or time out.

Mitigations include:
- Running exports in a dedicated worker pool.
- Capping concurrent exports.
- Using a separate pool/reporting role where architecturally appropriate.
- Enforcing per-job timeouts and quotas.
- Never holding connections while waiting on users or external non-DB services.
- Closing cursors/statements immediately on completion or cancellation.

### 14.5. Never Enlarge Pool Size to Hide Slow Queries

Larger pools increase database concurrency, worsening CPU, I/O, and lock contention. Measure pool wait times, active connections, query latency, and DB saturation before increasing pool size.

## 15. COUNT(*) and Total Counts for Pagination

UIs often display "page 3 of 200" or "10,000 results." To compute that, applications run:

```sql
SELECT COUNT(*)
FROM demo_large_orders
WHERE tenant_id = $1
  AND status = $2;
```

An exact `COUNT` can be expensive on large datasets or complex predicates, even though it returns only one row.

### 15.1. Total Count Is Not Always Needed

An infinite-scroll UI usually only needs to know **whether a next page exists**. Fetch `page_size + 1` rows:
- Return the first `page_size` rows.
- If row `page_size + 1` exists, set `hasNext = true`.
- Omit the extra row from the response.

Example:

```sql
SELECT order_id, created_at, amount
FROM demo_large_orders
WHERE tenant_id = $1
ORDER BY order_id
LIMIT $2; -- application passes page_size + 1
```

This avoids paying for an exact total count on every page load.

### 15.2. Exact Count vs. Approximate Count

If business rules mandate exact numbers, run `COUNT` aligned with filters and snapshot/transaction semantics. If dashboards only need estimates, use table statistics, caches, or summary tables—and clearly label them as **approximate or delayed**.

Never swap an exact count for an approximate count silently without updating the contract.

### 15.3. COUNT(*) OVER() May Still Process the Entire Set

Pattern:

```sql
SELECT
    order_id,
    amount,
    COUNT(*) OVER() AS total_count
FROM demo_large_orders
WHERE tenant_id = 10
ORDER BY order_id
LIMIT 25;
```

Returning the total alongside the page is convenient, yet the window count typically has to evaluate the entire matching set before producing page rows. It is not guaranteed cheaper than a separate `COUNT` and can defeat `LIMIT`'s early-stop optimization. Inspect the plan and workload.

## 16. Aggregate in the Database Instead of Pulling Rows to the Application

To compute total revenue by status, do not fetch every order and sum in Java/Python:

```sql
SELECT
    status,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM demo_large_orders
WHERE tenant_id = 10
GROUP BY status
ORDER BY status;
```

Only a handful of rows return. The database performs the aggregation and transfers far less data.

### 16.1. Push Computation Close to Data When Sensible

Filtering, `GROUP BY`, `SUM`, `COUNT`, `MIN`/`MAX`, `JOIN`, and window functions drastically shrink data transfer. Still, avoid cramming all logic into an unmaintainable mega-query. Balance correctness, plan quality, readability, and maintainability.

### 16.2. Aggregates Still Consume Resources

A `GROUP BY` over hundreds of millions of rows still consumes CPU, sort/hash memory, temp spills, and I/O. A tiny output does not prove the computation is cheap. Use indexes, partition pruning, summary/materialized views, or background jobs according to workload.

### 16.3. Aggregating by Date Range

```sql
SELECT
    date_trunc('day', created_at) AS day,
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM demo_large_orders
WHERE tenant_id = 10
  AND created_at >= $1
  AND created_at < $2
GROUP BY date_trunc('day', created_at)
ORDER BY day;
```

Both time boundaries are bound. On large tables, range predicates on the raw `created_at` column support index/partition pruning; applying a function in `SELECT`/`GROUP BY` is very different from wrapping the column in `WHERE`.

## 17. ORMs and the Risk of Materializing Entire Results

An ORM can turn each row into an entity carrying multiple related objects. If a query returns 100,000 orders and eager-loads customers/items, total allocated objects multiply rapidly.

### 17.1. Entity Graphs Have Overhead

An entity may carry:
- Scalar fields.
- Lazy-loading proxies/state.
- Related collections.
- Snapshots for dirty checking.
- Identity map / persistence context entries.
- References to other entities.

Loading hundreds of thousands of entities into one persistence context consumes far more RAM than raw rows.

### 17.2. Use Projections/DTOs for Read-Only Paths

If an endpoint needs only `order_id`, `status`, and `amount`, use a projection/DTO query instead of hydrating full entity graphs. That reduces object counts, dirty tracking, and unnecessary fetches.

### 17.3. N+1 Queries vs. Large Result Sets

Fetching 100 rows and lazy-loading one customer per row produces 101 queries. Conversely, a single `JOIN` across one-to-many relations multiplies rows and duplicates parent data. Check all of:
- Query count and round trips.
- Post-JOIN cardinality.
- Row width.
- Materialized object graph size.
- Rows actually needed.

Never fix N+1 by blindly joining every relationship if the result balloons with duplicate rows.

### 17.4. Clear Persistence Context in Batches

Some ORMs support flushing and clearing periodically in batches to prevent retaining all entities in the persistence context. Understand transaction lifecycles, lazy relations, and detached entities. Never call `clear()` arbitrarily while entities still require dirty checking or pending writes.

## 18. Large Exports: Synchronous or Background Job?

An export of hundreds of thousands or millions of rows rarely fits a synchronous HTTP request with a tight deadline.

### 18.1. Synchronous Exports

Suitable when:
- Results are small with strict row/byte caps.
- Execution finishes quickly.
- Users need the file immediately.
- Timeouts and cancellation are wired.
- Pool connections are not held long.

### 18.2. Background Exports

Job workflow:

```text
Client submits export request
        |
        v
Validate permissions, filters, quota
        |
        v
Create export job (PENDING)
        |
        v
Worker claims job
        |
        v
Query via cursor/keyset/batch
        |
        v
Stream CSV/JSONL to temp file or object storage
        |
        v
Verify row count, checksum, size
        |
        v
Mark COMPLETED / FAILED
        |
        v
Client receives status and expiring link
```

Benefits:
- Does not hold HTTP requests open long.
- Supports retries/resumption via checkpoints.
- Has dedicated quotas, concurrency caps, and deadlines.
- Can report progress, row counts, and file size.
- Can cancel jobs cleanly.

### 18.3. Export Files Also Need Limits

A background job must not generate unbounded files. Enforce:
- Max rows/bytes.
- Max duration.
- Max jobs per user/tenant.
- Disk/object storage quotas.
- TTL and cleanup.
- Authorization checks on both creation and download.
- Sensitive data protection inside exported files.
- Never issue permanent public URLs for private data.

### 18.4. CSV Injection Is Different from SQL Injection

When exporting data into CSV opened by spreadsheet software, values starting with characters like `=`, `+`, `-`, or `@` may be interpreted as formulas by spreadsheets. That is **CSV/formula injection**, distinct from SQL injection. If exports include user-controlled text, apply neutralizing/escaping rules per file and consumer contract without unintentionally corrupting valid data.

## 19. Query Cancellation and Client Disconnects

When a user switches pages, closes a tab, or cancels an export, the query is no longer needed. If the HTTP server stops waiting while the database keeps running, resources continue burning.

### 19.1. What Must Be Closed/Canceled

- JDBC `Statement.cancel()` if supported by the driver and the connection is valid.
- Cursors/`ResultSet`/`Statement`.
- Transactions per rollback/commit policy.
- Returning connections to the pool after cleanup.
- Streams and output buffers.
- Background job state/checkpoints if resumable.

### 19.2. Cancellation Is Not Always Automatic Rollback

Canceling a `SELECT` stops the query, whereas DML has transaction and side-effect implications. If a statement is canceled, inspect transaction state and roll back when needed. For writes, never assume "the client timed out, so the DB definitely did not commit."

### 19.3. Cancellation Must Propagate Across Layers

A request deadline should propagate from HTTP through services, repositories, and drivers. If the repository ignores cancellation signals, the database query keeps running. Test real client disconnects on your framework and driver.

## 20. Connection Pools and Concurrency

Cursors/streams hold connections much longer than quick queries. In a 20-connection pool, 20 slow exports can starve login or checkout requests completely.

### 20.1. Calculating Connection Hold Time

If:
- 10 concurrent exports run.
- Each export holds one connection for 3 minutes.
- The pool has only 20 connections.

Half the pool stays occupied continuously by exports. Under traffic spikes, short requests queue on the pool even when their own queries take milliseconds.

### 20.2. Isolate Workloads When Appropriate

Options include:
- Separate pool for short interactive requests.
- Dedicated pool/role for reporting.
- Worker concurrency caps.
- Bounded queues.
- Per-tenant rate limits.
- Query timeouts and export deadlines.

However, splitting pools does not magically scale total database capacity. Combined connections across pools must fit within DB limits and proxy/pooler capacity.

### 20.3. Never Hold Connections During External API Calls

If per-row processing reads SQL and calls a slow HTTP service, never hold a transaction/connection open across external calls. Read a small batch, close the transaction, call external services, and persist outcomes using idempotency/checkpoints. Account for consistency and concurrent data changes between steps.

### 20.4. Semaphores and Queues

A worker pool with bounded concurrency keeps active tasks controlled. Queues also need bounded capacity; if producers outpace consumers on an unbounded queue, RAM still grows even if database streaming works cleanly.

## 21. Indexes and Execution Plans for Multi-Row Queries

Using the PostgreSQL lab:

```sql
CREATE INDEX idx_demo_large_orders_tenant_created
ON demo_large_orders (
    tenant_id,
    created_at DESC,
    order_id DESC
);

CREATE INDEX idx_demo_large_orders_tenant_status_created
ON demo_large_orders (
    tenant_id,
    status,
    created_at DESC,
    order_id DESC
);
```

Query by tenant and chronological order:

```sql
EXPLAIN
SELECT order_id, status, amount, created_at
FROM demo_large_orders
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

Measure actual runtime:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status, amount, created_at
FROM demo_large_orders
WHERE tenant_id = 10
ORDER BY created_at DESC, order_id DESC
LIMIT 50;
```

The lab table has 10,000 rows; production plans may differ. Never assume a newly created index will automatically be chosen.

### 21.1. Index Order Must Match Filters and Sorting

Index `(tenant_id, created_at DESC, order_id DESC)` can support:
- Equality filter on tenant.
- Chronological sort order and tie-breaker.
- Keyset predicates.

If queries also filter by `status`, index `(tenant_id, status, created_at, order_id)` can help those queries. No single index optimizes every filter combination; too many indexes slow down `INSERT`/`UPDATE` and inflate storage.

### 21.2. Covering / Index-Only Scans

An index can include output columns to avoid heap fetches (e.g., PostgreSQL `INCLUDE` in some designs), though adding long `note` text or large JSONB to indexes rarely makes sense. Index-only scans also depend on visibility maps and runtime conditions.

### 21.3. Sorts Can Spill to Disk

If a query sorts many rows and sort memory is insufficient, the DBMS uses temporary disk files. Inspect `EXPLAIN ANALYZE` and temp-file metrics; never raise global memory limits just to speed up one rare query if doing so harms concurrency.

### 21.4. Returning Few Rows Does Not Mean Reading Little Data

`LIMIT 50` may still scan, filter, and sort the entire set before returning 50 rows if indexes do not support the filter and sort order. Inspect the plan to verify whether an early stop occurs.

## 22. Memory Limits in Database and Application

### 22.1. Database Side

Sort, hash, and aggregate operators allocate memory up to settings like PostgreSQL `work_mem`. This budget applies per operation, not as a global server cap; multiple concurrent queries and plan nodes can each allocate it simultaneously. Never increase `work_mem` globally without accounting for peak concurrency.

### 22.2. Application Side

Things that inflate heap memory:
- `fetchall()` / materialized `ResultSet`s.
- ORM entities and relation collections.
- DTO lists holding the entire result set.
- Giant JSON/CSV strings.
- Compression buffers.
- Multiple copies during mapping and serialization.
- Unbounded queues.
- Too many concurrent exports.

Mitigations:
- Narrow projections.
- True driver-level streaming.
- Bounded batches.
- Streaming output or temp files.
- Backpressure.
- Bounded queues/concurrency.
- Max rows/bytes.
- Heap profiling and load testing.

### 22.3. Do Not Confuse Page Size with Batch Size

- **Page size**: rows returned per API page.
- **Fetch size**: hint for rows fetched per driver round trip.
- **Batch size**: rows processed/committed in one application batch.
- **Max rows**: cap on total permitted rows.
- **Byte cap**: cap on total payload or file size.

All of these can differ. For instance, page size 25, JDBC fetch size 200, worker batch 1,000, export max 100,000 rows, file cap 50 MB—each is a distinct limit to measure and document.

## 23. Differences Across DBMSs

| Need | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Row limiting | `LIMIT` | `LIMIT` | `TOP`, `OFFSET/FETCH` | `FETCH FIRST`, `ROWNUM` per version | `LIMIT` |
| Keyset | Sort-key predicates / row comparison | Sort-key predicates | Sort-key predicates | Sort-key predicates | Sort-key predicates |
| Server cursor | Portal/cursor, driver support | Cursors/stored programs and driver support per mode | Server cursors, driver options | `REF CURSOR`, fetch arrays | Step through prepared statements |
| Fetch size | Driver-specific; JDBC/psycopg | Driver-specific | JDBC/ODBC driver-specific | Driver-specific | API fetch/step |
| Query timeout | `statement_timeout` | Timeout/optimizer settings per version | Driver/`SET LOCK_TIMEOUT`/query timeout; distinguish wait | Resource Manager/driver timeout | Host application/interrupt |
| Explain | `EXPLAIN ANALYZE` | `EXPLAIN ANALYZE` per version | Actual execution plan | `DBMS_XPLAN`/runtime stats | `EXPLAIN QUERY PLAN` |
| Transaction snapshot | MVCC/isolation | InnoDB isolation | Locking/versioning per isolation | Read consistency | Locking/WAL mode per config |

This table is directional. Verify syntax, cursor behavior, fetch-size semantics, timeouts, and isolation against your **deployed DBMS version and driver**.

### 23.1. MySQL

MySQL supports `LIMIT`, and many drivers provide streaming result modes. Some drivers require specific cursor/server-side fetch settings or streaming flags to avoid buffering all rows. `fetchSize` in MySQL JDBC has special rules (such as streaming mode depending on driver flags/statement settings). Never assume `Statement.setFetchSize(500)` works identically to PostgreSQL JDBC.

### 23.2. SQL Server

SQL Server supports `TOP` and `ORDER BY ... OFFSET ... FETCH NEXT`. JDBC/ODBC expose their own fetch size and cursor options. Use keyset predicates on sort keys to avoid deep offsets. Actual Execution Plan and Query Store help inspect plans; driver query timeout differs from engine lock timeout.

### 23.3. Oracle

Oracle supports `FETCH FIRST ... ROWS ONLY` and `OFFSET ... FETCH` in modern versions; older versions use `ROWNUM` patterns. `REF CURSOR` and driver fetch arrays support incremental reading. Never copy PostgreSQL `LIMIT` syntax into Oracle.

### 23.4. SQLite

SQLite is typically embedded and read row-by-row via prepared statements and step/fetch APIs. It does not have client–server cursors like PostgreSQL in typical setups. Still, applications can buffer entire results and run out of RAM; `LIMIT`, projection, and row-by-row processing still matter.

## 24. Layered Timeouts and Quotas

A sound resource policy layers multiple deadlines:

```text
HTTP request deadline: 10 seconds
Connection acquisition timeout: 1 second
SQL statement timeout: 5 seconds
Per-row processing budget: bounded
Export job deadline: 20 minutes
Maximum page size: 100
Maximum export rows: business-defined
Maximum export bytes: business-defined
Maximum concurrent exports per tenant: bounded
```

These numbers are examples only, not universal defaults.

### 24.1. Distinguish Timeout Types

- **Pool acquisition timeout:** waiting for a connection.
- **Connect timeout:** establishing a DB connection.
- **Query/statement timeout:** executing an SQL statement.
- **Lock timeout:** waiting on a lock.
- **Socket/network timeout:** waiting for network I/O.
- **HTTP/request timeout:** overall request deadline.
- **Job deadline:** total background task runtime.

Having only one catch-all timeout makes errors hard to diagnose and cleanup unclear.

### 24.2. Timeouts Must Trigger Cleanup

On timeout:
1. Send cancel if supported by the driver.
2. Close result/statement/cursor.
3. Roll back the transaction if needed.
4. Mark the connection unsafe for reuse if the driver reports broken state.
5. Return or evict the connection per pool contract.
6. Record metrics and error class without logging secrets.

### 24.3. Quotas Prevent One Tenant from Starving Others

A single tenant can launch many large exports simultaneously. Per-tenant rate limits and max concurrent jobs preserve fairness. If only a global server cap exists, one tenant can consume the entire shared quota before others get served.

## 25. Monitoring Both Database and Application

| Metric | Question |
| --- | --- |
| Rows returned | How many rows did the query return? |
| Bytes returned | How much data crossed the network? |
| Row width | Do rows contain large columns? |
| Query duration p50/p95/p99 | Typical and tail latency? |
| Rows scanned vs returned | Is it scanning far too many rows? |
| Sort/hash spill / temp bytes | Did it exceed memory and spill to disk? |
| Buffer hits/reads | Was data served from cache or disk? |
| Pool active/idle/wait time | Is the pool saturated? |
| Cursor/transaction age | Is a reader holding a snapshot too long? |
| App heap/GC | Is materialization pressuring RAM? |
| Event loop lag / worker queue | Are consumers keeping up with producers? |
| Cancellation count | Do canceled requests/jobs stop DB queries? |
| Export size/duration | Are quotas being exceeded? |
| Per-tenant concurrency | Which tenant is consuming resources? |

### 25.1. Log Query Fingerprints, Never Sensitive Payloads

Safe to log:
- Query name/fingerprint.
- Duration, rows, bytes.
- Internal tenant ID per security policy.
- Request/job ID.
- Timeout/cancel reason.
- Plan identifier or query tag where permitted.

Never log full rows, tokens, emails/phone numbers, or sensitive payloads just to debug a slow query. Use sampling, redaction, and retention policies.

### 25.2. Slow Queries Are Not Always Missing Indexes

Causes can include:
- Result set too large.
- Row width too wide.
- Sort/aggregate disk spills.
- Slow consumer reading.
- Connection pool exhaustion.
- Slow network.
- ORM materialization overhead.
- Lock waits or long transactions.
- Heavy data skew on one tenant.

Identify the bottleneck before adding indexes.

## 26. Anti-Patterns to Avoid

| Anti-pattern | Consequence | Replacement |
| --- | --- | --- |
| `SELECT *` on list endpoints | Fetches unused columns/PII/blobs | Projection |
| Missing `LIMIT` | Unbounded results | Capped page size |
| Very deep `OFFSET` | Scans/skips huge row counts | Keyset pagination |
| Missing `ORDER BY` | Non-deterministic ordering | Deterministic sort + unique tie-breaker |
| `fetchAll()` on millions of rows | Massive peak memory | Streaming/batching |
| Generator wrapping `fetchall()` | Still buffers everything | Cursor/driver streaming |
| ORM hydrating full entities everywhere | Persistence context bloat | DTOs/projections/batch clear |
| Exact `COUNT` on every request | Expensive extra query | `hasNext`/page+1/caches/summaries when suitable |
| Aggregating in application | Transfers raw rows over network | `GROUP BY`/SQL aggregates |
| Single-row giant JSON array | Huge buffers on both sides | Stream rows/JSONL/batches |
| Unclosed streams | Held connections/cursors | Explicit lifecycle |
| Slow consumer, unbounded queue | RAM grows until crash | Backpressure/bounded queues |
| Many concurrent exports | Pool starvation | Quotas/concurrency caps |
| HTTP timeout while DB query runs | DB keeps burning resources | Driver cancellation |
| Multi-hour read transactions | Long snapshots/connections | Job snapshots/batches per contract |
| Batch checkpoint before commit | Skips data on crash | Atomic commit/checkpoint or idempotency |
| Arbitrarily enlarging pool size | Overloads DB | Measure and cap concurrency |
| Raising global `work_mem` | Uncontrolled total memory | Optimize query / scope adjustments |
| Indexing every output column | Heavy indexes, slow writes | Index for filters/sorts |
| Unbounded export files | Disk/network/PII risk | Row/byte/duration quotas |
| Ignoring client disconnects | Wasted work keeps running | Propagate cancellation |
| `LIMIT` without tenant predicate | Unauthorized data access | Authorization + predicates |
| Assuming pages share one snapshot | Duplicates/skips on data changes | Cursor/snapshot contract |

## 27. Practice Exercises

Use `demo_large_customers` and `demo_large_orders` in the same PostgreSQL session that created them. Java/Python/Node items are fragments requiring a lab schema on the application connection to run.

### Exercise 1 — Cardinality and Row Width
Compare `SELECT *` against selecting only `order_id, status, amount` for tenant 10. Which columns are unneeded for a basic order list? Explain the impact on network and heap.

### Exercise 2 — LIMIT
Write a query fetching the 50 newest orders for tenant 10. Why are `ORDER BY` and a unique tie-breaker required?

### Exercise 3 — Deep OFFSET
Write a query with `LIMIT 25 OFFSET 5000`. Explain why the database may still have to traverse many rows before returning the page.

### Exercise 4 — Keyset
Write the next-page query using `(created_at, order_id)` from the last row of the previous page. Prove the predicate is correct when both columns are `DESC`.

### Exercise 5 — Cursor Tie-Breaker
Create multiple rows with the same timestamp. What happens if only `created_at` is used as the cursor? Fix it with `order_id`.

### Exercise 6 — Data Changing Between Pages
Simulate inserting a new top-ordered row after loading page 1. Which row can `OFFSET` duplicate? What does keyset mitigate?

### Exercise 7 — Snapshots
Compare reading each page in a new transaction vs. holding one long snapshot. Why do long transactions incur operational cost?

### Exercise 8 — JDBC Fetch Size
Write a forward-only/read-only `ResultSet`, disable autocommit, set fetch size 500, and iterate sequentially. Explain why fetch size is not `LIMIT`.

### Exercise 9 — JDBC Lifecycle
What risks occur if a `ResultSet` remains open when a connection returns to the pool? Write try-with-resources in the proper order.

### Exercise 10 — fetchall vs. fetchmany
Write Python `fetchall()` and `fetchmany(500)` for the same query. Compare peak memory and why `fetchmany` does not guarantee server-side streaming.

### Exercise 11 — Server-Side Cursors
Use a psycopg named cursor for your version. Why can cursors/transactions hold connections long?

### Exercise 12 — Node Backpressure
Design a stream reading from the database and writing to a file. If the consumer is slow, what must the application do so the producer does not keep pushing unboundedly?

### Exercise 13 — Async Concurrency
Why can `rows.forEach(async row => await process(row))` create unbounded concurrency? Rewrite as a sequential loop or capped semaphore.

### Exercise 14 — Exact Count
Measure `COUNT(*)` for tenant 10. Why can a scalar result still require significant database work?

### Exercise 15 — hasNext via page+1
For page size 25, fetch 26 rows and compute `hasNext`. Why does this fit infinite scroll well?

### Exercise 16 — COUNT OVER
Write `COUNT(*) OVER()` with `LIMIT`. Why can it still need to process the entire matching set before returning the page?

### Exercise 17 — Aggregation
Compute count and sum by status in the database. Compare transferred rows against loading all orders into the application to sum.

### Exercise 18 — Indexes
Create index `(tenant_id, created_at DESC, order_id DESC)`. Run `EXPLAIN` for the newest 50 rows query. Why might a small table still choose `Seq Scan`?

### Exercise 19 — Sort Spill
A query sorts millions of rows yet returns 20. List the plan/temp-file metrics to inspect. Why does `LIMIT` not guarantee sorting touches only 20 rows?

### Exercise 20 — Batch Checkpoints
Design a worker fetching `order_id > last_id LIMIT batch_size`. When should the checkpoint be updated? What happens on crash before or after commit?

### Exercise 21 — Batch Size
Benchmark 100, 500, and 2,000 rows per batch on an expanded lab dataset. Measure throughput, memory, and transaction duration. Why is there no universal optimal batch size?

### Exercise 22 — Timeouts
Set `statement_timeout` in the lab session. Distinguish statement timeout, lock timeout, pool acquisition timeout, and HTTP timeout.

### Exercise 23 — Cancellation
Design client disconnect handling to cancel the query, close cursors, and return connections. Why does a reverse proxy timeout not prove the database stopped?

### Exercise 24 — Pool Starvation
A pool has 20 connections and 15 long exports hold connections. What happens to short requests? Propose export concurrency caps or pool/workload isolation.

### Exercise 25 — ORM Materialization
Explain why 100,000 entities with relations, proxies, and dirty tracking can consume far more RAM than raw results. Write a matching projection DTO.

### Exercise 26 — Large JSON Payloads
A query returns a multi-megabyte `payload JSONB` per row. Design a lightweight list endpoint and separate detail endpoint. Specify a needed byte cap for exports.

### Exercise 27 — Background Exports
Sketch job states `PENDING`/`RUNNING`/`COMPLETED`/`FAILED`/`CANCELED`, checkpoints, temp files, quotas, and TTL. Why avoid keeping HTTP requests open for tens of minutes?

### Exercise 28 — CSV Injection
A note field starting with `=...` is exported to CSV. Distinguish CSV/formula injection from SQL injection and list safeguards for spreadsheet consumers.

### Exercise 29 — Multi-Tenant Fairness
One tenant triggers many large exports. Design max jobs, rate limits, byte quotas, and per-tenant concurrency so other tenants stay responsive.

### Exercise 30 — End-to-End Design
Design a 2-million-order export API covering:
1. Tenant scope from authenticated principal.
2. Projection of required columns only.
3. Stable keyset cursor and watermark/snapshot semantics.
4. Server-side cursor or batched reads per driver.
5. Backpressure and file streaming.
6. Max rows/bytes/duration.
7. Job concurrency and pool budget.
8. Query timeouts, cancellation, and cleanup.
9. Checkpoints, idempotency, and retries.
10. `EXPLAIN`, indexes, and memory/network/latency monitoring.
11. Download authorization, expiring links, and cleanup.
12. Tests for client disconnects, worker crashes, and mid-job data mutations.

## 28. Deployment Checklist

### Data Contract
- [ ] Are max rows and required columns defined?
- [ ] Are tenant/authorization predicates and time ranges present?
- [ ] Is there a deterministic `ORDER BY` with a unique tie-breaker?
- [ ] Does pagination semantics address data changes between pages?
- [ ] Is exact total count truly needed, or only `hasNext`?

### Fetching and Memory
- [ ] Are page size, fetch size, batch size, and max rows clearly distinguished?
- [ ] Does the driver genuinely stream or use cursors as configured?
- [ ] Do we avoid materializing full results unnecessarily?
- [ ] Are row width, JSON, and blobs capped?
- [ ] Do ORMs use projections on read-only paths?
- [ ] Are queues and concurrency bounded?

### Resources and Transactions
- [ ] Do queries, requests, and jobs have timeouts?
- [ ] Is cancellation wired on client disconnect?
- [ ] Are cursors/`ResultSet`/`Statement` closed properly?
- [ ] Does the connection pool have a budget for long workloads?
- [ ] Are transactions/snapshots kept from lingering too long?
- [ ] Do checkpoints reflect only committed batches or use idempotency?

### Performance and Operations
- [ ] Was `EXPLAIN`/actual plan inspected on representative data?
- [ ] Are rows/bytes, buffers, sort spills, app heap, and GC measured?
- [ ] Are pool wait times, active connections, and cursor age monitored?
- [ ] Are export quotas enforced per user/tenant?
- [ ] Do export files have byte caps, TTLs, download authorization, and cleanup?
- [ ] Are errors, cancellations, retries, and auditing handled properly?

## 29. Strategy Selection Diagram

```text
                   NEED TO READ A RESULT SET
                            |
                            v
               Only need a subset of data?
                     /             \
                   Yes              No
                   |                 |
                   v                 v
          LIMIT + projection   Need to process row by row?
                   |              /          \
                   v            Yes           No
          Pagination/keyset      |             |
                   |             v             v
                   v       Cursor/stream   Aggregate in SQL
        Page size & max cap      |         or report snapshot
                   |             v             |
                   +-------+-----+-------------+
                           |
                           v
               Can consumer be slow/cancel?
                      /            \
                    Yes             No
                    |                |
                    v                v
            Backpressure/cancel  Read in batches
                    |                |
                    +-------+--------+
                            |
                            v
          Timeouts + pool/concurrency + row/byte quotas
                            |
                            v
               EXPLAIN + monitoring + load tests
```

## 30. Summary

Large result sets are an **end-to-end** problem, from how the database locates rows to how the application reads, maps, processes, and delivers data. Bounding with `LIMIT` is only the first step; use projections for column selection, deterministic ordering, `OFFSET` for moderate sets or keyset for deep lists, and cursors/streams/batches for exports and workers. `fetchSize`, page size, batch size, max rows, and byte caps are distinct concepts that must never be conflated.

Streaming lowers peak client memory, yet still holds connections and transactions open; the database still sorts, hashes, and aggregates per its execution plan. Batching enables incremental progress and checkpoints, without automatically making the whole job atomic. An HTTP timeout does not automatically stop SQL; cancellation must propagate to the driver and clean up cursors, statements, transactions, and connections. Pool size and worker concurrency must be managed as finite resources.

A query returning 20 rows can still be expensive if it sorts millions of rows; a query returning 1 row can still build an enormous JSON document; a prepared query can still exhaust resources if its limit is too large. Measure **rows, bytes, duration, plans, buffers, heap, pool wait, transaction age, and concurrency** on representative workloads.

Good design starts with the question: **how much data does the caller actually need, in what order, within what time budget, and how can it resume or cancel?** When those answers translate into clear projections, limits, pagination/cursors, backpressure, quotas, timeouts, and checkpoints, applications handle large data safely while keeping capacity available for other requests.
