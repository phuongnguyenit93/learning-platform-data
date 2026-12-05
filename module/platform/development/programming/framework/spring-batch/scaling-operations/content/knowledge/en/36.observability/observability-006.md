# Partition Progress Dashboard in Spring Batch: Seeing Real Work, Bottlenecks, and Restarts

## 1. Scenario: What Does “70% Partitions Completed” Mean?

A Spring Batch job imports 100 million records across multiple tenants, split into 40 partitions running on eight workers. Initially, the dashboard displays **28/40 partitions COMPLETED = 70%**. Operators expect the job to finish soon, yet the remaining eight partitions account for nearly 65% of total records and one partition is waiting on a database lock. The next day, a worker fails, the job restarts, and the dashboard counts **42 successful `StepExecution`s out of 40 partitions** because it summed history across multiple runs.

These two mistakes stem from different roots:

1. **Treating completed partition count as data percentage** even though partitions vary wildly in size.
2. **Counting `StepExecution` attempts instead of logical partitions**, causing restarts and retries to inflate completion counts artificially.

An accurate **partition progress dashboard** needs more than a single progress bar. It must clearly identify **which `JobInstance`**, **which partition plan/manifest**, **which execution attempt is running**, how much data is actually committed, how much work remains, and where the true bottleneck lies.

This lesson belongs to the **Observability** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module aims to scale Spring Batch on large datasets via **multi-threaded steps, parallel steps, partitioning, and distributed processing**, while measuring bottlenecks, preserving thread safety, handling retries/restarts, and operating jobs according to real resources. Thus, the dashboard serves both as a performance monitoring tool and as a **mechanism to verify recovery and work completeness**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish `JobInstance`, `JobExecution`, `StepExecution`, and **logical partition identity**.
- Calculate progress by **partition count**, **estimated items/bytes**, and **unique business operations** without double-counting attempts.
- Query the Spring Batch 5.2 `JobRepository` to aggregate per-worker partition status.
- Design a **partition manifest** as a durable denominator, including partitions not yet submitted.
- Add listeners to emit **commit progress snapshots** after each chunk and understand the consistency limits of those measurements.
- Use Micrometer/Prometheus/Grafana to monitor throughput, queue wait, skew, errors, liveness, and ETA.
- Distinguish local partitioning from remote partitioning; monitor brokers and replies without conflating them with `StepExecution` progress.
- Test dashboards under worker crashes, job restarts, metadata lag, database failovers, and duplicate scope ownership.

> **Version scope:** metadata tables, APIs, and examples target **Spring Batch 5.2.x**, Spring Framework 6.x, Spring Boot 3.x, Java 17+, PostgreSQL, and Micrometer. Spring Batch 6.x may differ in APIs/schemas; verify against your running version before applying code or SQL in production.

## 2. Identity Hierarchy: JobInstance → JobExecution → StepExecution

The dashboard must answer: **are we looking at the “logical job” or an “execution attempt”?**

```mermaid
flowchart TB
    JI["JobInstance 501: importOrders, manifest=v7"] --> JE1["JobExecution 901: FAILED"]
    JI --> JE2["JobExecution 902: STARTED (restart)"]
    JE1 --> SE11["StepExecution: workerStep:partition0001, COMPLETED"]
    JE1 --> SE12["StepExecution: workerStep:partition0002, FAILED"]
    JE2 --> SE22["StepExecution: workerStep:partition0002, STARTED"]
    JE2 --> SE23["StepExecution: workerStep:partition0003, STARTED"]
    PLAN["Partition plan: partition0001, 0002, 0003"] -. "Logical identity" .-> SE11
    PLAN -.-> SE22
    PLAN -.-> SE23
```

### 2.1. Four Identity Layers

| Layer | Example | Used for |
| --- | --- | --- |
| **JobInstance** | `501`, identified by job name + identifying `JobParameters` | A logical run that may span multiple restarts |
| **JobExecution** | `901` failed, `902` restarted | One execution attempt of the same `JobInstance` |
| **StepExecution** | `2102`: `workerStep:partition0002` | One run of a step/partition with its own counters and status |
| **Logical partition** | `partition0002` in `manifest=v7` | Stable unit of work to track **across attempts** |

In Spring Batch partitioning, `Partitioner` returns `Map<String, ExecutionContext>`. Key names like `partition0002` appear in actual step names like `workerStep:partition0002`; `ExecutionContext` carries the assigned range/file/tenant/bucket. Manager and workers may share a JVM or run in separate processes. **A partition name is not a worker pod ID**.

### 2.2. Restarts Add History, Not Logical Work

Consider partition `partition0002`:

```text
JobInstance 501 / logical partition0002
  Attempt 1: JobExecution 901, StepExecution 2102, FAILED, readCount=8,000
  Attempt 2: JobExecution 902, StepExecution 2207, STARTED, readCount=3,000
```

Never conclude `8,000 + 3,000 = 11,000 unique records completed`. Attempt 2 may resume from a checkpoint, replay some records, or face a shifted input snapshot. Always separate **attempt read counters** from **committed unique business items**.

If the goal is the **latest** status cell for each logical partition, pick the right attempt using `JobExecution.CREATE_TIME` / `StepExecution.STEP_EXECUTION_ID`. If the goal is reporting **retry overhead**, record and sum **attempts** with an explicit label rather than using them as a completion denominator.

### 2.3. Spring Batch Statuses vs. Inferred Dashboard Statuses

| Status / label | Framework or dashboard? | Meaning |
| --- | --- | --- |
| `STARTING`, `STARTED`, `STOPPING` | `BatchStatus` | Starting/running/stop requested in metadata |
| `COMPLETED`, `FAILED`, `STOPPED` | `BatchStatus` | Ended succeeded/failed/stopped per `StepExecution` |
| `ABANDONED`, `UNKNOWN` | `BatchStatus` | Edge cases requiring dedicated operational handling |
| **PENDING** | **Dashboard label**, not a built-in `BatchStatus` | Partition exists in the plan but has no matching `StepExecution` yet |
| **STALE/SUSPECTED_STALLED** | **Dashboard label** | No new progress signal during the observation window; **does not prove worker death** |
| **RETRYING/RESTARTED** | **Inferred dashboard label** | Execution history shows prior attempts or retry events |
| **RECONCILIATION_REQUIRED** | **Business dashboard label** | Metadata and committed data do not reconcile |

**Important:** `BatchStatus.STARTED` is the **last persisted status**, not a live heartbeat proving the process is alive. `LAST_UPDATED` is when metadata was persisted, which does not necessarily update every few seconds during long chunks or transactions.

### 2.4. When Not to Partition Dashboards by `StepExecution`

A **multi-threaded step** can run many chunks in parallel inside **one `StepExecution`**. A **parallel flow** has multiple steps that were not necessarily created by a `Partitioner`. Do not force a partition dashboard pattern as though every thread or chunk has its own `StepExecution`.

With **remote chunking**, the manager dispatches `ChunkRequest` messages over a broker and workers act as message consumers/`ChunkProcessor`s; typically there is no separate worker `StepExecution` per chunk like in remote partitioning. To build an **in-flight chunk** dashboard, design dedicated request/reply correlation and worker metrics.

## 3. Pick Your Progress Denominator Before Showing Percentages

### 3.1. Partition-Count Progress

If a finalized manifest contains `P` logical partitions:

\[
\operatorname{PartitionCompletion} =
\frac{N_{\mathrm{logical\ partitions\ COMPLETED}}}{P}
\times100\%
\]

For example, `28/40=70%`. Label this strictly as **“70% of partitions completed”**, never **“70% of data”** when partitions differ in size.

**Never default to `gridSize` as the denominator**: `gridSize` is only a hint; a `Partitioner` may return a different number of entries, omit empty partitions, or emit a fixed partition count regardless of grid size. The best denominator is the **number of logical partitions in the finalized actual plan**, not worker count or pool thread count.

### 3.2. Weighted Progress by Estimated Item Count

Suppose the manifest supplies `estimated_items_i` for partition `i`, with a consistent data source/snapshot and counting semantics. When each partition has a trustworthy completed count `done_i`:

\[
\operatorname{WeightedProgress} =
\frac{\sum_i \min(done_i, estimated_i)}
     {\sum_i estimated_i} \times100\%
\]

Here `done_i` must carry **clear semantics**: checkpointed items, committed logical operations, or a business-source metric. Never treat `READ_COUNT` directly as **committed business rows**.

Example:

| Partition | Estimated items | Completed per ledger | Partition share |
| --- | ---: | ---: | ---: |
| partition0001 | 10,000 | 10,000 | 100% |
| partition0002 | 10,000 | 10,000 | 100% |
| partition0003 | 80,000 | 20,000 | 25% |
| partition0004 | 100,000 | 0 | 0% |
| **Total** | **200,000** | **40,000** | **20% by items** |

In this example, **2/4 partitions completed = 50% by partition**, whereas **20% of items are completed**. The dashboard should display both percentages **side by side**, clearly noting source and confidence.

### 3.3. Estimated, Exact, and Unknown Denominators

| Input | Exact denominator available? | How to display |
| --- | --- | --- |
| Immutable file with verified record count | Possibly, if parser/skip rules are defined | `x/y records` with snapshot checksum |
| Sparse ID query range without pre-count | Uncertain | Separate `rowsProcessed` and `rangeCovered` |
| Continuously changing streaming input | Usually no | Throughput, backlog, watermark; avoid fake percentages |
| Partitioned by byte-sized files | Bytes known, record count unknown | Byte progress and file completion, annotated |
| Dynamic cursor/paging API source | Denominator can shift | Page/token progress, plus input snapshot if available |
| Remote partitioning by tenant | Tenants countable, weights skewed | Count + estimated/actual records per tenant |

If `estimated_items_i` is only a forecast, actual counts may come in higher or lower. Label it **“estimated”** on the dashboard rather than silently clamping at 100% while work continues or flagging 110% as an automatic incident. You can display **100% once logical partition completion is confirmed** alongside the forecast variance.

### 3.4. Skips/Filters and Why “Read” Differs from “Written”

In a chunk-oriented step:

- `READ_COUNT`: items successfully read by the reader as tracked by the step execution.
- `FILTER_COUNT`: items filtered out by the processor returning `null`.
- `WRITE_COUNT`: items passed to and recorded by the writer, **not always equal to affected DB rows**.
- `READ_SKIP_COUNT`, `PROCESS_SKIP_COUNT`, `WRITE_SKIP_COUNT`: skip counters by phase.
- `COMMIT_COUNT`, `ROLLBACK_COUNT`: transaction counters.

If 10,000 rows are read, 2,000 filtered, and 8,000 written, that can represent **100% completion of reading/transforming the partition**, even though `WRITE_COUNT=8,000`. Conversely, a writer using `UPSERT DO NOTHING` on existing events means **newly committed** logical operations differ from items handed to the writer.

**Every percentage bar must carry an explicit label:** “source items accounted for,” “business operations committed,” “files finalized,” or “logical partitions completed.” Never expose a meaningless `progress_percent` metric left to different UI screens to interpret differently.

### 3.5. ETA: Compute from Remaining Work, Not Partition Count Alone

When remaining items and relatively stable **useful throughput** are known:

\[
\operatorname{ETA}_{\mathrm{rough}} =
\frac{N_{\mathrm{remaining\ unique\ operations}}}
     {R_{\mathrm{useful\ operations/s}}}
\]

This is only a **rough estimate**. Partition skew, hot keys, resource pools, cold starts, retries, and unstarted partitions all shift the ETA. When `R_useful=0`, ETA must show **unknown/stalled**, never divide by zero or invent a completion timestamp.

When partition work cannot be subdivided mid-flight, total makespan is bounded by the **heaviest partition**; even with high aggregate throughput, one long-running partition dictates when the job finishes.

## 4. Observability Data Architecture: Metadata, Manifest, Metrics, Business Ledger

A trustworthy dashboard typically combines **four distinct sources**:

```mermaid
flowchart LR
    PLAN[("Immutable partition plan / manifest")] --> AGG["Progress aggregator / read model"]
    REPO[("Spring Batch JobRepository")] --> AGG
    METRIC["Workers: Micrometer + logs + heartbeats"] --> AGG
    LEDGER[("Business output / operation ledger")] --> AGG
    AGG --> API["Dashboard API / Grafana / UI"]
    API --> OPS["Operator: compare status, rate, liveness, data correctness"]
```

| Source | Authoritative for | What it cannot prove |
| --- | --- | --- |
| **Partition plan / manifest** | Which logical partitions **ought to exist**, scope, estimated items, snapshot version | That workers ran or business effects committed |
| **`JobRepository`** | Persisted status and counters for `JobExecution`/`StepExecution` | Real-time liveness or external API outcomes |
| **Micrometer/logs/heartbeats** | Throughput, latency, queue wait, worker resources, most recent activity timestamp | Business completeness/uniqueness if metrics drop |
| **Business ledger / target DB** | Logical operations **actually committed** by business key | Which worker is active, queue depth, or why it is slow |

### 4.1. Do Not Poll `BATCH_STEP_EXECUTION` Every Second at Scale

`JobRepository` is on the hot path for metadata transactions and restarts. A dashboard polling thousands of partitions every second increases DB I/O, causes indirect lock contention, and lets monitoring interfere with the job itself.

Practical choices:

1. A **read-only progress service** backend taking periodic metadata snapshots (e.g., every 10–30 seconds depending on SLA).
2. Collectors/metrics scraping JVMs/workers on an independent cadence.
3. Maintaining a **materialized/read model** or cache keyed by `JobInstance` and partition identity.
4. Running **business reconciliation** per checkpoint/batch rather than scanning a hundred-million-row ledger table on every HTTP refresh.

This is a recommended design pattern; Spring Batch has no built-in `ProgressAggregator` component.

### 4.2. Update Cadence and Data Freshness

The dashboard must surface:

```text
lastMetadataReadAt   : 2026-11-26T03:40:00Z
lastWorkerHeartbeat  : 2026-11-26T03:39:57Z (custom metric)
lastBusinessAuditAt  : 2026-11-26T03:39:30Z
snapshotFreshness    : 3s / 30s / ...
```

Timestamps are examples. If the three sources differ by tens of seconds, **tiles do not represent an atomic distributed snapshot**. Never declare metadata and ledger “out of sync” solely from two samples captured at different instants; perform watermarked or transaction-consistent reconciliation before raising data-loss alerts.

### 4.3. Access Control and Security

Dashboards should run under a **read-only role** limited to required metadata, with zero privileges to update `BatchStatus` or `ExecutionContext` tables. Context contents, `JobParameters`, file paths, or tenant IDs may carry sensitive data; filter/redact per RBAC.

Never expose raw `EXIT_MESSAGE` values containing stack traces, connection strings, SQL, PII, or secrets to every dashboard viewer. Error panels should display a **reason code** and link to access-controlled logs.

## 5. Designing a Partition Manifest So the Dashboard Sees Unstarted Work

Querying `BATCH_STEP_EXECUTION` alone only reveals **already-created `StepExecution`s**; it misses planned partitions not yet dispatched or plans that drifted across restarts.

An application-level **immutable manifest** clarifies the picture:

```text
JobInstance 501 / manifest orders-v7
  expected:
    workerStep:partition0000, range [0, 250000)
    workerStep:partition0001, range [250000, 500000)
    workerStep:partition0002, range [500000, 750000)
    workerStep:partition0003, range [750000, 1000000)

JobRepository:
    0000 COMPLETED
    0001 STARTED
    0002 has no StepExecution yet
    0003 has no StepExecution yet
```

An accurate dashboard reports **1 COMPLETED + 1 STARTED + 2 PENDING**, not **1 COMPLETED / 2 discovered partitions = 50%**. The plan's denominator is **4**, not whatever row count happens to sit in metadata at poll time.

### 5.1. Illustrative PostgreSQL Manifest Table

This is an **application table**, not a default Spring Batch table:

```sql
CREATE TABLE app_partition_plan (
    job_instance_id BIGINT NOT NULL,
    manifest_id VARCHAR(120) NOT NULL,
    worker_step_name VARCHAR(100) NOT NULL,
    partition_name VARCHAR(100) NOT NULL,
    estimated_items BIGINT,
    scope_fingerprint VARCHAR(120) NOT NULL,
    plan_version VARCHAR(40) NOT NULL,
    PRIMARY KEY (
        job_instance_id, worker_step_name, partition_name
    ),
    CHECK (estimated_items IS NULL OR estimated_items >= 0)
);

-- Recommended read pattern by JobInstance + worker step when building the dashboard.
CREATE INDEX idx_partition_plan_manifest
    ON app_partition_plan (
        job_instance_id, worker_step_name, manifest_id
    );
```

`scope_fingerprint` is a hash/version of the partition contract, such as range bounds + tenant + input snapshot. It detects drift; it is **not a security key**. Manifest creation must align consistently with `JobInstance` launch rather than generating a fresh list from runtime config upon restart.

**Do not modify `BATCH_*` schema tables to add custom columns.** Keeping application tables separate simplifies Spring Batch upgrades and restricts dashboard privileges. Store only observability-needed fields in the manifest; apply access controls or truncation if ranges or file URIs contain sensitive details.

### 5.2. Can the Denominator Grow?

In a run with **dynamic task discovery**, the expected partition count can change. In that case:

- Never display `100%` while the system can still discover more work.
- Show `discoveredPartitions`, `sealedPlan`, and `remainingDiscovery`.
- Treat only a frozen/`sealed` manifest as a fixed denominator.
- If the architecture permits plan changes, version the plan, surface denominator changes, and explain why percentages **drop** when the plan expands.

In `Partitioner` + `ExecutionContext` checkpoint partitioning, **changing the plan across restarts is high-risk**. Most large-data batch jobs should freeze logical partitions per `JobInstance` and adjust only worker assignment or concurrency.

### 5.3. Partition IDs and Step Names Must Stay Stable

Spring Batch 5.2 uses keys returned by `Partitioner.partition(gridSize)` to name worker `StepExecution`s. If implementing `PartitionNameProvider` to optimize restarts, the returned names must **match prior names identically**. Any dashboard mapping by `partitionName` must preserve the same convention.

Avoid parsing names with `split(":")` assuming every worker step has exactly one colon unless enforced by contract. Ideally the manifest stores **both `workerStepName` and `partitionName`**, and the full step name is `workerStepName + ":" + partitionName` with explicit validation.

## 6. SQL 1 — Viewing All Partition Attempt History for a JobInstance

The following queries assume **Spring Batch 5.2's default `BATCH_*` schema** and PostgreSQL syntax. Adapt table prefixes/custom schemas to match your database. These are **read-only** queries and should run under a read-only role or against a read replica with known lag.

### 6.1. Attempt History from the Repository

```sql
SELECT ji.JOB_NAME,
       ji.JOB_INSTANCE_ID,
       je.JOB_EXECUTION_ID,
       je.CREATE_TIME AS job_execution_created_at,
       je.STATUS AS job_status,
       se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS AS step_status,
       se.READ_COUNT,
       se.WRITE_COUNT,
       se.FILTER_COUNT,
       se.READ_SKIP_COUNT,
       se.PROCESS_SKIP_COUNT,
       se.WRITE_SKIP_COUNT,
       se.COMMIT_COUNT,
       se.ROLLBACK_COUNT,
       se.CREATE_TIME,
       se.START_TIME,
       se.END_TIME,
       se.LAST_UPDATED
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE ji.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STEP_NAME LIKE 'partitionWorkerStep:%'
ORDER BY se.STEP_NAME, je.CREATE_TIME, se.STEP_EXECUTION_ID;
```

In this example, the worker step name is fixed as `partitionWorkerStep` and partition names contain no wildcard-breaking characters. If a worker step name contains `_` or `%`, use a wildcard-free prefix predicate:

```sql
-- Replaces the WHERE clause of the query above:
WHERE ji.JOB_INSTANCE_ID = :jobInstanceId
  AND LEFT(se.STEP_NAME, LENGTH(:workerStepName) + 1)
      = :workerStepName || ':'
```

**Never run `SUM(READ_COUNT)` across all rows and treat it as unique progress.** This query shows **attempt history**. It helps reveal which worker failed, how many times a partition restarted, and when anomalies happened.

### 6.2. Why Filter by `JobInstance`?

`JOB_EXECUTION_ID` represents **a single attempt**. If a dashboard shows progress for a `JobInstance` by reading only the latest `JobExecution`, partitions that already reached `COMPLETED` in a prior attempt and **did not re-run** vanish from view.

To display the current status of every logical partition, aggregate **across `JobExecution`s within the same `JobInstance`**, or use a materialized read model that properly merges history.

If you intentionally want **current-attempt performance**, filtering by `JOB_EXECUTION_ID` makes sense — just label it **“current attempt”**, not the full logical run.

## 7. SQL 2 — Selecting the Latest Status per Logical Partition

Within a `JobInstance`, a worker partition's full `STEP_NAME` can appear across multiple `JobExecution`s after restarts. To produce **one row per partition**, use a window function:

```sql
WITH ranked_attempts AS (
    SELECT je.JOB_INSTANCE_ID,
           je.JOB_EXECUTION_ID,
           je.CREATE_TIME AS execution_created_at,
           se.STEP_EXECUTION_ID,
           se.STEP_NAME,
           se.STATUS,
           se.READ_COUNT,
           se.WRITE_COUNT,
           se.FILTER_COUNT,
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
       STEP_EXECUTION_ID,
       JOB_EXECUTION_ID,
       STATUS,
       attempt_count,
       READ_COUNT,
       WRITE_COUNT,
       FILTER_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME,
       LAST_UPDATED
FROM ranked_attempts
WHERE attempt_rank = 1
ORDER BY STEP_NAME;
```

For example, the query picks `partition0002` from attempt 902 over attempt 901, while still keeping `partition0001` which completed in attempt 901.

**Limitation:** this query only picks the **attempt with the newest metadata**; it does not explain executions lost during crashes or committed business effects whose repository update was missed. A `STARTED` status on the last attempt might already be stale. Confirm data correctness against the business ledger and manifest.

### 7.1. Do Not Rely Solely on `LAST_UPDATED` to Pick the Latest Attempt

`LAST_UPDATED` can be:

- `NULL` or non-monotonic during a long-running step.
- Persisted late after a long chunk.
- Subject to DB clock drift and replication lag.

Ordering by `JobExecution.CREATE_TIME` and `STEP_EXECUTION_ID` is a pragmatic choice in the default schema for selecting attempt history. **Never use it as distributed fencing**: timestamps and IDs do not prove an old worker stopped writing after a manager failover.

### 7.2. Count “Restart Attempts” Without Adding Them to Completion

`attempt_count=2` simply means one logical partition has two `StepExecution` rows in the queried history; it does not prove two workers executed concurrently. A restart after failure is normal.

Conversely, **two processes mistakenly assigned the same `StepExecution`** due to an orchestration bug might not even produce two distinct metadata rows. Detecting **duplicate ownership** requires heartbeats, worker identity, lease epochs, and business operation audits; `COUNT(*)` on `BATCH_STEP_EXECUTION` is insufficient.

## 8. SQL 3 — Joining the Manifest to Display `PENDING` Partitions

Using `app_partition_plan` from section 5 as the denominator, left-join each partition's latest `StepExecution`:

```sql
WITH ranked_attempts AS (
    SELECT je.JOB_INSTANCE_ID,
           se.STEP_NAME,
           se.STEP_EXECUTION_ID,
           se.STATUS,
           se.READ_COUNT,
           se.WRITE_COUNT,
           se.FILTER_COUNT,
           se.COMMIT_COUNT,
           se.ROLLBACK_COUNT,
           se.START_TIME,
           se.END_TIME,
           se.LAST_UPDATED,
           ROW_NUMBER() OVER (
               PARTITION BY je.JOB_INSTANCE_ID, se.STEP_NAME
               ORDER BY je.CREATE_TIME DESC,
                        se.STEP_EXECUTION_ID DESC
           ) AS rn,
           COUNT(*) OVER (
               PARTITION BY je.JOB_INSTANCE_ID, se.STEP_NAME
           ) AS attempts
    FROM BATCH_JOB_EXECUTION je
    JOIN BATCH_STEP_EXECUTION se
      ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
    WHERE je.JOB_INSTANCE_ID = :jobInstanceId
)
SELECT p.partition_name,
       p.estimated_items,
       p.manifest_id,
       p.scope_fingerprint,
       COALESCE(a.STATUS, 'PENDING') AS dashboard_status,
       a.STEP_EXECUTION_ID,
       COALESCE(a.attempts, 0) AS observed_attempt_count,
       a.READ_COUNT,
       a.WRITE_COUNT,
       a.FILTER_COUNT,
       a.COMMIT_COUNT,
       a.ROLLBACK_COUNT,
       a.START_TIME,
       a.END_TIME,
       a.LAST_UPDATED
FROM app_partition_plan p
LEFT JOIN ranked_attempts a
  ON a.JOB_INSTANCE_ID = p.job_instance_id
 AND a.STEP_NAME = p.worker_step_name || ':' || p.partition_name
 AND a.rn = 1
WHERE p.job_instance_id = :jobInstanceId
  AND p.worker_step_name = :workerStepName
ORDER BY p.partition_name;
```

**`PENDING` is derived from an unmatched `LEFT JOIN`; it is not a `BatchStatus`.** A partition already dispatched by the manager whose metadata has not yet been persisted may briefly show `PENDING`; display freshness of both repository and manifest.

### 8.1. Aggregating by Status from a Read Model

Assuming the backend runs the query above so each row represents **one logical partition**, you can aggregate:

```sql
WITH partition_rows AS (
    -- Replace with the SELECT/CTE from section 8;
    -- exactly one row per partition_name in the manifest.
    SELECT p.partition_name,
           COALESCE(a.status, 'PENDING') AS dashboard_status
    FROM app_partition_plan p
    LEFT JOIN app_partition_latest_status a
      ON a.job_instance_id = p.job_instance_id
     AND a.worker_step_name = p.worker_step_name
     AND a.partition_name = p.partition_name
    WHERE p.job_instance_id = :jobInstanceId
)
SELECT dashboard_status, COUNT(*) AS partitions
FROM partition_rows
GROUP BY dashboard_status
ORDER BY dashboard_status;
```

**Note:** `app_partition_latest_status` is a **hypothetical application read model**, not part of Spring Batch and not created in previous examples. Without a read model, group the CTE rows from section 8 in application code or execute one complete query using the same `ranked_attempts` logic. Never execute illustrative SQL referencing an uncreated table expecting Spring Batch to create it.

### 8.2. Detecting Partitions Present in the Repository Missing from the Manifest

Drift can occur if `Partitioner` renames or alters the plan on restart:

```sql
SELECT DISTINCT se.STEP_NAME
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND LEFT(se.STEP_NAME, LENGTH(:workerStepName) + 1)
      = :workerStepName || ':'
  AND NOT EXISTS (
      SELECT 1
      FROM app_partition_plan p
      WHERE p.job_instance_id = je.JOB_INSTANCE_ID
        AND p.worker_step_name = :workerStepName
        AND p.worker_step_name || ':' || p.partition_name
            = se.STEP_NAME
  );
```

If rows come back, never auto-insert manifest rows “to make percentages look clean.” Investigate **plan version, job parameters, partitioner, worker step name, and scope ownership**; an unexpected partition may indicate an out-of-scope execution bug.

## 9. Dashboards Need Mid-Flight Snapshots, Not Just End States

`BATCH_STEP_EXECUTION` is persisted at checkpoints managed by Spring Batch; during a long chunk or when a worker blocks prior to commit, `READ_COUNT` and `LAST_UPDATED` in the repository can stay frozen even while the JVM is busy burning CPU or waiting on the DB.

To distinguish **“processing a long chunk”** from **“worker dead”**, combine at least two signals:

1. **Checkpoint progress**: counters persisted after completed chunks.
2. **Liveness/resource signal**: heartbeats or metrics from the worker JVM (CPU, active task, DB pending waits, in-flight chunk) on an independent cadence.

Never replace `JobRepository` with an in-memory counter. Metadata is the **restartable** source of state; metrics and heartbeats merely improve observation freshness.

### 9.1. When to Emit Progress Events

In Spring Batch 5.2:

- `StepExecutionListener.beforeStep`: marks when the worker begins an attempt.
- `ChunkListener.afterChunk`: fires after chunk execution **outside** the chunk transaction; suitable for emitting post-checkpoint snapshots on the success path.
- `ChunkListener.afterChunkError`: classifies rollbacks/errors; never treat as business commit.
- `StepExecutionListener.afterStep`: emits final attempt snapshot and terminal status.

**Important limitation:** sending events from `afterChunk` over HTTP/brokers is **best-effort** unless coordinated with a transaction. A worker can commit data and crash before publishing the event, or events can arrive late/duplicated at the dashboard. Observation events must **never act as business transactions** and must **never serve as sole proof** of task completion.

### 9.2. Progress Snapshot DTO

```java
// PartitionProgressEvent.java
package example.batch.observability;

import java.time.Instant;

public record PartitionProgressEvent(
        long jobInstanceId,
        long jobExecutionId,
        long stepExecutionId,
        String stepName,
        String phase,
        String batchStatus,
        long readCount,
        long writeCount,
        long filterCount,
        long commitCount,
        long rollbackCount,
        Instant observedAt
) {}
```

`stepExecutionId` identifies an **attempt**, `stepName` maps to the logical partition, and `jobInstanceId` maps to the logical run. You may include `manifestId`, `partitionScopeFingerprint`, and `workerInstanceId` under a safe contract, but **never attach PII or record payloads to progress events**.

Never route `StepExecutionId` into a global `partitionCompletedCount` incremented on every `afterChunk`; this event is a **cumulative counter snapshot for one attempt**, not a logical partition completion event.

### 9.3. Spring Batch 5.2 Java Listener

```java
// PartitionProgressListener.java
package example.batch.observability;

import java.time.Clock;
import java.time.Instant;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.batch.core.scope.context.ChunkContext;

public final class PartitionProgressListener
        implements ChunkListener, StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(PartitionProgressListener.class);

    private final PartitionProgressSink sink;
    private final Clock clock;

    public PartitionProgressListener(
            PartitionProgressSink sink, Clock clock) {
        this.sink = sink;
        this.clock = clock;
    }

    @Override
    public void beforeStep(StepExecution execution) {
        emitBestEffort(execution, "START");
    }

    @Override
    public void afterChunk(ChunkContext context) {
        emitBestEffort(
                context.getStepContext().getStepExecution(),
                "AFTER_CHUNK");
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        emitBestEffort(
                context.getStepContext().getStepExecution(),
                "CHUNK_ERROR");
    }

    @Override
    public ExitStatus afterStep(StepExecution execution) {
        emitBestEffort(execution, "END");
        return null; // Do not alter the worker step's ExitStatus.
    }

    private void emitBestEffort(
            StepExecution execution, String phase) {
        try {
            var jobExecution = execution.getJobExecution();
            var jobInstance = jobExecution.getJobInstance();

            // Long IDs are already assigned before the worker step executes.
            PartitionProgressEvent snapshot =
                    new PartitionProgressEvent(
                            jobInstance.getInstanceId(),
                            jobExecution.getId(),
                            execution.getId(),
                            execution.getStepName(),
                            phase,
                            execution.getStatus().name(),
                            execution.getReadCount(),
                            execution.getWriteCount(),
                            execution.getFilterCount(),
                            execution.getCommitCount(),
                            execution.getRollbackCount(),
                            Instant.now(clock));
            sink.offer(snapshot);
        } catch (RuntimeException ex) {
            // Observability must not turn a committed chunk into a
            // failure just because the metrics backend is temporarily unavailable.
            log.warn("Cannot publish partition progress snapshot", ex);
        }
    }
}
```

Application-implemented `PartitionProgressSink` interface:

```java
// PartitionProgressSink.java
package example.batch.observability;

@FunctionalInterface
public interface PartitionProgressSink {
    // Suggested contract: non-blocking or short timeout,
    // bounded queue; do not perform long network I/O on the worker.
    void offer(PartitionProgressEvent event);
}
```

A real sink can push snapshots into a **bounded in-process queue**, write structured logs, or forward to a collector. When the observation queue fills up, **coalesce snapshots for the same `StepExecution`**, increment a dropped-observation counter, and let repository polling catch up; **never drop business data**. If durable delivery for business auditing is needed, use a dedicated event/outbox system rather than confusing it with sampled metrics.

### 9.4. Registering the Listener on the Worker Step

```java
// Example wiring in @Configuration; beans are already provided.
@Bean
public Step partitionWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<PartitionRecord> reader,
        ItemWriter<PartitionRecord> writer,
        PartitionProgressListener progressListener) {

    return new StepBuilder("partitionWorkerStep", jobRepository)
            .<PartitionRecord, PartitionRecord>chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .listener((ChunkListener) progressListener)
            .listener((StepExecutionListener) progressListener)
            .build();
}
```

**Compilation note:** `PartitionRecord` is an application DTO you must define; the fragment intentionally uses the same type for reader and writer to focus on instrumentation. If input and output types differ, include an `ItemProcessor<I,O>`. Required imports include `Step`, `JobRepository`, `StepBuilder`, `PlatformTransactionManager`, `ItemReader`, `ItemWriter`, `ChunkListener`, `StepExecutionListener`, and `@Bean`.

This listener is **stateless with respect to `StepExecution`** (it holds no shared `lastReadCount` field), so it can be shared across multiple worker steps from a metrics standpoint. If you compute deltas inside a listener, key state by `stepExecutionId` and handle duplicate/out-of-order callbacks; a shared `long previousReadCount` field on a singleton listener creates races across partitions.

### 9.5. Never Emit One Event Per Item on Very Large Jobs

At 100 million items, emitting every `ItemReadListener.afterRead` to a broker or log produces **100 million progress messages**, turning observability into the bottleneck. Better options:

- Emit progress **per chunk** or every N chunks.
- Emit snapshots **on a time interval** (e.g., every 5–15 seconds) plus a final event at completion.
- Update metrics in an **in-process** registry and scrape periodically.
- Coalesce multiple updates for the same step/attempt in a bounded queue, keeping only the latest snapshot.
- Include a **dropped/late observation counter** and repository readback in every design.

Never let a dashboard poll individual `ItemReader` instances under a synchronized lock if doing so throttles worker throughput.

## 10. Progress Read Model: Snapshots Differ from Event Audits

For frequently queried UIs, you can maintain an application read model, for example:

```sql
CREATE TABLE app_partition_progress_snapshot (
    step_execution_id BIGINT PRIMARY KEY,
    job_instance_id BIGINT NOT NULL,
    job_execution_id BIGINT NOT NULL,
    step_name VARCHAR(160) NOT NULL,
    batch_status VARCHAR(20) NOT NULL,
    phase VARCHAR(30) NOT NULL,
    read_count BIGINT NOT NULL,
    write_count BIGINT NOT NULL,
    filter_count BIGINT NOT NULL,
    commit_count BIGINT NOT NULL,
    rollback_count BIGINT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX idx_app_progress_instance
    ON app_partition_progress_snapshot (
        job_instance_id, step_name
    );
```

This is an **observability cache table**, not a replacement for `BATCH_STEP_EXECUTION`. A final snapshot from an old attempt **cannot overwrite** a new attempt's snapshot because `step_execution_id` differs.

When receiving duplicate/out-of-order events for the **same attempt**, consumers can perform a conditional upsert:

```sql
INSERT INTO app_partition_progress_snapshot
       (step_execution_id, job_instance_id,
        job_execution_id, step_name, batch_status, phase,
        read_count, write_count, filter_count,
        commit_count, rollback_count, observed_at)
VALUES (:stepExecutionId, :jobInstanceId,
        :jobExecutionId, :stepName, :status, :phase,
        :readCount, :writeCount, :filterCount,
        :commitCount, :rollbackCount, :observedAt)
ON CONFLICT (step_execution_id) DO UPDATE
SET batch_status = EXCLUDED.batch_status,
    phase = EXCLUDED.phase,
    read_count = EXCLUDED.read_count,
    write_count = EXCLUDED.write_count,
    filter_count = EXCLUDED.filter_count,
    commit_count = EXCLUDED.commit_count,
    rollback_count = EXCLUDED.rollback_count,
    observed_at = EXCLUDED.observed_at
WHERE app_partition_progress_snapshot.observed_at
      < EXCLUDED.observed_at;
```

**Limitation of this sample upsert:** `observed_at` comes from the worker JVM. If two concurrent producers share the same `stepExecutionId` due to clock skew or duplicate ownership, a “newer timestamp” **does not guarantee a more accurate snapshot**. Production systems should validate ID consistency, use monotonically ordered sequence/version numbers or fetch latest metadata from the repository; cross-process duplicate owners must be solved with **fencing**, not timestamp ordering.

`APP_*` names are illustrative application tables; never mix read-model queries with Spring Batch DAOs/transactions expecting them to drive restarts. Define separate **retention** and migration policies for progress snapshots, plus failure handling if the collector goes down.

### 10.1. Snapshot Counters Can Drop After Restart Without Data Loss

`readCount=10,000` on attempt 901 while attempt 902 starts from 0 is expected when counters are recorded **per new `StepExecution`**. Charts must not connect those two lines as one continuous run counter and alert “`readCount` dropped by 10,000.”

For a `cumulative unique business work` curve across attempts, use the business ledger, committed source offsets/watermarks, or a checkpoint merge designed for that reader/partition. Never assume summing all `READ_COUNT` values suffices.

### 10.2. Choosing Idempotent IDs for Progress Events

If storing append-only audit events instead of snapshots:

- Suggested identity: `(stepExecutionId, localObservationSequence)`, incrementing per attempt.
- `afterChunk` and `afterStep` can share the same `commitCount` while differing in phase/status; **never use `commitCount` alone as the key** for all observations.
- Events can arrive multiple times; consumers must be idempotent.
- Across JVM restarts, resetting the sequence on a **new `StepExecution`** is fine; never reset within the same attempt if an old producer can still emit events that the collector mistakes for new ones.

An event history table helps diagnose stalls and retries without replacing time-series metrics; detailed audits need retention, compression, and volume bounds.

## 11. Micrometer: Built-in Metrics vs. Metrics to Add

Spring Batch 5.2 provides Micrometer metrics under the `spring.batch` prefix (when a registry/exporter is configured and metrics are not filtered out). Official documentation lists:

| Spring Batch metric | Type | Meaning |
| --- | --- | --- |
| `spring.batch.job` | Timer | Duration of finished `JobExecution`s |
| `spring.batch.job.active` | LongTaskTimer | Currently active jobs |
| `spring.batch.step` | Timer | Duration of `StepExecution`s |
| `spring.batch.step.active` | LongTaskTimer | Currently active steps |
| `spring.batch.item.read` | Timer | Item read timing |
| `spring.batch.item.process` | Timer | Item process timing |
| `spring.batch.chunk.write` | Timer | Chunk write timing |

Tags are defined by the framework per metric, such as `name`, `job.name`, `step.name`, and `status`. **These are primarily timers and liveness signals, not built-in partition progress percentage dashboards.** Prometheus export names are normalized via Micrometer naming conventions; verify against your application's actual `/actuator/prometheus` endpoint.

### 11.1. Application Metrics to Add

| Application metric | Type | Why |
| --- | --- | --- |
| `batch.partition.plan.total` | Gauge | Total logical partitions in manifest |
| `batch.partition.status.count` | Gauge grouped by status | Completed/running/failed/pending by logical identity |
| `batch.partition.unique.committed` | Gauge/counter per semantics | Actually committed business operations |
| `batch.partition.active.workers` | Gauge | Actual concurrency |
| `batch.partition.queue.wait` | Timer | Dispatch → worker start delay at executor/broker layer |
| `batch.partition.last.progress.age` | Gauge | Time since last committed progress |
| `batch.partition.retry.attempts` | Counter | Recorded worker/partition re-runs or retries |
| `batch.partition.missing.operations` | Gauge | Manifest reconciliation gap |
| `batch.partition.scope.violation` | Counter | Reader/writer detected out-of-scope item |
| `batch.partition.worker.heartbeat.age` | Gauge | Custom liveness when metadata hasn't changed |
| `batch.partition.rejected.submissions` | Counter | Work rejected by pool or broker |

These names are **application suggestions**, not metrics emitted automatically by Spring Batch. Choose units (items, partitions, seconds), descriptions, and bounded tags before rolling out.

### 11.2. Never Tag Every Partition in Org-Wide Metrics

With 10,000 partitions/run × 100 jobs × hundreds of runs, tags like `partitionName`, `jobExecutionId`, `stepExecutionId`, and `tenantId` can explode Prometheus into **millions of time series**.

A safe design:

- **Top-level Grafana:** aggregated metrics by `jobName`/`workerStepName`/`status`/`environment`.
- **Per-partition details:** paginated reads from the progress API/DB read model when inspecting a `JobInstance`.
- **Traces/logs:** full IDs stored in structured logs with retention and access control.
- **Temporary drilldown:** allowlisted partition tags during incidents or on a dedicated metrics store with a cardinality budget.

Spring Batch's built-in `spring.batch.step` may include the full worker step name (with partition suffix) in the `name` tag; if partition counts are huge, evaluate `MeterFilter` and aggregation policies before enabling unbounded export.

### 11.3. Measure Execution Time at the Right Boundaries

`spring.batch.step` times `StepExecution` duration; it **does not separately measure** wait time inside `TaskExecutor` before a worker picks up the task. In local partitioning, attach a `TaskDecorator` to measure **submit-to-start delay**. In remote setups, measure request publish → delivery, listener entry, and worker service time; never lump everything together as “step duration.”

Separate:

```text
Partition plan created
  → manager dispatch
  → executor/broker wait
  → worker actual start
  → chunk processing and transaction commits
  → StepExecution status final
  → manager aggregates result
```

For dashboards, **high queue wait** can leave 80% of partitions `PENDING` while the active 20% run smoothly. Raising `gridSize` or worker threads when the DB is already saturated can degrade performance further; measure every boundary before scaling.

## 12. Dashboard Screen Design: From Overview Down to Each Partition

A good screen answers questions in priority order:

1. **Is this `JobInstance` aligned with the plan, and what is its current status?**
2. **How many logical partitions are completed / running / pending / failed?**
3. **How much business work has committed, and how much remains?**
4. **Is the bottleneck in workers, queues, CPU, DB, or broker?**
5. **Which specific partitions require immediate action?**

### 12.1. Illustrative Layout

```text
Job: importOrders
JobInstance: 501  |  Current JobExecution: 902
Manifest: orders-v7 (sealed)  |  Snapshot freshness: 11s

┌───────────────┬─────────────────┬────────────────┬───────────────┐
│ Partitions    │ Items done      │ Running / Busy │ Job status    │
│ 28 / 40       │ 35% estimated   │ 8 / 8 workers  │ STARTED       │
│ COMPLETED     │ [estimated]     │ pool 100%      │               │
└───────────────┴─────────────────┴────────────────┴───────────────┘

Status: [ COMPLETED 28 | STARTED 8 | PENDING 3 | FAILED 1 ]

Throughput (unique commits/s) -- 5m / 1h / attempt trend
Executor/broker queue age     -- p95 / oldest pending
Business DB                    -- connections pending / lock wait

Partition table:
name   status     attempt  read/estimate   last progress  worker
p0001  COMPLETED      1    2k/2k          09:32          worker-A
p0002  STARTED        2    5k/20k         09:33          worker-C
p0003  FAILED         2    8k/50k         09:01          worker-B
...

Drilldown: per-attempt timeline + checkpoint + errors + business reconciliation
```

**All numbers above are mock data.** “Items done = 35%” must have its own defined source and never come blindly from `READ_COUNT` unless proven to match business progress. Worker names, progress timestamps, and ETAs must display freshness, units, and reliable sources.

### 12.2. What Should KPI Cards Show?

| Summary card | Display | Must accompany |
| --- | --- | --- |
| **Logical partitions** | `completed/expected` | Is manifest sealed? Plan version? |
| **Partition status distribution** | Completed/Running/Pending/Failed/Stopped/Unknown | Latest status across attempts |
| **Weighted input progress** | `accounted items / planned estimated items` | Exact or estimated? Filter/skip semantics? |
| **Business committed progress** | Unique operations committed / expected | Ledger freshness, reconciliation |
| **Active worker capacity** | Running tasks / allocated threads, pods | Local/remote, includes blocked tasks? |
| **Healthy throughput** | Newly committed logical operations/s | Excludes replay attempts |
| **Tail wait & stall risk** | p95/p99 queue wait, oldest pending, stale partition count | Never rely solely on `LAST_UPDATED` |
| **Recovery debt** | Failed/unknown partitions and unreconciled operations | Is an old owner still active? |

When multiple progress sources exist, **never average three percentages** (partition %, rows %, business %) and label the result “overall progress.” They measure different populations and boundaries.

### 12.3. Actionable Partition Table

Each row in the table should represent **one logical partition from the manifest**:

| Column | Explanation |
| --- | --- |
| `partitionName` | Stable name from `Partitioner`, e.g., `partition0007` |
| `currentBatchStatus` | Latest attempt's status, plus custom PENDING/STALE labels as needed |
| `attemptCount` | Number of `StepExecution` attempts within the same `JobInstance` |
| `scope` | Redacted file/range/bucket; full details gated by permissions |
| `readCount/writeCount/filterCount` | Counters **of the selected attempt**, never summed across attempts by default |
| `estimatedItems` | Manifest estimate, versioned |
| `uniqueCommitted` | Business progress when an operation ledger/offset exists |
| `lastMetadataUpdate` | Persisted timestamp from `JobRepository` |
| `lastWorkerHeartbeat` | Custom signal, not built into the framework |
| `queueWait/processingDuration` | When instrumented at the proper boundaries |
| `workerInstance` | Current pod/JVM when reliable ownership signals exist |
| `exitCode/errorReason` | Error code; details accessible via RBAC drilldown |

The table should support filtering by `status`, `worker`, `duration`, and `skew`; sorting by **time since last progress** or **remaining estimated work**; and pagination/virtual scrolling when partitions scale to tens of thousands.

### 12.4. Attempt Timeline / Gantt Chart

Each logical partition gets a row, and each attempt appears as a time bar:

```text
time → 10:00    10:10    10:20    10:30    10:40
p0001   [========== COMPLETED]
p0002   [---- FAILED]        [==== STARTED → ...]
p0003             [==== COMPLETED]
p0004                         [--- STARTED ...]
```

This timeline distinguishes:

- Partitions sitting in a queue long before starting.
- Workers genuinely running slowly.
- Partitions restarting repeatedly.
- Two owners running with **overlapping** execution windows.
- Metadata finishing late relative to business commits or heartbeats.

To display **dispatch → worker start** time accurately, persist `dispatchedAt` outside `StepExecution`; `START_TIME` in the repository marks execution start, not necessarily when the manager submitted the task.

### 12.5. Heatmaps by Partition or Tenant

Use colors/states on heatmaps (in real UI implementations) to spotlight:

- Rows processed / estimated items.
- Last progress age.
- Worker processing time.
- Number of retries/rollbacks.
- Skew across logical buckets.

However, never color every partition with `READ_COUNT=0` red: it might be a scheduled `PENDING` slice, an empty file, or a worker step that finished legitimately with zero input. Read **status, expectedRows, and data freshness** together.

## 13. Throughput, ETA, and Detecting Partition Skew

A partition-count status table can be 100% accurate yet **fail to predict completion time** when one hot partition holds most of the workload.

### 13.1. Windowed Useful Throughput

When a ledger or unique committed business operation counter exists:

\[
R_{\mathrm{useful}}(t_0,t_1) =
\frac{N_{\mathrm{uniqueCommitted}}(t_1)
-N_{\mathrm{uniqueCommitted}}(t_0)}
{t_1-t_0}
\]

Measure over 1-minute, 5-minute, and 15-minute windows instead of using job-start-to-now averages when load shifts significantly.

**Never take `SUM(WRITE_COUNT)` across all attempts** as `N_uniqueCommitted`, because the same item may be read/written across retries, redeliveries, or restarts. Without a ledger, label the metric **attempt-level item throughput** and document its caveat.

### 13.2. ETA from the Critical Partition

Let `w_i` be estimated remaining work for partition `i` and `r_i` be its observed processing rate. A heuristic:

\[
\widehat{T}_{i,\mathrm{remaining}} =
\frac{w_i}{r_i}
\]

If each logical partition runs sequentially internally and one large partition is executing on a single worker, **the partition with the longest remaining duration** can dominate the entire job's ETA. High aggregate throughput across 8 workers does not mean all partitions finish together.

When `r_i` is tiny, volatile, or right after a restart, show `ETA: uncertain` instead of a misleadingly precise clock time. ETA also shifts with queue waits on unstarted partitions, DB lock contention, active worker counts, and errors.

### 13.3. Distribution Skew

Example table:

| Partition | Estimated rows | Worker rate | Est. remaining | Notes |
| --- | ---: | ---: | ---: | --- |
| p01 | 10,000 | 1,000/s | 0 s | COMPLETED |
| p02 | 50,000 | 500/s | 80 s | RUNNING |
| p03 | 800,000 | 200/s | 3,200 s | Hot partition |
| p04 | 20,000 | 800/s | 15 s | RUNNING |

In this illustrative example, adding four more workers when `p03` is a **strictly sequential scope** will not speed it up. You must optimize DB queries/indexes, re-partition **on a new run**, adjust business reducers if mathematically valid, or scale vertical capacity for that hot partition.

### 13.4. Layered Latency Metrics

Separate:

```text
manager dispatch
  └─ TaskExecutor queue wait / broker ready delay
      └─ worker start / listener entry
          └─ reader wait / CPU processor
              └─ JDBC connection acquire
                  └─ DB locks / transaction commit
                      └─ reply / manager result aggregation
```

If active partitions are fewer than expected concurrency, ask **where is work waiting?** If active workers hit max concurrency while unique throughput remains low, inspect DB pools/CPU/GC/remote APIs; increasing `gridSize` or queue capacity will not cure a downstream bottleneck.

## 14. Differences Across Local Partitioning, Remote Partitioning, and Remote Chunking

### 14.1. Local Partitioning — One JVM, Multiple Worker Step Tasks

`TaskExecutorPartitionHandler` runs partition `StepExecution`s across threads within the same JVM. Dashboards typically track:

- Shared `JobRepository`.
- Worker step names `workerStep:partitionN`.
- Executor `poolSize/activeCount/queueSize`.
- Partition runtimes, read/write counts, and checkpoints.

A worker task may sit **in the executor queue** before `StepExecution` actually begins processing. Measure submit-to-start via `TaskDecorator` if needed. If the JVM crashes, queued `Runnable`s in RAM are **not durable**; recovery relies on `JobRepository`, the partition plan, and idempotent writers — not the lost queue depth.

### 14.2. Remote Partitioning — `StepExecution` Runs in Another Process

The manager creates/dispatches `StepExecution` and `ExecutionContext` to workers. Workers read/write their assigned scope and update metadata per repository configuration. Dashboards should combine:

| Layer | What to observe |
| --- | --- |
| Manager | Partition plan, dispatch attempts, reply/result aggregation |
| Middleware | Requests ready/in-flight, redeliveries, dead-letter/errors, reply latency |
| Worker process | Heartbeat, instance ID, CPU/heap/DB pool, active `StepExecution` |
| `JobRepository` | Worker step status/counters/checkpoints |
| Business DB | Unique committed items, missing operations, and scope violations |

A timed-out worker is not necessarily dead. A new manager may reassign the partition while the old worker still holds an open business DB connection; if two writers can hit the same scope, enforce **fencing/epochs** or resource-level idempotency. Dashboards should alert on **concurrent owners per logical partition**, not just count `StepExecution` rows.

### 14.3. Remote Chunking — Do Not Turn Chunks into Partitions

In remote chunking, the manager reads input and sends `ChunkRequest`s to worker consumers. A chunk normally does not have an independent worker `StepExecution` like partitioning above; workers do not necessarily own a manifest partition scope. Therefore:

- The manager's partition dashboard may still show **a single manager `StepExecution`**.
- To observe chunk progress, track request sequences/correlation, broker metrics, worker processing metrics, and `ChunkResponse`.
- `JMSMessageID` can change across redeliveries/resends; it is not a durable business operation ID.
- Request ACK, worker DB commit, reply publish, and manager checkpoint **are not synonymous**.

**Never sum 500 `ChunkRequest`s and label them “500 partitions completed”** if the job does not actually have 500 logical partitions. If your architecture nests remote chunking inside partition workers, separate **partition-level status** from **in-flight chunk tracking** across two views or metric groups.

### 14.4. Parallel Steps and Multi-Threaded Steps

Parallel flows split **steps by function** (`extractStep`, `enrichStep`, `loadStep`), rather than partitions of the same worker step. A multi-threaded step runs chunks concurrently while typically remaining **one `StepExecution`**.

Dashboards for these architectures should display flow DAG/step timelines or chunk concurrency accordingly. Only show a partition table when an actual **partition plan** exists.

## 15. Stale Partition, Slow Partition, and Dead Partition: Three Distinct Concepts

A tricky operational situation is seeing `StepExecution.STATUS=STARTED` with an old `LAST_UPDATED` timestamp.

### 15.1. Why `LAST_UPDATED` Is Not a Heartbeat

`LAST_UPDATED` records the last time `StepExecution` was persisted. It can remain unchanged when:

- A 20-minute chunk is actively burning CPU.
- The worker is blocked on a database lock or external API.
- The reader is scanning a large file before reaching a checkpoint.
- The worker died without persisting a final status.
- Repository/DB replication lag shows stale data to the dashboard.

Hence, “`LAST_UPDATED < now() - 5 minutes`” should only raise a **suspected stale** flag — never automatically force `STATUS='FAILED'` or re-dispatch the partition.

### 15.2. Combining Multiple Signals to Classify

| Observation | Reasonable interpretation | Next investigation step |
| --- | --- | --- |
| Stale metadata, fresh heartbeat, high CPU | Likely processing a long chunk | Wait within SLA budget / inspect chunk start and thread dumps |
| Stale metadata, fresh heartbeat, high DB acquire wait | Worker alive but blocked downstream | Check HikariCP/DB locks/transaction timeouts |
| Stale metadata, missing heartbeat, pod terminated | Likely requires recovery | Verify old owner stopped/fenced before restarting |
| Fresh metadata, flat unique ledger | Likely filtering/replaying or writer no-op | Check filters/duplicate-suppression and scope |
| Metadata `COMPLETED`, ledger missing operations | Possible data loss/RPO mismatch or input drift | Reconcile against manifest |
| Two worker heartbeats for same partition | Risk of duplicate ownership | Check lease epoch/fencing and transaction audits |
| `FAILED` while business ledger is complete | Metadata/reply failure after business commit | Reconcile; avoid replaying non-idempotent side effects |

### 15.3. Worker Heartbeats Must Be Defined Separately

Example worker signal:

```text
workerInstanceId = pod-7d9c
logicalPartition = workerStep:partition0002
jobInstanceId    = 501
stepExecutionId  = 2207
ownerEpoch       = 42
heartbeatAt      = 2026-11-26T03:40:01Z
lastCommittedAt  = 2026-11-26T03:39:30Z
activeChunkAge   = 31 seconds
```

`ownerEpoch` is an **application orchestration field** when fencing is implemented, not a default `BATCH_STEP_EXECUTION` column. Heartbeats can be delayed or dropped during a network partition, so they cannot prove exclusive write ownership alone. When strict single-writer ownership is required, the target resource must enforce fencing or atomic ownership.

### 15.4. Conditional Alerts, Never Triggered by One Sample

Illustrative alert policy:

```text
WARNING:
  logical partition STARTED
  AND no metadata progress >= 2 * expected_chunk_p99
  AND business unique-commits rate low
  FOR 3 consecutive collection windows

CRITICAL (triage):
  warning persists
  AND worker heartbeat missing / worker pod terminated
  AND owner lease/fencing needs verification

DO NOT:
  UPDATE BATCH_STEP_EXECUTION SET STATUS='FAILED'
  just because LAST_UPDATED is old
```

If normal chunks take 30 minutes, a 2-minute threshold creates false alarms. Tune thresholds per **partition class**, input size, and DB dependencies. Conversely, a small partition expected to finish in 5 seconds with zero progress for 10 minutes warrants earlier alerting.

## 16. SQL for Operational Panels: Status, Slowest Partitions, Stale Metadata

The queries below assume **PostgreSQL**, `JobRepository` using the default `BATCH_*` schema, and the partition plan from section 5. They fetch **observational snapshots** rather than mutating progress.

### 16.1. Status Distribution Panel with True Denominator

This is a **complete query needing no extra read-model table**, joining the plan and latest attempts:

```sql
WITH latest_attempt AS (
    SELECT je.JOB_INSTANCE_ID,
           se.STEP_NAME,
           se.STATUS,
           ROW_NUMBER() OVER (
               PARTITION BY je.JOB_INSTANCE_ID, se.STEP_NAME
               ORDER BY je.CREATE_TIME DESC,
                        se.STEP_EXECUTION_ID DESC
           ) AS rn
    FROM BATCH_JOB_EXECUTION je
    JOIN BATCH_STEP_EXECUTION se
      ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
    WHERE je.JOB_INSTANCE_ID = :jobInstanceId
),
partitions AS (
    SELECT p.partition_name,
           COALESCE(a.STATUS, 'PENDING') AS dashboard_status
    FROM app_partition_plan p
    LEFT JOIN latest_attempt a
      ON a.JOB_INSTANCE_ID = p.job_instance_id
     AND a.STEP_NAME =
         p.worker_step_name || ':' || p.partition_name
     AND a.rn = 1
    WHERE p.job_instance_id = :jobInstanceId
      AND p.worker_step_name = :workerStepName
)
SELECT dashboard_status,
       COUNT(*) AS logical_partition_count
FROM partitions
GROUP BY dashboard_status
ORDER BY dashboard_status;
```

If a panel aggregates across multiple worker steps, add `worker_step_name` to the grouping key. `partition0001` in `loadStep` is not the same work as `partition0001` in `extractStep`.

### 16.2. “Top Slowest Running Partitions” Panel

```sql
WITH current_attempt AS (
    SELECT je.JOB_INSTANCE_ID,
           se.STEP_NAME,
           se.STEP_EXECUTION_ID,
           se.STATUS,
           se.START_TIME,
           se.LAST_UPDATED,
           se.READ_COUNT,
           se.WRITE_COUNT,
           se.ROLLBACK_COUNT,
           ROW_NUMBER() OVER (
               PARTITION BY je.JOB_INSTANCE_ID, se.STEP_NAME
               ORDER BY je.CREATE_TIME DESC,
                        se.STEP_EXECUTION_ID DESC
           ) AS rn
    FROM BATCH_JOB_EXECUTION je
    JOIN BATCH_STEP_EXECUTION se
      ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
    WHERE je.JOB_INSTANCE_ID = :jobInstanceId
      AND LEFT(se.STEP_NAME, LENGTH(:workerStepName) + 1)
          = :workerStepName || ':'
)
SELECT STEP_NAME,
       STEP_EXECUTION_ID,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       LAST_UPDATED,
       EXTRACT(EPOCH FROM
           (CURRENT_TIMESTAMP - START_TIME)) AS elapsed_seconds,
       EXTRACT(EPOCH FROM
           (CURRENT_TIMESTAMP - LAST_UPDATED)) AS metadata_age_seconds
FROM current_attempt
WHERE rn = 1
  AND STATUS IN ('STARTING', 'STARTED', 'STOPPING')
ORDER BY elapsed_seconds DESC NULLS LAST
LIMIT 25;
```

**Long elapsed time does not equal stuck**. A 100-million-row partition can take a long time legitimately. Compare against `estimated_items`, windowed throughput, `lastProgressAt`, worker heartbeats, and DB metrics before alerting.

`CURRENT_TIMESTAMP` reflects the DB connection/server clock timezone, whereas Spring Batch columns in many schemas are timezone-naive `TIMESTAMP`s. Standardize UTC or session timezones across systems before computing ages. **Never silently clamp negative differences to 0** when clocks are skewed.

### 16.3. “Partitions with Multiple Attempts” Panel

```sql
SELECT je.JOB_INSTANCE_ID,
       se.STEP_NAME,
       COUNT(*) AS attempt_count,
       COUNT(*) FILTER (
           WHERE se.STATUS = 'FAILED'
       ) AS failed_attempts,
       MIN(se.START_TIME) AS first_started_at,
       MAX(se.END_TIME) AS latest_end_at
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_EXECUTION_ID = se.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND LEFT(se.STEP_NAME, LENGTH(:workerStepName) + 1)
      = :workerStepName || ':'
GROUP BY je.JOB_INSTANCE_ID, se.STEP_NAME
HAVING COUNT(*) > 1
ORDER BY attempt_count DESC, se.STEP_NAME;
```

`attempt_count=3` may simply reflect **two legitimate restarts**. Never treat it as three committed business runs. Inspect errors, exit codes, and the ledger if checking for duplicate side effects.

### 16.4. “Suspected Stale Metadata” Panel

```sql
SELECT se.STEP_EXECUTION_ID,
       se.STEP_NAME,
       se.STATUS,
       se.LAST_UPDATED,
       EXTRACT(EPOCH FROM
           (CURRENT_TIMESTAMP - se.LAST_UPDATED)
       ) AS age_seconds
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = :jobInstanceId
  AND se.STATUS IN ('STARTED', 'STARTING', 'STOPPING')
  AND se.LAST_UPDATED <
      CURRENT_TIMESTAMP - INTERVAL '15 minutes'
ORDER BY se.LAST_UPDATED;
```

The 15-minute threshold is illustrative; note this query **also returns old attempts orphaned after crashes**, not just the latest attempt. For per-logical-partition alarms, combine with `ROW_NUMBER()` from section 7 and check worker heartbeats/ownership. **Never automatically run `UPDATE STATUS='FAILED'`** from this result alone.

### 16.5. Checking “Zero Input Yet `COMPLETED`” Plans

If a partition has `estimated_items=0` and `status=COMPLETED`, that **may be completely valid** for an empty partition. Display `0/0 items; partition completed` instead of dividing `0/0` into `NaN` or an odd `0%`.

Conversely, if `estimated_items > 0` while `READ_COUNT=0` and `status=COMPLETED`, **you still cannot conclude data is missing** because counts are estimates. Verify using manifest item IDs/file records and the business ledger.

## 17. Dashboard API Contract and Data Reliability

A UI-facing API should **be self-describing semantically**, rather than returning a bare percentage number.

### 17.1. Illustrative Application-Layer Response

```json
{
  "jobName": "importOrders",
  "jobInstanceId": 501,
  "currentJobExecutionId": 902,
  "manifestId": "orders-v7",
  "manifestSealed": true,
  "observedAt": "2026-11-26T03:40:00Z",
  "sources": {
    "jobRepository": {
      "lastReadAt": "2026-11-26T03:39:55Z"
    },
    "businessLedger": {
      "lastReconciledAt": "2026-11-26T03:39:25Z"
    }
  },
  "logicalPartitions": {
    "total": 40,
    "completed": 28,
    "running": 8,
    "failed": 1,
    "pending": 3,
    "completionPct": 70.0,
    "completionMetric": "completed_logical_partitions"
  },
  "businessProgress": {
    "completedUniqueOperations": 3500000,
    "plannedEstimatedOperations": 10000000,
    "completionPctEstimate": 35.0,
    "isEstimate": true
  },
  "alerts": [
    {
      "code": "PARTITION_PROGRESS_STALE",
      "partitionName": "partition0019",
      "severity": "warning"
    }
  ]
}
```

**This JSON is a sample contract for a custom Progress API**, not a built-in Spring Batch or Actuator response. Never display relative phrases like “11 seconds ago” if the backend omits an observation timestamp. Explicitly define which fields may be `null`/unknown when a source is unavailable.

### 17.2. What a Partition Drilldown Should Include

```json
{
  "partitionName": "partition0019",
  "workerStepName": "partitionWorkerStep",
  "manifestId": "orders-v7",
  "statusSource": "JobRepository",
  "currentBatchStatus": "STARTED",
  "suspectedStale": true,
  "attemptCount": 2,
  "attempts": [
    {
      "jobExecutionId": 901,
      "stepExecutionId": 2119,
      "status": "FAILED",
      "readCount": 2500
    },
    {
      "jobExecutionId": 902,
      "stepExecutionId": 2219,
      "status": "STARTED",
      "readCount": 1800
    }
  ],
  "latestWorkerHeartbeatAt": null,
  "businessProgress": {
    "uniqueCommitted": 3100,
    "estimatedItems": 8000,
    "ledgerReconciled": false
  }
}
```

**Do not add `2500+1800` to claim `uniqueCommitted=4300`**; `3100` here is an **independent ledger figure**. When the ledger is unreconciled or lagging, the UI must show `ledgerReconciled=false`/freshness instead of presenting it as final truth.

### 17.3. Keeping Multiple Refreshes Consistent

Dashboards often query the repository, Prometheus, and business DB in separate requests. While a job runs, data shifts between reads.

- Attach `observedAt` and `lastReadAt` per source.
- Provide a **monotonic snapshot revision** when managed by a materialized aggregator.
- Display “last known” values only when clearly marked stale in the UI.
- If a `JobInstance` transitions from attempt 901 to 902 between two API calls, discard or rebuild the view under the same identity; **never blend 901's status with 902's details into a synthetic Frankenstein snapshot**.
- For business data reconciliation, enforce matching input manifests/snapshots and a transaction-consistent view before reporting missing operations.

### 17.4. Faster Refresh Is Not Always Better

Reference cadence guide:

| Source | Suggested cadence, per SLA | Notes |
| --- | --- | --- |
| Spring Batch repository | 10–30 s for running jobs | Read-only poll, cached, partition-bounded |
| Worker metrics | 5–15 s scrape | Tuned to resources/SLI |
| Worker custom heartbeat | 5–20 s | Never used alone for failover |
| Manifest | At launch/cutover, then read-only | Versioned/sealed |
| Business ledger reconciliation | Per checkpoint/batch or end of run | Avoid scanning whole table every second |
| Dashboard UI | 5–30 s | Served from backend-cached data |

These are **operational guidelines**, not Spring Batch mandates. With 100,000 partitions, polling the DB every 5 seconds can overload it; slow down the cadence, materialize incrementally, and display **data freshness** prominently.

## 18. Testing Dashboards with Intentional Data and Faults

### 18.1. A Small Test Proving Restarts Do Not Double-Count

Suppose the manifest has three partitions `p0, p1, p2`. The repository contains four `StepExecution` rows:

```text
partition  JobExecution  StepExecution  status
p0         901           1001          COMPLETED
p1         901           1002          FAILED
p1         902           1102          COMPLETED
p2         902           1103          STARTED
```

Expected dashboard output:

```text
Logical partitions = 3
Latest statuses    = p0 COMPLETED, p1 COMPLETED, p2 STARTED
Completed count    = 2
Completion %       = 2/3 ≈ 66.7%
Total attempts     = 4
Restarted p1       = 2 attempts
```

If the dashboard shows `3/3 completed`, it may be summing **two successes from `p0`/`p1`** with another faulty attempt or missing a `GROUP BY`. If it shows `2/4=50%`, it is using **`StepExecution` row count as the denominator**. Both are wrong for logical partition completion.

### 18.2. JUnit 5 Fragment for Aggregator Logic

This example tests **aggregation logic in Java**, independent of SQL queries:

```java
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.function.BinaryOperator;
import java.util.stream.Collectors;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class PartitionDashboardReducerTest {

    record Attempt(
            String partition, long executionOrdinal,
            long stepExecutionId, String status) {}

    @Test
    void restartDoesNotInflateLogicalPartitionCompletion() {
        Set<String> plan = Set.of("p0", "p1", "p2");
        List<Attempt> history = List.of(
                new Attempt("p0", 901, 1001, "COMPLETED"),
                new Attempt("p1", 901, 1002, "FAILED"),
                new Attempt("p1", 902, 1102, "COMPLETED"),
                new Attempt("p2", 902, 1103, "STARTED"));

        Comparator<Attempt> byAttempt =
                Comparator.comparingLong(Attempt::executionOrdinal)
                        .thenComparingLong(Attempt::stepExecutionId);

        Map<String, Attempt> latest = history.stream()
                .collect(Collectors.toMap(
                        Attempt::partition,
                        a -> a,
                        BinaryOperator.maxBy(byAttempt)));

        long completed = plan.stream()
                .filter(p -> latest.containsKey(p))
                .filter(p -> "COMPLETED".equals(latest.get(p).status()))
                .count();

        assertEquals(3, plan.size());
        assertEquals(2, completed);
        assertEquals(4, history.size()); // Attempts differ from partitions.
        assertEquals("COMPLETED", latest.get("p1").status());
    }
}
```

**Note:** `executionOrdinal` in this fragment is an ordinal derived from attempt history. In section 7's SQL, ordering uses `JobExecution.CREATE_TIME` then `StepExecutionId`; never infer logical ordering from one pod starting after another while the repository is out of sync.

### 18.3. Test Matrix for a Production Dashboard

| Test | Scenario | Passing criteria |
| --- | --- | --- |
| 1. No partitions | Intentionally empty manifest | `0 planned`, valid terminal state; no divide-by-zero |
| 2. Empty worker partition | Partition with 0 source items | Valid `COMPLETED`, item progress not `NaN` |
| 3. `PENDING` partition | Manifest row exists without `StepExecution` | Included in denominator, labeled `PENDING` |
| 4. Restart failed partition | Attempt 901 `FAILED`, 902 `COMPLETED` | One logical partition `COMPLETED`, attempt count 2 |
| 5. Completed prior attempt | Partition finished in `JobExecution` 901, skipped in 902 | Remains `COMPLETED` in `JobInstance` view |
| 6. Concurrent jobs | Two `JobInstance`s sharing identical partition names | Statuses and estimates never mix |
| 7. Different worker steps | Two worker steps both using `partition0001` | Kept separate across different scopes |
| 8. Manifest drift | Partition name in repo missing from manifest | Plan mismatch alert; never auto-added to denominator |
| 9. Skewed estimated sizes | Two tiny partitions finish, one huge partition remains | Partition % and weighted % differ and display accurately |
| 10. Unknown estimate | `estimatedItems` absent | Shows unknown/throughput; never fabricates 100% |
| 11. Filtered/skipped items | Processor filters 20% | Accurate read vs. write vs. business progress semantics |
| 12. Business dedup | Worker replays after checkpoint lag | Unique commits do not increment twice |
| 13. Crash before commit | Worker dies mid-chunk | Metadata/ledger reconciled; clear status/recovery |
| 14. Crash after business commit | Metadata update missed | No duplicate business effect reported on replay |
| 15. Long healthy chunk | 20 min without metadata update; heartbeat/CPU active | Suspected stale warning only; never auto-failed |
| 16. Truly dead worker | Heartbeat lost, pod terminated | Triggers valid operator/fencing/restart flow |
| 17. Two owners | Old worker and new worker both claim partition | Ownership collision detected via worker/epoch |
| 18. Remote reply lost | Worker committed while manager reply dropped | Marked uncertain; reconciled before replay |
| 19. DB replica lag | Dashboard reads standby lagging 30 s | Freshness warning prevents false missing-row alarms |
| 20. Metric exporter down | Micrometer/Prometheus unavailable | Dashboard lowers confidence; business job keeps running |
| 21. High-cardinality load | 50,000 partitions, 100 runs | Metrics series budget and UI pagination stay healthy |
| 22. Metadata schema migration | Framework upgrade alters schema/version | Query/model compatibility verified |
| 23. Scope overlap/gap | Partitioner produces overlapping/gapped ranges | Caught by plan validator/ledger reconciliation |
| 24. `UNKNOWN`/`ABANDONED` | Special `StepExecution` statuses | Shown distinctly, never painted `COMPLETED` |

### 18.4. Never Use a Pretty Screenshot as Proof of Correctness

After every failure-injection test, independently verify:

\[
\{\text{expected logical operations}\}
 \setminus
\{\text{committed operations}\}
\]

must be empty unless skips are explicitly approved. Also verify zero **duplicate business effects** per operation key, even across multiple attempts. For non-DB side effects, reconcile directly against the downstream service; `COMPLETED` and a 100% chart are not enough.

### 18.5. Benchmarking Observation Overhead

Measure before and after enabling the dashboard:

- Job wall-clock time and useful business commits/s.
- `JobRepository` query QPS/latency, DB locks, and connection pool saturation.
- Worker CPU, heap, GC, and time spent inside listeners.
- Observations/s, dropped/coalesced rate, and exporter queue wait.
- Metric time-series count and monitoring backend memory/retention.
- p95/p99 API response times when rendering tens of thousands of partitions.

Observability must aid operations without **becoming a new bottleneck**. If a chunk commits in 10 ms while a listener blocks 100 ms on HTTP to ship progress, monitoring destroys throughput. Use bounded async dispatch, sensible sampling, or in-process scraping.

## 19. Runbook When the Dashboard Reports a Stalled Job

A dashboard helps isolate an incident, but **never autonomously mutate metadata status or replay side effects**. Procedures must protect correctness and act only on evidence.

### Phase A — Identify the Subject and Data Sources

1. Select the exact `jobName`, **`JobInstance`**, current/historical `JobExecution`, and `manifestId`.
2. Confirm the plan is `sealed`, total partition count is valid, and `scope_fingerprint` is unchanged.
3. Check `snapshotFreshness` across repository, metrics, heartbeats, and ledger; if the collector is down, fix observability gaps before declaring the job dead.
4. Read status distribution **by latest attempt**, never summing all `StepExecution`s from history.
5. Classify the symptom: **queue wait**, **slow worker**, **stale metadata**, **failed partition**, or **business reconciliation gap**.

### Phase B — Verify Workers and Bottlenecks

1. For `STARTED` partitions, compare `LAST_UPDATED` with **last chunk progress**, heartbeats, and estimated remaining work.
2. Inspect processes/pods, thread dumps, CPU/GC, Hikari pending waits, and DB lock waits.
3. For remote partitioning, inspect broker ready/unacked counts, dispatch/reply correlation, worker instances, and owner lease/epoch.
4. If an old worker may still hold write access, **do not immediately reassign the same scope**. Verify the old owner stopped or is fenced at the resource.
5. If many partitions are waiting while the worker pool has idle capacity, check `corePoolSize/maxPoolSize/queueCapacity`, `gridSize`, and queue wait rather than blindly increasing partition counts.

### Phase C — Classify Correctness Before Restarting

| Evidence | Viable decision | Avoid doing |
| --- | --- | --- |
| Stale metadata, active heartbeat/CPU, DB committing | Continue observing per chunk SLA; investigate bottleneck | Forcing `STATUS=FAILED` |
| Worker dead, scope has valid checkpoint | Recover/restart the exact `JobInstance` after fencing | Changing identifying `runId` to spawn a new `JobInstance` |
| Business ledger complete, metadata missed success | Idempotent replay/reconcile outcome | Applying side effects a second time without dedup |
| Metadata `COMPLETED`, ledger missing items | Repair from manifest; verify RPO | Trusting a 100% progress bar |
| Broker reply lost, worker DB committed | Investigate reply durability/correlation; reconcile | Purging reply queue and blindly retrying |
| Partition missing from manifest | Halt out-of-scope slice and investigate plan drift | Auto-adding it to the denominator |
| Two owners seen on the same partition | Enforce fencing/unique operation keys before resuming | Simply picking the row with the newer timestamp |

### Phase D — Controlled Resume

1. Verify shared `JobRepository` and valid write primary; rule out split-brain.
2. Lock down the input snapshot, partition names, and prior `ExecutionContext`.
3. Use framework restart semantics appropriate to state/restartability only after old owners stop or are fenced.
4. Tune worker concurrency/broker prefetch within downstream headroom and roll out cautiously.
5. Verify status distribution updates accurately and retry attempts do not inflate logical completion.
6. Monitor queue wait, useful commits/s, DB locks, and oldest pending work.

### Phase E — Completion and Reconciliation

1. All logical partitions in the **sealed manifest** reach an approved terminal status (normally `COMPLETED`).
2. Every source operation reconciles to a unique business effect or valid skip/compensation.
3. Zero out-of-scope workers, orphan messages, or unowned replies remain.
4. Attempt history remains preserved; never manually edit historical rows to make a dashboard look “pretty.”
5. Review SLOs, alert fatigue, polling overhead, cardinality, and whether metrics caught the incident before users noticed.

**Definition of done:** a dashboard showing **100% logical partitions `COMPLETED`** is a healthy operational signal, yet final data sign-off requires **business reconciliation**, especially when the metadata DB and business DB have independent RPOs or transactions.

## 20. Anti-Patterns When Building a Partition Dashboard

| Anti-pattern | Why it is wrong | Right approach |
| --- | --- | --- |
| **`SUM(COMPLETED StepExecution rows)` across restarts** | One partition can have multiple attempts | Pick latest attempt per logical partition of the `JobInstance` |
| **Using `gridSize` as actual partition count** | `Partitioner` may return a different number of entries | Use the sealed manifest/actual plan |
| **Using `COUNT(StepExecution)` as denominator** | Misses `PENDING` partitions and double-counts attempts | `LEFT JOIN` plan and group logically |
| **28/40 COMPLETED = 70% rows** | Partition sizes can be heavily skewed | Separate partition-count % and weighted/ledger % |
| **`READ_COUNT` = committed business rows** | Ignores filters, skips, retries, external effects, writer semantics | Business ledger/manifest audit |
| **Summing `READ_COUNT` across attempts** | Same items may be replayed | Keep attempt counters separate from unique progress |
| **Querying only the current `JobExecution`** | Drops partitions completed in earlier runs | View across `JobExecution`s in the same `JobInstance` |
| **Treating `LAST_UPDATED` as a heartbeat** | Metadata persists only at checkpoints | Custom heartbeat + metrics + worker state |
| **Auto-failing partitions on stale metadata** | Worker may be running a long chunk or waiting on a lock | Triage/fencing then recover per runbook |
| **Treating `PENDING` as a `BatchStatus`** | `PENDING` is a UI label inferred from the manifest | Separate framework statuses from derived statuses |
| **One gauge per `StepExecutionId`** | High cardinality, time-series explosion | Aggregated metrics; drilldown API for IDs |
| **Writing metrics synchronously to DB per item** | Listener becomes a bottleneck | Chunk/time sampling, bounded async sink |
| **Reporting `COMPLETED` when request queue empties** | Unacked messages, pending replies, or unverified DB commits may remain | Broker lifecycle + `StepExecution` + ledger |
| **Confusing remote chunking requests with partitions** | `ChunkRequest` is not a logical `StepExecution` partition | Dedicated in-flight chunk view |
| **Computing ETA as `completedPartitionCount × avg duration`** | Skew/hot partitions and queue wait break it | Weighted remaining work + throughput + confidence |
| **Using worker IP/pod as partition key** | Workers change across failovers | Logical partition name + attempt identity |
| **Reading a single timestamp from one DB replica** | Lag/clock skew triggers false alarms | Per-source freshness, UTC/clock policy |
| **Joining misaligned metadata and ledger samples** | False missing/duplicate alerts | Watermarked/consistent reconciliation |
| **Exposing raw `EXIT_MESSAGE`** | Leaks secrets, SQL, PII | RBAC, redaction, reason codes, secure log links |
| **Mutating partition plan to boost progress** | Breaks checkpoints and ownership | Freeze plan per `JobInstance`; version migrations |
| **Detecting duplicate owners via `COUNT(StepExecution)`** | Two processes can share one `StepExecution` | Owner epoch/heartbeat + resource-level fencing |
| **Adding workers when DB is already saturated** | Worsens connection/lock contention, lowers throughput | Measure Hikari pending waits, locks, and admission |
| **Optimizing only dashboard UI render time** | Queries can still overload `JobRepository` | Read model/cache, polling budget, query plans |
| **Treating `COMPLETED` as proof of zero missing data** | Metadata can outrun business state or WAL can drop | Manifest-to-ledger reconciliation |

### 20.1. Seven Questions When Operators Say “The Dashboard Is Wrong”

1. Is the dashboard showing the **`JobInstance`** or a single **`JobExecution` attempt**?
2. Is the denominator the **sealed plan**, metadata row count, or `gridSize`?
3. Do the numbers measure **logical partitions**, **read items**, or **unique committed business operations**?
4. How many `StepExecution`s exist for the same full step name across restarts?
5. How **fresh** is data from repository, worker metrics, and ledger?
6. Is there an old worker, message redelivery, or DB replica lag making snapshots inconsistent?
7. Is it a **display bug** or actual **business data loss/duplication**?

Answer every question with evidence from the manifest, SQL, and audits before tweaking charts or intervening in the job.

## 21. Partition Progress Dashboard Implementation Checklist

- [ ] Dashboard identifies **`JobInstance`** by job name and identifying parameters, with drilldown to `JobExecution`s.
- [ ] A **finalized manifest/partition plan** acts as the denominator, with version, snapshot, and scope fingerprint.
- [ ] Partition identity combines worker step name + logical partition name, never pod ID or thread index.
- [ ] Status reflects the **latest `StepExecution` attempt** per logical partition within the same `JobInstance`.
- [ ] Partitions completed in earlier `JobExecution`s stay visible after restarts.
- [ ] `PENDING` is derived from the plan and never confused with `BatchStatus`.
- [ ] `READ_COUNT`/`WRITE_COUNT` across multiple attempts are never summed into unique progress.
- [ ] **Partition-count progress**, estimated item progress, and business committed progress are kept distinct.
- [ ] Every percentage states its source, denominator, unit, empty/unknown handling, and estimate flag.
- [ ] A business ledger or reconciliation process verifies correctness under retries, restarts, and RPO mismatches.
- [ ] Read-only SQL targets the right Spring Batch 5.2 schema/prefix and filters by `JobInstance`.
- [ ] A read model/cache/polling budget prevents the dashboard from overloading `JobRepository`.
- [ ] Last-observed/freshness timestamps and timezone/clock-skew policies cover every source.
- [ ] Includes step/partition attempt timelines, status distribution, and hot/stale/failed partition lists.
- [ ] Tracks queue wait, active workers, DB connection waits, locks, and useful throughput to expose bottlenecks.
- [ ] `LAST_UPDATED` is never used as the sole heartbeat, especially for long chunks.
- [ ] Architecture-appropriate worker heartbeats/leases/epochs and **real fencing** protect against old writers.
- [ ] Local partitioning instruments executor queue/active threads and tests recovery after JVM crashes.
- [ ] Remote partitioning separates requests, worker `StepExecution`s, replies, and in-flight broker state.
- [ ] Remote chunking never treats every `ChunkRequest` as a partition and uses a dedicated chunk correlation view.
- [ ] Progress snapshot listeners never block workers with slow I/O; bounded sinks and dropped-event counters are in place.
- [ ] Snapshot collectors handle duplicates/out-of-order events by attempt identity without letting clock skew pick owners.
- [ ] Metric tags obey a cardinality budget, keeping unbounded `jobExecutionId/partitionName` out of Prometheus.
- [ ] `EXIT_MESSAGE`, tenant IDs, file paths, and `JobParameters` are filtered/redacted per RBAC.
- [ ] Tested for `PENDING`, empty inputs, multi-attempt restarts, completed prior attempts, and manifest drift.
- [ ] Tested for crashes before/after DB commit, lost replies, metadata/business DB failovers, and long healthy chunks.
- [ ] Tested for duplicate owners, missing operations, orphan messages, and clock/replica lag.
- [ ] ETA uses weighted remaining work, critical-partition rate, and surfaces uncertainty.
- [ ] Alerts specify workload-specific thresholds, hysteresis, sample counts, clock freshness, and runbooks.
- [ ] Dashboard API supports pagination and is load-tested with tens of thousands of logical partitions.
- [ ] After job `COMPLETED`, manifest-to-business-output reconciliation runs before declaring data complete.

## 22. Summary

A reliable **partition progress dashboard** must model **logical partitions across multiple `JobExecution`s**, rather than simply querying and summing `BATCH_STEP_EXECUTION` rows. `JobRepository` supplies metadata on attempts, statuses, and counters; the **manifest** defines expected work; **metrics/heartbeats** expose liveness and bottlenecks; and the **business ledger** verifies committed data.

Three key principles:

1. **Count the right unit:** completed partitions differ from completed items, `StepExecution` attempts differ from logical partitions, and `READ_COUNT` differs from business commits.
2. **Measure freshness properly:** `STARTED` and `LAST_UPDATED` do not prove a worker is alive; long chunks or replica lag can trigger false alarms.
3. **Act without breaking correctness:** on failures/failovers, verify ownership, metadata, brokers, and the business ledger before restarting; never patch status with raw SQL or spawn a new `JobInstance` recklessly.

By tying these sources together under stable identifiers and clearly showing confidence for every percentage, your dashboard turns Spring Batch scale-out operations into **evidence-driven** monitoring, bottleneck detection, and safe recovery rather than a misleadingly pretty progress bar.

### Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — `Partitioner`, `PartitionHandler`, `TaskExecutorPartitionHandler`, `PartitionNameProvider`, and restarts.
- [Spring Batch 5.2 — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html) — definitions of `BATCH_JOB_INSTANCE`/`BATCH_JOB_EXECUTION`/`BATCH_STEP_EXECUTION` and counters.
- [Spring Batch 5.2 — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/5.2/monitoring-and-metrics.html) — `spring.batch.*` metrics, Micrometer timers, and active jobs/steps.
- [Spring Batch 5.2 — Domain Language](https://docs.spring.io/spring-batch/reference/5.2/domain.html) — `JobInstance`, `JobExecution`, `StepExecution`, `BatchStatus`.
- [Spring Batch 5.2 — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html) — `@StepScope` and `ExecutionContext`.
- [Spring Batch 5.2 — ChunkListener API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/ChunkListener.html) — lifecycle callbacks after chunk commit/rollback.
- [Spring Batch 5.2 — StepExecutionListener API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecutionListener.html) — before/after `StepExecution`.
- [Spring Batch 5.2 — StepExecution API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/StepExecution.html) — counter getters and execution identity.
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html) — remote chunking and remote partitioning.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html) — histograms, percentiles, `Timer`, and `LongTaskTimer`.
- [Micrometer — Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html) — snapshot metrics and object references.
- [Spring Boot 3.4 — Metrics and Observability](https://docs.spring.io/spring-boot/3.4/reference/actuator/metrics.html) — Actuator/Micrometer instrumentation.
- [PostgreSQL — Window Functions](https://www.postgresql.org/docs/current/tutorial-window.html) — `ROW_NUMBER() OVER (...)` for selecting latest partition attempts.
