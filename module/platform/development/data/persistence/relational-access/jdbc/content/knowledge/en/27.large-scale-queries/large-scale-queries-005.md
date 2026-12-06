# Choosing fetchSize Based on Data and Network Characteristics in JDBC

In a **JDBC** application, a query may return a few rows or millions of rows. For large results, performance depends not only on the SQL statement itself, but also on **how the driver receives data from the DBMS**, the number of network round trips, row width, how the application processes the `ResultSet`, and how long the `Connection` is held.

`Statement.setFetchSize(int rows)` is the standard API allowing an application to **hint how many rows to retrieve per batch** when the driver reads results. It works on `PreparedStatement` as well because `PreparedStatement` extends `Statement`. However, `fetchSize` **is not a pagination command**, does not cap total rows returned by the query, does not promise the driver buffers the exact number configured, and does not guarantee results are streamed from the server.

This lesson belongs to the **Large-scale Queries** chapter of the **JDBC** module. We will choose `fetchSize` based on **row count, row size, network latency and bandwidth, application memory, driver behavior, and latency targets**, then verify using `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`.

## 1. Understanding `fetchSize` accurately before tuning

Imagine a result set of 100,000 rows. A driver may receive data in multiple batches:

```text
Java Application           JDBC driver                  DBMS
       |                         |                         |
       |--- executeQuery() ----->|---- execute SELECT ---->|
       |                         |                         |
       |<-- ResultSet -----------|<--- first batch --------|
       |--- rs.next() ---------> |                         |
       |       ...               |                         |
       |--- rs.next() ---------> |---- need more rows ---->|
       |                         |<--- next batch ---------|
       |       ...               |                         |
       |--- rs.close() --------> |---- release cursor? --->|
```

The diagram is only a **possible model**. In practice, some drivers fetch the entire result immediately when executing SQL; some support server-side cursors; others use batched buffers or adapt loading dynamically. Consequently, **`setFetchSize(500)` does not mean every 500 `next()` calls incur exactly one network trip**.

### Basic API

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT event_id, event_type FROM event_log ORDER BY event_id")) {

    ps.setFetchSize(500);       // Hint to fetch around 500 rows per batch.
    int hint = ps.getFetchSize();
    System.out.println("Reported fetch size: " + hint);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("event_id");
            String type = rs.getString("event_type");
            // Process row immediately without putting all rows into a giant List.
        }
    }
}
```

This snippet assumes an existing `DataSource` and `event_log` table. `getFetchSize()` reads the **configured hint advertised by the statement object**; it **does not measure the driver's actual fetch size**.

Three key points:

1. **The unit is rows**, not bytes, kilobytes, or TCP packet size.
2. `fetchSize` is a **hint** that the driver may adjust or ignore depending on its execution mechanism.
3. This setting describes **how data is transferred**, without altering the number of rows the SQL result should contain.

## 2. Distinguishing fetchSize, LIMIT, maxRows, and batchSize

These terms are easy to confuse because all involve "row counts."

| Mechanism | Purpose | Limits query result row count? |
|---|---|---|
| `Statement.setFetchSize(n)` | Hints how many rows the driver should fetch per batch while reading `ResultSet`. | **No.** All 100,000 rows can still be read. |
| `ResultSet.setFetchSize(n)` | Hints fetch size for that specific ResultSet, if supported by the driver. | **No.** |
| `Statement.setMaxRows(n)` | Caps maximum rows a ResultSet may return per the JDBC contract. | **Yes**, to the extent supported by the driver. |
| SQL `LIMIT` / `OFFSET` / `FETCH FIRST` | Limits the result set directly in SQL per DBMS dialect. | **Yes**, per SQL clauses and syntax. |
| `PreparedStatement.addBatch()` / `executeBatch()` | Groups multiple parameter sets or SQL write operations. | Not directly related to how `SELECT` rows are fetched. |
| `Statement.setQueryTimeout(seconds)` | Limits SQL execution time per driver mechanism. | Does not cap row count; not a fetch size. |

Example:

```sql
SELECT event_id, event_type
FROM event_log
ORDER BY event_id;
```

If the query returns 100,000 rows, `setFetchSize(500)` **does not** make it return only 500 rows. When displaying the first page of a UI table, use **SQL pagination** and select the right row limit; raising or lowering fetch size only tunes the data transfer path.

**Practical recommendation:** before tuning `fetchSize`, make sure the application **truly needs to read the entire result set**. If only 20 rows are needed for display, fixing the SQL query yields far more benefit than setting `fetchSize(20)` while letting the query produce millions of rows.

## 3. Factors deciding what fetchSize to pick

### 3.1. Total row count of the result

For a query returning 30 rows, setting `fetchSize = 5,000` rarely makes sense. When scanning hundreds of thousands of rows, batch count can noticeably impact transfer time, especially over a high-latency network.

Assuming the **driver genuinely fetches batches of exactly `n` rows**, the approximate batch count is:

\[
\text{batches} \approx \left\lceil \frac{\text{row count}}{\text{fetchSize}} \right\rceil
\]

This is a **directional model**, not an API guarantee.

| Total rows | fetchSize 100 | fetchSize 1,000 | fetchSize 5,000 |
|---:|---:|---:|---:|
| 10,000 | About 100 batches | About 10 batches | About 2 batches |
| 100,000 | About 1,000 batches | About 100 batches | About 20 batches |
| 500,000 | About 5,000 batches | About 500 batches | About 100 batches |

If the driver loads the entire result at once or performs different adaptive buffering, the table above **does not reflect actual network round trips**.

### 3.2. Row width and data types

A row containing only a `BIGINT` and a short status code differs vastly from a row containing `VARCHAR(8000)`, large JSON, `BLOB`, or `CLOB`.

Rough estimate:

\[
\text{data per batch} \approx \text{fetchSize} \times \text{average row size}
\]

The examples below compute **illustrative payload only**, excluding metadata, Java objects, character encoding, driver buffers, and network overhead:

| Average per row | fetchSize 100 | fetchSize 1,000 | fetchSize 5,000 |
|---|---:|---:|---:|
| 200 bytes | 20 KB | 200 KB | 1 MB |
| 2 KB | 200 KB | 2 MB | 10 MB |
| 20 KB | 2 MB | 20 MB | 100 MB |

A `fetchSize = 5,000` configuration may suit tiny rows yet put heavy memory pressure on rows containing large XML, JSON, or LOBs. **Never pick fetch size from row count alone**; measure actual payload sizes and how the driver buffers rows.

### 3.3. Round-trip time (RTT) and network bandwidth

Two applications reading identical data under different network conditions:

- **App and DBMS in the same network zone, low RTT:** network round-trip count is not necessarily a major bottleneck; oversized batches may only raise memory usage and delay the first rows.
- **App and DBMS in distant regions, high RTT:** if the driver actually fetches in batches, too many small batches can noticeably inflate network wait time.
- **Low bandwidth or congested network:** raising fetch size does not eliminate total bytes transferred. Oversized batches can saturate links or increase latency for concurrent requests.
- **Unstable network:** larger batches do not solve connection drops by themselves; the application still needs error handling and resume logic for long jobs.

To simplify, a read-time model can be written as:

\[
T \approx T_{\text{SQL}} + T_{\text{network batches}} + T_{\text{byte transfer}} + T_{\text{Java processing}}
\]

Here `T_network batches` depends on round-trip count and RTT, **though not every fetch necessarily costs a separate full RTT**; driver implementations may pipeline or pre-buffer.

### 3.4. Memory, CPU, and row processing

`fetchSize` cannot protect the heap if the application collects all rows itself:

```java
List<String> all = new ArrayList<>();

while (rs.next()) {
    all.add(rs.getString("payload"));
}

// all still retains every read payload in memory.
```

Even with `fetchSize(100)`, the snippet above grows memory linearly with total rows. For bulk processing, consume **row by row, in small groups, or stream directly to a sink** as data arrives.

Similarly, if each row triggers an HTTP call or heavy CPU work, the bottleneck may lie downstream rather than too few rows per fetch. Never hold a `Connection` and transaction open while waiting on external I/O if work can be structured into independent chunks.

### 3.5. Time to first row vs. total completion time

There are at least two performance goals:

- **Time to first row:** how quickly does the application receive the first row? Important for live streaming or interactive screens.
- **Time to last row:** how quickly does the application finish processing the entire result? Important for exports, syncs, or background jobs.

A larger fetch size can boost overall throughput on high-RTT networks, yet also increase how much data the driver must receive/buffer before Java sees the first row. Measure both metrics rather than timing `executeQuery()` alone.

## 4. Numeric example: choosing among 100, 1,000, and 5,000

Suppose a task scans **200,000 rows**, averaging around **500 bytes of payload per row**, and the driver fetches in the requested batch sizes.

| fetchSize | Approximate batches | Approximate payload per batch | Trade-off |
|---:|---:|---:|---|
| 100 | 2,000 | 50 KB | Small batches, low memory pressure per batch; more fetch trips. |
| 1,000 | 200 | 500 KB | Balance between per-batch data volume and batch count. |
| 5,000 | 40 | 2.5 MB | Fewer batches; higher buffering and latency per batch. |

You cannot conclude from this table that **1,000 is best**. You also need RTT, network throughput, heap limits, whether the driver truly batches fetches, p95/p99 row size, and per-row processing time.

These are **test candidates**, not default JDBC settings or mandatory production recommendations.

## 5. The decisive factor: is the driver actually streaming?

The `setFetchSize` API standardizes **how the hint is given**, not fully how drivers transfer data. Two drivers can both report `getFetchSize() == 500` while behaving very differently in memory usage and network I/O.

### 5.1. PostgreSQL JDBC

With **PostgreSQL JDBC**, fetching results via a server-side cursor in batches typically requires conditions such as:

- The connection is in **`autoCommit = false`**.
- The Statement or ResultSet uses a compatible cursor type, typically **`TYPE_FORWARD_ONLY`**.
- Positive `fetchSize`.
- The query and call pattern satisfy the active driver's constraints.

If auto-commit remains enabled, the driver may fetch the entire result at once instead of using a server-side cursor, even when `setFetchSize(500)` was called. Therefore, merely adding `setFetchSize(...)` while ignoring transaction setup **is not enough**.

Verify this behavior against your **PostgreSQL JDBC version**; do not generalize the `autoCommit=false` condition as a universal rule across all DBMSs.

### 5.2. MySQL Connector/J

With **MySQL Connector/J**, cursor fetching/streaming also depends on connection properties and prepared statement usage. Some configurations require enabling **`useCursorFetch`**, using server-prepared statements, and setting a positive fetch size; older streaming modes use different triggers.

Read the driver documentation for the **exact version in production**, then measure heap and batch reception. **Never treat `setFetchSize(500)` alone as proof MySQL is not loading the whole ResultSet into RAM.** Do not put tricks like special negative values into portable JDBC code unless you explicitly accept driver lock-in and test thoroughly.

### 5.3. Oracle, SQL Server, and other DBMSs

Drivers may offer row prefetching, adaptive buffering, server cursors, or vendor-specific network settings. `fetchSize` may interact with driver defaults or proprietary hints.

For **LOBs**, some drivers handle sizes and streaming differently from ordinary rows. Never transfer a performance conclusion from PostgreSQL to Oracle/SQL Server or MySQL solely because both call `PreparedStatement.setFetchSize()`.

### Feature verification matrix

| Question | How to verify |
|---|---|
| Does the driver accept `setFetchSize(n)`? | Test the API; handle `SQLException` or `SQLFeatureNotSupportedException`. |
| Is the configured value retained? | `getFetchSize()`, though it only confirms the hint. |
| Does the driver use cursors/streaming? | Driver docs, authorized trace/network captures, heap profiling, and large-data experiments. |
| Must auto-commit be disabled? | Driver version docs and testing both modes. |
| Are locks or snapshots held long? | Monitor transactions, locks, MVCC, and connection hold time on the DBMS. |
| Does raising fetch size improve throughput? | Benchmark identical SQL, data, load, and network; measure time-to-first-row/total. |

## 6. Complete example: sequential ResultSet reading with PreparedStatement

Suppose `event_log` stores business event logs:

```sql
CREATE TABLE event_log (
    event_id BIGINT PRIMARY KEY,
    occurred_at TIMESTAMP NOT NULL,
    event_type VARCHAR(40) NOT NULL,
    payload VARCHAR(2000)
);

CREATE INDEX idx_event_log_time_id
    ON event_log (occurred_at, event_id);
```

DDL syntax and `TIMESTAMP` semantics may vary by DBMS; do not execute this script in production without reviewing the schema. The index illustrates alignment with the time filter and ordering, though execution plans still require verification on real data.

The code template below:

- Borrows a connection from `DataSource`.
- Uses `PreparedStatement` with `?` placeholders to avoid concatenating values into SQL.
- Sets `fetchSize` on the statement **before `executeQuery()`**.
- Selects `TYPE_FORWARD_ONLY` and `CONCUR_READ_ONLY`.
- Iterates row by row, **never holding all results in a List**.
- Disables auto-commit to test server-side cursor behavior on drivers requiring a transaction, while **explicitly ending the transaction** before returning the connection.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.Objects;
import java.util.function.Consumer;
import javax.sql.DataSource;

public final class EventReader {
    private EventReader() {
    }

    public static final class EventRow {
        public final long id;
        public final Instant occurredAt;
        public final String type;

        public EventRow(long id, Instant occurredAt, String type) {
            this.id = id;
            this.occurredAt = occurredAt;
            this.type = type;
        }
    }

    public static long streamSince(
            DataSource dataSource,
            Instant fromInclusive,
            int fetchSize,
            Consumer<EventRow> consumer
    ) throws SQLException {

        Objects.requireNonNull(dataSource, "dataSource");
        Objects.requireNonNull(fromInclusive, "fromInclusive");
        Objects.requireNonNull(consumer, "consumer");

        if (fetchSize <= 0) {
            throw new IllegalArgumentException(
                    "This example requires a positive fetchSize");
        }

        String sql = "SELECT event_id, occurred_at, event_type "
                + "FROM event_log WHERE occurred_at >= ? "
                + "ORDER BY occurred_at, event_id";

        try (Connection connection = dataSource.getConnection()) {
            // Useful when testing server-side cursors on some drivers,
            // especially PostgreSQL JDBC; not a universal requirement.
            connection.setAutoCommit(false);

            try {
                long rowCount = 0;

                try (PreparedStatement ps = connection.prepareStatement(
                        sql,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {

                    ps.setFetchSize(fetchSize);
                    ps.setTimestamp(1, Timestamp.from(fromInclusive));

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            Timestamp occurred = rs.getTimestamp("occurred_at");

                            EventRow row = new EventRow(
                                    rs.getLong("event_id"),
                                    occurred.toInstant(),
                                    rs.getString("event_type")
                            );

                            // Consumer should process quickly and not retain every row.
                            consumer.accept(row);
                            rowCount++;
                        }
                    }
                }

                // End the read-only transaction before returning Connection.
                connection.commit();
                return rowCount;

            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

How to call it:

```java
long scanned = EventReader.streamSince(
        dataSource,
        java.time.Instant.parse("2026-01-01T00:00:00Z"),
        500,
        row -> {
            // Process only what is needed for each row.
            // Avoid accumulating every row in memory.
            System.out.println(row.id + " " + row.type);
        }
);
System.out.println("Rows scanned: " + scanned);
```

**Notes on the example:** `TIMESTAMP` does not imply UTC semantics across every DBMS. When absolute instants matter, pick the column type, session time zone, and JDBC mapping suited to your DBMS; using `Instant`/`Timestamp` here only illustrates the query flow. `occurred_at` is declared `NOT NULL`, so `getTimestamp(...)` is expected to be non-null. If the consumer performs slow I/O, the connection stays held longer; in that case, consider a checkpointed export architecture or a bounded-capacity pipeline.

### Why disable auto-commit for a SELECT-only query?

With PostgreSQL JDBC, server cursors typically require an open transaction while fetching batches. Yet if a job runs for 30 minutes, a long read transaction has costs: holding snapshots, impeding MVCC vacuum/cleanup in some DBMSs, occupying a pool connection, and increasing server resource usage.

Therefore, **do not toggle auto-commit off mechanically for every query**. Verify whether the driver needs it, and weigh streaming one large ResultSet against splitting work into **multiple pages ordered by a stable key**. When wrapped by an external transaction manager/framework, never manually commit a transaction owned by the manager.

### Ensure the Consumer does not "hold everything"

Even though the loop instantiates one `EventRow` at a time, if the consumer is:

```java
List<EventReader.EventRow> allEvents = new ArrayList<>();
row -> allEvents.add(row);
```

then memory still grows with the entire row count. That lambda pattern illustrates the pitfall rather than two consecutive statements meant to sit verbatim in one Java block. If you must buffer rows to process in groups, bound the queue/batch size and release each chunk after use.

## 7. Setting fetchSize on Statement or ResultSet?

Two APIs exist:

```java
ps.setFetchSize(500);  // Hint on Statement, before executeQuery().
```

And after obtaining the result:

```java
try (ResultSet rs = ps.executeQuery()) {
    rs.setFetchSize(500); // Hint on ResultSet if supported by the driver.
    System.out.println(rs.getFetchSize());
    // Iterate results...
}
```

`Statement.setFetchSize(int)` is usually the convenient place to configure all `ResultSet`s created by that statement; `ResultSet.setFetchSize(int)` adjusts the hint directly on a specific result. Do not assume changing `fetchSize` mid-iteration immediately alters the wire protocol of an already-open cursor. The driver may have pre-buffered data or lack dynamic reconfiguration support.

`getFetchSize()` on `Statement` or `ResultSet` checks the hint state, **not the actual number of rows received per network trip**.

### `fetchSize = 0` and negative values

Under JDBC, `setFetchSize(0)` typically means **let the driver decide** the fetch size. It is not a request to "read 0 rows." For standard `setFetchSize(n)`, `n` must be non-negative; negative values violate the standard contract and can throw `SQLException`.

Some drivers have proprietary modes using special values to enable streaming, which is **vendor-specific**, not portable JDBC. This guide favors positive values and verifying actual driver behavior.

### Is `setFetchDirection` related?

`setFetchDirection(ResultSet.FETCH_FORWARD)` is a hint about fetch direction, not size. When reading large result sets, `TYPE_FORWARD_ONLY` and `FETCH_FORWARD` generally fit better than backward-scrollable cursors, though the driver remains free to handle the hint based on support.

```java
ps.setFetchDirection(ResultSet.FETCH_FORWARD);
ps.setFetchSize(500);
```

Never treat setting `FETCH_FORWARD` as proof that streaming is enabled. Check driver documentation and benchmark to verify.

## 8. For BLOB/CLOB or very large payloads, is reducing fetchSize enough?

No. A single row carrying a multi-tens-of-megabytes `BLOB` can exceed the entire buffer budget an application wants, even with `fetchSize = 1`. For large columns, combine:

1. **Lean projection:** `SELECT` only the columns actually needed. If you only need ID and status, omit the payload column.
2. **Stream column data:** use `ResultSet.getBinaryStream(...)` or `getCharacterStream(...)` when supported by the driver to process content linearly.
3. **Avoid holding everything in RAM:** avoid `rs.getBytes(...)` and `rs.getString(...)` on huge columns when heap budget is a concern.
4. **Limit concurrency:** many concurrent requests reading LOBs can cause heavy memory pressure and bandwidth usage even with small fetch sizes.
5. **Measure the actual driver:** LOB streaming and row streaming are not necessarily the same mechanism.

Example reading only a binary column from the current row:

```java
// rs is positioned on the current row; content_data is an appropriate BLOB/bytea column.
try (java.io.InputStream input =
             rs.getBinaryStream("content_data")) {

    if (input != null) {
        byte[] buffer = new byte[8192];
        int n;
        while ((n = input.read(buffer)) != -1) {
            // Send buffer[0..n) to a streaming sink.
            // Do not accumulate all bytes in a List or ByteArrayOutputStream.
        }
    }
}
```

This snippet is a **code fragment** inside a method declaring or handling `IOException` and `SQLException`. Read the stream while `ResultSet/Connection` remain open and close it before advancing to the next row. Never return a cursor-backed `InputStream` outside a DAO that is about to close its connection.

## 9. fetchSize does not replace keyset pagination

With millions of records, a single `ResultSet` can hold a connection and transaction for a long time. When the workload supports **chunking**, you can read SQL pages sequentially:

```sql
-- Example dialect supporting LIMIT ? (PostgreSQL/MySQL and certain DBMSs).
SELECT event_id, occurred_at, event_type
FROM event_log
WHERE event_id > ?
ORDER BY event_id
LIMIT ?;
```

The application saves `last_seen_id` after processing a page successfully, then queries the next page. This is a form of **keyset pagination** and differs from `fetchSize`:

| Characteristic | Single ResultSet + fetchSize | Pagination by stable key |
|---|---|---|
| Rows per SQL statement | Potentially the entire result set. | Bounded by the SQL page limit. |
| Connection lifecycle | Usually held open across the scan. | Can borrow/return between pages. |
| Resume on error | Hard if relying solely on cursor position. | Easier to persist a processed-key checkpoint. |
| Cross-scan consistency | Can share a snapshot per transaction/isolation. | Each page may observe a different DB state. |
| Performance | Can be very fast with streaming driver and network. | Adds SQL queries; requires indexes and checkpoint management. |

**Do not assume** keyset pagination automatically guarantees a consistent snapshot of the whole dataset. Under concurrent writes, new rows with keys lower than the checkpoint may be missed, while new rows with higher keys may appear mid-scan depending on business rules. For "as of" point-in-time results, choose watermarks, immutable keys, isolation, or DBMS-supported snapshots.

`LIMIT ?` syntax is not portable across all DBMSs; SQL Server, Oracle, and others use different row-limiting syntax. Increasing `event_id` order also does not automatically equal business `occurred_at` order. Pick the pagination key according to real goals.

### When should you prefer pagination over streaming?

Consider pagination when:

- Jobs may run for hours and need restartability from checkpoints.
- Pool connection hold times must be bounded.
- Each group of rows must be sent to another service with high latency.
- You need to avoid holding a long read transaction on an MVCC DBMS.
- Work must be partitioned across multiple workers by key range or time window.

Conversely, if you need to scan a large snapshot quickly in an environment supporting cursors, a streaming `ResultSet` can outperform many paginated queries. Benchmark both approaches on real data.

## 10. Fetch size and transactions, locks, and timeouts

### Read transactions have costs

For the driver to maintain a server-side cursor, an open transaction may be needed until the `ResultSet` is exhausted. During that time:

- A connection from the pool stays borrowed, unavailable to other requests.
- The DBMS may retain snapshots, cursors, and session resources.
- Under certain isolation levels/query types, locks may be held longer.
- If the app processes each row slowly, transaction hold time grows significantly.

Hence, finish reading promptly, close `ResultSet`/`PreparedStatement`, and commit/rollback before returning `Connection`. **`setFetchSize` does not release the connection** once a batch has been fetched.

### Does query timeout bound the entire read process?

Do not assume so. `Statement.setQueryTimeout(seconds)` targets statement execution time per driver support; time spent in `ResultSet.next()` fetching later batches or Java CPU processing may or may not be covered depending on implementation. An application can spend many minutes iterating and processing results even though `executeQuery()` returned quickly.

If you need a total job time limit, enforce an application-level deadline, trigger cancellation explicitly (`Statement.cancel()` where supported), end the transaction, and use checkpoints for recovery. Coordinate with connection pool and DBMS timeouts rather than relying on `queryTimeout` alone.

### Do not confuse fetchSize with isolation level

`setFetchSize(...)` **does not alter** `READ_COMMITTED`, `REPEATABLE_READ`, or `SERIALIZABLE`. Isolation level governs which concurrent changes are visible and how conflicts are handled; fetch size primarily hints how data is transferred.

If an entire scan needs a consistent snapshot, configure transactions/isolation suited to your DBMS. Do not deduce from fetch size that rows were "captured" at the same instant.

## 11. How to benchmark fetchSize for reliable conclusions

A good experiment holds **other variables nearly constant** to isolate the impact of fetch size.

### Step 1: define the workload

Pick a representative production query with realistic row counts, row widths, and filters. Record:

- Average and maximum row counts to process.
- Average, p95/p99 row size; presence of large LOB/JSON/XML columns.
- Network RTT and bandwidth between application and DBMS.
- Concurrency level: how many scans run simultaneously.
- DBMS-side SQL timing, index usage, sort/join volume.

### Step 2: test a set of values

For example, test `fetchSize` values of **100, 500, 1,000, 2,000, and 5,000**. Smaller or larger values may make sense for unusual rows. Include the **driver default (`0`)** group as a baseline if the driver allows it.

Keep SQL, parameters, dataset, isolation, driver settings, and concurrency identical. If the first run warms disk/cache, warm up first and repeat runs to reduce noise.

### Step 3: measure more than one metric

| Metric | Why measure it? |
|---|---|
| Time to first row | Evaluates startup latency / real streaming. |
| Time to drain all rows | Measures full-scan throughput. |
| Rows processed | Confirms runs covered identical volume without silently dropping rows. |
| Heap peak, GC pause | Detects excessive driver buffering or object churn. |
| Connection hold time | Evaluates impact on the pool and other requests. |
| DBMS-side query time | Separates slow SQL from slow network/fetch. |
| Bytes transferred and network RTT | Identifies data-transfer bottlenecks. |
| Timeouts, lock waits, and OOMs | Evaluates stability, not just average speed. |

`Statement.getFetchSize()` does not report actual round trips; measure those with authorized driver, DBMS, or network monitoring tools. Do not rely on the getter echoing your number to claim streaming is active.

### Step 4: balance throughput against resource cost

Never pick a setting solely because it finished fastest in a **single** run. If `fetchSize = 5,000` is 3% faster while multiplying peak memory, under concurrent load it can destabilize the system. A sensible setting is a **balance** across latency, memory, throughput, pool saturation, and reliability.

```mermaid
flowchart TD
    A["Know row count, row width, network, and SLA"] --> B["Verify driver streaming/cursor support"]
    B --> C["Pick default + multiple fetchSize candidates"]
    C --> D["Measure first row, total time, heap, GC, hold time"]
    D --> E{"Significant improvement?"}
    E -->|No| F["Keep default or simpler setup"]
    E -->|Yes| G{"Memory and transactions safe?"}
    G -->|Yes| H["Adopt config and monitor production"]
    G -->|No| I["Lower fetchSize or switch to pagination"]
```

### Minimal timing template in Java

```java
// Example placed inside JDBC scope where ps and rs are created.
long started = System.nanoTime();

try (ResultSet rs = ps.executeQuery()) {
    long firstRowNs = -1;
    long rows = 0;

    while (rs.next()) {
        if (rows == 0) {
            firstRowNs = System.nanoTime() - started;
        }

        // Read and process only the required columns.
        rs.getLong(1);
        rows++;
    }

    long totalNs = System.nanoTime() - started;
    System.out.println("rows=" + rows);
    System.out.println("firstRowMs="
            + (firstRowNs < 0 ? "none" : firstRowNs / 1_000_000.0));
    System.out.println("totalMs=" + totalNs / 1_000_000.0);
}
```

This is a minimal application-level measurement; it does not isolate server time, network time, GC, and business processing time. For an empty `ResultSet`, `firstRowNs` stays `-1` and the snippet prints `none`. For rigorous comparisons, repeat multiple runs, use identical processors, and control actual rows read.

## 12. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking `setFetchSize(100)` returns only 100 rows | Still processes the full SQL result, potentially millions of rows. | Use SQL pagination or `setMaxRows` when capping total rows. |
| Thinking `fetchSize` is measured in bytes | Misjudges buffer memory on very wide rows. | Estimate using row count times per-row size. |
| Setting a huge `fetchSize` because "fewer network trips are better" | Can trigger heap pressure, higher first-batch latency, or network spikes. | Benchmark across multiple sizes and concurrency levels. |
| Setting `setFetchSize(500)` and assuming every driver streams | Driver may ignore the hint or buffer the entire result. | Verify per DBMS/driver, transaction, and cursor configuration. |
| Keeping `autoCommit=true` while expecting PostgreSQL server-side cursors | Driver may load the full result. | Check PostgreSQL JDBC prerequisites and test `autoCommit=false` when suitable. |
| Adding every row into an `ArrayList` | Memory still scales with total rows despite small fetch size. | Process linearly or in size-bounded chunks. |
| Unconditionally reading large BLOBs with `getBytes()` | Single value can be huge, blowing the RAM budget. | Project only needed columns; stream LOBs if driver supports it. |
| Leaving a transaction open across tasks with many HTTP calls | Occupies connections, retains snapshots/locks long. | Decouple work, use checkpoints, or process downstream in bounded chunks. |
| Treating `setFetchSize` as SQL optimization | Cannot fix poor sorts/joins/indexes or bad query plans. | Inspect execution plans, projections, and predicates first. |
| Timing only `executeQuery()` | Some drivers return fast and fetch slowly inside `next()`. | Measure time-to-first-row and total iteration time. |
| Assuming `getFetchSize()` tells the network batch count | Getter only echoes the hint, not wire protocol behavior. | Use appropriate profilers/driver traces. |
| Setting negative fetchSize as a universal DB "trick" | Violates portable JDBC contract, may throw `SQLException`. | Use proprietary behavior only when driver docs allow and after thorough testing. |
| Leaving a large ResultSet unclosed on error | Leaks cursors, connections, memory, exhausting the pool. | Use try-with-resources and proper commit/rollback. |
| Believing fetchSize guarantees a consistent snapshot | Visible data still depends on isolation and transactions. | Design isolation, keyset, and watermarks per requirements. |

## 13. Step-by-step practice

Run practice exercises against a **test database**, sufficiently large dataset, and the exact driver intended for deployment. Never run multi-million-row scans against production databases without authorization.

### Exercise 1 — Vary fetchSize, keep SQL fixed

1. Create `event_log` and populate enough rows so the query returns at least tens of thousands of rows.
2. Run a `SELECT` with identical predicates and `ORDER BY` using `fetchSize=0` (driver default), then 100, 500, 1,000, and 5,000.
3. Count rows via `rs.next()`; counts must match when data is static and each scan succeeds.
4. Measure time-to-first-row, total time, heap usage, and connection hold time.
5. Explain why the fastest value depends on network and row width.

### Exercise 2 — Narrow vs. wide rows

Compare:

```sql
-- Narrow rows:
SELECT event_id, event_type
FROM event_log
ORDER BY event_id;

-- Wider rows:
SELECT event_id, event_type, payload
FROM event_log
ORDER BY event_id;
```

With the same fetch size, observe peak memory and bytes transferred. Never assume the driver allocates a buffer equal to exact `fetchSize × row size`; that is only an approximation.

### Exercise 3 — Impact of network latency

If your test environment allows simulated network latency, repeat the benchmark under low RTT and high RTT. Observe whether larger fetch sizes improve total runtime. If the driver does not actually fetch in batches, RTT changes may behave differently; that signals a need to re-examine the driver mechanism.

### Exercise 4 — Verify streaming per driver

1. Record JDBC driver and DBMS versions.
2. Read corresponding documentation on fetch size, server-side cursors, and auto-commit.
3. On PostgreSQL JDBC, compare `autoCommit=true` and `autoCommit=false` when cursor prerequisites are met.
4. On MySQL Connector/J, test cursor-fetching configuration per docs and compare heap/latency.
5. Never treat one driver's behavior as an absolute rule for another driver.

### Exercise 5 — Consumer accumulating everything into a List

Use `EventReader.streamSince(...)` with a consumer appending every `EventRow` into an `ArrayList`. Measure heap and explain why `fetchSize=100` fails to keep memory flat across millions of rows. Fix the consumer to write sequentially or retain bounded batches.

### Exercise 6 — Streaming vs. keyset pagination

Read the same immutable dataset in two ways:

- One ResultSet using a chosen fetch size.
- Multiple paginated `SELECT` statements over stable `event_id`.

Compare throughput, connection hold time, repeated SQL cost, and checkpoint resumability. Then test under concurrent mutations, identifying snapshot/watermark issues rather than claiming both always return identical row sets.

### Exercise 7 — Resources on failure

Make `Consumer<EventRow>` intentionally throw an exception after several rows. Verify `ResultSet`, `PreparedStatement`, and `Connection` are all closed, the `catch` branch attempts to rollback the read transaction, and active pool count returns to baseline after the method exits.

## 14. Self-check questions

**1. Does `Statement.setFetchSize(500)` cause SQL to return only 500 rows?**

No. It hints batch fetch size; the result set is still determined by the SQL query and any result-limiting clauses.

**2. Why can fetchSize 5,000 work well for small rows yet badly for rows with large LOBs?**

Because the volume of data the driver may hold/receive per batch grows with row width. A 5,000-row batch carrying large payloads can cause severe heap and network pressure.

**3. Does `getFetchSize() == 500` prove the driver fetched in 500-row batches?**

No. The getter reports the API-level hint, not actual network round trips or buffering mechanics.

**4. Why might setting fetchSize alone not enable streaming in PostgreSQL JDBC?**

Because server-side cursors typically also require an open transaction (`autoCommit=false`), a forward-only ResultSet, and other driver conditions.

**5. When should keyset pagination be preferred over one large ResultSet?**

When you need checkpoints/resume, bounded connection borrow times, independent chunk processing, or to avoid overly long read transactions; you must accept multi-query overhead and design for data consistency.

**6. If JDBC only fetches 100 rows per batch, why can the application still hit OOM?**

Because the application may accumulate rows in a `List`, single rows may contain huge LOBs, many requests may run concurrently, or the driver may buffer differently.

**7. Why measure both time-to-first-row and total read time?**

Because drivers may pre-buffer or fetch incrementally: first-row latency and total read duration expose two distinct trade-offs.

**8. Does `fetchSize` alter isolation level, timeout, or transaction semantics?**

No. It is a row-fetching hint; isolation, timeouts, and transactions belong to separate APIs/mechanisms, though they can affect overall performance.

## 15. Production checklist

- Confirmed whether the application **needs all rows** or only a SQL page?
- Known total row count, average and p95/p99 row sizes, and any large LOB/JSON/XML columns?
- Does the actual driver support **streaming/server cursors** or buffer the whole result? Are special properties or `autoCommit=false` needed?
- Is `setFetchSize(n)` set on the right `Statement/PreparedStatement` **before `executeQuery()`**, without treating it as a max row cap?
- Tested driver default plus several reasonable positive values, measuring first-row latency, total time, heap/GC, network, and connection hold time?
- For large ResultSets, does code process **row by row** or in size-bounded chunks rather than building a `List` holding everything?
- Is SQL optimized for projection, indexes, filters, and `ORDER BY`, avoiding transferring unused columns?
- If a transaction stays open during fetching, are transaction hold duration, snapshot impact, and pool resources under control?
- Are `try-with-resources` used to close `ResultSet`, `PreparedStatement`, `Connection` and end transactions per application ownership?
- If the job must restart after failure, have keyset pagination, checkpoints, watermarks/idempotency, and consistency under mutations been addressed?
- Have performance assumptions been verified on the exact **DBMS, driver, network, and workload** to be deployed?

**Takeaway:** `fetchSize` is a **hint on how many rows to fetch per batch**, not a row cap and not a streaming guarantee. Picking the right value depends on **row width, total volume, RTT/bandwidth, memory, latency targets, transaction hold time, and driver mechanics**. Start from SQL and real data needs, verify driver capabilities, test multiple values, measure impact, and retain only configurations that demonstrate clear benefits under the application's operating conditions.
