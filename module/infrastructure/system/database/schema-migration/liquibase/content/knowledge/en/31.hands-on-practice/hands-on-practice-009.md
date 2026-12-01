# Rehearsing Rollback, Forward-Fix, and Data Recovery

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This hands-on practice walks through rehearsing three recovery paths after a database release: **changeset rollback**, **forward-fix via a new migration**, and **data recovery from backup/PITR**.

These three paths address different scenarios. Rollback fits when a change is reversible and has not yet generated new data that must be kept. Forward-fix fits when the schema is already in active use by the application or when current state needs fixing via a new forward change. Backup/PITR fits when data is lost or corrupted and cannot be safely reconstructed via migrations. Choosing the wrong path can destroy valid data, cause mismatches between DATABASECHANGELOG and the schema, or prolong an incident.

Examples use a Commerce order system running on PostgreSQL, though the principles of planning, history tracking, verification, and handoff apply to other DBMSs. Physical recovery and PITR commands must be adapted to your PostgreSQL version or managed database service.

## 1. Objectives and Drill Scope

After completing this lab, learners will be able to:

- Assess database and changeset state before selecting a recovery strategy.
- Prepare a test database with representative data and a release marker.
- Preview, execute, and verify a tag-based rollback.
- Explain why already-deployed changesets must not be edited to fix bugs.
- Author a forward-fix changeset with appropriate preconditions, postconditions, and rollback.
- Rehearse data recovery using PITR on an isolated target.
- Distinguish full-database restore from selective recovery of a subset of records.
- Reconcile DATABASECHANGELOG, schema, and data post-recovery.
- Measure RPO/RTO, archive evidence, and finalize a runbook.

**Perform destructive operations only on a dedicated drill database.** Never execute illustrative DELETE, DROP, rollback, or restore commands against production. In real environments, follow approved change management, backups, maintenance windows, and authorized operational privileges.

## 2. End-to-End Scenario

Suppose the Commerce service has an `orders` table. Release 1.0 stores order number, status, total amount, and creation timestamp. Release 1.1 adds an audit table for status history. Release 1.2 sets a default value for `status`. Post-release, the team discovers the chosen default violates business rules. Meanwhile, in a separate drill, an accidental DELETE statement wipes out older orders.

We will handle three independent scenarios:

| Scenario | Issue | Drill Strategy |
|---|---|---|
| A. Release 1.1 created an audit table that must be reverted before app adoption | DDL change with a clean rollback | Tag-based rollback |
| B. Release 1.2 set the wrong default, and the app already wrote new rows | Cannot drop the old change without impacting data | Forward-fix via new changeset |
| C. An accidental delete wiped out `orders` data | Missing rows must be recovered | PITR or backup restore into an isolated environment |

Do not combine all three scenarios into a single run. Each scenario has its own checkpoints, evidence, and completion criteria.

## 3. Deciding Between Rollback, Forward-Fix, or Restore

Before running any recovery command, answer four questions:

1. **How far did the database change?** Did the changeset complete, partially run, or never start?
2. **Has new data been generated since the change?** Has the application already written to or read from the new structure?
3. **Is the change safely reversible?** Will rollback lose data, break constraints, or make running code incompatible?
4. **What is the recovery goal?** Revert the schema to pre-release state, fix current state, or recover lost data?

| Strategy | When to Use | Primary Risk |
|---|---|---|
| **Liquibase Rollback** | Changeset has a tested rollback, change has no active dependents, or new data can be discarded | Loss of new objects/data; rollback does not undo external side effects |
| **Forward-fix** | New schema is already in use, rollback is hazardous, or current state needs adjustment | Requires designing a new migration and compatibility controls |
| **Restore/PITR** | Data or structure is lost/corrupted and cannot be reliably reconstructed | May lose transactions after recovery point; requires app and history reconciliation |
| **Selective recovery** | Only a subset of rows was lost and newer transactions must be preserved | Key collisions, relations, sequences, rows modified since target point |

Do not pick rollback merely because a pipeline reported an error. A changeset may have committed DDL before the process failed. Likewise, do not pick a full-database restore when only a subset of rows must be recovered while preserving valid subsequent transactions.

## 4. Invariants to Preserve Across All Strategies

Safe recovery requires upholding these principles:

- Only one migration owner modifies a given database at any time.
- Record release ID, target database, schema, DBMS/version, and changelog commit.
- Never edit contents of already-deployed changesets to mask errors.
- Never manually edit DATABASECHANGELOG or checksums to make state appear successful.
- Reconcile Liquibase history against actual schema and data before retrying.
- Backup/PITR must have verified restorability.
- Restore into an isolated environment before cutting over or copying data back.
- Verify applications, consumers, background jobs, and replication post-recovery.
- Record approvers, operators, timestamps, and outcomes.

**DATABASECHANGELOG is Liquibase history, not a schema/data backup.** If a database is restored to a point prior to a changeset, DATABASECHANGELOG in the restored database must reflect that exact point in time. Never manually insert or delete history rows via SQL to force alignment with another release.

## 5. Preparing the Dedicated Drill Database

Provision a PostgreSQL database containing no real production data. Example minimal setup:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    order_no VARCHAR(40) NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount NUMERIC(18,2) NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO orders(order_no, status, total_amount, created_at)
VALUES
    ('ORD-1001', 'PENDING', 125000.00, '2026-10-01 09:00:00'),
    ('ORD-1002', 'PAID',    250000.00, '2026-10-02 10:00:00'),
    ('ORD-1003', 'CANCELLED', 75000.00, '2026-10-03 11:00:00');
~~~

In this lab, a small dataset makes results easy to read. During PITR drills, insert additional rows and transactions at distinct timestamps to simulate real workload activity.

Record the initial baseline:

~~~sql
SELECT COUNT(*) AS order_count,
       MIN(created_at) AS first_order,
       MAX(created_at) AS last_order
FROM orders;

SELECT id, order_no, status, total_amount, created_at
FROM orders
ORDER BY id;
~~~

Record these results in the release record or drill log. This serves as your baseline for comparison after each step.

If the database is managed by Liquibase, create the corresponding baseline changelog or use a test database initialized via changelogs. Do not create tables manually and assume Liquibase knows which changesets created them. When baselining manually for an exercise, clearly note it as a test fixture and start drills only from an established release marker.

## 6. Setting Up Changelogs and Release Markers

Example file layout:

~~~text
db/changelog/
  db.changelog-master.yaml
  changes/
    001-create-orders.yaml
    010-create-order-status-history.yaml
    020-set-order-status-default.yaml
    021-fix-order-status-default.yaml
~~~

Master changelog:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/001-create-orders.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/010-create-order-status-history.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/020-set-order-status-default.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/021-fix-order-status-default.yaml
      relativeToChangelogFile: true
~~~

In practice, include only changesets belonging to the released version. For instance, when rehearsing Scenario A, use a branch-specific master changelog or tag the release right after the baseline. Never alter the production master changelog for drill exercises.

Once the baseline is applied and verified, create a release marker:

~~~shell
liquibase tag release_1_0_baseline
~~~

Tags mark historical points for rollback. Verify exact CLI syntax for your Liquibase version. Record the tag name, timestamp, commit, and target database.

A tag does not replace a backup. A tag marks a position in Liquibase history; backup/PITR preserves data recoverability and physical state via the DBMS mechanism.

## 7. Pre-Drill Checks

Before executing any recovery path:

~~~shell
liquibase --version
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

Preview commands must use the exact changelog, URL, schema, contexts, and labels as the real execution. Parameter syntax varies by CLI version.

Confirm the PostgreSQL target:

~~~sql
SELECT current_database(),
       current_schema(),
       current_user,
       current_setting('server_version');
~~~

Inspect history:

~~~sql
SELECT id, author, filename, exectype, md5sum,
       dateexecuted, orderexecuted, tag
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

Inspect locks:

~~~sql
SELECT id, locked, lockgranted, lockedby
FROM public.databasechangeloglock;
~~~

The metadata schema name may differ in your actual configuration. Never assume DATABASECHANGELOG always lives in `public`.

If a checksum mismatch appears, a lock is held, or schema state mismatches the release marker, halt the drill and resolve the root cause before running rollback/update.

## 8. Scenario A: Creating a Change with a Clean Rollback

Release 1.1 adds `order_status_history` to store status transitions:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 010-create-order-status-history
      author: commerce-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: orders
      changes:
        - createTable:
            tableName: order_status_history
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: order_id
                  type: BIGINT
                  constraints:
                    nullable: false
              - column:
                  name: previous_status
                  type: VARCHAR(20)
              - column:
                  name: new_status
                  type: VARCHAR(20)
                  constraints:
                    nullable: false
              - column:
                  name: changed_at
                  type: TIMESTAMP
                  constraints:
                    nullable: false
              - column:
                  name: changed_by
                  type: VARCHAR(100)
                  constraints:
                    nullable: false

        - addForeignKeyConstraint:
            baseTableName: order_status_history
            baseColumnNames: order_id
            constraintName: fk_order_status_history_order
            referencedTableName: orders
            referencedColumnNames: id

        - createIndex:
            tableName: order_status_history
            indexName: idx_order_status_history_order_time
            columns:
              - column:
                  name: order_id
              - column:
                  name: changed_at

      rollback:
        - dropTable:
            tableName: order_status_history
~~~

The example shows a changeset with an explicit rollback block. Liquibase can auto-generate rollbacks for some change types, yet for significant changes you should review actual rollback SQL and test on a dedicated database.

If the application has already written audit rows to this table, rolling back via `dropTable` destroys all that history. Therefore Scenario A is rehearsed only when the table is not yet in application use or newly added data may be explicitly discarded.

### Execution and Verification

~~~shell
liquibase update-sql
liquibase update
~~~

After `update`, verify the table, FK, index, and DATABASECHANGELOG. Record that changeset 010 executed and confirm the audit table state.

Create a new tag after Release 1.1 passes acceptance if needed as a marker for future releases. In this exercise, to roll back to baseline, use the `release_1_0_baseline` tag created prior to changeset 010.

## 9. Previewing Rollback Before Execution

Never execute a rollback directly without inspecting SQL first. Example:

~~~shell
liquibase rollback-sql --tag=release_1_0_baseline
~~~

The preview command lets you review every statement Liquibase plans to run to return to the tag. Check:

- Which changesets will be rolled back?
- Are there `DROP TABLE`, `DROP INDEX`, or data-deleting statements?
- Are any changesets after the tag outside the intended scope?
- Do any changes lack a declared rollback?
- Has the application already begun depending on the new table/column?
- Must data created after the release be preserved?

If the SQL preview deviates from plan, do not execute. Verify the exact tag and target, inspect history, and re-run the preview.

Tag-based rollback can revert every changeset applied after that tag within the changelog scope. Tags must therefore sit at meaningful milestones and rollback scope must be clearly understood.

## 10. Executing Rollback and Postflight Checks

On the drill database only, after reviewing the preview:

~~~shell
liquibase rollback --tag=release_1_0_baseline
~~~

Then inspect:

~~~sql
SELECT to_regclass('public.order_status_history') AS history_table;

SELECT id, author, filename, exectype, md5sum, dateexecuted, tag
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

Expectations:

- `order_status_history` no longer exists.
- Its FK and index are also gone.
- Changesets after the tag have been rolled back per Liquibase history.
- Baseline changesets prior to the tag remain recorded.
- The `orders` table and baseline data remain intact.

Upon successful rollback, Liquibase updates history to reflect the rolled-back changeset according to its internal mechanism. Never delete DATABASECHANGELOG rows manually via SQL.

### If Rollback Fails Mid-Way

Never assume the entire rollback rolled back cleanly. DDL semantics depend on the DBMS and a changeset may contain non-transactional statements. Check:

1. Logs and the final SQL statement executed.
2. Whether any database session is still active.
3. Which objects were dropped vs. still present.
4. What state DATABASECHANGELOG recorded.
5. Whether any data was lost.
6. Whether rollback can continue or requires forward-fix/reconciliation.

Never re-run rollback simply because the previous job exited non-zero. Determine physical state first.

## 11. Scenario B: Deployed Change Requiring a Forward-Fix

Suppose Release 1.2 mistakenly set the default status to `NEW`, whereas the true rule is `PENDING`.

Deployed changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-set-order-status-default
      author: commerce-team
      dbms: postgresql
      changes:
        - sql:
            sql: |
              ALTER TABLE public.orders
              ALTER COLUMN status SET DEFAULT 'NEW';
      rollback:
        - sql:
            sql: |
              ALTER TABLE public.orders
              ALTER COLUMN status DROP DEFAULT;
~~~

After the release ran, the application created many orders using the `NEW` default. Rolling back changeset 020 only executes `DROP DEFAULT`—it does not fix rows already written. If a rollback would drop columns or change structures active code depends on, the risk is even higher.

The right strategy here is **forward-fix**: leave changeset 020 untouched and add changeset 021 setting the default to `PENDING`.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 021-fix-order-status-default
      author: commerce-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - columnExists:
            schemaName: public
            tableName: orders
            columnName: status
      changes:
        - sql:
            sql: |
              ALTER TABLE public.orders
              ALTER COLUMN status SET DEFAULT 'PENDING';
      rollback:
        - sql:
            sql: |
              ALTER TABLE public.orders
              ALTER COLUMN status SET DEFAULT 'NEW';
~~~

The new changeset expresses the desired state from the fix point onward. It does not rewrite past history.

### Verifying the Forward-Fix

Check the default:

~~~sql
SELECT column_name, column_default, is_nullable
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'orders'
  AND column_name = 'status';
~~~

Expect default `PENDING`. Next, inspect rows affected by the old default. Never blindly convert every `NEW` status to `PENDING`, because `NEW` might also be a legitimate value written explicitly by the application.

If previously written rows must be corrected, use precise selection criteria—such as a release time window, source version, or audit record. Confirm with business stakeholders before running an UPDATE. Changing a column default only affects future INSERTs; it does not update existing rows.

## 12. Forward-Fix for Incorrectly Transformed Data

Suppose an earlier backfill assigned status `PENDING` to orders where `paid_at` is non-NULL. Under the exercise's business rules, orders with non-NULL `paid_at` should be `PAID`. If `paid_at` is an authoritative source with no exceptions, a new changeset can correct the remaining mismatched rows:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 022-correct-paid-order-status
      author: commerce-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - onError: HALT
        - columnExists:
            schemaName: public
            tableName: orders
            columnName: paid_at
        - columnExists:
            schemaName: public
            tableName: orders
            columnName: status
      changes:
        - sql:
            sql: |
              UPDATE public.orders
              SET status = 'PAID'
              WHERE paid_at IS NOT NULL
                AND status = 'PENDING';
~~~

This example holds only if business rules guarantee `paid_at` is the source of truth. In systems with pending captures, refunds, or asynchronous payments, never apply this inference unless valid.

For large datasets, never run a massive UPDATE without evaluating WAL volume, locks, and replication lag. Use checkpointed batches or a controlled data job. Before fixing, record affected row counts and identifier lists in accordance with security policies.

### Why Not Edit the Old Backfill Changeset?

If the old changeset already ran in production, editing its SQL breaks checksum alignment with DATABASECHANGELOG. Migrated and fresh environments would behave differently. Authoring changeset 022 keeps history transparent: 011 performed the initial backfill; 022 fixed the flaw discovered later.

Never use `clear-checksums` or `validCheckSum` merely to bypass unexplained differences. Checksum overrides require dedicated decisions, reviews, and evidence.

## 13. Scenario C: Rehearsing Accidental Data Deletion

Suppose an operational statement is mistyped:

~~~sql
DELETE FROM public.orders
WHERE created_at < TIMESTAMP '2026-10-01 00:00:00';
~~~

In this drill, run this statement only on a disposable database with backup/PITR configured. Never run it in a real environment.

Immediately after deletion, record:

- Execution timestamp and timezone.
- Executing user/job.
- Exact SQL and filter predicate.
- Deleted row count if available in logs/row count.
- Affected database/schema.
- Valid transactions occurring after the deletion timestamp.
- Current release ID and Liquibase state.

Pause further migrations or write jobs on the drill database until a recovery plan is chosen. In real incidents, consider a write freeze or traffic shifting per incident procedures to limit further divergence.

### Assessing Data Loss Scope

If audit trails, CDC streams, event logs, or read replicas remain available, use them to identify deleted rows. Do not rely solely on current `COUNT(*)` if the prior count is unknown.

Example comparison against recorded baseline:

~~~text
Pre-incident baseline: 3,000,000 orders
After delete:          2,100,000 orders
Difference:              900,000 orders
~~~

Numbers are illustrative. In real systems, rely on evidence from backups, audits, or reliable statistics to determine exact scope and missing row counts.

## 14. Preparing and Verifying Backup/PITR

PITR capability depends on DBMS configuration and managed database offerings. On PostgreSQL, recovering to a target point typically requires a valid base backup plus continuous WAL archiving through the target time. On managed services, use point-in-time restore features per provider documentation.

Before running the drill, confirm:

- A sufficiently recent base backup exists.
- WAL archiving or transaction logging runs continuously.
- Retention covers the desired recovery point.
- Permissions exist to provision a recovery instance/cluster.
- Sufficient storage and quota exist.
- Appropriate network/security groups are configured.
- Exact timezone and precision of the target time are known.
- The restored database can launch in an isolated environment.
- Verification procedures exist prior to cutover or extraction.

**A successful backup job does not prove a restore will succeed.** Rehearse restores periodically and log actual duration, errors, storage usage, manual steps, and validation results.

### Choosing the Target Time

To recover deleted rows, the target time must fall immediately before the accidental `DELETE` transaction. Choosing too early discards more valid transactions; choosing too late includes the deletion itself.

Document:

- Incident time in UTC.
- Selected target time.
- Why this point precedes the faulty transaction.
- Which transactions will be excluded by the restore.
- Who approved the RPO and acceptable data-loss window.

## 15. Restore into an Isolated Environment First

Never restore directly over a live serving database just to inspect or test. Provision a dedicated recovery instance/database, for example:

~~~text
commerce-prod
    |
    +-- backup/WAL archive
              |
              v
       PITR target: before DELETE
              |
              v
       commerce-restore-drill
              |
              +-- validate schema
              +-- validate DATABASECHANGELOG
              +-- compare orders
              +-- extract missing rows
~~~

On self-managed PostgreSQL, physical recovery typically involves restoring the base backup, configuring WAL archives and recovery target settings, and promoting the instance once recovery reaches the target. Exact configuration syntax and startup steps depend on PostgreSQL version and cluster tooling. On managed databases, use the provider's PITR flow to launch a new instance at the target time.

Once the restored instance is ready:

1. Verify database name, server identity, and target time.
2. Confirm no application writes hit the restored instance.
3. Inspect `orders`, row counts, and representative records.
4. Verify DATABASECHANGELOG reflects the exact restore point.
5. Check foreign keys, indexes, sequences/identities, and related data.
6. Archive restore logs and completion timestamps.

Never point production applications at the restored instance until an approved cutover decision is made.

## 16. Full Database Recovery vs. Selective Data Recovery?

There are two primary strategies:

### A. Full Database Restore and Cutover

Appropriate when:

- Data loss is widespread.
- Transactions after the target time can be discarded or replayed.
- The database can safely return to a consistent point-in-time state.
- Applications and consumers have an endpoint-cutover plan.

Steps:

1. Stop or coordinate writers.
2. Restore the database to target time on a new instance.
3. Verify schema, data, and DATABASECHANGELOG.
4. Reconcile post-target transactions needing replay.
5. Approve cutover.
6. Shift traffic and monitor.
7. Retain the old instance per investigation/retention policies.

The drawback is potential loss of valid transactions after the target time unless replayed. Evaluate RPO and business impact before choosing.

### B. Isolated Restore and Selective Recovery

Appropriate when only a subset of rows was deleted while newer transactions must be preserved.

Workflow:

1. PITR the full database into an isolated instance.
2. Identify records present on the restored instance and missing in production.
3. Verify those records were not legitimately recreated or modified post-incident.
4. Check primary keys, foreign keys, and dependencies.
5. Extract the recovery dataset.
6. Load back in idempotent, audited batches.
7. Reconcile sequences/identities after loading.
8. Run data assertions and smoke tests.

Never copy DATABASECHANGELOG wholesale from the PITR instance over production during selective row recovery. Production may have run additional changesets after the PITR point; overwriting history erases records of valid migrations. Recover only the selected business data and preserve the target's existing Liquibase history.

## 17. Reconciling DATABASECHANGELOG After Restore

This step is critical. Post-restore, schema, data, and history must describe the exact same state.

### Full Database Restore to a Point in Time

If PITR restores the entire database consistently, DATABASECHANGELOG is likewise restored to that exact timestamp. Consequently:

- Changesets executed before target time retain their records.
- Changesets executed after target time have no records.
- Schema reflects state at target time.
- Releases occurring after target time must be evaluated and re-deployed/replayed per plan.

Do not run `liquibase update` immediately after restore without first confirming which changelog release corresponds to the recovery point.

### Selective Data Recovery

When copying back only selected rows from a PITR instance:

- Do not replace production's DATABASECHANGELOG.
- Do not delete changeset rows to force Liquibase to re-run.
- Keep the current schema and verify recovered rows conform to it.
- Ensure new columns, constraints, and defaults in production are satisfied.
- Advance sequences/identities if restored rows carry IDs above current sequence values.

If the schema has evolved past the restore point, legacy rows must be transformed before loading. Author a dedicated, reviewed, logged recovery script/job; never assume PITR rows match current schema automatically.

### Inspecting History

~~~sql
SELECT id, author, filename, exectype, md5sum,
       dateexecuted, orderexecuted, tag
FROM public.databasechangelog
ORDER BY orderexecuted;
~~~

Cross-check against the release manifest and changelog commits. If history and schema disagree, stop and investigate. Never edit DATABASECHANGELOG directly to fabricate desired state.

## 18. Handling Sequences, Foreign Keys, and Dependent Data

Selective data recovery can introduce side effects beyond the primary table:

- Sequences/identities may lag behind restored IDs.
- Child rows may lack parent rows.
- Unique constraints may collide with rows created post-incident.
- Triggers may fire side effects during re-INSERT.
- Audit/outbox tables may emit duplicate events.
- CDC/downstream consumers may reprocess rows.
- Caches or search indexes may still serve stale state.

On PostgreSQL, verify sequences tied to the exact column and ID generation mode. Do not call `nextval` just to probe, as it consumes a value. Calling `setval` must account for actual data state and ID allocation policies, especially with concurrent writers.

For foreign keys, restore parents before children or use DBMS-supported ordering. Never disable constraints casually; if validation must be deferred temporarily, run a postflight check proving zero orphans remain.

## 19. Measuring RPO and RTO During Drills

Record two recovery metrics:

- **RPO (Recovery Point Objective):** maximum tolerable data loss, commonly expressed as the interval between the incident and the recovered data point.
- **RTO (Recovery Time Objective):** target elapsed time to restore service to an acceptable level.

Example:

~~~text
Incident detected:       10:15 UTC
Accidental DELETE:       10:12 UTC
PITR target:             10:11 UTC
Restore ready:           10:42 UTC
Validation complete:     10:55 UTC
Service restored:        11:05 UTC
Observed data point:     10:11 UTC
~~~

This example illustrates that actual RPO and actual RTO must measure to the true data point and full service restoration—not merely when the database restore finished.

Record:

- Detection time.
- Incident occurrence time.
- Target recovery time.
- Restore start time.
- Restored database ready time.
- Validation completion time.
- Cutover or selective recovery completion time.
- Smoke test pass time.
- Actual vs. target RPO/RTO.

If the drill exceeds RTO, document why: large backup size, quota limits, slow restore, missing permissions, manual steps, slow validation, or unautomated cutover. Turn findings into owned improvement items.

## 20. Coordinating Rollback with Application Versions

A database rollback can render running code incompatible. For example:

- New application queries `status_history`, which was just rolled back.
- Code already wrote data into a new column; dropping it via rollback loses data.
- Old application does not recognize a newly added status enum value.
- A batch job already created references to the new table.

Before rolling back, decide sequencing between application and database:

| Scenario | Coordination Approach |
|---|---|
| New schema unused by code yet | Schema can roll back after verification |
| New code actively uses new objects | Roll back code first or keep schema compatible |
| New data already written | Evaluate keeping schema / forward-fix; avoid data-losing drops |
| Destructive change already occurred | Restore/PITR or selective recovery |
| Rolling deployment still has old instances | Keep schema compatible with both old and new code |

The expand–migrate–contract pattern reduces risk: add new structures, deploy compatible code, migrate data, switch consumers, and remove old structures only in a subsequent release.

## 21. Integrating Rollback and Recovery into CI/CD

Pipelines should not automatically execute rollback merely because an update job exited with an error. Instead, transition into an assessment state:

~~~text
Liquibase update
      |
      +-- success --> postflight
      |
      +-- failure --> stop next rollout
                         |
                         v
                  inspect session/log
                         |
                         v
                  reconcile DBCL/schema/data
                         |
              +----------+----------+
              |                     |
              v                     v
         reversible             data loss /
         and safe               uncertain state
              |                     |
              v                     v
        preview rollback       restore/PITR or
        approval               forward-fix decision
              |                     |
              v                     v
        execute rollback       isolated recovery
              |                     |
              +----------+----------+
                         |
                         v
                    postflight
                         |
                         v
                  record decision
~~~

Required gates:

- Single migration owner.
- Verified target identity.
- Backup/PITR readiness before risky changes.
- Rollback SQL preview or forward-fix review.
- Explicit approval for destructive/restore operations.
- No retry before reconciliation.
- Postflight verification across schema/data/history/application.
- Archived evidence and incident record.

Spring Boot in production should have one clear migration owner: a CI/CD job or a coordinated startup owner. Never allow multiple replicas to auto-run updates while a recovery job is underway.

## 22. Complete Drill Runbook

Organize a drill session in sequence:

### Part A — Baseline and Rollback

1. Provision a dedicated database.
2. Apply the baseline changelog.
3. Seed sample data and record row counts.
4. Create tag `release_1_0_baseline`.
5. Apply the changeset creating `order_status_history`.
6. Verify table, FK, index, and DATABASECHANGELOG.
7. Run `rollback-sql` targeting the tag.
8. Review rollback SQL.
9. Execute `rollback`.
10. Verify the table is gone, `orders` data remains intact, and history reflects the rollback.

### Part B — Forward-Fix

1. Apply the changeset setting the wrong `status` default on the test database.
2. Insert several orders relying on the default.
3. Verify current default and rows.
4. Author a new changeset fixing the default.
5. Do not edit the old changeset.
6. Run `validate`, `update-sql`, and review.
7. Execute `update`.
8. Verify the new default.
9. Classify rows written under the old default; update only with clear selection criteria and an authoritative source.
10. Verify checksums/history for both old and new changesets.

### Part C — PITR and Selective Recovery

1. Enable backup/WAL archiving or use a managed service supporting PITR on the drill database.
2. Create `orders` data across multiple timestamps.
3. Record baseline timestamps and row counts.
4. Execute the erroneous `DELETE` on the drill database.
5. Record the incident timestamp.
6. Restore to a timestamp prior to the `DELETE` into an isolated instance.
7. Verify schema, data, and DATABASECHANGELOG on the restored instance.
8. Compare missing rows against the current target.
9. Choose full restore/cutover or selective recovery.
10. If selective, load rows in batches while handling keys, sequences, and dependencies.
11. Run data assertions, smoke tests, and downstream checks.
12. Record RPO/RTO and lessons learned.

### Part D — Drill Closure

- Collect logs, SQL previews, approvals, and query results.
- Document the rollback/forward-fix/restore decision.
- Record target database and release ID.
- Record before/after DATABASECHANGELOG state.
- Confirm no stray locks or recovery sessions remain.
- Update the runbook and follow-up owners.
- Tear down the drill database per policy after archiving required evidence.

## 23. Recovery Report Template

~~~text
INCIDENT / DRILL:
  id:
  environment:
  severity_or_exercise:
  detected_at_utc:
  occurred_at_utc:

TARGET:
  database_identity:
  schema:
  dbms_version:
  liquibase_version:
  application_release:

LIQUIBASE_STATE:
  last_changeset:
  databasechangelog_status:
  checksum_findings:
  databasechangeloglock_state:

IMPACT:
  affected_tables:
  affected_rows:
  affected_tenants:
  downstream_systems:

DECISION:
  rollback / forward_fix / full_restore / selective_recovery
  rationale:
  approver:
  owner:

RECOVERY:
  backup_reference:
  pitr_target_time:
  restore_target:
  start_time:
  ready_time:
  validation_time:
  service_restored_time:

VALIDATION:
  schema:
  data_assertions:
  databasechangelog:
  application_smoke:
  replication_and_consumers:

OBJECTIVES:
  rpo_target:
  rpo_actual:
  rto_target:
  rto_actual:

HANDOFF:
  runbook:
  evidence:
  open_items:
  owner:
  due_date:
~~~

Never put passwords, tokens, customer data, or connection strings containing secrets into reports. Reference access-controlled storage systems instead.

## 24. Common Mistakes During Recovery

| Mistake | Consequence | Fix |
|---|---|---|
| Rolling back right when pipeline fails | DDL may have committed or data may already be in use | Reconcile sessions, schema, and history first |
| Skipping rollback preview | Drops wrong object or destroys data | Run `rollback-sql` and review |
| Editing old changesets | Checksum mismatch and inconsistent history | Author a forward-fix changeset |
| Assuming DDL rollback restores data | Deleted rows do not return automatically | Use backup/PITR or recovery source |
| Restoring directly onto production to test | Causes outage and loses recent transactions | Restore into an isolated environment |
| Restoring DB without checking DBCL | History may mismatch physical state | Reconcile DBCL, schema, and release manifest |
| Copying DBCL from PITR over production | Erases trace of newer migrations | Recover only business data during selective recovery |
| Ignoring sequences | New INSERTs hit duplicate-ID collisions | Inspect and resync sequences per DBMS |
| Ignoring FKs/triggers/outbox | Restored data breaks relations or fires side effects | Load in dependency order and check downstream |
| Not measuring RPO/RTO | Unknown real recovery capability | Log timeline and compare against targets |

## 25. Drill Acceptance Checklist

**Before the Drill**

- [ ] Disposable database and target identity confirmed.
- [ ] Baseline data and release marker saved.
- [ ] Liquibase/DBMS versions recorded.
- [ ] Backup/PITR restorability verified.
- [ ] Migration owner and observer assigned.
- [ ] Runbook and abort criteria prepared.

**Rollback**

- [ ] Changeset has an appropriate rollback.
- [ ] `rollback-sql` reviewed.
- [ ] New data and application dependencies assessed.
- [ ] Rollback runs only on the approved target.
- [ ] Postflight schema/data/history checks pass.

**Forward-Fix**

- [ ] Old changeset left untouched.
- [ ] New changeset has stable ID/author/path.
- [ ] Preconditions and postconditions are clear.
- [ ] Data to fix has a defined source of truth and scope.
- [ ] Post-fix checksums/history reconciled.

**Restore/PITR**

- [ ] Target time sits cleanly prior to the incident.
- [ ] Restore performed in an isolated environment first.
- [ ] Schema and DATABASECHANGELOG of restored instance inspected.
- [ ] Clear choice between full restore and selective recovery.
- [ ] Production DATABASECHANGELOG not overwritten during selective recovery.
- [ ] FKs, sequences, triggers, outbox, and downstream verified.
- [ ] Data assertions and smoke tests pass.
- [ ] Actual RPO/RTO recorded.

**Handoff**

- [ ] Logs, SQL, query results, and approvals archived.
- [ ] Release/incident record updated.
- [ ] No leftover locks or recovery processes remain.
- [ ] Exceptions and follow-ups have owners and due dates.
- [ ] Runbook updated with drill lessons.

With **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, rollback, forward-fix, and data recovery are three recovery tools with distinct purposes. Rollback reverts a changeset when reversal is safe; forward-fix adds a new migration to correct state already in active use; backup/PITR restores data or databases to a verifiable point in time. In every case, reconcile DATABASECHANGELOG with actual schema and data, test recovery in an isolated environment, verify the application, and measure RPO/RTO. A drill succeeds when operations can prove accurate state restoration, preserve required transactions, and hand off complete evidence and runbooks for real incident response.
