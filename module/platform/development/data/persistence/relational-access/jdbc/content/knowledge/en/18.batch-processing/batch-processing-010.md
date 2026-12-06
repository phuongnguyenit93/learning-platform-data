# Coordinating Batches With Generated Keys and Portability Checks in JDBC

In the **Batch Processing** chapter, `PreparedStatement.addBatch()` and `executeBatch()` help reduce round trips between a Java application and a database when inserting or updating many records. Yet real requirements are often more involved than "run 100 `INSERT` statements": after inserting, the application frequently needs the **database-generated keys** to insert child records or associate those keys back with the input objects.

JDBC offers `getGeneratedKeys()`, yet when combined with batching, **whether keys are returned, how many keys come back, result ordering, and error behavior depend on the driver and database management system**. Even if a driver advertises support for both batching and generated keys, that does not guarantee each key can be paired with each input element by array index.

This lesson shows how to use the standard `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet` APIs, check capabilities with `DatabaseMetaData`, handle `BatchUpdateException`, control transactions, and choose a portable strategy when exact per-record key matching is required.

## 1. The Problem: Batch `INSERT` Needing Each Element's ID

Suppose there is a customer table with a database-generated primary key:

```sql
CREATE TABLE customer (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_code VARCHAR(64) NOT NULL UNIQUE,
    email        VARCHAR(255) NOT NULL
);
```

`GENERATED ALWAYS AS IDENTITY` is standard SQL syntax supported by many DBMSs; databases such as MySQL or SQLite may require different syntax for auto-generated keys. The `request_code` column is an **application-generated correlation code, not an auto-generated key**; it allows looking up the exact record when batch key mapping is unreliable.

Three input items:

| Input index | `request_code` | `email` |
| --- | --- | --- |
| 0 | `req-A` | `an@example.com` |
| 1 | `req-B` | `binh@example.com` |
| 2 | `req-C` | `chi@example.com` |

The DB might generate IDs such as `101`, `105`, and `108`. This is only an example: IDs need not be contiguous due to sequences, rolled-back transactions, or concurrent inserts.

Distinguish two **different** requirements:

1. **Retrieving the list of returned keys:** you can iterate rows in `getGeneratedKeys()`'s `ResultSet` when the driver supports it.
2. **Determining the exact ID of `req-B`:** requires a guaranteed mapping between **result rows and input elements**, or using a correlation code stored in the data; having the key count equal the input count **is not enough** to prove positional correspondence.

Mismatching an ID can cause the application to attach invoices, addresses, or transactions to the wrong customer without any SQL statement throwing an error.

## 2. Basic Batch Mechanics in `PreparedStatement`

With parameterized SQL, the application sets values for each parameter set and calls `addBatch()`. `executeBatch()` submits the queued statements for the DB/driver to execute and returns affected row counts:

```java
String sql = """
        INSERT INTO customer (request_code, email)
        VALUES (?, ?)
        """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, "req-A");
    ps.setString(2, "an@example.com");
    ps.addBatch();

    ps.setString(1, "req-B");
    ps.setString(2, "binh@example.com");
    ps.addBatch();

    int[] counts = ps.executeBatch();
}
```

`addBatch()` adds the current parameter set to the batch; it **does not execute the `INSERT`**. `executeBatch()` is what sends/executes the operations and returns results. Batching does not implicitly create an atomic transaction, as commit behavior depends on `autoCommit`, the DB, and the transaction management layer. For a logically related group of records, define a transaction wrapping the entire batch.

Do not confuse `clearParameters()` with `clearBatch()`:

- `clearParameters()` clears the parameter values bound to `PreparedStatement`; it does not delete parameter sets already added to the batch.
- `clearBatch()` clears the pending execution queue; it **does not roll back** statements already executed in the DB.
- Calling either after every `addBatch()` is normally unnecessary, provided all required `?` positions are rebound cleanly for the next element.

## 3. Requesting Generated Keys When Preparing the Statement

To receive generated keys, request them when creating the `PreparedStatement`:

```java
String sql =
        "INSERT INTO customer (request_code, email) VALUES (?, ?)";

// Option A: ask the driver to return generated keys using its default mechanism.
PreparedStatement a = connection.prepareStatement(
        sql, Statement.RETURN_GENERATED_KEYS);

// Option B: request the id column explicitly by name.
PreparedStatement b = connection.prepareStatement(
        sql, new String[] {"id"});

// Option C: request the 1st table column, not the 1st ? parameter.
PreparedStatement c = connection.prepareStatement(
        sql, new int[] {1});
```

These three statements merely illustrate the overloads and must be closed in real code. **Do not prepare all three** for one batch "just to be safe." Choose the one overload verified on your project's driver:

| Overload | Meaning | Portability note |
| --- | --- | --- |
| `prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)` | Requests driver-determined generated keys | Columns and `ResultSet` shape can vary |
| `prepareStatement(sql, new String[]{"id"})` | Requests returning column `id` | Driver may not support explicit column name requests |
| `prepareStatement(sql, new int[]{1})` | Requests column 1 of the target table | Depends on schema column order and driver support |

For ID generation, requesting by **column name** expresses intent clearly, though it must be tested. Some drivers only support default `RETURN_GENERATED_KEYS`; others require explicit column names. Indices in `columnIndexes` refer to **table column indices**, not `?` parameter positions.

After `executeBatch()`, call `ps.getGeneratedKeys()` to read the keys returned by the driver:

```java
int[] counts = ps.executeBatch();

try (ResultSet keys = ps.getGeneratedKeys()) {
    while (keys.next()) {
        long id = keys.getLong(1);
        if (keys.wasNull()) {
            throw new SQLException("Driver returned NULL key");
        }
        System.out.println("Returned key: " + id);
    }
}
```

This snippet assumes `ps` was prepared with key retrieval enabled and `id` is compatible with `long`. It **prints the list of keys** without associating each ID with its `request_code`. `getGeneratedKeys()` is not a universal input-to-key mapping mechanism across all batches.

## 4. Checking Driver Support Before Relying on Batch + Keys

`DatabaseMetaData` exposes two useful checks:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public static void inspectSupport(DataSource dataSource)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        DatabaseMetaData meta = connection.getMetaData();

        System.out.println("Batch: " + meta.supportsBatchUpdates());
        System.out.println(
                "Generated keys: " + meta.supportsGetGeneratedKeys());
        System.out.println("DB: " + meta.getDatabaseProductName()
                + " " + meta.getDatabaseProductVersion());
        System.out.println("Driver: " + meta.getDriverName()
                + " " + meta.getDriverVersion());
    }
}
```

- `supportsBatchUpdates()` indicates the driver declares support for batch updates.
- `supportsGetGeneratedKeys()` indicates the driver declares support for retrieving generated keys.
- Both returning `true` is only a **prerequisite to consider**, not proof that batching yields **all keys, in exact order**, or supports specific column names.

Even when metadata returns `true`, a driver can still throw `SQLFeatureNotSupportedException`, `SQLException`, or return fewer keys for certain statements or configurations. No standard JDBC metadata check guarantees **that rows returned by `getGeneratedKeys()` will always correspond 1-to-1 in order with `addBatch()` positions** across all DBMSs.

If the application requires exact key pairing, verify thoroughly via a **round-trip test** on your exact DB, driver version, column types, and batch configuration, and check the driver documentation for its stated guarantees.

## 5. Reading `executeBatch()` and `BatchUpdateException` Correctly

The return value of `executeBatch()` is an `int[]` array. When the batch succeeds, each element describes the result of a command in the batch (normally in insertion order); **values are not necessarily always positive**.

| Update result | Meaning |
| --- | --- |
| `0`, `1`, `2`, ... | Affected row count reported by the driver |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Command succeeded, but the driver could not report a row count |
| `Statement.EXECUTE_FAILED` (`-3`) | Command reported failed in batch results; often seen in `BatchUpdateException` if the driver continues after an error |

`SUCCESS_NO_INFO` **is not an error** and does not mean "0 rows." If you must verify that every `INSERT` affected exactly one row, `-2` means the driver did not confirm that number; pick another verification policy.

When a command in the batch fails, `executeBatch()` typically throws `BatchUpdateException`:

```java
import java.sql.BatchUpdateException;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.Arrays;

try {
    int[] counts = ps.executeBatch();
    System.out.println(Arrays.toString(counts));
} catch (BatchUpdateException failure) {
    int[] partial = failure.getUpdateCounts();
    System.err.println("Batch counts: " + Arrays.toString(partial));
    System.err.println("SQLState: " + failure.getSQLState());
    System.err.println("Vendor code: " + failure.getErrorCode());

    for (int n : partial) {
        if (n == Statement.EXECUTE_FAILED) {
            System.err.println("A batch command was reported failed");
        }
    }
    throw failure;
}
```

In this example, `ps` is a `PreparedStatement` with a queued batch. Depending on the driver, after an error:

- **Stop at the failing statement:** `getUpdateCounts()` may contain only results of commands **that ran before** the failing one.
- **Continue after error:** the array may contain an element for every command, with `EXECUTE_FAILED` at failing positions.
- Commands executed before the error occurred may have modified data inside the transaction; **catching the exception does not automatically roll them back**.

For very large batches or when `long` counts are needed, JDBC offers `executeLargeBatch()` and `BatchUpdateException.getLargeUpdateCounts()`. Actual implementation support and limits must still be verified on your current driver.

## 6. JDBC Example: Batch Insert, Count Validation, and Key Collection

The example below executes a batch inside a method-owned transaction. It returns two **separate** collections: `updateCounts` and the keys in **the order returned by the driver**. It **does not** assert that key at index `i` belongs to input at index `i`.

```java
import java.sql.BatchUpdateException;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.Statement;
import java.util.ArrayList;
import java.util.List;
import javax.sql.DataSource;

public final class BatchCustomerRepository {
    public record BatchOutcome(int[] updateCounts, List<Long> returnedKeys) {}

    private final DataSource dataSource;

    public BatchCustomerRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public BatchOutcome insertBatch(List<CustomerInput> inputs)
            throws SQLException {
        if (inputs.isEmpty()) {
            return new BatchOutcome(new int[0], List.of());
        }

        String sql = """
                INSERT INTO customer (request_code, email)
                VALUES (?, ?)
                """;

        try (Connection connection = dataSource.getConnection()) {
            // Example owns a fresh Connection rather than joining a transaction
            // managed by a caller or framework.
            if (!connection.getAutoCommit()) {
                throw new SQLException("Example requires initial autoCommit=true");
            }
            DatabaseMetaData meta = connection.getMetaData();
            if (!meta.supportsBatchUpdates()
                    || !meta.supportsGetGeneratedKeys()) {
                throw new SQLFeatureNotSupportedException(
                        "Driver does not advertise sufficient batch + keys support");
            }

            connection.setAutoCommit(false);
            boolean ended = false;
            try {
                int[] counts;
                List<Long> keys = new ArrayList<>();

                try (PreparedStatement ps = connection.prepareStatement(
                        sql, new String[] {"id"})) {
                    for (CustomerInput input : inputs) {
                        ps.setString(1, input.requestCode());
                        ps.setString(2, input.email());
                        ps.addBatch();
                    }

                    counts = ps.executeBatch();
                    if (counts.length != inputs.size()) {
                        throw new SQLException("Update count length mismatches batch");
                    }
                    for (int count : counts) {
                        if (count != 1 && count != Statement.SUCCESS_NO_INFO) {
                            throw new SQLException(
                                    "Unexpected INSERT result: " + count);
                        }
                    }

                    try (ResultSet generated = ps.getGeneratedKeys()) {
                        while (generated.next()) {
                            long id = generated.getLong(1);
                            if (generated.wasNull()) {
                                throw new SQLException("Generated key is NULL");
                            }
                            keys.add(id);
                        }
                    }
                }

                if (keys.size() != inputs.size()) {
                    throw new SQLException(
                            "Returned key count does not match INSERT count");
                }

                connection.commit();
                ended = true;
                // Keys are returned in driver order, not paired with inputs[i].
                return new BatchOutcome(counts, List.copyOf(keys));
            } catch (SQLException | RuntimeException failure) {
                if (!ended) {
                    try {
                        connection.rollback();
                        ended = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            } finally {
                if (ended) {
                    // Restore flag before returning Connection to the pool.
                    connection.setAutoCommit(true);
                }
                // If rollback failed, do not enable autoCommit because it risks
                // committing a transaction in an unclear state.
            }
        }
    }

    public record CustomerInput(String requestCode, String email) {}
}
```

The example uses Java 16+ for `record` and SQL text blocks; older Java versions can substitute plain data classes and string literals. It assumes inputs are validated (non-null, unique correlation code, valid field lengths), column `id` is `BIGINT`, and the driver supports requesting columns by name. The method proactively **rolls back** if counts or key counts do not match expectations.

Note three limitations:

1. `keys.size() == inputs.size()` **does not prove correct ordering**. The API above only returns the collected keys; do not pair `inputs.get(i)` with `returnedKeys.get(i)` unless guaranteed by the driver.
2. `count == Statement.SUCCESS_NO_INFO` signals command success without specifying row count. The pattern accepts this if the expected number of keys also returns, though strict auditing systems may need per-record verification.
3. If `commit()` fails due to connection loss, the commit outcome can be **unknown**. A subsequent rollback attempt does not prove the transaction did not commit; never rerun data-creation batches automatically without idempotency.

In applications with a transaction manager, separate `addBatch/executeBatch/getGeneratedKeys` into a method accepting an externally owned `Connection`, leaving `commit`, `rollback`, and connection reset to the outer layer. The example above is for a standalone operation owning its own transaction.

## 7. When Exact Record-to-ID Mapping Is Required: Two Approaches

### Option A: Insert Row-by-Row and Fetch Key Immediately in the Same Transaction

If the driver does not guarantee generated-key order in batches, a clearer and more portable approach uses one `PreparedStatement`, executes each `INSERT` individually, and reads its key **right after each execution**:

```java
String sql = """
        INSERT INTO customer (request_code, email)
        VALUES (?, ?)
        """;

try (PreparedStatement ps = connection.prepareStatement(
        sql, new String[] {"id"})) {
    for (CustomerInput input : inputs) {
        ps.setString(1, input.requestCode());
        ps.setString(2, input.email());

        if (ps.executeUpdate() != 1) {
            throw new SQLException("INSERT did not affect exactly one row");
        }
        try (ResultSet keys = ps.getGeneratedKeys()) {
            if (!keys.next()) {
                throw new SQLException("Driver did not return id");
            }
            long id = keys.getLong(1);
            if (keys.wasNull() || keys.next()) {
                throw new SQLException("Invalid key count or value");
            }
            System.out.println(input.requestCode() + " => " + id);
        }
    }
}
```

This runs **inside a transaction** with an open `Connection`, reusing the same `PreparedStatement` while executing one row at a time. It binds each key directly to the `INSERT` just executed rather than relying on batch key ordering. The trade-off is potentially more DB round trips; still verify the driver returns a properly typed single key per statement.

### Option B: Keep Batching, Map via Correlation Code

If batching is fast and reliable while generated keys lack dependable ordering, insert alongside a **unique `request_code`**:

```sql
INSERT INTO customer (request_code, email)
VALUES (?, ?);

-- Execute after batch, in the same transaction:
SELECT id, request_code
FROM customer
WHERE request_code IN (?, ?, ?);
```

The program then builds a `Map<requestCode, id>` from the column pairs **returned together on each DB row**, instead of assuming `ResultSet` order matches `addBatch()` order. The `?` values inside `IN` must be bound via `PreparedStatement`; construct placeholder counts from a bounded batch size and split into smaller queries if DB parameter limits are reached.

**Requirements for this option to be reliable:** `request_code` must be unique and persisted atomically with the record; the application must verify the exact expected count of codes is found with no duplicates or omissions, and the query must run inside the same transaction so uncommitted rows are visible. If retries are needed after connection loss during commit, the request code provides a deduplication basis, though business rules must still define how pre-existing records are handled.

Some DBs provide dialect-specific `INSERT ... RETURNING ...` or `OUTPUT` syntax to retrieve DB-generated columns alongside correlation codes. Those syntaxes do not share uniform batch behavior across all JDBC drivers, so verify directly before adopting them as a substitute.

## 8. Mid-Batch Errors and Transactions: Avoiding Half-Written Data

Suppose a batch of 100 customers hits a `UNIQUE` constraint at the 40th item. Depending on the driver, `BatchUpdateException.getUpdateCounts()` may contain results for the first 39 commands or indicate that later commands also executed. With `autoCommit=true`, some records may already have committed before the exception is thrown.

When **"all succeed or nothing is written"** is required:

1. Acquire a `Connection` and begin a transaction via `setAutoCommit(false)` when you own it.
2. Prepare the statement requesting generated keys and execute the batch.
3. Read **both** update counts and generated keys before committing; check expectations against driver behavior.
4. Call `commit()` only when everything passes validation; on `BatchUpdateException`/`SQLException`, call `rollback()` on the whole transaction if state permits.
5. After commit failures or connection drops, resolve unknown outcomes using request codes/idempotency and DB reconciliation before retrying.

`clearBatch()` does not undo already executed operations. `getGeneratedKeys()` does not tell you whether a transaction has committed either. Neither replaces `commit/rollback`.

**Transaction limits:** Certain operations, such as DDL or DB-specific features, follow their own commit rules. For `INSERT` into transactional tables, pick a transactional storage engine and test rollback behavior in a real environment.

If an application splits 10,000 records into multiple chunks, decide explicitly:

- **One transaction for the whole job:** all chunks commit/roll back together; may hold resources long and pressure logs/locks.
- **One transaction per chunk:** narrows transaction scope but allows partial completion; requires tracking committed chunks and preventing duplicate inserts on retry.

Merely shrinking chunk size does not solve unreliable generated-key ordering.

## 9. Driver Portability Testing Matrix

Before relying on batching + generated keys in production, test against your **exact DB, server version, driver, JDK, and connection settings**:

| Test scenario | What to verify |
| --- | --- |
| `supportsBatchUpdates()` and `supportsGetGeneratedKeys()` | Does the driver advertise support for both features? |
| `RETURN_GENERATED_KEYS` vs. `new String[]{"id"}` | Which overload returns IDs in batch mode? Any exceptions? |
| Batch of 1, 2, and many records | Update count length, `1`/`SUCCESS_NO_INFO` values, and key count returned |
| Distinct input ordering with `request_code` | Cross-check `id` against `request_code` stored in DB; do not compare list sizes alone |
| Batch with mid-batch unique/constraint failure | Does driver stop or continue? What is in `getUpdateCounts()`? Does rollback clean up everything? |
| Multi-row **single SQL** `INSERT` vs. repeated `addBatch()` | Do generated keys and update counts behave the same? |
| Batch with triggers/defaults/sequences | Are generated columns returned as expected? |
| Multi-chunk batches | Any missing/duplicate IDs, mis-mappings, reordering, or parameter limits? |
| Connection loss at `executeBatch()` or `commit()` | Is there a reliable way to detect written rows for safe retry? |
| Driver upgrade or DB change | Do previously verified guarantees still hold? |

For mapping tests, never check only `returnedKeys.size() == inputs.size()`. Query back `SELECT id, request_code FROM customer` to confirm **which key belongs to which code**, and compare against any positional assumption on the driver. Repeat at realistic batch sizes and with driver batch-rewrite optimizations enabled, since execution mechanics may change.

During benchmarking, measure total elapsed time, round trips, p95/p99 latency, and reconciliation query cost. "Batch + query by `request_code`" can outperform row-by-row inserts, though actual results depend on workload and DB; let measured data decide.

## 10. Implementation Choice Summary

| Business need | Implementation direction |
| --- | --- |
| Inserting many rows without needing each row's key | `addBatch()`/`executeBatch()` with update counts and transactions |
| Collecting generated keys without pairing to each input | Batch + `getGeneratedKeys()`, checking capabilities and key count |
| Exact `input → id` mapping where driver has clear order guarantees | Can use ordered batch keys **after** verifying on the specific driver |
| Exact mapping where driver does not guarantee order | Batch + unique `request_code` followed by lookup query, or row-by-row insert reading keys immediately |
| Batch may partially fail | Transactions, `BatchUpdateException` handling, rollback, and idempotency |
| Multi-DBMS deployment | Verify each DB/driver individually; keep a tested fallback path |

**Remember:** Batching reduces the cost of sending multiple SQL statements, while `getGeneratedKeys()` retrieves DB-generated keys. When combining them, **never infer ID mappings from key order or count unless the driver explicitly guarantees it**. Check `DatabaseMetaData`, inspect `executeBatch()`/`BatchUpdateException` accurately, maintain clear transaction boundaries, and use correlation codes or row-by-row inserts when business logic demands exact key association.
