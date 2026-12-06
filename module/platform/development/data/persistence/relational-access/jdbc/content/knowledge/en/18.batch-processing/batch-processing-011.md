# Using Large Update Counts With the Corresponding Batch APIs

When a Java application uses **JDBC** to update data in batches, two quantities are frequently confused: **the number of commands placed in the batch** and **the number of rows each command actually affects**. A batch containing only three `UPDATE` statements can still modify billions of rows if each statement updates a massive slice of data. In that case, `int[]` from `executeBatch()` may not be able to represent the actual affected row count of a single statement. JDBC provides **large update count** APIs using `long` and `long[]` to avoid the representational limit of `int`.

This lesson belongs to the **Batch Processing** chapter of the **JDBC** module. It walks through choosing the right `Statement`/`PreparedStatement` APIs, reading counts and batch status codes, handling `BatchUpdateException`, managing transactions via `DataSource` and `Connection`, batch chunking, performance, driver compatibility, and testing. The goal is **not to lose or misinterpret large counts**, while still performing CRUD and error handling via standard JDBC APIs.

## 1. "Large" Refers to Affected Row Counts, Not Batch Size

Suppose two statements run:

```sql
UPDATE audit_events SET archived = TRUE
WHERE created_at < DATE '2024-01-01' AND archived = FALSE;

UPDATE audit_events SET archived = TRUE
WHERE created_at >= DATE '2024-01-01'
  AND created_at < DATE '2025-01-01'
  AND archived = FALSE;
```

If the first statement affects 2,500,000,000 rows and the second affects 1,200,000,000 rows, the desired result is:

```text
batch with 2 statements:
counts[0] = 2_500_000_000L
counts[1] = 1_200_000_000L
total reported rows = 3_700_000_000L
```

`Integer.MAX_VALUE` is only `2_147_483_647`. Hence, **a single statement's count** can exceed `int` range even when the batch has very few elements.

Conversely, a batch of 10,000 `INSERT` statements where each inserts one row has small individual counts, while the cumulative sum across many batches may grow large over time. Using `long` for accumulation avoids overflow, yet `executeLargeBatch()` **does not automatically make batches faster, allocate extra memory, change Java array size limits**, or guarantee the driver/DB supports updating billions of rows.

Distinguish:

| Quantity | Example | Type to use |
| --- | --- | --- |
| SQL statements placed in **one** batch | 500 commands | `int` for array/chunk indexing |
| Rows affected by **one** statement | 2,500,000,000 rows | `long` |
| Result of an entire batch | One count per command | `long[]` |
| Total rows with **known** counts across multiple batches | 3,700,000,000 rows | `long`, or `BigInteger` if total range truly exceeds `long` |
| Rows unknown because driver returned `SUCCESS_NO_INFO` | Commands ran without exact row counts | Track separately; never add `-2` to the total |

## 2. Corresponding Large-Count APIs in JDBC

Large-count methods live in JDBC 4.2 and modern Java APIs. Compare the pairs:

| Scenario | `int`-count API | `long`-count API | Result |
| --- | --- | --- | --- |
| Execute one DML statement from `Statement` | `Statement.executeUpdate(sql)` | `Statement.executeLargeUpdate(sql)` | `int` / `long` |
| Execute one parameterized DML statement | `PreparedStatement.executeUpdate()` | `PreparedStatement.executeLargeUpdate()` | `int` / `long` |
| Execute multiple `addBatch()` commands | `Statement.executeBatch()` | `Statement.executeLargeBatch()` | `int[]` / `long[]` |
| `PreparedStatement` batch | `ps.executeBatch()` | `ps.executeLargeBatch()` | `int[]` / `long[]` |
| Read update count of current result | `Statement.getUpdateCount()` | `Statement.getLargeUpdateCount()` | `int` / `long` |
| Read update counts from batch error | `BatchUpdateException.getUpdateCounts()` | `BatchUpdateException.getLargeUpdateCounts()` | `int[]` / `long[]` |

`PreparedStatement` extends `Statement`, so call `ps.executeLargeBatch()` directly after calling `ps.addBatch()` for each parameter set. With `PreparedStatement.executeLargeUpdate()`, **do not pass the SQL string again**: the SQL was already supplied when creating the statement.

### Single Large Update

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.time.LocalDate;
import javax.sql.DataSource;

public static long archiveBefore(
        DataSource dataSource, LocalDate limit) throws SQLException {
    String sql = """
        UPDATE audit_events SET archived = TRUE
        WHERE created_at < ? AND archived = FALSE
        """;

    try (Connection con = dataSource.getConnection();
         PreparedStatement ps = con.prepareStatement(sql)) {
        ps.setObject(1, limit); // DATE, on drivers supporting JDBC 4.2.
        return ps.executeLargeUpdate(); // One long: affected row count.
    }
}
```

This illustrative method belongs inside a Java class matching a schema with a `DATE` column `created_at`. If `created_at` is `TIMESTAMP`, align time bounds and parameter types accordingly. When `autoCommit=true`, a single `UPDATE` follows the connection's default transaction behavior; across multiple related statements, manage transactions explicitly.

Outside `PreparedStatement`, `Statement.executeLargeUpdate("UPDATE ...")` serves static SQL. With user-provided data, **prefer `PreparedStatement` and `?` placeholders** rather than concatenating values into SQL strings.

## 3. Reading `long[]`: Actual Counts and Two Special Codes

`executeLargeBatch()` returns a `long[]` holding results for the batch commands in the order added. Values are not always concrete row counts:

| Value | JDBC constant | Meaning |
| --- | --- | --- |
| `0L`, `1L`, `2L`, ... | None | **Known** affected row count for the corresponding command |
| `-2L` | `Statement.SUCCESS_NO_INFO` | Command executed successfully, but driver **did not provide a row count** |
| `-3L` | `Statement.EXECUTE_FAILED` | Command failed; typically appears in `BatchUpdateException` update counts when the driver continues after an error |

The constants `Statement.SUCCESS_NO_INFO` and `Statement.EXECUTE_FAILED` have type `int`, yet can be **compared directly** with `long` elements of the result array.

```java
long[] counts = ps.executeLargeBatch();
for (int i = 0; i < counts.length; i++) {
    long count = counts[i];
    if (count >= 0) {
        System.out.println("Command " + i + " affected " + count + " rows");
    } else if (count == Statement.SUCCESS_NO_INFO) {
        System.out.println("Command " + i + " succeeded, row count unknown");
    } else if (count == Statement.EXECUTE_FAILED) {
        System.out.println("Command " + i + " failed");
    } else {
        throw new SQLException("Invalid update count: " + count);
    }
}
```

This snippet belongs inside a method declaring `throws SQLException` with `ps` and imports for `java.sql.Statement` and `java.sql.SQLException`. `executeLargeBatch()` usually **throws `BatchUpdateException` if any command fails**, in which case inspect `getLargeUpdateCounts()` on the exception rather than expecting a normal return array.

**Do not naively sum every element** in `counts`: since `-2` means "succeeded, count unknown," adding it corrupts the total. Nor should you rewrite `SUCCESS_NO_INFO` to `1` just because you expect an `INSERT` to add one row. When verifying each command affected exactly one row is mandatory, design a suitable check for drivers that return `SUCCESS_NO_INFO`.

## 4. Designing Illustrative Data and Counting Limits

Suppose we update inventory quantities for many products. Illustrative PostgreSQL schema:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    quantity BIGINT NOT NULL CHECK (quantity >= 0)
);
```

Each batch element runs the same SQL with different parameter sets:

```sql
UPDATE products SET quantity = quantity + ? WHERE id = ?;
```

Each update by `id` normally yields an update count of `1` if found and `0` if missing; however, the value may still be `SUCCESS_NO_INFO` if the driver does not report concrete counts. To demonstrate the large API, this example **uses `long[]` end to end** even though per-command row counts are small. Unlike an `UPDATE` over billions of rows, the main benefit here is consistent API typing and overflow-safe summation.

Additional notes:

- `quantity BIGINT` is bounded by DB `BIGINT` limits; `quantity + ?` can overflow or violate `CHECK`. Handle transaction rollback properly when that happens.
- If business rules require "every `id` must exist," summing update counts alone cannot pinpoint missing IDs when an entry returns `SUCCESS_NO_INFO`. Use another verification policy or a DB-specific mechanism returning updated row info.
- Never confuse **the row count reported affected by the driver** with the increment/decrement value of `quantity`. Updating `quantity + 5` for one row still normally produces an update count of `1`, not `5`.

## 5. Complete Example: Chunked `PreparedStatement.executeLargeBatch()`

The following example fits inside a Java 17+ source file. It obtains a `Connection` from `DataSource`, opens a transaction, uses `PreparedStatement`, processes data in chunks, collects `long` counts, and closes resources via `try-with-resources`.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Objects;
import javax.sql.DataSource;

public final class InventoryBatchWriter {
    private InventoryBatchWriter() {}

    public record QuantityChange(long productId, long delta) {}

    public record BatchReport(
            long commandsSubmitted,
            long knownAffectedRows,
            long unknownCountCommands) {

        public boolean exactAffectedRowsKnown() {
            return unknownCountCommands == 0;
        }
    }

    private record ChunkCounts(long knownRows, long unknownCommands) {}

    private static ChunkCounts inspect(long[] counts, int expected)
            throws SQLException {
        if (counts == null || counts.length != expected) {
            throw new SQLException("Driver returned mismatched update count length");
        }

        long knownRows = 0L;
        long unknown = 0L;
        for (long count : counts) {
            if (count >= 0L) {
                knownRows = Math.addExact(knownRows, count);
            } else if (count == Statement.SUCCESS_NO_INFO) {
                unknown = Math.addExact(unknown, 1L);
            } else if (count == Statement.EXECUTE_FAILED) {
                throw new SQLException(
                        "Batch contains EXECUTE_FAILED command in result");
            } else {
                throw new SQLException("Invalid update count: " + count);
            }
        }
        return new ChunkCounts(knownRows, unknown);
    }

    public static BatchReport applyChanges(
            DataSource source,
            Iterable<QuantityChange> changes,
            int chunkSize) throws SQLException {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(changes, "changes");
        if (chunkSize <= 0) {
            throw new IllegalArgumentException("chunkSize must be greater than 0");
        }

        String sql = "UPDATE products SET quantity = quantity + ? "
                   + "WHERE id = ?";

        try (Connection con = source.getConnection()) {
            boolean originalAutoCommit = con.getAutoCommit();
            boolean transactionStarted = false;
            boolean transactionEnded = false;
            Throwable primaryFailure = null;

            try {
                con.setAutoCommit(false);
                transactionStarted = true;

                long submitted = 0L;
                long known = 0L;
                long unknown = 0L;

                try (PreparedStatement ps = con.prepareStatement(sql)) {
                    int pending = 0;
                    for (QuantityChange change : changes) {
                        Objects.requireNonNull(change, "change");
                        ps.setLong(1, change.delta());
                        ps.setLong(2, change.productId());
                        ps.addBatch();
                        pending++;

                        if (pending == chunkSize) {
                            ChunkCounts result =
                                    inspect(ps.executeLargeBatch(), pending);
                            submitted = Math.addExact(submitted, pending);
                            known = Math.addExact(known, result.knownRows());
                            unknown = Math.addExact(
                                    unknown, result.unknownCommands());
                            pending = 0;
                        }
                    }

                    if (pending > 0) {
                        ChunkCounts result =
                                inspect(ps.executeLargeBatch(), pending);
                        submitted = Math.addExact(submitted, pending);
                        known = Math.addExact(known, result.knownRows());
                        unknown = Math.addExact(
                                unknown, result.unknownCommands());
                    }
                }

                con.commit();
                transactionEnded = true;
                return new BatchReport(submitted, known, unknown);

            } catch (SQLException | RuntimeException | Error failure) {
                primaryFailure = failure;
                if (transactionStarted) {
                    try {
                        con.rollback();
                        transactionEnded = true;
                    } catch (SQLException | RuntimeException | Error rollbackError) {
                        if (rollbackError != failure) {
                            failure.addSuppressed(rollbackError);
                        }
                    }
                }
                throw failure;

            } finally {
                if (transactionStarted && transactionEnded) {
                    try {
                        con.setAutoCommit(originalAutoCommit);
                    } catch (SQLException | RuntimeException | Error resetError) {
                        if (primaryFailure != null) {
                            if (resetError != primaryFailure) {
                                primaryFailure.addSuppressed(resetError);
                            }
                        } else {
                            throw resetError;
                        }
                    }
                }
            }
        }
    }
}
```

Usage:

```java
var changes = java.util.List.of(
        new InventoryBatchWriter.QuantityChange(101L, 5L),
        new InventoryBatchWriter.QuantityChange(102L, -2L),
        new InventoryBatchWriter.QuantityChange(103L, 7L));

InventoryBatchWriter.BatchReport report =
        InventoryBatchWriter.applyChanges(dataSource, changes, 500);

System.out.println("Submitted to batch: " + report.commandsSubmitted());
if (report.exactAffectedRowsKnown()) {
    System.out.println("Updated rows: " + report.knownAffectedRows());
} else {
    System.out.println("At least " + report.knownAffectedRows()
            + " rows with known counts; "
            + report.unknownCountCommands()
            + " commands succeeded without specific counts");
}
```

This usage assumes a configured `DataSource dataSource`; with only three elements, batch execution runs **once**. In production applications, do not use `println` for operational reporting; record structured metrics with appropriate labels.

### Why Doesn't the Example Add `-2` Into the Total?

`knownAffectedRows` sums only elements `>= 0`; `unknownCountCommands` counts commands that succeeded without the driver supplying row counts. Whenever `unknownCountCommands > 0`, the true total rows are **not precisely known**, so `knownAffectedRows` is strictly the known partial sum—treatable as a lower bound if known counts represent affected rows per the driver contract.

`Math.addExact` makes `long` overflow explicit: it throws `ArithmeticException`, which causes the `catch` block to roll back the transaction. If a system accumulates **more than `Long.MAX_VALUE` rows** in long-lived statistics, use `BigInteger` for summation; JDBC still returns **each** count as `long`.

### Why Do All Chunks Share One Transaction?

Splitting a batch across multiple `executeLargeBatch()` calls only splits execution submissions; it **does not create commit boundaries**. In the example, `setAutoCommit(false)` is called once and `commit()` after all chunks. If the third chunk fails, the `catch` branch attempts to roll back earlier uncommitted changes within that same transaction.

The trade-off is that huge transactions hold locks, undo/WAL, and connections longer. For massive workloads, you can **commit per chunk** to reduce lock duration, though that **changes the atomicity contract**: already committed chunks cannot be rolled back by a later chunk's failure. You then need checkpoints/idempotency and resume or reconciliation mechanisms.

The transaction pattern also separates errors from `commit()`, `rollback()`, restoring `autoCommit`, and `close()`: cleanup failures attach as `suppressed` when a primary failure already exists. If `rollback()` fails, the code avoids resetting `autoCommit` to `true` on a potentially unresolved transaction; with a connection pool, ensure unsafe connections are evicted. If `commit()` loses its response, **the commit outcome may be unknown** even if rollback is attempted afterward.

## 6. When to Use `executeLargeUpdate()` Instead of Batching

Batching fits when there are **many parameter sets or multiple DML statements**. When a single `UPDATE` affects huge data volumes, `executeLargeUpdate()` is simpler:

```java
String sql = "DELETE FROM audit_events WHERE id < ?";
try (Connection con = dataSource.getConnection();
     PreparedStatement ps = con.prepareStatement(sql)) {
    ps.setLong(1, threshold);
    long deleted = ps.executeLargeUpdate();
    // deleted may exceed Integer.MAX_VALUE.
}
```

To group a few **static** SQL statements, `Statement` also offers the matching API:

```java
try (Connection con = dataSource.getConnection();
     Statement st = con.createStatement()) {
    st.addBatch("UPDATE audit_events SET archived = TRUE "
            + "WHERE archive_bucket = 1");
    st.addBatch("UPDATE audit_events SET archived = TRUE "
            + "WHERE archive_bucket = 2");

    long[] affectedPerStatement = st.executeLargeBatch();
    // Must check SUCCESS_NO_INFO and errors, just like PreparedStatement.
}
```

These short snippets illustrate **API invocation** and assume matching schemas; for multi-table operations, design transactions and error handling as in Section 5. Never concatenate `threshold` or user input into `Statement` SQL strings; use `PreparedStatement` with `?` whenever parameters exist.

`getLargeUpdateCount()` is useful when handling `Statement.execute()` with multiple result types; `-1` can indicate the current result is a `ResultSet` or no more update counts remain in the `execute()`/`getMoreResults()` flow. **Never** confuse `-1` from that API with `-2`/`-3` in batch result arrays.

## 7. `BatchUpdateException`: You Must Read `getLargeUpdateCounts()`

When a batch command fails, JDBC may throw `BatchUpdateException`. This exception provides `SQLState`, vendor error code, cause/SQL error chain, and execution status for batch commands:

```java
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.Statement;

public static void inspectFailure(BatchUpdateException error) {
    System.err.println("SQLState: " + error.getSQLState());
    System.err.println("Vendor code: " + error.getErrorCode());

    long[] counts = error.getLargeUpdateCounts();
    if (counts == null) {
        System.err.println("Driver provided no update counts");
    } else {
        for (int i = 0; i < counts.length; i++) {
            long value = counts[i];
            if (value >= 0L) {
                System.err.println(i + ": " + value + " rows reported");
            } else if (value == Statement.SUCCESS_NO_INFO) {
                System.err.println(i + ": succeeded, count unknown");
            } else if (value == Statement.EXECUTE_FAILED) {
                System.err.println(i + ": execution failed");
            }
        }
    }

    for (SQLException next = error.getNextException();
         next != null; next = next.getNextException()) {
        System.err.println("Additional SQL error: " + next.getSQLState());
    }
}
```

During execution:

```java
try {
    long[] counts = ps.executeLargeBatch();
    // Process successful results.
} catch (BatchUpdateException batchError) {
    inspectFailure(batchError);
    throw batchError; // Let transaction layer roll back or handle appropriately.
}
```

**Difference between `getUpdateCounts()` and `getLargeUpdateCounts()`:** with large-count APIs, always prefer **`long[]`** from `getLargeUpdateCounts()`. Do not read `getUpdateCounts()` and cast to `long[]` expecting to recover counts above `int`: once data is truncated or overflowed in an `int`-typed source, casting cannot restore it.

Depending on the driver, when a command fails:

- **Stop at first error:** the count array typically contains only statements finished prior to failure, so it may be shorter than the number of `addBatch()` entries.
- **Continue after error:** the array may have one element per command, with `Statement.EXECUTE_FAILED` at failing entries.
- **Batch optimization/rewriting:** the driver may return `SUCCESS_NO_INFO` for successful commands without providing expected per-row detail.

Therefore, never assume the exception's `counts.length` equals the batch size, or take the last index in `counts` as definitive proof of the last command that ran. Rely on driver/DB documentation and integration tests to know the exact result shape.

If the transaction rolls back cleanly, update counts describe **pre-rollback execution**, **not committed row counts**. Never use those counts to update success metrics or billing as if the data were confirmed.

## 8. Transactions, Rollback, and Uncertain Commit Outcomes

A batch can modify millions of rows. Beyond large counts, transaction error-handling policy is crucial:

```mermaid
flowchart TD
    A[Prepare batch] --> B[setAutoCommit false]
    B --> C[addBatch and executeLargeBatch]
    C -->|Success| D[Check long array and count statuses]
    C -->|SQLException| E[Attempt rollback]
    D --> F{Full atomicity required?}
    F -->|Yes| G[Commit after all chunks]
    F -->|No| H[Commit per designed checkpoint]
    G --> I{Commit confirmed?}
    I -->|Yes| J[Report committed result]
    I -->|Unknown| K[Look up status and reconcile]
    E --> L[Log primary error and cleanup errors]
```

Principles:

1. With `autoCommit=true`, multiple SQL statements can confirm independently; never treat `executeLargeBatch()` as making them an atomic transaction automatically.
2. To ensure **all succeed or all roll back**, disable `autoCommit` on the batch's connection, run all operations, and `commit()` at the end.
3. On `BatchUpdateException` or conversion/verification errors, roll back the entire transaction per contract. Read counts for diagnostics, and **do not confuse** them with committed changes.
4. Attach `rollback()` errors to the original exception (e.g., via `addSuppressed()`), never discarding the original `SQLState`/stack trace.
5. Connection drops or timeouts during `commit()` can happen **after the DB already committed**. Never default to blindly retrying a write batch; use `request_id`, deduplication keys, checkpoints, and state lookup before rerunning.
6. Once a transaction has rolled back or a connection has broken, do not reuse the old `PreparedStatement`/batch. Start a fresh unit of work with clean state.

Even when a batch returns all update counts, that **does not** tell you whether `commit()` succeeded. Counts describe DML execution; final durability depends on transaction boundaries.

## 9. JDBC, JDK, and Driver Version Compatibility

`executeLargeBatch()`, `executeLargeUpdate()`, `getLargeUpdateCount()`, and `getLargeUpdateCounts()` were introduced in JDBC 4.2 and are present in modern Java. However, **having a method on the interface is not enough to conclude a driver truly supports large counts**:

- An older driver may lack full support, throwing `SQLFeatureNotSupportedException` or providing an implementation that does not accurately report counts above `int`.
- Some implementations may delegate to the legacy execution path and widen the `int` count to `long`; widening a count already capped at `int` **cannot recover the true value**.
- Databases may impose separate limits, or drivers may behave differently across plain statements, prepared statements, stored procedures, and rewritten batches.
- SQL type, schema, server version, driver flags, and batch settings can all affect actual update counts.

**Migration rule:** if reporting accurate row counts above `Integer.MAX_VALUE` is mandatory, verify against the **real DB + driver + statement shape**, not just whether the Java code compiles. Test using a controlled large-scale environment, or test doubles for accumulation logic paired with an integration test confirming the driver returns true `long` counts in representative cases. Unit tests with mocked large `long[]` arrays verify application logic, **not** whether the driver can actually count over two billion rows.

If the driver lacks large-count support and business logic **only** expects row counts within `int`, you may consider `executeBatch()` after clarifying limits and documenting guarantees; if exact large counts are required, upgrade the driver/DB or change the querying/reporting approach. Never fall back silently to `int[]`.

## 10. Batch Chunking and Performance Tuning

`executeLargeBatch()` addresses **count representational range**, while batch performance still depends on round trips, parameter counts, memory, transaction logs, indexes, locks, and the driver.

| Decision | Benefit | Risk if chosen poorly |
| --- | --- | --- |
| Splitting into chunks of hundreds or thousands of commands | Bounds memory and request size | Too small adds round trips; too large pressures memory |
| Using one `PreparedStatement` with `addBatch()` | Reuses prepared SQL, avoids SQL concatenation | Must bind **all parameters per row** |
| Committing all work after all chunks | Preserves atomicity across the whole job on one DB | Long transaction, large locks and WAL/undo |
| Committing per chunk with checkpoints | Shrinks rollback scope, easy resume | Loses all-or-nothing; requires idempotency and reconciliation |
| Running multiple parallel workers | Can increase throughput | Deadlocks, contention, ordering issues, DB load, duplicate batches |
| Tracking `knownAffectedRows` and unknown separately | Prevents false totals | Needs an alternative check when exact counts are mandatory |

There is no single optimal `chunkSize` for all systems. Start with a relatively small value suited to your workload (e.g., a few hundred commands), measure throughput, transaction duration, DB load, lock waits, memory, and error rates, then tune. Do not increase batch size simply because the API has `Large` in its name.

When using a connection pool, keep in mind that a long transaction holds a connection exclusively for longer, increasing wait times for other requests. For very large datasets, consider partitioned/scoped locking, checkpoints, and background scheduling aligned with consistency requirements.

## 11. Counts Are Not Complete Proof of Business Outcomes

Common misunderstandings:

- **A command with count = `0`**: may mean no record matched `WHERE`, or depend on DB/driver rules for reporting changed rows. Do not infer "SQL failed."
- **`SUCCESS_NO_INFO`**: driver reported command success without knowing row count; never arbitrarily substitute 0 or 1.
- **One statement updating the same row twice in a transaction**: summing update counts may count **two update hits**, not distinct modified rows.
- **`UPDATE products SET quantity = quantity + 100`**: count is the number of **rows**, not the total inventory quantity added.
- **Triggers, stored procedures, and rewritten commands**: driver count reporting can depend on DB/driver and statement type; do not assume counts represent generated business entities.
- **`INSERT` and generated keys**: a large API for update counts does not alter the type of generated keys; when auto-increment keys are needed, use generated-key APIs appropriately and test the driver.
- **`SELECT COUNT(*)`**: this is an SQL aggregate read via `ResultSet.getLong()` (or matching type), **not** an `executeLargeBatch()` result.
- **Update count vs. transaction commit**: counts can be returned before a transaction is rolled back; counts cannot prove durability.

When verifying data after imports or migrations, combine update counts, identifying keys, SQL constraints, and DB reconciliation queries rather than relying on a single sum.

## 12. Integrating Large Counts Into Logging and Observability

Instead of logging only `batch completed = 500`, a background job should collect:

| Metric | Meaning |
| --- | --- |
| `batch_commands_submitted` | Total parameter sets added across runs |
| `batch_chunks_executed` | Number of `executeLargeBatch()` calls |
| `batch_known_affected_rows` | Sum of **non-negative counts** returned by the driver |
| `batch_unknown_count_commands` | Number of entries with `SUCCESS_NO_INFO` |
| `batch_failed_commands` | Number of commands reported `EXECUTE_FAILED` when available |
| `batch_duration_ms` | Batch execution and/or commit duration |
| `batch_retries` | Retry attempts, tied to a stable job key |
| `batch_transaction_outcome` | Committed / rolled back / unknown per actual determined state |

Never log raw SQL with personal data, connection strings containing passwords, or full parameter payloads. On `BatchUpdateException`, capture `SQLState`, vendor code, the `getNextException()` chain, cause, and suppressed exceptions (rollback/close failures) for tracing, logging summary counts rather than flooding logs with millions of elements.

In particular, never report `batch_known_affected_rows` as an exact total when `batch_unknown_count_commands > 0`; reporting UIs/outputs must indicate the missing information.

## 13. Anti-Patterns to Avoid

| Anti-pattern | What is wrong | Better practice |
| --- | --- | --- |
| `long[] counts = (long[]) ps.executeBatch()` | Cannot cast `int[]` to `long[]`; throws `ClassCastException` | Call `ps.executeLargeBatch()` |
| Widening each `int` to `long` and assuming counts > 2B are accurate | Data may already have overflowed in the legacy driver/API | Use large APIs from the source; verify driver support |
| Adding `SUCCESS_NO_INFO` as `-2` | Corrupts the sum | Track unknowns separately |
| Treating `EXECUTE_FAILED` as `0` | Hides failures | Handle `BatchUpdateException`, transactions, and failure state |
| Assuming `getLargeUpdateCounts().length == batchSize` on failure | Driver may stop at the first failure | Inspect error data per driver semantics |
| Treating `executeLargeBatch()` as a transaction | Batching does not automatically provide all-or-nothing | Manage `autoCommit`/`commit`/`rollback` |
| Retrying batch right after `commit()` timeout | Risks duplicate data | Use idempotency keys, checkpoints, and reconciliation |
| Setting chunk size = several million because large counts are wanted | Increases memory, locks, and latency | Choose chunk size suited to load and requirements |
| Testing only small counts like 0/1 | Fails to catch overflow sums and `-2`/`-3` handling | Test counts > `int`, unknown, failed, overflow |
| Confusing counts with distinct entities | A single row may be touched multiple times | Define metrics clearly per command and business outcome |

## 14. Testing Large-Count APIs

Testing should have two layers: **unit tests** for counting logic and **integration tests** against a real DB/driver to confirm large-count reporting and transaction behavior.

### 14.1. Unit Test With Large Values

```java
import java.sql.Statement;

long[] counts = {
        2_500_000_000L,
        Statement.SUCCESS_NO_INFO,
        1_200_000_000L
};

long known = 0L;
int unknown = 0;
for (long count : counts) {
    if (count >= 0L) known = Math.addExact(known, count);
    else if (count == Statement.SUCCESS_NO_INFO) unknown++;
}

assert known == 3_700_000_000L;
assert unknown == 1;
```

`assert` takes effect only when `-ea` is enabled; in real tests, use your testing framework's assertions. The snippet demonstrates two individual counts larger than or near `int` range summing safely into `long` while `SUCCESS_NO_INFO` is tracked separately.

### 14.2. Integration Test Matrix

| Scenario | What to verify |
| --- | --- |
| Batch succeeds, all counts known | `long[]` matches element count/order; row counts match after commit |
| Driver returns `SUCCESS_NO_INFO` | Logic does not falsely report an exact total |
| One command fails and driver stops | `BatchUpdateException.getLargeUpdateCounts()` may be truncated; transaction rolls back |
| Driver continues after failing command | `EXECUTE_FAILED` appears at the right position per driver; rollback works |
| Null input or `CHECK` violation | `SQLException` preserved; no partial commit when atomicity is required |
| Transaction spans multiple chunks | Failure in a later chunk rolls back earlier chunks sharing the transaction |
| Commit per chunk | Checkpoints record committed chunks and retries do not duplicate business work |
| Connection lost during commit | Outcome marked uncertain; job key/reconciliation resolves state |
| Driver lacks large API support | Application reports limitation clearly or uses an approved fallback path |
| Count exceeds `Integer.MAX_VALUE` | Verify real `long` counts on sufficiently large workload/DB if strictly required |

Run tests with the exact driver version, DB, batch rewrite configuration, and transaction isolation expected in deployment. Generating over two billion rows just for tests can be prohibitive; at minimum, unit tests must verify `long` arithmetic, and if the product guarantees support for multi-billion counts, gather integration evidence appropriate to your infrastructure or vendor. Never cite a mocked `long[]` test as proof that the driver can return real counts above two billion.

## 15. Practice Exercises

**Exercise 1 — Choosing an API:** A job runs three `UPDATE` statements, each potentially affecting three billion rows. Choose `Statement.executeBatch()` or `Statement.executeLargeBatch()`? Explain the return type and why a tiny statement count does not make `int[]` safe.

**Exercise 2 — Summing counts:** Given `[2_400_000_000L, -2L, 0L, 15L]`, calculate the sum of rows with known counts, the count of commands that succeeded with unknown counts, and how to display a report without falsely claiming the final sum is complete.

**Exercise 3 — Mid-batch failure:** With 5 commands, the driver stops at command 3 and throws `BatchUpdateException`. Describe how to read `getLargeUpdateCounts()`, handle rollback, and why you must not believe the first commands committed.

**Exercise 4 — Migrating code:** Convert a `PreparedStatement.executeBatch()` feature returning `int[]` to the large API. List required changes across variables, return types, totals, logging, `BatchUpdateException` handling, tests, and driver verification.

**Exercise 5 — Chunking:** An import of 200,000 records is split into 500-command chunks. If full atomicity is required, where should `commit()` go? If committing per chunk, how do you design checkpoints and idempotency to resume after a failure at chunk 250?

Hint: Large counts do not replace transactions; track unknowns separately; preserve the original exception if rollback fails; for uncertain commit outcomes, check via a stable job key before retrying.

## 16. Implementation Checklist

1. Did you distinguish the number of commands in a batch from the number of rows affected by each command?
2. Whenever an update count might exceed `Integer.MAX_VALUE`, did you use `executeLargeUpdate()` or `executeLargeBatch()` accordingly?
3. Do return values, DTOs, and summation use `long`/`long[]` end to end without implicit narrowing to `int`?
4. Did you distinguish counts `>= 0`, `SUCCESS_NO_INFO`, and `EXECUTE_FAILED`?
5. For `BatchUpdateException`, did you prefer `getLargeUpdateCounts()`, account for stop/continue semantics, and inspect `SQLState`/`nextException`?
6. Are all `PreparedStatement` parameter sets bound **completely for every entry**, avoiding leftover values from prior rows?
7. Are batches split into controlled chunks, with performance and DB/pool impact measured?
8. Do `commit`/`rollback` boundaries reflect whether full or per-chunk atomicity is required?
9. For ambiguous commit errors or retries, do you have idempotency keys/checkpoints and a reconciliation path?
10. Have you unit-tested count summation with large values and verified support on the real DB/driver?

In **JDBC**, the large batch API is not a "huge batch size" mode: it is how you **hold affected row counts as `long` at every step**. By picking `executeLargeBatch()`, reading `getLargeUpdateCounts()`, handling `SUCCESS_NO_INFO`/`EXECUTE_FAILED`, and combining them with transactions and driver testing, an application can report batch update results accurately within the capabilities your DBMS and driver actually support.
