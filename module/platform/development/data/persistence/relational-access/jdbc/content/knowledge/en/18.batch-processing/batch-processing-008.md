# Choosing Batch Size Based on Memory and Driver Limits in JDBC

## Learning Objectives

In **JDBC**, rather than sending individual `INSERT`, `UPDATE`, or `DELETE` statements one by one, a Java application can group multiple parameter sets into a *batch* and invoke `PreparedStatement.executeBatch()`. This approach typically reduces round trips between the application and the database, speeding up data ingestion. However, setting the batch size too large can increase heap usage, memory retained by the driver, SQL message size, lock hold durations, and error-handling overhead.

This lesson in the **Batch Processing** chapter explains how to pick a `batch size` based on **memory budget** and **practical driver/DBMS limits**, and then validate that choice through measurement. The material uses standard JDBC APIs such as `DataSource`, `Connection`, `PreparedStatement`, `executeBatch()`, `BatchUpdateException`, and transaction operations.

After this lesson, you will be able to:

- Distinguish the record count in a **JDBC batch**, the record count in a **transaction**, and the row count in the input data source.
- Estimate a memory budget from row size, parameter overhead, and how drivers buffer data.
- Calculate row limits when a driver rewrites a batch into a single SQL statement or when a DBMS caps parameter counts or message sizes.
- Implement batch chunking using **two thresholds**: row count and estimated byte size, with parameterized SQL.
- Measure throughput, latency, GC, and overload signals to tune batch size for a real workload.
- Handle batch errors and transactions without confusing successful execution with a successful commit.

## 1. What Does Batch Size Actually Measure?

A `PreparedStatement` can accept multiple parameter sets:

```java
String sql = "INSERT INTO event_log(event_id, message) VALUES (?, ?)";

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (Event event : events) {
        ps.setLong(1, event.id());
        ps.setString(2, event.message());
        ps.addBatch();
    }
    int[] updateCounts = ps.executeBatch();
}
```

In this example, **batch size** is the number of `addBatch()` calls accumulated before one `executeBatch()` call. If `events` has 100,000 rows and `executeBatch()` is called once, the batch size is 100,000. If you execute every 500 rows, each batch holds at most 500 rows.

Distinguish three scopes:

| Scope | Description | Who controls it? |
| --- | --- | --- |
| **Input source** | Total rows to process, e.g., 100,000 | File source, API, `ResultSet`, iterator |
| **JDBC batch** | Parameter sets awaiting one `executeBatch()` call, e.g., 500 | `addBatch()` / `executeBatch()` logic |
| **Transaction** | Group of changes confirmed by `commit()` or undone by `rollback()` | `autoCommit`, `Connection.commit()` / `rollback()`, and DBMS |

**Splitting 100,000 rows into 200 batches does not automatically split them into 200 transactions.** With `connection.setAutoCommit(false)` and a single `commit()` at the end, all 200 batches can still belong to **one large transaction**. Calling `commit()` after each batch chooses many smaller transactions, with corresponding effects on atomicity and failure recovery.

```mermaid
flowchart LR
    A["100,000 source rows"] --> B["Batch 1: up to N rows"]
    A --> C["Batch 2: up to N rows"]
    A --> D["... Final batch"]
    B --> E{"Transaction boundary?"}
    C --> E
    D --> E
    E -->|"Commit once"| F["One transaction for the entire source"]
    E -->|"Commit per chunk"| G["Multiple transactions, partial success possible"]
```

## 2. Why One Fixed Number Does Not Fit Every Workload

With the same `batchSize = 500`, the impact varies sharply:

- 500 rows containing only two integers can be relatively small.
- 500 rows containing strings of several hundred kilobytes can create large buffers.
- 500 rows containing megabyte-sized BLOBs or CLOBs can exceed memory budgets; passing an `InputStream` to the driver does not guarantee it streams without buffering.
- 500 parameter sets for a 3-column `INSERT` differ from 500 parameter sets for a 50-column `UPDATE`.
- A driver may send one command per parameter set, use a specialized batch protocol, or **rewrite** multiple sets into multi-row SQL; different limits apply to each strategy.
- High network latency can make tiny batches inefficient, whereas overly large batches can trigger timeouts or prolonged database locks.

Therefore, the optimal batch size is **a decision driven by row shape, driver, DBMS, configuration, and business requirements**—not "always use 1,000" or "bigger is always better."

## 3. Memory Budget: Do Not Count Rows Alone

When `ps.addBatch()` is called, the driver usually needs to retain enough parameter data for later execution. How it stores, copies, encodes strings, retains references, and frees buffers are **driver implementation details**.

Total memory tied to a batch can include:

1. Input data objects still held by the application.
2. Parameter objects and memory retained by the driver between `addBatch()` and `executeBatch()`.
3. Character encoding or data-type conversion buffers.
4. Network buffers, rewritten SQL strings, or protocol messages.
5. The `int[]`/`long[]` result arrays and exceptions if execution fails.
6. Other intermediate copies or queues, depending on framework, connection pool, and driver.

If the input is a huge `List` already loaded completely into RAM, splitting JDBC batches **does not eliminate** the memory held by that `List`. For large volumes, read data via controlled iterators/streams and limit how many rows live in the application simultaneously.

### 3.1. Initial Estimation

Let:

- `M`: memory budget reserved for **one active batch**, in bytes.
- `R`: average parameter size of one row, in bytes; watch out for unusually large rows.
- `F`: headroom factor for Java objects, driver structures, encoding, and intermediate copies; must be **measured or calibrated**.
- `N_memory`: estimated row-count threshold from memory.

A guiding formula:

\[
N_{\text{memory}} \approx \left\lfloor \frac{M}{R \times F} \right\rfloor
\]

Hypothetical example: reserve **8 MiB** of active buffer memory for one batch, with an average parameter size of **8 KiB/row**, and tentatively assume a headroom factor of **4**:

\[
N_{\text{memory}} \approx
\left\lfloor\frac{8 \times 1024 \times 1024}
{8 \times 1024 \times 4}\right\rfloor = 256
\]

**256 is a trial calculation, not a default optimal value.** The factor 4 in this example is an initial experimental assumption; there is no universal factor valid across all drivers. If row sizes are heavily skewed, using an average masks the risk of huge rows; use a per-byte cap and inspect the size distribution.

### 3.2. Why You Need Both Thresholds Together

Limiting only row count, e.g., `500`, can produce unexpectedly huge batches when rows hold long strings. Limiting only estimated bytes can allow an enormous item count when each row is tiny, creating excessive metadata and processing overhead.

A useful strategy is to **flush the batch when either threshold is reached**:

- `maxRows`: maximum number of elements in a batch.
- `maxEstimatedBytes`: maximum **estimated** total parameter size in a batch.

Suppose `maxRows = 200` and `maxEstimatedBytes = 2 MiB`:

| Input data | Threshold likely hit first | Result |
| --- | --- | --- |
| Small rows, ~100 estimated bytes each | Row count | Flushes at around 200 rows |
| Medium rows, 16 KiB each | Bytes | Flushes before reaching 200 rows |
| A single row larger than 2 MiB | Single-row limit | Reject per explicit policy or route to a separate path |
| Continuously varying row sizes | Which threshold triggers varies | Actual batch size fluctuates |

Application-side byte calculation is only **an estimator**. Each driver stores parameters and packs protocol payloads differently, so monitor heap/GC and execution behavior to tune it.

## 4. Driver and DBMS Limits: "Large Batch" Can Mean Different Things

### 4.1. Parameter Count When the Driver Rewrites SQL

Consider the statement:

```sql
INSERT INTO events (event_id, category, payload, created_at)
VALUES (?, ?, ?, ?);
```

There are **4 parameters per row**. Some drivers/configurations optimize batches by rewriting them into an SQL statement with multiple `VALUES` tuples:

```sql
INSERT INTO events (event_id, category, payload, created_at)
VALUES (?, ?, ?, ?),
       (?, ?, ?, ?),
       (?, ?, ?, ?);
```

When rewritten this way, 3 rows produce 12 `?` placeholders in one statement. If a DBMS or protocol caps bind parameters per statement, the row count is bounded by that limit:

\[
N_{\text{params}} =
\left\lfloor\frac{P_{\max} - P_{\text{fixed}}}
{P_{\text{per row}}}\right\rfloor
\]

Where `P_max` is the parameter limit for a statement **on the actual execution path**, `P_fixed` is the number of parameters not multiplied per row, and `P_per row` is the number of parameters repeated per row.

**Calculation illustration only:** if a test system allows at most 600 bind parameters per statement, each row uses 4 parameters, and there are no fixed parameters, the theoretical ceiling is `600 / 4 = 150` rows. Leave safety margin for extra parameters, SQL changes, or driver overhead.

**Important:** not every `PreparedStatement.addBatch()` is rewritten into one SQL statement. A driver may use dedicated protocol messages or execute multiple times; in that case, parameter-limit math based on rewritten SQL **may not apply directly**. Inspect the driver, version, rewrite configuration, and actual queries executed. Do not treat another DBMS's limits as universal JDBC constants.

### 4.2. Packet Size and SQL Statement Length

Beyond parameter counts, limits can also apply to:

- Maximum packet, protocol message, or SQL statement size.
- Maximum length for a single value or single row.
- Maximum number of parameter sets a driver allows in one batch.
- Memory the driver uses while building messages and whether LOB streaming is supported.
- Query timeouts, network timeouts, and database-side resource limits.
- Whether the driver automatically splits oversized batches into smaller pieces.

Thresholds can depend on both **client and server**, specific versions, protocols, and configuration. A batch that runs cleanly in development may not share the exact same limits as production.

### 4.3. Transactions, Locks, and Durability

A large batch keeps a connection busy longer; a **large transaction** holds locks, undo/redo/WAL, and uncommitted state longer. Yet batch size and transaction size are separate knobs:

| Strategy | Memory waiting for `executeBatch()` | Commit boundary | Characteristics |
| --- | --- | --- | --- |
| Many small batches, one final commit | Bounded per batch | One large transaction | Can roll back all transactional DML, though locks/logs accumulate |
| One batch per transaction | Bounded per batch | Multiple transactions | Limits single-rollback scope; progress may commit partially |
| One huge batch, single commit | Potentially huge | One transaction | Heap, message-size, and timeout risks rise together |
| Small batches in a transaction with savepoints | Memory bounded; savepoint per DBMS | Still inside outer transaction | Savepoints do not auto-commit; still assess errors and resources |

If business logic strictly requires **all-or-nothing** across 100,000 rows, splitting into small batches while keeping one transaction helps heap usage, though one huge transaction still carries DBMS cost. If partial ingestion is acceptable, commit per chunk alongside checkpoints, idempotency, and post-failure resumption.

## 5. Combining Limits Into an Initial Batch Size

After verifying your driver/DBMS, review available thresholds:

- `N_memory`: from memory budget and row size.
- `N_params`: if the driver rewrites SQL and a bind limit applies in practice.
- `N_message`: from payload/message limits if estimable.
- `N_driver`: verified driver limits or recommendations.
- `N_latency`: empirical value keeping per-batch execution time acceptable.
- `N_app`: operational limit imposed by the application.

Choose a starting point **within all verified limits**, then test and adjust. Thresholds that do not apply or are unknown should be evaluated separately—never invent arbitrary values.

```text
Initial suggested N
  = min(memory threshold,
        bind threshold if applicable,
        message threshold if applicable,
        driver threshold if applicable,
        measured latency threshold,
        application-defined threshold)
```

### Combined Example

Suppose an ingestion job has:

- Heap budget for a batch yields `N_memory = 256`.
- The driver is **observed to rewrite** SQL with 4 parameters/row; the system assumes a limit of around `600` bind parameters/statement, yielding `N_params = 150`.
- Message/latency trials suggest staying under `180` rows.
- The team prefers starting with round, easy-to-compare numbers.

The tightest limit in this example is `150`. **100 rows/batch** is a sensible starting candidate for benchmarking—not the final optimal answer. If the driver does not actually rewrite as assumed, the parameter limit differs and the calculation must be revisited.

## 6. Complete Java Example: Bounding Both Row Count and Estimated Bytes

The following snippet illustrates ingesting data into:

```sql
CREATE TABLE import_events (
    event_id BIGINT PRIMARY KEY,
    note VARCHAR(4000),
    amount DECIMAL(19, 2) NOT NULL
);
```

Assume the table supports transactions. The `CREATE TABLE` statement only describes the schema prepared **before** running the ingestion code; never place DDL inside a data-processing transaction without checking DBMS DDL behavior.

The code uses **Java 17+** (for `record`), `DataSource`, `PreparedStatement.addBatch()`, `executeBatch()`, and `clearBatch()`. It holds **one transaction for the entire input**, regardless of how many batches run; if business requirements allow committing per chunk, apply a different strategy as discussed in Section 8.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Types;
import java.util.Objects;
import javax.sql.DataSource;

public final class BoundedBatchImporter {
    private static final String INSERT_SQL =
        "INSERT INTO import_events(event_id, note, amount) VALUES (?, ?, ?)";

    private final DataSource dataSource;

    public BoundedBatchImporter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record ImportRow(long eventId, String note, BigDecimal amount) {
    }

    public long importAll(Iterable<ImportRow> source,
                          int maxRows,
                          long maxEstimatedBytes) throws SQLException {
        Objects.requireNonNull(source, "source");
        if (maxRows < 1 || maxEstimatedBytes < 1) {
            throw new IllegalArgumentException("Batch thresholds must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            long importedRows = 0;

            // This catch scope wraps only steps BEFORE commit.
            try {
                try (PreparedStatement ps =
                         connection.prepareStatement(INSERT_SQL)) {
                    int pendingRows = 0;
                    long pendingBytes = 0;

                    for (ImportRow row : source) {
                        Objects.requireNonNull(row, "row");
                        Objects.requireNonNull(row.amount(), "amount");

                        long rowBytes = estimateRowBytes(row);
                        if (rowBytes > maxEstimatedBytes) {
                            // For LOBs/very large rows: handle separately per policy.
                            throw new IllegalArgumentException(
                                "Single row exceeds batch byte budget"
                            );
                        }

                        // Flush batch BEFORE adding a row that would exceed limits.
                        if (pendingRows > 0
                            && (pendingRows >= maxRows
                                || pendingBytes > maxEstimatedBytes - rowBytes)) {
                            executeChecked(ps, pendingRows);
                            pendingRows = 0;
                            pendingBytes = 0;
                        }

                        ps.setLong(1, row.eventId());
                        if (row.note() == null) {
                            ps.setNull(2, Types.VARCHAR);
                        } else {
                            ps.setString(2, row.note());
                        }
                        ps.setBigDecimal(3, row.amount());
                        ps.addBatch();

                        pendingRows++;
                        pendingBytes += rowBytes;
                        importedRows++;
                    }

                    // Flush the final batch, even if neither threshold was hit.
                    if (pendingRows > 0) {
                        executeChecked(ps, pendingRows);
                    }
                } // Close PreparedStatement before committing.
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }

            // Commit sits outside the catch above. If commit() itself
            // throws SQLException, the outcome may be undetermined.
            connection.commit();
            return importedRows;
        }
    }

    private static long estimateRowBytes(ImportRow row) {
        // ONLY a conservative estimate for application parameters.
        // Assumed 128 bytes for numbers/metadata; 4 bytes per UTF-16 code unit
        // for strings. Does not measure all JDBC driver buffers.
        return 128L + 4L * (row.note() == null ? 0 : row.note().length());
    }

    private static void executeChecked(PreparedStatement ps,
                                       int expectedRows) throws SQLException {
        int[] counts = ps.executeBatch();

        if (counts.length != expectedRows) {
            throw new SQLException("Batch result count differs from submitted elements");
        }
        for (int count : counts) {
            if (count == Statement.EXECUTE_FAILED) {
                throw new SQLException("A batch element failed execution");
            }
            // SUCCESS_NO_INFO means success without a specific updated row count,
            // and must not be treated as an error.
        }

        // executeBatch() has already run the batch; call clearBatch()
        // to make explicit the intent not to retain old entries.
        ps.clearBatch();
    }
}
```

### 6.1. Limitations of This Example to Understand Properly

**Byte estimation is not driver memory measurement.** The formula `128 + 4 × note.length()` is intentionally simple with string headroom, yet does not capture `BigDecimal`, other objects, driver internals, wire charset encoding, rewritten SQL, or message buffers. Values must be calibrated via profiling and production-like data. Thus **both thresholds only cap pending rows via application counters**, without guaranteeing actual heap stays below `maxEstimatedBytes`.

**The input source also consumes RAM.** `Iterable<ImportRow>` allows streaming rows gradually. If the caller pre-loads a `List` of millions of `ImportRow` objects, the list's memory remains regardless. For true streaming, the source must read incrementally and close underlying resources properly.

**No `ResultSet` in INSERT statements.** Post-commit verification queries can use `PreparedStatement.executeQuery()` and `ResultSet` on a new connection. If reading from a source `ResultSet` while batch-writing to a database, manage two connections, fetch size, cursor lifetime, and pool sizing carefully.

**Exactly one connection, one transaction.** Multiple `executeBatch()` calls here do not alter the commit boundary. If the first element of the ten-thousandth batch fails, the code attempts to roll back all **uncommitted** changes in the transaction (assuming schema and engine support). That can take time and transaction log space; evaluate this carefully for huge row counts.

**Returns the count of input rows passed through `addBatch()` and committed**, not a sum of affected rows from update counts. For `INSERT` into the assumed table, if all batches succeed and commit is confirmed, this equals the processed input records. For `UPDATE` or `DELETE`, affected rows may differ from parameter-set counts; define a separate metric.

**Keys/deduplication are needed when retrying.** If `commit()` throws a connection-loss error, the database may already have committed even though Java received no confirmation. Never rerun the source automatically with new request IDs; consider unique keys and reconciliation before retrying.

### 6.2. When a Single Row Exceeds the Budget

The example throws `IllegalArgumentException` if a single row exceeds `maxEstimatedBytes`. In real systems you might choose to:

- Route that row to a **single-row** execution path with its own budget and explicit limits.
- Use `setBinaryStream` / `setCharacterStream` on drivers supporting streaming, verifying **whether the driver actually streams** or buffers before sending.
- Store large payloads in separate object storage while storing references in the database, if architecture permits.
- Reject oversized rows under the input contract with controlled error reporting.

Never assume "one row always fits in memory," because a single BLOB can exceed request or driver limits.

## 7. `BatchUpdateException` and Error Scope in Large Batches

`executeBatch()` can throw `BatchUpdateException`. This exception carries `getUpdateCounts()` or `getLargeUpdateCounts()` and can chain additional errors via `getNextException()`.

```java
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.Statement;

try {
    int[] counts = ps.executeBatch();
    // Inspect SUCCESS_NO_INFO, EXECUTE_FAILED if needed.
} catch (BatchUpdateException error) {
    int[] completed = error.getUpdateCounts();

    for (int i = 0; i < completed.length; i++) {
        if (completed[i] == Statement.EXECUTE_FAILED) {
            System.err.println("Batch entry " + i + " failed");
        }
    }

    for (SQLException current = error;
         current != null;
         current = current.getNextException()) {
        System.err.println("SQLState=" + current.getSQLState()
            + ", vendorCode=" + current.getErrorCode());
    }
    throw error;
}
```

This is an **illustrative snippet inside a method that already has `PreparedStatement ps`**. In production code, use a controlled logger and avoid logging SQL parameters or sensitive data.

How to read special values:

| Update count value | JDBC meaning |
| --- | --- |
| `0` or positive number | Reported affected row count |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Executed successfully, exact row count unknown |
| `Statement.EXECUTE_FAILED` (`-3`) | Batch element reported failed |

The driver may stop on error or continue processing remaining elements, so array length and meaning must be interpreted alongside the JDBC contract and driver behavior. **A row reported as executed does not mean it is committed.** With manual transactions, roll back or commit appropriately; when `commit()` itself loses its response, state may be unknown.

Overly large batches also make pinpointing failing elements harder, swell logs, increase rows needing reprocessing, and lengthen recovery time. That is an operational reason to keep batch sizes moderate.

## 8. Choosing Commit Boundaries: Entire Import or Per Chunk?

A memory-optimal batch size does not answer the question: **if an error occurs halfway through 100,000 rows, are previously written rows kept?**

### 8.1. One Transaction for the Entire Input

Advantage: if all SQL statements target transactional tables, `rollback()` before commit can undo all uncommitted DML. Drawback: long transactions can generate substantial WAL/undo, hold locks and resources long, and lengthen rollback time on error.

The code in Section 6 takes this approach to illustrate atomicity clearly and separate batch boundaries from transaction boundaries.

### 8.2. Commit After Each Chunk

When business logic tolerates partial completion, you can define a chunk spanning multiple batches and commit once per chunk:

```text
Chunk 1: batch A, batch B -> COMMIT -> checkpoint 1
Chunk 2: batch C, batch D -> COMMIT -> checkpoint 2
Chunk 3: batch E          -> error, ROLLBACK chunk 3
Result: chunks 1 and 2 committed; chunk 3 incomplete
```

This design requires **idempotency**: each row or chunk has a stable key, and checkpoints are marked complete only after commit is confirmed (or after reconciliation). If a `commit()` throws an error, that chunk's outcome may be unknown; do not blindly mark it failed and resend data unconditionally.

Do not put `connection.setAutoCommit(true)` in `finally` to "clean up" while a transaction still holds unconfirmed changes, as toggling modes can trigger an unintended commit. Returning connections to a pool must also align with the pool and driver's reset/rollback contract.

### 8.3. Batching Does Not Replace Business-Level Chunking

A request with 50,000 rows might need:

- **Batch size 100:** bounds data sent per `executeBatch()`.
- **Transaction chunk 2,000 rows:** after 20 batches, commit one chunk (if business rules permit).
- **Checkpoint:** persists progress for committed inputs, usually keyed by stable IDs or offsets.
- **Retry:** reprocesses while checking keys and status, avoiding duplicate data.

Never equate a checkpoint with an `executeBatch()` call: only once a transaction is confirmed do you have grounds to record a data segment as completed.

## 9. Benchmarking to Find the Right Batch Size

A size may stay within every technical limit yet still run slower than a smaller value because the driver buffers data too long or the database processes oversized messages. Therefore, benchmark using **the same data, same DBMS/driver, same configuration, and matching concurrency**.

### 9.1. Designing the Experiment

1. Choose a representative data sample, including long entries at high percentiles; record the size distribution.
2. Start with a few moderate candidates, such as `50, 100, 250, 500` rows/batch, **after eliminating candidates that exceed verified limits**.
3. Keep concurrent connections, isolation level, commit boundaries, indexes, network, and schema constant across trials.
4. Run a warm-up pass and then measure multiple runs; avoid concluding from a single run.
5. Measure throughput, per-batch latency, heap, and GC; record errors, timeouts, update counts, and transaction states.
6. Once raising batch size no longer improves throughput meaningfully or worsens heap/latency, stop scaling up and pick a value with safety headroom.

### 9.2. Metrics to Observe

| Metric | Meaning | Warning signs |
| --- | --- | --- |
| **Committed** rows/second | True business throughput | Plateaus or drops as size grows |
| `executeBatch()` p50/p95/p99 time | Per-batch processing latency | High p95 or timeouts on large batches |
| Peak heap and GC pauses | JVM memory pressure | Heap spikes, prolonged GC pauses |
| Effective batch size (rows / estimated bytes) | Reveals which threshold triggers | Many batches hit bytes far earlier than rows |
| Message size and network utilization | Evaluates payload impact | Oversized packet errors, bandwidth saturation |
| Database CPU and memory | Server-side load | Rises sharply with no throughput gain |
| Lock wait, transaction duration | Impact on concurrent transactions | Long locks or rising contention |
| Error rate and retry count | Operational cost | Hard-to-trace failures, frequent retries |

**Tie throughput to commits**, not just `executeBatch()` call rates. A program pushing 10,000 rows/second into the driver whose transactions keep rolling back delivers none of that throughput as committed work.

### 9.3. Illustrative Results Table

The following numbers are **hypothetical data solely to illustrate how decisions are made**, not a benchmark of JDBC or any specific driver:

| Batch size | Committed throughput (rows/s) | Peak heap delta | p95 executeBatch |
| ---: | ---: | ---: | ---: |
| 50 | 8,000 | 12 MiB | 12 ms |
| 100 | 13,000 | 17 MiB | 20 ms |
| 250 | 15,000 | 35 MiB | 46 ms |
| 500 | 15,200 | 75 MiB | 105 ms |

If the system requires p95 under 60 ms and has a tight heap budget, **250** may be a better candidate than **500** in this illustrative table: throughput is nearly identical while latency and memory are far lower. This conclusion applies **only to these hypothetical numbers**, not as a universal default for every application.

## 10. Common Mistakes

| Practice | Why is it problematic? | Fix |
| --- | --- | --- |
| Calling `executeBatch()` once for millions of records | Driver may retain excessive parameters/buffers | Flush periodically by rows and bytes |
| Using one immutable `batchSize` for every row shape | Long rows and LOBs cause huge memory swings | Classify workloads and add a byte threshold |
| Applying one bind-parameter limit across all drivers | Drivers vary in rewriting and configuration | Verify actual execution path and DBMS/driver in use |
| Treating Java string length alone as exact byte size | Ignores encoding, driver overhead, copies, and buffers | Estimate conservatively and profile heap/GC |
| Loading all data into a `List` before batching | Source memory stays high even with tiny batches | Use resource-managed iterators/streams |
| Mixing batch size with transaction size | Small batches can still leave a huge transaction | Define commit boundaries separately |
| Picking the largest size that avoids exceptions | Can run slower due to GC, timeouts, and locks | Benchmark throughput alongside p95 and heap |
| Treating `SUCCESS_NO_INFO` as failure | JDBC permits success without row counts | Distinguish update count constants |
| Treating successful `executeBatch()` as committed data | With `autoCommit=false`, transaction still awaits commit | Measure state after commit confirmation |
| Retrying everything after a network error at `commit()` | Risk of duplicate writes if DB already committed | Use idempotency and reconciliation |
| Mixing DDL into DML batches | DDL may implicitly commit or lack transaction support | Manage schema migrations separately |
| Ignoring concurrent workers | Total memory and connections scale with active batches | Budget memory across concurrency |

## 11. Practice Exercises

**Exercise 1 — Memory threshold.** A batch has a 6 MiB budget; average parameters are 4 KiB/row, with an assumed headroom factor of 3. Compute `N_memory`.

*Suggested answer:* `6 × 1024 KiB / (4 KiB × 3) = 512` rows. This is a theoretical threshold to begin testing.

**Exercise 2 — Bind limit.** A driver is confirmed to rewrite an `INSERT` with 5 parameters/row, and the active protocol accepts at most 1,000 bind parameters for that SQL statement, with no fixed parameters. What is the bind-based threshold?

*Answer:* `floor(1,000 / 5) = 200` rows; keep safety headroom and also check message size.

**Exercise 3 — Dual thresholds.** `maxRows=100`, `maxEstimatedBytes=400 KiB`. Input consists of rows estimated at 10 KiB each. Which threshold flushes the batch first?

*Answer:* The byte threshold, at most around 40 rows (and possibly fewer once overhead or uneven row sizes apply).

**Exercise 4 — Failed result.** `executeBatch()` throws `BatchUpdateException` and `getUpdateCounts()` indicates many elements executed. Can you conclude those rows committed?

*Answer:* No. You must evaluate `autoCommit`, transaction state, rollback/commit, and driver behavior.

**Exercise 5 — Small batches, large transaction.** 100,000 rows are sent across 200 batches of 500 rows, but `commit()` is called once at the end. How many transactions does the application explicitly commit, and what resources can still accumulate?

*Answer:* One transaction if no other boundaries exist; even though batch memory is bounded, the database can still accumulate locks, WAL/undo, and transaction state over the long run.

**Exercise 6 — Interpreting benchmark numbers.** Two batch sizes deliver nearly equal throughput, yet one uses triple the heap and has higher p95 latency. Which threshold do you choose when the workload has latency SLOs?

*Suggested answer:* Prefer the candidate that comfortably meets both SLOs and resource budgets with headroom; do not optimize solely for peak throughput.

## Conclusion

**JDBC batch size must be chosen based on row count, data size, and real driver/DBMS limits**, and then validated by measurement. `PreparedStatement.addBatch()` groups operations, but parameter data can remain buffered in memory until `executeBatch()`. Use **maxRows** and **maxEstimatedBytes** thresholds to bound pending parameters while verifying SQL rewriting, bind limits, message sizes, and LOB handling. Finally, keep **batch** and **transaction** distinct: flushing a batch does not mean committing. Pick a size with safety margin, monitor committed throughput alongside heap/GC/latency, and design safe rollbacks, checkpoints, and retries for your business workflow.
