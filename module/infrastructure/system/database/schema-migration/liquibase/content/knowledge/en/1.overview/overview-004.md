# Changelog, Changeset, Change Type, and Execution State Concepts

## 1. Context and Goals

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase is used to manage schema and data changes with an auditable history, controlled re-runs, and consistent deployments across environments. The module covers changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD.

Within the **Overview** chapter, this lesson clarifies four foundational concepts: the changelog declares change history; the changeset is the unit Liquibase identifies and executes; the change type describes the operation to perform; and execution state indicates how a change was applied, re-run, or marked complete.

## 2. Changelog: An Ordered Description of Changes

A **changelog** is a file or collection of files describing changes to be applied to a database. A changelog can be written in XML, YAML, JSON, or Liquibase-formatted SQL. Every format represents a list of changesets; a single format should be standardized within a project for readability, review, and automated checks.

A project typically has a root changelog, or master changelog, as the entry point for Liquibase. This file can declare changesets directly or load child files via `include`/`includeAll`. Example structure:

~~~text
src/main/resources/
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        ├── release-2026-11/
        │   ├── 001-create-customer.yaml
        │   └── 002-add-customer-status.yaml
        └── release-2026-12/
            └── 001-create-order.yaml
~~~

The master changelog can load files in a defined order:

~~~yaml
databaseChangeLog:
  - include:
      file: release-2026-11/001-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: release-2026-11/002-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: release-2026-12/001-create-order.yaml
      relativeToChangelogFile: true
~~~

Changelog loading order is part of the deployment plan. If a table-creation changeset is referenced by a foreign-key changeset, the table-creation change must load first. Therefore, keep include order stable, name files clearly, and avoid arbitrarily reordering already-released history. `includeAll` is useful when directories follow a strict naming convention; explicit `include` is better when you want to review the exact order of each file.

A changelog is a declaration of desired changes. It is not a direct snapshot of the current database schema. Liquibase compares declared changesets against the history stored in the database to determine what work remains to be done.

## 3. Changeset: The Unit of Identification and Execution

A **changeset** is the unit of change that Liquibase tracks individually. In structured changelog formats, a changeset typically has three key identifying components:

- **id**: an identifier assigned by the development team, often tied to purpose or sequence.
- **author**: the person or team responsible for declaring the changeset.
- **changelog path**: the logical location of the file containing the changeset; if `logicalFilePath` is configured, that logical path value is used to keep the identifier stable.

The triad of `id`, `author`, and file path forms the identifier Liquibase uses to match a changeset against deployment history. Two changesets with the same `id` but different `author` or different logical path can still be treated as two distinct changesets. Hence, `id` should be unique per author and file with a traceable convention; `author` should remain stable; and file paths must be managed carefully when moving or renaming changelogs.

A changeset can contain one or more change types. They execute in the order declared in the changeset. The example below creates the `customer` table and adds a `status` column in a subsequent changeset:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-01-001
      author: platform-team
      comment: Create customer table
      preConditions:
        - onFail: HALT
        - not:
            - tableExists:
                tableName: customer
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: VARCHAR(255)
                  constraints:
                    nullable: false
                    unique: true
      rollback:
        - dropTable:
            tableName: customer

  - changeSet:
      id: 2026-11-01-002
      author: platform-team
      comment: Add customer status
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
                  defaultValue: ACTIVE
                  constraints:
                    nullable: false
        - createIndex:
            tableName: customer
            indexName: idx_customer_status
            columns:
              - column:
                  name: status
      rollback:
        - dropIndex:
            tableName: customer
            indexName: idx_customer_status
        - dropColumn:
            tableName: customer
            columnName: status
~~~

In this example, the first changeset verifies that the `customer` table does not yet exist before creating it. If the condition is not met, `onFail: HALT` instructs Liquibase to stop so an operator can resolve the database state. The second changeset adds a column and creates an index; the rollback declares the proper reverse order: drop the index first, then drop the column the index depends on.

Once a changeset has been deployed to a shared environment, treat its content as immutable history. If structure or data needs adjustment, create a new changeset to add or modify it. Editing an already-executed changeset can alter the checksum, cause validation errors, or leave environments with diverging histories. If a file must be moved, consider `logicalFilePath` so Liquibase continues recognizing the changeset under its previous logical path.

## 4. Change Type: Describing Database Operations

A **change type** is the kind of operation a changeset instructs Liquibase to execute. In YAML, change types appear inside the `changes` list. Liquibase uses this declaration to generate statements suited to the connected database management system.

Common change types:

| Operation group | Representative change types | Purpose |
|---|---|---|
| Tables and columns | `createTable`, `dropTable`, `addColumn`, `renameColumn`, `modifyDataType` | Create, drop, or modify table structure |
| Constraints | `addPrimaryKey`, `addForeignKeyConstraint`, `addUniqueConstraint`, `addNotNullConstraint` | Protect data integrity |
| Indexes | `createIndex`, `dropIndex` | Create or drop indexes |
| Data | `insert`, `update`, `delete`, `loadData` | Insert, update, delete, or load data |
| Custom statements | `sql`, `sqlFile` | Run SQL when built-in change types cannot express the requirement |
| Other objects | `createView`, `createSequence`, `createProcedure` | Manage views, sequences, and stored procedures |

Prefer structured change types whenever they fully express the requirement. This allows Liquibase to generate DBMS-specific SQL and keeps changelogs easier to read. With custom SQL, syntax can be vendor-dependent; specify DBMS scope, delimiter, or statement splitting rules if needed, and test the generated SQL on the exact target database type.

Not every change type is supported identically across all DBMSs. A change may need distinct implementations for PostgreSQL, MySQL, Oracle, or SQL Server. You can use the `dbms` attribute or environment-appropriate changelogs to restrict where it runs. When using DBMS-specific SQL, document the reason and verify rollback capability.

### Rollback Tied to Change Types

Rollback describes how to undo a changeset when a deployment must be reverted. Some change types can have rollbacks auto-generated by Liquibase; for custom SQL or operations whose reverse cannot be inferred, declare an explicit rollback. Rollbacks must reflect actual impact and be tested on sample data before use in critical environments.

Not every change can be reversed without losing data. For example, `dropTable` or `dropColumn` can discard data; a rollback that recreates the table or column cannot restore deleted data without a backup. For data changes, design a way to restore prior data or choose a forward-fix strategy when rollback is unsafe.

## 5. Controls Affecting Changeset Execution

Beyond change types, a changeset can carry attributes controlling when and under what conditions it runs:

- **preConditions** check database state before execution, such as whether a table, column, or data exists. Preconditions can be placed at the changelog or changeset level.
- **onFail** determines behavior when the condition is not satisfied. `HALT` stops deployment; `WARN` logs a warning and continues; `CONTINUE` skips the changeset in that run; `MARK_RAN` records the changeset as executed even though its inner changes are not run. **onError** controls the case where evaluating the precondition raises an error.
- **context** and **labels** filter changesets by deployment purpose or target group, such as sample data meant only for test environments. These are deployment filters and do not change the changeset identifier.
- **dbms** restricts which database management systems are allowed to execute the changeset.
- **runOnChange** allows re-running a changeset when its content changes the checksum; typically useful for view or procedure definitions updated across versions.
- **runAlways** requires the changeset to run on every Liquibase update run, suitable for certain operations intentionally repeated. Use only when the operation is safe to run multiple times.
- **runInTransaction** defaults to `true` in standard cases so Liquibase executes the changeset inside a transaction if supported by the database. Set to `false` only when the statement or DBMS requires running outside a transaction; account for the possibility of a partially applied changeset if it fails midway.

Preconditions must accurately describe the expected state. For example, `tableExists` only confirms a table exists—it does not prove the table has the right columns, data types, indexes, or constraints. If a table was created manually with the wrong structure, using `MARK_RAN` can mask drift. Check all required properties or halt to resolve drift before continuing.

## 6. Checksums and Deployment History

Liquibase computes a checksum for each changeset and stores that value in the history table. Checksums detect when an already-deployed changeset has had its content altered. When Liquibase encounters a changeset with the same identifier but a different checksum from the stored history, `validate`/`update` can fail with an error to stop deployment history from silently changing.

Key principles:

1. Do not edit a changeset that has already run in a shared environment; create a new changeset to fix or extend it.
2. Do not delete or change the `id`, `author`, or logical path of a released changeset without assessing the impact on its identifier.
3. Use `validCheckSum` only when there is a clear reason and the accepted checksum value has been reviewed.
4. `clear-checksums` is an administrative operation telling Liquibase to recompute checksums on the next run; do not use it as a default workaround to bypass errors caused by editing history.

Liquibase stores history in the Liquibase-managed **DATABASECHANGELOG** table. This table typically stores id, author, filename, execution date, execution order, execution type, checksum, description, and Liquibase version. Exact column names may vary by version, but the primary purpose is linking each changeset to its recorded deployment.

The **DATABASECHANGELOGLOCK** table provides a deployment lock so multiple Liquibase processes do not update the same database concurrently. If a run terminates abnormally, check for active processes and lock status before releasing the lock; never clear the lock just to push `update` through without diagnosing the root cause.

## 7. Reading Execution State

A changeset's state is understood by comparing the changelog against `DATABASECHANGELOG`:

| Observed state | Meaning | How to handle |
|---|---|---|
| Pending / not yet deployed | Present in the changelog without a corresponding record in `DATABASECHANGELOG`, or not run due to current filters | Check order, context, label, dbms, and planned SQL before running update |
| `EXECUTED` | Changeset executed successfully and was recorded in history | Keep the changeset unchanged; use a new changeset for future edits |
| `RERAN` | Changeset was re-executed, typically due to `runOnChange` or `runAlways` | Verify that re-execution is intentional and safe |
| `MARK_RAN` | Liquibase recorded the changeset as executed without running its inner changes per the configured branch | Inspect actual schema; do not assume this proves the SQL was applied |
| Skipped in this run | Changeset did not run due to context/label/dbms or a precondition policy such as `CONTINUE` | Inspect filters and conditions; the changeset may still need to run in another deployment |
| Failed | A statement or check encountered an error; update may have stopped at that changeset | Read the error, inspect transactions and actual schema, then resolve in a controlled manner before re-running |

Pending is an inferred state when comparing the changelog to history, not an `EXECTYPE` value stored for unexecuted changesets. In `DATABASECHANGELOG`, `EXECTYPE` typically indicates how a changeset was recorded, such as `EXECUTED`, `RERAN`, or `MARK_RAN`. A changeset skipped because of a filter is not equivalent to a changeset that has been executed. When `update` fails, inspect both logs and actual database state; do not assume all statements in the changeset were rolled back if the operation does not support transactions.

You can use the following commands to inspect step by step:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
liquibase history
~~~

`validate` checks the changelog and structural issues detectable prior to deployment. `status` shows which changesets are pending. `update-sql` displays the planned SQL for review. `update` applies missing changes. `history` helps inspect deployment history. Depending on the Liquibase version and packaging, how URLs, credentials, contexts, or labels are passed may vary; never put secrets on the command line or in committed changelogs.

## 8. Applying in Spring Boot and CI/CD

In a Spring Boot application, Liquibase is usually configured to run at application startup. Example changelog configuration:

~~~yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    enabled: true
~~~

The application requires the Liquibase dependency and the appropriate JDBC driver. Connection settings must point to the right database; credentials should come from secrets or environment variables. If CI/CD is responsible for deploying migrations, the team must clearly agree on which process runs Liquibase to prevent multiple application instances from launching migrations unexpectedly.

A controlled deployment flow typically includes:

1. The developer creates a new changeset, describes the change with suitable change types, and adds a rollback or documents rollback limitations.
2. Pull request review checks changelog ordering, changeset identifiers, preconditions, DBMS compatibility, and data impact.
3. The pipeline runs `validate`, checks status, and generates planned SQL; reviewers verify the SQL against the target DBMS version.
4. The pipeline applies migrations to the target environment using the corresponding context/label and connection configuration.
5. After deployment, verify `DATABASECHANGELOG`, application logs, schema, and relevant business queries.
6. When an incident occurs, assess how far changesets progressed, rollback feasibility, and affected data; choose a verified rollback or create a forward-fix changeset.

Across environments, the same changelog should produce the same logical history. Configuration differences such as URL, credentials, contexts, labels, and secrets are injected from deployment config. Never edit changesets per environment, as that causes checksums and history to diverge. If an environment had its schema created outside Liquibase, reconcile actual state and resolve drift before synchronizing history.

## 9. Common Mistakes and How to Prevent Them

- **Duplicate or changed changeset identifiers:** Liquibase may treat the change as a new changeset or fail to match history. Follow `id`/`author` conventions and keep logical paths stable.
- **Editing an already-deployed changeset:** checksum mismatch. Create a new changeset; use checksum exceptions only following a reviewed decision.
- **Wrong dependency order:** foreign key or index changes run before the table or column exists. Order includes and changesets according to dependencies.
- **Overly broad preconditions:** checks only test existence while ignoring structure. Validate all needed state; choose `HALT` when safety cannot be inferred automatically.
- **Arbitrarily using `MARK_RAN`:** history marks the change as executed while SQL was never applied. Use only after verifying the actual schema matches the expected result.
- **Rollbacks causing data loss:** DDL rollback does not restore deleted data. Design backups, recovery steps, or forward fixes prior to deployment.
- **Running multiple processes concurrently:** can hit Liquibase locks or deployment conflicts. Ensure a single migration owner at a time and follow lock-resolution procedures.
- **DBMS differences:** custom SQL works on a developer's machine but fails in the target environment. Test with the exact target DBMS and version.

## 10. Takeaways

The changelog organizes change history; the changeset is the stably identified unit; change types express operations; preconditions and filters decide whether changes are eligible to run; checksums detect edits to historical content; and `DATABASECHANGELOG` records deployment history. Understanding these relationships lets developers predict which changesets Liquibase will select, why a changeset runs or gets skipped, and what to verify before deploying or rolling back.

A good migration has a clear purpose, sound dependency ordering, appropriate execution conditions, reviewable SQL, a verified rollback strategy, and consistent changeset history across environments.
