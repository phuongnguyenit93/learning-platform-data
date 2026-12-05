# Runbook for Locked Metadata in Spring Batch

## 1. Purpose and Scope

In the **SPRING_BATCH_SCALING_OPERATIONS** module, Spring Batch is scaled to handle high-volume workloads using **multi-threaded steps**, **parallel steps**, **partitioning**, and distributed models. As more jobs, steps, or workers run concurrently, **JobRepository** receives more metadata inserts and updates. If a transaction holds locks too long, multiple launches race on the same JobInstance, connection pools exhaust, or the database runs schema migrations, batch processing can slow down, hang, or fail.

This runbook guides operations **when Spring Batch metadata is suspected of being locked**: detecting, classifying, tracing blocking sessions, containing impact, recovering safely, restarting the right job, and preventing recurrence. The top priority is **preserving metadata and business data consistency**, even if that requires throttling throughput or temporarily pausing new job intake.

After completing this lesson, you will be able to:

- Distinguish **database lock waits**, **deadlocks**, **optimistic locking conflicts**, **JDBC pool exhaustion**, and **MySQL metadata locks (MDL)**.
- Identify blocked jobs/steps/partitions and SQL transactions via logs, metrics, `JobRepository`, and database tools.
- Execute controlled mitigation steps without manually editing `BATCH_*` table statuses.
- Decide whether to **stop, restart, or hold for investigation** based on persisted state and committed side effects.
- Configure alerts and tune configurations when scaling managers/workers to minimize contention.

**Boundary:** This is a runbook for authorized operational environments. The SQL examples below are read-only diagnostics. Any action that terminates transactions/sessions, alters table structures, or edits durable metadata must follow database recovery procedures with impact assessment beforehand.

## 2. "Locked Metadata" Can Mean Different Incidents

In practice, the term **metadata** has at least two meanings:

1. **Spring Batch metadata**: rows in tables such as `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and `BATCH_*_EXECUTION_CONTEXT`. These can experience row-level locks, transaction contention, deadlocks, or optimistic version update failures.
2. **Database metadata lock (MDL)**: a schema/object-level lock inside the database, commonly seen in MySQL when `ALTER TABLE`, `DROP`, or DDL must wait for active transactions. This is **distinct** from row locks inside `BATCH_*` tables.

PostgreSQL also has relation/DDL locks as well as row/transaction locks; always verify the **actual lock type** rather than jumping to conclusions from a table name or a generic "timeout" message.

| Symptom | Possibilities to verify | Distinguishing evidence |
|---|---|---|
| JDBC statement waits then hits lock timeout | Another transaction holds a row/table lock or awaits DDL | Database confirms blocked ↔ blocker, wait event is lock-related |
| Database returns deadlock victim | Two or more transactions form a lock wait cycle | Deadlock log/SQLSTATE and one transaction rolled back by DB |
| Spring Batch reports optimistic locking | `JobExecution`/`StepExecution` version changed before update | Version-related exception; may involve **zero DB lock wait** |
| Acquiring connection hangs then times out | JDBC pool exhausted or DB refuses new connections | High pool pending count; not automatically a row lock |
| Manager fails creating `JobExecution` on duplicate launch | Two launchers racing on the same JobInstance or creation isolation level | Same job name and identifying JobParameters; inspect transaction and exact error |
| MySQL reports "Waiting for table metadata lock" | MDL on table/DDL, sometimes blocked behind a long transaction | `performance_schema.metadata_locks` shows `PENDING` request |
| Worker receives no partition/reply | Broker, routing, timeouts, network, or version mismatch | Zero DB lock evidence even though `JobRepository` has not updated |
| Job remains `STARTED` after process death | Persisted status never transitioned due to crash | Do not assume DB still holds locks; cross-check processes and execution |

**First rule:** prove a blocking session/transaction or recorded deadlock exists. Never use "job is running long" or "metadata unchanged" as sole proof of locking.

## 3. Which Metadata Is Affected?

Spring Batch uses **JobRepository** to store job identity and progress. Table names and definitions may vary by schema prefix or database vendor, yet the core groups include:

| Metadata group | Role | Contention risks |
|---|---|---|
| `BATCH_JOB_INSTANCE` | Identifies a `JobInstance` by job name and identifying `JobParameters` | Concurrent launch races on the same job |
| `BATCH_JOB_EXECUTION` and `BATCH_JOB_EXECUTION_PARAMS` | Execution attempts and job parameters | Failure to create or update executions; delayed status updates |
| `BATCH_STEP_EXECUTION` | Step progress, counts, version, and status | Workers stall updating progress or hit optimistic locking |
| `BATCH_JOB_EXECUTION_CONTEXT` | Persisted job-level state | Restarts cannot read committed state if writes fail |
| `BATCH_STEP_EXECUTION_CONTEXT` | Step/partition checkpoint state | Workers resume at wrong offset if state/transactions diverge |
| Sequences/identity generators | Assign execution IDs per vendor schema | Can become a contention hotspot in certain designs |

When scaling **remote partitioning**, managers and workers typically share the same logical `JobRepository`. Each worker updates its own partition `StepExecution`; increasing partitions and workers raises metadata write frequency. With **multi-threaded steps**, multiple tasks contribute to updating a single `StepExecution`, requiring careful attention to Spring Batch coordination, transactions, and thread safety.

~~~mermaid
flowchart LR
    L[Scheduler / JobLauncher] --> M[Manager Job]
    M --> R[(JobRepository metadata DB)]
    M --> P[Partition requests / broker]
    P --> W1[Worker 1]
    P --> W2[Worker 2]
    P --> WN[Worker N]
    W1 --> R
    W2 --> R
    WN --> R
    W1 --> D[(Business DB)]
    W2 --> D
    WN --> D
~~~

If **business tables** are locked, workers may block inside the writer during the business transaction before updating metadata. If **`BATCH_*`** tables are locked, progress writes or execution creation stall even while the business DB is idle. When both table sets live in the same database, separate them by **exact blocked SQL, transactions, and target objects**, not merely datasource name.

## 4. Decision Flow When an Alert Fires

~~~mermaid
flowchart TD
    A[Alert: hung job, timeout, lock error] --> B[Record job/execution ID and timestamp]
    B --> C{DB has blocked sessions or deadlocks?}
    C -->|Yes| D[Trace blocker, lock type, transaction age]
    C -->|No| E[Check JDBC pool, broker, workers, optimistic versions]
    D --> F{Is blocker a normal transaction about to finish?}
    F -->|Yes| G[Monitor with deadline; throttle incoming load]
    F -->|No or unclear| H[Escalate to DBA and transaction owner]
    G --> I[Locks clear; inspect job state and data]
    H --> I
    E --> I
    I --> J{Is job restartable and state trustworthy?}
    J -->|Yes| K[Restart exact JobInstance; reconcile outputs]
    J -->|No or unclear| L[Preserve state; investigate and recover cleanly]
~~~

This flow **does not automatically authorize** killing sessions or restarting a `STARTED` execution. Safety depends on committed transactions, whether workers are truly alive, message durability, and writer idempotency.

## 5. Incident Timeline Runbook

The windows below are **reference coordination milestones**, not rigid SLAs. For financial workloads or end-of-day batches with strict deadlines, lock down timelines and owners per your SLOs.

| Phase | Actions | Evidence to preserve |
|---|---|---|
| 0–5 min: Detection | Record incident ID, timestamps, job name, `jobExecutionId`, `stepExecutionId`, release, and environment; scope impact | Initial error logs, JDBC and DB metrics, job status |
| 5–15 min: Classification | Inspect blocked/blockers, transaction age, affected tables, pool pending, broker backlog, worker heartbeats | Waiting SQL, sessions, lock modes, timestamps, traces |
| 15–30 min: Containment | Throttle/pause new launches or saturating retries; contact blocker owner/DBA; identify in-flight commits | Running job/partition counts, transaction states, action log |
| After locks clear | Confirm `JobRepository` updates normally, failed transactions rolled back, classify `FAILED`/`STOPPED`/`STARTED` | Persisted status per execution and target outputs |
| Recovery | Restart once prerequisites hold; reconcile records and side effects; ramp load gradually | Reconciliation results, post-recovery metrics, timeline |
| Post-incident | Root-cause analysis; tune concurrency/transactions/isolation/queries/alerts | RCA, tested changes, updated runbook |

Throughout the incident, status updates to operations should answer: **which jobs are impacted, how much data has committed, who/what transaction is blocking, which actions are authorized, and what criteria allow reopening load**.

## 6. Collecting Evidence Without Perturbing State

### 6.1. On Spring Batch and the application

At minimum, collect:

- Job name, **identifying `JobParameters`**, `JobInstance` ID, `JobExecution` ID, `StepExecution` ID, and partition/worker name.
- `BatchStatus` and `ExitStatus`, start/end/last-updated times, **commit/rollback** counts, and read/write/filter/skip counts.
- Exception chains and SQLSTATE/vendor error codes, datasource/connection pool names, and timestamps of statement timeouts or deadlocks.
- Application/JDK/Spring Batch versions, manager/worker replica counts, and task executor, grid size, chunk size, and concurrency configs.
- Active/pending/idle JDBC connections, connection acquire times, CPU, GC, queue depth, broker lag, and retry rates.
- Logs carrying correlation IDs across manager → worker → `JobRepository`; avoid logging full `JobParameters`, `ExecutionContext`, or payloads if they contain sensitive data.

If Actuator/Micrometer is enabled, inspect datasource pool, transaction, JVM, and Spring Batch metrics. Metric names and tags vary by version; never conclude locking solely from high pool utilization.

### 6.2. On the database

Collect within the **same time window**:

1. **Blocked** sessions and **blocking** sessions, along with SQL and transaction state.
2. Lock types, objects (table/index/row/transaction), and wait start times.
3. Long-lived transactions, especially **`idle in transaction`** sessions.
4. Deadlock/lock-timeout counters, replication lag, CPU/I/O, and connection utilization.
5. Whether the blocker originates from **batch**, another application, a DBA query, or migration/DDL.

**Mind permissions and sensitive data:** Diagnostic views may require dedicated monitoring roles. SQL text can contain sensitive literals; share sanitized outputs only. Capture via read-only queries scoped tightly by time window and database.

## 7. Diagnostics on PostgreSQL

### 7.1. Finding blocked and blocking sessions

The example below reads system views only and uses **`pg_blocking_pids`** to find PIDs holding or ahead in the lock queue:

~~~sql
SELECT
    waiting.pid                  AS waiting_pid,
    waiting.application_name     AS waiting_app,
    waiting.state                AS waiting_state,
    waiting.wait_event_type,
    waiting.wait_event,
    waiting.query_start          AS waiting_query_start,
    blocker.pid                  AS blocker_pid,
    blocker.application_name     AS blocker_app,
    blocker.state                AS blocker_state,
    blocker.xact_start           AS blocker_xact_start,
    blocker.wait_event_type      AS blocker_wait_type,
    waiting.query                AS waiting_sql,
    blocker.query                AS blocker_last_sql
FROM pg_stat_activity AS waiting
CROSS JOIN LATERAL unnest(
    pg_blocking_pids(waiting.pid)
) AS blocking_pid(pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = blocking_pid.pid
WHERE waiting.datname = current_database()
ORDER BY waiting.query_start NULLS LAST;
~~~

**How to read it:**

- **`waiting_pid`** is the blocked session; **`blocker_pid`** is the blocking session. A waiting session can have multiple blockers.
- An unusually old **`blocker_xact_start`** suggests a long lock-holding transaction; **`idle in transaction`** warrants immediate inspection.
- **`waiting_sql`** shows whether the stalled statement touches `BATCH_*` or business tables. Seeing `BATCH_*` in another unrelated query is insufficient to conclude a metadata lock.
- **`blocker_last_sql`** is only the session's current/most recent query in the view—**not necessarily the statement that acquired the lock**. Correlate transaction history/logs/traces before assigning blame.
- Visibility of other sessions' full SQL depends on DB roles/settings; missing SQL text does not prove no blocker exists.

In PostgreSQL, waiting on **`transactionid`** can also stem from a row lock; do not expect `BATCH_*` table names to appear directly in every lock view. Dig into **`pg_locks`**, relation OIDs, and transaction timelines with a DBA if needed.

### 7.2. Inspecting long-running transactions

~~~sql
SELECT
    pid,
    application_name,
    state,
    xact_start,
    now() - xact_start AS transaction_age,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start ASC
LIMIT 30;
~~~

Long sessions are **not automatically buggy**. A transaction may be performing legitimate heavy work, especially when committing or scanning large volumes. Check owner, business transaction, permissions, and state before intervening.

### 7.3. Deadlock evidence

Databases normally detect and break deadlock cycles by rolling back one transaction. When Java logs report a deadlock, combine SQLSTATE, PostgreSQL logs, and transaction timelines to distinguish a **true deadlock** from long lock waits. A deadlock already resolved by the DB may **no longer appear** in a `pg_stat_activity` snapshot taken afterward.

Never hammer an overloaded database with expensive diagnostic queries in a tight loop. Prefer a few timestamped snapshots alongside pre-collected DB metrics.

## 8. Diagnostics on MySQL 8+

### 8.1. Row lock waits on JobRepository tables

With InnoDB/MySQL 8 and Performance Schema tables enabled, query **`data_lock_waits`** and **`data_locks`**:

~~~sql
SELECT
    req.ENGINE_TRANSACTION_ID AS waiting_trx,
    blk.ENGINE_TRANSACTION_ID AS blocking_trx,
    req.OBJECT_SCHEMA          AS object_schema,
    req.OBJECT_NAME            AS object_name,
    req.LOCK_TYPE              AS waiting_lock_type,
    req.LOCK_MODE              AS waiting_mode,
    blk.LOCK_MODE              AS blocking_mode,
    req.LOCK_STATUS            AS waiting_status,
    blk.LOCK_STATUS            AS blocking_status
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS req
  ON req.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blk
  ON blk.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID
ORDER BY req.OBJECT_SCHEMA, req.OBJECT_NAME;
~~~

If **`object_name`** points to `BATCH_JOB_EXECUTION` or `BATCH_STEP_EXECUTION`, Spring Batch metadata is experiencing row lock waits. Trace the transactions and SQL statements of the involved threads with proper monitoring access. If `performance_schema` is disabled or restricted, ask a DBA to run equivalent diagnostics instead of guessing.

### 8.2. MySQL metadata locks (MDL) on objects

If the error explicitly says **"Waiting for table metadata lock"**, inspect **`metadata_locks`** (distinct from `data_locks`):

~~~sql
SELECT
    OBJECT_TYPE,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    LOCK_TYPE,
    LOCK_DURATION,
    LOCK_STATUS,
    OWNER_THREAD_ID
FROM performance_schema.metadata_locks
WHERE OBJECT_SCHEMA = DATABASE()
ORDER BY OBJECT_NAME, LOCK_STATUS, OWNER_THREAD_ID;
~~~

**`PENDING`** typically indicates a statement waiting for MDL—such as a migration trying to `ALTER` a table held by an active transaction; **`GRANTED`** locks must be traced back to owner threads and transactions to locate the true blocker. Never treat every `GRANTED` row as a bug, and never blindly kill sessions from this list.

If `JobRepository` schema migrations are running while batches are active, you may need to **quiesce/drain workloads**, then finish the migration per an approved plan. The lock stems from DDL-transaction interaction, not necessarily a Spring Batch misconfiguration.

### 8.3. SQL dialects and versions

PostgreSQL, MySQL, Oracle, and SQL Server represent locks, error codes, and isolation levels differently. The examples above are **not cross-database SQL**. On other engines, use their native diagnostic views, internal DBA docs, and read-only privileges.

## 9. Correlating JobRepository to Identify Affected Executions

Once a lock is identified, link it to a **specific execution**. The logical SQL below uses **named bind parameters** for query tools/applications, not commands to paste verbatim into every SQL console:

~~~sql
SELECT
    ji.JOB_NAME,
    je.JOB_INSTANCE_ID,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.START_TIME,
    je.END_TIME,
    je.LAST_UPDATED,
    je.VERSION
FROM BATCH_JOB_EXECUTION AS je
JOIN BATCH_JOB_INSTANCE AS ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.JOB_EXECUTION_ID = :job_execution_id;

SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.JOB_EXECUTION_ID,
    se.STATUS,
    se.START_TIME,
    se.END_TIME,
    se.LAST_UPDATED,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.VERSION
FROM BATCH_STEP_EXECUTION AS se
WHERE se.JOB_EXECUTION_ID = :job_execution_id
ORDER BY se.STEP_EXECUTION_ID;
~~~

If your project uses a **custom table prefix**, distinct schema, or different DB version, substitute object and column names accordingly. Prefer **`JobExplorer`** or existing read-only metadata APIs if direct SQL is outside approved operational workflows.

**Do not look solely at `STATUS = STARTED`.** A `JobExecution` may stay `STARTED` after a crash because it could not update metadata; that does not prove a worker is alive or holding locks. Conversely, a worker may still be applying side effects even when the manager lost contact. Cross-check **live processes, broker in-flight state, DB transactions, timestamps, and checkpoints**.

If `VERSION` keeps incrementing while no session is waiting on locks, you are seeing **concurrent updates / optimistic locking**, not a prolonged DB row lock. Manually editing `VERSION` to bypass the error breaks consistency protections.

## 10. Common Root Causes

### 10.1. Multiple launchers starting the same JobInstance

Two schedulers/managers or replicas calling `JobLauncher` with the **same job name and identifying `JobParameters`** can race to create a `JobInstance`/`JobExecution`. Spring Batch enforces consistency during metadata creation; depending on `JobRepository` configuration, isolation levels for creation can be strict and increase contention.

Do not work around this by injecting a fresh timestamp parameter on each retry: that creates a **new `JobInstance`** and can reprocess the same data twice. Enforce **single launcher / distributed scheduling locks** or clear identity policies, while letting `JobRepository` reject duplicate launches.

### 10.2. Transactions or callbacks holding locks too long

A long transaction can hold locks on metadata rows or business tables, especially when:

- Readers/processors/writers execute slow network I/O **inside** the transaction.
- Oversized chunk sizes create huge transactions with slow commits and expensive rollbacks.
- Listeners or custom components open transactions wrapping external waits.
- Migrations/DDL run concurrently while jobs access affected tables.
- `JobRepository` and business DB share datasources/transactions in ways that prolong resource locks.

Never assume a slow writer method is automatically the **culprit locking `BATCH_*`**: verify the exact lock-acquiring statement and transaction boundary.

### 10.3. Scaling beyond metadata database capacity

As workers, partitions, and concurrent jobs grow:

- `StepExecution` inserts and updates multiply.
- Aggregate connection pools across replicas can exceed DB limits.
- Transactions contend on identical indexes/rows when overlapping jobs or shared states update concurrently.
- Queues and retries build backlogs, unleashing write bursts onto `JobRepository`.

Size executor/task concurrency, **active** partitions, and connection pools alongside DB CPU/I/O. **`gridSize`** does not equal active worker count; what matters is concurrent transactions and metadata update frequency.

### 10.4. Optimistic locking failures

`JobExecution` and `StepExecution` carry a **`version`** column to detect stale state updates. An optimistic lock exception means another thread or process modified the row before an update with the old version was persisted. It does not mean a DB session is holding a pessimistic lock causing a hang.

Optimistic conflicts often appear when apps write custom listeners, update metadata directly, or share non-thread-safe stateful components across threads. Investigate update owners and Spring Batch API usage rather than disabling version checks or forcing direct SQL updates.

### 10.5. Pool exhaustion or locks in another subsystem

If HikariCP/JDBC pools run out of connections, `JobRepository` waits to borrow a connection and looks like "frozen metadata." An AMQP broker, network, or business DB outage can similarly stall workers. Use **active/idle/pending connection** metrics and exact exceptions to separate causes.

## 11. Mitigating Impact During an Incident

Act in order from lowest risk upward:

1. **Throttle new work intake:** pause schedulers/triggers for affected jobs, halt tight retry loops, and lower concurrency that spawns waiting transactions. Record timestamps and pre-change state.
2. **Preserve committed work:** never delete executions, purge queues, or edit `BATCH_*` tables directly.
3. **Verify the blocker:** find the session/transaction, lock type, object, statement, and owner; distinguish normal active transactions from hung ones.
4. **Coordinate with DBA and owners:** if the blocker is likely to commit within an acceptable window, monitor against an agreed deadline. If intervention is needed, authorized owners must evaluate transaction rollbacks, impact on sibling apps, and state recoverability.
5. **Stabilize connections:** remediate DB/broker/network or pool issues at the right layer. Avoid restarting all workers simultaneously right as the DB/broker recovers, which triggers reconnect/retry storms.
6. **Confirm locks cleared:** re-check blocked sessions and metrics; run a safe metadata read or canary before ramping load back up.

**Never default to backend kill/terminate commands** just to "unlock faster." Terminating a session can trigger huge rollbacks, leave business work half-done, or fire duplicate retries. Some blocking sessions belong to other applications sharing the DB; follow incident governance with a DBA.

### Why should you NOT lower isolation mid-outage?

Spring Batch lets you configure **isolation levels for `JobInstance`/`JobExecution` creation**. Lowering isolation alters behavior when multiple launchers race on the same `JobInstance`. That is a **consistency contract change** that must be evaluated per DB vendor, schema, and concurrency model, then tested against race conditions before rollout. Never weaken isolation, disable locking, or drop transactions as an unproven firefighting hack.

## 12. Stop and Restart Decisions Once Metadata Flows Again

After clearing the lock, inspect the **persisted state** of each execution, real progress, and written data:

| State / situation | Handling approach |
|---|---|
| Job still running, metadata updating again, zero blockers | Keep monitoring and reconcile upon completion; prevent duplicate launches |
| Job `FAILED` or `STOPPED`, configured restartable | Verify checkpoints and recovered resources, then restart the **`JobInstance`** via Spring Batch APIs/mechanisms |
| Job `COMPLETED` | Never casually rerun the same data; if reprocessing is needed, use a dedicated workflow |
| Job still `STARTED` yet process died | Assess stale/in-flight state via supported recovery runbooks; **never** force `FAILED` via SQL |
| Job stuck in `STOPPING` | Check live workers/transactions, graceful stop hooks, DB/broker timeouts; stop request may still be draining |
| Job `UNKNOWN` or inconsistent state | Halt automation, inspect commit outcomes, and apply a custom recovery plan |
| Manager died while workers/broker still hold work | Reconcile in-flight workers, acks/replies, and partition states before starting another manager |

**API nuance:** stop requests are **graceful** and do not guarantee instant termination, especially while waiting on DB locks or I/O. Depending on Spring Batch version and tooling, use `JobOperator`/`JobExplorer` and integrated admin controls. Never assume a crash automatically flips an execution to `FAILED` or makes it immediately restartable.

When restarting, preserve the **exact same identifying `JobParameters`** so Spring Batch resumes the right `JobInstance`. Never misuse `RunIdIncrementer` or fresh timestamps to "bypass" `JobExecutionAlreadyRunning` / `JobInstanceAlreadyComplete`.

### Post-recovery reconciliation

Verify at minimum:

- Eligible input count, validly filtered/skipped items, and committed output records.
- Unique business keys and monetary totals/checksums against baselines or sources of truth.
- External side effects outside DB transactions (API calls, exported files, published messages) via idempotency or separate reconciliation.
- Compatibility of `StepExecution` `commitCount`, `rollbackCount`, `writeCount`, and `ExecutionContext` checkpoints with readers/writers.
- Zero missing partitions, stuck jobs, abnormal unacked messages, or runaway retries.

**A `COMPLETED` status alone does not prove data accuracy** if writers were re-invoked after rollbacks, lost replies, or resumed from misaligned checkpoints.

## 13. Preventing Lock Contention When Scaling Workloads

| Improvement area | Recommended actions | What to verify |
|---|---|---|
| Scheduler/launch | Enforce **single launch per `JobInstance`**; coordinate across replicas | Race tests with two launchers firing identical job/params |
| Chunks and transactions | Shorten transactions, keep slow external I/O outside TX, benchmark commit intervals | p95 transaction duration, rollback cost, counts |
| Partitioning | Cap active worker/partition counts; never scale solely via `gridSize` | Metadata write rate and JDBC pending as concurrency rises |
| Connection pools | Sum pools across all instances, reserving capacity for `JobRepository` and other workloads | Pool acquire latency, DB `max_connections`, lock waits |
| Database schema | Use official schema/indexes for your Spring Batch version and vendor; schedule migrations cleanly | Query plans, DDL locks, rollback compatibility |
| Retry/backoff | Classify retryable errors, cap attempts, add backoff and jitter when DB is busy | Zero retry storms or duplicate outputs |
| Telemetry | Correlate job/step IDs with SQL sessions, traces, and release/worker identity | Ability to jump rapidly from alert to blocker |
| Isolation | Preserve required protection; tune only with evidence and concurrent-launch tests | Same `JobInstance` cannot be double-created or corrupted |

### Example: capping load by resource budget

Suppose a deployment runs **2 managers** and **12 worker replicas**, each worker with a max JDBC pool of **10 connections**. If all pools expand simultaneously, workers alone represent **120 potential connections**—before adding connections for managers, `JobRepository`, health checks, and sibling apps sharing the DB. This aggregate can exhaust DB quotas or overload the database even while every individual worker believes its own pool is "sized fine."

An executor configured with a huge queue can buffer hundreds of waiting tasks and unleash a metadata write burst as soon as the DB recovers. Balance **worker concurrency, queue capacity, prefetch, chunk size, and connection pools** against sustainable DB throughput. To scale further, reduce data contention, stagger job schedules, or upgrade infrastructure rather than blindly adding replicas.

## 14. Monitoring and Alert Thresholds

Thresholds must reflect each system's baseline; items below are **policy design examples**, not default Spring Batch SLOs.

| Metric | How to use |
|---|---|
| Blocked sessions and lock wait duration | Detect when blocked session counts climb or waits exceed normal bounds |
| Transaction age and `idle-in-transaction` | Catch long lock-holding transactions and trace to owners |
| Deadlocks/lock timeouts per interval | Spot regressions immediately after deployments or scaling changes |
| JDBC active/pending/acquire latency | Separate connection starvation from database locking |
| Time since last `StepExecution` update | Flag potentially stuck executions for worker correlation |
| `JobExecution`/`StepExecution` long in `STARTED` | Identify jobs exceeding expected duration (not proof of locking) |
| Commit/rollback/retry rates, chunk p95/p99 | Detect contention slowing forward progress |
| Broker in-flight, unacked, queue depth | Check if managers/workers are stalled on messaging rather than DB |
| Metadata DB CPU/I/O | Distinguish global resource exhaustion from a specific blocker |

Example composite alert: **lock wait exceeds SLO for several minutes**, paired with multiple `StepExecution`s showing zero progress and climbing JDBC pending counts. With composite alerts, dashboards must allow drilling down into each dimension separately. Never configure automated restarts or automated session kills off a single alert.

## 15. Staging Incident Drill

**Scenario:** An import job processing 6 million records runs remote partitioning with 16 partitions, 8 concurrent workers, and two manager replicas. Simultaneously, the scheduler fires two launch requests with identical identifying `JobParameters` while a long-running DB transaction holds a lock during metadata updates.

Run a drill in an **isolated test environment** with reconcilable data:

1. Capture baseline metrics from a healthy run: duration, read/write/commit/rollback counts, CPU, DB lock waits, and connection usage.
2. Inject **controlled contention** using a test transaction on test data or simulated duplicate launches; set timeouts and auto-release safeguards—never lock shared production tables.
3. Observe Java/SQLSTATE logs, `pg_stat_activity` or Performance Schema, JDBC pool pending counts, and `StepExecution` states.
4. Follow the runbook to separate: DB lock wait, optimistic version conflict, duplicate job launch, and connection pool exhaustion.
5. Halt extra launches, clear the blocker by ending the **team-owned test transaction**, and verify metadata statements resume cleanly.
6. Inspect whether the execution is `FAILED`/`STOPPED` or still `STARTED`, restart only when prerequisites hold, and confirm no old workers remain writing.
7. Reconcile results by unique business keys, record counts, and monetary totals; prove zero lost or duplicated records.
8. Repeat with lower worker concurrency or coordinated launch schedules; compare lock waits, throughput, rollbacks, and total duration.

### Self-check questions

- Does an **`OptimisticLockingFailureException`** log alone prove `BATCH_STEP_EXECUTION` is experiencing DB row locks? Why or why not?
- In PostgreSQL, what must you verify before terminating a blocker sitting **`idle in transaction`** with a high transaction age?
- Why should two launchers never pass fresh `JobParameters` to "bypass" concurrent execution errors?
- What two distinct questions do MySQL **`metadata_locks`** and **`data_locks`** answer?
- If the manager dies while workers may have committed, what can go wrong if you restart immediately?
- When scaling partitions from 8 to 32 causes both JDBC pending and lock waits to spike, which variables should you adjust/test before raising `max_connections`?

## 16. Incident-Time Checklist

- [ ] Recorded incident ID, environment, job name, identifying parameters, execution ID, release, and failure start time.
- [ ] Distinguished DB row/table lock, DB deadlock, optimistic version conflict, pool exhaustion, MySQL MDL, and broker wait.
- [ ] Captured blocked/blocker PIDs/threads, transaction ages, SQL, lock types, objects, and owners from appropriate DB tools.
- [ ] Identified whether `BATCH_*` or business tables are impacted, checking all applications sharing the DB.
- [ ] Throttled/paused launchers and load-generating retries while preserving job metadata and committed data.
- [ ] Zero direct `UPDATE`/`DELETE` on `BATCH_*`; zero session kills, dropped transactions, or isolation changes without review and sign-off.
- [ ] Verified `JobRepository`, datasources/brokers, manager/worker processes, and in-flight messages once locks cleared.
- [ ] Restarted the exact `JobInstance` once status, checkpoints, and policies allowed; avoided creating duplicates via new `JobParameters`.
- [ ] Reconciled record counts, business keys, external side effects, commits/rollbacks, and all remaining partitions.
- [ ] Ramped load back up cautiously while watching lock waits, JDBC pending, throughput, rollbacks, and queues/retries.
- [ ] Wrote RCA covering root cause, exact SQL/transactions, recovery steps, alert thresholds, and preventive changes.

## 17. Key Takeaways

A **runbook for locked metadata** must begin by **diagnosing the exact type of bottleneck**. Database lock waits, MySQL metadata locks, optimistic version conflicts, and JDBC pool timeouts each demand different remedies. When scaling Spring Batch, multiple managers and workers share `JobRepository`, so raising concurrency must be paired with measuring lock waits, transaction durations, and connection budgets. Preserving committed metadata, isolating the real blocker, shedding intake load, coordinating with DBAs when needed, and then **restarting the right `JobInstance` and reconciling data** forms the core workflow for safe batch recovery.
