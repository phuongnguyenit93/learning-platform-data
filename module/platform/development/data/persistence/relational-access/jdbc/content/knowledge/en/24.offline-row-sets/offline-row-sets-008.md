# Evaluating Memory Overhead and Limits of Disconnected Data in JDBC

In the **Offline Row Sets** chapter, a key benefit of JDBC is being able to **decouple query results from the connection lifecycle**: read rows from the database, store them in a `CachedRowSet`, close `ResultSet`/`PreparedStatement`/`Connection`, and continue processing the data in Java.

However, that convenience comes with a trade-off: **once disconnected, the application must store the data somewhere**. With `CachedRowSet`, most content is materialized in the Java process's memory; data can become stale, row counts and column sizes can exceed expectations, and offline edits do not automatically become committed DBMS transactions.

In the **JDBC** module, beyond CRUD via `PreparedStatement`, reading via `ResultSet`, and managing transactions, you need to understand when offline RowSets fit, how to bound resources, when to switch to streaming/pagination, and how to detect conflicts during synchronization.

After this lesson, you will be able to:

- Distinguish `CachedRowSet` from a directly connected `ResultSet` and `JdbcRowSet`.
- Explain memory overhead sources: column values, metadata, row state, original/modified values, Java objects, and transformation copies.
- Write code using `RowSetProvider` to load a **bounded** dataset, then close the connection before traversing.
- Estimate and measure memory with JVM tools rather than relying solely on raw payload size.
- Distinguish offline storage, pagination, data consistency, and conflicts during `acceptChanges()`.
- Choose appropriate alternatives for large exports, multi-user applications, and `BLOB`/`CLOB` workloads.

## 1. What Is Disconnected Data?

A standard JDBC `ResultSet` is tied to the `Statement` and `Connection` that created it. When the program calls `rs.next()`, the driver may retrieve data from buffers or the DBMS in batches. A `ResultSet`'s lifecycle is tightly coupled to JDBC resources and can be affected when the statement/connection closes, a transaction ends, or the driver closes a server cursor.

`CachedRowSet` is a **disconnected** RowSet implementation that keeps the result set on the Java side and allows using it after the source connection closes. For example:

~~~mermaid
flowchart LR
    A["DBMS"] --> B["Connection + PreparedStatement"]
    B --> C["Connected ResultSet"]
    C --> D["CachedRowSet: populate row copy"]
    D --> E["Close ResultSet and Connection"]
    E --> F["Traverse, filter, or edit data in Java"]
    F --> G["Controlled sync or discard data"]
~~~

**"Disconnected" does not mean "persisted permanently to disk."** Data in `CachedRowSet` lives in Java objects; once unreferenced, those objects are eligible for garbage collection. Persisting across application restarts requires an explicit storage mechanism with security and versioning.

### Easily Confused RowSet Types

| Type | Nature | When to Use |
| --- | --- | --- |
| `java.sql.ResultSet` | JDBC query result; lifecycle bound to statement/connection | Single-pass reading, especially when handling many rows |
| `javax.sql.rowset.JdbcRowSet` | **Connected** RowSet using a JDBC connection to operate | Need RowSet API and navigation while staying connected |
| `javax.sql.rowset.CachedRowSet` | **Disconnected** RowSet holding loaded data for offline use | Moderate dataset needing traversal/editing after closing connection |
| `WebRowSet` | Extends `CachedRowSet`, adds XML representation/exchange | Controlled RowSet XML export/import requirements |
| `FilteredRowSet` | Extends RowSet with predicate-based filtering | Filtering an existing dataset; does not replace DB `WHERE` |
| `JoinRowSet` | Combines RowSet data per API rules | Certain Java-side joins; does not replace DB `JOIN` for large data |

Do not assume every RowSet works offline or has identical RAM characteristics. In this lesson, **`CachedRowSet` is the central example**.

## 2. Why Does `CachedRowSet` Consume Memory?

When calling `CachedRowSet.populate(ResultSet)`, the application loads rows from the source result into a Java data structure managed by the RowSet provider. Data no longer resides solely in the DBMS or on the wire.

Memory usage is not simply equal to total transmitted SQL bytes:

| Overhead Source | Contents |
| --- | --- |
| **Column values** | `String`, numbers, dates/times, byte arrays, driver-converted objects |
| **Row and column structures** | Row holder objects, references, provider-internal structures |
| **Metadata** | Column names, SQL types, nullability, precision/scale, and other attributes |
| **Modification state** | Insert/update/delete flags, original values, or conflict-sync metadata |
| **Unintended copies** | Strings/byte arrays copied during load, manipulation, serialization, or export |
| **JDBC buffers** | Driver may buffer the source `ResultSet` or full query before `populate()` |
| **Objects outside RowSet** | Application DTOs, lists, maps, JSON, export files, or caches holding references |

Initial estimation model:

\[
M_{\text{heap}} \approx M_{\text{loaded data}} + M_{\text{objects/rows}} + M_{\text{metadata}} + M_{\text{copies and state}}
\]

This is only a **mental model**, not a formula giving an exact byte count. The JVM may use compact strings, object alignment, compressed oops, and varying internal structures; providers also store data differently.

### Scale Example

Suppose you read **100,000 rows**, each carrying a text payload averaging 1 KiB as measured at some step:

- The payload alone is around **100 MiB** (100,000 × 1,024 bytes ≈ 97.7 MiB).
- Add `id`, other columns, `String` objects, row structures, metadata, and RowSet state.
- If the application simultaneously builds a `List<DTO>` or a JSON string containing all rows, **two or more representations** may coexist on the heap.
- If the driver also buffers the raw result set in memory, peak RAM usage can far exceed the estimated payload size.

**Do not assign a fixed multiplier such as "CachedRowSet always uses 2× memory" across all drivers.** Measure your actual workload, provider, JDK version, and DBMS.

### Memory Complexity

If you load \(R\) rows where each row holds an average of \(S\) bytes of Java-represented values, data storage memory tends to scale at least as \(O(R \times S)\), plus overhead. This differs from streaming, where the application can keep only a tiny fraction of the result set in memory at once.

**Heap limits are shared across the entire application**, not a private budget for RowSet. Loading a massive `CachedRowSet` can increase GC pressure, trigger long pauses, or throw `OutOfMemoryError`, impacting unrelated concurrent requests.

## 3. Comparing Memory and Resource Lifecycle

| Criterion | Streamed `ResultSet` | Offline `CachedRowSet` |
| --- | --- | --- |
| Connection needed while traversing? | Usually yes | No, once populated |
| Memory for entire result set | Can stay low if driver fetches in batches, though **not guaranteed automatically** | Usually proportional to loaded data volume |
| Re-reading earlier rows | Depends on cursor type/driver; may be unsupported | Can move cursor freely over stored data |
| Easy to pass across layers after closing DB connection | No | Yes |
| Automatically updated from DB? | Depends on ResultSet type, isolation, and driver | **No**; loaded data does not auto-refresh |
| Edit and write back to DB | Via SQL/transaction or updatable ResultSet when supported | Has `acceptChanges()`, but must handle conflicts |
| Suitable for millions of records | Streaming/chunking is usually more appropriate | Usually unsuitable if loading everything |
| Risk of holding DB resources long | Yes if reading slowly / holding cursor open | Lower after `populate`, trading for RAM usage |
| Risk of stale data | Must understand snapshot/isolation | Very clear: data does not sync automatically |

**No tool is free:** streaming avoids loading everything into the heap but can hold a connection/server cursor longer; cached data releases the connection early but holds contents in RAM and can go stale.

## 4. Java Example: Populate `CachedRowSet` and Close Connection

Standard API `javax.sql.rowset.RowSetProvider` creates `CachedRowSet` without depending directly on a JDK-internal implementation class.

Assume a table:

~~~sql
CREATE TABLE tasks (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    status VARCHAR(30) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
~~~

Example loading a bounded result set, selecting only required columns:

~~~java
import javax.sql.DataSource;
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.RowSetProvider;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;

public final class TaskSnapshotRepository {
    private static final int MAX_PAGE_SIZE = 500;
    private final DataSource dataSource;

    public TaskSnapshotRepository(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    /**
     * Caller owns the returned CachedRowSet and must close().
     * Returns only rows with id > afterId, up to pageSize.
     */
    public CachedRowSet loadAfter(long afterId, int pageSize)
            throws SQLException {
        if (pageSize < 1 || pageSize > MAX_PAGE_SIZE) {
            throw new IllegalArgumentException(
                "pageSize must be between 1 and 500"
            );
        }

        String sql = """
            SELECT id, title, status, version
            FROM tasks
            WHERE id > ?
            ORDER BY id
            """;

        CachedRowSet cached =
            RowSetProvider.newFactory().createCachedRowSet();

        try (Connection conn = dataSource.getConnection();
             PreparedStatement ps = conn.prepareStatement(sql)) {

            ps.setLong(1, afterId);

            // Cap ResultSet rows: reduces amount loaded into RowSet.
            ps.setMaxRows(pageSize);

            // Fetch size hint; not a DBMS streaming guarantee.
            ps.setFetchSize(pageSize);

            try (ResultSet source = ps.executeQuery()) {
                cached.populate(source);
            }

            // Source Connection and ResultSet are closed before returning.
            return cached;

        } catch (SQLException | RuntimeException failure) {
            try {
                cached.close();
            } catch (SQLException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }
}
~~~

Usage example:

~~~java
import javax.sql.rowset.CachedRowSet;

TaskSnapshotRepository repository =
    new TaskSnapshotRepository(dataSource);

try (CachedRowSet page = repository.loadAfter(0L, 200)) {
    while (page.next()) {
        System.out.printf(
            "id=%d, title=%s, status=%s%n",
            page.getLong("id"),
            page.getString("title"),
            page.getString("status")
        );
    }

    // Can return to first row without a DB connection.
    if (page.first()) {
        System.out.println("First task: " + page.getLong("id"));
    }
}
~~~

### Why Does the Example Limit Both SQL and RowSet?

- `WHERE id > ? ORDER BY id` creates a boundary over a **stable key**, convenient for pagination.
- `setMaxRows(pageSize)` asks the statement to cap **rows returned to the application**, preventing unbounded loading into `CachedRowSet`.
- `setFetchSize(pageSize)` is a **driver hint**, not a guarantee that the DBMS scans only `pageSize` rows or transmits only that much over the network.
- A `SELECT *` could accidentally pull in `BLOB`/`CLOB` and unused columns; explicit column selection cuts payload size substantially.
- `CachedRowSet` is closed by the caller; even though it is detached from the connection, resources and data references should still be released promptly.

**Technical limitation:** `setMaxRows()` is not optimal server-side pagination syntax for every DBMS. The driver may still process or buffer many rows before exposing only `pageSize` rows to the application. For heavy workloads, use `FETCH FIRST`, `LIMIT`, or equivalent **native DBMS syntax**, paired with suitable indexes and execution-plan inspection.

### Optimizing Pagination Stability

Querying with `id > ?` is **keyset pagination**. That is better than relying on undefined row order, yet it **does not automatically create a consistent snapshot across multiple queries**.

If rows are inserted, deleted, or updated between pages:

- New rows with `id` greater than the cursor may appear on a later page.
- A newly inserted row with `id` smaller than the cursor may be missed.
- Values of `title` or `status` for a row may change between page fetches.

If business logic requires exporting a fixed point-in-time dataset, design transaction isolation/snapshots, versioned data, or an appropriate DBMS export strategy. Never fetch `CachedRowSet` page by page and assume every page belongs to an immutable snapshot.

## 5. Processing Multiple Pages Without Holding Everything in RAM

Example of a job reading the entire `tasks` table and processing page by page:

~~~java
import javax.sql.rowset.CachedRowSet;

static void processAllTasks(TaskSnapshotRepository repository)
        throws java.sql.SQLException {

    final int pageSize = 200;
    long afterId = 0L;

    while (true) {
        int rowsInPage = 0;
        long lastId = afterId;

        try (CachedRowSet page = repository.loadAfter(
                afterId, pageSize)) {

            while (page.next()) {
                long id = page.getLong("id");
                String title = page.getString("title");

                // Process each row without accumulating everything in a List.
                consumeTask(id, title);

                lastId = id;
                rowsInPage++;
            }
        }

        if (rowsInPage < pageSize) {
            break;
        }
        afterId = lastId;
    }
}
~~~

`consumeTask` represents a business handler processing one row at a time without retaining all rows in memory. Each iteration holds at most **one `CachedRowSet` of 200 rows**, then closes it before fetching the next page.

**Additions needed for production:**

- Ensure `consumeTask` does not retain references to column values across iterations. If it appends them to an unbounded `List` or queue, memory reduction fails.
- Store a **`lastId` checkpoint** to resume after failures. If processing triggers side effects, enforce idempotency to avoid duplicates on retry.
- Bound concurrent jobs. For example, 100 concurrent requests each holding 500 large-payload rows can still overload the heap.
- If a row holds huge LOBs, limiting row count alone **is not enough**. Bound total bytes or stream LOBs individually.
- On mutable tables, define a data-consistency policy; keyset pagination does not replace snapshot isolation.

## 6. Do `CachedRowSet.setPageSize()` and `nextPage()` Save RAM?

JDBC `CachedRowSet` provides a paging mechanism:

~~~java
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.RowSetProvider;

CachedRowSet cached =
    RowSetProvider.newFactory().createCachedRowSet();

cached.setPageSize(200);
// Load data as supported by the provider API, then optionally use
// cached.nextPage() or previousPage() to navigate pages.
~~~

Related methods include `setPageSize(int)`, `getPageSize()`, `nextPage()`, and `previousPage()`.

However, **`CachedRowSet` paging is not identical to server-side SQL pagination**:

1. How providers load data during `execute()`/`populate(...)` and switch pages can vary.
2. The driver may still hold the entire original `ResultSet` in memory or materialize many rows client-side.
3. Moving between pages may require a connection to the DBMS or configured data source depending on setup.
4. Paging capabilities and performance must be verified on the specific RowSet provider and driver.
5. Without stable ordering, pages may overlap or skip rows when underlying data changes.

Therefore, **setting `pageSize = 200` does not guarantee the entire pipeline uses memory equivalent to only 200 rows**. For very large datasets, SQL-level pagination selecting only needed columns and closing each page after processing is usually easier to control and measure.

## 7. Large Data in a Single Row: BLOB, CLOB, JSON, and Long Text

A single row can carry a larger payload than thousands of small rows. For example:

~~~sql
SELECT id, title, attachment_blob
FROM documents
WHERE id = ?;
~~~

If `attachment_blob` holds a 200 MiB file, loading it into `CachedRowSet` can force the provider/driver to hold huge byte arrays or LOB objects in memory. Copying, serializing, or editing may allocate even more copies.

**Do not assume all RowSet providers lazy-load LOBs identically.** Some LOB types or locators depend on an active connection/transaction; test readability after disconnecting and check what happens when the source closes.

### For Very Large Binary or Text Files

Prefer reading from a connected `ResultSet` as a stream:

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

static void exportAttachment(
        Connection conn, long id, Path output
) throws Exception {
    String sql = """
        SELECT attachment_blob
        FROM documents
        WHERE id = ?
        """;

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setLong(1, id);

        try (ResultSet rs = ps.executeQuery()) {
            if (!rs.next()) {
                throw new IllegalArgumentException(
                    "Document not found"
                );
            }

            try (InputStream in =
                     rs.getBinaryStream("attachment_blob")) {
                if (in == null) {
                    throw new IllegalStateException(
                        "attachment_blob is SQL NULL"
                    );
                }
                Files.copy(in, output);
            }
        }
    }
}
~~~

This snippet does not open a `CachedRowSet`; it streams data while `ResultSet` and the connection remain open. If the destination file may already exist or **atomic** output is required, write to a temp file and move/rename on completion, handling mid-stream errors and size limits.

**Streaming through JDBC APIs does not guarantee the driver skips buffering.** Verify driver fetch/stream support, transaction rules, and server cursor behavior. Never assume `setFetchSize()` alone keeps RAM low for huge BLOB rows.

### Which Columns Should Be Excluded from RowSets?

For a document list UI, query only:

~~~sql
SELECT id, title, size_bytes, status
FROM documents
WHERE id > ?
ORDER BY id;
~~~

Fetch `attachment_blob` via streaming only when the user opens a specific item's details. This is the **projection** principle: avoid transferring large columns unless the feature actually needs them.

## 8. Offline Edits: `updateRow()` Is Not a DB Commit

`CachedRowSet` allows local value edits:

~~~java
if (cached.next()) {
    cached.updateString("status", "REVIEWED");
    cached.updateRow();
}
~~~

Here the data lives in **the in-memory RowSet copy**. Calling `updateRow()` marks the update inside the RowSet; it **does not execute a committed `UPDATE` on the DBMS**.

To attempt syncing edits back to the database, `CachedRowSet` provides `acceptChanges()` and `acceptChanges(Connection)`. Several critical issues arise here:

- After loading the RowSet, other transactions may have updated or deleted the original rows.
- The RowSet's synchronizer must identify the target table, key, and original values. With joins, expressions, missing primary keys, or incomplete metadata, syncing may fail.
- `acceptChanges()` can open a connection if configured; `acceptChanges(conn)` uses the provided connection. Exact transaction, commit, and rollback behavior of the provider must be verified.
- On conflict, the JDBC RowSet API may throw `SyncProviderException` and supply a `SyncResolver` for resolution.
- Not every provider guarantees identical locking, conflict detection, or SQL support.

### Example: Syncing with Conflict Checking

~~~java
import javax.sql.DataSource;
import javax.sql.rowset.CachedRowSet;
import javax.sql.rowset.spi.SyncProviderException;
import java.sql.Connection;
import java.sql.SQLException;

static void markFirstTaskReviewed(
        TaskSnapshotRepository repository,
        DataSource dataSource
) throws SQLException {

    try (CachedRowSet cached = repository.loadAfter(0L, 50)) {
        // Tell provider the table and key when updates are supported.
        cached.setTableName("tasks");
        cached.setKeyColumns(new int[] {1});

        if (!cached.next()) {
            return;
        }

        cached.updateString("status", "REVIEWED");
        cached.updateRow(); // Offline edit only.

        try (Connection conn = dataSource.getConnection()) {
            try {
                cached.acceptChanges(conn);
            } catch (SyncProviderException conflict) {
                // Do not overwrite someone else's changes.
                // conflict.getSyncResolver() can inspect conflicts
                // before deciding whether to reload or reconcile.
                throw conflict;
            }
        }
    }
}
~~~

**Important:** This snippet illustrates the sync API and does not guarantee every DBMS/driver/RowSet provider can update successfully. Test with your provider, ensuring key metadata, write permissions, and isolation are adequate. If business logic manages an outer transaction, do not pass that connection into `acceptChanges(conn)` without verifying **who owns commit/rollback** in the provider implementation; unexpected side effects can happen.

`SyncProviderException` **does not mean automatic conflict resolution matches business semantics**. The application must decide whether to take the DBMS's latest version, ask the user to review, or merge specific fields.

### Often Easier to Control: Version-Conditional Updates

Another approach is reading offline data purely for display, then sending explicit SQL on save:

~~~sql
UPDATE tasks
SET status = ?, version = version + 1
WHERE id = ? AND version = ?;
~~~

Java example:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

static boolean updateStatusIfUnchanged(
        Connection conn, long id,
        long expectedVersion, String newStatus
) throws SQLException {

    String sql = """
        UPDATE tasks
        SET status = ?, version = version + 1
        WHERE id = ? AND version = ?
        """;

    try (PreparedStatement ps = conn.prepareStatement(sql)) {
        ps.setString(1, newStatus);
        ps.setLong(2, id);
        ps.setLong(3, expectedVersion);

        return ps.executeUpdate() == 1;
    }
}
~~~

If it returns `false`, the row may have been deleted or `version` changed. This is business-level **optimistic locking**: the application refuses to overwrite newer data silently. The connection owner still manages commit/rollback for the enclosing transaction.

When using `CachedRowSet` for display, preserve the read `version` to send back on save. Avoid "update entire row" operations from a stale snapshot because they can accidentally overwrite columns modified by someone else.

## 9. Offline Data Is Not the Latest Snapshot

Suppose at 09:00 Application A populates a `CachedRowSet`:

~~~text
task id=10, status=OPEN, version=3
~~~

At 09:05 Application B updates it to:

~~~text
task id=10, status=DONE, version=4
~~~

At 09:10 User A still sees `OPEN` in the stale RowSet. The copy has no live connection monitoring DBMS state, so **it does not change automatically**.

~~~mermaid
sequenceDiagram
    participant A as App A - CachedRowSet
    participant DB as Database
    participant B as App B
    A->>DB: SELECT task id=10
    DB-->>A: OPEN, version=3
    Note over A: Disconnects, keeps copy
    B->>DB: UPDATE status=DONE, version=4
    B->>DB: COMMIT
    A->>A: Still sees OPEN, version=3
    A->>DB: UPDATE WHERE id=10 AND version=3
    DB-->>A: 0 rows affected
    Note over A: Report conflict, reload/reconcile
~~~

Points to distinguish:

- **Stale data** is an inherent property of offline copies, regardless of whether the load-time transaction used `READ_COMMITTED` or `REPEATABLE_READ`.
- **Transaction isolation** governs consistency during the read transaction; it does not turn a disconnected RowSet into an always-fresh view.
- **Loaded data is not necessarily a system-wide snapshot.** Multi-table queries depend on read timing and specific isolation behavior.
- **Sync conflicts** are separate from memory concerns. Even a tiny dataset can suffer lost updates if business logic overwrites blindly.

For UIs requiring freshness, use TTLs, refresh buttons, invalidation, key-based re-queries, or dedicated subscription mechanisms. Never treat `CachedRowSet` as the authoritative source of current DBMS state.

## 10. Measuring Actual Memory Overhead

Never rely on gut feelings like "10,000 rows should be fine." Identify **the largest row, column count, concurrent request count, and data copies**.

### Metrics to Measure

| Metric | Meaning |
| --- | --- |
| Heap used before/after load | Observed process growth; does not automatically equal RowSet retained size |
| Peak heap used during `populate()` | Reveals moments when both driver and RowSet hold the data |
| Allocated bytes and GC activity | Exposes extra copies / temporary object churn |
| `CachedRowSet` retained heap | Which objects retain memory post-load; inspect via heap dump/profiler |
| Row count × average and p95/p99 size | Prevents a few huge LOB rows from blowing the budget |
| Concurrent requests/jobs | One 20 MiB RowSet × 100 requests can cause severe pressure |
| Query, populate, traverse, and close times | Separates DB/network time from materialization cost |

### Repeatable Benchmarking Process

1. Prepare test data across scales: 100, 1,000, 10,000, and 100,000 rows, including long text and nullable columns.
2. Run a baseline reading sequentially via `ResultSet` row by row without keeping a `List`.
3. Run the same query through `CachedRowSet.populate(...)`, close the source, and traverse the RowSet.
4. Repeat with narrower projections, with/without LOBs, and across page sizes.
5. Use Java Flight Recorder (JFR), Java Mission Control, or a profiler/heap dump to inspect allocations and retained heap; pair with JMX `MemoryMXBean` if tracking overall heap.
6. Measure under realistic concurrency and steady-state duration to observe GC and heap peaks, not just a single load.
7. Set row/byte caps and monitor in production; alert when heap or GC latency exceeds budgets.

**Do not treat a single `Runtime.totalMemory() - Runtime.freeMemory()` subtraction as an exact "each RowSet costs X bytes" metric.** It includes unrelated objects and varies with GC and timing. Also avoid calling `System.gc()` repeatedly in request paths to "measure accurately"; it distorts latency and does not guarantee immediate reclamation.

### Illustrative Memory Budget

Suppose an application allocates a **300 MiB heap budget** for all active offline data. Benchmarking shows one 500-row page takes 3 MiB retained heap on average (hypothetical figure, not a JDBC constant):

- 20 concurrent pages: ~60 MiB retained heap.
- 80 concurrent pages: ~240 MiB; the remainder must cover the driver, other metadata, copies, requests, GC, and the rest of the application.
- If some pages have 10× larger payloads, averages alone are insufficient for setting limits.

Therefore, safe policies require **worst-case/percentile-based bounds**, not just page or row counts.

## 11. Are Serializing and Sending RowSets Out of Process Free?

`WebRowSet` can write data as XML; some RowSets can be Java-serialized per API traits. Persisting or transferring offline data carries costs:

- XML/JSON can be larger than raw data due to field names, escaping, and repeated structure.
- Building a single XML/JSON string can spike peak heap; when possible, stream to an `OutputStream`/`Writer` instead of buffering into a `String`.
- RowSet data may contain sensitive information. **Disconnecting does not encrypt or anonymize data.**
- When serializing for caching or inter-process transfer, enforce access controls, encryption in transit/at rest as needed, TTLs, and deletion policies.
- External XML or serialized objects must be treated as untrusted; use safe parsing and size limits, and avoid unrestricted Java deserialization.
- A RowSet copy sent over the network still reflects data **at load time**, not automatically synced with the source DBMS.

In systems exchanging large volumes, prefer **DTOs/pagination or streaming transfer formats** instead of sending whole `CachedRowSet` instances with internal state.

## 12. Alternatives Based on Requirements

| Requirement | Usually Suitable Solution | Trade-Offs to Accept |
| --- | --- | --- |
| Fetch 20–500 rows for a UI screen with back-navigation | Bounded `CachedRowSet` or DTO page | RAM per page; data may grow stale |
| Export millions of rows to CSV | Forward-only `ResultSet` with batched fetch/streaming | Connection may stay open longer; driver may buffer |
| Paginated user API | Query pagination with `LIMIT`/`FETCH FIRST` or keyset per DBMS | Data can shift between pages without a snapshot |
| Look up a record and edit minutes later | Small DTO + `version` + SQL optimistic locking | Must handle conflicts |
| Data larger than RAM | Chunking, streaming, temp files / suitable storage format | Requires I/O and checkpoint management |
| Aggregations over large datasets | `GROUP BY`/`SUM`/`COUNT` in DBMS, returning small results | SQL and indexes must be tuned |
| Filter a small loaded set | `FilteredRowSet` or Java-side filtering | Filtering does not reduce initial load cost |
| Combine multi-table data | SQL `JOIN`, selecting needed projection | Evaluate execution plans |
| Work offline then sync | `CachedRowSet` + conflict handling or DTO/version | No immediate consistency |

"Offline" does not automatically mean "must use `CachedRowSet`." A size-bounded `List<TaskDto>` is also disconnected data. DTOs often give clearer control over types, retained fields, and serialization policies; `CachedRowSet` is handy when a JDBC cursor/metadata interface is specifically needed.

## 13. Common Misconceptions and Mistakes

| Misconception | Risk | Correct Approach |
| --- | --- | --- |
| `CachedRowSet` uses no RAM after closing connection | Data stays in Java heap | Set limits, measure retained heap |
| A 100-row page is always small | One row could hold a multi-hundred-MB BLOB | Cap bytes/LOBs too; select only needed columns |
| `setPageSize(100)` guarantees DB processes only 100 rows | Provider/driver may buffer more | Use SQL pagination and measure empirically |
| `setFetchSize(100)` stops driver buffering | Fetch size is only a hint | Verify driver settings and profile |
| Calling `populate()` and closing connection keeps data fresh | Copy does not auto-refresh | TTL, re-querying, or refresh mechanisms |
| `updateRow()` on CachedRowSet writes to DB | Edits only the offline copy | Sync with `acceptChanges()` or explicit SQL |
| `acceptChanges()` always succeeds without conflicts | Concurrent transactions may have changed rows | Handle `SyncProviderException` and reconcile |
| `CachedRowSet` ensures multi-service transactions | Only syncs RowSet-managed data per provider | Design explicit business transactions |
| RowSet has metadata so no primary key is needed | Sync struggles to identify exact rows | Load primary keys, verify provider config |
| Closing connections early always boosts throughput | May shift cost to heap/GC and copying time | Compare latency, heap, and peak concurrency |
| Creating small RowSets per page but keeping all in a `List` | Total memory still grows with full dataset | Process and release each page |
| Serialized RowSet is safe to share broadly | Can leak info and waste resources | Authorize, minimize data, encrypt if needed |
| Using RowSet for every export | Does not scale to millions of rows | Streaming and checkpoints |
| Overwriting DB blindly from offline data | Lost updates | Use versions or RowSet provider conflict detection |

## 14. Practice Scenarios

**Scenario A.** A service loads 500,000 rows, each with 2 KiB of content, into a `CachedRowSet`, then closes the connection. Is memory freed immediately?

**Answer:** No. Closing the connection only releases JDBC resources; `CachedRowSet` still holds the copied rows. Payload alone is nearly 1 GiB before overhead, copies, and metadata. Paginate or stream instead.

**Scenario B.** An application fetches only 50 rows, each containing a 30 MiB BLOB. Is `setMaxRows(50)` enough to protect the heap?

**Answer:** No. Few rows does not mean a small payload; BLOBs alone total ~1,500 MiB before copies. Omit the BLOB column from the list query and stream its contents on demand.

**Scenario C.** `setPageSize(200)` is set, yet the profiler still records sharp heap growth. Is the driver definitely buggy?

**Answer:** Not necessarily. Provider paging and the driver may still materialize/buffer rows, or the application might retain visited pages. Inspect the SQL, fetch strategy, reference holders, and actual workload.

**Scenario D.** Record `status=OPEN, version=3` is loaded offline. Another user updates it to `DONE, version=4`. If the first user saves via `UPDATE ... WHERE id=? AND version=3`, what happens?

**Answer:** Normally `0` rows are updated because the version no longer matches. The application must report a conflict, reload fresh data, or apply reconciliation rules.

**Scenario E.** After calling `cached.updateString("status", "REVIEWED"); cached.updateRow();`, a `SELECT` on another connection still sees the old status. Is this a bug?

**Answer:** No. Both calls only modify the offline copy. Writing to the DB requires `acceptChanges()` with a suitable provider or explicit SQL inside a transaction.

**Scenario F.** A program creates a `CachedRowSet` per page but appends all of them into a `List<CachedRowSet>` until export finishes. Does this save RAM over one large RowSet?

**Answer:** Not necessarily. All rows remain in memory, plus extra overhead per RowSet. Process and close/release each page before fetching the next.

**Scenario G.** A service needs a 5-million-row CSV. Should it use `CachedRowSet` so it can close the connection before writing the file?

**Answer:** Usually no. Consider a forward-only `ResultSet` with controlled fetching and streaming CSV output, or a DBMS export tool. Evaluate connection duration, driver buffering, transactions, and checkpoints.

**Scenario H.** A `CachedRowSet` with 1,000 rows was populated at 10:00. By 10:30 another transaction modified several rows. Does `ResultSet.TYPE_SCROLL_SENSITIVE` make `CachedRowSet` automatically see those changes?

**Answer:** No. `CachedRowSet` is disconnected data; it does not track the DB live. Sensitivity on a connected `ResultSet` does not turn an offline copy into a live cursor.

**Scenario I.** `acceptChanges(conn)` throws `SyncProviderException`. Should you immediately retry in a loop until it succeeds?

**Answer:** No. Inspect conflicting rows/columns, apply reconciliation policy, reload fresh data if needed, and check provider transaction semantics; blind retries can overwrite valid edits.

**Scenario J.** Measuring heap before and after one `populate()` shows a 10 MiB increase. Can you conclude every load costs exactly 10 MiB?

**Answer:** No. Measurements depend on GC, unrelated allocations, payload sizes, JDK, driver, and provider. Measure across data scales, retained heap, peak heap, and realistic concurrency.

## Key Takeaways

- **`CachedRowSet` trades connection hold time for storing data on the Java heap.** Closing the connection does not free the copy held by the application.
- **Memory depends on row count, column sizes, objects, metadata, original/modified state, and temporary copies**; measure peak/retained heap rather than just counting rows.
- **SQL-level pagination, narrow projections, and releasing each page** are usually more effective than loading a huge result set into one RowSet.
- **Large LOBs need a dedicated strategy:** stream via JDBC or store/retrieve separately instead of relying on row limits.
- **Cached data can become stale.** `updateRow()` edits offline only; synchronization requires handling conflicts, transactions, and data versions.
- **`setPageSize()` and `setFetchSize()` are not hard RAM guarantees.** Test with your target driver/DBMS, JFR/profiler, and realistic load to establish safe limits.
