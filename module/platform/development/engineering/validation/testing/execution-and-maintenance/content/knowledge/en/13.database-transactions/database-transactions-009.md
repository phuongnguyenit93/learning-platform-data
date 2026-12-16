# Testing Migrations on Legacy Data and Upgrade Paths

Database migrations change schema structures or data to move a database version from an old state to a new state. A migration can succeed on an empty database yet fail on data accumulated over years: columns containing `NULL`, duplicate records, malformed strings, orphan foreign keys, huge tables, or concurrent writes happening during the upgrade. Therefore, migration testing must use data representative of legacy states and verify every upgrade path the product supports.

The goal goes beyond confirming SQL statements execute without errors. Teams must prove legacy data is preserved or accurately transformed, new constraints match real-world data, the application stays compatible during rollout, and recovery procedures exist if a migration is interrupted. Results must be reproducible through schema versions, migration revisions, database engines, dataset revisions, and post-upgrade verification evidence.

## 1. What Are Migrations and Upgrade Paths?

A migration is a managed change to a database schema or data. It may add/drop/rename columns, build indexes, alter constraints, convert data types, normalize data, split tables, or merge structures.

An upgrade path describes the steps bringing a database from a source version to a target version. For instance, suppose a system currently supports database schemas v3, v4, and v5. When releasing v5, determine:

- Are direct upgrades supported only from v4 to v5, or from v3 to v5 via sequential migrations?
- Are fresh installations initialized directly at schema v5, or do they replay all migrations from the start?
- Can old and new application versions operate simultaneously during a rolling deployment?
- Are schema downgrades supported, or is recovery based on roll-forward/backup restoration?
- Must historical data be transformed, preserved unchanged, or archived per business regulations?

| Concept | Meaning | Evidence to Record |
|---|---|---|
| Schema version | Current structural version of the database | Migration history and schema revision |
| Migration | An identified, version-managed change | Migration file, checksum, application timestamp |
| Source version | Schema version prior to upgrade | Legacy database snapshot or metadata |
| Target version | Schema version after upgrade | Target revision and verified structure |
| Upgrade path | Sequence of migrations from source to target | List of migrations and per-step outcomes |
| Dataset revision | Version of data used for testing | Seed/snapshot ID, origin, and checksum |

Schema migrations and data migrations are related but distinct. Adding a column is a schema change; populating millions of legacy rows is a data transformation task. Both aspects and their interaction must be tested.

## 2. Defining Supported Upgrade Scope

Before writing tests, establish the version support policy. Not every system allows upgrading from any arbitrarily old version to the latest version. Some products require stepping through each major version sequentially; others support direct upgrades from designated LTS versions.

Define a clear source-target matrix:

| Upgrade Path | Supported? | How to Test |
|---|---|---|
| Fresh database -> latest schema | Yes | Create empty database and run standard install/migration workflow |
| Immediately preceding version -> new version | Yes | Restore previous version snapshot and run upgrade |
| Oldest supported version -> latest | Per policy | Test directly or through intermediate versions |
| End-of-life unsupported version -> latest | No or conditional | Verify rejection message and intermediate upgrade guidance |
| New schema -> old schema | Usually limited | Test only if official downgrade is supported |

Do not assume running migrations sequentially from the start implies every upgrade path works. If the product requires upgrading v3 to v4 before v5, documentation and upgrade tools should validate that prerequisite and fail clearly if skipped.

### 2.1. Testing Fresh Databases vs. Existing Databases

These two paths can produce different states:

- **Fresh install:** an empty database built from scratch up to the latest schema.
- **Upgrade:** a database with schema and data from an earlier version transformed forward.

Fresh installs can miss bugs triggered only by legacy data, such as rows with null or duplicate values. Conversely, upgrade paths may traverse many incremental migrations while fresh installs load a bundled baseline schema. If the system supports both, test both and verify they converge on equivalent final structures.

## 3. Building a Representative Legacy Dataset

A migration test has value only when input data reflects real-world states. Creating a few clean rows is rarely enough.

### 3.1. Analyzing Existing Data Characteristics

Examine the source version's schema and data to identify:

- Nullable columns, default values, and required fields.
- Legacy values no longer valid under new rules.
- Duplicate records on natural or business keys.
- Empty strings, trailing/leading whitespace, case differences, and Unicode.
- Out-of-range numbers, decimal precision, and values near column length limits.
- Legacy dates/times, timezones, boundary dates, and invalid values.
- Parent-child relationships, orphan foreign keys, and unlinked data.
- Soft-deleted records, historical states, and archived data.
- Large tables, skewed distributions, and rare edge groups.

Do not test only average-case data. Rare edge cases like a customer code with trailing whitespace, an order missing a shipping address, or a midnight-boundary timestamp can break migrations.

### 3.2. Data Categories to Include

| Data Category | Examples | Migration Risks |
|---|---|---|
| Normal data | Records with complete fields and valid relationships | Basic transformation verification |
| Missing values | `NULL`, empty strings, unpopulated fields | Backfill and new constraints |
| Duplicate values | Duplicate emails or business codes under new rules | Unique constraints and conflict handling |
| Boundary values | Max integers, negatives, month-end dates, max-length strings | Type overflow, truncation, rounding errors |
| Non-standard values | Whitespace, mixed casing, Unicode, legacy formats | Normalization and conversion |
| Complex relationships | Multi-level hierarchies, orphan records | Foreign key changes and update order |
| Historical data | Archived or soft-deleted records | Preserving audits and history |
| High-volume data | Millions of rows, skewed distributions | Duration, locks, disk, and performance |

### 3.3. Using Snapshots Safely

If production-derived data is needed, use an approved copy with field minimization and policy-compliant anonymization or pseudonymization. Evaluate re-identification risks, restrict access, and enforce retention limits. Never copy raw personal data or production secrets onto personal laptops, CI artifacts, or test containers.

A snapshot used for migration testing should document:

- Source database engine version and schema version.
- Snapshot timestamp and migration history at that point.
- Dataset revision, origin, and anonymization method.
- Row counts across key tables.
- Checksum or metadata identifying the exact snapshot.
- Operations performed post-restore prior to running migrations.

When production-derived data cannot be used, generate synthetic datasets matching real-world distributions and business rules. Synthetic data should include known anomalies, not just idealized records.

## 4. Designing the Migration Test Suite

A complete test suite spans multiple verification layers, each answering a different question.

| Verification Layer | Question to Answer | Examples |
|---|---|---|
| Migration execution | Did migrations finish and record properly? | Zero exceptions; history table records right version/checksum |
| Schema validation | Is the new structure accurate? | Columns, types, indexes, constraints, and defaults |
| Data validation | Was legacy data transformed accurately? | Backfilled values match rules |
| Integrity validation | Are relationships and constraints intact? | Zero orphans, duplicates, or constraint violations |
| Application compatibility | Can the app read/write the new schema? | Repository, ORM, and API smoke tests |
| Upgrade compatibility | Are app versions compatible during rollout? | Old and new app operate on expanded schema |
| Performance validation | Does the migration meet operational limits? | Duration, lock duration, WAL/disk, and throughput |
| Recovery validation | Can we recover from failures? | Backup restore or forward repair execution |

Never treat a `migrate` command exiting cleanly as sole proof. A migration can complete while misconverting data, skipping rows, or breaking the previous application version.

## 5. Upgrade Testing Workflow on Legacy Data

A reproducible workflow includes:

1. **Select source version:** identify the supported source schema and application version.
2. **Prepare source database:** initialize with the exact older migrations or restore an identified snapshot.
3. **Load legacy data:** apply a representative dataset revision including boundary and historical records.
4. **Record baseline:** capture row counts, checksums/control totals, relationship states, and critical business values.
5. **Take backup/snapshot:** verify restorability before attempting migration.
6. **Run upgrade using production tooling:** use the exact migration runner, ordering, privileges, and configuration.
7. **Check migration history:** confirm version, checksum, status, and zero half-applied migrations.
8. **Verify schema and data:** compare invariants, relationships, counts, and transformation outputs.
9. **Run application on new schema:** execute relevant smoke, integration, and regression tests.
10. **Assess performance and recovery:** measure duration, locks, resource usage, and test recovery procedures in a test environment.
11. **Store evidence:** link Test Run ID, source/target versions, dataset revision, migration revision, and reports.

Never alter the source snapshot after recording the baseline. To test a different data variation, create a new dataset revision or execution so results remain comparable.

## 6. Verifying Data Correctness After Migration

Post-migration checks must rely on business data invariants rather than row counts alone.

### 6.1. Verifying Row Counts

If a migration only adds a column or index, row counts should generally stay unchanged. If a migration merges, splits, or purges records per approved rules, define corresponding reconciliation checks.

Example:

```sql
SELECT COUNT(*) AS customer_count
FROM customer;

SELECT COUNT(*) AS order_count
FROM orders;
```

Save pre- and post-migration counts. Do not assume every table must keep identical counts; justify intentional shifts like deduplication, archiving, or splitting using approved rules.

### 6.2. Verifying Control Totals and Relationships

Control totals may include:

- Total monetary amounts by currency and status.
- Order counts by status.
- Active/inactive/archived customer counts.
- Min/max timestamps or numeric values.
- Row counts with `NULL` in newly added fields.
- Foreign keys with missing parent records.

Example orphan foreign key check:

```sql
SELECT COUNT(*) AS orphan_order_count
FROM orders o
LEFT JOIN customer c ON c.id = o.customer_id
WHERE o.customer_id IS NOT NULL
  AND c.id IS NULL;
```

Results must match expectations under data policy. If the system allows references to archived or soft-deleted customers, adjust queries to reflect that rule.

### 6.3. Verifying Rule-Based Transformations

For each transformed field, define input-to-output mappings. For example, if normalizing email addresses by trimming whitespace and lowercasing, test representative cases:

| Legacy Value | Expected Post-Migration Value |
|---|---|
| `"  QA@EXAMPLE.TEST "` | `qa@example.test` |
| `"user@example.test"` | `user@example.test` |
| `NULL` | `NULL` or replacement per approved rule |
| `""` | Handled per policy: keep empty, convert to null, or flag for remediation |

Never invent arbitrary defaults for legacy data without business justification. Unknown does not mean default. When a migration cannot determine valid data, preserve it, flag exceptions, or halt the upgrade per policy instead of guessing.

## 7. Example: Adding a Normalized Email Field on Legacy Data

Suppose `customer` currently stores `email` with historical data. The new version introduces `email_normalized` for case-insensitive matching and uniqueness. Key risks include legacy nulls, empty strings, whitespace, or two emails differing only by case colliding once normalized.

### 7.1. Pre-Migration Data Profiling

Count missing values and detect prospective collisions:

```sql
SELECT
    COUNT(*) AS total_rows,
    SUM(CASE WHEN email IS NULL THEN 1 ELSE 0 END) AS null_emails,
    SUM(CASE WHEN TRIM(email) = '' THEN 1 ELSE 0 END) AS blank_emails
FROM customer;

SELECT LOWER(TRIM(email)) AS normalized_candidate,
       COUNT(*) AS duplicate_count
FROM customer
WHERE email IS NOT NULL
  AND TRIM(email) <> ''
GROUP BY LOWER(TRIM(email))
HAVING COUNT(*) > 1;
```

These queries illustrate SQL engines supporting these functions; aggregate syntax may require engine-specific adjustments. Collision results must be analyzed per business policy. You cannot safely create a unique index until collisions are resolved.

### 7.2. Expanding the Schema

Add the column as nullable first so the older application continues working:

```sql
ALTER TABLE customer
ADD COLUMN email_normalized VARCHAR(320);
```

Do not enforce `NOT NULL` or unique constraints right away before legacy rows are backfilled and verified. The initial migration only expands the schema without breaking old code.

### 7.3. Batch Backfilling Data

For small tables in controlled tests, a single update statement may suffice. For large tables, process in batches to bound transaction duration, locks, and WAL/log volume.

PostgreSQL example using primary key `id` with a max batch size of 1,000 rows:

```sql
WITH batch AS (
    SELECT id
    FROM customer
    WHERE email_normalized IS NULL
      AND email IS NOT NULL
      AND BTRIM(email) <> ''
    ORDER BY id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
UPDATE customer c
SET email_normalized = LOWER(BTRIM(c.email))
FROM batch
WHERE c.id = batch.id;
```

The backfill worker loops until zero qualifying rows remain. This syntax is PostgreSQL-specific; other engines need corresponding batching patterns. `SKIP LOCKED` helps when multiple workers share a table, though progress tracking is required to ensure every row is eventually processed.

Backfills must be resumable after interruption. Selecting unprocessed rows deterministically and performing deterministic assignments enables safe re-runs here. If transformations carry side effects or time dependencies, persist checkpoints and design explicit idempotency.

### 7.4. Handling Missing Values and Collisions

After backfilling, check for unconverted rows:

```sql
SELECT COUNT(*) AS missing_normalized_email
FROM customer
WHERE email IS NOT NULL
  AND BTRIM(email) <> ''
  AND email_normalized IS NULL;
```

Next, check for collisions:

```sql
SELECT email_normalized, COUNT(*) AS duplicate_count
FROM customer
WHERE email_normalized IS NOT NULL
GROUP BY email_normalized
HAVING COUNT(*) > 1;
```

If collisions exist, the team must apply policy: merge accounts, update emails upon user verification, hold legacy records for manual resolution, or pause enforcing the unique constraint. Never silently delete one of the customers just to make the migration pass.

### 7.5. Creating the Unique Index and Switching the Application

Create the unique index only once data meets conditions. In PostgreSQL, `CREATE UNIQUE INDEX CONCURRENTLY` reduces write blocking compared to standard index creation on large tables, though it has specific limitations and cannot run inside a transaction block. The migration runner must support marking non-transactional migrations appropriately.

```sql
CREATE UNIQUE INDEX CONCURRENTLY ux_customer_email_normalized
ON customer (email_normalized);
```

Once the index is verified, the application can shift reads/writes to the new field as planned. If old application instances remain running, ensure writes from old instances do not leave unnormalized rows behind. Use a dual-write phase, compatibility triggers, or keep repeating the backfill until every old instance is replaced.

This example illustrates why migrations must be tested against both legacy data and rollout paths. Simply adding a column, backfilling once, and switching code can fail if older instances continue writing during deployment.

## 8. The Expand-and-Contract Strategy

For continuously available systems, breaking migrations can crash older application instances during rolling deployments. Expand-and-contract breaks changes into backward-compatible steps:

1. **Expand schema:** add new columns/tables/indexes in a way old application versions can ignore. Avoid dropping or renaming legacy fields immediately.
2. **Deploy compatibility code:** an intermediate application version reads both old and new structures, or dual-writes per explicit rules.
3. **Backfill:** convert historical data in checkpointed, re-runnable batches.
4. **Verify and switch reads:** validate new data, switch application reads to the new field, and monitor discrepancies.
5. **Stop legacy writes:** confirm all old instances/consumers are gone and no writers target the legacy schema.
6. **Contract schema:** only after a verification window, drop legacy columns/tables or temporary compatibility constraints.

During rollout, test the compatibility matrix:

| Application | Expanded Schema | Expectation |
|---|---|---|
| Old version | Before expand | Operates as baseline |
| Old version | After expand | Continues operating if changes are backward compatible |
| Intermediate version | After expand and during backfill | Reads/writes per transition rules |
| New version | After backfill | Uses new data and satisfies invariants |
| New version | After contract | No longer depends on legacy fields |

Dual-writes can drift if both fields are updated non-atomically or a write path is missed. Define an authoritative source of truth, partial-write handling, and reconciliation. Never switch reads to the new field until data is verified ready.

## 9. Testing Migrations Under Concurrent Writes

In production, the application continues serving requests while migrations or backfills run. Static-database tests alone miss this risk.

Design scenarios testing:

- A transaction updating a row while backfill tries to lock the same row.
- A new record inserted after batch backfill has already scanned past that ID range.
- Old application code writing data after the new schema has expanded.
- New application code reading the new field while some rows remain unbackfilled.
- A consumer processing messages under the old schema while a producer emits new payloads.

Verify consistency after concurrent operations finish. Use test barriers or explicit coordination to establish exact interleavings rather than sleeps. Log transactions, timestamps, lock waits, and final data states.

If a migration acquires table locks, identify the database engine's lock mode and duration. A migration that finishes quickly on a few hundred rows may cause significant downtime on large production tables. Test on representative volume and monitor lock duration, transaction duration, replication lag, and log volume where relevant.

## 10. Testing Performance and Operational Risks

Migrations on large datasets can fail due to runtime, locks, disk usage, or replication lag even when conversion logic is accurate.

Factors to measure:

- Completion time per migration and across the full upgrade path.
- Lock hold times and count of waiting or timed-out requests.
- Rows processed per batch and throughput.
- CPU, RAM, disk, temporary space, and WAL/transaction log growth.
- Replication lag or impact on read replicas.
- Failure rates and resumability after worker interruption.
- Time to build indexes, validate constraints, and run post-migration checks.

Volume tests should reflect production scale and distribution rather than randomly duplicating rows. If tables use indexes, partitions, foreign keys, or triggers, preserve those structures in the test environment.

### 10.1. Creating Indexes and Constraints on Large Tables

Building indexes or adding constraints can scan entire tables and hold locks. Database engines differ in online/concurrent DDL support: PostgreSQL `CREATE INDEX CONCURRENTLY` has specific constraints; MySQL/InnoDB online DDL capabilities vary by change type and version; SQL Server offers online options depending on edition and index type.

Never copy online DDL syntax from one engine to another. Verify against the exact production database version, migration tool transaction constraints, and fallback plan if an online operation fails mid-way.

### 10.2. Transactions and Long Migrations

Not all DDL is transactional across all databases. PostgreSQL supports transactions for many schema changes, though commands like concurrent index creation cannot run inside transaction blocks. Several MySQL DDL statements trigger implicit commits. Migration tools may wrap changesets in transactions by default, so configure special operations properly.

For long backfills, oversized transactions hold locks too long, bloat logs, and complicate recovery. Use batched commits, checkpoints, and resumability. Ensure every batch can re-run without duplicating or corrupting data.

## 11. Migration Failures, Retries, and Recovery

Migrations can fail when legacy data violates new constraints, disks fill up, locks time out, connections drop, or processes terminate. Determine exact database state before deciding to retry.

### 11.1. Assessing State After Failure

After a migration fails, inspect:

- What does migration history show—completed, failed, or a half-written entry?
- Which DDL/DML statements committed?
- Did automatic transaction rollback occur, or did operations commit partially?
- Are indexes/constraints in a valid state?
- Which checkpoint did the backfill reach?
- Is the application running against a partially migrated schema?

Never blindly re-run a failed migration. When the tool flags a migration as failed, follow supported repair/resume procedures. If a non-transactional migration created partial resources, inspect and reconcile that state before retrying.

### 11.2. Idempotency and Checkpoints

A backfill can safely re-run when:

- Unprocessed rows are identifiable via status or checkpoint.
- Transformations are deterministic and produce no duplicate side effects.
- Locks or conditions prevent corrupting double-updates.
- Processed and remaining row counts can be reconciled.

Do not force every schema migration to be "idempotent" by ignoring "object already exists" errors—that masks schema drift. Versioned migrations should be governed by history/checksums; once applied to shared environments, never edit existing migration files; instead create a new migration to fix errors.

### 11.3. Rollback vs. Roll-Forward

Application rollback and database rollback are separate tasks. Reverting application binaries does not automatically revert schema and data.

| Option | When Appropriate | Risks to Evaluate |
|---|---|---|
| Transaction rollback | Migration ran inside a transaction and hasn't committed | Engine/tool DDL transaction support may be incomplete |
| Downgrade migration | Pre-designed and tested reverse migration exists | Potential loss of new data or irreversible transformations |
| Roll-forward fix | Schema already changed; fix via a new migration | Application must remain compatible with intermediate state |
| Restore backup/PITR | Need to return to pre-change point in time | Loses writes after restore point unless replayed |

For destructive changes, roll-forward or backup restoration usually needs deeper evaluation than automated downgrades. Dropped columns or merged records cannot be restored by a reverse script alone. Before deploying, establish RPO/RTO, backups, point-in-time recovery, and handling of post-change writes during recovery.

## 12. Testing with Flyway or Liquibase

Migration tests must use the same tool and execution mechanism as pipelines and production. Never run only raw SQL manually if production runs via Flyway or Liquibase, as history tracking, checksums, transactions, and ordering may differ.

### 12.1. Flyway

Flyway typically tracks versioned migrations via filenames such as `V1__create_customer.sql` and `V2__add_email_normalized.sql`. Its history table records version, description, checksum, and execution status. Tests should verify:

- Migrations are discovered in the right locations and order.
- Versions and checksums record as expected.
- No unexpected pending migrations exist.
- `validate` detects checksum mismatches or inconsistent history.
- Upgrades from older schemas step through the right version sequence.

Never edit versioned migration files already applied in shared environments; altering checksums breaks validation. Create a new versioned migration for fixes or additional conversions.

### 12.2. Liquibase

Liquibase manages changes via changelogs and changesets identified by ID, author, path, and checksum. Tests should verify changesets apply accurately, `DATABASECHANGELOG` reflects expected state, and preconditions/failure behaviors work properly.

When using `preConditions`, test both passing and failing branches. `onFail`/`onError` settings must reflect policy: fail migration, mark ran, warn, or skip. Never use `MARK_RAN` merely to turn a pipeline green when the actual schema has not been verified.

### 12.3. Testing Migration History

Initialize a database from older migrations or restore a source-version snapshot, then run new migrations through the real runner. Verify the history table, checksums, ordering, and final schema. For fresh installs, run all migrations from scratch and compare the resulting schema against the upgrade path.

## 13. Verifying Equivalence Between Fresh Install and Upgrade

When a system supports both fresh installs and upgrades, both paths should converge to an equivalent schema and baseline data state.

Verification approach:

1. Create empty database A and run all migrations through the target version.
2. Create database B at the source version, load a legacy dataset, and execute the upgrade path.
3. Compare schema metadata: tables, columns, types, indexes, constraints, defaults, and sequences.
4. Compare reference data or seed data per rules.
5. Run the same contract/integration test suite against both databases.
6. Document expected business-data differences resulting from database B's transaction history.

Business data need not match across A and B since one started empty and one held history. What must align are structure, rules, reference data, and application behavior at the target version.

## 14. Automating Migration Tests in CI/CD

A pipeline can spin up ephemeral databases via Testcontainers or isolated database services and execute upgrade tests across multiple source versions.

Reference flow:

```mermaid
flowchart TD
    A[Checkout source and migration files] --> B[Resolve database engine/version]
    B --> C[Create source version database]
    C --> D[Load legacy dataset revision]
    D --> E[Record baseline invariants]
    E --> F[Run migration tool]
    F --> G{Upgrade succeeded?}
    G -- No --> H[Collect logs/history and fail setup]
    G -- Yes --> I[Validate schema and data invariants]
    I --> J[Run application smoke/regression]
    J --> K[Measure duration and lock/resource usage]
    K --> L[Publish report and evidence]
```

Pipelines should classify failure types clearly:

- **Migration setup failure:** failed to provision database or load source dataset.
- **Migration execution failure:** migration tool failed to complete.
- **Data validation failure:** migration finished yet data violates invariants.
- **Application regression failure:** application misbehaves against the new schema.
- **Performance threshold failure:** duration or resource consumption exceeded thresholds.

Clear classification tells the team whether the bug lies in infrastructure, migrations, data, or the application. Never lump everything into one generic test failure.

### 14.1. CI Matrix by Source Version

When supporting multiple source versions, define a job matrix:

| Job | Source Database | Dataset | Expected Result |
|---|---|---|---|
| Fresh install | Empty | Reference seed | Reaches target schema |
| Previous release | Schema vN-1 | Normal and boundary dataset | Upgrade succeeds |
| Oldest supported | Schema vN-k | Representative snapshot | Reaches target via supported path |
| Legacy unsupported | Out-of-range schema | Corresponding dataset | Rejected with clear guidance |
| Large volume | Selected source schema | Large synthetic volume | Meets duration/lock thresholds |

Not every job must run on every pull request. Run a fast subset on PRs and the full matrix on a schedule or pre-release, provided quality gates and coverage scopes are documented.

## 15. Evidence and Traceability

Every migration test run should link:

- Test Run ID and execution ID.
- Application build/source revision.
- Database engine, version, and image digest.
- Source schema version and target schema version.
- Migration tool/version, migration revision, and checksum.
- Dataset/snapshot revision and anonymization method.
- Pre-upgrade baseline counts/invariants.
- Migration duration, per-step status, and error logs.
- Post-upgrade schema/data validation results.
- Application, performance, and recovery test reports.

Never store passwords, credentialed connection strings, personal data, or sensitive payloads in reports. Use secret references or sanitized endpoints. Artifacts need access controls and retention periods matching dataset sensitivity.

## 16. Common Pitfalls and Prevention

| Pitfall | Consequence | How to Prevent |
|---|---|---|
| Testing only on empty databases | Misses nulls, duplicates, and historical anomalies | Use representative snapshots or synthetic datasets |
| Checking only that migrate exited 0 | Data may be misconverted | Verify schemas, invariants, relationships, and app behavior |
| Adding unique constraints before deduplicating | Migration fails or blocks writes | Profile collisions, remediate data, then enforce |
| Backfilling in one giant transaction | Long locks, log bloat, hard recovery | Batch, checkpoint, and measure performance |
| Assuming DDL is always transactional | Retries encounter half-applied schemas | Verify engine and migration tool characteristics |
| Editing already-applied migrations | Checksum mismatches and environment drift | Create a new migration to fix issues |
| Using unprotected production data | Sensitive data exposure | Anonymize, minimize, and restrict access |
| Dropping old columns while deploying new code | Old app errors during rolling deployment | Use expand-and-contract |
| Dual-writing without reconciliation | Fields silently drift out of sync | Define source of truth, atomicity, and reconciliation |
| Retrying migrations without inspecting state | Duplicate data or schema errors | Check history, checkpoints, and committed steps |
| Testing only downgrade scripts | Data loss during rollback | Maintain backups/PITR and roll-forward plans |
| Testing on far smaller volumes than production | Misses locks and execution timeouts | Use representative volumes/distributions and set thresholds |

## 17. Checklist for Testing Migrations on Legacy Data

**Scope and Data Sources**

- [ ] Identified source versions, target version, and supported upgrade paths.
- [ ] Distinguished fresh install from upgrades on existing databases.
- [ ] Dataset has a revision, origin, and proper anonymization/minimization.
- [ ] Dataset includes nulls, duplicates, boundaries, Unicode, history, and complex relationships where relevant.
- [ ] Source snapshot is restorable and baseline is recorded.

**Migration Execution**

- [ ] Uses exact migration tool, version, settings, and order used in production.
- [ ] Migration history/checksums/versions are verified.
- [ ] Backfills use batches/checkpoints and resume safely.
- [ ] Engine DDL, transaction, locking, and limits are evaluated.
- [ ] Concurrent writes and rolling deployment windows are tested.

**Post-Upgrade Verification**

- [ ] Schemas, indexes, constraints, defaults, and sequences match target state.
- [ ] Row counts and control totals align with conversion rules.
- [ ] Zero unexpected duplicates, orphans, or missing data.
- [ ] Converted values match mappings and business rules.
- [ ] Applications and consumers remain compatible with the upgraded schema.
- [ ] Fresh install and upgrade paths converge on equivalent schema states.

**Performance, Recovery, and Traceability**

- [ ] Measured duration, locks, disk/log growth, and replication lag where applicable.
- [ ] Tested failure/retry handling and partial migration states.
- [ ] Validated rollback, roll-forward, or restore/PITR plans.
- [ ] Recorded Test Run ID, source/target versions, dataset revision, and migration checksums.
- [ ] Reports and artifacts contain zero secrets or sensitive data.

Testing migrations against legacy data uncovers defects that emerge only after prolonged operation: non-standard data, duplicate records, complex history, large volumes, and interactions with running application versions. By verifying fresh installs, upgrade paths, data correctness, compatibility, and recovery, teams can ship database changes with clear evidence and full traceability in CI/CD.
