# Execution Flow from Reading the Changelog to Recording Changes

Liquibase turns an ordered set of changelogs into repeatable, verifiable database changes. When running the `update` command, Liquibase reads the connection configuration, parses the changelog, compares each changeset against the history in the database, applies eligible changes, and records the results in `DATABASECHANGELOG`. `DATABASECHANGELOGLOCK` coordinates deployment access so that two Liquibase processes do not execute migrations on the same database at the same time.

This article covers the execution model of `DATABASE_SCHEMA_MIGRATION_LIQUIBASE`: from the moment Liquibase loads the changelog to when a changeset is marked as executed. The content focuses on the practical flow, the role of preconditions and checksums, transaction boundaries, how to read deployment history, and key control points when integrating with Spring Boot or CI/CD.

## 1. Components Involved in a Deployment

| Component | Role in the Execution Flow |
|---|---|
| Changelog | File declaring the order and content of changes. Can be written in XML, YAML, JSON, or formatted SQL. |
| Changeset | The smallest unit of change that Liquibase recognizes and records in history. Each changeset has an `id`, `author`, and changelog file identifier. |
| Change | A specific operation inside a changeset, such as creating a table, adding a column, creating an index, or running SQL. |
| Preconditions | Conditions that must be satisfied before Liquibase executes a changeset or changelog. |
| Checksum | A verification digest of the changeset content recorded by Liquibase, used to detect definition changes after deployment. |
| `DATABASECHANGELOG` | History table showing which changesets have been recorded, their timestamps, execution order, checksums, and execution types. |
| `DATABASECHANGELOGLOCK` | Deployment lock table preventing multiple Liquibase processes from concurrently updating the same database. |
| Database connection | The connection Liquibase uses to read metadata, check history, execute statements, and record results. |

The changelog describes the desired state through ordered changes. `DATABASECHANGELOG` stores the execution state that Liquibase has recorded. These two parts complement each other: the changelog is the declarative input, while the history table is the basis for deciding which changesets need to run in the current deployment.

## 2. Overview of the Update Command Lifecycle

The high-level flow of an `update` execution is as follows:

```mermaid
flowchart TD
    A[Initialize Liquibase and connection config] --> B[Read root changelog]
    B --> C[Parse syntax and expand includes]
    C --> D[Validate changelog structure]
    D --> E[Initialize history and lock tables if needed]
    E --> F[Wait for and acquire DATABASECHANGELOGLOCK]
    F --> G[Read DATABASECHANGELOG history]
    G --> H{Is changeset already recorded?}
    H -->|No| I[Apply context, label, dbms, and filter conditions]
    H -->|Yes| J[Check runAlways, runOnChange, and checksum]
    J -->|Invalid checksum| S[Halt update and report error]
    J -->|runAlways or runOnChange with changes| I
    J -->|Already run and no rerun needed| K[Skip changeset]
    I --> L{Eligible to execute?}
    L -->|No| M[Handle via onFail or onError]
    L -->|Yes| N[Execute changes in order]
    N --> O[Complete changeset transaction]
    O --> P[Insert or update DATABASECHANGELOG]
    M --> Q{Can continue?}
    Q -->|Yes| R[Move to next changeset]
    Q -->|No| S[Halt update and report error]
    K --> R
    P --> R
    R --> T{More changesets to evaluate?}
    T -->|Yes| H
    T -->|No| U[Release DATABASECHANGELOGLOCK]
    U --> V[Finish update command]
    S --> W[Release lock on controlled termination]
```

The diagram illustrates the business logic. Certain metadata initialization or validation operations may be ordered differently by the library depending on the version, database engine, and integration method. The core principle remains that Liquibase must reconcile the changelog with the target database's own history before deciding to execute a changeset.

## 3. Initializing Configuration and Determining the Input Changelog

Before reading migration content, Liquibase needs to know the target database, authentication credentials, default schema, and root changelog. This information can come from CLI arguments, configuration files, environment variables, or application configuration.

Example running from the CLI:

```bash
liquibase --url="jdbc:postgresql://localhost:5432/shop" --username="migration_user" --password="${DB_PASSWORD}" --changelog-file="db/changelog/db.changelog-master.yaml" update
```

Example configuration in Spring Boot:

```yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    enabled: true
    default-schema: public
    contexts: production
```

Real-world applications should retrieve passwords from secrets or environment variables rather than committing real passwords into configuration files. `change-log` points to the entry point of the changelog tree. From the root file, Liquibase can load additional files using `include` or `includeAll`; the files are expanded into a stream of changesets according to the declaration order and loading rules.

XML, YAML, JSON, and formatted SQL formats have different syntaxes but represent the same concepts: changelogs, changesets, conditions, and changes. The parser converts the content into an internal model for Liquibase to validate and execute. If the syntax is invalid, a referenced file does not exist, or a declaration is malformed, the process can stop before any changeset is applied.

Loading order matters. For example, creating a table must precede a changeset that creates a foreign key referencing that table. When using `includeAll`, establish a stable file-naming convention and do not rely on uncontrolled ordering. Do not relocate or rename deployed changelogs without understanding the impact on history identifiers.

## 4. Parsing the Changelog and Building the Changeset List

Liquibase reads the root changelog, parses its syntax, substitutes changelog parameters, and expands included files. The result is an ordered set of changesets for processing. Each changeset contains metadata and one or more changes.

A changeset typically has the following attributes:

- `id`: identifier assigned by the development team.
- `author`: the author or team owning the changeset.
- Changelog path: the third component used to distinguish a changeset in history.
- `changes`: ordered list of operations to perform.
- `preConditions`: conditions to evaluate before running.
- `context`, `labels`, `dbms`: applicability scope or filters.
- `runInTransaction`, `runOnChange`, `runAlways`: controls for execution behavior and change detection.
- `rollback`: explicitly declared undo operations when the change type does not have an appropriate auto-generated rollback.

Example of a YAML changelog:

```yaml
databaseChangeLog:
  - changeSet:
      id: 2026-11-19-001
      author: platform-team
      context: production
      preConditions:
        onFail: HALT
        not:
          tableExists:
            tableName: customer_profile
      changes:
        - createTable:
            tableName: customer_profile
            columns:
              - column:
                  name: id
                  type: BIGINT
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: display_name
                  type: VARCHAR(160)
                  constraints:
                    nullable: false
      rollback:
        - dropTable:
            tableName: customer_profile
```

In this example, Liquibase only considers the changeset when the `production` context is active. The precondition requires that the `customer_profile` table does not yet exist; if the condition fails, `onFail: HALT` stops the update. If the condition passes, Liquibase creates the table and records history after the changeset completes. The `rollback` section describes how to drop the table during a corresponding rollback.

Parsing the changelog does not mean every changeset will run. Liquibase must still evaluate history, filters, checksums, and preconditions against the target database.

## 5. Initializing and Using the History and Lock Tables

### 5.1. DATABASECHANGELOG

`DATABASECHANGELOG` is the ledger recording changesets that Liquibase has processed on the current database. If it does not exist yet, Liquibase can create this table during initialization. A record typically contains information such as:

| Column | Meaning |
|---|---|
| `ID` | The `id` value of the changeset. |
| `AUTHOR` | The `author` value of the changeset. |
| `FILENAME` | The changelog path identifier used by Liquibase. |
| `DATEEXECUTED` | Timestamp when the execution was recorded. |
| `ORDEREXECUTED` | Recorded execution order. |
| `EXECTYPE` | Result type, such as `EXECUTED`, `RERAN`, or `MARK_RAN`. |
| `MD5SUM` | The checksum Liquibase stored for the changeset. |
| `DESCRIPTION` | Brief description of the changes. |
| `COMMENTS` | Changeset comments, if any. |
| `CONTEXTS`, `LABELS` | Contexts and labels associated with the run. |
| `LIQUIBASE` | Liquibase version that recorded the run. |
| `DEPLOYMENT_ID` | Deployment batch identifier associated with the run. |

A changeset's identity is formed from `id`, `author`, and `filename`. Therefore, two changesets with the same `id` and `author` in two different files are treated as two distinct identities. If you move a changelog file after deployment, keep the path identifier stable using `logicalFilePath` when appropriate; otherwise, Liquibase may treat the moved changeset as a new changeset.

`DATABASECHANGELOG` is a history of how Liquibase identifies changesets, not a complete snapshot of the current schema, nor does it automatically detect manual changes made outside Liquibase. If a DBA manually adds a column, the changeset history does not automatically reflect that action. You must inspect the actual state and perform a deliberate baseline sync when bringing an existing database under management.

### 5.2. DATABASECHANGELOGLOCK

`DATABASECHANGELOGLOCK` typically contains a single lock row used to coordinate deployments. Liquibase checks and acquires the lock before executing changelog updates. If another process holds the lock, the current process waits according to configuration or exits with a lock acquisition failure message.

The lock prevents two pipelines or two application instances from concurrently running the same migration set against a single database. It does not replace business-level locking in the application, nor does it prevent another SQL tool from modifying the schema directly.

When the command completes, Liquibase releases the lock. If a process terminates unexpectedly and the lock remains held, verify that no migration is still running before using the `releaseLocks` command to clear the lock. Never arbitrarily delete or modify the lock row while an active deployment is in progress, as doing so could allow two processes to alter the schema simultaneously.

## 6. Acquiring the Lock and Reconciling Each Changeset with History

After preparation, Liquibase acquires `DATABASECHANGELOGLOCK`, reads the records in `DATABASECHANGELOG`, and iterates through the changeset list in order. For each changeset, Liquibase determines whether it has already been recorded using the `(id, author, filename)` tuple.

| History Status | How Liquibase Handles It |
|---|---|
| No record found | The changeset can be queued for execution if it passes filters and preconditions. |
| Record exists, content unchanged | Typically skips the already-executed changeset. |
| Record exists, checksum changed | Liquibase validates integrity; usually throws a validation error if a deployed changeset was modified outside allowed mechanisms. |
| Has `runOnChange: true` and checksum changed | Liquibase re-executes the changeset according to the `runOnChange` policy. |
| Has `runAlways: true` | Liquibase runs the changeset on every eligible update, even when the checksum is unchanged. |

Deployed changesets should be treated as immutable. When a schema change is needed, the safe standard approach is to add a new changeset. Editing an old changeset causes its checksum to differ from the value stored in `DATABASECHANGELOG`, leading to validation failures or hard-to-audit history. `runOnChange` suits re-creatable objects like views or stored procedures, provided you understand the impact of re-running them. `runAlways` fits operations that intentionally need to repeat; it should not be used to mask a migration that ought to run only once.

A checksum is a verification digest of changeset content computed and stored by Liquibase. It helps detect when a definition has changed after deployment. A checksum is not a cryptographic security signature and does not prove the actual schema still matches the changelog. `validCheckSum` can accept a specific checksum in controlled situations; `clearCheckSums` clears stored checksums so Liquibase recomputes them on the next run. Both mechanisms must be used based on documented decisions, never as a shortcut to bypass an uninvestigated validation error.

## 7. Filtering Changesets Before Execution

Not every changeset in the changelog tree applies to every deployment. Liquibase provides filters to define scope:

- **Context** categorizes changesets by purpose or environment, such as `development`, `test`, or `production`.
- **Label** tags changesets to select a group according to release policy.
- **DBMS** restricts changesets to specific database engines, such as PostgreSQL or Oracle.
- **Ignore or other filtering mechanisms** can exclude a changeset from processing depending on configuration and version.

For instance, a PostgreSQL-only changeset should not run on MySQL. A sample-data changeset might only be enabled in test environments. Contexts and labels must be passed consistently via CLI, configuration files, or Spring Boot; if configuration is missing or incorrect, a required changeset might be skipped or a test-only changeset might be mistakenly selected.

Contexts should not be used to manage arbitrary divergent schema branches across environments. In a standard workflow, the same migration sequence is promoted across environments; contexts only select changes with a clearly designed special scope.

## 8. Evaluating Preconditions and Execution Decisions

Preconditions are checks on the database or deployment state performed before running a changeset. Common checks include:

- Whether a table or column already exists.
- Whether an index, constraint, or view exists.
- Whether the target database matches the expected type.
- Whether an SQL query returns the expected result.
- Whether a compound condition is satisfied.

Preconditions can be placed at the changelog level to protect the entire flow or at the changeset level to guard a specific change. The `onFail` and `onError` attributes determine how to handle a failed condition or an error raised during condition evaluation. Common options include:

| Value | General Behavior |
|---|---|
| `HALT` | Stops the deployment and reports an error. |
| `WARN` | Logs a warning; continues according to precondition semantics and declaration level. |
| `CONTINUE` | Skips the current changeset and may re-evaluate it on subsequent updates; commonly used at the changeset level. |
| `MARK_RAN` | Does not execute the changes but records the changeset as executed; commonly used at the changeset level. |

Supported values may differ between changelog-level and changeset-level preconditions; check the documentation for your Liquibase version before choosing a policy. For critical schema changes, `HALT` is usually more predictable because the pipeline stops for operator investigation if the database fails to meet the prerequisite.

`MARK_RAN` requires special caution. It is only appropriate when you have verified that the database state is equivalent to what the changeset is intended to produce. Marking a changeset as run when the table or constraint does not actually exist can cause subsequent migrations to fail or leave the application running against an incorrect schema.

Preconditions also do not replace comprehensive data checks. For example, checking that a table exists does not prove it has all required columns, data types, indexes, or constraints. Choose conditions that match the invariants the migration must protect.

## 9. Executing Changes and Transaction Boundaries

Once a changeset passes filters and preconditions, Liquibase translates each change into statements appropriate for the target database and executes them in declared order. A changeset can contain multiple changes; the changes within the same changeset form a single deployment unit in history.

By default, `runInTransaction` is `true`. Liquibase attempts to execute a changeset within a single transaction if the database and statement types support transactions. When all changes succeed, the transaction is committed and Liquibase records the changeset. If a change fails within a supported transaction, Liquibase can roll back the changes made by the current changeset. Previously completed changesets have typically already committed independently and remain in effect.

Not all databases or all DDL commands share the same transactional behavior. Some DDL operations auto-commit or cannot be rolled back in the standard way. Therefore, do not assume the entire `update` command is a single atomic transaction capable of rolling everything back. Understand the behavior of your specific database and statements.

Setting `runInTransaction: false` alters the safety boundary: if a statement partway through a changeset fails, preceding statements may already be committed while the changeset is not recorded as complete. Subsequent runs may then encounter a partially applied state. Only disable transactions when there is a clear technical reason and a recovery plan is in place.

An update run may apply multiple changesets sequentially. If the third changeset fails, the first two committed changesets remain recorded in history; Liquibase usually halts and reports an error on the third changeset. The operator must fix the root cause and assess the database state before re-running, especially if the failed changeset contained non-transactional DDL.

## 10. Recording Results in DATABASECHANGELOG

When a changeset executes successfully, Liquibase records its identity and result in `DATABASECHANGELOG`. For a changeset marked as run without executing its changes—such as via `MARK_RAN`—the history reflects the corresponding execution type. For changesets re-executed due to `runOnChange` or `runAlways`, the history entry is updated with the outcome of the latest run.

Recording history is tightly coupled with execution status so Liquibase can make decisions on future runs. When the database supports appropriate transactions, migration statements and history recording are coordinated within the changeset's transaction boundary. However, do not generalize this into an atomic guarantee across all database engines and all DDL commands.

Common `EXECTYPE` values include:

- `EXECUTED`: the changeset executed successfully.
- `RERAN`: the changeset was re-executed, typically due to `runOnChange` or `runAlways`.
- `MARK_RAN`: the changeset was recorded as run even though its changes were not executed.
- `SKIPPED`: the changeset was skipped in certain processing paths.

Actual values depend on the execution path and version. When investigating, correlate `EXECTYPE`, `MD5SUM`, `DATEEXECUTED`, and `ORDEREXECUTED` with deployment logs and actual schema state rather than relying on a single column.

After processing the entire changeset list, Liquibase releases `DATABASECHANGELOGLOCK` and finishes the command. If an error occurs, the command exits with a failure status; inspect the failing changeset and check which prior changesets were already recorded.

## 11. Commands for Observing and Controlling the Lifecycle

| Command | Purpose | Primary Effect |
|---|---|---|
| `update` | Applies unrun changesets or those needing re-execution. | Modifies the database and updates history. |
| `updateSQL` | Generates the SQL planned for an update. | Used for review; does not execute migrations or record changesets as an actual update. |
| `status` | Lists changesets not yet deployed. | Observes state without applying changes. |
| `validate` | Checks the changelog and validation issues such as checksums. | Catches errors before deployment; does not apply changesets. |
| `history` | Views deployment history. | Supports auditing and investigation. |
| `changelogSync` | Marks selected changesets as run without executing changes. | Updates history; used for verified baselines. |
| `clearCheckSums` | Clears stored checksums to recalculate on the next run. | Modifies checksum metadata; does not alter schema. |
| `releaseLocks` | Releases leftover Liquibase locks. | Updates lock state; use only after confirming no migration is active. |
| `rollback` | Undoes changesets by tag, count, or supported target. | Executes rollback and updates history. |

`updateSQL` is a useful step in CI/CD: teams can inspect the SQL Liquibase plans to run, assess locking, runtime duration, and data impact before approving deployment. Still, generated SQL does not guarantee the target database will not change between review time and execution time; the pipeline must still run against the exact changelog version and target database.

`changelogSync` is typically used when bringing an existing database schema under Liquibase management. Use it only after comparing the current schema against the state described by the selected changesets. Syncing history without verification can cause Liquibase to skip necessary migrations in future updates.

## 12. Rollback in the Execution Model

Rollback is a separate execution flow based on changeset metadata and undo capability. Some changes have auto-generated rollbacks; others require an explicit `rollback` block. For custom SQL or complex data transformations, define an intentional rollback or explicitly document why automatic undo is not possible.

Example rollback declaration:

```yaml
- changeSet:
    id: 2026-11-19-002
    author: platform-team
    changes:
      - addColumn:
          tableName: customer_profile
          columns:
            - column:
                name: preferred_language
                type: VARCHAR(12)
    rollback:
      - dropColumn:
          tableName: customer_profile
          columnName: preferred_language
```

Rollback deletes or updates the history records corresponding to the undone changesets. It is not a magic data-recovery button: if a migration deleted data, rollback can only restore that data if the rollback block or a backup strategy preserved the necessary information. For destructive data changes, ensure backups, tested recovery procedures, and application compatibility plans are ready before deployment.

In continuous delivery, an expand-and-contract strategy often carries less risk than immediate rollback: first add backward-compatible structures, deploy the application version that can use the new structure, migrate data, and only drop the old structure in a later release. Liquibase executes each migration step; coordinating application versions remains the responsibility of the release process.

## 13. Integrating with Spring Boot and CI/CD

### 13.1. Spring Boot

When Liquibase is enabled in Spring Boot, auto-configuration creates a migration runner based on the `DataSource` and `spring.liquibase` properties. Liquibase typically runs during application startup before the application finishes becoming ready to serve traffic. This enables simple environments to apply migrations automatically on boot.

In multi-instance systems, be mindful that all instances may start simultaneously. `DATABASECHANGELOGLOCK` coordinates runs against the same database, yet long migrations can still delay startup times or leave instances waiting on the lock. In systems with dedicated release pipelines, it is generally better to run migrations as a controlled deployment step and configure the application so it does not trigger unintended migrations on startup.

### 13.2. CI/CD

A migration pipeline may include the following steps:

1. Fetch the changelog from the exact commit or artifact being released.
2. Verify connection configuration and migration account permissions.
3. Run `validate` and changelog quality checks.
4. Generate `updateSQL` to review critical changes.
5. Take a backup or confirm the recovery plan per system policy.
6. Run `update` once against the target database.
7. Verify the results, history in `DATABASECHANGELOG`, and application health.

The Liquibase account should hold only the privileges needed to perform migrations. The runtime application account can use narrower permissions. Avoid letting multiple uncoordinated pipelines run migrations against the same database; the lock enforces serialization, while the pipeline should enforce release controls to prevent long lock waits and out-of-order version deployments.

Each environment should maintain its own Liquibase history in its own database. The same version-controlled changelog is promoted sequentially to development, staging, and production; differences in connection settings or environment parameters should not alter the definitions of already-deployed changesets.

## 14. Example Investigation of a Failed Update

Suppose a pipeline fails while executing the `add-customer-index` changeset. You can investigate in the following sequence:

1. Read the logs to identify the database, changelog, changeset, and failing statement.
2. Check `DATABASECHANGELOG` to see whether preceding changesets were recorded.
3. Check `DATABASECHANGELOGLOCK` to determine whether a process still holds the lock.
4. Inspect the actual schema: was the index partially created, does the table match the expected structure, and did the transaction roll back?
5. Determine whether the error stems from connection settings, preconditions, checksums, database permissions, data conflicts, or the SQL statement itself.
6. Fix the root cause using a new changeset or a controlled recovery plan; never edit an already-deployed old changeset just to make a checksum error disappear.
7. Re-run validation and review SQL, then redeploy following the standard process.

If a process was interrupted mid-way through a non-transactional changeset, the database may be partially modified without a corresponding completion entry in `DATABASECHANGELOG`. Do not immediately re-run or manually insert history rows. First reconcile every operation that succeeded, bring the schema to a deterministic state, and then decide whether to continue, remediate, or sync history.

## 15. Operational Principles to Maintain

- Treat deployed changesets as immutable; add new changesets for subsequent changes.
- Keep `id`, `author`, and changelog path identifiers stable; consider `logicalFilePath` when reorganizing files.
- Use preconditions to guard critical assumptions and select `onFail`/`onError` according to the desired safety level.
- Use contexts, labels, and dbms deliberately; verify filter configurations for each environment.
- Understand database transaction boundaries before setting `runInTransaction: false` or executing special DDL.
- Review generated SQL and maintain a backup/rollback plan for high-impact migrations.
- Never use `MARK_RAN`, `changelogSync`, or `clearCheckSums` to hide an unverified database state.
- Only release leftover locks after confirming no Liquibase process is actively running.
- Cross-check logs, `DATABASECHANGELOG`, and the actual schema during incident investigations.

## 16. Self-Check Questions

1. Why does Liquibase need both the changelog and `DATABASECHANGELOG` to decide which changesets to run?
2. Which three attributes identify a changeset in history, and what can happen when a changelog file path is changed?
3. What does a checksum help detect? Why does a checksum not prove that the actual schema was not modified manually?
4. How do `runOnChange` and `runAlways` differ in their re-execution conditions?
5. When a precondition fails, how do `HALT`, `CONTINUE`, and `MARK_RAN` lead to different operational outcomes?
6. Why can a failing changeset with `runInTransaction: false` leave the database in a half-finished state?
7. What does `DATABASECHANGELOGLOCK` protect, and why should a lock not be released without checking for running processes?
8. Why is `updateSQL` useful in CI/CD yet does not replace checking the database at deployment time?
9. When rolling back a changeset that deleted data, what needs to be prepared beyond the rollback declaration?
10. In a multi-instance Spring Boot application, how should migrations be organized to avoid concurrent startup contention or unplanned deployments?

Once you grasp this flow, you can explain why a changeset was selected to run, what Liquibase checked, within what boundaries the changes executed, and what evidence was recorded post-deployment. That forms the foundation for managing migrations that are repeatable, auditable, and safely coordinated across environments.
