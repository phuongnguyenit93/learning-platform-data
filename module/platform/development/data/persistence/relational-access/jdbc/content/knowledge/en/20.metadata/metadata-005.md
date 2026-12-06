# Checking Transaction, Batch, and Generated Key Support

## 1. Why Check JDBC Driver and Database Capabilities?

When building a Java application using **JDBC** to access a relational database, the fact that an API appears in `java.sql` does not mean every combination of **driver + DBMS + connection configuration** supports it identically. This matters when implementing CRUD operations and features such as:

- **Transactions:** executing multiple SQL statements as a single unit of success or failure; using `commit()`, `rollback()`, and isolation levels.
- **Batching:** sending multiple parameter sets for a `PreparedStatement` via `addBatch()` and `executeBatch()` to reduce execution/network round-trip overhead.
- **Generated keys:** after an `INSERT`, retrieving the database-generated primary key via `getGeneratedKeys()` instead of guessing the ID.

JDBC provides the **`DatabaseMetaData`** interface, obtained from `Connection.getMetaData()`, to query the driver/database about supported features. Three core methods:

```java
DatabaseMetaData metadata = connection.getMetaData();

boolean transactionSupported = metadata.supportsTransactions();
boolean batchSupported = metadata.supportsBatchUpdates();
boolean generatedKeysSupported = metadata.supportsGetGeneratedKeys();
```

These values help the program **choose an appropriate execution path** before executing data-modifying statements. For example, if batching is unsupported, the application can use individual `executeUpdate()` calls; if generated keys are unsupported, it needs a DB-appropriate ID retrieval mechanism or must clearly report the feature as unavailable.

> **Important limitation:** `supports...()` is **capability information reported by the driver**, not a guarantee that every SQL statement, every table, or every connection mode behaves as intended. Test with the actual driver, database version, and table types.

**Learning objectives:** know when to query `DatabaseMetaData`; read and interpret the three support flags; check isolation levels and transaction limits; choose `PreparedStatement` approaches for batching and generated keys; inspect affected row counts and handle `SQLException` with safe transactions.

## 2. Where Does `DatabaseMetaData` Come From?

Each JDBC connection can provide metadata about the driver and DB being accessed:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

// dataSource is already configured with the driver and connection details.
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData md = connection.getMetaData();

    String database = md.getDatabaseProductName();
    String databaseVersion = md.getDatabaseProductVersion();
    String driver = md.getDriverName();

    boolean transactions = md.supportsTransactions();
    boolean batches = md.supportsBatchUpdates();
    boolean generatedKeys = md.supportsGetGeneratedKeys();

    // Use these values to choose the data access policy.
}
```

`DataSource` is the connection provider and is commonly configured with a connection pool; `try-with-resources` ensures `Connection.close()` is called when done, typically returning the connection to the pool. Reading metadata alone does not require executing DML.

| API | Returned Content | Usage |
|---|---|---|
| `Connection.getMetaData()` | `DatabaseMetaData` | Starting point for checking capabilities |
| `supportsTransactions()` | `boolean` | Check whether the DB/driver reports transaction support |
| `supportsBatchUpdates()` | `boolean` | Check JDBC batch execution capability |
| `supportsGetGeneratedKeys()` | `boolean` | Check capability to return auto-generated keys via the JDBC API |
| `getDatabaseProductName()` | `String` | Identify the DBMS to select compatible SQL |
| `getDatabaseProductVersion()` | `String` | Know the DB version when analyzing feature differences |
| `getDriverName()`, `getDriverVersion()` | `String` | Know the active driver to reproduce compatibility issues |

Do not write raw `metadata.getURL()` or `metadata.getUserName()` to general logs: URLs can contain connection details and sensitive parameters, and the DB username is usually unnecessary for routine diagnostics.

### Is Reading Metadata a "One-Time Fixed" Operation?

Do not assume the entire environment is permanently immutable. Drivers can change across deployments, connection pool configurations can point to a different DB, and feature support can depend on specific modes or settings. You can inspect capabilities at service startup and store them in a configuration object for that connection source, but re-evaluate whenever changing drivers/DBs or testing in a different environment.

Do not call multiple metadata methods inside every loop processing data rows. Some metadata queries communicate with the DB; keep capability checks out of hot paths once environment characteristics have been established.

## 3. Building a Strongly Typed JDBC Capability Snapshot

The following snippet uses Java 17+ with a `record` to gather the necessary capabilities into a self-contained result. It is **read-only** and alters neither transactions nor data.

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class JdbcCapabilityInspector {
    private JdbcCapabilityInspector() {}

    public record Capabilities(
            String database,
            String driver,
            boolean transactions,
            boolean batchUpdates,
            boolean generatedKeys,
            int defaultIsolation,
            int connectionIsolation,
            boolean readCommitted,
            boolean serializable,
            boolean savepoints) {}

    public static Capabilities inspect(DataSource dataSource)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData md = connection.getMetaData();
            boolean tx = md.supportsTransactions();

            return new Capabilities(
                    md.getDatabaseProductName(),
                    md.getDriverName(),
                    tx,
                    md.supportsBatchUpdates(),
                    md.supportsGetGeneratedKeys(),
                    md.getDefaultTransactionIsolation(),
                    connection.getTransactionIsolation(),
                    tx && md.supportsTransactionIsolationLevel(
                            Connection.TRANSACTION_READ_COMMITTED),
                    tx && md.supportsTransactionIsolationLevel(
                            Connection.TRANSACTION_SERIALIZABLE),
                    tx && md.supportsSavepoints()
            );
        }
    }
}
```

`defaultIsolation` is the default isolation level reported by metadata; `connectionIsolation` is the isolation level of the **issued connection**. The two values can differ if a pool or framework changes the configuration. Flags `readCommitted`, `serializable`, and `savepoints` help check additional transaction-related capabilities.

Usage example:

```java
JdbcCapabilityInspector.Capabilities capabilities =
        JdbcCapabilityInspector.inspect(dataSource);

if (!capabilities.transactions()) {
    throw new IllegalStateException(
            "Database does not report transaction support");
}

if (capabilities.batchUpdates()) {
    // Consider using addBatch()/executeBatch().
}

if (capabilities.generatedKeys()) {
    // Consider RETURN_GENERATED_KEYS/getGeneratedKeys().
}
```

`Capabilities` does not store credentials or SQL parameters. When displaying driver/DB info on an internal diagnostics page, grant appropriate permissions and avoid exposing environment details on public APIs.

## 4. Checking Transactions: `supportsTransactions()`

```java
boolean supported = connection.getMetaData().supportsTransactions();
```

If `supported == false`, the application should not rely on committing or rolling back multiple statements as a single complete transaction. For a business workflow that strictly requires **all-or-nothing atomicity**, the right approach is to refuse running that write path on the current configuration or switch to a suitable database/transaction mechanism; do not silently run independent statements and claim atomicity.

If `supported == true`, the application can proceed to check **isolation levels**, savepoint support, and transaction support for the intended statement types. This does not automatically start a transaction: `autoCommit` is a state of **`Connection`** that must be managed separately.

### Distinguishing Transaction Support from `autoCommit`

```java
boolean canTransact = connection.getMetaData().supportsTransactions();
boolean autoCommitNow = connection.getAutoCommit();
int isolationNow = connection.getTransactionIsolation();
```

| Condition | Meaning |
|---|---|
| `supportsTransactions() == true`, `getAutoCommit() == true` | DB/driver reports transaction support, but the connection auto-commits per JDBC rules. |
| `supportsTransactions() == true`, `getAutoCommit() == false` | The connection allows controlling commit/rollback boundaries under current configuration. |
| `supportsTransactions() == false` | `rollback()` must not be treated as a guarantee for multi-statement workflows. |
| `getTransactionIsolation() == TRANSACTION_NONE` | Connection reports no transaction isolation support; review transaction assumptions. |

Do not call `setAutoCommit(false)` when you are only **reading metadata**. That mutates connection state and can interfere with framework-managed transactions. Only mutate it on connections whose transaction lifecycle the current component truly owns and coordinates.

### Checking Isolation Levels and Savepoints

```java
DatabaseMetaData md = connection.getMetaData();

boolean readCommittedSupported =
        md.supportsTransactionIsolationLevel(
                Connection.TRANSACTION_READ_COMMITTED);

boolean serializableSupported =
        md.supportsTransactionIsolationLevel(
                Connection.TRANSACTION_SERIALIZABLE);

boolean savepointsSupported = md.supportsSavepoints();
```

Common JDBC levels include `TRANSACTION_READ_UNCOMMITTED`, `TRANSACTION_READ_COMMITTED`, `TRANSACTION_REPEATABLE_READ`, and `TRANSACTION_SERIALIZABLE`. `TRANSACTION_NONE` indicates no transaction support. Supporting a level does not mean all DBs implement identical locking and snapshot behavior; understand the actual DBMS's isolation model.

`supportsSavepoints()` checks the ability to create a `Savepoint` for partial transaction rollback. If it returns `false`, business logic must not assume `connection.setSavepoint()` will work. When partial rollback is unsupported, redesign business boundaries or roll back the entire transaction.

### Transactions with DDL Differ from DML

Many DBMSs have special rules for `CREATE TABLE`, `ALTER TABLE`, or schema-changing commands. JDBC also provides metadata:

```java
boolean ddlAndDmlTogether =
        md.supportsDataDefinitionAndDataManipulationTransactions();
boolean onlyDmlInTransaction =
        md.supportsDataManipulationTransactionsOnly();
boolean ddlCausesCommit =
        md.dataDefinitionCausesTransactionCommit();
boolean ddlIgnoredInTransactions =
        md.dataDefinitionIgnoredInTransactions();
```

These flags help ask the right questions about DDL inside transactions. Do not infer from `supportsTransactions() == true` that an `ALTER TABLE` statement can always be rolled back. Test DDL/transaction behavior on the specific DB; schema migrations should not be arbitrarily mixed with business transactions.

## 5. JDBC Transaction Example Used After Checking Support

Suppose we transfer money between two accounts. Sample table:

```sql
CREATE TABLE accounts (
    id      BIGINT PRIMARY KEY,
    balance DECIMAL(15, 2) NOT NULL
);
```

Two `UPDATE` statements must succeed together:

```sql
UPDATE accounts
SET balance = balance - ?
WHERE id = ? AND balance >= ?;

UPDATE accounts
SET balance = balance + ?
WHERE id = ?;
```

The following Java example checks transaction capability, uses a single `Connection`, and controls commit/rollback based on affected row counts. It assumes a freshly obtained connection has `autoCommit = true` and is not already inside a framework-managed transaction.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class TransferService {
    private final DataSource dataSource;

    public TransferService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void transfer(long fromId, long toId, BigDecimal amount)
            throws SQLException {
        if (fromId <= 0 || toId <= 0 || fromId == toId ||
                amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getMetaData().supportsTransactions()) {
                throw new SQLException("Transactions are not supported");
            }
            if (!connection.getAutoCommit()) {
                throw new SQLException("Expected an unmanaged connection");
            }

            connection.setAutoCommit(false);
            boolean finished = false;
            try {
                String debit = """
                        UPDATE accounts
                        SET balance = balance - ?
                        WHERE id = ? AND balance >= ?
                        """;
                try (PreparedStatement ps =
                             connection.prepareStatement(debit)) {
                    ps.setBigDecimal(1, amount);
                    ps.setLong(2, fromId);
                    ps.setBigDecimal(3, amount);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException(
                                "Source missing or insufficient balance");
                    }
                }

                String credit = """
                        UPDATE accounts
                        SET balance = balance + ?
                        WHERE id = ?
                        """;
                try (PreparedStatement ps =
                             connection.prepareStatement(credit)) {
                    ps.setBigDecimal(1, amount);
                    ps.setLong(2, toId);
                    if (ps.executeUpdate() != 1) {
                        throw new SQLException("Destination missing");
                    }
                }

                connection.commit();
                finished = true;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                    finished = true;
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            } finally {
                // Re-enable auto-commit only after the transaction has ended.
                // If rollback failed, do not accidentally commit partial work.
                if (finished) {
                    connection.setAutoCommit(true);
                }
            }
        }
    }
}
```

Key takeaways:

- `supportsTransactions()` determines whether the application can **attempt** transactions under the driver contract; correctness of the two statements still depends on SQL and table constraints.
- `BigDecimal` preserves monetary precision compared to `double`.
- `executeUpdate() == 1` ensures the statement affected exactly one row matching the `WHERE` condition. The sufficient-balance check is placed directly inside the debit SQL.
- If the debit succeeds but the credit affects no rows, `rollback()` undoes the debit on the same connection.
- Report the transfer complete only after `commit()` succeeds. If the connection drops during commit, the actual outcome can be indeterminate; financial workflows require idempotency keys, reconciliation, and dedicated recovery strategies.

For connections managed by a transaction manager, do not toggle auto-commit or call commit as shown above. The application's transaction layer must own commit/rollback boundaries.

## 6. Checking Batch Support: `supportsBatchUpdates()`

```java
boolean canBatch = connection.getMetaData().supportsBatchUpdates();
```

If `true`, the driver reports support for the JDBC batch mechanism:

```java
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE products SET price = ? WHERE id = ?")) {
    ps.setBigDecimal(1, new BigDecimal("12.50"));
    ps.setLong(2, 101L);
    ps.addBatch();

    ps.setBigDecimal(1, new BigDecimal("14.00"));
    ps.setLong(2, 102L);
    ps.addBatch();

    int[] counts = ps.executeBatch();
}
```

With `PreparedStatement`, the same SQL executes with multiple parameter sets. Depending on driver/DB, batching can reduce round trips or improve throughput; the `supportsBatchUpdates()` flag itself **does not guarantee faster execution** for every batch size or SQL statement.

### Do Not Assume Every Update Count Is Positive

`executeBatch()` returns an `int[]` array matching the order of added commands. Elements can be non-negative integers or two constants:

| Value | Meaning in JDBC Batch | Response |
|---|---|---|
| `0` | Driver reports no rows affected | For operations expecting exactly one row, treat as unmet condition |
| `1` or another positive integer | Driver reports affected row count | Verify against expected row count |
| `Statement.SUCCESS_NO_INFO` (`-2`) | Statement succeeded, exact row count unavailable | Cannot prove "exactly one row" from count alone |
| `Statement.EXECUTE_FAILED` (`-3`) | Statement failed in batch when driver continues after errors | Handle batch failure; roll back if all-or-nothing is required |

When a statement fails, the driver may throw `BatchUpdateException` and expose recorded counts via `getUpdateCounts()`. Some drivers stop immediately at the error, while others continue executing subsequent entries. Do not infer from array length that all commands were committed.

### Fallback When Batching Is Unsupported

The following function **receives a connection provided by the transaction layer**, so the same transaction can use batching when supported or individual `executeUpdate()` calls otherwise.

```java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.List;

record PriceChange(long productId, BigDecimal newPrice) {}

static int[] updatePrices(Connection connection, List<PriceChange> changes)
        throws SQLException {
    String sql = "UPDATE products SET price = ? WHERE id = ?";

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        if (connection.getMetaData().supportsBatchUpdates()) {
            for (PriceChange change : changes) {
                ps.setBigDecimal(1, change.newPrice());
                ps.setLong(2, change.productId());
                ps.addBatch();
            }
            int[] counts = ps.executeBatch();

            if (counts.length != changes.size()) {
                throw new SQLException("Unexpected batch result length");
            }
            for (int count : counts) {
                if (count == Statement.EXECUTE_FAILED || count == 0) {
                    throw new SQLException("Batch update not fully applied");
                }
                if (count < 0 && count != Statement.SUCCESS_NO_INFO) {
                    throw new SQLException("Unknown batch update count");
                }
            }
            return counts;
        }

        // Driver does not support batching: execute each parameter set individually.
        int[] counts = new int[changes.size()];
        for (int i = 0; i < changes.size(); i++) {
            PriceChange change = changes.get(i);
            ps.setBigDecimal(1, change.newPrice());
            ps.setLong(2, change.productId());
            counts[i] = ps.executeUpdate();
            if (counts[i] != 1) {
                throw new SQLException("Price update did not affect one row");
            }
        }
        return counts;
    }
}
```

In the batch branch, the example treats `SUCCESS_NO_INFO` as sufficient to know **the command succeeded** when only successful execution is required. If business rules strictly require **exactly one row per ID**, `SUCCESS_NO_INFO` is **insufficient proof**; instead of accepting that branch, choose individual statement execution or another reliable verification mechanism.

Important point about transactions: `updatePrices` **does not call commit/rollback**. The caller must open a transaction on **the same connection** if the entire list must succeed or fail together. If the method throws an exception mid-batch or mid-loop, the caller must roll back. Batching does not automatically provide atomicity.

If the application needs row counts larger than `int`, JDBC also offers `executeLargeBatch()` returning `long[]` on supporting drivers.

## 7. Checking Generated Keys: `supportsGetGeneratedKeys()`

```java
boolean canReturnKeys =
        connection.getMetaData().supportsGetGeneratedKeys();
```

Suppose a table has an auto-generated `id` column:

```sql
-- Example schema; IDENTITY syntax may vary across RDBMSs:
CREATE TABLE customers (
    id   BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);
```

With a supporting driver, here is how to retrieve generated keys in JDBC:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

public final class CustomerInsert {
    private CustomerInsert() {}

    // Connection owned by the transaction layer, passed into this method.
    public static long insertCustomer(Connection connection, String name)
            throws SQLException {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Customer name is required");
        }
        if (!connection.getMetaData().supportsGetGeneratedKeys()) {
            throw new SQLException(
                    "Generated keys are unavailable for this JDBC driver");
        }

        String sql = "INSERT INTO customers (name) VALUES (?)";
        try (PreparedStatement ps = connection.prepareStatement(
                sql, Statement.RETURN_GENERATED_KEYS)) {

            ps.setString(1, name);
            if (ps.executeUpdate() != 1) {
                throw new SQLException("Expected exactly one inserted customer");
            }

            try (ResultSet keys = ps.getGeneratedKeys()) {
                if (!keys.next()) {
                    throw new SQLException("No generated key was returned");
                }
                long newId = keys.getLong(1);
                if (keys.wasNull()) {
                    throw new SQLException("Generated key was NULL");
                }
                return newId;
            }
        }
    }
}
```

**Distinguish three steps:**

1. `supportsGetGeneratedKeys()`: asks whether the driver advertises support for the generated keys API.
2. `prepareStatement(sql, Statement.RETURN_GENERATED_KEYS)`: instructs the statement to retain auto-generated keys during execution.
3. `getGeneratedKeys()`: after `executeUpdate()`, retrieves the `ResultSet` containing the keys returned by the driver. This is **not** the update count; `executeUpdate() == 1` does not tell you the ID value.

For the `customers` table example with a `BIGINT` ID, `keys.getLong(1)` reads the key from the first column of the generated keys result set. Column layout, key types, and returned row count depend on the driver/DB. If the key is a UUID or another type, do not use `getLong()`.

### A `true` Support Flag Still May Not Return the Desired Key

`supportsGetGeneratedKeys() == true` does not mean every table and `INSERT` statement has a database-generated key. For instance:

- The ID column is application-assigned, so there is no newly generated key to return.
- The SQL uses `INSERT ... SELECT`, multi-row insert, triggers, or DB-specific expressions that the driver handles differently from a simple `INSERT ... VALUES (?)`.
- The driver supports the general API but does not return the expected value for the current key type or configuration.
- After inserting multiple rows or calling `executeBatch()`, the number and order of returned keys must be verified with the driver; do not assign IDs positionally without verification.

If the driver reports lack of support or `getGeneratedKeys()` returns no key, the application needs a **verified DB-specific strategy**, such as `INSERT ... RETURNING ...` on supporting DBMSs, or application-allocated IDs. Never use `SELECT MAX(id)` to guess the just-inserted ID: that query can pick up an ID from another concurrent transaction.

The `CustomerInsert.insertCustomer(...)` example takes `Connection` from its caller and **does not commit itself**. If returning the ID is a mandatory business requirement, the caller should own a transaction: use that connection to insert and read the key, **roll back if the key is missing**, and `commit()` only after obtaining a valid key. If executed in auto-commit mode, the `INSERT` may already be committed even if `getGeneratedKeys()` returns no rows and the code throws `SQLException`; throwing an exception does not automatically undo the inserted row.

A generated key read before commit **does not prove the transaction committed**. Some ID generators do not roll back counters when a transaction rolls back, which can leave gaps in IDs; this is usually normal behavior.

## 8. Choosing Execution Paths Based on Metadata

To apply capability flags properly, you can establish a decision matrix:

| Capability | Metadata Reports Supported | Metadata Reports Unsupported | Additional Verification |
|---|---|---|---|
| Transaction | Use one connection and `commit()/rollback()` when owning the transaction | Reject workflows requiring atomicity or change configuration | Test rolling back actual DML; check storage engine, isolation, DDL |
| Batch | Can use `addBatch()/executeBatch()` | Execute individual `executeUpdate()` calls, keeping the same transaction if needed | Inspect counts, `BatchUpdateException`; benchmark performance |
| Generated keys | Use `RETURN_GENERATED_KEYS` and `getGeneratedKeys()` | Use DB-specific ID retrieval or application-assigned IDs | Test key type, single/multi-row inserts, batching, and rollback |

Do not hardcode logic by DB name such as "MySQL always supports X, PostgreSQL always supports Y" while ignoring driver version, server version, and the exact SQL path. Metadata is the initial discovery step; integration tests confirm the behavior your business logic actually needs.

### Distinguishing "Unsupported" from "Failing in a Specific Case"

- `supportsBatchUpdates() == false`: per driver info, do not rely on the batch API; choose the fallback immediately.
- `supportsBatchUpdates() == true` but a batch statement fails: this could be a constraint error, timeout, or statement-type limitation; do not assume all batching is unsupported.
- `supportsGetGeneratedKeys() == true` yet `keys.next() == false`: the API may be supported while that statement/table returns no key; handle missing results per contract.
- `supportsTransactions() == true` yet `rollback()` does not revert data: inspect DB, table type, DDL changes, connection, and transaction behavior; reading the flag alone is insufficient.

## 9. Integration Tests to Verify Metadata

On a test database with the driver version intended for deployment:

### Scenario A — Transactions

1. Call `supportsTransactions()` and record the result; check `getAutoCommit()` and `getTransactionIsolation()` on the connection.
2. On a DB reporting support, create test data in a transaction-capable table.
3. Open a connection, call `setAutoCommit(false)`, execute `INSERT`/`UPDATE`, and check that changes are visible on **the same connection**.
4. Call `rollback()`, then re-query to confirm uncommitted changes were undone.
5. Repeat and call `commit()` to confirm the difference; never run these tests against production data.

### Scenario B — Batching

1. Call `supportsBatchUpdates()`.
2. With a supporting driver, add multiple parameter sets using `addBatch()` and call `executeBatch()`.
3. Inspect `counts.length`, each element (`0`/positive/`SUCCESS_NO_INFO`/`EXECUTE_FAILED`), and `BatchUpdateException` behavior.
4. On failure, if inside a test-managed transaction, roll back everything and confirm no partial writes remain.
5. Compare against individual `executeUpdate()` calls on the same sample dataset; measure actual timings before deciding batch size.

### Scenario C — Generated Keys

1. Call `supportsGetGeneratedKeys()`.
2. On a table with a DB-generated ID, perform a single-row `INSERT` with `RETURN_GENERATED_KEYS`.
3. Verify `executeUpdate() == 1` and that `getGeneratedKeys()` returns a valid ID; query the table to cross-check.
4. Test when the transaction rolls back and observe that the row disappears even though the ID value may not be reused.
5. If the system genuinely needs multi-row inserts or batching, verify the count, order, and type of keys returned by the driver for **that exact statement form**.

### Scenario D — Portability

Run the same test suite across environments with different drivers/server versions. Record results in a project compatibility matrix (without credentials) to choose fallbacks and determine which features may be enabled.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming DB supports transactions because `Connection.commit()` exists in the API | Multi-statement operations may not be atomic | Check `supportsTransactions()` and test DML rollback |
| Assuming auto-commit is off because `supportsTransactions() == true` | Each statement may auto-commit | Check `getAutoCommit()` and let the transaction owner control it |
| Changing isolation or auto-commit while only reading metadata | Disrupts pool/framework transactions | Keep capability checks read-only |
| Assuming every count must equal `1` when `supportsBatchUpdates() == true` | Driver may return `SUCCESS_NO_INFO` | Interpret JDBC constants and choose an appropriate verification policy |
| Running a batch without a transaction when expecting "all or nothing" | Partial commands may already be committed | Use a transaction on the same connection when supported |
| Skipping `keys.next()` check because `supportsGetGeneratedKeys() == true` | No key may actually be returned | Inspect the result set and actual key type |
| Using `SELECT MAX(id)` to fetch a newly generated key | Can pick up an ID from another transaction | Use `getGeneratedKeys()` or a safe DB-specific technique |
| Reading a generated key before commit and claiming durable creation | Transaction may still roll back | Confirm commit per application contract |
| Skipping metadata checks because the DB name is already known | Driver/config/version may change | Check capabilities in the deployed config with integration tests |
| Logging full `DatabaseMetaData` or JDBC URLs | May leak connection details | Log only necessary, sanitized fields |

## 11. Summary

`DatabaseMetaData` is the JDBC tool for **detecting driver and database capabilities** before choosing how to execute SQL. Three key checks are:

```java
md.supportsTransactions();
md.supportsBatchUpdates();
md.supportsGetGeneratedKeys();
```

Their results guide choosing transactions with `commit()/rollback()`, batching with `addBatch()/executeBatch()`, and generated keys with `Statement.RETURN_GENERATED_KEYS` plus `getGeneratedKeys()`. However, **support flags do not replace integration tests**: the application must still verify `autoCommit`, isolation, update counts, transaction state, table characteristics, key types, and driver differences. Use `DataSource` to obtain connections, `PreparedStatement` to parameterize SQL, and `ResultSet` to read generated keys; confirm full results before treating a business operation as complete.
