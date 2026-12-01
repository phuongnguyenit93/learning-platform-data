# Enforcing One Migration Task at a Time on the Same Database

In the **DATABASE_SCHEMA_MIGRATION_LIQUIBASE** module, we manage schema and data changes using **changelogs**, **changesets**, **preconditions**, **checksums**, and deployment history; practicing verified migrations, rollbacks, multi-environment coordination, and Spring Boot or CI/CD integration. This lesson from the **CI/CD** chapter explains how to ensure that at any given time only **one schema-changing task is allowed to own a given database**.

When multiple pipelines, teams, or application replicas launch Liquibase concurrently, processes may observe the same pending changesets and attempt to alter the same database simultaneously. Liquibase's built-in locking serializes updates that share the same lock table; CI/CD and orchestration must add a database-identity lock layer to govern even processes that do not share metadata tables.

The operational principle is **single-writer migrations per database**: one task holds authority to execute changes at a time; other tasks must queue, wait, or exit with a clear status. This applies to `update`, `rollback`, and other operations capable of mutating schema or Liquibase history. Read-only commands still require load limits, though they do not necessarily hold an exclusive migration lock.

## 1. Why Limit Execution to One Migration Task per Database?

Suppose two pipelines run nearly concurrently:

- Pipeline A deploys release 2.4, adding column `orders.status`.
- Pipeline B deploys hotfix 2.4.1, creating an index on `orders.status`.
- Both read changelog state before either migration completes.
- Pipeline B might start before `orders.status` exists; or another tool executes DDL while A is mid-update.
- The outcome can be missing-column errors, lock conflicts, partial execution, or release reports that misrepresent actual order.

Common real-world scenarios:

1. Two CI/CD runs triggered by closely spaced merges or releases.
2. A production pipeline and a hotfix pipeline targeting the same database.
3. Two separate repositories managing a shared schema.
4. Multiple Spring Boot replicas starting up and auto-running Liquibase.
5. An operator running the CLI while a pipeline is executing `update`.
6. A rollback job running concurrently with an update job.
7. An orchestrator migrating multiple tenant schemas on the same physical database.
8. Two different URLs pointing to the exact same database via a proxy or DNS alias.

Without shared coordination, having each pipeline inspect state on its own before running `update` is insufficient. Both processes can pass preflight before either writes history.

**One migration task at a time** guarantees clear change ordering, reduces DDL contention, and keeps deployment history traceable.

## 2. Distinguishing Three Coordination Layers

Do not expect a single locking mechanism to cover every scenario. A resilient architecture usually combines three layers:

| Layer | Protection Scope | Common Mechanisms |
|---|---|---|
| **CI/CD concurrency** | Jobs within the same workflow/repository or platform-supported scope | Concurrency group, resource group, lockable resource |
| **Database-level migration lock** | Liquibase processes sharing one DATABASECHANGELOGLOCK table | Liquibase lock service |
| **Global orchestration lock** | Multiple pipelines/repositories, tools, or metadata schemas targeting the same database | Centralized lock service, advisory lock, or lock registry |

Coordination across all three layers matters more than enabling each independently:

- CI/CD queues jobs and avoids redundant parallel launches.
- Liquibase DATABASECHANGELOGLOCK protects Liquibase processes sharing a lock table.
- A global lock enforces the one-migration-per-database policy even when processes use different metadata schemas or tools.

A migration owner should retain ownership from the start of the mutating phase until post-deployment verification finishes. If you lock only during `liquibase update` and drop the lock before postflight, another pipeline can begin mutating while the prior task is still verifying state.

## 3. How Does DATABASECHANGELOGLOCK Work?

Liquibase uses the **DATABASECHANGELOGLOCK** table to coordinate migration runs within the same metadata lock scope. By default, the table holds a single lock row tracking fields such as the lock record ID, `LOCKED` status, lock grant timestamp, and the process/host holding the lock.

When a mutating command such as `update` runs, Liquibase attempts to acquire the lock. If another process already holds it, the waiting process polls per configured wait settings or fails once the timeout expires.

~~~text
Liquibase process A             Liquibase process B
        |                               |
        v                               v
  Request lock                    Request lock
        |                               |
        v                               v
  Lock available?                 Lock already held
        |                               |
        v                               v
  Acquire lock                    Wait / poll
        |
        v
  Execute changesets
        |
        v
  Record history
        |
        v
  Release lock
                                        |
                                        v
                                  Acquire lock
                                        |
                                        v
                                  Execute pending work
~~~

This lock prevents Liquibase processes sharing that lock table from owning `update` simultaneously. It does not lock the entire database against DDL executed outside Liquibase.

### Scope of the Lock Table

An easy detail to miss: **DATABASECHANGELOGLOCK is scoped to the exact metadata table Liquibase is configured to use**.

If two pipelines connect to the same database but configure different `liquibaseSchemaName`, different `databaseChangeLogLockTableName`, or separate metadata tables, they may not contend on the same lock record. Likewise, another migration tool such as Flyway or manual SQL does not automatically honor DATABASECHANGELOGLOCK.

If policy demands one task across the entire database, ensure every migration path shares a single lock domain or enforce a global lock outside Liquibase.

### DATABASECHANGELOG and DATABASECHANGELOGLOCK Have Distinct Roles

- **DATABASECHANGELOG** records the history of applied changesets.
- **DATABASECHANGELOGLOCK** coordinates exclusive migration execution at a given moment.

Never delete or edit DATABASECHANGELOG to clear a lock. Never run `clear-checksums` as a way to release a lock. The two tables serve separate purposes and have separate procedures.

## 4. Normalizing Database Identity to Build a Lock Key

A global lock works only if every pipeline recognizes it is targeting the same database.

Never construct a lock key solely from a raw JDBC URL string. The same database may be reached via different DNS aliases, different proxies or load balancers, internal vs. managed-service hostnames, connection strings with different parameters, or different migration accounts.

Use a canonical **database identity** from infrastructure/inventory:

~~~yaml
database_identity:
  platform: postgres
  environment: production
  cluster_id: pg-commerce-prod-01
  database_name: commerce
~~~

The lock key can be normalized as:

~~~text
migration:postgres:production:pg-commerce-prod-01:commerce
~~~

Never put usernames, passwords, tokens, or credential-bearing URLs inside a lock key.

### Choosing the Right Lock Granularity

| Scenario | Recommended Lock |
|---|---|
| One PostgreSQL database, multiple business schemas | Database-level lock if policy mandates one migration per database |
| Schema-per-tenant in the same database | Shared database lock if DDL touches shared resources or policy requires serialization |
| Database-per-tenant, each tenant in its own database | Per-database lock; independent databases can run in parallel |
| Multiple databases sharing a cluster, resource-heavy migrations | Consider an additional cluster-level concurrency limit |
| DDL affecting instance-wide resources | Consider an instance/server-level lock per runbook |

Do not collapse independent databases into one global system-wide lock if they can safely deploy independently; that needlessly throttles throughput. Conversely, do not use schema as the lock key when the actual requirement is database-wide serialization.

If an endpoint redirects across primary/replica nodes or cluster failovers, the identity must represent the stable logical database/cluster, not a transient node IP.

## 5. When Is DATABASECHANGELOGLOCK Sufficient?

Liquibase's lock is generally sufficient to serialize Liquibase runs if all processes:

1. Connect to the same physical database.
2. Use the same schema and the same DATABASECHANGELOGLOCK table.
3. Have no independent metadata configurations splitting the lock domain.
4. Run compatible Liquibase versions with consistent lock behavior.
5. Have no external tools modifying schema while bypassing the lock table.

For example, two pipelines executing the same master changelog with identical `liquibaseSchemaName` and `databaseChangeLogLockTableName` contend on the same lock record.

However, the lock table does not guarantee that:

- A rollback pipeline won't overlap with manual DBA DDL.
- Flyway or another tool automatically waits for the Liquibase lock.
- Two tenant schemas with separate metadata serialize at the database level.
- A second CI/CD job won't start pre-steps or postflight checks concurrently.
- A task is authorized to target that specific database.
- Waiting jobs are served fairly/FIFO.

Therefore, when an organization spans multiple repositories, multiple tools, or separate metadata schemas, a global lock at the orchestration layer is needed.

## 6. Designing a Global Migration Lock

A global lock can be implemented via one of these mechanisms:

- CI/CD platform lockable resources.
- A distributed lock service shared across repositories.
- DBMS advisory locks.
- An atomically managed registry/lease table.
- A single migration orchestrator receiving and dispatching requests.

Whichever mechanism you choose, it must provide:

- **Exclusive ownership:** only one owner holds authority at any moment.
- **Stable key:** every pipeline computes the exact same lock key for the same database.
- **Bounded wait:** explicit wait timeout or queue policy.
- **Owner identity:** records job/execution ID and release commit.
- **Safe release:** releases on completion or once the prior process is confirmed terminated.
- **Crash handling:** recovery procedure when an owner loses connectivity.
- **Auditability:** history of acquires, releases, timeouts, and recoveries.
- **Cross-tool coverage:** every authorized migration path obeys the lock.

A conceptual lock registry might store:

| Field | Purpose |
|---|---|
| `lock_key` | Normalized database identity |
| `owner_id` | Pipeline/job/execution currently holding authority |
| `acquired_at` | Lock acquisition timestamp |
| `heartbeat_at` | Most recent liveness update |
| `lease_until` | Lease expiration timestamp if lease-based |
| `fencing_token` | Monotonically increasing sequence identifying newer owners |
| `release_id` | Release or hotfix being deployed |
| `status` | `HELD`, `RELEASED`, `EXPIRED`, `RECOVERY_REQUIRED` |

This is a logical model, not a built-in Liquibase table. If self-built, acquisition must be atomic—for example via unique constraints and transactions or conditional updates—never a non-atomic SELECT-then-INSERT without concurrency constraints.

### Leases and Fencing Tokens

Leases detect when an owner stops sending heartbeats, but lease expiration does not prove the old process stopped running DDL. A worker can pause, let its lease expire, and resume executing after a new worker acquired authority.

In lease-based systems, use monotonically increasing fencing tokens or an equivalent guard so an old owner cannot mutate state after ownership transfers. Because Liquibase does not automatically attach fencing tokens to every DDL statement, the orchestrator must manage process lifecycles and verify the old worker terminated before granting a new lock. For long-running DDL, session-level advisory locks or locks tied to a live database connection may fit better than pure time-based leases.

## 7. CI/CD Locking per Database

CI/CD platforms often provide concurrency groups or resource locks. Mechanism names and scopes vary by vendor; verify whether locks span workflows, branches, repositories, or whole projects.

Conceptual configuration example:

~~~yaml
migration_job:
  concurrency:
    group: migration-DATABASE_LOCK_KEY
    cancel-in-progress: false
  steps:
    - validate-changelog
    - acquire-global-database-lock
    - verify-target-again
    - liquibase-update
    - postflight
    - release-global-database-lock
~~~

This is pseudo-configuration illustrating ordering, not verbatim syntax for every CI/CD provider.

For example, GitHub Actions can use a job-level concurrency group:

~~~yaml
jobs:
  migrate-production:
    concurrency:
      group: liquibase-production-commerce
      cancel-in-progress: false
    runs-on: ubuntu-latest
    steps:
      - name: Run database migration
        run: ./scripts/migrate-production.sh
~~~

Note that a provider's concurrency group may apply strictly within one repository and enforce its own rules for queued pending jobs. It will not automatically lock a database if another repository or an operator invokes the CLI outside that scope. Never treat CI concurrency as a global lock without verifying its scope.

### Never Arbitrarily Cancel a Lock-Holding Job

Setting `cancel-in-progress: false` prevents newer releases from automatically canceling an active migration job on platforms that support it. If manual cancellation is ever necessary, operators must know whether the running DDL can be safely interrupted.

A canceled job does not mean the database rolled back. With implicit-commit DDL or `runInTransaction: false` changesets, partial changes may already be committed.

## 8. The Acquire → Verify → Migrate → Postflight → Release Workflow

Every migration task should follow a consistent lifecycle:

~~~text
Pipeline triggered
       |
       v
Resolve canonical database identity
       |
       v
Queue / acquire global lock
       |
       v
Verify lock owner + target identity
       |
       v
Re-run critical preflight
       |
       v
Acquire / confirm Liquibase lock
       |
       v
Execute one mutating Liquibase task
       |
       v
Verify DATABASECHANGELOG + schema + data
       |
       v
Record result and evidence
       |
       v
Release Liquibase lock (Liquibase-managed)
       |
       v
Release global lock
       |
       v
Allow next queued task
~~~

### Why Re-Verify After Acquiring the Lock?

A preflight check executed before entering the queue can go stale while waiting. Another pipeline may have applied changesets or modified data before the current job gained ownership.

Therefore:

- Static checks and changelog `validate` can run before queuing.
- After acquiring the lock, re-verify database identity, DATABASECHANGELOG, checksums, pending changesets, and critical data preconditions.
- Proceed only if live state still matches the reviewed plan.

### How Long Should the Lock Be Held?

Hold the global lock across the entire mutating phase and mandatory postflight verification. Do not release immediately when the Liquibase process exits 0 if post-checks that determine release success are still running.

You do not necessarily need to hold the lock throughout a prolonged application observation window once the database has been verified and no further migration operations remain. Application observation can continue after migration ownership is released if policy permits subsequent migrations.

## 9. Separating Migration Tasks from Read-Only Commands

Not every Liquibase command needs exclusive migration locking at the same level.

| Command / Activity | Mutates Database or Metadata? | Coordination Strategy |
|---|---|---|
| `update` | Yes | Mandatory migration lock |
| `rollback` / tag/count/date rollback | Yes | Mandatory migration lock |
| `changelog-sync` | Yes, writes history | Mandatory migration lock |
| `mark-next-changeset-ran` | Yes, updates history | Mandatory migration lock |
| `clear-checksums` | Yes, alters checksum metadata | Mandatory exclusive control and approval |
| `tag` | Yes, updates history metadata | Coordinate per release policy |
| `release-locks` | Yes, alters lock metadata | Controlled recovery use only |
| `diff` / `snapshot` | Primarily reads metadata | Can run read-only with load limits |
| `status` / `validate` | Primarily reads/validates | Can run pre-queue; repeat critical checks post-lock |
| `update-sql` / rollback SQL preview | Generates planned SQL, applies no DDL | Can preview ahead, requires exact target/config |

This table reflects operational classification; verify exact behavior for your Liquibase version and configuration. Certain read commands may create metadata or carry side effects depending on usage; verify before classifying as strictly read-only.

**Never force a read-only command onto the exclusive lock** if doing so causes needless queuing. Equally, never let a history-mutating command bypass coordination simply because it creates no tables or columns.

## 10. One Database, Multiple Schemas, and Separate Liquibase Metadata

A single PostgreSQL database may host multiple tenant schemas:

~~~text
commerce
  |
  +-- tenant_a
  |     +-- orders
  |     +-- databasechangelog
  |     +-- databasechangeloglock
  |
  +-- tenant_b
  |     +-- orders
  |     +-- databasechangelog
  |     +-- databasechangeloglock
  |
  +-- tenant_c
        +-- orders
        +-- databasechangelog
        +-- databasechangeloglock
~~~

Each schema has its own DATABASECHANGELOGLOCK table, allowing Liquibase to run one process against `tenant_a` and another against `tenant_b` simultaneously.

That works when policy permits parallel migrations and changes are isolated. However, if policy mandates **only one migration across the entire database**, separate lock tables do not enforce it. Add an external lock keyed at the database level, or configure a shared lock table across tasks sharing the database scope.

Never merge `liquibaseSchemaName` into one shared schema solely to force serialization if doing so mixes DATABASECHANGELOG history across tenants. Use a separate global mutex to serialize while letting each tenant keep an independent DATABASECHANGELOG.

With database-per-tenant, each database gets its own lock key. The platform can parallelize across independent databases while enforcing cluster-wide concurrency limits to protect resources.

## 11. Multiple Repositories or Tools Managing the Same Database

Single-repository CI concurrency is inadequate when deployments originate from multiple sources:

- Billing service repository.
- Order service repository.
- Platform/DBA repository.
- Manual operational jobs.
- Spring Boot startup migrations.
- Flyway or another DDL tool.

All paths must honor the same database locking policy. You can deploy a migration gateway/orchestrator as a single entry point: pipelines submit requests, the gateway validates the release and acquires the lock, and then invokes the appropriate tool.

Without a gateway, establish a shared lock-key convention and a shared lock service. Manual jobs must also acquire the same lock or run inside a maintenance window with all other pipelines frozen.

Never assume another tool reads DATABASECHANGELOGLOCK. When Flyway and Liquibase both modify one database, enforce a higher-level global lock or establish strict schema/object ownership boundaries and deployment policies.

## 12. Using DBMS Advisory Locks

Several DBMSs provide application/advisory locks allowing processes to hold logical locks without creating custom tables.

| DBMS | Reference Mechanism | Notes |
|---|---|---|
| PostgreSQL | `pg_advisory_lock` / `pg_try_advisory_lock` | Supports session-level and transaction-level; scoped per session/database per function semantics |
| MySQL | `GET_LOCK` / `RELEASE_LOCK` | Session-bound named lock; maintain the same connection and namespace names |
| SQL Server | `sp_getapplock` / `sp_releaseapplock` | Resource lock with owner modes; review database principal and lock owner |
| Oracle | `DBMS_LOCK` | Requires specific grants and configuration; semantics depend on usage |

These are DBMS-specific mechanisms, not portable Liquibase syntax. Before adopting them, a DBA should verify permissions, timeouts, lock scope, session lifecycle, failover behavior, and release semantics.

### PostgreSQL Example

A session can attempt to acquire an advisory lock:

~~~sql
SELECT pg_try_advisory_lock(741205, 1);
~~~

Returning `true` means the session acquired the lock; `false` means another session holds it. Upon completion:

~~~sql
SELECT pg_advisory_unlock(741205, 1);
~~~

The example uses two fixed integers for illustration. In production systems, hash or map canonical database identities to collision-resistant namespaced keys. Never use an arbitrary hard-coded pair of numbers across databases if keys could collide.

Session-level advisory locks must stay on **the exact same session/connection** for the entire locked duration. Closing the connection releases the lock per PostgreSQL semantics. Because Liquibase CLI typically opens its own connection, an orchestrator can hold the advisory lock on a dedicated control connection while invoking Liquibase; ensure the orchestrator retains that session and supervises the Liquibase child process. With connection pools, never return a lock-holding connection to the pool before releasing the lock.

Never hold a transaction-level lock and commit early if you intend the lock to span the entire migration. Match the lock type to the required lifetime and test failure paths.

## 13. Preventing Deadlocks Across Lock Layers

If a pipeline must acquire a CI lock, a global DB lock, and the Liquibase lock, every job must acquire them in the exact same order. Example:

1. CI concurrency/resource group.
2. Global lock on canonical database identity.
3. Liquibase DATABASECHANGELOGLOCK.

No job may acquire the Liquibase lock first and wait on the global lock while another job holds the global lock and waits on the Liquibase lock. Reversed acquisition orders create circular waits.

Key practices:

- Document a single acquisition order in the runbook.
- Release locks in reverse order.
- Never hold database locks while waiting on lengthy manual approvals.
- If pausing is unavoidable, specify whether to release locks and re-run preflight upon resumption.
- Apply bounded timeouts at every layer.
- Record owner identity and timestamps for every lock acquired.
- Never treat one session lock as authority for another unsupervised job.

Jobs running only `validate` or `update-sql` can finish before acquiring the global lock. Once the lock is granted, re-run critical state checks and then execute `update`.

## 14. Timeouts, Queuing, and Handling Waiting Jobs

A job waiting on a lock needs an explicit policy:

- **Queue:** hold the job in a queue and run in defined order/priority.
- **Wait with timeout:** wait up to a bounded maximum duration.
- **Fail fast:** exit early reporting that the database is busy.
- **Coalesce:** merge multiple requests for the same release if safe and auditable.

Never let jobs wait indefinitely without status visibility. A queued release may expire or be superseded while sitting in the queue.

### Choosing Reasonable Timeouts

Timeouts should account for p50/p95 migration runtimes on that database, deployment windows, queue depth, release SLAs, and how long a job can wait before cancellation or escalation.

Liquibase exposes lock-wait timeout parameters in supported versions. Check exact parameter names and units via `liquibase --help` or version-specific documentation; never hardcode flags from a different version.

On timeout:

1. Do not execute any DDL.
2. Log lock key, current owner, and wait duration.
3. Transition the job to `QUEUED`/`LOCK_TIMEOUT` or exit per policy.
4. Notify the active lock owner.
5. Never automatically force-release another job's lock.

## 15. Recovering When a Lock Remains Held After an Incident

A job can crash, a runner can lose connectivity, or a process can be killed, leaving DATABASECHANGELOGLOCK or the global lock held.

Before releasing:

1. Identify owner ID, `lockedBy`, and lock grant timestamp.
2. Check whether the corresponding pipeline/job is still running.
3. Inspect active database sessions and running statements.
4. Read Liquibase logs to identify the last changeset attempted.
5. Reconcile DATABASECHANGELOG against live schema and data.
6. Confirm the old process terminated and can no longer issue DDL.
7. Only then invoke the appropriate recovery command.
8. Re-run preflight and reconcile state before retrying.

Liquibase CLI provides commands such as `list-locks` and `release-locks` in supported versions. Check syntax for your version before running. `release-locks` is an administrative recovery tool, not routine cleanup.

**Never manually set `LOCKED=false`** without verifying the owner. If the prior process is still running, clearing the lock allows a new process to run concurrently.

If DDL committed before DATABASECHANGELOG recorded the row, inspect live objects and determine whether the changeset can safely re-run. Never blindly retry merely because the prior pipeline exited non-zero.

## 16. Handling Canceled Jobs

Cancellation can come from an operator, CI timeout, runner shutdown, or platform concurrency rules.

When canceled:

- Record job ID and timestamp.
- Identify which changeset Liquibase was executing.
- Verify whether the database session is still active.
- Determine whether the DDL is transactional, implicit-commit, or non-transactional.
- Inspect DATABASECHANGELOG and object metadata.
- Classify state: no-op, completed, partial failure, or unknown.
- Mark `RECONCILIATION_REQUIRED` if state is inconclusive.
- Grant the lock to the next job only after confirming the prior process stopped safely.

Never use `cancel-in-progress` as a substitute for locking. An incoming pipeline must never kill an active migration job simply for being newer.

## 17. Spring Boot Integration: Single Migration Owner

Spring Boot can run Liquibase automatically at application startup. In multi-replica production deployments, every replica may attempt to initialize migrations. While DATABASECHANGELOGLOCK serializes processes sharing the lock table, multiple instances still cause startup contention and obscure release ordering.

Two common patterns exist:

### Pattern A — CI/CD Owns Migrations

- The pipeline runs Liquibase once per target.
- Production application instances do not auto-run migrations.
- Only after postflight passes does the pipeline roll out or shift traffic to the application.
- DDL privileges belong solely to the migration job.

Illustrative Spring Boot configuration:

~~~yaml
spring:
  liquibase:
    enabled: false
  jpa:
    hibernate:
      ddl-auto: validate
~~~

The application does not execute migrations under this profile; the pipeline owns `update`. `ddl-auto: validate` checks Hibernate entity mappings only and does not replace Liquibase validation or postflight SQL verification.

### Pattern B — Coordinated Single Startup Owner

- Only one designated instance or job is authorized to trigger migrations.
- Other replicas wait on readiness or start only once the schema is ready.
- Leader election or locking must establish a clear owner.
- Never allow all replicas to independently race through an uncoordinated release.

Pattern A is generally easier to audit and integrate with approvals for production. Pattern B can work for systems with proven startup coordination. Never accidentally run both pipeline migrations and Spring Boot auto-run as uncoordinated owners.

## 18. Sample CI/CD Pipeline Using Global Lock and Liquibase Lock

Illustrative pseudo-pipeline job:

~~~yaml
jobs:
  migrate:
    steps:
      - name: Validate changelog
        run: liquibase validate

      - name: Preview SQL
        run: liquibase update-sql

      - name: Acquire database lock
        run: migration-lock acquire DATABASE_LOCK_KEY

      - name: Verify target and history again
        run: ./scripts/migration-preflight.sh

      - name: Execute migration
        run: liquibase update

      - name: Postflight
        run: ./scripts/migration-postflight.sh

      - name: Record release evidence
        run: ./scripts/record-migration-result.sh

      - name: Release database lock
        if: always()
        run: migration-lock release DATABASE_LOCK_KEY
~~~

This structure is illustrative; `migration-lock` represents an organization-provided lock service, not a built-in Liquibase command.

In real deployments:

- Fetch credentials from a secret manager.
- Ensure the release step drops only a lock owned by the current execution.
- Use an owner token so an old job cannot release a newer job's lock.
- Provide a recovery path in the lock service if a job is hard-killed before `finally`/`always` executes.
- Never skip postflight merely because `update` exited 0.
- If postflight fails, record `BLOCKED`/`RECONCILIATION_REQUIRED` and follow the runbook.

Some CI providers support `always`/`finally` steps; still verify behavior when runners vanish unexpectedly or are forcibly terminated.

## 19. Update, Rollback, and Metadata Operations Must All Respect the Lock

The single-writer policy does not apply exclusively to `liquibase update`.

Operations capable of mutating the database or metadata include:

- `update`.
- `rollback` by tag, count, date, or release.
- `changelog-sync`.
- `mark-next-changeset-ran`.
- `clear-checksums`.
- `tag` or history metadata updates.
- `release-locks` during recovery workflows.
- Manual DDL commands or alternative migration tools.

If `rollback` runs concurrently with `update`, both tasks can alter schema and history in non-deterministic order. If `changelog-sync` runs mid-`update`, DATABASECHANGELOG can record state out of sync with intent.

Every metadata administration command requires an owner, approval, and auditing. Never run `clear-checksums` automatically when a pipeline detects a mismatch; that alters historical integrity and demands investigation and control.

## 20. Locking in Database-per-Tenant and Schema-per-Tenant Architectures

### Database-per-Tenant

Each tenant has its own database. When each database is independent, the lock key can be the tenant database identity. The platform allows parallelism across databases while enforcing cluster-wide concurrency limits.

~~~text
tenant_a -> lock: db/commerce_a
tenant_b -> lock: db/commerce_b
tenant_c -> lock: db/commerce_c
~~~

A job for `tenant_a` need not block `tenant_b` unless shared resources or cluster-wide policies impose limits.

### Schema-per-Tenant

Tenants share one database with separate schemas. If each schema keeps its own DATABASECHANGELOGLOCK, Liquibase can run concurrently. If policy allows only one migration across the entire database, the global lock key omits the schema segment and uses the shared database identity:

~~~text
tenant_a -> lock: db/commerce
tenant_b -> lock: db/commerce
tenant_c -> lock: db/commerce
~~~

All tenants thus queue behind a single database lock, while DATABASECHANGELOG history remains isolated per tenant schema.

If the organization allows controlled concurrency, combine per-schema locks with a semaphore capping total active jobs on the database. That is a policy decision, not Liquibase default behavior.

## 21. Testing Locking Mechanisms Before Production Use

Do not only test that a single job succeeds. Prove that two competing jobs cannot run migrations concurrently against the same database.

### Test 1 — Two Pipelines on the Same Database

1. Start pipeline A and hold the lock in a test environment.
2. Start pipeline B with the same database identity.
3. Confirm B enters queued/waiting or fails fast per policy.
4. Confirm only A executes DDL.
5. Let A finish postflight and release.
6. Confirm B acquires the lock and re-runs preflight.

Expected outcome: zero overlap where two owners simultaneously hold the database lock.

### Test 2 — Two URLs Pointing to the Same Physical Database

1. Configure URL A using the primary hostname.
2. Configure URL B using an alias or proxy.
3. Verify both resolve to the same canonical database identity.
4. Launch both concurrently.
5. Confirm both contend on the exact same lock key.

Expected outcome: aliases do not create two independent locks.

### Test 3 — Same Database, Different Metadata Schemas

1. Run two Liquibase configs with different `liquibaseSchemaName` values.
2. Confirm independent DATABASECHANGELOGLOCK tables do not block each other.
3. Enable the global database lock.
4. Re-run and confirm only one job executes at a time.

Expected outcome: demonstrates the global lock compensating for Liquibase lock scope limits.

### Test 4 — Two Independent Databases

1. Run migrations for databases A and B with distinct lock keys.
2. Confirm both run in parallel if policy allows.
3. Verify cluster-level concurrency caps.

Expected outcome: independent databases are not overly serialized.

### Test 5 — Crash or Cancellation

1. Terminate a worker mid-migration on a test database.
2. Inspect owner, sessions, DATABASECHANGELOGLOCK, and objects.
3. Confirm a new job is denied the lock while the old worker might still run.
4. Reconcile state and execute recovery.
5. Retry only after evidence confirms safety.

Expected outcome: no blind lock release and no overlapping DDL.

### Test 6 — Manual Migrations and Other Tools

Attempt a DBA task or another migration tool while a pipeline holds the global lock. Confirm organizational procedures require that task to acquire the same lock or be blocked by maintenance policy.

## 22. Observing and Alerting on Lock State

An operational dashboard should display:

- Lock key / canonical database identity.
- Owner ID, repository, pipeline, and release ID.
- Acquisition timestamp and lock age.
- Heartbeat/lease status if used.
- Count of waiting jobs.
- p50/p95 wait times.
- Lock timeout and failure counts.
- Actual migration duration.
- DATABASECHANGELOGLOCK state.
- Active DDL sessions and lock waits.
- Recovery or manual release events.

Trigger alerts when:

- A lock is held longer than expected.
- Jobs exceed wait timeouts.
- An owner loses heartbeats while a database session remains active.
- Multiple lock domains exist for the same canonical database.
- A DDL session runs outside the migration owner.
- A lock is manually released.
- A job is canceled while DDL is actively executing.

Never log passwords, tokens, or credential-bearing connection strings. Restrict access to database topology details as well.

## 23. Common Failure Modes

| Symptom | Cause | Remediation |
|---|---|---|
| Two pipelines on the same DB run concurrently | Different lock tables or schemas used | Unify lock domain or enforce a global lock |
| Liquibase reports waiting for lock | Another job holds DATABASECHANGELOGLOCK | Verify active owner and wait per policy |
| Pipeline B does not wait for Pipeline A | CI concurrency scoped only to one repo | Use a cross-repository lock service |
| Different URLs yield different lock keys | Raw JDBC URL used instead of canonical ID | Normalize DB identity from inventory |
| New job starts after lease expiry while old job runs | Lease lacks fencing/recovery checks | Verify old session stopped; use fencing or session locks |
| Spring Boot replicas race on migration | Multiple instances auto-run Liquibase | Designate a single migration owner |
| `release-locks` lets two jobs run concurrently | Lock cleared while old owner still active | Inspect processes/sessions before recovery |
| Rollback runs alongside update | Only update locked; rollback unguarded | Route all mutating commands through the same lock |
| Schema-per-tenant runs parallel against policy | Each tenant has its own lock table | Add a database-level global lock |
| Canceled job left database partially changed | Assumed cancellation equals rollback | Reconcile history and schema before retrying |
| Jobs wait forever | Missing timeout or queue policy | Configure bounded waits and explicit states |

## 24. Checklist for Implementing Single-Writer Policy

**Identity and Scope**

- [ ] Canonical identity exists for every database/cluster.
- [ ] All URLs and aliases for the same database map to the same lock key.
- [ ] Database, schema, or cluster lock granularity aligns with policy.
- [ ] Credentials never appear in lock keys or audit records.

**Liquibase**

- [ ] Pipelines targeting the same database share a lock table where appropriate.
- [ ] `liquibaseSchemaName` and `databaseChangeLogLockTableName` are strictly controlled.
- [ ] Team understands DATABASECHANGELOGLOCK protects only processes sharing that lock table.
- [ ] Tenant history is never mixed merely to share DATABASECHANGELOG.
- [ ] `update`, `rollback`, `changelog-sync`, and metadata mutations are all coordinated.

**CI/CD / Orchestrator**

- [ ] Concurrency group scope is verified.
- [ ] Global lock exists when multiple repositories or tools target the same DB.
- [ ] Lock acquisition follows one consistent order.
- [ ] Bounded queues or finite timeouts are configured.
- [ ] Owner ID, release ID, and audit logs are captured.
- [ ] Appropriate lease/fencing or session locking is implemented.
- [ ] Only the current owner can release its lock.
- [ ] Recovery workflow exists for runner crashes or cancellations.

**Operations**

- [ ] Critical preflight checks re-run after lock acquisition.
- [ ] Lock stays held through execution and mandatory postflight.
- [ ] Stale locks are never cleared while prior sessions remain active.
- [ ] DATABASECHANGELOG and schema are reconciled prior to retry.
- [ ] Lock age, wait time, and DDL sessions are monitored.
- [ ] Tests cover competing pipelines, aliases, separate metadata schemas, and crashes.
- [ ] Manual/DBA tasks and external tools follow the same policy.

For **DATABASE_SCHEMA_MIGRATION_LIQUIBASE**, allowing only one migration task per database requires canonical database identity and coordination across CI/CD, Liquibase, and a global orchestration layer. DATABASECHANGELOGLOCK serializes Liquibase processes sharing a lock table; concurrency groups curb competing jobs within a platform scope; and a global lock protects across pipelines, repositories, and tools targeting the same database. When every mutating command obeys a unified lock domain with bounded timeouts and safe recovery, teams preserve migration ordering, prevent overlapping DDL, and maintain a traceable deployment history.
