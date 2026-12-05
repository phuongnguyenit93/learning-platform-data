# Slow Job Runbook: Controlled Spring Batch Diagnostics and Recovery

## 1. Scenario: The Job Is Still STARTED, Yet the Deadline Is Slipping

A system processes 80 million transactions nightly via Spring Batch. The `reconcileTransactions` job is designed to finish before **06:00**, normally taking 70 minutes. Today at 05:30, `JobRepository` still shows `STARTED`, `READ_COUNT` is creeping upward slowly, several partition workers have not updated for 20 minutes, and message queues are backing up. An operator sees three seemingly simple options:

1. Scale workers from 8 up to 32.
2. Increase `chunkSize` to reduce commits.
3. Stop the job and rerun from scratch.

All three choices can **make the incident worse**. If the business database is lock-contended or out of JDBC connections, adding workers spikes contention; if a chunk is already huge, enlarging chunk size lengthens rollbacks; if data already committed while `JobRepository` or replies lagged behind, starting a fresh `JobInstance` can cause duplicate writes.

A **Slow Job Runbook** is an evidence-driven operational procedure that prioritizes:

- Determining whether the job is genuinely slow or **dashboards/metadata are simply lagging**.
- Determining whether work is **waiting on resources**, actively executing, retrying, or missing replies.
- Protecting **completeness, idempotency, and restartability**.
- Choosing interventions that are **low-risk, measurable, and reversible**.
- Recording root causes, timelines, and safeguards against recurrence.

This lesson belongs to the **Operations** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module focuses on scaling Spring Batch for large data workloads via **multi-threaded steps, parallel steps, partitioning, and distributed processing**, measuring bottlenecks, preserving thread safety, ensuring retry/restartability, and selecting architectures matching real resources. Therefore, this runbook goes beyond sequential batch jobs: it covers **local executors, remote workers, broker request/reply pipelines, databases, and JobRepository**.

### Learning Outcomes

After completing this lesson, you will be able to:

1. Build a **0–5–15–30–60 minute** triage workflow when a `JobExecution` risks breaching its SLA.
2. Accurately interpret `JobInstance`, `JobExecution`, `StepExecution`, `BatchStatus`, and restart attempts.
3. Measure **useful throughput**, pending work, queue wait, worker service time, and reliable ETAs.
4. Query Spring Batch JDBC metadata using read-only SQL without double-counting across restarts.
5. Distinguish bottlenecks across **JDBC pools, DB locks/I/O, CPU/GC, executors, partition skew, brokers, and reply channels**.
6. Decide when to throttle, pause upstream intake, scale, stop/restart, or reconcile for each failure mode.
7. Design alerts, deliberate slow-job chaos drills, and business-correctness verification checklists.

> **Scope:** Spring Batch **5.2.x**, Spring Framework 6.x, Spring Boot 3.x, Java 17+, JDBC `JobRepository`, PostgreSQL, and Micrometer; messaging examples assume JMS/Spring Integration. Adjust SQL and metric names if your application uses custom schema prefixes or different backends. Timestamps, counts, and thresholds in this lesson are **illustrative examples for runbook design**, not measurements from a specific live system.

## 2. Before Acting: Define What "Slow Job" Actually Means

"Slow job" does not solely mean `END_TIME - START_TIME` is large. Distinguish between:

| Phenomenon | Symptoms | Meaning |
| --- | --- | --- |
| **Slow start / admission** | Launch requested, yet no `JobExecution` created or Step has not started | Scheduler/JobLauncher/admission/broker pre-job delay |
| **Slow worker start** | Manager dispatched work, yet partitions/tasks have not started running | Executor queue, broker queue, or worker capacity |
| **Slow processing** | Workers are active, yet read/write commits/s dropped | CPU, GC, DB, reader, remote API, or data skew |
| **Slow completion/accounting** | Workers may have committed, yet manager has not received replies/status | Reply channel, `JobRepository`, or stale metadata |
| **Stalled** | Zero useful progress across multiple intervals requiring investigation | Potential deadlock, hung I/O, lost worker, or stale metadata |
| **Slow recovery** | Job failed and restart/replay takes too long | Checkpoints, retries, DLQ, input snapshot, and RTO |
| **Observability lag** | Business DB advances while metadata/metrics stay flat | Collector lag, replica lag, long chunks, telemetry issues |

### 2.1. SLA metrics that must be locked down upfront

| SLI/SLO | Exact definition | Notes |
| --- | --- | --- |
| **Job deadline** | Elapsed time from scheduler trigger/accepted input to business completion | Does not automatically start at `START_TIME` if scheduler queued |
| **Job wall-clock** | `END_TIME - START_TIME` of a single `JobExecution` | Excludes gaps between restart attempts |
| **Useful throughput** | Count of **unique committed logical operations** per second | Distinct from raw read/write/delivery attempts |
| **Partition completion** | Logical partitions `COMPLETED` / partitions in sealed plan | Differs from % rows when partition sizes vary |
| **Queue start delay** | Manager/executor submit → worker execution start | Not automatically equal to broker queue residence |
| **DB acquire/lock latency** | Waiting for JDBC connections or SQL locks | Workers may look active while making zero item progress |
| **Retry/rollback pressure** | Retries/rollbacks/skips per time window | Gross throughput can rise via replays while useful output stalls |
| **Freshness** | Age of metadata, heartbeats, and ledger snapshots | Stale age does not automatically prove a dead worker |

### 2.2. Operational priorities in strict order

1. **Safety:** never lose work or generate duplicate side effects.
2. **Correctness:** verify data/partition scopes and rollback/restart semantics.
3. **Availability/recoverability:** preserve stop/restart paths and sufficient logs/metadata for triage.
4. **Performance:** raise useful throughput and protect the deadline.
5. **Efficiency:** reduce CPU/DB/broker cost per correct logical operation.

A job reporting **COMPLETED** after silently discarding 30% of messages is not recovery. A job achieving low p99 queue wait by enabling `DiscardPolicy` is not genuine optimization either.

## 3. Quick Runbook: 0–5–15–30–60 Minutes

These windows are **reference operational checkpoints**—adjust them to your real deadlines and RTOs. Investigation does not have to wait for minute 5 or 15 before taking action.

### 3.1. Minutes 0–5: Verify the incident and preserve evidence

1. Capture **jobName, JobInstanceId, JobExecutionId, parameters, manifest/input snapshot, step names**.
2. Confirm **current time**, business deadline, expected remaining work, estimated ETA, and lag relative to a comparable baseline.
3. Check batch status against the **write primary or a read source with known lag**, not solely a cached dashboard.
4. Save a metric snapshot: read/write/commit/rollback/skip counts, active workers, queue depth/age, Hikari pending, DB locks, CPU/GC, broker ready/unacked/DLQ.
5. Check **recent deploys/config changes** (chunk size, pools, worker counts, broker prefetch, queries/indexes, `JobRepository` schema).
6. Never arbitrarily run `UPDATE BATCH_...`, purge queues, bulk-kill workers, or mutate identifying `JobParameters`.
7. If deadline risk is real, declare an incident and designate one coordinating operator so two people do not scale or restart concurrently.

**5-minute output:** incident identity, data freshness, throughput delta, initial failure domain, and decision on immediate admission throttling.

### 3.2. Minutes 5–15: Classify the bottlenecked layer

Check in sequence:

- Does `JobRepository` show **STARTING/STARTED/STOPPING**; which step is slowest?
- Are worker `readCount/writeCount/commitCount` **rising across two snapshots**?
- Are `rollbackCount`, retries, skips, exceptions, or deadlocks climbing simultaneously?
- Are worker threads burning CPU, blocked on JDBC pools, waiting on remote HTTP, blocked on locks, or idle on queues?
- What do executor `activeCount/poolSize/queueSize` and broker **ready/unacked/prefetch/reply pending** show?
- Are partition durations wildly skewed, with one hot partition dominating total runtime?

**15-minute output:** classify as **CPU-bound, DB-bound, queue/admission-bound, skew/ordering-bound, transport/reply-bound, retry-bound, metadata-bound**, or **unknown needing deeper evidence**.

### 3.3. Minutes 15–30: Small reversible intervention, re-measure, protect correctness

Choose **one highly reversible action**:

- Throttle producer admission/in-flight work when DB/broker is saturated.
- Increase concurrency **by one small step** only when downstream shows headroom.
- Lower prefetch or rebalance consumer distribution when client buffering hides backlog.
- Route query/index/lock contention to DB owners authorized to act.
- Stop any **duplicate dispatch** source once manager/worker ownership is verified.
- Isolate poison messages per approved retry/DLQ policy.

Set explicit **abort/rollback thresholds** for the change—such as rising p99 DB lock wait, rising error rates, or falling unique commits/s. Never alter `chunkSize` or partition boundaries mid-execution without understanding the restart contract.

### 3.4. Minutes 30–60: Decide on recovery or controlled continuation

If useful throughput **recovers** and ETA meets the business deadline: keep monitoring and reconcile incomplete/retried work.

If still bottlenecked:

1. Verify **stop/restart eligibility** (restartable Step, intact input snapshot, idempotent writer).
2. Confirm old workers are **stopped/fenced** before reassigning the same scope.
3. Reconcile committed business effects, broker in-flight/replies, and `JobRepository` metadata.
4. Perform stop/restart on the **same JobInstance**, or run compensation/new business run only when genuinely required—never mint a new `JobInstance` just to clear status.
5. Escalate to DB/broker/application owners for unresolved locks/deadlocks, lost replies, or unknown transaction outcomes.

### 3.5. Closing the incident

Close only when:

- Useful business throughput and ETA return within acceptable bounds.
- Zero unaccounted pending logical partitions/chunks remain outside policy.
- `StepExecution`/job records hold valid terminal statuses, or remaining recovery tasks are explicitly owned in a recovery queue.
- Manifest/ledger reconciliation shows zero unauthorized missing or duplicate business effects.
- Changes, measurements, rollback criteria, and root causes/hypotheses are documented.

## 4. Flow Map: At Which Layer Is the Job Slow?

```mermaid
flowchart TD
    S["Slow job / slipping deadline"] --> A{"Are metadata/ledger genuinely fresh?"}
    A -->|"No"| A1["Check collector, replica lag, long chunks, metadata DB"]
    A -->|"Yes"| B{"Are useful commits/s increasing?"}
    B -->|"Yes, but slow"| C{"Are workers busy or waiting?"}
    B -->|"No"| D{"Are pending tasks/queues/retries growing?"}
    C -->|"CPU/GC"| C1["CPU profile, allocations, chunk size, scaling"]
    C -->|"JDBC locks/connections"| C2["Hikari pending, DB locks/queries/transactions"]
    C -->|"One hot partition"| C3["Skew, ordering, range/file distribution"]
    D -->|"Executor queue"| D1["core/max/queueCapacity, admission rate"]
    D -->|"Broker/reply"| D2["ready/unacked/prefetch, reply correlation"]
    D -->|"Rollbacks/retries"| D3["Transient vs permanent errors, bounded retry"]
    D -->|"Unclear"| D4["Thread dumps, spans, worker heartbeats, business audit"]
    A1 --> Z["Pick small action and verify correctness"]
    C1 --> Z
    C2 --> Z
    C3 --> Z
    D1 --> Z
    D2 --> Z
    D3 --> Z
    D4 --> Z
```

**Never deduce root cause solely from `STARTED`:** framework status does not prove forward progress. **Never deduce a dead worker solely from `LAST_UPDATED`:** metadata may not flush mid-way through a long chunk.

## 5. Distinguishing Identity and Attempts Before Running SQL

```mermaid
flowchart TB
    I["JobInstance: importOrders + identifying parameters"] --> E1["JobExecution 901: FAILED"]
    I --> E2["JobExecution 902: STARTED (restart)"]
    E1 --> S11["StepExecution workerStep:partition01, COMPLETED"]
    E1 --> S12["StepExecution workerStep:partition02, FAILED"]
    E2 --> S22["StepExecution workerStep:partition02, STARTED"]
```

- `JobInstance` is a **logical run** identified by job name and **identifying JobParameters**.
- `JobExecution` is one **attempt** of a `JobInstance`; a restart usually creates a new `JobExecution`.
- `StepExecution` holds step execution/counters within an attempt; partitioning produces worker step names like `workerStep:partition01`.
- A logical partition is defined by the **Partitioner/manifest/scope** and may span multiple `StepExecution` records across restarts.

A partition marked **COMPLETED** in `JobExecution` 901 may not rerun in 902; querying only attempt 902 might make dashboards think it vanished. Conversely, summing `READ_COUNT` across 901 and 902 can **double-count replayed items**.

### 5.1. Framework status vs. operational labels

| Framework `BatchStatus` | Interpretation | Runbook warning |
| --- | --- | --- |
| `STARTING` | Job/step initializing | Do not assume workers are running yet |
| `STARTED` | Last persisted status is running | Not a heartbeat |
| `STOPPING` | Stop requested | Does not mean stopping has finished |
| `STOPPED` | Stop recorded | Must verify old worker/reply state |
| `FAILED` | Attempt ended in failure | Business side effects may be partially committed |
| `COMPLETED` | Framework marked run finished | Still requires business data verification |
| `ABANDONED`/`UNKNOWN` | Special terminal/indeterminate state | Never manually flip to COMPLETED |

Labels such as **SUSPECTED_STALE**, **QUEUED**, **BLOCKED_DB**, and **RECONCILIATION_REQUIRED** are application/dashboard interpretations, **not built-in `BatchStatus` values**.

### 5.2. Timestamp fields to read carefully

- `CREATE_TIME`: when execution metadata was created.
- `START_TIME`: when execution start was recorded in the lifecycle.
- `END_TIME`: when execution terminated (null while running).
- `LAST_UPDATED`: last metadata persistence time; **not a periodic JVM heartbeat**.

Clock skew between app servers and DB, session timezones, or replication lag can distort "age" alerts into negative or inflated values. Normalize timestamps (usually UTC) and record source and snapshot freshness.

## 6. Read-Only SQL: Checking Which JobExecution and StepExecution Is Slow

The queries below target **PostgreSQL** and the default Spring Batch **5.2.x** schema (`BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`). `:jobInstanceId` and `:workerStepName` are **client/DAO named parameters**, not raw syntax to paste unedited into `psql`. Adjust table names consistently if custom prefixes or schemas are configured.

**Operational rule:** use **SELECT** privileges only, enforce `statement_timeout`, and filter by `JobInstance`; prefer a read replica/snapshot cache labeled with replication lag. Never run unfiltered heavy scans, `VACUUM FULL`, `BATCH_*` edits, or production-impacting `EXPLAIN ANALYZE` merely for diagnostics.

### 6.1. Find all JobExecutions for a JobInstance

```sql
SELECT ji.JOB_NAME,
       ji.JOB_INSTANCE_ID,
       je.JOB_EXECUTION_ID,
       je.CREATE_TIME,
       je.START_TIME,
       je.END_TIME,
       je.STATUS,
       je.EXIT_CODE,
       je.LAST_UPDATED,
       EXTRACT(EPOCH FROM
           (CURRENT_TIMESTAMP - je.START_TIME)
       ) AS elapsed_since_start_seconds
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
WHERE ji.JOB_INSTANCE_ID = :jobInstanceId
ORDER BY je.CREATE_TIME DESC, je.JOB_EXECUTION_ID DESC;
```

**Analysis:**

- Multiple `JOB_EXECUTION_ID`s for one `JobInstance`? Likely legitimate restart history.
- Job `STARTED` for too long with `END_TIME` null? Inspect `StepExecution` and worker state—do not declare dead immediately.
- `EXIT_CODE` helps once finished; avoid exposing raw `EXIT_MESSAGE` on public dashboards as it may contain PII/secrets.
- `elapsed_since_start_seconds` is "age since start" while running, **not per-worker service time**. For finished jobs, true duration is `END_TIME - START_TIME`.

### 6.2. Aggregate counters by StepExecution for one attempt

```sql
SELECT se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS,
       se.START_TIME,
       se.END_TIME,
       se.LAST_UPDATED,
       se.READ_COUNT,
       se.WRITE_COUNT,
       se.FILTER_COUNT,
       se.READ_SKIP_COUNT,
       se.PROCESS_SKIP_COUNT,
       se.WRITE_SKIP_COUNT,
       se.COMMIT_COUNT,
       se.ROLLBACK_COUNT,
       EXTRACT(EPOCH FROM
           (CURRENT_TIMESTAMP - se.LAST_UPDATED)
       ) AS metadata_age_seconds
FROM BATCH_STEP_EXECUTION se
WHERE se.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_NAME, se.STEP_EXECUTION_ID;
```

Example:

| Step | Status | READ | WRITE | COMMIT | ROLLBACK | Investigation |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `extractStep` | COMPLETED | 1,000,000 | 1,000,000 | 2,001 | 0 | Done |
| `workerStep:p00` | STARTED | 100,000 | 97,000 | 502 | 2 | Progressing; filters/skips present? |
| `workerStep:p01` | STARTED | 2,000 | 2,000 | 11 | 50 | Retry/rollback pressure |
| `workerStep:p02` | STARTED | 0 | 0 | 0 | 0 | Pending? Slow reader? Worker not started? |

**These are illustrative numbers;** `READ_COUNT=0` alone does not prove a dead partition: the source may be empty, the worker initializing, the reader blocked, or a huge chunk awaiting its first checkpoint.

### 6.3. Select the latest attempt of each logical partition across restarts

To avoid summing multiple `StepExecution` attempts of the same partition:

```sql
WITH ranked AS (
    SELECT je.JOB_INSTANCE_ID,
           je.JOB_EXECUTION_ID,
           je.CREATE_TIME AS job_execution_created_at,
           se.STEP_EXECUTION_ID,
           se.STEP_NAME,
           se.STATUS,
           se.READ_COUNT,
           se.WRITE_COUNT,
           se.COMMIT_COUNT,
           se.ROLLBACK_COUNT,
           se.START_TIME,
           se.END_TIME,
           se.LAST_UPDATED,
           ROW_NUMBER() OVER (
               PARTITION BY je.JOB_INSTANCE_ID, se.STEP_NAME
               ORDER BY je.CREATE_TIME DESC,
                        se.STEP_EXECUTION_ID DESC
           ) AS attempt_rank,
           COUNT(*) OVER (
               PARTITION BY je.JOB_INSTANCE_ID, se.STEP_NAME
           ) AS attempt_count
    FROM BATCH_JOB_EXECUTION je
    JOIN BATCH_STEP_EXECUTION se
      ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
    WHERE je.JOB_INSTANCE_ID = :jobInstanceId
      AND LEFT(se.STEP_NAME, LENGTH(:workerStepName) + 1)
          = :workerStepName || ':'
)
SELECT STEP_NAME,
       JOB_EXECUTION_ID,
       STEP_EXECUTION_ID,
       STATUS,
       attempt_count,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME,
       LAST_UPDATED
FROM ranked
WHERE attempt_rank = 1
ORDER BY STEP_NAME;
```

This query returns one row per **full step name** inside the `JobInstance`. It will not show partitions that **never had a `StepExecution` created**; to spot PENDING ones, `LEFT JOIN` against the sealed **partition manifest** for that `JobInstance` and worker step.

**Limitation:** the latest metadata attempt does not prove an old worker actually stopped; an old worker still writing after failover must be fenced at the resource level. Never treat `ROW_NUMBER()` as a distributed lock.

### 6.4. Partitions with stale metadata needing inspection

```sql
WITH latest AS (
    SELECT se.STEP_EXECUTION_ID,
           se.STEP_NAME,
           se.STATUS,
           se.START_TIME,
           se.LAST_UPDATED,
           ROW_NUMBER() OVER (
               PARTITION BY je.JOB_INSTANCE_ID, se.STEP_NAME
               ORDER BY je.CREATE_TIME DESC,
                        se.STEP_EXECUTION_ID DESC
           ) AS rn
    FROM BATCH_JOB_EXECUTION je
    JOIN BATCH_STEP_EXECUTION se
      ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
    WHERE je.JOB_INSTANCE_ID = :jobInstanceId
)
SELECT STEP_NAME,
       STEP_EXECUTION_ID,
       STATUS,
       START_TIME,
       LAST_UPDATED
FROM latest
WHERE rn = 1
  AND STATUS IN ('STARTING', 'STARTED', 'STOPPING')
  AND LAST_UPDATED <
      CURRENT_TIMESTAMP - INTERVAL '15 minutes'
ORDER BY LAST_UPDATED;
```

This is a **suspected stale** list, **not a dead-worker list**. Correlate worker heartbeats, thread dumps, chunk duration, CPU, DB locks, and clock freshness before restarting.

### 6.5. Measuring deltas between two snapshots

A single snapshot showing `READ_COUNT=100,000` tells you nothing about current speed; measure the **delta over an interval**. For the exact same `STEP_EXECUTION_ID`:

\[
R_{\mathrm{read,attempt}}=
\frac{READ\_COUNT(t_2)-READ\_COUNT(t_1)}
{t_2-t_1}
\]

For instance, the same `StepExecution` reading 20,000 more records in 60 seconds → roughly **333 reads/s**. However:

- If a restart creates a new `STEP_EXECUTION_ID`, **never subtract** the new attempt's count against the old attempt's count.
- `READ_COUNT` may not update mid-chunk, and filters/skips cause `WRITE_COUNT` to diverge.
- When a reader replays from a checkpoint and an idempotent writer no-ops, reads/s rises while **unique commits/s does not rise proportionally**.
- Skewed input payloads cause items/s to diverge from bytes/s or business value/s.

For jobs whose effects must not repeat, measure **useful throughput** from the **business ledger/target database**:

\[
R_{\mathrm{useful}}=
\frac{\mathrm{UniqueCommitted}(t_2)-
\mathrm{UniqueCommitted}(t_1)}
{t_2-t_1}
\]

Ledger commits/s may require materialized counters or optimized watermarks; never hammer a congested DB with full-table `COUNT(*)` scans across hundreds of millions of rows every 5 seconds.

## 7. Diagnosing CPU, Heap, GC, and Thread Starvation

When worker `activeCount` is high and throughput drops, the first step is NOT **adding more threads**. Determine whether threads are **burning CPU** or **waiting**.

### 7.1. JVM signal matrix

| Signal | What to check | Diagnostic direction |
| --- | --- | --- |
| Process/container CPU utilization | Is CPU pinned against pod limits? | CPU-bound processor, serialization, compression |
| Container CPU throttling | Are threads throttled by CPU quota? | Kubernetes resource requests/limits |
| JVM heap used/after GC | Is post-GC heap climbing steadily? | Object retention, oversized chunks, collector queues |
| GC pause p95/p99 / % time | Do latency spikes align with stop-the-world pauses? | Allocation rate, heap sizing, codecs, chunk size |
| Thread counts/states | Many `BLOCKED` or `WAITING` threads? | Lock contention, pool starvation, external I/O |
| Allocations/bytes per item | Do large chunks allocate excessive objects? | Serialization, reader buffering, batch writers |
| OOMKilled / restart count | Was the process killed by kernel/container? | Memory pressure, leaks, unbounded queues |
| Context switches | Many threads yet low useful CPU? | Over-threading / lock contention |

### 7.2. Controlled thread-dump procedure

When authorized and tools are available:

```text
# Example JVM tool; run only on owned/authorized processes
jcmd <pid> Thread.print -l

# Or equivalent platform-supported diagnostic command
# Capture 2-3 samples 10-30 seconds apart to spot recurring stacks
```

This is a **bounded diagnostic guideline**, not a script to run blindly in production. In containers, verify PID/namespace, `jcmd` permissions, and JDK tooling availability. Thread dumps can expose class names, SQL/text, or sensitive data; store them in access-controlled locations.

Interpreting common stacks:

- Many threads in `HikariPool.getConnection`: **JDBC connection acquisition wait**, not CPU-bound.
- Many in `SocketInputStream`/HTTP clients: downstream service or network wait.
- Many blocked on the same `synchronized`/`ReentrantLock`: application code or shared reader/writer contention.
- Many `RUNNABLE` threads with high CPU in regex/JSON mapping: processor/serialization CPU bottleneck.
- Workers stuck in `Future.get()`/queue poll: either no work available or thread-pool deadlock.

Never assume every `WAITING` thread is deadlocked: idle worker pools legitimately wait on queues. Cross-check **task counts, ownership, and throughput**.

### 7.3. Thread safety in multi-threaded steps

An `ItemReader`/`ItemWriter` holding mutable cursors or caches may **not be thread-safe**. Raising thread counts can cause:

- Readers reading duplicates or skipping items, corrupting `READ_COUNT` and scope.
- Concurrent `ExecutionContext` `saveState` calls producing inconsistent checkpoints.
- Writers sharing unsafe buffers or connections.
- Synchronized readers serializing all threads so adding threads yields zero speedup.

Before scaling concurrency, verify **thread-safe implementations, bean scopes/lifecycles, partition ownership, checkpoints, and idempotency**. Never scale merely because CPU looks low while ignoring data correctness.

### 7.4. Heap pressure from oversized chunks

A chunk buffers item lists in RAM, potentially holding input DTOs, mapped outputs, batch SQL args, and serialized payloads simultaneously. Raising `chunkSize` from 200 to 10,000 can:

- Reduce commits while **spiking peak heap/GC**.
- Lengthen transactions and hold DB locks longer.
- Widen the rollback/replay window when a chunk fails.
- Exceed broker message size limits in remote chunking.

Tune chunk size **only after benchmarking**, accounting for `items/chunk * serialized item bytes`, CPU/GC, DB commit cost, retry/restart cost, and memory headroom. Never change it mid-run on a snapshot if metadata/reader semantics depend on commit intervals without an approved playbook.

## 8. Diagnosing JDBC Pools, Database Locks, Slow SQL, and JobRepository

Databases are typically the **convergence point** across workers. A topology with 12 worker pods × 10 threads generates hundreds of concurrent JDBC callers; raising concurrency adds zero extra connections, IOPS, or lock capacity to the DB.

### 8.1. Separate the two database roles

Applications commonly separate:

- **Business DataSource:** reader/writer SQL against business tables.
- **JobRepository DataSource:** job/step metadata and `ExecutionContext` persistence.

They may share one PostgreSQL cluster, use separate databases/schemas/pools, or have distinct configurations. Slowness in **JobRepository** stalls checkpoints, launches, and restarts even when business SQL is fast. Slowness in the **business DB** leaves workers active while chunks fail to complete.

Never assume the business step's `transactionManager` and the repository's transaction manager are **always identical**. When side effects span separate resources, **failure windows** exist between business commits and metadata/reply updates.

### 8.2. HikariCP signals

Monitor:

| Metric/resource | Healthy | Suspected bottleneck |
| --- | --- | --- |
| Active connections | Scales with concurrency with headroom | Pinned at `maximumPoolSize` continuously |
| Idle connections | Some connections idle | Near 0 while active is pinned |
| Pending threads | Low / transient | Climbing and not draining |
| Connection acquire wait p95/p99 | Stable | Rises before Step throughput drops |
| Connection timeout count | Near 0 outside expected faults | Climbs as workers contend for pool |
| Connection usage duration | Proportional to transaction length | Spikes from slow SQL, lock waits, or leaks |

Actual Micrometer/Hikari metric names depend on Spring Boot/Actuator registry configuration; check exposed endpoints before hardcoding dashboard alerts. If 100 threads are waiting on a 16-connection pool, raising `maxPoolSize` must account for **DB `max_connections`, other services' pools, and transaction cost**. Expanding the pool alone never adds CPU or I/O to the DB.

### 8.3. PostgreSQL: inspecting waiting sessions

**Read-only** query (results depend on session-visibility privileges):

```sql
SELECT pid,
       usename,
       application_name,
       state,
       wait_event_type,
       wait_event,
       backend_start,
       xact_start,
       query_start,
       EXTRACT(EPOCH FROM (
           CURRENT_TIMESTAMP - query_start
       )) AS query_age_seconds,
       LEFT(query, 180) AS query_preview
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY query_start NULLS LAST
LIMIT 50;
```

**Security note:** `query_preview` can expose literal PII or secrets. In production, run only when authorized and **never publish raw SQL text to shared dashboards**; drop `query` and group by `application_name, wait_event_type, wait_event` first.

Interpretation:

- `wait_event_type='Lock'`: waiting on a lock. Identify the blocker/long transaction before adding workers.
- `state='idle in transaction'` with an old `xact_start`: transaction holding locks/resources without executing SQL.
- `wait_event_type='IO'` or IO/WAL wait events: likely storage bottleneck.
- `wait_event_type='Client'`: backend waiting on the client, not DB CPU saturation.
- Old `query_start` alone does not prove a slow query if `state` is `idle`; inspect `state` and `xact_start` together.

### 8.4. PostgreSQL: finding blocking sessions

```sql
SELECT blocked.pid AS blocked_pid,
       blocked.application_name AS blocked_app,
       blocked.wait_event_type,
       blocked.wait_event,
       blocker.pid AS blocker_pid,
       blocker.application_name AS blocker_app,
       blocker.state AS blocker_state,
       blocker.xact_start AS blocker_xact_start
FROM pg_stat_activity blocked
CROSS JOIN LATERAL unnest(
    pg_blocking_pids(blocked.pid)
) AS blocking_pid(pid)
JOIN pg_stat_activity blocker
  ON blocker.pid = blocking_pid.pid
WHERE blocked.datname = current_database()
ORDER BY blocker.xact_start NULLS LAST;
```

This query only **identifies blockers**; never automatically run `pg_terminate_backend`. Killing a business transaction can trigger massive rollbacks, retry storms, lost progress, or cross-application impact. Coordinate with DB owners and assess transaction safety first.

### 8.5. Common DB root causes

| Cause | Evidence | Appropriate action |
| --- | --- | --- |
| Hot row/aggregate locks | `pg_blocking_pids`, lock waits, multiple partitions updating one key | Lower concurrency; fix partition key/sharding in next run |
| Missing index on reader paging/range | Slow query + excessive rows scanned, sequential scans | Analyze query plan in staging; add index via DB change process |
| Deep offset pagination | Later pages slow down progressively | Switch to keyset/range pagination with snapshot |
| Oversized transactions | High commit latency, WAL/lock/rollback spikes | Benchmark smaller chunk sizes, narrow TX scope |
| Pool exhaustion | Hikari pending/connectionTimeout | Rebalance cluster-wide concurrency/pools; stop adding callers |
| Long-running vacuum/maintenance contention | Periodic I/O/lock spikes | Coordinate maintenance windows with DB owners |
| `JobRepository` metadata hot spots | Repo transaction latency, optimistic locking errors | Reduce metadata write frequency; inspect shared repo/indexes |
| DB failover / replica lag | Connection drops, sudden read staleness | Verify primary/replica roles, recovery, RPO, and checkpoints |

**Never run schema migrations or index DDL directly mid-incident** just because a query looks slow, unless covered by an approved playbook. DDL can acquire locks and turn a slowdown into a full outage.

### 8.6. When a single commit is slow

A chunk breakdown might look like:

```text
read/process          400 ms
writer SQL             50 ms
wait row lock         1500 ms
commit/WAL             300 ms
metadata/context       200 ms
```

Measuring only SQL time inside `ItemWriter.write` misses delays in DB commit or `JobRepository` metadata writes. Instrument timers across **DataSource acquire, SQL, business commit, chunk, and repository updates** with clear boundaries—never add separate p99 spans together to claim an overall p99.

### 8.7. JobRepository is operational state, not an unbounded dashboard scan target

A manager with thousands of partitions creates many `StepExecution`/`ExecutionContext` rows. Dashboards polling all partitions every second or running unfiltered full-table aggregations add unnecessary load to the metadata DB.

Prefer **read-only snapshots or cached materialized views**, paginate, and filter by `JobInstance`. When reading from a read replica, surface `replication lag/freshness` so stale data is never mistaken for a hung job. Never delete/recreate `BATCH_*` metadata mid-incident to "unstick" a run.

## 9. Diagnosing TaskExecutor, Queues, and Concurrency Limits

Spring Batch parallelizing via a local `TaskExecutor` may be **queued**, not CPU- or DB-bound. A manager with 64 partitions on an executor with only 4 core threads does not mean all 60 queued partitions are actually executing.

### 9.1. Understanding `ThreadPoolTaskExecutor` behavior

For `ThreadPoolTaskExecutor` backed by `ThreadPoolExecutor`, standard behavior is:

1. If threads < `corePoolSize`, spawn a core worker.
2. Otherwise, **enqueue the task** if queue capacity remains.
3. Once the queue is full, grow threads up to `maxPoolSize`.
4. Once threads hit max and queue is full, invoke the rejection policy.

| Configuration | Likely consequence |
| --- | --- |
| `core=4, max=32, queueCapacity=10,000` | May stay stuck near 4 threads for a long time while tasks queue |
| `core=4, max=32, queueCapacity=0` | `SynchronousQueue` holds zero pending tasks; rejects quickly once max is busy |
| `core=8, max=8, queueCapacity=64` | Fixed concurrency of 8 with bounded burst queue |
| `CallerRunsPolicy` | Producer/manager thread executes tasks when saturated; alters execution context |
| `DiscardPolicy` | Silently drops partitions/chunks; **never use** when completeness is required |

Never check `queueSize=0` with `queueCapacity=0` and conclude the executor is healthy: tasks may be getting rejected. Never assume `maxPoolSize=32` means 32 threads run concurrently when core/queue rules say otherwise.

### 9.2. Minimum executor metrics

- `activeCount`, `poolSize`, `corePoolSize`, `maxPoolSize`.
- `queueSize`, `queueCapacity`, and **oldestPendingAge** if instrumented.
- `tasksSubmitted/accepted/started/completed/rejected/canceled`.
- Submit→run-start delay p50/p95/p99.
- Useful business commits/s alongside DB pool/CPU/GC.

**Submit-to-start timers only measure tasks that actually started.** Tasks queued for minutes, cancelled/rejected, or lost to crashes produce no duration samples; pair timers with pending counts/ages and outcome counters to avoid **survivor bias**.

### 9.3. Measuring executor start delay with `TaskDecorator`

Example configuring a dedicated executor for local partitioning with Micrometer:

```java
// PartitionExecutorConfig.java
package example.batch.operations;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class PartitionExecutorConfig {

    @Bean("partitionTaskExecutor")
    public ThreadPoolTaskExecutor partitionTaskExecutor(
            MeterRegistry registry) {

        Timer startDelay = Timer.builder(
                    "batch.partition.executor.start.delay")
                .tag("pool", "local-partitions")
                .description("Task decorate to run start delay")
                .publishPercentileHistogram()
                .register(registry);

        ThreadPoolTaskExecutor executor =
                new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix("partition-");
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(32);
        executor.setTaskDecorator(task -> {
            long preparedAt = System.nanoTime();
            return () -> {
                startDelay.record(
                        System.nanoTime() - preparedAt,
                        TimeUnit.NANOSECONDS);
                task.run();
            };
        });
        // @Bean lifecycle initializes/shuts down this executor.
        return executor;
    }
}
```

This measures **decorate-to-run delay (an approximation of submit-to-start)**, not pure internal queue residence: tasks may hand off directly to a worker without queuing. `TaskDecorator` may receive a `FutureTask` wrapper rather than the raw domain `Runnable`; never cast it to a domain type.

This snippet only adds a Timer—it does not add rejected/pending counters or wire into `PartitionHandler`. It **does not apply automatically** to every Spring Batch step. When deploying, wire the `TaskExecutor` into the intended manager/Step, track rejections, and never swallow `TaskRejectedException`.

### 9.4. Backpressure beats unbounded queues

When task arrival rate `λ_in` exceeds completion rate `μ` over time:

\[
\Delta Q \approx (\lambda_{in}-\mu)\Delta t
\]

For example, offered=120 tasks/s and completed=80 tasks/s over 30 seconds → backlog grows by ~1,200 tasks if nothing changes.

Raising queue capacity from 1,000 to 10,000 **only delays** queue exhaustion; it adds zero service capacity. Enforce bounded admission, cap in-flight requests/partitions, or throttle producers **before holding DB locks**. Use exponential backoff with jitter on retries to prevent retry storms.

If `CallerRunsPolicy` is used, a `ChunkProcessor` may run on the manager thread, impacting transactions, thread-locals, and correlation—test thoroughly. With `DiscardPolicy`, the manager may think dispatch succeeded while tasks vanish silently—**unacceptable** for restartable batch workloads requiring completeness.

### 9.5. Aggregate concurrency budget

Never tune a single pod in isolation:

```text
12 worker pods
8 active threads per pod
→ up to 96 concurrent worker tasks

Business DB:
40 connections available to this service
→ cannot assume 96 transactions can acquire connections immediately
```

Total connection demand also depends on readers/writers, the repository, and connections per task; **one task does not necessarily use just one connection**. Still, this budget shows why adding workers inflates `Hikari.pending` and p99 latency.

## 10. Diagnosing Remote Partitioning: Stuck Worker or Skewed Load?

In **remote partitioning**, the manager creates logical partitions and dispatches worker `StepExecution`s across separate processes; each worker reads and processes its slice from `ExecutionContext`. One partition can run far longer than siblings **without the broker being slow**.

```mermaid
sequenceDiagram
    participant M as Partition Manager
    participant Q as Dispatch queue
    participant W as Remote Worker
    participant JR as JobRepository
    participant DB as Business DB
    M->>JR: Create StepExecutions / partition contexts
    M->>Q: Dispatch StepExecutionRequest
    Q->>W: Deliver request
    W->>JR: Update StepExecution start
    loop Process own partition
        W->>DB: Read/process/write + commit
        W->>JR: Save checkpoints/counters
    end
    W->>JR: Complete/fail StepExecution
    W-->>M: Result/notification if topology uses it
```

### 10.1. Measure six distinct intervals to locate bottlenecks

1. **Plan/dispatch delay:** when were partitions created vs. when did the manager publish requests?
2. **Broker/transport delay:** when was the request accepted/queued/dispatched?
3. **Worker start delay:** when did the listener fire, initialize `StepExecution`, and start executing?
4. **Worker processing time:** from start to checkpoints/commits/end.
5. **Result aggregation delay:** did the worker finish while the manager has not accounted for the result yet?
6. **Restart/retry debt:** does the partition carry `FAILED`/`STOPPED` history or orphaned requests?

`BATCH_STEP_EXECUTION.START_TIME`/`END_TIME` alone **cannot** separate broker wait from manager dispatch latency. To get that SLI, instrument **request send, listener entry, and worker actual start** using consistent clock domains and correlation IDs.

### 10.2. Make the manifest your progress denominator

Never default to `gridSize` as the **actual count of partitions created**. `Partitioner.partition(gridSize)` can return a different number of entries. An application manifest (keyed by `JobInstance`, `workerStepName`, `partitionName`, scope range/file, estimated size) lets you:

- Spot partitions that **never had a `StepExecution` created**.
- Detect empty/hot partitions and scope overlaps/gaps.
- Report progress separately by **partition count** and by **estimated items**.
- Keep names/scopes immutable across restarts instead of repartitioning mid-run.

**Without a manifest**, report progress explicitly as "observed `StepExecution`s" with caveats; never claim 100% completion until every expected partition is accounted for.

### 10.3. Distinguishing a hot partition from a failing worker

Example:

| Partition | Estimated records | Completed | Runtime | Worker | Interpretation |
| --- | ---: | ---: | --- | --- | --- |
| p00 | 10,000 | 10,000 | 15 s | A | Finished |
| p01 | 15,000 | 15,000 | 20 s | B | Finished |
| p02 | 800,000 | 400,000 | 45 min | C | Hot partition |
| p03 | 20,000 | 0 | 30 min | D | Check queue/reader/DB/heartbeat |

If p02 maintains a steady 150 items/s, it needs ~44 more minutes; adding another worker **will not parallelize a single-owner partition**. Optimize its reader/writer or adjust partition granularity on a future run with redesigned checkpoints and ordering.

Conversely, p03 showing zero `READ_COUNT` growth could mean:

- Worker has not received the request due to broker queuing/prefetch.
- Worker received it but is blocked waiting on JDBC/reader initialization.
- A massive chunk has not committed yet.
- Process crashed leaving `STARTED` metadata stale.
- Partition genuinely has empty input, is stopping, or already completed in another attempt.

### 10.4. Stale workers and duplicate ownership

When a worker misses heartbeats, the manager may try to reassign its partition. Yet during a network partition, the old worker may **still be writing to the business DB**. Reassigning the same slice creates two concurrent owners:

```text
worker-old (partition p02, epoch 11) -- still writing DB
worker-new (partition p02, epoch 12) -- replay same range
```

`JobRepository` metadata does not natively enforce a **distributed fencing token** across every external side effect. If your system requires a **single writer**, enforce ownership/lease epochs at the resource/ledger layer, or use idempotent writers/unique operation IDs.

**Never let two workers process the same scope merely because a newer `StepExecution` row exists.** Prove the old owner is stopped/fenced, reconcile committed data, and resume from a valid checkpoint.

### 10.5. Stop/restart with remote workers

The manager requesting stop and Spring Batch writing `STOPPING` does not guarantee remote workers stop instantly if blocked on network/DB calls. Wait for verified terminal status via metadata + worker/process checks + broker in-flight state + **revoked write authority for the old owner**.

If a worker vanishes while metadata stays `STARTED`, never blindly run SQL `UPDATE BATCH_STEP_EXECUTION SET STATUS='FAILED'`. That risky metadata mutation can break optimistic locking and restart semantics; follow a designed, owner-approved recovery procedure.

## 11. Diagnosing Remote Chunking: Request, Reply, and DB Commit Do Not Share One Moment

Remote chunking typically places the **`ItemReader` on the manager** and **processing/writing on workers**. The manager sends `ChunkRequest`s and workers return `ChunkResponse`s. Thus slowdowns can originate in the **request broker**, **prefetch**, **worker service**, or **reply aggregation**.

```mermaid
sequenceDiagram
    participant M as Manager
    participant RQ as Request broker
    participant W as Worker
    participant DB as Business DB
    participant RP as Reply broker
    M->>M: Read + construct ChunkRequest
    M->>RQ: Send request
    Note over RQ: Ready/wait/dispatch
    RQ->>W: Delivery / listener entry
    W->>DB: Process + write + commit
    W->>RP: Send ChunkResponse
    RP->>M: Deliver reply
    M->>M: Correlate + account progress
```

### 11.1. Measurements to separate

| Interval / latency | Where to instrument | Conclusions supported |
| --- | --- | --- |
| Producer send API latency | Around send invocation | Is manager blocked on serialization, connection, or publish? |
| Broker ready/queue residence | Broker-native metric with clear semantics | How long are messages sitting inside the broker? |
| Producer-to-listener age | Producer and worker listener timestamps | End-to-end network/broker/prefetch/scheduling (subject to clock skew) |
| Worker processing+commit | Listener/process start → DB committed | Actual reader/processor/DB cost per request |
| Reply outbound/queue wait | Worker publish → manager reply listener | Is the reply pipeline backed up? |
| Manager request→reply RTT | Monotonic duration within manager JVM | Full round trip, **including worker processing** |
| Manager correlation/accounting | Reply listener → contribution/checkpoint update | Bottleneck on manager or `JobRepository`? |

`JMSTimestamp` captures when a message was handed to the **JMS provider to send**, **not necessarily broker enqueue time**; measuring from it to worker listener entry yields **producer-to-listener age**, not pure broker wait. Across hosts, ensure time sync or rely on broker-native timing.

### 11.2. Scenarios that merely look like a slow broker

**Broker ready=0 yet request RTT is high:** consumers prefetched messages; unacked/in-flight backlog may be huge while workers process sequentially.

**Worker DB committed yet manager stays pending:** reply queues, return channels, correlation aggregators, or the manager repository may be congested. Adding more workers only generates **more replies** and worsens the jam.

**Redelivery count climbs while unique commits/s stays flat:** the broker is redelivering already-committed requests due to lost ACKs/replies. Inspect idempotency and failure windows; **deliveries/s is not useful throughput**.

**Messages flooding the DLQ:** poison payloads, schema mismatches, or retry exhaustion. Growing DLQs represent **unfinished business work** unless covered by approved skips/compensation—never treat them as complete.

### 11.3. Request/reply timeout does not prove rollback

A timeline can unfold like:

```text
Worker:
  ChunkRequest received
  ItemWriter commits business transaction
  Worker crashes before ACK or reply

Broker:
  Request redelivered

Manager:
  Sees timeout, no ChunkResponse
```

**Never deduce "timeout → DB rolled back."** Replays must be idempotent or check the business ledger by **logical operation IDs** before applying side effects. If clock drift or delayed replies trigger a manager timeout while the old worker is still finishing, handle duplicate replies and stale correlation cleanly.

### 11.4. Middleware knobs to test before changing in production

- Consumer concurrency and broker prefetch/credits (fairness vs. network RTT).
- Request payload/chunk byte sizes and serialization GC impact.
- Reply handler concurrency and correlation-state cleanup.
- JMS persistent delivery, transactions, acknowledgments, and retry/DLQ policies.
- Network/TLS RTT and broker storage/replication/quorum latency.
- `QueueChannel`/`ExecutorChannel` sizing and internal buffers in Spring Integration.

**Never switch ACKs to early auto-ack solely for speed:** crashing after ACK and before business commit loses requests. Never purge queues just to shrink depth, because queues hold unaccounted work.

## 12. Retries, Skips, Rollbacks, and Exception Root-Cause Classification

A slow job may be burning most of its time **retrying the exact same failing work**. In Spring Batch, inspect together:

- `ROLLBACK_COUNT` and commit success rate.
- `READ_SKIP_COUNT`, `PROCESS_SKIP_COUNT`, `WRITE_SKIP_COUNT`.
- Error logs grouped by **reason code**, retry/backoff counts, and DLQ rates.
- Unique business operations completed/s.
- DB deadlocks/timeouts, JDBC acquire failures, or external service 429/503 responses.

### 12.1. Classification table

| Error | Nature | Suggested action |
| --- | --- | --- |
| JDBC deadlock/serialization failure | Usually transient at proper transaction boundaries | Bounded retry/backoff; inspect lock contention/ordering |
| Connection acquisition timeout | Often pool saturation | Reduce concurrency/requests; rebalance resource budget |
| External API 429 | Rate limiting | Respect `Retry-After` if present; bounded backoff/jitter |
| External API 503 | Service unavailable | Bounded retry/circuit breaker; keep inputs durable |
| JSON/schema mismatch | Usually permanent for that payload | Quarantine/DLQ, schema-compatible consumer; no infinite retry |
| Invalid business data | Permanent/skippable per policy | Approved skip + audit; never silently discard as success |
| Broker send timeout after possible acceptance | Outcome unknown | Correlate/reconcile; never assume request vanished |
| DB commit outcome unknown | May have committed | Check idempotency ledger/DB before replaying |
| Concurrent step ownership | Duplicate processing risk | Enforce fencing/leases; halt duplicate dispatch |

### 12.2. Retry explosions distort throughput metrics

Suppose every logical operation fails 3 times before succeeding:

```text
100 logical operations offered
300 failed delivery/processing attempts
100 successful logical effects
400 total attempts (theoretical example)
```

`attempts/s` looks huge while `unique commits/s` is a fraction of it. Never use broker delivery rates or `SUM(READ_COUNT)` across restarts to compute completion percentage.

### 12.3. Backoff/jitter and retry budgets

An illustrative policy:

```text
Transient DB deadlock:
  Retry <= 3 attempts per transaction
  Exponential backoff with jitter
  Fail/record execution if exhausted

Permanent schema mismatch:
  No blind automatic retry
  Durable quarantine / DLQ + incident

Unknown commit:
  Reconcile by stable operation ID
  Replay only through idempotent path
```

This is an **illustrative policy**, not built-in Spring Batch configuration. With Spring Batch `faultTolerant().retry(...)`, test exception lists, retry limits, transaction rollbacks, and skip logic against your transaction manager. A "transient" exception does not guarantee **safe retry** if business logic triggered external side effects outside the transaction.

### 12.4. Difference between skips and lost work

An `ItemProcessor` returning `null` can be an **intentional filtered item**, while `skip` after an exception must be permitted by business rules. If input holds 10,000 events, `WRITE_COUNT` may be 8,000 because 2,000 were filtered—that is **not necessarily** data loss.

Conversely, if 2,000 events hit the DLQ due to an unreadable schema and a runbook treats them as "valid skips," job metrics look clean while business effects never happen. Require an **expected/approved skipped set** and reconciliation.

### 12.5. Handling a rollback storm

1. Identify the dominant exception/stack trace, top SQL lock waits, and shared hot keys.
2. Verify transaction scopes and idempotency.
3. Reduce in-flight requests/concurrency if DB or remote APIs are overloaded.
4. Preserve restart context; never wipe retry state or DLQs merely to lower p99.
5. For permanent errors, halt retries cleanly and route to audited quarantine per policy.
6. Once the root cause is fixed, resume/replay **only the affected logical requests** and re-measure useful throughput.

## 13. Minimum On-Call Telemetry: Metrics, Logs, Traces, and Dashboards

Slow-job triage requires **cross-layer correlation**, not just a single `JobExecution` duration graph.

### 13.1. Panels to place side by side

| Layer | Key metrics | Operational question |
| --- | --- | --- |
| **Job/SLA** | Job start, elapsed, deadline margin, completion outcome | Actually late, or just a different workload baseline? |
| **Progress** | Read/write/filter/skip deltas, commit/rollback rates | Which step is advancing vs. stalled? |
| **Business** | Unique committed operations/s, remaining work, reconciliation gaps | Are accurate business outputs being produced? |
| **Partition** | Planned/started/completed/failed, slowest remaining | Is one hot partition dictating makespan? |
| **Executor** | Active/max threads, queue depth/age, rejections | Are workers starved or saturated? |
| **Broker** | Ready, unacked, oldest pending age, redeliveries, DLQ | Where are requests sitting, and are they redelivering? |
| **Reply** | Outstanding correlations, replies/s, unmatched/timeouts | Did workers finish while manager lagged behind? |
| **JDBC** | Hikari active/idle/pending, acquire wait, lock waits | Is the DB throttling progress? |
| **JVM** | CPU, throttling, heap, GC pauses, threads | CPU-bound, memory-bound, or blocked? |
| **JobRepository** | Metadata write latency, errors, freshness | Is the repository itself slowing progress views? |
| **Dependents** | External API p95/p99, 429/503 rates, circuit breaker state | Are upstream/downstream services rate-limiting? |

### 13.2. Built-in Spring Batch Micrometer metrics and their limits

Spring Batch 5.2 emits Micrometer metrics when a `MeterRegistry` is configured; documentation lists meters prefixed with `spring.batch`, such as:

- `spring.batch.job`: timer for `JobExecution` duration.
- `spring.batch.job.active`: long task timer for running jobs.
- `spring.batch.step`: timer for step executions.
- `spring.batch.step.active`: long task timer for active steps.
- `spring.batch.item.read`, `spring.batch.item.process`: read/process timers.
- `spring.batch.chunk.write`: chunk write duration.

These built-in metrics **do not reveal** unique business IDs committed, partition manifest denominators, broker-native queue residence, or blocking JDBC sessions. Add custom meters/snapshots tailored to your data path.

Micrometer metric names and tags exported to Prometheus may be normalized or suffixed differently from Java meter names; verify `/actuator/prometheus` or your monitoring backend before deploying production queries.

### 13.3. Recommended custom metrics

The names below are **suggestions**:

```text
batch.job.useful.commits             Counter
batch.job.remaining.operations       Gauge (if known)
batch.partition.status.count         Gauge by bounded status
batch.partition.progress.age         Gauge for suspect partitions aggregate
batch.executor.start.delay           Timer
batch.executor.queue.depth           Gauge
batch.executor.rejected              Counter
batch.middleware.request.age         Timer
batch.middleware.reply.pending       Gauge
batch.middleware.redelivered         Counter
batch.job.reconciliation.missing     Gauge
batch.job.reconciliation.duplicate   Gauge
```

**Never use per-item, per-message, per-partition, or per-job-execution IDs as long-lived metric labels** if thousands or millions of values exist. Keep tags bounded (`jobName`, `stepType`, `workerGroup`, `reasonCode`, `status`) and store per-partition details in paginated read models, traces, or logs.

### 13.4. Alerting on rate of change and sufficient samples

Alerting on `READ_COUNT=0` in a single snapshot is far too noisy. Recommended policy:

```text
Potential stall:
  Job status STARTED
  AND useful commits rate below workload baseline
  AND no relevant progress for 3 consecutive windows
  AND job is not intentionally paused/stopped

Saturation:
  executor active/max ~ 100%
  AND queue oldest age growing
  AND accepted/sent > completed/sustained

Database pressure:
  Hikari pending high
  AND acquire p95 increased
  AND database lock waits/transactions increased

Correctness incident:
  reconciled missing/duplicate business effects > approved threshold
```

This is **alert policy pseudocode**, not copy-paste Prometheus/Actuator config. Tune thresholds to workload size, chunk/partition service times, SLAs, and **data freshness**. If a job legitimately runs through idle input windows, a unique commit rate of 0 is normal.

### 13.5. Illustrative Prometheus queries

If your app registers a custom `batch.job.useful.commits` Counter tagged with `job`, Prometheus naming conventions typically allow:

```promql
sum by (job) (
  rate(batch_job_useful_commits_total[5m])
)
```

If `batch.executor.start.delay` is exported as a histogram:

```promql
histogram_quantile(
  0.95,
  sum by (le, pool) (
    rate(batch_executor_start_delay_seconds_bucket[5m])
  )
)
```

**These are illustrative PromQL queries** assuming your meters/exporters actually emit those series. `publishPercentileHistogram()`/SLO buckets and exporter configuration determine whether `_bucket` series exist; never compute a p95 SLO from a Timer exposing only sum/count and claim it is an exact quantile.

### 13.6. Telemetry itself can lag

- `lastMetadataReadAt` differs from `lastWorkerHeartbeatAt`.
- Read replicas experience replication lag.
- Micrometer counters reset on worker restarts; ensure rate calculations handle resets.
- APM trace sampling may drop slow paths.
- Histograms include only tasks that **started/completed**, excluding pending tasks or hanging timeouts.
- Collector/Prometheus scrape failures do not mean the business job failed.

Dashboards must display **source freshness, sample counts, and explicit unknown/no-data states**—never display "0 ms latency" when samples are missing.

## 14. Computing Actionable ETAs and "Slowness"

A runbook must answer: **if we change nothing, how much longer will the job take?** A trustworthy ETA cannot rely solely on `partitionsCompleted / partitionsTotal` when workloads are skewed.

### 14.1. ETA from remaining workload

With an **immutable manifest** and an accurate business ledger:

\[
\mathrm{ETA}_{rough} =
\frac{\mathrm{RemainingUniqueOperations}}
     {\mathrm{RecentUsefulCommitsPerSecond}}
\]

Example:

```text
Remaining unique operations = 4,000,000
Observed useful throughput  = 2,000 operations/s
ETA rough                   = 2,000s ~ 33.3 minutes
```

This is a **rough estimate** assuming steady throughput. If throughput=0, ETA is **unknown/blocked**—never divide by 0. If source inputs keep arriving and the denominator is unsealed, label it "estimated/not-sealed."

### 14.2. Critical partition governing makespan

With fixed partition scopes and single owners per partition:

\[
T_{\mathrm{remaining},i} \approx \frac{w_i}{r_i}
\]

`max(T_remaining,i)` across active partitions acts as a **lower bound** on makespan when assigned work cannot be split further. Pending partitions must additionally factor in queue/admission and scheduling delays.

For instance, 7 partitions finished while 1 partition still has 2 million records at 200/s → **2.8 hours**. Even though 7/8 partitions = 87.5%, the job is nowhere near done. Adding workers will not speed up that final partition if scope/ordering prevents splitting it.

### 14.3. Deadline margin

\[
\mathrm{DeadlineMargin} =
\mathrm{BusinessDeadline}
-(\mathrm{Now}+\mathrm{ETA}_{rough})
\]

With `BusinessDeadline=06:00`, `Now=05:30`, and `ETA=45 minutes`, margin = **−15 minutes**: the job risks missing its deadline. Yet an ETA measured 1 minute after a DB failover is noisy; use 1/5/15-minute rolling windows and assign confidence levels.

### 14.4. Confidence labels

| Label | When to apply | How to display |
| --- | --- | --- |
| **High confidence** | Sealed manifest, steady throughput, many samples, no major retries | Point ETA + narrow range |
| **Medium** | Skew present, recent deploy/scale, estimated counts | Wider ETA range |
| **Low** | Stalls, high rollbacks/retries, unknown partitions | Uncertain ETA |
| **Unknown** | Unknown denominator or useful rate=0 | Do not display a fake completion time |

When deadlines are tight, operators may still need to act early while ETA confidence is low, but never present a rosy estimate derived from raw `readCount` as a reliable forecast.

## 15. Operational Decision Table: Mitigation by Symptom

| Observed evidence | Primary hypothesis | Low-risk action | Action to avoid |
| --- | --- | --- | --- |
| `CPU≈100%`, low GC, DB has headroom | CPU-bound processor | Profile, modestly add worker capacity, verify scaling efficiency | Blindly raising `chunkSize` |
| `GC pause`/heap spikes on large chunks | Allocation/memory pressure | Lower concurrency/chunk size on compatible runs, profile allocations | Granting unbounded heap |
| High `Hikari.pending`, high DB locks | JDBC contention | Throttle producers, reduce workers, address locks/SQL | Raising max worker threads |
| Healthy business DB, deep executor queue, active near core | Executor queue policy | Check `core`/`max`/`queueCapacity`, enforce bounded admission | Only raising max behind a huge queue |
| Broker ready low yet unacked/prefetch high | Client buffer wait | Test lower prefetch/better fairness, check listener concurrency | Assuming ready=0 means empty |
| Fast worker commits, growing reply pending | Manager/reply bottleneck | Measure reply channel/correlation/`JobRepository` | Adding request producers |
| One partition far slower yet progressing | Partition skew/hot scope | Optimize scoped reader/query; plan repartition for **next run** | Parallelizing the same live scope |
| Climbing `ROLLBACK_COUNT`, DB deadlocks | Retry storm/locks | Bounded backoff, lower concurrency, fix key ordering | Infinite retries |
| Stale `LAST_UPDATED`, live heartbeat & CPU | Long chunk/metadata cadence | Monitor chunk age/DB, collect stacks, wait within budget | Auto-marking `FAILED` |
| Stale `LAST_UPDATED`, worker confirmed dead | Lost worker | Verify fencing/metadata/restart plan | Ad-hoc SQL status updates |
| `COMPLETED` yet ledger missing rows | Correctness/RPO issue | Reconcile, repair, audit failover | Closing incident by status |
| Schema mismatches/DLQ spikes post-deploy | Protocol incompatibility | Halt new-version emission, deploy dual-read/route/replay | Purging queues |

**One change at a time:** record before/after values of `useful commits/s`, p95/p99 queue/DB latency, CPU/GC, retries, error rates, and `missing/duplicate effects`. Changing one primary variable tells you whether improvement came from your fix or merely an input burst ending.

### 15.1. Every change needs a recovery/rollback plan

Suppose you plan to increase worker concurrency from 8 to 12:

1. Verify the business DB has **headroom** for additional concurrent writers/readers.
2. Verify thread safety and lock contention; assess ordering/partition-scope impact.
3. Apply via canary or at a valid step boundary—**never blindly restart** a running `StepExecution`.
4. Watch unique commits/s and DB p99 together across several observation windows.
5. If DB locks or errors rise, revert to 8 and throttle offered rate.
6. Record config versions and change tickets; never allow two automations to adjust concurrency simultaneously.

**Stop condition:** any change causing missing/duplicate business effects or breaking restartability must be rolled back/fixed even if raw throughput appears higher.

## 16. Stop, Restart, Resume: When Is It Safe vs. Unsafe?

A slow job does not automatically require stopping. Stopping at the wrong time can force **reprocessing millions of records tomorrow**, or with remote workers create two parallel owners on the same partition.

### 16.1. Three decisions to keep separate

| Decision | When appropriate | What to verify |
| --- | --- | --- |
| **Keep running and shed upstream load** | Workers still progressing, DB overloaded, job can still recover | SLA margin, business data consistency, backpressure controls |
| **Request controlled stop** | Cannot meet deadline or need to pivot to a recovery plan | Step stop semantics, checkpoints, remote ownership, timeouts |
| **Restart a `JobInstance`** | Prior attempt validly stopped/failed, inputs/checkpoints unchanged, idempotent writer | Old workers fenced, `JobRepository` state, identifying params |

### 16.2. `JobOperator.stop` does not mean the process stopped immediately

Spring Batch supports requesting an execution stop via `JobOperator.stop(jobExecutionId)` or an equivalent management API. The stop call may return **request accepted**, yet:

- Batch steps typically honor stop signals only at **safe points**, potentially waiting for an active chunk/transaction to finish.
- A worker blocked in a JDBC/network call may not stop promptly.
- A remote manager may not know whether workers received the stop signal.
- Metadata may read `STOPPING` while business effects continue committing.

Therefore, **never start another execution on the same scope solely because `stop(...)` was called**. Verify terminal status and ownership across live workers and the database.

### 16.3. Pre-restart checklist

1. **Input snapshot/manifest** remains stable: files, ranges, API cursors, or query scope unchanged.
2. **Identifying `JobParameters`** unchanged for the same `JobInstance`; never invent `run.id=timestamp` to bypass guards.
3. `ExecutionContext`/serializers/readers can deserialize saved checkpoints.
4. Writers and external side effects have idempotency/ledger guards or reconciliation is complete.
5. Business DB and `JobRepository` point to valid primary/recovery points post-failover; RPO/RTO known.
6. Pending/unacked broker messages and reply correlations have a reconciliation plan—no blind replays.
7. Old remote workers are stopped or **fenced**; zero duplicate scope ownership.
8. No other `JobExecution` for the same `JobInstance` is `RUNNING` in orchestration state.
9. Operator recorded request/approval and post-restart monitoring criteria.

### 16.4. Spring Batch restart mechanics

Spring Batch supports restarting from `JobRepository`/`StepExecution`/`ExecutionContext` when a job is marked restartable. Steps already `COMPLETED` are normally skipped unless configured otherwise (such as `allowStartIfComplete`). A failed `StepExecution` can resume from its saved checkpoint if readers/writers and `JobRepository` are designed for restart.

**Never conclude "it will resume at item 5001" solely because `READ_COUNT=5000`.** Checkpoints may store file offsets, page keys, resource URIs, and transaction boundaries; meanwhile DB writes and reply persistence may span separate transactions.

### 16.5. Stop/restart decision flow

```mermaid
flowchart TD
    A["Slow job risking SLA breach"] --> B{"Useful business progress occurring?"}
    B -->|"Yes"| C{"Can throttle/tune while preserving correctness?"}
    C -->|"Yes"| D["Small mitigation, re-measure, continue"]
    C -->|"No"| E["Evaluate controlled stop"]
    B -->|"No"| E
    E --> F{"Old workers / in-flight requests controlled?"}
    F -->|"Not yet"| G["Pause new dispatch, investigate, fence/reconcile"]
    G --> F
    F -->|"Yes"| H{"Checkpoints + manifest + idempotency valid?"}
    H -->|"No"| I["Repair/compensate; no blind restart"]
    H -->|"Yes"| J["Stop/restart via Batch lifecycle"]
    J --> K["Reconcile ledger + metadata + broker"]
```

### 16.6. When NOT to restart immediately

- Job is `STARTED` and workers are committing steadily; no reason to collide with another execution.
- DB failover in progress with **unknown commit outcomes** not yet reconciled.
- An old remote worker is still alive and unfenced.
- Reader source changed ordering or snapshot; old checkpoints risk gaps/duplicates.
- `ExecutionContext`/message schema changed and new workers cannot parse old state.
- External non-transactional business API lacks idempotency keys.
- A partition is executing an external operation that cannot be safely aborted.

In these cases, **restore state and correctness first**, then decide on reruns or compensation.

## 17. Verifying Completeness via Manifest and Business Ledger

A performance runbook must finish at **business outcomes**, not merely `BatchStatus.COMPLETED`. At high scale, pair an **immutable input manifest** with an **operation ledger** or equivalent verification store.

### 17.1. Example reconciliation model

The illustrative tables below belong to the **application**, not Spring Batch:

```sql
CREATE TABLE app_expected_operation (
    run_manifest_id VARCHAR(120) NOT NULL,
    tenant_id BIGINT NOT NULL,
    operation_id VARCHAR(120) NOT NULL,
    PRIMARY KEY (run_manifest_id, tenant_id, operation_id)
);

CREATE TABLE app_applied_operation (
    run_manifest_id VARCHAR(120) NOT NULL,
    tenant_id BIGINT NOT NULL,
    operation_id VARCHAR(120) NOT NULL,
    canonical_payload_hash VARCHAR(128) NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (run_manifest_id, tenant_id, operation_id)
);
```

This schema is for **exercises and recovery design**, not a recommendation to alter production schemas mid-incident. `canonical_payload_hash` catches identical operation IDs carrying different payloads; compute it from a stable encoding/semantic contract, never Java's `hashCode()`.

### 17.2. SQL to find missing operations

```sql
SELECT e.run_manifest_id,
       e.tenant_id,
       e.operation_id
FROM app_expected_operation e
LEFT JOIN app_applied_operation a
  ON a.run_manifest_id = e.run_manifest_id
 AND a.tenant_id = e.tenant_id
 AND a.operation_id = e.operation_id
WHERE e.run_manifest_id = :manifestId
  AND a.operation_id IS NULL
ORDER BY e.tenant_id, e.operation_id
LIMIT 100;
```

If rows return, distinguish **legitimately pending**, **approved skipped**, and **genuinely missing** once the job and drain finish. Never report data loss while the job is still running or the ledger snapshot is stale.

### 17.3. SQL to find unexpected effects

```sql
SELECT a.run_manifest_id,
       a.tenant_id,
       a.operation_id
FROM app_applied_operation a
LEFT JOIN app_expected_operation e
  ON e.run_manifest_id = a.run_manifest_id
 AND e.tenant_id = a.tenant_id
 AND e.operation_id = a.operation_id
WHERE a.run_manifest_id = :manifestId
  AND e.operation_id IS NULL
LIMIT 100;
```

An applied operation absent from the manifest indicates a **scope violation**, run mismatch, or broken ledger correlation. Investigate before deleting any row.

### 17.4. A primary key alone does not guarantee transactional correctness

`app_applied_operation` enforces uniqueness, yet business effects are protected against duplicates only if:

1. Operation IDs are inserted/claimed per contract **before side effects** (or atomically with them).
2. On conflict, **payload hash/semantics** are verified to match (never silently ignore mismatched IDs).
3. Ledger markers and business writes share **the same transaction** when targeting the same database.
4. For external APIs outside the transaction, idempotency keys, compensation, or an outbox are enforced.
5. Pre/post-commit crashes, redeliveries, and restarts are explicitly tested.

For instance, **balance += delta** is not idempotent solely via an `UPSERT` on the target row if the same delta replays. A ledger/unique operation ID or business-level exactly-once protocol is mandatory.

### 17.5. Relationship between metadata and business ledger

| Metadata | Business ledger | Decision |
| --- | --- | --- |
| `STARTED` | Unique commits rising | Job progressing; metadata may simply lag |
| `STARTED` | Flat while workers alive | Diagnose DB/queue/CPU/long chunks |
| `FAILED` | Partial effects committed | Idempotent restart; never assume full-job rollback |
| `COMPLETED` | All expected IDs present, zero unexpected | Basis to close correctness check |
| `COMPLETED` | Missing operations | Correctness incident; do not close by status |
| `STOPPED` | In-flight requests remain | Drain/reconcile before restarting |
| `UNKNOWN` | Ledger contains effects | Preserve audit and verify ownership/RPO |

### 17.6. Retention and verification timing

Never continuously full-scan a ledger of hundreds of millions of rows just to compute ETA; use counters, materialized snapshots, or appropriate monitoring estimates. Run full reconciliation at **end-of-job milestones, partition completions, checkpoint windows**, or incidents using budgeted resources.

`JobRepository` and business ledger retention must support post-failure triage and recovery. Purging old metadata or ledger rows too early makes it hard to detect duplicate effects during future DLQ replays.

## 18. Diagnostic Case Studies

Figures below are **hypothetical illustrative examples**, not production telemetry.

### 18.1. Case A — Low CPU yet job slow due to DB locks

```text
Workers                      16
CPU worker                   25%
Hikari pending connections   40
DB lock wait p95             4.0s
Executor active threads      16/16
Useful commits/s             300 (previously 1,500)
```

**Diagnosis:** workers are mostly **blocked on the DB**, so low CPU does not mean room to scale. Inspect `pg_blocking_pids`, transaction durations, and hot partition keys.

**Intervention:** throttle new dispatches/concurrency first, coordinate with DB owners to resolve locks, then ramp back up gradually. **Never add worker threads** when the database is already overloaded.

**Verification:** Hikari pending drops, lock wait p95 drops, useful commits/s recovers, rollbacks do not climb, zero duplicate effects.

### 18.2. Case B — `maxPoolSize=32` yet only 4 workers run

```text
executor core=4, max=32, queueCapacity=10000
queued tasks: 1,500
activeCount: 4
business DB: available connections plentiful
submit-to-start p95: 120s
```

**Diagnosis:** `ThreadPoolExecutor` fills the queue after core before spawning threads up to max. An oversized queue masks under-allocated concurrency.

**Intervention:** test raising `corePoolSize` or using a smaller bounded queue in staging; verify thread-safe readers/writers and DB headroom. Apply pool config changes at a safe deployment/run boundary.

**Verification:** active workers genuinely rise, **unique commits/s increases**, queue age drops, and memory/DB stay healthy.

### 18.3. Case C — Dashboard shows partitions nearly done, yet ETA is huge

```text
37/40 logical partitions COMPLETED
Remaining partitions estimated work:
  p37 = 5k items
  p38 = 7k items
  p39 = 3,000k items, 400 items/s
```

**Diagnosis:** progress by partition count is 92.5%, yet partition p39 needs ~**125 minutes** at its current pace. No other worker will automatically split p39 mid-run on a fixed scope.

**Intervention:** profile p39's SQL/reader/writer, check hot keys, and redesign partitioning for the next run. Never carve up a live running p39 range to assign overlapping slices to another worker.

### 18.4. Case D — Broker queue empty yet reply backlog high

```text
request ready queue = 0
consumer unacked = 700
worker business commits p95 = 120 ms
manager pending correlations = 850
reply handler queue = 600
request→reply p99 = 15 s
```

**Diagnosis:** work passed the request broker, yet **client prefetch/reply processing** is lagging. Distinguish 700 unacked requests from 600 pending replies—never add them together as unique logical counts.

**Intervention:** inspect prefetch, worker DB, reply consumer, and manager aggregation/`JobRepository`; **do not add request producers**.

### 18.5. Case E — Job slows down after message schema upgrade

```text
worker-v1 replicas still consuming
manager-v2 emits schemaVersion=2
decode errors ↑
redeliveries ↑
DLQ ↑
unique commits/s ↓
```

**Diagnosis:** a mixed-version consumer pool cannot parse the new payload. Infinite retries never fix a permanent schema mismatch.

**Intervention:** disable v2 emission, roll out v2-capable dual-read consumers, drain/quarantine mixed messages safely; verify reply compatibility and business ledger before replaying. Never purge queues.

### 18.6. Case F — Worker crashes after commit, manager thinks chunk is undone

```text
worker committed operation IDs [A, B, C]
worker crashed before sending ChunkResponse
manager request timed out
broker redelivered request with same operations
```

**Diagnosis:** outcome from the manager's perspective is **unknown**, not definitely failed. If a writer increments balances non-idempotently, replays double the effect.

**Intervention:** verify ledger/unique operation keys, fix replay idempotency/ACK policy, manager correlation, and recovery flow. Never mint a new `JobInstance` for a blind rerun.

### 18.7. Case G — Metadata appears frozen due to a long chunk

```text
StepExecution STATUS=STARTED
LAST_UPDATED age=18 min
Worker heartbeat age=8 sec
Worker CPU=70%
current chunk active duration=17 min
Business DB committed progress not yet updated
```

**Diagnosis:** the worker is likely executing a very long chunk, not dead. Collect thread dumps and CPU/DB profiles, compare against chunk time budget, and avoid auto-restarting.

**Intervention:** preserve safety; if stopping is necessary, wait for a safe point within budget; afterward optimize chunk size, reader/processor memory, and checkpoints.

## 19. Testing the Runbook Before Incidents Happen

A runbook only works if operators can execute it in staging and telemetry accurately separates causes. Tests should preserve an **input manifest and output ledger** to verify performance **and** correctness.

### 19.1. Chaos and load-test matrix

| Test | Fault/load injection | Expected observability | Required action & invariant |
| --- | --- | --- | --- |
| 1. Normal baseline | Job against fixed input snapshot | Normal throughput and p95/p99 | Establish ETA/SLI baseline |
| 2. Large input | Scale items/file size, same schema | Duration grows with steady throughput | No false stall alerts |
| 3. CPU-bound processor | Inject synthetic CPU work | High CPU/threads, DB has headroom | Measured small scale-out, zero duplicates |
| 4. JVM GC pressure | Heavy allocations in processor | Elevated GC pauses/heap | Detect memory pressure |
| 5. JDBC pool saturation | Shrink pool in staging | Elevated Hikari pending/acquire | Backpressure, no retry storm |
| 6. DB row lock | Two partitions updating one test hot key | `pg_blocking_pids` catches blocker | Never auto-kill production sessions |
| 7. Slow query | Drop index in test DB | Elevated SQL duration | Do not blame broker |
| 8. Long transaction | Huge chunk with SQL delay | Sparse commits/locks/metadata updates | Do not auto-mark worker dead |
| 9. Executor core too small | `core=2,max=16`, large queue | Active pinned near core, rising pending age | Diagnose queue behavior |
| 10. Executor queue full | `core=max=2,queue=1` | Rising rejections, timer lacks rejected samples | Never silently drop tasks |
| 11. CallerRuns | Enable policy in staging | Producer self-throttles, lower send rate | No broken transactions/correlation |
| 12. Partition skew | One partition gets 80% of records | Max-partition ETA dominates | No duplicate scope execution |
| 13. Slow remote worker | Latch/delay in worker | Rising request age/unacked | Separate broker wait from worker service |
| 14. High prefetch | Large consumer prefetch, few threads | Low ready, high unacked/age | Measured prefetch reduction |
| 15. Stalled reply consumer | Pause reply listener | Workers commit, manager pending grows | No blind replays |
| 16. Worker crash before commit | Kill staging worker mid-chunk | Rollback + redelivery | Zero partial corrupt effects |
| 17. Worker crash after commit | Kill after DB commit, before ACK/reply | Redelivery; ledger entry exists | Zero double business effects |
| 18. Manager crash | Stop manager with in-flight requests | Pending correlations/restarts | Restart exact `JobInstance` |
| 19. DB failover | Simulate test DB primary switch | Connection errors/retries/RPO shifts | Reconcile `JobRepository` vs. business DB |
| 20. Broker outage | Briefly disconnect test broker | Send/reply timeouts | Bounded retries, zero lost inputs |
| 21. Message schema mismatch | Worker v1 reads v2 payload | Decode/DLQ spike | Quarantine + consumer rollback plan |
| 22. Poison item | Invalid payload in a chunk | Clear reason, bounded retries | Approved skip or fail/recovery |
| 23. Stale metadata | Collector/replica lag or long chunk | Old `LAST_UPDATED`, live worker | No duplicate restarts triggered |
| 24. Duplicate owner | Old/new workers on same scope with fencing test | Ownership alarm | At most one owner commits |
| 25. Job stop | Request stop mid-chunk | `STOPPING→STOPPED` after safe point | Never claim stop complete prematurely |
| 26. Restart checkpoint | Restart from real `ExecutionContext` | Correct input snapshot/range resumed | Exact unique effects |
| 27. High-cardinality metrics | 20,000 test partitions | Monitoring series/backfill pressure | Bounded tags, paginated dashboards |
| 28. Collector failure | Stop Prometheus/exporter | No-data/freshness alerts | Business job unaffected by telemetry |
| 29. Read replica lag | Dashboard reads stale metadata | Visible source freshness lag | Do not declare job dead |
| 30. Mixed-version rolling | Interleaved old/new manager/workers | Version/contract errors surfaced | No broken replies/restarts |

Inject faults only in **staging with synthetic/approved data**, with kill switches, backups, and strict isolation. Never take down shared production brokers or databases to "test a runbook."

### 19.2. Performance test evaluation rules

Every time one parameter changes, record:

```text
input snapshot / manifest ID
job name, JobInstance identifying params
application and dependency versions
worker pods, executor core/max/queue, chunk size
DB pools, broker prefetch/ACK/durability
warmup duration, offered rate, service load
start/end window and source freshness
unique committed operations/s
read/write/skip/rollback/commit rates
p50/p95/p99/max of relevant latency
rejected/canceled/timeouts and in-flight count
missing/duplicate effects after recovery
```

**Never quote p99 from successes alone** to represent all offered requests when timeouts or rejections occur. Never add broker p99 + DB p99 + reply p99 to report an overall p99. Never compare two runs with different input datasets, DB cache states, or durability guarantees and attribute the difference solely to worker count.

### 19.3. Chaos drills with explicit pass/fail criteria

A **worker crash after business commit, before reply** drill passes only when:

1. Broker/manager show the request is unaccounted for, without falsely reporting success.
2. Logical requests recover under the retry/restart contract.
3. The ledger detects already-committed operation IDs.
4. Replays **produce zero double business effects**.
5. Final Job/`StepExecution` reaches an appropriate status or triggers clear unknown-outcome triage.
6. Dashboard useful progress counts each operation once.
7. Zero orphaned in-flight messages remain outside retention/DLQ policy.

If a drill measures "job restarted cleanly" yet business balances doubled, the drill **failed** even with `BatchStatus.COMPLETED`.

### 19.4. Measuring the cost of the runbook and telemetry

Diagnostic queries can slow down `JobRepository` if operators run full-table scans against the primary. During drills, measure:

- SQL duration/QPS of runbook queries, enforcing `statement_timeout` and filters.
- Worker CPU/GC overhead from added tracing/listeners.
- Prometheus cardinality and memory footprint.
- Network/log volume of step/partition event sampling.
- Time to detect, time to classify, time to mitigate, time to recover.
- Total unique operations processed accurately during the incident.

Observability must serve recovery—**never become a new bottleneck**.

## 20. Operational Governance, Authorization, and Incident Coordination

### 20.1. Clear role separation

| Role | Permissions and responsibilities |
| --- | --- |
| **Incident commander/operator** | Locks `JobInstance`/scope, timeline, prioritizes data safety, coordinates changes |
| **Application/Spring Batch owner** | Evaluates restartability, code thread safety, chunk/partition semantics |
| **DB owner/DBA** | Verifies locks, slow SQL, pool budgets, DB failover/RPO |
| **Messaging owner** | Inspects broker ready/unacked queues, replies, DLQs, prefetch, persistence |
| **Platform/Kubernetes owner** | Monitors pod health, CPU throttling, OOM, autoscaling, graceful shutdown |
| **Business/data owner** | Owns SLA, approved skips, ledger correctness, approves/rejects compensation |

In smaller teams, one engineer may hold multiple roles. What matters is **a single decision coordinator**; never let two people simultaneously tweak worker counts, broker prefetch, and DB pools until cause and effect are unrecognizable.

### 20.2. Rules for high-risk actions

Require explicit approval and safeguards before:

- Terminating a DB session holding a transaction of unknown business state.
- Stopping/restarting a `JobExecution` with external side effects.
- Purging a broker queue/DLQ or resetting retry counts.
- Editing `BATCH_*`/`ExecutionContext` metadata via SQL.
- Creating a new `JobInstance` against an already-processed input snapshot.
- Changing partition bounds or retry behavior while old workers remain active.
- Disabling message persistence or delivery acknowledgments for speed.
- Deploying incompatible DB/message schema changes across a mixed-version cluster.

The default runbook **discourages** all of these. If unavoidable, require owner review, backups/provenance, a reconciliation plan, and compensation capability.

### 20.3. Protecting logs and observability data

`JobParameters`, `ExecutionContext`, `EXIT_MESSAGE`, broker message bodies, and thread dumps can contain file paths, tenant IDs, SQL literals, and PII. Never post raw contents into broadly accessible dashboards or Slack channels.

Grant read-only roles for metadata/DB diagnostics, redact error descriptions, mask secrets, and audit who executed stops/restarts/interventions. Logs and traces need retention long enough for RTO/RCA without hoarding sensitive payloads indefinitely.

### 20.4. Communicating deadline status

Instead of reporting "Job is 10% left," send structured updates:

```text
Job: reconcileTransactions / JobInstance 501
Business deadline: 06:00 UTC+7
Snapshot: 05:32 (freshness 11s)
Partition progress: 28/40 completed (70% by partition count)
Business committed progress: 41% (ledger watermark at 05:31)
Useful throughput: 1,200 operations/s (5m average)
ETA: 55–75 minutes, LOW confidence due one hot partition
Working hypothesis: DB row lock contention on partition p39
Mitigation: reduced new partition admission, under observation
Correctness: no missing/duplicate confirmed yet; full audit pending
Next decision: after 3 more telemetry windows or if error rate spikes
```

All figures above are **hypothetical examples to illustrate an incident update**; never copy them into live reports. `partition count`, `ledger progress`, and `ETA` must cite clear sources and freshness.

## 21. Incident Record and Postmortem Template

A structured record lets teams compare incidents and avoid repeating diagnostics from scratch:

```yaml
incidentId: batch-slow-2026-11-26-001
service: SPRING_BATCH_SCALING_OPERATIONS
jobName: reconcileTransactions
jobInstanceId: 501
jobExecutionId: 902
manifestId: immutable-input-v7
deadline: "2026-11-26T06:00:00+07:00"
observedAt: "2026-11-26T05:32:00+07:00"
symptoms:
  - useful-commits-rate-below-baseline
  - database-lock-wait-high
dataSources:
  - batch-jobrepository-readonly
  - business-ledger-watermark
  - worker-micrometer
  - postgres-activity-snapshot
hypothesis: "hot-row DB lock contention"
action:
  - "throttle new partition dispatch"
validation:
  - "useful commits/s up"
  - "Hikari pending down"
  - "no new duplicate effects"
status: INVESTIGATING
```

This is an **operational incident record template**, not Spring Boot config or lesson status metadata. `status: INVESTIGATING` is unrelated to `BatchStatus` and must not be written into Spring Batch metadata.

### 21.1. Postmortem questions

1. **Detection:** how was the slowdown caught, and which SLI triggered the alert?
2. **Impact:** by how much did the job miss its deadline, and which scopes/data were affected?
3. **Root cause:** what proven technical root cause occurred (more specific than "DB was slow")?
4. **Contributing factors:** partition skew, pool sizing, retry storms, schema mismatches, observer lag?
5. **Timeline:** deploys/config changes, first degraded metric, mitigation, restart, recovery, and reconciliation.
6. **Correctness:** were there missing/duplicate business operations, DLQ spills, or dangling replies?
7. **Preventive actions:** indexes, partition key redesign, canaries, backpressure, SLO/alerts, failure-window tests.
8. **Verification:** which tests prove the fix works without breaking restartability?

Action items should include **owners, pass criteria, and verification milestones**—for example, "reduce p95 DB lock wait below workload threshold in staging at 8→16 workers with zero duplicates under crash-after-commit tests," rather than vague "optimize system."

## 22. Common Slow-Job Anti-Patterns

| Anti-pattern | Why it is wrong | Better alternative |
| --- | --- | --- |
| **Checking only `BatchStatus.STARTED`** | Metadata status does not prove progress | Delta counters, heartbeats, and useful commits |
| **Old `LAST_UPDATED` → assuming dead worker** | Long chunks/DB locks/replica lag age metadata | Triage across worker/process/DB/clock |
| **Using completed partition count as % data** | Partition sizes may be skewed | Manifest + separate estimated/unique item progress |
| **Querying only the latest `JobExecution`** | Misses partitions completed in prior attempts | Group by logical partition across `JobInstance` |
| **Summing `READ_COUNT` across restarts** | Replayed items get counted multiple times | Keep attempt counters separate; count unique ledger rows |
| **Low CPU → adding worker threads** | Workers may be blocked on DB/pool/network | Inspect thread dumps, Hikari pending, locks |
| **Raising `maxPoolSize` behind a huge queue** | Pool may stay pinned at core size | Understand core→queue→max and benchmark |
| **Infinite queue growth to stop rejections** | Masks overload while inflating latency/heap | Bounded admission and backpressure |
| **Using `DiscardPolicy` to lower p99** | Drops tasks while timers only measure survivors | Reject transparently; preserve work |
| **Reading Timer p99 without timeouts/pending** | Histograms miss hung/pending requests | Track queue age, in-flight, errors, sample counts |
| **Checking only broker ready queue depth** | Backlog hides in prefetch/unacked/reply queues | Combine ready + unacked + age + reply pending |
| **Treating JMS reply timeout as DB rollback** | Worker may have committed before crashing | Ledger reconciliation / idempotent replay |
| **10x-ing chunk size mid-incident** | Inflates transaction/GC/rollback/message sizes | Benchmark by bytes/chunk/commit cost |
| **Changing partition bounds on restart** | Shifts ownership, creates gaps/overlaps, breaks checkpoints | Sealed plan + stable identity |
| **Minting new `runId`/timestamp to "restart"** | Creates a new `JobInstance`, replaying all inputs | Proper restart lifecycle and parameters |
| **SQL UPDATE on metadata to "unstick"** | Breaks optimistic locking and restart audit | Framework-supported recovery with owner review |
| **Killing DB blockers blind to transactions** | Triggers huge rollbacks and loses uncommitted work | Coordinate with DBA and assess safety |
| **Increasing DB pool on a single pod** | Total cluster DB connections can blow budget | Calculate capacity across entire cluster |
| **Scaling workers to clear a reply backlog** | Floods the manager with even more replies | Measure reply channel/aggregator/repository |
| **Infinite NACK on poison schema messages** | Causes redelivery storms and starves queues | Route permanent errors to durable quarantine |
| **Early ACK before DB commit for speed** | Crashing post-ACK loses input | Correct delivery/transaction boundaries |
| **Ignoring external side effects during retry** | DB rolls back while external API already succeeded | Idempotency/outbox/compensation |
| **Using `JobRepository` for full-table dashboard scans** | Adds latency to metadata DB | Filter/cache/read models/lag-aware replicas |
| **Quoting ETA from a brief post-failover window** | Rate is noisy and remaining scope unclear | Multi-window rates with ETA confidence |
| **Disabling monitoring during slowdowns** | Blinds triage and hides real recovery | Reduce telemetry overhead safely |
| **Logging raw `ExecutionContext`/message bodies** | Leaks secrets/PII | Redact, enforce RBAC, use structured reason codes |
| **Clearing `queueDepth` by purging** | Deletes unfinished logical requests | Quiesce/drain/reconcile per policy |
| **Closing incident solely on `COMPLETED`** | Metadata does not prove data correctness | Manifest-to-ledger audit |

### 22.1. One "faster" number is not enough

Suppose after tuning:

```text
Before:
  broker deliveries = 600/s
  business unique commits = 500/s
  missing operations = 0

After:
  broker deliveries = 1200/s
  business unique commits = 480/s
  missing operations = unknown
```

You cannot claim throughput **doubled**. Requests may simply be replaying/redelivering more frequently while actual completed business work dropped and correctness became unknown.

Genuine improvement means **unique correct commits/s rises**, tail latency/queue age stays within SLO, resource usage is sustainable, and restarts/failovers still neither lose nor duplicate side effects.

## 23. Slow-Job Operational Checklist

### 23.1. Confirm the incident and data sources

- [ ] Identified exact `jobName`, `JobInstance`, current `JobExecution`, identifying `JobParameters`, and input manifest.
- [ ] Confirmed business deadline, job wall-clock, SLA margin, and confidence-labeled ETA.
- [ ] Matched against a baseline with comparable input distribution and resource topology.
- [ ] Confirmed explicit **last-observed/freshness** across repository, workers, broker, ledger, and monitoring.
- [ ] Verified whether reads hit DB primary or replica, replication lag, and timezone normalization.
- [ ] Zero manual edits to `BATCH_*`/`ExecutionContext` and zero queue purges during diagnostics.
- [ ] Captured metrics/logs/traces snapshots with proper access and PII controls.

### 23.2. Progress and root cause

- [ ] Executed read-only SQL scoped by `JOB_INSTANCE_ID`/`JOB_EXECUTION_ID` within statement budgets.
- [ ] Measured deltas for `READ/WRITE/FILTER/SKIP/COMMIT/ROLLBACK` across at least two snapshots.
- [ ] Avoided summing counters across multiple restart attempts as unique progress.
- [ ] For partitioning, tracked planned/completed/pending/failed logical partitions and scopes.
- [ ] For multi-threaded steps, verified reader/writer thread safety and zero shared mutable cursor races.
- [ ] For parallel flows, mapped step dependencies and critical paths.
- [ ] For remote chunking, separated request queue, client prefetch, worker DB commits, and reply path.
- [ ] For remote partitioning, separated dispatch→worker start, processing, checkpoints, and result aggregation.
- [ ] Tracked useful business commits/s, or explicitly noted limitations if only attempt counters exist.
- [ ] Computed ETA from remaining work/critical partitions, not merely % partition count.

### 23.3. Resources, queues, and retries

- [ ] Inspected CPU/throttling, heap/GC, and thread dumps/lock contention alongside throughput.
- [ ] Checked Hikari active/idle/pending/acquire latency, DB blockers, and transaction durations.
- [ ] Separated `JobRepository` latency from business DB latency.
- [ ] Verified actual executor `core`/`max`/`queueCapacity`/`activeCount`/rejections in live config.
- [ ] Tracked queue oldest pending age rather than trusting Timers covering only started tasks.
- [ ] Cross-checked broker ready/unacked/prefetch/reply queues, redeliveries, DLQs, and send errors.
- [ ] Classified retry/skip/rollback storms into transient, permanent, and unknown outcomes.
- [ ] Enforced bounded retries, exponential backoff/jitter, and durable quarantine for poison messages.
- [ ] Did not scale workers/pools while downstream DB was already saturated.
- [ ] Did not weaken ACK/durability/transaction guarantees just for speed.

### 23.4. Actions and recovery

- [ ] Every mitigation change has an owner, timestamp, hypothesis, expected impact, and rollback threshold.
- [ ] Prioritized reversible changes: throttling/admission/canaries before major architecture edits.
- [ ] When stopping a job, `STOPPING` was never treated as stopped; remote worker states were verified.
- [ ] When restarting, confirmed exact `JobInstance`, input snapshot, checkpoint serializer, and partition names.
- [ ] Old workers confirmed stopped/fenced before reassigning the same logical scope.
- [ ] In-flight broker messages and unknown replies reconciled—no blind replays.
- [ ] Business writers backed by idempotency/ledgers or appropriate external compensation.
- [ ] Did not mutate identifying `JobParameters` arbitrarily to spawn a new run.
- [ ] Ran post-recovery manifest-to-ledger reconciliation for missing/duplicate/unexpected effects.
- [ ] Audited all approved skips per business policy; never treated DLQs as automatic success.

### 23.5. Verification and prevention

- [ ] Useful throughput recovered and ETA meets SLA or a business-approved alternative exists.
- [ ] p95/p99 DB/queue latency, errors/rejections/GC/retries remain within tolerance.
- [ ] Job/`StepExecution` statuses are terminal/valid and every logical operation is accounted for.
- [ ] Load tests include fixed data snapshots and pre/post-DB-commit crash tests.
- [ ] Tested worker/manager/broker/DB failovers, restart checkpoints, and duplicate ownership guards.
- [ ] Dashboards exclude high-cardinality operation IDs from metric tags and display data freshness.
- [ ] Runbook queries never overload `JobRepository` during incidents.
- [ ] Postmortem captures timeline, root cause, contributing factors, action items, and owners.

## 24. Summary

A **Slow Job Runbook** never begins with "add threads" or "restart the job"—it begins by **confirming the exact `JobInstance`, SLA, active data progress, and which layer is waiting on resources**. Spring Batch metadata tracks job/step execution attempts, yet `STARTED`/`LAST_UPDATED` are not heartbeats, `READ_COUNT` is not unique business commits, and a reply timeout does not prove a DB rollback.

For high-volume workloads, correlate at least four perspectives:

1. **Job/partition progress:** manifest, `StepExecution` counters, checkpoints/restarts.
2. **Service/resource capacity:** CPU/GC, executor threads/queues, Hikari/DB locks/I/O.
3. **Transport/distribution:** broker ready/unacked/prefetch, remote workers, reply correlation, retries.
4. **Business correctness:** unique committed operations, missing/duplicate detection, and recovery ledgers.

Once the bottleneck is isolated, prioritize **reversible, measurable mitigations**—such as throttling admission or small concurrency canaries—before deciding to stop/restart. Recovery is complete only when **every logical business item is accounted for with zero loss or duplication and clear checkpoint and ownership state**—not when a `queueDepth` chart hits 0 or a dashboard flashes green.

### Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — multi-threaded steps, parallel steps, partitioning, and remote chunking.
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html) — `spring.batch.*` metrics and Micrometer.
- [Spring Batch 5.2 — JobRepository Metadata Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html) — `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION` counters and contexts.
- [Spring Batch 5.2 — Domain Language](https://docs.spring.io/spring-batch/reference/5.2/domain.html) — `JobInstance`, `JobExecution`, `StepExecution`, and `BatchStatus`.
- [Spring Batch 5.2 — JobOperator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html) — stop/restart lifecycle.
- [Spring Batch 5.2 — Configuring a Step](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing.html) — chunk transactions and read/write flow.
- [Spring Batch 5.2 — Retry Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/retry-logic.html) — retry semantics.
- [Spring Batch 5.2 — Skip Logic](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring-skip.html) — permitted skips.
- [Spring Integration — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html) — request/reply adapters and broker semantics.
- [Spring Integration — Messaging Channels](https://docs.spring.io/spring-integration/reference/channel.html) — queue/executor/direct channel boundaries.
- [Spring Framework 6.x — `ThreadPoolTaskExecutor` API](https://docs.spring.io/spring-framework/docs/6.2.14/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html) — core/max/queue and `TaskDecorator`.
- [Java SE — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — queuing and rejection.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — latency histograms and percentiles.
- [Spring Boot 3.4 — Metrics and Observability](https://docs.spring.io/spring-boot/3.4/reference/actuator/metrics.html) — Actuator exporters and application observability.
- [PostgreSQL — `pg_stat_activity`](https://www.postgresql.org/docs/current/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW) — sessions, wait events, and query age.
- [PostgreSQL — `pg_blocking_pids`](https://www.postgresql.org/docs/current/functions-info.html) — blocking sessions and lock diagnosis.
- [PostgreSQL — Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — lock modes and deadlock considerations.
