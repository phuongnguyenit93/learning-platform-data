# Evaluating Differences Between Embedded Databases and Target DBMSs in JDBC Testing

In the **JDBC Testing** chapter, a Java application may pass every test on an *embedded database* yet fail when deployed against the real *target DBMS*. That happens because tests only prove **code worked in the tested environment**—not that SQL rules, data types, transactions, locking, or JDBC driver behaviors match everywhere else.

For instance, an in-memory H2 test might allow SQL syntax, data types, or locking patterns that PostgreSQL, MySQL, or SQL Server handle differently. A passing `INSERT` does not guarantee identical generated-key behavior; a rollback succeeding in an embedded DB does not guarantee DDL migrations roll back in the target DB.

In the **JDBC** module—where applications access relational databases through drivers and `DataSource`, parameterize SQL with `PreparedStatement`, read rows via `ResultSet`, and manage connections, CRUD, transactions, batching, and error handling—you need a clear **testing contract**: which parts run fast on an embedded DB, and which parts must run on the actual target DBMS.

After this lesson, you will be able to:

- Distinguish **embedded DBs for rapid feedback** from **target DBMSs and drivers required to prove compatibility**.
- Recognize differences in SQL syntax, data types, constraints, generated keys, batching, transactions, isolation, concurrency, and metadata.
- Design multi-layered tests that prevent "green tests, broken deploy."
- Write JDBC tests with explicit data, transactions, and postconditions, then re-run them against the target DB.
- Use temporary containers or target DB test environments for integration tests rather than relying on an uncontrolled shared DB.
- Define acceptance criteria before delegating part of a test suite to an embedded DB.

## 1. What Are Embedded Databases and Target DBMSs?

An **embedded database** normally runs inside the same process or attaches directly to the test application without a separate test-managed DBMS server. Common examples in Java:

- **H2:** popular for JVM tests due to its in-memory mode and fast schema creation.
- **HSQLDB:** offers in-process/in-memory modes, also widely used in tests.
- **Apache Derby:** embedded engine with its own JDBC driver.
- **SQLite:** embedded engine accessed via an appropriate JDBC driver (not built into the JDK).

The **target DBMS** is the database system the application actually runs on in production—for example, PostgreSQL, MySQL/InnoDB, MariaDB, SQL Server, Oracle, or SQLite itself.

Importantly, **"embedded" and "target" are not always mutually exclusive**. If an application runs SQLite in production, SQLite tests use the **same engine**; even then, match versions, pragmas, connection modes, data, filesystems, and production settings.

In the examples below:

- H2 in-memory represents a **fast-feedback test environment**.
- PostgreSQL serves as the **target DBMS** example.
- Notes on MySQL/SQL Server/Oracle guide what scopes to test, **not claims that every release behaves identically**.

### Mental Model

~~~mermaid
flowchart TD
    A["Java Application / JDBC API"] --> B["Repository + SQL + Transactions"]
    B --> C["Fast tests on H2 / embedded DB"]
    B --> D["Integration tests on PostgreSQL / target DB"]
    C --> E["Fast feedback on logic and basic CRUD paths"]
    D --> F["Proof of dialect, driver, constraints, locks, and real transactions"]
    E --> G["CI: multi-layered testing"]
    F --> G
~~~

A passing H2 test is **valuable yet narrow evidence**. It does not substitute for tests run on the target DBMS.

## 2. Why Does the Same JDBC API Produce Different Outcomes?

JDBC standardizes **how Java talks to a database**, not every detail of SQL and server execution. `Connection`, `PreparedStatement`, and `ResultSet` are shared interfaces, yet:

1. **JDBC drivers differ:** parameter binding, `java.sql.Types` mapping, fetching, generated keys, and batching vary.
2. **SQL dialects differ:** pagination, upserts, DDL, date/time expressions, JSON, and custom types are not universally portable.
3. **DBMS engines differ:** MVCC, isolation, locking, deadlock detection, and transaction logs are implemented differently.
4. **Configurations differ:** time zones, charsets, collations, strict modes, storage engines, extensions, privileges, and connection pools change behavior.
5. **Data volumes differ:** a query that works on 20 rows may crawl or time out on 20 million rows.

| Layer | Question to Ask | Example Bug Escaping Embedded Tests |
| --- | --- | --- |
| JDBC API | Does the driver support that overload/feature? | `RETURN_GENERATED_KEYS` behaves differently or is unsupported |
| SQL dialect | Does the target DB understand the syntax? | `MERGE`/`UPSERT`, `LIMIT`, `RETURNING` |
| Schema | Do migrations create the right constraints/indexes? | H2 ignores vendor types or extensions |
| Values | Are numbers, timestamps, and Unicode preserved? | Decimal scale or time-zone shift |
| Transactions | How severely do SQL errors affect transactions? | PostgreSQL marks transactions aborted while test DB continues |
| Concurrency | Do two connections block/conflict like production? | Deadlocks or serialization failures never trigger |
| Performance | Are query plans and data sizes representative? | Different indexes used; N+1 queries go unnoticed |
| Permissions | Does the runtime DB role hold the right grants? | Tests run as superuser; production role lacks privileges |

**Rule:** To prove a property, run tests in an environment capable of reproducing **the mechanism behind that property**.

## 3. Quick Comparison: Embedded H2 vs. Target PostgreSQL

The table below highlights **compatibility risks to test**, not absolute statements across every version:

| Topic | H2 In-Memory | Target PostgreSQL | Testing Consequence |
| --- | --- | --- | --- |
| Startup | Very fast; DB created via JDBC URL | Requires server or container | H2 fits rapid feedback loops |
| `UUID`, `JSON`, arrays | Version-dependent support and representations | Native types, operators, specialized indexes | Test vendor-type queries on PG |
| `LIMIT`/`OFFSET` | Supports common syntax | PostgreSQL-specific semantics | Parsing does not guarantee equal semantics |
| `INSERT ... RETURNING` | Depends on mode/version/compatibility | Core PostgreSQL feature | Test real SQL on PG |
| `ON CONFLICT` | Mode/version-dependent emulation | PostgreSQL semantics, constraints, predicates | Do not substitute H2 tests for PG |
| Identifiers & collation | Own defaults/settings | PG identifier/locale/collation rules | Test column names and case/accent searches |
| Transaction after SQL error | May allow continuing differently than PG | Most errors mark transaction aborted | Test rollback and recovery on PG |
| Isolation/locking | Engine-specific lock/MVCC design | PostgreSQL MVCC and locking | Test races and deadlocks on PG |
| Execution plans | Separate optimizer and statistics | PostgreSQL query planner | Benchmark and `EXPLAIN` on PG |
| JDBC driver | H2 driver | pgJDBC | Test driver APIs on target DB |

### Does H2 `MODE=PostgreSQL` Replace PostgreSQL?

No. Compatibility mode aligns **some SQL syntax and parsing** closer to PostgreSQL, yet never turns H2's engine into PostgreSQL.

A URL may look like:

~~~text
jdbc:h2:mem:testdb;MODE=PostgreSQL;DB_CLOSE_DELAY=-1
~~~

Never conclude from `MODE=PostgreSQL` that your tests share identical:

- MVCC/SSI mechanics and serialization-failure rules.
- Locking, deadlocks, and lock-timeout behavior.
- Extensions, `JSONB` operators, full-text search, custom functions, or specialized indexes.
- pgJDBC SQLStates or vendor error codes.
- Wire protocol, fetch size, server cursors, or LOB streaming.
- PostgreSQL execution plans and throughput.

**Use compatibility mode as a fast-feedback helper**, never as replacement proof for real PostgreSQL tests.

## 4. Easily Missed SQL and Schema Differences

### 4.1. Generating Auto-Increment Keys

Engines use varying syntax for generated keys, for example:

~~~sql
-- PostgreSQL example:
CREATE TABLE events (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    payload TEXT NOT NULL
);
~~~

H2 supports similar identity syntax; MySQL commonly uses `AUTO_INCREMENT`; SQLite has its own `INTEGER PRIMARY KEY` rules. **Similar syntax does not mean identical behavior**—for instance, sequence allocation, explicit ID overrides, and gaps after rollback.

Even when table creation works, test JDBC key retrieval directly:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;

static long insertAndReadGeneratedKey(
        Connection conn, String payload
) throws SQLException {
    String sql = "INSERT INTO events (payload) VALUES (?)";

    try (PreparedStatement ps = conn.prepareStatement(
            sql, Statement.RETURN_GENERATED_KEYS)) {
        ps.setString(1, payload);

        if (ps.executeUpdate() != 1) {
            throw new SQLException("Did not insert exactly one event");
        }

        try (ResultSet keys = ps.getGeneratedKeys()) {
            if (!keys.next()) {
                throw new SQLException("Did not receive generated key");
            }
            long id = keys.getLong(1);
            if (keys.wasNull() || id <= 0) {
                throw new SQLException("Invalid generated key");
            }
            return id;
        }
    }
}
~~~

**Verify on the target DB:** whether the driver returns keys, key ordering in batches, Java types returned, which `INSERT` variants support generated keys, and how transactions affect sequences. Never assume sequential IDs without gaps since rollbacks leave gaps.

### 4.2. Upserts and Dialect-Specific Queries

PostgreSQL example:

~~~sql
INSERT INTO customer_settings (customer_id, key_name, value_text)
VALUES (?, ?, ?)
ON CONFLICT (customer_id, key_name)
DO UPDATE SET value_text = EXCLUDED.value_text;
~~~

Another engine may use `ON DUPLICATE KEY UPDATE` or `MERGE` with different concurrency semantics and risks. If production runs dialect-specific SQL, **run that exact SQL against the target DBMS**. Never rewrite it into a different query for H2 tests and assume both test the same behavior.

### 4.3. DDL Migrations and Transactions

Running migrations only on an embedded DB hides real gaps:

- Some DBMSs perform **implicit commits** on DDL, whereas PostgreSQL lets many DDL statements participate in transactions.
- Type names, indexes, constraints, default expressions, generated columns, and extensions may diverge.
- Dialect-rewritten SQL generated by migration tools may differ from hand-written tests.
- Privileges to create tables, indexes, or schemas may differ from the runtime app role.
- Migration order and migrating legacy rows matter far more than creating a clean schema from scratch.

**Practice:** Target-DB integration tests should apply **the actual migrations shipped with the app**, never hand-crafted minimal tables paired with claims that migrations are tested.

## 5. Data Types and JDBC Conversions That Need Target-DBMS Checks

The same `PreparedStatement.setObject(...)` call can map differently across drivers. High-risk areas:

| Data Type | What to Confirm |
| --- | --- |
| `BOOLEAN`/`BIT` | Native boolean vs. numeric storage, `getBoolean()` behavior |
| `DECIMAL(p,s)` | Precision, scale, rounding, overflow, and `BigDecimal` |
| `DATE`, `TIME` | Mapping to `LocalDate`/`LocalTime` and range limits |
| `TIMESTAMP` | Sub-second precision and presence/absence of time zone |
| `TIMESTAMP WITH TIME ZONE` | `OffsetDateTime` mapping, preserving instant vs. offset |
| `VARCHAR`/`NVARCHAR` | Collation, Unicode, character vs. byte length, normalization |
| `BLOB`/`CLOB`/`BYTEA` | Buffering, streaming, and transaction-scoped locators |
| `UUID`/`JSON`/arrays | Custom types, SQL operators, and `getObject()` return types |
| `NULL` | Distinguishing SQL NULL from Java default primitive values |

### Monetary Example: Never Compare `BigDecimal` Without Context

~~~java
import java.math.BigDecimal;
import java.sql.PreparedStatement;

BigDecimal amount = new BigDecimal("1234.50");
ps.setBigDecimal(1, amount);
~~~

On a `DECIMAL(12, 2)` column, verify **numeric value and scale per policy** upon reading back. If a test writes:

~~~java
assertEquals(new BigDecimal("1234.50"), actual);
~~~

`BigDecimal.equals()` also checks scale; `1234.5` and `1234.50` are not `equals` despite equal numeric value. When business contracts require an **exact scale**, assert scale explicitly; when only numeric equality matters, use `compareTo()`. Never assume one comparison fits all cases.

### Time Zones and Sub-Second Precision

~~~java
import java.sql.PreparedStatement;
import java.time.OffsetDateTime;

OffsetDateTime happenedAt =
    OffsetDateTime.parse("2026-11-17T08:30:12.123456+07:00");

ps.setObject(1, happenedAt);
~~~

Verify on the target DB:

1. Is the column `TIMESTAMP` or a time-zoned type?
2. Does the driver support `setObject(OffsetDateTime)` and `getObject(..., OffsetDateTime.class)`?
3. After round-trip, is the **instant** preserved? Displayed offsets may change when the engine normalizes to UTC.
4. Are fractional seconds rounded or truncated to the column's supported precision?
5. Do session, JVM, or server time zones affect the value?

H2 running inside the same JVM can hide time-zone bugs; target DB servers maintain separate configs, so test boundary timestamps including DST transitions when relevant to your domain.

### Unicode and Collation

Testing only `"Hello"` never checks:

- Accented Vietnamese text and multi-byte Unicode.
- Emojis / code points outside the BMP.
- Precomposed vs. combining-mark strings.
- Accent-insensitive or case-insensitive comparisons, sorting, and searching.
- `VARCHAR` lengths measured in bytes vs. characters.

Include fixtures like `"Đặng"`, `"e\u0301"`, `"😀"`, and column-limit strings, verifying round-trips per your policy. Never assume H2 collations match PostgreSQL, MySQL, or SQL Server.

## 6. Constraints and NULL: Embedded DBs Can Mask Data Bugs

JDBC tests should not check only that `INSERT` returned `1`. Confirm the DBMS **enforces constraints properly**:

- `PRIMARY KEY` and `UNIQUE`.
- `FOREIGN KEY` (including insert/delete ordering and `ON DELETE` rules).
- `NOT NULL` and `CHECK`.
- Default values, column types, and length/precision bounds.
- Uniqueness across multiple `NULL`s, collations, or functional indexes.
- Triggers and generated columns if used.
- Constraint interaction with active transactions on SQL errors.

### Easy-to-Miss Detail in SQLite

Some SQLite setups require enabling foreign-key checks **per connection**, for example:

~~~sql
PRAGMA foreign_keys = ON;
~~~

Never assume "DDL includes `FOREIGN KEY`" guarantees every connection in every SQLite build enforces it. When SQLite is your test or target DB, check `PRAGMA foreign_keys` and pool/driver settings.

### `UNIQUE` and `NULL`

Many DBMSs allow multiple `NULL` rows in a `UNIQUE` column, though details vary by engine, index design, and options. If business logic demands "at most one missing value" or case-insensitive uniqueness, define the right constraint on the target DB and test it there.

**Lesson:** Tests must prove **data invariants** and post-error state, not just syntactically valid SQL.

## 7. Transactions and Isolation: The Biggest Divergence Risk

A transaction can behave dramatically differently after the same SQL failure:

| Situation | Risk If Tested Only Embedded |
| --- | --- |
| Duplicate key mid-transaction | Test DB lets transaction continue; PostgreSQL marks it aborted |
| Deadlocks | Lock schedules and victim selection differ |
| Lock wait timeouts | Some DBs roll back only the statement; others abort the transaction |
| Serialization failures | Occur on target DBMS when concurrent transactions conflict |
| `Savepoint` | Level of support and recoverable error kinds differ |
| DDL inside transactions | Some DBMSs trigger implicit commits |
| Network loss right at `commit()` | Outcome can be indeterminate; embedded DBs do not simulate wire faults |
| `autoCommit` / connection pool | Pools reuse connections with varying state-reset rules |

### SQL Errors and PostgreSQL Transaction State

PostgreSQL example:

~~~sql
BEGIN;

INSERT INTO customers(id, email)
VALUES (1, 'first@example.test');

-- Duplicate PK triggers error:
INSERT INTO customers(id, email)
VALUES (1, 'second@example.test');

-- Transaction is now marked aborted:
SELECT COUNT(*) FROM customers;
-- May fail with SQLSTATE 25P02 until rolled back.

ROLLBACK;
~~~

In PostgreSQL, after an SQL failure inside a transaction, the transaction usually becomes aborted and rejects subsequent statements until rolled back or rolled back to a valid savepoint.

An embedded DB may handle errors at statement granularity instead. If tests assert only that `SQLException` was thrown **without checking whether the transaction stays usable or must roll back**, production will break on the very next statement.

### Isolation Levels Are Not Uniform Promises

JDBC defines constants:

~~~java
Connection.TRANSACTION_READ_COMMITTED
Connection.TRANSACTION_REPEATABLE_READ
Connection.TRANSACTION_SERIALIZABLE
~~~

Yet DBMS implementations of snapshots, row locks, predicate/range locks, and serialization differ. Calling the same `setTransactionIsolation(...)` on H2 and PostgreSQL **does not guarantee identical concurrent schedules produce identical results**.

Mandatory target-DB tests usually include:

1. Two connections updating the same row.
2. Locking rows in reverse order to induce deadlock.
3. Write skew or multi-row invariants under the chosen isolation level.
4. Retrying after relevant SQLStates in a **fresh transaction**.
5. Verifying full rollback of atomic multi-step work.
6. Querying on pooled connections after exceptions, timeouts, or cancellation.

Never build concurrency tests relying solely on `Thread.sleep()` to "force" races. Use barriers/latches, inspect DB state when needed, and enforce deadlines so tests never hang forever.

## 8. Generated Keys, Batching, and Metadata: Must Verify the Real Driver

### Generated Keys

`Statement.RETURN_GENERATED_KEYS` has driver- and SQL-dependent limits. Check:

- How many rows `getGeneratedKeys()` returns after `INSERT`.
- Types and columns returned.
- Whether it works with `executeBatch()`.
- Whether key order matches input order per **driver guarantees**—never assume without docs.
- Sequences/identities leaving gaps after rollbacks.

### Batch Update Counts

~~~java
int[] counts = preparedStatement.executeBatch();
~~~

Drivers can return:

- Updated row counts per statement.
- `Statement.SUCCESS_NO_INFO` when execution succeeded without a known count.
- `Statement.EXECUTE_FAILED` in some continue-on-error drivers.

On failure, `BatchUpdateException.getUpdateCounts()` may cover entries before the error or more entries if the driver continued. **Never assume H2's batch counts match pgJDBC or MySQL drivers.** When business logic requires an atomic batch, run inside a transaction, check counts, and roll back whenever postconditions fail.

### `DatabaseMetaData` and `ResultSetMetaData`

Two drivers can report differently on:

- `supportsBatchUpdates()`, `supportsSavepoints()`.
- `supportsResultSetType(TYPE_SCROLL_SENSITIVE)` and updatability.
- `getMaxColumnsInTable()`, `getMaxStatementLength()`; many methods return `0` for unlimited or unknown.
- `getColumns()`: `DATA_TYPE`, `TYPE_NAME`, `COLUMN_SIZE`, `DECIMAL_DIGITS`, and nullability.
- `ResultSetMetaData.getColumnTypeName()` for vendor-specific types.

When applications inspect metadata to generate schemas, serialize fields, or toggle features, test on the target driver. H2 metadata is not a snapshot of PostgreSQL's capabilities.

## 9. Performance, Networking, and Connection Environments

An embedded DB runs in-process, quite unlike a networked DB server:

| Factor | Embedded DB | Target DB Server |
| --- | --- | --- |
| Network round trips | Minimal / no TCP | Latency, TLS, and network faults |
| Connection pooling | Often unnecessary in small tests | Critical for concurrency and session limits |
| Query planner | Own optimizer, tiny datasets | Real statistics, indexes, and query plans |
| Batch throughput | Rarely reflects real load | Driver rewrites, wire protocol, and network matter |
| Fetch / streaming | In-process memory | Server cursors, packets, sockets, buffers |
| Timeouts / cancel | Hard to simulate wire faults | `setQueryTimeout`, cancel, and network timeout need testing |
| Deadlocks / load | Hard to reproduce production contention | Needs realistic workload testing |
| Privileges | Tests often run as admin | Production runs least-privilege roles |

**Microbenchmarks on H2 tell you nothing about PostgreSQL performance.** Slow production queries come from indexes, join order, table statistics, table sizes, plans, lock waits, networking, or server settings—not H2's speed.

Maintain separate tests for:

- Latency at large row counts.
- N+1 queries and round-trip counts.
- Keyset vs. offset pagination and deterministic ordering.
- Batch sizes, memory, and payload limits.
- Fetch size and BLOB/CLOB streaming.
- Query timeouts, `Statement.cancel()`, and disconnects.
- Connection pool exhaustion, leaks, and resource closing.

Use representative datasets, measurements, and bounded execution rather than bloating fast unit suites into unstable benchmarks.

## 10. Choosing the Right Test Layer

A practical strategy uses **multiple layers**, each optimized for a specific risk:

~~~mermaid
flowchart TD
    U["Unit tests: no DB needed<br/>logic, mapping, validation"] --> E["Embedded JDBC tests<br/>portable CRUD, fast feedback loop"]
    E --> T["Target DB integration tests<br/>SQL dialect, driver, migrations, transactions"]
    T --> S["Staging / performance / resilience<br/>load, network, pooling, failover"]
~~~

| Layer | Speed | What It Proves | Examples |
| --- | --- | --- | --- |
| Unit, no DB | Fastest | Calculations, mapping, query selection, validation | Filter builders, DTO mappers |
| Embedded DB | Fast, easy isolation | JDBC resource handling and SQL **supported by embedded DB** | Simple CRUD, null mapping |
| Target DB in container/temp instance | Slower, closer to reality | Dialect, driver, schema, constraints, isolation | Migrations, generated keys, rollbacks |
| Production-like staging | Resource-heavy, operational | Network, pooling, config, realistic data/load, roles | Concurrency, performance, recovery |

**Not every test has to run at all four layers.** Yet any behavior relying on PostgreSQL mechanics must have **real PostgreSQL tests** covering it.

### Priority Matrix

| Capability | Embedded Test | Target DB Test | Notes |
| --- | --- | --- | --- |
| Pure Java mapping / validation | No DB needed | Not required for every case | Fast unit tests |
| Simple portable SQL | Useful | Add smoke/contract tests | Verifies real syntax and schema |
| Migrations, DDL, extensions | Partial only | **Required** | Do not emulate with another schema |
| Critical Unique / FK / CHECK | Useful | **Required** | Data invariants |
| Generated keys / UUID / JSON / arrays | Smoke only | **Required** | Driver and type mapping |
| Batch / LOB / streaming | Basic operations | **Required** for real features | Buffering and driver support |
| Transactions / deadlocks / isolation | Insufficient | **Required** | Engine locking differs |
| RLS / roles / privileges | Rarely equivalent | **Required** | Test under runtime role |
| Query plans / performance | Non-representative | **Required** in proper environment | Data, indexes, config |
| Network failures / cancellation | Very limited | **Required** for resilience | Needs controlled fault tests |

"Required" here means **required to prove that capability on the target DBMS**, not that every single test must re-run on every commit.

## 11. Designing Shared JDBC Contract Tests

A **contract test** runs the exact same preconditions and postconditions across multiple environments. Some verify universal contracts like rollback and unique constraints; others are **DBMS-specific**.

Prepare an illustrative table created by migrations or test fixtures:

~~~sql
CREATE TABLE jdbc_contract_records (
    id BIGINT PRIMARY KEY,
    external_key VARCHAR(80) NOT NULL UNIQUE,
    amount DECIMAL(18, 2) NOT NULL,
    status VARCHAR(20) NOT NULL
);
~~~

This table intentionally uses **common SQL intersection** between H2 and PostgreSQL to illustrate a contract test. In real apps, run production migrations on the target DB and never weaken target schemas just to appease H2.

### Contract to Prove

Assume the test database **already has the table and lacks the fixture IDs**.

1. Start a manual transaction.
2. Insert row `id = 900001`, `external_key = "contract-rollback"`.
3. Insert another row `id = 900002` with **the same external key**.
4. The second statement must be rejected by the DBMS due to `UNIQUE`.
5. Call `rollback()` on the entire transaction.
6. Use a fresh connection to confirm **neither ID exists**.

This test does not require identical `SQLException` subclasses or SQLStates between H2 and PostgreSQL. It checks the **rollback + unique invariant**.

### JUnit Jupiter (JUnit 5) Code Using `DataSource`

~~~java
import static org.junit.jupiter.api.Assertions.*;

import javax.sql.DataSource;
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;

public final class JdbcContractAssertions {
    private JdbcContractAssertions() {}

    /**
     * Requires table jdbc_contract_records to exist
     * and both fixture IDs to be absent.
     */
    public static void verifyUniqueConstraintAndRollback(
            DataSource dataSource
    ) throws SQLException {

        try (Connection conn = dataSource.getConnection()) {
            conn.setAutoCommit(false);
            try {
                insert(conn, 900001L, "contract-rollback");
                assertThrows(SQLException.class, () ->
                    insert(conn, 900002L, "contract-rollback"));
            } finally {
                // Even if assertions fail, clean up the transaction.
                conn.rollback();
            }
        }

        // Another connection proves no rows were committed.
        try (Connection verify = dataSource.getConnection();
             PreparedStatement ps = verify.prepareStatement(
                 "SELECT COUNT(*) FROM jdbc_contract_records "
                 + "WHERE id IN (?, ?)")) {

            ps.setLong(1, 900001L);
            ps.setLong(2, 900002L);

            try (ResultSet rs = ps.executeQuery()) {
                assertTrue(rs.next());
                assertEquals(0L, rs.getLong(1),
                    "Both rows must be rolled back");
            }
        }
    }

    private static void insert(
            Connection conn, long id, String key
    ) throws SQLException {
        String sql = """
            INSERT INTO jdbc_contract_records
                (id, external_key, amount, status)
            VALUES (?, ?, ?, ?)
            """;

        try (PreparedStatement ps = conn.prepareStatement(sql)) {
            ps.setLong(1, id);
            ps.setString(2, key);
            ps.setBigDecimal(3, new BigDecimal("123.45"));
            ps.setString(4, "DRAFT");

            assertEquals(1, ps.executeUpdate());
        }
    }
}
~~~

**Limitations of this example:**

- The table must pre-exist with isolated fixtures. Never run concurrent tests on the same table/IDs without separate namespaces or cleanup.
- DDL creating the table executes **before the transaction under test**; never put table creation/dropping inside the rollback probe itself, avoiding misleading implicit commits.
- This test shares **intent and postconditions**, without proving identical SQLState, lock waits, generated keys, or all DBMS constraints.
- `assertThrows(SQLException.class, ...)` accepts driver subclasses such as `SQLIntegrityConstraintViolationException`. To classify error codes, add **DBMS-specific** assertions.
- `conn.rollback()` in `finally` ends the transaction on assertion failures; in production systems protect rollback failures with `addSuppressed()` so the primary failure is never masked.
- This is a test-environment technical probe; never reuse these fixture IDs on real data.

## 12. Running the Contract Test on H2 for Fast Feedback

Example with the H2 JDBC driver and JUnit 5 in **test dependencies**:

~~~java
import org.h2.jdbcx.JdbcDataSource;
import org.junit.jupiter.api.Test;

import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.Statement;
import java.util.UUID;

class H2JdbcContractTest {
    @Test
    void uniqueRollbackContract() throws Exception {
        JdbcDataSource dataSource = new JdbcDataSource();

        // Isolated DB name per test.
        String name = "contract_"
            + UUID.randomUUID().toString().replace("-", "");

        dataSource.setURL(
            "jdbc:h2:mem:" + name + ";DB_CLOSE_DELAY=-1"
        );
        dataSource.setUser("sa");
        dataSource.setPassword("");

        createPortableFixture(dataSource);

        JdbcContractAssertions
            .verifyUniqueConstraintAndRollback(dataSource);
    }

    static void createPortableFixture(DataSource dataSource)
            throws Exception {
        try (Connection conn = dataSource.getConnection();
             Statement st = conn.createStatement()) {
            st.execute("""
                CREATE TABLE jdbc_contract_records (
                    id BIGINT PRIMARY KEY,
                    external_key VARCHAR(80) NOT NULL UNIQUE,
                    amount DECIMAL(18, 2) NOT NULL,
                    status VARCHAR(20) NOT NULL
                )
                """);
        }
    }
}
~~~

**`DB_CLOSE_DELAY=-1`** keeps the H2 in-memory database alive after the last connection closes within the JVM process so multiple test connections can connect. Giving each test a unique DB name prevents collisions. In real setups, manage lifecycles and reclaim resources appropriately.

Passing here proves the contract **on H2 only**. To prove it on PostgreSQL, run the exact same contract against the PostgreSQL driver.

## 13. Running the Same Contract on PostgreSQL via Testcontainers

**Testcontainers** is one way to launch a target DBMS inside a container for integration testing. It is an **external library outside the JDK**, not part of standard JDBC; configure JUnit 5, Testcontainers, and driver dependencies alongside a working container runtime (e.g., Docker or a compatible engine).

Example:

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.postgresql.ds.PGSimpleDataSource;

class PostgreSqlJdbcContractIT {
    @Test
    void uniqueRollbackContract() throws Exception {
        try (PostgreSQLContainer<?> pg =
                 new PostgreSQLContainer<>("postgres:16-alpine")) {
            pg.start();

            PGSimpleDataSource dataSource =
                new PGSimpleDataSource();
            dataSource.setServerNames(
                new String[] {pg.getHost()});
            dataSource.setPortNumbers(
                new int[] {pg.getMappedPort(5432)});
            dataSource.setDatabaseName(pg.getDatabaseName());
            dataSource.setUser(pg.getUsername());
            dataSource.setPassword(pg.getPassword());

            // In this compact example, share the fixture DDL.
            // Real projects must run production migrations.
            H2JdbcContractTest.createPortableFixture(
                dataSource);

            JdbcContractAssertions
                .verifyUniqueConstraintAndRollback(dataSource);
        }
    }
}
~~~

This illustrates running **the same `DataSource` contract** across different drivers/engines. In real projects, do not place shared fixture helpers inside a class named `H2JdbcContractTest`; extract them into a dedicated test-utilities module. For brevity, the snippet calls the public static method from Section 12.

### What Must Be Configured Correctly

- Pick a PostgreSQL image with **the same major version** as production when accuracy matters; `postgres:16-alpine` is merely an example, not an assumption that production runs 16.
- Use the JDBC driver version tested with your application.
- Apply **real migrations**, schemas, extensions, collations, and time zones.
- Configure a least-privilege runtime DB role when testing permissions/RLS.
- Never run tests executing `CREATE TABLE`, `DELETE`, or rollbacks on production databases.
- Bound container startup times, concurrent container counts, and CI resource usage.
- Suites testing networking, TLS, proxies, or failover may still need dedicated staging environments; local containers do not replicate all infrastructure traits.

**Compilation note:** Testcontainers code requires matching API versions and dependencies. The lesson focuses on testing patterns; adapt module names, container initialization, and library versions to your project.

### Testcontainers Is Not Mandatory

If CI already provisions an isolated PostgreSQL instance per test run, point `DataSource` at that temporary test DB. What is mandatory is **matching the target engine/driver/behavior closely enough**, not a specific container tool.

## 14. Additional Integration Tests Required on the Target DBMS

A shared contract test covers only part of the picture. When PostgreSQL is the target DB, add these focused tests:

### 14.1. Transaction Marked Aborted After Constraint Violation

~~~java
try (Connection conn = dataSource.getConnection()) {
    conn.setAutoCommit(false);
    try {
        // Intentionally trigger UNIQUE error on an isolated fixture table.
        // Observe initial SQLState and the error on a follow-up SELECT.
    } finally {
        conn.rollback();
    }
}
~~~

When PostgreSQL throws a class `23` SQLState (such as `23505` for unique violations), the transaction typically cannot proceed normally and follow-up SQL returns `25P02` until rolled back. Test this on the target DB rather than forcing H2 to mimic it accurately.

### 14.2. Deadlocks and Transaction Retries

Open two connections, lock two rows in opposite order coordinated via a barrier, and apply safe timeouts. Verify the DBMS reports deadlock, aborts one victim, and the app **retries the entire transaction** rather than just the final SQL statement.

Note: never write deadlock tests without deadlines. If one thread exits early, clean up and release locks for the other thread.

### 14.3. Transaction Isolation and Write Skew

For an invariant like "at least one doctor must remain on call," test two `SERIALIZABLE` transactions reading before updating separate rows. On PostgreSQL, serialization failure `40001` can trigger; verify the app retries the entire business unit. On H2, do not expect the same schedule to emit the identical error.

### 14.4. Generated Keys and Batches

Test generated-key counts and order from the real driver, `SUCCESS_NO_INFO`, `BatchUpdateException`, post-error transaction state, and rollback logic.

### 14.5. Character Encoding, Time Zones, and Binary Streaming

Use Unicode fixtures, column-boundary strings, time-zoned timestamps, precision/scale-edge `BigDecimal`s, and BLOB payloads large enough to exercise driver streaming.

### 14.6. Connection Pools and Timeouts

Verify connection return after errors, `autoCommit`/isolation/read-only state resets, whether query timeouts and cancellation break connections, and absence of resource leaks.

These deep checks **should not run unconditionally in a two-second unit suite**; place them in an integration suite or CI job with explicit environment conditions and resource budgets.

## 15. Never Let Test Fixtures Diverge from Production

One major cause of "green in tests, red in production" is **oversimplified test schemas and configurations**.

Checklist before trusting integration tests:

| Component | How Should It Match or Be Controlled? |
| --- | --- |
| DBMS engine | Exact PostgreSQL/MySQL/... product targeted |
| Server version | Same major version, watching minor changes when relevant |
| JDBC driver | Exact version or supported version range |
| Migrations | Same migration files in exact order |
| Extensions/functions | Installed and configured identically to target |
| Character set / collation | Exact language, sorting, and comparison rules |
| Time zone / session settings | Set deliberately, independent of developer machines |
| Isolation / autoCommit | Matches real pool/service configuration |
| Database role | Least-privilege runtime role instead of superuser only |
| Indexes / statistics | Real indexes and representative data for query plans |
| Storage engine | Crucial on multi-engine DBMSs (e.g., MySQL) |
| Connection pool | Realistic sizing, retries, timeouts, and state resets |
| Concurrency | Two or more connections available to create real contention |
| Network | Dedicated test proxy/env when testing timeouts, TLS, or failover |
| Data | Includes NULLs, duplicates, Unicode, boundary values, and large payloads |

Every configuration detail need not be byte-identical in every test; you simply must know **where differences exist** and whether they invalidate conclusions.

### Fresh Migrations vs. Upgrade Migrations

Tests that only run `CREATE TABLE` on an empty database can miss data-conversion errors during real schema upgrades:

~~~text
Schema V1 + legacy data
    → Migration V2
    → Backfill / alter constraints
    → Schema V3
~~~

Include tests starting from supported legacy schemas and data, running migrations just as deployment does, and verifying rows and constraints afterward.

## 16. Designing Stable, Independent, CI-Friendly Tests

### 16.1. Each Test Owns Its Own Data

Avoid sharing one table and fixture IDs across parallel tests. Options:

- A dedicated database/schema/container per test suite.
- Rows keyed by `run_id` or unique fixture IDs with controlled cleanup.
- End-of-test transaction rollback when tests **do not observe from another connection** and the DBMS permits it.
- Recreating schemas when testing migrations.

Never assume wrapping every test in a framework rollback transaction is always enough: if application code opens separate connections, commits itself, or runs async tasks, those mutations escape the test transaction.

### 16.2. Assert Postconditions, Not Just Exceptions

For example, a rollback test must verify **post-rollback data**; an optimistic-locking test must verify affected row counts and preserved values; a failed-batch test must confirm all uncommitted changes vanished.

### 16.3. Avoid Order Dependencies

Every test must seed and clean up independently; a test must never pass only because an earlier test created tables or rows.

### 16.4. Never Use `Thread.sleep()` as Proof of Concurrency

For deadlocks, lock waits, and serialization, use `CountDownLatch`, `CyclicBarrier`, or equivalent synchronizers paired with **timeouts and cleanup**. Server session observation may also be needed to verify real lock waits.

### 16.5. Do Not Guess Error Codes From Another DBMS

For example:

| DBMS | Common Code | Do Not Assume |
| --- | --- | --- |
| PostgreSQL | `23505` for unique violation | H2 always returns the exact same code |
| PostgreSQL | `40P01` for deadlock | Every DBMS uses this code |
| PostgreSQL | `40001` for serialization failure | Every `40001` across all drivers has the identical cause |
| MySQL/InnoDB | Vendor code `1213` commonly relates to deadlock | SQLState alone suffices for detailed classification |
| MySQL/InnoDB | Vendor code `1205` commonly means lock wait timeout | Lock timeout and deadlock are identical |
| PostgreSQL | `25P02` when transaction is aborted | Embedded DBs necessarily share this state |

When writing retry logic keyed on SQLState or vendor codes, test directly against the **target driver and DBMS**, and handle uncertain commit outcomes separately.

## 17. Integrating Tests into the Pipeline

A pragmatic pipeline structure:

~~~mermaid
flowchart TD
    A["Every commit/PR"] --> B["Unit tests"]
    B --> C["Embedded JDBC smoke tests"]
    C --> D["Target DB integration: migrations + contract"]
    D --> E{"All PASS?"}
    E -- "No" --> F["Block merge/deploy"]
    E -- "Yes" --> G["Build artifact"]
    G --> H["Staging: concurrency/load/resilience"]
    H --> I{"Meets SLO / permissions / data?"}
    I -- "No" --> F
    I -- "Yes" --> J["Eligible for next release step"]
~~~

Scheduling and scope depend on the team:

- **Frequent PR checks:** unit + embedded smoke + a focused, critical integration suite on the target DB.
- **Nightly / release:** full integration across isolation levels, batching, upgrade migrations, time zones/encodings, and concurrency.
- **Pre-production:** performance, failover, network timeouts, connection pooling, security roles, and representative datasets.

If a pipeline lacks a container runtime or DB provisioning privileges, never silently skip all integration tests and report "all passed." Report clearly **which groups were skipped** and the resulting coverage gap.

## 18. Analyzing a Bug That Slipped from H2 into PostgreSQL

Consider a service following these steps:

1. Enable `autoCommit = false`.
2. Insert record A.
3. Insert record B with a duplicate key, catching `SQLException`.
4. Ignore the error because B is "optional."
5. Run `UPDATE` on record A.
6. Call `commit()`.

On a particular embedded DB, tests may see step 5 succeed. On PostgreSQL, after the constraint error in step 3, the transaction becomes **aborted**; step 5 fails with `25P02`.

**The bug is not in JDBC syntax**, but in a wrong assumption about transaction state.

Fixes:

- If B's failure cannot be ignored: **roll back the entire transaction** and report a business failure.
- If B is genuinely optional: set a `Savepoint` **before** statement B, roll back to the savepoint when the expected error occurs, and continue if the DBMS supports it and transaction state remains valid.
- If SQL can express "skip duplicates" directly (e.g., PostgreSQL `ON CONFLICT DO NOTHING`), implement per dialect and check affected rows.
- Test both success and constraint-failure paths on **real PostgreSQL**.

Merely switching H2's URL to `MODE=PostgreSQL` **does not prove** this error path matches pgJDBC.

## 19. Common Misconceptions

| Misconception | Why It Is False | Better Approach |
| --- | --- | --- |
| "JDBC is standard, so SQL behaves identically everywhere" | JDBC standardizes APIs, not SQL dialects or engines | Test on the target DBMS |
| "H2 PostgreSQL mode equals PostgreSQL" | Only emulates partial syntax and behavior | Never skip PG integration tests |
| "Embedded DB tests alone suffice because they are fast" | Misses drivers, transactions, and migrations | Use layered testing |
| "Passing rollback tests cover all transaction logic" | May miss post-SQL-error transaction state | Assert post-error state and data |
| "Having `FOREIGN KEY` in DDL means it's enforced" | Config or storage engine may differ | Verify constraints are active |
| "`SQLState` must match across every driver" | Vendors and mappings vary | Test error classification on target driver |
| "Batch success means the batch committed" | `executeBatch` and `commit` are distinct | Manage transactions and inspect counts |
| "`getGeneratedKeys` always matches batch input order" | Depends on driver and SQL | Verify or build safe ID mapping |
| "ASCII test strings suffice for Unicode" | Byte lengths, collations, and multi-byte chars differ | Include Unicode and boundary fixtures |
| "Testing time zones in one JVM is enough" | Server and session time zones differ | Round-trip test on target DB |
| "Running tests as root/admin resembles production" | Hides privilege and RLS errors | Run with runtime roles |
| "Fast H2 queries mean PG will be fast" | Planners, indexes, networking, and data sizes differ | Benchmark and `EXPLAIN` on PG |
| "`@Transactional` in tests rolls back everything" | Code may open separate connections and commit | Isolate DBs and assert postconditions |
| "No Docker means skip target DB tests" | Eliminates compatibility proof | Use a dedicated test DB or report the gap explicitly |
| "Passing on target DB equals 100% production parity" | Configs, load, and network still differ | Maintain staging/performance/resilience tests |

## 20. Self-Check Scenarios

**Scenario A.** A repository uses PostgreSQL `ON CONFLICT DO UPDATE`, yet tests use H2 with a differently worded `MERGE` statement. Do green tests prove the production query works?

**Answer:** No. The two SQL queries differ and can have different concurrency semantics. Test the exact PostgreSQL query with pgJDBC.

**Scenario B.** H2 `MODE=PostgreSQL` passes all migrations and CRUD tests. Can you delete all PostgreSQL integration tests?

**Answer:** No. That mode does not faithfully simulate PostgreSQL's driver, MVCC, locking, isolation, extensions, optimizer, or transaction state rules.

**Scenario C.** A test inserts an invalid foreign key and succeeds on SQLite. Does that prove the schema lacks the FK?

**Answer:** Not yet. Check the connection's `PRAGMA foreign_keys` setting and engine/version before drawing conclusions from DDL alone.

**Scenario D.** An H2 test keeps executing `SELECT` after a duplicate-key `INSERT`, while PostgreSQL returns `25P02`. Which DB should the code adapt to?

**Answer:** Fix transaction handling for PostgreSQL, the target DB—full rollback or savepoint per business rules. Never assume production behaves like H2.

**Scenario E.** An SQL test passes on H2 yet returns wrong sort order in production due to collation. What must be added?

**Answer:** Test sorting, Unicode, and case/diacritics on the target DB with real collations/session settings, and write explicit `ORDER BY` clauses with tie-breakers when needed.

**Scenario F.** An app calls `getGeneratedKeys()` after a batch insert. H2 returns keys in order, whereas the target driver might not. Should you rely on H2's ordering?

**Answer:** No. Test the target driver/DBMS and use resilient ID-mapping strategies whenever ordering is not guaranteed.

**Scenario G.** A test asserts an exception is thrown on rollback failure, and nothing else. Is that enough?

**Answer:** No. Open another connection to verify pre-error writes vanished or source state remained intact.

**Scenario H.** CI runs all unit and H2 tests, yet the PostgreSQL container fails to boot. Can it report "JDBC integration PASS"?

**Answer:** No. Mark the PostgreSQL suite failed or skipped per policy and explicitly report that target-DBMS compatibility remains unverified.

**Scenario I.** Production runs PostgreSQL 16 with extensions and RLS; CI runs a newer PostgreSQL as superuser. How trustworthy are the tests?

**Answer:** Useful yet incomplete: versions, extensions, runtime roles, and policies differ. Align major versions, migrations/extensions, and runtime roles with production.

**Scenario J.** An embedded DB flies through one million rows; can you use its timings to tune fetch size and pool size for PostgreSQL?

**Answer:** Not directly. Networked DB servers have different wire protocols, planners, server cursors/buffering, and connection limits. Benchmark in a representative environment.

**Scenario K.** Fresh schema creation works, yet migrating production schemas loses legacy data. Which test type catches this?

**Answer:** Upgrade-migration tests seeded with legacy schemas and data, running real migrations and verifying post-upgrade rows and constraints on the target DBMS.

**Scenario L.** A service uses `PreparedStatement` with portable SQL. Must every single test run against the target DB on every commit?

**Answer:** Not necessarily every test. Use unit and embedded tests for fast feedback, paired with target-DBMS contract/integration tests covering engine/driver-dependent behaviors scheduled according to risk.

## Key Takeaways

- **Embedded databases offer fast feedback, not faithful clones of target DBMSs.** A shared JDBC API does not erase differences across drivers, dialects, schemas, transactions, and optimizers.
- **Test in layers:** unit tests for logic, embedded tests for fast portable CRUD smoke checks, target-DB integration tests for SQL/driver/migrations/constraints/transactions, and staging for load, networking, and security.
- **H2 `MODE=PostgreSQL` does not replace PostgreSQL.** Dialect features and concurrent conflicts must be verified on the real DBMS.
- **Contract tests must verify postconditions**—for example, after a `UNIQUE` error and `rollback()`, a separate connection must observe zero leftover rows.
- **Test on the exact driver/DBMS versions using real migrations, charsets, time zones, roles, and isolation settings.** Never invent a simplified schema and claim production is proven.
- **Include boundary and failure fixtures:** NULLs, Unicode, precision/scale, generated keys, batch failures, deadlocks, serialization failures, connection drops, and uncertain commits.
- **Claim only what actually executed.** If target-DBMS tests were skipped or lacked an environment, report the gap explicitly instead of marking compatibility verified.
