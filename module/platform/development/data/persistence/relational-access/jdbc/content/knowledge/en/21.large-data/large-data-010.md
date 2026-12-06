# Coordinating Large Data with Transactions and Connection Hold Time

When a Java application processes hundreds of thousands of records, large files, or binary data through **JDBC**, the challenge is not just query speed. A long-running read loop can tie up a `Connection` for minutes; a transaction writing millions of rows can hold locks for a long time, generate massive transaction logs, and exhaust connections in the pool. Conversely, splitting work into pieces without managing checkpoints can lead to missing or duplicate data after failures.

Within the **Large Data** chapter of the JDBC module, this lesson focuses on coordinating **data retrieval approaches**, **transaction boundaries**, **connection hold time**, and **job recoverability**. Techniques use standard APIs like `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, `setFetchSize()`, `executeBatch()`, `commit()`, and `rollback()`, while highlighting differences that must be verified against the driver and database management system (DBMS).

## 1. Distinguishing Three Time Spans

The following three concepts are related but not identical:

| Concept | When does it start? | When does it end? | Risk if too long |
| --- | --- | --- | --- |
| **Connection hold time** | Application borrows `Connection` from `DataSource`/pool. | `Connection.close()`, typically returning the connection to the pool. | Pool exhaustion; other requests block waiting for connections. |
| **Transaction duration** | A DB transaction starts per auto-commit mode and DBMS rules. | `commit` or `rollback` (or statement completion under auto-commit). | Long-held locks/old data versions, log pressure, hard failure recovery. |
| **ResultSet/cursor usage duration** | Executing the query and beginning to fetch results. | Finishing reading or closing `ResultSet`/`Statement`. | Holds driver/server resources, memory, and usually the connection; sometimes holds the transaction. |

A common example:

```text
Borrow Connection
    │
    ├── SELECT millions of records
    │      └── for (rs.next()) {
    │             call HTTP API; process image; write remote file
    │          }
    │
    └── close Connection

=> One request holds a DB connection for the entire HTTP/I/O wait.
```

Even when the SQL query runs fast, slow `ResultSet` consumption or holding the connection while waiting on external services still ties up the pool. When `autoCommit=false`, the transaction may stay open for that entire duration; locking and snapshot retention depend on the DBMS.

**Foundational rule:** borrow `Connection` **as late as possible**, finish DB work **as early as possible**, and return the connection **before** performing CPU/I/O steps independent of the DB. Still, never sacrifice business atomicity merely to shorten transaction duration: SQL operations that must succeed together must still sit inside an appropriate transaction.

## 2. Choosing a Read Model: Collect All, Cursor, or Pagination

| Model | Advantage | Cost and suitable conditions |
| --- | --- | --- |
| `rs.next()` adding everything to a `List` | Simple; releases the connection as soon as reading finishes. | Prone to heap overflow if row count or single-row size is large. Fits only data with clear bounds. |
| Streaming `ResultSet` with `setFetchSize` | Reduces memory loaded at once if the driver truly applies incremental fetching. | `ResultSet` and `Connection` must stay open across the loop; cursors can hold transactions/snapshots long. |
| **Keyset pagination** by a sorted key | Holds connection only briefly per small page, then closes and processes outside DB. | More queries; requires a stable sort key, checkpoints, and awareness that data may change between pages. |
| DBMS bulk/staging tools | Can optimize bulk load/export using DBMS native tools. | Depends on driver, DBMS, formats, permissions, and distinct transaction semantics. |

No single technique is universally best. If you need to process several million records with external API calls, **paginating and returning the connection between pages** is usually safer operationally than holding one cursor open until the entire job ends. If you only need an aggregate, let the DBMS run `COUNT`/`SUM`/`GROUP BY` instead of transferring all rows to Java.

### Why is large `OFFSET` usually a poor choice?

Pagination like:

```sql
SELECT id, amount
FROM ledger_events
ORDER BY id
OFFSET 500000 ROWS FETCH NEXT 200 ROWS ONLY;
```

can force the DBMS to scan and skip huge numbers of rows before returning a single page. When rows are inserted or deleted between pages, relative positions shift and can cause duplicate reads or skipped records. `OFFSET`/`FETCH` syntax also varies across DBMSs.

**Keyset pagination** relies on the last value from the previous page:

```sql
SELECT id, amount
FROM ledger_events
WHERE id > ?
ORDER BY id;
```

This approach uses an index on `id` far more efficiently in many situations, though page size must be capped with DBMS-appropriate `FETCH FIRST`/`LIMIT`/`TOP` syntax or `Statement.setMaxRows(...)`; JDBC-side limits do not guarantee the DBMS optimizes scanning like a SQL-level limit clause.

## 3. Example: Reading Page by Page, Closing `Connection` Before Slow Processing

Suppose an events table has this illustrative schema:

```sql
CREATE TABLE ledger_events (
    id BIGINT PRIMARY KEY,
    event_code VARCHAR(100) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL
);
```

The class below reads only **one bounded page**. By the time the method returns `List`, `ResultSet`, `PreparedStatement`, and `Connection` are already closed. Sending data to an API or generating reports can then happen **afterward** without holding a DB connection.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class EventPageReader {
    private final DataSource dataSource;

    public EventPageReader(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public long highestIdAtStart() throws SQLException {
        String sql = "SELECT COALESCE(MAX(id), 0) FROM ledger_events";
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(sql);
             ResultSet rs = ps.executeQuery()) {
            return rs.next() ? rs.getLong(1) : 0L;
        }
    }

    public List<Event> readAfter(long lastId, long upperId, int pageSize)
            throws SQLException {
        if (lastId < 0 || upperId < lastId
                || pageSize <= 0 || pageSize > 1000) {
            throw new IllegalArgumentException("Invalid page range");
        }

        String sql = "SELECT id, event_code, amount "
                   + "FROM ledger_events "
                   + "WHERE id > ? AND id <= ? ORDER BY id";

        List<Event> page = new ArrayList<>(pageSize);
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(
                     sql, ResultSet.TYPE_FORWARD_ONLY,
                     ResultSet.CONCUR_READ_ONLY)) {
            ps.setLong(1, lastId);
            ps.setLong(2, upperId);
            ps.setMaxRows(pageSize);  // JDBC-level result cap.
            ps.setFetchSize(Math.min(pageSize, 200)); // Hint only.
            ps.setQueryTimeout(30);  // Seconds; driver support may vary.

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    page.add(new Event(
                            rs.getLong("id"),
                            rs.getString("event_code"),
                            rs.getBigDecimal("amount")));
                }
            }
        }
        return page;
    }

    public static final class Event {
        public final long id;
        public final String code;
        public final BigDecimal amount;

        public Event(long id, String code, BigDecimal amount) {
            this.id = id;
            this.code = Objects.requireNonNull(code);
            this.amount = Objects.requireNonNull(amount);
        }
    }
}
```

An illustrative orchestration loop:

```java
EventPageReader reader = new EventPageReader(dataSource);
long lastId = 0;
long upperId = reader.highestIdAtStart();

while (lastId < upperId) {
    List<EventPageReader.Event> page =
            reader.readAfter(lastId, upperId, 200);
    if (page.isEmpty()) {
        break;
    }

    // Perform slow processing after Connection has closed.
    for (EventPageReader.Event event : page) {
        processEvent(event); // See checkpoint/idempotency section below.
    }
    lastId = page.get(page.size() - 1).id;
}
```

This orchestration snippet is an **algorithmic illustration** for positive integer `id` keys, where `highestIdAtStart()` captures an upper bound at job start and `processEvent(...)` is application business logic. Never persist `lastId` to a durable checkpoint until the page has finished processing successfully. If IDs can be negative or the source does not follow ascending order, choose an appropriate key/checkpoint design.

**Strength:** after reading each page, the connection is returned to the pool. External processing steps do not hold an open JDBC transaction. Page size is bounded, so memory is also bounded by row count (in the example, all columns are moderate-sized data).

**Critical limitation:** ascending `id` keys and `upperId` bound the range at start time, yet **do not guarantee a consistent snapshot** across multiple transactions. A record with `id <= upperId` can still be modified or deleted between pages; new rows inserted late with smaller IDs can be missed. To get a stable snapshot, use DBMS consistency mechanisms (snapshots/exports), immutable state columns, or stage the target IDs/inputs at a fixed point in time. Never trade away job correctness merely by picking keyset pagination.

## 4. When You Need to Stream a Large `ResultSet`

JDBC provides `Statement.setFetchSize(int rows)` and `ResultSet.setFetchSize(int rows)` to **hint** how many rows the driver should fetch per batch:

```java
try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "SELECT id, event_code FROM ledger_events ORDER BY id",
             ResultSet.TYPE_FORWARD_ONLY,
             ResultSet.CONCUR_READ_ONLY)) {

    ps.setFetchSize(500); // Hint, not a total row limit.
    try (ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong(1);
            String code = rs.getString(2);
            // Fast processing only; do not block on HTTP or remote calls.
        }
    }
}
```

**Distinguishing `fetchSize` and `maxRows`:**

| API | Purpose |
| --- | --- |
| `setFetchSize(500)` | Hints the driver to retrieve rows in batches, **does not cap total rows**. |
| `setMaxRows(500)` | Caps maximum rows a `ResultSet` can hold, **does not mean the driver only reads 500 rows from the server**. |
| `setQueryTimeout(30)` | Asks the driver to limit statement execution time; **not an absolute deadline for the whole job**. |

Streaming behavior depends on the driver/DBMS:

- **PostgreSQL JDBC:** cursor behavior via `fetchSize > 0` typically requires `autoCommit=false` along with other driver prerequisites. In that mode, the read transaction stays open throughout cursor consumption and pins snapshots longer. Re-enabling auto-commit can cause the driver to fetch results differently; consult documentation for your exact driver version.
- **MySQL Connector/J:** provides streaming and cursor retrieval modes via driver-specific options; never assume `setFetchSize(500)` triggers cursor mechanics identical to PostgreSQL.
- **Other drivers:** may prefetch large chunks or ignore the hint. Only measuring real memory, network, and server behavior in the target environment confirms actual streaming.

Inside a `ResultSet` loop, strictly avoid long waits unrelated directly to DB access—especially synchronous HTTP requests, user input, compressing large files, or unbounded retries. If streaming is unavoidable because individual rows are huge, manage connection hold time as **a budgeted resource**, not merely by Java memory limits.

## 5. Writing Large Data: Small Batches Do Not Equal Small Transactions

`PreparedStatement.addBatch()` and `executeBatch()` reduce overhead when writing many rows, yet **batch size does not determine transaction length**.

```text
Approach A:
  BEGIN
    executeBatch(500)
    executeBatch(500)
    ... 2,000 times
  COMMIT
  => One huge transaction, holding locks/logs for a long time.

Approach B:
  BEGIN → executeBatch(500) → COMMIT → return Connection
  BEGIN → executeBatch(500) → COMMIT → return Connection
  ...
  => Many short transactions; requires per-chunk checkpoints and recovery.
```

| Decision | What do you gain? | Trade-off |
| --- | --- | --- |
| Single commit after all data | All-or-nothing across the entire load if supported by DBMS and statements. | Long transaction, heavy resources, expensive rollback. |
| Commit per chunk | Short transactions, lower connection hold between chunks, easier checkpoints. | No all-or-nothing across the whole load; prior chunks stay committed if a later chunk fails. |
| Bulk loader/staging | Can optimize wire/write speed for very large datasets. | Depends on DBMS and transaction/validation setup; requires result reconciliation. |

**Choose commit boundaries by business invariants, not a fixed "optimal" number.** Splitting a money transfer into two transactions to reduce locks breaks atomicity; conversely, importing independent report pages can commit per page when paired with business keys and proper retry handling.

## 6. JDBC Example: Writing Chunks and Returning the Connection After Commit

Suppose we need to write events into a table:

```sql
CREATE TABLE imported_events (
    source_id BIGINT PRIMARY KEY,
    amount DECIMAL(18, 2) NOT NULL
);
```

Each chunk below contains a bounded number of rows (e.g., 200). The method **does not open a Connection while validating input**, opens one transaction for the chunk, checks `executeBatch()`, and either calls `commit` or `rollback` before returning the connection. Orchestrating file reads, building chunks, and calling external services happen outside this method.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;
import javax.sql.DataSource;

public final class EventChunkWriter {
    private final DataSource dataSource;

    public EventChunkWriter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public void writeChunk(List<ImportRow> rows) throws SQLException {
        Objects.requireNonNull(rows, "rows");
        if (rows.isEmpty()) {
            return;
        }
        if (rows.size() > 500) {
            throw new IllegalArgumentException("Chunk too large for example");
        }
        for (ImportRow row : rows) {
            Objects.requireNonNull(row, "row");
            if (row.sourceId <= 0 || row.amount == null) {
                throw new IllegalArgumentException("Invalid row data");
            }
        }

        String sql = "INSERT INTO imported_events (source_id, amount) "
                   + "VALUES (?, ?)";

        try (Connection connection = dataSource.getConnection()) {
            // Example manages transactions itself, not under a transaction manager.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Requires initial Connection autoCommit=true");
            }
            connection.setAutoCommit(false);

            boolean finished = false;
            Throwable primaryFailure = null;
            try {
                try (PreparedStatement ps = connection.prepareStatement(sql)) {
                    for (ImportRow row : rows) {
                        ps.setLong(1, row.sourceId);
                        ps.setBigDecimal(2, row.amount);
                        ps.addBatch();
                    }

                    int[] counts = ps.executeBatch();
                    if (counts.length != rows.size()) {
                        throw new SQLException("Missing results for some rows");
                    }
                    for (int i = 0; i < counts.length; i++) {
                        int n = counts[i];
                        if (n != 1 && n != Statement.SUCCESS_NO_INFO) {
                            throw new SQLException(
                                    "Statement " + i + " returned count " + n);
                        }
                    }
                }

                connection.commit();
                finished = true;
            } catch (SQLException | RuntimeException failure) {
                primaryFailure = failure;
                try {
                    connection.rollback();
                    finished = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                if (finished) {
                    try {
                        // Reset auto-commit only after the transaction has ended.
                        connection.setAutoCommit(true);
                    } catch (SQLException resetFailure) {
                        if (primaryFailure != null) {
                            primaryFailure.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
                // If transaction state is uncertain, do not force
                // autoCommit=true; the pool should evict/reset failed connections.
            }
        }
    }

    public static final class ImportRow {
        public final long sourceId;
        public final BigDecimal amount;

        public ImportRow(long sourceId, BigDecimal amount) {
            this.sourceId = sourceId;
            this.amount = amount;
        }
    }
}
```

**Points worth noting in this example:**

1. `DataSource` is called only after chunk data is ready. Normalize numeric formats, verify precision, and enforce business rules before sending SQL whenever possible.
2. `setAutoCommit(false)` begins manual transaction control; a single `executeBatch()` is not equivalent to committing.
3. `Statement.SUCCESS_NO_INFO` (`-2`) is accepted here because this is a single-row `INSERT` with a unique `source_id` key, yet it **does not report the exact affected row count**. If business logic requires verifying exact updated row counts, design a dedicated check or reject that status.
4. `BatchUpdateException` is a `SQLException`: the catch path rolls back the entire chunk rather than automatically committing items reported as executed.
5. Only after `commit()` succeeds does the method return normally. If `commit()` loses the connection, commit status may be **unknown**; throwing and rolling back afterward cannot prove "nothing was written." Hence safe retries need source-key constraints/idempotency.
6. `try-with-resources` closes `PreparedStatement` and `Connection`; resetting session/pool state must follow the connection pool library used by your application.

**Scope note:** `writeChunk` guarantees atomicity **within a single chunk** when the DBMS supports transactions, not across all chunks of the whole load. Using multiple `Connection`s in parallel for chunks can boost throughput while also increasing lock contention, I/O load, and pool usage; never spawn unbounded threads.

## 7. Checkpoints and Idempotency: Prerequisites for Safe Re-Runs

Suppose a job processes 10,000 events with a chunk size of 200, commits the first chunks, and then loses connectivity before reporting completion. Starting over from the beginning and re-running all `INSERT`s will hit duplicate-key errors or create duplicate records if the schema does not protect against them. Saving "which ID we reached" **before** finishing writing data can cause skipped rows on restart.

A common design:

```mermaid
flowchart TD
    A[Read committed checkpoint] --> B[Read next page/chunk]
    B --> C[Validate and prepare data outside Connection]
    C --> D[Begin DB transaction]
    D --> E[INSERT/UPDATE data with business key]
    E --> F[UPDATE checkpoint in same transaction]
    F --> G{All conditions met?}
    G -->|Yes| H[COMMIT and return Connection]
    G -->|No| I[ROLLBACK and report error]
    H --> J{More data?}
    J -->|Yes| B
    J -->|No| K[Reconcile and complete job]
```

If data and checkpoints live in the **same transactional database**, updating the checkpoint **in the same transaction as the processed rows** avoids the "marked complete without writing data" state. SQL illustration:

```sql
-- Runs inside the same transaction as the chunk's INSERT/UPDATE.
UPDATE import_progress
SET last_source_id = ?
WHERE job_id = ?
  AND last_source_id = ?;
```

The `last_source_id = ?` predicate detects if another worker updated the checkpoint; verify `executeUpdate() == 1` before calling `commit`. Depending on requirements, add a version/lease so only one worker owns the job. The checkpoint table must be designed and initialized separately; this snippet illustrates the idea, not a universal schema for all jobs.

For jobs sending emails, calling HTTP APIs, or writing to another system, **JDBC transactions do not wrap external side effects**. You may need transactional outboxes, queues, destination idempotency keys, and bounded retries. The term "exactly once" should only be used once both the data path and side effects have proper safeguards.

### Distinguishing commit failures from pre-commit failures

| Failure point | Safe conclusion |
| --- | --- |
| SQL failure before `commit`, `rollback` succeeds | Uncommitted changes in this transaction were rolled back (for transactional DBMSs). |
| `BatchUpdateException` while transaction is still open | Do not assume positive counts were committed. |
| `commit` loses connection or times out | Outcome may be indeterminate; verify via idempotency/source key or status query before retrying. |
| Chunk committed, next chunk fails | Prior chunks persist; recovery must rely on checkpoints/constraints, not rolling back everything over a new connection. |

## 8. BLOBs/CLOBs and Very Large Single Records

A single record itself can be huge, such as a `BLOB` attachment or `CLOB` text payload. Calling `ResultSet.getBytes(...)` for a file hundreds of MB in size can allocate a massive array on the heap. `PreparedStatement.setBinaryStream(...)` and `ResultSet.getBinaryStream(...)` allow working with streams when supported by the driver/DBMS:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import javax.sql.DataSource;

// sourceFile and dataSource must be configured/validated beforehand.
try (InputStream in = Files.newInputStream(sourceFile);
     Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(
             "INSERT INTO attachments (id, content) VALUES (?, ?)")) {
    ps.setLong(1, attachmentId);
    ps.setBinaryStream(2, in); // JDBC 4.0 provides lengthless overload.
    ps.executeUpdate();
}
```

This is a **method-body snippet**: `sourceFile`, `attachmentId`, and `dataSource` are declared in an outer scope, and the `attachments` table has an appropriate binary column. Lengthless overloads are not optimized identically by every driver; some require exact length or may buffer data. Streams must **remain open until the statement finishes executing**; never return an `InputStream` tied to a `ResultSet` and close the connection before reading.

**Challenge with LOBs:** if the source data resides over a slow network, streaming from the source through `InputStream` directly into the DB within one statement can **hold the DB connection for the entire source read time**. Where architecturally appropriate, consider loading the source into secure temporary storage before borrowing a connection, or placing large content in object storage and keeping only identifiers/metadata in the DB. Evaluate atomicity between the DB and file storage, temp-file cleanup, permissions, and security.

When reading a `BLOB` out to a file:

- `getBinaryStream(...)` can help avoid holding the entire file in RAM.
- Copying the stream to a slow destination still keeps `ResultSet` and `Connection` open until reading finishes, unless data was copied to intermediate storage.
- Never call `ResultSet.getBytes(...)` out of "convenience" on files that can grow very large; never keep `Blob`/`Clob` or JDBC streams for use outside the connection lifecycle without explicit driver guarantees.

## 9. Timeouts, Pool Pressure, and Monitoring

When an application runs multiple large tasks concurrently, the total number of held connections can exhaust the pool even when the DBMS still has idle CPU. Useful metrics:

| Metric | Meaning |
| --- | --- |
| **Connection borrow/hold time** | Span from `DataSource.getConnection()` to `close()`; distinguish wait-to-borrow time from active hold time. |
| **Transaction duration** | How long the DBMS sees the transaction open; watch for "idle in transaction" states if applicable. |
| **Active/idle/pending connections** | Shows whether the pool is saturated and how many requests are queued. |
| **Query duration, lock waits, and deadlocks** | Separates SQL/lock slowness from Java per-row processing slowness. |
| **Rows/sec and bytes/sec** | Measures end-to-end throughput, not just `executeBatch()` time. |
| **Committed chunks, failures, retries, and checkpoints** | Tracks job progress and whether data is being reprocessed repeatedly. |
| **Heap/GC and buffer sizes** | Spots accidental retention of full `List`s or huge `byte[]`s. |

`Statement.setQueryTimeout(seconds)` can ask the DB to bound statement execution time, yet is not a strict deadline for the **entire job** or I/O waits on all drivers. Many pools also provide a **connection acquisition timeout** (wait time to borrow a connection), separate from query timeout and transaction timeout. Driver/network/DBMS timeouts must be treated as distinct layers; never assume a single setting protects the whole system.

Duration measurements should use a monotonic clock such as `System.nanoTime()` in application instrumentation rather than wall-clock timestamps for elapsed timing. Avoid logging full SQL parameters or sensitive LOB content. When a connection is broken or commit status is uncertain, follow your connection pool's eviction/reset protocol.

### How should chunk size be chosen?

There is no "500 is optimal" formula across all DBMSs. Start with a moderate size, such as 100–500 rows for small records, and measure:

- p95/p99 connection hold time and commit latency;
- transactions/sec, row throughput/sec, CPU, heap, network, and I/O;
- lock wait times, transaction log/WAL growth, and pool contention;
- batch failure rate, rollback cost, and checkpoint recovery behavior.

A 100-row chunk where each row contains a 20 MB `BLOB` is no longer "small." When record sizes vary widely, bound **both row count and estimated byte count**. If business logic requires whole-batch atomicity, do not split commits arbitrarily; consider staging plus a final apply step per DBMS rules.

## 10. Implementation Checklist and Common Pitfalls

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Borrowing `Connection` before reading/decompressing a large file. | Ties up pool during non-DB processing. | Prepare/validate data before acquiring connection. |
| Calling HTTP inside a `rs.next()` loop. | Prolongs cursor, connection, and sometimes transaction lifetime. | Read a page, close JDBC, then call external services. |
| Believing `setFetchSize(200)` means only 200 rows are read. | Easy to overlook memory and connection hold bounds. | Remember fetch size is a hint; use keyset + page limits where appropriate. |
| Holding a transaction for hours despite splitting `executeBatch`. | Transaction stays long until `commit`. | Distinguish batch size from transaction boundaries. |
| Committing per chunk when business requires all-or-nothing. | May persist invalid half-done states. | Design transactions around business invariants; consider staging. |
| Saving checkpoints before corresponding data commits. | May skip rows after crashes. | Persist data and checkpoint in the same transaction when feasible. |
| Retrying `INSERT` unconditionally after commit failure. | May insert duplicates because commit outcome is unknown. | Use unique source keys, idempotency, and state checks. |
| Using huge `OFFSET` on an actively mutating table. | Expensive row skipping, risk of duplicate/missed rows. | Keyset pagination with a stable key or appropriate snapshot. |
| Using `getBytes()` for very large BLOBs. | Large array allocations, OOM risk. | Stream or store large payloads outside the DB by design. |
| Mutating `autoCommit`/isolation arbitrarily on framework connections. | Conflicts with transaction manager, hard to restore pool state. | Let the transaction-owning component control the connection. |

### Short decision diagram

```mermaid
flowchart TD
    A[Need to process large data via JDBC] --> B{Need one transaction for everything?}
    B -->|Yes| C[Keep atomicity boundary; consider staging/set-based SQL]
    B -->|No| D{Need slow non-DB processing per item?}
    D -->|Yes| E[Read page/chunk, close Connection, then process]
    D -->|No| F[Cursor/fetchSize if supported by driver]
    E --> G[Checkpoints and idempotency]
    F --> H[Bound Connection hold time]
    C --> I[Measure locks, logs, pool, rollback]
    G --> I
    H --> I
```

## 11. Practice Exercise

**Scenario:** A JDBC application reads 2 million order records, calls a shipping service for each order, and records processing status. The pool has a bounded connection count, and shipping API latency is unstable. After partial execution, the job may stop and restart.

Answer:

1. Should you open one `ResultSet` across all 2 million rows and call the shipping API inside every `rs.next()` iteration? Why or why not?
2. Does `setFetchSize(500)` guarantee the connection is returned to the pool after every 500 rows?
3. When using keyset pagination on `id`, which value should be saved as a checkpoint, and what caveats apply if rows are updated/deleted?
4. When updating 200 orders in one transaction, if statement 150 fails while the first 149 reported positive counts, should you `commit` if business logic requires all 200 orders to succeed together?
5. If the first transaction committed successfully yet the job crashes before writing an external checkpoint, how do you avoid sending the same shipping request twice on restart?
6. When saving large attachments from the network into a `BLOB`, besides Java heap memory, what other resource hold durations must be measured?

**Guided answers:** (1) No: slow API calls while holding a cursor/connection starve the pool; prefer short page reads followed by external processing. (2) No, fetch size only hints row fetching; the connection stays held until the application closes resources. (3) Save `lastId` of the **successfully processed** page, possibly with `upperId` or a snapshot; keyset pagination does not guarantee immutable data across transactions. (4) If all-or-nothing within the chunk is required, roll back; batch counts do not equal commit. (5) Store checkpoints alongside DB updates in the same transaction plus idempotency/outbox mechanisms on the shipping call; a DB checkpoint alone cannot make an external API atomic. (6) Measure `Connection` hold time, transaction duration, network source speed, and whether the driver buffers data.

**Remember:** With large data, **streaming capability does not mean short connection holds**, and **small batches do not mean small transactions**. Use `DataSource` to borrow and return connections cleanly, choose pagination or cursors intentionally, align `commit`/`rollback` with business invariants, manage checkpoints and idempotency when chunking, and measure connection hold time, transaction duration, and pool utilization on the real DBMS/driver.
