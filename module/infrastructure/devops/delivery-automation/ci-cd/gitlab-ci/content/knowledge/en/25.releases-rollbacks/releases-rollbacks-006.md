# Managing Application-Compatible Database Changes

This lesson belongs to the **Releases and Rollbacks** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches how to design GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate safe software delivery.

Applications and databases are often released at different moments. During a rolling deployment, old and new application versions can run simultaneously while instances are being updated. If a migration alters or drops a data structure too early, a still-running old instance may query a deleted column or write data in a format the new version does not expect—or vice versa. As a result, a seemingly simple application release can cause widespread errors and make rollback difficult.

Managing application-compatible database changes means designing migrations and release sequencing so that the currently running application version, the version about to be deployed, and any version that may need to be rolled back to can all work with the schema during the transition period. The key technique is **expand-contract**: expand the schema first, transition the application and data in steps, and only contract/remove old structures when no running version depends on them.

## 1. Why Must Schema Changes Be Both Backwards- and Forwards-Compatible?

A schema is the data structure the application relies on, including tables, columns, data types, constraints, indexes, views, procedures, and relationships between objects. When a schema changes, multiple application versions may access the database concurrently:

- **Old version:** still serving requests during a rollout or potentially restored if the new release fails.
- **New version:** beginning to read/write according to the new schema.
- **Background workers or consumers:** may run independently and be upgraded later than the web application.
- **Scheduled jobs:** may continue running on schedule with an older binary or configuration.

A safe migration must consider two directions of compatibility:

- **Backward compatibility:** the new schema still allows the old application version to keep working. For example, adding a nullable column does not break old queries that do not reference that column.
- **Forward compatibility:** the new application can operate while the new schema is only partially expanded or old data has not yet finished migrating. For instance, new code reads the new column when populated and falls back to the old column during backfill.

This can be checked more clearly using a version matrix:

| Application | Old Schema | Expanded Schema | Contracted Schema |
| --- | --- | --- | --- |
| Old version | Works | Must continue to work | Usually breaks if old structures were dropped |
| Compatible new version | Works only if code has fallback for old schema | Works during transition period | Works once code no longer references old structures |

The minimum goal of expand-contract is to keep the old version working on the expanded schema and the compatible new version working on the expanded schema. Do not deploy the contract step until the old version no longer needs to be rolled back to.

Not every change is automatically compatible. Dropping a column, renaming a column, making an incompatible data type change, immediately adding a mandatory constraint, or changing data semantics can break other versions. Therefore, migrations must be treated as part of release design, not just a SQL statement run before deploying.

## 2. The Expand-Contract Pattern

Expand-contract breaks a large change into small steps so the application and database can transition gradually. This pattern is especially useful when renaming columns, splitting tables, changing relational structures, or changing how data is represented.

```mermaid
flowchart TD
    A[Old schema and old application] --> B[Expand: add new structures]
    B --> C[Deploy code compatible with both old and new]
    C --> D[Backfill data in batches]
    D --> E[Switch reads/writes to new structures]
    E --> F[Observe and preserve rollback window]
    F --> G[Contract: drop old structures in a later release]
```

The phases:

1. **Expand:** add new columns, tables, indexes, or structures without breaking running code.
2. **Deploy compatibility code:** release application code that can work with both old and new structures.
3. **Backfill:** copy old data to the new structure in resumable batches.
4. **Switch:** shift primary reads/writes to the new structure and verify data.
5. **Contract:** after all old application instances are retired and the rollback window has passed, remove old structures in a separate migration.

Do not combine expand and contract into the same release if old instances may still be running or if application rollback capability is needed. Keeping old structures for a period makes application rollback safer.

## 3. Example: Renaming a Column Using Expand-Contract

Suppose the `customers` table currently has an `email_address` column. The team wants to rename it to `contact_email`. A direct rename can break the old application because old code still queries `email_address`.

A safe workflow consists of separate releases:

| Phase | Schema | Application |
| --- | --- | --- |
| Initial | Only `email_address` exists | Old version reads/writes `email_address` |
| Expand | Both `email_address` and `contact_email` exist | Old version continues running normally |
| Compatibility release | Both columns exist | New code writes in sync and reads with controlled fallback |
| Backfill | Both columns exist; data is copied incrementally | Job copies old data to `contact_email` |
| Switch | Both columns exist | New code reads/writes `contact_email` |
| Contract release | Only `contact_email` remains | Code has removed all references to `email_address` |

### Expand Step

Create a migration that only adds the new column, allowing `NULL` during the transition period:

```sql
ALTER TABLE customers
ADD COLUMN contact_email VARCHAR(320);
```

This is a SQL example for PostgreSQL. For large tables, check how your database acquires locks and how long DDL takes on your version. An `ALTER TABLE` statement may require a lock; test on a representative data copy and set `lock_timeout`/`statement_timeout` per operational policy.

### Compatibility Release Step

New code can read the new column when populated and fall back to the old column otherwise. During the transition, the application can write both columns so new data is not missing on either side.

Illustrative read query:

```sql
SELECT COALESCE(contact_email, email_address) AS email
FROM customers
WHERE id = :customer_id;
```

Example synchronized write:

```sql
UPDATE customers
SET email_address = :email,
    contact_email = :email
WHERE id = :customer_id;
```

Dual-writes must be designed carefully. Both writes must occur inside the same transaction when targeting the same database; if one side is a different system, use a reliable synchronization mechanism such as a transactional outbox or a queue with retries and reconciliation. Never allow the two columns to diverge without conflict-resolution rules.

During a rolling deployment, old instances may still write only `email_address`; dual-write added solely to new code does not automatically sync writes from old instances. Before running backfill and switching reads, ensure all old writers (including workers and scheduled jobs) are upgraded/stopped, or use a temporary sync mechanism like a database trigger to mirror changes from the old column to the new one. If using triggers, define a single authoritative sync direction and guard against recursive writes or overwriting newer data.

### Backfill Step

Older records still have only `email_address`. Run a backfill job in batches to copy data to the new column:

```sql
UPDATE customers
SET contact_email = email_address
WHERE id > :lower_id
  AND id <= :upper_id
  AND contact_email IS NULL;
```

The job iterates across ID ranges, commits each batch, and records a checkpoint. The `contact_email IS NULL` condition lets the statement be re-run without overwriting values already updated by the new application. This example must be adapted to your key types, data distribution, and actual business rules.

Run backfill in this way only after old writers are under control. If an old instance updates `email_address` after a batch has already migrated that record, `contact_email` can become stale even though it is no longer `NULL`. Use triggers/CDC to sync during that window, or wait until all old writers are drained before backfilling and reconciling.

After backfilling, reconcile record counts, missing values, and anomalous data before switching all reads to the new column.

### Switch and Contract Steps

Once data is migrated and verified, release code that reads/writes only `contact_email`. Keep `email_address` for at least one release window so you can roll back to the old code if needed. After confirming no code, worker, job, or report references the old column, drop it with a migration in a subsequent release:

```sql
ALTER TABLE customers
DROP COLUMN email_address;
```

A drop statement is a destructive change. Do not run the contract step in the same rollout as the first code release that switches to the new column if rolling back to a version reading the old column may still be required.

## 4. Classifying Database Changes by Risk Level

| Change | Compatibility Risk | Safer Deployment Approach |
| --- | --- | --- |
| Add nullable column | Typically low, if old queries are unaffected | Expand first, then deploy code using the column |
| Add new table | Typically low if existing tables are unaffected | Create table first, deploy code later |
| Add index | Can acquire locks or increase load during creation | Use online/concurrent mechanisms supported by the database and version |
| Add `NOT NULL` column | May fail on existing data or require table scan/lock | Add nullable, backfill, verify, then add constraint |
| Rename column | High because old and new code use different names | Expand new column, dual-write/backfill, switch, contract |
| Drop column/table | High and risks data loss | Contract only after no old consumers remain and recovery plan is ready |
| Change data type | Depends on castability, size, and semantics | Create new column, convert in batches, verify, then switch consumers |
| Change data meaning | High even if schema is unchanged | Version logic, convert data in a controlled manner, and reconcile business rules |

Adding columns or tables is generally less risky than dropping or renaming, but still requires checking locks, disk capacity, replication lag, and query impact. Even a few lines of SQL migration can cause downtime if it rewrites a large table or holds a lock for too long.

## 5. Managing Versioned Migrations

Migrations should be stored in the repository alongside application change history. Common tools include Flyway and Liquibase; frameworks or ORMs may also provide their own migration systems.

Example Flyway migration layout:

```text
src/main/resources/db/migration/
  V20261201_01__add_contact_email.sql
  V20261201_02__backfill_contact_email.sql
  V20261201_03__add_contact_email_index.sql
```

Example first migration file:

```sql
-- V20261201_01__add_contact_email.sql
ALTER TABLE customers
ADD COLUMN contact_email VARCHAR(320);
```

Migrations have a version and descriptive name, and the tool records executed migrations in a schema history table. When the pipeline runs again, the tool identifies which migrations have already been applied. Do not edit the contents of a migration that has already run in shared environments; create a new migration to fix or supplement it.

Liquibase uses changesets with IDs and authors; the same principle applies: track applied changes and avoid modifying already-executed changesets. Exact transaction, locking, and rollback behavior depends on the tool, database engine, and statement type.

### Migrations Must Be Safely Resumable

For large backfills or data migrations, design them so re-running does not corrupt data:

- Use update conditions to skip records that have already been converted.
- Process in batches and commit incrementally.
- Record checkpoints or derive progress from already-processed data.
- Be resumable after a job timeout or runner disconnect.
- Reconcile counts and values upon completion.
- Do not delete source data until new consumers are confirmed stable and the rollback window has ended.

Not every migration is idempotent by default. For example, running `ALTER TABLE ADD COLUMN` a second time can fail if the column already exists. Use the migration tool's versioning mechanism to prevent already-applied migrations from re-running; for backfill scripts, design statements and checkpoints for intentional resumption.

## 6. Backfilling Large Datasets Without Overloading the Database

Do not migrate millions of rows in a single long-running transaction if doing so holds long locks, swells WAL/transaction logs, increases replication lag, or degrades application queries.

A safe backfill workflow typically includes:

1. Estimate row counts, data size, and a sustainable processing rate.
2. Choose a stable pagination key, usually an ascending primary key or an appropriate cursor.
3. Split data into small batches and commit each batch.
4. Throttle speed and monitor CPU, I/O, locks, and replication lag.
5. Save checkpoints so the job can resume from the last position.
6. Handle records created during backfill via dual-writes, controlled triggers, or an additional reconciliation pass.
7. Verify data after completion.

Batch sizes should be benchmarked in a production-like environment. Batches that are too large can hold locks and cause load spikes; batches that are too small increase overhead and prolong runtime. You can tune batch size or add short sleeps between batches based on database load.

### Post-Backfill Reconciliation

Do not check only that the job exited with code `0`. Verify the actual data:

```sql
SELECT COUNT(*) AS missing_contact_email
FROM customers
WHERE email_address IS NOT NULL
  AND contact_email IS NULL;
```

You can compare row counts or batch hashes while checking normalization rules such as lowercase, trim, or format validation. If both columns can change concurrently, reconciliation must account for new updates occurring during backfill.

## 7. Sequencing Migrations and Deployments in a Release

For compatible changes, a pipeline typically follows this sequence:

1. Validate migrations and run tests against a temporary database.
2. Take a backup or confirm recovery points according to risk level.
3. Run the expand migration.
4. Deploy the application version compatible with both old and new schemas.
5. Monitor application errors, queries, data, and performance.
6. Run batched backfill if needed.
7. Shift traffic/feature flags to the new flow.
8. Retain the old schema through the rollback window.
9. Run the contract migration in a later release after confirming no old consumers remain.

With rolling deployments, the schema must support both the old and new apps while both versions coexist. If a migration is compatible only with new code, ensure all old instances are stopped before executing breaking changes; however, this usually reduces rollback options and may require downtime.

## 8. GitLab CI/CD Example Running Migrations Before Deployment

The example below assumes the project has a `./scripts/db-migrate.sh` script using Flyway or a configured tool to apply versioned migrations. The migration job runs only on the default branch; database credentials are stored in protected CI/CD variables.

```yaml
stages:
  - verify
  - migrate
  - deploy

validate_migrations:
  stage: verify
  image: eclipse-temurin:21-jdk
  script:
    - ./mvnw --batch-mode test
    - ./scripts/validate-migrations.sh

migrate_production:
  stage: migrate
  image: eclipse-temurin:21-jdk
  resource_group: production-database-migrations
  interruptible: false
  script:
    - ./scripts/db-migrate.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  environment:
    name: production-database

deploy_production:
  stage: deploy
  image: alpine:3.20
  resource_group: production
  script:
    - ./scripts/deploy-production.sh "$CI_COMMIT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

This flow guarantees the migrate stage finishes before the deploy stage via stage ordering. `resource_group` serializes migration jobs within the same project so two pipelines from the project do not run migrations concurrently. `interruptible: false` prevents cancelling the migration job mid-flight when a newer pipeline starts; the migration tool must still handle locking and transactions properly.

Run migrations in a dedicated pipeline orchestration job rather than having every application replica run DDL on startup. If multiple instances boot and attempt to apply migrations simultaneously, they can contend on locks, slow down readiness, or require overly broad database privileges for the runtime account. If architecture mandates startup migrations, use a reliable migration lock and ensure only one process executes changes at a time.

In production, you can require approval via a protected environment or manual job depending on release policy. Ensure variables containing database credentials are exposed only to protected refs/environments and that pipelines from forks or untrusted branches cannot run production migrations.

Note: `resource_group` coordinates only jobs within the scope of that GitLab project. If multiple projects or other systems can run migrations against the same database, add a database-level lock or centralized coordination mechanism, such as advisory locks or the migration tool's lock table.

## 9. Controlling Locks and Migration Duration

DDL migrations may require table or metadata locks. Impact depends on the database engine, version, table size, and statement type.

- Set lock timeouts and statement timeouts so migrations do not wait indefinitely or hold locks too long.
- Prefer online/concurrent index creation when supported by the database.
- Test migrations against a copy with near-production size and load.
- Monitor active transactions, lock waits, replication lag, and log volume.
- Avoid running heavy migrations simultaneously with batch jobs or peak traffic hours when possible.
- Separate DDL from large data backfills into distinct steps.

Do not assume every DDL statement can be rolled back inside a transaction. PostgreSQL supports transactional DDL for many statements, with exceptions such as `CREATE INDEX CONCURRENTLY`, which cannot run inside a transaction block. Some MySQL DDL statements cause implicit commits or exhibit different atomic behavior depending on version. Check your database and migration tool documentation before relying on transactional rollback.

## 10. Application Rollback and Database Rollback Are Two Different Things

When a new release causes errors, the team may want to revert to the previous application binary. This does not automatically mean reversing the database migration.

| Action | Goal | Safety Condition |
| --- | --- | --- |
| Application rollback | Re-run the previous binary/configuration version | Current schema remains compatible with the old application version |
| Migration rollback | Reverse schema/data changes | Tested down migration exists and does not lose new data that must be kept |
| Roll-forward | Release a new migration/code fix for the current state | Data state and safe remediation path are understood |
| Backup restore / PITR | Restore the database to a point before the incident | Valid backups, required logs, and tested restore procedures exist |

With expand-contract, rolling back the application usually just means running the old code again while the expanded schema stays in place. That is why contracting should be deferred. If an old column was already dropped or data was irreversibly transformed, rolling back the application may no longer be viable.

In many production systems, **roll-forward** is safer than attempting automatic down migrations. If data has already been written under the new schema, a down migration can lose information or fail to reconstruct the old data. Decide on the recovery strategy before executing destructive migrations.

## 11. Backups and Recovery Planning

Before high-risk database changes, verify:

- The latest backup completed and is accessible.
- Point-in-time recovery (PITR) is active if supported by the system.
- Recovery time objective (RTO) and recovery point objective (RPO) are acceptable.
- Sufficient capacity and permissions exist to restore into a recovery environment.
- The restore procedure has actually been tested, not just checked for backup file existence.
- A plan exists to halt writes or handle transactions created after the backup timestamp if recovery is needed.

Backups do not replace compatible migrations. They serve as a recovery layer when a change causes data loss or the database cannot be repaired via roll-forward. Restoring production can lose transactions generated after the recovery point, so evaluate business impact and coordinate with data owners.

## 12. Testing Migrations Before Production

Migrations should be tested against representative data, not merely checked for SQL syntax. A testing strategy can include:

1. Running migrations from the old schema on both an empty database and a populated database.
2. Verifying compatibility when the old application version accesses the expanded schema.
3. Testing the new version before and after backfill.
4. Testing re-running or resuming a backfill after an interruption.
5. Inspecting constraints, indexes, query plans, and lock durations.
6. Testing application rollback while the expanded schema remains in place.
7. Testing the database restore procedure on a clone if the change carries data-loss risk.

Test edge-case data as well: null values, duplicate records, oversized strings, malformed data, foreign keys, and concurrently updated records. A migration may succeed on small test data yet fail or cause downtime on large production datasets.

## 13. Common Errors and Remediation

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Old app errors after migration | Migration renamed/dropped a column or altered constraints too early | Use expand-contract and preserve old schema during transition |
| New deploy errors because new data is still null | Code assumed backfill had already completed | Use fallbacks, check data state, and switch only after reconciliation |
| Backfill slows down the database | Batch size too large or transactions too long | Reduce batch size, throttle, and monitor locks and replication lag |
| Re-running backfill corrupts data | Script is not idempotent or lacks checkpoints | Use update conditions, batch checkpoints, and reconciliation |
| Two pipelines run migrations simultaneously | Missing coordination or shared lock | Use `resource_group` within the project and locks at the database/migration tool level |
| Migration times out creating an index | DDL requires a lock or index build takes too long | Use online/concurrent options and test on representative data |
| Application rollback fails to run | Contract dropped structures needed by old code | Keep old structures through the rollback window; prefer roll-forward when reverting is impossible |
| Down migration loses data | Down migration assumed old state could be reconstructed | Do not auto-reverse data migrations; use tested backups/PITR or roll-forward |
| Migration job cancelled mid-flight | Job was interruptible or tool did not handle partial state | Set `interruptible: false`, proper transactions/locks, and a resume procedure |

## 14. Self-Check Scenarios

**Scenario 1:** The team wants to rename `email_address` to `contact_email` while the old version is still running. Why should they not simply run `ALTER TABLE ... RENAME COLUMN`?

**Answer:** Old code still queries `email_address`; a direct rename breaks the old code during rolling deployments and makes application rollback difficult. Instead, add the new column, release compatible code, backfill, switch reads/writes, and drop the old column in a later release.

**Scenario 2:** Backfilling millions of records in a single transaction increases lock contention and replication lag. How should this be improved?

**Answer:** Split the data into batches by a stable key, commit each batch, record checkpoints, throttle the rate, and monitor database load. The job must be able to resume after an interruption.

**Scenario 3:** After deploying new code, production encounters errors and the team wants to roll back the binary. What is the key condition for the database schema?

**Answer:** The current schema must still be compatible with the old binary. That is why old columns/tables are retained through the rollback window and contracted only after no old consumers remain.

**Scenario 4:** Two GitLab projects can run migrations on the same database. Is using `resource_group` in each project sufficient?

**Answer:** No. `resource_group` coordinates jobs within a single project's scope; each project would have its own separate resource group. A database-level lock or migration tool lock is needed to serialize across the shared database.

**Scenario 5:** A migration converted data into a new format and cannot accurately reconstruct the old format. Which recovery approach should be preferred if the release fails?

**Answer:** Do not automatically run a down migration if there is a risk of data loss. Evaluate rolling forward with a corrective migration; if data restoration is necessary, use tested backups/PITR and account for data written after the recovery point.

## Conclusion

Safe database changes require preserving compatibility between the schema and every application version that may coexist or be rolled back to. Expand-contract adds new structures first, deploys compatible code, backfills in batches, switches reads/writes, and removes old structures only in a later release. Versioned migrations, execution locks, testing on representative data, and backup/restore plans help reduce risk. When an application encounters an issue, rolling back the binary is safe only while the schema remains compatible; for irreversible data migrations, roll-forward or controlled restoration is usually more appropriate.
