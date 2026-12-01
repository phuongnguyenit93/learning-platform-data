
# Separating the Migration Step from Application Startup When Appropriate

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, Liquibase manages schema and data changes through changelogs, changesets, preconditions, checksums, and deployment history. With Spring Boot, Liquibase can automatically run migrations when the application starts. This is convenient for small projects and simple environments, but in production systems with multiple replicas, large databases, approval workflows, or separate privilege requirements, migrations should generally run as **an independent deployment step** before starting or rolling out the new application version.

This lesson in the **CI/CD** chapter explains when to separate migrations from startup, how to design a dedicated migration job, how to coordinate the job with application deployment, Spring Boot configuration, ordering controls, privileges and secrets, readiness gates, failure handling, rollbacks, and post-deployment observability. The goal is to ensure the database reaches a compatible state before the new application serves traffic, while keeping one clear owner accountable for schema changes.

The lesson scope is defined by **SERVICE_NAME=DATABASE_SCHEMA_MIGRATION_LIQUIBASE**. Per **SERVICE_NAME_DESCRIBE**, the module covers managing schema and data changes using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration.

## 1. Why Not Always Run Migrations at Startup?

When a Spring Boot application boots, auto-configuration can instantiate the Liquibase bean and execute the changelog before the application context becomes ready. For a small service, single instance, and short migration, that deployment style is straightforward.

In larger systems, startup migrations can trigger problems:

- Multiple replicas boot concurrently and race to check or execute migrations.
- New application instances cannot become healthy until migrations complete.
- Long-running DDL or backfills stretch rollout duration, cause readiness probes to fail, or trigger pod restarts.
- The runtime account must hold broader DDL/DML privileges than request handling requires.
- SQL preview approval and database deployment become tightly coupled to application lifecycle events.
- A migration failure crashes application startup even when application code is bug-free.
- Scale-outs or restarts outside a release window can unexpectedly trigger migration checks.

Separating migrations into a dedicated job lets the pipeline **deliberately control timing, target, credentials, ordering, and completion criteria**. The application rolls out only after the database satisfies compatibility conditions.

However, job separation is not an absolute rule. A tiny, backward-compatible, thoroughly tested migration in a simple system can fit startup migration well. Base the decision on duration, risk, instance count, privileges, and operational requirements.

## 2. Two Deployment Models

| Criterion | Startup Migration | Standalone Migration Job |
|---|---|---|
| Execution timing | At application startup | Dedicated step in the release pipeline |
| Executing actor | One or more application instances | Designated job/runner |
| Database privileges | Runtime app may require migration privileges | Migration account separated from runtime account |
| SQL approval | Coupled to app rollout | Can be previewed and reviewed ahead of rollout |
| Startup latency | Includes migration runtime | App starts only after gate passes |
| Coordination | Liquibase lock coordinates processes sharing lock table | Pipeline coordinates jobs and single-writer ownership |
| Observability | Logs mixed into startup logs | Dedicated logs, status, and duration metrics |
| Best suited for | Small projects, fast migrations, few replicas | Production, multiple replicas, long migrations, or approval workflows |

Both models use Liquibase and DATABASECHANGELOG. The core difference is **who runs the migration, when it runs, and how the pipeline verifies outcomes**.

## 3. Release Lifecycle When Separating Migrations

A release can be structured in this sequence:

~~~text
Build application artifact
          |
          v
Package changelog + migration runtime
          |
          v
Validate changelog / verify target
          |
          v
Generate and review planned SQL
          |
          v
Migration job runs Liquibase update
          |
          v
Verify DATABASECHANGELOG + schema/data
          |
          v
Readiness gate PASS?
       /       \
     No         Yes
     |           |
     v           v
Halt release   Deploy/rollout application
                 |
                 v
           Health + smoke tests
                 |
                 v
           Observe and complete release
~~~

The migration job is a distinct step with its own status. If the job fails, the pipeline must not proceed to roll out an application version that depends on the new schema.

In multi-database systems, each target can receive its own migration job; the pipeline coordinates prerequisites and readiness according to dependencies. Never assume one successful job on database A proves database B was updated.

## 4. When Should Migrations Be Separated from Startup?

The following signals strongly favor a standalone migration job:

1. The application runs multiple replicas or uses auto-scaling.
2. Migrations can run significantly long, requiring maintenance windows or active monitoring.
3. DDL involves heavy locks, index builds, or large data backfills.
4. Production mandates approval before mutating the database.
5. The application runtime should not hold `CREATE`/`ALTER`/`DROP` privileges.
6. Multiple services or databases have dependencies and deployment ordering constraints.
7. Databases are governed by a DBA/platform team on a schedule separate from app rollouts.
8. Separate auditing is required for migrations, targets, operators, and release revisions.
9. Migrations must run ahead of deploying new app code while old app instances keep serving traffic.
10. You need to retry or recover migrations without restarting the application.

Conversely, startup migrations can fit test databases or small services with a single instance, brief migrations repeatable via Liquibase history, and no separate approval gate. Even then, understand privileges and locking behavior.

## 5. Do Not Confuse a Migration Job with Per-Pod Init Containers

In Kubernetes, a dedicated release **Job** runs a migration once before the Deployment rolls out. An **init container**, by contrast, runs inside the lifecycle of every individual Pod.

If every application Pod carries an init container executing Liquibase, scaling from 2 to 10 replicas triggers multiple init containers launching migrations concurrently. Liquibase locks serialize processes sharing the lock table, yet pods still block waiting and generate extra connections, logs, and retries. Scaling the application inadvertently spawns new migration processes.

A more controllable design:

- One dedicated Kubernetes Job with an explicit target and revision.
- Job finishes and post-checks pass.
- New application Deployment opens rollout.
- Application containers never self-run migrations when the pipeline owns migrations.

Init containers remain useful for per-pod preparation tasks, whereas shared-database migrations should generally not scale with replica counts.

## 6. Configuring Spring Boot for Startup Migrations

When choosing startup migrations, Spring Boot enables Liquibase via configuration:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-host:5432/customer_db
    username: customer_app
    password: \${CUSTOMER_DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

This example illustrates configuration structure; supply credentials from your environment's secret store and never commit real passwords to the repository.

At startup, Liquibase auto-configuration uses the selected datasource and configured changelog. Verify:

- Driver and DBMS versions are compatible.
- Master changelog and all included files exist inside the artifact.
- Default schema, history schema, and privileges to create history tables are accurate.
- Runtime account holds sufficient privileges for every changeset executed.
- No other migration runner competes on the same target.
- Startup/readiness timeouts accommodate expected migration runtime.

If an application defines multiple DataSources, do not assume Liquibase automatically migrates all databases in the right order. Explicitly configure datasources and changelogs per target, or move to dedicated migration jobs.

## 7. Disabling Auto-Run When the Pipeline Owns Migrations

When the pipeline executes Liquibase independently, the application runtime normally disables auto-run so replicas do not re-attempt migrations on boot.

In Spring Boot:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

Set this in the runtime profile for environments managed by a dedicated migration job. Confirm the profile and environment variables actually apply in live deployments; never disable it only in a local file while leaving production enabled.

Example configuration split:

~~~text
Migration job:
  Liquibase enabled
  Migration datasource/credentials
  Master changelog
  Run validate + update + post-check

Application runtime:
  Liquibase disabled
  Runtime datasource/credentials
  Zero DDL privileges unless explicitly required
~~~

If an application uses multiple deployment profiles or multiple DataSources, inspect any custom Liquibase beans or configs. Disabling the auto-configuration property does not necessarily disable a custom `SpringLiquibase` bean declared manually by the application.

## 8. Separating the Migration Account from the Runtime Account

This is a major advantage of a dedicated migration job.

The **migration account** typically needs privileges to:

- Create/update DATABASECHANGELOG and DATABASECHANGELOGLOCK.
- Create tables, columns, indexes, and constraints within managed schemas.
- Execute approved data migrations.
- Read metadata and evaluate preconditions.
- Create procedures, views, or sequences when required by the changelog.

The **runtime account** generally needs only privileges to:

- Perform business `SELECT`/`INSERT`/`UPDATE`/`DELETE`.
- Execute procedures or access objects used by the application.
- Hold zero `CREATE`/`ALTER`/`DROP` privileges unless specifically required.

Never use a single full-privilege DBA account for both the migration job and the application runtime. Separating privileges limits blast radius if runtime credentials leak or an application vulnerability is exploited.

Some DBMSs require extra grants for extensions, schemas, grants, or specialized objects. Test using the exact migration account against an equivalent database rather than relying on dev tests run as a DBA.

## 9. Using the Same Artifact to Prevent Revision Drift

The migration job and application deployment must bind to the exact same release revision. If the migration job runs changelogs from commit X while the application was built from commit Y, the schema may be incompatible with the deployed code.

Record:

- Git commit SHA.
- Application artifact/image digest.
- Liquibase changelog revision.
- Liquibase version and JDBC driver version.
- Target ID, DBMS/version, and schema.
- Release ID and migration outcome.

One option is bundling changelogs inside the application artifact and invoking the migration command from that exact image. Another is building a dedicated migration image from the same commit containing matching changelogs and compatible dependencies. Either way, the pipeline must verify both artifacts belong to the same release.

Never pull changelogs from a moving Git branch while a production deployment is in progress. Use an immutable, reviewed revision.

## 10. Pipeline Stages: Validate, Preview, Update, Verify

A typical pipeline:

| Stage | Goal | Exit Gate |
|---|---|---|
| Build | Build artifact and package changelog | Build succeeds; revision pinned |
| Validate | Verify changelog structure and resources | Zero parse/reference errors |
| Target check | Verify DB, schema, DBMS, and credentials | Target fingerprint matches |
| Status | Inspect pending changesets | Pending list matches expectations |
| SQL preview | Generate planned SQL | Reviewer approves DDL/DML |
| Update | Execute migration | Job completes cleanly |
| Post-check | Verify history, schema, and data | Invariants pass |
| Application rollout | Deploy compatible code | Migration gate PASS |
| Smoke/health | Confirm app operates cleanly | Readiness and tests PASS |

Common CLI commands:

~~~text
liquibase validate
liquibase status --verbose
liquibase update-sql
liquibase update
~~~

Command names, options, and invocations vary by Liquibase version or Maven/Gradle plugin. Use your project's pinned wrapper and configuration. `validate` does not prove SQL will succeed on the DBMS; `update-sql` does not execute migrations; neither replaces live data post-checks.

## 11. SQL Preview and Approval for Production

SQL previews let reviewers inspect planned changes before the job modifies the database:

- `CREATE`/`ALTER`/`DROP` TABLE or COLUMN.
- `CREATE`/`DROP` INDEX.
- `ADD`/`DROP` constraints.
- `UPDATE`/`DELETE`/`INSERT`.
- Custom SQL via `sql`/`sqlFile`.
- Variations driven by DBMS filters, contexts, and labels.

Reviewers should inspect `WHERE` scopes, destructive operations, lock duration, implicit-commit DDL, transactions, data volumes, and rollbacks.

A dedicated approval gate can look like:

~~~text
Generate update SQL
       |
       v
Store artifact + checksum
       |
       v
Human/automated review
       |
       v
Approval for target/environment
       |
       v
Run Liquibase update using same revision
~~~

SQL preview and execution SQL must share the exact same changelog, properties, DBMS, contexts/labels, and target. If the pipeline alters parameters between preview and `update`, reviewers may have approved a different changeset set.

Never send SQL previews containing sensitive data to public log systems or public artifact buckets.

## 12. Migration Jobs in CI/CD

A standalone migration job requires explicit inputs:

- Target ID or environment/database alias.
- Scoped connection profile and secrets.
- Master changelog.
- Release revision.
- Liquibase version and driver.
- Context, label, and DBMS filters if used.
- Timeouts, retry policy, and approval.
- Readiness and post-checks.

Pseudo-workflow:

~~~text
migration:
  image: application-release-image
  environment: production
  script:
    - verify-target
    - liquibase validate
    - liquibase status --verbose
    - liquibase update-sql
    - require-approval
    - liquibase update
    - verify-schema-and-data
  artifacts:
    - migration-log
    - update-sql-review
    - release-metadata
~~~

This is a logical flow, not copy-paste syntax for every CI platform. Translate \`script\`, \`artifacts\`, approval, and environment blocks into your CI/CD platform's exact syntax.

Crucially, application deployment **depends on the migration job outcome**. If the migration fails or post-checks fail, the pipeline must block rolling out code that requires the new schema.

## 13. Kubernetes Job: Running a Migration Once per Release

A Kubernetes Job can execute Liquibase from the built image:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: customer-db-migration-release-2026-11
spec:
  completions: 1
  parallelism: 1
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: liquibase
          image: registry.example.invalid/customer-service:release-2026-11
          command:
            - /app/bin/run-migration
          envFrom:
            - secretRef:
                name: customer-db-migration-secret
~~~

This configuration is illustrative. The image must contain the pinned Liquibase runtime, driver, changelog, and wrapper command. The secret must authorize the exact target. Also configure Job TTL, `activeDeadlineSeconds`, service account, network policies, resource limits, log retention, and platform cleanup.

The pipeline should wait for Job completion, gather logs, and run post-checks before rolling out the Deployment. Never spawn a new Job per pod; a release migration job needs a distinct identity under orchestration control.

## 14. Why Not Rely on Init Containers for Shared Migrations?

Init containers run once for each Pod before that Pod's application container starts. If every Pod runs Liquibase:

- Multiple processes inspect and attempt updates concurrently.
- Processes queue waiting on DATABASECHANGELOGLOCK.
- Pod startup latency absorbs migration runtime.
- Scale-out triggers new migration processes.
- Connection errors or lock waits can prevent Pods from ever becoming Ready.
- Pod restarts trigger extra migration checks outside release schedules.

Liquibase locks reduce the chance of two Liquibase processes writing history concurrently on the same lock table, yet they do not turn init containers into a release coordinator. Nor do they govern Flyway, manual SQL, or migrations targeting other databases.

When a database preparation step is required, run an independent Job/runner with a clear owner and make the Deployment depend on that Job's outcome.

## 15. Enforcing Single-Writer Control per Database

At any point in time, each database/schema with shared history should have one defined migration owner.

Potential migration sources include:

- CI/CD jobs.
- Spring Boot startup auto-run.
- Kubernetes Jobs.
- DBAs running the CLI.
- Maven/Gradle plugins.
- Separate administrative services.

If multiple sources exist, define which source holds authority during each release. DATABASECHANGELOGLOCK coordinates Liquibase processes sharing that lock table, but it does not replace an organizational single-writer policy.

A well-designed pipeline:

1. Serializes migration jobs per target database.
2. Blocks new jobs while a prior job is still running.
3. Verifies database and schema before acquiring locks.
4. Never auto-releases locks on job timeout without verifying the owner.
5. Inspects DATABASECHANGELOG and live schema after a job failure.
6. Retries only once live state is verified.

Never delete or edit DATABASECHANGELOGLOCK via raw SQL merely to unblock a pipeline. If a stale lock is suspected, verify processes/sessions and use supported Liquibase recovery procedures.

## 16. Readiness Gate Between Migration and Application Rollout

A successful migration job is necessary, yet not always sufficient. A readiness gate can verify:

- Database matches exact target and schema.
- Expected changesets are recorded in DATABASECHANGELOG.
- Tables, columns, indexes, and constraints exist with exact definitions.
- Backfills satisfy invariants and expected row counts.
- Reference data is populated.
- No other migration job is still running.
- The application version about to deploy can operate on the new schema.
- Related CDC/ETL pipelines or consumers are ready if applicable.

Example read-only check:

~~~sql
SELECT COUNT(*)
FROM customer
WHERE status IS NULL;
~~~

If the migration just backfilled `status` and the release mandates zero remaining NULLs, the gate can require `0`. Actual queries must fit schema, scale, and data policies; never log rows containing PII.

Do not rely solely on process exit codes. A changeset could trigger `MARK_RAN`, or SQL could succeed while matching zero rows; business postconditions confirm the intended result.

## 17. Expand–Migrate–Contract: Avoiding Simultaneous App and Schema Breakage

When application and database deploy in separate steps, preserve compatibility across the transition window.

**Expand:**

- Add new columns/tables in a backward-compatible state.
- Keep old fields and legacy logic intact.
- Avoid constraints that break currently running app instances.
- Deploy code able to read/write both structures when needed.

**Migrate:**

- Migrate data in batches or appropriate changesets.
- Verify invariants.
- Gradually shift traffic or read logic to the new structure.
- Monitor errors and performance.

**Contract:**

- Confirm zero legacy application instances remain.
- Stop reading/writing legacy structures.
- Drop old columns, tables, or indexes per plan.
- Contract only after evaluating rollback/restore and all dependencies.

Example release cadence:

~~~text
Release 1: database expand
Release 2: application supports old + new schema
Release 3: backfill and switch reads/writes
Release 4: database contract after stability window
~~~

Separating migrations from startup structures these phases cleanly, though it does not guarantee backward compatibility automatically. Changelogs and application code must still be designed together.

## 18. Failed Migrations: Block Rollout and Investigate Before Retrying

If a migration job fails:

1. Block rollout of application versions depending on the new schema.
2. Identify target, release revision, and failing changeset.
3. Inspect Liquibase logs, SQLState/vendor error codes, and connection state.
4. Inspect DATABASECHANGELOG and DATABASECHANGELOGLOCK.
5. Inspect live schema and data for partial modifications.
6. Confirm whether the DBMS rolls back DDL inside transactions.
7. Check for active sessions or sessions waiting on DBMS locks.
8. Decide between fixing configuration, granting privileges, forward-fixing, or rolling back.
9. Retry the exact same revision only after state is verified.
10. Run post-checks before reopening rollout.

Never assume a non-zero exit code means the database is untouched. DDL may auto-commit; `runInTransaction=false` changesets can leave partial effects; or connectivity may drop after SQL succeeded but before history was written.

Never delete DATABASECHANGELOG rows or run `clearCheckSums` to force a retry before knowing live state.

## 19. Application Rollback Does Not Always Require Database Rollback

A bug in the new application version does not automatically mandate an immediate schema rollback.

If the database was expanded backward-compatibly, you can:

- Halt rollout of the new application.
- Shift traffic back to the previous application version.
- Leave the expanded schema in place.
- Investigate the code defect.
- Fix the application and redeploy.

This is typically far less destructive than dropping newly added columns or tables, especially if the new app already wrote data into them.

Execute a database rollback only when scope is clear, rollback SQL is previewed, data preservation is verified, and a recovery plan exists. Liquibase rollback is not a backup; DDL rollbacks do not automatically restore lost values.

For irreversible migrations, prefer a forward fix or backup/PITR restoration per verified runbook.

## 20. Separating Privileges and Responsibilities Between Pipeline and Application

| Responsibility | Migration Job | Application Runtime |
|---|---|---|
| Read changelog | Yes | Not needed when auto-run disabled |
| DDL | Within approved scope | Usually no |
| Migration DML | Yes, when required | Normal business DML |
| DATABASECHANGELOG | Management privileges | No write access needed |
| Migration secrets | Yes | Not needed |
| Runtime datasource | Can use dedicated profile | Yes |
| Readiness/health | Post-migration gate | Application health |
| Release audit | Stores migration record | Stores application deployment record |

Separating privileges makes least privilege practical. When an application runtime truly needs elevated rights, justify and bound them explicitly—never make the migration account the default datasource for normal traffic.

## 21. Multiple Databases and Multiple DataSources

If an application owns multiple databases, launch one migration job per target or use an orchestrator invoking them sequentially per dependencies.

Example:

~~~text
customer-migration-job
          |
          v
customer-ready gate
          |
          v
order-migration-job
          |
          v
order-ready gate
          |
          v
application rollout
~~~

Each job has its own connection profile, master changelog, DATABASECHANGELOG, and DATABASECHANGELOGLOCK per target. A Liquibase lock on database A does not lock database B; the pipeline must orchestrate cross-database ordering.

In Spring Boot, multiple DataSources require explicit per-datasource Liquibase configuration if startup migrations are used. Never assume default auto-configuration handles all of them. For production, dedicated migration jobs typically separate targets, secrets, privileges, and failure domains far more cleanly.

## 22. Observability for Migration Jobs

A migration job requires dedicated logs and metrics, covering at minimum:

- Release ID, target ID, and environment.
- Commit SHA and artifact digest.
- Liquibase version, JDBC driver, and DBMS version.
- Master changelog and context/label/dbms filters.
- Start and end timestamps.
- Running changeset and outcome.
- Wait time on DATABASECHANGELOGLOCK.
- SQL execution duration or DBMS lock waits where observable.
- Error class and SQLState/vendor code.
- Post-check outcomes.
- Accountable job/person owner and approval record.

Never log passwords, tokens, full secret URIs, private keys, or sensitive data payloads. When archiving SQL previews, apply access controls and retention aligned with organizational schema-security policy.

Dashboards should distinguish states such as `PENDING`, `RUNNING`, `SUCCESS`, `FAILED`, `BLOCKED`, and `NEEDS_RECOVERY`. These are orchestration states, not Liquibase `EXECTYPE` values.

## 23. Common Errors When Separating Migrations from Startup

| Symptom | Possible Cause | Remediation |
|---|---|---|
| App starts while schema is outdated | Pipeline disabled auto-run but omitted migration job | Add dependency/gate between migration job and rollout |
| Migration job passes yet app fails on schema | Job used a different revision or target than app | Pin shared artifact/revision and verify target |
| Pods stall at startup | App still has Liquibase auto-run enabled or init container runs migrations | Inspect profiles, custom beans, and workload specs |
| Multiple jobs hit one database concurrently | Pipeline lacks serialization or multiple auto-run sources exist | Enforce single-writer and locking policies |
| Job cannot find changelog | Resource missing from image/JAR | Check classpath, working directory, and packaged artifact |
| Job fails to create history table | Wrong schema or missing privileges | Verify history schema and migration account grants |
| Runtime app holds broad DDL rights | Shared migration credentials | Separate datasources/accounts and restrict grants |
| SQL preview differs from executed SQL | Mismatched revision, properties, filters, or DBMS | Use identical artifact and config across both steps |
| Job times out yet DB partially changed | Auto-commit DDL or mid-flight disconnect | Inspect history and schema before retrying |
| Multi-DataSource Spring Boot migrates only one DB | Auto-configuration binds only one chosen datasource | Configure per target or use dedicated jobs |
| Rollback destroys newly written data | Destructive DDL rollback after app wrote data | Keep expanded schema, forward-fix, or restore |
| Pipeline proceeds despite failed post-check | Gate checks only exit code | Enforce schema/data postconditions and block rollout |

## 24. Hands-On Exercise: Migrating from Startup Migration to a Migration Job

Perform this exercise on a disposable database, never production.

### Step 1 — Start with Startup Migration

Create a Spring Boot application with the Liquibase dependency and master changelog. Enable:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:db/changelog/db.changelog-master.yaml
~~~

Run the app in a test environment, confirm changesets appear in DATABASECHANGELOG, and verify the schema matches design.

### Step 2 — Prepare a Dedicated Migration Job

Package the same changelog and driver into a dedicated runner/image or invoke the application artifact with a migration command. Supply migration credentials from test environment secrets.

Run `validate`, `status`, and `updateSQL` against the test target. Review SQL before executing.

### Step 3 — Run Migration Ahead of the Application

Execute Liquibase `update` from the job. Inspect DATABASECHANGELOG, schema, and data. Mark the job successful only after post-checks pass.

### Step 4 — Disable Auto-Run in the Application Runtime

Configure:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

Boot the application using runtime credentials without DDL privileges if your security model permits. Confirm the app connects and performs normal business operations.

### Step 5 — Verify the Readiness Gate

Define a post-check condition, such as confirming the new table/column exists and backfilled data satisfies invariants. Make application deployment depend on that gate. Deliberately fail the gate in the test environment to confirm application rollout stays blocked.

### Step 6 — Simulate a Failed Migration

Author a test changeset requiring a privilege the migration account lacks. Observe the pipeline halt rollout and log the target, changeset, and error. After adjusting grants, inspect schema/history before retrying.

### Step 7 — Compare Both Models

Compare startup duration, migration duration, privileges of both accounts, logs, approval workflow, and recovery behavior. Choose the model suited to your migration duration, replica count, and operational requirements.

## 25. Checklist for Designing a Dedicated Migration Job

- [ ] Decided between startup migration and migration job based on replica count, duration, and risk.
- [ ] Only one migration owner exists per database/schema at any time.
- [ ] Migration job and application share the exact reviewed release revision/artifact.
- [ ] Master changelog, includes, and `sqlFile` scripts exist inside the artifact.
- [ ] DBMS/version, target database, schema, and history location are verified.
- [ ] Migration credentials are separated from runtime credentials where appropriate.
- [ ] Secrets are supplied via secret manager, never committed or logged.
- [ ] Pipeline runs `validate`, `status`, and SQL preview prior to `update` per policy.
- [ ] Production enforces an approval gate for changes requiring sign-off.
- [ ] Application rollout depends on the migration job and post-checks.
- [ ] Spring Boot auto-run is disabled in the proper profile when a dedicated job owns migrations.
- [ ] Hibernate `ddl-auto` and SQL initialization cannot alter schema unexpectedly.
- [ ] Per-Pod init containers are not used to multiply migration processes.
- [ ] Timeouts and retries are separated across connection, Liquibase lock, DBMS lock, statement, and job layers.
- [ ] DATABASECHANGELOG and schema/data are verified post-migration.
- [ ] Partial failures follow a runbook; no blind retries or history deletion.
- [ ] Application rollback and database rollback are evaluated independently.
- [ ] Schema changes apply expand–migrate–contract when backward compatibility is required.
- [ ] Logs and metrics capture target, revision, changeset, and error correlation without exposing secrets or PII.
- [ ] Tested on a database clone with representative data and rehearsed migration failures.
- [ ] Release records, owners, approvals, and post-checks are archived.

**Key Takeaways:** Separate migrations from application startup whenever you need independent control over timing, privileges, approvals, duration, and deployment ordering. A dedicated migration job using the exact same changelog revision as the application—running ahead of rollout with single-writer coordination, SQL previews, and explicit post-checks—isolates failures and stops new code from booting against an unready schema. Startup migrations remain viable for small systems and short changes, yet in multi-replica production systems or complex migrations, a standalone job provides stronger coordination, auditability, and recoverability.
