# Avoiding Turning Metadata into Absolute Assumptions About Execution Behavior in JDBC

In **JDBC**, *metadata* lets a Java application query the driver and database about table structures, column types, product names, versions, isolation levels, and advertised features. Using `DatabaseMetaData`, `ResultSetMetaData`, and `ParameterMetaData`, an application can inspect details at runtime instead of hardcoding every database characteristic in source code.

However, there is an important boundary: **metadata describes structure or advertised capabilities, not an absolute guarantee of how every SQL statement will execute under all conditions**. For instance, `supportsBatchUpdates() == true` does not mean every batch is atomic; `supportsGetGeneratedKeys() == true` does not guarantee the driver returns one key in exact order for each batch item; and `supportsTransactionIsolationLevel(...) == true` does not describe the DBMS's full locking, snapshot, and conflict mechanics.

This lesson belongs to the **Metadata** chapter of the **JDBC** module. We will distinguish metadata from execution behavior, learn to inspect table structure and query results using standard APIs, evaluate metadata limitations, and design a verification workflow against a real database. The content ties into `DataSource`, `PreparedStatement`, `ResultSet`, CRUD, transactions, batching, error handling, and performance.

## 1. Which Questions Does Metadata Answer?

JDBC provides three key metadata groups:

| API | Obtained From | Appropriate Questions |
| --- | --- | --- |
| `DatabaseMetaData` | `connection.getMetaData()` | What are the database and driver names and versions? Which features are advertised as supported? Which tables, columns, keys, and indexes are visible? |
| `ResultSetMetaData` | `resultSet.getMetaData()` | How many columns does this query result have, what are their column labels, and what SQL types and properties are reported? |
| `ParameterMetaData` | `preparedStatement.getParameterMetaData()` | How many `?` parameters does the statement have, and what SQL types or parameter modes are described by the driver? |

Examples of questions metadata **cannot fully answer on its own**:

- Will a specific `INSERT` succeed under the current account's privileges and existing triggers?
- Will a concurrent `UPDATE` block, deadlock, or abort due to serialization failure?
- Does `executeBatch()` guarantee all items succeed together or roll back together on failure?
- With a multi-row `INSERT`, are generated keys returned completely and in exact input order?
- Will a given `SELECT` actually use an index, streaming, or a server-side cursor?
- Will SQL `NULL` or specific Unicode/decimal data convert to Java types as expected?
- If the schema was recently migrated, does metadata already reflect all changes on the active connection?

Those are questions about **access privileges, data, execution plans, transaction state, server configuration, and driver behavior**. They must be verified at the appropriate layer.

### Three Levels of Certainty

```text
Metadata / JDBC contract
       │  Reports advertised info or capabilities
       ▼
Driver docs + DBMS docs + configuration
       │  Explains support conditions, exceptions, and semantics
       ▼
Execution and testing with real SQL, schema, and data
          Confirms behavior in the target deployment environment
```

These three levels complement one another. Metadata is valuable for **discovering capabilities**, documentation explains **usage conditions**, and runtime testing and observation confirm **behavior for concrete cases**.

## 2. Reading `DatabaseMetaData`: A Survey, Not a Certification

The example below uses `DataSource` and a `Connection` to print database info along with advertised JDBC capabilities:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public final class MetadataInspector {
    private MetadataInspector() {
    }

    public static void inspect(DataSource dataSource) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData md = connection.getMetaData();

            System.out.println("Database: "
                    + md.getDatabaseProductName() + " "
                    + md.getDatabaseProductVersion());
            System.out.println("Driver: "
                    + md.getDriverName() + " " + md.getDriverVersion());

            System.out.println("Transactions supported: "
                    + md.supportsTransactions());
            System.out.println("Batch updates supported: "
                    + md.supportsBatchUpdates());
            System.out.println("Generated keys supported: "
                    + md.supportsGetGeneratedKeys());
            System.out.println("Stored procedures supported: "
                    + md.supportsStoredProcedures());

            System.out.println("REPEATABLE_READ advertised: "
                    + md.supportsTransactionIsolationLevel(
                            Connection.TRANSACTION_REPEATABLE_READ));
            System.out.println("Database default isolation: "
                    + md.getDefaultTransactionIsolation());
            System.out.println("Connection current isolation: "
                    + connection.getTransactionIsolation());
            System.out.println("Connection current autoCommit: "
                    + connection.getAutoCommit());
        }
    }
}
```

Key points when reading the output:

1. `getDatabaseProductName()` and `getDriverVersion()` identify the environment, but one driver version can connect to multiple server versions or run under different settings.
2. `supports...()` methods describe **advertised support**. A `true` value does not prove every syntax variant, column type, or concurrency scenario works identically. `false` signals not to design features assuming that capability works in the requested manner.
3. `getDefaultTransactionIsolation()` is the default reported by metadata; `connection.getTransactionIsolation()` is the value **currently reported by the connection**. With a connection pool, the active state may be configured differently from the default.
4. `getAutoCommit()` gives **connection state**, not database capability. Even at the same isolation level, `autoCommit=true` versus a multi-statement transaction can yield different observed behavior.
5. Reading metadata itself can involve driver/server communication and throw `SQLException`. Do not assume introspection calls are free.

When survey results drive critical feature choices, document the **database, version, driver, pool configuration, and actual SQL** in deployment notes. A single `boolean` cannot replace those details.

## 3. Common False Inferences from Metadata

| Metadata Signal | Hasty Inference | Proper Understanding and Verification |
| --- | --- | --- |
| `supportsTransactions() == true` | Every SQL statement and table can roll back | Check storage engine, DDL rules, transactional behavior of statements, and how driver/server handle commits. |
| `supportsBatchUpdates() == true` | Batches are always fast, atomic, and return full row counts | Test `executeBatch()`, `getUpdateCounts()`, mid-batch errors, `autoCommit`, and transactions. |
| `supportsGetGeneratedKeys() == true` | Always yields one key per `INSERT`, even in batches, in exact order | Request keys properly, test `getGeneratedKeys()` with the exact SQL and driver; verify count and ordering. |
| `supportsTransactionIsolationLevel(REPEATABLE_READ)` | No phantoms, write skew, or concurrency errors | Test with multiple independent `Connection`s; read the product's snapshot/locking semantics. |
| `supportsResultSetType(TYPE_SCROLL_INSENSITIVE)` | Every query produces a freely scrollable `ResultSet` | Request specifically in `prepareStatement(...)`, inspect actual type, and handle driver downgrades. |
| `getColumns(...)` returns `IS_NULLABLE = NO` | Application needs no value validation | Rows can still fail other constraints or type conversions; metadata may reflect a schema from a different point in time. |
| `getTables(...)` omits the searched table | The table definitely does not exist | Check catalog/schema, casing, patterns, privileges, object types, and active schema. |
| `getColumnClassName(...)` returns `java.lang.Integer` | Every value must map via `getInt()` and cannot be `NULL` | Read appropriate SQL/Java types, handle `NULL`; class name is driver info for `getObject()`, not a guarantee for every mapper. |
| `supportsStoredProcedures() == true` | `CallableStatement` invokes any function/procedure without adjustments | Verify `CALL`/function syntax, `OUT` parameters, cursors, and DBMS-specific transaction rules. |

This is the difference between **having a feature** and **meeting a concrete business requirement**. In particular, miswritten data or broken transactions cannot be "fixed" because metadata reported `true`.

## 4. `ResultSetMetaData` Describes Result Shape, Not Actual Values

When a mapper builds Java objects from a `ResultSet`, `ResultSetMetaData` helps inspect column counts, labels, SQL types, and driver-reported attributes. Suppose we have table:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL,
    note VARCHAR(200)
);
```

The following example queries an empty set to inspect the **result shape**. The `WHERE 1 = 0` syntax is supported by many SQL DBMSs; do not assume every system handles it identically across all complex queries.

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.ResultSetMetaData;
import java.sql.SQLException;

public final class ResultShapeInspector {
    private ResultShapeInspector() {
    }

    public static void inspect(DataSource dataSource) throws SQLException {
        String sql =
                "SELECT id AS account_id, balance AS available_balance, note " +
                "FROM accounts WHERE 1 = 0";

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql);
             ResultSet result = statement.executeQuery()) {

            ResultSetMetaData md = result.getMetaData();
            for (int i = 1; i <= md.getColumnCount(); i++) {
                System.out.println(
                        "column=" + i
                        + " label=" + md.getColumnLabel(i)
                        + " sqlType=" + md.getColumnType(i)
                        + " typeName=" + md.getColumnTypeName(i)
                        + " javaClass=" + md.getColumnClassName(i)
                        + " nullable=" + md.isNullable(i)
                        + " precision=" + md.getPrecision(i)
                        + " scale=" + md.getScale(i));
            }
        }
    }
}
```

**Limitations to remember:**

- `getColumnLabel(i)` is the **display label of the result column**, such as an `AS` alias; `getColumnName(i)` may differ. When mapping a `ResultSet` by name, use stable aliases and do not assume both are identical.
- `getColumnType(i)` returns a code from `java.sql.Types`; `getColumnTypeName(i)` returns the type name reported by the driver. For specialized types like JSON, enum, UUID, or arrays, Java mappings can differ by driver.
- `getColumnClassName(i)` describes the Java class the driver expects to use when `getObject(i)` is called. It is **not a contract that every `getXxx()`, every conversion, and every value behaves equivalently**.
- `ResultSetMetaData.isNullable(i)` returns one of `columnNoNulls`, `columnNullable`, or `columnNullableUnknown`. `columnNullableUnknown` proves neither that the column allows nor forbids `NULL`. With expressions, arithmetic, joins, or views, nullability is more complex than the base table definition.
- `getPrecision()`/`getScale()` help understand reported limits, but do not replace testing with concrete `BigDecimal` values, rounding rules, or server casts.
- With multi-table joins, `getTableName()` or `getSchemaName()` can be empty or insufficient to trace an expression's origin; never infer business integrity from them.
- A query returning `0` rows still exposes result column metadata, but does not prove the real query with other inputs will never raise runtime errors.

### Example: Numeric Metadata and `NULL` Values

```java
// Suppose ResultSet rs is positioned at the current row:
long id = rs.getLong("account_id");
BigDecimal balance = rs.getBigDecimal("available_balance");
String note = rs.getString("note");

// getBigDecimal/getString return null for SQL NULL.
// getLong returns 0 for SQL NULL, so check when the column can be NULL:
boolean idWasNull = rs.wasNull(); // Note: another column was already read, so WRONG.
```

The snippet illustrates an **intentional bug**: `wasNull()` applies only to **the most recently read column** (here `note`), not `id`. To determine whether `id` was `NULL`, call it immediately after `getLong(...)`:

```java
long id = rs.getLong("account_id");
if (rs.wasNull()) {
    throw new SQLException("Unexpected NULL account ID");
}

BigDecimal balance = rs.getBigDecimal("available_balance");
String note = rs.getString("note");
```

Metadata declaring a primary key `NOT NULL` is helpful, yet mappers still need to read data per contract, especially when results include expressions, joins, or nullable columns. And never rely on `getColumnClassName()` to skip real value checks.

## 5. `ParameterMetaData`: Useful for Probing, Not a Universal Validator

`PreparedStatement.getParameterMetaData()` can report the count and types of `?` parameters inferred by the driver. However, not all drivers provide complete details before execution, especially for complex SQL, untyped expressions, or custom syntax.

```java
import java.sql.Connection;
import java.sql.ParameterMetaData;
import java.sql.PreparedStatement;
import java.sql.SQLFeatureNotSupportedException;
import java.sql.SQLException;

// Snippet inside a scope already owning Connection connection.
String sql = "SELECT id FROM accounts WHERE id = ?";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    try {
        ParameterMetaData parameters =
                statement.getParameterMetaData();

        System.out.println("Parameter count: "
                + parameters.getParameterCount());
        System.out.println("Parameter SQL type: "
                + parameters.getParameterType(1));
    } catch (SQLFeatureNotSupportedException unsupported) {
        System.out.println(
                "Driver does not expose parameter metadata here");
    }
}
```

You cannot conclude from `getParameterType(1)` that a user-supplied value is always valid. Some drivers return generic or unknown types, and whether the database accepts a conversion depends on actual data context. The application still must:

- Choose explicit setters such as `setLong()`, `setBigDecimal()`, `setString()`, `setObject()` per the schema contract.
- Bind parameters via `?` to avoid concatenating user input directly into SQL.
- Validate inputs and constraints at the appropriate layers.
- Catch and handle `SQLException` when `executeQuery()` or `executeUpdate()` actually runs.

Note that `getParameterMetaData()` or its getters can throw other `SQLException`s besides `SQLFeatureNotSupportedException`. Unexpected errors must be investigated; do not catch every `SQLException` and ignore it as merely "unsupported".

## 6. Batch Updates: `supportsBatchUpdates()` Does Not Mean "All or Nothing"

Example inserting a group of order lines using `PreparedStatement`:

```java
String sql =
        "INSERT INTO order_lines (order_id, product_id, quantity) " +
        "VALUES (?, ?, ?)";

try (PreparedStatement statement = connection.prepareStatement(sql)) {
    for (OrderLine line : lines) {
        statement.setLong(1, line.getOrderId());
        statement.setLong(2, line.getProductId());
        statement.setInt(3, line.getQuantity());
        statement.addBatch();
    }

    int[] counts = statement.executeBatch();
    // Interpret counts strictly per JDBC contract and actual driver.
}
```

This core snippet assumes `connection` and `OrderLine`/`lines` already exist, not a standalone program. `DatabaseMetaData.supportsBatchUpdates()` indicates the driver/database advertises batch API support, yet:

1. **Atomicity** depends on transactions, storage engines, and how the batch is processed; `executeBatch()` does not define an atomic transaction across all products by itself.
2. `executeBatch()` can throw `BatchUpdateException`. `getUpdateCounts()` holds results per JDBC rules; drivers may halt on the first error or continue processing subsequent items.
3. `Statement.SUCCESS_NO_INFO` means succeeded with unknown affected row count; `Statement.EXECUTE_FAILED` indicates an item failed when the driver continued execution and recorded it.
4. Drivers may optimize or rewrite batches into different SQL based on configuration. Batch support does not prove lower latency than individual statements for every workload.
5. When `autoCommit=false`, the transaction-owning layer decides `commit()`/`rollback()`. On partial batch failure, inspect transaction effects rather than only the items reported successful.

**Never fall back by re-sending all statements without knowing whether earlier items already ran.** Re-execution can insert duplicates, overwrite data, or fire triggers twice.

## 7. Generated Keys: API Support Does Not Guarantee Exact Mapping

`supportsGetGeneratedKeys() == true` is often checked before calling `getGeneratedKeys()` after an `INSERT`. Still, distinguish carefully:

```java
String sql = "INSERT INTO customers (name) VALUES (?)";

try (PreparedStatement statement = connection.prepareStatement(
        sql, java.sql.Statement.RETURN_GENERATED_KEYS)) {

    statement.setString(1, "Lan");
    int affected = statement.executeUpdate();

    if (affected != 1) {
        throw new SQLException("Expected exactly one inserted customer");
    }

    try (ResultSet keys = statement.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException(
                    "INSERT succeeded but no generated key was returned");
        }

        long id = keys.getLong(1);
        if (keys.wasNull()) {
            throw new SQLException("Generated customer ID is NULL");
        }

        // Use id within the contract of a successful INSERT.
    }
}
```

In the example, `connection` is created and managed in an outer layer. Table `customers` needs a DB-generated key column and the driver must support reading it as `long`; for string/UUID keys, use an appropriate getter. Even when `supportsGetGeneratedKeys()` returns `true`:

- The statement must still be prepared **requesting keys**, such as with `RETURN_GENERATED_KEYS` or explicit column names.
- `getGeneratedKeys()` may return no rows for certain SQL forms, drivers, or tables.
- Column labels, types, and column counts in the generated keys `ResultSet` vary across drivers.
- After multi-row `INSERT` or `executeBatch()`, never assume **one key per input item in exact order** unless driver documentation commits to it.
- Database-specific syntax like `RETURNING` and custom mapping strategies may be needed; adopting vendor syntax reduces SQL portability.

If the `INSERT` executed but key retrieval failed, **never re-run the `INSERT`** to "get the ID again": that can create a duplicate row. Design transactions and safe key lookup/reconciliation mechanisms instead.

## 8. Isolation Levels: Supported Level Metadata Still Needs Concurrency Tests

`DatabaseMetaData.supportsTransactionIsolationLevel(...)` and `getDefaultTransactionIsolation()` are useful for configuration. However, two DBMSs both advertising `REPEATABLE READ` can still differ in snapshot behavior, lock granularity, and conflict errors.

| Metadata | What Is Known | What Still Needs Verification |
| --- | --- | --- |
| `supportsTransactions()` | Database/driver advertises transaction support | Do the specific tables, statement types, and storage engine roll back cleanly? |
| `supportsTransactionIsolationLevel(REPEATABLE_READ)` | This isolation level is advertised as supported | How do phantoms, lost updates, write skew, blocking, and serialization failures behave? |
| `getDefaultTransactionIsolation()` | Reported default level | Does the active connection/pool override it? |
| `connection.getTransactionIsolation()` | Level currently reported by connection | Does the server implement it via snapshots, locking, or another policy? |
| `connection.isReadOnly()` | API read-only state of connection | Which write statements does the server actually reject? |

How to verify in a test environment:

1. Open two **independent** `Connection`s, setting `autoCommit=false` and the target isolation level on both **before starting transactions**.
2. Have connection A read a row; have connection B modify that row and attempt `commit()`.
3. Have connection A read again in the same transaction; record values, blocking, timeouts, or errors.
4. Run a predicate query (`WHERE status = 'PENDING'`), have B insert a matching row and commit, and observe whether A sees phantoms.
5. Test multi-row invariants (e.g., two doctors on call, each transaction putting one on leave) to uncover anomalies beyond the classic dirty/non-repeatable/phantom table.

Distinguish `supports...()` results from test observations: **seeing no phantom in one run** may happen because of a fixed snapshot, because B has not committed yet, or because B is blocked by a lock. Record execution schedules and error codes to interpret correctly.

In pooled JDBC apps, restore the isolation level after a transaction ends if a method altered it before returning the connection to use. Do not change isolation mid-transaction, and never call `setAutoCommit(true)` to "clean up" when a rollback failed: toggling auto-commit can commit an open transaction.

## 9. `ResultSet` Info and Cursor Behavior

`DatabaseMetaData` also includes methods like:

```java
boolean scrollable = md.supportsResultSetType(
        ResultSet.TYPE_SCROLL_INSENSITIVE);

boolean updatable = md.supportsResultSetConcurrency(
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE);
```

These calls ask about general driver/database capability. They do not mean every concrete `SELECT` query provides a scrollable or updatable cursor as requested. A multi-table join, aggregation, or query missing identifying keys may be ineligible for `CONCUR_UPDATABLE`.

When a specific `ResultSet` type is genuinely required, request it when creating the statement and verify the result:

```java
String sql = "SELECT id, balance FROM accounts ORDER BY id";

try (PreparedStatement statement = connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);
     ResultSet result = statement.executeQuery()) {

    int actualType = result.getType();
    int actualConcurrency = result.getConcurrency();

    if (actualType != ResultSet.TYPE_SCROLL_INSENSITIVE) {
        // Do not call previous(), absolute(), or last()
        // assuming the cursor is guaranteed scrollable.
        throw new SQLException("Scrollable ResultSet was not provided");
    }

    // Safe to read and use cursor under the reported contract.
}
```

The snippet assumes `connection` is open. `PreparedStatement` and `ResultSet` are closed with `try-with-resources`. Some drivers warn/downgrade type or concurrency requests or throw exceptions when unsupported; inspect `SQLWarning` too if the application cares about driver adjustments.

**Metadata does not replace measuring cursor performance.** A `ResultSet` reported as `TYPE_FORWARD_ONLY` does not by itself prove all data is streamed; fetch size, auto-commit settings, server cursor capability, and driver buffering also affect memory, round trips, and latency. Check driver documentation and measure real workloads.

## 10. Schema Metadata: Data May Be Missing Due to Scope, Privileges, and Naming

`DatabaseMetaData.getTables()`, `getColumns()`, `getPrimaryKeys()`, `getImportedKeys()`, and `getIndexInfo()` are useful tools when building migrations, explorers, or schema checks. Example:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;

public static void printCustomerColumns(Connection connection)
        throws SQLException {

    DatabaseMetaData md = connection.getMetaData();

    try (ResultSet columns = md.getColumns(
            null,        // catalog: per driver convention
            null,        // schema pattern
            "customers", // tableNamePattern
            "%")) {     // columnNamePattern

        while (columns.next()) {
            System.out.println(
                    "schema=" + columns.getString("TABLE_SCHEM")
                    + " table=" + columns.getString("TABLE_NAME")
                    + " column=" + columns.getString("COLUMN_NAME")
                    + " type=" + columns.getString("TYPE_NAME")
                    + " nullable=" + columns.getInt("NULLABLE"));
        }
    }
}
```

Interpret carefully:

- `tableNamePattern` and `columnNamePattern` follow SQL pattern rules; `%` and `_` have special meaning. Never pass table names with special characters as though they are always matched literally. `getSearchStringEscape()` reveals the driver's pattern escape string.
- `null` for catalog/schema follows the JDBC contract and driver behavior; do not assume it searches only the **current schema**. On some databases, pass explicit schema/catalog and account for uppercase/lowercase or quoted identifiers.
- `getTables()` can distinguish `TABLE`, `VIEW`, and other object types; do not search only `TABLE` and conclude a view does not exist.
- **Access privileges** can limit which tables and columns are visible in metadata. Returning zero rows does not prove a resource does not exist on the server.
- Schemas can change between introspection and SQL execution due to migrations or privilege updates. Avoid treating metadata as a permanent structural snapshot.
- `getColumns().getInt("NULLABLE")` has values `DatabaseMetaData.columnNoNulls`, `columnNullable`, or `columnNullableUnknown`. When distinguishing accurately, do not treat `0` in that result column as "unknown".
- Metadata for views, expressions, generated columns, and table keys can depend on driver catalog reflection; verify against real schemas and real data cases.

If an application constructs dynamic SQL from metadata, **never treat metadata values as permission to concatenate user-entered table names directly into SQL**. `?` placeholders apply to **values**, not identifiers. For dynamic table/column names, select only from system-controlled allowlists and quote according to verified database syntax.

## 11. Metadata Can Become Stale or Add Load

Metadata is often thought of as "a cheap getter call", yet real costs depend on the driver:

- The driver may query system catalogs over the network or fetch extra details from the server.
- Repeated schema introspection on every request can increase latency and load system catalogs.
- The driver/pool or application itself may cache metadata; caching cuts cost but raises the risk of stale data after migrations.
- After a schema change, previously prepared statements and previously fetched metadata may no longer match the assumptions of new operations.
- Metadata visibility and schema search paths can vary across roles, environments, and tenants.

Therefore, distinguish clearly:

**Discover capabilities at startup or configuration time:** inspect database/driver, enable corresponding features, and validate with integration tests.

**Map results within a single query:** use `ResultSetMetaData` within the query scope if dynamic structure handling is needed; avoid re-running introspection unnecessarily per `ResultSet` row.

**Verify schema after migrations:** run checks in deployment pipelines or defined checkpoints rather than letting stale metadata persist indefinitely.

**Evaluate performance:** measure metadata overhead under realistic runs, especially if catalog data would be read thousands of times per second.

Even when metadata is cached, the application must still handle `SQLException` when running SQL because privileges, schemas, data, or connections can change.

## 12. Using Metadata for Controlled Decision-Making

A safe implementation separates **probe → select → execute → verify → handle errors**:

```text
DatabaseMetaData
    │
    ▼
Feature advertised as supported?
    ├── No → choose another tested approach
    └── Yes
         │
         ▼
      Select SQL / API matching driver + database
         │
         ▼
      Execute and inspect real outcome
         ├── Succeeded → verify row count, keys, data
         └── Failed → roll back/reconcile per contract
                      before considering retry or fallback
```

Not every feature suits automatic fallback. For example, if an `INSERT` succeeded on the server and the connection failed while fetching the generated key, re-running the `INSERT` with a different strategy can create a duplicate record. If `executeBatch()` ran partially, re-sending the entire batch can cause duplicate side effects. Retry decisions must rest on **transaction outcome, idempotency, and ability to verify whether the operation already occurred**, not solely on `supports...()` values.

### Verification Matrix by Feature

| Needed Feature | Initial Metadata | Real-World Verification |
| --- | --- | --- |
| Transactions | `supportsTransactions()` | Commit/rollback on target tables, statement types, and storage engine |
| Isolation | `supportsTransactionIsolationLevel(level)` | Two connections, snapshots, blocking, serialization errors, multi-row invariants |
| Batching | `supportsBatchUpdates()` | `executeBatch()` success/failure, `BatchUpdateException`, transactions |
| Generated keys | `supportsGetGeneratedKeys()` | `RETURN_GENERATED_KEYS`, key count/type/order, batch/multi-row inserts |
| Scrollable cursor | `supportsResultSetType(type)` | `getType()` on real `ResultSet`, `previous()`/`absolute()` behavior when supported |
| Data types | `getTypeInfo()`/`ResultSetMetaData` | Round-trip insert/read of representative values, `NULL`, Unicode, decimal, timezone |
| Stored procedures | `supportsStoredProcedures()` | `CallableStatement` with `IN`/`OUT` params, cursors, transactions, privileges, driver |
| Schema | `getTables()`/`getColumns()` | Queries under exact user/schema, quoted names, privileges, and migration version |

## 13. Practice Lab: A Metadata Report Backed by Execution Evidence

Suppose you are tasked with building a feature to import multiple customers and return their newly generated IDs. Proceed in order:

1. Create a `customers` table with an auto-generated `id` key and a `name` column, using the real database/driver in your learning environment.
2. Write `MetadataInspector` to record `getDatabaseProductName()`, `getDriverVersion()`, `supportsBatchUpdates()`, and `supportsGetGeneratedKeys()`.
3. Use `PreparedStatement` with `RETURN_GENERATED_KEYS` to insert one row, call `getGeneratedKeys()`, and verify the result. Check key type and `keys.next()` instead of trusting metadata unconditionally.
4. Try a batch of three customers. Inspect `executeBatch()`, update counts, and returned generated keys; note whether the driver guarantees key order matches input order.
5. Intentionally include one failing item, such as a name exceeding column length. Observe `BatchUpdateException`, transaction behavior with `autoCommit=false`, rollback, and database state after failure.
6. Read `ResultSetMetaData` from `SELECT id AS customer_id, name FROM customers`; compare column labels and names, reported SQL/Java types, and actual values.
7. Call `getColumns()` with a different schema/user or test names containing uppercase, lowercase, and underscores; explain why results can differ.
8. Build a table separating **advertised metadata**, **observed behavior**, **driver documentation**, and **remaining risks**. Never write "unconditionally supported" based on a single successful run.

### Self-Check Questions

- Does `supportsGetGeneratedKeys() == true` guarantee `executeBatch()` returns one key per item in matching order? Why or why not?
- Why does `getColumnClassName()` not replace checking `NULL`, SQL types, and values returned from `ResultSet`?
- Under what circumstances can `getDefaultTransactionIsolation()` and `getTransactionIsolation()` differ?
- If `getTables()` returns an empty set, what factors must you check before concluding the table does not exist?
- Does `supportsBatchUpdates()` guarantee a batch commits atomically?
- Metadata reports `TYPE_SCROLL_INSENSITIVE` is supported, yet the statement does not provide the requested cursor. What should Java code do?
- When a schema migration just occurred, what problems can happen if metadata caches are not refreshed?
- Why should you not re-execute an `INSERT` simply because `getGeneratedKeys()` failed after the SQL ran?

## 14. Principles to Remember

1. **Read metadata for its intended purpose:** `DatabaseMetaData` covers capabilities and catalog, `ResultSetMetaData` covers result shape, and `ParameterMetaData` covers placeholder info.
2. **Separate advertised support from real behavior:** a `true` value does not override driver, SQL type, transaction, and data conditions.
3. **Keep contracts explicit:** determine outcomes via row counts, `ResultSet` rows, error codes, and constraints, rather than inferring from metadata.
4. **Test concurrency and failure paths:** isolation, batching, generated keys, and rollbacks can only be evaluated properly by running real scenarios.
5. **Never blindly fall back or retry writes when outcomes are uncertain:** connection errors, timeouts, or partial results require reconciliation and idempotency.
6. **Track privileges, schemas, and introspection costs:** metadata can be restricted, go stale, or trigger network round trips; caches need refresh policies.
7. **Record deployment evidence:** database, driver, versions, configuration, SQL, test data, and observed behavior are essential parts of engineering decisions.

**Conclusion:** metadata is a tool that makes JDBC applications more adaptable and observable. Use it to ask the right questions, pick strategies, and run initial checks; to decide **whether an operation is truly correct and safe**, always cross-reference driver documentation against real SQL, data, transactions, and observed outcomes on the deployed database system.
