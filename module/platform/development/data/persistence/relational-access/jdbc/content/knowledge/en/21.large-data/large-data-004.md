# Reading Large Data Without Loading Everything into Memory

When a Java application must export millions of report rows, scan transaction histories, or download a large file from a database, the naive approach of **reading all results into a `List` before processing** can cause memory usage to grow with data size. In JDBC, the proper approach is **incremental reading and processing**: pulling rows one by one from `ResultSet`, forwarding results to a destination, or reading `BLOB`/`CLOB` data via streams (`InputStream`/`Reader`).

However, **`while (rs.next())` is not enough to guarantee the query actually streams from the server**. The driver may fetch or buffer many rows before handing them to Java. Therefore, beyond writing the loop, the application must control how the JDBC driver fetches rows, the columns and size of each field, the `Connection`/`ResultSet` lifecycle, transactions, and the processing speed of the destination.

This lesson belongs to the **Large Data** chapter of the **JDBC** module, applying the standard APIs `DataSource`, `PreparedStatement`, `ResultSet`, `setFetchSize`, `getBinaryStream`, and `getCharacterStream`.

After this lesson, you will be able to:

- Recognize why iterating a `ResultSet` row by row can still consume a lot of RAM.
- Scan millions of rows with application memory nearly independent of total row count when the driver supports incremental fetching.
- Choose `fetchSize` and cursor/streaming configurations suited to each DBMS.
- Export data to a `Writer`/`OutputStream` without accumulating everything in a `List`, `String`, or byte array.
- Read `BLOB`/`CLOB` data in chunks without calling `getBytes`/`getString` for the entire file.
- Consider keyset pagination when a long-lived cursor causes locks, holds snapshots, or ties up a connection.
- Test memory usage, data completeness, timeouts, and cleanup on failure.

## 1. The Problem: From Hundreds of Rows to Millions of Rows

A familiar query pattern reads all rows into a `List`:

~~~java
List<Order> orders = new ArrayList<>();

try (PreparedStatement ps = connection.prepareStatement(
        "SELECT id, amount, status FROM orders");
     ResultSet rs = ps.executeQuery()) {

    while (rs.next()) {
        orders.add(new Order(
                rs.getLong("id"),
                rs.getBigDecimal("amount"),
                rs.getString("status")));
    }
}

return orders;
~~~

The snippet above works fine for a small page of data, but `orders` grows with the row count. If each Java object along with its strings and auxiliary structures takes an average of 300 bytes, one million records can already require around 300 MB just for the mapped data, not counting `ArrayList` overhead, results inside the JDBC driver, processing queues, JSON encoding, and garbage collector activity. This is an illustrative calculation, not a fixed size for a Java object.

Factors driving memory pressure often span **multiple layers**:

~~~mermaid
flowchart LR
    A["Database"] --> B["Network / JDBC driver buffer"]
    B --> C["ResultSet"]
    C --> D["Java DTO / List"]
    D --> E["JSON / CSV / file buffer"]
    E --> F["Destination"]
~~~

Even if you remove the `List`, the driver layer may still fetch the entire result set. Conversely, good cursor settings will not help if the application calls `collect(toList())`, accumulates everything into a `StringBuilder`, or creates a byte array holding an entire BLOB.

The goal should be **memory bounded by the rows/bytes currently being processed**—such as one fetch batch, one row, and one output buffer—rather than bounded by the total query size.

## 2. Three Techniques to Distinguish

| Technique | What does it control? | Suited for | Limits to remember |
| --- | --- | --- | --- |
| **Row-by-row `ResultSet` iteration** | Avoids accumulating objects at the application layer | Reports, sequential data processing | The driver may still buffer the whole result set |
| **Server-side fetch/cursor** | Number of rows the driver receives per trip or how the driver retrieves data | Multi-row result sets | `setFetchSize` is only a JDBC *hint*; behavior depends on driver and transaction |
| **BLOB/CLOB streaming** | Reading a single large field in chunks | Files, images, documents, large text content | Reading the stream must finish while `ResultSet` and connection remain open; the driver may have its own buffering |
| **Keyset pagination** | Splits queries into small pages by a stable key | Long jobs, resumption, batch processing | Does not automatically provide a consistent snapshot across pages |
| **Bounded processing batches** | Holds at most N objects before writing/processing and releasing | Import/export, batch processing pipelines | Do not let batches accumulate indefinitely in memory or another queue |

In practice, a system often combines multiple techniques. For example: paginating queries by ID, iterating the `ResultSet` row by row within each page, and using `getBinaryStream` for large binary columns.

## 3. Forward-Only `ResultSet` and `fetchSize`

A `ResultSet` is a cursor API that the application advances by calling `rs.next()`. A common configuration for sequential processing:

~~~java
String sql = "SELECT id, amount, status "
           + "FROM orders WHERE id >= ? ORDER BY id";

try (PreparedStatement ps = connection.prepareStatement(
        sql,
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {

    ps.setLong(1, startId);
    ps.setFetchSize(500);

    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            BigDecimal amount = rs.getBigDecimal("amount");
            String status = rs.getString("status");

            // Process immediately; do not add to an unbounded List.
        }
    }
}
~~~

Meaning of the options:

- `TYPE_FORWARD_ONLY`: iterates forward from start to end; does not require backward cursor scrolling.
- `CONCUR_READ_ONLY`: read-only data access; does not require updating rows through `ResultSet`.
- `setFetchSize(500)`: **hints** to the driver to fetch roughly 500 rows per round trip; it is not a hard memory cap or a mandate that the server send strictly 500 rows.
- `ORDER BY id`: establishes a stable order for reporting and supports key-based resumption, provided `id` is a unique, immutable key.
- `while (rs.next())`: processes one row at a time, provided the processing function also does not accumulate results indefinitely.

Some drivers may still return the entire result set despite a positive `setFetchSize`; others need additional connection properties, disabled auto-commit, or server-side cursor mode. **You cannot confirm streaming simply by reading this Java snippet.**

### Related methods that are easily misunderstood

| API | Actual role |
| --- | --- |
| `Statement.setFetchSize(n)` | Hint for how many rows to fetch per trip |
| `ResultSet.setFetchSize(n)` | May adjust the hint for an existing result set, if supported by the driver |
| `Statement.getFetchSize()` | Reports the configured hint or driver-reported value; does not prove actual RAM used |
| `Statement.setMaxRows(n)` | Limits total rows returned; does not replace streaming when **all** data must be read |
| `Statement.setQueryTimeout(seconds)` | Asks the driver to limit statement execution time; does not guarantee all network/stream waits stop on time |
| `Connection.setReadOnly(true)` | Read-only hint/setting depending on driver and DBMS; not a memory-limiting mechanism |
| `Statement.setFetchDirection(ResultSet.FETCH_FORWARD)` | Fetch direction hint when supported by the driver; does not universally enable streaming |

`setFetchSize(0)` typically lets the driver use its default setting. Avoid treating a number like 500, 1,000, or 10,000 as a universal answer: the reasonable choice depends on row size, network latency, RAM limits, driver prefetch behavior, and DB resources.

## 4. Complete Example: Row-by-Row CSV Export with `DataSource`

Assume the `orders` table exists:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    amount DECIMAL(19, 2) NOT NULL,
    status VARCHAR(32) NOT NULL
);
~~~

We need to export a large set of orders to CSV. Instead of building a `List<Order>` or a `StringBuilder` for all rows, the method takes a caller-supplied `Writer` and writes each row immediately.

~~~java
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
    private final DataSource dataSource;

    public OrderCsvExporter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long exportFrom(long startId, Writer output)
            throws SQLException, IOException {
        Objects.requireNonNull(output, "output");

        String sql = "SELECT id, amount, status "
                   + "FROM orders WHERE id >= ? ORDER BY id";

        try (Connection connection = dataSource.getConnection()) {
            // Read-only is set before starting the transaction.
            connection.setReadOnly(true);
            // For some drivers, such as pgJDBC, cursor fetch
            // requires auto-commit to be disabled.
            connection.setAutoCommit(false);

            try {
                long writtenRows = 0;

                try (PreparedStatement ps = connection.prepareStatement(
                        sql,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {

                    ps.setLong(1, startId);
                    ps.setFetchSize(500);
                    ps.setQueryTimeout(120);

                    output.write("id,amount,status\n");

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            long id = rs.getLong("id");
                            if (rs.wasNull()) {
                                throw new SQLException("orders.id is NULL");
                            }

                            BigDecimal amount = rs.getBigDecimal("amount");
                            String status = rs.getString("status");

                            if (amount == null || status == null) {
                                throw new SQLException(
                                        "Required data is NULL");
                            }

                            output.write(Long.toString(id));
                            output.write(',');
                            output.write(amount.toPlainString());
                            output.write(',');
                            writeCsvField(output, status);
                            output.write('\n');

                            writtenRows++;
                        }
                    }
                }

                // Read-only: finish the transaction; no DML changes made.
                connection.rollback();
                return writtenRows;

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

    private static void writeCsvField(Writer output, String value)
            throws IOException {
        // Escape double quotes per CSV convention.
        output.write('"');

        for (int i = 0; i < value.length(); i++) {
            char character = value.charAt(i);
            if (character == '"') {
                output.write('"');
            }
            output.write(character);
        }

        output.write('"');
    }
}
~~~

Usage once `DataSource` and the destination file are ready:

~~~java
import java.io.BufferedWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

OrderCsvExporter exporter = new OrderCsvExporter(dataSource);
Path destination = Paths.get("orders-export.csv");

try (BufferedWriter writer = Files.newBufferedWriter(
        destination, StandardCharsets.UTF_8)) {

    long exported = exporter.exportFrom(1L, writer);
    System.out.println("Rows exported: " + exported);
}
~~~

In this example:

1. **No `List` holds the entire result set.** Each row is read and written to `Writer` before moving to the next row.
2. **`Writer` is owned by the caller.** The repository does not close the writer; the caller chooses a file, HTTP response, or other output stream. `BufferedWriter` helps reduce small physical write calls.
3. **Selected columns are relatively small.** `getString("status")` materializes only a `VARCHAR(32)` cell; if a column were a multi-gigabyte CLOB, `getCharacterStream` must be chosen instead of `getString`.
4. **`setFetchSize(500)` is only a hint.** On pgJDBC, `autoCommit=false` and a positive fetch size are part of the prerequisites for cursor-based fetching with forward-only result sets. Other drivers follow different rules.
5. **The read-only transaction ends with `rollback()`.** Since there is no DML in the example, rollback closes out the transaction after exporting completes. If an application requires committing a read transaction due to specific policy, it can be designed accordingly; never leave a transaction open indefinitely.
6. **Output exceptions also trigger JDBC resource closing.** If `Writer` encounters an `IOException` (disk full, client disconnect), the query stops and the connection is cleaned up on a best-effort basis.
7. **Calling `setReadOnly(true)` does not grant security permissions.** The DB account still needs appropriate privileges; read-only enforcement also depends on the driver and database.
8. **This is CSV for an application-controlled pipeline.** If text columns come from users and the CSV will be opened in spreadsheet software, add a CSV/formula-injection mitigation policy. Simply quoting fields per CSV rules is not enough to prevent a cell from being interpreted as a formula.

The exporter's **application memory** depends on the writer buffer, the current row's data, and the amount buffered by the JDBC driver; the application itself does not scale memory with row count. However, if the driver still fetches the entire result from the server, this design does not yet cap total process memory. Verify configuration and behavior with tests.

### Note when exporting over HTTP

If `output` is a `Writer` attached to an HTTP response, a very slow client can keep the transaction and DB connection open for a long time. Depending on product goals, you can export first to a temporary storage file or use a background job with keyset pagination, then let the client download the file. Also handle client request cancellation to close the `ResultSet` and end the transaction promptly.

## 5. Driver-Specific Behavior: What Counts as Real Streaming?

The properties required for incremental fetching **are not completely portable across DBMSs**. The table below provides design guidance and does not replace documentation for the exact driver version in use.

| Driver/DBMS | Common approach | What to verify |
| --- | --- | --- |
| **PostgreSQL / pgJDBC** | `setFetchSize(n > 0)`, `autoCommit=false`, `TYPE_FORWARD_ONLY`; the driver can use a cursor across fetches | Driver/server version, keeping transaction open, whether the query satisfies cursor conditions |
| **MySQL / Connector/J** | Cursor fetch mode with driver properties such as `useCursorFetch=true` and positive fetch size; some versions/configs involve server-side prepared statements | URL properties, statement type, whether the driver buffers the entire result by default |
| **MySQL legacy streaming** | Some Connector/J versions support a specific streaming mode with forward-only, read-only, and `setFetchSize(Integer.MIN_VALUE)` | This is a **driver-specific** mechanism; do not treat that negative value as a general JDBC rule |
| **SQL Server / Microsoft JDBC Driver** | Adaptive buffering and `responseBuffering`/fetch modes per driver characteristics | Whether the driver materializes entire columns/results, LOB streaming capability, and result limits |
| **Oracle JDBC** | Row prefetch/fetch size and appropriate result set type | Number of round trips, prefetched row size, LOB impact, and driver properties |
| **SQLite** | Queries execute in a local engine; network server cursors do not apply the same way as client/server DBMSs | Engine memory, how the driver maps rows, transactions, and read locks |

When testing, check: **are rows actually fetched in batches, or is `next()` merely iterating over an already-materialized structure?** You can measure resident memory/heap, inspect fetch/round-trip counts via driver or DBMS tools, and test with datasets larger than physical RAM. `getFetchSize() == 500` only confirms the hint setting, not actual streaming.

### Choosing a fetch size

Suppose each row takes an average of 2 KB in the driver buffer: 500 rows equals roughly 1 MB of raw data per batch, excluding overhead, metadata, type conversions, and driver implementation costs. If a row includes a 5 MB BLOB, the same fetch size can consume far more memory.

Experiments can try levels such as 100, 500, and 2,000, then evaluate:

- **Peak heap/RSS** of the Java process.
- Total duration and number of round trips to the database.
- Batch processing latency and transaction hold time.
- Impact on the server, connection pool, and other queries.
- Timeout errors, server cursors, locks, and data consistency.

A fetch size that is too small can increase round trips; too large can increase buffering and garbage collection. There is no single optimal value for all queries.

## 6. Reading a BLOB Without Creating a Huge Byte Array

For large binary data, avoid `ResultSet.getBytes(column)` when size is unbounded: this API returns a `byte[]` containing the entire value. Instead, use `getBinaryStream` to read in chunks.

Assume the table has a binary column named `file_body`; **the SQL column type may be `BLOB`, `BYTEA`, `VARBINARY(MAX)`, or a DBMS-specific type**.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class DocumentDownloader {
    private final DataSource dataSource;

    public DocumentDownloader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long copyBody(long id, OutputStream destination)
            throws SQLException, IOException {

        Objects.requireNonNull(destination, "destination");

        String sql = "SELECT file_body FROM documents WHERE id = ?";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(
                     sql,
                     ResultSet.TYPE_FORWARD_ONLY,
                     ResultSet.CONCUR_READ_ONLY)) {

            ps.setLong(1, id);
            ps.setFetchSize(1);

            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Document not found");
                }

                try (InputStream input = rs.getBinaryStream("file_body")) {
                    if (input == null) {
                        throw new SQLException("Document content is NULL");
                    }

                    byte[] buffer = new byte[64 * 1024];
                    long totalBytes = 0L;
                    int count;

                    while ((count = input.read(buffer)) != -1) {
                        destination.write(buffer, 0, count);
                        totalBytes += count;
                    }

                    return totalBytes;
                }
            }
        }
    }
}
~~~

Benefits of this implementation:

- Uses **a single 64 KiB byte array**, reused for all read calls.
- Does not call `getBytes`, `readAllBytes`, or `ByteArrayOutputStream` followed by `toByteArray` to materialize the entire file.
- Keeps `ResultSet`, `PreparedStatement`, and `Connection` open **while reading the stream**.
- Does not close the caller-supplied `OutputStream`; the caller may be a file or HTTP response and owns closing it.
- Does not call `rs.next()` or close `ResultSet` **before** finishing reading the open binary content.
- Does not use `InputStream.available()` to decide if data has ended; the `read(...) != -1` loop determines EOF properly.

Caveat: **`getBinaryStream` provides a streaming interface, yet the driver may still materialize part or all of the LOB under certain configurations.** For multi-gigabyte files, check driver documentation and observe memory in a test on the real DB. Some drivers require the transaction to remain open while accessing a LOB locator; the example should be adjusted for the DBMS if cursor/locator errors occur.

For sensitive data, streaming does not replace **access control** checks. Production SQL may need parameterized tenant/owner predicates, and BLOB copies must not be logged or stored outside authorized locations.

### Reading a CLOB via `Reader`

If a column holds long text (`CLOB` or a large text type), use `getCharacterStream` instead of `getString`:

~~~java
try (Reader source = rs.getCharacterStream("large_text")) {
    if (source == null) {
        throw new SQLException("large_text is NULL");
    }

    char[] buffer = new char[16 * 1024];
    int charsRead;

    while ((charsRead = source.read(buffer)) != -1) {
        destinationWriter.write(buffer, 0, charsRead);
    }
}
~~~

This snippet assumes `rs` and `destinationWriter` are already created and open, and `java.io.Reader` is imported. `Reader`/`Writer` operate on characters; UTF-8 or another encoding is chosen at the boundary creating the output stream, such as `OutputStreamWriter`.

**A Java `String` the size of an entire CLOB still consumes memory proportional to the column size.** Avoid appending chunks into a `StringBuilder` when the goal is continuous export.

## 7. Do Not Break Streaming in the Processing Layer

Even when the driver fetches in batches, pipeline structure can still cause memory to grow unboundedly.

Code patterns to watch out for:

~~~java
// 1. Accumulating all data.
List<Row> all = new ArrayList<>();
while (rs.next()) {
    all.add(mapRow(rs));
}

// 2. Collecting all content into a single string.
StringBuilder allText = new StringBuilder();
while (rs.next()) {
    allText.append(rs.getString("description"));
}

// 3. Pushing all results into an unbounded queue.
while (rs.next()) {
    unboundedQueue.add(mapRow(rs));
}
~~~

Alternatives:

- **Synchronous consumer:** process/write each row immediately inside the `while (rs.next())` loop.
- **Bounded batches:** keep a fixed-size list of roughly 100–1,000 rows, process them, and call `clear()` before the next batch.
- **Bounded queue:** use `ArrayBlockingQueue` or backpressure mechanisms, ensuring the producer waits if the consumer is slow.
- **File/stream output:** write directly through `BufferedWriter` or `BufferedOutputStream` without accumulating everything on the Java heap.
- **Do not share `ResultSet` across threads:** read and process within the scope of the owning connection/statement; if parallel processing is needed, pass small DTOs in bounded quantities.

### Bounded batch example

~~~java
List<SmallRow> batch = new ArrayList<>(500);

while (rs.next()) {
    batch.add(mapSmallRow(rs));

    if (batch.size() == 500) {
        processBatch(batch);
        batch.clear();
    }
}

if (!batch.isEmpty()) {
    processBatch(batch);
    batch.clear();
}
~~~

`processBatch` must finish processing or transfer ownership to a **bounded** queue before returning. If it keeps a reference to `batch` elsewhere or builds an unbounded aggregate list, memory will still grow. Do not reuse `batch` itself if an asynchronous consumer is still accessing that list.

Batch limits should also be based on **average bytes per row**, not just row count. 500 rows with short metadata differ drastically from 500 rows containing multi-megabyte strings.

## 8. Long-Lived Cursor or Keyset Pagination?

Cursors allow continuous reading, but sometimes require keeping a transaction/connection open for a long time while the driver pulls more data. For jobs running for hours or having slow consumers, this can hold snapshots, locks, or server-side cursor resources, increasing pressure on the database and occupying the connection pool.

**Keyset pagination** (seek pagination) splits work into queries limiting rows by a stable sort key.

The example below uses **PostgreSQL/MySQL `LIMIT` syntax**, not SQL portable to every DBMS:

~~~sql
SELECT id, amount, status
FROM orders
WHERE id > ?
ORDER BY id ASC
LIMIT ?;
~~~

Initially pass `lastId = 0` and `pageSize = 500`; after finishing a page, take the largest processed `id` as `lastId` and query the next page. When no rows remain, the job completes.

~~~mermaid
flowchart TD
    S["lastId = starting point"] --> Q["SELECT WHERE id > lastId ORDER BY id LIMIT N"]
    Q --> E{"Any rows?"}
    E -->|No| D["Done"]
    E -->|Yes| P["Process each row of the page"]
    P --> U["Update lastId = last id"]
    U --> Q
~~~

Advantages:

- A page is queried and processed in a short interval, after which the connection is released.
- No need to hold a single server cursor/transaction across millions of rows.
- `lastId` can be saved as a **checkpoint** to resume after failures.
- With an appropriate index on `id`, it usually avoids scanning and skipping huge row counts as growing `OFFSET` does.

Limitations:

1. **Requires a total, stable ordering.** `id` should be a unique, immutable key following an appropriate ordering rule. If sorting by `created_at`, add a unique key as a tie-breaker and corresponding seek predicates.
2. **Does not automatically guarantee a consistent snapshot.** Data may be inserted, updated, or deleted between pages; new records with keys smaller than `lastId` can be missed, and rows whose sort values change can be read twice or skipped.
3. **Checkpoints must be tied to processing confirmation.** Save `lastId` only after the page's results have been exported/durably written; otherwise rows can be lost after a failure.
4. **Outputs may duplicate on retry.** The consumer or sink needs idempotency, unique keys, or a safe resumption mechanism.
5. **Each DBMS has its own pagination syntax.** PostgreSQL/MySQL typically use `LIMIT`; SQL Server uses `OFFSET ... FETCH` or `TOP` in appropriate contexts. Never concatenate unvalidated pagination values directly into SQL.

### Comparing cursor vs. keyset pagination

| Requirement | Cursor fetch | Keyset pagination |
| --- | --- | --- |
| Processing a report within a single transaction/snapshot if supported by DBMS | Can be convenient | Hard to maintain the same snapshot if each page uses a separate transaction |
| Very long job with checkpoint/restart | Less convenient | Often more suitable |
| Very slow HTTP consumer | Connection/transaction may be held for a long time | Job and file download serving can be decoupled |
| Results with millions of rows | Can be efficient if the driver truly streams | Can be efficient with seek index/key |
| Data changing during export | Depends on transaction isolation/snapshot | Needs a cross-page consistency policy |
| Page or fetch size | `fetchSize` is a driver hint | `LIMIT`/`FETCH` typically bounds queried row count |

When business logic requires "all data at a single point in time," design an appropriate snapshot/isolation strategy. Simply adding `ORDER BY` or using keyset pagination is not enough to guarantee a consistent result set while data is mutating.

## 9. SQL, Indexes, and Row Size Have Direct Impact

Even proper streaming can be slow or RAM-heavy if the SQL query is unsuitable:

~~~sql
-- Avoid SELECT * if only 3 columns are needed.
SELECT id, amount, status
FROM orders
WHERE id >= ?
ORDER BY id;
~~~

Key principles:

- **Select only needed columns.** Avoid including BLOB/CLOB columns in list-export queries if they will not be used.
- **Bound data scope with parameterized predicates.** For example, time ranges, tenant ID, and status.
- **Have indexes supporting filters and ordering** over large query ranges; inspect the execution plan (`EXPLAIN`) per DBMS.
- **Do not assume streaming solves all database issues.** Sorting, hash aggregation, or large joins can consume memory/temp files **on the server**, even if the Java client only receives one row at a time.
- **Do not issue an extra query per row** when data can be fetched with appropriate joins/batches; N+1 queries overload both the network and the DB.
- **Avoid holding locks while calling external services.** If each row requires a slow HTTP call, consider decoupling DB reading from external processing via a bounded queue/batch outside the transaction.

A result with a million rows of just three small columns is vastly easier to handle than ten thousand rows containing hundreds of fields or tens-of-megabytes LOBs.

## 10. Resource Lifecycle and Error Handling

Streaming typically holds resources longer than small queries, so clearly define **who owns them and when to close**:

~~~mermaid
flowchart TD
    C["Open Connection"] --> P["Create PreparedStatement"]
    P --> R["executeQuery -> ResultSet"]
    R --> L["next -> process / write to output"]
    L -->|More rows| L
    L -->|Done / error| X["Close ResultSet, Statement"]
    X --> T["End transaction if any"]
    T --> Z["Close / return Connection to pool"]
~~~

Rules:

1. `ResultSet` may only be used while its statement and connection remain valid.
2. Do not return a `ResultSet` directly to the UI layer or return a lazy stream after the repository has closed the connection; that is a resource lifecycle bug. If an API returns a data stream, the caller must have an explicit close/cancel contract.
3. Read LOB `InputStream`/`Reader` **while ResultSet is still open**; do not keep streams to read after returning the connection to the pool.
4. Use `try-with-resources` to close `ResultSet`, `PreparedStatement`, and `Connection` in their proper scopes.
5. If auto-commit was disabled for a transaction, explicitly end with `commit` or `rollback` before returning the connection; do not rely on `close()` rolling back identically across all drivers/pools.
6. Handle `SQLException`, `IOException`, and client output cancellation separately. When output is partially written before failing, the file/HTTP response may contain partial results; delete temp files or write to a temporary file and rename upon success.
7. Log query identifier, exported row count, duration, byte size, and appropriate error classification; avoid logging full data or sensitive parameters.

### Timeouts and long-running transactions

- `setQueryTimeout` may limit SQL execution time depending on the driver, **not serve as a strict deadline for the entire export process**.
- JDBC `Connection.setNetworkTimeout` may be supported to limit network wait duration; requires an executor and proper configuration, not as a sole safeguard.
- The DBMS may enforce `statement_timeout`, `lock_timeout`, cursor timeouts, or transaction limits; these must be configured and tested in a realistic environment.
- Overly long read transactions can hold old version snapshots, impacting MVCC/version cleanup or the connection pool. Never keep them open merely because output is waiting on a slow consumer.
- For very large results, include **deadlines, cancellation, monitoring, and checkpoints**. If short read durations cannot be guaranteed, consider a paginated job instead of a long-lived cursor.

## 11. How to Verify the Application Does Not Load Everything into RAM

A test with 100 rows cannot prove large-data handling works. Build test datasets of increasing size on the target DBMS/driver and measure at least:

| Measurement | What to inspect |
| --- | --- |
| Java peak heap | Does it grow nearly linearly with total row count? |
| RSS/native memory | Does the driver allocate outside the Java heap or use large network buffers? |
| Processed row count | Accurate count, no skipped/duplicated rows from pagination |
| Processing time and throughput | Does it degrade sharply due to overly small fetch sizes or missing indexes? |
| DB round trips | Does batched fetching reduce round trips as expected? |
| Connection/transaction duration | Is the connection held too long, exhausting the pool or pinning snapshots? |
| Mid-stream cancellation | Are ResultSet/streams/connection closed and temp files cleaned up? |
| Single very large BLOB | Does it copy using a fixed buffer instead of a file-sized byte array? |
| Slow consumer | Does backpressure block the producer in a controlled manner? |

### Test cases to include

- Query with **zero rows**: is the CSV header written once, with no `rs.next()` errors or resource leaks?
- Query with **one row** and many rows: primary-key ordering and returned row count are exact?
- Hundreds of thousands to millions of rows: does peak memory remain within acceptable limits?
- Small rows with one very large text column: does the code accidentally call `getString` on the entire CLOB?
- A BLOB larger than available heap: streaming copy succeeds if supported by the driver; `getBytes` is not used.
- `NULL` in nullable columns: does code distinguish null from empty strings and zero?
- `SQLException` mid-loop: are statement/result set/connection closed and transaction ended?
- `IOException` from writer after N rows: does the query stop, clean up, and handle incomplete file/response?
- Two concurrent clients downloading: does the pool have enough connections, and is the DB free of overly long snapshots?
- Keyset pagination under concurrent inserts/updates: is the snapshot or duplicate/skip policy respected?

**Run the same SQL query across multiple fetch sizes and dataset scales.** If peak memory still rises steadily with row count even though the application keeps no `List`, suspect driver materialization, a very large column in the query, or data accumulation at the destination.

### Self-study exercises

1. A method uses `while (rs.next())` but calls `rows.add(map(rs))` and returns a `List`. Why can it still run out of RAM?
2. Why does `ps.setFetchSize(500)` not guarantee the driver uses memory for only 500 rows?
3. If you want to export a 2 GB BLOB, why is `rs.getBytes("file_body")` a dangerous choice? Which API is better suited?
4. What happens if a repository returns the `InputStream` from a `ResultSet` after closing the connection via `try-with-resources`?
5. When a job reads tens of millions of rows and the consumer is very slow, why can keyset pagination be better suited than a long-lived cursor?
6. What is the risk of paginating with `ORDER BY created_at` when many rows share the same timestamp? What should be added?
7. A CSV file fails to write at row 100,000. What problem can the already-published output have, and what mechanism should handle it?

**Hints:** (1) `List` still grows with the row count; (2) fetch size is a hint, and the driver may buffer everything or require cursor configuration; (3) `getBytes` allocates a giant byte array, so use `getBinaryStream` with a fixed buffer; (4) the stream may no longer be readable because JDBC resources are closed; (5) pagination lets you finish transactions per page and checkpoint; (6) add a unique key such as `id` as a tie-breaker; (7) the exported data may be partial, so use a temporary file/incomplete marker and publish only upon success.

---

**Rule to remember:** With JDBC, reading large data effectively requires **incremental processing across every layer**: the SQL query fetches only needed data, the driver actually fetches in batches/cursors, Java does not accumulate the entire result, LOBs are read via streams, and the output enforces backpressure or bounded buffers. `setFetchSize` along with `rs.next()` is an important starting point; actual streaming behavior must be verified against the **real driver, DBMS, and large datasets in a test environment**.
