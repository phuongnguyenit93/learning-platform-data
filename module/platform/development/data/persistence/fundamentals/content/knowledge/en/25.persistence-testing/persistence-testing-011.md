# Testing Migrations and Backward Compatibility with Legacy Data

A Java application may run flawlessly on a freshly created database yet fail when deployed onto a system running for years. Production databases hold data written across many program versions: rows missing newer fields, legacy enums, historically valid `NULL` values, old JSON schemas, or partially backfilled records. A migration can execute without errors yet corrupt data meaning or break older application instances during a rolling deployment.

**Testing migrations and legacy-data compatibility** means proving the system can transition from **an existing data/schema state** to the new state without breaking business invariants, losing records, distorting semantics, or breaking read/write paths of still-supported application versions.

This lesson belongs to the **Persistence Testing** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. It ties together Java/JDBC/JPA, schema design, queries, indexes, transactions, isolation, concurrency, connection error handling, schema evolution, backup security, and recovery. The focus is not merely executing SQL migrations, but building **test evidence** to decide when a change is safe to release.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish fresh-schema tests on an empty database from upgrade tests on historical data.
2. Build compatibility matrices across schemas, readers/writers, data formats, and application releases.
3. Prepare legacy data fixtures with edge cases, anomalous values, and partially migrated states.
4. Set up JUnit, JDBC, Flyway/Liquibase, and PostgreSQL/Testcontainers tests for versioned migrations.
5. Verify not only DDL, but also constraints, foreign keys, monetary totals, and data semantics.
6. Test backfills with idempotency, transactions, checkpoints, and concurrent writers.
7. Verify expand–migrate–contract across rolling deployments.
8. Distinguish code rollbacks, data roll-forwards, and backup restores.
9. Evaluate compatibility of JSON events, caches, search projections, and off-DB data.
10. Design CI quality gates and rehearsals with post-failure verification.

## 2. Why Are Empty-Database Tests Insufficient?

Suppose service v1 persists orders:

~~~sql
CREATE TABLE orders (
    id           BIGINT PRIMARY KEY,
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

The legacy app implicitly treated `total_amount` as VND. Version v2 adds multi-currency support and the migration adds a column:

~~~sql
ALTER TABLE orders ADD COLUMN currency VARCHAR(3);
~~~

If a test builds a fresh database with the final v2 schema and inserts v2-created rows, every row already has a valid `currency`. The test misses failures on millions of v1 rows whose `currency IS NULL` after ALTER. If v2 code assumes currency is mandatory, it throws exceptions or misinterprets records.

### 2.1. Four distinct test types

| Type | Question Answered | What It Does Not Automatically Prove |
|---|---|---|
| Fresh install | Do migrations build the new schema from an empty DB? | Whether legacy data converts properly |
| Upgrade path | Does migrating schema v1 containing v1 data to v2 work? | Whether old/new apps running together work |
| Rolling compatibility | Can old/new apps read/write the transitional schema simultaneously? | Whether backfill/recovery has completed |
| Restore/replay | Can backups/historical events restore and be read accurately? | External systems at the same point in time |

A quality test suite must verify project risks across all four types. Calling `repository.save()` and reading back one fresh entity covers only a small fraction.

### 2.2. Schema version differs from data version

Migration `V2__add_currency.sql` may finish while backfill has only processed part of the table:

~~~text
Schema: V2, currency column exists and is nullable.
Data:   65% legacy orders have currency; 35% still NULL.
Writer: Some application v1 instances still write old shape.
Reader: v2 must support legacy row and explicit currency.
~~~

**Never equate a migration version number with full data conversion.** Backfill jobs have their own checkpoints, feature flags, and writer upgrade timings; tests must reproduce permissible intermediate states.

## 3. Testing Structure and Semantics

### 3.1. Structure can be checked via metadata

Changes like adding columns, altering types, or adding foreign keys, uniques, checks, not-nulls, indexes, or views can be verified by querying metadata/system catalogs and running real SQL.

Yet knowing an `amount` column exists does not prove it retained the right **unit and meaning**.

### 3.2. Semantic bugs rarely throw exceptions

Examples:

- An `amount BIGINT` column previously stored minor currency units, and new code treats it as major units.
- `created_at` previously meant local time, and new code assumes UTC.
- Enum `PAID` previously meant authorized, and new code treats it as settled.
- `NULL` previously meant unknown, and the new version treats it as not applicable.
- `total_amount` previously included tax, and new code uses it for pre-tax price.

These mismatches still read cleanly over JDBC yet compute wrong business outcomes. Tests require **expected business outcomes defined independently** of the conversion function under test.

### 3.3. Data preservation contract

Order example:

~~~text
Legacy order:
  - Infer currency=VND only if historically verified.
  - total_amount preserves exact value per published rule.

New order:
  - Valid currency must be preserved.
  - Backfill must never overwrite currency=USD with VND.

During rolling deploy:
  - Forbid new writers from emitting USD while old readers assume VND.
~~~

If historical sources contain orders of uncertain currency, tests must verify they are quarantined/classified rather than silently defaulted to VND just to satisfy `NOT NULL`.

## 4. Cross-Version Compatibility Matrix

Conventions:

- `A1`: app v1 understanding only VND.
- `A2`: app v2 reading nullable currency with verified fallback; does not write USD yet.
- `A3`: app v3 requiring currency and supporting USD.
- `S1`: schema without currency column.
- `S2`: schema with nullable currency, default VND.
- `S3`: currency NOT NULL, backfill complete.

| Scenario | Code | Schema | Data | Expected Outcome |
|---|---|---|---|---|
| Baseline | A1 | S1 | Old VND rows | PASS |
| Expand | A1 | S2 | Old & new both VND | PASS if A1 does not depend on new column names |
| Expand | A2 | S2 | Some rows NULL | PASS via compatible reader |
| Rolling | A1 + A2 | S2 | No USD yet | PASS if all write paths follow contract |
| Partial backfill | A2 | S2 | Some rows NULL | PASS; fallback must not be removed yet |
| Post-contract | A3 | S3 | No NULLs | PASS with constraints and semantics |
| USD enabled early | A1 + A3 | S2 | USD present | Semantic FAIL; must block via config |
| Early field removal | A1 | Schema dropped column A1 uses | Any | FAIL; contract phase not permitted yet |

### 4.1. Both readers and writers must be tested

An old reader may ignore a new column; that does not prevent its **UPDATE** path from overwriting it. ORM `merge()` or UPDATE statements from an old snapshot can wipe new fields when two versions run concurrently.

Test each interaction path:

1. A1 insert → A2 read.
2. A2 insert compatible data → A1 read.
3. A1 update → A2 read verifying new fields remain intact.
4. A2 update → A1 read preserving business meaning.
5. Concurrent A1 and A2 updates → versions/invariants preserved.
6. Before enabling incompatible formats, A1 is drained from traffic or properly guarded.

**PASS does not mean “zero exceptions”**; it must be semantically right.

### 4.2. Compatibility is time-bounded yet requires evidence

You do not have to support every historical version forever. However, before dropping old fields, prove no active workers, replicas, consumers, scheduled jobs, or restore paths still depend on them. Mobile clients and persisted events often outlive backend deploy cycles.

## 5. Fixtures Representative of Historical Data

### 5.1. Edge cases to include

| Group | Fixture to Prepare |
|---|---|
| Missing new data | NULL columns, legacy defaults, absent JSON fields |
| Numeric | Zero, max values, odd scales, historically valid negatives |
| Strings | Empty, whitespace, Unicode, special characters, max lengths |
| Temporal | DST transitions, timezones, year-end, mixed offsets |
| Enums | Deprecated values, new values unsupported by old readers |
| Relations | Multiple children, FKs, orphans from legacy data |
| Duplicates | Duplicate business keys created before unique constraints |
| Partial state | Some rows converted, others untouched |
| Concurrency | Rows modified while backfill job runs |
| JSON/events | v1 payloads, optional fields, unknown fields |

A “clean” fixture containing only values valid under the new schema misses the entire point of this lesson.

### 5.2. Golden dataset and expected outcomes

In schema v1:

~~~sql
INSERT INTO orders (id, total_amount, created_at)
VALUES
    (101, 0.00,       TIMESTAMPTZ '2020-01-10 09:00:00+00'),
    (102, 120000.00,  TIMESTAMPTZ '2021-06-15 12:30:00+00'),
    (103, 9999999.99, TIMESTAMPTZ '2022-12-31 23:59:00+00');
~~~

Expected post-migration state, **strictly assuming historical data is verified as VND**:

~~~text
101 -> amount 0.00       / currency VND
102 -> amount 120000.00  / currency VND
103 -> amount 9999999.99 / currency VND
~~~

Expected values must derive from business rules, not by running the exact transform function being tested. When verifying `BigDecimal`, compare with scale awareness per contract: `compareTo` checks numerical value, whereas `equals` also checks scale.

### 5.3. Never put raw production data into CI

When realistic distributions are needed for migration or performance testing:

- Prefer synthetic fixtures.
- If real production data is required, restore inside an equivalently protected enclave with formal approval.
- Mask/minimize before granting developer or CI access; scan JSON, notes, events, logs, and files too.
- Disable emails, webhooks, payments, external workers, and block egress.
- Protect temporary dumps, snapshots, and keys; delete on schedule.
- Avoid printing PII in logs when migrations fail.

Even hashed identifiers can be re-identified via combinations of attributes or auxiliary sources. Test datasets must minimize risk while preserving relationships, skew, and edge cases.

## 6. Versioned Migrations Must Be Used Properly in Tests

In Java, Flyway or Liquibase manages versioned changes. Upgrade tests must execute **the exact released migration artifacts**, rather than hand-crafting the final schema and calling it a migration test.

### 6.1. Flyway steps example

~~~text
src/main/resources/db/migration/
  V1__create_orders.sql
  V2__add_currency.sql
  V3__backfill_currency.sql
  V4__require_currency.sql
~~~

V1:

~~~sql
CREATE TABLE orders (
    id           BIGINT PRIMARY KEY,
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

V2 expand:

~~~sql
ALTER TABLE orders ADD COLUMN currency VARCHAR(3);
ALTER TABLE orders ALTER COLUMN currency SET DEFAULT 'VND';
~~~

`SET DEFAULT` applies to future INSERTs omitting currency; it does not backfill existing NULL rows.

V3 migrates data assuming historical VND verification:

~~~sql
UPDATE orders SET currency = 'VND' WHERE currency IS NULL;
~~~

V4 tightens constraint:

~~~sql
ALTER TABLE orders ALTER COLUMN currency SET NOT NULL;
~~~

**Important:** V3 is a small-fixture illustration, not a plan for migrating millions of production rows in one transaction. Real datasets require batching, checkpoints, lock budgets, rollback policies, and verified writer readiness before tightening V4.

### 6.2. Run from legacy schemas with data, not solely empty DBs

~~~mermaid
flowchart LR
    A["New isolated DB"] --> B["Run V1 migrations"]
    B --> C["Insert legacy fixtures via V1 schema"]
    C --> D["Verify before snapshot"]
    D --> E["Run V2-V4 migrations"]
    E --> F["Check schema + rows + invariants"]
    F --> G["Run current Java reader/service"]
~~~

Running Flyway straight from V1 to V4 on an empty database catches bad DDL, yet V3 sees zero historical rows. Both **fresh-install tests** and **upgrade-path tests** must be distinct.

### 6.3. Never edit historical migrations to make tests pass

Versioned scripts already applied in production carry checksums and history. Editing V2 instead of adding a new migration makes restoring from a V1 backup run different logic than production history. Keep released artifacts immutable; if history repair is unavoidable, review and document the justification thoroughly.

## 7. JUnit 5 + Testcontainers + Flyway: Upgrade Test Example

Reliable tests require the real engine for PostgreSQL-dependent behavior like DDL locks, `TIMESTAMPTZ`, constraints, `ON CONFLICT`, transactions, and isolation. H2 works for some unit tests yet never replaces migration testing on the production DBMS.

### 7.1. Setup flow

~~~text
PostgreSQLContainer starts -> Flyway target V1
  -> JDBC inserts legacy row
  -> Flyway migrates to latest
  -> JDBC asserts amount/currency
  -> calls Java reader/repository
  -> container cleanup
~~~

### 7.2. Illustrative integration test

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.ResultSet;

import org.flywaydb.core.Flyway;
import org.flywaydb.core.api.MigrationVersion;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;

class OrdersMigrationTest {

    @Test
    void preservesLegacyAmountAndBackfillsCurrency()
            throws Exception {
        try (PostgreSQLContainer<?> pg =
                 new PostgreSQLContainer<>("postgres:16-alpine")
                     .withDatabaseName("orders_test")) {
            pg.start();

            Flyway initial = Flyway.configure()
                .dataSource(pg.getJdbcUrl(),
                            pg.getUsername(), pg.getPassword())
                .locations("classpath:db/migration")
                .target(MigrationVersion.fromVersion("1"))
                .load();
            initial.migrate();

            try (Connection c = DriverManager.getConnection(
                    pg.getJdbcUrl(),
                    pg.getUsername(), pg.getPassword());
                 PreparedStatement ps = c.prepareStatement(
                    """
                    INSERT INTO orders (id, total_amount, created_at)
                    VALUES (?, ?, CURRENT_TIMESTAMP)
                    """)) {
                ps.setLong(1, 102L);
                ps.setBigDecimal(2, new BigDecimal("120000.00"));
                assertEquals(1, ps.executeUpdate());
            }

            Flyway latest = Flyway.configure()
                .dataSource(pg.getJdbcUrl(),
                            pg.getUsername(), pg.getPassword())
                .locations("classpath:db/migration")
                .load();
            latest.migrate();

            try (Connection c = DriverManager.getConnection(
                    pg.getJdbcUrl(),
                    pg.getUsername(), pg.getPassword());
                 PreparedStatement ps = c.prepareStatement(
                    """
                    SELECT total_amount, currency
                    FROM orders WHERE id = ?
                    """)) {
                ps.setLong(1, 102L);
                try (ResultSet rs = ps.executeQuery()) {
                    assertTrue(rs.next());
                    assertEquals(0,
                        rs.getBigDecimal("total_amount")
                          .compareTo(new BigDecimal("120000.00")));
                    assertEquals("VND", rs.getString("currency"));
                    assertFalse(rs.next());
                }
            }
        }
    }
}
~~~

**Limitations:** this is an illustrative template, not executed within this project. Compatible JUnit 5, Testcontainers, PostgreSQL JDBC, and Flyway dependencies (including Flyway's PostgreSQL module per Flyway version) must be declared. `postgres:16-alpine` is a test tag; real projects must match major/minor versions to production. Sample migrations V1–V4 must exist on the classpath.

One test above only proves a single legacy row converts under the VND assumption. Expand coverage to multi-table data, migration failures, rolling releases, concurrent writers, backup restores, and performance at scale.

## 8. Testing Java Readers Against Legacy Data

A successful migration does not guarantee new JPA/JDBC mappings understand historical rows.

### 8.1. Compatible reader while new column is nullable

~~~java
import java.math.BigDecimal;
import java.sql.ResultSet;
import java.sql.SQLException;

record Money(BigDecimal amount, String currency) {}

public final class MoneyMapper {
    public Money read(ResultSet row) throws SQLException {
        String currency = row.getString("currency");

        if (currency == null) {
            // Apply fallback only when legacy data is verified as VND.
            currency = "VND";
        }

        return new Money(row.getBigDecimal("total_amount"), currency);
    }
}
~~~

Verify:

- Legacy row `currency=NULL` reads as VND per contract.
- New row `currency='USD'` preserves USD without unconditional fallback.
- Invalid currency codes are rejected or classified clearly.
- `BigDecimal` is never routed through `double` losing precision.
- A ResultSet containing a null `currency` column **differs** from schema V1 lacking the column entirely. If the reader must run on S1, use queries/mappers suited to S1: `getString("currency")` does not return null when the column does not exist.

### 8.2. Extra checks for ORM/JPA

With Jakarta Persistence/Hibernate:

- `@Column(nullable=false)` does not replace data validation and real DB `NOT NULL`.
- `@Enumerated(EnumType.STRING)` breaks on legacy enum names; ordinal risks shifting meaning if reordered.
- `@Version` gives optimistic locking for entity updates, yet bulk SQL migrations do not auto-bump ORM versions.
- `@ManyToOne` and `@OneToMany` require foreign key integrity to remain intact post-migration.
- `merge` on detached entities can overwrite new fields with stale state; test concurrency.
- Lazy loading and query plans can shift post-migration; test within explicit transaction boundaries.
- ORM schema validation skips triggers, indexes, permissions, and semantic invariants.

### 8.3. Expected values must be independent

A common bug is comparing two paths sharing the exact same broken converter and concluding everything matches. Maintain independently defined business golden outcomes; reconcile monetary sums, ID sets, and states using separate verification logic.

## 9. Verifying Post-Migration Invariants, Not Just Column Presence

A migration can create every table/column properly yet still corrupt data. Verify business-defined **invariants** using ID sets, values, constraints, and independent queries.

### 9.1. Counts and identity

If only adding currency without deleting or splitting orders:

~~~sql
SELECT COUNT(*) AS total_orders FROM orders;

SELECT COUNT(*) AS missing_currency
FROM orders WHERE currency IS NULL;
~~~

Compare row counts and key sets pre/post-migration. Row counts alone can miss losing one row while duplicating another; tests can compare key sets, canonical digests, or controlled samples.

If a migration splits one table into several, do not expect identical row counts across tables. Define the **old → new mapping** and relational invariants upfront.

### 9.2. Money and units

A set of VND-only orders must keep exact totals post-migration; when multiple currencies exist, verify per currency unit:

~~~sql
SELECT currency, COUNT(*) AS n, SUM(total_amount) AS total
FROM orders
GROUP BY currency;
~~~

Never sum VND and USD into a single number and declare it valid. When converting floating-point columns to `NUMERIC`, test boundary precisions, rounding, settled amounts, and tax totals.

### 9.3. Foreign keys and relationships

Example `order_items(order_id, ...)`:

~~~sql
SELECT i.order_id, COUNT(*) AS orphan_count
FROM order_items AS i
LEFT JOIN orders AS o ON o.id = i.order_id
WHERE o.id IS NULL
GROUP BY i.order_id;
~~~

When migrations split or re-key tables, verify zero orphans are created, items map to the right orders, and retained lines aren't dropped. If legacy data **already has** orphans, establish an approved remediation policy before enforcing the new constraint.

### 9.4. Constraints must reject invalid data

After V4, the database might still have default `'VND'`, so an INSERT omitting currency **does not prove NOT NULL**, because the DB applies the default. To test it, explicitly insert `NULL` and expect failure:

~~~sql
BEGIN;

INSERT INTO orders
  (id, total_amount, currency, created_at)
VALUES
  (999, 10.00, NULL, CURRENT_TIMESTAMP);

-- In PostgreSQL, the error requires ROLLBACK on the transaction.

ROLLBACK;
~~~

The snippet is illustrative; test runners must catch the exception and roll back the connection cleanly. Also test unique constraints, foreign keys, negative price checks, and out-of-range values.

### 9.5. Indexes and performance

Querying system catalogs confirms index creation, yet never proves a query always picks an index scan. Query planners depend on statistics, table size, and costs. Rehearsals should run `EXPLAIN (ANALYZE, BUFFERS)` and measure DDL duration on realistic-scale data while protecting test data.

## 10. Testing Expand–Backfill–Contract Phase by Phase

The riskiest transition window occurs when some data is old, some is new, and multiple app versions run together.

~~~mermaid
flowchart LR
    A["Schema S1 + app A1"] --> B["EXPAND S2"]
    B --> C["A1/A2 running together"]
    C --> D["Chunked BACKFILL"]
    D --> E["VERIFY all invariants"]
    E --> F["CONTRACT S3"]
    F --> G["Enable new feature A3"]
~~~

### 10.1. Expand phase

- Run DDL adding columns on already-populated tables.
- Old app still reads/writes legacy operations.
- New app reads both `currency=NULL` and explicit currency rows.
- Amounts remain intact and IDs unchanged.
- Do not yet produce new data formats that old readers misinterpret.
- Verify permissions, lock durations, and migration history handling.

### 10.2. Backfill phase

- Job updates only rows needing conversion.
- Re-running never transforms values twice.
- Rows updated by new writers are never overwritten.
- Jobs stopped mid-batch restart safely.
- Ambiguous rows are quarantined and reported, never forced to guessed values.
- Progress is verified against real data, not logs alone.

### 10.3. Contract phase

- No writers continue emitting old formats.
- Dataset satisfies all new constraints.
- New app works after removing fallbacks.
- Legacy workers/reporting/consumers no longer depend on dropped fields.
- Restoring from old backups still has a repeatable upgrade path.
- Feature flags turn on breaking behavior only once all necessary readers are ready.

### 10.4. Column renames and dual-writes

Immediately renaming `customers.full_name` to `display_name` with `ALTER TABLE ... RENAME` breaks old apps. A safe transition adds the new column, adds reader fallbacks, syncs updates via **one authoritative mechanism**, backfills, and later drops the old column.

The critical test is writer A1 updating `full_name` concurrently while A2 writes `display_name`. Treating both columns as independent sources of truth creates races and drift. Enforce and test explicit precedence, versioning, and conditional writes.

## 11. Backfill, Idempotency, and Checkpoints

Backfilling production data is a concurrent writer; test it like real transactional code.

### 11.1. Conditional batched SQL updates

PostgreSQL:

~~~sql
WITH chunk AS (
    SELECT id
    FROM orders
    WHERE currency IS NULL
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE orders AS o
SET currency = 'VND'
FROM chunk
WHERE o.id = chunk.id
  AND o.currency IS NULL
RETURNING o.id;
~~~

This applies only to **legacy sets verified as VND-only**, never data of unknown currency. Execute batches in short transactions with backpressure and observability:

- `SKIP LOCKED` skips currently locked rows, requiring a catch-up sweep pass.
- New writers may populate currency while the worker runs.
- Once zero nulls remain, verify writers cannot emit new nulls.
- Bound worker concurrency and transaction lengths to prevent contention.
- Never assume every ID below a checkpoint was processed if late inserts occur.

### 11.2. Idempotency of transformations

`SET currency = 'VND' WHERE currency IS NULL` leaves already-populated rows untouched on re-run. By contrast:

~~~sql
UPDATE accounts SET balance = balance * 100;
~~~

is **non-idempotent** on re-run; balances keep multiplying by 100. When business rules require such scaling, attach a data version:

~~~sql
UPDATE accounts
SET balance = balance * 100,
    amount_format_version = 2
WHERE amount_format_version = 1;
~~~

This illustrates the technique only; real monetary migrations require verifying precision, rounding, overflow, locks, and recoverability. Both columns must update in the same transaction so no row has the new balance with the old version.

### 11.3. Checkpoints and restarts

Intentionally crash at key points:

1. Before opening the transaction.
2. After reading a batch before UPDATE.
3. After UPDATE before `COMMIT`.
4. After commit before saving an external checkpoint.
5. After saving checkpoint before emitting metrics.
6. When two workers claim potentially overlapping rows.

An external database checkpoint can race ahead of or lag behind committed data after restores/commits. Tests must cover **reconciliation** and idempotent writes.

If a worker marks `last_id=5000` while row ID 4500 gets updated later, scanning only `id > 5000` misses it. Catch-up scans via `WHERE currency IS NULL` or CDC/version tracking may be needed.

### 11.4. Small batches do not make the whole migration atomic

A migration split into 100 transactions can commit 30 chunks and fail on chunk 31. That is acceptable if readers handle half-migrated state. If business rules require all-or-nothing atomicity, chunking **changes the contract** and requires another architecture.

## 12. Testing Concurrency: Races and Isolation

### 12.1. Two sessions modifying the same row

~~~text
T1 (backfill): reads order 42 with currency NULL.
T2 (API):      updates order 42 to currency USD.
T2:            COMMITs.
T1:            tries writing VND from stale snapshot.

Expected: final currency is USD; backfill does not overwrite.
~~~

Tests can use two `Connection`s and `CountDownLatch`/barriers to force the schedule. `WHERE currency IS NULL` or optimistic version checks must prevent lost updates on the real SQL/DBMS.

### 12.2. JPA `@Version` and bulk SQL

If entities carry `@Version`, bulk SQL does not automatically increment versions. When migrations update ORM-managed rows, enforce optimistic locking across all critical write paths.

SQL example:

~~~sql
UPDATE products
SET price = ?,
    version = version + 1
WHERE id = ?
  AND version = ?;
~~~

Test affected-row counts and conflict handling. Never return success when zero rows match the old version; depending on business rules, roll back/re-read and retry.

### 12.3. Deadlocks and full-transaction retries

~~~text
T1: locks product 1.
T2: locks product 2.
T1: waits for product 2.
T2: waits for product 1.
=> DB can abort one transaction due to deadlock.
~~~

Expectations:

- Aborted transaction is never treated as completed.
- Rolls back before retrying.
- Retries **the entire transaction**, bounded with backoff, when safe.
- Does not duplicate side effects like sending emails or charging payments.
- Preserves SQLSTATE/vendor codes and causes for diagnostics.

### 12.4. Isolation does not replace invariants

A job under `READ COMMITTED` sees shifting snapshots across batches. `REPEATABLE READ` provides a stable snapshot within a transaction yet extends row-version retention if transactions run long. Pick isolation based on real requirements and write tests for final outcomes and races rather than blindly cranking isolation levels.

## 13. Invalid Legacy Data: Tests Must Know When to Halt

Some migrations adding constraints fail on historical anomalies like duplicates, orphan FKs, nulls, or unknown enums.

| Legacy Characteristic | What Tests Must Verify |
|---|---|
| NULL in soon-to-be NOT NULL column | Detected and remediated before contract |
| Duplicate in new UNIQUE business key | Classified and deduplicated per rules |
| Orphan foreign key | Never auto-delete important rows just to pass tests |
| Obsolete enum | Compatible adapter or clear error |
| Ambiguous amount unit | Quarantined, never blindly defaulted |
| Ambiguous timestamp timezone | Source verified prior to conversion |
| String exceeding new VARCHAR | Never silently truncated |
| NUMERIC overflow | Detected and handled per financial rules |
| JSON v1 missing v2 field | Tested converter or fallback |

### 13.1. Sometimes the right outcome is halting migration

Not every input can be converted automatically. Duplicate-email users existing prior to a unique constraint may own distinct orders/roles/audits. Deleting the higher-ID user just to make the constraint pass destroys business data.

Good tests can require the migration to halt, export **redacted exception statistics** without leaking PII, await approved merge resolution, and only then resume.

### 13.2. Checking data quality before tightening

~~~sql
SELECT COUNT(*) AS null_count
FROM orders WHERE currency IS NULL;

SELECT currency, COUNT(*) AS row_count
FROM orders GROUP BY currency;
~~~

Only after data is valid and writers are ready should constraints tighten. In PostgreSQL, `NOT VALID`/`VALIDATE CONSTRAINT` works for specific constraint types and versions, whereas `SET NOT NULL` carries its own locking/validation requirements. Rehearse on production-scale DBs.

## 14. DDL Can Leave Intermediate States

A false assumption is “if a migration fails, the DB automatically reverts to exactly how it was”. That depends on the DBMS, DDL statements, and transaction manager.

### 14.1. PostgreSQL creating indexes concurrently

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_created_at
ON orders (created_at);
~~~

In PostgreSQL, this command **cannot run inside an explicit transaction block**. If canceled, it can leave an invalid index behind. Tests must inspect catalogs after failure:

~~~sql
SELECT c.relname, i.indisvalid, i.indisready
FROM pg_index AS i
JOIN pg_class AS c ON c.oid = i.indexrelid
WHERE c.relname = 'idx_orders_created_at';
~~~

Never assume an index listed by name is valid for the query planner. Have cleanup/rebuild procedures and inspect migration history before retrying.

### 14.2. Engines and drivers are not uniform

PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle differ on DDL, implicit commits, locks, and online migrations. Never use H2 tests to conclude how PostgreSQL rolls back DDL. Never run `ON CONFLICT` or `SKIP LOCKED` scripts on other DBMSs without verifying engine support.

### 14.3. Testing schema drift and checksums

With Flyway/Liquibase, test:

1. Fresh migrations succeed on a clean DB.
2. Incremental migrations apply onto a DB with existing history.
3. Modifying an already-applied versioned migration → checksum mismatch must trigger.
4. Manual DDL outside the tool → actual schema diverges from expected.
5. Partial migration failure → what state remain in history table and physical objects?
6. Re-running repeatable migrations is safe on legacy data.

Never wipe history tables or run `repair` blindly just to turn CI green. Investigate root causes, save evidence, and apply reviewed migrations/repairs.

## 15. Incident Recovery and Upgrade Paths from Old Backups

A migration job can crash while reading a batch, after UPDATE before COMMIT, or after commit before updating its checkpoint.

### 15.1. Failure classification

| Error | Testing Policy |
|---|---|
| Deadlock/serialization failure | Roll back, bounded full-transaction retry when safe |
| DB temporarily unavailable | Retry with backoff, avoiding load storms |
| Network drop around COMMIT | Reconcile, never infer rollback from exception |
| Unparseable legacy data | Quarantine and remediate, never blindly retry |
| Unique/FK violation | Distinguish business bug vs. migration order bug |
| Interrupted DDL | Inspect schema/history, pick safe remediation |
| Backfill crash post-commit | Idempotent resume and consistent checkpoints |

### 15.2. Restoring an older schema version

~~~text
V2 backup + data + migration history
     -> restore in isolated database
     -> inspect DBMS/schema/history/backfill
     -> apply exact released V3/V4 artifacts
     -> migrate or resume backfill
     -> check invariants + Java readers
     -> decide cutover / reconciliation
~~~

With PostgreSQL PITR, WAL replay may already include migration DDL up to the recovery target. Never re-run migrations solely based on the **base backup** version; inspect the database **after recovery**.

### 15.3. Schema compatibility does not recover newer data

Upgrading a three-month-old backup from V10 to V15 does not recreate orders written during those three months. RPO depends on backup/WAL strategy, while event brokers, payments, and search indexes may require separate reconciliation.

**Code rollback differs from data rollback.** Once app v3 writes USD orders, rolling back to VND-only app v1 is unsafe even if SQL queries still succeed.

### 15.4. Restore drills must reach the application layer

A rehearsal should verify:

- Backup sets, WALs, decryption keys, and metadata are intact.
- Engine major version, extensions, roles, and collations match.
- Migration history matches physical schema.
- Backfill can run/resume safely.
- Repositories, JDBC/JPA, constraints, and business use cases run.
- Real RPO/RTO measured.
- External side effects (email, webhooks, payments) are suppressed.
- Outbox, search projections, object stores, and brokers have reconciliation plans.

`pg_restore --list` reading an archive does not prove a Java service has fully recovered.

## 16. Legacy Data Also Lives Outside SQL

Databases feed outbox events, JSON payloads, Redis caches, search documents, and file exports.

~~~text
PostgreSQL -> outbox -> broker -> consumer
          -> search / reporting projection
          -> Redis / file export / backup
~~~

Altering SQL table schemas does not automatically migrate every copy.

### 16.1. JSON events v1 and v2

~~~json
{
  "schemaVersion": 1,
  "eventId": "evt-101",
  "orderId": 101,
  "totalCents": 120000
}
~~~

~~~json
{
  "schemaVersion": 2,
  "eventId": "evt-102",
  "orderId": 102,
  "totalMinorUnits": 120000,
  "currency": "VND"
}
~~~

Tests:

- New consumers read/replay v1 events with accurate semantics.
- Still-supported old consumers do not crash on unknown fields.
- Renamed fields do not turn missing values into 0.
- `totalMinorUnits` scale follows currency; never assume every currency has two decimals.
- Idempotency keys and event IDs stay constant across replays.

Valid JSON syntax is not enough; Java serializers may be strict or lenient on unknown fields. With Protobuf, never reuse old field numbers for new meanings. With Avro, verify writer-reader schema compatibility directions.

### 16.2. Search indexes, caches, and deletes

Test projections when:

1. A new index is backfilling while source data continues updating.
2. Event version 9 arrives before version 8.
3. An event is redelivered after a failed ACK.
4. A newer delete/tombstone arrives before a delayed upsert.
5. Search accepted the write yet queries miss it due to refresh lag.
6. Switching index aliases after catch-up/reconciliation.

Redis caches holding serialized old-format objects also need tests for versioned keys, fallbacks, or invalidation. Purging an entire cache at once can slam the DB; benchmark and bound concurrency.

## 17. Testing Rollback, Roll-Forward, and Reversibility

| Change | Reversible? | Test |
|---|---|---|
| Add unused nullable column | Usually easy | Old app works on expanded schema |
| Keep both old and new column names | Conditionally | Dual-write and version conflicts |
| Enforce NOT NULL | Can relax constraint, yet data must be considered | Backfill and writer compatibility |
| Convert currency unit/rounding | Can lose precision | Golden totals, precision, business rules |
| Drop original column | Can lose historical values | Backup/mapping/restore |
| Enable USD | VND-only app becomes unsafe | Feature gate/roll-forward |
| Change event format | Legacy consumers can break | Replay/contract tests |

“Down” scripts can recreate column names, yet cannot restore dropped values or precision lost to rounding.

### 17.1. Testing before and after the point of no return

Before USD writes begin, older versions can still roll back per verified contracts. Once USD rows exist, rolling back to v1 must be blocked or routed through a patched v1 understanding currency. Tests should prove this via feature flags and contracts, not merely migration tables.

### 17.2. Verified roll-forward

When newer data already exists, a compensating forward migration can be safer than overwriting with an old backup. Test that it:

- Touches only rows needing repair.
- Uses conditions/versions and can re-run safely.
- Reconciles data/row counts.
- Never emits duplicate side effects.
- Stops cleanly for investigation on error without publishing half-valid structures.

## 18. Measuring Migrations Under Representative Load and Data

An ALTER or backfill finishing in 2 seconds on 100 rows can hold long locks, bloat WAL, or spike replica lag on 100 million rows.

### 18.1. Signals to measure

- DDL lock and row lock wait/hold durations.
- Table rewrite/index build durations.
- Backfill throughput, remaining rows, data errors.
- WAL/redo volume, replication lag, DB CPU/I/O, memory.
- Active/pending pool connections, transaction durations.
- Deadlocks, lock timeouts, and retries.
- Business API query latency p95/p99.
- Search/consumer lag and deserialization errors post-change.
- Time to roll back, resume, or restore.

A job hitting 30,000 rows/s that spikes checkout p99 badly fails system goals. Test under realistic concurrency and resource budgets.

### 18.2. Synthetic data for performance

Synthetic fixtures can reproduce row counts, tenant/date skew, JSON lengths, null ratios, hot keys, items per order, and index selectivity. Real customer identities are not needed to measure most DB costs.

If real data is mandatory, rehearse inside a protected enclave, sharing only approved aggregate measurements with users lacking PII clearance.

### 18.3. Stop thresholds

Runbooks must define stop triggers when DDL locks, replica lag, or p99 exceed budgets; when unconvertible data surfaces; when invalid indexes appear; or when verified recovery paths fail. Never push forward simply because a migration is “already 90% done”.

## 19. Integrating Tests into CI/CD Across Tiers

A practical pipeline need not run every heavy test on every commit. Yet backward-compatibility checks must run on a clear cadence and release policy.

| Test Tier | Data / Environment | What It Proves |
|---|---|---|
| Unit | Small fixtures, Java mappers | Accurate semantic conversion/rounding/nulls/enums |
| Fresh migration | Empty PostgreSQL container | Migration chain creates final schema |
| Upgrade-path | V1 DB + legacy fixtures | V2–V4 chain converts data accurately |
| Rolling compatibility | Two-version readers/writers | Safe concurrent reads/writes |
| Concurrency | Two sessions with barriers | No lost updates/flawed deadlock retries |
| Failure injection | Job crash, timeouts, ambiguous commits | Restart/checkpoint/idempotency |
| Contract/events | JSON v1/v2 events, real consumers | Accurate replay and mapping |
| Restore rehearsal | Backup in isolated environment | Engine/schema/app and RPO/RTO |
| Performance | Representative synthetic scale | Locks, I/O, replica lag, p95/p99 |

Suggested organization:

- Pull requests: unit + fresh migration + upgrade-path tests plus key invariant checks.
- Release candidates: add rolling compatibility, concurrency, and failure injection.
- Scheduled/major releases: restore drills, performance rehearsals, and multi-version event replays.
- Before contract phases or semantic shifts: run full suites including proof zero legacy consumers remain.

### 19.1. Minimum versions to test

Prioritize:

1. Production schema version currently running pre-upgrade.
2. Oldest version still guaranteed restorable from backups.
3. A partially expanded/backfilled intermediate state.
4. A historical event format still eligible for replay.
5. Older app/worker versions alive during rolling deploys.

You do not need to test every version ever shipped. Yet dropping an upgrade or restore path requires documenting limits and alternative runbooks rather than silently skipping tests.

### 19.2. Isolated test state management

Never let two tests share an already-migrated DB without resetting; a test expecting V1 might inherit V4 from a prior test and pass/fail by order.

Use isolated containers/databases, fresh schemas, or clean snapshots. All DDL/transactions need cleanup and timeouts.

### 19.3. Historical backups are controlled test artifacts

An old backup carries Flyway history, schema, data, and matching DBMS version. During restore tests, never delete history to make migration tools “start fresh”. Inspect actual state and apply **only** migrations appropriate from the recovery point.

Artifacts to retain at least as long as backups remain restorable:

- Versioned migrations and checksums.
- Versioned backfill logic/runners.
- App releases or compatibility contracts.
- Legacy schemas/serializers for replay.
- Required DBMS/extension metadata.
- Data validation suites and runbooks.

## 20. Pre-Release Testing Runbook

### 20.1. Before running

1. Document schema/format change requirements and rationale.
2. Identify sources of truth, invariants, and potential information loss.
3. List apps, batch jobs, reports, event consumers, caches, search, and backup paths touching the schema.
4. Build the matrix of supported schemas/apps/writers/readers.
5. Prepare legacy fixtures, golden values, and data quality checks.
6. Pin matching DBMS/driver versions and immutable migration artifacts.
7. Assess locks, transactions, WAL, and rollback/roll-forward plans.
8. Set alert thresholds and halt procedures.

### 20.2. During testing

1. Run migrations on an empty DB to catch basic DDL errors.
2. Spin up old DB, seed legacy fixtures, and run real upgrade.
3. Check IDs, row counts, FKs, currencies, amounts, enums, timezones.
4. Run old and new readers/writers concurrently during expand phase.
5. Run partial backfill and test restarts at failure points.
6. Induce two-transaction races and verify lost-update prevention/retries.
7. Test v1/v2 events, projections, and caches if contracts changed.
8. Rehearse under load and measure business query impact.
9. Test backup restore and verify application startup.
10. Reconcile against independent invariants/golden outcomes.

### 20.3. Before declaring PASS

- All mandatory invariants pass, not merely migration exit code 0.
- Zero unclassified invalid rows, or explicit sign-off on quarantined exceptions.
- Legacy writers/consumers removed from incompatible paths.
- New DB constraints validated and critical queries verified.
- Backfill resumes safely across crashes/timeouts without duplication.
- Rollback/roll-forward plans verified valid for current data state.
- Backups, restore paths, and recovery plans meet RPO/RTO.
- Zero raw production data exposed outside protected enclaves.
- Performance/latency/locks/replication lag stay within budgets.
- Report captures versions, inputs, row counts, invariants, outcomes, and known limits.

## 21. Common Mistakes

| Mistake | Consequence | Better Practice |
|---|---|---|
| Building only final schema on empty DB | Misses legacy data edge cases | Start from old schema with fixtures |
| Trusting migration version alone | Backfill may be incomplete | Verify data conversion state separately |
| SQL ran error-free = correct | Silent currency/timezone shifts | Semantic golden outputs |
| Testing readers without writers | Old app overwrites new fields | Read/write crossover + concurrency |
| Blind backfill UPDATEs | Overwrites newer writes | Conditional/version checks |
| Re-running non-idempotent jobs | Duplicate data or double scaling | Data versions, checkpoints, operation IDs |
| Using H2 instead of target engine | DDL/isolation/locking mismatches | PostgreSQL/Testcontainers |
| Editing applied migrations | Checksum drift, broken restores | Add new versioned migrations |
| Ignoring invalid indexes post-failure | Missing index despite tool finish | Inspect catalogs and repair safely |
| Skipping old event/schema tests | Replay breaks consumers | Serializer contract tests |
| Assuming down migrations restore data | Lost values/precision | Roll-forward and restore rehearsals |
| Measuring only migration speed | Hurts user p99 latency | Measure whole-system impact and lock budgets |
| Using raw prod dumps in CI | Exposes sensitive data | Synthetic/sanitized fixtures |
| Comparing counts without keys/values | Silent loss + duplication | ID/FK/amount/content reconciliation |
| Ignoring old backups | Broken upgrade path during restores | Retain migrations and run restore drills |

## 22. Self-Check Exercises

### Exercise 1. Why aren't fresh-install tests enough?

Schema v2 adds currency, and new code populates it everywhere. Production has one million legacy orders missing currency. What test is missing?

**Hint:** Build schema v1 with legacy rows, run migrations, and verify every invariant including missing values and edge cases.

### Exercise 2. Structural vs. semantic compatibility

App v1 treats amount as VND while app v3 begins writing USD. V1 can still SELECT all rows. Is that compatible?

**Hint:** No, because data meaning breaks even though SQL succeeds.

### Exercise 3. Re-running backfill

A job multiplies balances by 100, crashes after commit, and restarts. What must change?

**Hint:** Add a data format version/condition or operation ID, and test post-commit restarts to prevent double-multiplying.

### Exercise 4. Concurrent writer updates

Backfill reads NULL currency; the new API writes USD; backfill then writes VND. What test and protection are needed?

**Hint:** Two connections with barriers/latches, `WHERE currency IS NULL` or optimistic version checks per rules.

### Exercise 5. Expected output using the same function

Expected and actual values are both computed by the same new converter. Is this a strong test?

**Hint:** No—if the converter is buggy, both match wrongly. Use independent golden business outcomes.

### Exercise 6. Orphan data

A new FK fails because legacy data has order items without orders. Should we auto-delete those items to pass migrations?

**Hint:** Not by default; follow an approved remediation policy protecting audit trails and related data.

### Exercise 7. NOT NULL and defaults

Schema has `currency NOT NULL DEFAULT 'VND'`; an INSERT omitting currency succeeds. Is NOT NULL broken?

**Hint:** No. Default supplies the value; to test the constraint, explicitly pass NULL in a test transaction.

### Exercise 8. Index concurrently

A migration building an index concurrently is canceled. Can it blindly retry?

**Hint:** No. Inspect invalid index state and history before cleaning up/rebuilding.

### Exercise 9. Event v1 consumer

The broker still holds v1 events without currency, while the new consumer parses only v2. What must be tested?

**Hint:** Replay v1 through real serializers/adapters, handling missing fields and preserving monetary semantics.

### Exercise 10. PITR

Base backup is at schema V2; WAL replays past migration V3. Should V3 re-run?

**Hint:** Not automatically. Inspect schema/history at the recovery target.

### Exercise 11. Realistic load

DDL finishes in 2 seconds on 100 rows, yet production has 80 million rows. What testing is missing?

**Hint:** Rehearsals with representative data/locks/concurrency measuring WAL, locks, p99, and lag.

### Exercise 12. Contracting too early

Flyway reached V4 yet a batch worker still writes the old format. Can fallbacks be removed?

**Hint:** Not yet; prove all relevant writers/readers are ready first.

### Exercise 13. Code rollback

The new app already wrote USD orders. The team wants to roll back to the VND-only app. Is that safe?

**Hint:** Semantically unsafe; roll forward or patch the old app for compatibility.

### Exercise 14. Restoring from an old backup

Migrating a V10 backup up to V15—does that automatically restore data written after the backup timestamp?

**Hint:** No. Schema compatibility differs from RPO; backups/WAL and source reconciliation are needed.

### Exercise 15. Production data in CI

A team uploads raw production dumps to CI and masks PII there. Is this a safe default process?

**Hint:** No; sanitize inside a protected enclave before granting broad access, preferring synthetic data.

## 23. Summary

- **Tests must start from legacy-version data**, not just the final schema and fresh entities.
- **Compatibility includes semantics.** SQL can succeed while misinterpreting currency, timezones, enums, or statuses.
- **Expand, backfill, and contract are distinct states** requiring tests, especially with mixed old/new apps running.
- **Backfill is a concurrent writer.** Test idempotency, checkpoints, lost updates, rollbacks, ambiguous commits, and catch-up sweeps.
- **Verify invariants instead of trusting exit codes.** Row IDs, FKs, monetary amounts, constraints, and business outcomes are primary criteria.
- **Use real DBMSs for DBMS behavior.** H2 cannot replace PostgreSQL for DDL, locks, transactions, and migration failures.
- **Preserve artifacts and history for upgrading from old backups.** Applied migrations must remain reproducible with forward data handling.
- **Do not forget off-DB data.** Versioned JSON events, outboxes, search, caches, and files require testing.
- **Code rollback does not equal data rollback.** Once new formats are written, roll-forward may be required.
- **Release gates need measurable evidence**, spanning correctness, compatibility, performance, and restore rehearsals.

Testing migrations and legacy-data compatibility turns the promise of “zero-data-loss upgrades” into verifiable, repeatable criteria. A durable Java persistence layer does more than build a new schema: it **reads historical data accurately, converts safely under real load and failures, and recovers cleanly when upgrades do not go as planned**.
