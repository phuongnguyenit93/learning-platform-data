# Managing Schedules, Job Dependencies, and Overlapping Runs

A **DATA_PROCESSING** pipeline may be configured to run daily at 02:00 to read sales data, normalize customers, join with the product catalog, calculate revenue, and export reports. Yet **the clock striking 02:00** does not guarantee all files arrived, upstream jobs finished, or yesterday's run has already ended.

Suppose the November 28 batch takes three hours instead of its usual one hour. When the next trigger fires, the system could spawn a second run, two workers could concurrently write the target table, reports could double, or a job could read partially uploaded source files. The problem is not cron syntax alone, but **stateful coordination**: *when* to run, *after which conditions*, *what may run concurrently*, and *how to prove results published properly*.

This lesson belongs to **Operations and Observability**. It focuses on designing schedules, job dependencies, and overlap-prevention policies for batch pipelines, while noting relevant considerations for streaming, distributed processing, Java Collections/Stream API, state control, time windows, failures, and result verification.

## 1. Separating Schedule, Readiness, and Execution

Answer three questions independently:

1. **Schedule – when should launching be considered?** E.g., 02:00 daily in the business timezone, or every 15 minutes.
2. **Readiness/dependencies – are prerequisites met?** Did source files finish arriving and pass checksum verification? Did ingestion for the **same data date** complete? Is the matching dimension table version ready?
3. **Execution/concurrency – may a new run start?** Is a job for the same business key already RUNNING or COMPLETED? Does another worker already hold ownership? What is the retry/backfill policy?

A cron trigger can fire on schedule yet **must not run** because inputs are missing; conversely, late-arriving data may require launching an extra run outside the regular schedule.

### Do Not Conflate These Timestamps

| Milestone | Meaning | Used to measure |
| --- | --- | --- |
| `scheduledAt` | Expected schedule timestamp | Schedule lag and missed triggers |
| `triggeredAt` | When the scheduler fired | Schedule drift and scheduler outages |
| `readyAt` | When dependencies and input contracts pass | Data readiness/freshness lag |
| `startedAt` | When a worker actually acquires execution | Queue wait and resource wait |
| `finishedAt` | When processing code exits with a status | Runtime and failures |
| `publishedAt` | When the output version passes checks and publishes | Time until downstream data availability |

**Job completion does not equal data publication.** An aggregation step may build a staging table cleanly while reconciliation fails. Dashboards should track both job status and dataset status.

## 2. Schedulers vs. Orchestration

A **scheduler** decides when to trigger. An **orchestrator** coordinates steps, dependencies, retries, state, history, and failure handling.

| Tool / approach | Primary role | What you must add or verify |
| --- | --- | --- |
| Java `ScheduledExecutorService` | Runs tasks after a delay or periodically inside one JVM | Schedule durability, run history, crash recovery, dependencies, multi-node locks |
| Spring `@Scheduled` | Declares fixed-delay, fixed-rate, or cron triggers in Spring apps | Business state, multi-replica coordination, preventing overlap across deployments |
| OS cron / Kubernetes CronJob | Triggers on schedule at OS/cluster level | Data dependencies, restart semantics, sink write control, result certification |
| Spring Batch | Job/Step model, run state, checkpoints, configurable retry/skip | Triggers and external data dependencies unless paired with orchestration |
| Workflow orchestrators (e.g., Airflow/Dagster/Argo) | DAG definitions, dependencies, scheduling, retries, workflow visibility | Data correctness, idempotency, source quality, output transactions |
| Streaming engines / continuous consumers | Continuous event processing, checkpoints, state, watermarks | Backfill schedules, downstream windowed tasks, snapshot versions, publication gates |

You do not need every tool at once. Match complexity: a small internal task may use `@Scheduled` backed by durable state; multi-source, multi-job pipelines usually need an orchestrator and durable metadata.

## 3. Cron, Timezones, Daylight Saving Time, and Business Calendars

A cron expression describes **when to consider firing**, not when data is guaranteed present. Syntax also varies by tool:

- Unix cron typically uses **5 fields**: minute, hour, day of month, month, day of week.
- Spring `@Scheduled(cron = ...)` uses **6 fields**: second, minute, hour, day of month, month, day of week.
- Other platforms add year fields or special extensions; never copy cron expressions without checking target scheduler syntax.

Spring example:

```java
@Scheduled(cron = "0 15 2 * * *", zone = "Asia/Ho_Chi_Minh")
public void requestDailyAggregation() {
    coordinator.requestRunForPreviousBusinessDay();
}
```

This snippet lives inside a Spring bean with scheduling enabled. It requests execution around **02:15 daily in `Asia/Ho_Chi_Minh`**; `coordinator` must handle dependencies, claims, and overlaps itself. Schedules guarantee neither millisecond precision nor single-replica execution across a cluster.

### Choosing the Right Timezone

`LocalDate` is a **business date**, whereas `Instant` is an absolute point in time. To select the target processing date, use the business timezone:

```java
ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
Clock clock = Clock.system(businessZone);

LocalDate businessDate = LocalDate.now(clock).minusDays(1);
```

Calling `LocalDate.now()` without `Clock` or `ZoneId` depends on the JVM/container default timezone. Running in UTC while processing Vietnam business dates can miscalculate yesterday around midnight crossings.

**Daylight Saving Time (DST):** in DST-observing zones, certain local times are skipped or occur twice per year. Never assume "cron 02:30 daily" always fires once per day. Define policies for skipped and repeated hours and verify them against your scheduler/version. `Asia/Ho_Chi_Minh` currently observes no annual DST transitions, though pipelines may still process data from other timezones.

### Missed Triggers and Catch-Up

If the scheduler was down from 02:00 yesterday until 10:00 today, choose a policy:

- **Skip missed triggers:** do not catch up; fits certain point-in-time checks.
- **Catch up per period:** run each missed day/window sequentially.
- **Coalesce:** collapse missed triggers into a single latest-state run, if business rules allow.
- **Controlled backfill:** submit backfill requests by date range with concurrency limits and priority.

Never infer catch-up behavior from cron expressions; configure scheduler/orchestrator policies and metadata explicitly. Catch-up runs can collide with normal scheduled runs, so overlap rules still apply.

## 4. Job Dependencies as a Data-Versioned DAG

Suppose daily revenue reporting for day D requires three sources:

1. `ingestOrders(D)`: load all transactions for day D and confirm manifest.
2. `loadProductCatalog(version)`: prepare the product catalog effective on day D.
3. `validateOrders(D)`: check schemas, counts, duplicates, and quality gates.
4. `joinAndAggregate(D)`: join, filter, and aggregate.
5. `reconcile(D)`: reconcile outputs against inputs.
6. `publish(D)`: publish the certified output snapshot.

```mermaid
flowchart LR
    A[Ingest orders D] --> C[Validate orders D]
    B[Product catalog version] --> D[Join + aggregate D]
    C --> D
    D --> E[Reconcile D]
    E --> F{Quality gate passed?}
    F -->|Yes| G[Publish snapshot D]
    F -->|No| H[Hold staging + investigate]
```

This graph is a **DAG – Directed Acyclic Graph**: steps contain no dependency cycles; execution order follows completed dependencies and data readiness conditions.

### Right Job, Wrong Date Is Still a Broken Dependency

Common mistake:

```text
If "ingestOrders" has any COMPLETED status → run aggregate.
```

That rule could join day D data with day D−1 tables. Correct conditions bind **partition key / business date and input version**:

```text
ingestOrders(businessDate=D, sourceVersion=V) == COMPLETED
AND datasetReady(orders, D, V) == TRUE
AND catalogVersionApplicableTo(D) == READY
AND qualityGate(orders, D, V) == PASS_OR_APPROVED_WARN
```

Technical `COMPLETED` status is insufficient if data completeness or quality gates have not passed. Many systems should observe **dataset dependencies** rather than **job dependencies** alone.

### When Is Data Considered Ready?

Determine readiness via one or more signals:

- A manifest/sentinel file written by the source **after** upload finishes, including file list and checksums.
- A staging table reaching `READY` for day D with a reconciled version.
- CDC/Kafka advancing past the target offset or watermark needed for publication.
- Source stability verified over a quiet window, if permitted by contract.
- Schema, key distribution, nulls, duplicates, and completeness passing thresholds.

Do not trigger solely on "a file appeared" while an uploader is still writing it. Likewise, events stamped with date D can arrive after midnight the next day; define lateness policies and snapshot cutoffs for final results.

## 5. Modeling Jobs, Runs, and Retry History

To coordinate accurately, separate **job definition**, **logical unit of work**, and **execution attempts**.

| Component | Example | Meaning |
| --- | --- | --- |
| Job definition | `aggregateSales` | Pipeline/job type |
| Business key | `2026-11-28, source-A, version-17` | Data slice and version processed |
| Logical run / job instance | `aggregateSales|2026-11-28|v17` | Output unit that must not publish twice outside policy |
| Execution attempt | attempt 1, 2, 3 | Tries/recoveries completing the same logical run |
| Worker/lease owner | `worker-5` | Who currently holds execution responsibility |
| Publication version | `sales_daily@2026-11-28/v17` | Concrete accepted output snapshot |

A general state model may include:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> WAITING_DEPENDENCIES
    WAITING_DEPENDENCIES --> READY
    READY --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> FAILED
    RUNNING --> CANCELLED
    FAILED --> READY: Controlled retry
    COMPLETED --> [*]
    CANCELLED --> [*]
```

This is an illustrative model, not universal state names across all frameworks. Track **publication** status separately, because code `COMPLETED` may exclude reconciliation and final sink commit.

A logical metadata schema can split into:

```text
job_instance:
  job_name, business_date, input_version, status,
  created_at, last_started_at, last_finished_at, published_version

job_attempt:
  instance_id, attempt_no, owner_id, started_at, heartbeat_at,
  finished_at, exit_code, error_class, error_message_redacted

job_dependency:
  downstream_instance_id, upstream_instance_id,
  required_dataset_version, readiness_status

job_publication:
  dataset_name, business_date, output_version,
  quality_status, published_at, lineage_ref
```

**Key invariant:** logical key `(job_name, business_date, input_version)` has a unique constraint in durable state storage. Retries **do not** invent a new source dataset or output version unless the business explicitly increments input version. Preserve every attempt for auditability; never overwrite error history with the final status.

## 6. Overlap-Handling Policies

"Overlap" happens when a new trigger fires while an earlier run is still active, or when another worker already claimed the same work unit.

| Policy | Behavior | When suitable | Risks / caveats |
| --- | --- | --- | --- |
| **FORBID / SKIP** | Do not start a new run while a conflicting one exists | Non-idempotent sinks or partitions unsafe for parallel runs | Permanently skipping triggers drops periods unless tracked and caught up |
| **QUEUE** | Enqueue new request durably to run sequentially later | Every period/day must run, one at a time | Queues can grow unbounded; cap backlog and prioritize |
| **ALLOW** | Run concurrently | Independent data periods, disjoint output partitions, ample resources | Shared tables/keys or shared state cause races |
| **REPLACE / CANCEL** | Request stopping old run then launch new one | Snapshot refreshes safely cancellable and replaceable | Cancel request does not mean worker stopped; enforce fencing, cleanup, safe publish |
| **COALESCE** | Merge multiple requests for the same scope into one refresh | Recomputing latest state without preserving per-trigger history | Unsuitable when every period requires separate auditing or isolated data |

**Running the same job type** is not automatically dangerous overlap. Runs for day 27 and day 28 can run concurrently if reading/writing separate partitions with no shared mutable state. Conversely, two runs for the same day D with different source versions can collide at `publish(D)` if both update the "latest" pointer.

Define a distinct **concurrency key**:

```text
concurrencyKey = jobName + businessDate + outputDataset

Example:
aggregateSales|2026-11-28|sales_daily
```

This key can be broader or narrower than the logical run key. Policies must ensure **no output partition is written concurrently by unauthorized owners**, even across retries, other nodes, newly deployed pods, or backfills.

### Choosing Policies by Write Boundary

- Independent multi-source reads can use ALLOW concurrently.
- Version-isolated staging table writes can use ALLOW if keys/namespaces are disjoint.
- Overwriting shared target tables or flipping "current" pointers requires a serialized **publication gate**.
- In streaming, two independent consumer groups reading together yet writing one non-idempotent sink still risk duplicate results.
- For heavy jobs, cap **system-wide max active runs**, not merely per-key overlap.

## 7. Java 17: Local Coordination Example with Overlap Prevention and Dependencies

This self-contained example illustrates a coordinator handling requests to aggregate the previous day's revenue. `aggregate` only starts once `ingest` for the **exact same date** is `COMPLETED`. An `AtomicBoolean` prevents two local `tick()` calls from overlapping in the same JVM; an in-memory state table prevents double-claiming a logical run.

This example teaches **coordination rules**, **not production distributed locking**.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Consumer;

public final class LocalJobCoordinatorDemo {
    enum Status { RUNNING, COMPLETED, FAILED }
    record JobKey(String name, LocalDate businessDate) {}

    static final class RunRegistry {
        private final Map<JobKey, Status> states =
                new ConcurrentHashMap<>();

        boolean isCompleted(JobKey key) {
            return states.get(key) == Status.COMPLETED;
        }

        boolean claim(JobKey key) {
            AtomicBoolean claimed = new AtomicBoolean(false);
            states.compute(key, (unused, old) -> {
                if (old == null || old == Status.FAILED) {
                    claimed.set(true);
                    return Status.RUNNING;
                }
                return old;
            });
            return claimed.get();
        }

        void complete(JobKey key) {
            states.compute(key, (unused, old) -> {
                if (old != Status.RUNNING) {
                    throw new IllegalStateException("Not running: " + key);
                }
                return Status.COMPLETED;
            });
        }

        void fail(JobKey key) {
            states.computeIfPresent(key, (unused, old) ->
                    old == Status.RUNNING ? Status.FAILED : old);
        }
    }

    static final class Coordinator {
        private final Clock clock;
        private final RunRegistry runs;
        private final Consumer<LocalDate> aggregate;
        private final AtomicBoolean localBusy = new AtomicBoolean(false);

        Coordinator(
                Clock clock, RunRegistry runs,
                Consumer<LocalDate> aggregate) {
            this.clock = clock;
            this.runs = runs;
            this.aggregate = aggregate;
        }

        void tick() {
            LocalDate date = LocalDate.now(clock).minusDays(1);
            if (!localBusy.compareAndSet(false, true)) {
                System.out.println("SKIP: local run still active");
                return;
            }

            try {
                JobKey upstream = new JobKey("ingest", date);
                if (!runs.isCompleted(upstream)) {
                    System.out.println("WAIT: ingest not complete for " + date);
                    return;
                }

                JobKey current = new JobKey("aggregate", date);
                if (!runs.claim(current)) {
                    System.out.println("SKIP: already running/completed " + date);
                    return;
                }

                try {
                    aggregate.accept(date);
                    runs.complete(current);
                    System.out.println("COMPLETED " + current);
                } catch (RuntimeException error) {
                    runs.fail(current);
                    throw error;
                }
            } finally {
                localBusy.set(false);
            }
        }
    }

    public static void main(String[] args) {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-29T02:00:00Z"),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        RunRegistry runs = new RunRegistry();
        Coordinator coordinator = new Coordinator(
                clock, runs, date ->
                    System.out.println("Aggregating for " + date));

        coordinator.tick(); // WAIT: ingest not finished yet.
        LocalDate date = LocalDate.now(clock).minusDays(1);
        JobKey ingest = new JobKey("ingest", date);
        runs.claim(ingest);
        runs.complete(ingest);

        coordinator.tick(); // Runs aggregate exactly once.
        coordinator.tick(); // SKIP: already COMPLETED.
    }
}
```

### Why Is This Example Insufficient for Production?

- `ConcurrentHashMap` and `AtomicBoolean` work only **inside one JVM**. Scaling to two replicas gives each process its own registry, letting both run.
- If the JVM crashes mid-job, the in-RAM registry loses all state; there is no history, lease, or recovery.
- `claim` permits retrying `FAILED` runs yet lacks attempt IDs, retry limits, backoff, or partial-write handling.
- When downstream needs **data readiness**, ingest `COMPLETED` alone is insufficient; production must check manifests, quality gates, and output versions.
- The demo targets **yesterday at tick time** rather than filling missed days. Backfills must explicitly generate and claim each target business date.
- `aggregate.accept` is assumed synchronous. If it dispatches async work and returns immediately, do not mark `COMPLETED` before final confirmation.
- On `Error` or hard kill, `FAILED` transition is not guaranteed; production needs recovery/heartbeats rather than relying solely on `catch`.

Despite those limits, the example clearly separates three checks: **dependencies → overlap/claim → execute and update state**.

## 8. Integrating Coordinators into Schedules Without Mixing Responsibilities

In a Spring application, the schedule trigger calls into the coordinator:

```java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class DailyTrigger {
    private final DailyJobService jobs;

    public DailyTrigger(DailyJobService jobs) {
        this.jobs = jobs;
    }

    @Scheduled(cron = "0 15 2 * * *", zone = "Asia/Ho_Chi_Minh")
    public void trigger() {
        jobs.requestForBusinessDate(
                java.time.LocalDate.now(
                    java.time.ZoneId.of("Asia/Ho_Chi_Minh"))
                .minusDays(1));
    }
}
```

This snippet assumes an application `DailyJobService` with scheduling enabled. `DailyJobService` must handle data readiness, durable claims, overlaps, retries, and terminal status. Injecting `Clock`/`ZoneId` makes testing business dates deterministic compared to calling `LocalDate.now(...)` inline in production code.

**Never assume `@Scheduled` provides a distributed lock:** every application replica fires its own trigger. If only one instance should fire, use an external scheduler or proper leader election—and **even with a single trigger**, workers still need idempotency/claims against retries, duplicate dispatches, and failover.

### Fixed Delay vs. Fixed Rate

- **Fixed delay:** waits a fixed interval after the previous invocation finishes before starting the next invocation of that scheduled task.
- **Fixed rate:** aims to keep a constant period between scheduled start times; executions delay if the prior run overruns or the executor lacks threads.
- **Cron:** triggers by wall-clock calendar time, affected by timezone, DST, cron syntax, and scheduler availability.

Some schedulers avoid overlapping **executions of the same periodic task** within one local executor, yet **never** infer whole-system safety when manual triggers, multiple job definitions, or multiple nodes exist.

## 9. Preventing Multi-Worker Duplicates: Durable Claims, Leases, and Fencing

Across replicas or clusters, use a **shared state arbiter** such as a transactional database with unique constraints or a purpose-built distributed coordinator.

### Claim Workflow by Logical Key

```mermaid
flowchart TD
    T[New trigger / Retry / Backfill] --> K[Compute logicalRunKey + concurrencyKey]
    K --> R{Dependencies ready?}
    R -->|No| W[WAIT; log reason and recheck]
    R -->|Yes| C{Atomic claim in shared store}
    C -->|Failed| S[SKIP or QUEUE per policy]
    C -->|Succeeded| L[Receive owner + lease + fencing token]
    L --> P[Process staging / checkpoint]
    P --> Q[Quality gate + reconciliation]
    Q -->|Passed| U[Commit/publish checking ownership]
    Q -->|Failed| F[FAILED/HOLD + evidence]
    U --> D[COMPLETED + attempt history]
```

Key steps:

1. Create **unique keys** for the logical run and output scope. Enforce unique constraints in durable storage.
2. Claim via an **atomic** operation (transaction/conditional update) so only one owner wins for conflicting keys.
3. Persist `attemptId`, `ownerId`, start timestamp, `leaseUntil`, and a **monotonically increasing fencing token** if stalled workers might wake up later.
4. Workers renew leases/heartbeats during execution. Upon losing ownership, workers must stop safely; never assume stop signals arrive instantly.
5. Check owner/fencing tokens **at the authoritative write point**, or use a transactional commit/publish mechanism blocking stale owners.
6. After confirming sink commit and quality gates pass, update terminal status.
7. If a worker dies or its lease expires, recovery creates a **new attempt** without deleting prior attempt history.

### Why Leases Alone Are Insufficient

Suppose worker A holds a 60-second lock. A pauses in a 90-second stop-the-world GC. The lease expires and worker B acquires ownership. A wakes up and resumes writing data. Relying solely on "lease expired so B runs" allows **both A and B to write concurrently**.

**Fencing tokens** solve this by attaching an increasing generation number to ownership. The sink or publication gate must **reject operations carrying stale tokens**. If a sink cannot check tokens, introduce an atomic commit/publish point with restricted write authority blocking old owners. Merely generating a token and logging it protects nothing.

### State and Data Must Agree

Never record `COMPLETED` in metadata before target data is actually published. When metadata and data reside in separate systems, cross-system atomicity is not automatic. Common patterns:

- Write output to **versioned staging**, validate quality, then flip the publication pointer via an atomic conditional update.
- Write with idempotency keys and check existing results before retrying.
- Use transactions/outboxes or sink-supported commit protocols where applicable.
- Hold a `COMMIT_UNKNOWN` or equivalent state after connection drops, then reconcile before retrying.

For example, a database write timeout can happen **after** the DB already committed. Blindly retrying without checking can create duplicates even when schedulers and locks work perfectly.

## 10. Retries, Backoff, Timeouts, and Dead-Letters Must Match Error Class

Not every error should be retried:

| Error | Example | Suggested policy |
| --- | --- | --- |
| **Transient failure** | Network timeout, broker unavailable, DB throttle | Bounded retry, exponential backoff with jitter, watch SLA |
| **Missing dependency** | Incomplete file, upstream unpublished | WAIT and recheck on event or poll; do not count as data processing failure |
| **Permanent data error** | Bad schema, null required key, contract-breaking duplicate | FAIL/HOLD or quarantine; never retry identical data forever |
| **Ownership conflict** | Logical run already RUNNING on another worker | SKIP/QUEUE per overlap policy; never invent a new instance key to bypass locks |
| **Ambiguous commit timeout** | Sink may have processed despite missing response | Reconcile/idempotency check before retry |
| **Fenced out** | Stale worker detects expired token | Halt side effects, log owner loss; stop writing |

A retry policy should specify `maxAttempts`, retryable conditions, delay/backoff, jitter, per-attempt timeout, and an **overall logical-run deadline**. Illustrative example:

```text
maxAttempts = 4
initialBackoff = 30s
maxBackoff = 5m
overallDeadline = 45m
retryable = network_timeout, connection_reset, rate_limited
nonRetryable = invalid_schema, duplicate_business_key
```

These values are examples, not framework defaults. When many workers retry simultaneously after an outage, jitter prevents thundering herds on DBs/APIs.

**Timeout does not mean the task stopped.** `Future.get(timeout)` stops waiting while the worker may keep running. When transferring ownership, guard side effects with idempotency/fencing and add cooperative cancellation or resource-closing hooks.

## 11. Backfills and Catch-Up: Independent of Routine Triggers

Backfills may be requested due to failed jobs, late sources, or business logic updates. Never trigger backfills by altering system clocks or rerunning "yesterday" repeatedly.

### Each Backfill Must Specify Exact Data Scope

```text
backfillRequest:
  jobName: aggregateSales
  businessDates: 2026-11-20 .. 2026-11-28
  inputVersionPolicy: use_approved_snapshot
  outputMode: staged_version_then_publish
  maxConcurrent: 2
  requestedBy: operations
  reason: upstream_correction
```

Workflow:

1. Enumerate target business dates/versions independently of current scheduler time.
2. Check dependencies for **each date**; unready dates enter WAIT rather than being marked COMPLETED.
3. Cross-check existing logical runs: do **not** rerun already-published instances unless policy allows it.
4. Cap concurrent backfills and prioritize routine scheduled runs meeting SLAs if required.
5. Write to isolated staging versions, reconcile, and publish per policy so newer data is never accidentally overwritten.
6. Record reason, requester, and lineage links to input snapshots.

If source data was corrected after a day already completed, never silently overwrite the old run's metadata. Define a **new input version** and superseding output relationship, controlling the publication pointer cleanly.

### Backfills Can Contend with Live Schedules

Suppose a backfill for day D and the daily trigger for day D arrive close together. When concurrency keys include `job + businessDate + outputDataset`, both contend for the same ownership/publish gate. If backfills invent arbitrary new keys to bypass claims, overlap protection breaks down.

## 12. Batch, Streaming, and Time Windows Require Different Coordination

| Context | Schedule / dependency | Overlap to control |
| --- | --- | --- |
| **Batch ETL** | Cron or input-ready event; DAG by business date | Two runs on the same partition or output table |
| **Post-streaming reports** | Wait for window watermark/cutoff and quality gate | Multiple aggregate/publish runs for the same window |
| **Continuous streaming** | Long-lived consumer/job, no cron every few minutes to "reprocess all" | Two consumers processing and double-writing, failover, post-restart replay |
| **Distributed jobs** | Workers pulling tasks from orchestrator/queue | Leases, fencing, atomic claims, sink idempotency |
| **CDC + snapshot/backfill** | Snapshot and change stream need consistent handoff point | Both paths emitting overlapping records, risking duplicates or gaps |

A common challenge is wanting day D's report at 00:00 while events with **event time** in D arrive late. Instead of assuming midnight cron implies complete inputs, define:

- Business cutoff and allowed lateness.
- Watermark/offset/manifest signals indicating "sufficient data to publish."
- Revision/correction semantics when late events update published outputs.
- Concurrency keys covering the same window or report version.
- Required state retention for replays, deduplication, and recovery.

In Flink/Spark streaming, checkpoints recover state per engine semantics yet **do not replace** publication locks or idempotent sinks. Two distinct jobs reading the same event and writing one DB still require deduplication.

## 13. Operations and Observability: Logs, Metrics, Traces, and Alerts

Monitor **scheduler**, **dependencies**, and **execution** together rather than logging only "job started" and "job finished."

### Minimum Metric Set

| Metric / signal | Meaning | Suggested action |
| --- | --- | --- |
| `scheduler_trigger_total` | Triggers fired by schedule/manual/backfill | Detect stopped schedulers or abnormal firing |
| `scheduled_to_start_seconds` | Delay from schedule until worker starts | Check queues, resources, and dependencies |
| `dependency_wait_seconds` | Time waiting for inputs/upstream readiness | Spot slow sources or blocked quality gates |
| `active_runs` | Logical runs currently executing | Manage resource limits and overlap |
| `queued_runs` / `oldest_pending_age` | Queue length and age | Spot backlogs, capacity shortfalls, or stuck jobs |
| `overlap_rejected_total` | Triggers denied claim due to conflict | Distinguish normal overlap prevention from missed runs |
| `run_duration_seconds` | Execution duration per attempt | Track p50/p95/p99 and regressions |
| `retry_total` / `failed_runs` | Retries and errors by category | Alert on source/sink failures, prevent retry storms |
| `heartbeat_age_seconds` | Age of owner heartbeat | Spot disconnected workers |
| `input_freshness_seconds` | Source lag behind expected data milestone | Alert on upstream delays and data SLAs |
| `published_lag_seconds` | Delay until valid snapshot publishes | Measures true business objective |
| `reconciliation_mismatch_total` | Output failing contract reconciliation | Block publication and investigate data |

Metric names are illustrative design examples, not mandatory standards. When labeling metrics, **avoid unbounded runId/batchId/customerId labels** that blow up cardinality. Use stable labels (`job_name`, `status`, `error_class`, `source_system`) and store detailed IDs in controlled logs/traces.

### Structured Logs and Correlation

```json
{
  "event": "job_claim_decision",
  "jobName": "aggregateSales",
  "businessDate": "2026-11-28",
  "inputVersion": "v17",
  "attempt": 2,
  "owner": "worker-5",
  "decision": "SKIPPED_OVERLAP",
  "dependency": "ingestOrders",
  "dependencyStatus": "COMPLETED",
  "timestamp": "2026-11-29T02:15:00Z"
}
```

This is a log example, not a standard schema. In real code, when a claim fails, `owner` could mean the existing owner or the requesting worker; name fields clearly to avoid ambiguity. Never log sensitive customer info, access keys, or full input payloads.

Traces can connect `trigger → dependency check → claim → processing step → quality gate → publish`. For multi-hour batches, avoid holding one span open for hours if it strains tracing; emit stage-level traces/links connected by a durable `runId`.

### Alerts Must Drive Concrete Actions

- No new snapshot past deadline → check dependency waits, queues, and owners.
- Repeated overlap rejections → inspect long-running jobs, claim/leases, and multi-replica schedulers.
- `RUNNING` attempt without heartbeat → inspect worker before recovery; **never assume old write authority vanished**.
- Reconciliation failed → hold staging, block publication, never call a pipeline succeeded merely because the final task threw no exception.
- Backfill queue growing → cap concurrency and prioritize routine SLAs.

Alert notifications should carry run key, data date, input/output version, attempt number, owner, timestamp, and links to evidence. Without these, on-call responders may accidentally click "rerun" on a job still actively writing data.

## 14. Testing Schedules, Dependencies, and Overlaps

Never write tests that merely `Thread.sleep` and hope timing lines up. Inject `Clock` for business-date logic and use fake repositories/workers to drive states deterministically.

| Test case | Setup | Assertion |
| --- | --- | --- |
| Missing dependency | Ingest D not COMPLETED or dataset not READY | Aggregate D cannot claim/run; WAIT reason recorded |
| Satisfied dependency | Ingest D completed, quality passed, right input version | Exactly one valid attempt claims ownership |
| Two concurrent triggers | Two workers race to claim logical run D | Exactly one owner wins in shared store |
| Two independent dates | D and D+1 both ready, disjoint output partitions | ALLOW runs concurrently when permitted, no unnecessary locks |
| Trigger while RUNNING | Same concurrency key already owned | SKIP/QUEUE/REPLACE matches policy, zero overwrites |
| FAILED job then retry | Prior attempt failed after partial write | New attempt uses idempotency/checkpoints, zero duplicate output |
| Worker loses lease | A hangs, B claims higher token; A wakes up | Sink/publication from A rejected by fence, when fencing is used |
| Scheduler offline | Multiple days missed | Catch-up/backfill follows policy rather than running only latest day |
| DST or timezone shift | 02:30 schedule across DST transition | Skipped/repeated fire rules verified for exact scheduler |
| Late-arriving input | Snapshot D incomplete at trigger, later becomes READY | Does not publish early; runs once ready |
| Quality gate failure | Join/aggregate succeeds yet reconciliation disagrees | Does not publish; keeps staging, reports status and evidence |
| Connection lost at commit | Sink may have committed when caller timed out | Reconciles before retry, zero duplicate writes |

### JUnit 5 Example: Testing Dependency Before Claim

Using `LocalJobCoordinatorDemo` from section 7 and a fixed clock, we verify nothing runs before upstream completes:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class LocalJobCoordinatorDemoTest {
    @Test
    void waitsForUpstreamThenProcessesOnlyOnce() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-11-29T02:00:00Z"),
                ZoneId.of("Asia/Ho_Chi_Minh"));

        var registry = new LocalJobCoordinatorDemo.RunRegistry();
        AtomicInteger calls = new AtomicInteger();
        var coordinator = new LocalJobCoordinatorDemo.Coordinator(
                clock, registry, date -> calls.incrementAndGet());

        LocalDate date = LocalDate.now(clock).minusDays(1);
        var ingest = new LocalJobCoordinatorDemo.JobKey("ingest", date);
        var aggregate = new LocalJobCoordinatorDemo.JobKey("aggregate", date);

        coordinator.tick(); // WAIT
        assertEquals(0, calls.get());
        assertFalse(registry.isCompleted(aggregate));

        registry.claim(ingest);
        registry.complete(ingest);
        coordinator.tick(); // COMPLETED
        coordinator.tick(); // SKIP

        assertEquals(1, calls.get());
        assertEquals(true, registry.isCompleted(aggregate));
    }
}
```

This test proves logic **within one JVM**, not correctness of distributed claims. Real concurrency tests require a transactional shared store, two competing owners racing to claim, and a publish boundary checking fencing/idempotency.

When testing cron across DST or specific scheduler engines, consult that exact version's API/docs to determine expected firing times. Never assume adding `Duration.ofHours(24)` yields "the next day" across every timezone.

## 15. Operational Scenarios and Analysis

**Scenario A.** Cron triggered `aggregateSales(D)` at 02:00, yet day D's input file finishes uploading at 02:20. Should 02:00 be treated as `FAILED` and retried continuously?

**Analysis:** This belongs in `WAITING_DEPENDENCIES`, not a processing error. Monitor wait time, use manifests/quality gates to confirm readiness, and launch upon readiness signals. Alert if wait exceeds SLA.

**Scenario B.** Two Spring Boot pods both run `@Scheduled` and start writing day D into `sales_daily`. Is adding `synchronized` to the method sufficient?

**Analysis:** No. `synchronized` locks only within one JVM. You need shared atomic claims/locks, clear concurrency keys, and commit/idempotency or fencing at the write boundary.

**Scenario C.** Worker A lost connectivity, its lease expired, and B picked up the job. A recovers and writes remaining data. Did leases solve everything?

**Analysis:** Not yet. Leases transfer ownership, yet the old owner can still keep executing. You need generation tokens enforced at the sink/publication gate or an equivalent safeguard.

**Scenario D.** Day 27's job FAILED, yet day 28's schedule runs and publishes day 28. Is that valid?

**Analysis:** Depends on dependencies. If day 28 is independent and its inputs are complete, running may be fine. If day 28 depends on cumulative totals or checkpoints from day 27, block/wait or plan proper recomputation. Never assume days are always chained or always independent.

**Scenario E.** After backfilling day D, the job emits a new snapshot version while an earlier job already published an old version for D. How do you preserve lineage?

**Analysis:** Keep each input/output version, attempt, and supersede link, updating publication pointers conditionally. Never delete history or overwrite unversioned data.

**Scenario F.** Dashboard shows "job COMPLETED," yet post-join totals mismatch source figures. Should downstream be allowed to read?

**Analysis:** Not if the contract requires exact reconciliation. Separate execution status from quality/publication status; hold staging and block publication via quality gates.

## 16. Operable Coordination Design Checklist

- Are schedules, timezones, DST/misfire policies, and business-date data cutoffs defined?
- Is scheduling separated from dependency verification and job claiming?
- Does every dependency bind **exact business date, source version, and READY dataset status**?
- Are logical run keys, execution attempts, and concurrency keys separated where needed?
- Are SKIP/QUEUE/ALLOW/REPLACE/COALESCE policies assigned per conflict type?
- When SKIPped, are missed periods caught up or logged as missed runs for follow-up?
- Across multiple replicas, do atomic claims use shared storage, unique constraints, leases/heartbeats, and fencing?
- Can a stalled legacy worker write to the sink after losing ownership? How does the publish point protect against it?
- Are retries/backoffs bounded, distinguishing missing dependencies from transient errors and permanent data errors?
- Do backfills enforce version locks, concurrency caps, approvals, and safe publication?
- Upon completion, are quality, record counts, monetary totals, and commits reconciled before marking published?
- Does the dashboard show schedule lag, dependency wait, backlog, active runs, overlaps, heartbeats, attempt history, and publish lag?
- Have crashes, retries, ambiguous commit timeouts, concurrent worker claims, DST, late events, and recovery been tested?

**Takeaway:** a reliable pipeline does more than "run on cron." **Schedules** specify when to evaluate starting; **dependencies and data quality** decide readiness; **claims, concurrency keys, and overlap policies** govern concurrency; and **idempotency, fencing, checkpoints, and publication gates** protect outputs across retries, backfills, and worker failures. In DATA_PROCESSING, track pipelines until **accurate data is published**, not merely until a Java method returns.
