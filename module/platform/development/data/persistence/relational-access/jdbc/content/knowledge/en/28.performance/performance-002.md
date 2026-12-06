# Distinguishing SQL, Network, Driver, and Java Code Bottlenecks in JDBC

In the **Performance** chapter, optimizing database access in JDBC should not begin by guessing a larger connection pool size or adding `setFetchSize(1000)`. An API with an 800 ms response time might be slow because SQL scans millions of rows, waits on locks, traverses a high-latency network, exchanges data across many driver round-trips, or spends CPU in Java decoding and transforming returned rows. Those causes require **different evidence** and different fixes.

For instance, the same `SELECT` query might report 20 ms on database monitoring while the Java method takes 600 ms. You cannot immediately blame a slow driver: the application could be waiting for a connection from the pool, transferring megabytes over the network, triggering extra fetch round-trips inside `ResultSet.next()`, or parsing JSON on every row. Conversely, a fast `executeQuery()` does not prove the query is fast: some drivers begin returning control before all rows are read.

This lesson shows how to split timing across the phases of `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`, correlate it with database and network metrics, and design experiments that distinguish **SQL – network – driver – Java code bottlenecks**. The examples use parameterized SQL and standard JDBC; exact fetch, cursor, timeout, and caching behavior still depend on the driver and DB.

## 1. What Does a JDBC Request Actually Go Through?

Simplified flow:

```text
HTTP / Job
    |
    | Java: validate input, business logic
    v
DataSource.getConnection()    <--- pool wait, create/validate connection if needed
    |
    v
Connection.prepareStatement() <--- Java object / driver operations
    |
    v
bind parameters + executeQuery()
    |
    +----> Driver: encode parameters, protocol, TLS, send SQL
    |          |
    |          +----> Network: latency, bandwidth, retransmits
    |                         |
    |                         +----> DB: parse/plan/execute, read data,
    |                                   filter/sort/join, lock waits, produce results
    |                         |
    |          <--------------+
    v
ResultSet.next()/getXxx()     <--- may fetch more over network, decode types
    |
    v
Java: map DTOs, parse JSON, compute, build response
    |
    v
ResultSet/Statement/Connection.close()
    |
    v
Pool reclaims connection, response is sent to client
```

The actual execution path is not necessarily strictly sequential: a driver may prepare statements on the server earlier or later, fetch part of the result during `executeQuery()`, buffer everything, or fetch lazily during `next()`. Consequently, every duration measured on the Java side is usually a **composite** of several components.

It can be roughly decomposed as:

\[
T_{\mathrm{JDBC}} \approx T_{\mathrm{borrow}} + T_{\mathrm{prepare/bind}} +
T_{\mathrm{execute\_return}} + T_{\mathrm{consume}} + T_{\mathrm{cleanup}}
\]

This is a way to **partition measured time**, not a formula that isolates pure SQL, network, and driver time. For example, both `T_execute_return` and `T_consume` can include DB execution, network exchanges, and driver data conversion.

## 2. Symptom Matrix: Which Layer Should You Suspect?

| Observation | Hypothesis to Test | Additional Evidence Needed |
| --- | --- | --- |
| Database reports slow query, many rows scanned/sorted | SQL, indexes, or query statistics/plan | `EXPLAIN`, actual rows, buffer/I/O, DB duration |
| SQL waits on locks despite low DB CPU | Lock/transaction contention | Wait events, blocking sessions, transaction age |
| `getConnection()` slow, pool has many waiters | Pool exhausted, connections held too long, or slow DB connect | Active/idle/pending, acquisition time, hold time |
| DB query fast but remote app slow | Network latency or number of round-trips | RTT, request/fetch count, byte count, same-region comparison |
| `executeQuery()` fast, `rs.next()` loop slow | Multi-batch fetch, wide rows, driver, or mapping | `next/getXxx` duration, row count, bytes, CPU/allocations |
| Slow reading `getObject()`/`getString()` on special SQL types | Driver type conversion, character encoding, large values | Column types, profiler, testing matching getters |
| High Java CPU/GC while DB is idle | DTO mapping, JSON parsing, logic, or excessive allocation | CPU profiler, allocation profile, GC logs |
| Single request issues many small SQL statements | N+1 pattern or DB calls inside a loop | SQL count/request, trace, network round-trips |
| First run slow, subsequent runs fast | Connection startup, caches, JIT, page cache, server prepare | Controlled cold/warm measurements |

**A single symptom is not enough to conclude.** For example, slow `ResultSet.next()` does not prove Java is slow: the driver may be waiting for the next batch of rows from the DB. Likewise, faster execution after raising `fetchSize` does not prove the DB engine was slow; it may simply have reduced network round-trips.

## 3. Measuring the Right Milestones of a JDBC Operation

At minimum, record:

1. **Connection borrow time:** before/after `DataSource.getConnection()`; includes pool waiting and sometimes physical connection validation or creation.
2. **Prepare and bind time:** `prepareStatement`, `setLong`, `setString`, statement configuration; do not assume this equals server-side SQL parse time.
3. **Time until `executeQuery()` returns:** may contain only part of execution and part of the data.
4. **Result iteration and reading time:** `next()`, `getXxx()`, any additional fetches, and Java mapping/transformation.
5. **Resource cleanup time:** closing cursor, statement, logical connection, and returning it to the pool; may involve I/O depending on the driver.
6. **Non-JDBC processing time:** HTTP response serialization, calling other services, CPU/I/O work; do not mistakenly add this to "SQL time".

Use `System.nanoTime()` for **elapsed intervals**. `System.currentTimeMillis()` is suited for calendar timestamps, not the best choice for latency deltas because the system clock can be adjusted.

### Java Example: Measuring 5 Stages Without Retaining All Results on the Heap

Suppose table `product(id, tenant_id, title)` exists and the DB supports `LIMIT ?` syntax (such as PostgreSQL/MySQL/SQLite with their respective drivers). The method below measures a paged query, counting and reading columns rather than collecting every row into a large list:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;

public final class JdbcQueryProbe {
    private final DataSource dataSource;

    public JdbcQueryProbe(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record ProbeResult(
            long acquireMs,
            long prepareAndBindMs,
            long executeReturnMs,
            long consumeMs,
            long closeMs,
            int rows,
            long titleCharacters) {}

    private static long millis(long nanos) {
        return TimeUnit.NANOSECONDS.toMillis(nanos);
    }

    public ProbeResult measure(long tenantId, long afterId, int pageSize)
            throws SQLException {
        if (pageSize < 1 || pageSize > 1000) {
            throw new IllegalArgumentException("pageSize must be in [1,1000]");
        }

        String sql = """
                SELECT id, title
                FROM product
                WHERE tenant_id = ? AND id > ?
                ORDER BY id
                LIMIT ?
                """;

        long t0 = System.nanoTime();
        long acquiredAt;
        long preparedAt;
        long executeReturnedAt;
        long consumedAt;
        int count = 0;
        long characters = 0L;

        try (Connection connection = dataSource.getConnection()) {
            acquiredAt = System.nanoTime();

            try (PreparedStatement ps = connection.prepareStatement(sql)) {
                ps.setLong(1, tenantId);
                ps.setLong(2, afterId);
                ps.setInt(3, pageSize);

                ps.setFetchSize(200);   // Hint; does not guarantee 200 rows/fetch.
                ps.setQueryTimeout(15); // Seconds; support depends on driver.
                preparedAt = System.nanoTime();

                try (ResultSet rs = ps.executeQuery()) {
                    executeReturnedAt = System.nanoTime();

                    while (rs.next()) {
                        rs.getLong("id");
                        String title = rs.getString("title");
                        if (title != null) {
                            characters += title.length();
                        }
                        count++;
                    }
                    consumedAt = System.nanoTime();
                }
            }
        }

        long closedAt = System.nanoTime();
        return new ProbeResult(
                millis(acquiredAt - t0),
                millis(preparedAt - acquiredAt),
                millis(executeReturnedAt - preparedAt),
                millis(consumedAt - executeReturnedAt),
                millis(closedAt - consumedAt),
                count,
                characters);
    }
}
```

`try-with-resources` ensures resources are closed on both success **and exception paths**. If the operation throws `SQLException`, this example propagates the error to the caller; observability systems should include a branch to record **per-stage failure** metrics rather than measuring only successful requests. The method takes `afterId` for keyset pagination, preventing deep-offset costs from obscuring driver/network analysis.

**How to read the output:** `executeReturnMs` spans from after bind/configuration until `executeQuery()` returns; `consumeMs` includes cursor reading, type conversions, potentially multiple network round-trips, and Java processing. `closeMs` covers closing `ResultSet`, `PreparedStatement`, and `Connection`. Because integer milliseconds are used, very short stages may display as `0`; when finer resolution is needed, store nanoseconds or microseconds in metrics.

If another DB does not support `LIMIT ?`, substitute the appropriate pagination syntax and verify the query plan. Both `setFetchSize(200)` and `setQueryTimeout(15)` may be treated by the driver as hints/capabilities depending on the environment; they **do not** guarantee the query always aborts after exactly 15 seconds or fetches exactly 200 rows at a time.

## 4. SQL Bottlenecks: Query Plans, I/O, and Lock Waits

If DB-side measurements show server execution takes most of the time, inspect the SQL before optimizing Java.

### Observing Accurately on the Database Side

- **Execution plan:** `EXPLAIN` or its equivalent reveals whether the DB scans the table, uses an index, sorts, joins, or materializes intermediate results.
- **Plan with runtime statistics:** some DBs offer `EXPLAIN ANALYZE`, actual rows, loop counts, per-node timings, and buffer statistics. **Caution:** `EXPLAIN ANALYZE` may actually execute the statement; never run it carelessly on `UPDATE`/`DELETE` against production data.
- **Statistics:** cardinality, selectivity, histograms, and statistics freshness can alter plan selection.
- **Locks and transactions:** a query can appear "slow" because it is waiting on another transaction, not because of heavy SQL computation.
- **DB resources:** CPU, disk I/O, buffer-cache hits/misses, sort/hash memory, and transaction/log pressure.

Example query filtering by tenant and ordered by key:

```sql
SELECT id, title
FROM product
WHERE tenant_id = ?
  AND id > ?
ORDER BY id
LIMIT ?;

-- Reference index for DBMSs supporting this syntax:
CREATE INDEX idx_product_tenant_id
    ON product (tenant_id, id);
```

An index on `(tenant_id, id)` can help locate rows within a tenant in `id` order, but does not guarantee the DB will choose it across all data sizes and distributions. Before and after creating or changing an index, inspect the actual plan and the write overhead introduced by the index.

### Common Slow SQL Patterns

| Pattern | Symptom | Direction to Address |
| --- | --- | --- |
| `SELECT *` in a list needing only 2–3 columns | Large row size, many bytes transferred | Select only required columns |
| Filtering on a column without a suitable index | Many rows scanned, high I/O | Evaluate index based on predicates and ordering |
| Large `ORDER BY`/`GROUP BY` | Sort/hash consumes DB CPU and memory | Reduce row count, optimize indexes/query |
| `LIKE '%keyword%'` or expressions wrapping columns | Hard for standard B-tree indexes to support | Review DB-appropriate search mechanisms/indexes |
| Joins multiplying intermediate rows | Larger `ResultSet` than expected | Check cardinality, join keys, column selection, and predicates |
| Frequent updates to the same rows | Lock waits, deadlocks/serialization failures | Shorten transactions, keep lock ordering consistent |
| Very deep `OFFSET` pagination | Must skip large numbers of rows | Consider keyset pagination |

**Measuring server time is not measuring full response time.** A query that executes quickly on the DB yet returns 500 MB of data can still take several seconds to transfer and map in Java.

## 5. Network Bottlenecks: Round-Trips, Bandwidth, and Payload

Network cost has two distinct components to observe separately:

1. **Per-exchange latency** (*round-trip time*, RTT): when the application queries the DB repeatedly, each exchange may incur a share of network latency.
2. **Data volume:** wide rows, many columns, or millions of records take time to transfer even when RTT is low.

Suppose an operation issues 100 separate `SELECT` statements and RTT between app and DB is 10 ms. Sequential exchanges alone can contribute significantly; however, **you cannot treat `100 × 10 ms` as a guaranteed actual duration**, because drivers/protocols may batch or pipeline some exchanges and the SQL/server may overlap work. You must observe actual request counts and network timings in your environment.

### Signs Pointing Toward the Network

- With identical SQL and data, an application co-located near the DB runs markedly faster than one in another geographic region.
- The DB reports low execution time, yet Java takes long to exhaust the `ResultSet` while neither Java CPU nor DB CPU is saturated.
- Reducing returned columns or rows significantly improves latency even when the SQL plan barely changes.
- Changing fetch size or cursor mechanics alters round-trip counts and total latency.
- Packet loss/retransmits, bandwidth throttling, or slow TLS/connection handshakes occur when opening new connections.

**Caution:** Slow reading in Java can stretch the time the DB spends sending results (*backpressure*), so looking solely at DB charts can mislead you. Combine network metrics, DB timings, row counts, and driver/app profiling.

### Reduce Round-Trips Before Growing the Pool

N+1 example: fetching 100 orders, then running `SELECT customer_name FROM customer WHERE id = ?` for each order. That can mean 101 DB calls. In some use cases, a `JOIN` or a batch query by key set cuts round-trips:

```sql
-- One query can replace multiple sequential lookups:
SELECT o.id, o.total_amount, c.name
FROM orders o
JOIN customer c ON c.id = o.customer_id
WHERE o.tenant_id = ? AND o.id > ?
ORDER BY o.id
LIMIT ?;
```

Still check join cardinality: a one-to-many join can multiply rows and inflate payload size. Measure actual results instead of assuming "fewer SQL statements" is always better.

## 6. JDBC Driver Bottlenecks: Fetching, Type Encoding, and Buffering

The driver translates `PreparedStatement`, Java parameters, and SQL results into the DB protocol. When suspecting the driver, investigate its **specific behavior** instead of assuming all drivers behave identically.

### `setFetchSize(...)` Is Not `LIMIT`

`Statement.setFetchSize(int rows)` is a **hint** about how many rows the driver should fetch per round-trip when more rows are needed. It does not guarantee:

- That the driver always pulls exactly `rows` rows from the server.
- That the driver will not buffer the entire result set.
- That the SQL runs over only `rows` rows or caps the total rows returned.
- That every DB uses a server-side cursor whenever fetch size is set above 0.

```java
try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id, title FROM product WHERE tenant_id = ? ORDER BY id")) {
    ps.setLong(1, tenantId);
    ps.setFetchSize(200); // Driver hint, not a total row limit.

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            consumeRow(rs.getLong("id"), rs.getString("title"));
        }
    }
}
```

This snippet assumes `consumeRow(...)` is an application row-handling method. Some drivers (for instance, PostgreSQL JDBC cursor mode) require specific transaction and `ResultSet` type settings to actually fetch in batches; other drivers have dedicated connection/statement properties to enable streaming. **Do not copy one driver's configuration blindly to another driver.**

To retrieve 20 rows, prefer **`LIMIT` or the DB's SQL pagination syntax**; to read many rows with bounded memory and fewer round-trips, evaluate fetch size and streaming per driver.

### Statement Preparation and Caching

- `Connection.prepareStatement(sql)` may only allocate a Java object or may interact with server-side preparation, depending on the driver and configuration.
- Drivers/pools may cache prepared statements or server plans; this is not uniform standard JDBC behavior.
- When changing binding styles, `setObject`, `getObject`, JSON/UUID columns, timestamps, or LOBs, separate driver conversion cost from Java parsing/serialization cost.
- Enabling batch rewriting can alter the number of SQL round-trips and the semantics of generated keys/update counts; verify against the real DB and driver.
- Newer driver versions can improve performance, but can also alter protocol, fetch, timeout, or memory behavior; run regression tests before and after upgrading.

Do not conclude "the driver is slow" merely because a `getObject()` call takes time. If that call triggers fetching the next batch of rows, network/DB wait time may dominate. A CPU profiler and protocol-level tracing help separate them.

### Warning When Timing `executeQuery()`

If `executeQuery()` returns a `ResultSet` in 15 ms while the `while (rs.next())` loop takes another 500 ms, DB execution may still be continuing as result pages are fetched. To draw conclusions, compare server metrics, `execute` time, consume time, and total rows/bytes read together.

## 7. Java Code Bottlenecks: Mapping, Allocation, and GC

Once data arrives from the driver, an application typically turns each row into a DTO, parses JSON, converts timestamps, enforces permissions, runs business calculations, and puts items into a collection or response. When row counts are high, this part can consume substantial CPU and memory.

Example row-processing loop:

```java
while (rs.next()) {
    long id = rs.getLong("id");
    String title = rs.getString("title");

    // Object creation may be unnecessary if you only count or aggregate.
    ProductDto dto = new ProductDto(id, title);
    results.add(dto);
}
```

`ProductDto` and `results` are hypothetical class/collection references. If you only need aggregates, instantiating a DTO per row is not always worthwhile. If returning a page to an HTTP client, limit the page in SQL instead of building a million-element list.

### Signs Pointing to Java Code

- CPU profiler shows heavy time in JSON parsers, mappers, formatters, or business logic rather than socket reads.
- Allocation profiler reveals high creation of temporary objects, `byte[]`, `String`, or intermediate structures per row.
- GC pauses or GC frequency spike noticeably when returning large results.
- Switching from eager full mapping to streaming/incremental consumption lowers peak heap while DB time stays almost unchanged.
- On the same `ResultSet`, simply counting rows is dramatically faster than full parsing/transformation. **This test must still read the same volume of data**; avoid comparing two queries with different payloads and drawing wrong conclusions.

### Choose Appropriate Types and Bound Data

For money, `BigDecimal` preserves precision though parsing and arithmetic have cost; do not switch to `double` for speed if it breaks business accuracy. For BLOB/CLOB columns, use `getBinaryStream`/`getCharacterStream` when streaming large content while keeping the connection open throughout consumption. Do not call `getBytes` for hundred-megabyte files when you do not need the entire payload on the heap.

If Java CPU spends heavy time serializing the response, that may be a **bottleneck outside JDBC** even if the SQL query returned fast. Measure HTTP serialization and client transmission separately to avoid blaming the database.

## 8. Pools, Transactions, and Locks: Bottlenecks Before SQL Starts

A request spending 700 ms in `getConnection()` and only 20 ms in `executeQuery()` should not be "fixed" with a new index. Check:

| Situation | What to Measure/Inspect |
| --- | --- |
| Waiting for an idle connection | Pool active/idle/pending, acquisition time, connection timeouts |
| Connections held too long | Checkout/hold duration, borrow/return stack traces, open `ResultSet`/LOB resources |
| SQL or transaction waiting on locks | Wait events, blocking sessions, transaction age, deadlocks |
| Pool slow to open new connections | Handshake, DB authentication, connection validation, DNS/TLS/network |
| Pool too small or DB overloaded | Throughput, concurrency, CPU/I/O, and connection capacity |
| Connection not closed (`close()`) | Resource leaks on exception paths or callbacks |

Fast `DataSource.getConnection()` does not prove the database has spare capacity; queries can queue inside the DB afterward. Conversely, active connections near maximum does not prove a leak: a legitimate burst of long transactions can borrow the entire pool.

**Lifecycle rule:** borrow a connection as close to the query as possible; close it via `try-with-resources` as soon as reading finishes. Do not hold a connection while making external HTTP calls, waiting on user input, building large PDFs, or doing DB-free CPU work.

When an operation involves multiple writes, use explicit transactions with `setAutoCommit(false)`, `commit()`, and `rollback()`, or let the transaction manager own the boundary. Never shorten hold time by dropping required transactions: optimization must preserve correctness. Also examine lock wait durations and rollback behavior on failure.

## 9. Diagnostic Method: Measure – Hypothesize – Change One Variable

A reproducible workflow:

1. **Pick a specific operation.** For example, "fetch a page of 50 products by tenant" instead of only looking at the whole API's average response time.
2. **Record a baseline.** Save row count, payload size, pool configuration, driver/DB versions, concurrency level, SQL plan, and latency distribution.
3. **Instrument key milestones.** `getConnection`, `prepare/bind`, `execute`, `next/getXxx`, Java processing, `close`, and serialization.
4. **Gather DB evidence.** Slow queries, execution plan, actual rows, waits/locks, CPU, memory, I/O, and transaction state.
5. **Form a falsifiable hypothesis.** For example, "high cost comes from `OFFSET 100000`": predict keyset reduces scanned rows; if plan and duration do not change, revisit the hypothesis.
6. **Change only one primary variable.** Modify an index, query, fetch size, app/DB placement, column list, or mapping logic; keep data and load comparable.
7. **Measure repeatedly.** Include warm-up, separate warm/cold cache, and inspect median/p95/p99, throughput, errors, GC, and pool waiters.
8. **Verify correctness.** Compare row counts, contents, and ordering; optimizations that drop rows or alter transaction semantics are unacceptable.
9. **Monitor after deployment.** Retain metrics and alerts to catch regressions as data grows or drivers/DBs change.

### Why Single-Run Benchmarks Mislead

Timings depend on JIT warm-up, DB and OS caches, cold connection pools, statement preparation, background load, and memory state. The first query after a deploy can behave very differently from later ones. Never pick a design from a single `System.nanoTime()` run on a laptop against an empty database.

For SLA-bound operations, examine **p95/p99** and timeout/SQL error rates, not just averages. Count failed requests or connection-acquisition timeouts as well; excluding error samples makes metrics look healthier than reality.

## 10. Experiment Matrix to Isolate Each Hypothesis

| Controlled Change | If Faster, It May Suggest | Avoid Jumping to Conclusions |
| --- | --- | --- |
| Run the same SQL directly on the DB | Rough separation between server and full JDBC path | DB tools may not fetch all rows like the app does |
| Keep SQL, reduce returned columns and rows | Transfer/driver/Java cost depends on payload | The query plan may also change |
| Keep SQL and data, place app closer to DB | Network latency is significant | Load, infra config, and cache state must match |
| Increase/decrease `fetchSize` in a controlled test | Fetch round-trips or buffering have an impact | Driver may ignore the hint; heap usage may grow |
| Turn 100 lookups into a join/batch query | Round-trips / N+1 are costly | Joins can multiply rows or yield a worse plan |
| Replace deep `OFFSET` with keyset | DB avoids scanning/skipping rows | Keyset changes page-navigation semantics |
| Replace heavy mapping with read/count-only logic | Mapping/parsing cost is significant | Must ensure identical data is fetched and equivalent getters run |
| Profile and cut Java allocations | CPU/GC is a notable factor | Total latency may still be dominated by DB/network |
| Raise pool size moderately | May reduce pool waiting at specific concurrency | Can mask leaks or overload the DB |
| Upgrade driver only after comparative benchmark | Driver behavior/improvements have impact | Must test for regressions in plans, types, and protocol |

Each experiment needs explicit success criteria: for example, reducing p95 from 500 ms to under 300 ms **while still returning the exact 20 rows and without increasing errors**. Numbers here are illustrative examples, not universal targets.

## 11. Three End-to-End Analysis Scenarios

### Scenario A: Report API Takes 3 Seconds Even Though DB Reports 40 ms

**Initial evidence:** one query returns 200,000 rows; `executeQuery()` returns quickly, yet the `rs.next()` loop drags on; the JSON response is huge. **Hypothesis to test:** multiple fetch round-trips, network data transfer, and large Java serialization rather than the SQL engine.

**Investigation:** measure row counts/bytes, `next/getXxx` time, serialization, CPU/GC, fetch round-trips, and RTT. Try selecting only needed columns, limiting/paginating results, and tuning fetch size for the driver. Do not use `SELECT *` or push 200,000 rows to a UI simply because the SQL runs fast.

### Scenario B: `getConnection()` Takes 900 ms

**Initial evidence:** `executeQuery()` averages 15 ms; active pool connections hover near max with many waiting threads; the DB shows several long-lived transactions. **Hypothesis:** the application is holding connections too long or leaking them, not that the measured query lacks an index.

**Investigation:** check acquisition/hold durations, checkout stack traces, and open transactions; check whether code holds `Connection` while calling other APIs or slowly reading BLOBs. Fix connection ownership and hold times before considering a larger pool size.

### Scenario C: A Single Request Runs 150 Fast SQL Queries

**Initial evidence:** each `SELECT` takes only a couple milliseconds on the DB, yet the request takes over a second, especially when the app is far from the DB. **Hypothesis:** N+1 pattern and sequential round-trips. **Investigation:** count SQL statements per request, check traces, measure network latency; try consolidating queries via `JOIN` or bounded `IN` lists. Compare outputs and plans to ensure you do not trade latency for data explosion.

## 12. Practice Exercises and Operational Checklist

### Practice Exercises

Using tables `product(id, tenant_id, title)` and `orders(id, customer_id, total_amount)`:

1. Write a JDBC API querying 100 products for a tenant, measure the 5 stages like `JdbcQueryProbe`, and compute row count and total characters read.
2. Seed a sufficiently large test dataset; use the DB's `EXPLAIN` tool to compare the query before and after adding index `(tenant_id, id)`. Record both actual rows and DB time.
3. Benchmark with low, medium, and high `fetchSize`; track total time to consume results, peak heap, and fetch count if exposed by the driver.
4. Run a query selecting only `id`/`title`, then add a large text column. Compare DB time, row bytes, network, and Java time; verify whether the bottleneck shifts.
5. Reproduce an N+1 pattern by querying orders and then querying each customer's name individually; test an equivalent `JOIN` query and verify identical data.
6. Configure a small pool in a test environment and run two tasks that hold connections for a long time. Observe acquisition times and waiters, then narrow the hold scope to measure the impact.
7. Replace heavy DTO mapping with read/count-only Java logic; use a profiler/GC logs to verify the difference. Never conclude from a single wall-clock run.
8. Write a report stating **symptom → measurement → hypothesis → change → result → data verification** for each bottleneck.

### Quick Diagnostic Checklist

| Question | Evidence Source |
| --- | --- |
| Slow while borrowing the connection or after? | Acquisition metric and pool active/waiters |
| Is the DB spending time executing or waiting on locks? | Query plan, slow-query log, DB wait events |
| Are there too many DB round-trips? | SQL count/request, fetch/trace, RTT |
| Is the returned payload larger than needed? | Rows, columns, bytes, response size |
| Is the driver fetching/buffering all data eagerly? | Driver docs, fetch metrics, heap, and `fetchSize` tests |
| Is Java burning CPU/GC in mappers or serializers? | CPU/allocation profiler, GC logs |
| Is a connection held too long by transactions/streaming? | Hold duration, transaction age, stack traces |
| Did optimization change results or transaction semantics? | Regression tests, row counts, data, isolation |

**Key takeaway:** In JDBC, **the duration of a Java call is not pure SQL time**. Measure connection borrowing, prepare/bind, `executeQuery()`, `ResultSet` iteration, Java processing, and resource cleanup separately; combine these measurements with DB plans, lock/wait stats, network RTT/payload, driver fetch behavior, and application CPU/GC. Optimize only after testing a specific hypothesis, and always preserve query correctness, transaction integrity, and connection lifecycle hygiene.
