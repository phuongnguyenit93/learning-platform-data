# Identifying Destructive or Irreversible Changes

## 1. The Problem: Reverting a Statement Is Not Recovering Information

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we learn to manage schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. In the **Rollback** chapter, a critical skill is spotting **destructive** or **irreversible** changes before running a migration.

Some changesets have an obvious reverse action, such as creating a new index and then dropping that exact index. However, **recreating a dropped column** does not bring back old values. A SQL statement turning both `NEW` and `PENDING` into `OPEN` cannot compute each order's original status backward without additional stored data.

```sql
-- Dropping a column can destroy all of its values.
ALTER TABLE app.orders DROP COLUMN legacy_note;

-- Re-adding the column only recreates structure; old data does not auto-recover.
ALTER TABLE app.orders ADD COLUMN legacy_note VARCHAR(200);
```

We must distinguish three objectives:

1. **Structural reversal**: returning table, column, index, constraint, or view definitions to a prior form.
2. **Data recovery**: retrieving the exact values, row sets, and relationships that existed before the change.
3. **Operational restoration**: getting applications, APIs, workers, reports, caches, and integrated systems working again under the right data contract.

Liquibase can manage changesets and certain rollback actions, yet **`DATABASECHANGELOG` does not store a copy of every deleted or overwritten value**.

### Learning Objectives

After this lesson, you will be able to:

- Spot data-loss and compatibility risks in a changeset.
- Distinguish `dropColumn`, `dropTable`, `delete`, `update`, `modifyDataType`, and SQL with indirect destructive effects.
- Evaluate when original data cannot be inferred from post-migration data.
- Understand capabilities and limits of Liquibase rollback, transaction rollback, backups, and PITR.
- Write preconditions to catch dangerous states and post-verification queries to validate outcomes.
- Design key-based original-data capture, controlled transitions, bounded rollbacks, and forward fixes when needed.
- Build review checklists and runbooks before deploying to production.

**Key message:** Merely having a `rollback` block in the changelog does not make a change fully recoverable.

## 2. Defining the Risk Properly

A **destructive change** is a change that can delete or erase data/structure values, or break relationships or contracts relied upon by applications. It can hit the database immediately or impact external systems indirectly.

An **irreversible change** is a change whose prior state cannot be accurately reconstructed **from the current state and remaining information sources**. This definition is contextual: a lossy transformation may be recoverable if a valid, permitted snapshot was saved beforehand; it may be unrecoverable if no original copy remains.

```text
Before data:
  101 -> NEW
  102 -> PENDING

Transformation:
  NEW, PENDING -> OPEN

After data:
  101 -> OPEN
  102 -> OPEN

Without a record of (order_id, status_before):
  It is impossible to know 101 was NEW and 102 was PENDING.
```

### 2.1. Four Dimensions of Reversibility

| Dimension | Question | Risk |
|---|---|---|
| **Information** | Were original values or relationships deleted/overwritten? | Merging statuses, string truncation, rounding |
| **Schema** | Were objects or contracts dropped/changed? | Dropping tables, dropping columns, changing types |
| **Time** | Are there new post-migration valid records that must be kept? | Restoring an old snapshot overwrites new transactions |
| **External systems** | Was data already synced or emitted as events? | CDC, messages, caches, reports, emails |

A change may not delete data directly yet still be hard to undo operationally. For example, renaming a column preserves values, yet breaks an older worker; once the system switches to the new name, renaming it straight back breaks the new version. You must therefore evaluate **compatibility** as well.

## 3. Catalog of Changes to Identify Early

| Category | Liquibase/SQL examples | What can be lost or broken |
|---|---|---|
| Drop table | `dropTable` / `DROP TABLE` | Data, objects, relationships, dependent applications |
| Drop column | `dropColumn` / `DROP COLUMN` | Per-row values, views, indexes, mappings |
| Delete data | `delete` / `DELETE` | Rows and business relationships |
| Empty table | SQL `TRUNCATE` | Large datasets; transaction/identity behavior varies by DBMS |
| Overwrite values | `update`, `sql`, `sqlFile` | Pre-update values |
| Narrow data type | `modifyDataType` | Long strings, out-of-range numbers, precision |
| Alter constraint logic | `dropUniqueConstraint`, change check | New writes may violate old invariants |
| Drop view/function/trigger | `dropView`, SQL `DROP FUNCTION` | Database APIs, automated behavior, privileges |
| SQL cascade | `CASCADE` | Dependent objects outside intended scope |
| Merge/split data | Custom DML | Non-bijective mapping, missing/duplicate rows |
| Cryptographic/anonymization transform | SQL or external scripts | Source data may be impossible or illegal to retrieve |

Not every change type in this table loses data in every case. `dropUniqueConstraint`, for instance, does not delete rows itself, yet opens the door to duplicate data and can prevent the system from later restoring the old constraint once new rows violate it. **Consequence analysis** matters more than flagging by change-type name alone.

### 3.1. Specific Signals to Watch for in SQL

When reviewing `sqlFile` or `update-sql` output, look for:

- `DROP TABLE`, `DROP COLUMN`, `DROP VIEW`, `TRUNCATE`, `DELETE`.
- `UPDATE` missing a `WHERE` clause or having an overly broad condition.
- `CAST`, `ROUND`, `SUBSTRING`, `LEFT`, `COALESCE` that can lose information.
- `ALTER COLUMN TYPE` or reducing `varchar` length or `decimal` precision/scale.
- `CASCADE` or dropping critical foreign keys/indexes/constraints.
- Parameterized schema/table names via `${targetSchema}` or other properties that risk targeting the wrong environment.
- DML touching money, balances, reward points, payment status, or invoices without preserving prior values.

This is a screening list, not a complete static analyzer. An `UPDATE` with a `WHERE` clause can still be business-wrong. An empty table can still be a critical dependency.

## 4. Can Liquibase Actually Auto-Roll Back?

Liquibase records changesets by `id`, `author`, and changelog path identifier; deployment progress is tracked in `DATABASECHANGELOG`. When asked to roll back via a supported mechanism, Liquibase can:

1. Use a reverse operation supported by the change type and DBMS.
2. Execute a `rollback` block declared by the author.
3. Fail to perform an automatic rollback if no suitable definition exists.

**Never guess rollback capability solely from a change type's name.** Documentation, Liquibase version, and DBMS dictate automatic reversal behavior. For `dropColumn`/`dropTable`, never treat recreating the object as recovering deleted data.

### 4.1. Three Frequently Confused Mechanisms

| Mechanism | When does it apply? | Limitations |
|---|---|---|
| JDBC/DBMS transaction rollback | Uncommitted operations on a transactional DBMS | Does not undo prior commits; some DDL triggers implicit commits |
| Liquibase rollback | Reverse logic exists and changeset is in rollback scope | Does not automatically save copies of old values |
| Backup/snapshot/PITR | Valid copy/logs and tested restore runbook exist | May lose newer writes; requires recovery time and reconciliation |

**Transaction rollback** and **Liquibase rollback** are two different things. Liquibase rollback can be a separate reverse migration run after the database already committed prior changes. It is not "turning back the clock" across all tables and services.

### 4.2. A Rollback Recreating a Column Lacks Old Data

```yaml
databaseChangeLog:
  - changeSet:
      id: 010-drop-old-note
      author: database-team
      changes:
        - dropColumn:
            schemaName: app
            tableName: orders
            columnName: old_note
      rollback:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: old_note
                  type: varchar(200)
```

If this rollback runs, it can recreate the `old_note` column name. Yet old notes do not reappear; previous indexes, defaults, constraints, or dependencies do not auto-restore either. This is a **partial structural rollback**, not a data rollback.

### 4.3. When Must You Write a Manual Rollback?

If a migration uses `sql`/`sqlFile` with complex business transformations, Liquibase cannot infer exact reverse SQL. A manual rollback block needs to:

- Explicitly target the exact records/objects to revert.
- Have pre-change data or a genuinely invertible transformation.
- Avoid overwriting valid changes that happened post-migration.
- Include preflight checks, halt conditions, and testing on the target DBMS.
- Include post-verification of structure, data, and application behavior.

For review, use the rollback SQL preview command in your Liquibase version. **Previewing SQL does not prove original data still exists** or that rollback will succeed against future production state.

## 5. Identifying Information Loss Through Examples

| Transformation | Recover original values from result alone? | Reason |
|---|---|---|
| `NEW`/`PENDING` → `OPEN` | No | Two source values map to one result |
| `UPPER(customer_name)` | Not reliably | Loses original uppercase/lowercase casing |
| `ROUND(amount, 0)` | No | Loses fractional digits |
| `LEFT(description, 80)` | No | Loses trailing substring |
| Truncating timestamp to date | No | Loses hours/minutes/seconds and possibly timezone |
| Dropping `old_code` after creating `new_code` | Only if mapping is complete and source remains | New code may merge multiple old codes |
| Renaming a column | Usually preserves data | Yet breaks contracts with applications |
| Adding an index | Usually has a clear reverse | Still must check locks, privileges, and dependencies |

A non-bijective transformation can be made recoverable when **exact source values are preserved by ID**. Conversely, an apparently simple rename can be hard to roll back if old and new services run concurrently.

When a change intentionally purges data for security or retention compliance, **never keep a prohibited copy** merely to fabricate reversibility. Irreversibility may be a business/compliance requirement; in that case, safety shifts to verifying deletion scope beforehand.

## 6. Triage Workflow Before Writing a Changeset

### Step 1: Define Scope and Invariants

State clearly:

- Which schema objects are changing.
- Which records, tenants, partitions, or time ranges are affected.
- Old value domains and new transformation rules.
- Invariants that must not break: total balances, order counts, uniqueness, foreign keys, business relationships.
- Applications/workers/jobs/reports still relying on old data or names.

### Step 2: Inventory Data Before Deleting/Overwriting

Do not just count total rows. Inspect value distributions, NULLs, duplicates, outliers, max lengths, data-type ranges, key sets, and cross-table links. For critical data, also check query logs, CDC, and infrequent batch schedules.

### Step 3: Ask "Is There an Exact Inverse?"

If only the post-change result remains, can you deduce the prior value **for every ID**? If not, design a snapshot/audit/backup or explicitly accept recovery limits before releasing.

### Step 4: Assess Blast Radius

Evaluate data loss, financial discrepancies, schema compatibility failures, downtime, access privileges, downstream systems, and retention obligations. A change may be data-reversible yet still require halting while an older application version remains active.

### Step 5: Pick a Lower-Risk Rollout Strategy

Prefer:

- Adding new structures while keeping the old source during a transition period.
- Capturing original data by key and verifying the snapshot.
- Running batched backfills with checkpoints and clear retryability.
- Deferring final deletion to a later release.
- Rehearsing backup/PITR and runbooks.
- Postponing the change if safety evidence is missing.

### Step 6: Define Stop Criteria

Do not run `update` when out-of-spec data exists, backups are missing, scope is unclear, older apps still depend on the schema, checksums/history look anomalous, or RPO/RTO cannot be met. Concluding "do not run the migration" can be the **right** review outcome.

## 7. Running Example: Merging Order Statuses

Suppose PostgreSQL has table `app.orders`:

| order_id | Initial status |
|---:|---|
| 101 | NEW |
| 102 | PENDING |
| 103 | PAID |
| 104 | NEW |

The business wants to merge `NEW` and `PENDING` into `OPEN`:

```sql
UPDATE app.orders
SET status = 'OPEN'
WHERE status IN ('NEW', 'PENDING');
```

After execution, orders 101, 102, and 104 all have status `OPEN`. It becomes impossible to know their original statuses unless pre-update data was saved. This is a **classic example of a migration that cannot be reversed from the final data alone**.

### 7.1. Saving Source Values by Primary Key Before Migration

Illustrative YAML changelog:

```yaml
databaseChangeLog:
  - changeSet:
      id: 001-capture-order-status
      author: data-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: orders
        - not:
            - tableExists:
                schemaName: app
                tableName: order_status_before_merge
      changes:
        - createTable:
            schemaName: app
            tableName: order_status_before_merge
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
              INSERT INTO app.order_status_before_merge
                (order_id, status_before)
              SELECT order_id, status
              FROM app.orders
              WHERE status IN ('NEW', 'PENDING')
```

**Meaning:** every record slated for conversion is archived by `order_id` key and `status_before` value. In real projects, name archive tables after specific releases/batches, restrict access permissions, and set explicit retention periods.

**Crucial limitation:** an in-database snapshot **is not an independent backup**. If the application keeps updating `orders.status` after the snapshot, archived data may no longer match source state at migration time. Pause related writes, guard with appropriate transactions/locks, or use audit/version/CDC synchronization.

### 7.2. Verifying the Snapshot Before Converting

The following queries target PostgreSQL:

```sql
SELECT status, COUNT(*) AS rows_to_change
FROM app.orders
WHERE status IN ('NEW', 'PENDING')
GROUP BY status;

SELECT status_before, COUNT(*) AS archived_rows
FROM app.order_status_before_merge
GROUP BY status_before;

SELECT COUNT(*) AS missing_or_changed
FROM app.order_status_before_merge AS b
LEFT JOIN app.orders AS o ON o.order_id = b.order_id
WHERE o.order_id IS NULL
   OR o.status IS DISTINCT FROM b.status_before;
```

During a window **with no concurrent writes**, row counts to change and archived rows must match, and `missing_or_changed = 0`. Also check the reverse direction: every ID in the source set was captured, not only IDs already in the archive. Two distinct sets can have the same total row count.

### 7.3. Update Changeset and a Bounded Rollback

The following continues inside the same `databaseChangeLog`:

```yaml
  - changeSet:
      id: 002-merge-order-status
      author: data-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: order_status_before_merge
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM app.orders AS o
              WHERE o.status IN ('NEW', 'PENDING')
                AND NOT EXISTS (
                  SELECT 1
                  FROM app.order_status_before_merge AS b
                  WHERE b.order_id = o.order_id
                )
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
              FROM app.order_status_before_merge AS b
              WHERE o.order_id = b.order_id
                AND o.status = 'OPEN'
```

This rollback **can only be used after verifying no valid business updates touched those rows since conversion**, or after adding stronger safeguards. Checking `o.status = 'OPEN'` does not tell who set the row to `OPEN` post-migration; if the application kept writing, rollback can overwrite new data.

Preconditions reduce some risks, yet do not prevent race conditions between check time and execution time. High-precision systems need audit/row versioning and a tested consistency strategy.

### 7.4. Post-Verification of Results

```sql
SELECT COUNT(*) AS source_status_remaining
FROM app.orders
WHERE status IN ('NEW', 'PENDING');

SELECT COUNT(*) AS snapshot_ids_not_open
FROM app.order_status_before_merge AS b
LEFT JOIN app.orders AS o ON o.order_id = b.order_id
WHERE o.order_id IS NULL
   OR o.status IS DISTINCT FROM 'OPEN';
```

Assuming no concurrent writes, both results are expected to be 0. Also verify that rows outside the archive set **were not unexpectedly altered**, other systems interpret `OPEN` accurately, and the application no longer depends on the old statuses.

### 7.5. Why Not Drop the Archive Table Immediately?

The `status_before` source is a recovery asset. Dropping it the moment the update finishes strips the team of exact recovery capability if a bug surfaces later. A cleanup changeset should run **only after an observation period and retention approval**; never declare automatic archive deletion in the snapshot changeset's rollback without a plan to preserve the source.

Conversely, never keep original data indefinitely in violation of security policy. Define the recovery window upfront.

## 8. Recognizing Destructive DDL and Schema Dependencies

### 8.1. Dropping a Column

```yaml
databaseChangeLog:
  - changeSet:
      id: 010-drop-legacy-customer-code
      author: database-team
      changes:
        - dropColumn:
            schemaName: app
            tableName: customers
            columnName: legacy_code
```

Before running, check:

- Does the column still hold non-NULL values or business-critical data?
- Has data been migrated and reconciled to the new object?
- Do applications, workers, reports, ETL, views, indexes, constraints, or ad-hoc SQL still use the column?
- Does the DBMS have locking or non-atomic DDL behavior to watch out for?
- Can backups restore column values and dependencies if something fails?
- Does an older application version still need the column for app rollback?

Never set `runAlways` on a `dropColumn` changeset just to "make sure it runs": the second run will fail because the column is already gone.

### 8.2. Dropping a Table

```yaml
databaseChangeLog:
  - changeSet:
      id: 011-drop-empty-import-table
      author: database-team
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: legacy_import
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM app.legacy_import
      changes:
        - dropTable:
            schemaName: app
            tableName: legacy_import
```

`sqlCheck` blocks dropping if the table is non-empty at check time. **An empty table does not mean an unused table**: a monthly job, foreign key, or view may still depend on it. Inventory both consumers of the object and concurrent-write risks.

### 8.3. Be Cautious with CASCADE

Some DBMSs allow `DROP ... CASCADE` to delete related objects as well. Never treat cascade as a catch-all fix for dependency errors; it can wipe out objects absent from the review plan. List every foreign key, view, trigger, and dependency explicitly and modify them intentionally.

## 9. The Expand → Migrate → Contract Principle

For incompatible or hard-to-reverse changes, split the work across phases:

```mermaid
flowchart LR
    A["Old schema and data"] --> B["Expand: add new structure"]
    B --> C["Migrate: backfill and reconcile"]
    C --> D["Switch: app uses new structure"]
    D --> E["Observe: no old versions remain"]
    E --> F["Contract: drop old structure/data"]
    F --> G["Post-verify and retain backup per policy"]
```

Example migrating `orders.legacy_status` to `orders.status`:

1. Add column `status` without dropping `legacy_status`.
2. Backfill data, verify mapping by `order_id`, and handle NULL/anomalous rows.
3. Update the app to read/write `status`, syncing with the old source during transition if older app versions still run.
4. Confirm all workers, reports, and old app versions no longer depend on `legacy_status`.
5. Keep backups/original data sources through the observation window.
6. Only with sufficient evidence, ship `dropColumn` in a separate changeset.

Expand-contract does not automatically guarantee zero downtime; DDL can still take locks, affect replication, or slow the application depending on the DBMS.

## 10. Choosing the Right Recovery Source

### 10.1. Primary-Key Archive

Use when you need selective restoration of original values for a set of records. Requires stable IDs, a consistent capture point, source data, verification queries, and proper access control. An in-database archive does not protect against an incident that wipes out the whole database.

### 10.2. Independent Backup/Snapshot

Use when facing table loss, column loss, wide bad DML, or full database recovery. **Having a backup does not mean you can restore**: verify consistency, integrity, access permissions, and restore duration.

### 10.3. Point-in-Time Recovery (PITR)

Where supported by the DBMS and transaction logs, PITR brings a database copy back to a moment right before migration. Once the application has generated new transactions, never blindly overwrite all of production back to an old point, as that destroys valid data. Instead you can:

1. Restore into an isolated temporary database.
2. Extract the target records or original values needing recovery.
3. Reconcile against current production state.
4. Apply a compensating changeset or controlled merge operation.
5. Verify invariants and side effects in integrated systems.

### 10.4. RPO and RTO

- **RPO:** maximum acceptable data loss, usually expressed as a time interval.
- **RTO:** maximum acceptable time to restore critical functionality.

If RPO is a few minutes while backups run daily, the plan falls short. If restoring takes three hours while RTO is one hour, an existing backup still fails requirements. Rehearse realistically on production-like data and infrastructure.

### 10.5. Security and Retention Compliance

If a change is designed to permanently purge personal data, never create an unauthorized copy merely for easy rollback. Respect retention permissions, retention periods, encryption, access controls, and post-incident cleanup of temporary data.

## 11. Preconditions: Blocking Bad Input States

Preconditions check state **before Liquibase executes a changeset**. They do not back up data, cannot prove post-change SQL is right, and remain subject to race conditions.

PostgreSQL example: shrink `customer_code` from a wider type down to `varchar(40)` only if no values exceed the limit:

```yaml
databaseChangeLog:
  - changeSet:
      id: 020-shorten-customer-code
      author: database-team
      dbms: postgresql
      preConditions:
        - onFail: HALT
        - tableExists:
            schemaName: app
            tableName: customers
        - sqlCheck:
            expectedResult: "0"
            sql: >
              SELECT COUNT(*)
              FROM app.customers
              WHERE customer_code IS NOT NULL
                AND char_length(customer_code) > 40
      changes:
        - modifyDataType:
            schemaName: app
            tableName: customers
            columnName: customer_code
            newDataType: varchar(40)
```

If any value exceeds 40 characters, the precondition fails and with `onFail: HALT`, Liquibase stops instead of attempting the type change. This check still does not inspect every dependency, concurrent write, index, constraint, or cast behavior across other DBMSs.

### 11.1. Failure Policies to Understand Properly

| Policy | General meaning | Remember |
|---|---|---|
| `HALT` | Stop when condition is not met | Suitable for mandatory safety checks |
| `WARN` | Warn, proceed per policy | May continue under unintended conditions |
| `CONTINUE` | Skip changeset on that run | Does not prove the change executed |
| `MARK_RAN` | Mark as handled even though change did not run | Easily hides missing migrations without post-verification |

Supported values depend on precondition scope and Liquibase version. In particular, never use `MARK_RAN` as an "error bypass" on a destructive change before checking DBMS state.

### 11.2. Independent Post-Migration Verification

For example, after `modifyDataType` runs, verify the column schema is actually `varchar(40)`, data conforms to value domains, and the app still works. Passing `validate`/`update-sql` or preconditions **does not replace** querying live database metadata and invariants.

## 12. Checks Before Running `update`

Before running a destructive migration, lock down:

- Database URL, DBMS/version, schema, user, and privileges.
- Root changelog, `include`/`includeAll` files, revision, and `sqlFile` paths.
- Context/label filters, property substitutions, and DBMS-specific SQL variants.
- State of `DATABASECHANGELOG`, checksums, and deployment locks.
- Expected change set and affected row/object counts.
- Backup policy, rollback plan, and approvers.

Illustrative CLI commands (with credentials configured securely):

```bash
liquibase --changelog-file=db/changelog.yaml validate
liquibase --changelog-file=db/changelog.yaml status --verbose
liquibase --changelog-file=db/changelog.yaml update-sql
```

`validate` checks the changelog within Liquibase's capabilities; `status` shows pending changesets; `update-sql` lets you review planned SQL. **None of these commands proves a `DROP` is safe or that backups can recover data.** Test on a production-like environment and inspect SQL for your exact DBMS/version.

### 12.1. Identifying Changeset History

```sql
SELECT ID, AUTHOR, FILENAME, DATEEXECUTED, EXECTYPE, MD5SUM
FROM DATABASECHANGELOG
ORDER BY DATEEXECUTED, ORDEREXECUTED;
```

History shows which changesets Liquibase recorded; it does not contain pre-`UPDATE` or pre-`DELETE` row datasets. Checksums verify changeset definition integrity, not schema or data snapshots.

Never delete `DATABASECHANGELOG` rows, change IDs/authors/paths, or run `clearCheckSums` just to force a destructive change to re-run.

### 12.2. Filters That Can Alter Scope

A changeset with `contextFilter`, `labels`, or `dbms` can be selected differently across dev/staging/production. `runAlways` and `runOnChange` also affect re-execution. Never treat filters as your sole security guardrail: you also need DBMS privileges, approvals, and deployment procedures.

If `${targetSchema}` points to the wrong schema, the exact same SQL can destroy another table. Inspect SQL after property substitution in the target environment.

## 13. Transactions and Partial Application Errors

Liquibase usually runs changesets in transactions when the DBMS and operation allow it. Yet not all DDL shares identical transactional behavior; some DBMSs trigger implicit commits or restrict DDL rollbacks. With `runInTransaction: false`, if a changeset holds multiple statements, a mid-run failure can leave partially altered data/schema.

| State at failure | What to check | Approach |
|---|---|---|
| Uncommitted, transaction still valid | DBMS rollback support, locks, transactions | Roll back transaction; reconcile live data |
| Committed yet history not updated | Which SQL statements took effect | Do not blindly retry; reconcile history and DBMS |
| Subset of statements committed | Which data/objects changed | Isolate scope and repair selectively |
| App kept writing post-migration | New valid transactions may be overwritten by rollback | Audit/versioning, temp DB restore, or forward-fix |
| CDC/events already emitted externally | Need to compensate side effects | Reconcile downstream; emit controlled compensating events |

**Idempotency does not mean reversibility.** An `UPDATE status='OPEN' WHERE status IN (...)` may do little on a second run yet still erased source values on the first run. Never enable `runAlways` to handle retries unless safety is proven.

## 14. Organizing Deployments with Spring Boot and CI/CD

When Spring Boot integrates Liquibase and runs migrations on startup, multiple replicas may start checks/updates close together. `DATABASECHANGELOGLOCK` coordinates Liquibase processes within the same history scope, yet does not replace DBMS locks or block changes made outside Liquibase.

Example changelog startup config:

```yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
```

A destructive change can break older applications still running during a rolling deployment. For high-risk changes, consider a **standalone migration job in CI/CD**, run after schema/data approvals and properly sequenced against application rollouts that depend on the new structure.

### 14.1. Suggested Control Gates

| Gate | Required evidence | If failed |
|---|---|---|
| SQL review | Set of IDs, data, tables/columns, and dependencies | Block merge |
| Risk triage | Classified information loss and non-DBMS side effects | Postpone release |
| Preflight | `validate`, `status`, `update-sql`, invariants | Halt |
| Backup/restore | Valid copy, restore drill, RPO/RTO | Halt |
| Compatibility | No app/worker still needs old schema | Defer contract phase |
| Approval | Sign-off from database and business owners | Block production run |
| Update | Monitor Liquibase and DBMS execution | Isolate on error |
| Post-verification | Schema, data, app, and downstream pass | Trigger runbook |
| Cleanup | Archive retained/purged per retention policy | Never purge recovery source early |

Use the exact same artifact, Liquibase/JDBC version, changelog, filters, and parameters between preview and update; if any input changes, re-review.

## 15. Runbook When Data Loss Is Detected

A runbook needs clear owners and explicit triggers before deployment. General steps:

```mermaid
flowchart TD
    A["Bad destructive migration detected"] --> B["Stop retries / restrict related writes"]
    B --> C["Identify changeset, SQL, timestamp, transaction"]
    C --> D{"Uncommitted and DBMS supports rollback?"}
    D -- "Yes" --> E["Roll back transaction + verify"]
    D -- "No" --> F{"Exact snapshot exists and no new writes?"}
    F -- "Yes" --> G["Selectively revert by ID"]
    F -- "No" --> H{"Backup/PITR or reliable audit exists?"}
    H -- "Yes" --> I["Restore temp DB + reconcile + forward-fix"]
    H -- "No" --> J["Contain damage, resolve with business"]
    E --> K["Verify DB, app, downstream"]
    G --> K
    I --> K
    J --> K
```

### 15.1. Before Choosing a Recovery Path

Determine:

- Changeset ID/author/file and `EXECTYPE`.
- DBMS, schema, account, timestamp, and committed statements.
- Affected tables/columns/rows and external systems.
- Whether new business writes occurred after the snapshot point.
- Source of original data and reliability of backups/audits.
- Remaining time under RTO and tolerable data loss under RPO.
- Who authorizes halting/resuming writes and the approved recovery plan.

### 15.2. Never Auto-Restore Everything Once New Writes Exist

Restoring production to an old snapshot can wipe out valid orders/transactions created afterward. An alternative is restoring to an **isolated temporary database**, extracting original data, reconciling by ID, and shipping a compensating changeset. If exact recovery is impossible, state the limits clearly and handle via business processes; never fabricate original values.

### 15.3. Incident Closure Criteria

Close the incident only when data invariants hold, schemas and privileges match, applications/workers operate cleanly, caches/CDC/reports are reconciled, operational metrics stabilize, and archive retention/cleanup follows policy.

## 16. Hands-On Lab: Evaluating Three Changes

### Scenario A: Dropping `customers.old_phone`

The application already has a new `phone` column, and the count of non-NULL `phone` rows equals total rows.

**Can we drop it immediately?** Not enough evidence. You must verify **values per ID** were migrated accurately, no apps/workers/reports still use `old_phone`, backups can restore, and the compatibility window has closed. A non-NULL row count does not prove phone numbers are right.

### Scenario B: Narrowing `customer_code`

The table has codes up to 70 characters; the team wants to shrink the column from `varchar(100)` to `varchar(40)`.

**Assessment:** Risk of data loss or type-conversion failure. First check:

```sql
SELECT COUNT(*) AS over_limit
FROM app.customers
WHERE customer_code IS NOT NULL
  AND char_length(customer_code) > 40;
```

If the result is non-zero, stop and define a valid mapping; **never silently truncate data**. Even if zero, check whether the application can still generate longer codes, check indexes/constraints, and verify DBMS behavior.

### Scenario C: Deleting `transaction_log` Older Than 90 Days

A `DELETE WHERE created_at < ...` looks cleanly scoped, yet can fail or harm because:

- Inconsistent timezone or cutoff timestamp.
- Data older than 90 days is still needed for reconciliation, legal compliance, or disputes.
- Bad timestamps or NULL values.
- Foreign keys or external systems referencing the rows.
- Unestimated row counts or untested backups.

**Mitigation:** confirm retention policy, preview affected IDs and counts, check dependencies, approve cutoff timestamp, ensure a valid recovery source, and run post-verification.

### Scenario D: Rolling Back Status Two Hours Later

`QUEUED` and `PENDING` were merged into `READY`. The application has already transitioned several `READY` orders to `PROCESSING`.

**Can we run `UPDATE ... SET status='QUEUED' WHERE status='READY'`?** No. It does not know each ID's original status and would overwrite legitimate progress. You need snapshot/audit/CDC data, handling per current state, and a compensating changeset.

## 17. Pre-Approval Decision Matrix

| Question | Required evidence |
|---|---|
| Which objects are destroyed or change semantics? | Exact SQL/changelog, schema, and dependency list |
| Which dataset is impacted? | ID list, COUNTs, distributions, filter conditions |
| Can pre-transform values be inferred from results? | Before/after mapping examples |
| Is there a valid recovery source? | Snapshot/audit/backup/PITR with timestamp |
| Do older apps/workers still use the schema? | Rollout plan and compatibility tests |
| Can recovery complete within RTO/RPO? | Restore drill results |
| Are concurrent writes happening? | Transaction/lock/dual-write/versioning plan |
| What are the preconditions and post-checks? | Queries, expected values, HALT conditions |
| What if SQL partially committed? | Runbook, owner, selective recovery |
| Is keeping original data permitted? | Retention, security, access control, cleanup |

If any mandatory condition fails, **postponing the destructive migration** is far better than deploying and trying to recover afterward.

## 18. Safe Deployment Checklist

### Before `update`

- [ ] Confirmed exact database, schema, user, changelog, commit, and Liquibase version.
- [ ] Identified information-losing delete/overwrite/narrowing operations.
- [ ] Reviewed `dropColumn`, `dropTable`, `delete`, `update`, `sqlFile`, and related SQL.
- [ ] Established baseline by ID, source data, anomalies, and invariants.
- [ ] Checked FKs, views, indexes, functions, triggers, apps, workers, reports, and CDC.
- [ ] Have a legal plan to save original data, or an approved rationale when saving is prohibited.
- [ ] Tested backup/PITR recovery within RTO/RPO.
- [ ] Verified preconditions, `validate`, `status`, and `update-sql`.
- [ ] Evaluated real rollback feasibility, including post-deploy new data.
- [ ] Have approvals, monitoring, stop conditions, and an accountable owner.

### After `update`

- [ ] Cross-checked `DATABASECHANGELOG`, checksums, and logs.
- [ ] Verified schema/constraints, data by ID, and business invariants.
- [ ] Confirmed no out-of-scope objects or rows were destroyed.
- [ ] Tested applications, workers, APIs, reports, and downstream systems.
- [ ] Checked locks, transactions, replication, error rates, and performance.
- [ ] On incident, avoided blind retries or deleting history.
- [ ] Retained recovery sources through the valid window, then cleaned up per retention policy.

## 19. Conclusion

Identifying destructive or irreversible changes means **analyzing impact and proving recoverability**, not merely checking whether Liquibase supports a rollback statement. What needs protection is not just table/column names, but **original values, data relationships, new transactions, application contracts, and side effects on external systems**.

Liquibase standardizes changelogs, changesets, preconditions, checksums, and update history. Yet **accurate recoverability** exists only with trustworthy source data, sound transaction handling, tested snapshots/backups/PITR, and rehearsed runbooks. When those conditions are not met, the right path is usually **expand–migrate–contract**, keeping old objects through an observation phase, or deferring destructive actions rather than assuming rollback will fix every consequence.
