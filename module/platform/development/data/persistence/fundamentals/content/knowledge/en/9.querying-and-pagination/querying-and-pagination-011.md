# Streaming Reads and Query Resource Lifecycles

When a Java application must read hundreds of thousands or millions of records to export CSVs, generate reports, or process data in batches, running `SELECT` and collecting the entire result into a `List` can spike memory, trigger heavy garbage collection, and cause `OutOfMemoryError`. **Streaming reads** solve part of the problem by consuming rows or small row batches incrementally instead of retaining everything in RAM.

However, streaming is not just a `ResultSet.next()` loop. Query behavior also depends on `Connection`, `PreparedStatement`, `ResultSet`, the JDBC driver, transactions/snapshots, consumer throughput, and resource cleanup. Mismanaged, a program may save heap memory while pinning a database connection for tens of minutes, exhausting the connection pool or leaving transactions hanging.

This lesson belongs to the **Querying and Pagination** chapter of the `DATA_PERSISTENCE_FUNDAMENTALS` module. The techniques connect to query/index design, transactions, isolation and concurrency control, Java persistence boundaries, connection error handling, security, backups, and performance tuning.

## 1. Goal of Streaming Reads

Suppose the system must export **2 million orders**. If each mapped Java object averages 1 KiB, keeping them in a `List` alone takes roughly:

`2,000,000 × 1 KiB ≈ 1.91 GiB`

before accounting for `ArrayList` overhead, driver buffers, strings, intermediate objects, and export formatting buffers.

~~~java
// Simple to write, yet risks holding the entire dataset in RAM:
List<Order> all = repository.findAllForTenant(tenantId);
for (Order order : all) {
    csvWriter.write(order);
}
~~~

An incremental read pipeline looks like:

~~~mermaid
flowchart LR
    A[("Database")] --> B["JDBC fetch / cursor"]
    B --> C["ResultSet.next()"]
    C --> D["Map row"]
    D --> E["Write output in small batches"]
    E --> F["File / object storage / HTTP"]
    G["Connection + statement + transaction"] -.-> B
    H["Backpressure / timeout / cancellation"] -.-> E
~~~

The objective is ensuring processing-layer memory **does not grow linearly with total row count**. Meeting that goal alone does not mean the overall system uses minimal resources: the database may still have to sort, join, or materialize intermediate results, the driver may buffer, and the consumer may accumulate data elsewhere.

## 2. Streaming Is Neither Pagination Nor Async Processing

| Technique | How it works | Characteristics |
| --- | --- | --- |
| **Streaming read** | Consumes rows while the query source stays open | Usually pins JDBC resources for the entire consumption duration |
| **Pagination** | Each request fetches one bounded page | Can use short transactions per page |
| **Batch processing** | Processes groups of rows of fixed size | Can be driven by streaming or pagination |
| **Asynchronous/reactive** | Async orchestration and demand-based pulling | Does not automatically make traditional JDBC non-blocking I/O |

Example:

~~~sql
-- One page of at most 100 rows:
SELECT id FROM orders ORDER BY id LIMIT 100 OFFSET 500;

-- A query capable of returning millions of rows:
SELECT id FROM orders ORDER BY id;
~~~

In the second example, the program can call `ResultSet.next()` to consume incrementally. How the driver physically transfers results from the database depends on driver configuration and version.

If users click through pages over several minutes, holding a cursor/transaction open across HTTP requests is rarely a good option. Conversely, a time-bounded export job can fit continuous streaming well.

## 3. Why `ResultSet.next()` Alone Does Not Guarantee Low Memory

The JDBC interface allows row-by-row iteration:

~~~java
try (ResultSet rows = statement.executeQuery()) {
    while (rows.next()) {
        process(rows);
    }
}
~~~

However, the JDBC API does not promise every driver fetches only a few rows at a time from the server. A driver may buffer the entire result set before the application begins calling `next()`. Another driver may use a **server-side cursor** or batched fetching when configured properly.

Distinguish three layers:

1. **Incremental consumption in Java:** avoiding a massive `List`.
2. **Incremental receipt from driver/database:** the driver fetches small row batches on demand.
3. **Incremental execution in the database:** the query plan can emit initial rows without materializing the full result beforehand.

An `ORDER BY` lacking a matching index may need a massive sort before returning the first row. `GROUP BY` or hash joins can also consume heavy memory and temp files. Therefore measure **time to first row**, **total read time**, **query plan**, **heap**, **DB memory**, and **I/O cost**.

## 4. Lifecycle of Connection, Statement, and ResultSet

Resource dependency order:

~~~mermaid
flowchart TD
    P["DataSource / connection pool"] --> C["Connection"]
    C --> S["PreparedStatement"]
    S --> R["ResultSet"]
    R --> U["Row consumer"]
    R -.->|"close"| S
    S -.->|"close"| C
    C -.->|"close / return to pool"| P
~~~

Standard sequence:

1. Acquire `Connection` from `DataSource`.
2. Configure transaction, read-only mode, and isolation as required.
3. Create and configure `PreparedStatement`, bind parameters.
4. Call `executeQuery()` and consume `ResultSet` while statement and connection remain open.
5. Close `ResultSet`, then statement.
6. End the transaction when explicitly managing transactions.
7. Close the connection, typically returning it to the pool.

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(sql)) {

    statement.setLong(1, tenantId);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            process(rows);
        }
    }
} // Automatically closes resources even if an exception is thrown.
~~~

In `try-with-resources`, resources close in reverse order of declaration. Transactions with `autoCommit=false` must end cleanly via `commit()` or `rollback()` before returning the connection, per pool/framework contracts. Never rely on closing a connection as a commit mechanism.

### Mistake: Returning a ResultSet Out of Scope

~~~java
ResultSet find(long tenantId) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             "SELECT id FROM orders WHERE tenant_id = ?")) {

        statement.setLong(1, tenantId);
        return statement.executeQuery(); // Broken lifecycle.
    }
}
~~~

Once the method returns, `statement` and `connection` are already closed. The returned `ResultSet` must not be treated as a valid read source. The same rule applies to `Stream<Entity>` or `InputStream` backed by query results: **the consumer must execute while underlying resources remain alive**, or data must be copied into an independent structure before closing.

## 5. What Is Fetch Size?

`setFetchSize(n)` hints to the JDBC driver how many rows to retrieve per round trip. It is **not** a clause capping total returned rows.

~~~java
PreparedStatement statement = connection.prepareStatement(
    "SELECT id, total_amount FROM orders WHERE tenant_id = ?",
    ResultSet.TYPE_FORWARD_ONLY,
    ResultSet.CONCUR_READ_ONLY
);
statement.setFetchSize(500);
~~~

| Setting | Purpose |
| --- | --- |
| `setFetchSize(500)` | Driver may fetch roughly 500 rows per batch from the server |
| `LIMIT 500` | SQL returns at most 500 rows in the result set |
| `setMaxRows(500)` | Caps rows JDBC exposes per driver support |
| `OFFSET / keyset` | Determines page or continuation point within the result |
| `setQueryTimeout(60)` | Sets statement timeout per driver semantics, not whole export duration |

In PostgreSQL JDBC, cursor-based fetching normally requires:

- `ResultSet.TYPE_FORWARD_ONLY`.
- Positive `fetchSize`.
- `autoCommit=false` so the cursor survives within the transaction.
- SQL and driver settings compatible with cursor-based fetching.

~~~java
connection.setAutoCommit(false);
try (PreparedStatement statement = connection.prepareStatement(
        "SELECT id FROM orders WHERE tenant_id = ? ORDER BY id",
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY)) {

    statement.setLong(1, tenantId);
    statement.setFetchSize(500);

    try (ResultSet rows = statement.executeQuery()) {
        while (rows.next()) {
            // Process current row.
        }
    }
}
connection.commit();
~~~

This example is specific to **PostgreSQL JDBC**, not a recipe to copy verbatim across all drivers. MySQL, Oracle, SQL Server, and different driver versions have distinct cursor/buffering behaviors. Verify with driver documentation and real measurements.

**Fetch size does not strictly bound memory usage.** Drivers allocate internal buffers, metadata, and mapped objects. If one row carries a multi-megabyte BLOB, 500 rows still make a huge batch.

## 6. Sample Schema and Query for Exports

For illustration, PostgreSQL with an orders dataset:

~~~sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    total_amount NUMERIC(19, 2) NOT NULL CHECK (total_amount >= 0)
);

CREATE INDEX idx_orders_tenant_id ON orders (tenant_id, id);
~~~

Query:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY id;
~~~

`:tenant_id` is an illustrative parameter; raw JDBC uses `?` and `PreparedStatement`. Filtering in the database cuts transferred volume and enforces tenant boundaries. Tenant authorization must still rely on verified authentication context, never an arbitrary HTTP parameter.

Select only needed columns, avoiding `SELECT *` when tables hold wide or sensitive columns. Index `(tenant_id, id)` is a candidate supporting tenant filtering and ID-ordered scans; actual effectiveness depends on data size, selectivity, and execution plan.

`ORDER BY id` guarantees deterministic order, yet **does not automatically equal business chronological order**. To export chronologically, sort by `created_at, id` with a matching index.

## 7. Java 17+: Row-by-Row CSV Export with Proper Resource Scope

The following example uses JDBC and a caller-owned `Writer`. It never constructs a `List` of all orders:

~~~java
import java.io.IOException;
import java.io.Writer;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.OffsetDateTime;
import javax.sql.DataSource;

public final class OrderCsvExporter {
    private final DataSource dataSource;

    public OrderCsvExporter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long export(long tenantId, Writer output)
            throws SQLException, IOException {
        if (tenantId <= 0 || output == null) {
            throw new IllegalArgumentException("Invalid input");
        }

        String sql = """
            SELECT id, created_at, total_amount
            FROM orders
            WHERE tenant_id = ?
            ORDER BY id
            """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setReadOnly(true);
            connection.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ
            );
            connection.setAutoCommit(false);

            try {
                long count = 0;

                try (PreparedStatement statement =
                         connection.prepareStatement(
                             sql,
                             ResultSet.TYPE_FORWARD_ONLY,
                             ResultSet.CONCUR_READ_ONLY)) {
                    statement.setLong(1, tenantId);
                    statement.setFetchSize(500);
                    statement.setQueryTimeout(120);

                    output.write("order_id,created_at,total_amount\n");

                    try (ResultSet rows = statement.executeQuery()) {
                        while (rows.next()) {
                            long id = rows.getLong("id");
                            OffsetDateTime createdAt = rows.getObject(
                                "created_at", OffsetDateTime.class
                            );
                            BigDecimal total =
                                rows.getBigDecimal("total_amount");

                            output.write(Long.toString(id));
                            output.write(",");
                            output.write(createdAt.toString());
                            output.write(",");
                            output.write(total.toPlainString());
                            output.write("\n");
                            count++;
                        }
                    }
                }

                connection.commit();
                return count;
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
}
~~~

Points to note:

1. `ResultSet` is iterated **while statement and connection remain open**; resources close on completion or error.
2. `connection.commit()` ends the read transaction, releasing snapshots/cursors per database semantics.
3. On `IOException` or `SQLException`, the code attempts rollback and closes all resources.
4. `Writer` belongs to the caller, so the method **does not close `Writer`**. The caller must flush/close and handle errors cleanly.
5. The example uses database-controlled numeric/timestamp columns so simple CSV formatting suffices. When adding user-entered text columns, use standard CSV escaping and guard against **CSV formula injection** in spreadsheet applications.
6. `setQueryTimeout(120)` applies per statement/driver mechanics; it is not a hard ceiling on the entire file-writing duration.
7. `REPEATABLE READ` illustrates a stable snapshot; for a **single SELECT** in PostgreSQL, `READ COMMITTED` also provides a statement-level snapshot. A long read transaction still carries costs despite being read-only.
8. If `Writer` fails after writing 10,000 rows, rolling back the database **does not retract bytes already written to disk or sent over HTTP**. Output completeness must be managed separately.

This is an educational example; it omits row quotas, whole-job timeouts, job status tracking, metrics, retries, cancellation handling, and atomic file publishing. In real applications, those are independent design requirements.

## 8. Reading BLOBs as InputStreams Also Needs Scope

A query result may expose a binary stream:

~~~java
InputStream open(long id) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(
             "SELECT content FROM documents WHERE id = ?")) {
        statement.setLong(1, id);

        try (ResultSet rows = statement.executeQuery()) {
            if (!rows.next()) {
                return InputStream.nullInputStream();
            }
            return rows.getBinaryStream("content"); // Broken lifecycle.
        }
    }
}
~~~

When the method returns, `ResultSet`, statement, and connection have closed. The binary stream may no longer be valid.

The solution is **copying bytes while both source and destination remain open**:

~~~java
try (ResultSet rows = statement.executeQuery()) {
    if (rows.next()) {
        try (InputStream input = rows.getBinaryStream("content")) {
            byte[] buffer = new byte[64 * 1024];
            int n;
            while ((n = input.read(buffer)) != -1) {
                if (n > 0) {
                    output.write(buffer, 0, n);
                }
            }
        }
    }
}
~~~

In this abbreviated snippet, `statement`, `connection`, and `output` are managed by the enclosing scope. `getBinaryStream()` also does not guarantee the driver streams directly without buffering the whole BLOB; verify driver behavior and real payload sizes.

## 9. Choosing Fetch Size Based on Row Width and Round Trips

A rough estimate:

`bytes_in_batch ≈ fetch_size × average_row_bytes`

If each row transfers an average of 2 KiB:

| Fetch size | Data per batch (approx.) |
| ---: | ---: |
| 50 | 100 KiB |
| 500 | 1,000 KiB ≈ 0.98 MiB |
| 5,000 | 10,000 KiB ≈ 9.77 MiB |

This is **relative payload** size only, excluding driver buffers, metadata, Java objects, and downstream processing.

- Too small a fetch size increases fetch round trips.
- Too large a fetch size spikes peak memory and network bursts.
- Queries with wide rows, large JSON/BLOBs, or many columns need smaller batches.
- Optimal size depends on network latency, query shape, and driver implementation.

Benchmark several values on production-like data, tracking **time to first row, total time, throughput, heap/GC, DB CPU/I/O, connection duration, and error rates**. Do not turn one default number into a rigid rule across every Java module.

## 10. How Do Long Transactions Affect the Database?

In PostgreSQL and MVCC systems, long-running read transactions retain old snapshots and delay reclaiming dead row versions. Meanwhile, the export job's connection cannot serve other requests while pinned by the cursor.

Observable impacts:

- Connection pool exhaustion when multiple exports run concurrently.
- Sessions sitting `idle in transaction` if the consumer stalls and the query stops advancing.
- Vacuum blocked from cleaning up old tuples by long-lived snapshots.
- Other queries or DDL/maintenance tasks waiting on resources depending on locks and transactions.
- Memory buffers, temp files, network, and CPU consumed by large exports.
- Client network failures occurring after the transaction has held resources for a long time.

**Read-only does not mean free.** A transaction modifying nothing can still pressure resources and system availability.

### Should You Stream Directly from DB to HTTP Client?

If a client downloads a CSV very slowly, a loop calling `rows.next()` and writing straight to the HTTP response throttles to the client's network speed, stretching out transaction and connection lifetimes.

For large exports, a safer architecture is usually:

1. Create an export job with explicit permissions, quotas, and unique ID.
2. Worker queries DB and writes results to a temporary file or staging object.
3. Flush/close, verify row count/checksum, and transition job status to `READY`.
4. Close DB resources **before the client downloads**.
5. Client downloads the completed file via a dedicated endpoint or expiring URL.
6. Clean up expired and failed files per retention policy.

In exchange, you must manage file storage, backup/retention, access control, job state, and failure recovery.

## 11. Short Keyset Pages Instead of One Long-Lived Cursor

Another alternative processes bounded batches using **keyset pagination**:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND id > :last_id
ORDER BY id
LIMIT 1000;
~~~

After each batch:

1. Process the batch data successfully.
2. Persist a checkpoint for the last **successfully processed** row.
3. End the batch's transaction and close/return its connection.
4. Resume from the checkpoint in a fresh transaction.

~~~mermaid
flowchart LR
    A["Read checkpoint"] --> B["SELECT ... id > last_id LIMIT N"]
    B --> C["Process one batch"]
    C --> D["Save checkpoint after confirming output"]
    D --> E{"More rows?"}
    E -->|"Yes"| B
    E -->|"No"| F["Finish"]
~~~

**Pros:** short transactions, easy pause/resume, no need to pin one cursor across the entire job.

**Limits:** batches can observe different snapshots. IDs can be allocated prior to commit; a record with a smaller ID than the checkpoint can commit late and be missed. Existing rows can also update and enter/leave filters. Therefore, **keyset is not automatically a point-in-time snapshot**.

If a report requires point-in-time consistency, design bounded snapshot transactions, materialized snapshots, or versioned data. If the goal is a live pipeline, define contracts for late-arriving records, checkpoints, and duplicate handling.

## 12. Backpressure: A Slow Consumer Can Defeat Streaming

Suppose the DB yields 20,000 rows/sec, while the downstream sink handles only 2,000 rows/sec. If a producer pushes rows into an unbounded queue, heap still grows until OOM.

Design options:

- **Synchronous consumption:** call `next()` only after the current row is handled; bounds memory while tying connection lifetime to consumer speed.
- **Bounded queue:** block the producer when full; requires timeouts, cancellation, and error propagation.
- **Checkpointed batches:** finish the query after each batch and pass bounded chunks downstream; requires idempotency.
- **Staging file export:** decouple DB speed from client download speed, trading off file and job-state management.

Never share a `ResultSet` across multiple threads or call `parallelStream()` over a JDBC iterator assuming thread safety. For parallel processing, copy data into independent objects, use bounded queues, and track completion clearly.

### Does Reactive Guarantee Non-Blocking?

No. `Flux` or `Publisher` is merely an abstraction. If the underlying driver uses blocking JDBC or buffers the full result, a reactive API does not magically make I/O non-blocking or cut memory. You can evaluate R2DBC or async drivers when genuinely required, while still managing transactions, cancellation, and backpressure.

## 13. Cancellation, Timeouts, and Mid-Stream Failures

A streaming query can abort because:

- The HTTP client cancels the download.
- `Writer` throws `IOException`.
- Database network connectivity drops.
- SQL query times out.
- The job expires, hits quota, or is canceled by the user.
- The worker shuts down mid-export.

You must manage both **query resources** and **output completeness**.

Mechanisms to consider:

| Mechanism | Purpose and limits |
| --- | --- |
| `try-with-resources` | Closes result set/statement/connection when leaving block; does not bound query duration |
| `Statement.setQueryTimeout` | Requests statement timeout per driver; not an end-to-end deadline |
| `Statement.cancel()` | Requests canceling an active statement; semantics depend on driver/DB |
| Deadline / job cancellation | Forces workflow shutdown per policy, closes resources, updates status |
| Bounded queue / backpressure | Prevents unbounded buffering when consumer lags |
| Staging file / atomic publish | Prevents exposing half-written files as complete outputs |

**Do not blindly close a connection currently used by another thread** without proper coordination. You may need cancellation APIs, cooperative interruption, and clear worker lifecycles.

If 100,000 CSV rows were already written before the DB connection dropped, rolling back the transaction does not erase those CSV bytes. A complete pipeline must:

1. Write output to a staging file/object.
2. Once the source finishes, flush/close output and verify integrity.
3. Only then publish the file and mark the job `READY`.
4. On failure, mark `FAILED`/`RETRYABLE` and clean up temporary artifacts per policy.

## 14. ORMs and Stream APIs Still Require Lifecycle Management

### JPA/Hibernate

Some APIs expose `Stream<Entity>` or `ScrollableResults`. Watch out for:

- Streams can keep JDBC cursors and sessions open.
- The persistence context can accumulate managed entities, growing heap even when the driver fetches in batches.
- Lazy loading inside loops can cause N+1 queries.
- Bulk queries/streams need fetch size, read-only/projections, and clear/detach policies.
- Close the stream/cursor before the transaction/session ends.

Example service structure with a framework-managed transaction stream:

~~~java
@Transactional(readOnly = true)
public void export() {
    try (Stream<OrderProjection> stream = repository.streamForExport()) {
        stream.forEach(this::writeOneRow);
    }
}
~~~

This illustrates **scope**, not standalone runnable code: you must define the repository, projection, writer exception handling, and consider `@Transactional` proxy/interceptor semantics.

### Spring JDBC

`JdbcTemplate` offers `RowCallbackHandler` for row-by-row processing:

~~~java
jdbcTemplate.query(
    "SELECT id, total_amount FROM orders WHERE tenant_id = ? ORDER BY id",
    rs -> {
        long id = rs.getLong("id");
        BigDecimal total = rs.getBigDecimal("total_amount");
        consume(id, total);
    },
    tenantId
);
~~~

This snippet assumes `jdbcTemplate`, `consume`, and `BigDecimal` exist. The callback keeps processing scoped to the query, yet **does not prove the driver enabled a server-side cursor**. Fetch size, transaction mode, and buffering still require verification.

**General rule:** whether using raw JDBC, Spring, or JPA, always know **who owns and closes the stream, how long the transaction lives, and how rows are fetched from the DB**.

## 15. Consistency Under Concurrent Writes

While streaming reads run, other transactions may insert, update, or delete rows. Guarantees differ:

- In PostgreSQL `READ COMMITTED`, a single `SELECT` sees a statement-level snapshot. Two separate queries can read two different states.
- PostgreSQL `REPEATABLE READ` provides a stable snapshot across queries in the same transaction per engine semantics.
- If a job uses keyset across short transactions, batches see different snapshots.
- If checkpoint keys or filter values can mutate, results may duplicate or skip rows.
- Read replicas can lag behind the primary and miss newly committed writes.

Two typical contracts exist:

**Point-in-time export:** all rows and values reflect one deterministic snapshot. Choose a controlled short snapshot transaction or materialized data.

**Live stream processing:** tolerate evolving state, using checkpoints, idempotency, and reconciliation, while disclosing consistency limits. Never label this an exact snapshot without supporting guarantees.

Especially for financial, inventory, or audit data, specify the effective export point in time, concurrent-write handling, and completeness requirements upfront.

## 16. Security, Access Control, and Load Controls

Exporting millions of records can expose massive volumes of data if queries or APIs lack access controls.

Controls to enforce:

1. Authenticate callers and authorize export permissions.
2. Resolve `tenant_id` from a trusted context; filter by tenant/permissions **directly in SQL**.
3. Select only needed columns, avoiding pulling unused sensitive fields.
4. Use bind parameters to prevent SQL injection.
5. Bound job counts, durations, concurrency, row counts, and output sizes per policy.
6. Set timeouts and cancellation to stop one user from exhausting the connection pool.
7. Manage temp files, expiring download URLs, cleanup, and audit trails.
8. When exporting user-supplied text to CSV, apply proper escaping and CSV formula injection defenses.
9. Never log sensitive filenames, tokens, exported contents, or PII into public metrics/logs.

Low-RAM streaming does not excuse skipping quotas, authorization, and connection limits.

## 17. Monitoring to Verify Resources Are Actually Released

| Metric group | Signals |
| --- | --- |
| Query | Time to first row, total duration, rows/sec, rows scanned/returned |
| Driver | Effective fetch size, fetch errors, query timeouts, cancellations |
| Connection pool | Active/idle/pending counts, wait times, timeouts |
| Transaction | Transaction duration, snapshot age, `idle in transaction` |
| Memory | Heap, GC, buffered rows, queue depth |
| Database | CPU, I/O, sort spills, temp files, vacuum lag |
| Output | Bytes written, consumer throughput, client disconnects |
| Job | READY/FAILED counts, total completed rows, checksums, and cleanup |

Warning signs to investigate:

- Active connections fail to drop after exports finish.
- Sessions linger `idle in transaction`.
- Heap grows with scanned rows despite avoiding a `List`.
- Canceled jobs leave SQL running in the DB.
- Staging files accumulate uncleaned after errors.
- ORM persistence context retains hundreds of thousands of managed entities.
- Normal API p99 degrades whenever an export job runs.

When tuning, measure impact on **other workloads sharing the database**, not just export speed in isolation.

## 18. Testing Procedures and Self-Check

### Practical Tests

**Scenario A — Bounded memory.** Compare `findAll()` against JDBC streaming as row counts scale from 100,000 to 1,000,000. Record peak heap, GC, duration, and active connections.

**Scenario B — Fetch size.** Test 0, 100, 500, and 5,000 with your actual driver. Measure time to first row, total time, and buffering. Verify whether the driver actually uses server-side cursors.

**Scenario C — Slow consumer.** Throttle the sink to write slowly per second. Inspect transaction duration, pool wait, queue depth, and cancellation.

**Scenario D — Mid-stream error.** Make `Writer` throw `IOException` after 10,000 rows; verify the connection returns to the pool, transaction terminates, and partial files are not published.

**Scenario E — Concurrent writes.** While an export runs, have other transactions insert, update, and delete. Compare a snapshot transaction against a multi-transaction keyset job.

**Scenario F — Mixed load.** Run several exports concurrently with order-creation APIs. Measure p95/p99 for both, pool saturation, and DB resource usage.

### Self-Check Questions

**Question 1.** Why is iterating over a `List` of two million objects one-by-one not DB streaming?

**Answer:** Because all data was already materialized and held in RAM before the loop began. To save memory, reduce JDBC/ORM buffering and process within query scope or bounded batches.

**Question 2.** Does `setFetchSize(500)` mean the query returns only 500 rows?

**Answer:** No. It is a hint for how many rows the driver fetches per batch, not a substitute for `LIMIT`.

**Question 3.** Why can't you return a `ResultSet` after closing the `Connection`?

**Answer:** A `ResultSet` normally depends on its underlying connection and statement to keep fetching data. Once closed, it is no longer valid for reading.

**Question 4.** An export writes directly to a very slow HTTP client. What is the risk to the database?

**Answer:** Connection, cursor, and transaction stay pinned at the client's speed, exhausting pools and pressuring MVCC. Decouple file-generation jobs from client downloads.

**Question 5.** Why doesn't keyset `id > last_id` across separate transactions guarantee a point-in-time snapshot?

**Answer:** Each batch can observe a different state; late-committing rows or updates/deletes can shift visibility. Point-in-time consistency requires snapshots or versioned data.

**Question 6.** When `Writer` fails after 100,000 rows, does database rollback erase the written CSV?

**Answer:** No. Manage staging files/HTTP responses and job states separately. Database transactions do not roll back external side effects.

### Extension Exercises

- Implement a JDBC CSV export using `setFetchSize` and `try-with-resources`, injecting a `Writer` failure to test cleanup.
- Design a 1,000-row/batch keyset job with checkpoints, concurrency limits, and idempotent consumers.
- Compare snapshot exports with live exports; write clear data contracts for each.
- Test a large ORM stream and observe managed entity counts, N+1 queries, heap, and transaction duration.
- Design a tenant-scoped export API with auditing, quotas, file TTLs, and access control.

**Conclusion:** Streaming reads involve far more than "reading row by row." Sound design unifies **query paths and indexes, driver fetch behavior, `ResultSet`/`Statement`/`Connection` lifecycles, transactions/snapshots, consumer throughput, backpressure, cancellation, and output completeness**. Streaming is genuinely valuable only when it saves memory without compromising correctness, security, or the database's ability to serve other queries.
