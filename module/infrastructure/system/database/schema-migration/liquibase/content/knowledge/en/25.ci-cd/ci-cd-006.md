# Coordinating Migrations with Multi-Replica Application Deployments

In production environments, an application typically runs multiple replicas for fault tolerance and horizontal scaling. During a new release, multiple pods or instances may coexist: some running old code and others starting up new code, all sharing a single database schema. If every replica runs Liquibase at startup, migration processes can race to initialize the schema, wait on locks, and sharply increase application startup times. Worse, an incompatible schema change can break older replicas actively serving traffic mid-rollout.

A clear coordination workflow between **database migrations** and **application replica deployments** is essential. Liquibase provides locking to coordinate runners sharing a history scope, but that lock does not guarantee old and new application versions remain schema-compatible throughout a rolling deployment. The standard strategy is executing migrations via a single coordinated job per database/release, rolling out backward- and forward-compatible schema changes, and running destructive operations only after every legacy replica has been retired.

This lesson belongs to the **CI/CD** chapter of the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module. The module aims to teach schema and data change management using changelogs, changesets, preconditions, checksums, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson focuses on coordinating Liquibase alongside multiple application replicas in Kubernetes, container platforms, or similar deployment systems—covering release ordering, Liquibase locks, expand-contract, readiness, database privileges, and recovery from failed rollouts.

## 1. The Problem When Multiple Replicas Launch Liquibase Simultaneously

Suppose a Spring Boot service runs 8 replicas, all connecting to the same database with the same changelog. During a deployment, Kubernetes may spin up several new pods almost simultaneously. If every pod enables Liquibase auto-configuration, each instance initializes a Liquibase runner.

A typical sequence:

1. New pod A initializes its DataSource and starts Liquibase.
2. A acquires DATABASECHANGELOGLOCK and executes changesets.
3. New pods B, C, and D also initialize Liquibase.
4. The remaining runners see the lock held and either wait or fail depending on timeout/policy.
5. ApplicationContext initialization in waiting pods stalls; readiness stays false.
6. If the migration takes long, pods may exceed startup timeouts or get restarted by the orchestrator.
7. Once runner A finishes and releases the lock, other runners inspect history and find the changesets already recorded.

Liquibase locks prevent compliant runners sharing a lock scope from writing the same changeset simultaneously. However, letting every replica initiate migrations still creates extra connections, repeated startup overhead, wait delays, and noisy logs. If replicas ever carry different changelog versions or different lock-table configurations, the risk grows even higher.

~~~mermaid
sequenceDiagram
    participant A as New Pod A
    participant B as New Pod B
    participant C as New Pod C
    participant L as DATABASECHANGELOGLOCK
    participant DB as Database
    A->>L: Request lock
    L-->>A: Grant lock
    B->>L: Request lock
    L-->>B: Locked, must wait
    C->>L: Request lock
    L-->>C: Locked, must wait
    A->>DB: Execute changesets
    A->>L: Release lock
    L-->>B: May proceed
    B->>DB: Read history, see changesets ran
~~~

The diagram illustrates general behavior. Wait intervals, retries, and log output depend on Liquibase version, configuration, and orchestration. Keep in mind that the lock coordinates migration runners; it does not make running migrations inside every replica an optimal deployment design.

## 2. Distinguishing Three Coordination Layers

In multi-replica systems, three separate coordination layers exist:

| Layer | Responsibility | Common Mechanisms |
|---|---|---|
| Deployment coordination | Decide which release deploys first; prevent two pipelines from colliding | CI/CD concurrency group, deployment lock, release queue |
| Migration coordination | Prevent multiple Liquibase runners in the same scope from writing history concurrently | DATABASECHANGELOGLOCK |
| Traffic/replica coordination | Control which replicas receive traffic and when replacements occur | Rolling update, readiness, canary, blue-green |

Never expect one mechanism to cover all three. DATABASECHANGELOGLOCK does not lock deployment pipelines, does not prevent two distinct releases from racing to mutate the database in the wrong order, and does not guarantee old pods remain compatible with the new schema.

For example, release A and release B pipelines run concurrently. Liquibase locks may force one runner to wait, yet if B acquires the lock first, B's changesets execute before A's. If the two artifacts were not built to run in that order, results break even though locking worked properly. Database-scoped deployment coordination in CI/CD is still required.

## 3. Recommended Pattern: One Migration Job per Database and Release

Instead of letting each application replica run migrations, carve out a dedicated pipeline step:

1. Build an immutable changelog artifact.
2. Run validation and preflight checks.
3. Launch a migration Job against the exact target database.
4. Wait for Job completion and inspect outcomes.
5. Verify schema, data, and DATABASECHANGELOG.
6. Only once the migration passes, roll out application replicas.
7. Run application pods with runtime privileges, performing no DDL themselves.

~~~mermaid
flowchart TD
    A["Build app + changelog artifact"] --> B["CI preflight / validate / update-sql"]
    B --> C["Migration Job: single target DB"]
    C --> D{"Migration and post-check PASS?"}
    D -- "No" --> E["Halt rollout, investigate"]
    D -- "Yes" --> F["Rolling deploy application replicas"]
    F --> G["Readiness / smoke test"]
    G --> H{"Application stable?"}
    H -- "No" --> I["Rollback application or forward-fix"]
    H -- "Yes" --> J["Monitor release"]
~~~

The migration job is an independent deployment unit with dedicated logs, exit codes, timeouts, retry policy, and database privileges. When serving multiple tenants or multiple physical targets, run one job per target or an orchestration job tracking per-target status separately.

Benefits:

- Migrations execute once per release/target.
- Application replicas do not stall waiting on migrations at startup.
- Elevated DDL privileges can be isolated to the job.
- SQL can be reviewed prior to execution.
- Pipelines halt before application rollout if the migration fails.
- Migration logs and outcomes stay separate from per-pod startup logs.

This model fits most multi-replica production systems. It does not eliminate the need for Liquibase locks: locks still guard against accidental duplicate jobs, retries, or stray runners hitting the same target.

## 4. When Is Letting Spring Boot Run Liquibase at Startup Acceptable?

Small applications or simple setups sometimes let Spring Boot run Liquibase during ApplicationContext startup. This is acceptable when:

- Only a single instance starts during the migration phase.
- Every replica uses the exact same changelog and database/history/lock configuration.
- Migrations are brief with appropriate timeouts.
- Schema changes remain compatible with the active application version.
- Readiness and startup probes are tuned so valid migrations are not mistaken for hung apps.
- Runbooks cover stuck locks and migration failures.

As replica counts grow, migrations lengthen, or stricter privilege separation is needed, transition to a standalone migration job. With a dedicated job, disable Liquibase auto-run in the runtime profile:

~~~yaml
spring:
  liquibase:
    enabled: false
~~~

This snippet illustrates runtime profile configuration. The migration job must independently invoke the right changelog and target; never disable auto-run and forget the pipeline migration step.

You can use a dedicated Spring profile or a standalone migration image/entrypoint. Either way, ensure the job and application share the exact approved release artifact or changelog version.

## 5. What Does DATABASECHANGELOGLOCK Protect?

Liquibase uses DATABASECHANGELOGLOCK to coordinate migration processes within the same lock scope. While one runner holds the lock, another runner using that same lock table will not execute `update` concurrently within that scope.

Conditions for this protection to hold:

- Runners connect to the exact same database or intended lock store.
- Runners use the exact same metadata schema and lock table name.
- No runner intentionally bypasses the lock mechanism.
- Read/write grants on the lock table function properly.
- Locks are acquired and released cleanly across the execution lifecycle.

If replicas accidentally point to separate metadata schemas or lock table names, they stop coordinating through a shared lock. Conversely, if independent databases improperly share history/lock tables, one target's history can corrupt another's.

### 5.1. Inspecting Lock State Before and After Migrations

Query lock state in the database (adjusting schema per configuration):

~~~sql
SELECT id, locked, lockgranted, lockedby
FROM databasechangeloglock;
~~~

Before starting a migration, confirm no stale process holds the lock unexpectedly. After completion, verify the lock was released.

Never run raw SQL to set `LOCKED=false` just because a pod is waiting. First identify which runner holds the lock, whether that process/pod is still alive, whether the DBMS session is running DDL/DML, and whether database state is safe. Clearing a lock while a migration is actively running lets a second runner start and collide.

### 5.2. Locks Do Not Replace Deployment Locks

Liquibase locks protect runners sharing one lock table. They do not guarantee release A runs before release B. CI/CD needs concurrency groups or per-database/target queuing to prevent two releases from racing with different artifacts.

## 6. Schema Compatibility During Rolling Deployments

During a rolling deployment, old and new application versions run concurrently. Therefore, the schema must support both versions throughout the transition window.

Suppose the old version reads `customer.full_name`, while the new version splits it into `first_name` and `last_name`. Dropping `full_name` before rollout immediately breaks live legacy pods on their next query.

The **expand-contract** strategy solves this by splitting changes across multiple releases:

- Expand: add new structures while keeping old structures intact.
- Migrate: gradually shift data and application reads/writes to the new structures.
- Contract: drop old structures once zero consumers remain.

~~~mermaid
flowchart LR
    A["Release 1<br/>Expand schema"] --> B["Release 2<br/>Dual read/write + backfill"]
    B --> C["Release 3<br/>Use new schema"]
    C --> D["Release 4<br/>Contract old schema"]
~~~

Every phase must remain compatible with all application versions that may be running. Never bundle adding a column, changing code, dropping the old column, and deploying all at once if rolling deployment creates an overlap window where both versions query the database.

## 7. Expand-Contract Example for Renaming a Column

Suppose table `customer` has column `email`, and the new version wants `email_address`.

### Release A — Expand

Add the new nullable column while keeping the old column:

~~~yaml
databaseChangeLog:
  - changeSet:
      id: 100-add-email-address
      author: database-team
      changes:
        - addColumn:
            tableName: customer
            columns:
              - column:
                  name: email_address
                  type: VARCHAR(255)
                  constraints:
                    nullable: true
~~~

Older application instances continue reading/writing `email`. The schema now has `email_address`, not yet required.

### Release B — Dual Write and Backfill

Deploy an application version that writes to both `email` and `email_address` during transition. Backfill legacy rows into the new column in resumable batches.

~~~sql
UPDATE customer
SET email_address = email
WHERE email_address IS NULL
  AND email IS NOT NULL;
~~~

On large tables, avoid a single massive UPDATE that triggers excessive locks, long transactions, or WAL spikes. Batch by primary key ranges, monitor load, and verify remaining unmigrated rows.

### Release C — Switch Reads to the New Column

After backfill completes and data is verified, deploy the application reading `email_address`. You may retain dual writes briefly to preserve safe application rollback to the prior version.

### Release D — Contract

Once confirmed that no replicas, workers, batch jobs, or consumers still touch `email`, author a new changeset to stop relying on and drop the old column in a separate release.

Never edit previously deployed changesets to alter behavior retroactively. Each phase is a new changeset/release, fully auditable and traceable in DATABASECHANGELOG.

## 8. Deployment Order: Migration First, Application Second

For backward-compatible migrations, the standard sequence is:

1. Verify target database and artifact.
2. Run `validate`, `status`, and `update-sql`.
3. Execute the expand migration.
4. Run post-checks on schema, data, and history.
5. Start rolling deployment of the new application.
6. Wait for readiness and smoke tests.
7. Monitor application and database error rates.
8. Run contract only in a later release after legacy versions are gone.

Why run the expand migration first? The new version may query new columns/tables immediately on startup. Deploying the application before the schema exists lets pods boot only to fail on the first query touching missing structures.

However, migrating first is safe only when the new schema remains compatible with running older pods. That is the core requirement of rolling deployments. If a change is inherently incompatible, schedule a traffic-paused maintenance cutover or a multi-phase transition plan.

## 9. Configuring a Kubernetes Job for Migrations

You can define a dedicated Kubernetes Job to run Liquibase. Illustrative pseudomanifest:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-db-migration-release-2026-11
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: liquibase
          image: registry.example/orders-service:2026.11
          command:
            - java
            - -jar
            - app.jar
            - --spring.profiles.active=migration
          env:
            - name: DB_URL
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: url
            - name: DB_USERNAME
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: migration-username
            - name: DB_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: migration-password
~~~

This manifest is illustrative, not a drop-in configuration. The application needs a `migration` profile, dedicated entrypoint, or Liquibase runner that executes migrations and exits cleanly. Environment variables must bind properly to your Spring Boot or CLI settings. Never let a migration container start a web server and stay running indefinitely when the Job should only migrate and exit.

Attributes to tune:

- `backoffLimit`: retry count on Job failure.
- `activeDeadlineSeconds`: overall Job runtime limit.
- `restartPolicy`: typically `Never` for controlled migration jobs.
- `image`: pinned to the reviewed artifact/release.
- `secretKeyRef`: pulls connection credentials from the secret store.
- `serviceAccount`: grants only necessary Kubernetes permissions.
- `resources`: appropriate CPU/memory requests and limits.
- `ttlSecondsAfterFinished`: cleans up Jobs after logs and outcomes are collected.

If automatic Job retries are enabled, verify whether earlier changesets could partially commit. Never set high or unbounded `backoffLimit` values for non-idempotent migrations.

## 10. CI/CD Pipeline with a Gate Between Migration and Rollout

A pipeline can be structured as:

~~~yaml
stages:
  - validate
  - migrate
  - verify
  - deploy
  - smoke-test

validate:
  script:
    - liquibase validate
    - liquibase status --verbose
    - liquibase update-sql

migrate:
  needs: [validate]
  script:
    - liquibase update

verify:
  needs: [migrate]
  script:
    - ./verify-schema-and-data.sh

deploy:
  needs: [verify]
  script:
    - kubectl rollout restart deployment/orders-api

smoke-test:
  needs: [deploy]
  script:
    - ./smoke-test.sh
~~~

This is a pseudopipeline; exact `needs`/`stages` syntax depends on your CI provider. The critical design point is that deployment depends strictly on migration and post-check success.

Never validate one artifact and `update` with another. All steps must share the same changelog version, Liquibase version, filters, and target. Archive SQL previews, logs, artifact digests, and verification results as release evidence.

### 10.1. Serializing Pipelines per Database

Configure concurrency groups per target database, such as `orders-production`. While one pipeline migrates that target, another release must wait or be rejected per policy.

Do not force unrelated independent databases into one global concurrency group unnecessarily; that hurts throughput. Conversely, do not lock solely by application name if multiple applications modify a shared database.

## 11. Compatibility Between Old and New Application Versions

Before rolling out, build a compatibility matrix:

| Schema | Old App | New App |
|---|---|---|
| Old schema | Works | May fail |
| Expanded schema | Must keep working | Works |
| Contracted schema | No longer supported | Works |

The goal is for the expanded schema to support both old and new apps during transition. Apply the contracted schema only after old app instances are gone and all other consumers have migrated.

Check not only HTTP application replicas, but also:

- Background workers.
- Scheduled jobs.
- Queue consumers.
- Batch ETL jobs.
- Reporting services.
- Administrative scripts.
- Older application versions that might be restored during rollback.

A column unused by web pods may still be queried by an old batch job. Contracting solely because "new pods are Ready" is unsafe; account for every consumer.

## 12. Readiness, Liveness, and Startup Probes

When migrations run during application startup, ApplicationContext initialization stays incomplete until Liquibase finishes. In that setup:

- Readiness probes must withhold traffic until the application is genuinely ready.
- Startup probes need sufficient headroom for legitimate startup duration, especially if migrations run at startup.
- Liveness probes must not kill a process while a valid migration is actively progressing.
- Readiness checks do not replace database post-checks or smoke tests.

With a dedicated migration job, application pods deploy only after the job succeeds. Startup probes then avoid long migration waits per pod, while readiness probes still confirm the app connects and operates cleanly against the new schema.

Never raise timeouts arbitrarily to hide blocked migrations. Monitor elapsed time, logs, DATABASECHANGELOGLOCK, and DBMS sessions to distinguish slow valid startups from deadlocked processes.

## 13. Preventing Two Releases from Racing on the Same Database

Liquibase locks prevent runners sharing a lock table from updating simultaneously, yet they do not enforce business ordering between two distinct releases.

Example:

- Release A adds column `status_v2`.
- Release B drops the legacy `status` column.
- B runs ahead of A because pipelines launched concurrently.
- Liquibase locks serialize the two runs, yet B still executes out of order.

CI/CD needs database-level serialization using:

- CI concurrency groups.
- Deployment environment locks.
- Release queues.
- A single migration controller.
- Policies permitting only one pipeline to hold deployment authority per database at a time.

This control must cover every application sharing ownership of the database, not just one repository. When multiple teams modify a schema, establish release coordination and changeset ownership rules.

## 14. Database Privileges: Separating Migration Role and Application Role

Application replicas generally need only business data read/write privileges. Migration jobs need DDL privileges plus read/write access for metadata and Liquibase history/lock tables.

Separate accounts:

| Account | Privileges |
|---|---|
| `migration user` | Required DDL/DML for changesets plus DATABASECHANGELOG and LOCK writes |
| `application user` | Minimal runtime privileges: business SELECT/INSERT/UPDATE/DELETE |
| `monitoring user` | Read access to metrics/sessions/catalogs as needed, zero DDL |

With a standalone migration job, DDL credentials can be scoped to deployment execution and restricted otherwise. Never inject migration passwords into every application pod when the runtime app needs no DDL authority.

Privilege separation limits blast radius if an application replica is compromised or misconfigured. Still, test that the migration role holds sufficient authority to create objects in the target schema and assign ownership/grants per DBMS standards.

## 15. Multi-Database or Multi-Tenant Migrations

If an application spans multiple databases, treat each database as a distinct migration unit. The pipeline must track:

- Target ID and database identity.
- Changelog artifact.
- Application schema and tracking schema.
- DATABASECHANGELOG and DATABASECHANGELOGLOCK.
- Migration status and post-check outcomes.
- Rollout ordering when databases depend on one another.

Never assume a Job updating database A implies database B was updated. Track state per target. Roll out service replicas only after their corresponding databases reach the desired state.

For schema-per-tenant within a single database, explicitly design how history and locks are partitioned per tenant. A single shared DATABASECHANGELOG cannot track whether a given changeset ran inside each individual tenant schema. Align tracking tables to the unit of migration and test thoroughly before rollout.

## 16. Canary and Blue-Green Deployments

Canary deployments roll out a small percentage of new replicas first, monitor error rates, and gradually shift load. Blue-green maintains two fleets and switches traffic between them.

Both patterns require schema compatibility:

- Expand the schema before activating the new fleet.
- Both old and new versions operate concurrently against the expanded schema.
- Canary pods must never run migrations on pod startup.
- Blue and green share the same database; schema cannot roll back the same way traffic flips.
- Contract runs only after zero traffic or background consumers depend on the old schema.

Blue-green illustration:

~~~text
                 Database: expanded schema
                         |
          +--------------+--------------+
          |                             |
     Blue replicas                 Green replicas
        app v1                        app v2
          |                             |
          +--------- same DB -----------+

    Shift traffic after Green passes smoke tests.
    Keep Blue warm long enough for application rollback if needed.
    Contract old schema in a later release.
~~~

If traffic shifts back to Blue, Blue must remain compatible with the expanded schema. If the migration dropped a column Blue queries, flipping traffic back will not save the application.

## 17. Handling Failed Migration Jobs

If the migration job fails, halt the new application rollout immediately. First:

1. Capture logs, exit code, release ID, and target.
2. Identify the last completed changeset.
3. Inspect DATABASECHANGELOG.
4. Inspect DATABASECHANGELOGLOCK and the lock holder process.
5. Inspect live schema and data for partial changes.
6. Check whether the DBMS treats those DDL operations transactionally.
7. Diagnose root cause: permissions, data, SQL, timeouts, locks, or resources.
8. Decide between fixing and retrying, forward-fixing, or restoring per plan.
9. Run post-checks before reopening the deployment gate.

Never manually delete history or clear locks via SQL just to force a Job green. If DDL committed before history was written, retrying hits "object already exists." Reconcile state using a verified runbook.

If the expand migration succeeded yet the application rollout failed, you can normally leave the expanded schema in place and roll the application back to the prior compatible version. Immediate schema rollback is unnecessary because expand was built to support both versions.

## 18. Application Rollback vs. Database Rollback

These two actions carry distinct scopes and risks:

- **Application rollback:** shifts traffic back to the prior image/version.
- **Database rollback:** executes changeset rollbacks or restores the database.
- **Forward-fix:** releases a new changeset to remediate current state.

With expand-contract, application rollback is usually far safer than schema rollback. New columns or indexes can sit harmlessly alongside the old app. Conversely, DROP COLUMN can destroy data and break the old app if you roll the application back.

Before releasing, test that the expanded schema supports the old application. Contract migrations belong in a subsequent release after an observation window. Once contract runs, rolling back to the old application may no longer be safe.

Never treat `rollback-count` as a magic undo button for an entire release. Inspect rollback SQL, post-deploy data writes, dependencies, and DBMS transactional behavior.

## 19. Running Preflight and Post-Checks Against the Same Target

Before migration:

~~~bash
liquibase validate
liquibase status --verbose
liquibase update-sql
~~~

All commands must use the exact changelog, Liquibase version, contexts/labels, DBMS filters, and JDBC URL. After migration:

- Reconcile expected changesets in DATABASECHANGELOG.
- Confirm DATABASECHANGELOGLOCK was released.
- Verify tables, columns, indexes, and constraints.
- Verify data migrations and business invariants.
- Verify the old application still runs cleanly on the expanded schema.
- Verify the new application works with the new schema.
- Archive results alongside the release artifact.

Post-checks go beyond checking that `status` shows zero pending changesets. `status` reflects recorded history; it does not prove live data or schema are completely valid.

## 20. Pre-Release Testing with Multiple Replicas

In test/staging environments, simulate:

- Multiple pods starting concurrently if the app still auto-runs Liquibase.
- A dedicated migration job finishing before multiple app replicas boot.
- Two release pipelines targeting the same database.
- Long-running migrations and readiness/startup timeouts.
- Old and new app versions running simultaneously against the expanded schema.
- Application rollback after a successful expand migration.
- Migration failure caused by permissions or bad data.
- Job retries after failure and partial state.
- Contract migration running only after old replicas and background consumers stop.

These tests uncover orchestration issues that changelog unit tests miss. Use the real DBMS or Testcontainers for syntax- and transaction-dependent changes.

## 21. Monitoring Rollouts and Migrations

A release dashboard or report should track:

| Component | Signal |
|---|---|
| Migration Job | Pending / Running / Completed / Failed |
| Database target | DB identity, schema, release |
| Liquibase | Latest changeset, pending count, lock state |
| Application rollout | Desired / updated / available replicas |
| Readiness | Which replicas are ready |
| Error rate | Request error rate by version |
| DBMS | Lock waits, query duration, connection count |
| Compatibility | Are old and new apps healthy on the current schema? |

Tag logs with release ID and image version. Never include passwords or credential-bearing connection strings in metrics. If a new pod crashloops, distinguish Liquibase startup failure, datasource errors, schema mismatch, and application bugs.

## 22. Common Anti-Patterns

| Anti-Pattern | Consequence | Better Approach |
|---|---|---|
| Every replica runs long migrations | Runners contend on locks, slow startup | Single coordinated migration Job |
| Using DB lock as a deployment queue | Releases can still run out of order | CI/CD serialization per database |
| Immediate DROP/rename during rolling deploy | Old replicas break mid-rollout | Expand-contract |
| Disabling Liquibase in app but omitting migration job | New app boots against stale schema | Mandatory pre-deploy migration gate |
| Injecting migration credentials into every pod | Unnecessary blast radius for DDL privileges | Separate migration and application roles |
| Infinite Job retries | Unsafe repeats, masks partial failures | Bounded retries with history/schema checks |
| Releasing lock while runner is still active | Concurrent runners corrupt state | Verify lock holder stopped before intervening |
| Contracting immediately after canary | Old replicas or workers still read dropped columns | Wait until every consumer migrates |
| Two pipelines running simultaneously | Different artifacts race against the database | Concurrency groups / release queues |
| Checking only pod Ready status | Does not verify data/schema integrity | DB post-checks and smoke tests |

## 23. Runbook for a Multi-Replica Release

A practical execution sequence:

**Pre-Release**

1. Select immutable changelog artifact and Liquibase version.
2. Confirm target database and migration owner.
3. Verify no other pipeline holds the deployment lock.
4. Run `validate`, `status`, and `update-sql`.
5. Review destructive changes, lock impact, and estimated runtime.
6. Confirm the expanded schema supports both old and new apps.

**Migration**

7. Launch one migration Job.
8. Monitor logs, DATABASECHANGELOG, and DATABASECHANGELOGLOCK.
9. If the Job fails, halt rollout and investigate partial changes.
10. Run schema/data/history post-checks.

**Application Rollout**

11. Open the gate for rolling/canary/blue-green deployment.
12. Monitor readiness, error rates, and database load.
13. Confirm both old and new versions operate cleanly during transition.
14. Preserve application rollback capability while the schema remains compatible.

**Contract**

15. Confirm zero replicas, workers, batch jobs, or consumers still use old schema structures.
16. Release a dedicated contract changeset.
17. Run the migration and post-checks.
18. Update runbooks and release records.

Never combine contract into the expand deployment when multi-replica rollout creates a compatibility overlap window.

## 24. Hands-On Exercise: Coordinating Migrations with Three Replicas

Use a Spring Boot app, a lab database, and a local Kubernetes or container simulation environment. Never use production.

### Step 1 — Prepare the Application

Create an endpoint reading the `customer` table. Version `v1` queries column `email`. Prepare `v2` to query `email_address`.

### Step 2 — Author the Expand Changeset

Add nullable `email_address` while keeping `email`. Run the migration on the lab database and confirm both columns exist.

### Step 3 — Run Three v1 Replicas

Start three `v1` replicas against the database. Send requests and verify they operate cleanly on the expanded schema.

### Step 4 — Run a Dedicated Migration Job

Run Liquibase via a standalone job using the release artifact. Verify only this job runs migrations; application replicas hold no DDL privileges. Inspect logs and DATABASECHANGELOGLOCK.

### Step 5 — Rolling Update to v2

Replace `v1` replicas with three `v2` replicas one by one. During transition, confirm both `v1` and `v2` serve requests cleanly. Check readiness and error rates.

### Step 6 — Dual Write and Backfill

Have `v2` write both columns during compatibility. Backfill legacy rows to `email_address` in batches. Verify zero missing or mismatched rows remain.

### Step 7 — Test Application Rollback

Roll back one replica or the full deployment to `v1` while the schema stays expanded. Confirm `v1` still works because `email` remains intact.

### Step 8 — Contract in a Later Release

After confirming zero consumers still touch `email`, create a new changeset dropping the old column. Run the dedicated job and confirm no legacy app/workers remain.

### Step 9 — Simulate Two Competing Pipelines

Trigger two simulated releases targeting the same database. Verify the CI/CD concurrency group queues or rejects the second release. Liquibase locks serve as an extra safeguard, not the primary release ordering mechanism.

### Step 10 — Report

Document release ID, artifact, database, changesets, replica count, migration timestamp, lock state, readiness, error rates, and rollback/contract results.

Completion criteria: learners can explain why a standalone migration job lowers risk, distinguish Liquibase locks from deployment locks, design expand-contract workflows, and demonstrate old/new apps coexisting on a transitional schema.

## 25. Pre-Deployment Checklist for Multi-Replica Migrations

| Question | Required Evidence |
|---|---|
| Who owns database migrations? | Explicit job/pipeline or startup policy |
| Is only one release coordinated at a time? | CI concurrency group or release queue |
| Do runners share the exact history/lock scope? | Verified DATABASECHANGELOG and DATABASECHANGELOGLOCK |
| Is the changelog artifact pinned? | Release ID, digest, and Liquibase version |
| Does the migration job have the right target identity? | Preflight and database identity check |
| Does the job have isolated DDL privileges? | Migration role separated from application role |
| Are app replicas prevented from unintended auto-migrations? | Verified Spring profile and auto-configuration |
| Are changesets compatible with old/new apps? | Compatibility matrix and integration tests |
| Is expand-contract split across releases? | Staged plan for add, migrate, deprecate, and drop |
| Are readiness/startup probes tuned properly? | Timeout configs and rollout test results |
| Are Job retries bounded? | Backoff/deadline and partial-failure runbook |
| Do post-checks run before rollout? | Schema/data/history assertions |
| Is application rollback viable? | Expanded schema keeps old app compatible |
| Does contract run only after old consumers stop? | Verification across replicas, workers, and batch jobs |
| Are DB locks and request errors monitored? | Dashboards, logs, and alerts |
| Have migration and rollout failures been rehearsed? | Test/staging exercise outcomes |

**Final Principle:** Multiple application replicas should share a single schema updated through a coordinated release workflow. Run migrations once per database/release via a dedicated job where appropriate, rely on DATABASECHANGELOGLOCK to guard runners in the same scope, and use CI/CD locks to serialize releases. Most importantly, design changesets with expand-contract so old and new application versions coexist cleanly throughout rolling deployments. Drop old structures only after every replica and consumer has migrated, database state is verified, and a clear recovery plan is ready.
