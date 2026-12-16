# Verifying Upgrades from an Existing Schema with Data

## 1. The Real-World Problem: Passing Migrations on an Empty Database Is Not Enough

In the **Schema and Migration** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, the goal is to design integration tests that verify real interactions across APIs, services, databases, messaging, and external dependencies. JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation help build a stable test suite in CI. With schema migrations, a critical interaction is that **new application code and SQL must run properly on a database already containing data left behind by earlier versions**.

Consider an order management system. The old version has a `purchase_orders` table storing only `total_cents`; by default every order is USD, but there is no `currency_code` column yet. The new version supports multiple currencies and requires `currency_code` to be non-null.

A test that creates an empty database and runs all migrations to the latest version may pass. However, a live production environment may contain:

- Millions of legacy orders without `currency_code`.
- Data imported from legacy tools with gaps or unusual values.
- Related records referencing orders via foreign keys.
- Older application versions still writing during a rolling deployment.
- Indexes, constraints, migration history, and data accumulated across many releases.

If a migration adds a `NOT NULL` column without proper backfill or default design, the upgrade can fail. If the backfill assigns the wrong currency, the migration may **succeed at the SQL level** while corrupting business data. If the old application can no longer write during deployment, a change that "works on a fresh database" is still an incompatible change.

> **Target capability:** build a database at an **older schema version**, insert representative **pre-upgrade** data, run **the exact new migration chain**, and then verify data preservation, read/write capabilities, compatibility, migration history, and failure handling.

In this lesson, we use **Flyway, JUnit Jupiter, PostgreSQL Testcontainers, and JDBC** to express an automatable workflow. The principles around snapshots, legacy data, version paths, assertions, and CI also apply when a project uses Liquibase or another migration tool.

## 2. Distinguishing Three Often-Conflated Test Types

| Test Type | Initial Database State | Execution | What Can Be Concluded |
| --- | --- | --- | --- |
| **Fresh install** | Empty database/schema | Run all migrations from the start to the latest version | The system can build the new schema on a clean DB. |
| **Upgrade with existing data** | Older schema version **already containing data** | Run only the missing migrations while keeping old data | The upgrade path from the chosen version works on the tested dataset. |
| **Backward/rolling compatibility** | DB is in an expanded or new state; old and new code coexist as planned | Execute old and new writers/readers across deployment milestones | Both application versions are compatible at the tested stages. |

The three test types complement each other; they do not replace one another. A job that only runs fresh installs **does not prove** historical data is handled. An upgrade test going only from V1 to V3 does not prove all paths from V0/V2 or unplanned drifted schemas work. A migration that succeeds on its own does not prove old apps remain compatible during a rolling deployment.

### 2.1. Upgrade Path Model

```mermaid
flowchart TD
    A["Create empty PostgreSQL test database"] --> B["Run migrations up to schema V1"]
    B --> C["Insert legacy data using old version SQL/logic"]
    C --> D["Capture pre-upgrade snapshot and invariants"]
    D --> E["Run actual V2 then V3 migrations"]
    E --> F{"Flyway migrate/validate succeeded?"}
    F -->|No| G["Save logs, migration history, DB state"]
    F -->|Yes| H["Verify IDs, values, foreign keys, backfill, constraints"]
    H --> I["Test read/write paths of new application"]
    I --> J["Test old application write path if rolling"]
    J --> K["Re-migrate / restart, verify no unexpected changes"]
    K --> L["CI report: path, versions, data, evidence"]
```

Merely "SQL ran without throwing an exception" is only a **necessary** condition at steps E–F. The highest value of an upgrade test lies in post-migration assertions, especially on data **that should not have changed**.

## 3. Which Old Baseline Should You Verify?

You cannot arbitrarily create a table that "looks somewhat like the old schema" and declare production upgrades safe. You must identify **actual released schema versions** and the real upgrade paths supported.

Example release history:

| Application Release | Highest Schema Used | Data Existing Before Upgrade | Supported Path |
| --- | --- | --- | --- |
| App 1.0 | V1 | USD orders, no `currency_code` yet | V1 → V2 → V3 |
| App 1.1 | V2 | Some orders have `currency_code`, some still null | V2 → V3 |
| App 2.0 | V3 | Currency column required; new data has multiple currencies | Fresh install or continue on V3 |

This is an **illustrative** matrix. Real product release names and schema versions must come from the project's deployment history, not guessed randomly from timestamps or folders.

For each upgrade path, answer:

1. **Which migrations did the old version run?** Inspect schema history and migration artifacts from old releases.
2. **Could old code be writing while migrations run?** This determines whether multi-phase expand–contract is needed or if a maintenance/write pause is required.
3. **Is legacy data valid under the new constraints?** Backfill rules must be driven by business semantics, not just filling values to satisfy `NOT NULL`.
4. **Do database/extension/driver versions differ?** Do not pin only a `latest` image and treat it as a production simulation.
5. **Who decides unsupported upgrade cases?** There must be clear errors or intermediate steps, never silently skipped migrations.

If the system only guarantees upgrades from the two most recent releases, the CI matrix can focus on those baselines while testing fresh installs separately. If users can stay offline for years and upgrade directly, additional old snapshots/schemas or a verified sequential upgrade process are needed.

## 4. Legacy Datasets: Data Must Be Capable of Breaking the Migration

A dataset containing a single normal order rarely uncovers defects. A good dataset represents edge cases and branching behaviors.

| Pre-Upgrade Data Shape | Why It Is Needed | What It Detects |
| --- | --- | --- |
| Valid long-lived orders | Ensure IDs and historical data stay intact | Migrations that drop/recreate tables or mis-update every row. |
| Order with `total_cents = 0` | Check valid boundary data | Backfill logic treating zero as null or skipping it. |
| Two orders for same customer, different statuses | Verify conditional update accuracy | Accidentally updating wrong statuses or losing rows. |
| Timestamps with timezones/day boundaries | Catch type/time conversion bugs | Unintended shifts in absolute timestamps. |
| Unicode strings, whitespace, boundary lengths if in schema | Check mapping/text normalization | Truncation or encoding corruption. |
| Child records with foreign keys | Verify referential integrity | Dropping/recreating primary keys or orphaned children. |
| Duplicate business keys (if old schema allowed them) | Test adding a new unique constraint | Controlled migration failure or proper deduplication plan. |
| Rows with new field already populated in intermediate release | Protect already-populated values | Backfill overwriting existing values. |
| Data across tenants/currencies if applicable | Catch erroneous default assignment | Cross-tenant mixing or wrong currency conversion. |

**Important:** do not insert invalid data into V1 if V1 already had a constraint forbidding it and then call it a "realistic" dataset. Tests must distinguish data **valid under the old schema** from drifted data caused by manual edits or input bugs; the two groups require different handling strategies.

### 4.1. Capturing Pre-Upgrade Invariants

Before migrating, record evidence that can be compared afterward:

- Row counts of critical tables, distributed by status/tenant.
- Sets of IDs/business keys and foreign keys.
- Sums of `total_cents`, or suitably canonicalized checksums/hashes.
- Fields that must remain unchanged: names, timestamps, statuses, amounts.
- Results of representative legacy queries.
- Schema/historical migration version metadata.

**Counting rows alone is not enough**: two rows could swap amounts without changing the count. For small test datasets, comparing entire object snapshots by ID is clearest. For large data, check aggregates and purposefully chosen samples, plus stronger reconciliation when risk demands it.

## 5. Practical Migration Example: V1 → V2 → V3

Suppose all historical orders in V1 used **USD**; this is a **confirmed business condition** in the example. If real historical data includes EUR/VND or currency lives in another table, you **must not** assign USD across the board; you must build an appropriate lookup/backfill table and test it separately.

### 5.1. V1: Old Schema Already Running in Production

**Illustrative** Flyway file `src/main/resources/db/migration/V1__create_purchase_orders.sql`:

```sql
CREATE TABLE purchase_orders (
    id          UUID         PRIMARY KEY,
    customer_id UUID         NOT NULL,
    status      VARCHAR(16)  NOT NULL,
    total_cents BIGINT       NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL,

    CONSTRAINT ck_purchase_total_non_negative
        CHECK (total_cents >= 0),
    CONSTRAINT ck_purchase_status
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);
```

The table does not yet have `currency_code`. A valid insert from the old application:

```sql
INSERT INTO purchase_orders
    (id, customer_id, status, total_cents, created_at)
VALUES
    (:id, :customerId, 'PAID', 1250,
     TIMESTAMPTZ '2026-01-01T10:00:00Z');
```

The `:id` and `:customerId` syntax here represents **illustrative JDBC/Spring named parameters**, not raw SQL executed directly in psql; the Java test later uses `PreparedStatement` with `?` placeholders.

### 5.2. V2: Expanding the Schema Without Breaking Old Writes

File `V2__add_order_currency_nullable.sql`:

```sql
ALTER TABLE purchase_orders
    ADD COLUMN currency_code VARCHAR(3);
```

This is the **expand** step: the new column is not yet required. V1 code using an explicit column list as shown can still insert without supplying currency. V2 code can start writing `currency_code` for new orders while the system rolls out gradually.

Adding a nullable column is structurally simple, yet lock duration and production impact still depend on engine, version, table size, specific DDL, and long-running transactions; never claim this operation is "always zero downtime."

### 5.3. V3: Backfilling, Defaulting for Old Writers, Then Tightening Constraints

File `V3__backfill_currency_and_enforce.sql`:

```sql
-- Valid only because V1 in this example only created USD orders.
-- Default supports V1 writers not passing currency_code.
ALTER TABLE purchase_orders
    ALTER COLUMN currency_code SET DEFAULT 'USD';

-- Preserve values already written by V2 code, such as EUR.
UPDATE purchase_orders
SET currency_code = 'USD'
WHERE currency_code IS NULL;

ALTER TABLE purchase_orders
    ALTER COLUMN currency_code SET NOT NULL;

ALTER TABLE purchase_orders
    ADD CONSTRAINT ck_purchase_currency_format
        CHECK (currency_code ~ '^[A-Z]{3}$');
```

Points to observe:

1. `WHERE currency_code IS NULL` avoids overwriting `EUR` or currencies already written by intermediate V2 code.
2. `DEFAULT 'USD'` lets old writers unaware of the new column keep inserting valid values **only because the example's legacy contract guaranteed all V1 orders were USD**.
3. `NOT NULL` comes after the backfill so legacy data does not violate the constraint.
4. `CHECK` only verifies **three uppercase letters**; it **does not** prove the currency code is valid against ISO lists or that currency conversions are right.
5. Format constraints must be tested when the new app writes both `USD` and `EUR`, and when attempting to write `null`/invalid values.

**This is a simple upgrade path for a specific legacy version.** If old writers could actually create non-USD orders, the default in this example would corrupt data. If a system allowed mixed currencies, an authoritative source is needed to determine each row accurately, possibly even pausing/limiting certain writes until backfill completes.

### 5.4. Constraint Timing Is Inseparable from Deployment Strategy

In PostgreSQL, `ALTER TABLE ... SET NOT NULL` or adding constraints may require table scans/locks with significant impact. On very large tables, a multi-phase plan may require:

- Batched backfills by primary key/ID or time range to avoid overly large transactions.
- Switching new code to read/write the new column only after a compatibility strategy is in place.
- Adding/checking constraints via PostgreSQL online strategies, such as considering `NOT VALID` followed by `VALIDATE CONSTRAINT` where supported for the constraint type.
- Tuning lock/statement timeouts and monitoring long-running transactions.
- Evaluating index builds: `CREATE INDEX CONCURRENTLY` has transactional restrictions and cannot run inside a regular transaction block; with Flyway, configure a non-transactional migration appropriately.

Online migration optimizations must be tested on the exact PostgreSQL version and data volume. A CI test with a few rows proves **correctness**, not **lock duration** on a multi-million-row production table.

## 6. Flyway Migration History and Upgrade Path Integrity

Flyway stores executed migration details in the **schema history table** (typically `flyway_schema_history` by default). Upgrade tests must inspect **real history**, not just check whether a new column appeared.

| Situation | Expectation |
| --- | --- |
| Running up to V1 for the first time | History shows V1 succeeded; DB has old schema. |
| Inserting data via V1 API/JDBC | Data exists and is valid in V1 schema. |
| Continuing with V2, V3 | History records V2/V3 succeeded; V1 is not rerun. |
| Restarting and calling `migrate()` | Versioned migrations that succeeded do not rerun if no new migrations exist; data stays intact. |
| Editing released V1 content | `validate` detects checksum mismatch against applied migration. |
| Inserting a new version with wrong order/filename | Framework enforces version/order rules; CI must catch naming/history errors before deploy. |

**Do not edit deployed migration content just to make an upgrade test pass.** For released versioned migrations, add a new migration to fix data/schema where appropriate. Editing V1 can cause fresh installs to run the new V1 while production databases keep the old V1, making fresh and upgrade outcomes diverge further.

### 6.1. `migrate`, `validate`, `baseline`, and `repair` Differ

- `migrate()`: applies unapplied migrations per configuration and version path.
- `validate()`: compares resolved migrations against executed history; detects drift/checksum/version inconsistencies supported by the tool.
- `baseline()`/`baselineOnMigrate`: marks an existing database/schema as managed by Flyway starting at a given version **without executing** older migrations. Use only when onboarding an existing database after strictly reconciling its schema.
- `repair()`: modifies history metadata in situations permitted by Flyway; it **does not** prove SQL migrations restored data or fix faulty schema changes.

**Do not enable `baselineOnMigrate = true` or call `repair()` to swallow test setup failures.** A trustworthy upgrade test must fail when checksums/versions or the old schema fail to match assumptions. If you need to handle an existing database lacking history, design a separate baseline test that compares DDL/schema before assigning a version.

## 7. JUnit 5 + PostgreSQL Testcontainers: Testing V1 with Data Upgrading to V3

The example below tests a **real upgrade chain** using the actual Flyway files on the classpath. We intentionally **do not** use `@SpringBootTest` or `@DataJpaTest` here, because auto-migration during Spring context startup would advance the schema straight to V3 **before the test inserts V1 data**.

### 7.1. File Conventions and Dependencies

Assumes Java 17+, JUnit Jupiter, Flyway, PostgreSQL JDBC driver, Testcontainers PostgreSQL/JUnit Jupiter, Spring JDBC (used only for `DriverManagerDataSource` in the harness), AssertJ, and Docker.

**Illustrative** migration files on the classpath:

```text
src/main/resources/db/migration/
  V1__create_purchase_orders.sql
  V2__add_order_currency_nullable.sql
  V3__backfill_currency_and_enforce.sql
```

Script names, ordering, versions, and contents must **match the migrations the real application will run**. If a test reimplements migration logic with SQL different from production, it only tests a copy of the algorithm rather than validating the release migration artifacts.

### 7.2. Complete Test: Seeding Data on V1 Before Calling Migrate V3

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import javax.sql.DataSource;

import org.flywaydb.core.Flyway;
import org.flywaydb.core.api.MigrationVersion;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@Testcontainers
class HistoricalSchemaUpgradeIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    record OrderRow(
            UUID id,
            UUID customerId,
            String status,
            long totalCents,
            String currencyCode,
            Instant createdAt) {
    }

    private static DataSource dataSource() {
        // Test-only; production should use an appropriate connection pool.
        return new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword()
        );
    }

    private static Flyway flywayToV1(DataSource ds) {
        return Flyway.configure()
                .dataSource(ds)
                .locations("classpath:db/migration")
                .target(MigrationVersion.fromVersion("1"))
                .load();
    }

    private static Flyway flywayToLatest(DataSource ds) {
        return Flyway.configure()
                .dataSource(ds)
                .locations("classpath:db/migration")
                .load();
    }

    private static void insertLegacyOrder(
            DataSource ds,
            UUID orderId,
            UUID customerId,
            String status,
            long totalCents,
            Instant createdAt) throws SQLException {

        String sql = """
                insert into purchase_orders(
                    id, customer_id, status, total_cents, created_at
                ) values (?, ?, ?, ?, ?)
                """;

        try (Connection cn = ds.getConnection();
             PreparedStatement ps = cn.prepareStatement(sql)) {
            ps.setObject(1, orderId);
            ps.setObject(2, customerId);
            ps.setString(3, status);
            ps.setLong(4, totalCents);
            ps.setObject(
                    5,
                    OffsetDateTime.ofInstant(createdAt, ZoneOffset.UTC)
            );
            assertThat(ps.executeUpdate()).isEqualTo(1);
        }
    }

    private static void insertNewCurrencyOrder(
            DataSource ds,
            UUID orderId,
            UUID customerId,
            String currency) throws SQLException {

        try (Connection cn = ds.getConnection();
             PreparedStatement ps = cn.prepareStatement("""
                     insert into purchase_orders(
                         id, customer_id, status, total_cents,
                         created_at, currency_code
                     ) values (?, ?, 'NEW', 2800,
                              TIMESTAMPTZ '2026-02-01T00:00:00Z', ?)
                     """)) {
            ps.setObject(1, orderId);
            ps.setObject(2, customerId);
            ps.setString(3, currency);
            assertThat(ps.executeUpdate()).isEqualTo(1);
        }
    }

    private static List<OrderRow> readOrders(
            DataSource ds) throws SQLException {
        List<OrderRow> orders = new ArrayList<>();

        try (Connection cn = ds.getConnection();
             PreparedStatement ps = cn.prepareStatement("""
                     select id, customer_id, status, total_cents,
                            currency_code, created_at
                     from purchase_orders
                     order by id
                     """);
             ResultSet rs = ps.executeQuery()) {

            while (rs.next()) {
                orders.add(new OrderRow(
                        (UUID) rs.getObject("id"),
                        (UUID) rs.getObject("customer_id"),
                        rs.getString("status"),
                        rs.getLong("total_cents"),
                        rs.getString("currency_code"),
                        rs.getObject(
                                "created_at", OffsetDateTime.class
                        ).toInstant()
                ));
            }
        }
        return orders;
    }

    @Test
    void upgradesRealLegacyRowsAndPreservesOldAndNewWriters()
            throws SQLException {

        DataSource ds = dataSource();
        UUID customerA = UUID.randomUUID();
        UUID customerB = UUID.randomUUID();
        UUID oldPaid = UUID.randomUUID();
        UUID oldZero = UUID.randomUUID();
        Instant time1 = Instant.parse("2026-01-01T10:00:00Z");
        Instant time2 = Instant.parse("2026-01-02T12:00:00Z");

        // 1. Create V1 schema without running V2/V3 yet.
        Flyway historical = flywayToV1(ds);
        historical.migrate();
        historical.validate();

        // 2. Seed using only the columns known to the V1 writer.
        insertLegacyOrder(
                ds, oldPaid, customerA, "PAID", 1250L, time1
        );
        insertLegacyOrder(
                ds, oldZero, customerB, "NEW", 0L, time2
        );

        // 3. Upgrade schema V1 -> V2 -> V3 on a database
        //    already containing two valid legacy rows.
        Flyway latest = flywayToLatest(ds);
        latest.migrate();
        latest.validate();

        assertThat(latest.info().current().getVersion().getVersion())
                .isEqualTo("3");

        // 4. Verify all historical data:
        //    ID, customer, status, amount, timestamp preserved.
        //    Currency backfilled per V1 = USD contract.
        assertThat(readOrders(ds)).containsExactlyInAnyOrder(
                new OrderRow(
                        oldPaid, customerA, "PAID",
                        1250L, "USD", time1
                ),
                new OrderRow(
                        oldZero, customerB, "NEW",
                        0L, "USD", time2
                )
        );

        // 5. Old writer unaware of currency_code can still INSERT
        //    thanks to V3's USD default.
        UUID writtenByOldVersion = UUID.randomUUID();
        insertLegacyOrder(
                ds, writtenByOldVersion, customerA,
                "NEW", 500L, time2
        );

        // 6. New writer supplies currency explicitly.
        UUID writtenByNewVersion = UUID.randomUUID();
        insertNewCurrencyOrder(
                ds, writtenByNewVersion, customerA, "EUR"
        );

        assertThat(readOrders(ds))
                .extracting(OrderRow::currencyCode)
                .containsExactlyInAnyOrder(
                        "USD", "USD", "USD", "EUR"
                );

        // 7. Re-migrate: already-applied versions must not
        //    silently alter or lose historical data.
        List<OrderRow> beforeSecondRun = readOrders(ds);
        latest.migrate();
        latest.validate();
        assertThat(readOrders(ds))
                .containsExactlyInAnyOrderElementsOf(beforeSecondRun);
    }
}
```

**Conditions to run:** Flyway must locate the three scripts in `classpath:db/migration`, compatible PostgreSQL driver/Flyway PostgreSQL support must be declared (in modularized Flyway versions, the corresponding PostgreSQL module may be required), Docker must be running, and the container must start on a fresh database. Do not let Spring Boot auto-configuration upgrade to V3 before the test. `DriverManagerDataSource` is only for small tests, not the recommended pooling setup in production.

### 7.3. Why Is This an Upgrade Test and Not a Fresh-Install Test?

- The test **stops at V1** using Flyway's `target` configuration before creating fixtures.
- Fixtures are inserted using **valid V1 SQL**, without referencing new columns.
- The test continues on the **same database** when invoking Flyway up to the latest version.
- The test compares **all legacy fields** along with backfill rules after migration.
- The test exercises both old and new writers after the upgrade, verifying defaults/constraints.
- The test reruns `migrate()` and `validate()` to protect history and data.

A single `Flyway.configure().load().migrate()` on an empty database cannot produce this same evidence.

### 7.4. Scope of Proof of the Example

The test above **does not** prove upgrade duration is short enough for tables with millions of rows, does not prove zero-downtime across two application clusters, does not test Kafka/HTTP, does not cover all baseline versions, and does not prove everything is safe during a power loss mid-DDL. Those risks require complementary tests with suitable environments and data.

On the other hand, the test provides stronger evidence than merely asserting `currency_code` exists: it reconciles legacy data, migration order, old/new writer functionality, and ensures re-running migrations leaves data unchanged.

## 8. Adding a Test for V2 → V3 with Interleaved Old and New Data

A passing V1 → V3 path can still miss bugs when upgrading from V2: at V2, new code may already have written `EUR`, whereas unbackfilled old rows still have `NULL`.

An appropriate V2 fixture:

```sql
-- Table is at V2; currency_code is still nullable.
INSERT INTO purchase_orders
    (id, customer_id, status, total_cents, created_at, currency_code)
VALUES
    ('00000000-0000-4000-8000-000000000101',
     '00000000-0000-4000-8000-000000000201',
     'NEW', 1250, TIMESTAMPTZ '2026-01-05T10:00:00Z', NULL),
    ('00000000-0000-4000-8000-000000000102',
     '00000000-0000-4000-8000-000000000201',
     'PAID', 3250, TIMESTAMPTZ '2026-01-06T10:00:00Z', 'EUR');
```

After running V3, assert:

| Order | Before V3 | After V3 | What Is Protected |
| --- | --- | --- | --- |
| `...0101` | `currency_code = NULL` | `USD` | Unbackfilled V1 row now gets the right value. |
| `...0102` | `currency_code = EUR` | `EUR` | Existing data is not overwritten with USD. |

**Do not** copy-paste the entire test class in section 7 just to change literal versions; build a helper harness accepting a baseline `MigrationVersion`, different fixtures, and dedicated assertions. Each test needs a clean database/schema: if multiple test methods share **the same PostgreSQL container/schema**, one method already migrated to V3 would leave the "V2 baseline" method without a valid starting point.

Isolation options include a separate container per test/class, a managed new database inside the container, or separate schemas with consistent Flyway and datasource configuration. Never just run `DELETE` on rows and treat the schema as reverted from V3 back to V2.

## 9. Testing Constraints and Integrity After Upgrading

A correct new schema must both preserve legacy data and **reject invalid new data**:

| Check | How to Test | Expectation |
| --- | --- | --- |
| `currency_code` `NOT NULL` | Explicitly insert `NULL` into currency after V3 | PostgreSQL rejects it. |
| Currency code `CHECK` | Insert `'US'` or `'usd'` | Rejected per three-uppercase-letter regex. |
| Default for old writer | Insert omitting `currency_code` | Assigned `USD` per the example's legacy contract. |
| New writer | Insert valid `EUR` | Persists and reads back accurately. |
| Primary key | Insert two rows with same ID | Second row is rejected. |
| Legacy `total_cents >= 0` | Attempt to insert negative amount | V1 constraint remains active. |
| Data preservation | Compare pre/post snapshot of old rows | No lost rows, no altered amount/status/time/ID. |

Example testing a constraint violation via JDBC:

```java
assertThatThrownBy(() -> {
    try (Connection cn = ds.getConnection();
         PreparedStatement ps = cn.prepareStatement("""
                 insert into purchase_orders(
                     id, customer_id, status, total_cents,
                     created_at, currency_code
                 ) values (?, ?, 'NEW', 100,
                          TIMESTAMPTZ '2026-02-01T00:00:00Z', NULL)
                 """)) {
        ps.setObject(1, UUID.randomUUID());
        ps.setObject(2, UUID.randomUUID());
        ps.executeUpdate();
    }
}).isInstanceOf(SQLException.class);
```

This snippet assumes a post-V3 test where `ds` is the test datasource and AssertJ `assertThatThrownBy` is imported. When you need to assert the exact violated constraint, inspect PostgreSQL SQLState or constraint name via `PSQLException`/metadata after unwrapping any JDBC wrapper. Avoid asserting the driver's full English error message, which can change across versions.

**A failing constraint test does not mean legacy data is corrupted.** Keep tests for "schema rejects invalid new input" separate from "migration preserves valid existing data."

## 10. Verifying Old and New Application Compatibility with Expand–Migrate–Contract

During a rolling deployment, **old app**, **new app**, and **transitional schema** may coexist simultaneously. Therefore, schema evolution must be designed over time, not just for the end state.

```mermaid
sequenceDiagram
    participant O as Old app
    participant DB as PostgreSQL
    participant M as Migration runner
    participant N as New app
    O->>DB: INSERT order without currency
    M->>DB: V2 ADD currency_code nullable
    O->>DB: Legacy-style INSERT (still valid)
    N->>DB: INSERT with currency_code
    M->>DB: V3 default + backfill + NOT NULL
    O->>DB: Legacy INSERT receives default USD
    N->>DB: INSERT with explicit EUR or USD
    Note over O,N: Keep old writer only while legacy USD contract still holds
```

In this example, V3 can still support the old writer because the USD default was confirmed. **This does not mean any migration adding NOT NULL is safe for an old app.** When no business-meaningful default exists, keep it nullable until all old writers are gone or deploy another compatibility layer.

### 10.1. Minimum Compatibility Matrix

| Deployment Milestone | App V1 Writing Without Currency | App V2 Writing Currency | Reader V2 | Expectation |
| --- | --- | --- | --- | --- |
| Schema V1 | Yes | Impossible if requiring new column | Compatible only if code handles missing column | Do not deploy V2 assuming currency before expand. |
| Schema V2 (nullable column) | Yes | Yes | Must handle null currency rows or have valid fallback | Transitional phase. |
| Schema V3 (default, backfill, NOT NULL) | Yes, **because V1 is USD-only** | Yes | Reads all rows with valid currency | Constraint-tightened phase. |

Compatibility matrices must be written against **actual code contracts**, not DDL alone. For instance, reader V2 might crash on `currency_code = NULL` rows even though the database allows them; in that case, prepare the reader first or adjust deployment order.

### 10.2. Why Test Old Code Rather Than Just "Old-Looking" SQL?

Running an old `INSERT` after V3 is a useful structural check, but it does not prove the full legacy application keeps working:

- An old ORM might use `select *` or mappings expecting a different column count.
- Old native queries might be affected by renamed columns, indexes, or constraints.
- Old code might assume enum/status values never change.
- Triggers or defaults might produce side effects the old app did not anticipate.

For major changes or zero-write-pause deployments, run **consumer/contract integration tests using the actual old application release artifact** against the schema at each milestone. Using SQL alone to mimic the old writer provides narrower evidence; note this limitation clearly in reports.

### 10.3. Breaking Contract Steps Must Be Deferred

For example, if the final goal is dropping the legacy `total_cents` column to move to a new monetary structure, **do not drop the column at the same time you deploy the new reader** while the old app still reads it. The typical sequence is:

1. Expand: add new columns/tables/adapters in a compatible state.
2. Migrate/backfill: populate new data and reconcile invariants.
3. Deploy the new reader capable of reading both old and new representations.
4. Shift writers to write the new representation, possibly dual-writing for a period if genuinely needed.
5. Monitor data and completely retire old readers/writers.
6. Contract: only then remove old columns/constraints/indexes per plan.

If dual-writing, test the case where one write succeeds and the other fails; "updating two columns in the same DB transaction" is different from dual-writing across two independent systems. For outbox/event schemas, you must also consider old consumers, replay, and payload versioning.

## 11. Migration Failures: Transactional PostgreSQL Does Not Mean Everything Auto-Rolls Back

PostgreSQL supports many DDL operations inside transactions. Flyway can execute transactional migrations when statement types and configuration allow. However:

- Not all DDL can run inside an ordinary transaction, such as `CREATE INDEX CONCURRENTLY`.
- A migration containing non-transactional statements can leave partial state on failure.
- Lock timeouts, deadlocks, out-of-disk errors, missing permissions, data violating constraints, and concurrent deployments can all cause migrations to fail.
- Scripts/hooks may perform external non-database changes, which are not rolled back with the DB transaction.

Therefore, "if a migration fails, the database automatically reverts 100%" is an **unsafe** conclusion.

### 11.1. Useful Failure-Path Tests

For example, adding a unique constraint to a business key column where the old schema allowed duplicates:

```sql
-- Hypothetical new migration wanting unique external_ref.
ALTER TABLE purchase_orders
    ADD CONSTRAINT uk_purchase_external_ref
    UNIQUE (external_ref);
```

This snippet is a **hypothetical scenario**: the V1–V3 schema in this lesson does not include `external_ref`, so to test it for real you need a different baseline or an earlier migration creating that column. Do not copy this SQL directly into the illustrative V3.

When the legacy database has two rows with the same `external_ref`, creating the unique constraint must be rejected (or data must first be cleaned per an approved policy). The test can verify:

1. The migration reports the exact data error and does not silently delete a record to "succeed."
2. History reflects the failed state according to Flyway and PostgreSQL/version behavior.
3. Source data is reconciled; if partial changes occurred, report the state and recovery plan clearly.
4. After an approved data-fix migration or proper deduplication policy, upgrade again through a controlled workflow.

**Never automatically run `repair()` or `clean()` on production data** to turn a pipeline green. `clean()` can wipe schema objects and data; a test harness may only clean **test databases it owns**.

### 11.2. Verifying Repeatability: Distinguishing No-Op Migrate from Idempotent Scripts

Once a versioned migration succeeds, Flyway will not normally rerun the same version on subsequent `migrate()` calls. A test calling migrate a second time and observing data remain intact proves **history and orchestration** work in that scenario.

That **does not prove individual SQL files are idempotent if run twice by another tool**. For instance, `ALTER TABLE ... ADD COLUMN currency_code` will fail if executed twice. For versioned migrations, not every DDL needs `IF NOT EXISTS`; what matters is that history stays unmodified, deployments apply exactly once, and a recovery strategy exists for partial failures.

## 12. Schema Drift: Old Database Differs from Published History

A production environment may have been altered by manual operations:

- A column added directly with no Flyway record.
- An index/constraint temporarily dropped during an incident and never restored.
- Column types differing in one tenant or environment.
- The V1 script edited after deployment.
- Schema history containing a version absent from the current application artifact.

An upgrade test starting from V1 **freshly built with the current V1 script** will not automatically reproduce every kind of drift present in production.

### 12.1. Two Baseline Sources and Their Purposes

| Baseline Source | Advantages | Limitations |
| --- | --- | --- |
| **Replay old migrations from released artifacts** | Easy to automate, safe synthetic data, deterministic version path | Lacks unplanned drift and may miss real edge-case data. |
| **Anonymized/minimized snapshot from old environment** | Closer to real-world structure and data distribution | Carries PII, access, size, extension, and sensitive-data risks. |

In high-risk systems, both can be used: CI runs replay + benchmark fixtures on every PR; a pre-release job validates upgrades against a sanitized snapshot. **Never copy a full production database directly to public CI**, and never bypass anonymization and access controls just because migration tests need "real" data.

### 12.2. Never Mask Checksums by Editing Historical Scripts

When local V1 is discovered to differ from production V1, find the root cause and establish a controlled remediation workflow. Altering Flyway checksums/history to hide differences destroys the auditability of how the schema was created. A reliable migration test report should record versions, script names, appropriate checksums or fingerprints, database image/version, and commit.

## 13. Large Data: Fast Migrations on 2 Rows Do Not Prove Production Safety

The test in section 7 is primarily a **correctness test**. Production with 50 million rows introduces different issues:

- `UPDATE ... WHERE currency_code IS NULL` can lock many rows, generate huge WAL, and increase replication lag.
- Adding constraints/indexes can hold locks or scan the table for a long time.
- An overly large backfill transaction can cause long rollbacks and timeouts.
- Long-running readers/writers can block DDL.
- Multiple application instances running migrations simultaneously can contend for locks or slow startup.

### 13.1. Batched Backfills and Restartability

With large datasets, split the work into:

1. DDL migration expanding the schema while preserving compatibility.
2. Idempotent batched backfill job with cursor/progress/metrics and conditions updating only needed rows.
3. Reconciliation job verifying row counts, null counts, and business totals.
4. Migration adding constraints after data is complete and legacy writers are handled.

Example restart-safe update condition:

```sql
UPDATE purchase_orders
SET currency_code = 'USD'
WHERE currency_code IS NULL;
```

This snippet is only **value-idempotent** under the V1 USD-only assumption; on rerun, it leaves rows that already have a currency untouched. Yet on a massive table, running it across all rows at once can still cause severe locks/WAL/scans. Batches must be explicitly bounded by ID or stable partitioning, with retry/backoff and progress checks; never just slap `LIMIT` onto a PostgreSQL `UPDATE` expecting `SELECT`-like syntax.

### 13.2. Measurements to Separate from Correctness CI

| Property | Example Metric | Where to Check |
| --- | --- | --- |
| Correctness | No lost IDs, row counts, amounts, statuses | CI migration integration test. |
| Batch sizing | Rows/batch, duration, retry rate | Backfill job test/benchmark. |
| Lock impact | Wait time, lock modes, blocked queries | Staging/performance rehearsal. |
| WAL/replication | WAL generated, replica lag, disk growth | Representative-data environment. |
| Migration runtime | Time to upgrade V1/V2 to V3 with high row counts | Pre-release performance rehearsal. |
| Recovery | Stopping mid-batch, rerunning without corrupting data | Dedicated fault-injection test. |

Do not set tight millisecond runtime thresholds for migration tests running on shared CI runners, as they flake easily without predicting production impact. Correctness CI should use hang-prevention timeouts; rollout plans need performance rehearsals on representative data.

## 14. Testing the New Schema with Spring Boot and ORM

The direct JUnit example in section 7 does not boot an application context. After migrations succeed, tests at the **Spring service/repository** layer are still needed to verify JPA/JDBC mappings and business transactions.

### 14.1. Separating Migration Ownership from Spring Startup

If `@SpringBootTest` auto-runs Flyway when the context initializes, there are two valid harness styles:

- **Test A – schema upgrade orchestration:** JDBC + Flyway + Testcontainers manage the database and migration order directly as in section 7, preventing Spring from auto-migrating before V1 seeding.
- **Test B – application compatibility:** feed an already-upgraded database into the Spring context so the application runs against schema V3, testing queries/transactions/business behavior. Context initialization and datasource setup must be ordered so auto-migrate does not fire at the wrong time.

To combine both in one lifecycle, use an initializer/test extension that provisions the database and executes the upgrade **before the Spring context refreshes**, or build a dedicated launcher harness. If you simply write:

```java
@SpringBootTest
@Test
void upgradeTest() {
    // Seed V1 data here...
}
```

it will likely be too late: Flyway auto-configuration may already have executed V3 while building the context, prior to the test method body. **Do not** casually set `spring.flyway.enabled=false` and forget to restore migrations in application compatibility tests; make it explicit who executes migrations in each test.

### 14.2. Application Assertions After Migration

With `@SpringBootTest` connected to a V3 datasource:

1. JPA repositories can read legacy orders by ID; `Instant`, enum status, and amount are unchanged.
2. Services process legacy `currency_code = USD` orders without `NullPointerException` or mapping errors.
3. HTTP `GET /orders/{id}` returns the correct new representation without losing historical data.
4. The service creates an `EUR` order in a real transaction, saving `EUR`; querying from an independent connection sees it post-commit.
5. If the system publishes events/outbox records, payload schemas and consumers can read legacy records; this is a separate contract to test when in scope.
6. Validation/constraints block null/invalid inputs while **not** blocking legacy application write flows during supported phases.

**Be careful with `@Transactional` on test methods:** a test-managed transaction rolling back at test end can expose uncommitted rows to queries and yield false greens. For tests proving service transaction commits, call the service from a non-transactional test, or manage `TestTransaction` intentionally; clean up fixtures by ID after observing actual committed state.

## 15. Organizing CI to Avoid "Tests Ran, But Upgrade Paths Didn't"

A solid pipeline must be transparent about **baselines**, **upgrade paths**, and **evidence**:

```text
Pipeline: schema-upgrade-integration
  - PostgreSQL image/version pinned per project
  - Test path: V1 -> V2 -> V3
  - Test path: V2 -> V3
  - Fresh install V1 -> V3 (separate job)
  - Reconcile row counts / IDs / values / constraints
  - App compatibility smoke (separate job or next stage)
  - JUnit reports + Flyway history + DB logs on failure
```

This is a job layout sketch, **not** a standalone executable CI configuration snippet.

### 15.1. Ensuring Path Isolation

If three tests share one database:

1. The fresh-install test runs through V3.
2. The V1 upgrade test tries to run `target(V1)` on that same database.
3. History is already at V3, so the second test no longer has a valid precondition.

Do not try to "rewind V3 back to V1" by deleting Flyway history or calling `clean()` on a shared database. It is far better to provision **a clean schema/database per path** or separate test containers with clear lifecycle management. You can reuse a container engine to save startup time, as long as each test path has clean boundaries and independent Flyway history.

### 15.2. Saving Diagnostic Information

When an upgrade fails, save:

| Evidence | Question Answered |
| --- | --- |
| JUnit/test report | Which test/upgrade path failed? |
| Flyway migration log/history | Which of V1/V2/V3 ran, checksums, and which script failed? |
| PostgreSQL container stdout/stderr | Was the database ready, were there engine/permission/disk errors? |
| PostgreSQL version, image digest, driver, and Flyway version | Can CI reproduce the environment? |
| Synthetic data snapshots/aggregates before and after | Was data lost/corrupted or did constraints change? |
| SQLState/constraint name | Was the error syntax, unique, foreign key, not-null, or permissions? |
| Duration/locks/backfill progress | Was failure due to data quality or resources/locks? |

Store artifacts with appropriate access controls and limited retention. Never print passwords, tokens, customer data, or un-anonymized production snapshots to CI consoles. If failure happens before the PostgreSQL container is created, prioritize Docker/Testcontainers startup logs; do not assume `docker logs` exists.

### 15.3. Appropriate Merge/Release Gates

When a pull request adds a migration, at minimum run **fresh install** and **one or more upgrade paths with data**, not just SQL syntax checks. For compatibility-breaking changes or large backfills, add pre-release rehearsals. If a job passes without executing upgrade tests (e.g., due to missing tags, wrong class naming patterns, or skipped containers), the report must expose executed test counts to prevent a meaningless "green build."

## 16. Anti-Patterns That Make Upgrade Tests Pass Falsely

1. **Running migrations only on an empty DB.** Misses nulls, edge-case values, foreign keys, and backfills.
2. **Seeding fixtures after migrating to the latest version.** Never actually tests old → new.
3. **Recreating the old schema with rewritten test DDL.** Can differ from the actual V1 artifact deployed.
4. **Setting `hibernate.hbm2ddl.auto=create` or `create-drop`.** The ORM can wipe/recreate the schema instead of Flyway upgrading data.
5. **Using H2 for PostgreSQL-specific SQL.** Misses dialect, lock, type, and constraint differences.
6. **Comparing only row counts.** Misses swapped amounts, statuses, or keys.
7. **Guessing backfill defaults.** Assigning USD to every order just to pass `NOT NULL` when data has multiple currencies.
8. **Running new tests on V3 and claiming old code is compatible.** Must test real old writers/readers at supported milestones.
9. **Editing historical V1 or running `repair()` to mask drift.** Causes fresh installs and production upgrades to follow diverging schemas.
10. **Assuming every DDL rolls back atomically.** Non-transactional migrations, side effects, and crashes can leave intermediate state.
11. **Running multiple upgrade paths on the same schema without resetting versions.** A path may silently skip because history is already at the latest version.
12. **Confusing `flush` with `commit` in Spring tests.** Tests observe uncommitted data or roll back at the end.
13. **Testing two rows and claiming zero downtime.** Lock/performance rehearsals are needed for large tables.
14. **Failing to test rerunning migrations.** Misses history/checksum errors or repeatable migration side effects.
15. **Publishing logs/snapshots with production data to public artifacts.** Violates data security and is unnecessary for correctness testing.

## 17. Case Studies

### Scenario A — Migration Succeeds on Fresh DB but Fails in Production

The team writes:

```sql
ALTER TABLE purchase_orders
ADD COLUMN currency_code VARCHAR(3) NOT NULL;
```

The fresh database has no rows, so DDL succeeds. Production has one million old orders lacking currency.

**Question:** what is the testing mistake?

**Hint:** only testing fresh installs, not upgrades with existing data. You need nullable expand, backfill from an authoritative business source, and then default/constraint placement aligned with rolling deployment. Write a test starting from V1 seeded with orders, then run V2/V3 and compare data.

### Scenario B — Backfill Overwrites EUR Orders

After V2 is deployed, some new writers store `EUR`. V3 runs:

```sql
UPDATE purchase_orders SET currency_code = 'USD';
```

**Question:** why does the migration finish without error while the system becomes wrong?

**Hint:** the SQL updates rows that already have a currency; the format constraint only checks pattern and cannot detect EUR changing to USD. You need `WHERE currency_code IS NULL` when the contract permits, a V2 fixture mixing null/EUR, and full before-and-after data assertions.

### Scenario C — Rolling Deployment Breaks Old App Inserts

V3 adds `NOT NULL` without a default. The old app still inserts only `id, customer_id, status, total_cents, created_at`.

**Hint:** old writers omit a required column and fail. If the old app only wrote USD as in the lesson's contract, a default can serve as a compatibility bridge; if currency cannot be safely inferred, defer the constraint or deploy a compatibility layer/upgrade writers first. Test old-app SQL after V3 rather than testing only the new app.

### Scenario D — V1 Upgrade Test Actually Tests Only on V3

`@SpringBootTest` automatically runs Flyway before `@Test`. Inside the test body, the team inserts an order and calls `flyway.migrate()` again.

**Hint:** the test never inserted data under the V1 schema. Migration execution must be controlled **before Spring context auto-upgrades**, e.g., using JUnit/Testcontainers/Flyway directly as in section 7 or a properly ordered initializer.

### Scenario E — Re-Migrate Passes, So SQL Is Assumed Runnable Twice

First V2 run adds the column cleanly. Second `Flyway.migrate()` does nothing and passes. The author concludes `ALTER TABLE ADD COLUMN` SQL is "idempotent."

**Hint:** this only proves versioned migrations are coordinated by history not to rerun. Whether the raw SQL file is idempotent if executed manually twice is a separate property; do not conflate the two.

### Scenario F — New Migration Adds Unique Constraint, Legacy Data Has Duplicates

Local environment has no duplicate rows so it passes; legacy environment has multiple rows sharing an external reference.

**Hint:** add a duplicate fixture **valid under the old schema** in a failure-path test and verify the migration halts safely. If business rules require deduplication, define deterministic retention rules, reconcile data, and execute prior to the constraint; never use `repair()` to skip it.

### Scenario G — PostgreSQL Has Millions of Orders, CI Passes in 1 Second

A single backfill statement updates every row in one transaction; staging experiences replication lag and lock contention.

**Hint:** small correctness tests do not predict production locks/WAL/duration. Design batching/restartability, benchmark on representative data, measure lock/replication impact, and rehearse a rollback/forward-fix plan prior to release.

### Comprehensive Practice Exercise

Extend the V1–V3 example with these requirements:

1. **V1 → V3 path:** seed at least 5 old orders with differing statuses/amounts/times; assert all old fields remain intact and all currencies are right.
2. **V2 → V3 path:** seed one `NULL` row, one `EUR` row, and one `USD` row; confirm only the null row gets backfilled.
3. **Constraint tests:** on V3 attempt null/invalid currency values and confirm PostgreSQL rejects them with the right error type; test an old writer omitting currency to verify the default.
4. **Compatibility tests:** run SQL or app V1 and app V2 artifacts against supported schema milestones; document what each version can read/write.
5. **Rerun/history:** re-migrate, validate, compare snapshots; simulate a checksum mismatch in a **dedicated test** database and observe validation failure.
6. **Scale rehearsal:** outline a backfill plan for 10 million rows with small batches, retries, progress metrics, and reconciliation assertions, without necessarily running full load in PR CI.

For each case, document **Given – When – Then**, starting migration version, data state **before** upgrade, PostgreSQL version, and observable evidence. Explicitly note what remains unproven, especially production performance and crash resilience.

## 18. Pre-CI Upgrade Verification Checklist

- [ ] Supported version upgrade paths and historical migration artifacts are identified.
- [ ] Tests genuinely stop at the old schema version **before seeding data**.
- [ ] Fixtures are valid under the old schema, including control/edge-case records and FK-related data where needed.
- [ ] SQL/migrations executed in tests are the exact real deployment files/versions, not rewritten copies.
- [ ] PostgreSQL version, extensions, drivers, and Flyway/Liquibase match production appropriately.
- [ ] Row counts, IDs, business keys, amounts, statuses, timestamps, and immutable data are reconciled.
- [ ] Backfills follow confirmed business rules rather than guessed defaults.
- [ ] For intermediate versions, existing values are not overwritten by backfills.
- [ ] New constraints and indexes are tested with both valid and invalid data.
- [ ] Old and new writers are verified against the compatibility matrix during rolling deployments.
- [ ] Fresh installs, upgrades with data, and application compatibility are kept distinct.
- [ ] Flyway history/`validate` reflects the right versions; repeated migrations do not alter data unexpectedly.
- [ ] `repair`, `baselineOnMigrate`, or `clean` are never used to hide errors in upgrade tests.
- [ ] Failure-path tests exist for legacy data violating new constraints, along with controlled recovery paths.
- [ ] Database/schema isolation exists per upgrade path rather than reusing history already at the latest version.
- [ ] Post-upgrade application tests check ORM/API and proper commit boundaries, not confusing `flush` with `commit`.
- [ ] For large tables, backfill/locks/disk/WAL/replication are rehearsed outside correctness CI.
- [ ] CI stores reproducible logs, versions, migration history, and reports without leaking secrets or production data.
- [ ] **Remaining evidence gaps** are identified prior to approving release deployment.

## Conclusion

Trustworthy schema upgrade testing must start from **an older database already containing data** before applying new migrations. Using Flyway and PostgreSQL Testcontainers, you can pause at V1, populate orders per the old contract, upgrade through V2–V3, and reconcile all data, defaults, constraints, old/new writers, and migration history. Crucially, do not equate a migration "running without errors" with business correctness, do not equate fresh installs with upgrades, and do not equate small-dataset correctness with zero-downtime production execution. Adding compatibility matrices, failure-path tests, data reconciliation, expand–migrate–contract strategies, and CI observability enables teams to release schema changes more safely while protecting API, service, persistence, and messaging integration flows.
