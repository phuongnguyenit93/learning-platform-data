# The Role of Liquibase in the Application and Database Lifecycle

## 1. Why Must Database Changes Move with the Application Lifecycle?

An application rarely keeps the same data structure throughout its lifetime. As a product adds features, the development team may need to add tables, columns, constraints, or indexes, change data types, normalize existing data, or remove obsolete structures. These changes directly affect running code and user-generated data.

If databases are edited manually in each environment, environments easily drift: a developer's machine has a new column that the test environment lacks; a statement runs in staging but is missed in production; or a data fix is performed without any history to explain it. At that point, deploying the application becomes hard to repeat and hard to verify.

Liquibase solves this problem by describing schema and data changes as versioned migrations, storing them in changelogs managed alongside source code, and applying them in order to the target database. As a result, database changes become something that can be reviewed, tested, deployed, and audited within the software development lifecycle.

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the core focus is how to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; while practicing verified migrations, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD. Liquibase is the tool that orchestrates those changes. It does not replace data design, backups, release strategies, or the team's testing process.

## 2. Where Does Liquibase Fit in the Application Lifecycle?

Liquibase connects data-change decisions to the process of delivering application versions across environments. A typical lifecycle can be viewed across the following stages:

| Stage | Database-related work | Role of Liquibase |
|---|---|---|
| Analysis and design | Identify new data, relationships, constraints, and how existing data is transformed | Provides a way to represent changes as ordered steps for the team to discuss and review |
| Development | Write application code and corresponding migrations | Stores changelogs, changesets, and rollbacks alongside the repository |
| Testing | Verify migrations on a clean database and on data close to production | Applies migrations, verifies results, and catches invalid changes |
| Packaging and release | Determine which application version requires which data structure | Bundles changelogs into the release artifact or deployment package |
| Deployment | Update schema and data in the target environment | Compares deployment history against the changelog, then runs missing changesets |
| Operations | Monitor status, handle errors, and manage subsequent changes | Stores execution history, checksums, and deployment details to aid investigation |
| Recovery or hotfix | Return the system to a safe state when a migration fails | Supports rollback for reversible changes; provides history to decide remediation steps |

The key point is that migrations must be developed and released together with the corresponding application changes. A code version may require a new column, and if the migration has not run yet, the application can fail when querying. Conversely, dropping a column immediately while old code is still running during a rolling deployment can cause old instances to fail.

Therefore, Liquibase helps manage database state, while the development team must still ensure compatibility between running application versions and the current schema.

## 3. Core Components and How They Work Together

### 3.1. Changelog: An Ordered Description of Changes

A changelog is a file or set of files describing the changes to be applied. Liquibase supports multiple formats such as YAML, XML, JSON, and SQL. A root changelog typically serves as the entry point and loads child changelogs using `include` or `includeAll`.

The changelog is the change history managed in the repository. It tells readers what the team intends to change, in what order, and under what conditions. Once a change has been deployed, the team should treat that changeset as immutable; new changes are added via new changesets so that history across environments remains comparable.

Example of a simple YAML changelog:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: platform-team
      changes:
        - createTable:
            tableName: customer
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: email
                  type: varchar(320)
                  constraints:
                    nullable: false
~~~

The file above declares a change that creates the `customer` table. In a real project, you must choose data types, constraint names, key-generation strategies, and uniqueness rules suitable for the database management system (DBMS) in use. The example only illustrates Liquibase structure, not a complete design for every system.

### 3.2. Changeset: The Identified and Tracked Unit of Change

A changeset is the unit Liquibase identifies to decide whether a change has already run. A changeset has three key identifying components:

- **id**: a code chosen by the team to distinguish the changeset.
- **author**: the author or team identifier that created the changeset.
- **changelog path**: the location of the file containing the changeset, used by Liquibase in the history identifier.

Together, these three components form the changeset's identifying key in the deployment history. Therefore, do not arbitrarily change the `id`, `author`, or move the file after a changeset has been applied in a shared environment. Agree on naming conventions and directory structure from the start.

A changeset should represent a single clear change purpose, such as creating a table, adding a column, creating an index, or transforming a set of data. Breaking changes into small steps makes review, testing, and troubleshooting easier. However, do not fragment them so much that dependency order becomes hard to follow.

Liquibase records executed changesets in the **DATABASECHANGELOG** history table. On subsequent update runs, Liquibase compares the changelog against this history to skip changesets already applied with matching identifiers and run only the missing ones. This allows the same set of changelogs to move across environments without deployers needing to remember which statements were run.

### 3.3. DATABASECHANGELOG and DATABASECHANGELOGLOCK

Liquibase typically creates and manages two system tables in the configured schema:

- **DATABASECHANGELOG** records applied changesets, including identifier fields, timestamp, checksum, and execution type. This is Liquibase's source for determining migration history.
- **DATABASECHANGELOGLOCK** manages the deployment lock to prevent multiple Liquibase processes from concurrently updating the changelog on the same database.

The deployment lock is especially important when multiple application instances start up almost simultaneously or when multiple pipelines accidentally run migrations in parallel. The locking mechanism serializes Liquibase operations, but it does not replace designing a release process with a single owner responsible for running migrations. If a process terminates abnormally and the lock remains held, operators must inspect processes, logs, and database state before releasing the lock; never delete or edit the lock table reflexively.

Table names and certain columns may be configurable or differ across versions. Do not use these tables to store business data or edit their rows directly via manual operations.

### 3.4. Checksum: Detecting Modified Changesets

When executing a changeset, Liquibase computes a checksum and stores the value in `DATABASECHANGELOG`. On subsequent runs, Liquibase recalculates it to verify whether the current content still matches the recorded content.

If an already-deployed changeset is modified, the checksum can change and Liquibase reports a mismatch. This is an important signal: the same migration identifier now represents different content across deployments. The standard fix is to restore the old changeset to the exact released content and create a new changeset for the new requirement.

Do not use commands that clear or refresh checksums merely to bypass the error. Commands like `clearCheckSums` have broad impact and are only appropriate in well-understood, controlled maintenance situations with a verification plan. Changing checksums does not by itself prove that the actual schema is correct.

### 3.5. Preconditions: Confirming Conditions Before Changes

A precondition is a condition that Liquibase checks before running a changeset or changelog. Conditions can verify the DBMS, database version, schema, tables, columns, data, or expected state.

The following example creates an index only if that index does not already exist:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-customer-email-index
      author: platform-team
      preConditions:
        onFail: HALT
        not:
          - indexExists:
              tableName: customer
              indexName: idx_customer_email
      changes:
        - createIndex:
            tableName: customer
            indexName: idx_customer_email
            columns:
              - column:
                  name: email
~~~

Preconditions make migration assumptions explicit and help stop early when an environment is not in the expected state. Distinguish between two cases:

- **onFail** handles when the condition evaluates successfully and the result is false.
- **onError** handles when Liquibase cannot evaluate the condition, such as due to a query error or access permissions.

Options like `HALT`, `WARN`, `CONTINUE`, or `MARK_RAN` have different operational meanings, and their applicable scope depends on how they are declared as well as the Liquibase version. `HALT` is usually appropriate when continuing could corrupt data or schema. `MARK_RAN` requires particular caution because a changeset can be recorded as processed even though its inner changes were not executed; use it only when the current state has been verified to be equivalent to the desired outcome.

Preconditions are not a self-healing mechanism for every drift. If a condition fails, developers must understand why the environment differs from expectations, decide how to bring it to a valid state, and only then proceed with deployment.

## 4. How Does Liquibase Support Multiple Environments?

A system typically has local, integration, test, staging, and production environments. These environments may differ in data, connection details, access privileges, and scale, yet they must progress along the same reviewed migration history.

### 4.1. Shared Changelog, Separate Environment Configuration

Normally, the changelog describes the changes needed by the application, while connection configuration is supplied separately per environment. URLs, usernames, passwords, default schemas, and sensitive information must not be hardcoded in changelogs or committed to the repository.

Liquibase provides contexts and labels to select changesets suited to the deployment purpose. They can be useful for sample data, tasks that run only in test environments, or groups of migrations controlled by release tags. However, if contexts are used to unintentionally create diverging schema histories, environments can gradually drift apart. Clearly define which changesets are mandatory across all environments and which are genuinely conditional.

A helpful rule is that for any given application version, the team should be able to explain clearly which changesets need to be applied in each environment. Any difference must be intentional, reviewed, and verifiable.

### 4.2. Deployment Order and Compatibility

In a typical deployment, migrations must finish before an application version that depends on the new schema is brought up to serve traffic. With rolling deployments or multiple instances, this ordering must account for both old and new code coexisting for a period of time.

For example, when adding a `phone_number` column:

1. Add the column in a way compatible with the old application, typically allowing `NULL` or providing an appropriate default value.
2. Release the application capable of reading and writing the new column while still handling records that do not yet have a value.
3. Transform or backfill legacy data on a trackable schedule.
4. Only after confirming all instances and data meet requirements should you consider adding `NOT NULL` or tighter constraints.

This is the expand-contract approach. It reduces risk when schema and application are updated at different times. Liquibase executes each schema/data migration step; compatibility logic must still be designed in application code and the release plan.

### 4.3. Caution with Large Data Migrations

Data changes can take much longer than simple structural changes. A statement updating an entire large table can hold locks for a long time, generate heavy I/O load, lengthen deployment duration, or impact application queries.

For large datasets, consider:

- Migrating data in bounded batches that can resume after interruption.
- Measuring execution time, transaction log volume, and locking impact on a realistic DBMS.
- Separating long backfills into monitored operational tasks instead of blocking application startup.
- Defining how to check processed record counts, remaining record counts, and completion criteria.
- Having a plan to pause, resume, or fix data if the job fails midway.

Liquibase helps store migration definitions and history, but it does not automatically guarantee that every statement is safe on large tables. DDL characteristics, locking, transactions, and index creation differ across PostgreSQL, MySQL, Oracle, SQL Server, and other DBMSs; test on the exact target database type and version.

## 5. Rollback and Handling Migration Failures

Rollback is the ability to revert applied changes back to a previous state. Liquibase supports rollback based on explicitly declared rollback blocks or auto-generated rollbacks for certain change types. Not every operation can be fully reversed.

Example of a changeset with an explicit rollback:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 003-create-audit-event
      author: platform-team
      changes:
        - createTable:
            tableName: audit_event
            columns:
              - column:
                  name: id
                  type: bigint
                  constraints:
                    primaryKey: true
                    nullable: false
              - column:
                  name: event_type
                  type: varchar(100)
      rollback:
        - dropTable:
            tableName: audit_event
~~~

The rollback in this example drops the `audit_event` table. If the table has already received real data, running the rollback will lose that data. Therefore, a syntactically valid rollback is not necessarily a business-safe option.

Before deploying, the team must evaluate:

- Is the change reversible? If dropping a column or transforming data discards information, a rollback may not be able to restore the original values.
- Is a backup or snapshot required before the migration? Backups must have a tested restore procedure, not just exist on paper.
- Can we fix forward with a new changeset? In many production situations, a forward-fix migration is safer than rolling back a schema currently in use by the application.
- Is the previous application version compatible with the post-rollback schema? Evaluate code, data, and running instances together.
- Who decides to halt deployment, roll back, or continue remediation? Decisions must be based on operational signals and blast radius.

When a migration fails, inspect logs to identify the failing changeset and statement, and check `DATABASECHANGELOG`, `DATABASECHANGELOGLOCK`, and the actual schema state. Do not assume an entire changeset always rolls back atomically: transactional behavior depends on the DBMS, statement types, and execution settings. Some DDL statements auto-commit or do not support transactions as expected.

If you need to re-run after an error, first verify how far the changes actually progressed. Directly editing the history table to force Liquibase to re-run can leave history out of sync with reality. Choose a controlled recovery or forward-fix approach, then record changes via a new migration when appropriate.

## 6. Integrating Liquibase with Spring Boot

In a Spring Boot application, Liquibase is typically integrated via the Liquibase dependency matching the Spring Boot version in use. When the dependency is present and enabled in configuration, Spring Boot can automatically trigger migrations during application context initialization.

A minimal configuration in `application.yml` can look like this:

~~~yaml
spring:
  liquibase:
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    enabled: true
~~~

Spring Boot's `DataSource` supplies the connection for Liquibase in common setups. Depending on the system, the team can configure a dedicated datasource or Liquibase settings, the schema for history tables, default schema, contexts, labels, and related parameters. Check the documentation for your specific Spring Boot and Liquibase versions to use the exact property names.

A suitable workflow for development environments:

1. The developer creates a changeset in the changelog directory and updates the root changelog to include that file.
2. Start the application or run Liquibase against a test database.
3. Verify the schema, data, and migration logs.
4. Run application tests against the newly updated schema.
5. Commit the changelog alongside the code changes for review and release.

In production, decide clearly who runs migrations. If every Spring Boot instance runs migrations at startup, Liquibase's lock helps avoid concurrent execution, yet multiple instances starting together can still block waiting on each other and the application account may end up needing overly broad privileges. For systems with strict operational requirements, it is usually better to run migrations as a dedicated pipeline step or job before deploying application instances. Once the job succeeds, the application is updated.

If a separate pipeline or job is responsible for running migrations, application configuration can disable Liquibase auto-run using the appropriate property, such as **spring.liquibase.enabled: false**, to prevent repeated execution from each instance. Ensure both the migration job and the application reference the exact same changelog, artifact version, and target database.

The migration account typically needs DDL privileges and higher data privileges than the runtime account. Consider separating the migration account from the application account that only needs query and business-update privileges. Connection secrets must come from the environment's secrets management system and never be placed in the repository.

## 7. Liquibase in CI/CD Pipelines

CI/CD turns migrations into a repeatable step in the release pipeline. A reference pipeline includes:

| Step | Check or action | Expected result |
|---|---|---|
| Code review | Review changelog, changeset order, preconditions, rollback, and compatibility | Migration has a clear purpose and is approved |
| Syntax validation | Run Liquibase `validate` on the changelog | Detects invalid changelog structure or references |
| SQL preview | Generate planned SQL with `updateSQL` or the equivalent command for the version in use | Reviewers see statements that could impact the DBMS |
| Migration testing | Run `update` on a dedicated test database, ideally matching production's DBMS | Migration succeeds and reaches the desired state |
| Application testing | Run integration tests and verify compatibility with the post-migration schema | Application features work with the new schema |
| Migration deployment | Run `update` using connection details for the target environment | `DATABASECHANGELOG` records the expected changesets |
| Application deployment | Update the application after the migration satisfies conditions | Application version runs on a compatible schema |
| Post-deployment verification | Check logs, health checks, critical queries, and operational metrics | Early detection of schema or data issues |

Common commands in the workflow include `validate` to check the changelog, `updateSQL` to preview SQL, and `update` to apply migrations. Exact syntax may vary across CLI versions or integration modes; pipelines should pin the Liquibase version and test commands in the build environment.

Do not run production migrations from every build branch or every application restart. Tie migrations to an approved artifact, control credentials, and ensure only one pipeline/job is authorized to deploy to that environment at a time. Deployment logs should record application version, changelog version, environment, triggering user or pipeline, and outcome.

## 8. Practicing a Safe Change Workflow

Suppose an application release needs to add a `customer_preference` table to store customer preferences. It can be rolled out in the following sequence:

**Step 1 — Assess impact.** Clarify primary key, foreign keys, uniqueness, nullability, projected size, access privileges, and how the application reads/writes data. Identify which application versions will coexist during the release.

**Step 2 — Create the changeset.** Add a new changeset to the changelog following the project's `id` and `author` conventions. If the change depends on existing state, add appropriate preconditions. Declare rollback when the inverse can be described accurately and evaluate data-loss impact.

**Step 3 — Review the migration.** Inspect object names, data types, constraints, DBMS compatibility, execution order, and lock impact. Generate SQL to inspect actual statements if the system requires fine-grained DBMS-level scrutiny.

**Step 4 — Dry run.** Apply the changelog on a test database of the same type as the target environment. Verify the table is created, constraints take effect, sample data is handled properly, and the application can use the new schema.

**Step 5 — Verify history.** Confirm the changeset appears in `DATABASECHANGELOG` with the expected identifier and checksum. Re-run the update process to verify Liquibase does not re-execute completed changesets.

**Step 6 — Deploy in order.** Run the migration via a controlled release job, wait for success, and only then deploy the application version that depends on the new table. For rolling deployments, maintain compatibility between old code and new schema throughout the rollout.

**Step 7 — Verify and retain evidence.** Check health checks, application logs, business queries, migration history, and operational metrics. Archive pipeline outputs for traceability during incident investigation.

## 9. Common Mistakes

| Mistake | Consequence | How to Prevent |
|---|---|---|
| Editing a changeset already executed in a shared environment | Checksum mismatch; history diverges across environments | Keep released changesets immutable and create new changesets |
| Using duplicate IDs or arbitrarily changing changelog paths | Liquibase may misidentify changesets or fail to match history as expected | Use stable naming conventions and review file structure changes |
| Using `MARK_RAN` to bypass errors | History records the changeset as processed while the schema has not reached the required state | Use only after verifying actual state matches migration outcome |
| Using the same high-privilege account for the runtime application | Expands blast radius if credentials leak or the application is compromised | Separate migration privileges from runtime privileges where appropriate |
| Running large DDL or backfills directly during multi-instance startup | Prolonged startup, lock contention, and heavy database load | Use a controlled migration job, measure load, and batch data tasks |
| Assuming rollback always restores data | Can cause data loss or leave a schema incompatible with the application | Evaluate reversibility, backup/restore, and forward-fix options |
| Testing only on H2 while production uses a different DBMS | Differences in SQL, data types, DDL, and transactions can be missed | Test migrations on the same DBMS type as the target environment |
| Skipping SQL preview and post-deployment checks | Can release expensive or unintended statements | Review SQL, logs, history, and post-deployment metrics |

## 10. Pre-Release Checklist

Before allowing the pipeline to update the database, confirm:

- The root changelog loads all new migration files properly.
- Each changeset has a clear `id`, `author`, and purpose; already-deployed changeset content has not been edited.
- Preconditions accurately reflect assumptions about environment state; `onFail` and `onError` behaviors have been considered.
- Generated SQL suits the target DBMS and version.
- Migrations have been run on sufficiently representative test data; large data changes have a dedicated monitoring plan.
- Rollback or forward-fix options have been evaluated; backups and restore capability are confirmed when needed.
- The new schema remains compatible with application versions throughout deployment.
- Only one job/pipeline is responsible for updating the target environment; privileges and secrets are appropriately restricted.
- `DATABASECHANGELOG` and deployment logs reflect the exact changesets, checksums, and results.
- Post-deployment verification steps and an owner for handling migration failures are in place.

## 11. Conclusion

Liquibase brings schema and data changes into the software development workflow as identified, ordered, and history-tracked migrations. Changelogs help teams manage change intent; changesets are the execution units; preconditions validate input state; checksums detect modified content; `DATABASECHANGELOG` stores history; and the locking mechanism coordinates concurrent updates.

Liquibase's value shines brightest when integrated end-to-end from code review, testing, and packaging through deployment and operations. To use it safely, teams must keep released changesets immutable, test on real DBMSs, manage environment differences intentionally, design migrations compatible with multiple application versions, and prepare recovery plans. When these practices are maintained, the database becomes a predictable and traceable part of the application lifecycle.
