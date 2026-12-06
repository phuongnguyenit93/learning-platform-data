# Controlling Memory When Reading or Writing Large Datasets

A **`SELECT`** returning two million rows may finish fairly quickly on the database yet crash a Java application with out-of-memory errors because code calls **`getResultList()`**, loads every row into a **`List`**, and serializes the entire list to JSON. Conversely, an ingestion job reading a file line by line can still throw **`OutOfMemoryError`** if it accumulates hundreds of thousands of **`PreparedStatement.addBatch()`** items or JPA entities inside the persistence context without releasing them.

The answer is not simply raising **`-Xmx`**. You must design **memory-bounded data pipelines** spanning database, driver, ORM, application logic, and output sinks. This lesson belongs to the **Performance** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, covering Java persistence from data modeling, schemas, queries, indexes, transactions, and isolation to connection management, schema evolution, security, backups, and performance optimization. Examples use **PostgreSQL, JDBC, Spring, and JPA/Hibernate**, noting explicitly where behavior depends on database, driver, or ORM versions.

## 1. Learning Objectives

After this lesson, learners can:

- Explain why **returned row count**, **retained object count**, **row size**, and **concurrent requests** govern heap pressure.
- Distinguish **cursor/streaming**, **fetch size**, **keyset pagination**, **offset pagination**, and **batch processing**, and choose appropriately.
- Use PostgreSQL JDBC with **`autoCommit=false`**, **positive `fetchSize`**, **`ResultSet`** traversal, and explicit resource closing to avoid loading full result sets into Java.
- Structure writes in **bounded batches** using **`PreparedStatement.addBatch/executeBatch/clearBatch`**, short transactions, and idempotent retries.
- Control the JPA/Hibernate **persistence context** via **`flush/clear`**, projections, and bounded managed entities.
- Separate Java heap from memory used by **database, driver, connection pools, queues, export buffers, and caches**.
- Design **backpressure**, monitor heap/GC, WAL, I/O, and transaction duration, and test large volumes before finalizing parameters.

## 2. Why Do Large Datasets Cause Memory Failures?

Suppose a report contains two million rows. If each row—turned into Java objects, strings, collections, and metadata—averages **800 bytes**, objects alone approach **1.6 GB**. In reality there is also:

- Backing arrays or nodes inside **`ArrayList`/`HashMap`**.
- JDBC driver or ORM internal buffers.
- Temporary allocations when mapping entities to DTOs, serializing JSON/CSV, sorting, or grouping.
- Inter-worker queues, cached results, logs, and tracing buffers.
- Other concurrent requests sharing the same JVM.

A compact snippet:

~~~java
List<Order> all = repository.findAll();
return all.stream()
        .map(this::toDto)
        .toList();
~~~

can hold both **entities** and **DTOs** simultaneously, on top of the JPA persistence context tracking those entities. If the HTTP framework then buffers the full serialized JSON, memory pressure climbs even higher.

The core issue is **memory complexity with respect to record count**:

~~~text
Loading all N rows:          app memory can grow O(N)
Processing at most B/batch:  data memory stays near O(B), if unretained

N = total rows (potentially millions)
B = rows/buffers held simultaneously (e.g., a few hundred)
~~~

**`O(B)` does not mean the entire JVM holds strictly B rows of memory.** Drivers, libraries, network buffers, heap overhead, threads, caches, and application work still use RAM. It expresses the design goal: **never accumulate all N rows in memory**.

## 3. Identifying Which Layer Accumulates Memory

A typical read pipeline:

~~~text
PostgreSQL: query executor, sort/hash/temp files
                |
                v
Network / PostgreSQL JDBC driver: result buffers
                |
                v
JPA persistence context or JDBC RowMapper
                |
                v
Java application: List, Map, DTOs, queues, aggregations
                |
                v
Serialization / HTTP response / file writer / message broker
~~~

A write pipeline:

~~~text
File/API/message source
         |
         v
Parser and validation
         |
         v
Lists/buffers holding records awaiting write
         |
         v
JDBC batch or JPA persistence context
         |
         v
Database: indexes, locks, WAL, dirty pages, checkpoints
~~~

You cannot diagnose accurately from "the database processed two million rows." Pinpoint **where data accumulates**:

| Symptom | Likely source of pressure | First step |
| --- | --- | --- |
| Java heap grows with read row count | **`List`**, ORM managed entities, DTOs, or serializers | Cursor/streaming, projections, keyset, avoid collecting all |
| Heap grows with inserted row count | Unflushed/uncleared **`addBatch`**, JPA context never flushed/cleared | Bounded batches, `flush/clear`, chunked processing |
| Java heap flat yet process RSS high | Direct/native buffers, thread stacks, other JVM/OS allocations | Inspect native memory, threads, container limits |
| DB slow on huge `ORDER BY`/`GROUP BY` | Sorts/hash aggregates or DB temporary files | `EXPLAIN`, indexes, trim data, workload tuning |
| Pool exhausted during long streaming | Connections/transactions held too long | Split work, cap concurrency, keyset paging |
| HTTP gateway timeouts on exports | Huge payloads and slow-reading clients | Backpressured streaming or async export jobs |
| WAL and replica lag spike on imports | Heavy row/index/transaction write load | Controlled batches, staging/`COPY`, measure commit/replication |

## 4. Choosing the Right Strategy: Streaming, Pagination, or Batching

| Scenario | Typical fitting choice | What must be controlled |
| --- | --- | --- |
| Reading a huge set **once** to export CSV | JDBC cursor/streaming | Fetch size, open transaction, consumer speed |
| Job needing **checkpoints and crash resume** | Keyset pagination on stable keys | Cursor state, concurrent mutations during scan |
| Web UI showing screen by screen | `LIMIT` pagination | Avoid full scans; evaluate keyset |
| Transforming and writing many records to DB | Bounded batches + per-chunk transactions | Records/chunk, idempotency, retries |
| Ingesting millions of rows into PostgreSQL | JDBC batches or **`COPY`** | Input streaming, schema/constraints, WAL and recovery |
| Managing entities with JPA/Hibernate | Projections or batched persist + `flush/clear` | Persistence context, cascades, ID strategy |
| Summarizing small groups from huge datasets | SQL aggregation inside the DB | Indexes, group cardinality, query plans |
| Passing data across multiple workers | Bounded queues | Backpressure, per-item memory, concurrency |

Workflows often combine techniques: **keyset-read 500 rows → validate → batch-write 500 rows → commit → save checkpoint → repeat**. Avoid keeping one `SELECT` transaction open for hours when work can safely be chunked.

## 5. Does Default JDBC Automatically Stream Row by Row from the Server?

No. Even if code calls **`ResultSet.next()`** one row at a time, a JDBC driver can still **fetch and buffer most or all rows** on the client depending on driver, config, and statement type. Writing a `while (rs.next())` loop does not guarantee the server streams small batches.

~~~java
try (ResultSet rs = statement.executeQuery()) {
    while (rs.next()) {
        process(rs);
    }
}
~~~

That snippet describes **how the application consumes `ResultSet`**; it says nothing about how many rows the driver buffered in memory. To bound memory, configure **cursor/streaming delivery and `ResultSet` lifecycle** properly for your DBMS.

With **PostgreSQL JDBC (pgJDBC)**, cursor-based fetching normally requires:

- Using a **transactional connection**: **`autoCommit=false`**.
- Using a **forward-only `Statement`/`PreparedStatement`**.
- Setting a **positive `fetchSize`** (e.g., 500) rather than leaving the default `0` for cursor streaming.
- Ensuring the statement and connection satisfy driver/protocol requirements; certain options disable cursor use.
- Consuming the `ResultSet` and **closing it and ending the transaction promptly**.

**These conditions apply to pgJDBC, not universally across every JDBC driver.** Drivers for other databases interpret fetch sizes and streaming differently.

## 6. Example: Reading PostgreSQL via Cursor Row by Row

Assume an **`orders`** table keyed by **`(tenant_id, id)`** with needed columns. The service scans orders for one tenant sequentially, forwarding each row to a consumer that **does not accumulate results**.

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderScanner {
    private final DataSource dataSource;

    public OrderScanner(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @FunctionalInterface
    public interface RowSink {
        void accept(long orderId, long productId, long quantity)
                throws Exception;
    }

    public void scan(long tenantId, RowSink sink) throws Exception {
        String sql = """
            SELECT id, product_id, quantity
            FROM orders
            WHERE tenant_id = ?
            ORDER BY id
            """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setReadOnly(true);
            connection.setAutoCommit(false);

            try {
                try (PreparedStatement statement = connection.prepareStatement(
                        sql,
                        ResultSet.TYPE_FORWARD_ONLY,
                        ResultSet.CONCUR_READ_ONLY)) {
                    statement.setLong(1, tenantId);
                    statement.setFetchSize(500);
                    statement.setQueryTimeout(120);

                    try (ResultSet rows = statement.executeQuery()) {
                        while (rows.next()) {
                            sink.accept(
                                    rows.getLong("id"),
                                    rows.getLong("product_id"),
                                    rows.getLong("quantity"));
                        }
                    }
                }
                connection.commit();
            } catch (Exception failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

This illustrates **per-row consumption**. **`RowSink`** is a callback that might stream to disk or update bounded counters; implementing the sink with **`list.add(...)`** still grows memory with full dataset size. **`readOnly`** is set before starting work. The snippet uses Java text blocks and assumes a properly configured PostgreSQL JDBC `DataSource`.

Key points:

1. **`setFetchSize(500)`** guides the driver to fetch in chunks, rather than capping total JVM memory to 500 objects.
2. **`setAutoCommit(false)`** is required for standard pgJDBC cursor fetching; under auto-commit, PostgreSQL closes cursors at statement end and the driver buffers differently.
3. **`TYPE_FORWARD_ONLY`** supports sequential forward scanning instead of random scrolling in `ResultSet`.
4. **`ORDER BY id`** gives deterministic ordering along the key; it does not guarantee speed without an index or if the server must sort millions of rows.
5. **`PreparedStatement`, `ResultSet`, and `Connection`** close cleanly even if the sink throws. Never retain `ResultSet` past transaction end.
6. **`setQueryTimeout(120)`** is a JDBC statement timeout, not a substitute for HTTP/job deadlines or connection hold caps; exact behavior across multi-fetch cursors depends on the driver.
7. Holding a read transaction open across a long scan affects VACUUM, snapshot retention, connection pools, and standby recovery conflicts. For long jobs, consider **keyset pagination**.

**Never let the sink issue writes or complex queries on the same Connection currently serving the cursor** without full understanding of cursor/transaction state and consistency. For read-transform-write jobs, chunk work across dedicated transactions/connections.

## 7. Streaming Still Carries Operational Cost: Long-Lived Transactions

Cursor streaming solves immediate heap pressure by **not loading the whole result into Java at once**. Yet if processing takes 20 ms per row across one million rows, the cursor keeps a connection and transaction open for hours.

Costs include:

- A pool connection stays borrowed throughout the entire scan.
- The transaction/snapshot pins MVCC row versions, delaying dead-tuple cleanup.
- The server holds cursor, query, and transaction state.
- Network drops mid-scan force starting over unless checkpoints exist.
- Slow downstream clients stall the export stream and lengthen open transactions.
- Standby replicas may cancel long queries conflicting with WAL replay.

**Streaming bounds memory, yet is not automatically best for job resumability or short transactions.** When work spans hours and permits incremental transactions, keyset pagination is usually easier to manage.

## 8. Keyset Pagination for Large Reads in Independent Chunks

Rather than keeping one huge `ResultSet` open, advance using an ordered key:

~~~sql
SELECT id, product_id, quantity
FROM orders
WHERE tenant_id = :tenantId
  AND id > :lastSeenId
ORDER BY id
LIMIT :batchSize;
~~~

Keyset progression:

~~~text
Pass 1: lastSeenId=0    -> id 1..500
Pass 2: lastSeenId=500  -> id 501..1000
Pass 3: lastSeenId=1000 -> id 1001..1500
...
~~~

Benefits when backed by a suitable index:

- Each query returns **at most B rows**, letting the app process and release each chunk.
- No single transaction or cursor spans the entire job.
- **`lastSeenId`** serves as a restartable checkpoint after crashes.
- With an index on **`(tenant_id, id)`**, the DB seeks directly rather than walking deep OFFSETs.

### 8.1. Memory-Bounded JDBC Code

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class OrderPageReader {
    private final DataSource dataSource;

    public OrderPageReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record OrderRow(long id, long productId, long quantity) {}

    public List<OrderRow> fetch(
            long tenantId, long afterId, int limit) throws SQLException {
        if (limit < 1 || limit > 1000) {
            throw new IllegalArgumentException("limit must be between 1 and 1000");
        }
        String sql = """
            SELECT id, product_id, quantity
            FROM orders
            WHERE tenant_id = ? AND id > ?
            ORDER BY id
            LIMIT ?
            """;

        List<OrderRow> result = new ArrayList<>(limit);
        try (Connection connection = dataSource.getConnection();
             PreparedStatement st = connection.prepareStatement(sql)) {
            st.setLong(1, tenantId);
            st.setLong(2, afterId);
            st.setInt(3, limit);
            try (ResultSet rs = st.executeQuery()) {
                while (rs.next()) {
                    result.add(new OrderRow(
                            rs.getLong("id"),
                            rs.getLong("product_id"),
                            rs.getLong("quantity")));
                }
            }
        }
        return result;
    }
}
~~~

Here returning a **`List`** is safe because **`List` is strictly capped at 1,000 elements**. The outer coordinator processes each chunk and drops references before fetching the next, rather than merging all chunks into one mega-list.

### 8.2. Why Is Large OFFSET Usually Unsuitable?

~~~sql
SELECT id, product_id, quantity
FROM orders
WHERE tenant_id = ?
ORDER BY id
LIMIT 500 OFFSET 1000000;
~~~

Under many execution plans, the DB still processes and discards huge row counts before reaching the requested page. `OFFSET` also produces **missed or duplicated rows** when inserts/deletes occur during multi-page scans. **Keyset** avoids deep-skip cost and gives clearer cursor progression, though concurrent changes still need explicit handling.

## 9. Consistency Across Multi-Chunk Scans

When each page executes in its own `READ COMMITTED` transaction, **each read can see a different database state**:

- Newly inserted rows with IDs above **`lastSeenId`** appear in later pages.
- Newly inserted rows with IDs below the current watermark are skipped.
- Updated rows can enter or leave `WHERE` predicates mid-scan.
- Paginating by mutable columns like **`updated_at`** can cause the same row to appear on multiple pages.

Define upfront whether the job needs a **point-in-time snapshot** or **eventual coverage of records present during execution**.

### 9.1. High-Water Mark for Monotonic Keys

If IDs are assigned sequentially and the job only needs rows up to a fixed boundary, capture an upper bound:

~~~sql
SELECT max(id) AS upper_id
FROM orders
WHERE tenant_id = ?;
~~~

Then scan:

~~~sql
SELECT id, product_id, quantity
FROM orders
WHERE tenant_id = ?
  AND id > :lastSeenId
  AND id <= :upperId
ORDER BY id
LIMIT :batchSize;
~~~

**An ID cap does not guarantee an immutable snapshot**: IDs can be allocated before transactions commit, rows below `upperId` can update or delete afterward, and filter predicates can change. Use this only when business semantics allow or alongside an explicit **snapshot/export manifest**.

When exact point-in-time consistency is mandatory, consider snapshot transactions, a staging table holding target IDs, defined version/timestamp watermarks, or DB snapshot export APIs—weighing snapshot duration costs carefully.

### 9.2. Composite Keys for Pagination

When ordering by **`created_at, id`**, use tuple comparison for a total order:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenantId
  AND (created_at, id) > (:lastCreatedAt, :lastId)
ORDER BY created_at, id
LIMIT :batchSize;
~~~

Maintain a matching index and persist **both timestamp and ID** in the cursor. Storing only the timestamp drops rows sharing identical timestamps. If **`created_at`** can be mutated or backdated, verify cursor safety accordingly.

## 10. Read Only Needed Columns and Rows

Cutting row counts is half the job; **shrinking each row** matters equally. If `orders` carries large **`notes JSONB`**, **`receipt_blob BYTEA`**, and **`audit_payload`**, and you only need totals and dates, never run:

~~~sql
SELECT * FROM orders WHERE tenant_id = ?;
~~~

Instead write:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = ?
  AND created_at >= ?
ORDER BY created_at, id;
~~~

Key practices:

- Push **`WHERE`**, **`JOIN`**, **`GROUP BY`**, and aggregations into the DB when query plans fit.
- Use **DTO projections** instead of loading full entities and graphs unnecessarily.
- Avoid **`SELECT *`** and pulling large objects only to discard them.
- Eliminate **N+1 queries** triggered by lazy ORM associations inside loops.
- Verify **indexes** match filters and sort orders; never assume `LIMIT` makes a query fast if the DB must sort millions of rows first.
- For sensitive fields, selecting only needed columns limits exposure in heap memory, logs, and temp files.

Example DB-side aggregation:

~~~sql
SELECT customer_id, sum(total_amount) AS total
FROM orders
WHERE tenant_id = ?
  AND created_at >= ?
GROUP BY customer_id;
~~~

Still check group cardinality: if there are millions of distinct customers, even the aggregated output can be huge. **DB aggregation does not guarantee small outputs.**

## 11. Exporting CSV/JSON Without Building a Giant List

For CSV exports, pair **cursor reads** with a **`BufferedWriter`** streaming straight to a file or managed stream:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.io.Writer;

public final class CsvRows {
    private CsvRows() {}

    public static void writeCell(Writer out, String value)
            throws IOException {
        String safe = value == null ? "" : value;
        out.write('"');
        for (int i = 0; i < safe.length(); i++) {
            char c = safe.charAt(i);
            if (c == '"') {
                out.write('"');
                out.write('"');
            } else {
                out.write(c);
            }
        }
        out.write('"');
    }
}
~~~

Writing rows incrementally:

~~~java
try (BufferedWriter writer = /* Writer for a managed file */) {
    scanner.scan(tenantId, (orderId, productId, quantity) -> {
        writer.write(Long.toString(orderId));
        writer.write(',');
        writer.write(Long.toString(productId));
        writer.write(',');
        writer.write(Long.toString(quantity));
        writer.newLine();
    });
    writer.flush();
}
~~~

This is an **export flow sketch**, not a standalone program: **`scanner`**, **`tenantId`**, and the `Writer` factory must be supplied. **`writeCell`** shows CSV escaping for text; the three-column numeric snippet omits it because numbers are already normalized. For user-supplied CSV text, also guard against **CSV formula injection** in spreadsheets if product security requires it.

Important details:

- **`BufferedWriter`** holds only a small bounded buffer, never the entire file in heap.
- **`writer.flush()`** flushes Java buffers to the underlying stream, **not** guaranteeing crash durability on disk; use fsync/upload/atomic rename policies when needed.
- If **`OutputStream`** is an HTTP response and the client reads slowly, the scan callback stalls too, **holding DB connections/transactions open**; prefer async export jobs writing managed files.
- If a client disconnects, cancel/close `ResultSet` and connections promptly to avoid leaking resources.

## 12. Large Writes: Batch Instead of One INSERT per Row

Writing row by row with individual round trips and `COMMIT`s is expensive. JDBC **`PreparedStatement.addBatch()`** queues parameter sets and **`executeBatch()`** dispatches them in groups, cutting overhead.

~~~text
Receive a chunk of B rows
    |
    +-- bind and addBatch each row
    +-- executeBatch
    +-- clearBatch
    +-- COMMIT chunk
    +-- release chunk
    v
Receive next chunk
~~~

Calling **`addBatch`** millions of times before calling **`executeBatch`** still bloats memory with millions of parameter arrays. Bounding batches is mandatory.

### 12.1. Bounded-Chunk JDBC Write Example

Suppose **`imported_events(job_id, source_id, payload)`** has a unique constraint on **`(job_id, source_id)`**. Each chunk holds at most 500 records streamed from a memory-bounded upstream source:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import javax.sql.DataSource;

public final class EventBatchWriter {
    private final DataSource dataSource;

    public EventBatchWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public record ImportRow(long sourceId, String payload) {}

    public void writeChunk(long jobId, List<ImportRow> chunk)
            throws SQLException {
        if (chunk.isEmpty()) {
            return;
        }
        if (chunk.size() > 500) {
            throw new IllegalArgumentException("Chunk exceeds 500 rows");
        }

        String sql = """
            INSERT INTO imported_events(job_id, source_id, payload)
            VALUES (?, ?, ?)
            ON CONFLICT (job_id, source_id) DO NOTHING
            """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {
                    for (ImportRow row : chunk) {
                        statement.setLong(1, jobId);
                        statement.setLong(2, row.sourceId());
                        statement.setString(3, row.payload());
                        statement.addBatch();
                    }
                    statement.executeBatch();
                    statement.clearBatch();
                }
                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

Key points:

- **`chunk.size() <= 500`** bounds queued parameter sets to at most 500 per call.
- **`executeBatch()`** runs within **one transaction**; errors roll back the chunk.
- **`clearBatch()`** drops accumulated batch parameters; closing the statement frees driver resources too.
- **`ON CONFLICT DO NOTHING`** prevents re-inserting the same key pair. It is safe only when **identical keys genuinely imply identical events and payloads**; real systems should detect conflicting payloads rather than silently ignoring discrepancies.
- Previously committed chunks **do not roll back** when a later chunk fails. Jobs need idempotency, checkpoints, and partial-progress handling.
- **`executeBatch()`** can return **`SUCCESS_NO_INFO`** depending on the driver; never assume every update count equals 1.

### 12.2. What Batch Size Should You Choose?

There is no universal constant. Start from a testable baseline such as **100–1,000 rows**, then measure:

- Average and maximum payload bytes, not only row counts.
- JVM heap usage and allocation rates.
- Round trips, throughput, and `executeBatch`/commit latencies.
- Locking, WAL, index maintenance, and replica lag.
- Retry blast radius and replay duration when a chunk fails.

A batch of **500 rows × 1 KB** behaves completely differently from **500 rows × 10 MB**. With wide variance, cap **both row count and estimated total bytes** per chunk.

## 13. Bounding Memory Across Read–Transform–Write Pipelines

Suppose a job reads CSV files, validates records, and writes to the DB. If parsing/validation outpaces DB writes, an unbounded intermediate queue grows until OOM:

~~~text
CSV reader -> unbounded queue -> validator -> unbounded queue -> DB writer
                       |
                 OOM if DB slows
~~~

Better design:

~~~text
CSV reader -> bounded queue -> validator -> bounded queue -> batch writer
                   |                        |
         Full: reader waits       Full: validator waits
~~~

This is **backpressure**: a slow consumer throttles upstream producers instead of buffering without limit.

Core rules:

1. Use capacity-bounded **`BlockingQueue`**s, bounded channels, or reactive streams with real backpressure.
2. Cap both concurrent writers and total in-flight batches, not merely per-batch row count.
3. Wire **cancellation, shutdown, and error propagation** so producers never block forever if consumers crash.
4. Account for intermediate objects and outliers; a single oversized queue element can dominate memory.
5. Never read an entire file into a `byte[]` or `String` before splitting lines if streaming is the goal.
6. When write ordering matters, define ordering/retry coordination across workers; blind parallelism breaks order.

Rough memory sizing sketch:

~~~text
2 writer threads × max 500 rows/batch
+ queue capacity 4 batches × 500 rows
= max 3,000 rows across these stages
~~~

That counts **only those named buffers**, excluding active parser state, driver buffers, connections, and other requests. At 20 KB/row, payload in 3,000 rows alone is significant.

## 14. JPA/Hibernate: Persistence Contexts Can Retain Huge Entity Sets

JPA simplifies entity management, yet a **persistence context** retains managed entities and dirty-checking snapshots. Importing many rows naively:

~~~java
@Transactional
public void importAll(List<RawRecord> records) {
    for (RawRecord raw : records) {
        entityManager.persist(toEntity(raw));
    }
}
~~~

creates two risks:

1. **`records`** already holds the full dataset in memory.
2. The persistence context retains every newly persisted entity and tracking state until flush/clear or transaction end.

Instead, process bounded chunks and manage the context explicitly:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.util.List;

@Service
public class JpaImportService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void importChunk(List<RawRecord> chunk) {
        if (chunk.size() > 500) {
            throw new IllegalArgumentException("Chunk too large");
        }
        int count = 0;
        for (RawRecord raw : chunk) {
            entityManager.persist(toEntity(raw));
            count++;
            if (count % 100 == 0) {
                entityManager.flush();
                entityManager.clear();
            }
        }
        entityManager.flush();
        entityManager.clear();
    }
}
~~~

**This is an illustrative skeleton**: **`RawRecord`** and **`toEntity`** are application-defined; a transaction manager must be configured, and **`@Transactional`** calls must route through Spring proxies. In real pipelines, the orchestrator splits chunks and transactions without loading the entire input into one `List` first.

Why **`flush` before `clear`**?

- **`flush()`** pushes pending changes to the DB inside the transaction—it is **not `COMMIT`**.
- **`clear()`** detaches entities from the persistence context to free tracking memory; **unflushed** changes are discarded.
- If a large `List` still holds entity references after **`clear()`**, Java **cannot GC them**; `clear()` does not replace dropping application references.
- Entities become **detached** after `clear()`, so further edits are ignored by dirty checking.
- With associations, cascades, and complex graphs, verify whether mid-unit `flush/clear` affects invariants or insert ordering.

### 14.1. ORM Batching Also Depends on ID Strategy

Hibernate provides **`hibernate.jdbc.batch_size`** and insert/update ordering options. Still, **`IDENTITY`** key generation and other choices force immediate INSERTs, limiting JDBC batching. Never assume setting a batch size property guarantees the DB receives batched inserts.

Measure effectiveness:

- Enable controlled SQL/driver metrics instead of logging full payloads.
- Count actual round trips and batch executions.
- Inspect generated keys, cascades, and flush ordering.
- Compare throughput, heap, and commit latency against JDBC batching or `COPY` for large volumes.

### 14.2. Streaming JPA Results Does Not Automatically Bound Memory

A repository returning **`Stream<Entity>`** can stream over a cursor/`ResultSet` depending on provider and query; keep **the transaction open while consuming the stream**, close the stream, and verify fetch sizes. Retaining managed entities inside the persistence context during iteration still grows memory.

For read-only reports, favor **DTO projections**, pagination, or JDBC streaming when tighter memory control is needed. Never call **`findAll().stream()`** thinking the JVM reads rows incrementally: **`findAll()` already materialized the whole list** beforehand.

## 15. PostgreSQL `COPY` for Very Large Data Imports

For massive structured imports, PostgreSQL **`COPY FROM STDIN`** delivers high throughput. With pgJDBC, **`CopyManager`** streams directly from an `InputStream`:

~~~java
import java.io.InputStream;
import java.sql.Connection;
import java.sql.SQLException;
import javax.sql.DataSource;
import org.postgresql.PGConnection;
import org.postgresql.copy.CopyManager;

public final class CopyImporter {
    private final DataSource dataSource;

    public CopyImporter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long importCsv(InputStream source) throws Exception {
        String sql = """
            COPY staging_events(source_id, payload)
            FROM STDIN WITH (FORMAT csv, HEADER true)
            """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                PGConnection pg = connection.unwrap(PGConnection.class);
                CopyManager copy = pg.getCopyAPI();
                long imported = copy.copyIn(sql, source);
                connection.commit();
                return imported;
            } catch (Exception failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

Example assumptions:

- **pgJDBC** is on the classpath and the pool supports **`unwrap(PGConnection.class)`**.
- **`staging_events`** exists with a matching schema; CSV inputs have verified encoding, delimiters, escaping, and permissions.
- **`source`** is owned and closed cleanly by the caller (e.g., file stream). Never build an `InputStream` over **a giant `byte[]` holding the whole file** and claim it streams.
- The `COPY` command uses trusted static table/column names, never unvalidated input.

**`COPY` avoids per-row `INSERT` overhead**, yet still incurs WAL, indexes, constraints, disk, transaction, and security costs. For complex validation and partial retries, **`COPY` into a staging table** and merge into target tables via conditional, idempotent transactions.

Running `COPY` on millions of rows in one transaction still carries heavy rollback/retry cost. Test splitting files, staging, checkpoints, and cancellation behavior.

## 16. Streaming Large BLOBs or Wide Payloads

Even a single row can carry **hundreds of MB** of binary data. Calling **`getBytes()`** or allocating one huge `byte[]` puts severe pressure on the heap.

JDBC provides stream APIs, e.g.:

~~~java
try (InputStream input = resultSet.getBinaryStream("attachment_bytes")) {
    // Copy small blocks to a managed OutputStream.
}
~~~

On the write side:

~~~java
try (InputStream input = /* stream from a managed source */) {
    statement.setBinaryStream(1, input);
    statement.executeUpdate();
}
~~~

These are **API illustrations**, not standalone programs: `ResultSet`/`PreparedStatement` and the transaction must stay active while streaming, and drivers/DBMSs still control internal buffering. Calling **`getBinaryStream`/`setBinaryStream`** does not guarantee zero-buffering streaming in every column/driver.

For huge files, evaluate **object storage** storing only metadata, paths, and integrity checksums in the DB depending on transactional, security, backup, and lifecycle requirements—noting that introduces cross-system atomicity and orphan-cleanup concerns.

## 17. Transaction Boundaries Across Millions of Records

Wrapping a million-row import in one transaction sounds tidy for atomicity, yet at scale it can:

- Pin locks and row versions, straining MVCC/VACUUM.
- Generate massive WAL, worsening replication lag or crash recovery.
- Hold pool connections and lengthen `COMMIT` or rollback durations.
- Make every failure retry repeat huge work.
- Trigger timeouts and heavy resource exhaustion.

Splitting into per-**chunk** transactions lowers operational risk while **changing the atomicity contract**:

~~~text
Chunk 1 --> COMMIT
Chunk 2 --> COMMIT
Chunk 3 --> error/ROLLBACK

Result: chunks 1 and 2 remain; the whole job did not roll back.
~~~

Applications must define what partial progress means:

1. **Resumable imports:** unique source IDs per row, idempotent writes, checkpoints tracking committed chunks.
2. **All-at-once visibility:** load into staging, validate fully, then flip job state or publish data version atomically.
3. **Cross-chunk relationships:** handle constraints, dependency ordering, foreign keys, and chunk failure policies.
4. **Snapshot-consistent jobs:** use explicit snapshot mechanisms, manifests, or watermarks; never equate multi-chunk reads with a single snapshot.

### 17.1. Checkpoints Must Reflect Committed Effects

A broken design:

~~~text
Save checkpoint "processed up to row 10,000"
           |
           v
Write batch 9,501..10,000
           |
       DB rollback
           |
       Job restarts at row 10,001 -> skipped data
~~~

Safer: **write data changes and checkpoint updates inside the same DB transaction**, or make writes idempotent so replaying a chunk causes no duplicates. When checkpoints live in a separate store, design explicit reconciliation since two stores cannot commit atomically together.

Example:

~~~sql
BEGIN;

-- Application runs batch writes.
-- Then, in the same transaction, updates progress:
UPDATE import_jobs
SET last_committed_source_id = :newCheckpoint
WHERE job_id = :jobId;

COMMIT;
~~~

This sketch omits version/owner guards preventing two workers from overwriting progress concurrently. Multi-worker pipelines need **partitioning, leases/fencing tokens**, or proper coordination.

## 18. Retries After Failures and Preventing Duplicate Writes

When batches fail on deadlocks, serialization failures, or dropped connections, jobs often retry. Yet losing a connection right at `COMMIT` means the server **may already have committed** even though the caller caught a `SQLException`.

Retrying without business keys duplicates rows or double-applies increments.

Safeguards:

- Enforce **`(job_id, source_id)`** as a unique business key on imported records.
- Use **`INSERT ... ON CONFLICT`** carefully, checking payloads whenever identical keys could arrive with differing content.
- For balance or point additions, record unique **ledger/event IDs** rather than re-running blind increment `UPDATE`s.
- Retry **the whole transaction** inside a fresh transaction on retryable DB conflicts—never continue inside an aborted PostgreSQL transaction.
- Combine **bounded attempts, exponential backoff, jitter, deadlines**, and backpressure so retries do not storm an overloaded DB.
- For multi-phase staging imports, transition explicit **`NEW`/`PROCESSING`/`VALIDATED`/`PUBLISHED`/`FAILED`** states so consumers never read half-loaded data when atomicity is required.

Bounding memory solves only one failure mode. **An `O(B)` pipeline that duplicates records on retry is still broken.**

## 19. Connection Pools and Concurrent Jobs

Suppose **8 import workers** each hold a connection writing chunks alongside 200 API requests. On a 10-connection pool, long-held worker transactions starve API traffic.

Design controls:

- Cap concurrent DB job workers with a **semaphore or worker limit**.
- Separate batch and API pools to isolate budgets, while still **summing total connections against the DB cap**.
- Cap concurrent cursor exports, or move exports into async background jobs.
- Never enlarge pool sizes merely because the JVM uses virtual threads; DB connections remain finite.
- Monitor **active/idle/pending, acquisition latency, transaction duration**, and **`idle in transaction`** counts.
- Never hold connections across backoff sleeps, heavy CPU, external HTTP waits, or stalled consumers.

Keyset-based chunk reads borrow connections more briefly, letting the pool interleave interactive requests between chunks.

## 20. Database Performance Also Shapes Overall Memory

Trimming Java heap will not speed up throughput if PostgreSQL must sort millions of rows, build temporary indexes, or write massive WAL.

Diagnostic example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 10
ORDER BY created_at, id
LIMIT 500;
~~~

**`EXPLAIN ANALYZE` actually executes the query**, so be cautious with `UPDATE`/`DELETE` and production data; even for this `SELECT`, verify cost, permissions, and resources. Check:

- Index scan vs. sequential scan, and any `Sort`/`Hash` nodes.
- Gaps between estimated and actual rows.
- Shared buffer hits/reads, runtime, and output row count.
- Whether sorts/hashes spill to **temp files**, checking PostgreSQL stats accordingly.

PostgreSQL tracks cumulative temp writes via **`pg_stat_database.temp_bytes`** over measurement intervals. With **`pg_stat_statements`**, inspect time-heavy queries, call counts, and I/O counters per version/config.

**`work_mem` is not "maximum RAM for the whole database"**: multiple sort/hash nodes across many concurrent queries allocate it independently. Raising it blindly can OOM the DB server even while Java heap stays flat.

For heavy writes, also monitor:

- Index maintenance, constraints, and triggers.
- WAL bytes, full-page images, checkpoints, and fsync latency.
- Replication lag, WAL-retaining slots, and disk headroom.
- Lock waits and long transactions.
- Autovacuum/vacuum behavior under mass updates/deletes.

Never disable **`fsync`**, WAL, or constraints just to win an ingestion benchmark without reassessing durability and recovery.

## 21. Measuring Java Heap, GC, and Off-Heap Memory

Streaming designs need measurements. Collect:

| Group | Metrics | Why they matter |
| --- | --- | --- |
| **Heap** | Post-GC used heap, peak heap, allocation rate | Spot retained objects and garbage churn |
| **GC** | GC count, pause p95/p99, GC time per minute | Check whether GC steals CPU or hurts latency |
| **Process/container** | RSS, memory limit, OOM kills | Catch off-heap/native memory growth |
| **Threads/queues** | Worker count, queue depth, batches in flight | Catch buffers backing up when DB slows |
| **JDBC** | Fetch size, rows/chunk, batch size, execute latency | Verify read/write tuning effects |
| **Pool** | Active, idle, pending, connection wait | Guard concurrency and pool exhaustion |
| **DB** | Query plans, lock waits, temp bytes, WAL bytes, replica lag | Avoid blaming Java heap for DB limits |
| **Job** | Rows/sec, bytes/sec, checkpoint lag, retries | Measure throughput alongside correctness |

In test environments, use **Java Flight Recorder (JFR)**, Java Mission Control, heap dumps, and approved profilers. Taking heap dumps or heavy profiling in production carries overhead and exposes sensitive memory contents, requiring strict operational and security controls.

When testing:

1. Match **projected production heap and container limits**.
2. Use **realistic size distributions**, including oversized rows, NULLs, Unicode, JSON/BLOBs, and error cases.
3. Run across **many chunks**; one tiny chunk hides slow leaks.
4. Run realistic concurrent job counts, not one lonely job.
5. Watch **post-GC used heap**; steady upward creep with processed rows signals retained references.
6. Test with a throttled DB and slow consumer to prove **backpressure** actually holds under stress.

## 22. Architecture Pattern for Multi-Million-Row Import Jobs

A resumable, memory-bounded design:

~~~text
CSV / object storage source
          |
          v
Streaming parser
          |
          v
Validator/mapper (holds one chunk only)
          |
          v
Bounded chunk buffer (row + byte caps)
          |
          v
JDBC batch or COPY into staging
          |
          v
COMMIT chunk data + checkpoint
          |
          v
Reconcile / publish once full job passes checks
~~~

Execution plan:

1. Assign a **`job_id`** and source fingerprint (hash/version) so restarts never silently resume against a mutated file.
2. Stream line by line; validate early and accumulate valid rows only up to a bounded chunk.
3. Commit each chunk in its own transaction with unique source keys, error checks, and safe checkpointing.
4. Release the chunk right after `COMMIT` succeeds before reading the next.
5. On transient failure, roll back, back off, and retry that chunk in a fresh transaction; quarantine permanent payload errors per policy.
6. On completion, reconcile total rows, checksums/aggregates, and business invariants.
7. Publish via version/watermark or job status flip if readers must not see half-loaded imports.
8. Monitor heap/GC, throughput, WAL/replication lag, connection pools, and queues.

**The key is never holding two million rows at once.** Every stage enforces bounded capacity or pauses upstream when downstream slows.

## 23. Architecture Pattern for Large Data Exports

Export options:

- **JDBC cursor** when scans finish promptly, connection/transaction hold is acceptable, and consistent ordering is needed.
- **Keyset pagination** when jobs run long, need checkpoints, and tolerate or explicitly address concurrent row changes.
- **Server-side export / `COPY TO STDOUT`** in PostgreSQL when format and requirements fit; manage formatting, permissions, and connections carefully.
- **Snapshot manifest** when an exact point-in-time set is required without keeping one marathon transaction open.

Never run multi-hour synchronous HTTP exports where gateways/clients drop connections without checkpoints. Return **`202 Accepted` + export job ID**, generate files in managed storage, and serve authorized downloads once ready.

For exports holding personal data, enforce access controls, encryption/retention, expiring download URLs, and failure cleanup. Uncleaned temporary files leak storage even when Java heap stays flat.

## 24. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "`ResultSet.next()` reads one row at a time, so drivers never buffer big sets." | Drivers can buffer many or all rows; pgJDBC requires cursor/`fetchSize` conditions |
| "`setFetchSize(500)` works identically across all drivers." | It is a hint/contract varying by driver, DBMS, and transaction |
| "Raising `-Xmx` is a universal fix." | Only delays OOM without fixing `O(N)` accumulation |
| "`Stream<Entity>` always stays `O(1)` in memory." | Persistence contexts may retain entities; streams must stay scoped and closed |
| "`clear()` alone frees every entity." | External `List`s still hold references; `clear()` also drops unflushed edits |
| "Calling `persist()` a million times then committing once is best batching." | Contexts, WAL, and transactions grow huge |
| "Calling `addBatch()` a million times saves memory." | Queued parameter sets accumulate; execute and clear periodically |
| "Deep `OFFSET` works as well as keyset." | `OFFSET` skips vast rows and suffers duplicates/misses under mutations |
| "Keyset chunks share one immutable snapshot." | Each page can observe newer state; use snapshots/manifests if required |
| "`COPY` bypasses WAL and constraints." | `COPY` honors DB durability/constraint settings and creates heavy write load |
| "One million rows/chunk is fine as a single `List`." | Bound chunks by both rows and bytes for worst-case payloads |
| "Closing `ResultSet` after export doesn't matter." | Leaves cursors/connections/transactions open, starving pools |
| "Chunk-committed batches remain whole-job atomic." | Earlier committed chunks stay persisted if a later chunk rolls back |
| "Rollback then retry is always safe after `COMMIT` errors." | Commit status may be ambiguous; use idempotency and reconciliation |
| "Low Java heap means low DB RAM usage." | DB uses memory for sorts/hashes/temp/`work_mem` across concurrent sessions |

## 25. Self-Check Exercises

### Exercise 1. Lists and Streaming

A repository calls **`findAll()`** returning 1.5 million entities and then runs **`.stream().forEach(...)`**. Has this avoided buffering the entire dataset?

**Hint:** **No.** `findAll()` already materialized the full `List`. Use real cursors/streaming or chunked paging, and watch the JPA persistence context.

### Exercise 2. PostgreSQL `fetchSize`

A program sets **`setFetchSize(500)`** while leaving **`autoCommit=true`** on a large pgJDBC `SELECT`. Will the driver definitely fetch 500 rows at a time via a cursor?

**Hint:** **No.** Standard pgJDBC cursor fetching requires a transaction with `autoCommit=false`, forward-only `ResultSet`, and matching driver conditions. Measure and verify in your environment.

### Exercise 3. Keyset vs. OFFSET

A job reads page 10,000 using **`OFFSET 5,000,000 LIMIT 500`**. What goes wrong?

**Hint:** the DB processes vast rows to discard the offset, and concurrent inserts/deletes cause duplicates or skips. Switch to keyset over a stable ordered key, fitting index, and clear snapshot rules.

### Exercise 4. Persistence Context

Inside one transaction, code calls **`persist()`** 300,000 times and flushes/commits only at the end. Heap climbs nonstop. What fixes it?

**Hint:** chunk inputs, flush and clear the context periodically, drop entity references, consider per-chunk transactions, and verify Hibernate JDBC batching and ID strategy.

### Exercise 5. Is Flush Commit?

A JPA job calls **`flush()`** after 100 entities, hits an error at entity 150, and rolls back. Are the first 100 entities committed?

**Hint:** **No** if inside the same transaction. Flush only emits SQL; rollback reverts uncommitted changes. With per-chunk transactions, previously committed chunks remain.

### Exercise 6. Bloating Batch

A writer calls `PreparedStatement.addBatch()` for 900,000 rows before calling `executeBatch()`. Why is this not memory-bounded batching?

**Hint:** the driver retains nearly 900,000 parameter sets in memory. Execute and clear batches at row/byte caps and commit per job policy.

### Exercise 7. Checkpoint Before Commit

A job writes "done through ID 50,000" externally before committing the transaction for IDs 49,501..50,000. The DB rolls back. What happens when the job resumes at 50,001?

**Hint:** rolled-back records are permanently skipped. Persist checkpoints in the same transaction or make chunk replays safely idempotent via unique keys.

### Exercise 8. Slow Consumer

A reader produces 20,000 objects/s, a writer persists 5,000 objects/s, and the queue between them is unbounded. What happens over time?

**Hint:** the queue grows continuously until OOM. Add bounded queues/backpressure, throttle concurrency, and monitor queue depth.

### Exercise 9. Long Cursor

An export uses a PostgreSQL cursor and holds a transaction open for 90 minutes due to a slow downloading client. Heap stays flat—why is there still trouble?

**Hint:** held connections, pinned snapshots/MVCC versions blocking vacuum, pool starvation, and orphaned resources if the client drops. Switch to async jobs, keyset chunks, or managed file exports.

### Exercise 10. One Giant Row

An importer batches 200 rows, where individual rows can carry 15 MB JSON payloads. Is a row-count cap alone enough to protect heap?

**Hint:** **No.** Cap total bytes too, evaluate streaming/`COPY`/staging or externalizing large payloads, and bound buffers across every layer.

### Exercise 11. Retry After Commit Timeout

A client submits a batch import; `COMMIT` may have succeeded when the connection drops before the ACK returns. Should it generate a fresh `job_id` and re-run the batch?

**Hint:** not blindly. Keep `job_id`/source identifiers stable, reconcile committed state in the DB, and enforce unique keys to prevent duplicates.

### Exercise 12. Measure Properly

After switching to keyset pagination, Java heap drops yet PostgreSQL `temp_bytes` rises and query times stay high. What next?

**Hint:** inspect `EXPLAIN/BUFFERS`, sort/hash plans, `WHERE`/`ORDER BY`/indexes, stats, and concurrent queries; streaming addresses only one piece of performance.

## 26. Pre-Flight Checklist for Large Datasets

1. **Scale:** how many rows, average/p99/max row sizes, and concurrent jobs/requests?
2. **Read path:** does the JDBC driver buffer full results; are `fetchSize` and transaction scope verified?
3. **Pagination:** are ordered keys, indexes, and checkpoints solid; how do concurrent mutations affect scans?
4. **Projection:** does `SELECT` fetch only needed columns, avoiding unused LOBs, N+1, and redundant conversions?
5. **Write path:** are batches and chunks capped by both row count and bytes, with timely execute/clear?
6. **ORM:** are managed entities flushed/cleared, free of stray `List`/cache references, and actually SQL-batched?
7. **Pipeline:** are all queues/buffers bounded with working backpressure and downstream cancellation?
8. **Transactions:** where does each chunk commit; does the job need whole-run atomicity or per-chunk progress?
9. **Idempotency:** can retries or ambiguous commits duplicate records or business effects?
10. **Resources:** do `ResultSet`, `PreparedStatement`, `Connection`, streams, and temp files close deterministically?
11. **Database:** are query plans, WAL, indexes, lock waits, temp files, vacuum, and replica lag within budget?
12. **Pools:** do import/export workers starve interactive API connection pools?
13. **Observability:** do dashboards track post-GC heap, allocation rate, RSS, queue depth, rows/s, retries, and checkpoint lag?
14. **Testing:** have oversized payloads, slow DBs, stalled consumers, mid-batch crashes, and concurrent jobs been tested?
15. **Security:** do temporary exports, heap dumps, logs, and download paths enforce authorization, encryption, and retention?

## 27. Summary

**Controlling memory on large datasets** means placing explicit bounds on **how many rows and bytes sit in each layer**, never just inflating the JVM heap. On reads, use **PostgreSQL JDBC cursors/`fetchSize`** or **keyset pagination**, select only required columns, and stream consumption without accumulating objects. On writes, use **bounded batches/`COPY`**, manage the **JPA persistence context** via ordered `flush/clear`, and size chunk transactions deliberately.

To make pipelines truly safe, account for **backpressure, connection hold times, MVCC, WAL, idempotency, checkpoints, and failure rollbacks**. Finally, measure against real data: **Java heap/GC, queues, connection pools, query plans, and DB resources**. A solid pipeline avoids `OutOfMemoryError` while keeping data accurate, surviving crashes, and protecting neighboring services from resource starvation.
