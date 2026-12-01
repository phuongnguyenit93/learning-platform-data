# Choosing Rollback, Forward Fix, or Data Recovery When Incidents Occur

A migration was just deployed and the system starts failing: the application cannot read the new column, a constraint rejects a write flow, a backfill updated the wrong rows, or DDL severely slows down queries. Operations must decide whether to **roll back the changeset**, **forward-fix with a new migration**, or **restore data from backup/point-in-time recovery (PITR)**. Choosing poorly can lose new data, break Liquibase history, leave application versions incompatible, or put the system into an even worse state.

This lesson belongs to the **Safe Deployments** chapter of the `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` module. The module focuses on managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson provides a decision framework during incidents, covering how to assess schema and data reversibility, execute verified Liquibase rollbacks, write forward fixes, and recover data while preserving operational evidence.

## 1. Three Remediation Paths and Their Distinct Goals

Three options are often discussed together yet solve three distinct problems:

| Path | Goal | When Suitable | What Must Be Proven |
|---|---|---|---|
| **Rollback** | Reverse one or more changesets to return schema/data to a prior state. | Safe rollback exists, scope is clear, apps and data do not yet rely on new changes. | Rollback genuinely restores desired state without destroying post-deploy data. |
| **Forward fix** | Add a new changeset to repair the current state toward the right target. | Migration is already in use, rollback is hazardous, new data exists, or compatibility must be preserved. | Fix applies cleanly to actual state across environments with post-condition checks. |
| **Data recovery (restore/PITR)** | Restore the database or data to a known backup/point in time. | Data broadly deleted/overwritten, logic corrupted, impossible to reconstruct via compensating migration. | Recovery point, consistency, post-recovery data, and dependent system sync plan are clear. |

There is no default option that is always best. A minor schema bug can be forward-fixed in minutes; accidentally deleting millions of records may require PITR; a fresh change with no traffic and a tested rollback can roll back safely.

### 1.1. Distinguish Application Rollback from Database Rollback

Rolling back the application binary and rolling back the schema are two separate actions:

- **Application rollback:** redeploying the previous binary/container version.
- **Database rollback:** reversing schema or data changes.
- **Full release rollback:** coordinating both in a compatible sequence.

If the old application version does not understand the new column or the new version requires it, rolling back only the application may still fail. Conversely, rolling back the database while the new binary still runs breaks new queries.

Therefore, evaluate the schema contract across **the old application version, the new application version, and the database state** before choosing an action.

## 2. First Actions When an Incident Occurs

Before running rollback, update, or restore, stabilize the situation and gather evidence. A hasty emergency command without information can erase root-cause clues.

### 2.1. Halt Further Impact

1. Pause automated migration pipelines and uncontrolled retries.
2. Identify the affected release, changesets, commits, and databases.
3. If a migration is still running, determine whether the process is active or stopped; never force-release locks without verifying.
4. If bad data is actively being written, consider temporarily halting the affected write flow or enabling maintenance mode per incident procedure.
5. Keep applications and databases observable; record start time, scope, and symptoms.

Never stop the database or drop objects based solely on a single error message. Some DDL may have committed before Liquibase wrote history; inspect the real state directly.

### 2.2. Gather Current State

Record at minimum:

- Database engine/version, database/schema, and environment.
- Application versions before and after the release.
- Liquibase version, JDBC driver, and changelog artifact.
- Relevant changesets: ID, author, filename/logical path, execution type, and checksum.
- `DATABASECHANGELOG` entries and `DATABASECHANGELOGLOCK` status.
- Executed SQL, application logs, database logs, and failure timestamp.
- Actual schema, affected data, row counts, and related consumers.
- Latest backup, WAL/binlog/archive logs, and PITR capability.

Secrets must be redacted from logs and reports. Never copy passwords or tokens into incident tickets.

### 2.3. Classify the Failure Category

| Incident Category | Examples | Initial Investigation Path |
|---|---|---|
| Schema | Missing column, wrong type, constraint creation failed. | Schema metadata, SQL, and changesets. |
| Data | Bad backfill, accidental delete, duplicate data. | Row scope, audit trails, transaction logs, data clones. |
| Performance/availability | Long locks, index build blocking, replication lag spike. | Query/lock monitors, execution plans, DBMS logs. |
| Compatibility | Old binary fails on new schema. | Running app versions, contracts, and deploy order. |
| Migration state | Partially failed changeset, history out of sync with schema. | DATABASECHANGELOG, EXECTYPE, DDL transaction behavior. |

Never apply one cure-all across every category. Rolling back a DDL changeset will not restore overwritten data rows; restoring a database will not fix an incompatible binary.

## 3. General Decision Tree

~~~mermaid
flowchart TD
    A[Post-migration incident] --> B[Halt retries and gather state]
    B --> C{Severe data loss or corruption?}
    C -->|Yes| D{Reliable backup/PITR and clear recovery scope?}
    D -->|Yes| E[Plan restore and sync dependent systems]
    D -->|No| F[Preserve evidence, identify recoverable data sources]
    C -->|No| G{Is rollback safe and tested?}
    G -->|Yes| H{Do apps/data already depend on new schema?}
    H -->|No| I[Preview and execute controlled rollback]
    H -->|Yes| J[Evaluate forward fix or compatible rollback path]
    G -->|No| K[Design forward-fix changeset]
    J --> K
    K --> L[Test on representative clone]
    I --> M[Verify schema, data, history, and apps]
    E --> M
    F --> M
    L --> M
    M --> N[Monitor and document incident outcome]
~~~

This is a decision framework, not an automated rule. Incident severity, RPO/RTO requirements, recoverability, and decisions from the incident commander/DBA may alter the chosen path.

## 4. When Should You Roll Back?

Rollback is appropriate when a changeset can be reversed predictably and the new state has not yet become the foundation for other data or applications.

Typical prerequisites:

- Changeset has an explicit rollback or a change type with Liquibase-supported automatic rollback.
- Exact scope of changesets to revert is known.
- Rollback SQL has been previewed and tested on a representative database.
- Post-migration data will not be lost or has a preservation plan.
- Applications have stopped using the new schema or can revert to a compatible version.
- No subsequent dependent changesets are actively in use.
- Appropriate backup/restore point exists for the risk level.

Example of adding an index not yet relied upon by applications:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 021-add-customer-email-index
      author: db-team
      changes:
        - createIndex:
            tableName: customer_record
            indexName: idx_customer_email
            columns:
              - column:
                  name: email
      rollback:
        - dropIndex:
            tableName: customer_record
            indexName: idx_customer_email
~~~

Rolling back this index may be reasonable if the index was just created, has no special dependencies, and dropping it causes no operational issues. For large indexes, dropping still requires assessing locks and query impact. Change type names and rollback support must be verified on the target DBMS/version.

### 4.1. Automatic Rollback vs Custom Rollback

Liquibase can auto-generate rollbacks for clearly reversible change types—for instance, adding a column can reverse by dropping it. However, not every change has automatic rollback:

- `insert` can reverse via delete only if inserted rows are uniquely identifiable.
- `update` typically cannot restore old values without a saved before-image.
- `delete` cannot reconstruct deleted rows without source data.
- `dropTable` cannot rebuild lost data from table definition alone.
- Custom SQL may have no automatic rollback.
- Some DDL behaves differently across DBMSs or does not run inside transactions.

When needed, declare a custom rollback in the changeset or write explicit rollback SQL. Rollback must accurately reverse the changeset's effect—never assume "running the inverse statement is enough."

### 4.2. Why Can Rollback Lose Data?

Suppose a changeset adds `preferred_language`, and the new application starts writing values into it. Rolling back via `dropColumn` destroys all values written during that window.

Before rolling back, ask:

1. Has new data been written to the object?
2. Can that data be exported/copied somewhere safe?
3. Can the old binary run while the column remains present?
4. Can we roll back only the application first while temporarily keeping the expanded schema?
5. Have other consumers begun depending on the object?

If you cannot answer these, do not perform a destructive rollback merely to make the schema resemble an old snapshot.

## 5. Using Liquibase Rollback Commands Safely

Liquibase supports rollback scopes such as by tag, by date, or by changeset count depending on version and CLI/API usage. Common commands include:

- `rollback --tag=<tag>`: rolls back changesets applied after the specified tag.
- `rollback-count --count=<n>`: rolls back the most recent changesets within supported scope.
- `rollback-to-date --date=<timestamp>`: rolls back to a timestamp.
- Other specific rollback commands depending on version/edition.

Command names and flags have evolved across Liquibase versions. Check `liquibase --help` and documentation for your exact project version; never copy commands from a different version directly into production.

### 5.1. Using Tags as Release Markers

You can tag once a release is verified:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 020-release-2026-11
      author: release-team
      changes:
        - tagDatabase:
            tag: release-2026-11
~~~

Or use the CLI tag command for your Liquibase version. Understand where database tags sit in history and how rollback commands treat that boundary. Test on a sandbox database before treating tags as production rollback points.

A tag is a **history marker**, not a backup. It contains no recoverable data and does not guarantee every changeset after the tag has a safe rollback.

### 5.2. Previewing Rollback Before Execution

Workflows should include generating rollback SQL for review:

~~~bash
liquibase --changelog-file=db/changelog/master.yaml rollback-sql --tag=release-2026-11
~~~

This is a generic CLI illustration; verify command syntax and options for your version. Inspect all generated SQL, especially:

- Are there DROP TABLE, DROP COLUMN, DELETE, or truncate statements?
- Does it accurately restore constraints/indexes/views?
- Must any operations run outside a transaction?
- Does it affect objects/data created after the release?
- Are any custom rollbacks missing or un-generatable?

If rollback preview fails to generate SQL because a changeset lacks a rollback, that is a signal to design another approach. Never ignore preview errors and guess the SQL.

### 5.3. Never Choose Rollback Count by Guesswork

`rollback-count` reverts the most recent changesets in history order—not necessarily "one feature" or "one commit." If multiple teams release together, unrelated changesets may sit behind the faulty one.

Before using count-based rollback:

- Read DATABASECHANGELOG and execution order.
- Check whether subsequent changesets have dependencies.
- Check if a tag or other scope expresses the release boundary more cleanly.
- Generate SQL preview and inspect every statement.

Never manually delete rows from DATABASECHANGELOG to simulate a rollback. Liquibase requires history and schema consistency; editing history does not undo already-executed SQL.

## 6. When Should You Forward-Fix?

Forward fixing is typically appropriate when:

- The migration is already in production with live traffic using the new schema.
- Rollback would delete post-deploy data.
- Old changesets lack rollbacks or have unreliable rollbacks.
- DDL committed partially and the database must be repaired from its current state.
- A manual hotfix was applied and needs to be reconciled into history.
- Old and new application versions run concurrently and schema compatibility must be preserved.
- Data logic must be fixed by transitioning the current state to the valid target state.

A forward fix is a **new changeset** describing a transition from the actual current state to the desired target state. Never edit already-deployed changesets to rewrite the past.

### 6.1. Forward-Fix Example for a Wrong Column Type

Suppose an old changeset created `customer_record.email VARCHAR(80)` and already ran. A hotfix altered the production column to `VARCHAR(255)`, unrecorded in the changelog. The team confirms 255 is the desired state.

Add a new changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 022-normalize-customer-email-length
      author: db-team
      preConditions:
        - onFail: HALT
        - onError: HALT
        - tableExists:
            tableName: customer_record
        - columnExists:
            tableName: customer_record
            columnName: email
      changes:
        - modifyDataType:
            tableName: customer_record
            columnName: email
            newDataType: VARCHAR(255)
~~~

This example represents the normalized state. On production where it is already 255, verify modifyDataType behavior when run on an already-matching type, specific DBMS, and generated SQL. You may need a baseline strategy or extra conditions to avoid redundant DDL. Never assume existence-only preconditions distinguish old vs new data types.

On staging where it is still 80, the changeset upgrades it to 255. On a fresh database, the migration chain creates 80 then alters to 255; if fresh installs should create 255 directly, preserve released changeset history and verify the final result. This illustrates how environments starting from different states must converge.

### 6.2. Forward-Fix Example for Corrupted Data

Suppose an earlier changeset mistakenly normalized `status` for a customer segment. Do not re-run the old changeset after adding a WHERE clause or deleting history rows. Author a new data-fix changeset with:

- Precise predicates identifying affected rows.
- Authoritative source data to restore values.
- Expected row count and a halt threshold if exceeded.
- Before-image or audit logging for traceability.
- Batch sizing and lock planning for large tables.
- Post-conditions verifying row counts, values, and invariants.

Illustrative SQL assuming a pre-built and verified recovery table:

~~~sql
UPDATE customer_record c
SET status = b.previous_status
FROM customer_status_before_image b
WHERE c.id = b.customer_id
  AND c.status = 'SUSPENDED_BY_BAD_RELEASE';
~~~

This uses PostgreSQL syntax and is valid only if the before-image table holds accurate data linked to the faulty release and the predicate avoids touching rows legitimately in that status. In practice, check counts before and after update, keep recovery source tables immutable, and retain audit logs. Never use example literal statuses on real data.

## 7. When Is Backup or PITR Data Recovery Needed?

Restore/PITR is typically considered when data has been:

- Widely deleted or overwritten without a before-image.
- Incorrectly transformed such that original values cannot be reconstructed.
- Lost due to destructive DML/DDL operations.
- Unintentionally altered across multiple intricately related tables.
- Subject to physical/logical corruption or needing recovery to a consistent point.

**A backup is a copy of data; PITR is the ability to recover to a specific point in time using backups plus transaction logs** (e.g., WAL in PostgreSQL, binlogs in MySQL, or equivalent DBMS mechanisms).

### 7.1. Full Database Restore vs Selective Recovery

| Approach | Meaning | Risks/Costs |
|---|---|---|
| Full restore | Restore the entire database to a backup/timestamp. | Loses all valid changes after the target point; downtime and consumer re-sync. |
| PITR to a new database | Recover a clone to just before the incident for extraction or inspection. | Requires extra disk space and comparison/merge steps. |
| Selective data recovery | Extract specific tables/rows from a restored clone back into production. | Hard to preserve FKs, sequences, triggers, ordering, and cross-table consistency. |
| Logical export/import | Export scoped data/objects from a backup or replica. | Requires mapping, encoding, constraint handling, and conflict resolution. |
| Compensating migration | Create a new changeset repairing bad data from a trusted source. | Infeasible if original data is lost with no recovery source. |

Full database restore preserves internal consistency more easily than selective recovery, but sacrifices valid transactions after the recovery point. Selective recovery saves newer data yet is far more complex and demands deep understanding of table relationships.

### 7.2. RPO and RTO

- **RPO (Recovery Point Objective):** maximum tolerable data loss, usually expressed as a time interval.
- **RTO (Recovery Time Objective):** target time to restore service availability.

For example, a 5-minute RPO means the organization aims to lose at most 5 minutes of data; a 30-minute RTO means aiming to restore service within 30 minutes. These are targets requiring verification via drills, not automatic guarantees from merely having backups.

PITR only meets the target RPO if backups, archive logs/WAL/binlogs, and recovery procedures are unbroken. RTO depends on database size, restore speed, verification steps, and dependent systems.

### 7.3. Restore Can Create Two Divergent Timelines

Suppose the database is restored to 10:00, while the system had processed orders through 10:20. After restore:

- Liquibase changesets executed after 10:00 may vanish from history.
- Schema/data revert to the earlier state.
- Applications or external systems may still hold transaction records up to 10:20.
- Message queues, caches, search indexes, object storage, and payment providers will not automatically rewind to the same point.

Thus, database restore is never an isolated step. Plan **reconciliation** for transactions and external systems, determining what must be replayed, discarded, or reconciled.

## 8. Comparing Rollback, Forward Fix, and Restore by Criteria

| Criterion | Rollback | Forward Fix | Restore/PITR |
|---|---|---|---|
| Preserves historical changesets? | Yes, Liquibase updates history per rollback; old files untouched. | Yes; adds a new changeset. | History reverts to recovery point; post-point records may disappear. |
| Post-deploy new data | Risks loss if rollback drops/overwrites. | Can be preserved if fix is properly designed. | Post-point data may be lost; needs replay/reconciliation. |
| Needs rollback definition? | Usually requires verified auto/custom rollback. | No need to revert old changesets, but needs state-repair plan. | Requires backups/PITR and DBMS restore procedures. |
| Suits destructive DML deletes/overwrites? | Only if before-image or full reversal data exists. | Yes if source and repair predicates are clear. | Commonly chosen when un-reconstructible data is lost. |
| Impact scope | Changesets/objects within rollback scope. | Objects targeted by the fix. | Entire database or selected dataset. |
| Speed | Can be fast, though large DDL still takes time. | Depends on fix; can be batched. | Can be slow on large databases. |
| Primary risk | Data loss or app incompatibility. | Incomplete coverage of real states or extra drift. | Losing valid post-point transactions and external drift. |

## 9. Designing Rollback When Authoring Changesets

Rollbacks must be evaluated before release—not invented under pressure during an outage.

### 9.1. Categorizing Changesets by Reversibility

| Change Type | Rollback Feasibility | Design Considerations |
|---|---|---|
| Create index | Usually droppable. | Assess locks and query performance impact when dropping. |
| Add nullable column | Droppable at schema level. | Any data written to the column will be lost. |
| Add NOT NULL constraint | Constraint can be dropped. | Verify apps do not rely on the new constraint. |
| Rename column | Reversible if no consumers depend on new name. | Rolling deployments and version compatibility. |
| Modify data type | Reversible if data fits old type. | Check overflow, truncation, precision, and edge values. |
| Insert reference data | Deletable if keys are clear and unreferenced. | Do not delete values already referenced by apps. |
| Update business data | Usually hard to reverse. | Capture before-image, audit trail, or old-value mapping. |
| Delete data | Not self-recoverable. | Back up, export beforehand, or use soft deletes. |
| Drop table/column | Usually unrecoverable from changelog alone. | Backup/PITR or retain transitional structures. |
| Custom SQL | Depends on logic. | Write explicit rollback and test on a clone. |

### 9.2. Custom Rollback Example with Before-Image

If you must update values while preserving rollback ability, capture old values into an audit/backup table tagged by release ID before updating. Perform the update only after capturing successfully:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 030-normalize-customer-status
      author: db-team
      changes:
        - sql:
            sql: >
              INSERT INTO customer_status_before_image
                (release_id, customer_id, previous_status)
              SELECT 'release-030', id, status
              FROM customer_record
              WHERE status = 'enabled';
        - sql:
            sql: >
              UPDATE customer_record
              SET status = 'ACTIVE'
              WHERE status = 'enabled';
      rollback:
        - sql:
            sql: >
              UPDATE customer_record c
              SET status = b.previous_status
              FROM customer_status_before_image b
              WHERE b.release_id = 'release-030'
                AND c.id = b.customer_id;
~~~

This example uses PostgreSQL syntax; UPDATE FROM varies on other DBMSs. Use appropriate unique keys/transactions so before-images are recorded once without duplication on retries; scope strictly by release and retain audit tables long enough. This rollback must also account for application updates to status after migration: overwriting back to old values can erase legitimate subsequent business changes.

A practical refinement stores changed_at, version, or a current-value guard before restoring. Do not use a before-image rollback if you cannot distinguish release edits from post-release business updates.

### 9.3. Not Every Transaction Can Reverse DDL

Some DBMSs support transactional DDL for many statements; others auto-commit DDL or disallow certain commands inside transactions. PostgreSQL has exceptions like `CREATE INDEX CONCURRENTLY`; MySQL implicitly commits most DDL. Behavior varies by DBMS/version and change type.

Never assume `runInTransaction=true` makes every migration atomic. Inspect generated SQL, target DBMS, and documentation. If a changeset contains multiple steps, consider splitting it so partial states are easier to detect and fix.

## 10. Safe Rollback Procedure

### Step 1 — Determine Scope and Dependencies

Read `DATABASECHANGELOG` to identify changesets executed after the target tag or point. Check whether subsequent changesets belong to other teams, have dependent views/constraints, or have new data using those objects.

### Step 2 — Inspect Rollback Definitions

Read the changelog and custom rollbacks. Determine which change types auto-roll back, whether rollback deletes data, and whether native SQL needs special handling.

### Step 3 — Generate SQL Preview

Run the rollback SQL command appropriate for your Liquibase version. Read every generated SQL statement, verifying schema, filters, contexts/labels, and target database.

### Step 4 — Test on a Representative Clone

Clone the database or use staging with equivalent data. Run rollback and verify:

- Prior schema/objects are restored.
- Data that must be preserved remains intact.
- Foreign keys, indexes, views, triggers, and sequences work.
- Target application version runs cleanly.
- Liquibase history reflects rollback accurately.

### Step 5 — Schedule Window and Safeguard Data

If rollback involves heavy DDL or data changes, notify owners, pause affected writes, take a backup/restore point, and prepare verification queries.

### Step 6 — Execute and Monitor

Run rollback with appropriate credentials while watching locks, elapsed time, SQL errors, replication lag, and application health. If rollback fails mid-way, stop and inspect actual schema/history before retrying.

### Step 7 — Verify Post-Conditions

Run `status`, inspect `DATABASECHANGELOG`, diff schema, query data, and run smoke tests. Archive logs and results in the incident record.

## 11. Safe Forward-Fix Design Procedure

A forward fix transitions from the current state, so you must understand that state in every environment.

1. Reconcile changelog, history, and physical schema.
2. Identify which environments received the faulty migration, hotfix, or partial DDL.
3. Author a new changeset with a new ID/author/path.
4. Use preconditions to guard essential assumptions; when state mismatches, prefer HALT to investigate.
5. For data repairs, quantify target rows and save a recovery source before updating/deleting.
6. Verify idempotency and retry behavior.
7. Test against fresh databases, databases with prior migrations, and clones simulating the faulty state.
8. Run `validate`, `status --verbose`, SQL preview, and application tests.
9. Release in compatible sequence, verifying history/schema/data afterward.

### 11.1. Preconditions Must Be Strong Enough

A `tableExists` precondition only proves the table exists. It does not verify column types, constraints, indexes, or data. If a forward fix relies on specific column states, check metadata with appropriate preconditions or DBMS-specific SQL checks.

Never use `MARK_RAN` just to skip an unexpected state. When a condition fails and the root cause is unknown, `HALT` keeps the database in an investigable state.

### 11.2. Split Large Backfills into Multiple Steps

On large tables, a single DML changeset can hold long locks, generate heavy WAL/binlogs, and hurt replication. Instead:

- Add nullable columns or new structures.
- Backfill in checkpointed batches.
- Verify processed counts and completeness.
- Switch applications to read/write the new structure.
- Add constraints once data is valid.
- Remove old columns in a later release.

If using Liquibase to orchestrate, define maximum runtime per changeset, transaction scope, retries, and resume logic. For long backfills, a dedicated application/worker job often fits better than blocking startup migrations.

## 12. Safe Restore/PITR Procedure

Restoring requires its own runbook because it can impact the entire database and external systems recording transactions.

### Step 1 — Choose Recovery Target

Identify the timestamp immediately before the faulty operation or a known-good backup. Verify the backup chain, continuous archive logs/WAL/binlogs, and ability to recover to that exact point.

### Step 2 — Recover into an Isolated Environment

Whenever possible, restore to a new database or separate instance first. Never overwrite production before verifying:

- The database opens cleanly without corruption.
- Schema and `DATABASECHANGELOG` match the target timestamp.
- Affected data has returned.
- Related tables maintain consistent relationships.
- Data needed from after the recovery point can be extracted.

### Step 3 — Decide Full Restore vs Selective Recovery

Full restore suits cases requiring whole-database consistency where losing/replaying post-point transactions is acceptable. Selective recovery fits when only a slice of data is corrupted and can be safely merged, provided FKs, sequences, triggers, audits, and dependent tables are checked.

### Step 4 — Plan for Post-Point Transactions

Reconcile external transaction records such as payment providers, message brokers, event stores, file/object storage, and business logs. Determine which transactions to replay, discard, or reconcile to avoid duplicates.

### Step 5 — Synchronize Application and Migrations

Applications must be compatible with the restored schema. If history rewinds prior to the faulty changeset, pipelines may see those changesets as pending. Re-run only after verifying schema/data and choosing an appropriate rollback or forward-fix path.

### Step 6 — Cut Over Traffic and Monitor

Cut over per runbook, checking connections, privileges, schema, history, smoke tests, queues, and replication. Monitor business errors and reconcile data throughout the post-recovery window.

## 13. What Not to Do During an Incident

| Hasty Action | Why Dangerous | Controlled Approach |
|---|---|---|
| Deleting `DATABASECHANGELOG` rows to re-run Liquibase | History loses sync with real schema; SQL may duplicate or corrupt data. | Reconcile schema/history and author remediation or restore. |
| Editing already-deployed changesets | Checksums/history stop reflecting prior content. | Keep old changesets intact; add a new changeset. |
| Running `clearCheckSums` to silence errors | Does not fix schema/data; masks changelog drift. | Investigate checksum mismatch and apply proper fix. |
| Running `changelogSync` to skip a broken changeset | Marks changeset executed without running its changes. | Sync baselines only after verified reconciliation and approval. |
| Count-based rollback without reading history | May revert another team's changesets or dependent changes. | Identify boundary, preview SQL, and review scope. |
| Dropping columns immediately to roll back | Can destroy data written by apps. | Export/back up, assess consumers, and forward-fix if needed. |
| Restoring production directly without testing | May lose valid post-point transactions or pick wrong backup. | Test restore, reconcile, and prepare cutover. |
| Retrying failed migrations repeatedly | Auto-committed DDL can leave partial objects behind. | Inspect schema/history before every retry. |
| Rolling back only application binaries | Old binaries may be incompatible with new schema, or vice versa. | Check app/schema compatibility matrix. |
| Assuming backup success equals tested restore | Backups may miss logs or fail recovery. | Rehearse restores and measure RPO/RTO. |

## 14. Combining Rollback with Expand–Migrate–Contract

For breaking changes, the best way to reduce data rollback needs is designing staged migrations.

Example renaming `customer_name` to `display_name`:

1. **Expand:** add `display_name`, keep `customer_name`.
2. **Deploy compatible code:** app reads new column if present while supporting old column; optionally dual-write temporarily.
3. **Migrate:** backfill `display_name` from `customer_name`, verify counts and values.
4. **Switch:** all consumers move to `display_name`.
5. **Observe:** monitor queries, errors, and jobs still reading the old column.
6. **Contract:** drop `customer_name` via a new changeset after confirming zero consumers remain.

If the new application release fails in phase 2, binaries can roll back while keeping the expanded schema. Once contracted and the old column is dropped, rolling back old binaries becomes unviable without restoring the column/data. That is why contract usually lands in a later release after proof is gathered.

~~~mermaid
flowchart LR
    A[Old schema] --> B[Expand: add new column]
    B --> C[Deploy compatible app]
    C --> D[Backfill and verify]
    D --> E[Switch consumers to new column]
    E --> F[Observe zero old consumers]
    F --> G[Contract: drop old column]
~~~

## 15. Coordinating Decisions in Incident Response

Database incident decisions should not fall solely on the changeset author under high pressure. Typical roles needed:

| Role | Responsibility |
|---|---|
| Incident commander | Sets severity, priorities, decision authority, and cutover timing. |
| Database owner/DBA | Assesses DBMS health, locks, backups, transactions, and restore options. |
| Migration owner | Reads changelog/history, designs rollback or forward fix. |
| Application owner | Verifies binaries, consumers, traffic, and schema compatibility. |
| Data/business owner | Confirms which data is valid, corrupted, must be retained, or reconstructed. |
| Platform/SRE | Coordinates pipelines, secrets, monitoring, and infrastructure recovery. |

For data-destructive actions or production restores, follow organizational incident approval protocols. Record who decided, rationale, timestamps, executed commands, and outcomes.

## 16. Verified Practice Exercises

**Context:** A release added `preferred_language` to the customer table. The new application already wrote data into this column; afterward, a compatibility bug with older clients was discovered.

### Phase A — Evaluate Rollback

1. Inspect the add-column changeset and its rollback definition.
2. Count rows where `preferred_language` is non-NULL.
3. Identify which binaries/consumers read or write the new column.
4. Generate rollback SQL and check whether `DROP COLUMN` appears.
5. Decide whether rolling back the column would lose data.

### Phase B — Design Forward Fix

1. Create a new changeset adjusting how the application uses the column, or add a compatibility view/logic if appropriate.
2. Keep the already-deployed changeset untouched.
3. Write preconditions checking required tables/columns and state.
4. Test data and both old/new applications on a representative clone.
5. Run validate, status, SQL preview, and update in the test environment.

### Phase C — Simulate Data Incident

In an isolated lab database:

1. Capture a before-image for a synthetic set of rows.
2. Execute a controlled faulty update.
3. Compare custom rollback vs forward correction using the before-image.
4. Verify before/after row counts and ensure out-of-scope updates are untouched.
5. Take a backup and test restoring to a new database.

### Phase D — Rehearse Restore and Reconciliation

1. Record synthetic transactions occurring after the backup timestamp.
2. PITR a clone to just before the incident if supported by the DBMS.
3. Identify post-point transactions needing replay or reconciliation.
4. Inspect `DATABASECHANGELOG` after restore.
5. Verify schema, data, sequences, and applications prior to simulated cutover.

**Pass criteria:** explain why rollback, forward fix, or restore was chosen; prove rollback does not lose data needing preservation; write a guarded, verified forward-fix changeset; and describe RPO/RTO, reconciliation, and post-recovery verification steps.

## 17. Decision and Execution Checklist

- [ ] Halted pipelines/retries causing further impact and verified whether migration processes remain active.
- [ ] Identified database, schema, release, changesets, and impact scope.
- [ ] Read `DATABASECHANGELOG`/locks and inspected actual schema state.
- [ ] Classified failure as schema, data, performance, compatibility, or migration state.
- [ ] Checked post-migration data and dependent consumers.
- [ ] Reviewed rollback definition; previewed and tested rollback SQL.
- [ ] Forward fix uses a new changeset while preserving old history.
- [ ] Data correction has before-image/recovery source, preconditions, and post-checks.
- [ ] Restore/PITR has backup chain, logs, recovery target, and test restore.
- [ ] Evaluated RPO/RTO and transactions requiring replay/reconciliation.
- [ ] Apps, database, and consumers follow a compatible transition sequence.
- [ ] Checked transactions/implicit commits and non-transactional DDL.
- [ ] Accountable owner, approvals, and runbook in place for risky actions.
- [ ] Verified schema, data, history, applications, and external systems afterward.
- [ ] Archived logs, decisions, SQL, and outcomes for postmortem learning.

## 18. Self-Check Questions

1. How do rollback, forward fix, and restore/PITR differ in their goals?
2. Why does rolling back an application binary not equal rolling back the database?
3. Under what circumstances can `rollback-count` revert the wrong changeset?
4. Do Liquibase tags contain data for recovery?
5. Why can a `dropColumn` rollback lose valid post-deploy data?
6. Which changeset types generally lack safe automatic rollbacks?
7. Why do DML updates/deletes need before-images or recovery sources?
8. When should you choose forward fix even though rollback is technically possible?
9. Why are `clearCheckSums` and deleting history not valid schema recovery strategies?
10. Which transactions can PITR lose, and which systems require reconciliation?
11. What do RPO and RTO govern in decision making?
12. Why must restores be rehearsed instead of merely confirming backup jobs succeeded?
13. How does DDL implicit commit affect retries and rollbacks?
14. How does expand–migrate–contract reduce rollback risk?

## Conclusion

When a migration incident strikes, choose the remediation path based on **schema state, post-deploy data, application compatibility, and actual recoverability**. Rollback works when reversal is verified and preserves new data; forward fix works when advancing the current state via a new changeset; restore/PITR works when data is corrupted or lost and requires returning to a trusted timestamp paired with replay/reconciliation plans. Liquibase provides history, tags, rollback, and deployment mechanics, but does not replace backups, data validation, or operational judgment. Designing rollbacks upfront, keeping historical changesets immutable, and rehearsing restores help `DATABASE_SCHEMA_MIGRATION_LIQUIBASE` deploy safely across environments.
