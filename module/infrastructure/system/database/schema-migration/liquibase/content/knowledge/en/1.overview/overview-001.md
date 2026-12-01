# What Is Liquibase and the Schema Change Management Problem

In an application, a database schema consists of objects such as tables, columns, primary keys, foreign keys, indexes, views, and stored procedures. Initial seed data or reference data may also need to change alongside that structure. As software evolves, these changes must be deployed in order and consistently across developer machines, test environments, staging, and production.

Liquibase is a versioned database change management tool. Instead of having each person manually run ad-hoc SQL statements, the team describes each change in a changelog, stores it alongside source code, and lets Liquibase determine which changes have not yet been applied and execute them according to the recorded history.

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the goal is to understand how to manage schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; and to practice verified migrations, rollbacks, multi-environment coordination, and integration with Spring Boot or CI/CD. This lesson builds the foundation for understanding why that workflow is necessary and which part of the problem Liquibase solves.

## 1. The Schema Change Management Problem

An application typically modifies its database in several ways:

- Adding tables or columns to support new features.
- Changing data types, or adding constraints, foreign keys, or indexes.
- Splitting a column into multiple columns and migrating existing data to the new structure.
- Updating reference data such as status lists, account types, or default configurations.
- Modifying views, triggers, or stored procedures.

If these changes are only recorded in deployment documents or sent over chat messages, the team runs into several problems:

| Problem | Consequence |
|---|---|
| No centralized history | It is hard to know which statements an environment ran and when they were executed. |
| Running SQL manually | Easy to miss steps, run steps out of order, or re-run an unsafe operation. |
| Each environment has a different schema | Bugs appear only in staging or production even though the application runs fine on a developer's machine. |
| Application code and schema are not released together | A new application version may require a column that does not exist yet or become incompatible with the old schema. |
| Directly editing deployment history | Impossible to reliably rebuild a new environment from the current source code. |
| No rollback plan | When a deployment fails, the team does not know which changes can be reversed and which require data restoration. |

For example, a new application version requires the **customer.status** column. If a developer adds the column directly on their local machine but forgets to update staging, the release may work in development and then fail when querying staging. If someone else creates the column manually in production, the environments end up with different histories and the team no longer has a repeatable process.

The core problem is therefore not merely writing an ALTER TABLE statement. The team needs a mechanism to describe changes, store them in version control, apply them in order, track deployed state, and verify assumptions before execution.

## 2. What Is Liquibase?

Liquibase is a database migration management tool. Developers declare changes in one or more changelog files. Each change is packaged as a changeset with a specific identifier, author, and content. When Liquibase runs against a database, it reads the changelog, compares it against the deployment history stored in that database, and executes only the missing changesets in the declared order.

Liquibase supports multiple changelog formats such as XML, YAML, JSON, and Liquibase-formatted SQL with annotations. With structured change types, Liquibase can generate SQL tailored to the supported database management system. When DBMS-specific features are needed, the team can use custom SQL or other suitable mechanisms.

Liquibase commonly helps teams:

- Bring schema changes and certain data changes into the same source-code release workflow.
- Track which changesets have been executed on each database.
- Detect when an already-applied changeset has been modified via checksums.
- Check conditions before running a change using preconditions.
- Declare rollback instructions when an operation can be reversed.
- Select deployment scope per environment using contexts, labels, and connection settings.
- Integrate migrations into Spring Boot applications or CI/CD pipelines.

Liquibase does not design your data model for you, nor does it replace SQL review, performance testing, backups, or application release planning. A syntactically valid changeset can still cause long table locks, fill up disk space, or break compatibility with a running application version. The team still must evaluate impact on the target DBMS and real data.

## 3. Core Concepts

### 3.1. Changelog

A changelog is a file that describes database changes. A master changelog typically serves as the entry point and includes smaller changelogs organized by feature or release version. A clear file breakdown makes reviews and history lookups easier.

Example directory structure:

~~~text
src/main/resources/
└── db/
    └── changelog/
        ├── db.changelog-master.yaml
        └── changes/
            ├── 001-create-customer.yaml
            ├── 002-add-customer-status.yaml
            └── 003-create-customer-index.yaml
~~~

The master changelog can declare the included files in order:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/changes/001-create-customer.yaml
  - include:
      file: db/changelog/changes/002-add-customer-status.yaml
  - include:
      file: db/changelog/changes/003-create-customer-index.yaml
~~~

Paths in `include` must point accurately to the changelog files within Liquibase's search path configuration. Teams should maintain a stable, readable naming convention that reflects order or change purpose.

### 3.2. Changeset

A changeset is the unit of change that Liquibase tracks and deploys. A changeset typically has three identifying components:

- **id**: an identifier chosen by the team.
- **author**: the person or team responsible.
- The path of the changelog file containing the changeset.

Therefore, having the same `id` alone does not make two changesets identical if the author or file path differs. Within the same changelog, choose meaningful IDs and do not reuse them arbitrarily.

A changeset can contain one or more changes. The following example creates the customer table:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 001-create-customer
      author: platform-team
      comment: Create table to store customer information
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
                  type: VARCHAR(320)
                  constraints:
                    nullable: false
                    unique: true
      rollback:
        - dropTable:
            tableName: customer
~~~

Once this changeset is applied successfully, Liquibase records it in the database's history. Subsequent `update` runs against the same database will not re-run that changeset by default.

Changesets should be scoped to a single meaningful change that can be reviewed independently. An overly large changeset makes failures hard to isolate; too many fragmented changesets make history hard to read. For important changes, include a `comment` so reviewers understand the intent and impact.

### 3.3. Change Types and Custom SQL

Change types are structured declarations for operations such as creating a table, adding a column, creating an index, adding a foreign key, or updating data. Structured declarations help Liquibase handle part of the syntax differences across supported database management systems.

When DBMS-specific statements are required, the team can use the `sql` change type or SQL-formatted changelogs. Custom SQL provides high control, but the author must evaluate DBMS compatibility, rollback syntax, and transactional behavior themselves. Never assume the same SQL statement will behave identically across every database.

### 3.4. Deployment History: DATABASECHANGELOG

Liquibase creates the `DATABASECHANGELOG` table to store the state of processed changesets. This table typically stores identifying fields such as `ID`, `AUTHOR`, and `FILENAME`, along with execution timestamp, execution order, execution type/result, checksum, and other metadata.

With this history, Liquibase knows which changesets have run on a specific database. Two environments can be at different states; on each deployment, Liquibase compares the changelog against the history of the exact environment it connects to.

`DATABASECHANGELOG` is Liquibase's source of deployment history. Do not arbitrarily delete or modify rows in this table to force a migration to re-run, as doing so can cause Liquibase to misinterpret the actual state of the schema.

### 3.5. Deployment Lock: DATABASECHANGELOGLOCK

`DATABASECHANGELOGLOCK` coordinates migration execution on the same database, preventing two concurrent Liquibase processes from updating the changelog simultaneously and causing conflicts. While one process holds the lock, other processes typically wait or terminate depending on configuration.

If a lock remains after a process terminates abnormally, verify that no migration is still running before releasing the lock. Deleting or updating the lock while the previous process is still active can cause two deployments to overlap.

## 4. How Does Liquibase Apply Migrations?

At a high level, a `liquibase update` run follows this sequence:

1. Read the root changelog and all included changelogs.
2. Connect to the target database using the configured connection details and granted privileges.
3. Acquire the deployment lock to coordinate concurrent updates.
4. Read `DATABASECHANGELOG` and determine which changesets have not yet been applied.
5. Evaluate contexts, labels, and relevant preconditions.
6. Generate or execute SQL for eligible changesets in order.
7. Record execution history, checksum, and result in `DATABASECHANGELOG`.
8. Release the lock once complete.

This sequence makes migrations repeatable across environments: the same set of changelogs is compared against each database's own history. However, the final outcome still depends on the DBMS version, privileges of the deployment account, existing data, and environment conditions.

Liquibase can manage transactions per changeset when the DBMS and operation type support it. Not all DDL operations have the same transactional behavior across every database. For multi-step changes or operations that cannot be rolled back via a transaction, design the changeset so partial states can be detected and recovered safely.

## 5. Preconditions: Checking Assumptions Before Changes

A precondition is a condition that Liquibase evaluates before executing a changeset or a group of changes. It confirms that the environment is in the expected state for the migration—for example, that a table already exists, a column does not yet exist, the target DBMS matches, or the connection uses an appropriate account.

For example, the changeset below adds the `status` column only when the `customer` table already has the `email` column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 002-add-customer-status
      author: platform-team
      preConditions:
        - onFail: HALT
        - columnExists:
            tableName: customer
            columnName: email
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: status
                  type: VARCHAR(20)
                  defaultValue: ACTIVE
      rollback:
        - dropColumn:
            tableName: customer
            columnName: status
~~~

Common handling options when a precondition fails:

| `onFail` value | General behavior |
|---|---|
| HALT | Stops the update process. Usually the safest choice when a required assumption is false. |
| WARN | Logs a warning and continues processing the changeset. Use only when the team clearly understands the risk. |
| CONTINUE | Skips the changeset in this run and continues; the changeset is not marked as executed. |
| MARK_RAN | Skips the changeset body but records it as executed. Use only when the current state truly equals the desired outcome. |

Preconditions can also encounter errors during evaluation, such as insufficient privileges to read metadata or unstable connections. Distinguish between a condition evaluating to false and an inability to check the condition. Error handling can be configured via `onError`; for critical migrations, halting deployment is generally safer than continuing in an undetermined state.

Preconditions do not replace testing. They verify declared assumptions, not that data is business-valid, that new queries are fast enough, or that the application is compatible with the schema.

## 6. Checksums: Protecting Changeset Consistency

When a changeset is applied, Liquibase computes a checksum and stores it in `DATABASECHANGELOG`, typically in the `MD5SUM` column. On subsequent runs, Liquibase recomputes and compares the checksum to detect whether the changeset's content has changed since it was previously deployed.

Checksums help catch a common process mistake: directly editing an old changeset after it has already run in an environment. If the content changes, Liquibase may raise a validation error because the checksum no longer matches. This serves as a signal for the team to inspect the change history.

A key best practice is to treat deployed changesets as immutable history. If you need to adjust the schema or fix data, create a new changeset describing the adjustment. This ensures a fresh environment can replay the exact sequence of changes that existing environments went through.

Liquibase provides special attributes such as `runOnChange` to re-run a changeset when its content changes, which is often useful for replaceable objects like views or stored procedures. `runAlways` allows running a changeset on every update. These are intentional behaviors that require careful review; never enable them to mask edits to migration history.

A checksum is a content consistency check for changesets within the Liquibase workflow, not a security signature for the entire database. Clearing or recalculating checksums in bulk should not be the default fix for errors caused by modifying an old changeset. Before using checksum management commands, identify the root cause and assess the impact across environments.

## 7. Rollback: Preparing a Controlled Retreat

Rollback is the operation of reversing one or more deployed changesets. For some structured change types, Liquibase can infer the inverse operation. For custom SQL or operations without an obvious inverse, the team must declare an explicit rollback.

For example, in the table-creation changeset above, the rollback drops the newly created table. For a changeset that adds a column, the rollback can drop that column provided dropping it does not lose data that must be retained.

Not every migration can be rolled back safely:

- Dropping a column or table can destroy unrecoverable data.
- Merging multiple records into one may have no inverse transformation.
- Sending data to an external system cannot be undone with SQL alone.
- A change already used by the new application version may render rolling back to the old application version incompatible.

Therefore, rollback must be designed alongside the migration and tested on representative data. Before running in production, the team should know which objects the rollback affects, whether it causes data loss, whether the application must be stopped, and whether restoring from backup is required. Rollback does not replace backups or disaster recovery plans.

In some situations, deploying a new forward-fix changeset is safer than running a rollback. For example, if a migration has already written new business data and the application has started using it, a forward migration can preserve that data and bring the schema back to a compatible state more safely.

## 8. Multi-Environment Coordination

Typically, a team maintains a single set of changelogs in version control and applies it to each database using environment-specific connection configurations. The changelog describes the sequence of changes; host, database, username, and password details are supplied per environment.

Several mechanisms help control scope:

- **Contexts**: select groups of changesets by deployment context, such as sample data used only in development environments.
- **Labels**: tag changesets so pipelines can select the subset of changes appropriate for a release target.
- **Properties**: externalize environment-varying values into configuration rather than hardcoding connection details or deployment values in the changelog.

The team should standardize how contexts and labels are used. If a pipeline filter accidentally excludes a required changeset, an environment may miss schema objects even though the deployment command finishes without an obvious error. Essential migrations for the application should not depend on loosely controlled optional filters.

Avoid having multiple independent processes own migrations for the same database concurrently. If a Spring Boot application runs Liquibase on startup and a CI/CD pipeline also runs Liquibase, clearly define which side owns schema deployment and coordinate execution order. The lock table helps prevent concurrent runs, but it does not replace a unified release design.

## 9. Integration with Spring Boot and CI/CD

### 9.1. Spring Boot

In a Spring Boot application, you can add the `liquibase-core` library to the classpath and configure a `DataSource`. When Liquibase is enabled, Spring Boot can run migrations during application startup.

Example configuration in `application.yaml`:

~~~yaml
spring:
  liquibase:
    change-log: classpath:db/changelog/db.changelog-master.yaml
    enabled: true
~~~

The master changelog file must reside in the correct location on the classpath. Connection details are typically configured via Spring Boot's datasource or separate Liquibase settings when needed. The migration account needs the necessary DDL/DML privileges; the application's runtime account can be granted narrower privileges.

If the team chooses Liquibase to manage the schema, avoid letting an ORM's auto-DDL mechanism and Liquibase modify structure from two independent sources. You can configure Hibernate in a schema-checking mode such as `validate`, depending on the version and application setup, to catch mismatches at startup.

In multi-replica systems, running migrations whenever every instance starts up can introduce startup latency or deployment contention. Consider running migrations in a dedicated release step before starting the new application version, or ensure startup coordination is handled appropriately.

### 9.2. CI/CD

A pipeline typically structures migrations into auditable and traceable steps:

1. Validate the changelog and configuration using `liquibase validate`.
2. Generate the planned SQL using `liquibase updateSQL` to review impact before execution.
3. Run the migration against an integration-testing database.
4. Verify schema, data, compatibility, and execution duration.
5. Promote the exact same tested changelog version to staging and then production according to the team's approval workflow.
6. Record deployment logs, source code version, outcome, and the user or pipeline that executed it.

`validate` catches certain changelog structural and consistency issues, while `updateSQL` lets you inspect the SQL Liquibase plans to generate. Neither step proves that the migration will definitely succeed on production data; testing on the target DBMS and sufficiently representative data is still required.

Credentials should be supplied via CI/CD environment secrets or a secrets management system. Avoid storing passwords in the repository, changelogs, or pipeline logs. The deployment account should have only the required privileges and be managed separately from regular application accounts.

## 10. Safe Migrations While the Application Is Running

A migration can be schema-valid and still disrupt a running application. For instance, if a new version immediately requires a mandatory column while the old version is still writing data, adding the column with a strict constraint too early can break one of the two versions.

For systems requiring continuous deployment, the **expand–migrate–contract** strategy can be used:

1. **Expand**: add the new structure in a backward-compatible way, such as adding a nullable column or new table so the old version continues working.
2. **Migrate**: release the application capable of reading/writing the new structure; backfill old data in batches and monitor results.
3. **Switch**: switch primary read traffic to the new structure once the data is verified.
4. **Contract**: in a later release, remove the old column or structure once no running application version depends on it.

For large tables, evaluate index creation time, lock levels, log volume, backfill throughput, and resumability after failure. Some DBMSs support less-locking index creation or online DDL operations; syntax and limitations vary by database. Consult the target DBMS documentation to choose the specific strategy.

## 11. Recommended Workflow

When creating a new migration, you can follow this sequence:

1. Clarify requirements: whether it is a schema or data change, which environments are affected, and which application version needs it.
2. Write a new changeset with `id`, `author`, `comment`, and a small, clearly scoped change.
3. Add preconditions when the migration depends on an existing state that must be confirmed.
4. Declare a rollback if a safe inverse exists; document limitations if the operation cannot be undone.
5. Run validation and inspect the generated SQL.
6. Apply it to a test database whose structure and data closely resemble production.
7. Verify `DATABASECHANGELOG`, schema, data, runtime duration, and error logs.
8. Test the application against both the pre-migration and post-migration schemas if the release process requires multi-version compatibility.
9. Commit the changeset to the repository, review it alongside application code, and deploy through environments in order.
10. Once applied, keep historical changesets unchanged; record any subsequent adjustments as new changesets.

A good migration has a clear purpose, verifiable expected outcomes, and a failure-handling plan. For operations carrying data-loss risk, supplement with backups, recovery plans, or safely resumable data-conversion steps.

## 12. Common Mistakes and How to Prevent Them

| Mistake | How to Prevent |
|---|---|
| Editing an already-executed changeset | Create a new changeset to fix state; use `runOnChange` only for explicitly designed cases. |
| Using duplicate IDs or arbitrarily changing file paths | Enforce an ID naming convention and stable changelog organization. |
| Ignoring a failed precondition | Determine why the state is unexpected; never use `MARK_RAN` just to keep the pipeline moving. |
| Assuming rollback always restores data | Write and test rollbacks; prepare backups or forward-fix migrations. |
| Running migrations concurrently from multiple places | Designate a single deployment owner per database and coordinate pipeline/application startup. |
| Testing only against an empty database | Test with existing data, edge-case data, and realistic data volumes. |
| Granting overly broad DDL privileges to the runtime account | Separate migration privileges from routine application runtime privileges when architecture permits. |
| Treating `validate` as proof that the migration will work | Review generated SQL and test execution on the exact DBMS, version, and representative data. |

## 13. Conclusion

Liquibase solves the database change management problem by turning migrations into versioned, identified, and repeatable history. A changelog describes the sequence of changes; a changeset is the execution unit; preconditions verify assumptions; checksums detect edits to historical content; `DATABASECHANGELOG` stores applied state; `DATABASECHANGELOGLOCK` coordinates concurrent updates; and rollback provides a retreat path when operations are reversible.

Liquibase's value comes from combining the tool with release discipline: keeping executed changesets immutable, inspecting planned SQL, testing on representative data, coordinating migrations with the application lifecycle, and recording outcomes in every environment. When these principles are followed consistently, teams gain stronger control over schema and data changes in both Spring Boot applications and CI/CD pipelines.
