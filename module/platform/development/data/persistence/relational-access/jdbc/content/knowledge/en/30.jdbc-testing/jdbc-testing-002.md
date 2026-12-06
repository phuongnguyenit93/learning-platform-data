# Setting Up a Test Database with a Deterministic Schema

When testing **JDBC** code, results depend on more than just a `SELECT` or `UPDATE` statement. The same DAO might pass on a developer's machine and fail in CI because a table was not created, a column has a different type, a `UNIQUE` constraint is missing, leftover data remains from a prior run, or tables were created in the wrong order. Therefore, before testing `DataSource`, `Connection`, `PreparedStatement`, `ResultSet`, and transactions, you need **a test database with a deterministic, reproducible schema**.

This lesson belongs to the **JDBC Testing** chapter of the **JDBC** module. Its goal is to design a repeatable test environment: every run starts from a known schema, test-controlled seed data, active relational constraints, and clean resource teardown. We will use Java examples with **JUnit 5**, an **H2 in-memory database**, `DataSource`, and parameterized SQL, and then distinguish this simple setup from integration testing against the **actual deployment DBMS**.

> **Principle:** A reliable JDBC test must know **which schema is running, where the schema version comes from, what the initial data is, and how state is restored after each test**. Do not point randomly at an existing database and hope its data and structure match expectations.

## 1. What Does "Deterministic Schema" Mean?

A **deterministic schema** is a set of database structures described and initialized via an explicit process so that runs with the same initial conditions produce the exact same expected structure. It covers far more than table names.

| Component to Specify | Example | Why Does It Affect Tests? |
|---|---|---|
| Table and column names | `catalog_item.item_id`, `stock_reservation.quantity` | DAO SQL statements must reference the right objects. |
| Data types | `BIGINT`, `VARCHAR(40)`, `INTEGER`, `DECIMAL(12,2)` | Affects `setXxx/getXxx`, precision, and type conversions. |
| Primary keys | `PRIMARY KEY(item_id)` | Guarantees record identity and duplicate-key behavior. |
| Unique constraints | `UNIQUE(sku)` | Ensures two products cannot share the same SKU. |
| Foreign keys | `FOREIGN KEY(item_id) REFERENCES catalog_item(item_id)` | Enforces relationships and insert/delete ordering. |
| Check constraints | `CHECK (quantity > 0)` | Ensures the DB enforces a data rule. |
| Defaults, nullability | `NOT NULL`, `DEFAULT 0` | Determines whether an `INSERT` omitting a value is valid. |
| Required indexes and views | Indexes for lookup predicates, views with clear contracts | Affects query plans and certain performance tests. |
| Schema/catalog, collation, time zone | DBMS and session settings | Can alter string comparisons, dates/times, and identifier casing. |
| Migration version | `V1`, `V2` per the project's migration tool | Ensures tests run against the exact released structure. |

Distinguish three layers of stability:

1. **Deterministic schema:** identical table/column/constraint/migration definitions.
2. **Deterministic fixture:** identical test data prepared by the test, independent of leftover rows.
3. **Deterministic environment:** controlled DBMS/driver versions and critical configuration settings.

**Having the same schema is not enough for identical test results** if data, transaction isolation, locale, or JDBC driver versions differ.

## 2. Database-Related Testing Levels

Not every test needs to start a full DBMS. However, when the goal is to verify **JDBC SQL, mapping, and transactions**, mocking `Connection` or `ResultSet` alone cannot catch SQL execution failures or server-side constraint errors.

| Test Level | Environment | What Is Verified | What Cannot Be Proven |
|---|---|---|---|
| Unit test with mocks/fakes | No real DBMS | Java branches, API calls given simulated outputs | SQL syntax, foreign keys, isolation, driver behavior. |
| JDBC test with in-memory DB | H2 or another configured embedded DB | DML, mapping, transactions, constraints per the **test engine** | Full compatibility with real PostgreSQL/MySQL/Oracle/SQL Server. |
| Integration test with target DBMS | Production-like DB instance/container | SQL dialect, driver, migrations, constraints, many concurrency cases | All production performance limits or random network faults. |
| End-to-end test | Application and multiple real components | Business flows passing through the JDBC layer | Exact schema error diagnostics if data is hard to control. |

In this lesson, **H2** illustrates how to spin up a fast, isolated temporary DB. When an application deploys to a specific DBMS, add integration tests running against **that exact database product and version** for dialect-dependent features, locks, migrations, and advanced SQL types.

## 3. Designing a Small Schema with Clear Constraints

Suppose an application supports **inventory reservation**. A test schema small enough to understand yet rich enough to test multi-table operations:

```sql
CREATE TABLE catalog_item (
    item_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    available INTEGER NOT NULL,
    CONSTRAINT ck_catalog_available CHECK (available >= 0)
);

CREATE TABLE stock_reservation (
    reservation_id BIGINT PRIMARY KEY,
    item_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    CONSTRAINT ck_reservation_quantity CHECK (quantity > 0),
    CONSTRAINT fk_reservation_item
        FOREIGN KEY (item_id) REFERENCES catalog_item (item_id)
);
```

These names are chosen for easy JDBC testing and avoid overly generic names like `user` or `order` that may be reserved keywords in a DBMS. The lesson uses `BIGINT`/`INTEGER`/`VARCHAR` and common constraint syntax. **There is no guarantee that the DDL above runs verbatim on every DBMS**; verify syntax, `CHECK` enforcement, foreign-key ordering, and data-type semantics on your deployment driver and engine.

### Schema Invariants

| Invariant | Where Enforced | What Tests Must Verify |
|---|---|---|
| Each `item_id` identifies one product | `PRIMARY KEY` | Inserting a duplicate ID must fail. |
| No two products share the same `sku` | `UNIQUE(sku)` | Inserting a duplicate SKU must fail. |
| Stock cannot go negative | `CHECK (available >= 0)` | Updating to `-1` must fail on supporting DBMSs. |
| Each reservation has a unique ID | `PRIMARY KEY(reservation_id)` | Duplicate reservation ID must fail. |
| A reservation must reference a real product | `FOREIGN KEY` | Inserting a reservation with a nonexistent `item_id` must fail. |
| Reserved quantity must be positive | `CHECK (quantity > 0)` | Inserting 0 or negative quantity must fail. |

Do not test only successful SQL queries. **Negative tests** for constraints are key evidence that the schema was truly built properly.

### Why Not Drop All Constraints to Make Tests Run Faster?

Skipping constraints may let simple tests pass, yet allow the application to produce data that the production DB rejects. If business correctness depends on `FOREIGN KEY`, `NOT NULL`, or `UNIQUE`, the test environment needs those constraints. You may use a minimal schema for **unit-like integration tests**, provided you know the differences and keep a suite running on the real production schema.

## 4. Repeatable Test Database Setup Workflow

Standard workflow:

```mermaid
flowchart TD
    A["Initialize isolated database/schema"] --> B["Apply DDL or migrations in order"]
    B --> C["Verify tables, columns, constraints/version"]
    C --> D["Seed deterministic fixture data"]
    D --> E["Run tests with DataSource / JDBC"]
    E --> F["Assert results and DB state"]
    F --> G["Clean data / rollback / destroy test DB"]
    G --> H["Next test starts from fresh baseline"]
```

**Execution order matters:**

1. Create a database or schema **dedicated to testing**.
2. Apply **one controlled source of schema definitions**: versioned DDL or the application's real migrations.
3. Wait until the schema is ready and **fail immediately** if DDL/migrations fail.
4. Seed only the records the test needs using `PreparedStatement`.
5. Run the operation under test and verify via a fresh query or appropriate transaction depending on the goal.
6. Clean up resources and **never let the next test inherit indeterminate state**.

A test whose table creation failed yet keeps executing remaining steps produces confusing errors like "table not found" or "column not found." Setup failures must surface right where they occur; do not catch and ignore `SQLException`.

## 5. Choosing an Appropriate Isolation Strategy

There are three common ways to ensure every test starts from a known state:

| Strategy | Advantages | Risks / Things to Watch |
|---|---|---|
| **New database/schema per test** | Strong isolation; supports parallel runs; no guessing about leftover rows | Recreating schema takes time; requires lifecycle resource management |
| **Shared test DB, reset fixtures before each test** | Lower initialization cost; convenient for large suites | Easy to get `DELETE` order, sequences, and baseline rows wrong; hard to parallelize |
| **Transaction per test with rollback** | Fast for tests using a single connection/transaction | Cannot roll back implicitly committed DDL; code opening another connection may bypass the test transaction; some DBMSs do not roll back every operation |

For the simple example in this lesson, we use a **randomly named H2 in-memory database per test**. This keeps tests from depending on execution order or another test's data.

For large production schemas, you can create **one DB per test class** and reset data between tests, or use carefully managed template/snapshot databases. The isolation level should reflect test speed, parallelism risks, and transaction testing requirements.

### Do Not Confuse Random Database Names with Random Data

Temporary database names can carry a `UUID` to **prevent resource collisions**. The fixture data inside should still use fixed, easy-to-verify values such as `item_id = 101` and `available = 3`. A deterministic schema does not require the **database name** to be identical across runs; what matters is deterministic structure and initial state.

## 6. Setting Up H2 In-Memory for JDBC Tests

To build an example that runs on a single Java machine, we use:

- **JUnit Jupiter (JUnit 5)** to manage `@BeforeEach`, `@AfterEach`, and `@Test` lifecycles.
- **H2 JDBC driver** in test dependency scope, providing `org.h2.jdbcx.JdbcDataSource`.
- **Standard JDBC APIs:** `DataSource`, `Connection`, `Statement`, `PreparedStatement`, and `ResultSet`.

The project must declare JUnit Jupiter and H2 in **test scope / testImplementation** and use the JUnit Jupiter test runner. Dependency versions are managed by the project's build; the example does not prescribe library versions or build files outside this lesson's scope.

### How H2 In-Memory Persistence Works

H2 supports URLs of the form:

```text
jdbc:h2:mem:jdbc_test_abc123
```

With H2, a **named in-memory database** normally stays alive as long as at least one connection remains open. Closing the last connection without an explicit keep-alive setting allows H2 to release the DB. That is why the example opens an **anchor connection** in `@BeforeEach` and closes it in `@AfterEach`:

```mermaid
sequenceDiagram
    participant J as JUnit Test
    participant H as H2 in-memory
    participant D as JDBC DAO
    J->>H: Open anchor Connection
    J->>H: CREATE TABLE (DDL)
    J->>H: INSERT deterministic fixture
    J->>D: Invoke business method under test
    D->>H: Borrow another Connection, SELECT/UPDATE/INSERT
    D-->>J: Result or SQLException
    J->>H: SELECT to verify postconditions
    J->>H: Close final anchor Connection
    Note over H: Temporary DB can be released
```

**An anchor connection is strictly a test-lifecycle technique for H2**, not guidance to hold an open connection in production. The DAO must still **borrow and close connections per operation**. The example avoids `DB_CLOSE_DELAY=-1` so uniquely named in-memory databases are not retained indefinitely until JVM shutdown.

## 7. Complete JUnit 5 Example: Dedicated Schema and Fixture per Test

The class below sets up its own database, seeds data, runs business logic, and asserts state. For simplicity, `reserve(...)` stands in as the JDBC code under test; a real project should place it in a separate DAO/service and inject `DataSource`.

```java
import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ReservationJdbcTest {

    private JdbcDataSource dataSource;
    private Connection anchorConnection;

    @BeforeEach
    void setUp() throws SQLException {
        // Dedicated database name per test, no shared data.
        String dbName = "jdbc_test_"
                + UUID.randomUUID().toString().replace("-", "");

        dataSource = new JdbcDataSource();
        dataSource.setURL("jdbc:h2:mem:" + dbName);
        dataSource.setUser("sa");
        dataSource.setPassword("");

        // Keep the H2 in-memory DB alive for the duration of one test.
        anchorConnection = dataSource.getConnection();

        try (Statement statement = anchorConnection.createStatement()) {
            statement.executeUpdate(
                    "CREATE TABLE catalog_item ("
                    + "item_id BIGINT PRIMARY KEY, "
                    + "sku VARCHAR(40) NOT NULL UNIQUE, "
                    + "available INTEGER NOT NULL, "
                    + "CONSTRAINT ck_catalog_available "
                    + "CHECK (available >= 0))");

            statement.executeUpdate(
                    "CREATE TABLE stock_reservation ("
                    + "reservation_id BIGINT PRIMARY KEY, "
                    + "item_id BIGINT NOT NULL, "
                    + "quantity INTEGER NOT NULL, "
                    + "CONSTRAINT ck_reservation_quantity "
                    + "CHECK (quantity > 0), "
                    + "CONSTRAINT fk_reservation_item "
                    + "FOREIGN KEY (item_id) REFERENCES catalog_item(item_id))");
        }

        // Fixed fixture values, independent of other tests.
        try (PreparedStatement insert = anchorConnection.prepareStatement(
                "INSERT INTO catalog_item (item_id, sku, available) "
                + "VALUES (?, ?, ?)")) {
            insert.setLong(1, 101L);
            insert.setString(2, "BOOK-A");
            insert.setInt(3, 3);
            assertEquals(1, insert.executeUpdate());
        }
    }

    @AfterEach
    void tearDown() throws SQLException {
        if (anchorConnection != null) {
            anchorConnection.close();
            anchorConnection = null;
        }
    }

    @Test
    void reserveSuccessUpdatesStockAndAddsReservation()
            throws SQLException {
        assertTrue(reserve(9001L, 101L, 2));

        assertEquals(1, available(101L));
        assertEquals(1, countReservations());
    }

    @Test
    void insufficientStockLeavesDatabaseUnchanged()
            throws SQLException {
        assertFalse(reserve(9002L, 101L, 4));

        assertEquals(3, available(101L));
        assertEquals(0, countReservations());
    }

    @Test
    void uniqueSkuConstraintIsReallyEnabled() {
        assertThrows(SQLException.class, () -> {
            try (Connection connection = dataSource.getConnection();
                 PreparedStatement ps = connection.prepareStatement(
                         "INSERT INTO catalog_item "
                         + "(item_id, sku, available) VALUES (?, ?, ?)")) {

                ps.setLong(1, 102L);
                ps.setString(2, "BOOK-A"); // Duplicate SKU from fixture.
                ps.setInt(3, 10);
                ps.executeUpdate();
            }
        });
    }

    @Test
    void foreignKeyRejectsUnknownItem() {
        assertThrows(SQLException.class, () -> {
            try (Connection connection = dataSource.getConnection();
                 PreparedStatement ps = connection.prepareStatement(
                         "INSERT INTO stock_reservation "
                         + "(reservation_id, item_id, quantity) "
                         + "VALUES (?, ?, ?)")) {

                ps.setLong(1, 9003L);
                ps.setLong(2, 999L); // Nonexistent item_id.
                ps.setInt(3, 1);
                ps.executeUpdate();
            }
        });
    }

    private boolean reserve(long reservationId, long itemId, int quantity)
            throws SQLException {
        String updateStock = "UPDATE catalog_item "
                + "SET available = available - ? "
                + "WHERE item_id = ? AND available >= ?";
        String insertReservation = "INSERT INTO stock_reservation "
                + "(reservation_id, item_id, quantity) VALUES (?, ?, ?)";

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement update =
                             connection.prepareStatement(updateStock)) {
                    update.setInt(1, quantity);
                    update.setLong(2, itemId);
                    update.setInt(3, quantity);

                    if (update.executeUpdate() != 1) {
                        connection.rollback();
                        return false;
                    }
                }

                try (PreparedStatement insert =
                             connection.prepareStatement(insertReservation)) {
                    insert.setLong(1, reservationId);
                    insert.setLong(2, itemId);
                    insert.setInt(3, quantity);

                    if (insert.executeUpdate() != 1) {
                        throw new SQLException("Unable to create reservation");
                    }
                }

                connection.commit();
                return true;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    private int available(long itemId) throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(
                     "SELECT available FROM catalog_item WHERE item_id = ?")) {
            ps.setLong(1, itemId);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) {
                    throw new SQLException("Missing item " + itemId);
                }
                return rs.getInt("available");
            }
        }
    }

    private int countReservations() throws SQLException {
        try (Connection connection = dataSource.getConnection();
             PreparedStatement ps = connection.prepareStatement(
                     "SELECT COUNT(*) FROM stock_reservation");
             ResultSet rs = ps.executeQuery()) {
            rs.next();
            return rs.getInt(1);
        }
    }
}
```

### Why Is This Example Reproducible?

- **Separate database per `@Test`:** a unique H2 name is generated in `@BeforeEach`; tests never read another test's rows.
- **Fixed schema:** the two `CREATE TABLE` statements execute **parent table before child table** because `stock_reservation` holds a foreign key referencing `catalog_item`.
- **No reliance on auto-generated IDs:** the fixture fixes `item_id=101`, `sku=BOOK-A`, `available=3`. Expected outcomes are explicit.
- **Parameterized SQL binding:** DML statements use `?` with `PreparedStatement`; input data is never concatenated into SQL.
- **Explicit transactions:** deducting stock and creating the reservation share **the same `Connection`**, rolling back on insufficient stock or errors.
- **DB-state assertions:** tests do not rely solely on the boolean return value; they query back remaining stock and reservations.
- **Resource closing:** the DAO's `ResultSet`, statements, and connections are all enclosed in `try-with-resources`. The anchor connection closes in `@AfterEach` after operational connections have closed.

**Limitation of the example:** the test class uses **inline DDL in code** to keep the topic clear. This is **not a recommendation to maintain a separate copy of DDL** apart from application migrations over the long term. In real integration tests, run the exact migration/schema scripts used for deployment instead of hand-copying DDL in each test and letting them drift apart.

### What Happens If a Test Fails Midway?

JUnit Jupiter still executes `@AfterEach` per framework lifecycle; the example attempts to close `anchorConnection`. Connections opened inside the DAO are already protected by `try-with-resources`. If schema creation or seeding fails, the test must fail immediately; never swallow `SQLException` and proceed against an incomplete database.

For complex integration environments, also handle sudden JVM termination or canceled CI jobs: test database containers/instances should have an independent cleanup policy rather than relying solely on `@AfterEach`.

## 8. Seeding Deterministic Data with PreparedStatement

A good fixture **contains the minimal data needed to express the scenario**. For example:

```text
catalog_item
+---------+---------+-----------+
| item_id | sku     | available |
+---------+---------+-----------+
| 101     | BOOK-A  | 3         |
+---------+---------+-----------+

stock_reservation
(empty set)
```

If you want to test two products, use distinct fixed IDs like `102`, `103` and specify their exact quantities. Do not use `SELECT MAX(id) + 1` to pick fixture IDs, because the result depends on leftover rows and can cause contention.

Example of seeding multiple fixtures with a parameterized batch:

```java
String sql = "INSERT INTO catalog_item "
        + "(item_id, sku, available) VALUES (?, ?, ?)";

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        try (PreparedStatement ps = connection.prepareStatement(sql)) {
            long[] ids = {102L, 103L};
            String[] skus = {"PEN-B", "NOTE-C"};
            int[] quantities = {5, 0};

            for (int i = 0; i < ids.length; i++) {
                ps.setLong(1, ids[i]);
                ps.setString(2, skus[i]);
                ps.setInt(3, quantities[i]);
                ps.addBatch();
            }

            int[] counts = ps.executeBatch();
            if (counts.length != ids.length) {
                throw new SQLException("Incomplete fixture batch");
            }
            for (int count : counts) {
                if (count != 1
                        && count != java.sql.Statement.SUCCESS_NO_INFO) {
                    throw new SQLException(
                            "Could not seed all rows: " + count);
                }
            }
        }

        connection.commit();

    } catch (SQLException | RuntimeException failure) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            failure.addSuppressed(rollbackError);
        }
        throw failure;
    }
}
```

This snippet illustrates seeding inside **one transaction**. If a test prepares multiple tables, make sure to insert **parent tables before child tables**, check results, and commit only when the entire fixture is valid. On engines supporting transactions, a seed failure should not leave half a dataset behind.

**Note on batching:** `SUCCESS_NO_INFO` means success with an unknown row count, not an indication that 0 rows were updated. If the driver throws `BatchUpdateException`, roll back the transaction when atomic fixtures are required.

### Temporal and Floating-Point/Decimal Data

To keep tests repeatable:

- Avoid relying on `CURRENT_TIMESTAMP` or `LocalDateTime.now()` in expected values unless the clock is controlled. Use fixed timestamps or inject a `Clock` into business logic.
- When timestamps are needed, explicitly specify UTC/session time zones and JDBC mappings (`Timestamp`, `OffsetDateTime`, `LocalDate` depending on SQL type and driver).
- Use `BigDecimal` for money instead of `double` when precision is required; verify `DECIMAL(12,2)` and scale per DBMS.
- For Unicode strings, include fixtures with Vietnamese accented characters and test real charset/collation when the application relies on them.
- Never use unseeded random data for fields that assertions compare for exact equality.

**A deterministic schema** combined with **deterministic fixtures** makes test failures reproducible instead of vanishing on the next run.

## 9. Using Application Migrations as the Source of Truth

In real projects, schemas evolve over time. If the test environment maintains its own separate DDL, **schema drift** will eventually appear:

```text
Production migration V3:
    ALTER TABLE catalog_item ADD COLUMN active BOOLEAN NOT NULL ...

DDL in test still only has:
    item_id, sku, available

=> DAO tests pass on H2, but real deployment SQL already expects the active column.
```

The right solution is to run the **exact same versioned migrations** used in deployment. Common tools include **Flyway** or **Liquibase**, or a well-governed internal set of migration scripts.

An integration test flow using migrations:

```mermaid
flowchart LR
    A["Create empty test DB"] --> B["Apply application's own migrations"]
    B --> C["Verify migration version/checksum"]
    C --> D["Seed test fixture"]
    D --> E["Run DAO/repository tests"]
    E --> F["Assert / cleanup"]
```

**Principles to uphold:**

1. Maintain a single **source of truth** for the deployment schema (scripts/migrations) rather than duplicating unlinked hand-written DDLs.
2. Test against an empty database and **apply migrations in exact order**.
3. Fail fast if a migration fails, a version is missing, a checksum breaks, or a DB object is missing.
4. Intentionally adapt fixtures to the current schema rather than silently dropping constraints to make tests pass.
5. Periodically verify **migrating from older versions** to the latest version, not only creating fresh DBs; data upgrade steps can fail even when a clean schema succeeds.

In our learning example we wrote inline DDL because there are only two tables; in large applications, setup should **invoke the project's migration runner** instead of copying `CREATE TABLE` statements into Java.

### Should Test Setup Use `CREATE TABLE IF NOT EXISTS`?

Be cautious. While it allows scripts to run repeatedly, it can **mask an outdated table with the wrong structure**: the database exists and tests keep running even though columns or constraints do not match expectations.

If the goal is a clean baseline, it is better to use a fresh database/schema, run migrations with version checks, and fail if the environment does not match expectations. `IF NOT EXISTS` is only suitable when you have a **dedicated upgrade/structure verification strategy**.

## 10. Inspecting the Post-Setup Schema with DatabaseMetaData

After DDL/migrations run, you can verify actual DB structures using the standard `DatabaseMetaData` API.

Useful methods:

| API | Verifies |
|---|---|
| `connection.getMetaData().getTables(...)` | Table names and object types within catalog/schema. |
| `getColumns(...)` | Column names, SQL type codes, nullability, size, and column order. |
| `getPrimaryKeys(...)` | Columns belonging to the primary key. |
| `getImportedKeys(...)` | Foreign keys referencing other tables. |
| `getIndexInfo(...)` | Index information reported by the driver. |

In H2, for example, **unquoted identifiers** are typically stored in uppercase in metadata. You can inspect the type of the `AVAILABLE` column:

```java
import java.sql.Connection;
import java.sql.DatabaseMetaData;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import javax.sql.DataSource;

// dataSource is the instance for the initialized H2 test database.
try (Connection connection = dataSource.getConnection()) {
    DatabaseMetaData db = connection.getMetaData();

    try (ResultSet columns = db.getColumns(
            null,       // catalog
            null,       // schemaPattern
            "CATALOG_ITEM",
            "AVAILABLE")) {

        if (!columns.next()) {
            throw new SQLException(
                    "Test schema missing catalog_item.available");
        }

        int sqlType = columns.getInt("DATA_TYPE");
        if (sqlType != Types.INTEGER) {
            throw new SQLException(
                    "Wrong type for available; JDBC type = " + sqlType);
        }
    }
}
```

This snippet shows the technical check. With JUnit you can use `assertTrue(columns.next())` and `assertEquals(Types.INTEGER, ...)`. Choose catalog/schema and table casing according to **the active driver**; never assume every DBMS returns uppercase `CATALOG_ITEM`. JDBC also provides `DatabaseMetaData.storesUpperCaseIdentifiers()`, `storesLowerCaseIdentifiers()`, and identifier quoting details to help resolve exact names.

**Do not check only whether the table exists.** A `catalog_item` table missing `UNIQUE(sku)` can still pass simple insert/read tests. Combine metadata checks with the **constraint behavior tests** in Section 7, since some drivers report limited metadata or a DBMS may run in modes that do not enforce all DDL-declared constraints.

### Verifying Schema with a Zero-Row Query

If you only want to confirm the projection a DAO expects, execute a `SELECT` that returns no rows:

```java
String sql = "SELECT item_id, sku, available "
        + "FROM catalog_item WHERE 1 = 0";

try (Connection connection = dataSource.getConnection();
     PreparedStatement ps = connection.prepareStatement(sql);
     ResultSet rs = ps.executeQuery()) {

    java.sql.ResultSetMetaData md = rs.getMetaData();
    if (md.getColumnCount() != 3) {
        throw new SQLException("Incorrect projection");
    }
}
```

`ResultSetMetaData` describes **the result columns of the SELECT query**; it does not by itself verify primary keys or foreign keys in the schema. When tests must verify constraints, use `DatabaseMetaData` and test SQL operations that trigger violations.

## 11. Resetting a Shared Database: Common Mistakes

Not every test suite is fast enough to create a brand-new database for every test. If using a shared test DB, define how to clean it **before** each test (or after each test plus a setup step guaranteeing the baseline).

### Deleting in Foreign-Key Order

For the example schema:

```sql
DELETE FROM stock_reservation;
DELETE FROM catalog_item;
```

Child tables are deleted **first** because they hold foreign keys pointing to parent tables. When re-seeding, insert **parent first, child second**.

`DELETE` respects transactions and constraints according to the DBMS. `TRUNCATE` can be faster, yet its commit behavior, identity/sequence reset, locking, and compatibility with FKs **differ across database engines**. Never use `TRUNCATE ... CASCADE` carelessly if there is any risk of wiping data outside the test's scope.

### Do Not Rely on Old Auto-Increment ID State

If a table has `IDENTITY`/`AUTO_INCREMENT`/sequences, deleting all rows does not necessarily reset the counter. Two consecutive tests can receive different IDs even after seeding the same number of records. Ways to avoid issues:

- Use **explicit IDs** for fixtures, as in this lesson's example.
- Or reset sequences/identities using **DBMS-specific syntax**, scoped strictly to an isolated test database.
- Never assert "the next ID is definitely 1" unless setup explicitly guarantees it.

### Avoid Execution-Order Dependencies

A test must never require another test to run earlier just to provide tables or rows. Use `@BeforeEach`, fixture factories, migrations, or an independent reset. Never depend on `@Test` method name sorting or thread timing.

If a test suite enables parallel execution on the **same database/schema**, resetting via `DELETE` can wipe data needed by an active test. In that case, give each test its own database/schema or an explicitly contracted isolation mechanism instead of patching with `Thread.sleep(...)`.

## 12. Rollback After Each Test: Fast but Limited

One strategy is:

```text
@BeforeEach:
    Borrow Connection A
    setAutoCommit(false)
    Seed data within transaction A

@Test:
    DAO runs SQL on Connection A

@AfterEach:
    rollback() on Connection A
    close()
```

This strategy is **only reliable** when every operation needing rollback actually stays inside **the same transaction**. If the DAO calls `dataSource.getConnection()` on its own and receives **Connection B**, rolling back the test transaction on A **does not undo changes committed on B**.

Some frameworks provide a **test transaction context** or connection binding so DAOs join a shared transaction. In plain JDBC, nothing automatically forces all connections from a `DataSource` to share one transaction. Therefore, do not roll back one connection in `@AfterEach` and assume it cleans up every change made by the application.

In particular:

- DDL may auto-commit depending on the DBMS; you cannot assume `CREATE TABLE` rolls back safely across all systems.
- Separate connections used by background workers or async tasks may not join the test transaction.
- Sequences/identities and session state may not roll back like row data.
- If you want to test **durability after commit**, rolling back every test can hide bugs that happen in production.

Use a fresh DB/schema or controlled data resets when verifying real transactions across **multiple connections**.

## 13. H2 Tests and Production DBMSs: Why You Need Both

H2 enables fast database setup, yet it **is not PostgreSQL, MySQL, SQL Server, or Oracle**. Differences may appear in:

- SQL syntax, allowed keywords, data types, and casting.
- `BOOLEAN`, `JSON`, `UUID`, `TIMESTAMP WITH TIME ZONE`, `ARRAY`, and advanced SQL types.
- `AUTO_INCREMENT`/identity rules, sequences, and default values.
- Collation, Unicode, case sensitivity, and string comparisons.
- `ON CONFLICT`, `RETURNING`, upserts, and pagination syntax.
- Isolation levels, MVCC, locks, deadlocks, and failed-transaction handling.
- `CHECK` constraints, unique null semantics, partial indexes, triggers, and stored routines.
- Transactional DDL, migrations, and rollback behavior.
- JDBC driver behavior for `getGeneratedKeys()`, batching, fetch size, `SQLXML`, or cursors.

An H2 **compatibility mode** can help it accept syntax resembling another DBMS, but **it does not turn H2 into that engine**. A passing H2 test is not sufficient proof of production behavior.

### When a Real DBMS Is Needed in Testing

Use a test DBMS matching the deployment product when verifying:

1. **Real migrations** of the application from an empty DB and from older schema versions.
2. Constraints, unique indexes, FKs, triggers, generated keys, defaults, and vendor-specific types.
3. Isolation, locking, deadlocks, transaction state, and post-error rollback.
4. `PreparedStatement` with real SQL dialects, `ResultSet` mapping, and the real driver.
5. Query performance, indexes, and `EXPLAIN` against representative data volumes.

Temporary test DBs can be launched in containers (for example, Testcontainers or isolated CI-provisioned instances). Each test/job uses a **uniquely named, lifecycle-managed** database or schema; never use production credentials and never run destructive `DROP` statements on a connection not verified to be test-only.

**Note:** A matching-version DBMS container gets much closer to production, yet still does not replicate full production networking, storage, data volume, or real traffic load. Performance and load tests need a more suitable environment.

## 14. Configuration and Safety: Never Point at Production by Mistake

Test database initialization should be designed to **fail closed** if configuration is missing or abnormal.

Key safeguards:

- Use **separate URLs, usernames, and secrets** for tests; tests must have no access to production.
- Never fall back to production environment variables when test variables are absent; failing setup is far safer.
- If tests run `DROP TABLE`, `TRUNCATE`, or schema resets, run them only after confirming the connection targets the test database.
- Restrict the test account's privileges to the temporary schema/database; do not grant permission to drop other databases.
- Never print passwords or URLs containing credentials to logs.
- In parallel runs, tie the database/schema name to a test/job identifier to prevent collisions.
- Manage lifecycles: close `ResultSet`, `PreparedStatement`, `Connection`, pools, and containers via the framework even when tests fail.

A guard in the setup layer can verify the database/schema name and connection metadata before executing destructive DDL. **Guards are only an extra layer of defense**; the strongest safeguard remains accounts and endpoints that physically cannot reach production data.

### Do Not Share a Long-Lived DataSource Carelessly

`DataSource` itself can be shared across an application or test suite, yet **each test must clearly know which schema/database it targets**. If one test alters a connection's catalog/schema and returns it to a pool, subsequent tests may inherit unexpected session state depending on the pool's reset behavior. When using a pool in tests, shut down the pool at the suite lifecycle boundary and verify connection state resets.

## 15. Data and Schema Checklist After Each Test

Business tests should not assert only that Java returned `true`; verify **data postconditions** and **no unintended changes**.

For example, after a successful reservation:

| Check | Expectation |
|---|---|
| `catalog_item.available` before test | `3` |
| Call `reserve(9001, 101, 2)` | Returns success (`true`) |
| `catalog_item.available` after commit | `1` |
| Number of rows in `stock_reservation` | `1` |
| `reservation_id` of the new row | `9001` |
| `item_id/quantity` of the new row | `101` and `2` |
| `CHECK/FK/UNIQUE` constraints | Still exist and remain active |

For a reservation failing due to insufficient stock:

| Check | Expectation |
|---|---|
| Initial fixture | `available = 3`, reservations empty |
| Call `reserve(9002, 101, 4)` | Returns `false` |
| Stock after call | Still `3` |
| Reservations after call | Still `0` rows |
| Transaction | No half-finished changes committed |

When a test runs multiple SQL statements, observe postconditions through **a new connection/transaction after commit** whenever you need to prove durability. Reading uncommitted data on the modifying connection itself does not prove `commit()` happened.

## 16. Common Setup Failures and How to Diagnose Them

| Error | Symptom | Resolution |
|---|---|---|
| DDL not applied before running DAO | `Table not found` or equivalent SQLState | Create DB and run migrations/setup before fixtures/tests. |
| Child table created before parent table | FK references nonexistent object | Order DDL according to dependencies. |
| Separate copied DDL drifted from production | Tests pass, real app fails on column/type | Run shared migrations and integration tests on target DB. |
| `CREATE TABLE IF NOT EXISTS` masks stale schema | Table exists but lacks new constraints | Provision empty DB, check version and metadata. |
| Tests share DB without resetting | Tests pass or fail depending on order | Dedicated DB/schema, deterministic resets, or properly scoped transactions. |
| Tests rely on unreset sequence/identity | Flaky assertions on auto-generated IDs | Assign fixed fixture IDs or reset sequences per DBMS. |
| Rollback on Connection A while DAO writes via B | Data persists after test | Isolate DB or enforce genuine transaction binding. |
| H2 in-memory destroyed between setup and test | Test cannot see table despite successful DDL | Keep an anchor connection or configure intentional lifecycle. |
| H2 leaks DBs via `DB_CLOSE_DELAY=-1` with dynamic names | Test memory usage grows with test count | Use anchor connection closed at test end or proper cleanup strategy. |
| `DELETE` in wrong FK order | Constraint violation during reset | Delete child tables first, seed parent tables first. |
| Tests use uncontrolled timestamps/random IDs | Results depend on execution time | Fixed clock, deterministic IDs/fixtures, seeded randomness if any. |
| Catching and ignoring `SQLException` in setup | Real error surfaces in later assertions, hard to diagnose | Fail fast when DDL/migration/seed fails. |
| Test accidentally targets production endpoint | Risk of mutating real data | Dedicated test account, allowlist/guards, least privilege. |
| H2 test assumed to match real DB locking | Concurrency bugs only appear on deployment | Run tests on the real DBMS/driver. |

### Log Enough to Diagnose Without Exposing Sensitive Data

When setup fails, knowing **which step failed** is most helpful: DB creation, migration, table creation, fixture seeding, DAO call, or assertion. For `SQLException`, record:

- `getSQLState()` and `getErrorCode()`.
- Migration/setup statement name (without logging sensitive parameters).
- DBMS and JDBC driver versions from `DatabaseMetaData`.
- The **verified test database** name and current schema if needed.

Example:

```java
try (Connection connection = dataSource.getConnection()) {
    java.sql.DatabaseMetaData meta = connection.getMetaData();

    System.out.println("DBMS: " + meta.getDatabaseProductName());
    System.out.println("DB version: " + meta.getDatabaseProductVersion());
    System.out.println("Driver: " + meta.getDriverName());
    System.out.println("Driver version: " + meta.getDriverVersion());
}
```

Never print passwords, tokens, or connection URLs containing secrets. Test logs in CI may be retained long-term and readable by many people.

## 17. Practice Exercises to Reinforce Concepts

### Practice A — Missing Schema

1. Create an empty test database **without** running `CREATE TABLE`.
2. Call the DAO `SELECT` on `catalog_item` and observe the `SQLException`.
3. Then run the DDL in proper order, seed fixtures, and re-run the test.
4. Conclusion: the schema must be provisioned before testing DAO logic; setup errors cannot be masked by catching the exception and returning an empty list.

### Practice B — Missing Constraint

1. Create a test `catalog_item` table **without `UNIQUE(sku)`** in an isolated database.
2. Insert two rows with the same SKU and observe that the DB accepts both.
3. Rebuild the standard schema with `UNIQUE` and retry.
4. Explain why structural checks and negative constraint tests matter.

### Practice C — Isolating Two Tests

1. Have test A insert an extra item `102`; test B expects only fixture `101`.
2. Run both tests in every order, then enable JUnit parallel execution if your environment permits.
3. With a separate database per test, B must not see the item created by A.
4. Compare against sharing a DB without resets and note the order dependency.

### Practice D — Transaction Rollback When Step Two Fails

1. Seed `catalog_item(101, 'BOOK-A', 3)`.
2. Within one transaction, decrement stock by 2 and then try to `INSERT` a reservation with a duplicate `reservation_id`.
3. Catch `SQLException` and roll back.
4. Read back via a new connection, verifying stock is still `3` and no new reservation exists.

### Practice E — Using Migrations Instead of Copied DDL

1. Move the schema into the first migration in your project's workflow.
2. Have the test run migrations against an empty database instead of executing two hard-coded `CREATE TABLE` statements.
3. Add a column/constraint via a second migration and update fixtures and DAO to reflect it.
4. Test migrating from a database at an older version and observe errors if legacy data is incompatible.

### Practice F — Comparing H2 Against Target DBMS

1. Run the same basic CRUD tests on H2 and on your deployment DBMS.
2. Pick one more feature such as generated keys, unique with `NULL`, lock contention, or temporal types.
3. Record differences and decide which tests must run on the real DBMS.
4. Never use H2 results to conclude all driver behaviors match production.

### Practice G — Testing Fixture Reset

1. Using a shared database in an isolated test environment, seed parent and child tables.
2. Try deleting the parent table first and observe the FK error.
3. Delete child first, parent second; re-seed in reverse order (parent first, child second).
4. If using sequences, inspect the counter after reset according to your DBMS.

## 18. Self-Check Questions

**1. Does "deterministic schema" mean just running `CREATE TABLE IF NOT EXISTS`?**

No. You must know the exact tables, columns, types, constraints, indexes, and migration version; `IF NOT EXISTS` can hide an outdated, incorrect structure.

**2. Why should tests create a new database or reset data before each test?**

So results do not depend on execution order, leftover rows, or parallel tests, making failures reproducible.

**3. Why doesn't rolling back a connection in `@AfterEach` always clean up DAO data?**

Because the DAO may acquire another connection and commit in a different transaction. A local JDBC transaction is scoped to one `Connection`.

**4. Does passing on H2 prove SQL and transactions work on PostgreSQL/MySQL/Oracle?**

No. H2 has its own driver, dialect, and engine; differences in DDL, constraints, isolation, locking, and data types must be tested on the target DBMS.

**5. Why is testing `UNIQUE` and `FOREIGN KEY` with a failing `INSERT` useful?**

Because it confirms the constraint **is enforced by the DBMS**, rather than merely existing in documentation or as a table name.

**6. Why should fixtures use fixed IDs instead of relying on auto-increment IDs?**

Because sequences/identities might not reset when rows are deleted. Fixed values keep tests easy to follow, repeatable, and independent of prior state.

**7. Why does the H2 test example hold an anchor connection open?**

So the named in-memory database stays alive between setup and connections opened by the DAO; closing the anchor in `@AfterEach` releases it once other connections are closed.

**8. When should real migrations run instead of inline test DDL?**

When testing integration of real applications, especially after schema changes or across versions. Shared migrations reduce schema drift between tests and deployment.

## 19. Checklist for a JDBC Test Suite

- Are mock unit tests, in-memory tests, and target-DBMS integration tests clearly separated?
- Do tests use a dedicated test database/schema with no accidental path to production data?
- Is there a **single source of truth** for the deployment schema, and do tests apply the right migration versions when needed?
- Does the schema define all `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, `CHECK` constraints and exact SQL types?
- Does DDL run in dependency order, fail fast on setup errors, and avoid `IF NOT EXISTS` masking mismatches?
- Do fixtures use minimal yet deterministic data, explicit IDs, and controlled dates/time zones and decimals?
- Does each test start from independent input state via dedicated DBs, disciplined resets, or properly scoped transactions?
- Are changes verified via SQL read back from the DB, and are constraint-rejection cases tested?
- Are all `Connection`, `PreparedStatement`, `ResultSet`, and H2/pool/container resources closed per lifecycle?
- Are driver behavior, migrations, SQL dialect, generated keys, and isolation verified on the real DBMS?
- Can the suite run in any order and in parallel as designed, without `sleep` or prior-test state?
- On failure, do logs capture setup step, SQLState, and DBMS/driver versions without exposing credentials?

**Key Takeaway:** To test **JDBC** reliably, start from **an isolated test database, a defined and versioned schema, deterministic fixtures, and a repeatable setup/cleanup workflow**. Use `DataSource` to provide connections, `PreparedStatement` for parameterized SQL, `ResultSet` to verify state, and transactions to verify atomicity. H2 works well for fast checks, yet DBMS-dependent features must be verified using your actual migrations, driver, and target database. A green test only means something when you know for sure it ran against **the right schema and initial conditions**.
