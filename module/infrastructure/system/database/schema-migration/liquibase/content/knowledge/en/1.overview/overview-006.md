# Scope of Use, Limitations, and Choosing the Right Tool

Liquibase is a versioned database change management tool. It turns schema and data changes into identified migrations stored in source control and deployed in a deterministic order. As a result, the development team knows which changes have run on each database, can recreate environments, coordinate across multiple contributors, and integrate migrations into CI/CD workflows.

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, the focus is on managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and integrating with Spring Boot or CI/CD. This lesson identifies when Liquibase is appropriate, what limitations must be accounted for, and how to choose the right tool based on system characteristics.

## 1. What Problems Does Liquibase Solve?

As an application evolves, database structure changes too: adding tables or columns, creating indexes, modifying constraints, transforming data, inserting reference data, or removing obsolete structures. If each environment is updated using manual SQL statements, teams easily run into situations such as:

- Development, test, and production environments having different schemas because a migration was missed.
- A change being executed twice or out of order.
- Not knowing who deployed which change and when.
- New application code being released while the database is not ready, or the database changing while older application instances are still running.
- Recovery becoming difficult because there is no rollback plan or modified data cannot be restored with a simple inverse operation.

Liquibase places changes into version-controlled changelogs. Each changeset has an identifier consisting of ID, author, and changelog location; Liquibase uses that identifier to track execution. When running migrations, Liquibase reads the changelog, identifies changesets not yet applied to the target database, executes them in order, and records history in its management tables.

Typically, **DATABASECHANGELOG** records applied changesets, including identifiers, execution timestamp, and checksum. **DATABASECHANGELOGLOCK** coordinates execution to prevent multiple Liquibase processes from updating the same database concurrently. This is a tracking and deployment-locking mechanism; it does not replace business-level locking, access control, or application synchronization.

Liquibase supports describing changes in changelog formats such as XML, YAML, JSON, and Liquibase-formatted SQL. You can use structured change types to increase DBMS independence, or write raw SQL when database-specific syntax is needed. Regardless of format, migration content must still be reviewed and tested on a DBMS, version, and configuration close to the target environment.

## 2. Appropriate Scope of Use

### 2.1. Schema Lifecycle Management

Liquibase is well suited when the schema changes regularly over the product lifecycle and must be deployed consistently across multiple environments. Typical examples include:

- Creating tables, columns, primary keys, foreign keys, unique constraints, and indexes.
- Changing data types, column lengths, default values, or nullability.
- Splitting or merging table structures in stages.
- Creating views, sequences, triggers, procedures, or other database objects when supported by the change type and database.
- Tagging changes by environment using contexts or labels to select which subset of migrations to run.

A changelog can be split into multiple files by feature, business domain, or development phase and linked from the root changelog. This organization makes review and maintenance easier, yet include order remains part of deployment ordering. Do not rely on filename sorting or assume Liquibase will automatically order migrations by business meaning.

### 2.2. Controlled Data Changes

Liquibase can also manage data, such as:

- Adding or updating catalog records, status codes, and reference data.
- Transforming data when schema changes, such as normalizing values or migrating data from an old column to a new column.
- Running a one-time backfill with a clear scope and conditions.
- Combining structural changes and data changes within the same deployment plan.

Data migrations must be designed more carefully than simple DDL migrations. You must assess record counts, execution duration, potential table locking, log volume, impact on replicas, and re-runnability. For large tables, consider batch backfilling with a dedicated job that supports checkpointing and resumability; do not assume a single changeset is the best way to update millions of rows during peak hours.

### 2.3. Synchronizing Multiple Environments and Multiple Teams

When a product has local, development, test, staging, and production environments, changelogs managed in source control ensure environments receive the same sequence of changes. Each database still retains its own execution history, making it possible to inspect which changesets have run and which remain pending.

Liquibase works well when multiple teams contribute migrations concurrently, provided the organization agrees on conventions for IDs, authors, directory structure, review processes, and schema ownership. With multiple independent databases, each database can have its own changelog or deployment configuration. With multi-tenant deployments sharing a schema pattern, define clearly how migrations are orchestrated across tenants, rate limits, and how partial tenant failures are handled.

### 2.4. Release Pipeline Integration

Liquibase can run standalone from the CLI, inside a CI/CD pipeline, or embedded in a Spring Boot application. This enables the team to validate changelogs, preview planned SQL, deploy to a test database, and apply migrations in a controlled step of the release process.

For production, a dedicated migration step in the pipeline or a controlled deployment job is usually easier to observe and operate than having every application replica launch migrations on its own. If you choose to run migrations inside the application, ensure locking behavior, privilege configuration, startup ordering, and failure behavior have been thoroughly tested.

## 3. Core Components to Understand Before Choosing Liquibase

| Component | Role | Operational significance |
|---|---|---|
| Changelog | Collection or entry point of database changes | The migration history managed in source control |
| Changeset | Unit of change with ID, author, and changelog location | Typically applied once per database; must remain stable after deployment |
| Precondition | Condition that must hold before running a changeset or changelog | Prevents migrations from running in an unsuitable database state |
| Checksum | Recorded verification digest of changeset content | Detects whether content changed compared to a previous run |
| Rollback | Declaration or mechanism to reverse a change | Supports planned recovery; does not guarantee all changes are reversible |
| `DATABASECHANGELOG` | Deployment history table | Shows which changesets have run on the database |
| `DATABASECHANGELOGLOCK` | Deployment lock coordination table | Reduces the risk of two Liquibase processes updating the same database simultaneously |
| Context and label | Changeset selection filters | Helps control deployment scope by environment or purpose |

Changeset IDs must be unique within the scope managed by the team, traceable, and stable. Once a changeset has been applied in any shared environment, treat that content as immutable history. If logic needs fixing, create a new changeset to adjust database state. Modifying an already-run changeset can cause checksum mismatches, halting deployments or forcing the team to reconcile history drift.

Preconditions should express verifiable conditions, such as requiring the database to be PostgreSQL, a table not yet existing, or a required column already being present. Choose failure behavior intentionally: halt deployment, skip, or mark as ran. Arbitrarily using **MARK_RAN** can cause Liquibase to record a changeset as completed while the desired structure was never actually created. For mandatory changes, stopping with **HALT** is usually safer because it forces operators to investigate database state.

Checksums detect changesets modified after execution; they do not prove a migration is business-correct, do not verify data completeness, and do not replace review. Do not treat clearing or refreshing checksums as the routine fix for every error. Before resolving a checksum mismatch, determine which changesets were deployed, what content changed, and what state the database is currently in.

Rollback can be declared explicitly in a changeset or auto-generated by Liquibase for certain change types. Auto-generation capability depends on the change type and database. Operations such as deleting data, overwriting data, one-way conversions, or executing custom SQL may lack a safe rollback. For critical changes, write intentional rollbacks and test them on a representative copy of data.

## 4. Limitations and Costs to Account For

### 4.1. Does Not Eliminate Differences Across DBMSs

Structured change types help make a changelog usable across multiple DBMSs, yet they do not guarantee every database shares identical data types, syntax, index behavior, constraints, sequences, locking, or transactions. Raw SQL is usually tied to a specific dialect. Even within the same DBMS, version differences and extensions can affect behavior.

If a product supports multiple databases, clearly define the compatibility goal: share the entire changelog, share most of it while isolating database-specific changes, or maintain separate changelogs per database. Testing on every supported DBMS is mandatory; validating changelog syntax alone does not prove SQL will execute successfully on every target.

### 4.2. Does Not Solve Schema Design Problems Automatically

Liquibase manages and deploys described changes. The tool does not make decisions for the team regarding data modeling, relationships, indexing, integrity, partitioning strategies, scalability, or API backward compatibility. Database comparison, diff, or changelog-generation commands can assist with discovering differences and drafting files, yet results must be reviewed and edited before becoming official migrations.

Never treat the current database state as the sole authoritative design if that state may contain manual edits or out-of-band drift. The reviewed changelog managed in source control is the reproducible change history the team intends to maintain.

### 4.3. Transactions and DDL Are Database-Dependent

Not every DBMS supports DDL rollback in the same way. Some DDL statements auto-commit, cannot run inside transactions, or exhibit different locking behavior. Consequently, a changeset containing multiple statements may end up partially applied if an error occurs mid-way, depending on the database and configuration.

Before bundling multiple changes into one changeset, verify the target database's transactional capabilities, blast radius, and recovery path if only part of the operation succeeds. For risky changes, break them into small, observable changesets that can be verified independently.

### 4.4. Rollback Does Not Mean Data Recovery

A schema rollback can return structure to a prior state, but it does not necessarily restore lost data. For example, if a changeset drops a column containing data, recreating the column cannot bring back deleted values without a backup. If a migration transforms data in a lossy way, an inverse statement may not exist.

Therefore, a rollback plan must state clearly which parts can be reversed, what backups or snapshots are required, and when a forward-fix must be used instead of rollback. For production, test backup restore procedures and real recovery times; simply having a rollback block in the changelog is not enough.

### 4.5. Large Migrations Can Cause Operational Impact

Adding indexes, changing column types, running bulk updates, or adding constraints can lock tables, spike I/O load, create long transactions, or slow down queries. Exact behavior depends on the database, data size, configuration, and how statements are written. Liquibase does not automatically turn a resource-intensive migration into a non-disruptive operation.

Evaluate the execution plan on realistic data, runtime duration, locks, disk usage, replication lag, and pause/resume capability. For large changes, consider phased migrations: add the new structure, backfill in batches, switch the application to the new structure, and only then remove the old structure.

### 4.6. State and Deployment Privileges Require Strict Governance

Liquibase can be blocked by a leftover lock after an incident or an abnormally terminated process. Never clear locks mechanically: first confirm no migration process is still running, inspect logs, and check database state. Release the lock only after understanding the cause and confirming it is safe to do so.

The migration account typically requires broader DDL privileges than the application's runtime account. Separate privileges where possible, store connection secrets in a secret manager or platform security mechanism, restrict who can execute production migrations, and record deployment outcomes. Contexts or labels are changeset selection filters, not security boundaries.

### 4.7. Organizational and Maintenance Overhead

Liquibase adds concepts, configuration, conventions, and testing steps to the development workflow. If a project has only one small database, infrequent changes, a single owner, and a well-controlled SQL workflow, setup overhead may outweigh immediate benefits. Conversely, as the number of environments, teams, or release frequency grows, the value of centralized history and repeatable deployments becomes much clearer.

## 5. Comparing Liquibase with Alternative Options

No single migration tool fits every project. Choose based on change complexity, team workflow, supported databases, audit requirements, and the level of control needed.

| Option | Best suited when | Strengths | Limitations to consider |
|---|---|---|---|
| Liquibase | You need structured changelogs, preconditions, contexts/labels, history, and multiple ways to describe migrations | Centralized change management, multi-format support, pipeline and multi-environment integration | More concepts and configuration; requires team conventions; rollback and compatibility still require testing |
| Flyway | You want a simple migration workflow, primarily writing versioned SQL | Easy-to-understand migration model, explicit SQL, suited for teams wanting direct statement control | Advanced features and handling environment differences depend on version, edition, and configuration |
| ORM auto-DDL | Local experimentation, temporary databases, or prototypes | Fast startup, tied directly to entity models | Hard to govern production history, data migrations, and differences across app versions; should not auto-update production schemas without review |
| Manual SQL scripts | Isolated one-off changes with a clear operator and control process | Transparent, direct, minimal tool dependency | Easy to lack centralized history; hard to guarantee order and uniform state without supporting processes |
| Database-native migration tools | Projects deeply reliant on features unique to one DBMS | Leverages native capabilities well, can support specialized operations | Reduces platform independence; may require switching tools when changing databases or scaling environments |

### 5.1. When to Choose Liquibase

Liquibase is a sound choice when one or more of the following matter:

- Multiple environments must receive the same change sequence and require tracking of applied state.
- Multiple teams or contributors author migrations concurrently and need a clear review history.
- Migrations include both schema and reference data, require preconditions, or need context/label filtering.
- You need multiple changelog formats or want to combine structured change types with custom SQL.
- You want validation, planned SQL generation, deployment, and result logging integrated into CI/CD.
- The system requires an auditable and reproducible database deployment workflow.

### 5.2. When Flyway or Simpler SQL Migrations May Fit Better

If the team mainly wants to write sequential SQL, the target database is relatively stable, and rich changelog abstractions are unnecessary, Flyway can be easier to adopt with fewer conventions. For very small systems, source-controlled SQL scripts with a single execution workflow can also meet the need.

This decision must account for the actual tool version and edition, supported databases, and operational requirements. Never choose based on a feature you heard about without verifying it is available in the version the team will use.

### 5.3. Never Hand Production Schema Management to an ORM Unchecked

An ORM handles object mapping and data querying; it does not replace a reviewed migration workflow. Automatic schema creation or update is handy in development, yet can trigger unexpected changes when the application starts in production. A generally safer option is letting a migration tool manage the schema while setting the ORM to validation mode or disabling DDL intervention in formal deployment environments.

## 6. How to Make a Tooling Decision

Use the following questions to narrow down the choice:

1. **Do you need per-database migration history tracking?** If yes, use a migration tool rather than relying on notes or manual execution.
2. **Does the team need preconditions, contexts/labels, multiple formats, or structured changelogs?** If yes, Liquibase deserves top evaluation.
3. **Are most changes custom SQL and does the team prefer a minimal workflow?** If yes, compare Flyway or a controlled SQL script process.
4. **Are there multiple DBMSs or multiple database versions?** Test migrations on each target and evaluate the cost of maintaining separate branches.
5. **Are there large data migrations or irreversible changes?** Design backfills, backups, forward-fixes, and operational plans before choosing how to organize changesets.
6. **Who executes migrations and when?** Choose CLI, CI/CD job, or Spring Boot integration based on privileges, system observability, orchestration capability, and release requirements.
7. **Does the team have the discipline to maintain conventions and testing?** A powerful tool delivers value only when used consistently.

A practical principle is choosing a solution with just enough control for the system's real risks. Avoid adding layers of configuration for hypothetical scenarios; equally, avoid manual scripts once the number of environments and deployers makes drift a recurring risk.

## 7. Integrating Liquibase with Spring Boot and CI/CD

### 7.1. In Spring Boot

Spring Boot can auto-configure Liquibase when the dependency and changelog are properly declared. The team must specify the changelog path, connection details, default schema, contexts or labels, and which environments are allowed to run migrations. Sensitive values must come from the environment's security configuration; never put passwords into source control.

If the application runs multiple replicas, understand which replica runs migrations on startup and how processes coordinate. Liquibase provides locking, yet the pipeline must still control ordering: migrations must complete before an application version depending on the new schema receives traffic. For systems with strict release requirements, running migrations in a separate job before deploying the application usually keeps logs, privileges, and responsibilities clearer.

In development environments, automatic migrations can be enabled to shorten feedback loops. In production, configuration must be chosen deliberately; never copy local settings straight to production without assessing database privileges, replica count, execution timing, and failure behavior.

### 7.2. In CI/CD

A migration pipeline can be structured into the following steps:

1. **Source check:** verify the changelog is valid, included files exist, and changeset conventions are followed.
2. **Preview changes:** generate planned SQL or an update report so reviewers understand the exact statements that will execute.
3. **Deploy to a disposable database:** apply migrations on a test database matching the target DBMS and version.
4. **Post-migration testing:** verify schema, constraints, migrated data, and application compatibility.
5. **Risk review:** check execution duration, locking, backups, rollback or forward-fix, and monitoring plan.
6. **Approve and deploy:** run with an appropriately privileged account, against the right environment, via a single coordinated process.
7. **Verify results:** inspect logs, changeset history, application health, and post-deployment database metrics.

Commands like `validate` or `updateSQL` aid verification and preview, yet do not replace dry runs on a real database or equivalent environment. A pipeline that passes syntax checks can still fail due to permissions, existing data, locks, version differences, or real workload.

## 8. Illustrative Example: A Changeset with Precondition and Rollback

The YAML example below creates the `customer` table if it does not already exist. This illustrates changeset structure; verify data types, auto-increment support, and syntax against your project's DBMS and Liquibase version.

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 20261119-001-create-customer
      author: platform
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

The precondition requires that the table does not yet exist. If the table already exists, the changeset halts so an operator can verify state. Dropping the table on rollback is safe only when losing all data in the table is acceptable; in production, evaluate backups and business impact before using it. The example also demonstrates that declaring a rollback does not mean rollback should always be chosen when an incident occurs.

If database-specific SQL migrations are needed, Liquibase-formatted SQL changesets can be used. Whether using YAML or SQL, the same principles apply: each change has a clear purpose, is reviewed, is tested on a suitable database, and stays immutable once applied.

## 9. Practical Rules for Using Liquibase Safely

- **Design small, meaningful changesets:** each changeset should represent a single change that can be reviewed, tested, and verified independently.
- **Do not edit deployed history:** create a new changeset to fix mistakes or extend prior changes; resolve checksum mismatches after investigating root causes.
- **Write preconditions for expected state:** choose failure handling intentionally; avoid using `MARK_RAN` to mask unclear state.
- **Declare rollbacks responsibly:** check both structure and data; for irreversible operations, document backup or forward-fix strategies.
- **Test on representative data:** especially for type changes, constraint additions, index creation, and bulk updates.
- **Decouple schema deployment from application dependencies:** use backward-compatible strategies so old and new application versions can coexist during transitions.
- **Manage contexts and labels consistently:** standardize naming and how pipelines pass values; never treat filters as access-control boundaries.
- **Enforce least-privilege database access:** the migration account holds needed privileges during deployment; runtime accounts should not hold full DDL privileges by default.
- **Monitor locks and history:** when a migration hangs, inspect active processes, logs, and database state before touching the lock table.
- **Rehearse recovery procedures:** test backups, restores, and forward-fixes in an appropriate environment; do not wait for a production outage to test them.

## 10. Checklist Before Adopting Liquibase in a Project

| Question | Required evidence |
|---|---|
| Are the database and version supported by Liquibase? | Confirmed database/version matrix and a sample migration succeeding |
| Are the root changelog and changeset conventions clear? | File layout, IDs, authors, include order, and review rules |
| Do migrations verify state before running? | Appropriate preconditions and defined failure behavior |
| How are checksum mismatches handled? | Investigation workflow, new-changeset fixes, and approved exceptions |
| Does rollback actually restore data? | Tested rollback, or documented backup/restore/forward-fix plan |
| Do migrations impact performance or lock tables? | Test results on realistic data and a deployment timing plan |
| Who runs migrations in production? | Clear pipeline/job, account, privileges, and responsible owner |
| Is the application compatible during the transition window? | Multi-step deployment plan and testing with relevant application versions |
| Can post-deployment state be verified? | Logs, verification queries, `DATABASECHANGELOG` state, and monitoring metrics |

Liquibase fits best when the database is a managed part of the software release lifecycle: changes are versioned, reviewed, tested, and tracked per environment. The tool brings better organization and observability, while outcomes still depend on migration quality, database knowledge, and team operational discipline.

Choose Liquibase when changelog management, preconditions, contexts/labels, and workflow integration deliver clear value for the system. Choose Flyway or leaner SQL migrations if the main need is sequential SQL execution and the team does not need those extra capabilities. Regardless of the tool chosen, production migrations must be verified on the target database, backed by an error-handling plan, and aligned with the application lifecycle.
