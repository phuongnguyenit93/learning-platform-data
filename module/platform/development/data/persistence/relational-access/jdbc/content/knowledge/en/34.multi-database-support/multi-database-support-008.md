# Comparing fetchSize, Batching, and Multiple Results Across DBMSs in JDBC

## 1. Why does the same JDBC code behave differently?

A Java application can use the exact same `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` interfaces across multiple relational database management systems. JDBC establishes a **common programming contract**, yet it does not make all drivers, wire protocols, SQL optimizers, and cursor engines identical.

Three areas prone to divergence when switching databases or upgrading JDBC drivers are:

1. **`fetchSize`:** hints to the driver how many rows to retrieve per round-trip; wire streaming, JVM buffering, and server-side cursors are not fully standardized.
2. **Batching:** `addBatch()`/`executeBatch()` may be rewritten into multi-row commands, stop on error, or continue on error depending on the driver; the update-counts array is not proof that changes committed.
3. **Multiple results:** a single `execute()` call can yield a `ResultSet`, an update count, or a sequence of multiple results, yet stored procedure syntax, result counts, return order, and the ability to keep multiple `ResultSet`s open simultaneously vary by DBMS.

For example, the snippet:

```java
ps.setFetchSize(200);
try (ResultSet rs = ps.executeQuery()) {
    while (rs.next()) {
        consume(rs);
    }
}
```

**does not guarantee** every driver fetches exactly 200 rows per network round-trip. Likewise:

```java
int[] counts = ps.executeBatch();
```

does not guarantee the driver sends each element as an individual statement, and a `1` inside `counts` does not prove the transaction committed.

This lesson belongs to the **Multi-Database Support** chapter of the **JDBC** module: mastering drivers, `DataSource`, `PreparedStatement`, `ResultSet`, parameterized SQL, CRUD, connections, transactions, batching, error handling, and performance using standard Java APIs. The objective is not memorizing one "trick" per DB, but **designing reproducible probes against real DB–driver–pool combinations** to distinguish JDBC guarantees from vendor-specific behavior.

After this lesson, you will be able to build a support matrix, write probes for fetch size, batching, and multiple results, verify transaction outcomes on a fresh connection, select safe fallbacks, and construct a multi-DBMS test suite.

## 2. Three contract layers to separate

When evaluating a JDBC feature, separate:

| Layer | Governs / Affects | Examples |
|---|---|---|
| **JDBC API** | Method signatures, parameters, constants, exceptions, and baseline contract | `Statement.setFetchSize(int)`, `BatchUpdateException`, `getMoreResults()` |
| **JDBC driver + config** | Optimizations, wire protocol, buffering modes, feature support | Cursor streaming, batch rewriting, stored procedure handling |
| **Database + schema + workload** | Transactions, constraints, optimizer, procedure syntax, server resources | Commit/rollback, indexes, locks, row counts, mixed result types |

A question like "Does `setFetchSize(500)` reduce RAM?" cannot be answered from standard API docs alone. You must know the driver, version, `autoCommit` mode, `ResultSet` type, SQL query, row count/width, and how the driver consumes wire data.

Similarly, "Is a batch atomic?" is answered by **transaction boundaries** and DBMS statement handling, not by the method being named `executeBatch`.

### 2.1. Three independent test goals

| Goal | Primary Question | Measurement / Verification |
|---|---|---|
| **Usability** | Does the driver accept the API and return accurate results? | Metadata + execution on a real DB |
| **Semantics** | On errors, continuation, rollback, or multiple results, what actually happens? | Fixtures, counts, post-transaction queries, cursor state checks |
| **Performance / resources** | Are memory, latency, round-trips, pool slots, and DB cursors acceptable? | Benchmarks on representative data; JVM/pool/DB metrics |

Never infer "true streaming" or "no leaked transactions" simply because code ran without throwing an exception.

## 3. Profile the environment before testing

Feature behavior depends on the **specific combination**. Any test report should record at least:

- DB product and version: e.g., PostgreSQL, MySQL, SQL Server, Oracle, or another DBMS.
- JDBC driver name/version and the Java/JDBC API version used by the application.
- Whether `DataSource` is direct or wrapped by a connection pool, plus relevant driver/pool properties.
- Settings for `autoCommit`, isolation, holdability, and `ResultSet` type.
- SQL dialect, schema/constraints, transaction engine, and dataset size.
- Whether batch rewriting, server cursors, or prepared-statement caches are enabled.
- Concurrency level, network topology, TLS, timeouts, and JVM/DB resource limits.

Never record URLs containing credentials or passwords in reports.

### 3.1. Probing DatabaseMetaData with standard JDBC

`DatabaseMetaData` exposes capabilities advertised by the driver:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;

public final class JdbcCapabilityReport {
    private JdbcCapabilityReport() {}

    public record Capabilities(
            String databaseName,
            String databaseVersion,
            String driverName,
            String driverVersion,
            boolean batchUpdates,
            boolean multipleResultSets,
            boolean multipleOpenResults,
            boolean forwardOnlyReadOnly
    ) {}

    public static Capabilities inspect(DataSource dataSource)
            throws SQLException {
        Objects.requireNonNull(dataSource, "dataSource");

        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData md = connection.getMetaData();

            return new Capabilities(
                    md.getDatabaseProductName(),
                    md.getDatabaseProductVersion(),
                    md.getDriverName(),
                    md.getDriverVersion(),
                    md.supportsBatchUpdates(),
                    md.supportsMultipleResultSets(),
                    md.supportsMultipleOpenResults(),
                    md.supportsResultSetConcurrency(
                            ResultSet.TYPE_FORWARD_ONLY,
                            ResultSet.CONCUR_READ_ONLY)
            );
        }
    }
}
```

Example usage:

```java
JdbcCapabilityReport.Capabilities capabilities =
        JdbcCapabilityReport.inspect(configuredDataSource);

System.out.println(capabilities);
```

`configuredDataSource` is an application-configured object, not a built-in JDBC variable.

Three notable metadata methods:

- `supportsBatchUpdates()`: driver claims support for batch updates.
- `supportsMultipleResultSets()`: driver claims a single execution can return multiple `ResultSet`s when the statement/DB supports it.
- `supportsMultipleOpenResults()`: driver claims multiple `ResultSet`s from **the same statement** can remain open simultaneously.

Multiple result sets and multiple **open** results differ: you may be able to iterate results sequentially without being permitted to keep all of them open at once.

**Metadata is a starting point, not complete verification.** Drivers may impose restrictions based on SQL form, stored procedures, DB privileges, or connection settings. Nor does `DatabaseMetaData` expose any universal flag guaranteeing "`setFetchSize` uses a server cursor without buffering everything." Live probes are therefore essential.

## 4. fetchSize: a JDBC hint and its contract limits

### 4.1. Standard behavior

`Statement.setFetchSize(int rows)` and `ResultSet.setFetchSize(int rows)` provide a **hint** for how many rows the driver should fetch when more data is needed. You can inspect the configured value via `getFetchSize()`. The unit is **number of rows**, not bytes, milliseconds, or round-trips.

```java
PreparedStatement ps = connection.prepareStatement(
        sql,
        ResultSet.TYPE_FORWARD_ONLY,
        ResultSet.CONCUR_READ_ONLY
);

ps.setFetchSize(250);
int reported = ps.getFetchSize();
```

Key points:

- `0` generally tells the driver to use its default fetch-size behavior per the API contract.
- A **positive** value requests/hints a specific batch fetch size; the driver remains free to optimize differently.
- Never treat negative values as portable JDBC configuration. Some drivers have **proprietary tricks with special values**, which are not part of the shared contract.
- `getFetchSize() == 250` only proves the property reads back as 250—**not** that the network transfers chunks of 250 rows or that heap holds at most 250 rows.
- `TYPE_FORWARD_ONLY` selects a one-way cursor and **does not automatically enable streaming**.
- `setMaxRows(250)` **caps the total returned row count** and does not replace `setFetchSize(250)`.

### 4.2. What does fetchSize actually change?

```text
Application             JDBC driver              Database
    |                         |                       |
    | executeQuery()          | SQL / protocol        |
    |------------------------>|---------------------->|
    |                         |                       |
    | ResultSet               | buffer/cursor?        |
    |<------------------------|<----------------------|
    |                         |                       |
    | next()                  |                       |
    |------------------------>| fetch more if needed? |
    |                         |---------------------->|
    | row                     |<----------------------|
    |<------------------------|                       |
    |                         |                       |
    | ...                     | ...                   |
```

The question marks in the diagram are deliberate: whether the driver fetches **in batches**, uses a **server-side cursor**, or **buffers nearly everything upfront** varies.

| Developer Expectation | Reality to Verify |
|---|---|
| `setFetchSize(100)` means always 100 rows per round-trip | The hint may be interpreted differently or ignored |
| Reading one row downloads only one row | The driver may prefetch many rows |
| Smaller fetch size is always faster | Can increase network round-trips and total latency |
| Larger fetch size is always faster | Can spike heap usage, GC pressure, and buffered data |
| Iterating with `while(rs.next())` implies streaming | The driver may have buffered the entire result already |
| Closing `ResultSet` frees all resources instantly | Cleanup, cursors, and sockets depend on driver and DB |

### 4.3. Common driver-specific differences

Use this table to **identify what to test**, not as a promise for every version:

| DBMS / Driver | Points to Check |
|---|---|
| **PostgreSQL / pgJDBC** | Server-cursor fetching usually requires `autoCommit=false`, positive fetch size, and a forward-only result; certain SQL/cursor forms have specific limits |
| **MySQL / Connector/J** | Fetch/cursor behavior depends on properties like `useCursorFetch` and server-side prepared statements in that version; legacy streaming modes use proprietary sentinel values that are non-portable |
| **Microsoft SQL Server / JDBC Driver** | Result buffering, `responseBuffering`/cursor modes, and fetch size govern memory cost; check behavior for your exact result-set type and driver |
| **Oracle / Oracle JDBC** | Row prefetch/fetch size interacts with the driver's prefetch mechanism; measure round-trips, row widths, and memory per version |
| **H2 / in-memory databases** | Useful for logic tests, but not representative of cursors, wire traffic, and transactions in other production DBs |

Vendor-specific property names can change semantics, defaults, or activation rules across versions. Never copy one DB's connection properties blindly onto another DB. In production documentation, always record the **exact driver version and verified property documentation**.

## 5. Probing fetchSize with a controlled scan

### 5.1. Sample table and SQL

Assume a table containing many rows:

```sql
CREATE TABLE reading_samples (
    sample_id BIGINT PRIMARY KEY,
    category  VARCHAR(20) NOT NULL,
    payload   VARCHAR(300) NOT NULL
);
```

Test setup must populate sufficient rows: e.g., 100, 10,000, and 500,000 rows with representative `payload` lengths. Never draw conclusions about streaming from a 10-row table. Data-generation syntax varies by DB, so fixtures should seed data per DBMS or use transactional prepared batches.

Query SQL:

```sql
SELECT sample_id, category, payload
FROM reading_samples
WHERE sample_id > ?
ORDER BY sample_id
```

`ORDER BY sample_id` lets you compare checksums and row counts across runs. Avoid `SELECT *` if the schema contains unneeded BLOB/CLOB columns.

### 5.2. Java 17+: separating connection lifecycle from the scan

A clean probe accepts an open `Connection` owned by the caller without committing or rolling it back itself:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.concurrent.TimeUnit;

public final class FetchSizeProbe {
    public record Result(
            long rows,
            long checksum,
            int requestedFetchSize,
            int reportedFetchSize,
            long elapsedMillis
    ) {}

    private static final String SQL = """
            SELECT sample_id, category, payload
            FROM reading_samples
            WHERE sample_id > ?
            ORDER BY sample_id
            """;

    private FetchSizeProbe() {}

    public static Result scan(
            Connection connection,
            long afterId,
            int fetchSize
    ) throws SQLException {
        if (fetchSize < 0) {
            throw new IllegalArgumentException(
                    "fetchSize must be >= 0");
        }

        long started = System.nanoTime();
        long rows = 0;
        long checksum = 0;
        int reported;

        try (PreparedStatement ps = connection.prepareStatement(
                SQL,
                ResultSet.TYPE_FORWARD_ONLY,
                ResultSet.CONCUR_READ_ONLY)) {
            ps.setFetchSize(fetchSize);
            reported = ps.getFetchSize();
            ps.setLong(1, afterId);

            try (ResultSet rs = ps.executeQuery()) {
                while (rs.next()) {
                    long id = rs.getLong("sample_id");
                    String category = rs.getString("category");
                    String payload = rs.getString("payload");

                    if (rs.wasNull() || category == null
                            || payload == null) {
                        throw new SQLException(
                                "Invalid fixture data");
                    }

                    // Consume columns so timing is meaningful;
                    // do not collect the entire ResultSet into a List.
                    checksum = checksum * 31 + id;
                    checksum = checksum * 31 + category.hashCode();
                    checksum = checksum * 31 + payload.hashCode();
                    rows++;
                }
            }
        }

        long millis = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - started);

        return new Result(
                rows,
                checksum,
                fetchSize,
                reported,
                millis);
    }
}
```

`scan` measures statement creation, execution, iteration, light mapping, and closing statement/result set; it **excludes** `getConnection()` and `commit()` since the caller owns them. State that boundary clearly in reports.

In this example, `rs.wasNull()` applies to the preceding `getString("payload")` call; `sample_id` is a non-null primary key per schema. If probing another nullable column, check `wasNull()` immediately after its own getter.

### 5.3. Running under the right connection mode

To test whether a driver uses a server-side cursor inside a transaction, run the probe within a test-owned transaction:

```java
try (Connection connection = dataSource.getConnection()) {
    // Test must own the connection and transaction.
    if (!connection.getAutoCommit()) {
        throw new SQLException(
                "Fixture requires initial autoCommit=true");
    }

    connection.setAutoCommit(false);
    try {
        FetchSizeProbe.Result result =
                FetchSizeProbe.scan(connection, 0L, 200);

        // ResultSet/PreparedStatement already closed before commit.
        connection.commit();
        System.out.println(result);
    } catch (SQLException | RuntimeException | Error failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
        throw failure;
    }
}
```

This assumes `dataSource` is configured for testing. If a connection pool defaults to `autoCommit=false` or a transaction manager controls connections, adapt to the framework/pool's transaction owner instead.

**Never commit mid-way while `ResultSet` is still being read** if the driver relies on the transaction to hold a cursor open. After commit, cursors may close depending on holdability; never depend on cursor survival across commits unless tested.

### 5.4. Scenarios to measure

| Setting | Row Count | Question |
|---|---:|---|
| Fetch size 0 (default) | 100 / 10,000 / 500,000 | How does the driver buffer/fetch rows by default? |
| Fetch size 50 | Same dataset | Do latency, round-trips, and heap change? |
| Fetch size 200 | Same dataset | What is the network vs. RAM trade-off? |
| Fetch size 1,000 | Same dataset | Do wide rows increase GC or peak heap? |
| Auto-commit on | Same dataset | Does cursor/fetch behavior change? |
| Auto-commit off | Same dataset | Does it enable server cursors or extend transaction duration? |
| Scrollable ResultSet | Same dataset if supported | Does the driver buffer more than forward-only? |
| Stop after 10 rows | Very large dataset | How much data did the driver download before stopping? |
| Slow consumer | Large dataset | How long is the connection/cursor held in the pool? |

A 500,000-row test measuring only `executeQuery()` time is misleading; many drivers perform ongoing I/O inside `ResultSet.next()`. Measure consumer loop duration, connection hold time, peak heap, and DB load.

**Never measure 3 ms on H2 and assume MySQL, SQL Server, or PostgreSQL will also take 3 ms.**

## 6. JDBC batching: shared contract and what not to assume

### 6.1. Basic API sequence

```java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE reading_samples SET category = ? WHERE sample_id = ?")) {
    for (Change item : changes) {
        ps.setString(1, item.category());
        ps.setLong(2, item.id());
        ps.addBatch();
    }

    int[] counts = ps.executeBatch();
}
```

`Change` and `changes` are application-defined models/lists. `Connection` is open and owned by the caller.

What JDBC provides:

- `addBatch()` queues a statement/parameter set for later execution.
- `executeBatch()` submits the batch and returns an array of update counts if successful; on SQL error, the driver may throw `BatchUpdateException`.
- `Statement.SUCCESS_NO_INFO` (`-2`) means the command succeeded, but the affected row count is unknown.
- `Statement.EXECUTE_FAILED` (`-3`) means the command failed.
- `clearBatch()` clears **queued, unexecuted commands** on the current statement; it does not roll back already executed DB operations.
- `executeLargeBatch()` and `getLargeUpdateCounts()` support `long` counts when needed and supported by the driver.

Do not batch regular `SELECT` statements expecting a list of `ResultSet`s—batch APIs are meant for update statements or commands returning update counts under the JDBC contract; queries returning result sets in batches may be rejected.

### 6.2. Stop-on-error vs. continue-on-error

Suppose a batch contains four inserts:

```text
index:     0       1       2          3
item:      A       B       B(error)   C
```

A driver stopping on error may report:

```text
BatchUpdateException.getUpdateCounts() == [1, 1]
```

A driver continuing past errors may report:

```text
BatchUpdateException.getUpdateCounts() == [1, 1, -3, 1]
```

However, if the DB marks the transaction aborted after the constraint violation, subsequent statements may also be rejected. If the driver rewrites multiple inserts into one SQL statement, the counts array may reflect different granularity. **Never hardcode the shape of the counts array across drivers.**

| Count | Constant | Proper Interpretation |
|---:|---|---|
| `0` | None | Command ran and affected 0 rows; not necessarily an error |
| Positive integer | None | Driver reports affected row count; does not prove commit |
| `-2` | `SUCCESS_NO_INFO` | Driver reports success without an exact row count |
| `-3` | `EXECUTE_FAILED` | Driver reports that element failed |
| Missing from array | None | Insufficient information to conclude the commit status of that input |

Relying solely on the counts array to retry "unreported" items is dangerous when failures occur near network/commit boundaries and execution state is ambiguous.

### 6.3. A batch does not automatically create an atomic transaction

| Setting | What Must Be Checked |
|---|---|
| `autoCommit=true` | Partial changes may commit; how the driver groups statements affects outcomes |
| `autoCommit=false` + successful rollback | Transaction changes undo if the DB/table supports transactions |
| `autoCommit=false` + successful commit | Changes commit according to transaction outcome |
| Connection error during commit | Client may not know whether the DB committed |
| Transaction containing multiple batches | All batches share the transaction if on the same `Connection` before commit |

**Atomicity belongs to the DB transaction**, not to the method name `executeBatch()`. One batch can contain many statements, and one transaction can contain multiple batches; boundaries must be designed explicitly.

## 7. Driver-specific batch optimizations

Behind the same `PreparedStatement.executeBatch()`, a driver may:

- Send each parameter set as separate commands.
- Send a wire protocol batch reducing round-trips.
- Collapse multiple `INSERT ... VALUES (?, ?)` into one `INSERT ... VALUES (...), (...)`.
- Split large batches into chunks due to server, parameter-count, or packet-size limits.
- Use server-side prepared execution or client-side emulation depending on configuration.
- Return generated keys and update counts at varying levels of detail.

Common driver properties:

| Driver | Configuration Point to Inspect |
|---|---|
| PostgreSQL JDBC | `reWriteBatchedInserts` can change how eligible INSERTs are optimized |
| MySQL Connector/J | `rewriteBatchedStatements` can change how the driver packs/rewrites batches |
| SQL Server JDBC | Check driver batching capabilities and how the server handles statements/update counts |
| Oracle JDBC | Check batching mode, round-trips, and limits per driver version |
| Other drivers | Consult exact JDBC driver docs and test empirically instead of copying properties from another DB |

These properties are **not standard JDBC APIs**; use them only where supported by the exact driver and version. Rewriting may apply only to certain SQL shapes; never assume `UPDATE`, `MERGE`, or stored procedures are rewritten like `INSERT`.

### 7.1. Do not collapse throughput and correctness into one metric

When comparing rewrite on vs. off, record:

- Total items in the batch, payload size, and number of `executeBatch()` calls.
- Items actually **committed by the DB**, not just driver-reported counts.
- Rollback counts, constraint-violation rates, and error recovery behavior.
- Generated-key mapping if required by the domain.
- SQLState/vendor codes, connection errors, and retry duration.
- Throughput, p95/p99 latency, and connection hold time in the pool.

A setting that is faster on the happy path but obscures which item failed during dirty imports may be the wrong trade-off.

## 8. Java example: running a batch with clear transaction boundaries

The code below handles an **all-or-nothing** single-table batch inside a transaction. In applications using a framework transaction manager, integrate with that owner instead of starting a separate local transaction.

```java
import javax.sql.DataSource;
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;
import java.util.Objects;

public final class CategoryBatchWriter {
    public record Change(long id, String category) {}

    private static final String SQL = """
            UPDATE reading_samples
            SET category = ?
            WHERE sample_id = ?
            """;

    private final DataSource dataSource;

    public CategoryBatchWriter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public int[] updateAtomically(List<Change> changes)
            throws SQLException {
        Objects.requireNonNull(changes, "changes");

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException(
                        "Example requires a fresh Connection with autoCommit=true");
            }

            connection.setAutoCommit(false);

            try {
                int[] counts;

                try (PreparedStatement ps =
                             connection.prepareStatement(SQL)) {
                    for (Change change : changes) {
                        ps.setString(1, change.category());
                        ps.setLong(2, change.id());
                        ps.addBatch();
                    }

                    try {
                        counts = ps.executeBatch();
                    } catch (BatchUpdateException batchFailure) {
                        // Counts are execution diagnostics only;
                        // never treat them as committed data.
                        int[] reported = batchFailure.getUpdateCounts();
                        // reportDiagnostic(reported, batchFailure);
                        throw batchFailure;
                    }
                }

                connection.commit();
                return counts;
            } catch (SQLException | RuntimeException | Error failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }

            // try-with-resources closes/returns Connection to the pool.
            // Restoring state or evicting broken pooled Connections
            // must follow the pool's policy.
        }
    }
}
```

Usage notes:

1. `PreparedStatement` is created and closed **inside** the transaction; the same `Connection` executes the batch and commits.
2. When the batch fails, the code attempts rollback. If rollback also fails, preserve the original exception and treat the connection outcome as ambiguous.
3. Even after `commit()` throws `SQLException`, attempting rollback **does not prove** the server failed to commit. Critical writes require idempotency and reconciliation.
4. Even after a successful `commit()`, `counts` may still contain `SUCCESS_NO_INFO` or `0`, which must be interpreted per business rules.
5. This example relies on the `DataSource`/pool resetting returned connections cleanly on close. If managing connections manually, reset state properly **without turning auto-commit back on while a transaction remains unresolved**.
6. When benchmarking, include commit and cleanup time, not just `executeBatch()`.

For a batch containing a constraint violation, verify the post-rollback state using a **fresh connection**, never by inferring from `getUpdateCounts().length`.

## 9. Designing multi-DBMS batch tests

### 9.1. Fixture guaranteed to fail mid-batch

Create a dedicated test table:

```sql
CREATE TABLE jdbc_batch_probe (
    probe_id BIGINT PRIMARY KEY,
    value_text VARCHAR(60) NOT NULL
);
```

Queue four items in order:

```text
index   probe_id      value_text
0       base + 1      first
1       base + 2      second
2       base + 2      duplicate   <-- PRIMARY KEY violation
3       base + 3      last
```

Using `PreparedStatement` with `INSERT INTO jdbc_batch_probe (probe_id, value_text) VALUES (?, ?)`, run two scenarios.

**A. Explicit transaction:**

- Call `setAutoCommit(false)` before executing.
- Record `BatchUpdateException`, counts, SQLState, and vendor code.
- Roll back and close the writing connection.
- Query the IDs on a **new connection**, verifying the test ID range has **no new rows**.
- Do not hardcode assertions expecting `[1,1]` or `[1,1,-3,1]` across all drivers.

**B. Default auto-commit:**

- Configure and confirm `autoCommit=true`.
- Record counts if any; close the writing connection.
- Query the ID range from a new connection to see which rows actually persisted.
- Never force all drivers to commit the first two rows; record actual results per driver/DB pair.
- Clean up test data in isolated fixtures; never share IDs across parallel tests.

### 9.2. Batch error and behavior matrix

| Scenario | What to Verify |
|---|---|
| All items valid | Exact expected rows committed; count style may vary |
| Constraint violation first | Do not assume later items were tried; roll back and inspect DB |
| Constraint violation in middle | Record stop/continue behavior, rollback, and final DB state |
| Constraint violation last | Do not assume earlier items committed under manual tx |
| `SUCCESS_NO_INFO` | Never add `-2` into affected row totals |
| `UPDATE` affecting 0 rows | Depending on domain, 0 may be valid SQL yet fail a business check |
| Driver rewrite on/off | Compare counts, generated keys, persisted data, and throughput |
| Large batch | Test memory, packet/parameter limits, and chunking |
| Deadlock/serialization failure | Transaction rolls back and retries per policy |
| Disconnect around commit | Do not assume rollback succeeded; reconcile via idempotency |
| Generated keys | Verify ordering and completeness with the real driver |
| Multiple batches in one tx | Failure in a later batch must roll back earlier work too |
| Pool enabled/disabled | No leaked auto-commit or transaction state on return |
| Unsupported feature | Clear fallback or unsupported report; never silently skip tests |

**Never use H2 as sole proof** of batch rewriting or partial-commit behavior for another production DB. Unit tests validate count-classification logic, while integration tests verify real driver, transaction, and constraint behavior.

## 10. What does "multiple results" mean in JDBC?

In JDBC, a command executed via `Statement.execute(...)` or `CallableStatement.execute()` can return:

- A `ResultSet`.
- An **update count**: number of rows affected by an update operation as reported by the driver.
- **Multiple sequential results**, consisting of `ResultSet`s and/or update counts, when supported by the database and driver.

Do not confuse this with:

1. **Multiple rows in one `ResultSet`**: that is still *one* result set.
2. **Multiple independent SQL statements invoked sequentially from Java**: those are separate executions, not multiple results from one execution.
3. **A batch**: `executeBatch()` returns update counts per batch element, not the multiple-results iteration API.
4. **Multiple DB connections**: completely unrelated to result sets within a single statement.

Stored procedures are the classic source of multiple results. Some DBs can also return multiple results from a single multi-statement string or batch script; syntax, configuration enabling multi-statements, and support vary.

**Never enable multi-statement execution on user-supplied SQL strings** just to produce multiple results. Allowing arbitrary chained SQL statements widens SQL injection exposure; when business logic needs multiple operations, use structured APIs, explicit transactions, or controlled server-side procedures.

## 11. State machine for iterating interleaved ResultSets and update counts

### 11.1. Standard methods

| API | Meaning |
|---|---|
| `statement.execute(...)` / `call.execute()` | Executes; returns `true` if the **first result** is a `ResultSet` |
| `statement.getResultSet()` | Retrieves the current `ResultSet` when the current result is a ResultSet |
| `statement.getUpdateCount()` | Retrieves the current count when the current result is an update count; `-1` if none |
| `statement.getMoreResults()` | Advances to the next result; returns `true` if the next result is a `ResultSet` |
| `statement.getMoreResults(int current)` | Controls whether the previous `ResultSet` is closed or kept open, if supported |
| `statement.getLargeUpdateCount()` | `long` variant for large update counts, if supported by driver |

**Common pitfall:** assuming `getMoreResults() == false` means no more results exist. It can also mean **the next result is an update count**, requiring `getUpdateCount()` to tell the difference.

### 11.2. Proper loop pattern

```text
hasResultSet = execute()

while (true):
    if hasResultSet:
        read and close the current ResultSet
    else:
        updateCount = getUpdateCount()
        if updateCount == -1:
            break  // no more results
        handle updateCount

    hasResultSet = getMoreResults()
```

The **termination condition** is `hasResultSet == false` **and** `getUpdateCount() == -1` at the current step after advancing per driver contract.

Writing `while (statement.getMoreResults())` skips update counts and can even miss `ResultSet`s that appear **after an update count**.

### 11.3. Java: reading mixed results by type

This example calls a procedure pre-created in the test database, assuming one IN parameter and multiple mixed results. Procedure **creation** syntax is SQL dialect-specific; JDBC invocation syntax must also be verified per driver.

```java
import java.sql.CallableStatement;
import java.sql.Connection;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

public final class MultiResultReader {
    public record Report(int resultSets, int updateResults,
                         long rowsRead) {}

    private MultiResultReader() {}

    /**
     * Connection belongs to caller; do not commit/close Connection.
     * Procedure report_for_category must exist in the test DB.
     */
    public static Report callReport(
            Connection connection, String category
    ) throws SQLException {
        int resultSets = 0;
        int updateResults = 0;
        long rowsRead = 0;

        try (CallableStatement call = connection.prepareCall(
                "{call report_for_category(?)}")) {
            call.setString(1, category);
            boolean hasResultSet = call.execute();

            while (true) {
                if (hasResultSet) {
                    try (ResultSet rs = call.getResultSet()) {
                        if (rs == null) {
                            throw new SQLException(
                                    "Driver reported ResultSet but returned null");
                        }

                        ResultSetMetaData md = rs.getMetaData();
                        int columns = md.getColumnCount();
                        resultSets++;

                        while (rs.next()) {
                            // Read every column in this diagnostic probe;
                            // never log raw values.
                            for (int i = 1; i <= columns; i++) {
                                rs.getObject(i);
                            }
                            rowsRead++;
                        }
                    }
                } else {
                    int count = call.getUpdateCount();

                    if (count == -1) {
                        break; // No more result sets or update counts.
                    }

                    updateResults++;
                    // Record count as diagnostic event; do not infer commit.
                }

                // false may mean the next result is an update count;
                // loop must check getUpdateCount().
                hasResultSet = call.getMoreResults();
            }
        }

        return new Report(resultSets, updateResults, rowsRead);
    }
}
```

**Key points in this example:**

- `CallableStatement` and every `ResultSet` are closed; no result set escapes the live `Connection` scope.
- Using zero-arg `getMoreResults()` normally closes the previous result when advancing. Here, each `ResultSet` is also closed explicitly via `try-with-resources`.
- `ResultSetMetaData` handles result sets with varying column counts. In production, use dedicated mappers per shape, validate column names/types, and avoid unnecessary `getObject()` on large BLOBs.
- `getUpdateCount()` returns `-1` when no current update count exists. An update count of `0` **is still a valid result**, not an end-of-results signal.
- `getMoreResults()` can return `false` between two result sets when an update count sits between them.
- Procedures can emit **varying result shapes** depending on internal branching, server, or driver; never impose one hardcoded shape across PostgreSQL, MySQL, SQL Server, and Oracle.
- `rowsRead` is total rows iterated across `ResultSet`s; it is **not** rows modified by UPDATE/INSERT and does not prove transaction commit.

If a procedure has **OUT parameters**, register them via `registerOutParameter(...)` per DB syntax/mapping. On drivers requiring all result sets and update counts to be consumed before reading OUT parameters, follow that order strictly; never assume OUT parameters are readable immediately after `execute()`.

## 12. getMoreResults(int): closing vs. keeping earlier results

JDBC defines three constants:

- `Statement.CLOSE_CURRENT_RESULT`: closes the current `ResultSet` when advancing.
- `Statement.KEEP_CURRENT_RESULT`: attempts to keep the current `ResultSet` open.
- `Statement.CLOSE_ALL_RESULTS`: closes all previously opened `ResultSet`s.

Form:

```java
boolean another = statement.getMoreResults(
        Statement.CLOSE_CURRENT_RESULT);
```

Use this to specify closing policy explicitly, though drivers may throw `SQLFeatureNotSupportedException` if that overload or mode is unsupported. Check `DatabaseMetaData.supportsMultipleOpenResults()` before designing logic requiring `KEEP_CURRENT_RESULT`, and verify experimentally.

**Portable recommendation:** finish reading and close each `ResultSet` **before** calling `getMoreResults()`. Keeping multiple `ResultSet`s open simultaneously forces extra driver/server buffering or multiple open cursors; do so only when truly necessary and tested on the target DB.

### 12.1. Update counts are not ResultSet row counts

`getUpdateCount() == 3` indicates the driver reported a DML operation affected three rows per its semantics; it does not mean `getResultSet()` has three rows. When a stored procedure both updates a table and returns a result set, record and verify **both kinds of output separately**.

### 12.2. A DBMS may omit internal procedure update counts

Some DBMSs or procedures suppress update counts for internal statements, or drivers filter them. For example, SQL Server procedures commonly use `SET NOCOUNT ON`, affecting internal row counts. Never write a portable assertion requiring "the procedure must emit exactly 2 update counts followed by 1 ResultSet."

In production, first define each DB procedure's **result contract**, then write matching adapters/mappers. If an application expects three ordered result sets while a driver supports only one shape, redesign the API (e.g., separate queries or suitable OUT parameters) instead of swallowing results.

## 13. Multi-result test scenarios across drivers

The test suite can share the Java state-machine traversal code while using **per-dialect fixtures**.

| Case | Target Verification |
|---|---|
| Procedure returning one `ResultSet` | `execute() == true` and rows are readable |
| Procedure returning an update count | `execute()` may be `false`, `getUpdateCount() >= 0` |
| `ResultSet` followed by update count | Consume `ResultSet`, then observe count |
| Update count followed by `ResultSet` | `getMoreResults() == true` after count |
| Two consecutive `ResultSet`s | Iterate sequentially with no leaked cursors |
| Update count of 0 | Loop does not terminate prematurely |
| No results | `getUpdateCount() == -1` and no remaining result sets |
| With OUT parameters | Read per driver contract after processing results |
| `KEEP_CURRENT_RESULT` | If supported, keep two `ResultSet`s open; else fall back to closing first |
| Procedure fails mid-results | Preserve exception chain, close resources, roll back via owner |
| Procedure only runs SELECT | Never assume DBs support raw multi-statement text |
| Procedure alters output shape | Mapper detects metadata mismatch instead of misreading columns |
| Mid-stream commit | Verify holdability/cursors; never rely on implicit defaults |
| Pool connection reuse | No leftover `ResultSet` or session state from prior request |

Never test `SELECT 1; SELECT 2` and treat it as a portable multi-result test: sending multiple statements in one SQL string may be rejected, require unsafe driver flags, or behave differently from stored procedures.

## 14. Combining all three features: where hidden differences surface

Suppose an application invokes a stored procedure yielding multiple `ResultSet`s—each with hundreds of thousands of rows—and then executes a summary batch write.

Questions to answer:

1. How does `fetchSize` apply to **each `ResultSet`** of the procedure? Does the driver prefetch all of the first result before allowing access to the next?
2. Can two `ResultSet`s remain open concurrently? Is `KEEP_CURRENT_RESULT` truly supported?
3. Can another `PreparedStatement` execute on **the same `Connection`** while still reading the procedure's `ResultSet`? Never assume all drivers allow interleaved execution.
4. Does the final batch share **the same transaction** as the procedure, or use a separate `Connection`?
5. If `executeBatch()` fails, do changes performed inside the procedure roll back with the batch? Did the procedure commit internally?
6. When consumption is slow, how long is the connection held? Does the pool have enough capacity for other requests?
7. If the DB/driver errors while fetching the second result, how do you determine transaction outcome and external side effects?

**A more verifiable design:** finish reading and closing every `ResultSet`, then run the batch inside a clearly defined transaction boundary. If a single snapshot or atomic transaction is required, the owner keeps the same `Connection` throughout and accepts the resource cost; for long jobs, split into chunks with checkpoints/idempotency.

Never materialize millions of rows into an in-memory `List` of DTOs solely to "avoid driver dependencies" when RAM is bounded. Replace with SQL pagination, staging tables, driver-verified cursors, or controlled file streaming.

## 15. Common mistakes when switching DBs

| Mistake | Consequence | Prevention |
|---|---|---|
| Calling `setFetchSize(100)` and claiming streaming works | Driver may still buffer everything | Measure heap/network/DB cursors and test tx config |
| Carrying MySQL's negative sentinel fetchSize to another driver | API error or undefined behavior | Isolate vendor properties and check driver type |
| Using `TYPE_SCROLL_INSENSITIVE` when server streaming is needed | Driver may cache more rows | Prefer forward-only for sequential scans |
| Committing while reading a transaction-bound cursor | `ResultSet` may close unexpectedly | Drain and close before commit; verify holdability |
| Treating `executeBatch()` as a transaction | Surprising partial updates | Use an explicit transaction owner |
| Assuming `counts.length == batchSize` on every error | Fails with stop-on-error drivers | Test stop/continue behavior per driver |
| Summing `SUCCESS_NO_INFO == -2` into row counts | Corrupts totals | Separate status codes from row counts |
| Retrying items lacking counts blindly | Risks duplicate writes | Reconcile DB/idempotency when outcome is unclear |
| Enabling batch rewrite while keeping old generated-key assertions | Broken key mappings | Re-test generated keys with rewrite enabled |
| Assuming `execute() == false` means no results | Misses initial update count | Always inspect `getUpdateCount()` |
| Assuming `getMoreResults() == false` means finished | Misses interleaved update counts | Use the full state-machine loop |
| Keeping two `ResultSet`s open without checking driver support | Exceptions or extra buffering | Check `supportsMultipleOpenResults()` + fallback |
| Using only mock JDBC to verify portability | Misses DB/driver behavior | Run integration tests on real engines/versions |
| Assuming stored procedures share syntax/OUT semantics | Breaks across dialects | Write per-DB adapters |
| Failing to close statements/result sets on error | Leaks cursors/connections and exhausts pool | Use `try-with-resources` and clear tx ownership |
| Benchmarking only `executeQuery()` | Ignores `next()` and mapping cost | Measure full lifecycle and p95/p99 |
| Treating `SELECT 1; SELECT 2` as universal across DBs | May be rejected or require unsafe flags | Use DB-specific procedures/fixtures |

## 16. Portability testing framework: shared API, per-DB fixtures

A clean architecture pairs a **per-database fixture interface** with shared assertions and probes:

```text
                           +------------------------+
PostgreSQL fixture ------> |                        |
MySQL fixture -----------> | JDBC portability suite | --> report matrix
SQL Server fixture ------> |                        |
Oracle fixture ----------> |                        |
                           +------------------------+
                               |
                               +--> fetchSize probes
                               +--> batch failure/commit probes
                               +--> multiple results probes
```

Each fixture supplies:

- Schema/table creation and data seeding.
- Dialect-specific stored procedures returning the test result shapes.
- JDBC URL/driver properties from secure configuration.
- Setup/teardown policies and isolated ID ranges for parallel tests.
- Features actually supported by that DB, without fabricating missing capabilities.
- Scripts to refresh optimizer statistics when performance tests require them.

Shared Java code verifies:

- Correct row counts and checksums across varying `fetchSize` values.
- `BatchUpdateException` and persisted state after commit/rollback.
- Ordering of result sets and update counts matching **the fixture's explicit contract**.
- Zero leaked `Connection`, statement, or `ResultSet` handles on error paths.
- Compatibility with reported `autoCommit`, `ResultSet` types, pool settings, and driver properties.

### 16.1. Never turn unsupported features into fake "green" tests

Some capabilities are optional. If metadata reports unsupported or a probe throws `SQLFeatureNotSupportedException`:

- For **product-required** features, the test must **fail clearly** to block deployment on that DB.
- For **optional optimizations**, the test can record **unsupported/skipped with reason**, while verifying that the fallback works accurately.
- Never swallow exceptions and report fake success; reports must show exactly what was and was not verified.

A report entry might look like:

```text
database=PostgreSQL
driver=<actual version>
feature=server-side-cursor-like-fetch
requestedFetchSize=200
autoCommit=false
status=PASS/FAIL/UNSUPPORTED/NOT_MEASURED
rows=<measured value>
peakHeap=<measured value>
notes=<specific context>
```

`<...>` tokens are placeholders in an **illustrative report**, not real benchmark data or version strings.

## 17. Minimum integration test matrix

| Group | Scenario | Expected Verification |
|---|---|---|
| Metadata | `supportsBatchUpdates`, `supportsMultipleResultSets` | Record claimed support/non-support |
| Fetch | `setFetchSize(0)` vs. positive values | Correct SQL, unchanged row count/checksum |
| Fetch | Auto-commit on/off | Measure memory/latency/cursor differences |
| Fetch | 100 rows vs. 500,000 rows | Never extrapolate large results from tiny datasets |
| Fetch | Early stop after a few rows | Check resource cleanup and prefetch overhead |
| Fetch | Forward-only vs. scrollable `ResultSet` | Record driver limits and performance |
| Batch | All items valid | Data persists after commit |
| Batch | UNIQUE failure at start/middle/end | Inspect counts without hardcoding array shape |
| Batch | Transaction rollback after error | Zero new rows observed from a new `Connection` |
| Batch | Auto-commit after error | Observe persisted rows; document differences |
| Batch | Rewrite enabled vs. disabled | Compare update counts, generated keys, throughput |
| Batch | Failure during commit | Mark `UNKNOWN` if server outcome is uncertain |
| Multi-results | `ResultSet` → update count → `ResultSet` | Loop does not stop prematurely on `getMoreResults() == false` |
| Multi-results | Update count of 0 | Not misinterpreted as end of results |
| Multi-results | Two consecutive `ResultSet`s | Iterated and closed in proper order |
| Multi-results | `KEEP_CURRENT_RESULT` | Exercised only if metadata and runtime support it |
| Multi-results | OUT parameters and procedures | Dialect mapping/syntax and proper read order |
| Resources | `SQLException` mid-`ResultSet.next()` | Statement/connection closed; rollback handled |
| Resources | Pooled `Connection` reuse | No leaked `autoCommit`/isolation/cursors across tests |
| Performance | Representative data and concurrency | p50/p95/p99, throughput, heap, pool wait |

### 17.1. Separate correctness tests from performance tests

- **Unit tests:** test count-mapping logic and multi-result state-machine navigation with fake responses; draw no conclusions about real DB behavior.
- **Integration tests:** run against real DBs/drivers to verify transactions, counts, cursors, stored procedures, and cleanup.
- **Performance tests:** seed representative data, run multiple warm-up and measurement iterations, and measure heap/GC/network/pool/DB impact under warm and cold states.
- **Fault tests:** simulate timeouts, disconnects, and commit errors in isolation; verify idempotency and ambiguous-outcome handling.

Mocks validate Java control flow only; they never replace real cursor or batch-rewrite measurements.

## 18. Handling non-portable features

| Business Requirement | Fallback to Consider |
|---|---|
| Need to read millions of rows without reliable driver cursors | Keyset pagination, SQL chunking, and checkpoints |
| `setFetchSize` yields no improvement | Measure baseline; adjust SQL/projection/network or use a supported vendor API |
| Batch rewrite is unsafe or unsupported | Standard transactional batching or chunking; tune round-trips per DB |
| Need per-item success when a batch contains invalid items | Early validation, small chunks/per-item transactions, or savepoints if supported |
| Cannot correlate batch generated keys to items | Application-minted business keys or dialect-specific `RETURNING`/`OUTPUT` |
| Multiple result sets unsupported | Split into separate queries or use OUT parameters/DTOs/staging tables |
| Multiple simultaneously open `ResultSet`s unsupported | Process sequentially and close before `getMoreResults()` |
| Stored procedures emit inconsistent shapes across DBs | Per-dialect adapters normalizing to repository DTOs |
| Pool holds cursors/transactions too long | Shrink work units, add backpressure, or transact per page |
| Another DB lacks SQL fixture syntax | Provide per-DB fixtures rather than silently dropping tests |

Fallbacks do not always keep identical performance. Switching from one long cursor to paged queries lowers connection hold times but changes cross-page consistency across transactions. Document **business trade-offs**, not just API swaps.

## 19. Practice exercises

### Exercise 1 — Comparing fetchSize across two drivers

Pick two DBs/drivers permitted in your test environment:

1. Record versions, `DatabaseMetaData`, auto-commit mode, and pool settings.
2. Seed 100,000+ rows into `reading_samples` with varying payload lengths.
3. Run `FetchSizeProbe.scan(...)` with `fetchSize=0, 50, 200, 1000`.
4. Repeat after warm-up, verifying row counts and checksums match.
5. Compare elapsed time, peak heap, and held connections; do not rely solely on `getFetchSize()`.
6. For drivers whose cursor mode depends on transactions, test `autoCommit=false` on a test-owned `Connection`.
7. Document observed differences and unmeasured factors (e.g., round-trip counts if network metrics are unavailable).

### Exercise 2 — Mid-batch failure

Using the `jdbc_batch_probe` fixture and inputs `A, B, B, C`:

1. Run inside a transaction and catch `BatchUpdateException`.
2. Print the counts array and SQLState/vendor code **without sensitive data**.
3. Roll back, close the connection, and query on a new connection to confirm the ID range is empty.
4. Run with `autoCommit=true` on a fresh ID range and inspect which rows persisted.
5. If the driver supports rewriting, toggle it in the **test environment** and compare.
6. Explain why driver outputs can differ despite identical Java code.

### Exercise 3 — Navigating multiple results with the proper state machine

On a test DB, create a dialect-appropriate procedure returning:

- A `ResultSet` listing several rows.
- An update count of 0 or greater.
- Another summary `ResultSet`.

Then:

1. Call `MultiResultReader.callReport(...)` or write an equivalent adapter.
2. Verify the loop does not exit when `getMoreResults() == false` while `getUpdateCount() >= 0`.
3. Close each `ResultSet` and check `supportsMultipleOpenResults()` before attempting to keep multiple open.
4. Note whether the DB/driver emits all internal update counts per fixture design.
5. Add an OUT parameter if supported by DB and driver; verify when it becomes readable.

### Exercise 4 — Building a portability matrix

Write a report with columns:

```text
DB | Driver version | Feature | JDBC API |
Metadata support | Actual behavior | Result correctness |
Resource/latency observation | Fallback | Decision
```

Mark each row **PASS**, **FAIL**, **UNSUPPORTED**, or **NOT_MEASURED**. Never fill "Actual behavior" with guesses.

### Exercise 5 — Designing a fallback for large exports

Suppose a system must export 5 million records, and DB B lacks stable cursor fetching:

1. Design a keyset query over a unique ordered key.
2. Break pages into short transactions, checkpointing the last successfully processed key.
3. Explain consistency behavior when rows are inserted, deleted, or updated between pages.
4. Design retry/idempotency for file export or message publishing.
5. Compare connection hold costs against DB A's long-lived cursor.

## 20. Checklist and takeaways

- **`setFetchSize()` is a hint, not a guarantee of server cursors, a hard memory cap, or a query row limit.**
- **Measure fetching under the exact driver and transaction settings**, especially `autoCommit`, `TYPE_FORWARD_ONLY`, row width, and prefetch rules.
- **Batches are not transactions.** Inspect update counts for diagnostics, but verify committed/rolled-back data on an independent connection.
- **`SUCCESS_NO_INFO` and `EXECUTE_FAILED` are status codes**, never to be summed as row counts; drivers may stop or continue on errors.
- **Batch rewriting, generated keys, constraint failures, and commit outcomes** depend on driver and DB; test against real versions.
- **`execute() == false` or `getMoreResults() == false` does not mean no more results**; check `getUpdateCount() == -1`.
- **Drain and close each `ResultSet` before advancing** for maximum compatibility; use `KEEP_CURRENT_RESULT` only when proven supported.
- **Stored procedures, multi-statements, and multiple result sets are distinct concepts**; syntax and result ordering are DB-specific.
- **Never extrapolate production performance from metadata or embedded databases.** Use per-dialect fixtures and measure real DB/driver/pool setups on representative data and error paths.
- **Maintain a reproducible matrix report:** versions, features, configuration, advertised support, actual behavior, final data state, performance, fallback, and deployment decision.
