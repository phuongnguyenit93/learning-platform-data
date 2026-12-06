# Streaming Reads and Verifying Conditions Required by JDBC Drivers

When a query returns only a few dozen rows, a Java application can read the entire `ResultSet` into a `List` without noticeable trouble. With hundreds of thousands or millions of records, however, that approach can spike heap usage, trigger frequent garbage collection (*GC*), and eventually cause an `OutOfMemoryError`. One approach is to **read and process each row in a streaming fashion**, without holding the entire result set in application memory.

In **JDBC**, calling `ResultSet.next()` in a loop **is not enough to prove data is being transferred incrementally from the server**. Some drivers load or buffer the entire result before returning `ResultSet`; others require specific fetch size, transaction mode, or cursor type settings to truly read in chunks. Therefore, writing large-scale queries requires coordinating **row-by-row processing code**, **JDBC driver conditions**, **connection lifecycles**, and **resource testing**.

This lesson belongs to the **Large-scale Queries** chapter of the **JDBC** module, using standard APIs such as `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and `SQLException`. The content focuses on two questions: **how to process data with bounded memory** and **how to verify the driver is genuinely using the expected fetch/streaming mechanism**.

After this lesson, you will be able to:

- Distinguish **reading a `ResultSet` row by row**, **fetching in batches from the DB**, and **streaming a single LOB value in chunks**.
- Use `TYPE_FORWARD_ONLY`, `CONCUR_READ_ONLY`, and `setFetchSize(...)` in the right context.
- Recognize the differing implementation requirements in PostgreSQL JDBC, MySQL Connector/J, SQL Server JDBC, and Oracle JDBC.
- Write a row-by-row export job without constructing a `List` holding all results.
- Close resources promptly and avoid holding connections/transactions for too long when reading large datasets.
- Measure memory, timing, fetch count, and recoverability when a query is interrupted.

## 1. Three concepts commonly grouped together as "streaming"

Three processing layers must be separated:

| Layer | Goal | Example API or mechanism | What **must not** be inferred |
| --- | --- | --- | --- |
| **Row-by-row processing in Java** | Avoid accumulating all rows in a `List` | `while (rs.next()) { processRow(rs); }` | That the driver certainly did not preload the entire result |
| **Batched fetching via driver/DB** | Limit how much result data is buffered between server and client | `Statement.setFetchSize(n)`, server cursor, driver streaming mode | That every driver interprets `fetchSize` identically |
| **Streaming a large column value** | Read BLOB/CLOB in pieces without loading the whole LOB into `byte[]` or `String` | `getBinaryStream`, `getCharacterStream` | That the query's **rows** themselves are also fetched in batches |

Example loop:

```java
try (ResultSet rs = statement.executeQuery()) {
    while (rs.next()) {
        long id = rs.getLong("event_id");
        // Process id immediately without putting every row into a List.
    }
}
```

This snippet is sound at the **application layer** because it does not accumulate rows. However, before `executeQuery()` returns, the driver **may** have already received and stored a large portion or all of the data. To know whether driver memory is actually bounded, you must understand the capabilities and configuration of the driver in use.

### Two memory allocation models

```text
Approach A: collect all rows

DB -> JDBC -> ResultSet -> List<Row> containing millions of objects
                                    |
                              Heap grows with N

Approach B: row-by-row processing and batched fetching (when driver supports it)

DB -> cursor/fetch -> bounded driver buffer -> ResultSet.next()
                                                      |
                                              process/write output
                                                      |
                                              drop row reference
```

With approach B, the goal is to keep **memory proportional to buffer size and the active row**, rather than scaling linearly with total row count. This is a design goal to **measure and verify**, not a guarantee automatically provided by every `setFetchSize` call.

## 2. `TYPE_FORWARD_ONLY`, `CONCUR_READ_ONLY`, and `setFetchSize`

To express sequential read intent, `Connection.prepareStatement` provides an overload specifying `ResultSet` type and concurrency:

```java
String sql = "SELECT event_id, event_type FROM audit_event ORDER BY event_id";

try (PreparedStatement statement = connection.prepareStatement(
        sql,
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {

    statement.setFetchSize(256);

    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Process the current row, then move to the next.
        }
    }
}
```

Each option has its own meaning:

- **`TYPE_FORWARD_ONLY`**: requests a forward-only cursor. Avoids requiring backward or random-access scrolling, which can force the driver to buffer more data.
- **`CONCUR_READ_ONLY`**: indicates the application does not need to update rows through the `ResultSet`. This can allow the driver to take a simpler read path.
- **`setFetchSize(256)`**: provides a **hint** for how many rows to fetch per batch. A positive value is meaningful to many drivers, though a driver may interpret it differently or ignore it depending on context.

`setFetchSize` does not mean "cap returned rows at 256." If the query matches one million rows, the loop still iterates through all one million rows. Nor does it guarantee the driver allocates at most 256 objects; metadata, protocol buffers, column conversions, and driver internals all affect memory consumption.

### What does `fetchSize = 0` mean?

Per JDBC, `0` generally means the driver is free to pick its default fetch size. **Do not equate `0` with a fixed size or with streaming mode.** Some drivers buffer the entire result by default, whereas others apply adaptive fetching. Check the driver documentation and test your exact driver version for actual behavior.

Some drivers use **special values** (such as `Integer.MIN_VALUE` in MySQL Connector/J's proprietary streaming mode). That is a **driver-specific convention**, not a standard JDBC meaning for "negative fetch." Never apply one driver's trick blindly across every DBMS.

### Fetch size is not max rows or pagination

| API or approach | Effect | Equivalent to streaming? |
| --- | --- | --- |
| `setFetchSize(256)` | Hints how many rows the driver should fetch per batch | Not guaranteed; must verify |
| `setMaxRows(1000)` | Caps maximum rows in a result per JDBC support | Does not prove the 1,000 rows are fetched incrementally |
| `WHERE id > ? ORDER BY id` + page limit | Splits total data into multiple bounded queries | A **pagination** strategy, not one long cursor |
| `while (rs.next())` | Processes each `ResultSet` row sequentially | Only ensures the Java loop itself does not accumulate rows |

If the goal is to process a **finite amount** of data per request, pagination may be better suited than a long-running streaming query.

## 3. Streaming conditions vary across JDBC drivers

No single set of JDBC parameters guarantees identical streaming across PostgreSQL, MySQL, SQL Server, and Oracle. Common cases include:

| DB/driver | What to check | Limitations to remember |
| --- | --- | --- |
| **PostgreSQL JDBC (pgJDBC)** | For standard cursor fetch: `autoCommit = false`, `TYPE_FORWARD_ONLY`, `fetchSize > 0`, and statement/result meeting driver cursor rules | If any condition is missing, the driver may fetch the entire result; cursor is tied to the transaction and connection |
| **MySQL Connector/J** | Has distinct mechanisms: cursor-based fetch with settings such as `useCursorFetch=true` and positive fetch size; legacy streaming mode may use forward-only/read-only with `Integer.MIN_VALUE` | Verify version, server-side prepared statement capability, configuration, and each mode's constraints; do not mix mechanisms by guesswork |
| **Microsoft JDBC Driver for SQL Server** | Check response buffering strategies such as `responseBuffering=adaptive`, cursor type, and behavior on large columns | `setFetchSize` is not a promise of a server cursor or an exact memory cap for every result |
| **Oracle JDBC** | Check row prefetch/fetch size, result set type, and how the driver reads LOBs | `setFetchSize` can control prefetched row count, yet is not equivalent to a uniform streaming mode across all drivers |

**These items are checkpoints for verification, not copy-paste recipes for every version.** Drivers can change defaults, protocols, or property names across upgrades. For other databases, consult that driver's own documentation.

### PostgreSQL: why is `autoCommit = false` often essential?

With pgJDBC's cursor-based fetching mechanism, a server cursor needs to live inside a transaction. If the application leaves `autoCommit = true`, the transaction can end immediately upon statement execution under normal mode; the driver may skip the desired cursor fetch path and load the whole result.

A common pattern:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (PreparedStatement statement = connection.prepareStatement(
            "SELECT event_id FROM audit_event ORDER BY event_id",
            ResultSet.TYPE_FORWARD_ONLY,
            ResultSet.CONCUR_READ_ONLY)) {

        statement.setFetchSize(256);

        try (ResultSet rs = statement.executeQuery()) {
            while (rs.next()) {
                // Read sequentially without holding all rows.
            }
        }
    }

    connection.commit(); // End the read transaction.
}
```

This snippet shows the core conditions often noted in pgJDBC documentation, though it **lacks a rollback branch on failure**; see the complete example later. `setAutoCommit(false)` is not necessarily required by every driver. In PostgreSQL, keeping a read transaction open for a very long time can also hinder MVCC row-version cleanup, so apply appropriate time and volume limits.

### MySQL: two mechanisms easily confused

With **MySQL Connector/J**, distinguish:

1. **Cursor-based fetching** via driver cursor configuration, typically paired with `useCursorFetch=true`, server-side prepared statements, and a positive `setFetchSize(n)`.
2. **Streaming result set** via the proprietary mechanism that can require `TYPE_FORWARD_ONLY`, `CONCUR_READ_ONLY`, and `setFetchSize(Integer.MIN_VALUE)` on supporting versions.

Do not assume that merely adding `setFetchSize(100)` to a MySQL app using default settings switches it to cursor fetching. Nor should `Integer.MIN_VALUE` be placed into shared code meant for PostgreSQL or Oracle. Pick **one mechanism confirmed by your driver version's documentation**, and run integration tests inspecting memory and connection behavior.

In some Connector/J streaming modes, while a large `ResultSet` remains open, the connection may be tied up reading the rest of the result; executing another query on the **same connection** may be rejected or require the earlier result to be closed/consumed per driver policy. That is why you should not hold an open streaming `ResultSet` while firing extra per-row lookup queries on that same connection.

### SQL Server and Oracle: do not extrapolate from fetch size

Microsoft JDBC Driver offers response-buffering choices, while Oracle JDBC uses row prefetching. Even though both can read large results efficiently, `statement.getFetchSize()` returning a positive number **does not prove** the server is holding a cursor with the same semantics as pgJDBC. Queries with LOB columns, special cursor types, or different getter calls can behave differently in memory.

In every case, do not check only a configuration property. Monitor heap/driver memory, rows processed before memory grows, DB round trips, and connection state upon early close.

## 4. Designing queries so streaming makes sense

Suppose a sales system needs to export a large set of orders. Illustrative table:

```sql
CREATE TABLE sales_order (
    order_id     BIGINT PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL,
    order_status VARCHAR(20) NOT NULL
);
```

Export SQL ordered by primary key:

```sql
SELECT order_id, customer_id, total_amount, order_status
FROM sales_order
WHERE order_id > ?
ORDER BY order_id;
```

This SQL is **parameterized**: the caller passes the starting key instead of concatenating values into the query string. `ORDER BY order_id` provides a deterministic order by unique key within a single execution, useful for validation, file output, and key-based resume design.

Remember: **streaming reduces client-side buffering needs; it does not make slow server-side SQL fast**. If the query has an unindexed `ORDER BY`, `DISTINCT`, `GROUP BY`, wide `JOIN`, or large sort, the DB may still process substantial data before yielding the first row. Query plans, indexes, row width, and column count always matter.

### What to prepare before reading millions of records

- Select only **the columns needed for export**; avoid `SELECT *` when BLOB/CLOB or unrelated columns exist.
- Use business `WHERE` filters to narrow the scanned dataset.
- Choose a meaningful `ORDER BY` when ordered output is required; add matching indexes where justified.
- Never issue an extra `SELECT` **per row** (*N+1 queries*) while keeping a large cursor open.
- Plan the sink: file, network stream, aggregator, or pipeline; never call `.toList()` on the entire result if saving memory is the goal.
- Define task cancellation and connection cleanup when the client disconnects mid-stream.

## 5. Complete JDBC example: row-by-row CSV export without a `List`

The following example uses Java 17+, a preconfigured `DataSource`, and a caller-supplied `Writer`. It pulls rows one by one from `ResultSet`, writes CSV, and drops references after processing. The code uses `TYPE_FORWARD_ONLY`, `CONCUR_READ_ONLY`, `setFetchSize(256)`, and an explicit read transaction for compatibility with drivers requiring `autoCommit = false` for cursor fetch.

Illustrative file `OrderCsvExporter.java`:

```java
import java.io.IOException;
import java.io.Writer;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class OrderCsvExporter {
    private static final String SQL = """
            SELECT order_id, customer_id, total_amount, order_status
            FROM sales_order
            WHERE order_id > ?
            ORDER BY order_id
            """;

    private static final int FETCH_SIZE = 256;

    private final DataSource dataSource;

    public OrderCsvExporter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource, "dataSource");
    }

    // Writer is owned by the caller; this method does not close Writer.
    public long exportAfter(long lastSeenId, Writer output)
            throws SQLException, IOException {

        if (lastSeenId < 0) {
            throw new IllegalArgumentException("lastSeenId must be nonnegative");
        }
        Objects.requireNonNull(output, "output");

        try (Connection connection = dataSource.getConnection()) {
            // Hint for driver/DB; verify actual support.
            connection.setReadOnly(true);
            connection.setAutoCommit(false);

            try {
                long exported = 0;

                try (PreparedStatement statement = connection.prepareStatement(
                        SQL,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {

                    statement.setLong(1, lastSeenId);
                    statement.setFetchSize(FETCH_SIZE);

                    try (ResultSet rs = statement.executeQuery()) {
                        output.write(
                                "order_id,customer_id,total_amount,order_status\r\n");

                        while (rs.next()) {
                            long orderId = rs.getLong("order_id");
                            long customerId = rs.getLong("customer_id");
                            BigDecimal amount = rs.getBigDecimal("total_amount");
                            String status = rs.getString("order_status");

                            if (amount == null || status == null) {
                                throw new SQLException(
                                        "Unexpected NULL in non-null order fields");
                            }

                            // Build only one CSV row at a time.
                            output.write(Long.toString(orderId));
                            output.write(',');
                            output.write(Long.toString(customerId));
                            output.write(',');
                            output.write(amount.toPlainString());
                            output.write(',');
                            output.write(csvText(status));
                            output.write("\r\n");
                            exported++;
                        }
                    }
                }

                output.flush();
                connection.commit(); // End read-only transaction.
                return exported;
            } catch (SQLException | IOException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static String csvText(String text) {
        // Quote and double embedded quotes to preserve CSV syntax.
        return "\"" + text.replace("\"", "\"\"") + "\"";
    }
}
```

Example caller creating a file via `java.nio.file`:

```java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

OrderCsvExporter exporter = new OrderCsvExporter(dataSource);
Path target = Path.of("orders-export.csv");

try (BufferedWriter writer = Files.newBufferedWriter(
        target, StandardCharsets.UTF_8)) {
    long rows = exporter.exportAfter(0L, writer);
    System.out.println("Exported rows: " + rows);
}
```

When writing CSV from untrusted data to be opened in spreadsheet software, the application also needs a policy against *CSV formula injection* for text fields beginning with characters interpreted as formulas by spreadsheets. `csvText` above only guarantees **CSV syntax**, not formula sanitization or a complete encoding policy for every export application.

### What makes this example memory-efficient?

1. No `List<OrderRow>` holding all rows is created.
2. Each iteration reads a few fields and writes immediately to `Writer`.
3. `ResultSet` closes before the statement; the statement closes before the transaction ends.
4. `setFetchSize(256)` signals a batched-fetch request, though it **only reduces driver buffering if the driver/DB satisfies its prerequisites**.
5. `Writer` can be a file-backed `BufferedWriter`; if the caller passes a `StringWriter`, **the entire CSV still sits in memory**, defeating the heap-saving goal.

CSV output is also a side effect **outside the JDBC transaction**. If the DB connection drops halfway through writing the file, `connection.rollback()` does not erase the half-written file. In production systems, write to a **temporary file**, rename/mark "complete" only after full reading and flushing succeed, and clean up the temporary file on error. Handle ambiguous failures near completion and OS temporary-file rules carefully.

### Why use `connection.setReadOnly(true)`?

`Connection.setReadOnly(true)` is a **read-only intent hint**, not a guarantee that the DB forbids writes or enables streaming automatically. Some drivers/DBs may not support changing this property in certain transaction states. The example calls it before `setAutoCommit(false)` and before the query; if your environment does not support it, use driver-appropriate configuration instead of treating it as mandatory for streaming.

`setAutoCommit(false)` in this example is an explicit choice to support drivers requiring a transaction for server cursors (notably pgJDBC). It also carries a cost: holding a transaction open throughout file writing. For MySQL/SQL Server/Oracle, exact requirements may differ. **Do not turn an example into a universal rule without consulting driver documentation.**

## 6. Streaming LOB data: a different kind of streaming

Row-by-row streaming is not enough if a **single row** contains a 500 MB BLOB. `ResultSet.getBytes(...)` can allocate a huge array; `getString(...)` on a long CLOB can create a huge string. When streaming raw content to a file or network stream, you can use:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.sql.ResultSet;

// rs is positioned on a row with a BLOB column named payload.
// destination is an OutputStream opened by the caller for this row.
try (InputStream input = rs.getBinaryStream("payload")) {
    if (input != null) {
        input.transferTo(destination);
    }
}
```

`getBinaryStream` is for binary data; `getCharacterStream` fits large text. `InputStream.transferTo(...)` exists in Java 9+, and the main example uses Java 17+. If the driver returns `null`, distinguish SQL `NULL` from an empty BLOB per column contract.

**Lifecycle rule:** finish reading and close the current row's stream **before calling `rs.next()`** or reading another column that might affect the streamed data, because a JDBC driver may close or invalidate the stream when advancing the cursor. `destination` is owned by the caller; do not close the destination stream inside a helper if the caller still needs it.

LOB streaming does not guarantee the driver has not already buffered large data beforehand; test both row-fetch mode and LOB getter behavior. When files are created from database rows, also enforce safe file naming, size limits, permissions, and cleanup if the stream breaks mid-transfer.

## 7. Cursor, transaction, and connection pool lifecycles

A streaming query can hold a **physical connection borrowed from the pool** for the entire read duration. If exporting one million rows takes 15 minutes, that connection can also be occupied for 15 minutes; on DBs with server cursors, the cursor and transaction state can persist just as long.

| Resource | What happens during prolonged streaming |
| --- | --- |
| Pooled `Connection` | Not returned to the pool until the application closes it |
| `PreparedStatement` | Bound to the active result; may hold server-side handles/cursors |
| `ResultSet` | Retains the cursor and driver buffers until exhausted or closed |
| Transaction | May retain snapshots, locks, or MVCC resources depending on isolation/DB |
| `Writer`/network sink | If the sink is slow, DB reading slows down too (*backpressure*) |
| Heap/JVM | JDBC buffers, current row, output buffers, and LOBs all contribute to usage |

**Never share a streaming `ResultSet` across threads** assuming they can call `next()` concurrently. `ResultSet` and `PreparedStatement` are stateful, and drivers do not guarantee thread-safety for that pattern. Nor should you use a connection actively streaming a large result to concurrently run `UPDATE`s or extra per-row lookups.

### Closing early when all rows are not needed

If a stopping condition is met (e.g., processing only the first 10,000 rows), exit the loop and let `try-with-resources` close `ResultSet`, statement, and connection in reverse order. **You do not need to drain every remaining row just to close the result**, though some drivers handle unread data during close/cancel in their own way, introducing latency or network cost. Test mid-stream cancellation on the actual driver.

`Statement.cancel()` can request cancellation of a running statement, though it is not an instant-abort guarantee on every DB. Closing the connection also does not replace a verified timeout and cancellation strategy. For long tasks, establish a controlled cancellation mechanism and always close resources in `finally`/`try-with-resources`.

### Long read transactions are not free

Even for `SELECT`-only workloads, a long transaction can retain snapshots or impede cleanup of old row versions depending on the DBMS. At stricter isolation levels, lock/snapshot scopes and contention can differ markedly. If exports run too long, consider **keyset pagination** and end the transaction after each page — though that changes snapshot consistency across pages. Base the choice on business requirements.

## 8. Streaming vs. keyset pagination

Having millions of rows does not always mean keeping one cursor open until finished. An alternative is querying bounded pages:

```sql
SELECT order_id, customer_id, total_amount, order_status
FROM sales_order
WHERE order_id > ?
ORDER BY order_id
FETCH FIRST 500 ROWS ONLY;
```

`FETCH FIRST ... ROWS ONLY` illustrates SQL standard syntax; specific DBs may use `LIMIT`, `TOP`, `OFFSET ... FETCH`, or other syntax. After processing each page, close the statement/connection, then use the **last processed `order_id` key** as the starting point for the next page.

| Factor | Streaming one large `ResultSet` | Keyset pagination page by page |
| --- | --- | --- |
| Number of query executions | Usually one long query | Many short queries |
| Connection hold duration | Can be very long | Can return connection between pages |
| Application memory | Low when driver fetches properly and rows are processed singly | Bounded per page unless accumulated indefinitely |
| Data snapshot | Can offer a relatively consistent snapshot per isolation/DB | Pages in separate transactions can observe different mutations |
| Recovery after failure | Often requires custom checkpointing; old cursor does not survive connection loss | Easier to persist last key and query the next page |
| Driver compatibility | Depends on driver streaming/cursor prerequisites | Less dependent on streaming, though dependent on DB pagination syntax |

Keyset pagination avoids the growing skip cost of large `OFFSET`s in appropriately indexed workloads. However, **concurrent inserts/deletes/updates can still affect the result set**. If an exact point-in-time snapshot export is required, select appropriate transaction isolation, snapshots, or timestamp/version predicates; you cannot simply use `order_id > lastId` and assume an immutable result set.

When resuming after failure, checkpoints must be tied to **durably written output**. Saving only "the last ID read in RAM" without ensuring the corresponding CSV line was flushed and accepted can lose or duplicate records on restart.

## 9. Checking whether the driver is truly streaming

Success of `statement.setFetchSize(256)` or `statement.getFetchSize()` returning `256` **does not prove** data is fetched incrementally from the server. That is purely Java-side API state. Confirmation requires combining **capability checks**, **behavioral tests**, and **resource observation**.

### A. Checking metadata for result set types

JDBC lets you query supported `ResultSet` types and concurrencies:

```java
var metadata = connection.getMetaData();

boolean forwardOnly = metadata.supportsResultSetType(
        ResultSet.TYPE_FORWARD_ONLY);

boolean readOnly = metadata.supportsResultSetConcurrency(
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY);

System.out.println("Forward-only supported: " + forwardOnly);
System.out.println("Forward-only/read-only supported: " + readOnly);
```

Here `connection` is an open JDBC connection. Metadata reports whether the driver **claims support** for the cursor type, not whether a server cursor is actually used or memory is bounded. Some drivers may downgrade result set types based on actual capabilities or executed SQL; thus, you can inspect `rs.getType()`/`rs.getConcurrency()` on a `ResultSet` for diagnostics. Streaming prerequisites must still be checked against driver docs.

### B. Recording driver configuration and versions

A test record should capture:

- DBMS name, DBMS version, JDBC driver name, and driver version (`Connection.getMetaData()`).
- URL/connection properties relating to fetch mode, server-side prepare, or buffering — **never log passwords or secrets**.
- Values of `autoCommit`, result-set type/concurrency, fetch size, isolation level, and query size.
- Cases where the driver ignores the hint or changes modes upon encountering LOBs/scrollability.

Metadata has no standard `isResultSetStreaming()` method across drivers. Unless the driver exposes fetch/cursor metrics, rely on **behavioral evidence**.

### C. Measuring memory and time-to-first-row

Design a test with hundreds of thousands of rows of predictable size:

1. **Baseline:** run the SQL with default settings, reading row by row into a sink that retains no data.
2. **Streaming candidate:** apply the driver's recommended settings with the same SQL and dataset; record heap usage, GC, and process memory.
3. Measure **time from `executeQuery()` to the first row** and total read time, separating prepare/query latency from per-row processing.
4. Observe server cursors, fetch calls, or driver logs if product tooling provides them.
5. Increase total row count while holding fetch size fixed; check whether memory climbs roughly linearly with total rows.
6. Test **early result set close**, mid-stream cancellation, and running another query afterward to confirm the connection is not stuck.

Flat heap usage is a positive sign, though not absolute proof the driver is not buffering off-heap, and time-to-first-row is also affected by `ORDER BY`, indexes, network, and blocking operators on the DB. Combine multiple lines of evidence before concluding.

### D. Checking system resource limits

| Metric | Question to answer |
| --- | --- |
| JVM Heap and GC | Are millions of objects being created or the whole result retained? |
| Process memory / native buffers | Might the driver be using off-heap memory? |
| Pool active/idle/pending connections | Are streaming tasks exhausting pool connections? |
| DB sessions/cursors/transactions | Are read cursors or transactions staying open abnormally long? |
| Network traffic and fetch timing | Does data arrive in batches or get eagerly preloaded? |
| `executeQuery()` vs. `next()` duration | Which step actually causes waiting? |
| Timeouts and cancellation | When the sink slows down or cancels, are resources freed? |

If the application streams over HTTP, client read speed may lag behind DB speed. Holding a DB connection while `Writer` blocks on the network threatens throughput. Consider writing to a temporary file, a bounded pipeline, or paginated batches to avoid excessively long transactions.

## 10. Timeouts, errors, and resuming large reads

A long query has many failure points: during `executeQuery`, inside `rs.next()`, while decoding a column, while writing output, or during result set close. Therefore, `try-with-resources` must enclose **the entire read loop**, not just statement preparation.

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(SQL)) {

    statement.setFetchSize(256);
    try (ResultSet rs = statement.executeQuery()) {
        while (rs.next()) {
            // Every rs.next()/getXxx can throw SQLException.
        }
    }
}
```

`Statement.setQueryTimeout(int seconds)` can bound statement execution time per driver support; `Connection.setNetworkTimeout(...)` relates to network I/O timeouts under the JDBC contract. **Do not** assume these APIs guarantee an absolute wall-clock deadline for processing millions of rows or replace DB-configured lock timeouts. In some drivers, timeouts apply differently to `executeQuery` versus subsequent fetches.

When a `SQLException` occurs mid-read, **never** treat the partial result as complete. Close resources, end or rollback the transaction if owned, record processed row count and durably confirmed checkpoint state. With output I/O failures, partial data may already be written; DB rollback does not undo file or HTTP output.

### How to retry without missing or duplicating rows?

If only reading to compute aggregates, restarting from the beginning may be safe regarding DB mutations, though expensive. When exporting to another system or writing files, restarting from scratch can create **duplicate content**. A resume strategy must define:

- A unique sort key and continuation predicate (`id > lastConfirmedId`).
- "Confirmed" meaning the **sink durably stored** previous rows, not merely that Java called `output.write`.
- How rows inserted, deleted, or modified after the prior query are handled.
- An export signature or identifier so data from two different configurations is never mixed.
- Row-count reconciliation and output integrity verification policies.

Do not treat a server cursor as a resumable checkpoint after connection loss; most cursors are bound to the old session/transaction and cannot be resumed arbitrarily from a new connection.

## 11. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `while (rs.next())` and claiming the driver streams | Driver may have buffered the entire result set | Check fetch mode, transaction, config, and measure memory |
| Calling `setFetchSize(256)` and assuming every driver obeys | Fetch hint may be ignored or interpreted differently | Check driver docs, measure actual behavior |
| Leaving `autoCommit = true` while expecting pgJDBC cursor fetch | May skip the intended cursor path | Use a transaction per pgJDBC conditions; close/commit early |
| Using `Integer.MIN_VALUE` across all drivers | Not a standard JDBC streaming value | Use this convention only where the specific driver supports it |
| Using `TYPE_SCROLL_INSENSITIVE` for "convenient backward scrolling" | May force driver buffering or disable streaming | Prefer `TYPE_FORWARD_ONLY` when only one-way traversal is needed |
| Collecting every row into a large `ArrayList` or `StringBuilder` | Heap still grows with row count despite batched driver fetch | Process/write row by row to a bounded sink |
| Issuing extra lookup queries per row on the same connection | N+1 queries, holds cursor, may be rejected by driver | Use SQL `JOIN`, pre-load lookups, or redesign pipeline |
| Holding a connection until a slow HTTP client finishes reading | Exhausts pool, prolongs transaction and cursor | Decouple export, use temp files, or paginate appropriately |
| Using `getBytes()` on very large BLOBs | Can allocate huge arrays | Use LOB streams and verify driver behavior |
| Not closing `ResultSet` on mid-stream cancellation | Leaks DB/client resources | Use `try-with-resources`, test real cancellation |
| Treating fetch size as a total row limit | Query can still return millions of rows | Use SQL filters/row limits/pagination when needed |
| Retrying file export without durable checkpoints | Duplicate or missing rows in the file | Design resume logic, temp files, and reconciliation |
| Believing streaming makes slow `ORDER BY`/`JOIN` fast | Server still has to execute the query plan | Optimize indexes, column projection, and inspect execution plans |

## 12. Integration testing on the target DB and driver

Integration tests should run on the exact **DBMS, driver, connection URL/properties, connection pool, and data scale** expected in production. Key scenarios:

| Scenario | How to test | Expected outcome |
| --- | --- | --- |
| Small set, 3 rows | Read with exporter | CSV has header plus exactly 3 data lines |
| Empty set | Query `WHERE order_id >` very large value | CSV has header only; returns 0 rows |
| Rows containing `,`, `"`, newlines in text columns | Write CSV and parse back with a CSV parser | Values are escaped cleanly per format |
| Large set with default configuration | Measure peak heap and runtime | Establishes baseline; never infer streaming from loop alone |
| Large set with driver-supported fetch mode | Keep SQL and sink identical, swap config | Measurable difference in memory/fetch if genuinely streaming |
| PostgreSQL toggling `autoCommit` in test | Compare alongside `TYPE_FORWARD_ONLY`, positive fetch size | Confirms target driver cursor prerequisites |
| MySQL with/without cursor fetch config | Observe buffers and connection behavior | Verifies exact mode without confusing with special streaming |
| Closing after reading only a fraction | `break` after 100 rows and close | Pool reclaims connection; no leaked result set/cursor |
| Slow output sink | Attach throughput-throttled writer | Observe pool saturation and transaction lifetime |
| Output write failure mid-stream | Writer throws `IOException` after some rows | JDBC resources close; partial file/response is never marked complete |
| Large BLOB inside a row | Use `getBinaryStream` | Avoids allocating a `byte[]` sized to the BLOB |
| Task cancellation/timeout | Test cancel and connection close | Observe stop responsiveness and resource release timing |

When benchmarking, **the sink must also stream**: use a file-backed `BufferedWriter` or immediately consumed output, avoiding `StringWriter`, `ByteArrayOutputStream`, or large `List`s that skew measurements. Keep DB, data, query plan, and concurrency identical across runs; separate warm-up metrics from steady-state runs.

For very large datasets, do not measure only Java heap. Drivers or network compression/buffering layers may use native memory, while the server may create temporary files for sorting. Measure JVM process memory, DB metrics, and open sessions/cursors for a complete picture.

## 13. Self-check exercises

**Exercise 1 — Real streaming or just loop-based reading?** A program uses `while (rs.next())` and builds no `List`. Can you assert the driver fetches incrementally from the DB?

**Answer:** No. Java code processes row by row, yet the driver may have buffered the full result. Verify driver fetch mode and observe memory/behavior.

**Exercise 2 — Fetch size.** Does `setFetchSize(200)` mean the query returns at most 200 rows or only hint the batch fetch size?

**Answer:** It is a fetch hint, not a limit on total rows. To cap total rows, use SQL predicates or an appropriate row-limit mechanism.

**Exercise 3 — PostgreSQL.** A pgJDBC application uses `TYPE_FORWARD_ONLY` and `fetchSize = 256` while keeping `autoCommit = true`. Why might it still load the entire result?

**Hint:** pgJDBC's standard cursor-fetch mechanism requires an active transaction, typically set via `autoCommit = false`; other driver conditions must also be met.

**Exercise 4 — MySQL.** Should you copy `setFetchSize(Integer.MIN_VALUE)` from a MySQL example into shared query code for SQL Server, Oracle, and PostgreSQL?

**Answer:** No. That is a proprietary streaming convention for one driver, not standard JDBC fetch-size semantics. Pick configurations tailored to each driver and version.

**Exercise 5 — Memory.** An application uses cursor fetching properly, yet calls `rows.add(mapRow(rs))` for all one million rows. Why can it still run out of heap?

**Answer:** The driver buffer may be bounded, yet the application's `ArrayList` retains every object and grows with total rows.

**Exercise 6 — Pool resources.** An export task runs for 30 minutes holding a `Connection` from a 10-connection pool. If 10 similar jobs run concurrently, what can happen to other CRUD APIs?

**Hint:** The pool can run out of idle connections; other requests must wait or time out. Consider export concurrency limits, pagination, or a separate export architecture.

**Exercise 7 — BLOB.** Why do `rs.getBinaryStream("payload")` and `setFetchSize(256)` solve two different problems?

**Answer:** `getBinaryStream` reads **one BLOB value** incrementally; `setFetchSize` hints how **multiple rows** are fetched through the driver. Test both.

**Exercise 8 — Mid-stream export file failure.** A task writes 5,000 rows to CSV and the DB network drops; does `connection.rollback()` erase those 5,000 lines written to the file?

**Answer:** No. Files live outside the JDBC transaction. Write to a temporary file, mark complete on success or clean up on failure; resuming requires durable checkpoints.

**Exercise 9 — Choosing a strategy.** When might keyset pagination by `order_id` fit better than holding a streaming `ResultSet` open for 45 minutes?

**Hint:** When you need to return connections promptly, avoid long transactions, bound memory per page, and support resuming. In return, handle cross-page consistency under concurrent writes.

## Summary

Reading large-scale data with JDBC requires **two conditions simultaneously**: the application must process row by row instead of holding all results, and the driver must genuinely support bounded-buffer fetching/streaming under its configuration and prerequisites. `TYPE_FORWARD_ONLY`, `CONCUR_READ_ONLY`, and `setFetchSize(...)` are important tools, yet **are not universal streaming guarantees across every driver**. Verify `autoCommit`, server cursor, driver properties, and result buffering behavior on your actual DBMS; keep `ResultSet`, `PreparedStatement`, and `Connection` inside `try-with-resources`; avoid long transactions, N+1 queries, and unbounded sinks. Finally, measure memory, fetch behavior, pool usage, and mid-stream cancellation, and consider keyset pagination whenever a long-lived cursor does not fit operational requirements.
