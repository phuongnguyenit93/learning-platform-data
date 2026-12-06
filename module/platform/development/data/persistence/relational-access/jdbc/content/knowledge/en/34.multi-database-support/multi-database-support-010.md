# Running Contract Tests Before Switching Database Platforms in JDBC

In the **Multi-Database Support** chapter, a key benefit of JDBC is letting Java applications access multiple relational DBMSs through shared interfaces like `DataSource`, `Connection`, `PreparedStatement`, and `ResultSet`. However, **compiling cleanly against JDBC APIs does not guarantee identical behavior across databases and drivers**. A query working on PostgreSQL may need different syntax on MySQL or SQL Server; even when SQL succeeds, behavior around `NULL`, `DECIMAL` precision, Unicode, generated keys, transactions, and affected row counts may still diverge.

Suppose a team plans to migrate from PostgreSQL to MySQL. They update the JDBC URL, driver, and SQL statements using `RETURNING`. Basic CRUD checks pass, yet after deployment they discover emails are compared case-insensitively under the new collation; `TIMESTAMP` values shifted because of time zones; a duplicate-key `INSERT` is misclassified as a system failure; or a two-table write job commits halfway due to engine/transaction differences. The problem is that tests checked whether SQL *ran*, not whether it upheld the **business and data contract**.

**Contract testing** means defining upfront what repositories must guarantee and running the exact same assertion suite against every planned **DB + JDBC driver + schema + transaction/pool** target. This lesson walks through turning requirements into testable contracts, isolating per-DBMS differences, writing JUnit 5 tests on standard JDBC, structuring CI matrices, and setting explicit release gates before cutting over databases.

## 1. What must remain invariant is behavior, not the driver name

A "database platform" includes many layers that influence outcomes:

```text
                       Business Contract
                 (data, CRUD, transactions)
                                |
                         Repository/DAO
                                |
                    SQL + JDBC Type Mapping
                                |
                   DataSource / JDBC Driver
                                |
           Database engine + version + schema + collation
                                |
                  Session config, time zone,
                  isolation, privileges, pooling
```

JDBC standardizes **how APIs are invoked**, while the DB and driver still govern key details:

| Area | Questions to Verify Before Switching DBs |
| --- | --- |
| SQL dialect | Do `LIMIT`, `OFFSET/FETCH`, `RETURNING`, UPSERT, type names, and date functions work? |
| Data types | How are `UUID`, `JSON`, `BOOLEAN`, `BLOB/CLOB`, and `NUMERIC` bound and read? |
| NULL / strings | Can `NULL` be confused with `0`/`""`? How are empty strings and collations handled? |
| Numbers and time | Are precision/scale, rounding, micro/nanoseconds, time zones, and DST preserved? |
| Constraints | Do `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` enforce the intended scope? |
| Transactions | How do rollback, autocommit, isolation, savepoints, and mid-tx errors behave? |
| Concurrency | Do optimistic locking, affected-row counts, deadlocks, and retries keep data consistent? |
| JDBC driver | Are `getGeneratedKeys`, `setObject`, `getObject(..., Class)`, fetch/batch, and metadata supported? |
| Operations | Are connection pools, session limits, privileges, TLS, SQLState, and monitoring compatible? |

Therefore, a contract suite aims for **one consistent set of business expectations across platforms**, rather than forcing every SQL statement, schema, and type name to be character-identical.

## 2. Turning business requirements into assertable invariants

Before migrating DBs, document what a repository must guarantee. For example, for `CustomerRepository`:

| Contract ID | Required Invariant | Reliable Assertion |
| --- | --- | --- |
| C01 – Identity | Creating a customer returns an ID usable to read it back | `getGeneratedKeys()` yields an ID; `SELECT` by ID returns the exact row |
| C02 – Tenant | `external_code` is unique within a single tenant | Duplicate tenant/code is rejected by DB; two tenants may share the same code |
| C03 – Unicode | Vietnamese names and emojis survive under chosen normalization | Compare exact character content after round-trip |
| C04 – NULL | SQL `NULL` note differs from an empty string | `getString` returns `null` and `""` in two distinct cases |
| C05 – Decimal | Monetary amounts stay accurate at scale 4 | `BigDecimal.compareTo(...) == 0`; check scale per contract |
| C06 – Time | Business wall-clock timestamps in time-zone-less columns keep fields to microseconds | Compare `LocalDateTime` after reading back |
| C07 – Version | Updating with a stale version never overwrites | First update = 1, stale version = 0; latest value stays intact |
| C08 – Atomicity | Changes in an uncommitted transaction must roll back | Querying after rollback finds no inserted row |
| C09 – Pagination | Consecutive pages over static data never duplicate or skip rows | `ORDER BY` has a unique tie-breaker; check complete ID set |
| C10 – Error contract | Unique violations are classified accurately | Adapter returns `DUPLICATE_KEY` without conflating FK/CHECK/timeouts |

Not every project needs all of these invariants; select those matching active features. If your system relies on JSONB, arrays, stored procedures, or multi-table optimistic locking, add dedicated tests for them before migrating.

**Distinguish two categories of requirements:**

- **Mandatory invariants:** e.g., money never loses precision, cross-tenant data is never exposed, transactions remain atomic. Never waive these just because a new DB works differently.
- **Controlled acceptable differences:** e.g., different native error messages, index-name length limits, non-consecutive auto-generated IDs, or `OffsetDateTime` reading back with a normalized offset representing the same `Instant`. Assert the semantics you must preserve rather than incidental details.

A test that "runs without throwing an exception" never substitutes for asserting correctness.

## 3. Classifying compatibility issues before writing adapters

Three common categories of change arise:

1. **Same JDBC API, different SQL syntax:** PostgreSQL `INSERT ... RETURNING id` vs. `Statement.RETURN_GENERATED_KEYS`; `LIMIT ?` vs. `OFFSET ... FETCH`.
2. **Same JDBC API, different type mapping:** PostgreSQL `uuid`/`jsonb`, MySQL `JSON`, SQL Server `uniqueidentifier`; `setObject` may need different bindings.
3. **Different DB semantics:** string collation, `NULL` rules, time-zone storage, transaction isolation, numeric precision, locking, and affected row counts.

The third category is far riskier than syntax differences because SQL can execute **successfully yet violate business logic**. Only a contract matrix featuring boundary inputs and concurrency probes uncovers these bugs early.

### Decision table for each discrepancy

| Situation | Preferred Action |
| --- | --- |
| Identical semantics, different SQL dialect | Separate SQL per DB or put behind a tiny adapter |
| Driver lacks support for an overload | Use a **tested** alternative API; never cast blindly |
| Different collation when domain needs exact match | Enforce explicit collation/normalization or update schema constraints |
| Target DB cannot uphold a critical invariant | **Block cutover**; never mark the test "skipped" to pass |
| Business accepts the difference | Document contract version, impact, and sign-off |

In multi-DB systems, avoid building a massive abstraction layer trying to hide every difference. Start with clear contracts and minimal adapters for syntax/types JDBC does not standardize, expanding only with evidence.

## 4. Two schemas with different syntax but the same data contract

To test `contract_customer` on PostgreSQL and MySQL, preserve shared invariants:

- `id` is DB-generated and serves as primary key.
- `(tenant_id, external_code)` is unique.
- `display_name` supports Unicode; `note` allows SQL `NULL`.
- `amount` is an 18-digit decimal with 4 fractional digits.
- `occurred_at` is **wall-clock time**, not directly representing a UTC instant.
- `version` starts at 0 and increments on every valid update.

### PostgreSQL: illustrative DDL

```sql
-- Run via migration identity on a test database, never production.
CREATE TABLE contract_customer (
    id            BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id     BIGINT NOT NULL,
    external_code VARCHAR(80) NOT NULL,
    display_name  VARCHAR(200) NOT NULL,
    amount        NUMERIC(18,4) NOT NULL,
    note          VARCHAR(200),
    occurred_at   TIMESTAMP(6) WITHOUT TIME ZONE NOT NULL,
    version       BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_contract_customer_tenant_code
        UNIQUE (tenant_id, external_code)
);
```

### MySQL: illustrative DDL

```sql
-- Run via migration identity on a MySQL test database.
CREATE TABLE contract_customer (
    id            BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    tenant_id     BIGINT NOT NULL,
    external_code VARCHAR(80) NOT NULL,
    display_name  VARCHAR(200) NOT NULL,
    amount        DECIMAL(18,4) NOT NULL,
    note          VARCHAR(200) NULL,
    occurred_at   DATETIME(6) NOT NULL,
    version       BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_contract_customer_tenant_code
        UNIQUE (tenant_id, external_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
```

These are **two separate DDLs**, not two scripts with guaranteed identical semantics. In MySQL, default collations may ignore case or accents depending on version and settings; PostgreSQL often uses different defaults. If `external_code` must be case-sensitive, specify an explicit collation or normalize before storing and **verify the unique constraint with case-sensitive tests**.

`NUMERIC(18,4)` and `DECIMAL(18,4)` target the same contract yet still need boundary-value tests; `TIMESTAMP(6) WITHOUT TIME ZONE` in PostgreSQL and `DATETIME(6)` in MySQL illustrate `LocalDateTime` without establishing an absolute time-zone contract. If the domain needs instants, design and test time-zone-aware storage per DB.

**Important:** execute DDL in setup/migration **before** running tests. Never let business tests run `CREATE TABLE` then `DROP TABLE` inside a transaction assuming every DBMS rolls back DDL alike; some engines implicitly commit DDL.

## 5. Running one test suite per DB without changing expected values by driver

Organization pattern:

```text
                       JdbcCustomerContractSuite
                       (Shared JUnit 5 assertions)
                           /              \
                          /                \
             PostgreSQL binding        MySQL binding
             PG DataSource             MySQL DataSource
             PG schema migration       MySQL schema migration
             PG classifier 23505       MySQL classifier 1062
                          \                /
                           \              /
                         PASS / FAIL outcome
                        for the same invariants
```

In JUnit, implement this via an **abstract test class** or `@ParameterizedTest`/`@TestFactory` parameterized by `DbTarget`. Here, the base class holds assertions while subclasses provide the test `DataSource` and unique-violation classifier.

### Minimal test suite interface

```java
import java.sql.SQLException;
import javax.sql.DataSource;

public abstract class JdbcCustomerContractSuite {
    // Each target supplies a DataSource with matching driver and runtime privileges.
    protected abstract DataSource dataSource();

    // Each target implements this using error codes verified on that DB/driver.
    protected abstract boolean isUniqueViolation(SQLException error);

    // Subsequent @Test methods are shared across all targets.
}
```

Tests run against a pre-created table with matching names/types and **never alter assertions merely because the driver differs**. Subclasses may override only approved setup/dialect hooks. If a target DB fails to uphold the contract, the test must FAIL or block migration—never silently skip it.

## 6. JUnit 5 example: round-tripping Unicode, NULL, DECIMAL, timestamps, and generated keys

The methods below **extend `JdbcCustomerContractSuite`** from Section 5 using standard JDBC and JUnit Jupiter; subclasses supply `dataSource()`. Each test borrows a connection, starts a transaction, and rolls back to avoid leaving fixture rows. Test databases must be isolated; if pooled, verify pools reset or evict tainted connections.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.sql.Types;
import java.time.LocalDateTime;
import java.util.UUID;
import org.junit.jupiter.api.Test;

// These methods live inside JdbcCustomerContractSuite.
protected long insertCustomer(
        Connection c, long tenant, String code, String name,
        BigDecimal amount, String note, LocalDateTime occurredAt)
        throws SQLException {
    String sql = """
            INSERT INTO contract_customer (
                tenant_id, external_code, display_name,
                amount, note, occurred_at, version
            ) VALUES (?, ?, ?, ?, ?, ?, 0)
            """;

    try (PreparedStatement ps = c.prepareStatement(
            sql, Statement.RETURN_GENERATED_KEYS)) {
        ps.setLong(1, tenant);
        ps.setString(2, code);
        ps.setString(3, name);
        ps.setBigDecimal(4, amount);
        if (note == null) {
            ps.setNull(5, Types.VARCHAR);
        } else {
            ps.setString(5, note);
        }
        ps.setObject(6, occurredAt);

        assertEquals(1, ps.executeUpdate());
        try (ResultSet keys = ps.getGeneratedKeys()) {
            assertTrue(keys.next(),
                    "Driver must return generated key for inserted row");
            long id = keys.getLong(1);
            assertFalse(keys.wasNull());
            return id;
        }
    }
}

@Test
void generatedKeyAndValueRoundTrip() throws SQLException {
    BigDecimal expectedAmount = new BigDecimal("123456.6700");
    String expectedName = "Hà Nội – Đà Nẵng 🌏 e\u0301";
    LocalDateTime expectedTime = LocalDateTime.of(
            2026, 11, 17, 9, 30, 15, 123_456_000);
    String code = "unicode-" + UUID.randomUUID();

    try (Connection c = dataSource().getConnection()) {
        c.setAutoCommit(false);
        try {
            long id = insertCustomer(
                    c, 7L, code, expectedName, expectedAmount,
                    null, expectedTime);

            String sql = """
                    SELECT tenant_id, external_code, display_name,
                           amount, note, occurred_at, version
                    FROM contract_customer
                    WHERE id = ?
                    """;
            try (PreparedStatement ps = c.prepareStatement(sql)) {
                ps.setLong(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    assertTrue(rs.next());
                    assertEquals(7L, rs.getLong("tenant_id"));
                    assertEquals(code, rs.getString("external_code"));
                    assertEquals(expectedName,
                            rs.getString("display_name"));

                    BigDecimal actual = rs.getBigDecimal("amount");
                    assertNotNull(actual);
                    assertEquals(0, expectedAmount.compareTo(actual));
                    assertEquals(4, actual.scale());

                    assertNull(rs.getString("note"));
                    assertEquals(expectedTime, rs.getObject(
                            "occurred_at", LocalDateTime.class));
                    assertEquals(0L, rs.getLong("version"));
                    assertFalse(rs.next());
                }
            }
        } finally {
            c.rollback(); // Leave no test data behind.
        }
    }
}
```

**Contract aspects verified:**

- `getGeneratedKeys()` returns a key for an `INSERT` requesting `Statement.RETURN_GENERATED_KEYS`; do not assert consecutive IDs, since sequences/identities can leave gaps after rollbacks or concurrent writes.
- Unicode is compared **verbatim**; if business rules require NFC normalization, apply it in the application and update the contract explicitly rather than silently normalizing inputs and outputs to mask bugs.
- `getBigDecimal` preserves both numerical value and scale 4 per schema. Never convert through `double`.
- SQL `NULL` in `note` reads back as Java `null`, **not** `""`. Add a separate test writing `note=""` to prove both states stay distinct on the target DB.
- `LocalDateTime` checks calendar fields without assuming a UTC instant. Nanoseconds in the example match microsecond column precision.

If `getGeneratedKeys()` or `getObject(..., LocalDateTime.class)` is unsupported by a driver, the test surfaces the compatibility failure. When a valid alternative exists, put it inside a verified adapter and re-run the contract; **never delete data assertions just to turn tests green**.

## 7. Testing unique constraints and optimistic locking on real DBs

### A test catching database duplicate-key errors

Never rely solely on a pre-`INSERT` `SELECT` to check uniqueness. Two concurrent transactions can both observe "not found" and both attempt to insert. Uniqueness invariants must be enforced by the DB.

Add to the same test class:

```java
@Test
void uniqueConstraintRejectsDuplicateWithinTenant() throws SQLException {
    String code = "dup-" + UUID.randomUUID();
    LocalDateTime time = LocalDateTime.of(2026, 11, 17, 8, 0);

    try (Connection c = dataSource().getConnection()) {
        c.setAutoCommit(false);
        try {
            insertCustomer(c, 8L, code, "First row",
                    new BigDecimal("1.0000"), null, time);

            SQLException failure = assertThrows(
                    SQLException.class,
                    () -> insertCustomer(c, 8L, code, "Second row",
                            new BigDecimal("2.0000"), null, time));
            assertTrue(isUniqueViolation(failure),
                    "Must classify unique violation accurately");

            // Do not run further SELECTs in the transaction after error.
            // PostgreSQL may mark the transaction aborted.
        } finally {
            c.rollback();
        }
    }
}
```

Note: this is a **negative** test; `assertThrows` confirms an error occurred, while `isUniqueViolation` confirms the **exact error category**. Add another test inserting the same `external_code` across two different tenants, and duplicate-`id` tests if the domain separates primary keys from business codes.

### Optimistic locking must prevent overwrites

With a `version` column, the update SQL increments `version` atomically:

```sql
UPDATE contract_customer
SET display_name = ?, version = version + 1
WHERE tenant_id = ? AND id = ? AND version = ?;
```

Test:

```java
@Test
void staleVersionMustNotOverwriteLatestValue() throws SQLException {
    String code = "stale-" + UUID.randomUUID();
    LocalDateTime time = LocalDateTime.of(2026, 11, 17, 8, 30);

    try (Connection c = dataSource().getConnection()) {
        c.setAutoCommit(false);
        try {
            long id = insertCustomer(c, 9L, code, "Original name",
                    new BigDecimal("1.0000"), "", time);
            String update = """
                    UPDATE contract_customer
                    SET display_name = ?, version = version + 1
                    WHERE tenant_id = ? AND id = ? AND version = ?
                    """;

            try (PreparedStatement ps = c.prepareStatement(update)) {
                ps.setString(1, "Updated by A");
                ps.setLong(2, 9L);
                ps.setLong(3, id);
                ps.setLong(4, 0L);
                assertEquals(1, ps.executeUpdate());

                ps.setString(1, "Updated by B");
                ps.setLong(4, 0L); // B still holds stale version.
                assertEquals(0, ps.executeUpdate());
            }

            try (PreparedStatement ps = c.prepareStatement(
                    "SELECT display_name, version "
                            + "FROM contract_customer WHERE id = ?")) {
                ps.setLong(1, id);
                try (ResultSet rs = ps.executeQuery()) {
                    assertTrue(rs.next());
                    assertEquals("Updated by A",
                            rs.getString("display_name"));
                    assertEquals(1L, rs.getLong("version"));
                }
            }
        } finally {
            c.rollback();
        }
    }
}
```

This tests the **version predicate**, not true concurrency across two simultaneous transactions. Before cutover, add a concurrency test using **two independent connections** coordinated via `CountDownLatch`/timeouts to verify the invariant under real locks and transaction isolation.

Never interpret every `executeUpdate()==0` as "record does not exist": with `WHERE version=?`, it can also mean the record was updated concurrently. In MySQL, settings controlling *matched rows* vs. *changed rows* affect `UPDATE`s that leave values unchanged; incrementing `version` avoids that ambiguity on successful updates.

## 8. Driver-specific error classifiers must not distort the contract

JDBC exposes `SQLException.getSQLState()` and `getErrorCode()`, though unique-violation codes differ across DBs. For instance, PostgreSQL uses SQLState `23505`, while MySQL commonly reports vendor error `1062` with SQLState `23000`.

```java
import java.sql.SQLException;

public final class UniqueErrorAdapters {
    private UniqueErrorAdapters() {}

    public static boolean postgres(SQLException error) {
        for (SQLException e = error; e != null;
             e = e.getNextException()) {
            if ("23505".equals(e.getSQLState())) {
                return true;
            }
        }
        return false;
    }

    public static boolean mysql(SQLException error) {
        for (SQLException e = error; e != null;
             e = e.getNextException()) {
            if ("23000".equals(e.getSQLState())
                    && e.getErrorCode() == 1062) {
                return true;
            }
        }
        return false;
    }
}
```

These methods are **illustrative adapters** and must be verified on your exact driver versions. Never branch business decisions on `error.getMessage().contains("duplicate")`, as messages change with driver versions and locales. Nor should you treat **every SQLState starting with 23** as a unique violation: `FOREIGN KEY`, `NOT NULL`, and `CHECK` also belong to integrity-constraint class `23`.

If a table has multiple unique constraints, detecting `23505` or `1062` is **insufficient** to know whether email or order code collided. When field-level errors are required, identify the constraint name from structured driver error info or a tested DB-specific strategy rather than guessing by parsing raw message text.

### Binding two target classes to the same suite

**Illustrative configuration**; `TestDataSources.postgres()` and `TestDataSources.mysql()` are project-written test factories providing configured `DataSource`s, not JDK APIs:

```java
public final class PostgresCustomerContractTest
        extends JdbcCustomerContractSuite {
    @Override
    protected DataSource dataSource() {
        return TestDataSources.postgres();
    }

    @Override
    protected boolean isUniqueViolation(SQLException error) {
        return UniqueErrorAdapters.postgres(error);
    }
}

public final class MySqlCustomerContractTest
        extends JdbcCustomerContractSuite {
    @Override
    protected DataSource dataSource() {
        return TestDataSources.mysql();
    }

    @Override
    protected boolean isUniqueViolation(SQLException error) {
        return UniqueErrorAdapters.mysql(error);
    }
}
```

In a real Java project, each `public` class belongs in its own file; they are grouped here for illustration. Factories must pull test credentials from secure config and restrict JDBC URLs to test databases, never production. Whether using JUnit `@Nested`, `@ParameterizedTest`, or Testcontainers, class layout may differ while **the assertion contract stays identical**.

## 9. Transactions: testing atomicity, rollback, and post-error state

Single-statement CRUD checks do not prove **two SQL operations commit or roll back together**. A frequent migration bug is using a non-transactional table engine or opening two separate connections, allowing an order to persist when stock deduction fails.

Minimum check:

```java
@Test
void rollbackMustUndoSuccessfulInsert() throws SQLException {
    String code = "rollback-" + UUID.randomUUID();
    LocalDateTime time = LocalDateTime.of(2026, 11, 17, 10, 0);

    try (Connection c = dataSource().getConnection()) {
        c.setAutoCommit(false);
        try {
            insertCustomer(c, 10L, code, "Uncommitted",
                    new BigDecimal("9.0000"), null, time);
        } finally {
            c.rollback();
        }
    }

    // Fresh connection: a rolled-back record must not exist.
    try (Connection c = dataSource().getConnection();
         PreparedStatement ps = c.prepareStatement(
                 "SELECT COUNT(*) FROM contract_customer "
                         + "WHERE tenant_id = ? AND external_code = ?")) {
        ps.setLong(1, 10L);
        ps.setString(2, code);
        try (ResultSet rs = ps.executeQuery()) {
            assertTrue(rs.next());
            assertEquals(0L, rs.getLong(1));
        }
    }
}
```

**Note:** the test above verifies rollback of one `INSERT`; a *multi-step atomicity* contract requires testing two or more SQL statements on the same `Connection` or transaction manager, failing the second step, and confirming **all** earlier changes rolled back.

Items to test or configure explicitly before cutover:

- Initial `autoCommit` state and `setAutoCommit(false)` behavior; never assume pool connection defaults.
- Isolation differences (`READ_COMMITTED`, `REPEATABLE_READ`, `SERIALIZABLE`), phantom/non-repeatable reads, and deadlocks per DB; verify the effective level applied by `setTransactionIsolation(...)`.
- Savepoint behavior (`setSavepoint`/`rollback(savepoint)`) if the system uses nested transactions.
- Post-`SQLException` state inside a transaction: PostgreSQL typically requires rollback after an SQL error, whereas other DBs may permit continuing under specific conditions.
- Ambiguous outcomes when disconnecting during `commit`; ensure idempotency so retries never duplicate records.
- Non-uniform DDL and migration atomicity across DBMSs; never assume rollback erases newly created tables or indexes everywhere.

When using Spring, also test `@Transactional`/`JdbcTemplate` against the real transaction manager and `DataSource`. Repositories must never call `commit()` or close framework-managed connections; **never rely on plain JDBC tests to prove Spring transaction configuration is right**.

## 10. SQL dialects, pagination, and specialized types: isolate differences, preserve outcomes

Repositories frequently contain non-portable SQL:

| Need | PostgreSQL | MySQL | Contract to Verify |
| --- | --- | --- | --- |
| Fetch a page | `LIMIT ? OFFSET ?` | `LIMIT ? OFFSET ?` (driver/version dependent) | Total rows, sort order, accurate next page |
| Read generated key | `RETURNING id` or `getGeneratedKeys` | `getGeneratedKeys`/identity mechanism | ID readable and unique |
| Upsert | `ON CONFLICT ... DO UPDATE` | `ON DUPLICATE KEY UPDATE` | Updated values and affected-row count per contract |
| JSON | `json`/`jsonb` | `JSON` | Round-trip and required path queries |
| UUID | `uuid` | `CHAR(36)`/`BINARY(16)` or chosen encoding | Exact 128-bit value preserved |
| Instant | `TIMESTAMP WITH TIME ZONE` | Typically requires UTC rules or specific type | Same instant, not necessarily same offset |
| Case-insensitive text | `ILIKE` or collation/alternative | `LIKE` may depend on collation | Name/email matching per business policy |

Even when syntax looks identical, **optimizers, data types, collations, and update counts** can differ. For instance, an UPSERT on two DBs may report different affected-row counts even when final table state is equivalent. Contract tests should explicitly decide whether they care about **final persisted state** or a specific update count, and design DAOs to normalize discrepancies.

### Keyset pagination requires a unique ordering

```sql
-- Illustrative query on two DBs supporting LIMIT ?.
SELECT id, occurred_at, display_name
FROM contract_customer
WHERE tenant_id = ?
ORDER BY occurred_at DESC, id DESC
LIMIT ?;

-- Next page: cursor from last (occurred_at, id) of previous page.
SELECT id, occurred_at, display_name
FROM contract_customer
WHERE tenant_id = ?
  AND (occurred_at < ?
       OR (occurred_at = ? AND id < ?))
ORDER BY occurred_at DESC, id DESC
LIMIT ?;
```

Ordering by `occurred_at` alone is unstable when multiple rows share timestamps; add `id` as a tie-breaker. Cursor predicates must match **sort direction, `NULL` ordering, and timestamp precision**. Test with multiple rows sharing `occurred_at`, fetching small pages and confirming every ID appears once over static data.

If the new DB alters text comparison in a sort key, string cursors can change behavior; never change `LIMIT` syntax alone and declare pagination compatible.

## 11. Tricky edge cases exposed when switching DBs

### SQL NULL, empty strings, and primitive getters

`getInt(...)` returns `0` for SQL `NULL`; call `wasNull()` immediately after the getter to distinguish it from a real `0`. For `VARCHAR`, verify SQL `NULL` stays distinct from `""`. Oracle treats empty strings specially in certain character types, so any contract requiring both must be evaluated **before** selecting Oracle as a target.

### Unicode and collation

Never test only `"ABC"`. Test `"Đà Nẵng 🌏"`, combining characters like `"e\u0301"`, mixed casing, and accented strings. A DB may round-trip a string accurately yet apply different `UNIQUE` comparison rules: **round-trip** and **constraint comparison** require separate tests.

### Decimals and overflow

Test `BigDecimal("0.1000")`, negative numbers, values near `DECIMAL(18,4)` bounds, and values exceeding 4 decimal places. Never use `double` as a test oracle; confirm whether the DB rejects or rounds excess scale, and disallow silent rounding if business rules require rejection.

### Timestamps, time zones, and DST

`LocalDateTime` represents local wall-clock time without an offset; `OffsetDateTime` carries an offset convertible to `Instant`. For columns storing absolute instants, assert `toInstant()`, not that the read-back offset always matches the written offset. Test across different session and JVM time zones, including DST transitions if serving DST regions.

### Advanced types and LOBs

UUID/JSON/enum/array/spatial types may map via `Types.OTHER` or driver-specific classes. For BLOB/CLOB, test `setBinaryStream`/`getBinaryStream` and `setCharacterStream`/`getCharacterStream` on moderate files first, then check limits and memory under load. Never assume older drivers or different drivers stream identically.

### Batching and mid-batch failures

`executeBatch()` can return `SUCCESS_NO_INFO`, `EXECUTE_FAILED`, or throw `BatchUpdateException` with partial counts depending on driver/mode. Tests where the second item violates a unique constraint must verify **final DB state after commit/rollback** rather than comparing update-count arrays from a single DB. If using batch generated keys, test ordering and per-row correlation explicitly; never assume order is guaranteed.

## 12. Organizing CI: one target matrix, multiple verification layers

To de-risk platform switches, pipelines should run against **every real DB** using dialect migrations and controlled fixtures:

```text
Source DB contract suite                 Target DB contract suite
PostgreSQL + pgjdbc                       MySQL + Connector/J
        |                                          |
        +----> migration/schema setup              |
        |                                          |
        +----> CRUD + null/unicode/decimal/time <---+
        +----> keys + constraints + SQLState   <---+
        +----> transaction + optimistic lock   <---+
        +----> pagination + concurrency        <---+
        +----> permissions + operational checks<---+
        |                                          |
       PASS?                                      PASS?
          \                                       /
           \-- Compare invariants & evaluate diffs -/
                           |
                    Cutover decision?
```

Recommended execution structure:

1. **Build/lint/unit:** check Java compilation and pure adapter logic on every pull request.
2. **Integration contract:** on every repository or schema change, run against real target DBs/drivers—never treat H2 as full representation of another product.
3. **Cross-version:** test at least the currently deployed and upcoming DB/driver versions, not merely product names.
4. **Concurrency/transactions:** test controlled two-connection contention, lock timeouts, and rollbacks without letting deadlocks hang CI.
5. **Performance contract:** on representative data and load, compare p95/p99 latency, throughput, query plans, rows scanned, and connection wait times. **Functionally right yet uncontrollably slow** is still not ready to switch.
6. **Security/operations:** run with production-like runtime privileges; test denied access, TLS, pooling, credential rotation, and backup/restore in staging environments.

### Notes on fixtures and CI

- Each target needs an **isolated** test database/schema. Never point `JDBC_TEST_URL` or `MYSQL_TEST_URL` at production; CI should enforce host/database allowlists.
- Run schema migrations in **exact order** before tests using a migration identity rather than granting DDL privileges to the runtime account.
- Use unique fixture IDs and roll back after tests. On DBs that auto-commit DDL or for non-transactional resources, clean up schemas in dedicated setup/teardown steps.
- Order-sensitive tests must use deterministic `ORDER BY`; never infer row order from insertion order.
- Coordinate async tests with `CountDownLatch`/`CyclicBarrier` and timeouts rather than hopeful `Thread.sleep()` calls.
- When running parallel test workers, isolate IDs, temporary table names, and global settings so tests never interfere.
- Record **database product/version, driver/version, time zone, collation/isolation** alongside test outcomes for regression analysis.

## 13. Setting explicit cutover quality gates

Never make a go/no-go decision from "most tests are green." Classify failures:

| Severity | Examples | Decision |
| --- | --- | --- |
| **Data blocker** | Lost decimal precision, broken Unicode, tenant leakage, non-atomic rollback | Do not cut over |
| **Compatibility blocker** | DAO fails to read generated keys, broken version conflicts, wrong unique enforcement | Fix adapter/schema and re-test |
| **Operational blocker** | Pool exhaustion under load, failed migrations, missing recovery plan | Do not cut over |
| **Approved difference** | Different display offset for same instant; non-consecutive IDs | Document in contract and test semantics |
| **Deferred improvement** | Suboptimal query on low-priority screen still within SLA | Accept only with explicit criteria and owner |

**Example pre-cutover gate:** all mandatory invariant tests PASS; pre/post-migration data reconciliation shows zero loss/duplication; negative privilege and constraint tests pass; throughput/latency stay within approved bounds; and backup, restore, and rollback plans have been rehearsed. SLA thresholds and coverage targets must be **defined from actual project needs**, not generic numbers.

Never use `@Disabled` or `Assumptions.assumeTrue(false)` to turn a compatibility failure into a "skipped test." If a feature is unneeded on the target DB, update the **contract and business design** via a recorded decision; if still required, it remains FAIL/BLOCKER.

### Data reconciliation during real migration

Contract tests on fixtures verify **mechanisms**, while production data migrations also require:

- Row counts per table/tenant and reconciliation of primary or business keys.
- Checksums or normalized comparisons on critical fields—not row counts alone.
- Auditing conversion errors in charsets, precision/scale, timestamps, and NULLs.
- Testing correctness under concurrent writes: snapshot cutoffs, CDC/replication, or write-freeze windows.
- Verifying FK/UNIQUE constraints, indexes, and sequences/identities post-import, plus business SQL queries against **migrated data**.
- Defining rollback/fallback points and avoiding dual-write drift; never enable dual-writes without idempotency and reconciliation policies.

Never write real customer PII into comparison artifacts or CI logs. Use synthetic test data and only approved aggregates/checksums per data-protection policy.

## 14. Practice exercise: building a test gate for a database migration

Scenario: a customer-management JDBC service currently runs on PostgreSQL and plans to support MySQL while keeping its business API unchanged.

1. **Write the contract:** select at least C01–C08 from Section 2. Specify exact Unicode preservation, 4-decimal `amount` accuracy, `NULL`/"" distinction in `note`, and non-overwriting optimistic updates.
2. **Create both schemas:** apply PostgreSQL and MySQL DDLs from Section 4 on separate test databases; verify `external_code` collation against business key rules.
3. **Configure DataSources:** create two `DataSource`s using least-privilege test credentials and exact driver versions; never hardcode passwords in Java.
4. **Share one test class:** implement `dataSource()` and `isUniqueViolation()` for each target, then run `generatedKeyAndValueRoundTrip` and `uniqueConstraintRejectsDuplicateWithinTenant`.
5. **Test stale updates:** run `staleVersionMustNotOverwriteLatestValue`, then add a two-connection concurrent test.
6. **Test transactions:** run `rollbackMustUndoSuccessfulInsert`, then expand to two statements in one transaction; fail the second statement and confirm both roll back.
7. **Test intentional edge cases:** add tests for `note=""`, case-sensitive uniqueness, timestamps across time zones, and over-scale numbers; record outcomes and schema/adapter decisions.
8. **Test pagination:** insert multiple rows sharing `occurred_at`, fetch pages, and assert no missing or duplicate IDs over static data.
9. **Run in CI:** build the DB/driver/version matrix; block merges or cutover if required tests fail. Record environments and failure severity.
10. **Plan the cutover:** dry-run synthetic data import, reconcile results, and define rollback triggers and traffic-shift timing per operational policy.

**Self-check questions:**

- Why does compiling cleanly after swapping the JDBC URL and driver fail to prove compatibility?
- How do round-trip tests and `UNIQUE` constraint tests solve two different problems?
- Why shouldn't you assert consecutive `IDENTITY` keys after a rollback?
- Why must unique-violation tests verify the error category rather than just `assertThrows(SQLException.class)`?
- What does `executeUpdate()==0` prove on a `WHERE version=?` update, and what does it leave unproven?
- Why can't `DATETIME(6)` and `TIMESTAMP WITH TIME ZONE` be tested with the exact same `LocalDateTime` assertion?
- When moving from PostgreSQL to MySQL, why might a test comparing `"Code"` with `"code"` matter even when Unicode round-trips succeed?
- Why can't an in-memory database replace contract tests on the real target DBMS?
- If all functional tests pass yet no backup/rollback plan exists, is the migration ready for cutover?

**Remember:** JDBC provides a **shared API layer**, not identical SQL syntax and semantics across DBMSs. Before switching database platforms, define **business and data invariants**, run **the same contract test suite against real DBs, drivers, and schemas**, isolate SQL and type differences behind tested adapters, exercise error, transaction, and concurrency paths, and block cutover on correctness failures. Evaluate performance, privileges, data reconciliation, and recovery too: **a successful migration is one that preserves the contract, not merely one whose SQL scripts ran to completion**.
