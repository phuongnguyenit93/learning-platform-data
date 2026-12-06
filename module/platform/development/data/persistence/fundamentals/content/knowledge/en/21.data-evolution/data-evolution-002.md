# Managing Migrations with Versioning and Execution History

Java applications must change with business needs: adding columns, creating indexes, adding constraints, normalizing legacy data, or altering the structure of a table still used by multiple application versions. If engineers edit schemas directly through a SQL console, untraceable discrepancies will accumulate across development, staging, and production after just a few deployments.

**Database migration** is the practice of managing database changes as **versioned steps whose contents are stored alongside source code and whose execution history is tracked on each database**. Tools such as **Flyway** or **Liquibase** show which migrations have run, which steps are pending, whether any applied file was modified, and when a rollout should halt.

This lesson belongs to the **Data Evolution** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, connecting schema management with persistence boundaries in Java: SQL, JDBC, transactions, compatibility in rolling deployments, durability, security, and performance. Examples use PostgreSQL, Java, Spring Boot, and common Flyway migration conventions; metadata table names, rollback capabilities, and transaction behavior must be verified against the exact tool and DBMS versions.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish between **migration files**, **versions**, **checksums**, **schema history**, and the actual schema.
2. Explain how tools determine which migrations are applied, missing, or invalid.
3. Design versioning and change ordering, and resolve conflicts when multiple branches develop concurrently.
4. Author appropriate **schema**, **data**, and **repeatable** migrations.
5. Understand how to use Flyway/Liquibase with Java/Spring Boot and existing databases.
6. Handle failures, schema drift, non-transactional DDL, and migrations running across multiple instances.
7. Apply **expand → migrate → contract**, batched backfills, planned rollbacks, and data verification.
8. Build CI/CD pipelines, observability, and recovery procedures when schema changes fail.

## 2. Why Must Schemas Be Managed by History?

Suppose a customer table initially has only two columns:

~~~sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL
);
~~~

Next month you need to add **display_name**, then create an index and convert legacy records. When storing only a single **schema.sql** representing the final state, we do not know:

- Which step has production reached?
- Is staging missing a constraint or index?
- Who ran `ALTER TABLE` directly on production and when?
- Did a migration stop midway after an incident?
- Has legacy data been fully converted yet?
- Can the application version be rolled back without breaking compatibility with the current schema?

Migrations solve the problem of **controlled evolution**, not just creating a schema from scratch. Rather than asking "what should the table look like?", the team also answers "**through which steps has the table evolved, and which environment has executed which step?**".

### 2.1. Types of Changes

| Change Category | Examples | Risks to Manage |
|---|---|---|
| Schema | `CREATE TABLE`, `ADD COLUMN`, `DROP COLUMN` | Locks, breaking compatibility, schema rewrite |
| Constraint | `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, `CHECK` | Legacy data failing the condition |
| Index | `CREATE INDEX`, `DROP INDEX` | I/O, resources, wait time, and write impact |
| Data | Value normalization, column backfill | Large row counts, long transactions, overwriting new updates |
| Stored object | `VIEW`, `FUNCTION`, `TRIGGER` | Dependency ordering, logic updates |
| Reference data | Status codes, service types | Duplicate data, environment divergence |
| Partition | Creating new partitions, moving old data | Routing, retention, locks, and performance |

Good migrations have **preconditions, well-understood impacts, and verification mechanisms**. Do not treat migrations merely as a set of `ALTER TABLE` statements run automatically.

## 3. Versions, Checksums, and the History Table

A common Flyway migration file structure:

~~~text
db/migration/
    V1__create_customers.sql
    V2__create_orders.sql
    V3__add_customer_display_name.sql
    V4__add_orders_status_index.sql
    R__order_summary_view.sql
~~~

In the example:

- **V** stands for **versioned migration**: a step with a defined version, typically recorded as successfully applied only once on a managed DB.
- Numbers **1, 2, 3, 4** determine logical order.
- **__** separates the version from the description under the standard naming convention.
- **R** stands for **repeatable migration**: certain objects like views or functions can be reapplied when their contents change based on checksums.
- **Checksum** is a fingerprint of the migration content recorded by the tool in history and verified on subsequent runs.

**Important rule:** once V2 has run on production, do not open V2 and edit SQL as if it were a new version. Create **V5__...sql**; if already-applied contents are edited, the tool may detect a checksum mismatch and require investigation.

### 3.1. What Does the History Table Contain?

Flyway typically uses **flyway_schema_history** by default, while Liquibase typically uses **DATABASECHANGELOG** and **DATABASECHANGELOGLOCK**. They use different metadata mechanisms and should not be mixed.

A history record may contain:

| Field | Meaning |
|---|---|
| Execution order | Which migration was recorded before/after |
| Version or changeset identity | Unique identity of the change |
| Description, script/file | Source path of the migration |
| Checksum | Content fingerprint at the time of application |
| Executor or principal | Associated account/CI job |
| Timestamp, duration | Helps audit and detect abnormal migrations |
| Success/failure status | Used to determine deployment state |

**The history table is not a data backup.** It does not hold data deleted by `DROP TABLE` and cannot automatically fix schema drift caused by manual out-of-band changes.

### 3.2. Schema Version Is Not Java Artifact Version

Java application release **2.7.1** does not necessarily use migration **V2.7.1**. A release may require a minimum schema at V13, while a Java hotfix needs no migration at all. Compatibility must be determined by **the schema that the binary can read/write**, especially while old instances remain during a rolling deployment.

## 4. How Does the Tool Know Which Migrations to Run?

An overview of an execution cycle:

~~~mermaid
flowchart TD
    A["Load migrations packaged in artifact"] --> B["Connect to DB and acquire coordination lock"]
    B --> C["Read migration history"]
    C --> D{"Valid version/checksum/order?"}
    D -->|No| E["Halt, require investigation"]
    D -->|Yes| F["Identify unapplied migrations"]
    F --> G{"More new steps?"}
    G -->|Yes| H["Execute SQL or changeset"]
    H --> I{"Succeeded?"}
    I -->|Yes| J["Record history metadata"]
    I -->|No| K["Rollback or record failure per DB/tool"]
    J --> G
    K --> E
    G -->|No| L["Complete, release coordination lock"]
~~~

This model only depicts logical stages. Tools usually coordinate so two executors do not apply the same migration to one database simultaneously, though locking and history-recording details vary by DB/tool. Not every DDL statement can execute within a transaction.

On the next deployment, the tool relies on history and the current migration set to identify pending steps. **There is no need to rerun all of V1..Vn on every deploy.** For repeatable migrations, reruns depend on content changes and tool policy.

### 4.1. Does `IF NOT EXISTS` Replace History?

No. For example, **ADD COLUMN IF NOT EXISTS** can avoid errors if a column already exists, but it does not tell you:

- Are the column type and default correct?
- Have all required constraints been added?
- Which migration created the column?
- Did someone modify metadata or schema outside the pipeline?
- Is there legacy data still needing backfill?

SQL idempotency is useful in some situations, but **does not replace versioning, checksums, history, and schema testing**.

## 5. Practicing Versioned Migrations on PostgreSQL

Suppose an application manages customers and orders.

### 5.1. V1 — Create Customers

Contents of **V1__create_customers.sql**:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(200) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

### 5.2. V2 — Create Orders

Contents of **V2__create_orders.sql**:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(id),
    status VARCHAR(24) NOT NULL DEFAULT 'CREATED',
    total_amount NUMERIC(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

V2 depends on V1 because the foreign key references the `customers` table. Version ordering is part of correctness; a valid filename with wrong dependency order still fails.

### 5.3. V3 — Add `display_name` in an Expand Style

Contents of **V3__add_customer_display_name.sql**:

~~~sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
~~~

The new column **allows NULL** so old application versions can still create customers with `full_name` without being blocked. This is an **expand** change, not yet the phase for migrating all data or dropping the old column.

### 5.4. V4 — Index for Order Queries

Example contents of **V4__add_orders_status_index.sql**:

~~~sql
CREATE INDEX orders_status_created_idx
    ON orders (status, created_at);
~~~

This statement can block writes on large tables while the index is built; before using in production, evaluate concurrent index creation options and lock levels suitable for the PostgreSQL/tool version. Having a migration tool does not make SQL consume fewer resources.

### 5.5. Repeatable — Redefinable View

Contents of **R__order_summary_view.sql**:

~~~sql
CREATE OR REPLACE VIEW order_summary AS
SELECT
    o.id AS order_id,
    o.customer_id,
    c.full_name,
    o.status,
    o.total_amount
FROM orders o
JOIN customers c ON c.id = o.customer_id;
~~~

Repeatable migrations can be re-executed when their checksum changes. They fit certain views/functions, but **do not use them as bulk backfill commands with side effects on every rerun**. If `full_name` is later removed, update the view and check dependencies in deployment order first.

## 6. Managing History Across Environments

~~~text
Repository:     V1 -> V2 -> V3 -> V4 -> V5
Development:    V1 -> V2 -> V3 -> V4 -> V5
Staging:        V1 -> V2 -> V3 -> V4
Production:     V1 -> V2 -> V3
~~~

Production does not yet have V4/V5 even though the build artifact contains them. Tools rely solely on **the history of the currently connected database** to determine which steps are pending. This is why you must ensure the exact target URL/database is selected.

### 6.1. Version Conflicts Across Concurrent Branches

Branch A creates **V8__add_index.sql**, while branch B creates **V8__add_column.sql**. If merged with both still named V8, history cannot hold two changes with the same version under standard policies.

Resolve **before release** by aligning versions and order. If V8 has already run in a shared environment, do not arbitrarily rename or edit applied history; evaluate the applied state and create an appropriate subsequent change.

Timestamp versions reduce some collisions, but do not guarantee correct dependency order. A migration creating a foreign key must still follow the migration creating the referenced table.

### 6.2. Do Not Modify Already-Applied Files

A common but wrong practice:

1. V2 creating the `orders` table has already run in production.
2. A developer edits V2 directly to add an index.
3. The tool detects a checksum mismatch.
4. The developer manually edits the checksum in history to let the deploy proceed.

Step 4 hides differences between source code and the database. The typically right approach is to **restore the original V2 file**, create a new migration to add the index, and verify history across all environments.

## 7. Checksums, Validate, Repair, and Schema Drift

**Checksums** help detect when already-applied migration contents were modified in source. They **do not prove the entire actual schema matches the intended design**.

**Schema drift** occurs when objects in the DB differ from the state managed by migrations, for example:

- An engineer creates an index manually in production.
- A column type is altered directly in a SQL console.
- A restore comes from a different point than the artifact.
- An out-of-pipeline tool drops a trigger or constraint.
- A migration is run manually without recording history.

When drift or a checksum mismatch is detected:

1. Stop any rollout steps that might corrupt data.
2. Read history and inspect the actual schema (columns/indexes/constraints).
3. Identify who made the change, from what source, and what data was affected.
4. Create a reviewed **new migration or recovery plan** rather than arbitrarily editing history.
5. Only use **repair metadata** features after understanding the tool's supported cases.
6. Re-verify staging, validation, and integration tests before proceeding.

**Repair does not restore a dropped column or deleted data.** It is an operation on history metadata in cases supported by the tool, not a magic command that turns the database back into the right schema.

### 7.1. Inspecting Actual Schema in PostgreSQL

~~~sql
SELECT column_name, data_type, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'customers'
ORDER BY ordinal_position;
~~~

Inspecting indexes:

~~~sql
SELECT schemaname, tablename, indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'orders';
~~~

These are only diagnostic queries; a comprehensive schema diff must compare many other objects and related configurations.

## 8. How Do Flyway and Liquibase Differ?

| Aspect | Flyway | Liquibase |
|---|---|---|
| Common work unit | Versioned/repeatable migrations | Changelog with changesets |
| Identifier | Version, filename, and tool metadata | Typically **id + author + file path** |
| History | Typically **flyway_schema_history** | Typically **DATABASECHANGELOG** |
| Coordination lock | Tool/DB-specific mechanism | Typically **DATABASECHANGELOGLOCK** |
| Migration content | SQL and supported migration types | XML/YAML/JSON/SQL changelogs with changes |
| Content check | Checksum and policy-based validate | Checksum and per-changeset policy |
| Rollback | Depends on edition, DBMS, and strategy | Some changes have declarative rollback; not every step reverses safely |

An illustrative Liquibase changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: add-customer-display-name
      author: platform-team
      changes:
        - addColumn:
            tableName: customers
            columns:
              - column:
                  name: display_name
                  type: varchar(200)
~~~

This is a syntax example, not a configuration file being edited in a task. Check the Liquibase version, parent changelog, schema, and actual connection.

Do not arbitrarily use both Flyway and Liquibase together to manage **the same schema** without clear boundaries: two separate history tables will not know about steps executed by the other tool.

## 9. Integrating Flyway into Java/Spring Boot

A Spring Boot project using JDBC can place migrations in **classpath:db/migration**.

Gradle Kotlin DSL dependency example:

~~~kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    implementation("org.flywaydb:flyway-core")
    runtimeOnly("org.flywaydb:flyway-database-postgresql")
    runtimeOnly("org.postgresql:postgresql")
}
~~~

This is an example; modules must match the project's Spring Boot and Flyway versions. Some newer Flyway releases split PostgreSQL support into a separate module; verify how dependency versions are managed.

Spring application YAML example:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/training
    username: REPLACE_WITH_DB_USER_SECRET
    password: REPLACE_WITH_DB_PASSWORD_SECRET
  flyway:
    enabled: true
    locations: classpath:db/migration
    validate-on-migrate: true
~~~

Strings like **REPLACE_WITH_...** are illustrative placeholders; **never use them literally in production**. Credentials must come from an appropriate config/secret store and must never be logged. The migration account may need `CREATE/ALTER` privileges separate from the runtime account that only runs DML.

### 9.1. Migration on Startup or Separate Job?

**Startup migration:** simple configuration, often suited to small projects. However, when many instances start simultaneously, they may contend for locks and time out if migrations are slow.

**Separate migration job:** a coordinated CI/CD or deploy job run before enabling features requiring the new schema. Benefits include separating DDL permissions, approvals/logging, runtime budget, and failure control. The trade-off is requiring precise coordination with the application deployment schedule.

Both models must ensure new code does not use non-existent columns, and breaking migrations do not run before old binaries are drained from traffic.

## 10. Expand → Migrate → Contract in Rolling Deployments

A deployment often has **App v1** and **App v2** running concurrently against the same DB. If App v1 still reads **customers.full_name**, a `DROP COLUMN full_name` command will break App v1 immediately.

~~~text
T0: App v1 reads/writes full_name
T1: EXPAND migration adds nullable display_name
T2: App v1 and v2 run concurrently
T3: Coordinate write paths, backfill legacy data
T4: Ensure all apps/jobs/reports use display_name
T5: CONTRACT migration adds constraints, drops full_name
~~~

### 10.1. Expand: Add Without Breaking

~~~sql
ALTER TABLE customers
ADD COLUMN display_name VARCHAR(200);
~~~

The new column is nullable so old writers do not fail. The new app can temporarily read:

~~~sql
SELECT id, COALESCE(display_name, full_name) AS shown_name
FROM customers
WHERE id = ?;
~~~

**Be careful:** if v1 still updates `full_name` when `display_name` already exists, `COALESCE` may read the stale `display_name` value. You need a writer transition strategy, dual-write, trigger, or business-valid synchronization. Do not just add `COALESCE` and declare universal compatibility.

### 10.2. Migrate: Backfill Data and Switch Write Paths

Once mechanisms ensure new changes are not overwritten, backfill by ID ranges:

~~~sql
UPDATE customers
SET display_name = full_name
WHERE id BETWEEN ? AND ?
  AND display_name IS NULL;
~~~

The two **?** marks are `PreparedStatement` placeholders; concrete values are needed to run directly in a SQL console. The **IS NULL** condition keeps subsequent runs from overwriting rows that already have `display_name`.

Track remaining unconverted rows:

~~~sql
SELECT COUNT(*) AS remaining
FROM customers
WHERE display_name IS NULL;
~~~

A count of 0 at one instant **is not enough** if old writers can still create or modify rows in the old structure. Only after fully controlling write paths, verifying data, and planning locks should you create the migration adding the constraint:

~~~sql
ALTER TABLE customers
ALTER COLUMN display_name SET NOT NULL;
~~~

On large tables, evaluate scan and lock costs. Staged constraint validation strategies can reduce impact depending on PostgreSQL version.

### 10.3. Contract: Remove Legacy Structures Late

Only once all application versions and downstream consumers have stopped using `full_name`, execute:

~~~sql
ALTER TABLE customers
DROP COLUMN full_name;
~~~

This is a **breaking change**. An old binary rolled back after this point may fail to start or query successfully. Tie the contract decision to the rollback plan and a real list of consumers.

**ALTER TABLE ... RENAME COLUMN** may be fast as DDL, but it also breaks App v1's ability to read the old column. In multi-instance zero-downtime deployments, expand-migrate-contract is generally easier to control than direct renaming.

## 11. Large Backfills Need Separate Progress Tracking and Safe Retries

A successful **ADD COLUMN** migration does not mean **tens of millions of legacy rows have been converted**. On large tables, a single `UPDATE` over all data in one transaction can:

- Hold locks/transactions long, increasing online query latency.
- Generate heavy WAL and increase replication lag.
- Cause I/O pressure or fill WAL storage.
- Be hard to resume from where it left off if stopped.
- Easily overwrite concurrent business updates if `UPDATE` conditions are loose.

Separate **fast, versioned schema migrations** from **bounded-batch backfill jobs with dedicated progress checkpoints** when scale demands it. Only enable `NOT NULL` or drop the old column after verifying data state and writers.

### 11.1. Java JDBC Example Backfilling an ID Range

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class CustomerBackfill {
    private final DataSource dataSource;

    public CustomerBackfill(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public int fillRange(long fromInclusive, long toInclusive)
            throws SQLException {
        if (fromInclusive <= 0 || toInclusive < fromInclusive) {
            throw new IllegalArgumentException("Invalid ID range");
        }

        String sql = """
                UPDATE customers
                SET display_name = full_name
                WHERE id BETWEEN ? AND ?
                  AND display_name IS NULL
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement stmt = connection.prepareStatement(sql)) {
            stmt.setLong(1, fromInclusive);
            stmt.setLong(2, toInclusive);
            stmt.setQueryTimeout(10);
            return stmt.executeUpdate();
        }
    }
}
~~~

The example assumes a standard auto-commit connection. Production must ensure the batch is committed before updating the progress checkpoint; if updating both data and checkpoint in the DB, place them in one consistent transaction when possible.

Choose batch size based on time per row, API latency, WAL, replica lag, and DB capacity. Do not retry infinitely when the DB is overloaded. External side effects like sending emails must not repeat in each batch without idempotency.

## 12. Transactional DDL and Non-Rollbackable DDL Are Not the Same

Do not assume every schema change wrapped in a single transaction can cleanly roll back on failure.

### 12.1. PostgreSQL Supports Transactions for Many DDL Commands

Example:

~~~sql
BEGIN;

ALTER TABLE customers
ADD COLUMN preferred_language VARCHAR(10);

ROLLBACK;
~~~

Because `ALTER TABLE` sits inside an uncommitted transaction, rollback can undo the corresponding change. Many PostgreSQL `CREATE TABLE`/`ALTER TABLE` statements support this approach.

However, **not every PostgreSQL command is allowed inside a transaction block**, and not every DBMS supports equivalent transactional DDL.

### 12.2. `CREATE INDEX CONCURRENTLY` Requires Special Handling

~~~sql
CREATE INDEX CONCURRENTLY orders_status_created_idx
    ON orders (status, created_at);
~~~

PostgreSQL does not allow **CREATE INDEX CONCURRENTLY** to run inside a transaction block. If the migration tool executes files in transactions by default, this step must be declared/configured as a **non-transactional migration** per the exact tool version's documentation.

Concurrent index creation reduces certain write blocking compared to regular `CREATE INDEX`, yet is not free: it still consumes I/O/CPU, can wait on other transactions, and can fail. A failed run may leave an **invalid index** requiring controlled inspection/cleanup before retrying.

Inspect indexes:

~~~sql
SELECT indexrelid::regclass AS index_name,
       indisvalid, indisready
FROM pg_index
WHERE indrelid = 'orders'::regclass;
~~~

Do not infer an index is definitely usable solely because the command ran.

### 12.3. Other DBMSs Have Implicit Commits

Some DDL statements in MySQL follow **implicit commit** rules or do not roll back like PostgreSQL DDL inside a transaction. If a migration contains three operations and fails on the third, the first two may already be persisted.

Therefore, when a migration fails, ask:

1. Which statements actually executed and committed?
2. Did the tool record a failed state, or did transaction rollback wipe the corresponding history record too?
3. Are there temporary objects, invalid constraints/indexes, or partially converted data?
4. Can it be fixed via a subsequent migration, or does it require reconciliation/recovery first?

Do not use one generic retry procedure for all DBMSs.

## 13. Multiple Instances Starting Together: Who Runs the Migration?

In an environment with 20 Spring Boot pods, all may contain V5 and detect that the database lacks V5. Migration tools typically use locking/coordination mechanisms to prevent **two executors from applying the same change to one database**. However, that does not guarantee all pods start quickly: if V5 holds locks or takes minutes, remaining pods may wait or time out.

A suitable coordination approach for large systems:

~~~text
CI builds and tests migration
             |
             v
    Apply on staging
             |
       Review results
             |
             v
  Production migration job
    (one coordinated executor)
             |
      Success + validate?
         /        \
        No        Yes
        |          |
  Halt rollout   Deploy application
                   |
               Health check
~~~

**Key point:** the migration job must only run steps **compatible with old applications still running**. For a **DROP full_name** migration, wait until all old application versions and dependent consumers are off traffic.

### 13.1. Migration Lock Differs from DDL Lock

- **Migration coordination lock** prevents multiple executors from running a step concurrently.
- **DDL lock** protects table structure during `ALTER`/`CREATE`/`DROP`, which can block application queries and transactions.
- **Transaction/row lock** protects data modifications during normal workloads.

Having a migration lock **does not mean** an `ALTER TABLE` will not slow down production. A seemingly fast DDL statement can still wait behind a transaction holding a lock, and then block incoming queries behind it in the lock queue.

### 13.2. Spring Boot Startup and DDL Permissions

Two common choices:

- **Startup migration:** simple for systems with few replicas; must manage timeouts and shared migration/runtime permissions.
- **Separate migration job:** pipeline grants DDL credentials to the job, while the runtime app uses a least-privilege DML role. More complex, yet improves approval control, rollback handling, and operational impact.

Do not grant superuser privileges to every API pod merely so they can run `ALTER TABLE` at startup. Migration credentials must be protected like other critical secrets.

## 14. Baselines on Existing Databases

A new system can start with an empty database and run V1 → V2 → V3. However, an application running for years may have hundreds of tables, large datasets, and never used a migration tool.

**Baseline** declares the starting management point for an existing schema. It does not mean the tool verified and recreated every table like a V1 file.

Safe procedure:

1. **Back up and test restore capability** before changing management procedures.
2. Inventory tables/indexes/constraints and sample data in the existing database.
3. Define the reviewed baseline state and the version representing that state.
4. Record baseline metadata through the tool's proper mechanism; do not edit history directly.
5. Only apply migrations with versions after the baseline to the confirmed database.
6. Separately test bootstrapping from an empty database and upgrading from an existing database.
7. Clearly distinguish newly provisioned environments from baselined environments.

**Do not blindly enable auto-baseline for every non-empty schema database.** If the URL points to the wrong database or the schema has drift, you could mark a broken state as "baselined" without creating missing objects.

## 15. Failed Migrations: Investigate Before Retrying or Repairing

A failed migration can leave different states:

| Failure Type | Risk | How to Investigate |
|---|---|---|
| SQL syntax error | Script cannot execute | Determine whether DDL rolled back cleanly |
| Lock timeout | Statement did not run or waited on locks | Inspect blocking transactions and object state |
| Constraint validation | Legacy data violates `UNIQUE`/`NOT NULL` | Count/fix invalid records |
| Failed non-transactional DDL | Schema partially altered | Inventory actual indexes/constraints/tables |
| Out of space/WAL | Transactions/recovery affected | Check storage, WAL, and DB health |
| Connection lost around DDL | Unclear if server committed | Compare history against actual schema |
| Checksum mismatch | Applied file modified or history differs | Restore original version, add new migration if needed |
| New app runs ahead of new schema | Repository fails due to missing column/table | Halt rollout and fix deployment order |

If the tool provides a **repair** command, understand exactly what **metadata** it modifies. Repair does not rebuild dropped tables, recover deleted data, or legitimize an invalid schema.

A basic incident plan:

~~~text
Migration fails
       |
       v
Halt rollout / do not deploy dependent code
       |
       v
Verify DBMS, transaction semantics, metadata
       |
       v
Inspect actual schema + data
       |
       +--> Safe to forward-fix? -> New migration
       |
       +--> Need app rollback? -> Verify schema compatibility
       |
       +--> Need restore? -> Backup/PITR + reconciliation
       |
       v
Re-validate + integration tests + monitoring
~~~

**Do not edit rows directly in `flyway_schema_history` or `DATABASECHANGELOG`** just to push a pipeline past an error. Doing so can detach metadata state from the physical state of the database.

## 16. Rollback, Forward Fix, and Data Recovery

A migration file might contain:

~~~sql
ALTER TABLE customers DROP COLUMN full_name;
~~~

Once the column is dropped and committed, adding back a column of the same name does not restore old data. "Migration rollback" is not equivalent to "data restored to the exact prior point".

Three common approaches:

1. **Forward fix:** create a new migration fixing the schema/data from the current state. This is often preferred when production already has new transactions and data loss must be avoided.
2. **Application rollback:** revert to the old binary when the schema remains **compatible** with that binary. Never rely on app rollback if old columns/table names were dropped.
3. **Restore/PITR:** recover from backup and WAL to an appropriate point if errors caused data loss unrecoverable via forward fix. Account for valid transactions after the restore point and external side effects.

Some tools support configurable rollback/undo for certain migration types, yet **not all operations are automatically reversible**. `DELETE` steps, precision-losing type conversions, or wrong data updates require dedicated recovery strategies.

### 16.1. Before Applying High-Risk Migrations

- Have an appropriate backup or snapshot with verified restore.
- Have business-approved RPO/RTO targets.
- Have an equivalent staging copy/schema to test on.
- Measure lock time, rewrite time, WAL, and replication lag.
- Identify which apps depend on the old schema and their rollback paths.
- Define clear stop steps and abort conditions.
- For sensitive data, ensure logs/backups and deployment accounts are protected.

## 17. CI/CD and Code Review for Migrations

Migrations are production changes that affect persistent data, so reviews are no less critical than Java code reviews.

### 17.1. Pull Request Checklist

- Unique version and correct dependency order.
- Migration files already run on shared environments **are unmodified**.
- SQL uses the exact DBMS dialect.
- `ADD COLUMN`, indexes, and constraints satisfy data preconditions.
- Does not break compatibility with still-running old apps.
- Index creation/`ALTER TABLE` has acceptable lock levels and expected duration.
- Large backfills have batching/checkpoints/idempotency and do not hold transactions too long.
- Permissions, roles, schema names, secrets, and connection paths are controlled.
- Verification methods and recovery/rollback plans are in place.
- Integration tests run against the **current production schema**, not just an empty database.

### 17.2. Testing on Empty Databases vs. Upgrade Databases

Two scenarios need separate testing:

**Bootstrap test:** create a fresh database, apply the full V1..Vn migration set, and run integration tests. This detects missing migrations or wrong dependencies.

**Upgrade test:** restore a database at the version currently running in production (with representative legacy data), and apply only the pending steps. This detects **`NULL` values, duplicates, locks, index length limits, or invalid type conversions** that an empty database hides.

A pipeline may test multiple supported upgrade paths if the application maintains multiple operational branches.

### 17.3. Avoid Emitting Unreviewed DDL Commands

Do not let applications alter schemas via ad-hoc `ALTER TABLE` statements during HTTP requests. While Hibernate or an ORM may auto-adjust schemas in development, production should use managed migrations and validate structures via appropriate configuration.

**Schema changes must have one clear coordinator** to prevent ORM startup, Flyway, and manual scripts from racing to modify structure.

## 18. Multiple Shards, Tenants, and Databases

In multi-tenant or sharded architectures, each database/shard may keep **its own history**.

~~~text
Release requires V12
    |
    +-- Shard A: V12 SUCCESS
    +-- Shard B: V12 SUCCESS
    +-- Shard C: V11, not yet applied
    +-- Shard D: V12 FAILED
~~~

Some shards being on V12 does not mean the whole system is on V12. If new Java code requires V12, routing requests to Shard C may fail.

Requirements:

- Track version and success per **database/shard**.
- Coordinate migrations with concurrency limits to avoid all shards generating DDL load simultaneously.
- Maintain compatibility windows for old/new apps while rollouts are incomplete.
- Gate features requiring the new schema on shards that have not reached the version.
- Plan backup/recovery per shard, including when one shard's migration fails.
- Avoid treating a local `Connection.commit()` as an atomic transaction across shards.

If a migration applied to only some shards, retries must be driven by each shard's history and state; do not rerun V12 blindly across all shards without classification.

## 19. Observing and Auditing Data Evolution

Useful metrics/signals:

| Signal | Meaning |
|---|---|
| **schema_version** per environment/database | Which version each database has reached |
| **pending_migration_count** | Number of unapplied steps |
| **migration_duration_seconds** | Which step is running abnormally long |
| **migration_failure_total** | Failure counts and reasons |
| **checksum_validation_error** | Applied file contents do not match |
| **migration_lock_wait** | Which actors are waiting for migration lock |
| **DDL blocked queries** | How migration impacts live traffic |
| **backfill_rows_processed/remaining** | Progress of data backfill |
| **WAL rate / replication lag** | Whether backfill/DDL is slowing down replicas |
| **schema_compatibility_gate** | Which binary requires which schema version |

Metric names are instrumentation design examples, not defaults across all tools. Logs should include **deployment ID, Git commit, database/shard, version, migration name, duration, and outcome**, avoiding passwords, access tokens, or user payloads.

### 19.1. Querying Flyway History

When using the default Flyway table name for a corresponding version and an account granted read permissions:

~~~sql
SELECT installed_rank, version, description, script,
       installed_on, execution_time, success
FROM flyway_schema_history
ORDER BY installed_rank;
~~~

Metadata table structure varies by tool/version and may be configured with a different name. Do not use this query for Liquibase without its corresponding table.

### 19.2. Inspecting Waiting Transactions in PostgreSQL

~~~sql
SELECT pid, state,
       now() - xact_start AS transaction_age,
       wait_event_type, wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start;
~~~

This is only a point-in-time snapshot; level of detail depends on permissions. Combine migration logs, locks, and DB metrics to diagnose why DDL is slow.

## 20. Scenario Exercises

### Exercise 1 — V2 File Modified After Execution

Production has already applied V2. A developer opens V2 to add an index, causing the tool to report a checksum mismatch. How should this be handled?

**Hint:** Do not edit history to force it through. Restore the original V2 content, add a new migration version for the index, and re-validate.

### Exercise 2 — History Reports OK, Schema Is Wrong

The history table reports V5 `success`, yet someone ran `DROP INDEX` outside the pipeline. Can you conclude the schema is completely valid?

**Hint:** No. Checksums only verify historical migration contents and do not automatically detect all drift; introspection and diffing are needed.

### Exercise 3 — Rolling Deployment Column Rename

App v1 reads `full_name`; App v2 reads `display_name`. Should `full_name` be renamed to `display_name` in one deployment while both versions run concurrently?

**Hint:** Not safe if App v1 still uses the old name. Use expand-migrate-contract or a controlled downtime window.

### Exercise 4 — Large Data Backfill

A migration runs `UPDATE` on 100 million rows in one long transaction during peak hours. What are the risks?

**Hint:** Locks, WAL, replication lag, timeouts, and hard resumption. Use batches, checkpoints, idempotency, and monitoring.

### Exercise 5 — Concurrent Index

A migration contains `CREATE INDEX CONCURRENTLY`, but the tool wraps the statement in a transaction block, causing an error. Why?

**Hint:** PostgreSQL forbids this command inside a transaction block. Configure a non-transactional migration per the tool and inspect for invalid indexes if it ran partially.

### Exercise 6 — Failed DDL

A DBMS implicitly commits DDL. A three-step migration fails on the third step. Can you assume all DDL rolled back?

**Hint:** No. Inspect altered objects and history before fixing/retrying.

### Exercise 7 — Baselining the Wrong Environment

The team enables auto-baseline on an uninventoried database, and the tool treats it as a managed schema. What is the risk?

**Hint:** The schema may be wrong or missing objects; baseline metadata does not prove structural correctness.

### Exercise 8 — Different Versions Across Shards

Shards A/B are on V12, while shard C is still on V11. The new app only reads a column added in V12. What should be done?

**Hint:** Compatibility gates and coordinating shard C's migration first, or keeping code supporting V11 until rollout completes.

### Exercise 9 — App Rollback After `DROP COLUMN`

A migration dropped `full_name`, then app v2 fails and the team plans to roll back to binary v1 which reads `full_name`. Is it safe?

**Hint:** No, the schema broke compatibility. A forward-fix plan or controlled recovery is required.

### Exercise 10 — Two Branches Using Same V8

Two PRs created different V8 files, and one has already run on staging. How should this be resolved?

**Hint:** Reconcile staging history; pick a new version and appropriate process rather than arbitrarily renaming an already-applied file.

## 21. Summary

**Managing migrations with versioning and execution history** turns database changes into a traceable, testable process. **Version** establishes order, **migration scripts/changesets** describe changes, **checksums** alert when contents are altered, and **history** records which steps each database has applied. History is not a backup and does not guarantee the actual schema has not drifted.

In Java, safe evolution combines **Flyway or Liquibase, transaction boundaries, JDBC/DataSource, CI/CD, code review, and concurrency control**. For systems with rolling deployments, prefer **expand → migrate → contract**; for large datasets, backfill in idempotent batches with separate checkpoints; for high-risk DDL, measure locks, maintain backups/restores, and prepare rollout halt plans.

A mature system does not just answer "which migration V is it on?", it answers **"which database has run it, what is the actual data state, which application versions still depend on the old schema, and how will we recover if the change fails?"**.
