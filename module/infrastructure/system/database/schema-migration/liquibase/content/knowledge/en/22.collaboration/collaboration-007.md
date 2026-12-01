# Reviewing Migrations in Pull Requests

## 1. Why Migrations Must Be Reviewed as a Distinct Risk Category

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, learners master managing schema and data changes with Liquibase via changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. When a database change is submitted in a pull request (PR), reviewers must evaluate **changelog code, executed SQL, existing data, concurrently running application versions, and recoverability**.

A PR adding a column may be only a few lines of YAML:

```yaml
- changeSet:
    id: 20261119-add-order-status
    author: team-orders
    changes:
      - addColumn:
          schemaName: app
          tableName: orders
          columns:
            - column:
                name: status
                type: varchar(24)
```

Yet reviewers still must answer:

- Is `app.orders` actually the object this service should modify?
- Are the new column's nullability and default appropriate for existing rows?
- Will older application versions keep working once the column appears?
- Is a data backfill required? If so, what is its scope and duration?
- Which databases will run this changeset, and what evidence confirms the right target environment?
- If application deployment fails after the schema has changed, does the schema need rolling back?
- If rollback only recreates structure while losing data, where will the team restore values from?

Reviewing a migration differs from reviewing a typical Java function because its effects persist long-term in the database, are hard to undo, impact multiple application versions, and do not always fit inside a single transaction.

### Learning Objectives

After this lesson, you will be able to:

1. Structure migration PR reviews by scope, risk, and evidence.
2. Verify changeset identity, changelog order, includes, checksums, and immutability of deployed migrations.
3. Evaluate DDL, DML, preconditions, context/label/DBMS filters, and dialect-specific SQL.
4. Spot data risks, locking, transactions, performance impacts, and recoverability gaps.
5. Check compatibility between the new schema and actively running application versions.
6. Assess rollbacks, forward fixes, backups, and handling procedures for partially failed migrations.
7. Require proper evidence from `validate`, `status`, `update-sql`, tests, and post-checks.
8. Integrate suitable quality gates into CI/CD while preserving human review accountability.

**Principle:** A migration PR is ready to merge only when reviewers clearly understand what the database will change, which data may be affected, whether application versions stay compatible, and how the team will respond if actual results diverge from expectations.

## 2. Determine PR Scope Before Reading Line by Line

Start by identifying what the PR is doing and at which stage the change deploys. Not every PR touching a changelog carries the same risk.

### 2.1. Categorizing Changes

| Category | Examples | Core review focus |
|---|---|---|
| Structural addition | Add table/column/index | Defaults, nullability, locking, privileges, old-app compatibility |
| Structural modification | Rename/modify datatype/constraint | Data loss, dependencies, DDL duration |
| Structural removal | Drop column/table/view | Data loss, dependencies, contract timing |
| Data transformation | Update/backfill/delete/insert-select | Mapping, row counts, idempotency, snapshots, and rollback |
| Stored logic | View/function/procedure/trigger | DBMS, delimiters, privileges, dependencies, and behavioral tests |
| Operational | Context, label, parameter, include | Selecting the right changesets and right environments |
| Drift synchronization | Diff-changelog, baseline | Reference/target, unexpected objects, history |

One PR can span multiple categories. For example, adding a column, backfilling, and adding `NOT NULL` are three changes with distinct safety requirements; consider splitting into phases if applications or data cannot transition atomically.

### 2.2. Read Business Intent Before Evaluating the Solution

Reviewers need to understand:

- What business problem requires the migration?
- What must the before and after states look like?
- Which tenants, tables, partitions, or records are affected?
- Are there retention, audit, privacy, or financial reconciliation requirements?
- Which applications read/write this object?
- Must the change complete in one release, or can it roll out across phases?

If a PR simply says "add new status field" without explaining the data source, mapping, and how the application transitions to the new field, reviewers lack enough information to conclude the migration is sound.

### 2.3. Identify All Related Resources

Review the entire change set introduced by the PR, especially:

- The root changelog and included changelogs.
- New changesets or related edits.
- SQL files referenced via `sqlFile`.
- Liquibase/Spring Boot configuration and parameters if modified.
- Entities, repositories, queries, APIs, workers, or batch jobs using the new schema.
- Migration tests, integration tests, and operational runbooks if present.

Never review only the YAML file edited directly. Changing an include path or SQL resource can make actual execution completely different from what appears in a single file.

## 3. Sequential Review Workflow

An easy-to-follow review sequence:

```mermaid
flowchart TD
    A["Understand PR goal and scope"] --> B["Check changelog and changeset identity"]
    B --> C["Review DDL, DML, preconditions, and filters"]
    C --> D["Assess data, dependencies, and performance"]
    D --> E["Verify app compatibility and rollout"]
    E --> F["Evaluate rollback / recovery"]
    F --> G["Inspect tests, validate, status, update-sql"]
    G --> H{"Sufficient evidence and safety conditions?"}
    H -- "Not yet" --> I["Comment requesting fixes or additional evidence"]
    H -- "Yes" --> J["Approve per repository policy"]
```

This sequence helps reviewers grasp intent before zooming in on syntax. If a severe destructive operation is spotted, pause detailed review and ask the author to clarify impact and recovery first.

### 3.1. Distinguishing Blockers from Improvement Suggestions

- **Blocker:** Potential accidental data deletion, wrong database/schema, application incompatibility, changes lacking recovery plans, non-runnable migrations, or missing mandatory evidence.
- **Request changes:** Missing critical preconditions, unclear SQL, wrong changeset order, missing tests for data branches.
- **Suggestion:** ID/author naming, descriptions, file layout, changeset granularity, or documentation that could be clearer without altering risk.

Never downgrade a data-loss risk to an optional nit simply because the diff is small. Conversely, avoid blocking PRs merely over stylistic preferences that do not affect safety or maintainability.

## 4. Verifying Changeset Identity and Immutability

Liquibase identifies changesets primarily via `id`, `author`, and the changelog path identifier (which may be affected by `logicalFilePath`). These values tie directly to history in `DATABASECHANGELOG`.

### 4.1. New Changesets Must Have Stable Identifiers

Example:

```yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-add-orders-status
      author: team-orders
      changes:
        - addColumn:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: status
                  type: varchar(24)
```

Review questions:

- Is the ID clear in purpose and unique across changesets within the same changelog identity?
- Does `author` follow project traceability conventions?
- Is the changelog file path stable?
- Is the changeset placed inside a properly ordered included file?
- Was an already-deployed changelog file accidentally renamed or moved, altering identity?
- Was an old executed changeset edited instead of adding a new changeset?

IDs may include dates or ticket keys per team conventions. No single format fits every project, yet identifiers must be unique, traceable, and stable.

### 4.2. Never Edit Deployed Changeset Content to Alter Behavior

Once a changeset has run in any environment, its content is part of migration history. Editing the SQL, change type, or external SQL file can produce a checksum mismatch against recorded values.

Example changeset:

```yaml
- changeSet:
    id: 101-backfill-status
    author: team-orders
    changes:
      - sql:
          sql: >
            UPDATE app.orders
            SET status = 'OPEN'
            WHERE legacy_status = 'NEW'
```

If staging already executed this content and a PR alters the `WHERE` clause under the same ID, staging and production will execute different behavior. The standard approach is creating a new changeset for the fix/compensation, stating its reason and conditions clearly.

Cases requiring metadata repair due to historical errors must follow an approved procedure. Never manually delete `DATABASECHANGELOG` rows or refresh checksums to mask discrepancies.

### 4.3. `runOnChange` and `runAlways` Require Special Review

- `runOnChange: true` lets a changeset re-run when its definition changes according to Liquibase's checksum mechanism. Common for replaceable view/procedure definitions.
- `runAlways: true` marks a changeset eligible to run on every matching update, even when unchanged.

Reviewers must ask:

- Is the operation safe to re-execute?
- Does it cause side effects or duplicate data writes?
- Is this genuinely a replaceable object definition rather than a one-time migration?
- If it re-runs, how will rollback and history be interpreted?
- Do whitespace/comment-only edits affect checksums in this version?

Never use `runAlways` to retry a failed changeset or bypass the new-changeset workflow.

## 5. Inspecting Changelog Structure and Deployment Order

### 5.1. Root Changelog, `include`, and `includeAll`

Reviewers must know exactly where new changesets are loaded from:

```yaml
databaseChangeLog:
  - include:
      file: db/changelog/001-schema.yaml
  - include:
      file: db/changelog/002-orders.yaml
  - includeAll:
      path: db/changelog/releases
```

Review questions:

- Is the new file included by the active root changelog?
- Do paths work when executed via CLI, classpath, or Spring Boot JAR?
- Could `includeAll` accidentally load raw SQL files or drafts?
- Do file names sort deterministically when migrations depend on one another?
- Are there circular includes or a single changeset loaded via multiple paths?
- Did any path change affect identities of already-deployed changesets?

Keep plain SQL in a separate directory when referenced via `sqlFile`; do not let `includeAll` scan them as changelogs by mistake.

### 5.2. Changeset Order Must Respect Dependencies

Example creating tables first, then adding a foreign key:

```yaml
databaseChangeLog:
  - changeSet:
      id: 201-create-customers
      author: team-orders
      changes:
        - createTable:
            schemaName: app
            tableName: customers
            columns:
              - column:
                  name: customer_id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false

  - changeSet:
      id: 202-create-orders
      author: team-orders
      changes:
        - createTable:
            schemaName: app
            tableName: orders
            columns:
              - column:
                  name: order_id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: customer_id
                  type: bigint
        - addForeignKeyConstraint:
            baseTableSchemaName: app
            baseTableName: orders
            baseColumnNames: customer_id
            referencedTableSchemaName: app
            referencedTableName: customers
            referencedColumnNames: customer_id
```

Review dependencies across tables, views, functions, indexes, sequences, triggers, and data. A changeset may look valid in isolation yet fail at runtime because a referenced object does not exist yet or existing data violates a constraint.

### 5.3. Split Changesets Along Controllable Boundaries

A single changeset holding multiple operations sharing one transaction boundary can be sensible. However, adding a column, backfilling millions of rows, building a slow index, and dropping an old column inside one changeset makes failure diagnosis and rollback very hard.

Consider splitting:

1. Expand schema.
2. Backfill data in batches.
3. Verify and switch applications.
4. Contract/drop old structures after the compatibility window.

Splitting is not an end in itself; boundaries should reflect verification checkpoints, recoverability, and rollout ordering.

## 6. Reviewing DDL: Adding, Modifying, and Dropping Objects

### 6.1. Adding Columns

When reviewing `addColumn`, check:

- Do data type and length match the business domain?
- Nullable or `NOT NULL`? What values will existing rows receive?
- Is a default needed for existing rows or only new inserts?
- Is the default a constant or a DBMS-specific expression?
- Are indexes, constraints, or comments needed?
- Can older app versions safely ignore the new column?
- Does adding the column lock or rewrite the table on the target DBMS/version?

Example adding a nullable column:

```yaml
- changeSet:
    id: 301-add-order-source
    author: team-orders
    changes:
      - addColumn:
          schemaName: app
          tableName: orders
          columns:
            - column:
                name: source
                type: varchar(32)
```

This is generally a more compatible expand step than immediately adding a `NOT NULL` column, though you must still check DBMS behavior, table size, and defaults/locks.

### 6.2. Adding NOT NULL or Constraints

When a table already holds data, never assume a new column already has valid values for every row. A safer sequence is typically:

1. Add a nullable column, or use a default evaluated and supported by the DBMS.
2. Backfill data.
3. Check NULL counts and mappings.
4. Ensure applications write the new values.
5. Add the constraint in a separate changeset once data satisfies the condition.

Example precondition halting when NULLs remain:

```yaml
- changeSet:
    id: 302-enforce-order-source-not-null
    author: team-orders
    preConditions:
      - onFail: HALT
      - sqlCheck:
          expectedResult: "0"
          sql: >
            SELECT COUNT(*)
            FROM app.orders
            WHERE source IS NULL
    changes:
      - addNotNullConstraint:
          schemaName: app
          tableName: orders
          columnName: source
          columnDataType: varchar(32)
```

Preconditions only evaluate at check time. If applications can still write NULLs between the check and the DDL statement, a race condition exists. Control writes or use appropriate DBMS mechanisms.

### 6.3. Modifying Data Types

`modifyDataType` can truncate, round, overflow, or fail type conversion. Reviews require evidence of current value distributions, min/max values, lengths, and uncastable values.

PostgreSQL example checking codes exceeding 40 characters:

```sql
SELECT COUNT(*) AS over_limit
FROM app.customers
WHERE customer_code IS NOT NULL
  AND char_length(customer_code) > 40;
```

If the result is non-zero, never truncate data silently. Require a business decision or an approved mapping. Check queries and type syntax must match your actual DBMS.

### 6.4. Renaming or Dropping

Renaming may preserve data yet break compatibility with older apps. Dropping destroys data and cannot be recovered by recreating an empty column/table.

For `dropColumn` or `dropTable`, reviewers must require:

- Evidence that no consumers still use the object.
- List of DBMS and application dependencies.
- An expand–contract plan if rolling deployments apply.
- Valid backups/archives/PITR and retention windows.
- Recovery scenarios if new app versions fail after contracting.
- Review of generated SQL, locks, and cascade scope.

Never approve `CASCADE` merely to bypass dependency errors without knowing exactly which objects will be dropped.

## 7. Reviewing DML and Data Transformations

DML is often harder to review than DDL because valid syntax does not prove the mapping is right.

### 7.1. Scoping Affected Data Sets

For every `UPDATE`/`DELETE`, ask:

- Does the `WHERE` predicate target the exact intended ID/tenant set?
- What is the expected row count?
- Are there NULLs, dirty data, or out-of-range values?
- Is it rerunnable? If retried, will it double-update or overwrite?
- Are applications concurrently writing rows?
- Are original values saved if the transformation is lossy?
- Are post-check queries and stop thresholds defined?

Example:

```sql
UPDATE app.orders
SET status = 'OPEN'
WHERE legacy_status IN ('NEW', 'PENDING');
```

Reviewers must not glance at `WHERE` and assume safety. Check `legacy_status` distribution, row counts, mapping semantics, and rows that already have a new `status`.

### 7.2. Mappings Must Be Documented Explicitly

| Old value | New value | Rule |
|---|---|---|
| NEW | OPEN | Transition status |
| PENDING | OPEN | Merge into same status |
| PAID | PAID | Keep unchanged |
| CANCELLED | CANCELLED | Keep unchanged |
| NULL | Undefined | Requires business decision |

If two old values collapse into one new value, the mapping cannot be reversed from the result alone. Preserve source values keyed by ID, audit logs, or another authorized recovery source.

### 7.3. Idempotency and Reversibility Are Distinct Criteria

An SQL statement can be safe to re-run without altering more rows while still destroying information on the first pass:

```sql
UPDATE app.orders
SET status = 'OPEN'
WHERE status IN ('NEW', 'PENDING');
```

Subsequent runs find no matching rows, yet the original `NEW`/`PENDING` distinction is gone. Reviewers must evaluate separately:

- **Idempotency:** does re-running cause additional side effects?
- **Reversibility:** can prior values be restored accurately?
- **Atomicity:** do statements commit/roll back together?
- **Consistency:** are business invariants upheld throughout?

### 7.4. Large Backfills Require an Operational Plan

If a migration updates millions of rows, require the author to provide:

- Estimated row counts, data volume, and duration.
- Batch size, checkpoints, and resumability.
- Locking, transaction duration, WAL/redo logs, and replication lag.
- Indexes/triggers impacting throughput.
- Execution window fitting SLAs or maintenance windows.
- Progress measurement and stop conditions.
- Per-batch and post-migration reconciliation.

A single changeset running full-table DML can hold transactions open too long and strain the DBMS. A dedicated backfill job or phased migration may be needed; pick the approach fitting consistency and operational needs.

## 8. Reviewing Preconditions and Filters

### 8.1. Which Assumption Does the Precondition Guard?

Preconditions should protect critical changeset assumptions, such as table/column existence, data thresholds, or absence of conflicting objects.

Example:

```yaml
preConditions:
  - onFail: HALT
  - tableExists:
      schemaName: app
      tableName: orders
  - columnExists:
      schemaName: app
      tableName: orders
      columnName: legacy_status
```

Reviewers must ask:

- Does the condition directly guard this change?
- Does it inspect the right schema/catalog?
- Could permissions or default schema cause false results?
- On failure, is the behavior `HALT`, `WARN`, `CONTINUE`, or `MARK_RAN`?
- Is there a race condition between check and execution?
- What independent post-check confirms the outcome?

For mandatory safety guards, `onFail: HALT` is far easier to observe than continuing or marking ran. `MARK_RAN` can record the changeset in history even though its change never ran; require strong justification and post-verification.

### 8.2. Contexts, Labels, and DBMS

Context, label, and DBMS filters can cause a changeset to run in one environment and not another.

Review:

- Are contexts passed explicitly in the pipeline?
- Do label filters use valid logical expressions and version syntax?
- Could dev/test changesets be picked up in production by mistake?
- Does `dbms` properly scope dialect-specific SQL?
- Does omitting a filter still allow the changeset to run?
- Are filters mistakenly relied upon as the sole security control?

Never assume a changeset with a context/label is automatically excluded when the pipeline omits filters. Behavior depends on declarations and Liquibase version; verify with `status` against target configuration.

## 9. Reviewing External SQL via `sqlFile`

When a changeset references an SQL file, that file is part of the migration and must be reviewed alongside the changelog.

Example:

```yaml
- changeSet:
    id: 401-create-order-view
    author: team-orders
    dbms: postgresql
    runOnChange: true
    changes:
      - sqlFile:
          path: sql/views/v_order_summary.sql
          relativeToChangelogFile: true
          encoding: UTF-8
          splitStatements: false
```

Reviewers check:

- Is the SQL file included in the PR at the exact path?
- Does the path work from CLI/classpath/JAR?
- Is the SQL DBMS-specific and scoped with `dbms`?
- Do `splitStatements`/`endDelimiter` split functions/procedures cleanly?
- Could `stripComments` accidentally remove optimizer hints or meaningful comments?
- Does the file contain hardcoded secrets or environment details?
- Was an already-deployed SQL file edited, impacting its checksum?
- Does a dedicated rollback file exist, and what does it actually restore?

Never review a changelog while skipping the SQL file. A syntactically valid SQL file can still be referenced via a broken path or run against the wrong environment.

## 10. Assessing Transactions, Locking, and Performance

### 10.1. Transactional DDL Depends on the DBMS

Do not assume every DBMS shares the same transactional DDL guarantees. Some operations trigger implicit commits, acquire heavy locks, or cannot roll back as the application expects. Liquibase's `runInTransaction` must be evaluated alongside the SQL statements and DBMS.

If a changeset uses `runInTransaction: false`, reviewers must understand the state if the second statement fails after the first already committed. In multi-statement changesets, partial application can occur without history reflecting it cleanly.

### 10.2. Locks and Downtime

For every significant DDL/DML change, evaluate:

- Lock mode and lock hold duration.
- Risk of queuing behind long-running transactions or deadlocking.
- Whether large tables require a full rewrite or scan.
- Whether index creation can run online/concurrently, and how the DBMS requires transactions to be configured.
- Impact on replication, CDC, backups, and connection pools.
- Whether a maintenance window or multi-phase rollout is needed.

For instance, PostgreSQL `CREATE INDEX CONCURRENTLY` has specific transaction rules and cannot be reviewed like a standard `CREATE INDEX`. SQL must be tested on the exact DBMS version and executor.

### 10.3. Reviewing Data Scale

A 5-line SQL statement can update 50 million rows. Require authors to supply data volume estimates and verification methods. Never accept "the SQL is simple so it will be fast" in place of evidence.

## 11. Reviewing Rollback and Recovery in PRs

### 11.1. Do Not Equate Structural Rollback with Data Recovery

For example, dropping a column and adding it back in rollback only recreates structure—it does not restore per-row values. For DML that merges statuses, truncates strings, or deletes rows, exact recovery requires a keyed source backup or PITR.

### 11.2. Mandatory Questions

- Does the change type support automatic rollback on this DBMS/version?
- If not, is an explicit manual rollback defined?
- Can the rollback safely run after applications have written new data?
- Could it destroy valid transactions created post-deploy?
- Which backup, archive, audit, or PITR mechanisms are needed?
- Has restore been tested on a production-like environment?
- If safe rollback is impossible, what forward-fix is prepared?
- Who decides to halt writes, execute recovery, and reopen service?

### 11.3. Example Rollback Valid Only Within a Controlled Window

```yaml
- changeSet:
    id: 501-merge-order-status
    author: team-orders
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

This rollback relies on a keyed snapshot table. Yet if the application updated a row to `OPEN` for legitimate business reasons after the migration, `o.status='OPEN'` cannot tell the two apart. Reviewers must require write controls or row versioning/auditing and reject blind rollbacks.

### 11.4. RPO and RTO

When a PR contains hard-to-reverse changes, verify the recovery plan satisfies:

- **RPO:** maximum acceptable data loss measured in time.
- **RTO:** maximum acceptable downtime to restore service/functionality.
- Have backups/PITR been rehearsed?
- Is restoring to a temporary DB and merging newly written data accounted for?
- Can side effects in CDC, events, caches, or reports be handled?

"We have backups" is insufficient evidence without knowing restore duration or how post-deploy writes will be reconciled.

## 12. Application Compatibility: Reviewing by Rollout Order

Migrations rarely deploy instantaneously across all service instances. During rolling deployments, old and new versions coexist. Reviews must check **whether the schema and apps stay compatible at every rollout step**.

### 12.1. Expand-Contract

```mermaid
flowchart LR
    A["Old app + old schema"] --> B["Expand: add new column"]
    B --> C["New app reads/writes new structure"]
    C --> D["Backfill and verify"]
    D --> E["Remove old consumers"]
    E --> F["Contract: drop old column"]
```

Example migrating `legacy_status` to `status`:

1. Add nullable `status`; keep `legacy_status`.
2. Deploy app code able to read/write the new structure while maintaining compatibility during transition.
3. Backfill in batches, reconciling by ID.
4. Move all workers, APIs, reports, and jobs to the new structure.
5. Observe across sufficient business cycles to confirm no legacy consumers remain.
6. Drop `legacy_status` in a separate PR/release.

Reviewers should request proof that monthly/quarterly batch jobs have also migrated; "no queries seen for a few days" is insufficient for long-cadence consumers.

### 12.2. Backward and Forward Compatibility

A well-prepared PR clearly states:

- Minimum application version compatible with the new schema.
- Whether schema deploys before the app or vice versa.
- Whether old app instances can read/write during transition.
- Whether rolling back the app requires the old schema.
- When contracting is permitted.
- Whether feature flags or dual-writes are needed.

Never combine a breaking schema change and an app cutover in one step when rolling deployments lack a compatibility layer.

## 13. Required Test Evidence in PRs

A migration PR should carry evidence proportional to its risk. Not every change needs a massive test suite, yet destructive/data migrations must never ship with only a `validate` screenshot.

### 13.1. Verification Layers

| Layer | Purpose | Evidence |
|---|---|---|
| Changelog structure | Valid definitions and resources | `validate`, code review |
| Changeset selection | Intended changesets targeted on target DB | `status --verbose` |
| Planned SQL | Inspect DDL/DML effects | `update-sql`, output review |
| Migration integration | DBMS accepts the changes | Run on matching DBMS/version |
| Data | Mappings and invariants hold | Query assertions, row counts, ID sets |
| Rollback/recovery | Failures recoverable per runbook | Rollback/restore rehearsal on clone |
| Application | Apps and workers remain compatible | Integration/smoke tests |
| Operations | Locks/latency within bounds | Execution duration, metrics, replication |

### 13.2. Validate, Status, and Update-SQL

Illustrative CLI commands with securely configured connections:

```bash
liquibase --changelog-file=db/changelog.yaml validate
liquibase --changelog-file=db/changelog.yaml status --verbose
liquibase --changelog-file=db/changelog.yaml update-sql
```

- `validate` checks changelogs against Liquibase rules; it does not prove runtime SQL or data correctness.
- `status` shows pending changesets for current history and filters.
- `update-sql` previews planned SQL; it is not an actual run and does not measure all locks/side effects.

Confirm exact option/command names and behaviors for your project's Liquibase version. Never hardcode credentials in PRs or logs.

### 13.3. Test Databases Must Match the Target DBMS

If production uses PostgreSQL, testing on H2 cannot prove PostgreSQL syntax, locking, or DDL behavior will succeed. For dialect-specific SQL, use the matching DBMS and version in a supported test environment or container.

Test all of:

- Clean fresh database (fresh install).
- Database with existing changeset history (upgrade path).
- Representative data, NULLs, duplicates, and edge cases.
- Retries or mid-flight failures for non-atomic migrations.
- Old/new application versions during rolling deploys.

### 13.4. Post-Checks Must Not Simply Mirror SQL Assumptions

If a changeset sets `status='OPEN'` for a subset of rows, post-check queries must verify mappings by ID/value and confirm out-of-scope rows remained untouched. Do not write assertions identical to the SQL `WHERE` clause without independently verifying business outcomes; if the SQL assumption was wrong, the mirrored assertion will fail silently too.

## 14. Reviewing SQL Files and Non-YAML Changes

If a PR modifies a `sqlFile`, review the full file and parameters governing how it loads/runs:

- `path`, `relativeToChangelogFile`, and whether the resource is packaged in the artifact.
- `encoding` set properly for UTF-8 and Unicode characters.
- `splitStatements` and `endDelimiter` cleanly handling functions/procedures.
- `stripComments` not removing needed optimizer hints or directives.
- SQL matches the target dialect/DBMS and is properly scoped.
- Rollback file exists and what it actually restores.
- Whether an already-deployed file was modified, changing its checksum.

For example, a PostgreSQL function file containing internal semicolons may need `splitStatements: false`; test with the actual executor. An SQL file succeeding in a DBA GUI does not automatically mean Liquibase's JDBC executor parses delimiters identically.

## 15. Checking Configuration and Deployment Environments

A valid changeset can still run in the wrong place due to configuration:

- `spring.liquibase.change-log` pointing to the wrong root changelog.
- Wrong URL, default schema, or catalog.
- Context/label filters omitted or passed incorrectly.
- Property substitution resolving to the wrong schema.
- Different driver or Liquibase version between CI and production.
- `includeAll` pulling in draft files.
- Migration account missing privileges or holding overly broad permissions.

Reviewers should check whether the pipeline pins the artifact, version, URL/secret source, and filters identically between preview and update steps. For production, a dedicated migration job can separate DDL privileges from application runtime privileges, depending on project architecture.

**Never rely on context/label filters as the sole security mechanism.** DBMS permissions, pipeline authorization, approvals, and environment verification remain essential.

## 16. Writing Effective Review Comments

A good review comment specifies **location, risk, missing evidence, and required action**. Avoid vague remarks like "this migration is dangerous" without explaining what could go wrong.

### 16.1. Comment for Unbounded DML Scope

> **Blocker:** The predicate `WHERE status <> 'ARCHIVED'` may match newer statuses whose mapping has not been defined. Please add an explicit allowlist of valid input statuses, an expected row-count query, and ID-based verification assertions before running in production.

### 16.2. Comment for Dropping a Column Too Early

> **Blocker:** This changeset drops `legacy_status` in the same release that switches the application to `status`. During rolling deployment, older instances may still query this column. Please move the contract step to a later release and confirm workers/reports no longer reference the old column.

### 16.3. Comment for Rollback That Does Not Restore Data

> **Blocker:** The current rollback only re-adds an empty `old_note` column, so deleted values are not restored. Please describe the data recovery source, or mark this explicitly as data-irreversible and attach a tested backup/restore plan.

### 16.4. Comment for Editing an Already-Deployed Changeset

> **Blocker:** This changeset may already have run on staging. Modifying SQL under the same ID risks a checksum mismatch or divergent behavior between staging and production. Please keep the old changeset untouched and add a new compensating changeset with its own ID.

### 16.5. Comment for Missing DBMS Testing

> **Request changes:** The migration uses PostgreSQL-specific syntax, yet current evidence only ran on H2. Please add test results on PostgreSQL of the same major version or a production-equivalent environment, including SQL preview and data post-checks.

Comments should guide toward a re-reviewable resolution. When more context is needed, ask the author about data assumptions or rollout order instead of vaguely demanding they "make it safer."

## 17. PR Description Template for Migrations

Authors can be asked to fill out a concise template in the PR description:

```markdown
## Goal
- Business problem:
- Schema/data modified:

## Scope
- Database/DBMS and version:
- Tables/columns/objects:
- Estimated row count:
- Context/label/DBMS filters:

## Deployment
- New changesets:
- Schema/app rollout order:
- Backfill or batching:
- Expected locking/downtime:

## Data Safety
- Preconditions:
- Post-checks/invariants:
- Backup/archive/PITR:
- Is the transformation lossy?

## Rollback and Recovery
- DDL rollback:
- Data recovery:
- Forward-fix if new writes occur:
- RPO/RTO and runbook:

## Evidence
- validate:
- status:
- update-sql:
- DBMS integration test:
- Data assertions:
- App smoke test:
```

This template is a review guide, not a mandatory Liquibase format. Repositories may use their own templates; the aim is giving reviewers sufficient evidence to decide.

## 18. Migration Review Anti-Patterns

| Anti-pattern | Why it is dangerous | Remediation |
|---|---|---|
| Reading only YAML, ignoring SQL files | Actual SQL may differ from assumptions | Review both resources and paths |
| Approving just because `validate` passes | Runtime behavior and data are untested | Require SQL preview, DBMS tests, and post-checks |
| Editing deployed changesets | Checksums/history diverge across environments | Create a new changeset |
| Dropping columns alongside app code changes | Rolling deployments break older apps | Use expand–contract |
| Rollback only recreates the column | Old row data is never restored | Keyed backups/snapshots |
| Not estimating DML row counts | Updates may affect far more rows than intended | Baseline queries and assertions |
| Using `MARK_RAN` to bypass errors | History claims processed though SQL never ran | Investigate actual state |
| Using `runAlways` as retry | Can repeat side effects | Design dedicated retry/idempotency |
| Never testing on the real DBMS | Dialect/transaction/lock differences | Test on matching DBMS/version |
| Blindly accepting auto-generated `diff-changelog` | Can emit unwanted `DROP` statements | Review every single changeset |
| Testing only on empty databases | Misses legacy data and upgrade paths | Test both fresh and populated databases |
| Ignoring infrequent workers/batches | Failures surface days or weeks later | Observe full business cycles |

## 19. Ready-to-Use Review Checklist

### Goal and Scope

- [ ] PR explains the business problem and desired target state.
- [ ] Correct database, schema, table, column, and object types.
- [ ] Impacted apps, workers, batch jobs, reports, and downstream consumers identified.
- [ ] Expected row/object counts estimated.

### Changelogs and Changesets

- [ ] ID/author/path are stable and collision-free.
- [ ] Previously deployed changesets were not modified arbitrarily.
- [ ] Root changelog includes the right files in valid dependency order.
- [ ] Context/label/dbms filters are understood and verified.
- [ ] `runAlways`/`runOnChange` are justified and safe to re-run.
- [ ] SQL files and resources are packaged in the artifact.

### Data and DBMS

- [ ] DML predicates are accurate and mappings are explicit.
- [ ] Appropriate preconditions exist with `HALT` when mandatory requirements fail.
- [ ] Baselines, post-checks, and ID/value invariants are included.
- [ ] NULLs, duplicates, outliers, and edge cases evaluated.
- [ ] Locks, transactions, performance, and replication impact assessed.
- [ ] SQL tested on the target DBMS/version where needed.

### Compatibility and Recovery

- [ ] Rollout order stays compatible with both old and new app versions.
- [ ] Destructive changes are separated from app cutover when needed.
- [ ] Rollback evaluated for both structure and data.
- [ ] Backup/restore/PITR has appropriate evidence.
- [ ] Forward-fix and handling of post-migration writes considered.
- [ ] RPO/RTO, owners, and runbooks are clear.

### Evidence and Operations

- [ ] `validate`, `status`, and `update-sql` results are valid.
- [ ] Integration tests ran on the matching DBMS/version.
- [ ] Data assertions and smoke tests pass.
- [ ] Pipeline uses identical artifact/config/filters between preview and update.
- [ ] Risk-appropriate approvals/quality gates are satisfied.
- [ ] Logs and reports do not expose secrets or sensitive data.

Not every PR needs every item at equal depth. Reviewers may mark items "not applicable" with justification; items directly tied to destructive changes or data loss must never be skipped merely to speed up review.

## 20. Practice Exercise: Reviewing a Migration Pull Request

**Context:** A PR proposes:

1. Adding column `status` to `app.orders`.
2. Converting `NEW` and `PENDING` in `legacy_status` to `OPEN`.
3. Adding `NOT NULL` to `status`.
4. Dropping `legacy_status` in the same changeset.
5. Rollback merely re-adds `legacy_status` as `varchar(24)`.

### 20.1. Issues Reviewers Must Raise

- **Lossy mapping:** after merging values, you cannot tell whether a row was originally `NEW` or `PENDING` without saving source values.
- **Premature `NOT NULL`:** the new column may not be fully backfilled when the constraint runs.
- **Premature drop:** older apps or workers may still read/write `legacy_status`.
- **Incomplete rollback:** re-adding the column does not restore old values.
- **No observation window:** the team has not confirmed rarely run jobs/reports migrated.
- **Missing evidence:** no estimated row counts, keyed post-checks, DBMS tests, or recovery plan.

### 20.2. Recommended Safer PR Structure

**PR/Phase 1 — Expand**

- Add nullable `status`.
- Keep `legacy_status`.
- Update apps to read/write compatibly during transition.
- Test both old and new apps against the same schema.

**PR/Phase 2 — Backfill**

- Store source mappings keyed by ID if authorized.
- Run batched/checkpointed backfill.
- Check distributions, row counts, and mismatches.
- Do not add `NOT NULL` until existing data and new writes comply.

**PR/Phase 3 — Switch**

- Migrate all services, workers, reports, and downstream consumers.
- Observe across full business cycles.
- Maintain recoverability within the defined window.

**PR/Phase 4 — Contract**

- Confirm zero remaining consumers of the old column.
- Obtain backup/restore readiness and approvals.
- Drop the old column in a separate changeset.
- Verify schema, apps, and downstream systems afterward.

### 20.3. Writing the Review Verdict

A strong verdict reads:

> **Request changes.** This PR combines expand, backfill, contract, and rollback inside one changeset. Merging `NEW`/`PENDING` → `OPEN` is lossy, while rollback only recreates an empty legacy column. Please split the migration into phases, provide keyed verification checks, a data preservation/recovery plan, and rolling-deployment compatibility evidence. Once updated, reviewers can re-evaluate SQL, lock duration, and post-checks.

## 21. Conclusion

Reviewing migrations in pull requests is a risk-control activity sitting at the intersection of schemas, data, DBMS internals, applications, and operations. Reviewers must understand business goals, check changeset identity/definitions, evaluate SQL and data impact, inspect dependencies and app compatibility, and confirm evidence-backed tests and recovery plans.

Liquibase provides changelogs, changesets, preconditions, checksums, and history so changes stay traceable. Yet those mechanisms alone do not prove business correctness, replace real DBMS testing, or automatically recover lost data. A strong PR clearly demonstrates **what will change, why it is safe, how it is verified, and how failures will be handled**. Only when reviewers hold solid evidence at every step can migrations roll out safely across environments and application versions.
