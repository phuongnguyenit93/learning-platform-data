
# Relationship Between Source Code, Changelog, and Deployment Environments

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, application source code, Liquibase changelogs, and environment configurations form a unified release pipeline. Source code describes how the application should behave; the changelog describes how the database must change to support that application version; and the deployment environment provides connections, credentials, and parameters appropriate for each database.

Understanding this relationship helps the development team move schema and data changes across multiple environments in a verifiable, repeatable, and traceable way. A reliable release must answer three questions: which source code version is running, which changesets have been applied, and what database state each environment is currently in.

## 1. The Components and Their Responsibilities

| Component | What it manages | Role in a release |
|---|---|---|
| Application source code | Entities, models, repositories, services, SQL queries, configuration, and business logic | Defines how the application reads, writes, and interprets data |
| Liquibase changelog | Changesets creating tables, altering columns, creating indexes, updating data, execution conditions, and rollbacks | Describes the steps to transition schema or data from the old state to the new state |
| Deployment environment | Connection URL, credentials, default schema, contexts, labels, parameters, and secrets | Determines where Liquibase connects, which options it runs with, and which database it affects |
| Target database | Schema, actual data, and Liquibase history tables | Stores the deployed state specific to that environment |

Source code and changelogs are usually managed in the same repository and reviewed within the same change. Environment-specific connection configurations are supplied separately when running the pipeline or application. Execution history is stored inside the target database itself, so development, testing, staging, and production environments maintain independent histories.

A release can be pictured as consisting of:

- A reviewed source code revision and its built artifact.
- The master changelog and all included changelogs at that revision.
- The deployment configuration selecting the target database and environment parameters.
- The Liquibase history state in the target database after migrations finish.

New source code alone is insufficient to fully describe a release if the application depends on a column, table, or index that has not been created yet. Conversely, a successfully executed changelog does not prove the application is compatible with the new schema. Both sides must be verified together.

## 2. The Changelog Is Part of Source Code History

Changelogs should live in the repository and be managed with Git just like Java code. A common layout in a Spring Boot application is:

~~~text
src/main/resources/
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        └── changes/
            ├── 2026/
            │   ├── 20261119-01-create-customer.yaml
            │   ├── 20261119-02-add-customer-status.yaml
            │   └── 20261119-03-index-customer-email.yaml
            └── data/
                └── 20261119-04-seed-reference-data.yaml
~~~

The master changelog is Liquibase's entry point. It declares which child files to load and in what order. For example:

~~~yaml
databaseChangeLog:
  - include:
      file: changes/2026/20261119-01-create-customer.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/2026/20261119-02-add-customer-status.yaml
      relativeToChangelogFile: true
  - include:
      file: changes/2026/20261119-03-index-customer-email.yaml
      relativeToChangelogFile: true
~~~

A changeset file can describe a specific schema change:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-01
      author: platform-team
      comment: Create customer table
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  autoIncrement: true
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(320)
                  constraints:
                    nullable: false
                    unique: true
      rollback:
        - dropTable:
            tableName: customer
~~~

The example above illustrates a changeset that creates a table and declares a corresponding rollback. Actual data types, auto-increment mechanisms, constraint syntax, and rollback feasibility must be verified against the DBMS used by the project.

Liquibase identifies a changeset by the combination of **id, author, and changelog path**. When a changeset is applied, Liquibase records it in the default history table, **DATABASECHANGELOG**. This table contains identifying details, execution timestamp, execution order, execution status, and the changeset's checksum. Therefore, file names and file paths also matter for migration history.

The master changelog must express dependency order clearly. If changeset B needs a table created by changeset A, A must be loaded before B. Do not rely on assuming Liquibase will automatically sort files by directory name. Include order is part of the deployment contract.

When you need to move or rename a changelog file that has already been deployed, assess the impact on the path identifying its changesets. You can use the logical file path attribute as supported by Liquibase to keep the logical identifier stable. Never restructure directories arbitrarily once history has been created in environments.

Liquibase also uses the **DATABASECHANGELOGLOCK** table to manage locking when updating a database. The lock prevents two Liquibase processes from executing migrations on the same database simultaneously. This coordinates migration execution; it does not replace coordinating application release ordering.

## 3. Pairing Schema Changes with Application Versions

When a business change alters data structure, the pull request should show both sides: the application code using the new structure and the changeset creating that structure. Reviewers need to see the connection between them.

For example, a new application version begins reading customer status from the **customer.status** column. If the code deploys before the column exists, queries can fail. If only the column is added while the code ignores it or fails to handle legacy data, the migration may succeed yet the feature will not work properly.

For systems using rolling deployments or where multiple application versions coexist briefly, design migrations following **expand-and-contract**:

1. **Expand — expand the schema:** add the new table or column in a way compatible with current code, typically starting with a nullable column or an evaluated default value. Do not remove old structures yet.
2. **Deploy compatible code — deploy compatible application code:** update the application to work with both old and new data states during the transition period. When needed, the application can dual-write or read with a fallback.
3. **Migrate data — backfill data:** backfill legacy data into the new structure. The data migration task should be safely re-runnable, batchable, log progress, and verify record counts.
4. **Switch and verify — switch fully to the new structure:** route reads/writes to the new structure, verify data, and monitor post-deployment errors.
5. **Contract — narrow the schema:** remove old columns, tables, or compatibility paths only after all active application versions have stopped depending on them and required environments have completed the transition.

Not every change needs all five steps. A minor additive change may only require a single changeset. However, dropping or renaming an actively used column usually requires a transition phase, especially during zero-downtime deployments.

The golden rule is that the schema must remain compatible with running application versions throughout the deployment window. Never assume all application instances are replaced simultaneously. For breaking changes, separate expanding new structure and removing old structure into controlled releases.

## 4. Shared Changelog, Environment-Specific Configuration

Typically, dev, test, staging, and production should use the same master changelog from the same verified revision or artifact. Each environment has its own URL, account, default schema, and secrets. This ensures the exact same change history is applied consistently across different databases.

| Environment | Purpose | What to keep consistent |
|---|---|---|
| Development | Development and fast feedback | Runs the latest changelog; easy to recreate database |
| Test/QA | Integration, data, and behavior testing | Uses the same migrations as the planned release |
| Staging | Rehearsal close to production | Uses the same artifact, order, and production-like configuration |
| Production | Serving real users | Controlled privileges, timing, observability, and recovery plan |

An example Spring Boot configuration:

~~~yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
    contexts: ${LIQUIBASE_CONTEXTS:}
    labels: ${LIQUIBASE_LABELS:}
~~~

Environment variables are injected according to the runtime environment. Never commit passwords or production connection details into the repository. If Liquibase needs a separate account with DDL privileges while the application only needs data read/write privileges, configure a separate Liquibase connection via the appropriate Spring Boot properties instead of sharing the application datasource account.

Changelog paths should stay stable across environments. Changing connection URLs, credentials, or default schema should never force edits to migration content. If a changeset requires an environment-dependent value, pass it via explicitly managed parameters and validate the value before deployment.

### Contexts and Labels

Liquibase supports contexts and labels to select which changesets to run. They are useful when a change truly belongs only to a subset of environments or a specific purpose, such as sample data used solely in test environments.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: seed-test-customer
      author: platform-team
      context: '@test'
      changes:
        - insert:
            tableName: customer
            columns:
              - column:
                  name: email
                  value: test@example.invalid
~~~

Contexts or labels are selected when running Liquibase, depending on the integration mode and tool version. For test-only data, configure explicit context/label filters in the production pipeline; if no context filter is supplied, Liquibase may still execute changesets that carry a context. You can use required contexts such as `'@test'` (in supported versions) to require the filter to specify `test` explicitly, and inspect planned SQL prior to release.

Avoid creating separate changelog branches per environment just because connection data differs. Doing so causes schemas across environments to diverge and complicates testing. Use contexts/labels only for clear business reasons; core schema changes should apply uniformly.

## 5. Tracking Each Database's Own History

Each target database maintains its own `DATABASECHANGELOG` table. When Liquibase runs, it compares the current changelog against the recorded history to determine which changesets remain pending.

For example, a single release with three changesets:

| Changeset | Development | Staging | Production |
|---|---|---|---|
| Create `customer` table | Executed | Executed | Executed |
| Add `status` column | Executed | Executed | Pending |
| Create `email` index | Executed | Pending | Pending |

This can be a valid state during staged rollouts. However, the team must know exactly which step each environment is on and must never assume production already has the new schema simply because staging succeeded.

Do not manually edit the `DATABASECHANGELOG` table to mark migrations as run or unrun. Manual history edits can put Liquibase out of sync with the actual schema. If abnormal history must be resolved, identify the root cause, reconcile against the actual schema, and use Liquibase workflows appropriate for the version in operation.

Nor is `DATABASECHANGELOG` a full snapshot of the schema. It tells you which changesets have been recorded as executed; it does not prove that no person or tool modified the database outside Liquibase. Therefore, establish processes to restrict manual changes and check for drift when appropriate.

## 6. CI/CD Workflow Moving Changelogs Across Environments

A sound pipeline uses the same reviewed source revision and changelog to deploy sequentially. Never edit changelogs between environments or create a different migration just to make production pass.

A reference flow:

~~~text
Pull request
    |
    v
Review code + changelog
    |
    v
Validate changelog
    |
    v
Test migration on a fresh database
and a database with prior-version data
    |
    v
Build immutable artifact/revision
    |
    v
Deploy Development -> Test -> Staging
    |
    v
Verify results and approve release
    |
    v
Deploy Production
    |
    v
Verify DATABASECHANGELOG,
schema, logs, and application behavior
~~~

Common Liquibase verification commands include:

- **validate:** checks changelog structure and readability per tool configuration.
- **status:** shows which changesets are pending on the target database.
- **update-sql:** generates planned SQL for pre-execution review.
- **update:** applies missing changesets.
- **rollback or rollback-sql:** verifies or executes the prepared rollback plan, when supported by the change type and DBMS.

Distinguish these steps clearly. `validate` does not prove a migration will succeed on a real database. `update-sql` helps review generated statements, but does not replace running against an equivalent environment. A migration should be considered verified only after executing on an appropriate test database and confirming results.

Test at least two scenarios:

- **Fresh database:** the full changelog can build the required schema from scratch.
- **Database with existing data:** upgrading from the previous version completes while preserving data that must be retained.

For migrations involving large data volumes, measure execution time, log volume, locks, and impact on active queries. Consider moving backfills into dedicated jobs to monitor progress rather than putting a long-running operation inside an application-startup changeset.

When promoting to the next environment, the pipeline should use the exact same verified artifact or commit. If staging runs one revision while production pulls another, staging results no longer serve as evidence for production.

## 7. Checksums and the Rule Against Editing Deployed Changesets

Liquibase generates a checksum for each changeset and stores it in `DATABASECHANGELOG`. When reading the current changelog, Liquibase can detect if a changeset's content differs from what was previously recorded. Depending on the type of edit and Liquibase version, certain formatting changes may be handled specially; teams should never rely on that to edit deployed migrations.

Safe principles:

- A changeset not yet deployed to any shared environment may still be edited during review.
- Once a changeset is deployed, treat its content as immutable.
- If the result needs correction, create a new changeset to supplement, adjust, or restore state.
- If relocating files, review path identifiers and a `logicalFilePath` strategy.
- Use `validCheckSum` or `clear-checksums` only when the root cause is understood, impact is assessed, and the operational decision is documented.

Never delete or edit an old changeset simply to make the pipeline stop reporting checksum errors. Doing so can leave already-deployed databases and newly initialized databases with different histories. A new changeset makes remediation history explicit and allows every environment to converge on the same target state.

## 8. Preconditions Help Migrations Verify State Before Running

Preconditions let you specify conditions so a changeset runs only when the database is in an appropriate state. For example, a migration requires the `customer` table to exist before adding a column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-02
      author: platform-team
      preConditions:
        - onFail: HALT
        - tableExists:
            tableName: customer
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: varchar(20)
                  defaultValue: ACTIVE
                  constraints:
                    nullable: true
~~~

The example illustrates the idea of checking conditions before making a change; confirm exact precondition syntax for your project's changelog format and Liquibase version. If a condition fails, the handling choice must reflect the true level of safety.

Common `onFail` choices:

| Choice | General meaning | When to consider |
|---|---|---|
| HALT | Stops the update when the condition fails | Wrong state could cause an incorrect migration or data loss |
| WARN | Warns and continues per configuration | Condition is informational only and continuing has been evaluated |
| CONTINUE | Skips the changeset in that run | There is a clear reason to wait for a later run |
| MARK_RAN | Marks the changeset as executed without running the changes | Only when an equivalent change has been verified to exist and marking it is intentional |

Never use `MARK_RAN` to hide schema drift. If a table or column already exists due to manual intervention, inspect data types, constraints, indexes, and actual data before deciding to mark the changeset as run.

## 9. Rollback Is Part of Migration Design

Rollback describes how to return the database to its state prior to one or more changesets. Some change types support automatic rollback in Liquibase; for complex changes or custom SQL, declare an explicit rollback and inspect the generated SQL.

In the table-creation changeset example above, rollback is declared using `dropTable`. This case is relatively clear because the newly created object can be dropped. For changesets that delete, overwrite, or transform data, rollback may not be able to restore original values unless the needed information was preserved.

Before releasing, answer:

- Does rollback genuinely restore the required schema and data?
- Was new data created after the migration ran?
- Is the old application version compatible with the post-rollback schema?
- Is a backup, snapshot, or pre-execution data copy needed?
- Would fixing forward with a new changeset (forward fix) be safer?

Schema rollback is not the same as full system rollback. For example, if a new column has already received data written by the new application version, dropping that column can lose data. In that case, a follow-up fix migration may be safer than reverting the schema.

Test rollbacks on a test database with representative data, and verify rolling forward again if the recovery plan requires it. For destructive data operations, establish a dedicated data-preservation plan; never treat automatic rollback as a recovery guarantee.

## 10. Concurrent Deployment and Access Control

`DATABASECHANGELOGLOCK` serializes Liquibase runs updating the same database. If a pipeline and multiple Spring Boot instances try to run migrations simultaneously, one process holds the lock and the others wait or behave according to the timeout configuration. This reduces the risk of running duplicate changesets, yet it can still slow down application startup or cause releases to contend with one another.

For multi-replica systems, consider running migrations as a dedicated pipeline step/job or a clearly coordinated single process. If letting Spring Boot run Liquibase automatically on startup, understand startup ordering, lock wait timeouts, and each instance's DDL privileges. Never clear the lock manually before verifying whether the process holding the lock is still running.

The Liquibase account needs sufficient privileges to apply planned changes, but should be separated from the application's runtime account when the security model requires it. The pipeline should fetch credentials from a secret store or equivalent secure mechanism, scope privileges by environment, and avoid printing secrets in logs.

Migrations can hold table locks or affect application queries depending on the DBMS. For large tables, index creation, or multi-row updates, evaluate database-appropriate online/concurrent indexing strategies, execution duration, locking, and real workload. Never assume every DDL statement is fast or rolls back identically across every DBMS.

## 11. Common Discrepancies and How to Handle Them

| Symptom | Possible cause | How to resolve |
|---|---|---|
| Application fails due to missing column after deploy | New code started before migration ran, or migration was not selected | Check release ordering, `status`, and `DATABASECHANGELOG` on the exact database |
| Checksum mismatch | Content of a deployed changeset was edited, or file path identifier changed | Compare revisions, check paths, and create a new fix changeset if needed |
| Works in dev but fails in production | Differences in data, privileges, schema, context, or database version | Inspect connection config, preconditions, privileges, and corresponding production data |
| Changeset recorded as run but change does not exist | `MARK_RAN` may have been used or history was manually altered | Compare actual schema against history and investigate actions taken |
| Liquibase waiting on lock | Another process is updating, or a stale lock remained after a crash | Identify active processes and database state before handling the lock |
| Rollback causes data loss | Data changes lacked recovery information | Halt destructive actions, evaluate backups, and consider a forward fix |
| Environments have diverging schemas | Manual changes, skipped changesets, or different changelogs used | Compare schemas, history, and deployed artifacts; standardize via controlled migrations |

When investigating, always confirm the exact target database before running impactful commands. Environment names in logs or pipelines are not enough to guarantee a connection points to the intended target; verify host, database, schema, and account according to the team's security procedures.

## 12. Example Release Flow for a Change

Suppose a new version adds a status for customers. Java code will read the `status` field to decide whether a customer is permitted to perform a business action.

A workflow can proceed as follows:

1. The developer creates a changeset adding the `status` column in a compatible state, such as nullable initially.
2. The developer updates entities, repositories, and business logic to handle legacy records that do not yet have a status.
3. The pull request containing code and changelog is reviewed together; reviewers check include ordering, preconditions, planned SQL, and rollback.
4. CI runs `validate`, checks `status`, generates `update-sql`, and executes the migration on test databases. CI verifies both an empty database and a database populated with existing data.
5. The pipeline builds an artifact from the verified revision and deploys the same changelog to development, test, and then staging.
6. After verifying application behavior, the pipeline deploys the migration to production in a coordinated step. Liquibase records the changeset in production's `DATABASECHANGELOG`.
7. The application deploys in an order compatible with the schema. The team checks logs, query errors, `status` data, and business outcomes.
8. If legacy data needs conversion, run a trackable and verifiable backfill. Only when data and application have fully transitioned should you consider removing old paths in a changeset belonging to a later release.

Throughout the flow, the changelog is the versioned transition history; Git shows what belongs to a revision; the pipeline decides when a revision is applied; and `DATABASECHANGELOG` shows which steps each database has recorded. Together, these four elements provide traceability for a change from pull request to running environment.

## 13. Pre-Deployment Checklist

- [ ] Code and related changelogs are in the same reviewed change.
- [ ] The master changelog includes the right files in dependency order.
- [ ] Changesets have stable `id`, `author`, and a clear description of purpose.
- [ ] Previously deployed changesets have not had their content modified.
- [ ] Preconditions check the required state and failure handling has been considered.
- [ ] Planned SQL has been reviewed for the target database type.
- [ ] Migrations have been tested on both a fresh database and a database upgraded from the prior version.
- [ ] Large data changes have a backfill plan, timing estimates, and result verification.
- [ ] Environment configuration points to the right database, schema, context, and label.
- [ ] Credentials are supplied securely and accounts hold appropriate privileges.
- [ ] The pipeline promotes the same revision/artifact across environments.
- [ ] A rollback or forward-fix plan is ready, along with backups suited to the risk level.
- [ ] Post-deployment checks cover `DATABASECHANGELOG`, actual schema, logs, and application behavior.

Liquibase migration management is effective when the team treats changelogs as source code assets and treats each database as a deployment target with its own history. Application code, changesets, environment configuration, and execution evidence must always tie back to the same release. As a result, the team knows precisely which changes will run, which changes have run in each environment, and what to do when a deployment does not achieve the expected outcome.
