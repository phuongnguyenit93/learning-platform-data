# Avoiding Loading the Entire ResultSet into Large Lists

A JDBC query returning a few hundred rows can usually be mapped into a `List<DTO>` without trouble. However, when a table holds millions of records, the habit of **reading the entire `ResultSet` into an `ArrayList` before starting to process it** can drive heap usage continuously upward, trigger frequent garbage collection cycles, spike latency, and eventually end in `OutOfMemoryError`.

The fix is not merely swapping `ArrayList` for another collection. With **JDBC**, change the **data-processing contract**: read one row, process or write it to the sink, then move to the next row. When grouping rows is needed for efficiency, keep only **a size-bounded batch**. When a job runs long, replace a `ResultSet` held open for the entire job with **keyset pagination**.

This lesson belongs to the **Large-scale Queries** chapter of the **JDBC** module. It combines `DataSource`, `PreparedStatement`, `ResultSet`, parameterized SQL, connection/transaction management, fetch settings, error handling, and performance measurement using standard APIs.

After this lesson, you will be able to:

- Recognize code patterns where memory grows linearly with total row count.
- Design **callback/consumer** APIs instead of always returning `List`.
- Read and process row by row while `ResultSet` remains open, cleaning up resources on errors.
- Use bounded batches and backpressure without accidentally buffering everything in another layer.
- Understand `setFetchSize` is only a *hint*, not a guarantee the driver always fetches incrementally.
- Choose keyset pagination when connections/transactions cannot be held for the duration of a long job.
- Verify completeness, order stability, and memory consumption on large datasets.

## 1. The trap: `while (rs.next())` that still loads everything into RAM

Common example:

~~~java
List<OrderRow> rows = new ArrayList<>();

String sql = "SELECT order_id, amount, status FROM orders";

try (PreparedStatement ps = connection.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {

    while (rs.next()) {
        rows.add(new OrderRow(
                rs.getLong("order_id"),
                rs.getBigDecimal("amount"),
                rs.getString("status")));
    }
}

// Processing only starts here.
for (OrderRow row : rows) {
    export(row);
}
~~~

The core issue is `rows.add(...)`: every iteration retains another object in memory until the entire query finishes. If data volume grows 10x, memory held by the list tends to grow accordingly.

`ArrayList` does not just hold the raw values; it holds a backing reference array, while each `OrderRow` retains objects and fields such as `BigDecimal` and `String`. At the same time, the JDBC driver may keep raw rows in its buffer and the export layer may create additional buffers.

~~~mermaid
flowchart LR
    A["Database"] --> B["Driver/JDBC buffer"]
    B --> C["ResultSet"]
    C --> D["List holding all DTOs"]
    D --> E["Formatter / Serializer"]
    E --> F["File / HTTP / external system"]
~~~

Typical symptoms:

- Heap climbs steadily during reads, even though earlier rows have already been "handled" by appending to the list.
- Once the query ends, the app still waits through a full conversion/serialization pass over the entire list.
- Peak memory is higher than necessary because `ResultSet`, `List`, and output data coexist.
- When an error strikes at row 900,000, the entire list already built may be discarded.
- Callers assume every query must return a materialized collection.

**Key conclusion:** The `while (rs.next())` loop itself does not cause OOM. **Retaining data** inside the loop is the direct cause at the application layer.

## 2. Two independent memory boundaries

To ensure a pipeline does not "load everything," examine **both layers** (and surrounding components):

| Layer | Risk | Control |
| --- | --- | --- |
| **Java application** | `List`, `Map`, `StringBuilder`, queue, or serializer holding all DTOs | Row-by-row processing, bounded batches, output streaming, backpressure |
| **JDBC driver/database client** | Driver fetches/materializes many rows or the whole result before Java calls `next()` | `fetchSize`, result set type, cursor settings, and driver-specific streaming |
| **Database server** | Sorts, joins, aggregations, hash tables, or cursors consuming server memory/resources | Selective SQL, indexes, execution plans, query tuning |
| **Destination system** | Sink buffers all data awaiting writes, unbounded queue | Bounded queues, flushing, backpressure, synchronous batching |

Code can **create zero `List`s** and still consume huge RAM if the driver loads the full result into a buffer. Conversely, a driver using a server-side cursor still hits OOM if the application calls `collect(toList())`.

The design goal is to make memory held in Java proportional to **one row + driver buffer + output buffer**, or **one bounded batch**, rather than total row count.

## 3. Choosing a strategy by requirement

| Case | Strategy to consider | Why |
| --- | --- | --- |
| Displaying 20–100 rows on a screen | `LIMIT`/`FETCH` returning a small `List` | Simple, explicitly bounded |
| Exporting CSV/JSONL to a file | Stream `ResultSet` and write line by line | No need to hold all results |
| Computing sum, count, min/max | Push aggregation into SQL or keep small accumulators | No per-row DTOs needed |
| Syncing to another system in batches | Bounded batches with a backpressure-aware consumer | Benefits from batch writes while capping RAM |
| Multi-hour job needing resume | Keyset pagination over a stable key | Ends transactions per page, saves checkpoints |
| Large files/BLOBs or CLOBs | `getBinaryStream`/`getCharacterStream` | Avoids huge byte arrays or strings |
| Random-access operations across the whole set in RAM | Revisit algorithm/design or out-of-core processing | Cannot simultaneously hold all rows and demand constant RAM |

`List` need not be banned completely. **An intentionally bounded list of at most 100 or 500 elements** is a useful tool. The mistake is an **unbounded** collection in a large-scale data flow.

## 4. Better API design: consumer instead of returning `List`

A repository returning `List<OrderRow>` forces callers to wait until the whole query finishes:

~~~java
List<OrderRow> findAllOrders(); // Implicit contract: retains all rows
~~~

Replace it with a **callback**:

~~~java
void forEachOrder(OrderConsumer consumer)
        throws SQLException, IOException;
~~~

The caller supplies the per-row action. The repository owns connection, statement, and result set; the callback runs **while JDBC resources remain open**.

~~~mermaid
sequenceDiagram
    participant Caller as Caller / Writer
    participant Repo as JDBC Repository
    participant DB as Database
    Caller->>Repo: scanOrders(consumer)
    Repo->>DB: SELECT ...
    loop Each ResultSet row
        DB-->>Repo: row
        Repo->>Caller: consumer.accept(row)
        Note over Caller,Repo: Finish processing/writing before reading next row
    end
    Repo->>Repo: Close ResultSet/Statement/Connection
    Repo-->>Caller: Total row count
~~~

Advantages:

- No need to build an overarching `List`.
- Easy to control `Connection` and `ResultSet` lifecycles in one method.
- Slow output naturally slows down subsequent reads (**natural synchronous backpressure**).
- Data is processed early without waiting for the entire query.

Limitations:

- Callbacks should execute quickly or write to well-managed sinks.
- If the callback adds every row to its own collection, OOM simply **shifts to the caller**.
- Never keep `ResultSet` or cursor-backed `Row` references for use after the method returns.
- To parallelize processing, design bounded queues or key-range pagination; never pass the same `ResultSet` across threads.

## 5. Complete Java example: scanning orders row by row

Suppose the SQL table is:

~~~sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    amount DECIMAL(19, 2) NOT NULL,
    status VARCHAR(24) NOT NULL
);
~~~

This schema uses illustrative syntax; real tables need appropriate indexes/keys. Select only the three needed columns rather than `SELECT *`.

### 5.1. Consumer allowed to report I/O errors

~~~java
import java.io.IOException;
import java.math.BigDecimal;
import java.sql.SQLException;

@FunctionalInterface
public interface OrderConsumer {
    void accept(long orderId, BigDecimal amount, String status)
            throws IOException, SQLException;
}
~~~

Why allow the interface to throw `IOException`? Because an application exporting CSV or writing over the network can fail at the **sink**, not just at the database. When the callback throws, the repository must close JDBC resources instead of continuing to scan indefinitely.

### 5.2. Repository owning connection and cursor

~~~java
import java.io.IOException;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class OrderScanner {
    private final DataSource dataSource;

    public OrderScanner(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long scanOrders(
            long firstId, long lastId, OrderConsumer consumer)
            throws SQLException, IOException {

        Objects.requireNonNull(consumer, "consumer");
        if (firstId > lastId) {
            throw new IllegalArgumentException("Invalid ID range");
        }

        String sql = "SELECT order_id, amount, status "
                   + "FROM orders "
                   + "WHERE order_id >= ? AND order_id <= ? "
                   + "ORDER BY order_id";

        try (Connection connection = dataSource.getConnection()) {
            // Configure modes before starting SQL execution.
            connection.setReadOnly(true);

            // Some drivers use a transaction to maintain cursor fetching;
            // e.g., pgJDBC has an auto-commit=false prerequisite.
            connection.setAutoCommit(false);

            try {
                long processed = 0L;

                try (PreparedStatement ps = connection.prepareStatement(
                        sql,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {

                    ps.setLong(1, firstId);
                    ps.setLong(2, lastId);
                    ps.setFetchSize(500);
                    ps.setQueryTimeout(120);

                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            long id = rs.getLong("order_id");
                            if (rs.wasNull()) {
                                throw new SQLException(
                                        "order_id must not be NULL");
                            }

                            BigDecimal amount =
                                    rs.getBigDecimal("amount");
                            String status = rs.getString("status");

                            if (amount == null || status == null) {
                                throw new SQLException(
                                        "Record violates NOT NULL contract");
                            }

                            // Consumer finishes row before next() is called.
                            consumer.accept(id, amount, status);
                            processed++;
                        }
                    }
                }

                // Read-only transaction: end explicitly.
                connection.rollback();
                return processed;

            } catch (SQLException | IOException | RuntimeException failure) {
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
~~~

**Contract of `scanOrders`:** it returns no `List` and never lets callers retain `ResultSet`. The callback receives only three extracted values. When the callback returns, the loop advances to the next row; when it throws, resources close automatically via `try-with-resources`.

Subtle details:

1. **`TYPE_FORWARD_ONLY` and `CONCUR_READ_ONLY`** match sequential, non-updatable cursor reading.
2. **`setFetchSize(500)` is a hint**, not a guarantee the driver buffers at most 500 rows.
3. **`autoCommit=false`** enables server-side cursors on some drivers; the read becomes a transaction lasting the entire scan.
4. **`connection.rollback()`** ends the read-only transaction on completion. Since there is no DML, it is not undoing writes; adapt if your application uses a different transaction policy.
5. **`setReadOnly(true)`** is a DBMS hint/setting, not a substitute for `SELECT` privileges and data authorization.
6. **`setQueryTimeout(120)`** bounds statement execution per driver capability; it is not a hard deadline for total export callback time.
7. If the callback throws `IOException` midway, output may be **partially written**. This method cannot roll back bytes already sent to a file or client.

Scanning can terminate early if the caller throws a dedicated exception from the callback; define cancellation, cleanup, and row-tracking policies in real jobs.

## 6. Exporting CSV without building a list

The caller owns the file and `Writer`, while `OrderScanner` owns JDBC resources:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.Writer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class OrderCsvExport {
    public static long writeFile(
            OrderScanner scanner, Path destination)
            throws Exception {

        // Destination file is created/overwritten per example policy.
        try (BufferedWriter out = Files.newBufferedWriter(
                destination, StandardCharsets.UTF_8)) {

            out.write("order_id,amount,status\n");

            return scanner.scanOrders(1L, Long.MAX_VALUE,
                    (orderId, amount, status) -> {
                        out.write(Long.toString(orderId));
                        out.write(',');
                        out.write(amount.toPlainString());
                        out.write(',');
                        writeQuotedCsvField(out, status);
                        out.write('\n');
                    });
        }
    }

    private static void writeQuotedCsvField(
            Writer out, String text) throws IOException {
        out.write('"');
        for (int i = 0; i < text.length(); i++) {
            char ch = text.charAt(i);
            if (ch == '"') {
                out.write('"');
            }
            out.write(ch);
        }
        out.write('"');
    }
}
~~~

`writeFile` returns the total number of rows processed before resources close; **not a list of all orders**. The writer is buffered, avoiding excessive tiny write calls.

**Note on CSV safety:** Quoting text fields with double quotes is standard CSV escaping, yet it **does not automatically neutralize malicious formulas** if opened in spreadsheet software. When `status` or other text comes from users, apply a CSV/formula injection policy suited to the recipient. Never assume database values are automatically safe for every output format.

In real exports, write to a **temporary file**, renaming/publishing only after completion and verification. If `IOException` occurs at row 100,000, a partially written file must never be advertised as a complete export. Atomic rename works only when the filesystem supports it and the application calls it properly.

### Do not do this inside the callback

~~~java
List<String> allLines = new ArrayList<>();

scanner.scanOrders(1L, Long.MAX_VALUE,
        (id, amount, status) -> {
            allLines.add(id + "," + amount + "," + status);
        });

// Still retains all data in allLines!
~~~

A callback API only **enables** streaming processing; it cannot force callers to manage memory responsibly.

## 7. Which half of the problem does `setFetchSize` solve?

Avoiding `List` in application code solves **half the problem**. The other half is whether the driver actually fetches incrementally or materializes the entire result before returning `ResultSet`.

~~~java
PreparedStatement ps = connection.prepareStatement(
        sql,
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY);

ps.setFetchSize(500);
~~~

`setFetchSize` is a **hint to the driver** on how many rows to fetch per trip from the database. JDBC does not promise the driver honors that exact number or hits a corresponding peak memory figure. Calling `ps.getFetchSize()` only reads back the configured hint, **never proving** streaming is active.

Common differences:

| Driver / DBMS | What to verify |
| --- | --- |
| **PostgreSQL (pgJDBC)** | Cursor-based fetching typically needs `autoCommit=false`, `fetchSize > 0`, forward-only result set, and matching driver conditions |
| **MySQL (Connector/J)** | Cursor fetch typically requires driver properties like `useCursorFetch=true` with positive fetch size; some settings also relate to server-side prepared statements |
| **MySQL legacy streaming** | Some Connector/J versions have a special mode using `Integer.MIN_VALUE`; **not a general JDBC rule** |
| **Microsoft JDBC Driver / SQL Server** | Adaptive buffering and response buffering properties govern how rows are received and retained |
| **Oracle JDBC** | Prefetch/fetch size, column types, and driver versions affect rows retrieved per trip |
| **Embedded DBs** | May have no network server cursor; memory depends on engine and driver |

This table is directional. **Driver version, JDBC URL properties, statement shape, transactions, and actual fetch size** must be tested on the target environment.

### How to pick fetch size?

If rows have only a few numeric columns and short strings, 500 rows may be a moderate batch. If one row carries a 20 MB CLOB, a 500-row batch is huge. Right approach:

- Measure average and worst-case row size.
- Test levels such as 100, 500, and 2,000 on representative test data.
- Measure runtime, round trips, and peak heap/RSS.
- Shrink batches if buffers grow large or garbage collection spikes.
- Enlarge batches carefully if network latency dominates and memory still fits.

Never substitute `setMaxRows(500)` for `setFetchSize(500)`: `setMaxRows` **caps total returned rows**, meaning needed data may be omitted; `fetchSize` only hints rows per fetch.

## 8. Bounded batches: when single-row processing is too granular

A system sending data to another service may be more efficient processing **fixed-size chunks**, say 250 orders. The key is never letting the batch grow without bound.

~~~java
import java.math.BigDecimal;

public final class OrderRow {
    public final long id;
    public final BigDecimal amount;
    public final String status;

    public OrderRow(long id, BigDecimal amount, String status) {
        this.id = id;
        this.amount = amount;
        this.status = status;
    }
}
~~~

A **synchronous** batching pattern:

~~~java
import java.util.ArrayList;
import java.util.List;

final int BATCH_SIZE = 250;
final List<OrderRow> batch = new ArrayList<>(BATCH_SIZE);

scanner.scanOrders(1L, Long.MAX_VALUE,
        (id, amount, status) -> {
            batch.add(new OrderRow(id, amount, status));

            if (batch.size() == BATCH_SIZE) {
                persistBatchSynchronously(batch);
                batch.clear();
            }
        });

if (!batch.isEmpty()) {
    persistBatchSynchronously(batch);
    batch.clear();
}
~~~

`persistBatchSynchronously` is an application-provided business helper. **Mandatory contract:** it finishes processing the batch **before returning**, keeping no reference to the list or elements and never handing the mutable list to an unbounded queue. If the helper pushes the batch onto an async queue and returns, `batch.clear()` can hand the consumer an emptied list.

If asynchronous processing is needed:

1. Create an **immutable batch or defensive copy** for each dispatch.
2. Use a **bounded queue** rather than an unbounded queue.
3. Cap the number of in-flight batches.
4. Provide waiting/backpressure when consumers lag.
5. Add error/cancellation paths that stop the query and release connections.
6. Define clearly when a batch is durably processed and eligible for checkpointing.

Memory in this model scales roughly with batch size times allowed queued batches, not total row count. Still, remember **byte size per item** matters: a 250-row cap is inadequate if each row holds a multi-megabyte string.

### Should you use `parallelStream()` on a `ResultSet`?

Do not turn a `ResultSet` into a parallel stream sharing one cursor across threads. `ResultSet`/`Connection` have no universal thread-safety contract for concurrent reads.

If work can be partitioned by key ranges, run **independent queries on separate connections**, each scanning a disjoint key range while controlling pool size and result ordering. That is an architectural choice, not just swapping `stream()` for `parallelStream()`.

## 9. Do not return a lazy `Stream` after closing JDBC resources

Another seemingly memory-saving idea is returning `Stream<OrderRow>` from a repository. Yet if the repository closes `Connection` before the caller iterates, the stream breaks:

~~~java
// Broken lifecycle: illustrative example.
Stream<OrderRow> findAll() throws SQLException {
    try (Connection c = dataSource.getConnection();
         PreparedStatement ps = c.prepareStatement(SQL);
         ResultSet rs = ps.executeQuery()) {

        return createLazyStream(rs); // Cursor closes on return!
    }
}
~~~

Conversely, if the repository leaves the connection **open** and relies on callers remembering `stream.close()`, the system easily leaks pooled connections when callers forget or exceptions occur.

Three safer designs:

| Design | Resource ownership boundary |
| --- | --- |
| `scanOrders(consumer)` | Repository opens and closes JDBC inside the same method |
| `withOrders(Function<ResultSet, T>)` or similar callback | Repository keeps JDBC open until the callback completes |
| Carefully designed `CloseableIterator`/cursor wrapper | Caller must use `try-with-resources`; wrapper closes ResultSet, Statement, and Connection |

For basic-to-intermediate JDBC codebases, **scoped synchronous callbacks** are easier to test and leak far fewer resources than under-specified lazy stream APIs.

## 10. Consumer speed and connection hold time

Processing row by row inside a callback saves RAM, yet another issue emerges: **the consumer may be too slow**.

Example:

~~~java
scanner.scanOrders(1L, Long.MAX_VALUE,
        (id, amount, status) -> {
            // Discouraged: per-row network API call can prolong
            // transactions and hold connections open for a long time.
            remoteService.sendOneOrder(id, amount, status);
        });
~~~

If the remote API takes hundreds of milliseconds per row, the connection and transaction can stay held for hours. This leads to:

- Exhausting the connection pool, hurting other requests.
- Holding DB snapshots/MVCC or locks longer than necessary.
- Hitting timeouts if the DB network or consumer link glitches.
- Raising the risk of mid-job failure without a checkpoint.
- External side effects inside a transaction cannot be undone by JDBC rollback.

Improvement options:

- Spool to a temporary file and process from disk after closing the DB connection.
- Use bounded batches if the sink supports batch writes.
- Use a bounded queue with backpressure and durable checkpoints.
- Use **keyset pagination**, reading one page and releasing the connection.
- Design retries/idempotency at the sink.

**No option fits every business requirement.** If an absolute consistent snapshot across the entire dataset is required, a long transaction/cursor may make sense once DB cost and configuration are accounted for. When resumability and short connection hold times take priority, keyset pagination is usually more practical.

## 11. Keyset pagination: processing many small pages

With a **unique, immutable, indexed** `order_id` key, you can read page by page:

~~~sql
SELECT order_id, amount, status
FROM orders
WHERE order_id > ? AND order_id <= ?
ORDER BY order_id ASC
LIMIT ?;
~~~

**Note:** `LIMIT` is supported by PostgreSQL/MySQL, **not universal SQL across all DBMSs**. SQL Server and Oracle use their own pagination syntax. Parameterizing `?` for page size also requires driver support in that position.

### 11.1. Workflow

1. Determine the upper key boundary, e.g., `upperId` at job start.
2. Initialize `lastId` below the first key to process.
3. Query `WHERE order_id > lastId AND order_id <= upperId ORDER BY order_id LIMIT pageSize`.
4. Process each row of the page; after each successful row, update `lastId`.
5. At end of page, close `ResultSet`, statement, and connection.
6. If a page yields zero rows, finish the job.
7. For resumable jobs, **persist checkpoints only after data is durably written**.

~~~mermaid
flowchart TD
    S["lastId + upperId"] --> Q["SELECT page WHERE id > lastId"]
    Q --> R{"Page has rows?"}
    R -->|No| E["Done"]
    R -->|Yes| P["Process rows, count <= N"]
    P --> K["Save checkpoint after sink confirms"]
    K --> Q
~~~

### 11.2. Paginated Java example without accumulating data

~~~java
import java.io.IOException;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import javax.sql.DataSource;

public final class PagedOrderScanner {
    private final DataSource dataSource;

    public PagedOrderScanner(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long scan(
            long lastProcessedId,
            long upperId,
            int pageSize,
            OrderConsumer consumer) throws SQLException, IOException {

        if (pageSize < 1 || pageSize > 1000) {
            throw new IllegalArgumentException(
                    "pageSize must be between 1..1000");
        }
        Objects.requireNonNull(consumer, "consumer");

        // PostgreSQL/MySQL syntax; adapt for other DBMSs.
        String sql = "SELECT order_id, amount, status "
                   + "FROM orders "
                   + "WHERE order_id > ? AND order_id <= ? "
                   + "ORDER BY order_id ASC LIMIT ?";

        long current = lastProcessedId;
        long processed = 0L;

        while (current < upperId) {
            long rowsInPage = 0L;

            // Fresh connection per page (from pool).
            try (Connection c = dataSource.getConnection();
                 PreparedStatement ps = c.prepareStatement(
                         sql,
                         ResultSet.TYPE_FORWARD_ONLY,
                         ResultSet.CONCUR_READ_ONLY)) {

                ps.setLong(1, current);
                ps.setLong(2, upperId);
                ps.setInt(3, pageSize);

                try (ResultSet rs = ps.executeQuery()) {
                    while (rs.next()) {
                        long id = rs.getLong("order_id");
                        if (rs.wasNull() || id <= current || id > upperId) {
                            throw new SQLException(
                                    "Invalid row ordering or key");
                        }

                        BigDecimal amount =
                                rs.getBigDecimal("amount");
                        String status = rs.getString("status");

                        if (amount == null || status == null) {
                            throw new SQLException(
                                    "Record violates NOT NULL contract");
                        }

                        consumer.accept(id, amount, status);
                        current = id;
                        processed++;
                        rowsInPage++;
                    }
                }
            }

            if (rowsInPage == 0) {
                break; // No more rows in range.
            }
        }

        return processed;
    }
}
~~~

This code **returns no `List`** and holds no connection across pages. `lastProcessedId` is the initial checkpoint; callers should pass an ID below the first key to process. `upperId` must fit the target dataset, such as reading `MAX(order_id)` at job start; never pick an arbitrary bound without checking the schema. If negative keys, non-sequential keys, or composite orderings are needed, redesign predicates and checkpoints accordingly.

**What production systems still need:** The in-memory variable `current` advances immediately after each callback finishes; it is **not a durable checkpoint**. If the process dies mid-page, callers need persistent checkpoints written after sink durability, tolerating re-reading the last row via idempotent processing. Exactly-once semantics cannot be guaranteed by `id > ?` alone.

### 11.3. Keyset does not equal a snapshot

When each page executes in its own transaction, data can mutate between pages:

- New rows with IDs between `lastId` and `upperId` can appear on later pages.
- New rows with IDs below `lastId` may never be seen.
- Rows deleted after one page disappear from subsequent pages.
- Non-key columns can be updated between reads; reports do not necessarily reflect a single instant.

The `upperId` bound fixes the **ID range**, not a consistent snapshot of all columns. When business rules require a consistent snapshot, use DBMS-provided isolation/transactions or snapshot tools, balancing the extra cost of retaining row versions.

### 11.4. Why not just use `OFFSET`?

~~~sql
SELECT order_id, amount, status
FROM orders
ORDER BY order_id
LIMIT ? OFFSET ?;
~~~

With large `OFFSET`, the DBMS may scan/skip many preceding rows before returning a page; concurrent inserts/deletes also shift positions, causing duplicates or skipped rows. Keyset predicates over indexed keys are typically faster and steadier for large sequential scans.

However, keyset requires clear ordering. When sorting by `created_at` where duplicates occur, use a composite key like `(created_at, order_id)` and matching seek predicates, not timestamp alone.

## 12. When only aggregates are needed, push calculations to SQL

Do not load a million rows into a `List` just to count them:

~~~java
List<OrderRow> orders = findAllOrders();
long count = orders.size();
~~~

Replace with:

~~~sql
SELECT COUNT(*) AS total
FROM orders
WHERE status = ?;
~~~

JDBC:

~~~java
String sql = "SELECT COUNT(*) AS total "
           + "FROM orders WHERE status = ?";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "PAID");

    try (ResultSet rs = ps.executeQuery()) {
        if (rs.next()) {
            long count = rs.getLong("total");
            // Handle count.
        }
    }
}
~~~

Likewise, use `SUM`, `AVG`, `MIN`, `MAX`, and `GROUP BY` when business rules match. Databases are built to optimize set operations; shipping every row to Java for simple aggregation adds needless network, CPU, and heap cost.

Also watch out for complex SQL aggregates straining server resources. Check indexes and execution plans; not every `GROUP BY` query is cheap.

## 13. Shrinking individual row size

Memory depends on more than **row count**. One row can hold BLOBs, CLOBs, large JSON, or dozens of columns:

~~~sql
-- Avoid fetching large columns if only short metadata is needed.
SELECT order_id, amount, status
FROM orders
WHERE order_id BETWEEN ? AND ?;
~~~

Good practices:

- Project **only columns** required by the consumer; never use `SELECT *` in large exports.
- Push exact filters into SQL instead of pulling everything and filtering in Java.
- Pick keys and indexes suited to `WHERE` and `ORDER BY`.
- Use `getBigDecimal` for `DECIMAL` to avoid precision loss.
- For large BLOBs/CLOBs, prefer `getBinaryStream`/`getCharacterStream` instead of `getBytes`/`getString` materializing the full value.
- Avoid mapping rows into heavy object graphs with nested collections when the consumer needs only a few fields.
- Keep sensitive payloads out of logs and unauthorized temp files.

A `List` of 1,000 rows where each holds a multi-megabyte string still exhausts memory. Measure **data bytes**, not just element count.

## 14. Watch out when using ORMs, RowSets, and JSON serializers

Although this lesson focuses on standard JDBC, the same root causes appear in higher layers:

- **ORM persistence context:** iterating over many entities without clearing the session/context can retain thousands of entities in first-level cache.
- **CachedRowSet/WebRowSet:** these actively cache results in memory for disconnected use; they do not replace streaming for huge datasets.
- **Serializers:** some libraries emit JSON only after receiving a full `List`; use streaming writers/serializers when the API supports them.
- **Queues:** a fast JDBC producer pushing DTOs into an unbounded queue simply moves OOM from the repository to the worker.
- **Reactive APIs:** calling `collectList` or buffering the whole stream still materializes everything despite upstream streaming.

Naming an API "stream" does not prove memory stays constant. Inspect **the entire data path** from driver to sink.

## 15. Correctness: read completely, no duplicates, no losses

Memory optimization must never break accuracy.

Risks to guard against:

1. **Missing `ORDER BY`:** row order has no guarantee; ID checkpoints make no sense if order is arbitrary.
2. **Using `LIMIT` and forgetting subsequent pages:** exports only a fraction of the data.
3. **Changing queries mid-resume:** altered filters make output sets inconsistent.
4. **Saving checkpoints before sink confirmation:** crashes leave unwritten rows falsely marked complete.
5. **Non-idempotent retries:** a page can be emitted twice after failure.
6. **Holding `ResultSet` past its transaction/connection:** throws errors or reads corrupt state on closed resources.
7. **Not distinguishing `NULL`:** `getLong` returns 0 for SQL NULL; call `wasNull()` when columns are nullable or validating contracts.
8. **Long transactions timing out/aborting:** huge jobs fail late without a resume or chunking plan.

When simply reading a committed snapshot to export a file, an appropriate read transaction closed after processing works cleanly. When mutating the DB mid-scan, explicitly design transaction, locking, batching, and error-recovery rules; never turn a read callback into ad-hoc commits.

## 16. Benchmarking memory usage on realistic data

A program running smoothly on 100 rows does not prove readiness for 10 million rows. Test on your target driver/DBMS with representative data.

### 16.1. Metrics to measure

| Metric | Purpose |
| --- | --- |
| **Peak Java heap** | Detects collections or driver buffers growing with total rows |
| **RSS/native memory** | Reveals off-heap allocations, socket/driver buffers |
| **GC pauses and allocation rate** | Shows excessive temporary object churn |
| **Rows/second** | Evaluates real throughput |
| **DB round trips/fetch count** | Verifies whether `fetchSize` and cursors take effect |
| **Connection/transaction duration** | Flags cursors/transactions held too long |
| **Pool active/waiting** | Evaluates impact on concurrent requests |
| **Row counts and output checksums** | Verifies no missing or duplicate data |
| **Pending batch count** | Confirms backpressure truly bounds memory |
| **Cleanup time on failure** | Checks for leaked result sets, connections, file handles |

Good tests step through **increasing row scales**: 10k, 100k, 1M... The goal is not identical instantaneous heap numbers at all times, but preventing peak memory from climbing roughly linearly with **total row count** while row width and fetch/batch settings remain constant.

### 16.2. Which test proves code no longer loads everything into a List?

Use a test dataset larger than what fits in a `List` within a strict memory budget. Run:

- **Baseline:** `findAll()` loading every row into a `List`.
- **Consumer:** `scanOrders(consumer)` writing each row to a non-retaining sink.
- **Bounded batch:** processing 250-row batches with no unbounded queue.
- **Keyset:** processing 500-row pages and closing connections after each page.

Compare peak memory and runtime. If the consumer still scales memory with total data, check driver streaming, serializer/output buffers, retained references in callbacks, or memory leaks.

### 16.3. Failure cases to test

- Empty result set: callback never runs; resources still close.
- Single row and exact batch boundary: not processed twice.
- Final batch smaller than `BATCH_SIZE`: still processed.
- Callback throws `IOException` mid-loop: result set, statement, and connection close.
- SQL timeout or connection drop mid-fetch: error propagates, never returns false success.
- Slow consumer or canceled request: connection is not held indefinitely.
- Driver ignores `fetchSize` as expected: measure memory and identify working settings.
- Keyset under concurrent inserts/deletes: consistency policy is documented and tested.
- Job resume: zero lost data when failing right after durable sink write and before checkpoint save.
- Small pool with concurrent jobs: pool is not exhausted by open cursors.
- Failed output file: temp/incomplete output is cleaned up per policy.

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| `List<OrderRow> findAll()` on huge tables | Heap scales with total rows | Callbacks, bounded batches, or pagination |
| `setFetchSize(500)` while still calling `rows.add(...)` endlessly | Driver may batch-fetch yet app retains everything | Remove overall list or bound size |
| Using `setMaxRows(500)` thinking it exports everything | Reads at most 500 rows | Use fetch size or full pagination |
| Returning a `Stream` tied to a closed `ResultSet` | Lazy read fails | Scope JDBC inside callbacks or proper cursor wrappers |
| Unbounded queues | OOM in downstream workers | Bounded queues and backpressure |
| Sending HTTP per row inside a long transaction | Occupies connections, holds snapshots/locks | Batches, staging files, pagination |
| Million-row `OFFSET` | Scans/skips huge rows, drifts on data edits | Keyset with indexes/stable keys |
| Catching errors and returning partial `List` | Caller mistakes partial data for complete | Propagate error, mark partial state, resume policy |
| Ignoring `NULL` vs. getter primitive defaults | Corrupt data | Object getters or `wasNull()` |
| Assuming `while (rs.next())` equals driver streaming | Can still OOM in driver | Test on real DBMS/driver |

## 18. Practice exercises

### Exercise 1 — Memory analysis

Given:

~~~java
List<UserDto> users = new ArrayList<>();
while (rs.next()) {
    users.add(mapUser(rs));
}
sendToClient(users);
~~~

Name at least three places that may hold copies of the data and propose a design that avoids loading all `users` before sending.

**Hint:** Driver buffer, `users` list, and serializer/output buffer. Use a callback writing sequentially to a streaming writer/serializer and verify driver fetch behavior.

### Exercise 2 — Verifying `fetchSize`

A developer calls `ps.setFetchSize(100)` yet still sees heap grow with row count. Can we conclude JDBC is broken?

**Hint:** No. The driver may still materialize the result or the callback may retain every DTO. `fetchSize` is a hint, not a memory cap.

### Exercise 3 — Synchronous vs. asynchronous batches

What hazard lurks in this snippet?

~~~java
List<OrderRow> batch = new ArrayList<>();
while (rs.next()) {
    batch.add(mapOrder(rs));
    if (batch.size() == 200) {
        executor.submit(() -> processBatch(batch));
        batch.clear();
    }
}
~~~

**Hint:** The lambda holds a reference to the list being mutated by `clear`; data can be lost/corrupted or accessed unsafely across threads. Use immutable copies, bounded executors/queues, and backpressure waiting.

### Exercise 4 — Consistency during pagination

A job saves `lastId=5000`, then a new row with `id=3000` is inserted. The next read queries `WHERE id > 5000`. Will the new row be read?

**Hint:** No. Keyset by key does not provide a complete snapshot when rows are inserted with earlier keys. Define job dataset/snapshot rules.

### Exercise 5 — Avoiding lost data on retry

The sink durably accepted row `id=800`, yet the process crashes before saving the checkpoint. After restart, the job may resend row 800. What design is needed?

**Hint:** Idempotency or key-based upsert/deduplication at the sink; checkpoint only after durable confirmation and manage retry scope.

### Exercise 6 — Choosing a strategy

Choose among (a) small capped `List`, (b) row-by-row callback, (c) bounded batch, (d) keyset pagination for: a 50-row screen, a 100,000-row CSV, a 200-row batched API sync, and a 20M-row resumable job.

**Hint:** (a), (b), (c), (d) respectively. In practice, keyset can combine with batches or callbacks.

---

## 19. Pre-production checklist

- [ ] Query selects only needed columns, with suitable filters and `ORDER BY`.
- [ ] No unbounded collection, queue, or `StringBuilder` lies on the data path.
- [ ] `ResultSet`, `PreparedStatement`, and `Connection` close explicitly.
- [ ] No lazy stream/cursor is returned after closing JDBC resources.
- [ ] Synchronous consumers retain no DTOs; async consumers use bounded queues/batches.
- [ ] Verified `setFetchSize` and driver/DBMS prerequisites for incremental fetching.
- [ ] Heap budget defined, memory/GC measured, and tested at high row counts.
- [ ] For long transactions/cursors, snapshots, timeouts, and pool impact have been evaluated.
- [ ] For keyset, sort keys are stable, indexed, and mutation policy is defined.
- [ ] Checkpoints/idempotency exist if jobs require resume.
- [ ] SQL/I/O/cancel errors never publish incomplete output as complete.
- [ ] Sensitive data never leaks into logs, temp files, or unauthorized queues.

**Core principle:** To **avoid loading an entire `ResultSet` into large lists** in JDBC, structure data flow as **read → process/write immediately → release**, or retain at most a bounded batch. Combine that with real driver fetch configuration, SQL row limits, connection lifecycle management, and pagination when needed. The goal is not eliminating every `List`, but **never letting memory grow with the total number of rows the business task processes**.
