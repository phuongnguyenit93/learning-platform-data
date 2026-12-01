# Choosing Between Startup Migrations and a Dedicated Deployment Job

## 1. Two Ways to Integrate Liquibase into the Application Lifecycle

Spring Boot can run Liquibase itself when initializing the application context. When the application starts up, the datasource and changelog configuration are used to inspect history, acquire the coordination lock, and apply any pending changesets before the application completes initialization. This is convenient for small services, development environments, and short, low-risk schema changes.

Another option is running Liquibase via a **dedicated migration job** in the deployment pipeline. CI/CD or an orchestration platform launches a job responsible for updating the database; only after the job succeeds and passes verification gates does the pipeline roll out the application version. This approach fits better when migrations take longer, require maintenance windows, require separate DDL privileges, or when the application runs multiple replicas.

There is no single choice that is always right for every system. Choose based on database size, DDL type, replica count, availability requirements, access privileges, and rollback strategy. What matters is explicitly defining **who owns running migrations, when they execute, and which schema states the application is permitted to serve traffic against**.

This lesson belongs to the **Spring Boot** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module teaches managing schema and data changes with Liquibase using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson helps design the boundary between the application startup lifecycle and the database deployment lifecycle.

After this lesson, readers can:

1. Explain how Spring Boot integrates Liquibase when the application context initializes.
2. Compare startup migrations with dedicated migration jobs in terms of availability, permissions, observability, and failure handling.
3. Configure datasources, changelogs, schemas, contexts, and parameters appropriately.
4. Avoid multiple replicas unnecessarily running migrations concurrently.
5. Design pipelines incorporating validate, preview, approval, update, and verify steps.
6. Coordinate migration ordering with rolling deployments, backward compatibility, and application rollbacks.

## 2. Where Does Liquibase Run in the Spring Boot Lifecycle?

When Spring Boot auto-configuration creates the Liquibase bean (typically <code>SpringLiquibase</code>) and it is enabled, Liquibase uses the configured datasource to run migrations during application context initialization. Bean initialization must finish before the application is considered ready under the normal startup flow.

Conceptual flow:

~~~text
JVM / Spring Boot startup
          |
          v
Read config and create DataSource
          |
          v
Initialize SpringLiquibase
          |
          v
Connect to database
          |
          v
Read DATABASECHANGELOG
          |
          v
Acquire DATABASECHANGELOGLOCK
          |
          v
Execute pending changesets
          |
          v
Record history / release lock
          |
          v
Complete application context
          |
          v
Application continues startup and serves traffic once ready
~~~

This is a conceptual diagram; exact ordering among beans depends on Spring Boot configuration and application dependencies. If Liquibase fails during initialization, the application context normally cannot complete initialization and startup fails. This can be the desired fail-fast behavior: preventing the application from running against an incompatible schema.

### 2.1. Minimal Configuration

Example in <code>application.yaml</code>:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://db-host:5432/orders
    username: orders_runtime
    password: ${ORDERS_DB_PASSWORD}
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
    default-schema: orders
    liquibase-schema: migration_control
    contexts: production
~~~

This example illustrates Spring Boot configuration; exact property names and behavior should be checked against your project's Spring Boot/Liquibase versions. Secrets should come from a secret manager or deployment environment rather than being written directly into the repository.

Common properties:

| Property | Role |
|---|---|
| <code>spring.liquibase.enabled</code> | Enable/disable Liquibase auto-configuration |
| <code>spring.liquibase.change-log</code> | Root changelog loaded at startup |
| <code>spring.liquibase.default-schema</code> | Default schema for objects when changes omit a schema |
| <code>spring.liquibase.liquibase-schema</code> | Schema storing Liquibase metadata when supported by DBMS/integration |
| <code>spring.liquibase.contexts</code> | Contexts selected during execution |
| <code>spring.liquibase.labels</code> | Label filter for changesets |
| <code>spring.liquibase.parameters</code> | Changelog parameters |
| <code>spring.liquibase.database-change-log-table</code> | History table name if supported by this version |
| <code>spring.liquibase.database-change-log-lock-table</code> | Lock table name if supported by this version |

Do not confuse <code>default-schema</code> with the schema holding the history table. One schema may hold application objects while Liquibase metadata resides in a separate administrative schema. Likewise, do not treat contexts as a history-isolation mechanism; `DATABASECHANGELOG` still tracks executed changesets by their identity.

### 2.2. Separating the Runtime User and Migration User

Applications usually only need read/write permissions on business data; Liquibase needs DDL privileges to create tables, columns, indexes, or constraints. Using one administrative account for both runtime and migrations widens the blast radius if the application is compromised or leaks credentials.

Two common setups:

- **Single datasource/user:** simple, though the application account may need broader DDL privileges than runtime truly requires.
- **Dedicated datasource for Liquibase:** the runtime user holds only business privileges; the migration user holds required DDL privileges. A dedicated Liquibase bean or properties can be configured to use the migration datasource.

If using a separate datasource, ensure Liquibase finishes before startup flows or beans relying on the new schema execute. Never configure a migration datasource while accidentally letting auto-configuration run an extra Liquibase instance on the runtime datasource.

## 3. Startup Migrations: Advantages and Limitations

### 3.1. Advantages

- Simple configuration: the application checks and updates the schema itself on launch.
- Easy to reproduce development or test environments: starting the app creates the needed schema.
- Changelog and application artifact travel together, reducing the risk of deploying code without its migrations.
- For small, backward-compatible migrations, no extra deployment job is needed.
- If a migration fails, the application usually fails startup, preventing requests from hitting an invalid schema.

### 3.2. Limitations

- Startup depends on database availability and migration duration; a slow database slows instance startup.
- Lock-heavy DDL or large backfills can prolong deployments and cause readiness failures.
- Multiple replicas may initialize Liquibase simultaneously; other instances must wait on `DATABASECHANGELOGLOCK`.
- The application account may require DDL privileges if sharing a datasource.
- Difficult to coordinate migrations needing approvals, maintenance windows, or manual intervention.
- A migration error can prevent all new replicas from starting while older replicas continue serving.

Startup migrations fit best when changes are short, predictable, require no special operational steps, and can execute safely during instance initialization.

### 3.3. Multiple Replicas Do Not Mean Every Replica Needs to Manage Migrations

Suppose Kubernetes creates 8 pods of the same service:

~~~text
Deployment
  ├── Pod 1 → Spring Boot → Liquibase
  ├── Pod 2 → Spring Boot → Liquibase
  ├── Pod 3 → Spring Boot → Liquibase
  ├── ...
  └── Pod 8 → Spring Boot → Liquibase
                    |
                    v
              Same database
~~~

Liquibase uses `DATABASECHANGELOGLOCK` to coordinate processes sharing the lock table. One process holds the lock and runs changesets; others wait, then read history and normally skip already-recorded changesets.

That does not make the multi-replica startup model free of cost:

- Every pod still opens connections, initializes Liquibase, and checks history.
- Pods waiting on the lock prolong startup and slow down rollouts.
- If a changeset fails, multiple pods can enter startup failure simultaneously.
- Liquibase locks do not coordinate DDL run by DBAs or external tools outside Liquibase.
- If a changeset runs outside a transaction or the DBMS performs implicit commits, physical state and history can diverge.

Never treat the lock table as a full leader-election or deployment orchestration mechanism. When migrations get complex, a dedicated job is usually easier to observe and coordinate.

## 4. Migrations via a Dedicated Deployment Job

In this model, the pipeline runs a process/job solely responsible for executing Liquibase. The application rolls out only after migrations satisfy checks.

~~~text
Build application + changelog artifact
              |
              v
Validate changelog / check config
              |
              v
Review SQL preview + approval
              |
              v
Run migration job with migration credentials
              |
              v
Verify schema, data, and DATABASECHANGELOG
              |
        +-----+-----+
        |           |
      PASS        FAIL
        |           |
        v           v
Roll out new    Halt release,
app version     investigate / fix
        |
        v
Readiness + smoke test
~~~

### 4.1. Advantages

- Establishes one clear migration owner instead of every replica running migrations.
- Grants dedicated migration credentials without giving DDL rights to the runtime user.
- Easy to enforce approvals, deployment windows, timeouts, and stop rules.
- Runs prior to app rollout, allowing independent DB state observation and error handling.
- Easy to organize migrations in batches or per database/tenant.
- Captures logs, SQL previews, and verification results as pipeline artifacts.

### 4.2. Additional Cost and Responsibilities

- Requires maintaining job definitions, datasources, secrets, artifacts, and execution permissions.
- Pipeline must ensure the migration job's changelog and the app image belong to the exact same release.
- If the migration succeeds while app rollout fails, the database is at the new state while old app versions keep running.
- With multiple databases, the pipeline must record per-target results and handle partial success.
- Must define who owns resuming or forward-fixing after a job failure.

A separate migration job does not automatically make migrations safe. It simply provides a cleaner coordination point; changeset quality, transactions, locking, and rollback design must still fit the DBMS.

## 5. Comparing the Two Options

| Criterion | Run at Spring Boot Startup | Dedicated Migration Job |
|---|---|---|
| Initial complexity | Low | Higher due to pipeline/job setup |
| Processes running Liquibase | Potentially equal to starting instance count | Typically one job per deployment unit |
| Execution timing | During application context initialization | Orchestrated by CI/CD/orchestrator order |
| DDL privileges | May need to be granted to app datasource | Migration user can be separated from runtime user |
| Approvals/maintenance windows | Harder to coordinate granularly | Easy to add gates and deployment schedules |
| Long migrations | Can prolong startup/readiness | Monitored independently prior to rollout |
| Multiple replicas | Instances may contend on the same lock | Avoids repeating startup migrations per replica |
| Failure | New pods may fail to start | Job fails, pipeline halts rollout |
| New DB with old app | Possible if startup migration runs on one new instance | Can proactively verify backward compatibility before rollout |
| Multi-tenant/multi-DB | Hard to orchestrate across many targets | Easy to track progress per tenant/database |
| Best fit | Small, simple changes; dev/test environments | Complex production, heavy DDL, multiple replicas, privilege separation |

## 6. Deciding Based on Migration Characteristics

Do not pick a model based solely on team size. Classify the migrations:

| Characteristic | Can Startup Fit? | Is a Dedicated Job Usually Better? |
|---|---|---|
| Adding a small table with no legacy data | Yes | Not required |
| Adding a nullable column, fast verified DDL | Possible | Possible, depending on release workflow |
| Adding constraints scanning large tables | Use caution | Usually better |
| Creating concurrent/online indexes | May be constrained by transactions and timeouts | Usually better |
| Batch-backfilling millions of rows | Should not be tied to startup | Yes; often uses a dedicated data job paired with Liquibase |
| Requires DBA approval or maintenance window | Difficult | Yes |
| Ordered migrations across multiple databases | Complex | Yes |
| Tenant migrations by batch/canary | Hard to control | Yes |
| Local/test environments creating fresh schemas | Great fit | Not necessary |

A dedicated job should not wrap one giant transaction simply because it runs outside startup either. Large backfills need checkpoints, batch limits, throttling, and resumability; Liquibase can manage schema expand/enforce steps while a specialized job moves data.

## 7. Organizing Changelogs for Both Startup and Dedicated Jobs

You do not necessarily need two separate changelogs. A single reviewed changelog can serve both execution modes if:

- The same changeset identities and contents do not arbitrarily shift between artifacts.
- Contexts/labels and parameters are pinned per environment.
- The same database uses the same Liquibase history as designed.
- DBMS-specific changesets have proper filters.
- Changesets unsuitable for startup are separated from the startup path under a managed plan so none are skipped.

### 7.1. Master Changelog

Example structure:

~~~yaml
databaseChangeLog:
  - include:
      file: db/changelog/changes/001-expand-orders.yaml
  - include:
      file: db/changelog/changes/002-create-order-index.yaml
  - include:
      file: db/changelog/changes/003-enforce-orders.yaml
~~~

The master changelog defines include ordering. In practice, paths must match packaged artifact layout and `relativeToChangelogFile` settings if used. Never arbitrarily alter file paths/`logicalFilePath` after changesets have run, as history identity may be affected.

### 7.2. Grouping by Context or Label

Contexts/labels can select groups of changesets, such as:

- A migration group safe for startup.
- An operational migration group requiring separate execution.
- A test or demo data group used only in appropriate environments.

However, filters do not decide who runs migrations. If startup skips changesets labeled for operations, the pipeline must run a dedicated job for that group; otherwise, the schema remains permanently incomplete.

Specifically, contexts/labels do not create separate history. A changeset recorded in `DATABASECHANGELOG` is treated as already executed by its identity; changing filters does not re-run it against the same history.

### 7.3. Do Not Edit Deployed Changesets When Moving from Startup to a Job

If a changeset previously ran at startup and future changes move to a migration job, do not edit the deployed changeset's content or identity to force a re-run. Design the new orchestration for new changesets or undeployed environments while inspecting history. Keeping released changelogs stable keeps checksums and `DATABASECHANGELOG` trustworthy.

## 8. Spring Boot Configuration for Each Model

### 8.1. Model A: Application Runs Liquibase Itself

Example:

~~~yaml
spring:
  liquibase:
    enabled: true
    change-log: classpath:/db/changelog/db.changelog-master.yaml
  datasource:
    url: jdbc:postgresql://db-host:5432/orders
    username: orders_migration
    password: ${ORDERS_DB_PASSWORD}
~~~

In this configuration, Liquibase typically uses the primary datasource via default auto-configuration. Check if the project defines multiple DataSources or custom beans. Verify which connection, default schema, and user the Liquibase bean actually uses.

You can use separate profiles to enable startup migrations in local/test and disable them in production when a dedicated job owns updates. However, profiles must be governed carefully; if production accidentally leaves auto-run enabled alongside the migration job, both paths will contend for the history lock and complicate troubleshooting.

### 8.2. Model B: Disable Auto-Run in App, Run via CLI/Job

In the production application:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

The deployment job uses the CLI or a separate runner with the exact same changelog and migration datasource:

~~~bash
liquibase --defaults-file=./config/orders-production.properties validate
liquibase --defaults-file=./config/orders-production.properties status --verbose
liquibase --defaults-file=./config/orders-production.properties update-sql
liquibase --defaults-file=./config/orders-production.properties update
~~~

This example uses modern CLI syntax; the SQL preview command may appear as <code>updateSQL</code> in some versions. Check <code>liquibase --help</code> for your project's version. Never pass passwords directly on the command line if they could show up in process lists or logs; use secure secrets/configs.

Only disable auto-run in the application when a dedicated job is definitively established as the schema updater. If both the job and the application disable Liquibase, migrations will never run.

### 8.3. Model C: Dedicated SpringLiquibase Bean

In applications with multiple datasources or needing separate migration credentials, you can declare an explicit Liquibase bean:

~~~java
@Bean
SpringLiquibase ordersLiquibase(
        @Qualifier("ordersMigrationDataSource") DataSource dataSource) {
    SpringLiquibase liquibase = new SpringLiquibase();
    liquibase.setDataSource(dataSource);
    liquibase.setChangeLog(
        "classpath:/db/changelog/db.changelog-master.yaml");
    liquibase.setDefaultSchema("orders");
    liquibase.setLiquibaseSchema("migration_control");
    return liquibase;
}
~~~

This illustrates the `SpringLiquibase` API; package imports, setters, and configuration details may vary by version. Ensure:

- The bean receives the right migration datasource via `@Qualifier`.
- No extra auto-configured Liquibase bean runs unexpectedly.
- Dependent beans initialize only after migrations finish.
- The runtime datasource does not accidentally receive DDL credentials.
- If multiple Liquibase beans exist, ordering across dependent databases is explicitly coordinated.

In many production systems, running a Liquibase bean inside the application context still ties migrations to startup. If the goal is decoupling from the app lifecycle, a separate process/job usually establishes clearer operational boundaries.

## 9. Coordinating Startup, Readiness, and Rolling Deployments

### 9.1. Readiness Does Not Replace a Migration Gate

A readiness probe only indicates the application can receive traffic according to health-check logic. It does not prove all databases were properly migrated if:

- The application has multiple datasources while the health check only inspects one.
- Migrations are separated yet the app rollout pipeline does not wait for the job to succeed.
- The application still starts up despite a database-dependent feature being unready.
- A changeset was filtered out by context/label without another pipeline step running it.

With a dedicated migration job, the pipeline gate must wait for job success and schema verification before rollout. With startup migrations, each instance reaches readiness only after initialization succeeds, while still accounting for older instances serving traffic against the updated schema.

### 9.2. Rolling Deployments and Backward Compatibility

During a rolling deployment, V1 and V2 of the application can run concurrently for a window of time. Consequently, pre-rollout migrations typically need **backward-compatible schema expansion**:

1. Add new columns/tables that V1 can safely ignore.
2. Deploy V2 capable of reading/writing the new structure while remaining compatible with old data.
3. Batch-backfill data and verify.
4. Enforce constraints once all writers conform to the new rules.
5. Drop old structures in a later release once no older instances or jobs depend on them.

If V2's startup migration drops an old column as soon as the first pod starts, remaining V1 pods may fail. Running a separate job before rollout causes the exact same outage if the job applies breaking DDL. What matters is **migration compatibility**, not just where it runs.

### 9.3. Avoid Running Migrations During Autoscaling

If startup migrations are enabled on every instance, load-driven scale-outs trigger extra Liquibase startups. Even though the lock table coordinates them, it creates unnecessary work and increases connection/lock pressure. For autoscaling production workloads, prefer an independent migration job or a mechanism guaranteeing a single migration runner.

## 10. Error Handling: Startup vs. Dedicated Job

### 10.1. Startup Migration Failure

When startup Liquibase fails:

1. Identify the root error: connection, permissions, precondition, SQL, checksum, lock timeout, or DBMS error.
2. Determine whether the application context completed; never assume a pod is ready.
3. Inspect `DATABASECHANGELOG` and physical objects in the database.
4. Determine whether DDL ran in a transaction, triggered implicit commit, or used `runInTransaction=false`.
5. With multiple replicas, check which process holds the lock and which instances are waiting.
6. Never delete `DATABASECHANGELOGLOCK` or edit `DATABASECHANGELOG` just to force pods to start.
7. Fix the root cause, test on a matching environment, and redeploy according to plan.

Never assume all changes rolled back cleanly when startup fails. DDL can leave partial state depending on the DBMS and transaction boundaries.

### 10.2. Migration Job Failure

A dedicated job isolates migration failures from application startup failures, though it does not automatically undo database changes. The pipeline must:

- Halt rollout of the new application if the migration gate fails.
- Keep the current application running if the intermediate schema remains compatible.
- Archive logs, SQL, changeset IDs, DBMS version, and connection target.
- Inspect which changesets recorded history and whether objects exist/are valid.
- Decide on retry, forward fix, rollback, or restore based on actual state.
- Support resumability when multiple tenants/databases succeeded partially.

### 10.3. Distinguishing Three States

| State | Meaning | Action |
|---|---|---|
| Job exit 0 | Process reported success | Still verify schema, data, history, and application contract |
| Job exit non-zero | Process reported failure | Investigate SQL, history, and objects; never rerun blindly |
| Job killed/timed out | Uncertain how far the last statement got | Read physical state and history before proceeding |

Never treat pod restarts or job reruns as proof of a clean database state.

## 11. Privileges and Security

### 11.1. Least Privilege

One structured approach:

| Principal | Expected Privileges |
|---|---|
| Runtime user | `SELECT`/`INSERT`/`UPDATE`/`DELETE` on required business objects |
| Migration user | Required DDL, metadata read access, and history/lock table updates |
| Read-only/analytics user | `SELECT` on permitted objects |
| DBA/break-glass | Controlled administrative privileges with separate auditing |

Do not grant superuser to the migration user if it only needs to create/alter objects within the application schema. Certain extension, tablespace, or special privilege operations may require a DBA; separate privileged provisioning from application migrations when appropriate.

### 11.2. Secrets and Environment Configuration

- Never commit passwords into <code>application.yaml</code>, changelogs, or Docker images.
- Never print credentials in CLI logs or SQL previews.
- Separate secrets per environment and per database.
- Restrict who can execute rollbacks or destructive changes.
- Audit who ran jobs, with which artifact, against which database, and when.
- Revoke or rotate migration credentials per security policy.

Dedicated jobs usually make credential separation cleaner, though startup migrations can also use separate datasources/beans if configured carefully.

## 12. Validating Changelogs Before Execution

Whether migrations run at startup or in a dedicated job, a verification process is still required:

1. **Validate:** changelog parses and passes Liquibase structural checks.
2. **Status:** determine which changesets are pending on the target database.
3. **SQL preview:** review expected SQL for the exact DBMS/version and parameters.
4. **Preconditions:** verify tables, columns, data, schemas, and DBMS.
5. **Test:** execute on a representative database with realistic data.
6. **Rollback review:** generate/review rollback SQL and confirm data recovery limits.
7. **Verify:** post-update, inspect objects, data, history, and application behavior.

Example CLI commands for reference:

~~~bash
liquibase --defaults-file=./config/staging.properties validate
liquibase --defaults-file=./config/staging.properties status --verbose
liquibase --defaults-file=./config/staging.properties update-sql
~~~

The SQL preview command name depends on version; use <code>updateSQL</code> if that is supported by your project's CLI. `validate` does not prove SQL will execute safely; `status` does not simulate locks; SQL previews do not replace testing on a real DBMS.

### 12.1. Pin Artifacts Between Preview and Update

Never review SQL from one commit and then run `update` using an image containing a different changelog. The pipeline should pin:

- Commit or release identifier.
- Digest of the image/artifact containing the changelog.
- Liquibase version and JDBC driver.
- DBMS/version and datasource target.
- Contexts, labels, and changelog parameters.
- SQL preview and approval record.

After approval, execute using that exact artifact and parameter set. If the changelog changes, re-review.

## 13. Backfills and Long Migrations: Do Not Turn Startup into a Batch Processor

A changeset like <code>UPDATE orders SET status_code = ...</code> can run for a long time on large tables. If executed at startup:

- New pods may remain unready for minutes or longer.
- Other pods may block waiting on the Liquibase lock.
- DDL/DML can generate heavy WAL/redo/binlog volume and replication lag.
- A timeout or restart can leave intermediate state hard to determine.

For large backfills, it is usually better to:

1. Use Liquibase to create compatible columns/structures.
2. Run a batched data job with checkpoints, throttling, and retries.
3. Reconcile row counts and mappings.
4. Use Liquibase to enforce constraints or indexes once data is ready.
5. Verify the application before contracting.

The backfill job does not have to be Liquibase CLI. It can be an application batch job or dedicated data tool, provided it has clear ownership, versioning, logging, resumability, and completion evidence.

Never put a multi-million-row loop inside a startup changeset just because you want everything to happen at once.

## 14. Multiple Datasources and Multiple Databases

A Spring Boot application may connect to multiple datasources. If each database requires independent migrations, each target needs its own changelog, credentials, history, and deployment status.

| Execution Approach | Notes |
|---|---|
| Multiple Liquibase beans in app | Must wire exact datasources, changelogs, schemas/history, and initialization order |
| One job per database | Easy to track per-database outcomes and respect dependencies |
| One job orchestrating multiple databases | Needs checkpoints, concurrency limits, and partial-failure handling |

Never assume multiple databases update atomically just because one application startup or one pipeline invokes multiple Liquibase instances. If database A succeeds and B fails, the system is in an intermediate state. The application must tolerate that state or the pipeline must have a recovery plan.

For schema-per-tenant setups, a job may iterate the same changelog across tenants, but must isolate history scopes appropriately. Sharing one `DATABASECHANGELOG` across independent tenants can cause a changeset to record once and skip subsequent tenants.

## 15. Application Rollback vs. Database Rollback

Rolling back an application image does not automatically roll back Liquibase. Likewise, rolling back Liquibase does not automatically redeploy an older image.

A safe release workflow prioritizes backward-compatible migrations:

- Run expand changesets before or during rollout.
- Ensure the old app still works on the new schema.
- Deploy the new app.
- Enforce constraints or contract only after all old versions are gone.

When an error occurs:

1. Determine whether the bug lies in code, schema, or data.
2. If the old app is compatible with the current schema, roll back the app and retain the expanded schema.
3. If a DB rollback is needed, determine which instances/writers must stop or switch beforehand.
4. Review rollback SQL, newly generated data, and recoverability.
5. Verify `DATABASECHANGELOG`, catalogs, data, and app behavior afterward.

Never treat Liquibase tags like database snapshots; rollback DDL does not restore values lost to dropped columns, deletes, or irreversible transformations. For irreversible data changes, a forward fix or controlled restore may be more appropriate.

## 16. Reference Deployment Models

### 16.1. Local and Test: Startup Migrations

Fits when databases are disposable, migrations are short, and the goal is minimizing environment setup friction.

Workflow:

1. Developer launches the application.
2. Spring Boot creates the datasource and Liquibase.
3. Liquibase creates/updates the schema.
4. Tests execute against the prepared schema.

When using ephemeral databases, keep Liquibase auto-run enabled so every fresh environment builds the right schema.

### 16.2. Production Single Service, Small Migrations

Startup migrations may be retained if:

- There are few replicas or startup is coordinated.
- DDL has been benchmarked and causes no prolonged locks.
- Runtime/migration permissions are acceptable or datasources are properly separated.
- Changes are backward-compatible.
- Startup failure monitoring and recovery procedures exist.

### 16.3. Production Multi-Replica: Dedicated Job

An easily governable workflow:

1. Build app artifact containing changelogs.
2. Run `validate`/status/SQL preview.
3. Approval.
4. Run migration job once per database/migration unit.
5. Verify schema and data.
6. Roll out application replicas.
7. Run smoke tests and monitor.

If the migration fails, the pipeline halts rollout; the existing application continues running if intermediate schemas remain compatible.

### 16.4. Multi-Tenant / Multi-Database

Use an orchestration job iterating a target list, where each target needs:

- Exact datasource/secrets.
- Proper history/lock scope.
- Independent checkpoints.
- Individual `validate`/`status`/`update`/`verify` results.
- Concurrency caps.
- Resume/forward-fix plans for partial failures.

Never mark an entire wave successful if any tenant or database failed to upgrade.

## 17. Common Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Enabling Liquibase on all replicas without startup review | Pods block on locks, slow rollouts | Use a migration job or explicitly govern startup strategy |
| Disabling auto-run without a replacement job | Schema never updates | Designate one migration owner and deployment gate |
| Job and app both run Liquibase uncoordinated | Two migration paths compete | Pick one owner or share history/locks under an explicit plan |
| Runtime user holds broad DDL privileges | Larger blast radius if app is compromised | Separate migration credentials |
| Job runs changelog from a different revision than app image | Schema and code mismatch | Pin artifact digests and changelog versions |
| Startup migration includes long backfill | Instances stay unready, sustained DB load | Split expand, batch backfill, and enforce |
| Treating lock table as a system-wide deployment lock | DBAs or external tools can still alter objects | Coordinate non-Liquibase DDL separately |
| Relying on readiness to confirm all DBs migrated | Secondary datasources or tenants may still be pending | Gate each target and verify history/objects |
| Rolling back app expecting schema to revert automatically | Old app may break on new schema | Design backward compatibility and separate rollbacks |
| Running `update-sql` then changing artifact before `update` | Reviewed SQL differs from executed SQL | Lock artifact and parameters |
| Using contexts to isolate history | Changesets still record into shared history | Separate history per migration unit if needed |
| Retrying immediately after job timeout | May collide with partially created objects | Inspect catalogs and `DATABASECHANGELOG` before retrying |
| Multiple datasources without `@Qualifier` | Liquibase may hit the wrong database | Bind beans explicitly to datasources |
| Disabling Liquibase in both app and pipeline | Nothing updates the schema | Verify migration ownership in release manifest |
| Contracting in the same initial release | Breaks rollback of old application | Defer contract until old dependencies are gone |

## 18. Hands-On Exercises

### Exercise A — Comparing Startup and Dedicated Job

Build a small Spring Boot app using PostgreSQL and Liquibase with a changeset creating a <code>customer</code> table.

1. Enable <code>spring.liquibase.enabled=true</code> and start the app.
2. Verify `DATABASECHANGELOG` records the changeset and the table exists.
3. Restart the app and confirm the changeset does not re-execute.
4. Disable auto-run and run the same changelog via CLI in a test environment.
5. Verify history has no duplicate changeset entries and the schema remains accurate.

Goal: understand that auto-run and CLI can share the same history, provided both point to the right datasource and changelog.

### Exercise B — Simulating Multiple Replicas

Launch two app processes against the same datasource in a test environment. Observe:

- Which process acquires `DATABASECHANGELOGLOCK`.
- How the other process behaves while the lock is held.
- History after both finish starting.
- What happens if a migration job is interrupted.

Do not run simulations by deleting lock tables or tampering directly with history. Use an isolated environment and inspect logs/catalogs.

### Exercise C — Migration Job Pipeline

Organize a pipeline:

1. Build an app image containing changelogs.
2. Run `validate` and SQL previews.
3. Run the migration job using dedicated credentials.
4. Roll out the app only when the job succeeds and verification passes.
5. Simulate a job failure; confirm the pipeline halts rollout.
6. Verify the old app remains compatible with the schema after expansion.

Goal: cleanly separate the migration gate from the application deployment gate.

### Exercise D — Long Migrations and Compatible Rollouts

Design a change adding a new column, batch-backfilling data, enforcing `NOT NULL`, and dropping the old column in a later release. Identify:

- Which steps can run at startup.
- Which steps need a dedicated job.
- Which application versions are compatible with each schema stage.
- Which metrics should trigger pausing the job.
- When rolling back the app, does the database also need rolling back?

Goal: base execution placement on migration characteristics and compatibility contracts rather than habit.

## 19. Model Selection Checklist

- [ ] Identified DBMS/version, table sizes, and DDL/DML types.
- [ ] Benchmarked runtime duration and locking behavior on representative data.
- [ ] Accounted for replica count and autoscaling behavior.
- [ ] Explicitly chose startup migration or dedicated job; no two uncoordinated owners exist.
- [ ] Runtime user and migration user have appropriate permissions.
- [ ] Datasources, changelogs, default schemas, history schemas, and parameters match each environment.
- [ ] Contexts/labels do not accidentally omit mandatory changesets.
- [ ] The exact previewed artifact is the artifact used for `update`.
- [ ] With a dedicated job, the pipeline rolls out the app only after migration and verification pass.
- [ ] With startup migrations, readiness/startup failures and multi-replica contention are tested.
- [ ] Migrations remain compatible with running application versions during rolling deployments.
- [ ] Large backfills use batching, checkpoints, throttling, and resumability.
- [ ] App rollback and DB rollback have separate procedures tested with new data.
- [ ] Verified catalogs, `DATABASECHANGELOG`, lock state, and functionality post-migration.
- [ ] Designated an owner for partial failures with forward-fix/restore plans.

## 20. Key Takeaways

Spring Boot startup migrations tie schema updates to the application context lifecycle. This is simple and works well for short, predictable changes, especially in local/test setups. Dedicated migration jobs decouple database changes from individual replica startups, making it easier to govern privileges, approvals, execution durations, and rollout ordering; in return, pipelines must manage artifacts, checkpoints, and partial-failure states.

Your choice should rest on **migration characteristics, replica count, locking impact, DDL privileges, availability requirements, and application compatibility**. Regardless of where it runs, Liquibase still requires stable changelogs, proper preconditions, consistent `DATABASECHANGELOG` history, and post-update verification. Production workflows are generally safer when expanding schemas first, running large backfills separately, validating before enforcing constraints, and contracting in a subsequent release. When failures occur, rolling back the application does not automatically roll back the database; choose a recovery path based on a tested app/schema/data compatibility matrix.
