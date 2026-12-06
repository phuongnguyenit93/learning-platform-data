# Reusing Parameter Sets Without Corrupting Individual Record Data in JDBC

## 1. The Problem: One `PreparedStatement`, Many Different Data Sets

In **JDBC**, batch processing lets an application submit many similar SQL operations through one `PreparedStatement` instead of executing them row by row. This is useful when importing customer lists, writing invoice lines, or updating inventory in bulk. `DataSource` supplies connections, `PreparedStatement` accepts parameters, and `executeBatch()` tells the driver to execute the queued operations.

The benefit of **reusing the same `PreparedStatement`** is avoiding re-preparing the SQL statement for each record and gaining opportunities to reduce round trips between Java and the database. However, that very reuse introduces an easily overlooked risk: **parameters from a previous record can be retained if the next record fails to bind all positions**.

For example, a customer import command has parameters `(code, name, email, credit_limit, registered_on)`:

| Record | Code | Name | Email | Credit limit | Registered on |
| --- | --- | --- | --- | --- | --- |
| A | `KH-01` | `Lan` | `lan@example.test` | `1000.00` | `2026-01-10` |
| B | `KH-02` | `Minh` | **SQL `NULL`** | `0.00` | `2026-01-11` |
| C | `KH-03` | `Mai` | `mai@example.test` | **SQL `NULL`** | `2026-01-12` |

If the program only calls `setString(3, email)` when `email` is non-null, position 3 for record B **is never reset**. Depending on state and driver, record A's email can accidentally be reused for B. Similarly, skipping the credit limit parameter on record C can leak B's credit limit into C. The central takeaway of this lesson is: **each call to `addBatch()` must represent a complete, data-independent parameter set**.

## 2. Parameter Lifecycle of a `PreparedStatement`

Suppose we have a parameterized SQL statement:

```sql
INSERT INTO customer_imports (
    external_ref, full_name, email, credit_limit, registered_on
) VALUES (?, ?, ?, ?, ?);
```

`?` placeholders are numbered starting from **1** in JDBC. A standard loop looks like this:

```java
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    for (CustomerInput row : rows) {
        ps.clearParameters();       // Clear current parameter bindings.
        ps.setString(1, row.externalRef());
        ps.setString(2, row.fullName());

        if (row.email() == null) {
            ps.setNull(3, Types.VARCHAR);
        } else {
            ps.setString(3, row.email());
        }

        if (row.creditLimit() == null) {
            ps.setNull(4, Types.DECIMAL);
        } else {
            ps.setBigDecimal(4, row.creditLimit());
        }

        ps.setDate(5, java.sql.Date.valueOf(row.registeredOn()));
        ps.addBatch();              // Add the newly prepared parameter set.
    }

    int[] counts = ps.executeBatch();
}
```

This snippet illustrates code inside a method that already has `connection`, `sql`, `rows`, and appropriate imports; Section 5 presents a complete example with transaction management.

Each operation has a distinct role:

| API | Effect | What it does **not** do |
| --- | --- | --- |
| `setString`, `setInt`, `setBigDecimal`, ... | Assigns a value to the **current parameter set** by index. | Does not automatically add a row to the batch. |
| `setNull(index, sqlType)` | Assigns **SQL `NULL`** to a parameter with an explicit SQL type. | Not equivalent to skipping the parameter binding. |
| `clearParameters()` | Clears parameter values currently bound for the next entry. | **Does not remove** operations already added via `addBatch()`. |
| `addBatch()` | Adds the current parameter set as a batch entry per JDBC contract. | Does not execute the `INSERT` statement immediately. |
| `executeBatch()` | Submits queued batch entries for execution and returns update status. | Does not automatically `commit()` if the connection has `autoCommit=false`. |
| `clearBatch()` | Clears **unexecuted commands/parameter sets waiting in the batch**. | Does not roll back SQL statements already executed. |

Under the JDBC API model, each `addBatch()` adds **the parameter value set bound at that moment**. Subsequent `setXXX()` calls prepare the next set and do not mutate previously added sets. For binary data, LOBs, or streams, drivers may defer reading contents; in those cases, manage data-source lifetimes carefully as covered in Section 8.

```mermaid
flowchart TD
    A[Receive record i] --> B[clearParameters]
    B --> C[Bind all positions 1..N]
    C --> D[addBatch: queue set i]
    D --> E{Batch size reached?}
    E -- No --> F[Receive record i+1]
    F --> B
    E -- Yes --> G[executeBatch]
    G --> H[Check update counts]
    H --> I[Continue next batch or commit]
```

## 3. Two Common Ways Individual Record Data Gets Mixed Up

### 3.1. Binding Only When Non-Null Without Clearing Old Bindings

```java
// WRONG: parameter 3 of the next row may retain the previous row's email.
for (CustomerInput row : rows) {
    ps.setString(1, row.externalRef());
    ps.setString(2, row.fullName());

    if (row.email() != null) {
        ps.setString(3, row.email());
    }

    ps.addBatch();
}
```

When `email == null`, `setString(3, ...)` is skipped rather than **explicitly requesting SQL `NULL`**. If the `PreparedStatement` already held an old value at that position, the new row can inherit the wrong value. If the parameter had never been bound, the driver may report a missing-parameter error. Either outcome is unacceptable.

**Correct:** set `NULL` explicitly and bind every position for every row:

```java
ps.clearParameters();
ps.setString(1, row.externalRef());
ps.setString(2, row.fullName());
if (row.email() == null) {
    ps.setNull(3, Types.VARCHAR);
} else {
    ps.setString(3, row.email());
}
// Bind all remaining parameters before addBatch().
```

`clearParameters()` acts as a helpful **safety guardrail**: if a developer accidentally forgets to bind a position, the driver has a chance to catch the unbound parameter instead of silently reusing the prior row's value. Still, **`clearParameters()` alone is not enough**; you must explicitly bind every position, including `NULL`, for every record.

### 3.2. Confusing `clearParameters()` With `clearBatch()`

```java
ps.setString(1, "KH-01");
// ... other positions ...
ps.addBatch();

ps.clearParameters(); // Correct: prepares a new set while KH-01 stays queued in the batch.
ps.setString(1, "KH-02");
// ... other positions ...
ps.addBatch();

// Calling ps.clearBatch() here would DISCARD BOTH queued entries,
// so do not call it intending only to clear KH-02's bindings.
```

`executeBatch()` completes execution and clears the queued command list per the JDBC contract. Normally you do not need `clearBatch()` after each **successful** `executeBatch()`. `clearBatch()` is useful when actively discarding an unsent batch, e.g., when input validation fails and the program decides to drop pending entries. It **does not replace** `Connection.rollback()` once statements have executed inside a transaction.

## 4. `NULL`, Data Types, and Normalization Rules Before Batching

For nullable columns, distinguish the following cases:

| Java value | Intended meaning | JDBC binding |
| --- | --- | --- |
| `""` (empty string) | True empty string, if the DBMS distinguishes it from `NULL`. | `setString(index, "")`. |
| `"   "` (whitespace only) | String of spaces; whether to trim depends on business logic. | `setString(index, value)` or intentional normalization. |
| `null` for a `VARCHAR` column | SQL `NULL`. | `setNull(index, Types.VARCHAR)`. |
| `BigDecimal.ZERO` | Numeric value `0`. | `setBigDecimal(index, BigDecimal.ZERO)`. |
| `null` for a `DECIMAL` column | No limit (SQL `NULL`), **not `0`**. | `setNull(index, Types.DECIMAL)`. |

Some DBMSs have specific rules for empty strings (for example, Oracle may treat empty character strings as `NULL`). Examples in this lesson use **PostgreSQL**, where the two values are distinct; never assume every DBMS handles them identically.

Use setters matching the SQL type: `setBigDecimal()` for money or exact decimals, `setDate()` for `DATE`, `setLong()` for `BIGINT`. Using `setObject(index, value, sqlType)` is also an option when the SQL type is explicit and supported by the driver. Avoid sending monetary amounts as locale-formatted strings expecting the DBMS to cast them inside a large batch: conversion errors are harder to isolate and can abort the entire batch.

**Clean data deliberately before calling `addBatch()`:** for instance, customer codes may need whitespace trimmed at both ends, whereas display names may need to be preserved verbatim. Never silently truncate lengths, swap `null` for empty strings, or turn `0` into `NULL` just to "help the batch succeed." Those mutations corrupt data semantically even when JDBC throws no errors.

## 5. Complete Example: Safe Bulk Customer Import

Suppose a PostgreSQL database has the following table:

```sql
CREATE TABLE customer_imports (
    external_ref  VARCHAR(40) PRIMARY KEY,
    full_name     VARCHAR(120) NOT NULL,
    email         VARCHAR(200),
    credit_limit  NUMERIC(12, 2),
    registered_on DATE NOT NULL
);
```

Each customer has five values matching the exact five `?` placeholders. `email` and `credit_limit` allow SQL `NULL`; the remaining columns are mandatory. The code uses Java 17+, one `DataSource`, one `PreparedStatement`, and **one transaction wrapping all small batches**.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Types;
import java.time.LocalDate;
import java.util.List;
import java.util.Objects;

public final class CustomerBatchImporter {
    private final DataSource dataSource;

    public CustomerBatchImporter(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    public record CustomerInput(
        String externalRef,
        String fullName,
        String email,
        BigDecimal creditLimit,
        LocalDate registeredOn
    ) {}

    private static final String INSERT_SQL =
        "INSERT INTO customer_imports " +
        "(external_ref, full_name, email, credit_limit, registered_on) " +
        "VALUES (?, ?, ?, ?, ?)";

    public int insertAll(List<CustomerInput> input, int batchSize)
            throws SQLException {
        Objects.requireNonNull(input, "input");
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be > 0");
        }

        // Read a snapshot copy of the list; record and sample values are immutable.
        List<CustomerInput> rows = List.copyOf(input);
        for (CustomerInput row : rows) {
            validate(row);
        }
        if (rows.isEmpty()) {
            return 0;
        }

        try (Connection connection = dataSource.getConnection()) {
            // This service owns its own transaction rather than joining an existing one.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Connection is not initially in auto-commit mode");
            }
            connection.setAutoCommit(false);

            try {
                int saved = 0;
                int pending = 0;

                try (PreparedStatement statement =
                        connection.prepareStatement(INSERT_SQL)) {

                    for (CustomerInput row : rows) {
                        statement.clearParameters();
                        bindRow(statement, row);  // Bind all 5 parameters.
                        statement.addBatch();
                        pending++;

                        if (pending == batchSize) {
                            checkUpdateCounts(statement.executeBatch(), pending);
                            saved += pending;
                            pending = 0;
                        }
                    }

                    if (pending > 0) {
                        checkUpdateCounts(statement.executeBatch(), pending);
                        saved += pending;
                    }
                }

                // Commit only after all batches and checks succeed.
                connection.commit();
                return saved;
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

    private static void validate(CustomerInput row) {
        Objects.requireNonNull(row, "customer row");
        if (row.externalRef() == null || row.externalRef().isBlank()
                || row.fullName() == null || row.fullName().isBlank()
                || row.registeredOn() == null) {
            throw new IllegalArgumentException("Missing required data");
        }
    }

    private static void bindRow(PreparedStatement statement, CustomerInput row)
            throws SQLException {
        statement.setString(1, row.externalRef());
        statement.setString(2, row.fullName());

        if (row.email() == null) {
            statement.setNull(3, Types.VARCHAR);
        } else {
            statement.setString(3, row.email());
        }

        if (row.creditLimit() == null) {
            statement.setNull(4, Types.DECIMAL);
        } else {
            statement.setBigDecimal(4, row.creditLimit());
        }

        statement.setDate(5, Date.valueOf(row.registeredOn()));
    }

    private static void checkUpdateCounts(int[] counts, int expected)
            throws SQLException {
        if (counts.length != expected) {
            throw new SQLException("Batch result count does not match record count");
        }

        for (int i = 0; i < counts.length; i++) {
            int count = counts[i];
            if (count == Statement.EXECUTE_FAILED) {
                throw new SQLException("Batch failed at position " + i);
            }
            if (count != 1 && count != Statement.SUCCESS_NO_INFO) {
                throw new SQLException("Unexpected update count: " + count);
            }
        }
    }
}
```

**Explanation of key design choices:**

- `bindRow()` is forced to bind **all 5 positions** on every iteration; never write `if (x != null) setXXX(...)` while omitting the `null` branch.
- `clearParameters()` clears current bindings right before binding a new set; parameter sets already passed to `addBatch()` are preserved.
- `List.copyOf(input)` prevents another thread from adding or removing elements in the source list mid-import. It is a **shallow** copy; this assumes `CustomerInput`, `String`, `BigDecimal`, and `LocalDate` are not mutated after being placed in the list.
- Each `executeBatch()` processes only currently pending entries. Batching in chunks **does not** mean committing per chunk: all operations stay in the same transaction until `connection.commit()`.
- Before committing, the code validates each batch's results: for single-row `INSERT`, `1` is the expected affected row count; `SUCCESS_NO_INFO` means the driver reported success without a concrete row count. Because the example accepts `SUCCESS_NO_INFO`, `insertAll()`'s return value represents **the number of records queued and reported successful under the batch contract**, not rows independently verified via `SELECT`.
- If an error occurs—even after several `executeBatch()` calls succeeded—the code calls `rollback()` on the whole transaction. If rollback fails, the original error is preserved with the rollback failure attached via `addSuppressed()`.

In applications supporting multiple DBMSs, check `DatabaseMetaData.supportsBatchUpdates()` and verify driver behavior. The example assumes a driver supporting `PreparedStatement` batching without silently falling back to row-by-row execution.

## 6. Testing With Interleaved `NULL` Values

Once `dataSource` is configured, call the service as follows:

```java
CustomerBatchImporter importer = new CustomerBatchImporter(dataSource);

int imported = importer.insertAll(List.of(
    new CustomerBatchImporter.CustomerInput(
        "KH-01", "Lan", "lan@example.test",
        new BigDecimal("1000.00"), LocalDate.parse("2026-01-10")),
    new CustomerBatchImporter.CustomerInput(
        "KH-02", "Minh", null,
        new BigDecimal("0.00"), LocalDate.parse("2026-01-11")),
    new CustomerBatchImporter.CustomerInput(
        "KH-03", "Mai", "mai@example.test",
        null, LocalDate.parse("2026-01-12")),
    new CustomerBatchImporter.CustomerInput(
        "KH-04", "Hà", null,
        null, LocalDate.parse("2026-01-13"))
), 2);

System.out.println("Records reported successful: " + imported);
```

This runs **two small batches**, two entries each, on the same `PreparedStatement`. Query the table back to verify the actual data in PostgreSQL:

```sql
SELECT external_ref, full_name, email, credit_limit, registered_on
FROM customer_imports
ORDER BY external_ref;
```

| Code | Expected email result | Expected credit limit result |
| --- | --- | --- |
| `KH-01` | `lan@example.test` | `1000.00` |
| `KH-02` | SQL `NULL` | `0.00` |
| `KH-03` | `mai@example.test` | SQL `NULL` |
| `KH-04` | SQL `NULL` | SQL `NULL` |

The critical checks are that `KH-02` **does not receive `KH-01`'s email**, `KH-03` **does not receive `KH-02`'s `0.00` limit**, and `KH-04` inherits neither email nor credit limit from earlier records. To distinguish `NULL` from real values when reading back via JDBC, verify `rs.getString("email") == null` and `rs.getBigDecimal("credit_limit") == null`.

If the import is run again with the same `external_ref`, the `PRIMARY KEY` constraint fails with a duplicate key error. In that case, **do not treat retrying the same batch as safe by default**; idempotent ingestion requires an explicit business key and upsert/reconciliation policy.

## 7. Reading `executeBatch()` and Handling Batch Errors

`executeBatch()` returns `int[]` containing update results per the JDBC contract. Beyond non-negative affected row counts, recognize two `Statement` constants:

| Result | Constant value | Interpretation |
| --- | --- | --- |
| `1`, `2`, `0`, ... | Non-negative affected row count | Specific meaning depends on `INSERT`, `UPDATE`, `DELETE`, and business rules. |
| `Statement.SUCCESS_NO_INFO` | `-2` | Command succeeded, but the driver could not supply the affected row count. |
| `Statement.EXECUTE_FAILED` | `-3` | Command failed; typically appears in `BatchUpdateException` results when the driver continues processing after an error. |

For per-customer `INSERT`, `1` is typically expected; for a conditional `UPDATE`, `0` can be a business signal such as record not found or condition unmet. **Do not apply one update-count validation rule across all SQL types.** The rule in Section 5 applies only to single-row `INSERT`s.

When an entry causes an SQL error, the driver throws `BatchUpdateException` (a subclass of `SQLException`). Per JDBC, a driver may **stop at the failing element** or **continue with remaining elements**. Thus `getUpdateCounts()` may contain counts for successes prior to the error, or entries for multiple elements including `EXECUTE_FAILED`.

```java
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.Statement;

try {
    int[] counts = statement.executeBatch();
    // Validate counts under the current SQL statement's policy.
} catch (BatchUpdateException batchError) {
    int[] partialCounts = batchError.getUpdateCounts();
    for (int i = 0; i < partialCounts.length; i++) {
        int count = partialCounts[i];
        if (count == Statement.EXECUTE_FAILED) {
            System.err.println("Failing entry reported at batch index: " + i);
        }
    }
    // Propagate error to the transaction boundary to roll back; do not commit successes.
    throw batchError;
}
```

The counts array may not pinpoint every failing record identically across all drivers, especially when a driver optimizes by rewriting the batch into one large SQL statement. For diagnostics, applications should track **original record positions and relative positions within each batch** (without necessarily logging sensitive data). Never rely on reported positions to selectively commit remaining parts if business logic demands *all-or-nothing*.

After `BatchUpdateException`, **do not blindly continue reusing the `PreparedStatement` and stale bindings**. The safe pattern in Section 5 closes the statement, rolls back the whole transaction, and lets the service layer decide whether to retry a fresh transaction. Rollback failures must be recorded separately; when connection loss strikes at `commit()`, success state may be undetermined.

## 8. Reference Parameters, Streams, and Mutable Data

With `String`, `BigDecimal`, `LocalDate`, and immutable values, binding in a loop and calling `addBatch()` is straightforward. When binding large payloads or mutable objects, take extra care:

- `setBinaryStream()`, `setCharacterStream()`, or LOB APIs may let the driver read data **later**, during `executeBatch()`. Never close a stream right after `addBatch()` if the driver still needs to read it; nor should you reuse an already consumed stream across multiple entries.
- If the input list contains byte arrays, streams, or mutable objects, `List.copyOf()` **does not deep-copy** their contents. To keep a record safe from mutation by another thread, take an appropriate snapshot for that type and manage resource lifetimes until the driver finishes.
- Some drivers do not support combining batches with streams/LOBs, or support them with limitations. When unsupported, handle `SQLException`/`SQLFeatureNotSupportedException`, consult driver docs, and choose a tested execution approach.
- Never reuse one `InputStream` instance across multiple positions just because you reuse the same `PreparedStatement`; the stream cursor may already be at EOF.

For large payloads, sometimes the better option is **not to use JDBC batching for stream columns**, instead writing record by record inside a transaction or using a DBMS bulk loading mechanism. Base this choice on driver limits, payload sizes, and business guarantees.

## 9. Choosing Batch Size Without Trading Away Correctness

There is no single optimal batch size for all environments. You can start testing with tens or hundreds of entries per `executeBatch()` call, then measure throughput, latency, memory, lock hold times, and error handling on your actual driver/DBMS. `batchSize` in the example controls **when to flush a batch**, not **when to commit**.

| Implementation | Characteristics | Risks to control |
| --- | --- | --- |
| Row-by-row `executeUpdate()` | Easy to isolate failing row; many driver/DB calls. | Slow for many rows; still needs a transaction for atomicity. |
| Unchunked batch | Fewer `executeBatch()` calls. | Huge batches consume heavy memory and complicate diagnostics. |
| Chunked batch, **single commit** | Balances batch size while preserving all-or-nothing. | Transaction may hold resources/locks long on massive imports. |
| Chunked batch, **commit per batch** | Shorter transactions and can persist partial progress. | Loses atomicity for the whole list; requires resume, retry, and deduplication policies. |

If generated keys are needed for each record in a batch, verify `getGeneratedKeys()` capability, ordering, and completeness on your specific driver. Never infer IDs from update counts, and never assume every driver returns all keys in exact order after batch optimizations.

## 10. Integration Test Checklist for Parameter Leakage Bugs

An integration test suite should run against a real DBMS and driver using a dataset with alternating values to catch parameter carryover bugs:

| Scenario | Expectation |
| --- | --- |
| Row 1 has email, row 2 has `null` email | Row 2 receives SQL `NULL`, not row 1's email. |
| Row 2 has limit `0`, row 3 has `null` limit | Row 3 receives SQL `NULL`, not `0`. |
| Two rows have the same type with different values | Each row retains the exact value bound at its own `addBatch()`. |
| Row count not divisible by `batchSize` | Final elements still execute via the trailing flush. |
| Row count equals `batchSize` | No empty extra batch or duplicate insert occurs. |
| One entry violates a unique key | Throws error and rolls back the entire transaction under all-or-nothing policy. |
| `executeBatch()` reports `SUCCESS_NO_INFO` | Does not treat `-2` as negative affected rows or error; validates per policy. |
| An entry fails mid-batch | Classifies `BatchUpdateException` without assuming identical count-array shapes across all drivers. |
| Inserting accented characters, spaces, and decimals | Values read back semantically intact without unrequested trimming or rounding. |
| Batching binary data or streams | Each entry reads its proper source without reusing closed or exhausted streams. |

To truly verify, **read the data back via `ResultSet`** after commit, match by `external_ref`, and compare every column; checking `executeBatch()` alone does not prove values mapped properly. For rolled-back transactions, confirm the table contains no leftover partial writes. When upgrading drivers or enabling batch rewrite features, rerun this test suite to catch new behavioral differences.

## 11. Rules to Remember

In JDBC batching, **reusing a `PreparedStatement` does not mean reusing the previous record's data**. Before every `addBatch()`, bind every parameter position with the proper SQL type, explicitly use `setNull()` for missing values, and consider calling `clearParameters()` to prevent stale values from leaking. Clearly distinguish `clearParameters()` from `clearBatch()`, inspect `executeBatch()` results, handle `BatchUpdateException`, and wrap everything in a transaction when all-or-nothing semantics are required. When using streams/LOBs or drivers with batch optimizations, test specifically to confirm **per-record** data stays intact even when SQL runs without error.
