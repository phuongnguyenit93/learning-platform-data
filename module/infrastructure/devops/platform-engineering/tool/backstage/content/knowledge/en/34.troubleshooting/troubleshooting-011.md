# Handling Database Migrations, Connection Pools, and Recurring Tasks

The Backstage backend relies on a database to persist plugin state and power workflows such as the Software Catalog, Scaffolder, permissions, and integrations. When the portal runs across multiple Pods or instances, a database fault can surface through many symptoms: slow backend startup, plugins failing to initialize, API timeouts, locked migrations, exhausted connection pools, or duplicate scheduled tasks.

This lesson focuses on three closely coupled operational incident areas:

- **Database migrations:** unapplied schemas, failed migrations, concurrent execution, or held locks.
- **Connection pools:** backend failing to acquire connections, holding connections too long, opening too many connections, or overloading the database.
- **Recurring tasks:** scheduled jobs duplicating across replicas, overlapping runs, timing out, or processing the same records repeatedly.

The goal is to pinpoint the right failure layer, preserve evidence before mutating database state, restore service without data loss, and redesign operations to prevent recurrence. Examples use PostgreSQL, Kubernetes, and the Backstage backend; adjust configurations to match your deployed Backstage, plugin, and database driver versions.

After this lesson, learners will be able to:

- Distinguish connectivity errors, pool exhaustion, lock contention, migration failures, and query bugs.
- Identify which plugin or backend instance holds connections and pressures the database.
- Inspect migration status, migration history, and locks without recklessly editing metadata.
- Plan compatible migrations while multiple Backstage versions run concurrently.
- Calculate connection budgets across replica counts, plugin pools, and database limits.
- Diagnose connection leaks, `idle in transaction` states, slow queries, and pool timeouts.
- Distinguish local recurring tasks from cluster-wide single-execution tasks.
- Design idempotent tasks with timeouts, retry budgets, and overlap guards.
- Recover Backstage on Kubernetes or cloud platforms using controlled runbooks.

## 1. Architecture to Understand Before Troubleshooting

Backstage consists of a frontend and a backend extensible via plugins and modules. Many plugins persist their own state. In production deployments, the database is commonly infrastructure-shared PostgreSQL while plugin data may be isolated by database, schema, or logical namespace depending on config and version.

### 1.1. Involved Components

| Component | Role | Signals During Database Incidents |
|---|---|---|
| Backstage backend | Initializes plugins, serves APIs, coordinates tasks | Startup failures, API timeouts, or readiness failures |
| Database service/manager | Supplies database clients to plugins | Fails to create clients or connections |
| Plugin database | Stores plugin-specific state | One plugin fails while others stay healthy |
| Knex migrations | Manages schema changes across many plugins | Pending migrations, locks, or apply errors |
| PostgreSQL | Persists data and manages transactions/connections | Too many connections, locks, slow queries |
| Connection pool | Reuses connections between backend and database | Acquire timeouts, full pools, idle connections |
| Scheduler/task runner | Schedules periodic jobs | Duplicate tasks, timeouts, or skipped runs |
| Kubernetes/VM platform | Runs multiple backend replicas and restarts/scales | Connection spikes or per-replica task duplication |

Not every plugin shares one pool or one schema. Some setups allocate separate connection pools per plugin. During investigation, identify actual pools per database client rather than assuming a single global backend pool.

### 1.2. When Do Migrations Run?

Backstage plugins can declare their own migrations. In many backend setups, migrations are checked and applied when a plugin requests its database client or during plugin initialization. Exact mechanics depend on the backend system, plugins, and Backstage version. Therefore:

- Identify which plugin owns the migration.
- Identify the current lifecycle: at startup, during plugin init, or via a dedicated release job.
- Identify the actual database/schema and migration table.
- Check whether multiple backend replicas start together and request migrations concurrently.
- Never assume all plugins run migrations identically.

### 1.3. Why Do Incidents Often Surface During Deployments?

A rollout can trigger several changes simultaneously:

1. Spin up new Pods and open additional pools.
2. Start plugins and evaluate migrations.
3. Open new connections while old Pods still serve traffic.
4. Start recurring tasks on every replica.
5. Run new queries or schema updates while old code versions remain active.
6. Drain old Pods while connections or tasks have not finished.

Therefore, a stalled rollout may reflect database locks, pool saturation, or task concurrency rather than a scheduler or readiness probe bug.

## 2. Classifying Symptoms

Start from observed symptoms and narrow down affected components.

| Symptom | Possible Causes | Priority Evidence |
|---|---|---|
| Backend startup hangs at plugin init | Slow migration, lock, or DB unreachable | Startup logs, migration table, DB activity |
| One plugin API fails, others normal | Plugin-specific schema/migration or pool | Plugin logs, schema, connection `application_name` |
| Multiple APIs time out together | DB overloaded, pool exhausted, network, or connection limit | Pool metrics, DB connections, latency |
| `too many clients` / connection limit | Total pools exceed DB limit | `pg_stat_activity`, replica count, pool max |
| Pool acquire timeout | No free connections or queries holding connections too long | Pool pending/used/free, query age |
| Migration reports lock | Another migration running or prior run crashed | Migration lock table, active transactions |
| Task runs multiple times | Each replica registers local task or lacks coordination | Task execution logs, replica identity |
| Tasks overlap | Duration exceeds frequency or lacks overlap guard | Start/end times, task state |
| DB CPU spikes post-deploy | New query, migration, or task fan-out | Query stats, explain plans, task logs |
| Pods restart during DB blips | Unsuitable liveness/readiness or retry handling | Probe events, restart counts, logs |

### 2.1. Scope the Impact

- **Single plugin:** prioritize checking the plugin's dedicated database/schema, migrations, and pool.
- **Entire backend:** check database endpoint, credentials, TLS, connection limits, and network.
- **Only new Pods:** check migrations/startup, config revisions, pool initialization, and image.
- **Only old Pods:** check version/schema compatibility and long-held connections.
- **Single region/cluster:** check network paths, DNS, secrets, DB endpoints, or replica routing in that region.
- **Recurring tasks:** check scheduler scope, replica counts, overlap, and idempotency.

## 3. Initial Diagnostic Runbook

Before editing, record start time, release ID, config revision, replica count, affected plugins, and database state. Never restart the entire backend or delete migration locks upon first seeing an error.

### 3.1. Inspect Backend on Kubernetes

~~~bash
kubectl get pods -n <namespace> -l app=<backstage-label> -o wide
kubectl get deployment <backstage-deployment> -n <namespace> -o wide
kubectl describe deployment <backstage-deployment> -n <namespace>
kubectl get events -n <namespace> --sort-by=.lastTimestamp
~~~

Inspect individual Pod logs filtered by plugin or database messages:

~~~bash
kubectl logs <pod-name> -n <namespace> --since=30m
kubectl logs <pod-name> -n <namespace> --previous
~~~

If Pods have multiple containers, specify the container. Avoid pasting secrets or full connection strings into shared tickets/logs.

### 3.2. Identify Release and Replicas

Record:

- Image digest and Backstage version.
- Enabled plugins/modules list.
- Config revision and secret version reference.
- Desired/ready/available replicas.
- HPA current/desired replicas.
- When new Pods started booting.
- Which Pods are running migrations or recurring tasks.

When new Pods spawn concurrently, pool connections surge before old Pods terminate. Correlate rollout timelines with connection counts.

### 3.3. Inspect Resource Utilization

~~~bash
kubectl top pods -n <namespace>
kubectl top nodes
kubectl get hpa -n <namespace>
~~~

Low CPU does not prove the database is healthy. A backend blocked waiting on connections or locks consumes minimal CPU while causing API timeouts. Inspect both pool metrics and database activity.

## 4. Diagnosing Database Migrations

Migrations evolve data structures so new plugin versions can run. When a migration fails, verify whether it started, whether transactions remain active, whether the schema changed partially, and whether older versions still use that database.

### 4.1. Inspect Migration History

Knex usually tracks migration history in a metadata table commonly named `knex_migrations` with a lock table `knex_migrations_lock`; exact names/schemas vary by config. A database may hold separate migration tables per plugin or client.

Determine first:

- Which database and schema the plugin uses.
- Actual migration table name.
- Most recent recorded migration.
- Which migration files are pending.
- Whether a migration process is actively running.
- Whether logs identify a specific failing migration step.

Never manually edit the migration table to mark a migration as applied. Doing so tricks code into assuming the schema is ready even though DDL never completed.

### 4.2. Common Causes of Migration Failures

| Cause | Symptom | How to Verify |
|---|---|---|
| Missing DB credentials/permissions | Permission denied, auth failed | Role grants, secret references, DB logs |
| Schema/table already exists | Duplicate relation/column | Compare actual schema vs. migration history |
| Migration lock | Hangs or reports migration running | Lock table and active transactions |
| Long-running DDL | Prolonged startup, lock waits | `pg_stat_activity`, `pg_locks`, query age |
| DB connections exhausted | Fails to acquire connection before migrating | Pool metrics and DB connection counts |
| Incompatible with older version | APIs fail during mixed-version rollout | Inspect DDL and queries of old/new versions |
| Non-idempotent migration | Retries cause duplicates or corrupted data | Read migration code and schema state |
| Insufficient disk/IO | Disk full, write failure, DB restarts | Storage metrics and database logs |

### 4.3. Inspect PostgreSQL Activity

The queries below are read-only inspection examples. Run with a role permitted to view activity; do not use these to terminate sessions.

~~~sql
SELECT
  application_name,
  state,
  wait_event_type,
  wait_event,
  count(*) AS connections
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type, wait_event
ORDER BY connections DESC;
~~~

Find long-running active queries:

~~~sql
SELECT
  pid,
  usename,
  application_name,
  state,
  wait_event_type,
  wait_event,
  now() - query_start AS query_age,
  left(query, 300) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND state <> 'idle'
ORDER BY query_start
LIMIT 30;
~~~

Query text may contain sensitive data. Save only masked excerpts or needed metadata.

### 4.4. Inspect Locks

~~~sql
SELECT
  a.pid,
  a.application_name,
  a.state,
  a.wait_event_type,
  a.wait_event,
  now() - a.query_start AS query_age,
  left(a.query, 200) AS query_sample
FROM pg_stat_activity a
WHERE a.wait_event_type = 'Lock'
ORDER BY a.query_start;
~~~

To inspect blocker/waiter relationships, you can use `pg_blocking_pids(pid)`:

~~~sql
SELECT
  pid AS waiting_pid,
  pg_blocking_pids(pid) AS blocking_pids,
  application_name,
  now() - query_start AS wait_age,
  left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE cardinality(pg_blocking_pids(pid)) > 0;
~~~

If an older PostgreSQL version lacks functions/expressions used here, adapt to your active version. The goal is identifying waiting vs. blocking sessions; never terminate sessions without sufficient evidence.

### 4.5. Stale Migration Lock Held

A migration can be interrupted when a Pod is killed, a node loses connectivity, or a process times out. Lock records may persist depending on transaction and migration mechanics.

Procedure:

1. Identify which Pod/process started the migration.
2. Check whether that process is still alive.
3. Check active DB transactions and locks.
4. Read migration logs to identify the last completed step.
5. Verify actual schema vs. migration history.
6. Release locks only via migration-framework-supported mechanisms once certain no migration owner remains running.
7. Re-run using a tested release workflow.

Never delete rows in `knex_migrations_lock` merely to unblock startup. If a migration process is still running, clearing the lock lets a second migration run concurrently and corrupt the schema.

### 4.6. Migration Partially Modified Schema

Some PostgreSQL DDL statements run inside transactions, yet not every operation or migration shares identical semantics. Migrations can span multiple steps, call external APIs, or execute long backfills.

Before retrying:

- Compare actual schema against pre/post states of each step.
- Identify which operations committed.
- Verify whether the migration can rerun safely.
- Check whether manual repair/separate backfills are needed.
- Take backups or confirm point-in-time recovery before risky edits.

Never auto-retry a migration without knowing whether it is idempotent.

## 5. Designing Safe Migrations for Multi-Replica Deployments

During Rolling Updates or Blue-Green deployments, old and new code versions access the database concurrently. Migrations must keep both versions functional during the transition window.

### 5.1. Expand-and-Contract

A safe pattern typically splits into three phases:

**Expand**

- Add new tables/columns/indexes non-destructively so old versions keep working.
- Keep existing fields and contracts intact.
- Create indexes using production-safe approaches.

**Migrate/Deploy**

- Deploy code capable of reading both old and new schemas.
- Backfill data in bounded batches with checkpoints and rate limits.
- If dual-writing, add reconciliation and divergence detection.
- Cut over read paths via feature flag once new data is trusted.

**Contract**

- Verify no active instances/plugins/jobs still reference old fields.
- Stop dual-writes and observe over a safe soak period.
- Drop old fields/indexes in a separate subsequent release.

Never combine expand and destructive contract in the same release while old versions remain running.

### 5.2. Indexes and Long-Running DDL

Creating indexes on large tables can acquire locks or saturate IO. In PostgreSQL, `CREATE INDEX CONCURRENTLY` reduces blocking compared to standard index creation, though it carries constraints—such as not running inside a transaction block and potentially leaving invalid indexes on failure. Use it only when your migration framework and release process support it.

Measure:

- Table/index sizes.
- DDL duration in staging with production-like data.
- Lock modes and lock durations.
- WAL growth, replication lag, and disk headroom.
- Impact on query latency.

### 5.3. Data Backfills

Backfills require:

- Bounded batch execution.
- Checkpoints for resumption.
- Idempotency.
- Throttling driven by DB load and replication lag.
- Progress metrics and failed-record counts.
- Safe pause/stop controls.
- Reconciliation before switching read paths.

Never run full-table backfills inside every backend replica's startup sequence. Use a dedicated coordinated job or controlled migration runner.

### 5.4. Migration Ownership

Every migration should specify an owner/plugin, purpose, expected duration, lock/transaction behavior, compatibility notes, and recovery plan. Avoid having multiple services or plugins modify the same table without explicit contracts and ownership.

## 6. Diagnosing Connection Pools

A pool keeps connections open for reuse rather than opening a new connection per request. Undersized pools queue requests; oversized pools exhaust DB connections or increase contention.

### 6.1. Pool Exhaustion Symptoms

- API latency climbs even while backend CPU remains low.
- Logs report timeouts acquiring connections.
- Pending acquires grow while free connections drop to 0.
- Query execution times look normal, yet requests stall before queries start.
- Database connection counts approach cluster limits.
- Scaling backend replicas causes the DB to refuse connections.

### 6.2. Calculating the Connection Budget

Estimate maximum connections:

\[
C_{total}\approx R\times\sum_{p=1}^{P}PoolMax_p+C_{other}
\]

Where:

- \(R\): maximum backend replicas (including rollout surge).
- \(P\): number of independent pools/database clients per replica.
- \(PoolMax_p\): max connections configured for pool \(p\).
- \(C_{other}\): migration jobs, scheduled workers, admin access, monitoring, and other services.

This serves as a planning upper bound; actual usage depends on which plugins initialize database clients and whether they share pools. Inspect actual configuration rather than multiplying plugin counts blindly if they share a client.

Example: 4 replicas, each opening two independent pools sized at max 8 and 5, plus 12 connections reserved for jobs/monitoring:

\[
C_{total}\approx4\times(8+5)+12=64
\]

If a rollout adds 2 surge replicas, peak demand can reach:

\[
C_{surge}\approx6\times13+12=90
\]

The database must reserve headroom for admin operations, failover, backups, and other workloads. Never set total `pool.max` equal to 100% of `max_connections`.

### 6.3. Smaller Pool or Larger Pool?

| Adjustment | Benefit | Risk |
|---|---|---|
| Increase `pool.max` | Reduces wait time if DB has spare capacity | Increases connections, memory, and DB contention |
| Decrease `pool.max` | Protects DB, caps open connections | Longer request queueing under high concurrency |
| Scale up backend replicas | Increases request throughput | Multiplies pools and scheduled tasks |
| Scale down replicas | Lowers total connections | Reduces app capacity and may raise latency |
| Add PgBouncer | Multiplexes client connections per pooling mode | Session semantics, prepared statements, and transaction behavior must be verified |

Pools are only one slice of end-to-end capacity. Enlarging pools will not speed up queries if the real bottleneck is DB CPU, locks, IO, or query plans.

### 6.4. Metrics to Monitor

Track on both backend and database:

- Pool used/free/pending.
- Acquire wait duration and acquire timeout counts.
- Connection creation/destruction rates.
- Query duration and transaction duration.
- Active/idle/`idle in transaction` connections.
- Database `max_connections` utilization.
- Lock waits, deadlocks, and slow queries.
- Backend request concurrency and queues.

If the framework does not expose pool metrics natively, add instrumentation at the database client or pool wrapper compatibly with your Backstage version. Never infer pool exhaustion solely from PostgreSQL connection counts.

## 7. Finding Connection Leaks and Long-Held Connections

Connection leaks occur when code acquires a connection/transaction and fails to release it across every success/error path. Other cases are not true leaks, but long transactions, slow queries, or tasks holding connections open while awaiting external APIs.

### 7.1. Indicators

- Active connections climb steadily over time.
- Pool `used` fails to return to baseline when traffic drops.
- Long-lived `idle in transaction` sessions persist.
- One plugin holds far more connections than others.
- Issue began right after deploying a new code path or scheduled task.

### 7.2. Common Causes

- Missing commit/rollback inside `finally` blocks.
- Awaiting external API calls while holding open transactions.
- Unclosed cursors/streams.
- Queries missing timeouts.
- Concurrent tasks holding multiple connections simultaneously.
- Retries piling up waiting transactions.
- Hung backend processes holding open DB sockets.

### 7.3. Transaction Handling Principle in Code

~~~typescript
async function updateCatalogEntity(db, entity) {
  const trx = await db.transaction();
  try {
    await trx("entities")
      .where({ entity_id: entity.id })
      .update({ data: entity.data });
    await trx.commit();
  } catch (error) {
    await trx.rollback();
    throw error;
  }
}
~~~

This illustrates transaction lifecycle hygiene. In real code, prefer the transaction helper/API of your database client and ensure rollback errors never mask the original exception. Avoid slow network calls or large file processing inside database transactions unless strictly required.

### 7.4. Inspecting Idle Transactions

~~~sql
SELECT
  pid,
  application_name,
  usename,
  state,
  now() - xact_start AS transaction_age,
  now() - state_change AS state_age,
  wait_event_type,
  wait_event
FROM pg_stat_activity
WHERE datname = current_database()
  AND state = 'idle in transaction'
ORDER BY xact_start;
~~~

An `idle in transaction` session can hold locks and block vacuum cleanup. Identify the owner and associated request/task before terminating anything.

### 7.5. When to Terminate Connections

Consider `pg_cancel_backend` or `pg_terminate_backend` only when:

- PID and owner are positively identified.
- Rollback behavior and committed side effects are understood.
- Impact on active requests/tasks is assessed.
- Approval is granted per incident procedure.
- A post-termination verification plan exists.

Prefer canceling a query before terminating a session when appropriate. Never terminate all idle connections or all sessions for a plugin blindly to free pool slots; mass termination triggers reconnect storms.

## 8. Investigating Duplicate Recurring Tasks

The Backstage backend registers scheduled tasks to sync the catalog, check integrations, or run periodic maintenance. When running multiple backend replicas, understand which scope each task uses.

### 8.1. Local vs. Global Scope

A `local` task typically runs on every backend instance that registered it. With 4 replicas, the same local task can fire 4 times per interval. A `global` task is designed to run once per schedule across the backend cluster via scheduler coordination.

Exact scheduler APIs and semantics vary across Backstage versions and `@backstage/backend-tasks` packages. Verify package version, scheduler config, and API docs before changing scope.

### 8.2. Duplicate Task Symptoms

- Logs for the same task name appear nearly simultaneously across multiple Pods.
- Catalog refreshes or imports run multiple times.
- DB queries/QPS scale linearly with replica count.
- External API rate limits are hit.
- Multiple jobs process the same entity or emit duplicate notifications.
- Task duration lengthens and runs overlap.

### 8.3. Track Task Identity

Every execution should log:

- Task name and unique task execution ID.
- Backend instance/Pod identity.
- Scheduler scope.
- Scheduled time, actual start, and end times.
- Duration, outcome, and retry count.
- Processed batch/checkpoint or resource range.
- Lock/lease owner if using distributed coordination.

Never use the task name as the execution ID, because every run shares the same name.

### 8.4. Global Scheduler Does Not Replace Idempotency

Global scope reduces multi-replica concurrency per scheduler contract, yet it cannot guarantee strictly once-only external side effects. A process can disconnect after firing an outbound call before recording completion; schedulers can retry or leases can expire.

Design tasks to be **at-least-once safe**:

- Idempotency keys per task and resource.
- Upserts or compare-and-set instead of blind inserts.
- Batch-level checkpoints.
- Unique constraints protecting critical side effects.
- Outbox/inbox patterns or event deduplication.
- Bounded retries with backoff.

### 8.5. Task Overlap

If a task takes 20 minutes while scheduled every 10 minutes, the next run may start before the prior finishes unless the scheduler/runner blocks overlap. Apply one or more safeguards:

- Set frequency larger than expected duration with safety margin.
- Set task-appropriate timeouts.
- Enforce overlap guards/leases.
- Process small checkpointed batches.
- Skip or cancel new triggers while an active run persists.

Do not set overly short timeouts just to avoid overlap; killing tasks mid-batch leaves partial state unless fully idempotent.

### 8.6. Scheduled Task Example

~~~typescript
const taskRunner = scheduler.createScheduledTaskRunner({
  frequency: { minutes: 30 },
  timeout: { minutes: 10 },
  initialDelay: { seconds: 20 },
  scope: "global",
});

await taskRunner.run({
  id: "catalog-reconciliation",
  fn: async () => {
    await reconcileCatalogInBatches();
  },
});
~~~

This snippet illustrates the API for certain Backstage versions; check exact signatures, scope enums, and lifecycle registration in your installed packages. Task handlers still require idempotency, checkpoints, and metrics. Never set `scope: "global"` and assume external side effects are automatically exactly-once.

## 9. Scheduled Tasks vs. Kubernetes CronJobs

Some jobs belong inside Backstage's scheduler; standalone, long-running, or resource-isolated jobs may fit Kubernetes CronJobs or queue systems better.

### 9.1. When to Use Backstage Scheduler

Fits tasks that:

- Tie closely to plugin/backend lifecycles.
- Reuse plugin services or database clients.
- Need execution within the same runtime.
- Can leverage configured scheduler coordination.

### 9.2. When to Use Kubernetes CronJob

Fits tasks that:

- Package cleanly as standalone processes/jobs.
- Need isolated resource limits and lifecycles.
- Benefit from Kubernetes scheduling and retries.
- Access databases/APIs via a dedicated identity.

Example:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: backstage-catalog-audit
  namespace: developer-portal
spec:
  schedule: "17 * * * *"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 300
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 900
      template:
        spec:
          restartPolicy: Never
          containers:
            - name: audit
              image: registry.example.test/backstage-maintenance@sha256:REPLACE_WITH_DIGEST
              args: ["catalog-audit"]
              resources:
                requests:
                  cpu: 100m
                  memory: 256Mi
                limits:
                  cpu: 500m
                  memory: 512Mi
~~~

Substitute verified image digests and commands. `concurrencyPolicy: Forbid` prevents a CronJob controller from launching a new Job while a prior Job from that same CronJob remains active; it does not prevent duplicate side effects caused by Job retries, controller outages, or a second CronJob. Logic must remain idempotent.

### 9.3. Never Schedule the Same Job in Two Places

Registering a task inside Backstage while also deploying a CronJob for the same work creates two independent schedulers. Document one system of record for the schedule and disable the duplicate mechanism. Before migrating schedules, let active runs finish and verify checkpoints.

## 10. Incident-Specific Recovery Workflows

### 10.1. Database Unreachable

1. Verify endpoint, DNS, port, TLS, and network path from backend to DB.
2. Check secret references and credential rotation; never print passwords.
3. Check DB health, failover events, maintenance windows, and connection limits.
4. Confirm backend retries apply exponential backoff and jitter.
5. Restore network/credentials/DB per infrastructure runbook.
6. Restart backends in batches only if stale connections fail to recover automatically.
7. Verify API, pool, and plugin health.

### 10.2. Too Many Connections

1. Measure connections by `application_name`/user/database.
2. Compare against replica count and sum of `pool.max`.
3. Check surge Pods, autoscalers, and task workers.
4. Distinguish idle, active, and `idle in transaction`.
5. Reduce concurrency or scale backend down deliberately if DB is saturated.
6. Tune `pool.max` only after recalculating the total connection budget.
7. Evaluate PgBouncer if compatible with driver and transaction semantics.
8. Monitor connection counts post-recovery.

### 10.3. Hung Migration

1. Pause rollouts if new Pods continue booting and firing migration attempts.
2. Identify migration owner and active DB sessions.
3. Check locks, DDL duration, disk/IO, and schema state.
4. Verify whether any old Pod/process is still executing the migration.
5. Assess transaction state/partial schema changes.
6. Use migration framework/runbooks to resume or repair.
7. Verify migration history matches actual schema before resuming rollout.

### 10.4. Duplicate Recurring Tasks

1. Record task ID, Pod identity, scope, and timestamps.
2. Pause promotions or stop redundant replica registrations in a controlled way.
3. Identify committed side effects and doubly processed resources.
4. Reconcile data via idempotency keys/checkpoints.
5. Switch to global coordination or a single authoritative scheduler where appropriate.
6. Confirm overlap disappears and metrics normalize.

### 10.5. Task Timeouts and Backlogs

1. Measure task duration, frequency, and queue/backlog depth.
2. Identify slow batches or slow dependencies.
3. Check pool waits and DB locks.
4. Reduce batch sizes or concurrency.
5. Add checkpoints to support resume.
6. Increase timeouts only when work is bounded and measured.
7. Never scale up task worker replicas when the database is the bottleneck.

## 11. Safe Configuration and Deployment

### 11.1. Sample PostgreSQL Config

~~~yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}
      database: ${POSTGRES_DB}
      ssl:
        rejectUnauthorized: true
    pool:
      min: 2
      max: 10
~~~

This is a conceptual snippet. Check config schemas for your Backstage version and database client; TLS/SSL and pool options vary by driver or managed database. Provide passwords via secret managers/Secrets and never commit secrets to repositories.

### 11.2. Readiness and Startup

Backend readiness should reflect ability to serve core APIs without marking all replicas `NotReady` merely because a non-critical background task blipped. Startup probes need sufficient headroom for plugin initialization and startup-bound migrations.

Never inflate probe timeouts to hide hung migrations. If migrations run as a dedicated release step, readiness should reflect schema compatibility and deployment workflows must finish migrations before routing traffic to new schema consumers.

### 11.3. Rolling Updates and Connection Surges

During deploys:

- Budget pools for `maxReplicas + maxSurge`.
- Reserve connections for migration jobs, tasks, and admin access.
- Allow old Pods enough grace period to drain active requests/tasks.
- Prevent all replicas from reconnecting simultaneously after DB failovers.
- Use exponential backoff with jitter.
- Validate global task coordination across mixed-version windows.

### 11.4. Pre-Deploy Migrations

If plugins/frameworks run migrations during backend initialization, understand their locking and concurrency behavior. If using a separate migration job:

1. Job must run the exact pinned artifact/migration bundle.
2. Enforce a single migration owner at any time.
3. Grant minimal required DB permissions.
4. Enforce clear timeouts, logs, and status reporting.
5. Ensure migrations remain backward-compatible with running versions.
6. Route traffic to new backends only after schema gates pass.

Never create an external migration job if Backstage/plugins still auto-run the same migrations uncoordinated; doing so introduces dual migration owners.

## 12. Observability and Alerting

Effective dashboards align backend, pool, database, and task metrics on a single timeline.

### 12.1. Backend

- Request rate, error rate, and p95/p99 latency.
- Startup duration and readiness transitions.
- Pod restarts/OOMs/CPU throttling.
- Plugin initialization durations.
- Release ID, image digest, and config revision.

### 12.2. Connection Pool

- Active/idle/free/pending connections.
- Acquire wait p95/p99.
- Acquire timeout counts.
- Connection create/destroy rates.
- Transaction duration and query duration.
- Per-plugin/database-client pool metrics where available.

### 12.3. Database

- Total connections vs. `max_connections`.
- Active, idle, and `idle in transaction`.
- Lock waits, deadlocks, and long-running transactions.
- CPU, memory, IO, free disk, and replication lag.
- Slow queries and query plan regressions.
- Migration history/lock states.

### 12.4. Recurring Tasks

- Task execution count by task name/scope/instance.
- Start/end/duration and outcome.
- Missed schedules, retries, timeouts, and overlaps.
- Task backlog/checkpoints.
- Duplicate side effects or deduplication counts.
- Last successful run and staleness age.

### 12.5. Behavior-Driven Alerts

Examples:

- Pool `pending` climbs steadily and acquire timeouts exceed thresholds.
- Database connection utilization nears allocated budget.
- `idle in transaction` sessions persist past limits.
- Migrations remain incomplete past expected window.
- Tasks designed as global run concurrently on multiple replicas.
- Tasks miss last-success SLA windows.
- Queues/backlogs grow while throughput drops.

Base thresholds on measured baselines and SLOs. Never hardcode a single static connection alert across all environments.

## 13. Production Runbook: Migrations, Pools, and Recurring Tasks

### 13.1. Containment

1. Open an incident, recording release ID and start time.
2. Identify affected plugins/APIs/tasks.
3. Pause rollouts or stop scaling up replicas if doing so adds connection pressure.
4. Keep healthy backend replicas serving if SLO allows.
5. Never delete migration locks, drop schemas, or mass-terminate sessions.
6. Preserve logs, task execution IDs, and DB evidence.

### 13.2. Triage

1. If connection refused: check network, TLS, credentials, and DB availability.
2. If pool acquire timeout: inspect pool used/pending and DB activity.
3. If migration lock: identify migration owner, transactions, and schema state.
4. If duplicate task: compare scope, instance IDs, and execution IDs.
5. If slow task: check overlaps, DB queries, dependencies, and batch sizes.
6. If single plugin fails: inspect that plugin's DB/schema/config.

### 13.3. Recovery

1. Restore DB/network/credentials or clear identified bottleneck with its owner.
2. Resume/repair migrations via supported framework tools and procedures.
3. Tune pools/concurrency within budget.
4. Consolidate recurring tasks onto a clear scheduler/coordination model.
5. Resume rollouts in controlled batches.
6. Run smoke tests across Software Catalog, Scaffolder, and affected plugins.
7. Verify tasks no longer duplicate and last-success timestamps advance.

### 13.4. Verification

- Schema version matches and migration history aligns with actual schema.
- Zero ownerless migration locks remain.
- Connection usage stays under budget with headroom.
- Pool pending/acquire timeouts return to baseline.
- API latency/errors meet SLO.
- Scheduled tasks execute once per intended scope.
- Task idempotency/reconciliation detects no abnormal duplicates.
- Old and new Pods remain compatible throughout rollouts.
- Backup/PITR verification and audit evidence preserved.

## 14. Practice Lab: Simulating Backstage Database Incidents

Execute in local/staging environments with disposable test databases. Never run destructive migrations or kill connections in production.

### Part A — Migrations

1. Identify the database client, plugin databases, and migration mechanism in the lab Backstage setup.
2. Record initial migration history and schema.
3. Add a simple additive migration in a test plugin.
4. Deploy one replica and observe migration logs.
5. Scale backend to multiple replicas and observe database client initialization.
6. Simulate a slow or failing migration in a disposable environment.
7. Query `pg_stat_activity`, locks, and migration metadata.
8. Restore schema/migration state using framework-supported steps.

### Part B — Connection Pools

1. Record pool `min`/`max` and backend replica count.
2. Calculate the connection budget for steady state and rollout surge.
3. Generate controlled read load in staging.
4. Monitor pool `pending`, acquire wait, and DB connections.
5. Simulate slow queries or held transactions in the lab.
6. Distinguish pool wait time from query execution time.
7. Tune concurrency/pools to fit capacity and re-test.

### Part C — Recurring Tasks

1. Create a periodic task that simply logs execution ID and Pod identity.
2. Run the backend with two replicas.
3. Observe `local` task scope and confirm expected execution count.
4. Switch to `global` scope per your active version's API.
5. Simulate a task running longer than its frequency.
6. Add overlap guards/checkpoints/idempotency to the task.
7. Restart one replica mid-execution and observe recovery.
8. Verify the task creates zero duplicate side effects.

### Recording Table

| Scenario | Replicas | Migration/Task State | Pool/DB Metrics | Symptom | Decision |
|---|---:|---|---|---|---|
| Baseline | … | … | … | … | … |
| Startup/migration | … | … | … | … | … |
| Pool pressure | … | … | … | … | … |
| Local task | … | … | … | … | … |
| Global task | … | … | … | … | … |
| Recovery | … | … | … | … | … |

### Completion Criteria

- Identify which plugin/database owns a migration.
- Distinguish migration locks from database connectivity failures.
- Calculate connection budgets including surge replicas.
- Present evidence distinguishing pool exhaustion from connection leaks.
- Explain why `local` recurring tasks run on every replica.
- Design idempotent tasks with overlap protection.
- Recover migrations/tasks through controlled procedures.
- Prove APIs and tasks stabilize post-recovery.

## 15. Dangerous Actions to Avoid

| Action | Why It Is Dangerous | Safe Alternative |
|---|---|---|
| Deleting migration locks immediately | Active migration owner may still be running | Verify process/transactions, then use framework recovery |
| Hand-editing migration history | Schema and history diverge | Repair from migration code and schema evidence |
| Dropping/recreating plugin schemas | Destroys catalog/task/config data | Use backups, restore plans, and compatible migrations |
| Increasing `pool.max` without math | Exceeds DB connection limits | Calculate total pools across replicas/surge/plugins |
| Restarting all backends at once | Reconnect storms and mass task/migration retries | Roll in batches, cap concurrency |
| Terminating all idle sessions | Kills valid transactions or triggers reconnect spikes | Identify specific owners and sessions |
| Running global tasks on every replica | Duplicate side effects and inflated DB load | Global coordination or single scheduler |
| Increasing task frequency during backlogs | Worsens backlogs and pool pressure | Shrink batches, throttle, fix bottleneck |
| Unbounded retries | Amplifies load and prolongs outages | Backoff, jitter, retry budgets, and dead-lettering |

## 16. Operations Checklist

### Before Migrations

- [ ] Identify plugin, database/schema, and migration owner.
- [ ] Read migration code and assess lock/transaction behavior.
- [ ] Verify backups/PITR and restore readiness.
- [ ] Verify backward compatibility with still-running older versions.
- [ ] Measure execution time against production-sized staging data.
- [ ] Enforce a single migration owner per chosen mechanism.
- [ ] Prepare pause, resume, and repair plans.

### Before Scaling or Rolling Out

- [ ] Calculate total connection budget including surge replicas and jobs.
- [ ] Ensure `pool.max` fits within allocated DB capacity.
- [ ] Reserve headroom for failover/admin/monitoring.
- [ ] Configure retries with backoff and jitter.
- [ ] Ensure startup/readiness probes do not mask hung migrations.
- [ ] Verify task scopes and per-replica behaviors.
- [ ] Ensure Pod drains do not interrupt tasks/transactions unsafely.

### Before Enabling Recurring Tasks

- [ ] Choose `local` vs. `global` scope intentionally.
- [ ] Establish one authoritative schedule source.
- [ ] Include execution IDs, owners, and metrics.
- [ ] Make tasks idempotent or deduplicated.
- [ ] Add checkpoints for long batches.
- [ ] Set sensible timeouts and overlap guards.
- [ ] Bound retries with backoff.
- [ ] Implement side-effect reconciliation/compensation where needed.

### Post-Recovery

- [ ] Migration history matches actual schema.
- [ ] No abnormal locks or transactions remain.
- [ ] Pool `pending`/acquire waits return to baseline.
- [ ] DB connection utilization retains headroom.
- [ ] Software Catalog and core plugin APIs work cleanly.
- [ ] Recurring tasks report fresh `last-success` with zero duplicates.
- [ ] SLOs remain stable across a bake window.
- [ ] Incident evidence and follow-ups are preserved.

**Operational Principle:** migrations need a single owner and backward-compatible schemas during mixed-version windows; connection pools must be budgeted across all replicas, plugins, and jobs; recurring tasks need clear scope, idempotency, and overlap controls. When incidents occur, gather migration owner, pool pressure, and task execution evidence before restarting, clearing locks, or altering data.
