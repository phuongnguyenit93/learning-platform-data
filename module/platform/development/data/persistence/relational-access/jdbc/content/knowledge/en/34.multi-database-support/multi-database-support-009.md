# Building a Driver and DBMS Capability Matrix

## 1. Why does a multi-DBMS JDBC application need a capability matrix?

**JDBC** provides standard APIs for Java to access relational databases: applications borrow a `Connection` from a `DataSource`, send SQL through `PreparedStatement`, iterate `ResultSet`, and execute CRUD, transactions, and batches under the `java.sql` contract. This often invites a false assumption: *having a JDBC driver means every JDBC feature works identically on every DBMS*.

In practice, the same Java code running on PostgreSQL, MySQL, SQL Server, or Oracle can diverge in:

- Support for savepoints, isolation levels, batch updates, and generated keys.
- Scrollable/updatable `ResultSet`s and multiple result sets from stored procedures.
- Syntax for pagination, UPSERT, returning values from `INSERT`, and JSON/ARRAY extraction.
- Mapping of `BOOLEAN`, `TIMESTAMP WITH TIME ZONE`, `DECIMAL`, and large objects.
- SQLState, vendor error codes, timeouts, cancellations, and post-disconnect behavior.
- SQL optimizer behavior, parameter limits, batch sizing, and locking mechanisms.

Even on the **same DB**, upgrading a **JDBC driver**, changing URL/pool properties, modifying user privileges, or changing server configuration can alter behavior. Rather than scattering `if (isPostgres)` or `try/catch` blocks throughout repositories, build an **evidence-backed capability matrix**.

The matrix answers:

1. **Which** DB + driver + configuration combinations have been tested?
2. **Which** features are needed by the domain, and to what exact extent are they supported?
3. Does evidence come from `DatabaseMetaData`, integration tests, or verified documentation?
4. When a feature is unavailable, does the **fallback** preserve correctness?
5. Who owns, reviews, and updates the matrix upon upgrades or environment changes?

**Lesson goal:** build a capability matrix with explicit statuses, conditions, and evidence; gather initial data via `DatabaseMetaData`; test critical capabilities against real JDBC connections; define safe fallbacks; and turn results into automated test/release gates.

> **Principle:** `supportsXxx() == true` is only a *driver-reported capability claim*—never proof that the entire business path works on your live schema, version, and configuration.

## 2. The matrix unit is a deployment combination, not just a database name

A simplistic table like:

```text
PostgreSQL : has transactions, has batch, has generated keys
MySQL      : has transactions, has batch, has generated keys
SQL Server : has transactions, has batch, has generated keys
```

is far too vague for operational decisions. It omits **which driver**, which versions, which storage engine, what privileges the account holds, and whether features were actually tested.

A trustworthy matrix row captures an **environment fingerprint**:

| Attribute | Meaning |
|---|---|
| `environment_id` | System-assigned test/production environment ID; omits raw hostnames or secrets |
| `dbms`, `dbms_version` | DBMS name and version, including critical engine settings |
| `jdbc_driver`, `driver_version` | Driver implementation and version |
| `jdbc_api_version` | JDBC spec level reported via metadata |
| `java_version` | JDK version running the application |
| `connection_profile` | Approved config profile: TLS, pool, charset, time zone, fetch/cursor mode |
| `schema_revision` | Applied schema/migration version |
| `db_role` | Primary, read replica, proxy route, or role affecting write capability |
| `db_privilege_profile` | Read-only, read-write, migration account, etc. |
| `tested_at`, `test_suite_revision` | Timestamp and test-suite revision producing the evidence |

Never store usernames, passwords, full JDBC URLs with credentials, private keys, or tokens in the matrix. Use controlled profile names linked to secure config storage.

### Why are versions and configuration mandatory?

For example, a driver may report batch support, yet behind a proxy, timeout handling or packet framing may differ. A `SELECT` that is updatable on a single table with a primary key becomes read-only when changed to a `JOIN`. A DB supporting transactions behaves differently if a table uses a non-transactional storage engine or mismatched config. Even when a server supports a feature, an unprivileged account still **cannot use it** at runtime.

Tie the matrix to **actual application behavior in the tested environment**, not broad promises about every mode of a database product.

## 3. Designing statuses and evidence levels

To avoid confusing "driver claims support" with "verified working," separate statuses explicitly:

| Matrix Status | Meaning | Safe to Enable in Product? |
|---|---|---|
| `VERIFIED` | Integration tests with matching schema/config ran and confirmed required behavior | Yes, if other criteria pass |
| `CONDITIONAL` | Supported only under documented conditions (SQL shape, privileges, settings, limits) | Enable only when conditions hold |
| `UNSUPPORTED` | Driver reports unsupported or tests confirm it cannot be used | No; use approved fallback |
| `UNVERIFIED` | Untested, missing evidence, or metadata unavailable | Never assume support |
| `REGRESSION` | Previously passed, now fails tests | Block release or investigate before enabling |

These are **project conventions**, not standard JDBC enums or APIs.

Each cell should hold **two layers of information**:

- **Driver claim:** `REPORTED_YES`, `REPORTED_NO`, or `UNKNOWN`, typically from `DatabaseMetaData`.
- **Observed result:** `PASS`, `FAIL`, `NOT_RUN`, or `INCONCLUSIVE`, from live tests and CI tracking.

Example:

```text
feature_id          = generated-keys.single-insert.v1
driver_claim        = REPORTED_YES
observed_result     = PASS
effective_status    = VERIFIED
condition           = insert 1 row; identity column; explicit key-column name
evidence            = jdbc-capability-it#generated-keys-01
fallback            = DB-specific RETURNING/OUTPUT when implemented & tested
owner               = data-platform
```

Never turn `UNKNOWN` into `UNSUPPORTED` merely because `DatabaseMetaData` threw an error; lack of evidence differs from negative evidence. Conversely, never automatically upgrade `REPORTED_YES` to `VERIFIED`.

## 4. Reference matrix template across multiple DBs and drivers

Before running tests, initialize every cell as **unverified**, never green by default. The example below uses three **hypothetical profiles**, not real benchmark results or claims about specific driver versions:

| `feature_id` | PostgreSQL + pgJDBC, profile A | MySQL + Connector/J, profile B | SQL Server + Microsoft JDBC, profile C |
|---|---|---|---|
| `tx.local-commit-rollback` | Unverified | Unverified | Unverified |
| `tx.savepoint` | Unverified | Unverified | Unverified |
| `tx.isolation.repeatable-read` | Unverified | Unverified | Unverified |
| `dml.batch-updates` | Unverified | Unverified | Unverified |
| `dml.generated-keys.single-insert` | Unverified | Unverified | Unverified |
| `resultset.scroll-insensitive` | Unverified | Unverified | Unverified |
| `resultset.updatable-single-table` | Unverified | Unverified | Unverified |
| `procedure.out-parameter` | Unverified | Unverified | Unverified |
| `procedure.multiple-results` | Unverified | Unverified | Unverified |
| `sql.pagination.keyset` | Unverified | Unverified | Unverified |
| `sql.upsert` | Unverified | Unverified | Unverified |
| `data.timestamp-offset-roundtrip` | Unverified | Unverified | Unverified |
| `error.timeout-cancel` | Unverified | Unverified | Unverified |

After testing each profile, replace cells with `VERIFIED`, `CONDITIONAL`, `UNSUPPORTED`, `UNVERIFIED`, or `REGRESSION` and attach concrete evidence.

**Why not include a static "PostgreSQL Yes / MySQL No" table?** Capabilities depend on server/driver versions, schemas, engines, privileges, and connection properties; a static generalization quickly goes stale, especially for configurable driver behaviors. The template above is a **testing framework**, not a compatibility claim for any product.

### Expanded cell structure

| Field | Example |
|---|---|
| `feature_id` | `resultset.updatable-single-table` |
| `status` | `CONDITIONAL` |
| `conditions` | Tested only on single-table SELECT with primary key and UPDATE privilege |
| `driver_claim` | `REPORTED_YES` |
| `test_case` | `UpdatableResultSetIT#singleTable` |
| `observed_at` | CI run date, recorded in UTC |
| `fallback_id` | `sql.update-with-where` |
| `severity` | `REQUIRED`, `OPTIONAL`, or `EXPERIMENTAL` per application needs |

`severity` reflects **application criticality**, not DB support level. Some DB features exist that you do not need; conversely, a required feature cannot be enabled on unproven assumptions.

## 5. Using DatabaseMetaData for initial discovery

`java.sql.DatabaseMetaData` is the standard JDBC API obtained from `Connection.getMetaData()`. It exposes DB name, driver name, versions, and many `supportsXxx()` methods.

Particularly useful metadata calls for the matrix:

| Capability to Check | Metadata API | Limitation |
|---|---|---|
| Transactions | `supportsTransactions()` | Does not confirm every table/engine/SQL is transactional |
| Savepoints | `supportsSavepoints()` | Requires a live transaction and rollback-to-savepoint test |
| Batch DML | `supportsBatchUpdates()` | Does not guarantee speed or exact affected row counts |
| Generated keys | `supportsGetGeneratedKeys()` | Does not guarantee specific INSERT forms or key types work |
| Isolation | `supportsTransactionIsolationLevel(level)` | Does not describe full DB snapshot/locking semantics |
| Scrollable ResultSet | `supportsResultSetType(type)` | Driver may downgrade depending on statement |
| Updatable ResultSet | `supportsResultSetConcurrency(type, concurrency)` | Actual support depends on query, keys, and privileges |
| Stored procedures | `supportsStoredProcedures()` | Does not mean OUT, functions, and `REF_CURSOR` behave alike |
| Multiple results | `supportsMultipleResultSets()` | Does not guarantee multiple simultaneously open result sets |
| Multiple open results | `supportsMultipleOpenResults()` | Independent of sequential multiple result sets |
| SQL syntax & identifiers | `getIdentifierQuoteString()`, `getSearchStringEscape()` | Does not replace testing SQL dialects or parameter binding |

### 5.1. Self-contained discovery program example

This code uses only `DataSource` and metadata; it inserts no data and never logs connection strings that might hold secrets. Failing checks record `UNKNOWN` rather than silently reporting `false`.

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import javax.sql.DataSource;

public final class JdbcCapabilityProbe {
    private JdbcCapabilityProbe() {}

    @FunctionalInterface
    private interface SqlCheck {
        boolean run() throws SQLException;
    }

    public record MetadataSnapshot(
            String databaseProduct,
            String databaseVersion,
            String driverName,
            String driverVersion,
            int jdbcMajorVersion,
            int jdbcMinorVersion,
            Map<String, String> claims) {
    }

    private static void addClaim(
            Map<String, String> claims, String id, SqlCheck check) {
        try {
            claims.put(id, check.run() ? "REPORTED_YES" : "REPORTED_NO");
        } catch (SQLException unavailable) {
            // UNKNOWN does not mean unsupported.
            // A separate error channel can log sanitized SQLState classes.
            claims.put(id, "UNKNOWN");
        }
    }

    public static MetadataSnapshot inspect(DataSource dataSource)
            throws SQLException {
        Objects.requireNonNull(dataSource, "dataSource");
        try (Connection connection = dataSource.getConnection()) {
            DatabaseMetaData md = connection.getMetaData();
            Map<String, String> claims = new LinkedHashMap<>();

            addClaim(claims, "tx.local", md::supportsTransactions);
            addClaim(claims, "tx.savepoint", md::supportsSavepoints);
            addClaim(claims, "dml.batch", md::supportsBatchUpdates);
            addClaim(claims, "dml.generated-keys",
                    md::supportsGetGeneratedKeys);
            addClaim(claims, "procedure.supported",
                    md::supportsStoredProcedures);
            addClaim(claims, "procedure.multiple-results",
                    md::supportsMultipleResultSets);
            addClaim(claims, "procedure.multiple-open-results",
                    md::supportsMultipleOpenResults);

            int scrollType = ResultSet.TYPE_SCROLL_INSENSITIVE;
            addClaim(claims, "rs.scroll-insensitive",
                    () -> md.supportsResultSetType(scrollType));
            addClaim(claims, "rs.updatable-scroll-insensitive",
                    () -> md.supportsResultSetConcurrency(
                            scrollType, ResultSet.CONCUR_UPDATABLE));
            addClaim(claims, "tx.repeatable-read",
                    () -> md.supportsTransactionIsolationLevel(
                            Connection.TRANSACTION_REPEATABLE_READ));
            addClaim(claims, "tx.serializable",
                    () -> md.supportsTransactionIsolationLevel(
                            Connection.TRANSACTION_SERIALIZABLE));

            return new MetadataSnapshot(
                    md.getDatabaseProductName(),
                    md.getDatabaseProductVersion(),
                    md.getDriverName(),
                    md.getDriverVersion(),
                    md.getJDBCMajorVersion(),
                    md.getJDBCMinorVersion(),
                    Collections.unmodifiableMap(
                            new LinkedHashMap<>(claims)));
        }
    }
}
```

Usage from tests or admin tooling:

```java
JdbcCapabilityProbe.MetadataSnapshot info =
        JdbcCapabilityProbe.inspect(dataSource);

// May be written to an access-controlled CI artifact after verifying
// metadata contains no sensitive info per policy.
String batchClaim = info.claims().get("dml.batch");
```

Notes:

1. `dataSource` is provided by the application/test with driver, server certificates, credentials, and pool configured.
2. `MetadataSnapshot` is a **probe**. Individual failing metadata calls are marked `UNKNOWN`; if `getConnection()` or `getMetaData()` fails, the whole inspection throws `SQLException`.
3. Catching `SQLException` per feature is appropriate only for **discovery**; never swallow connection errors on CRUD write paths and continue normally.
4. `getDatabaseProductVersion()` and `getDriverVersion()` are driver-supplied strings; normalize them if used as low-cardinality metric labels.
5. Never unconditionally log `DatabaseMetaData.getURL()` or `getUserName()`. URLs can expose hosts, database names, options, or credentials depending on usage.
6. If the application uses multiple `DataSource`s, inspect each separately. A bean pointing to a read-only replica is no evidence for a writable primary.

## 6. Metadata is a claim; integration tests are behavioral proof

Place both pieces of evidence side by side:

```text
DatabaseMetaData.supportsBatchUpdates() = true
                       |
                       v
           DRIVER_CLAIM = REPORTED_YES
                       |
                       v
Run real batch INSERT/UPDATE on test schema + rollback
                       |
                 +-----+-----+
                 |           |
             TEST_PASS    TEST_FAIL
                 |           |
              VERIFIED    REGRESSION/CONDITIONAL
```

Mark a feature verified only when tests exercise **the matching business workload**:

- Batch: do not stop at `supportsBatchUpdates()`; send multiple parameter sets, verify update counts, rollback, and mid-batch failures.
- Generated keys: do not stop at `supportsGetGeneratedKeys()`; execute `INSERT`, call `getGeneratedKeys()`, and verify the inserted row.
- Isolation: do not rely on claimed levels; run two concurrent transactions and observe behavior.
- Updatable `ResultSet`: do not stop at `CONCUR_UPDATABLE`; test a real supported `SELECT`, invoke `updateXxx()/updateRow()`, and test commit/rollback.
- Timeout/cancel: do not just call setters; verify how the driver and database actually react on slow queries.

**Never run side-effecting probes on production just to populate a matrix.** Use test databases matching product/version/configuration with dedicated schemas; run minimal read-only probes on production only when authorized and risk-assessed.

## 7. Transaction group: commit, rollback, savepoints, and isolation

These features directly govern CRUD correctness.

| `feature_id` | Metadata to Inspect | Live Test | Conditions & Risks |
|---|---|---|---|
| `tx.local-commit-rollback` | `supportsTransactions()` | Insert row in tx, roll back, verify row absent | Table/engine must be transactional |
| `tx.savepoint` | `supportsSavepoints()` | DML A, set savepoint, DML B, roll back to savepoint; confirm A remains, B gone | Savepoints exist only within active transactions |
| `tx.isolation.repeatable-read` | `supportsTransactionIsolationLevel(...)` | Two concurrent read/write connections; check snapshots and locks | Exact semantics vary by DB |
| `tx.isolation.serializable` | Metadata for `SERIALIZABLE` | Explicit write-skew/phantom or conflict test | May block or raise serialization failures needing retry |
| `tx.ddl-atomicity` | `dataDefinitionCausesTransactionCommit()`, `supportsDataDefinitionAndDataManipulationTransactions()` | DDL in test tx then roll back | Some DBs implicitly commit or restrict DDL |

### 7.1. Controlled savepoint probe

Illustrative test logic (test table DDL prepared per DB):

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.Savepoint;
import java.sql.SQLException;

// Inside a test with a dedicated open connection and autoCommit = false:
try (PreparedStatement add = connection.prepareStatement(
        "INSERT INTO capability_probe(marker) VALUES (?)")) {
    add.setString(1, "before-savepoint");
    add.executeUpdate();
}

Savepoint point = connection.setSavepoint("probe_b");
try (PreparedStatement add = connection.prepareStatement(
        "INSERT INTO capability_probe(marker) VALUES (?)")) {
    add.setString(1, "after-savepoint");
    add.executeUpdate();
}

connection.rollback(point);
// In the same transaction: SELECT verifies before remains and
// after was undone, then roll back the entire test fixture.
```

This snippet is **not a standalone method**; the test owns `connection`, and the fixture creates `capability_probe` with a `marker` column. Run only inside a test transaction with `autoCommit = false`—never `commit()` test rows. In `finally`, roll back the whole transaction; if rollback fails, treat the connection as unsafe per pool/driver policy.

### 7.2. Isolation metadata does not capture all MVCC details

`supportsTransactionIsolationLevel(Connection.TRANSACTION_REPEATABLE_READ)` may return `true` across several DBs, yet it is **insufficient** to assume identical snapshot or locking semantics. Phantom handling, multi-`SELECT` snapshots, and serialization errors vary by engine.

To prevent lost updates, still test `UPDATE ... WHERE version = ?`, verify `executeUpdate() == 1`, check `commit()` boundaries, and enforce retry policies. Never replace concurrency testing with a green "isolation supported" cell.

## 8. Batching, generated keys, and update counts

### 8.1. Batch updates

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Statement;

// connection is inside a test transaction, not auto-commit.
try (PreparedStatement ps = connection.prepareStatement(
        "UPDATE capability_probe SET flag = ? WHERE id = ?")) {
    for (long id : new long[]{101L, 102L, 103L}) {
        ps.setBoolean(1, true);
        ps.setLong(2, id);
        ps.addBatch();
    }
    int[] counts = ps.executeBatch();

    for (int count : counts) {
        if (count == Statement.EXECUTE_FAILED) {
            throw new IllegalStateException("Batch item failed");
        }
        if (count == Statement.SUCCESS_NO_INFO) {
            // Succeeded, but driver did not provide exact row count.
        }
    }
}
```

This snippet illustrates the core of a test; the fixture must seed those IDs and `flag`, and the transaction owner must roll back afterward.

**Items to record in the matrix:**

- Does the driver claim batch support (`supportsBatchUpdates()`)?
- Does `executeBatch()` work for the exact DML shapes your application runs?
- Does the driver return `1`, `0`, `Statement.SUCCESS_NO_INFO` (`-2`), or `Statement.EXECUTE_FAILED` (`-3`) on error?
- When one element fails, does the batch stop or continue, and what does `BatchUpdateException.getUpdateCounts()` show?
- Can an entire batch roll back inside a transaction? Does any DDL or special statement trigger an implicit commit?
- Do batch sizes, parameter counts, packet sizes, and memory limits support business volumes?

`SUCCESS_NO_INFO` **does not prove one row was affected** even when execution succeeded. If business logic requires verifying per-row impact, fall back to single-row DML or another verification check.

### 8.2. Generated keys

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

// capability_probe already has a DB-generated id column
// matching the syntax/type of the tested DB.
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO capability_probe(marker) VALUES (?)",
        Statement.RETURN_GENERATED_KEYS)) {
    ps.setString(1, "generated-key-probe");
    if (ps.executeUpdate() != 1) {
        throw new SQLException("Expected one inserted probe row");
    }
    try (ResultSet keys = ps.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new SQLException("Missing generated key");
        }
        long id = keys.getLong(1);
        if (keys.wasNull() || id <= 0 || keys.next()) {
            throw new SQLException("Unexpected generated keys result");
        }
        // Use SELECT in the same tx to cross-check id + marker.
    }
}
```

Record explicitly in the matrix: `SINGLE_ROW` vs. `MULTI_ROW`, whether key column names were specified, whether the driver returns one or multiple columns, `long` vs. UUID key types, durability across commit, and differences among INSERT variants. Passing a single-row test **never proves** batch INSERTs return keys in submission order.

When a DB offers `RETURNING`, `OUTPUT`, or equivalent syntax, track that as a **DBMS-specific SQL feature** in a separate matrix row. Never assume all drivers expose those clauses identically through `getGeneratedKeys()`.

If generated keys are missing under auto-commit, throwing an exception **does not roll back the inserted row**. In tests that must leave no data behind, use explicit transactions and roll back completely.

## 9. ResultSets, column metadata, and stored procedures

### 9.1. Scrollable / updatable ResultSets

Pairs to distinguish:

```java
ResultSet.TYPE_FORWARD_ONLY
ResultSet.TYPE_SCROLL_INSENSITIVE
ResultSet.TYPE_SCROLL_SENSITIVE
ResultSet.CONCUR_READ_ONLY
ResultSet.CONCUR_UPDATABLE
```

A DB/driver may support `TYPE_SCROLL_INSENSITIVE` without supporting `CONCUR_UPDATABLE` for that cursor type, or support it generally while **rejecting specific queries** (joins, aggregates, missing primary keys, read-only connections).

Test directly:

```java
String sql = """
        SELECT id, status
        FROM capability_probe
        WHERE id = ?
        """;

try (PreparedStatement ps = connection.prepareStatement(
        sql,
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_UPDATABLE)) {
    ps.setLong(1, testId);
    try (ResultSet rs = ps.executeQuery()) {
        if (rs.getConcurrency() != ResultSet.CONCUR_UPDATABLE) {
            throw new SQLException("Updatable cursor unavailable");
        }
        if (rs.next()) {
            rs.updateString("status", "CHECKED");
            rs.updateRow();
        }
    }
}
```

Treat this as a **dedicated test** with a properly keyed table and `UPDATE` privileges, followed by transaction rollback. Drivers may silently downgrade concurrency or fail on prepare/query. `updateRow()` does not replace `commit()`, and updatable cursors do not automatically prevent lost updates.

### 9.2. Stored procedures and multiple results

The matrix should maintain distinct rows:

| `feature_id` | Required Test |
|---|---|
| `procedure.call` | `CallableStatement` invoking a real procedure |
| `procedure.in-out` | `registerOutParameter()` and reading OUT/INOUT with proper getters |
| `procedure.multiple-results` | `execute()`, `getResultSet()`, `getUpdateCount()`, `getMoreResults()` |
| `procedure.multiple-open-results` | Keeping multiple `ResultSet`s open if genuinely needed by the domain |

Even when metadata advertises stored procedure support, **`CALL` syntax**, function vs. procedure distinctions, returned cursors, multi-result consumption, and update-count ordering can differ. Never "infer" stored procedure support solely from metadata.

In a `getMoreResults()` loop, handle `getUpdateCount() == -1` to detect the true end of results; calling `getMoreResults()` once and assuming only one result exists is wrong.

### 9.3. ResultSetMetaData, ParameterMetaData, and limitations

`ResultSetMetaData` inspects result column labels, JDBC types, precision, scale, and nullability. `ParameterMetaData` can report parameter types and counts on a `PreparedStatement`, yet **not every driver supplies complete or accurate info before execution**.

Therefore, if your application depends on `ParameterMetaData.getParameterType(index)`, create a dedicated feature test for it. Never assume every `?` placeholder can have its type resolved independently of the SQL and database context.

## 10. SQL dialect group: what JDBC does not normalize automatically

An easily overlooked point: `DatabaseMetaData` describes **driver/DB capabilities**, whereas the SQL your application writes remains bound to the target engine. JDBC does not translate PostgreSQL syntax into SQL Server or Oracle syntax.

### 10.1. Pagination

Example fetching the next 50 orders after `lastId`:

```sql
-- PostgreSQL / MySQL (illustrative)
SELECT id, status
FROM orders
WHERE id > ?
ORDER BY id
LIMIT ?;
```

```sql
-- SQL Server (illustrative)
SELECT id, status
FROM orders
WHERE id > ?
ORDER BY id
OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY;
```

```sql
-- Oracle in versions supporting row-limiting clause
SELECT id, status
FROM orders
WHERE id > ?
ORDER BY id
FETCH FIRST ? ROWS ONLY;
```

These are **syntax examples**; parameter binding in `LIMIT`/`FETCH`, schema naming, execution plans, and exact version support still require testing. If a driver rejects binding page size in that position, never concatenate arbitrary client values—validate bounds and use a suitable syntax/adapter.

`ORDER BY` with a unique tie-breaker, such as `ORDER BY created_at, id`, is what makes keyset pagination deterministic. Never equate "valid SQL syntax" with solving concurrent page drift.

### 10.2. UPSERT has no single universal syntax

Common per-DB patterns:

| DB / Syntax Family | Common Form | What to Test |
|---|---|---|
| PostgreSQL | `INSERT ... ON CONFLICT ... DO UPDATE` | Unique constraints, update counts, returned rows, concurrency |
| MySQL | `INSERT ... ON DUPLICATE KEY UPDATE` | Which colliding key triggers it, update counts, unchanged-value counts |
| SQL Server | Transactional `UPDATE` then `INSERT` with race protection, or suitable mechanism | Locks/races under concurrent inserts, constraint violations |
| Oracle | `MERGE` or version-appropriate logic | Match conditions, concurrency, triggers, update counts |

This table **guides test selection** rather than claiming identical semantics across syntaxes. For example, `MERGE` in one engine may have concurrency hazards or restrictions different from `ON CONFLICT`.

When idempotent `INSERT` is required, the matrix row must document:

- Which unique key or constraint prevents duplicates.
- Whether two competing transactions can both finish cleanly.
- Whether returned values/affected row counts are consistent under conflict.
- How retries work after deadlocks or serialization failures.
- Whether conditional `WHERE version = ?` updates prevent lost updates.

### 10.3. Key generation, returning clauses, and DB objects

`IDENTITY`, `AUTO_INCREMENT`, sequences, `RETURNING`, `OUTPUT`, JSON expressions, array operators, full-text search, stored functions, and temporary tables can all differ. Give them explicit **SQL dialect capability** rows with matching tests rather than lumping them under "standard JDBC."

Metadata like `supportsANSI92EntryLevelSQL()` or `getSQLKeywords()` helps survey SQL dialects, but never replaces executing your target SQL and verifying semantic results.

## 11. Data types group: one JDBC type name does not prove round-trip accuracy

`PreparedStatement.setXxx()` and `ResultSet.getXxx()` work with Java types, while driver mappings to concrete SQL types vary.

| Feature | Questions to Test | Notes |
|---|---|---|
| `BigDecimal` ↔ `DECIMAL/NUMERIC` | Are precision and scale preserved on write/read? | Never use `double` for money |
| `Boolean` ↔ boolean/bit/tinyint | How is `NULL` distinguished from `false`? | `ResultSet.getBoolean()` needs `wasNull()` for nullable columns |
| `LocalDate`/`LocalDateTime` | Do date, timestamp, and precision survive round-trip? | Never assume an implicit time zone on `LocalDateTime` |
| `OffsetDateTime` | Do driver and SQL type preserve instant/offset per contract? | Some DBs normalize offsets; compare by business requirement |
| `UUID` | Does binding/`getObject(..., UUID.class)` work reliably? | Some DBs use native UUID, others string/binary |
| JSON | Are column type, binding, and reading compatible? | May require vendor-specific types or strings |
| ARRAY | Does `Connection.createArrayOf()` work? | Mechanisms and SQL type names are DB-specific |
| BLOB/CLOB | Streams, lengths, memory, `free()`, null handling | Drivers may buffer; constant RAM is not guaranteed |
| String/Unicode | Vietnamese accents, emojis, collation, normalization | Both DB and connection charset/collation matter |

### Monetary accuracy test example

```java
import java.math.BigDecimal;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

BigDecimal expected = new BigDecimal("123456.78");
try (PreparedStatement ps = connection.prepareStatement(
        "INSERT INTO capability_amounts(id, amount) VALUES (?, ?)")) {
    ps.setLong(1, 1001L);
    ps.setBigDecimal(2, expected);
    ps.executeUpdate();
}

try (PreparedStatement ps = connection.prepareStatement(
        "SELECT amount FROM capability_amounts WHERE id = ?")) {
    ps.setLong(1, 1001L);
    try (ResultSet rs = ps.executeQuery()) {
        if (!rs.next() ||
                rs.getBigDecimal(1).compareTo(expected) != 0) {
            throw new SQLException("DECIMAL round-trip failed");
        }
    }
}
```

This snippet is a **test body** running inside a defined connection/transaction and fixture table; roll back afterward. `compareTo()` checks numerical equality without requiring matching `BigDecimal` scales. If exact scale preservation is required, add a separate `scale()` assertion.

### Temporal types need boundary testing

Testing one timestamp for "today" is insufficient. Test suites should cover:

- Month/year boundaries and leap days where valid.
- DST transitions if the application serves DST-observing regions.
- Sub-millisecond precision if required by the domain.
- Nullable SQL columns and Java `null` values.
- Driver/version behavior for `setObject()` and `getObject(..., OffsetDateTime.class)`.

Never assume `TIMESTAMP WITHOUT TIME ZONE` represents a UTC instant. The matrix should document the **application's temporal model** and any session/driver time-zone settings affecting output.

## 12. Errors, timeouts, cancellation, and connection security

Operational behaviors unrelated to schema are equally critical across multiple DBs: how drivers report errors and react when networks drop or statements cancel.

| `feature_id` | Test Scenario | Evidence to Record |
|---|---|---|
| `error.unique-violation` | Insert duplicate unique value | SQLState, vendor code, is transaction still usable? |
| `error.deadlock-retryable` | Two transactions create controlled contention | Error classification, rollback, full-tx retryability |
| `error.query-timeout` | `setQueryTimeout()` on slow SQL | `SQLException` type, elapsed time, connection health |
| `error.statement-cancel` | Another thread calls `Statement.cancel()` | Did server SQL stop, races, cleanup |
| `error.network-drop` | Test proxy severs connection | Driver exits blocking I/O; pool evicts dead connection |
| `error.commit-unknown` | Lost response during/after commit | Reconciliation/idempotency flow; never assume rollback |
| `security.server-identity` | TLS with valid/invalid CA and matching/mismatched SAN | Bad certificates must be rejected |

Never lump every `SQLException` into one generic "RETRYABLE" bucket. A unique-constraint failure is a business conflict, while losing a connection during commit yields an **unknown outcome**. SQLState `08` typically covers connection errors and `40` transaction rollbacks, yet exact codes and behavior must be tested on the real driver.

**Important:** `Thread.interrupt()` or `Future.cancel(true)` does not guarantee server-side SQL stops executing. `Statement.cancel()` and `setQueryTimeout()` also have limitations and races. Matrix rows should verify worker/statement termination, transaction cleanup, and zero leaked pool connections.

### TLS is part of connection capability

An encrypted connection **is not necessarily server-authenticated**. In the matrix, avoid vague `security.tls = yes` entries; require `TLS_REQUIRED_AND_HOSTNAME_VERIFIED`, backed by negative tests with untrusted CAs, expired certificates, and mismatched hostnames. SSL/TLS driver properties are **vendor-specific**—never copy PostgreSQL settings verbatim onto SQL Server or MySQL.

## 13. Designing capability-driven fallbacks instead of scattering if/else in business logic

A matrix only pays off when the application selects the **right execution path** cleanly. Organize a `SqlDialect` or `DatabaseCapabilities` component instantiated at startup from approved config and verified test results.

```mermaid
flowchart TD
    Deploy["Deploy with configured DB + driver + profile"] --> Fingerprint["Identify version and profile"]
    Fingerprint --> Matrix["Consult matrix with test evidence"]
    Matrix --> Required{"Are REQUIRED features VERIFIED?"}
    Required -->|No| Block["Block feature/deployment or use approved fallback"]
    Required -->|Yes| Configure["Select SqlDialect / capability adapter"]
    Configure --> Repository["Repository uses PreparedStatement"]
    Repository --> DB["Database"]
```

### 13.1. Clear API boundaries

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

interface SqlDialect {
    String selectNextOrdersSql();
}

final class LimitDialect implements SqlDialect {
    @Override
    public String selectNextOrdersSql() {
        return """
                SELECT id, status FROM orders
                WHERE tenant_id = ? AND id > ?
                ORDER BY id
                LIMIT ?
                """;
    }
}

final class OffsetFetchDialect implements SqlDialect {
    @Override
    public String selectNextOrdersSql() {
        return """
                SELECT id, status FROM orders
                WHERE tenant_id = ? AND id > ?
                ORDER BY id
                OFFSET 0 ROWS FETCH NEXT ? ROWS ONLY
                """;
    }
}
```

Both adapters accept the same three parameters `(tenantId, lastId, pageSize)` and return the same result ordering; differences stay encapsulated in the dialect. These SQL strings are templates only; still verify page-size parameter binding, data types, and execution plans on your chosen DB/driver profile.

For more complex behaviors, an adapter can expose `insertReturningId(...)` or `upsert(...)` with **identical business contracts** backed by DB-specific SQL implementations.

### 13.2. Avoid fallbacks that alter business semantics

| Unavailable Feature | Viable Fallback to Consider | Disallowed Shortcut |
|---|---|---|
| Updatable `ResultSet` | `UPDATE ... WHERE id = ? AND version = ?` | Dropping version check and causing lost updates |
| Batch updates | Multiple `executeUpdate()` calls inside one transaction | Defaulting each statement to auto-commit when atomicity is required |
| Generated keys | Tested DB-supported `RETURNING`/`OUTPUT` mechanism | Using `SELECT MAX(id)` to guess newly generated IDs |
| Savepoints | Smaller independent transactions or workflow adjustments | Pretending partial rollback works when only full rollback exists |
| `ParameterMetaData` | Explicit SQL/JDBC type binding from schema/domain mapping | Probing parameter types unreliably with nulls |
| Query timeout | Server-side statement/lock timeouts plus network timeouts | Trusting `Future.cancel(true)` to stop server SQL |
| SQL UPSERT | Transaction + unique constraint + controlled retry | Using `SELECT` then `INSERT` without concurrency protection |

A sound fallback **preserves business contracts and security invariants**, rather than merely suppressing exceptions.

## 14. Turning the matrix into a versioned, verifiable artifact

No single format fits every organization, yet every result should **trace back to the exact test suite and configuration** that produced it. The YAML sample below lives inline in this document for illustration—**it is not a config file created in the workspace**:

```yaml
matrix_schema_version: 1
profile:
  id: pg-integration-rw
  dbms: PostgreSQL
  dbms_version: "<read from DatabaseMetaData in CI>"
  jdbc_driver: pgJDBC
  driver_version: "<read from DatabaseMetaData in CI>"
  java_version: "<read from test runtime>"
  schema_revision: "migration-set-A"
  connection_profile: "tls-verified-rw"
evidence:
  test_suite: "jdbc-capability-it"
  run_id: "example-ci-run-id"
  source_revision: "example-commit-id"
  tested_at_utc: "<generated by CI>"
features:
  - id: tx.savepoint
    metadata_claim: REPORTED_YES
    observed: PASS
    status: VERIFIED
    conditions: "Transactional table; explicit transaction"
    test_case: "SavepointIT#rollsBackOnlyAfterMarker"
    fallback: null
  - id: dml.generated-keys.batch
    metadata_claim: REPORTED_YES
    observed: NOT_RUN
    status: UNVERIFIED
    conditions: "Batch-generated IDs and ordering untested"
    test_case: "GeneratedKeysIT#batchOrder"
    fallback: "Single-row INSERT until verified"
```

**These values are sample placeholders only**, making no claim of an actual CI run or real pgJDBC outcomes. In real artifacts, every `observed: PASS` must link to real test evidence.

### Matrix quality-control rules

1. Never mark `VERIFIED` unless `observed` is `PASS` with linked test-case evidence.
2. Never replace `NOT_RUN` with `PASS` based solely on `DatabaseMetaData`.
3. Any significant driver, database, schema, or profile change requires re-evaluating affected cells.
4. `CONDITIONAL` entries must record testable conditions, never vague notes like "depends on DB."
5. When `REPORTED_NO` appears yet tests seem to pass, flag the discrepancy for investigation; never alter metadata or conceal evidence.
6. When `REPORTED_YES` appears yet tests fail, never silently enable the feature.
7. A `REQUIRED` feature without a sound fallback must block deployment paths that depend on it.
8. Never store raw credentials or JDBC URLs containing passwords in CI artifacts.

## 15. Cross-DB CI testing plan

Organize test suites by **feature contract** rather than driver names in business code.

| Test Group | Example Test Name | Required Data / Fixture |
|---|---|---|
| Metadata/fingerprint | `DatabaseProfileIT#reportsVersion` | Read-only test connection |
| Transactions | `TransactionIT#rollbackAtomic` | Two transactional tables |
| Savepoints | `SavepointIT#partialRollback` | Test rows and dedicated connection |
| Isolation | `IsolationIT#repeatableRead` | Two sessions, latches, timing rules |
| Batching | `BatchIT#countsAndRollback` | Multiple IDs plus one failing item |
| Generated keys | `GeneratedKeysIT#singleInsert` | DB-appropriate auto-ID table |
| ResultSets | `CursorIT#updatableSingleTable` | Primary key, UPDATE privilege, matching isolation |
| Stored procedures | `ProcedureIT#outAndMultipleResults` | Per-dialect test procedure |
| SQL dialect | `PaginationIT#seekPage` | Rows with duplicate `created_at`/IDs to test tie-breakers |
| Data types | `TypeMappingIT#moneyAndTime` | DECIMAL, timestamps, nulls, Unicode |
| Timeout/cancel | `CancelIT#cancelsLongQuery` | Test DB, slow query, coordinated worker |
| Network/TLS | `ConnectionIT#rejectsWrongHostname` | Isolated test proxy/certificates |

### 15.1. Orchestrating multiple test databases

Use CI service containers or isolated staging DBs with these steps:

1. Provision the DB and driver profile from the matrix.
2. Create schemas via dialect-appropriate migrations; isolate fixtures/seeds per test.
3. Capture initial metadata; verify versions, roles, and privileges.
4. Run identical contract tests; encapsulate SQL differences in fixtures/dialects.
5. Run concurrency and fault-injection suites in isolated environments with global timeouts.
6. Roll back or clean up data; verify no hung sessions, locks, or test jobs remain.
7. Emit results with statuses and evidence IDs; compare against the approved matrix.
8. If a required feature regresses, block release or switch to a verified fallback.

Never run only embedded databases and assume PostgreSQL/MySQL/SQL Server behave alike. Embedded DBs help unit and mapping tests, yet rarely verify target SQL dialects, isolation behavior, or network failures faithfully.

### 15.2. JUnit 5 example verifying metadata and experimental contracts

```java
import javax.sql.DataSource;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

final class CapabilityMetadataIT {
    private final DataSource dataSource;

    CapabilityMetadataIT(DataSource dataSource) {
        this.dataSource = dataSource; // Test harness provides DataSource.
    }

    @Test
    void fingerprintsRealDriverAndDatabase() throws Exception {
        JdbcCapabilityProbe.MetadataSnapshot snapshot =
                JdbcCapabilityProbe.inspect(dataSource);

        assertNotNull(snapshot.databaseProduct());
        assertFalse(snapshot.databaseProduct().isBlank());
        assertNotNull(snapshot.driverName());
        assertFalse(snapshot.driverName().isBlank());
        assertTrue(snapshot.claims().containsKey("tx.local"));

        // Do not assert "tx.local == YES" before confirming
        // profile/requirements; snapshot does not replace transaction tests.
    }
}
```

This test class is an **illustrative skeleton**: you need a JUnit extension, factory, or test fixture supplying `DataSource` to the constructor, as JUnit does not inject arbitrary parameters automatically. In Spring Boot, use a test context with `@Autowired` or a custom factory/setup. Never put this test in production flows, and never infer from metadata assertions that DML/transactions are verified.

### 15.3. Never write timing-dependent concurrency assertions

Isolation or cancellation tests should synchronize workers with `CountDownLatch` or verifiable server-state checks. `Thread.sleep(100)` merely guesses when the server started, causing flaky CI failures. Every test triggering network faults or holding locks must clean up resources in `finally` under an **overall timeout**.

## 16. Process for updating the matrix when drivers or DBs change

A capability matrix stays valuable only when **maintained across the release lifecycle**.

```mermaid
flowchart TD
    Change["Upgrade JDBC driver / DB version / connection profile"] --> Impact["Identify affected feature contracts"]
    Impact --> CI["Run metadata + integration + negative tests"]
    CI --> Result{"Any regression on REQUIRED features?"}
    Result -->|Yes| Hold["Block deployment or update adapter/fallback"]
    Result -->|No| Review["Approve evidence & update version matrix"]
    Review --> Deploy["Canary rollout / monitor telemetry"]
    Deploy --> Feedback["Collect real incidents & runtime behavior"]
    Feedback --> Impact
```

Changes that should trigger verification:

- Upgrading the JDBC driver, Java runtime, or `DataSource`/pool library.
- Upgrading the DB server or changing isolation, time zone, encoding, or storage-engine settings.
- Moving from primary to replica, adding proxies/SSL termination, or changing TLS/certificate profiles.
- Altering schema migrations, key-generation types, triggers, unique constraints, or stored procedures.
- Changing batching strategies, query timeouts, fetch sizes, or cursor types.
- Switching between two drivers for the same DB, or changing managed DB providers.

When a discrepancy appears only in production, never quickly "flip the matrix cell to PASS" from a single successful operation. Document the case, reproduce safely, classify the **feature contract**, and add a regression test.

### Post-deployment observability

Telemetry should use bounded `feature_id`/`query_id` tags, `SQLState` error categories, durations, fallback counts, and transaction outcomes. Never log passwords, raw bind values, SQL with inline literals, or `ResultSet` payloads just to debug drivers.

Even a feature marked `VERIFIED` in CI can hit operational errors from networks, load, permissions, or config drift; the matrix is **compatibility proof for tested configurations**, not a promise of zero runtime failures.

## 17. Common mistakes when building a capability matrix

| Mistake | Consequence | Better Practice |
|---|---|---|
| Writing broadly "DB X supports JDBC" | Hides driver, version, and config differences | Attach full environment fingerprints |
| Treating `supportsXxx() == true` as a production guarantee | Specific SQL or schemas still fail | Test behavior on the real workload |
| Treating metadata exceptions as `false` | Loses unknown-state information | Record `UNKNOWN`/`UNVERIFIED` |
| Marking everything green from marketing docs | Zero proof in your real environment | Link test cases and CI runs |
| Mixing engine capability with user privileges | Admin tests pass, app runtime account fails | Test using runtime privilege profiles |
| Testing single-row generated keys and extrapolating to batches | Batches may differ in keys or ordering | Create separate feature IDs per use case |
| Inferring `CONCUR_UPDATABLE` from `TYPE_SCROLL_INSENSITIVE` | Cursors silently downgrade to read-only | Test every type/concurrency pair with real SQL |
| Assuming `REPEATABLE_READ` gives identical snapshots everywhere | Broken concurrency logic on other DBs | Test real isolation across two sessions |
| Using one `LIMIT` syntax across all DBs | Syntax errors when switching drivers/DBs | Isolate SQL dialects and test parameter binding |
| Falling back to `SELECT MAX(id)` for generated keys | Picks up IDs from concurrent transactions | Use tested key-retrieval mechanisms |
| Falling back from batching to auto-commit single statements | Loses atomicity on mid-stream failure | Preserve transactions when required |
| Ignoring decimal, time-zone, or null edge cases | Corrupted money, drifted times, or lost `NULL`s | Run boundary round-trip tests |
| Running only mock JDBC unit tests | Fails to test driver, network, or DB semantics | Add integration suites on real DBs |
| Saving raw JDBC URLs or credentials in reports | Leaks secrets and infrastructure | Reference approved profile IDs |
| Failing to version the matrix | Stale results applied to new drivers | Track revisions and re-run on changes |
| Calling `getMoreResults()` once and stopping | Drops update counts or subsequent result sets | Implement the full multi-result loop |
| Testing timeout/cancel only via `Future.cancel(true)` | Server SQL may keep running | Observe statement/worker completion and cleanup |
| Equating `executeUpdate() == 1` with durable commit | False success on failed commits | Reconcile actual transaction outcomes |

## 18. Practice exercise: building a matrix for two JDBC environments

**Context:** a Java service must support two DB profiles—for instance, one PostgreSQL environment and one MySQL environment. Each profile has its driver, `DataSource`, read-write account, and dedicated test schema. Never use production accounts or real customer data.

### Lab A — Collecting metadata and fingerprints

1. Run `JdbcCapabilityProbe.inspect(dataSource)` for each profile.
2. Record DB name, DB version, driver name, driver version, and JDBC API version.
3. Capture claims for `transactions`, `savepoints`, `batch`, `generatedKeys`, `ResultSet`, `storedProcedures`, and `isolation`.
4. Output statuses as `REPORTED_YES`, `REPORTED_NO`, or `UNKNOWN`; **do not** mark any cell `VERIFIED` yet.
5. Compare fingerprints against expected profiles; explain why raw connection strings with passwords must never be stored.

### Lab B — Testing transactions, batching, and generated keys

1. Provision fixtures with transactional tables, auto-generated primary keys, and per-DB unique constraints.
2. Using two `Connection`s, test rollback, savepoints, and a synchronized isolation scenario.
3. Run batches of 3–5 commands covering both success and a mid-batch violation; inspect update counts and rollback.
4. `INSERT` one row, read `getGeneratedKeys()`, and verify via `SELECT`.
5. If any probe fails, record `UNSUPPORTED` or `CONDITIONAL` with evidence rather than guessing in production code.

### Lab C — SQL dialects and data types

1. Execute the same ID-based pagination request via `LimitDialect`/per-DB adapters.
2. Seed rows sharing timestamps to confirm `ORDER BY created_at, id` stability.
3. Test equivalent UPSERT commands per DB with a unique key and two competing workers.
4. Write/read `BigDecimal("123456.78")`, Vietnamese Unicode, nulls, and timestamps with time zones per contract.
5. Create dedicated matrix entries for any types failing round-trip on a profile.

### Lab D — CI, fallbacks, and regressions

1. Mark transaction rollback, TLS server verification, and single-row generated keys `REQUIRED` if business-critical.
2. Simulate `supportsGetGeneratedKeys()` returning true while tests fail to return keys; keep status `UNVERIFIED`/`REGRESSION` until fixed.
3. Configure a fallback using `RETURNING`/equivalent SQL **only after testing the adapter**; otherwise block features needing keys.
4. Upgrade a driver version in the test environment, re-run tests, and diff cells before vs. after.
5. Produce a release report listing certified profiles, required features, test evidence, fallbacks, and residual risks.

### Self-assessment questions

- Why is "DBMS supports JDBC" insufficient to conclude every feature works?
- What does `DatabaseMetaData.supportsBatchUpdates() == true` prove, and what does it leave unproven?
- How do `REPORTED_NO`, `UNKNOWN`, `UNVERIFIED`, and `REGRESSION` differ?
- Why do single-row INSERT and batch INSERT generated keys need separate feature tests?
- Is `supportsResultSetConcurrency()` enough to prove every `SELECT JOIN` is updatable?
- Does matching isolation level names across two DBs guarantee identical phantom/snapshot behavior?
- If a database lacks `LIMIT ?`, what is a safer approach than concatenating request page sizes?
- Why can switching from `BatchUpdate` to multiple auto-commit statements break correctness?
- When upgrading a JDBC driver, how must prior `VERIFIED` evidence be treated?
- Why must feature statuses **never** rely on mock unit tests instead of integration tests?

### Summary

**A JDBC capability matrix is an evidence-backed map of a specific DB + driver + version + configuration + privilege + workload combination**, never a simple yes/no table per database brand. `DatabaseMetaData` helps survey transaction, savepoint, batch, generated-key, `ResultSet`, and stored-procedure claims, yet only **integration tests** verify real SQL, data types, isolation, timeouts, and error behavior. Separate driver claims from observed results; record `VERIFIED`, `CONDITIONAL`, `UNSUPPORTED`, `UNVERIFIED`, and `REGRESSION` strictly from evidence. Design adapters and fallbacks that **preserve business correctness**, enforce required features in CI, and update the matrix on every driver, DB, schema, or connection-profile change. That lets applications leverage standard JDBC without falsely assuming all engines share identical semantics.
