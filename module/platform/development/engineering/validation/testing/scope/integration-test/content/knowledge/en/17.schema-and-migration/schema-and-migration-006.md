# Testing Application Compatibility During Schema Transitions

## 1. The Problem: Migrations Succeed Yet Deployments Still Fail

A Spring Boot system may run smoothly on a developer's machine, Flyway reports migration success, and all integration tests for the **latest application version** pass. Yet when deployed to Kubernetes via rolling update, some old-version pods are still serving requests. They read or write a column that was just renamed and start throwing SQL errors. An older Kafka consumer continues processing events from a backlog; a backfill job updates new data without handling writes the old version just made. Minutes later, users see stale customer names even though the HTTP API returned success.

This is not a migration syntax error. It is a **compatibility failure across application versions, schema states, and data during the transition window**.

In the **Schema and Migration** chapter, this lesson explains how to design integration tests for the requirement:

> While deploying a database change, concurrently running application versions, background workers, and related consumers must read and write data accurately across every schema state they can encounter.

The material belongs to the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module, where learners build integration tests using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to verify real interactions across APIs, services, databases, messaging, and external dependencies on CI.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **syntactically valid** migrations from **multi-version deployment-compatible** migrations.
2. Construct a matrix of old/new applications × pre/mid/post-transition schemas.
3. Design an `expand → coexist → backfill → cutover → contract` sequence without breaking older versions.
4. Test dual-column read/write behavior during dual-write phases and handle data drift.
5. Write integration tests on PostgreSQL Testcontainers and Flyway with explicit migration milestones.
6. Detect failures caused by constraints, transactions, locks, backfills, Kafka consumers, or stale caches during rollouts.
7. Design application rollbacks that do not require destructive schema rollbacks.
8. Integrate these checks into CI as repeatable quality gates.

## 2. Three Compatibility Dimensions That Must Be Tested

A schema migration can alter column names, data types, constraints, indexes, or table relationships. Separate three questions:

**Schema compatibility:** are the SQL statements/ORM mappings used by currently running applications still valid?

**Data compatibility:** are values written by one version understood accurately, completely, and without staleness by the other version?

**Operational compatibility:** can rolling deployments, backfills, locks, retries, rollbacks, schedulers, and message consumers operate concurrently without data loss or unacceptable downtime?

Example of renaming `orders.customer_name` to `orders.customer_display_name`:

- Adding the new column while keeping the old column can satisfy *schema compatibility*.
- If the old version still updates `customer_name` while the new version always reads backfilled `customer_display_name`, data goes stale: *data compatibility* fails.
- If `NOT NULL` is added to the new column while the old version still inserts without providing it, old-version requests fail: *operational compatibility* fails.

### 2.1. Layers of Evidence

| Evidence | What Can Be Concluded | What Remains Unproven |
|---|---|---|
| Flyway `migrate()` succeeds | Migrations execute on the test database | Old version still works, data remains right |
| Hibernate `ddl-auto=validate` passes | Current entity mappings match schema well enough to validate | Old release mappings match this schema |
| New-version repository tests pass | New version queries work within test scope | Mixed-version deployments are compatible |
| Old SQL + new SQL run on Postgres | Those two tested SQL samples remain valid | Old binary and all real code paths are verified |
| Old and new apps handle requests on one DB | Partial coexistence works | Backfills/races/consumers/rollbacks are all safe |
| CI runs full version matrix & failure paths | Strong evidence of deployability | Does not replace production metrics monitoring |

Never take one test and infer it proves the entire matrix.

## 3. "Breaking" Schema Changes Seen from the Application

The following changes call for caution when multiple versions coexist:

| Change | Risk to Old Code | Risk to New Code |
|---|---|---|
| Immediately renaming `customer_name` to `customer_display_name` | Old SQL cannot find the column | New code works alone, yet deploy is unsafe |
| Dropping an old column | Old entity mappings/repositories fail | Application rollback becomes difficult |
| Adding a `NOT NULL` column without a default | Old inserts omitting column fail | New fixtures may need to supply extra fields |
| Shrinking `VARCHAR(500)` to `VARCHAR(100)` | Legacy values or new payloads rejected/truncated | Data may become incompatible |
| Converting `TEXT` to `INTEGER` | Old SQL/serialization mismatches types | Data conversion may be non-deterministic |
| Changing a unique key | Old code may insert previously valid values | New code needs updated idempotency/validation |
| Removing an enum value | Old consumers may still write that value | New readers may fail parsing legacy rows |
| Splitting one table into two | Old code still writes to old model | New code may read out-of-sync copy |
| Bidirectional sync triggers | Can preserve compatibility | Risks loops, write-ordering issues, monitoring gaps |
| Adding an index | SQL usually still runs | Lock/resource usage can impact production |

Actual risk depends on PostgreSQL version, table size, JDBC driver, ORM mappings, transaction modes, and deployment topology. Never generalize "ADD COLUMN is always zero-downtime."

### 3.1. One Question Before Every Migration

> While the new column exists and old pods are still running, will **every real SQL statement** from the old version remain valid and preserve the same business semantics?

If the answer is "don't know," do not deploy based solely on new-version tests.

## 4. The Time Model: Schemas Do Not Change Simultaneously with All Apps

In reality:

- Flyway migrations are usually applied **once** to a database shared by instances.
- Rolling deployments swap instances one by one, not all at once.
- Consumers, cron jobs, or batch workers may run binaries from an earlier release.
- Message backlogs may carry legacy payloads even after all HTTP pods are new.
- Data backfills can run for minutes or hours; some rows are converted while others are not.
- An application rollback may be triggered after the schema has already been expanded.

~~~mermaid
flowchart LR
    A[Schema S0: old column only] --> B[S1: add new column, nullable]
    B --> C[Coexist: App A and App B]
    C --> D[Backfill + reconcile]
    D --> E[S2: new data complete, constraint]
    E --> F[Cutover readers]
    F --> G[S3: relax old column constraint]
    G --> H[App D reads/writes only new column]
    H --> I[S4: drop old column when safe]
~~~

Each arrow is a **boundary that needs testing**, not a single "Run migration" button.

## 5. Running Scenario: Renaming a Customer Name Field

Suppose the initial schema is:

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_name TEXT NOT NULL,
    status VARCHAR(20) NOT NULL
);
~~~

**Legacy application A**:

~~~sql
INSERT INTO orders (id, customer_name, status)
VALUES (?, ?, ?);

SELECT customer_name
FROM orders
WHERE id = ?;

UPDATE orders
SET customer_name = ?
WHERE id = ?;
~~~

Business requirement: move display name to `customer_display_name` to gradually support a new data model. Zero orders may be lost, stale names must never be returned, and application version rollback must remain possible if issues appear after rolling deployment.

### 5.1. Assumptions

- PostgreSQL, Spring Boot + JDBC/JPA, and Flyway.
- Release A only understands `customer_name`.
- Newer releases can be designed to work with both columns during a transition period.
- `customer_name` is currently `NOT NULL`.
- Migrations do not alter or delete customer data beyond the transition requirement.
- The database is shared across pods/workers; no maintenance downtime window is permitted.

This scenario is intentionally structured to teach **multi-step compatibility**; a real project may also require tenant guards, audit trails, triggers, CDC, or other strategies.

## 6. Expand: Adding Capability Without Removing the Old Contract

### 6.1. Schema S1

Flyway migration `V2__expand_customer_display_name.sql`:

~~~sql
ALTER TABLE orders
    ADD COLUMN customer_display_name TEXT;
~~~

The new column is **nullable** and leaves the old column untouched. Release A can still:

- Insert only `id, customer_name, status`.
- Query/update `customer_name`.
- Execute joins/constraints relying on the old column as before.

Key point: **do not** add `NOT NULL` to the new column while A can still insert. An insert from A omitting `customer_display_name` must continue succeeding in S1.

### 6.2. Why Is Immediate Rename Breaking?

Never start with:

~~~sql
ALTER TABLE orders
    RENAME COLUMN customer_name TO customer_display_name;
~~~

If pod A executes `SELECT customer_name ...`, PostgreSQL throws a missing-column error. Deploying pod B successfully does not fix live pod A instances.

**Expand principle:** add new tables/columns/indexes/capabilities such that **currently running releases are not forced to change immediately**.

### 6.3. A New Nullable Column Does Not Mean Complete Data

Right after `ALTER TABLE`, historical rows look like:

~~~text
id       customer_name       customer_display_name
O-001    Nguyễn An          NULL
O-002    Trần Bình          NULL
~~~

Hence, B must not read `customer_display_name` directly assuming non-null in S1.

## 7. Designing Application Releases and Each Release's Responsibilities

Distinguish four "application contracts" to avoid confusion when relaxing constraints:

| Release | Reads Name From | Writes Name To | Can Run On |
|---|---|---|---|
| **A — legacy** | `customer_name` | Only `customer_name` | S0, S1; incompatible once new constraint lands |
| **B — compatibility** | `customer_name` as primary source | **Both** columns, same transaction | S1, S2, S3; incompatible with S0/S4 |
| **C — cutover reader** | `customer_display_name` | **Both** columns, same transaction | S2, S3; incompatible with S0/S4 |
| **D — new-only** | `customer_display_name` | Only `customer_display_name` | S3, S4; incompatible with S0/S1 |

B and C write both columns because the old column stays `NOT NULL` until step S3. D writes only the new column **after** `customer_name` becomes nullable in S3; deploying D earlier causes PostgreSQL to reject `INSERT` under the old constraint.

This is a **conditional example matrix**. If the database uses triggers to maintain the old column or an equivalent mechanism, the matrix changes, and trigger logic must be tested accordingly.

### 7.1. Why Does B Read from the Old Column During Coexistence?

Suppose backfill copied:

~~~text
customer_name = "Nguyễn An"
customer_display_name = "Nguyễn An"
~~~

Then A updates the name:

~~~sql
UPDATE orders
SET customer_name = 'Nguyễn Anh'
WHERE id = ?;
~~~

Now:

~~~text
customer_name = "Nguyễn Anh"
customer_display_name = "Nguyễn An"  -- stale
~~~

If B prioritizes reading the new column, clients see the old name. B reads `customer_name` while A writers remain active, and **dual-writes** when B itself updates. Only after A is gone do we reconcile and switch to C reading the new column.

**Core insight:** `COALESCE(customer_display_name, customer_name)` only solves NULL values; it **fails** when both columns are non-null and have drifted apart.

### 7.2. Account for Background Jobs and Consumers

Never declare "no more release A" just because all HTTP pods are updated:

- Kafka consumer A might still be draining a retry topic.
- Scheduled worker A might launch from an un-updated CronJob image.
- Batch importer A might still populate the old column.
- Another deployment or sibling service sharing the schema might not be upgraded yet.
- An automated rollback might reintroduce A.

Only after inventorying all active writers and rollback paths should read authority move to the new column.

## 8. Dual-Write: Both Values Must Stay Consistent in One Transaction

### 8.1. Update Example

For B/C, SQL should update both fields together:

~~~sql
UPDATE orders
SET customer_name = :displayName,
    customer_display_name = :displayName
WHERE id = :orderId;
~~~

For inserts:

~~~sql
INSERT INTO orders(
    id, customer_name, customer_display_name, status
)
VALUES (
    :id, :displayName, :displayName, :status
);
~~~

When targeting the same database, same transaction, and single statement, both columns share **single-statement** atomicity. If a service splits two UPDATE statements, they must participate in the same transaction and be tested for rollback when the second statement fails.

### 8.2. Spring Service Example Using JdbcTemplate

~~~java
@Service
public class CompatibleOrderWriter {

    private final NamedParameterJdbcTemplate jdbc;

    public CompatibleOrderWriter(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void rename(UUID orderId, String newName) {
        int count = jdbc.update("""
                UPDATE orders
                SET customer_name = :name,
                    customer_display_name = :name
                WHERE id = :id
                """,
                Map.of("name", newName, "id", orderId));

        if (count != 1) {
            throw new OrderNotFoundException(orderId);
        }
    }
}
~~~

This example requires matching Spring, Java, and domain exception imports. Within a single `UPDATE`, consistency between both columns is guaranteed by PostgreSQL at the statement boundary; `@Transactional` remains useful when the method performs additional DB writes.

### 8.3. Cross-System Dual-Write Differs from Single-Database Dual-Write

When moving to **another table, another database, or a Kafka topic**, two writes no longer automatically share a local database transaction. Calling:

~~~java
repository.save(order);
kafkaTemplate.send("order-updated", event);
~~~

does not create an atomic commit between PostgreSQL and Kafka simply because JDBC `@Transactional` is present. When cross-system consistency is required, design a transactional outbox, CDC, or controlled idempotent reconciliation.

### 8.4. Testing a Writer Failing Mid-Way

In a two-statement pattern:

~~~text
BEGIN
  UPDATE orders SET customer_name = 'New'
  INSERT INTO display_name_history ...  -- intentionally triggers constraint error
ROLLBACK
~~~

Integration tests must verify **both the old column change and the auxiliary table roll back**. However, if the test method itself is wrapped in Spring TestContext `@Transactional`, it can accidentally mask the service's transaction boundary. When real commit/rollback is under test, call the service through its Spring proxy and inspect from an independent transaction afterward.

## 9. Backfill: Migrating Historical Data While Writers Keep Running

### 9.1. Goal

Backfill copies old names to the new column for rows that are missing or out of sync:

~~~sql
UPDATE orders
SET customer_display_name = customer_name
WHERE customer_display_name IS DISTINCT FROM customer_name;
~~~

PostgreSQL's `IS DISTINCT FROM` is a **null-safe** comparison:

- If new is `NULL` and old is non-null → row updates.
- If both values match → no wasted update.
- If both are NULL → not treated as different.

This SQL is semantically valid while `customer_name` remains the **authoritative source** during coexistence. Never keep running it after C/D shift authority to the new column and may intentionally diverge.

### 9.2. Avoid Running One Giant Unbounded UPDATE

On tables with millions of rows, a single transaction updating the whole table can:

- Hold prolonged row locks competing with live requests.
- Cause WAL spikes, replication lag, and autovacuum pressure.
- Exhaust connection pools.
- Trigger timeouts across APIs, consumers, or backups.
- Be difficult to pause or resume during incidents.

A batched PostgreSQL pattern:

~~~sql
WITH batch AS (
    SELECT id
    FROM orders
    WHERE customer_display_name IS DISTINCT FROM customer_name
    ORDER BY id
    LIMIT 500
    FOR UPDATE SKIP LOCKED
)
UPDATE orders AS o
SET customer_display_name = o.customer_name
FROM batch
WHERE o.id = batch.id
RETURNING o.id;
~~~

Execute each batch in its own transaction, emit row count and duration metrics, and stop when no rows need sync or per policy. `SKIP LOCKED` avoids blocking on rows locked by active transactions, yet a run returning 0 rows **does not prove all rows are synced** while locks or active writers remain. A reconciliation pass is required after old writers stop.

### 9.3. Backfill Must Not Depend on Incidental Ordering

Some strategies paginate with cursor `id > lastId`. That works well for scanning historical rows, yet **does not protect** lower-ID rows updated by an old writer after the cursor passed them.

Fix: after all old writers have stopped, run a full **reconciliation scan** and verify:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE customer_display_name IS DISTINCT FROM customer_name;
~~~

Only cut over when the drift metric reaches 0 under an established steady-state condition. While old writers remain active, count=0 at a single instant does not guarantee zero drift moments later.

### 9.4. Resume and Retry

Backfill jobs should:

- Be safe to rerun without corrupting data.
- Bound batch sizes and retry/backoff limits.
- Record progress checkpoints and processed row counts.
- Never hold one transaction across millions of rows.
- Support pause/resume and clean shutdown.
- Use clear keys and predicates; never overwrite authoritative new data post-cutover.
- Emit metrics for replication lag, deadlocks, lock waits, and query durations.

**Idempotent backfill** does not mean running once suffices while old writers keep writing. It means rerunning never makes state worse and converges toward the right state.

## 10. Cutover: Switching the Read Source After Old Writers Are Gone

### 10.1. Preconditions for Entering Phase C

Before deploying C to read `customer_display_name`:

1. Schema S1 exists on the real database.
2. All A writers have been replaced by B, including HTTP pods, jobs, and consumers.
3. Rollback to A is disabled per process, or a compatibility-preserving rollback strategy exists.
4. Backfill/reconciliation completed.
5. Drift queries confirm both columns match at steady state.
6. B dual-writes properly and has passing integration tests on PostgreSQL.
7. Dashboards track errors, drift, latency, and queue backlogs.

Then C can read `customer_display_name` while continuing to **dual-write** so the old `NOT NULL` column does not fail.

### 10.2. Do Not Drive Cutover by Feature Flag Alone If Schema Is Unready

A flag `read_new_customer_name=true` toggles read logic in deployed code, yet:

- A flag does not create columns.
- A flag does not fix data drift.
- A flag does not eliminate writer A.
- A flag does not guarantee new values were backfilled.
- Flag divergence across pods can expose inconsistent data to users.

Feature flags control phase transitions; they are not compatibility certificates.

### 10.3. Testing Read Consistency

A test needs historical, new, and recently updated rows:

~~~text
Given:
  Row A existed prior to S1, customer_display_name initially NULL.
  Row B created by B: both columns equal.
  Row C was updated by A after a backfill batch.
When:
  Stop all old writers.
  Run reconciliation until drift=0.
  Deploy/enable C reading new column.
Then:
  API returns accurate names for A, B, and C.
  All rows have non-null new names.
  New updates via C keep both columns synced.
~~~

Never assert only rows created by B; historical rows and rows modified by A are where bugs hide.

## 11. Contract: Tightening Constraints and Dropping Old Columns in Stages

### 11.1. S2 — Ensuring the New Column Is Non-Null

Once A is gone and backfill finishes, add the constraint:

~~~sql
ALTER TABLE orders
    ADD CONSTRAINT orders_display_name_nn
    CHECK (customer_display_name IS NOT NULL)
    NOT VALID;

ALTER TABLE orders
    VALIDATE CONSTRAINT orders_display_name_nn;
~~~

In PostgreSQL, `NOT VALID` defers checking **historical rows**, while the CHECK constraint still applies to newly inserted or updated rows. Therefore, **never** add this constraint while A still inserts populating only the old column!

To convert the column to formal `NOT NULL`, run:

~~~sql
ALTER TABLE orders
    ALTER COLUMN customer_display_name SET NOT NULL;
~~~

Whether PostgreSQL leverages an already-validated CHECK constraint to skip a full table scan depends on PostgreSQL version and execution plan; DDL can still acquire locks. Test against representative schemas and data, set sensible lock/statement timeouts, and check replication impact.

Migration V3 should run **only after** batched backfills and precondition monitoring pass; do not bundle V2 and V3 to execute automatically together on a single deploy when the table contains unconverted legacy data.

### 11.2. S3 — Relaxing the Old Column's Constraint

When preparing D to write only the new column:

~~~sql
ALTER TABLE orders
    ALTER COLUMN customer_name DROP NOT NULL;
~~~

Why? If `customer_name` stays `NOT NULL` while D executes:

~~~sql
INSERT INTO orders(id, customer_display_name, status)
VALUES (?, ?, ?);
~~~

PostgreSQL rejects it because D omitted `customer_name`. This is a schema transition hazard easily missed in unit tests.

In schema S3, with the old column nullable and the new column NOT NULL, both C (dual-write) and D (new-only) can coexist during rolling updates.

### 11.3. S4 — Dropping the Old Column Only When Nothing Depends on It

Once all C and B instances are retired, rollbacks only target S3/S4-compatible releases, and no old queries remain:

~~~sql
ALTER TABLE orders
    DROP COLUMN customer_name;
~~~

**Never** drop early while C still dual-writes the old column: C will fail on SQL even though its reads already switched.

Beyond the application, check dashboards, BI, ETL, stored procedures, cron jobs, database views, data exports, and downstream CDC connectors. Non-Spring systems often still reference legacy column names.

### 11.4. Valid Schema States and Releases

| Phase | Schema | Releases Able to Serve Traffic | Forbidden |
|---|---|---|---|
| P0 | S0: old column only NOT NULL | A | Deploying B/C/D before expand |
| P1 | S1: new column nullable | A and B | B reading new column as authoritative while A writes |
| P2 | S1, backfill running | A and B | Adding new NOT NULL before A stops |
| P3 | S2: new column NOT NULL | B and C | Rolling back to A |
| P4 | S3: old column nullable, new column NOT NULL | C and D | Dropping old column while C dual-writes |
| P5 | S4: new column only | D | Rolling back to B/C/A |

A single release may span multiple milestones, yet the rule holds: **only roll out code compatible with the current schema and data state at that moment**.

## 12. Test Matrix Goes Beyond Two "Old/New" Cells

### 12.1. Matrix Unit

Represent test cases as:

~~~text
(app release,
 schema state,
 data state,
 background writer version,
 traffic / request type)
    → expected behavior
~~~

Two tests sharing the same app and schema yet differing in data state can produce opposite outcomes. For example, B works when `customer_display_name=NULL`, whereas C is safe only after reconciliation.

### 12.2. Minimum Matrix

| App / Schema | S0 Legacy | S1 Expanded | S2 New Data/Constraint | S3 Old Nullable | S4 Old Dropped |
|---|---|---|---|---|---|
| A legacy | PASS | PASS | FAIL / disallowed | FAIL / disallowed | FAIL |
| B compat, read old / dual-write | FAIL | PASS | PASS | PASS | FAIL |
| C read new / dual-write | FAIL | Pre-cutover | PASS | PASS | FAIL |
| D new-only | FAIL | Pre-deploy | FAIL due to old NOT NULL | PASS | PASS |

A **PASS** cell is a requirement to verify, not an assumed default. "Disallowed" marks phases blocked by the rollout contract. You do not need to force every release to run on every schema if deployment strategy never promises that combination; however, verify that your orchestrator **never schedules the wrong version into the wrong phase**.

### 12.3. Diverse Test Input Data

Include at least:

- Unbackfilled historical rows (new column NULL).
- Backfilled rows (both equal).
- Rows created by B dual-write.
- Rows modified by A after backfill (containing drift).
- Rows with Unicode/diacritics such as `Nguyễn Thị Ánh`.
- Rows with empty strings, whitespace, or boundary lengths per business rules.
- Rows containing quotes or special characters to verify parameter binding.
- Rows experiencing concurrent updates or backfill races.
- Soft-deleted rows or rows belonging to other tenants if multi-tenant.

Never rely on a single clean row fixture, as it misses drift and constraint compatibility bugs.

## 13. Testcontainers + Flyway: Reproducing Real Migration Milestones

### 13.1. Why Real PostgreSQL?

A migration can behave markedly differently between PostgreSQL and H2 regarding:

- `ALTER TABLE`, `NOT VALID`, `VALIDATE CONSTRAINT`.
- Locking and `FOR UPDATE SKIP LOCKED`.
- `CREATE INDEX CONCURRENTLY`.
- JSONB, UUID, collations, generated columns.
- Transactions and constraint behavior.
- Row counts, query plans, and replication-related effects.

Therefore, **migration compatibility tests for PostgreSQL production should run on PostgreSQL Testcontainers**. H2 suits some unit/fast tests, not PostgreSQL DDL oracles.

### 13.2. Suggested Dependencies

Illustrative Maven fragment for a Spring Boot project managing versions:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
  </dependency>
  <dependency>
    <groupId>org.flywaydb</groupId>
    <artifactId>flyway-core</artifactId>
  </dependency>
  <dependency>
    <groupId>org.flywaydb</groupId>
    <artifactId>flyway-database-postgresql</artifactId>
  </dependency>
  <dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
  </dependency>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
  </dependency>
  <dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
  </dependency>
</dependencies>
~~~

In newer Flyway releases, the database-specific PostgreSQL module may be required; manage versions via your official BOM and dependency setup. Classes `org.flywaydb.core.Flyway`, `org.testcontainers.containers.PostgreSQLContainer`, and `JdbcTemplate` in examples apply when dependencies align.

### 13.3. Illustrative Migration Versions

~~~text
db/migration/
  V1__create_orders.sql
  V2__expand_customer_display_name.sql
  V3__enforce_display_name_not_null.sql
  V4__make_legacy_name_nullable.sql
  V5__drop_customer_name.sql
~~~

**Never automatically apply V3/V4/V5 simply because V2 deployed.** In real systems, these migrations ship in phased release artifacts and/or are gated by deployment controls. Putting unapproved scripts onto the same classpath where default Flyway startup migrates to latest poses serious risk.

Backfill is usually a **separate job** between V2 and V3, with metrics and retries, rather than assuming a massive SQL migration completes quickly during pod startup.

### 13.4. Migration V1: Legacy Schema

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_name TEXT NOT NULL,
    status VARCHAR(20) NOT NULL
);
~~~

### 13.5. Migration V2: Expand

~~~sql
ALTER TABLE orders
    ADD COLUMN customer_display_name TEXT;
~~~

### 13.6. Migration V3: Only After Reconciliation

~~~sql
ALTER TABLE orders
    ADD CONSTRAINT orders_display_name_nn
    CHECK (customer_display_name IS NOT NULL)
    NOT VALID;

ALTER TABLE orders
    VALIDATE CONSTRAINT orders_display_name_nn;

ALTER TABLE orders
    ALTER COLUMN customer_display_name SET NOT NULL;
~~~

### 13.7. Migrations V4 and V5: After Respective Releases

~~~sql
-- V4__make_legacy_name_nullable.sql
ALTER TABLE orders
    ALTER COLUMN customer_name DROP NOT NULL;
~~~

~~~sql
-- V5__drop_customer_name.sql
ALTER TABLE orders
    DROP COLUMN customer_name;
~~~

**Practical warning:** the example shows five migrations to illustrate milestones. In a test running against a **brand-new empty database**, V1→V5 will all pass without live traffic; that does not prove V3 is safe while A still runs. Compatibility tests must stop at each target version, seed data, and simulate the respective writers.

## 14. JUnit Verifying Old and New SQL on the Expanded Schema

### 14.1. Test Objectives

At S1 (Flyway target 2), execute representative SQL for A and B on **the same PostgreSQL instance**:

1. A's insert omitting the new column still succeeds.
2. A's select/update of the old column still succeeds.
3. B inserts and updates both columns.
4. B's persisted data has consistent values across both columns.
5. Rows created by A have `customer_display_name=NULL` as expected without crashing tests.

### 14.2. JUnit Jupiter + Testcontainers Code

~~~java
package com.example.shop.migration;

import static org.assertj.core.api.Assertions.assertThat;

import java.util.UUID;
import org.flywaydb.core.Flyway;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class ExpandSchemaCompatibilityIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void oldAndCompatibilityWritersWorkOnExpandedSchema() {
        var dataSource = new DriverManagerDataSource(
                postgres.getJdbcUrl(),
                postgres.getUsername(),
                postgres.getPassword());

        Flyway.configure()
                .dataSource(dataSource)
                .locations("classpath:db/migration")
                .target("2")
                .load()
                .migrate();

        JdbcTemplate jdbc = new JdbcTemplate(dataSource);

        UUID oldId = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO orders(id, customer_name, status)
                VALUES (?, ?, ?)
                """,
                oldId, "Nguyễn An", "CREATED");

        String oldName = jdbc.queryForObject(
                "SELECT customer_name FROM orders WHERE id = ?",
                String.class, oldId);

        assertThat(oldName).isEqualTo("Nguyễn An");

        String newColumnForOldRow = jdbc.queryForObject(
                """
                SELECT customer_display_name
                FROM orders WHERE id = ?
                """,
                String.class, oldId);

        assertThat(newColumnForOldRow).isNull();

        UUID compatibleId = UUID.randomUUID();
        jdbc.update("""
                INSERT INTO orders(
                    id, customer_name, customer_display_name, status
                ) VALUES (?, ?, ?, ?)
                """,
                compatibleId, "Trần Bình", "Trần Bình", "CREATED");

        String[] both = jdbc.queryForObject(
                """
                SELECT customer_name, customer_display_name
                FROM orders WHERE id = ?
                """,
                (rs, rowNum) -> new String[] {
                    rs.getString(1), rs.getString(2)
                },
                compatibleId);

        assertThat(both).containsExactly("Trần Bình", "Trần Bình");
    }
}
~~~

**Preconditions:** exact `V1`/`V2` migrations exist on the test classpath, higher versions are excluded by Flyway target, and JDBC/Testcontainers dependencies are ready. This is a SQL compatibility test at the **database boundary**; it does not run A/B as real binaries, so never treat it as a replacement for testing actual release images.

### 14.3. What If the Application Uses Spring TestContext?

You can use `@SpringBootTest` or `@JdbcTest` + `@AutoConfigureTestDatabase(replace=NONE)` configured with PostgreSQL Testcontainers. However, when a test needs to step through migrations S0→S1→S2 on **the same database**, managing Flyway explicitly inside a test class as shown above is usually clearer than letting Spring Boot auto-migrate straight to latest on context startup.

If using `@SpringBootTest`, ensure:

- The application does not automatically trigger V3/V4/V5 migrations out of scenario.
- Spring context does not keep a connection pool pointing to a stopped container.
- No background scheduler/consumer writes to tables before test fixtures are ready.
- Test setup maintains explicit database ownership.

## 15. Tests Catching Stale Data After Backfill

### 15.1. Incident to Reproduce

Sequence:

~~~text
1. Schema S1, A and B running concurrently.
2. Backfill copies customer_name → customer_display_name.
3. A updates customer_name for an order.
4. New column becomes stale.
5. B must keep reading the old field or wait for reconciliation before cutover.
~~~

### 15.2. Intentional SQL Regression Test

~~~java
@Test
void oldWriterAfterBackfillCreatesDriftUntilReconciled() {
    UUID id = UUID.randomUUID();

    jdbc.update("""
            INSERT INTO orders(
                id, customer_name, customer_display_name, status
            ) VALUES (?, ?, ?, ?)
            """,
            id, "Old Name", "Old Name", "CREATED");

    // Simulate release A's SQL executing after backfill.
    jdbc.update("""
            UPDATE orders SET customer_name = ?
            WHERE id = ?
            """,
            "Updated Name", id);

    Integer driftBefore = jdbc.queryForObject("""
            SELECT COUNT(*) FROM orders
            WHERE id = ?
              AND customer_display_name
                  IS DISTINCT FROM customer_name
            """,
            Integer.class, id);

    assertThat(driftBefore).isEqualTo(1);

    // Reconciliation while old field remains authoritative.
    jdbc.update("""
            UPDATE orders
            SET customer_display_name = customer_name
            WHERE id = ?
              AND customer_display_name
                  IS DISTINCT FROM customer_name
            """,
            id);

    Integer driftAfter = jdbc.queryForObject("""
            SELECT COUNT(*) FROM orders
            WHERE id = ?
              AND customer_display_name
                  IS DISTINCT FROM customer_name
            """,
            Integer.class, id);

    assertThat(driftAfter).isZero();
}
~~~

This is an **additional illustrative method** for a class that already has `JdbcTemplate jdbc` and S1 prepared (e.g., set up in `@BeforeEach` or a fixture wrapper). It is not runnable standalone without schema setup. Its purpose is verifying drift/reconcile logic, **not** claiming a single reconcile suffices while A keeps writing.

### 15.3. Running Backfill Multiple Times

Tests should assert:

- The first run updates only differing rows.
- The second run leaves already-synced rows untouched.
- If A writes again, the next reconciliation detects the drift.
- Under concurrent updates, zero stale rows remain **once A has stopped** and reconciliation reaches steady state.
- The job never writes across tenants or overwrites rows switched to the new authoritative source after cutover.

Never force both values to match once business requirements have shifted and the new column is intentionally allowed to differ from the old column.

## 16. Contract Tests: New Constraints Must Activate at the Right Time

### 16.1. Negative Test: A Cannot Write Once New NOT NULL Exists

After V3, test A's SQL:

~~~java
assertThatThrownBy(() -> jdbc.update("""
        INSERT INTO orders(id, customer_name, status)
        VALUES (?, ?, ?)
        """,
        UUID.randomUUID(), "Name from old version", "CREATED"))
    .isInstanceOf(DataIntegrityViolationException.class);
~~~

When S2 has `customer_display_name NOT NULL`, this test demonstrates **why A is forbidden** at S2. It is a guardrail test, not an expected PASS for the A/S2 combination.

In PostgreSQL, after a statement violates a constraint inside a transaction, the transaction enters an aborted state. Do not run further DB assertions inside that failed transaction; isolate tests/transactions or allow rollback before querying.

### 16.2. Negative Test: D Cannot Insert Before V4

At S2, the old column `customer_name` is still `NOT NULL`:

~~~java
assertThatThrownBy(() -> jdbc.update("""
        INSERT INTO orders(id, customer_display_name, status)
        VALUES (?, ?, ?)
        """,
        UUID.randomUUID(), "New name", "CREATED"))
    .isInstanceOf(DataIntegrityViolationException.class);
~~~

After V4, this exact insert must succeed. That test confirms the **phase-transition barrier** D/S2 → D/S3.

### 16.3. Tests Should Not Share a Single Database Already Migrated to V5

To compare milestones, use:

- A dedicated database/schema per phase.
- Or a test workflow applying migrations step-by-step and asserting before/after.
- Never reset production-like schemas using `flyway.clean()` if connections might point to shared data.
- On a Testcontainers disposable database, clean may be permitted in explicit tests, though fresh containers/schemas remain preferable to avoid scope mistakes.

Rely on `flyway_schema_history` to know which versions actually ran, never inferring schema state from an application image tag.

## 17. Testing Real Binaries: Do Not Test Only Rewritten SQL

### 17.1. Why Keep an Actual Old Release Artifact?

A JUnit test in release B's repository can rewrite A's SQL from memory. Yet real release A might also run:

- Hibernate entity mappings expecting the old column in many queries.
- Native SQL in reporting.
- Startup `ddl-auto=validate`.
- Schedulers updating other tables.
- SQL projections or stored procedures omitted by hand-written simulation tests.

Therefore, for high-risk changes, CI should pull **the actual released A artifact/image**, rather than recompiling A's source from the current branch.

### 17.2. HTTP Coexistence Test Diagram

~~~mermaid
flowchart TD
    T[JUnit orchestrator] --> M[Flyway migrator to S1]
    M --> PG[(PostgreSQL Testcontainer)]
    T --> OLD[App A release image container]
    T --> NEW[App B candidate image container]
    OLD --> PG
    NEW --> PG
    T --> OA[HTTP API A: create/update/read]
    T --> NA[HTTP API B: create/update/read]
    OA --> OLD
    NA --> NEW
    T --> V[SQL probe + drift assertions]
    V --> PG
~~~

Both app containers must connect to the same Postgres instance (via Testcontainers network alias or valid Docker networking) and the same S1 schema. Neither may auto-migrate to latest at startup; the test orchestrator controls the migration version.

### 17.3. Running Two Versions Together

Practical test procedure:

1. Start PostgreSQL Testcontainer and wait for readiness.
2. Run Flyway to S1 (V2) using a separate migrator.
3. Start app A's image with its DB URL pointing to the container and **disable startup migration** for A if outside its ownership.
4. Start app B's image against the same DB, configured for dual-write/read-old.
5. Wait for HTTP readiness of both A and B.
6. Create an order through A, read through B.
7. Create an order through B, read through A.
8. Update through A after a backfill pass, confirming drift and B's read behavior remain right.
9. Reconcile, stop A, enable C reading the new column.
10. Assert DB rows, transaction invariants, and error logs.
11. Tear down apps, DB, and test network.

Each app needs a real **readiness probe**, not merely confirming the container process started. Additional SQL compatibility tests are very useful, yet do not replace this step when deployment compatibility is required.

### 17.4. A Limitation of the Testcontainers Image Matrix

To test with real binary A, CI needs permissions to pull A's artifact/image, safe secret configuration, and clear version pinning. If the artifact is unavailable, document a **coverage gap** instead of claiming old/new compatibility is proven.

Never place production credentials or PII into test containers; use fake secrets, synthetic fixtures, and isolated databases.

## 18. Mixed-Version Tests Must Verify Business Behavior

### 18.1. Bidirectional Cross-Version Test

A strong scenario:

~~~text
Given:
  PostgreSQL S1, A and B ready.
When:
  A creates order X.
Then:
  B reads X with accurate customer_name from old source.
When:
  B renames order X.
Then:
  A reads the updated name.
When:
  A renames order X again.
Then:
  B still reads the accurate name updated by A.
Finally:
  Verify drift is observed/reconciled per policy.
~~~

The catch is that **A does not update the new column**, so B must read the old column until old writers disappear. Testing only "B writes then B reads" misses the most basic risk.

### 18.2. Testing Old Consumers Against New Writer Data

If Kafka event handler A is still running:

- A B API request creates a row populating both columns.
- Consumer A receives an event and updates only the old column.
- B must still observe data from the legacy source of truth.
- Only after consumer A is upgraded and backlogs/processing stabilize should reconciliation and cutover proceed.

Consumers require fixtures committed before executing in a separate transaction; use unique eventId/orderId values and deadline-bounded polling for business state instead of `Thread.sleep`.

### 18.3. DTO/API Contracts Differ from Schema Contracts

Renaming a schema column does not require changing JSON fields. If the old API returns:

~~~json
{
  "customerName": "Nguyễn An"
}
~~~

the new schema can still serve JSON `customerName` to maintain API compatibility. Changing schemas and public HTTP contracts simultaneously multiplies risk and demands versioning at both layers. Integration tests should separate:

- SQL/ORM mapping compatibility.
- HTTP JSON contract compatibility.
- Kafka event schema compatibility.
- Database migration compatibility.

Never let a new column name automatically force changes across external API fields.

## 19. Schema Migrations and JPA/Hibernate

### 19.1. A New JPA Mapping May Fail on an Old Schema

Release B:

~~~java
@Entity
@Table(name = "orders")
class OrderEntity {

    @Id
    private UUID id;

    @Column(name = "customer_name")
    private String customerName;

    @Column(name = "customer_display_name")
    private String customerDisplayName;
}
~~~

If B deploys onto S0, Hibernate may fail at `ddl-auto=validate` or during entity queries because the new column does not yet exist. Therefore, **expand schema first, deploy code B second**.

### 19.2. `ddl-auto=update` Is Not a Deployment Plan

Never use Hibernate auto-update to manage production migrations when rolling compatibility is required:

- Auto-update does not replace audited versioned migrations.
- It does not guarantee data handling, backfills, or rolling coexistence.
- It easily introduces divergence across environments.
- It may lack explicit locking, timeout, and rollback controls.

In migration integration tests, use **the actual deployed Flyway/Liquibase migrations**; you can enable `ddl-auto=validate` to detect mapping/schema mismatches without letting Hibernate auto-alter schemas and hide migration errors.

### 19.3. JPA Persistence Context Masks Changes from Old Writers

A test inside one transaction:

~~~java
OrderEntity order = entityManager.find(OrderEntity.class, id);

// Another connection updates customer_name.
String name = order.getCustomerName();
~~~

can still read the stale value from the persistence context, since Hibernate caches managed entities in its identity map. To verify **cross-version writes**, use an independent transaction/connection or `refresh`/`clear` and re-query at the right point. Understand isolation levels: PostgreSQL `READ COMMITTED` and `REPEATABLE READ` have different snapshot semantics.

An API test spanning two HTTP app containers naturally separates persistence contexts, yet must still watch for application/Redis caches returning stale data.

## 20. DDL Locks and Online Migrations Must Also Be Tested

### 20.1. Metadata Changes Do Not Mean Lock-Free

`ALTER TABLE` statements in PostgreSQL can acquire table locks. Even a tiny metadata change can wait behind a long-running transaction holding a lock; while waiting, incoming queries queue up behind the lock request.

Measure on real PostgreSQL with representative data:

- Lock acquisition time.
- Statement execution time.
- Number of blocked/delayed requests.
- WAL/replication lag.
- Deadlocks and `lock_timeout`.
- Connection pool impact.

Never run destructive stress tests on a production database to "verify directly"; use a test environment with realistic load and data.

### 20.2. Lock and Statement Timeouts

In test environments or controlled migrations:

~~~sql
SET lock_timeout = '3s';
SET statement_timeout = '30s';

ALTER TABLE orders
    ADD COLUMN customer_display_name TEXT;
~~~

These are **illustrative thresholds**, not universal recommendations. Understand session/transaction scope and DDL behavior before picking numbers. If a migration fails due to lock timeout, the pipeline must fail explicitly rather than continuing startup against a half-migrated schema.

### 20.3. Creating Concurrent Indexes

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_display_name
    ON orders(customer_display_name);
~~~

In PostgreSQL, `CREATE INDEX CONCURRENTLY` cannot run inside a normal transaction block. Migration tools like Flyway have ways to configure a script to run non-transactionally (e.g., compatible metadata/config per version), or run it as a separate controlled operation.

Migration tests must use the exact execution mode: if a test runs the SQL directly outside a transaction while production Flyway wraps scripts in a transaction, a green test does not reflect real deployment.

### 20.4. Constraint Validation Can Be Resource-Intensive

`VALIDATE CONSTRAINT` scans historical data. `SET NOT NULL` also has lock/scan requirements depending on table state and PostgreSQL version. Consequently:

- Backfill and verify zero drift first.
- Never turn on new constraints while old writers remain active.
- Test migrations on representative tables.
- Add metrics and circuit-breakers if replication lag or latency crosses thresholds.
- Never bundle extra indexes/constraints "just to be safe" in the same release without evaluating cost.

## 21. Coordinating with Kafka, Outbox, and CDC

### 21.1. A Consumer Is Also an Application Version

A Kafka consumer running release A may keep reading previously published messages. When it updates the database:

~~~sql
UPDATE orders SET customer_name = ? WHERE id = ?;
~~~

it remains an old writer. Inventory message handlers as well, not just REST pods.

### 21.2. Transactional Outbox Protects Events During Schema Transitions

If service B writes orders and outbox records in the same PostgreSQL transaction:

~~~text
BEGIN
  UPDATE orders SET old_col=?, new_col=?
  INSERT INTO outbox_events(event_id, payload_version, ...)
COMMIT
~~~

tests can verify that order and outbox either commit together or roll back together. Yet the outbox publisher and Kafka have separate transactions/lifecycles; check serialization and event schema backward compatibility if legacy consumers remain active.

### 21.3. CDC Connectors May Depend on Old Column Names

If a Debezium/CDC pipeline reads `customer_name`, dropping the column can break downstream sinks even after every Spring Boot pod has upgraded. Prior to S4, test or confirm:

- CDC record schema evolution.
- Consumer compatibility when fields are removed/renamed.
- Historical message replay.
- Transformation/sink schema mappings.
- Order of operations when restarting connectors.

A single CI unit running Maven tests inside one service cannot assert that all CDC consumers are compatible without verifying artifacts/data across those boundaries.

### 21.4. Version Event Contracts Independently

Never assume old event consumers understand new fields without verification. If adding an optional field, test that old consumers ignore or read it cleanly per serializer/schema registry rules. If removing a required field, use a new event version or suitable adapter. Event schema compatibility is a **separate problem** from SQL schema compatibility, even when deployed concurrently.

## 22. Application Rollback Is Not Schema Rollback

### 22.1. Never Automatically Undo Data-Destructive Migrations

Suppose B uncovers a bug after S1 added the new column. Rolling back B→A is usually safe because A still uses `customer_name`.

However, after S2 the new column is `NOT NULL` so A cannot insert; after S4 the old column is dropped so A cannot read. Rolling back to A at those points is **invalid** without a dedicated recovery strategy and compatibility evidence.

### 22.2. Rollback Horizon

Before each phase, define:

- Which releases may be rolled back to.
- The minimum/maximum schema compatible with those releases.
- Which columns/indexes/constraints must remain intact.
- Whether data transformations are reversible.
- When rollback switches to **roll-forward** instead of schema downgrade.
- What backup/snapshot and restore plan applies in severe incidents.

Keeping an old column around for one extra release cycle is often a small cost compared to losing rollback capability.

### 22.3. Versioned Migrations Do Not Implicitly Have Down Migrations

Flyway versioned migrations are designed to move forward; `flyway_schema_history` records applied history. Never assume you can simply "undo V5" and restore all customer names once a column was dropped and new data continued arriving.

When data recovery is required, you need backups/snapshots and **practiced restores** per operational policy. Running `ALTER TABLE ADD COLUMN customer_name` after a drop restores only the column name, not the lost values.

## 23. CI Pipeline for the Compatibility Matrix

### 23.1. Splitting Checks

A pipeline can include:

~~~mermaid
flowchart TD
    A[Build candidate artifact] --> B[Migration syntax/history check]
    B --> C[S0 → S1 schema compatibility]
    C --> D[Old SQL + compat SQL on S1]
    D --> E[Backfill + drift + reconciliation]
    E --> F[Constraint timing and invalid phase tests]
    F --> G[Old release image + new release image coexist]
    G --> H[API/consumer DB integrity checks]
    H --> I[Lock/performance smoke tests]
    I --> J[Publish artifacts + deployment gate]
~~~

Not every commit needs to run every heavy test. Lightweight tests run on PRs; full container matrices run in merge/pre-release pipelines; load/lock tests run in appropriate environments. Still, **before releasing a risky schema change**, collect sufficient evidence across the relevant transition milestones.

### 23.2. Bidirectional Compatibility Checks

- **Old app + new expanded schema:** A runs on S1; catches DDL breaking existing code.
- **New app + expanded/current schema:** B runs on S1; catches new mappings/SQL before cutover.
- **Old writer → new reader:** verify B keeps reading properly when A updates.
- **New writer → old reader:** A reads rows created by B.
- **During backfill:** A continues writing, backfill loses no updates.
- **After old writer removal:** reconcile and verify C reads the new field cleanly.
- **Before contract:** C/D coexist on S3.
- **After contract:** D runs on S4, rollback to older releases is blocked.

### 23.3. Don't Forget Test Discovery

If a project uses Maven Surefire/Failsafe:

- `*Test` and `*IT` naming conventions must match plugin execution configuration.
- Migration/compatibility ITs must execute in the appropriate `verify` stage.
- CI should fail on **0 integration tests executed** caused by misconfigured patterns.
- Testcontainers requires Docker runtime/networking access.
- JUnit reports must preserve SQL errors, Flyway logs, app container logs, and schema history.

A pipeline reporting `BUILD SUCCESS` while skipping the compatibility matrix proves nothing.

## 24. Isolation Recommendations for Test Data and Environments

### 24.1. Every Scenario Needs Its Own Data

Use `UUID.randomUUID()` for `orderId`, unique `clientOrderId`, and unique correlation IDs. Query by those keys; never assert correctness with `SELECT COUNT(*) FROM orders` when the DB may contain rows from other tests.

### 24.2. Never Share One Schema Across Parallel Phases

One test running V2 and another dropping columns in V5 **cannot** share the same schema when isolation is needed. Provision:

- A dedicated PostgreSQL container per test class/phase.
- Or separate databases/schemas inside one container when tooling/schema history are properly separated.
- Never rely on `@Transactional` to roll back PostgreSQL DDL/contract migrations in all situations, especially for non-transactional operations.

### 24.3. Context Caching and Testcontainers Lifecycles

Spring TestContext cache can share an ApplicationContext/DataSource across multiple classes. A `static @Container` stopped by the JUnit extension after class A can leave class B reusing a datasource pointing to a stopped container. Synchronize lifecycles: use context-managed containers, JVM-wide singletons, or intentionally isolated contexts.

If different migration phases boot distinct Spring Boot contexts, ensure they do not share identical cache keys pointing to differently migrated databases. When tests change schemas beneath an open context, verify invalidation and bean startup assumptions.

### 24.4. Fixtures Must Respect Business Invariants

Do not seed test data violating production schemas and claim backfill is proven. Prepare:

- Historical rows.
- New rows.
- Rows modified after backfill.
- Rows with NULL in the new column.
- Boundary-length varchar/check constraint rows.
- Rows across tenants/partitions if multi-tenant.
- Rows originating from consumers/cron jobs, not just APIs.

### 24.5. Never Touch Production Data in Compatibility Tests

Disposable Testcontainers databases are the right environment for destructive/negative migration tests. Never run `flyway.clean()` or `DROP COLUMN` against live connections just to verify; ensure CI secrets/networks cannot accidentally reach production.

## 25. Common Anti-Patterns

| Anti-Pattern | Why Wrong | Alternative |
|---|---|---|
| Rename/drop column in same release as new code | Running pod A breaks | Expand first, contract across later releases |
| Test only latest Spring Boot version | Misses whether legacy SQL still works | Phase-based A/B/C/D matrix |
| Add `NOT NULL` new column while A still inserts | A omits new column | Nullable during coexist, constrain post-backfill |
| B reads new column first while A still writes old | New value can be stale | Read old until old writers gone, reconcile, then cutover |
| Dual-write via two calls outside same transaction | One updates, other fails | Single SQL statement or unified transaction |
| Single UPDATE backfilling millions of rows | Heavy lock/WAL/replication pressure | Batches/retries/metrics |
| Run backfill once and assume done forever | A can write after backfill | Reconcile after all A writers stop |
| Add NOT VALID CHECK thinking old writers stay safe | New/updated rows still hit constraint | Add only after A stops |
| Run all migrations together on startup | V3/V5 may execute before gate | Separate release artifacts and migration ownership |
| Test PostgreSQL-specific DDL using H2 | Different locks/SQL/constraints | Testcontainers PostgreSQL |
| Rewrite old SQL in new code and claim binary A passes | Misses real startup/mappings/jobs | Pull actual release A image into integration tests |
| Ignore consumers/ETL/CDC | Old writers/readers persist | Inventory and test dependencies beyond HTTP pods |
| Roll back A after V5 | Old column is gone | Rollback horizon, roll-forward/restore strategy |
| Assert rows inside same persistence context | Cached stale data | Independent connection/transaction or refresh/clear |
| `@Transactional` on test masks commits | Test rolls back instead of service | Assert across real service boundaries |
| Truncate shared tables in parallel tests | Other tests lose fixtures | UUID-scoped cleanup or dedicated database |
| `Thread.sleep` awaiting backfill/consumers | Flaky, hard to debug | Poll readiness/state conditions with deadlines |
| Drop column while C still dual-writes | C hits SQL errors | Wait for D across all instances, including background jobs |

## 26. Diagnosing Failures from CI Symptoms

### 26.1. `column ... does not exist`

Ask:

1. Did this SQL come from binary A, B, C, or D?
2. Which Flyway version is the database at?
3. Did ORM startup validation or a runtime query generate the SQL?
4. Do views/triggers/functions/reporting SQL use the old name?
5. Which pod handled the request?

If S4 is active while C is still running, the fault is **wrong rollout order**, not query timeout.

### 26.2. `null value in column ... violates not-null constraint`

Ask:

- Was the new constraint enabled before old writers stopped?
- Was D deployed before relaxing `NOT NULL` on the old column?
- Did backfill process every row?
- Did a legacy batch/consumer insert without the new column?
- Was an expected trigger/default/app mapping not enabled?

### 26.3. API Returns Old Name After Backfill

Ask:

- Is A still updating `customer_name`?
- Which column are B/C reading?
- When did backfill run relative to old updates?
- Did final drift reconciliation run after old writers stopped?
- Are application/Redis/HTTP caches holding stale data?
- Did the test query from an independent connection?

### 26.4. Migration Hangs or Times Out

Check PostgreSQL lock waits and long-running sessions, lock-holding transactions, replication lag, table size, and resource limits. Never just bump CI timeout without knowing whether the migration is waiting for a DDL lock or crunching a backfill.

### 26.5. Migration Test Passes Standalone Yet Fails in Full Suite

Check:

- Spring context cache reusing wrong database state.
- Stopped container with cached connections still open.
- Test phase sharing a schema with another test.
- Migration target inherited from another test's config.
- Uncleaned test fixtures or still-running background consumers.
- Lack of rollback-safe data ownership.

## 27. Practical Exercises

### Exercise 1 — Finding Backward-Compatibility-Breaking Changes

Application A still executes:

~~~sql
INSERT INTO orders(id, customer_name, status)
VALUES (?, ?, ?);
~~~

Migration:

~~~sql
ALTER TABLE orders
    RENAME COLUMN customer_name TO customer_display_name;
~~~

**Task:** explain why rolling deployment fails and design a safer first migration.

**Hint:** renaming removes the column A expects. Expand with nullable `ADD COLUMN customer_display_name TEXT`, keeping the old column.

### Exercise 2 — Why COALESCE Is Not Enough

A edits `customer_name` after backfill; B reads:

~~~sql
SELECT COALESCE(customer_display_name, customer_name)
FROM orders WHERE id = ?;
~~~

**Task:** demonstrate a scenario where B returns stale data. Propose a read policy while A writers still exist.

**Hint:** the non-null new column holds the old value, so COALESCE prioritizes the stale value. B must keep reading the old field and dual-write both; cut over only after stopping all A instances and reconciling.

### Exercise 3 — Testing Atomic Dual-Write

B executes two statements:

~~~sql
UPDATE orders SET customer_name = ? WHERE id = ?;
UPDATE orders SET customer_display_name = ? WHERE id = ?;
~~~

Simulate the second statement failing due to a constraint.

**Task:** write a Given–When–Then verifying rollback. When is `@Transactional` needed?

**Hint:** invoke the service through its Spring proxy with one transaction spanning both updates; after failure completes, query via an independent connection/transaction to verify both values remain unchanged. Do not wrap the test itself in a transaction that hides the boundary being proven.

### Exercise 4 — Backfill Race

A backfill job scans batches from lowest ID to highest. After passing row `O-001`, A updates `O-001`'s `customer_name`.

**Task:** explain why a single cursor pass is insufficient, and how to confirm readiness for cutover.

**Hint:** old writers can create drift behind the cursor. Stop all old writers, run reconciliation, check drift count equals 0, and confirm steady state.

### Exercise 5 — Can NOT VALID Save Old Writers?

Migration:

~~~sql
ALTER TABLE orders
    ADD CONSTRAINT display_name_required
    CHECK (customer_display_name IS NOT NULL)
    NOT VALID;
~~~

A continues inserting new rows omitting `customer_display_name`.

**Task:** predict the outcome and explain what `NOT VALID` means.

**Hint:** PostgreSQL skips scanning historical rows initially, yet enforces the constraint on subsequent inserts/updates. A will fail; do not add it while A is still running.

### Exercise 6 — What Does a New-Only Writer Need?

B/C currently write both `customer_name` and `customer_display_name`. D writes only the new column. The schema still has `customer_name TEXT NOT NULL`.

**Task:** identify the migration required before D and the deployment order.

**Hint:** once the new column is NOT NULL, drop NOT NULL on the old column (S3). Roll C→D on S3; drop the old column only after C is retired.

### Exercise 7 — Minimum Test Matrix

Given A legacy, B compatible, C read-new+dual-write, D new-only; schemas S0 through S4.

**Task:** construct a PASS/FAIL/not-allowed matrix and explain one edge case from each phase.

**Hint:** A runs on S1, B on S1/S2, C on S2/S3, D on S3/S4; explain why B cannot run on S0 and D cannot run on S2.

### Exercise 8 — Lingering Legacy Kafka Consumer

All HTTP deployments are already on B, yet a consumer A still processes a retry topic updating `customer_name`.

**Task:** is it safe to cut over to C? What readiness conditions are required?

**Hint:** no; it is still an old writer. Upgrade/retire consumer A, verify backlog/partition assignment stabilizes, reconcile, and confirm zero drift.

### Exercise 9 — Concurrent Index Migration in Flyway

A Flyway SQL migration uses `CREATE INDEX CONCURRENTLY` and fails saying it cannot run inside a transaction block.

**Task:** why might standalone SQL tests pass while Flyway fails? How do you fix it?

**Hint:** Flyway may run migrations inside transactions by default; PostgreSQL forbids concurrent index creation inside transaction blocks. Isolate the operation/migration, configure non-transactional execution per your Flyway version, and test with the exact deployment mechanism.

### Exercise 10 — Rollback After Contract

`customer_name` was dropped in S4; release D hits an HTTP serialization bug and operators want to roll back to B.

**Task:** why is direct rollback impossible? What pre-release mitigations help?

**Hint:** B still uses the old column. Define rollback horizons, defer drops, roll back only to S4-compatible releases, or roll forward. Never assume re-adding the column recovers lost data.

### Exercise 11 — Testcontainers Is Insufficient Evidence for Old Binaries

`ExpandSchemaCompatibilityIT` rewrites a few of A's SQL statements via JdbcTemplate and all assertions pass.

**Task:** what evidence is missing?

**Hint:** run the real release A image against schema S1, testing startup/ORM validation, HTTP endpoints, schedulers, and relevant consumers. SQL tests are boundary smoke checks, not full binary compatibility proof.

### Exercise 12 — Detecting False Passes in Parallel Runs

Test T1 migrates a shared container schema to V2; T2 concurrently migrates to V5. T1 starts failing with `column ... does not exist`.

**Task:** identify root cause and suitable test infrastructure fixes.

**Hint:** give each phase its own database/schema/container; never let destructive migration tests act concurrently on a shared schema.

## 28. Checklist Before Approving a Schema Transition

- [ ] Inventoried all apps, HTTP pods, consumers, cron jobs, ETLs, reporting, and CDC pipelines using the schema.
- [ ] Identified exactly which versions read/write old column, new column, or both.
- [ ] Reviewed the app version × schema state × data state matrix.
- [ ] Expand migration neither drops nor renames fields still used by old binaries.
- [ ] New fields are nullable/compatible for old inserts.
- [ ] New code requiring new columns is never deployed before expand runs.
- [ ] Fixtures cover historical rows, nullable rows, dual-written rows, and old-updated-after-backfill rows.
- [ ] Same-DB dual-writes execute atomically; cross-system side effects use outbox/idempotency as needed.
- [ ] Read policies during coexistence do not accidentally pick stale new values.
- [ ] Backfills are resumable, batched, metered, and resource-bounded.
- [ ] Final reconciliation runs after all old writers stop, not just a single cursor pass.
- [ ] Old consumers and scheduled jobs are verified alongside HTTP deployments.
- [ ] No NOT NULL/constraint breaking old inserts is added before old writers stop.
- [ ] New-only D does not deploy before relaxing `NOT NULL` on the old column.
- [ ] Old column is never dropped while any binary still reads or dual-writes it.
- [ ] Flyway scripts do not advance to contract versions outside deployment gates.
- [ ] Tests run against real PostgreSQL with production-equivalent DDL/lock semantics.
- [ ] Both old SQL and new SQL are tested on the expanded schema.
- [ ] High-risk changes test actual old and new release images sharing the DB.
- [ ] Data is asserted via independent connections/transactions when verifying commits.
- [ ] Current ORM validation is never confused with backward compatibility for old binaries.
- [ ] CI detects unexecuted integration tests caused by misconfigured naming/plugins.
- [ ] Test containers/migration phases are isolated rather than sharing schemas across parallel destructive phases.
- [ ] Database locks, query latency, WAL, and replication lag are evaluated for heavy DDL/backfills.
- [ ] Rollback horizons are defined, knowing which releases remain runnable on each schema state.
- [ ] Destructive schema rollbacks are never treated as default data recovery.
- [ ] Logs capture Flyway schema history, migration targets, app image versions, query errors, and correlation IDs.
- [ ] Clear go/no-go criteria govern each deployment phase in CI and production.

## 29. Summary

**Testing application compatibility during schema transitions goes far beyond checking whether migration files run.** You must prove that live releases can concurrently read and write data accurately across every schema state produced by rolling deployments.

The `expand → coexist → backfill/reconcile → cutover → contract` strategy transforms old columns into new ones without forcing simultaneous updates across every pod. While old writers remain alive, keep the old column authoritative and have compatible code dual-write. Once all old writers are gone and backfill/reconciliation finishes, shift readers; relax old-column constraints before introducing new-only code, and drop old columns only after every consumer, worker, and rollback artifact is compatible.

Using JUnit, Flyway, Spring TestContext, and PostgreSQL Testcontainers, build a **schema–application–data matrix**, run both SQL compatibility tests and **real release binaries** where risk warrants, verify failure paths and transaction commits, isolate data across phases, and tie deployment gates to clear evidence. This turns a migration that "works on my machine" into a schema transition that is deployable, observable, sensibly rollbackable, and stable in CI.
