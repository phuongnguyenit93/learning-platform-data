# Dropping Columns, Dropping Tables, and Controlling Data Loss

## 1. Objectives and Scope

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners manage schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history, while practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. The **Table Changes** section highlights a critical issue: **dropping a column or table is a change capable of destroying both data and the contract between database and application**.

Liquibase provides the `dropColumn` and `dropTable` change types to express object-removal intent. However, Liquibase cannot determine on its own which data still holds business value, which application still uses a column, whether backups are restorable, or whether the drop breaks compatibility with running application builds. Those questions must be solved through migration design, system observability, and deployment processes.

After this lesson, you will be able to:

1. Distinguish `dropColumn`, `dropTable`, `delete`, and application-level data deprecation.
2. Declare column-drop and table-drop changesets in Liquibase YAML.
3. Inventory constraints, foreign keys, views, triggers, indexes, privileges, and application dependencies before dropping objects.
4. Design an **expand → migrate → contract** workflow to reduce downtime and prevent unintended data loss.
5. Use preconditions, SQL verification, backup plans, and recovery procedures to control risk.
6. Explain why Liquibase `rollback` does not automatically restore deleted rows or dropped column values.
7. Organize deployments across dev/test/staging/production and CI/CD pipelines with proper stop gates.

**Core principle:** DDL that drops an object and whether its data remains recoverable are two separate problems. A valid changeset marked `EXECUTED` in `DATABASECHANGELOG` does not prove all data and applications are safe.

## 2. Types of Deletion Operations and Consequences

Not every "delete" operation does the same thing.

| Operation | Primary Effect | Risks and Key Reminders |
|---|---|---|
| `dropColumn` | Removes the column definition from a table | Values in the column and dependent objects can be lost or cause the statement to fail |
| `dropTable` | Removes the entire table object | Data, structure, and related objects may be lost depending on DBMS behavior |
| `delete` | Removes a set of rows by condition or the whole table | The table still exists; affected row count depends on the condition |
| SQL `TRUNCATE` | Empties table data per DBMS semantics | Transactions, locking, identity resets, and cascade behavior vary by DBMS |
| Removing references in the app | Stops reading/writing legacy data | Data can remain intact, allowing monitoring and recovery during transition |

Liquibase expresses changes and manages deployment history, while **the DBMS executes the SQL and determines DDL handling details**. For example, one DBMS may reject dropping a column still referenced by a view, whereas another offers a cascade option with wider side effects. Evaluate against the target DBMS version instead of assuming all engines behave alike.

### 2.1. Dropping Structure Does Not Erase Every Trace of Data

`dropColumn` or `dropTable` usually makes data inaccessible through the active schema, yet physical erasure across backups, replicas, snapshots, transaction logs, and downstream systems depends on infrastructure, retention policies, and the DBMS. Never treat object-dropping DDL as a "purge personal data from the entire system" workflow when security or compliance mandates broader scope.

### 2.2. Dropping a Column Is Also an API Change

A database schema is a form of contract. When dropping `orders.legacy_status`, potentially impacted components include:

- Direct SQL queries, stored procedures, or functions.
- ORM entities, Hibernate/JPA mappings, and framework-generated SQL.
- Views, materialized views, triggers, indexes, constraints, or computed/generated columns.
- ETL jobs, reports, dashboards, CDC pipelines, BI tools.
- Older application builds still running during a rolling deployment.
- Operational tooling, support scripts, backup/restore procedures, and tests.

Even when a column contains little data or every row is NULL, dropping it can still break application queries. Therefore, **"the column has no data" and "the column is no longer used" are two independent checks**.

## 3. Liquibase Syntax: `dropColumn`

YAML example dropping column `legacy_status` from table `orders` in schema `app`:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-drop-orders-legacy-status
      author: database-team
      changes:
        - dropColumn:
            schemaName: app
            tableName: orders
            columnName: legacy_status
```

Key elements:

- `changeSet.id` and `changeSet.author` together with changelog file identity identify the changeset in Liquibase history.
- `schemaName` identifies the schema containing the object, if supported by the DBMS and schema setup.
- `tableName` is the target table.
- `columnName` is the column to drop.
- `dropColumn` is the **change type** expressing intent. Liquibase generates the appropriate statement for the connected DBMS.

If configuration uses the default schema, `schemaName` may be optional. However, for destructive migrations, **explicitly declaring the schema** makes reviews clearer and lowers the risk of hitting the wrong schema.

### 3.1. One Column or Multiple Columns?

A single changeset can contain multiple `dropColumn` operations if truly needed, yet bundling multiple destructive drops into one changeset makes identifying and recovering partial states harder—especially on DBMS engines lacking expected transactional DDL support. Prefer splitting into focused changes sharing the same goal, dependencies, and recovery plan.

Example of two separate changesets:

```yaml
databaseChangeLog:
  - changeSet:
      id: 031-drop-old-status
      author: database-team
      changes:
        - dropColumn:
            schemaName: app
            tableName: orders
            columnName: old_status

  - changeSet:
      id: 032-drop-old-label
      author: database-team
      changes:
        - dropColumn:
            schemaName: app
            tableName: orders
            columnName: old_label
```

These two changes should run **only after** verifying the application no longer uses the columns and a recovery plan exists. Small changeset structure does not by itself guarantee an operation is safe or reversible.

### 3.2. Never Use `runAlways` with Column Drops

A normal `dropColumn` changeset runs once and is recorded in `DATABASECHANGELOG`. Setting `runAlways: true` is generally inappropriate: subsequent runs will fail because the column is already gone. If a column is altered manually between runs, re-executing destructive DDL can make history and state hard to reconcile.

Similarly, never edit an already-deployed column-drop changeset to drop a different column; create a new changeset. Liquibase checksums help detect edits to migration definitions, yet they do not replace inspecting the real schema.

## 4. Liquibase Syntax: `dropTable`

Dropping a table is declared using `dropTable`:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-drop-obsolete-event-table
      author: database-team
      changes:
        - dropTable:
            schemaName: app
            tableName: obsolete_event
```

After successful execution, table `app.obsolete_event` no longer exists in the current schema according to the DBMS. Data in the table becomes inaccessible; recovery must rely on backups, snapshots, or another prepared copy.

### 4.1. Constraints and Dependencies

Dropping a table can be blocked by:

- Foreign keys from other tables referencing the table being dropped.
- Dependent views, materialized views, triggers, functions, or stored procedures.
- Permissions/grants, data sync jobs, scheduled tasks, or replication.
- Locks/transactions from applications actively reading or writing the table.

Some DBMS engines or change types provide mechanisms to drop related constraints together (for instance cascade options where supported). **Never enable cascade solely to get past a dependency error**: it can drop or affect objects outside the original review scope. It is better to list each dependency and migrate them via explicit, clearly ordered changesets.

### 4.2. When Should You Drop a Table?

Only use `dropTable` when all of the following minimum conditions hold:

1. The data is no longer required for business, legal, or operational purposes, or has been archived appropriately.
2. All applications and downstream systems have stopped using the table.
3. DBMS dependencies are verified and handled intentionally.
4. Recovery plans, backup retention windows, and acceptable data-loss thresholds are clear.
5. Testing evidence exists on a production-equivalent environment.
6. Post-update verification steps and incident owners are assigned.

"No queries observed in logs for a few days" is insufficient proof that dropping a table is safe if monthly reports or rarely triggered jobs exist.

## 5. Pre-Drop Inventory: Understanding Change Scope

The hardest part of a destructive migration is usually not YAML syntax, but confirming **you can drop the object without breaking the system**.

### 5.1. Database Inventory

Verify:

- Exact database, catalog, schema, table, and column names.
- Data types, defaults, nullability, sizes, and data distributions.
- Primary keys, foreign keys, unique constraints, check constraints, indexes, sequences.
- Views, triggers, functions, procedures, computed/generated columns.
- Object ownership and access grants.
- Row count, data volume, table size, and growth rate.
- Long-running transactions, held locks, and whether DDL can block queries.

Gather metadata from official DBMS catalogs or approved audit queries. Specific scope and SQL differ across PostgreSQL, MySQL, Oracle, SQL Server, and versions.

### 5.2. Application and External System Inventory

Also verify:

- Entities, migrations, repositories, handwritten SQL, and data-access APIs.
- Other services, cron jobs, message consumers, workers, and batch processing.
- Reports, BI dashboards, ETL, data extracts, CDC, and partner integrations.
- Legacy app builds kept ready for rollback or running alongside during rolling updates.
- Incident recovery procedures, since restoring an older app version may require the older schema.

Searching source code catches direct dependencies, yet is insufficient for dynamic SQL, ad-hoc queries, or infrequent reports. Supplement evidence with query statistics, DBMS audits, and integration test results.

### 5.3. Confirm Business Value of the Data

Before dropping a column or table, know what the data is used for and how long it must be retained. A table that stopped receiving writes may still serve as a reconciliation source or audit trail. If retention policies apply, dropping must align with retention periods and archival plans.

**A single signal is never enough:** an all-NULL column, an empty table, zero references in the current app, or a passing precondition still cannot replace a comprehensive dependency review.

## 6. Expand → Migrate → Contract Strategy

A safe rollout approach for breaking changes is splitting them across multiple release waves.

```mermaid
flowchart LR
    A["Current state: app reads old column"] --> B["Expand: add new structure"]
    B --> C["Migrate: convert and reconcile data"]
    C --> D["App switches reads/writes to new structure"]
    D --> E["Observe and confirm no dependencies remain"]
    E --> F["Contract: drop old column/table"]
    F --> G["Reconcile, monitor, and retain recovery plan"]
```

Suppose table `app.orders` has column `legacy_status` and the application will transition to `status`.

### Phase 1: Expand

Add the `status` column if not yet present. Avoid dropping `legacy_status` in the same release if older app builds must remain functional.

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-add-orders-status
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: status
                  type: varchar(24)
```

This changelog illustrates an environment where `app.orders` already exists and `status` does not. In practice, check actual state; if the column was created manually or a previous migration applied partially, resolve drift through an explicit workflow.

### Phase 2: Migrate Data

Transfer legacy data to the new column per business rules, potentially involving value mapping:

```sql
UPDATE app.orders
SET status = legacy_status
WHERE status IS NULL
  AND legacy_status IS NOT NULL;
```

This SQL illustrates the case where both columns share a value domain. If the new model renames statuses, merges values, or requires normalization, define the exact mapping instead of copying verbatim.

On large tables, consider batched backfills, transaction limits, lock monitoring, and performance checks. Running a full-table `UPDATE` during deployment can cause timeouts, WAL/log spikes, and application impact. During transition, the application needs dual-write or safe synchronization so new edits do not drift after a one-time backfill.

### Phase 3: Switch the Application

Deploy the application build reading from `status`. If older builds still run concurrently, ensure compatible writes or keep the old column until rolling deployment completes and the application rollback window expires.

Verify that:

- No remaining queries reference `legacy_status`.
- All services, workers, and batch jobs use the new contract.
- New data writes into `status` accurately.
- Runtime telemetry and regression tests pass.
- Rolling back to an older app build no longer depends on the column about to be dropped, or a corresponding recovery plan is in place.

### Phase 4: Contract

Only when all conditions above hold, release the changeset dropping `legacy_status` in a separate wave. Separating the contract release lets the team observe stability of the new application before taking a hard-to-reverse action.

**Important note:** expand-contract does not guarantee "zero downtime" in every scenario; DDL may still acquire strong locks, scan, or rewrite tables depending on DBMS, version, and data layout. Measure duration and lock behavior on an equivalent system.

## 7. Using Preconditions to Block Unwanted States

Preconditions are checks Liquibase evaluates before executing a changeset. They prevent predictable mistakes yet **are not complete proof that deleting data is safe**.

### 7.1. Example Dropping a Column with Data Verification

Suppose `orders.status` and `orders.legacy_status` store equivalent statuses, data has been synchronized, and the team confirmed no application still reads the old column:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-drop-orders-legacy-status
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
        - columnExists:
            schemaName: app
            tableName: orders
            columnName: legacy_status
        - columnExists:
            schemaName: app
            tableName: orders
            columnName: status
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM app.orders
              WHERE legacy_status IS NOT NULL
                AND (status IS NULL OR status <> legacy_status)
      changes:
        - dropColumn:
            schemaName: app
            tableName: orders
            columnName: legacy_status
```

Explanation:

1. `tableExists` checks that the target table exists.
2. Two `columnExists` checks verify exact names of the old and new columns.
3. `sqlCheck` requires zero rows where `legacy_status` differs from `status` under the defined expression.
4. If any precondition fails, `onFail: HALT` halts the update per Liquibase rules.
5. If checks pass, Liquibase sends the drop-column statement to the DBMS.

**Limitations of this example:**

- The SQL condition only checks rows where `legacy_status` is non-NULL. It cannot measure semantic differences, downstream data state, or applications still reading the old column.
- Any query is subject to race conditions: data can change between `sqlCheck` completion and DBMS DDL execution.
- SQL must be tested on the target DBMS with actual data types, collations, and comparison semantics.
- Preconditions do not prove backups are restorable.
- If results look unexpected, investigate; never flip `onFail` to `MARK_RAN` just to bypass the gate.

### 7.2. Example Dropping Only an Empty Table

When `app.obsolete_event` must be emptied and decommissioned before dropping:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-drop-empty-obsolete-event
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: obsolete_event
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM app.obsolete_event
      changes:
        - dropTable:
            schemaName: app
            tableName: obsolete_event
```

If the table holds any rows at check time, the changeset halts. However, an empty table can still be a dependency of views, foreign keys, or un-upgraded apps. Therefore, inventory outside preconditions too.

### 7.3. Understanding Precondition Policies Correctly

| Policy | General Behavior | Notes for Data Deletion |
|---|---|---|
| `HALT` | Stops when the condition fails | Appropriate when needing to block unsafe drops |
| `WARN` | Logs a warning and continues per Liquibase behavior | Risks executing the change despite failing checks |
| `CONTINUE` | Skips the changeset on this evaluation pass | May re-evaluate later; does not prove object was dropped |
| `MARK_RAN` | Marks as executed without running the change | Can mask an unaltered schema if post-checks are missing |

Applicability of these values depends on precondition scope (changelog-level vs. changeset-level) and Liquibase version. For destructive migrations, favor explicit conditions and observable failures over silent skips.

### 7.4. Deployment Approval Conditions

You can use a pipeline-controlled property to represent an engineering approval step, such as a `changeLogPropertyDefined` precondition if supported by your Liquibase version. However, a property is just configuration; anyone permitted to run the command can pass that property. It **does not replace** DBMS permissions, CI/CD approval gates, branch protection rules, and production access controls.

## 8. Data Loss and Rollback Capability: Two Separate Issues

### 8.1. Why `dropColumn` and `dropTable` Do Not Automatically Restore Data

Liquibase records that a changeset ran, yet `DATABASECHANGELOG` does not store deleted rows or copies of column values. For destructive operations like `dropColumn` and `dropTable`, never expect Liquibase auto-rollback to restore full schema and data.

Example of a rollback that only recreates column structure:

```yaml
databaseChangeLog:
  - changeSet:
      id: 040-drop-legacy-note
      author: database-team
      changes:
        - dropColumn:
            schemaName: app
            tableName: orders
            columnName: legacy_note
      rollback:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: legacy_note
                  type: varchar(200)
```

The rollback declared here **only recreates the column**. It does not restore previous notes held in `legacy_note`, does not automatically restore associated indexes/defaults/constraints/permissions, and does not prove the original schema returned intact. This example only serves to illustrate limitations; never call this a data recovery plan.

Similarly, a rollback recreating `obsolete_event` via `createTable` does not bring back lost rows unless a separate data recovery step exists. If recovery relies on backups, specify the source, timestamp, consistency model, and restore sequence.

### 8.2. JDBC Transaction Rollback vs. Liquibase Rollback

- **JDBC `Connection.rollback()`:** asks the DBMS to undo uncommitted operations in the current transaction when supported by the DBMS.
- **Liquibase rollback:** runs reversing changes per history and rollback definitions, possibly in a completely separate deployment.
- **Backup/PITR restore:** restores data state from snapshots, backups, or transaction logs according to DBMS infrastructure capabilities.

These three mechanisms are not equivalent. For example, some DBMS engines support transactional DDL better than others; certain DDL statements trigger an implicit commit. Once `DROP TABLE` has committed, calling transaction rollback afterward cannot bring the table back. Nor can Liquibase rollback synthesize lost data.

### 8.3. When Is Rollback Possible?

Categorize the state:

1. **Destructive DDL has not executed yet:** halt the release or revert to the previous app version without needing object restoration.
2. **DDL failed before commit and DBMS supports transactional DDL:** transaction rollback may apply; verify actual database state.
3. **DDL committed, data lost from schema:** restore from backups, snapshots, staging archives, or recompute from authoritative sources.
4. **New data arrived after the backup timestamp:** restoring the entire database can overwrite valid changes in other tables. You may need selective restoration, reconciliation, and merging rather than whole-DB replacement.

Never build a rollback plan assuming "running `liquibase rollback` brings the data back." Design and test a concrete recovery workflow.

## 9. Preserving Data Before Dropping

Depending on risk level, teams can apply multiple layers of protection.

### 9.1. DBMS or Platform-Provided Backups

Common mechanisms:

- Full database backups with integrity verification.
- Storage-level snapshots/backups aligned with DBMS consistency guarantees.
- Point-in-time recovery (PITR) if supported by the DBMS, transaction logs, and backup system.
- Restoring into a temporary database to extract specific tables/columns and reconcile.

Define **RPO** (maximum tolerable data loss) and **RTO** (maximum tolerable recovery time) alongside real system capabilities. An existing backup whose restore has never been tested is insufficient proof of timely recovery.

### 9.2. Copying Critical Data to a Temporary Archive Table

In certain cases, you can create an archive table holding old values before dropping a column. Example for `orders` with `bigint` key `order_id` and `varchar(24)` column `legacy_status`:

```yaml
databaseChangeLog:
  - changeSet:
      id: 020-create-orders-status-archive
      author: database-team
      changes:
        - createTable:
            schemaName: app
            tableName: orders_legacy_status_archive
            columns:
              - column:
                  name: order_id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: legacy_status
                  type: varchar(24)
        - sql:
            sql: >
              INSERT INTO app.orders_legacy_status_archive
                (order_id, legacy_status)
              SELECT order_id, legacy_status
              FROM app.orders
```

**This only keeps a copy inside the same database**, not an independent backup. If the entire database is lost or the wrong schema is touched, the archive can be lost too. Furthermore:

- Ensure the archive name does not already exist, structure matches, and the insert can complete.
- On large tables, copying everything takes time, holds locks, or consumes significant disk space.
- If applications continue writing the old column after copying, the archive grows stale. You need deltas, write freezes, dual-writes, or confirmed write cessation before dropping.
- Archive tables may hold sensitive data; manage permissions, encryption, retention, indexes, and scheduled cleanup properly.
- Verify row counts and critical values, not just an "INSERT succeeded" message.
- If DDL and DML inside the same changeset are not atomic on the target DBMS, a mid-flight failure can leave an incomplete archive table.

When long-term retention or disaster recovery is required, never substitute an in-database archive table for platform backups.

### 9.3. Selective Recovery

Example on **PostgreSQL**, assuming `orders_legacy_status_archive` still holds trustworthy data and `legacy_status` was recreated after a drop:

```sql
-- PostgreSQL-specific: illustrates restoring data from an archive table.
UPDATE app.orders AS o
SET legacy_status = a.legacy_status
FROM app.orders_legacy_status_archive AS a
WHERE a.order_id = o.order_id;
```

This SQL restores only rows matching existing keys and only values captured in the archive. It does not restore deleted `orders` rows, newer modifications, or lost structural dependencies. Before running, verify schema, expected row count, transactions, privileges, and error recovery.

To recover a **dropped table**, you typically restore from backup into a temporary area, then decide how to recreate the table, constraints, and indexes and migrate data back. Exact SQL and sequence depend on the DBMS.

## 10. Dependencies, Migration Ordering, and Schema Drift

### 10.1. Ordered Dependencies

Suppose you plan to drop table `customer_legacy` while `orders` still holds a referencing foreign key. A deliberate sequence may require:

1. Update applications and data to stop relying on the legacy foreign key.
2. Confirm the data relationship is no longer needed.
3. Drop the foreign key in an explicit changeset, if approved in review.
4. Check for dependent views, triggers, functions, or jobs.
5. Drop the table only when risk and recovery plans are accepted.

Never collapse all steps into an uncontrolled change merely because the DBMS offers a cascade flag. Nor should you drop a constraint if it still enforces essential data integrity for the application.

### 10.2. Schema Drift

Schema drift occurs when the live database diverges from the state expected by changelogs—for instance, a DBA created an index manually, someone dropped a column outside Liquibase, or staging has a schema differing from production.

If a `dropColumn` changeset runs on a database where the column was already dropped manually, Liquibase will error out. Never automatically apply `onFail: MARK_RAN` to "sync" history before verifying the origin of the discrepancy. Marking something ran without understanding actual state can conceal other missing migration steps.

Before destructive changes, cross-check:

- Definitions in the changelog.
- Rows in `DATABASECHANGELOG`, including ID, author, filename, checksum, and timestamp.
- Actual schema and data state.
- Out-of-band changes recorded in operational logs.

Liquibase checksums track changeset definitions; they are **not checksums of the entire schema**. A valid checksum does not prove pre-drop data was backed up.

## 11. Transactions, Locks, and Large-Table Operations

### 11.1. Transactional DDL Capability Depends on the DBMS

On PostgreSQL, many DDL statements participate in transactions, yet exceptions and lock risks remain. On MySQL, many DDL operations cause an implicit commit, and online/in-place behavior varies by storage engine, version, and operation type. Oracle, SQL Server, and other DBMS engines differ as well. Therefore, test **on the exact product, version, and configuration** used in production.

Liquibase's `runInTransaction` attribute affects how changesets execute. Never set `runInTransaction: false` "for speed" without understanding the consequences: if a changeset contains multiple statements and fails partway through, the database can remain partially updated while Liquibase history records nothing as completed.

### 11.2. Locks and Change Duration

Dropping a column can be nearly instantaneous on certain DBMS/version combinations, yet may require strong locks, data reorganization, or waiting on active transactions. Dropping a table can also wait on locks and impact caches and active sessions using the object.

Investigate:

- Lock types acquired by the DBMS and query-blocking potential.
- Lock hold time, lock timeout settings, and abort strategy.
- Data volume, index count, foreign keys, and dependencies.
- Impact on replication, CDC, backups, monitoring, and connection pools.
- Whether deployment fits a maintenance window or requires splitting into steps.

Never treat `update-sql` as a measure of lock behavior or performance. It previews planned SQL; to predict operational behavior, test against production-like data and load.

### 11.3. Concurrent Runs

Liquibase manages deployment locking via `DATABASECHANGELOGLOCK` to coordinate multiple processes updating history concurrently. This lock does not prevent apps or DBAs from running SQL outside Liquibase, and does not replace DBMS execution locks.

In multi-replica Spring Boot architectures, avoid letting multiple instances accidentally trigger destructive migrations on startup. A dedicated CI/CD migration job following an approved deployment order provides far clearer control over object-removal timing and connection privileges.

## 12. Verification Before Running Destructive Migrations

### 12.1. Confirm Target Environment

The first step is knowing with certainty **where you are connecting**: DBMS, host/database, schema, user, and changelog version. Distinguish staging from production not merely by a hostname shown in logs, but through organization-approved mechanisms. Credentials must come from a secret manager or protected runtime configuration.

### 12.2. Verify Changelogs and Pending Changes

You can structure the verification flow as follows:

```text
Select exact artifact and target database
    ↓
Validate changelog structure (validate)
    ↓
Inspect pending changesets (status)
    ↓
Preview planned SQL (update-sql)
    ↓
Verify preconditions, dependencies, backups, and rollback
    ↓
Obtain deployment approval
    ↓
Liquibase update
    ↓
Verify schema, data, application, and history
```

Example CLI commands in an environment with preconfigured connection settings:

```bash
liquibase --changelog-file=db/changelog.yaml validate
liquibase --changelog-file=db/changelog.yaml status --verbose
liquibase --changelog-file=db/changelog.yaml update-sql
```

Option/command spellings may vary across Liquibase versions; check your project's actual CLI. Never pass passwords via publicly visible command-line arguments. Preview commands may access DBMS metadata and history, yet do not equate to a successful `update`.

**Inspect every generated SQL statement closely**: which schema, which table/column, whether `CASCADE` appears, whether unexpected data deletions exist, and whether DBMS-specific SQL is generated. Be especially vigilant around `DROP TABLE`, `ALTER TABLE ... DROP COLUMN`, `DELETE` without `WHERE`, and `TRUNCATE`.

### 12.3. Limitations of SQL Previews

An `update-sql` output cannot guarantee:

- Preconditions will still hold at actual execution time.
- DBMS privileges or locks have not changed.
- No application still references the object.
- All DDL is atomic and reversible.
- Backups are restorable without overwriting newer data.
- No concurrent changes happen between preview and update.

Therefore, if deployment occurs long after review or if artifacts, parameters, or database state change, re-verify.

### 12.4. Drop-Decision Checklist

| Item | Required Evidence Before `update` |
|---|---|
| Object accuracy | Database, schema, table, column, and data types verified |
| Business need | Data no longer needed or validly archived |
| Application | Zero remaining dependent queries/ORMs/jobs/reports |
| Data sync | Backfill, dual-write, and reconciliation completed |
| DBMS dependencies | Foreign keys, views, triggers, indexes, and grants handled |
| Backups | Suitable copy exists, restore tested, RPO/RTO known |
| Rollback/restore | Concrete runbook and recovery data source prepared |
| Transactions | Locking, DDL commit behavior, and partial-application risks understood |
| Preconditions | Minimum sanity checks present, preferring halt on failure |
| CI/CD | Pinned artifact, scoped migration privileges, environment-appropriate approval |
| Observability | Logs, verification queries, and incident responders assigned |

## 13. Multi-Environment Deployment Model and CI/CD

### 13.1. Dev and Test

In dev/test, simulate both clean data and "dirty" data scenarios, such as:

- `legacy_status` holding values that mismatch `status`.
- A view or foreign key depending on the object being dropped.
- An older app build attempting to query the column after removal.
- Incomplete backups and restore runs that fail to recover everything.
- A changeset retried after failure, leaving the database partially applied.

Never test only the happy path where the database is empty and nothing uses the column.

### 13.2. Staging

Staging should match production schema, privilege setup, DBMS engine, and data/load volume as closely as practical while protecting sensitive data. Test here:

- `dropColumn`/`dropTable` duration and lock impact.
- Pre- and post-contract application rollout sequences.
- Application rollback and data restoration procedures.
- Accuracy of `DATABASECHANGELOG` after execution and failure scenarios.
- Backup, retention, and monitoring policies.

A "passing" staging run does not guarantee absolute production safety, yet it surfaces configuration differences and hidden dependencies early.

### 13.3. Production

Pipelines can enforce control gates:

```mermaid
flowchart TD
    A["Reviewed changelog, pinned version"] --> B["Validate + status + update-sql"]
    B --> C["Verify data, dependencies, backup/restore"]
    C --> D{"Checks and approval passed?"}
    D -- "No" --> E["Halt; investigate root cause"]
    D -- "Yes" --> F["Run update with migration user"]
    F --> G["Reconcile DATABASECHANGELOG and schema"]
    G --> H["Test application, monitor errors/locks"]
    H --> I{"Results healthy?"}
    I -- "Yes" --> J["Record completion"]
    I -- "No" --> K["Trigger recovery runbook"]
```

For production systems, avoid dropping schema objects while multiple app versions are still expected to use old structures. Running migrations from a properly privileged job separates DDL lifecycle from Spring Boot replica startup timing.

### 13.4. Immutable Changelogs and Deployment History

Never edit a deployed changeset to switch its target from Table A to Table B. Instead, create a new changeset so Liquibase records each step. If an executed changeset's content is modified, checksum mismatch errors occur; the right fix is investigating and following process rather than casually clearing checksums.

Nor should you change `id`, `author`, or file path to force an old destructive changeset to re-run. Doing so makes Liquibase treat the change as new, risking unintended drops or unnecessary failures.

## 14. Post-Update Verification

After running `update`, verify across multiple layers:

1. **Liquibase:** completion message, changeset ID/author/file recorded in `DATABASECHANGELOG`, matching checksum and execution type.
2. **Schema:** target column/table is gone; all other objects remain intact.
3. **Data:** retained data is intact; archive tables or backups are accessible and reconciled.
4. **Application:** APIs, batch jobs, dashboards, pipelines, and core queries continue operating.
5. **Operations:** locks/transactions released, replication/CDC healthy, error rates flat.
6. **Recoverability:** restore procedures and backup retention windows remain valid post-deploy.

Never check only the row in `DATABASECHANGELOG`: a changeset could have run under a special policy, or out-of-band incidents may have drifted the physical schema from history. Nor is "no pending changesets" proof that data was preserved.

### 14.1. Example History Query

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
WHERE ID = '20261119-drop-orders-legacy-status'
  AND AUTHOR = 'database-team';
```

History table name and schema may be configured differently from defaults; columns and quoting rules vary by DBMS. History rows show which changeset Liquibase recognized, **not** the deleted `legacy_status` values.

### 14.2. When Verification Fails

If the changeset is recorded as executed yet the application fails, decide whether to temporarily switch the app to a compatible build or restore schema/data. If part of the DDL already committed, do not blindly re-run. Document which objects changed, assess transactional state, and recover deliberately.

Never delete history rows, alter checksums, or force-release Liquibase locks to "re-run" before determining DBMS state and running processes.

## 15. Practical Scenario

**Context:** Table `app.orders` has 2 million rows containing `legacy_status` and `status`. The new application reads only `status`; a legacy nightly worker still writes `legacy_status`. The team wants to drop the old column before the weekend release.

**Analysis:** Preconditions for dropping are not met. Even if a data-reconciliation precondition returns 0 mismatched rows right now, the legacy worker will keep writing, causing drift or crashes once the column disappears. You must upgrade or retire the worker, check schedules and data sources, finish backfill/dual-write, observe across full operating cycles, and only then schedule contract.

A suitable roadmap:

1. Inventory everywhere `legacy_status` is read or written.
2. Upgrade the legacy worker to use `status`, or decommission it with verifiable evidence.
3. Run a controlled backfill and measure updated row counts.
4. Reconcile data before deployment, especially records modified during transition.
5. Prepare tested backups/restores and compatible application plans.
6. Inspect `dropColumn` SQL, preconditions, locks, and privileges.
7. Execute contract in a separate release wave with explicit halt conditions.
8. Monitor application errors and Liquibase history; retain archive data for the approved retention period.

### 15.1. Self-Assessment Questions

1. If a rollback re-adds the dropped column without restoring data, has the system fully recovered? Why or why not?
2. Why is `onFail: HALT` better than `MARK_RAN` in a column-drop changeset requiring data reconciliation?
3. If a table has 0 rows, can you `dropTable` immediately? Which dependencies must still be checked?
4. How does the difference between a DBMS with transactional DDL and one with implicit commits affect recovery?
5. If older app builds still run during a rolling deployment, should you drop the column in the expand or contract phase?
6. Why does a successful `update-sql` not prove a `DROP` statement is safe at runtime?
7. If a backup table was created in the same database while the app continues writing data, what must be controlled?

### 15.2. Exercise Completion Criteria

A migration plan is ready for review when it includes: version-controlled changelogs, a dependency inventory, data reconciliation results, tested backup/restore procedures, SQL previews, DBMS/version details, halt conditions on invalid state, an application rollout plan, and post-deploy verification steps. You do not need to run `DROP` on production to prove understanding; always practice on a test database first.

## 16. Common Design Mistakes

| Symptom or Mistake | Root Cause | Prevention |
|---|---|---|
| `dropColumn` reports active dependencies | Indexes, views, constraints, or other objects still reference it | Inventory and resolve dependencies explicitly |
| `dropTable` blocked by foreign key | Another table still holds a key reference | Review data model and update dependencies safely |
| App errors post-deploy | Legacy builds, workers, or reports still use the old structure | Use expand-contract, testing, and full-cycle observation |
| Rollback recreates an empty table | No separate data preservation or restore path | Plan backups and data recovery |
| New data lost during restore | Restored entire database from an old snapshot | Restore into staging area, reconcile, and merge selectively |
| Passes in test yet production locks up | Staging data/load and DBMS differ from production | Test locks, throughput, and maintenance windows |
| Precondition passes yet drop is still dangerous | Check only covers partial state | Combine business analysis, dependency audit, and backups |
| Liquibase history diverges from schema | Manual edits, partial DDL, or altered history | Reconcile physical DBMS state with `DATABASECHANGELOG` |
| Dropped in the wrong schema | Wrong default schema or JDBC URL | Configure schema explicitly, verify URL and privileges |
| `runAlways` re-runs DROP statements | Wrong execution flag chosen | Run destructive changesets once; add new changesets for new work |
| Cannot recover data from backup | Restore never tested, corrupted backup, or missing rights | Run restore drills and track RPO/RTO |

## 17. Key Principles to Remember

- Dropping columns and tables are **potentially data-destructive structural changes** requiring business and operational sign-off.
- `dropColumn` and `dropTable` express DDL operations; Liquibase cannot assess whether data is still needed.
- For breaking changes, favor **expand → migrate → contract** and release the drop in a separate wave.
- Verify neither **needed data** nor **dependent app components** remain.
- Inventory foreign keys, views, indexes, triggers, stored procedures, reports, workers, and older app versions.
- Use purposeful preconditions, normally halting when critical checks fail.
- Never equate recreating a column/table via rollback with restoring all deleted data.
- Ensure backups are restorable, know backup timestamps, RPO/RTO, and how to handle post-backup writes.
- Test transactions, locking, and non-atomic DDL on the **exact target DBMS**.
- Review `validate`, `status`, `update-sql`, and reconcile results after `update`.
- Keep changelogs and Liquibase history traceable; never edit checksums or delete `DATABASECHANGELOG` rows to hide incidents.
- In Spring Boot or CI/CD, use controlled migration jobs, separate privileges where appropriate, and avoid running destructive DDL outside planned windows.

**Conclusion:** Writing a `dropColumn` or `dropTable` changeset is brief, yet proving it is safe requires multiple layers of control: dependency management, data migration, application compatibility, restorable backups, preconditions, and verification on a real database. When executed with verification, Liquibase standardizes drop operations and history; protecting data and service continuity remains the responsibility of migration design and operational discipline.
