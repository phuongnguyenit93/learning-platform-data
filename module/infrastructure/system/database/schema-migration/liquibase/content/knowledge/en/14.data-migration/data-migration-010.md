# Planning Recovery for Hard-to-Reverse Data Changes

## 1. Context: A Successful Migration Is Not Automatically Reversible

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners must master managing schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In the **Data Migration** chapter, a major challenge lies not in `update` or `delete` syntax, but in **what to do if a data change has already been applied yet the business outcome is wrong**.

A hard-to-reverse data change might be:

- Merging multiple legacy statuses into one new status: both `NEW` and `PENDING` become `OPEN`. From `OPEN`, you cannot deduce the original value.
- Normalizing or truncating data: stripping accents, shortening strings, rounding money, or converting time zones when source details are lost.
- Deduplicating rows, purging historical records, or moving data to a new structure and dropping the old column.
- Re-encrypting or hashing data with a new algorithm where original values cannot be inverted without preserving originals.
- Updating a large dataset with flawed business mappings; the changes have already propagated to caches, reports, CDC, or external systems.

Liquibase can execute SQL, track changesets in `DATABASECHANGELOG`, and support corresponding rollback hooks. However, **the history table does not store full pre-change data**. A changeset marked successful does not guarantee original values can be recovered.

Lesson goals:

1. Classify the reversibility level of a data migration.
2. Design a recovery plan **before** running the change, rather than scrambling to write rollback SQL after an incident.
3. Distinguish transaction rollback, Liquibase rollback, forward-fix, backup restore, and point-in-time recovery (PITR).
4. Persist pre-change data keyed by reliable identifiers with reconcilability and access controls.
5. Build changesets with preconditions, verification steps, checkpoints, and clearly scoped restorative SQL.
6. Coordinate migrations across dev/test/staging/production and CI/CD with halt criteria, approvals, and recovery drills.
7. Decide how to handle changes that have already committed, while the app keeps writing and downstream consumers have already ingested results.

**Principle:** A solid recovery plan answers "which data is restored, from which source, to what state, within what time, and with what maximum loss?"—not just "does a `rollback` block exist?"

## 2. Identifying Hard-to-Reverse Changes

### 2.1. Dimensions of Reversibility

Never label a migration simply as "rollbackable / not rollbackable." Evaluate at least four dimensions:

| Dimension | Question to Answer | Risk Example |
|---|---|---|
| **Data information** | Can the exact prior value be deduced from the post-change value? | Merging `NEW` and `PENDING` into `OPEN` |
| **Structure** | Can the old schema be recreated without losing columns, constraints, indexes, and relations? | Dropping a column holding unsaved values |
| **Timing** | Can migration edits be separated from subsequent application writes? | Restoring a 10:00 copy overwrites orders created at 10:05 |
| **External side effects** | Did the change emit events, emails, invoices, caches, or reports outside the database? | Events already dispatched to accounting |

For example, `UPDATE ... SET status = 'OPEN' WHERE status IN ('NEW','PENDING')` can run inside a transaction and roll back before commit. After commit, unless `(order_id, status_before)` was saved, restorative SQL cannot know whether each row should return to `NEW` or `PENDING`.

### 2.2. Risk Classification Matrix

| Change Type | Reversibility | Options to Consider |
|---|---|---|
| Add column and backfill without dropping source | Usually easier while source data stays intact | Revert app version, verify, stop using new column |
| One-to-one status rename while keeping source | Invertible if mapping is truly bijective | Tested inverse SQL, check concurrent updates |
| Merge multiple values into one | Not reversible from result alone | Save prior values by key; selective restoration |
| Delete/truncate data | Cannot recover from remaining rows | Backups, valid archives, PITR, or another authoritative source |
| Anonymize/hash without keeping originals | Usually forbidden or impossible to reverse | Redesign business workflow to accept non-recovery; enforce security |
| Data emitted downstream | Database reversal alone is insufficient | Compensating events, cross-system reconciliation, business workflow |

**Note on personal data:** never copy sensitive data solely to "make undo easy." When business or legal policy mandates permanent deletion, keeping an extra copy outside retention rules can violate compliance. When storing originals is prohibited, recovery must rely on algorithm correctness, pre-change testing, and forward-fix rather than reconstructing deleted information.

## 3. Five Recovery Mechanisms and Their Scopes

These approaches **do not substitute for one another**.

### 3.1. DBMS Transaction Rollback

When SQL is uncommitted and the DBMS supports transactions for those operations, the application or executor can issue `ROLLBACK` for the active transaction. Liquibase generally attempts to run a changeset inside a transaction when the change type and DBMS allow; `runInTransaction` affects this behavior.

Transaction rollback applies strictly to **uncommitted changes inside an eligible transaction**. It cannot recall events sent to external services, cannot undo committed changes, and does not guarantee DDL reversal across every DBMS.

### 3.2. Liquibase Rollback

Liquibase rollback commands rely on changeset history and built-in inverse generators or explicit `rollback` blocks. They run SQL to move the database back to an earlier migration point per designed policy.

However:

- A `rollback` block for an `UPDATE` does not automatically know each row's old value.
- Liquibase does not store row snapshots per changeset in `DATABASECHANGELOG`.
- Rolling back an executed changeset does not rewind time for the whole database.
- Rolling back a create/drop object changeset can destroy newly written data or fail to restore deleted data.
- Even when targeting by tag, count, or timestamp, lost prior values require an independent recovery source.

**Conclusion:** Liquibase rollback is **executing predefined inverse changes**, not an automated backup-restore system.

### 3.3. Compensating Migration or Forward-Fix

If reverting to the old schema/data causes massive disruption, author a **new changeset** to correct data under approved rules. For instance, after a faulty status mapping, restore affected rows using valid audits, or fix unapplied mappings.

Pros: keeps history linear, is easy to review in CI/CD, and works after the app has moved to the new schema. Cons: requires knowing the exact target state, can take time to reconcile, and may require fixing downstream systems too.

### 3.4. Restore from Backup/Snapshot

Backups or snapshots can restore large datasets and objects to a point in time. Verify:

- Whether the backup is transactionally consistent at capture time.
- Whether the copy actually contains the needed data and remains within retention.
- Whether the restore target has compatible drivers, extensions, schemas, and permissions.
- Whether a full database restore would wipe out valid writes occurring after the backup timestamp.
- Whether you can restore into a **temporary/isolated database** to extract only needed rows/columns instead of overwriting production.

An untested backup is **a theoretical claim**, not evidence of meeting recovery objectives.

### 3.5. Point-in-Time Recovery (PITR)

PITR combines base backups with transaction logs per DBMS capabilities to recover a database to a specific target timestamp. It is invaluable when recovering state right before a destructive migration.

However, PITR restores **the entire database state at a timestamp** without distinguishing faulty migration edits from valid business writes. Restoring production directly to pre-migration time erases transactions committed afterward. A safer approach in many incidents is **restoring into an isolated environment, extracting needed values, and executing a controlled merge/reconciliation**, after verifying consistency and access controls.

### 3.6. Comparison of Options

| Mechanism | Best When | Key Limitations |
|---|---|---|
| Transaction rollback | Error caught pre-commit, DBMS supports it | Does not apply to committed data or external systems |
| Liquibase rollback | Complete inverse logic exists, clear scope | Does not automatically preserve old row values |
| Compensating changeset | Authoritative reconciliation data exists, system stayed live | Must avoid overwriting valid newer state |
| Backup restore | Full copy available, need object/data restoration | Risks losing recent writes and causes downtime |
| PITR to temp DB + merge | Need exact pre-incident values | Requires log infrastructure, timestamp alignment, and reconciliation tools |

## 4. Start with RPO, RTO, and Data Consistency Points

A recovery runbook must quantify acceptable loss:

- **RPO (Recovery Point Objective):** how far back data can be recovered relative to an incident; typically expressed as maximum acceptable data loss in time.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore the service or critical business capability.
- **Recovery scope:** which tables/rows/tenants/transaction groups need fixing; restore whole schema or specific values only?
- **Consistency point:** the cutoff where snapshots are taken or writes pause so partially modified records are not captured mid-flight.

Illustrative example: if a service requires an RPO under 5 minutes and an RTO under 60 minutes, a daily CSV export **does not meet RPO**. If restoring and reconciling takes three hours, **it misses RTO** even with complete backups. Rehearse at production-like scale and data volume.

Recovery also defines **business acceptance thresholds**: maximum tolerable error count, reconciliation rate, financial integrity, critical user flows that must be up, stakeholder notifications, and handling of already-emitted events.

### 4.1. Pre-Migration Decision Questions

1. Can overwritten/deleted data be reconstructed accurately from remaining data?
2. Is there an independent source of truth with verified accessibility?
3. Will the application continue modifying the data after the migration?
4. If rolling back an hour later, how will valid writes during that hour be preserved?
5. Is full restore or selective recovery more appropriate?
6. How must downstream events/caches/reports be compensated?
7. Who holds authority to halt traffic, trigger restores, and sign off on recovered data?

## 5. Running Example: Merging Order Statuses and Losing Original Values

Suppose a PostgreSQL database has table `app.orders`:

| order_id | status |
|---:|---|
| 101 | NEW |
| 102 | PENDING |
| 103 | PAID |
| 104 | NEW |

New rule: orders in `NEW` or `PENDING` transition to `OPEN`. After execution:

| order_id | status |
|---:|---|
| 101 | OPEN |
| 102 | OPEN |
| 103 | PAID |
| 104 | OPEN |

Given only the updated table, you cannot deduce that `101` and `104` were originally `NEW` while `102` was `PENDING`. You cannot write a simple `UPDATE ... WHERE status = 'OPEN'` to restore every original status accurately.

This is a realistic case for designing a **migration that captures pre-change data before modifying it**.

### 5.1. Assumptions for This Example

The examples below target **PostgreSQL** specifically and assume:

- Schema `app` and table `orders(order_id bigint primary key, status varchar(24))` exist.
- `status` holds standardized domain values; this example touches only `NEW` and `PENDING`, leaving other statuses untouched.
- During **snapshot → update → reconcile**, writes to `orders.status` for target rows are paused or synchronized consistently.
- No unexpected triggers, rules, or sync jobs mutate status during this window.
- Independent backups, access controls, and retention policies for temporary storage are in place.

An in-database copy supports **selective recovery**; it never replaces independent backups/PITR if the entire database fails.

## 6. Changelog Design: Capture Original Values Before Updating

Split into **two changesets** with distinct responsibilities: one captures old state; one transforms data. Retain the staging/archive table until the observation window ends and cleanup criteria pass—**never drop it immediately after updating**.

### 6.1. Changeset 1: Capture Data Keyed by Primary Key

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01-capture-order-status
      author: data-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
        - columnExists:
            schemaName: app
            tableName: orders
            columnName: status
        - not:
            - tableExists:
                schemaName: app
                tableName: order_status_before_20261119
      changes:
        - createTable:
            schemaName: app
            tableName: order_status_before_20261119
            columns:
              - column:
                  name: order_id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: status_before
                  type: varchar(24)
                  constraints:
                    nullable: false
        - sql:
            sql: >
              INSERT INTO app.order_status_before_20261119
                (order_id, status_before)
              SELECT order_id, status
              FROM app.orders
              WHERE status IN ('NEW', 'PENDING')
```

Key design choices here:

- The snapshot table uses primary key `order_id` to bind every prior value to its exact order.
- The snapshot table name embeds the migration wave identifier to avoid colliding with another migration.
- `not: tableExists` halts if the snapshot table already exists rather than overwriting it.
- `INSERT ... SELECT` captures **the exact target record set** at execution time.
- The changeset omits `runAlways` and `runOnChange`: this is a point-in-time deployment snapshot that must never refresh automatically on future deploys.

**Limitation:** if the application keeps mutating status during or after capture, the archive can drift from actual state needing restoration. Under strict consistency requirements, apply write locks, snapshot transactions, versioning, CDC, or appropriate DBMS protections. Never rely solely on `INSERT ... SELECT` to claim data immutability.

### 6.2. Changeset 2: Verify Snapshot Then Update

The block below continues inside the same `databaseChangeLog` list as the prior example:

```yaml
  - changeSet:
      id: 20261119-02-merge-order-status
      author: data-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: order_status_before_20261119
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM app.orders AS o
              WHERE o.status IN ('NEW', 'PENDING')
                AND NOT EXISTS (
                  SELECT 1
                  FROM app.order_status_before_20261119 AS b
                  WHERE b.order_id = o.order_id
                )
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM app.order_status_before_20261119 AS b
              LEFT JOIN app.orders AS o ON o.order_id = b.order_id
              WHERE o.order_id IS NULL
                 OR o.status IS DISTINCT FROM b.status_before
      changes:
        - sql:
            sql: >
              UPDATE app.orders
              SET status = 'OPEN'
              WHERE status IN ('NEW', 'PENDING')
      rollback:
        - sql:
            sql: >
              UPDATE app.orders AS o
              SET status = b.status_before
              FROM app.order_status_before_20261119 AS b
              WHERE o.order_id = b.order_id
                AND o.status = 'OPEN'
```

**Read the rollback condition carefully:** the statement above is appropriate only inside a controlled recovery window, **before applications/workers resume updating statuses**, and after verifying snapshot completeness. `o.status = 'OPEN'` cannot distinguish a row set to `OPEN` by the migration from a row legitimately transitioned back to `OPEN` by business logic afterward. If post-migration writes happened, this rollback can **overwrite valid data**.

Therefore, **never run this rollback on a live write-receiving production database** without pausing writes and performing extra reconciliation. If traffic continued, prefer selective restoration or a compensating changeset driven by events/audits and row versions rather than invoking this inverse SQL directly.

### 6.3. Why Preconditions Alone Are Insufficient

The two `sqlCheck` rules only confirm that:

1. Every row currently in `NEW` or `PENDING` has a corresponding snapshot entry by `order_id`.
2. Archived rows still exist and still hold `status_before` at check time.

They **do not guarantee**:

- That table contents stayed unchanged between check time and `UPDATE` execution (race conditions).
- That no other app writes statuses after the migration commits.
- That no triggers, CDC, or external systems emit side effects.
- That full backups are restorable or objects weren't altered outside Liquibase.
- That the snapshot table wasn't touched by DBAs or out-of-band jobs.

For stronger guarantees, combine write access controls, proper transaction isolation/locking, monitoring, and execution-time checks. Without a write freeze, design an incremental sync/recovery plan that separates migration edits from valid app writes.

### 6.4. Why Not Automatically Drop the Snapshot Table on Rollback?

An original-values table is a **recovery asset**. If changeset 2's rollback is used to restore data, the snapshot table must remain intact until restoration and reconciliation finish. Immediately rolling back changeset 1 and dropping the snapshot table destroys your only recovery source.

Notice changeset 1 **declares no automatic rollback**. This forces the team to govern archive retention/deletion separately rather than assuming Liquibase can blindly roll back every changeset in the chain. Note that tag/count rollbacks can fail when encountering a non-rollbackable changeset; test this behavior before relying on it in a runbook.

Dropping the snapshot table should be **a later decision/changeset** after the approved retention period, paired with verifying independent backups, access permissions, and retention limits.

## 7. Pre- and Post-Update Data Verification Workflow

Run against the **exact target database** with confirmed schema version and dataset. Log verification counts, while keeping secrets and personal identifiers out of public logs.

### 7.1. Pre-Run Checks

PostgreSQL example:

```sql
-- Scope of rows expected to be migrated
SELECT status, COUNT(*) AS row_count
FROM app.orders
WHERE status IN ('NEW', 'PENDING')
GROUP BY status
ORDER BY status;

-- Check total rows and unexpected NULL values
SELECT COUNT(*) AS all_orders,
       COUNT(*) FILTER (WHERE status IS NULL) AS null_status_count
FROM app.orders;
```

Record: expected row counts, status distribution, check timestamp, database/schema name, changelog commit, and migration wave ID. Pre-run numbers are a point-in-time **baseline**; if the database keeps accepting writes, re-verify immediately before applying.

### 7.2. After Snapshot Changeset

```sql
SELECT status_before, COUNT(*) AS row_count
FROM app.order_status_before_20261119
GROUP BY status_before
ORDER BY status_before;

SELECT COUNT(*) AS archived_rows
FROM app.order_status_before_20261119;

SELECT COUNT(*) AS missing_or_changed
FROM app.order_status_before_20261119 AS b
LEFT JOIN app.orders AS o ON o.order_id = b.order_id
WHERE o.order_id IS NULL
   OR o.status IS DISTINCT FROM b.status_before;
```

Before running the update step and assuming paused writes, archived counts must match the target scope, and `missing_or_changed` must equal 0. Verify **both keys and values**, not just total row counts: two mismatched sets can share identical totals.

### 7.3. After Update Changeset

```sql
-- Zero rows remain in the two source statuses within example scope
SELECT COUNT(*) AS old_status_rows
FROM app.orders
WHERE status IN ('NEW', 'PENDING');

-- Every snapshotted row must now hold OPEN
SELECT COUNT(*) AS not_open_from_archive
FROM app.order_status_before_20261119 AS b
LEFT JOIN app.orders AS o ON o.order_id = b.order_id
WHERE o.order_id IS NULL
   OR o.status IS DISTINCT FROM 'OPEN';
```

Without concurrent writes, both counts should be 0. In a live write-receiving production system, counts may shift due to valid activity; check by batch ID, audit/version, timestamp, or sync design. Never truncate the archive table just because these queries returned 0 once.

### 7.4. Check Liquibase History

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
WHERE ID IN (
  '20261119-01-capture-order-status',
  '20261119-02-merge-order-status'
)
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

`DATABASECHANGELOG` shows changeset identity and execution outcomes, yet **does not store prior states** and never replaces data reconciliation queries. History table and schema names may differ if customized.

## 8. Transaction Control and Partial-Application Scenarios

A multi-statement changeset runs under Liquibase's transaction strategy per DBMS and `runInTransaction`. However, **never assume every migration is atomic**:

- Some DBMSs implicitly commit DDL statements.
- Certain SQL statements or external calls cannot participate in transactions.
- A change with `runInTransaction: false` can apply partially and then fail.
- An error after DBMS commit yet before history update leaves schema/data ahead of `DATABASECHANGELOG`.
- Rolling back a changeset after new writes arrived can create fresh inconsistencies.

With archive + update split across **two changesets**, even if each changeset is atomic, **the pair is not one atomic transaction**. You can land in a state where the snapshot committed while the update hasn't run. That is harmless if the runbook specifies how to resume; what matters is knowing the exact live state.

### 8.1. Mid-Flight State Matrix

| Observed State | What Is Known | Priority Action |
|---|---|---|
| No snapshot, no update | No archive data created | Halt and fix preflight failure |
| Snapshot complete, update not started | Prior copy exists, primary data untouched | Verify snapshot and write state before continuing |
| Update failed pre-commit, transaction rolled back | DB may have reverted uncommitted work | Reconcile actual rows; never trust error text alone |
| Update partially applied | Some rows changed, some unchanged | Freeze writes, measure blast radius, prepare selective recovery |
| Update succeeded, no subsequent app writes | Cleaner reversal window available | Verify and consider tested rollback |
| Update succeeded, app kept writing | New writes interleaved with migration state | Reconcile via version/audit, forward-fix, or temp DB restore |
| Downstream already consumed data | Effects exist outside the database | Design compensating events, cross-system reconciliation, business handling |

### 8.2. Never Mask Errors by Altering History

When errors occur, never delete `DATABASECHANGELOG` rows, run `clearCheckSums` to "fix" data, or use `MARK_RAN` to skip broken steps. Those manipulate changelog metadata—**they never recover lost data**.

Before retrying:

1. Inspect which changesets are recorded.
2. Inspect actual database objects and modified rows.
3. Check open transactions, commits, and active locks.
4. Compare against snapshots/backups and baseline counts.
5. Retry only when SQL and preconditions are proven safe in the current state.

For non-idempotent data migrations, re-running SQL can double-count balances, insert duplicate records, or corrupt state. Never use `runAlways: true` as a generic retry mechanism.

## 9. Recovery When the Application Has Resumed Writing

This is the hardest scenario. A row holding `OPEN` post-migration may have undergone multiple valid business transitions afterward. Running a blind "inverse" SQL statement wipes out post-migration changes.

### 9.1. Distinguishing Migration Edits from Subsequent Writes

Consider mechanisms such as:

- **Row versioning / optimistic locking:** record row version or mutation marker at migration time; revert only if the version still matches.
- **Audit logs or CDC:** trace event sequences by key to separate migration updates from business updates.
- **Batch IDs or migration markers:** tag batch identity in a control table where architecture permits.
- **Pre-update key sets:** restore strictly rows belonging to the batch instead of scanning the entire table.
- **Independent reconciliation:** compare against authoritative sources before overwriting.

Note that an `updated_at` timestamp is not always sufficient proof if precision, time zones, triggers, or concurrent processes are not strictly governed.

### 9.2. When to Choose a Forward-Fix

For example, if the app already creates brand-new orders directly in `OPEN`, you **cannot** revert all `OPEN` rows via one blanket SQL statement. A sounder workflow is:

1. Build the exact list of `order_id`s actually modified by the migration.
2. Read source data, snapshots, or audits to determine accurate target values.
3. Skip or manually remediate rows already modified by subsequent business actions.
4. Author a compensating changeset updating only rows with clear evidence.
5. Reconcile pre/post row counts, values, and downstream impacts.
6. Record root cause and remediation in operational history.

A compensating changeset must have a new ID, undergo review, and carry its own recovery plan; never edit SQL inside an already-applied changeset expecting Liquibase to "rewind" history.

### 9.3. Cross-System Data Impacts

If data flowed into search indexes, caches, data warehouses, or event streams, database recovery alone is incomplete. You may need to:

- Purge or rebuild caches and search indexes from corrected state.
- Publish compensating events with idempotency keys and consumption tracking.
- Re-run ETL pipelines from controlled watermarks.
- Reconcile reporting metrics and notify stakeholders if business rules require.

Never assume a SQL `ROLLBACK` recalls sent emails, reverses payments, or deletes events already processed by external systems.

## 10. Backup/PITR Recovery Architecture Without Row Snapshots

Sometimes a faulty migration runs without capturing prior values. If backups or PITR exist, a controlled workflow looks like:

```mermaid
flowchart TD
    A["Detect data error"] --> B["Isolate database, timestamp, changeset"]
    B --> C["Protect current data and pause related writes"]
    C --> D["Restore backup/PITR to isolated temp DB"]
    D --> E["Extract original data needed for recovery"]
    E --> F["Reconcile with new writes and current records"]
    F --> G{"Merge plan approved?"}
    G -- "No" --> H["Halt and investigate"]
    G -- "Yes" --> I["Apply selective fix / compensating changeset"]
    I --> J["Verify data, application, downstream"]
```

### 10.1. Why Prefer a Temporary Database?

Suppose a bad migration ran at 10:00 while customers kept placing orders until 10:30. Restoring all of production back to 09:59 wipes out 31 minutes of legitimate transactions. Restoring into a temporary database lets you extract `status_before` specifically for pre-existing orders without touching newly created orders.

Still, merging carries risks if schemas changed, IDs were reused, sensitive data is involved, or business logic updated statuses afterward. Restrict access to the temp DB, enforce encryption, ensure production apps never accidentally connect to it, enforce retention limits, and destroy the temp DB per policy once finished.

### 10.2. Test Restore Procedures Ahead of Time

A recovery drill should measure:

- Time to fetch required backups and transaction logs.
- Time to spin up the temp DB and verify DBMS/extensions and permissions.
- Consistency of the recovered timestamp.
- Time to extract and reconcile target data.
- Feasibility of applying compensating fixes and checking side effects.
- Total service restoration time versus RTO.
- Potential data loss versus committed RPO.

Unusable backups, missing log segments, or a runbook containing just "restore database" is an **operational blocker** ahead of high-risk destructive migrations.

## 11. Preconditions and Checkpoints in Liquibase

Preconditions verify structural or data assumptions before a changeset runs. They catch unsafe situations, yet **never replace backups, concurrency controls, or business approvals**.

Example halting if the snapshot table is missing or invalid:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-03-validate-archive
      author: data-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: order_status_before_20261119
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM app.order_status_before_20261119
              WHERE status_before NOT IN ('NEW', 'PENDING')
      changes:
        - sql:
            sql: >
              SELECT COUNT(*)
              FROM app.order_status_before_20261119
```

This illustrative validation changeset does not replace row-by-row reconciliation and is insufficient alone to certify production readiness. `sqlCheck` queries may use DBMS-specific SQL; verify permissions and evaluation behavior on your real version.

For strict safety assertions, `onFail: HALT` is usually far safer than skip policies. `MARK_RAN` can mark a changeset processed without executing it, making history harder to audit if misunderstood. Never use preconditions as a substitute for testing business mapping correctness.

### 11.1. What Makes a Good Checkpoint?

Every checkpoint should define:

1. A measurable objective (e.g., zero un-snapshotted target rows).
2. A repeatable verification query or automated test.
3. A pre-defined expected value.
4. Deviation thresholds and required actions on mismatch.
5. Recorded timestamp, artifact version, and environment.
6. Accountable owner or approval system.

On large datasets, verify by key ranges, tenants, or partitions instead of global row counts alone; identical totals can mask swapped or mismatched IDs. For financial data, verify monetary sums, transaction counts, and business invariants rather than just row counts.

## 12. Pre-Deployment Readiness: Data, Permissions, History, and Config

### 12.1. Environment Configuration

Before running `liquibase update`, confirm:

- URL, database, schema, and DBMS type match the target environment.
- Root changelog, `include`/`includeAll` paths, SQL resources, and commits/artifacts are version-pinned.
- Context/label filters cannot accidentally select test data in production.
- The migration account has least-privilege permissions sufficient to run and verify target objects.
- DBMS-specific SQL data transformations were tested on the exact engine type.
- Connection secrets come from secure runtime stores; never embed passwords in changelogs or logs.
- `DATABASECHANGELOG` and `DATABASECHANGELOGLOCK` show no unresolved anomalies.

### 12.2. Previewing SQL and Pending Changesets

A common CLI workflow (with secure connection properties configured):

```bash
liquibase --changelog-file=db/changelog.yaml validate
liquibase --changelog-file=db/changelog.yaml status --verbose
liquibase --changelog-file=db/changelog.yaml update-sql
```

Command names and options vary slightly by Liquibase version. These commands validate changelog syntax, list pending changesets, and print planned SQL; they do not prove SQL will succeed on live changing data. Review rollback and data recovery procedures separately.

**Warning:** `update-sql` cannot measure lock durations, trigger effects, live data outcomes, snapshot restorability, or external system consistency. Staging rehearsals with representative data are required to estimate runtime and transactional behavior.

### 12.3. Verify Backups

Do not merely ask "are backups enabled?" Document explicitly:

| Attribute | Evidence |
|---|---|
| Which backup/snapshot? | ID, timestamp, origin, scope |
| Contains all tables and original data? | Test restore, sample checks/reconciliation |
| Is PITR available? | Recoverable log window, retention, and restore duration |
| Who holds access? | Authorized service identities/teams |
| Where to restore? | Isolated temp database/cluster with sufficient resources |
| Are recent writes lost? | Post-backup merge/reconciliation plan |
| Meets RTO/RPO? | Drill results with measured timing and data delta |

## 13. Incident Response Runbook for Faulty Migrations

Write the runbook **before** release with clearly assigned roles. Recommended structure:

### 13.1. Detection and Halt Decision

**Trigger signals:**

- Updated row count exceeds approved scope.
- Business invariants break (e.g., monetary totals or per-status order counts mismatch).
- API error rates spike post-migration.
- Preconditions or data reconciliation queries return unexpected results.
- Pipeline or Liquibase reports transaction/SQL/lock errors.
- Downstream systems report inconsistent data.

**Immediate actions:**

1. Pause the pipeline; never blindly re-run failed changesets.
2. Determine whether the DBMS still holds an open transaction or already committed.
3. Halt or throttle writes to affected datasets as permitted by SLAs and operational safety.
4. Preserve logs, changelog versions, and forensic evidence without leaking secrets.
5. Designate an incident commander and accountable data/DBMS/app owners.

### 13.2. Scope Diagnosis

Collect:

- ID, author, filename, checksum, and execution status in `DATABASECHANGELOG`.
- Timestamps, transaction details, and actual affected row counts.
- Affected IDs/tenants/partitions.
- Available row snapshots, backups, or PITR points.
- Valid post-migration writes and downstream impacts.
- Remaining RTO/RPO budget and business recovery criteria.

Never assume a recorded `EXECTYPE` guarantees every row is valid. Inspect actual data; conversely, an unrecorded changeset may still have left partial edits if execution was non-atomic.

### 13.3. Selecting the Recovery Branch

```mermaid
flowchart TD
    A["Detect faulty migration"] --> B{"Transaction uncommitted and rollbackable?"}
    B -- "Yes" --> C["Rollback transaction, verify"]
    B -- "No" --> D{"Accurate snapshot exists and no new related writes?"}
    D -- "Yes" --> E["Controlled rollback / restorative SQL"]
    D -- "No" --> F{"Reliable backup/PITR or audit available?"}
    F -- "Yes" --> G["Restore to temp DB, reconcile, merge/forward-fix"]
    F -- "No" --> H["Quarantine, forward-fix, and manual business remediation"]
    C --> I["Verify data + application + downstream"]
    E --> I
    G --> I
    H --> I
```

This is a decision guide, not an automated script. Branches may need combining or deferring to protect data. When exact recovery is impossible, document the loss and obtain business sign-off rather than fabricating "estimated" values disguised as original data.

### 13.4. Reconcile Before Re-Enabling Writes

Resume normal writes only with evidence that:

- Affected rows were remediated per approved plan.
- Business invariants and relational integrity are restored.
- Running app versions match current schema and data state.
- Caches/CDC/events/ETLs have been corrected within scope.
- Zero anomalous transactions, locks, or migration jobs remain.
- Monitoring and alerts are active to detect regressions.

Log exact write-resumption timestamps, decisions, and approvers; never treat "one SQL fix finished" as incident closure while downstream consumers still hold bad data.

## 14. Organizing CI/CD and Spring Boot to Reduce Recovery Likelihood

### 14.1. Phased Rollouts

For large data migrations, separate phases:

1. **Expand:** add new columns/tables without deleting sources.
2. **Capture:** back up or audit datasets slated for modification.
3. **Backfill/Migrate:** apply checkpointed transformations, batched as needed.
4. **Verify:** reconcile rows, values, invariants, and performance.
5. **Switch:** cut application reads/writes to new structures while keeping needed compatibility.
6. **Observe:** monitor long enough to catch infrequent batch workers/reports.
7. **Contract:** drop legacy data/structures only once recovery windows close or reliable recovery sources exist.

This does not make every migration reversible, yet it extends the recovery window and shrinks how much must be undone at once.

### 14.2. Managing Migration Triggers and Frequency

When Spring Boot runs Liquibase at startup, multiple replicas can attempt migrations in the same release. `DATABASECHANGELOGLOCK` serializes Liquibase runners, yet does not replace a data rollout strategy or bound retry blast radii.

For destructive/irreversible data migrations, a **dedicated CI/CD Liquibase job** helps teams:

- Separate migration DDL/DML privileges from runtime app credentials.
- Preview SQL and changes against the real target database before app rollout.
- Enforce manual business approval gates.
- Coordinate write freezes, snapshots, backups, checkpoints, and monitoring.
- Avoid individual replicas triggering migrations unpredictably.

Choosing between a standalone job and embedded startup execution depends on architecture; ensure a single authority owns migration sequencing and all running app versions remain schema-compatible at cutover.

### 14.3. Automated Halt Conditions

The pipeline should block `update` if:

- Backups/PITR are unverified within required time windows.
- Preflight detects excessive affected row counts or missing source data.
- Changelog/SQL files/commits differ from reviewed artifacts.
- Production approval for destructive changes is missing.
- Unexplained schema drift or checksum mismatches exist.
- Another migration job is active or data is not in a safe state.
- No clear recovery owner or runbook is defined.

A passing `validate` checks Liquibase structural rules only; it is **insufficient** to prove reversibility or business safety of SQL statements.

## 15. Risks in Batching and Re-Running Large Datasets

On multi-million-row tables, a single full-table `UPDATE` holds long locks, bloats transaction logs, and strains replication. Batched backfilling helps, provided checkpointing and resumability are managed.

A batch design should define:

- Immutable batch IDs and key boundaries (e.g., `order_id` from A to B).
- Tracked `PENDING` / `RUNNING` / `COMPLETED` / `FAILED` states with verification timestamps.
- Expected, processed, and discrepant row counts.
- Pre-change snapshots/audits captured **before** mutating each batch.
- Safe idempotency when re-running a batch.
- Plans to halt at batch boundaries and recover only failed batches.
- Transaction size and pacing limits protecting application SLAs.

If batch A committed and batch B failed, do not wipe out the whole database over one failed batch when selective recovery preserves newer transactions and meets business goals. Conversely, if changes span tightly coupled tables, per-batch recovery can break cross-table invariants; set transaction boundaries around invariants.

### 15.1. Do Not Confuse Idempotency with Reversibility

A statement can be idempotent yet irreversible:

```sql
-- Re-running repeatedly yields the same OPEN value,
-- yet cannot recover which rows were originally NEW vs. PENDING.
UPDATE app.orders
SET status = 'OPEN'
WHERE status IN ('NEW', 'PENDING');
```

Conversely, a statement may have a mathematical inverse yet be unsafe to retry under concurrent writes or external side effects. Evaluate **safe retries**, **original-value recovery**, **transaction consistency**, and **business compatibility** separately.

## 16. Common Recovery Planning Mistakes

| Symptom or Mistake | Hidden Underlying Issue | Correct Action |
|---|---|---|
| "We have `rollback`, so data is guaranteed recoverable" | Rollback SQL lacks original values | Capture snapshots/audits or prepare backup/PITR |
| Running `UPDATE status='NEW' WHERE status='OPEN'` to undo | Merged multiple statuses into one; origin lost | Restore per key from pre-change data |
| Allowing continuous writes after taking snapshot | Archive drifts from live state | Pause writes or sync via row versions/audits |
| Restoring production to an old timestamp | Destroys valid post-backup transactions | Use temp DB restore + selective merge and reconciliation |
| Checking row counts only | Different row sets can share identical counts | Reconcile keys, values, and business invariants |
| Having backups without ever testing restore | Unknown real recoverability | Run RTO/RPO drills at realistic scale |
| Auto-dropping archive table right after migration | Loses recovery source if bugs surface late | Enforce retention window, access rules, and separate cleanup |
| Editing old changesets to fix bugs | Breaks checksum/history integrity | Create a new compensating changeset with a new ID |
| Running `clearCheckSums` to fix bad data | Touches metadata only; recovers zero values | Investigate DBMS state and execute recovery plan |
| Enabling `runAlways` on irreversible migrations | Retries cause repeated side effects | Build idempotency; never force runs with flags |
| Ignoring downstream consumers | DB recovers while events/caches stay corrupted | Plan downstream compensation and reconciliation |
| Retaining sensitive snapshots past policy | Security and compliance exposure | Review data policies, limit retention, or forbid archiving |
| Testing only on empty dev DBs | Misses locks, load, dirty data, and permissions | Rehearse on staging with representative data |
| No clear owner to approve resuming writes | Prolonged incident or continued bad writes | Assign incident roles, approval authority, and exit criteria |

## 17. Pre-Migration Approval Checklist for Hard-to-Reverse Changes

| Verification Area | Minimum Evidence |
|---|---|
| Data impact | SQL, ID/tenant scope, row counts, mappings, and business invariants |
| Reversibility | Classified lost information and what can/cannot be reconstructed |
| Recovery source | Keyed snapshot or verified backup/PITR |
| Permissions and security | Migration user scope, archive access controls, retention, and encryption |
| Concurrency | Plan for write freeze/CDC/dual-write and transaction boundaries |
| Reliability | Rollback/restore rehearsal on target DBMS, driver, and representative data |
| Recovery bounds | RPO, RTO, and maximum tolerable data loss |
| Changelog | Immutable changesets, preconditions, checksums, and reviewed SQL preview |
| Release | Pinned artifacts, filters, target database, approval gates, and owners |
| Post-update | Reconciliation queries, monitoring, downstream checks, and incident runbook |
| Cleanup | Archive deletion criteria post-recovery window without violating retention |

If any **mandatory** criterion is unmet, the right call is **deferring the change** or splitting the migration into lower-risk phases—never running first and figuring out recovery afterward.

## 18. Self-Assessment Practice Scenario

**Prompt:** Table `customer_profile` has 500,000 rows with column `legacy_segment` holding `BRONZE`, `SILVER`, and `GOLD`. A new service wants to merge `BRONZE` and `SILVER` into `STANDARD`, keep `GOLD`, and drop the old column after two weeks. The app has a month-end reporting job and a CDC consumer.

Design the migration and recovery plan.

### 18.1. Suggested Solution

1. Verify business approval for the mapping; merging two segments loses information, requiring original values if exact reversal is expected.
2. Inventory application writers, month-end reporting jobs, CDC consumers, data warehouses, and retention policies.
3. Expand: add the new `segment` column while retaining `legacy_segment` during transition.
4. Backfill in batches, archiving `(customer_id, legacy_segment)` under strict access and retention controls.
5. While apps keep writing, enforce dual-write or versioned sync so columns do not diverge.
6. Verify: reconcile per key slice, `BRONZE`/`SILVER`/`GOLD` distributions, missing rows, and business invariants.
7. Switch: deploy the new application and monitor across a full month-end reporting cycle; **two weeks may be too short** because of the monthly job.
8. If errors appear early with no new writes, perform controlled rollback from archived values; if new writes exist, use audits/CDC to isolate them and issue a compensating changeset.
9. If the archive source was lost, consider PITR into a temporary DB and merge by `customer_id`, rather than overwriting live production updates.
10. Drop `legacy_segment` in the contract phase only after confirming zero app/downstream usage, verified RTO/RPO backups, and explicit sign-off.
11. After the recovery window closes, purge the archive per security policy; never retain sensitive data indefinitely.

### 18.2. Self-Check Questions

1. Why can't `BRONZE` vs. `SILVER` be deduced from `STANDARD`?
2. Does a `rollback` changeset that merely re-adds a dropped column restore its data?
3. If the application resumed writing after migration commit, why can inverse SQL using `WHERE status='OPEN'` be wrong?
4. When should restoring into a temporary DB be preferred over running PITR directly onto production?
5. Why are matching row counts insufficient to prove a snapshot is accurate?
6. What is the difference between `RTO`, `RPO`, and a batch checkpoint?
7. Why doesn't an in-database archive table replace independent backups?
8. When must you write a compensating changeset instead of editing an old changeset?
9. If data must be purged permanently by policy, should you keep an archive just for easy rollback?
10. Does one successful `update-sql` prove you can recover within 60 minutes?

## 19. Key Principles to Remember

- Evaluate **reversibility of information**, not just rollback syntax.
- Distinguish transaction rollback, Liquibase rollback, compensating changesets, and backup/PITR.
- Capture keyed source values **before** executing lossy transformations, when permitted by security policy.
- Ensure archive/snapshot consistency with update scope and concurrent writes.
- Retain original data long enough to verify/recover, without exceeding retention policies.
- Never roll back blindly when post-migration writes exist; reconcile via audits/versions first.
- Verify by key sets, values, invariants, and non-DBMS side effects—not row counts alone.
- Rehearse backups, restores, and PITR to prove real-world RTO/RPO.
- Halt, investigate, and document true state on errors; never tamper with `DATABASECHANGELOG`.
- Pin changelogs and artifacts; enforce preconditions, SQL previews, reviews, and approvals in CI/CD.
- For multi-replica Spring Boot apps or destructive migrations, prefer dedicated jobs and controlled execution timing.
- Contract/purge old data only after dependencies cease, observation completes, and approval is granted.

**Conclusion:** A hard-to-reverse data migration only has a true recovery plan when the team defines original data sources, blast radius, concurrency handling, recovery mechanisms, RTO/RPO targets, and rehearsal proof. Liquibase standardizes changesets, preconditions, checksums, and deployment history; **data recovery capability** must be engineered on top via snapshots/backups/PITR, reconciliation, compensating workflows, and operational controls. This is critical whenever an update succeeds in SQL yet discards business information that cannot be recomputed backward.
