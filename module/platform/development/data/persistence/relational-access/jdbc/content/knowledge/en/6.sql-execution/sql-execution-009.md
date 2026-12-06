# Configuring `fetchSize` and Distinguishing It from Result Limits

When a Java application reads data from a relational database using **JDBC (Java Database Connectivity)**, a `SELECT` statement can return a few rows or millions of rows. To optimize SQL execution and data transfer through the driver, developers commonly encounter three tools: `setFetchSize(...)`, `setMaxRows(...)`, and SQL row-limiting clauses like `LIMIT` or `FETCH FIRST`. They have similar-sounding names, yet **solve different problems**.

- **`fetchSize`** is a hint to the JDBC driver regarding how many rows to fetch from the DBMS in one batch when reading a `ResultSet`. The goal is usually to tune round-trips and buffer size.
- **`maxRows`** is a limit on how many rows a `Statement` is allowed to deliver into the application's result. This is a JDBC-layer constraint, and does not mean the DBMS always avoids processing remaining rows.
- **`LIMIT`, `FETCH FIRST`, `TOP`** are DBMS-specific SQL syntax to limit query results. They constrain the query's row count on the database side; exact syntax and optimization depend on the DBMS.

If the goal is to display only **50 records**, set the limit directly in the query. If you need to process **all 500,000 records** without letting the driver load everything into memory at once, investigate `fetchSize` and the driver's streaming/cursor support. The two situations cannot be solved by substituting one for the other.

## 1. How Do Query Results Flow from the DBMS to Java?

An application calls `PreparedStatement#executeQuery()` and receives a `ResultSet`. Then, each time `ResultSet#next()` succeeds, the program can read the columns of one row. However, **one `next()` call does not necessarily correspond to one network trip to the DBMS**: the driver may fetch multiple rows in advance and buffer them, or fetch additional batches as needed.

```mermaid
flowchart LR
    A[(DBMS\nSQL result set)] -->|Fetch batches\ndriver-dependent| B[JDBC driver\nBuffer / cursor]
    B -->|ResultSet.next| C[Java Application\nProcess row by row]
    D[setFetchSize(n)] -. Batch size hint .-> B
    E[SQL LIMIT / FETCH FIRST] -. Query result limit .-> A
    F[Statement.setMaxRows(n)] -. Limit rows returned via JDBC .-> B
```

This diagram is a conceptual model, **not a guarantee that every driver opens a cursor or transfers data in exact network batches of `n` rows**. Some drivers proactively load the entire result set, some use server-side cursors, and some stream only when additional configuration conditions are met.

### Three Settings to Distinguish

| Property | Where Configured? | What Does It Control? | Does It Make the Result Have Fewer Rows? |
|---|---|---|---|
| `setFetchSize(100)` | `Statement`, `PreparedStatement`, or `ResultSet` | Hints how many rows to read per fetch batch | **No**; in principle the entire result can still be iterated |
| `setMaxRows(100)` | `Statement`/`PreparedStatement` | Maximum number of rows in the `ResultSet` returned by the statement | **Yes**, at most 100 rows are provided to the application |
| `LIMIT 100` | SQL statement, e.g., PostgreSQL/MySQL | Maximum number of rows returned by the query from the DBMS | **Yes**, the query returns at most 100 rows |
| `FETCH FIRST 100 ROWS ONLY` | SQL statement on supporting DBMSs | Similar server-side result limit | **Yes** |
| `setQueryTimeout(30)` | `Statement`/`PreparedStatement` | Maximum time to try waiting for execution, in seconds | **No**; this is a time limit, not a row count |

Suppose an SQL query can return 10,000 rows. Setting `fetchSize=200` does not shrink the result to 200 rows: the `while (rs.next())` loop can still see **all 10,000 rows**. Setting `maxRows=200` means the application receives **at most 200 rows**. Adding `LIMIT 200` to the SQL causes the DBMS to deliver a result of **at most 200 rows**, though the DBMS may still inspect more rows to filter and sort.

## 2. `Statement#setFetchSize(int)`: A Hint, Not `LIMIT`

The `setFetchSize(int rows)` method belongs to `java.sql.Statement` and is inherited by `PreparedStatement`. It provides a **hint** for the driver to consider how many rows to fetch from the database each time more data is needed for the `ResultSet`.

```java
String sql = "SELECT id, total_amount FROM orders WHERE status = ? ORDER BY id";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setString(1, "PAID");
    statement.setFetchSize(200); // Hint to fetch data in batches of 200 rows

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            long id = rows.getLong("id");
            BigDecimal amount = rows.getBigDecimal("total_amount");
            processOrder(id, amount);
        }
    }
}
```

This code assumes `dataSource`, the `orders` table, and `processOrder(...)` exist. The program processes row by row, while **network reading and buffering behavior** depend on the JDBC driver, version, and connection settings. You cannot infer from `setFetchSize(200)` that the driver definitely makes one network trip per 200 rows.

### Important JDBC Rules

1. **Positive value (`rows > 0`):** supplies the desired fetch size; the driver may apply a different strategy or ignore the hint.
2. **Value `0`:** usually means reverting to the driver's default behavior. Default does not necessarily mean fetching everything or avoiding cursors.
3. **Negative value:** invalid under the standard JDBC contract and may throw `SQLException`; do not use negative values unless driver documentation explicitly defines a special extension.
4. **When to set:** call `statement.setFetchSize(...)` **before `executeQuery()`** so the driver has the chance to use the hint right when creating the result.
5. **Relationship with `setMaxRows`:** do not treat the two values as completely independent; some drivers may throw `SQLException` if fetch size exceeds the current max rows limit.

`Statement#getFetchSize()` returns the hint value currently reported by JDBC, **not the actual number of rows loaded per network trip**. To verify transferred data volume, use profiling tools, driver tracing, or appropriate DBMS observability tools.

### Configuring Directly on `ResultSet`

`ResultSet` also has `setFetchSize(int rows)` and `getFetchSize()`:

```java
try (PreparedStatement statement = connection.prepareStatement(
         "SELECT id, name FROM products ORDER BY id");
     ResultSet rows = statement.executeQuery()) {

    rows.setFetchSize(100);
    while (rows.next()) {
        handleProduct(rows.getLong("id"), rows.getString("name"));
    }
}
```

A hint set on `ResultSet` can help tune reading an already-created result, but **support varies across drivers**. For drivers that need to open a cursor right at execution time, setting `fetchSize` on `PreparedStatement` before `executeQuery()` is usually more predictable. Some drivers may not alter their fetching mechanism mid-stream just because `ResultSet#setFetchSize()` is called.

## 3. `setMaxRows(...)`: Limiting Rows JDBC Returns to the Application

`Statement#setMaxRows(int max)` specifies the **maximum number of rows in a `ResultSet`** produced by the statement. Rows exceeding the limit are excluded from the result visible to the application per the API contract.

```java
String sql = "SELECT id, name FROM products ORDER BY id";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setMaxRows(50);  // Application receives at most 50 rows

    try (ResultSet rows = statement.executeQuery()) {
        int count = 0;
        while (rows.next()) {
            System.out.printf("%d: %s%n", rows.getLong("id"),
                    rows.getString("name"));
            count++;
        }
        System.out.println("Read: " + count); // At most 50
    }
}
```

A value of `0` means **no row limit at the `setMaxRows` layer**. Negative values are invalid. In supporting JDBC APIs, `Statement#setLargeMaxRows(long)` and `getLargeMaxRows()` allow specifying the limit as `long` instead of `int`; check driver support.

**Key distinction:** `setMaxRows(50)` is the contract observed by the application at JDBC. The driver may translate the limit into an equivalent SQL clause or enforce it when receiving results, depending on the DBMS and implementation. Therefore, **do not assume `setMaxRows` always reduces DBMS CPU/I/O work**. When the goal is reducing rows returned by the server and proactively optimizing the query, use the appropriate SQL limiting syntax.

### What Does Combining `setMaxRows` and `setFetchSize` Mean?

```java
statement.setMaxRows(250);
statement.setFetchSize(100);
```

Semantically, the application reads at most **250 rows**; the driver is hinted to use fetch batches of roughly **100 rows**. Do not conclude there will definitely be exactly three trips (100 + 100 + 50), because the driver may use its own transport, buffering, cursor, or limit rules. Also, **fetch size can never increase rows beyond `maxRows`**.

If the actual query only has 12 rows, neither configuration causes extra rows to appear. If you need to know how many rows remain for pagination, use a counting query or an appropriate retrieval strategy rather than inferring total records from `fetchSize`.

## 4. `LIMIT`/`FETCH FIRST`: Limiting on the SQL and DBMS Side

If an API only displays the 20 most recent orders, an appropriate style is limiting directly in the SQL statement. For example, with PostgreSQL or MySQL:

```sql
SELECT id, created_at, total_amount
FROM orders
WHERE customer_id = ?
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

In Java, when the DBMS/driver supports a placeholder in the `LIMIT` position:

```java
String sql = "SELECT id, created_at, total_amount "
           + "FROM orders WHERE customer_id = ? "
           + "ORDER BY created_at DESC, id DESC LIMIT ?";

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, customerId);
    statement.setInt(2, 20);
    statement.setFetchSize(20); // Optional hint, does not create a limit

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            // Map each row into a DTO.
        }
    }
}
```

In this example, **`LIMIT 20` determines a result set of at most 20 rows**, while `setFetchSize(20)` is only an optional adjustment for how the driver retrieves data. For stable results, `ORDER BY` needs a deterministic sort key; here, `id` is a tie-breaker to distinguish orders with the same `created_at`.

### Syntax Differences by DBMS

| DBMS | Example Limiting to 20 Rows | Notes |
|---|---|---|
| PostgreSQL | `ORDER BY id LIMIT 20` | Supports `LIMIT` and pagination variants. |
| MySQL | `ORDER BY id LIMIT 20` | Supports `LIMIT ... OFFSET ...`. |
| SQL Server | `SELECT TOP (20) ... ORDER BY id` | Also has `OFFSET ... FETCH NEXT ... ROWS ONLY` where applicable. |
| Oracle Database (versions supporting row-limiting clause) | `ORDER BY id FETCH FIRST 20 ROWS ONLY` | Older versions may use other limiting techniques like `ROWNUM`. |
| DBMSs supporting standard SQL row limiting | `ORDER BY id FETCH FIRST 20 ROWS ONLY` | Check version and parameter support of the specific DBMS. |

Even when SQL includes `LIMIT`, the DBMS may still have to **filter, join, or sort many rows** before picking 20 rows. Limiting output rows **is not equivalent** to an absolute cap on rows scanned by the server in the query plan. Performance still depends on indexes, filters, sort order, and the execution plan.

### `LIMIT` Without `ORDER BY` Can Be Unstable

```sql
SELECT id FROM orders LIMIT 20;
```

This requests **any 20 rows** satisfying the condition according to the execution plan. The order of appearance can change with indexes, data, and query plans. For display UIs or pagination, always specify an appropriate `ORDER BY`, ideally including a unique key to avoid ambiguous ordering when multiple rows share the same sort value.

## 5. How Does `fetchSize` Affect Performance and Memory?

To visualize, suppose a query returns **100,000 rows**. If the driver actually receives data in batches, fetch size affects the trade-off between the number of fetch trips and the buffer size per trip.

| Illustrative `fetchSize` | Ideal Fetch Trips if Exactly `n` Rows/Trip | Potential Benefit | Potential Cost |
|---:|---:|---|---|
| 1 | 100,000 | Very few rows buffered per trip | Too many fetch trips, increasing latency/network overhead |
| 100 | 1,000 | Relative balance between trip count and buffering | Needs tuning based on row size |
| 1,000 | 100 | Fewer round-trips | One trip may hold considerable data in RAM |
| 10,000 | 10 | Very few theoretical fetch trips | Large buffer, risk of higher heap usage |

**The numbers in the table are only illustrative arithmetic**, not predictions of actual network trips: the driver may prefetch more, transfer data by byte size, use protocol compression, or load the entire result regardless of hints. A row with a few integer columns differs vastly in size from a row with large JSON/CLOB data; `fetchSize=1000` **does not mean** the buffer always uses a fixed amount of RAM.

### Choosing `fetchSize` Too Small

If the driver uses a server cursor and each fetch waits on the network, too small a size can increase total time due to excessive round-trips. The impact is especially clear on high-latency links. Measuring throughput and fetch trips reveals whether this happens on a specific driver.

### Choosing `fetchSize` Too Large

Each fetch may need to buffer many rows, especially when rows contain large text, JSON, or binary columns. That can increase peak memory or time until the application can process the first row. **Increasing `fetchSize` does not always speed things up**; consider application processing speed, network bandwidth, and driver behavior.

### `fetchSize` Cannot Save an Algorithm That Loads Every Row into a `List`

```java
List<Order> result = new ArrayList<>();
while (rows.next()) {
    result.add(mapOrder(rows));
}
return result;
```

Even if the JDBC driver genuinely fetches in batches of 100 rows, the snippet above still keeps **all `Order` objects** in `result` until returning. If the goal is processing large datasets with bounded memory, consider processing row-by-row or in batches inside the `ResultSet` scope, writing to a destination in chunks, or paginating with SQL queries. Never return a `ResultSet`/`Stream` still tied to a connection without designing a clear resource-closing contract.

## 6. Driver Dependencies: `fetchSize` Can Be Ignored

This is a common source of error when a program runs on one DBMS and the team assumes the configuration works identically on another.

### PostgreSQL JDBC: Cursors and Transactions

With the PostgreSQL JDBC driver, to fetch results in batches based on a server-side cursor in common cases, the application typically needs the **connection in `autoCommit=false` mode**, a **forward-only `ResultSet`**, a positive fetch size, and the driver's cursor-support conditions satisfied. If `autoCommit=true` in a situation where the driver cannot maintain a cursor across batches, the driver may load results using another mechanism instead of batch streaming.

```java
// Example tailored specifically for PostgreSQL JDBC driver and local transaction.
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (PreparedStatement statement = connection.prepareStatement(
             "SELECT id, payload FROM events ORDER BY id",
             ResultSet.TYPE_FORWARD_ONLY,
             ResultSet.CONCUR_READ_ONLY)) {

        statement.setFetchSize(500);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                consumeEvent(rows.getLong("id"), rows.getString("payload"));
            }
        }
    }

    connection.commit();
}
```

This snippet illustrates **conditions to enable a cursor**, not a full production transaction helper. Real applications need a rollback branch on errors, handling of uncertain commit outcomes, and restoring connection state if needed before returning to the pool. Use this self-managed transaction pattern only when the application truly owns the local transaction; if a framework/JTA manages transactions, use the framework's integration mechanism.

**Important:** Do not commit mid-loop when the cursor depends on an open transaction; committing can close the cursor, making the `ResultSet` unreadable afterward. Avoid prolonging transactions when per-row processing takes long operations or external service calls.

### MySQL Connector/J: Cursor/Streaming Modes Depend on Configuration

MySQL Connector/J has its own result-processing modes. In common configurations, using **cursor-based fetching** with a positive fetch size may require enabling `useCursorFetch` and prepared-statement conditions per the driver documentation for the version in use. Other versions/settings support Connector/J's own streaming mode, which may use a special fetch size value and **is not standard JDBC behavior applicable to all drivers**.

Therefore, do not copy a `setFetchSize(100)` snippet from PostgreSQL to MySQL and assume data will load in 100-row batches. Check **Connector/J version, JDBC URL/DataSource options, statement type, transaction state, and result set mode**. The same hint can produce different buffering strategies.

### Oracle and SQL Server: Separate Buffering Mechanisms

Oracle JDBC has row prefetch/fetch size mechanisms; Microsoft JDBC Driver for SQL Server has adaptive buffering behavior and settings controlling how responses are handled. In each system, fetch size must be understood alongside driver documentation and query characteristics. **Setting fetch size does not guarantee all rows stream under an identical strategy across every DBMS.**

When supporting multiple DBMSs, keep result consumption and resource closing aligned with standard JDBC, while isolating driver-specific tuning into separate, measurable configuration.

## 7. `fetchSize`, `ResultSet`, and `Connection` Lifecycle

If the driver maintains a server-side cursor and fetches data in batches, `ResultSet` may depend on **the connection and transaction staying open**. This leads to several design rules:

1. **Keep `Connection`, `PreparedStatement`, and `ResultSet` alive throughout result consumption**; close them in reverse order after reading finishes.
2. **Do not prematurely commit/rollback or return the connection to the pool mid-loop** if the active cursor depends on that transaction state.
3. **Do not share an active `Connection`/`ResultSet` concurrently across multiple worker threads**, unless the driver and design explicitly support it.
4. **Do not prolong transactions arbitrarily** because cursors can hold snapshots, locks, or server resources. The trade-off between streaming and long transactions should be measured and designed per business needs.
5. **Do not return a `ResultSet` outside a `try-with-resources` block that closed the `Connection`**; map data in scope or return through a streaming API with transparent ownership and `close()` mechanism.

```mermaid
sequenceDiagram
    participant Java as Java worker
    participant JDBC as JDBC driver
    participant DB as DBMS
    Java->>JDBC: executeQuery()
    JDBC->>DB: Execute SELECT / open cursor if supported
    DB-->>JDBC: First rows
    loop While ResultSet.next()
        Java->>JDBC: next() + getXxx()
        opt Driver needs more data
            JDBC->>DB: Fetch next batch
            DB-->>JDBC: Next rows
        end
    end
    Java->>JDBC: ResultSet.close(), Statement.close()
    Java->>JDBC: End transaction if owned by application
    Java->>JDBC: Connection.close()
```

The key point is that **`fetchSize` is a mechanism for managing row transfer**, not a substitute for resource/transaction boundaries. If tuning a 20-row API accidentally keeps a transaction open for tens of seconds, the cost can far outweigh any memory savings.

## 8. When to Choose `fetchSize`, `maxRows`, or SQL Limits?

| Scenario | Preferred Tool | Explanation |
|---|---|---|
| Endpoint returning the top 20 products | SQL `ORDER BY ... LIMIT 20`/`FETCH FIRST ...` | Limits rows returned by DBMS; explicit ordering. |
| Exporting hundreds of thousands of rows | Driver-supported streaming/cursor + appropriate `fetchSize` | Needs to process all data while controlling buffering and fetch trips. |
| Tool with a rule never to show over 1,000 rows | `setMaxRows(1000)` as a JDBC guardrail; consider SQL LIMIT | Caps rows received by the application; SQL LIMIT can reduce data sent from server. |
| Pagination UI | SQL `LIMIT/OFFSET` or keyset pagination | `fetchSize` does not create pages and does not know total page count. |
| High-latency query due to network fetches | Measure and tune `fetchSize`, after verifying streaming actually works | Reduces round-trips if driver applies hint. |
| Heavy query due to missing index or large sort | Inspect execution plan, filters/indexes/SQL | Increasing `fetchSize` does not improve server query execution cost. |
| Small result of a few rows | Use default fetch first | Unnecessary tuning can make code more complex. |

### Large `OFFSET` Can Be Costly

```sql
SELECT id, created_at
FROM orders
ORDER BY created_at DESC, id DESC
LIMIT 50 OFFSET 500000;
```

The query above returns at most 50 rows, yet the DBMS may have to process/skip a huge number of preceding rows. For deep pagination, **keyset pagination** (querying onward from the key of the last row on the previous page) is often worth considering to cut cost and stay stable as data changes. This is a query strategy issue; `setFetchSize(50)` cannot solve the DBMS having to locate the page offset.

## 9. Process for Measuring and Tuning `fetchSize`

There is no single optimal `fetchSize` for every application. Proceed systematically:

1. **Define the goal:** lower memory, shorter completion time, fewer network round-trips, or higher throughput. Do not tweak a setting just because a query returns many rows.
2. **Separate row volume from transfer method:** if business logic needs 50 rows, limit in SQL first; if reading everything, measure fetch/streaming.
3. **Inspect driver and settings:** DBMS, JDBC driver version, `ResultSet` type, `autoCommit`, cursor/streaming settings, connection pool, and transaction manager.
4. **Measure a baseline:** time from `executeQuery()` to first row, total traversal time, peak heap, rows/sec, network/fetch trips, and connection hold time if measurable.
5. **Test a few meaningful values:** such as 50, 200, 1,000 depending on row size and bandwidth; keep SQL, dataset, and other conditions constant for valid comparison.
6. **Watch side effects:** pool wait times, long open transactions, locks, per-row processing latency, and GC pressure. For large queries, avoid building a `List` holding all data while measuring fetch size effects.
7. **Pick configuration from measured data:** make it configurable and re-test when upgrading drivers, changing schemas, or switching DBMSs.

### Minimal Test Pattern

```java
static long countRows(DataSource dataSource, int fetchSize)
        throws SQLException {
    String sql = "SELECT id FROM events ORDER BY id";
    long count = 0;

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {

        statement.setFetchSize(fetchSize);
        try (ResultSet rows = statement.executeQuery()) {
            while (rows.next()) {
                rows.getLong(1); // Read column to traverse entire result
                count++;
            }
        }
    }
    return count;
}
```

This pattern checks the **number of rows read** when changing the hint; it does not confirm streaming actually occurred or fully measure performance. With drivers like PostgreSQL, measurements may not reflect batch fetching unless cursor conditions are configured; design benchmarks around driver characteristics and proper transaction management.

## 10. Common Misunderstandings

**"`setFetchSize(100)` makes the query return only 100 rows."** False. It is a hint for fetch batch size; use `LIMIT` or `setMaxRows` when you need to limit row count.

**"`setMaxRows(100)` definitely makes SQL run as fast as `LIMIT 100`."** Cannot be assumed. `setMaxRows` may be applied by the driver client-side or server-side; check execution plans, driver behavior, and measurements.

**"Because the driver uses `fetchSize`, the application cannot run out of memory."** False. The driver may buffer differently than expected, and the application itself might accumulate all data into a `List`.

**"`getFetchSize()` tells how many rows each TCP trip actually receives."** False. It returns the hint value reported by JDBC; it is not a network traffic metric.

**"Using `LIMIT` without `ORDER BY` still returns the same 20 records every time."** Not guaranteed. Results can change depending on execution plans and data.

**"Setting `fetchSize` to the largest possible value is always best."** False. Huge buffers can spike RAM and GC; the right value depends on row size, network, and how the driver fetches data.

**"With a streaming cursor, closing the connection early still lets you read `ResultSet`."** False. `ResultSet` depends on the statement/connection and possibly an open transaction.

**"All drivers support streaming the same way."** False. Check the documentation, version, and options of the specific JDBC driver.

## 11. Applied Scenarios

**Scenario A:** A table has 1,000,000 rows; the API displays only the 20 newest rows. Should you use `setFetchSize(20)` or an SQL limit? → Use a stable `ORDER BY` with `LIMIT 20`/equivalent syntax. `fetchSize` can stay at default, since the main goal is reducing result rows.

**Scenario B:** A job must process all 1,000,000 rows, but heap is limited. Can `setMaxRows(500)` be used to "read incrementally"? → No, because it discards rows after the 500th row. Look for driver-supported streaming/cursor mechanisms with an appropriate `fetchSize`, or checkpointed batching.

**Scenario C:** The PostgreSQL driver has `setFetchSize(100)` set, yet memory keeps growing when reading many rows. What should be checked? → Check `autoCommit`, `ResultSet` type, server-side cursor conditions, driver version, and whether the application is collecting all DTOs into a collection.

**Scenario D:** Is `setMaxRows(100)` together with `setFetchSize(1000)` always valid? → Not necessarily. Some drivers may reject a fetch size larger than the max rows limit; choose compatible values and check support.

**Scenario E:** `SELECT ... LIMIT 20 OFFSET 500000` is too slow. Does increasing `fetchSize` to 5000 fix the root cause? → No. Inspect the execution plan, indexes, filters, and consider keyset pagination, because the cost of locating the page lies on the DBMS side.

**Scenario F:** A streaming job over 500,000 rows keeps a transaction open and calls a 2-second HTTP API per row. What is concerning? → The transaction/connection is held for a very long time, risking pool exhaustion and DBMS resource contention. Redesign to separate reading, checkpointing/batching, external processing outside the DB, and proper recovery mechanisms.

## Takeaways

In JDBC, **`fetchSize` tunes how the driver may fetch data in batches**, **`setMaxRows` caps how many rows the application receives from a statement**, and **`LIMIT`/`FETCH FIRST` limits results at the SQL/DBMS layer**. Do not use fetch size for pagination, do not expect maxRows to always optimize server queries, and do not infer streaming from a single API call. To achieve stable performance, choose SQL syntax matching the business data actually needed, verify driver cursor support, keep resources/transactions alive within proper scopes, and measure time, memory, and network usage under real workloads.
