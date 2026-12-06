# Distinguishing Pagination, Result Limiting, and Chunked Data Fetching in JDBC

## 1. Why distinguish these three techniques?

When a Java application uses **JDBC (Java Database Connectivity)** to query a relational database, a table can contain millions of records. If the application requests all data at once, it may encounter long response times, transfer many bytes over the network, consume excessive memory, or hold a database connection for too long.

Three techniques often appear in the same problem, yet they answer **three different questions**:

1. **Pagination:** Out of the entire dataset matching the condition, **which slice** does the user or task currently need? For example, page 3 containing 50 orders.
2. **Result limiting:** **How many rows at most** is each query allowed to return? For example, a request receives at most 100 orders.
3. **Fetching in batches/chunks:** When iterating over a `ResultSet`, **how large or small are the batches in which the JDBC driver fetches rows from the database**? For example, hinting to fetch around 200 rows per batch.

Pagination and result limiting are typically expressed in **SQL**. Chunked data fetching is typically tuned via **`Statement.setFetchSize(int)`** in JDBC. These mechanisms can be used together, but they do not replace one another.

```mermaid
flowchart TD
    A[(Large data table)] --> B[WHERE: filter eligible rows]
    B --> C[ORDER BY: deterministic ordering]
    C --> D[SQL LIMIT/OFFSET or keyset: select page and limit]
    D --> E[JDBC Driver: retrieve data using fetch strategy]
    E --> F[ResultSet.next: Java processes row by row]
```

The diagram illustrates the logical role of each step. The database optimizer may execute physical operators differently to save resources; the diagram should not be treated as a fixed SQL execution plan.

## 2. Quick comparison table

| Criterion | Pagination | Result limiting | Chunked data fetching |
| --- | --- | --- | --- |
| Primary question | Which group of records is needed? | What is the maximum number of records in the result? | How does the driver retrieve data in batches? |
| Common tools | `LIMIT ... OFFSET ...`, `OFFSET ... FETCH`, keyset/cursor | `LIMIT`, `FETCH FIRST`, `Statement.setMaxRows` | `Statement.setFetchSize`, `ResultSet.setFetchSize` |
| Selects a page position? | Yes | No, if only setting maximum row count | No |
| Can reduce the number of rows the query returns? | Yes, when SQL selects a single page | Yes | Does not by itself change the total row count of the query |
| Can affect the number of network round trips? | Indirectly, because fewer rows | Indirectly, because fewer rows | Possible, depending on driver and cursor mode |
| Requires a stable `ORDER BY`? | **Yes**, if consistent pages are desired | Recommended when determining which rows are kept | Not used to decide ordering |
| Primary effect | Data navigation | Result size control | Resource and data-transfer tuning |

An easy rule to remember: **`LIMIT 100`** states that at most 100 rows are returned; **`OFFSET 200 LIMIT 100`** states to skip the first 200 rows in the chosen order and then return at most 100; whereas **`setFetchSize(100)`** only hints how the driver reads data from the `ResultSet` and does not mean the query returns only 100 rows.

## 3. Pagination: selecting an ordered slice of the result set

### 3.1. Pagination using `LIMIT` and `OFFSET`

Suppose the `orders` table has a primary key `id`, a status `status`, and many orders. The UI displays 20 orders per page, with a 0-based page index.

```sql
-- Example of common syntax in PostgreSQL/MySQL.
SELECT id, status, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY id DESC
LIMIT 20 OFFSET 40;
```

Given the filtered and ordered rows, the query above fetches **page 3**: it skips the first 40 rows, then returns at most 20 rows. The general formula:

```text
offset = pageIndex * pageSize
pageIndex: 0, 1, 2, ...
pageSize:  maximum number of rows per page
```

`ORDER BY id DESC` establishes a deterministic order because `id` is unique. If sorting only by a column that can have duplicate values, such as `created_at`, add a unique key as a tie-breaker: `ORDER BY created_at DESC, id DESC`. Without a stable `ORDER BY`, a record may appear on different pages even when the data has barely changed.

Another SQL syntax alternative is:

```sql
SELECT id, status, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY id DESC
OFFSET 40 ROWS FETCH NEXT 20 ROWS ONLY;
```

Support for `LIMIT`, `OFFSET ... FETCH`, parameter binding, and optimization depends on the database management system. JDBC does not automatically translate every SQL pagination dialect into a common syntax across all drivers.

### 3.2. JDBC example with `PreparedStatement`

When `pageIndex`, `pageSize`, and `status` vary per request, use parameters so user input is not concatenated into the SQL string:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class OrderPageReader {
    public static void printPage(Connection connection,
                                 String status,
                                 int pageIndex,
                                 int pageSize) throws SQLException {
        if (pageIndex < 0 || pageSize < 1 || pageSize > 200) {
            throw new IllegalArgumentException("Invalid pagination parameters");
        }

        long offset = (long) pageIndex * pageSize;

        // Example for a DBMS that supports LIMIT/OFFSET with JDBC parameters.
        String sql = """
            SELECT id, status, total_amount
            FROM orders
            WHERE status = ?
            ORDER BY id DESC
            LIMIT ? OFFSET ?
            """;

        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, status);
            statement.setInt(2, pageSize);
            statement.setLong(3, offset);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    long id = rows.getLong("id");
                    System.out.println("Order: " + id);
                }
            }
        }
    }
}
```

The snippet receives an already-open `Connection` and assumes the table and columns match the SQL. Converting to `long` before computing the offset helps avoid `int` multiplication overflow. The `pageSize <= 200` limit is an example of an application rule; the actual value must be decided by product requirements and system resources.

**Pagination does not mean loading all rows into Java and discarding the rest.** Proper code passes page boundaries into SQL so the database decides which rows belong to that page.

### 3.3. Limitations of deep pages

`OFFSET` is easy to use for pages 1, 2, and 3, but `OFFSET 500000 LIMIT 20` can force the database to scan, sort, or skip a large number of rows before delivering the 20 needed rows. The degree of impact depends on indexes, the execution plan, filter conditions, and the DBMS.

Beyond performance, data changing between requests can also cause `OFFSET` pages to **duplicate or miss rows**. For example, a new order appears at the top of the list before the user loads the next page, shifting the remaining positions downward.

## 4. Key-based pagination (keyset/cursor pagination)

For very long lists that are scrolled continuously and have a deterministic key order, **keyset pagination** is often better suited than a large OFFSET.

Suppose the list is ordered by `id DESC`, and the last row of the previous page has `id = 8700`. To fetch the next page:

```sql
SELECT id, status, total_amount
FROM orders
WHERE status = 'PAID' AND id < 8700
ORDER BY id DESC
LIMIT 20;
```

The marker (`8700`) defines a **key-value boundary**, rather than a number of rows to skip. When using JDBC, the value `8700`, status, and page size should be supplied via `PreparedStatement`.

With a composite order `created_at DESC, id DESC`, the next-page condition must also use **the same keys and the same sort directions**:

```sql
SELECT id, created_at, status
FROM orders
WHERE status = ?
  AND (created_at < ? OR (created_at = ? AND id < ?))
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

The application binds the timestamp of the last row from the previous page to both `created_at` parameters, binds the last `id` to the next parameter, and binds the page size to the final parameter. The example assumes `created_at` is **NOT NULL** and `id` is unique; conditions involving `NULL` or other sort directions must be written accordingly.

A common advantage of keyset pagination is its ability to leverage an appropriate index and avoid skipping a huge offset. Keyset also reduces some page-shift artifacts caused by new data inserted before the boundary. However, if records are deleted, sort values are modified, or filter conditions change, the page set can still differ between requests; keyset **does not automatically provide a consistent snapshot**.

| Criterion | OFFSET pagination | Keyset pagination |
| --- | --- | --- |
| Navigating to page 50 | Convenient | Requires a cursor/key constraint to the corresponding position |
| Sequential forward traversal | Easy to use, though deep pages can be costly | Often efficient when an appropriate index exists |
| New data inserted at the top of the list | Can shift page positions | Usually less prone to shifting before the cursor |
| Ordering requirements | Deterministic order, tie-breaker recommended | Deterministic order and cursor with all key values |
| Typical use cases | Admin tables with page numbers | Feeds, transaction history, cursor-based continuation |

## 5. Result limiting: setting a ceiling on returned rows

Result limiting can be used simply to protect an API or avoid loading more data than can be processed. If selecting a specific page is not needed, SQL row-limiting syntax can be used:

```sql
SELECT id, status
FROM orders
WHERE status = 'PAID'
ORDER BY id DESC
LIMIT 100;
```

The query returns at most the first 100 rows in the requested order. When `OFFSET` is added, this limit becomes part of pagination.

### 5.1. `Statement.setMaxRows(int)`

JDBC also provides a limit at the `Statement` object level:

```java
try (Statement statement = connection.createStatement()) {
    statement.setMaxRows(100);

    try (ResultSet rows = statement.executeQuery(
            "SELECT id, status FROM orders ORDER BY id DESC")) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

`setMaxRows(100)` requests that any `ResultSet` produced by the `Statement` contain at most 100 rows; `setMaxRows(0)` removes this limit. When there is a risk of exceeding the `int` limit, JDBC also offers `setLargeMaxRows(long)` on supporting drivers/APIs.

A key distinction: JDBC establishes a **contract on the row count of the result**, whereas whether the driver translates the limit into SQL on the server, uses a proprietary protocol, or enforces it inside the driver is an implementation detail. Consequently, `setMaxRows` **is not a guarantee** that the database only reads or processes at most 100 rows. For server-side query optimization, use the appropriate SQL limiting syntax and inspect the execution plan when needed.

For example, if the SQL requests `LIMIT 50` but code calls `statement.setMaxRows(30)`, the JDBC result can be capped at 30 rows. Mismatched settings cause displayed pages to have fewer rows; unify the source of truth for page size.

### 5.2. A row limit is not a time or size limit

A query returning 10 rows can still aggregate millions of records, sort a large table, or run for a long time. Likewise, 10 rows containing large BLOB columns can occupy significant memory. Therefore, row limits should be paired with appropriate column projection, indexes, timeouts, payload-size controls, and access control when the problem requires them.

## 6. Chunked data fetching: what does `setFetchSize` do?

In JDBC, code typically iterates over a `ResultSet` with `next()`. However, **each call to `next()` does not mean the driver sends a network request to fetch exactly one row**. Depending on configuration, the driver may prefetch multiple rows, use a server-side cursor, or read the entire result.

`Statement.setFetchSize(int)` is a **hint** to the driver about how many rows to retrieve when more rows are needed for the `ResultSet`:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public class OrderScanner {
    public static void scanPaidOrders(Connection connection)
            throws SQLException {
        String sql = """
            SELECT id, status
            FROM orders
            WHERE status = ?
            ORDER BY id
            """;

        try (PreparedStatement statement = connection.prepareStatement(
                sql, ResultSet.TYPE_FORWARD_ONLY, ResultSet.CONCUR_READ_ONLY)) {
            statement.setString(1, "PAID");
            statement.setFetchSize(200);

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    long orderId = rows.getLong("id");
                    processOrder(orderId);
                }
            }
        }
    }

    private static void processOrder(long id) {
        // Example: process each ID immediately instead of storing all rows in a List.
        System.out.println(id);
    }
}
```

The example above **does not paginate** because the SQL has no page-selection condition; nor does it **limit the total row count**. If there are 250,000 paid orders, the application can still iterate through all 250,000 rows. The value `200` only expresses a hint on how to retrieve data in chunks.

Key points to remember:

- `setFetchSize(200)` **does not limit the result to 200 rows**, does not automatically append `LIMIT 200`, and does not turn the query into page 1.
- Depending on the driver, `autoCommit` mode, cursor type, and DBMS capabilities, the fetch size may be applied, adjusted, or ignored. Some drivers require additional conditions to enable true cursor/streaming mode.
- A small fetch size can reduce the number of rows held per batch while increasing network round trips; a large fetch size can reduce round trips while increasing buffered data. There is no single universal optimal number.
- `ResultSet.setFetchSize(int)` can also set the hint on a specific `ResultSet`. `fetchSize = 0` usually means the driver chooses its default per the JDBC contract; it does not mean forcing single-row fetching.
- Iterating with `ResultSet.next()` and processing row by row prevents **Java code from accumulating everything in memory**, but does not prove the driver is not buffering the entire result. Actual driver behavior must be verified.

### 6.1. Illustrating the independence of fetch size

Suppose the SQL query already limits results to 1,000 rows, and we call `setFetchSize(200)`:

```java
String sql = "SELECT id FROM orders ORDER BY id LIMIT 1000";

try (Statement statement = connection.createStatement()) {
    statement.setFetchSize(200);
    try (ResultSet rows = statement.executeQuery(sql)) {
        while (rows.next()) {
            // Process at most 1,000 rows per the SQL result.
        }
    }
}
```

**SQL sets the 1,000-row ceiling; JDBC hints at fetching in batches of 200 rows.** One cannot assert there will be exactly 5 network trips, because the driver may choose a different buffering, transport, or optimization mechanism.

If `LIMIT 1000` is removed while `setFetchSize(200)` is kept, the total rows can become the entire query result. If `LIMIT 1000` is kept while `setFetchSize(200)` is removed, the 1,000-row limit still applies; the driver decides the fetch strategy.

## 7. How does a single system use all three?

Suppose a service needs to read page 6 of order history, with at most 50 rows per page. The network link has noticeable latency, so we try hinting a fetch size of 25:

```java
int pageIndex = 5; // 0-based.
int pageSize = 50;

String sql = """
    SELECT id, created_at, total_amount
    FROM orders
    ORDER BY created_at DESC, id DESC
    LIMIT ? OFFSET ?
    """;

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setInt(1, pageSize);
    statement.setLong(2, (long) pageIndex * pageSize);

    statement.setFetchSize(25);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getLong("id"));
        }
    }
}
```

In this example, each mechanism is responsible for one job:

| Component | Value | Meaning |
| --- | --- | --- |
| `ORDER BY created_at DESC, id DESC` | Ordering with tie-breaker | Deterministically positions rows within the current dataset |
| `OFFSET 250` | Skip the first 250 rows | Selects page 6 |
| `LIMIT 50` | At most 50 rows | Limits page size in SQL |
| `setFetchSize(25)` | Hint to fetch 25 rows per batch | Tunes the driver's data-reading strategy; does not change the page |

There is no need to set `setMaxRows(50)` if SQL and the application already enforce `LIMIT 50`, unless there is a specific reason to add a JDBC-level cap and driver behavior has been tested.

## 8. When should you paginate, and when should you stream in chunks?

### 8.1. List-display APIs

For transaction list screens, a query typically needs to return **one small page**, along with `hasNext` or `nextCursor`. SQL pagination is the primary mechanism. Only tune fetch size if a benefit has been measured on the actual driver and query.

If the UI only needs to know **whether there is a next page**, you can request `pageSize + 1` rows and display at most `pageSize` rows:

```sql
-- pageSize = 20: request at most 21 rows to determine hasNext.
SELECT id, status
FROM orders
WHERE status = 'PAID'
ORDER BY id DESC
LIMIT 21;
```

If 21 rows are actually received, `hasNext = true` and the 21st row is **not** included in the displayed page. This approach often avoids running `COUNT(*)` on every request just to know whether more rows remain. If the product requires exact total page counts, an appropriate counting strategy suited to the data and system load is still needed.

### 8.2. Large exports or batch processing

If a task must process an entire large set, such as exporting 2 million orders to a file, a small UI page is not enough. There are two common approaches:

1. **Stream the `ResultSet`** using forward-only/read-only and a fetch size properly configured for the driver, processing each row as it is read.
2. **Split the task into multiple keyset queries**, reading a bounded chunk each time and saving a cursor/checkpoint, then looping until no rows remain.

The first approach can simplify query logic, but risks holding a cursor, connection, or transaction open for a long time. The second approach gives explicit control over individual query size, checkpoints, and restarts, though the application must clearly define data boundaries, key ordering, and rules for handling data changes. `setFetchSize` only relates to **how the driver transfers data for a single query**; it does not automatically create business checkpoints or split a task into multiple SQL queries.

## 9. Factors that determine real-world performance

### 9.1. Indexes, ordering, and filter predicates

SQL with a small `LIMIT` can still be slow if the database must filter or sort a very large amount of data. For a common query:

```sql
SELECT id, status, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY id DESC
LIMIT 50;
```

An appropriate index on the filter and sort columns (for instance, the `(status, id)` pair if suitable for the DBMS and write workload) **can** help the query select rows faster. Use the DBMS's own `EXPLAIN`/execution plan tools to verify; do not conclude an index will always be used from column names alone.

### 9.2. Row width and processing work

Fetching 50 rows that contain long text columns or BLOBs can still be expensive. Select only the needed columns rather than defaulting to `SELECT *`. When reading large volumes, process and write output row by row or in small groups rather than collecting everything into a large `List` if business logic does not require it.

### 9.3. Connections, timeouts, and transactions

Cursors/streaming can hold server-side database resources for the entire traversal duration. Some drivers require specific transaction configuration to genuinely fetch in chunks; changing `autoCommit` without understanding transaction ownership can affect other operations on the same connection. Ensure `ResultSet`, `Statement`, and `Connection` are closed with proper lifecycles, and configure timeouts and cancellation handling appropriate for the environment.

### 9.4. Consistency while data is changing

When reading multiple pages across multiple transactions, data may be inserted, updated, or deleted between reads. `ORDER BY` establishes order, **not a locked snapshot of the data**. If a workflow requires the exact same set of records from start to finish, design a snapshot/fixed predicate, point-in-time watermark, or transaction with an appropriate isolation level; this choice must weigh connection hold times and DBMS overhead.

## 10. Common misconceptions

| Misconception | Accurate explanation |
| --- | --- |
| `setFetchSize(100)` means fetching a 100-row page | Fetch size is only a hint to the driver; SQL defines the page and total rows |
| Every `ResultSet.next()` makes one network request | Drivers can often buffer/prefetch multiple rows; behavior varies by driver |
| `LIMIT 20` guarantees the query runs very fast | The DBMS may still need to read, filter, or sort a lot of data |
| Using `setMaxRows(100)` is guaranteed to equal server-side `LIMIT 100` | Received row count is capped, but where and how the driver applies it may differ |
| Large `OFFSET` always has low cost because only 20 rows are received | The server may still need to scan or skip very many rows |
| `ORDER BY` is unnecessary because the database returned the right order last time | Order is not guaranteed unless SQL specifies it |
| Keyset alone gives a consistent snapshot | Data changes and concurrent transactions can still alter results across queries |
| Setting fetch size to the maximum is always better | Can increase memory usage and buffer retention time, depending on driver |
| Iterating row by row in Java guarantees low memory usage | The driver may still buffer the entire result if streaming is not actually enabled |

## 11. Choosing by objective

| Need | Primary mechanism | Implementation guidance |
| --- | --- | --- |
| Screen displaying 20–100 records/page | SQL pagination | Sort by a deterministic key; cap `pageSize` |
| Continuously scrolled list with deep pages | Keyset/cursor pagination | Use key predicates and a suitable index |
| API allowed to return at most N rows | SQL result limit; optionally add `setMaxRows` when needed | Do not confuse with fetch size |
| Query with millions of results to process completely | Streaming/cursor with suitable fetch size, or multiple keyset queries | Verify driver behavior and manage resources |
| Periodic data sync needing recovery after failure | Split task by keyset and checkpoints | Persist cursor after successfully processing a chunk |
| Query returns few rows yet is still slow | Optimize SQL, filter predicates, and indexes | Inspect the execution plan, not just lowering fetch size |

## 12. Self-check questions

**Question 1.** A query returns 10,000 rows, and `statement.setFetchSize(100)` is called before `executeQuery`. How many rows at most will Java read? **Answer:** It can still read all 10,000 rows; fetch size does not set a ceiling on total rows.

**Question 2.** What does `LIMIT 50 OFFSET 100` mean? **Answer:** After applying SQL filtering and ordering, skip the first 100 rows and return at most the next 50 rows. A deterministic `ORDER BY` is needed for stable pages.

**Question 3.** If `setMaxRows(30)` is set while the SQL has `LIMIT 50`, is the application guaranteed to receive all 50 rows? **Answer:** No. The `Statement`-level limit can restrict the `ResultSet` to at most 30 rows.

**Question 4.** When page 10,000 is slow, can increasing `setFetchSize` replace optimizing `OFFSET`? **Answer:** No. Fetch size affects how the driver retrieves results; the cost of locating and skipping preceding rows sits on the query/database side. Inspect the execution plan and consider keyset pagination.

**Question 5.** You need to process all orders while keeping memory usage relatively steady. What should you do? **Answer:** Process row by row or in small chunks; use a cursor/fetch size under conditions supported by the driver, or use multiple keyset queries with bounded row counts and checkpoints. Measure actual memory and resource hold times to verify.

## 13. Key takeaways

**Pagination** decides *which slice* of the result set is viewed; **result limiting** decides *at most how many rows* are returned; **fetch size** decides *how to hint the driver to transfer data in batches*. In JDBC, all three mechanisms can work together: SQL selects the right page and limits the row count, while the driver can optimize how the `ResultSet` is delivered to Java. For large-scale queries, performance and correctness also depend on indexes, stable ordering, driver behavior, transaction lifecycles, and data changing while reading.
