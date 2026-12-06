# Coordinating Migration Steps to Prevent Concurrent Execution by Multiple Replicas

During a deployment, a system may start multiple replicas of the same application. If every replica runs migrations during startup, multiple processes may check the same schema version simultaneously and concurrently add columns, create indexes, or backfill data. Another release pipeline might also execute migrations at the same time as the current pipeline. This can lead to DDL conflicts, prolonged database locks, duplicate data updates, or indeterminate migration states.

To avoid this, coordinate data transition steps so only one actor has permission to execute a migration within a defined scope at any given moment. Coordination must span processes, hosts, replicas, and pipelines; relying on an in-memory flag or a pre-run check without locking cannot eliminate race conditions.

This lesson focuses on organizing a single migration runner, distributed or database locks, migration version ledgers, handling concurrency, recovering from runner crashes, and verifying that the application can continue operating safely.

## 1. Why Might Multiple Replicas Run the Same Migration?

When a deployment scales from one to multiple replicas, every replica executes its startup sequence. If migrations are invoked directly during startup, replicas may concurrently run logic like:

~~~text
If migration version 42 is not recorded:
    run migration 42
    record version 42
~~~

Two replicas can both observe that version 42 does not exist before either records it. Both conclude they need to run the migration. This is a race condition: the outcome depends on the execution order of concurrent operations.

Common scenarios:

- An orchestrator creates multiple Pods or containers simultaneously; each instance runs migrations on start.
- A rolling deployment starts new replicas while old replicas remain active.
- Two release pipelines trigger close together against the same database.
- A deployment times out in the pipeline while the migration process keeps running.
- A migration job is recreated after a node loses connectivity while the old job has not actually terminated.
- Multiple regions start applications concurrently against a shared database.
- A migration is triggered by both a deployment script and an application startup hook.

Never assume the orchestrator only starts one instance at a time. Rolling updates, autoscaling, rescheduling, and retries can all alter running process counts. Likewise, never assume a pipeline step executes only once: pipelines can retry, overlap, or be restarted by operators.

## 2. Separating Migrations from Individual Replica Startup

An easier-to-control pattern separates migrations into a distinct deployment step:

1. Build artifacts and determine the migration version.
2. Run a dedicated migration job authorized to perform schema/data changes.
3. Wait for the job to complete and verify database state.
4. Only then deploy or route traffic to the application version needing the new schema.
5. Application replicas at startup only check schema compatibility and initialize connections; they do not run full migrations themselves.

Overall flow:

~~~mermaid
flowchart TD
    A["Build artifact and migration bundle"] --> B["Create migration job"]
    B --> C["Acquire migration execution lock"]
    C --> D["Check version and checksum"]
    D --> E["Execute migrations in order"]
    E --> F["Record outcome and release lock"]
    F --> G{"Schema meets requirements?"}
    G -- "No" --> H["Block rollout and investigate"]
    G -- "Yes" --> I["Deploy application replicas"]
    I --> J["Readiness and smoke tests"]
~~~

The migration job can be a pipeline stage, a Kubernetes Job, a deployment platform task, or a separate administrative process. Crucially, the job must enforce exclusive execution rights. Simply setting `parallelism: 1` on one Job does not stop two distinct Jobs from running concurrently if two releases are triggered at once.

Separating steps also clarifies privileges. Application runtimes typically need only read/write access to business data; migration runners may require DDL or elevated schema privileges. Granting separate credentials reduces the risk that a bug in an application replica alters schemas unexpectedly.

Some systems still run migrations at startup for architectural or operational reasons. In such cases, a shared lock and safe version-checking mechanism in the database or a reliable coordination service are mandatory. Checking migration files before execution without an atomic lock will not prevent two replicas from running together.

## 3. Ways to Ensure Only One Migration Runner Operates

Multiple layers of coordination exist; one or a combination can be used depending on architecture.

### A Single Migration Stage in the Pipeline

The pipeline triggers one migration step per database/schema and waits for completion before deploying replicas. Protect the stage against concurrent pipelines using concurrency groups, environment locks, or release serialization.

This is straightforward when all changes flow through one standard release pipeline. However, it does not protect against someone running a manual migration, another pipeline, or application startup hooks executing migrations.

### A Dedicated Job in the Orchestrator

A standalone job executes migrations before application rollout. Configure appropriate parallelism and monitor job status. In Kubernetes, a Job may run one Pod by configuration, yet two separate Jobs can still overlap. Therefore, the job still needs a database lock or shared distributed lock if multiple executions can be spawned.

Do not place migrations inside an init container on every application Pod if that init container runs the same migration script without a global lock. Init containers only enforce ordering within the same Pod; they do not coordinate across Pods.

### Database Locks

The database is often the ideal coordination point because every migration runner must access the same data source. An atomic lock mechanism inside the database guarantees only one runner holds authority over a schema or migration stream.

Depending on the DBMS, use advisory locks, named locks, a lock table with atomic transactions, or locking built into the migration framework. Read exact database semantics: session-scoped vs. transaction-scoped locks, connection pooling behavior, lifetime, and behavior upon disconnect.

### Distributed Locks or Leader Election

A coordination service can grant a time-limited lease to a runner. The runner renews the lease while executing and loses authority if renewal fails. This suits multi-system coordination, though network partitions, lease durations, and stale owners require careful handling.

When the database is the protected resource, database locks reduce dependency on an external control plane. Even when using distributed locks, guard database writes with ownership tokens or fencing if the architecture allows an old owner and a new owner to operate simultaneously.

## 4. Locks Must Be Acquired Atomically

An unsafe pattern:

~~~text
if lock does not exist:
    create lock
    run migration
~~~

Two processes can both check and find no lock before either creates it. That remains a race condition.

Lock mechanisms must provide an atomic acquire operation: only one runner receives success; remaining runners wait, skip, or exit per policy. Implement this via unique constraints, conditional inserts, advisory locks, or equivalent system primitives.

Illustrative coordination table:

~~~sql
CREATE TABLE migration_lock (
    lock_name       VARCHAR(200) PRIMARY KEY,
    owner_id        VARCHAR(200) NOT NULL,
    acquired_at     TIMESTAMP NOT NULL,
    lease_until     TIMESTAMP,
    fencing_token   BIGINT NOT NULL
);
~~~

This is a conceptual schema, not copy-paste SQL for every database. Acquisition must be atomic within a transaction or use appropriate lock primitives. Never read a row first and then insert without a unique constraint or synchronization primitive.

Lock scope must be clearly defined. Locks can be scoped by database, schema, tenant, migration stream, or application. Overly broad locks force independent migrations to wait on each other; overly narrow locks may allow two conflicting migrations to touch the same table or data concurrently.

Use stable lock names, such as `schema:orders-db:public`, consistently across pipelines, migration tools, and manual operational procedures.

## 5. Owner, Lease, Heartbeat, and Fencing Tokens

Locks can be held per database session or via a time-bounded lease. With leases, the runner periodically renews while active. If the runner crashes or disconnects, the lease expires so another runner can take over.

Distinguish these concepts:

- **Owner ID:** unique identifier for a migration run, e.g., pipeline run ID plus execution ID.
- **Lease:** duration the runner retains lock authority as long as it continues renewing.
- **Heartbeat:** renewal signal or operation indicating the runner is still alive.
- **Fencing token:** monotonically increasing number issued on each lock acquisition, used to reject operations from stale owners.
- **Lock release:** releasing the lock upon completion or controlled failure.

Leases alone are insufficient in all cases. Suppose runner A suffers a network partition and cannot renew. A's lease expires; runner B acquires a new lock. If A is still alive and connectivity to the database recovers, A might continue writing despite having lost authority. A fencing token lets the target resource recognize A as an old owner and reject operations carrying a token lower than the current token.

With database session locks, losing the session usually releases the lock per database semantics. However, when using an external distributed lock service, check for stale owners and ensure migrations do not continue after lease loss. Runners should verify ownership before safe step boundaries and abort immediately if authority is lost.

Do not rely solely on local machine clocks to decide whether an owner is still valid. Clock skew can miscalculate lease expiration. Use timestamps issued by the lease service or synchronization primitives with clear semantics.

## 6. Combining Locks with a Migration Version Ledger

Locks answer "who is allowed to execute right now?". A migration version ledger answers "which steps have already been applied?". Both mechanisms complement each other.

A ledger typically stores:

- Migration version or ID.
- Migration name.
- Checksum of migration contents.
- Start and completion timestamps.
- Runner or release ID.
- Status supported by the framework.
- Execution duration and relevant error info.

Simple history table example:

~~~sql
CREATE TABLE schema_migrations (
    version         VARCHAR(100) PRIMARY KEY,
    description     VARCHAR(300) NOT NULL,
    checksum        VARCHAR(128) NOT NULL,
    applied_at      TIMESTAMP NOT NULL,
    execution_id    VARCHAR(200) NOT NULL
);
~~~

Actual structure depends on tooling. Frameworks like Flyway or Liquibase already manage their own history and lock tables. Do not introduce a second tracking mechanism without understanding the framework in use.

Once the runner acquires the lock, it reads the ledger, identifies unapplied migrations, verifies checksums, and executes them in order. After each migration finishes, the ledger updates according to tool and database semantics.

Checksums detect migration files edited after application. Never modify a migration already run in shared environments; create a new migration to adjust state. If a checksum mismatch occurs, halt and investigate instead of bypassing automatically.

A ledger alone does not stop two runners from executing simultaneously. If two runners both read that a version is absent, both may still execute DDL before colliding on the unique key when inserting into the ledger. Therefore, acquire the lock before checking and running migrations; a unique constraint on version acts as a secondary safeguard.

## 7. Transactions and Limits of Exactly-Once Guarantees

Acquiring a lock, running a migration, and updating the ledger can occur in one transaction if the database fully supports all operations transactionally. When the transaction rolls back, both changes and ledger updates roll back together. However, not all DDL is transactional across all DBMS engines.

Some DDL statements auto-commit, cannot execute inside a transaction, or hold long table locks. Migrations building large indexes, changing data types, or altering huge tables may carry distinct semantics.

Classify migrations:

- **Transactional migrations:** changes and ledger updates commit/roll back atomically per database capabilities.
- **Non-transactional migrations:** part of the operations may complete even if a later step fails.
- **Long-running migrations:** long execution requiring checkpoints, progress tracking, and lock limits.
- **External side effects:** migrations calling APIs, emitting messages, or acting outside the database; database transactions cannot guarantee atomicity for those actions.

Never claim a migration executes "exactly once" merely because locks and ledgers exist. A process may crash after DDL completes but before writing the ledger; or the ledger may be written while an external side effect remains unfinished. The practical goal is exclusive coordination, designing migrations that detect applied state, support resuming or recovering, and avoid duplicate side effects.

For non-transactional migrations, break them into small verifiable steps, persist checkpoints after each step, and design idempotent operations where possible. If safe re-runs are impossible, require manual verification steps or explicit recovery scripts.

## 8. Coordinating Large Data Backfills

Backfills differ from schema migrations. They can process millions of records over long durations and run in batches. Parallelism does not always need to be forbidden: what must be prevented is multiple runners processing the same slice of work or conflicting with one another.

Two models exist:

- **Single worker:** one runner processes batches sequentially. Easy to monitor with minimal conflict, suited when load or update logic is sensitive.
- **Partitioned workers:** multiple workers process disjoint partitions with checkpoints and atomic work claiming. Suited when speedup is needed and data partitions cleanly.

With partitioned workers, ensure each record or partition has at most one owner at a time. Use range partitions, shard keys, row claims, or work queues. Each batch should guard updates against overwriting newer application changes.

Example checkpointed backfill logic:

~~~text
while incomplete partitions remain:
    atomically claim a partition
    read a bounded batch
    transform data deterministically
    write results idempotently
    commit batch
    save checkpoint
    release or renew partition lease
~~~

If a worker crashes after committing a batch but before saving the checkpoint, the batch may re-run. Thus, updates must be idempotent or conditioned to recognize already-converted records. If the checkpoint saves before data commits, a new worker may skip unconverted data. Commit data and checkpoints in the same transaction whenever possible.

Limit batch size, write rate, lock duration, and database load. Backfills need pause/resume and progress tracking; never let a migration job run unbounded without a safe stop mechanism.

## 9. What Happens When a Runner Dies Mid-Migration?

A migration runner can crash, receive `SIGKILL`, lose its node, or drop its database connection. Recovery depends on how far the migration progressed.

Scenarios:

| Failure Point | Possible Remaining State | Response |
|---|---|---|
| Before acquiring lock | No changes made | Another runner can retry |
| After acquiring lock, before running | Lock may linger or session was dropped | Verify owner/lease and release safely |
| Inside uncommitted transaction | Database may roll back transaction | Check transaction and ledger before retrying |
| After non-transactional DDL, before ledger | Schema may be partially or fully changed | Inspect actual schema; do not re-run blindly |
| After commit, before job reports success | Migration may already be complete | Read ledger and verify checksum/status |
| Mid-backfill between batches | Some batches committed | Resume from checkpoint or re-run idempotent batch |
| Old runner lost lease yet stays alive | Stale owner may still execute operations | Enforce fencing/ownership validation and stop old runner |

Never delete a lock record solely because the pipeline reported failure. First verify whether the old runner stopped, whether its connection/session remains open, whether the lease expired, and whether any migration is actively executing. Deleting a lock while the old owner is still running lets two runners modify the schema simultaneously.

If migration state is unclear, keep application rollouts blocked and inspect the database. Never restart all replicas hoping one of them finishes the migration.

## 10. Integrating Coordination into Deployment Workflows

A release workflow can be structured into gates:

**Gate 1 — Preparation**

- Artifacts and migration bundles have immutable versions.
- Migration checksums are recorded.
- Backups, capacity, lock duration, and compatibility are checked.
- Database/schema scope and migration owner are identified.

**Gate 2 — Execution Lock Acquisition**

- Pipeline or job acquires an atomic lock.
- Execution ID and fencing token (if lease-based) are recorded.
- If the lock is held, wait within limits or exit per policy.
- Application replicas are blocked from running migrations in parallel.

**Gate 3 — State Verification**

- Read the migration ledger.
- Compare versions and checksums.
- Check prerequisites and schema state.
- Abort if an active migration, checksum mismatch, or unknown state is detected.

**Gate 4 — Execution**

- Run migrations in order.
- Monitor progress, locks, duration, and database load.
- Renew leases or confirm session locks remain valid.
- Persist checkpoints and completion status per engine semantics.

**Gate 5 — Verification and Lock Release**

- Re-read schema and ledger.
- Run data verification queries.
- Confirm target application version compatibility.
- Release lock in a finally/cleanup path, or let the database release session locks on connection close.

**Gate 6 — Application Deployment**

- Open rollout only after the migration gate passes.
- Replicas verify schema compatibility before marking Ready.
- Monitor health and business behavior post-deployment.

A failed migration run must fail the pipeline or transition to an investigation state. Never let application deployment proceed merely because the job terminated; check exit codes and actual schema evidence.

## 11. Coordinating Across Pipelines, Environments, and Regions

Database locks must be shared by every actor capable of altering the same schema. If Pipeline A respects locks while manual scripts or Pipeline B bypass them, coordination no longer protects the database.

Standardize on:

- One authoritative source of migration definitions.
- One shared locking tool or protocol.
- One lock namespace per database/schema.
- One policy for handling multiple queued releases.
- Permissions and audit trails for manual migration execution.
- Safeguards against an older pipeline overwriting newer migrations.
- Cross-region coordination procedures when sharing a database.

If multiple regions share one database, coordinate migrations at the shared database level rather than running one runner per region. If each region has an independent database, migrations can run in parallel across databases while maintaining separate locks per database and tracking status per region.

An older pipeline may start late after a newer release has finished. Before running, the runner must verify the migration version and release artifact are still eligible to apply. Do not rely solely on pipeline start order; prevent stale deployments via version policies or release sequencing.

## 12. Schema Compatibility During Migration and Rollout

A successful migration does not mean every application version works with the new schema. During rolling deployments, old replicas may stay active while the schema has already expanded.

Apply expand-and-contract:

1. Add new structures without breaking the current version.
2. Deploy code able to read/write both old and new structures.
3. Backfill data in batches and verify.
4. Switch the application to the new structure.
5. Confirm all replicas, jobs, and consumers have migrated.
6. Only then remove old structures in a separate migration.

Classify migrations by compatibility level: additive, data changes, constraint changes, type changes, drops, or renames. Breaking changes usually span multiple releases rather than a single deployment.

Also check other applications sharing the database, reports, data warehouses, operational scripts, and scheduled jobs. Inspecting only the main API version is not enough to conclude no old-schema consumers remain.

## 13. Observing Migration State

A well-coordinated system tells operators who holds the lock, which migration is running, and what state the database is in.

Information to track:

- Database/schema and lock name.
- Owner ID, execution ID, and pipeline run.
- Fencing token or lease expiration if applicable.
- Current migration version and target version.
- Checksum, status, and duration of each migration.
- Acquire, heartbeat, release timestamps, and lock wait duration.
- Completed backfill batches and checkpoints.
- Lock waits, DDL duration, query latency, and replication lag.
- Exit codes, errors, and recovery actions.

Useful metrics:

| Metric | Purpose |
|---|---|
| Migration lock wait duration | Detects runner contention or long-held locks |
| Active migration count | Confirms no multiple runners share a scope |
| Migration execution duration | Detects abnormally slow transition steps |
| Migration failure count | Tracks errors by version and environment |
| Backfill progress | Measures processed records/partitions |
| Lease renewal failures | Spots runners at risk of losing authority |
| Database lock wait / replication lag | Evaluates impact on active workloads |

Never log connection strings, credentials, or sensitive data. Logs should carry correlation IDs and execution IDs linking pipeline, database, and orchestrator events.

## 14. Common Issues and Troubleshooting

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| Two replicas execute DDL simultaneously | Migration invoked at startup without shared lock | Inspect startup hooks and lock scope |
| Two pipelines run migrations concurrently | Pipeline concurrency not serialized or lock not shared | Check environment locks and database locks |
| Unique constraint error on migration ledger | Two runners bypassed version checks together | Stop runners, inspect DDL and ledger, enforce atomic locking |
| Job waits on lock too long | Another runner is active or stale lock unresolved | Inspect owner, session, lease, and heartbeat |
| Migration re-runs after crash | DDL finished while ledger failed to record | Inspect actual schema before retrying |
| Pipeline fails yet schema changed | Job died after commit or DDL was non-transactional | Check version, checksum, and per-step state |
| Backfill writes duplicates or skips rows | Checkpoints and data did not commit consistently | Reconcile batches, enforce idempotency and checkpoints |
| New replicas Ready before migration | Readiness checks process only, not schema compatibility | Add migration gate and schema check |
| Old runner keeps writing after lease expiry | Missing fencing or ownership verification | Block stale owners and verify tokens |
| Migration causes heavy load | Oversized batches, DDL locks, or missing throttling | Shrink batches, rate-limit, and pick an appropriate window |

When errors occur, preserve logs and lock state. Never drop history tables, edit checksums, or manually mark migrations successful without evidence that the database reached the expected state. If manual intervention is needed, record who acted, commands run, scope, and verification results.

## 15. Example: Single Runner Modifying the Orders Schema

Suppose the Orders API runs 8 replicas and needs to add a `delivery_zone` column to the `orders` table. If every replica runs migrations at startup, 8 processes may try adding the column at once.

Coordination flow:

1. Build the artifact and migration `V042__add_delivery_zone` with a fixed checksum.
2. The pipeline creates one dedicated migration job carrying a unique execution ID.
3. The job atomically acquires the `schema:orders-db:public` lock.
4. The job reads the ledger; if `V042` is already complete with a matching checksum, it skips execution.
5. If unapplied, the job checks that the column does not exist and prerequisites pass.
6. The job executes DDL per database semantics and records the ledger after verification.
7. The job re-reads the schema, confirming the column and migration status.
8. The job releases the lock and reports success.
9. The pipeline deploys the 8 new replicas. Each replica runs minimal schema compatibility checks before marking Ready.
10. Smoke tests create a test order and verify data.

If two pipelines launch simultaneously, only one job acquires the lock. The other waits up to its configured limit or exits with "migration already in progress". If the first runner disconnects between DDL and ledger update, the pipeline does not blindly retry; recovery inspects the actual schema and history before proceeding.

If backfilling millions of orders is also required, split it into a separate job with batching, checkpointing, throttling, and resumability. Do not hold a DDL lock or massive transaction across the entire backfill when the database and architecture allow safe subdivision.

## 16. Migration Coordination Checklist

Before deploying data changes, confirm:

- [ ] Migrations are separated from individual replica startup or guarded by a shared global lock.
- [ ] Pipelines, jobs, and manual operations follow the same coordination protocol.
- [ ] Lock scope matches the protected database/schema or migration stream.
- [ ] Lock acquisition is atomic, with an owner ID and wait timeout.
- [ ] Leases/heartbeats/fencing are handled when using time-limited locks.
- [ ] Migration ledger stores version, checksum, and execution metadata.
- [ ] Runner checks the ledger after acquiring the lock and before executing.
- [ ] Transactional and non-transactional migrations have separate recovery plans.
- [ ] Backfills have clear batching, checkpointing, idempotency, or partition claims.
- [ ] Crash recovery verifies actual schema state before retrying.
- [ ] Application replicas receive traffic only when the schema is compatible.
- [ ] Multiple pipelines or regions cannot alter the same schema uncontrolled.
- [ ] Logs, metrics, and audits show owner, migration state, and progress.
- [ ] Runbooks exist for stale locks, partial migrations, and manual intervention.
- [ ] Post-migration reconciliation covers schema, data, and application behavior.

Migration coordination requires more than capping Pod counts or toggling a pipeline flag. It requires an atomic locking mechanism shared across all runners, a ledger tracking applied state, and a recovery workflow when processes stop mid-transition. When migrations run as jobs with explicit ownership, checkpoints, and verifiable evidence, application replicas can start independently without fighting over schema changes, and operators can recover from errors without blindly re-running unverified data changes.
