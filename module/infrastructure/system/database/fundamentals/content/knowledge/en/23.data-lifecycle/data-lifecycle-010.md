# Distinguishing Migrations, Backups, and Seed Data

## 1. Three Tasks Often Confused

A sales application is preparing a new release. The engineering team needs to add a column to the orders table, protect existing data before deployment, and pre-populate a status catalog for the application to use. All three tasks involve data, yet solve three distinct problems:

- **Migration** modifies existing structures or data in a version-controlled manner. Example: adding a `delivery_note` column, converting legacy values to a new format, or creating an index.
- **Backup** creates a copy usable to restore a database to a saved state. Example: taking a backup before a release and retaining WAL for point-in-time recovery.
- **Seed / initial data** inserts data required for the application to start operating. Example: order status catalogs, currencies, or default settings.

All three tasks may appear in the same release pipeline, yet never substitute for one another. Backups do not upgrade schemas; migrations do not create recovery copies; seed data is not a backup of operational business data.

This lesson belongs to the **Data Lifecycle** chapter of **DATABASE_FUNDAMENTALS**. The curriculum builds a foundation in database management systems, relational and non-relational models, table structures, keys, and integrity constraints; learners understand normalization, basic SQL, transactions, concurrency, indexing, and principles for choosing, connecting, and operating data warehouses. Consequently, this content situates migrations, backups, and seeds within the lifecycle of designing, deploying, operating, and recovering data.

After this lesson, learners can:

1. State the objectives and outputs of migrations, backups, and seed data.
2. Distinguish schema migrations, data migrations, and initial reference data.
3. Explain why migrations require ordering, version history, and compatibility strategies.
4. Choose backup types and describe how to test recoverability.
5. Design repeatable, stable, and safe seed data.
6. Build deployment sequences incorporating backups, migrations, seeds, and verification.
7. Recognize common mistakes when rolling back, restoring, or running seeds in production.

Command and SQL examples use **PostgreSQL**. The concepts apply more broadly, yet syntax, transactional DDL capabilities, migration tools, and backup methods vary by DBMS. Always consult documentation for the exact version in operation.

---

## 2. Nature and Goals of Each Concept

### 2.1. Migration: Moving a Database from One Version to Another

A migration is a documented, version-managed change. It can affect:

- **Schema:** tables, columns, data types, constraints, views, functions, indexes.
- **Existing data:** reformatting, normalizing values, splitting/merging columns, moving data to new tables.
- **Dependent structures:** foreign keys, triggers, permissions, sequences, and related objects.

For example, the initial version of a customers table stores only full name:

```sql
CREATE TABLE shop.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

A later version wants separate first and last names. Migrations can add new columns, convert old data, update the application, and only then drop the old column. This is an ordered transition process, not merely a single `ALTER TABLE` statement.

### 2.2. Backup: Keeping a Recoverable Checkpoint

A backup is a copy of data or a database taken at a specific point in time using a defined method. It covers scenarios such as:

- Hardware failure or storage corruption.
- Accidental table deletion or data overwrite.
- Application bugs corrupting data.
- Security incidents or unauthorized encryption (ransomware).
- Restoring an environment for investigation or testing.

A backup file has operational value only when the organization knows which database it belongs to, when it was created, what additional components are required to restore it, and that restoration has been tested.

### 2.3. Seed: Providing Intentional Initial Data

Seed data is a dataset loaded so the application has required values or configuration. Examples:

- Order statuses: `PENDING`, `PAID`, `CANCELLED`.
- Country lists, currency codes, or units of measure.
- Default roles and permissions.
- Notification types, shipping methods.
- Non-secret system configuration.

Seed data is typically managed alongside source code or deployment pipelines so it can be applied to fresh environments. Seeds should never contain production passwords, tokens, secret keys, or real personal data merely for environment-setup convenience.

### 2.4. Direct Comparison

| Criterion | Migration | Backup | Seed |
|---|---|---|---|
| Goal | Move database to a new version | Enable data recovery | Provide necessary initial data |
| Input | Current schema/data version and desired changes | Database or dataset at backup time | Defined canonical dataset |
| Output | Schema/data in the new state | Backup copy and recovery metadata | Inserted/updated data rows |
| When executed | When deploying changes or transforming data | On schedule, before major changes, or per policy | When provisioning environments, installing, or releasing |
| Repeatability | Must manage ordering and applied state | Creates multiple copies per schedule/retention | Should be idempotent |
| Verification | Migration version, schema, and post-conversion data | Test restore, integrity, and recovery duration | Check keys, counts, and expected values |
| Does not replace | Not a backup | Not a migration or seed | Not a backup or migration |

A concise mnemonic:

- Migration answers: **how must the database change?**
- Backup answers: **if an incident occurs, where do we recover from and to what point in time?**
- Seed answers: **what baseline data does a fresh system need in order to operate?**

---

## 3. Types of Migrations

### 3.1. Schema Migration

Schema migrations alter structural definitions. Example adding a column:

```sql
ALTER TABLE shop.orders
ADD COLUMN delivery_note TEXT;
```

Other changes include:

- Creating or dropping tables.
- Adding, modifying, or removing columns.
- Adding primary keys, foreign keys, unique, or check constraints.
- Creating indexes.
- Changing data types or defaults.
- Creating views, functions, triggers.

Not all schema changes carry equal cost. Adding a nullable column can be lightweight compared to changing a column type on a large table or adding a constraint that scans every row. Check locking behavior, table rewrites, and execution time for your specific DBMS/version.

### 3.2. Data Migration

Data migrations convert existing data into a new representation while preserving business meaning.

For example, legacy `full_name` is gradually replaced by `given_name` and `family_name`. Splitting names can be non-deterministic because naming conventions vary; migrations need clear policies and handling for unparseable cases.

A more deterministic example is standardizing status codes:

```sql
UPDATE shop.orders
SET status = 'CANCELLED'
WHERE status = 'CANCELED';
```

This is a data value conversion. Before running, know how many rows are affected, business equivalence rules, whether legacy apps still write old values, and how to handle interruptions.

### 3.3. Combined Schema and Data Migrations

A single change often spans multiple steps. For instance, adding `status_code` to replace text `status`:

1. Add the new column, initially nullable.
2. Deploy applications capable of reading the new column while remaining compatible with the old column.
3. Backfill existing data into the new column.
4. Verify converted rows and handle invalid rows.
5. Switch applications to write/read the new column.
6. Once legacy consumers are gone, add appropriate constraints.
7. In a later release, drop the old column.

Splitting into small migrations lowers risk and improves observability. For large tables, chunk backfills into batches to limit long transactions, long locks, WAL spikes, and replication pressure.

### 3.4. Versioned Migrations and Applied History

Migration tools normally manage versioned scripts, such as:

```text
V001__create_customers.sql
V002__create_orders.sql
V003__add_delivery_note.sql
V004__normalize_order_status.sql
```

Naming and syntax vary by tool. What matters is that each migration has a stable identifier and the system records which migrations succeeded.

A migration history table may store:

- Version or migration ID.
- Migration name.
- Applied timestamp.
- Script content checksum.
- Tool version or deployer (if policy permits).

Example query on a hypothetical history table:

```sql
SELECT version, description, installed_on, success
FROM schema_migrations
ORDER BY version;
```

Table and column names above are illustrative; actual tools define their own schemas.

**Never modify a migration already applied in shared environments** just to tidy up the file. Altering old scripts breaks checksums or causes environments to diverge in history. When logic needs fixing, create a new migration to update the database state forward.

### 3.5. Forward Migrations and Rollbacks

A *forward migration* moves the database to a new state. Rollback can mean one of two things:

- **Transaction rollback:** aborting uncommitted changes inside the current transaction.
- **Down migration:** a script attempting to revert schema/data from the new state back to the old state.

These two concepts are not the same. Once a migration commits, a transaction `ROLLBACK` cannot undo it.

Not every migration is fully reversible. For instance, dropping a column or merging values can lose information. In such cases, restoring from backup or writing a corrective migration may be more appropriate.

---

## 4. Designing Safe Migrations

### 4.1. Define Before and After States

Every migration should answer:

- What state are the current database schema and data in?
- What is the desired post-migration state?
- Which applications or jobs read/write the affected objects?
- Which constraints or indexes depend on them?
- Does the change cause data loss?
- Does the application need a multi-step rollout?
- Which queries or metrics verify success?

A migration should never be an isolated SQL statement lacking context. Documenting goals, assumptions, and success criteria helps operators understand impact.

### 4.2. Prefer Expand-and-Contract for Breaking Changes

The *expand-and-contract* pattern splits major changes into stages.

**Expand:** add new structures while keeping old structures so old and new applications can operate concurrently during transition.

**Migrate:** transition data and consumers to the new structure.

**Contract:** remove old structures only after confirming no applications, reports, jobs, or integrations still depend on them.

For example, renaming a column should not always be done by dropping the old column and adding the new one in a single deploy. With multiple application versions running concurrently, an instant rename immediately breaks older instances.

### 4.3. Batched Backfills

A single `UPDATE` across tens of millions of rows can create huge transactions, hold row versions long, bloat WAL, and lag replicas. Partition backfills by key or data ranges.

Illustrative primary-key batch update:

```sql
WITH batch AS (
    SELECT order_id
    FROM shop.orders
    WHERE status_code IS NULL
      AND status IN ('PENDING', 'PAID', 'CANCELLED')
    ORDER BY order_id
    LIMIT 1000
)
UPDATE shop.orders AS o
SET status_code = CASE o.status
    WHEN 'PENDING' THEN 'P'
    WHEN 'PAID' THEN 'A'
    WHEN 'CANCELLED' THEN 'C'
    ELSE NULL
END
FROM batch
WHERE o.order_id = batch.order_id;
```

Operational tooling must loop this command in batches until no rows remain to convert, track progress, and check `ELSE NULL` cases. The example assumes `status_code` already exists and the table has the matching columns.

To avoid reprocessing the same rows, batch selection must exclude already-completed rows. If interrupted, the next run resumes on remaining rows.

### 4.4. Idempotency and Rerun Safety

Migrations are normally marked applied and not re-run automatically. However, certain operational tasks or backfills must resume safely after interruption.

An idempotent operation can execute multiple times and still yield the exact desired state. Example:

```sql
UPDATE shop.orders
SET status = 'CANCELLED'
WHERE status = 'CANCELED';
```

After the first pass, unless new rows arrive with the old value, subsequent runs change nothing further.

Not every `IF NOT EXISTS` statement is inherently safe. For instance, `CREATE TABLE IF NOT EXISTS` only avoids an error when the table name exists; it does not verify the existing table has the exact columns, types, constraints, or structure the migration expects.

### 4.5. Transactions and DDL Limits

PostgreSQL supports running many DDL commands inside transactions, yet not every command is allowed inside a transaction block. For instance, `CREATE INDEX CONCURRENTLY` cannot execute inside a regular transaction block.

Never assume every migration can wrap in a single transaction. Check the properties of each command, migration tool, and DBMS version. If a migration has non-atomic steps, track progress state, resumption steps, or failure recovery procedures.

### 4.6. Locks, Runtime, and Application Impact

Before running migrations on large tables, evaluate:

- Lock type required and lock hold duration.
- Whether a table rewrite or full table scan occurs.
- Impact on active queries and long-running transactions.
- WAL generation and replication lag.
- Temporary disk space and new index size.
- Deployment during peak vs. off-peak hours.
- Compatibility of concurrent old and new app versions.

Testing on a data copy resembling production size and distribution gives far better estimates. Tiny dev databases verify only syntax and basic logic, not production runtime.

---

## 5. Backups: Types, Scope, and Recoverability

### 5.1. Logical Backups

Logical backups save logical representations of objects and data, typically via statements or dump formats restorable into a database.

In PostgreSQL, `pg_dump` creates a logical dump of one database. Custom format example:

```bash
pg_dump -Fc -d shopdb -f shopdb_20261215.dump
```

List archive contents:

```bash
pg_restore --list shopdb_20261215.dump
```

Restore into a pre-created database:

```bash
createdb shopdb_restore_test
pg_restore -d shopdb_restore_test shopdb_20261215.dump
```

Logical backups are convenient when restoring one database or moving data across compatible versions. However, a single-database dump does not necessarily capture all cluster-level objects, roles, or external configurations. Back up global objects separately when full recovery requires them.

### 5.2. Physical Backups

Physical backups copy underlying data files in a DBMS-supported manner. In PostgreSQL, create a base backup using `pg_basebackup`:

```bash
pg_basebackup -D /backup/base_20261215 -Fp -Xs -P
```

Physical backups generally suit full-cluster recovery and combine with WAL for point-in-time recovery. They tie more tightly to DBMS version, architecture, and storage layout; never treat physical backup files like an arbitrarily importable logical dump.

### 5.3. Full, Incremental, and Differential

Terms describing backed-up data scope:

- **Full backup:** complete copy per tool definition.
- **Incremental backup:** saves changes since a prior backup; may require a chain of backups to restore.
- **Differential backup:** saves changes since the last full backup; usually needs the base full backup plus the latest differential.

Not all DBMSs or tools support identical types and chaining. Traditional PostgreSQL pairs base backups with WAL archiving for PITR; some backup tools provide their own incremental mechanisms.

### 5.4. WAL and Point-in-Time Recovery (PITR)

PostgreSQL writes changes to Write-Ahead Log (WAL). With proper WAL archiving and retention, you can restore a base backup and replay WAL up to a target timestamp or transaction.

PITR is valuable when recovering to just before an accidental deletion or data corruption. However, it requires:

1. A valid base backup.
2. All required WAL segments from the base backup through the target time.
3. Proper recovery configuration.
4. Tested restore and post-restore verification procedures.

If a single required WAL segment is missing, the recovery chain may fail to complete. Keeping WAL without a matching base backup is likewise insufficient to restore a full database.

### 5.5. Consistent Backups

A backup must represent a consistent, recoverable state per DBMS rules. Logical dumps use their own consistent snapshot mechanism. Physical backups must follow DBMS-supported backup procedures and capture required WAL.

Never manually copy a running database's data directory and call it a valid backup. Direct file copying captures pages at differing instants and lacks information required for recovery.

### 5.6. Backups Are Not Replication

Replication maintains one or more copies updated with changes from the primary. Depending on architecture, it serves availability, read scaling, or failover.

If a user accidentally deletes rows and the operation replicates, replicas also receive the deletion. If data is maliciously encrypted, changes can propagate to replicas. Therefore:

- Replication does not replace independent backups.
- Backups need separate retention and protection policies.
- Copies should be isolated from the production environment.
- Restores must be tested—not merely checking that backup jobs exited green.

---

## 6. RPO, RTO, and Backup Policies

### 6.1. RPO: How Much Data Loss Is Acceptable?

**Recovery Point Objective (RPO)** is the maximum data loss the business can tolerate, typically expressed as a time duration.

For example, a 15-minute RPO means during an incident, the goal is recovering data to a point no older than 15 minutes prior to the incident, under stated architecture and assumptions.

RPO drives:

- Backup frequency.
- WAL or log archiving frequency.
- Replication lag where applicable.
- Log storage and off-site shipping capabilities.
- Monitoring for gaps in backup chains.

### 6.2. RTO: How Long to Restore Operations?

**Recovery Time Objective (RTO)** is the target duration to restore service after an incident.

RTO covers many steps beyond file copying:

- Provisioning infrastructure and database servers.
- Fetching appropriate backups.
- Restoring data and replaying logs.
- Verifying schemas, data, permissions, and connectivity.
- Pointing applications to the recovered database.
- Verifying critical business flows.

A massive backup might meet RPO yet fail RTO if restoring takes too many hours. Rehearse on realistic infrastructure and scale.

### 6.3. Retention and Multi-Tier Storage

Backup policies should define:

- How often full/base backups run.
- How long WAL/logs are retained.
- How many daily, weekly, and monthly backups are kept.
- Which copies sit off-site or across fault domains.
- Which copies are encrypted and who has access.
- How checksums, integrity, and readability are verified.
- When expired backups are deleted and who approves.

Never retain only the latest single backup. If corruption occurred before that latest backup ran, the latest copy already contains the corrupted state.

### 6.4. Protecting Backups

Backups typically contain sensitive data identical to the source database. You must:

- Encrypt in transit and at rest.
- Manage encryption keys separately with access control.
- Restrict read, delete, and retention-change permissions.
- Monitor access and deletion actions.
- Maintain immutable/WORM copies if policy requires.
- Never commit backup files, passwords, or credentials into repositories.

---

## 7. Seed and Initial Data

### 7.1. Seed Data Differs from Transactional Business Data

Seed data is intentional, stable data pre-defined so the system can operate. Example:

```sql
CREATE TABLE shop.order_statuses (
    status_code TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    is_terminal BOOLEAN NOT NULL DEFAULT FALSE
);
```

Initial data:

```sql
INSERT INTO shop.order_statuses
    (status_code, display_name, is_terminal)
VALUES
    ('PENDING', 'Đang chờ xử lý', FALSE),
    ('PAID', 'Đã thanh toán', FALSE),
    ('CANCELLED', 'Đã hủy', TRUE);
```

These rows are reference data ensuring the application uses one shared set of status codes. They do not represent actual customer orders.

### 7.2. Seeds Should Be Idempotent

A seed script may run repeatedly during environment setup or deployments. If reruns create duplicates, errors or inconsistent data follow.

PostgreSQL supports `ON CONFLICT`:

```sql
INSERT INTO shop.order_statuses
    (status_code, display_name, is_terminal)
VALUES
    ('PENDING', 'Đang chờ xử lý', FALSE),
    ('PAID', 'Đã thanh toán', FALSE),
    ('CANCELLED', 'Đã hủy', TRUE)
ON CONFLICT (status_code) DO UPDATE
SET display_name = EXCLUDED.display_name,
    is_terminal = EXCLUDED.is_terminal;
```

The statement uses `status_code` as a stable key. Reruns update the same rows rather than inserting new records.

However, use `DO UPDATE` only when the seed owns those columns. If operators are allowed to customize display names in production, overwriting them on every deploy destroys valid customizations. In that case, use `DO NOTHING`, or separate code-managed defaults from user-managed configuration.

### 7.3. Stable Keys and Dependent Data

Seeds should use natural keys or stable codes where fitting, such as `status_code`, `currency_code`, `role_code`. Avoid relying on randomly generated auto-increment IDs if other scripts reference those IDs across environments.

If seed data has parent-child relationships, load in foreign-key order:

1. Parent catalog tables.
2. Child catalog tables referencing parents.
3. Subsequent configurations or dependent relations.

Use transactions where supported so seeds never end up half-loaded.

### 7.4. Seeds, Fixtures, and Sample Data

Terminology varies by framework, yet common distinctions are:

- **Seed/reference data:** baseline data required for the app to run, applicable across environments.
- **Fixture/test data:** data crafted for testing specific scenarios, usually non-production.
- **Demo/sample data:** illustrative data for demos or training.

Never load fixtures containing thousands of fake customers, fake orders, or test data into production simply because they sit in the same folder. Separate commands and configs by environment to avoid accidental execution.

### 7.5. Sensitive Initial Data

Never package default passwords, API tokens, private keys, or production credentials inside seed scripts. If a system needs an initial admin account, create it via a controlled bootstrap workflow such as:

- Generating a secure invite or one-time password over a protected channel.
- Pulling secrets from a secret manager or approved deployment mechanism.
- Enforcing immediate credential rotation on first use.
- Recording audit events and limiting privileges.
- Never logging secrets.

---

## 8. Coordinating Migrations, Backups, and Seeds in a Release

### 8.1. Reference Sequence

A deployment workflow might include:

1. **Review changes:** identify impacted schemas, data, apps, and jobs.
2. **Verify backups:** confirm latest backup is valid, WAL covers PITR needs, and restore targets exist.
3. **Rehearse:** dry-run migrations and restores in a production-like staging environment.
4. **Take release backup:** if risk level and policy require it.
5. **Run expand migrations:** add compatible new structures.
6. **Run data migrations/backfills:** transform data in monitored batches.
7. **Deploy application:** gradually shift consumers to new structures.
8. **Run seeds:** load or sync reference data needed by the new version.
9. **Verify:** check schemas, constraints, counts, data, and business flows.
10. **Contract in an appropriate later release:** drop old structures after confirming zero dependent consumers.

This is a reference sequence, not a rigid rule for every app. For example, a seed needing a foreign key into a new table must run after the schema migration yet before the new application boots. Order steps by actual dependencies.

### 8.2. Pre- and Post-Migration Checks

Example adding `delivery_note`:

```sql
ALTER TABLE shop.orders
ADD COLUMN delivery_note TEXT;
```

Before deploying, check catalogs to see whether the column already exists. After migrating, verify its definition:

```sql
SELECT
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_schema = 'shop'
  AND table_name = 'orders'
  AND column_name = 'delivery_note';
```

If the migration includes a backfill, check remaining missing rows:

```sql
SELECT COUNT(*) AS rows_without_status_code
FROM shop.orders
WHERE status_code IS NULL;
```

Expected counts depend on business rules; not every new column requires NOT NULL immediately.

### 8.3. Verifying Seeds

For a status catalog, check the code set:

```sql
SELECT status_code, display_name, is_terminal
FROM shop.order_statuses
ORDER BY status_code;
```

Check uniqueness via primary key and completeness by comparing against the expected code list. Never assume an exit code of 0 means data is right; verify actual database contents.

### 8.4. When to Restore Instead of Rolling Back a Migration?

Not every migration failure requires restoring the entire database.

- If uncommitted inside a transaction, roll back the transaction as supported by the DBMS.
- If committed with a minor flaw, a corrective migration is often safer.
- If data was deleted or overwritten irrecoverably, evaluate backup restore or PITR.
- If only a subset of data was affected, restore to a temporary environment and extract needed rows after checking relationships and consistency.
- If the schema changed and the new app already wrote new-format transactions, restoring the whole database back to an old point loses valid post-backup transactions. Plan reconciliation or transaction replay.

Restoring is high-impact. Restore into an isolated target, preserve the current state for investigation if needed, and verify data before reopening traffic.

---

## 9. End-to-End Example: Releasing a Status Code Column

Suppose `shop.orders` stores text statuses. A new app version wants short codes to standardize and decouple from display labels.

Assume the current table has `order_id`, `status`, and other business columns. A simplified illustrative schema:

```sql
CREATE SCHEMA IF NOT EXISTS shop;

CREATE TABLE shop.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status TEXT NOT NULL
);
```

### 9.1. Expand: Add New Column

```sql
ALTER TABLE shop.orders
ADD COLUMN status_code CHAR(1);
```

Initially nullable so the legacy app continues running during transition.

### 9.2. Seed Reference Table

```sql
CREATE TABLE shop.order_statuses (
    status_code CHAR(1) PRIMARY KEY,
    status_name TEXT NOT NULL
);

INSERT INTO shop.order_statuses(status_code, status_name)
VALUES
    ('P', 'Đang chờ xử lý'),
    ('A', 'Đã thanh toán'),
    ('C', 'Đã hủy')
ON CONFLICT (status_code) DO UPDATE
SET status_name = EXCLUDED.status_name;
```

This seeds the reference table. It does not convert existing orders.

### 9.3. Data Migration: Convert Existing Data

```sql
UPDATE shop.orders
SET status_code = CASE status
    WHEN 'PENDING' THEN 'P'
    WHEN 'PAID' THEN 'A'
    WHEN 'CANCELLED' THEN 'C'
END
WHERE status_code IS NULL;
```

On large tables, run in batches and monitor impact. Before adding constraints, check unmapped values:

```sql
SELECT status, COUNT(*) AS row_count
FROM shop.orders
WHERE status_code IS NULL
GROUP BY status
ORDER BY status;
```

If rows appear, determine how to handle them instead of forcing an inaccurate default code.

### 9.4. Verify Consistency

```sql
SELECT COUNT(*) AS mismatched_rows
FROM shop.orders
WHERE status_code IS DISTINCT FROM
    CASE status
        WHEN 'PENDING' THEN 'P'
        WHEN 'PAID' THEN 'A'
        WHEN 'CANCELLED' THEN 'C'
    END;
```

Once the application fully switches to the new code and stops writing the old status, consider adding a foreign key:

```sql
ALTER TABLE shop.orders
ADD CONSTRAINT fk_orders_status_code
FOREIGN KEY (status_code)
REFERENCES shop.order_statuses(status_code);
```

In production, verify NULL rows, locks, and validation costs first. Never add constraints before data satisfies them.

### 9.5. Contract: Remove Old Structure Later

Only when apps, reports, jobs, and integrations stop reading/writing `status`, plan to drop it. Contracting requires its own migration and evidence that zero consumers depend on it.

This example highlights three distinct responsibilities:

- Adding columns and constraints is a schema migration.
- Converting existing rows from text to codes is a data migration.
- Populating `order_statuses` is seeding.
- Taking backups and testing restores before release is recovery protection.

---

## 10. Common Mistakes

| Mistake | Consequence | Proper Practice |
|---|---|---|
| Treating backup as a way to upgrade schemas | Restored DB stays on old schema | Run versioned migrations after verifying restore |
| Treating migration as a backup | No copy to recover lost data | Maintain independent backups and test restores |
| Running seeds every deploy without stable keys | Duplicate records or mismatched IDs | Use unique keys and deliberate conflict handling |
| Seeds overwriting production configs | Destroys valid operator customizations | Separate default data from ops-managed configuration |
| Editing already-applied migrations | History/checksums diverge across environments | Create a new migration |
| Renaming or dropping columns right at deploy | Running old app instances crash | Use expand-and-contract |
| Backfilling entire table in one huge transaction | Heavy locks, WAL, bloat, and replication lag | Batch, measure progress, and throttle load |
| Assuming all DDL is transactional | Scripts fail partway without clean rollback | Check command and DBMS limits |
| Trusting rollback always undoes data migrations | Lost data may be unrecoverable | Preserve old data or prepare corrective migrations/restores |
| Checking only that backup jobs exited green | Backups may fail to restore | Run regular restore drills |
| Relying on replicas without backups | Logical errors replicate to replicas | Keep independent backups per retention policy |
| Storing sole backups on the same production host | Host failure or compromise loses both | Store copies separately with access control |
| Restoring directly onto live production DB | Risks overwriting valid data | Restore to isolated target, verify, then switch traffic |
| Running test fixtures in production | Fake data corrupts operations and reports | Separate seeds, fixtures, and sample data by environment |
| Putting secrets in seeds or repositories | Credential leakage | Use secret managers or secure bootstrap |

---

## 11. Applied Exercises

### Exercise 1 — Classifying Operations

Classify each action as migration, backup, or seed:

1. Adding column `phone_verified_at` to the customers table.
2. Taking a logical dump before a release.
3. Loading the list of supported currency codes.
4. Converting `CANCELED` to `CANCELLED` in existing data.
5. Restoring a database from a base backup and WAL.

**Hint:** 1 is schema migration; 2 and 5 belong to backup/restore; 3 is seed; 4 is data migration.

### Exercise 2 — Is a Migration Reversible?

A migration drops `legacy_code` after merging its values into `new_code`.

**Question:** Why might a down migration fail to restore the original data? What preparation is needed?

**Hint:** If multiple old values collapsed into one new value, original values cannot be inferred back. Keep the old column/data copy, backups, or design multi-step transitions.

### Exercise 3 — Designing Expand-and-Contract

An application switches from `full_name` to `given_name` and `family_name`.

**Task:** Propose a deployment sequence so old and new versions can coexist.

**Hint:** Add new columns; deploy compatible app; backfill; switch reads/writes; verify consumers; drop old column in a later release.

### Exercise 4 — Repeatable Seeds

Write a seed statement for three status codes ensuring reruns create no duplicate rows.

**Hint:** Put a primary key on `status_code`, then use `INSERT ... ON CONFLICT` with `DO UPDATE` or `DO NOTHING` matching data ownership.

### Exercise 5 — Backups and Replicas

A system has a primary and a synchronous replica. An operator accidentally deletes data on the primary.

**Question:** Why doesn't the replica necessarily rescue recovery?

**Hint:** Valid replication deletes replicate to the replica. An independent backup/PITR or historical copy immune to erroneous writes is required.

### Exercise 6 — RPO and RTO

The business requires max 10 minutes of data loss and service recovery within 1 hour.

**Task:** Explain how these two figures shape backups, WAL, infrastructure, and drills.

**Hint:** RPO governs recovery point freshness; RTO governs retrieval speed, restore, log replay, verification, and traffic cutover. Must be measured via drills.

### Exercise 7 — Large Table Backfills

A 30-million-row orders table needs status conversion.

**Question:** Why avoid a single UPDATE by default? Describe batching and metrics to watch.

**Hint:** Chunk by primary key or ranges; monitor remaining rows, batch duration, WAL, locks, replication lag, and app load.

### Exercise 8 — Restore vs. Corrective Migration

A committed migration misnamed display labels for 20 catalog codes. No transactional business data was lost.

**Question:** Is a full database restore necessary?

**Hint:** Usually a corrective migration or controlled data update suffices. Full database restore would risk losing valid post-backup transactions.

### Exercise 9 — Seeds and Operational Config

A seed sets the default display name for a fee type. Operations customized that name in production.

**Question:** What problem can `ON CONFLICT DO UPDATE` cause? Propose a policy.

**Hint:** Seeds can overwrite customizations. Define which columns are code-owned vs. ops-owned; use `DO NOTHING` or split tables/columns.

### Exercise 10 — Verifying Backups

A backup job reports success every night yet has never been test-restored.

**Task:** Outline minimum verification steps.

**Hint:** Verify artifacts and metadata; restore into an isolated environment; inspect schemas, data, permissions, extensions, and key query paths; measure duration; log results.

---

## 12. Pre-Release and Recovery Checklist

| Area | Verification Question |
|---|---|
| Migration | Have schema/data changes and dependencies been identified? |
| Migration | Are versioning, run order, and applied history tracked? |
| Migration | Have locks, rewrites, WAL, replication lag, and runtime been assessed? |
| Migration | Are old/new applications compatible during transition? |
| Migration | Is backfill batched and resumable after interruption? |
| Migration | Do verification queries and failure handling plans exist? |
| Backup | Is a valid backup with all required components available to restore? |
| Backup | Are RPO/RTO and retention defined? |
| Backup | Are required WAL/logs continuous and stored safely? |
| Backup | Are backups encrypted, access-controlled, and isolated from production? |
| Backup | Have restores been rehearsed and recovery times measured? |
| Seed | Do seeds use stable keys and safe rerun policies? |
| Seed | Do seeds avoid overwriting ops-managed production configs? |
| Seed | Are parent rows loaded before child rows per foreign keys? |
| Seed | Are fixtures and sample data excluded from production? |
| Release | Does the order of migrations, deploys, seeds, and checks match dependencies? |
| Recovery | If restoring, is the target isolated with a traffic-cutover plan? |
| Recovery | Is there reconciliation for transactions occurring after the backup checkpoint? |

## 13. Key Takeaways

- **Migrations** manage versioned schema and data changes. They require ordering, history, compatibility checks, and failure plans.
- **Backups** create recovery checkpoints. A backup is reliable only when complete, protected, and test-restored.
- **Seeds** supply intentional baseline data. Seeds need stable keys, safe rerun behavior, and must never overwrite operator-owned configs.
- Schema migrations, data migrations, and seeds can coordinate in one release, yet each carries distinct responsibilities.
- Replicas support availability, never replacing independent backups.
- RPO defines tolerable data loss; RTO defines target service restoration time.
- For breaking changes, expand-and-contract lets multiple app versions coexist during transition.
- Backups, migrations, and seeds must be verified against real outcomes: schemas, data, constraints, restore capability, and business flows.

Managing migrations, backups, and seeds well ensures data evolves under control, remains recoverable during incidents, and keeps environments ready for applications. This is an essential part of the data lifecycle and database operations in **DATABASE_FUNDAMENTALS**.
