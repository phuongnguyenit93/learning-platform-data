# Partially Executed Changesets and Incomplete History Reflection

Liquibase starts a changeset, the database executes several statements, and then a later statement fails. The next run reports that the object already exists, the column was already added, or data is already in a different state, while `DATABASECHANGELOG` lacks a corresponding record. Another scenario is that history records a changeset as ran, yet the actual schema no longer matches what the changelog describes. This is the incident category of **partially executed changesets and history not fully reflecting state**.

Causes typically lie in transaction boundaries, DBMS DDL behavior, `runInTransaction` settings, manual changes outside Liquibase, retries after failure, or multiple migration processes acting concurrently. Liquibase records history at the changeset level; the history table is not a per-SQL-statement journal and cannot independently prove every current object and row remains valid.

This lesson belongs to the **Troubleshooting** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module covers managing schema and data changes with changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson explains partial execution states, how to inspect history alongside actual schema, how to classify incidents, and how to perform controlled recovery before re-running migrations.

## 1. Why Can History Mismatch the Schema?

A changeset can contain multiple changes or multiple SQL statements. Liquibase usually runs a changeset inside a transaction by default when supported by the DBMS and permitted by the changeset. When the changeset succeeds, Liquibase records it in `DATABASECHANGELOG`. If a statement fails, the transaction can roll back all changes in the changeset.

However, not every database operation can roll back atomically:

- Some DBMSs execute DDL with implicit commits.
- Some DDL statements are disallowed inside transactions.
- A changeset may set `runInTransaction: false`.
- An SQL script may contain multiple statements and stop mid-way.
- A change may commit in the DBMS before Liquibase writes history.
- The process may lose connectivity after the database commits but before the client receives the response.
- An operator or another application may modify the schema outside Liquibase.

Therefore, changeset status and database status are two distinct sources of truth that must be reconciled.

### 1.1. Three State Layers to Distinguish

| Layer | Question | Where to Check |
|---|---|---|
| **Expected changelog** | Which objects and data does the changeset intend to create/alter? | YAML/XML/JSON/SQL files, includes, contexts, labels, and preconditions. |
| **Liquibase history** | Which changesets has Liquibase recorded as processed? | `DATABASECHANGELOG` and `status` command output. |
| **Actual database** | What state are objects and data currently in? | System catalogs, metadata, data queries, constraints/indexes, and DBMS logs. |

You cannot infer actual database state solely from changelog files. Nor can you conclude the schema is valid simply because a history row exists.

### 1.2. History Is Not a Statement-by-Statement Log

`DATABASECHANGELOG` primarily records changeset identity, timestamp, execution order, checksum, and execution type per Liquibase version. It does not store full before-images, per-statement results, affected row counts, or intermediate states of every DDL operation.

For example, consider a three-step changeset:

1. Create a staging table.
2. Copy data into the target table.
3. Create an index.

If the DBMS commits steps 1 and 2 separately and step 3 fails, history may not contain a success record for the changeset. The next run sees the changeset as pending, even though the staging table and data already exist. History indicates Liquibase has not recorded completion; it does not mean the database remained untouched.

## 2. Changeset Transaction Mechanics

### 2.1. Default: One Changeset per Transaction

By default, Liquibase attempts to run the changes within a changeset inside a transaction when supported by the DBMS and statement types. When a change fails, Liquibase can roll back the transaction and avoid recording the changeset as successfully executed.

This is helpful because a well-designed changeset generally exhibits all-or-nothing behavior: either all changes succeed or none persist.

However, this behavior depends on the DBMS and actual SQL. Do not treat the default setting as an atomicity guarantee for every DDL statement, stored procedure, or native SQL query.

### 2.2. runInTransaction: false

When `runInTransaction: false` is set, Liquibase does not wrap the changeset in its default transaction. This can be necessary for DBMS commands prohibited inside transactions, such as creating indexes concurrently in PostgreSQL.

Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 041-create-orders-index-concurrently
      author: db-team
      runInTransaction: false
      changes:
        - sql:
            sql: CREATE INDEX CONCURRENTLY idx_orders_created_at ON orders(created_at);
~~~

If a non-transactional changeset contains multiple statements, an earlier statement can complete before a later statement fails. Liquibase will not record a successful history entry for the changeset, yet the effects of the earlier statements persist.

For non-transactional changes, prefer splitting each recoverable unit into its own changeset, or maintain a clear runbook to identify and repair partial states. Never bundle multiple independent DDL operations into one changeset just to reduce history rows.

### 2.3. DDL with Implicit Commits

Certain DBMSs or DDL types auto-commit before or after statements. MySQL implicitly commits many DDL statements; PostgreSQL supports transactional DDL for most operations with exceptions like `CREATE INDEX CONCURRENTLY`. Exact behavior also depends on version and statement type.

When DDL auto-commits, a rollback at the JDBC/Liquibase layer cannot revert the database prior to the committed statement. A failed changeset can leave objects behind even though the application-side transaction rolled back.

### 2.4. Connection Loss at Commit Time

A hard-to-diagnose scenario:

1. The database receives the final statement and commits cleanly.
2. The network connection drops before the client receives the response.
3. Liquibase cannot determine the final outcome or fails to complete writing history.
4. The pipeline reports an error even though part or all of the changes now exist.

This is why blind retries are dangerous. Before re-running, inspect objects and data directly in the database.

## 3. Types of Divergence Between Changesets and History

| Observed State | Possible Meaning | Action Needed |
|---|---|---|
| No history row, no actual changes | Transaction rolled back cleanly or changeset never started. | Fix environmental cause and rerun after verification. |
| No history row, some objects exist | Partial DDL commit, non-transactional changeset, or out-of-band change. | Determine exact object state and recover before retrying. |
| No history row, data was updated | DML committed separately or transaction scope did not cover everything. | Reconcile affected rows, audit trail, and before-image sources. |
| History row with successful `EXECTYPE`, object missing | Object dropped/altered post-migration, drift, out-of-sync restore, or manual history sync. | Investigate out-of-band changes and restore sources. |
| History row with `MARK_RAN` | Liquibase recorded changeset as processed without executing payload per condition/command. | Verify whether marked state matches the intended goal. |
| History row exists, checksum differs | Changelog content changed after recording or checksum was recalculated. | Inspect file history, checksums, and intentional edits. |
| History in a different database/schema | CLI and application use different URLs, users, or metadata schemas. | Verify connection identity and effective configuration. |
| Lock held after pipeline ended | Process still running, hung, or lock unreleased after failure. | Inspect sessions/processes before releasing the lock. |

An absent history row does not prove zero side effects. A present history row does not prove the schema remains intact.

## 4. Example: Partially Executed Changeset

Suppose a non-transactional changeset contains multiple steps:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 042-prepare-order-archive
      author: db-team
      runInTransaction: false
      changes:
        - createTable:
            tableName: order_archive_stage
            columns:
              - column:
                  name: order_id
                  type: BIGINT
                  constraints:
                    primaryKey: true
              - column:
                  name: archived_at
                  type: TIMESTAMP
              - column:
                  name: archived_at
                  type: TIMESTAMP
        - sql:
            sql: INSERT INTO order_archive_stage (order_id, archived_at) SELECT id, CURRENT_TIMESTAMP FROM sales_order WHERE archived = true;
        - createIndex:
            tableName: order_archive_stage
            indexName: idx_order_archive_stage_archived_at
            columns:
              - column:
                  name: archived_at
~~~

Suppose the table is created and data is inserted, yet index creation fails due to missing privileges or a lock. You may observe:

- `order_archive_stage` already exists.
- The stage table row count is greater than 0.
- The index does not exist or exists in an invalid state depending on DBMS.
- `DATABASECHANGELOG` lacks `042-prepare-order-archive` because the entire changeset was not recorded as succeeded.

If re-run immediately, the create-table step fails with "already exists". If you add a `tableExists` precondition with `MARK_RAN`, Liquibase marks the changeset as ran even though the insert or index never finished. That turns a fixable error into corrupted history.

## 5. Reading DATABASECHANGELOG Properly

### 5.1. Locating the Relevant Changeset

Common columns in `DATABASECHANGELOG` include:

- `ID`: changeset ID.
- `AUTHOR`: author.
- `FILENAME`: identifying changelog path.
- `DATEEXECUTED`: timestamp when Liquibase recorded execution.
- `ORDEREXECUTED`: execution sequence number.
- `EXECTYPE`: recorded outcome type.
- `MD5SUM`: checksum per Liquibase mechanism/version.
- `DEPLOYMENT_ID`: deployment run identifier if supported by the version.

Table schema and column sets can vary by Liquibase version. Before writing diagnostic queries, inspect the actual table structure.

PostgreSQL query example:

~~~sql
SELECT id, author, filename, dateexecuted, orderexecuted, exectype, md5sum
FROM databasechangelog
WHERE id = '042-prepare-order-archive'
ORDER BY orderexecuted;
~~~

Table/column names may be created with specific casing or in a custom schema depending on DBMS and config. Use the exact metadata schema, quoting, and real names.

### 5.2. Understanding EXECTYPE

Liquibase records execution types such as:

| `EXECTYPE` | General Interpretation |
|---|---|
| `EXECUTED` | Changeset executed and was recorded. |
| `RERAN` | Changeset re-executed via mechanisms like `runOnChange`. |
| `MARK_RAN` | Changeset marked as ran without executing normal changes. |
| `SKIPPED` | Changeset skipped in certain flows/versions. |
| `FAILED` | Failure state that can appear in certain versions/mechanisms. |

Do not assume every failure inserts a `FAILED` row. In many cases, a failed changeset is simply not recorded as a successful execution, meaning no row appears at all. Rely on your Liquibase version, logs, and actual schema.

### 5.3. Identifying the Exact Changeset Path

Liquibase identifies changesets by `ID`, `author`, and the identifying changelog path. If a file moves or `logicalFilePath` changes, Liquibase may treat it as a different changeset.

When investigating history:

- Compare `ID`, `author`, and `FILENAME` together.
- Check include paths and relative paths.
- Check `logicalFilePath` if present.
- Verify CLI and Spring Boot load the same root changelog.
- Never manually edit `FILENAME` in history to force Liquibase to match.

### 5.4. History Can Reflect Different Filters

Context, label, DBMS filters, and preconditions can cause a changeset to run or be skipped per environment. Two environments sharing a changelog yet showing different histories is not automatically a bug; compare execution arguments and deployment policies.

## 6. Reading DATABASECHANGELOGLOCK

Liquibase uses `DATABASECHANGELOGLOCK` to prevent multiple processes from updating history on the same database simultaneously. Common columns include lock status, lock grant timestamp, and info on the process holding the lock.

An existing lock may indicate:

- A migration is still running.
- A migration is waiting on the database or a statement.
- A process terminated abnormally without releasing the lock.
- Another worker is deploying against the same database.

A lock does not prove whether a changeset rolled back or committed. Nor does it protect against manual DDL executed outside Liquibase.

### 6.1. Before Releasing a Lock

1. Check whether the associated pipeline/job is still running.
2. Check database sessions for active migration statements.
3. Identify the lock-holding process and when the lock was granted.
4. Confirm no legitimate process is executing.
5. Collect logs and schema/history state before releasing.
6. Use the lock-release command supported by your Liquibase version if truly necessary.

Never delete lock rows or set the lock column to `false` with ad-hoc SQL. If a process is still active, releasing the lock allows a second migration to start while the first is still altering the database.

## 7. Diagnosing Actual Schema and Data

After reading history, inspect directly the objects the changeset intended to create or alter.

### 7.1. Inspecting Objects

For each involved object, note:

- Does it exist?
- Are data types, nullability, defaults, and collations correct?
- Are primary keys, unique constraints, foreign keys, and check constraints correct?
- Do indexes exist and are they valid?
- Do views/routines/triggers match expected definitions?
- Are owner and grants correct?
- Is the object in the intended schema/catalog?

Checking only whether a table name exists is insufficient. A table may exist yet lack columns, have wrong types, or miss constraints.

### 7.2. Inspecting Data

If the changeset includes DML/backfills, verify:

- Total row counts before and after (if baseline metrics exist).
- Rows matching the change criteria.
- Rows still pending.
- `NULL`s, duplicates, orphans, and out-of-range values.
- Whether retrying would cause duplicate updates.
- Whether applications wrote new data after the migration timestamp.

Example queries checking archive data:

~~~sql
SELECT COUNT(*) AS staged_rows
FROM order_archive_stage;

SELECT COUNT(*) AS eligible_rows
FROM sales_order
WHERE archived = true;

SELECT COUNT(*) AS missing_rows
FROM sales_order s
LEFT JOIN order_archive_stage a ON a.order_id = s.id
WHERE s.archived = true
  AND a.order_id IS NULL;
~~~

Counts are only meaningful if filter predicates, read timing, and source data do not shift mid-inspection. With concurrent writes, use an appropriate snapshot/transaction or temporarily control write traffic.

### 7.3. Checking PostgreSQL Indexes

An index built concurrently can exist in the catalog yet remain invalid if creation failed. Inspect PostgreSQL metadata:

~~~sql
SELECT i.relname AS index_name, ix.indisready, ix.indisvalid
FROM pg_class t
JOIN pg_index ix ON ix.indrelid = t.oid
JOIN pg_class i ON i.oid = ix.indexrelid
JOIN pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public'
  AND t.relname = 'orders';
~~~

If an index is invalid, never assume the migration finished just because the index name exists. Check DBMS documentation and plan remediation: drop the invalid index and recreate it, or resolve current state after confirming zero dependencies.

## 8. Classifying and Choosing Recovery

| Post-Failure State | Common Options to Consider | Prerequisites Before Acting |
|---|---|---|
| Transaction rolled back cleanly; schema/data in pre-state | Fix environmental cause and retry changeset. | Verify no side effects and changeset has not succeeded elsewhere if editing content. |
| Partial DDL remains; no critical data affected | Restore exact pre-state and rerun, or complete state under control. | Read metadata and check dependencies/ownership. |
| DML partially updated | Resume from checkpoint or restore using before-images. | Identify affected row set, idempotency, and source of old values. |
| Objects reached target post-state, yet history missing | Reconcile history via approved procedure after proving complete state. | Cross-check all side effects; use a narrowly scoped Liquibase mechanism for your version. |
| History present, yet objects missing/wrong | Investigate drift, restore, or out-of-band actions; add remediation. | Identify who/when altered objects and affected consumers. |
| Changeset succeeded elsewhere, yet file was edited | Keep old changeset intact; add a new changeset. | Check checksums and synchronization plan across all environments. |

There is no single universally safe command for every partial state. Pick the recovery approach only after establishing the database's exact state.

## 9. Recovery Workflow When a Changeset Fails Mid-Way

### Step 1 — Prevent Concurrent Execution

Pause pipeline retries or upcoming deployments targeting that database. Check Liquibase locks and DBMS sessions. Never let a second process start before the first process's state is known.

### Step 2 — Preserve Evidence

Save logs, SQL preview, stack traces, `SQLState`, vendor codes, changelog artifact, and Liquibase version. Record failure timestamp, ID/author/path, and profile/context/label.

### Step 3 — Inspect History

Locate the exact ID/author/`FILENAME` tuple in `DATABASECHANGELOG`. Check whether a row exists, which `EXECTYPE`/checksum was recorded, and whether later changesets depend on it.

### Step 4 — Inspect the Real Database

Compare each statement in the changeset against physical objects and data. Check transaction behavior of the DBMS and specific statements.

### Step 5 — Choose the Target State

Decide whether to:

- Return to pre-state and rerun the changeset.
- Complete missing pieces to reach post-state.
- Forward-fix using a new changeset.
- Restore data/schema from backups or authoritative sources.

Do not mix multiple strategies in a single uncheckpointed operation.

### Step 6 — Execute Controlled Remediation

Test on a representative clone first. If manual SQL is required, log the script, operator, timestamp, and output. Use transactions if supported by the DBMS and statements; otherwise, break into steps and verify after each step.

### Step 7 — Reconcile Liquibase History

Only after verifying the database matches the state history is meant to represent should you adjust Liquibase state. Prefer letting a valid changeset run and record history through normal flow. If baselining or manual history synchronization is needed, scope strictly to the exact changesets/environment using supported mechanisms, preview the scope, and obtain approval.

`changelogSync` can mark pending changesets matching active filters as ran without executing them. It is a broad-scope baseline/reconciliation tool depending on config, not a patch for partial failures. Before using it, identify the exact set of changesets it will mark; never run it merely to clear pending status.

### Step 8 — Post-Recovery Verification

Run `validate`, `status --verbose`, inspect SQL preview if changesets remain pending, verify schema/data, and re-read history. Test the application and dependent consumers before reopening deployments.

## 10. When Can You Retry the Same Changeset?

Retrying is only safe when you understand the prior run's state and prove the operation will neither duplicate nor corrupt data.

### 10.1. Cases Where Retrying Is Safe

- The changeset has no successful history record.
- The transaction rolled back completely or side effects were reverted to pre-state.
- No partial data was written, or written data was handled with verification.
- The account, network, lock, or environmental cause was fixed.
- Changeset content remains unchanged relative to the target artifact.
- Tested on a representative database.

### 10.2. Cases Where You Should Not Retry Immediately

- Tables/indexes/constraints partially exist.
- DML might insert/update duplicates or overwrite valid data.
- The DBMS implicitly committed some statements.
- The changeset contains non-idempotent SQL.
- Another process is actively running migrations.
- History in another environment recorded the same changeset, yet checksum/path mismatches.
- You cannot determine which statements already committed.

### 10.3. Retrying Does Not Mean Arbitrary Re-Execution

Liquibase normally skips changesets recorded as succeeded. Without a history row, Liquibase sees the changeset as pending and runs it from the top. It does not automatically know whether the first statement from the prior run committed.

Therefore, retrying must be decided based on actual database state, not simply because Liquibase lists the changeset as pending.

## 11. Designing Changesets to Reduce Partial-Execution Risk

### 11.1. One Changeset Should Be One Understandable, Recoverable Unit

Separate changes with independent failure modes:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 050-create-order-archive-stage
      author: db-team
      changes:
        - createTable:
            tableName: order_archive_stage
            columns:
              - column:
                  name: order_id
                  type: BIGINT
                  constraints:
                    primaryKey: true

  - changeSet:
      id: 051-create-order-archive-index
      author: db-team
      runInTransaction: false
      changes:
        - sql:
            sql: CREATE INDEX CONCURRENTLY idx_order_archive_stage_archived_at ON order_archive_stage(archived_at);
~~~

This example illustrates separating table creation from non-transactional index creation. Before using in practice, ensure `archived_at` is added to the table in an appropriate changeset; this snippet focuses on transaction boundaries rather than being a deploy-ready complete changelog.

### 11.2. Do Not Bundle DDL and Long Backfills in One Changeset

If a single changeset creates a table, backfills millions of rows, and adds constraints, failing at the end leaves a hard-to-classify state. Split into phases:

1. Expand schema.
2. Backfill in batches with checkpoints.
3. Validate data.
4. Add constraints/indexes.
5. Contract after consumers switch over.

Each step has clear entry conditions and postconditions.

### 11.3. Use Preconditions to Guard Assumptions

Preconditions let Liquibase verify state before executing a changeset. Example:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 052-add-order-source
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: sales_order
      changes:
        - addColumn:
            tableName: sales_order
            columns:
              - column:
                  name: source_channel
                  type: VARCHAR(30)
~~~

The precondition here only guarantees the table exists. If you must verify the column does not exist yet, current types match, or data meets constraints, add further checks. Never rely on a weak precondition to assume the entire schema state is valid.

### 11.4. Idempotency and Resumability

For backfills, design so that they:

- Identify rows via stable keys or checkpoints.
- Process only incomplete rows.
- Can rerun without creating duplicate records.
- Log processed counts and errors.
- Do not overwrite newer valid updates.
- Can resume from a checkpoint after process interruption.

Not every DDL can be made idempotent with `IF NOT EXISTS`; an object sharing a name yet having the wrong definition still needs detection and repair.

## 12. Roles of runOnChange, runAlways, and Checksums

### 12.1. runOnChange Is Not a Partial-Retry Mechanism

`runOnChange` lets a changeset rerun when its content changes per checksum rules. It fits objects like views/procedures managed by their current definition. It is not a recovery tool for partially executed DDL/DML changesets.

If a changeset contains non-idempotent DML with `runOnChange` enabled, editing content can rerun statements over already-updated rows. Design semantics and rollbacks carefully.

### 12.2. runAlways Does Not Guarantee Safety

`runAlways` forces a changeset to run on every applicable update. If the payload is a non-idempotent insert or update, it can duplicate data or mutate records repeatedly. Never use `runAlways` "to make sure the rest of the changeset finishes".

### 12.3. Checksum Mismatch Is a Separate Issue

Checksums allow Liquibase to detect edits to a recorded changeset. They do not reveal which statements committed and do not describe actual object state.

- `clearCheckSums` lets Liquibase recalculate checksums per supported mechanism; it does not repair schema or data.
- `validCheckSum` allows accepting a specific checksum in intentional cases; it does not prove changes executed.
- Editing already-deployed changesets causes checksum mismatches and inconsistent histories across environments.

If a changeset succeeded in any environment, keep historical content intact and create a new changeset for fixes. If a changeset failed everywhere with zero successful history and no releases depending on it, editing source still requires coordination and verifying each database's state prior to re-release.

## 13. When Schema Is Complete Yet History Is Missing

This is the scenario most easily mishandled. The database may have reached post-state while Liquibase failed to write history due to connection loss at the end, or a DBA manually completed the remaining steps.

Before reconciling, prove:

1. All objects created/altered by the changeset have exact definitions.
2. All DML executed completely with no missing or duplicate rows.
3. Constraints/indexes/sequences/views/routines are valid.
4. No secondary statements in the changeset remain unexecuted.
5. Data was not unexpectedly altered post-migration.
6. Dependent changesets can run safely.
7. All environments were checked so no checksum/path conflicts arise.

If the final state is not yet reached, complete or restore the database first. Once final state is fully achieved, choose a history-recording mechanism based on your Liquibase version and deployment policy. Never run broad `changelogSync` in production without knowing which other pending changesets it will mark.

### 13.1. Why Is MARK_RAN Not a Default Fix?

`MARK_RAN` fits a pre-defined business condition: if the change already exists and satisfies the contract, Liquibase records the changeset without re-running its payload. However, if you only check `tableExists` while columns are missing, data isn't backfilled, or indexes aren't built, history marks an incomplete state as done.

When using `MARK_RAN` in reconciliation, preconditions must verify the full target post-state, not a single superficial sign. Test that condition against a clean database, a manually remediated database, and other environments.

## 14. When History Contains the Changeset Yet Actual Schema Is Missing It

A changeset recorded in history while objects are missing usually points to an event **after** Liquibase recorded it, such as:

- A DBA or another script dropped/altered the object.
- A database restore was out of sync with the history table.
- Another migration branch modified the object.
- Schema drift from out-of-pipeline changes.
- History was manually synced without verifying state.

Workflow:

1. Verify the exact database/schema and history row.
2. Check checksum, execution type, timestamp, and deployment ID if available.
3. Inspect audit logs, DDL logs, or DBA activity.
4. Compare actual schema against expected changelog state.
5. Identify affected consumers and data.
6. Create a new remediation changeset or restore from backup if data was lost.
7. Keep released history intact; never delete history rows to force a rerun.

If objects are missing due to restoring to an earlier point in time, check whether both history and the rest of the database were restored to the exact same point. Never mix history from a newer database with schema from an older database.

## 15. Actions That Easily Corrupt History

| Action | Actual Effect | Risk When Misused |
|---|---|---|
| `changelogSync` | Marks pending changesets matching current filters as ran without executing them. | Can skip unapplied changesets. |
| `clearCheckSums` | Clears stored checksums so Liquibase recalculates them per supported mechanism. | Can mask changelog tampering if uninvestigated. |
| `validCheckSum` | Accepts a specified checksum for a changeset. | Does not fix broken objects/data. |
| `MARK_RAN` | Records changeset as ran when precondition takes that branch. | Can mark incomplete steps if precondition is weak. |
| `runOnChange` | Reruns changeset when checksum changes per rules. | Can repeat DML or alter definitions unintentionally. |
| `runAlways` | Runs changeset on every applicable update. | Can duplicate data or repeat side effects. |
| Direct edits to `DATABASECHANGELOG` | Alters history metadata. | History stops reflecting true deployment reality. |
| Deleting `DATABASECHANGELOGLOCK` | Manipulates lock state. | Can allow concurrent migrations while an old process still runs. |

These commands have legitimate uses, yet must be tied to a clear objective, reviewed scope, and schema/data evidence. Never use them as a "reset" button when Liquibase errors.

## 16. Real-World Scenarios

### Scenario A — Table Creation Succeeded, Index Creation Failed

**Symptom:** first run failed creating index; next run says table already exists; history lacks the changeset.

**Investigation:** inspect table, columns, constraints, data, and indexes; read SQL/DBMS logs to see which statements committed.

**Resolution:** if the table and data hold nothing worth keeping, restore exact pre-state and retry the changeset after fixing the cause. If meaningful data exists, plan completing the index and reconciling history under control. Never use `MARK_RAN` just because the table exists.

### Scenario B — Backfill Updated Only Part of the Rows

**Symptom:** a subset of rows has the new value, the rest remain `NULL`; changeset is pending.

**Investigation:** check batch/checkpoint state, expected row counts, filter predicates, transactions, and data sources.

**Resolution:** if the update can resume safely, run a job/changeset targeting only unprocessed rows. If wrong values were written, use before-images/audit logs to repair. Never rerun a full unguarded update that could overwrite valid newer changes.

### Scenario C — Concurrent Index Exists but Is Invalid

**Symptom:** PostgreSQL catalog lists the index name, yet the query planner ignores it; changeset has no history row.

**Investigation:** check `pg_index.indisvalid` and `indisready`, index creation errors, and competing sessions.

**Resolution:** per DBMS documentation, confirm zero dependencies; drop the invalid index if appropriate and rebuild it, or run controlled remediation. Verify the index is valid before reconciling history.

### Scenario D — History Exists Yet Column Was Dropped

**Symptom:** Liquibase reports the changeset already ran, while the application throws column not found.

**Investigation:** verify database/schema, DDL audit trails, restore history, and out-of-pipeline actions.

**Resolution:** if the column was dropped unintentionally, create a new changeset recreating the column and restoring data from an authoritative source. Never delete the old changeset's history to rerun it.

### Scenario E — Pipeline Timed Out Yet Migration May Have Committed

**Symptom:** job timed out or connection reset; next run shows the changeset pending.

**Investigation:** inspect server logs, sessions, objects/data, and history. Determine whether the timeout occurred before or after commit.

**Resolution:** retry only after proving prior side effects rolled back or were handled. If commit outcome is uncertain, prioritize database state inspection and reconciliation.

## 17. Verified Hands-On Lab

**Context:** a PostgreSQL lab database contains `sales_order`. Liquibase needs to create an archive staging table, copy archived orders, and create an index concurrently. The goal is observing state when a changeset executes partially.

### Phase A — Preparation

1. Create an isolated lab database and synthetic order data.
2. Write a changelog with separate changesets for creating the staging table and creating the index.
3. Configure the index changeset with PostgreSQL-appropriate SQL if concurrent build is required.
4. Run `validate` and SQL preview to inspect statements.
5. Record source row counts and initial schema.

### Phase B — Controlled Failure Injection

1. In the lab environment, induce an index-build failure or intentional error in the later step.
2. Run Liquibase and save logs.
3. Check whether the changeset was recorded in `DATABASECHANGELOG`.
4. Inspect the staging table, row count, and index state in system catalogs.
5. Check whether the lock was released or a process is still running.

### Phase C — Recovery

1. Classify the database as pre-state, partial-state, or post-state.
2. Choose either restoring pre-state or completing post-state.
3. If using manual SQL, save the script and verify each step.
4. Re-run Liquibase only after confirming retrying is safe.
5. Verify history, objects, index validity, and row counts.

### Phase D — Comparing Transaction Behavior

1. Run a similar changeset using default transactions on a supporting DBMS.
2. Trigger an error between statements in the lab.
3. Compare schema/data before and after transaction rollback.
4. Re-run with `runInTransaction: false` and observe remaining side effects.
5. Document differences and build a runbook per change type.

**Pass criteria:** able to explain why history omits a changeset while database side effects persist; distinguish transaction rollback from implicit commit/non-transactional DDL; verify schema, data, indexes, and locks; and select a recovery plan prior to retrying.

## 18. Checklist for Handling Partial Changesets

- [ ] Halted pipeline retries and checked whether any migration process remains active.
- [ ] Recorded exact database, schema, changelog artifact, Liquibase version, and changeset ID/author/path.
- [ ] Read history and execution types; did not assume failures always write `FAILED` rows.
- [ ] Checked `DATABASECHANGELOGLOCK` and DBMS sessions before releasing locks.
- [ ] Identified `runInTransaction`, transaction scope, and DBMS DDL behavior.
- [ ] Reconciled every statement against physical objects and data.
- [ ] Verified constraints, index validity, sequences, views, routines, and grants where relevant.
- [ ] Checked whether DML could have partially run or would duplicate on retry.
- [ ] Clearly selected pre-state, post-state, or target recovery state.
- [ ] Tested the plan on a representative clone.
- [ ] Did not edit changesets that already succeeded in other environments.
- [ ] Did not use `MARK_RAN`/`changelogSync` just to clear pending status.
- [ ] Did not delete or edit history/lock rows directly to clean up errors.
- [ ] Reconciled history only after proving schema/data reached the matching state.
- [ ] Ran `validate`, `status`, SQL preview, and application tests after recovery.
- [ ] Saved logs, repair SQL, operator identity, and post-check results.

## 19. Self-Check Questions

1. Why can a changeset fail while the database still retains partial changes?
2. How does Liquibase handle changeset transactions by default when supported by the DBMS?
3. What risks does `runInTransaction: false` increase?
4. How does implicit DDL commit affect retries?
5. Why does the absence of a row in `DATABASECHANGELOG` not prove the database remained unchanged?
6. Why does the presence of a history row not prove the current schema is still valid?
7. What can `EXECTYPE` tell you, and what can it not tell you?
8. Does `DATABASECHANGELOGLOCK` protect against manual DDL executed outside Liquibase?
9. Before retrying a pending changeset, which objects and data must be inspected?
10. When is it safe to retry the same changeset after fixing an error?
11. Why is a `tableExists` precondition insufficient to mark a multi-step changeset as completed?
12. Are `runOnChange` and `runAlways` mechanisms for resuming partially executed changesets?
13. Does `clearCheckSums` fix schema or data?
14. Why can unrestricted `changelogSync` corrupt history?
15. When schema reached post-state yet history is missing, what must be proven prior to reconciliation?
16. If history exists yet objects are missing, in what direction should you investigate?

## Conclusion

Partial changeset execution occurs when **database transaction/DDL state and history-recording timing fail to reflect a single atomic outcome**. When encountering an error, preserve evidence, check processes and locks, read history, and inspect every object and dataset directly. Retry only after proving prior side effects rolled back or were repaired; reconcile history only when the database truly matches the state history represents. Designing small changesets, understanding DBMS transactions, using strong preconditions, and building resumable backfills help **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** operate reliably when migrations are interrupted.
