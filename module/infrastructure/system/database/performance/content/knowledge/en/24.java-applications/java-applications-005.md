# Fetch Size, Result Streaming, and Driver-Specific Behavior

A query can return hundreds of thousands or millions of rows. If a Java application loads the entire result into memory before processing, heap usage can spike quickly, GC runs frequently, and the application risks out-of-memory errors. If the application iterates row by row while the JDBC driver still downloads the entire result set to the client upfront, that loop is not truly streaming data.

Fetch size is a hint for how many rows the driver should retrieve per data exchange. Combining fetch size with a cursor or adaptive buffering mechanism lets the application process results incrementally, reducing peak memory and tuning network round trips. However, JDBC defines fetch size strictly as a hint; each driver interprets it differently. Some drivers use server-side cursors, some use row prefetching, some use adaptive buffering, and some ignore the hint in certain modes.

This lesson belongs to the **Java Applications** chapter of the DATABASE_PERFORMANCE module. The DATABASE_PERFORMANCE module builds a methodology for database performance optimization grounded in workload measurement, execution plans, statistics, and data access mechanics; it covers index design, SQL improvement, identifying transaction contention, I/O bottlenecks, memory, and post-change verification. Therefore, choosing a fetch size must account for row width, network latency, concurrency, JVM heap, how the driver transfers data, and how long transactions remain open.

## 1. What Is Fetch Size?

In JDBC, `Statement.setFetchSize(int rows)` sets a hint for how many rows to retrieve when more data is needed for a ResultSet. It can be set on a Statement or PreparedStatement before executing the query:

~~~java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setFetchSize(500);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // Read and process the current row
        }
    }
}
~~~

The value 500 in this example is a row count, not a byte count. For narrow rows, 500 rows may take very little memory; for rows with many text columns or large payloads, the same fetch size can consume substantially more memory.

Fetch size is a hint to the driver, not a guarantee that:

- The driver will always read exactly that many rows on every network read.
- The server will create a cursor for every query.
- The client will hold at most that exact number of rows.
- The query will return results faster across all workloads.
- Fetch size is measured in bytes or caps total memory.

Per JDBC, fetch size must not be negative; a value of 0 means ignoring the hint and letting the driver use its default behavior. Some drivers provide custom extensions with special values, such as Connector/J using `Integer.MIN_VALUE` for its legacy streaming mode. That is not portable behavior and should not be used in multi-driver applications without checking documentation for the exact driver and version deployed.

## 2. Data Flow from Database to Application

When the application calls `executeQuery()`, data is not necessarily transferred entirely to the JVM immediately. Transmission depends on the wire protocol and driver:

~~~text
Java Application
    |
    | executeQuery()
    v
JDBC Driver
    |
    | sends SQL and parameters
    v
Database Server
    |
    | executes, produces results
    v
Cursor / response buffer / row prefetch
    |
    | in batches or on demand
    v
JDBC ResultSet
    |
    | rs.next(), read columns, process row
    v
Application consumes data
~~~

Three models are common:

| Model | How It Works | Key Consequence |
| --- | --- | --- |
| Client-side buffering | Driver downloads most or all of the result set to the client | Easy random/fast access, but heap can grow with total row count |
| Server-side cursor or batched fetch | Server maintains cursor state; client requests more rows in batches | Reduces data held on client, but cursors and transactions may stay open long |
| Adaptive buffering / row prefetch | Driver manages buffers and fetches more data on demand or per policy | Balances memory and round trips, driver-dependent |

Models can be combined. For instance, a driver can use a server-side cursor while still buffering a batch of rows on the client. A `while (rs.next())` loop only describes how the application consumes data; it does not prove the driver is using a server-side cursor.

## 3. Why Does Fetch Size Affect Performance?

Fetch size affects three main factors: network round trips, client-side memory, and server-side resource hold duration.

### 3.1. Network Round Trips

Suppose a result has N rows and the driver actually fetches in batches of F rows. The number of fetch batches can be estimated as:

\[
\text{Fetch batches} \approx \left\lceil \frac{N}{F} \right\rceil
\]

For example, a result with 100,000 rows:

| Fetch Size | Estimated Batches |
| ---: | ---: |
| 50 | 2,000 |
| 200 | 500 |
| 500 | 200 |
| 1,000 | 100 |

This estimate excludes sending the statement, metadata, handshakes, retries, or protocol specifics. Some drivers coalesce or split requests differently from this simple formula.

When network latency is high, many small batch fetches can inflate total time because the application waits on many exchanges. Increasing fetch size can reduce round trips, especially when results are large and the application consumes nearly all rows.

### 3.2. Client-Side Memory

A larger fetch size usually causes the driver to hold more rows in its buffer at once. A rough estimate is:

\[
M_{\text{batch}} \approx F \times S_{\text{row}} \times K
\]

Where:

- F is the fetch size.
- S_row is the average decoded size of a row.
- K is an overhead factor for the driver, Java objects, strings, byte arrays, and buffer structures.

This is only an estimation model. Drivers may use byte buffers, object arrays, or multiple memory regions; some large data types have separate prefetch mechanisms. Actual heap usage also depends on how the application allocates objects and retains references.

A small fetch size lowers peak memory but increases network reads. A large fetch size can boost throughput while increasing GC pressure, allocation overhead, and heap contention across concurrent queries.

### 3.3. Server-Side Resources

If the driver uses a server-side cursor, the database may have to retain the cursor, snapshot, transaction, or execution resources throughout result reading. A slow consumer can keep connections and cursors tied up for a long time.

In MVCC engines, long-running read transactions can pin snapshots and delay cleanup of old row versions. Thus, streaming shrinks JVM heap at the cost of holding database transactions and resources longer. Measure both sides.

## 4. Distinguishing Fetch Size, Page Size, and Batch Size

Three concepts are often confused:

| Concept | Meaning | Scope |
| --- | --- | --- |
| Fetch size | Number of rows hinted for the driver to fetch per read from the database | JDBC driver and ResultSet |
| Page size | Number of rows the application requests in one query page | SQL / API / application |
| Batch size | Number of operations or records sent together in one batch | JDBC batch writes or batch processing |

For example:

- LIMIT 500 or FETCH FIRST 500 ROWS ONLY limits the number of rows returned by the SQL query.
- setFetchSize(500) hints the driver to fetch results in batches of roughly 500 rows; it does not limit total rows.
- addBatch() combined with executeBatch() groups multiple write operations; this is a write batch, not a read fetch size.

A query can return one million rows with a fetch size of 500 and no page size. Conversely, an API might request 500 rows per page via keyset pagination, and each page is still fetched by the driver in smaller chunks or according to its own mechanism.

## 5. How to Use Fetch Size in JDBC

Set fetch size before `executeQuery()` so the driver can use the hint when setting up result reading:

~~~java
String sql = """
    SELECT order_id, customer_id, created_at, total_amount
    FROM orders
    WHERE created_at >= ?
    ORDER BY created_at, order_id
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(
         sql,
         ResultSet.TYPE_FORWARD_ONLY,
         ResultSet.CONCUR_READ_ONLY)) {

    statement.setFetchSize(500);
    statement.setTimestamp(1, Timestamp.from(fromTime));

    try (ResultSet resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            long orderId = resultSet.getLong("order_id");
            long customerId = resultSet.getLong("customer_id");
            Timestamp createdAt = resultSet.getTimestamp("created_at");
            BigDecimal totalAmount = resultSet.getBigDecimal("total_amount");

            processOrder(orderId, customerId, createdAt, totalAmount);
        }
    }
}
~~~

This example uses TYPE_FORWARD_ONLY and CONCUR_READ_ONLY because processing moves strictly from first row to last without updating through the ResultSet. This is usually the right choice for exports or sequential processing. If the application needs backward scrolling or ResultSet updates, check driver support, as those capabilities can alter buffering and resource requirements.

### Do Not Accumulate the Entire Result into a Collection

The following code can still consume massive heap even with a small fetch size:

~~~java
List<Order> orders = new ArrayList<>();

while (resultSet.next()) {
    orders.add(mapOrder(resultSet));
}
~~~

The application retains every object in the list. Fetch size only governs how the driver fetches rows; it does not make a Java list release memory automatically.

If the goal is lowering memory, process each row or small batch and write output to its destination:

~~~java
while (resultSet.next()) {
    Order order = mapOrder(resultSet);
    writer.write(order);
    // Do not keep order in a collection alive until the end of the query
}
~~~

If aggregation is needed, retain only compact aggregate state rather than all source rows. If transferring data to another service, consider writing to a file or bounded batch queue after establishing appropriate transaction boundaries.

## 6. PostgreSQL JDBC: Cursor-Based Fetching

The PostgreSQL JDBC driver normally fetches the entire result set to the client by default when fetch size is 0. To use cursor-based fetching, the key conditions usually include:

- Setting a positive fetch size on Statement/PreparedStatement.
- Putting the Connection in non-auto-commit mode while reading.
- Using a forward-only ResultSet.
- Keeping the transaction open until ResultSet reading finishes.

Example:

~~~java
try (Connection connection = dataSource.getConnection()) {
    boolean previousAutoCommit = connection.getAutoCommit();
    connection.setAutoCommit(false);

    try {
        String sql = """
            SELECT event_id, account_id, occurred_at, event_type
            FROM account_events
            WHERE occurred_at < ?
            ORDER BY occurred_at, event_id
            """;

        try (PreparedStatement statement = connection.prepareStatement(
                 sql,
                 ResultSet.TYPE_FORWARD_ONLY,
                 ResultSet.CONCUR_READ_ONLY)) {

            statement.setFetchSize(400);
            statement.setTimestamp(1, Timestamp.from(cutoff));

            try (ResultSet rs = statement.executeQuery()) {
                while (rs.next()) {
                    consumeEvent(
                        rs.getLong("event_id"),
                        rs.getLong("account_id"),
                        rs.getTimestamp("occurred_at"),
                        rs.getString("event_type")
                    );
                }
            }
        }

        connection.commit();
    } catch (SQLException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    } finally {
        connection.setAutoCommit(previousAutoCommit);
    }
}
~~~

This snippet illustrates a transaction owned by this task on a clean connection from the pool. In real applications, if a caller layer manages the transaction, do not commit, rollback, or alter auto-commit inside a repository layer. Let the layer owning the transaction define its boundaries.

### PostgreSQL Cursor Trade-offs

- Cursors let the driver fetch in batches instead of materializing the whole result in the JVM.
- The transaction must stay open while the cursor is in use.
- If the application reads slowly or makes network calls inside the loop, snapshots can stay pinned for a long time.
- Cursors and connections should not be held across user wait times or unnecessary external operations.
- Close ResultSet and Statement before ending the transaction.

If a query needs millions of records and per-row processing takes a long time, consider keyset or watermark batching to cap transaction age. That approach may observe different snapshots across batches, so define business consistency rules accordingly.

## 7. MySQL Connector/J: useCursorFetch and Streaming Mode

MySQL Connector/J has specific behaviors for ResultSet delivery. One option is enabling cursor fetch:

~~~text
jdbc:mysql://db-host:3306/appdb?useCursorFetch=true
~~~

Then set a positive fetch size:

~~~java
try (PreparedStatement statement = connection.prepareStatement(
         sql,
         ResultSet.TYPE_FORWARD_ONLY,
         ResultSet.CONCUR_READ_ONLY)) {

    statement.setFetchSize(500);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            processRow(rs);
        }
    }
}
~~~

`useCursorFetch=true` allows Connector/J to use cursor-based fetching when conditions and statement types qualify; the driver may enable server-side prepared statements to support it. Verify behavior with your Connector/J version, as URL properties, prepared statement mode, and ResultSet types affect streaming behavior.

### Special Streaming Mode

Connector/J also has a legacy streaming mode typically enabled by using a forward-only/read-only ResultSet and setting fetch size to `Integer.MIN_VALUE`. This is a Connector/J-specific extension, not a portable JDBC standard. It can keep the connection busy while reading and restrict executing other statements on the same connection until the ResultSet is consumed or closed.

Do not mix the two configuration styles without understanding their differences:

- Cursor fetch uses a positive fetch size and the `useCursorFetch` property.
- Legacy streaming uses the special `Integer.MIN_VALUE` sentinel specific to Connector/J.

Prefer the mechanism supported by your current driver version and test under realistic workloads. Never rely on negative values in multi-driver applications.

## 8. Oracle JDBC: Row Prefetch and Fetch Size

Oracle JDBC uses row prefetching to retrieve multiple rows in a single round trip. `Statement.setFetchSize()` is the standard JDBC API commonly used to adjust prefetched rows for a statement. It can be configured at the statement level:

~~~java
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setFetchSize(300);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            processRow(rs);
        }
    }
}
~~~

Oracle JDBC also provides driver-specific properties and APIs around default row prefetch. The effective value can be overridden at the connection, statement, or ResultSet level depending on driver version. Measure rather than assuming one fetch size applies identically across all data types.

### Notes on LOBs and Special Data Types

LOBs, LONGs, or data types with dedicated transfer mechanisms can affect row prefetching. A row with large CLOB/BLOB values is not equivalent to a row containing a few integers. If the application needs to read LOB contents, use streams/locators via appropriate APIs and consume data while resources remain valid.

Avoid aggressively raising row prefetch just to speed up queries returning large LOBs. Separate metadata from large payloads, fetch LOBs only when needed, and measure LOB prefetch behavior separately.

## 9. Microsoft SQL Server JDBC: Adaptive Buffering

The Microsoft JDBC Driver for SQL Server supports response buffering. Adaptive mode allows the driver to buffer data on demand as the application reads the ResultSet, avoiding holding an entire large response in client memory. This is the default in modern driver versions, though you should confirm your exact version and configuration.

Example connection string setting:

~~~text
jdbc:sqlserver://db-host:1433;databaseName=appdb;responseBuffering=adaptive
~~~

Full mode can buffer the entire response before the application reads it, which is convenient for some operations but can consume high heap for large results. Adaptive mode enables reading on demand, though it does not mean every query or data type uses a server-side cursor like PostgreSQL.

`setFetchSize()` remains the JDBC API, yet do not assume setting fetch size automatically enables the same cursor mechanism across all Microsoft JDBC Driver versions. Distinguish:

- Response buffering controls how the driver retains returned data.
- Server cursors are a server-side execution and cursor-maintenance mechanism.
- Fetch size is a JDBC hint interpreted by the driver's implementation.

If the application uses scrollable ResultSets, multiple result sets, or LOBs, check the impact of buffering mode and ResultSet type. Test with the exact driver, SQL Server version, and connection properties deployed.

## 10. Spring JDBC, Hibernate, and JPA

Java frameworks offer convenient APIs yet ultimately still depend on the JDBC driver and how the framework manages transactions.

### Spring JdbcTemplate

JdbcTemplate can set a default fetch size for Statements it creates:

~~~java
JdbcTemplate jdbcTemplate = new JdbcTemplate(dataSource);
jdbcTemplate.setFetchSize(500);

jdbcTemplate.query(
    "SELECT event_id, event_type FROM account_events ORDER BY event_id",
    (ResultSet rs) -> {
        Event event = mapEvent(rs);
        processEvent(event);
    }
);
~~~

RowCallbackHandler lets you process each row without forcing the application to build a list of all results. Even so, actual streaming still depends on the driver, transaction state, and connection configuration. Setting fetch size on the template does not guarantee every driver uses a server cursor.

### Hibernate

Hibernate provides a default JDBC fetch size setting and query-level API in supported versions. Common configuration example:

~~~properties
hibernate.jdbc.fetch_size=500
~~~

Or set at the query level using the Hibernate version's corresponding API:

~~~java
query.setFetchSize(500);
~~~

Fetch size tunes how JDBC retrieves rows; it is different from ORM association batch fetching. Entity association batch fetching targets N+1 SELECT reduction, whereas JDBC fetch size tunes how rows of a single ResultSet are transferred.

### JPA Stream

An API returning `Stream<T>` does not automatically guarantee rows are read one by one from the server. The provider may back the stream with a cursor or materialize results in its own way. When using streams:

- Keep the transaction and EntityManager open throughout consumption if required by the provider.
- Close the stream with try-with-resources.
- Set fetch size via provider-specific hints or APIs.
- Avoid running another query on the same persistence context/connection while a cursor is open if unsupported by the driver.
- Do not accumulate all entities in the persistence context if you can clear in batches and business rules allow.

## 11. Choosing Fetch Size by Row Size and Network Latency

No single fetch size is optimal for every query. Start with a moderate value, then measure higher and lower settings on your workload.

### When Fetch Size Is Too Small

- Network round trips increase.
- Round-trip overhead can dominate when network latency is high.
- Client/server CPU can rise from handling many batch fetches.
- Result transfer throughput can lag even when the database has spare capacity.

### When Fetch Size Is Too Large

- The driver may buffer too many rows.
- Heap usage and GC pressure rise.
- Time until the application processes the first row may increase.
- The application may download many rows it never consumes if stopping early.
- Multiple concurrent ResultSets can multiply peak memory usage.

### Initial Decision Matrix

| Workload Characteristic | Experimentation Direction |
| --- | --- |
| Narrow rows, high network RTT, reading nearly all rows | Test larger fetch sizes |
| Wide rows or many text/LOB columns | Start low and measure heap |
| Results frequently stop early | Avoid fetching too far ahead of demand |
| Many concurrent streaming queries | Pick a moderate value; measure total heap and connection usage |
| Server cursor pins snapshots too long | Consider keyset batching and short transactions |
| Driver materializes full result | Find the proper driver setting or change query pattern; tuning fetch size alone may not help |

## 12. LOBs, Large Payloads, and Uneven Row Sizes

Fetch size counts rows, while row payload size can vary dramatically. A ResultSet of 1,000 tiny metadata rows is completely different from 1,000 rows carrying multi-megabyte CLOBs or BLOBs.

For large data:

- Omit LOB columns if the task does not need their contents.
- Consider reading keys and metadata first, then loading large payloads on demand.
- Use `getBinaryStream()` or `getCharacterStream()` when supported properly by the driver.
- Consume streams before advancing to the next row if the driver ties stream lifetimes to the ResultSet.
- Close streams, ResultSet, and Statement in proper order.
- Measure heap, direct buffers, and driver-prefetched data separately.

Do not hold many LOB streams open concurrently unless the driver and protocol handle it well. Some drivers use locators or issue extra round trips when reading LOBs; row fetch size does not necessarily govern how much LOB data is prefetched.

## 13. ResultSet, Cursor, and Connection Lifecycles

Streaming generally holds resources longer than loading an entire result and closing the statement immediately. Resources kept alive during reading can include:

- Physical connections from the pool.
- Statements and ResultSets.
- Server-side cursors or portals.
- Transactions and snapshots.
- Driver buffers and network sockets.
- Server execution resources or work areas.

If an application spends 20 minutes reading one million rows, the connection may stay occupied for all 20 minutes. With a 30-connection pool, a few long exports can tie up most of the pool and force short requests to wait.

### Avoid Slow Work Inside the Read Loop When Possible

For example, calling a remote API per row while a cursor remains open prolongs connection and transaction lifetimes:

~~~java
while (rs.next()) {
    Row row = mapRow(rs);
    remoteService.send(row); // Can be slow and hold the cursor open long
}
~~~

You can decouple reading and sending with a bounded queue/batch:

~~~text
Database cursor
    |
    v
Reader thread
    |
    v
Bounded queue (capped batch count)
    |
    v
Sender worker
~~~

The queue must be bounded to apply backpressure. An unbounded queue simply piles data back into heap, defeating streaming. If the producer outpaces the consumer, a full queue blocks the reader while the cursor remains open. Size batches, workers, and transaction boundaries according to your SLA.

### Short Transactions or Consistent Snapshots?

A cursor may require a long-lived transaction to preserve snapshot consistency. Splitting into multiple keyset-paginated queries shortens transactions, yet pages may observe data changing across reads. If a report must be point-in-time consistent, use a snapshot/reporting replica, watermark, or an appropriate DBMS mechanism.

## 14. Common Mistakes

### Assuming setFetchSize Guarantees Streaming

JDBC defines fetch size as a hint. Drivers can ignore it or use a different mechanism. Check driver documentation, connection settings, and memory behavior in tests.

### Calling setFetchSize After executeQuery

Some drivers allow changing fetch size on a ResultSet after execution, yet many transfer decisions are already locked in when the result opens. Setting it on the Statement before `executeQuery()` is more portable.

### Applying an Oversized Fetch Size to Every Query

A value fine for narrow rows can spike heap on wide rows or LOBs. Global settings can also affect queries that only read a few rows.

### Retaining All Entities in Memory

Building a List of every row or keeping entities attached in a persistence context causes heap to grow with total result size even if the driver fetches in batches.

### Forgetting to Close ResultSets or Streams

Cursors, connections, and server resources can remain pinned for a long time. Always use try-with-resources or equivalent resource management.

### Opening Transactions and Waiting on External Work

Transactions can pin snapshots and connections for extended durations. Avoid external service calls, user waits, or slow file writes inside transactions unless necessary.

### Running Another Query on the Same Connection While a Cursor Is Open

Some drivers or streaming modes disallow multiple concurrent active results on one connection. You may hit errors like streaming result set is still active, closed results, or forced full draining first. Check driver behavior and close/consume the ResultSet before reusing the connection.

### Confusing Fetch Size with Result Limits

`setFetchSize(500)` does not make SQL return only 500 rows. To cap total rows, use SQL predicates, LIMIT, FETCH FIRST, or your DBMS's equivalent syntax.

## 15. Measuring Fetch Size

Benchmarks should vary one factor at a time. Using the same query and dataset, test values such as 50, 100, 250, 500, and 1,000; the right range depends on row size, network, and driver.

Record at least:

| Metric | What to Observe |
| --- | --- |
| Time to first row | Time from execute until the application receives the first row |
| Total fetch duration | Time to read the entire ResultSet |
| Rows per second | Row consumption throughput |
| Network round trips/bytes | Number of exchanges and volume of data transferred |
| JVM heap peak | Peak heap usage during reading |
| GC count/pause | Garbage collection pressure |
| Direct/native memory | Off-heap buffers if used by the driver |
| Active connections | Connections held during streaming |
| Transaction age | How long transactions and snapshots remain open |
| Database waits/CPU/I/O | Server-side query impact |

### Test Conditions

- Use the same dataset and projection.
- Keep read/write mix and concurrency steady.
- Test narrow rows, wide rows, and LOBs if present in the workload.
- Run long enough to observe steady state, not just the first few hundred rows.
- Separate warm-cache and cold-cache runs when both states matter.
- Measure multiple iterations and compare median and p95/p99 under concurrency.
- Do not run heavy benchmarks on production without assessing load and blast radius.

### Interpreting Results

If raising fetch size cuts round trips and boosts throughput while spiking peak heap/GC, the new setting may be unsafe under concurrency. If changing fetch size alters neither heap nor network round trips, the driver may be ignoring the hint or using a different buffering mode. If heap drops while connection occupancy and transaction age climb, streaming may simply be shifting pressure from the JVM to the database and pool.

## 16. Complete Example: Memory-Bounded Large Export

A job needs to export old events to a file. The table holds millions of events. The job does not need to keep the entire result in RAM.

~~~java
String sql = """
    SELECT event_id, account_id, occurred_at, event_type
    FROM account_events
    WHERE occurred_at < ?
    ORDER BY occurred_at, event_id
    """;

try (Connection connection = dataSource.getConnection()) {
    boolean previousAutoCommit = connection.getAutoCommit();
    connection.setAutoCommit(false);

    try (PreparedStatement statement = connection.prepareStatement(
             sql,
             ResultSet.TYPE_FORWARD_ONLY,
             ResultSet.CONCUR_READ_ONLY)) {

        statement.setFetchSize(500);
        statement.setTimestamp(1, Timestamp.from(cutoff));

        try (ResultSet rs = statement.executeQuery();
             BufferedWriter writer = Files.newBufferedWriter(outputPath)) {

            while (rs.next()) {
                String line = rs.getLong("event_id") + ","
                    + rs.getLong("account_id") + ","
                    + rs.getTimestamp("occurred_at") + ","
                    + escapeCsv(rs.getString("event_type"));

                writer.write(line);
                writer.newLine();
            }
        }

        connection.commit();
    } catch (SQLException | IOException | RuntimeException error) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            error.addSuppressed(rollbackError);
        }
        throw error;
    } finally {
        connection.setAutoCommit(previousAutoCommit);
    }
}
~~~

This code illustrates row-by-row processing and closing ResultSet/Writer via try-with-resources. In production applications, decide whether a single transaction should span the entire export. If file writing is slow, the transaction may stay open long and hold connections/snapshots. Another design reads batches via keyset pagination, writes to disk, and closes transactions between batches; in that case, use a watermark or consistency rule to avoid missing or duplicating rows when data changes.

With PostgreSQL, a positive fetch size requires a cursor inside a non-auto-commit transaction as shown earlier. With MySQL Connector/J, confirm cursor fetch or streaming mode is properly enabled. With Oracle and SQL Server, measure driver-specific row prefetching or adaptive buffering. The exact same JDBC code can exhibit very different memory and network profiles across platforms.

## 17. Selection and Implementation Workflow

1. **Define the goal:** lower heap, higher throughput, fewer round trips, or capped connection hold time?
2. **Measure row size:** account for wide columns, text, binary, and LOBs.
3. **Check driver/version:** read fetch size, cursor, buffering, and URL property behavior.
4. **Pick the right ResultSet:** prefer forward-only/read-only for sequential reads.
5. **Start with a moderate fetch size:** e.g., 100–500 rows, then tune via benchmarks; this is only a starting point.
6. **Enable driver mechanisms when needed:** PostgreSQL cursor fetch, MySQL cursor fetch, Oracle row prefetch, or SQL Server adaptive buffering per implementation.
7. **Stream for real:** do not accumulate all rows or entities in heap.
8. **Manage resources:** close ResultSets, Statements, Streams, and connections; establish clear transaction ownership.
9. **Measure under concurrency:** inspect heap, GC, pool occupancy, transaction age, network round trips, and server waits.
10. **Pick consistency strategy:** long cursor vs. batched/keyset pagination with watermarks.
11. **Re-test:** run representative workloads across multiple row widths and cache states.
12. **Monitor post-release:** compare p95/p99, throughput, peak memory, GC, and database resources.

## 18. Key Principles to Remember

- Fetch size is a hint for how many rows the driver fetches per batch; it does not limit total rows returned by SQL.
- JDBC does not guarantee every driver uses the same streaming mechanism when fetch size is set.
- Client buffering, server-side cursors, row prefetching, and adaptive buffering have different resource lifecycles.
- Small fetch sizes reduce data held per batch but can increase round trips; large fetch sizes can improve throughput while increasing heap and GC pressure.
- PostgreSQL JDBC typically requires a positive fetch size, forward-only ResultSet, and auto-commit disabled for cursor fetching.
- MySQL Connector/J has `useCursorFetch` and a separate legacy streaming mode; do not treat `Integer.MIN_VALUE` as a JDBC standard.
- Oracle JDBC uses row prefetching; LOBs may have separate behavior and prefetching rules.
- SQL Server JDBC uses response buffering, where adaptive buffering differs from a server-side cursor.
- Spring, Hibernate, and JPA still depend on the underlying driver; Stream APIs do not automatically guarantee row-by-row fetching from the server.
- Streaming can hold connections, cursors, and snapshots open longer; manage transactions, pools, and downstream backpressure.
- Benchmark time-to-first-row, throughput, round trips, heap, GC, transaction age, and database waits before finalizing settings.

Fetch size and streaming are part of the data path between a Java application and the database. By understanding where the driver buffers data, how long cursors remain open, and how each batch affects networking and heap, teams can select the right result-reading strategy. Measuring both the JVM and the database ensures that lowering client memory does not inadvertently create overly long transactions, pool exhaustion, or unexpected I/O growth.
