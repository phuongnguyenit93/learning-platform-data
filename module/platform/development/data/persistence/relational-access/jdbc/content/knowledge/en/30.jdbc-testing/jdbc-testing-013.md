# Testing Compatibility When Changing Drivers or Database Versions in JDBC

A Java application can run **JDBC** stably for years on a particular JDBC driver and database version. When upgrading the driver for security patches, changing JDKs, upgrading the database server, or migrating deployment environments, `SELECT 1` may still succeed while another behavior shifts: `getGeneratedKeys()` returns keys differently, `executeBatch()` reports different update counts, Unicode strings change, transactions hit new isolation errors, or timeouts stop firing as before.

Therefore, **compatibility testing** asks more than "can the new driver connect?"—it verifies that **all application behavior relying on JDBC still satisfies business and operational contracts after the change**. That is the focus of **"Testing Compatibility When Changing Drivers or Database Versions"**, in the **JDBC Testing** chapter of the **JDBC** module.

This lesson centers on core APIs: `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, transactions, batching, generated keys, metadata, timeouts, and error handling. We will design a **repeatable contract test suite** across a driver/database matrix, surface meaningful differences, and integrate results into CI and safe rollout workflows.

**Core principle:** compatibility must be verified **across the exact behaviors the application actually uses**, on **the exact target version combinations**. Compiling Java cleanly, checking `DatabaseMetaData` feature flags, or seeing one `getConnection()` succeed are never enough.

## 1. JDBC "Compatibility" Has Multiple Layers

When changing drivers or DBMS versions, verify at least six layers:

| Compatibility Layer | Question to Answer | Example Differences |
| --- | --- | --- |
| **Binary / API** | Does the new driver work with our Java/JDBC version? | Higher minimum JDK, removed dependencies, or changed classes |
| **Connectivity & Security** | Do URLs, `DataSource`, auth, TLS, and pooling still work? | TLS property changes, stricter cert verification, altered connect timeouts |
| **SQL & Schema** | Are repository queries, migrations, types, and DB functions still valid? | New reserved keywords, stricter casts, changed collations or syntax |
| **JDBC Data Mapping** | Do `PreparedStatement`/`ResultSet` read and write values identically? | Numeric, date/time, `NULL`, Unicode, JSON/UUID/array differences |
| **Transactions & Concurrency** | Do commit, rollback, isolation, locks, and retries uphold invariants? | Different blocking, more serialization failures, changed auto-commit handling |
| **Performance & Operations** | Do pooling, query plans, batching, timeouts, and resources meet SLOs? | Higher p99, changed query plans, slower connects, unoptimized batches |

An upgrade can be **functionally compatible** yet **operationally incompatible**: every query returns right values while p99 climbs past API timeouts. Conversely, speed can improve while business correctness breaks due to altered `BigDecimal` rounding.

### Separate Two Distinct Change Types

**Changing driver while holding database fixed:** more likely to affect JDBC URL parsing, wire protocol, Java type mappings, `SQLState`/exceptions, batching, generated keys, fetch size, timeouts, or TLS defaults. Server-side SQL has not moved, yet the access path changed.

**Changing database version while holding driver fixed:** more likely to affect the SQL parser, optimizer, schema metadata, types, collations, transactions, locks, privileges, triggers, and resource limits. Your current driver may **fall outside the vendor's supported matrix** for the new server.

If **changing both driver and database together**, preserve root-cause attribution: new bugs could stem from the driver, the DB, or their interaction. Whenever possible, test incremental steps first—or maintain a matrix that isolates each factor.

## 2. Building a Version Matrix and Assumptions to Verify

A test plan must name the **baseline** and **candidate** versions explicitly. Illustrative matrix without tying to specific vendor releases:

| Environment | JDK | JDBC Driver | Database Server | Purpose |
| --- | --- | --- | --- | --- |
| **Baseline** | JDK A | Driver D1 | DB S1 | Captures currently accepted behavior |
| **Driver candidate** | JDK A | Driver D2 | DB S1 | Isolates changes introduced by the driver |
| **Database candidate** | JDK A | Driver D1 (if supported) | DB S2 | Isolates server changes; skip unsupported combos |
| **Release candidate** | Target JDK | Driver D2 | DB S2 | Verifies the exact deployment combination |

Not every combination is valid. Consult **official support matrices** from driver/database/JDK vendors upfront and deploy only supported pairs. Mark unsupported cells **NOT SUPPORTED**—never log them as app `FAIL`s or ship them to production.

Settings to lock down or record:

- JDK version, driver artifact, database product/edition, server version, and patch level.
- JDBC URL, driver properties, auth/TLS modes, trust stores, and secret rotation.
- `DataSource`/pool implementation, version, `maximumPoolSize`, timeouts, validation, auto-commit, isolation.
- Schema/migration version, extensions/plugins, collations, charsets, time zones, and DB/session settings.
- OS/container images, architecture, network zone, proxies/endpoints, DNS, and connection limits.
- Dataset size, indexes, workload, concurrency levels, and fixture cleanup methods.
- Database-specific features in use: stored procedures, JSON, arrays, generated keys, server cursors, etc.

### Collecting Environment Identity via JDBC APIs

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.SQLException;

public static void printEnvironment(Connection connection)
        throws SQLException {

    DatabaseMetaData meta = connection.getMetaData();

    System.out.println("DB product: "
            + meta.getDatabaseProductName());
    System.out.println("DB version: "
            + meta.getDatabaseProductVersion());
    System.out.println("Driver name: "
            + meta.getDriverName());
    System.out.println("Driver version: "
            + meta.getDriverVersion());
    System.out.println("JDBC API level: "
            + meta.getJDBCMajorVersion() + "."
            + meta.getJDBCMinorVersion());
    System.out.println("Current autoCommit: "
            + connection.getAutoCommit());
    System.out.println("Current isolation: "
            + connection.getTransactionIsolation());
}
```

This helps tag test reports, yet **metadata is merely what driver/server declare**, not proof of execution behavior. Never print usernames, passwords, raw JDBC URLs, or sensitive `Properties` into CI logs.

## 3. Designing Contract-Based Tests, Not Driver-Detail Tests

The core goal is running **the same scenario suite** against baseline and candidate with **identical business invariants**, then comparing results.

```text
             Compatibility contract
          (Java application expectations)
                        │
              ┌─────────┴───────────┐
              ▼                     ▼
       Baseline profile       Candidate profile
      Driver D1 + DB S1      Driver D2 + DB S2
              │                     │
              ▼                     ▼
      Run identical tests    Run identical tests
              │                     │
              └─────────┬───────────┘
                        ▼
         Compare pass/fail + deltas in
         results, errors, timing, resources
                        │
                        ▼
               Upgrade release gate
```

Each *contract test* should define:

1. **Initial state:** schema, fixture rows, permissions, isolation, and connection state.
2. **Operations:** exact SQL or DAO methods and parameters executed.
3. **Functional outputs:** row counts, field values, order when `ORDER BY` is present, `NULL` handling, expected errors.
4. **Data invariants:** no duplicate writes, no lost updates, proper rollbacks, valid balances/stock.
5. **Operational bounds:** timeouts, memory, latency, connection counts, lock waits, acceptable error rates.
6. **Cleanup:** rollback or controlled deletion without relying on prior test state.

Distinguish three verdicts:

| Verdict | When Applied | Meaning |
| --- | --- | --- |
| **PASS** | All required invariants satisfied | Compatible within tested contract scope |
| **FAIL** | Wrong values, broken transactions, missing grants, unexpected SQL errors | Blocks upgrade until explained and fixed |
| **NOT APPLICABLE / UNSUPPORTED** | Feature unused or outside support matrix | Not counted as PASS; reason and impact recorded |

Never turn a behavioral difference into PASS merely because "the new driver does it differently now." If a new behavior is acceptable, **update the contract intentionally** with review and evidence. Conversely, never hardcode **non-contract details** such as exact driver-specific English error phrasing.

## 4. Preparing Order-Independent Schemas and Test Data

A common error is running compatibility tests against a database pre-populated from earlier runs, making unique-key failures, transaction states, and counts impossible to interpret.

For the **portable smoke** suite below, assume the table was created by each DBMS's corresponding migration:

```sql
CREATE TABLE jdbc_compat_probe (
    id VARCHAR(36) PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    amount DECIMAL(18, 2) NOT NULL,
    note VARCHAR(200),
    version BIGINT NOT NULL
);
```

Purpose of each column:

- `id`: test-generated UUID string preventing collisions during parallel runs.
- `display_name`: checks Unicode and special characters.
- `amount`: checks exact `BigDecimal` arithmetic.
- `note`: checks SQL `NULL` handling.
- `version`: checks conditional updates and optimistic-locking conflicts.

This DDL is **near-portable SQL**, not guaranteed to run verbatim on every DB. Where an engine needs different types or syntax, provision equivalent schemas via dedicated migrations and run **the exact same behavioral test code**. Never relax invariants just to make one platform pass.

### Fixture Governance

- Run on a **dedicated test database**, never production.
- Build schemas using the application's real migration tool. Test **upgrading from older schemas**, not only clean installs.
- Generate per-test IDs and avoid test-order dependencies. Prefer rollback when transactions are fully reversible; use explicit cleanup for DDL or commit/failover tests.
- Avoid shared tables where concurrent tests mutate the same row unintentionally.
- Keep DB passwords out of test sources, console logs, and archived artifacts.
- When using DB containers, match **exact product/version** and TLS/time-zone/collation settings to deployment; containers are simply a repeatable provisioning mechanism.

**Never treat a fake DB's "compatibility mode" as sole evidence** for PostgreSQL, Oracle, MySQL, or SQL Server. Dialect emulation never replaces the real driver, server, locks, transactions, error codes, and optimizer.

## 5. First Test: Connectivity and Infrastructure Settings

Before running functional SQL, test the entry path:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.SQLException;

public static void checkConnection(DataSource dataSource)
        throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        if (connection.isClosed()) {
            throw new AssertionError("Received a closed connection");
        }

        printEnvironment(connection);

        System.out.println("AutoCommit="
                + connection.getAutoCommit());
        System.out.println("ReadOnly="
                + connection.isReadOnly());
        System.out.println("Isolation="
                + connection.getTransactionIsolation());
    }
}
```

Connection cases to include:

| Scenario | Verification |
| --- | --- |
| Connection from `DataSource` | Opens and closes cleanly; no leaked or lingering active connections |
| Pooled connections | Borrow/return works; max/idle/validation configs do not break under new driver |
| TLS and server verification | Valid cert succeeds; invalid CA/hostname fails |
| Auth and permissions | Valid credentials and read/write roles work; no silent downgrade to weaker auth |
| URL and driver properties | New driver parses host, database, schema, TLS, and timeouts as intended |
| Restart / failover | Broken connections detected and evicted; in-flight writes handle unclear outcomes |
| Session state | `autoCommit`, isolation, read-only, schema/role reset before connection reuse |

**Never assume `connection.isValid(5)` returning true proves all SQL works.** It is only a driver-implemented liveness signal. A live connection can still lack table privileges, mis-map data types, or time out on real queries.

Security note: tests intentionally injecting invalid certificates or severing sockets belong strictly in **controlled test environments**, never against shared databases.

## 6. Testing CRUD and Data Types with a Repeatable JDBC Probe

A solid smoke test runs **identical Java code** against baseline and candidate. It checks **real values** and transaction rollback, not merely whether `INSERT` threw an exception.

The example below assumes `jdbc_compat_probe` from Section 4 exists. The runner supplies a `DataSource` configured per environment. It generates a UUID, writes and reads back Unicode, `DECIMAL`, and SQL `NULL`, executes versioned updates, and rolls back.

```java
import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.util.UUID;

public final class JdbcCompatibilityProbe {
    private JdbcCompatibilityProbe() {
    }

    public static void verify(DataSource dataSource)
            throws SQLException {

        String id = UUID.randomUUID().toString();
        String expectedName = "Cà phê Đà Lạt";
        BigDecimal expectedAmount = new BigDecimal("12345.67");

        try (Connection connection = dataSource.getConnection()) {
            boolean originalAutoCommit = connection.getAutoCommit();
            if (!originalAutoCommit) {
                throw new SQLException(
                        "Probe requires a connection outside a transaction");
            }

            connection.setAutoCommit(false);
            boolean transactionEnded = false;
            Throwable primary = null;

            try {
                String insert =
                        "INSERT INTO jdbc_compat_probe " +
                        "(id, display_name, amount, note, version) " +
                        "VALUES (?, ?, ?, ?, ?)";

                try (PreparedStatement statement =
                             connection.prepareStatement(insert)) {
                    statement.setString(1, id);
                    statement.setString(2, expectedName);
                    statement.setBigDecimal(3, expectedAmount);
                    statement.setNull(4, Types.VARCHAR);
                    statement.setLong(5, 1L);

                    require(
                            statement.executeUpdate() == 1,
                            "INSERT should affect one row");
                }

                String select =
                        "SELECT display_name, amount, note, version " +
                        "FROM jdbc_compat_probe WHERE id = ?";

                try (PreparedStatement statement =
                             connection.prepareStatement(select)) {
                    statement.setString(1, id);

                    try (ResultSet rs = statement.executeQuery()) {
                        require(rs.next(), "Inserted row missing");
                        require(
                                expectedName.equals(
                                        rs.getString("display_name")),
                                "Unicode text changed");

                        BigDecimal actualAmount =
                                rs.getBigDecimal("amount");
                        require(
                                actualAmount != null
                                && actualAmount.compareTo(
                                        expectedAmount) == 0,
                                "Decimal value changed");

                        require(
                                rs.getString("note") == null,
                                "SQL NULL changed");

                        require(
                                rs.getLong("version") == 1L,
                                "Version not preserved");
                        require(!rs.next(), "More than one row found");
                    }
                }

                String update =
                        "UPDATE jdbc_compat_probe " +
                        "SET amount = ?, version = version + 1 " +
                        "WHERE id = ? AND version = ?";

                try (PreparedStatement statement =
                             connection.prepareStatement(update)) {
                    statement.setBigDecimal(
                            1, new BigDecimal("23456.78"));
                    statement.setString(2, id);
                    statement.setLong(3, 1L);

                    require(
                            statement.executeUpdate() == 1,
                            "Versioned UPDATE did not match");

                    // Second update still uses stale version.
                    require(
                            statement.executeUpdate() == 0,
                            "Stale version unexpectedly updated");
                }

                connection.rollback();
                transactionEnded = true;

            } catch (SQLException | RuntimeException | Error failure) {
                primary = failure;
                if (!transactionEnded) {
                    try {
                        connection.rollback();
                        transactionEnded = true;
                    } catch (SQLException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;

            } finally {
                // Do not re-enable autoCommit=true if rollback failed:
                // switching modes mid-transaction can commit.
                if (transactionEnded) {
                    try {
                        connection.setAutoCommit(originalAutoCommit);
                    } catch (SQLException resetFailure) {
                        if (primary != null) {
                            primary.addSuppressed(resetFailure);
                        } else {
                            throw resetFailure;
                        }
                    }
                }
            }
        }

        // Verify rollback via a separate connection.
        try (Connection verifier = dataSource.getConnection();
             PreparedStatement statement = verifier.prepareStatement(
                     "SELECT id FROM jdbc_compat_probe WHERE id = ?")) {
            statement.setString(1, id);
            try (ResultSet rs = statement.executeQuery()) {
                require(!rs.next(),
                        "Rollback left a visible row in the database");
            }
        }
    }

    private static void require(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
```

**Design highlights of this probe:**

- `setString()`, `setBigDecimal()`, `setNull()`, and `getBigDecimal()` catch conversion changes across drivers.
- Comparing `BigDecimal` via `compareTo() == 0` checks **numeric equality**; `equals()` checks `scale` too, which may not fit the contract. When exact scale matters, assert `scale()` separately.
- `executeUpdate() == 1` validates the contract of single-row `INSERT` and conditional primary-key `UPDATE`s across upgrades.
- Re-running the same `PreparedStatement` with `expectedVersion=1` returning `0` proves optimistic locking does not overwrite stale rows.
- `rollback()` must undo changes; querying via **another** connection afterward confirms the test ID is gone.
- Requiring initial `autoCommit=true` lets the probe own its transaction cleanly. Under framework transaction managers, use dedicated fixtures instead of layering manual transactions over framework-owned connections.
- When rollback fails, the probe avoids resetting auto-commit to prevent accidental commits; suspect connections must be evicted by pool-specific rules.
- Assertions throwing `AssertionError` must **FAIL** the test—never catch and ignore them. Preserve full JDBC context for diagnosis.

If a new database changes `VARCHAR`/Unicode handling, adjust the **test schema** per dialect to preserve Vietnamese text requirements; **never alter `expectedName` to match corrupted output**. What you are proving is the end-to-end value contract.

## 7. Data Types Requiring Dedicated Tests Beyond Smoke Checks

Section 6's probe is only a starting point. High-risk compatibility types include:

| Category | Representative Test Data | Potential Shift |
| --- | --- | --- |
| Unicode strings | `"Tiếng Việt: Đà Nẵng, ă â ê ô ơ ư"`, emojis if schema permits | Encoding, collation, normalization, truncation |
| `CHAR` / `VARCHAR` / national types | Empty string, trailing spaces, multi-byte chars, `NULL` | Padding, whitespace trimming, byte vs. char length |
| `DECIMAL` / `NUMERIC` | `0.00`, negatives, values near max precision/scale | Rounding, overflow, `BigDecimal` scale/conversion |
| Integers | `INTEGER`/`BIGINT` extremes, `NULL` | Range, overflow, `getInt()`/`getLong()`, `wasNull()` |
| Pure dates | `LocalDate` via JDBC 4.2 when supported | SQL `DATE` ↔ Java `LocalDate` |
| Instants / timestamps | Dates near DST, non-UTC zones, sub-second precision | Session time zone, precision, `TIMESTAMP` vs. `TIMESTAMP WITH TIME ZONE` |
| Binary / LOB | 0 bytes, large files, payloads with `0x00` bytes | Streaming, memory, `Blob`/`Clob` lifecycles |
| Booleans & enums | `true/false`, new enum values, `NULL` | DB type representation, `getBoolean()`/`getObject()` mapping |
| JSON / UUID / ARRAY / STRUCT | Nested values and `NULL` | Standard JDBC API support vs. vendor classes |
| Column aliases / metadata | `SELECT id AS customer_id ...` | `getColumnLabel()` vs. `getColumnName()` |

**Date/time contracts must be explicit:** SQL `TIMESTAMP WITHOUT TIME ZONE` does not mean an absolute *instant*; never apply an identical `OffsetDateTime` assertion across every type and driver. Decide upfront whether the app stores **local wall-clock time**, **UTC instants**, or **offsets**, and test that exact contract. When using `setObject(..., LocalDate)` / `getObject(..., LocalDate.class)`, test directly on the real driver since support depends on JDBC/driver/column type.

**SQL `NULL` with primitive getters:** `getInt()`/`getLong()` return `0` for SQL `NULL`; call `wasNull()` **immediately after the getter** to distinguish them. Tests should catch mappers that omit this check.

**Row ordering is never implied:** when comparing multi-row results, include `ORDER BY` or compare as sets when business logic is order-independent. Driver/database upgrades often alter query plans and natural scan order, which should not be flagged as a bug unless SQL promises an order.

## 8. `getGeneratedKeys()` Is Mandatory to Test When Using Auto-IDs

Many apps rely on `Statement.RETURN_GENERATED_KEYS`:

```java
String insert = "INSERT INTO customers (name) VALUES (?)";

try (PreparedStatement statement = connection.prepareStatement(
        insert, java.sql.Statement.RETURN_GENERATED_KEYS)) {
    statement.setString(1, "Ngọc");

    int inserted = statement.executeUpdate();
    if (inserted != 1) {
        throw new AssertionError("Expected one inserted customer");
    }

    try (ResultSet keys = statement.getGeneratedKeys()) {
        if (!keys.next()) {
            throw new AssertionError("Generated key is missing");
        }

        Object key = keys.getObject(1);
        if (key == null) {
            throw new AssertionError("Generated key is NULL");
        }

        // For single-row INSERT: validate key type and corresponding row
        // within the test transaction.
    }
}
```

This snippet assumes `customers` has a server-generated key, column `name`, and a driver supporting key retrieval. Run this inside a **test transaction with explicit cleanup**, never writing directly to production business tables.

Checklist after upgrading:

1. What does `DatabaseMetaData.supportsGetGeneratedKeys()` report? It is a capability signal, **not a substitute for SQL execution**.
2. Does the driver return a key of the expected type after a **single-row `INSERT`**?
3. For **multi-row inserts or `executeBatch()`**, are all keys returned and in input order per **driver guarantees**?
4. If `INSERT` succeeded yet `getGeneratedKeys()` failed, does the DAO handle it safely rather than re-running `INSERT` and creating duplicates?
5. With triggers, sequences, identity columns, UUIDs, or vendor `RETURNING` clauses, do tests verify exact generated-key semantics?

**Never assert "batch keys always match input order"** unless your driver documents that guarantee. If your app depends on that assumption, fix the design or verify the exact driver release prior to upgrading.

## 9. Batching: Compatibility Goes Beyond Not Throwing Errors

Drivers frequently optimize or alter how `PreparedStatement.addBatch()` and `executeBatch()` send commands. Suites should cover:

```java
import java.sql.BatchUpdateException;
import java.sql.PreparedStatement;
import java.sql.Statement;

try (PreparedStatement statement = connection.prepareStatement(
        "INSERT INTO jdbc_compat_probe " +
        "(id, display_name, amount, note, version) " +
        "VALUES (?, ?, ?, ?, ?)")) {

    for (String id : twoUniqueIds) {
        statement.setString(1, id);
        statement.setString(2, "Batch row");
        statement.setBigDecimal(
                3, new java.math.BigDecimal("10.00"));
        statement.setNull(4, java.sql.Types.VARCHAR);
        statement.setLong(5, 1L);
        statement.addBatch();
    }

    int[] counts = statement.executeBatch();

    if (counts.length != twoUniqueIds.size()) {
        throw new AssertionError("Unexpected batch count length");
    }
    for (int count : counts) {
        if (count == Statement.EXECUTE_FAILED) {
            throw new AssertionError("Batch command failed");
        }
        if (count != Statement.SUCCESS_NO_INFO && count < 0) {
            throw new AssertionError(
                    "Unknown negative update count: " + count);
        }
    }
} catch (BatchUpdateException failure) {
    // Report getUpdateCounts(), getNextException(), and SQLState.
    // The transaction owner must roll back as needed.
    throw failure;
}
```

This snippet lives inside a test with an active `Connection connection`, `twoUniqueIds`, and an outer transaction; it is not a standalone program. `SUCCESS_NO_INFO` means **execution succeeded with an unknown row count**, not an error. If business logic demands **exactly one row** affected per item, `SUCCESS_NO_INFO` alone is insufficient.

Include these cases in the suite:

- Successful batches of 1, 2, dozens, and hundreds of entries.
- Production-realistic batch sizes mixing Unicode, `NULL`, and type boundaries.
- One entry violating unique/foreign keys to inspect `BatchUpdateException` and `getUpdateCounts()`.
- Driver **stop-on-error** vs. **continue-on-error** behavior without assuming unattempted tail status universally.
- Batches inside `autoCommit=false` verifying rollback erases uncommitted writes.
- `getGeneratedKeys()` post-batch if used by the app.
- Performance under load with and without driver batch-rewrite options if offered.

**Changed update counts can break apps.** If code treats `-2` as an error, a new driver emitting `SUCCESS_NO_INFO` breaks valid batches. Conversely, if code requires exact count `1`, you cannot blindly accept `-2`: adjust either the contract or verification method.

## 10. Testing Transactions, Isolation, and Locking Across Multiple Connections

A single rollback smoke test is necessary yet insufficient. On database upgrades, **invariants under concurrency** matter most, because identical isolation names do not guarantee identical edge behavior across products or versions.

| Topic | Test Case | Expectations to Define |
| --- | --- | --- |
| Auto-commit | `getAutoCommit()`, `setAutoCommit(false)`, `commit()`, `rollback()` | Shared transaction scope and proper state restoration |
| Read-only | `Connection.setReadOnly(true)`, DB roles/grants | Separate JDBC hint from enforced DB permissions |
| Isolation | `READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE` where supported | Non-repeatable reads, phantoms, blocking, serialization failures per contract |
| Optimistic locking | `UPDATE ... WHERE id=? AND version=?` | Stale version write rejected (`0` rows or conflict error) |
| Pessimistic locking | `SELECT ... FOR UPDATE` where dialect permits | Row locks and wait durations per engine/driver |
| Deadlock / serialization | Two transactions locking in opposite order | Errors classified cleanly; retry **entire transaction** |
| Pool cleanup | Returning connection post-transaction | No leaked auto-commit, isolation, schema, or role into next borrow |

### Two-Connection Optimistic-Locking Scenario

Use **two independent `Connection`s** A and B, each owning its transaction:

```text
Initial: id=101, version=1

A: SELECT id, version FROM products WHERE id=101
B: SELECT id, version FROM products WHERE id=101
   → both read version=1

A: UPDATE products
   SET price=?, version=version+1
   WHERE id=101 AND version=1
   → succeeds, COMMIT (version=2)

B: UPDATE products
   SET price=?, version=version+1
   WHERE id=101 AND version=1
   → matches 0 rows or raises conflict error
     depending on isolation/engine; MUST NOT silently overwrite A
```

Assert the **no-lost-update invariant** rather than forcing every driver to return `0`. Under stricter isolation, B might receive a serialization failure rather than update count `0`; applications must handle both `executeUpdate()` counts and `SQLException`.

Also check intra-transaction re-reads after B commits, phantoms on inserts, write skew across two related rows, lock waits, timeouts, and retry loops. Never treat `supportsTransactionIsolationLevel(...) == true` as certifying all those invariants.

**Avoid non-deterministic concurrency tests:** use `CountDownLatch`/`CyclicBarrier` or a timed coordinator to control read/write checkpoints. Each thread must own and clean up its own connection; never share one `Connection` across threads assuming thread safety. Deadlock tests must never hang CI forever: set deadlines, catch errors, and clean up.

## 11. Testing `ResultSet`, Metadata, and Advanced APIs

A new driver can pass simple `SELECT`s while shifting result-interface details. Prioritize features your app **actually uses**:

| Feature | JDBC API | What to Verify |
| --- | --- | --- |
| Column labels & types | `ResultSetMetaData.getColumnLabel()`, `getColumnType()` | Aliases, types, and Java classes match mapper expectations |
| Cursors | `ResultSet.getType()`, `getConcurrency()` | Driver actually grants requested scrollable/updatable result sets |
| Fetch size | `Statement.setFetchSize()` | Streams/chunks as documented; no memory spikes on upgrade |
| Cursor updates | `ResultSet.updateRow()`, `insertRow()` | Test only if used; conflict conditions and triggers |
| Schema metadata | `DatabaseMetaData.getTables()`, `getColumns()` | Schema/catalog/casing/patterns/privileges interpreted accurately |
| Batch / keys | `supportsBatchUpdates()`, `supportsGetGeneratedKeys()` | Actual runtime behavior beyond capability flags |
| Stored procedures | `CallableStatement`, `registerOutParameter()` | `IN`/`OUT` params, functions vs. procedures, result sets, cursors |
| Advanced SQL types | `SQLXML`, `Array`, `Struct`, `Blob`/`Clob` | Mapping, SQL `NULL`, lifetimes, `free()`, driver-specific classes |

Example checking actual type/concurrency after requesting a scrollable cursor:

```java
try (PreparedStatement statement = connection.prepareStatement(
        "SELECT id, name FROM customers",
        ResultSet.TYPE_SCROLL_INSENSITIVE,
        ResultSet.CONCUR_READ_ONLY);
     ResultSet rs = statement.executeQuery()) {

    int actualType = rs.getType();
    int actualConcurrency = rs.getConcurrency();

    if (actualType != ResultSet.TYPE_SCROLL_INSENSITIVE) {
        throw new AssertionError(
                "Scrollable ResultSet was not provided");
    }
    if (actualConcurrency != ResultSet.CONCUR_READ_ONLY) {
        throw new AssertionError(
                "Unexpected ResultSet concurrency");
    }
}
```

Make this a **blocking gate** only if the product truly requires scrollable cursors. A driver may downgrade the request or throw; the test surfaces that change, yet applications strictly using `TYPE_FORWARD_ONLY` need not fail releases over unused scrollability.

Similarly, `ParameterMetaData` may be incomplete or inaccurate on complex queries; if unused by the app, do not block releases because an unused metadata hint changed. If your mappers or validators rely on it, add dedicated tests on real SQL.

## 12. Errors and Warnings: Test by Classification, Not Exact Messages

When databases change, **SQLStates**, vendor error codes, and `SQLException` subclasses can shift. Test the application layers translating `SQLException` into domain data-access errors.

Checklist of error cases:

| Error Trigger | Application Contract to Preserve |
| --- | --- |
| Unique key violation | Classified as constraint violation; do not assume duplicate email without knowing which constraint |
| Foreign key / check constraint | Not misclassified as timeout or disconnect |
| Bad SQL or missing permission | Reported as query/permission failure; never retried endlessly |
| Deadlock / serialization | Eligible for **whole-transaction** retry when safe |
| Execution timeout | Never reports false success; handles uncertain server state |
| Disconnect at commit | Never assumes uncommitted; reconciles / enforces idempotency |
| `BatchUpdateException` | Preserves `getUpdateCounts()` and `getNextException()` |
| `SQLWarning` | Handled per contract rather than blindly turning every warning into an error |

Safe diagnostic collector without leaking payloads:

```java
import java.sql.SQLException;

public static void logSqlCategories(SQLException root) {
    int index = 0;
    for (SQLException current = root;
         current != null && index < 20;
         current = current.getNextException(), index++) {

        System.out.println(
                "errorIndex=" + index
                + " class=" + current.getClass().getSimpleName()
                + " state=" + current.getSQLState()
                + " vendorCode=" + current.getErrorCode());
    }
}
```

In production, use structured internal logging. Never log passwords, secret-bearing URLs, sensitive bind parameters, or raw server messages in public responses.

**Strong assertion:** unique violations translate via your mapper into `CONSTRAINT_VIOLATION` with no invalid rows saved.

**Brittle assertion:** `SQLException.getMessage()` equals an exact English string, or vendor error codes match across two DBMSs. Check vendor codes only where code **genuinely depends on them** and scoped to that exact driver/database.

## 13. Timeouts, Cancellation, and Network Faults Need Controlled Tests

Driver upgrades can change `Statement.setQueryTimeout()`, `Statement.cancel()`, and `Connection.setNetworkTimeout()` even when every SQL query still parses cleanly.

| Case | What to Confirm |
| --- | --- |
| `DataSource.getConnection()` waiting on pool | Pool borrow timeout stays distinct from SQL query timeout |
| Connect / login / TLS timeout | Driver fails cleanly without leaking threads or sockets |
| `Statement.setQueryTimeout(seconds)` | Slow SQL is bounded within expected driver-supported range |
| `Statement.cancel()` | Cancel request is not ignored; never assume cancel implies rollback |
| `Connection.setNetworkTimeout(...)` | Connection handled/evicted properly when network stops responding |
| Slow `ResultSet` fetches | Measure the entire `rs.next()` loop, not just `executeQuery()` |
| Failures after `executeUpdate()` / `commit()` | Never retry writes when outcome is uncertain |
| Failover / connection reset | Pool evicts broken connections, creates healthy ones, and resets session state |

**Important limit:** JDBC timeouts and cancellation are **best effort** per driver/DB capability. `setQueryTimeout(1)` does not guarantee every call finishes at exactly 1,000 ms, and `cancel()` returning does not prove rollback occurred. Use generous tolerances and assert data postconditions so timing jitter never flakes tests.

Never drop networks or force deadlocks on shared databases. Use isolated environments, test deadlines, and reliable cleanup even on fault paths.

## 14. CI: Running the Same Contract Suite Across Baseline and Candidate

A pipeline can be structured as:

```text
Build application / verify bytecode with target JDK
                    │
                    ▼
       Provision test databases per version
         ├─ baseline DB / driver
         └─ candidate DB / driver
                    │
                    ▼
        Apply corresponding schema migrations
                    │
                    ▼
       Run contract tests with shared fixtures
         ├─ CRUD / Unicode / decimal / NULL
         ├─ generated keys / batching
         ├─ transactions / isolation / concurrency
         ├─ metadata / advanced APIs in use
         └─ errors / TLS / timeouts / cleanup
                    │
                    ▼
         Compare + classify discrepancies
         ├─ Must match: values, invariants
         ├─ Allowed to differ: message text, plans, timing
         └─ Conditionally accepted: reviewed shifts
                    │
                    ▼
          Release gate + compatibility report
```

To run multiple profiles, configure dedicated CI jobs per combination. Illustrative *pseudo-configuration* showing intent rather than syntax for any specific CI provider:

```yaml
matrix:
  - id: baseline
    jdk: "<supported-jdk>"
    driver: "<baseline-driver>"
    database: "<baseline-db-version>"
  - id: candidate
    jdk: "<target-jdk>"
    driver: "<candidate-driver>"
    database: "<candidate-db-version>"

steps:
  - provision_database
  - apply_migrations
  - run_jdbc_contract_tests
  - collect_results_and_metrics
  - compare_with_baseline
  - enforce_release_gate
```

**Never place secrets inside matrix files.** Fetch credentials from CI secret stores with least privilege and keep them out of build logs. Reports must print actual runtime driver/server versions, not merely the job label "candidate."

### Two Distinct Testing Paths Required Together

**Fresh install:** build a brand-new schema on the target DB version and run the suite. Catches DDL failures or code breaking on clean schemas.

**Upgrade path:** start from **the current schema and data**, apply migrations in sequence, then run the suite and inspect historical rows. This catches failures invisible on fresh installs: altered columns, encoding conversions, index rebuilds, new constraints, default backfills, and dirty legacy rows.

Also test compatibility while **old and new app versions coexist** if you use rolling deployments. Never test only the new Java release with the new schema.

## 15. Reporting Differences by Risk, Not Just PASS/FAIL

Good reports tell release decision-makers **what changed and its impact**:

| Field | Example Entry |
| --- | --- |
| Contract ID | `JDBC-COMPAT-BATCH-004` |
| Change Kind | Driver D1 → D2, DB S1 unchanged |
| Context | JDK, driver, DB, schema version, pool, time zone |
| Inputs | Fixture set and row counts, zero real PII |
| Baseline | `executeBatch()` returns exact row counts |
| Candidate | Returns `SUCCESS_NO_INFO` for several entries |
| Impact | DAO requires row count = 1 → cannot confirm single-row updates |
| Severity | Blocking where per-row counts are mandatory |
| Mitigation | Change update/verification strategy or pin tested driver config |
| Decision | Block release / accept conditionally / no impact |

Examples of acceptable shifts:

- `SQLException.getMessage()` phrasing changed, yet the app's error mapper still classifies accurately.
- Result order changed on queries lacking `ORDER BY` where business rules do not require ordering.
- `BigDecimal.scale()` shifted while numeric values match and scale is not part of the contract.

Examples requiring investigation before release:

- Corrupted Unicode characters or altered monetary rounding.
- Incomplete transaction rollbacks.
- Conditional updates overwriting stale rows.
- Missing generated keys or keys misaligned with objects.
- Weakened TLS/hostname verification or broken DB permissions.
- Significant p99 regression violating SLOs, or unhandled lock waits/deadlocks.

**Root-cause isolation:** when both driver and DB changed, revisit Section 2's matrix or run extra supported pairings to pinpoint which component shifted. Never assume "it's the new driver" simply because a bug surfaced after upgrading.

## 16. Treating Performance as an Operational Contract

Upgrades frequently alter SQL execution plans. The exact same query:

```sql
SELECT id, total
FROM orders
WHERE customer_id = ?
ORDER BY id;
```

can pick a different plan and latency profile after a DB upgrade, refreshed index statistics, or driver fetch-size changes. Maintain a representative **performance regression suite**:

- Critical reads and writes, especially high-volume N+1/bulk/batch paths.
- `executeBatch()` at small, medium, and large production batch sizes.
- Multi-row ResultSets and large payloads: track iteration time, memory, GC, and connection hold time.
- Connection creation, pool acquisition p50/p95/p99, active/idle/pending counts.
- Long transactions, lock waits, and deadlock/serialization error rates.
- Throughput and p95/p99 latency at **realistic concurrency**.

Measurement principles:

1. Use **identical data, indexes, and statistics** across baseline and candidate.
2. Record driver properties (batch rewrite, statement caching, fetch size, SSL), pool settings, and server config.
3. Warm up, run multiple iterations, and report variance and percentiles rather than one benchmark pass.
4. Never equate `executeBatch()` call count with network round trips.
5. Base regression gates on SLOs and measurement noise rather than blocking releases over a random 1 ms fluctuation.
6. Separate *functionally compatible* from *operationally acceptable*: **both** must pass for a safe release.

When performance degrades, inspect execution plans, stats, indexes, protocol/driver settings, and fetch/pool behavior before raising `maximumPoolSize`. Oversizing pools can saturate the DB even faster.

## 17. Rollout and Upgrade Testing: Never Skip Rollback Plans

Reverting a Java driver artifact is usually much easier than reverting a database migration that transformed live data. Plan separately for both upgrade types.

### Driver Upgrades

1. Pin the current driver version and verify JDK/DB compatibility of the new version.
2. Run the contract suite on baseline and candidate, noting new properties and changed defaults.
3. Roll out via canary to a small traffic slice when infrastructure allows.
4. Monitor connection errors, TLS/auth failures, unusual SQLStates, batches, generated keys, timeouts, p95/p99, and memory.
5. On regressions, roll back the artifact or driver config following a rehearsed plan.

**Note:** rolling back a driver JAR does not automatically fix corrupted rows written while the canary ran. Test invariants and data reconciliation rather than relying solely on swapping the JAR back.

### Database Version Upgrades

1. Review supported upgrade paths, backup/snapshot procedures, restore mechanisms, and downtime rules.
2. Rehearse migrations on a representative test copy of data; check encodings, types, keys, triggers, stored procedures, and privileges.
3. Run the contract suite with the current driver (if still supported) and the target driver.
4. Test **old app + new schema** and **new app + new schema** for rolling deployments. When backward compatibility is needed, consider **expand → migrate → contract**.
5. Establish canary monitoring, failover procedures, and supported recovery plans.
6. Define the **point of no return** once schemas or data convert to new formats; never assume DDL rollback is always safe.

### Compatibility While Two App Versions Coexist

Suppose the new app writes a new enum value or JSON shape the old app cannot parse. Both database and driver can behave flawlessly while the rolling deployment still breaks. Test **shared data stores across old and new app versions**, including cross-version reads, permissions, schemas, and invariants.

**Never claim "rollback succeeded" solely because the old app restarted cleanly.** Verify persisted data and transactions after reverting.

## 18. Common Mistakes in Compatibility Test Design

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only `SELECT 1` | Misses conversions, transactions, batching, errors, TLS | Run a contract suite with representative data and errors |
| Testing on a fake DB instead of target DB | Misses driver, dialect, and locking differences | Use real DBs and drivers for integration |
| Checking return types without checking values | Unicode/scale/NULL corruption slips through | Round-trip boundary values |
| Asserting exact exception messages | Tests break on wording shifts unrelated to logic | Check error category / SQLState / mapper output appropriately |
| Skipping rollbacks and cleanup | Leaked fixtures, flakiness, dangling locks | Use rollback transactions and postcondition checks |
| Trusting `supports...()` metadata flags | Advertised feature still fails on specific SQL | Test the exact JDBC calls the app executes |
| Running uncoordinated concurrent tests | Flaky race outcomes, hard to reproduce | Latches/barriers, timeouts, unique fixture IDs |
| Testing fresh installs only | Misses migrations corrupting legacy rows | Include upgrade-path tests |
| Testing only one candidate combination | Cannot tell whether driver, DB, or JDK broke | Build a supported version matrix |
| Relying on single-threaded benchmarks | Misses pool contention, locking, and p99 | Measure under concurrent load against SLOs |
| Shipping to 100% immediately on test PASS | Misses real-traffic edge cases | Canary, monitoring, and rollback plan |
| Treating legacy bugs as "absolute truth" | Preserves undocumented or broken behavior | Validate against business contracts and driver docs |

A strong test suite does not try to cover **every** JDBC API your application never uses. Start from **high-impact** data paths and failure modes, then expand coverage as features or regressions emerge.

## 19. Practical Test Plan

### Exercise 1 — Build a Compatibility Matrix

Pick a small JDBC app with one baseline and one candidate driver. Document JDK, driver, DB server, schema version, pool, time zone, TLS, and permissions. If upgrading the DB too, add the release candidate matching the official support matrix.

### Exercise 2 — Build the Contract Dataset

Create `jdbc_compat_probe` from Section 4. Write tests for:

1. `INSERT` Unicode strings and `BigDecimal`.
2. `SELECT` reading all columns properly, including SQL `NULL`.
3. `UPDATE WHERE version=?` incrementing version and rejecting stale versions.
4. `rollback()` followed by a fresh connection verifying the row was undone.

Run **the exact same test code** on baseline and candidate.

### Exercise 3 — Add Batching and Generated Keys

Create a dialect-appropriate identity table, use `RETURN_GENERATED_KEYS`, insert a row, and read the generated key. Next run a batch containing a unique violation on the test DB, logging `getUpdateCounts()` and `getNextException()`. Never assert batch key ordering unless documented by the driver.

### Exercise 4 — Test Concurrent Transactions

Use two independent connections to provoke stale versions, lock waits, or serialization conflicts in an isolated environment. Define **business invariants**, acceptable `SQLException` categories, and rollback/retry policies. Never share one connection across threads assuming JDBC guarantees thread safety.

### Exercise 5 — Test Migrating Historical Data

Provision a baseline-version database and populate Unicode, decimals, `NULL`, long strings, and boundary dates/times. Run the exact migrations to the target schema, then run the suite against both legacy and new records. Check conversion errors and post-migration integrity.

### Exercise 6 — Evaluate Performance and Rollout

Pick two critical queries and one batch writer. Measure end-to-end latency, p95/p99, throughput, round trips if instrumented, lock waits, and pool active/idle/pending counts across both pairings. Draft a canary plan, rollback triggers, and post-release data reconciliation steps.

### Self-Evaluation Questions

- Why doesn't a passing `getConnection()` and `SELECT 1` prove a new driver is compatible with your application?
- When `BigDecimal.compareTo() == 0` yet `scale()` differs, is that a bug? Who decides?
- If a new driver returns `SUCCESS_NO_INFO` for batches instead of `1`, can a DAO still assert one row updated per item?
- With two transactions both reading `version=1`, should tests hardcode `executeUpdate() == 0` or verify the no-overwrite invariant?
- Why are both fresh-install tests and upgrade-path tests from the current schema necessary?
- Does `DatabaseMetaData.supportsGetGeneratedKeys()` replace testing `getGeneratedKeys()` after batches?
- Why shouldn't you compare raw `SQLException.getMessage()` across two databases?
- If a new-driver canary is rolled back, do rows written during the canary vanish automatically?
- How do you separate a driver regression from a server regression when both upgraded together?

## 20. Checklist Before Accepting a New Version

- [ ] Target driver and DB lie inside the **official support matrix**; JDK is compatible.
- [ ] Actual runtime names/versions captured from `DatabaseMetaData`, not just CI artifact names.
- [ ] JDBC URLs, TLS, authentication, secrets, and DB roles verified in the target environment.
- [ ] CRUD with `PreparedStatement` and `ResultSet` preserves row counts, Unicode, `BigDecimal`, and SQL `NULL`.
- [ ] Temporal types and advanced SQL types **used by the app** pass round-trip tests.
- [ ] Generated keys, batch update counts, `BatchUpdateException`, and constraint failures are handled properly.
- [ ] Commit/rollback, isolation, optimistic locking, and at least one concurrency scenario tested on a real DB.
- [ ] Pools, fetch size, cursors, timeouts, and cancellation cause zero leaks or undetected data loss.
- [ ] Error translators work with the new SQLStates/vendor codes/classes without matching raw messages.
- [ ] **Current schema → migration → new schema** upgrade tests pass alongside clean installs.
- [ ] Compatibility report classifies every discrepancy as PASS/FAIL/UNSUPPORTED with impact analysis.
- [ ] Performance regression benchmarks under realistic load keep p95/p99 within acceptable thresholds.
- [ ] Canary/monitoring, rollback/failover, and post-deploy data reconciliation plans are ready.
- [ ] CI secrets, logs, and result artifacts contain no credentials or real customer data.

## 21. Summary

1. **JDBC compatibility testing tests behavior, not just APIs.** Driver or database changes can shift data types, SQL, transactions, timeouts, security, and performance.
2. **Run identical contract suites on baseline and candidate.** Lock down meaningful business invariants without hardcoding behaviors unpromised by JDBC or your driver.
3. **Test failure paths and concurrency, not only happy paths.** Failed batches, lost updates, rollbacks, deadlocks, timeouts, and uncertain commit outcomes are critical cases.
4. **Use real databases and representative data.** Drivers, SQL dialects, locking, and migrations cannot be fully proved by mocks or emulated DBs.
5. **Protect both correctness and performance.** Check p95/p99, pool resources, lock waits, timeouts, and TLS/roles; functional PASS alone is insufficient.
6. **Test upgrade paths and reversibility.** Fresh installs, upgrade migrations, rolling deployments, canaries, monitoring, and data reconciliation all inform release decisions.
7. **Let results drive release gates.** Every difference needs evidence, impact assessment, an owner, and an action—never waive risks just for attractive new version features.

**Conclusion:** When upgrading a driver or database version in a Java JDBC application, define **the data and transaction contracts that must hold**, execute that test suite across **the exact supported version matrix**, and pair integration tests with benchmarks and reversible canary rollouts. Connecting successfully is only step one; **preserving business correctness and operational stability after the upgrade** is the true measure of compatibility.
